#!/usr/bin/env python3
"""Leser außerhalb des Backends: welche Test-Funktion liest Frontend, Hilfe-Spiegel, Doku, Skripte oder sonstige Dateien des
Repos? (Projekt-Hygiene Stufe 3, Teil 1, 20.12.2026.) Gerechnet zur Laufzeit des Commit-Gates aus dem Quelltext der Dateien
unter ``eedc/backend/tests/`` im Arbeitsbaum — keine Liste, keine erzeugte Datei.

**Merkmal.** Eine Zeichenkette im Syntaxbaum (ohne Docstrings; eine Zeichenkette mit Leerraum ist eine Meldung, kein Pfad)
nennt einen Bereich des Beleg-Buchs (``scripts/beleg_buch.py::bereich``): ``frontend`` enthält «frontend» · ``hilfe`` enthält
«public/help» oder ist «public»/«help» · ``doku`` ist «docs», beginnt mit «docs/», enthält «/docs/», «website» oder
«sync-help», endet auf «.md»/«.mdx» · ``skripte`` ist «scripts», beginnt mit «scripts/», enthält «/scripts/», endet auf «.sh» ·
``sonst`` nennt eine Datei oder ein Verzeichnis, das ``bereich()`` «sonst» zuordnet (``SONST``).

**Zuordnung zur Test-Funktion.** Symbole einer Datei sind die Funktionen und Klassen der obersten Ebene, die Methoden der
Klassen und die Namen, die eine Zuweisung der obersten Ebene bindet. Ein Symbol liest den Bereich, wenn es das Merkmal trägt
oder ein lesendes Symbol nennt (Name, Attribut, Parameter — so die Fixtures —, Zeichenkette gleich dem Namen; Fixpunkt).
Gewählt sind die Tests unter den lesenden Symbolen; eine lesende Klasse (Merkmal im Rumpf außerhalb der Methoden) wählt alle
ihre Tests. **Die ganze Datei** zählt, wo die Erkennung den Weg nicht sicher einer Funktion zuordnet: ein Pfad auf Modulebene
(Zuweisung der obersten Ebene mit Merkmal), Merkmal oder lesendes Symbol in einer Anweisung der obersten Ebene, die kein
Symbol bindet (Schleife, Aufruf, Bedingung), eine lesende ``autouse``-Fixture oder ``pytestmark``, ein Merkmal in einem
eingebundenen Modul unter ``tests/`` (Hilfsmodul oder Testdatei, transitiv, über die Einbindungs-Zeilen), eine Datei, die
sich nicht parsen lässt. Trägt eine ``conftest.py`` ein Merkmal (eigen oder eingebunden), zählen alle Testdateien ihres
Verzeichnisbaums ganz.

**Verbraucher.** ``scripts/commit_gate_weg.py`` (Wächter-Weg: Bereiche der gegen ``HEAD`` geänderten Pfade) und
``scripts/beleg_buch.py`` (Fall 2: Bereiche, deren Prüfsumme vom Eintrag abweicht) nehmen die Leser der berührten Bereiche
in die Liste des Wächter-Wegs (Zeilen mit ``leser:`` davor, ``zeilen()``); das Plugin in ``commit_gate_weg.py`` behält
diese Tests. Die Nacht-Liste gilt dort nicht (sie greift nur im ganzen Commit-Satz). Gegenproben bleiben außerhalb geänderter
Testdateien draußen (``backend/tests/gegenproben_auswahl.py``, läuft vor dem Plugin).

**Grenze.** Gelesen wird der Quelltext der Tests: liest Produktcode zur Laufzeit eine Datei außerhalb des Backends (etwa
ein Logo), sieht die Erkennung das nicht.

Befehl (stdlib): ``leser_bereiche.py <repo> [bereich …] [--liste]`` — je Bereich eine Zeile mit der Zahl und die Dauer der
Erkennung; mit ``--liste`` die Einträge (``backend/tests/x.py`` ganz, ``backend/tests/x.py::name`` je Test-Funktion).
Proben: ``eedc/backend/tests/test_gate_weg_entscheid.py``, ``eedc/backend/tests/test_beleg_buch.py``.
"""
from __future__ import annotations

import ast
import os
import re
import sys
import time

AUSSEN = ("frontend", "hilfe", "doku", "skripte", "sonst")
TESTS = "eedc/backend/tests"
#: Kennung einer Leser-Zeile in der Liste des Wächter-Wegs (die übrigen Zeilen sind geänderte/neue Testdateien).
PRAEFIX = "leser:"
#: Dateien und Verzeichnisse, die ``beleg_buch.bereich`` «sonst» zuordnet (gelesen am 20.12.2026: 26 Dateien).
SONST = (".github", ".claude", "repository.yaml", "license", ".gitignore", "config.yaml", "dockerfile", "docker-compose",
         "run.sh", "translations", "readme", "install.md", "changelog", "claude.md", "icon.png", "logo.png",
         "package-lock.json", "eedc/docs")
#: Vorfilter auf dem Rohtext (klein): ohne eines dieser Teilwörter trägt eine Datei kein Merkmal — eine Obermenge von
#: ``marken``: jede Bedingung dort hat hier ein Gegenstück an der Grenze der Zeichenkette («'docs», «.md'»).
_VORFILTER = ("frontend", "public/help", "website", "sync-help", "/docs/", "/scripts/",
              *(q + w + e for w in ("docs", "scripts") for q in "'\"" for e in ("'", '"', "/")),
              *(q + w + q for w in ("public", "help") for q in "'\""),
              *(w + q for w in (".md", ".mdx", ".sh") for q in "'\""), *SONST)
_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n]*)|import[ \t]+([^\n]+))", re.M)
_FUNKTION = (ast.FunctionDef, ast.AsyncFunctionDef)
_ZUWEISUNG = (ast.Assign, ast.AnnAssign, ast.AugAssign)


def marken(s: str) -> set[str]:
    """Bereiche, die eine Zeichenkette als Pfad nennt (leer bei Leerraum: eine Meldung ist kein Pfad)."""
    if not s or any(z.isspace() for z in s):
        return set()
    s = s.lower()
    b = set()
    if "frontend" in s:
        b.add("frontend")
    if "public/help" in s or s in ("public", "help"):
        b.add("hilfe")
    if (s == "docs" or s.startswith("docs/") or any(t in s for t in ("/docs/", "website", "sync-help"))
            or s.endswith((".md", ".mdx"))):
        b.add("doku")
    if s == "scripts" or s.startswith("scripts/") or "/scripts/" in s or s.endswith(".sh"):
        b.add("skripte")
    if any(t in s for t in SONST):
        b.add("sonst")
    return b


# ── je Datei ────────────────────────────────────────────────────────────────────────────────────────────────────────────
class _Knoten:
    """Merkmale und genannte Namen eines Knotens; ohne Docstrings und ohne die Knoten in ``ohne`` (Methoden einer Klasse)."""

    def __init__(self, knoten: ast.AST, ohne: tuple = ()):
        self.marken: set[str] = set()
        self.namen: set[str] = set()
        doc: set[int] = set()
        stapel = [knoten]
        while stapel:
            k = stapel.pop()
            if isinstance(k, ast.Constant):
                if isinstance(k.value, str) and id(k) not in doc:
                    self.marken |= marken(k.value)
                    self.namen.add(k.value)
                continue
            if isinstance(k, ast.Name):
                self.namen.add(k.id)
            elif isinstance(k, ast.Attribute):
                self.namen.add(k.attr)
            elif isinstance(k, ast.arg):
                self.namen.add(k.arg)
            elif isinstance(k, (*_FUNKTION, ast.ClassDef)) and k.body and isinstance(k.body[0], ast.Expr):
                doc.add(id(k.body[0].value))
            if ohne:
                stapel.extend(c for c in ast.iter_child_nodes(k) if c not in ohne)
            else:
                stapel.extend(ast.iter_child_nodes(k))


def _ist_autouse(k: ast.AST) -> bool:
    return any(isinstance(d, ast.Call) and any(kw.arg == "autouse" and getattr(kw.value, "value", None) is True
                                               for kw in d.keywords) for d in getattr(k, "decorator_list", ()))


def _gebundene_namen(k: ast.AST) -> list[str]:
    ziele = k.targets if isinstance(k, ast.Assign) else [k.target]
    return [n.id for z in ziele for n in ast.walk(z) if isinstance(n, ast.Name)]


class Datei:
    """Symbole und Merkmale einer Datei unter tests/."""

    def __init__(self, src: str):
        self.symbole: dict[str, _Knoten] = {}     # «f», «Klasse», «Klasse::m», gebundene Namen
        self.tests: dict[str, str] = {}           # Symbol → Testname (letztes Glied der nodeid ohne Parameter)
        self.klassen: dict[str, list[str]] = {}   # Klasse → Symbole ihrer Tests
        self.ganz: set[str] = set()               # Bereiche mit Pfad auf Modulebene
        self.lose: list[_Knoten] = []             # Anweisungen der obersten Ebene ohne Symbol
        self.autouse: set[str] = set()
        try:
            baum = ast.parse(src)
        except SyntaxError:
            self.ganz = set(AUSSEN)
            return
        for k in baum.body:
            self._oberste(k)

    def _oberste(self, k: ast.AST) -> None:
        if isinstance(k, (ast.Import, ast.ImportFrom)) or (isinstance(k, ast.Expr) and isinstance(k.value, ast.Constant)):
            return
        if isinstance(k, _FUNKTION):
            self.symbole[k.name] = _Knoten(k)
            if k.name.startswith("test"):
                self.tests[k.name] = k.name
            if _ist_autouse(k):
                self.autouse.add(k.name)
        elif isinstance(k, ast.ClassDef):
            self._klasse(k)
        elif isinstance(k, _ZUWEISUNG):
            kn = _Knoten(k)
            self.ganz |= kn.marken                 # Pfad auf Modulebene ⇒ ganze Datei
            for n in _gebundene_namen(k):
                self.symbole[n] = kn
        else:
            self.lose.append(_Knoten(k))

    def _klasse(self, k: ast.ClassDef) -> None:
        methoden = [m for m in k.body if isinstance(m, _FUNKTION)]
        self.symbole[k.name] = _Knoten(k, ohne=tuple(methoden))
        self.klassen[k.name] = []
        for m in methoden:
            sym = f"{k.name}::{m.name}"
            self.symbole[sym] = _Knoten(m)
            if _ist_autouse(m):
                self.autouse.add(sym)
            if k.name.startswith("Test") and m.name.startswith("test"):
                self.tests[sym] = m.name
                self.klassen[k.name].append(sym)

    def marken(self) -> set[str]:
        alle = set(self.ganz)
        for kn in (*self.symbole.values(), *self.lose):
            alle |= kn.marken
        return alle

    def leser(self, b: str) -> set[str] | None:
        """Testnamen, die Bereich ``b`` lesen; None = ganze Datei."""
        if b in self.ganz or any(b in kn.marken for kn in self.lose):
            return None
        lesend = {s for s, kn in self.symbole.items() if b in kn.marken}
        if not lesend:
            return set()
        kurz = {s.split("::")[-1] for s in lesend}
        neu = True
        while neu:
            neu = False
            for s, kn in self.symbole.items():
                eigen = s.split("::")[-1]
                if s not in lesend and (kn.namen & kurz) - {eigen}:
                    lesend.add(s)
                    kurz.add(eigen)
                    neu = True
        if lesend & (self.autouse | {"pytestmark"}) or any(kn.namen & kurz for kn in self.lose):
            return None
        for kl in [s for s in lesend if s in self.klassen]:
            lesend |= set(self.klassen[kl])
        return {self.tests[s] for s in lesend if s in self.tests}


# ── alle Dateien ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _quellen(tests_dir: str) -> dict[str, str]:
    """Pfad relativ zu tests_dir → Quelltext, jede .py unter tests/."""
    out = {}
    for wurzel, verz, namen in os.walk(tests_dir):
        verz[:] = sorted(v for v in verz if v != "__pycache__" and not v.startswith("."))
        for n in namen:
            if n.endswith(".py"):
                p = os.path.join(wurzel, n)
                with open(p, encoding="utf-8", errors="replace") as f:
                    out[os.path.relpath(p, tests_dir).replace(os.sep, "/")] = f.read()
    return out


def einbindungen(src: str) -> set[str]:
    """Modulnamen (letztes Glied), die eine Datei einbindet, bei ``from backend.tests import …`` und relativen Einbindungen
    dazu die Namen — über die Zeilen, nicht den Syntaxbaum (zu viel ist vorsichtig, nicht falsch)."""
    out = set()
    for von, namen, imp in _IMPORT.findall(src):
        if imp:
            out |= {t.split(" as ")[0].strip().split(".")[-1] for t in imp.split(",")}
            continue
        out.add(von.split(".")[-1])
        if von.startswith(".") or von in ("backend.tests", "tests"):
            out |= {t.split(" as ")[0].strip(" ()\n\t") for t in namen.replace("\n", ",").split(",")}
    return {n for n in out if n}


def _vererbt(eigen: dict[str, set[str]], einb: dict[str, set[str]]) -> dict[str, set[str]]:
    """Pfad → Merkmale der eingebundenen Module unter tests/, transitiv."""
    namen_zu_pfad: dict[str, list[str]] = {}
    for p in eigen:
        namen_zu_pfad.setdefault(os.path.basename(p)[:-3], []).append(p)
    erbt: dict[str, set[str]] = {p: set() for p in eigen}
    neu = True
    while neu:
        neu = False
        for p, ms in einb.items():
            for q in (q for m in ms for q in namen_zu_pfad.get(m, ()) if q != p):
                zu = (eigen[q] | erbt[q]) - erbt[p]
                if zu:
                    erbt[p] |= zu
                    neu = True
    return erbt


def _traegt_teilwort(klein: str) -> bool:
    return any(t in klein for t in _VORFILTER)


def erkennen(tests_dir: str) -> dict[str, dict[str, set[str] | None]]:
    """Bereich → {Testdatei relativ zu eedc/: None (ganze Datei) | Testnamen}."""
    quellen = _quellen(tests_dir)
    analysen = {p: Datei(s) for p, s in quellen.items() if _traegt_teilwort(s.lower())}
    eigen = {p: (analysen[p].marken() if p in analysen else set()) for p in quellen}
    erbt = _vererbt(eigen, {p: einbindungen(s) for p, s in quellen.items()})
    conftest = {os.path.dirname(p): eigen[p] | erbt[p] for p in quellen if os.path.basename(p) == "conftest.py"}
    karte: dict[str, dict[str, set[str] | None]] = {b: {} for b in AUSSEN}
    for p in sorted(quellen):
        if not os.path.basename(p).startswith("test_"):
            continue
        ganz = set(erbt[p]).union(*(bs for v, bs in conftest.items() if not v or p.startswith(v + "/")))
        d = analysen.get(p)
        rel = f"{TESTS[len('eedc/'):]}/{p}"
        for b in AUSSEN:
            wahl = None if b in ganz else (d.leser(b) if d is not None else set())
            if wahl is None or wahl:
                karte[b][rel] = wahl
    return karte


def auswahl(karte: dict, bereiche) -> list[str]:
    """Einträge für die Liste des Wächter-Wegs: ``backend/tests/x.py`` (ganz) bzw. ``backend/tests/x.py::name``."""
    ganz, je = set(), set()
    for b in bereiche:
        for datei, namen in karte.get(b, {}).items():
            if namen is None:
                ganz.add(datei)
            else:
                je |= {f"{datei}::{n}" for n in namen}
    return sorted(ganz | {e for e in je if e.split("::")[0] not in ganz})


def beschreiben(karte: dict, bereiche) -> str:
    """«Leser doku: 11 Test-Funktion(en) + 8 Datei(en) ganz» — Zahl und Bereich für die Zeile des Gates; leer ohne Bereich."""
    bereiche = [b for b in AUSSEN if b in set(bereiche)]
    if not bereiche:
        return ""
    eintraege = auswahl(karte, bereiche)
    ganz = sum(1 for e in eintraege if "::" not in e)
    return f"Leser {'/'.join(bereiche)}: {len(eintraege) - ganz} Test-Funktion(en) + {ganz} Datei(en) ganz"


def zeilen(karte, bereiche) -> tuple[list[str], str]:
    """(Listenzeilen mit ``PRAEFIX``, Text für die Zeile des Gates) für die berührten Bereiche; ``karte`` ist die Karte oder
    eine Funktion, die sie rechnet (nur gerufen, wenn ein Bereich außerhalb berührt ist). Ohne Bereich: ([], "")."""
    bereiche = [b for b in AUSSEN if b in set(bereiche)]
    if not bereiche or karte is None:
        return [], ""
    karte = karte() if callable(karte) else karte
    return [PRAEFIX + e for e in auswahl(karte, bereiche)], beschreiben(karte, bereiche)


def karte_fuer(repo: str):
    """Funktion, die die Karte für ``repo`` rechnet (für ``zeilen``)."""
    return lambda: erkennen(os.path.join(repo, TESTS))


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__.split("\n\n")[0])
        return 2
    rest = argv[2:]
    bereiche = [b for b in rest if b != "--liste"] or list(AUSSEN)
    t = time.perf_counter()
    karte = erkennen(os.path.join(argv[1], TESTS))
    dauer = time.perf_counter() - t
    for b in bereiche:
        print(beschreiben(karte, [b]))
    print(f"Erkennung: {dauer:.2f} s")
    if "--liste" in rest:
        print("\n".join(auswahl(karte, bereiche)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
