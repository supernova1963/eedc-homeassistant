"""N-831 (Melder rapahl, simon42 T89667 #484, 1.12.2026): Ladezeit der Netzstrom-Kette — die Antworten bleiben gleich, die
Kosten nicht mehr je Tag der Vorgeschichte.

Seit 4.3.3 las ``netzstrom_im_speicher._erste_tage`` je Anfrage den Netzlade-Zähler über die ganze Geschichte der Anlage: je
Tagesgrenze lief ``bereichs_leser._naechster_stand`` über die ganze Reihe (Tage × Stände), und für jede Grenze vor dem
ersten Stand fragte die Heilung (``get_snapshot``, mit Home Assistant je Grenze eine HA-Abfrage) vergebens. Gebaut:

* ``bereichs_leser._zeiten``: Rand, Zwischenstände und Anker per Bisektion in der sortierten Reihe — dieselbe Auswahl, auch
  bei gleichem Abstand zweier Stände und bei gleichen Zeitpunkten (Proben 1 und 2, Sprengsatz: die Bisektion nähme den
  späteren Stand);
* ``bereichs_leser.fruehester_stand``: ``_erste_tage`` liest erst ab zwei Tagen vor dem frühesten Stand, den ein Weg des
  Lesers finden kann (Reihe, MQTT, Kanal, Beginn der HA-Statistik) — Probe 3 begrenzt die Zahl der Heilungen und
  HA-Abfragen je Anfrage bei 950 Tagen Vorgeschichte, Probe 4 zeigt dasselbe Ergebnis wie das Lesen ab dem ersten Tag der
  Anlage, Probe 5 den Rückfall «Beginn nicht lesbar ⇒ alles lesen».

Zeiten ohne Zone (Wanduhr), lauffähig in Berlin, UTC und Auckland. Die Uhr der Kanal-Leser ist gestellt.
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

import pytest

import backend.services.snapshot.bereichs_leser as BL
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import ART_SUM, FAMILIE_SPIEGEL, Kanal, KanalQuelle, KanalStatistik
from backend.models.sensor_snapshot import SensorSnapshot
from backend.models.tages_energie_profil import TagesZusammenfassung

KEY, SID = "inv:6:ladung_netz_kwh", "sensor.netzladung"
ZAEHLER_AB = datetime(2026, 2, 10, 0)          # erster Stand der Reihe (wie beim Melder)
KANAL_AB = datetime(2026, 2, 9, 13)             # der Spiegel beginnt einige Stunden davor
BIS = date(2026, 2, 20)


# ── 1. und 2.: Bisektion = Suche über die ganze Reihe ────────────────────────────────────────────────────────────────

def test_naechster_stand_gleichstand_nimmt_den_frueheren_wie_bisher():
    ziel = datetime(2026, 3, 1, 0)
    reihe = [(ziel - timedelta(minutes=3), 1.0), (ziel + timedelta(minutes=3), 2.0)]
    assert BL._naechster_stand(reihe, ziel) == 1.0
    assert BL._naechster_stand(reihe, ziel, BL._zeiten(reihe)) == 1.0
    doppelt = [(ziel, 5.0), (ziel, 6.0)]
    assert BL._naechster_stand(doppelt, ziel, BL._zeiten(doppelt)) == BL._naechster_stand(doppelt, ziel) == 5.0
    assert BL._zeiten([(ziel, 1.0), (ziel - timedelta(hours=1), 2.0)]) is None       # unsortiert: wie bisher


@pytest.mark.parametrize("saat", range(3))
def test_naechster_stand_bisektion_waehlt_wie_die_suche_ueber_alle(saat):
    rng = random.Random(saat)
    basis = datetime(2026, 3, 1)
    for _ in range(400):
        zeiten = sorted(basis + timedelta(minutes=rng.choice([rng.randint(0, 600), 60 * rng.randint(0, 10)]))
                        for _ in range(rng.randint(0, 40)))
        reihe = [(t, float(i)) for i, t in enumerate(zeiten)]
        for ziel in (basis + timedelta(hours=h) for h in range(11)):
            assert BL._naechster_stand(reihe, ziel, BL._zeiten(reihe)) == BL._naechster_stand(reihe, ziel)


# ── Welt: Speicher mit Netzlade-Zähler, lange Vorgeschichte ─────────────────────────────────────────────────────────

def _stand(t: datetime) -> float:
    return round(1000.0 + max(0.0, (t - KANAL_AB).total_seconds()) / 3600 * 0.25, 6)


async def _welt(db, erster_tag: date, *, kanal: bool = True) -> tuple[Anlage, Investition]:
    a = Anlage(anlagenname="N-831", leistung_kwp=10.0, sensor_mapping={"investitionen": {
        "6": {"felder": {"ladung_netz_kwh": {"strategie": "sensor", "sensor_id": SID}}}}})
    db.add(a)
    await db.flush()
    inv = Investition(id=6, anlage_id=a.id, typ="speicher", bezeichnung="Speicher", anschaffungsdatum=date(2023, 1, 1))
    db.add(inv)
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=erster_tag))
    t = ZAEHLER_AB
    while t <= datetime.combine(BIS, datetime.min.time()) + timedelta(days=1):
        db.add(SensorSnapshot(anlage_id=a.id, sensor_key=KEY, zeitpunkt=t, wert_kwh=_stand(t), quelle="ha_statistics"))
        t += timedelta(hours=1)
    if kanal:
        k = Kanal(anlage_id=a.id, key=KEY, einheit="kWh", art=ART_SUM)
        db.add(k)
        await db.flush()
        db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=int(KANAL_AB.timestamp()), familie=FAMILIE_SPIEGEL, statistic_id=SID,
                           offset=0.0))
        db.add_all([KanalStatistik(kanal_id=k.id, start_ts=int(t.timestamp()), sum=_stand(t + timedelta(hours=1)),
                                   state=_stand(t + timedelta(hours=1)), familie=FAMILIE_SPIEGEL)
                    for t in (KANAL_AB + timedelta(hours=h) for h in range(24 * 5))])
    await db.flush()
    return a, inv


def _ha_attrappe(monkeypatch, ab: datetime):
    """HA-Statistik des Netzlade-Sensors ab ``ab``, als Singleton eingehängt (jeder Leser sieht sie); zählt ``get_value_at``."""
    import backend.services.ha_statistics_service as hss
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service(thread_sicher=True)
    mid = H.sensor(svc, SID, "kWh")
    for h in range(24 * 3):
        t = ab + timedelta(hours=h)
        H.zeile(svc, mid, t, state=_stand(t + timedelta(hours=1)), sum_wert=_stand(t + timedelta(hours=1)))
    monkeypatch.setattr(hss, "_ha_statistics_service", svc)
    zaehler = {"get_value_at": 0}
    echt = svc.get_value_at

    def gezaehlt(*a, **k):
        zaehler["get_value_at"] += 1
        return echt(*a, **k)

    monkeypatch.setattr(svc, "get_value_at", gezaehlt)
    return zaehler


def _zaehle_heilung(monkeypatch) -> dict:
    zaehler = {"get_snapshot": 0}
    echt = BL.get_snapshot

    async def gezaehlt(*a, **k):
        zaehler["get_snapshot"] += 1
        return await echt(*a, **k)

    monkeypatch.setattr(BL, "get_snapshot", gezaehlt)
    return zaehler


@pytest.fixture(autouse=True)
def _uhr(monkeypatch):
    import backend.services.kanal.bilanz_leser as bl

    monkeypatch.setattr(bl, "uhr", lambda: int(datetime(2026, 3, 1, 12).timestamp()))


# ── 3.: Aufrufzahl je Anfrage bei langer Vorgeschichte ──────────────────────────────────────────────────────────────

async def test_lange_vorgeschichte_fragt_heilung_und_ha_nicht_je_tag(db, monkeypatch):
    from backend.services.energie_profil.netzstrom_im_speicher import _erste_tage

    a, inv = await _welt(db, date(2023, 7, 1))                         # 955 Tage vor dem ersten Stand
    ha = _ha_attrappe(monkeypatch, KANAL_AB)
    heil = _zaehle_heilung(monkeypatch)
    assert await BL.fruehester_stand(db, a, {"6": inv}, {("speicher", "ladung_netz_kwh"): "x"}, BIS) == KANAL_AB
    erste = await _erste_tage(db, a, [inv], BIS)
    assert erste == (date(2026, 2, 10), date(2026, 2, 10))     # der 09.02. hat keinen Anfangsstand (wie Probe 4)
    # vorher (4.3.3): je Tagesgrenze ohne Stand eine Heilung und eine HA-Abfrage ⇒ ≈ 955 je Anfrage
    assert heil["get_snapshot"] <= 4
    assert ha["get_value_at"] <= 4


# ── 4. und 5.: dasselbe Ergebnis wie das Lesen ab dem ersten Tag der Anlage ─────────────────────────────────────────

@pytest.mark.parametrize("mit_ha,kanal", [(False, True), (True, True), (False, False)])
async def test_gleiches_ergebnis_wie_ab_dem_ersten_tag_der_anlage(db, monkeypatch, mit_ha, kanal):
    from backend.services.energie_profil.netzstrom_im_speicher import _erste_tage
    from backend.services.monats_fakten.netzladung_tage import speicher_netzladung_je_tag

    a, inv = await _welt(db, date(2026, 1, 1), kanal=kanal)
    if mit_ha:
        _ha_attrappe(monkeypatch, KANAL_AB - timedelta(hours=3))
    for bis in (BIS, date(2026, 2, 10), date(2026, 2, 9), date(2026, 1, 15)):
        db.info.clear()
        alles = await speicher_netzladung_je_tag(db, a, [inv], date(2026, 1, 1), bis)
        erwartet = (min(alles) if alles else None, min((t for t, w in alles.items() if w > 0), default=None))
        db.info.clear()
        assert await _erste_tage(db, a, [inv], bis) == erwartet


async def test_zwischenstaende_und_anker_per_bisektion_wie_bisher(db, monkeypatch):
    """Probe 2: eine Lücke über die Tagesgrenze (Anker R1) und Zwischenstände — Bisektion und Suche über alle gleich."""
    from sqlalchemy import delete

    from backend.services.monats_fakten.netzladung_tage import speicher_netzladung_je_tag

    a, inv = await _welt(db, date(2026, 2, 1), kanal=False)
    await db.execute(delete(SensorSnapshot).where(SensorSnapshot.zeitpunkt > datetime(2026, 2, 14, 20),
                                                  SensorSnapshot.zeitpunkt < datetime(2026, 2, 15, 3)))
    db.info.clear()
    neu = await speicher_netzladung_je_tag(db, a, [inv], date(2026, 2, 8), BIS)
    monkeypatch.setattr(BL, "_zeiten", lambda reihe: None)
    db.info.clear()
    assert await speicher_netzladung_je_tag(db, a, [inv], date(2026, 2, 8), BIS) == neu
    assert date(2026, 2, 15) in neu and date(2026, 2, 14) not in neu and len(neu) == 9   # 14.02.: Ende in der Lücke


async def test_beginn_nicht_lesbar_liest_wie_bisher_alles(db, monkeypatch):
    import backend.services.ha_statistik_rand as rand
    from backend.services.energie_profil.netzstrom_im_speicher import _erste_tage

    a, inv = await _welt(db, date(2026, 1, 20))
    _ha_attrappe(monkeypatch, KANAL_AB)

    def kaputt(*_a, **_k):
        raise OSError("Recorder weg")

    monkeypatch.setattr(rand, "erste_zeile", kaputt)
    heil = _zaehle_heilung(monkeypatch)
    assert await BL.fruehester_stand(db, a, {"6": inv}, {("speicher", "ladung_netz_kwh"): "x"}, BIS) is BL.BEGINN_UNBEKANNT
    assert await _erste_tage(db, a, [inv], BIS) == (date(2026, 2, 10), date(2026, 2, 10))
    assert heil["get_snapshot"] > 20                                   # Sprengsatz: der Rückfall liest ab dem 20.01.


async def test_ohne_jede_quelle_kein_wert_und_keine_heilung(db, monkeypatch):
    from backend.services.energie_profil.netzstrom_im_speicher import _erste_tage

    a = Anlage(anlagenname="leer", leistung_kwp=5.0, sensor_mapping={"investitionen": {
        "6": {"felder": {"ladung_netz_kwh": {"strategie": "sensor", "sensor_id": SID}}}}})
    db.add(a)
    await db.flush()
    inv = Investition(id=6, anlage_id=a.id, typ="speicher", bezeichnung="S", anschaffungsdatum=date(2023, 1, 1))
    db.add_all([inv, TagesZusammenfassung(anlage_id=a.id, datum=date(2023, 7, 1))])
    await db.flush()
    heil = _zaehle_heilung(monkeypatch)
    assert await _erste_tage(db, a, [inv], BIS) == (None, None)
    assert heil["get_snapshot"] == 0
