"""
Anlagen API Routes

CRUD Endpoints für PV-Anlagen.
"""

from typing import Optional, Any
import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field, field_validator
from datetime import date

from backend.api.deps import get_db
from backend.core.exceptions import not_found
from backend.models.anlage import Anlage, AnlageFoto
from backend.services.prognose_router import pruefe_prognose_quelle
from backend.services.infothek_datei_service import verarbeite_bild, validiere_dateityp, ist_bild


# =============================================================================
# Pydantic Schemas
# =============================================================================

#: Länder, die eedc in der Anlagen-Auswahl anbietet. eedc rechnet außerhalb
#: Deutschlands mit denselben Formeln, aber Stromtarife, steuerliche
#: Behandlung und Förderungen sind Ländersache und werden **nicht** modelliert
#: — siehe „eedc außerhalb Deutschlands" im Einstellungs-Handbuch.
UNTERSTUETZTE_LAENDER = {"DE", "AT", "CH", "IT"}


class AnlageBase(BaseModel):
    """Basis-Schema für Anlage."""
    anlagenname: str = Field(..., min_length=1, max_length=255)
    leistung_kwp: float = Field(..., gt=0)
    installationsdatum: Optional[date] = None
    standort_land: Optional[str] = Field('DE', max_length=5, description="Land: DE, AT, CH oder IT")
    standort_plz: Optional[str] = Field(None, max_length=10)
    standort_ort: Optional[str] = Field(None, max_length=255)
    standort_strasse: Optional[str] = Field(None, max_length=255)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    ausrichtung: Optional[str] = Field(None, max_length=50)
    neigung_grad: Optional[float] = Field(None, ge=0, le=90)
    wechselrichter_hersteller: Optional[str] = Field(None, max_length=50, description="Wechselrichter-Hersteller für Discovery-Filter")
    # Home Assistant Sensor-Konfiguration
    ha_sensor_pv_erzeugung: Optional[str] = Field(None, max_length=255)
    ha_sensor_einspeisung: Optional[str] = Field(None, max_length=255)
    ha_sensor_netzbezug: Optional[str] = Field(None, max_length=255)
    ha_sensor_batterie_ladung: Optional[str] = Field(None, max_length=255)
    ha_sensor_batterie_entladung: Optional[str] = Field(None, max_length=255)
    # Erweiterte Stammdaten
    mastr_id: Optional[str] = Field(None, max_length=20, description="Marktstammdatenregister-ID der Anlage")
    versorger_daten: Optional[dict[str, Any]] = Field(None, description="Versorger und Zähler als JSON")
    # Wetterdaten-Provider
    wetter_provider: Optional[str] = Field(None, max_length=30, description="Wetterdaten-Provider (auto, brightsky, open-meteo, open-meteo-solar)")
    # Wettermodell für Solar-Prognose
    wetter_modell: Optional[str] = Field("auto", max_length=50, description="Wettermodell: auto, meteoswiss_icon_ch2, icon_d2, icon_eu, ecmwf_ifs04")
    # Steuerliche Behandlung
    steuerliche_behandlung: Optional[str] = Field("keine_ust", max_length=30, description="Steuerliche Behandlung: keine_ust oder regelbesteuerung")
    ust_satz_prozent: Optional[float] = Field(19.0, ge=0, le=30, description="USt-Satz in Prozent (DE: 19, AT: 20, CH: 8.1)")
    # Community
    community_hash: Optional[str] = Field(None, max_length=64, description="Hash für Community-Teilen (read-only)")
    community_auto_share: Optional[bool] = Field(False, description="Monatsdaten nach Abschluss automatisch an Community senden")
    # Energiefluss-Anzeige
    netz_puffer_w: Optional[int] = Field(100, ge=0, le=1000, description="Netz-Puffer in Watt: unterhalb wird Balance (grün) angezeigt")
    # Prognosequelle pro Anlage
    prognose_quelle: Optional[str] = Field("eedc", max_length=30, description="Prognosequelle: eedc (Default, mit Lernfaktor), solcast (pur), sfml (pur, nur HA), noxcast (pur, nur HA)")
    # §51 EEG: Wegfall der Einspeisevergütung in Negativpreis-Stunden (manueller Schalter)
    unterliegt_eeg_51: Optional[bool] = Field(False, description="§51 EEG: Einspeisevergütung entfällt in Stunden mit negativem Börsenpreis (nur Neuanlagen ab Solarpaket I). Default aus.")
    # Günstig-Schwelle der Börsenpreis-Sensoren (HA-Export)
    guenstig_schwelle_prozent: Optional[float] = Field(10.0, ge=0, le=50, description="Günstig-Schwelle: Preis muss mind. X % unter dem Tagesdurchschnitt (ohne 3 Peak-Stunden) liegen. Default 10.")


class AnlageCreate(AnlageBase):
    """Schema für Anlage-Erstellung."""
    # community_hash wird nicht bei Create akzeptiert (nur über Community-API gesetzt)
    community_hash: None = None

    # K3-1: nur die Schreib-Schemas prüfen den Wert — ``AnlageResponse`` erbt ``AnlageBase`` und muss einen
    # unbekannten Bestandswert weiter lesen können (der Resolver macht daraus «eedc mit Hinweis»).
    _prognose_quelle_zulaessig = field_validator("prognose_quelle")(pruefe_prognose_quelle)


class AnlageUpdate(BaseModel):
    """Schema für Anlage-Update (alle Felder optional)."""
    anlagenname: Optional[str] = Field(None, min_length=1, max_length=255)
    leistung_kwp: Optional[float] = Field(None, gt=0)
    installationsdatum: Optional[date] = None
    standort_land: Optional[str] = Field(None, max_length=5)
    standort_plz: Optional[str] = Field(None, max_length=10)
    standort_ort: Optional[str] = Field(None, max_length=255)
    standort_strasse: Optional[str] = Field(None, max_length=255)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    ausrichtung: Optional[str] = Field(None, max_length=50)
    neigung_grad: Optional[float] = Field(None, ge=0, le=90)
    wechselrichter_hersteller: Optional[str] = Field(None, max_length=50)
    ha_sensor_pv_erzeugung: Optional[str] = Field(None, max_length=255)
    ha_sensor_einspeisung: Optional[str] = Field(None, max_length=255)
    ha_sensor_netzbezug: Optional[str] = Field(None, max_length=255)
    ha_sensor_batterie_ladung: Optional[str] = Field(None, max_length=255)
    ha_sensor_batterie_entladung: Optional[str] = Field(None, max_length=255)
    mastr_id: Optional[str] = Field(None, max_length=20)
    versorger_daten: Optional[dict[str, Any]] = None
    wetter_provider: Optional[str] = Field(None, max_length=30)
    wetter_modell: Optional[str] = Field(None, max_length=50)
    steuerliche_behandlung: Optional[str] = Field(None, max_length=30)
    ust_satz_prozent: Optional[float] = Field(None, ge=0, le=30)
    community_auto_share: Optional[bool] = None
    netz_puffer_w: Optional[int] = Field(None, ge=0, le=1000)
    prognose_quelle: Optional[str] = Field(None, max_length=30)
    unterliegt_eeg_51: Optional[bool] = None
    guenstig_schwelle_prozent: Optional[float] = Field(None, ge=0, le=50)

    _prognose_quelle_zulaessig = field_validator("prognose_quelle")(pruefe_prognose_quelle)


class SensorConfigUpdate(BaseModel):
    """Schema für Sensor-Konfiguration Update."""
    pv_erzeugung: Optional[str] = Field(None, max_length=255)
    einspeisung: Optional[str] = Field(None, max_length=255)
    netzbezug: Optional[str] = Field(None, max_length=255)
    batterie_ladung: Optional[str] = Field(None, max_length=255)
    batterie_entladung: Optional[str] = Field(None, max_length=255)


class SensorConfigResponse(BaseModel):
    """Schema für Sensor-Konfiguration Response."""
    pv_erzeugung: Optional[str] = None
    einspeisung: Optional[str] = None
    netzbezug: Optional[str] = None
    batterie_ladung: Optional[str] = None
    batterie_entladung: Optional[str] = None


class GeocodeResponse(BaseModel):
    """Schema für Geocoding Response."""
    latitude: float
    longitude: float
    display_name: str
    #: Ländercode aus der Nominatim-Antwort (``DE``/``AT``/``CH``/``IT``), sonst
    #: ``None``. Bis v4.0.20 wurde er angefordert (`addressdetails=1`) und
    #: verworfen — die Oberfläche setzte danach unverändert „Deutschland",
    #: auch für einen österreichischen Ort (#386). Nur unterstützte Länder
    #: werden gemeldet: ein Treffer außerhalb DACH/IT soll die Auswahl nicht
    #: auf einen Wert stellen, den eedc gar nicht anbietet.
    erkanntes_land: Optional[str] = None


class AnlageResponse(AnlageBase):
    """Schema für Anlage-Response."""
    id: int

    class Config:
        from_attributes = True


# =============================================================================
# Router
# =============================================================================

router = APIRouter()


@router.get("/", response_model=list[AnlageResponse])
async def list_anlagen(db: AsyncSession = Depends(get_db)):
    """
    Gibt alle Anlagen zurück.

    Returns:
        list[AnlageResponse]: Liste aller Anlagen
    """
    result = await db.execute(select(Anlage).order_by(Anlage.anlagenname))
    anlagen = result.scalars().all()
    return anlagen


@router.get("/{anlage_id}", response_model=AnlageResponse)
async def get_anlage(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """
    Gibt eine einzelne Anlage zurück.

    Args:
        anlage_id: ID der Anlage

    Returns:
        AnlageResponse: Die Anlage

    Raises:
        404: Anlage nicht gefunden
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage", anlage_id)

    return anlage


@router.post("/", response_model=AnlageResponse, status_code=status.HTTP_201_CREATED)
async def create_anlage(data: AnlageCreate, db: AsyncSession = Depends(get_db, scope="function")):
    """
    Erstellt eine neue Anlage.

    Args:
        data: Anlagen-Daten

    Returns:
        AnlageResponse: Die erstellte Anlage
    """
    # N-883: eine einmal vergebene Anlagen-Nummer kommt nie wieder (``core/nummernvergabe.py``).
    from backend.core.nummernvergabe import mit_nummer
    anlage = await mit_nummer(db, Anlage(**data.model_dump()))
    await db.flush()
    await db.refresh(anlage)
    return anlage


@router.put("/{anlage_id}", response_model=AnlageResponse)
async def update_anlage(anlage_id: int, data: AnlageUpdate, db: AsyncSession = Depends(get_db, scope="function")):
    """
    Aktualisiert eine Anlage.

    Args:
        anlage_id: ID der Anlage
        data: Zu aktualisierende Felder

    Returns:
        AnlageResponse: Die aktualisierte Anlage

    Raises:
        404: Anlage nicht gefunden
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage", anlage_id)

    # Nur übergebene Felder aktualisieren
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(anlage, field, value)

    await db.flush()
    await db.refresh(anlage)
    return anlage


@router.delete("/{anlage_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_anlage(anlage_id: int, db: AsyncSession = Depends(get_db, scope="function")):
    """
    Löscht eine Anlage.

    Args:
        anlage_id: ID der Anlage

    Raises:
        404: Anlage nicht gefunden
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage", anlage_id)

    # 4.12.2026: die MQTT-Sensoren der Anlage gehen mit (derselbe Weg wie «MQTT-Sensoren entfernen»); vor dem Löschen,
    # die Belegung braucht ihre Komponenten. Ein nicht erreichbarer Broker hält das Löschen nicht auf.
    from backend.services.ha_mqtt_sync import sensoren_der_geloeschten_anlage_zuruecknehmen
    await sensoren_der_geloeschten_anlage_zuruecknehmen(db, anlage)

    from backend.core.nummernvergabe import stand_merken
    await stand_merken(db)   # N-883: die Nummer der Anlage und ihrer Geräte kommt nach dem Löschen nicht wieder
    await db.delete(anlage)
    from backend.services.snapshot.gehaltene_tage import loeschen as gehaltene_tage_loeschen
    await gehaltene_tage_loeschen(db, anlage_id)   # «Ein Sensor je Feld» 4b: Vermerk der gehaltenen Tage mit


@router.get("/{anlage_id}/sensors", response_model=SensorConfigResponse)
async def get_sensor_config(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """
    Gibt die HA-Sensor-Konfiguration einer Anlage zurück.

    Args:
        anlage_id: ID der Anlage

    Returns:
        SensorConfigResponse: Die Sensor-Konfiguration
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage", anlage_id)

    return SensorConfigResponse(
        pv_erzeugung=anlage.ha_sensor_pv_erzeugung,
        einspeisung=anlage.ha_sensor_einspeisung,
        netzbezug=anlage.ha_sensor_netzbezug,
        batterie_ladung=anlage.ha_sensor_batterie_ladung,
        batterie_entladung=anlage.ha_sensor_batterie_entladung,
    )


@router.patch("/{anlage_id}/sensors", response_model=SensorConfigResponse)
async def update_sensor_config(
    anlage_id: int,
    data: SensorConfigUpdate,
    db: AsyncSession = Depends(get_db, scope="function")
):
    """
    Aktualisiert die HA-Sensor-Konfiguration einer Anlage.

    Args:
        anlage_id: ID der Anlage
        data: Sensor-Konfiguration

    Returns:
        SensorConfigResponse: Die aktualisierte Konfiguration
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage", anlage_id)

    # Sensor-Felder aktualisieren
    if data.pv_erzeugung is not None:
        anlage.ha_sensor_pv_erzeugung = data.pv_erzeugung or None
    if data.einspeisung is not None:
        anlage.ha_sensor_einspeisung = data.einspeisung or None
    if data.netzbezug is not None:
        anlage.ha_sensor_netzbezug = data.netzbezug or None
    if data.batterie_ladung is not None:
        anlage.ha_sensor_batterie_ladung = data.batterie_ladung or None
    if data.batterie_entladung is not None:
        anlage.ha_sensor_batterie_entladung = data.batterie_entladung or None

    await db.flush()
    await db.refresh(anlage)

    return SensorConfigResponse(
        pv_erzeugung=anlage.ha_sensor_pv_erzeugung,
        einspeisung=anlage.ha_sensor_einspeisung,
        netzbezug=anlage.ha_sensor_netzbezug,
        batterie_ladung=anlage.ha_sensor_batterie_ladung,
        batterie_entladung=anlage.ha_sensor_batterie_entladung,
    )


@router.get("/geocode/lookup", response_model=GeocodeResponse)
async def geocode_address(
    plz: str,
    ort: Optional[str] = None,
    land: Optional[str] = None,
    strasse: Optional[str] = None,
):
    """
    Ermittelt Koordinaten aus PLZ/Ort via OpenStreetMap Nominatim.

    Args:
        plz: Postleitzahl
        ort: Ortsname (optional, verbessert Genauigkeit)
        land: Land (default: Germany)
        strasse: Straße + Hausnummer (optional, D2 2026-07-18 — nutzt das bis
            dahin vom Geocoding ignorierte `standort_strasse`; Nominatim
            versteht „Musterweg 12" vorangestellt)

    Returns:
        GeocodeResponse: Koordinaten und Anzeigename

    Raises:
        404: Keine Koordinaten gefunden
        503: Geocoding-Service nicht erreichbar
    """
    # Nominatim API URL
    base_url = "https://nominatim.openstreetmap.org/search"

    # Query aufbauen (Straße zuerst — präzisiert den Treffer)
    #
    # #386: `land` ist NICHT mehr mit „Germany" vorbelegt. Der Default stand
    # bis v4.0.20 in der Signatur und wurde hier an die Suchanfrage gehängt —
    # eedc suchte einen österreichischen Ort also aktiv „…, Germany". Ohne
    # Angabe sucht Nominatim jetzt ohne Länderzusatz; die PLZ entscheidet.
    query_parts = [strasse] if strasse else []
    query_parts.append(plz)
    if ort:
        query_parts.append(ort)
    if land:
        query_parts.append(land)

    params = {
        "q": ", ".join(query_parts),
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
    }

    headers = {
        "User-Agent": "eedc-HomeAssistant/0.8.0 (PV-Anlagen-Verwaltung)"
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(base_url, params=params, headers=headers, timeout=10.0)
            response.raise_for_status()
            results = response.json()

        if not results:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Keine Koordinaten für PLZ {plz} gefunden"
            )

        result = results[0]
        # `addressdetails=1` wurde immer schon angefordert — jetzt wird die
        # Antwort auch gelesen (#386).
        code = (result.get("address") or {}).get("country_code") or ""
        erkanntes_land = code.upper() if code.upper() in UNTERSTUETZTE_LAENDER else None
        return GeocodeResponse(
            latitude=float(result["lat"]),
            longitude=float(result["lon"]),
            display_name=result.get("display_name", f"{plz}, {land or ''}".rstrip(", ")),
            erkanntes_land=erkanntes_land,
        )

    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Geocoding-Service nicht erreichbar: {str(e)}"
        )


# =============================================================================
# Anlagenfoto (Phase 4 — Anlagendokumentation Titelseite)
# =============================================================================

MAX_FOTO_UPLOAD_BYTES = 50 * 1024 * 1024  # Grenze vor Resize


@router.post("/{anlage_id}/foto", status_code=status.HTTP_201_CREATED)
async def upload_anlagenfoto(
    anlage_id: int,
    datei: UploadFile = File(...),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Lädt das Hauptfoto der Anlage hoch (ersetzt ggf. ein vorhandenes)."""
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    mime_type = datei.content_type or "application/octet-stream"
    if not ist_bild(mime_type):
        raise HTTPException(
            status_code=400,
            detail="Nur Bilder erlaubt (JPEG, PNG, HEIC).",
        )

    raw = await datei.read(MAX_FOTO_UPLOAD_BYTES + 1)
    if len(raw) > MAX_FOTO_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Datei zu groß (max. 50 MB).")

    try:
        bild_daten, thumbnail_daten, out_mime = verarbeite_bild(raw, mime_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    existing = await db.execute(
        select(AnlageFoto).where(AnlageFoto.anlage_id == anlage_id)
    )
    foto = existing.scalar_one_or_none()
    if foto:
        foto.dateiname = datei.filename or "anlagenfoto.jpg"
        foto.mime_type = out_mime
        foto.daten = bild_daten
        foto.thumbnail = thumbnail_daten
    else:
        foto = AnlageFoto(
            anlage_id=anlage_id,
            dateiname=datei.filename or "anlagenfoto.jpg",
            mime_type=out_mime,
            daten=bild_daten,
            thumbnail=thumbnail_daten,
        )
        db.add(foto)

    await db.commit()
    return {"ok": True, "bytes": len(bild_daten)}


@router.get("/{anlage_id}/foto")
async def get_anlagenfoto(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """Liefert das Anlagenfoto in voller Auflösung."""
    result = await db.execute(
        select(AnlageFoto).where(AnlageFoto.anlage_id == anlage_id)
    )
    foto = result.scalar_one_or_none()
    if not foto:
        raise HTTPException(status_code=404, detail="Kein Anlagenfoto hinterlegt")
    return Response(content=foto.daten, media_type=foto.mime_type)


@router.get("/{anlage_id}/foto/thumb")
async def get_anlagenfoto_thumb(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """Liefert das Thumbnail des Anlagenfotos."""
    result = await db.execute(
        select(AnlageFoto).where(AnlageFoto.anlage_id == anlage_id)
    )
    foto = result.scalar_one_or_none()
    if not foto:
        raise HTTPException(status_code=404, detail="Kein Anlagenfoto hinterlegt")
    return Response(content=foto.thumbnail, media_type="image/jpeg")


@router.delete("/{anlage_id}/foto", status_code=status.HTTP_204_NO_CONTENT)
async def delete_anlagenfoto(anlage_id: int, db: AsyncSession = Depends(get_db, scope="function")):
    """Entfernt das Anlagenfoto."""
    result = await db.execute(
        select(AnlageFoto).where(AnlageFoto.anlage_id == anlage_id)
    )
    foto = result.scalar_one_or_none()
    if not foto:
        raise HTTPException(status_code=404, detail="Kein Anlagenfoto hinterlegt")
    await db.delete(foto)
    await db.commit()
