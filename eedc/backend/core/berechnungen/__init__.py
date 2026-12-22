"""Berechnungs-Layer — Single Source of Truth für alle Aggregat-Berechnungen.

Dieser Layer bündelt Berechnungs-Funktionen, die historisch über die
Codebase verteilt waren (Drift-Quelle, siehe BKW-Doppelzählung 2026-05-19,
Rainer-PN). Jede Whitelist, jeder Σ-Helper, jede Invariante für die zentralen
Aggregat-Tabellen (TagesEnergieProfil, TagesZusammenfassung, InvestitionMonatsdaten)
gehört hierher — NICHT in Domain-Module wie daten_checker.py, prognosen.py
oder Routes.

Regel (siehe `docs/ADR-001-BERECHNUNGS-LAYER.md`):
- Jede neue Aggregat-Berechnung MUSS in `core/berechnungen/` definiert werden.
- Jeder bestehende Code, der eine Aggregat-Berechnung dupliziert und aus
  anderem Grund angefasst wird, MUSS bei der Gelegenheit auf den Layer migrieren.
- Der Pytest-Konformitäts-Test `test_berechnungs_layer_konformitaet.py` blockiert
  PRs, die Whitelist-/Prefix-Definitionen außerhalb dieses Layers neu einführen.

Submodule:
- `energie` — kWh-Aggregate aus komponenten_kwh, TagesEnergieProfil
- `einspeise_erloes` — §51-bereinigte Einspeise-Erlös-Berechnung
- `dienstliche_ladekosten` — Euro-Bewertung der Dienstwagen-Ladung (Gegenposten
  zur AG-Erstattung); PV-Anteil zum Netzbezugspreis, Netzanteil zum Wallbox-Preis
- `pv_anteil_ladung` — abgeleiteter PV-Anteil einer Heimladung aus den eigenen
  Stundengrößen, wo keine Wallbox ihn misst (N-141 (c); Ergebnis ist eine
  Schätzung und muss gekennzeichnet werden)
- `counter` — Counter-Aggregate (WP-Starts/Betriebsstunden): Pflicht-Invariante Stunden-Σ ↔ Menge im
  Fenster der Stunden (seit F6 keine Reskalierung mehr)
- `invarianten` — Konsistenz-Asserts (Σ Hourly == Daily, Σ pv == komponenten_pv etc.)
- `co2_aequivalente` — CO₂-Menge in Bäumen, Auto-km, Kurzstreckenflügen, Flug-km
  (Faktoren mit Herkunft; Route `/cockpit/nachhaltigkeit` je Monat und gesamt, Päckchen Y)
- `speicher` — Speicher-Effizienz (gleitend, carry-over-immun)
- `spez_ertrag` — spezifischer Ertrag annualisiert (saisonal gewichtet,
  per-Monat-aktives kWp) — Cockpit-Kachel == HA-Export-Sensor
- `prognose_korrektur` — Kaskaden-Faktoren auf Prognose-Stundenprofil,
  Tageswert = Σ Export-Slots (Invariante HA-Export #150 / Prognosen-Vergleich)
- `fenster` — der EINE Fenster-Rechner (Kostenprofil je Slot, bestes
  n-Stunden-Fenster, Überschuss-Blöcke, Verschiebung auf die günstigsten
  Stunden, Arbitrage-Vorschlag) hinter P4/P5/P7/P8/P9 des HA-Exports
- `prognose_genauigkeit` — relativer Tagesfehler + MAE/MBE (Genauigkeits-Tracking
  und die Schwelle der Abweichungs-Ampel im HA-Export)
- `heizgradtage` — Heizgrenze + Heizgradtage je Tag/Monat und die Normierung
  „Menge je Kd" (die EINE Definition für Verbrauchsprognose und
  wetternormierten Vergleich)
- `ergebnis` — die Ergebnis-Leiter (Netto-Ertrag → vor Betriebskosten →
  Monats-/Jahresergebnis, mit Herleitung), USt je kWh Eigenverbrauch, SOLL-Erfüllung
  und die Zeitraum-Faltung von Monatsantworten (Quoten paarweise, N-584) —
  Paket „Ergebnisgrößen Monat/Jahr in den Layer" (03.10.2026); Wächter
  `test_ergebnis_leiter_nur_im_layer.py`

Geplant (step-by-step, wenn Konsumenten angefasst werden):
- `peaks` — Peak-Werte (peak_pv/bezug/einspeisung)
- `kennzahlen` — Eigenverbrauch, Autarkie, spez. Tagesertrag (Migration aus calculations.py)
"""

from backend.core.berechnungen.alternativkosten import (
    berechne_wp_alternativkosten_ersparnis,
    alter_wirkungsgrad,
    ersetzt_keine_heizung,
    ERSETZT_NICHTS,
    gas_kosten_altanlage,
)
from backend.core.berechnungen.co2_aequivalente import (
    CO2_FAKTOREN,
    Co2Aequivalente,
    Co2Faktoren,
    co2_aequivalente,
)
from backend.core.berechnungen.co2_amortisation import (
    QUELLE_DEFAULT,
    QUELLE_FEHLT,
    QUELLE_KEIN_DEFAULT,
    QUELLE_OVERRIDE,
    GraueLastBericht,
    GraueLastPosten,
    graue_last_einzeln,
    summe_graue_last,
)
from backend.core.berechnungen.counter import (
    CounterKonsistenzBericht,
    assert_counter_konsistent,
    pruefe_counter_konsistent,
)
from backend.core.berechnungen.datenquellen import (
    connector_deckt_monatsanfang,
    gewinner_je_feld,
    merge_datenquellen,
    mqtt_teilzeitraum_felder,
    teilzeitraum_felder,
)
from backend.core.berechnungen.bkw_finanz import (
    BKW_EIGENVERBRAUCH_ANTEIL_SCHAETZUNG,
    BKW_EINSPEISE_ANTEIL_SCHAETZUNG,
    BKW_UNVERGUETET_ANNAHME_CENT,
    BkwEigenverbrauchsAnteil,
    BkwFinanzBeitrag,
    bkw_eigenverbrauch_anteil,
    bkw_finanz_beitrag,
)
from backend.core.berechnungen.dienstliche_ladekosten import (
    DienstlicheLadekosten,
    DienstlicheLadungZeile,
    berechne_dienstliche_ladekosten,
)
from backend.core.berechnungen.einspeise_erloes import (
    EinspeiseErloes,
    einspeise_erloes_euro,
)
from backend.core.berechnungen.ergebnis import (
    ErgebnisEingang,
    ErgebnisLeiter,
    SollErfuellung,
    berechne_ergebnis,
    falte_zeitraum,
    quote_paarweise,
    soll_erfuellung,
    ust_anteil_euro,
    ust_satz_euro_je_kwh,
)
from backend.core.berechnungen.finanz_aggregat import (
    FinanzAggregat,
    FinanzMonatsZeile,
    berechne_finanz_aggregat,
    bewerte_eigenverbrauch,
)
from backend.core.berechnungen.amortisation import (
    AmortisationsFortschritt,
    berechne_amortisations_fortschritt,
)
from backend.core.berechnungen.investitionskosten import (
    relevante_kosten_aus_investitionen,
)
from backend.core.berechnungen.betriebskosten import (
    betriebskosten_im_zeitraum,
    betriebskosten_je_investition,
    betriebskosten_monatsanteil,
)
from backend.core.berechnungen.kapitalrechnung import (
    ErsparnisPosten,
    annahme_dauer_text,
    erklaerung_jahres_ersparnis,
    jahres_ersparnis_euro,
    kapitaleinsatz_euro,
)
from backend.core.berechnungen.ertrag_zerlegung import (
    ErtragsZerlegung,
    anteil_je_zeile,
    verteile_nach_gewichten,
    zerlege_kumulierten_ertrag,
)
from backend.core.berechnungen.ust_eigenverbrauch import (
    AFA_JAHRE,
    UstJahresanteil,
    bemessungsgrundlage_aus_investitionen,
    berechne_ust_eigenverbrauch,
    ust_eigenverbrauch_fuer_anlage,
)
from backend.core.berechnungen.emob import (
    QUELLE_GEMESSEN,
    QUELLE_KEINE,
    QUELLE_LADUNG,
    EffizienzWert,
    eauto_effizienz_100km,
    eauto_effizienz_anlage,
    eauto_effizienz_monat,
    eauto_effizienz_zeitraum,
)
from backend.core.berechnungen.imd_monatsaggregat import (
    ImdTypBeitrag,
    imd_typ_beitrag,
)
from backend.core.berechnungen.betriebsart_gemessen import (
    ModusStromZeile,
    betriebsart_nutzenergie_kwh,
    betriebsart_strom_kwh,
    funktionsfremd_abzug_kwh,
    hat_gemessene_betriebsart,
    modus_strom_zeile,
)
from backend.core.berechnungen.modus_split import (
    ModusSplit,
    ModusStunde,
    REGEL_JAZ_MODUS_SPLIT,
    abdeckung_ueber_geraete,
    abgeleitete_heizwaerme_kwh,
    heiz_effizienz_gepflegt,
    heizwaerme_ist_abgeleitet,
    falte_modus_split_tag,
    leistung_traegt_stunde,
    summiere_modus_split,
    teilmengen_passen,
    unbekannte_modi,
)
from backend.core.berechnungen.netzbezug_kosten import berechne_netzbezug_kosten, klemme_netzanteil
from backend.core.berechnungen.kennzahlen import (
    autarkie_prozent,
    eigenverbrauchsquote_prozent,
    spezifischer_ertrag_kwh_kwp,
)
from backend.core.berechnungen.energie import (
    BATTERIE_KOMPONENTEN_PREFIXE,
    PV_KOMPONENTEN_PREFIXE,
    SONSTIGES_KOMPONENTEN_PREFIX,
    V2H_KOMPONENTEN_PREFIX,
    VERBRAUCHER_BETRAG_PREFIXE,
    WAERMEPUMPE_KOMPONENTEN_PREFIXE,
    WALLBOX_KOMPONENTEN_PREFIXE,
    SonstigesTagesSummen,
    batterie_kw_spalte,
    bkw_gemessen_kwh_je_investition,
    erzeuger_kwh_je_investition,
    erzeugung_hinter_zaehler_kwh,
    pv_erzeugung_ohne_sonstige_kwh,
    sonstiges_kwh_je_richtung,
    sonstiges_richtung,
    summe_batterie_netto_kwh,
    summe_v2h_kwh,
    summe_bkw_kwh,
    summe_pv_anlage_kwh,
    summe_pv_bkw_kwh,
    geraete_spalte_kw,
    summe_waermepumpe_kwh,
    waermepumpe_kwh_je_investition,
    summe_wallbox_eauto_kwh,
    verbraucher_als_betrag,
    wert_basis_kwh,
)
from backend.core.berechnungen.fenster import (
    Arbitrage,
    Fenster,
    UeberschussBlock,
    Verteilung,
    arbitrage_vorschlag,
    bestes_fenster,
    kosten_profil,
    ueberschuss_bloecke,
    verteile_auf_guenstigste,
)
from backend.core.berechnungen.heizgradtage import (
    GRUND_KEINE_TEMPERATURREIHE,
    HEIZGRENZE_C,
    HeizgradtageMonat,
    heizgradtage_grund,
    heizgradtage_je_monat,
    heizgradtage_tag,
    normiert,
    referenz_heizgradtage,
    wp_tagesfaktor,
)
from backend.core.berechnungen.invarianten import (
    aggregiere_tep_komponenten,
    assert_speicher_durchsatz_konsistent,
    assert_speicher_ladung_konsistent,
    assert_speicher_netzladung_kumulativ,
    assert_tep_komponenten_intern_konsistent,
    assert_tep_tz_komponenten_konsistent,
    assert_tep_tz_konsistent,
    pruefe_speicher_durchsatz_konsistenz,
    pruefe_speicher_ladung_konsistenz,
    pruefe_speicher_netzladung_kumulativ,
    pruefe_tep_komponenten_intern_konsistenz,
    pruefe_tep_tz_komponenten_konsistenz,
    pruefe_tep_tz_konsistenz,
)
from backend.core.berechnungen.pv_anteil_ladung import (
    REGEL_EINSPEISE_DECKUNG,
    AbgeleiteterLadeAnteil,
    leite_pv_anteil_ab,
    pv_anteil_prozent,
)
from backend.core.berechnungen.pv_verteilung import (
    QUELLE_FEHLT as PV_QUELLE_FEHLT,
    QUELLE_GEMESSEN as PV_QUELLE_GEMESSEN,
    QUELLE_VERTEILT as PV_QUELLE_VERTEILT,
    STATUS_FEHLT as PV_STATUS_FEHLT,
    STATUS_OK as PV_STATUS_OK,
    STATUS_TEIL_LUECKE as PV_STATUS_TEIL_LUECKE,
    STATUS_VERTEILT as PV_STATUS_VERTEILT,
    PvModul,
    PvModulWert,
    bewertbare_wandlungsverluste_kwh,
    eigenverbrauch_ohne_verluste_kwh,
    gesamt_pv_kwh,
    ist_vollstaendig,
    klassifiziere_pv_monat,
    resolve_pv_je_modul,
    verteile_basis_kwh_nach_kwp,
)
from backend.core.berechnungen.prognose_genauigkeit import (
    IST_MINDESTMENGE_KWH,
    mae_prozent,
    mbe_prozent,
    relativer_tagesfehler_prozent,
)
from backend.core.berechnungen.preis_rang import (
    GUENSTIG_SCHWELLE_FAKTOR,
    GUENSTIG_TOP_N,
    PEAK_AUSSCHLUSS_N,
    RANG_TEUER,
    PreisRangErgebnis,
    berechne_preis_rang,
    guenstig_schwelle,
)
from backend.core.berechnungen.prognose_korrektur import (
    KorrigiertesTagesprofil,
    korrigiere_tagesprofil,
)
from backend.core.berechnungen.prognose_final import (
    soll_final_einfrieren,
)
from backend.core.berechnungen.erzeuger_traeger import (
    abgetretene_bkw_ids,
    bkw_kinder_decken_vollstaendig,
    bkw_kwp_aus_kindern,
    bkw_restwerte,
    ergaenze_kinder_deckung,
    kuerze_bkw_in_werte_map,
    erzeuger_traeger,
    modul_kinder,
    selbst_tragende_bkw_ids,
    traeger_im_monat,
    traeger_zeilen,
    traegt_erzeugungsgroessen_selbst,
    verteilungsnenner_kwp,
    soll_nenner_kwp,
)
from backend.core.berechnungen.spez_ertrag import (
    MONATSGEWICHTE_52N,
    PV_ERZEUGER_TYPEN,
    berechne_spez_ertrag_annualisiert,
    kwp_aktiv_im_monat,
    monatsgewichte_aus_pvgis,
)
from backend.core.berechnungen.speicher import (
    EFFIZIENZ_FENSTER_MONATE,
    MonatsEffizienz,
    SocSpanne,
    auslastung_prozent,
    auslastungs_basis_kwh,
    gleitende_effizienz,
    netz_ladung_stunde_kwh,
    soc_spanne,
    speicher_effizienz_prozent,
    vollzyklen,
)
from backend.core.berechnungen.speicher_simulation import (
    SpeicherSimErgebnis,
    StundenBilanz,
    simuliere_speicher_tag,
)
from backend.core.berechnungen.speicher_wirkungsgrad import (
    MINDEST_LADUNG_KWH,
    SpeicherWirkungsgrad,
    delta_soc_kwh,
    speicher_wirkungsgrad,
)
from backend.core.berechnungen.speicher_wirtschaftlichkeit import (
    ETA_DEGRADATION_SCHWELLE_PROZENTPUNKTE,
    SOC_DRIFT_SCHWELLE_PROZENTPUNKTE,
    SPEICHER_IST_MIN_MONATE,
    NetzladungKosten,
    SpeicherErsparnisErgebnis,
    SpeicherIstAggregat,
    aggregiere_speicher_ist,
    speicher_ist_mit_grund,
    berechne_netzladung_kosten,
    berechne_speicher_ersparnis,
    berechne_v2h_ersparnis,
    ist_eta_degradation_alarm,
    ist_soc_drift_signifikant,
)
from backend.core.berechnungen.tagesbilanz import (
    MonatsBilanz,
    TagesBilanz,
    bilanz_aus_stundenrows,
    gesamtverbrauch_ha_formel_kwh,
    mit_v2h_entladung,
    monatsbilanz_aus_tagen,
)
from backend.core.berechnungen.verbrauch import (
    VerbrauchsKennzahlen,
    berechne_verbrauchs_kennzahlen,
)
from backend.core.berechnungen.grundlast import (
    GrundlastKennzahlen,
    berechne_grundlast,
)
from backend.core.berechnungen.stundenbilanz import (
    berechne_batterie_netto_kwh,
    stunden_verbrauch_kwh,
)
from backend.core.berechnungen.monatsfenster import (
    Monatsfenster,
    anteilig,
    monatsfenster,
    monatsfenster_investition,
    soll_im_laufmonat,
    soll_ist_monat,
    tage_bis_volle_stunde,
)

__all__ = [
    "GrundlastKennzahlen",
    "berechne_grundlast",
    "berechne_batterie_netto_kwh",
    "stunden_verbrauch_kwh",
    "Monatsfenster",
    "anteilig",
    "monatsfenster",
    "monatsfenster_investition",
    "soll_im_laufmonat",
    "soll_ist_monat",
    "tage_bis_volle_stunde",
    "MonatsBilanz",
    "TagesBilanz",
    "bilanz_aus_stundenrows",
    "gesamtverbrauch_ha_formel_kwh",
    "mit_v2h_entladung",
    "monatsbilanz_aus_tagen",
    "berechne_wp_alternativkosten_ersparnis",
    "alter_wirkungsgrad",
    "ersetzt_keine_heizung",
    "ERSETZT_NICHTS",
    "gas_kosten_altanlage",
    "QUELLE_OVERRIDE",
    "CO2_FAKTOREN",
    "Co2Aequivalente",
    "Co2Faktoren",
    "co2_aequivalente",
    "QUELLE_DEFAULT",
    "QUELLE_FEHLT",
    "QUELLE_KEIN_DEFAULT",
    "GraueLastBericht",
    "GraueLastPosten",
    "graue_last_einzeln",
    "summe_graue_last",
    "CounterKonsistenzBericht",
    "assert_counter_konsistent",
    "pruefe_counter_konsistent",
    "connector_deckt_monatsanfang",
    "gewinner_je_feld",
    "merge_datenquellen",
    "mqtt_teilzeitraum_felder",
    "teilzeitraum_felder",
    "BkwFinanzBeitrag",
    "bkw_finanz_beitrag",
    "BkwEigenverbrauchsAnteil",
    "bkw_eigenverbrauch_anteil",
    "BKW_EIGENVERBRAUCH_ANTEIL_SCHAETZUNG",
    "BKW_EINSPEISE_ANTEIL_SCHAETZUNG",
    "BKW_UNVERGUETET_ANNAHME_CENT",
    "DienstlicheLadekosten",
    "DienstlicheLadungZeile",
    "berechne_dienstliche_ladekosten",
    "EinspeiseErloes",
    "einspeise_erloes_euro",
    "AbgeleiteterLadeAnteil",
    "leite_pv_anteil_ab",
    "pv_anteil_prozent",
    "REGEL_EINSPEISE_DECKUNG",
    "FinanzAggregat",
    "FinanzMonatsZeile",
    "bewerte_eigenverbrauch",
    "berechne_finanz_aggregat",
    "ErgebnisEingang",
    "ErgebnisLeiter",
    "SollErfuellung",
    "berechne_ergebnis",
    "falte_zeitraum",
    "quote_paarweise",
    "soll_erfuellung",
    "ust_anteil_euro",
    "ust_satz_euro_je_kwh",
    "AFA_JAHRE",
    "UstJahresanteil",
    "AmortisationsFortschritt",
    "berechne_amortisations_fortschritt",
    "relevante_kosten_aus_investitionen",
    "betriebskosten_im_zeitraum",
    "betriebskosten_je_investition",
    "betriebskosten_monatsanteil",
    "ErsparnisPosten",
    "annahme_dauer_text",
    "erklaerung_jahres_ersparnis",
    "jahres_ersparnis_euro",
    "kapitaleinsatz_euro",
    "ErtragsZerlegung",
    "anteil_je_zeile",
    "verteile_nach_gewichten",
    "zerlege_kumulierten_ertrag",
    "bemessungsgrundlage_aus_investitionen",
    "berechne_ust_eigenverbrauch",
    "ust_eigenverbrauch_fuer_anlage",
    "ImdTypBeitrag",
    "ModusSplit",
    "betriebsart_nutzenergie_kwh",
    "betriebsart_strom_kwh",
    "funktionsfremd_abzug_kwh",
    "hat_gemessene_betriebsart",
    "ModusStromZeile",
    "modus_strom_zeile",
    "REGEL_JAZ_MODUS_SPLIT",
    "abgeleitete_heizwaerme_kwh",
    "heizwaerme_ist_abgeleitet",
    "heiz_effizienz_gepflegt",
    "ModusStunde",
    "abdeckung_ueber_geraete",
    "falte_modus_split_tag",
    "leistung_traegt_stunde",
    "summiere_modus_split",
    "teilmengen_passen",
    "unbekannte_modi",
    "imd_typ_beitrag",
    "berechne_netzbezug_kosten",
    "klemme_netzanteil",
    "autarkie_prozent",
    "eigenverbrauchsquote_prozent",
    "spezifischer_ertrag_kwh_kwp",
    "QUELLE_GEMESSEN",
    "QUELLE_LADUNG",
    "QUELLE_KEINE",
    "EffizienzWert",
    "eauto_effizienz_100km",
    "eauto_effizienz_anlage",
    "eauto_effizienz_monat",
    "eauto_effizienz_zeitraum",
    "PV_KOMPONENTEN_PREFIXE",
    "WAERMEPUMPE_KOMPONENTEN_PREFIXE",
    "WALLBOX_KOMPONENTEN_PREFIXE",
    "BATTERIE_KOMPONENTEN_PREFIXE",
    "summe_pv_bkw_kwh",
    "summe_pv_anlage_kwh",
    "summe_bkw_kwh",
    "pv_erzeugung_ohne_sonstige_kwh",
    "bkw_gemessen_kwh_je_investition",
    "erzeuger_kwh_je_investition",
    "erzeugung_hinter_zaehler_kwh",
    "SONSTIGES_KOMPONENTEN_PREFIX",
    "V2H_KOMPONENTEN_PREFIX",
    "SonstigesTagesSummen",
    "sonstiges_kwh_je_richtung",
    "sonstiges_richtung",
    "geraete_spalte_kw",
    "summe_waermepumpe_kwh",
    "waermepumpe_kwh_je_investition",
    "summe_wallbox_eauto_kwh",
    "batterie_kw_spalte",
    "summe_batterie_netto_kwh",
    "summe_v2h_kwh",
    "VERBRAUCHER_BETRAG_PREFIXE",
    "verbraucher_als_betrag",
    "wert_basis_kwh",
    "assert_tep_tz_konsistent",
    "pruefe_tep_tz_konsistenz",
    "assert_tep_tz_komponenten_konsistent",
    "pruefe_tep_tz_komponenten_konsistenz",
    "aggregiere_tep_komponenten",
    "assert_tep_komponenten_intern_konsistent",
    "pruefe_tep_komponenten_intern_konsistenz",
    "assert_speicher_ladung_konsistent",
    "pruefe_speicher_ladung_konsistenz",
    "assert_speicher_netzladung_kumulativ",
    "pruefe_speicher_netzladung_kumulativ",
    "assert_speicher_durchsatz_konsistent",
    "pruefe_speicher_durchsatz_konsistenz",
    "GUENSTIG_SCHWELLE_FAKTOR",
    "GUENSTIG_TOP_N",
    "PEAK_AUSSCHLUSS_N",
    "RANG_TEUER",
    "PreisRangErgebnis",
    "berechne_preis_rang",
    "IST_MINDESTMENGE_KWH",
    "mae_prozent",
    "mbe_prozent",
    "relativer_tagesfehler_prozent",
    "guenstig_schwelle",
    "KorrigiertesTagesprofil",
    "korrigiere_tagesprofil",
    "GRUND_KEINE_TEMPERATURREIHE",
    "HEIZGRENZE_C",
    "HeizgradtageMonat",
    "heizgradtage_grund",
    "heizgradtage_je_monat",
    "Arbitrage",
    "Fenster",
    "UeberschussBlock",
    "Verteilung",
    "arbitrage_vorschlag",
    "bestes_fenster",
    "kosten_profil",
    "ueberschuss_bloecke",
    "verteile_auf_guenstigste",
    "heizgradtage_tag",
    "referenz_heizgradtage",
    "wp_tagesfaktor",
    "normiert",
    "soll_final_einfrieren",
    "abgetretene_bkw_ids",
    "bkw_kinder_decken_vollstaendig",
    "bkw_kwp_aus_kindern",
    "bkw_restwerte",
    "ergaenze_kinder_deckung",
    "kuerze_bkw_in_werte_map",
    "erzeuger_traeger",
    "modul_kinder",
    "selbst_tragende_bkw_ids",
    "traeger_im_monat",
    "traeger_zeilen",
    "traegt_erzeugungsgroessen_selbst",
    "verteilungsnenner_kwp",
    "soll_nenner_kwp",
    "MONATSGEWICHTE_52N",
    "PV_ERZEUGER_TYPEN",
    "berechne_spez_ertrag_annualisiert",
    "kwp_aktiv_im_monat",
    "monatsgewichte_aus_pvgis",
    "SpeicherSimErgebnis",
    "StundenBilanz",
    "simuliere_speicher_tag",
    "EFFIZIENZ_FENSTER_MONATE",
    "MonatsEffizienz",
    "SocSpanne",
    "auslastung_prozent",
    "auslastungs_basis_kwh",
    "gleitende_effizienz",
    "netz_ladung_stunde_kwh",
    "soc_spanne",
    "speicher_effizienz_prozent",
    "vollzyklen",
    "MINDEST_LADUNG_KWH",
    "SpeicherWirkungsgrad",
    "delta_soc_kwh",
    "speicher_wirkungsgrad",
    "SPEICHER_IST_MIN_MONATE",
    "SOC_DRIFT_SCHWELLE_PROZENTPUNKTE",
    "ETA_DEGRADATION_SCHWELLE_PROZENTPUNKTE",
    "SpeicherIstAggregat",
    "SpeicherErsparnisErgebnis",
    "NetzladungKosten",
    "aggregiere_speicher_ist",
    "speicher_ist_mit_grund",
    "berechne_netzladung_kosten",
    "berechne_speicher_ersparnis",
    "berechne_v2h_ersparnis",
    "ist_soc_drift_signifikant",
    "ist_eta_degradation_alarm",
    "VerbrauchsKennzahlen",
    "berechne_verbrauchs_kennzahlen",
    "PV_QUELLE_GEMESSEN",
    "PV_QUELLE_VERTEILT",
    "PV_QUELLE_FEHLT",
    "PV_STATUS_OK",
    "PV_STATUS_VERTEILT",
    "PV_STATUS_TEIL_LUECKE",
    "PV_STATUS_FEHLT",
    "PvModul",
    "PvModulWert",
    "verteile_basis_kwh_nach_kwp",
    "resolve_pv_je_modul",
    "bewertbare_wandlungsverluste_kwh",
    "eigenverbrauch_ohne_verluste_kwh",
    "gesamt_pv_kwh",
    "ist_vollstaendig",
    "klassifiziere_pv_monat",
]
