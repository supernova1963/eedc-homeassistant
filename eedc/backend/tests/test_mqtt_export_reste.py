"""MQTT-Sensoren gelöschter Anlagen: Erkennung im Hintergrund, Befund aus der Ablage, Aktion (4.12.2026, Entscheid Master).

Die Erkennung lauscht am Broker (1,5 s, an einem stummen Host 5 s — gemessen 4.12.2026); deshalb läuft sie nachts
(``mqtt_export_reste.erkennen``) bzw. legt «Anlage löschen» bei nicht erreichbarem Broker die Nummer direkt ab, und der
Daten-Checker liest nur die Ablage. Proben in einer Welt (``db``-Fixture, Broker als Attrappe ``_FakeBroker``):

* Nacht-Lauf legt die Nummern ohne Anlage mit Zahl der Sensoren ab; die eigene Anlage, Fremdes und Tombstones zählen nicht.
* Der Checker meldet sie ohne Broker-Verbindung (die Attrappe wirft bei jedem Aufbau) und bei jeder Anlage gleich; ohne
  eingerichteten Export kein Befund; ein nicht erreichbarer Broker beim Nacht-Lauf lässt kein altes Ergebnis stehen.
* W-11: «MQTT-Sensoren gelöschter Anlagen entfernen» über plan → execute räumt den Broker, der Befund verschwindet, ein
  zweiter Plan ist «nichts zu tun»; ein nicht erreichbarer Broker kommt als Satz zurück, die Ablage bleibt.
* N-837: Befund und Vorschau nennen je Nummer den Gerätenamen aus der Discovery, und der Befund sagt, dass die Nummer einer
  anderen eedc-Installation am selben Broker gehören kann (nicht mehr «gehören zu keiner Anlage in eedc mehr»).

Schwesterdateien: test_anlage_loeschen_mqtt.py (Löschwege, Ablage nach einem Löschen ohne Broker),
test_s2_zweiter_komponententyp.py (Attrappe, Bestandsaufnahme ``verwaiste_topics``).
"""

from __future__ import annotations

import functools
import time

import pytest
from sqlalchemy import select

from backend.models.mqtt_gateway_mapping import MqttGatewayMapping  # noqa: F401 — Tabelle des vollen Prüflaufs ins Schema
from backend.models.settings import Settings
from backend.services import mqtt_client as modul
from backend.services import mqtt_export_reste as reste
from backend.services.daten_checker import DatenChecker
from backend.services.mqtt_broker_settings import MQTT_SETTINGS_KEY
from backend.services.mqtt_client import MQTTClient
from backend.services.repair_orchestrator import (
    RepairOperationRequest,
    RepairOperationType,
    _reset_state_for_tests,
    execute,
    plan,
)
from backend.tests import factories
from backend.tests.test_s2_zweiter_komponententyp import _FakeBroker, _broker_einhaengen

_FREMD = "homeassistant/sensor/other_1/config"


@pytest.fixture(autouse=True)
def _leer():
    _reset_state_for_tests()


def _bestand(nummer: int, sensoren: int, geraet: str | None = None) -> dict[str, bytes]:
    out = {f"eedc/anlage/{nummer}/monatsdaten/2026/07": b"{}"}
    config = (f'{{"name": "x", "device": {{"name": "{geraet}"}}}}' if geraet else '{"name": "x"}').encode()
    for i in range(sensoren):
        out[f"homeassistant/sensor/eedc_{nummer}_s{i}/config"] = config
        out[f"eedc/anlage/{nummer}/s{i}"] = b"1"
    return out


class _KeinBroker:
    """Jeder Verbindungsaufbau ist rot — der Checker darf den Broker nie fragen."""

    def __call__(self, **kwargs):
        raise AssertionError("der Daten-Checker darf nicht am Broker lauschen")


class _Unerreichbar:
    async def __aenter__(self):
        raise ConnectionRefusedError(111, "Connection refused")

    async def __aexit__(self, *exc):
        return False


def _kurzes_fenster(monkeypatch) -> None:
    for name in ("eedc_bestand_je_nummer", "verwaiste_topics"):
        monkeypatch.setattr(MQTTClient, name, functools.partialmethod(getattr(MQTTClient, name), sammelzeit_s=0.05))


def _ohne_broker(monkeypatch) -> None:
    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": _KeinBroker()})())


async def _befunde(db, anlage) -> list:
    return [e for e in await DatenChecker(db)._check_mqtt_export_reste(anlage)]


async def test_nacht_lauf_legt_ab_und_der_checker_liest_nur_die_ablage(db, monkeypatch):
    a = await factories.anlage(db, anlagenname="Bleibt")
    b = await factories.anlage(db, anlagenname="Zweite")
    weg = b.id + 1
    db.add(Settings(key=MQTT_SETTINGS_KEY, value={"host": "localhost"}))
    await db.commit()
    broker = _FakeBroker({**_bestand(a.id, 3), **_bestand(weg, 2, "eedc - Prüfstand Wärme/Klima"), _FREMD: b"{}",
                          "homeassistant/sensor/eedc_99_tot/config": b""})   # Tombstone: nichts zu räumen
    _broker_einhaengen(monkeypatch, broker)
    monkeypatch.setattr(modul, "MQTT_AVAILABLE", True)
    _kurzes_fenster(monkeypatch)

    # Start-Lauf (einmal nach dem Start, `main.py` im automatischen Kontext): dieselbe Erkennung wie nachts; der vorgehaltene
    # Daten-Checker gilt danach als «veraltet» und der Füll-Lauf zieht ihn gleich nach (sonst erst mit dem Takt, ≤ 15 min).
    import contextlib
    from pathlib import Path

    from backend.core import vorhalten as vh

    main_py = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    assert "asyncio.create_task(mqtt_reste_nach_dem_start(), context=automatischer_kontext())" in main_py

    @contextlib.asynccontextmanager
    async def _sitzung():
        yield db

    monkeypatch.setattr("backend.core.database.get_session", _sitzung)
    monkeypatch.setattr(reste, "START_VERZUG_S", 0.0)
    vh.A.mit_fuellen = True
    checker = (f"/api/system/daten-check/{a.id}", ())
    vh.A.d[checker] = vh._Eintrag(200, [], b"{}", "2026-12-04T10:00:00", vh.uhr() + 900, a.id, "a", None)
    gesehen: list = []
    vh.melde_hoerer(lambda anlage, art: gesehen.append((anlage, art)))
    await reste.mqtt_reste_nach_dem_start()
    wert = (await reste._zeile(db)).value
    assert wert["pruefbar"] and [(x["nummer"], x["sensoren"], x["topics"]) for x in wert["anlagen"]] == [(weg, 2, 5)]
    assert wert["anlagen"][0]["geraete"] == ["eedc - Prüfstand Wärme/Klima"]
    assert vh.A.d[checker].veraltet and gesehen == [(None, "quelle")], "der Checker zieht den Befund gleich nach"
    vh.A.d[checker].veraltet = False
    await reste.mqtt_reste_nach_dem_start()
    assert not vh.A.d[checker].veraltet and len(gesehen) == 1, "Gegenprobe: gleiches Ergebnis ⇒ nichts nachzuziehen"

    _ohne_broker(monkeypatch)
    t0 = time.perf_counter()
    (befund,) = await _befunde(db, a)
    dauer = time.perf_counter() - t0
    assert dauer < 0.05, f"Checker-Zeile kostet {dauer:.3f} s"
    assert befund.code == "mqtt_export_reste" and befund.schwere == "info"
    assert befund.action.operation == "mqtt_reste_entfernen" and befund.werte == {"nummern": [weg], "sensoren": 2}
    assert f"keine Anlage gibt: Nummer {weg} (eedc - Prüfstand Wärme/Klima) — Stand " in befund.meldung
    assert f"Nummer {weg} (eedc - Prüfstand Wärme/Klima): 2 Sensoren." in befund.details
    assert "anderen eedc-Installation am selben Broker" in befund.details and "keiner Anlage in eedc mehr" not in befund.details
    (gleich,) = await _befunde(db, b)
    assert gleich.meldung == befund.meldung, "der Befund gehört keiner Anlage"
    ergebnis = await DatenChecker(db).check_anlage(a.id)
    assert [e.code for e in ergebnis.ergebnisse if e.code == "mqtt_export_reste"] == ["mqtt_export_reste"]

    # Ohne eingerichteten Export kein Befund — auch nicht aus einer alten Ablage.
    zeile = (await db.execute(select(Settings).where(Settings.key == MQTT_SETTINGS_KEY))).scalar_one()
    await db.delete(zeile)
    await db.commit()
    assert await _befunde(db, a) == []
    gefragt: list = []

    async def _zaehlen(*_a, **_k):
        gefragt.append(1)
        return {}

    lauschen = MQTTClient.__dict__["eedc_bestand_je_nummer"]
    monkeypatch.setattr(MQTTClient, "eedc_bestand_je_nummer", _zaehlen)
    await reste.mqtt_reste_nach_dem_start()
    assert gefragt == [] and await reste._zeile(db) is None, "Start-Lauf ohne eingerichteten Export: kein Broker-Ruf"
    monkeypatch.setattr(MQTTClient, "eedc_bestand_je_nummer", lauschen)
    assert await reste.erkennen(db) is None and await reste._zeile(db) is None

    # Nicht erreichbarer Broker beim Nacht-Lauf: kein altes Ergebnis bleibt stehen.
    db.add(Settings(key=MQTT_SETTINGS_KEY, value={"host": "localhost"}))
    await reste.ablegen_nach_loeschen(db, weg)
    await db.commit()
    assert len(await _befunde(db, a)) == 1
    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": lambda **kw: _Unerreichbar()})())
    wert = await reste.erkennen(db)
    assert wert["pruefbar"] is False and wert["anlagen"] == []
    assert await _befunde(db, a) == []


async def test_w11_mqtt_reste_entfernen_wirkt(db, monkeypatch):
    a = await factories.anlage(db, anlagenname="Bleibt")
    weg = a.id + 1
    db.add(Settings(key=MQTT_SETTINGS_KEY, value={"host": "localhost"}))
    await db.commit()
    broker = _FakeBroker({**_bestand(a.id, 1), **_bestand(weg, 2, "eedc - Fremd"), _FREMD: b"{}"})
    _broker_einhaengen(monkeypatch, broker)
    monkeypatch.setattr(modul, "MQTT_AVAILABLE", True)
    _kurzes_fenster(monkeypatch)
    await reste.erkennen(db)
    await db.commit()
    (befund,) = await _befunde(db, a)

    req = RepairOperationRequest(anlage_id=a.id, operation=RepairOperationType(befund.action.operation),
                                 params=befund.action.params)
    p = await plan(req, db)
    assert p.estimated_changes == {"geloeschte_anlagen": 1, "sensoren_in_ha": 2}
    assert p.operation_preview == {"endgueltig": True, "nummern": [weg], "geraete": {str(weg): "eedc - Fremd"}}

    # Broker beim Ausführen nicht erreichbar: ein Satz, keine Ausnahme; die Ablage bleibt, der Befund auch.
    echt = modul.aiomqtt
    monkeypatch.setattr(modul, "aiomqtt", type("X", (), {"Client": lambda **kw: _Unerreichbar()})())
    r = await execute(p.plan_id, db)
    assert r.operation_summary["fehler"] and "nicht erreichbar" in r.operation_summary["meldung"]
    assert len(await _befunde(db, a)) == 1

    monkeypatch.setattr(modul, "aiomqtt", echt)
    r = await execute((await plan(req, db)).plan_id, db)
    await db.commit()
    assert r.operation_summary["fehler"] is None and r.operation_summary["nummern"] == [weg]
    assert r.operation_summary["meldung"] == f"Die Sensoren unter Nummer {weg} (eedc - Fremd) sind aus Home Assistant entfernt."
    assert set(broker.retained) == {*_bestand(a.id, 1), _FREMD}, "nur die eigene Anlage und Fremdes bleiben"
    assert await _befunde(db, a) == []
    nochmal = await plan(req, db)
    assert "nichts_zu_tun" in nochmal.operation_preview and nochmal.estimated_changes == {}
