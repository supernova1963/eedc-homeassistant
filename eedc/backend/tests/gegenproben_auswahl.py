"""Wochen-Lauf: Gegenproben (Sprengsatz-Varianten), N9-Matrix-Zellen und Übergangs-Tests aus dem Regel-Lauf (Test-Index Stufe 3,
Phase B; Entscheide Gernot 2.12.2026). Drei benannte Gruppen in einer Liste (``gegenproben.txt``: ``nodeid<TAB>Gruppe``) —
gestrichen wird nichts, es ändert sich nur, wann sie laufen; eine Gruppe lässt sich einzeln zurückholen (``GRUPPEN``).

**Matrix-Zelle:** ``test_ein_sensor_je_feld_n9.py`` prüft «eine Quellen-Änderung löscht alles Abgeleitete» als Matrix Feldart × Weg
(56 Zellen). Im Regel-Lauf bleiben die Vertreter ``N9_VERTRETER`` (jede Feldart, jeder Weg, die gesperrte Zelle); die übrigen
Zellen laufen im Wochen-Lauf. **Übergang:** ``UEBERGANG`` — Tests, die den Einzug beim Update von ≤ 4.3.2 selbst prüfen (nicht
die, die nur eine Übergangswelt benutzen und dauerhafte Regeln prüfen).

**Was eine Gegenprobe ist** (geschlossene Regel, ``ist_gegenprobe``): eine Probe, die das Produkt absichtlich bricht und prüft,
dass der Test das merkt — sie prüft den Test, nicht das Produkt. Erkannt an der Parametrisierung, nicht am Namen allein:
(1) eine Parameter-Achse einer Testfunktion, auf der eine id ``gebaut`` heißt oder ``sprengsatz`` enthält — jede andere id auf
dieser Achse ist eine Gegenprobe (trägt die Achse kein ``gebaut``, nur die ids mit ``sprengsatz``); (2) ein Parameter namens
``sprengsatz`` mit einem Wert außer ``False``/``None``/``"gebaut"``; (3) eine Testfunktion, deren Name ``sprengsatz`` trägt —
außer in den Dateien ``WAECHTER_SELBSTPROBEN``: dort ist sie die Selbstprobe eines Wächters (Positivliste, Register, Größen-
Übersicht, Lösungswege und Ziele des Daten-Checkers) und bleibt im Regel-Lauf (Entscheid Master 2.12.2026).
Die Liste ``gegenproben.txt`` erzeugt ``scripts/gegenproben.py erzeugen`` aus der Sammlung; ``… pruefen`` meldet, wo Liste
und Regel auseinanderlaufen. Was nicht in der Liste steht, läuft — eine neue Gegenprobe läuft mit, bis die Liste neu erzeugt ist.

**Wann sie laufen:** mit ``EEDC_GEGENPROBEN=1`` (UTC-Job auf GitHub bei jedem Release; Nachtlauf sonntags, außer GitHub hat sie
in den letzten 7 Tagen grün gefahren — ``scripts/suite-nachtlauf.sh``) und immer in einer gegen ``HEAD`` geänderten oder neuen
Testdatei (wie der Commit-Satz). Die Wächter-Liste läuft immer ganz. **Sonst** werden die Gegenproben aus der Sammlung genommen,
nicht abgewählt — die Summenzeile bleibt ``N passed``; die Zahl steht in der Zeile «Gegenproben: …» vor der Summenzeile.

**Verwaiste Einträge:** wird die ganze Suite gesammelt, ist ein Eintrag, den die Sammlung nicht kennt, ein roter Test
(«Gegenproben-Liste neu erzeugen»). Eingehängt in ``conftest.py`` (``pytest_configure``).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCHALTER = "EEDC_GEGENPROBEN"
ERZEUGEN = "EEDC_GEGENPROBEN_ERZEUGEN"
LISTE = Path(__file__).with_name("gegenproben.txt")
NEU_ERZEUGEN = "Gegenproben-Liste neu erzeugen (scripts/gegenproben.py erzeugen)"
_STAND: dict = {}
GRUPPEN = ("Gegenprobe", "Matrix-Zelle", "Übergang")
_N9 = "backend/tests/test_ein_sensor_je_feld_n9.py::"
#: N9-Matrix: Testfunktion → Vertreter (ids ``Feldart-Weg``), die im Regel-Lauf bleiben. Hälfte 1: jede der 8 Feldarten einmal,
#: jeder der 5 Löschwege mindestens einmal, die gesperrte Zelle (wp_strom-W6c); bevorzugt die Zelle mit den meisten Produktzeilen,
#: die keine Schwester ausführt (Abdeckung 1.12.2026: wallbox-W6b +83, stand-W6b +67, netz-W3 +16, tageswert-W3 +11,
#: eauto_heim_gesamt-W6c +10), sonst die billigste. Hälfte 2: W2 und W4 je einmal (stand-W2 +356, wallbox-W4 +27).
N9_VERTRETER = {
    _N9 + "test_loeschweg_laesst_nichts_aus_den_geloeschten_werten": frozenset({
        "wallbox-W6b", "stand-W6b", "netz-W3", "tageswert-W3", "eauto_heim_gesamt-W6c", "speicher-W6a", "wp_strom-W6c",
        "pv-W1"}),
    _N9 + "test_ohne_loeschen_ab_t1_wie_die_vergleichswelt": frozenset({"stand-W2", "wallbox-W4"}),
}
#: Übergang ≤ 4.3.2 (Einzug beim Update): Datei oder Testfunktion (Präfix der nodeid).
UEBERGANG = (
    "backend/tests/test_ein_sensor_je_feld_update.py::",                                   # L9: Einzug beim Update, alle Datenlagen
    "backend/tests/test_ein_sensor_je_feld_2b.py::test_h16_kein_tag_vor_dem_einfrieren_aller_felder",   # H16: Einzüge des Updates
    "backend/tests/test_ein_sensor_je_feld_2b.py::test_h16_nie_zwei_einzuege_zugleich",                 # H16: Sperre der Update-Einzüge
    "backend/tests/test_ein_sensor_je_feld_n6.py::test_pp1_uebernahme_ohne_werte_davor",     # PP1: Einzug des Updates ohne Werte davor
    "backend/tests/test_ein_sensor_je_feld_4a.py::test_4a_monatswert_ueberholt_nach_dem_update",  # L10: Checker nach dem Update
    "backend/tests/test_ein_sensor_je_feld_2o.py::test_nachfuellen_liest_die_marke_neu",     # N1-Marke: Nachfüllen vor dem Update-Einzug
)
#: Dateien, deren Funktionen mit ``sprengsatz`` im Namen Selbstproben eines Wächters sind, keine Gegenproben teurer Welt-Tests
#: (Regel (3) gilt hier nicht): Diagnose-Paket (W-7a … W-7d, G-1), Übersicht der Größen, Lösungswege und Ziele des Daten-Checkers.
WAECHTER_SELBSTPROBEN = frozenset({"test_diagnose_paket.py", "test_diagnose_paket_auszug.py", "test_diagnose_paket_register.py",
                                   "test_groessen_uebersicht.py", "test_daten_checker_loesungswege.py",
                                   "test_daten_checker_ziele.py"})


def an() -> bool:
    """Gegenproben fahren?"""
    return os.environ.get(SCHALTER, "").strip() == "1"


def lies_gruppen(pfad: Path = LISTE) -> dict[str, str]:
    """nodeid → Gruppe (ohne Gruppe in der Zeile: «Gegenprobe»)."""
    if not pfad.exists():
        return {}
    out = {}
    for z in pfad.read_text(encoding="utf-8").splitlines():
        if z.strip() and not z.startswith("#"):
            nodeid, _, gruppe = z.strip().partition("\t")
            out[nodeid] = gruppe or "Gegenprobe"
    return out


def lies_liste(pfad: Path = LISTE) -> list[str]:
    return sorted(lies_gruppen(pfad))


def gruppen(items: list) -> dict[str, str]:
    """Alle Tests des Wochen-Laufs einer Sammlung mit ihrer Gruppe; eine Gegenprobe bleibt Gegenprobe."""
    out = {n: "Gegenprobe" for n in gegenproben(items)}
    for it in items:
        if it.nodeid in out:
            continue
        funktion, _, ids = it.nodeid.partition("[")
        if funktion in N9_VERTRETER and ids.rstrip("]") not in N9_VERTRETER[funktion]:
            out[it.nodeid] = "Matrix-Zelle"
        elif it.nodeid.startswith(UEBERGANG):
            out[it.nodeid] = "Übergang"
    return out


def _achsen_teile(item) -> list[list[str]]:
    cs = getattr(item, "callspec", None)
    return [x.split("-") for x in getattr(cs, "_idlist", [])] if cs is not None else []


def gegenproben(items: list) -> list[str]:
    """Die Gegenproben einer Sammlung nach der Regel im Modul-Kopf (nodeids, sortiert)."""
    je_funktion: dict[str, list] = {}
    for it in items:
        je_funktion.setdefault(it.nodeid.split("[")[0], []).append(it)
    out = []
    for gruppe in je_funktion.values():
        achsen = {}          # Position → trägt die Achse ``gebaut``?
        for it in gruppe:
            for i, teile in enumerate(_achsen_teile(it)):
                if any(t == "gebaut" or "sprengsatz" in t for t in teile):
                    achsen[i] = achsen.get(i, False) or any("gebaut" in _achsen_teile(x)[i]
                                                            for x in gruppe if len(_achsen_teile(x)) > i)
        for it in gruppe:
            teile = _achsen_teile(it)
            treffer = any(("gebaut" not in teile[i]) if gebaut else any("sprengsatz" in t for t in teile[i])
                          for i, gebaut in achsen.items() if i < len(teile))
            params = getattr(getattr(it, "callspec", None), "params", {}) or {}
            if not achsen:
                treffer = any(v not in (False, None, "gebaut") for k, v in params.items() if "sprengsatz" in k.lower())
            selbstprobe = it.nodeid.split("::")[0].rsplit("/", 1)[-1] in WAECHTER_SELBSTPROBEN
            if treffer or ("sprengsatz" in getattr(it, "originalname", it.name) and not selbstprobe):
                out.append(it.nodeid)
    return sorted(out)


class Verwaist(pytest.Item):
    """Steht anstelle des Laufs, wenn die Liste Einträge trägt, die die volle Sammlung nicht kennt."""

    def __init__(self, *, eintraege: list[str], **kw):
        super().__init__(**kw)
        self.eintraege = eintraege

    def runtest(self):
        raise AssertionError(f"Gegenproben: {len(self.eintraege)} Einträge der Liste kennt die Sammlung nicht "
                             f"(z. B. {self.eintraege[:3]}) — {NEU_ERZEUGEN}")

    def repr_failure(self, excinfo, style=None):
        return str(excinfo.value)

    def reportinfo(self):
        return LISTE, 0, "Gegenproben-Liste"


def _geaenderte_testdateien(rootdir: Path) -> set[str]:
    """Gegen ``HEAD`` geänderte oder neue Testdateien; ohne git (Abzug ohne Commit) keine."""
    out: set[str] = set()
    for befehl in (["git", "-C", str(rootdir), "diff", "--name-only", "--relative", "HEAD", "--", "backend/tests"],
                   ["git", "-C", str(rootdir), "ls-files", "-o", "--exclude-standard", "--", "backend/tests"]):
        try:
            r = subprocess.run(befehl, capture_output=True, text=True)
        except OSError:
            return set()
        if r.returncode != 0:
            return set()
        out |= {z for z in r.stdout.splitlines() if Path(z).name.startswith("test_") and z.endswith(".py")}
    return out


@pytest.hookimpl(tryfirst=True)      # vor der Abwahl durch -k/-m: die Prüfung auf verwaiste Einträge sieht die volle Sammlung
def pytest_collection_modifyitems(session, config, items):
    ziel = os.environ.get(ERZEUGEN)
    if ziel:
        g = gruppen(items)
        Path(ziel).write_text("".join(f"{n}\t{g[n]}\n" for n in sorted(g)), encoding="utf-8")
        return
    if an():
        return
    from _pytest.mark.expression import Expression

    from backend.tests.commit_satz_auswahl import WAECHTER_K, volle_sammlung, waechter

    je = lies_gruppen()
    liste = set(je)
    if not liste:
        return
    if volle_sammlung(config):
        verwaist = sorted(liste - {it.nodeid for it in items})
        if verwaist:
            items[:] = [Verwaist.from_parent(session, name="gegenproben_liste_verwaist", eintraege=verwaist)]
            return
    geaendert = _geaenderte_testdateien(Path(str(config.rootpath)))
    ausdruck = Expression.compile(WAECHTER_K)
    behalten, weg = [], []
    for it in items:
        if it.nodeid in liste and it.nodeid.split("::")[0] not in geaendert and not waechter(it, ausdruck):
            weg.append(it)
        else:
            behalten.append(it)
    items[:] = behalten
    zaehl = {g: sum(1 for it in weg if je.get(it.nodeid) == g) for g in GRUPPEN}
    _STAND.update(ausgelassen=len(weg), liste=len(liste), geaendert=len(geaendert), gruppen=zaehl)
    if hasattr(config, "workeroutput"):
        config.workeroutput["gegenproben"] = dict(_STAND)


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):  # noqa: ARG001
    stand = getattr(node, "workeroutput", {}).get("gegenproben")
    if stand:
        _STAND.update(stand)


def zeilen() -> list[str]:
    if an():
        return [f"Wochen-Lauf: alle dabei ({SCHALTER}=1; Liste {len(lies_liste())} Einträge)"]
    if not _STAND:
        return []
    g = _STAND.get("gruppen", {})
    return [f"Wochen-Lauf: Gegenproben {g.get('Gegenprobe', 0)} · Matrix {g.get('Matrix-Zelle', 0)} · Übergang "
            f"{g.get('Übergang', 0)} ausgelassen (zusammen {_STAND['ausgelassen']}; Liste {_STAND['liste']} Einträge; dabei: "
            f"{_STAND['geaendert']} geänderte/neue Testdateien und die Wächter-Liste; {SCHALTER}=1 fährt alle)"]


def pytest_terminal_summary(terminalreporter, exitstatus, config):  # noqa: ARG001
    for text in zeilen():
        terminalreporter.write_line(text)
