"""«Ein Sensor je Feld», Abschnitt 2l — **die Wallbox am Tag des Wechsels auf «Keine» stundengenau** (H29/H31, Entscheid
Gernot «ab dem Wechsel zählt der E-Auto-Zähler»; dazu M2 und M3 der dritten Nachmessung). Proben mit Sprengsatz.

**Regel** (``snapshot/feld_bis_grenze.zaehlt_das_eauto``, einmal): in der E-Mob-Kategorie gehört jede Stunde, in der die Wallbox
nach der Regel-Null steht, dem E-Auto, jede andere der Wallbox — kein Vormittag doppelt, keine Ladung verloren. Die Wallbox-Regel
antwortet dreiwertig (``komponenten_beitraege.wallbox_deckung``: ``deckt`` / ``bis_grenze`` / ``nicht``); bei ``bis_grenze`` steht
das E-Auto mit seinen Spannen in der Auswahl (``TabellenEintrag.zaehlt_in``) und zählt in der Kategorie nur dort. Sein eigener
Zähler (``kanal/feld_leser``) zeigt, was Home Assistant führt. Die Ladeblöcke bleiben in Stufe 3 (``WallboxDeckung.stufe3``), der
Monat der Grenze trägt die E-Auto-Ladung nach dem Wechsel (M2). Die Spanne hat zwei Enden: nach einer späteren Zuordnung eines
Sensors B bleiben die Tage der Spanne, wie sie waren, und am Tag, an dem B beginnt, zählt das E-Auto bis zur ersten Stunde von B (M3).

**Welt** wie ``test_ein_sensor_je_feld_2i.py`` (Wallbox 1,32 kWh/h, E-Auto 5 mit eigenem Ladezähler 1,5 kWh/h); hier mit frei
wählbarem Beginn und Wechsel (``welt``). Soll Probe-Welt 01.11. (Wechsel 10:20): Wallbox 13,2 (Stunden 0–9) + E-Auto 21,0
(Stunden 10–23, 14 × 1,5); 31.10. Wallbox 31,68; 02.11. E-Auto 36,0.

Läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland`` (stehende Uhr). Die Winterzeit-Lage gilt nur in Berlin
(die Umstellung ist eine Berliner Nacht); in den anderen Zonen ist es ein gewöhnlicher Tag mit derselben Regel.

Schwesterdateien: test_ein_sensor_je_feld_2i.py (Regel-Null, Wallbox je Tag), test_ein_sensor_je_feld_keine.py (Welt-Helfer).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2i as T
import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

EA, EA2, EINSP = "sensor.ea", "sensor.ea2", "sensor.einsp"
WB_FID, WB_KEY = K.FELDARTEN["wallbox"][0], K.FELDARTEN["wallbox"][1]
D31, N01, N02, N03 = K.D31, K.N01, K.N02, date(2026, 11, 3)


async def welt(db, monkeypatch, start: datetime = None, wechsel: datetime = K.WECHSEL, *, zweites_auto: bool = False,
               ohne_auto: bool = False, wb_neu_ab: datetime = None):
    """Die Welt von ``T.welt`` mit frei wählbarem Beginn/Wechsel; ``zweites_auto``: E-Auto 6 mit Ladezähler 0,7 kWh/h;
    ``ohne_auto``: kein E-Auto (Wallbox allein); ``wb_neu_ab``: Statistik des späteren Wallbox-Sensors B ab dann."""
    from backend.models.investition import Investition

    start = start or P.START
    v = P.ep(start) - 5 * P.STUNDE
    raten = {K.WB: 1.32, K.PV: 0.6, K.WP: 0.8, K.NB: 0.9, K.GAS: 0.5, EINSP: 0.2, K.PVK: 2.0,
             **({} if ohne_auto else {EA: 1.5}), **({EA2: 0.7} if zweites_auto else {})}
    serien = {e: (v, (lambda _e, r=r: r)) for e, r in raten.items()}
    serien[K.WB_NEU] = (P.ep(wb_neu_ab) if wb_neu_ab else v, lambda _e: 1.1)
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=False)
    autos = [] if ohne_auto else [(5, EA)] + ([(6, EA2)] if zweites_auto else [])
    for i, typ, bez in ((4, "waermepumpe", "WP"), (9, "sonstiges", "Gas"), *((i, "e-auto", f"Auto {i}") for i, _s in autos)):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    inv = a.sensor_mapping["investitionen"]
    inv["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": K.WP}}}
    inv["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": K.GAS}}}
    for i, s in autos:
        inv[str(i)] = {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": s}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": K.NB}
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": EINSP}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, start, wechsel.replace(minute=0))
    P.UHR.stelle(wechsel)
    w.ha_bis(P.ep(wechsel.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


async def keine(w, ende: datetime, jetzt: datetime) -> datetime:
    """«Keine» mit «bleiben» an der Wallbox, danach Stunden- und Nachtläufe bis ``ende``. Returns: die Grenze."""
    r = await K.setzen(w, WB_FID, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    grenze = max(datetime.fromisoformat(x[0]) for x in await K.zeilen(w, WB_KEY))
    await P.betrieb_bis(w, grenze, ende)
    P.UHR.stelle(jetzt)
    return grenze


async def stunden(w, d: date) -> list:
    from backend.api.routes.energie_profil.serien import get_stundenwerte

    P.frisch(w)
    r = await get_stundenwerte(w.a.id, d, w.db)
    await w.db.rollback()
    return [z.wallbox_kw for z in r.stunden]


async def eigener_zaehler(w, key: str, d: date):
    """Der eigene Zähler eines Felds im Kalendertag (``kanal/feld_leser`` — *Cockpit → Tag* je Zähler, laufender Monat je
    Feld, Vorschlag)."""
    from backend.services.kanal.feld_leser import kanal_feldwerte

    P.frisch(w)
    r = await kanal_feldwerte(w.db, w.a.id, [key], datetime.combine(d, datetime.min.time()),
                              datetime.combine(d + timedelta(days=1), datetime.min.time()))
    await w.db.rollback()
    return P.r3(r.get(key))


async def bloecke(w, von: datetime, bis: datetime) -> tuple:
    r = (await w.db.execute(text("select count(*), coalesce(sum(kwh), 0) from emob_ladebloecke where anlage_id = :a "
                                 "and ende > :v and ende <= :b"), {"a": w.a.id, "v": str(von), "b": str(bis)})).first()
    await w.db.rollback()
    return r[0], P.r3(r[1])


async def laufender_monat(w) -> float:
    from backend.api.routes.aktueller_monat import get_aktueller_monat

    P.frisch(w)
    r = await get_aktueller_monat(w.a.id, 2026, 11, w.db)
    await w.db.rollback()
    return P.r3(r.emob_ladung_kwh)


async def lts_tag(w, d: date) -> dict:
    """Der HA-LTS-Weg des Tagesweges (``lts_aggregator.lts_tagestabelle``): E-Mob je Schlüssel und die Fahrzeug-Sprünge."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.snapshot.lts_aggregator import lts_tagestabelle

    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    t = await lts_tagestabelle(a, invs, d, zusatz_schluessel=[EA], db=w.db)
    await w.db.rollback()
    komp = {k: P.r3(v) for k, v in (t.komponenten_kwh or {}).items() if k.startswith(("wallbox_", "eauto_"))}
    return {"komp": komp, "sprung": P.r3(sum(dl for dl, _n in (t.zusatz_slots or {}).get(EA, {}).values()))}


def zweiwertig(m) -> None:
    """Sprengsatz «Antwort zweiwertig» (Stand 2j): der Eintrag der Wallbox trägt am Tag der Grenze keine Spannen — sie deckt
    den ganzen Tag wie davor, das E-Auto fehlt."""
    import backend.services.snapshot.feld_bis_grenze as G

    m.setattr(G, "spannen_am_eintrag", lambda _cfg: ())


# ── 1. Tag der Grenze je Sicht ────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "zweiwertig"])
async def test_tag_der_grenze_je_sicht(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """01.11. (Wechsel 10:20): ``/tage`` Wallbox 13,2 + E-Auto 21,0; ``/stundenwerte`` Stunden 0–9 je 1,32, 10–23 je 1,5,
    Σ Stunden = Σ Teile = 34,2; *Cockpit → Tag* E-Mob 34,2 mit E-Auto-Zeile 21,0; der eigene Zähler des E-Autos 36,0 (= HA,
    ganzer Tag); HA-LTS-Weg: das E-Auto zählt nur die Slots ab der Grenze, die Fahrzeug-Sprünge bleiben ungeschnitten.
    31.10. und 02.11. wie in 2i. Sprengsatz «zweiwertig» ⇒ E-Auto am 01.11. «—», E-Mob 13,2."""
    w = await T.welt(db, monkeypatch)
    if sprengsatz == "zweiwertig":
        zweiwertig(monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    wb = await K.sicht(w, "wallbox_2", [D31, N01, N02])
    ea = await K.sicht(w, "eauto_5", [D31, N01, N02])
    td = await T.tag_detail_emob(w, N01)
    st = await stunden(w, N01)
    summe, n, teile = await T.stunden_und_teile(w, N01, "wallbox")
    eigen = await eigener_zaehler(w, "inv:5:ladung_kwh", N01)
    lts = await lts_tag(w, N01)
    print("2l je Sicht", sprengsatz, wb, ea, P.r3(td.get("emob_ladung_kwh")), st, (summe, n, teile), eigen, lts)
    assert eigen == 36.0, eigen                                     # der eigene Zähler bleibt in jeder Lage HA
    if sprengsatz == "zweiwertig":
        assert ea[N01] is None and P.r3(td.get("emob_ladung_kwh")) == 13.2, (ea, td)
        return
    assert wb == {D31: 31.68, N01: 13.2, N02: 0.0} and ea == {D31: None, N01: 21.0, N02: 36.0}, (wb, ea)
    assert st == [1.32] * 10 + [1.5] * 14 and (summe, n, teile) == (34.2, 24, 34.2), (st, summe, n, teile)
    assert P.r3(td.get("emob_ladung_kwh")) == 34.2, td
    assert {z["investition_id"]: P.r3(z["ladung_kwh"]) for z in td["emob_heute"]} == {2: 13.2, 5: 21.0}, td["emob_heute"]
    # Slot-Tag [31.10. 23:00, 01.11. 23:00): Wallbox Slots 0–10 (11 × 1,32), E-Auto Slots 11–23 (13 × 1,5); Sprünge 24 × 1,5.
    assert lts == {"komp": {"wallbox_2": 14.52, "eauto_5": 19.5}, "sprung": 36.0}, lts


# ── 2. Lagen der Grenze: volle Stunde, Mitternacht, Winterzeit-Nacht ─────────────────────────────────────────────────

LAGEN = {
    "volle_stunde": (datetime(2026, 10, 28), datetime(2026, 11, 1, 10, 0)),
    "mitternacht": (datetime(2026, 11, 1), datetime(2026, 11, 5, 23, 20)),
    "winterzeit_nacht": (datetime(2026, 10, 21), datetime(2026, 10, 25, 3, 20)),
}


def _stunden_des_tags(d: date, von: int, bis: int) -> int:
    """Die echten Stunden (Unix-Zeit, auch am Umstellungstag) des Kalendertags ``d`` in ``[von, bis)``."""
    a, b = (P.ep(datetime.combine(x, datetime.min.time())) for x in (d, d + timedelta(days=1)))
    return max(0, min(b, bis) - max(a, von)) // P.STUNDE


@pytest.mark.parametrize("lage", list(LAGEN))
async def test_lagen_jede_stunde_genau_einmal(db, monkeypatch, stehende_uhr, lage):  # noqa: F811
    """Je Kalendertag um die Grenze: keine Stunde zählt doppelt — die Wallbox (1,32) bis zu der Stunde, in der sie steht,
    danach nur das E-Auto (1,5); das E-Auto zählt genau die echten Stunden ab dieser Stunde (``/tage`` = HA des E-Autos ab
    Grenze − 1 h), Σ Stunden = Σ Teile; der eigene Zähler des E-Autos zeigt jeden Tag den ganzen Tag (HA). Wallbox und
    E-Auto ergeben zusammen alle Stunden des Tags — Abschnitt 2m (M5): auch die 25 der Herbstnacht (Wallbox 5,28 = HA bis
    03:00, E-Auto 31,5; in ``/stundenwerte`` trägt der Slot der Doppelstunde zwei Wallbox-Stunden)."""
    start, wechsel = LAGEN[lage]
    w = await welt(db, monkeypatch, start, wechsel)
    ende = datetime.combine(wechsel.date() + timedelta(days=2), datetime.min.time()) + timedelta(hours=3)
    g = await keine(w, ende, ende + timedelta(minutes=20))
    for d in (wechsel.date() - timedelta(days=1), wechsel.date(), wechsel.date() + timedelta(days=1)):
        st = await stunden(w, d)
        wb = (await K.sicht(w, "wallbox_2", [d]))[d] or 0.0
        ea = (await K.sicht(w, "eauto_5", [d]))[d] or 0.0
        eigen = await eigener_zaehler(w, "inv:5:ladung_kwh", d)
        summe, _n, teile = await T.stunden_und_teile(w, d, "wallbox")
        werte = [x for x in st if x is not None]
        n_ea = _stunden_des_tags(d, P.ep(g) - P.STUNDE, P.ep(ende) + 10 * 86400)
        print("2l Lage", lage, d, st, wb, ea, eigen, n_ea)
        n_wb = len(werte) - werte.count(1.5)
        assert set(werte[:n_wb]) <= {1.32, 2.64} and werte[n_wb:] == [1.5] * (len(werte) - n_wb), st   # Wallbox, dann E-Auto
        assert P.r3(ea) == P.r3(n_ea * 1.5) and summe == teile == P.r3(wb + ea), (ea, n_ea, summe, teile)
        n_tag = _stunden_des_tags(d, 0, 2 ** 40)
        assert eigen == P.r3(n_tag * 1.5), eigen
        assert len(werte) == 24 and P.r3(wb) == P.r3((n_tag - n_ea) * 1.32), (st, wb, n_tag)       # 2m: auch an 23/25 h


# ── 3. Wallbox mit zwei E-Autos · Wallbox ohne E-Auto ─────────────────────────────────────────────────────────────────


async def test_wallbox_mit_zwei_e_autos(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Beide E-Autos zählen am Tag der Grenze ab der Stunde, in der die Wallbox steht: 01.11. E-Auto 5 21,0 (14 × 1,5),
    E-Auto 6 9,8 (14 × 0,7); jede Stunde ab 10 Uhr 2,2, davor 1,32."""
    w = await welt(db, monkeypatch, zweites_auto=True)
    await keine(w, K.ENDE, K.JETZT)
    ea5 = (await K.sicht(w, "eauto_5", [N01, N02]))
    ea6 = (await K.sicht(w, "eauto_6", [N01, N02]))
    st = await stunden(w, N01)
    print("2l zwei Autos", ea5, ea6, st)
    assert ea5 == {N01: 21.0, N02: 36.0} and ea6 == {N01: 9.8, N02: 16.8}, (ea5, ea6)
    assert st == [1.32] * 10 + [2.2] * 14, st


async def test_wallbox_ohne_e_auto_unveraendert(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox ohne E-Auto: wie in 2i/2j — 01.11. 13,2 (Stunden 0–9), danach 0; keine Ladeblöcke."""
    w = await welt(db, monkeypatch, ohne_auto=True)
    await keine(w, K.ENDE, K.JETZT)
    wb = await K.sicht(w, "wallbox_2", [D31, N01, N02])
    st = await stunden(w, N01)
    bl = await bloecke(w, datetime(2026, 10, 1), datetime(2026, 12, 1))
    print("2l ohne Auto", wb, st, bl)
    assert wb == {D31: 31.68, N01: 13.2, N02: 0.0} and st == [1.32] * 10 + [0.0] * 14 and bl == (0, 0.0), (wb, st, bl)


# ── 4. Laufender Tag ──────────────────────────────────────────────────────────────────────────────────────────────────


async def test_tag_der_grenze_als_laufender_tag(db, monkeypatch, stehende_uhr):  # noqa: F811
    """«Keine» um 10:20, Stundenläufe mit Heute-Aggregation bis 16:00: der laufende Tag zeigt Wallbox 13,2 und E-Auto ab
    10 Uhr (bis zur letzten vollen Stunde), *Cockpit → Tag* die Summe; der eigene Zähler des E-Autos den ganzen Tag bis dahin."""
    w = await T.welt(db, monkeypatch)
    r = await K.setzen(w, WB_FID, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, K.GRENZE, datetime(2026, 11, 1, 16), heute=True)
    wb = (await K.sicht(w, "wallbox_2", [N01]))[N01]
    ea = (await K.sicht(w, "eauto_5", [N01]))[N01]
    td = P.r3((await T.tag_detail_emob(w, N01)).get("emob_ladung_kwh"))
    eigen = await eigener_zaehler(w, "inv:5:ladung_kwh", N01)
    print("2l laufender Tag", wb, ea, td, eigen)
    assert wb == 13.2 and ea is not None and ea > 0 and td == P.r3(wb + ea), (wb, ea, td)
    assert eigen is not None and P.r3(eigen - ea) == P.r3(10 * 1.5), (eigen, ea)       # der Vormittag nur im eigenen Zähler


# ── 5. Der eigene Zähler des E-Autos: Null nur in der Kategorie ───────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "null_in_jedem_leser"])
async def test_eigener_zaehler_des_e_autos_bleibt_ha(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Die Stunden vor der Grenze fehlen dem E-Auto NUR in der E-Mob-Kategorie; sein eigener Zähler zeigt am Tag der Grenze
    36,0 (= HA). Sprengsatz «Null des E-Auto-Kanals in jedem Leser» (der Kanal des E-Autos steht bis zur Grenze, als hätte
    eedc dort eine 0 geschrieben) ⇒ der eigene Zähler verlöre den Vormittag (21,0 statt 36,0)."""
    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    if sprengsatz == "null_in_jedem_leser":
        # Die Zeilen 01.11. 00:00 … 10:00 (Beginn 31.10. 23:00 … 01.11. 09:00) tragen den Stand um 10:00 — der Zähler «steht».
        await w.db.execute(text(
            "update kanal_statistik set sum = (select s2.sum from kanal_statistik s2 where s2.kanal_id = kanal_statistik.kanal_id "
            "and s2.start_ts = :g) where kanal_id = (select id from kanal where anlage_id = :a and key = 'inv:5:ladung_kwh') "
            "and start_ts >= :n and start_ts < :g"),
            {"a": w.a.id, "n": P.ep(datetime(2026, 10, 31, 23)), "g": P.ep(datetime(2026, 11, 1, 9))})
        await w.db.commit()
    eigen = await eigener_zaehler(w, "inv:5:ladung_kwh", N01)
    ea = (await K.sicht(w, "eauto_5", [N01]))[N01]
    print("2l eigener Zähler", sprengsatz, eigen, ea)
    assert ea == 21.0, ea
    if sprengsatz == "null_in_jedem_leser":
        assert eigen == 21.0, eigen           # der eigene Zähler verlöre den Vormittag (HA: 36,0)
        return
    assert eigen == 36.0, eigen


# ── 6. M2 — der Monat der Grenze trägt die E-Auto-Ladung nach dem Wechsel ─────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "stufe3_ohne_keine"])
async def test_monat_der_grenze_traegt_e_auto_nach_dem_wechsel(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Ladeblöcke bilden sich auch nach dem Wechsel (die Kategorie trägt dort die E-Auto-Stunden, die Sprünge kommen vom
    E-Auto-Zähler): November-Blöcke und laufender Monat (*Cockpit → Jahr*) gleich wie ohne «Keine». Sprengsatz «Stufe 3 nur
    mit Wallbox-Zähler» (Stand 2j, ``stufe3`` = ``art != nicht``) ⇒ ab 02.11. keine Blöcke, der Monat verliert die Ladung."""
    import backend.services.snapshot.komponenten_beitraege as KB

    if sprengsatz == "stufe3_ohne_keine":
        monkeypatch.setattr(KB.WallboxDeckung, "stufe3", property(lambda self: self.art != KB.NICHT))
    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    bl = await bloecke(w, datetime(2026, 11, 2), datetime(2026, 11, 3))
    lm = await laufender_monat(w)
    print("2l M2", sprengsatz, bl, lm)
    if sprengsatz != "gebaut":
        assert bl[0] == 0 and lm != 70.5, (bl, lm)
        return
    # Die Sprünge des 02.11. sind 24 × 1,5. Teil 2s (Q1): der Monat des Wechsels nimmt die Tage, ohne Ladeblöcke — das E-Auto
    # mit eigenem Zähler trägt seine Messung über alle 51 Stunden (76,5; bis 2r 70,5 aus den Blöcken bis zum Vortag).
    assert bl == (24, 36.0) and lm == P.r3(51 * 1.5), (bl, lm)


# ── 7. M3 — die Spanne hat zwei Enden ─────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ein_ende"])
async def test_spanne_hat_zwei_enden(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox A auf «Keine» am 01.11. 10:20; Sensor B führt Statistik ab 03.11. 09:00 und wird am 04.11. 10:20 zugeordnet.
    Nach der Zuordnung bleibt 02.11. wie davor (E-Auto 36,0, Wallbox 0); am 03.11. zählt das E-Auto bis zur ersten Stunde
    von B, ab dann die Wallbox (B, 1,1) — jede Stunde genau einmal. Sprengsatz «ein Ende» (die Zuordnung des Tags kennt nur
    Felder, die heute auf «Keine» stehen, Stand 2j) ⇒ 02.11. E-Auto «—»."""
    import backend.services.snapshot.feld_bis_grenze as G

    w = await welt(db, monkeypatch, wb_neu_ab=datetime(2026, 11, 3, 9))
    await keine(w, datetime(2026, 11, 4, 10), datetime(2026, 11, 4, 10, 20))
    vor = (await K.sicht(w, "eauto_5", [N02, N03]), await K.sicht(w, "wallbox_2", [N02, N03]))
    r = await K.setzen(w, WB_FID, {"quelle": "ha_app", "entity_id": K.WB_NEU, "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, datetime(2026, 11, 4, 11), datetime(2026, 11, 6, 3))
    P.UHR.stelle(datetime(2026, 11, 6, 3, 20))
    if sprengsatz == "ein_ende":
        echt = G.mapping_am_tag

        def _ein_ende(mapping, grenzen, datum):
            from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY, quellen_aus_mapping
            q = quellen_aus_mapping(mapping or {})
            return echt(mapping, {k: v for k, v in (grenzen or {}).items() if (q.get(k) or (None,))[0] == QUELLE_KEINE_ENERGY},
                        datum)
        monkeypatch.setattr(G, "mapping_am_tag", _ein_ende)
    ea = await K.sicht(w, "eauto_5", [N02, N03])
    wb = await K.sicht(w, "wallbox_2", [N02, N03])
    st = await stunden(w, N03)
    print("2l M3", sprengsatz, vor, ea, wb, st)
    if sprengsatz == "ein_ende":
        assert ea[N02] is None, ea
        return
    assert vor[0][N02] == 36.0 and ea[N02] == 36.0 and wb[N02] == 0.0, (vor, ea, wb)
    werte = [x for x in st if x is not None]
    assert len(werte) == 24 and all(x in (1.5, 1.1) for x in werte), st
    n_ea = werte.count(1.5)
    assert werte == [1.5] * n_ea + [1.1] * (24 - n_ea), st
    assert P.r3(ea[N03]) == P.r3(n_ea * 1.5) and P.r3(wb[N03]) == P.r3((24 - n_ea) * 1.1), (ea, wb, st)


# ── 8. Daten-Checker: kein neuer Fehl-Befund am Tag der Grenze ────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "doppelzaehlung_ohne_grenze"])
async def test_checker_kein_fehl_befund_am_tag_der_grenze(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Am Tag der Grenze tragen Wallbox (13,2) und E-Auto (21,0) getrennte Stunden — die Warnungen nach dem Wechsel sind
    dieselben wie davor. Sprengsatz «Doppelzählung kennt die Grenze nicht» (``emob._ohne_tag_der_grenze`` ohne Wirkung) ⇒
    Befund ``emob_doppelzaehlung_tage`` am 01.11. («Wallbox 13,2 + E-Auto 21,0»)."""
    import backend.services.daten_checker.emob as EM

    if sprengsatz != "gebaut":
        async def _alle(_db, _anlage, befunde):
            return befunde
        monkeypatch.setattr(EM, "_ohne_tag_der_grenze", _alle)
    w = await T.welt(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    vor = await T.befunde(w)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    nach = await T.befunde(w)
    print("2l Checker", sprengsatz, vor, nach)
    if sprengsatz != "gebaut":
        assert nach.get("emob_doppelzaehlung_tage") == 1, nach
        return
    # Nachtrag N7 (Q2, 28.11.2026): «Tageswerte fehlen» für den 26.10. geht in «… wird nicht neu gebildet» über (der Tag ist
    # gehalten und steht seit N7 im Vermerk; Begründung in ``test_ein_sensor_je_feld_2i.py::test_checker_ohne_fehl_befund``).
    gehalten = {"tageswerte_fehlen_tag", "tageswerte_fehlen_tage"}
    assert nach == {k: v for k, v in vor.items() if k not in gehalten}, (vor, nach)
