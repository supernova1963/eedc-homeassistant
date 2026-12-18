"""Quellenwahl und Lückentag der Kanal-Leser (HA-Bauform E4a-2, Bestätigung B-4, Auftrag Punkt 4) — reine Funktion
``bilanz_leser.waehle_und_komponiere`` mit gebauten Lese-Ergebnissen (``lesen.Zeitraum``).

Schwesterdateien: test_kanal_bilanz_gleichheit.py (dieselben Leser an den Matrix-Datenständen), test_bilanz_zeitraum.py
(die Komposition im Layer), test_kanal_quellenwahl.py."""

from __future__ import annotations

from backend.services.kanal.bilanz_leser import waehle_und_komponiere
from backend.services.kanal.lesen import GRUND_ENDET_VOR_BIS, GRUND_FEINER_ALS_SPANNE, Zeitraum
from backend.services.kanal.quellenwahl import QUELLE_BESTAND, QUELLE_KANAL
from backend.services.snapshot.tages_tabelle import TabellenEintrag


def _z(key, delta=None, *, grund=None, teil=None, laufend=False):
    voll = grund is None
    return Zeitraum(key=key, art="sum", einheit="kWh", von=0, bis=86400, delta=delta if voll else None,
                    teil_delta=None if voll else teil, gedeckt_von=0, gedeckt_bis=86400, rand_spanne=3600,
                    voll=voll, grund=grund, laufend=laufend)


A = TabellenEintrag("inv:3:erzeugung_kwh", "erzeugung_sonstiges", "g3", "inv:3:erzeugung_kwh", "sonstige_3", 1)
B = TabellenEintrag("inv:3:verbrauch_sonstig_kwh", "erzeugung_sonstiges", "g3", "inv:3:verbrauch_sonstig_kwh",
                    "sonstige_3", 1)
E = TabellenEintrag("basis:einspeisung", "einspeisung", None, "basis:einspeisung", "einspeisung", 1)


def test_r4_die_gruppe_ist_gedeckt_wenn_ein_kanal_deckt_und_nimmt_den_ersten_mit_deckung():
    k = waehle_und_komponiere([E, A, B], {E.schluessel: _z(E.schluessel, 5.0),
                                         A.schluessel: _z(A.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=1.0,
                                                          laufend=True),
                                         B.schluessel: _z(B.schluessel, 6.24)}, [], lueckentag=False)
    assert k.wahl.quelle == QUELLE_KANAL
    assert k.komposition.komponenten == {"einspeisung": 5.0, "sonstige_3": 6.24}


def test_ohne_deckung_eines_zaehlers_ausserhalb_einer_gruppe_nimmt_der_zeitraum_den_bestand():
    k = waehle_und_komponiere([E, A], {E.schluessel: _z(E.schluessel, grund=GRUND_ENDET_VOR_BIS, teil=2.0),
                                       A.schluessel: _z(A.schluessel, 6.0)}, [], lueckentag=True)
    assert (k.wahl.quelle, k.wahl.gruende, k.komposition) == (QUELLE_BESTAND, {E.schluessel: GRUND_ENDET_VOR_BIS}, None)


def test_lueckentag_nur_am_beendeten_tag_und_nur_bei_der_spanne():
    erg = {E.schluessel: _z(E.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=12.0)}
    assert waehle_und_komponiere([E], erg, [], lueckentag=True).komposition.komponenten == {"einspeisung": 12.0}
    assert waehle_und_komponiere([E], erg, [], lueckentag=False).wahl.quelle == QUELLE_BESTAND   # Monat
    laufend = {E.schluessel: _z(E.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=12.0, laufend=True)}
    assert waehle_und_komponiere([E], laufend, [], lueckentag=True).wahl.quelle == QUELLE_BESTAND


def test_hp1_gedeckt_ohne_zeile_ist_kanal_ohne_wert_und_der_monat_bleibt_ohne_wert():
    """HP-1 (docs/HA-PARITAET.md): ein Tag ganz in der Lücke (``traegt_zeile=False``, ``teil_delta`` 0) bleibt ``kanal`` —
    die Komposition ist leer, jede Achse der Bilanz ohne Wert (bis 18.12.2026: Einspeisung 0 kWh, erfasst). Ein Monat aus
    solchen Tagen hat keinen Wert (R5, dieselbe Faltung ``falte_monat``); kommt ein Tag mit Zeile dazu, trägt der Monat
    genau dessen Menge (Ausfall und Rückkehr, Regel Nr. 3). Gerätegruppe: das Feld fehlt, der Kanal steht in ``ohne_wert``."""
    import dataclasses
    from datetime import date

    from backend.services.energie_profil.monats_aus_tagen import falte_monat
    from backend.services.kanal.geraete_leser import _Bedarf, waehle_gruppe

    leer = dataclasses.replace(_z(E.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=0.0), traegt_zeile=False)
    k = waehle_und_komponiere([E], {E.schluessel: leer}, [], lueckentag=True)
    assert (k.wahl.quelle, k.komposition.komponenten, k.komposition.bilanz.einspeisung_erfasst) == (QUELLE_KANAL, {}, False)
    mit = waehle_und_komponiere([E], {E.schluessel: _z(E.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=12.0)}, [],
                                lueckentag=True).komposition
    tage = [(date(2026, 11, d), k.komposition.bilanz, 0) for d in (1, 2)]
    assert falte_monat(stunden_tage=tage, tageszeilen=[]).einspeisung_erfasst is False
    s = falte_monat(stunden_tage=[*tage, (date(2026, 11, 3), mit.bilanz, 0)], tageszeilen=[])
    assert (s.einspeisung_erfasst, s.einspeisung_kwh) == (True, 12.0)
    g = waehle_gruppe(_Bedarf(direkt={2: ["ladung_kwh"]}), {"inv:2:ladung_kwh": dataclasses.replace(leer, key="inv:2:ladung_kwh")},
                      lueckentag=True)
    assert (g.kanal, g.zeilen, g.ohne_wert) == (True, {}, frozenset({"inv:2:ladung_kwh"}))


def test_hp1_h1_pv_geraet_mit_zaehler_ohne_zeile_ist_kein_traeger():
    """H-1: ein PV-Modul mit eigenem Zähler ohne Zeile bekommt keinen kWp-Anteil am Rest des Anlagenzählers (Regel Nr. 4) —
    der Rest geht an das Modul ohne Zähler. Gegenprobe: mit Zeile ist das Modul gemessen (0 bleibt 0)."""
    import dataclasses

    from backend.core.berechnungen.pv_verteilung import PvTraeger

    az = TabellenEintrag("basis:pv_gesamt", "pv", "az", "basis:pv_gesamt", "pv_gesamt", 1)
    m1 = TabellenEintrag("inv:1:pv_erzeugung_kwh", "pv", None, "inv:1:pv_erzeugung_kwh", "pv_1", 1)
    traeger = [PvTraeger(1, "pv-module", 5.0, None), PvTraeger(2, "pv-module", 5.0, None)]
    ohne = dataclasses.replace(_z(m1.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=0.0), traegt_zeile=False)
    k = waehle_und_komponiere([az, m1], {az.schluessel: _z(az.schluessel, 30.0), m1.schluessel: ohne}, traeger,
                              lueckentag=True).komposition
    assert ("pv_1" in k.komponenten, k.komponenten.get("pv_2")) == (False, 30.0)
    gemessen = _z(m1.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=0.0)
    k = waehle_und_komponiere([az, m1], {az.schluessel: _z(az.schluessel, 30.0), m1.schluessel: gemessen}, traeger,
                              lueckentag=True).komposition
    assert (k.komponenten.get("pv_1"), k.komponenten.get("pv_2")) == (0.0, 30.0)
