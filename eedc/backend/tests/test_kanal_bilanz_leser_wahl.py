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


def test_andauernde_luecke_zeigt_den_teilwert_wie_eine_luecke_mit_rueckkehr():
    """Andauernde Lücke wie HA (docs/HA-PARITAET.md §5, 19.12.2026; bis dahin nahm der Zeitraum den Bestand): ein Zähler,
    dessen Quelle vor dem Ende des abgeschlossenen Zeitraums ihre letzte Zeile führt, zeigt den Teilwert (letzter Stand im
    Zeitraum minus letzter Stand davor) — dasselbe wie ein Tag einer Lücke mit Rückkehr; ein anderer Zähler behält seinen
    Wert; ohne Zeile im Zeitraum kein Wert (HP-1). Der Monat folgt dem Tag; der laufende Zeitraum bleibt beim Bestand."""
    import dataclasses

    endet = _z(E.schluessel, grund=GRUND_ENDET_VOR_BIS, teil=2.0)
    k = waehle_und_komponiere([E, A], {E.schluessel: endet, A.schluessel: _z(A.schluessel, 6.0)}, [], lueckentag=True)
    assert (k.wahl.quelle, k.komposition.komponenten) == (QUELLE_KANAL, {"einspeisung": 2.0, "sonstige_3": 6.0})
    assert k.randluecke_kategorien == frozenset({"einspeisung"})
    # Gegenprobe: dieselben Stände als Lücke mit Rückkehr (Lückentag) — dieselbe Komposition; die Marke «Lücke am Rand»
    # (HP-3, kein Vergleichstag der Prognose) tragen beide Lagen, ein voll gedeckter Zähler nicht (kurze Lücke im Inneren).
    rueckkehr = waehle_und_komponiere([E, A], {E.schluessel: _z(E.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=2.0),
                                               A.schluessel: _z(A.schluessel, 6.0)}, [], lueckentag=True)
    assert rueckkehr.komposition.komponenten == k.komposition.komponenten
    assert rueckkehr.randluecke_kategorien == frozenset({"einspeisung"})
    voll = waehle_und_komponiere([E, A], {E.schluessel: _z(E.schluessel, 2.0), A.schluessel: _z(A.schluessel, 6.0)}, [],
                                 lueckentag=True)
    assert (voll.komposition.komponenten, voll.randluecke_kategorien) == (k.komposition.komponenten, frozenset())
    # Monat: folgt dem Tag (die Lückentag-Regel gilt dort nicht, die andauernde Lücke schon).
    assert waehle_und_komponiere([E], {E.schluessel: endet}, [], lueckentag=False).komposition.komponenten == {
        "einspeisung": 2.0}
    # Ohne Zeile im Zeitraum: kanal, ohne Wert (nichts füllt); der Zähler der Gruppe mit Zeile behält seinen Wert.
    ohne = dataclasses.replace(_z(E.schluessel, grund=GRUND_ENDET_VOR_BIS, teil=0.0), traegt_zeile=False)
    k0 = waehle_und_komponiere([E, A], {E.schluessel: ohne, A.schluessel: _z(A.schluessel, 6.0)}, [], lueckentag=True)
    assert (k0.wahl.quelle, k0.komposition.komponenten, k0.komposition.bilanz.einspeisung_erfasst) == (
        QUELLE_KANAL, {"sonstige_3": 6.0}, False)
    # Laufender Zeitraum: unverändert der Bestand.
    lauf = _z(E.schluessel, grund=GRUND_ENDET_VOR_BIS, teil=2.0, laufend=True)
    k1 = waehle_und_komponiere([E, A], {E.schluessel: lauf, A.schluessel: _z(A.schluessel, 6.0)}, [], lueckentag=True)
    assert (k1.wahl.quelle, k1.wahl.gruende, k1.komposition) == (QUELLE_BESTAND, {E.schluessel: GRUND_ENDET_VOR_BIS}, None)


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


def test_lauf2_zeile_mit_null_ist_null_am_speicher_pv_und_bkw_ohne_zeile_kein_wert():
    """Etappe 1 «HA-Parität», Lauf 2 (Harte Regel Nr. 2 c): führt der Speicher-Zähler einer Richtung am Tag eine Zeile mit
    Änderung 0, trägt die Bilanz die Marke ``speicher_*_erfasst`` (``tage-werte`` zeigt 0 statt «—»), der Monat aus solchen
    Tagen ebenso (``falte_monat``); ohne Zeile keine Marke (HP-1). PV-Modul und Balkonkraftwerk: Schlüssel mit 0 ⇒ 0, ohne
    Schlüssel kein Wert; je Erzeuger bleibt die 0 (der Rückfall auf die Leistung greift dann nicht). Gegenprobe im selben
    Test: Richtung ohne Zeile, Tag ohne Schlüssel, negativer Verbraucher-Schlüssel."""
    import dataclasses
    from datetime import date

    from backend.core.berechnungen.energie import (
        bkw_gemessen_summe_kwh,
        erzeuger_kwh_je_investition,
        pv_anlage_gemessen_kwh,
        pv_erzeugung_ohne_sonstige_kwh,
    )
    from backend.services.energie_profil.monats_aus_tagen import falte_monat
    from backend.services.energie_profil.tage_werte import _mit_marke

    lad = TabellenEintrag("inv:5:ladung_kwh", "ladung_batterie", None, "inv:5:ladung_kwh", "batterie_5_ladung", -1)
    ent = TabellenEintrag("inv:5:entladung_kwh", "entladung_batterie", None, "inv:5:entladung_kwh", "batterie_5_entladung", 1)
    null = _z(lad.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=0.0)
    ohne = dataclasses.replace(_z(ent.schluessel, grund=GRUND_FEINER_ALS_SPANNE, teil=0.0), traegt_zeile=False)
    b = waehle_und_komponiere([E, lad, ent], {E.schluessel: _z(E.schluessel, 4.0), lad.schluessel: null,
                                              ent.schluessel: dataclasses.replace(null, key=ent.schluessel)}, [],
                              lueckentag=True).komposition.bilanz
    assert (b.speicher_ladung_erfasst, b.speicher_entladung_erfasst, b.speicher_ladung_kwh) == (True, True, 0.0)
    assert (_mit_marke(b.speicher_ladung_kwh, True), _mit_marke(0.0, False)) == (0.0, None)
    g = waehle_und_komponiere([E, lad, ent], {E.schluessel: _z(E.schluessel, 4.0), lad.schluessel: null,
                                              ent.schluessel: ohne}, [], lueckentag=True).komposition.bilanz
    assert (g.speicher_ladung_erfasst, g.speicher_entladung_erfasst) == (True, False)
    # Lauf 3 (Folge-Leser): die Vollzyklen des Tages rechnen mit derselben Entladung — Zeile mit 0 ⇒ 0 Vollzyklen,
    # Richtung ohne Zeile ⇒ kein Wert (vorher «—» auch bei der Zeile mit 0).
    from types import SimpleNamespace as _NS

    from backend.models.investition import Investition as _Inv
    from backend.services.energie_profil.tage_werte import _energie_spalten

    _akku = _Inv(id=5, anlage_id=1, typ="speicher", bezeichnung="Akku", anschaffungsdatum=date(2024, 1, 1), aktiv=True,
                 parameter={"kapazitaet_kwh": 10.0})

    def _spalten(bilanz):
        return _energie_spalten(bilanz=bilanz, komp_tag={}, ev_tag=None, autarkie_tag=None, evq_tag=None, kwp_tag=0,
                                v2h_tag=None, eta=_NS(prozent=None, quelle=None), speicher_invs=[_akku],
                                tag=date(2026, 11, 1), sonstiges=_NS(erzeugung_kwh=None, verbrauch_kwh=None,
                                                                     abgabe_kwh=None))
    assert (_spalten(b)["speicher_entladung"], _spalten(b)["speicher_vollzyklen"]) == (0.0, 0.0)
    assert (_spalten(g)["speicher_entladung"], _spalten(g)["speicher_vollzyklen"]) == (None, None)
    s = falte_monat(stunden_tage=[(date(2026, 11, 1), b, 0), (date(2026, 11, 2), g, 0)], tageszeilen=[])
    assert (s.speicher_ladung_erfasst, s.speicher_entladung_erfasst, s.speicher_entladung_kwh) == (True, True, 0.0)
    assert falte_monat(stunden_tage=[(date(2026, 11, 2), g, 0)], tageszeilen=[]).speicher_entladung_erfasst is False
    # PV und Balkonkraftwerk am Tag
    tag = {"pv_1": 0.0, "bkw_7": 0.0, "einspeisung": 4.0, "sonstige_3": -2.0}
    assert (pv_anlage_gemessen_kwh(tag), bkw_gemessen_summe_kwh(tag)) == (0.0, 0.0)
    assert (pv_anlage_gemessen_kwh({"einspeisung": 4.0}), bkw_gemessen_summe_kwh({"einspeisung": 4.0})) == (None, None)
    assert erzeuger_kwh_je_investition(tag) == {"1": 0.0, "7": 0.0}
    assert erzeuger_kwh_je_investition({"pv_1": -1.0}) == {}
    assert (pv_erzeugung_ohne_sonstige_kwh(5.0, None, None, 2.0), pv_erzeugung_ohne_sonstige_kwh(5.0, 3.0, None, 2.0)) \
        == (None, 3.0)
    # Monat aus Tagen: ein Tag mit PV-Modul- bzw. BKW-Schlüssel 0 setzt die Marke, ein Tag ohne Schlüssel nicht; die Marken
    # der Monats-Fakten folgen den Gruppen, die der Monat aus den Tagen nimmt (Nr. 7: ein Abschluss nimmt keine Gruppe).
    from types import SimpleNamespace

    from backend.services.energie_profil.monats_aus_tagen import TagesZeile
    from backend.services.monats_fakten.bau import _marken_aus_tagen
    from backend.services.monats_fakten.fakten import TAGESWERT_BKW, TAGESWERT_PV, TAGESWERT_SPEICHER

    m = falte_monat(stunden_tage=[(date(2026, 11, 1), b, 0)], tageszeilen=[
        TagesZeile(date(2026, 11, 1), {"pv_1": 0.0, "bkw_7": 0.0}), TagesZeile(date(2026, 11, 2), {"einspeisung": 4.0})])
    assert (m.pv_erfasst, m.bkw_erfasst_ids, m.pv_erzeugung_erfasst, m.pv_kwh) == (True, frozenset({"7"}), True, 0.0)
    leer = falte_monat(stunden_tage=[], tageszeilen=[TagesZeile(date(2026, 11, 2), {"einspeisung": 4.0})])
    assert (leer.pv_erfasst, leer.bkw_erfasst) == (False, False)
    # Lesestelle Cockpit → Monat (Tagesebene, `_collect_tagesebene_data`): Balkonkraftwerk mit Zeile und Σ 0 ⇒ 0, ebenso
    # PV und Speicher-Ladung; Gegenproben im selben Test: Balkonkraftwerk ohne Zeile ⇒ kein Wert, abgetretenes
    # Balkonkraftwerk mit Marke ⇒ keine eigene Zeile (N-627), Netzbezug ohne Zeile ⇒ kein Wert.
    import asyncio

    from backend.api.routes.aktueller_monat import _collect_tagesebene_data

    def _felder(summe, abgetreten=frozenset()):
        return asyncio.run(_collect_tagesebene_data(None, 1, 2026, 11, abgetretene_bkw=abgetreten,
                                                    summen={(2026, 11): summe}))
    ohne_bkw = falte_monat(stunden_tage=[(date(2026, 11, 1), b, 0)], tageszeilen=[
        TagesZeile(date(2026, 11, 1), {"pv_1": 0.0})])
    r, r_ohne, r_ab = _felder(m), _felder(ohne_bkw), _felder(m, frozenset({7}))
    assert {f: r[f][0] for f in ("bkw_erzeugung_kwh", "pv_erzeugung_kwh", "speicher_ladung_kwh")} == {
        "bkw_erzeugung_kwh": 0.0, "pv_erzeugung_kwh": 0.0, "speicher_ladung_kwh": 0.0}
    assert ("netzbezug_kwh" in r, "bkw_erzeugung_kwh" in r_ohne, r_ohne["pv_erzeugung_kwh"][0]) == (False, False, 0.0)
    assert ("bkw_erzeugung_kwh" in r_ab, r_ab["pv_erzeugung_kwh"][0]) == (False, 0.0)
    alle = {TAGESWERT_PV, TAGESWERT_BKW, TAGESWERT_SPEICHER}
    assert _marken_aus_tagen(SimpleNamespace(tages_summe=m, tageswert_gruppen=alle)) == {
        "pv", "bkw_erzeugung", "speicher_ladung", "speicher_entladung"}
    assert _marken_aus_tagen(SimpleNamespace(tages_summe=m, tageswert_gruppen=set())) == set()
    # Nr. 7 (Monatsabschluss geht vor): trägt ein Modul einen gespeicherten Monatswert (Teilsumme), ersetzt die 0 der Tage
    # ihn nicht — gemessen im Golden Master «investitionen» an einer Lab-Kopie (761,48 kWh ⇒ 0 vor der Korrektur dieses
    # Laufs). Ohne gespeicherten Wert gilt die 0 der Tage (Gegenprobe im selben Test).
    from backend.models.investition import Investition
    from backend.services.monats_fakten.bau import _FaktKontext, _pv_aus_tagen

    modul = Investition(id=2, anlage_id=1, typ="pv-module", bezeichnung="M", anschaffungsdatum=date(2024, 1, 1),
                        aktiv=True)

    def _ctx(teilsumme):
        return _FaktKontext(jahr=2026, monat=11, roh=None, monatsdaten=None, investitionen=[modul], pv_modul_summe=None,
                            pv_modul_teilsumme=teilsumme, pv_je_modul={}, bkw_aus_anlagenwert=None, tages_summe=m,
                            netzladung_tage=None, heimlade_quellen=frozenset(), bloecke=None, verluste_summe=None,
                            emob_kanal=None, tageswert_gruppen=set())
    mit, ohne_abschluss = _ctx(761.48), _ctx(None)
    _pv_aus_tagen(mit)
    _pv_aus_tagen(ohne_abschluss)
    assert (mit.pv_modul_summe, mit.pv_aus_tagen, TAGESWERT_PV in mit.tageswert_gruppen) == (761.48, False, False)
    assert (ohne_abschluss.pv_modul_summe, ohne_abschluss.pv_aus_tagen) == (0.0, True)
