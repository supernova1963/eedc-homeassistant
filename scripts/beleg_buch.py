#!/usr/bin/env python3
"""Beleg-Buch: kein Test läuft zweimal für denselben Stand (Projekt-Hygiene Stufe 2, 20.12.2026; löst
``scripts/suite_beleg.py`` ab, Test-Index Stufe 2 Teil D1 vom 1.12.2026).

**Das Buch.** Eine Datei außerhalb des Repos (Vorgabe ``~/.cache/eedc/beleg-buch.jsonl``, umlenkbar mit ``EEDC_BELEG_BUCH``),
ein JSON-Eintrag je Zeile und je **grünem** Lauf: Summenzeile ``N passed in …`` und sonst nichts (Gernot 24.10.2026), bei
Frontend- und Doku-Schritt Exit 0 jedes Befehls. Ein roter Lauf schreibt nichts; ändert sich der Stand während des Laufs,
schreibt er auch nichts. Einträge, deren Starttag älter als sieben Tage ist, entfallen beim Schreiben.

Felder: ``zeit`` (Schreibzeit), ``datum`` (Starttag des Laufs), ``wer`` (``EEDC_BELEG_WER``: bau · master · nacht · release),
``art`` (``waechter`` Wächter-Weg · ``commit-satz`` · ``voll`` volle Suite, dazu ``gegenproben`` mit/ohne · ``frontend`` ·
``doku``), ``summenzeile``, ``stand``, ``geaendert`` (gegen ``HEAD`` geänderte/neue Pfade unter ``eedc/backend/tests/`` zur
Laufzeit — die Plugins des Commit-Satzes und der Gegenproben richten sich danach) und bei einem Lauf «gegen den Eintrag»
(Fall 2) ``grundlage``.

**Der Stand ist Inhalt, nicht HEAD.** Jede Datei, die git verfolgt oder die neu und nicht ignoriert ist
(``git ls-files -co --exclude-standard``), gehört zu genau einem Bereich (``bereich()``); je Bereich eine Prüfsumme über
«Pfad und Git-Blob-ID», je ``test_*.py`` die Blob-ID allein. Die Blob-IDs kommen aus dem Index (``git ls-files -s``); was im
Arbeitsbaum vom Index abweicht oder neu ist, rechnet das Skript selbst im Git-Format — dasselbe Ergebnis im Arbeitsbaum, in
einer Bau-Sitzung und im Schnappschuss des Nachtlaufs (Index ohne Commit).

Bereiche: ``produkt`` (``eedc/backend/`` ohne ``tests/``, ``eedc/ruff.toml``, ``eedc/pytest.ini``) · ``infra`` (``tests/``
ohne ``test_*.py`` und ohne ``fixtures/``: conftest, Hilfsmodule, Listen, Baselines) · ``fixtures`` · Testdateien einzeln ·
``frontend`` (``eedc/frontend/`` ohne ``public/help/``) · ``hilfe`` (``eedc/frontend/public/help/``, Spiegel von
``sync-help.sh``) · ``doku`` (``docs/``, ``website/``, ``*.md`` in der Wurzel, ``scripts/sync-help.sh``) · ``skripte``
(übrige ``scripts/``) · ``sonst``.

**Was ein Weg liest** (``LESEN``): die Backend-Wege (Wächter-Weg, Commit-Satz, volle Suite) lesen **jeden** Bereich — Wächter
und Tests lesen Doku, Frontend-Quellen und Skripte (Erhebung im Bericht der Stufe); der Frontend-Schritt liest ``frontend``
und ``fixtures`` (``src/lib/zielPfad.test.ts`` liest ``backend/tests/fixtures/sprungziele.json``); der Doku-Schritt ``doku``
und ``hilfe``.

**Gate** (``gate``, nur Einträge von heute; ``weg`` aus ``scripts/commit_gate_weg.py``):
  Fall 1 — Stand in allen Bereichen gleich einem Eintrag gleicher oder größerer Art (Wächter-Weg < Commit-Satz < volle Suite;
           ein Wächter-Weg-Eintrag deckt keinen Commit-Satz) ⇒ belegt, kein pytest.
  Fall 2 — Produkt, Infrastruktur und Fixtures gleich einem Eintrag Commit-Satz oder volle Suite ⇒ nur die seit dem Eintrag
           geänderten/neuen Testdateien + Wächter-Liste; dazu die Leser jedes Bereichs außerhalb des Backends (Frontend,
           Hilfe, Doku, Skripte, Sonstiges), dessen Prüfsumme vom Eintrag abweicht (``scripts/leser_bereiche.py``, mit
           ``--leser``; der Text nennt Zahl und Bereich, die Leser stehen mit ``leser:`` davor in der Liste).
  Fall 3 — sonst wie bisher, gegen HEAD.
  In Fall 1 und 2 darf die Menge ``geaendert`` gegen HEAD nur schrumpfen (nach einem Commit wird sie leer); eine Testdatei,
  die erst jetzt gegen HEAD geändert ist, läuft in Fall 2 mit, jede andere Datei unter ``tests/`` ⇒ Fall 3.

**Release** (``release``, Leser ``scripts/smoke.sh``): volle Suite, außer es gibt einen Eintrag «volle Suite» von heute mit
gleichem Produkt, gleicher Infrastruktur und gleichen Fixtures ⇒ nur die seither geänderten/neuen Testdateien + Wächter-Liste.

**Schritt** (``schritt``, Frontend/Doku): nicht berührt (kein Pfad seines Bereichs gegen HEAD geändert/neu) · belegt (Eintrag
von heute mit gleichem Stand seiner Bereiche) · laufen.

Befehle (stdlib, ohne venv):
  beleg_buch.py stand <repo> <stand.json>
  beleg_buch.py gate <stand.json> <buch> <waechter|ganz> [--ohne-buch] [--leser REPO]
                                                                        Zeile 1: 1|2|3, Zeile 2: Text, Zeile 3:
                                                                        Grundlage (Fall 2), ab Zeile 4: Testdateien und
                                                                        Leser (``leser:…``)
  beleg_buch.py release <stand.json> <buch> [voll]                       Zeile 1: voll|auswahl, Zeile 2: Grund, dann Testdateien
  beleg_buch.py schritt <stand.json> <buch> <frontend|doku> [--ohne-buch] Zeile 1: unberuehrt|belegt|laufen, Zeile 2: Text
  beleg_buch.py schreiben <stand.json> <buch> <art> <nachher.json> [--summe S]… [--grundlage G]
                                                                        Exit 0 geschrieben · 1 nicht grün · 4 Stand geändert
Proben: ``eedc/backend/tests/test_beleg_buch.py``.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys

BACKEND = "eedc/backend/"
TESTS = "eedc/backend/tests/"
FIXTURES = "eedc/backend/tests/fixtures/"
HILFE = "eedc/frontend/public/help/"
ZUSATZ_PRODUKT = ("eedc/ruff.toml", "eedc/pytest.ini")
_TESTDATEI = re.compile(r"^eedc/backend/tests/(?:.*/)?test_[^/]*\.py$")
#: Summenzeile wie Gernots Regel (24.10.2026): «N passed» und sonst nichts.
GRUEN = re.compile(r"^=*\s*(\d+) passed in [0-9.]+s( \([0-9:]+\))?\s*=*$")
BEREICHE = ("produkt", "infra", "fixtures", "frontend", "hilfe", "doku", "skripte", "sonst")
#: Rang der Backend-Arten: ein Eintrag deckt einen Lauf gleicher oder kleinerer Art.
RANG = {"waechter": 1, "commit-satz": 2, "voll": 3}
GRUNDLAGE = ("produkt", "infra", "fixtures")
LESEN = {"waechter": BEREICHE, "commit-satz": BEREICHE, "voll": BEREICHE,
         "frontend": ("frontend", "fixtures"), "doku": ("doku", "hilfe")}
ARTEN = (*RANG, "frontend", "doku")
AUFBEWAHREN_TAGE = 7


def bereich(pfad: str) -> str:
    """Bereich eines Pfads (relativ zum Repo); Testdateien heißen ``test``."""
    if pfad.startswith(TESTS):
        if _TESTDATEI.match(pfad):
            return "test"
        return "fixtures" if pfad.startswith(FIXTURES) else "infra"
    if pfad.startswith(BACKEND) or pfad in ZUSATZ_PRODUKT:
        return "produkt"
    if pfad.startswith("eedc/frontend/"):
        return "hilfe" if pfad.startswith(HILFE) else "frontend"
    if pfad.startswith(("docs/", "website/")) or pfad == "scripts/sync-help.sh" or ("/" not in pfad and pfad.endswith(".md")):
        return "doku"
    if pfad.startswith("scripts/"):
        return "skripte"
    return "sonst"


# ── Stand ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _git(repo: str, *args: str, pruefen: bool = True) -> str | None:
    umgebung = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=umgebung)
    if r.returncode != 0:
        if pruefen:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
        return None
    return r.stdout


def _z(ausgabe: str | None) -> list[str]:
    return [z for z in (ausgabe or "").split("\0") if z]


def blob_id(pfad: str) -> str:
    """Git-Blob-ID einer Datei (wie ``git hash-object``; Verweis: sein Ziel)."""
    inhalt = os.readlink(pfad).encode() if os.path.islink(pfad) else open(pfad, "rb").read()
    return hashlib.sha1(b"blob %d\0" % len(inhalt) + inhalt).hexdigest()


def dateien(repo: str) -> dict[str, str]:
    """Pfad → Blob-ID für jede verfolgte und jede neue, nicht ignorierte Datei, wie sie im Arbeitsbaum liegt."""
    blobs: dict[str, str] = {}
    for zeile in _z(_git(repo, "ls-files", "-s", "-z")):
        kopf, pfad = zeile.split("\t", 1)
        blobs[pfad] = kopf.split()[1]
    neu = set(_z(_git(repo, "ls-files", "-o", "--exclude-standard", "-z")))
    # Ein neuer Verweis auf ein Verzeichnis zählt nicht: der Schnappschuss des Nachtlaufs verlinkt das venv
    # (eedc/backend/venv), das im Arbeitsbaum ein ignoriertes Verzeichnis ist («venv/» trifft keinen Verweis).
    neu = {p for p in neu if not os.path.isdir(os.path.join(repo, p))}
    for pfad in set(_z(_git(repo, "diff", "--name-only", "-z"))) | neu:
        voll = os.path.join(repo, pfad)
        if os.path.islink(voll) or os.path.isfile(voll):
            blobs[pfad] = blob_id(voll)
        else:
            blobs.pop(pfad, None)          # gelöscht
    return blobs


def geaendert_gegen_head(repo: str) -> list[str]:
    """Gegen HEAD geänderte und neue Pfade; ohne Commit (Schnappschuss des Nachtlaufs) nur die neuen — wie die Plugins."""
    neu = {p for p in _z(_git(repo, "ls-files", "-o", "--exclude-standard", "-z")) if not os.path.isdir(os.path.join(repo, p))}
    return sorted(set(_z(_git(repo, "diff", "--name-only", "-z", "HEAD", pruefen=False))) | neu)


def stand(repo: str, heute: str) -> dict:
    summen = {b: hashlib.sha256() for b in BEREICHE}
    tests: dict[str, str] = {}
    for pfad, blob in sorted(dateien(repo).items()):
        b = bereich(pfad)
        if b == "test":
            tests[pfad[len("eedc/"):]] = blob
        else:
            summen[b].update(f"{pfad}\0{blob}\n".encode())
    kopf = os.environ.get("EEDC_SUITE_HEAD") or (_git(repo, "rev-parse", "HEAD", pruefen=False) or "").strip()
    return {"datum": heute, "head": kopf, "bereiche": {b: h.hexdigest() for b, h in summen.items()}, "tests": tests,
            "geaendert": geaendert_gegen_head(repo)}


def gleich(a: dict, b: dict, bereiche=BEREICHE, mit_tests: bool = True) -> bool:
    if any((a.get("bereiche") or {}).get(x) != (b.get("bereiche") or {}).get(x) for x in bereiche):
        return False
    return not mit_tests or (a.get("tests") or {}) == (b.get("tests") or {})


# ── Buch ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def lies_buch(pfad: str) -> list[dict]:
    try:
        with open(pfad, encoding="utf-8") as f:
            zeilen = f.read().splitlines()
    except OSError:
        return []
    eintraege = []
    for z in zeilen:
        try:
            e = json.loads(z)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("stand"), dict):
            eintraege.append(e)
    return eintraege


def _heutige(buch: list[dict], heute: str, arten) -> list[dict]:
    return [e for e in buch if e.get("datum") == heute and e.get("art") in arten]


def _wer(e: dict) -> str:
    return f"{e.get('wer', '?')}, {str(e.get('zeit', '?'))[:16].replace('T', ' ')}, {e.get('summenzeile', '?')}"


def _zusatz(jetzt: dict, e: dict) -> set[str]:
    """Pfade unter tests/, die jetzt gegen HEAD geändert sind, beim Eintrag aber nicht."""
    return {p for p in jetzt.get("geaendert", []) if p.startswith(TESTS)} - set(e["stand"].get("geaendert", []))


def _leser(jetzt: dict, e: dict, karte) -> tuple[list[str], str]:
    """Leser der Bereiche außerhalb des Backends, deren Prüfsumme vom Eintrag abweicht (Fall 2)."""
    if karte is None:
        return [], ""
    hier = os.path.dirname(os.path.abspath(__file__))
    if hier not in sys.path:
        sys.path.insert(0, hier)
    import leser_bereiche
    alt = e["stand"].get("bereiche") or {}
    anders = [b for b in leser_bereiche.AUSSEN if (jetzt.get("bereiche") or {}).get(b) != alt.get(b)]
    return leser_bereiche.zeilen(karte, anders)


def gate(jetzt: dict, buch: list[dict], weg: str, ohne_buch: bool = False,
         karte=None) -> tuple[str, str, str, list[str]]:
    """(Fall, Text, Grundlage, Testdateien relativ zu eedc/ und in Fall 2 die Leser mit ``leser:``). ``karte``: Leser-Karte
    (``leser_bereiche.erkennen``) oder Funktion, die sie rechnet; ohne sie keine Leser."""
    if ohne_buch:
        return "3", "Buch nicht gefragt (Schalter EEDC_BUCH=0)", "", []
    heute = jetzt["datum"]
    noetig = RANG["waechter" if weg == "waechter" else "commit-satz"]
    eintraege = list(reversed(_heutige(buch, heute, RANG)))
    for e in eintraege:
        if RANG[e["art"]] >= noetig and gleich(jetzt, e["stand"]) and not _zusatz(jetzt, e):
            return "1", f"belegt: {_wer(e)} ({e['art']})", "", []
    for e in eintraege:
        if RANG[e["art"]] < RANG["commit-satz"] or not gleich(jetzt, e["stand"], GRUNDLAGE, mit_tests=False):
            continue
        zusatz = _zusatz(jetzt, e)
        if any(not _TESTDATEI.match(p) for p in zusatz):
            continue
        alt = e["stand"].get("tests") or {}
        auswahl = {p for p, s in jetzt["tests"].items() if alt.get(p) != s}
        auswahl |= {p[len("eedc/"):] for p in zusatz if p[len("eedc/"):] in jetzt["tests"]}
        text = (f"Produkt und Test-Infrastruktur gleich dem Eintrag {_wer(e)} ({e['art']}): {len(auswahl)} seitdem "
                f"geänderte/neue Testdatei(en) + Wächter-Liste")
        leser, leser_text = _leser(jetzt, e, karte)
        text += f" · {leser_text}" if leser_text else ""
        return "2", text, f"{e.get('wer', '?')} {e.get('zeit', '?')} {e['art']}", [*sorted(auswahl), *leser]
    return "3", "kein passender Eintrag von heute — Weg gegen HEAD", "", []


def release(jetzt: dict, buch: list[dict], voll: bool) -> tuple[str, str, list[str]]:
    if voll:
        return "voll", "SMOKE_VOLL=1", []
    eintraege = list(reversed(_heutige(buch, jetzt["datum"], ("voll",))))
    if not eintraege:
        return "voll", "kein grüner Eintrag «volle Suite» von heute im Beleg-Buch", []
    for e in eintraege:
        zusatz = _zusatz(jetzt, e)
        if not gleich(jetzt, e["stand"], GRUNDLAGE, mit_tests=False) or any(not _TESTDATEI.match(p) for p in zusatz):
            continue
        alt = e["stand"].get("tests") or {}
        auswahl = {p for p, s in jetzt["tests"].items() if alt.get(p) != s}
        auswahl |= {p[len("eedc/"):] for p in zusatz if p[len("eedc/"):] in jetzt["tests"]}
        return "auswahl", (f"Eintrag «volle Suite» von heute ({_wer(e)}), Produkt und Test-Infrastruktur gleich: "
                           f"{len(auswahl)} geänderte/neue Testdatei(en) + Wächter-Liste"), sorted(auswahl)
    return "voll", f"Produkt-Stand oder Test-Infrastruktur seit dem Eintrag «volle Suite» ({_wer(eintraege[0])}) geändert", []


def schritt(jetzt: dict, buch: list[dict], art: str, ohne_buch: bool = False) -> tuple[str, str]:
    beruehrt = [p for p in jetzt.get("geaendert", []) if bereich(p) in LESEN[art]]
    if not beruehrt:
        return "unberuehrt", "nicht berührt"
    if not ohne_buch:
        for e in reversed(_heutige(buch, jetzt["datum"], (art,))):
            if gleich(jetzt, e["stand"], LESEN[art], mit_tests=False):
                return "belegt", f"belegt: {_wer(e)}"
    return "laufen", f"{len(beruehrt)} Datei(en) gegen HEAD berührt"


def gegenproben() -> str:
    return "mit" if os.environ.get("EEDC_GEGENPROBEN", "").strip() == "1" else "ohne"


def schreiben(vorher: dict, nachher: dict, pfad: str, art: str, summen: list[str], grundlage: str = "",
              jetzt: dt.datetime | None = None) -> int:
    """0 geschrieben · 1 nicht grün · 4 Stand während des Laufs geändert."""
    if art in RANG and (not summen or not all(GRUEN.match(s.strip()) for s in summen)):
        return 1
    if not gleich(vorher, nachher) or vorher.get("geaendert") != nachher.get("geaendert"):
        return 4
    jetzt = jetzt or dt.datetime.now()
    grenze = (jetzt.date() - dt.timedelta(days=AUFBEWAHREN_TAGE)).isoformat()
    eintrag = {"zeit": jetzt.isoformat(timespec="seconds"), "datum": vorher["datum"],
               "wer": os.environ.get("EEDC_BELEG_WER", "").strip() or "master", "art": art,
               "summenzeile": " + ".join(s.strip() for s in summen), "stand": vorher}
    if art == "voll":
        eintrag["gegenproben"] = gegenproben()
    if grundlage:
        eintrag["grundlage"] = grundlage
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    with open(pfad + ".lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        bleiben = [e for e in lies_buch(pfad) if str(e.get("datum", "")) >= grenze]
        tmp = pfad + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for e in [*bleiben, eintrag]:
                f.write(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n")
        os.replace(tmp, pfad)
    return 0


# ── Befehle ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _lies(pfad: str) -> dict:
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="befehl", required=True)
    s = sub.add_parser("stand")
    s.add_argument("repo")
    s.add_argument("aus")
    for name in ("gate", "release", "schritt", "schreiben"):
        x = sub.add_parser(name)
        x.add_argument("stand")
        x.add_argument("buch")
        if name == "gate":
            x.add_argument("weg", choices=("waechter", "ganz"))
        if name == "release":
            x.add_argument("voll", nargs="?", default="")
        if name == "schritt":
            x.add_argument("art", choices=("frontend", "doku"))
        if name in ("gate", "schritt"):
            x.add_argument("--ohne-buch", action="store_true")
        if name == "gate":
            x.add_argument("--leser", metavar="REPO", default="")
        if name == "schreiben":
            x.add_argument("art", choices=ARTEN)
            x.add_argument("nachher")
            x.add_argument("--summe", action="append", default=[])
            x.add_argument("--grundlage", default="")
    a = p.parse_args(argv[1:])
    if a.befehl == "stand":
        with open(a.aus, "w", encoding="utf-8") as f:
            json.dump(stand(a.repo, dt.date.today().isoformat()), f)
        return 0
    jetzt, buch = _lies(a.stand), lies_buch(a.buch)
    if a.befehl == "gate":
        karte = None
        if a.leser:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import leser_bereiche
            karte = leser_bereiche.karte_fuer(a.leser)
        fall, text, grundlage, testdateien = gate(jetzt, buch, a.weg, a.ohne_buch, karte=karte)
        print("\n".join([fall, text, grundlage, *testdateien]))
    elif a.befehl == "release":
        art, grund, testdateien = release(jetzt, buch, a.voll == "voll")
        print("\n".join([art, grund, *testdateien]))
    elif a.befehl == "schritt":
        print("\n".join(schritt(jetzt, buch, a.art, a.ohne_buch)))
    else:
        return schreiben(jetzt, _lies(a.nachher), a.buch, a.art, a.summe, a.grundlage)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
