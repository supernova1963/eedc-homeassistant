"""«Anlage löschen» nimmt die MQTT-Sensoren der Anlage aus Home Assistant zurück (Fund-Päckchen 4.12.2026).

Bis dahin räumte ``DELETE /api/anlagen/{id}`` nur die Datenbank: die per MQTT-Discovery angelegten Entitäten
(``eedc_<id>_*``) blieben mit ihrem letzten Zustand in HA stehen (beobachtet im Lab), der Knopf «MQTT-Sensoren
entfernen» ging danach nicht mehr (die Anlage fehlt), und eine neue Anlage gleichen Namens bekam Entitäts-IDs mit
``_2``. Jetzt läuft derselbe Weg wie der Knopf (``ha_mqtt_sync.entferne_anlage_sensoren``), dazu die retained
Monats-Topics der Anlage. Ein nicht erreichbarer Broker hält das Löschen nicht auf; das Aktivitätsprotokoll sagt es.

Broker als Attrappe (``_FakeBroker`` aus ``test_s2_zweiter_komponententyp.py``), kein Netzruf, keine eigene Testwelt.
"""

from __future__ import annotations

import json

from sqlalchemy import select

from backend.api.routes.anlagen import delete_anlage
from backend.models.activity_log import ActivityLog
from backend.models.anlage import Anlage
from backend.models.settings import Settings
from backend.services.ha_sensors_export import SensorValue, get_all_sensor_definitions
from backend.services.mqtt_broker_settings import MQTT_SETTINGS_KEY
from backend.services.mqtt_client import MQTTClient, MQTTConfig
from backend.tests import factories
from backend.tests.test_s2_zweiter_komponententyp import _FakeBroker, _broker_einhaengen

_FREMD = "homeassistant/sensor/other_1/config"


async def _broker_eintragen(db) -> None:
    db.add(Settings(key=MQTT_SETTINGS_KEY, value={"host": "localhost"}))
    await db.flush()


async def _protokoll(db) -> list[ActivityLog]:
    return list((await db.execute(select(ActivityLog).where(ActivityLog.kategorie == "ha_export"))).scalars())


async def test_anlage_loeschen_raeumt_ihre_sensoren_und_monats_topics(db, monkeypatch):
    a = await factories.anlage(db, anlagenname="Weg")
    b = await factories.anlage(db, anlagenname="Bleibt")
    speicher = await factories.investition(db, a.id, "speicher")
    await _broker_eintragen(db)
    await db.commit()

    fremde_anlage = {
        f"homeassistant/sensor/eedc_{b.id}_autarkie_prozent/config": json.dumps({"name": "Andere Anlage"}).encode(),
        f"eedc/anlage/{b.id}/monatsdaten/2026/07": b"{}",
    }
    broker = _FakeBroker({
        _FREMD: json.dumps({"name": "Fremde Integration"}).encode(),
        f"eedc/anlage/{a.id}/monatsdaten/2026/07": json.dumps({"pv_erzeugung_kwh": 812.0}).encode(),
        f"homeassistant/number/eedc_{a.id}_mwd_einspeisung_start/config": b'{"name": "Altlast"}',
        **fremde_anlage,
    })
    _broker_einhaengen(monkeypatch, broker)
    sensor = next(d for d in get_all_sensor_definitions() if d.komponente == "sensor")
    client = MQTTClient(MQTTConfig(host="localhost"))
    for iid in (None, speicher.id):
        await client.publish_sensor_discovery(sensor, a.id, a.anlagenname, iid)
        await client.publish_sensor_value(SensorValue(definition=sensor, value=7.0), a.id, iid)
    assert sum(f"eedc_{a.id}_" in t or t.startswith(f"eedc/anlage/{a.id}/") for t in broker.retained) >= 6

    await delete_anlage(a.id, db=db)
    await db.commit()

    assert (await db.execute(select(Anlage).where(Anlage.id == a.id))).scalar_one_or_none() is None
    assert set(broker.retained) == {_FREMD, *fremde_anlage}, "nur Fremdes und die andere Anlage bleiben"
    (eintrag,) = await _protokoll(db)
    assert eintrag.erfolg and eintrag.aktion == "MQTT-Sensoren beim Löschen der Anlage entfernt"
    assert "Weg" in eintrag.details and eintrag.anlage_id is None


async def test_n883_komponente_loeschen_nimmt_nur_ihre_sensoren_zurueck_und_keine_nummer_kommt_wieder(db, monkeypatch):
    """N-883: «Komponente löschen» nimmt die geräte-bezogenen MQTT-Sensoren des Geräts aus HA zurück — die der Anlage und
    des Nachbarn bleiben (kein Räumen über den Bestand der Anlage). Danach: weder die Nummer der Komponente noch die einer
    gelöschten Anlage kommt beim Anlegen wieder (``create_investition``, ``create_anlage``)."""
    from backend.api.routes.anlagen import AnlageCreate, create_anlage
    from backend.api.routes.investitionen.crud import InvestitionCreate, create_investition, delete_investition

    a = await factories.anlage(db, anlagenname="Mit Geräten")
    weg = await factories.investition(db, a.id, "speicher", bezeichnung="Akku alt")
    bleibt = await factories.investition(db, a.id, "wallbox")
    await _broker_eintragen(db)
    await db.commit()
    broker = _FakeBroker({_FREMD: b"{}"})
    _broker_einhaengen(monkeypatch, broker)
    sensor = next(d for d in get_all_sensor_definitions() if d.komponente == "sensor")
    client = MQTTClient(MQTTConfig(host="localhost"))
    for iid in (None, weg.id, bleibt.id):
        await client.publish_sensor_discovery(sensor, a.id, a.anlagenname, iid)
        await client.publish_sensor_value(SensorValue(definition=sensor, value=7.0), a.id, iid)

    def _vom(iid: int) -> set[str]:
        return {t for t in broker.retained if f"eedc_{a.id}_{iid}_" in t or f"/investition/{iid}/" in t}

    vorher = set(broker.retained)
    assert _vom(weg.id) and _vom(bleibt.id), "Vorbedingung: beide Geräte haben Sensoren am Broker"
    weg_id = weg.id
    await delete_investition(weg_id, db)
    await db.commit()

    weg_topics = {t for t in vorher if f"eedc_{a.id}_{weg_id}_" in t or f"/investition/{weg_id}/" in t}
    assert set(broker.retained) == vorher - weg_topics, "nur die Sensoren des Geräts gehen; Anlage und Nachbar bleiben"
    (eintrag,) = await _protokoll(db)
    assert eintrag.erfolg and eintrag.aktion == "MQTT-Sensoren beim Löschen der Komponente entfernt"
    assert "Akku alt" in eintrag.details and eintrag.anlage_id == a.id

    neu = await create_investition(InvestitionCreate(anlage_id=a.id, typ="speicher", bezeichnung="Akku neu"), db)
    assert neu.id > weg_id
    b = await create_anlage(AnlageCreate(anlagenname="Kurz", leistung_kwp=1.0), db)
    await db.commit()
    b_id = b.id
    await delete_anlage(b_id, db=db)
    await db.commit()
    c = await create_anlage(AnlageCreate(anlagenname="Danach", leistung_kwp=1.0), db)
    assert c.id == b_id + 1, "ohne Riegel vergäbe SQLite die Nummer der gelöschten Anlage wieder"


async def test_ohne_broker_kein_versuch_und_unerreichbarer_broker_haelt_das_loeschen_nicht_auf(db, monkeypatch):
    a = await factories.anlage(db, anlagenname="Ohne Broker")
    b = await factories.anlage(db, anlagenname="Broker aus")
    await db.commit()

    class _KeinRuf:
        def __call__(self, **kwargs):
            raise AssertionError("ohne eingerichteten Broker kein Verbindungsversuch")

    from backend.services import mqtt_client as modul
    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": _KeinRuf()})())
    monkeypatch.setattr(modul, "MQTT_AVAILABLE", True)
    await delete_anlage(a.id, db=db)
    await db.commit()
    assert (await db.execute(select(Anlage).where(Anlage.id == a.id))).scalar_one_or_none() is None
    assert await _protokoll(db) == []

    class _Unerreichbar:
        async def __aenter__(self):
            raise ConnectionRefusedError(111, "Connection refused")

        async def __aexit__(self, *exc):
            return False

    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": lambda **kw: _Unerreichbar()})())
    await _broker_eintragen(db)
    await delete_anlage(b.id, db=db)
    await db.commit()
    assert (await db.execute(select(Anlage).where(Anlage.id == b.id))).scalar_one_or_none() is None
    (eintrag,) = await _protokoll(db)
    assert not eintrag.erfolg and eintrag.aktion == "MQTT-Sensoren beim Löschen der Anlage stehen geblieben"
    assert "Broker aus" in eintrag.details and "stehen geblieben" in eintrag.details
    # Folge-Päckchen (Entscheid Master): die Nummer kommt ohne erneutes Lauschen in die Ablage, der Daten-Checker nennt sie.
    from backend.services.daten_checker import DatenChecker
    rest = await factories.anlage(db, anlagenname="Rest")
    (befund,) = await DatenChecker(db)._check_mqtt_export_reste(rest)
    assert befund.werte == {"nummern": [b.id], "sensoren": None} and "nächsten Nacht" in befund.details


# ═══ Folge-Päckchen 4.12.2026: die zwei übrigen Löschwege und die Reste ohne Anlage ══════════════════════════════
# (Der zweite Löschweg, der JSON-Import mit «Überschreiben», ist mit 4.3.7 entfallen — Rückbau JSON-Backup.)

def _kurzes_fenster(monkeypatch) -> None:
    """Das Sammelfenster der Bestandsaufnahme (1,5 s) auf 0,05 s — die Attrappe liefert sofort, danach schweigt sie."""
    import functools
    monkeypatch.setattr(MQTTClient, "verwaiste_topics",
                        functools.partialmethod(MQTTClient.verwaiste_topics, sammelzeit_s=0.05))


def _bestand(anlage_id: int) -> dict[str, bytes]:
    """Was eine Anlage am Broker hinterlässt: Discovery, Zustand, Monats-Topic."""
    return {
        f"homeassistant/sensor/eedc_{anlage_id}_autarkie_prozent/config": b'{"name": "Autarkie"}',
        f"eedc/anlage/{anlage_id}/autarkie_prozent": b"71.2",
        f"eedc/anlage/{anlage_id}/monatsdaten/2026/07": b"{}",
    }


async def test_demo_anlage_loeschen_raeumt_ihre_sensoren(db, monkeypatch):
    from backend.api.routes.import_export.demo_data import delete_demo_data

    demo = await factories.anlage(db, anlagenname="Demo-Anlage")
    await factories.monatsdaten(db, demo.id, 2026, 7, datenquelle="demo")   # N-839: Merkmal des Demo-Laders
    andere = await factories.anlage(db, anlagenname="Eigene")
    await _broker_eintragen(db)
    await db.commit()
    broker = _FakeBroker({**_bestand(demo.id), **_bestand(andere.id), _FREMD: b"{}"})
    _broker_einhaengen(monkeypatch, broker)
    _kurzes_fenster(monkeypatch)

    await delete_demo_data(db=db)

    assert set(broker.retained) == {*_bestand(andere.id), _FREMD}, "nur Fremdes und die eigene Anlage bleiben"
    (eintrag,) = await _protokoll(db)
    assert eintrag.erfolg and eintrag.aktion == "MQTT-Sensoren beim Löschen der Anlage entfernt"


async def test_sensoren_entfernen_nach_nummer_ohne_anlage(db, monkeypatch):
    """Reste einer Anlage, die es nicht mehr gibt (Lab: 64 Entitäten `eedc_2_*`): «Sensoren entfernen» geht nach
    Nummer; bis 4.12.2026 antwortete die Route 404. Ein nicht erreichbarer Broker antwortet 502, nicht «0 entfernt»."""
    import pytest
    from fastapi import HTTPException

    from backend.api.routes.ha_export.mqtt import remove_sensors_mqtt

    bleibt = await factories.anlage(db, anlagenname="Bleibt")
    await _broker_eintragen(db)
    await db.commit()
    weg = bleibt.id + 1
    broker = _FakeBroker({
        **_bestand(weg), **_bestand(bleibt.id), _FREMD: b"{}",
        f"homeassistant/number/eedc_{weg}_mwd_einspeisung_start/config": b'{"name": "Altlast"}',
    })
    _broker_einhaengen(monkeypatch, broker)
    _kurzes_fenster(monkeypatch)

    antwort = await remove_sensors_mqtt(weg, config=None, db=db)

    assert antwort["topics"] == 4 and antwort["anlage_id"] == weg
    assert set(broker.retained) == {*_bestand(bleibt.id), _FREMD}
    (eintrag,) = await _protokoll(db)
    assert eintrag.aktion == "MQTT-Sensoren einer gelöschten Anlage entfernt" and eintrag.anlage_id is None

    class _Unerreichbar:
        async def __aenter__(self):
            raise ConnectionRefusedError(111, "Connection refused")

        async def __aexit__(self, *exc):
            return False

    from backend.services import mqtt_client as modul
    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": lambda **kw: _Unerreichbar()})())
    with pytest.raises(HTTPException) as fehler:
        await remove_sensors_mqtt(weg, config=None, db=db)
    assert fehler.value.status_code == 502
