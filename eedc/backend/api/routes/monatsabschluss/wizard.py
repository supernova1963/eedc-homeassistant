"""
Monatsabschluss API — Wizard-Save-Pfad.

POST /{anlage_id}/{jahr}/{monat}  — Speichert Wizard-Eingabe via
                                     Provenance-Resolver (manual:form).

Background-Task `_post_save_hintergrund` triggert nach erfolgreichem
Save:
  1. MQTT Publish (final_month_data)
  2. Energie-Profil Auto-Aggregation (services/monatsabschluss_aggregator.py)
  3. Community Auto-Share (falls aktiviert)
"""

from datetime import date as _date  # noqa: F401
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exceptions import not_found
from backend.core.database import async_session_maker, get_db
from backend.core.field_definitions import ALLE_MONATSDATEN_FELDNAMEN
from backend.models.anlage import Anlage
from backend.models.investition import InvestitionMonatsdaten
from backend.models.monatsdaten import Monatsdaten
from backend.services.activity_service import log_activity
from backend.services.emob_netz_rest import ziehe_wallbox_netz_nach
from backend.utils.sonstige_positionen import ist_gueltige_position
from backend.services.ha_mqtt_sync import get_ha_mqtt_sync_service
from backend.services.provenance import (
    gepruefte_ableitung,
    write_json_subkey_with_provenance,
    write_with_provenance,
)
from backend.services.vorschlag_service import VorschlagService

from ._shared import (
    MONAT_NAMEN,
    WarnungResponse,
    _warnung_to_response,
    logger,
)

router = APIRouter()

# Wizard-Save ist User-Eingabe = `manual:form`. Auto-Aggregation läuft danach
# im Background-Task (services/monatsabschluss_aggregator.py).
_WIZARD_WRITER = "monatsabschluss_wizard"


def _ist_lock_fehler(exc: Exception) -> bool:
    """Erkennt SQLite `database is locked`-Fehler unabhängig von Wrapping.

    SQLAlchemy wickelt `sqlite3.OperationalError` in `OperationalError`;
    der Lock-Hinweis liegt als String im `__cause__`/`orig`-Attribut oder
    direkt im `str(exc)`. Wir matchen tolerant.
    """
    msg = (str(exc) + " " + str(getattr(exc, "orig", ""))).lower()
    return "database is locked" in msg


def _wizard_save_fehler(exc: Exception, kontext: str) -> HTTPException:
    """Übersetzt Save-Fehler in eine User-freundliche HTTPException.

    Bei SQLite-Lock (parallele Aggregator-/Snapshot-Schreiber, siehe #291)
    gibt es 503 + Retry-Hinweis statt SQL-Dump. Sonst 500 wie bisher.
    """
    if _ist_lock_fehler(exc):
        return HTTPException(
            status_code=503,
            detail=(
                "Datenbank ist gerade durch eine Hintergrund-Aggregation belegt. "
                "Bitte in 10-20 Sekunden erneut speichern. "
                "(Tipp: Wenn gerade ein Cloud-Import oder Vollbackfill läuft, "
                "kurz warten, bis er fertig ist.)"
            ),
        )
    return HTTPException(status_code=500, detail=f"{kontext}: {exc}")


# =============================================================================
# Pydantic-Models — wizard-spezifisch
# =============================================================================

class FeldWert(BaseModel):
    """Wert für ein Feld.

    ``abgeleitet`` meldet der Client, wenn der gespeicherte Wert ein
    **zerlegter Anlagen-Gesamtwert** ist — also der übernommene Vorschlag aus
    Connector oder Cloud-Import, den das Backend nach kWp bzw. Kapazität auf
    mehrere Geräte aufgeteilt hat (#352). Nur der Client weiß das: er zeigt
    Label und Konfidenz des Vorschlags an und sieht, ob der Anwender ihn
    übernommen oder eine eigene Zahl getippt hat. Ohne die Angabe sähe die
    Lesezeit einen gerechneten Wert als Gerätemessung — inklusive
    String-Ranking und grünem Daten-Checker.

    Optional: ältere Clients senden das Feld nicht, ihre Werte gelten wie
    bisher als gemessen.
    """
    feld: str
    wert: float
    abgeleitet: Optional[str] = None


class InvestitionWerte(BaseModel):
    """Werte für eine Investition."""
    investition_id: int
    felder: list[FeldWert]
    sonstige_positionen: Optional[list[dict]] = None  # Strukturierte Erträge & Ausgaben


class MonatsabschlussInput(BaseModel):
    """Eingabedaten für den Monatsabschluss."""
    # Basis-Zählerdaten
    # HINWEIS: direktverbrauch_kwh wird automatisch berechnet (PV-Erzeugung - Einspeisung)
    einspeisung_kwh: Optional[float] = None
    netzbezug_kwh: Optional[float] = None
    globalstrahlung_kwh_m2: Optional[float] = None
    sonnenstunden: Optional[float] = None
    durchschnittstemperatur: Optional[float] = None

    # Optionale manuelle Felder (nicht aus HA)
    netzbezug_durchschnittspreis_cent: Optional[float] = None
    einspeise_durchschnittspreis_cent: Optional[float] = None  # #392 variable Vergütung
    kraftstoffpreis_euro: Optional[float] = None  # €/L Monatsdurchschnitt
    gaspreis_cent_kwh: Optional[float] = None  # ct/kWh Endpreis Gas/Öl für WP-Vergleich
    sonderkosten_euro: Optional[float] = None
    sonderkosten_beschreibung: Optional[str] = None
    notizen: Optional[str] = None

    # Investitionen
    investitionen: list[InvestitionWerte] = []

    # Datenquelle (z.B. "mqtt_inbound", "cloud_import", "ha_statistics")
    datenquelle: Optional[str] = None


class MonatsabschlussResult(BaseModel):
    """Ergebnis des Monatsabschlusses."""
    success: bool
    message: str
    monatsdaten_id: Optional[int] = None
    investition_monatsdaten_ids: list[int] = []
    warnungen: list[WarnungResponse] = []


# =============================================================================
# Background-Task
# =============================================================================

# Größenart je Feld des MQTT-Monatsdaten-Payloads (N-54). Steht hier, direkt
# neben der Stelle, die die Felder auswählt (s. `monatsdaten_dict` unten) —
# wer ein Feld aufnimmt, sieht die Einheit daneben. `jahr`/`monat` sind ganze
# Zahlen und gehen ohnehin unverändert durch.
MONATSDATEN_MQTT_EINHEITEN = {
    "einspeisung_kwh": "kWh",
    "netzbezug_kwh": "kWh",
}


async def _post_save_hintergrund(
    anlage_id: int,
    jahr: int,
    monat: int,
    monatsdaten_dict: dict,
    community_auto_share: bool,
    community_hash: str | None,
) -> None:
    """MQTT-Publish, Energie-Profil-Auto-Aggregation und Community Auto-Share im Hintergrund."""
    from backend.services.monatsabschluss_aggregator import (
        run_post_monatsabschluss_aggregation,
    )

    # 1. MQTT Publish
    mqtt_sync = get_ha_mqtt_sync_service()
    try:
        await mqtt_sync.publish_final_month_data(
            anlage_id, jahr, monat, monatsdaten_dict,
            einheiten=MONATSDATEN_MQTT_EINHEITEN,
        )
    except Exception as e:
        logger.warning(f"MQTT-Publish fehlgeschlagen: {type(e).__name__}: {e}")

    # 2. Energie-Profil: Closing-Month-Backfill + Rollup + einmaliger Auto-Vollbackfill
    async with async_session_maker() as db:
        result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
        anlage = result.scalar_one_or_none()
        if anlage is None:
            return

        await run_post_monatsabschluss_aggregation(anlage, jahr, monat, db)

    # 3. Community Auto-Share
    if community_auto_share:
        async with async_session_maker() as db:
            try:
                from backend.services.community_service import COMMUNITY_SERVER_URL, prepare_community_data
                from backend.services.community_client import community_client
                share_data = await prepare_community_data(db, anlage_id)
                if share_data and share_data.get("monatswerte"):
                    async with community_client(timeout=15.0) as client:
                        resp = await client.post(f"{COMMUNITY_SERVER_URL}/api/submit", json=share_data)
                        if resp.status_code == 200:
                            result_data = resp.json()
                            if result_data.get("anlage_hash") and not community_hash:
                                result2 = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
                                anlage_obj = result2.scalar_one_or_none()
                                if anlage_obj:
                                    anlage_obj.community_hash = result_data["anlage_hash"]
                                    await db.commit()
                            hinweise = result_data.get("hinweise") or []
                            if hinweise:
                                # N-523: ein übersprungener Monat ist kein Fehler des
                                # Submits, aber eine Nachricht an den Anwender.
                                logger.warning(
                                    "Auto-Share für Anlage %s mit Hinweisen: %s",
                                    anlage_id, "; ".join(str(h) for h in hinweise),
                                )
                            logger.info(f"Auto-Share für Anlage {anlage_id} erfolgreich")
                        else:
                            logger.warning(f"Auto-Share HTTP {resp.status_code}: {resp.text[:200]}")
            except Exception as e:
                logger.warning(f"Auto-Share fehlgeschlagen: {type(e).__name__}: {e}")


# =============================================================================
# Endpoint
# =============================================================================

@router.post("/{anlage_id}/{jahr}/{monat}", response_model=MonatsabschlussResult)
async def save_monatsabschluss(
    anlage_id: int,
    jahr: int,
    monat: int,
    daten: MonatsabschlussInput,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    Speichert Monatsdaten.

    Ablauf:
    1. Validierung + Plausibilitätsprüfung
    2. Speichern in Monatsdaten + InvestitionMonatsdaten
    3. Optional: Startwerte für nächsten Monat auf MQTT publizieren
    """
    logger.info(
        f"Monatsabschluss speichern: Anlage {anlage_id}, {monat:02d}/{jahr}, "
        f"Basis: einspeisung={daten.einspeisung_kwh}, netzbezug={daten.netzbezug_kwh}, "
        f"Investitionen: {len(daten.investitionen)} Stück"
    )
    for inv_w in daten.investitionen:
        logger.info(
            f"  Investition {inv_w.investition_id}: "
            f"{len(inv_w.felder)} Felder [{', '.join(f'{f.feld}={f.wert}' for f in inv_w.felder)}]"
        )

    # Anlage laden
    result = await db.execute(
        select(Anlage).where(Anlage.id == anlage_id)
    )
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    vorschlag_service = VorschlagService(db)
    alle_warnungen: list[WarnungResponse] = []

    # Plausibilität prüfen
    for feld in ["einspeisung_kwh", "netzbezug_kwh"]:
        wert = getattr(daten, feld, None)
        if wert is not None:
            warnungen = await vorschlag_service.pruefe_plausibilitaet(
                anlage_id, feld, wert, jahr, monat
            )
            alle_warnungen.extend([_warnung_to_response(w) for w in warnungen])

    # Monatsdaten erstellen oder aktualisieren
    md_result = await db.execute(
        select(Monatsdaten)
        .where(and_(
            Monatsdaten.anlage_id == anlage_id,
            Monatsdaten.jahr == jahr,
            Monatsdaten.monat == monat,
        ))
    )
    monatsdaten = md_result.scalar_one_or_none()

    if not monatsdaten:
        monatsdaten = Monatsdaten(
            anlage_id=anlage_id,
            jahr=jahr,
            monat=monat,
        )
        db.add(monatsdaten)
        try:
            await db.flush()  # ID benötigt für Provenance-Audit-Log-Eintrag
        except Exception as e:
            logger.error(f"Monatsabschluss flush Monatsdaten fehlgeschlagen: {type(e).__name__}: {e}")
            raise _wizard_save_fehler(e, "Fehler beim Speichern der Monatsdaten")

    # Basis-Felder generisch aus Registry setzen — durch den Provenance-Resolver,
    # damit manuelle Wizard-Eingaben gegen frühere Cloud/HA-Stats/legacy-Werte
    # gewinnen (Source `manual:form`, Stufe 1).
    # direktverbrauch_kwh wird automatisch berechnet (PV-Erzeugung - Einspeisung)
    for feld in ALLE_MONATSDATEN_FELDNAMEN:
        wert = getattr(daten, feld, None)
        if wert is None:
            continue
        await write_with_provenance(
            db, monatsdaten, feld, wert,
            source="manual:form", writer=_WIZARD_WRITER,
        )
    if daten.datenquelle:
        # `datenquelle` ist Metadata-Feld (welcher Wizard-Pfad wurde benutzt) —
        # kein eigener Provenance-Eintrag nötig.
        monatsdaten.datenquelle = daten.datenquelle

    try:
        await db.flush()
    except Exception as e:
        logger.error(f"Monatsabschluss flush Monatsdaten fehlgeschlagen: {type(e).__name__}: {e}")
        raise _wizard_save_fehler(e, "Fehler beim Speichern der Monatsdaten")
    monatsdaten_id = monatsdaten.id

    # Investition-Monatsdaten speichern
    inv_ids: list[int] = []
    for inv_werte in daten.investitionen:
        # Bestehenden Datensatz suchen oder neu erstellen
        imd_result = await db.execute(
            select(InvestitionMonatsdaten)
            .where(and_(
                InvestitionMonatsdaten.investition_id == inv_werte.investition_id,
                InvestitionMonatsdaten.jahr == jahr,
                InvestitionMonatsdaten.monat == monat,
            ))
        )
        imd = imd_result.scalar_one_or_none()

        if not imd:
            imd = InvestitionMonatsdaten(
                investition_id=inv_werte.investition_id,
                jahr=jahr,
                monat=monat,
                verbrauch_daten={},
            )
            db.add(imd)
            try:
                await db.flush()  # ID für Provenance-Audit-Log-Eintrag
            except Exception as e:
                logger.error(f"Monatsabschluss flush Investition {inv_werte.investition_id} fehlgeschlagen: {type(e).__name__}: {e}")
                raise _wizard_save_fehler(
                    e, f"Fehler beim Speichern der Investition {inv_werte.investition_id}"
                )

        # Felder in verbrauch_daten via Resolver — pro Sub-Key, damit ein
        # paralleler Cloud-Sync die manuell gepflegten Felder NICHT
        # überschreiben kann (P3 Akzeptanz Risiko #1).
        # Rejected Writes sammeln (FrodoVDR #251 Folge): bisher gingen
        # Schreibversuche, die wegen höherwertiger bestehender Quelle
        # abgelehnt wurden, still durch — User sah „erfolgreich gespeichert"
        # aber Werte unverändert. Jetzt: rejected_fields → Warnung im Result.
        inv_label = f"Investition {inv_werte.investition_id}"
        for feld_wert in inv_werte.felder:
            res = await write_json_subkey_with_provenance(
                db, imd, "verbrauch_daten", feld_wert.feld, feld_wert.wert,
                source="manual:form", writer=_WIZARD_WRITER,
                abgeleitet=gepruefte_ableitung(feld_wert.abgeleitet),
            )
            if not res.applied and res.decision == "rejected_lower_priority":
                alle_warnungen.append(WarnungResponse(
                    typ="schreibschutz_aktiv",
                    schwere="warning",
                    meldung=(
                        f"{inv_label} – {feld_wert.feld}: Eintrag wurde nicht "
                        f"übernommen, weil bereits ein Wert höherer Quelle "
                        f"({res.conflicting_source}) existiert."
                    ),
                    details={
                        "investition_id": inv_werte.investition_id,
                        "feld": feld_wert.feld,
                        "konflikt_quelle": res.conflicting_source,
                        "hinweis": (
                            "Das ist die vom Resolver vorgesehene Quellen-"
                            "Rangfolge: ein bereits vorhandener Wert aus einer "
                            "höherprioren Quelle wird durch eine manuelle Eingabe "
                            "nicht überschrieben."
                        ),
                    },
                ))
        # N8: die Wallbox hat kein Netz-Feld — eine gespeicherte Netz-Ladung folgt Ladung − PV.
        await ziehe_wallbox_netz_nach(
            db, imd, [f.feld for f in inv_werte.felder], source="manual:form", writer=_WIZARD_WRITER,
        )

        # Sonstige Positionen (Erträge & Ausgaben) — landen als ein Sub-Key
        # mit Listen-Wert, ebenfalls über den Resolver.
        if inv_werte.sonstige_positionen is not None:
            # 0-€-Positionen mit Bezeichnung sind legitim (siehe
            # ist_gueltige_position-Docstring + rilmor-mhrs #286).
            gueltige = [
                p for p in inv_werte.sonstige_positionen
                if ist_gueltige_position(p)
            ]
            res = await write_json_subkey_with_provenance(
                db, imd, "verbrauch_daten", "sonstige_positionen", gueltige,
                source="manual:form", writer=_WIZARD_WRITER,
            )
            if not res.applied and res.decision == "rejected_lower_priority":
                alle_warnungen.append(WarnungResponse(
                    typ="schreibschutz_aktiv",
                    schwere="warning",
                    meldung=(
                        f"{inv_label} – Sonstige Positionen: Eintrag wurde nicht "
                        f"übernommen, weil bereits ein Wert höherer Quelle "
                        f"({res.conflicting_source}) existiert."
                    ),
                    details={
                        "investition_id": inv_werte.investition_id,
                        "feld": "sonstige_positionen",
                        "konflikt_quelle": res.conflicting_source,
                    },
                ))

        try:
            await db.flush()
        except Exception as e:
            logger.error(f"Monatsabschluss flush Investition {inv_werte.investition_id} fehlgeschlagen: {type(e).__name__}: {e}")
            raise _wizard_save_fehler(
                e, f"Fehler beim Speichern der Investition {inv_werte.investition_id}"
            )
        inv_ids.append(imd.id)

    try:
        await db.commit()
    except Exception as e:
        logger.error(f"Monatsabschluss commit fehlgeschlagen: {type(e).__name__}: {e}")
        raise _wizard_save_fehler(e, "Fehler beim Commit")

    # MQTT, Energie-Profil Rollup und Community Auto-Share im Hintergrund
    background_tasks.add_task(
        _post_save_hintergrund,
        anlage_id=anlage_id,
        jahr=jahr,
        monat=monat,
        # Feldauswahl des MQTT-Payloads — Einheiten dazu in
        # MONATSDATEN_MQTT_EINHEITEN (N-54).
        monatsdaten_dict={
            "jahr": jahr,
            "monat": monat,
            "einspeisung_kwh": daten.einspeisung_kwh,
            "netzbezug_kwh": daten.netzbezug_kwh,
        },
        community_auto_share=bool(anlage.community_auto_share),
        community_hash=anlage.community_hash,
    )

    await log_activity(
        kategorie="monatsabschluss",
        aktion=f"Monatsabschluss {MONAT_NAMEN[monat]} {jahr} gespeichert",
        erfolg=True,
        anlage_id=anlage_id,
        db=db,
    )

    return MonatsabschlussResult(
        success=True,
        message=f"Monatsdaten für {MONAT_NAMEN[monat]} {jahr} gespeichert",
        monatsdaten_id=monatsdaten_id,
        investition_monatsdaten_ids=inv_ids,
        warnungen=alle_warnungen,
    )
