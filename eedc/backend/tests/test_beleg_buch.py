"""Proben zum Beleg-Buch des Commit-Gates (``scripts/beleg_buch.py``, Projekt-Hygiene Stufe 2, 20.12.2026).

Was gilt: ein grüner Lauf trägt den Stand (Inhalt jeder Datei, je Bereich eine Prüfsumme, je Testdatei die Blob-ID) ins
Buch; das Gate fragt das Buch vor pytest — Fall 1 gleicher Stand und gleiche oder größere Art ⇒ belegt; Fall 2 Produkt und
Test-Infrastruktur gleich einem Commit-Satz/einer vollen Suite ⇒ nur seitdem geänderte Testdateien + Wächter-Liste; Fall 3
sonst. Nur Einträge vom selben Kalendertag zählen, ein roter Lauf schreibt nichts. Die Proben rechnen an einem Wegwerf-Repo
in ``tmp_path`` (git, ein paar Bytes) mit ausdrücklichem Datum — kein pytest-Lauf, keine Testwelt. Jede Probe trägt ihre
Gegenprobe im selben Test.

Schwesterdateien: test_gate_weg_entscheid.py (Weg gegen HEAD), test_commit_satz_auswahl.py (Commit-Satz);
scripts/beleg_buch.py, scripts/commit-gate.sh, scripts/smoke.sh.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_SKRIPT = Path(__file__).resolve().parents[3] / "scripts" / "beleg_buch.py"
_spec = importlib.util.spec_from_file_location("beleg_buch_probe", _SKRIPT)
B = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = B
_spec.loader.exec_module(B)

HEUTE = "2026-12-20"
GESTERN = "2026-12-19"
UM = dt.datetime(2026, 12, 20, 14, 0)
GRUEN = "12 passed in 3.40s"

_DATEIEN = {
    ".gitignore": "*.log\n",
    "eedc/backend/core/rechne.py": "X = 1\n",
    "eedc/backend/tests/conftest.py": "",
    "eedc/backend/tests/nacht_tests.txt": "# Erzeugt: 2026-12-20\n",
    "eedc/backend/tests/fixtures/sprungziele.json": "{}\n",
    "eedc/backend/tests/test_a.py": "def test_a():\n    pass\n",
    "eedc/backend/tests/test_b.py": "def test_b():\n    pass\n",
    "eedc/frontend/src/a.ts": "export const a = 1\n",
    "eedc/frontend/public/help/glossar.md": "# Glossar\n",
    "docs/GLOSSAR.md": "# Glossar\n",
    "scripts/smoke.sh": "#!/bin/bash\n",
}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=probe", "-c", "user.email=probe@example.invalid", *args],
                   check=True, capture_output=True)


def _repo(tmp_path: Path, commit: bool = True) -> Path:
    repo = tmp_path / "repo"
    for rel, inhalt in _DATEIEN.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(inhalt, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    if commit:
        _git(repo, "commit", "-q", "-m", "start")
    return repo


def _stand(repo: Path, heute: str = HEUTE) -> dict:
    return B.stand(str(repo), heute)


def _eintrag(stand: dict, art: str = "commit-satz", **mehr) -> dict:
    return {"zeit": "2026-12-20T13:00:00", "datum": stand["datum"], "wer": "bau", "art": art, "summenzeile": GRUEN,
            "stand": stand, **mehr}


def _anhaengen(repo: Path, rel: str, text: str = "#\n") -> None:
    with open(repo / rel, "a", encoding="utf-8") as f:
        f.write(text)


def test_gleicher_stand_ist_belegt_ein_byte_produktcode_nicht(tmp_path):
    repo = _repo(tmp_path)
    s = _stand(repo)
    buch = [_eintrag(s)]
    fall, text, _, dateien = B.gate(_stand(repo), buch, "ganz")
    assert (fall, dateien) == ("1", []) and text.startswith("belegt: bau, 2026-12-20 13:00, 12 passed")
    # Gegenprobe: ein Byte Produktcode
    _anhaengen(repo, "eedc/backend/core/rechne.py", " ")
    assert B.gate(_stand(repo), buch, "ganz")[0] == "3"
    # und der Schalter fragt das Buch nicht
    assert B.gate(s, buch, "ganz", ohne_buch=True)[:2] == ("3", "Buch nicht gefragt (Schalter EEDC_BUCH=0)")


def test_geaenderte_testdatei_laeuft_allein_infra_aenderung_nicht(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo))]
    _anhaengen(repo, "eedc/backend/tests/test_a.py")
    fall, _, grundlage, dateien = B.gate(_stand(repo), buch, "waechter")
    assert (fall, dateien) == ("2", ["backend/tests/test_a.py"]) and grundlage.endswith("commit-satz")
    # Gegenprobe: dazu eine Änderung an der Test-Infrastruktur ⇒ kein Treffer
    _anhaengen(repo, "eedc/backend/tests/conftest.py")
    assert B.gate(_stand(repo), buch, "ganz")[0] == "3"
    # und umgekehrt: Eintrag mit geänderter Infrastruktur, danach zurückgenommen — die Prüfsumme, nicht HEAD, trennt
    buch = [_eintrag(_stand(repo))]
    (repo / "eedc/backend/tests/conftest.py").write_text("", encoding="utf-8")
    assert B.gate(_stand(repo), buch, "ganz")[0] == "3"


def test_neue_unverfolgte_datei_zaehlt_eine_ignorierte_nicht(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo))]
    (repo / "eedc/backend/lauf.log").write_text("ignoriert\n")
    assert B.gate(_stand(repo), buch, "ganz")[0] == "1"
    # Gegenprobe: neue, nicht verfolgte Produktdatei bzw. Testdatei
    (repo / "eedc/backend/tests/test_neu.py").write_text("def test_n():\n    pass\n")
    assert B.gate(_stand(repo), buch, "waechter")[::3] == ("2", ["backend/tests/test_neu.py"])
    (repo / "eedc/backend/core/neu.py").write_text("Y = 2\n")
    assert B.gate(_stand(repo), buch, "ganz")[0] == "3"


def test_anderer_kalendertag_kein_treffer(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo, GESTERN))]
    assert B.gate(_stand(repo), buch, "ganz")[0] == "3"
    assert B.release(_stand(repo), [_eintrag(_stand(repo, GESTERN), "voll")], False)[0] == "voll"
    # Gegenprobe: derselbe Eintrag von heute
    assert B.gate(_stand(repo), [_eintrag(_stand(repo))], "ganz")[0] == "1"


def test_roter_lauf_und_geaenderter_stand_schreiben_nichts(tmp_path):
    repo = _repo(tmp_path)
    buch = str(tmp_path / "buch.jsonl")
    s = _stand(repo)
    for summe in ("1 failed, 11 passed in 3.40s", "11 passed, 1 skipped in 3.40s", "12 passed, 2 warnings in 3.40s", ""):
        assert B.schreiben(s, s, buch, "commit-satz", [summe] if summe else [], jetzt=UM) == 1
    assert B.lies_buch(buch) == []
    # Stand während des Laufs geändert (Ergänzung 3 des Auftrags)
    _anhaengen(repo, "docs/GLOSSAR.md")
    assert B.schreiben(s, _stand(repo), buch, "commit-satz", [GRUEN], jetzt=UM) == 4
    assert B.lies_buch(buch) == []
    # Gegenprobe: grün und gleicher Stand ⇒ ein Eintrag
    assert B.schreiben(s, s, buch, "commit-satz", [f"===== {GRUEN} ====="], jetzt=UM) == 0
    (e,) = B.lies_buch(buch)
    assert (e["art"], e["datum"], e["summenzeile"], e["stand"]) == ("commit-satz", HEUTE, f"===== {GRUEN} =====", s)


def test_eintrag_des_kleinen_wegs_deckt_keinen_commit_satz(tmp_path):
    repo = _repo(tmp_path)
    s = _stand(repo)
    assert B.gate(s, [_eintrag(s, "waechter")], "ganz")[0] == "3"
    # Gegenprobe: er deckt den Wächter-Weg; Commit-Satz und volle Suite decken beides
    assert B.gate(s, [_eintrag(s, "waechter")], "waechter")[0] == "1"
    for art in ("commit-satz", "voll"):
        assert B.gate(s, [_eintrag(s, art)], "ganz")[0] == "1"


def test_nur_frontend_geaendert_backend_ohne_tests_frontend_schritt_laeuft(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo))]
    _anhaengen(repo, "eedc/frontend/src/a.ts", "// x\n")
    jetzt = _stand(repo)
    # Backend: keine Testdatei, nur die Wächter-Liste (Wächter lesen Frontend-Quellen) — kein Commit-Satz
    assert B.gate(jetzt, buch, "waechter")[::3] == ("2", [])
    assert B.schritt(jetzt, buch, "frontend")[0] == "laufen"
    # Gegenprobe: Doku nicht berührt; nach grünem Frontend-Eintrag ist der Schritt belegt
    assert B.schritt(jetzt, buch, "doku") == ("unberuehrt", "nicht berührt")
    buch.append(_eintrag(jetzt, "frontend"))
    assert B.schritt(jetzt, buch, "frontend")[0] == "belegt"
    # Fixtures liest der Frontend-Schritt mit (src/lib/zielPfad.test.ts)
    _anhaengen(repo, "eedc/backend/tests/fixtures/sprungziele.json", " ")
    assert B.schritt(_stand(repo), buch, "frontend")[0] == "laufen"


def test_geaenderte_nacht_liste_kein_treffer(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo), "voll")]
    assert B.gate(_stand(repo), buch, "ganz")[0] == "1"
    _anhaengen(repo, "eedc/backend/tests/nacht_tests.txt", "backend/tests/test_a.py::test_a\n")
    jetzt = _stand(repo)
    assert B.gate(jetzt, buch, "ganz")[0] == "3"
    assert B.release(jetzt, buch, False)[0] == "voll"


def test_geaendert_gegen_head_darf_nur_schrumpfen():
    """Gleicher Inhalt, anderer HEAD (etwa nach ``git reset --soft``): eine Testdatei, die erst jetzt gegen HEAD geändert
    ist, lief beim Eintrag ohne ihre Nacht-Tests und Gegenproben — sie läuft mit."""
    s = {"datum": HEUTE, "bereiche": {b: "x" for b in B.BEREICHE}, "tests": {"backend/tests/test_a.py": "1"},
         "geaendert": []}
    jetzt = {**s, "geaendert": ["eedc/backend/tests/test_a.py", "docs/x.md"]}
    assert B.gate(jetzt, [_eintrag(s)], "ganz")[::3] == ("2", ["backend/tests/test_a.py"])
    assert B.gate({**s, "geaendert": ["eedc/backend/tests/welt.py"]}, [_eintrag(s)], "ganz")[0] == "3"
    # Gegenprobe: nach dem Commit (nichts gegen HEAD geändert) ist der Stand belegt
    assert B.gate(s, [_eintrag({**s, "geaendert": ["eedc/backend/tests/test_a.py"]})], "ganz")[0] == "1"


def test_release_liest_nur_eintraege_der_vollen_suite(tmp_path):
    repo = _repo(tmp_path)
    s = _stand(repo)
    assert B.release(s, [_eintrag(s, "commit-satz")], False)[:2] == (
        "voll", "kein grüner Eintrag «volle Suite» von heute im Beleg-Buch")
    _anhaengen(repo, "eedc/backend/tests/test_b.py")
    _anhaengen(repo, "docs/GLOSSAR.md")
    art, grund, dateien = B.release(_stand(repo), [_eintrag(s, "voll")], False)
    assert (art, dateien) == ("auswahl", ["backend/tests/test_b.py"]) and "1 geänderte/neue Testdatei(en)" in grund
    # Gegenprobe: SMOKE_VOLL=1 und geänderter Produktcode
    assert B.release(_stand(repo), [_eintrag(s, "voll")], True)[:2] == ("voll", "SMOKE_VOLL=1")
    _anhaengen(repo, "eedc/backend/core/rechne.py")
    assert B.release(_stand(repo), [_eintrag(s, "voll")], False)[0] == "voll"


def test_schnappschuss_ohne_commit_hat_den_stand_von_head(tmp_path):
    """Der Nachtlauf zählt in einem Schnappschuss mit Index, aber ohne Commit; ein verlinktes venv zählt nicht."""
    mit = _stand(_repo(tmp_path / "a"))
    ohne_repo = _repo(tmp_path / "b", commit=False)
    (ohne_repo / "eedc/backend/venv").symlink_to(tmp_path)
    ohne = _stand(ohne_repo)
    assert (ohne["bereiche"], ohne["tests"], ohne["geaendert"]) == (mit["bereiche"], mit["tests"], [])
    # Gegenprobe: eine Datei mehr im Schnappschuss ändert den Stand
    (ohne_repo / "eedc/backend/core/neu.py").write_text("Z = 3\n")
    assert _stand(ohne_repo)["bereiche"]["produkt"] != mit["bereiche"]["produkt"]


def test_jede_datei_genau_ein_bereich_und_sieben_tage(tmp_path):
    erwartet = {"eedc/backend/main.py": "produkt", "eedc/pytest.ini": "produkt", "eedc/ruff.toml": "produkt",
                "eedc/backend/requirements.lock": "produkt", "eedc/backend/tests/conftest.py": "infra",
                "eedc/backend/tests/nacht_tests.txt": "infra", "eedc/backend/tests/fixtures/x.json": "fixtures",
                "eedc/backend/tests/unter/test_x.py": "test", "eedc/frontend/src/a.ts": "frontend",
                "eedc/frontend/public/help/index.json": "hilfe", "docs/HANDBUCH_BEDIENUNG.md": "doku",
                "website/src/x.mdx": "doku", "CHANGELOG.md": "doku", "scripts/sync-help.sh": "doku",
                "scripts/commit-gate.sh": "skripte", ".github/workflows/tests.yml": "sonst", "eedc/config.yaml": "sonst"}
    assert {p: B.bereich(p) for p in erwartet} == erwartet
    assert set(erwartet.values()) == {*B.BEREICHE, "test"}
    # Einträge, deren Tag älter als sieben Tage ist, entfallen beim Schreiben
    buch = tmp_path / "buch.jsonl"
    s = {"datum": HEUTE, "bereiche": {}, "tests": {}, "geaendert": []}
    buch.write_text("".join(json.dumps(_eintrag({**s, "datum": d}) | {"datum": d}) + "\n"
                            for d in ("2026-12-12", "2026-12-13")) + "kaputt\n")
    assert B.schreiben(s, s, str(buch), "doku", ["Exit 0"], jetzt=UM) == 0
    assert [e["datum"] for e in B.lies_buch(str(buch))] == ["2026-12-13", HEUTE]


# ── Leser außerhalb des Backends in Fall 2 (Projekt-Hygiene Stufe 3, Teil 1, 20.12.2026; scripts/leser_bereiche.py) ───────
_KARTE = {"frontend": {"backend/tests/test_f.py": None}, "hilfe": {}, "doku": {"backend/tests/test_d.py": {"test_md"}},
          "skripte": {"backend/tests/test_s.py": None}, "sonst": {}}


def test_fall_zwei_frontend_seit_dem_eintrag_frontend_leser_doku_leser_nicht(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo))]
    _anhaengen(repo, "eedc/frontend/src/a.ts", "// x\n")
    fall, text, _, liste = B.gate(_stand(repo), buch, "waechter", karte=_KARTE)
    assert (fall, liste) == ("2", ["leser:backend/tests/test_f.py"])
    assert text.endswith("+ Wächter-Liste · Leser frontend: 0 Test-Funktion(en) + 1 Datei(en) ganz")
    # Gegenprobe: dazu Doku geändert ⇒ beide; nur Doku seit einem späteren Eintrag ⇒ nur die Doku-Leser
    _anhaengen(repo, "docs/GLOSSAR.md")
    assert B.gate(_stand(repo), buch, "waechter", karte=_KARTE)[3] == [
        "leser:backend/tests/test_d.py::test_md", "leser:backend/tests/test_f.py"]
    buch.append(_eintrag(_stand(repo)))
    _anhaengen(repo, "docs/GLOSSAR.md")
    assert B.gate(_stand(repo), buch, "waechter", karte=_KARTE)[3] == ["leser:backend/tests/test_d.py::test_md"]


def test_fall_zwei_skript_seit_dem_eintrag_skripte_leser_fall_eins_ohne(tmp_path):
    repo = _repo(tmp_path)
    buch = [_eintrag(_stand(repo))]
    _anhaengen(repo, "eedc/backend/tests/test_a.py")
    _anhaengen(repo, "scripts/smoke.sh")
    fall, text, _, liste = B.gate(_stand(repo), buch, "ganz", karte=_KARTE)
    assert (fall, liste) == ("2", ["backend/tests/test_a.py", "leser:backend/tests/test_s.py"]) and "Leser skripte" in text
    # Gegenprobe: gleicher Stand ⇒ Fall 1, keine Karte gerechnet; Produktcode geändert ⇒ Fall 3 ohne Leser
    def nie():
        raise AssertionError("Karte gerechnet")
    buch.append(_eintrag(_stand(repo)))
    assert B.gate(_stand(repo), buch, "ganz", karte=nie)[::3] == ("1", [])
    _anhaengen(repo, "eedc/backend/core/rechne.py")
    assert B.gate(_stand(repo), buch, "ganz", karte=nie)[::3] == ("3", [])
