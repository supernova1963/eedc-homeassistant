"""«Ein Sensor je Feld», Abschnitt 4a (L6, 27.11.2026) — die Zeilen des Daten-Checkers zu Feldern mit behaltenen Werten
(``services/daten_checker/datenquelle/behalten.py``), je Zeile eine Probe mit Sprengsatz.

Welt: ``test_ein_sensor_je_feld_proben.welt`` — Wallbox ``sensor.wb`` (kWh, 1,32/h) → ``sensor.wb_neu`` (Wh, Statistik ab
T1 = 29.10. 10:00) mit «Bisherige Werte bleiben» am 01.11. 10:20; der Einzug friert die Zeit vor T1 ein (Zeile «Quelle
gewechselt», Art ``eingefroren``, früher ``sensor.wb``).

* ``quelle_gewechselt``: die Auskunft nennt T1, den früheren und den zugeordneten Sensor; nach «Werte vor dem Sensorbeginn
  verwerfen» (= «Behaltene Werte löschen») ist sie weg. Führt Home Assistant inzwischen ältere Statistik, sagt sie es.
* ``tage_mit_behaltenen_werten``: ein Tag, den der Tagesweg hält (Rückhalt H19), steht mit Grund darin; nach dem Löschen der
  behaltenen Werte ist die Zeile weg.
* ``quelle_gewechselt_doppelt``: derselbe frühere Sensor ist einem zweiten Feld zugeordnet, dessen Kanal ihn vor T1 trägt.
* ``feld_wartet_auf_statistik``: ein Lauf «einzug» wartet, weil Home Assistant für den Sensor keine Langzeitstatistik führt.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Pacific/Auckland`` und ``TZ=UTC``.

Schwesterdateien: test_ein_sensor_je_feld_proben.py (Welt), test_ein_sensor_je_feld_update.py (Update), test_ein_sensor_je_feld_2i.py
(«Keine»), test_fix433_checker_quelle_des_tageswerts.py (Vergleich mit Home Assistant, L5).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_proben as W
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401 — Fixture

P = W.P


def _zeilen(befunde: dict, code: str) -> list[tuple[str, str]]:
    return [tuple(x.split(" || ", 1)) for x in befunde.get(code, [])]


@pytest.mark.parametrize("sprengsatz", ["gebaut", "regel_aus"])
async def test_4a_quelle_gewechselt_und_der_weg_sie_zu_loeschen(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Die Auskunft steht nach dem Einzug da (T1 29.10. 10:00, früher ``sensor.wb``, ab T1 ``sensor.wb_neu``) und ist nach
    «Werte vor dem Sensorbeginn verwerfen» weg. Sprengsatz «Regel aus» (keine Zeile gilt als eingefroren) ⇒ keine Auskunft."""
    w = await W.welt(db, monkeypatch, "kanal", tmp_path)
    if sprengsatz != "gebaut":
        import backend.services.snapshot.eingefroren as EF

        monkeypatch.setattr(EF, "_ist_eingefroren", lambda _v: False)
    z = _zeilen(await P.befunde(w), "quelle_gewechselt")
    if sprengsatz != "gebaut":
        assert z == []
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a quelle_gewechselt", meldung, "|", details)
    assert meldung.endswith(": Quelle gewechselt am 29.10.2026 10:00 Uhr"), meldung
    assert ("bis 29.10.2026 10:00 Uhr stammen aus dem Sensor sensor.wb, ab 29.10.2026 10:00 Uhr aus dem Sensor sensor.wb_neu "
            "in Home Assistant. Der Übergang ist gewollt") in details, details
    assert "inzwischen" not in details and "inv:" not in meldung + details
    r = await W.werkbank(w, "verwerfen_vor_quellbeginn", {"kanal": W.KEY})
    assert r.get("behaltene_geloescht") is True, r
    assert _zeilen(await P.befunde(w), "quelle_gewechselt") == []


@pytest.mark.parametrize("lage", ["aelter", "wie_vorher"])
async def test_4a_quelle_gewechselt_nennt_aeltere_statistik(db, monkeypatch, stehende_uhr, tmp_path, lage):  # noqa: F811
    """Konzept §6 Nr. 6: führt Home Assistant für den zugeordneten Sensor inzwischen Statistik ab 27.10. 00:00 (vor T1), nennt
    die Auskunft es («Home Assistant führt … inzwischen Statistik seit 27.10.2026 00:00 Uhr»); ohne ältere Statistik nicht."""
    w = await W.welt(db, monkeypatch, "kanal", tmp_path)
    if lage == "aelter":
        m = w.mids[W.WB_NEU]
        from backend.tests.ha_lts_helfer import STAND_VERSATZ
        with w.svc._engine.begin() as c:
            c.execute(text("delete from statistics where metadata_id=:m"), {"m": m})
            t, s = P.ep(datetime(2026, 10, 27)), 0.0
            while t <= P.ep(datetime(2026, 11, 3, 2)):
                s += 1100.0
                c.execute(text(f"insert into statistics (metadata_id, start_ts, state, sum) values (:m, :t, :s + {STAND_VERSATZ}, :s)"),
                          {"m": m, "t": t, "s": s})
                t += 3600
    _meldung, details = _zeilen(await P.befunde(w), "quelle_gewechselt")[0]
    satz = ("Home Assistant führt für sensor.wb_neu inzwischen Statistik seit 27.10.2026 00:00 Uhr. Die Zeit davor zeigt eedc "
            "weiter mit den behaltenen Werten")
    assert (satz in details) == (lage == "aelter"), details


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_vermerk"])
async def test_4a_tage_mit_behaltenen_werten(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Kanalzeilen und Stände des Felds vor T1 weg (wie ``test_rueckhalt_tag_bleibt``): der Nachtlauf hält den 28.10. ⇒ «der
    28.10.2026 wird nicht neu gebildet» mit dem Grund «nur den Tageswert»; nach «Werte vor dem Sensorbeginn verwerfen» ist die
    Zeile weg. Sprengsatz «ohne Vermerk» (der Tagesweg vermerkt den gehaltenen Tag nicht) ⇒ keine Zeile."""
    from backend.services.snapshot import gehaltene_tage

    if sprengsatz != "gebaut":
        async def _nichts(*_a, **_k):
            return None
        monkeypatch.setattr(gehaltene_tage, "vermerke", _nichts)
    w = await W.welt(db, monkeypatch, "bestand", tmp_path)
    await w.db.execute(text("delete from _bak_kanal_statistik where start_ts < :t and kanal_id in (select id from kanal "
                            "where key=:k)"), {"t": P.ep(W.T1), "k": W.KEY})
    await w.db.execute(text("delete from _bak_sensor_snapshots where sensor_key=:k and zeitpunkt <= '2026-10-29 10:00:00.000000'"),
                       {"k": W.KEY})
    await w.db.commit()
    await W.zurueck(w)
    await W.nachtlauf(w, W.D28)
    assert (await W.tageszeile(w, W.D28)).get("wallbox_2") == 31.68
    z = _zeilen(await P.befunde(w), "tage_mit_behaltenen_werten")
    if sprengsatz != "gebaut":
        assert z == []
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a tage", meldung, "|", details)
    assert meldung.endswith(": der 28.10.2026 wird nicht neu gebildet"), meldung
    assert "deshalb nicht neu: 28.10.2026." in details and "nur den Tageswert des Felds" in details, details
    r = await W.werkbank(w, "verwerfen_vor_quellbeginn", {"kanal": W.KEY})
    assert r.get("behaltene_geloescht") is True, r
    assert _zeilen(await P.befunde(w), "tage_mit_behaltenen_werten") == []


@pytest.mark.parametrize("sprengsatz", ["gebaut", "nach_t1"])
async def test_4a_quelle_gewechselt_doppelt(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Der frühere Sensor ``sensor.wb`` ist zusätzlich der Einspeisung zugeordnet, deren Kanal ihn ab 30.09. 19:00 trägt ⇒
    Warnung «dieselben Werte zählen auch in …» mit dem Zeitraum bis T1 und dem Sprung in die Reparatur-Werkbank.
    Sprengsatz «nach T1» (der Kanal der Einspeisung trägt ``sensor.wb`` erst ab 30.10.) ⇒ keine Warnung."""
    w = await W.welt(db, monkeypatch, "bestand", tmp_path)
    a = await P.anlage(w)
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": W.WB}
    flag_modified(a, "sensor_mapping")
    ab = W.HIST if sprengsatz == "gebaut" else P.ep(datetime(2026, 10, 30))
    kid = (await w.db.execute(text("insert into kanal (anlage_id, key, einheit, art) values (:a, 'basis:einspeisung', 'kWh', "
                                   "'sum') returning id"), {"a": w.a.id})).scalar_one()
    await w.db.execute(text("insert into kanal_quelle (kanal_id, gueltig_ab, familie, statistic_id, offset, teilung) values "
                            "(:k, :ab, 'spiegel', :e, 0.0, 0)"), {"k": kid, "ab": ab, "e": W.WB})
    await w.db.commit()
    P.frisch(w)
    z = _zeilen(await P.befunde(w), "quelle_gewechselt_doppelt")
    if sprengsatz != "gebaut":
        assert z == []
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a doppelt", meldung, "|", details)
    assert "dieselben Werte zählen auch in «Einspeisung»" in meldung, meldung
    assert ("stammen vom Sensor sensor.wb. Derselbe Sensor ist heute «Einspeisung» zugeordnet, und eedc übernimmt "
            "dort seine Werte seit 30.09.2026 19:00 Uhr — von 30.09.2026 19:00 bis 29.10.2026 10:00 Uhr") in details, details


@pytest.mark.parametrize("status", ["laeuft", "fertig"])
async def test_4a_feld_wartet_auf_statistik(db, monkeypatch, stehende_uhr, tmp_path, status):  # noqa: F811
    """Ein Lauf «einzug» des Felds steht offen mit dem Grund «Home Assistant führt für sensor.ohne noch keine
    Langzeitstatistik» ⇒ Warnung mit dem Sensor und dem Sprung «Sensor zuordnen» zum Feld. Ist der Lauf fertig ⇒ keine Zeile."""
    from backend.services.zuordnung_wechsel.einzug import SATZ_OHNE_STATISTIK
    from backend.services.zuordnung_wechsel.korrektur_lauf import FUELLEN_PRAEFIX, PRAEFIX

    w = await W.welt(db, monkeypatch, "bestand", tmp_path)
    wert = {"anlage_id": w.a.id, "sensor_key": "inv:4:stromverbrauch_kwh", "tage": [], "erledigt": 0, "status": status,
            "art": "einzug", "fehler": [{"tag": None, "grund": f"{FUELLEN_PRAEFIX}KorrekturNichtStartbar: "
                                                              f"{SATZ_OHNE_STATISTIK.format(eid='sensor.ohne')}"}],
            "fuellen": {"art": "einzug", "key": "inv:4:stromverbrauch_kwh", "erledigt": False}}
    from backend.models.settings import Settings

    w.db.add(Settings(key=PRAEFIX + "probe4a", value=wert))
    await w.db.commit()
    P.frisch(w)
    z = _zeilen(await P.befunde(w), "feld_wartet_auf_statistik")
    if status != "laeuft":
        assert z == []
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a wartet", meldung, "|", details)
    assert meldung.endswith(": eedc wartet auf die Statistik von sensor.ohne"), meldung
    assert details.startswith("Home Assistant führt für sensor.ohne keine Langzeitstatistik."), details


# ── L10 (Abschnitt 4a): «Gespeicherter Monatswert passt nicht mehr» läuft nach dem Einzug beim Update an ─────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_einzug"])
async def test_4a_monatswert_ueberholt_nach_dem_update(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Altbestand 4.3.2 (``test_ein_sensor_je_feld_update``): Oktober mit ``sensor.wb`` abgeschlossen (31 × 24 × 1,32 − die
    Stunden vor dem Weltbeginn), am 01.11. die Zuordnung auf ``sensor.wb_neu`` ohne Zeile. Nach dem Update übernimmt eedc ab
    T1 = 29.10. 10:00 die Werte von ``sensor.wb_neu`` (1,1 statt 1,32 je Stunde) ⇒ der gespeicherte Oktober passt nicht mehr:
    «Seit der Übernahme der Werte des zugeordneten Sensors am …». Sprengsatz «ohne Einzug» (die Migration legt keinen Lauf an)
    ⇒ keine Zeile (die Quelle des Oktobers ist unverändert)."""
    import backend.tests.test_ein_sensor_je_feld_update as U

    w = await U.altbestand(db, monkeypatch, tmp_path, "kanal", vor=P.monatsabschluss_oktober)
    if sprengsatz != "gebaut":
        from backend.services.zuordnung_wechsel import einzug_update

        monkeypatch.setattr(einzug_update, "_gruende", lambda *_a: [])
    await U.update(w)
    z = _zeilen(await P.befunde(w), "monatswert_ueberholt")
    if sprengsatz != "gebaut":
        assert z == [], z
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a monatswert", meldung, "|", details)
    assert meldung.endswith(": gespeicherter Monatswert 10/2026 passt nicht mehr zur Quelle"), meldung
    assert "Seit der Übernahme der Werte des zugeordneten Sensors am " in details, details


# ── H33 (a): Gerät auf «Keine», nicht stillgelegt, die Anlage zählt weiter ─────────────────────────────────────────────

@pytest.mark.parametrize("lage", ["gebaut", "stillgelegt", "sensor_zurueck"])
async def test_4a_keine_geraet_zaehlt_weiter(db, monkeypatch, stehende_uhr, lage):  # noqa: F811
    """Welt ``test_ein_sensor_je_feld_keine`` mit Einspeisung (0,3 kWh/h): PV-Modul 1 am 01.11. 10:20 mit «bleiben» auf «Keine»
    (Grenze 11:00), die Anlage speist danach weiter ein ⇒ Warnung «steht seit 01.11.2026 11:00 Uhr auf «Keine», die Anlage
    speist aber weiter ein» mit dem Sprung «Sensor zuordnen». Ist das Modul zum 01.11. stillgelegt ⇒ keine Zeile (Sprengsatz
    der Regel «nicht stillgelegt»). Wird der Sensor wieder zugeordnet (Weg 1 des Lösungswegs, «bleiben») ⇒ die Zeile ist weg."""
    from datetime import date as _date

    import backend.tests.test_ein_sensor_je_feld_keine as K
    from backend.tests import ha_lts_helfer as H

    w = await K.welt(db, monkeypatch)
    es = "sensor.netz_einsp"
    w.serien[es] = (P.ep(P.START) - 5 * P.STUNDE, lambda _e: 0.3)
    w.mids[es] = H.sensor(w.svc, es, "kWh", has_sum=True)
    a = await P.anlage(w)
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": es}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    r = await K.setzen(w, "inv_energy_1_pv_erzeugung_kwh", {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    if lage == "stillgelegt":
        await w.db.execute(text("update investitionen set stilllegungsdatum = :d where id = 1"), {"d": _date(2026, 11, 1)})
        await w.db.commit()
        P.frisch(w)
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)
    if lage == "sensor_zurueck":
        r = await K.setzen(w, "inv_energy_1_pv_erzeugung_kwh", {"quelle": "ha_app", "entity_id": K.PV, "grund": "fortsetzung"})
        assert r.get("gespeichert") is True, r
        await P.betrieb_bis(w, K.ENDE + timedelta(hours=1), K.ENDE + timedelta(hours=3))
        P.UHR.stelle(K.ENDE + timedelta(hours=3, minutes=20))
    z = _zeilen(await P.befunde(w), "keine_geraet_zaehlt_weiter")
    if lage != "gebaut":
        assert z == [], z
        return
    assert len(z) == 1, z
    meldung, details = z[0]
    print("4a keine", meldung, "|", details)
    assert meldung.endswith(": steht seit 01.11.2026 11:00 Uhr auf «Keine», die Anlage speist aber weiter ein"), meldung
    assert details.startswith("Das Feld hat seit 01.11.2026 11:00 Uhr keine Quelle und zählt seitdem 0."), details


# ── H44 (a): HA-Vergleich am Tag der Grenze einer Wallbox auf «Keine» — das E-Auto nur in seinen Stunden ────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_grenzen"])
async def test_4a_vergleich_e_auto_am_tag_der_grenze(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Welt 2i: Wallbox am 01.11. 10:20 mit «bleiben» auf «Keine» (Grenze 11:00), E-Auto 5 mit eigenem Zähler (1,5 kWh/h). Am
    01.11. zeigt eedc das E-Auto ab der Grenze (14 Stunden = 21,0); der Vergleich liest es seit H44 über dieselben Stunden ⇒
    keine «Abweichung» am E-Auto. Sprengsatz «ohne Grenzen» (der Vergleich gibt die Grenzen nicht an die HA-Tagestabelle) ⇒
    «Auto: … 2026-11-01: 21,0 → 36,0 kWh» (Messung H44). Seit 4b (C1) vergleicht die Prüfung nur Werte aus der Tageszeile;
    beide Arme stellen die Tage deshalb als Tageszeilen-Tage (``WeichenBereich.aus_kanal`` nein), damit der Vergleich läuft."""
    import backend.tests.test_ein_sensor_je_feld_2i as I
    from backend.services.energie_profil.mengen_weiche_bereich import WeichenBereich

    monkeypatch.setattr(WeichenBereich, "aus_kanal", lambda self, d, k: False)
    if sprengsatz != "gebaut":
        import backend.services.snapshot.lts_aggregator as LA

        echt = LA.get_komponenten_tageskwh_lts

        async def _ohne_tagesweg(*_a, **_k):     # 4b: der Leser ohne die Argumente des Schreibers
            return {}
        monkeypatch.setattr(LA, "tag_kwargs", _ohne_tagesweg)

        async def _ohne_grenzen(*a, grenzen=None, **k):
            return await echt(*a, **k)
        monkeypatch.setattr(LA, "get_komponenten_tageskwh_lts", _ohne_grenzen)
    w = await I.welt(db, monkeypatch)
    await I.keine_bis_ende(w, I.FELDARTEN["wallbox"][0])
    b = await P.befunde(w)
    auto = [x for x in b.get("drift_komponente", []) if x.startswith("Auto")]
    print("4a H44", sprengsatz, auto)
    if sprengsatz == "gebaut":
        assert auto == [], auto
    else:
        assert any("2026-11-01: 21,0 → 36,0 kWh" in x for x in auto), auto



# ── Vermerk Zeile 278–282: an einem gehaltenen Tag vergleicht der Daten-Checker kein Feld ───────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "regel_aus"])
async def test_4a_gehaltener_tag_ohne_vergleich(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Der 28.10. ist gehalten (wie oben). Home Assistant berichtigt danach den Wärmepumpen-Zähler am 28.10. (+3 kWh) — der Tag
    kann diese Berichtigung nicht übernehmen, solange er gehalten ist; der Vergleich nennt den 28.10. deshalb für kein Feld (die
    Zeile «Tage mit behaltenen Werten» sagt, warum). Sprengsatz «Regel aus» ⇒ «Abweichung» der WP am 28.10. mit einem Knopf,
    der den Tag nicht ändert."""
    if sprengsatz != "gebaut":
        from backend.services.daten_checker.datenquelle.ha_vergleich import HaVergleich

        async def _nie(self, _d):
            return False
        monkeypatch.setattr(HaVergleich, "tag_gehalten", _nie)
    w = await W.welt(db, monkeypatch, "bestand", tmp_path)
    await w.db.execute(text("delete from _bak_kanal_statistik where start_ts < :t and kanal_id in (select id from kanal "
                            "where key=:k)"), {"t": P.ep(W.T1), "k": W.KEY})
    await w.db.execute(text("delete from _bak_sensor_snapshots where sensor_key=:k and zeitpunkt <= '2026-10-29 10:00:00.000000'"),
                       {"k": W.KEY})
    await w.db.commit()
    await W.zurueck(w)
    await W.nachtlauf(w, W.D28)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 3.0, state = state + 3.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[W.WP], "t": P.ep(datetime(2026, 10, 28, 12))})
    b = await P.befunde(w)
    am_28 = [x for x in b.get("drift_komponente", []) + b.get("drift_tag", []) if "2026-10-28" in x]
    print("4a gehalten", sprengsatz, am_28)
    assert bool(am_28) == (sprengsatz != "gebaut"), am_28
