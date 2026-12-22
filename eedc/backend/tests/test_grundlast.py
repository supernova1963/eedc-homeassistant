"""Tests für `core/berechnungen/grundlast.py` (R12-1, Nacht-Sockel) — die FORMEL.

Hier steht ausschließlich der Layer: Median, Hochrechnung, Anteil, die beiden
Nicht-Fälle. Wer die Größe **einsammelt**, wird woanders geprüft.

Schwesterdatei: `test_grundlast_spalte_je_nacht.py` — dort das Sourcing des
Tages-Pfads (Nachtstunden-Filter, Spalte der Tagestabelle). Die Trennung ist
Absicht: dieselbe Formel bedient inzwischen vier Zeiträume (Live, Tag, Monat,
Jahr), und ein Fehler sitzt praktisch immer im Filter, nicht im Median.
"""

from __future__ import annotations

from datetime import datetime

from backend.core.berechnungen import berechne_grundlast, monatsfenster, tage_bis_volle_stunde


def test_median_ungerade():
    # Median von [0.3, 0.4, 0.5] = 0.4
    k = berechne_grundlast(
        nacht_verbrauch_kw=[0.5, 0.3, 0.4], gesamtverbrauch_kwh=None, tage=30,
    )
    assert k.grundlast_kw == 0.4
    # 0.4 kW × 24 h × 30 Tage = 288 kWh
    assert k.grundlast_kwh == 288.0
    assert k.grundlast_anteil_prozent is None  # ohne Gesamtverbrauch kein Anteil


def test_median_gerade_und_anteil():
    # Median von [0.2, 0.4] = 0.3 → 0.3 × 24 × 10 = 72 kWh
    k = berechne_grundlast(
        nacht_verbrauch_kw=[0.4, 0.2], gesamtverbrauch_kwh=360.0, tage=10,
    )
    assert k.grundlast_kw == 0.3
    assert k.grundlast_kwh == 72.0
    assert k.grundlast_anteil_prozent == 20.0  # 72 / 360 × 100


def test_median_robust_gegen_ausreisser():
    # Eine Ausreißer-Nacht (5.0) verschiebt den Median NICHT (≠ Mittelwert).
    k = berechne_grundlast(
        nacht_verbrauch_kw=[0.3, 0.3, 0.3, 5.0], gesamtverbrauch_kwh=None, tage=1,
    )
    assert k.grundlast_kw == 0.3


def test_leere_liste_keine_grundlast():
    # Keine Stundendaten → alles None (Aufrufer fällt auf PVGIS zurück).
    k = berechne_grundlast(nacht_verbrauch_kw=[], gesamtverbrauch_kwh=400.0, tage=30)
    assert k.grundlast_kw is None
    assert k.grundlast_kwh is None
    assert k.grundlast_anteil_prozent is None


def test_tage_null_keine_grundlast():
    k = berechne_grundlast(nacht_verbrauch_kw=[0.4], gesamtverbrauch_kwh=100.0, tage=0)
    assert k.grundlast_kw is None


def test_laufender_monat_zaehlt_bis_zur_vollen_stunde():
    """N-886: im laufenden Monat reicht der Gesamtverbrauch bis zur letzten vollen Stunde — die Grundlast-Energie
    zählt dieselbe Zeit, nicht den vollen laufenden Tag. Gegenprobe im selben Test: der volle Tag (`monatsfenster`,
    bleibt dem SOLL) stellte am 1. um 12 Uhr die Grundlast von 24 Stunden gegen den Verbrauch von 12 Stunden."""
    assert tage_bis_volle_stunde(2026, 12, datetime(2026, 12, 1, 12, 5)) == 0.5
    assert tage_bis_volle_stunde(2026, 12, datetime(2026, 12, 2, 12, 0)) == 1.5
    assert tage_bis_volle_stunde(2026, 12, datetime(2026, 12, 6, 4, 16)) == 5 + 4 / 24
    assert tage_bis_volle_stunde(2026, 12, datetime(2026, 12, 1, 0, 30)) == 0.0   # noch keine volle Stunde
    assert tage_bis_volle_stunde(2026, 11, datetime(2026, 12, 1, 12, 0)) == 30.0  # vergangener Monat: alle Tage
    assert tage_bis_volle_stunde(2025, 2, datetime(2026, 12, 1, 12, 0)) == 28.0
    assert tage_bis_volle_stunde(2027, 1, datetime(2026, 12, 31, 23, 0)) == 0.0   # künftiger Monat
    assert tage_bis_volle_stunde(2026, 12, datetime(2026, 12, 31, 23, 59)) == 30 + 23 / 24

    # 1. um 12 Uhr, 0,5 kW Sockel, 12 kWh Verbrauch in 12 Stunden: 6 kWh Sockel, die Hälfte.
    jetzt = datetime(2026, 12, 1, 12, 5)
    k = berechne_grundlast(nacht_verbrauch_kw=[0.5], gesamtverbrauch_kwh=12.0,
                           tage=tage_bis_volle_stunde(2026, 12, jetzt))
    assert (k.grundlast_kw, k.grundlast_kwh, k.grundlast_anteil_prozent) == (0.5, 6.0, 50.0)
    # Gegenprobe: mit dem vollen laufenden Tag doppelt so hoch.
    voll = berechne_grundlast(nacht_verbrauch_kw=[0.5], gesamtverbrauch_kwh=12.0,
                              tage=monatsfenster(2026, 12, heute=jetzt.date()).tage)
    assert (voll.grundlast_kwh, voll.grundlast_anteil_prozent) == (12.0, 100.0)
    # Ein vergangener Monat bleibt beim vollen Kalender.
    nov = berechne_grundlast(nacht_verbrauch_kw=[0.5], gesamtverbrauch_kwh=720.0,
                             tage=tage_bis_volle_stunde(2026, 11, jetzt))
    assert (nov.grundlast_kwh, nov.grundlast_anteil_prozent) == (360.0, 50.0)
