"""Monatstext — die Route ``GET /api/monat-teilen/{id}/text``, der Community-Abruf und der Weg über den Vorhalte-Speicher
(Bauplan «Monatstext und Monatskarte» 6.12.2026, Abschnitte 1.4, 2.4, 7, 10).

Leichte ``db``-Welt (eine Anlage, ein PV-Modul, eine Zählerzeile — Bauform ``test_n355_spez_ertrag_ohne_pv.py::_seed``),
keine eigene Testwelt. Netz ist in Tests gesperrt; der Community-Server wird über ``httpx.MockTransport`` ersetzt, die Uhr
über ``_heute``. Gegenproben im selben Test.

Schwestern: ``test_monat_teilen_inhalt.py`` (Regeln an gebauten Antworten) ·
``test_aktueller_monat_datenquellen_prioritaet.py`` (die Monats-Antwort) · ``test_n355_spez_ertrag_ohne_pv.py`` (Nenner
des spezifischen Ertrags).
"""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from fastapi import HTTPException

from backend.api.routes import monat_teilen as route
from backend.models import Anlage, Investition, InvestitionMonatsdaten, Monatsdaten, Strompreis
from backend.services.monat_teilen import community as cm

JAHR, MONAT = 2026, 4


async def _seed(db, *, community_hash=None, connector=None, abschluss_netz=None) -> int:
    """Ohne ``connector`` mit Zählerzeile und PV-Monatswert; mit ``connector`` die Zählerstände und — nur mit
    ``abschluss_netz`` (Einspeisung, Netzbezug) — ein Monatsabschluss ohne PV-Wert (die PV füllt der Connector)."""
    anlage = Anlage(anlagenname="Teilen", leistung_kwp=9.0, standort_plz="10115", community_hash=community_hash,
                    connector_config=connector)
    db.add(anlage)
    await db.flush()
    db.add(Strompreis(anlage_id=anlage.id, verwendung="allgemein", gueltig_ab=date(2024, 1, 1),
                      netzbezug_arbeitspreis_cent_kwh=30.0, einspeiseverguetung_cent_kwh=8.0))
    pv = Investition(anlage_id=anlage.id, typ="pv-module", bezeichnung="Dach", anschaffungsdatum=date(2024, 1, 1),
                     aktiv=True, leistung_kwp=10.0, anschaffungskosten_gesamt=15000.0)
    db.add(pv)
    await db.flush()
    if connector is not None:
        if abschluss_netz is not None:
            db.add(Monatsdaten(anlage_id=anlage.id, jahr=JAHR, monat=MONAT, einspeisung_kwh=abschluss_netz[0],
                               netzbezug_kwh=abschluss_netz[1]))
        await db.commit()
        return anlage.id
    db.add(Monatsdaten(anlage_id=anlage.id, jahr=JAHR, monat=MONAT, netzbezug_kwh=180.0, einspeisung_kwh=520.0))
    db.add(InvestitionMonatsdaten(investition_id=pv.id, jahr=JAHR, monat=MONAT,
                                  verbrauch_daten={"pv_erzeugung_kwh": 900.0}))
    await db.commit()
    return anlage.id


def _ohne_aussenquellen(monkeypatch):
    import backend.api.routes.aktueller_monat as am

    async def _leer(*_a, **_k):
        return {}

    monkeypatch.setattr(am, "_collect_ha_statistics_data", _leer)


async def _text(db, anlage_id, **schalter):
    return await route.get_monatstext(anlage_id, jahr=JAHR, monat=MONAT, db=db, **schalter)


async def test_text_route_ende_zu_ende(db, monkeypatch):
    from backend.api.routes.aktueller_monat import get_aktueller_monat

    _ohne_aussenquellen(monkeypatch)
    monkeypatch.setattr(route, "_heute", lambda: date(2026, 12, 6))
    rufe = []

    async def _community(jahr, monat):
        rufe.append((jahr, monat))
        return cm.CommunityWert(durchschnitt=88.4, anlagen=1312)

    monkeypatch.setattr(route, "community_ertrag", _community)

    ohne = await _seed(db)
    assert (await get_aktueller_monat(ohne, JAHR, MONAT, db)).spez_ertrag_nenner_kwp == 10.0
    t = await _text(db, ohne)
    assert t.verfuegbar is True and t.grund is None
    assert t.text.startswith("Monatsbilanz PV-Anlage – April 2026\n10,0 kWp · Berlin\n\nPV-Erzeugung: 900 kWh\n")
    assert "Ertrag je kWp: 90 kWh/kWp\n" in t.text
    assert (t.bundesland_angeboten, t.community_angeboten) == (True, False)
    assert t.bild_dateiname == "eedc-monatskarte-2026-04.png"
    # Gegenprobe: ohne community_hash keine Zeile und kein Abruf
    assert "Community" not in t.text and rufe == []

    mit = await _seed(db, community_hash="abc")
    t = await _text(db, mit)
    assert "Ertrag je kWp in der Community: Ø 88 kWh/kWp aus 1.312 Anlagen" in t.text
    assert t.community_angeboten is True and rufe == [(JAHR, MONAT)]
    # Schalter aus ⇒ kein Abruf, keine Zeile; Bundesland aus ⇒ nur die kWp
    t = await _text(db, mit, community=False, bundesland=False)
    assert "Community" not in t.text and len(rufe) == 1
    assert t.text.split("\n")[1] == "10,0 kWp"

    # Ohne Monatsabschluss kein Text (Entscheid Gernot 7.12.2026), auch wenn der Connector alle drei Grundwerte für den
    # ganzen Monat liefert (Zählerstände 31.03. 01:30 → 30.04. 01:30) — der Grund nennt den Weg zum Abschluss.
    def _connector(von: str) -> dict:
        stand = {"pv_erzeugung_kwh": 5000.0, "einspeisung_kwh": 2000.0, "netzbezug_kwh": 900.0}
        ende = {"pv_erzeugung_kwh": 5800.0, "einspeisung_kwh": 2450.0, "netzbezug_kwh": 1050.0}
        return {"meter_snapshots": {von: stand, "2026-04-30T01:30:00": ende}, "last_fetch": "2026-04-30T01:30:00"}

    offen = await _seed(db, connector=_connector("2026-03-31T01:30:00"))
    t = await _text(db, offen)
    assert (t.verfuegbar, t.text, t.community_angeboten) == (False, None, False)
    assert t.grund.startswith("Für diesen Monat gibt es keinen Monatsabschluss.") and "„Erfassen“" in t.grund
    # Diese Anlage hat keine einzige Monatszeile: *Einstellungen → Daten → Monatsdaten* zeigt dann nur «Monat einfügen»,
    # keine Zeile «offen» mit «Erfassen» (`MonatsdatenTeile.tsx`, Lücken erst ab der ersten Zeile) — der Grund nennt beide Wege.
    assert "„Monat einfügen“ wählen, Jahr und Monat einstellen" in t.grund
    # Monatsabschluss ohne PV-Wert (etwa ein Import nur mit Netzwerten): die PV füllt der Connector. Die Teilwert-Sperre
    # bleibt im abgeschlossenen Monat erreichbar — der letzte Zählerstand am Monatsletzten früh deckt den Monat
    # (`_tagesende`); Gegenprobe: Zählerstände erst ab dem 26. ⇒ gesperrt, nur die PV-Zeile.
    voll = await _seed(db, connector=_connector("2026-03-31T01:30:00"), abschluss_netz=(450.0, 150.0))
    t = await _text(db, voll)
    assert t.verfuegbar is True, t.grund
    assert "PV-Erzeugung: 800 kWh\n" in t.text and "Netzbezug: 150 kWh" in t.text
    teil = await _seed(db, connector=_connector("2026-04-26T01:30:00"), abschluss_netz=(450.0, 150.0))
    t = await _text(db, teil)
    assert t.verfuegbar is False
    assert t.grund.split("\n") == ["Für den Monatstext müssen PV-Erzeugung, Einspeisung und Netzbezug den ganzen Monat "
                                   "decken.", "PV-Erzeugung: Werte gibt es nur vom 26.04. bis 30.04."]

    # Gegenprobe Uhr: im laufenden Monat kein Text, keine Angebote
    monkeypatch.setattr(route, "_heute", lambda: date(JAHR, MONAT, 30))
    t = await _text(db, mit)
    assert (t.verfuegbar, t.text, t.community_angeboten) == (False, None, False)
    assert t.grund == "Der Monat läuft noch. Den Monatstext gibt es ab dem ersten Tag des Folgemonats."

    with pytest.raises(HTTPException) as fehler:
        await _text(db, 9999)
    assert fehler.value.status_code == 404


async def test_community_abruf_und_zwischenspeicher(monkeypatch):
    """Abschnitt 7: 200 ⇒ Wert, sonst ``None`` ohne Ausnahme; je Monat zwischengespeichert, auch ``None``; 5 s Zeitlimit."""
    from backend.services.community_client import community_client

    antworten = {
        1: httpx.Response(200, json={"spez_ertrag": {"durchschnitt": 72.4, "anzahl_anlagen": 312}}),
        2: httpx.Response(404, json={"detail": "keine Daten"}),
        3: None,  # Zeitüberschreitung
        4: httpx.Response(200, json={"anzahl_anlagen": 5}),
        5: httpx.Response(200, json={"spez_ertrag": {"durchschnitt": 72.4, "anzahl_anlagen": 0}}),
    }
    abrufe, zeitlimits = [], []

    def _antwort(anfrage: httpx.Request) -> httpx.Response:
        monat = int(anfrage.url.path.rsplit("/", 1)[1])
        abrufe.append(str(anfrage.url))
        if antworten[monat] is None:
            raise httpx.ReadTimeout("zu langsam", request=anfrage)
        return antworten[monat]

    def _client(timeout, **kwargs):
        zeitlimits.append(timeout)
        return community_client(timeout, transport=httpx.MockTransport(_antwort), **kwargs)

    monkeypatch.setattr(cm, "community_client", _client)
    cm.zwischenspeicher_leeren()
    try:
        assert await cm.community_ertrag(2026, 1) == cm.CommunityWert(durchschnitt=72.4, anlagen=312)
        assert await cm.community_ertrag(2026, 1) == cm.CommunityWert(durchschnitt=72.4, anlagen=312)
        assert abrufe == ["https://energy.raunet.eu/api/benchmark/monat/2026/1"]
        for monat in (2, 3, 4, 5):
            assert await cm.community_ertrag(2026, monat) is None
            assert await cm.community_ertrag(2026, monat) is None   # auch «keine Antwort» gilt GUELTIG_S
        assert len(abrufe) == 5 and set(zeitlimits) == {5.0}
        # Gegenprobe: nach Ablauf wird neu gefragt
        cm._ablage[(2026, 1)] = (cm._ablage[(2026, 1)][0] - cm.GUELTIG_S - 1, None)
        assert await cm.community_ertrag(2026, 1) is not None and len(abrufe) == 6
    finally:
        cm.zwischenspeicher_leeren()


async def test_monats_antwort_aus_vorhalten(monkeypatch):
    """M-a: die vorgehaltene Antwort von *Cockpit → Monat* (dieselben Bytes) statt einer zweiten Rechnung."""
    from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse
    from backend.core import vorhalten

    gespeichert = AktuellerMonatResponse(anlage_id=7, anlage_name="P", jahr=2026, monat=10, monat_name="Oktober",
                                         aktualisiert_um="", quellen={}, pv_erzeugung_kwh=1046.5, hat_speicher=True,
                                         speicher_ladung_kwh=300.1, spez_ertrag_nenner_kwp=12.32)
    gefragt, gerechnet = [], []

    class _Eintrag:
        status = 200
        body = gespeichert.model_dump_json().encode()

    def _gueltig(k, *, nur_frisch=False):
        gefragt.append((k, nur_frisch))
        return _Eintrag() if eintrag_da else None

    async def _rechnen(anlage_id, jahr, monat, db):
        gerechnet.append((anlage_id, jahr, monat))
        return gespeichert

    monkeypatch.setattr(vorhalten, "gueltig", _gueltig)
    monkeypatch.setattr(route, "get_aktueller_monat", _rechnen)

    eintrag_da = True
    a = await route._monats_antwort(None, 7, 2026, 10)
    assert a == gespeichert and gerechnet == []
    assert gefragt == [(("/api/aktueller-monat/7", (("jahr", "2026"), ("monat", "10"))), True)]
    # Gegenprobe: ohne Eintrag wird gerechnet
    eintrag_da = False
    assert await route._monats_antwort(None, 7, 2026, 10) == gespeichert
    assert gerechnet == [(7, 2026, 10)]
