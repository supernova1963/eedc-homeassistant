"""«Ein Sensor je Feld», Abschnitt 2q — Proben mit Sprengsatz zu den Nachzügen aus 2p und der Herbstnacht (Auftrag
`auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Nach der vierten Nachmessung», Sitzung 2q; Master-Entscheide H50–H52).

* **H50 = A — E-Auto ganz nach seiner Grenze gilt im Monat als «ohne Sensor»** (``feld_bis_grenze.ohne_sensor_im_zeitraum``):
  E-Auto-Zähler «Keine» 31.10., Wallbox «Keine» 01.11. ⇒ *Cockpit → Monat* November 15,84 (der Rest der Wallbox geht an das
  Auto ohne Messung) statt «—».
* **P4 (H45) — Tag der Grenze ohne Kanalzeilen, mit Ständen:** seit Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-c)
  ist der Tag gedeckt ohne Wert («—»), nicht aus den Ständen gefüllt (``lesen._vor_der_grenze_ohne_zeile``); 0,0 schreibt kein Weg.
* **P5 — Herbstnacht:** (a) ``/stunden`` bei Wechsel in der zweiten 02:xx-Stunde: Σ Stunden = Tag (``stunden_leser._im_fenster``
  je Kanalzeile); (b) Stand-Feld bei Wechsel in der zweiten 02:20 bzw. um 03:20 = Home Assistant bis zum Wechsel, und der Stand
  «03:00» der Herbstnacht ist der Stand um 03:00 Winterzeit (``ha_statistics_service._periode_vor``).
* **P1 — Dialog «Daten vor der Änderung löschen»** nennt die Tageswerte, die stehen bleiben (``feld_loeschen._satz_geteilt``),
  ohne Kennung.
* **Wortlaut des Dialogs** (Gernot 26.11.2026): Antwort 1 bei einem Sensor aus Home Assistant mit dem Zeitpunkt vom Backend
  (``bleiben.ANTWORT_BLEIBEN_AB``), ohne bekannten Zeitpunkt ohne Zusatz.

Die Herbst-Proben laufen in echter Zeit (Unix-Stunden); in UTC gibt es keine Umstellung — dort prüfen sie nur «wie ohne Nacht».
Schwesterdateien: test_ein_sensor_je_feld_2p.py, test_ein_sensor_je_feld_keine.py.
"""
from __future__ import annotations

import time as _time
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2k as ZK
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

STD = 3600
RDT = P._REAL_DT
EA = "sensor.ea"
RATE = {K.WB: 1.32, K.PV: 0.6, K.NB: 0.9, K.GAS: 0.5, K.PVK: 2.0, EA: 1.5}
FID = lambda i: f"inv_energy_{i}_ladung_kwh"  # noqa: E731


def _ts(y, m, d, h=0, mi=0) -> int:
    return int(RDT(y, m, d, h, mi).timestamp())


def _var(e: int) -> float:
    return 1.0 + ((e // STD) % 5) * 0.1


def _umstellung(tag: date) -> int:
    """Die Unix-Zeit der Uhrumstellung am Tag ``tag`` (sonst 03:00/02:00 — UTC hat keine)."""
    t0 = int(RDT(tag.year, tag.month, tag.day).timestamp())
    for i in range(1, 30):
        if _time.localtime(t0 + (i - 1) * STD).tm_gmtoff != _time.localtime(t0 + i * STD).tm_gmtoff:
            return t0 + i * STD
    return t0 + 3 * STD


def _herbsttag() -> date:
    """Der Herbst-Umstellungstag der Zeitzone (Auckland im April)."""
    return date(2026, 4, 5) if _time.localtime(_ts(2026, 1, 15)).tm_isdst > 0 else date(2026, 10, 25)


async def _welt(db, mp, start: int):
    """Wallbox 2 (``sensor.wb``), E-Auto 5 mit eigenem Zähler (``sensor.ea``), Gaszähler 9 (Stand-Feld), Netzbezug — Raten ×
    1,0 … 1,4 je Unix-Stunde; Läufe in echter Zeit wie der Stundenlauf (Welt der Nachmessung 4)."""
    from backend.models.investition import Investition

    ZK._ganzes_nachfuellen(mp)
    v = start - 5 * STD
    serien = {e: (v, (lambda e_, r=r: round(r * _var(e_), 6))) for e, r in RATE.items()}
    w = await P.mach_welt(db, mp, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=False)
    for i, typ, bez in ((9, "sonstiges", "Gas"), (5, "e-auto", "Auto 5")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    inv = a.sensor_mapping["investitionen"]
    inv["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": K.GAS}}}
    inv["5"] = {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": EA}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": K.NB}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    mp.setattr("backend.core.database.get_session", w.sitzungen)
    mp.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    return w


async def _aggregiere(w, t: int, tag: date) -> None:
    from backend.services.energie_profil._helpers import ohne_abruf
    from backend.services.energie_profil.aggregator import aggregate_day
    from backend.services.energie_profil.source import Source

    P.UHR.ts = float(t)
    P.frisch(w)
    with ohne_abruf({}):
        await aggregate_day(await P.anlage(w), tag, w.db, source=Source.SCHEDULER)
    await w.db.commit()


async def _lauf(w, t: int) -> None:
    """Der Stundenlauf um ``t``:05 (Unix-Stunde ``t``) wie ``scheduler.sensor_snapshot_job``; um 00:05 und 02:05 der Vortag."""
    from backend.services.kanal.nachfuellen import nachfuellen_spiegel
    from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf
    from backend.services.sensor_snapshot_service import snapshot_anlage
    from backend.services.zuordnung_wechsel import korrektur_lauf

    P.UHR.ts = float(t + 300)
    z = P._FDT.now().replace(minute=0, second=0, microsecond=0)
    w.ha_bis(t - STD)
    a = await P.anlage(w)
    await snapshot_anlage(w.db, a, zeitpunkt=z)
    await w.db.commit()
    await schreibe_kanaele_im_stundenlauf(w.db, a, z)
    await w.db.commit()
    await nachfuellen_spiegel(w.sitzungen, w.a.id, jetzt=P._FDT.now(), ha_svc=w.svc, nur_vorhandene=True)
    P.frisch(w)
    await korrektur_lauf.offene_anstossen(sitzungen=w.sitzungen)
    await P.laeufe()
    P.frisch(w)
    d = RDT.fromtimestamp(t)
    if d.hour in (0, 2):
        await _aggregiere(w, t + 900, d.date() - timedelta(days=1))


async def _keine(w, fid: str) -> None:
    await K.pruefen(w, fid, {"quelle": "keine"})
    r = await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r


async def _fahre(w, von: int, bis: int, ereignisse=()) -> None:
    h = von
    while h <= bis:
        await _lauf(w, h)
        for t, fid in ereignisse:
            if h <= t < h + STD:
                P.UHR.ts = float(t)
                P.frisch(w)
                await _keine(w, fid)
        h += STD
    P.UHR.ts = float(bis + 1200)


def _ha_bis(w, entity: str, a: int, b: int) -> float:
    """Σ der HA-Stunden von ``entity`` mit Beginn in ``[a, b)`` (erste Zeile ab 0, wie HA)."""
    with w.svc._engine.begin() as c:
        rows = c.execute(text("select s.start_ts, s.sum from statistics s join statistics_meta m on m.id = s.metadata_id where "
                              "m.statistic_id = :e order by s.start_ts"), {"e": entity}).all()
    vor, out = 0.0, 0.0
    for t, s in rows:
        if a <= int(t) < b:
            out += s - vor
        vor = s
    return P.r3(out)


# ── H50 = A: E-Auto ganz nach seiner Grenze im Monat «ohne Sensor» ────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "regel_null_als_messung"])
async def test_h50_e_auto_ganz_nach_grenze_im_monat_ohne_sensor(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """E-Auto-Zähler «Keine» 31.10. 10:20, danach Wallbox «Keine» 01.11. 10:20: *Cockpit → Monat* November = die Wallbox bis
    zu ihrer Grenze (15,84 = 10 × 1,32 × 1,0 … 1,4 in Berlin; je Zeitzone die Σ der Tage), weil das E-Auto den ganzen November
    nach seiner Grenze steht und dort keine eigene Messung hat. Sprengsatz «Regel-Null als Messung» (Stand 2p:
    ``ohne_sensor_im_zeitraum`` leer) ⇒ «—» (Nachmessung 4, P3 b)."""
    import backend.services.snapshot.feld_bis_grenze as G
    from backend.api.routes.aktueller_monat import get_aktueller_monat

    if sprengsatz != "gebaut":
        monkeypatch.setattr(G, "ohne_sensor_im_zeitraum", lambda *_a, **_k: frozenset())
    s, ge, g, e = _ts(2026, 10, 28), _ts(2026, 10, 31, 10, 20), _ts(2026, 11, 1, 10, 20), _ts(2026, 11, 4, 3)
    w = await _welt(db, monkeypatch, s)
    await _fahre(w, s, e, [(ge, FID(5)), (g, FID(2))])
    tage = await K.sicht(w, "wallbox_2", [date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 3)])
    P.frisch(w)
    am = await get_aktueller_monat(w.a.id, 2026, 11, w.db)
    await w.db.rollback()
    print("2q H50", sprengsatz, tage, am.emob_ladung_kwh)
    soll = P.r3(sum(v for v in tage.values() if v))
    assert soll and soll > 0, tage
    if sprengsatz != "gebaut":
        assert am.emob_ladung_kwh is None, am.emob_ladung_kwh
        return
    assert am.emob_ladung_kwh is not None and abs(am.emob_ladung_kwh - soll) < 0.006, (am.emob_ladung_kwh, tage)


def test_h50_regel_ohne_sensor_im_zeitraum():
    """Die Regel rein: nur E-Auto-Felder, nur wenn der ganze Zeitraum in EINER Spanne der Regel-Null liegt; die Wallbox
    behält im Monat ihre Regel-Null (0)."""
    from types import SimpleNamespace

    from backend.services.snapshot.feld_bis_grenze import ohne_sensor_im_zeitraum

    def zeile(ab: datetime, wid: int = 1):
        return SimpleNamespace(id=wid, ab_ts=ab, aufgehoben_durch=None, vorher={"art": "eingefroren"}, nachher={"art": "keine"})
    g = {"inv:5:ladung_kwh": [zeile(datetime(2026, 10, 31, 11))], "inv:2:ladung_kwh": [zeile(datetime(2026, 10, 1, 11))]}
    typen = {"5": "e-auto", "2": "wallbox"}
    nov = (_ts(2026, 11, 1), _ts(2026, 12, 1))
    okt = (_ts(2026, 10, 1), _ts(2026, 11, 1))
    assert ohne_sensor_im_zeitraum(g, nov, typen) == frozenset({"inv:5:ladung_kwh"})
    assert ohne_sensor_im_zeitraum(g, okt, typen) == frozenset()                # Oktober trägt Werte vor der Grenze


# ── P4 (H45): Tag der Grenze ohne Kanalzeilen, mit Ständen ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "regel_null_traegt"])
async def test_p4_tag_der_grenze_aus_den_staenden(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox «Keine» (bleiben) 01.11. 10:20. Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-c, Harte Regel Nr. 2 b
    und Nr. 4): bis zur Grenze ist das Feld ein zugeordneter Zähler, die gedachten Zeilen der Regel-Null sind keine Zeile der
    Quelle. (1) Gegenprobe: Kanalzeilen erst ab 01.11. 05:00 entfernt ⇒ der 01.11. trägt den Wert bis zur letzten echten
    Zeile vor der Grenze (5 × 1,32 = 6,6). (2) Alle Kanalzeilen ab 31.10. 23:00 entfernt ⇒ der 01.11. ist gedeckt ohne Wert («—»),
    in allen drei Wegen (Route, Bereich, Scheduler) — nie 0,0 allein aus den gedachten Zeilen, kein Füllen aus den Ständen
    (vor Lauf 6: 14,52 aus den Ständen, Nachmessung 4, P4). Sprengsatz «Regel-Null trägt» (die gedachten Zeilen zählen als
    Zeile, ``lesen._vor_der_grenze_ohne_zeile`` aus) ⇒ 0,0."""
    import backend.services.kanal.lesen as L
    from backend.services.kanal import merken

    if sprengsatz != "gebaut":
        monkeypatch.setattr(L, "_vor_der_grenze_ohne_zeile", lambda *_a: False)
    w = await K.welt(db, monkeypatch)
    assert (await K.setzen(w, K.FELDARTEN["wallbox"][0], {"quelle": "keine", "grund": "fortsetzung"})).get("gespeichert")
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)

    async def ohne_kanalzeilen_ab(ab: datetime):
        await w.db.execute(text("delete from kanal_statistik where start_ts >= :t and kanal_id in "
                                "(select id from kanal where anlage_id=:a)"), {"t": P.ep(ab), "a": w.a.id})
        await w.db.commit()
        merken.invalidiere(w.a.id)
        P.frisch(w)

    await ohne_kanalzeilen_ab(datetime(2026, 11, 1, 5))
    P.UHR.stelle(K.JETZT)
    s0 = (await K.sicht(w, "wallbox_2", [K.N01]))[K.N01]
    await ohne_kanalzeilen_ab(datetime(2026, 10, 31, 23))
    await P.aggregiere(w, K.JETZT, K.N01)
    P.UHR.stelle(K.JETZT)
    s1 = (await K.sicht(w, "wallbox_2", [K.N01]))[K.N01]
    r = await K.tag_neu(w, K.N01)
    P.UHR.stelle(K.JETZT)
    s2 = (await K.sicht(w, "wallbox_2", [K.N01]))[K.N01]
    print("2q P4", sprengsatz, s0, s1, s2, r.get("status"))
    assert s0 == 6.6, s0                                         # echte Zeilen 00–05 Uhr ⇒ Wert bis dort (5 × 1,32)
    if sprengsatz != "gebaut":
        assert s1 == 0.0 and s2 == 0.0, (s1, s2)
        return
    assert s1 is None and s2 is None, (s1, s2, r)


# ── P5: Herbstnacht ───────────────────────────────────────────────────────────────────────────────────────────────────

def _im_fenster_wanduhr(eintraege, je):
    """Sprengsatz «je Wanduhr-Stunde» (Stand 2p): die E-Auto-Regel entscheidet nach dem Beginn der Wanduhr-Stunde (fold 0) —
    in der Herbstnacht gilt für beide 02:00-Zeilen die Entscheidung der ersten."""
    import dataclasses

    from backend.services.snapshot.feld_bis_grenze import stunde_des_eautos

    mit = {e.schluessel: e.zaehlt_in for e in eintraege if e.zaehlt_in and e.schluessel in je}
    if not mit:
        return je

    def _wanduhr(t: int) -> int:
        d = RDT.fromtimestamp(t)
        return int(RDT(d.year, d.month, d.day, d.hour).timestamp())
    return {k: (dataclasses.replace(st, werte=[x if x.change is None or stunde_des_eautos(mit[k], _wanduhr(x.start_ts))
                                               else dataclasses.replace(x, change=0.0) for x in st.werte]) if k in mit else st)
            for k, st in je.items()}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "je_wanduhr_stunde"])
async def test_p5_stunden_herbst_zweite_02_stunde(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox «Keine» in der zweiten 02:20 der Herbstnacht (U + 20 min): ``/stunden`` (E-Mobilität je Stunde) summiert sich
    zum Tag (``/tage`` Wallbox + E-Auto). Sprengsatz «je Wanduhr-Stunde» ⇒ die E-Auto-Stunde 02:00 Winterzeit fehlt
    (Nachmessung 4, P5: Σ Stunden 42,798 gegen Tag 44,298). In UTC gibt es keine zweite 02:xx-Stunde."""
    import backend.services.kanal.stunden_leser as SL
    from backend.api.routes.energie_profil.serien import get_stundenwerte

    if sprengsatz != "gebaut":
        monkeypatch.setattr(SL, "_im_fenster", _im_fenster_wanduhr)
    tag = _herbsttag()
    u = _umstellung(tag)
    g = u + 1200
    s = _ts(tag.year, tag.month, tag.day) - 2 * 86400
    e = (g // STD + 26) * STD
    w = await _welt(db, monkeypatch, s)
    await _fahre(w, s, e, [(g, FID(2))])
    teile = {k: (await K.sicht(w, k, [tag]))[tag] or 0.0 for k in ("wallbox_2", "eauto_5")}
    P.frisch(w)
    r = await get_stundenwerte(w.a.id, tag, w.db)
    await w.db.rollback()
    sigma = P.r3(sum(z.wallbox_kw or 0.0 for z in r.stunden))
    tag_summe = P.r3(sum(teile.values()))
    doppelt = _time.localtime(u - 1).tm_gmtoff != _time.localtime(u).tm_gmtoff and _time.localtime(u).tm_isdst == 0
    print("2q P5 stunden", sprengsatz, tag, teile, sigma, tag_summe, "Herbst" if doppelt else "ohne Nacht")
    if sprengsatz != "gebaut" and doppelt:
        assert sigma < tag_summe - 1.0, (sigma, tag_summe)
        return
    assert abs(sigma - tag_summe) < 0.002, (sigma, tag_summe, teile)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "wanduhr_minus_stunde"])
@pytest.mark.parametrize("versatz", [1200, 4800])
async def test_p5_stand_feld_herbst(db, monkeypatch, stehende_uhr, versatz, sprengsatz):  # noqa: F811
    """Gaszähler (Stand-Feld) «Keine» in der zweiten 02:20 (U + 20 min) bzw. um 03:20 (U + 80 min): ``/tage`` am Tag der
    Grenze = Home Assistant bis zur Grenze. Sprengsatz «Wanduhr minus Stunde» (``_periode_vor`` wie bis 2p: «03:00 − 1 h» auf
    der Wanduhr) ⇒ eine Stunde fehlt (Nachmessung 4, P5: 1,25 statt 1,95 bzw. 1,95 statt 2,45)."""
    import backend.services.ha_statistics_service as HSS

    if sprengsatz != "gebaut":
        monkeypatch.setattr(HSS, "_periode_vor", lambda z, p: HSS._unix(z - p))
    tag = _herbsttag()
    u = _umstellung(tag)
    g = u + versatz
    s = _ts(tag.year, tag.month, tag.day) - 2 * 86400
    e = (g // STD + 26) * STD
    fid, _key, zeig, _ = K.FELDARTEN["stand"]
    w = await _welt(db, monkeypatch, s)
    await _fahre(w, s, e, [(g, fid)])
    a = _ts(tag.year, tag.month, tag.day)
    soll = _ha_bis(w, K.GAS, a, g // STD * STD)
    ist = (await K.sicht(w, zeig, [tag]))[tag]
    doppelt = _time.localtime(u - 1).tm_gmtoff != _time.localtime(u).tm_gmtoff and _time.localtime(u).tm_isdst == 0
    print("2q P5 stand", sprengsatz, versatz, tag, soll, ist, "Herbst" if doppelt else "ohne Nacht")
    if sprengsatz != "gebaut" and doppelt:
        assert ist is not None and ist < soll - 0.3, (ist, soll)
        return
    assert ist is not None and abs(ist - soll) < 0.002, (ist, soll)


def test_p5_periode_vor_der_herbststunde():
    """Der Stand «03:00» der Herbstnacht ist der Stand um 03:00 Winterzeit: die Periode, die dort endet, beginnt eine
    Unix-Stunde früher (02:00 Winterzeit), nicht zwei."""
    from datetime import timedelta as td

    from backend.services.ha_statistics_service import _periode_vor

    tag = _herbsttag()
    u = _umstellung(tag)
    drei = RDT.fromtimestamp(u + STD)                                  # die erste Wanduhr-Stunde nach der zweiten 02:xx
    assert _periode_vor(drei, td(hours=1)) == u, (drei, u)


# ── P1: der Dialog nennt die Tageswerte, die stehen bleiben ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_satz"])
async def test_p1_dialog_nennt_geteilte_tageswerte(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Speicher mit Ladung und Entladung, Tageszeilen-Tage 27.–29.10.: «Daten vor der Änderung löschen» an der Ladung nennt im
    Dialog, dass der gemeinsame Tageswert des Geräts stehen bleibt, ohne Kennung. Sprengsatz «ohne Satz» (Stand 2p) ⇒ der
    Dialog schweigt dazu."""
    import backend.services.feld_loeschen as FL
    from backend.models.investition import Investition

    if sprengsatz != "gebaut":
        async def _leer(*_a, **_k):
            return []
        monkeypatch.setattr(FL, "_satz_geteilt", _leer)
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {K.PV: (v, lambda _e: 0.6), K.PVK: (v, lambda _e: 2.0), K.NB: (v, lambda _e: 0.9),
              "sensor.sp_l": (v, lambda _e: 0.5), "sensor.sp_e": (v, lambda _e: 0.3)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": K.PV, "pvk": K.PVK}, mqtt=False)
    db.add(Investition(id=7, anlage_id=w.a.id, typ="speicher", bezeichnung="Akku", parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["7"] = {"felder": {
        "ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.sp_l"},
        "entladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.sp_e"}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": K.NB}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, P.START, K.WECHSEL.replace(minute=0))
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(K.KANAL_AB)})
    await db.commit()
    for d in (date(2026, 10, 27), K.D28, K.D29):
        await P.aggregiere(w, K.WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(K.WECHSEL)
    P.frisch(w)
    p = await K.pruefen(w, "inv_energy_7_ladung_kwh", {"quelle": "keine"})
    saetze = (p.get("loeschen") or {}).get("saetze") or []
    print("2q P1 Dialog", sprengsatz, saetze)
    treffer = [x for x in saetze if "nur einen gemeinsamen Tageswert gespeichert" in x]
    if sprengsatz != "gebaut":
        assert not treffer, saetze
        return
    assert len(treffer) == 1 and "«Akku · " in treffer[0] and "batterie_" not in treffer[0], saetze
    assert treffer[0].startswith("An ") and "27.10.2026" in treffer[0], treffer      # Berlin gemessen: «An 2 Tagen (27.10. … 28.10.)»


# ── Wortlaut des Dialogs (Gernot 26.11.2026) ─────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "alter_wortlaut"])
def test_wortlaut_antwort_bleiben(monkeypatch, sprengsatz):
    """Antwort 1 bei einem Sensor aus Home Assistant: «Bisherige Werte bleiben — ab 22.11.2026 10:00 Uhr zählt der neue Sensor»
    (Zeitpunkt vom Backend); ohne bekannten Zeitpunkt «Bisherige Werte bleiben» ohne Zusatz. Sprengsatz «alter Wortlaut» ⇒ der
    Satz nennt keinen Zeitpunkt."""
    import backend.services.zuordnung_wechsel.bleiben as B

    if sprengsatz != "gebaut":
        monkeypatch.setattr(B, "ANTWORT_BLEIBEN_AB", "Bisherige Werte bleiben — eedc behält die Werte vor dem ersten Wert, den "
                                                     "Home Assistant für den neuen Sensor führt")
    mit = B._antwort(B.LAGE_WERTE_DAVOR, kopf=[], seit=datetime(2026, 11, 22, 10))["antwort"]
    ohne = B._antwort(B.LAGE_HA_NICHT_ERREICHBAR, kopf=[])["antwort"]
    print("2q Wortlaut", sprengsatz, mit, "|", ohne)
    assert ohne == "Bisherige Werte bleiben"
    if sprengsatz != "gebaut":
        assert "22.11.2026" not in mit
        return
    assert mit == "Bisherige Werte bleiben — ab 22.11.2026 10:00 Uhr zählt der neue Sensor"
