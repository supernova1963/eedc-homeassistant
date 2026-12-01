"""H-2 der Werkbank «Werte vor dem Sensorbeginn verwerfen» (HA-Bauform S3, E-S3-5): kommt das Verworfene zurück?

Gegen die HA-Langzeitstatistik im echten Recorder-Schema und eine Datei-Datenbank (Fixtures aus
``test_kanal_nachfuellen.py``). Ablauf je Probe: der alte Sensor ``sensor.einsp`` wird nachgefüllt (Marke), die Zuordnung
wechselt auf ``sensor.einsp_neu`` (HA kennt ihn schon zwei Tage VOR dem Wechsel — die Versuchung für jedes Nachfüllen).

**Seit «Ein Sensor je Feld» (L1–L3, L8):** der Stundenlauf legt keine neue Quelle zur Laufstunde mehr an, sondern den
Einzug; der Einzug läuft (``test_kanal_nachfuellen.einzug_laufen``, wie der Stundenlauf ihn anstößt): T1 = HAs erste Stunde
von ``sensor.einsp_neu`` (``TAUSCH`` − 2 Tage), die Zeit davor ist eingefroren (Zeile «Quelle gewechselt», Kanal-Quelle
``eingefroren:sensor.einsp``), ab T1 gilt der neue Sensor. «Werte vor dem Sensorbeginn verwerfen» ist an diesem Feld «Behaltene
Werte löschen», fest an ``t`` = T1, und wirkt wie «Daten vor der Änderung löschen» (Platzhalter, Zeile und Marke weg). Danach
laufen

* (a) der **Startlauf** (``nachfuellen_anlage``: Spiegel und Eigene Summe) — mit Marke und ohne (Marke gelöscht),
* (b) das **Stände-Nachfüllen** (``nachfuellen_eigene_summe``) an einem Feld, das vom HA-Sensor auf MQTT gewechselt ist
  und Stundenstände vor ``t`` in ``sensor_snapshots`` hat — mit Marke und ohne (ohne Einzug: MQTT-Feld, die Werkbank
  markiert die Quelle wie bisher),
* (c) der **Konsistenzlauf** (``konsistenz_anlage``) nach HA-Korrekturen im alten UND im neuen Abschnitt,
* (d) der **Stundenlauf** (``schreibe_kanaele_im_stundenlauf``) —

und jede Probe zählt die Kanalzeilen vor ``t``: **0**.

**Rückkehr zum alten Sensor** (A → B, löschen, → A): bis «Ein Sensor je Feld» war H-2 gesperrt (die verworfene Zeit kam
nicht zurück, ``nachfuellen._untergrenze``). Jetzt gilt Konzept §6 Nr. 9: der Anstoß des Nachfüllens legt den Einzug von A an, T1 = HAs
erste Stunde von A, vor ihr hat eedc nichts ⇒ keine Zeile, A gilt ab dem Beginn seiner Statistik durchgehend — auch für die
gelöschte Zeit. Probe ``test_rueckkehr_zum_alten_sensor_…``.

Schwesterdateien: test_werkbank_verwerfen_vor_quellbeginn.py, test_kanal_nachfuellen.py, test_kanal_konsistenz.py,
test_kanal_eigene_summe_nachfuellen.py, test_ein_sensor_je_feld_proben.py.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import and_, delete, func, insert, select
from sqlalchemy.orm.attributes import flag_modified

from backend.models.anlage import Anlage
from backend.models.kanal import FAMILIE_MITSCHRIFT, Kanal, KanalNachfuellung, KanalQuelle, KanalStatistik
from backend.models.sensor_snapshot import SensorSnapshot
from backend.services.kanal.konsistenz import konsistenz_anlage
from backend.services.kanal.nachfuellen import nachfuellen_anlage, nachfuellen_eigene_summe, nachfuellen_spiegel
from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf, schreibe_spiegel
from backend.services.repair_orchestrator import (
    RepairOperationRequest,
    RepairOperationType,
    _reset_state_for_tests,
    execute,
    plan,
)
from backend.services.snapshot.keys import _sensor_key_to_mqtt_key
from backend.tests import ha_lts_helfer
from backend.tests.test_kanal_konsistenz import _verschiebe
from backend.tests.test_kanal_nachfuellen import (  # noqa: F401 — Fixtures
    JETZT,
    ZEIT,
    _s,
    _ts,
    datei,
    ha,
)

TAUSCH = ZEIT + timedelta(days=20)
STUNDENLAUF = TAUSCH + timedelta(days=5)
EINSP = "basis:einspeisung"
NETZ = "basis:netzbezug"


@pytest.fixture(autouse=True)
def _leer(monkeypatch):
    _reset_state_for_tests()
    # Sensorwechsel S3: die Werkbank läuft über den Dienst der Korrektur, der fragt, ob Home Assistant eingerichtet ist —
    # diese Proben sind Standalone (ohne HA wie bisher); eine API-Verbindung, die eine andere Probe am Dienst des Prozesses
    # hinterlassen hat, gilt hier nicht (gemessen in der vollen Suite 17.11.2026).
    monkeypatch.setattr("backend.services.zuordnung_wechsel.korrektur.ha_eingerichtet", lambda: False)


def _neuer_sensor(svc, sid: str, ab, *, start: float = 0.0) -> int:
    """HA-Statistik eines zweiten Sensors, ab ``ab`` bis zum Ende der Fixture-Historie."""
    mid = ha_lts_helfer.sensor(svc, sid, "kWh")
    wert, t = start, ab
    while t < JETZT.replace(minute=0):
        wert += 2.0
        ha_lts_helfer.zeile(svc, mid, t, state=wert + ha_lts_helfer.STAND_VERSATZ, sum_wert=wert)
        t += timedelta(hours=1)
    return mid


async def _zuordnung(sitzungen, aid: int, **basis) -> None:
    async with sitzungen() as s:
        a = (await s.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        m = dict(a.sensor_mapping or {})
        b = dict(m.get("basis") or {})
        for feld, sid in basis.items():
            if sid is None:
                b.pop(feld, None)
            else:
                b[feld] = _s(sid)
        m["basis"] = b
        a.sensor_mapping = m
        flag_modified(a, "sensor_mapping")


async def _stundenlauf(sitzungen, aid: int, svc, zeitpunkt) -> None:
    async with sitzungen() as s:
        a = (await s.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        await schreibe_spiegel(s, a, zeitpunkt, ha_svc=svc)


async def _kanal(sitzungen, aid: int, key: str) -> Kanal:
    async with sitzungen() as s:
        return (await s.execute(select(Kanal).where(and_(Kanal.anlage_id == aid, Kanal.key == key)))).scalar_one()


async def _quellen(sitzungen, kanal_id: int) -> list[KanalQuelle]:
    async with sitzungen() as s:
        return list((await s.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == kanal_id)
                                     .order_by(KanalQuelle.gueltig_ab))).scalars().all())


async def _vor_t(sitzungen, kanal_id: int, t: int) -> int:
    async with sitzungen() as s:
        return int((await s.execute(select(func.count()).select_from(KanalStatistik).where(and_(
            KanalStatistik.kanal_id == kanal_id, KanalStatistik.start_ts < t)))).scalar_one())


async def _verwerfen(sitzungen, aid: int, key: str, t: int) -> dict:
    from backend.services.kanal.verwerfen import text_aus_zeitpunkt

    req = RepairOperationRequest(anlage_id=aid, operation=RepairOperationType.VERWERFEN_VOR_QUELLBEGINN,
                                 params={"kanal": key, "zeitpunkt": text_aus_zeitpunkt(t)})
    async with sitzungen() as s:
        p = await plan(req, s)
    async with sitzungen() as s:
        return (await execute(p.plan_id, s)).actual_changes


async def _marke_weg(sitzungen, kanal_id: int) -> None:
    async with sitzungen() as s:
        await s.execute(delete(KanalNachfuellung).where(KanalNachfuellung.kanal_id == kanal_id))


async def _laeufe_abwarten() -> None:
    """Die Hintergrund-Läufe (``korrektur_lauf``), die eine Werkbank-Operation gestartet hat, zu Ende laufen lassen."""
    from backend.services.zuordnung_wechsel import korrektur_lauf

    for aufgabe in list(korrektur_lauf._AUFGABEN.values()):
        if not aufgabe.done():
            await aufgabe


async def _einzug_offen(sitzungen, aid: int) -> bool:
    from backend.services.zuordnung_wechsel import einzug

    async with sitzungen() as s:
        return await einzug.offener_lauf(s, aid, EINSP) is not None


async def _wechsel_zeilen(sitzungen, aid: int) -> int:
    from backend.models.zuordnung_wechsel import ZuordnungWechsel

    async with sitzungen() as s:
        return int((await s.execute(select(func.count()).select_from(ZuordnungWechsel).where(
            ZuordnungWechsel.anlage_id == aid))).scalar_one())


async def tausch_mit_einzug(ha, datei, monkeypatch, tmp_path) -> tuple:
    """Alter Sensor nachgefüllt (Marke), Wechsel auf ``sensor.einsp_neu`` (HA ab T1 = TAUSCH − 2 Tage), Stundenlauf (legt den
    Einzug an), Anstoß des Nachfüllens wie nach jedem Stundenlauf, der Einzug läuft. Kanal: ``eingefroren:sensor.einsp`` ab
    ``ZEIT`` (18 × 24 − 48 Lücke = 384 Zeilen vor T1), ``sensor.einsp_neu`` ab T1; eine Zeile «Quelle gewechselt».
    Returns ``(svc, sitzungen, aid, kanal, t1, neu_mid)``."""
    from backend.tests.test_kanal_nachfuellen import einzug_laufen

    svc, _ = ha
    sitzungen, _pfad, aid, _gid = datei
    t1 = TAUSCH - timedelta(days=2)
    neu_mid = _neuer_sensor(svc, "sensor.einsp_neu", t1)
    await nachfuellen_spiegel(sitzungen, aid, jetzt=TAUSCH, ha_svc=svc)
    await _zuordnung(sitzungen, aid, einspeisung="sensor.einsp_neu")
    await _stundenlauf(sitzungen, aid, svc, STUNDENLAUF)
    await nachfuellen_anlage(sitzungen, aid, jetzt=STUNDENLAUF, ha_svc=svc, nur_vorhandene=True)
    laeufe = await einzug_laufen(sitzungen, svc, monkeypatch, tmp_path)
    assert [(z["status"], z["fuellen"]["anlass"], z["fuellen"]["t1"]) for z in laeufe] == [("fertig", "stundenlauf", _ts(t1))]
    k = await _kanal(sitzungen, aid, EINSP)
    assert [(q.familie, q.statistic_id, q.gueltig_ab) for q in await _quellen(sitzungen, k.id)] == [
        ("eingefroren", "eingefroren:sensor.einsp", _ts(ZEIT)), ("spiegel", "sensor.einsp_neu", _ts(t1))]
    assert await _wechsel_zeilen(sitzungen, aid) == 1
    assert await _vor_t(sitzungen, k.id, _ts(t1)) == 18 * 24 - 48
    return svc, sitzungen, aid, k, _ts(t1), neu_mid


async def _tausch_und_verwerfen(ha, datei, monkeypatch, tmp_path) -> tuple:
    """``tausch_mit_einzug``, dann «Werte vor dem Sensorbeginn verwerfen» = «Behaltene Werte löschen» an ``t`` = T1 (L8): die
    384 Zeilen vor T1 weg, Platzhalter, keine Zeile «Quelle gewechselt». Returns ``(svc, sitzungen, aid, kanal, t,
    zeilen_vor_t_vorher, neu_mid)``."""
    svc, sitzungen, aid, k, t, neu_mid = await tausch_mit_einzug(ha, datei, monkeypatch, tmp_path)
    vorher = await _vor_t(sitzungen, k.id, t)
    erg = await _verwerfen(sitzungen, aid, EINSP, t)
    await _laeufe_abwarten()
    assert erg.get("wechsel_geloescht") == 1                # nur «Behaltene Werte löschen» nennt gelöschte Wechsel
    assert erg["kanalzeilen_geloescht"] == vorher and await _vor_t(sitzungen, k.id, t) == 0
    assert [(q.statistic_id, q.gueltig_ab, q.verworfen_ts is not None) for q in await _quellen(sitzungen, k.id)] == [
        (None, _ts(ZEIT), True), ("sensor.einsp_neu", t, False)]
    assert await _wechsel_zeilen(sitzungen, aid) == 0
    return svc, sitzungen, aid, k, t, vorher, neu_mid


async def test_a_startlauf_fuellt_nichts_vor_t(ha, datei, monkeypatch, tmp_path):
    """Nach «Behaltene Werte löschen»: HA führt ``sensor.einsp_neu`` nicht vor T1, die Stände vor T1 sind weg — der Startlauf
    füllt nichts vor ``t``, mit und ohne Marke, und legt keinen neuen Einzug an (die erste Quelle nach dem Platzhalter ist der
    zugeordnete Sensor; bis «Ein Sensor je Feld» stand dort der Grund ``vorgeschichte_andere_quelle``)."""
    svc, sitzungen, aid, k, t, vorher, neu_mid = await _tausch_und_verwerfen(ha, datei, monkeypatch, tmp_path)
    await nachfuellen_anlage(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    assert await _vor_t(sitzungen, k.id, t) == 0
    await _marke_weg(sitzungen, k.id)                       # schärfste Lage: keine Marke
    erg = await nachfuellen_anlage(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    assert "einzug" not in erg.uebersprungen and not await _einzug_offen(sitzungen, aid)
    assert await _vor_t(sitzungen, k.id, t) == 0


async def test_c_konsistenzlauf_laedt_nichts_vor_t_neu(ha, datei, monkeypatch, tmp_path):
    svc, sitzungen, aid, k, t, vorher, neu_mid = await _tausch_und_verwerfen(ha, datei, monkeypatch, tmp_path)
    _verschiebe(svc, 1, _ts(ZEIT + timedelta(days=5)), -50.0)          # Korrektur im ALTEN Abschnitt (vor t)
    _verschiebe(svc, neu_mid, _ts(TAUSCH + timedelta(days=1)), +7.0)    # Korrektur im neuen Abschnitt (nach t)
    erg = await konsistenz_anlage(sitzungen, aid, ha_svc=svc)
    assert erg.fehler == 0
    assert any(x["key"] == EINSP and x["ab_ts"] >= t for x in erg.korrigiert)      # der Lauf hat gearbeitet …
    assert await _vor_t(sitzungen, k.id, t) == 0                                  # … aber nicht vor t


async def test_d_stundenlauf_schreibt_nichts_vor_t(ha, datei, monkeypatch, tmp_path):
    svc, sitzungen, aid, k, t, vorher, neu_mid = await _tausch_und_verwerfen(ha, datei, monkeypatch, tmp_path)
    monkeypatch.setattr("backend.services.ha_statistics_service.get_ha_statistics_service", lambda: svc)
    async with sitzungen() as s:
        a = (await s.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        n = await schreibe_kanaele_im_stundenlauf(s, a, JETZT.replace(minute=0))
    assert n is not None and n > 0
    assert await _vor_t(sitzungen, k.id, t) == 0
    assert not await _einzug_offen(sitzungen, aid)


async def test_b_staende_nachfuellen_fuellt_nichts_vor_t(ha, datei):
    """Netzbezug wechselt vom HA-Sensor auf MQTT (keine HA-Entity mehr): Stundenstände in ``sensor_snapshots`` reichen
    über den ganzen Zeitraum — vor ``t`` lagen sie dem alten Sensor gegenüber."""
    svc, _ = ha
    sitzungen, _pfad, aid, _gid = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=TAUSCH, ha_svc=svc)
    await _zuordnung(sitzungen, aid, netzbezug=None)
    mqtt = _sensor_key_to_mqtt_key(NETZ)
    k = await _kanal(sitzungen, aid, NETZ)
    async with sitzungen() as s:
        s.add(KanalQuelle(kanal_id=k.id, gueltig_ab=_ts(TAUSCH), familie=FAMILIE_MITSCHRIFT, statistic_id=mqtt,
                          offset=0.0))
        await s.execute(insert(KanalStatistik), [
            {"kanal_id": k.id, "start_ts": _ts(TAUSCH) + h * 3600, "sum": 1000.0 + h, "state": 5000.0 + h,
             "familie": FAMILIE_MITSCHRIFT} for h in range(48)])
        await s.execute(insert(SensorSnapshot), [
            {"anlage_id": aid, "sensor_key": NETZ, "zeitpunkt": ZEIT + timedelta(hours=h), "wert_kwh": 4000.0 + h,
             "quelle": "mqtt_inbound"} for h in range(1, 22 * 24)])
    t = _ts(TAUSCH)
    await _verwerfen(sitzungen, aid, NETZ, t)
    assert await _vor_t(sitzungen, k.id, t) == 0
    erg = await nachfuellen_eigene_summe(sitzungen, aid, jetzt=JETZT)
    assert await _vor_t(sitzungen, k.id, t) == 0
    await _marke_weg(sitzungen, k.id)
    erg = await nachfuellen_eigene_summe(sitzungen, aid, jetzt=JETZT)
    assert erg.uebersprungen.get("vorgeschichte_andere_quelle") == 1
    assert await _vor_t(sitzungen, k.id, t) == 0


async def test_rueckkehr_zum_alten_sensor_a_gilt_ab_dem_beginn_seiner_statistik(ha, datei, monkeypatch, tmp_path):
    """A → B, «Behaltene Werte löschen», dann wieder A zugeordnet (Konzept §6 Nr. 9: «die Statistik von A gilt ab ihrem Beginn
    durchgehend und ersetzt die Zeit von B»). Der Anstoß des Nachfüllens legt den Einzug von A an; T1 = HAs erste Stunde von A = ``ZEIT``,
    vor ihr hat eedc nichts (keine Kanalzeile, kein Stand) ⇒ keine Zeile, keine Marke; der Kanal trägt A ab ``ZEIT`` wörtlich
    (eine Quelle, Versatz 0, 40 × 24 − 48 = 912 Zeilen) — auch die 384 Stunden vor ``t``, die die Werkbank gelöscht hatte.
    Bis «Ein Sensor je Feld» hielt die Probe das Gegenteil fest (H-2 gesperrt: drei Quellen A, B, A, die Zeit vor ``t`` leer)."""
    from backend.tests.test_kanal_nachfuellen import einzug_laufen

    svc, sitzungen, aid, k, t, vorher, neu_mid = await _tausch_und_verwerfen(ha, datei, monkeypatch, tmp_path)
    await _zuordnung(sitzungen, aid, einspeisung="sensor.einsp")
    # Stundenlauf und Anstoß des Nachfüllens wie nach jedem Stundenlauf. Der Kanal reicht nach dem ersten Einzug bis zur
    # letzten Stunde der Fixture (der Lauf liest bis zur Wanduhr) — der Stundenlauf hat für A keine neue Zeile, der Anstoß
    # findet als erste Quelle B und legt den Einzug an (Grund ``einzug``).
    await _stundenlauf(sitzungen, aid, svc, JETZT.replace(minute=0))
    anstoss = await nachfuellen_anlage(sitzungen, aid, jetzt=JETZT, ha_svc=svc, nur_vorhandene=True)
    assert anstoss.uebersprungen.get("einzug") == 1 and await _einzug_offen(sitzungen, aid)
    laeufe = [z for z in await einzug_laufen(sitzungen, svc, monkeypatch, tmp_path) if z["fuellen"]["t1"] == _ts(ZEIT)]
    assert [(z["status"], z["fuellen"]["anlass"], z["fuellen"].get("zeile")) for z in laeufe] == [
        ("fertig", "nachfuellen", None)]
    assert [(q.familie, q.statistic_id, q.gueltig_ab, q.offset, q.verworfen_ts)
            for q in await _quellen(sitzungen, k.id)] == [("spiegel", "sensor.einsp", _ts(ZEIT), 0.0, None)]
    assert await _wechsel_zeilen(sitzungen, aid) == 0
    await nachfuellen_anlage(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    assert await _vor_t(sitzungen, k.id, t) == vorher == 384     # A trägt die Zeit vor t wieder, wie Home Assistant
    async with sitzungen() as s:
        assert int((await s.execute(select(func.count()).select_from(KanalStatistik).where(
            KanalStatistik.kanal_id == k.id))).scalar_one()) == 912
