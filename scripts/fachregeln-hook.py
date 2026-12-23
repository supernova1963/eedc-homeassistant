#!/usr/bin/env python3
"""Hook «Fachregeln je Bereich» — gibt einer Sitzung die Fachregeln des Bereichs, dessen Datei sie anfasst.

Eingetragen in ``.claude/settings.json`` des Repos (Ereignisse ``PostToolUse``, ``PostCompact``, ``SessionStart``; die
Sperre ``PreToolUse`` erst, wenn ihr Eintrag dort steht).
**Einzige Quelle** der Regeln und der Pfadmuster ist ``docs/FACHREGELN.md`` — dieses Skript führt keine eigene Liste.

Verhalten
---------
* ``PostToolUse`` (Read, Edit, Write, MultiEdit, NotebookEdit, Grep, Glob, Bash): aus den Pfad-Argumenten des Werkzeugs,
  aus dem Befehlstext von Bash und aus Trefferzeilen im Grep-/grep-Stil der Ausgabe («pfad:zeile:…») werden Pfade gelesen
  und gegen die Pfadmuster der Bereiche gehalten. Für jeden getroffenen Bereich, der in dieser Sitzung bzw. Unter-Sitzung
  noch nicht ausgegeben wurde, kommt sein Abschnitt (je Regel Kennung, Titel, Status, Stand und der Regeltext wörtlich;
  dazu die verbotenen Wendungen) als ``additionalContext`` in die Sitzung. «Entscheid» und «Quelle» je Regel stehen nur
  in ``docs/FACHREGELN.md`` — der Kopf der Ausgabe verweist dorthin (seit 23.12.2026: Ausgabe 28 statt 45 KB über alle
  Bereiche).
* ``SessionStart`` mit ``source`` ``compact`` (das Gespräch wurde zusammengefasst): gibt die Abschnitte aller Bereiche,
  die diese Sitzung schon gesehen hat, sofort wieder aus. ``source`` ``clear``: leert «ausgegeben» (der Kontext ist weg).
* ``PostCompact`` (kommt laut Messung vom 13.12.2026 nach SessionStart «compact»): leert «ausgegeben» des eigenen Merkers
  nur, wenn SessionStart ihn nicht eben nachgereicht hat — der nächste Zugriff gibt dann wieder aus. So geht der
  Abschnitt nach einer Zusammenfassung nie verloren, auch wenn eines der beiden Ereignisse fehlt.
  Gemessen (``claude -p``, manuelles ``/compact``): beide Ereignisse feuern, ohne ``agent_id``, und der Text beider kam
  in der fortgesetzten Sitzung an.
* **Wessen Kontext zusammengefasst wurde** (gemessen 21.12.2026 an Merkern und Mitschriften, Claude Code 2.1.348): die
  Zusammenfassung einer Unter-Sitzung trägt ihre ``agent_id`` an beiden Ereignissen (42 von 42 Unter-Sitzungen mit
  Nachreichung hatten danach «nachgereicht» zurückgesetzt — das tut nur ``PostCompact`` am eigenen Merker). Trägt ein
  Ereignis eine ``agent_id``, betrifft es nur den Merker dieser Unter-Sitzung; die Haupt-Sitzung und die übrigen
  Unter-Sitzungen bleiben stehen (vorher gab die Haupt-Sitzung danach jeden Bereich erneut aus: 25 Wiederholungen vom
  13. bis 21.12.2026, alle nach der Zusammenfassung einer Unter-Sitzung). Ohne ``agent_id`` ist nicht sicher zu
  erkennen, wessen Kontext es war (ältere Fassungen senden sie an keinem der beiden Ereignisse): dann werden wie bisher
  «ausgegeben» aller übrigen Merker der Sitzung geleert — das kostet höchstens eine Wiederholung, nie den Abschnitt.

Pflichtlektüre mit Sperre (Konzept «E-Mobilität abschließen», Entscheidung 9, 15.12.2026)
--------------------------------------------------------------------------------------------
* Ein Bereich kann unter ``### Pflichtlektüre`` Dokumente nennen (Pfad in Backticks, relativ zur Repo-Wurzel).
* ``PostToolUse`` mit ``Read`` auf ein solches Dokument merkt sich die gelesenen Zeilen. Gelesen ist es, wenn die Zeilen
  die Datei decken. Die Deckung kommt aus der Antwort des Werkzeugs (``tool_response.file``: ``startLine``,
  ``numLines``, ``totalLines`` — gemessen an den Mitschriften von Claude Code, 16.12.2026); fehlt sie, aus
  ``tool_input`` (``offset``, ``limit``) und der Zeilenzahl der Datei; ist auch das nicht ablesbar (kein ``limit``),
  zählt das ``Read`` als ganz gelesen.
* ``PreToolUse`` (Edit, Write, MultiEdit, NotebookEdit): trifft der Pfad ein Pfadmuster oder die Pflichtlektüre eines
  Bereichs mit Pflichtlektüre — oder ist er ``docs/FACHREGELN.md`` selbst (dann zählen die Pflichtlektüren aller
  Bereiche) —, und hat diese Sitzung bzw. Unter-Sitzung eine dieser Lektüren noch nicht ganz gelesen, antwortet der
  Hook mit ``permissionDecision: "deny"`` und nennt im Grund, was zu lesen ist. Frei bleiben: das Anlegen
  (``Write``) einer noch nicht vorhandenen Pflichtlektüre; eine Pflichtlektüre, die es nicht gibt, sperrt nichts.
* Nach einer Zusammenfassung (``SessionStart`` «compact» oder «clear», ``PostCompact``) gilt jede Lektüre aller Merker der
  Sitzung als nicht gelesen. Trägt das Ereignis eine ``agent_id`` (Zusammenfassung einer Unter-Sitzung), gilt das seit
  23.12.2026 nur für den Merker dieser Unter-Sitzung — wie bei «ausgegeben»; vorher musste die Haupt-Sitzung nach jeder
  Zusammenfassung einer Unter-Sitzung ihre Pflichtlektüre erneut lesen.
* **Grenze:** gesperrt werden nur die Datei-Werkzeuge. Eine Änderung über ``Bash`` (``sed -i``, Skripte, ``git``) sperrt
  der Hook nicht, ebenso wenig einen Vorschlag im Gespräch.
* Ein Fehler endet auch hier still mit Exit 0 und **ohne** Sperre.

Merker je Sitzung und Unter-Sitzung (``session_id`` + ``agent_id``) unter ``~/.cache/eedc/fachregeln-hook/``
(überschreibbar mit ``EEDC_FACHREGELN_MERKER``, z. B. in Tests); Merker älter als sieben Tage werden höchstens einmal am Tag
entfernt. Jeder Fehler endet still mit Exit 0 und ohne Ausgabe — ein Hook hält eine Sitzung nie auf, außer mit der
Sperre oben. Nur
Standardbibliothek, kein Netz; geschrieben wird nur im Merker-Ordner.

Wächter: ``eedc/backend/tests/test_fachregeln_waechter.py`` (liest Datei und Muster über die Funktionen dieses Skripts);
Proben der Sperre: ``eedc/backend/tests/test_fachregeln_hook_sperre.py``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
QUELLE = WURZEL / "docs" / "FACHREGELN.md"
SCHWESTER = "eedc-community"
MERKER_ALTER_S = 7 * 24 * 3600
AUFRAEUMEN_ALLE_S = 24 * 3600
NACHREICHUNG_GILT_S = 300  # so lange nach SessionStart «compact» gilt der Abschnitt als nachgereicht
AUSGABE_MAX_ZEICHEN = 200_000  # so viel der Werkzeug-Ausgabe wird nach Trefferzeilen durchsucht

STATUS_GEMEINSAM = re.compile(r"^gemeinsam entschieden \((\d{1,2}\.\d{1,2}\.\d{4})(?: · \d{1,2}\.\d{1,2}\.\d{4})*\)$")
STATUS_VORSCHLAG = "Vorschlag der Sitzung — gemeinsamer Entscheid steht aus"


# ── Datei lesen ─────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Regel:
    kennung: str
    titel: str
    felder: dict[str, str] = field(default_factory=dict)
    doppelte_felder: list[str] = field(default_factory=list)


@dataclass
class Bereich:
    name: str
    karten: list[str] = field(default_factory=list)
    pfade: list[str] = field(default_factory=list)
    regeln: list[Regel] = field(default_factory=list)
    wendungen: list[str] = field(default_factory=list)
    pflichtlektuere: list[str] = field(default_factory=list)


@dataclass
class Fachregeln:
    bereiche: list[Bereich] = field(default_factory=list)
    noch_nicht_erhoben: list[str] = field(default_factory=list)
    ohne_fachregeln: list[str] = field(default_factory=list)


_FELD = re.compile(r"^- \*\*([^*:]+):\*\*\s*(.*)$")


def lies_fachregeln(text: str) -> Fachregeln:
    """Zerlegt ``docs/FACHREGELN.md`` (Aufbau im Abschnitt «Aufbau» der Datei)."""
    ergebnis = Fachregeln()
    bereich: Bereich | None = None
    liste: list[str] | None = None
    unter = ""
    regel: Regel | None = None
    feld_name: str | None = None
    for zeile in text.splitlines():
        if zeile.startswith("## "):
            titel = zeile[3:].strip()
            bereich, regel, feld_name, unter = None, None, None, ""
            if titel.startswith("Bereich: "):
                bereich = Bereich(name=titel[len("Bereich: "):].strip())
                ergebnis.bereiche.append(bereich)
                liste = None
            elif titel == "Noch nicht erhoben":
                liste = ergebnis.noch_nicht_erhoben
            elif titel == "Ausdrücklich ohne Fachregeln":
                liste = ergebnis.ohne_fachregeln
            else:
                liste = None
            continue
        if liste is not None:
            if zeile.startswith("- "):
                liste.append(zeile[2:].strip())
            continue
        if bereich is None:
            continue
        if zeile.startswith("### "):
            unter, regel, feld_name = zeile[4:].strip(), None, None
            continue
        if unter == "Regeln" and zeile.startswith("#### "):
            kennung, _, titel = zeile[5:].partition(" · ")
            regel = Regel(kennung=kennung.strip(), titel=titel.strip())
            bereich.regeln.append(regel)
            feld_name = None
            continue
        if unter == "Regeln" and regel is not None:
            treffer = _FELD.match(zeile)
            if treffer:
                feld_name = treffer.group(1).strip()
                if feld_name in regel.felder:
                    regel.doppelte_felder.append(feld_name)
                regel.felder[feld_name] = treffer.group(2).strip()
            elif feld_name and zeile.startswith("  ") and zeile.strip():
                regel.felder[feld_name] += " " + zeile.strip()
            elif not zeile.strip():
                feld_name = None
            continue
        if not zeile.startswith("- "):
            continue
        eintrag = zeile[2:].strip()
        if unter == "Karten-Zeilen":
            bereich.karten.append(eintrag)
        elif unter in ("Pfade", "Pflichtlektüre"):
            m = re.fullmatch(r"`([^`]+)`", eintrag)
            if m:
                (bereich.pfade if unter == "Pfade" else bereich.pflichtlektuere).append(m.group(1))
        elif unter == "Verbotene Wendungen":
            m = re.fullmatch(r"«([^»]+)»", eintrag)
            if m:
                bereich.wendungen.append(m.group(1))
    return ergebnis


# ── Pfade ───────────────────────────────────────────────────────────────────────────────────────────


def muster_regex(muster: str) -> re.Pattern[str]:
    """``*`` = beliebig ohne ``/``, ``**`` = beliebig, ``?`` = ein Zeichen ohne ``/``, ``[…]`` = Klasse; ``/`` am Ende = Verzeichnis."""
    teile: list[str] = []
    i = 0
    while i < len(muster):
        c = muster[i]
        if muster.startswith("**", i):
            teile.append(".*")
            i += 2
            continue
        if c == "*":
            teile.append("[^/]*")
        elif c == "?":
            teile.append("[^/]")
        elif c == "[":
            ende = muster.find("]", i + 1)
            if ende == -1:
                teile.append(re.escape(c))
            else:
                teile.append(muster[i:ende + 1])
                i = ende + 1
                continue
        else:
            teile.append(re.escape(c))
        i += 1
    rumpf = "".join(teile)
    if muster.endswith("/"):
        rumpf = rumpf[:-1] + "(?:/.*)?"  # das Verzeichnis selbst und alles darunter
    return re.compile(rumpf + r"\Z")


def kandidaten(pfad: str, wurzel: Path = WURZEL) -> list[str]:
    """Die Schreibweisen eines absoluten Pfads, gegen die die Muster gehalten werden (eigenes Repo, Worktree, Schwester)."""
    p = os.path.normpath(pfad)
    aus: list[str] = []
    rel = os.path.relpath(p, wurzel)
    if not rel.startswith(".."):
        aus.append(rel)
    m = re.search(r"/\.claude/worktrees/[^/]+/(.+)$", p)
    if m:
        aus.append(m.group(1))
    for name in (wurzel.name, "eedc-homeassistant"):
        marke = f"/{name}/"
        stelle = p.rfind(marke)
        if stelle != -1:
            aus.append(p[stelle + len(marke):])
    marke = f"/{SCHWESTER}/"
    stelle = p.rfind(marke)
    if stelle != -1:
        aus.append(f"{SCHWESTER}/" + p[stelle + len(marke):])
    return [k for k in dict.fromkeys(aus) if k and k != "."]


def _basen(cwd: str, wurzel: Path, cd_ziele: list[str]) -> list[str]:
    basen = [cwd] if cwd else []
    for ziel in cd_ziele:
        basen.append(os.path.join(cwd or str(wurzel), os.path.expanduser(ziel)))
    basen += [str(wurzel), str(wurzel / "eedc"), str(wurzel / "eedc" / "backend"), str(wurzel / "eedc" / "frontend")]
    return list(dict.fromkeys(basen))


def _absolut(token: str, basen: list[str]) -> list[str]:
    token = os.path.expanduser(token)
    if os.path.isabs(token):
        return [token]
    return [os.path.join(b, token) for b in basen]


_TRENNER = re.compile(r"[\s;|&()<>]+")
_TREFFERZEILE = re.compile(r"^([^\s:]+\.[A-Za-z0-9]+)[:-]\d*[:-]?", re.M)


def _befehl_tokens(befehl: str) -> tuple[list[str], list[str]]:
    try:
        lex = shlex.shlex(befehl, posix=True, punctuation_chars=";|&()<>")
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = [t for t in _TRENNER.split(befehl) if t]
    aus: list[str] = []
    cd_ziele: list[str] = []
    for i, t in enumerate(tokens):
        if t == "cd" and i + 1 < len(tokens):
            cd_ziele.append(tokens[i + 1])
        if "=" in t and t.startswith("-"):
            t = t.split("=", 1)[1]
        t = t.strip("'\"")
        if ("/" in t or "." in t) and len(t) < 500:
            aus.append(t)
    return aus, cd_ziele


def pfade_der_eingabe(eingabe: dict, wurzel: Path = WURZEL) -> list[str]:
    """Absolute Pfade (Kandidaten), die ein Werkzeug-Aufruf berührt."""
    werkzeug = eingabe.get("tool_name") or ""
    ti = eingabe.get("tool_input") or {}
    cwd = eingabe.get("cwd") or str(wurzel)
    roh: list[str] = []
    cd_ziele: list[str] = []
    if werkzeug in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        roh += [ti.get("file_path") or "", ti.get("notebook_path") or ""]
    elif werkzeug == "Grep":
        pfad = ti.get("path") or ""
        roh.append(pfad)
        if ti.get("glob"):
            roh.append(os.path.join(pfad or cwd, ti["glob"]))
    elif werkzeug == "Glob":
        roh.append(os.path.join(ti.get("path") or cwd, ti.get("pattern") or ""))
    elif werkzeug == "Bash":
        tokens, cd_ziele = _befehl_tokens(str(ti.get("command") or ""))
        roh += tokens
    if werkzeug in ("Grep", "Bash"):
        antwort = eingabe.get("tool_response")
        if isinstance(antwort, dict):
            text = "\n".join(str(antwort.get(k) or "") for k in ("stdout", "content", "output"))
        else:
            text = str(antwort or "")
        roh += _TREFFERZEILE.findall(text[:AUSGABE_MAX_ZEICHEN])
    basen = _basen(cwd, wurzel, cd_ziele)
    aus: list[str] = []
    for r in roh:
        if r:
            aus += _absolut(r, basen)
    return list(dict.fromkeys(aus))


def getroffene_bereiche(fr: Fachregeln, pfade: list[str], wurzel: Path = WURZEL) -> list[tuple[str, str]]:
    """``[(bereich, auslösender Pfad)]`` in der Reihenfolge der Datei."""
    kands = [(p, k) for p in pfade for k in kandidaten(p, wurzel)]
    treffer: list[tuple[str, str]] = []
    for b in fr.bereiche:
        regexe = [muster_regex(m) for m in b.pfade]
        for _p, k in kands:
            if any(r.match(k) for r in regexe):
                treffer.append((b.name, k))
                break
    return treffer


# ── Ausgabe ─────────────────────────────────────────────────────────────────────────────────────────


def abschnitt_text(b: Bereich, ausloeser: str) -> str:
    zeilen = [
        f"Fachregeln «{b.name}» aus docs/FACHREGELN.md (ausgelöst von {ausloeser}). Kein abgenommener "
        "Katalog, nicht vollständig; Status je Satz: «gemeinsam entschieden» = mit Gernot entschieden, «Vorschlag der "
        "Sitzung» = gemeinsamer Entscheid steht aus. Entscheid und Quelle je Regel stehen in docs/FACHREGELN.md unter "
        "der Kennung. Vor jedem Satz, jeder Vorlage und jedem Bau in diesem Bereich lesen:",
    ]
    for r in b.regeln:
        kopf = f"\n{r.kennung} · {r.titel} — {r.felder.get('Status', '?')}"
        if r.felder.get("Stand"):
            kopf += f" · {r.felder['Stand']}"
        zeilen.append(kopf)
        zeilen.append(f"  Regel: {r.felder.get('Regel', '')}")
    if b.wendungen:
        zeilen.append("\nVerbotene Wendungen (nie als eigene Aussage): " + " · ".join(f"«{w}»" for w in b.wendungen))
    return "\n".join(zeilen)


# ── Merker ──────────────────────────────────────────────────────────────────────────────────────────


def merker_ordner() -> Path:
    return Path(os.environ.get("EEDC_FACHREGELN_MERKER") or (Path.home() / ".cache" / "eedc" / "fachregeln-hook"))


def _merker_datei(eingabe: dict) -> Path:
    sitzung = hashlib.sha1(str(eingabe.get("session_id") or "ohne").encode()).hexdigest()[:16]
    agent = re.sub(r"[^A-Za-z0-9_-]", "_", str(eingabe.get("agent_id") or "haupt"))[:80]
    return merker_ordner() / sitzung / f"{agent}.json"


def _lies_merker(datei: Path) -> dict:
    try:
        d = json.loads(datei.read_text(encoding="utf-8"))
        gelesen = d.get("gelesen")
        return {"gesehen": list(d.get("gesehen") or []), "ausgegeben": list(d.get("ausgegeben") or []),
                "nachgereicht": float(d.get("nachgereicht") or 0.0),
                "gelesen": dict(gelesen) if isinstance(gelesen, dict) else {}}
    except (OSError, ValueError, TypeError):
        return {"gesehen": [], "ausgegeben": [], "nachgereicht": 0.0, "gelesen": {}}


def _schreibe_merker(datei: Path, d: dict) -> None:
    datei.parent.mkdir(parents=True, exist_ok=True)
    tmp = datei.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, datei)


def _aufraeumen(jetzt: float) -> None:
    ordner = merker_ordner()
    stempel = ordner / ".aufgeraeumt"
    try:
        if stempel.exists() and jetzt - stempel.stat().st_mtime < AUFRAEUMEN_ALLE_S:
            return
        ordner.mkdir(parents=True, exist_ok=True)
        stempel.touch()
        for sitzung in ordner.iterdir():
            if not sitzung.is_dir():
                continue
            dateien = list(sitzung.iterdir())
            if all(jetzt - f.stat().st_mtime > MERKER_ALTER_S for f in dateien):
                for f in dateien:
                    f.unlink()
                sitzung.rmdir()
    except OSError:
        pass


# ── Pflichtlektüre ──────────────────────────────────────────────────────────────────────────────────

SPERR_WERKZEUGE = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def _rel_kandidaten(pfad: str, wurzel: Path) -> list[str]:
    return kandidaten(pfad, wurzel) if pfad else []


def _zeilen_der_datei(pfad: Path) -> int | None:
    try:
        with pfad.open("rb") as f:
            return sum(1 for _ in f)
    except OSError:
        return None


def _gelesener_bereich(eingabe: dict, datei: Path) -> tuple[int, int, int] | None:
    """``(erste, letzte, gesamt)`` der Zeilen, die dieses ``Read`` gezeigt hat; ``None`` = nicht ablesbar."""
    antwort = eingabe.get("tool_response")
    f = antwort.get("file") if isinstance(antwort, dict) else None
    if isinstance(f, dict) and all(isinstance(f.get(k), int) for k in ("startLine", "numLines", "totalLines")):
        start, anzahl, gesamt = f["startLine"], f["numLines"], f["totalLines"]
        return max(1, start), max(1, start) + anzahl - 1, gesamt
    ti = eingabe.get("tool_input") or {}
    limit = ti.get("limit")
    if not isinstance(limit, int) or limit <= 0:
        return None  # ohne Grenze zeigt Read die Datei ganz (oder ihre erste Seite — nicht ablesbar)
    gesamt = _zeilen_der_datei(datei)
    if gesamt is None:
        return None
    offset = ti.get("offset")
    start = offset if isinstance(offset, int) and offset > 0 else 1
    return start, start + limit - 1, gesamt


def _gedeckt(teile: list, gesamt: int) -> bool:
    bis = 0
    for a, b in sorted(teile):
        if a > bis + 1:
            return False
        bis = max(bis, b)
    return bis >= gesamt


def _merke_lektuere(eingabe: dict, quelle: Path, wurzel: Path) -> None:
    """``PostToolUse`` · ``Read``: gelesene Zeilen einer Pflichtlektüre in den Merker; ganz gelesen ⇒ ``True``."""
    ti = eingabe.get("tool_input") or {}
    pfad = ti.get("file_path") or ""
    if not isinstance(pfad, str) or not pfad:
        return
    fr = lies_fachregeln(quelle.read_text(encoding="utf-8"))
    lektueren = {p for b in fr.bereiche for p in b.pflichtlektuere}
    treffer = [k for k in _rel_kandidaten(pfad, wurzel) if k in lektueren]
    if not treffer:
        return
    rel = treffer[0]
    bereich = _gelesener_bereich(eingabe, Path(pfad))
    datei = _merker_datei(eingabe)
    d = _lies_merker(datei)
    stand = d["gelesen"].get(rel)
    if stand is True:
        return
    if bereich is None:
        d["gelesen"][rel] = True
    else:
        erste, letzte, gesamt = bereich
        teile = [list(t) for t in (stand.get("teile") if isinstance(stand, dict) else []) or []]
        teile.append([erste, letzte])
        d["gelesen"][rel] = True if _gedeckt(teile, gesamt) else {"teile": teile, "gesamt": gesamt}
    _schreibe_merker(datei, d)


def _lektuere_vergessen_in_der_sitzung(datei: Path, nur_eigener: bool = False) -> None:
    """Nach einer Zusammenfassung gilt jede Pflichtlektüre aller Merker der Sitzung als nicht gelesen.

    ``nur_eigener`` (das Ereignis trägt eine ``agent_id``): nur ``datei`` selbst — die Zusammenfassung einer Unter-Sitzung
    lässt die Lektüre der Haupt-Sitzung und der übrigen Unter-Sitzungen stehen (dieselbe Regel wie in
    ``_vergessen_in_der_sitzung``). Ohne ``agent_id`` alle Merker der Sitzung.
    """
    try:
        if nur_eigener:
            nachbarn = [datei] if datei.is_file() else []
        else:
            nachbarn = sorted(datei.parent.glob("*.json")) if datei.parent.is_dir() else []
    except OSError:
        nachbarn = []
    for f in nachbarn:
        d = _lies_merker(f)
        if d["gelesen"]:
            d["gelesen"] = {}
            _schreibe_merker(f, d)


def _noetige_lektueren(fr: Fachregeln, pfad: str, quelle: Path, wurzel: Path) -> list[str]:
    """Die Pflichtlektüren, die eine Änderung an ``pfad`` voraussetzt (Reihenfolge der Datei, ohne Doppel)."""
    kands = _rel_kandidaten(pfad, wurzel)
    try:
        quelle_rel = quelle.resolve().relative_to(wurzel.resolve()).as_posix()
    except ValueError:
        quelle_rel = "docs/FACHREGELN.md"
    noetig: list[str] = []
    for b in fr.bereiche:
        if not b.pflichtlektuere:
            continue
        regexe = [muster_regex(m) for m in b.pfade]
        if quelle_rel in kands or any(k in b.pflichtlektuere or any(r.match(k) for r in regexe) for k in kands):
            noetig += [p for p in b.pflichtlektuere if p not in noetig]
    return noetig


def pruefe_sperre(eingabe: dict, quelle: Path = QUELLE, wurzel: Path = WURZEL) -> str | None:
    """``PreToolUse``: Antwort-JSON mit ``deny`` oder ``None`` (keine Sperre)."""
    if eingabe.get("tool_name") not in SPERR_WERKZEUGE:
        return None
    ti = eingabe.get("tool_input") or {}
    pfad = ti.get("file_path") or ti.get("notebook_path") or ""
    if not isinstance(pfad, str) or not pfad:
        return None
    fr = lies_fachregeln(quelle.read_text(encoding="utf-8"))
    noetig = _noetige_lektueren(fr, pfad, quelle, wurzel)
    kands = _rel_kandidaten(pfad, wurzel)
    if eingabe.get("tool_name") == "Write" and not Path(pfad).exists():
        noetig = [p for p in noetig if p not in kands]  # eine noch nicht vorhandene Pflichtlektüre anlegen ist frei
    noetig = [p for p in noetig if (wurzel / p).is_file()]  # was es nicht gibt, kann niemand lesen — keine Sperre
    if not noetig:
        return None
    gelesen = _lies_merker(_merker_datei(eingabe))["gelesen"]
    offen = [p for p in noetig if gelesen.get(p) is not True]
    if not offen:
        return None
    namen = " und ".join(f"{p} ({wurzel / p})" for p in offen)
    grund = (
        f"Fachregeln-Hook: Pflichtlektüre fehlt. Vor der ersten Änderung an {kands[0] if kands else pfad} liest diese "
        f"Sitzung {namen} ganz (Read, auch in Teilen; nach einer Zusammenfassung des Gesprächs erneut). Danach ist "
        "die Änderung frei. Quelle der Regel: docs/FACHREGELN.md, Abschnitt «Pflichtlektüre» des Bereichs."
    )
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                              "permissionDecisionReason": grund}}, ensure_ascii=False)


# ── Ablauf ──────────────────────────────────────────────────────────────────────────────────────────


def _vergessen_in_der_sitzung(datei: Path, ausser: Path | None = None, nur_eigener: bool = False) -> None:
    """Leert «ausgegeben» in allen Merkern der Sitzung (Haupt- und Unter-Sitzungen) außer ``ausser``.

    ``nur_eigener`` (das Ereignis trägt eine ``agent_id``, gemessen 21.12.2026): nur ``datei`` selbst kommt in Frage —
    die Zusammenfassung einer Unter-Sitzung lässt die Merker der Haupt-Sitzung und der übrigen Unter-Sitzungen stehen.
    Ohne ``agent_id`` ist nicht sicher zu erkennen, wessen Kontext zusammengefasst wurde (Messung 13.12.2026,
    ``claude -p``: keine ``agent_id``; ältere Fassungen senden sie auch in Unter-Sitzungen nicht). Dann alle Merker der
    Sitzung zu leeren kostet höchstens eine Wiederholung des Abschnitts, nie seinen Verlust.
    """
    try:
        if nur_eigener:
            nachbarn = [datei] if datei.is_file() else []
        else:
            nachbarn = sorted(datei.parent.glob("*.json")) if datei.parent.is_dir() else []
    except OSError:
        nachbarn = []
    for f in nachbarn:
        if ausser is not None and f == ausser:
            continue
        d = _lies_merker(f)
        if d["ausgegeben"]:
            d["ausgegeben"] = []
            _schreibe_merker(f, d)


def verarbeite(eingabe: dict, quelle: Path = QUELLE, wurzel: Path = WURZEL, jetzt: float | None = None) -> str | None:
    """Antwort-JSON (als Text) oder ``None`` (keine Ausgabe)."""
    jetzt = time.time() if jetzt is None else jetzt
    ereignis = eingabe.get("hook_event_name") or ""
    datei = _merker_datei(eingabe)
    unter_sitzung = bool(eingabe.get("agent_id"))  # die Zusammenfassung betraf genau diese Unter-Sitzung
    if ereignis == "PreToolUse":
        return pruefe_sperre(eingabe, quelle, wurzel)
    if ereignis in ("PostCompact", "SessionStart") and (ereignis == "PostCompact" or eingabe.get("source") in
                                                         ("compact", "clear")):
        try:
            _lektuere_vergessen_in_der_sitzung(datei, nur_eigener=unter_sitzung)
        except Exception:  # noqa: BLE001 — die bisherige Ausgabe bleibt, was immer hier scheitert
            pass
    if ereignis == "PostCompact":
        # Gemessen (13.12.2026): SessionStart «compact» kommt VOR PostCompact. Hat SessionStart den Abschnitt eben
        # nachgereicht, bleibt dieser Merker stehen; sonst wird er geleert, und der nächste Zugriff gibt wieder aus.
        d = _lies_merker(datei)
        frisch = jetzt - d["nachgereicht"] < NACHREICHUNG_GILT_S
        _vergessen_in_der_sitzung(datei, ausser=datei if frisch else None, nur_eigener=unter_sitzung)
        if frisch:  # die Nachreichung gilt für genau eine Zusammenfassung
            d = _lies_merker(datei)
            d["nachgereicht"] = 0.0
            _schreibe_merker(datei, d)
        return None
    if ereignis == "SessionStart":
        quelle_art = eingabe.get("source") or ""
        if quelle_art == "clear":
            _vergessen_in_der_sitzung(datei, nur_eigener=unter_sitzung)
            return None
        if quelle_art != "compact":
            return None
        if not unter_sitzung:
            _vergessen_in_der_sitzung(datei, ausser=datei)
        d = _lies_merker(datei)
        if not d["gesehen"]:
            return None
        fr = lies_fachregeln(quelle.read_text(encoding="utf-8"))
        bereiche = [b for b in fr.bereiche if b.name in d["gesehen"]]
        d["ausgegeben"] = [b.name for b in bereiche]
        d["nachgereicht"] = jetzt
        _schreibe_merker(datei, d)
        if not bereiche:
            return None
        texte = [abschnitt_text(b, "Wiederholung nach der Zusammenfassung des Gesprächs") for b in bereiche]
        return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": "\n\n".join(texte)}}, ensure_ascii=False)
    if ereignis != "PostToolUse":
        return None
    if eingabe.get("tool_name") == "Read":
        try:
            _merke_lektuere(eingabe, quelle, wurzel)
        except Exception:  # noqa: BLE001 — die bisherige Ausgabe bleibt, was immer hier scheitert
            pass
    pfade = pfade_der_eingabe(eingabe, wurzel)
    if not pfade:
        return None
    fr = lies_fachregeln(quelle.read_text(encoding="utf-8"))
    treffer = getroffene_bereiche(fr, pfade, wurzel)
    if not treffer:
        return None
    d = _lies_merker(datei)
    neu = [(n, a) for n, a in treffer if n not in d["ausgegeben"]]
    if not neu:
        return None
    for n, _a in neu:
        if n not in d["gesehen"]:
            d["gesehen"].append(n)
        d["ausgegeben"].append(n)
    _schreibe_merker(datei, d)
    nach_name = {b.name: b for b in fr.bereiche}
    text = "\n\n".join(abschnitt_text(nach_name[n], a) for n, a in neu)
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}},
                      ensure_ascii=False)


def main() -> int:
    try:
        eingabe = json.loads(sys.stdin.read() or "{}")
        if not isinstance(eingabe, dict):
            return 0
        antwort = verarbeite(eingabe)
        _aufraeumen(time.time())
        if antwort:
            sys.stdout.write(antwort)
    except BaseException:  # noqa: BLE001 — ein Hook hält nie eine Sitzung auf
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
