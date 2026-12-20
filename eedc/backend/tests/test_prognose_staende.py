"""«App: Prognose-Seiten» C2 (K2-1, K2-2, K2-4, K2-5) — die Mitschrift der Prognose-Stände in der geteilten Welt ``welt_stundenlauf``.

EIN Test, EINE Welt (CLAUDE.md «Testkosten»): die vorhandene Welt mit zwei Stellgrößen im Test — Koordinaten an der Welt-Anlage
(ohne sie gibt der Kanon ``None``) und ein gestelltes Wetter an ``solar_forecast_service.get_solar_prognose`` (wie
``test_prognose_kanon.py``), dessen Tagesertrag mit der Stunde der Uhr wächst, damit Stände verschiedener Stunden verschieden sind.
Die Uhr ist die der Welt (``P.UHR``), nie ``datetime.now()`` im Testmodul.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401 — Fixture

#: Wetter-Lage: ``normal`` · ``aus`` (Abruf scheitert) · ``null`` (alle Stunden 0) · ``klein`` (Tagessumme unter 0,05 kWh) ·
#: ``anders`` (doppelt — für den zweiten Schreibversuch derselben Stunde).
WETTER = {"lage": "normal"}


def _tag(datum_iso: str, kwp: float, faktor: float):
    roh = [max(0.0, 1.0 - abs(h - 13) / 5.0) if 8 <= h <= 18 else 0.0 for h in range(24)]
    summe = {"null": 0.0, "klein": 0.04}.get(WETTER["lage"], kwp * faktor * (2.0 if WETTER["lage"] == "anders" else 1.0))
    st = [summe * r / sum(roh) for r in roh]
    return SimpleNamespace(datum=datum_iso, pv_ertrag_kwh=round(sum(st), 3), stunden_kw=st, stunden_bewoelkung=[0.0] * 24,
                           stunden_niederschlag=[0.0] * 24, stunden_wetter_code=[0] * 24)


async def _wetter(**kw):
    if WETTER["lage"] == "aus":
        return None
    jetzt = datetime.fromtimestamp(P.UHR.ts)                  # die Uhr der Welt
    return SimpleNamespace(tageswerte=[_tag((jetzt.date() + timedelta(days=i)).isoformat(), kw["kwp"], 1.0 + 0.1 * jetzt.hour)
                                       for i in range(kw.get("days", 4))])


_SPALTEN = ("quelle, stand_tag, stunde, zieltag, kwh, ist_bis_grenze_kwh, grenze_slot, soll_bis_grenze_kwh, modell_tag_kwh, "
            "rest_modell_kwh, faktor, stundenprofil IS NULL AS ohne_profil")


async def _zeilen(w, anlage_id=None, **wo):
    wo = {"anlage_id": w.a.id if anlage_id is None else anlage_id, **wo}
    bed = " AND ".join(f"{k} = :{k}" for k in wo)
    return (await w.db.execute(text(f"SELECT {_SPALTEN} FROM prognose_staende WHERE {bed} "
                                    f"ORDER BY stand_tag, stunde, quelle, zieltag"), {k: str(v) for k, v in wo.items()})).all()


async def _kanon(w, tag):
    from backend.services.prognose_kanon import KANON_MIN_DAYS, kanon_tagesprognose

    k = await kanon_tagesprognose(w.db, await P.anlage(w), days=KANON_MIN_DAYS, skip_jitter=True, heute=tag)
    await w.db.commit()
    return k


class _HA:
    is_available = True
    api_url = "http://ha.attrappe/api"
    token = "attrappe"


#: Die Attrappe von Home Assistant für K2-3 — States (veränderlich), Menge je Domäne, Registry-Einträge; Zähler der Abrufe.
HA = {"states": [], "menge": {}, "eintraege": {}, "get_states": 0}


class _Client:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, **_k):
        assert url.endswith("/states"), url            # nichts anderes darf hier nach außen gehen
        HA["get_states"] += 1
        return SimpleNamespace(status_code=200, json=lambda: [dict(x) for x in HA["states"]])


def _sensor(eid, state, attrs=None):
    return {"entity_id": eid, "state": state, "attributes": {"unit_of_measurement": "kWh", **(attrs or {})}}


def _ha_lage(tag):
    """SFML (forecast für ``tag``, hours) und NoxCast (System + eine Fläche, Form aus ``form.json``) wie in Home Assistant."""
    from backend.services.prognose_adapter import NOXCAST_HOURLY_SCHLUESSEL

    fc = [{"start": f"{tag}T{h:02d}:00:00", "end": f"{tag}T{h + 1:02d}:00:00", "value": 100.0 * (h - 7)} for h in range(8, 16)]
    hourly = {f"{tag}T{h:02d}:00:00+01:00": round(0.05 * h, 2) for h in range(NOXCAST_HOURLY_SCHLUESSEL)}
    sys, dach = "01JNOXSYSTEMAAAAAAAAAAAAAA", "01JNOXDACHXXXXXXXXXXXXXXXX"
    nox = {"sensor.noxcast_dach_prognose_heute": (f"{dach}_energy_today", "1.111", "sub"),
           "sensor.nox_prognose_heute": (f"{sys}_energy_today", "8.800", None),
           "sensor.nox_erwartung_heute": (f"{sys}_energy_expected_today", "7.700", None),
           "sensor.nox_prognose_morgen": (f"{sys}_energy_tomorrow", "0.000", None)}
    HA["states"] = ([_sensor("sensor.prognose_heute", "12.5", {"hours": {"09:00": 0.7}}),
                     _sensor("sensor.prognose_morgen", "14.0"), _sensor("sensor.sfml_evcc", "0", {"forecast": fc})]
                    + [_sensor(eid, st, {"schema_version": 1, "hourly": hourly}) for eid, (_u, st, _s) in nox.items()])
    HA["menge"] = {"solar_forecast_ml": {"sensor.prognose_heute", "sensor.prognose_morgen", "sensor.sfml_evcc"},
                   "noxcast": set(nox)}
    HA["eintraege"] = {"sensor.prognose_heute": {"unique_id": "e_ml_expected_daily_production"},
                       "sensor.prognose_morgen": {"unique_id": "e_ml_forecast_tomorrow"},
                       "sensor.sfml_evcc": {"unique_id": "e_ml_evcc_forecast"},
                       **{eid: {"unique_id": u, "config_entry_id": sys, "config_subentry_id": sub}
                          for eid, (u, _st, sub) in nox.items()}}
    return fc, hourly


def _solcast_fc(tage: dict, profil_tag=None, tomorrow=None):
    """Ein Solcast-Ergebnis wie aus dem Zwischenspeicher; ``daily_kwh``/``tomorrow_kwh`` meinen den Tag des Abrufs (ohne
    Eintrag für den Folgetag setzt ``solcast_service._heute_morgen`` 0 — ``tomorrow=0``)."""
    from backend.services.solcast_service import SolcastForecast, TagesStundenprofil

    tv = [{"datum": d.isoformat(), "kwh": k, "p10": 0.0, "p90": 0.0} for d, k in tage.items()]
    werte = list(tage.values())
    profile = {} if profil_tag is None else {
        profil_tag.isoformat(): TagesStundenprofil(profil_tag, p50=[0.0] * 10 + [1.5, 2.5] + [0.0] * 12)}
    return SolcastForecast(daily_kwh=werte[0], daily_p10_kwh=0, daily_p90_kwh=0, tomorrow_kwh=werte[1] if tomorrow is None else tomorrow,
                           tomorrow_p10_kwh=0, tomorrow_p90_kwh=0, tage_voraus=tv, stundenprofile=profile, quelle="solcast_ha")


async def _integrationen(w, monkeypatch, tag3):  # noqa: C901 — ein Ablauf über eine Welt (CLAUDE.md «Testkosten»)
    """K2-3 an der Attrappe: zwei Anlagen, drei Integrationen, vier Stände am ``tag3`` (00, 06, 09, 10 Uhr)."""
    import httpx

    import backend.services.ha_integration_aufloeser as aufl
    import backend.services.prognose_discovery as disc
    import backend.services.solcast_service as scs
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.services import prognose_staende as ps
    from backend.services.prognose_adapter import (
        noxcast_stundenprofil_aus_hourly,
        sfml_stundenprofil_aus_hours,
        sfml_stundenprofile_aus_forecast,
    )
    from backend.services.wetter import cache as wcache

    w.db.add(Anlage(id=98, anlagenname="Zweite", leistung_kwp=4.0, latitude=48.8, longitude=9.2, sensor_mapping={}))
    w.db.add(Investition(id=50, anlage_id=98, typ="pv-module", bezeichnung="PV Zwei", leistung_kwp=4.0,
                         anschaffungsdatum=datetime(2024, 1, 1).date()))
    await w.db.commit()
    gestern, morgen, uebermorgen = tag3 - timedelta(days=1), tag3 + timedelta(days=1), tag3 + timedelta(days=2)
    fc, hourly = _ha_lage(tag3)
    aufrufe = {"solcast": 0, "api": 0}
    # Solcast: Ergebnis vom Abruf «gestern 23:10» (Zwischenspeicher über Mitternacht) — daily/tomorrow meinen gestern/heute.
    solcast = {"fc": _solcast_fc({gestern: 11.0, tag3: 22.0, morgen: 33.0}, profil_tag=tag3)}

    async def gsf(_anlage):
        aufrufe["solcast"] += 1
        if isinstance(solcast["fc"], Exception):
            raise solcast["fc"]
        return solcast["fc"]

    async def abruf(*_a, **_k):
        aufrufe["api"] += 1
        return None

    async def menge(domain):
        return HA["menge"].get(domain, set())

    async def eintraege():
        return {e: {"config_entry_id": None, "config_subentry_id": None, **v} for e, v in HA["eintraege"].items()}

    echt_gsf = scs.get_solcast_forecast
    with monkeypatch.context() as m:
        m.setattr("backend.services.ha_state_service.get_ha_state_service", lambda: _HA())
        m.setattr(httpx, "AsyncClient", lambda *a, **k: _Client())
        m.setattr(aufl, "integration_entity_ids", menge)
        m.setattr(aufl, "entity_registry_eintraege", eintraege)
        m.setattr(scs, "get_solcast_forecast", gsf)
        m.setattr(scs, "_fetch_solcast_api", abruf)

        async def stand(h: int) -> dict:
            disc.invalidate_cache()
            HA["get_states"] = 0
            P.UHR.stelle(datetime.combine(tag3, datetime.min.time()) + timedelta(hours=h, minutes=5))
            erg = await ps.schreiber_lauf(datetime.combine(tag3, datetime.min.time()) + timedelta(hours=h))
            P.frisch(w)
            return erg

        def je(zeilen):
            return {(r.quelle, r.zieltag): r for r in zeilen if r.quelle in ("solcast", "sfml", "noxcast")}

        # 00:05 — erster Stand des Tages; zwei Anlagen, dieselben Zeilen; jede Integration einmal gelesen.
        assert await stand(0) == {w.a.id: 10, 98: 10}
        assert (HA["get_states"], aufrufe["solcast"]) == (2, 2), "SFML und NoxCast je ein GET /states für beide Anlagen"
        z0, z0b = je(await _zeilen(w, stand_tag=tag3, stunde=0)), je(await _zeilen(w, anlage_id=98, stand_tag=tag3, stunde=0))
        assert z0 == z0b
        assert {k: r.kwh for k, r in z0.items()} == {
            ("solcast", str(tag3)): 22.0, ("solcast", str(morgen)): 33.0,          # nach dem Datum …
            ("sfml", str(tag3)): 12.5, ("sfml", str(morgen)): 14.0,
            ("noxcast", str(tag3)): 7.7, ("noxcast", str(morgen)): 0.0}           # «Erwartung heute» (F-8); 0,0 ist ein Wert
        assert solcast["fc"].daily_kwh == 11.0 != 22.0, "Gegenprobe: daily_kwh trüge den Tag des Abrufs (gestern) als heute"
        # N-880: die NoxCast-Zeile für heute trägt «Prognose heute» des Systems (8,8 — nicht die Fläche 1,111) in
        # ``modell_tag_kwh``; die Zeile für morgen und die übrigen Integrationen tragen nichts.
        assert {k: r.modell_tag_kwh for k, r in z0.items()} == {k: (8.8 if k == ("noxcast", str(tag3)) else None) for k in z0}
        profile = dict((await w.db.execute(text(
            "SELECT quelle, stundenprofil FROM prognose_staende WHERE anlage_id = :a AND stand_tag = :t AND stunde = 0 "
            "AND zieltag = :t"), {"a": w.a.id, "t": str(tag3)})).all())
        import json as _json
        assert _json.loads(profile["sfml"]) == sfml_stundenprofile_aus_forecast(fc, tag3)[0]
        assert _json.loads(profile["noxcast"]) == noxcast_stundenprofil_aus_hourly(hourly, tag3)
        assert _json.loads(profile["noxcast"])[9] == hourly[f"{tag3}T08:00:00+01:00"], "Stundenbeginn 08:00 ⇒ Slot 9"
        assert _json.loads(profile["solcast"])[11] == 2.5
        # Nr. 9: der Tag des Profils kommt vom Anstoß, nicht aus `date.today()` (hier = tag3): für den Vortag trägt `forecast`
        # keinen Wert, also gilt `hours` — mit dem Tag der Uhr stünde das forecast-Profil von tag3 da.
        vortag = [x for x in await ps.staende_der_integrationen(await w.db.get(Anlage, 98), gestern) if x.zieltag == gestern]
        assert {x.quelle: x.profil for x in vortag} == {"solcast": None, "sfml": sfml_stundenprofil_aus_hours({"09:00": 0.7}),
                                                         "noxcast": None}

        # 06:05 — Morgen-Sensoren nicht verfügbar ⇒ keine Zeile für morgen (Gegenprobe: tomorrow_kwh trüge 0,0).
        next(x for x in HA["states"] if x["entity_id"] == "sensor.nox_prognose_morgen")["state"] = "unavailable"
        solcast["fc"] = _solcast_fc({tag3: 21.0, uebermorgen: 30.0}, profil_tag=tag3, tomorrow=0)
        assert await stand(6) == {w.a.id: 8, 98: 8}
        z6 = je(await _zeilen(w, stand_tag=tag3, stunde=6))
        assert set(z6) == {("solcast", str(tag3)), ("sfml", str(tag3)), ("sfml", str(morgen)), ("noxcast", str(tag3))}
        assert solcast["fc"].tomorrow_kwh == 0, "Gegenprobe: das Feld des Abrufs nennt 0,0 für einen Tag ohne Eintrag"
        assert not any(r.ohne_profil for k, r in z6.items() if k[1] == str(tag3)), "Stand 6 trägt das Profil"

        # 09:05 — Solcast wirft (nur seine Zeilen fehlen); kein Profil mehr; die zweite Anlage mit API-Schlüssel und leerem
        # Zwischenspeicher: keine Solcast-Zeile und KEIN Abruf.
        solcast["fc"] = RuntimeError("gestellter Fehler der Quelle")
        # Gegenprobe N-880: «Prognose heute» nicht verfügbar ⇒ die Zeile entsteht weiter aus «Erwartung heute», ohne Wert
        # in ``modell_tag_kwh`` (weder die Fläche noch eine 0).
        next(x for x in HA["states"] if x["entity_id"] == "sensor.nox_prognose_heute")["state"] = "unavailable"
        api = {"solcast_config": {"modus": "api", "api_key": "k", "resource_ids": [{"id": "r2"}, {"id": "r1"}]}}
        await w.db.execute(text("UPDATE anlagen SET sensor_mapping = :m WHERE id = 98"), {"m": _json.dumps(api)})
        await w.db.commit()
        assert await stand(9) == {w.a.id: 7, 98: 7}
        z9, z9b = await _zeilen(w, stand_tag=tag3, stunde=9), await _zeilen(w, anlage_id=98, stand_tag=tag3, stunde=9)
        assert sorted({r.quelle for r in z9}) == ["eedc", "noxcast", "openmeteo", "sfml"]
        assert all(r.ohne_profil for r in z9) and set(je(z9)) == set(je(z9b))
        nox9 = je(z9)[("noxcast", str(tag3))]
        assert (nox9.kwh, nox9.modell_tag_kwh) == (7.7, None)
        assert aufrufe["api"] == 0
        await echt_gsf(await w.db.get(Anlage, 98))                       # Gegenprobe: der Weg der Sichten ruft ab
        assert aufrufe["api"] == 1

        # 10:05 — Zwischenspeicher trägt ein Ergebnis ⇒ nur die Zeile für morgen (F-22), wieder ohne Abruf.
        solcast["fc"] = None
        schluessel = scs._api_cache_key(api["solcast_config"]["resource_ids"])
        m.setitem(wcache._cache, schluessel, (time.monotonic() + 600, _solcast_fc({tag3: 5.0, morgen: 6.0}, profil_tag=tag3)))
        assert await stand(10) == {w.a.id: 7, 98: 8}
        assert {k: r.kwh for k, r in je(await _zeilen(w, anlage_id=98, stand_tag=tag3, stunde=10)).items()} == {
            ("solcast", str(morgen)): 6.0, ("sfml", str(tag3)): 12.5, ("sfml", str(morgen)): 14.0, ("noxcast", str(tag3)): 7.7}
        assert aufrufe["api"] == 1
    disc.invalidate_cache()


async def test_mitschrift_der_prognose_staende_in_der_welt(db, monkeypatch, stehende_uhr, caplog):  # noqa: F811
    import backend.services.solar_forecast_service as sfs
    from backend.api.routes.anlagen import delete_anlage
    from backend.api.routes.energie_profil.repair import delete_rohdaten
    from backend.services import prognose_staende as ps
    from backend.services import scheduler

    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda e: 0.6), P.PVC: (v, lambda e: 0.4)},
                          {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)

    async def _ohne_boerse(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    monkeypatch.setattr(ps, "WARTE_SPANNE_S", (0.0, 0.0))
    monkeypatch.setattr(ps, "_ANSTOSS", None)
    monkeypatch.setattr(sfs, "get_solar_prognose", _wetter)
    WETTER["lage"] = "normal"
    await db.execute(text("UPDATE anlagen SET latitude = 48.8, longitude = 9.2 WHERE id = :a"), {"a": w.a.id})
    await db.commit()
    P.frisch(w)
    tag1, tag2 = P.START.date(), P.START.date() + timedelta(days=1)

    async def stand(h: datetime) -> None:
        await P.lauf_05(w, h)
        aufgabe = ps.staende_anstossen(h)
        assert aufgabe is not None and ps.staende_anstossen(h) is None, "höchstens ein Schreiber zur Zeit"
        await aufgabe
        P.frisch(w)

    kanon = {}
    for s in (0, 1, 6, 7, 8, 9, 23):
        await stand(P.START + timedelta(hours=s))
        if s in (0, 9):
            kanon[s] = await _kanon(w, tag1)

    # Zusatzfelder des eedc-Stands = Felder des Kanon-Laufs an derselben Uhr und demselben Datenstand (09:05, mit Grenze).
    k = kanon[9]
    z9 = {(r.quelle, r.zieltag): r for r in await _zeilen(w, stand_tag=tag1, stunde=9)}
    assert len(z9) == 4
    e9 = z9[("eedc", str(tag1))]
    assert k.ist_bisher_bis_slot is not None
    assert (e9.kwh, e9.ist_bis_grenze_kwh, e9.grenze_slot, e9.soll_bis_grenze_kwh, e9.rest_modell_kwh, e9.faktor) == (
        k.heute_rollend_kwh, k.ist_bisher_kwh, k.ist_bisher_bis_slot, k.soll_bisher_kwh, k.rest_modell_kwh, k.nachfuehr_faktor)
    assert e9.modell_tag_kwh == round(sum(k.tage[0].profil.stunden_kwh), 2)
    assert z9[("eedc", str(tag2))].kwh == k.tage[1].eedc_kwh
    assert (z9[("openmeteo", str(tag1))].kwh, z9[("openmeteo", str(tag2))].kwh) == (k.tage[0].om_kwh, k.tage[1].om_kwh)
    assert all(r[5:11] == (None,) * 6 for key, r in z9.items() if key != ("eedc", str(tag1))), "Zusatzfelder nur an eedc heute"
    # Ohne Messung am Tag (00:05): der Kanon liefert kein Ist und keine Grenze (Harte Regel Nr. 2 b, Etappe 1 Lauf 9; bis
    # dahin Ist 0,0) — die Zeile trägt NULL; Ist, Grenze, Soll gemeinsam leer.
    e0 = (await _zeilen(w, stand_tag=tag1, stunde=0, quelle="eedc", zieltag=tag1))[0]
    assert (kanon[0].ist_bisher_kwh, kanon[0].ist_bisher_bis_slot) == (None, None)
    assert (e0.ist_bis_grenze_kwh, e0.grenze_slot, e0.soll_bis_grenze_kwh) == (None, None, None)
    assert e0.modell_tag_kwh is not None and e0.faktor == kanon[0].nachfuehr_faktor
    assert all((r.ist_bis_grenze_kwh is None) == (r.grenze_slot is None) == (r.soll_bis_grenze_kwh is None)
               for r in await _zeilen(w))

    # Profil (SQL-NULL geprüft): nur für den laufenden Tag, am ersten Stand und an den Ständen 6, 7, 8.
    mit = sorted((r.stunde, r.quelle) for r in await _zeilen(w, stand_tag=tag1) if not r.ohne_profil)
    assert mit == [(s, q) for s in (0, 6, 7, 8) for q in ("eedc", "openmeteo")], mit
    assert len(await _zeilen(w, stand_tag=tag1)) == 7 * 4

    # Eindeutigkeit: ein zweiter Schreibversuch derselben Stunde mit anderem Wetter wird verworfen, der erste Stand gilt.
    vorher = await _zeilen(w, stand_tag=tag1, stunde=23)
    WETTER["lage"] = "anders"
    assert await ps.schreiber_lauf(P.START + timedelta(hours=23)) == {w.a.id: 0}
    assert await _zeilen(w, stand_tag=tag1, stunde=23) == vorher
    with pytest.raises(IntegrityError):          # Gegenprobe: ohne ON CONFLICT trifft derselbe Schlüssel den Primärschlüssel
        async with w.sitzungen() as s2:
            await s2.execute(text("INSERT INTO prognose_staende (anlage_id, quelle, stand_tag, stunde, zieltag, kwh, erstellt_am) "
                                  "VALUES (:a, 'eedc', :t, 23, :t, 1.0, :t)"), {"a": w.a.id, "t": str(tag1)})

    # Kein Wert ⇒ keine Zeile: Wetter in allen Stunden 0 (der Kanon gibt nichts) · Abruf scheitert.
    for h, lage in ((0, "null"), (1, "aus")):
        WETTER["lage"] = lage
        await stand(P.START + timedelta(days=1, hours=h))
        assert await _zeilen(w, stand_tag=tag2, stunde=h) == [], lage
    # Eine gelieferte 0,0 ist ein Wert (Tagessumme 0,04 kWh mit Stundenreihe ⇒ der Kanon rundet auf 0,0).
    WETTER["lage"] = "klein"
    await stand(P.START + timedelta(days=1, hours=2))
    z2 = await _zeilen(w, stand_tag=tag2, stunde=2)
    nullen = [(r.quelle, r.zieltag) for r in z2 if r.kwh == 0.0]
    assert sorted(nullen) == [("eedc", str(tag2)), ("openmeteo", str(tag2)), ("openmeteo", str(tag2 + timedelta(days=1)))], z2
    assert len(z2) == 4 and len([r for r in z2 if r.kwh]) == 4 - len(nullen)   # Gegenprobe: mit «if wert» fehlten sie
    WETTER["lage"] = "normal"

    # «Morgen» (K2-2) = letzter Stand im Fenster 6–8; Gegenprobe: der erste Stand im Fenster trägt einen anderen Wert.
    async with w.sitzungen() as s2:
        for q in ("eedc", "openmeteo"):
            m = await ps.stand_morgen(s2, w.a.id, q, tag1)
            erster = (await _zeilen(w, stand_tag=tag1, stunde=6, quelle=q, zieltag=tag1))[0]
            assert (m.stunde, m.zieltag) == (8, tag1) and m.stundenprofil is not None and m.kwh != erster.kwh, q
        assert await ps.stand_morgen(s2, w.a.id, "openmeteo", tag2) is None, "Stände am Tag, keiner im Fenster ⇒ kein Wert"
        # «Vortag» (K2-5) = letzter Stand des Vortags; Gegenprobe: der Stand des Zieltags selbst trägt einen anderen Wert.
        vt = await ps.stand_vortag(s2, w.a.id, "openmeteo", tag2)
        selbst = (await _zeilen(w, stand_tag=tag2, stunde=2, quelle="openmeteo", zieltag=tag2))[0]
        assert (vt.stand_tag, vt.stunde) == (tag1, 23) and vt.kwh != selbst.kwh
        assert await ps.stand_vortag(s2, w.a.id, "openmeteo", tag1) is None, "kein Stand am Vortag ⇒ kein Wert"

    # Uhr nach der Wartezeit in der Folgestunde ⇒ kein Stand; Gegenprobe: in der Stunde des Anstoßes entsteht er.
    h3 = P.START + timedelta(days=1, hours=3)
    P.UHR.stelle(h3 + timedelta(hours=1, seconds=1))
    assert await ps.schreiber_lauf(h3) == {} and await _zeilen(w, stand_tag=tag2, stunde=3) == []
    P.UHR.stelle(h3 + timedelta(minutes=20))
    assert await ps.schreiber_lauf(h3) == {w.a.id: 4}

    # Ein Fehler des Schreibers erreicht den Anstoß nicht und steht höchstens einmal je Tag im Aktivitäts-Protokoll.
    echt = ps.sammeln

    async def kaputt(*_a, **_k):
        raise RuntimeError("gestellter Fehler")
    monkeypatch.setattr(ps, "sammeln", kaputt)
    caplog.set_level(logging.WARNING, logger=ps.__name__)
    for h in (4, 5):
        P.UHR.stelle(P.START + timedelta(days=1, hours=h, minutes=5))
        aufgabe = ps.staende_anstossen(P.START + timedelta(days=1, hours=h))
        await aufgabe
        assert aufgabe.exception() is None
    monkeypatch.setattr(ps, "sammeln", echt)
    assert len([r for r in caplog.records if r.name == ps.__name__ and "fehlgeschlagen" in r.getMessage()]) == 2  # zwei im Log …
    protokoll = (await db.execute(text("SELECT details, erfolg FROM activity_log WHERE aktion = :a"),
                                  {"a": ps.AKTION_FEHLER})).all()
    assert protokoll == [("RuntimeError: gestellter Fehler", 0)]                            # … ein Eintrag im Protokoll

    # K2-4: aggregate_day und «Rohdaten löschen» lassen alle Stände stehen.
    alle = await _zeilen(w)
    await P.aggregiere(w, P.START + timedelta(days=1, hours=6, minutes=15), tag1)
    await delete_rohdaten(w.a.id, w.db)
    await w.db.commit()
    P.frisch(w)
    assert await _zeilen(w) == alle

    # Aufräumen über den Job «API-Cache Cleanup»: 401 Tage alt fällt, 400 bleibt; scheitert das andere Aufräumen, läuft dieses;
    # keine Zeile im Aktivitäts-Protokoll.
    async def l2_kaputt():
        raise RuntimeError("gestellter Fehler im Wetter-Zwischenspeicher")
    monkeypatch.setattr("backend.services.wetter.cache.cleanup_l2_cache", l2_kaputt)
    async with w.sitzungen() as s2:
        for alter in (401, 400):
            t = tag2 - timedelta(days=alter)
            await ps.schreiben(s2, w.a.id, t, 12, [ps.Stand("eedc", t, 1.0)])
    n_protokoll = (await db.execute(text("SELECT COUNT(*) FROM activity_log"))).scalar_one()
    await scheduler.api_cache_cleanup_job()
    assert [r.stand_tag for r in await _zeilen(w, stunde=12)] == [str(tag2 - timedelta(days=400))]
    assert (await db.execute(text("SELECT COUNT(*) FROM activity_log"))).scalar_one() == n_protokoll

    # K2-3 — die drei Integrationen, an einer Attrappe (Home Assistant über `GET /states`, Menge und Registry gestellt).
    await _integrationen(w, monkeypatch, tag2 + timedelta(days=1))

    # Anlage löschen nimmt die Stände mit — nur mit eingeschaltetem Fremdschlüssel (in der Test-Datenbank aus, conftest).
    # Gegenprobe: ohne ihn bleiben die Stände einer gelöschten Anlage stehen.
    from backend.models.anlage import Anlage

    db.add(Anlage(id=99, anlagenname="Gegenprobe", leistung_kwp=1.0))
    await db.commit()
    async with w.sitzungen() as s2:
        await ps.schreiben(s2, 99, tag2, 12, [ps.Stand("eedc", tag2, 1.0)])
    assert (await db.execute(text("PRAGMA foreign_keys"))).scalar_one() == 0
    await db.execute(text("DELETE FROM anlagen WHERE id = 99"))
    await db.commit()
    assert len(await _zeilen(w, anlage_id=99)) == 1
    await db.execute(text("PRAGMA foreign_keys = ON"))
    assert (await db.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
    assert len(await _zeilen(w)) > 0
    await delete_anlage(w.a.id, w.db)
    await w.db.commit()
    P.frisch(w)
    assert await _zeilen(w) == []
