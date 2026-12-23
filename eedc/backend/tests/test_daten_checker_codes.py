"""Wächter W-1 und W-3 (Etappe E2 «Daten-Checker: ein Handgriff je Befund», Bauplan §4).

W-1: jeder `CheckErgebnis(`-Aufruf unter `services/daten_checker/` trägt `code=` als Literal; jeder Code steht im Katalog
`handgriffe.py`, der Katalog hat keine Waisen. W-3: die Altfelder `link`/`action_*` sind seit E5 entfernt — kein Erzeuger
setzt sie, `CheckErgebnis` kennt sie nicht mehr (der Handgriff steht in `ziel`/`action`, der Knopf-Text in `knopf`).

Schwesterdateien: test_daten_checker_ziele.py (W-2/W-6), test_daten_checker_texte_fixtures.py (W-8),
test_daten_checker_schema_durchreichung.py (Antwort-Schema).
"""

from __future__ import annotations

import ast
from collections import Counter

from backend.services.daten_checker.handgriffe import HANDGRIFFE, KLASSEN
from backend.tests.werkzeug_daten_checker_stellen import erzeuger_dateien, stellen

#: Erzeuger-Stellen seit E5: 194 (Erhebung Teil A/B) − 6 Restzeilen (V2, entfallen) − 6 Partner-Erzeuger der
#: Zusammenlegungen (V3: Nr 116, 93, 94, 133, 34, 123 gehen in die Zeile ihres Ziel-Codes auf). Ein neuer Erzeuger ⇒
#: Zahl anheben UND Katalog-Zeile. 16.11.2026: + `zaehler_versatz` (Verdacht N-803) ⇒ 183; + `erfassung_stillstand` (N-799 S3) ⇒ 184;
#: + `zuordnung_grund_fehlt` (Sensorwechsel S4) ⇒ 185; + `ha_zaehlerstand_springt` (Sensorwechsel U2 Lauf c) ⇒ 186;
#: + `zaehler_zeit_verworfen`, `monatswert_ueberholt` (Sensorwechsel U3 a) ⇒ 188; + `mqtt_zaehlerstand_springt` (U3 b) ⇒ 189;
#: + `daten_vor_aenderung_geloescht` (Sensorwechsel Weg B) ⇒ 190; − `zuordnung_grund_fehlt` (Weg B, Sitzung B2) ⇒ 189;
#: − `zaehler_versatz`, − `zaehler_zeit_verworfen` (Weg B, Sitzung B3a) ⇒ 187;
#: + `feld_keine_mit_werten` (Ein Sensor je Feld, K1 «Keine», Abschnitt 2j) ⇒ 188;
#: + `speicher_netzladung_ohne_zaehler` (Teil 2u «Netzstrom über den Speicher», Regel 3) ⇒ 189;
#: + `quelle_gewechselt`, `quelle_gewechselt_doppelt`, `tage_mit_behaltenen_werten`, `feld_wartet_auf_statistik` (Ein Sensor je Feld,
#: L6, Abschnitt 4a) ⇒ 193; + `keine_geraet_zaehlt_weiter` (H33) ⇒ 194.
STELLEN = 214  # Päckchen N-888 (23.12.2026): + roi_nicht_bewertet (Gernots Wort 23.12.2026); Päckchen 4.4.4 (23.12.2026): + tarifwechsel_im_monat (N-887, #455; Gernots Wort 23.12.2026); Wallbox-Monat (20.12.2026): + emob_wallbox_ladung_ungleich_pv_netz (Gernots Wort 20.12.2026); Etappe 1 Lauf 7 (HP-1): + zaehler_ohne_monatswert (Gernots Wort 19.12.2026); Etappe 1 Lauf 4 (Harte Regel «Zähler und HA-Parität» Nr. 6): + zaehler_ohne_tageswerte (Gernots Wort 18.12.2026); N-881 Teil 2 und 3: + md_anlagenwert_ueber_geraeten, md_weicht_von_ha_ab (Gernots Wort 18.12.2026); Stufe 2b: + eauto_hybrid_km_bestaetigen, eauto_ladung_bei_anderem_auto, eauto_gast_ohne_zahl, eauto_gast_mit_kosten (E-15, E-19; Gernots Wort 16.12.2026); 15.12.2026 (Stufe 2a): − phev_anteil_unbestimmt (E-16); 15.12.2026: + eauto_heim_pv_netz_zuordnung (E-14, «E-Mobilität abschließen» Stufe 1; Gernots Wort 15.12.2026); 13.12.2026: + eauto_km_oder_ladung_fehlt (N-873 R5; Gernots Wort 13.12.2026); 12.12.2026: + horizontprofil_alte_datei (N-872; Gernots Wort 12.12.2026); «App: Prognose-Seiten» C4: + pv_zaehler_ohne_stundenwerte; C3: + prognosequelle_liefert_nicht; 8.12.2026: + klima_modus_ohne_leistung (N-846, E7; Gernots Wort 8.12.2026); 4.12.2026: + mqtt_export_reste (Sensoren gelöschter Anlagen); Abschnitt 4b (C1): + stundenwerte_weichen_von_ha_ab, stundenwerte_ha_fuehrt_teil_nicht, tageswert_ohne_betrieb
#: Distinkte Codes seit E5 (Konzept §3.1 R1): 194 − 6 Zusammenlegungen − 6 Restzeilen = 182; jeder Code an genau einer Stelle.
#: 16.11.2026: + `zaehler_versatz` ⇒ 183; + `erfassung_stillstand` (N-799 S3) ⇒ 184; + `zuordnung_grund_fehlt` ⇒ 185;
#: + `ha_zaehlerstand_springt` ⇒ 186; + `zaehler_zeit_verworfen`, `monatswert_ueberholt` (U3 a) ⇒ 188;
#: + `mqtt_zaehlerstand_springt` (U3 b) ⇒ 189; + `daten_vor_aenderung_geloescht` (Weg B) ⇒ 190;
#: − `zuordnung_grund_fehlt` (Weg B, Sitzung B2) ⇒ 189; − `zaehler_versatz`, − `zaehler_zeit_verworfen` (Weg B, Sitzung B3a) ⇒ 187;
#: + `feld_keine_mit_werten` (Ein Sensor je Feld, 2j) ⇒ 188; + `speicher_netzladung_ohne_zaehler` (Teil 2u) ⇒ 189;
#: + vier Codes «behaltene Werte» (Ein Sensor je Feld, L6, Abschnitt 4a) ⇒ 193; + `keine_geraet_zaehlt_weiter` (H33) ⇒ 194.
CODES = 214  # Päckchen N-888 (23.12.2026): + roi_nicht_bewertet (Gernots Wort 23.12.2026); Päckchen 4.4.4 (23.12.2026): + tarifwechsel_im_monat (N-887, #455; Gernots Wort 23.12.2026); Wallbox-Monat (20.12.2026): + emob_wallbox_ladung_ungleich_pv_netz (Gernots Wort 20.12.2026); Etappe 1 Lauf 7 (HP-1): + zaehler_ohne_monatswert (Gernots Wort 19.12.2026); Etappe 1 Lauf 4 (Harte Regel «Zähler und HA-Parität» Nr. 6): + zaehler_ohne_tageswerte (Gernots Wort 18.12.2026); N-881 Teil 2 und 3: + md_anlagenwert_ueber_geraeten, md_weicht_von_ha_ab (Gernots Wort 18.12.2026); Stufe 2b: + eauto_hybrid_km_bestaetigen, eauto_ladung_bei_anderem_auto, eauto_gast_ohne_zahl, eauto_gast_mit_kosten (E-15, E-19; Gernots Wort 16.12.2026); 15.12.2026 (Stufe 2a): − phev_anteil_unbestimmt (E-16); 15.12.2026: + eauto_heim_pv_netz_zuordnung (E-14, «E-Mobilität abschließen» Stufe 1; Gernots Wort 15.12.2026); 13.12.2026: + eauto_km_oder_ladung_fehlt (N-873 R5; Gernots Wort 13.12.2026); 12.12.2026: + horizontprofil_alte_datei (N-872; Gernots Wort 12.12.2026); «App: Prognose-Seiten» C4: + pv_zaehler_ohne_stundenwerte; C3: + prognosequelle_liefert_nicht; 8.12.2026: + klima_modus_ohne_leistung (N-846, E7; Gernots Wort 8.12.2026); 4.12.2026: + mqtt_export_reste (Sensoren gelöschter Anlagen); Abschnitt 4b (C1): + stundenwerte_weichen_von_ha_ab, stundenwerte_ha_fuehrt_teil_nicht, tageswert_ohne_betrieb
ALTFELDER = ("link", "action_kind", "action_params", "action_label")


def test_jede_stelle_traegt_code_als_literal():
    alle = stellen()
    ohne = [f"{s.datei}:{s.zeile}" for s in alle if not isinstance(s.code, str)]
    assert not ohne, f"CheckErgebnis ohne `code=`-Literal: {ohne}"
    assert len(alle) == STELLEN


def test_jeder_code_im_katalog_und_katalog_ohne_waisen():
    benutzt = {s.code for s in stellen()}
    assert benutzt - set(HANDGRIFFE) == set(), f"Code ohne Katalog-Zeile: {sorted(benutzt - set(HANDGRIFFE))}"
    assert set(HANDGRIFFE) - benutzt == set(), f"Katalog-Waise: {sorted(set(HANDGRIFFE) - benutzt)}"
    assert len(benutzt) == CODES


def test_zusammenlegungen_sind_vollzogen():
    """E5 V3: die sechs Partner-Erzeuger sind in der Zeile ihres Ziel-Codes aufgegangen — jeder Code an genau einer Stelle,
    die V2-Restzeilen gibt es nicht mehr."""
    mehrfach = {c: n for c, n in Counter(s.code for s in stellen()).items() if n > 1}
    assert mehrfach == {}
    restzeilen = {"drift_weitere_tage", "batterie_vorzeichen_weitere", "tageswerte_fehlen_weitere", "emob_weitere_monate",
                  "monate_fehlen_weitere", "wp_arbeitszahl_weitere"}
    assert restzeilen.isdisjoint({s.code for s in stellen()}) and restzeilen.isdisjoint(HANDGRIFFE)


def test_katalog_klassen_sind_bekannt():
    assert {h.klasse for h in HANDGRIFFE.values()} <= set(KLASSEN)
    assert Counter(h.klasse for h in HANDGRIFFE.values()) == {"sprung": 140, "aktion": 22, "auskunft": 22, "ok": 30}  # Päckchen N-888 (23.12.2026): + 1 Sprung (roi_nicht_bewertet) (Gernots Wort 23.12.2026); Päckchen 4.4.4 (23.12.2026): + 1 Sprung (tarifwechsel_im_monat, N-887; Gernots Wort 23.12.2026); Wallbox-Monat (20.12.2026): + 1 Sprung (emob_wallbox_ladung_ungleich_pv_netz; Gernots Wort 20.12.2026); Etappe 1 Lauf 7 (HP-1): + 1 Sprung (zaehler_ohne_monatswert; Gernots Wort 19.12.2026); Etappe 1 Lauf 4 (Harte Regel «Zähler und HA-Parität» Nr. 6): + 1 Sprung (zaehler_ohne_tageswerte; Gernots Wort 18.12.2026); N-881 Teil 2 und 3: + 2 Sprung (md_anlagenwert_ueber_geraeten, md_weicht_von_ha_ab; Gernots Wort 18.12.2026); Stufe 2b: + 4 Sprung (eauto_hybrid_km_bestaetigen, eauto_ladung_bei_anderem_auto, eauto_gast_ohne_zahl, eauto_gast_mit_kosten; Gernots Wort 16.12.2026); 15.12.2026 (Stufe 2a): − 1 Sprung (phev_anteil_unbestimmt, E-16); 15.12.2026: + 1 Sprung (eauto_heim_pv_netz_zuordnung, E-14); 13.12.2026: + 1 Sprung (eauto_km_oder_ladung_fehlt (N-873 R5; Gernots Wort 13.12.2026)); 12.12.2026: + 1 Sprung (horizontprofil_alte_datei, N-872; Gernots Wort 12.12.2026); «App: Prognose-Seiten» C4: + 1 Sprung (pv_zaehler_ohne_stundenwerte); C3: + 1 Sprung (prognosequelle_liefert_nicht); 8.12.2026: + 1 Sprung (klima_modus_ohne_leistung, N-846 E7); 4.12.2026: + 1 Aktion (mqtt_export_reste); Abschnitt 4b (C1): + 2 Aktion, + 1 Auskunft; Abschnitt 4a (L6, H33): + 3 Sprung, + 2 Auskunft; Teil 2u: + 1 Sprung (speicher_netzladung_ohne_zaehler); 2j: + 1 Sprung (feld_keine_mit_werten); B3a: − 1 Sprung (zaehler_versatz), − 1 Auskunft (zaehler_zeit_verworfen); Weg B: + 1 Auskunft; B2: − 1 Sprung (zuordnung_grund_fehlt)


def test_w3_kein_erzeuger_setzt_altfelder():
    verstoss = [f"{s.datei}:{s.zeile} {f}" for s in stellen() for f in ALTFELDER if f in s.kw]
    verstoss += [f"{s.datei}:{s.zeile} **" for s in stellen() if s.sterne]
    assert not verstoss, f"Altfelder sind entfallen (W-3): {verstoss}"


def test_w3_kein_erzeuger_schreibt_altfelder_nachtraeglich():
    verstoss = []
    for pfad in erzeuger_dateien():
        for n in ast.walk(ast.parse(pfad.read_text(encoding="utf-8"))):
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                ziele = n.targets if isinstance(n, ast.Assign) else [n.target]
                verstoss += [f"{pfad.name}:{n.lineno}" for z in ziele
                             if isinstance(z, ast.Attribute) and z.attr in ALTFELDER]
    assert not verstoss


def test_altfelder_entfernt_knopf_je_klasse():
    """W-3 nach E5 und E5.7 L1: kein Altfeld mehr; `knopf` nennt den Knopf aller drei Klassen (Aktion aus der Operation,
    Sprung aus dem Katalog, Auskunft «Was gilt», OK ohne Knopf)."""
    from backend.services.daten_checker.kategorien import Aktion, CheckErgebnis
    from backend.services.daten_checker.ziele import ziel_datenquelle, ziel_komponente

    e = CheckErgebnis(kategorie="x", schwere="info", meldung="m")
    assert all(not hasattr(e, f) for f in ALTFELDER)
    assert (e.klasse, e.knopf) == ("auskunft", "Was gilt")
    e = CheckErgebnis(kategorie="x", schwere="warning", meldung="m", code="anschaffungsdatum_fehlt",
                      ziel=ziel_komponente(7, feld="anschaffungsdatum"))
    assert (e.klasse, e.knopf) == ("sprung", "Gerät bearbeiten")
    e = CheckErgebnis(kategorie="x", schwere="info", meldung="m", action=Aktion("reaggregate_day", {"datum": "d"}))
    assert (e.klasse, e.knopf) == ("aktion", "Tag neu aufbauen")
    e = CheckErgebnis(kategorie="x", schwere="ok", meldung="m", code="drift_ok")
    assert e.knopf is None
    # E4 ⚑1: ein Aktion-Code im Zweig ohne Reparaturweg springt auf das fehlende Feld — Knopf «Sensor zuordnen».
    e = CheckErgebnis(kategorie="x", schwere="warning", meldung="m", code="tageswerte_fehlen_tage",
                      ziel=ziel_datenquelle(feld="netzbezug_w"))
    assert (e.klasse, e.knopf) == ("sprung", "Sensor zuordnen")


def test_jeder_sprung_code_hat_einen_knopf():
    """E5.7 L1: ein Katalog-Eintrag der Klasse Sprung ohne `knopf` ist rot — sonst stünde ein leerer Knopf an der Zeile."""
    from backend.services.daten_checker.handgriffe import SPRUNG

    ohne = [c for c, h in HANDGRIFFE.items() if h.klasse == SPRUNG and not h.knopf]
    assert not ohne, f"Sprung-Code ohne Knopf-Text: {ohne}"
    ohne_alternative = [c for c, h in HANDGRIFFE.items() if h.knopf_sprung is not None and h.klasse == SPRUNG]
    assert not ohne_alternative, "knopf_sprung nur an Aktion-Codes (Zweig ohne Reparaturweg)"
