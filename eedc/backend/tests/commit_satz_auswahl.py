"""Commit-Satz: der Schalter ``EEDC_COMMIT_SATZ=1`` nimmt die Tests der Nacht-Liste aus der Sammlung (Test-Index Stufe 3, Teil E,
1.12.2026; Regel der Liste seit Projekt-Hygiene Stufe 1, 20.12.2026).

**Regel.** Im Commit-Lauf laufen alle Tests außer denen der Nacht-Liste ``nacht_tests.txt`` (erzeugt von
``scripts/commit_satz.py`` aus einer Messung der Dauern je Test: jeder Test über der Dauer-Schwelle und die Instanzen der
Funktionen einer geteilten Welt — Abschnitt im Kopf der Liste —, außer Wächter-Liste und Gegenproben). Was nicht in der Liste steht oder keine Messung hat, läuft — ein neuer Test läuft also von selbst mit, bis die
Liste neu erzeugt ist. Die Nacht-Tests fährt der Nachtlauf (volle Suite), CI und der Release.
**Immer dabei**, auch wenn sie in der Liste stehen: alle Tests einer gegen ``HEAD`` geänderten oder neuen Testdatei
(``git diff --name-only HEAD`` und ``git ls-files -o --exclude-standard``) und die Wächter-Liste (``-k``-Ausdruck aus CLAUDE.md
Nr. 3). **Ohne Schalter ändert sich nichts** (volle Suite, CI, Nachtlauf).

**Geänderte Hilfsdatei (Entscheid Gernot 1.12.2026).** Ist eine andere ``.py``-Datei unter ``backend/tests/`` geändert oder neu —
ein Hilfsmodul oder eine Testdatei, die andere Testdateien einbinden (etwa die Welt in
``welt_stundenlauf.py``) —, laufen alle Tests der Testdateien, die sie **direkt** einbinden (statisch über
``ast``: ``import``, ``from … import``, ``from backend.tests[.x] import``, ``from . import``; keine Ketten), auch ihre Nacht-Tests.
Ausgenommen sind die Dateien in ``INFRASTRUKTUR``, die für alle Tests gelten: für sie fährt der Nachtlauf die volle Suite, der
Commit-Lauf nennt sie nur («Test-Infrastruktur geändert: … — volle Suite fährt der Nachtlauf»).

**Verwaiste Einträge.** Wird die ganze Suite gesammelt (``backend/tests`` bzw. ohne Pfad), ist ein Eintrag der Liste, den die
Sammlung nicht kennt, ein harter Fehler («Nacht-Liste neu erzeugen») — sonst läge er still. Wird nur ein Teil gesammelt, entfällt
die Prüfung.

**Ausgabe.** Die Tests werden aus der Sammlung genommen, nicht abgewählt — die Summenzeile bleibt ``N passed``. Die Zahl der
ausgelassenen Tests steht in einer eigenen Zeile «Commit-Satz: …» vor der Summenzeile (unter ``-n`` meldet sie jeder Worker
über ``workeroutput``) und im Kopf (ohne ``--no-header``). Davor die Zeile «Nacht-Liste: …» mit dem Datum der Liste und der
Messung (das Alter in Tagen hängt ``scripts/commit-gate.sh`` an) und der Zahl der laufenden Tests, die die Messung nicht
kennt (gezählt nach aller Auswahl; die Messung liest das Modul über den Pfad im Kopf der Liste, ``# Messung: …``).

**Messung.** Der Nachtlauf legt je Lauf die Dauern ab (JUnit, ``MESSUNGEN``); ``junit_dauern`` liest sie für den Erzeuger und
für die Zeile «Nacht-Liste: …».

Eingehängt in ``conftest.py`` (``pytest_configure`` registriert dieses Modul). Zugehörig: ``scripts/commit_satz.py``
(Erzeuger der Liste), ``scripts/commit-gate.sh`` (der Befehl).
"""

from __future__ import annotations

import ast
import datetime as dt
import os
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import pytest

SCHALTER = "EEDC_COMMIT_SATZ"
LISTE = Path(__file__).with_name("nacht_tests.txt")
#: Ablage der Dauern je Test (JUnit je Nachtlauf, ``scripts/suite-nachtlauf.sh``) — außerhalb des Repos.
MESSUNGEN = Path(os.environ.get("EEDC_DAUERN_ABLAGE") or Path.home() / ".cache" / "eedc" / "nachtlauf" / "dauern")
#: Feste Wächter-Liste (CLAUDE.md Nr. 3) — dieselbe wie in scripts/smoke.sh und scripts/commit_satz.py.
WAECHTER_K = ("konformitaet or waechter or wurzelmuster or rechenstellen or komplexitaet or dateilaenge or layer or budget "
              "or uebersicht or schwester")
NEU_ERZEUGEN = "Nacht-Liste neu erzeugen (scripts/commit_satz.py erzeugen …)"
#: Dateien, die für alle Tests gelten — ihre Änderung zieht nicht die ganze Suite in den Commit-Lauf (das tut der Nachtlauf).
INFRASTRUKTUR = frozenset({"conftest.py", "commit_satz_auswahl.py", "welt_gedaechtnis.py", "gegenproben_auswahl.py"})
_STAND: dict = {}


class Verwaist(pytest.Item):
    """Steht anstelle des ganzen Commit-Laufs, wenn die Nacht-Liste Einträge trägt, die die volle Sammlung nicht kennt."""

    def __init__(self, *, eintraege: list[str], **kw):
        super().__init__(**kw)
        self.eintraege = eintraege

    def runtest(self):
        raise AssertionError(f"Commit-Satz: {len(self.eintraege)} Einträge der Nacht-Liste kennt die Sammlung nicht "
                             f"(z. B. {self.eintraege[:3]}) — {NEU_ERZEUGEN}")

    def repr_failure(self, excinfo, style=None):
        return str(excinfo.value)

    def reportinfo(self):
        return LISTE, 0, "Nacht-Liste"


def an() -> bool:
    return os.environ.get(SCHALTER, "").strip() == "1"


def lies_liste(pfad: Path = LISTE) -> list[str]:
    if not pfad.exists():
        return []
    return [z.strip() for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip() and not z.startswith("#")]


def lies_kopf(pfad: Path = LISTE) -> dict[str, str]:
    """Schlüsselzeilen des Kopfs (``# Schlüssel: Wert``), etwa ``Erzeugt``, ``Messung``, ``Schwelle``."""
    out: dict[str, str] = {}
    if not pfad.exists():
        return out
    for z in pfad.read_text(encoding="utf-8").splitlines():
        if not z.startswith("#"):
            break
        schluessel, sep, wert = z[1:].strip().partition(": ")
        if sep and schluessel.isalpha():
            out.setdefault(schluessel, wert.strip())
    return out


def junit_dauern(pfad: Path | str) -> dict[str, float]:
    """nodeid → Sekunden (setup + call + teardown) aus einer JUnit von pytest mit ``-o junit_family=xunit1`` (Attribut
    ``file``; Testklassen über ``classname``)."""
    out: dict[str, float] = {}
    for _ereignis, tc in ET.iterparse(str(pfad)):
        if tc.tag != "testcase":
            continue
        datei, klasse, name = tc.get("file") or "", tc.get("classname") or "", tc.get("name") or ""
        modul = datei[:-3].replace("/", ".") if datei.endswith(".py") else ""
        if not modul or not klasse.startswith(modul):
            raise ValueError(f"JUnit {pfad}: classname {klasse!r} passt nicht zu file {datei!r} (junit_family=xunit1?)")
        nodeid = "::".join([datei] + [k for k in klasse[len(modul):].split(".") if k] + [name])
        out[nodeid] = out.get(nodeid, 0.0) + float(tc.get("time") or 0)
        tc.clear()
    return out


def messung_im_kopf(kopf: dict[str, str]) -> Path | None:
    """Pfad der Messung, aus der die Liste erzeugt ist (``# Messung: <pfad> (…)``), ``~`` aufgelöst."""
    wert = kopf.get("Messung", "").split(" (")[0].strip()
    return Path(os.path.expanduser(wert)) if wert else None


def _tage(iso: str, heute: dt.date | None) -> str:
    try:
        tag = dt.date.fromisoformat(iso[:10])
    except ValueError:
        return f"{iso or '?'} (Datum nicht lesbar)"
    return iso[:10] if heute is None else f"{iso[:10]} (vor {(heute - tag).days} Tagen)"


def stand_der_liste(nodeids: list[str], kopf: dict[str, str], heute: dt.date | None = None) -> dict:
    """Datum der Liste und der Messung, Zahl der Tests in ``nodeids`` (die laufenden), die die Messung nicht kennt
    (``None``: Messung nicht lesbar). Das Plugin liest die Uhr nicht (Wächter ``test_konformitaet_echte_uhr_in_tests``);
    das Alter in Tagen hängt ``scripts/commit-gate.sh`` an, ``heute`` gibt es nur für Tests und Aufrufer mit Datum."""
    pfad = messung_im_kopf(kopf)
    ohne = None
    if pfad is not None and pfad.exists():
        try:
            gemessen = junit_dauern(pfad)
        except (ValueError, ET.ParseError):
            gemessen = None
        if gemessen is not None:
            ohne = sum(1 for n in nodeids if n not in gemessen)
    return {"erzeugt": _tage(kopf.get("Erzeugt", ""), heute), "gemessen": _tage(kopf.get("Gemessen", ""), heute),
            "schwelle": kopf.get("Schwelle", "?"), "ohne_messung": ohne}


def geaenderte_testdateien(rootdir: Path) -> set[str]:
    """Testdateien (relativ zu ``rootdir``), die gegen ``HEAD`` geändert oder neu sind."""
    return {z for z in geaenderte_dateien(rootdir) if Path(z).name.startswith("test_")}


def geaenderte_dateien(rootdir: Path) -> set[str]:
    """``.py``-Dateien unter ``backend/tests`` (relativ zu ``rootdir``), die gegen ``HEAD`` geändert oder neu sind."""
    befehle = (["git", "-C", str(rootdir), "diff", "--name-only", "--relative", "HEAD", "--", "backend/tests"],
               ["git", "-C", str(rootdir), "ls-files", "-o", "--exclude-standard", "--", "backend/tests"])
    out: set[str] = set()
    for befehl in befehle:
        r = subprocess.run(befehl, capture_output=True, text=True)
        if r.returncode != 0:
            raise pytest.UsageError(f"Commit-Satz: {' '.join(befehl)} schlug fehl: {r.stderr.strip()}")
        out |= {z for z in r.stdout.splitlines() if z.endswith(".py")}
    return out


def _eingebunden(baum: ast.AST, module: set[str]) -> set[str]:
    """Namen der Module unter ``backend/tests``, die ein Syntaxbaum direkt einbindet."""
    out: set[str] = set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            for a in knoten.names:
                teile = a.name.split(".")
                out.add(teile[2] if teile[:2] == ["backend", "tests"] and len(teile) > 2 else a.name)
        elif isinstance(knoten, ast.ImportFrom):
            quelle = knoten.module or ""
            if quelle == "backend.tests" or (knoten.level and not quelle):
                out |= {a.name for a in knoten.names}
            elif quelle.startswith("backend.tests."):
                out.add(quelle.split(".")[2])
            else:
                out.add(quelle.split(".")[0])
    return out & module


def einbindungen(tests_dir: Path) -> dict[str, set[str]]:
    """Dateiname eines Moduls unter ``backend/tests`` → Testdateien (``backend/tests/test_….py``), die es direkt einbinden."""
    module = {p.stem for p in tests_dir.glob("*.py")}
    out: dict[str, set[str]] = defaultdict(set)
    for datei in sorted(tests_dir.glob("test_*.py")):
        try:
            baum = ast.parse(datei.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for name in _eingebunden(baum, module) - {datei.stem}:
            out[f"{name}.py"].add(f"backend/tests/{datei.name}")
    return out


def hilfsdateien_ziehen(geaendert: set[str], tests_dir: Path, nacht: set[str]) -> tuple[set[str], list, list]:
    """(gezogene Testdateien, [(Hilfsdatei, Zahl der Testdateien, zusätzliche Nacht-Tests)], [Infrastruktur-Dateien])."""
    kandidaten = sorted(Path(z).name for z in geaendert)
    infrastruktur = [n for n in kandidaten if n in INFRASTRUKTUR]
    rest = [n for n in kandidaten if n not in INFRASTRUKTUR]
    if not rest:
        return set(), [], infrastruktur
    einb = einbindungen(tests_dir)
    schon = {z for z in geaendert if Path(z).name.startswith("test_")}
    gezogen, zeilen = set(), []
    for name in rest:
        dateien = einb.get(name, set())
        neu = dateien - schon
        zeilen.append((name, len(dateien), sum(1 for t in nacht if t.split("::")[0] in neu)))
        gezogen |= dateien
    return gezogen, [z for z in zeilen if z[1]], infrastruktur


def volle_sammlung(config) -> bool:
    """Ganze Suite gesammelt: ohne Pfad (``testpaths``) oder genau das Testverzeichnis."""
    tests = (Path(str(config.rootpath)) / "backend" / "tests").resolve()
    pfade = [a.split("::")[0] for a in config.args]
    return bool(pfade) and all(Path(config.invocation_params.dir, p).resolve() == tests for p in pfade)


def waechter(item, ausdruck) -> bool:
    from _pytest.mark import KeywordMatcher

    return ausdruck.evaluate(KeywordMatcher.from_item(item))


def auswaehlen(items: list, nacht: set[str], geaendert: set[str], ist_waechter) -> tuple[list, list]:
    """(behalten, ausgelassen): ausgelassen wird ein Test der Nacht-Liste außerhalb geänderter Dateien und der Wächter-Liste."""
    behalten, weg = [], []
    for it in items:
        if it.nodeid in nacht and it.nodeid.split("::")[0] not in geaendert and not ist_waechter(it):
            weg.append(it)
        else:
            behalten.append(it)
    return behalten, weg


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    if not an():
        return
    from _pytest.mark.expression import Expression

    nacht = set(lies_liste())
    if not nacht:
        raise pytest.UsageError(f"Commit-Satz: {LISTE} fehlt oder ist leer — {NEU_ERZEUGEN}")
    if volle_sammlung(config):
        verwaist = sorted(nacht - {it.nodeid for it in items})
        if verwaist:      # ein einziger roter Test statt Abbruch: unter -n verkraftet xdist keinen Abbruch in der Sammlung
            items[:] = [Verwaist.from_parent(session, name="nacht_liste_verwaist", eintraege=verwaist)]
            return
    rootdir = Path(str(config.rootpath))
    alle = geaenderte_dateien(rootdir)
    geaendert = {z for z in alle if Path(z).name.startswith("test_")}
    gezogen, hilfen, infrastruktur = hilfsdateien_ziehen(alle, rootdir / "backend" / "tests", nacht)
    ausdruck = Expression.compile(WAECHTER_K)
    behalten, weg = auswaehlen(items, nacht, geaendert | gezogen, lambda it: waechter(it, ausdruck))
    items[:] = behalten
    _STAND.update(ausgelassen=len(weg), liste=len(nacht), geaendert=len(geaendert), hilfen=hilfen,
                  infrastruktur=infrastruktur)
    if hasattr(config, "workeroutput"):
        config.workeroutput["commit_satz"] = dict(_STAND)


def pytest_collection_finish(session):
    """Nach aller Auswahl (auch Gegenproben, Wächter-Weg): Datum der Liste und Tests ohne Messung für die Zeile «Nacht-Liste»."""
    if not an() or "liste" not in _STAND:
        return
    laufend = [it.nodeid for it in session.items if isinstance(it, pytest.Function)]
    _STAND["stand"] = stand_der_liste(laufend, lies_kopf())
    if hasattr(session.config, "workeroutput"):
        session.config.workeroutput["commit_satz"] = dict(_STAND)


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):  # noqa: ARG001
    stand = getattr(node, "workeroutput", {}).get("commit_satz")
    if stand:
        _STAND.update(stand)


def pytest_report_header(config):  # noqa: ARG001
    if an():
        return [f"Commit-Satz an ({SCHALTER}=1): Nacht-Liste {len(lies_liste())} Einträge, {LISTE.name}"]
    return []


def zeilen() -> list[str]:
    if not an() or not _STAND:
        return []
    out = [f"Hilfsdatei geändert: {name} · {n} einbindende Testdateien · {nacht} Nacht-Tests zusätzlich"
           for name, n, nacht in _STAND.get("hilfen", [])]
    out += [f"Test-Infrastruktur geändert: {name} — volle Suite fährt der Nachtlauf" for name in _STAND.get("infrastruktur", [])]
    stand = _STAND.get("stand")
    if stand:
        ohne = stand["ohne_messung"]
        out.append(f"Nacht-Liste: erzeugt {stand['erzeugt']} · Messung vom {stand['gemessen']} · Schwelle {stand['schwelle']} · "
                   + (f"{ohne} laufende Tests ohne Messung" if ohne is not None else "Messung nicht lesbar — Tests ohne "
                      "Messung nicht gezählt"))
    out.append(f"Commit-Satz: {_STAND['ausgelassen']} Nacht-Tests ausgelassen (Nacht-Liste {_STAND['liste']} Einträge; "
               f"immer dabei: {_STAND['geaendert']} geänderte/neue Testdateien, die Einbinder geänderter Hilfsdateien und die "
               f"Wächter-Liste)")
    return out


def pytest_terminal_summary(terminalreporter, exitstatus, config):  # noqa: ARG001
    for text in zeilen():
        terminalreporter.write_line(text)
