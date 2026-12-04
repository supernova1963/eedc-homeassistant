"""Schwere Antworten vorhalten (Ladezeiten Stufe 2 — ``core/vorhalten.py``, ``services/vorhalten_fuellen.py``).

Regeln, deren Bruch der Anwender sähe: nach einer Änderung von Hand eine alte Zahl (Ablage nicht verworfen, während der
Schreibung abgelegt, oder ein vom POST gestarteter Hintergrund-Lauf ließ (a) «veraltet» stehen); eine vergangene Zahl, die
eine Schreibung geändert hat, bis zur Nacht alt (Klasse (b) für eine Antwort, die an späteren Tagen oder an «heute» hängt;
Marke eines Savepoints verloren); eine Zahl aus einem HA-Rückfall abgelegt; eine fremde Antwort (Schlüssel ohne Abfrage,
doppelter Parameter, CORS-Kopf einer anderen Anfrage); «Aktualisieren» ohne neue Rechnung oder von einer älteren Rechnung
überschrieben. Sprengsätze der Korrekturrunde 3.12. (je Regel eine Ersetzung im Code ⇒ rot) im Bericht.
Ohne Testwelt: die Middleware um eine Attrappen-App; Gleichheit und Gegenprobe in der vorhandenen Welt der Monatsdaten-Finanzzeile
(``db``-Fixture, echte App über ASGI). Die Uhr wird gestellt (``vorhalten.uhr``/``heute``), nie gelesen.
"""
from __future__ import annotations

import asyncio
import re
from datetime import date

import pytest

from backend.core import vorhalten as vh
from backend.services import vorhalten_fuellen as vf

HEUTE = date(2026, 12, 3)
#: Tag der Aufzeichnung `_AUFGEZEICHNET` (N-834 Nachtrag).
ERSTER_BESUCH = date(2026, 12, 4)


class _Uhr:
    def __init__(self, mp):
        self.t = 1_000_000.0
        mp.setattr(vh, "uhr", lambda: self.t)
        mp.setattr(vh, "heute", lambda: HEUTE)


def _scope(pfad: str, qs: str = "", methode: str = "GET", koepfe=()) -> dict:
    return {"type": "http", "method": methode, "path": pfad, "query_string": qs.encode(), "headers": list(koepfe)}


async def _nichts():
    return {"type": "http.request", "body": b"", "more_body": False}


class _App:
    """Attrappe: zählt Rechnungen je Pfad, antwortet in zwei Teilen; ``warte`` hält eine Rechnung an; ``status`` je Pfad;
    ``rueckfall`` je Pfad: die Rechnung nimmt einen Rückfall einer externen Quelle (A4)."""

    def __init__(self):
        self.n: dict[str, int] = {}
        self.warte: dict[str, asyncio.Event] = {}
        self.status: dict[str, int] = {}
        self.rueckfall: set[str] = set()
        self.inhalt = "a"

    async def __call__(self, scope, receive, send):
        p = scope["path"]
        self.n[p] = self.n.get(p, 0) + 1
        inhalt = self.inhalt                    # die Rechnung liest den Stand ihres Beginns
        if p in self.warte:
            await self.warte[p].wait()
        if p in self.rueckfall:
            vh.rueckfall("probe")
        await send({"type": "http.response.start", "status": self.status.get(p, 200),
                    "headers": [(b"content-type", b"application/json"), (b"access-control-allow-origin", b"*")]})
        await send({"type": "http.response.body", "body": f'{{"w":"{inhalt}'.encode(), "more_body": True})
        await send({"type": "http.response.body", "body": b'"}'})


async def _hole(mw, pfad, qs="", koepfe=()):
    antwort: dict = {"body": b""}

    async def send(msg):
        if msg["type"] == "http.response.start":
            antwort["status"], antwort["kopf"] = msg["status"], dict(msg["headers"])
        else:
            antwort["body"] += msg.get("body", b"")

    await mw(_scope(pfad, qs, koepfe=koepfe), _nichts, send)
    return antwort


M = "/api/monatsdaten/aggregiert/1"
J = "/api/cockpit/jahr/1"
AM = "/api/aktueller-monat/1"
T = "/api/aussichten/trend/1"


# ── Liste und Köpfe gegen die echte App ─────────────────────────────────────


def test_jede_vorhaltbare_route_trifft_eine_get_route_und_keine_liest_einen_kopf():
    from backend.main import app

    get_routen = [r for r in app.routes if "GET" in (getattr(r, "methods", None) or set())]
    for muster in vh.VORHALTBAR:
        assert any(re.fullmatch(muster, re.sub(r"\{[^}]+\}", "1", r.path)) for r in get_routen), muster

    def koepfe(d, out):
        out += [p.name for p in d.header_params + d.cookie_params]
        if d.request_param_name or getattr(d, "http_connection_param_name", None):
            out.append("Request")
        for s in d.dependencies:
            koepfe(s, out)
        return out

    gelesen = {r.path: koepfe(r.dependant, []) for r in get_routen
               if vh.vorhaltbar("GET", re.sub(r"\{[^}]+\}", "1", r.path))}
    assert len(gelesen) >= 20
    assert not {p: k for p, k in gelesen.items() if k}, "eine vorgehaltene Route liest einen Anfrage-Kopf"
    assert not vh.vorhaltbar("GET", "/api/live/1") and not vh.vorhaltbar("POST", M)


def _k(u: str) -> tuple:
    return vh.schluessel(u.partition("?")[0], u.partition("?")[2])


def test_start_liste_traegt_die_schluessel_des_frontends():
    """Schlüssel-Drift Frontend ↔ Backend, beide Richtungen: aufgezeichnet 4.12.2026 im Browser am Nachbau D1 (HEAD
    `ddec9c79f`, alle Sichten, Lage A nach dem Start; Messskript ``erster_besuch.py``, Bericht N-834 Nachtrag). Die feste
    Liste fragt nur, was eine Sicht fragt; feste Liste und abgeleitete Schlüssel decken JEDEN vorgehaltenen Abruf der
    Aufzeichnung — Tag 01.12. (neuester Tag mit Daten, D1 endet dort) samt eigenem Fenster und ROI mit dem Tarif."""
    from backend.services import vorhalten_auswahl as wahl

    aufgezeichnet = {_k(u) for u in _AUFGEZEICHNET.split()}
    start = [_k(u) for u in vf.start_liste([1], ERSTER_BESUCH)]
    assert [k for k in start if k not in aufgezeichnet] == []
    abgeleitet = {_k(u) for u in wahl.abgeleitete_urls(
        1, ERSTER_BESUCH, tag_urls=vf._tag, monat_urls=vf._monat, jahr_urls=vf._jahr, fenster=[{"datum": "2026-12-01"}],
        strompreis={"netzbezug_arbeitspreis_cent_kwh": 29.49, "einspeiseverguetung_cent_kwh": 7.96})}
    vorhaltbar = {k for k in aufgezeichnet if vh.vorhaltbar("GET", k[0])}
    assert sorted(vorhaltbar - set(start) - abgeleitet) == []
    # Gegenprobe: ohne die abgeleiteten Schlüssel fehlen genau Tag und ROI-Tarif (so rechnete der erste Besuch frisch).
    fehlt = sorted(k[0] + "?" + "&".join(f"{a}={b}" for a, b in k[1]) for k in vorhaltbar - set(start))
    assert len(fehlt) == 7 and all("2026-12-01" in r or "strompreis_cent" in r for r in fehlt), fehlt
    # Reihenfolge nach dem Start: Monat, Jahr, übrige Sichten, Daten-Checker zuletzt.
    pfade = [k[0] for k in start]
    assert pfade.index("/api/aktueller-monat/1") < pfade.index("/api/cockpit/jahr/1") < pfade.index("/api/investitionen/roi/1")
    assert pfade[-1] == "/api/system/daten-check/1"


def _vertrag() -> list[dict]:
    """Die Fälle des Vertrags «Sicht-Auswahl» — dieselbe Datei prüft das Frontend (``test/sichtAuswahl.vertrag.test.ts``)."""
    import json
    from pathlib import Path

    p = Path(__file__).resolve().parents[2] / "frontend/src/test/sichtAuswahlFaelle.json"
    return json.loads(p.read_text(encoding="utf-8"))["faelle"]


def _erwartete_urls(f: dict) -> list[str]:
    """Die Abrufe, die die Sichten im Fall stellen (Tag samt Fenster, Monat, Jahr, ROI)."""
    from datetime import timedelta

    heute, tag = date.fromisoformat(f["heute"]), date.fromisoformat(f["erwartet"]["tag"])
    e = f["erwartet"]
    out = vf._tag(1, tag)
    if tag < heute - timedelta(days=1):
        out.append(f"/api/energie-profil/1/tage-werte?von={(tag - timedelta(days=90)).isoformat()}&bis={tag.isoformat()}")
    if e["monat"]:
        out += vf._monat(1, e["monat"]["jahr"], e["monat"]["monat"])
    if e["jahr"] is not None:
        out += vf._jahr(1, e["jahr"])
    return out + [f"/api/investitionen/roi/1?{e['roi']}" if e["roi"] else "/api/investitionen/roi/1"]


async def test_fuell_lauf_haelt_bereit_was_die_sichten_waehlen(monkeypatch):
    """N-834 Nachtrag (Vertrag «Sicht-Auswahl»): je Fall enthalten feste Liste und abgeleitete Schlüssel jeden Abruf, den
    Tag, Monat, Jahr und ROI beim ersten Öffnen stellen. Dazu der Start-Lauf selbst am ersten Fall: er liest die Antworten aus
    der Ablage bzw. über die Routen, rechnet die abgeleiteten Schlüssel vor dem Daten-Checker. Gegenprobe im selben Test: die
    feste Liste allein deckt den ersten Fall nicht."""
    from backend.services import vorhalten_auswahl as wahl

    for f in _vertrag():
        heute = date.fromisoformat(f["heute"])
        eingaben = {n: f[n] for n in ("fenster", "streng", "verfuegbar", "voll", "strompreis")}
        alle = {_k(u) for u in vf.start_liste([1], heute) + wahl.abgeleitete_urls(
            1, heute, tag_urls=vf._tag, monat_urls=vf._monat, jahr_urls=vf._jahr, **eingaben)}
        assert [u for u in _erwartete_urls(f) if _k(u) not in alle] == [], f["name"]
    erster = _vertrag()[0]
    ohne = {_k(u) for u in vf.start_liste([1], date.fromisoformat(erster["heute"]))}
    assert [u for u in _erwartete_urls(erster) if _k(u) not in ohne], "Gegenprobe: die feste Liste allein reicht nicht"

    # Der Lauf: eine Attrappe beantwortet die Quellen der Auswahl mit den Antworten des ersten Falls.
    import json as _json

    monkeypatch.setattr(vh, "uhr", lambda: 1_000_000.0)
    monkeypatch.setattr(vh, "heute", lambda: date.fromisoformat(erster["heute"]))
    gefragt: list[tuple] = []

    async def app(scope, receive, send):
        pfad, qs = scope["path"], scope["query_string"].decode()
        gefragt.append(vh.schluessel(pfad, qs))
        if pfad == "/api/monatsdaten/aggregiert/1":
            body = erster["voll"] if "inkl_nur_tageswerte" in qs else erster["streng"]
        elif pfad == "/api/energie-profil/1/tage-werte" and _k(wahl.fenster_url(1, vh.heute()))[1] == gefragt[-1][1]:
            body = erster["fenster"]
        elif pfad == "/api/strompreise/aktuell/1":
            body = erster["strompreis"]
        elif pfad == "/api/energie-profil/1/verfuegbare-monate":
            body = erster["verfuegbar"]
        else:
            body = {}
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": _json.dumps(body).encode()})

    async def anlagen():
        return [1]

    vf.Z.app = vh.Vorhalten(app)
    vh.A.mit_fuellen = True
    monkeypatch.setattr(vf, "BESUCH_RUHE_S", 0.0)
    monkeypatch.setattr(vf, "_anlagen", anlagen)
    lauf = await vf._ein_lauf(None, "start")
    assert lauf["nicht_200"] == 0
    erwartet = [_k(u) for u in _erwartete_urls(erster)]
    assert [k for k in erwartet if k not in vh.A.d] == [], "jeder gewählte Schlüssel liegt nach dem Start-Lauf in der Ablage"
    assert gefragt[-1] == _k("/api/system/daten-check/1"), "der Daten-Checker bleibt der letzte Abruf"


# ── Middleware ──────────────────────────────────────────────────────────────


async def test_treffer_kopf_cors_klassen_und_frisch(monkeypatch):
    uhr = _Uhr(monkeypatch)
    from backend.main import CORS_EINSTELLUNG

    app = _App()
    mw = vh.Vorhalten(app, cors=CORS_EINSTELLUNG)
    a1 = await _hole(mw, M)
    a2 = await _hole(mw, M, koepfe=[(b"origin", b"http://dritt")])
    assert app.n[M] == 1 and a1["body"] == a2["body"] == b'{"w":"a"}'
    assert a1["kopf"][b"x-eedc-stand"] == a2["kopf"][b"x-eedc-stand"]
    assert a2["kopf"].get(b"access-control-allow-origin") == b"*"       # CORS je Anfrage neu gesetzt
    a3 = await _hole(mw, M)
    assert b"access-control-allow-origin" not in a3["kopf"]               # ohne Origin keiner
    await _hole(mw, M, "jahr=2025")
    assert app.n[M] == 2, "die Abfrage gehört zum Schlüssel"

    # Klasse (a) gilt 15 min; Klasse (b) (vergangener Monat) mit Füll-Lauf bis zur Nacht, ohne ihn 15 min.
    vh.A.mit_fuellen = True
    await _hole(mw, AM, "jahr=2025&monat=3")
    await _hole(mw, AM, "jahr=2026&monat=12")
    uhr.t += vh.LAUFEND_S + 1
    for qs in ("jahr=2025&monat=3", "jahr=2026&monat=12"):
        await _hole(mw, AM, qs)
    assert app.n[AM] == 3, "(a) neu gerechnet, (b) aus der Ablage"
    vh.nacht()
    await _hole(mw, AM, "jahr=2025&monat=3")
    assert app.n[AM] == 4, "der Nacht-Lauf verwirft (b)"
    vh.A.mit_fuellen = False
    await _hole(mw, AM, "jahr=2024&monat=3")
    uhr.t += vh.LAUFEND_S + 1
    await _hole(mw, AM, "jahr=2024&monat=3")
    assert app.n[AM] == 6, "ohne Füll-Lauf gilt auch (b) nur 15 min"
    # Nie (b) (Nachmessung 3.12.): cockpit/jahr (Ø über alle Jahre, A1) und tag-detail (Lernfaktor von heute, A2).
    assert vh.klasse(J, {"jahr": "2024"}, HEUTE) == ("a", None)
    assert vh.klasse("/api/energie-profil/1/tag-detail", {"datum": "2026-11-15"}, HEUTE) == ("a", None)
    assert vh.klasse("/api/energie-profil/1/stunden", {"datum": "2026-11-15"}, HEUTE)[0] == "b"

    # «Frisch erzwingen»: rechnet, ersetzt die Ablage, derselbe Schlüssel.
    app.inhalt = "b"
    f = await _hole(mw, M, koepfe=[(vh.KOPF_FRISCH, b"1")])
    danach = await _hole(mw, M)
    assert f["body"] == danach["body"] == b'{"w":"b"}' and app.n[M] == 3, "«frisch» rechnet neu"

    # Fehlerantworten: nie abgelegt, ohne Stand-Kopf (C).
    app.status[T] = 404
    fehler = await _hole(mw, T, "jahre=5")
    await _hole(mw, T, "jahre=5")
    assert app.n[T] == 2 and fehler["status"] == 404 and b"x-eedc-stand" not in fehler["kopf"]
    # Doppelter Parameter: nicht vorgehalten (die Route nimmt den letzten Wert, A7).
    for qs in ("jahr=2025&jahr=2026", "jahr=2026&jahr=2025"):
        await _hole(mw, J, qs)
    assert app.n[J] == 2 and not any(k[0] == J for k in vh.A.d)


async def test_schreibung_verwirft_beim_eingang_am_ende_und_nach_hintergrund(monkeypatch):
    _Uhr(monkeypatch)
    app = _App()
    antworten = asyncio.Event()           # die Schreibung rechnet, bis der Test sie antworten lässt
    hintergrund = asyncio.Event()
    nach_antwort = asyncio.Event()

    async def schreib_app(scope, receive, send):
        if scope["method"] == "PUT":
            await antworten.wait()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"{}"})
            nach_antwort.set()
            await hintergrund.wait()          # BackgroundTasks der Route: nach der Antwort, im selben Aufruf
            return
        await app(scope, receive, send)

    def abgelegt(p):
        return p in {k[0] for k in vh.A.d}

    mw = vh.Vorhalten(schreib_app)
    await _hole(mw, M)
    app.warte[AM] = asyncio.Event()
    lesen = asyncio.ensure_future(_hole(mw, AM, "jahr=2026&monat=12"))      # begonnen vor der Schreibung
    await asyncio.sleep(0)
    schreiben = asyncio.ensure_future(mw(_scope("/api/monatsdaten/7", methode="PUT"), _nichts, _sende_nichts))
    await asyncio.sleep(0)
    # 1) Beim Eingang: die abgelegte Antwort ist weg, solange die Schreibung noch rechnet.
    assert abgelegt(M) is False, "beim Eingang verworfen"
    # 2) Eine Rechnung, die vor dem Eingang begann, wird nicht abgelegt.
    app.warte.pop(AM).set()
    await lesen
    assert abgelegt(AM) is False, "während der Schreibung gerechnet ⇒ nicht abgelegt"
    # 3) Mit dem Ende der Antwort: abgelegt, während die Schreibung noch rechnete ⇒ verworfen, sobald sie geantwortet hat
    #    (die Hintergrund-Aufgaben laufen noch).
    await _hole(mw, M)
    assert abgelegt(M)
    antworten.set()
    await nach_antwort.wait()
    assert abgelegt(M) is False, "mit dem Ende der Antwort verworfen"
    # 4) Abgelegt nach der Antwort, aber vor dem Ende der Hintergrund-Aufgaben ⇒ mit dem Ende des Aufrufs verworfen.
    await _hole(mw, M)
    assert abgelegt(M)
    hintergrund.set()
    await schreiben
    assert abgelegt(M) is False, "mit dem Ende des ganzen Aufrufs verworfen"
    # Gegenprobe: ohne Schreibung bleibt die Antwort liegen.
    await _hole(mw, M)
    await _hole(mw, M)
    assert app.n[M] == 4


async def _sende_nichts(_msg):
    return None


async def test_schreibung_trifft_nur_ihre_anlage():
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def ok(_request):
        return JSONResponse({})

    starlette = Starlette(routes=[Route("/api/anlagen/{anlage_id}", ok, methods=["PUT"]),
                                  Route("/api/strompreise/{id}", ok, methods=["PUT"])])
    for pfad, erwartet in (("/api/anlagen/2", 2), ("/api/strompreise/9", None), ("/api/unbekannt", None)):
        assert vh._anlage_der_schreibung({**_scope(pfad, methode="PUT"), "app": starlette}) == erwartet
    vh.A.d[("/api/cockpit/jahr/1", ())] = vh._Eintrag(200, [], b"x", "s", 9e12, 1, "a", None)
    vh.A.d[("/api/cockpit/jahr/2", ())] = vh._Eintrag(200, [], b"y", "s", 9e12, 2, "a", None)
    vh.verwerfen(2)
    assert list(vh.A.d) == [("/api/cockpit/jahr/1", ())]
    vh.verwerfen(None)
    assert not vh.A.d


async def test_eine_rechnung_je_schluessel_vorrang_der_besuche_und_obergrenzen(monkeypatch):
    _Uhr(monkeypatch)
    app = _App()
    mw = vh.Vorhalten(app)
    app.warte[M] = asyncio.Event()
    besuche = [asyncio.ensure_future(_hole(mw, M)) for _ in range(3)]
    await asyncio.sleep(0)
    app.warte.pop(M).set()
    antworten = await asyncio.gather(*besuche)
    assert app.n[M] == 1 and len({a["body"] for a in antworten}) == 1

    # Vorrang: der Füll-Lauf beginnt keine Anfrage, solange ein Besuch rechnet.
    vf.Z.app = mw
    vh.A.mit_fuellen = True
    monkeypatch.setattr(vf, "_liste", _feste_liste)
    monkeypatch.setattr(vf, "BESUCH_RUHE_S", 0.05)
    # Scheduler-Hörer: nach dem Stundenlauf und `energie_profil_heute` ein Takt-Lauf, nach anderen Jobs keiner.
    vf.nach_job("prognose_prefetch", True)
    vf.nach_job("sensor_snapshot", False)
    assert vf.Z.offen == {}
    vf.nach_job("energie_profil_heute", True)
    assert vf.Z.offen == {None: "takt"}
    vf.Z.wecker.cancel()
    vf.Z.offen.clear()
    app.warte[J] = asyncio.Event()
    besuch = asyncio.ensure_future(_hole(mw, J, "jahr=2026"))
    await asyncio.sleep(0)
    lauf = asyncio.ensure_future(vf._ein_lauf(None, "veraltet"))
    await asyncio.sleep(0.1)
    assert app.n.get("/api/aussichten/trend/1", 0) == 0, "der Lauf wartet auf den Besuch"
    app.warte.pop(J).set()
    await besuch
    ergebnis = await lauf
    assert ergebnis["abrufe"] == 1 and app.n["/api/aussichten/trend/1"] == 1
    assert app.n[J] == 1, "der Lauf rechnet nicht, was der Besuch eben frisch abgelegt hat"

    # Obergrenzen: gelernte Schlüssel und Bytes der Ablage.
    for i in range(vh.OBERGRENZE_GELERNT + 10):
        vh.lernen(("/api/cockpit/jahr/1", (("jahr", str(i)),)))
    assert len(vh.A.gelernt) == vh.OBERGRENZE_GELERNT
    monkeypatch.setattr(vh, "OBERGRENZE_BYTES", 25)
    for i in range(5):
        await _hole(mw, "/api/aussichten/trend/1", f"jahre={i}")
    assert vh.A.bytes <= 25 and len(vh.A.d) == 2


async def _feste_liste(_ziel, _art):
    return ["/api/cockpit/jahr/1?jahr=2026", "/api/aussichten/trend/1?jahre=5"]


async def test_nacht_liste_wird_im_leerlauf_nachgefuellt_hoechstens_stuendlich(monkeypatch):
    """B: nach dem Start-Lauf und nach einem Verwerfen der Klasse (b) füllt der Arbeiter die Nacht-Liste im Leerlauf —
    höchstens einmal je ``NACHFUELLEN_ABSTAND_S``; ein anderer Auftrag unterbricht ihn."""
    _Uhr(monkeypatch)
    app = _App()
    mw = vh.Vorhalten(app)
    vf.Z.app = mw
    vh.A.mit_fuellen = True
    monkeypatch.setattr(vf, "BESUCH_RUHE_S", 0.0)
    vergangen = [f"/api/aktueller-monat/1?jahr=2025&monat={m}" for m in (1, 2, 3)]

    async def anlagen():
        return [1]

    async def nacht(_anlagen, _heute):
        return list(vergangen)

    monkeypatch.setattr(vf, "_anlagen", anlagen)
    monkeypatch.setattr(vf, "nacht_liste", nacht)
    monkeypatch.setattr(vf, "start_liste", lambda _a, _h: [M])
    vf.Z.offen = {None: "start"}
    await vf._arbeiter()
    assert [x["art"] for x in vf.Z.laeufe] == ["start", "nachfuellen"] and app.n[AM] == 3, "nach dem Start: Nacht-Liste"
    # Eine Schreibung verwirft die Anlage (auch b): der Lauf danach füllt die Sicht, die Nacht-Liste erst nach der Stunde.
    vh.verwerfen(1)
    vf.Z.offen = {1: "schreibung"}
    await vf._arbeiter()
    assert vf.Z.laeufe[-1]["art"] == "schreibung" and app.n[AM] == 3
    assert vf.Z.nachfuell_wecker is not None, "Lücke gemerkt: nachgefüllt wird zur vollen Stunde"
    vf.Z.nachgefuellt -= vf.NACHFUELLEN_ABSTAND_S
    vf.Z.offen = {1: "schreibung"}            # ein wartender Auftrag geht vor; danach wird nachgefüllt
    await vf._arbeiter()
    assert [x["art"] for x in vf.Z.laeufe[-2:]] == ["schreibung", "nachfuellen"] and app.n[AM] == 6
    # Nichts fehlt ⇒ kein Lauf, kein Wecker.
    vf.Z.nachgefuellt -= vf.NACHFUELLEN_ABSTAND_S
    n = len(vf.Z.laeufe)
    assert await vf._nachfuellen_im_leerlauf() is False and app.n[AM] == 6 and len(vf.Z.laeufe) == n
    assert vf.Z.nachfuell_wecker is None
    # Ein anderer Auftrag (Takt, Schreibung) unterbricht das Nachfüllen.
    vh.verwerfen(1)
    stopp = app.warte[AM] = asyncio.Event()
    lauf = asyncio.ensure_future(vf._ein_lauf(None, "nachfuellen"))
    await asyncio.sleep(0.05)
    vf.Z.offen = {1: "takt"}
    del app.warte[AM]
    stopp.set()
    ergebnis = await lauf
    assert ergebnis["unterbrochen"] and ergebnis["abrufe"] == 1
    vf.Z.offen.clear()


async def test_quell_ereignis_verwirft_vergangenes_ab_tag_und_markiert_laufendes(monkeypatch):
    uhr = _Uhr(monkeypatch)
    vh.A.mit_fuellen = True
    app = _App()
    mw = vh.Vorhalten(app)
    okt = ("/api/aktueller-monat/1", "jahr=2026&monat=10")
    sep = ("/api/aktueller-monat/1", "jahr=2026&monat=9")
    dez = ("/api/aktueller-monat/1", "jahr=2026&monat=12")
    for p, qs in (okt, sep, dez):
        await _hole(mw, p, qs)
    token = vh.aus_scheduler.set(True)          # wie in einem Scheduler-Job (Executor, A3)
    try:
        vh.quell_ereignis(1, date(2026, 10, 5))
    finally:
        vh.aus_scheduler.reset(token)
    beh = {dict(k[1])["monat"]: e for k, e in vh.A.d.items()}
    assert "10" not in beh and "9" in beh, "(b) ab dem Tag verworfen, davor behalten"
    assert beh["12"].veraltet, "(a) aus einem Scheduler-Job: veraltet, wird weiter ausgeliefert"
    await _hole(mw, *dez)
    assert app.n["/api/aktueller-monat/1"] == 3
    # A7: eine langsame Rechnung, die vor einem «Aktualisieren» begann, überschreibt dessen jüngeren Eintrag nicht.
    stopp = app.warte[AM] = asyncio.Event()
    langsam = asyncio.ensure_future(_hole(mw, *dez, koepfe=[(vh.KOPF_FRISCH, b"1")]))
    await asyncio.sleep(0)
    app.inhalt = "neu"
    del app.warte[AM]
    neu = await _hole(mw, *dez, koepfe=[(vh.KOPF_FRISCH, b"1")])
    stopp.set()
    assert (await langsam)["body"] == b'{"w":"a"}'
    assert neu["body"] == b'{"w":"neu"}' and (await _hole(mw, *dez))["body"] == b'{"w":"neu"}', "jüngerer Eintrag bleibt"
    vh.quell_ereignis(2, None)
    assert {dict(k[1])["monat"] for k in vh.A.d} == {"9", "12"}, "andere Anlage: nichts"
    # Während der Rechnung trifft ein Quell-Ereignis den Zeitraum ⇒ nicht abgelegt.
    app.warte["/api/aktueller-monat/1"] = asyncio.Event()
    lesen = asyncio.ensure_future(_hole(mw, *okt))
    await asyncio.sleep(0)
    vh.quell_ereignis(1, date(2026, 10, 30))
    app.warte.pop("/api/aktueller-monat/1").set()
    await lesen
    assert "10" not in {dict(k[1])["monat"] for k in vh.A.d}
    # Gegenprobe A3: dasselbe Quell-Ereignis NICHT aus einem Scheduler-Job (Hintergrund-Lauf eines POST, Start-Aufgabe)
    # verwirft auch (a) — ein Besuch direkt danach rechnet neu.
    assert "12" not in {dict(k[1])["monat"] for k in vh.A.d}, "(a) ohne Scheduler-Job verworfen"
    await _hole(mw, *dez)
    # Ein abgelaufenes (a) gilt während eines Takt-Laufs als veraltet weiter, danach nicht.
    uhr.t += vh.LAUFEND_S + 1
    vh.A.takt_laeuft = True
    assert vh.gueltig(("/api/aktueller-monat/1", (("jahr", "2026"), ("monat", "12")))) is not None
    vh.A.takt_laeuft = False
    assert vh.gueltig(("/api/aktueller-monat/1", (("jahr", "2026"), ("monat", "12")))) is None


async def test_scheduler_job_laesst_veraltet_ein_vom_post_gestarteter_lauf_verwirft(monkeypatch):
    """A3: weiter ausgeliefert («veraltet») wird nur nach einer Schreibung aus einem Scheduler-Job (Executor des echten
    APSchedulers); ein Hintergrund-Lauf, den ein POST startet (wie ``korrektur_lauf.starten``), verwirft nach der Antwort."""
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    from backend.services.kanal import merken

    _Uhr(monkeypatch)
    vh.anmelden()
    app = _App()
    lauf_weiter = asyncio.Event()
    laeufe: list = []

    async def post_app(scope, receive, send):
        if scope["method"] == "POST":
            async def lauf():                 # schreibt nach der Antwort und nach dem Ende des Aufrufs
                await lauf_weiter.wait()
                merken.invalidiere(1)
            laeufe.append(asyncio.create_task(lauf()))
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"{}"})
            return
        await app(scope, receive, send)

    mw = vh.Vorhalten(post_app)
    await mw(_scope("/api/zuordnung/1/korrektur", methode="POST"), _nichts, _sende_nichts)
    await _hole(mw, M)                        # Besuch nach der Antwort: legt ab
    lauf_weiter.set()
    await laeufe[0]
    assert M not in {k[0] for k in vh.A.d}, "vom POST gestarteter Lauf ⇒ verworfen, ein Besuch rechnet neu"

    # Gegenprobe: dieselbe Schreibung aus einem Scheduler-Job ⇒ (a) veraltet, weiter ausgeliefert.
    await _hole(mw, M)
    job_fertig = asyncio.Event()

    async def job():
        merken.invalidiere(1)
        job_fertig.set()

    s = AsyncIOScheduler()
    vf.beim_scheduler_anmelden(s)
    s.add_job(job, "date")
    s.start()
    try:
        await asyncio.wait_for(job_fertig.wait(), 5)
    finally:
        s.shutdown(wait=False)
    e = vh.A.d.get((M, ()))
    assert e is not None and e.veraltet, "Scheduler-Job ⇒ veraltet"
    assert app.n[M] == 2


async def test_automatische_schreibung_laesst_alt_bis_zum_naechsten_lauf(monkeypatch):
    """N-834 (Regel Gernot 4.12.2026): eine Schreibung aus einem Lese-Abruf — auch aus seiner Hintergrund-Aufgabe wie der
    Wetter-Speicherung der Live-Sicht — und aus einer Start-Aufgabe ist automatisch: (a) wird «veraltet» weiter
    ausgeliefert, (b) verworfen. Der nächste Füll-Lauf zieht JEDE veraltete Antwort der Anlage nach, auch eine außerhalb
    von Start-Liste und Gelerntem. Gegenproben im selben Test: ohne Füll-Lauf (Demo) und aus einer Anfrage des Füll-Laufs
    wird verworfen — der nächste Besuch rechnet frisch."""
    from backend.services.kanal import merken

    _Uhr(monkeypatch)
    vh.anmelden()
    app = _App()
    hintergrund: list = []

    async def lese_app(scope, receive, send):
        if scope["path"] == "/api/live/1/wetter":        # nicht vorgehalten; speichert im Hintergrund
            async def speichern():
                merken.invalidiere(1)
            hintergrund.append(asyncio.create_task(speichern()))
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b"{}"})
            return
        await app(scope, receive, send)

    async def anlagen():
        return [1]

    mw = vh.Vorhalten(lese_app)
    vf.Z.app = mw
    vh.A.mit_fuellen = True
    vh.melde_hoerer(vf._hoerer)
    monkeypatch.setattr(vf, "BESUCH_RUHE_S", 0.0)
    monkeypatch.setattr(vf, "_anlagen", anlagen)
    monkeypatch.setattr(vf, "start_liste", lambda _a, _h: [M])
    vergangen = ("/api/aktueller-monat/1", "jahr=2025&monat=10")
    for p, qs in ((M, ""), (T, "jahre=5"), vergangen):
        await _hole(mw, p, qs)
    vh.A.gelernt.clear()                                   # T steht nirgends mehr in einer Liste
    await _hole(mw, "/api/live/1/wetter")
    await asyncio.gather(*hintergrund)
    tk = (T, (("jahre", "5"),))
    assert vh.A.d[(M, ())].veraltet and vh.A.d[tk].veraltet, "(a) automatisch ⇒ veraltet, nicht verworfen"
    assert vh.schluessel(*vergangen) not in vh.A.d, "(b) bleibt hart"
    await _hole(mw, M)
    assert app.n[M] == 1, "veraltet wird sofort ausgeliefert"
    assert vf.Z.offen == {1: "veraltet"}, "der Füll-Lauf ist angestoßen"
    vf.Z.wecker.cancel()
    vf.Z.offen.clear()
    await vf._ein_lauf({1}, "veraltet")
    assert not any(e.veraltet for e in vh.A.d.values()), "nach dem Lauf ist keine Antwort mehr alt"
    assert app.n[M] == 2 and app.n[T] == 2, "auch T (außerhalb der Listen) ist neu gerechnet"
    # Start-Aufgabe (``main.py``: ``asyncio.create_task(…, context=vh.automatischer_kontext())``) ⇒ ebenso veraltet.
    await asyncio.get_running_loop().create_task(_merke(merken), context=vh.automatischer_kontext())
    assert vh.A.d[(M, ())].veraltet
    # Gegenprobe 1: Anfrage des Füll-Laufs, die schreibt ⇒ verworfen (kein Lauf stößt sich selbst an).
    await _hole(mw, "/api/live/1/wetter", koepfe=[(vh.KOPF_FUELLEN, b"1")])
    await asyncio.gather(*hintergrund)
    assert (M, ()) not in vh.A.d
    # Gegenprobe 2: ohne Füll-Lauf (Demo, kein Scheduler) ⇒ verworfen; der nächste Besuch rechnet frisch.
    vf.Z.offen.clear()
    vh.A.mit_fuellen = False
    await _hole(mw, M)
    await _hole(mw, "/api/live/1/wetter")
    await asyncio.gather(*hintergrund)
    assert (M, ()) not in vh.A.d
    await _hole(mw, M)
    assert app.n[M] == 4
    if vf.Z.wecker is not None:
        vf.Z.wecker.cancel()


async def _merke(merken):
    merken.invalidiere(1)


async def test_rueckfall_einer_quelle_wird_nicht_abgelegt(monkeypatch, tmp_path):
    """A4: eine Rechnung, in der HA eingerichtet, aber nicht erreichbar war oder ein Abruf fehlschlug, wird nicht
    abgelegt — Gegenprobe ohne Rückfall im selben Test; dazu die Meldestellen der HA-Dienste."""
    from sqlalchemy import text

    from backend.core.config import settings
    from backend.services import ha_statistics_service as hss
    from backend.services.ha_statistics_ws import _BrueckenLoop

    _Uhr(monkeypatch)
    app = _App()
    mw = vh.Vorhalten(app)
    app.rueckfall.add(M)
    await _hole(mw, M)
    await _hole(mw, M)
    assert app.n[M] == 2 and not vh.A.d, "mit Rückfall nicht abgelegt"
    app.rueckfall.clear()
    await _hole(mw, M)
    await _hole(mw, M)
    assert app.n[M] == 3, "Gegenprobe: ohne Rückfall abgelegt"

    def zaehler():
        return vh.zustand()["rueckfaelle"]

    # Nicht eingerichtet (Standalone ohne HA): «ohne HA» ist kein Rückfall.
    monkeypatch.setattr(settings, "ha_recorder_db_url", None, raising=False)
    monkeypatch.setattr(hss, "HA_DB_PATH", tmp_path / "fehlt.db")
    monkeypatch.setattr(hss, "HA_DB_PATH_LOCAL", tmp_path / "fehlt-auch.db")
    n0 = zaehler()
    assert hss.HAStatisticsService().is_available is False and zaehler() == n0
    # Eingerichtet (WebSocket), aber nicht erreichbar ⇒ Rückfall.
    svc = hss.HAStatisticsService()

    class _Unerreichbar:
        def erreichbar(self):
            return False

    svc._ws_client = _Unerreichbar()
    assert svc.is_available is False and zaehler() == n0 + 1
    # Recorder-Datenbank erreichbar, aber ein Abruf scheitert (hier: keine Statistik-Tabelle) ⇒ Rückfall.
    datei = tmp_path / "recorder.db"
    monkeypatch.setattr(settings, "ha_recorder_db_url", f"sqlite:///{datei}", raising=False)
    sql = hss.HAStatisticsService()
    assert sql.is_available
    n1 = zaehler()
    with pytest.raises(Exception):
        with sql._engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM statistics"))
    assert zaehler() == n1 + 1
    # WebSocket-Brücke: ein scheiternder Befehl ⇒ Rückfall.
    async def scheitert():
        raise RuntimeError("HA weg")

    with pytest.raises(RuntimeError):
        await asyncio.to_thread(_BrueckenLoop().ausfuehren, scheitert(), 5.0)
    assert zaehler() == n1 + 2
    # HA-Zustände: 404 (die Entity gibt es nicht) ist eine Tatsache, 500 ein Rückfall.
    import httpx

    from backend.services import ha_state_service as hst

    echt = httpx.AsyncClient
    transport = httpx.MockTransport(lambda r: httpx.Response(404 if r.url.path.endswith("sensor.fehlt") else 500))
    monkeypatch.setattr(hst.httpx, "AsyncClient", lambda **kw: echt(transport=transport, **kw))
    await hst.fetch_selected_states("http://ha", "t", ["sensor.fehlt"], use_cache=False)
    assert zaehler() == n1 + 2
    await hst.fetch_selected_states("http://ha", "t", ["sensor.kaputt"], use_cache=False)
    assert zaehler() == n1 + 3

    # MQTT nach dem Start (Nachtrag): Eingang an, noch keine Nachricht, Prozess jung ⇒ nicht abgelegt; Gegenproben.
    from backend.services import mqtt_inbound_service as mis

    def abgelegt(qs):
        return (T, (("jahre", qs),)) in vh.A.d

    monkeypatch.setattr(mis, "_mqtt_inbound_service", None)
    await _hole(mw, T, "jahre=1")
    assert abgelegt("1"), "MQTT-Eingang aus ⇒ abgelegt"
    svc = mis.MqttInboundService("broker", 1883)
    svc._running = True                                    # Subscriber gestartet (ohne Broker)
    monkeypatch.setattr(mis, "_mqtt_inbound_service", svc)
    monkeypatch.setattr(vh, "_PROZESS_START", __import__("time").monotonic())
    await _hole(mw, T, "jahre=2")
    assert not abgelegt("2"), "MQTT an, noch keine Nachricht, Prozess jung ⇒ nicht abgelegt"
    monkeypatch.setattr(vh, "_PROZESS_START", __import__("time").monotonic() - vh.MQTT_START_FRIST_S)
    await _hole(mw, T, "jahre=3")
    assert abgelegt("3"), "Frist abgelaufen ⇒ abgelegt (Anlage ohne Energie-Topics)"
    monkeypatch.setattr(vh, "_PROZESS_START", __import__("time").monotonic())
    svc.cache.on_message("eedc/1/energy/pv_gesamt_kwh", "12.5")
    await _hole(mw, T, "jahre=4")
    assert abgelegt("4"), "erste Nachricht da ⇒ abgelegt"


async def test_schreiber_ohne_http_melden_ueber_commit_und_kanal_merker(db):
    """Sitzungs-Haken (``commit``) und Kanal-Merker verwerfen Vergangenes; Rollback nicht. Gegenprobe im selben Test."""
    from datetime import datetime

    from backend.models import Anlage, Monatsdaten
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.kanal import merken

    vh.anmelden()
    gesehen: list = []
    vh.melde_hoerer(lambda a, art: gesehen.append((a, art)))
    anlage = Anlage(anlagenname="V", leistung_kwp=5.0)
    db.add(anlage)
    await db.commit()
    aid = anlage.id
    gesehen.clear()
    db.add(Monatsdaten(anlage_id=aid, jahr=2025, monat=3, einspeisung_kwh=1.0))
    await db.flush()
    assert gesehen == [], "erst beim commit"
    await db.commit()
    assert gesehen == [(anlage.id, "quelle")] and vh.A.log[-1].von == date(2025, 3, 1)
    db.add(SensorSnapshot(anlage_id=anlage.id, sensor_key="basis:einspeisung", zeitpunkt=datetime(2025, 4, 1, 0, 0),
                          wert_kwh=1.0, quelle="ha_statistics"))
    await db.commit()
    assert vh.A.log[-1].von == date(2025, 3, 31), "ein Stand um 00:00 schließt den Vortag"
    db.add(SensorSnapshot(anlage_id=anlage.id, sensor_key="basis:einspeisung", zeitpunkt=datetime(2025, 4, 1, 0, 5),
                          wert_kwh=1.1, quelle="live_fallback"))
    n = len(gesehen)
    await db.commit()
    assert len(gesehen) == n, "Zwischenstand außerhalb der vollen Stunde: kein Ereignis (Klasse a, 15 min)"
    db.add(Monatsdaten(anlage_id=anlage.id, jahr=2025, monat=4, einspeisung_kwh=1.0))
    await db.flush()
    await db.rollback()
    assert len(gesehen) == n, "Rollback: kein Ereignis"
    await db.commit()
    assert len(gesehen) == n, "die Marke der zurückgerollten Zeile meldet auch der nächste commit nicht"
    # Ein neuer MQTT-Schlüssel ändert «hat dieses Feld einen Zähler» auch für Vergangenes — einmal; weitere Stände nicht.
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot

    for minute in (0, 5):
        db.add(MqttEnergySnapshot(anlage_id=aid, timestamp=datetime(2026, 12, 3, 10, minute), energy_key="pv_gesamt",
                                  value_kwh=1.0))
        await db.commit()
    assert len(gesehen) == n + 1 and vh.A.log[-1].von is None
    merken.invalidiere(aid, von=date(2025, 6, 2))
    assert gesehen[-1] == (aid, "quelle") and vh.A.log[-1].von == date(2025, 6, 2)

    # A5 Savepoints (``aggregate_day``, Kanal-Schreiber): die Freigabe eines Savepoints meldet nicht — erst der äußerste
    # commit, mit den Marken des Savepoints.
    n = len(gesehen)
    mai = Monatsdaten(anlage_id=aid, jahr=2025, monat=5, einspeisung_kwh=1.0)
    db.add(mai)
    await db.flush()                                     # die äußere Transaktion schreibt
    async with db.begin_nested():
        db.add(Monatsdaten(anlage_id=aid, jahr=2024, monat=6, einspeisung_kwh=1.0))
    assert len(gesehen) == n, "Savepoint-Freigabe: noch kein Ereignis (die Zeilen sind nicht festgeschrieben)"
    await db.commit()
    assert len(gesehen) == n + 1 and vh.A.log[-1].von == date(2024, 6, 1), "der äußerste commit meldet beide"
    # Ein Savepoint-Rollback verwirft nur seine eigenen Marken; die der äußeren Zeile meldet der commit.
    mai.einspeisung_kwh = 2.0
    await db.flush()
    with pytest.raises(RuntimeError):
        async with db.begin_nested():
            db.add(Monatsdaten(anlage_id=aid, jahr=2023, monat=1, einspeisung_kwh=1.0))
            await db.flush()
            raise RuntimeError("Fehler im neuen Teil")
    await db.commit()
    assert len(gesehen) == n + 2 and vh.A.log[-1].von == date(2025, 5, 1), "äußere Marke bleibt, die des Savepoints nicht"


# ── Gleichheit und Gegenprobe in der Welt der Monatsdaten (echte App) ───────


async def test_gleichheit_und_gegenprobe_ueber_die_app(db, monkeypatch):
    """Vorgehalten = frisch gerechnet (Byte für Byte); eine Änderung von Hand ⇒ die neue Zahl, nie die alte; ein Schreiber
    ohne HTTP (commit einer anderen Sitzung) ⇒ das Vergangene verworfen. Gegenprobe im selben Test."""
    import httpx

    from backend.api.deps import get_db
    from backend.main import app
    from backend.models import Anlage, Monatsdaten

    _Uhr(monkeypatch)
    vh.anmelden()

    async def _kein_nachlauf(*_a, **_k):     # MQTT/Community/Energieprofil im Hintergrund gehören nicht hierher
        return None

    import backend.api.routes.monatsdaten as md_routen
    monkeypatch.setattr(md_routen, "_nachlauf_planen", _kein_nachlauf)
    anlage = Anlage(anlagenname="V", leistung_kwp=5.0)
    db.add(anlage)
    await db.flush()
    md = Monatsdaten(anlage_id=anlage.id, jahr=2025, monat=3, einspeisung_kwh=111.0, netzbezug_kwh=50.0)
    db.add(md)
    await db.commit()

    async def _db():
        yield db
        await db.commit()

    app.dependency_overrides[get_db] = _db
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            url = f"/api/monatsdaten/aggregiert/{anlage.id}"
            r1 = await c.get(url)
            r2 = await c.get(url)
            fehl = vh.A.fehl
            r3 = await c.get(url, headers={"x-eedc-frisch": "1"})
            assert vh.A.fehl == fehl + 1, "«frisch» rechnet neu (kein Treffer)"
            assert r1.status_code == 200 and r1.content == r2.content == r3.content
            assert r2.headers["x-eedc-stand"] and len(vh.A.d) == 1
            put = await c.put(f"/api/monatsdaten/{md.id}", json={"einspeisung_kwh": 222.0})
            assert put.status_code == 200 and not vh.A.d, "die Änderung von Hand verwirft"
            r4 = await c.get(url)
            assert b"222" in r4.content and b"111.0" not in r4.content
            # Schreiber ohne HTTP: ein commit außerhalb einer Anfrage verwirft die (b)-Antwort ab dem Monat.
            vh.A.mit_fuellen = True
            jahr = f"/api/aktueller-monat/{anlage.id}?jahr=2025&monat=3"
            j1 = await c.get(jahr)
            assert j1.status_code == 200 and any(e.klasse == "b" for e in vh.A.d.values())
            md.netzbezug_kwh = 77.0
            await db.commit()
            assert not any(e.klasse == "b" for e in vh.A.d.values())
            j2 = await c.get(jahr)
            assert j2.content != j1.content
    finally:
        app.dependency_overrides.pop(get_db, None)


_AUFGEZEICHNET = """
/api/system/daten-check/1 /api/energie-profil/1/tage-werte?von=2026-09-04&bis=2026-12-04 /api/energie-profil/1/stunden?datum=2026-12-01
/api/energie-profil/1/tage-werte?von=2026-09-02&bis=2026-12-01 /api/energie-profil/1/tag-detail?datum=2026-12-01
/api/energie-profil/1/waerme-verlauf-stunden?datum=2026-12-01 /api/energie-profil/1/waerme-verteilung?sicht=tag&datum=2026-12-01
/api/energie-profil/1/waerme-temperaturen-stunden?datum=2026-12-01 /api/monatsdaten/aggregiert/1
/api/monatsdaten/aggregiert/1?inkl_ohne_zaehlerzeile=true&inkl_nur_tageswerte=true /api/energie-profil/1/tage-werte?von=2026-12-01&bis=2026-12-31
/api/aktueller-monat/1?jahr=2026&monat=12 /api/energie-profil/1/monat?jahr=2026&monat=12
/api/energie-profil/1/waerme-verlauf?von=2026-12-01&bis=2026-12-31 /api/energie-profil/1/waerme-verteilung?sicht=monat&jahr=2026&monat=12
/api/cockpit/nachhaltigkeit/1 /api/cockpit/jahr/1?jahr=2026 /api/energie-profil/1/waerme-verteilung?sicht=jahr&jahr=2026
/api/aussichten/finanzen/1?monate=12 /api/aussichten/langfristig/1?monate=12 /api/aussichten/trend/1?jahre=5
/api/investitionen/dashboard/waermepumpe/1 /api/cockpit/komponenten-zeitreihe/1 /api/aktueller-monat/1?jahr=2026&monat=11
/api/cockpit/komponenten-zeitreihe/1?jahr=2026 /api/investitionen/roi/1 /api/investitionen/roi/1?strompreis_cent=29.49&einspeiseverguetung_cent=7.96
/api/investitionen/dashboard/speicher/1 /api/energie-profil/1/tag-detail?datum=2026-12-04
"""
