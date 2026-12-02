#!/usr/bin/env python3
"""Gegenproben-Liste erzeugen bzw. prüfen (Test-Index Stufe 3, Phase B; Regel: eedc/backend/tests/gegenproben_auswahl.py).

  scripts/gegenproben.py erzeugen   sammelt die Suite (``--collect-only``), wendet die Regel an, schreibt
                                    eedc/backend/tests/gegenproben.txt (Kopfzeilen mit ``#``: Stand, Zahl)
  scripts/gegenproben.py pruefen    sammelt ebenso und vergleicht mit der Liste: neue Gegenproben (laufen noch im Regel-Lauf)
                                    und verwaiste Einträge; Exit 1 bei Abweichung

Nur Standardbibliothek; pytest kommt aus dem venv des Repos.
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EEDC = REPO / "eedc"
LISTE = EEDC / "backend" / "tests" / "gegenproben.txt"


def sammeln() -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        ziel = Path(tmp) / "gegenproben.txt"
        env = dict(os.environ, EEDC_GEGENPROBEN_ERZEUGEN=str(ziel), EEDC_WELT_GEDAECHTNIS="aus")
        env.pop("EEDC_COMMIT_SATZ", None)
        r = subprocess.run([str(EEDC / "backend" / "venv" / "bin" / "python"), "-m", "pytest", "--collect-only", "-q",
                            "-p", "no:cacheprovider"], cwd=EEDC, env=env, capture_output=True, text=True)
        if r.returncode != 0 or not ziel.exists():
            sys.stderr.write(r.stdout[-2000:] + r.stderr[-2000:])
            raise SystemExit("Sammeln gescheitert")
        return [z for z in ziel.read_text(encoding="utf-8").splitlines() if z.strip()]


def lies() -> list[str]:
    if not LISTE.exists():
        return []
    return [z.strip() for z in LISTE.read_text(encoding="utf-8").splitlines() if z.strip() and not z.startswith("#")]


def zaehlen(zeilen: list[str]) -> str:
    from collections import Counter
    c = Counter(z.split("\t")[1] if "\t" in z else "Gegenprobe" for z in zeilen)
    return " · ".join(f"{g} {n}" for g, n in sorted(c.items()))


def main(argv: list[str]) -> int:
    befehl = argv[1] if len(argv) > 1 else ""
    if befehl == "erzeugen":
        ids = sammeln()
        kopf = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        dateien = len({i.split("::")[0] for i in ids})
        LISTE.write_text(
            f"# Wochen-Lauf (Gegenproben, N9-Matrix-Zellen, Übergang) — erzeugt von scripts/gegenproben.py am {dt.date.today()} "
            f"an {kopf or '?'}\n# {len(ids)} Tests in {dateien} Dateien ({zaehlen(ids)}); Regel: "
            f"eedc/backend/tests/gegenproben_auswahl.py; Zeile = nodeid<TAB>Gruppe\n"
            + "\n".join(ids) + "\n", encoding="utf-8")
        print(f"{LISTE}: {len(ids)} Tests in {dateien} Dateien — {zaehlen(ids)}")
        return 0
    if befehl == "pruefen":
        ids, liste = {z.split("\t")[0] for z in sammeln()}, {z.split("\t")[0] for z in lies()}
        neu, weg = sorted(ids - liste), sorted(liste - ids)
        print(f"Regel {len(ids)} · Liste {len(liste)} · neu (nicht in der Liste) {len(neu)} · verwaist {len(weg)}")
        for x in neu[:20]:
            print("  neu     ", x)
        for x in weg[:20]:
            print("  verwaist", x)
        return 1 if neu or weg else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
