"""
Cockpit Komponenten-Zeitreihe — Monatliche Zeitreihe aller Investitions-Komponenten.
"""

from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.api.deps import get_db
from backend.models.investition import Investition
from backend.core.berechnungen import (
    eauto_effizienz_zeitraum,
    einspeise_erloes_euro,
    speicher_wirkungsgrad,
)
from backend.core.berechnungen.pv_anteil_ladung import pv_anteil_prozent
from backend.core.berechnungen.waermepumpe_kennzahl import (
    abgrenzungs_grund, arbeitszahl,
)
from backend.api.routes.cockpit._shared import MONATSNAMEN
from backend.services.monats_fakten import (
    MonatsFakt, eauto_effizienz_des_fakts, komponenten_anteile_des_fakts, lade_monats_fakten, stromrechnung_euro,
)
from backend.services.wp_wirtschaftlichkeit import wp_ersparnis_monat_mit_luecke

router = APIRouter()

#: Die Gerätetypen, die diese Sicht als Komponente führt. Sie entscheidet
#: mit `MetaFakten.typen_mit_zeile`, ob ein Monat überhaupt eine Zeile bekommt
#: — die Sicht zeigt seit jeher nur Monate, für die eine Komponente (oder eine
#: Finanz-Position) etwas beigetragen hat, nicht jeden Monat mit Zählerzeile.
_KOMPONENTEN_TYPEN = frozenset(
    {"speicher", "waermepumpe", "e-auto", "wallbox", "balkonkraftwerk", "sonstiges"}
)


def _hat_komponenten_zeile(fakt: MonatsFakt) -> bool:
    """Erzeugt dieser Monat eine Zeile in der Komponenten-Zeitreihe?

    Zwei Wege, beide seit jeher im Verhalten dieser Route: eine sichtbare
    IMD-Zeile eines Komponenten-Typs **oder** eine manuell gepflegte
    Finanz-Position (die hängt nicht am Typ — #310 — und kann auch auf der
    Anlage-Ebene liegen, G19-1). Ein Monat mit bloßer Zählerzeile erzeugt
    hier **keine** Zeile; das ist Cockpit → Jahr, nicht diese Sicht.
    """
    if fakt.meta.typen_mit_zeile & _KOMPONENTEN_TYPEN:
        return True
    return bool(fakt.sonstiges.ertraege_euro or fakt.sonstiges.ausgaben_euro)


class KomponentenMonat(BaseModel):
    """Monatswerte für alle Komponenten (NUR aus InvestitionMonatsdaten)."""
    jahr: int
    monat: int
    monat_name: str
    speicher_ladung_kwh: float
    speicher_entladung_kwh: float
    speicher_effizienz_prozent: Optional[float]
    #: Herkunft der η-Aussage — trennt „kein Speicher" von „die Mengen
    #: widersprechen sich" (Layer-SoT `speicher_wirkungsgrad`).
    speicher_effizienz_quelle: Optional[str] = None
    speicher_arbitrage_kwh: float
    speicher_arbitrage_preis_cent: Optional[float]
    wp_waerme_kwh: float
    wp_strom_kwh: float
    wp_cop: Optional[float]
    #: Warum es die Zahl nicht gibt (**S3**). Bis 02.09.2026 nahm der Hub nur
    #: `.wert`; der Grund entstand im Layer und wurde hier verworfen.
    wp_cop_grund: Optional[str]
    #: N-673: ``None`` = keine Angabe (kein Gerät misst die Achse), nicht 0.
    wp_heizung_kwh: Optional[float] = None
    wp_warmwasser_kwh: Optional[float] = None
    wp_strom_heizen_kwh: float
    wp_strom_warmwasser_kwh: float
    # ── Modus-Split (#263 K-2, S4) ──────────────────────────────────────────
    # **Teilmengen** von `wp_strom_kwh`, keine Summanden — nie addieren.
    # `None` heißt „keine Aufteilung erfasst" und ist nicht 0: eine 0 hieße
    # „das Gerät hat nicht geheizt", und das weiß eedc ohne Modus-Signal nicht
    # (ADR-002/P4).
    wp_modus_strom_heizen_kwh: Optional[float] = None
    wp_modus_strom_kuehlen_kwh: Optional[float] = None
    #: N-336 — die dritte ableitbare Betriebsart (Teilmenge, kein Summand).
    wp_modus_strom_warmwasser_kwh: Optional[float] = None
    wp_modus_nicht_aufgeteilt_kwh: Optional[float] = None
    wp_modus_abdeckung_h: Optional[float] = None
    #: **W-17b** — die Grundmenge, auf die sich die Aufteilung bezieht.
    #: Bewusst **nicht** `wp_strom_kwh`: dort steckt auch der Strom von Geraeten
    #: ohne Modus-Signal. Der Balken steht sonst unter einer Kachel mit einer
    #: groesseren Zahl, ohne dass die Differenz irgendwo benannt waere
    #: (dietmar1968, T89667 #210: Balken 30 kWh unter Kachel 284 kWh).
    wp_modus_strom_bezug_kwh: Optional[float] = None
    #: Ist die Heizwärme aus `Strom × JAZ` abgeleitet statt gemessen? Der Client
    #: kennzeichnet sie damit — dieselbe Trennung wie „geschätzt (kWp-Anteil)"
    #: bei der PV-Verteilung.
    wp_waerme_abgeleitet: bool = False
    # WP-Ersparnis vs. fossile Heizung — pro Monat berechnet (Drift-Audit A1).
    # Frontend muss nicht selbst rechnen → Auswertungen→Komponenten + Cockpit nutzen
    # denselben Wert wie Monatsbericht/Übersicht.
    # Lauf 11 (Harte Regel Nr. 2 b): ``None``, wenn im Monat keine aktive Wärmepumpe eine Zeile führt.
    wp_ersparnis_euro: Optional[float] = 0
    emob_km: float
    emob_ladung_kwh: float
    emob_pv_anteil_prozent: Optional[float]
    emob_ladung_pv_kwh: float
    emob_ladung_netz_kwh: float
    emob_ladung_extern_kwh: float
    emob_ladung_extern_euro: float
    emob_v2h_kwh: float
    # Ø Verbrauch (kWh/100 km) zentral via core/berechnungen/emob.py — gemessener
    # verbrauch_kwh hat Vorrang, sonst Ladungs-Näherung. `quelle` ∈ gemessen|ladung|keine
    # für ehrliches UI-Label; Frontend rechnet NICHT mehr selbst (Drift-Schutz).
    emob_verbrauch_kwh: float = 0
    emob_verbrauch_100km: Optional[float] = None
    emob_verbrauch_quelle: str = "keine"
    bkw_erzeugung_kwh: float
    bkw_eigenverbrauch_kwh: float
    bkw_speicher_ladung_kwh: float
    bkw_speicher_entladung_kwh: float
    sonstiges_erzeugung_kwh: float
    sonstiges_verbrauch_kwh: float
    sonderkosten_euro: float
    sonstige_ertraege_euro: float = 0
    sonstige_ausgaben_euro: float = 0
    sonstige_netto_euro: float = 0
    # G19-1: davon Anlage-Ebene (Monatsdaten.sonstige_positionen) — reiner
    # Ausweis für die Zeile „Anlage (Sonstiges)", bereits in sonstige_* enthalten.
    anlage_sonstige_ertraege_euro: float = 0
    anlage_sonstige_ausgaben_euro: float = 0
    netzbezug_kosten_euro: float = 0
    einspeise_erloes_euro: float = 0


class KomponentenZeitreiheResponse(BaseModel):
    """Zeitreihe aller Komponenten für Auswertungen."""
    anlage_id: int
    hat_speicher: bool
    hat_waermepumpe: bool
    hat_emobilitaet: bool
    hat_balkonkraftwerk: bool
    hat_sonstiges: bool
    hat_arbitrage: bool
    hat_v2h: bool
    monatswerte: list[KomponentenMonat]
    anzahl_monate: int
    # Aggregat über alle Monate via Helper (Σverbrauch/Σladung/Σkm) — Bild „Auswertungen
    # → Komponenten" zeigt diesen Wert, statt im Frontend zu summieren+teilen.
    emob_verbrauch_100km_gesamt: Optional[float] = None
    emob_verbrauch_quelle_gesamt: str = "keine"


@router.get("/komponenten-zeitreihe/{anlage_id}", response_model=KomponentenZeitreiheResponse)
async def get_komponenten_zeitreihe(
    anlage_id: int,
    jahr: Optional[int] = Query(None, description="Jahr filtern (None = alle Jahre)"),
    db: AsyncSession = Depends(get_db)
):
    """Zeitreihe aller Komponenten für Auswertungen."""
    # Die Investitionen werden hier NUR noch für die `hat_*`-Blockschalter und
    # den WP-Referenz-Parameter geladen — die Monatswerte kommen aus der Schicht.
    # Issue #123: historische Zeitreihe — kein aktiv-Filter, damit spätere
    # Stilllegungen Vergangenheitsdaten nicht rückwirkend entfernen. Der
    # `aktiv_im_jahr`-Vorfilter entscheidet, ob ein Block überhaupt erscheint
    # (eine erst 2026 angeschaffte Wärmepumpe blendet den WP-Block in 2025 aus);
    # die Monatswerte filtert die Schicht feiner, nämlich je Monat.
    inv_stmt = select(Investition).where(Investition.anlage_id == anlage_id)
    if jahr is not None:
        from backend.utils.investition_filter import aktiv_im_jahr
        inv_stmt = inv_stmt.where(aktiv_im_jahr(jahr))
    inv_result = await db.execute(inv_stmt)
    investitionen = inv_result.scalars().all()
    inv_by_id = {i.id: i for i in investitionen}

    hat_speicher = any(i.typ == "speicher" for i in investitionen)
    hat_waermepumpe = any(i.typ == "waermepumpe" for i in investitionen)
    hat_emobilitaet = any(i.typ in ("e-auto", "wallbox") for i in investitionen)
    hat_balkonkraftwerk = any(i.typ == "balkonkraftwerk" for i in investitionen)
    hat_sonstiges = any(i.typ == "sonstiges" for i in investitionen)

    # KEIN Early-Return — auch nicht bei GAR keiner Investition. Bei reinen
    # PV-/WR-Anlagen liefe sonst die Sonstige-Aggregation nicht (#310), und seit
    # G19-1 existieren Basis-Positionen (Anlage-Ebene) auch komplett ohne
    # Investitionen. `lade_monats_fakten` deckt beides ab.
    #
    # ADR-002/P10: die Monatszeile wird GENAU EINMAL aufbereitet — in
    # `services/monats_fakten/`. Diese Route faltet `InvestitionMonatsdaten`
    # nicht mehr selbst; Zeitfilter (`aktiv` · Anschaffung · Stilllegung),
    # Dienstwagen-Ausschluss, E-Mob-Pool (#262), mengengewichteter Arbitrage-Ø,
    # der getrennt gehaltene BKW-Akku, die typunabhängigen Finanz-Positionen
    # (#310 + G19-1) und der Monatstarif (P8) stecken alle in der Schicht.
    # Der Tarif-Cache wird mitgereicht, damit der Stichtag nur einmal auflöst.
    tarif_cache: dict[date, dict] = {}
    fakten = await lade_monats_fakten(
        db,
        anlage_id,
        von=(jahr, 1) if jahr is not None else None,
        bis=(jahr, 12) if jahr is not None else None,
        tarif_cache=tarif_cache,
    )
    sichtbar = [f for f in fakten if _hat_komponenten_zeile(f)]

    # Flags über ALLE Monate des Zeitraums (nicht je Monat) — dieselbe Aussage
    # wie die frühere Schleifen-Variable, nur aus den Fakten abgeleitet.
    hat_arbitrage = any(f.speicher.netzladung_kwh > 0 for f in sichtbar)
    hat_v2h = any(f.emob.v2h_entladung_kwh > 0 for f in sichtbar)

    monatswerte = []
    # E-Mobilität: Σ über alle Monate für das Komponenten-Aggregat (Ø Verbrauch
    # via Helper über die Summen — nicht das Mittel der Monats-Prozente).
    effizienz_monate = []

    for f in sichtbar:
        jahr, monat = f.jahr, f.monat
        speicher, emob, wp, sonstiges, tarif = (
            f.speicher, f.emob, f.wp, f.sonstiges, f.tarif
        )

        # η über den Layer-SoT (N-252). Hier steht der Wert je EINZELNEM Monat —
        # der Fall, in dem der SoC-Übertrag über die Monatsgrenze am stärksten
        # wirkt und sich gerade nicht ausmittelt. Kein `langes_fenster_quelle`,
        # und ohne ΔSoC-Sensor bleibt ein Quotient über 100 % deshalb ohne Wert.
        _eta = speicher_wirkungsgrad(speicher.ladung_kwh, speicher.entladung_kwh, None)
        speicher_effizienz = _eta.prozent

        # Mengengewichteter Ø Ladepreis (nur Zeilen mit gepflegtem Preis).
        speicher_arbitrage_preis = speicher.netzladung_preis_cent

        # JAZ/COP nur wenn beide Seiten **gemessen** sind — die Sperre (R2)
        # steht seit 2026-08-26 im Layer (`berechnungen.waermepumpe_kennzahl`),
        # nicht mehr an drei Stellen nebeneinander.
        _wp_az = arbeitszahl(
            wp.waerme_kwh, wp.strom_kwh,
            waerme_abgeleitet_kwh=wp.waerme_abgeleitet_kwh,
            # W-14 + E4: Strom in Funktionen ohne bewertete Nutzenergie gehört
            # nicht in den Nenner einer Wärme-Kennzahl — dieselbe Abgrenzung, die
            # Ersparnis und CO₂ seit v4.0.5 ziehen (E-B). Kühlen, Lüften und
            # Entfeuchten stehen dafür in EINER Größe: die Aufzählung an vier
            # Aufrufern war die Bauform, an der W-14 entstanden ist.
            # ⭐ SOLL-§9-E7/Option A: der **Abzug**, nicht die Menge. Bei
            # getrennter Strommessung mit nur abgeleiteter Aufteilung ist er 0
            # — die Verteilung kürzt keinen gemessenen Nenner.
            strom_funktionsfremd_kwh=wp.modus_strom_funktionsfremd_abzug_kwh,
            # R2: alle erkennbaren Lagen über die eine Layer-Stelle. Der
            # Zeitraum-Versatz gehört nicht dazu — der Hub liest EINE Quelle
            # (die Monats-Fakten), die Vier-Quellen-Auflösung gibt es nur in
            # `aktueller_monat`.
            abgrenzung_verletzt=abgrenzungs_grund(
                abgrenzung_stoerung=wp.abgrenzung_stoerung,
                # R2/Bauart (SOLL §5). ⚠ Der Hub braucht sie genauso wie das
                # Cockpit: `lade_monats_fakten` kennt **keinen** Geräte-Filter,
                # `wp` ist also auch hier die anlagenweite Summe. Der Kommentar
                # oben („EINE Quelle") meint die Daten-Herkunft, nicht ein Gerät.
                bauarten_gemischt=wp.bauarten_gemischt,
                geraete_ohne_waerme=wp.waerme_deckt_nicht_alle_geraete,
                # N-441: die Gegenrichtung — Waerme von einem Geraet, Strom von
                # einem anderen. Dieselbe anlagenweite Summe wie oben.
                geraete_verschieden=wp.geraete_verschieden,
            ),
        )
        wp_cop = _wp_az.wert

        # N-878 (E-11b): nur die Ladung mit PV-Wert im Nenner — eine erfasste 0 ist 0 %, «kein Wert» bleibt None.
        emob_pv_anteil = pv_anteil_prozent(emob.ladung_pv_kwh, emob.ladung_mit_pv_wert_kwh)
        # Ø Verbrauch pro Monat via zentralem Helper (gemessen > Ladungs-Näherung).
        # N-557: die Näherung ist Heim + Extern (Vertrag des Helfers); bis
        # 25.09.2026 bekam er hier nur die Heimladung.
        # N-873 (13.12.2026): je Auto, nur Autos mit Basis (`eauto_effizienz_des_fakts`).
        eff_m = eauto_effizienz_des_fakts(emob)
        effizienz_monate.append(eff_m)

        # N-736: Netzkosten und Einspeise-Erlös nur mit erfassten Netzfeldern (`meta.netz_erfasst`), sonst wie ohne Zeile.
        if f.meta.hat_zaehlerzeile and f.meta.netz_erfasst:
            # N-770 E2: die eine Bildungsstelle der Stromrechnung (`monats_fakten.stromrechnung_euro`).
            m_netzbezug_kosten = stromrechnung_euro(
                f.zaehler.netzbezug_kwh,
                tarif.netzbezug_preis_cent,
                tarif.grundpreis_euro_monat,
                # N-770/N-771: der gemessene Netzbezug zum WP-/Wallbox-Tarif zu dessen Preis.
                komponenten_anteile_des_fakts(f),
            )
            # §51 EEG: Einspeisung in Negativpreis-Stunden ist unvergütet.
            # Ohne Tages-Aggregat (neg_preis_kwh=None) greift die alte Berechnung.
            m_erloes_calc = einspeise_erloes_euro(
                einspeisung_kwh=f.zaehler.einspeisung_kwh,
                neg_preis_kwh=f.eeg.neg_preis_kwh,
                verguetung_ct_kwh=tarif.einspeiseverguetung_cent,
            )
            m_einspeise_erloes = m_erloes_calc.erloes_euro
        else:
            m_netzbezug_kosten = 0.0
            m_einspeise_erloes = 0.0

        # WP-Ersparnis pro Monat = Σ der Gerätezeilen (N-605/N-609) — dieselbe Zeile wie im T-Konto von Cockpit →
        # Monat, je Gerät mit SEINEN Parametern. Bis 04.10.2026 ein Aggregat über alle WPs mit dem Parametersatz
        # der ersten aktiven WP (zwei WP: 50 statt 110 €). Ein Standby-Monat (Gerätezeile ohne Ersparnis-Zeile, N-670)
        # trägt 0 wie bisher; seit Lauf 11 (Harte Regel Nr. 2 b) hat ein Monat, in dem keine aktive Wärmepumpe eine
        # Zeile führt, keinen Wert (bis dahin 0).
        m_wp_ersparnis, _ = wp_ersparnis_monat_mit_luecke(f, inv_by_id)

        monatswerte.append(KomponentenMonat(
            jahr=jahr, monat=monat, monat_name=MONATSNAMEN[monat],
            speicher_ladung_kwh=round(speicher.ladung_kwh, 1),
            speicher_entladung_kwh=round(speicher.entladung_kwh, 1),
            # `is not None`: ein η von 0,0 ist eine Messung, keine Leerstelle.
            speicher_effizienz_prozent=round(speicher_effizienz, 1) if speicher_effizienz is not None else None,
            speicher_effizienz_quelle=_eta.quelle,
            speicher_arbitrage_kwh=round(speicher.netzladung_kwh, 1),
            speicher_arbitrage_preis_cent=round(speicher_arbitrage_preis, 2) if speicher_arbitrage_preis else None,
            wp_waerme_kwh=round(wp.waerme_kwh, 1),
            wp_strom_kwh=round(wp.strom_kwh, 1),
            wp_cop=round(wp_cop, 2) if wp_cop else None,
            wp_cop_grund=_wp_az.grund,
            # N-673: ohne Messung der Achse keine Angabe statt 0.
            wp_heizung_kwh=round(wp.heizung_kwh, 1) if wp.heizung_kwh is not None else None,
            wp_warmwasser_kwh=round(wp.warmwasser_kwh, 1) if wp.warmwasser_kwh is not None else None,
            wp_strom_heizen_kwh=round(wp.strom_heizen_kwh, 1),
            wp_strom_warmwasser_kwh=round(wp.strom_warmwasser_kwh, 1),
            wp_modus_strom_heizen_kwh=(
                round(wp.modus_strom_heizen_kwh, 1) if wp.hat_modus_split else None
            ),
            wp_modus_strom_kuehlen_kwh=(
                round(wp.modus_strom_kuehlen_kwh, 1) if wp.hat_modus_split else None
            ),
            wp_modus_strom_warmwasser_kwh=(
                round(wp.modus_strom_warmwasser_kwh, 1) if wp.hat_modus_split else None
            ),
            wp_modus_nicht_aufgeteilt_kwh=(
                round(wp.modus_nicht_aufgeteilt_kwh, 1) if wp.hat_modus_split else None
            ),
            wp_modus_abdeckung_h=(
                round(wp.modus_abdeckung_h, 1) if wp.hat_modus_split else None
            ),
            # W-17b: dieselbe Grundmenge wie in Monat und Tag — der Balken
            # nennt sie in jeder Sicht oder in keiner.
            wp_modus_strom_bezug_kwh=(
                round(wp.modus_strom_bezug_kwh, 1) if wp.hat_modus_split else None
            ),
            wp_waerme_abgeleitet=not wp.jaz_belastbar,
            wp_ersparnis_euro=round(m_wp_ersparnis, 2) if m_wp_ersparnis is not None else None,
            emob_km=round(emob.km, 0),
            emob_ladung_kwh=round(emob.ladung_kwh, 1),
            emob_pv_anteil_prozent=round(emob_pv_anteil, 1) if emob_pv_anteil is not None else None,
            emob_ladung_pv_kwh=round(emob.ladung_pv_kwh, 1),
            emob_ladung_netz_kwh=round(emob.ladung_netz_kwh, 1),
            emob_ladung_extern_kwh=round(emob.extern_kwh, 1),
            emob_ladung_extern_euro=round(emob.extern_euro, 2),
            emob_v2h_kwh=round(emob.v2h_entladung_kwh, 1),
            emob_verbrauch_kwh=round(emob.fahrverbrauch_kwh, 1),
            emob_verbrauch_100km=round(eff_m.wert, 1) if eff_m.wert is not None else None,
            emob_verbrauch_quelle=eff_m.quelle,
            bkw_erzeugung_kwh=round(f.bkw.erzeugung_kwh, 1),
            bkw_eigenverbrauch_kwh=round(f.bkw.eigenverbrauch_gemessen_kwh, 1),
            bkw_speicher_ladung_kwh=round(f.bkw.speicher_ladung_kwh, 1),
            bkw_speicher_entladung_kwh=round(f.bkw.speicher_entladung_kwh, 1),
            sonstiges_erzeugung_kwh=round(sonstiges.erzeugung_kwh, 1),
            sonstiges_verbrauch_kwh=round(sonstiges.verbrauch_kwh, 1),
            sonderkosten_euro=sonstiges.ausgaben_euro,
            sonstige_ertraege_euro=sonstiges.ertraege_euro,
            sonstige_ausgaben_euro=sonstiges.ausgaben_euro,
            sonstige_netto_euro=sonstiges.netto_euro,
            anlage_sonstige_ertraege_euro=sonstiges.anlage_ertraege_euro,
            anlage_sonstige_ausgaben_euro=sonstiges.anlage_ausgaben_euro,
            netzbezug_kosten_euro=round(m_netzbezug_kosten, 2),
            einspeise_erloes_euro=round(m_einspeise_erloes, 2),
        ))

    # N-557 (Konzept Regel 10): Σ Monatswerte ÷ Σ km. Hier stand
    # `eauto_effizienz_100km(Σ Fahrverbrauch, Σ Heim, Σ km)` — sobald ein Monat
    # einen Fahrverbrauch trug, teilte er ihn durch die km ALLER Monate.
    eff_gesamt = eauto_effizienz_zeitraum(effizienz_monate)

    return KomponentenZeitreiheResponse(
        anlage_id=anlage_id,
        hat_speicher=hat_speicher, hat_waermepumpe=hat_waermepumpe,
        hat_emobilitaet=hat_emobilitaet, hat_balkonkraftwerk=hat_balkonkraftwerk,
        hat_sonstiges=hat_sonstiges, hat_arbitrage=hat_arbitrage, hat_v2h=hat_v2h,
        monatswerte=monatswerte, anzahl_monate=len(monatswerte),
        emob_verbrauch_100km_gesamt=round(eff_gesamt.wert, 1) if eff_gesamt.wert is not None else None,
        emob_verbrauch_quelle_gesamt=eff_gesamt.quelle,
    )
