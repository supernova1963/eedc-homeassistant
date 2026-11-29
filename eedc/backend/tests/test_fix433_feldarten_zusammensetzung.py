"""Fix 4.3.3 (P3, 24.11.2026) — Proben für die Feldarten mit eigener Zusammensetzung: der Daten-Checker vergleicht einen Tag mit
dem zugeordneten Sensor (``daten_checker/datenquelle/ha_vergleich.py``; bis «Ein Sensor je Feld» L5 mit der Quelle, aus der
der Tageswert entstand), auch bei Balkonkraftwerk, E-Auto (Heimlade-Felder), Sonstiges-Erzeuger und PV gesamt (Anlagenzähler
hinter dem Wechselrichter).

Welt und Fälle wie im Nachtrag von ``test_fix433_checker_quelle_des_tageswerts.py`` (Gerät = Investition 2 der Welt mit Typ
und Zuordnung je Feldart; PV gesamt = ``basis``-Zuordnung, die beiden PV-Module ohne eigenen Zähler): alter Sensor kWh mit Lücke
28.10. 22:00 – 30.10. 07:00, neuer Sensor Wh mit eigener Vorgeschichte, Zuordnung am 01.11. 10:20 ohne verzeichneten Wechsel.

* (a) Wechsel ohne Zeile ⇒ der Kanal trägt nur den zugeordneten Sensor (L1), kein Befund der Vergleichs-Prüfungen (außer am
  Weltbeginn, benannte Grenze);
* (b) echte Abweichung am zugeordneten Sensor (+ Menge am 31.10. in HA nach dem Spiegeln) ⇒ genau ein Befund, der den 31.10.
  nennt; sein Knopf beseitigt ihn (bis L5 an der damaligen Quelle gestellt);
* (c) Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» ⇒ kein neuer Vergleichs-Befund; jeder neue Befund mit Knopf
  verschwindet mit seinem Knopf — oder die Werkbank lehnt ab (festgehalten in ``ABGELEHNT_E1``: Regel E1, nur vor T1).

Sonstiges-Erzeuger und PV gesamt zeigten bis L5 einen Fehler des Vergleichs (Wahl der damaligen Quelle nach der Gruppe); seit
L5 gibt es diese Wahl nicht mehr, beide laufen mit (Abschnitt 4a).

Die Datei liest keine Wanduhr und läuft mit ``TZ=Pacific/Auckland`` und ``TZ=UTC`` (keine Zeitumstellung im Zeitraum).

Schwesterdateien: test_fix433_checker_quelle_des_tageswerts.py (Wallbox, Bilanz, Speicher, Wärmepumpe, Sonstiges-Verbraucher).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_fix433_checker_quelle_des_tageswerts as F
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401 — Fixture

P = F.P
ALT_X, NEU_X, NEBEN = F.ALT_X, F.NEU_X, F.NEBEN
#: Feldart → (Investition-Typ, Parameter, Feld, Kanal-Schlüssel, Nebenfeld oder None, PV-Module mit eigenem Zähler?)
FELDARTEN = {
    "bkw": ("balkonkraftwerk", {}, "pv_erzeugung_kwh", "inv:2:pv_erzeugung_kwh", None, True),
    "eauto_heimladung": ("e-auto", {}, "ladung_netz_kwh", "inv:2:ladung_netz_kwh", "ladung_pv_kwh", True),
    "sonstiges_erzeuger": ("sonstiges", {"kategorie": "erzeuger"}, "erzeugung_kwh", "inv:2:erzeugung_kwh", None, True),
    "pv_gesamt": (None, None, "pv_gesamt", "basis:pv_gesamt", None, False),
}
#: Raten je Stunde: alter Sensor (kWh), neuer Sensor (Wh, eigene Geschichte), Nebenfeld (kWh) — unter den Deckeln der Felder.
RATEN = {"bkw": (0.3, 250.0, 0.0)}
#: Fix 4.3.3 Abschluss: bis L5 angehalten (Wahl der damaligen Quelle nach der Gruppe, ``FIX-433-ABSCHLUSS-2026-11-24.md``) — seit
#: «Ein Sensor je Feld» L5 liest der Vergleich je Feld den zugeordneten Sensor; keine Feldart ist mehr angehalten.
ANGEHALTEN: dict = {}
GEPRUEFT = [a for a in FELDARTEN if a not in ANGEHALTEN]
#: Code, der die echte Abweichung meldet, und die Menge (kWh am 31.10.).
#: Seit «Ein Sensor je Feld» 4b (C1) sind die Tage nach dem Wechsel Tage aus den gespeicherten Stundenwerten — die Abweichung meldet
#: «gespeicherte Stundenwerte weichen ab» (bis 4b ``drift_tag``/``drift_komponente``).
ABWEICHUNG = {a: ("stundenwerte_weichen_von_ha_ab", 6.0) for a in ("bkw", "eauto_heimladung", "sonstiges_erzeuger", "pv_gesamt")}


def _zuordnen(a, art: str, sensor: str, feld: str | None = None) -> None:
    typ, _param, f, _key, _neben, _pv = FELDARTEN[art]
    if typ is None:
        a.sensor_mapping.setdefault("basis", {})[feld or f] = {"strategie": "sensor", "sensor_id": sensor}
    else:
        a.sensor_mapping["investitionen"].setdefault("2", {"felder": {}})["felder"][feld or f] = {
            "strategie": "sensor", "sensor_id": sensor}
    flag_modified(a, "sensor_mapping")


async def _welt(db, monkeypatch, art: str, *, wechsel: bool):
    from backend.models.investition import Investition

    typ, param, _f, _key, neben, pv_zaehler = FELDARTEN[art]
    r_alt, r_neu, r_neben = RATEN.get(art, (1.32, 1100.0, 0.3))
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), ALT_X: (v, lambda _e, r=r_alt: r),
              NEU_X: (v, lambda _e, r=r_neu: r)}
    if neben:
        serien[NEBEN] = (v, lambda _e, r=r_neben: r)
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC} if pv_zaehler else {}, mqtt=False)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[NEU_X]})
    g = await db.get(Investition, 2)
    if typ is not None:
        g.typ, g.parameter = typ, dict(param)
    else:                                                    # PV gesamt: das Gerät 2 ist eine Wallbox ohne Zuordnung
        a0 = await P.anlage(w)
        a0.sensor_mapping["investitionen"].pop("2", None)
        flag_modified(a0, "sensor_mapping")
    a = await P.anlage(w)
    _zuordnen(a, art, ALT_X)
    if neben:
        _zuordnen(a, art, NEBEN, neben)
    await db.commit()
    P.frisch(w)
    if wechsel:
        echt = w.ha_bis

        def ha_bis(b: int) -> None:
            echt(b)
            with w.svc._engine.begin() as c:
                c.execute(text("delete from statistics where metadata_id = :m and start_ts between :a and :b"),
                          {"m": w.mids[ALT_X], "a": P.ep(F.LUECKE[0]), "b": P.ep(F.LUECKE[1])})
        w.ha_bis = ha_bis
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)

    async def _ohne_boerse(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    if wechsel:
        await P.betrieb_bis(w, P.START, F.WECHSEL.replace(minute=0))
        P.UHR.stelle(F.WECHSEL)
        a = await P.anlage(w)
        _zuordnen(a, art, NEU_X)                             # ohne verzeichneten Wechsel
        await w.db.commit()
        P.frisch(w)
        await P.betrieb_bis(w, F.WECHSEL.replace(minute=0) + timedelta(hours=1), F.ENDE)
    else:
        await P.betrieb_bis(w, P.START, F.ENDE)
    P.UHR.stelle(F.ENDE + timedelta(minutes=20))
    return w


def _vergleich(befunde) -> list[str]:
    return [f"{e.code}: {e.meldung}" for e in befunde if e.code in F.VERGLEICH_CODES
            and not e.meldung.startswith(P.WELTBEGINN.isoformat())]


@pytest.mark.parametrize("art", GEPRUEFT)
async def test_p3_a_quellenwechsel_ohne_befund(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    w = await _welt(db, monkeypatch, art, wechsel=True)
    quellen = (await w.db.execute(text(
        "select q.statistic_id from kanal_quelle q join kanal k on k.id = q.kanal_id where k.anlage_id = :a and k.key = :k "
        "order by q.gueltig_ab"), {"a": w.a.id, "k": FELDARTEN[art][3]})).scalars().all()
    assert list(quellen) == [NEU_X], quellen                 # L5/L1: der zugeordnete Sensor für die Zeit seiner Statistik
    treffer = _vergleich(await F._befundliste(w))
    assert not treffer, treffer


@pytest.mark.parametrize("art", [a for a in ABWEICHUNG if a in GEPRUEFT])
async def test_p3_b_echte_abweichung_gemeldet_und_vom_knopf_beseitigt(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    code, menge = ABWEICHUNG[art]
    w = await _welt(db, monkeypatch, art, wechsel=True)
    with w.svc._engine.begin() as c:                         # der zugeordnete Sensor führt Wh
        c.execute(text("update statistics set sum = sum + :x, state = state + :x where metadata_id = :m and start_ts >= :t"),
                  {"x": menge * 1000.0, "m": w.mids[NEU_X], "t": P.ep(datetime(2026, 10, 31, 12))})
    alle = await F._befundliste(w)
    befunde = [e for e in alle if e.code == code and not e.meldung.startswith(P.WELTBEGINN.isoformat())]
    assert len(befunde) == 1 and "2026-10-31" in (befunde[0].meldung + str(befunde[0].werte)), _vergleich(alle)
    assert _vergleich(alle) == [f"{code}: {befunde[0].meldung}"], _vergleich(alle)
    await F._knopf(w, befunde[0].action)
    assert not _vergleich(await F._befundliste(w))


@pytest.mark.parametrize("art", GEPRUEFT)
async def test_p3_c_werkbank_verwerfen_ohne_befund_mit_knopf_der_nichts_aendert(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    w = await _welt(db, monkeypatch, art, wechsel=False)
    vorher = {(e.code, e.meldung) for e in await F._befundliste(w)}
    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType.VERWERFEN_VOR_ZEITPUNKT,
                                              params={"kanal": FELDARTEN[art][3], "zeitpunkt": "2026-10-31T12:00"}), w.db)
    except ValueError as e:
        # «Ein Sensor je Feld», E1/L8 (Abschnitt 1): an einem HA-Feld nur vor T1 — der Zeitpunkt 31.10. 12:00 liegt in der
        # Statistik des zugeordneten Sensors ⇒ Ablehnung mit dem Satz und dem Lösungsweg in Home Assistant
        # (``verwerfen_vor_zeitpunkt.SATZ_IN_DER_STATISTIK``); bis dahin die Ablehnung «nicht möglich» (Bestandstag).
        from backend.services.verwerfen_vor_zeitpunkt import SATZ_IN_DER_STATISTIK

        assert art in ABGELEHNT_E1, (art, str(e))
        assert SATZ_IN_DER_STATISTIK.split("{eid}")[0] in str(e) and "Statistik seit" in str(e), (art, str(e))
        return
    assert art not in ABGELEHNT_E1
    await execute(p.plan_id, w.db)
    await w.db.commit()
    await P.laeufe()
    neu = [e for e in await F._befundliste(w) if (e.code, e.meldung) not in vorher]
    assert not _vergleich(neu), _vergleich(neu)
    # jeder neue Befund mit Knopf: der Knopf beseitigt ihn — außer am Weltbeginn (benannte Grenze «erster Tag einer Statistik»,
    # ``drift_tag.md``; nach dem Verwerfen eines PV-Felds nennt die Zeile nur noch die übrigen Erzeuger)
    for e in [e for e in neu if e.action is not None and not e.meldung.startswith(P.WELTBEGINN.isoformat())]:
        await F._knopf(w, e.action)
        assert (e.code, e.meldung) not in {(x.code, x.meldung) for x in await F._befundliste(w)}, e.meldung
    assert {e.code for e in neu if not e.meldung.startswith(P.WELTBEGINN.isoformat())} <= F.NEU_OHNE_KNOPF, \
        [f"{e.code}: {e.meldung}" for e in neu]


#: Feldarten, an denen die Werkbank in dieser Welt ablehnt (gemessen; E1: alle vier sind HA-Felder, der Zeitpunkt liegt in der
#: Statistik des zugeordneten Sensors; Sonstiges-Erzeuger und PV gesamt laufen seit L5 mit, Abschnitt 4a).
ABGELEHNT_E1: set = {"bkw", "eauto_heimladung", "sonstiges_erzeuger", "pv_gesamt"}
