"""Nachtrag N5 «Ein Sensor je Feld» — *Cockpit → Monat* ist die Summe der Tage (Auftrag
``auftrag-bau-nachtrag-n5-cockpit-monat-2026-11-27.md``, Regel Gernot «der Monat ist die Summe der Tage»).

Je Punkt eine Probe, die mit der Regel fällt (Sprengsatz), lauffähig in Berlin, UTC und Auckland:

* Punkt 1 — Monat ohne Abschluss: ein PV-Modul wechselt am 15. den Sensor mit «Bisherige Werte bleiben», daneben ein
  MQTT-Modul. *Cockpit → Monat* = Summe der Tage (``/tage``, laufender Tag eingeschlossen) = behaltene Werte bis zum
  Wechsel + neuer Sensor danach + MQTT-Modul. Sprengsatz «zweiter Rechenweg» (die Modul-Felder aus der HA-Monatsstatistik
  ersetzen die Tage wie vor N5) ⇒ eine andere Zahl als die Tage (Zahlen im Bericht N5).
* Punkt 4 — vergangener Monat ohne Abschluss, in den behaltene Werte reichen: *Cockpit → Monat* = Σ der Tage (Sprengsatz:
  keine PV wie seit dem Vorhaben).

Schwesterdateien: ``test_ein_sensor_je_feld_n3.py`` (N3/N4), ``test_ein_sensor_je_feld_2s.py`` (E-Mobilität, Monat aus Tagen),
``test_sensorwechsel_wegb_loeschen_proben.py`` (Testwelt).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

#: Der Wechsel des PV-Moduls 1 von ``sensor.alt`` auf ``sensor.neu`` («Bisherige Werte bleiben»); die Statistik des neuen
#: Sensors beginnt am selben Tag um 06:00 — ab ihrem ersten Wert gilt er (Regel), davor bleiben die Werte von ``sensor.alt``.
WECHSEL = datetime(2026, 11, 15, 10, 20)
NEU_BEGINN = datetime(2026, 11, 15, 6)
#: Die Uhr der Messung: der 17.11. läuft (Heute-Lauf jede Stunde, wie der Scheduler alle 15 Minuten).
JETZT = datetime(2026, 11, 17, 12, 20)
MQTT_BEGINN = datetime(2026, 10, 26, 19)


def _mqtt_stand(t: datetime) -> float:
    return round(200.0 + 1.5 * (t - MQTT_BEGINN).total_seconds() / 3600, 6)


async def _welt_mit_mqtt_modul(db, monkeypatch):
    """PV-Modul 1 auf ``sensor.alt`` (0,6 kWh/h), PV-Modul 3 über MQTT (1,5 kWh/h, Stand je Viertelstunde)."""
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot

    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e: 0.6), P.NEU: (P.ep(NEU_BEGINN),
                                                                              lambda _e: 0.4)},
                          {"pv": P.ALT}, mqtt=False)
    a = await P.anlage(w)
    m = json.loads(json.dumps(a.sensor_mapping))
    m["quellen"] = {"inv_energy_3_pv_erzeugung_kwh": {"quelle": "mqtt_inbound_standard"}}
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    echt = P.lauf_05

    async def lauf(w_, h):
        for mi in (-45, -30, -15, 0):
            t = h + timedelta(minutes=mi)
            if t >= MQTT_BEGINN:
                w_.db.add(MqttEnergySnapshot(anlage_id=w_.a.id, timestamp=t, energy_key="inv/3/pv_erzeugung_kwh",
                                             value_kwh=_mqtt_stand(t)))
        await w_.db.commit()
        await echt(w_, h)
    monkeypatch.setattr(P, "lauf_05", lauf)
    return w


async def _cockpit_monat(w, jahr: int, monat: int):
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    res = await get_aktueller_monat(anlage_id=w.a.id, jahr=jahr, monat=monat, db=w.db)
    await w.db.rollback()
    merken.invalidiere(w.a.id)
    return res


async def _welt_bis_jetzt(db, monkeypatch):
    """Die Welt bis ``JETZT``: Stundenläufe ab 27.10., der Wechsel am 15.11. über die Feld-Route, danach der 17.11. mit
    Heute-Lauf jede Stunde."""
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    w = await _welt_mit_mqtt_modul(db, monkeypatch)
    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    P.UHR.stelle(WECHSEL)
    w.ha_bis(P.ep(WECHSEL.replace(minute=0)) - P.STUNDE)
    await set_feld_quelle(w.a.id, "inv_energy_1_pv_erzeugung_kwh",
                          QuelleSetRequest(quelle="ha_app", entity_id=P.NEU, grund="fortsetzung"), w.db)
    await P.laeufe()
    P.frisch(w)
    await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), JETZT.replace(hour=0, minute=0))
    await P.betrieb_bis(w, JETZT.replace(hour=1, minute=0), JETZT.replace(minute=0), heute=True)
    P.UHR.stelle(JETZT)
    return w


@pytest.mark.parametrize("sprengsatz", ["gebaut", "zweiter_rechenweg"])
async def test_p1_cockpit_monat_ist_summe_der_tage(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Punkt 1: November ohne Abschluss, Wechsel des PV-Moduls 1 am 15.11. («bleiben»), MQTT-Modul 3 daneben, der 17.11.
    läuft. *Cockpit → Monat* PV = Σ der Tage 01.–17.11. (pv_1 + pv_3, ``/tage``) — darin die behaltenen Werte von
    ``sensor.alt`` bis zum Wechsel, ``sensor.neu`` danach, das MQTT-Modul und der laufende Tag."""
    import backend.api.routes.aktueller_monat as AM

    if sprengsatz == "zweiter_rechenweg":
        monkeypatch.setattr(AM, "_tage_tragen", lambda *_a, **_k: frozenset())
    w = await _welt_bis_jetzt(db, monkeypatch)

    tage = [date(2026, 11, d) for d in range(1, JETZT.day + 1)]
    import backend.tests.test_ein_sensor_je_feld_keine as K
    pv1 = await K.sicht(w, "pv_1", tage)
    pv3 = await K.sicht(w, "pv_3", tage)
    assert all(pv1[d] is not None and pv3[d] is not None for d in tage), (pv1, pv3)
    summe_tage = round(sum(pv1.values()) + sum(pv3.values()), 2)
    # Die Tage selbst folgen der Regel: Modul 1 = sensor.alt bis zur Wechsel-Stunde, sensor.neu ab ihr; Modul 3 = MQTT.
    monat0 = datetime(2026, 11, 1)
    t1 = NEU_BEGINN
    ende = JETZT.replace(minute=0)
    soll_1 = w.ha_summe(P.ALT, monat0, t1) + w.ha_summe(P.NEU, t1, ende)
    soll_3 = _mqtt_stand(ende) - _mqtt_stand(monat0)
    assert sum(pv1.values()) == pytest.approx(soll_1, abs=0.05), (sum(pv1.values()), soll_1)
    assert sum(pv3.values()) == pytest.approx(soll_3, abs=0.05), (sum(pv3.values()), soll_3)
    assert pv1[JETZT.date()] > 0 and pv3[JETZT.date()] > 0, "der laufende Tag zählt"

    res = await _cockpit_monat(w, 2026, 11)
    print("N5-P1", sprengsatz, res.pv_erzeugung_kwh, "Σ Tage", summe_tage)
    if sprengsatz == "gebaut":
        assert res.pv_erzeugung_kwh == pytest.approx(summe_tage, abs=0.01), (res.pv_erzeugung_kwh, summe_tage)
        assert res.feld_quellen["pv_erzeugung_kwh"].quelle == "tagesebene"
        # Cockpit → Jahr liest denselben Monat über denselben Weg (`_berechne_monat` je Monat).
        from backend.services.jahres_aggregat import baue_jahr

        P.frisch(w)
        jahr = await baue_jahr(w.db, w.a.id, 2026, heute=JETZT.date())
        await w.db.rollback()
        nov = next(d for d in jahr["monate"] if d["monat"] == 11)
        assert nov["pv_erzeugung_kwh"] == pytest.approx(summe_tage, abs=0.01), nov["pv_erzeugung_kwh"]
    else:
        # vor N5: die Modul-Felder der HA-Monatsstatistik ersetzen die Tage — eine andere Zahl als die Tage
        assert abs(res.pv_erzeugung_kwh - summe_tage) > 100, (res.pv_erzeugung_kwh, summe_tage)
        assert res.feld_quellen["pv_erzeugung_kwh"].quelle != "tagesebene"
        print("N5-P1 Sprengsatz", res.pv_erzeugung_kwh, "Σ Tage", summe_tage, "pv_1", round(sum(pv1.values()), 2),
              "pv_3", round(sum(pv3.values()), 2))


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_behaltene"])
async def test_p4_vergangener_monat_mit_behaltenen_werten(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Punkt 4: Oktober ohne Abschluss, vergangen. Die Kanäle decken den Oktober nicht (gestellt wie Lab Anl. 7/8), der
    zugeordnete Sensor von Modul 1 (``sensor.neu``) hat im Oktober keine Statistik — die Oktober-Werte des Felds sind
    behaltene Werte. *Cockpit → Monat* Oktober = Σ der Tage 26.–31.10. (pv_1 + pv_3; der 26.10. trägt die ersten fünf Stunden). Sprengsatz «ohne behaltene» (die
    Bedingung des Baus aus): keine PV (wie seit dem Vorhaben; v4.3.2 zeigte den damals zugeordneten Sensor)."""
    import backend.api.routes.aktueller_monat as AM
    import backend.tests.test_ein_sensor_je_feld_keine as K

    if sprengsatz == "ohne_behaltene":
        async def _nie(*_a, **_k):
            return False
        monkeypatch.setattr(AM, "_behaltene_werte_im_monat", _nie)
    w = await _welt_bis_jetzt(db, monkeypatch)
    # Gestellte Lage wie Lab Anl. 7/8 (gemessen): die Kanäle decken den Oktober nicht — ohne Bau trägt dann keine Quelle
    # die PV des Monats. Der Oktober kommt aus den Tageszeilen (Bestand), wie `/tage`.
    import backend.services.kanal.bilanz_leser as BL

    echt_km = BL.kanal_monate

    async def _ohne_oktober(db_, anlage_id, **k):
        return {m: v for m, v in (await echt_km(db_, anlage_id, **k)).items() if m != (2026, 10)}
    monkeypatch.setattr(BL, "kanal_monate", _ohne_oktober)
    tage = [date(2026, 10, d) for d in range(P.WELTBEGINN.day, 32)]
    pv1 = await K.sicht(w, "pv_1", tage)
    pv3 = await K.sicht(w, "pv_3", tage)
    summe_tage = round(sum(v or 0 for v in pv1.values()) + sum(v or 0 for v in pv3.values()), 2)
    assert summe_tage > 0, (pv1, pv3)
    res = await _cockpit_monat(w, 2026, 10)
    print("N5-P4", sprengsatz, res.pv_erzeugung_kwh, "Σ Tage", summe_tage)
    if sprengsatz == "gebaut":
        assert res.pv_erzeugung_kwh == pytest.approx(summe_tage, abs=0.01), (res.pv_erzeugung_kwh, summe_tage)
    else:
        assert res.pv_erzeugung_kwh is None or abs(res.pv_erzeugung_kwh - summe_tage) > 1, res.pv_erzeugung_kwh
