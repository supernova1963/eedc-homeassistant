"""N-696: liefert die gewählte Quelle Solcast für heute nichts, gilt eedc — mit Hinweis.

⛔ **Der Defekt:** ``prognose_router.resolve_prognose_quelle`` wählt Solcast mit
HA-Verbindung (bzw. API-Token), ohne zu prüfen, ob Daten kommen. Lieferte
``get_solcast_forecast`` nichts, fiel ``_pv_prognose_aktiv`` STILL auf den
eedc-Wert zurück: die Antwort trug ``prognose_quelle: "solcast"``, die
eedc-Zahl als Heute-Wert ohne ``rueckfall``, kein ``prognose_quelle_hinweis``
— die Kachel zeigte die eedc-Prognose unter „Solar-Aussicht (Solcast)" (Analyse
§C2). Für SFML gab es genau diesen Rückfall längst, mit Hinweis.

**Was jetzt gilt** (HANDBUCH_PROGNOSEN §2.3: „fällt eedc auf die eedc-Quelle
zurück und zeigt einen Hinweistext"; eine Regel für beide Fremdquellen, ein Ort
``live_wetter_antwort._pq_nach_abruf``): Quelle ``eedc``, Hinweis „Solcast
liefert aktuell keine Daten, eedc-Prognose aktiv.", die Zahlen sind die des
Kanons (Tageswert, Rest, rollend), keine Quellen-Tage.

Gestellt wie ``test_n689_live_wetter_antwortmodell.py``; über HTTP.

**Zulässige Werte (C3 K3-1)** am Ende: die Schreib-Route der Anlage nimmt nur
``prognose_router.ZULAESSIGE_PROGNOSEQUELLEN``; ein unbekannter Bestandswert wird
weiter gelesen und fällt in der Live-Sicht mit Hinweis auf eedc zurück.
Schwesterdateien: ``test_n695_live_wetter_vm_nm_quelle.py``, Frontend
``components/live/SolarAussichtTeilwerte.test.tsx``.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from backend.api.deps import get_db
from backend.api.routes import live_wetter
from backend.models import Anlage

pytestmark = pytest.mark.asyncio

TAG = "2026-03-10"
SOLCAST_HINWEIS = "Solcast liefert aktuell keine Daten, eedc-Prognose aktiv."
SFML_HINWEIS = "SFML liefert aktuell keine Daten, eedc-Prognose aktiv."


def _om() -> dict:
    times = [f"{TAG}T{h:02d}:00" for h in range(24)]
    n = len(times)
    return {
        "hourly": {
            "time": times,
            "temperature_2m": [12.0] * n, "weather_code": [1] * n, "cloud_cover": [30] * n,
            "precipitation": [0.0] * n,
            "shortwave_radiation": [0.0] * 6 + [300.0] * 12 + [0.0] * 6,
            "sunshine_duration": [0.0] * 6 + [3000.0] * 12 + [0.0] * 6,
            "global_tilted_irradiance": [0.0] * 6 + [400.0] * 12 + [0.0] * 6,
        },
        "daily": {"temperature_2m_min": [6.0], "temperature_2m_max": [15.0],
                  "sunrise": [f"{TAG}T06:40"], "sunset": [f"{TAG}T18:10"]},
    }


def _kanon():
    from backend.services.prognose_kanon import KanonPrognose, KanonTag
    slots = [round(max(0.0, 2.6 - 0.37 * abs(h - 12.5)), 3) for h in range(24)]
    tag = KanonTag(datum=TAG, om_kwh=19.9, eedc_kwh=21.4, vm_kwh=9.9, nm_kwh=11.4,
                   profil=SimpleNamespace(stundenprofil_export_kwh=slots),
                   om_stundenprofil_kwh=slots, om_vollstaendig=True)
    return KanonPrognose(tage=[tag], rest_heute_kwh=7.3, ist_bisher_kwh=13.2,
                         heute_rollend_kwh=20.5, skalar_fallback=None)


def _solcast(daily_kwh=18.6):
    stunden = [round(max(0.0, 2.1 - 0.33 * abs(h - 12.5)), 2) for h in range(24)]
    return SimpleNamespace(daily_kwh=daily_kwh, daily_p10_kwh=12.1, daily_p90_kwh=23.3,
                           hourly_kw=stunden, tage_voraus=[])


@pytest.fixture
def naehte(monkeypatch):
    import backend.services.ha_state_service as hss
    import backend.services.mqtt_inbound_service as mis
    import backend.services.prognose_discovery as pdisc
    import backend.services.prognose_kanon as pk
    import backend.services.solcast_service as scs
    import backend.services.verbrauchsprognose_heute as vph

    stand = {"solcast": None, "sfml": SimpleNamespace(gefunden=False), "gespeichert": []}

    async def _lade(anlage, gruppen, cache_key):  # noqa: ARG001
        return (_om(), None, True)

    async def _keins(*a, **k):  # noqa: ARG001
        return None

    def _speichere(*a, **k):
        stand["gespeichert"].append(k)
        return _keins()

    async def _kanon_f(*a, **k):  # noqa: ARG001
        return _kanon()

    async def _wahl(*a, **k):  # noqa: ARG001
        return vph.ProfilWahl()

    async def _solcast_f(anlage):  # noqa: ARG001
        return stand["solcast"]

    async def _disc(integration):  # noqa: ARG001
        return stand["sfml"]

    class _HA:
        is_available = True

        async def get_sensor_states_batch(self, ids):  # noqa: ARG002
            return {}

    monkeypatch.setattr(live_wetter, "_lade_forecast_gecached", _lade)
    monkeypatch.setattr(live_wetter, "_get_lernfaktor", _keins)
    monkeypatch.setattr(live_wetter, "_speichere_prognose", _speichere)
    monkeypatch.setattr(pk, "kanon_tagesprognose", _kanon_f)
    monkeypatch.setattr(vph, "waehle_verbrauchsprofil", _wahl)
    monkeypatch.setattr(hss, "get_ha_state_service", lambda: _HA())
    monkeypatch.setattr(pdisc, "discover_prognose_sensoren", _disc)
    monkeypatch.setattr(mis, "get_mqtt_inbound_service", lambda: None)
    monkeypatch.setattr(scs, "get_solcast_forecast", _solcast_f)
    return stand


async def _http(db, quelle: str) -> dict:
    anlage = Anlage(anlagenname="N-696", leistung_kwp=10.0, latitude=53.87, longitude=10.68)
    anlage.prognose_quelle = quelle
    db.add(anlage)
    await db.flush()

    app = FastAPI()
    app.include_router(live_wetter.router, prefix="/api/live")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(f"/api/live/{anlage.id}/wetter")
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.parametrize("solcast, warum", [
    (None, "Solcast-Abruf liefert nichts"),
    (_solcast(daily_kwh=None), "Solcast-Objekt ohne Tageswert"),
])
async def test_solcast_ohne_daten_faellt_mit_hinweis_auf_eedc(db, naehte, solcast, warum):
    naehte["solcast"] = solcast
    res = await _http(db, "solcast")

    assert res["prognose_quelle"] == "eedc", (
        f"{warum}: die Antwort trägt weiter „solcast\" — die Kachel zeigt die eedc-Zahl "
        "unter „Solar-Aussicht (Solcast)\" ohne Vermerk (N-696)."
    )
    assert res["prognose_quelle_hinweis"] == SOLCAST_HINWEIS
    # Die Zahlen sind die der eedc-Quelle — Tageswert, Rest und rollend aus dem Kanon.
    assert res["pv_prognose_kwh"] == pytest.approx(21.4)
    assert res["pv_prognose_rest_kwh"] == pytest.approx(7.3)
    assert res["pv_prognose_heute_rollend_kwh"] == pytest.approx(20.5)
    assert res["prognose_quelle_tage"] is None


async def test_solcast_mit_daten_bleibt_solcast(db, naehte):
    """Gegenfall: Solcast liefert — Quelle Solcast, kein Hinweis, Heute aus Solcast."""
    naehte["solcast"] = _solcast()
    res = await _http(db, "solcast")

    assert res["prognose_quelle"] == "solcast"
    assert res["prognose_quelle_hinweis"] is None
    assert res["pv_prognose_kwh"] == pytest.approx(18.6)
    assert res["prognose_quelle_tage"][0]["kwh"] == pytest.approx(18.6)


async def test_sfml_rueckfall_unveraendert_und_solcast_wird_weiter_mitgeschrieben(db, naehte):
    """Der SFML-Rückfall steht jetzt hinter dem Solcast-Abruf (eine Stelle für beide):
    derselbe Hinweis wie vorher, und Solcast wird für die Persistenz weiter gelesen."""
    naehte["solcast"] = _solcast()
    res = await _http(db, "sfml")

    assert res["prognose_quelle"] == "eedc"
    assert res["prognose_quelle_hinweis"] == SFML_HINWEIS
    assert res["pv_prognose_kwh"] == pytest.approx(21.4)
    assert naehte["gespeichert"] and naehte["gespeichert"][0]["solcast_kwh"] == pytest.approx(18.6)


async def test_schreib_route_lehnt_unbekannte_quelle_ab_bestandswert_bleibt_lesbar(db, naehte):
    """``POST``/``PUT /api/anlagen`` lehnen jeden Wert außerhalb der Liste ab (422), auch eine andere Schreibweise;
    ``noxcast`` wird angenommen. Ein Bestandswert außerhalb der Liste bleibt lesbar (``GET`` 200, ``AnlageResponse``
    prüft nicht) und ergibt in der Live-Sicht eedc mit dem Hinweis «Unbekannte Quelle …». Gegenprobe im selben Test:
    an der Prüfung vorbei (``model_construct``) speichert dieselbe Route den Wert — die Prüfung ist das Schema."""
    from backend.api.routes import anlagen

    app = FastAPI()
    app.include_router(anlagen.router, prefix="/api/anlagen")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        neu = {"anlagenname": "K3-1", "leistung_kwp": 5.0}
        for wert in ("NoxCast", "foo", ""):
            resp = await client.post("/api/anlagen/", json={**neu, "prognose_quelle": wert})
            assert resp.status_code == 422, (wert, resp.text)
        resp = await client.post("/api/anlagen/", json={**neu, "prognose_quelle": "noxcast"})
        assert resp.status_code == 201 and resp.json()["prognose_quelle"] == "noxcast"
        aid = resp.json()["id"]
        resp = await client.put(f"/api/anlagen/{aid}", json={"prognose_quelle": "Solcast"})
        assert resp.status_code == 422, resp.text
        for wert in ("sfml", "solcast", "eedc", None):
            resp = await client.put(f"/api/anlagen/{aid}", json={"prognose_quelle": wert})
            assert resp.status_code == 200 and resp.json()["prognose_quelle"] == wert

        # Gegenprobe: an der Prüfung vorbei speichert die Route jeden Wert.
        await anlagen.update_anlage(aid, anlagen.AnlageUpdate.model_construct(prognose_quelle="foo"), db)
        resp = await client.get(f"/api/anlagen/{aid}")
        assert resp.status_code == 200 and resp.json()["prognose_quelle"] == "foo"

    res = await _http(db, "foo")
    assert (res["prognose_quelle"], res["prognose_quelle_hinweis"]) == ("eedc", "Unbekannte Quelle 'foo'. eedc-Prognose aktiv.")
    assert res["pv_prognose_kwh"] == pytest.approx(21.4)


async def test_k3_9_heute_liest_die_zahlen_der_live_sicht(db, naehte, monkeypatch):
    """«App: Prognose-Seiten» C3 (K3-9): die Route «heute» liest den Kopf aus der Live-Sicht desselben Aufrufs, die
    Messgrenze, den Faktor und die nächsten Tage aus dem Kanon, das Profil einer weiteren Quelle aus der Mitschrift — eedc
    und Solcast als Quelle der Seite. Im selben Test: «Bis jetzt» neu ist leer ohne Messgrenze, das alte Feld bleibt 13,2;
    Gegenprobe: ein selbst gerechneter Rest (Prognose − Ist) wiche ab."""
    from datetime import date, datetime, timedelta

    import backend.services.prognose_kanon as pk
    from backend.api.routes import aussicht_heute
    from backend.models.prognose_stand import PrognoseStand

    fest = date.fromisoformat(TAG)

    class _Tag(date):
        @classmethod
        def today(cls):  # noqa: D102 — feste Uhr der Route (Stand «Morgen», Mitschrift)
            return fest
    monkeypatch.setattr(aussicht_heute, "date", _Tag)

    kanon = _kanon()
    # C5 «Nächste Tage»: das Wetter-Symbol je Tag aus dem Kanon; «unknown» wird kein Symbol (kein vorgetäuschtes Wetter).
    morgen = [dict(datum=(fest + timedelta(days=i)).isoformat(), eedc_kwh=10.0 + i, wetter_symbol=w)
              for i, w in ((1, "sunny"), (2, "rainy"), (3, "unknown"))]
    kanon.tage += [pk.KanonTag(om_kwh=None, vm_kwh=None, nm_kwh=None, profil=None, om_stundenprofil_kwh=None,
                               om_vollstaendig=True, **t) for t in morgen]

    async def _kanon_f(*a, **k):  # noqa: ARG001
        return kanon
    monkeypatch.setattr(pk, "kanon_tagesprognose", _kanon_f)

    async def _beide(quelle: str) -> tuple[dict, dict]:
        live = await _http(db, quelle)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(db)), base_url="http://test") as client:
            resp = await client.get(f"/api/aussichten/heute/{live['anlage_id']}")
        assert resp.status_code == 200, resp.text
        return live, resp.json()

    live, h = await _beide("eedc")
    k = h["kopf"]
    assert (k["quelle"], k["prognose_heute_kwh"], k["erwartet_heute_kwh"], k["bis_jetzt_kwh"], k["rest_heute_kwh"]) == (
        live["prognose_quelle"], live["pv_prognose_kwh"], live["pv_prognose_heute_rollend_kwh"],
        live["pv_ist_bisher_kwh"], live["pv_prognose_rest_kwh"]) == ("eedc", 21.4, 20.5, 13.2, 7.3)
    assert k["rest_heute_kwh"] != round(21.4 - 13.2, 1), "Gegenprobe: Prognose − Ist wäre 8,2"
    assert (k["bis_jetzt_gemessen_kwh"], k["messgrenze_slot"]) == (None, None), "ohne Messgrenze leer, nicht 13,2"
    prognose_live = {int(p["zeit"][:2]): p["pv_ertrag_kw"] for p in live["verbrauchsprofil"]}
    assert [s["prognose_kwh"] for s in h["tagesverlauf"]] == [prognose_live.get(s) for s in range(24)]
    assert all(s["ist_kwh"] is None for s in h["tagesverlauf"]), "ohne Messgrenze kein Ist"
    assert [(t["kwh"], t["quelle"]) for t in h["naechste_tage"]] == [(11.0, "eedc"), (12.0, "eedc"), (13.0, "eedc")]
    assert (k["morgen_kwh"], k["spanne_bezug"], h["ohne_pv_stunden"]) == (11.0, "der letzten 90 Tage", False)
    assert [t["wetter_symbol"] for t in h["naechste_tage"]] == ["sunny", "rainy", None]
    assert k["morgen_wetter_symbol"] == "sunny"
    # Stufe C4 (O-2): die Uhr der Antwort für die Linie «Jetzt» — Minuten, keine Sekunden.
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", h["stand"]), h["stand"]

    # Mit Messgrenze (Slot 12): das neue Feld trägt das Ist; die Erwartung beginnt nach der Grenze. Eine weitere Quelle
    # (Open-Meteo, gezählt) bekommt ihre Linie aus dem letzten Stand von heute mit Profil.
    kanon.ist_bisher_bis_slot = 12
    db.add(PrognoseStand(anlage_id=live["anlage_id"], quelle="openmeteo", stand_tag=fest, stunde=7,
                         zieltag=fest, kwh=19.0, stundenprofil=[1.0] * 24, erstellt_am=datetime(2026, 1, 1)))
    await db.flush()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(db)), base_url="http://test") as client:
        h = (await client.get(f"/api/aussichten/heute/{live['anlage_id']}")).json()
    assert (h["kopf"]["bis_jetzt_gemessen_kwh"], h["kopf"]["messgrenze_slot"]) == (13.2, 12)
    assert [s["erwartung_kwh"] is not None for s in h["tagesverlauf"]] == [False] * 13 + [True] * 11
    assert [(li["quelle"], li["kwh"]) for li in h["quellen_linien"]] == [("openmeteo", 19.0)]

    naehte["solcast"] = _solcast()
    live, h = await _beide("solcast")
    k = h["kopf"]
    assert (k["quelle"], k["prognose_heute_kwh"], k["rest_heute_kwh"], k["spanne_bezug"]) == (
        "solcast", live["pv_prognose_kwh"], live["pv_prognose_rest_kwh"], "von der Quelle")
    assert k["spanne_heute"] == live["spanne_heute"] and k["spanne_heute"]["unten_kwh"] == 12.1
    prognose_live = {int(p["zeit"][:2]): p.get("pv_ml_prognose_kw") for p in live["verbrauchsprofil"]}
    assert [s["prognose_kwh"] for s in h["tagesverlauf"]] == [prognose_live.get(s) for s in range(24)]
    assert [(t["quelle"], t["rueckfall"]) for t in h["naechste_tage"]] == [("eedc", True)] * 3, \
        "Solcast nennt im Live-Pfad keine Folgetage: eedc mit Rückfall"
    assert [t["wetter_symbol"] for t in h["naechste_tage"]] == ["sunny", "rainy", None], "das Wetter folgt nicht der Quelle"


def _app(db) -> FastAPI:
    from backend.api.routes import aussicht_heute

    app = FastAPI()
    app.include_router(aussicht_heute.router, prefix="/api/aussichten")

    async def _db():
        yield db
    app.dependency_overrides[get_db] = _db
    return app


async def test_k3_8_befund_prognosequelle_liefert_nicht_je_bedingung(db, naehte, monkeypatch):
    """«App: Prognose-Seiten» C3 (K3-8): liefert die gewählte fremde Quelle für heute keinen Tageswert, nennt es der
    Daten-Checker (`prognosequelle_liefert_nicht`, INFO, Sprung «Anlage bearbeiten» an `prognose_quelle`) — dieselbe
    Bedingung wie der Rückfall der Live-Sicht oben. Ein Fall je Bedingung: SFML nicht erkannt · SFML ohne Wert heute ·
    NoxCast mit anderer `schema_version` · NoxCast mit mehreren Systemen · NoxCast ohne Wert heute · Solcast ohne Abruf ·
    Solcast ohne Tageswert. Gegenproben im selben Test: Quelle `eedc` (auch neben einer nicht erkannten Integration) und
    eine liefernde Quelle ⇒ kein Befund; je Lage fällt die Live-Sicht genau dann auf eedc zurück, wenn der Befund steht;
    ohne erreichbares Home Assistant kein Befund, die Prüfung steht als «nicht ausführbar»; Solcast mit eigenem
    API-Schlüssel ⇒ kein Abruf aus dem Daten-Checker."""
    import backend.services.ha_state_service as hss
    import backend.services.solcast_service as scs
    from backend.services.daten_checker import DatenChecker
    from backend.services.daten_checker.kategorien import link_aus_ziel
    from backend.services.prognose_discovery import (
        GRUND_MEHRERE, GRUND_SCHEMA, DiscoveredSensor, PrognoseDiscoveryResult,
    )

    def _gefunden(integration: str, heute) -> PrognoseDiscoveryResult:
        return PrognoseDiscoveryResult(integration=integration, gefunden=True, sensoren={
            "heute_kwh": DiscoveredSensor(entity_id="sensor.x_heute", rolle="heute_kwh", wert=heute)})

    async def _befunde(quelle: str, *, live: bool = True, mapping=None) -> tuple[list, list, dict | None]:
        res = await _http(db, quelle) if live else None
        anlage = Anlage(anlagenname="K3-8", leistung_kwp=10.0, prognose_quelle=quelle, sensor_mapping=mapping)
        checker = DatenChecker(db)
        return await checker._check_prognosequelle_liefert(anlage), checker._nicht_ausfuehrbar, res

    lagen = [  # (Quelle, Erkennung, Solcast, Teil des Grunds oder None = kein Befund)
        ("sfml", PrognoseDiscoveryResult(integration="sfml", fehler="Keine SFML-Sensoren in HA gefunden."), None,
         "keine Sensoren von Solar Forecast ML"),
        ("sfml", _gefunden("sfml", None), None, "«Prognose heute» hat keinen Wert"),
        ("sfml", _gefunden("sfml", 17.5), None, None),
        ("noxcast", PrognoseDiscoveryResult(integration="noxcast", grund=GRUND_SCHEMA), None, "Form, die eedc nicht"),
        ("noxcast", PrognoseDiscoveryResult(integration="noxcast", grund=GRUND_MEHRERE), None, "mehr als ein NoxCast"),
        ("noxcast", _gefunden("noxcast", None), None, "«Prognose heute» hat keinen Wert"),
        ("noxcast", _gefunden("noxcast", 16.0), None, None),
        ("solcast", None, None, "keinen Solcast-Wert"),
        ("solcast", None, _solcast(daily_kwh=None), "keinen Solcast-Wert"),
        ("solcast", None, _solcast(), None),
        ("eedc", PrognoseDiscoveryResult(integration="sfml"), None, None),
    ]
    for quelle, erkennung, solcast, grund in lagen:
        naehte["sfml"], naehte["solcast"] = erkennung, solcast
        befunde, nicht, res = await _befunde(quelle)
        lage = (quelle, grund)
        assert nicht == [], lage
        assert (res["prognose_quelle"] == "eedc") == (grund is not None or quelle == "eedc"), \
            f"{lage}: Befund und Rückfall der Live-Sicht folgen derselben Bedingung"
        if grund is None:
            assert befunde == [], lage
            continue
        (b,) = befunde
        assert grund in b.details and b.werte == {"quelle": quelle, "grund": b.werte["grund"]}, lage
        assert (b.code, b.kategorie, b.schwere, b.klasse, b.knopf) == (
            "prognosequelle_liefert_nicht", "stammdaten", "info", "sprung", "Anlage bearbeiten"), lage
        assert link_aus_ziel(b.ziel) == "/einstellungen/stammdaten?block=anlage&feld=prognose_quelle", lage
        assert b.meldung.startswith("Die gewählte Prognosequelle ") and b.meldung.endswith(" liefert keine Werte"), lage

    # Ohne erreichbares Home Assistant: kein Befund aus dieser Unkenntnis, die Prüfung ist «nicht ausführbar».
    naehte["sfml"] = PrognoseDiscoveryResult(integration="sfml")

    class _OhneHA:
        is_available = False
    monkeypatch.setattr(hss, "get_ha_state_service", lambda: _OhneHA())
    befunde, nicht, _ = await _befunde("sfml", live=False)
    assert befunde == [] and nicht == [{"pruefung": "Gewählte Prognosequelle", "grund": "Home Assistant nicht erreichbar"}]
    befunde, nicht, _ = await _befunde("eedc", live=False)
    assert befunde == [] and nicht == [], "Gegenprobe: mit eedc gibt es nichts zu prüfen"

    # Solcast mit eigenem API-Schlüssel: der Daten-Checker ruft nichts ab (Kontingent), auch mit Home Assistant.
    monkeypatch.setattr(hss, "get_ha_state_service", lambda: SimpleNamespace(is_available=True))

    async def _kein_abruf(anlage):  # noqa: ARG001
        raise AssertionError("Abruf aus dem Daten-Checker")
    monkeypatch.setattr(scs, "get_solcast_forecast", _kein_abruf)
    api = {"solcast_config": {"modus": "api", "api_key": "k", "resource_ids": [{"id": "r"}]}}
    befunde, nicht, _ = await _befunde("solcast", live=False, mapping=api)
    assert befunde == [] and nicht == []
    with pytest.raises(AssertionError, match="Abruf"):   # Gegenprobe: ohne Schlüssel (Home Assistant) ruft er ab
        await _befunde("solcast", live=False, mapping=None)
