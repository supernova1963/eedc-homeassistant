"""«Ein Sensor je Feld» (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Abschnitt 1, Maßstab M4) — Proben mit
Sprengsatz für die Lagen, die Abschnitt 0 nicht gemessen hat (Bericht `BAU-EIN-SENSOR-JE-FELD-2026-11-24.md`, «Nicht gemessen»).

Welt und Helfer aus ``test_ein_sensor_je_feld_proben.py`` (E) und ``test_sensorwechsel_wegb_loeschen_proben.py`` (P): HA-Attrappe
(eine Zeile erst, wenn ihre Stunde vorbei ist), stehende Uhr, echter Stundenlauf zu :05, Nachtlauf 00:15/02:15, Wechsel über
die **Feld-Route «Bisherige Werte bleiben»** (legt den Einzug an, der Lauf läuft nach dem Commit). Wallbox ``inv:2:ladung_kwh``:
A = ``sensor.wb`` 1,32 kWh/h (Statistik ab 30.09. 19:00), B = ``sensor.wb_neu`` 1 100 Wh/h (Statistik ab T1). Art ``bestand``:
die Sicht liest die Tageszeile (Fenster Vortag 23:00 bis 23:00); Art ``kanal``: PV, Netzbezug, Einspeisung dazu ⇒ Kanal-Tag
(Kalendertag).

**1. Mitschrift ``sensor_snapshots:`` vor T1** (wie Lab ``inv:50``/``inv:58``): Betrieb ab 27.10. mit A; am 01.11. 10:20 trägt der
Kanal des Felds nur die Mitschrift aus den gespeicherten Ständen (Familie ``mitschrift``, ``sensor_snapshots:inv:2:ladung_kwh``,
ab 26.10. 23:00), dann «bleiben» auf B (T1 = 29.10. 10:00). Danach berichtigt HA A (+5 kWh ab 28.10. 12:00).
Soll (L1, L3, L4): Quellen ``eingefroren:sensor_snapshots:…`` → ``spiegel sensor.wb_neu`` ab T1; eine gültige Zeile
(``eingefroren``, 29.10. 11:00); 27./28.10. 24 × 1,32 = **31,68**; 29.10. bestand 11 × 1,32 + 13 × 1,1 = **28,82**, kanal
10 × 1,32 + 14 × 1,1 = **28,6**; Kanalzeilen vor T1 und Stände bis T1 vor der Route = nach jedem Lauf (Nachtlauf, «Tag neu
aggregieren», Bereich, Konsistenzlauf, «Aus Home Assistant neu übernehmen», Nachfüllen beim Start). Sprengsatz: bestand — Zeile
nennt wieder A ⇒ 28.10. **36,68**; kanal — Marke wieder ``spiegel sensor.wb`` ⇒ **36,68**.

**2. A → B → A** (Konzept §6 Nr. 9): «bleiben» auf B am 01.11. 10:20 (Einzug, T1_B 29.10. 10:00), «bleiben» zurück auf A am 02.11.
10:20. Soll nach L1–L3: T1_A = 30.09. 19:00 = die erste Kanalzeile ⇒ vor T1_A hat eedc nichts ⇒ **keine Zeile, keine Marke**, A gilt
für alle Zeit: Quelle ``spiegel sensor.wb`` ab 30.09. 19:00 (Versatz 0), 27.10.–01.11. je **31,68** in Kanal und Tageszeile, keine
gültige Zeile nennt B. Sprengsatz (Kanal): Einzug ohne Wirkung ⇒ 30.10. **26,4**. Tageszeile (Entscheid H4): ``test_2_aba_zeit_von_b_ersetzt``.

**3. Herbst-Zeitumstellung am Tag von T1** (25.10.2026): T1 = 00:00, 01:00 bzw. 02:00 UTC (Berlin 02:00 Sommerzeit, 02:00
Winterzeit, 03:00; UTC 00, 01, 02 Uhr; Auckland 13, 14, 15 Uhr — immer am 25.10.). Soll je Zone aus den Zahlen der Welt:
Tag = n_vor × 1,32 + (n − n_vor) × 1,1 mit n = Stunden des Tags bzw. Fensters (Berlin 25) und n_vor = Stunden vor T1 — Berlin
Kanal-Tag **27,94 · 28,16 · 28,38**, Tageszeile **28,16 · 28,38 · 28,6**; 24.10. 31,68, 26.10. 26,4; Stände ab T1 + 1 h = HAs Summe
von B (1,1 · 2,2 · 3,3; Doppelstunde: die spätere Zeile), Stände vor T1 unverändert; Stunde T1 im Kanal Zuwachs **1,1** (keine
Sprungmenge). Sprengsatz: Versatz der Quelle B auf 0 ⇒ Stunde T1 und Kanal-Tag springen. Doppelte Stunde an T1: Entscheide H9/H10,
Sprengsätze in ``test_3_herbst_sprengsatz``.

**4. Wärmepumpe mit Betriebsart-Sensor aus Home Assistant** (``climate.wp``, Zustandsverlauf: ``heat`` ab 00:00, ``warmwasser`` ab
12:00), PV-Leistung ``sensor.pv_w`` 600 W (bleibt, trägt die Kurve), WP-Leistung ``sensor.wp_w_alt`` 800 W, am 29.10. 10:20 getauscht
auf ``sensor.wp_w_neu`` 1 200 W (Statistik ab 29.10. 10:00); mit Stromzähler ``sensor.wp`` 0,8 kWh/h bzw. ohne. Soll 27./28.10.:
Slot 0 = [Vortag 23, 24) Warmwasser, Slots 1–12 Heizen ⇒ Heizen 12 × 0,8 = **9,6**, Warmwasser **9,6**, Tages-Strom **19,2** —
vorher = nachher bei Nachtlauf, «Tag neu aggregieren» und Bereich; am 29.10. (Mischtag, Entscheid H-A (c)) mit Stromzähler der
gemessene Tageswert **19,2**. Sprengsatz: Mischung des Leistungsverlaufs aus ⇒ «Tag neu aggregieren» 28.10. verliert die Aufteilung.

Die Datei liest keine Wanduhr (stehende Uhr) und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_proben.py (Welt und Kern-Proben), test_ein_sensor_je_feld_feldarten.py (Feldarten),
test_ein_sensor_je_feld_halte.py (Halte H1, H2, H11).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

WB, WB_NEU, KEY, FID, HIST = E.WB, E.WB_NEU, E.KEY, E.FID, E.HIST
D27, D28, D29, D30, D31 = date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31)
N01 = date(2026, 11, 1)


# ── Helfer ───────────────────────────────────────────────────────────────────────────────────────────────────────────

async def grundwelt(db, monkeypatch, tmp_path, art: str, serien: dict):
    """Anlage mit Wallbox (A zugeordnet) und WP-Investition; bei ``kanal`` dazu PV, Netzbezug, Einspeisung."""
    from backend.models.investition import Investition
    from backend.services.zuordnung_wechsel import einzug

    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: tmp_path / "sicherung-sensoruebernahme")
    serien = dict(serien)
    if art == "kanal":
        serien.update({E.PV: (HIST, lambda _e: 0.6), E.NB: (HIST, lambda _e: 0.9), E.ES: (HIST, lambda _e: 0.45)})
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": WB, **({"pv": E.PV} if art == "kanal" else {})}, mqtt=False)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[WB_NEU]})
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    if art == "kanal":
        a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": E.NB}
        a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": E.ES}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", E._ohne_boerse)
    return w


async def bleiben(w, zeit: datetime, eid: str) -> None:
    """«Bisherige Werte bleiben» über die Feld-Route; der Einzug läuft nach dem Commit."""
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    P.UHR.stelle(zeit)
    w.ha_bis(P.ep(zeit.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    await set_feld_quelle(w.a.id, FID, QuelleSetRequest(quelle="ha_app", entity_id=eid, grund="fortsetzung"), w.db)
    await P.laeufe()
    P.frisch(w)


async def sichere(w) -> None:
    for t in E.TABS:
        await w.db.execute(text(f"drop table if exists _bak_{t}"))
        await w.db.execute(text(f"create table _bak_{t} as select * from {t}"))
    await w.db.commit()


async def zurueck(w, uhr: datetime) -> None:
    from backend.services.kanal import merken

    for t in E.TABS:
        await w.db.execute(text(f"delete from {t}"))
        await w.db.execute(text(f"insert into {t} select * from _bak_{t}"))
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    P.UHR.stelle(uhr)


async def abfrage(w, sql: str, **werte) -> list:
    r = (await w.db.execute(text(sql), werte)).all()
    await w.db.rollback()
    return [tuple(x) for x in r]


async def quellen(w) -> list:
    return await abfrage(w, "select q.gueltig_ab, q.familie, q.statistic_id, q.offset from kanal_quelle q join kanal k on "
                            "k.id=q.kanal_id where k.key=:k order by q.gueltig_ab", k=KEY)


async def gueltige_zeilen(w) -> list:
    return await abfrage(w, "select ab_ts, vorher, nachher from zuordnung_wechsel where sensor_key=:k and aufgehoben_durch is "
                            "null order by ab_ts", k=KEY)


async def kanal_werte(w) -> dict[int, float]:
    """``{start_ts: sum + offset}`` des Felds (Offset der Quelle, die an der Stunde gilt)."""
    qs = sorted((g, o or 0.0) for g, _f, _s, o in await quellen(w))
    rows = await abfrage(w, "select s.start_ts, s.sum from kanal_statistik s join kanal k on k.id=s.kanal_id where k.key=:k "
                            "and s.sum is not null order by s.start_ts", k=KEY)
    return {t: round(s + next((o for g, o in reversed(qs) if g <= t), 0.0), 6) for t, s in rows}


async def staende(w) -> dict[str, float]:
    return {str(z)[:16]: round(v, 6) for z, v in await abfrage(w, "select zeitpunkt, wert_kwh from sensor_snapshots where "
                                                                  "sensor_key=:k order by zeitpunkt", k=KEY)}


async def tage(w, tage_: list[date]) -> dict:
    return {d: (await E.sicht(w, d)).get("wallbox_2") for d in tage_}


async def laeufe_einzug(w) -> list[dict]:
    import json

    werte = [v if isinstance(v, dict) else json.loads(v)
             for (v,) in await abfrage(w, "select value from settings where key like 'korrektur_lauf:%'")]
    return [z for z in werte if (z.get("fuellen") or {}).get("art") == "einzug"]


# ── 1. Mitschrift ``sensor_snapshots:`` vor T1 ─────────────────────────────────────────────────────────────────────

async def mitschrift_welt(db, monkeypatch, tmp_path, art: str):
    from backend.services.kanal.nachfuellen import nachfuellen_eigene_summe

    w = await grundwelt(db, monkeypatch, tmp_path, art, {WB: (HIST, lambda _e: 1.32), WB_NEU: (P.ep(E.T1), lambda _e: 1100.0)})
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    kid = (await w.db.execute(text("select id from kanal where key=:k"), {"k": KEY})).scalar_one()
    for t in ("kanal_statistik", "kanal_quelle", "kanal_nachfuellung"):     # der Kanal trägt nur die Mitschrift aus den Ständen
        await w.db.execute(text(f"delete from {t} where kanal_id=:i"), {"i": kid})
    await w.db.commit()
    P.frisch(w)
    await nachfuellen_eigene_summe(w.sitzungen, w.a.id, jetzt=P._FDT.now(), nur_vorhandene=True)
    P.frisch(w)
    assert [(f, s) for _g, f, s, _o in await quellen(w)] == [("mitschrift", "sensor_snapshots:" + KEY)]
    return w


async def vor_t1(w) -> tuple:
    """Kanalwerte vor T1 und Stände bis T1 (einschließlich)."""
    t1 = P.ep(E.T1)
    return ({t: v for t, v in (await kanal_werte(w)).items() if t < t1},
            {z: v for z, v in (await staende(w)).items() if z <= "2026-10-29 10:00"})


def _laeufe_mitschrift(w):
    from backend.services.kanal.konsistenz import abgeleitete_nachziehen, konsistenz_anlage
    from backend.services.kanal.nachfuellen import nachfuellen_anlage

    async def _konsistenz():
        await konsistenz_anlage(w.sitzungen, w.a.id, ha_svc=w.svc)
        await abgeleitete_nachziehen(w.sitzungen, w.a.id, jetzt=E.JETZT)

    async def _nacht():
        for d in (D27, D28, D29):
            await E.nachtlauf(w, d)
    return (("nachtlauf", _nacht),
            ("tag_neu", lambda: E.werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})),
            ("bereich", lambda: E.werkbank(w, "reaggregate_range", {"von": "2026-10-27", "bis": "2026-10-29"})),
            ("konsistenz", _konsistenz),
            ("aus_ha", lambda: E.werkbank(w, "spiegel_abgleich_tag", {"datum": D28.isoformat()})),
            ("start", lambda: nachfuellen_anlage(w.sitzungen, w.a.id, jetzt=E.JETZT, ha_svc=w.svc)))


async def mitschrift_nach_route(db, monkeypatch, tmp_path, art: str):
    """Mitschrift-Welt, «bleiben» auf B, Betrieb bis 03.11. 03:00, HA berichtigt A; gesichert. Returns ``(w, vor_t1 vor der Route)``."""
    w = await mitschrift_welt(db, monkeypatch, tmp_path, art)
    vorher = await vor_t1(w)
    await bleiben(w, E.WECHSEL, WB_NEU)
    assert [(f, s) for _g, f, s, _o in await quellen(w)] == [("eingefroren", "eingefroren:sensor_snapshots:" + KEY),
                                                             ("spiegel", WB_NEU)]
    assert datetime.fromtimestamp((await quellen(w))[1][0]) == E.T1
    z = await gueltige_zeilen(w)
    assert len(z) == 1 and str(z[0][0])[:16] == "2026-10-29 11:00" and '"eingefroren"' in str(z[0][1])
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    with w.svc._engine.begin() as c:       # HA berichtigt A (wer A liest, zeigt 28.10. 36,68)
        c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[WB], "t": P.ep(datetime(2026, 10, 28, 12))})
    await sichere(w)
    return w, vorher


@pytest.mark.parametrize("art", ["bestand", "kanal"])
async def test_1_mitschrift_vor_t1_bleibt_eingefroren(db, monkeypatch, stehende_uhr, art, tmp_path):  # noqa: F811
    """Kanalzeilen vor T1 und Stände bis T1 wie vor der Route, nach jedem Lauf; 28.10. 31,68, 29.10. 28,82 / 28,6; 27.10. (der
    erste Tag der Mitschrift) beim Kanal-Tag 31,68 — die Tageszeile des 27.10. prüft ``test_1_mitschrift_erster_tag`` (Entscheid H8)."""
    w, vorher = await mitschrift_nach_route(db, monkeypatch, tmp_path, art)
    soll = {D27: 31.68, D28: 31.68, D29: 28.82 if art == "bestand" else 28.6}
    pruef = [D27, D28, D29] if art == "kanal" else [D28, D29]
    assert await vor_t1(w) == vorher
    assert await tage(w, [D27, D28, D29]) == soll
    for titel, lauf in _laeufe_mitschrift(w):
        await zurueck(w, E.JETZT)
        await lauf()
        P.frisch(w)
        assert await vor_t1(w) == vorher, titel
        assert await tage(w, pruef) == {d: soll[d] for d in pruef}, titel
    # Sprengsatz — bestand: die Zeile nennt wieder A; kanal: die Mitschrift-Zeit ist wieder ein Spiegel von A
    if art == "bestand":
        await w.db.execute(text("update _bak_zuordnung_wechsel set vorher=:v where sensor_key=:k and aufgehoben_durch is null"),
                           {"v": '{"art": "ha", "entity_id": "sensor.wb"}', "k": KEY})
        await w.db.commit()
        await zurueck(w, E.JETZT)
        await E.nachtlauf(w, D28)
        assert (await E.sicht(w, D28)).get("wallbox_2") == 36.68
        return
    from backend.services.kanal.konsistenz import konsistenz_anlage

    await w.db.execute(text("update _bak_kanal_quelle set familie='spiegel', statistic_id=:s where familie='eingefroren'"), {"s": WB})
    await w.db.execute(text("update _bak_kanal_statistik set familie='spiegel' where familie='mitschrift'"))
    await w.db.commit()
    await zurueck(w, E.JETZT)
    await konsistenz_anlage(w.sitzungen, w.a.id, ha_svc=w.svc)
    nach_konsistenz = (await tage(w, [D28]))[D28]
    await zurueck(w, E.JETZT)
    await E.werkbank(w, "spiegel_abgleich_tag", {"datum": D28.isoformat()})
    assert 36.68 in (nach_konsistenz, (await tage(w, [D28]))[D28])


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_erste_zeile_ab_0"])
async def test_1_mitschrift_erster_tag(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Tageszeile (bestand) des ersten Tags der Mitschrift: 24 × 1,32 = 31,68 auch nach dem Nachtlauf (Entscheid H8): die erste
    Kanalzeile der Mitschrift (26.10. 23:00) hat keinen Vorgänger und stammt aus keiner Spiegel-Quelle — ihr Slot gilt als «nichts
    gespeichert», der Rückhalt (0.3) lässt den Tag stehen (= Wert vor dem Lauf). Sprengsatz: die Prüfung der ersten Zeile aus
    (``eingefroren._SQL_GESPEICHERT`` ohne sie) ⇒ der Tagesweg zählt die erste Zeile wie den Beginn einer HA-Statistik ab 0
    (gemessen 861,96 in Berlin, 860,64 in UTC)."""
    from backend.services.snapshot import eingefroren

    w, _vorher = await mitschrift_nach_route(db, monkeypatch, tmp_path, "bestand")
    if sprengsatz:
        alt = eingefroren._SQL_GESPEICHERT
        monkeypatch.setattr(eingefroren, "_SQL_GESPEICHERT", alt[:alt.index(", (SELECT e.start_ts")] + ", 0")
        E.ohne_sperre_h20(monkeypatch)     # Teil 2f: sonst fängt die Sperre H20 den Sprengsatz (Wert bliebe 31,68)
    await E.nachtlauf(w, D27)
    tag = (await tage(w, [D27]))[D27]
    if sprengsatz:
        assert tag > 800
        return
    assert tag == 31.68


# ── 2. A → B → A ───────────────────────────────────────────────────────────────────────────────────────────────────

ZURUECK = datetime(2026, 11, 2, 10, 20)
TAGE_ABA = [D27, D28, D29, D30, D31, N01]


async def aba_welt(db, monkeypatch, tmp_path, art: str):
    """A, «bleiben» auf B (01.11.), Betrieb bis 02.11. 10:00 — die Route zurück auf A steht noch aus."""
    w = await grundwelt(db, monkeypatch, tmp_path, art, {WB: (HIST, lambda _e: 1.32), WB_NEU: (P.ep(E.T1), lambda _e: 1100.0)})
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    await bleiben(w, E.WECHSEL, WB_NEU)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), ZURUECK.replace(minute=0))
    assert (await tage(w, [D30]))[D30] == 26.4                     # B gilt ab T1_B
    return w


async def test_2_aba_kanal_folgt_a(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Kanal: nach der Rückkehr auf A eine Quelle ``spiegel sensor.wb`` ab 30.09. 19:00 (Versatz 0), keine Marke, kein Einzug
    mit Zeile; 27.10.–01.11. je 31,68. Sprengsatz: Einzug ohne Wirkung ⇒ 30.10. 26,4."""
    from backend.services.zuordnung_wechsel import einzug

    import copy

    w = await aba_welt(db, monkeypatch, tmp_path, "kanal")
    await sichere(w)
    zuordnung_b = copy.deepcopy((await P.anlage(w)).sensor_mapping)
    await w.db.rollback()
    await bleiben(w, ZURUECK, WB)
    lauf = [x for x in await laeufe_einzug(w) if (x.get("fuellen") or {}).get("t1") == HIST]
    assert len(lauf) == 1 and lauf[0]["status"] == "fertig" and lauf[0]["fuellen"].get("zeile") is None, lauf
    assert [(g, f, s, o) for g, f, s, o in await quellen(w)] == [(HIST, "spiegel", WB, 0.0)]
    assert await tage(w, TAGE_ABA) == dict.fromkeys(TAGE_ABA, 31.68)
    # Sprengsatz
    async def _ohne(*_a, **_k):
        return {"einzug": "keine_ha_quelle", "tage": []}
    monkeypatch.setattr(einzug, "nachlauf", _ohne)
    await zurueck(w, ZURUECK)
    a = await P.anlage(w)
    a.sensor_mapping = zuordnung_b                                # Zuordnung wie vor der Rückkehr (B)
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await bleiben(w, ZURUECK, WB)
    assert len(await laeufe_einzug(w)) == 2                        # die Route hat den Einzug angelegt
    assert (await tage(w, [D30]))[D30] == 26.4


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_zeilen_bleiben"])
async def test_2_aba_zeit_von_b_ersetzt(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Tageszeile (bestand): nach der Rückkehr auf A ersetzt A die Zeit von B — 27.10.–01.11. je 31,68 nach dem Lauf und nach
    dem Nachtlauf; keine gültige Zeile nennt B (Entscheid H4: ohne Werte vor T1_A hebt der Einzug jede gültige Zeile des Felds
    auf). Sprengsatz: der Einzug hebt nichts auf (``einzug._alle_aufheben`` ohne Wirkung) ⇒ die Zeilen von B bleiben gültig,
    der Tagesweg liest B: 30.10. 26,4."""
    from backend.services.zuordnung_wechsel import einzug

    if sprengsatz:
        async def _nichts(*_a, **_k):
            return 0
        monkeypatch.setattr(einzug, "_alle_aufheben", _nichts)
    w = await aba_welt(db, monkeypatch, tmp_path, "bestand")
    await bleiben(w, ZURUECK, WB)
    assert [(g, f, s) for g, f, s, _o in await quellen(w)] == [(HIST, "spiegel", WB)]
    nach_lauf = await tage(w, TAGE_ABA)
    for d in TAGE_ABA:
        await P.aggregiere(w, ZURUECK + timedelta(minutes=5), d)
    nach_nacht = await tage(w, TAGE_ABA)
    zeilen_b = [z for z in await gueltige_zeilen(w) if WB_NEU in str(z[1]) + str(z[2])]
    if sprengsatz:
        assert nach_nacht[D30] == 26.4 and zeilen_b
        return
    assert (nach_lauf, nach_nacht, zeilen_b) == (dict.fromkeys(TAGE_ABA, 31.68), dict.fromkeys(TAGE_ABA, 31.68), [])


# ── 3. Herbst-Zeitumstellung am Tag von T1 ──────────────────────────────────────────────────────────────────────────

D24, D25, D26 = date(2026, 10, 24), date(2026, 10, 25), date(2026, 10, 26)
HERBST_WECHSEL = datetime(2026, 10, 26, 10, 20)


def _t1(utc_h: int) -> int:
    return int(datetime(2026, 10, 25, utc_h, tzinfo=timezone.utc).timestamp())


def _gleiche_ortszeit(a: int, b: int) -> bool:
    return datetime.fromtimestamp(a) == datetime.fromtimestamp(b)


def _soll_tag(t1: int, von: datetime, bis: datetime) -> float:
    n, n_vor = (P.ep(bis) - P.ep(von)) // 3600, (t1 - P.ep(von)) // 3600
    return round(n_vor * 1.32 + (n - n_vor) * 1.1, 3)


def _herbst_param(utc_h: int, art: str):
    return pytest.param(art, utc_h, id=f"{art}-utc{utc_h:02d}")


async def herbst_welt(db, monkeypatch, tmp_path, art: str, t1: int):
    w = await grundwelt(db, monkeypatch, tmp_path, art, {WB: (HIST, lambda _e: 1.32), WB_NEU: (t1, lambda _e: 1100.0)})
    await P.betrieb_bis(w, datetime(2026, 10, 24), HERBST_WECHSEL.replace(minute=0))
    return w


@pytest.mark.parametrize("art,utc_h", [_herbst_param(h, a) for a in ("bestand", "kanal") for h in (0, 1, 2)])
async def test_3_herbst_tag_von_t1(db, monkeypatch, stehende_uhr, art, utc_h, tmp_path):  # noqa: F811
    t1 = _t1(utc_h)
    w = await herbst_welt(db, monkeypatch, tmp_path, art, t1)
    vorher = {z: v for z, v in (await staende(w)).items() if z < str(datetime.fromtimestamp(t1))[:16]}
    await bleiben(w, HERBST_WECHSEL, WB_NEU)
    assert [x["status"] for x in await laeufe_einzug(w)] == ["fertig"]
    await P.betrieb_bis(w, HERBST_WECHSEL.replace(minute=0) + timedelta(hours=1), datetime(2026, 10, 27, 3))
    uhr = datetime(2026, 10, 27, 3, 20)
    for d in (D24, D25, D26):
        await P.aggregiere(w, uhr, d)
    if art == "bestand":
        soll_25 = _soll_tag(t1, datetime(2026, 10, 24, 23), datetime(2026, 10, 25, 23))
    else:
        soll_25 = _soll_tag(t1, datetime(2026, 10, 25), datetime(2026, 10, 26))
    assert await tage(w, [D24, D25, D26]) == {D24: 31.68, D25: soll_25, D26: 26.4}
    st = await staende(w)
    assert {z: v for z, v in st.items() if z in vorher} == vorher
    assert [st.get(str(datetime.fromtimestamp(t1 + k * 3600))[:16]) for k in (1, 2, 3)] == [1.1, 2.2, 3.3]
    kw = await kanal_werte(w)
    assert round(kw[t1] - kw[t1 - 3600], 6) == 1.1                     # Stunde T1 ohne Sprungmenge
    # Sprengsatz: Versatz der Quelle B auf 0
    await w.db.execute(text("update kanal_quelle set offset=0 where statistic_id=:s"), {"s": WB_NEU})
    await w.db.commit()
    P.frisch(w)
    kw = await kanal_werte(w)
    assert round(kw[t1] - kw[t1 - 3600], 6) != 1.1
    if art == "kanal":
        assert (await tage(w, [D25]))[D25] != soll_25


@pytest.mark.parametrize("utc_h,halt", [(0, "h9"), (1, "h10")], ids=["utc00-h9", "utc01-h10"])
async def test_3_herbst_sprengsatz(db, monkeypatch, stehende_uhr, utc_h, halt, tmp_path):  # noqa: F811
    """Sprengsätze zu den Entscheiden H9 und H10 (Tageszeile, bestand). **H9** (T1 = 02:00 Sommerzeit in Berlin): ohne das
    Freiräumen der Ortszeiten (``einzug._ortszeiten_frei``) schreibt der Einzug den Stand T1 + 1 h unter dieselbe Ortszeit wie T1
    ⇒ UNIQUE, der Lauf bleibt offen. **H10** (T1 = 02:00 Winterzeit in Berlin): ohne den Slot von T1 aus dem Kanal
    (``eingefroren.mit_slot_von_t1``) trägt Slot 3 nur den neuen Sensor, die eingefrorene Sommerzeit-Stunde fehlt (27,06 statt
    28,38). Wo die Zone keine doppelte Stunde an T1 hat (UTC, Auckland), ändert der Sprengsatz nichts — dort trifft das Soll."""
    from backend.services.snapshot import eingefroren
    from backend.services.zuordnung_wechsel import einzug

    t1 = _t1(utc_h)
    if halt == "h9":
        async def _nichts(*_a, **_k):
            return None
        monkeypatch.setattr(einzug, "_ortszeiten_frei", _nichts)
        lage = _gleiche_ortszeit(t1, t1 + 3600)
    else:
        monkeypatch.setattr(eingefroren, "mit_slot_von_t1", lambda ef: ef)
        lage = _gleiche_ortszeit(t1 - 3600, t1)
    w = await herbst_welt(db, monkeypatch, tmp_path, "bestand", t1)
    await bleiben(w, HERBST_WECHSEL, WB_NEU)
    fertig = [x["status"] for x in await laeufe_einzug(w)] == ["fertig"]
    soll_25 = _soll_tag(t1, datetime(2026, 10, 24, 23), datetime(2026, 10, 25, 23))
    if halt == "h9":
        assert fertig is not lage
        return
    await P.betrieb_bis(w, HERBST_WECHSEL.replace(minute=0) + timedelta(hours=1), datetime(2026, 10, 27, 3))
    await P.aggregiere(w, datetime(2026, 10, 27, 3, 20), D25)
    assert ((await tage(w, [D25]))[D25] == soll_25) is not lage


# ── 4. Wärmepumpe mit Betriebsart-Sensor aus Home Assistant ──────────────────────────────────────────────────────────

PV_W, WW_ALT, WW_NEU, WP_Z, MODUS = "sensor.pv_w", "sensor.wp_w_alt", "sensor.wp_w_neu", "sensor.wp", "climate.wp"
TAUSCH = datetime(2026, 10, 29, 10, 20)
WP_JETZT = datetime(2026, 10, 31, 3, 20)


def _modus_historie() -> list:
    """HAs Zustandsverlauf von ``climate.wp``: täglich ``heat`` ab 00:00, ``warmwasser`` ab 12:00."""
    out, d = [], datetime(2026, 10, 20)
    while d < datetime(2026, 11, 5):
        out += [(d, "heat", None), (d + timedelta(hours=12), "warmwasser", None)]
        d += timedelta(days=1)
    return out


def _zustand_attrappe(monkeypatch) -> None:
    from backend.services.ha_state_service import HAStateService

    hist = _modus_historie()

    async def _zustand(self, entity_ids, start, end=None):
        davor = [p for p in hist if p[0] < start]
        drin = [p for p in hist if start <= p[0] < (end or datetime.max)]
        return {e: ([(start, davor[-1][1], None)] if davor else []) + drin for e in entity_ids if e == MODUS}
    monkeypatch.setattr(HAStateService, "get_zustand_history", _zustand)


def _leistung(w, eid: str, watt: float, ab: int) -> None:
    from backend.tests import ha_lts_helfer as H

    m = H.sensor(w.svc, eid, "W", has_sum=False, has_mean=True)
    with w.svc._engine.begin() as c:
        c.execute(text("INSERT INTO statistics (metadata_id, start_ts, mean, min, max) VALUES (:m, :t, :w, :w, :w)"),
                  [{"m": m, "t": t, "w": watt} for t in range(ab, P.ep(datetime(2026, 10, 31, 3)), P.STUNDE)])


async def wp_welt(db, monkeypatch, zaehler: bool):
    from backend.models.investition import Investition

    _zustand_attrappe(monkeypatch)
    v = P.ep(datetime(2026, 10, 26, 19))
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e: 0.6), **({WP_Z: (v, lambda _e: 0.8)} if zaehler else {})},
                          {"pv": P.ALT}, mqtt=False)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", E._ohne_boerse)
    t1 = P.ep(TAUSCH.replace(minute=0))
    for eid, watt, ab in ((PV_W, 600.0, v), (WW_ALT, 800.0, v), (WW_NEU, 1200.0, t1)):
        _leistung(w, eid, watt, ab)
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["1"]["live"] = {"leistung_w": PV_W}
    a.sensor_mapping["investitionen"]["4"] = {
        "felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WP_Z}} if zaehler else {},
        "live": {"leistung_w": WW_ALT, "betriebsmodus": MODUS}}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, P.START, TAUSCH.replace(minute=0))
    P.UHR.stelle(TAUSCH)
    w.ha_bis(t1 - P.STUNDE)
    for d in (D27, D28, D29):          # der gespeicherte Verlauf mit dem alten Leistungs-Sensor
        await E.werkbank(w, "reaggregate_day", {"datum": d.isoformat()})
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"]["live"]["leistung_w"] = WW_NEU
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, TAUSCH.replace(minute=0) + timedelta(hours=1), datetime(2026, 10, 31, 3))
    P.UHR.stelle(WP_JETZT)
    return w


async def aufteilung(w, d: date) -> dict:
    """Aufteilung nach Betriebsart (``lade_modus_split_tag``) und Tages-Strom (``bezug_kwh``) des Tags."""
    from backend.services.energie_profil.modus_split_monat import lade_modus_split_tag

    P.frisch(w)
    s = (await lade_modus_split_tag(w.db, w.a.id, d)).get("4")
    await w.db.rollback()
    return {} if s is None else {**{k: P.r3(x) for k, x in s.kwh_je_modus.items()}, "strom": P.r3(s.bezug_kwh)}


def _laeufe_wp(w):
    async def _nacht():
        for d in (D27, D28, D29):
            await P.aggregiere(w, WP_JETZT, d)
        P.UHR.stelle(WP_JETZT)

    async def _tag():
        for d in (D27, D28, D29):
            await E.werkbank(w, "reaggregate_day", {"datum": d.isoformat()})
    return (("nachtlauf", _nacht), ("tag_neu", _tag),
            ("bereich", lambda: E.werkbank(w, "reaggregate_range", {"von": "2026-10-27", "bis": "2026-10-29"})))


@pytest.mark.parametrize("zaehler", [True, False], ids=["mit_stromzaehler", "ohne_stromzaehler"])
async def test_4_wp_tage_vor_dem_beginn_bleiben(db, monkeypatch, stehende_uhr, zaehler):  # noqa: F811
    import backend.services.energie_profil.leistung_vor_beginn as LB

    w = await wp_welt(db, monkeypatch, zaehler)
    soll = {"heizen": 9.6, "warmwasser": 9.6, "strom": 19.2}
    vorher = {d: await aufteilung(w, d) for d in (D27, D28)}
    assert vorher == {D27: soll, D28: soll}
    await sichere(w)
    for titel, lauf in _laeufe_wp(w):
        await zurueck(w, WP_JETZT)
        await lauf()
        assert {d: await aufteilung(w, d) for d in (D27, D28)} == vorher, titel
        if zaehler:
            assert (await E.sicht(w, D29)).get("waermepumpe_4") == 19.2, titel       # Mischtag: gemessener Tageswert bleibt
    # Sprengsatz: Mischung des Leistungsverlaufs aus
    async def _ohne(db_, anlage, datum, punkte):
        return punkte
    monkeypatch.setattr(LB, "mische", _ohne)
    await zurueck(w, WP_JETZT)
    await E.werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})
    assert await aufteilung(w, D28) != soll

