"""«Ein Sensor je Feld», Abschnitt 2o — **Proben für Regeln ohne rote Probe** (M10 der dritten Nachmessung).

Die dritte Nachmessung hat 77 Regeln der Teile 2h, 2k und 2i einzeln im Produktcode ausgebaut; 30 blieben ohne rote Probe
(``nm3/e/erg.tsv``). Diese Datei trägt je solcher Regel eine Probe, die mit ausgebauter Regel rot wird — gemessen mit dem
Werkzeug ``k2o/sp2o.py`` (Textersatz im Produktcode einer Baumkopie, Tabelle im Bericht Teil 2o). Die Proben prüfen gebaute
Zahlen; den Sprengsatz trägt das Werkzeug, nicht die Datei (er greift im Produktcode, wie in der Nachmessung).

1. **Laufender Monat (Cockpit → Jahr)** nach «Keine» je Feldart: Bilanz-Felder aus dem Kanal-Ersatz (``bilanz_leser.
   _bilanz_sensoren`` mit der Zuordnung des Tags), Felder außerhalb der Bilanz über ``quellen_leser._mit_keine_feldern``.
2. **Echte Zeilen in der Spanne gelten nicht** (``kanal/regel_null.raender`` und ``stunden_zeilen``): stehen nach der Grenze
   Kanalzeilen des Felds (nachgestellt: Import, älterer Stand), zählt das Feld trotzdem 0 — Tag und Stunde.
3. **«Keine» friert frühere Zeilen ein und hebt spätere auf** (``zuordnung_wechsel/keine.einfrieren``).
4. **Vorschlag «gespeichert»** (``monatsabschluss/views._gespeicherte_summe``): nicht neben einem Sensor-Vorschlag; eingereiht
   vor dem Vormonat.
5. **Nachfüllen liest die Marke vor dem Schreiben neu** (``kanal/nachfuellen._plan_eigene_summe``): ein Einzug, der zwischen dem
   ersten Lesen der Marken und dem Plan läuft, schließt das Nachfüllen aus den Ständen ab.

Welten aus ``test_ein_sensor_je_feld_2i.py`` (T), ``…_2l.py`` (L), ``…_keine.py`` (K), ``…_2k.py`` (ZK), ``…_update.py`` (U),
``…_proben.py`` (E), ``test_sensorwechsel_wegb_loeschen_proben.py`` (P). Läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und
``TZ=Pacific/Auckland`` (stehende Uhr, keine Zeitumstellung im Zeitraum).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

import backend.tests.test_ein_sensor_je_feld_2i as T
import backend.tests.test_ein_sensor_je_feld_2l as L
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

D31, N01, N02 = K.D31, K.N01, K.N02
WB_FID, WB_KEY = K.FELDARTEN["wallbox"][0], K.FELDARTEN["wallbox"][1]


# ── 1. Laufender Monat (Cockpit → Jahr) ───────────────────────────────────────────────────────────────────────────────

async def laufender_monat(w) -> dict:
    from backend.api.routes.aktueller_monat import get_aktueller_monat

    P.frisch(w)
    r = await get_aktueller_monat(w.a.id, 2026, 11, w.db)
    await w.db.rollback()
    return {k: P.r3(getattr(r, k)) for k in ("pv_erzeugung_kwh", "netzbezug_kwh", "wp_strom_kwh", "emob_ladung_kwh")}


#: Feldart → (Größe im laufenden Monat, Soll). November bis 03.11. 03:00 = 51 Stunden; das Feld zählt bis 01.11. 10:00
#: (10 Stunden), die übrigen wie ohne «Keine»: PV 0,6 + 2,0 kWh/h, Netz 0,9, WP 0,8. Wallbox: das E-Auto mit eigenem Zähler trägt
#: den Monat — seit Teil 2s (Q1) nimmt der Monat des Wechsels die Tage, ohne Ladeblöcke: seine Messung über alle 51 Stunden
#: (51 × 1,5 = 76,5; bis 2r 70,5 aus den Ladeblöcken bis zum Vortag).
LAUFEND = {
    "pv_unter_mehreren": ("pv_erzeugung_kwh", P.r3(10 * 0.6 + 51 * 2.0)),
    "pv_einzig": ("pv_erzeugung_kwh", P.r3(10 * 0.6)),
    "netzbezug": ("netzbezug_kwh", P.r3(10 * 0.9)),
    "waermepumpe": ("wp_strom_kwh", P.r3(10 * 0.8)),
    "wallbox": ("emob_ladung_kwh", P.r3(51 * 1.5)),
}


@pytest.mark.parametrize("feldart", list(LAUFEND))
async def test_laufender_monat_nach_keine(db, monkeypatch, stehende_uhr, feldart):  # noqa: F811
    """Cockpit → Jahr, laufender Monat November: das Feld auf «Keine» zählt bis zur Grenze, danach 0 — die übrigen Größen wie
    ohne «Keine». Wallbox: das E-Auto mit eigenem Zähler trägt den Monat des Wechsels (76,5, Teil 2s Q1)."""
    groesse, soll = LAUFEND[feldart]
    w = await T.welt(db, monkeypatch, einzig=feldart == "pv_einzig")
    await T.keine_bis_ende(w, T.FELDARTEN[feldart][0])
    lm = await laufender_monat(w)
    print("2o laufender Monat", feldart, lm)
    assert lm[groesse] == soll, (groesse, lm, soll)


# ── 2. Echte Zeilen in der Spanne gelten nicht ────────────────────────────────────────────────────────────────────────

async def zeilen_in_der_spanne(w, key: str, von: datetime, stunden: int, rate: float) -> int:
    """Nachgestellt: der Kanal des Felds trägt nach der Grenze Zeilen, als liefe der Zähler weiter (``rate`` je Stunde ab dem
    letzten gespeicherten Stand). Returns die Zahl der Zeilen."""
    kid = (await w.db.execute(text("select id from kanal where anlage_id = :a and key = :k"), {"a": w.a.id, "k": key})).scalar()
    letzte = (await w.db.execute(text("select start_ts, sum, familie from kanal_statistik where kanal_id = :k order by start_ts "
                                      "desc limit 1"), {"k": kid})).first()
    t0 = P.ep(von)
    for i in range(stunden):
        await w.db.execute(text("insert into kanal_statistik (kanal_id, start_ts, sum, state, familie) values (:k, :t, :s, :s, :f)"),
                           {"k": kid, "t": t0 + i * P.STUNDE, "s": letzte[1] + (i + 1) * rate, "f": letzte[2]})
    await w.db.commit()
    P.frisch(w)
    return stunden


async def test_echte_zeilen_in_der_spanne_gelten_nicht(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox auf «Keine» (Grenze 01.11. 11:00); danach stehen im Kanal der Wallbox für den 02.11. 24 echte Zeilen (1,32 kWh/h).
    Die Regel-Null gilt in der Spanne trotzdem: 02.11. Wallbox 0,0 im Tag (``raender``) und in jeder Stunde (``stunden_zeilen``);
    die E-Mob-Stunden tragen nur das E-Auto (1,5)."""
    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    n = await zeilen_in_der_spanne(w, WB_KEY, datetime(2026, 11, 1, 23), 24, 1.32)
    tag = (await K.sicht(w, "wallbox_2", [N02]))[N02]
    st = await L.stunden(w, N02)
    eigen = await L.eigener_zaehler(w, WB_KEY, N02)
    print("2o echte Zeilen", n, tag, st, eigen)
    assert tag == 0.0, tag
    assert st == [1.5] * 24, st
    assert eigen == 0.0, eigen


# ── 3. «Keine» friert frühere Zeilen ein und hebt spätere auf ─────────────────────────────────────────────────────────

async def zeile_einfuegen(w, ab: datetime, vorher: dict, nachher: dict) -> int:
    """Eine gültige Zeile des Wallbox-Felds (wie ``verzeichnen`` sie schreibt), ohne Lauf."""
    from backend.models.zuordnung_wechsel import GRUND_FORTSETZUNG, HERKUNFT_WECHSEL, ZuordnungWechsel

    z = ZuordnungWechsel(anlage_id=w.a.id, sensor_key=WB_KEY, erklaert_ts=ab - timedelta(minutes=40), ab_ts=ab, vorher=vorher,
                         nachher=nachher, grund=GRUND_FORTSETZUNG, herkunft=HERKUNFT_WECHSEL)
    w.db.add(z)
    await w.db.commit()
    rid = z.id
    P.frisch(w)
    return rid


async def test_keine_friert_fruehere_ein_und_hebt_spaetere_auf(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Vor «Keine» trägt das Feld zwei gültige Zeilen: eine frühere (20.10., ``vorher`` = früherer HA-Sensor, nicht eingefroren)
    und eine spätere (01.11. 12:00, nach der Grenze 11:00). «Keine» mit «bleiben»: die frühere bekommt ``vorher.art =
    eingefroren`` (kein Lauf liest den früheren Sensor), die spätere wird aufgehoben — die Spanne der Regel-Null bleibt offen,
    die Wallbox zählt am 02.11. 0,0 und das E-Auto 36,0."""
    w = await T.welt(db, monkeypatch)
    frueher = await zeile_einfuegen(w, datetime(2026, 10, 20, 11), {"art": "ha", "entity_id": "sensor.wb_alt0"},
                                    {"art": "ha", "entity_id": K.WB})
    spaeter = await zeile_einfuegen(w, datetime(2026, 11, 1, 12), {"art": "ha", "entity_id": K.WB},
                                    {"art": "ha", "entity_id": K.WB_NEU})
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    rows = {r[0]: r[1:] for r in (await w.db.execute(text(
        "select id, json_extract(vorher, '$.art'), json_extract(vorher, '$.frueher.entity_id'), aufgehoben_durch is null "
        "from zuordnung_wechsel where id in (:f, :s)"), {"f": frueher, "s": spaeter})).all()}
    await w.db.rollback()
    wb = (await K.sicht(w, "wallbox_2", [N02]))[N02]
    ea = (await K.sicht(w, "eauto_5", [N02]))[N02]
    print("2o einfrieren", rows, wb, ea)
    assert rows[frueher] == ("eingefroren", "sensor.wb_alt0", 1), rows
    assert rows[spaeter][2] == 0, rows
    assert (wb, ea) == (0.0, 36.0), (wb, ea)


# ── 4. Vorschlag «gespeichert»: nicht neben einem Sensor-Vorschlag, vor dem Vormonat ─────────────────────────────────

async def test_vorschlag_gespeichert_nicht_neben_sensor_vorschlag(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox mit Sensor, Home Assistant liefert den Oktober: der Vorschlag ist die HA-Statistik (92); «gespeichert» kommt nicht
    dazu (die Summe der gespeicherten Werte ist nur ohne Sensor-Vorschlag ein Vorschlag)."""
    w = await K.welt(db, monkeypatch)
    okt = await T.vorschlaege(w, 2026, 10, 2, "ladung_kwh")
    print("2o Vorschlag mit Sensor", okt)
    assert okt and okt[0][0] == "ha_statistics", okt
    assert not any(q == "gespeichert" for q, *_r in okt), okt


async def test_vorschlag_gespeichert_vor_dem_vormonat(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox auf «Keine», Oktober abgeschlossen (50,0 kWh gespeichert): November schlägt zuerst «gespeichert» 13,2 (85) vor,
    danach den Vormonat 50,0 (80)."""
    from backend.models.investition import InvestitionMonatsdaten

    w = await K.welt(db, monkeypatch)
    await T.keine_bis_ende(w, K.FELDARTEN["wallbox"][0])
    w.db.add(InvestitionMonatsdaten(investition_id=2, jahr=2026, monat=10, verbrauch_daten={"ladung_kwh": 50.0}))
    await w.db.commit()
    nov = await T.vorschlaege(w, 2026, 11, 2, "ladung_kwh")
    print("2o Vorschlag vor Vormonat", nov)
    assert nov[:2] == [("gespeichert", 13.2, 85), ("vormonat", 50.0, 80)], nov


# ── 6. Aufrufer der Zuordnung des Tags: Ladeblöcke im HA-LTS-Weg ──────────────────────────────────────────────────────

async def test_tag_neu_aggregieren_behaelt_die_ladebloecke(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox auf «Keine»: «Tag neu aggregieren» (Tagesweg über die HA-Statistik) bildet die Ladeblöcke des 31.10., 01.11. und
    02.11. wieder aus den Sprüngen des E-Auto-Zählers (je 24 Blöcke, 36,0 kWh) — der Haken liest die Heimlade-Zähler mit der
    Zuordnung des Tags (``emob_ladebloecke_speicher.fahrzeug_zaehler_lts_am_tag``)."""
    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    bl = {}
    for d in (D31, N01, N02):
        r = await K.tag_neu(w, d)
        assert "fehler" not in r and r.get("status") in (None, "ok"), r
        bl[d] = await L.bloecke(w, datetime.combine(d, datetime.min.time()), datetime.combine(d, datetime.max.time()))
    print("2o Ladeblöcke nach Tag neu", bl)
    assert bl == {D31: (24, 36.0), N01: (24, 36.0), N02: (24, 36.0)}, bl


async def test_tageszeilen_tag_nach_der_grenze(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox auf «Keine»; danach beginnen die Kanäle der übrigen Felder erst am 03.11. 00:00 (ihre Zeilen davor gelöscht, die
    Nachfüllung mit Grund — nachgestellt) — 01.11. und 02.11. sind Tageszeilen-Tage und werden über «Tag neu aggregieren» aus
    der Statistik von Home Assistant gebildet. (Bis Etappe 1 «HA-Parität», Lauf 6 trugen diese Kanäle ab 31.10. 23:00 keine
    Zeilen; seitdem ist ein abgeschlossener Tag nach dem Ende einer Quelle gedeckt ohne Wert, kein Tageszeilen-Tag — Harte Regel
    Nr. 2 b und Nr. 3, Entscheid Master H-a.) Der
    Tagesweg folgt der Zuordnung des Tags: 01.11. (Slot-Tag) Wallbox 14,52 in den Slots 0–10 aus dem Gespeicherten, E-Auto 19,5
    ab Slot 11; 02.11. Wallbox 0,0 (Null-Slots aus dem Gespeicherten, nie aus Home Assistant), E-Auto 36,0. Jede erwartete
    Komponente wird geschrieben (7 von 7), die Ladeblöcke bleiben (je 24, 36,0)."""
    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    andere = "(select id from kanal where anlage_id = :a and key != :k)"
    await w.db.execute(text(f"delete from kanal_statistik where start_ts < :t and kanal_id in {andere}"),
                       {"t": P.ep(datetime(2026, 11, 3)), "a": w.a.id, "k": WB_KEY})
    await w.db.execute(text(f"update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{{}}'), '$.grund', 'probe') "
                            f"where kanal_id in {andere}"), {"a": w.a.id, "k": WB_KEY})
    await w.db.commit()
    P.frisch(w)
    ist = {}
    for d in (N01, N02):
        r = await K.tag_neu(w, d)
        ist[d] = {"erwartet": r.get("komponenten_erwartet"), "geschrieben": r.get("komponenten_geschrieben"),
                  "ohne_wert": r.get("komponenten_ohne_wert"),
                  "wb": (await K.sicht(w, "wallbox_2", [d]))[d], "ea": (await K.sicht(w, "eauto_5", [d]))[d],
                  "stunden": await L.stunden(w, d),
                  "bloecke": await L.bloecke(w, datetime.combine(d, datetime.min.time()), datetime.combine(d, datetime.max.time()))}
    print("2o Tageszeilen-Tag", ist)
    for d in (N01, N02):
        assert (ist[d]["erwartet"], ist[d]["geschrieben"], ist[d]["ohne_wert"]) == (7, 7, []), (d, ist[d])
        assert ist[d]["bloecke"] == (24, 36.0), (d, ist[d])
    assert (ist[N01]["wb"], ist[N01]["ea"]) == (14.52, 19.5) and ist[N01]["stunden"] == [1.32] * 11 + [1.5] * 13, ist[N01]
    assert (ist[N02]["wb"], ist[N02]["ea"]) == (0.0, 36.0) and ist[N02]["stunden"] == [1.5] * 24, ist[N02]


async def test_werkbank_vorschau_nennt_die_wallbox_vor_der_grenze(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Werkbank «Tag neu aggregieren», Vorschau (``reaggregator.get_reaggregate_preview``) am 31.10., vor der Grenze: die
    Grenzstände der E-Mobilität sind die der Wallbox (25 Zeitpunkte, ``inv:2:ladung_kwh``), nicht die des E-Autos — die
    Vorschau liest die Zuordnung des Tags, nicht die heutige (dort zählt ab dem Wechsel der E-Auto-Zähler)."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.snapshot.reaggregator import get_reaggregate_preview

    w = await T.welt(db, monkeypatch)
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    r = await get_reaggregate_preview(w.db, a, invs, D31)
    await w.db.rollback()
    keys = [b["sensor_key"] for b in r["boundaries"] if b["sensor_key"] in (WB_KEY, "inv:5:ladung_kwh")]
    print("2o Vorschau 31.10.", {k: keys.count(k) for k in set(keys)})
    assert {k: keys.count(k) for k in set(keys)} == {WB_KEY: 25}, keys


async def _meldung(w, code: str) -> list[str]:
    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    await w.db.rollback()
    return sorted(e.meldung for e in res.ergebnisse if e.code == code)


async def test_checker_komponente_ohne_zaehler_wie_vor_dem_wechsel(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Daten-Checker «Komponente ohne Zähler» (``energieprofil._check_energieprofil_abdeckung`` mit der Zuordnung des heutigen
    Tags): die Wallbox auf «Keine» zählt nach der Regel-Null mit Zähler — ohne Zähler bleibt nach dem Wechsel genau eine
    Komponente wie davor (der Gaszähler der Welt). Gemessen: vor dem Wechsel «1 von 5», danach «1 von 6» (ab dem Wechsel zählt
    das E-Auto mit eigenem Zähler als Komponente dazu)."""
    w = await T.welt(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    vor = await _meldung(w, "komponenten_ohne_zaehler")
    await T.keine_bis_ende(w, T.FELDARTEN["wallbox"][0])
    nach = await _meldung(w, "komponenten_ohne_zaehler")
    print("2o Checker Komponente ohne Zähler", vor, nach)
    assert [m[:10] for m in vor] == ["1 von 5 Ko"] and [m[:10] for m in nach] == ["1 von 6 Ko"], (vor, nach)


# ── 7. «Aus Home Assistant neu übernehmen» an einem gehaltenen Tag · Wortlaut der Werkbank-Vorschau ───────────────────

async def test_spiegel_abgleich_an_gehaltenem_tag_sagt_es(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """2f-Lage 1 (Teildeckung 28.10., der Tag wird gehalten): die Antwort von «Aus Home Assistant neu übernehmen» sagt, dass
    eedc den Tag nicht neu aufbauen konnte, mit dem Satz des Rückhalts — nicht «Tag … neu aufgebaut»; der Fehler der
    Neu-Aggregation ist gesetzt (das Protokoll zählt den Lauf nicht als Erfolg)."""
    import backend.tests.test_ein_sensor_je_feld_2f as F
    from backend.api.routes.energie_profil.repair import spiegel_abgleich_tag_lauf

    w = await F._lage(db, monkeypatch, tmp_path, F.LUECKE)     # Teil 2t (Q2): gehalten wird das Bündel, nicht die Teildeckung
    P.frisch(w)
    antwort, _erg, fehler = await spiegel_abgleich_tag_lauf(w.db, w.a.id, F.D28)
    await w.db.commit()
    print("2o Spiegel-Abgleich gehalten", antwort["reaggregation"].get("status"), fehler, antwort["meldung"])
    assert antwort["reaggregation"].get("status") == "gehalten", antwort["reaggregation"]
    assert fehler and "Behaltene Werte löschen" in fehler, fehler
    assert "konnte eedc nicht neu aufbauen" in antwort["meldung"] and "neu aufgebaut." not in antwort["meldung"], antwort["meldung"]


def test_vorschau_nennt_die_mitschrift_ohne_kennung():
    """Werkbank-Vorschau: eine eingefrorene Quelle, die früher eedcs Mitschrift war (``eingefroren:sensor_snapshots:…``), heißt
    «eedcs eigene Mitschrift der Zählerstände» — keine Kennung im Satz."""
    from backend.services.kanal.verwerfen import QuelleInfo
    from backend.services.verwerfen_vor_quellbeginn import _quelle_satz

    t = P.ep(datetime(2026, 11, 1))
    q = QuelleInfo(gueltig_ab=P.ep(datetime(2026, 10, 1)), bis=t, familie="eingefroren",
                   statistic_id="eingefroren:sensor_snapshots:inv:2:ladung_kwh", verworfen_ts=None, zeilen=744)
    satz = _quelle_satz(q, t)
    print("2o Vorschau", satz)
    assert "eedcs eigene Mitschrift der Zählerstände" in satz and "sensor_snapshots" not in satz, satz


# ── 5. Nachfüllen liest die Marke vor dem Schreiben neu ───────────────────────────────────────────────────────────────

async def test_nachfuellen_liest_die_marke_neu(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Lage N1 (Lab ``inv:57``, ``ZK._ohne_werte_vor_t1``), Update angelegt (Start-Migration), die Marke des Felds noch ohne
    Stände-Teil. Das Nachfüllen aus den Ständen liest die Marken, DANACH läuft der Einzug des Felds (``beim_beginn``) und setzt
    die Marke mit Stände-Teil. Der Plan des Felds liest die Marke neu und schreibt nichts: vor T1 keine Kanalzeile und keine
    Quelle."""
    import backend.tests.test_ein_sensor_je_feld_2k as ZK
    import backend.tests.test_ein_sensor_je_feld_proben as E
    import backend.tests.test_ein_sensor_je_feld_update as U
    from backend.services.kanal.nachfuellen import nachfuellen_eigene_summe
    from backend.services.zuordnung_wechsel.einzug_anlage import anlage_lauf
    from backend.services.zuordnung_wechsel.einzug_update import migriere

    w = await U.altbestand(db, monkeypatch, tmp_path, "kanal", nach=ZK._ohne_werte_vor_t1)
    async with w.sitzungen() as s:
        await migriere(s)
        await s.commit()
    kid = await U._kanal_id(w)
    await w.db.execute(text("update kanal_nachfuellung set ergebnis = json_remove(ergebnis, '$.staende') where kanal_id=:k"),
                       {"k": kid})
    await w.db.commit()
    P.frisch(w)
    P.UHR.stelle(E.JETZT)
    gelaufen = []

    async def einzug_dazwischen(erg):
        gelaufen.append(erg.kanaele)
        await anlage_lauf(w.sitzungen, w.a.id)
    erg = await nachfuellen_eigene_summe(w.sitzungen, w.a.id, jetzt=E.JETZT, nur_vorhandene=True,
                                         beim_beginn=einzug_dazwischen)
    P.frisch(w)
    z, q = await ZK._vor_t1(w)
    print("2o Nachfüllen", gelaufen, dict(erg.uebersprungen), z, q)
    assert gelaufen and gelaufen[0] >= 1, gelaufen
    assert (z, q) == ([], []), (z, q)
