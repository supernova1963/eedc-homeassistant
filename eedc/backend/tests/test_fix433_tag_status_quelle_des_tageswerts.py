"""Fix 4.3.3 (P2, 24.11.2026) — Cockpit → Tag, Hinweis am leeren Tag («Home Assistant hat die Werte noch») liest über denselben
Leser wie der Daten-Checker (``daten_checker/datenquelle/ha_vergleich.py``); seit «Ein Sensor je Feld» (L5, Abschnitt 4a) je Feld
den zugeordneten Sensor.

Gemessen vor dem Bau (``~/.claude/plans/golden-master/fix-433-abschluss-2026-11-24/p2_vorher.txt``): an einem geleerten Tag vor
einem Sensorwechsel nannte der Hinweis die eigene Vorgeschichte des NEUEN Sensors («WB 26.4 kWh») — auch am Tag, an dem der
damalige Zähler in Home Assistant gar nichts führt; nach einem Werkbank-Verwerfen nannte er das verworfene Feld.

Welt: ``test_sensorwechsel_wegb_loeschen_proben`` (HA-Attrappe, stehende Uhr, echte Stundenläufe). Ein Tag ohne Tages- und
Stundenzeilen entsteht im Betrieb dieser Welt nicht — er wird für die Probe geleert (die Lage «Dieser Tag wurde nie
aggregiert»). Proben:

* (a) Sensorwechsel ohne verzeichneten Wechsel, alter Zähler mit Lücke 28.10. 22:00 – 30.10. 07:00, neuer mit eigener
  Vorgeschichte: seit L5 gilt der neue Zähler für die ganze Zeit seiner Statistik (Einzug) — am geleerten 29.10. und 31.10.
  nennt der Hinweis ihn (26,4 kWh), und «Tag nachrechnen» bildet den Tag mit diesem Wert neu (bis L5: der damalige Zähler,
  am 29.10. ohne Hinweis);
* (b) Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» (PV Feld vor 31.10. 12:00): seit «Ein Sensor je Feld» (E1)
  abgelehnt — der Zeitpunkt liegt in der Statistik des zugeordneten Sensors; das Feld bleibt, der Hinweis am geleerten 29.10.
  nennt beide PV-Felder;
* (c) echter Fall: ein Tag ohne Werte, Home Assistant hat Werte ⇒ Hinweis mit Knopf, der Knopf beseitigt ihn.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Pacific/Auckland`` und ``TZ=UTC`` (keine Zeitumstellung im Zeitraum).

Schwesterdateien: test_tag_status_leere_tagessicht.py (Lagen mit gestelltem HA-Leser), test_fix433_checker_quelle_des_tageswerts.py
(derselbe Leser im Daten-Checker).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401 — Fixture

WB_NEU = "sensor.wb_neu"
WECHSEL = datetime(2026, 11, 1, 10, 20)
ENDE = datetime(2026, 11, 3, 3)
LUECKE = (datetime(2026, 10, 28, 22), datetime(2026, 10, 30, 7))


async def _ohne_netz(w, monkeypatch) -> None:
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)

    async def _ohne(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne)


async def _status(w, d: date):
    from backend.services.energie_profil.tag_status import baue_tag_status

    P.frisch(w)
    s = await baue_tag_status(w.db, await P.anlage(w), d)
    await w.db.rollback()
    return s


async def _leere(w, d: date) -> None:
    for tabelle in ("tages_energie_profil", "tages_zusammenfassung"):
        await w.db.execute(text(f"delete from {tabelle} where anlage_id = :a and datum = :d"), {"a": w.a.id, "d": d.isoformat()})
    await w.db.commit()


async def _knopf(w, d: date) -> None:
    """Der Knopf «Tag nachrechnen» der leeren Tagessicht (``POST reaggregate-tag``, ``v4/TagLeerGrund.tsx``)."""
    from backend.api.routes.energie_profil.repair import tag_neu_aufbauen_antwort

    P.frisch(w)
    await tag_neu_aufbauen_antwort(w.db, w.a.id, d, True)
    await w.db.commit()
    await P.laeufe()
    P.frisch(w)


async def _erzeuger(w, d: date) -> dict:
    from backend.services.energie_profil.tage_werte import baue_tage_werte

    P.frisch(w)
    zeilen = await baue_tage_werte(w.db, await P.anlage(w), d, d)
    await w.db.rollback()
    return dict(zeilen[0].erzeuger_kwh or {}) if zeilen else {}


async def test_a_sensorwechsel_leerer_tag_nennt_den_zugeordneten_sensor(db, monkeypatch, stehende_uhr):  # noqa: F811
    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.WB: (v, lambda _e: 1.32), WB_NEU: (v, lambda _e: 1100.0)}, {"wb": P.WB},
                          mqtt=False)
    with w.svc._engine.begin() as c:                         # der neue Zähler führt Wh
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[WB_NEU]})
    echt = w.ha_bis

    def ha_bis(b: int) -> None:                              # HA führt den alten Zähler in der Lücke nicht
        echt(b)
        with w.svc._engine.begin() as c:
            c.execute(text("delete from statistics where metadata_id = :m and start_ts between :a and :b"),
                      {"m": w.mids[P.WB], "a": P.ep(LUECKE[0]), "b": P.ep(LUECKE[1])})
    w.ha_bis = ha_bis
    await _ohne_netz(w, monkeypatch)
    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    P.UHR.stelle(WECHSEL)
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"]["sensor_id"] = WB_NEU   # ohne verzeichneten Wechsel
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(ENDE + timedelta(minutes=20))

    for d in (date(2026, 10, 29), date(2026, 10, 31)):
        await _leere(w, d)
        s = await _status(w, d)
        # bis L5: 29.10. «ha_ohne_werte» ohne Knopf (damaliger Zähler ohne Zeile), 31.10. «WB 31.7 kWh»
        assert s.lage == "luecke_reparierbar" and s.aktion_kind == "reaggregate_day", (d, s.lage, s.details)
        assert "WB 26.4 kWh" in s.details and "31.7" not in s.details, s.details
        await _knopf(w, d)
        assert (await _status(w, d)).lage == "daten_vorhanden", d


async def _welt_pv(db, monkeypatch):
    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0)},
                          {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    await _ohne_netz(w, monkeypatch)
    await P.betrieb_bis(w, P.START, ENDE)
    P.UHR.stelle(ENDE + timedelta(minutes=20))
    return w


async def test_b_verwerfen_in_der_statistik_abgelehnt_der_hinweis_nennt_beide_felder(db, monkeypatch, stehende_uhr):  # noqa: F811
    """«Ein Sensor je Feld», E1: Home Assistant führt ``sensor.alt`` seit dem Weltbeginn (26.10. 19:00 = T1); «Werte eines Felds
    vor einem Zeitpunkt verwerfen» vor 31.10. 12:00 liegt in der Statistik und wird mit ``SATZ_IN_DER_STATISTIK`` abgelehnt — eine
    verworfene Zeit innerhalb einer HA-Statistik entsteht nicht mehr (bis E1 hielt die Probe fest, dass der Hinweis sie nicht
    nennt). Das Feld bleibt: am 29.10. PV Feld 14,4 (24 × 0,6), Kontroll-PV 48,0 (24 × 2,0); der geleerte Tag nennt beide."""
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan
    from backend.services.verwerfen_vor_zeitpunkt import SATZ_IN_DER_STATISTIK

    w = await _welt_pv(db, monkeypatch)
    P.frisch(w)
    try:
        await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType.VERWERFEN_VOR_ZEITPUNKT,
                                          params={"kanal": "inv:1:pv_erzeugung_kwh", "zeitpunkt": "2026-10-31T12:00"}), w.db)
        abgelehnt = None
    except ValueError as e:
        abgelehnt = str(e)
    await w.db.rollback()
    assert abgelehnt == SATZ_IN_DER_STATISTIK.format(eid=P.ALT, t1="26.10.2026 19:00"), abgelehnt
    d = date(2026, 10, 29)
    assert await _erzeuger(w, d) == {"1": 14.4, "3": 48.0}
    await _leere(w, d)
    s = await _status(w, d)
    assert s.lage == "luecke_reparierbar" and "PV Feld 14.4 kWh" in s.details and "PV Kontrolle 48.0 kWh" in s.details, s.details


async def test_c_echter_fall_hinweis_bleibt_und_der_knopf_beseitigt_ihn(db, monkeypatch, stehende_uhr):  # noqa: F811
    w = await _welt_pv(db, monkeypatch)
    d = date(2026, 10, 29)
    vorher = await _erzeuger(w, d)
    await _leere(w, d)
    s = await _status(w, d)
    assert s.lage == "luecke_reparierbar" and s.aktion_kind == "reaggregate_day", (s.lage, s.details)
    assert "PV Feld 14.4 kWh" in s.details and "PV Kontrolle 48.0 kWh" in s.details, s.details
    await _knopf(w, d)
    assert (await _status(w, d)).lage == "daten_vorhanden"
    assert await _erzeuger(w, d) == vorher == {"1": 14.4, "3": 48.0}
