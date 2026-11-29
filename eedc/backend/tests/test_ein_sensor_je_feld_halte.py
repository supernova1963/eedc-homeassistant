"""«Ein Sensor je Feld» (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Abschnitt 1, «Entscheide des Masters nach
Teil 1b») — Proben mit Sprengsatz für die Halte H1, H2 und H11, deren Soll schon in den Proben der Welten steht
(``test_sensorwechsel_u2a2_proben.py``, ``test_sensorwechsel_wegb_k_proben.py``); hier je Halt die Lage, das Soll und der
Sprengsatz, der den gebauten Entscheid zurücknimmt.

**H1** — Umstellung in der Stunde T1 (07:40, Lab ``LabEinzug``): die Zeile der Route hat dasselbe ``ab_ts`` wie die Zeile des
Einzugs (08:00) und wird aufgehoben, nicht eingefroren. Soll: jede Sicht = Lab-Soll (Stunde 0,7, Tag 14,7, Reihen-Slot 0,7).
Sprengsatz: eine Zeile mit gleichem ``ab_ts`` zählt wie vor H1 als frühere (eingefroren, ohne Rand) ⇒ zwei gültige Zeilen
an derselben Naht, die Reihe teilt dort (gemessen vor H1: Reihen-Slot 0,0, Reihen-Tag 14,5).

**H2** — Umstellung in der Stunde nach der fehlenden Frühjahrsstunde (T1 = 29.03. 03:00): um T1 steht kein gespeicherter Stand.
Soll: der Rand der Zeile ist der letzte gespeicherte Wert vor T1 (der Kanalwert vor T1), jede Sicht = Lab-Soll. Sprengsatz:
der Rand nur aus dem Stand genau um T1 (``einzug._rand_alt`` ohne Rückfall) ⇒ Zeile ohne Rand, die Reihe teilt.

**H11** — R2 (Welt WEGB-K): «Bisherige Werte bleiben» am PV-Feld, dessen HA-Statistik am 26.10. 19:00 beginnt. Soll: der erste
Tag der behaltenen Statistik (26.10.) zeigt nach dem Einzug PV 3,0 und Kontroll-PV 10,0 wie davor, die Monatssicht 39,4 /
160,0, kein Tag ohne Kanal-Deckung; die Marke trägt ``beginn`` = ``eingefroren:sensor.alt``. Sprengsatz: ``beginn`` aus der
Marke entfernt ⇒ der 26.10. verliert die Kanal-Deckung (PV «—»).

**Zur Kenntnis (5)** — zwei Einzüge nebeneinander (Preset stellt zwei Felder zugleich um) an einer Datei-DB mit getrennten
Verbindungen: beide Läufe fertig, je Feld Quellen, Zeile und Kanal ab T1 nach der Regel.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_proben.py, test_ein_sensor_je_feld_feldarten.py, test_ein_sensor_je_feld_lagen.py.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, text

import backend.tests.test_sensorwechsel_u2a2_proben as U
import backend.tests.test_sensorwechsel_wegb_k_proben as K
from backend.tests import test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_kanal_nachfuellen import datei, ha  # noqa: F401 — Fixtures (Datei-DB, HA-Attrappe)
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401 — Fixture


# ── H1 / H2: Lab-Welt der Umstellung ────────────────────────────────────────────────────────────────────────────────

async def _lab(db, monkeypatch, t1: datetime, umstellung: datetime):
    lab = U.LabEinzug(t1)
    w = await U._welt(db, monkeypatch, lab)
    await U.betrieb(w, monkeypatch, datetime.fromtimestamp(lab.e1 - 30 * U.STUNDE), U.ende(umstellung, t1), umstellung)
    return w, lab


async def _zeilen(db) -> list:
    from backend.models.zuordnung_wechsel import ZuordnungWechsel

    U.zw.vergiss(db)
    return list((await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == U.KEY)
                                  .order_by(ZuordnungWechsel.id))).scalars().all())


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_gleiche_zeile_eingefroren"])
async def test_h1_zeile_mit_gleichem_ab_ts_wird_aufgehoben(db, monkeypatch, sprengsatz):
    from backend.models.zuordnung_wechsel import ZuordnungWechsel as ZW
    from backend.services.zuordnung_wechsel import einzug

    if sprengsatz:                 # wie vor H1: eine Zeile mit gleichem ``ab_ts`` zählt als frühere (eingefroren, ohne Rand)
        echt = einzug._zeile

        async def _wie_vorher(db_, anlage_id, key, t1, *a, **k):
            ab = datetime.fromtimestamp(t1) + timedelta(hours=1)
            gleich = (await db_.execute(select(ZW).where(ZW.anlage_id == anlage_id, ZW.sensor_key == key, ZW.ab_ts == ab,
                                                         ZW.aufgehoben_durch.is_(None)))).scalars().all()
            for r in gleich:
                r.ab_ts = ab - timedelta(seconds=1)
            await db_.flush()
            erg = await echt(db_, anlage_id, key, t1, *a, **k)
            for r in gleich:
                r.ab_ts = ab
            return erg
        monkeypatch.setattr(einzug, "_zeile", _wie_vorher)
    w, lab = await _lab(db, monkeypatch, U.T1, U.UMSTELLUNG["voll_0800"])   # Abschnitt 3 (H3): 07:40 wird abgelehnt
    zeilen = await _zeilen(db)
    gueltig = [(z.ab_ts, z.vorher["art"], z.stand_alt_ende is not None) for z in zeilen if z.aufgehoben_durch is None]
    ist, soll = await U.sichten(w), U.soll(w)
    if sprengsatz:
        assert sorted(gueltig) == [(lab.ab_ts, "eingefroren", False), (lab.ab_ts, "eingefroren", True)]
        assert U._vergleich(ist, soll) != {}, (ist, soll)
        return
    assert gueltig == [(lab.ab_ts, "eingefroren", True)]
    assert [z.aufgehoben_durch for z in zeilen if z.aufgehoben_durch is not None] == [z.id for z in zeilen
                                                                                     if z.aufgehoben_durch is None]
    assert U._vergleich(ist, soll) == {}, (ist, soll)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_rand_nur_genau_um_t1"])
async def test_h2_rand_aus_dem_letzten_gespeicherten_wert_vor_t1(db, monkeypatch, sprengsatz):
    from backend.services.zuordnung_wechsel import einzug

    if sprengsatz:
        echt = einzug._rand_alt

        async def _nur_genau(db_, anlage_id, key, t1, _wert_vor_t1):
            return await echt(db_, anlage_id, key, t1, None) if await _stand_um(db_, anlage_id, key, t1) else None
        monkeypatch.setattr(einzug, "_rand_alt", _nur_genau)
    t1 = U.ZEITEN["fruehjahr_fehlt"]
    lab = U.LabEinzug(t1)
    w, lab = await _lab(db, monkeypatch, t1, datetime.fromtimestamp(lab.e1 + 100 * 60))   # Abschnitt 3 (H3): +0:40 abgelehnt
    zeile = [z for z in await _zeilen(db) if z.aufgehoben_durch is None]
    assert len(zeile) == 1 and zeile[0].ab_ts == lab.ab_ts
    um_t1 = await _stand_um(db, w.a.id, U.KEY, lab.e1)
    ist, soll = await U.sichten(w), U.soll(w)
    lage = um_t1 is None              # Berlin: die Stunde 02:00 fehlt — um T1 steht kein Stand (UTC, Auckland: steht einer)
    if sprengsatz:
        assert (zeile[0].stand_alt_ende is None, U._vergleich(ist, soll) != {}) == (lage, lage), (ist, soll)
        return
    assert zeile[0].stand_alt_ende == pytest.approx(lab.alt[lab.g - U.STUNDE][1])       # der Kanalwert vor T1
    assert U._vergleich(ist, soll) == {}, (ist, soll)


async def _stand_um(db, anlage_id: int, key: str, t1: int):
    r = (await db.execute(text("select wert_kwh from sensor_snapshots where anlage_id = :a and sensor_key = :k and "
                               "substr(zeitpunkt, 1, 16) = :z"),
                          {"a": anlage_id, "k": key, "z": datetime.fromtimestamp(t1).isoformat(sep=" ")[:16]})).scalar()
    return r


# ── H11: der erste Tag der behaltenen Statistik ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_marke_ohne_beginn"])
async def test_h11_erster_tag_der_behaltenen_statistik_bleibt(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    w = await K._welt(db, monkeypatch, neu_ab=datetime(2026, 10, 28, 8))
    t = datetime(2026, 10, 28, 12, 20)
    await P.betrieb_bis(w, P.START, t.replace(minute=0))
    P.UHR.stelle(t - timedelta(minutes=2))
    vor = {f: await K._erster_tag(w, f) for f in ("pv", "pvk")}
    assert {f: x["tag"] for f, x in vor.items()} == {"pv": 3.0, "pvk": 10.0}
    await K._wechsel(w, t, "fortsetzung", quelle="ha_app", entity_id=P.NEU)
    ende = datetime(2026, 10, 30, 3)
    await P.betrieb_bis(w, t.replace(minute=0) + timedelta(hours=1), ende)
    P.UHR.stelle(ende + timedelta(minutes=20))
    beginn = (await w.db.execute(text("select json_extract(m.ergebnis, '$.beginn') from kanal_nachfuellung m join kanal k on "
                                      "k.id = m.kanal_id where k.key = :k"), {"k": K.KEY})).scalar()
    await w.db.rollback()
    assert beginn == "eingefroren:" + P.ALT
    if sprengsatz:
        await w.db.execute(text("update kanal_nachfuellung set ergebnis = json_remove(ergebnis, '$.beginn') where kanal_id = "
                                "(select id from kanal where key = :k)"), {"k": K.KEY})
        await w.db.commit()
        P.frisch(w)
    nach = {f: await K._erster_tag(w, f) for f in ("pv", "pvk")}
    deckung = await P.kanal_deckung(w, K.BEGINN, date(2026, 10, 29))
    if sprengsatz:
        assert nach["pv"]["tag"] is None and K.BEGINN in deckung
        return
    assert {f: x["tag"] for f, x in nach.items()} == {"pv": 3.0, "pvk": 10.0}
    assert (nach["pv"]["monat"][0], nach["pvk"]["monat"][0]) == (39.4, 160.0)
    assert deckung == []


# ── Zur Kenntnis (5): zwei Einzüge nebeneinander, getrennte Verbindungen ───────────────────────────────────────────────

async def test_zwei_einzuege_nebeneinander_mit_getrennten_verbindungen(ha, datei, monkeypatch, tmp_path):  # noqa: F811
    """Ein Preset stellt mehrere Felder zugleich um; der Stundenlauf legt je Feld einen Einzug an, ``offene_anstossen`` startet
    beide als Hintergrund-Läufe nebeneinander (Datei-DB, je Sitzung eine Verbindung, wie in eedc). Soll: beide Läufe
    ``fertig`` ohne Fehler; je Feld die Quellen ``eingefroren:<alt>`` → ``<neu>`` ab seinem T1, eine Zeile «Quelle gewechselt»
    (``ab_ts`` = T1 + 1 h), im Kanal ab T1 je Stunde der Zuwachs des neuen Sensors (2,0) ohne Sprung an T1."""
    import backend.models.mqtt_gateway_mapping  # noqa: F401 — der Einzug liest die Zuordnung samt Gateway
    from backend.core.database import Base
    from backend.services.kanal.nachfuellen import nachfuellen_spiegel
    from backend.services.zuordnung_wechsel import einzug, korrektur_lauf
    from backend.tests import test_werkbank_verwerfen_kommt_nicht_zurueck as W

    svc, _ = ha
    sitzungen, _pfad, aid, _gid = datei
    t1 = {W.EINSP: W.TAUSCH - timedelta(days=2), W.NETZ: W.TAUSCH - timedelta(days=2, hours=-5)}
    neu = {W.EINSP: "sensor.einsp_neu", W.NETZ: "sensor.netz_neu"}
    for key, sid in neu.items():
        W._neuer_sensor(svc, sid, t1[key])
    monkeypatch.setattr("backend.services.ha_statistics_service.get_ha_statistics_service", lambda: svc)
    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: tmp_path / "sicherung-sensoruebernahme")
    async with sitzungen() as s:
        await s.run_sync(lambda ss: Base.metadata.create_all(ss.connection()))
    await nachfuellen_spiegel(sitzungen, aid, jetzt=W.TAUSCH, ha_svc=svc)
    await W._zuordnung(sitzungen, aid, einspeisung=neu[W.EINSP], netzbezug=neu[W.NETZ])
    await W._stundenlauf(sitzungen, aid, svc, W.STUNDENLAUF)
    gestartet = await korrektur_lauf.offene_anstossen(sitzungen=sitzungen)
    assert len(gestartet) == 2
    aufgaben = [korrektur_lauf._AUFGABEN[x] for x in gestartet]
    await asyncio.gather(*aufgaben)
    async with sitzungen() as s:
        zustaende = [z for z in (await s.execute(text("select value from settings where key like 'korrektur_lauf:%'")))
                     .scalars().all()]
    zustaende = [z if isinstance(z, dict) else json.loads(z) for z in zustaende]
    assert sorted((z["fuellen"]["key"], z["status"], z.get("fehler") or []) for z in zustaende) == [
        (W.EINSP, "fertig", []), (W.NETZ, "fertig", [])]
    for key, sid in neu.items():
        e1 = int(t1[key].timestamp())
        async with sitzungen() as s:
            quellen = (await s.execute(text("select q.familie, q.statistic_id, q.gueltig_ab from kanal_quelle q join kanal k on "
                                            "k.id = q.kanal_id where k.key = :k and k.anlage_id = :a order by q.gueltig_ab"),
                                       {"k": key, "a": aid})).all()
            zeilen = (await s.execute(text("select ab_ts from zuordnung_wechsel where sensor_key = :k and aufgehoben_durch is null"),
                                      {"k": key})).scalars().all()
            werte = dict((await s.execute(text(
                "select s.start_ts, s.sum + (select q.offset from kanal_quelle q where q.kanal_id = s.kanal_id and q.gueltig_ab "
                "<= s.start_ts order by q.gueltig_ab desc limit 1) from kanal_statistik s join kanal k on k.id = s.kanal_id "
                "where k.key = :k and k.anlage_id = :a and s.start_ts >= :v and s.start_ts < :b"),
                {"k": key, "a": aid, "v": e1 - 3600, "b": e1 + 5 * 3600})).all())
        assert [(f, q, g) for f, q, g in quellen][-1] == ("spiegel", sid, e1), (key, quellen)
        assert all(f == "eingefroren" and q.startswith("eingefroren:") for f, q, _g in quellen[:-1]), (key, quellen)
        assert [str(z)[:16] for z in zeilen] == [(t1[key] + timedelta(hours=1)).isoformat(sep=" ")[:16]], key
        assert [round(werte[e1 + k * 3600] - werte[e1 + (k - 1) * 3600], 6) for k in range(5)] == [2.0] * 5, (key, werte)
