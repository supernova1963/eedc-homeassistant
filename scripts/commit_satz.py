#!/usr/bin/env python3
"""Commit-Satz: erzeugt die Nacht-Liste aus den Dauern je Test (Projekt-Hygiene Stufe 1, 20.12.2026; vorher Test-Index Stufe 3,
Teil E, 1.12.2026).

**Regel (Projekt-Hygiene Stufe 1, Go Gernot 20.12.2026: «der Commit wartet nur auf das Billige, Teures läuft nachts»).** Im
Commit-Lauf (``EEDC_COMMIT_SATZ=1``, ``scripts/commit-gate.sh``) laufen **alle Tests außer denen der Nacht-Liste**. Nacht-Test
ist jeder Test, dessen gemessene Dauer — Auf- und Abbau eingeschlossen (JUnit ``time`` = setup + call + teardown), aus einem Lauf
ohne Abdeckung — die ``--schwelle`` erreicht (Vorgabe 1 s; die Liste nennt ihre im Kopf), dazu die Funktionen einer geteilten
Welt (unten). Ausgenommen: Tests der Wächter-Liste (laufen immer) und die Gegenproben (``gegenproben.txt``; laufen weder im
Commit-Satz noch in der Regel-Suite). Was nicht in der Liste steht oder keine Messung hat, läuft — ein neuer Test läuft von selbst mit, bis die Liste neu erzeugt ist. Immer dabei, auch wenn sie in der Liste
stehen: geänderte/neue Testdateien, die Einbinder geänderter Hilfsdateien und die Wächter-Liste
(``eedc/backend/tests/commit_satz_auswahl.py``). Die volle Suite (Nachtlauf, CI, Release) fährt alle Tests.

**Geteilte Welt (Regel 2, Halt-Entscheid des Masters 20.12.2026).** Manche Dateien bauen eine Welt einmal je Prozess und
teilen sie über viele Instanzen einer Test-Funktion (Matrix-Zellen): in der Nacht-Messung trägt der erste Frager die Kosten, im
Commit-Satz ohne ihn ein billiger. Eine **Satz-Messung** (ein gewöhnlicher Gate-Lauf mit JUnit über ``PYTEST_ADDOPTS``) zeigt das:
Test-Funktion = nodeid ohne den Parameter-Teil «[…]»; brauchen ihre Instanzen dort zusammen mindestens ``--mehrzeit`` Sekunden
(Vorgabe 20) länger als dieselben Instanzen in der Nacht-Messung, steht die Funktion mit **allen** Instanzen (Nacht-Messung und
``--sammlung``) auf der Liste — außer Wächter-Liste und Gegenproben. **Kein Pendeln (Regel 3):** die Funktionen stehen als
erzeugter Abschnitt im Kopf (``# Satz-Messung:`` mit Pfad, md5, Datum, Runde; ``# Welt: +N s <funktion> (Runde r)``); eine
Neu-Erzeugung ohne ``--satz-messung`` übernimmt ihn aus der bisherigen Liste (``--aus``), eine mit ``--satz-messung`` ersetzt ihn,
``--ohne-geteilte-welt`` verwirft ihn. **Höchstens zwei Runden (Regel 5):** ``--satz-messung`` zweimal — Runde 1 (Gate mit der
Liste nach der Schwelle), Runde 2 (Gate mit der Liste nach Runde 1); der Abschnitt vereinigt beide. **Nur grüne Läufe (Regel 6):**
eine JUnit mit failure/error oder Sammelfehler-Eintrag lehnt der Erzeuger mit Meldung ab.

Bis 20.12.2026 kamen nur teure Tests auf die Liste, deren Produktzeilen der übrige Satz deckte (gierige Überdeckung aus einer
Abdeckungs-Datei); die übrigen 267 teuren Tests blieben im Commit-Satz. Die Rechnung steht in der Geschichte dieser Datei
(Commit 080ea991c) für Stufe 3 (Auswahl aus der Landkarte).

**Messung.** Der Nachtlauf (``scripts/suite-nachtlauf.sh``) legt je Lauf die JUnit ab:
``~/.cache/eedc/nachtlauf/dauern/<Datum>_<Uhrzeit>_<Gedächtnis>.xml`` (``EEDC_DAUERN_ABLAGE``; die 14 jüngsten bleiben). Ohne
``--junit`` nimmt ``erzeugen`` die jüngste mit Gedächtnis ``an`` (sonntags ``pruefen`` rechnet jede Welt-Vorgeschichte neu, die
Dauern liegen dort höher). Satz-Messungen gehören nach ``~/.cache/eedc/commit-gate/`` (``commit-gate.sh`` schreibt von sich aus
keine JUnit). **Erzeugt wird von Hand bzw. durch den Master** — kein Lauf schreibt die Liste selbst; die Liste ist eine
Repo-Datei und kommt mit dem nächsten Commit-Paket.

Befehle (mit dem venv-Python, das Modul liest ``backend.tests.commit_satz_auswahl``; aus dem Repo-Wurzelverzeichnis):
  commit_satz.py erzeugen [--junit J.xml] [--schwelle 1] [--sammlung S.txt] [--aus eedc/backend/tests/nacht_tests.txt]
                          [--satz-messung G1.xml [--satz-messung G2.xml]] [--mehrzeit 20] [--ohne-geteilte-welt]
      ``--sammlung``: nodeids der heutigen Sammlung (``pytest --collect-only -q``, eine je Zeile) — Tests der Messung, die es
      nicht mehr gibt, kommen nicht auf die Liste (sonst ist der Commit-Lauf rot: «verwaiste Einträge»).
  commit_satz.py zeigen [--junit J.xml] [--liste …] [--schwelle 1] [--satz-messung G.xml] [--mehrzeit 20]
      rechnet die heutige Liste gegen eine Messung: Nacht-Tests, Commit-Satz (Summe der Dauern, ÷ 6 für -n 6), Tests der
      Messung über der Schwelle, die nicht auf der Liste stehen (Anlass, die Liste neu zu erzeugen); mit ``--satz-messung`` die
      Tabelle «Mehrzeit je Funktion» dieses Laufs.
  beide: [--gegenproben eedc/backend/tests/gegenproben.txt]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eedc"))
from backend.tests.commit_satz_auswahl import MESSUNGEN, WAECHTER_K, junit_dauern  # noqa: E402

WAECHTER_WOERTER = tuple(w.strip() for w in WAECHTER_K.split(" or "))
LISTE_VORGABE = "eedc/backend/tests/nacht_tests.txt"
GEGENPROBEN_VORGABE = "eedc/backend/tests/gegenproben.txt"
SCHWELLE_VORGABE = 1.0   # mit 2 s verfehlte der Commit-Satz das Ziel 5 min (Projekt-Hygiene Stufe 1, 20.12.2026)
ARBEITER = 6      # -n des Commit-Gates
MEHRZEIT_VORGABE = 20.0
RUNDEN = 2        # Regel 5: höchstens zwei Satz-Messungen
SATZ_MARKE = "# Satz-Messung: "
WELT_MARKE = "# Welt: "
_WELT_ZEILE = re.compile(r"^\+(-?[\d.]+) s (\S+) \(Runde (\d+)\)$")


def ist_waechter(nodeid: str) -> bool:
    """Näherung des ``-k``-Ausdrucks über die nodeid (Teilwort, ohne Groß/klein) — nimmt eher zu viele als zu wenige."""
    n = nodeid.lower()
    return any(w in n for w in WAECHTER_WOERTER)


def lies_zeilen(pfad: str | Path) -> list[str]:
    with open(pfad, encoding="utf-8") as f:
        return [z.strip() for z in f if z.strip() and not z.startswith("#")]


def juengste_messung(ablage: Path = MESSUNGEN, gedaechtnis: str = "an") -> Path:
    kandidaten = sorted(ablage.glob(f"*_{gedaechtnis}.xml")) if ablage.is_dir() else []
    if not kandidaten:
        raise SystemExit(f"Keine Messung *_{gedaechtnis}.xml in {ablage} — --junit angeben oder den Nachtlauf abwarten.")
    return kandidaten[-1]


def gemessen_am(junit: Path) -> str:
    """Zeitstempel des Laufs (``testsuite``-Attribut ``timestamp``), sonst die Änderungszeit der Datei."""
    for _e, el in ET.iterparse(str(junit), events=("start",)):
        if el.tag == "testsuite" and el.get("timestamp"):
            return el.get("timestamp")[:19]
    return dt.datetime.fromtimestamp(junit.stat().st_mtime).isoformat(timespec="seconds")


def nacht_tests(dauer: dict[str, float], schwelle: float, ohne: set[str]) -> list[str]:
    """Die Regel: jeder gemessene Test mit Dauer ≥ Schwelle, außer Wächter-Liste und ``ohne`` (Gegenproben)."""
    return sorted(t for t, s in dauer.items() if s >= schwelle and t not in ohne and not ist_waechter(t))


def _gegenproben(pfad: str) -> set[str]:
    return {z.split("\t")[0] for z in lies_zeilen(pfad)} if pfad and os.path.exists(pfad) else set()   # «nodeid<TAB>Gruppe»


def _md5(pfad: Path) -> str:
    h = hashlib.md5()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _kurz(pfad: Path) -> str:
    heim = str(Path.home())
    s = str(pfad)
    return "~" + s[len(heim):] if s.startswith(heim + os.sep) else s


def pruefe_junit(pfad: Path) -> None:
    """Regel 6: nur die JUnit eines grünen Laufs taugt als Messung — failure/error an einem Test, ein Sammelfehler-Eintrag
    (``file`` keine ``.py``, etwa ``nacht_tests.txt`` bei «verwaist») oder Fehlerzähler der ``testsuite`` lehnen sie ab."""
    rot: list[str] = []
    zaehler = 0
    for _e, el in ET.iterparse(str(pfad)):
        if el.tag == "testcase":
            datei = el.get("file") or ""
            fehler = [k.tag for k in el if k.tag in ("failure", "error")]
            if fehler or not datei.endswith(".py"):
                rot.append(f"{datei or '?'}::{el.get('name')} ({', '.join(fehler) or 'Sammelfehler'})")
            el.clear()
        elif el.tag == "testsuite":
            zaehler += int(el.get("failures") or 0) + int(el.get("errors") or 0)
    if rot or zaehler:
        raise SystemExit(f"Messung abgelehnt: {_kurz(pfad)} ist kein grüner Lauf — {len(rot) or zaehler} Einträge mit "
                         f"failure/error oder Sammelfehler (z. B. {rot[:3]}). Nur die JUnit eines grünen Laufs taugt als Messung.")


def lies_messung(pfad: Path) -> dict[str, float]:
    pruefe_junit(pfad)
    return junit_dauern(pfad)


def _messung(a) -> tuple[Path, dict[str, float]]:
    junit = Path(a.junit) if a.junit else juengste_messung()
    return junit, lies_messung(junit)


def funktion_von(nodeid: str) -> str:
    """Test-Funktion = nodeid ohne den Parameter-Teil «[…]»."""
    return nodeid.split("[", 1)[0]


def mehrzeit_je_funktion(satz: dict[str, float], nacht: dict[str, float]) -> dict[str, float]:
    """Je Test-Funktion: Summe (Dauer in der Satz-Messung − Dauer in der Nacht-Messung) über ihre Instanzen, die beide kennen."""
    out: dict[str, float] = defaultdict(float)
    for t, s in satz.items():
        if t in nacht:
            out[funktion_von(t)] += s - nacht[t]
    return dict(out)


def lies_welt(pfad: str | Path) -> dict | None:
    """Der erzeugte Abschnitt «Geteilte Welt» aus dem Kopf einer Liste: Satz-Messungen, Mehrzeit, Funktion → (Sekunden, Runde)."""
    if not os.path.exists(pfad):
        return None
    kopf = []
    with open(pfad, encoding="utf-8") as f:
        for z in f:
            if not z.startswith("#"):
                break
            kopf.append(z.rstrip("\n"))
    satz = [z[len(SATZ_MARKE):] for z in kopf if z.startswith(SATZ_MARKE)]
    welt = {}
    for z in kopf:
        treffer = _WELT_ZEILE.match(z[len(WELT_MARKE):]) if z.startswith(WELT_MARKE) else None
        if treffer:
            welt[treffer.group(2)] = (float(treffer.group(1)), int(treffer.group(3)))
    mehrzeit = next((z.split(": ", 1)[1].split(" ")[0] for z in kopf if z.startswith("# Mehrzeit: ")), None)
    if not satz:
        return None
    return {"satz": satz, "mehrzeit": float(mehrzeit) if mehrzeit else MEHRZEIT_VORGABE, "welt": welt}


def _welt_aus_satz_messungen(pfade: list[str], nacht: dict[str, float], mehrzeit: float) -> dict:
    if len(pfade) > RUNDEN:
        raise SystemExit(f"Höchstens {RUNDEN} Satz-Messungen (Runde 1 und 2, Regel 5) — angegeben: {len(pfade)}.")
    satz, welt = [], {}
    for runde, p in enumerate(pfade, start=1):
        pfad = Path(p)
        mehr = mehrzeit_je_funktion(lies_messung(pfad), nacht)
        satz.append(f"{_kurz(pfad)} (md5 {_md5(pfad)}, gemessen {gemessen_am(pfad)}, Runde {runde})")
        for f, m in mehr.items():
            if m >= mehrzeit and not ist_waechter(f) and f not in welt:
                welt[f] = (m, runde)
    return {"satz": satz, "mehrzeit": mehrzeit, "welt": welt}


def geteilte_welt(a, nacht: dict[str, float]) -> dict | None:
    """Regel 3: neue Satz-Messungen ersetzen den Abschnitt, ohne sie bleibt der der bisherigen Liste, der Schalter verwirft ihn."""
    if a.ohne_geteilte_welt:
        return None
    if a.satz_messung:
        return _welt_aus_satz_messungen(a.satz_messung, nacht, a.mehrzeit)
    return lies_welt(a.aus)


def _welt_kopf(welt: dict | None) -> list[str]:
    if not welt:
        return []
    zeilen = ["# Geteilte Welt (erzeugt, nicht von Hand): Test-Funktionen (nodeid ohne «[…]»), deren Instanzen in einer Satz-Messung "
              "(Gate-Lauf mit JUnit) zusammen ab der Mehrzeit länger brauchten als in der Nacht-Messung — alle ihre Instanzen stehen unten.",
              f"# Mehrzeit: {welt['mehrzeit']:g} s"]
    zeilen += [SATZ_MARKE + s for s in welt["satz"]]
    zeilen += [f"{WELT_MARKE}+{m:.0f} s {f} (Runde {r})" for f, (m, r) in sorted(welt["welt"].items(), key=lambda x: -x[1][0])]
    return zeilen


def erzeugen(a) -> int:
    junit, dauer = _messung(a)
    welt = geteilte_welt(a, dauer)
    gegen = _gegenproben(a.gegenproben)
    if a.sammlung:
        da = {z for z in lies_zeilen(a.sammlung) if "::" in z}
        weg = len([t for t in dauer if t not in da])
        dauer = {t: s for t, s in dauer.items() if t in da}
    else:
        da, weg = set(), None
    schwelle = set(nacht_tests(dauer, a.schwelle, gegen))
    funktionen = set(welt["welt"]) if welt else set()
    welt_tests = {t for t in set(dauer) | da if funktion_von(t) in funktionen and t not in gegen and not ist_waechter(t)}
    nacht = sorted(schwelle | welt_tests)
    s_alle = sum(s for t, s in dauer.items() if t not in gegen)
    s_nacht = sum(dauer.get(t, 0.0) for t in nacht)
    n_satz = sum(1 for t in dauer if t not in gegen) - len([t for t in nacht if t in dauer])
    kopf = [
        "# Nacht-Liste des Commit-Satzes — erzeugt von scripts/commit_satz.py, nicht von Hand ändern.",
        "# Im Commit-Lauf (EEDC_COMMIT_SATZ=1, scripts/commit-gate.sh) laufen alle Tests AUSSER diesen; die volle Suite fährt alle.",
        "# Regel: jeder gemessene Test mit Dauer (Auf- und Abbau eingeschlossen) ab der Schwelle und jede Instanz einer Funktion des "
        "Abschnitts «Geteilte Welt», außer Wächter-Liste und Gegenproben.",
        f"# Erzeugt: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"# Messung: {_kurz(junit)} (md5 {_md5(junit)})",
        f"# Gemessen: {gemessen_am(junit)}",
        f"# Schwelle: {a.schwelle:g} s",
        f"# Gezählt: Tests der Messung {len(dauer)}"
        + (f" (ohne {weg} nicht mehr gesammelte)" if weg is not None else " (ohne Abgleich mit der Sammlung)")
        + f" · ohne {len(gegen & set(dauer))} Gegenproben · Nacht-Tests {len(nacht)} ({s_nacht:.0f} s; über der Schwelle "
        f"{len(schwelle)}, dazu geteilte Welt {len(welt_tests - schwelle)}) · im Commit-Satz {n_satz} gemessene Tests "
        f"({s_alle - s_nacht:.0f} s Nacht-Dauern ≈ {(s_alle - s_nacht) / ARBEITER / 60:.1f} min bei -n {ARBEITER}; Summe der "
        "Einzeldauern — den Aufbau geteilter Welten, den ein verbleibender Test trägt, rechnet sie nicht).",
    ] + _welt_kopf(welt)
    with open(a.aus, "w", encoding="utf-8") as f:
        f.write("\n".join(kopf + nacht) + "\n")
    print("\n".join(kopf))
    return 0


def _mehrzeit_tabelle(pfad: Path, dauer: dict[str, float], mehrzeit: float) -> None:
    satz = lies_messung(pfad)
    mehr = mehrzeit_je_funktion(satz, dauer)
    n_je = defaultdict(int)
    for t in satz:
        n_je[funktion_von(t)] += 1
    ueber = [(f, m) for f, m in mehr.items() if m >= mehrzeit and not ist_waechter(f)]
    print(f"Satz-Messung {_kurz(pfad)} vom {gemessen_am(pfad)} · {len(satz)} Tests, {sum(satz.values()):.0f} s · "
          f"Mehrzeit gegen die Nacht-Messung gesamt {sum(mehr.values()):+.0f} s · Funktionen ab {mehrzeit:g} s: {len(ueber)}")
    print("  Mehrzeit  Instanzen  Wächter  Funktion")
    for f, m in sorted(mehr.items(), key=lambda x: -x[1])[:15]:
        print(f"  {m:+7.0f} s  {n_je[f]:9d}  {'ja' if ist_waechter(f) else '  ':7s}  {f}")


def zeigen(a) -> int:
    junit, dauer = _messung(a)
    gegen = _gegenproben(a.gegenproben)
    liste = set(lies_zeilen(a.liste))
    nacht = [t for t in dauer if t in liste]
    satz = [t for t in dauer if t not in liste and t not in gegen]
    neu_teuer = [t for t in nacht_tests(dauer, a.schwelle, gegen) if t not in liste]
    s_satz = sum(dauer[t] for t in satz)
    welt = lies_welt(a.liste)
    print(f"Messung {_kurz(junit)} vom {gemessen_am(junit)} · {len(dauer)} Tests")
    print(f"Nacht-Liste {len(liste)} Einträge, davon gemessen {len(nacht)} ({sum(dauer[t] for t in nacht):.0f} s) · geteilte Welt "
          + (f"{len(welt['welt'])} Funktionen aus {len(welt['satz'])} Satz-Messung(en)" if welt else "keine"))
    print(f"Commit-Satz (gemessen) {len(satz)} Tests, {s_satz:.0f} s ≈ {s_satz / ARBEITER / 60:.1f} min bei -n {ARBEITER} (Summe der Einzeldauern, ohne den Aufbau geteilter Welten)")
    print(f"Über der Schwelle {a.schwelle:g} s und nicht auf der Liste: {len(neu_teuer)}"
          + (f" (z. B. {neu_teuer[:3]}) — Liste neu erzeugen" if neu_teuer else ""))
    if a.satz_messung:
        _mehrzeit_tabelle(Path(a.satz_messung[-1]), dauer, a.mehrzeit)
    return 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="befehl", required=True)
    e = sub.add_parser("erzeugen")
    e.add_argument("--aus", default=LISTE_VORGABE)
    e.add_argument("--sammlung")
    e.add_argument("--ohne-geteilte-welt", action="store_true", help="den Abschnitt «Geteilte Welt» verwerfen")
    z = sub.add_parser("zeigen")
    z.add_argument("--liste", default=LISTE_VORGABE)
    for s in (e, z):
        s.add_argument("--junit")
        s.add_argument("--schwelle", type=float, default=SCHWELLE_VORGABE)
        s.add_argument("--gegenproben", default=GEGENPROBEN_VORGABE)
        s.add_argument("--satz-messung", action="append", default=[], help="JUnit eines Gate-Laufs (Runde 1, 2)")
        s.add_argument("--mehrzeit", type=float, default=MEHRZEIT_VORGABE)
    a = p.parse_args(argv[1:])
    if a.befehl == "erzeugen" and a.ohne_geteilte_welt and a.satz_messung:
        p.error("--ohne-geteilte-welt und --satz-messung schließen sich aus")
    return erzeugen(a) if a.befehl == "erzeugen" else zeigen(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
