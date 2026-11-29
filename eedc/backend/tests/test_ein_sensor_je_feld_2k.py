"""«Ein Sensor je Feld», Teil 2k (Entscheide des Masters nach der zweiten Nachmessung, N1–N5) — Proben mit Sprengsatz.

Welten aus ``test_ein_sensor_je_feld_update.py`` (U: Altbestand 4.3.2, Update = Start-Migration + Stundenläufe), ``…_proben.py``
(E), ``…_lagen.py`` (L), ``…_2f.py`` (gehaltener Tag), ``test_sensorwechsel_wegb_loeschen_proben.py`` (P). Sicht = Route
``/api/energie-profil/<a>/tage`` (``route_tag``) bzw. die Routen ``reaggregate-tag`` / ``reaggregate-bereich``.

1. **N1 — Nachfüllen neben dem Einzug.** Der Stundenlauf der Welt fährt hier das GANZE Nachfüllen wie ``scheduler.py``
   (Spiegel UND eigene Summe aus den Ständen; ``P.lauf_05`` allein fährt nur den Spiegel). Lage wie Lab ``inv:57``: die Wallbox
   hat vor T1 = 29.10. 10:00 weder Kanalzeile noch Stand, aber einen Stand genau um T1; die Quelle von A beginnt an T1; die Marke
   des Nachfüllens trägt den Stände-Teil (wie nach jedem Stundenlauf seit 4.3.x). Soll: nach dem Update keine Kanalzeile und keine
   Quelle des Felds vor T1, die Sicht = Lauf ohne das Nachfüllen aus den Ständen. Sprengsatz «Marke des Einzugs ohne Stände-Teil»
   (Stand 2g) ⇒ eine Zeile ``mitschrift`` um T1 − 1 h und eine Quelle davor.
2. **N2 — ein wartendes Feld hält Phase 2.** Art ``bestand``: Wallbox A → B und Wärmepumpe → ``sensor.wp_neu`` (``_zwei_felder_bestand``);
   Home Assistant liefert für ``sensor.wp_neu`` in den ersten drei Stundenläufen keine erste Zeile (``ha_statistik_rand.erste_zeile``),
   der frühere Sensor der Wärmepumpe ist in HA vorhanden bzw. fehlt. Soll: Endstand (Route und Tageszeile 27.10.–02.11.) = Lauf ohne Warten;
   jeder Tag genau einmal in den Tage-Sicherungen, mit seinem Original. Sprengsätze: die Ausnahme aus H16 zurück (ein wartendes Feld
   hält Phase 2 nicht) bzw. Phase 2 wartet nie.
3. **N3 — Tag von T1.** (a) Die Wallbox hat für die eingefrorenen Stunden des 29.10. nichts gespeichert, die Tageszeile 29.10. trug
   VOR dem Einzug keinen Wallbox-Wert (Lab-Bild ``pv_50`` 18.11.): der Einzug bildet den Tag, «Tag neu aggregieren» danach antwortet
   ``ok`` mit denselben Werten. Sprengsatz «Vermerk nicht gelesen» ⇒ ``gehalten``. (b) Tag von T1 = laufender Tag (A seit dem Vortag
   stumm, B heute zugeordnet, Einzug): der Stundenlauf mit Heute-Aggregation schreibt den Tag in den Folgestunden für alle Felder
   weiter (Wärmepumpe = Home Assistant). Sprengsatz wie (a).
4. **N4 — «Tag neu aggregieren» an einem gehaltenen Tag** (2f-Lage 1, Teildeckung 28.10.): Route ``reaggregate-tag`` antwortet mit
   ``status = gehalten`` und dem Satz, kein HTTP 500, Tag unverändert. Sprengsatz «Rückhalt nicht gefangen» ⇒ HTTP 500.
5. **N5 — «Bereich neu aggregieren» über einen gehaltenen Tag** (27.–30.10.): die übrigen Tage werden gebildet, der 28.10. steht in
   ``gehalten``. Sprengsatz wie 4 ⇒ der 28.10. zählt als Fehler, ``gehalten`` leer. Dazu: nach einem Tag mit Fehler liest die
   Schleife die Anlage neu; Sprengsatz «nicht neu laden» ⇒ der Folgetag scheitert.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_2b.py (H16), …_2f.py (H20), …_update.py (Update), test_sensorwechsel_s1_verzeichnen.py (H25).
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2f as F
import backend.tests.test_ein_sensor_je_feld_lagen as L
import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_ein_sensor_je_feld_update as U
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_ein_sensor_je_feld_2b import route_tag
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

T1_Z = "2026-10-29 10:00:00"


async def _tageszeilen(w, tage) -> dict:
    out = {}
    for d in tage:
        out[d] = await E.tageszeile(w, d)
    return out


async def _sicht(w, tage, felder=("wallbox_2", "pv_1")) -> dict:
    return {d: {f: (await route_tag(w, d)).get(f) for f in felder} for d in tage}


# ── 1. N1 ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _ganzes_nachfuellen(monkeypatch) -> None:
    """Der Stundenlauf der Welt (``P.lauf_05``) mit dem ganzen Nachfüllen wie ``nachfuellen_anstossen``: Spiegel, dann die eigene
    Summe aus den Ständen (``nachfuellen_anlage``)."""
    from backend.services.kanal import nachfuellen as NF

    echt = NF.nachfuellen_spiegel

    async def ganz(sitzungen, anlage_id, **k):
        erg = await echt(sitzungen, anlage_id, **k)
        await NF.nachfuellen_eigene_summe(sitzungen, anlage_id, jetzt=k["jetzt"], nur_vorhandene=True)
        return erg
    monkeypatch.setattr(NF, "nachfuellen_spiegel", ganz)


async def _ohne_werte_vor_t1(w) -> None:
    """Lab-Bild ``inv:57``: vor T1 weder Kanalzeile noch Stand der Wallbox, der Stand genau um T1 bleibt; die Quelle von A beginnt an
    T1; die Marke trägt den Stände-Teil (das Nachfüllen aus den Ständen ist für das Feld abgeschlossen)."""
    kid = await U._kanal_id(w)
    await w.db.execute(text("delete from kanal_statistik where kanal_id=:k and start_ts < :t"), {"k": kid, "t": P.ep(E.T1)})
    await w.db.execute(text("update kanal_quelle set gueltig_ab=:t where kanal_id=:k and gueltig_ab < :t"),
                       {"k": kid, "t": P.ep(E.T1)})
    await w.db.execute(text("delete from sensor_snapshots where sensor_key=:s and zeitpunkt < :z"), {"s": E.KEY, "z": T1_Z})
    await w.db.execute(text("update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{}'), '$.staende', "
                            "json('{\"zeilen\": 0, \"grund\": \"keine_staende\"}')) where kanal_id=:k"), {"k": kid})
    await w.db.commit()
    P.frisch(w)


async def _vor_t1(w) -> tuple:
    kid = await U._kanal_id(w)
    z = await L.abfrage(w, "select start_ts, familie from kanal_statistik where kanal_id=:k and start_ts < :t", k=kid, t=P.ep(E.T1))
    q = await L.abfrage(w, "select gueltig_ab, familie from kanal_quelle where kanal_id=:k and gueltig_ab < :t", k=kid,
                        t=P.ep(E.T1))
    return z, q


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_marke_ohne_staende"])
async def test_n1_nachfuellen_neben_dem_einzug(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    from backend.services.zuordnung_wechsel import einzug

    w = await U.altbestand(db, monkeypatch, tmp_path, "kanal", nach=_ohne_werte_vor_t1)
    stand_t1 = await L.abfrage(w, "select count(*) from sensor_snapshots where sensor_key=:s and zeitpunkt like :z", s=E.KEY,
                               z=T1_Z + "%")
    assert stand_t1 == [(1,)] and await _vor_t1(w) == ([], [])
    await U.update(w)                                         # Vergleichslauf: nur der Spiegel (wie bis 2k jede Probe)
    ohne = await _sicht(w, U.TAGE)
    assert await _vor_t1(w) == ([], [])
    await L.zurueck(w, E.JETZT)
    _ganzes_nachfuellen(monkeypatch)
    if sprengsatz:                                            # die Marke wie bis 2g: ohne Stände-Teil
        echt = einzug._schreibe

        async def ohne_staende(db_, anlage_id, key, kanal, *a, **k):
            erg = await echt(db_, anlage_id, key, kanal, *a, **k)
            await db_.flush()
            await db_.execute(text("update kanal_nachfuellung set ergebnis = json_remove(ergebnis, '$.staende') where "
                                   "kanal_id=:k"), {"k": kanal.id})
            return erg
        monkeypatch.setattr(einzug, "_schreibe", ohne_staende)
    await U.update(w)
    mit = await _sicht(w, U.TAGE)
    z, q = await _vor_t1(w)
    assert [x["status"] for x in await L.laeufe_einzug(w)] == ["fertig"]
    if sprengsatz:
        print("2k-N1, Sprengsatz «Marke ohne Stände-Teil»: vor T1", z, q, "Sicht", {d: v for d, v in mit.items() if v != ohne[d]})
        assert z or q
        return
    assert (z, q) == ([], [])
    assert mit == ohne


# ── 2. N2 ────────────────────────────────────────────────────────────────────────────────────────────────────────

WP_NEU, WP_KEY = "sensor.wp_neu", "inv:4:stromverbrauch_kwh"
FELDER_N2 = ("wallbox_2", "waermepumpe_4")


async def _zwei_felder_bestand(db, monkeypatch, tmp_path):
    """Art ``bestand`` (die Route liest die Tageszeile): Wallbox A → B (T1 29.10. 10:00) und Wärmepumpe ``sensor.wp`` (0,8 kWh/h) →
    ``sensor.wp_neu`` (0,6 kWh/h, Statistik ab 30.10. 10:00), beide am 01.11. 10:20 getauscht wie bis 4.3.2; Betrieb bis 03.11.
    03:00; gesichert."""
    serien = {**U.SERIEN, E.WP: (E.HIST, lambda _e: 0.8), WP_NEU: (P.ep(datetime(2026, 10, 30, 10)), lambda _e: 0.6)}
    w = await L.grundwelt(db, monkeypatch, tmp_path, "bestand", serien)
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": E.WP}}}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await U.tausch_wie_432(w, E.WB_NEU)
    await U.tausch_wie_432(w, WP_NEU, key=WP_KEY, feld=("4", "stromverbrauch_kwh"), faktor=1.0)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    return w


def _wartet(monkeypatch, bis: datetime | None) -> None:
    """Home Assistant führt ``sensor.wp_neu`` in den Stundenläufen vor ``bis`` nicht (keine erste Zeile ⇒ der Einzug wartet auf
    Statistik). Gezählt wird die Stunde des Stundenlaufs der Welt, nicht die Uhr des Einzugs (die liest je nach Reihenfolge der
    Proben im Prozess die Wanduhr — gemessen: als erste Probe im Prozess blieb das Warten sonst aus)."""
    from backend.services import ha_statistik_rand as R

    echt, echt_lauf, stunde = R.erste_zeile, P.lauf_05, [None]

    async def lauf(w, h):
        stunde[0] = h
        await echt_lauf(w, h)
    monkeypatch.setattr(P, "lauf_05", lauf)

    def erste(svc, eid, bis_ts, *a, **k):
        if eid == WP_NEU and bis is not None and stunde[0] is not None and stunde[0] < bis:
            return None
        return echt(svc, eid, bis_ts, *a, **k)
    monkeypatch.setattr(R, "erste_zeile", erste)


def _tage_sicherungen(tmp_path) -> dict:
    """Je Tag die Tageszeilen in den Tage-Sicherungen ``{datum: [komponenten_kwh, …]}`` (eine je Datei)."""
    out: dict = {}
    for f in sorted((tmp_path / "sicherung-sensoruebernahme").glob("*-tage-*.zip")):
        with zipfile.ZipFile(io.BytesIO(f.read_bytes())) as z:
            t = json.loads(z.read("tabellen/tages_zusammenfassung.json"))
        i, k = t["spalten"].index("datum"), t["spalten"].index("komponenten_kwh")
        for zeile in t["zeilen"]:
            kwh = zeile[k] if isinstance(zeile[k], dict) else json.loads(zeile[k] or "{}")
            out.setdefault(str(zeile[i])[:10], []).append({x: P.r3(y) for x, y in (kwh or {}).items()})
    return out


@pytest.mark.parametrize("frueher", ["frueher_in_ha", "frueher_fehlt"])
@pytest.mark.parametrize("sprengsatz", ["gebaut", "sprengsatz_ausnahme_h16", "sprengsatz_phase2_wartet_nie"])
async def test_n2_wartendes_feld_haelt_phase2(db, monkeypatch, stehende_uhr, tmp_path, frueher, sprengsatz):  # noqa: F811
    from backend.services.zuordnung_wechsel import einzug_anlage

    w = await _zwei_felder_bestand(db, monkeypatch, tmp_path)
    if frueher == "frueher_fehlt":                            # der frühere Sensor der Wärmepumpe fehlt in Home Assistant
        with w.svc._engine.begin() as c:
            c.execute(text("update statistics_meta set statistic_id = 'weg.' || statistic_id where statistic_id = :e"),
                      {"e": E.WP})
    vorher = await _tageszeilen(w, U.TAGE)
    _wartet(monkeypatch, None)
    await U.update(w, stunden=6)
    soll_sicht, soll_zeilen = await _sicht(w, U.TAGE, FELDER_N2), await _tageszeilen(w, U.TAGE)
    assert [x["status"] for x in await L.laeufe_einzug(w)] == ["fertig", "fertig"]
    await L.zurueck(w, E.JETZT)
    import shutil
    shutil.rmtree(tmp_path / "sicherung-sensoruebernahme", ignore_errors=True)
    _wartet(monkeypatch, U.NACH + timedelta(hours=1))         # drei Stundenläufe ohne erste Zeile von sensor.wp_neu
    if sprengsatz == "sprengsatz_ausnahme_h16":               # wie bis 2k: ein Feld, das auf Statistik wartet, hält nicht
        from backend.services.zuordnung_wechsel.einzug import SATZ_OHNE_STATISTIK

        def alte_ausnahme(laeufe):
            kopf = SATZ_OHNE_STATISTIK.split("{eid}")[0]
            return [lauf for lauf, z in laeufe if not (z.get("fuellen") or {}).get("erledigt")
                    and not any(kopf in str(f.get("grund") or "") for f in (z.get("fehler") or []) if f.get("tag") is None)]
        monkeypatch.setattr(einzug_anlage, "_halten_phase2", alte_ausnahme)
    elif sprengsatz == "sprengsatz_phase2_wartet_nie":
        monkeypatch.setattr(einzug_anlage, "_halten_phase2", lambda _l: [])
    await U.update(w, stunden=6)
    ist_sicht, ist_zeilen = await _sicht(w, U.TAGE, FELDER_N2), await _tageszeilen(w, U.TAGE)
    gesichert = _tage_sicherungen(tmp_path)
    assert [x["status"] for x in await L.laeufe_einzug(w)] == ["fertig", "fertig"]
    abw = {d: (soll_zeilen[d], ist_zeilen[d]) for d in U.TAGE if soll_zeilen[d] != ist_zeilen[d]}
    abw_sicht = {d: (soll_sicht[d], ist_sicht[d]) for d in U.TAGE if soll_sicht[d] != ist_sicht[d]}
    doppelt = {d: len(v) for d, v in gesichert.items() if len(v) != 1}
    if sprengsatz != "gebaut":
        print(f"2k-N2 {frueher}, {sprengsatz}: Tageszeilen ≠ {abw} · Sicht ≠ {abw_sicht} · doppelt gesichert {doppelt}")
        assert abw or abw_sicht or doppelt
        return
    assert abw == {} and abw_sicht == {}
    assert doppelt == {} and gesichert
    for d, (zeile,) in gesichert.items():                    # jeder gesicherte Tag mit seinem Original (vor dem Update)
        if date.fromisoformat(d) in vorher:
            assert zeile == vorher[date.fromisoformat(d)], d


# ── 3. N3 ────────────────────────────────────────────────────────────────────────────────────────────────────────

async def _tag_von_t1_ohne_gespeichertes(w) -> None:
    """Lab-Bild ``pv_50`` 18.11.: für die eingefrorenen Stunden des 29.10. (Slots bis T1, Fenster 28.10. 23:00 – 29.10. 10:00) weder
    Kanalzeile noch Stand der Wallbox; die Tageszeile 29.10. trägt keinen Wallbox-Wert."""
    kid = await U._kanal_id(w)
    await w.db.execute(text("delete from kanal_statistik where kanal_id=:k and start_ts >= :v and start_ts < :b"),
                       {"k": kid, "v": P.ep(datetime(2026, 10, 28, 23)), "b": P.ep(E.T1)})
    await w.db.execute(text("delete from sensor_snapshots where sensor_key=:s and zeitpunkt >= :v and zeitpunkt <= :b"),
                       {"s": E.KEY, "v": "2026-10-28 23:00:00", "b": "2026-10-29 10:00:00.999999"})
    await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_remove(komponenten_kwh, '$.wallbox_2') where "
                            "datum = :d"), {"d": E.D29.isoformat()})
    await w.db.commit()
    P.frisch(w)


def _vermerk_nicht_gelesen(monkeypatch) -> None:
    from backend.services.snapshot import eingefroren

    monkeypatch.setattr(eingefroren, "_tag_von_t1_ohne_wert", lambda *_a: False)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_vermerk_nicht_gelesen"])
async def test_n3_tag_von_t1_nach_dem_einzug_neu_bildbar(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    w = await U.altbestand(db, monkeypatch, tmp_path, "bestand", nach=_tag_von_t1_ohne_gespeichertes)
    assert (await E.tageszeile(w, E.D29)).get("wallbox_2") is None
    await U.update(w)
    zeilen = await L.gueltige_zeilen(w)
    vorher = json.loads(zeilen[-1][1]) if isinstance(zeilen[-1][1], str) else zeilen[-1][1]
    assert vorher.get("tag_von_t1_ohne_wert") is True, zeilen
    nach_einzug = await route_tag(w, E.D29)
    assert nach_einzug.get("wallbox_2") == 14.3               # Tageszeile: 13 × 1,1 (Stunden ab T1), davor nichts gespeichert
    if sprengsatz:
        _vermerk_nicht_gelesen(monkeypatch)
    r = await E.werkbank(w, "reaggregate_day", {"datum": E.D29.isoformat(), "mit_resnap": False})
    if sprengsatz:
        print("2k-N3a, Sprengsatz «Vermerk nicht gelesen»:", r.get("status"), str(r.get("quelle_text"))[:90])
        assert r.get("status") == "gehalten"
        return
    assert r.get("status") is None and r.get("stunden_verfuegbar") == 24, r
    assert await route_tag(w, E.D29) == nach_einzug


D30 = date(2026, 10, 30)


async def _laufender_tag(db, monkeypatch, tmp_path, *, sprengsatz: bool):
    """A (1,32 kWh/h) liefert bis 29.10. 22:00 (seit dem Vortag stumm), B ab T1 = 30.10. 10:00; Wärmepumpe 0,8 kWh/h. Stundenlauf mit
    Heute-Aggregation; «bleiben» auf B am 30.10. 11:20 (der Einzug läuft gleich), danach Stundenläufe bis 30.10. 16:00."""
    t1 = datetime(2026, 10, 30, 10)
    serien = {E.WB: (E.HIST, lambda _e: 1.32), E.WB_NEU: (P.ep(t1), lambda _e: 1100.0), E.WP: (E.HIST, lambda _e: 0.8)}
    w = await L.grundwelt(db, monkeypatch, tmp_path, "bestand", serien)
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": E.WP}}}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, P.START, datetime(2026, 10, 29, 23))
    w.serien.pop(E.WB)                                        # A stumm: die letzte Zeile ist 29.10. 22:00
    await P.betrieb_bis(w, datetime(2026, 10, 30, 0), datetime(2026, 10, 30, 11), heute=True)
    vor = await E.tageszeile(w, D30)
    if sprengsatz:
        _vermerk_nicht_gelesen(monkeypatch)
    await L.bleiben(w, datetime(2026, 10, 30, 11, 20), E.WB_NEU)
    await P.betrieb_bis(w, datetime(2026, 10, 30, 12), datetime(2026, 10, 30, 16), heute=True)
    return w, vor


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_vermerk_nicht_gelesen"])
async def test_n3_laufender_tag_wird_weiter_geschrieben(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    w, vor = await _laufender_tag(db, monkeypatch, tmp_path, sprengsatz=sprengsatz)
    nach = await E.tageszeile(w, D30)
    wp_ha = w.ha_summe(E.WP, datetime(2026, 10, 29, 23), datetime(2026, 10, 30, 16))
    wb_ha = w.ha_summe(E.WB_NEU, datetime(2026, 10, 30, 10), datetime(2026, 10, 30, 16))
    print(f"2k-N3b {'Sprengsatz' if sprengsatz else 'gebaut'}: Tageszeile 30.10. vor dem Einzug {vor}, nach 16:15 {nach}; HA WP "
          f"{wp_ha}, B {wb_ha}")
    if sprengsatz:
        assert nach.get("waermepumpe_4") != wp_ha
        return
    assert vor.get("wallbox_2") is None                       # vor dem Einzug: kein Wallbox-Wert (A stumm)
    assert nach.get("waermepumpe_4") == wp_ha == 13.6          # 17 Stunden × 0,8: der Tag wird für alle Felder weiter geschrieben
    assert nach.get("wallbox_2") == P.r3(wb_ha / 1000)        # B ab T1 (Wh in kWh)


# ── 4./5. N4, N5 ─────────────────────────────────────────────────────────────────────────────────────────────────

def _rueckhalt_nicht_gefangen(monkeypatch) -> None:
    from backend.services import repair_bereich
    from backend.services.repair_orchestrator import _reparatur_aggregat

    async def ohne_fang(anlage, datum, db_):
        z, q = await _reparatur_aggregat(anlage, datum, db_)
        return z, q, None
    monkeypatch.setattr(repair_bereich, "aggregat_oder_gehalten", ohne_fang)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_nicht_gefangen"])
async def test_n4_tag_neu_aggregieren_an_gehaltenem_tag(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    from backend.api.routes.energie_profil.repair import reaggregate_tag

    # Teil 2t (Q2): die Teildeckung (``F.TEIL``) bildet den Tag jetzt aus Kanal und Ständen — gehalten wird das Bündel.
    w = await F._lage(db, monkeypatch, tmp_path, F.LUECKE)
    vor = await route_tag(w, F.D28)
    if sprengsatz:
        _rueckhalt_nicht_gefangen(monkeypatch)
    P.frisch(w)
    try:
        r = await reaggregate_tag(w.a.id, datum=F.D28, mit_resnap=False, db=w.db)
        await w.db.commit()
    except HTTPException as e:
        await w.db.rollback()
        r = {"http": e.status_code, "detail": e.detail}
    if sprengsatz:
        print("2k-N4, Sprengsatz «nicht gefangen»:", r)
        assert r.get("http") == 500
        return
    # Abschnitt 4a (H47): das Feld mit seinem Namen, nicht mit der Kennung (bis dahin «inv:2:ladung_kwh»).
    assert r["status"] == "gehalten" and "Behaltene Werte löschen" in r["quelle_text"] and "«WB · Ladung gesamt»" in r["quelle_text"] \
        and "inv:" not in r["quelle_text"]
    assert r["pv_kwh_alt"] == r["pv_kwh_neu"]
    assert await route_tag(w, F.D28) == vor == {"waermepumpe_4": 19.2, "wallbox_2": 31.68}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "sprengsatz_nicht_gefangen", "sprengsatz_anlage_nicht_neu_geladen"])
async def test_n5_bereich_ueber_gehaltenen_tag(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    from backend.api.routes.energie_profil.repair import reaggregate_bereich
    from backend.services import repair_orchestrator

    w = await F._lage(db, monkeypatch, tmp_path, F.LUECKE)     # Teil 2t (Q2): gehalten wird das Bündel, nicht die Teildeckung
    tage = [E.D27, F.D28, E.D29, D30]
    ids_vor = await L.abfrage(w, "select datum, id from tages_zusammenfassung order by datum")
    vor28 = await route_tag(w, F.D28)
    from backend.services.energie_profil import aggregator

    echt = aggregator.aggregate_day

    async def scheitert_am_27(anlage, datum, db_, *a, **k):     # ein Tag mit einem anderen Fehler (vor dem gehaltenen)
        if datum == E.D27:
            raise RuntimeError("Probe: Tag scheitert")
        return await echt(anlage, datum, db_, *a, **k)
    monkeypatch.setattr("backend.services.energie_profil_service.aggregate_day", scheitert_am_27)
    if sprengsatz == "sprengsatz_nicht_gefangen":
        _rueckhalt_nicht_gefangen(monkeypatch)
    elif sprengsatz == "sprengsatz_anlage_nicht_neu_geladen":
        erste: list = []
        echt_laden = repair_orchestrator._load_anlage

        async def einmal(db_, aid):
            if not erste:
                erste.append(await echt_laden(db_, aid))
            return erste[0]
        monkeypatch.setattr(repair_orchestrator, "_load_anlage", einmal)
    P.frisch(w)
    try:
        r = await reaggregate_bereich(w.a.id, von=E.D27, bis=D30, mit_resnap=False, db=w.db)
        await w.db.commit()
    except HTTPException as e:
        await w.db.rollback()
        r = {"http": e.status_code, "detail": str(e.detail)[:200]}
    ids_nach = dict(await L.abfrage(w, "select datum, id from tages_zusammenfassung order by datum"))
    neu = sorted(str(d)[:10] for d, i in ids_vor if ids_nach.get(d) != i)
    if sprengsatz != "gebaut":
        print(f"2k-N5 {sprengsatz}:", {k: r.get(k) for k in ("http", "erfolgreich", "fehlgeschlagen", "gehalten", "fehler_details")},
              "neu gebildet", neu)
        assert r.get("http") == 500 or not r.get("gehalten") or r.get("erfolgreich") != 2
        return
    assert (r["verarbeitet"], r["erfolgreich"], r["fehlgeschlagen"], r["keine_daten"]) == (4, 2, 1, 0), r
    assert [g["datum"] for g in r["gehalten"]] == ["2026-10-28"] and "Behaltene Werte löschen" in r["gehalten"][0]["satz"]
    assert neu == ["2026-10-29", "2026-10-30"]                # die übrigen Tage gebildet (27.10. scheitert in der Probe)
    assert await route_tag(w, F.D28) == vor28
    assert [d for d in tage if d not in (E.D27, F.D28)] == [E.D29, D30]


# ── 6. N6 — Regeln, die bis 2k keine eigene Probe hatten ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("wert,sprengsatz", [
    ("tageswert", "gebaut"), ("tageswert_null", "gebaut"), ("tageswert", "sprengsatz_ohne_tageswert_pruefung"),
    ("tageswert_null", "sprengsatz_ohne_tageswert_pruefung"), ("tageswert_null", "sprengsatz_null_ist_kein_wert")])
async def test_n6_tag_von_t1_mit_tageswert_vor_dem_einzug_bleibt(db, monkeypatch, stehende_uhr, tmp_path, wert,
                                                                 sprengsatz):  # noqa: F811
    """N3, die andere Hälfte (Lab-Bild ``pv_59`` 21.11.), zugleich H19 am Tag von T1 (zweite Nachmessung Nr. 9: «2d B und C allein
    grün» — am Tag ganz vor T1 fing H20 jeden Sprengsatz an ``_mit_tageswert``): die Tageszeile 29.10. trägt VOR dem Einzug einen
    Wallbox-Wert (31,68 bzw. 0,0), für die eingefrorenen Stunden ist nichts gespeichert ⇒ der Tag bleibt (H20 greift am Tag von T1
    nicht). Sprengsätze: ``_mit_tageswert`` → ``[]`` bzw. «0,0 ist kein Wert» ⇒ der Tag wird gebildet (Wallbox 14,3)."""
    from backend.services.snapshot import eingefroren

    gespeichert = 31.68 if wert == "tageswert" else 0.0

    async def nach(w):
        await _tag_von_t1_ohne_gespeichertes(w)
        await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, '$.wallbox_2', :v) "
                                "where datum = :d"), {"v": gespeichert, "d": E.D29.isoformat()})
        await w.db.commit()
    w = await U.altbestand(db, monkeypatch, tmp_path, "bestand", nach=nach)
    vor = await route_tag(w, E.D29)
    assert vor.get("wallbox_2") == gespeichert
    if sprengsatz == "sprengsatz_ohne_tageswert_pruefung":
        async def leer(*_a, **_k):
            return []
        monkeypatch.setattr(eingefroren, "_mit_tageswert", leer)
    elif sprengsatz == "sprengsatz_null_ist_kein_wert":
        echt = eingefroren._mit_tageswert

        async def wahrheitswert(db_, anlage, anlage_id, datum, keys):
            g = await eingefroren._gespeichert(db_, anlage, anlage_id, datum)
            return [k for k in await echt(db_, anlage, anlage_id, datum, keys)
                    if g and eingefroren._wert_des_felds(g[0], g[1], g[2], k)]
        monkeypatch.setattr(eingefroren, "_mit_tageswert", wahrheitswert)
    await U.update(w)
    nach_ = await route_tag(w, E.D29)
    if sprengsatz != "gebaut":
        print(f"2k-N6 Tag von T1 {wert}, {sprengsatz}: 29.10. vor {vor}, nach {nach_}")
        assert nach_ != vor
        return
    assert nach_ == vor                                       # der Tag bleibt, wie er war
    r = await E.werkbank(w, "reaggregate_day", {"datum": E.D29.isoformat(), "mit_resnap": False})
    assert r.get("status") == "gehalten" and "«WB · Ladung gesamt»" in r["quelle_text"], r      # 4a (H47): Name statt Kennung


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_null_ist_kein_wert"])
async def test_n6_h20_haelt_auch_null(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """H20 «auch 0,0»: 2f-Lage 1 (Teildeckung 28.10.), gespeicherter Wallbox-Wert 0,0 ⇒ der Nachtlauf lässt den Tag stehen (0,0
    bleibt). Sprengsatz «0,0 ist kein Wert» (``_gesperrte_felder`` filtert nach Wahrheitswert) ⇒ der Tag wird gebildet, Wallbox
    31,68 (Teil 2t, Q2: Slot 0 aus dem Kanal, die übrigen aus den Ständen; bis 2s 1,32)."""
    from backend.services.snapshot import eingefroren

    w = await F._lage(db, monkeypatch, tmp_path, F.TEIL)
    await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, '$.wallbox_2', 0.0) "
                            "where datum = :d"), {"d": F.D28.isoformat()})
    await w.db.commit()
    assert (await route_tag(w, F.D28)).get("wallbox_2") == 0.0
    if sprengsatz:
        echt = eingefroren._gesperrte_felder

        async def wahrheitswert(*a, **k):
            alt, ziel = await echt(*a, **k)
            return {x: v for x, v in alt.items() if v}, ziel
        monkeypatch.setattr(eingefroren, "_gesperrte_felder", wahrheitswert)
    await E.nachtlauf(w, F.D28)
    nach = await route_tag(w, F.D28)
    if sprengsatz:
        print("2k-N6 H20 0,0, Sprengsatz:", nach)
        assert nach.get("wallbox_2") == 31.68
        return
    assert nach == {"waermepumpe_4": 19.2, "wallbox_2": 0.0}


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_stand_zweig_aus"])
async def test_n6_h20_stand_feld(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """H20 am Stand-Feld (``eingefroren._wert_des_felds``, Zweig ``komponenten_starts``; Lab-Bild 19.11. ``inv:53:zaehlerstand``
    2,87 / 2,76): Gaszähler ``inv:9:zaehlerstand`` wie ``update::test_8``, nach dem Update trägt die Tageszeile 28.10. (ganz vor
    T1) 11,0 statt der 12,0, die ein Neu-Aufbau ergäbe ⇒ der Nachtlauf lässt den Tag stehen. Sprengsatz «Stand-Zweig aus» ⇒ 12,0."""
    from backend.models.investition import Investition
    from backend.services.snapshot import eingefroren

    w = await L.grundwelt(db, monkeypatch, tmp_path, "kanal", {**U.SERIEN, U.GAS_A: (E.HIST, lambda _e: 0.5),
                                                               U.GAS_B: (P.ep(E.T1), lambda _e: 0.4)})
    db.add(Investition(id=9, anlage_id=w.a.id, typ="sonstiges", bezeichnung="Gas", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": U.GAS_A}}}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await U.tausch_wie_432(w, U.GAS_B, key=U.GAS_KEY, feld=("9", "zaehlerstand"), art="stand", faktor=1.0)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await U.update(w)

    async def gas(d):
        r = await L.abfrage(w, "select json_extract(komponenten_starts, '$.zaehlerstand.\"9\"') from tages_zusammenfassung where "
                               "datum=:d", d=d.isoformat())
        return P.r3(r[0][0]) if r and r[0][0] is not None else None
    assert await gas(F.D28) == 12.0
    await w.db.execute(text("update tages_zusammenfassung set komponenten_starts = json_set(komponenten_starts, "
                            "'$.zaehlerstand.\"9\"', 11.0) where datum = :d"), {"d": F.D28.isoformat()})
    await w.db.commit()
    if sprengsatz:
        echt = eingefroren._wert_des_felds
        monkeypatch.setattr(eingefroren, "_wert_des_felds",
                            lambda kwh, starts, ziel, key: echt(kwh, starts, ziel, key) if key in ziel else None)
    await E.nachtlauf(w, F.D28)
    print(f"2k-N6 H20 Stand-Feld {'Sprengsatz' if sprengsatz else 'gebaut'}: 28.10. Gas {await gas(F.D28)}")
    assert await gas(F.D28) == (12.0 if sprengsatz else 11.0)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_deckt_immer"])
async def test_n6_k2_rest_nur_wenn_die_uebrigen_den_tag_voll_decken(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """K2 (a), Teil «deckt den Tag voll» (2g ``einzug_rest.deckt``): ``inv:5`` fehlt am 28.10. die Stunde 05:00 im Kanal, die
    Stunde 06:00 trägt beide (Bündel) — die Tagessumme bleibt gleich, die Stunden decken den Tag nicht ⇒ kein Rest, der Tag bleibt.
    Sprengsatz «deckt immer» ⇒ Rest-Zeilen, deren Stunden 05:00/06:00 nicht 1,32 sind."""
    import backend.tests.test_ein_sensor_je_feld_2g as G

    w = await G.welt_wallboxen(db, monkeypatch, tmp_path)
    await G.ohne_gespeichertes(w, G.KEY2, F.D28)
    await w.db.execute(text("delete from _bak_kanal_statistik where start_ts = :t and kanal_id = (select id from kanal where "
                            "key=:k)"), {"t": P.ep(datetime(2026, 10, 28, 5)), "k": G.KEY5})
    await w.db.commit()
    await L.zurueck(w, E.JETZT)
    vor = await route_tag(w, F.D28)
    with monkeypatch.context() as m:
        if sprengsatz:
            G._immer(m, "deckt")
        await G.update(w)
        slot = await G.kanal_tag(w, G.KEY2, F.D28)
        n_rest = await G.rest_zeilen(w)
    if sprengsatz:
        print(f"2k-N6 K2 deckt, Sprengsatz: Rest-Zeilen {n_rest}, Kanal inv:2 Slot 6/7 {slot.get(6)} / {slot.get(7)}")
        assert n_rest > 0 and {slot.get(6), slot.get(7)} != {1.32}
        return
    assert n_rest == 0 and await route_tag(w, F.D28) == vor
