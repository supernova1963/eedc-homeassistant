#!/usr/bin/env python3
"""Weg des Commit-Gates (``scripts/commit-gate.sh``): Wächter-Weg oder ganzer Commit-Satz (Test-Index D2, Rückschnitt
Entscheid Gernot 4.12.2026).

**Regel.** Betrachtet werden alle gegen ``HEAD`` geänderten, gelöschten und neuen Dateien (``git diff --name-only HEAD`` und
``git ls-files -o --exclude-standard``).

- **Wächter-Weg** — ``ruff``, die geänderten/neuen ``test_*.py`` und die Wächter-Liste (``WAECHTER_K`` aus
  ``eedc/backend/tests/commit_satz_auswahl.py``): jede Datei liegt außerhalb von ``eedc/backend/`` (Frontend, Doku, Skripte,
  Website …) oder ist eine ``test_*.py`` unter ``eedc/backend/tests/``.
- **Ganzer Commit-Satz** (``EEDC_COMMIT_SATZ=1``, wie vor D2) — sonst, also bei: ``eedc/pytest.ini``, ``eedc/ruff.toml``,
  ``eedc/backend/requirements.lock`` · Test-Infrastruktur (``conftest.py`` und ``INFRASTRUKTUR``) · Backend-Produktcode
  (``.py`` unter ``eedc/backend/`` außer ``tests/``) · Nicht-Python-Datei unter ``eedc/backend/`` (auch Listen und Baselines
  unter ``tests/``) · eine andere ``.py`` unter ``tests/`` (Hilfsdatei, Testwelt — im Zweifel ganz) · Schalter
  ``EEDC_AUSWAHL=0``.

**Leser außerhalb des Backends** (Projekt-Hygiene Stufe 3, Teil 1, 20.12.2026): berührt der Wächter-Weg Frontend, Hilfe-Spiegel,
Doku, Skripte oder sonstige Dateien (``beleg_buch.bereich``), laufen die Test-Funktionen mit, die diesen Bereich lesen —
gerechnet zur Laufzeit aus dem Quelltext der Tests (``scripts/leser_bereiche.py``); der Grund nennt Zahl und Bereich.

**Rollen der Datei.** (a) Befehl ``entscheiden [--liste DATEI]``: Zeile 1 ``waechter`` | ``ganz``, Zeile 2 der Grund (eine
Zeile); beim Wächter-Weg schreibt ``--liste`` die Testdateien (relativ zu ``eedc/``, je Zeile eine) und die Leser (``leser:``
davor, ganze Datei oder ``datei::test``). (b) pytest-Plugin (``PYTEST_PLUGINS=commit_gate_weg``, ``PYTHONPATH=scripts``,
Liste in ``EEDC_WAECHTER_WEG_LISTE``): nimmt alles außer den Testdateien und Lesern der Liste und der Wächter-Liste aus der
Sammlung — nicht abgewählt, die Summenzeile bleibt ``N passed``. Läuft
nach den Plugins des Commit-Satzes und der Gegenproben (``trylast``); mit dem venv-Python.

Die volle Suite fährt der Nachtlauf (``scripts/suite-nachtlauf.sh``), CI und der Release (``smoke.sh``) — unverändert.
Proben: ``eedc/backend/tests/test_gate_weg_entscheid.py``.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent
EEDC = REPO / "eedc"
BACKEND = "eedc/backend/"
TESTS = "eedc/backend/tests/"
#: Dateien, deren Änderung jeden Test betrifft.
GANZ_DATEIEN = ("eedc/pytest.ini", "eedc/ruff.toml", "eedc/backend/requirements.lock")
LISTE_ENV = "EEDC_WAECHTER_WEG_LISTE"
LESER = "leser:"                                        # = leser_bereiche.PRAEFIX (das Plugin lädt nur diese Datei)


@dataclass
class Entscheid:
    weg: str                                            # "waechter" | "ganz"
    grund: str
    testdateien: set[str] = field(default_factory=set)  # relativ zu eedc/, nur vorhandene
    leser: list[str] = field(default_factory=list)      # Listenzeilen «leser:…» (scripts/leser_bereiche.py)


def geaenderte_dateien(repo: Path = REPO) -> list[str]:
    """Gegen ``HEAD`` geänderte (auch gelöschte) und neue, nicht ignorierte Dateien, relativ zum Repo."""
    def git(*args: str) -> set[str]:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
        return {z for z in r.stdout.splitlines() if z}
    return sorted(git("diff", "--name-only", "HEAD") | git("ls-files", "-o", "--exclude-standard"))


def _benennen(art: str, pfade: list[str]) -> str:
    return f"{art}: {pfade[0]}" + (f" (+{len(pfade) - 1})" if len(pfade) > 1 else "")


def _skripte():
    """``beleg_buch`` und ``leser_bereiche`` aus demselben Verzeichnis (Befehl, Plugin und Proben laden diese Datei)."""
    hier = str(Path(__file__).resolve().parent)
    if hier not in sys.path:
        sys.path.insert(0, hier)
    import beleg_buch
    import leser_bereiche
    return beleg_buch, leser_bereiche


def entscheiden(geaendert: list[str], schalter: str = "1", infrastruktur: frozenset[str] = frozenset(),
                gibt_es=lambda pfad: True, karte=None) -> Entscheid:
    """Weg für die geänderten Pfade (relativ zum Repo). ``gibt_es`` prüft, ob eine Testdatei noch da ist (gelöschte laufen
    nicht). ``karte``: Leser-Karte (``leser_bereiche.erkennen``) oder Funktion, die sie rechnet; ohne sie keine Leser."""
    if schalter.strip() == "0":
        return Entscheid("ganz", "Schalter EEDC_AUSWAHL=0")
    ganz_dateien, infra, produkt, nicht_py, hilfen, tests = [], [], [], [], [], []
    for p in geaendert:
        name = PurePosixPath(p).name
        if p in GANZ_DATEIEN:
            ganz_dateien.append(p)
        elif not p.startswith(BACKEND):
            continue
        elif p.startswith(TESTS) and (name == "conftest.py" or name in infrastruktur):
            infra.append(name)
        elif not p.endswith(".py"):
            nicht_py.append(p)
        elif not p.startswith(TESTS):
            produkt.append(p)
        elif name.startswith("test_"):
            tests.append(p)
        else:
            hilfen.append(p)
    for art, pfade in (("Datei für alle Tests geändert", ganz_dateien), ("Test-Infrastruktur geändert", infra),
                       ("Backend-Produktcode geändert", produkt), ("Nicht-Python-Datei unter backend/ geändert", nicht_py),
                       ("Hilfsdatei unter backend/tests geändert", hilfen)):
        if pfade:
            return Entscheid("ganz", _benennen(art, pfade))
    laufen = {p[len("eedc/"):] for p in tests if gibt_es(p)}
    if not tests:
        anlass = "nur Dateien außerhalb von eedc/backend/"
    elif len(tests) == len(geaendert):
        anlass = "nur Testdateien"
    else:
        anlass = "Testdateien und Dateien außerhalb von eedc/backend/"
    grund = (f"kein Backend-Produktcode, keine Test-Infrastruktur ({anlass}): {len(laufen)} geänderte/neue Testdatei(en) "
             f"+ Wächter-Liste")
    leser: list[str] = []
    if karte is not None:
        bb, lb = _skripte()
        leser, text = lb.zeilen(karte, {bb.bereich(p) for p in geaendert})
        grund += f" · {text}" if text else ""
    return Entscheid("waechter", grund, testdateien=laufen, leser=leser)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="befehl", required=True)
    e = sub.add_parser("entscheiden")
    e.add_argument("--liste")
    a = p.parse_args(argv[1:])
    sys.path.insert(0, str(EEDC))
    from backend.tests.commit_satz_auswahl import INFRASTRUKTUR

    ent = entscheiden(geaenderte_dateien(), os.environ.get("EEDC_AUSWAHL", "1"), INFRASTRUKTUR,
                      gibt_es=lambda pfad: (REPO / pfad).exists(), karte=_skripte()[1].karte_fuer(str(REPO)))
    print(ent.weg)
    print(ent.grund)
    for d in sorted(ent.testdateien):
        print(f"  Testdatei: {d}")
    if a.liste and ent.weg == "waechter":
        Path(a.liste).write_text("".join(f"{d}\n" for d in [*sorted(ent.testdateien), *ent.leser]), encoding="utf-8")
    return 0


# ── pytest-Plugin ────────────────────────────────────────────────────────────────────────────────────────────────────────
_STAND: dict = {}

try:
    import pytest
except ImportError:          # Befehl ohne venv: das Plugin wird nicht gebraucht
    pytest = None

if pytest is not None:
    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(session, config, items):  # noqa: ARG001
        pfad = os.environ.get(LISTE_ENV, "").strip()
        if not pfad:
            return
        from _pytest.mark.expression import Expression

        from backend.tests.commit_satz_auswahl import WAECHTER_K, waechter

        zeilen = [z for z in Path(pfad).read_text(encoding="utf-8").splitlines() if z]
        dateien = {z for z in zeilen if not z.startswith(LESER)}
        leser = [z[len(LESER):] for z in zeilen if z.startswith(LESER)]
        leser_ganz = {z for z in leser if "::" not in z}
        leser_je = {tuple(z.split("::", 1)) for z in leser if "::" in z}
        ausdruck = Expression.compile(WAECHTER_K)
        behalten, n_waechter, n_leser = [], 0, 0
        for it in items:
            datei = it.nodeid.split("::")[0]
            # Kein Test-Function-Item: ein Meldestein der Listen-Plugins («Verwaist») — nie still verwerfen.
            if datei in dateien or not isinstance(it, pytest.Function):
                behalten.append(it)
            elif datei in leser_ganz or (datei, getattr(it, "originalname", it.name)) in leser_je:
                n_leser += 1
                behalten.append(it)
            elif waechter(it, ausdruck):
                n_waechter += 1
                behalten.append(it)
        items[:] = behalten
        _STAND.update(gesammelt=len(behalten), dateien=len(dateien), leser=n_leser, waechter=n_waechter)
        if hasattr(config, "workeroutput"):
            config.workeroutput["commit_gate_weg"] = dict(_STAND)

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(node, error):  # noqa: ARG001
        stand = getattr(node, "workeroutput", {}).get("commit_gate_weg")
        if stand:
            _STAND.update(stand)

    def pytest_terminal_summary(terminalreporter, exitstatus, config):  # noqa: ARG001
        if _STAND:
            terminalreporter.write_line(f"Wächter-Weg: {_STAND['gesammelt']} Tests gesammelt — Testdateien "
                                        f"{_STAND['dateien']} · Leser {_STAND.get('leser', 0)} · Wächter-Liste "
                                        f"{_STAND['waechter']}")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
