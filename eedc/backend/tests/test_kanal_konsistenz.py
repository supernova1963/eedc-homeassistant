"""Proben Konsistenzlauf Spiegel ↔ HA (HA-Bauform E2, Auftrag Punkt 4; Gegenprüfung G6).

Pflichtprobe des Auftrags: HA-``sum`` ab Stunde t um −480 verschoben (HAs „Summe anpassen",
``recorder_statistics.py::_adjust_sum_statistics``: derselbe Versatz auf ALLE Folgezeilen) ⇒ nach dem Lauf
steht die Korrektur an der Ursprungsstunde, die Zeilen davor sind unverändert, Bestand und Mitschrift
unberührt. Dazu: eine Stunde, die HA nachgereicht hat (``compile_missing_statistics``), ein Sensortausch
(die Naht bleibt stetig) und der Schutz „HA hat keine Zeile mehr".

Datenstand und Fixtures wie ``test_kanal_nachfuellen.py`` (dort beschrieben). Keine Probe liest die Uhr.

Schwesterdateien: test_kanal_nachfuellen.py, test_kanal_spiegel.py, test_kanal_symmetrie.py.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import delete, select, text

from backend.models.kanal import (
    FAMILIE_BESTAND,
    FAMILIE_MITSCHRIFT,
    FAMILIE_SPIEGEL,
    Kanal,
    KanalQuelle,
    KanalStatistik,
)
from backend.services.kanal.konsistenz import konsistenz_alle, konsistenz_anlage
from backend.services.kanal.lesen import stunden, zeitraum
from backend.services.kanal.nachfuellen import nachfuellen_spiegel
from backend.tests import ha_lts_helfer
from backend.tests.test_kanal_nachfuellen import (  # noqa: F401 — Fixtures
    JETZT,
    LUECKE,
    ZEIT,
    _quellen,
    _reihe,
    _s,
    _ts,
    _zeilen,
    datei,
    ha,
)

_EINSP_MID = 1          # sensor.einsp ist der erste Sensor der Fixture `ha`


def _verschiebe(svc, mid: int, ab_ts: int, um: float) -> None:
    """HAs „Summe anpassen": ``sum`` jeder Zeile ab ``ab_ts`` um ``um`` (Kurzzeit- und Stundentabelle)."""
    with svc._engine.begin() as conn:
        conn.execute(text("UPDATE statistics SET sum = sum + :um WHERE metadata_id = :m AND start_ts >= :t"),
                     {"um": um, "m": mid, "t": ab_ts})


async def _kanal(sitzungen, aid, key) -> Kanal:
    async with sitzungen() as s:
        return (await s.execute(select(Kanal).where(Kanal.anlage_id == aid, Kanal.key == key))).scalar_one()


def _roh(z: dict) -> dict:
    return {t: (r.sum, r.state, r.familie) for t, r in z.items()}


#: Alle Zeiträume dieser Proben sind abgeschlossen (die Daten enden vor ``JETZT``); ``jetzt`` fest gesetzt, keine Uhr.
_JETZT_TS = 4_102_444_800   # 2100-01-01


async def delta(s, kanal, ts_von: int, ts_bis: int):
    """Δ zwischen den Zeilen ``ts_von`` und ``ts_bis`` über die Lese-Schicht (E3): der Stand einer Zeile gilt am
    Ende ihrer Stunde, der Zeitraum ist deshalb ``[ts_von + 1 h, ts_bis + 1 h)``. ``None`` ohne volle Abdeckung."""
    z = await zeitraum(s, kanal, ts_von + 3600, ts_bis + 3600, jetzt=_JETZT_TS)
    return z.delta


async def kanalwert(s, kanal, start_ts: int):
    """Die Zeile genau dieser Stunde über ``stunden`` (Kanalwert + Familie); ``None`` ohne Zeile."""
    st = await stunden(s, kanal, start_ts, start_ts + 3600, jetzt=_JETZT_TS)
    return st.werte[0] if st.werte else None


async def test_pflichtprobe_versatz_minus_480_steht_an_der_ursprungsstunde(ha, datei):
    svc, reihen = ha
    sitzungen, _pfad, aid, gid = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    kanal = await _kanal(sitzungen, aid, "basis:einspeisung")
    t_b, t_m = _ts(ZEIT + timedelta(hours=LUECKE.start + 2)), _ts(ZEIT + timedelta(hours=LUECKE.start + 30))
    async with sitzungen() as s:                       # Bestand und Mitschrift in Stunden ohne HA-Zeile
        s.add(KanalStatistik(kanal_id=kanal.id, start_ts=t_b, sum=7.0, state=7.0, familie=FAMILIE_BESTAND))
        s.add(KanalStatistik(kanal_id=kanal.id, start_ts=t_m, sum=8.0, state=8.0, familie=FAMILIE_MITSCHRIFT))
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    netz_vorher = _roh(await _zeilen(sitzungen, aid, "basis:netzbezug"))
    t = _ts(ZEIT + timedelta(days=27, hours=13))
    _verschiebe(svc, _EINSP_MID, t, -480.0)

    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert erg.fehler == 0
    assert [(k["key"], k["ab_ts"]) for k in erg.korrigiert] == [("basis:einspeisung", t)]
    nachher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    assert {ts: w for ts, w in nachher.items() if ts < t} == {ts: w for ts, w in vorher.items() if ts < t}
    assert nachher[t_b] == (7.0, 7.0, FAMILIE_BESTAND) and nachher[t_m] == (8.0, 8.0, FAMILIE_MITSCHRIFT)
    assert set(nachher) == set(vorher)
    async with sitzungen() as s:
        assert await delta(s, kanal, t - 3600, t) == pytest.approx(1.25 - 480.0)   # die Korrektur, genau dort
        assert await delta(s, kanal, t, t + 3600) == pytest.approx(1.25)
        assert await delta(s, kanal, t - 7200, t - 3600) == pytest.approx(1.25)
    assert _roh(await _zeilen(sitzungen, aid, "basis:netzbezug")) == netz_vorher
    assert [(q.gueltig_ab, q.offset) for q in await _quellen(sitzungen, aid, "basis:einspeisung")] == [(_ts(ZEIT), 0.0)]


async def test_zweiter_lauf_nach_der_korrektur_ist_gleich(ha, datei):
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    _verschiebe(svc, _EINSP_MID, _ts(ZEIT + timedelta(days=3)), -480.0)
    assert (await konsistenz_anlage(sitzungen, aid, ha_svc=svc)).korrigiert
    zweit = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert (zweit.korrigiert, zweit.gleich, zweit.abschnitte) == ([], 3, 3)


class _Zaehler:
    def __init__(self, svc):
        self._svc, self.abrufe = svc, 0

    def __getattr__(self, name):
        attr = getattr(self._svc, name)
        if callable(attr) and name.startswith("get_"):
            def _gezaehlt(*a, **k):
                self.abrufe += 1
                return attr(*a, **k)
            return _gezaehlt
        return attr


async def test_gleicher_spiegel_kostet_vier_abfragen_je_abschnitt(ha, datei):
    """Gleich ⇒ keine Halbierung: Einheit (eine Zeile), Kennzahlen des Abschnitts, Prüfstelle am Ende
    (Kennzahlen + letzte Zeile) — vier HA-Abfragen, auch mit der Vorsumme (Nachmessung E2 Punkt 2a). Dazu seit N-865
    (Entscheid Gernot 10.12.2026 «Ja, Zahl anpassen») je Mengen-Kanal mit «Anfangsstand 0» EINE Abfrage, ob Home Assistant
    vor seiner ersten Zeile Zeilen führt (Einspeisung, Netzbezug; der Gaszähler ist ein Stand)."""
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    gezaehlt = _Zaehler(svc)
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=gezaehlt)
    assert (erg.korrigiert, erg.gleich) == ([], 3)        # Einspeisung, Netzbezug, Gaszähler (mean nicht)
    assert gezaehlt.abrufe == 3 * 4 + 2


async def test_nachgereichte_stunde_wird_eingefuegt(ha, datei):
    """HA reicht eine Stunde nach, die eedc nie sah (``compile_missing_statistics``/Import): die
    Halbierung findet genau sie, der Lauf fügt sie ein — sonst ändert sich nichts."""
    svc, reihen = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    kanal = await _kanal(sitzungen, aid, "basis:einspeisung")
    x = _ts(ZEIT + timedelta(days=33, hours=7))
    async with sitzungen() as s:
        await s.execute(delete(KanalStatistik).where(KanalStatistik.kanal_id == kanal.id, KanalStatistik.start_ts == x))
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert [(k["key"], k["ab_ts"]) for k in erg.korrigiert] == [("basis:einspeisung", x)]
    nachher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    assert nachher[x] == (reihen["sensor.einsp"][x]["sum"], reihen["sensor.einsp"][x]["state"], FAMILIE_SPIEGEL)
    assert {ts: w for ts, w in nachher.items() if ts != x} == vorher


async def test_berichtigung_des_frueheren_sensors_vor_t1_aendert_nach_dem_einzug_nichts(ha, datei, monkeypatch, tmp_path):
    """«Ein Sensor je Feld» (L1–L4, Konzept §6 Nr. 2): Tausch am Tag 30 ohne verzeichneten Wechsel; Home Assistant führt den
    neuen Sensor ab Tag 25 (T1, 0 + 2 kWh je Stunde). Der Stundenlauf legt den Einzug an, der Einzug läuft: der Abschnitt des
    alten Sensors vor T1 ist eingefroren (Familie ``eingefroren``), der neue gilt ab T1 mit Versatz 1 250,0 (Kanalwert des alten
    um T1 − 1 h, 500 + 600 × 1,25; L2: die Stunde T1 zählt ihren eigenen Zuwachs 2,0). HA berichtigt danach den ALTEN Sensor ab
    Tag 20 um −480: der Konsistenzlauf sieht den eingefrorenen Abschnitt nicht mehr ⇒ nichts korrigiert, Quellen und Kanal
    unverändert (Δ am Tag 20 bleibt 1,25). Bis «Ein Sensor je Feld» legte der Stundenlauf eine zweite Spiegel-Quelle an, und
    die Korrektur zog deren ``offset`` um −480 nach — zwei Spiegel-Abschnitte eines Felds entstehen so nicht mehr."""
    from backend.models.anlage import Anlage
    from backend.models.kanal import FAMILIE_EINGEFROREN
    from sqlalchemy.orm.attributes import flag_modified

    from backend.services.kanal.schreiber import schreibe_spiegel
    from backend.tests.test_kanal_nachfuellen import einzug_laufen

    svc, reihen = ha
    sitzungen, _pfad, aid, _ = datei
    tausch, t1 = ZEIT + timedelta(days=30), ZEIT + timedelta(days=25)
    mid = ha_lts_helfer.sensor(svc, "sensor.einsp_neu", "kWh")
    neu, h = {}, t1
    while h < JETZT.replace(minute=0):
        neu[_ts(h)] = 2.0 * (len(neu) + 1)
        ha_lts_helfer.zeile(svc, mid, h, state=neu[_ts(h)] + ha_lts_helfer.STAND_VERSATZ, sum_wert=neu[_ts(h)])
        h += timedelta(hours=1)
    await nachfuellen_spiegel(sitzungen, aid, jetzt=tausch, ha_svc=svc)
    async with sitzungen() as s:
        a = (await s.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        a.sensor_mapping = {**a.sensor_mapping, "basis": {**a.sensor_mapping["basis"], "einspeisung": _s("sensor.einsp_neu")}}
        flag_modified(a, "sensor_mapping")
    async with sitzungen() as s:
        a = (await s.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        await schreibe_spiegel(s, a, JETZT.replace(minute=0), ha_svc=svc)
    assert [(z["status"], z["fuellen"]["t1"]) for z in await einzug_laufen(sitzungen, svc, monkeypatch, tmp_path)] == [
        ("fertig", _ts(t1))]
    kanal = await _kanal(sitzungen, aid, "basis:einspeisung")
    q_vorher = [(q.familie, q.statistic_id, q.gueltig_ab, q.offset) for q in await _quellen(sitzungen, aid, "basis:einspeisung")]
    assert q_vorher == [(FAMILIE_EINGEFROREN, "eingefroren:sensor.einsp", _ts(ZEIT), 0.0),
                        (FAMILIE_SPIEGEL, "sensor.einsp_neu", _ts(t1), 1250.0)]
    t_naht = _ts(t1)
    t = _ts(ZEIT + timedelta(days=20, hours=4))
    zeilen_vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    assert len(zeilen_vorher) == 25 * 24 - len(LUECKE) + len(neu)
    _verschiebe(svc, _EINSP_MID, t, -480.0)

    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert erg.fehler == 0 and erg.korrigiert == []
    assert [(q.familie, q.statistic_id, q.gueltig_ab, q.offset)
            for q in await _quellen(sitzungen, aid, "basis:einspeisung")] == q_vorher
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == zeilen_vorher
    async with sitzungen() as s:
        w_naht = await kanalwert(s, kanal, t_naht)
        assert (w_naht.familie, w_naht.wert) == (FAMILIE_SPIEGEL, pytest.approx(neu[t_naht] + 1250.0))
        w_alt = await kanalwert(s, kanal, t_naht - 3600)
        assert w_alt.wert == pytest.approx(reihen["sensor.einsp"][t_naht - 3600]["sum"]) == pytest.approx(1250.0)
        assert await kanalwert(s, kanal, _ts(ZEIT + timedelta(hours=LUECKE.start))) is None    # HA-Lücke
        assert await delta(s, kanal, t - 3600, t) == pytest.approx(1.25)
        assert await delta(s, kanal, t_naht - 3600, t_naht) == pytest.approx(2.0)
        assert await delta(s, kanal, t_naht, _ts(JETZT.replace(minute=0)) - 3600) == pytest.approx(2.0 * (len(neu) - 1))
    assert neu  # die neue Reihe ist gesät
    # N-865 (Entscheid Gernot 10.12.2026): nach dem Einzug — wie nach einem Wechsel «Bisherige Werte bleiben» — holt der
    # Abgleich keine früheren Zeilen nach, auch wenn Home Assistant für den alten und den neuen Sensor inzwischen Zeilen vor
    # deren Beginn führt. «Anfangsstand 0» gilt an der ersten Zeile (die Marke trägt den Beginn weiter); die erste Quelle ist
    # eingefroren — der Lauf fragt nicht.
    from backend.services.kanal.bilanz_leser import ha_statistik_beginn

    for sid, m, vor, s0 in (("sensor.einsp", _EINSP_MID, ZEIT, 501.25), ("sensor.einsp_neu", mid, t1, 2.0)):
        for h in range(1, 25):
            ha_lts_helfer.zeile(svc, m, vor - timedelta(hours=h), sum_wert=s0 - 1.25 * h)
    async with sitzungen() as s:
        assert "basis:einspeisung" in await ha_statistik_beginn(s, aid)
    zweit = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert (zweit.fehler, zweit.nachgeholt) == (0, [])
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == zeilen_vorher


async def test_n865_fruehere_ha_zeilen_holt_der_abgleich_nach(ha, datei, monkeypatch):
    """N-865 (#452, Entscheid Gernot 10.12.2026): Home Assistant führt später Zeilen VOR dem gespiegelten Beginn (importierte
    Historie ohne ``state``, Summe läuft lückenlos weiter). Bis dahin zählte die erste Zeile mit «Anfangsstand 0» ihr ganzes
    ``sum`` (501,25 statt 1,25 kWh), und der Abgleich sah die Zeilen davor nie. Jetzt holt er sie wie bei der ersten Zuordnung:
    der Kanal beginnt an HAs erster Zeile (dort zählt «Anfangsstand 0» wie in HA), die Stunde des alten Beginns zählt 1,25,
    die Marke trägt die Spur (``NACHGEHOLT``), eine Protokoll-Zeile je Feld. Gegenprobe ohne die Lage im selben Test: nichts
    nachgeholt, keine Zeile bewegt; der zweite Lauf holt nichts mehr."""
    from backend.models.activity_log import ActivityLog
    from backend.models.kanal import KanalNachfuellung
    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.kanal.konsistenz import NACHGEHOLT
    from backend.services.zuordnung_wechsel import korrektur_lauf

    gebildet: list = []
    echt = korrektur_lauf._ein_tag

    async def _ein_tag(sitzungen_, anlage_id, tag, **k):
        gebildet.append(tag)
        return await echt(sitzungen_, anlage_id, tag, **k)

    monkeypatch.setattr(korrektur_lauf, "_ein_tag", _ein_tag)
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    kanal = await _kanal(sitzungen, aid, "basis:einspeisung")
    t0, n = _ts(ZEIT), 48
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    netz_vorher = _roh(await _zeilen(sitzungen, aid, "basis:netzbezug"))
    erg0 = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)                  # Gegenprobe: ohne die Lage
    assert (erg0.nachgeholt, erg0.korrigiert, erg0.fehler) == ([], [], 0)
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == vorher
    async with sitzungen() as s:
        assert await delta(s, kanal, t0 - 3600, t0) == pytest.approx(501.25)    # «Anfangsstand 0» am alten Beginn
    async with sitzungen() as s:          # eine Tageszeile vor dem alten Beginn (etwa aus «Tage neu aufbauen»), mit altem Stand
        s.add(TagesZusammenfassung(anlage_id=aid, datum=(ZEIT - timedelta(days=1)).date()))
    for h in range(1, n + 1):                                                    # Import: nur ``sum``, lückenlos davor
        ha_lts_helfer.zeile(svc, _EINSP_MID, ZEIT - timedelta(hours=h), sum_wert=501.25 - 1.25 * h)

    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert (erg.fehler, erg.korrigiert) == (0, [])
    assert erg.nachgeholt == [{"key": "basis:einspeisung", "ab_ts": t0 - n * 3600, "alter_beginn_ts": t0, "zeilen": n,
                               "tage": 2}]
    assert gebildet == [(ZEIT - timedelta(days=1)).date(), ZEIT.date()]   # der Tag mit Tageszeile davor, der Tag des alten Beginns
    nachher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    assert {ts: w for ts, w in nachher.items() if ts >= t0} == vorher
    assert len(nachher) == len(vorher) + n and nachher[t0 - 3600] == (500.0, None, FAMILIE_SPIEGEL)
    assert _roh(await _zeilen(sitzungen, aid, "basis:netzbezug")) == netz_vorher
    assert [(q.gueltig_ab, q.statistic_id) for q in await _quellen(sitzungen, aid, "basis:einspeisung")] == [
        (t0 - n * 3600, "sensor.einsp")]
    async with sitzungen() as s:
        assert await delta(s, kanal, t0 - 3600, t0) == pytest.approx(1.25)      # wie HAs ``change``
        assert await delta(s, kanal, t0 - (n + 1) * 3600, t0 - n * 3600) == pytest.approx(441.25)
        m = (await s.execute(select(KanalNachfuellung).where(KanalNachfuellung.kanal_id == kanal.id))).scalar_one()
        log = [(x.kategorie, x.aktion, x.details_json["zeilen"]) for x in (await s.execute(select(ActivityLog).where(
            ActivityLog.aktion.like("Frühere Werte%")))).scalars().all()]
    assert m.statistic_id == "sensor.einsp" and "grund" not in m.ergebnis
    assert {k: m.ergebnis[NACHGEHOLT][k] for k in ("ab", "bis", "zeilen")} == {"ab": t0 - n * 3600, "bis": t0, "zeilen": n}
    assert log == [("ha_statistics", "Frühere Werte aus Home Assistant nachgeholt: Einspeisung", n)]
    zweit = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert (zweit.nachgeholt, zweit.korrigiert, zweit.gleich) == ([], [], 3)


async def test_ha_ohne_zeilen_loescht_nichts(ha, datei):
    """Schutz: hat HA die Statistik eines Sensors nicht mehr, bleibt der Spiegel stehen."""
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    with svc._engine.begin() as conn:
        conn.execute(text("DELETE FROM statistics WHERE metadata_id = :m"), {"m": _EINSP_MID})
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert erg.uebersprungen.get("ha_ohne_zeilen") == 1 and erg.korrigiert == []
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == vorher


async def test_korrektur_steht_im_aktivitaetsprotokoll(ha, datei):
    from backend.models.activity_log import ActivityLog

    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    await konsistenz_alle(sitzungen, ha_svc=svc)              # gleich ⇒ eine stille Zeile (N-794)
    _verschiebe(svc, _EINSP_MID, _ts(ZEIT + timedelta(days=9)), -480.0)
    await konsistenz_alle(sitzungen, ha_svc=svc)
    async with sitzungen() as s:
        log = [(x.aktion, x.erfolg, x.anlage_id)
               for x in (await s.execute(select(ActivityLog).order_by(ActivityLog.id))).scalars().all()]
    assert log == [("Kanalstatistik: Konsistenzlauf — alle Abschnitte stimmen mit HA überein", True, aid),
                   ("Gespeicherte Stundenwerte an Home Assistant angeglichen", True, aid)]


async def test_stille_nacht_hinterlaesst_eine_zeile_mit_den_zaehlern(ha, datei):
    """N-794: Anlage mit Spiegel-Abschnitten, keine Abweichung ⇒ genau eine Zeile je Lauf, mit Abschnittszahl."""
    from backend.models.activity_log import ActivityLog

    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    erg = (await konsistenz_alle(sitzungen, ha_svc=svc))[0]
    assert erg.abschnitte > 0 and erg.korrigiert == [] and erg.gekuerzt == [] and erg.fehler == 0
    async with sitzungen() as s:
        log = (await s.execute(select(ActivityLog))).scalars().all()
    assert len(log) == 1
    z = log[0]
    assert (z.kategorie, z.aktion, z.erfolg, z.anlage_id) == (
        "scheduler", "Kanalstatistik: Konsistenzlauf — alle Abschnitte stimmen mit HA überein", True, aid)
    assert z.details_json["abschnitte"] == erg.abschnitte
    assert (z.details_json["kanaele"], z.details_json["gleich"], z.details_json["fehler"]) == (
        erg.kanaele, erg.gleich, 0)
    assert z.details == (f"{erg.abschnitte} Abschnitte in {erg.kanaele} Kanälen geprüft · gleich {erg.gleich} · "
                         f"korrigiert 0 · gekürzt 0 · Fehler 0")


async def test_anlage_ohne_spiegel_abschnitt_bleibt_ohne_zeile(ha, datei):
    """Master-Entscheid N-794: ohne geprüften Abschnitt (Standalone, kein HA-Spiegel) keine Zeile — kein Rauschen."""
    from backend.models.activity_log import ActivityLog

    svc, _ = ha
    sitzungen, _pfad, _aid, _ = datei
    erg = await konsistenz_alle(sitzungen, ha_svc=svc)           # ohne Nachfüllen: kein Spiegel
    assert [e.abschnitte for e in erg] == [0]
    async with sitzungen() as s:
        assert (await s.execute(select(ActivityLog))).scalars().all() == []



# ── Nachmessung E2 (06.10.): sich aufhebende Anpassungen · gekürzte HA-Historie · HA fällt still aus ──────


def _ha_sum(svc, mid: int = _EINSP_MID) -> dict:
    with svc._engine.connect() as c:
        return {int(r[0]): (r[1], r[2]) for r in c.execute(
            text("SELECT start_ts, sum, state FROM statistics WHERE metadata_id = :m"), {"m": mid})}


async def test_zwei_sich_aufhebende_anpassungen_werden_gefunden(ha, datei):
    """−480 ab t1, +480 ab t2 vor demselben Lauf: letzte Zeile und Zeilenzahl stimmen wieder, die Vorsumme
    nicht ⇒ die Halbierung findet t1, das Neu-Laden ab dort übernimmt beide — danach ist jede Zeile == HA."""
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    t1, t2 = _ts(ZEIT + timedelta(days=17, hours=3)), _ts(ZEIT + timedelta(days=19, hours=3))
    _verschiebe(svc, _EINSP_MID, t1, -480.0)
    _verschiebe(svc, _EINSP_MID, t2, +480.0)
    gezaehlt = _Zaehler(svc)
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=gezaehlt)
    assert [(k["key"], k["ab_ts"]) for k in erg.korrigiert] == [("basis:einspeisung", t1)]
    ist = await _zeilen(sitzungen, aid, "basis:einspeisung")
    ha_jetzt = _ha_sum(svc)
    assert all((r.sum, r.state) == ha_jetzt[t] for t, r in ist.items())
    assert {t: w for t, w in _roh(ist).items() if t < t1} == {t: w for t, w in vorher.items() if t < t1}
    zweit = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert zweit.korrigiert == [] and zweit.gleich == 3


async def test_ha_haelt_den_anfang_nicht_mehr_nichts_wird_geloescht(ha, datei):
    """HA hat die Zeilen vor Tag 12 nicht mehr (HAs „alte Statistik löschen"): eigene Klasse
    ``ha_historie_gekuerzt``, verglichen wird ab HAs erster Zeile, KEINE Spiegelzeile verschwindet; eine
    Korrektur danach (−480 ab Tag 20) kommt trotzdem an — die Zeilen vor Tag 12 bleiben bitgleich."""
    from backend.models.activity_log import ActivityLog

    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    x = _ts(ZEIT + timedelta(days=12))
    with svc._engine.begin() as conn:
        conn.execute(text("DELETE FROM statistics WHERE metadata_id = :m AND start_ts < :t"), {"m": _EINSP_MID, "t": x})
    erg = await konsistenz_alle(sitzungen, ha_svc=svc)
    assert erg[0].korrigiert == [] and erg[0].uebersprungen.get("ha_historie_gekuerzt") == 1
    alt = sum(1 for t in vorher if t < x)
    assert erg[0].gekuerzt == [{"key": "basis:einspeisung", "ha_erste_ts": x, "behalten": alt}]
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == vorher
    t = _ts(ZEIT + timedelta(days=20, hours=5))
    _verschiebe(svc, _EINSP_MID, t, -480.0)
    zweit = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert [(k["key"], k["ab_ts"]) for k in zweit.korrigiert] == [("basis:einspeisung", t)]
    nachher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    assert set(nachher) == set(vorher)
    assert {a: b for a, b in nachher.items() if a < t} == {a: b for a, b in vorher.items() if a < t}
    async with sitzungen() as s:
        log = [(x_.aktion, x_.details_json.get("gekuerzt")) for x_ in (await s.execute(select(ActivityLog))).scalars().all()]
    assert log == [("Gespeicherte Stundenwerte: Home Assistant führt nicht mehr alle",
                    [{"key": "basis:einspeisung", "ha_erste_ts": x, "behalten": alt}])]


class _Kippend:
    """HA-Dienst, der nach ``n`` Abfragen still wegfällt — wie der WebSocket-Transport: ``is_available`` wird
    falsch, die Leser liefern ``None``/``{}`` statt zu werfen."""

    def __init__(self, svc, n: int):
        self._svc, self._n, self.abrufe, self.da = svc, n, 0, True

    @property
    def is_available(self):
        return self.da

    def __getattr__(self, name):
        attr = getattr(self._svc, name)
        if not (callable(attr) and name.startswith("get_")):
            return attr

        def _abruf(*a, **k):
            self.abrufe += 1
            if self.abrufe >= self._n:
                self.da = False
            if not self.da:
                return {} if name == "get_stundenzeilen_mehrere" else None
            return attr(*a, **k)
        return _abruf


async def test_ha_faellt_waehrend_der_halbierung_still_aus_nichts_aendert_sich(ha, datei):
    svc, _ = ha
    sitzungen, _pfad, aid, _ = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    vorher = _roh(await _zeilen(sitzungen, aid, "basis:einspeisung"))
    _verschiebe(svc, _EINSP_MID, _ts(ZEIT + timedelta(days=21)), -480.0)
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=_Kippend(svc, 7))     # mitten in der Halbierung
    assert erg.fehler == 3 and erg.korrigiert == []          # alle drei Abschnitte brechen ab, keiner ändert
    assert _roh(await _zeilen(sitzungen, aid, "basis:einspeisung")) == vorher
    assert (await konsistenz_anlage(sitzungen, aid, ha_svc=svc)).korrigiert      # der nächste Lauf holt es nach


def test_kennzahlen_sql_und_websocket_gleich():
    """``get_stundenzeilen_kennzahlen`` rechnet über beide Transporte dieselbe Zahl (Fenster ``(nach, bis]``,
    ``NULL`` zählt nicht in die Summen)."""
    from backend.services.ha_statistics_ws import WsSensorMeta
    from backend.tests.test_ha_statistics_websocket_transport import _service_mit_ws, _zeile

    zeilen = [_zeile(1000.0 + 3600 * i, sum=10.0 + i, state=None if i == 3 else 5.0 + i) for i in range(8)]
    sql = ha_lts_helfer.mach_service()
    mid = ha_lts_helfer.sensor(sql, "sensor.z", "kWh")
    with sql._engine.begin() as conn:
        for z in zeilen:
            conn.execute(text("INSERT INTO statistics (metadata_id, start_ts, state, sum) VALUES (:m, :t, :st, :su)"),
                         {"m": mid, "t": z["start_ts"], "st": z["state"], "su": z["sum"]})
    ws, _fake = _service_mit_ws({"sensor.z": WsSensorMeta("kWh", True, False)}, {"sensor.z": zeilen})
    for nach, bis in ((999.0, 1000.0 + 3600 * 7), (1000.0, 1000.0 + 3600 * 4), (1000.0 + 3600 * 9, 1000.0 + 3600 * 12)):
        a, b = sql.get_stundenzeilen_kennzahlen("sensor.z", nach, bis), ws.get_stundenzeilen_kennzahlen("sensor.z", nach, bis)
        assert a == b, (nach, bis, a, b)
    assert sql.get_stundenzeilen_kennzahlen("sensor.z", 999.0, 1000.0 + 3600 * 7) == {
        "anzahl": 8, "summe_sum": sum(10.0 + i for i in range(8)),
        "summe_state": sum(5.0 + i for i in range(8) if i != 3), "erste_ts": 1000.0}
    assert sql.get_stundenzeilen_kennzahlen("sensor.unbekannt", 0, 1e10) is None
