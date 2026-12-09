"""RF-82 — benannte Proben für die Phasen von `get_datenquellen_felder`.

Komplexitäts-Refactoring (Session P3-G1, Bauform RF-1): die Route wird in Phasen geschnitten, ihr Verhalten bleibt
bitgleich. Der Golden Master `skript-golden-master-datenquellen-felder.py` (In-Process, drei DB-Kopien +
Fixture-Anlagen) hält die Antworten, Tabellen und SQL-Folgen fest; diese Proben benennen die Regeln, an denen die Phasen
hängen, damit ein Bruch mit Namen rot wird und nicht nur als Byte-Abweichung:

* Felder: Preis-Slot nur bei dynamischem Tarif; B8-2 schreibt positive Evidenz mit EINEM Commit fest und deaktiviert das
  parallele Gateway (§2h); Bauschnitt 7; Bedarf je Gerät (N-456); Verfügbarkeit der Quell-Achsen; 404.

Die Proben zu RF-81 (Phasen von `import_json`) sind mit dem JSON-Import entfallen (4.3.7, Rückbau JSON-Backup).
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException

from backend.api.routes import datenquellen as dq
from backend.models.mqtt_gateway_mapping import MqttGatewayMapping
from backend.models.strompreis import Strompreis
from backend.tests import factories


# ═══ RF-82 — Datenquellen-Felder ═════════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def ohne_aussen(monkeypatch):
    """Keine HA, kein Inbound, MQTT-Import aus — der Test stellt um, was er braucht."""
    import backend.services.mqtt_inbound_service as mis
    zustand = {"transport": (None, None, None), "detail": {}, "mqtt": False}

    async def _resolve(_db):
        return zustand["transport"]

    async def _detail(_db, ids):
        return {e: d for e, d in zustand["detail"].items() if e in ids}

    async def _mqtt(_db):
        return zustand["mqtt"]
    monkeypatch.setattr(dq, "_resolve_ha", _resolve)
    monkeypatch.setattr(dq, "_ha_states_detail", _detail)
    monkeypatch.setattr(dq, "_mqtt_import_aktiviert", _mqtt)
    monkeypatch.setattr(mis, "get_mqtt_inbound_service", lambda: None)
    return zustand


def _felder(resp) -> dict:
    return {f["id"]: f for g in resp["gruppen"] for f in g["felder"]}


async def test_felder_404(db, ohne_aussen):
    with pytest.raises(HTTPException) as exc:
        await dq.get_datenquellen_felder(4711, db)
    assert exc.value.status_code == 404


@pytest.mark.parametrize("vertragsart, sichtbar", [("dynamisch", True), ("fix", False)])
async def test_felder_preis_slot_nur_bei_dynamischem_tarif(db, ohne_aussen, vertragsart, sichtbar):
    a = await factories.anlage(db)
    db.add(Strompreis(anlage_id=a.id, netzbezug_arbeitspreis_cent_kwh=30, einspeiseverguetung_cent_kwh=8,
                      gueltig_ab=date(2020, 1, 1), vertragsart=vertragsart, verwendung="allgemein"))
    await db.commit()
    felder = _felder(await dq.get_datenquellen_felder(a.id, db))
    assert ("basis_preis_strompreis" in felder) is sichtbar
    if sichtbar:
        slot = felder["basis_preis_strompreis"]
        assert slot["nur_ha"] is True and slot["standard_topic"] == ""
        assert list(felder)[-1] == "basis_preis_strompreis" or all(
            not k.startswith("basis_") for k in list(felder)[list(felder).index("basis_preis_strompreis") + 1:]
        ), "der Preis-Slot steht am Ende des Basis-Abschnitts"


async def test_felder_b82_schreibt_mit_einem_commit_fest_und_deaktiviert_gateway(db, ohne_aussen, monkeypatch):
    from backend.services.datenquellen_resolver import topic_suffix
    a = await factories.anlage(db, sensor_mapping={
        "basis": {"einspeisung": {"strategie": "sensor", "sensor_id": "sensor.einsp_kwh"}}})
    topics = {e["match_key"][1]: e["topic"] for e in await dq.build_expected_topics(db, a, investitionen=[])
              if e["match_key"][0] == "basis_energy"}
    parallel = MqttGatewayMapping(anlage_id=a.id, quell_topic="x/einsp", ziel_key=topic_suffix(topics["einspeisung_kwh"]))
    allein = MqttGatewayMapping(anlage_id=a.id, quell_topic="x/netz", ziel_key=topic_suffix(topics["netzbezug_kwh"]))
    db.add_all([parallel, allein])
    await db.commit()
    ohne_aussen["transport"] = ("http://ha", "tok", "ha_connector")
    commits = []
    original = db.commit

    async def _zaehle():
        commits.append(1)
        await original()
    monkeypatch.setattr(db, "commit", _zaehle)

    felder = _felder(await dq.get_datenquellen_felder(a.id, db))

    assert len(commits) == 1, "positive Evidenz wird mit genau einem Commit der Route festgeschrieben"
    quellen = a.sensor_mapping["quellen"]
    assert quellen["basis_energy_einspeisung_kwh"] == {"quelle": "ha_connector", "entity_id": "sensor.einsp_kwh"}
    assert quellen["basis_energy_netzbezug_kwh"] == {"quelle": "mqtt_gateway", "mapping_id": allein.id}
    assert felder["basis_energy_netzbezug_kwh"]["gateway_topic"] == "x/netz"
    assert parallel.aktiv is False and allein.aktiv is True, "§2h: nur das parallele Gateway wird deaktiviert"

    commits.clear()
    await dq.get_datenquellen_felder(a.id, db)
    assert commits == [], "zweiter Aufruf: nichts Neues, kein Commit (guarded)"


async def test_felder_bauschnitt7_gesamtleistung_verdraengt_aufteilung(db, ohne_aussen):
    a = await factories.anlage(db)
    wp = await factories.investition(db, a.id, "waermepumpe")
    # Maßgeblich ist die HA-`live`-Map: der Inbound-Stempel am Warmwasser-Feld verdrängt nichts und wird nichts gemeldet.
    a.sensor_mapping = {"investitionen": {str(wp.id): {"live": {"leistung_w": "sensor.wp_w", "leistung_heizen_w": "sensor.h_w"}}},
                        "quellen": {f"inv_live_{wp.id}_leistung_warmwasser_w": {"quelle": "mqtt_inbound_standard"}}}
    await db.commit()
    felder = _felder(await dq.get_datenquellen_felder(a.id, db))
    arten = {fid: [p["art"] for p in f["probleme"]] for fid, f in felder.items() if f["probleme"]}
    assert arten == {f"inv_live_{wp.id}_leistung_heizen_w": ["gesamtleistung_verdraengt"]}


async def test_felder_bedarf_je_geraet_n456(db, ohne_aussen):
    a = await factories.anlage(db)
    wp_a = await factories.investition(db, a.id, "waermepumpe", bezeichnung="A")
    wp_b = await factories.investition(db, a.id, "waermepumpe", bezeichnung="B")
    a.sensor_mapping = {"quellen": {
        f"inv_energy_{wp_a.id}_heizenergie_kwh": {"quelle": "ha_app", "entity_id": "sensor.a_heiz"},
        f"inv_energy_{wp_a.id}_strom_heizen_kwh": {"quelle": "ha_app", "entity_id": "sensor.a_strom_heizen"}}}
    await db.commit()
    felder = _felder(await dq.get_datenquellen_felder(a.id, db))
    # Alternativ-Gruppe wp_waerme: das Geschwister an DEMSELBEN Gerät wird verdrängt, das am anderen nicht.
    assert felder[f"inv_energy_{wp_a.id}_waerme_kwh"]["bedarf"] == "inaktiv"
    assert felder[f"inv_energy_{wp_b.id}_heizenergie_kwh"]["bedarf"] == "pflicht"
    # Summanden-Gruppe wp_strom: `stromverbrauch_kwh` ist an A Pflicht und bleibt es, ohne Summanden-Zusatztext.
    sv = felder[f"inv_energy_{wp_a.id}_stromverbrauch_kwh"]
    assert (sv["bedarf"], sv["bedarf_grund"], sv["bedarf_text"]) == ("pflicht", None, None)


@pytest.mark.parametrize("transport, mqtt, erwartet", [
    ((None, None, None), False, {"ha": False, "ha_quelle": None, "mqtt": False}),
    (("http://ha", "tok", "ha_app"), True, {"ha": True, "ha_quelle": "ha_app", "mqtt": True}),
    (("http://ha", None, "ha_connector"), False, {"ha": True, "ha_quelle": "ha_connector", "mqtt": False}),
])
async def test_felder_verfuegbarkeit_der_quell_achsen(db, ohne_aussen, transport, mqtt, erwartet):
    a = await factories.anlage(db)
    await db.commit()
    ohne_aussen.update(transport=transport, mqtt=mqtt)
    resp = await dq.get_datenquellen_felder(a.id, db)
    assert list(resp) == ["anlage_id", "gruppen", "verfuegbarkeit"]
    assert resp["verfuegbarkeit"] == erwartet
