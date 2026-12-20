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


# ── Leser außerhalb des Backends (Projekt-Hygiene Stufe 3, Teil 1, 20.12.2026; scripts/leser_bereiche.py) ────────────────
_KARTE = {"frontend": {"backend/tests/test_f.py": None, "backend/tests/test_m.py": {"test_liest_ts"}},
          "hilfe": {}, "doku": {"backend/tests/test_d.py": {"test_liest_md"}},
          "skripte": {"backend/tests/test_s.py": None}, "sonst": {"backend/tests/test_o.py": None}}
L = W._skripte()[1]


def test_nur_frontend_geaendert_frontend_leser_laufen_doku_leser_nicht():
    e = W.entscheiden(["eedc/frontend/src/lib/colors.ts"], "1", INFRASTRUKTUR, karte=_KARTE)
    assert (e.weg, e.testdateien) == ("waechter", set())
    assert e.leser == ["leser:backend/tests/test_f.py", "leser:backend/tests/test_m.py::test_liest_ts"]
    assert e.grund.endswith("+ Wächter-Liste · Leser frontend: 1 Test-Funktion(en) + 1 Datei(en) ganz")
    # Gegenprobe: nur Doku geändert ⇒ die Doku-Leser, keine Frontend-Leser
    e = W.entscheiden(["docs/DEVELOPMENT.md", "scripts/sync-help.sh"], "1", INFRASTRUKTUR, karte=_KARTE)
    assert e.leser == ["leser:backend/tests/test_d.py::test_liest_md"] and "Leser doku: 1 Test-Funktion(en)" in e.grund


def test_skript_geaendert_skripte_leser_laufen_nur_testdateien_rechnen_keine_karte():
    e = W.entscheiden(["scripts/commit-gate.sh", "eedc/backend/tests/test_a.py"], "1", INFRASTRUKTUR, karte=_KARTE)
    assert (e.testdateien, e.leser) == ({"backend/tests/test_a.py"}, ["leser:backend/tests/test_s.py"])
    # Gegenprobe: nur Testdateien ⇒ kein Bereich außerhalb, die Karte wird nicht gerechnet
    def nie():
        raise AssertionError("Karte gerechnet, obwohl kein Bereich außerhalb berührt ist")
    e = W.entscheiden(["eedc/backend/tests/test_a.py"], "1", INFRASTRUKTUR, karte=nie)
    assert (e.weg, e.leser) == ("waechter", []) and "Leser" not in e.grund


def test_backend_code_zieht_den_ganzen_commit_satz_ohne_leser():
    e = W.entscheiden(["eedc/frontend/src/x.ts", "eedc/backend/core/a.py"], "1", INFRASTRUKTUR, karte=_KARTE)
    assert (e.weg, e.grund, e.leser) == ("ganz", "Backend-Produktcode geändert: eedc/backend/core/a.py", [])
    # Gegenprobe: ohne Karte (Vorgabe) bleibt der Wächter-Weg wie bisher, ohne Leser
    assert _weg("eedc/frontend/src/x.ts").leser == []


def test_pfad_auf_modulebene_zaehlt_fuer_die_ganze_datei(tmp_path):
    (tmp_path / "test_modul.py").write_text(
        'from pathlib import Path\nQUELLE = Path("frontend") / "src"\n\ndef test_eins():\n    pass\n', encoding="utf-8")
    (tmp_path / "test_funktion.py").write_text(
        'def _lies():\n    return open("docs/X.md").read()\n\n\ndef test_liest():\n    assert _lies()\n\n\n'
        'def test_anders():\n    assert "kein Pfad, nur ein Satz mit docs/ und frontend" \n', encoding="utf-8")
    k = L.erkennen(str(tmp_path))
    assert k["frontend"] == {"backend/tests/test_modul.py": None}
    # Gegenprobe: ein Pfad in einer Hilfsfunktion wählt nur den Test, der sie ruft; ein Satz mit Leerraum ist kein Pfad
    assert k["doku"] == {"backend/tests/test_funktion.py": {"test_liest"}}


def test_die_dreizehn_bekannten_leser_der_stufe_zwei_sind_gewaehlt():
    k = L.erkennen(str(Path(__file__).resolve().parent))
    bekannt = {"frontend": ("community_proxy_routen_client", "daten_checker_beheben_links_wirken", "ein_sensor_je_feld_n3",
                            "feldlisten_spiegel_sonstiges", "monatsbericht", "n391_gesamtwaerme",
                            "n622_ha_monatswerte_pv_gesamtzaehler", "n753_monatsformular_temperatur",
                            "p433_2_datenquellen_betriebsart", "soll_waerme_klima_achse3_aufloesung", "themen_store",
                            "vorhalten"),
               "skripte": ("commit_satz_auswahl",)}
    fehlt = [f"{b}: test_{n}.py" for b, namen in bekannt.items() for n in namen if f"backend/tests/test_{n}.py" not in k[b]]
    assert not fehlt, fehlt
    # Gegenprobe: eine Datei ohne Pfad außerhalb des Backends ist für keinen Bereich gewählt
    assert all("backend/tests/test_263_innengeraete.py" not in k[b] for b in L.AUSSEN)
