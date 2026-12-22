"""
Cockpit Übersicht — Aggregierte KPI-Übersicht für eine Anlage.
"""

from dataclasses import dataclass
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from backend.core.exceptions import not_found
from backend.core.berechnungen.erzeuger_traeger import erzeuger_traeger
from backend.core.berechnungen.waermepumpe_kennzahl import hub_hilft, systemarbeitszahl, vorbehalt_mit_luecke
from backend.core.investition_kennwerte import get_erzeuger_kwp, get_speicher_kapazitaet_kwh
from backend.api.deps import get_db
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.services.prognose_auswahl import lade_aktive_prognose
from backend.api.routes.strompreise import lade_tarife_fuer_anlage
from backend.core.berechnungen import (
    FinanzMonatsZeile,
    berechne_finanz_aggregat,
    berechne_spez_ertrag_annualisiert,
    berechne_verbrauchs_kennzahlen,
    eauto_effizienz_zeitraum,
    erzeugung_hinter_zaehler_kwh,
    monatsgewichte_aus_pvgis,
    speicher_wirkungsgrad,
    vollzyklen as berechne_vollzyklen,
)
from backend.core.berechnungen import betriebskosten_im_zeitraum, relevante_kosten_aus_investitionen
from backend.core.berechnungen.ergebnis import ErgebnisEingang, berechne_ergebnis, quote_paarweise
from backend.core.berechnungen.pv_anteil_ladung import pv_anteil_prozent
from backend.core.berechnungen.pv_verteilung import (
    eigenverbrauch_ohne_verluste_kwh,
    verluste_grund_zeitraum,
    wandlungsverluste_prozent,
)
from backend.services.ust_satz import ust_eigenverbrauch_zeitraum
from backend.core.calculations import berechne_co2_bilanz
from backend.services.strompreis_aggregator import lade_preis_aggregate_je_monat
from backend.services.finanz_zeilen import baue_finanz_zeile, ev_preis_je_monat
from backend.services.waermepumpe_jahreskennzahlen import waermepumpe_jahreskennzahlen
from backend.services.waermepumpe_kennzahlen_je_geraet import (
    lade_kennzahlen_je_geraet,
)
from backend.services.waerme_klima_block import (
    WpGeraetZeile,
    WpMoeglichZeile,
    achsen_der_anlage,
    geraete_zeilen,
    schranken_eingang,
    was_noch_moeglich,
)
from backend.services.monats_fakten import (
    eauto_effizienz_des_fakts,
    emob_ladung_der_co2_bilanz,
    extern_euro_der_ersparnis,
    komponenten_anteile_des_fakts,
    stromrechnung_euro,
    bewertbare_wandlungsverluste_aus_fakten,
    finanz_zeile_eingabe,
    speicher_entladung_der_fakten,
    lade_monats_fakten,
    netzladung_der_fakten,
    pv_unvollstaendig_hinweis,
    pv_erzeugungs_monate,
)
from backend.core.investition_parameter import ist_dienstlich, ist_gast_eauto
from backend.core.wirtschaftlichkeit_defaults import NETZBEZUG_DEFAULT_CENT
from backend.services.wp_wirtschaftlichkeit import wp_ersparnis_monat_mit_luecke
from backend.services.eauto_wirtschaftlichkeit import berechne_eauto_ersparnis_periode

router = APIRouter()


class CockpitUebersichtResponse(BaseModel):
    """Aggregierte Cockpit-Übersicht."""

    # Energie-Bilanz (kWh)
    pv_erzeugung_kwh: float
    gesamtverbrauch_kwh: float
    netzbezug_kwh: float
    einspeisung_kwh: float
    direktverbrauch_kwh: float
    eigenverbrauch_kwh: float
    #: HA-Bauform E4b: Wandlungsverluste des Zeitraums (Σ der Monate mit Wert aus dem Kanal-Leser), ihr Bezug (Σ
    #: String-Zähler derselben Monate) und Prozent (Layer). ``None`` ohne Anlagenzähler bzw. ohne einen Monat mit
    #: Kanal-Deckung. Trägt die Zeile im PV-Hub (Block „Verlauf", gesamte Historie).
    wandlungsverluste_kwh: Optional[float] = None
    wandlungsverluste_bezug_kwh: Optional[float] = None
    wandlungsverluste_prozent: Optional[float] = None
    #: N-588 (P15): der Eigenverbrauch, den Ersparnis, USt und CO₂ bewerten (ohne die bewertbaren Wandlungsverluste);
    #: ``verluste_grund``: warum Verluste NICHT bewertet sind (``pv_verteilung.verluste_grund_zeitraum``).
    eigenverbrauch_ohne_verluste_kwh: Optional[float] = None
    verluste_grund: Optional[str] = None

    # Quoten (%)
    autarkie_prozent: float
    eigenverbrauch_quote_prozent: float
    direktverbrauch_quote_prozent: float
    spezifischer_ertrag_kwh_kwp: Optional[float]
    anlagenleistung_kwp: float

    # Speicher aggregiert
    speicher_ladung_kwh: float
    speicher_entladung_kwh: float
    speicher_effizienz_prozent: Optional[float]
    # Herkunft der η-Aussage (`fenster_lang` · `nicht-ermittelbar` · …). Der Wert
    # allein sagt nicht, ob „kein Wert" heißt „kein Speicher" oder „die Mengen
    # widersprechen sich" — genau dafür trägt der SoT die Quelle mit.
    speicher_effizienz_quelle: Optional[str] = None
    speicher_vollzyklen: Optional[float]
    speicher_kapazitaet_kwh: float
    hat_speicher: bool

    # Wärmepumpe aggregiert
    wp_waerme_kwh: float
    wp_strom_kwh: float
    #: N-673: ``None`` = keine Angabe (kein Gerät misst die Achse), nicht 0.
    wp_heizung_kwh: Optional[float] = None
    wp_warmwasser_kwh: Optional[float] = None
    wp_cop: Optional[float]
    #: Warum es die Zahl nicht gibt (**S3**: „nicht ‚—', sondern der Grund").
    #: Bis 02.09.2026 nahm diese Sicht nur `.wert` — die Sperre wirkte, ihre
    #: Begründung fiel unterwegs weg, und die Jahres-Kachel zeigte ein nacktes
    #: „—". Genau das ist die häufigste Beschwerde dieser Fläche.
    wp_cop_grund: Optional[str]
    #: Lauf 11 (Harte Regel Nr. 6): Σ der Monate mit Wert; ``None``, wenn eine Wärmepumpe aktiv war und kein Monat
    #: einen Wert trägt.
    wp_ersparnis_euro: Optional[float]
    #: Lauf 11: Monate, denen eine aktive Wärmepumpe ohne Zeile fehlt — die Summe darüber ist dann unvollständig.
    wp_ersparnis_monate_ohne_wert: int = 0
    hat_waermepumpe: bool
    # B4 (05.09.2026, C-1): Das Jahr baute seinen Wärme/Klima-Block im Client aus
    # den Monatsantworten und verlor dabei 16 von 33 WP-Feldern — JAZ ohne Grund,
    # je-Funktion-Zeilen ersatzlos weg, Restmenge ohne E4. Diese Route rechnete
    # die Jahres-JAZ längst aus den Fakten; jetzt liefert sie den ganzen
    # Kennzahl-Satz, und der Jahr-Client liest ihn (SOLL §3.3: Kennzahlen im
    # Jahr **neu gerechnet**, nie gemittelt — und nie im Client, ADR-002/P12).
    wp_cop_hinweis: Optional[str] = None
    wp_jaz_zaehler_kwh: Optional[float] = None
    wp_jaz_nenner_kwh: Optional[float] = None
    wp_waerme_abgeleitet: bool = False
    wp_waerme_herkunft: Optional[str] = None
    wp_ersparnis_vorbehalt: Optional[str] = None
    wp_strom_heizen_kwh: Optional[float] = None
    wp_strom_warmwasser_kwh: Optional[float] = None
    wp_jaz_heizen: Optional[float] = None
    wp_jaz_heizen_grund: Optional[str] = None
    wp_jaz_warmwasser: Optional[float] = None
    wp_jaz_warmwasser_grund: Optional[str] = None
    wp_jaz_kuehlen: Optional[float] = None
    wp_jaz_kuehlen_grund: Optional[str] = None
    #: **E1b:** ``wp_cop`` ist eine untere **Schranke** („≥ 3,25") — im Nenner
    #: steht Strom ohne gemessene Wärme. Bedeutung und Herkunft wie im Monat
    #: (``AktuellerMonatResponse.wp_jaz_ist_schranke``).
    wp_cop_ist_schranke: bool = False
    wp_cop_schranke_hinweis: Optional[str] = None
    #: P-433-3 S2: Heizstab-Strom des Zeitraums (Σ ``WpFakten.heizstab_kwh``) und „AZ ohne Zusatzheizung" mit der
    #: Systemarbeitszahl des Zeitraums als Eingang — dieselben Namen wie im Monat und Tag; ``None`` ohne Zähler.
    wp_heizstab_kwh: Optional[float] = None
    wp_jaz_ohne_zusatzheizung: Optional[float] = None
    wp_jaz_ohne_zusatzheizung_grund: Optional[str] = None
    wp_jaz_ohne_zusatzheizung_hinweis: Optional[str] = None
    wp_jaz_ohne_zusatzheizung_zaehler_kwh: Optional[float] = None
    wp_jaz_ohne_zusatzheizung_nenner_kwh: Optional[float] = None
    #: **D-Sicht 3:** die Kennzahlen je Gerät — aus derselben Rechenstelle wie
    #: der Komponenten-Hub (``services/waermepumpe_kennzahlen_je_geraet.py``).
    wp_geraete: list[WpGeraetZeile] = Field(default_factory=list)
    #: **D-Sicht 1:** was die Ausstattung nicht hergibt, einmal je Sicht.
    wp_moeglich: list[WpMoeglichZeile] = Field(default_factory=list)
    #: Bauschnitt 8 (11.09.2026): die Kältemenge des Jahres für die Zeile „Kälte"
    #: der Gruppe Kühlen — aus dem Layer (`WpJahreskennzahlen.kaelte_kwh`), nicht
    #: als Σ im Client. **> 0, sonst `None`**, dieselbe Regel wie im Monat: die
    #: Jahres-Σ ist 0 auch ohne Kältemengenzähler, und „0 kWh Kälte" behauptete
    #: dann eine Messung.
    wp_kaelte_kwh: Optional[float] = None
    #: Steht mindestens eine hier gesperrte Kennzahl im Komponenten-Hub?
    #: Gleiche Bedeutung und gleiche Quelle wie im Monat (`GRUENDE_HUB_HILFT`).
    wp_hub_hilft: bool = False
    wp_modus_strom_heizen_kwh: Optional[float] = None
    wp_modus_strom_kuehlen_kwh: Optional[float] = None
    wp_modus_strom_warmwasser_kwh: Optional[float] = None
    wp_modus_strom_lueften_kwh: Optional[float] = None
    wp_modus_strom_entfeuchten_kwh: Optional[float] = None
    #: **R-C (WK-16f, N-398):** die abgegebene Nutzenergie derselben zwei
    #: Betriebsarten — **nur mit Zahl** (D-Sicht), sonst ``None``. E4 bleibt:
    #: daraus entsteht keine Kennzahl, sie steht als Menge neben ihrem Strom.
    wp_modus_nutzenergie_lueften_kwh: Optional[float] = None
    wp_modus_nutzenergie_entfeuchten_kwh: Optional[float] = None
    wp_modus_nicht_aufgeteilt_kwh: Optional[float] = None
    wp_modus_abdeckung_h: Optional[float] = None
    wp_modus_strom_bezug_kwh: Optional[float] = None
    wp_modus_gemessen: Optional[bool] = None

    # E-Mobilität aggregiert (E-Auto + Wallbox)
    emob_km: float
    emob_ladung_kwh: float
    emob_pv_anteil_prozent: Optional[float]
    emob_ersparnis_euro: float
    # Ø Verbrauch (kWh/100 km) zentral via core/berechnungen/emob.py (gemessen > Ladung).
    emob_verbrauch_100km: Optional[float] = None
    emob_verbrauch_quelle: str = "keine"
    hat_emobilitaet: bool

    # Balkonkraftwerk aggregiert
    bkw_erzeugung_kwh: float
    bkw_eigenverbrauch_kwh: float
    hat_balkonkraftwerk: bool

    # Sonstiges aggregiert (Pool, Sauna, Klima — wenn nicht als WP/Luft-Luft
    # geführt, etc.). Erzeuger und Verbraucher getrennt, weil pro Investition
    # nur eine Seite aktiv ist (siehe inv.parameter.kategorie).
    sonstiges_erzeugung_kwh: float
    sonstiges_verbrauch_kwh: float
    hat_sonstiges: bool

    # Finanzen (Euro)
    einspeise_erloes_euro: float
    # §51 EEG: nicht vergüteter Erlös (Einspeisung in Negativpreis-Stunden).
    # `None` = keine Tages-Aggregate vorhanden (Anwender ohne Strompreis-
    # Sensor / Börsenpreis-Mitschrift); `0.0` = vorhanden, aber keine
    # Negativpreis-Einspeisung im Zeitraum.
    einspeise_neg_preis_kwh: Optional[float] = None
    nicht_vergueteter_erloes_euro: Optional[float] = None
    ev_ersparnis_euro: float
    netzbezug_kosten_euro: float = 0
    ust_eigenverbrauch_euro: Optional[float] = None
    netto_ertrag_euro: float
    bkw_ersparnis_euro: float = 0
    sonstige_netto_euro: float = 0
    jahres_rendite_prozent: Optional[float]
    investition_gesamt_euro: float
    investition_vollkosten_euro: float
    investition_mehrkosten_euro: float
    steuerliche_behandlung: Optional[str] = None

    # Umwelt (kg CO2)
    co2_pv_kg: float
    co2_wp_kg: float
    co2_emob_kg: float
    co2_gesamt_kg: float

    # Meta
    anzahl_monate: int
    zeitraum_von: Optional[str]
    zeitraum_bis: Optional[str]
    #: Beschriftung für Werte, die weniger enthalten als ihr Name sagt (P4-Form,
    #: wie `SolarPrognoseResponse.hinweise` — der Client rendert sie über
    #: `unvollstaendigHerkunft` + `HerkunftZeile`). Leer = vollständig.
    #: Kein zweiter Melder: dass Werte fehlen, sagt der Daten-Checker; hier steht,
    #: worauf **diese** Kopfzahlen beruhen (`KONZEPT-UNVOLLSTAENDIGE-WERTE` §4).
    hinweise: list[str] = []


@router.get("/uebersicht/{anlage_id}", response_model=CockpitUebersichtResponse)
async def get_cockpit_uebersicht(
    anlage_id: int,
    jahr: Optional[int] = Query(None, description="Filter nach Jahr (leer = alle)"),
    db: AsyncSession = Depends(get_db)
):
    """
    Aggregierte Cockpit-Übersicht für eine Anlage.

    Berechnet alle KPIs über den gesamten Zeitraum oder ein einzelnes Jahr.

    Datenquellen:
    - Monatsdaten: NUR für Anlagen-Energiebilanz (einspeisung, netzbezug)
    - InvestitionMonatsdaten: ALLE Komponenten-Details (Speicher, WP, E-Auto, PV-Strings, etc.)
    """
    # RF-32 (Komplexitäts-Paket RF-29…RF-39, 23.10.2026, Bauform RF-1): die Phasen stehen als Modulfunktionen unter
    # der Route. Im Orchestrator bleiben (a) der Tarif-Lader ohne Stichtag (`P8_BASELINE_AUSNAHMEN` führt ihn unter
    # diesem Funktionsnamen) und (b) die Stellen, die `core/feld_auswertungen.py` diesem Symbol als Leser zuschreibt
    # (Energiebilanz `einspeisung_kwh`/`netzbezug_kwh`/`v2h_entladung_kwh`/`abgabe_kwh`, E-Mob-Pool `ladung_kwh`/
    # `ladung_pv_kwh`, Benzinpreis `kraftstoffpreis_euro`, Ersparnis-Schleife `ladung_extern_euro`) — Wächter
    # `test_jedes_feld_hat_eine_auswertung.py` sucht sie im Code genau dieser Funktion.
    # Anlage laden
    anlage_result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = anlage_result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    # Investitionen laden — KEIN aktiv-Filter (Issue #123): historische KPIs
    # dürfen später deaktivierte/stillgelegte Komponenten nicht rückwirkend ausblenden.
    inv_query = select(Investition).where(
        Investition.anlage_id == anlage_id,
    )
    inv_result = await db.execute(inv_query)
    investitionen = inv_result.scalars().all()
    inv_by_id = {i.id: i for i in investitionen}

    # Tarife laden (allgemein + Spezialtarife für WP/Wallbox).
    # ACHTUNG: `tarife` ist der HEUTE gültige Satz und damit nur für die
    # Anzeige des aktuellen Tarifs und die Komponenten-Kennwerte gedacht.
    # Alles, was über MONATE summiert, holt sich seinen Tarif aus `fakt.tarif`
    # bzw. über `baue_finanz_zeile` — beide mit dem Monats-Stichtag (ADR-002/P8).
    tarife = await lade_tarife_fuer_anlage(db, anlage_id)
    allgemein_tarif = tarife.get("allgemein")
    wallbox_tarif = tarife.get("wallbox")

    netzbezug_preis_cent = allgemein_tarif.netzbezug_arbeitspreis_cent_kwh if allgemein_tarif else NETZBEZUG_DEFAULT_CENT
    wallbox_preis_cent = wallbox_tarif.netzbezug_arbeitspreis_cent_kwh if wallbox_tarif else netzbezug_preis_cent

    # Monats-Tarif-Auflösung (ein Cache für den ganzen Request) — geteilt mit
    # `lade_monats_fakten` und `baue_finanz_zeile`, damit jeder Stichtag genau
    # einmal aus der DB kommt.
    _tarif_cache: dict[date, dict] = {}

    _fenster, _preis_messung, fakten = await _monats_fakten_des_fensters(db, anlage_id, jahr, _tarif_cache)
    mengen = _mengen_der_fakten(fakten)

    # E-Mobilitäts-Pool: EINE Quelle je Monat liefert die konsistente
    # Heimladungs-Trias (pv + netz == ladung, #262 junky84); externe Lade-Kosten
    # (#260) kommen paarweise aus der Quelle mit den höheren Extern-Kosten.
    #
    # ⛔ **Seit N-555 die Summe der Monate, nicht mehr EIN Pool über den Zeitraum.**
    # Hier stand „bewusst einmal global gepoolt … beides vertretbar" (Falle 3 der
    # S1-Übergabe). Das Konzept Heimladung/Fahrverbrauch entscheidet es (Regel 1:
    # „Die Entscheidung fällt je Monat und je Auto … Ein Jahr ist die Summe seiner
    # Monate"): global gepoolt verdrängte eine Wallbox, die erst ab Juli misst, die
    # gemessenen Monate davor — und eine Wallbox mit 0 im September den Monat nicht.
    emob_ladung = sum(f.emob.ladung_kwh for f in fakten)
    emob_pv_ladung = sum(f.emob.ladung_pv_kwh for f in fakten)
    # N-878 (E-11b): der Nenner des PV-Anteils nur aus der Ladung mit PV-Wert.
    emob_ladung_mit_pv_wert = sum(f.emob.ladung_mit_pv_wert_kwh for f in fakten)
    emob_km = sum(f.emob.km for f in fakten)
    # Ø Verbrauch (kWh/100 km), N-557: Σ Monatswerte ÷ Σ km — jeder Monat nach der
    # Layer-Regel (gemessener Fahrverbrauch vor Heim + Extern). Bis 25.09.2026
    # stand hier `eauto_effizienz_100km(Σ Fahrverbrauch, Σ Heim, Σ km)`.
    # N-873 (13.12.2026): der Monat je Auto, nur Autos mit Basis (`eauto_effizienz_des_fakts`).
    emob_eff = eauto_effizienz_zeitraum(eauto_effizienz_des_fakts(f.emob) for f in fakten)
    # E-19 Satz 3: nur das Extern, das in die Ersparnis der Monate eingeht (ohne das Extern der Hybride ohne km) —
    # dieselbe Zahl wie Cockpit → Jahr und die Summe der Monate.
    emob_extern_euro_total = sum(extern_euro_der_ersparnis(f.emob) for f in fakten)

    eauto_km_by_inv, eauto_km_pro_monat_by_inv, _ = _km_je_fahrzeug(fakten)

    # Anschaffungsdatum-Grenze: Energiebilanz + Erträge nur über Monate, in denen
    # mindestens ein Erzeuger hinter dem Zähler aktiv war (PV-Module ∪
    # Balkonkraftwerke ∪ sonstige Erzeuger wie BHKW). Konsequente Anwendung des
    # einzigen Manipulationshebels „Anschaffungsdatum" (Gernot 2026-06-07,
    # [[feedback_anschaffungsdatum_grenze]]) — symmetrisch zum kumulierten
    # Amortisations-Pfad in aussichten.get_finanz_prognose und zur covered_months-
    # Logik unten ([[feedback_aggregator_symmetrie]]). Der frühere lokale Nachbau
    # `_pv_aktiv_im_monat` ist weg; `meta.erzeuger_aktiv` ist dieselbe Regel an
    # der einen Stelle (ohne registrierten Erzeuger greift sie nicht).
    # ⭐ N-736 (12.10.2026): und nur Monate, deren Netzfelder erfasst sind (`meta.netz_erfasst`) — eine 0 ohne Herkunft
    # rechnete sonst Eigenverbrauch = PV und Autarkie 100 % (Cockpit → Monat nennt das Feld seit N-734 „nicht erfasst").
    md_pv = [f for f in fakten if f.meta.hat_zaehlerzeile and f.meta.netz_erfasst and f.meta.erzeuger_aktiv]

    einspeisung = sum(f.zaehler.einspeisung_kwh for f in md_pv)
    netzbezug = sum(f.zaehler.netzbezug_kwh for f in md_pv)

    # PV je Monat über den Read-time-SoT der Schicht: gemessene Modulwerte +
    # Lücken aus dem Anlagen-Aggregat, plus das BKW (das Aggregat steht für alle
    # PV-Quellen; der eigene BKW-Wert ist vor der Lückenfüllung abgezogen, N-611). Ersetzt das globale Entweder-oder
    # (`pv_erzeugung_inv if pv_erzeugung_inv > 0 else pv_erzeugung_md`), das eine
    # Anlage mit gemischter Historie um ihre Aggregat-Monate brachte.
    pv_erzeugung = sum(f.erzeugung.pv_kwh for f in fakten)
    # Monate, in denen überhaupt PV aufgelöst wurde — gemessen ODER über das
    # Aggregat gefüllt. Ein BKW-Monat ohne erfasste Erzeugung zählt hier nicht
    # mit: er trägt 0 zu `pv_erzeugung` bei und würde als Nenner-Monat den
    # spezifischen Ertrag verzerren. Die Regel steht an EINER Stelle
    # (`monats_fakten.pv_erzeugungs_monate`, N-621 H1) — der HA-Sensor
    # „spezifischer Ertrag" fragt dieselbe Funktion.
    pv_monate = pv_erzeugungs_monate(fakten)

    # HA-Bauform E4b: Wandlungsverluste über die Monate, die Verluste UND Bezug tragen (paarweise wie das Jahr,
    # `ergebnis.falte_zeitraum`) — in keiner Bilanz-Größe; Ersparnis, USt und CO₂ ziehen sie ab, wo der
    # Messpunkt-Vertrag hält (N-588, je Monat in den Fakten entschieden).
    _q_verluste = quote_paarweise([
        {"monat": f.monat, "v": f.erzeugung.wandlungsverluste_kwh, "b": f.erzeugung.wandlungsverluste_bezug_kwh}
        for f in fakten
    ], "v", "b")

    # Netzpunkt-Bilanz: sonstige Erzeuger (z. B. BHKW) speisen hinter denselben
    # Zähler → ihre Erzeugung gehört in die EV/Autarkie-Ableitung, sonst drückt
    # der gemessene Einspeise-Zähler die PV-Bilanz still zu niedrig (Konzept
    # Sonstiger Erzeuger). `pv_erzeugung` bleibt rein für PV-Kennzahlen unten
    # (spez. Ertrag/Performance-Ratio/SOLL-IST) — Falle 1 der S1-Übergabe.
    # ⭐ N-659 (Option A, Gernot 11.10.2026): JEDER Eingang der Bilanz aus derselben Fakten-Menge wie Einspeisung
    # und Netzbezug (`md_pv`: Zählerzeile + aktiver Erzeuger) — dieselbe Menge wie Ersparnis (unten) und USt
    # (`ust_satz.grundgesamtheit`) und wie der HA-Export (`ha_export/anlage_energie.py`). Bis dahin kam die PV aus
    # ALLEN Fakten: ein Monat mit Erzeugung, aber ohne Zählerzeile, zählte ganz als Eigenverbrauch (gemessen 800 statt
    # 200 kWh, Autarkie 80 statt 50 %), die Ersparnis rechnete ihn nicht. Die ANZEIGE `pv_erzeugung`, der spezifische
    # Ertrag und die Komponenten-Werte (Speicher, V2H, Sonstiges) bleiben über alle Fakten — eine gemessene Erzeugung
    # verschwindet nicht, nur weil der Hauszähler fehlt.
    erzeugung_bilanz = erzeugung_hinter_zaehler_kwh(
        sum(f.erzeugung.pv_kwh for f in md_pv), sum(f.sonstiges.erzeugung_kwh for f in md_pv),
    )

    # Kanonische Verbrauchs-Kennzahlen über den SoT-Helper (ADR-001) statt der
    # früher hier duplizierten Inline-Formel — inkl. V2H (E-Auto → Haus) als
    # Eigenverbrauch, einheitlich mit HA-Export/Aussichten/Jahresbericht.
    _kz = berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=erzeugung_bilanz,
        einspeisung_kwh=einspeisung,
        netzbezug_kwh=netzbezug,
        speicher_ladung_kwh=sum(f.speicher.ladung_kwh for f in md_pv),
        speicher_entladung_kwh=sum(f.speicher.entladung_kwh for f in md_pv),
        v2h_entladung_kwh=sum(f.emob.v2h_entladung_kwh for f in md_pv),
        abgabe_dritte_kwh=sum(f.sonstiges.abgabe_kwh for f in md_pv),
        # Teil 2u: Netzstrom aus dem Speicher ist kein Eigenverbrauch.
        **netzladung_der_fakten(md_pv),
    )
    direktverbrauch = _kz.direktverbrauch_kwh
    eigenverbrauch = _kz.eigenverbrauch_kwh
    gesamtverbrauch = _kz.gesamtverbrauch_kwh
    autarkie = _kz.autarkie_prozent
    ev_quote = _kz.eigenverbrauchsquote_prozent
    dv_quote = _kz.direktverbrauchsquote_prozent

    # Anlagenleistung aus Investitionen (nur aktive — stillgelegte nicht mitzählen)
    today = date.today()
    k = _Kontext(
        anlage_id=anlage_id, investitionen=investitionen, inv_by_id=inv_by_id, today=today, fakten=fakten,
        fenster=_fenster,
    )
    anlagenleistung_kwp, spez_ertrag = await _anlagenleistung_und_spez_ertrag(db, k, anlage, pv_monate, pv_erzeugung)

    # Komponenten-Flags und Berechnungen (nur aktive Investitionen)
    hat_speicher, speicher_kapazitaet, _eta_speicher, speicher_effizienz, speicher_vollzyklen = _speicher_kennzahlen(
        k, mengen.speicher_ladung, mengen.speicher_entladung,
    )
    wp_ersparnis, wp_felder = await _waermepumpe(db, k, mengen)

    hat_emobilitaet, emob_pv_anteil = _emob_anzeige(k, emob_ladung_mit_pv_wert, emob_pv_ladung)
    # #260: per-Monat-korrekter Benzinpreis (EU-OB-Monatspreis aus Monatsdaten),
    # km-gewichtet — derselbe Pfad wie E-Auto-Dashboard + Monatsberichte. Vorher
    # rief die Übersicht den Skalar-Helper mit dem statischen Inv-Parameter-Preis
    # (1,80 €-Default) auf → Drift gegen die Monatsberichte (NongJoWo).
    benzinpreis_lookup = {
        f.schluessel: f.tarif.kraftstoffpreis_euro
        for f in fakten
        if f.meta.hat_zaehlerzeile
    }
    # F-18 (ADR-002/P8): dieselbe Behandlung für die STROM-Seite. Bis
    # 2026-08-08 ging hier `wallbox_preis_cent` hinein — der **heute** gültige
    # Tarif, angewendet auf die Netzladung der ganzen Historie. Eine
    # Preiserhöhung bewertete damit rückwirkend jedes Ladejahr neu, und der
    # Komponenten-Hub (der schon mittelte) wies eine andere Ersparnis aus.
    # `wallbox_preis_effektiv_cent` ist der Tarif DES MONATS inklusive Flex-Ø —
    # genau der Wert, den vier Zeilen weiter unten die dienstlichen Ladekosten
    # (`:295`) längst benutzen. **Kein Zählerzeilen-Filter** wie beim
    # Benzinpreis: der Tarif kommt aus `lade_tarife_fuer_anlage` und existiert
    # auch für Monate ohne eigene Zählerzeile.
    strompreis_lookup = {f.schluessel: f.tarif.wallbox_preis_effektiv_cent for f in fakten}
    # G20-2 (Gernot 2026-07-20): eMob-Ersparnis = Σ der Per-Fahrzeug-Läufe (jeder
    # mit dem Verbrauchs-Parameter SEINES Fahrzeugs), statt EIN Lauf über die
    # Gesamt-km mit dem Referenz-Parameter des ersten E-Autos.
    # [[feedback_aggregator_symmetrie]]
    #
    # ⭐ N-555 Stufe 2 (Konzept Regel 2, E6): die Heim-Netzladung JEDES Fahrzeugs ist
    # Σ Monate seiner Menge aus dem Entscheid (`f.emob.je_auto[inv].netz_kwh`: eigene
    # Messung, Anteil am Rest, Schätzung). Bis 26.09.2026 stand hier `emob_netz_ladung ×
    # km-Anteil` mit `if _km_total <= 0: continue` — ein Auto, das geladen hat, aber
    # nicht gefahren ist, verlor still seine Stromrechnung, und ein Auto mit eigener
    # Messung bekam den km-Anteil statt seiner Werte. Die Preis-Gewichte sind jetzt die
    # Netzladung DIESES Fahrzeugs je Monat (F-18, wie im E-Auto-Hub). Extern-Kosten
    # bleiben nach km-Anteil (die eine Funktion verteilt Extern nicht je Auto).
    total_eauto_km = sum(eauto_km_by_inv.values())
    netz_je_inv, netz_pro_monat_je_inv, pv_je_inv, pv_pro_monat_je_inv, _pv_monate = _ladung_je_fahrzeug(fakten)
    ev_preis_lookup = await ev_preis_je_monat(
        db, anlage_id, [(j, m, md) for (j, m), md in _pv_monate.items()],
        tarif_cache=_tarif_cache, preis_messung=_preis_messung,
    )
    emob_ersparnis = 0.0
    benzin_verbrauch = 0.0
    for _inv_id in sorted(set(eauto_km_by_inv) | set(netz_je_inv) | set(pv_je_inv)):
        _km_total = eauto_km_by_inv.get(_inv_id, 0.0)
        _share = _km_total / total_eauto_km if total_eauto_km > 0 else 0.0
        _car_result = berechne_eauto_ersparnis_periode(
            km_pro_monat=[
                (j, mo, km) for (j, mo), km in eauto_km_pro_monat_by_inv.get(_inv_id, {}).items()
            ],
            ladung_netz_kwh_gesamt=netz_je_inv.get(_inv_id, 0.0),
            ladung_pv_kwh_gesamt=pv_je_inv.get(_inv_id, 0.0),
            pv_strompreis_cent=netzbezug_preis_cent,
            monats_ev_preis_lookup=ev_preis_lookup,
            pv_pro_monat=pv_pro_monat_je_inv.get(_inv_id) or None,
            ladung_extern_euro_gesamt=emob_extern_euro_total * _share,
            wallbox_strompreis_cent=wallbox_preis_cent,
            eauto_parameter=getattr(inv_by_id.get(_inv_id), "parameter", None),
            monats_benzinpreis_lookup=benzinpreis_lookup,
            # F-18: der Tarif DES MONATS statt des heutigen, gewichtet mit der
            # Netzladung dieses Fahrzeugs je Monat.
            monats_strompreis_lookup=strompreis_lookup,
            netz_pro_monat=netz_pro_monat_je_inv.get(_inv_id) or None,
        )
        emob_ersparnis += _car_result.ersparnis_euro
        benzin_verbrauch += (_km_total / 100) * _car_result.verwendeter_verbrauch_l_100km
    emob_ersparnis = round(emob_ersparnis, 2)

    hat_balkonkraftwerk, hat_sonstiges = _hat_bkw_und_sonstiges(k)

    netzbezug_kosten, finanz_zeilen = await _finanz_zeilen_der_monate(
        db, anlage_id, md_pv, _tarif_cache, _preis_messung,
    )

    # §51 EEG: nicht vergüteter Erlös + zugehörige kWh kommen aus dem Aggregat;
    # `hat_neg_preis_daten` bleibt False, wenn KEIN Monat Tages-Aggregate hat,
    # und signalisiert dem Frontend „keine Strompreis-Mitschrift gepflegt".
    _finanz = berechne_finanz_aggregat(finanz_zeilen)
    einspeise_erloes = _finanz.einspeise_erloes_euro
    # #326: per-Monat summiert (Σ EV_m × flexpreis_m) statt Gesamt-EV × Ø-Preis —
    # deckungsgleich mit Auswertungen→Finanzen.
    ev_ersparnis = _finanz.ev_ersparnis_euro
    nicht_vergueteter_erloes_sum = _finanz.nicht_vergueteter_erloes_euro
    nicht_verguetete_kwh_sum = _finanz.nicht_verguetete_kwh
    hat_neg_preis_daten = _finanz.hat_neg_preis_daten
    # Netto-Kanon (ADR-002/P9): `pv_erzeugung_kwh` der Finanz-Zeile ist
    # „PV-Module + BKW" — der daraus abgeleitete Eigenverbrauch deckt den
    # BKW-Anteil also mit ab. `_finanz.bkw_ersparnis_euro` trägt deshalb NUR
    # noch die BKW-Monate OHNE erfasste Erzeugung (`bkw_finanz_beitrag`, oben);
    # für alle anderen ist er 0 und die Addition hier folgenlos. Den Term ganz
    # wegzulassen (Stand 2026-07-31) ließ genau diese Anlagen ihre Ersparnis
    # verlieren.
    # Der Netto-Ertrag selbst entsteht seit 03.10.2026 in der Ergebnis-Leiter (`berechne_ergebnis`, Stufe 1) — weiter
    # unten, sobald USt, Sonstiges und Erzeuger-Erlös feststehen. Hier stand er als vier Inline-Schritte.

    investition_vollkosten, investition_mehrkosten, investition_gesamt = _investitionssummen(investitionen, jahr)

    # N-228: die Jahres-Betriebskosten der HEUTE aktiven Komponenten gingen bis 03.10.2026 hier in die USt ein.
    # Seit dem einen USt-Eingang (`services/ust_satz.py`) zählt je Kalenderjahr, was in DIESEM Jahr aktiv war — der
    # Zeitraum-Abzug weiter unten trägt jede Komponente ohnehin über IHRE Laufzeit.

    steuerliche_beh = getattr(anlage, 'steuerliche_behandlung', None) or 'keine_ust'
    # USt auf den Eigenverbrauch — seit 03.10.2026 aus dem EINEN Eingang `services/ust_satz.py` (G1/E9, N-601):
    # je Kalenderjahr die im Jahr aktiven Investitionen (`ist_aktiv_im_zeitraum`, Regel 05.06.2026) für Bemessung UND
    # Betriebskosten, die abgeschlossenen Monate mit aktivem Erzeuger, Σ der Monats-Eigenverbräuche. Bis dahin nahm
    # diese Sicht ALLE Investitionen für die Bemessung (#123 ist eine Regel für Mengen, nicht für Kosten), die HEUTE
    # aktiven für die Betriebskosten und die Perioden-EV — und nannte für dasselbe Jahr eine andere Zahl als die
    # Monatsreihe (Probe 03.10.: 20,21 € gegen 35,96 €, ohne die inaktive Wallbox beide 18,90 €).
    ust_eigenverbrauch = ust_eigenverbrauch_zeitraum(anlage, investitionen, fakten)

    # #326: BKW-Ersparnis ebenfalls per-Monat (Σ BKW-EV_m × flexpreis_m).
    bkw_ersparnis = _finanz.bkw_ersparnis_euro
    sonstige_netto = mengen.sonstige_ertraege_gesamt - mengen.sonstige_ausgaben_gesamt
    # #326 (rilmor-mhrs): Die manuell gepflegten „Sonstige Erträge & Ausgaben"
    # gehören in den ANGEZEIGTEN Netto-Ertrag — exakt wie Auswertungen→Finanzen
    # (Einspeiseerlös + EV-Ersparnis + Sonstige-Erträge − Sonstige-Ausgaben).
    # Bisher floss sonstige_netto nur in kumulative_ersparnis/ROI ein, nicht in
    # die Netto-Ertrag-Kachel → das Cockpit zeigte eine andere Summe als die
    # Auswertungen. Aufschlagen NACH dem USt-Abzug (USt betrifft nur den
    # Eigenverbrauch, nicht die Finanzpositionen).

    # Konzept §9 Weg 2: gepflegte Erlöse einzelner Erzeuger mit **eigenem**
    # Einspeisetarif. Diese Sicht baut ihren Netto-Ertrag selbst aus den
    # Einzel-Komponenten zusammen (USt-Abzug dazwischen) — der Posten muss
    # deshalb hier addiert werden, sonst zeigte das Cockpit eine andere Summe
    # als Auswertungen und HA-Export. Dieselbe Klasse wie #326 eine Zeile höher.
    erzeuger_erloes_gesamt = sum(f.sonstiges.einspeise_erloes_euro for f in fakten)
    # Stufe 1 der Ergebnis-Leiter (GLOSSAR „Netto-Ertrag (PV)") — dieselbe Funktion wie Cockpit → Monat/Jahr.
    # `bkw_ersparnis_euro` trägt nur die BKW-Monate OHNE erfasste Erzeugung (P9); Sonstiges nach der USt, wie bisher.
    netto_ertrag = berechne_ergebnis(ErgebnisEingang(
        einspeise_erloes=einspeise_erloes,
        ev_ersparnis=ev_ersparnis,
        bkw_rest_ersparnis=_finanz.bkw_ersparnis_euro,
        erzeuger_erloes=erzeuger_erloes_gesamt,
        sonstige_netto=sonstige_netto,
        ust_anteil=ust_eigenverbrauch,
    )).netto_ertrag

    # CO2-Bilanz (DI-2: kanonischer Helper — dieselbe Bilanz wie der HA-Export)
    # N-588 (P15): die Menge hinter der Ersparnis — ohne die bewertbaren Wandlungsverluste der Monate.
    # N-659: die Verluste derselben Monate wie der Eigenverbrauch (`md_pv`) — wie die Ersparnis.
    eigenverbrauch_ohne_verluste = eigenverbrauch_ohne_verluste_kwh(
        eigenverbrauch, bewertbare_wandlungsverluste_aus_fakten(md_pv), None,
    )
    _co2 = berechne_co2_bilanz(
        eigenverbrauch_kwh=eigenverbrauch_ohne_verluste,
        # N-885 (N-88/F2b, N-256): nur die Geräte, die eine Heizung ersetzen — deren Wärme, Strom und Kühlstrom
        # (#263 K-2, E-B); `mengen.wp_*` bleiben die Mengen der Anlage für die Anzeige.
        wp_waerme_kwh=sum(f.wp.waerme_mit_ersatz_kwh for f in fakten),
        wp_strom_kwh=sum(f.wp.strom_mit_ersatz_kwh for f in fakten),
        wp_strom_kuehlen_kwh=sum(f.wp.strom_kuehlen_mit_ersatz_kwh for f in fakten),
        emob_km=emob_km,
        # CO₂ wie Geld (Gernot 15.12.2026): ohne die Ladung der Hybride in Monaten ohne erfasste km.
        emob_netz_ladung_kwh=sum(emob_ladung_der_co2_bilanz(f.emob)[1] for f in fakten),
        # N-672: die PV-Ladung trägt den Strommix wie die Netzladung (eine kWh ist einmal CO₂).
        emob_pv_ladung_kwh=sum(emob_ladung_der_co2_bilanz(f.emob)[0] for f in fakten),
        benzin_verbrauch_liter=benzin_verbrauch,
    )
    co2_pv = _co2.co2_pv_kg
    co2_wp = _co2.co2_wp_kg
    co2_emob = _co2.co2_emob_kg
    co2_gesamt = _co2.co2_gesamt_kg

    alle_monate, zeitraum_von, zeitraum_bis, anzahl_monate = _zeitraum(fakten)

    # N-228, Messseite: jede Komponente mit IHRER Laufzeit statt der
    # anlagenweiten Jahressumme über den ganzen Zeitraum. Am Dev-Bestand
    # gemessen: 1.291,67 € gegen 725,00 € bei zwei Komponenten mit gepflegten
    # Betriebskosten — der ROI-Fortschritt war entsprechend zu niedrig.
    # N-699 (12.10.2026): die Regel steht seitdem EINMAL im Layer (`core/berechnungen/betriebskosten.py`) — PDF,
    # Aussichten und Cockpit → Monat/Jahr rufen dieselbe Funktion.
    betriebskosten_zeitraum = betriebskosten_im_zeitraum(investitionen, alle_monate)
    # sonstige_netto steckt bereits in netto_ertrag (#326) — hier NICHT erneut
    # addieren, sonst Doppelzählung im ROI. Dasselbe gilt für `bkw_ersparnis`:
    # er ist seit P9 Teil von `netto_ertrag` (und bei mitgeschriebener BKW-
    # Erzeugung ohnehin 0, weil dann `ev_ersparnis` ihn trägt). Bis 2026-07-31
    # stand er hier zusätzlich — der ROI-Fortschritt war bei BKW-Besitzern um
    # die BKW-Ersparnis zu hoch.
    # Harte Regel Nr. 6 (21.12.2026): fehlt einem Monat die WP-Ersparnis (``wp_ersparnis_monate_ohne_wert`` > 0), ist
    # die Rendite eine Quote mit fehlendem Eingang — «—» statt einer Zahl aus der Teilsumme. Bis 21.12.2026 ging die
    # fehlende Ersparnis als 0 ein (Lauf 11, offener Punkt).
    _wp_luecke = bool(wp_felder.get("wp_ersparnis_monate_ohne_wert"))
    kumulative_ersparnis = netto_ertrag + (wp_ersparnis or 0.0) + emob_ersparnis - betriebskosten_zeitraum
    roi_fortschritt = (
        (kumulative_ersparnis / investition_gesamt * 100) if investition_gesamt > 0 and not _wp_luecke else None)

    # P4/§3 Regel 2: das Flag wird im selben Schritt ausgeliefert, in dem es
    # gesetzt wird. Grundgesamtheit ist `md_pv` — dieselbe Menge, aus der die
    # PV-Kopfzahl oben gebildet wurde; ein Monat, der gar nicht in die Summe
    # eingeht, darf sie auch nicht beschriften.
    hinweise = [h for h in (pv_unvollstaendig_hinweis(md_pv),) if h]

    return CockpitUebersichtResponse(
        pv_erzeugung_kwh=round(pv_erzeugung, 1),
        gesamtverbrauch_kwh=round(gesamtverbrauch, 1),
        netzbezug_kwh=round(netzbezug, 1),
        einspeisung_kwh=round(einspeisung, 1),
        direktverbrauch_kwh=round(direktverbrauch, 1),
        eigenverbrauch_kwh=round(eigenverbrauch, 1),
        wandlungsverluste_kwh=_q_verluste.zaehler,
        wandlungsverluste_bezug_kwh=_q_verluste.nenner,
        wandlungsverluste_prozent=wandlungsverluste_prozent(_q_verluste.zaehler, _q_verluste.nenner),
        eigenverbrauch_ohne_verluste_kwh=round(eigenverbrauch_ohne_verluste, 1),
        verluste_grund=verluste_grund_zeitraum(
            (f.erzeugung.wandlungsverluste_kwh, f.erzeugung.verluste_grund) for f in fakten),
        autarkie_prozent=round(autarkie, 1),
        eigenverbrauch_quote_prozent=round(ev_quote, 1),
        direktverbrauch_quote_prozent=round(dv_quote, 1),
        spezifischer_ertrag_kwh_kwp=round(spez_ertrag, 1) if spez_ertrag else None,
        anlagenleistung_kwp=round(anlagenleistung_kwp, 2),
        speicher_ladung_kwh=round(mengen.speicher_ladung, 1),
        speicher_entladung_kwh=round(mengen.speicher_entladung, 1),
        # `is not None`, nicht `if speicher_effizienz`: ein η von exakt 0,0 ist
        # eine Messung (geladen, nichts entnommen), keine fehlende Angabe.
        speicher_effizienz_prozent=round(speicher_effizienz, 1) if speicher_effizienz is not None else None,
        speicher_effizienz_quelle=_eta_speicher.quelle,
        speicher_vollzyklen=round(speicher_vollzyklen, 1) if speicher_vollzyklen is not None else None,
        speicher_kapazitaet_kwh=round(speicher_kapazitaet, 1),
        hat_speicher=hat_speicher,
        **wp_felder,
        emob_km=round(emob_km, 0),
        emob_ladung_kwh=round(emob_ladung, 1),
        emob_pv_anteil_prozent=round(emob_pv_anteil, 1) if emob_pv_anteil is not None else None,  # N-878: 0 % ist ein Wert
        emob_ersparnis_euro=round(emob_ersparnis, 2),
        emob_verbrauch_100km=round(emob_eff.wert, 1) if emob_eff.wert is not None else None,
        emob_verbrauch_quelle=emob_eff.quelle,
        hat_emobilitaet=hat_emobilitaet,
        bkw_erzeugung_kwh=round(mengen.bkw_erzeugung, 1),
        bkw_eigenverbrauch_kwh=round(mengen.bkw_eigenverbrauch, 1),
        hat_balkonkraftwerk=hat_balkonkraftwerk,
        sonstiges_erzeugung_kwh=round(mengen.sonstiges_erzeugung, 1),
        sonstiges_verbrauch_kwh=round(mengen.sonstiges_verbrauch, 1),
        hat_sonstiges=hat_sonstiges,
        einspeise_erloes_euro=round(einspeise_erloes, 2),
        einspeise_neg_preis_kwh=(
            round(nicht_verguetete_kwh_sum, 1) if hat_neg_preis_daten else None
        ),
        nicht_vergueteter_erloes_euro=(
            round(nicht_vergueteter_erloes_sum, 2) if hat_neg_preis_daten else None
        ),
        ev_ersparnis_euro=round(ev_ersparnis, 2),
        netzbezug_kosten_euro=round(netzbezug_kosten, 2),
        ust_eigenverbrauch_euro=round(ust_eigenverbrauch, 2) if ust_eigenverbrauch > 0 else None,
        netto_ertrag_euro=round(netto_ertrag, 2),
        bkw_ersparnis_euro=round(bkw_ersparnis, 2),
        sonstige_netto_euro=round(sonstige_netto, 2),
        jahres_rendite_prozent=round(roi_fortschritt, 1) if roi_fortschritt else None,
        investition_gesamt_euro=round(investition_gesamt, 2),
        investition_vollkosten_euro=round(investition_vollkosten, 2),
        investition_mehrkosten_euro=round(investition_mehrkosten, 2),
        steuerliche_behandlung=steuerliche_beh if steuerliche_beh != "keine_ust" else None,
        co2_pv_kg=round(co2_pv, 1),
        co2_wp_kg=round(co2_wp, 1),
        co2_emob_kg=round(co2_emob, 1),
        co2_gesamt_kg=round(co2_gesamt, 1),
        anzahl_monate=anzahl_monate,
        zeitraum_von=zeitraum_von,
        zeitraum_bis=zeitraum_bis,
        hinweise=hinweise,
    )


@dataclass(frozen=True)
class _Kontext:
    """Geteilte Eingänge der Phasen von `get_cockpit_uebersicht` (RF-32) — nur gelesen."""

    anlage_id: int
    investitionen: list
    inv_by_id: dict
    today: date
    fakten: list
    fenster: tuple


@dataclass(frozen=True)
class _Mengen:
    """Summen der Monats-Fakten über das Fenster (RF-32, Phase `_mengen_der_fakten`)."""

    speicher_ladung: float
    speicher_entladung: float
    wp_waerme: float
    wp_strom: float
    wp_waerme_abgeleitet: float
    wp_heizung: Optional[float]
    wp_warmwasser: Optional[float]
    bkw_erzeugung: float
    bkw_eigenverbrauch: float
    sonstiges_erzeugung: float
    sonstiges_verbrauch: float
    sonstige_ertraege_gesamt: float
    sonstige_ausgaben_gesamt: float


async def _monats_fakten_des_fensters(db: AsyncSession, anlage_id: int, jahr: Optional[int], _tarif_cache: dict):
    """RF-32 Phase: Fenster (`jahr` oder alle), Preis-Messung und die Monats-Fakten (ADR-002/P10)."""
    # =====================================================================
    # MONATSZEILE AUS DEN MONATS-FAKTEN (ADR-002/P10)
    # =====================================================================
    # Bis 2026-07-31 hat dieser Endpoint die IMD-Zeilen selbst geladen und
    # typweise zu Monatswerten gefaltet — knapp 160 Zeilen, die es in
    # `aussichten/finanzen.py`, `ha_export.py`, `jahresbericht.py` und
    # `investitionen/crud.py` in leicht abweichenden Fassungen noch einmal gab.
    # Die Rechnung hier war korrekt (Befund F-5 traf die anderen Sichten, nicht
    # diese) — genau das ist der Grund für den Umbau: **eine selbst faltende
    # Sicht ist die nächste Drift-Quelle**, auch wenn sie heute stimmt
    # (`docs/KONZEPT-MONATS-FAKTEN.md` §11).
    #
    # Die Schicht wendet Zeitfilter (#153/#155/#236: aktiv · Anschaffung ·
    # Stilllegung), Dienstwagen-Filter (#308) und die P7-PV-Auflösung genau
    # einmal an. Der Jahres-Filter läuft jetzt über `von`/`bis` — vorher filterte
    # er die IMD- und die Monatsdaten-Query, **nicht** aber `lade_pv_je_monat`:
    # bei `?jahr=` stand die PV ALLER Jahre in der Erzeugungs-Kachel, im
    # spezifischen Ertrag und in der Energiebilanz (kein Frontend-Aufrufer
    # übergibt heute ein Jahr, deshalb hat es niemand gesehen — s. Übergabe N-10).
    _fenster = ((jahr, 1), (jahr, 12)) if jahr else (None, None)
    _preis_messung = await lade_preis_aggregate_je_monat(
        db, anlage_id,
        von=date(_fenster[0][0], _fenster[0][1], 1) if _fenster[0] else None,
        bis=date(_fenster[1][0] + 1, 1, 1) if _fenster[1] else None,
    )
    fakten = await lade_monats_fakten(
        db, anlage_id, von=_fenster[0], bis=_fenster[1], tarif_cache=_tarif_cache,
        preis_messung=_preis_messung,
    )
    return _fenster, _preis_messung, fakten


def _mengen_der_fakten(fakten: list) -> _Mengen:
    """RF-32 Phase: Speicher-, WP-, BKW- und Sonstiges-Summen der Fakten samt dienstlicher Ladekosten."""
    speicher_ladung = sum(f.speicher.ladung_kwh for f in fakten)
    speicher_entladung = sum(f.speicher.entladung_kwh for f in fakten)
    wp_waerme = sum(f.wp.waerme_kwh for f in fakten)
    wp_strom = sum(f.wp.strom_kwh for f in fakten)
    # #263 K-2 (Konzept §3.5): Wärme, die aus `Strom × JAZ` abgeleitet wurde,
    # darf nicht wieder durch den Strom geteilt werden — heraus käme exakt die
    # gepflegte JAZ, also eine Zahl, die nichts misst.
    wp_waerme_abgeleitet = sum(f.wp.waerme_abgeleitet_kwh for f in fakten)
    # N-673: eine ungemessene Achse ist „keine Angabe" — die Summe gibt es nur, wenn ein Monat sie misst.
    wp_heizung = (sum(f.wp.heizung_kwh or 0.0 for f in fakten)
                  if any(f.wp.heizung_kwh is not None for f in fakten) else None)
    wp_warmwasser = (sum(f.wp.warmwasser_kwh or 0.0 for f in fakten)
                     if any(f.wp.warmwasser_kwh is not None for f in fakten) else None)
    bkw_erzeugung = sum(f.bkw.erzeugung_kwh for f in fakten)
    bkw_eigenverbrauch = sum(f.bkw.eigenverbrauch_gemessen_kwh for f in fakten)
    sonstiges_erzeugung = sum(f.sonstiges.erzeugung_kwh for f in fakten)
    sonstiges_verbrauch = sum(f.sonstiges.verbrauch_kwh for f in fakten)
    sonstige_ertraege_gesamt = sum(f.sonstiges.ertraege_euro for f in fakten)
    sonstige_ausgaben_gesamt = sum(f.sonstiges.ausgaben_euro for f in fakten)

    # Dienstliche Ladekosten über den Layer-SoT (ADR-001) — dieselbe Formel wie
    # in `aussichten.get_finanz_prognose` und im HA-Export, die sie bis
    # 2026-07-31 alle drei verschieden (bzw. gar nicht) rechneten.
    # Beide Preise stammen aus dem Tarif DES MONATS (P8): der Netzanteil aus dem
    # effektiven Wallbox-Preis (Flex-Ø vor Wallbox-Tarif vor Anlagentarif), der
    # PV-Anteil aus dem Netzbezugspreis. Letzteres nimmt die EV-Gutschrift
    # zurück, die `berechne_finanz_aggregat` unten für dieselben kWh
    # gutschreibt — der frühere Abzug zur Einspeisevergütung tat das nicht und
    # ließ dem Dienstwagen netto +22 ct je verschenkter kWh (N-18).
    # Die ENERGIEBILANZ oben bleibt davon unberührt: energetisch ist die Ladung
    # Eigenverbrauch hinter dem Zähler.
    # ⭐ N-633 (05.10.2026): der Posten kommt aus den Monats-Fakten (`EmobFakten.dienstliche_ladekosten_euro`, dort
    # über dieselbe Layer-Formel gebildet) — derselbe Wert, den Cockpit → Monat/Jahr, Tabelle und PDF als eigenen
    # Posten der Ergebnis-Leiter führen. Diese Sicht faltet ihn wie bisher in die Sonstigen Ausgaben (ihr Antwortfeld
    # `sonstige_netto_euro` trägt ihn, Bestandsproben `test_dienstliche_ladekosten_drei_sichten.py`,
    # `test_aussichten_finanz_aggregat_symmetrie.py`); der Netto-Ertrag ist in beiden Formen derselbe.
    dienstlich_ladekosten_euro = sum(f.emob.dienstliche_ladekosten_euro for f in fakten)
    sonstige_ausgaben_gesamt += dienstlich_ladekosten_euro
    return _Mengen(
        speicher_ladung=speicher_ladung,
        speicher_entladung=speicher_entladung,
        wp_waerme=wp_waerme,
        wp_strom=wp_strom,
        wp_waerme_abgeleitet=wp_waerme_abgeleitet,
        wp_heizung=wp_heizung,
        wp_warmwasser=wp_warmwasser,
        bkw_erzeugung=bkw_erzeugung,
        bkw_eigenverbrauch=bkw_eigenverbrauch,
        sonstiges_erzeugung=sonstiges_erzeugung,
        sonstiges_verbrauch=sonstiges_verbrauch,
        sonstige_ertraege_gesamt=sonstige_ertraege_gesamt,
        sonstige_ausgaben_gesamt=sonstige_ausgaben_gesamt,
    )


def _km_je_fahrzeug(fakten: list) -> tuple[dict, dict, dict]:
    """RF-32 Phase: km und elektrischer Fahrverbrauch je Fahrzeug (G20-2, #331)."""
    # G20-2: km PRO FAHRZEUG (inv.id) und pro Monat, damit das eMob-Ersparnis-
    # Aggregat = Σ der Per-Fahrzeug-Läufe (jeder mit dem Verbrauchs-Parameter
    # SEINES Fahrzeugs) ist statt EIN Lauf mit dem Referenz-Parameter des ersten
    # Autos ([[feedback_aggregator_symmetrie]]).
    eauto_km_by_inv: dict[int, float] = {}
    eauto_km_pro_monat_by_inv: dict[int, dict[tuple[int, int], float]] = {}
    # #331: derselbe Schnitt je Fahrzeug für den elektrischen Fahrverbrauch —
    # der PHEV-Anteil folgt aus DESSEN kWh und DESSEN kWh/100 km.
    eauto_fahrverbrauch_by_inv: dict[int, float] = {}
    for f in fakten:
        for _inv_id, _km in f.emob.km_je_fahrzeug.items():
            eauto_km_by_inv[_inv_id] = eauto_km_by_inv.get(_inv_id, 0.0) + _km
            _pm = eauto_km_pro_monat_by_inv.setdefault(_inv_id, {})
            _pm[f.schluessel] = _pm.get(f.schluessel, 0.0) + _km
        for _inv_id, _kwh in f.emob.fahrverbrauch_je_fahrzeug.items():
            eauto_fahrverbrauch_by_inv[_inv_id] = (
                eauto_fahrverbrauch_by_inv.get(_inv_id, 0.0) + _kwh
            )
    return eauto_km_by_inv, eauto_km_pro_monat_by_inv, eauto_fahrverbrauch_by_inv


async def _anlagenleistung_und_spez_ertrag(
    db: AsyncSession, k: _Kontext, anlage: Anlage, pv_monate, pv_erzeugung: float,
):
    """RF-32 Phase: Anlagenleistung der heute aktiven Erzeuger (P3-a) und spezifischer Ertrag (annualisiert)."""
    anlage_id, investitionen, today = k.anlage_id, k.investitionen, k.today
    anlagenleistung_kwp = 0.0
    # kWp über den SoT-Dispatcher (ADR-002/P3-a): er kennt für PV-Module
    # Spalte → `parameter` (#229) und für BKW zusätzlich `leistung_wp × anzahl`.
    # Die frühere Handschrift hier las bei `leistung_wp: null` `None * anzahl`
    # und warf einen TypeError — ein 500er in der Cockpit-Übersicht (N-H).
    #
    # N-266: `erzeuger_traeger` NACH dem `ist_aktiv_an`-Filter — ein
    # Balkonkraftwerk mit Modul-Kindern hat seine kWp abgetreten und wies die
    # Anlagenleistung sonst doppelt aus.
    heute_pv = [
        inv for inv in investitionen
        if inv.typ in ("pv-module", "balkonkraftwerk") and inv.ist_aktiv_an(today)
    ]
    for inv in erzeuger_traeger(heute_pv):
        anlagenleistung_kwp += get_erzeuger_kwp(inv)

    if anlagenleistung_kwp == 0 and anlage.leistung_kwp:
        anlagenleistung_kwp = anlage.leistung_kwp

    # Spezifischer Ertrag periodengenau & jahresverlauf-gewichtet (#YTD-spez-ertrag):
    # Roh-Division pv_erzeugung / kWp ergibt im laufenden Jahr einen viel zu
    # niedrigen Wert, weil der Nenner für 12 Monate ausgelegt ist. Naive
    # Proration (Monate/12) ignoriert den Jahresverlauf — Jan–Mai sind ~30%
    # des Jahresertrags, nicht 42%. Daher Periodenanteil über die
    # PVGIS-Monatsverteilung gewichten; Fallback auf typische 52°N-Verteilung
    # bzw. Gleichverteilung wenn keine PVGIS-Prognose vorliegt.
    #
    # WICHTIG (Folge-Bug "alle Jahre"): covered_months darf NUR Monate
    # enthalten, in denen tatsächlich eine PV-/BKW-Investition aktiv war.
    # Sonst rutschen WP-/Speicher-/Zähler-Monate aus der Zeit vor PV-Inbetrieb-
    # nahme rein, periode_anteil wird zu groß und spez_ertrag zu klein
    # (Symptom: ~300 kWh/kWp bei "alle Jahre").
    # Aus derselben Quelle wie `pv_erzeugung` oben: jeder Monat mit aufgelöster
    # PV zählt — gemessen ODER über das Aggregat gefüllt. Der frühere Aufbau
    # (rohe IMD-Zeilen, dann ein Fallback „nur wenn GAR keine IMD existieren")
    # trug denselben Fehler wie die Erzeugungssumme: bei gemischter Historie
    # fehlten die Aggregat-Monate, `periode_anteil` wurde zu klein und der
    # spezifische Ertrag entsprechend zu hoch.
    covered_months: set[tuple[int, int]] = set(pv_monate)

    # Annualisierung über den SoT-Helper (per-Monat-aktives kWp + saisonale
    # Gewichtung) — deckungsgleich mit dem HA-Export-Sensor
    # ([[feedback_aggregator_symmetrie]], Rainer-PN 2026-06-11).
    monatsgewichte: Optional[dict[int, float]] = None
    if covered_months and anlagenleistung_kwp > 0:
        pvgis = await lade_aktive_prognose(db, anlage_id)
        monatsgewichte = monatsgewichte_aus_pvgis(
            pvgis.monatswerte if pvgis else None
        ) or None

    spez_ertrag = berechne_spez_ertrag_annualisiert(
        pv_erzeugung_kwh=pv_erzeugung,
        covered_months=covered_months if anlagenleistung_kwp > 0 else set(),
        investitionen=investitionen,
        fallback_kwp=anlagenleistung_kwp,
        monatsgewichte=monatsgewichte,
    )
    return anlagenleistung_kwp, spez_ertrag


def _speicher_kennzahlen(k: _Kontext, speicher_ladung: float, speicher_entladung: float):
    """RF-32 Phase: Speicher-Flag, Kapazität, η (N-252) und Vollzyklen."""
    investitionen, today = k.investitionen, k.today
    speicher_invs = [i for i in investitionen if i.typ == "speicher" and i.ist_aktiv_an(today)]
    hat_speicher = len(speicher_invs) > 0
    speicher_kapazitaet = sum(
        get_speicher_kapazitaet_kwh(i) or 0 for i in speicher_invs
    )
    # η über den Layer-SoT statt als eigene Division (N-252). Der Zeitraum ist
    # hier ein ganzes Jahr — lang genug, dass sich der SoC-Übertrag der
    # Monatsgrenzen ausmittelt, deshalb das Etikett `fenster_lang`. Die
    # Obergrenze gilt trotzdem: über 100 % ist keine Aussage über den Speicher,
    # sondern über die Pflege der beiden Mengen (s. Docstring des SoT).
    _eta_speicher = speicher_wirkungsgrad(
        speicher_ladung, speicher_entladung, None, langes_fenster_quelle="fenster_lang"
    )
    speicher_effizienz = _eta_speicher.prozent
    # Vollzyklen = ENTLADUNG ÷ Kapazität über den Layer-SoT. Hier stand bis zum
    # 04.08. die LADUNG — die eine Route, die der Kanon-Sweep vom 2026-07-28
    # (Entscheid Gernot, Rainer-PN 89768) übersehen hat. Die beiden Zahlen
    # liegen genau um den Speicher-Wirkungsgrad auseinander; die Begründung
    # („ein Vollzyklus ist die einmal entnommene Kapazität") steht im Docstring
    # von `vollzyklen`. Der Wert hatte hier keinen Client-Leser — mit dem
    # Speicher-Block in Cockpit → Jahr (#358 Phase 1) bekommt er einen. Eingang: die Entladung der Monate mit Wert, auch
    # 0 (Harte Regel «Zähler und HA-Parität» Nr. 2 c) — ohne einen Monat mit Wert keine Zahl statt 0.
    speicher_vollzyklen = berechne_vollzyklen(speicher_entladung_der_fakten(k.fakten), speicher_kapazitaet)
    return hat_speicher, speicher_kapazitaet, _eta_speicher, speicher_effizienz, speicher_vollzyklen


async def _waermepumpe(db: AsyncSession, k: _Kontext, mengen: _Mengen) -> tuple[Optional[float], dict]:
    """RF-32 Phase: der Wärmepumpen-Block — Kennzahlen je Gerät, Jahreskennzahlen, Arbeitszahl (E1b-Schranke),
    WP-Ersparnis (N-609) und die `wp_*`-Felder der Antwort (gleiche Ausdrücke wie zuvor im Antwort-Aufruf)."""
    anlage_id, investitionen, today, fakten = k.anlage_id, k.investitionen, k.today, k.fakten
    inv_by_id, _fenster = k.inv_by_id, k.fenster
    wp_invs = [i for i in investitionen if i.typ == "waermepumpe" and i.ist_aktiv_an(today)]
    hat_waermepumpe = len(wp_invs) > 0
    # JAZ/COP nur wenn beide Seiten **gemessen** sind. Zwei Fälle, ein „—":
    # (a) kein Wärmemengenzähler → wp_waerme=0 obwohl Strom läuft (die Formel
    #     lieferte früher 0.0, also eine irreführende JAZ);
    # (b) #263 K-2: die Wärme ist aus `Strom × JAZ` abgeleitet — dann wäre das
    #     Ergebnis die gepflegte JAZ selbst (Konzept §3.5, zirkulär).
    # Beide Fälle liegen seit 2026-08-26 im Layer (R2, Befund W-3).
    # R2 (26.08.2026): Diese Stelle kannte bisher **nur** die abgeleitete Wärme.
    # Die Abgrenzungs-Lagen — Heizstab am Zähler, bivalenter Zweiterzeuger,
    # mehrere Geräte mit nur einer Wärmequelle — fehlten hier vollständig; die
    # Jahressicht zeigte deshalb eine Zahl, die der Hub daneben schon
    # verweigerte. Dieselbe Klasse wie W-3, eine Sicht weiter.
    # ── B4 (C-1) → B6/Y-2: der ganze Kennzahl-Satz für Cockpit → Jahr kommt aus
    # EINER Service-Funktion, die auch der PDF-Jahresbericht liest
    # (`services/waermepumpe_jahreskennzahlen.py`, dort die Regeln). Bis zum
    # 05.09.2026 stand die Faltung hier, und der Bericht rechnete daneben eine
    # eigene Arbeitszahl ohne Grund. Die Namen darunter bleiben, damit die
    # Antwort-Zuordnung unten unverändert lesbar ist.
    # ⭐ **Die Geräte-Kennzahlen stehen VOR der Faltung** (WK-16h): Aus ihnen
    # kommt die anlagenweite Achsen-Menge, und die braucht die Faltung für die
    # Funktions-Arbeitszahlen (R-2). Der Aufruf hing bis dahin unter der
    # Faltung; er hängt an nichts aus ihr (`wp_invs` + `_fenster`).
    _wp_kennzahlen_je_geraet = await lade_kennzahlen_je_geraet(
        db, anlage_id, wp_invs,
        von=_fenster[0], bis=_fenster[1],
    )
    _wpk = waermepumpe_jahreskennzahlen(
        fakten, wp_invs,
        waerme_achsen=achsen_der_anlage(_wp_kennzahlen_je_geraet),
    )
    wp_abgrenzung = _wpk.abgrenzung
    # ── E1b: die anlagenweite Zahl als Schranke statt als Strich ───────────
    #
    # ⭐ **Hier stand bis 14.09.2026 `_wpk.arbeitszahl`**, und die sperrte bei
    # gemischten Bauarten und bei Geräten ohne Wärmemeldung. Beide Lagen machen
    # den Nenner zu **groß** — der Quotient ist dann eine untere Schranke und
    # als solche wahr (ADR-002/P4).
    #
    # ⛔ **`_wpk.arbeitszahl` bleibt unangetastet und wird weiter geliefert** —
    # der PDF-Jahresbericht liest sie (`pdf/builders/jahresbericht.py`), und dort
    # ist eine Zahl ohne sichtbares „≥" genau das, was P4 verbietet. Zwei
    # Fragen, zwei Größen.
    _wp_strom_ohne_waerme, _wp_geraete_ohne_waerme = schranken_eingang(
        _wp_kennzahlen_je_geraet,
    )
    # D-Sicht 3: EINMAL gebaut — Tabelle und Kasten lesen dieselben Zeilen (R-4).
    _wp_block_geraete = geraete_zeilen(_wp_kennzahlen_je_geraet)
    # HA-Bauform E4d (Bauplan §8a, Entscheid Master H-4): Strom UND Wärme im Fenster GEMESSEN 0 ⇒ Stufe 3 mit dem
    # Zeitraum-Grund wie in Cockpit → Monat. Die Summen der Fakten sind `float` mit 0-Default — erst die Marken
    # `strom_gemessen`/`waerme_gemessen` sagen, ob die 0 gemessen ist; ohne Messung bleibt es bei Stufe 1.
    from backend.core.berechnungen.waermepumpe_kennzahl import kein_betrieb_grund_der_achsen

    _wp_strom_gemessen = any(f.wp.strom_gemessen for f in fakten)
    _wp_waerme_gemessen = any(f.wp.waerme_gemessen for f in fakten)
    _wp_null_gemessen = _wp_strom_gemessen and _wp_waerme_gemessen
    # Gegenfall (§8a, Nachtrag): eine 0 ohne Marke ist „nicht erfasst" und geht als ``None`` in den Layer — Strom
    # gemessen 0 bei nicht erfasster Wärme ⇒ Stufe 5 „kein Wärmemengenzähler zugeordnet" statt Stufe 1. Über 0
    # bleibt jeder Wert, wie er ist.
    _wp_az = systemarbeitszahl(
        _wpk.waerme_kwh if (_wpk.waerme_kwh or _wp_waerme_gemessen) else None,
        _wpk.strom_kwh if (_wpk.strom_kwh or _wp_strom_gemessen) else None,
        kein_betrieb_grund=(
            kein_betrieb_grund_der_achsen(achsen_der_anlage(_wp_kennzahlen_je_geraet)) if _wp_null_gemessen else None
        ),
        waerme_abgeleitet_kwh=_wpk.waerme_abgeleitet_kwh,
        kuehlstrom_kwh=_wpk.funktionsfremd_abzug_kwh,
        strom_ohne_waerme_kwh=_wp_strom_ohne_waerme,
        geraete_ohne_waerme=_wp_geraete_ohne_waerme,
        abgrenzung_verletzt=_wpk.abgrenzung_sperrt,
    )
    wp_cop = _wp_az.wert
    _wp_stoerung = _wpk.abgrenzung_stoerung
    _wp_hat_split = _wpk.hat_split
    _wp_strom_heizen = _wpk.strom_heizen_kwh
    _wp_strom_ww = _wpk.strom_warmwasser_kwh
    _wp_az_funktion = _wpk.je_funktion
    _wp_az_k = _wpk.kuehlen
    _wp_hat_modus = _wpk.hat_modus
    _wp_modus = {
        "heizen": _wpk.betriebsarten.heizen_kwh,
        "kuehlen": _wpk.betriebsarten.kuehlen_kwh,
        "warmwasser": _wpk.betriebsarten.warmwasser_kwh,
        "lueften": _wpk.betriebsarten.lueften_kwh,
        "entfeuchten": _wpk.betriebsarten.entfeuchten_kwh,
        "nutz_lueften": _wpk.betriebsarten.nutzenergie_lueften_kwh,
        "nutz_entfeuchten": _wpk.betriebsarten.nutzenergie_entfeuchten_kwh,
        "rest": _wpk.betriebsarten.nicht_aufgeteilt_kwh,
        "abdeckung": _wpk.betriebsarten.abdeckung_h,
        "bezug": _wpk.betriebsarten.bezug_kwh,
        "gemessen": _wpk.betriebsarten.gemessen,
    }
    _wp_abgeleitet = _wpk.abgeleitet
    _wp_herkunft = _wpk.herkunft
    _wp_vorbehalt = _wpk.vorbehalt
    # ⭐ N-609 (04.10.2026): die WP-Ersparnis ist die Σ der Gerätezeilen je Monat — dieselbe Zeile wie im T-Konto
    # von Cockpit → Monat (N-605), mit den Parametern JEDES Geräts, dem WP-Tarif und dem Gaspreis DES MONATS (P8).
    # Hier stand bis dahin ein Aggregat über die Jahresmengen mit dem Parametersatz der ERSTEN Wärmepumpe und dem
    # HEUTIGEN Tarif, ohne Monats-Gaspreis: zwei WP 50 statt 110 €, Tarifwechsel 0 statt 25 €, Gaspreis 25 statt
    # 65 €, Zusatzkosten 85 statt 105 €. Die Zahl geht in `kumulative_ersparnis` → `jahres_rendite_prozent`.
    # Etappe 1 Lauf 11 (Harte Regel Nr. 6): Σ über die Monate mit Wert; ein Monat, dem eine aktive Wärmepumpe ohne
    # Zeile fehlt, steht in `wp_ersparnis_monate_ohne_wert` — ohne einen Monat mit Wert ist die Summe kein Wert.
    _wp_monate = [wp_ersparnis_monat_mit_luecke(f, inv_by_id) for f in fakten]
    _wp_werte = [w for w, _ in _wp_monate if w is not None]
    wp_ersparnis_monate_ohne_wert = sum(1 for _, fehlt in _wp_monate if fehlt)
    # R1 (Lauf 13): ein Monat, in dem neben einer Wärmepumpe mit Wert einer anderen der Wert fehlt, macht die Summe
    # «unvollständig» (`vorbehalt_mit_luecke` unten) — ein Monat ganz ohne Wert ist die Lücke des Monats, nicht des Geräts.
    wp_ersparnis: Optional[float] = (
        sum(_wp_werte) if _wp_werte or not wp_ersparnis_monate_ohne_wert else None)
    wp_felder = dict(
        wp_waerme_kwh=round(mengen.wp_waerme, 1),
        wp_strom_kwh=round(mengen.wp_strom, 1),
        wp_heizung_kwh=round(mengen.wp_heizung, 1) if mengen.wp_heizung is not None else None,
        wp_warmwasser_kwh=round(mengen.wp_warmwasser, 1) if mengen.wp_warmwasser is not None else None,
        wp_cop=round(wp_cop, 2) if wp_cop else None,
        wp_cop_grund=_wp_az.grund,
        wp_ersparnis_euro=round(wp_ersparnis, 2) if wp_ersparnis is not None else None,
        wp_ersparnis_monate_ohne_wert=wp_ersparnis_monate_ohne_wert,
        hat_waermepumpe=hat_waermepumpe,
        wp_cop_hinweis=_wp_az.hinweis,
        wp_cop_ist_schranke=_wp_az.ist_schranke,
        wp_cop_schranke_hinweis=_wp_az.schranke_hinweis,
        wp_geraete=_wp_block_geraete,
        # R-4: die Geräte-Ausstattungsgründe, dedupliziert gegen die Zeilen
        # darüber (WK-16h/N-502).
        wp_moeglich=was_noch_moeglich([
            ("Arbeitszahl", _wp_az.grund),
            ("Arbeitszahl Heizen", _wp_az_funktion.heizen.grund),
            ("Arbeitszahl Warmwasser", _wp_az_funktion.warmwasser.grund),
            ("Arbeitszahl Kühlen", _wp_az_k.grund),
        ], _wp_block_geraete),
        wp_jaz_zaehler_kwh=_wp_az.zaehler_kwh,
        wp_jaz_nenner_kwh=_wp_az.nenner_kwh,
        wp_waerme_abgeleitet=_wp_abgeleitet,
        wp_waerme_herkunft=_wp_herkunft,
        wp_ersparnis_vorbehalt=vorbehalt_mit_luecke(_wp_vorbehalt, any(w is not None and fehlt for w, fehlt in _wp_monate)),
        wp_strom_heizen_kwh=round(_wp_strom_heizen, 1) if _wp_hat_split else None,
        wp_strom_warmwasser_kwh=round(_wp_strom_ww, 1) if _wp_hat_split else None,
        wp_jaz_heizen=(
            round(_wp_az_funktion.heizen.wert, 2) if _wp_az_funktion.heizen.wert is not None else None
        ),
        wp_jaz_heizen_grund=_wp_az_funktion.heizen.grund,
        wp_jaz_warmwasser=(
            round(_wp_az_funktion.warmwasser.wert, 2)
            if _wp_az_funktion.warmwasser.wert is not None else None
        ),
        wp_jaz_warmwasser_grund=_wp_az_funktion.warmwasser.grund,
        wp_jaz_kuehlen=round(_wp_az_k.wert, 2) if _wp_az_k.wert is not None else None,
        wp_jaz_kuehlen_grund=_wp_az_k.grund,
        wp_kaelte_kwh=round(_wpk.kaelte_kwh, 2) if _wpk.kaelte_kwh > 0 else None,
        wp_hub_hilft=hub_hilft(
            _wp_az.grund,
            _wp_az_funktion.heizen.grund,
            _wp_az_funktion.warmwasser.grund,
            _wp_az_k.grund,
            ist_schranke=_wp_az.ist_schranke,
        ),
        wp_modus_strom_heizen_kwh=round(_wp_modus["heizen"], 1) if _wp_hat_modus else None,
        wp_modus_strom_kuehlen_kwh=round(_wp_modus["kuehlen"], 1) if _wp_hat_modus else None,
        wp_modus_strom_warmwasser_kwh=round(_wp_modus["warmwasser"], 1) if _wp_hat_modus else None,
        wp_modus_strom_lueften_kwh=round(_wp_modus["lueften"], 1) if _wp_hat_modus else None,
        wp_modus_strom_entfeuchten_kwh=round(_wp_modus["entfeuchten"], 1) if _wp_hat_modus else None,
        # R-C: die Zeile erscheint **nur mit Zahl** — ohne Zaehler gaebe es
        # sonst an jeder Waermepumpe zwei 0-Zeilen (E4: „Wer sie nicht erfasst,
        # sieht sie nicht.").
        wp_modus_nutzenergie_lueften_kwh=(
            round(_wp_modus["nutz_lueften"], 1) or None),
        wp_modus_nutzenergie_entfeuchten_kwh=(
            round(_wp_modus["nutz_entfeuchten"], 1) or None),
        wp_modus_nicht_aufgeteilt_kwh=round(_wp_modus["rest"], 1) if _wp_hat_modus else None,
        wp_modus_abdeckung_h=round(_wp_modus["abdeckung"], 1) if _wp_hat_modus else None,
        wp_modus_strom_bezug_kwh=round(_wp_modus["bezug"], 1) if _wp_hat_modus else None,
        wp_modus_gemessen=_wp_modus["gemessen"] if _wp_hat_modus else None,
        # P-433-3 S2 (E-P3-5): die Ausweis-Zahl des Zeitraums — Σ der Monate, Geräte-Regel über die Vereinigung.
        **_ohne_zusatzheizung_zeitraum(fakten, _wp_az),
    )
    return wp_ersparnis, wp_felder


def _ohne_zusatzheizung_zeitraum(fakten, wp_az) -> dict:
    """P-433-3 S2: Heizstab-Strom = Σ der Monate mit Zähler (``None``, wenn keiner einen trägt); die Geräte-Regel über
    die Vereinigung der Geräte je Seite (Strom-Beitrag bzw. Heizstab-Zähler) des Zeitraums. Die Zahl entsteht in
    ``waerme_klima_block.ohne_zusatzheizung_felder`` (Layer) mit der Systemarbeitszahl des Zeitraums."""
    from backend.services.waerme_klima_block import ohne_zusatzheizung_felder

    gemessen = [f.wp.heizstab_kwh for f in fakten if f.wp.heizstab_kwh is not None]
    return ohne_zusatzheizung_felder(
        sum(gemessen) if gemessen else None, wp_az,
        geraete_mit_strom=set().union(*(f.wp.geraete_mit_strom for f in fakten)),
        geraete_mit_heizstab=set().union(*(f.wp.geraete_mit_heizstab for f in fakten)),
    )


def _emob_anzeige(k: _Kontext, emob_ladung: float, emob_pv_ladung: float):
    """RF-32 Phase: E-Mobilitäts-Flag (ohne Dienstwagen) und PV-Anteil der Heimladung — ``emob_ladung`` ist die Ladung
    mit PV-Wert (N-878)."""
    investitionen, today = k.investitionen, k.today
    emob_invs = [
        i for i in investitionen
        if i.typ in ("e-auto", "wallbox")
        and i.ist_aktiv_an(today)
        and not ist_dienstlich(i)
        and not ist_gast_eauto(i)  # E-15: ein Gastfahrzeug allein ist keine E-Mobilität des Haushalts
    ]
    hat_emobilitaet = len(emob_invs) > 0
    emob_pv_anteil = pv_anteil_prozent(emob_pv_ladung, emob_ladung)  # Layer, Päckchen Z1b
    return hat_emobilitaet, emob_pv_anteil


def _ladung_je_fahrzeug(fakten: list):
    """RF-32 Phase: Netz- und PV-Heimladung je Fahrzeug und Monat (N-555 Stufe 2, N-672)."""
    netz_je_inv: dict[int, float] = {}
    netz_pro_monat_je_inv: dict[int, list[tuple[int, int, float]]] = {}
    # ⭐ N-672 (eine kWh ist einmal Geld): die PV-Ladung jedes Fahrzeugs je Monat — sie trägt den Preis, zu dem die
    # Eigenverbrauchs-Ersparnis unten (`baue_finanz_zeile`) sie gutschreibt. Bis 11.10.2026 ging nur die Netzladung
    # hinein, die PV-Ladung war „kostenlos" und stand damit zweimal als Geld im Ergebnis.
    pv_je_inv: dict[int, float] = {}
    pv_pro_monat_je_inv: dict[int, list[tuple[int, int, float]]] = {}
    _pv_monate: dict[tuple[int, int], object] = {}
    for f in fakten:
        for _inv_id, _auto in f.emob.je_auto.items():
            # E-16/E-19 Satz 3: ein Plug-in-Hybrid ohne erfasste km hat im Monat keine Ersparnis — seine Ladung geht
            # nicht in deren Eingänge (die Menge bleibt in `emob_ladung` oben).
            if _inv_id in f.emob.km_nicht_erfasst:
                continue
            if _auto.netz_kwh:
                netz_je_inv[_inv_id] = netz_je_inv.get(_inv_id, 0.0) + _auto.netz_kwh
                netz_pro_monat_je_inv.setdefault(_inv_id, []).append(
                    (f.schluessel[0], f.schluessel[1], _auto.netz_kwh)
                )
            if _auto.pv_kwh:
                pv_je_inv[_inv_id] = pv_je_inv.get(_inv_id, 0.0) + _auto.pv_kwh
                pv_pro_monat_je_inv.setdefault(_inv_id, []).append(
                    (f.schluessel[0], f.schluessel[1], _auto.pv_kwh)
                )
                _pv_monate[f.schluessel] = f.meta.monatsdaten
    return netz_je_inv, netz_pro_monat_je_inv, pv_je_inv, pv_pro_monat_je_inv, _pv_monate


def _hat_bkw_und_sonstiges(k: _Kontext) -> tuple[bool, bool]:
    """RF-32 Phase: Flags Balkonkraftwerk und Sonstiges (heute aktiv)."""
    investitionen, today = k.investitionen, k.today
    bkw_invs = [i for i in investitionen if i.typ == "balkonkraftwerk" and i.ist_aktiv_an(today)]
    hat_balkonkraftwerk = len(bkw_invs) > 0

    sonstiges_invs = [i for i in investitionen if i.typ == "sonstiges" and i.ist_aktiv_an(today)]
    hat_sonstiges = len(sonstiges_invs) > 0
    return hat_balkonkraftwerk, hat_sonstiges


async def _finanz_zeilen_der_monate(
    db: AsyncSession, anlage_id: int, md_pv: list, _tarif_cache: dict, _preis_messung,
) -> tuple[float, list[FinanzMonatsZeile]]:
    """RF-32 Phase: Netzbezugskosten und Finanz-Zeilen der Monate mit aktivem Erzeuger (`md_pv`)."""
    # Finanzen — die Zeile entsteht aus dem Monats-Fakt (`finanz_zeile_eingabe`),
    # nicht mehr aus site-eigenen Maps. Der Tarif je Monat kommt aus demselben
    # `_tarif_cache`, den auch die Schicht benutzt.
    netzbezug_kosten = 0.0
    # #326: Finanz-Aggregation (Einspeise-Erlös §51 + EV-/BKW-Ersparnis) über den
    # SoT-Helper `berechne_finanz_aggregat` — per-Monat mit dem Monats-Flexpreis
    # (Σ EV_m × p_m), deckungsgleich mit Jahresbericht-PDF, HA-Export und
    # Auswertungen→Finanzen. Kein netzbezug-gewichteter Ø-Preis mehr.
    finanz_zeilen: list[FinanzMonatsZeile] = []

    # PV-Window-gefiltert (md_pv): Einspeise-Erlös, Netzbezugskosten und die
    # per-Monat-EV-/BKW-Ersparnis zählen nur Monate mit aktiver PV — wie die
    # Energiebilanz oben und der Amortisations-Pfad in aussichten.
    for f in md_pv:
        # Netzbezugskosten: derselbe effektive Preis wie in der Finanz-Zeile
        # (Flex-Ø vor Monats-Arbeitspreis, P8) plus der Grundpreis des Monats.
        # N-770 E2: die eine Bildungsstelle der Stromrechnung (`monats_fakten.stromrechnung_euro`).
        netzbezug_kosten += stromrechnung_euro(
            f.zaehler.netzbezug_kwh,
            f.tarif.netzbezug_preis_cent,
            f.tarif.grundpreis_euro_monat,
            # N-770/N-771: der gemessene Netzbezug zum WP-/Wallbox-Tarif zu dessen Preis.
            komponenten_anteile_des_fakts(f),
        )
        # #326: FinanzMonatsZeile über den gemeinsamen Builder (einzige erlaubte
        # Konstruktions-Stelle, Wächter).
        finanz_zeilen.append(await baue_finanz_zeile(
            db, anlage_id, finanz_zeile_eingabe(f), tarif_cache=_tarif_cache,
            preis_messung=_preis_messung,
        ))
    return netzbezug_kosten, finanz_zeilen


def _investitionssummen(investitionen, jahr: Optional[int]) -> tuple[float, float, float]:
    """RF-32 Phase: Vollkosten, relevante Mehrkosten (Rendite-Nenner, N-720) und `investition_gesamt` (N-137)."""
    investition_vollkosten = sum(i.anschaffungskosten_gesamt or 0 for i in investitionen)
    # Zugleich die kanonische USt-Bemessungsgrundlage (N-129) — die Formel stand
    # hier als Inline-Kopie, jetzt liegt sie im Layer.
    # ⭐ N-720 (12.10.2026, Entscheid Master): im EINZELJAHR nur die Investitionen mit Anschaffungsdatum ≤ 31.12. des
    # Jahres (ohne Datum bleiben sie) — dieselbe Grenze wie der Kapitaleinsatz des Fortschritts zum Stichtag (N-699,
    # `aussichten/finanz_eingaenge.py`). Bis dahin teilte die Rendite eines Jahres auch durch später gekaufte
    # Investitionen (T2: 2024 6,7 % auf 15 000 € statt 10,1 % auf 10 000 €; das PDF nannte zwei Kapitalsummen für
    # dasselbe Jahr). Gesamtzeitraum unverändert. `investitionen` selbst bleibt die volle Liste (#123).
    investitionen_im_nenner = (
        [i for i in investitionen if i.anschaffungsdatum is None or i.anschaffungsdatum <= date(jahr, 12, 31)]
        if jahr else investitionen
    )
    investition_mehrkosten = relevante_kosten_aus_investitionen(investitionen_im_nenner)

    # N-137/N-134: Hier stand bis 04.08. eine dritte Summe — PV-System voll +
    # WP-/eAuto-Mehrkosten aus `parameter["alternativ_kosten_euro"]` + Sonstiges
    # voll. Dieser Parameter-Schlüssel hat baumweit KEINEN Schreiber; gepflegt
    # wird die Spalte `anschaffungskosten_alternativ`, die der Daten-Checker mit
    # WARNING einfordert. Die Summe rechnete also mit Festannahmen (8.000 /
    # 35.000 €) an genau dem Feld vorbei, nach dem eedc fragt — und ein Fallback
    # darunter setzte bei 0 auf die VOLLkosten, also auf eine vierte Lesart.
    # Wortgleich stand sie ein zweites Mal in `aussichten/finanzen.py`.
    #
    # Seit dem Entscheid zu N-137 gibt es EINE Definition relevanter Kosten
    # (Mehrkosten, Layer-SoT). `investition_gesamt_euro` bleibt als Feld
    # erhalten — es ist ausgeliefert und typisiert (`api/cockpit.ts`) —, trägt
    # aber denselben Wert wie `investition_mehrkosten_euro`. Der Fallback
    # entfällt: sind die relevanten Kosten 0, gibt es nichts zu amortisieren,
    # und der ROI-Fortschritt sagt das (None), statt gegen die Vollkosten zu
    # rechnen.
    investition_gesamt = investition_mehrkosten
    return investition_vollkosten, investition_mehrkosten, investition_gesamt


def _zeitraum(fakten: list):
    """RF-32 Phase: Monatsmenge des Zeitraums, erster/letzter Monat und Anzahl."""
    # Zeitraum — jeder Monat mit einer Spur: Zählerzeile, sichtbare IMD-Zeile
    # oder aufgelöste PV. Genau das ist die Kandidaten-Menge der Schicht.
    zeitraum_von = None
    zeitraum_bis = None
    anzahl_monate = 0
    alle_monate: set[tuple[int, int]] = {f.schluessel for f in fakten}

    if alle_monate:
        sorted_alle = sorted(alle_monate)
        first = sorted_alle[0]
        last = sorted_alle[-1]
        zeitraum_von = f"{first[0]}-{first[1]:02d}"
        zeitraum_bis = f"{last[0]}-{last[1]:02d}"
        anzahl_monate = len(alle_monate)
    return alle_monate, zeitraum_von, zeitraum_bis, anzahl_monate
