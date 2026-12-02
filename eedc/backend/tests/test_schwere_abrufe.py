"""Schwere Lese-Abrufe nacheinander (Ladezeiten Stufe 1, L3 — `core/schwere_abrufe.py`).

Regel, deren Bruch der Anwender sähe: gleichzeitige schwere Abrufe einer Sicht kosten das 1,2- bis 3,6-Fache an CPU
(Sicht lädt Sekunden länger), und ein leichter Abruf darf nie hinter einem schweren warten (Live/Status stünden still).
Ohne Testwelt: die Middleware um eine Attrappen-App; die Liste gegen die Routen der echten App.
"""
from __future__ import annotations

import asyncio
import re

import pytest

from backend.core.schwere_abrufe import SCHWERE_ROUTEN, SchwereAbrufeNacheinander, ist_schwer


def _scope(pfad: str, methode: str = "GET") -> dict:
    return {"type": "http", "method": methode, "path": pfad}


def test_jede_schwere_route_trifft_eine_get_route_der_app():
    from backend.main import app

    get_pfade = [
        re.sub(r"\{[^}]+\}", "1", r.path) for r in app.routes if "GET" in (getattr(r, "methods", None) or set())
    ]
    for muster in SCHWERE_ROUTEN:
        assert any(re.fullmatch(muster, p) for p in get_pfade), f"{muster} trifft keine GET-Route"
    # Gegenprobe: leichte und schreibende Abrufe stehen nicht in der Liste.
    assert not ist_schwer("GET", "/api/live/1")
    assert not ist_schwer("GET", "/api/energie-profil/1/tage-werte")
    assert not ist_schwer("POST", "/api/system/daten-check/1")
    assert ist_schwer("GET", "/api/monatsdaten/aggregiert/1")


@pytest.mark.asyncio
async def test_schwere_nacheinander_leichte_sofort():
    laeuft = {"schwer": 0, "max": 0}
    reihenfolge: list[str] = []

    async def app(scope, receive, send):
        schwer = ist_schwer(scope["method"], scope["path"])
        if schwer:
            laeuft["schwer"] += 1
            laeuft["max"] = max(laeuft["max"], laeuft["schwer"])
        await asyncio.sleep(0.05 if schwer else 0)
        if schwer:
            laeuft["schwer"] -= 1
        reihenfolge.append(scope["path"])

    mw = SchwereAbrufeNacheinander(app)

    async def nichts(*_a):
        return None

    schwere = [mw(_scope(p), nichts, nichts) for p in (
        "/api/investitionen/roi/1", "/api/aussichten/finanzen/1", "/api/monatsdaten/aggregiert/1")]
    aufgaben = [asyncio.ensure_future(a) for a in schwere]
    await asyncio.sleep(0)  # die schweren stehen an, der erste rechnet
    await mw(_scope("/api/live/1"), nichts, nichts)
    assert reihenfolge == ["/api/live/1"], "der leichte Abruf wartet nicht hinter den schweren"
    await asyncio.gather(*aufgaben)
    assert laeuft["max"] == 1, "höchstens ein schwerer Abruf zur Zeit in Rechnung"
    assert reihenfolge[1:] == ["/api/investitionen/roi/1", "/api/aussichten/finanzen/1", "/api/monatsdaten/aggregiert/1"]

    # Gegenprobe: ohne Middleware laufen die drei gleichzeitig.
    laeuft.update(schwer=0, max=0)
    await asyncio.gather(*(app(_scope(p), nichts, nichts) for p in (
        "/api/investitionen/roi/1", "/api/aussichten/finanzen/1", "/api/monatsdaten/aggregiert/1")))
    assert laeuft["max"] == 3

    # Obergrenze (Nachtrag 2.12.2026): ein Abruf, der die Reihe länger hält als die Obergrenze (hier klein gesetzt), lässt den
    # nächsten nach der Obergrenze rechnen — er selbst rechnet weiter, nichts wird abgebrochen. Gegenprobe ohne Obergrenze.
    async def haengt(scope, receive, send):
        await asyncio.sleep(0.4 if scope["path"].startswith("/api/cockpit/jahr") else 0.01)
        reihenfolge.append(scope["path"])

    for hoechstens_s, nach_s in ((0.05, 0.1), (10.0, 0.35)):
        reihenfolge.clear()
        mw2 = SchwereAbrufeNacheinander(haengt, hoechstens_s=hoechstens_s)
        t0 = asyncio.get_running_loop().time()
        lang = asyncio.ensure_future(mw2(_scope("/api/cockpit/jahr/1"), nichts, nichts))
        await asyncio.sleep(0)
        await mw2(_scope("/api/monatsdaten/aggregiert/1"), nichts, nichts)
        dauer = asyncio.get_running_loop().time() - t0
        await lang
        assert reihenfolge == (["/api/monatsdaten/aggregiert/1", "/api/cockpit/jahr/1"] if hoechstens_s < 1
                               else ["/api/cockpit/jahr/1", "/api/monatsdaten/aggregiert/1"])
        assert (dauer < nach_s) if hoechstens_s < 1 else (dauer > nach_s), f"Obergrenze {hoechstens_s}: {dauer:.2f} s"
