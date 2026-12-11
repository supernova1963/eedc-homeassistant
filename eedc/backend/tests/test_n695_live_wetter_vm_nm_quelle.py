"""N-695: die Quellen-Tage der Live-Wetter-Route sagen je TEILWERT, woher VM/NM kommen.

⛔ **Der Defekt:** Bei Solcast als Quelle liefert der Live-Pfad nur für HEUTE
einen Stundenverlauf (``solcast.hourly_kw``); für Morgen/Übermorgen trägt
``prognose_quelle_tage`` die Solcast-Tageszahl, aber ``vm_kwh``/``nm_kwh`` =
``None``. Die Kachel *Cockpit → Live → Solar-Aussicht* füllt sie aus dem
eedc-Kanon — unter „Solar-Aussicht (Solcast)", ohne Vermerk, und die Teile
addieren sich nicht zur Kopfzahl (Analyse §C1: 9,7 kWh über 13,0 + 15,0; das
#401-Symptom). Der Vermerk hing nur am Tageswert (``rueckfall``). Dieselbe
Klasse: SFML ohne ``forecast``-Attribut hat an KEINEM Tag ein Profil.

**Was jetzt gilt** (HANDBUCH_PROGNOSEN §2.3: eine Näherung bleibt stehen und
wird dazugesagt): jeder Tag trägt ``vm_nm_rueckfall`` — ``"eedc"``, wenn die
gewählte Quelle für ihn kein Stundenprofil hat, sonst ``None``. Das Frontend
schreibt dann „eedc" an die Teilwerte (``SolarAussichtTeilwerte.test.tsx``).

Über HTTP (ASGI, der echte Router mit ``response_model``) — das Feld muss beim
Anwender ankommen, nicht nur in der Rohrückgabe. Gestellt sind dieselben Nähte
wie in ``test_n689_live_wetter_antwortmodell.py``; dazu die Uhr des
Phasenmoduls (``live_wetter_antwort.date``) auf einen festen Tag, damit die
Solcast-Folgetage per Datum zugeordnet werden können (kein ``date.today()`` in
der Probe, Wächter ``test_konformitaet_echte_uhr_in_tests.py``).
Schwesterdateien: ``test_n689_live_wetter_antwortmodell.py``,
``test_n696_live_wetter_solcast_rueckfall.py``.

**NoxCast (C3 K3-1)** am Ende: die Erkennung läuft echt über die Attrappe aus ``form.json`` (Gerüst aus
``test_prognose_discovery_integration.py``), ihr Ergebnis geht über dieselbe Naht in die Route.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from backend.api.deps import get_db
from backend.api.routes import live_wetter, live_wetter_antwort
from backend.models import Anlage
from backend.services.prognose_discovery import discover_prognose_sensoren as _echte_erkennung

pytestmark = pytest.mark.asyncio

TAG = date(2026, 3, 10)


class _FesterTag(date):
    """``date`` mit fester ``today()`` — nur für das Phasenmodul der Route."""

    @classmethod
    def today(cls):
        return cls(TAG.year, TAG.month, TAG.day)


def _iso(i: int) -> str:
    return date.fromordinal(TAG.toordinal() + i).isoformat()


def _om() -> dict:
    times = [f"{TAG.isoformat()}T{h:02d}:00" for h in range(24)]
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
                  "sunrise": [f"{TAG.isoformat()}T06:40"], "sunset": [f"{TAG.isoformat()}T18:10"]},
    }


def _kanon():
    from backend.services.prognose_kanon import KanonPrognose, KanonTag
    slots = [round(max(0.0, 2.6 - 0.37 * abs(h - 12.5)), 3) for h in range(24)]
    tag = KanonTag(datum=TAG.isoformat(), om_kwh=19.9, eedc_kwh=21.4, vm_kwh=9.9, nm_kwh=11.4,
                   profil=SimpleNamespace(stundenprofil_export_kwh=slots),
                   om_stundenprofil_kwh=slots, om_vollstaendig=True)
    return KanonPrognose(tage=[tag], rest_heute_kwh=7.3, ist_bisher_kwh=13.2,
                         heute_rollend_kwh=20.5, skalar_fallback=None)


def _solcast():
    """Solcast wie im Live-Pfad: Heute stündlich, Morgen/Übermorgen nur als Tageswert."""
    stunden = [round(max(0.0, 2.1 - 0.33 * abs(h - 12.5)), 2) for h in range(24)]
    return SimpleNamespace(
        daily_kwh=18.6, daily_p10_kwh=12.1, daily_p90_kwh=23.3, hourly_kw=stunden,
        tage_voraus=[{"datum": _iso(1), "kwh": 24.4}, {"datum": _iso(2), "kwh": 9.7}],
    )


def _sfml_ohne_forecast():
    """SFML mit Tageswerten, ohne ``forecast``- und ``hours``-Attribut."""
    werte = {"heute_kwh": 17.4, "morgen_kwh": 22.2, "uebermorgen_kwh": 30.1, "genauigkeit_30d": 91.2}
    return SimpleNamespace(gefunden=True, wert=werte.get, attribut=lambda rolle: None)


def _sfml_mit_forecast():
    """SFML mit evcc-``forecast`` über drei Tage (Wh je Stunde) — jeder Tag hat ein Profil."""
    eintraege = []
    for i in range(3):
        for h in range(7, 19):
            start = f"{_iso(i)}T{h:02d}:00:00+01:00"
            ende = f"{_iso(i)}T{h + 1:02d}:00:00+01:00"
            eintraege.append({"start": start, "end": ende, "value": 1500.0})
    werte = {"heute_kwh": 18.0, "morgen_kwh": 18.0, "uebermorgen_kwh": 18.0, "genauigkeit_30d": 91.2}
    return SimpleNamespace(
        gefunden=True, wert=werte.get,
        attribut=lambda rolle: eintraege if rolle == "stundenprofil" else None,
    )


@pytest.fixture
def naehte(monkeypatch):
    import backend.services.ha_state_service as hss
    import backend.services.mqtt_inbound_service as mis
    import backend.services.prognose_discovery as pdisc
    import backend.services.prognose_kanon as pk
    import backend.services.solcast_service as scs
    import backend.services.verbrauchsprognose_heute as vph

    stand = {"solcast": _solcast(), "sfml": _sfml_ohne_forecast(), "noxcast": None}

    async def _lade(anlage, gruppen, cache_key):  # noqa: ARG001
        return (_om(), None, True)

    async def _keins(*a, **k):  # noqa: ARG001
        return None

    async def _kanon_f(*a, **k):  # noqa: ARG001
        return _kanon()

    async def _wahl(*a, **k):  # noqa: ARG001
        return vph.ProfilWahl()

    async def _solcast_f(anlage):  # noqa: ARG001
        return stand["solcast"]

    async def _disc(integration):
        return stand["noxcast"] if integration == "noxcast" else stand["sfml"]

    class _HA:
        is_available = True

        async def get_sensor_states_batch(self, ids):  # noqa: ARG002
            return {}

    monkeypatch.setattr(live_wetter_antwort, "date", _FesterTag)
    monkeypatch.setattr(live_wetter, "_lade_forecast_gecached", _lade)
    monkeypatch.setattr(live_wetter, "_get_lernfaktor", _keins)
    monkeypatch.setattr(live_wetter, "_speichere_prognose", lambda *a, **k: _keins())
    monkeypatch.setattr(pk, "kanon_tagesprognose", _kanon_f)
    monkeypatch.setattr(vph, "waehle_verbrauchsprofil", _wahl)
    monkeypatch.setattr(hss, "get_ha_state_service", lambda: _HA())
    monkeypatch.setattr(pdisc, "discover_prognose_sensoren", _disc)
    monkeypatch.setattr(mis, "get_mqtt_inbound_service", lambda: None)
    monkeypatch.setattr(scs, "get_solcast_forecast", _solcast_f)
    return stand


async def _http(db, quelle: str) -> dict:
    anlage = Anlage(anlagenname="N-695", leistung_kwp=10.0, latitude=53.87, longitude=10.68)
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


async def test_solcast_folgetage_tragen_den_vm_nm_vermerk(db, naehte):
    """Der Fall der Analyse: Kopfzahl Solcast (24,4 · 9,7), kein Solcast-Profil für die Folgetage."""
    res = await _http(db, "solcast")
    tage = res["prognose_quelle_tage"]

    assert [t["kwh"] for t in tage] == [18.6, 24.4, 9.7]
    assert [t["rueckfall"] for t in tage] == [None, None, None]
    assert [t["vm_kwh"] is None for t in tage] == [False, True, True]
    assert [t.get("vm_nm_rueckfall") for t in tage] == [None, "eedc", "eedc"], (
        "Morgen/Übermorgen: Tageszahl aus Solcast, VM/NM kommen in der Kachel aus dem "
        "eedc-Kanon — die Antwort muss es je Teilwert sagen (N-695, #401-Symptom)."
    )


async def test_sfml_ohne_forecast_an_allen_tagen(db, naehte):
    """Klasse wie N-695: SFML ohne Stundenprofil-Attribut — an keinem Tag VM/NM aus SFML."""
    res = await _http(db, "sfml")
    tage = res["prognose_quelle_tage"]

    assert [t["kwh"] for t in tage] == [17.4, 22.2, 30.1]
    assert [t.get("vm_nm_rueckfall") for t in tage] == ["eedc", "eedc", "eedc"]


async def test_sfml_mit_forecast_traegt_keinen_vermerk(db, naehte):
    """Gegenfall: hat die Quelle für jeden Tag ein Profil, kommen VM/NM aus ihr — kein Vermerk."""
    naehte["sfml"] = _sfml_mit_forecast()
    res = await _http(db, "sfml")
    tage = res["prognose_quelle_tage"]

    assert all(t["vm_kwh"] is not None for t in tage)
    assert [t.get("vm_nm_rueckfall") for t in tage] == [None, None, None]


async def test_eedc_hat_keine_quellen_tage(db, naehte):
    """eedc: kein Feld zu beschriften — der Kanon gilt für alle Zahlen."""
    res = await _http(db, "eedc")
    assert res["prognose_quelle_tage"] is None


# ── NoxCast als Quelle (C3 K3-1) ─────────────────────────────────────────────


async def _noxcast_erkannt(monkeypatch, **schema):
    """Die echte Erkennung über die Attrappe aus ``form.json`` (Gerüst der Discovery-Tests), mit Stunden für ``TAG``:
    «Prognose heute» trägt 0,4 kWh am Schlüssel 08:00 (+01:00) und 0,5 von 09:00 bis 15:00, «Prognose morgen» 0,6 von
    09:00 bis 15:00 am Folgetag. ``schema``: ``schema_version`` je System-Sensor (Endung der Entity-ID). Die Stellung
    der Erkennung gilt nur im Block; der Zwischenspeicher wird danach geleert."""
    from backend.services import prognose_discovery as pdisc
    from backend.tests.test_prognose_discovery_integration import _nox_welt, _stelle_nox

    def hourly(tag: int, werte: dict) -> dict:
        return {f"{_iso(tag)}T{h:02d}:00:00+01:00": werte.get(h, 0) for h in range(24)}

    states, menge, eintraege = _nox_welt()
    attrs = {"prognose_heute": {"hourly": hourly(0, {8: 0.4, **{h: 0.5 for h in range(9, 16)}})},
             "prognose_morgen": {"hourly": hourly(1, {h: 0.6 for h in range(9, 16)})}}
    for endung, version in schema.items():
        attrs.setdefault(endung, {})["schema_version"] = version
    for st in states:
        endung = st["entity_id"].removeprefix("sensor.system_noxcast_")
        st["attributes"].update(attrs.get(endung, {}))
    try:
        with monkeypatch.context() as m:
            _stelle_nox(m, states, menge=menge, eintraege=eintraege)
            return await _echte_erkennung("noxcast")
    finally:
        pdisc.invalidate_cache()


async def test_noxcast_gewaehlt_liefert_und_schema_2_faellt_zurueck(db, naehte, monkeypatch):
    """NoxCast gewählt und erkannt: Tagesprognose heute aus «Prognose heute» (7,3, nicht «Erwartung heute» 6,9),
    nachgeführt und Rest aus «Erwartung heute»/«Erwartung Rest heute» (nichts nachgerechnet), morgen/übermorgen aus
    ihren Sensoren, die Kurve aus ``hourly`` mit Versatz (Schlüssel 08:00 = Stundenbeginn ⇒ Backward-Slot 9). Die
    Vergleichs-Route folgt demselben nachgeführten Wert; bei eedc, Solcast oder SFML ändert ein erkanntes NoxCast an
    der Antwort nichts. Gegenprobe im selben Test: ``schema_version`` 2 an «Prognose heute» ⇒ nicht erkannt ⇒ eedc mit
    Hinweis, alle Zahlen aus dem Kanon."""
    from backend.api.routes import prognosen
    from backend.services.prognose_router import PrognoseQuelleResult

    naehte["noxcast"] = await _noxcast_erkannt(monkeypatch)
    res = await _http(db, "noxcast")

    assert (res["prognose_quelle"], res["prognose_quelle_hinweis"]) == ("noxcast", None)
    assert res["pv_prognose_kwh"] == pytest.approx(7.3)
    assert (res["pv_prognose_heute_rollend_kwh"], res["pv_prognose_rest_kwh"]) == (6.9, 2.1)
    assert res["pv_prognose_nachfuehr_faktor"] is None
    tage = res["prognose_quelle_tage"]
    assert [t["kwh"] for t in tage] == [7.3, 11.4, 9.0]
    assert [t["rueckfall"] for t in tage] == [None, None, None]
    assert [t.get("vm_nm_rueckfall") for t in tage] == [None, None, "eedc"]
    assert tage[1]["vm_kwh"] + tage[1]["nm_kwh"] == pytest.approx(4.2), "VM/NM morgen aus «Prognose morgen».hourly"
    assert res["prognose_quelle_hat_profil"] is True
    reihe = {p["zeit"]: p.get("pv_ml_prognose_kw") for p in res["verbrauchsprofil"]}
    assert (reihe["08:00"], reihe["09:00"], reihe["10:00"]) == (0.0, 0.4, 0.5), "Versatz: Stundenbeginn 08:00 ⇒ Slot 9"

    pq = PrognoseQuelleResult(quelle="noxcast", gewuenscht="noxcast")
    erwartung = await prognosen._noxcast_erwartung_heute(pq)
    leer = SimpleNamespace(openmeteo_stundenprofil=[], eedc_stundenprofil=[])
    ohne_sfml = SimpleNamespace(sfml_verfuegbar=False, sfml_tagesprofile=[[]])
    gesamt = prognosen._verbleibend(pq, 3.0, 10, leer, _solcast(), ohne_sfml, noxcast_erwartung=erwartung)
    assert erwartung == gesamt.verbleibend_kwh == res["pv_prognose_heute_rollend_kwh"]
    # Ohne den Wert greift die Kaskade der Gesamtspalte wie bei SFML ohne Daten (zuerst Solcast).
    ohne = prognosen._verbleibend(pq, 3.0, 10, leer, _solcast(), ohne_sfml)
    assert ohne.verbleibend_kwh == ohne.verbleibend_solcast_kwh != erwartung
    assert await prognosen._noxcast_erwartung_heute(PrognoseQuelleResult(quelle="sfml")) is None

    # Reichweite: ist eine andere Quelle gewählt, ändert ein erkanntes NoxCast an der Antwort nichts.
    for quelle in ("eedc", "solcast", "sfml"):
        mit = await _http(db, quelle)
        erkannt, naehte["noxcast"] = naehte["noxcast"], None
        ohne = await _http(db, quelle)
        naehte["noxcast"] = erkannt
        assert {**mit, "anlage_id": 0} == {**ohne, "anlage_id": 0}, quelle

    # Gegenprobe: dieselbe Lage mit schema_version 2 an «Prognose heute».
    naehte["noxcast"] = await _noxcast_erkannt(monkeypatch, prognose_heute=2)
    assert (naehte["noxcast"].gefunden, naehte["noxcast"].grund) == (False, "andere Form (schema_version)")
    res = await _http(db, "noxcast")
    assert res["prognose_quelle"] == "eedc"
    assert res["prognose_quelle_hinweis"] == "NoxCast liefert aktuell keine Daten, eedc-Prognose aktiv."
    assert (res["pv_prognose_kwh"], res["pv_prognose_rest_kwh"], res["pv_prognose_heute_rollend_kwh"]) == (21.4, 7.3, 20.5)
    assert res["prognose_quelle_tage"] is None and res["prognose_quelle_hat_profil"] is False
    assert all(p.get("pv_ml_prognose_kw") is None for p in res["verbrauchsprofil"])
