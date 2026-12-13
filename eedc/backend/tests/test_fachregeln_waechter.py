"""Wächter «Fachregeln je Bereich» (`docs/FACHREGELN.md`, Hook `scripts/fachregeln-hook.py`, 13.12.2026).

Zwei Wächter in einer Datei, reine Datei-Prüfungen ohne Testwelt:

**W-a Zuordnung, Satz-Status und Hook.**
(1) Jede Zeile der Bereichs-Karte (`docs/DEVELOPMENT.md`, Abschnitt «Bereichs-Karte») steht in `FACHREGELN.md` in genau
    einem von: eigener Bereichs-Abschnitt · «Noch nicht erhoben» · «Ausdrücklich ohne Fachregeln»; kein Eintrag nennt eine
    Zeile, die es nicht gibt.
(2) «Noch nicht erhoben» darf nur schrumpfen: Baseline `fachregeln_offen_baseline.txt` (ein Name je Zeile). Ein neuer Name
    ist rot (eine neue Karten-Zeile verlangt eine Entscheidung), ein Baseline-Name, der nicht mehr in der Liste steht, auch
    (die Baseline schrumpft im selben Commit).
(3) Jedes Pfadmuster des eigenen Repos trifft mindestens eine Datei. Muster des Schwester-Repos (`eedc-community/…`)
    prüft dieser Wächter nicht — er braucht das Schwester-Repo nicht.
(4) Jeder Satz trägt genau einen Status — «gemeinsam entschieden (Datum)» oder «Vorschlag der Sitzung — gemeinsamer
    Entscheid steht aus» —, eine Regel und eine Quelle; ein gemeinsam entschiedener Satz nennt in «Entscheid» jedes Datum
    seines Status und eine Fundstelle. Die Zahl der Vorschläge ist kein Fehler und keine Baseline (Arbeitsvorrat für das
    Gespräch mit Gernot).
(5) Der Hook über stdin, Merker in ``tmp_path``: Treffer gibt den Abschnitt samt Status je Satz aus · derselbe Zugriff in
    derselben Sitzung schweigt · eine andere ``agent_id`` bekommt ihn wieder · ein fremder Pfad schweigt · Bash-Befehl,
    Trefferzeilen der Ausgabe, Worktree- und Schwester-Pfad treffen · nach einer Zusammenfassung (SessionStart «compact»,
    PostCompact) gibt er wieder aus · kaputte Eingabe: Exit 0, keine Ausgabe.

**W-b Verbotene Wendungen.** Die Wendungen jedes Bereichs werden (Groß-/Kleinschreibung egal) gesucht in `docs/**/*.md`
ohne `docs/archive/`, `docs/drafts/`, `docs/WAS-IST-NEU.md` und `FACHREGELN.md` selbst, im Backend-Produktcode
(`quellbaum.produktivbaum`, Texte, Kommentare, Docstrings) und in `eedc/frontend/src`. Der Bestand steht in
`fachregeln_wendungen_baseline.txt` (Datei · Wendung · Anzahl, Bauform `rechenstellen_baseline.txt`): mehr als dort ist
rot, weniger auch (ein verwaister Eintrag — die Baseline schrumpft im selben Commit). Geräumt wird im Vorhaben
«Heim-Felder am E-Auto», nicht hier. Neu schreiben (nur nach Räumung)::

    cd eedc && backend/venv/bin/python -m backend.tests.test_fachregeln_waechter --baseline

Läuft nur im Source-of-Truth-Repo; im Standalone-Spiegel `eedc` fehlen `docs/` und `scripts/` (dort überspringt die Datei
sich selbst, Muster `test_groessen_uebersicht.py`). Schwesterdateien: `test_dezentrale_rechenstellen.py` (Bauform der
Baseline) · `test_groessen_uebersicht.py` (Wächter über `docs/`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parents[2]
DOCS = REPO / "docs"
FACHREGELN = DOCS / "FACHREGELN.md"
DEVELOPMENT = DOCS / "DEVELOPMENT.md"
HOOK = REPO / "scripts" / "fachregeln-hook.py"
OFFEN_BASELINE = TESTS / "fachregeln_offen_baseline.txt"
WENDUNGEN_BASELINE = TESTS / "fachregeln_wendungen_baseline.txt"
BEFEHL = "cd eedc && backend/venv/bin/python -m backend.tests.test_fachregeln_waechter --baseline"

_IM_SOT = FACHREGELN.exists() and HOOK.exists() and DEVELOPMENT.exists()
pytestmark = pytest.mark.skipif(not _IM_SOT, reason="docs/ und scripts/ liegen nur im Source-of-Truth-Repo")

_DATUM = r"\d{1,2}\.\d{1,2}\.\d{4}"
_NIE_ORDNER = {"node_modules", "venv", "__pycache__", "dist", ".git"}


def _hook_modul():
    spec = importlib.util.spec_from_file_location("fachregeln_hook", HOOK)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["fachregeln_hook"] = modul
    spec.loader.exec_module(modul)
    return modul


def _fachregeln():
    hook = _hook_modul()
    return hook, hook.lies_fachregeln(FACHREGELN.read_text(encoding="utf-8"))


def karten_zeilen(text: str) -> list[str]:
    """Kurznamen der Bereichs-Karte: erste Spalte bis vor « (» bzw. «: »."""
    abschnitt = text.split("\n## Bereichs-Karte", 1)[1].split("\n### ", 1)[0]
    namen = []
    for zeile in abschnitt.splitlines():
        if not zeile.startswith("| ") or zeile.startswith("| ---") or zeile.startswith("| Bereich |"):
            continue
        zelle = zeile.split("|")[1].strip()
        namen.append(re.split(r" \(|: ", zelle, maxsplit=1)[0].strip())
    return namen


# ── W-a ─────────────────────────────────────────────────────────────────────────────────────────────


def test_waechter_jede_kartenzeile_genau_einmal_zugeordnet():
    _hook, fr = _fachregeln()
    karte = karten_zeilen(DEVELOPMENT.read_text(encoding="utf-8"))
    assert len(karte) >= 30, f"Bereichs-Karte nicht gelesen ({len(karte)} Zeilen)"
    assert len(set(karte)) == len(karte), f"Kurznamen der Karte nicht eindeutig: {Counter(karte).most_common(3)}"
    eintraege = [(n, f"Bereich «{b.name}»") for b in fr.bereiche for n in b.karten]
    eintraege += [(n, "«Noch nicht erhoben»") for n in fr.noch_nicht_erhoben]
    eintraege += [(n, "«Ausdrücklich ohne Fachregeln»") for n in fr.ohne_fachregeln]
    orte: dict[str, list[str]] = {}
    for name, ort in eintraege:
        orte.setdefault(name, []).append(ort)
    fehlt = [n for n in karte if n not in orte]
    doppelt = {n: o for n, o in orte.items() if len(o) > 1}
    fremd = [n for n in orte if n not in karte]
    assert not fehlt, f"Karten-Zeilen ohne Ort in FACHREGELN.md: {fehlt}"
    assert not doppelt, f"Karten-Zeilen an mehr als einem Ort: {doppelt}"
    assert not fremd, f"FACHREGELN.md nennt Zeilen, die die Karte nicht hat: {fremd}"
    assert fr.bereiche, "kein Bereichs-Abschnitt gelesen"
    for b in fr.bereiche:
        assert b.karten and b.pfade and b.regeln, f"Bereich «{b.name}»: Karten-Zeilen, Pfade und Regeln nötig"


def test_waechter_noch_nicht_erhoben_schrumpft_nur():
    _hook, fr = _fachregeln()
    baseline = [z.strip() for z in OFFEN_BASELINE.read_text(encoding="utf-8").splitlines()
                if z.strip() and not z.startswith("#")]
    liste = fr.noch_nicht_erhoben
    assert len(set(liste)) == len(liste), "«Noch nicht erhoben» nennt eine Zeile doppelt"
    neu = sorted(set(liste) - set(baseline))
    verwaist = sorted(set(baseline) - set(liste))
    assert not neu, f"«Noch nicht erhoben» ist gewachsen — eine Karten-Zeile braucht einen Abschnitt: {neu}"
    assert not verwaist, f"Baseline schrumpft im selben Commit, streichen in {OFFEN_BASELINE.name}: {verwaist}"


def _statischer_anfang(muster: str) -> Path:
    teile = []
    for teil in muster.split("/"):
        if any(c in teil for c in "*?["):
            break
        teile.append(teil)
    return REPO.joinpath(*teile) if teile else REPO


def test_waechter_pfadmuster_treffen_dateien():
    hook, fr = _fachregeln()
    leer = []
    for b in fr.bereiche:
        for muster in b.pfade:
            if muster.startswith(f"{hook.SCHWESTER}/"):
                continue
            regex = hook.muster_regex(muster)
            start = _statischer_anfang(muster)
            if start.is_file():
                if not regex.match(start.relative_to(REPO).as_posix()):
                    leer.append((b.name, muster))
                continue
            if not start.is_dir():
                start = start.parent
            getroffen = False
            for wurzel, ordner, dateien in os.walk(start):
                ordner[:] = [o for o in ordner if o not in _NIE_ORDNER]
                rel = Path(wurzel).relative_to(REPO).as_posix()
                if any(regex.match(f"{rel}/{d}") for d in dateien):
                    getroffen = True
                    break
            if not getroffen:
                leer.append((b.name, muster))
    assert not leer, f"Pfadmuster ohne Datei: {leer}"


def test_waechter_jeder_satz_hat_status_regel_und_quelle():
    hook, fr = _fachregeln()
    fehler = []
    kennungen = Counter()
    for b in fr.bereiche:
        for r in b.regeln:
            name = f"{b.name} {r.kennung}"
            kennungen[r.kennung] += 1
            if not re.fullmatch(r"[A-Z]+-\d+[a-z]?", r.kennung) or not r.titel:
                fehler.append(f"{name}: Überschrift «#### <Kennung> · <Titel>» erwartet")
            if r.doppelte_felder:
                fehler.append(f"{name}: Zeile doppelt: {r.doppelte_felder}")
            status = r.felder.get("Status", "")
            gemeinsam = hook.STATUS_GEMEINSAM.match(status)
            if not gemeinsam and status != hook.STATUS_VORSCHLAG:
                fehler.append(f"{name}: Status muss «gemeinsam entschieden (Datum)» oder «{hook.STATUS_VORSCHLAG}» sein, "
                              f"ist «{status}»")
            for feld in ("Regel", "Quelle", "Gelesen an"):
                if not r.felder.get(feld):
                    fehler.append(f"{name}: Zeile «{feld}» fehlt oder ist leer")
            if r.felder.get("Stand", "entschieden, noch nicht gebaut") != "entschieden, noch nicht gebaut":
                fehler.append(f"{name}: «Stand» kennt nur «entschieden, noch nicht gebaut»")
            entscheid = r.felder.get("Entscheid", "")
            if gemeinsam:
                daten = re.findall(_DATUM, status)
                fehlende = [d for d in daten if d not in entscheid]
                if not entscheid or fehlende:
                    fehler.append(f"{name}: «Entscheid» muss jedes Datum des Status nennen, fehlt: {fehlende or daten}")
                if not re.search(r"`[^`]+`|STAND\.md|Issue #\d+", entscheid):
                    fehler.append(f"{name}: «Entscheid» ohne Fundstelle (Datei in Backticks, STAND.md oder Issue #)")
            elif entscheid:
                fehler.append(f"{name}: ein Vorschlag trägt keine Zeile «Entscheid»")
    doppelt = [k for k, n in kennungen.items() if n > 1]
    assert not doppelt, f"Kennungen doppelt: {doppelt}"
    assert not fehler, "\n".join(fehler)


# ── W-a (5): der Hook ───────────────────────────────────────────────────────────────────────────────


def _hook(eingabe, merker: Path, roh: str | None = None) -> tuple[int, str]:
    lauf = subprocess.run(
        [sys.executable, str(HOOK)], input=(roh if roh is not None else json.dumps(eingabe)).encode(),
        capture_output=True, timeout=30, env={**os.environ, "EEDC_FACHREGELN_MERKER": str(merker)},
    )
    return lauf.returncode, lauf.stdout.decode()


def _kontext(ausgabe: str) -> str:
    return json.loads(ausgabe)["hookSpecificOutput"]["additionalContext"] if ausgabe else ""


def test_waechter_hook_gibt_einmal_je_sitzung_aus_und_nach_zusammenfassung_wieder(tmp_path):
    hook, fr = _fachregeln()
    emob = next(b for b in fr.bereiche if b.name == "E-Mobilität")
    datei = str(REPO / "eedc/backend/services/emob_kontext.py")
    lesen = {"hook_event_name": "PostToolUse", "session_id": "s1", "cwd": str(REPO),
             "tool_name": "Read", "tool_input": {"file_path": datei}}

    rc, aus = _hook(lesen, tmp_path)
    text = _kontext(aus)
    assert rc == 0 and "Fachregeln «E-Mobilität»" in text
    for r in emob.regeln:  # Status je Satz kommt mit (Nachtrag Gernot 13.12.2026)
        assert f"{r.kennung} · {r.titel} — {r.felder['Status']}" in text, r.kennung
    assert "Fachregeln «Wärme/Klima»" not in text

    assert _hook(lesen, tmp_path) == (0, ""), "zweiter Zugriff derselben Sitzung muss schweigen"
    assert "E-Mobilität" in _kontext(_hook({**lesen, "agent_id": "unter-1"}, tmp_path)[1]), "Unter-Sitzung bekommt ihn"

    fremd = {**lesen, "session_id": "s2", "tool_input": {"file_path": str(REPO / "eedc/backend/main.py")}}
    assert _hook(fremd, tmp_path) == (0, ""), "fremder Pfad muss schweigen"

    # Zusammenfassung: SessionStart «compact» reicht nach, PostCompact danach lässt den Merker stehen.
    rc, aus = _hook({"hook_event_name": "SessionStart", "source": "compact", "session_id": "s1"}, tmp_path)
    assert rc == 0 and "Fachregeln «E-Mobilität»" in _kontext(aus)
    assert _hook({"hook_event_name": "PostCompact", "session_id": "s1", "trigger": "auto"}, tmp_path) == (0, "")
    assert _hook(lesen, tmp_path) == (0, ""), "nach dem Nachreichen kein zweites Mal"
    assert "E-Mobilität" in _kontext(_hook({**lesen, "agent_id": "unter-1"}, tmp_path)[1]), \
        "die Unter-Sitzung derselben Sitzung bekommt ihn nach der Zusammenfassung wieder"
    # PostCompact ohne SessionStart: der nächste Zugriff gibt wieder aus.
    assert _hook({"hook_event_name": "PostCompact", "session_id": "s1", "trigger": "auto"}, tmp_path) == (0, "")
    assert "E-Mobilität" in _kontext(_hook(lesen, tmp_path)[1])


def test_waechter_hook_trifft_bash_ausgabe_worktree_schwester_und_bleibt_still_bei_fehlern(tmp_path):
    def trifft(eingabe) -> str:
        rc, aus = _hook({"hook_event_name": "PostToolUse", "cwd": str(REPO), **eingabe}, tmp_path)
        assert rc == 0
        return _kontext(aus)

    bash = trifft({"session_id": "b1", "tool_name": "Bash",
                   "tool_input": {"command": "cd eedc/backend && sed -n 1,20p core/berechnungen/waermepumpe_kennzahl.py"}})
    assert "Fachregeln «Wärme/Klima»" in bash and "E-Mobilität" not in bash
    ausgabe = trifft({"session_id": "b2", "tool_name": "Bash", "cwd": str(REPO / "eedc/backend"),
                      "tool_input": {"command": "grep -rn Heim services/"},
                      "tool_response": {"stdout": "services/emob_kontext.py:12:    Heim\nservices/scheduler.py:3: x"}})
    assert "Fachregeln «E-Mobilität»" in ausgabe
    worktree = trifft({"session_id": "b3", "tool_name": "Edit", "tool_input": {
        "file_path": str(REPO / ".claude/worktrees/probe/eedc/backend/services/wp_wirtschaftlichkeit.py")}})
    assert "Fachregeln «Wärme/Klima»" in worktree
    schwester = trifft({"session_id": "b4", "tool_name": "Grep", "tool_input": {
        "pattern": "x", "path": "/irgendwo/eedc-community/backend/dz"}})
    assert "Fachregeln «E-Mobilität»" in schwester
    glob = trifft({"session_id": "b5", "tool_name": "Glob", "tool_input": {
        "pattern": "eedc/backend/services/emob_*.py", "path": str(REPO)}})
    assert "Fachregeln «E-Mobilität»" in glob
    assert trifft({"session_id": "b6", "tool_name": "Bash", "tool_input": {"command": "git status --short"}}) == ""

    for roh in ("nix{", "[1, 2]", "", '{"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": 5}'):
        assert _hook(None, tmp_path, roh=roh) == (0, ""), f"kaputte Eingabe {roh!r}"


# ── W-b ─────────────────────────────────────────────────────────────────────────────────────────────


def _zaehle(text: str, wendungen: list[str]) -> Counter:
    klein = text.lower()
    return Counter({w: klein.count(w.lower()) for w in wendungen if w.lower() in klein})


def wendungen_bestand(wendungen: list[str]) -> Counter:
    """``Counter[(pfad relativ zur Repo-Wurzel, wendung)]`` über Doku, Backend-Produktcode und Frontend."""
    from backend.tests.quellbaum import produktivbaum

    bestand: Counter = Counter()

    def nimm(rel: str, text: str) -> None:
        for w, n in _zaehle(text, wendungen).items():
            bestand[(rel, w)] += n

    for pfad in sorted(DOCS.rglob("*.md")):
        rel = pfad.relative_to(REPO).as_posix()
        if rel.startswith(("docs/archive/", "docs/drafts/")) or rel in ("docs/WAS-IST-NEU.md", "docs/FACHREGELN.md"):
            continue
        nimm(rel, pfad.read_text(encoding="utf-8", errors="ignore"))
    for datei in produktivbaum():
        nimm(f"eedc/backend/{datei.rel}", datei.quelle)
    src = REPO / "eedc" / "frontend" / "src"
    for pfad in sorted(p for p in src.rglob("*") if p.suffix in (".ts", ".tsx") and p.is_file()):
        nimm(pfad.relative_to(REPO).as_posix(), pfad.read_text(encoding="utf-8", errors="ignore"))
    return bestand


def baseline_lesen() -> Counter:
    stand: Counter = Counter()
    for zeile in WENDUNGEN_BASELINE.read_text(encoding="utf-8").splitlines():
        if not zeile.strip() or zeile.startswith("#"):
            continue
        pfad, wendung, anzahl = zeile.split("\t")
        stand[(pfad, wendung)] = int(anzahl)
    return stand


def _alle_wendungen() -> list[str]:
    _hook, fr = _fachregeln()
    return [w for b in fr.bereiche for w in b.wendungen]


def test_waechter_verbotene_wendungen_nur_schrumpfen():
    wendungen = _alle_wendungen()
    assert wendungen, "keine verbotene Wendung gelesen"
    # Gegenprobe des Zählers: groß/klein egal, nicht überlappende Wendungen getrennt.
    assert _zaehle("Das Auto misst. ZÄHLER AM AUTO, Zähler am E-Auto", wendungen) == Counter(
        {"das Auto misst": 1, "Zähler am Auto": 1, "Zähler am E-Auto": 1})
    ist = wendungen_bestand(wendungen)
    soll = baseline_lesen()
    neu = sorted(f"{p}\t{w}\t{n} (Baseline {soll.get((p, w), 0)})" for (p, w), n in ist.items() if n > soll.get((p, w), 0))
    weniger = sorted(f"{p}\t{w}\t{ist.get((p, w), 0)} (Baseline {s})" for (p, w), s in soll.items()
                     if ist.get((p, w), 0) < s)
    assert not neu, "Verbotene Wendung neu (FACHREGELN.md, «Verbotene Wendungen»):\n  " + "\n  ".join(neu)
    assert not weniger, f"Baseline schrumpft im selben Commit (`{BEFEHL}`):\n  " + "\n  ".join(weniger)


def _baseline_schreiben() -> None:
    ist = wendungen_bestand(_alle_wendungen())
    kopf = ("# Verbotene Wendungen der Fachregeln (docs/FACHREGELN.md) im Bestand — darf nur schrumpfen.\n"
            f"# Neu schreiben: {BEFEHL}\n# Format: pfad<TAB>wendung<TAB>anzahl\n")
    zeilen = [f"{p}\t{w}\t{n}" for (p, w), n in sorted(ist.items())]
    WENDUNGEN_BASELINE.write_text(kopf + "\n".join(zeilen) + "\n", encoding="utf-8")
    print(f"{len(zeilen)} Zeilen, {sum(ist.values())} Treffer → {WENDUNGEN_BASELINE}")


if __name__ == "__main__":
    if "--baseline" in sys.argv:
        _baseline_schreiben()
