"""N-668 — eine gelöschte Investition räumt ihre Messreihen; die nächste mit derselben ID beginnt leer.

**Der Defekt (Analyse 10.10.2026).** ``delete_investition`` räumte Mapping, Gateway und Protokoll auf, aber keine
``sensor_snapshots`` (``inv:<id>:<feld>``) und keine Kanäle (``inv:<id>:<feld>``, ``modus:inv:<id>:<betriebsart>``).
SQLite vergab die ID der zuletzt angelegten Investition nach dem Löschen neu — die neue Investition las die
Zählerstände der gelöschten als ihre eigenen. Diese Datei hält fest: nach dem Löschen keine Zeile mehr unter dem
Präfix, eine Investition mit derselben ID hat keine, die Reihen der Anlage (``basis:*``) und anderer Investitionen
bleiben, und das Protokoll nennt die Zahl (in derselben Sitzung, N-532).

**N-883 (21.12.2026).** Seither kommt die Nummer nicht wieder (``core/nummernvergabe.py``), und das Löschen räumt
dazu PVGIS-Modulwerte, MQTT-Stände und MQTT-Speicher des Geräts; die Leser von PVGIS und MQTT filtern den Altbestand.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func, select

from backend.models.activity_log import ActivityLog
from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
from backend.models.sensor_snapshot import SensorSnapshot
from backend.api.routes.investitionen.crud import InvestitionCreate, create_investition
from backend.tests import factories

T0 = datetime(2026, 6, 10, 0)


async def _reihe(db, anlage_id: int, key: str, *, snapshot: bool = True) -> None:
    k = Kanal(anlage_id=anlage_id, key=key, art="sum", einheit="kWh")
    db.add(k)
    await db.flush()
    db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=0, familie="spiegel", statistic_id="sensor.x", offset=0.0))
    db.add(KanalStatistik(kanal_id=k.id, start_ts=0, sum=1.0, state=1.0, familie="spiegel"))
    if snapshot:
        db.add(SensorSnapshot(anlage_id=anlage_id, sensor_key=key, zeitpunkt=T0, wert_kwh=1.0, quelle="ha_statistics"))
    await db.flush()


async def _schluessel(db, praefix: str) -> tuple[list[str], list[str]]:
    snaps = (await db.execute(select(SensorSnapshot.sensor_key).where(
        SensorSnapshot.sensor_key.like(f"{praefix}%")))).scalars().all()
    kanaele = (await db.execute(select(Kanal.key).where(
        (Kanal.key.like(f"{praefix}%")) | (Kanal.key.like(f"modus:{praefix}%"))))).scalars().all()
    return sorted(snaps), sorted(kanaele)


async def test_loeschen_raeumt_die_reihen_und_die_neue_investition_beginnt_leer(db):
    from backend.api.routes.investitionen.crud import delete_investition

    a = await factories.anlage(db)
    andere = await factories.investition(db, anlage_id=a.id, typ="speicher", bezeichnung="Akku")
    wp = await factories.investition(db, anlage_id=a.id, typ="waermepumpe", bezeichnung="WP")
    await _reihe(db, a.id, f"inv:{wp.id}:stromverbrauch_kwh")
    await _reihe(db, a.id, f"modus:inv:{wp.id}:heizen", snapshot=False)
    await _reihe(db, a.id, f"inv:{andere.id}:ladung_kwh")
    await _reihe(db, a.id, "basis:einspeisung")
    await db.commit()
    alte_id = wp.id

    await delete_investition(alte_id, db)
    await db.commit()

    assert await _schluessel(db, f"inv:{alte_id}:") == ([], [])
    # Die Reihen der Anlage und der anderen Investition bleiben, samt ihrer Kanal-Kinder.
    assert await _schluessel(db, f"inv:{andere.id}:") == ([f"inv:{andere.id}:ladung_kwh"],
                                                         [f"inv:{andere.id}:ladung_kwh"])
    assert await _schluessel(db, "basis:") == (["basis:einspeisung"], ["basis:einspeisung"])
    assert (await db.execute(select(func.count()).select_from(KanalStatistik))).scalar_one() == 2
    assert (await db.execute(select(func.count()).select_from(KanalQuelle))).scalar_one() == 2

    neu = await create_investition(InvestitionCreate(
        anlage_id=a.id, typ="waermepumpe", bezeichnung="WP neu", anschaffungsdatum=date(2024, 1, 1)), db)
    await db.commit()
    assert neu.id == alte_id + 1      # N-883: die Nummer kommt nicht wieder (ohne Riegel: alte_id, der Fall von N-668)
    assert await _schluessel(db, f"inv:{neu.id}:") == ([], [])

    zeile = (await db.execute(select(ActivityLog).where(ActivityLog.aktion == "Komponente gelöscht"))).scalar_one()
    assert (zeile.details_json["snapshots_entfernt"], zeile.details_json["kanaele_entfernt"]) == (1, 2)


async def test_n883_loeschen_raeumt_pvgis_und_mqtt_die_leser_filtern_den_altbestand(db, monkeypatch):
    """N-883: «Komponente löschen» räumt den PVGIS-Modulschlüssel, die MQTT-Stände (Energie, Live) und den MQTT-Speicher
    des Geräts; der Nachbar behält alles. Die Leser filtern Schlüssel fremder oder gelöschter Geräte, ohne zu schreiben —
    Gegenprobe im selben Test: ohne Filter fiele das SOLL auf «kein Maßstab», ohne Typ-Karte reicht ``_compute_deltas``
    den Schlüssel weiter durch."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.api.routes.investitionen.crud import delete_investition
    from backend.api.routes.pvgis import get_aktive_prognose
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
    from backend.models.mqtt_live_snapshot import MqttLiveSnapshot
    from backend.models.pvgis_prognose import PVGISPrognose
    from backend.services import mqtt_inbound_service as mis
    from backend.services.mqtt_energy_history_service import _compute_deltas
    from backend.services.pvgis_soll import SollQuelle, lade_soll_quelle, soll_fuer_monat

    a = await factories.anlage(db)
    andere = await factories.anlage(db, anlagenname="Andere")
    fremd = await factories.investition(db, anlage_id=andere.id, typ="pv-module", bezeichnung="Fremd")
    sued = await factories.investition(db, anlage_id=a.id, typ="pv-module", bezeichnung="Süd")
    ost = await factories.investition(db, anlage_id=a.id, typ="pv-module", bezeichnung="Ost")
    monat = [{"monat": m, "e_m": 100.0} for m in range(1, 13)]
    db.add(PVGISPrognose(
        anlage_id=a.id, latitude=48.0, longitude=11.0, neigung_grad=30.0, ausrichtung_grad=0.0, jahresertrag_kwh=1200.0,
        spezifischer_ertrag_kwh_kwp=1000.0, monatswerte=monat, ist_aktiv=True,
        module_monatswerte={str(sued.id): monat, str(ost.id): monat, str(fremd.id): monat, "999": monat},
    ))
    for inv in (sued, ost):
        db.add(MqttEnergySnapshot(anlage_id=a.id, timestamp=T0, energy_key=f"inv/{inv.id}/pv_erzeugung_kwh", value_kwh=5.0))
        db.add(MqttLiveSnapshot(anlage_id=a.id, timestamp=T0, component_key=f"inv:{inv.id}:leistung_w", value_w=300.0))
    await db.commit()
    cache = mis.MqttInboundCache()
    for inv in (sued, ost):
        cache.on_message(f"eedc/{a.id}_x/energy/inv/{inv.id}_x/pv_erzeugung_kwh", "5.0")
        cache.on_message(f"eedc/{a.id}_x/live/inv/{inv.id}_x/leistung_w", "300")
    monkeypatch.setattr(mis, "_mqtt_inbound_service", type("Dienst", (), {"cache": cache})())

    # Lese-Filter vor dem Löschen: das fremde Gerät und die Nummer ohne Gerät zählen nicht als Modul dieser Anlage.
    assert set((await lade_soll_quelle(db, a.id)).modul_je_monat) == {sued.id, ost.id}
    assert sorted(m["bezeichnung"] for m in (await get_aktive_prognose(a.id, db))["module"]) == ["Ost", "Süd"]

    ost_id = ost.id
    await delete_investition(ost_id, db)
    await db.commit()

    prognose = (await db.execute(select(PVGISPrognose))).scalar_one()
    assert set(prognose.module_monatswerte) == {str(sued.id), str(fremd.id), "999"}, "nur der Schlüssel des Geräts"
    assert (await db.execute(select(MqttEnergySnapshot.energy_key))).scalars().all() == [f"inv/{sued.id}/pv_erzeugung_kwh"]
    assert (await db.execute(select(MqttLiveSnapshot.component_key))).scalars().all() == [f"inv:{sued.id}:leistung_w"]
    assert set(cache.get_energy_data(a.id)) == {f"inv/{sued.id}/pv_erzeugung_kwh"}
    assert set(cache._live[a.id]["inv"]) == {str(sued.id)}

    # Altbestand nur mit fremden Schlüsseln: der Filter lässt das Anlagen-SOLL gelten; Gegenprobe ungefiltert ⇒ None.
    prognose.module_monatswerte = {str(fremd.id): monat, "999": monat}
    flag_modified(prognose, "module_monatswerte")
    await db.commit()
    quelle = await lade_soll_quelle(db, a.id)
    assert quelle.modul_je_monat == {}
    assert soll_fuer_monat(quelle, [sued], 2026, 6) == 100.0
    ungefiltert = SollQuelle(anlage_je_monat=quelle.anlage_je_monat, modul_je_monat={fremd.id: {6: 100.0}}, jahr_kwh=None)
    assert soll_fuer_monat(ungefiltert, [sued], 2026, 6) is None
    assert (await get_aktive_prognose(a.id, db))["module"] == []

    # MQTT-Tageswerte: ein Schlüssel eines Geräts ohne Eintrag in der Typ-Karte geht nicht unübersetzt weiter.
    ende = {f"inv/{ost_id}/pv_erzeugung_kwh": 9.0, f"inv/{sued.id}/pv_erzeugung_kwh": 9.0}
    start = {k: 5.0 for k in ende}
    deltas = _compute_deltas(ende, start, {str(sued.id): "pv-module"})
    assert deltas[f"pv_{sued.id}"] == 4.0 and deltas["pv"] == 4.0
    assert not [k for k in deltas if k.startswith("inv/")]
    assert f"inv/{ost_id}/pv_erzeugung_kwh" in _compute_deltas(ende, start, None)   # Gegenprobe: ohne Typ-Karte
