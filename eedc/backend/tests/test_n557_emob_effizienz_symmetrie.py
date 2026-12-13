"""N-557: `core/berechnungen/emob.py::eauto_effizienz_zeitraum` — die Zeitraum-Regel der E-Auto-Effizienz.

Die Regel (Konzept Heimladung/Fahrverbrauch, Regel 10): Σ Monatswerte ÷ Σ km, „gemessen" nur, wenn jeder Monat
mit km gemessen ist.

⚑ **Seit 03.10.2026 nur noch die Backend-Seite.** Bis dahin baute *Cockpit → Jahr* das Jahr im Client aus zwölf
Monatsantworten (`v4/JahrAggregat.tsx`) und brauchte die Regel ein zweites Mal (`lib/emobEffizienz.ts`); diese
Datei hielt die Fixtures beider Seiten wortgleich. Mit dem Paket „Ergebnisgrößen Monat/Jahr in den Layer" faltet die
Jahresroute im Backend (`core/berechnungen/ergebnis.py::falte_zeitraum` ruft `eauto_effizienz_zeitraum` selbst) —
der Client-Spiegel war ohne Laufzeit-Konsumenten und ist entfernt, der Wortgleichheits-Test mit ihm. Die
Jahres-Seite der Regel prüfen jetzt die portierten Proben in `test_ergebnis_jahr_portiert.py`.
"""

from __future__ import annotations

import pytest

from backend.core.berechnungen import (
    EffizienzWert,
    eauto_effizienz_100km,
    eauto_effizienz_monat,
    eauto_effizienz_zeitraum,
)

#: ([[basis_kwh, km, quelle], …], erwartet_wert, erwartete_quelle).
FIXTURES = [
    ([[300.0, 1500.0, "ladung"], [270.0, 1500.0, "gemessen"]], 19.0, "ladung"),
    ([[270.0, 1500.0, "gemessen"], [180.0, 1000.0, "gemessen"]], 18.0, "gemessen"),
    ([[270.0, 1500.0, "gemessen"], [None, 500.0, "keine"]], 18.0, "ladung"),
    ([[270.0, 1500.0, "gemessen"], [None, 0.0, "keine"]], 18.0, "gemessen"),
    ([[None, 0.0, "keine"]], None, "keine"),
    ([], None, "keine"),
]


def _monat(basis, km, quelle) -> EffizienzWert:
    wert = basis / km * 100 if basis is not None and km > 0 else None
    return EffizienzWert(wert, quelle, basis, km)


@pytest.mark.parametrize("monate,wert,quelle", FIXTURES)
def test_backend_haelt_die_fixtures(monate, wert, quelle):
    e = eauto_effizienz_zeitraum(_monat(*m) for m in monate)
    assert e.quelle == quelle
    if wert is None:
        assert e.wert is None
    else:
        assert e.wert == pytest.approx(wert)


def test_die_monatsregel_liefert_die_basis_die_der_zeitraum_summiert():
    """Der Monat trägt seine MENGE mit: gemessen ⇒ Fahrverbrauch, sonst Heim + Extern.

    Ohne `basis_kwh`/`km` am Monatswert könnte der Zeitraum nur Quoten mitteln —
    oder die Ladung neu teilen, genau der Fehler aus N-557.
    """
    gemessen = eauto_effizienz_100km(270.0, 999.0, 1500.0)
    assert (gemessen.basis_kwh, gemessen.km, gemessen.quelle) == (270.0, 1500.0, "gemessen")
    naeherung = eauto_effizienz_100km(0.0, 300.0, 1500.0)
    assert (naeherung.basis_kwh, naeherung.km, naeherung.quelle) == (300.0, 1500.0, "ladung")
    ohne = eauto_effizienz_100km(0.0, 0.0, 500.0)
    assert (ohne.basis_kwh, ohne.km, ohne.quelle) == (None, 500.0, "keine")


# ── N-873 (Issue #453): die Anlage über mehrere Autos — je Auto die Monatsregel, Summe nur über Autos mit Basis ──
# Lage des Melders (Messung 13.12.2026): ID.4 «Heim: gesamt» 120 kWh, 336 km; Gäste-Auto 6 kWh, keine km.

def _anlage(fv=None, heim=None, extern=None, km=None, ohne_auto=0.0):
    return eauto_effizienz_monat(
        fahrverbrauch_je_auto=fv or {}, heimladung_je_auto=heim or {}, extern_je_auto=extern or {},
        km_je_auto=km or {}, extern_ohne_auto_kwh=ohne_auto,
    )


#: (Name, Eingänge, erwartet auf eine Stelle, Quelle, Basis-km) — Varianten der Messung 453 und die Regeln R1/R2.
N873_LAGEN = [
    ("a Gast ohne km", dict(heim={1: 120.0, 2: 6.0}, km={1: 336.0}), 35.7, "ladung", 336.0),
    ("b ID.4 gemessen", dict(fv={1: 100.0}, heim={1: 120.0, 2: 6.0}, km={1: 336.0}), 29.8, "gemessen", 336.0),
    ("h Spiegel", dict(fv={1: 100.0}, heim={1: 120.0, 2: 6.0}, km={1: 336.0, 2: 40.0}), 28.2, "ladung", 376.0),
    ("i Gast Extern", dict(heim={1: 120.0, 2: 6.0}, extern={2: 30.0}, km={1: 336.0}), 35.7, "ladung", 336.0),
    ("R2 Wallbox-Extern", dict(heim={1: 120.0}, km={1: 336.0}, ohne_auto=30.0), 44.6, "ladung", 336.0),
    ("R2 nicht bei gemessen", dict(fv={1: 100.0}, heim={1: 120.0}, km={1: 336.0}, ohne_auto=30.0), 29.8, "gemessen",
     336.0),
    ("zwei Autos mit Extern je Auto", dict(heim={1: 100.0, 2: 50.0}, extern={1: 20.0, 2: 10.0},
                                          km={1: 400.0, 2: 300.0}), 25.7, "ladung", 700.0),
    ("km ohne jede Energie", dict(heim={1: 120.0}, km={1: 336.0, 2: 164.0}), 35.7, "ladung", 336.0),
]


@pytest.mark.parametrize("name,eingaenge,wert,quelle,km", N873_LAGEN, ids=[x[0] for x in N873_LAGEN])
def test_n873_anlage_je_auto(name, eingaenge, wert, quelle, km):
    e = _anlage(**eingaenge)
    assert (round(e.wert, 1), e.quelle, e.km) == (wert, quelle, km)


def test_n873_gegenprobe_und_ein_auto_bitgleich():
    """Gegenprobe: dieselben Eingänge über die Anlagen-Summen (Rechnung bis 13.12.2026) geben die gemeldeten Zahlen
    37,5 (a) und 26,6 «gemessen» (h). Ein einzelnes Auto bleibt bitgleich zur Monatsregel; ohne Basis bleiben die
    km aller Autos stehen (Zeitraum: «gemessen» nur, wenn jeder Monat mit km gemessen ist)."""
    assert round(eauto_effizienz_100km(0.0, 126.0, 336.0).wert, 1) == 37.5
    alt_h = eauto_effizienz_100km(100.0, 126.0, 376.0)
    assert (round(alt_h.wert, 1), alt_h.quelle) == (26.6, "gemessen")
    for fv, ladung, km in ((0.0, 123.45, 678.9), (98.76, 123.45, 678.9), (0.0, 0.0, 500.0), (10.0, 0.0, 0.0)):
        assert _anlage(fv={7: fv}, heim={7: ladung}, km={7: km}) == eauto_effizienz_100km(fv, ladung, km)
    ohne = _anlage(heim={1: 6.0}, km={2: 164.0})
    assert (ohne.wert, ohne.quelle, ohne.basis_kwh, ohne.km) == (None, "keine", None, 164.0)


def test_n873_zeitraum_aus_den_anlagen_monaten():
    """R3, Variante c: Sep Gast mit 40 km (33,5), Okt Gast ohne km (35,7), Jahr Σ Basis ÷ Σ km der Basis = 34,55."""
    sep = _anlage(heim={1: 120.0, 2: 6.0}, km={1: 336.0, 2: 40.0})
    okt = _anlage(heim={1: 120.0, 2: 6.0}, km={1: 336.0})
    assert (round(sep.wert, 1), round(okt.wert, 1)) == (33.5, 35.7)
    assert round(eauto_effizienz_zeitraum([sep, okt]).wert, 2) == 34.55
