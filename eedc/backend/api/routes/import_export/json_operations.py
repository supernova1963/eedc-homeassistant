"""
JSON Import/Export Operations

Vollständiger Anlagen-Export und -Import im JSON-Format.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.core.exceptions import not_found
from backend.api.deps import get_db
from backend.core.config import APP_VERSION
from backend.services.activity_service import log_activity
from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.models.investition import Investition, InvestitionMonatsdaten
from backend.utils.investition_filter import sort_investitionen_nach_typ
from backend.models.strompreis import Strompreis
from backend.models.pvgis_prognose import PVGISPrognose as PVGISPrognoseModel, PVGISMonatsprognose

from backend.services.provenance import seed_provenance
from backend.services.cloud_import.quellen import CONFIG_KEY as CLOUD_IMPORT_KEY

from .schemas import JSONImportResult
from .helpers import _parse_date, _parse_datetime
from .sensor_mapping_remap import remap_investitionen_ids

logger = logging.getLogger(__name__)

router = APIRouter()


# =============================================================================
# Export Schemas (nur für JSON Export)
# =============================================================================

class InvestitionMonatsdatenExport(BaseModel):
    """Export-Schema für Investitions-Monatsdaten."""
    jahr: int
    monat: int
    verbrauch_daten: Optional[dict] = None
    einsparung_monat_euro: Optional[float] = None
    co2_einsparung_kg: Optional[float] = None
    # Hinweis: sonderkosten_euro/notiz existieren im Model nicht,
    # wurden hier fälschlicherweise definiert - entfernt


class InvestitionExport(BaseModel):
    """Export-Schema für Investitionen (hierarchisch mit Children)."""
    # Quell-ID der exportierenden Installation (ab Export-Version 1.3). Sie wird
    # NICHT als ID importiert — der Import vergibt neue IDs — sondern dient
    # einzig dazu, `sensor_mapping.investitionen` und die `quellen`-Feld-IDs
    # umzuschreiben, die auf die alten IDs zeigen. Ohne sie musste der Import
    # die Komponenten-Zuordnung verwerfen (#353, coolxmad).
    id: Optional[int] = None
    typ: str
    bezeichnung: str
    anschaffungskosten_gesamt: Optional[float] = None
    anschaffungskosten_alternativ: Optional[float] = None
    betriebskosten_jahr: Optional[float] = None
    # Ertragsseite des Jahresbetrags (Konzept §8/1). Additiv und optional —
    # ältere Exporte ohne das Feld bleiben lesbar, die Export-Version bleibt
    # deshalb bei 1.3. Ohne diese drei Stellen verlöre ein Backup/Restore
    # genau den Wert, den §8/1 gerade pflegbar gemacht hat.
    einsparung_prognose_jahr: Optional[float] = None
    anschaffungsdatum: Optional[date] = None
    stilllegungsdatum: Optional[date] = None
    leistung_kwp: Optional[float] = None
    ausrichtung: Optional[str] = None
    neigung_grad: Optional[float] = None
    ha_entity_id: Optional[str] = None
    parameter: Optional[dict] = None
    aktiv: bool = True
    children: List["InvestitionExport"] = []
    monatsdaten: List[InvestitionMonatsdatenExport] = []


class StrompreisExport(BaseModel):
    """Export-Schema für Strompreise."""
    tarifname: Optional[str] = None
    anbieter: Optional[str] = None
    netzbezug_arbeitspreis_cent_kwh: float
    einspeiseverguetung_cent_kwh: float
    grundpreis_euro_monat: Optional[float] = None
    zaehlergebuehr_euro_jahr: Optional[float] = None
    gueltig_ab: date
    gueltig_bis: Optional[date] = None
    vertragsart: Optional[str] = None
    verwendung: str = "allgemein"
    # #392: variable Einspeisevergütung
    einspeisung_variabel: bool = False


class MonatsdatenExport(BaseModel):
    """Export-Schema für Monatsdaten (Zählerwerte)."""
    jahr: int
    monat: int
    einspeisung_kwh: Optional[float] = None
    netzbezug_kwh: Optional[float] = None
    # Legacy-Felder (Bestandsdaten aus älteren Versionen)
    pv_erzeugung_kwh: Optional[float] = None
    direktverbrauch_kwh: Optional[float] = None
    eigenverbrauch_kwh: Optional[float] = None
    gesamtverbrauch_kwh: Optional[float] = None
    batterie_ladung_kwh: Optional[float] = None
    batterie_entladung_kwh: Optional[float] = None
    batterie_ladung_netz_kwh: Optional[float] = None
    batterie_ladepreis_cent: Optional[float] = None
    # Dynamischer Tarif
    netzbezug_durchschnittspreis_cent: Optional[float] = None
    # #392: variable Einspeisevergütung — der Satz des Monats
    einspeise_durchschnittspreis_cent: Optional[float] = None
    # Wetterdaten
    globalstrahlung_kwh_m2: Optional[float] = None
    sonnenstunden: Optional[float] = None
    durchschnittstemperatur: Optional[float] = None
    sonderkosten_euro: Optional[float] = None
    sonderkosten_beschreibung: Optional[str] = None
    # G19-1: Strukturierte sonstige Erträge & Ausgaben (Anlage-Ebene)
    sonstige_positionen: Optional[list] = None
    datenquelle: Optional[str] = None
    notizen: Optional[str] = None


class PVGISMonatsprognoseExport(BaseModel):
    """Export-Schema für PVGIS Monatsprognosen."""
    monat: int
    ertrag_kwh: float
    einstrahlung_kwh_m2: Optional[float] = None
    standardabweichung_kwh: Optional[float] = None


class PVGISPrognoseExport(BaseModel):
    """Export-Schema für PVGIS Prognosen."""
    latitude: float
    longitude: float
    neigung_grad: float
    ausrichtung_grad: float
    jahresertrag_kwh: float
    spezifischer_ertrag_kwh_kwp: Optional[float] = None
    gesamt_leistung_kwp: Optional[float] = None
    system_losses: Optional[float] = None
    abgerufen_am: Optional[datetime] = None
    horizont_verwendet: Optional[bool] = None
    monatswerte: Optional[list | dict] = None
    module_monatswerte: Optional[list | dict] = None
    ist_aktiv: bool = True
    monatsprognosen: List[PVGISMonatsprognoseExport] = []


class AnlageExport(BaseModel):
    """Export-Schema für Anlagen-Stammdaten."""
    anlagenname: str
    leistung_kwp: float
    installationsdatum: Optional[date] = None
    standort_land: Optional[str] = None
    standort_plz: Optional[str] = None
    standort_ort: Optional[str] = None
    standort_strasse: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    wechselrichter_hersteller: Optional[str] = None
    mastr_id: Optional[str] = None
    versorger_daten: Optional[dict] = None
    wetter_provider: Optional[str] = None
    sensor_mapping: Optional[dict] = None
    connector_config: Optional[dict] = None
    steuerliche_behandlung: Optional[str] = None
    ust_satz_prozent: Optional[float] = None
    horizont_daten: Optional[list] = None


class FullAnlageExport(BaseModel):
    """Vollständiger Export einer Anlage mit allen verknüpften Daten."""
    # v1.3: Investitions-Quell-IDs (Komponenten-Sensorzuordnung überlebt den Import, #353)
    # v1.2: standort_land, horizont_daten, PVGIS komplett, Legacy-Monatsdaten
    export_version: str = "1.3"
    export_datum: datetime
    eedc_version: str
    anlage: AnlageExport
    strompreise: List[StrompreisExport] = []
    investitionen: List[InvestitionExport] = []
    monatsdaten: List[MonatsdatenExport] = []
    pvgis_prognosen: List[PVGISPrognoseExport] = []


# Forward reference für rekursive Typen
InvestitionExport.model_rebuild()


# =============================================================================
# Helper Functions
# =============================================================================

def _sanitize_connector_config(config: dict | None) -> dict | None:
    """Entfernt Zugangsdaten aus connector_config für den Export.

    Das Passwort oberster Ebene (Geräte-Connector) und je Cloud-Import-Quelle die ``credentials`` (Viessmann-, Fronius-,
    EcoFlow-Zugang; Liste oder Alt-Form als ein Objekt, ``services/cloud_import/quellen.py``) — der Rest des Eintrags
    bleibt. Der Import setzt ``connector_config`` ohnehin auf ``None`` (Connector nach dem Import neu einrichten).
    """
    if not config:
        return None
    sanitized = dict(config)
    sanitized.pop("password", None)
    cloud = sanitized.get(CLOUD_IMPORT_KEY)
    if isinstance(cloud, list):
        sanitized[CLOUD_IMPORT_KEY] = [
            {k: v for k, v in e.items() if k != "credentials"} if isinstance(e, dict) else e for e in cloud
        ]
    elif isinstance(cloud, dict):
        sanitized[CLOUD_IMPORT_KEY] = {k: v for k, v in cloud.items() if k != "credentials"}
    # Snapshots enthalten keine sensiblen Daten, werden mitexportiert
    return sanitized


async def _generate_unique_anlage_name(db: AsyncSession, base_name: str) -> str:
    """
    Generiert einen eindeutigen Anlagennamen.
    Wenn der Name existiert, wird "(Import N)" angehängt.
    """
    result = await db.execute(
        select(Anlage).where(Anlage.anlagenname == base_name)
    )
    if not result.scalar_one_or_none():
        return base_name

    for i in range(1, 100):
        new_name = f"{base_name} (Import {i})"
        result = await db.execute(
            select(Anlage).where(Anlage.anlagenname == new_name)
        )
        if not result.scalar_one_or_none():
            return new_name

    return f"{base_name} (Import {datetime.now().strftime('%Y%m%d_%H%M%S')})"


async def _delete_anlage_cascade(db: AsyncSession, anlage_id: int):
    """Löscht eine Anlage mit allen verknüpften Daten."""
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if anlage:
        await db.delete(anlage)
        from backend.services.snapshot.gehaltene_tage import loeschen as gehaltene_tage_loeschen
        await gehaltene_tage_loeschen(db, anlage_id)   # «Ein Sensor je Feld» 4b: Vermerk der gehaltenen Tage mit
        await db.flush()


# =============================================================================
# Endpoints
# =============================================================================

@router.get("/export/{anlage_id}/full")
async def export_anlage_full(
    anlage_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Exportiert eine vollständige Anlage mit allen Daten als JSON.

    Enthält:
    - Anlage-Stammdaten (inkl. mastr_id, versorger_daten)
    - Alle Strompreise
    - Alle Investitionen (hierarchisch mit Parent-Child)
    - InvestitionMonatsdaten pro Komponente
    - Monatsdaten (Zählerwerte)
    - PVGIS-Prognosen mit Monatswerten
    """
    try:
        result = await _export_anlage_full_impl(anlage_id, db)
        await log_activity(
            kategorie="backup_export",
            aktion="Anlage exportiert",
            erfolg=True,
            anlage_id=anlage_id,
            db=db,
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Export fehlgeschlagen für Anlage {anlage_id}")
        await log_activity(
            kategorie="backup_export",
            aktion="Export fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
            anlage_id=anlage_id,
            db=db,
        )
        raise HTTPException(status_code=500, detail=f"Export-Fehler: {type(e).__name__}: {str(e)}")


async def _export_anlage_full_impl(anlage_id: int, db: AsyncSession):
    """Interne Implementierung des Exports."""
    # Anlage laden
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()

    if not anlage:
        raise not_found("Anlage")

    # Anlage-Daten exportieren
    anlage_export = AnlageExport(
        anlagenname=anlage.anlagenname,
        leistung_kwp=anlage.leistung_kwp,
        installationsdatum=anlage.installationsdatum,
        standort_land=getattr(anlage, 'standort_land', None),
        standort_plz=anlage.standort_plz,
        standort_ort=anlage.standort_ort,
        standort_strasse=anlage.standort_strasse,
        latitude=anlage.latitude,
        longitude=anlage.longitude,
        wechselrichter_hersteller=getattr(anlage, 'wechselrichter_hersteller', None),
        mastr_id=anlage.mastr_id,
        versorger_daten=anlage.versorger_daten,
        wetter_provider=anlage.wetter_provider,
        sensor_mapping=anlage.sensor_mapping,
        connector_config=_sanitize_connector_config(anlage.connector_config),
        steuerliche_behandlung=getattr(anlage, 'steuerliche_behandlung', None),
        ust_satz_prozent=getattr(anlage, 'ust_satz_prozent', None),
        horizont_daten=anlage.horizont_daten,
    )

    # Strompreise laden
    strompreise_result = await db.execute(
        select(Strompreis)
        .where(Strompreis.anlage_id == anlage_id)
        .order_by(Strompreis.gueltig_ab)
    )
    strompreise = strompreise_result.scalars().all()

    strompreise_export = [
        StrompreisExport(
            tarifname=sp.tarifname,
            anbieter=sp.anbieter,
            netzbezug_arbeitspreis_cent_kwh=sp.netzbezug_arbeitspreis_cent_kwh,
            einspeiseverguetung_cent_kwh=sp.einspeiseverguetung_cent_kwh,
            grundpreis_euro_monat=sp.grundpreis_euro_monat,
            zaehlergebuehr_euro_jahr=sp.zaehlergebuehr_euro_jahr,
            gueltig_ab=sp.gueltig_ab,
            gueltig_bis=sp.gueltig_bis,
            vertragsart=sp.vertragsart,
            verwendung=sp.verwendung or "allgemein",
            einspeisung_variabel=bool(getattr(sp, "einspeisung_variabel", False)),
        )
        for sp in strompreise
    ]

    # Investitionen laden (hierarchisch)
    inv_result = await db.execute(
        select(Investition)
        .where(Investition.anlage_id == anlage_id)
        .order_by(Investition.id)
    )
    all_investitionen = sort_investitionen_nach_typ(inv_result.scalars().all())

    # InvestitionMonatsdaten laden
    inv_ids = [inv.id for inv in all_investitionen]
    imd_map: dict[int, list[InvestitionMonatsdatenExport]] = {inv_id: [] for inv_id in inv_ids}

    if inv_ids:
        imd_result = await db.execute(
            select(InvestitionMonatsdaten)
            .where(InvestitionMonatsdaten.investition_id.in_(inv_ids))
            .order_by(InvestitionMonatsdaten.jahr, InvestitionMonatsdaten.monat)
        )
        for imd in imd_result.scalars().all():
            imd_export = InvestitionMonatsdatenExport(
                jahr=imd.jahr,
                monat=imd.monat,
                verbrauch_daten=imd.verbrauch_daten,
                einsparung_monat_euro=imd.einsparung_monat_euro,
                co2_einsparung_kg=imd.co2_einsparung_kg,
            )
            imd_map[imd.investition_id].append(imd_export)

    # Hierarchie aufbauen
    inv_by_id = {inv.id: inv for inv in all_investitionen}
    children_by_parent: dict[int, list[Investition]] = {}
    top_level_investments: list[Investition] = []

    for inv in all_investitionen:
        if inv.parent_investition_id:
            if inv.parent_investition_id not in children_by_parent:
                children_by_parent[inv.parent_investition_id] = []
            children_by_parent[inv.parent_investition_id].append(inv)
        else:
            top_level_investments.append(inv)

    def build_inv_export(inv: Investition) -> InvestitionExport:
        children_exports = []
        for child in children_by_parent.get(inv.id, []):
            children_exports.append(build_inv_export(child))

        return InvestitionExport(
            id=inv.id,
            typ=inv.typ,
            bezeichnung=inv.bezeichnung,
            anschaffungskosten_gesamt=inv.anschaffungskosten_gesamt,
            anschaffungskosten_alternativ=inv.anschaffungskosten_alternativ,
            betriebskosten_jahr=inv.betriebskosten_jahr,
            einsparung_prognose_jahr=inv.einsparung_prognose_jahr,
            anschaffungsdatum=inv.anschaffungsdatum,
            stilllegungsdatum=inv.stilllegungsdatum,
            leistung_kwp=inv.leistung_kwp,
            ausrichtung=inv.ausrichtung,
            neigung_grad=inv.neigung_grad,
            ha_entity_id=inv.ha_entity_id,
            parameter=inv.parameter,
            aktiv=inv.aktiv,
            children=children_exports,
            monatsdaten=imd_map.get(inv.id, []),
        )

    investitionen_export = [build_inv_export(inv) for inv in top_level_investments]

    # Monatsdaten laden
    md_result = await db.execute(
        select(Monatsdaten)
        .where(Monatsdaten.anlage_id == anlage_id)
        .order_by(Monatsdaten.jahr, Monatsdaten.monat)
    )
    monatsdaten = md_result.scalars().all()

    monatsdaten_export = [
        MonatsdatenExport(
            jahr=md.jahr,
            monat=md.monat,
            einspeisung_kwh=md.einspeisung_kwh,
            netzbezug_kwh=md.netzbezug_kwh,
            pv_erzeugung_kwh=md.pv_erzeugung_kwh,
            direktverbrauch_kwh=md.direktverbrauch_kwh,
            eigenverbrauch_kwh=md.eigenverbrauch_kwh,
            gesamtverbrauch_kwh=md.gesamtverbrauch_kwh,
            batterie_ladung_kwh=md.batterie_ladung_kwh,
            batterie_entladung_kwh=md.batterie_entladung_kwh,
            batterie_ladung_netz_kwh=md.batterie_ladung_netz_kwh,
            batterie_ladepreis_cent=md.batterie_ladepreis_cent,
            netzbezug_durchschnittspreis_cent=md.netzbezug_durchschnittspreis_cent,
            einspeise_durchschnittspreis_cent=md.einspeise_durchschnittspreis_cent,
            globalstrahlung_kwh_m2=md.globalstrahlung_kwh_m2,
            sonnenstunden=md.sonnenstunden,
            durchschnittstemperatur=md.durchschnittstemperatur,
            sonderkosten_euro=md.sonderkosten_euro,
            sonderkosten_beschreibung=md.sonderkosten_beschreibung,
            sonstige_positionen=md.sonstige_positionen,
            datenquelle=md.datenquelle,
            notizen=md.notizen,
        )
        for md in monatsdaten
    ]

    # PVGIS-Prognosen laden
    pvgis_result = await db.execute(
        select(PVGISPrognoseModel)
        .where(PVGISPrognoseModel.anlage_id == anlage_id)
    )
    pvgis_prognosen = pvgis_result.scalars().all()

    pvgis_export = []
    for pvgis in pvgis_prognosen:
        # Monatsprognosen laden
        mp_result = await db.execute(
            select(PVGISMonatsprognose)
            .where(PVGISMonatsprognose.prognose_id == pvgis.id)
            .order_by(PVGISMonatsprognose.monat)
        )
        monatsprognosen = mp_result.scalars().all()

        pvgis_export.append(PVGISPrognoseExport(
            latitude=pvgis.latitude,
            longitude=pvgis.longitude,
            neigung_grad=pvgis.neigung_grad,
            ausrichtung_grad=pvgis.ausrichtung_grad,
            jahresertrag_kwh=pvgis.jahresertrag_kwh,
            spezifischer_ertrag_kwh_kwp=pvgis.spezifischer_ertrag_kwh_kwp,
            gesamt_leistung_kwp=pvgis.gesamt_leistung_kwp,
            system_losses=pvgis.system_losses,
            abgerufen_am=pvgis.abgerufen_am,
            horizont_verwendet=pvgis.horizont_verwendet,
            monatswerte=pvgis.monatswerte,
            module_monatswerte=pvgis.module_monatswerte,
            ist_aktiv=pvgis.ist_aktiv,
            monatsprognosen=[
                PVGISMonatsprognoseExport(
                    monat=mp.monat,
                    ertrag_kwh=mp.ertrag_kwh,
                    einstrahlung_kwh_m2=mp.einstrahlung_kwh_m2,
                    standardabweichung_kwh=mp.standardabweichung_kwh,
                )
                for mp in monatsprognosen
            ],
        ))

    # Vollständiger Export
    full_export = FullAnlageExport(
        export_version="1.3",
        export_datum=datetime.now(),
        eedc_version=APP_VERSION,
        anlage=anlage_export,
        strompreise=strompreise_export,
        investitionen=investitionen_export,
        monatsdaten=monatsdaten_export,
        pvgis_prognosen=pvgis_export,
    )

    filename = f"eedc_export_{anlage.anlagenname.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.json"

    return JSONResponse(
        content=full_export.model_dump(mode="json"),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


# RF-81 (5.11.2026, Bauform RF-1): die Route ist ein Orchestrator über `_ImportKontext` und Phasen in der
# Schreibreihenfolge des Imports (sie ist Vertrag — IDs, Flush-Punkte, Provenance):
#   `_lesen_und_pruefen`     1.–3. JSON lesen, Version 1.0–1.3, Pflichtfelder (Ablehnung ohne Schreiben)
#   `_anlage_anlegen`        4.–5. Namensprüfung (überschreiben ⇒ Kaskaden-Löschung, sonst Suffix), Anlage + Flush
#   `_strompreise_anlegen`   6.
#   `_investitionen_anlegen` 7. rekursiv über `_investition_anlegen` (ID-Map #353) und `_geraetezeilen_anlegen`
#   `_sensor_mapping_remap`  7b. #353
#   `_monatsdaten_anlegen`   8.
#   `_prognosen_anlegen`     9. PVGIS — neueste aktive gewinnt (P5/A17)
#   `_antwort`               Commit, Protokoll (N-532), `JSONImportResult`
# Die Fehlerbehandlung (Rollback, Protokoll in der Sitzung, Antwort) bleibt im Orchestrator; Signatur und Dependency
# (`scope="function"`, N-530) unverändert — `test_wurzelmuster_p5_invariante.py` ruft die Route direkt. Der Docstring
# der Route ist ihre OpenAPI-Beschreibung und bleibt unverändert.
@router.post("/json")
async def import_json(
    file: UploadFile = File(...),
    ueberschreiben: bool = Query(False, description="Existierende Anlage mit gleichem Namen überschreiben"),
    db: AsyncSession = Depends(get_db, scope="function")
) -> JSONImportResult:
    """
    Importiert eine Anlage aus einer JSON-Export-Datei.

    - Erstellt neue Anlage (bei ueberschreiben=False ggf. mit Namens-Suffix)
    - Bei ueberschreiben=True wird existierende Anlage gelöscht und neu erstellt
    - Importiert alle verknüpften Daten (Strompreise, Investitionen, Monatsdaten, PVGIS)
    """
    warnungen: list[str] = []
    importiert = {
        "strompreise": 0,
        "investitionen": 0,
        "investition_monatsdaten": 0,
        "monatsdaten": 0,
        "pvgis_prognosen": 0,
        "pvgis_monatsprognosen": 0,
    }

    ctx = await _lesen_und_pruefen(file, ueberschreiben, warnungen, importiert)
    if isinstance(ctx, JSONImportResult):
        return ctx

    try:
        await _anlage_anlegen(db, ctx)
        _strompreise_anlegen(db, ctx)
        await _investitionen_anlegen(db, ctx)
        _sensor_mapping_remap(ctx)
        _monatsdaten_anlegen(db, ctx)
        await _prognosen_anlegen(db, ctx)
        ergebnis = await _antwort(db, ctx)

    except Exception as e:
        await db.rollback()
        logger.exception(f"Fehler beim JSON-Import: {e}")
        await log_activity(
            kategorie="backup_import",
            aktion="Import fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
            db=db,
        )
        return JSONImportResult(
            erfolg=False,
            fehler=[f"Import-Fehler: {str(e)}"],
            warnungen=warnungen,
        )

    # 4.12.2026: die ersetzte Anlage nimmt ihre MQTT-Sensoren mit, wenn sie eine neue Nummer bekommen hat (nach dem
    # Commit — ein gescheiterter Import behält die alte Anlage samt Sensoren; Regel im Docstring des Service).
    if ctx.ersetzte_anlage_id is not None:
        from backend.services.ha_mqtt_sync import sensoren_der_ersetzten_anlage_zuruecknehmen
        await sensoren_der_ersetzten_anlage_zuruecknehmen(db, ctx.ersetzte_anlage_id, ctx.anlage_id, ctx.anlage_name)
    return ergebnis


@dataclass
class _ImportKontext:
    """Geteilte Eingänge und Zwischenstände der JSON-Import-Phasen (RF-81) — `warnungen`/`importiert` sind die Objekte
    der Route (die Fehlerbehandlung dort liest dieselbe Liste)."""

    data: dict
    anlage_data: dict
    original_name: str
    ueberschreiben: bool
    warnungen: list[str]
    importiert: dict
    anlage_name: Optional[str] = None
    anlage_id: Optional[int] = None
    new_anlage: Optional[Anlage] = None
    imported_sensor_mapping: Optional[dict] = None
    alt_id_zu_neu: dict[int, int] = field(default_factory=dict)
    #: Nummer der beim «Überschreiben» ersetzten Anlage (4.12.2026: Rücknahme ihrer MQTT-Sensoren nach dem Import).
    ersetzte_anlage_id: Optional[int] = None


async def _lesen_und_pruefen(
    file: UploadFile, ueberschreiben: bool, warnungen: list[str], importiert: dict,
) -> "_ImportKontext | JSONImportResult":
    """Schritte 1–3 des JSON-Imports: lesen, Version, Pflichtfelder — eine Ablehnung kommt als `JSONImportResult`."""
    # 1. JSON lesen und validieren
    try:
        content = await file.read()
        data = json.loads(content.decode("utf-8"))
    except json.JSONDecodeError as e:
        return JSONImportResult(
            erfolg=False,
            fehler=[f"Ungültiges JSON-Format: {e}"]
        )
    except Exception as e:
        return JSONImportResult(
            erfolg=False,
            fehler=[f"Fehler beim Lesen der Datei: {e}"]
        )

    # 2. Version prüfen (1.0 bis 1.3 werden unterstützt; der Kommentar nannte bis 5.11.2026 nur 1.0 und 1.1)
    export_version = data.get("export_version")
    if export_version not in ["1.0", "1.1", "1.2", "1.3"]:
        return JSONImportResult(
            erfolg=False,
            fehler=[f"Nicht unterstützte Export-Version: {export_version}. Unterstützt: 1.0, 1.1, 1.2, 1.3"]
        )
    if export_version == "1.0":
        warnungen.append("Import von Export-Version 1.0 - sensor_mapping nicht enthalten.")
    elif export_version == "1.1":
        warnungen.append("Import von Export-Version 1.1 - horizont_daten und PVGIS-Details ggf. unvollständig.")

    # 3. Pflichtfelder prüfen
    anlage_data = data.get("anlage")
    if not anlage_data:
        return JSONImportResult(
            erfolg=False,
            fehler=["Fehlende Anlage-Daten im Export"]
        )

    original_name = anlage_data.get("anlagenname")
    if not original_name:
        return JSONImportResult(
            erfolg=False,
            fehler=["Fehlender Anlagenname im Export"]
        )
    return _ImportKontext(
        data=data, anlage_data=anlage_data, original_name=original_name, ueberschreiben=ueberschreiben,
        warnungen=warnungen, importiert=importiert,
    )


async def _anlage_anlegen(db: AsyncSession, ctx: _ImportKontext) -> None:
    """Schritte 4–5: Namensprüfung (überschreiben ⇒ Kaskaden-Löschung, sonst eindeutiger Name), Anlage anlegen + Flush."""
    anlage_data, original_name, ueberschreiben, warnungen = (
        ctx.anlage_data, ctx.original_name, ctx.ueberschreiben, ctx.warnungen,
    )
    # 4. Prüfen ob Anlage existiert
    result = await db.execute(
        select(Anlage).where(Anlage.anlagenname == original_name)
    )
    existing_anlage = result.scalar_one_or_none()

    if existing_anlage:
        if ueberschreiben:
            logger.info(f"Überschreibe Anlage '{original_name}' (ID: {existing_anlage.id})")
            ctx.ersetzte_anlage_id = existing_anlage.id
            await _delete_anlage_cascade(db, existing_anlage.id)
            anlage_name = original_name
            warnungen.append(f"Existierende Anlage '{original_name}' wurde überschrieben")
        else:
            anlage_name = await _generate_unique_anlage_name(db, original_name)
            if anlage_name != original_name:
                warnungen.append(f"Anlage wurde als '{anlage_name}' importiert (Original: '{original_name}')")
    else:
        anlage_name = original_name

    # 5. Anlage erstellen
    imported_sensor_mapping = anlage_data.get("sensor_mapping")
    if imported_sensor_mapping:
        warnungen.append(
            "Sensor-Zuordnung importiert. Die Entitäts-Namen stammen aus der Quell-Installation "
            "und müssen ggf. angepasst werden (Einstellungen → Datenquellen)."
        )

    new_anlage = Anlage(
        anlagenname=anlage_name,
        leistung_kwp=anlage_data.get("leistung_kwp", 0),
        installationsdatum=_parse_date(anlage_data.get("installationsdatum")),
        standort_land=anlage_data.get("standort_land", "DE"),
        standort_plz=anlage_data.get("standort_plz"),
        standort_ort=anlage_data.get("standort_ort"),
        standort_strasse=anlage_data.get("standort_strasse"),
        latitude=anlage_data.get("latitude"),
        longitude=anlage_data.get("longitude"),
        wechselrichter_hersteller=anlage_data.get("wechselrichter_hersteller"),
        mastr_id=anlage_data.get("mastr_id"),
        versorger_daten=anlage_data.get("versorger_daten"),
        wetter_provider=anlage_data.get("wetter_provider", "auto"),
        sensor_mapping=imported_sensor_mapping,
        connector_config=None,  # Connector muss nach Import neu konfiguriert werden
        steuerliche_behandlung=anlage_data.get("steuerliche_behandlung", "keine_ust"),
        ust_satz_prozent=anlage_data.get("ust_satz_prozent", 19.0),
        horizont_daten=anlage_data.get("horizont_daten"),
    )
    db.add(new_anlage)
    await db.flush()
    anlage_id = new_anlage.id
    logger.info(f"Anlage '{anlage_name}' erstellt mit ID {anlage_id}")
    ctx.anlage_name, ctx.anlage_id, ctx.new_anlage = anlage_name, anlage_id, new_anlage
    ctx.imported_sensor_mapping = imported_sensor_mapping


def _strompreise_anlegen(db: AsyncSession, ctx: _ImportKontext) -> None:
    """Schritt 6: Strompreise (ohne Flush, wie vorher)."""
    data, anlage_id, importiert = ctx.data, ctx.anlage_id, ctx.importiert
    # 6. Strompreise importieren
    for sp_data in data.get("strompreise", []):
        strompreis = Strompreis(
            anlage_id=anlage_id,
            tarifname=sp_data.get("tarifname"),
            anbieter=sp_data.get("anbieter"),
            netzbezug_arbeitspreis_cent_kwh=sp_data.get("netzbezug_arbeitspreis_cent_kwh", 0),
            einspeiseverguetung_cent_kwh=sp_data.get("einspeiseverguetung_cent_kwh", 0),
            grundpreis_euro_monat=sp_data.get("grundpreis_euro_monat"),
            zaehlergebuehr_euro_jahr=sp_data.get("zaehlergebuehr_euro_jahr"),
            gueltig_ab=_parse_date(sp_data.get("gueltig_ab")),
            gueltig_bis=_parse_date(sp_data.get("gueltig_bis")),
            vertragsart=sp_data.get("vertragsart"),
            verwendung=sp_data.get("verwendung", "allgemein"),
            einspeisung_variabel=bool(sp_data.get("einspeisung_variabel", False)),
        )
        db.add(strompreis)
        importiert["strompreise"] += 1


async def _investitionen_anlegen(db: AsyncSession, ctx: _ImportKontext) -> None:
    """Schritt 7: Investitionen hierarchisch (je Investition `_investition_anlegen`, rekursiv mit Children)."""
    data = ctx.data
    # 7. Investitionen hierarchisch importieren
    # Quell-ID → neu vergebene ID (ab Export-Version 1.3). Damit schreibt
    # 7b die Komponenten-Sensorzuordnung um, statt sie zu verwerfen (#353).
    # Ältere Dateien tragen keine `id` — die Map bleibt dann leer.
    alt_id_zu_neu: dict[int, int] = {}
    ctx.alt_id_zu_neu = alt_id_zu_neu

    for inv_data in data.get("investitionen", []):
        await _investition_anlegen(db, ctx, inv_data)


async def _investition_anlegen(
    db: AsyncSession, ctx: _ImportKontext, inv_data: dict, parent_id: Optional[int] = None,
) -> int:
    """Importiert eine Investition rekursiv mit Children."""
    anlage_id, importiert, alt_id_zu_neu = ctx.anlage_id, ctx.importiert, ctx.alt_id_zu_neu
    inv = Investition(
        anlage_id=anlage_id,
        typ=inv_data.get("typ", "sonstiges"),
        bezeichnung=inv_data.get("bezeichnung", "Unbenannt"),
        anschaffungskosten_gesamt=inv_data.get("anschaffungskosten_gesamt"),
        anschaffungskosten_alternativ=inv_data.get("anschaffungskosten_alternativ"),
        betriebskosten_jahr=inv_data.get("betriebskosten_jahr"),
        einsparung_prognose_jahr=inv_data.get("einsparung_prognose_jahr"),
        anschaffungsdatum=_parse_date(inv_data.get("anschaffungsdatum")),
        stilllegungsdatum=_parse_date(inv_data.get("stilllegungsdatum")),
        leistung_kwp=inv_data.get("leistung_kwp"),
        ausrichtung=inv_data.get("ausrichtung"),
        neigung_grad=inv_data.get("neigung_grad"),
        ha_entity_id=inv_data.get("ha_entity_id"),
        parameter=inv_data.get("parameter"),
        aktiv=inv_data.get("aktiv", True),
        parent_investition_id=parent_id,
    )
    db.add(inv)
    await db.flush()
    inv_id = inv.id
    importiert["investitionen"] += 1

    # Quell-ID merken (für den sensor_mapping-Remap in 7b)
    alt_id = inv_data.get("id")
    if isinstance(alt_id, int):
        alt_id_zu_neu[alt_id] = inv_id

    _geraetezeilen_anlegen(db, ctx, inv_id, inv_data)

    # Children rekursiv importieren
    for child_data in inv_data.get("children", []):
        await _investition_anlegen(db, ctx, child_data, parent_id=inv_id)

    return inv_id


def _geraetezeilen_anlegen(db: AsyncSession, ctx: _ImportKontext, inv_id: int, inv_data: dict) -> None:
    """Schritt 7, je Investition: ihre Monatsdaten (Gerätezeilen) mit Initial-Provenance `manual:json_backup`."""
    importiert = ctx.importiert
    # Monatsdaten der Investition importieren
    for md_data in inv_data.get("monatsdaten", []):
        verbrauch_daten = md_data.get("verbrauch_daten") or {}
        inv_md = InvestitionMonatsdaten(
            investition_id=inv_id,
            jahr=md_data.get("jahr"),
            monat=md_data.get("monat"),
            verbrauch_daten=verbrauch_daten,
            einsparung_monat_euro=md_data.get("einsparung_monat_euro"),
            co2_einsparung_kg=md_data.get("co2_einsparung_kg"),
        )
        # Etappe 3d Päckchen 2: Initial-Provenance setzen, damit künftige
        # Cloud-Syncs diese aus dem Backup wiederhergestellten User-Werte
        # respektieren (manual:json_backup ist MANUAL-Klasse, blockiert
        # external:cloud_import:*).
        seed_provenance(
            inv_md,
            source="manual:json_backup",
            writer="json_backup_restore",
            json_subkeys={"verbrauch_daten": list(verbrauch_daten.keys())},
        )
        db.add(inv_md)
        importiert["investition_monatsdaten"] += 1


def _sensor_mapping_remap(ctx: _ImportKontext) -> None:
    """Schritt 7b (#353): `sensor_mapping` auf die neu vergebenen Investitions-IDs umschreiben, mit Warnungen."""
    imported_sensor_mapping, alt_id_zu_neu, new_anlage, warnungen = (
        ctx.imported_sensor_mapping, ctx.alt_id_zu_neu, ctx.new_anlage, ctx.warnungen,
    )
    # 7b. sensor_mapping auf die neu vergebenen Investitions-IDs umschreiben.
    # Die Zuordnung hängt an den IDs der Quell-Installation — sowohl in
    # `investitionen` als auch in den `quellen`-Feld-IDs. Bis Export-Version
    # 1.2 trug die Datei die Quell-IDs nicht; dort bleibt es beim Verwerfen,
    # weil es nichts gibt, worauf sich umschreiben ließe (#353).
    if imported_sensor_mapping:
        bericht = remap_investitionen_ids(imported_sensor_mapping, alt_id_zu_neu)
        new_anlage.sensor_mapping = imported_sensor_mapping
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(new_anlage, "sensor_mapping")

        if bericht.uebernommen:
            warnungen.append(
                f"Sensor-Zuordnung für {bericht.uebernommen} Komponente(n) übernommen "
                "(Basis-Zähler und Komponenten-Felder bleiben erhalten)."
            )
        if bericht.hat_verworfen:
            verworfen = ", ".join(bericht.verworfen[:8])
            mehr = f" (und {len(bericht.verworfen) - 8} weitere)" if len(bericht.verworfen) > 8 else ""
            warnungen.append(
                "WICHTIG: Für folgende Einträge ließ sich die Sensor-Zuordnung nicht übernehmen "
                f"und wurde entfernt: {verworfen}{mehr}. "
                + (
                    "Die Datei stammt aus einer Version vor 1.3 und enthält die dafür nötigen "
                    "Komponenten-IDs nicht. "
                    if not alt_id_zu_neu else ""
                )
                + "Bitte die betroffenen Felder unter Einstellungen → Datenquellen neu zuordnen."
            )
        logger.info(
            "sensor_mapping-Remap: %d Komponenten übernommen, %d Einträge verworfen",
            bericht.uebernommen, len(bericht.verworfen),
        )


def _monatsdaten_anlegen(db: AsyncSession, ctx: _ImportKontext) -> None:
    """Schritt 8: Monatsdaten (Zählerwerte) mit Initial-Provenance der gesetzten Felder."""
    data, anlage_id, warnungen, importiert = ctx.data, ctx.anlage_id, ctx.warnungen, ctx.importiert
    # 8. Monatsdaten (Zählerwerte) importieren
    for md_data in data.get("monatsdaten", []):
        jahr = md_data.get("jahr")
        monat = md_data.get("monat")

        if jahr is None or monat is None:
            warnungen.append("Monatsdaten ohne Jahr/Monat übersprungen")
            continue

        monatsdaten = Monatsdaten(
            anlage_id=anlage_id,
            jahr=jahr,
            monat=monat,
            einspeisung_kwh=md_data.get("einspeisung_kwh", 0),
            netzbezug_kwh=md_data.get("netzbezug_kwh", 0),
            pv_erzeugung_kwh=md_data.get("pv_erzeugung_kwh"),
            direktverbrauch_kwh=md_data.get("direktverbrauch_kwh"),
            eigenverbrauch_kwh=md_data.get("eigenverbrauch_kwh"),
            gesamtverbrauch_kwh=md_data.get("gesamtverbrauch_kwh"),
            batterie_ladung_kwh=md_data.get("batterie_ladung_kwh"),
            batterie_entladung_kwh=md_data.get("batterie_entladung_kwh"),
            batterie_ladung_netz_kwh=md_data.get("batterie_ladung_netz_kwh"),
            batterie_ladepreis_cent=md_data.get("batterie_ladepreis_cent"),
            netzbezug_durchschnittspreis_cent=md_data.get("netzbezug_durchschnittspreis_cent"),
            einspeise_durchschnittspreis_cent=md_data.get("einspeise_durchschnittspreis_cent"),
            globalstrahlung_kwh_m2=md_data.get("globalstrahlung_kwh_m2"),
            sonnenstunden=md_data.get("sonnenstunden"),
            durchschnittstemperatur=md_data.get("durchschnittstemperatur"),
            sonderkosten_euro=md_data.get("sonderkosten_euro"),
            sonderkosten_beschreibung=md_data.get("sonderkosten_beschreibung"),
            sonstige_positionen=md_data.get("sonstige_positionen"),
            datenquelle=md_data.get("datenquelle") or "json_import",
            notizen=md_data.get("notizen"),
        )
        # Etappe 3d Päckchen 2: Initial-Provenance für alle nicht-leeren
        # Top-Level-Felder (nur die, die im Backup tatsächlich gesetzt waren —
        # keine Default-Werte mit-provenieren).
        _BACKUP_FIELDS = [
            "einspeisung_kwh", "netzbezug_kwh", "pv_erzeugung_kwh",
            "direktverbrauch_kwh", "eigenverbrauch_kwh", "gesamtverbrauch_kwh",
            "batterie_ladung_kwh", "batterie_entladung_kwh",
            "batterie_ladung_netz_kwh", "batterie_ladepreis_cent",
            "netzbezug_durchschnittspreis_cent",
            "einspeise_durchschnittspreis_cent",
            "globalstrahlung_kwh_m2", "sonnenstunden", "durchschnittstemperatur",
            "sonderkosten_euro", "sonstige_positionen",
        ]
        seed_provenance(
            monatsdaten,
            source="manual:json_backup",
            writer="json_backup_restore",
            fields=[f for f in _BACKUP_FIELDS if md_data.get(f) is not None],
        )
        db.add(monatsdaten)
        importiert["monatsdaten"] += 1


async def _prognosen_anlegen(db: AsyncSession, ctx: _ImportKontext) -> None:
    """Schritt 9: PVGIS-Prognosen + Monatsprognosen — genau eine aktiv, die zuletzt abgerufene gewinnt (P5/A17)."""
    data, anlage_id, warnungen, importiert = ctx.data, ctx.anlage_id, ctx.warnungen, ctx.importiert
    # 9. PVGIS-Prognosen importieren
    #
    # Invariante „genau eine aktive Prognose je Anlage" (P5/A17). Der Import
    # legt immer eine NEUE Anlage an (oben: überschreiben ⇒ Kaskaden-Löschung,
    # sonst eindeutiger Name), es gibt also keine Bestands-Prognosen, gegen die
    # zu deaktivieren wäre — die Invariante kann nur die Backup-Datei selbst
    # verletzen. Genau das tat sie: `ist_aktiv` wurde mit Default `True`
    # gelesen, ein Backup ohne dieses Feld erzeugte damit N aktive Prognosen
    # (Wurzel der HTTP-500- und Verdopplungs-Befunde N83–N85).
    #
    # Bewusste Entscheidung gegen beide Extreme:
    #  * NICHT die Datei ablehnen — ein Restore ist ein Wiederherstellungspfad;
    #    er darf nicht an einem redundanten Flag scheitern, während die
    #    Energiedaten daneben fehlerfrei sind.
    #  * NICHT stillschweigend zurechtbiegen — das wäre dasselbe Schweigen wie
    #    das Übernehmen. Deshalb: deterministisch normalisieren UND es in
    #    `warnungen` sagen, damit der Nutzer die Auswahl prüfen kann.
    #
    # `ist_aktiv` fehlt ⇒ **False** (nicht True): ein Backup, das nichts über
    # den Aktiv-Zustand sagt, behauptet ihn auch nicht. Bleibt danach keine
    # aktive übrig, wird die zuletzt abgerufene aktiviert — dieselbe Regel wie
    # im Auswahl-SoT und in der Bestands-Bereinigung.
    pvgis_alle = list(data.get("pvgis_prognosen", []))
    aktiv_flags = [bool(p.get("ist_aktiv", False)) for p in pvgis_alle]

    def _abgerufen_am(eintrag: dict):
        return _parse_datetime(eintrag.get("abgerufen_am")) or datetime.min

    gewaehlt_idx: Optional[int] = None
    aktiv_indizes = [i for i, flag in enumerate(aktiv_flags) if flag]
    if len(aktiv_indizes) > 1:
        gewaehlt_idx = max(aktiv_indizes, key=lambda i: _abgerufen_am(pvgis_alle[i]))
        warnungen.append(
            f"Das Backup enthielt {len(aktiv_indizes)} als aktiv markierte "
            "PVGIS-Prognosen — es kann nur eine aktiv sein. Die zuletzt "
            "abgerufene wurde aktiviert, die übrigen bleiben als inaktive "
            "Historie erhalten (Auswertungen → Prognose)."
        )
    elif len(aktiv_indizes) == 1:
        gewaehlt_idx = aktiv_indizes[0]
    elif pvgis_alle:
        gewaehlt_idx = max(range(len(pvgis_alle)), key=lambda i: _abgerufen_am(pvgis_alle[i]))
        warnungen.append(
            "Das Backup enthielt PVGIS-Prognosen ohne Aktiv-Kennzeichnung. "
            "Die zuletzt abgerufene wurde aktiviert."
        )

    for idx, pvgis_data in enumerate(pvgis_alle):
        pvgis = PVGISPrognoseModel(
            anlage_id=anlage_id,
            latitude=pvgis_data.get("latitude", 0),
            longitude=pvgis_data.get("longitude", 0),
            neigung_grad=pvgis_data.get("neigung_grad", 0),
            ausrichtung_grad=pvgis_data.get("ausrichtung_grad", 0),
            jahresertrag_kwh=pvgis_data.get("jahresertrag_kwh", 0),
            spezifischer_ertrag_kwh_kwp=pvgis_data.get("spezifischer_ertrag_kwh_kwp", 0),
            gesamt_leistung_kwp=pvgis_data.get("gesamt_leistung_kwp"),
            system_losses=pvgis_data.get("system_losses", 14.0),
            horizont_verwendet=pvgis_data.get("horizont_verwendet", False),
            monatswerte=pvgis_data.get("monatswerte"),
            module_monatswerte=pvgis_data.get("module_monatswerte"),
            ist_aktiv=(idx == gewaehlt_idx),
        )
        # `abgerufen_am` stand im Export, wurde beim Import aber verworfen —
        # alle Prognosen bekamen den Zeitpunkt des Restores. Damit war die
        # Historie nach einem Restore nicht mehr unterscheidbar und der
        # Tiebreak `abgerufen_am DESC` beliebig. Nachbefund A17.
        abgerufen = _parse_datetime(pvgis_data.get("abgerufen_am"))
        if abgerufen is not None:
            pvgis.abgerufen_am = abgerufen
        db.add(pvgis)
        await db.flush()
        pvgis_id = pvgis.id
        importiert["pvgis_prognosen"] += 1

        # Monatsprognosen importieren
        for mp_data in pvgis_data.get("monatsprognosen", []):
            mp = PVGISMonatsprognose(
                prognose_id=pvgis_id,
                monat=mp_data.get("monat"),
                ertrag_kwh=mp_data.get("ertrag_kwh", 0),
                einstrahlung_kwh_m2=mp_data.get("einstrahlung_kwh_m2", 0),
                standardabweichung_kwh=mp_data.get("standardabweichung_kwh", 0),
            )
            db.add(mp)
            importiert["pvgis_monatsprognosen"] += 1


async def _antwort(db: AsyncSession, ctx: _ImportKontext) -> JSONImportResult:
    """Abschluss: Commit, Protokoll in derselben Sitzung (N-532), `JSONImportResult`."""
    anlage_id, anlage_name, warnungen, importiert = ctx.anlage_id, ctx.anlage_name, ctx.warnungen, ctx.importiert
    await db.commit()

    logger.info(f"JSON-Import abgeschlossen: {importiert}")

    await log_activity(
        kategorie="backup_import",
        aktion=f"Anlage '{anlage_name}' importiert",
        erfolg=True,
        details=f"{importiert['monatsdaten']} Monate, {importiert['investitionen']} Investitionen",
        anlage_id=anlage_id,
        db=db,
    )

    return JSONImportResult(
        erfolg=True,
        anlage_id=anlage_id,
        anlage_name=anlage_name,
        importiert=importiert,
        warnungen=warnungen,
    )
