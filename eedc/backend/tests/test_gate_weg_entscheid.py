"""Proben zum Weg des Commit-Gates (``scripts/commit_gate_weg.py``, Test-Index D2, Rückschnitt Entscheid Gernot 4.12.2026).

Was gilt: ohne Backend-Produktcode und ohne Test-Infrastruktur (nur Frontend, Doku, Skripte, einzelne ``test_*.py``) läuft der
Wächter-Weg — die geänderten/neuen Testdateien und die Wächter-Liste; jede andere Datei unter ``eedc/backend/`` sowie
``pytest.ini``, ``ruff.toml``, ``requirements.lock`` und der Schalter ``EEDC_AUSWAHL=0`` ziehen den ganzen Commit-Satz. Die
Proben rechnen an Pfadlisten — kein git, kein pytest-Lauf, keine Testwelt.

Schwesterdateien: test_commit_satz_auswahl.py (Commit-Satz, Hilfsdatei-Regel); scripts/commit_gate_weg.py,
scripts/commit-gate.sh.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from backend.tests.commit_satz_auswahl import INFRASTRUKTUR

_SKRIPT = Path(__file__).resolve().parents[3] / "scripts" / "commit_gate_weg.py"
_spec = importlib.util.spec_from_file_location("commit_gate_weg_probe", _SKRIPT)
W = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = W          # dataclass liest das Modul aus sys.modules
_spec.loader.exec_module(W)


def _weg(*pfade: str, schalter: str = "1", gibt_es=lambda p: True):
    return W.entscheiden(list(pfade), schalter, INFRASTRUKTUR, gibt_es)


def test_ohne_backend_nur_waechter_liste():
    e = _weg("eedc/frontend/src/lib/colors.ts", "docs/DEVELOPMENT.md", "scripts/smoke.sh", "website/src/x.md")
    assert (e.weg, e.testdateien) == ("waechter", set())
    assert e.grund == ("kein Backend-Produktcode, keine Test-Infrastruktur (nur Dateien außerhalb von eedc/backend/): "
                       "0 geänderte/neue Testdatei(en) + Wächter-Liste")


def test_testdateien_laufen_mit_geloeschte_nicht():
    e = _weg("eedc/backend/tests/test_a.py", "eedc/backend/tests/unter/test_b.py", "eedc/backend/tests/test_weg.py",
             gibt_es=lambda p: not p.endswith("test_weg.py"))
    assert e.weg == "waechter"
    assert e.testdateien == {"backend/tests/test_a.py", "backend/tests/unter/test_b.py"}
    assert "(nur Testdateien): 2 geänderte/neue Testdatei(en)" in e.grund
    assert "(Testdateien und Dateien außerhalb" in _weg("eedc/backend/tests/test_a.py", "docs/x.md").grund


@pytest.mark.parametrize("pfad, grund", [
    ("eedc/backend/core/berechnungen/speicher_bilanz.py", "Backend-Produktcode geändert: eedc/backend/core/"),
    ("eedc/backend/tests/conftest.py", "Test-Infrastruktur geändert: conftest.py"),
    ("eedc/backend/tests/unter/conftest.py", "Test-Infrastruktur geändert: conftest.py"),
    ("eedc/backend/tests/welt_gedaechtnis.py", "Test-Infrastruktur geändert: welt_gedaechtnis.py"),
    ("eedc/backend/tests/welt_stundenlauf.py", "Hilfsdatei unter backend/tests geändert: eedc/backend/tests/welt_stundenlauf.py"),
    ("eedc/backend/tests/nacht_tests.txt", "Nicht-Python-Datei unter backend/ geändert: eedc/backend/tests/nacht_tests.txt"),
    ("eedc/backend/services/vorlage.html", "Nicht-Python-Datei unter backend/ geändert"),
    ("eedc/backend/requirements.lock", "Datei für alle Tests geändert: eedc/backend/requirements.lock"),
    ("eedc/pytest.ini", "Datei für alle Tests geändert: eedc/pytest.ini"),
    ("eedc/ruff.toml", "Datei für alle Tests geändert: eedc/ruff.toml"),
])
def test_alles_andere_unter_backend_zieht_den_ganzen_commit_satz(pfad, grund):
    e = _weg("eedc/frontend/src/x.ts", "eedc/backend/tests/test_a.py", pfad)
    assert e.weg == "ganz" and e.grund.startswith(grund)


def test_schalter_und_mehrere_gruende():
    assert _weg("docs/x.md", schalter="0").grund == "Schalter EEDC_AUSWAHL=0"
    e = _weg("eedc/backend/a.py", "eedc/backend/b.py", "eedc/backend/tests/conftest.py")
    assert e.grund == "Test-Infrastruktur geändert: conftest.py"
    assert _weg("eedc/backend/a.py", "eedc/backend/b.py").grund == "Backend-Produktcode geändert: eedc/backend/a.py (+1)"
