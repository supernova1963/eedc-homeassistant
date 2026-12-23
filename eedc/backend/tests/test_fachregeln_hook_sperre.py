"""Hook «Fachregeln»: Pflichtlektüre mit Sperre (`scripts/fachregeln-hook.py`, Konzept «E-Mobilität abschließen»,
Entscheidung 9, 15.12.2026; gebaut in Stufe 5 am 16.12.2026).

Reine Funktions-Proben ohne Testwelt. Jede Probe baut sich eine eigene kleine Repo-Wurzel in ``tmp_path`` (eine
``docs/FACHREGELN.md`` mit einem Bereich, der unter ``### Pflichtlektüre`` ein Dokument nennt) und ruft
``verarbeite()`` direkt; der Merker liegt über ``EEDC_FACHREGELN_MERKER`` in ``tmp_path``. Die echte
``docs/FACHREGELN.md`` liest keine Probe — die Sperre wird erst scharf, wenn dort eine Pflichtlektüre steht und
``.claude/settings.json`` den Eintrag ``PreToolUse`` trägt. Eine Probe fährt das Skript per Pipe (``main``) in einer
Kopie unter ``tmp_path/scripts``.

Geprüft: Sperre vor dem Lesen · frei nach dem Lesen · Teil-Lesen zählt erst, wenn die Teile die Datei decken ·
Unter-Sitzung getrennt · nach einer Zusammenfassung (SessionStart «compact», PostCompact) wieder gesperrt · Datei
außerhalb des Bereichs frei · Bereich ohne Pflichtlektüre frei · Dokument selbst und ``FACHREGELN.md`` gesperrt, das
Anlegen der noch fehlenden Pflichtlektüre frei · Bash wird nie gesperrt · kaputte Eingabe ⇒ keine Sperre, Exit 0 ·
die Zusammenfassung einer Unter-Sitzung (``agent_id`` am Ereignis, gemessen 21.12.2026) leert «ausgegeben» nur ihres
eigenen Merkers und vergisst nur ihre eigene Pflichtlektüre (seit 23.12.2026), ohne ``agent_id`` alle Merker der Sitzung
(Gegenprobe).

Läuft nur im Source-of-Truth-Repo (im Standalone-Spiegel fehlt ``scripts/``). Schwester: ``test_fachregeln_waechter.py``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOK = REPO / "scripts" / "fachregeln-hook.py"
pytestmark = pytest.mark.skipif(not HOOK.exists(), reason="scripts/ liegt nur im Source-of-Truth-Repo")

FACHREGELN = """# Fachregeln je Bereich

## Bereich: Probe

### Karten-Zeilen

- Probe-Hub

### Pfade

- `src/probe_*.py`
- `docs/PROBE.md`

### Pflichtlektüre

- `docs/PROBE.md`

### Regeln

#### P-1 · Eine Regel

- **Regel:** Eine Probe-Regel.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** Probe
- **Gelesen an:** Probe

## Bereich: Ohne

### Karten-Zeilen

- Ohne-Hub

### Pfade

- `src/ohne_*.py`

### Regeln

#### O-1 · Eine Regel

- **Regel:** Ohne Pflichtlektüre.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** Probe
- **Gelesen an:** Probe
"""

DOKUMENT_ZEILEN = 30


def _hook_modul():
    spec = importlib.util.spec_from_file_location("fachregeln_hook_sperre", HOOK)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["fachregeln_hook_sperre"] = modul  # dataclasses suchen ihr Modul dort
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture
def welt(tmp_path, monkeypatch):
    """Kleine Repo-Wurzel mit Bereich «Probe» (Pflichtlektüre ``docs/PROBE.md``) und Bereich «Ohne»."""
    wurzel = tmp_path / "repo"
    (wurzel / "docs").mkdir(parents=True)
    (wurzel / "src").mkdir()
    (wurzel / "docs" / "FACHREGELN.md").write_text(FACHREGELN, encoding="utf-8")
    (wurzel / "docs" / "PROBE.md").write_text("".join(f"Zeile {i}\n" for i in range(1, DOKUMENT_ZEILEN + 1)),
                                              encoding="utf-8")
    for name in ("probe_rechnung.py", "ohne_rechnung.py", "fremd.py"):
        (wurzel / "src" / name).write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setenv("EEDC_FACHREGELN_MERKER", str(tmp_path / "merker"))
    hook = _hook_modul()

    def rufe(eingabe: dict) -> str | None:
        return hook.verarbeite({"cwd": str(wurzel), **eingabe}, quelle=wurzel / "docs" / "FACHREGELN.md",
                               wurzel=wurzel)

    return wurzel, rufe


def _aendern(wurzel: Path, datei: str, sitzung: str = "s1", agent: str | None = None, werkzeug: str = "Edit") -> dict:
    e = {"hook_event_name": "PreToolUse", "session_id": sitzung, "tool_name": werkzeug,
         "tool_input": {"file_path": str(wurzel / datei), "old_string": "x", "new_string": "y"}}
    if agent:
        e["agent_id"] = agent
    return e


def _lesen(wurzel: Path, sitzung: str = "s1", agent: str | None = None, start: int | None = None,
           anzahl: int | None = None, mit_antwort: bool = True) -> dict:
    ti: dict = {"file_path": str(wurzel / "docs" / "PROBE.md")}
    if start is not None:
        ti["offset"], ti["limit"] = start, anzahl
    e: dict = {"hook_event_name": "PostToolUse", "session_id": sitzung, "tool_name": "Read", "tool_input": ti}
    if mit_antwort:
        erste = start or 1
        zahl = anzahl if anzahl is not None else DOKUMENT_ZEILEN
        e["tool_response"] = {"type": "text", "file": {"filePath": ti["file_path"], "content": "…", "numLines": zahl,
                                                       "startLine": erste, "totalLines": DOKUMENT_ZEILEN}}
    if agent:
        e["agent_id"] = agent
    return e


def _gesperrt(antwort: str | None) -> bool:
    if not antwort:
        return False
    aus = json.loads(antwort)["hookSpecificOutput"]
    assert aus["hookEventName"] == "PreToolUse" and aus["permissionDecision"] == "deny"
    assert "docs/PROBE.md" in aus["permissionDecisionReason"]
    return True


def test_sperre_vor_dem_lesen_frei_danach_und_je_unter_sitzung(welt):
    wurzel, rufe = welt
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py"))), "vor dem Lesen gesperrt"
    for werkzeug in ("Write", "MultiEdit", "NotebookEdit"):
        assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", werkzeug=werkzeug))), werkzeug
    rufe(_lesen(wurzel))
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py")) is None, "nach dem Lesen frei"
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u1"))), "Unter-Sitzung hat nicht gelesen"
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", sitzung="s2"))), "andere Sitzung hat nicht gelesen"
    rufe(_lesen(wurzel, agent="u1"))
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u1")) is None


def test_teil_lesen_zaehlt_erst_wenn_die_teile_die_datei_decken(welt):
    wurzel, rufe = welt
    rufe(_lesen(wurzel, start=1, anzahl=10))
    rufe(_lesen(wurzel, start=21, anzahl=10))
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py"))), "Zeilen 11–20 fehlen"
    rufe(_lesen(wurzel, start=11, anzahl=10))
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py")) is None
    # Ohne Antwort des Werkzeugs: offset/limit und die Zeilenzahl der Datei; ohne limit zählt das Read ganz.
    rufe(_lesen(wurzel, sitzung="t1", start=1, anzahl=29, mit_antwort=False))
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", sitzung="t1"))), "Zeile 30 fehlt"
    rufe(_lesen(wurzel, sitzung="t1", start=30, anzahl=5, mit_antwort=False))
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py", sitzung="t1")) is None
    rufe(_lesen(wurzel, sitzung="t2", mit_antwort=False))
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py", sitzung="t2")) is None


def test_nach_der_zusammenfassung_wieder_gesperrt(welt):
    wurzel, rufe = welt
    for ereignis in ({"hook_event_name": "SessionStart", "source": "compact"},
                     {"hook_event_name": "PostCompact", "trigger": "auto"},
                     {"hook_event_name": "SessionStart", "source": "clear"}):
        rufe(_lesen(wurzel))
        rufe(_lesen(wurzel, agent="u1"))
        assert rufe(_aendern(wurzel, "src/probe_rechnung.py")) is None
        rufe({"session_id": "s1", **ereignis})
        assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py"))), ereignis
        assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u1"))), f"Unter-Sitzung, {ereignis}"


def test_zusammenfassung_einer_unter_sitzung_leert_nur_ihren_merker(welt):
    """Beobachtet 21.12.2026: jede Zusammenfassung einer Unter-Sitzung gab der Haupt-Sitzung den Bereich erneut."""
    wurzel, rufe = welt

    def zugriff(agent: str | None = None) -> bool:
        e = {"hook_event_name": "PostToolUse", "session_id": "s1", "tool_name": "Read",
             "tool_input": {"file_path": str(wurzel / "src" / "ohne_rechnung.py")}}
        if agent:
            e["agent_id"] = agent
        antwort = rufe(e)
        return bool(antwort) and "Fachregeln «Ohne»" in json.loads(antwort)["hookSpecificOutput"]["additionalContext"]

    assert zugriff() and zugriff("u1") and zugriff("u2"), "erster Zugriff je Merker gibt aus"
    rufe(_lesen(wurzel))  # Pflichtlektüre der Haupt-Sitzung
    rufe(_lesen(wurzel, agent="u1"))
    rufe(_lesen(wurzel, agent="u2"))
    # u1 wird zusammengefasst: SessionStart reicht nach (nur u1), PostCompact danach lässt alle Merker stehen.
    antwort = rufe({"hook_event_name": "SessionStart", "source": "compact", "session_id": "s1", "agent_id": "u1"})
    assert antwort and "Fachregeln «Ohne»" in antwort
    rufe({"hook_event_name": "PostCompact", "trigger": "auto", "session_id": "s1", "agent_id": "u1"})
    assert not zugriff() and not zugriff("u2"), "Haupt-Sitzung und u2 bekommen ihn nicht erneut"
    assert not zugriff("u1"), "u1 hat ihn eben nachgereicht bekommen"
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py")) is None, "die Lektüre der Haupt-Sitzung bleibt"
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u2")) is None, "die Lektüre von u2 bleibt"
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u1"))), "u1 liest nach ihrer Zusammenfassung erneut"
    # PostCompact von u1 ohne Nachreichung: nur u1 gibt beim nächsten Zugriff wieder aus.
    rufe({"hook_event_name": "PostCompact", "trigger": "auto", "session_id": "s1", "agent_id": "u1"})
    assert zugriff("u1") and not zugriff() and not zugriff("u2")
    rufe({"hook_event_name": "SessionStart", "source": "clear", "session_id": "s1", "agent_id": "u2"})
    assert zugriff("u2") and not zugriff() and not zugriff("u1"), "«clear» einer Unter-Sitzung nur für sie"
    # Gegenprobe: ohne agent_id ist nicht ablesbar, wessen Kontext es war — alle Merker der Sitzung werden geleert.
    rufe({"hook_event_name": "PostCompact", "trigger": "auto", "session_id": "s1"})
    assert zugriff() and zugriff("u1") and zugriff("u2")
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py"))), "ohne agent_id: auch die Haupt-Sitzung liest erneut"
    assert _gesperrt(rufe(_aendern(wurzel, "src/probe_rechnung.py", agent="u2"))), "ohne agent_id: auch u2 liest erneut"


def test_ausserhalb_ohne_pflichtlektuere_bash_und_dokument_selbst(welt):
    wurzel, rufe = welt
    assert rufe(_aendern(wurzel, "src/fremd.py")) is None, "Datei außerhalb jedes Bereichs"
    assert rufe(_aendern(wurzel, "src/ohne_rechnung.py")) is None, "Bereich ohne Pflichtlektüre"
    bash = {"hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": "Bash",
            "tool_input": {"command": f"sed -i s/x/y/ {wurzel}/src/probe_rechnung.py"}}
    assert rufe(bash) is None, "Bash sperrt der Hook nicht (Grenze)"
    assert _gesperrt(rufe(_aendern(wurzel, "docs/PROBE.md"))), "das Dokument selbst erst nach dem Lesen"
    assert _gesperrt(rufe(_aendern(wurzel, "docs/FACHREGELN.md"))), "die Fachregeln erst nach dem Lesen"
    # Das Anlegen der noch nicht vorhandenen Pflichtlektüre ist frei; eine fehlende Pflichtlektüre sperrt nichts.
    (wurzel / "docs" / "PROBE.md").unlink()
    assert rufe(_aendern(wurzel, "docs/PROBE.md", werkzeug="Write")) is None
    assert rufe(_aendern(wurzel, "src/probe_rechnung.py")) is None


def test_kaputte_eingabe_sperrt_nicht_und_pipe_gibt_die_antwort(welt, tmp_path):
    wurzel, rufe = welt
    for kaputt in ({"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": 5},
                   {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": 7}},
                   {"hook_event_name": "PreToolUse", "tool_name": "Edit"}):
        try:
            assert rufe(kaputt) is None
        except Exception:  # noqa: BLE001 — eine Ausnahme endet in main() still: auch das ist «keine Sperre»
            pass
    # Pipe: das Skript als Kopie in der kleinen Wurzel (WURZEL = Ordner über scripts/).
    (wurzel / "scripts").mkdir()
    skript = wurzel / "scripts" / "fachregeln-hook.py"
    shutil.copy(HOOK, skript)
    env = {**os.environ, "EEDC_FACHREGELN_MERKER": str(tmp_path / "merker-pipe")}

    def pipe(roh: str) -> tuple[int, str]:
        p = subprocess.run([sys.executable, str(skript)], input=roh.encode(), capture_output=True, env=env, timeout=30)
        return p.returncode, p.stdout.decode()

    rc, aus = pipe(json.dumps({"cwd": str(wurzel), **_aendern(wurzel, "src/probe_rechnung.py")}))
    assert rc == 0 and _gesperrt(aus)
    for roh in ("nix{", "[1, 2]", "", '{"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": 5}'):
        assert pipe(roh) == (0, ""), f"kaputte Eingabe {roh!r}"
    pipe(json.dumps({"cwd": str(wurzel), **_lesen(wurzel)}))
    assert pipe(json.dumps({"cwd": str(wurzel), **_aendern(wurzel, "src/probe_rechnung.py")})) == (0, "")
