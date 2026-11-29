"""«Ein Sensor je Feld», Abschnitt 2g (K2, Entscheid des Masters nach der Messung K1/K2) — Proben mit Sprengsatz.

**Regel:** hat ein eingefrorenes Feld an einem Tag ganz vor seinem T1 einen Tageswert, aber weder Kanalzeilen noch Stände,
schreibt der Einzug vor Phase 1 seinen **Rest** je Stunde (Spalte der Stundenzeile − alte Stundenbeiträge der übrigen Felder)
als Kanalzeilen der Familie ``stundenrest`` (``zuordnung_wechsel/einzug_rest.py``) — nur, wenn (a) jedes übrige Feld mit
Tageswert den Tag voll deckt und seine Stundensumme = sein Tageswert ist, (b) jeder Rest ≥ 0, (c) Σ Rest = Tageswert des
haltenden Felds, und genau ein haltendes Feld je Spalte. Dann bildet der unveränderte Tagesweg den Tag ganz neu; sonst bleibt er
gehalten (H19/H20).

**Welt** (Art ``bestand``: die Route ``/api/energie-profil/<a>/tage`` liest die Tageszeile; Helfer aus
``test_ein_sensor_je_feld_update.py`` (U), ``…_lagen.py`` (L), ``…_proben.py`` (E), ``test_sensorwechsel_wegb_loeschen_proben.py``
(P)): drei Wallboxen in der Spalte ``wallbox_kw`` — ``inv:2`` A 1,32 → B 1,1 kWh/h (T1 29.10. 10:00), ``inv:5`` A 0,5 → B 0,7
(T1 24.10. 12:00, das **Einzugs-Feld** des 28.10.), ``inv:6`` A 0,5 → B 0,4 (T1 30.10. 10:00). Betrieb ab 27.10., der 25.10.
dazu aggregiert, Tausch aller drei wie bis 4.3.2 am 01.11. 10:20, Update. Vor dem Update werden Kanalzeilen und Stände der
Wallbox ``inv:2`` im Fenster des 28.10. gelöscht (Lab-Bild ``pv_50``): das Feld hat dort nur seinen Tageswert 31,68.
Stundenzeile 28.10. ``wallbox_kw`` = 2,32 je Stunde, Tageszeile 31,68 / 12,0 / 12,0.

1. **Lab-Bild 20.10.**: Soll Route 28.10. ``wallbox_2`` 31,68 vor = nach, ``wallbox_5`` 12,0 → 16,8 (= Home Assistant),
   ``wallbox_6`` 12,0; Σ ``wallbox_kw`` = Σ Komponenten = 60,48; die Sicherung der Phase 2 nennt die Rest-Zeilen. Sprengsatz
   «kein Rest» ⇒ Tag gehalten, ``wallbox_5`` 12,0.
2. **Übrige Felder weichen von ihrem Tageswert ab** (Lage 08.10./21.11.: ``inv:5`` +0,3 ab Slot 6, ``inv:6`` −0,3 ab Slot 8,
   Σ beider gleich, also Σ Rest = Tageswert): Tag bleibt. Sprengsatz «Abweichung nicht geprüft» ⇒ falscher Rest im Kanal
   (Slot 6: 1,02, Slot 8: 1,62 statt 1,32).
3. **Rest einer Stunde < 0** (Stundenzeile Stunde 5 −1,5, Stunde 6 +1,5): Tag bleibt. Sprengsatz ⇒ negativer Stundenwert
   im Kanal (Slot 6: −0,18).
4. **Σ Rest ≠ Tageswert** (Tageszeile ``wallbox_2`` 30,0): Tag bleibt (30,0). Sprengsatz (mit der Sperre H20) ⇒ 31,68.
5. **Zeitumstellung 25.10.**: der Rest liegt wie die Stundenzeile (Herbst: Slot 3 mit Spanne 2); Σ und jede Stunde stimmen.
   Sprengsatz «Raster ohne Doppelstunde» ⇒ der Rest geht nicht auf (Tag bleibt). In ``TZ=UTC``/``Pacific/Auckland`` ein
   gewöhnlicher Tag.
6. **Spalte mit einem Feld** (Welt: Wallbox ``inv:2`` haltend, Einzug an der Wärmepumpe): Rest = Spalte. Sprengsatz «kein
   Rest» ⇒ Wärmepumpe alter Wert.
7. **Zwei haltende Felder in einer Spalte** (dazu ``inv:6`` ohne Gespeichertes): Tag bleibt, Grund «zweites haltendes Feld».
   Sprengsatz «Eindeutigkeit nicht geprüft» ⇒ der Tag bleibt trotzdem (Bedingung (a): das andere haltende Feld deckt den Tag
   nicht), der Grund wechselt — die Eindeutigkeit ist die erste, nicht die einzige Sicherung.
8. **PV mit Netzzähler** (Art ``kanal``: PV ``inv:1`` haltend, ``inv:3`` Einzug, Netzbezug, Einspeisung): nach dem Neu-Aufbau
   je Größe Σ Stunden = Tageswert, Eigenverbrauch und Gesamtverbrauch aus den neuen Summen. Sprengsatz «kein Rest» ⇒ alte PV.
9. **Wiederholbar**: ein zweiter Rest-Lauf (wie vor Phase 1) schreibt 0 Zeilen — das Feld hat Kanalzeilen und ist kein
   Kandidat; gilt es trotzdem als haltend, verwirft die Kette die Folge («vorhandene Zeilen»). «Tag neu aggregieren» danach
   ändert nichts. Sprengsatz «Rest-Zeilen weg» ⇒ der Rückhalt hält den Tag wieder, «Tag neu aggregieren» lehnt ab.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_2f.py (H20), …_2d.py (H19), …_2b.py, …_update.py.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_lagen as L
import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_ein_sensor_je_feld_update as U
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_ein_sensor_je_feld_2b import route_tag
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

D28, D25 = date(2026, 10, 28), date(2026, 10, 25)
KEY2, KEY5, KEY6 = "inv:2:ladung_kwh", "inv:5:ladung_kwh", "inv:6:ladung_kwh"
WB2, WB2_NEU, WB3, WB3_NEU = "sensor.wb2", "sensor.wb2_neu", "sensor.wb3", "sensor.wb3_neu"
T1_5, T1_6 = datetime(2026, 10, 24, 12), datetime(2026, 10, 30, 10)
WP_A, WP_B, WP_KEY = E.WP, "sensor.wp_neu", "inv:4:stromverbrauch_kwh"
PV_KEY, PVK_KEY, PV_NEU, PVK_NEU = "inv:1:pv_erzeugung_kwh", "inv:3:pv_erzeugung_kwh", "sensor.pv_neu", "sensor.pvk_neu"


# ── Welten ────────────────────────────────────────────────────────────────────────────────────────────────────────────

async def _feld(w, inv: int, typ: str, feld: str, eid: str) -> None:
    from backend.models.investition import Investition

    if inv not in (1, 2, 3, 4):
        w.db.add(Investition(id=inv, anlage_id=w.a.id, typ=typ, bezeichnung=f"{typ} {inv}", anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"].setdefault(str(inv), {"felder": {}})["felder"][feld] = {"strategie": "sensor", "sensor_id": eid}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)


async def _welt(db, monkeypatch, tmp_path, art: str, serien: dict, felder: list, tausche: list, vor=None):
    """Grundwelt (L), dazu ``felder`` ``(inv, typ, feld, eid)``, Betrieb bis 01.11. 10:00, der 25.10. aggregiert, je ``tausche``
    ``(eid, key, feld, faktor)`` der Tausch wie bis 4.3.2, Betrieb bis 03.11. 03:00; gesichert."""
    w = await L.grundwelt(db, monkeypatch, tmp_path, art, {**U.SERIEN, **serien})
    for f in felder:
        await _feld(w, *f)
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await P.aggregiere(w, E.WECHSEL, D25)
    if vor is not None:
        await vor(w)
    for eid, key, feld, faktor in tausche:
        await U.tausch_wie_432(w, eid, key=key, feld=feld, faktor=faktor)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    return w


async def welt_wallboxen(db, monkeypatch, tmp_path):
    serien = {WB2: (E.HIST, lambda _e: 0.5), WB2_NEU: (P.ep(T1_5), lambda _e: 0.7),
              WB3: (E.HIST, lambda _e: 0.5), WB3_NEU: (P.ep(T1_6), lambda _e: 0.4)}
    return await _welt(db, monkeypatch, tmp_path, "bestand", serien,
                       [(5, "wallbox", "ladung_kwh", WB2), (6, "wallbox", "ladung_kwh", WB3)],
                       [(U.WB_NEU, KEY2, ("2", "ladung_kwh"), 0.001), (WB2_NEU, KEY5, ("5", "ladung_kwh"), 1.0),
                        (WB3_NEU, KEY6, ("6", "ladung_kwh"), 1.0)])


def _fenster(d: date) -> tuple[int, int, str, str]:
    """Kanal ``[Vortag 23:00, 22:00]`` und Stände ``[Vortag 23:00, 23:00]`` des Tags ``d``."""
    null = datetime.combine(d, datetime.min.time())
    return (P.ep(null - timedelta(hours=1)), P.ep(null + timedelta(hours=22)),
            (null - timedelta(hours=1)).isoformat(sep=" "), (null + timedelta(hours=23)).isoformat(sep=" ", timespec="microseconds"))


async def ohne_gespeichertes(w, key: str, d: date) -> None:
    """Kanalzeilen und Stände des Felds im Fenster des Tags ``d`` aus der Sicherung der Welt löschen."""
    v, b, zv, zb = _fenster(d)
    await w.db.execute(text("delete from _bak_kanal_statistik where start_ts >= :v and start_ts <= :b and kanal_id = (select id "
                            "from kanal where key=:k)"), {"v": v, "b": b, "k": key})
    await w.db.execute(text("delete from _bak_sensor_snapshots where sensor_key=:k and zeitpunkt >= :v and zeitpunkt <= :b"),
                       {"k": key, "v": zv, "b": zb})
    await w.db.commit()


async def update(w) -> dict:
    await L.zurueck(w, E.JETZT)
    return await U.update(w)


async def stunden(w, d: date, spalte: str) -> dict[int, float]:
    r = await L.abfrage(w, f"select stunde, {spalte} from tages_energie_profil where anlage_id=:a and datum=:d order by stunde",
                        a=w.a.id, d=d.isoformat())
    return {h: P.r3(v) if v is not None else None for h, v in r}


async def kanal_tag(w, key: str, d: date) -> dict[int, float]:
    from backend.services.snapshot.eingefroren import kanal_slots

    P.frisch(w)
    s = await kanal_slots(w.db, w.a.id, key, d)
    await w.db.rollback()
    return {h: P.r3(v) for h, (v, _n) in s.items()}


async def rest_zeilen(w) -> int:
    return (await L.abfrage(w, "select count(*) from kanal_statistik where familie='stundenrest'"))[0][0]


def kein_rest(monkeypatch) -> None:
    from backend.services.zuordnung_wechsel import einzug_rest

    async def _nichts(*_a, **_k):
        return None
    monkeypatch.setattr(einzug_rest, "vor_phase1", _nichts)


def _immer(monkeypatch, name: str) -> None:
    from backend.services.zuordnung_wechsel import einzug_rest

    monkeypatch.setattr(einzug_rest, name, lambda *_a, **_k: True)


# ── 1. Lab-Bild ──────────────────────────────────────────────────────────────────────────────────────────────────────

async def test_1_rest_bildet_den_tag_neu(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    w = await welt_wallboxen(db, monkeypatch, tmp_path)
    await ohne_gespeichertes(w, KEY2, D28)
    await L.zurueck(w, E.JETZT)
    vor = await route_tag(w, D28)
    assert vor == {"wallbox_2": 31.68, "wallbox_5": 12.0, "wallbox_6": 12.0}, vor
    assert set((await stunden(w, D28, "wallbox_kw")).values()) == {2.32}
    with monkeypatch.context() as m:                                    # Sprengsatz «kein Rest»
        kein_rest(m)
        await update(w)
        spreng = await route_tag(w, D28)
    print("2g-Probe 1, Sprengsatz «kein Rest»: 28.10.", spreng)
    assert spreng == vor                                                # Tag gehalten, Einzugs-Feld alter Wert 12,0
    import shutil

    shutil.rmtree(tmp_path / "sicherung-sensoruebernahme", ignore_errors=True)   # die Sicherung des Sprengsatz-Laufs (dieselben Läufe)
    await update(w)
    nach = await route_tag(w, D28)
    assert nach == {"wallbox_2": 31.68, "wallbox_5": 16.8, "wallbox_6": 12.0}, nach
    st = await stunden(w, D28, "wallbox_kw")
    assert len(st) == 24 and P.r3(sum(st.values())) == P.r3(sum(nach.values())) == 60.48, st
    assert await kanal_tag(w, KEY2, D28) == {h: 1.32 for h in range(24)}
    assert await rest_zeilen(w) == 24
    zips = list((tmp_path / "sicherung-sensoruebernahme").glob("*-tage-*.zip"))
    assert zips
    with zipfile.ZipFile(zips[0]) as z:
        t = json.loads(z.read("tabellen/kanal_statistik_stundenrest.json"))
        assert len(t["zeilen"]) == 24 and "neu_kanal" in json.loads(z.read("info.json"))


# ── 2.–4. Bedingungen (a), (b), (c) ──────────────────────────────────────────────────────────────────────────────────

async def _verschiebe(w, key: str, ab: datetime, um: float) -> None:
    """Die Kanalzeilen des Felds ab ``ab`` (Sicherung) um ``um`` verschieben — Zuwachs der Stunde ``ab`` ändert sich."""
    await w.db.execute(text("update _bak_kanal_statistik set sum = sum + :u where start_ts >= :t and kanal_id = (select id from "
                            "kanal where key=:k)"), {"u": um, "t": P.ep(ab), "k": key})
    await w.db.commit()


@pytest.mark.parametrize("probe", ["abweichung", "negativ", "summe"])
async def test_2_3_4_bedingungen(db, monkeypatch, stehende_uhr, tmp_path, probe):  # noqa: F811
    w = await welt_wallboxen(db, monkeypatch, tmp_path)
    await ohne_gespeichertes(w, KEY2, D28)
    if probe == "abweichung":           # (a): Slot 6 = Stunde 05:00 bei inv:5 +0,3; Slot 8 bei inv:6 −0,3
        await _verschiebe(w, KEY5, datetime(2026, 10, 28, 5), 0.3)
        await _verschiebe(w, KEY6, datetime(2026, 10, 28, 7), -0.3)
    elif probe == "negativ":            # (b): Stundenzeile Slot 6 −1,5, Slot 7 +1,5
        for h, u in ((6, -1.5), (7, 1.5)):
            await w.db.execute(text("update _bak_tages_energie_profil set wallbox_kw = wallbox_kw + :u where anlage_id=:a and "
                                    "datum=:d and stunde=:h"), {"u": u, "a": w.a.id, "d": D28.isoformat(), "h": h})
    else:                               # (c): Tageswert 30,0
        await w.db.execute(text("update _bak_tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, "
                                "'$.wallbox_2', 30.0) where anlage_id=:a and datum=:d"), {"a": w.a.id, "d": D28.isoformat()})
    await w.db.commit()
    await L.zurueck(w, E.JETZT)
    vor = await route_tag(w, D28)
    await update(w)
    assert await route_tag(w, D28) == vor, (probe, vor)                 # Tag bleibt, Einzugs-Feld 12,0
    assert await rest_zeilen(w) == 0
    with monkeypatch.context() as m:                                    # Sprengsatz je Bedingung
        if probe == "abweichung":
            _immer(m, "summe_gleich")
        elif probe == "negativ":
            _immer(m, "nicht_negativ")
        else:
            _immer(m, "summe_gleich")
            E.ohne_sperre_h20(m)
        await update(w)
        slot = await kanal_tag(w, KEY2, D28)
        nach = await route_tag(w, D28)
    print(f"2g-Probe {probe}, Sprengsatz: Rest im Kanal Slot 6/7/8 {slot.get(6)} / {slot.get(7)} / {slot.get(8)}, Route {nach}")
    if probe == "abweichung":
        assert slot.get(6) == 1.02 and slot.get(8) == 1.62, slot        # falscher Rest (richtig 1,32)
    elif probe == "negativ":
        assert slot.get(6) == -0.18, slot                               # negativer Stundenwert
    else:
        assert nach.get("wallbox_2") == 31.68, nach                     # gespeicherter Tageswert 30,0 überschrieben


# ── 5. Zeitumstellung ────────────────────────────────────────────────────────────────────────────────────────────────

async def test_5_zeitumstellung(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    from backend.services.kanal.fenster import tagesfenster

    w = await welt_wallboxen(db, monkeypatch, tmp_path)
    await ohne_gespeichertes(w, KEY2, D25)
    await L.zurueck(w, E.JETZT)
    stunden_des_tags = (tagesfenster(D25)[1] - tagesfenster(D25)[0]) // 3600      # 25 in Berlin, sonst 24
    vor = await route_tag(w, D25)
    assert vor == {"wallbox_2": P.r3(1.32 * stunden_des_tags), "wallbox_5": P.r3(0.5 * stunden_des_tags),
                   "wallbox_6": P.r3(0.5 * stunden_des_tags)}, vor
    alt = await stunden(w, D25, "wallbox_kw")
    await update(w)
    rest = await kanal_tag(w, KEY2, D25)
    neu = await stunden(w, D25, "wallbox_kw")
    nach = await route_tag(w, D25)
    assert nach["wallbox_2"] == vor["wallbox_2"] and nach["wallbox_5"] == P.r3(0.7 * stunden_des_tags), nach
    for h in range(24):                                                 # jede Stunde: Rest liegt wie die Stundenzeile
        n = round(alt[h] / 2.32)
        assert rest[h] == P.r3(1.32 * n) and neu[h] == P.r3(n * (1.32 + 0.7 + 0.5)), (h, alt[h], rest[h], neu[h])
    assert P.r3(sum(rest.values())) == vor["wallbox_2"]
    if stunden_des_tags == 25:          # Sprengsatz «Raster ohne Doppelstunde»: jeder Slot Spanne 1
        from backend.services.zuordnung_wechsel import einzug_rest

        echt = einzug_rest.raster
        with monkeypatch.context() as m:
            m.setattr(einzug_rest, "raster", lambda d: [(h, ts, 1) for h, ts, _n in echt(d)])
            await update(w)
            print("2g-Probe 5, Sprengsatz «ohne Doppelstunde»: 25.10.", await route_tag(w, D25), await rest_zeilen(w))
            assert await route_tag(w, D25) == vor


# ── 6. Spalte mit einem Feld ─────────────────────────────────────────────────────────────────────────────────────────

async def test_6_spalte_mit_einem_feld(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    serien = {WP_A: (E.HIST, lambda _e: 0.8), WP_B: (P.ep(T1_5), lambda _e: 0.6)}
    w = await _welt(db, monkeypatch, tmp_path, "bestand", serien, [(4, "waermepumpe", "stromverbrauch_kwh", WP_A)],
                    [(U.WB_NEU, KEY2, ("2", "ladung_kwh"), 0.001), (WP_B, WP_KEY, ("4", "stromverbrauch_kwh"), 1.0)])
    await ohne_gespeichertes(w, KEY2, D28)
    await L.zurueck(w, E.JETZT)
    vor = await route_tag(w, D28)
    assert vor == {"wallbox_2": 31.68, "waermepumpe_4": 19.2}, vor
    with monkeypatch.context() as m:
        kein_rest(m)
        await update(w)
        assert await route_tag(w, D28) == vor                           # Sprengsatz: Wärmepumpe alter Wert
    await update(w)
    assert await route_tag(w, D28) == {"wallbox_2": 31.68, "waermepumpe_4": 14.4}
    assert await kanal_tag(w, KEY2, D28) == {h: 1.32 for h in range(24)}            # Rest = Spalte
    assert set((await stunden(w, D28, "wallbox_kw")).values()) == {1.32}


# ── 7. Zwei haltende Felder ──────────────────────────────────────────────────────────────────────────────────────────

async def test_7_zwei_haltende_felder(db, monkeypatch, stehende_uhr, tmp_path, caplog):  # noqa: F811
    import logging

    w = await welt_wallboxen(db, monkeypatch, tmp_path)
    await ohne_gespeichertes(w, KEY2, D28)
    await ohne_gespeichertes(w, KEY6, D28)
    await L.zurueck(w, E.JETZT)
    vor = await route_tag(w, D28)
    for sprengsatz in (False, True):
        caplog.clear()
        with monkeypatch.context() as m, caplog.at_level(logging.INFO):
            if sprengsatz:
                _immer(m, "eindeutig")
            await update(w)
            grund = " ".join(r.getMessage() for r in caplog.records if "Rest aus der Stundenzeile" in r.getMessage())
        assert await route_tag(w, D28) == vor                           # Tag bleibt in beiden Fällen
        print(f"2g-Probe 7 ({'Sprengsatz' if sprengsatz else 'gebaut'}):", grund[-300:])
        if sprengsatz:
            assert "zweites haltendes Feld" not in grund and "deckt den Tag nicht" in grund, grund
        else:
            assert "'2026-10-28': 'inv:6:ladung_kwh: zweites haltendes Feld in wallbox_kw'" in grund, grund


# ── 8. PV mit Netzzähler ─────────────────────────────────────────────────────────────────────────────────────────────

async def _sicht_8(w) -> dict:
    """Route je Größe: ``/tage`` (Komponenten, Überschuss, Defizit), ``/tage-werte`` (Erzeugung, Einspeisung, Netzbezug,
    Eigenverbrauch, Gesamtverbrauch), ``/stunden`` (Σ je Spalte)."""
    from backend.api.routes.energie_profil.serien import get_stundenwerte
    from backend.api.routes.energie_profil.tage import get_tage_werte, get_tages_zusammenfassungen

    P.frisch(w)
    tz = (await get_tages_zusammenfassungen(w.a.id, von=D28, bis=D28, db=w.db))[0]
    tw = (await get_tage_werte(w.a.id, D28, D28, w.db))[0]
    st = (await get_stundenwerte(w.a.id, datum=D28, db=w.db)).stunden
    await w.db.rollback()
    P.frisch(w)
    k = tz.komponenten_kwh or {}
    summe = {s: P.r3(sum(getattr(x, s) or 0.0 for x in st)) for s in
             ("pv_kw", "einspeisung_kw", "netzbezug_kw", "verbrauch_kw", "ueberschuss_kw", "defizit_kw")}
    return {"pv_1": P.r3(k.get("pv_1")) if k.get("pv_1") is not None else None, "pv_3": k.get("pv_3"),
            "ueberschuss": P.r3(tz.ueberschuss_kwh), "defizit": P.r3(tz.defizit_kwh), "erzeugung": P.r3(tw.erzeugung),
            "einspeisung": P.r3(tw.einspeisung), "netzbezug": P.r3(tw.netzbezug), "eigenverbrauch": P.r3(tw.eigenverbrauch),
            "gesamtverbrauch": P.r3(tw.gesamtverbrauch), "stunden": summe, "n": len(st)}


async def test_8_pv_mit_netz(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Mit Netzzähler ist der 28.10. ein Kanal-Tag (die Bilanz-Gruppe kommt aus den Kanälen, ``mengen_weiche``): Tages- und
    Stundenzeile tragen dort keine PV-Mengen, die Sicht liest Kanal. Die Lage, in der der Rückhalt dort hält, ist eine
    Tageszeile aus der Zeit vor dem Kanal (Bestand mit ``pv_1``/``pv_3`` und ``pv_kw`` = 0,9) — sie wird hier in die Welt
    geschrieben. Der Rest gibt dem PV-Feld ``inv:1`` (haltend) seine Stunden; die Sicht rechnet Erzeugung, Eigenverbrauch,
    Gesamtverbrauch, Überschuss/Defizit aus den neuen Summen. Die Tages- und Stundenzeile selbst bleibt dort stehen: der
    Neu-Aufbau eines Kanal-Tags leert die PV-Schlüssel (Mengen-Weiche), die Sperre H20 zählt das als «fehlt» (H21, belassen) —
    die Sicht liest an einem Kanal-Tag ohnehin den Kanal. Sprengsatz «kein Rest» ⇒ ``pv_1`` 15,0 (Bündel der Lücke im
    Kalendertag), Erzeugung 27,0, Σ ``verbrauch_kw`` 21,85 ≠ Gesamtverbrauch 37,8."""
    serien = {PV_NEU: (P.ep(T1_6), lambda _e: 0.6), P.PVC: (E.HIST, lambda _e: 0.3), PVK_NEU: (P.ep(T1_5), lambda _e: 0.5)}
    w = await _welt(db, monkeypatch, tmp_path, "kanal", serien, [(3, "pv-module", "pv_erzeugung_kwh", P.PVC)],
                    [(U.WB_NEU, KEY2, ("2", "ladung_kwh"), 0.001), (PV_NEU, PV_KEY, ("1", "pv_erzeugung_kwh"), 1.0),
                     (PVK_NEU, PVK_KEY, ("3", "pv_erzeugung_kwh"), 1.0)])
    await ohne_gespeichertes(w, PV_KEY, D28)
    await w.db.execute(text("update _bak_tages_zusammenfassung set komponenten_kwh = json_object('pv_1', 14.4, 'pv_3', 7.2) "
                            "where anlage_id=:a and datum=:d"), {"a": w.a.id, "d": D28.isoformat()})
    await w.db.execute(text("update _bak_tages_energie_profil set pv_kw = 0.9 where anlage_id=:a and datum=:d"),
                       {"a": w.a.id, "d": D28.isoformat()})
    await w.db.commit()
    await L.zurueck(w, E.JETZT)
    vor = await _sicht_8(w)
    print("2g-Probe 8 vor:", vor)
    with monkeypatch.context() as m:
        kein_rest(m)
        await update(w)
        spreng = await _sicht_8(w)
    print("2g-Probe 8, Sprengsatz «kein Rest»:", spreng)
    assert spreng["pv_1"] != 14.4 or spreng["erzeugung"] != 26.4, spreng
    await update(w)
    nach = await _sicht_8(w)
    print("2g-Probe 8 nach:", nach)
    assert (nach["pv_1"], nach["pv_3"], nach["erzeugung"]) == (14.4, 12.0, 26.4), nach
    assert (nach["einspeisung"], nach["netzbezug"]) == (10.8, 21.6), nach
    assert nach["eigenverbrauch"] == P.r3(26.4 - 10.8) and nach["gesamtverbrauch"] == P.r3(26.4 + 21.6 - 10.8), nach
    st = nach["stunden"]
    assert nach["n"] == 24 and (st["pv_kw"], st["einspeisung_kw"], st["netzbezug_kw"]) == (26.4, 10.8, 21.6), st
    assert st["verbrauch_kw"] == nach["gesamtverbrauch"], st
    assert (st["ueberschuss_kw"], st["defizit_kw"]) == (nach["ueberschuss"] or 0.0, nach["defizit"]), (st, nach)   # 0 ⇒ «—»
    assert await kanal_tag(w, PV_KEY, D28) == {h: 0.6 for h in range(24)}


# ── 9. Wiederholbar ──────────────────────────────────────────────────────────────────────────────────────────────────

async def test_9_zweiter_lauf_und_tag_neu(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    from backend.services.zuordnung_wechsel import einzug_rest

    w = await welt_wallboxen(db, monkeypatch, tmp_path)
    await ohne_gespeichertes(w, KEY2, D28)
    await update(w)
    nach = await route_tag(w, D28)
    assert nach == {"wallbox_2": 31.68, "wallbox_5": 16.8, "wallbox_6": 12.0} and await rest_zeilen(w) == 24
    laeufe = [(z["fuellen"]["key"], {**z, "fuellen": {**z["fuellen"], "erledigt": False}}) for z in await L.laeufe_einzug(w)]
    erg = await einzug_rest.vor_phase1(w.sitzungen, w.a.id, laeufe)    # wie ein zweiter erster Lauf
    P.frisch(w)
    assert erg is not None and erg.zeilen == 0 and await rest_zeilen(w) == 24, erg
    r = await E.werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})
    assert "fehler" not in r, r
    assert await route_tag(w, D28) == nach and await kanal_tag(w, KEY2, D28) == {h: 1.32 for h in range(24)}
    with monkeypatch.context() as m:            # zweite Sicherung: das Feld gilt trotz Kanalzeilen als haltend
        echt = einzug_rest._haelt

        async def nur_inv2(db_, anlage_, datum_, key_, es_):
            return key_ == KEY2 and datum_ == D28 or await echt(db_, anlage_, datum_, key_, es_)
        m.setattr(einzug_rest, "_haelt", nur_inv2)
        erg = await einzug_rest.vor_phase1(w.sitzungen, w.a.id, laeufe)
    P.frisch(w)
    print("2g-Probe 9, «Kandidat trotz Kanalzeilen»:", erg)
    assert erg is not None and erg.zeilen == 0 and "vorhandene Zeilen" in erg.ausgelassen.get("2026-10-28", ""), erg
    # Sprengsatz «Rest-Zeilen weg»: ohne sie hält der Rückhalt den Tag wieder, «Tag neu aggregieren» lehnt ab
    await w.db.execute(text("delete from kanal_statistik where familie='stundenrest'"))
    await w.db.commit()
    r = await E.werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})
    print("2g-Probe 9, Sprengsatz «Rest-Zeilen weg»: Tag neu aggregieren", str(r)[:160])
    # Abschnitt 2k (N4): die Werkbank lehnt nicht mehr mit einem Fehler ab, sie antwortet «gehalten» mit dem Satz
    # Abschnitt 4a (H47): der Satz nennt das Feld mit seinem Namen, nicht mit der Kennung.
    assert r.get("status") == "gehalten" and "«WB · Ladung gesamt»" in r.get("quelle_text", ""), r
