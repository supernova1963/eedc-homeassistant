#!/usr/bin/env python3
"""Suite-Beleg je Code-Stand für scripts/smoke.sh (Test-Index Stufe 2, Teil D1, 1.12.2026).

Nach einer grünen vollen Backend-Suite (Summenzeile ``N passed in …`` und sonst nichts) legt ``smoke.sh`` außerhalb des Repos
einen Beleg ab (Vorgabe ``~/.cache/eedc/suite-beleg.json``, umlenkbar mit ``EEDC_SUITE_BELEG``): Datum, Summenzeile, Prüfsumme
über den **Produkt-Stand** (alle Dateien unter ``eedc/backend/`` außer ``backend/tests/``, dazu ``eedc/ruff.toml`` und
``eedc/pytest.ini``; ``requirements.lock`` liegt unter ``backend/``), Prüfsumme über die **Test-Infrastruktur** (alles unter
``backend/tests/``, das keine ``test_*.py`` ist) und je ``test_*.py`` eine Prüfsumme. Gezählt werden die Dateien, die git
verfolgt, und die neuen, noch nicht verfolgten (``git ls-files -co --exclude-standard``) — sonst sähe der Beleg eine neue
Testdatei nicht.

Beim nächsten Lauf gilt: Produkt-Stand **und** Test-Infrastruktur gleich **und** Beleg vom selben Kalendertag ⇒ nur die
geänderten und neuen ``test_*.py`` plus die feste Wächter-Liste; sonst die volle Suite. Der Kalendertag ist Absicht: am 1.12.2026
wurde ein Test allein durch den Monatswechsel rot. Der Beleg nennt unter ``gegenproben``, ob die Gegenproben dabei waren
(``mit``/``ohne``); er gilt für die volle Suite ohne sie.

Befehle (stdlib, ohne venv):
  suite_beleg.py stand <repo> <stand.json>                     Prüfsummen jetzt (vor dem Lauf) festhalten
  suite_beleg.py entscheiden <stand.json> <beleg.json> [voll]  Zeile 1: ``voll`` | ``auswahl``; Zeile 2: Grund;
                                                               weitere Zeilen: Testdateien (relativ zu ``eedc/``)
  suite_beleg.py schreiben <stand.json> <beleg.json> <summenzeile>   Beleg schreiben (nur bei ``N passed in …``)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys

TESTS = "eedc/backend/tests/"
ZUSATZ = ("eedc/ruff.toml", "eedc/pytest.ini")
_TESTDATEI = re.compile(r"^eedc/backend/tests/(?:.*/)?test_[^/]*\.py$")
#: Summenzeile wie Gernots Regel (24.10.2026): «N passed» und sonst nichts.
GRUEN = re.compile(r"^=*\s*(\d+) passed in [0-9.]+s( \([0-9:]+\))?\s*=*$")


def _sha(pfad: str) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _dateien(repo: str) -> list[str]:
    aus = subprocess.run(["git", "-C", repo, "ls-files", "-co", "--exclude-standard", "--", "eedc/backend", *ZUSATZ],
                         capture_output=True, text=True, check=True).stdout
    return sorted({z for z in aus.splitlines() if z and os.path.isfile(os.path.join(repo, z))})


def stand(repo: str) -> dict:
    produkt, infra, tests = hashlib.sha256(), hashlib.sha256(), {}
    for rel in _dateien(repo):
        s = _sha(os.path.join(repo, rel))
        if _TESTDATEI.match(rel):
            tests[rel[len("eedc/"):]] = s
        elif rel.startswith(TESTS):
            infra.update(f"{rel}\0{s}\n".encode())
        else:
            produkt.update(f"{rel}\0{s}\n".encode())
    # Nachtlauf am Schnappschuss (git archive HEAD): der Schnappschuss nennt den HEAD, für den der Beleg spricht.
    kopf = os.environ.get("EEDC_SUITE_HEAD") or subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                                                                text=True).stdout.strip()
    return {"head": kopf, "produkt": produkt.hexdigest(), "infra": infra.hexdigest(), "tests": tests}


def _lies(pfad: str) -> dict | None:
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def entscheiden(jetzt: dict, beleg: dict | None, voll: bool, heute: str) -> tuple[str, str, list[str]]:
    if voll:
        return "voll", "SMOKE_VOLL=1", []
    if not beleg:
        return "voll", "kein Suite-Beleg", []
    if beleg.get("datum") != heute:
        return "voll", f"Beleg vom {beleg.get('datum')}, nicht von heute", []
    if beleg.get("produkt") != jetzt["produkt"]:
        return "voll", "Produkt-Stand seit dem Beleg geändert", []
    if beleg.get("infra") != jetzt["infra"]:
        return "voll", "Test-Infrastruktur (conftest, Hilfsmodule, Baselines, Daten) seit dem Beleg geändert", []
    alt = beleg.get("tests") or {}
    auswahl = sorted(p for p, s in jetzt["tests"].items() if alt.get(p) != s)
    grund = (f"Beleg von heute ({beleg.get('summenzeile')}), Produkt und Test-Infrastruktur gleich: "
             f"{len(auswahl)} geänderte/neue Testdatei(en) + Wächter-Liste")
    return "auswahl", grund, auswahl


def gegenproben() -> str:
    """``mit`` / ``ohne``: liefen die Gegenproben (``EEDC_GEGENPROBEN=1``)? Der Beleg gilt für die volle Suite ohne Gegenproben
    (Entscheid Gernot 2.12.2026: sie laufen bei GitHub-Release, sonntags im Nachtlauf und in geänderten Testdateien)."""
    return "mit" if os.environ.get("EEDC_GEGENPROBEN", "").strip() == "1" else "ohne"


def schreiben(jetzt: dict, pfad: str, summe: str, heute: str) -> bool:
    if not GRUEN.match(summe.strip()):
        return False
    os.makedirs(os.path.dirname(os.path.abspath(pfad)), exist_ok=True)
    beleg = {"datum": heute, "geschrieben": dt.datetime.now().isoformat(timespec="seconds"), "summenzeile": summe.strip(),
             "gegenproben": gegenproben(), **jetzt}
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(beleg, f, indent=1, sort_keys=True)
    os.replace(tmp, pfad)
    return True


def main(argv: list[str]) -> int:
    heute = dt.date.today().isoformat()
    befehl = argv[1] if len(argv) > 1 else ""
    if befehl == "stand" and len(argv) == 4:
        with open(argv[3], "w", encoding="utf-8") as f:
            json.dump(stand(argv[2]), f)
        return 0
    if befehl == "entscheiden" and len(argv) in (4, 5):
        art, grund, dateien = entscheiden(_lies(argv[2]), _lies(argv[3]), len(argv) == 5 and argv[4] == "voll", heute)
        print("\n".join([art, grund, *dateien]))
        return 0
    if befehl == "schreiben" and len(argv) == 5:
        return 0 if schreiben(_lies(argv[2]), argv[3], argv[4], heute) else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
