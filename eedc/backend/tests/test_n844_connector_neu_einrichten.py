"""N-844: Wer einen Geräte-Connector erneut einrichtet, verlor die Tageszählerstände, die Zuordnung der Mess-Kategorien und die
Cloud-Quellen der Anlage — ``POST /connectors/setup/{id}`` schrieb ``connector_config`` ganz neu.

Jetzt (``api/routes/connector.py::setup_connector``): **dasselbe Gerät** (``connector_id`` und ``host`` gleich) ⇒ nur Gerätedaten
und Passwort sind neu, alles andere bleibt; **ein anderes Gerät** ⇒ die Geräte-Schlüssel beginnen leer (wie beim Entfernen,
``ohne_geraete_connector``), die Cloud-Quellen bleiben. Ein Test, die Gegenprobe (anderes Gerät) im selben Test; der Zustand
entsteht über die echten Schreibwege (``setze_quelle``, die Zuordnungs-Route).

Schwesterdateien: test_f54_cloud_import_kein_phantom_connector.py (Entfernen behält die Cloud-Quellen), test_connector_ssrf_block.py.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.models import Anlage, Investition
from backend.services.cloud_import.quellen import lade_quellen, setze_quelle
from backend.services.connectors.base import ConnectionTestResult
from backend.services.connectors.fetch_service import GERAETE_CONNECTOR_SCHLUESSEL

#: Was die Einrichtung schreibt — alles übrige muss bleiben.
GERAETEDATEN = {"connector_id", "host", "username", "password", "geraet_name", "geraet_typ", "seriennummer", "firmware",
                "last_fetch"}


class _Attrappe:
    def __init__(self):
        self.aufrufe = 0
        self.seriennummer = "SN-2"
        self.werte = None

    async def test_connection(self, host, username, password):
        self.aufrufe += 1
        return ConnectionTestResult(erfolg=True, geraet_name="Gerät neu", geraet_typ="WR", seriennummer=self.seriennummer,
                                    firmware="2.0", aktuelle_werte=self.werte)


class _Uhr(datetime):
    """Feste Uhr der Einrichtung (``api/routes/connector.py`` liest ``datetime.now``)."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


async def test_neu_einrichten_behaelt_staende_zuordnung_und_cloud_quellen(db, monkeypatch):
    from backend.api.routes import connector as route

    attrappe = _Attrappe()
    monkeypatch.setattr(route, "get_connector", lambda cid: attrappe)
    monkeypatch.setattr(route, "_validate_connector_host", lambda host: None)
    anlage = Anlage(anlagenname="Haus", leistung_kwp=8.0)
    db.add(anlage)
    await db.flush()
    wr = Investition(anlage_id=anlage.id, typ="pv-module", bezeichnung="Dach", parameter={})
    db.add(wr)
    await db.flush()

    # Erste Einrichtung, Zuordnung über die Route, zwei Tagesstände, eine Cloud-Quelle über den Schreibweg des Cloud-Imports.
    await route.setup_connector(anlage.id, route.ConnectorSetupRequest(connector_id="fronius", host="192.168.1.50", username="u",
                                                                       password="alt"), db=db)
    await route.set_connector_mapping(anlage.id, route.ConnectorMappingRequest(field_inv_map={"pv": wr.id}), db=db)
    cfg = dict(anlage.connector_config)
    cfg["meter_snapshots"] = {"2026-11-01T00:00:00": {"pv_erzeugung_kwh": 100.0}, "2026-11-02T00:00:00": {"pv_erzeugung_kwh": 110.0}}
    cfg = setze_quelle(cfg, provider_id="solaredge", credentials={"api_key": "x"}, ziel_investition_id=wr.id)
    anlage.connector_config = {**cfg, "eigener_schluessel": 1}
    await db.flush()
    vorher = dict(anlage.connector_config)

    # Dasselbe Gerät neu eingerichtet (anderes Passwort): nur Gerätedaten und Passwort ändern sich.
    await route.setup_connector(anlage.id, route.ConnectorSetupRequest(connector_id="fronius", host="192.168.1.50", username="u",
                                                                       password="neu"), db=db)
    nachher = anlage.connector_config
    assert {k: v for k, v in nachher.items() if k not in GERAETEDATEN} == {k: v for k, v in vorher.items() if k not in GERAETEDATEN}
    assert len(nachher["meter_snapshots"]) == 2 and nachher["field_inv_map"] == {"pv": wr.id}
    assert len(lade_quellen(nachher)) == 1 and nachher["password"] != vorher["password"] and nachher["geraet_name"] == "Gerät neu"

    # Gegenprobe: ein anderes Gerät (andere Adresse) beginnt ohne Stände und Zuordnung — die Cloud-Quelle bleibt.
    await route.setup_connector(anlage.id, route.ConnectorSetupRequest(connector_id="fronius", host="192.168.1.60", username="u",
                                                                       password="neu"), db=db)
    anders = anlage.connector_config
    assert anders["meter_snapshots"] == {} and "field_inv_map" not in anders and anders["host"] == "192.168.1.60"
    assert len(lade_quellen(anders)) == 1 and anders["eigener_schluessel"] == 1
    assert not (set(vorher) - GERAETE_CONNECTOR_SCHLUESSEL - set(anders))      # nichts außerhalb der Geräte-Schlüssel ging verloren
    assert attrappe.aufrufe == 3


async def test_geraetetausch_unter_derselben_adresse_beginnt_neu(db, monkeypatch):
    """Nachmessung S3 Nr. 3: ein getauschtes Gerät unter derselben Adresse (andere Seriennummer) beginnt mit seinen eigenen Zählern —
    behielte eedc die Stände des alten Geräts, zeigte der Monatswert aus dem Connector eine Differenz zwischen zwei Zählern
    (gemessen −48 988 kWh). Gemessen über die Route des Monatswerts vorher/nachher; dasselbe Gerät (gleiche Seriennummer) behält."""
    from fastapi import HTTPException

    from backend.api.routes import connector as route
    from backend.services.connectors.base import MeterSnapshot

    attrappe = _Attrappe()
    monkeypatch.setattr(route, "get_connector", lambda cid: attrappe)
    monkeypatch.setattr(route, "_validate_connector_host", lambda host: None)
    monkeypatch.setattr(route, "datetime", _Uhr)
    anlage = Anlage(anlagenname="Haus", leistung_kwp=8.0, connector_config={
        "connector_id": "fronius", "host": "192.168.1.50", "username": "u", "password": "", "seriennummer": "SN-1",
        "meter_snapshots": {"2026-10-31T23:00:00+00:00": {"einspeisung_kwh": 50000.0},
                            "2026-11-15T12:00:00+00:00": {"einspeisung_kwh": 50100.0}}})
    db.add(anlage)
    await db.flush()
    attrappe.werte = MeterSnapshot(timestamp="2026-12-02T10:00:00+00:00", einspeisung_kwh=1112.0)

    # Gegenprobe zuerst: dasselbe Gerät (SN-1) behielte die Stände — der Dezember zöge den neuen Stand vom alten ab.
    attrappe.seriennummer = "SN-1"
    gleich = dict(anlage.connector_config)
    await route.setup_connector(anlage.id, route.ConnectorSetupRequest(connector_id="fronius", host="192.168.1.50", username="u",
                                                                       password="x"), db=db)
    assert len(anlage.connector_config["meter_snapshots"]) == 3
    monat = await route.get_connector_monatswerte(anlage.id, 2026, 12, db=db)
    assert [f["wert"] for f in monat["basis"] if f["feld"] == "einspeisung_kwh"] == [-48988.0]
    anlage.connector_config = gleich
    await db.flush()

    # Gerätetausch (SN-2) unter derselben Adresse: Stände und Zuordnung beginnen neu, der Monatswert entsteht nicht aus zwei Zählern.
    attrappe.seriennummer = "SN-2"
    await route.setup_connector(anlage.id, route.ConnectorSetupRequest(connector_id="fronius", host="192.168.1.50", username="u",
                                                                       password="x"), db=db)
    assert list(anlage.connector_config["meter_snapshots"]) == ["2026-12-02T10:00:00+00:00"]
    with pytest.raises(HTTPException) as fehler:
        await route.get_connector_monatswerte(anlage.id, 2026, 12, db=db)
    assert fehler.value.status_code == 404
