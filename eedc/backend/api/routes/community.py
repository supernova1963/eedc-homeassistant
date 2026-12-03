"""
EEDC Community API Routes

Endpunkte für die anonyme Datenübertragung an den Community-Server.
"""

import httpx
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.core.exceptions import not_found
from backend.api.deps import get_db
from backend.models import Anlage
from backend.services.activity_service import log_activity
from backend.services.community_client import community_client
from backend.services.community_senden import DEMO_GRUND, ist_demo_anlage, sende_datensatz
from backend.services.community_service import (
    prepare_community_data,
    get_community_preview,
    COMMUNITY_SERVER_URL,
)

# Zeitraum-Typen für Benchmark-Abfrage
ZeitraumTyp = Literal["letzter_monat", "letzte_12_monate", "letztes_vollstaendiges_jahr", "jahr", "seit_installation"]

router = APIRouter(prefix="/community", tags=["Community"])


class ShareResponse(BaseModel):
    """Antwort nach erfolgreicher Übertragung.

    ``hinweise`` (N-523, Server seit 19.09.2026): Klartext je Monat, den der
    Server übersprungen oder als sehr hoch vermerkt hat — der Rest wurde
    angenommen. Vorher wies EIN unplausibler Monat den ganzen Datensatz ab.
    """
    success: bool
    message: str
    anlage_hash: str | None = None
    anzahl_monate: int | None = None
    hinweise: list[str] = []
    benchmark: dict | None = None


class PreviewResponse(BaseModel):
    """Vorschau der zu teilenden Daten."""
    vorschau: dict
    anzahl_monate: int
    community_url: str
    bereits_geteilt: bool = False
    # N-833: gesetzt, wenn die Anlage nie gesendet wird (Demo-Anlage) — der eine Satz,
    # den die Oberfläche statt des Übertragungsstatus zeigt.
    nicht_teilbar_grund: str | None = None


class DeleteResponse(BaseModel):
    """Antwort nach erfolgreicher Löschung."""
    success: bool
    message: str
    anzahl_geloeschte_monate: int


@router.get("/preview/{anlage_id}", response_model=PreviewResponse)
async def get_share_preview(
    anlage_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Gibt eine Vorschau der Daten zurück, die geteilt werden würden.

    Ermöglicht dem Benutzer zu sehen, welche anonymisierten Daten
    an den Community-Server gesendet werden.
    """
    preview = await get_community_preview(db, anlage_id)

    if not preview:
        raise not_found("Anlage")

    # Prüfen ob bereits geteilt
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    bereits_geteilt = bool(anlage and anlage.community_hash)

    grund = DEMO_GRUND if await ist_demo_anlage(db, anlage_id) else None
    return PreviewResponse(**preview, bereits_geteilt=bereits_geteilt, nicht_teilbar_grund=grund)


@router.post("/share/{anlage_id}", response_model=ShareResponse)
async def share_to_community(
    anlage_id: int,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Überträgt anonymisierte Anlagendaten an den Community-Server.

    Die Daten werden anonymisiert:
    - Kein Name, keine Adresse
    - PLZ wird auf Bundesland reduziert
    - Nur aggregierte Monatswerte

    Returns:
        Erfolgsmeldung mit optionalen Benchmark-Daten

    Kennung und Übernahme der Antwort-Kennung: ``services/community_senden.py``
    (N-833, dieselbe Stelle wie Monatsabschluss und Nachsende-Lauf).
    """
    if await ist_demo_anlage(db, anlage_id):
        raise HTTPException(status_code=400, detail=DEMO_GRUND)

    # Daten vorbereiten
    data = await prepare_community_data(db, anlage_id)

    if not data:
        raise not_found("Anlage")

    if not data.get("monatswerte"):
        raise HTTPException(
            status_code=400,
            detail="Keine Monatsdaten vorhanden. Bitte zuerst Daten erfassen."
        )

    if data.get("kwp", 0) <= 0:
        raise HTTPException(
            status_code=400,
            detail="Anlagenleistung (kWp) muss größer als 0 sein."
        )

    # An Community-Server senden — mit Kennung; bei HTTP 200 ist die Kennung der
    # Antwort bereits als `community_hash` gespeichert (N-833).
    try:
        response = await sende_datensatz(db, anlage_id, data, timeout=30.0)
    except httpx.TimeoutException:
        await log_activity(
            kategorie="community",
            aktion="Community-Sharing fehlgeschlagen",
            erfolg=False,
            details="Timeout — Server antwortet nicht",
            anlage_id=anlage_id,
            db=db,
        )
        raise HTTPException(
            status_code=504,
            detail="Community-Server antwortet nicht. Bitte später erneut versuchen."
        )
    except httpx.RequestError as e:
        await log_activity(
            kategorie="community",
            aktion="Community-Sharing fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
            anlage_id=anlage_id,
            db=db,
        )
        raise HTTPException(
            status_code=503,
            detail=f"Verbindung zum Community-Server fehlgeschlagen: {str(e)}"
        )

    if response is None:  # Anlage zwischenzeitlich gelöscht
        raise not_found("Anlage")
    if response.status_code == 200:
        result = response.json()
        anlage_hash = result.get("anlage_hash")

        # #387 Schritt 3: Ein Voll-Submit über den Knopf ist dasselbe
        # wie der automatische Nachsende-Lauf — beide schicken den
        # kompletten Verlauf im neuen Format. Wer hier gedrückt hat,
        # braucht den Hinweis nicht mehr.
        from backend.services.community_nachsenden import merke_gesendet

        await merke_gesendet(db, anlage_id)

        # N-523: der Server nennt übersprungene Monate im Klartext —
        # sie gehören ins Protokoll und in die Antwort, nicht ins Nichts.
        hinweise = [h for h in (result.get("hinweise") or []) if isinstance(h, str)]
        await log_activity(
            kategorie="community",
            aktion="Community-Daten geteilt",
            erfolg=True,
            details=f"{result.get('anzahl_monate', 0)} Monate"
            + (f" — {'; '.join(hinweise)}" if hinweise else ""),
            anlage_id=anlage_id,
            db=db,
        )
        return ShareResponse(
            success=True,
            message="Daten erfolgreich geteilt!",
            anlage_hash=anlage_hash,
            anzahl_monate=result.get("anzahl_monate"),
            hinweise=hinweise,
            benchmark=result.get("benchmark"),
        )
    elif response.status_code == 429:
        raise HTTPException(
            status_code=429,
            detail="Zu viele Anfragen. Bitte später erneut versuchen."
        )
    elif response.status_code == 400:
        error = response.json().get("detail", "Ungültige Daten")
        raise HTTPException(status_code=400, detail=error)
    elif response.status_code == 422:
        # FastAPI/Pydantic-Validierungsfehler — feldgenaues Detail
        # lesbar durchreichen statt nur "422" zu zeigen (#282).
        detail_raw = response.json().get("detail")
        if isinstance(detail_raw, list) and detail_raw:
            teile = []
            for f in detail_raw:
                loc = [str(p) for p in f.get("loc", []) if p != "body"]
                feld = " → ".join(loc)
                msg = f.get("msg", "ungültiger Wert")
                teile.append(f"{feld}: {msg}" if feld else msg)
            error = "Der Community-Server hat die Daten abgelehnt — " + "; ".join(teile)
        else:
            error = "Der Community-Server hat die Daten als ungültig abgewiesen."
        raise HTTPException(status_code=422, detail=error)
    else:
        raise HTTPException(
            status_code=502,
            detail=f"Community-Server Fehler: {response.status_code}"
        )


@router.get("/status")
async def get_community_status():
    """
    Prüft ob der Community-Server erreichbar ist.
    """
    try:
        async with community_client(timeout=10.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/health")

            if response.status_code == 200:
                return {
                    "online": True,
                    "url": COMMUNITY_SERVER_URL,
                    "version": response.json().get("version"),
                }
            else:
                return {
                    "online": False,
                    "url": COMMUNITY_SERVER_URL,
                    "error": f"Status {response.status_code}",
                }

    except Exception as e:
        return {
            "online": False,
            "url": COMMUNITY_SERVER_URL,
            "error": str(e),
        }


@router.get("/nachsende-status")
async def get_nachsende_status(db: AsyncSession = Depends(get_db)):
    """Wer muss seinen Datensatz einmal neu teilen? (#387 Schritt 3)

    Mit v4.0.22 gehen vier Felder erstmals mit — der PVGIS-Maßstab je Monat und
    je Jahr, die CO₂-Zahl nach eedcs Kanon und der gemessene Eigenverbrauch. Der
    Community-Server stellt seine Rangliste am **01.09.2026** darauf um.

    Anlagen mit ``community_auto_share`` senden einmalig von selbst nach
    (``services/community_nachsenden.py``, beim nächsten Start). Alle anderen
    stehen hier unter ``offen`` — für sie ist der Hinweis samt vorhandenem
    Teilen-Knopf gedacht, **kein** stiller Versand: sie haben dem automatischen
    Teilen nie zugestimmt.
    """
    from backend.services.community_nachsenden import nachsende_status

    return await nachsende_status(db)


def _nicht_mehr_geteilt(anlage: Anlage) -> None:
    """Zustand nach dem Löschen: keine Kennung, kein automatisches Teilen (N-833 Nachtrag)."""
    anlage.community_hash = None
    anlage.community_hash_ausstehend = None
    anlage.community_auto_share = False


@router.delete("/delete/{anlage_id}", response_model=DeleteResponse)
async def delete_from_community(
    anlage_id: int,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Löscht die geteilten Daten vom Community-Server.

    Verwendet den gespeicherten Anlage-Hash zur Authentifizierung.
    Nur wer die Daten geteilt hat, kann sie auch löschen.

    N-833 (Nachtrag, Entscheid Gernot 3.12.2026): nach dem Löschen sind beide Kennungen leer
    (`community_hash`, `community_hash_ausstehend`) und das automatische Teilen ist aus — sonst
    stünden die Daten nach dem nächsten Monatsabschluss bzw. Nachsende-Lauf wieder auf dem
    Server. Wer wieder teilen will, schaltet «Teilen» neu ein; das sendet mit neuer Kennung.
    Eine nur ausstehende Kennung (nie bestätigt) ist kein Teilen: 400 wie bisher.
    """
    # Anlage mit Hash laden
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage")

    if not anlage.community_hash:
        raise HTTPException(
            status_code=400,
            detail="Diese Anlage wurde noch nicht mit der Community geteilt."
        )

    # Delete-Request an Community-Server senden
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.delete(
                f"{COMMUNITY_SERVER_URL}/api/submit/{anlage.community_hash}"
            )

            if response.status_code == 200:
                result_data = response.json()

                _nicht_mehr_geteilt(anlage)
                await db.commit()

                await log_activity(
                    kategorie="community",
                    aktion="Community-Daten gelöscht",
                    erfolg=True,
                    details=f"{result_data.get('anzahl_geloeschte_monate', 0)} Monate entfernt",
                    anlage_id=anlage_id,
                    db=db,
                )
                return DeleteResponse(
                    success=True,
                    message=result_data.get("message", "Daten erfolgreich gelöscht."),
                    anzahl_geloeschte_monate=result_data.get("anzahl_geloeschte_monate", 0),
                )
            elif response.status_code == 404:
                # Daten wurden bereits gelöscht oder existieren nicht mehr
                _nicht_mehr_geteilt(anlage)
                await db.commit()

                return DeleteResponse(
                    success=True,
                    message="Daten waren bereits gelöscht oder nicht vorhanden.",
                    anzahl_geloeschte_monate=0,
                )
            elif response.status_code == 429:
                raise HTTPException(
                    status_code=429,
                    detail="Zu viele Anfragen. Bitte später erneut versuchen."
                )
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"Community-Server Fehler: {response.status_code}"
                )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Community-Server antwortet nicht. Bitte später erneut versuchen."
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Verbindung zum Community-Server fehlgeschlagen: {str(e)}"
        )


@router.get("/benchmark/monat/{jahr}/{monat}")
async def get_monatsbenchmark(jahr: int, monat: int):
    """Öffentlicher Community-Benchmark für einen bestimmten Monat — kein Hash nötig."""
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(
                f"{COMMUNITY_SERVER_URL}/api/benchmark/monat/{jahr}/{monat}"
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                raise HTTPException(status_code=404, detail="Keine Community-Daten für diesen Monat")
            else:
                raise HTTPException(status_code=response.status_code, detail="Community-Server Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Community-Server nicht erreichbar: {str(e)}")


@router.get("/benchmark/{anlage_id}")
async def get_community_benchmark(
    anlage_id: int,
    zeitraum: ZeitraumTyp = Query("letzte_12_monate", description="Vergleichszeitraum"),
    jahr: int | None = Query(None, ge=2010, le=2050, description="Jahr für zeitraum=jahr"),
    db: AsyncSession = Depends(get_db),
):
    """
    Ruft die erweiterten Benchmark-Daten vom Community-Server ab.

    WICHTIG: Nur verfügbar wenn die Anlage bereits mit der Community geteilt wurde!
    Dies stellt sicher, dass Nutzer erst beitragen müssen, bevor sie vergleichen können.

    Zeitraum-Optionen:
    - letzter_monat: Nur der Vormonat
    - letzte_12_monate: Die letzten 12 abgeschlossenen Monate (Standard)
    - letztes_vollstaendiges_jahr: Das letzte vollständige Kalenderjahr
    - jahr: Ein bestimmtes Jahr (Parameter 'jahr' erforderlich)
    - seit_installation: Alle Daten seit Installationsjahr
    """
    # Anlage laden und prüfen ob geteilt
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage")

    if not anlage.community_hash:
        raise HTTPException(
            status_code=403,
            detail="Community-Vergleich nur verfügbar wenn du deine Daten geteilt hast. "
                   "Teile zuerst deine Anlagendaten um Zugang zum Community-Benchmark zu erhalten."
        )

    # Benchmark vom Community-Server abrufen
    try:
        params = {"zeitraum": zeitraum}
        if jahr:
            params["jahr"] = jahr

        async with community_client(timeout=30.0) as client:
            response = await client.get(
                f"{COMMUNITY_SERVER_URL}/api/benchmark/anlage/{anlage.community_hash}",
                params=params,
            )

            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail="Anlagendaten nicht auf dem Community-Server gefunden. "
                           "Bitte teile deine Daten erneut."
                )
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"Community-Server Fehler: {response.status_code}"
                )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Community-Server antwortet nicht. Bitte später erneut versuchen."
        )
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Verbindung zum Community-Server fehlgeschlagen: {str(e)}"
        )


# =============================================================================
# Erweiterte Community-Statistiken (Phase 5)
# =============================================================================

@router.get("/statistics/global")
async def get_global_statistics():
    """
    Globale Community-Statistiken.
    Proxy zum Community-Server.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/statistics/global")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/statistics/monthly-averages")
async def get_monthly_averages(
    monate: int = Query(12, ge=1, le=60, description="Anzahl Monate"),
):
    """
    Monatliche Community-Durchschnitte.
    Proxy zum Community-Server.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(
                f"{COMMUNITY_SERVER_URL}/api/statistics/monthly-averages",
                params={"monate": monate}
            )
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/statistics/regional")
async def get_regional_statistics():
    """
    Regionale Statistiken (alle Bundesländer).
    Proxy zum Community-Server.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/statistics/regional")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/statistics/regional/{region}")
async def get_regional_details(region: str):
    """
    Details zu einer Region.
    Proxy zum Community-Server.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/statistics/regional/{region}")
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                raise not_found("Region")
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/statistics/distributions/{metric}")
async def get_distribution(
    metric: str,
    bins: int = Query(10, ge=5, le=50, description="Anzahl Bins"),
):
    """
    Verteilungsdaten für Histogramme.
    Metriken: kwp, spez_ertrag, speicher, autarkie
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(
                f"{COMMUNITY_SERVER_URL}/api/statistics/distributions/{metric}",
                params={"bins": bins}
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 400:
                raise HTTPException(status_code=400, detail="Ungültige Metrik")
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/statistics/rankings/{category}")
async def get_ranking(
    category: str,
    limit: int = Query(10, ge=5, le=50, description="Anzahl Einträge"),
):
    """
    Top-N Ranglisten.
    Kategorien: spez_ertrag, autarkie, eigenverbrauch
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(
                f"{COMMUNITY_SERVER_URL}/api/statistics/rankings/{category}",
                params={"limit": limit}
            )
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 400:
                raise HTTPException(status_code=400, detail="Ungültige Kategorie")
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


# =============================================================================
# Komponenten Deep-Dives
# =============================================================================

@router.get("/components/speicher/by-class")
async def get_speicher_by_class():
    """
    Speicher-Statistiken nach Kapazitätsklasse.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/components/speicher/by-class")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/components/waermepumpe/by-region")
async def get_waermepumpe_by_region():
    """
    Wärmepumpen-Statistiken nach Region.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/components/waermepumpe/by-region")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/components/waermepumpe/by-art")
async def get_waermepumpe_by_art():
    """
    Wärmepumpen-JAZ nach Bauart (Luft-Wasser, Sole-Wasser, Grundwasser, Luft-Luft).

    N-743 (12.10.2026): Der Client fragt diese Sicht seit v4.0.41 (06.09.2026) an
    (`communityApi.getWaermepumpeByArt`), der Proxy hatte die Route nie — die
    Anfrage landete im SPA-Catchall, `response.json()` warf, der Block «JAZ nach
    Bauart» fehlte stumm. Den Gleichlauf aller Client-Pfade mit den Proxy-Routen
    hält `tests/test_community_proxy_routen_client.py`.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/components/waermepumpe/by-art")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/components/eauto/by-usage")
async def get_eauto_by_usage():
    """
    E-Auto-Statistiken nach Nutzungsintensität.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/components/eauto/by-usage")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


# =============================================================================
# Trends
# =============================================================================

TrendPeriod = Literal["12_monate", "24_monate", "gesamt"]


# WICHTIG: Spezifische Route MUSS vor parametrisierter Route definiert werden!
@router.get("/trends/degradation")
async def get_degradation():
    """
    Degradations-Analyse nach Anlagenalter.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/trends/degradation")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/trends/{period}")
async def get_trends(period: TrendPeriod):
    """
    Zeitliche Trends der Community-Daten.
    """
    try:
        async with community_client(timeout=30.0) as client:
            response = await client.get(f"{COMMUNITY_SERVER_URL}/api/trends/{period}")
            if response.status_code == 200:
                return response.json()
            raise HTTPException(status_code=response.status_code, detail="Server-Fehler")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=str(e))
