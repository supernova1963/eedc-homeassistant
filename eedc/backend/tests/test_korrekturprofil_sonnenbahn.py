"""Sonnenbahn und Korrekturprofil (C5, Konzept ``plans/konzept-sonnenbahn-2026-12-12.md``) — die reine Rechnung der Route
``GET /api/korrekturprofil/{anlage_id}/sonnenbahn`` ohne Datenbank (< 1 s).

Was ein Anwender sähe, wenn eine Regel bräche: die Bahn an falscher Stelle (Achse falsch herum, Horizont verdreht),
Stunden in falscher Uhrzeit, ein Feld voll gezeichnet, das nicht wirkt (oder umgekehrt), oder ein Absturz der Karte.
Die Gleichheit «Stufe und Faktor je Stunde = Kanon = Rechnung» prüft ``test_eedc_prognose_kaskade.py`` an der Welt.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from backend.models.korrekturprofil import PROFIL_TYP_SONNENSTAND, PROFIL_TYP_SONNENSTAND_WETTER, PROFIL_TYP_STUNDE
from backend.services import korrekturprofil_sonnenbahn as ks
from backend.services.korrekturprofil_lookup import (
    MIN_DATENPUNKTE_SONNENSTAND,
    MIN_DATENPUNKTE_SONNENSTAND_WETTER,
    MIN_STUNDEN_STUNDE_SAISONBIN,
)

BERLIN = ZoneInfo("Europe/Berlin")
JETZT = datetime(2026, 12, 12, 8, 11, tzinfo=BERLIN)


def _antwort(lat=48.1, lon=11.6, jetzt=JETZT, tz=BERLIN, **kw):
    return ks.baue_sonnenbahn(ks.SonnenbahnEingabe(lat=lat, lon=lon, jetzt=jetzt, tz=tz, **kw))


def test_bahnen_achse_stunden_und_sonne():
    """Nordhalbkugel: Achse um Süd, Bahn heute mit vollen Stunden in der Uhr des Prozesses, Juni über März über
    Dezember, Sonne jetzt knapp über dem Horizont; Gegenprobe UTC: dieselbe Bahn, Stunden eine Stunde früher."""
    a = _antwort()
    assert a["achse"]["mitte"] == 180 and a["achse"]["von"] >= 0 and a["achse"]["bis"] <= 360
    assert a["achse"]["hoehe_bis"] == 70
    hoch = {b["art"]: b["hoechst_hoehe"] for b in a["bahnen"]}
    assert hoch["sommer"] > hoch["tagundnacht"] > hoch["winter"] > 0
    assert a["winter_nahe_heute"] is True, "12.12. liegt keine 1,5° über dem 21.12."
    heute = next(b for b in a["bahnen"] if b["art"] == "heute")
    assert [s["stunde"] for s in heute["stunden"]] == list(range(9, 17))
    assert all(p[1] is None or p[1] >= 0 for p in heute["punkte"])
    assert heute["punkte"][0][1] == 0.0 and heute["punkte"][-1][1] == 0.0, "Auf- und Untergang am Horizont"
    assert a["sonne_jetzt"]["zeit"] == "08:11" and a["sonne_jetzt"]["ueber_horizont"] is True
    assert [t["kurz"] for t in a["achse"]["ticks"]] == ["NO", "O", "SO", "S", "SW", "W", "NW"]

    utc = _antwort(tz=timezone.utc)
    heute_utc = next(b for b in utc["bahnen"] if b["art"] == "heute")
    assert [s["stunde"] for s in heute_utc["stunden"]] == list(range(8, 16)), "Uhr des Prozesses, nicht MEZ fest"


def test_suedhalbkugel_und_hohe_breiten_ohne_absturz():
    """Südhalbkugel: Achse um Nord, Bahn ohne Bruch über 0°/360°; Gegenprobe: Mitte Süd ⇒ die Bahn bricht.
    Polarnacht und Polartag: kein Absturz, Polarnacht ohne Bahn von heute."""
    a = _antwort(lat=-36.9, lon=174.8, jetzt=datetime(2026, 12, 12, 12, 0, tzinfo=ZoneInfo("Pacific/Auckland")),
                 tz=ZoneInfo("Pacific/Auckland"))
    assert a["achse"]["mitte"] == 360 and a["achse"]["von"] >= 180 and a["achse"]["bis"] <= 540
    heute = next(b for b in a["bahnen"] if b["art"] == "heute")
    assert None not in [p[1] for p in heute["punkte"]], "die Mittagssonne im Norden bricht die Linie nicht"
    gebrochen = ks.bahn(-36.9, 174.8, date(2026, 12, 12), ZoneInfo("Pacific/Auckland"), 180)
    assert gebrochen["gebrochen"] is True

    nacht = _antwort(lat=78.2, lon=15.6, tz=ZoneInfo("Europe/Oslo"), jetzt=JETZT.astimezone(ZoneInfo("Europe/Oslo")))
    assert next(b for b in nacht["bahnen"] if b["art"] == "heute")["punkte"] == []
    assert nacht["winter_nahe_heute"] is False and nacht["sonne_jetzt"]["ueber_horizont"] is False
    for lat in (89.9, -89.9, 1.3):
        _antwort(lat=lat, lon=0.0, tz=timezone.utc, jetzt=JETZT.astimezone(timezone.utc))


def test_horizont_nach_pvgis_lesart_und_ring():
    """E4: Wert i liegt bei i·360/n ab Nord (PVGIS); der Ring ist an beiden Rändern geschlossen. Die alte 49er-Antwort von
    PVGIS (erster = letzter Punkt) liegt seit N-871 ohne den doppelten Endpunkt im 7,5°-Raster, wie PVGIS sie jetzt liest.
    Gegenprobe: eine Liste mit Spitze bei Index 12 von 48 (90°, Ost) steht an der Achse bei Ost."""
    r = ks.horizont_richtungen([3.0] + [1.0] * 47 + [3.0])
    assert [a for a, _ in r][:2] == [0, 7.5] and len(r) == 48
    r = ks.horizont_richtungen([1.0] * 49)
    assert len(r) == 48
    r = ks.horizont_richtungen([1.0, 2.0] * 18)
    assert r[1][0] == pytest.approx(10.0) and len(r) == 36
    werte = [0.0] * 48
    werte[12] = 20.0
    hz = ks.horizont(werte, 180)
    assert hz["anzahl"] == 48 and hz["max"] == 20.0 and hz["schrittweite"] == 7.5
    spitze = max(hz["punkte"], key=lambda p: p[1])
    assert spitze[0] == 90.0
    assert hz["punkte"][0][0] < 0 and hz["punkte"][-1][0] > 360 - 7.5
    assert ks.horizont([], 180) is None and ks.horizont([None, None], 180) is None
    assert ks.horizont([None, 5.0], 180)["anzahl"] == 1


def test_felder_wirken_genau_an_der_schwelle():
    """``wirkt`` = Stunden ≥ Schwelle des Lookups (MIN−1 / MIN je Stufe), Saison ab Σ ≥ 50 je Monat."""
    sw = ks.ProfilStand(faktoren={"170_10_klar": 0.8, "180_10_klar": 0.9, "190_10_diffus": 1.1, "x_y_klar": 1.0},
                        datenpunkte={"170_10_klar": MIN_DATENPUNKTE_SONNENSTAND_WETTER - 1,
                                     "180_10_klar": MIN_DATENPUNKTE_SONNENSTAND_WETTER, "190_10_diffus": 99})
    s = ks.ProfilStand(faktoren={"170_10": 0.8, "180_10": 0.9},
                       datenpunkte={"170_10": MIN_DATENPUNKTE_SONNENSTAND - 1, "180_10": MIN_DATENPUNKTE_SONNENSTAND})
    st = ks.ProfilStand(datenpunkte={"12_9": MIN_STUNDEN_STUNDE_SAISONBIN - 1, "1_9": 30, "1_10": 20})
    a = _antwort(profile={PROFIL_TYP_SONNENSTAND_WETTER: sw, PROFIL_TYP_SONNENSTAND: s, PROFIL_TYP_STUNDE: st})
    assert [f["wirkt"] for f in a["felder"]["alle"]] == [False, True]
    assert [f["wirkt"] for f in a["felder"]["klar"]] == [False, True], "der unlesbare Schlüssel fällt weg"
    assert a["felder_zaehlung"]["diffus"] == {"gesamt": 1, "wirken": 1}
    assert a["felder_zaehlung"]["wechselhaft"] == {"gesamt": 0, "wirken": 0}
    assert (a["felder"]["alle"][0]["az"], a["felder"]["alle"][0]["az_bis"]) == (170, 180)
    assert a["saison"] == [{"monat": 1, "stunden": 50, "wirkt": True},
                           {"monat": 12, "stunden": MIN_STUNDEN_STUNDE_SAISONBIN - 1, "wirkt": False}]


def test_pv_marken_und_heute_stunden():
    """PV: eedc-Konvention 0 = Süd ⇒ Achse 180, −90 (Ost) ⇒ 90; zwei Flächen gleicher Richtung an einer Marke.
    Heute: nur Slots über dem Horizont (Slot-Mitte), Grenze an der Obergrenze des Aggregators."""
    marken = ks.pv_marken([{"az_sued0": 0, "kwp": 5.0, "neigung": 30, "typ": "pv-module"},
                           {"az_sued0": -90, "kwp": 2.5, "neigung": 15, "typ": "pv-module"},
                           {"az_sued0": 0, "kwp": 0.8, "neigung": 90, "typ": "balkonkraftwerk"}], 180)
    assert [(m["az"], len(m["flaechen"])) for m in marken] == [(90, 1), (180, 2)]

    slots = [SimpleNamespace(stunde=h, stufe="rueckfall", faktor=1.0 if h != 12 else 1.3,
                             faktor_kaskade=1.0 if h != 12 else 1.3, klasse="klar", datenpunkte=None)
             for h in range(24)]
    a = _antwort(korrektur_je_slot=slots)
    assert [x["stunde"] for x in a["heute_stunden"]] == list(range(9, 17))
    assert [x["an_grenze"] for x in a["heute_stunden"] if x["an_grenze"]] == ["oben"]
    assert a["stufen_zaehlung"] == [{"stufe": "rueckfall", "stunden": 8}]
    assert _antwort()["heute_stunden"] == [] and _antwort()["stufen_zaehlung"] == []


async def test_ohne_koordinaten_nur_der_hinweis():
    """Ohne Koordinaten antwortet die Route ohne Kanon-Lauf (kein Wetter, kein Absturz); 0,0 ist eine Koordinate."""
    assert await ks.sonnenbahn_der_anlage(None, SimpleNamespace(latitude=None, longitude=9.2)) == {"hat_koordinaten": False}
    assert await ks.sonnenbahn_der_anlage(None, SimpleNamespace(latitude=48.8, longitude=None)) == {"hat_koordinaten": False}
    assert ks.wickle(10, 360) == 370 and ks.wickle(10, 180) == 10 and ks.wickle(200, 360) == 200
    assert ks.achsen_mitte(0.0) == 180 and ks.achsen_mitte(-0.1) == 360
