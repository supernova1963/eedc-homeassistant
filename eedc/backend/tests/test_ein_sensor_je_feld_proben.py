"""«Ein Sensor je Feld» (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Abschnitt 1) — Proben mit Sprengsatz.

**Welt** (die Messwelt von Abschnitt 0, `test_eef_welt.py`, hier ohne Abhängigkeit außerhalb des Repos): Wallbox
``inv:2:ladung_kwh`` mit ``sensor.wb`` (früherer Sensor, 1,32 kWh/h, Statistik ab 30.09. 19:00) und ``sensor.wb_neu``
(zugeordnet nach dem Wechsel, 1 100 Wh/h, Statistik ab **T1 = 29.10. 10:00**), Wärmepumpe ``sensor.wp`` 0,8 kWh/h. Art
``kanal``: dazu PV (0,6), Netzbezug (0,9), Einspeisung (0,45) ⇒ Kanal-Tage. Art ``bestand``: ohne Bilanz-Felder ⇒ Bestandstage
(die Sicht liest die Tageszeile). Betrieb ab 27.10. mit Stunden- und Nachtläufen, Monatsabschluss Oktober, Wechsel am 01.11.
10:20 über die **Feld-Route «Bisherige Werte bleiben»** — sie legt den Einzug an (``zuordnung_wechsel/einzug.py``), der Lauf
läuft nach dem Commit. Danach berichtigt Home Assistant den FRÜHEREN Sensor (+5 kWh ab 28.10. 12:00): wer ihn liest, zeigt am
28.10. 36,68 statt 31,68.

**Soll** (gemessen in Abschnitt 0, Bericht Teil 0, 0.2): behaltener Wert 31,68 an Tagen vor T1, Tag von T1 Tageszeile 28,82
(11 × 1,32 + 13 × 1,1), Kanal-Tag 28,6; andere Felder auf dem HA-Weg.

Die Datei liest keine Wanduhr (stehende Uhr) und hat keine Zeitumstellung im Zeitraum der Welt.

Schwesterdateien: test_ein_sensor_je_feld_feldarten.py (Feldarten), test_ein_sensor_je_feld_lagen.py (Lagen).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

WB, WB_NEU, WP, NB, ES, PV = "sensor.wb", "sensor.wb_neu", "sensor.wp", "sensor.netz_bezug", "sensor.netz_einsp", P.ALT
T1 = datetime(2026, 10, 29, 10)
WECHSEL = datetime(2026, 11, 1, 10, 20)
ENDE = datetime(2026, 11, 3, 3)
JETZT = ENDE + timedelta(minutes=20)
KEY, FID = "inv:2:ladung_kwh", "inv_energy_2_ladung_kwh"
HIST = P.ep(datetime(2026, 9, 30, 19))
D27, D28, D29, D30 = date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30)
TABS = ("tages_zusammenfassung", "tages_energie_profil", "sensor_snapshots", "kanal_statistik", "kanal_quelle",
        "kanal_nachfuellung", "settings", "zuordnung_wechsel")


async def _ohne_boerse(*_a, **_k):
    return None


WB_A = "sensor.wb_a"


async def welt(db, monkeypatch, art: str, tmp_path, *, t1: datetime = T1, frueher: bool = False):
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.models.investition import Investition
    from backend.services.zuordnung_wechsel import einzug

    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: tmp_path / "sicherung-sensoruebernahme")
    serien = {WB: (HIST, lambda _e: 1.32), WB_NEU: (P.ep(t1), lambda _e: 1100.0), WP: (HIST, lambda _e: 0.8)}
    if frueher:
        serien[WB_A] = (HIST, lambda _e: 2.0)
    if art == "kanal":
        serien.update({PV: (HIST, lambda _e: 0.6), NB: (HIST, lambda _e: 0.9), ES: (HIST, lambda _e: 0.45)})
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": WB, **({"pv": PV} if art == "kanal" else {})}, mqtt=False)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[WB_NEU]})
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WP}}}
    if art == "kanal":
        a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": NB}
        a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": ES}
    flag_modified(a, "sensor_mapping")
    if frueher:                 # eine frühere verzeichnete Zeile A → B (28.10. 12:00) vor dem Wechsel B → C
        from backend.models.zuordnung_wechsel import ZuordnungWechsel
        db.add(ZuordnungWechsel(anlage_id=w.a.id, sensor_key=KEY, erklaert_ts=datetime(2026, 10, 28, 11, 30),
                                ab_ts=datetime(2026, 10, 28, 12), vorher={"art": "ha", "entity_id": WB_A},
                                nachher={"art": "ha", "entity_id": WB}, grund="fortsetzung", herkunft="wechsel"))
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    P.UHR.stelle(datetime(2026, 11, 1, 10, 15))
    await P.monatsabschluss_oktober(w)
    P.UHR.stelle(WECHSEL)
    w.ha_bis(P.ep(WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    w.route = await set_feld_quelle(w.a.id, FID, QuelleSetRequest(quelle="ha_app", entity_id=WB_NEU, grund="fortsetzung"),
                                    w.db)
    await P.laeufe()
    P.frisch(w)
    await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(JETZT)
    with w.svc._engine.begin() as c:       # HA berichtigt den FRÜHEREN Sensor (wer ihn liest, zeigt 36,68)
        c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[WB], "t": P.ep(datetime(2026, 10, 28, 12))})
    for t in TABS:
        await w.db.execute(text(f"drop table if exists _bak_{t}"))
        await w.db.execute(text(f"create table _bak_{t} as select * from {t}"))
    await w.db.commit()
    return w


def ohne_sperre_h20(monkeypatch) -> None:
    """Teil 2f: seit H20 hält die letzte Sperre am Schreibpunkt (``eingefroren.sperre_vor_t1``) jeden gespeicherten Tageswert
    vor T1 — ein Sprengsatz, der nur eine frühe Prüfung zurücknimmt, würde dort gefangen (gemessen: der Wert bleibt). Der
    Sprengsatz nimmt die Sperre deshalb mit zurück, damit die Probe ihren eigenen Mechanismus trifft."""
    import backend.services.snapshot.eingefroren as EF

    async def _keine(*_a, **_k):
        return {}, {}
    monkeypatch.setattr(EF, "_gesperrte_felder", _keine)


async def zurueck(w):
    from backend.services.kanal import merken

    for t in TABS:
        await w.db.execute(text(f"delete from {t}"))
        await w.db.execute(text(f"insert into {t} select * from _bak_{t}"))
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    P.UHR.stelle(JETZT)


async def tageszeile(w, d: date) -> dict:
    import json

    r = (await w.db.execute(text("select komponenten_kwh, source_provenance from tages_zusammenfassung where anlage_id=:a and "
                                 "datum=:d"), {"a": w.a.id, "d": d.isoformat()})).one_or_none()
    await w.db.rollback()
    if r is None:
        return {}
    k = (json.loads(r[0]) if isinstance(r[0], str) else r[0]) or {}
    return {kk: P.r3(v) for kk, v in k.items()}


async def sicht(w, d: date) -> dict:
    from backend.services.energie_profil.kanal_stunden import KOMPONENTEN_GRUPPEN, komponenten_der_tage
    from backend.services.kanal import merken

    merken.invalidiere(w.a.id)
    P.frisch(w)
    k = (await komponenten_der_tage(w.db, w.a.id, d, d, gruppen=KOMPONENTEN_GRUPPEN)).get(d) or {}
    await w.db.rollback()
    return {x: P.r3(y) for x, y in k.items()}


async def werkbank(w, op: str, params: dict):
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType(op), params=params), w.db)
        r = await execute(p.plan_id, w.db)
        await w.db.commit()
    except Exception as e:  # noqa: BLE001 — die Probe liest den Satz
        await w.db.rollback()
        return {"fehler": str(e)}
    await P.laeufe()
    P.frisch(w)
    return dict(r.operation_summary or {})


async def nachtlauf(w, d: date):
    await P.aggregiere(w, JETZT, d)
    P.UHR.stelle(JETZT)


@pytest.mark.parametrize("art", ["bestand", "kanal"])
async def test_einzug_ueber_die_route(db, monkeypatch, stehende_uhr, art, tmp_path):  # noqa: F811
    """Die Route «bleiben» legt den Einzug an; er setzt EINE Zeile (Art «eingefroren», ``ab_ts`` = T1 + 1 h, Rand), die
    Kanal-Marke und den Kanal ab T1; die Sicherung liegt im Datenverzeichnis."""
    w = await welt(db, monkeypatch, art, tmp_path)
    zeilen = (await w.db.execute(text("select ab_ts, json_extract(vorher,'$.art'), aufgehoben_durch, ansatz, stand_alt_ende, "
                                      "stand_neu_null from zuordnung_wechsel where sensor_key=:k order by id"), {"k": KEY})).all()
    quellen = (await w.db.execute(text("select q.gueltig_ab, q.familie, q.statistic_id from kanal_quelle q join kanal k on "
                                       "k.id=q.kanal_id where k.key=:k order by q.gueltig_ab"), {"k": KEY})).all()
    gueltig = [z for z in zeilen if z[2] is None]
    assert len(gueltig) == 1 and gueltig[0][1] == "eingefroren" and str(gueltig[0][0])[:16] == "2026-10-29 11:00"
    assert gueltig[0][3] == "schnitt" and gueltig[0][4] is not None and gueltig[0][5] == 0.0
    assert [(q[1], q[2]) for q in quellen] == [("eingefroren", "eingefroren:" + WB), ("spiegel", WB_NEU)]
    assert datetime.fromtimestamp(quellen[1][0]) == T1
    assert list((tmp_path / "sicherung-sensoruebernahme").glob("*.zip"))
    assert (await sicht(w, D28)).get("wallbox_2") == 31.68
    assert (await sicht(w, D29)).get("wallbox_2") == (28.82 if art == "bestand" else 28.6)


# ── §8 Nr. 1: behaltener Wert nach jedem Neu-Aufbau, andere Felder auf dem HA-Weg ─────────────────────────────────────

async def _laeufe_vor_t1(w) -> dict:
    out = {}
    for titel, fn in (("nachtlauf", lambda: nachtlauf(w, D28)),
                      ("tag_neu", lambda: werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})),
                      ("bereich", lambda: werkbank(w, "reaggregate_range", {"von": "2026-10-27", "bis": "2026-10-28"}))):
        await zurueck(w)
        await fn()
        out[titel] = ((await sicht(w, D27)).get("wallbox_2"), (await sicht(w, D28)).get("wallbox_2"),
                      (await tageszeile(w, D28)).get("waermepumpe_4"))
    return out


@pytest.mark.parametrize("art", ["bestand", "kanal"])
async def test_p1_behaltener_wert_bleibt(db, monkeypatch, stehende_uhr, art, tmp_path):  # noqa: F811
    """Sprengsatz: die Zeile nennt als Quelle davor wieder den früheren HA-Sensor ⇒ der Tagesweg liest ihn ⇒ 36,68."""
    w = await welt(db, monkeypatch, art, tmp_path)
    erg = await _laeufe_vor_t1(w)
    for titel, (d27, d28, wp) in erg.items():
        assert (d27, d28) == (31.68, 31.68), (titel, erg)
        if art == "bestand":
            assert wp == 19.2, (titel, erg)
    if art == "bestand":
        await zurueck(w)
        await nachtlauf(w, D28)
        r = (await w.db.execute(text("select source_provenance from tages_zusammenfassung where anlage_id=:a and datum=:d"),
                                {"a": w.a.id, "d": D28.isoformat()})).scalar_one()
        await w.db.rollback()
        assert "external:ha_statistics" in str(r)           # HA-Weg, nicht der Snapshot-Pfad
        # Sprengsatz
        await w.db.execute(text("update _bak_zuordnung_wechsel set vorher=:v where sensor_key=:k and aufgehoben_durch is null"),
                           {"v": '{"art": "ha", "entity_id": "sensor.wb"}', "k": KEY})
        await w.db.commit()
        await zurueck(w)
        await nachtlauf(w, D28)
        assert (await tageszeile(w, D28)).get("wallbox_2") == 36.68


# ── §8 Nr. 2: Kanal-Tag unter HA-Berichtigung, Konsistenzlauf und «Aus Home Assistant neu übernehmen» ────────────────────

async def test_p2_kanal_marke_haelt(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Sprengsatz: die Kanal-Quelle vor T1 ist wieder eine Spiegel-Quelle ⇒ der Abgleich holt den berichtigten Sensor ⇒ 36,68."""
    from backend.services.kanal.konsistenz import konsistenz_anlage

    w = await welt(db, monkeypatch, "kanal", tmp_path)
    for sprengsatz in (False, True):
        if sprengsatz:
            await w.db.execute(text("update _bak_kanal_quelle set familie='spiegel', statistic_id=:s where familie='eingefroren'"),
                               {"s": WB})
            await w.db.commit()
        await zurueck(w)
        await konsistenz_anlage(w.sitzungen, w.a.id, ha_svc=w.svc)
        P.frisch(w)
        nach_konsistenz = (await sicht(w, D28)).get("wallbox_2")
        await zurueck(w)
        await werkbank(w, "spiegel_abgleich_tag", {"datum": D28.isoformat()})
        nach_knopf = (await sicht(w, D28)).get("wallbox_2")
        if sprengsatz:
            assert 36.68 in (nach_konsistenz, nach_knopf), (nach_konsistenz, nach_knopf)
        else:
            assert (nach_konsistenz, nach_knopf) == (31.68, 31.68)


# ── §8 Nr. 3: Tag von T1 ─────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("art", ["bestand", "kanal"])
async def test_p3_tag_von_t1(db, monkeypatch, stehende_uhr, art, tmp_path):  # noqa: F811
    """Kanal-Tag 28,6, Tageszeile 28,82 (Fenster 23–23 Uhr), Stunden 11 × 1,32 + 13 × 1,1, ``delta`` 28,6.
    Sprengsatz: Rand der Zeile entfernt ⇒ ``delta`` 27,5."""
    from backend.services.snapshot.reader import delta

    w = await welt(db, monkeypatch, art, tmp_path)
    await zurueck(w)
    await nachtlauf(w, D29)
    soll = 28.82 if art == "bestand" else 28.6
    assert (await sicht(w, D29)).get("wallbox_2") == soll
    if art == "bestand":
        st = (await w.db.execute(text("select stunde, wallbox_kw from tages_energie_profil where anlage_id=:a and datum=:d "
                                      "order by stunde"), {"a": w.a.id, "d": D29.isoformat()})).all()
        await w.db.rollback()
        assert [P.r3(x) for _h, x in st] == [1.32] * 11 + [1.1] * 13
    P.frisch(w)
    assert P.r3(await delta(w.db, w.a.id, KEY, WB_NEU, datetime(2026, 10, 29), datetime(2026, 10, 30))) == 28.6
    await w.db.execute(text("update zuordnung_wechsel set ansatz=null where sensor_key=:k and aufgehoben_durch is null"), {"k": KEY})
    await w.db.commit()
    P.frisch(w)
    assert P.r3(await delta(w.db, w.a.id, KEY, WB_NEU, datetime(2026, 10, 29), datetime(2026, 10, 30))) == 27.5


# ── §8 Nr. 5: Lücken in den Ständen — der Tagesweg liest den Kanal ─────────────────────────────────────────────────────

async def test_p5_staende_luecke_kanal_traegt(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Alle Stände vor 28.10. 12 Uhr gelöscht, 27. und 28.10. neu gebildet ⇒ 31,68 an beiden Tagen (aus dem Kanal).
    Sprengsatz: Kanal-Weg aus (Slots nur aus den Ständen) ⇒ «—» bzw. 14,52."""
    import backend.services.snapshot.eingefroren as EF

    w = await welt(db, monkeypatch, "bestand", tmp_path)
    for sprengsatz in (False, True):
        if sprengsatz:
            async def _leer(*_a, **_k):
                return {}
            monkeypatch.setattr(EF, "kanal_slots", _leer)
            ohne_sperre_h20(monkeypatch)
        await zurueck(w)
        await w.db.execute(text("delete from sensor_snapshots where sensor_key=:k and zeitpunkt < '2026-10-28 12:00'"), {"k": KEY})
        await w.db.commit()
        await nachtlauf(w, D27)
        await nachtlauf(w, D28)
        werte = ((await tageszeile(w, D27)).get("wallbox_2"), (await tageszeile(w, D28)).get("wallbox_2"))
        if sprengsatz:
            assert werte != (31.68, 31.68), werte
        else:
            assert werte == (31.68, 31.68)


# ── Rückhalt (0.3 a): ohne Kanal und ohne Stände bleibt der Tag ────────────────────────────────────────────────────────

async def test_rueckhalt_tag_bleibt(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Kanalzeilen und Stände des Felds vor T1 weg: Nachtlauf, Archiv-Nachzug lassen den 28.10. stehen (31,68, WP 19,2), die
    Werkbank lehnt ab und nennt «Behaltene Werte löschen». Sprengsatz: ohne Rückhalt ⇒ «—»."""
    import backend.services.snapshot.eingefroren as EF

    w = await welt(db, monkeypatch, "bestand", tmp_path)
    for t in ("_bak_kanal_statistik",):
        await w.db.execute(text(f"delete from {t} where start_ts < :t and kanal_id in (select id from kanal where key=:k)"),
                           {"t": P.ep(T1), "k": KEY})
    await w.db.execute(text("delete from _bak_sensor_snapshots where sensor_key=:k and zeitpunkt <= '2026-10-29 10:00:00.000000'"),
                       {"k": KEY})
    await w.db.commit()
    await zurueck(w)
    await nachtlauf(w, D28)
    assert (await tageszeile(w, D28)) == {"waermepumpe_4": 19.2, "wallbox_2": 31.68}
    r = await werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})
    assert "Behaltene Werte" in str(r.get("fehler") or r), r
    assert (await tageszeile(w, D28)).get("wallbox_2") == 31.68

    async def _nie(*_a, **_k):
        return False
    monkeypatch.setattr(EF, "tag_bleibt", _nie)
    ohne_sperre_h20(monkeypatch)
    await zurueck(w)
    await nachtlauf(w, D28)
    assert (await tageszeile(w, D28)).get("wallbox_2") is None


# ── 0.8: ältere Statistik des zugeordneten Sensors in HA ───────────────────────────────────────────────────────────────

async def test_08_aeltere_statistik_versatz_neu(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """HA führt ``sensor.wb_neu`` nachträglich ab 27.10. (Summen neu durchgezählt). Konsistenzlauf und «Aus Home Assistant neu
    übernehmen» 29.10.: der Tag von T1 bleibt 28,6, die Tage danach 26,4, vor T1 31,68. Sprengsatz: Versatz nicht neu ⇒ 92,4
    bzw. «—»."""
    import backend.services.kanal.nachfuellen as NF
    from backend.services.kanal.konsistenz import abgeleitete_nachziehen, konsistenz_anlage

    w = await welt(db, monkeypatch, "kanal", tmp_path)
    m = w.mids[WB_NEU]
    from backend.tests.ha_lts_helfer import STAND_VERSATZ
    with w.svc._engine.begin() as c:
        c.execute(text("delete from statistics where metadata_id=:m"), {"m": m})
        t, s, zeilen = P.ep(datetime(2026, 10, 27)), 0.0, []
        while t <= P.ep(datetime(2026, 11, 3, 2)):
            s += 1100.0
            zeilen.append({"m": m, "t": t, "s": s})
            t += 3600
        c.execute(text(f"insert into statistics (metadata_id, start_ts, state, sum) values (:m, :t, :s + {STAND_VERSATZ}, :s)"), zeilen)
    orig = NF._versatz_neu
    for sprengsatz in (False, True):
        if sprengsatz:
            async def _alt(*_a, **_k):
                return 0.0
            monkeypatch.setattr(NF, "_versatz_neu", _alt)
        await zurueck(w)
        await konsistenz_anlage(w.sitzungen, w.a.id, ha_svc=w.svc)
        await abgeleitete_nachziehen(w.sitzungen, w.a.id, jetzt=JETZT)     # wie der nächste Stundenlauf
        P.frisch(w)
        k = [(await sicht(w, d)).get("wallbox_2") for d in (D28, D29, D30)]
        await zurueck(w)
        await werkbank(w, "spiegel_abgleich_tag", {"datum": D29.isoformat()})
        b = [(await sicht(w, d)).get("wallbox_2") for d in (D28, D29, D30)]
        if sprengsatz:
            assert k != [31.68, 28.6, 26.4] or b != [31.68, 28.6, 26.4], (k, b)
        else:
            assert k == [31.68, 28.6, 26.4] and b == [31.68, 28.6, 26.4], (k, b)
    monkeypatch.setattr(NF, "_versatz_neu", orig)


# ── 0.4: Leistungsverlauf vor dem Beginn der Statistik des zugeordneten Leistungs-Sensors ──────────────────────────────

PW_ALT, PW_NEU, WW_ALT, WW_NEU = "sensor.pv_w_alt", "sensor.pv_w_neu", "sensor.wp_w_alt", "sensor.wp_w_neu"
TAUSCH_L = datetime(2026, 10, 29, 10, 20)


async def _kurve(w, d: date) -> dict[str, list]:
    import json

    rows = (await w.db.execute(text("select stunde, komponenten from tages_energie_profil where anlage_id=:a and datum=:d "
                                    "order by stunde"), {"a": w.a.id, "d": d.isoformat()})).all()
    await w.db.rollback()
    out: dict[str, list] = {}
    for _h, k in rows:
        k = (json.loads(k) if isinstance(k, str) else k) or {}
        for key in ("pv_1", "waermepumpe_4"):
            out.setdefault(key, []).append(P.r3(k.get(key)))
    return out


async def leistungs_welt(db, monkeypatch):
    from backend.models.investition import Investition
    from backend.tests import ha_lts_helfer as H

    v = P.ep(datetime(2026, 10, 26, 19))
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0)}, {"pv": P.ALT, "pvk": P.PVC},
                          mqtt=False)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    t1 = P.ep(TAUSCH_L.replace(minute=0))
    for eid, watt, ab in ((PW_ALT, 600.0, v), (PW_NEU, 900.0, t1), (WW_ALT, 800.0, v), (WW_NEU, 1200.0, t1)):
        m = H.sensor(w.svc, eid, "W", has_sum=False, has_mean=True)
        with w.svc._engine.begin() as c:
            c.execute(text("INSERT INTO statistics (metadata_id, start_ts, mean, min, max) VALUES (:m, :t, :w, :w, :w)"),
                      [{"m": m, "t": t, "w": watt} for t in range(ab, P.ep(datetime(2026, 10, 31, 3)), P.STUNDE)])
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["1"]["live"] = {"leistung_w": PW_ALT}
    a.sensor_mapping["investitionen"]["4"] = {"felder": {}, "live": {"leistung_w": WW_ALT}}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, P.START, TAUSCH_L.replace(minute=0))
    P.UHR.stelle(TAUSCH_L)
    w.ha_bis(t1 - P.STUNDE)
    for d in (D28, D29):                    # der gespeicherte Verlauf beider Tage mit den alten Sensoren
        await werkbank(w, "reaggregate_day", {"datum": d.isoformat()})
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["1"]["live"]["leistung_w"] = PW_NEU
    a.sensor_mapping["investitionen"]["4"]["live"]["leistung_w"] = WW_NEU
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, TAUSCH_L.replace(minute=0) + timedelta(hours=1), datetime(2026, 10, 31, 3))
    P.UHR.stelle(datetime(2026, 10, 31, 3, 20))
    return w


async def test_04_leistungsverlauf_vor_dem_beginn_bleibt(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Tag vor dem Beginn (28.10.) bleibt ganz; am Tag des Beginns (29.10., Statistik ab 10:00) bleiben die Slots 0–10, ab Slot 11
    der neue Sensor: PV 11 × 0,6 + 13 × 0,9 = 18,3, WP −(11 × 0,8 + 13 × 1,2) = −24,4. Aufteilung nach Betriebsart (Heizen
    0–11 Uhr, Warmwasser 12–23 Uhr) ohne Stromzähler: die Teilmenge der Stunden vor dem Beginn bleibt. Sprengsatz: ohne Mischung
    ⇒ PV 11,7 (= 13 × 0,9)."""
    import backend.services.energie_profil.leistung_vor_beginn as LB
    from backend.core.berechnungen.modus_split import ModusStunde, falte_modus_split_tag

    w = await leistungs_welt(db, monkeypatch)
    vorher = {d: await _kurve(w, d) for d in (D28, D29)}
    assert sum(vorher[D29]["pv_1"]) == pytest.approx(14.4)
    for d in (D28, D29):
        await werkbank(w, "reaggregate_day", {"datum": d.isoformat()})
    nach = {d: await _kurve(w, d) for d in (D28, D29)}
    assert nach[D28] == vorher[D28]
    assert nach[D29]["pv_1"] == [0.6] * 11 + [0.9] * 13
    assert nach[D29]["waermepumpe_4"] == [-0.8] * 11 + [-1.2] * 13

    def split(kurve, tages_kwh=None):
        return falte_modus_split_tag([ModusStunde(kwh=abs(x or 0.0), modus="heizen" if h < 12 else "warmwasser")
                                      for h, x in enumerate(kurve)], tages_kwh=tages_kwh).kwh_je_modus

    vor_beginn = lambda k: sum(abs(x) for x in k[:11])  # noqa: E731
    assert vor_beginn(nach[D29]["waermepumpe_4"]) == pytest.approx(vor_beginn(vorher[D29]["waermepumpe_4"]))
    assert split(nach[D28]["waermepumpe_4"]) == split(vorher[D28]["waermepumpe_4"])
    # Gemessen (Bericht Teil 1): mit Stromzähler (Tageswert 19,2) verschiebt die Normierung am Tag des Beginns auch die Menge
    # der Stunden davor (Heizen 9,6 → 7,87) — Halt-Punkt, hier nicht festgeschrieben.

    async def _ohne(db_, anlage, datum, punkte):
        return punkte
    monkeypatch.setattr(LB, "mische", _ohne)
    await werkbank(w, "reaggregate_day", {"datum": D29.isoformat()})
    assert P.r3(sum(x or 0 for x in (await _kurve(w, D29))["pv_1"])) == 11.7


# ── Frühere Zeilen (Entscheid Master): eingefroren, nicht aufgehoben ───────────────────────────────────────────────────

async def test_fruehere_zeile_wird_eingefroren(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """A → B verzeichnet (28.10. 12:00), dann B → C mit Einzug (T1 29.10. 10:00): die frühere Zeile bleibt gültig, ihre Quelle davor
    ist «eingefroren» (A für die Auskunft unter ``frueher``); Heilen eines Stands vor ihr liest A nicht. Sprengsatz: frühere Zeile
    unverändert ⇒ Heilen liest A."""
    from backend.services.snapshot.reader import get_snapshot
    from backend.services.zuordnung_wechsel.anwenden import mqtt_zum_zeitpunkt
    from backend.services.zuordnung_wechsel.zeitpunkt import quelle_am

    w = await welt(db, monkeypatch, "bestand", tmp_path, frueher=True)
    rows = (await w.db.execute(text("select ab_ts, vorher, aufgehoben_durch from zuordnung_wechsel where sensor_key=:k order by "
                                    "ab_ts"), {"k": KEY})).all()
    frueh = [r for r in rows if str(r[0])[:16] == "2026-10-28 12:00"][0]
    assert frueh[2] is None and '"art": "eingefroren"' in str(frueh[1]) and WB_A in str(frueh[1])
    zp = datetime(2026, 10, 28, 6)
    for sprengsatz in (False, True):
        await zurueck(w)
        if sprengsatz:
            await w.db.execute(text("update zuordnung_wechsel set vorher=:v where ab_ts like '2026-10-28 12:00%'"),
                               {"v": '{"art": "ha", "entity_id": "sensor.wb_a"}'})
        await w.db.execute(text("delete from sensor_snapshots where sensor_key=:k and zeitpunkt like '2026-10-28 06:00%'"), {"k": KEY})
        await w.db.commit()
        P.frisch(w)
        wert = await get_snapshot(w.db, w.a.id, KEY, WB_NEU, zp)
        await w.db.commit()
        assert (wert is not None) == sprengsatz, (sprengsatz, wert)
    # frühere Quelle MQTT: dieselbe Regel — der MQTT-Schritt schreibt vor ihr nichts
    assert mqtt_zum_zeitpunkt(quelle_am([type("W", (), {"aufgehoben_durch": None, "ab_ts": datetime(2026, 10, 28, 12),
                                                        "vorher": {"art": "eingefroren", "frueher": {"art": "mqtt"}}})()],
                                        zp)) is False


async def test_ohne_statistik_bleiben_abgelehnt(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Die Statistik des neuen Sensors beginnt erst am 02.11. 10:00 (nach dem Wechsel am 01.11.). Bis Abschnitt 2 nahm die Route
    «bleiben» an und der Einzug wartete, bis HA die erste Stunde hatte (Zeile 01.11. 11:00 danach eingefroren). Seit Abschnitt 3
    (Entscheid H3) lehnt die Route «bleiben» ab (422 mit ``bleiben.SATZ_OHNE_STATISTIK``): keine Zeile, kein Lauf — der wartende
    Einzug bleibt nur für das Update und «Home Assistant nicht erreichbar»."""
    from fastapi import HTTPException

    from backend.services.zuordnung_wechsel.bleiben import SATZ_OHNE_STATISTIK

    with pytest.raises(HTTPException) as e:
        await welt(db, monkeypatch, "bestand", tmp_path, t1=datetime(2026, 11, 2, 10))
    assert (e.value.status_code, e.value.detail) == (422, SATZ_OHNE_STATISTIK.format(neu=WB_NEU))
    await db.rollback()
    laeufe = (await db.execute(text("select value from settings where key like 'korrektur_lauf:%'"))).scalars().all()
    z = [x if isinstance(x, dict) else __import__("json").loads(x) for x in laeufe]
    assert [x for x in z if (x.get("fuellen") or {}).get("art") == "einzug"] == []
    assert (await db.execute(text("select count(*) from zuordnung_wechsel where sensor_key=:k"), {"k": KEY})).scalar() == 0


# ── Werkbank L8 / E1 ────────────────────────────────────────────────────────────────────────────────────────────────────

async def test_e1_verwerfen_nur_vor_t1(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """«Werte eines Felds vor einem Zeitpunkt verwerfen» an einem HA-Feld: nach T1 abgelehnt mit dem Lösungsweg in Home
    Assistant, vor T1 geplant. Sprengsatz: Prüfung aus ⇒ nach T1 geplant."""
    import backend.services.verwerfen_vor_zeitpunkt as VZ

    w = await welt(db, monkeypatch, "kanal", tmp_path)
    nach = await werkbank_plan(w, "verwerfen_vor_zeitpunkt", {"kanal": KEY, "zeitpunkt": "2026-10-30T12:00"})
    assert "Template-Helfer" in nach.get("fehler", ""), nach
    vor = await werkbank_plan(w, "verwerfen_vor_zeitpunkt", {"kanal": KEY, "zeitpunkt": "2026-10-28T12:00"})
    assert "Template-Helfer" not in vor.get("fehler", ""), vor

    async def _frei(*_a, **_k):
        return None
    monkeypatch.setattr(VZ, "_pruefe_vor_t1", _frei)
    nach2 = await werkbank_plan(w, "verwerfen_vor_zeitpunkt", {"kanal": KEY, "zeitpunkt": "2026-10-30T12:00"})
    assert "Template-Helfer" not in nach2.get("fehler", ""), nach2


async def test_l8_behaltene_werte_loeschen(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """«Werte vor dem Sensorbeginn verwerfen» an einem Feld mit behaltenen Werten ist «Behaltene Werte löschen», fest an T1
    (ohne Zeitpunkt): keine Zeile mehr, keine eingefrorene Quelle, danach zeigt der 28.10. keinen Wert (HA führt den
    zugeordneten Sensor erst ab T1), der 30.10. 26,4 wie vorher."""
    w = await welt(db, monkeypatch, "kanal", tmp_path)
    # Vollbackup S6 K4 (Nachmessung N6-4): auch die Vorschau «Behaltene Werte löschen» nennt den Rückweg aus einem Vollbackup.
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan
    from backend.services.verwerfen_vor_quellbeginn import SATZ_RUECKWEG

    P.frisch(w)
    vp = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("verwerfen_vor_quellbeginn"),
                                           params={"kanal": KEY}), w.db)
    await w.db.rollback()
    assert any("Behaltene Werte löschen" in s for s in vp.warnings) and SATZ_RUECKWEG in vp.warnings, vp.warnings
    r = await werkbank(w, "verwerfen_vor_quellbeginn", {"kanal": KEY})
    assert r.get("behaltene_geloescht") is True, r
    zeilen = (await w.db.execute(text("select count(*) from zuordnung_wechsel where sensor_key=:k"), {"k": KEY})).scalar_one()
    fam = (await w.db.execute(text("select group_concat(q.familie) from kanal_quelle q join kanal k on k.id=q.kanal_id where "
                                   "k.key=:k and q.statistic_id like 'eingefroren:%'"), {"k": KEY})).scalar_one()
    await w.db.rollback()
    assert zeilen == 0 and fam is None
    assert (await sicht(w, D28)).get("wallbox_2") is None
    assert (await sicht(w, D30)).get("wallbox_2") == 26.4


async def werkbank_plan(w, op: str, params: dict) -> dict:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan

    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType(op), params=params), w.db)
        await w.db.rollback()
        return {"plan": p.plan_id}
    except Exception as e:  # noqa: BLE001
        await w.db.rollback()
        return {"fehler": str(e)}
