#!/usr/bin/env python3
"""Commit-Satz: erzeugt die Nacht-Liste aus Abdeckung je Test und Testdauern (Test-Index Stufe 3, Teil E, 1.12.2026).

**Regel (Auftrag Stufe 3, Teil E).** Im Commit-Lauf (``EEDC_COMMIT_SATZ=1``, ``scripts/commit-gate.sh``) laufen **alle Tests außer
denen der Nacht-Liste**. Die Nacht-Liste sind teure Tests, deren ausgeführte Produktzeilen der übrige Satz vollständig deckt. Was
nicht in der Liste steht, läuft — ein neuer Test läuft von selbst im Commit-Lauf mit, bis die Liste neu erzeugt ist; der
Commit-Satz kann nur wachsen, nie unbemerkt dünner werden. Die volle Suite (Nachtlauf, CI, Release) fährt alle Tests.

**Rechnung.** Je Test die Menge der ausgeführten Produktzeilen (``setup|run|teardown`` zusammen) aus einer Abdeckungs-Datei mit
Kontext je Test (``pytest --cov=backend --cov-context=test``). Kandidaten für die Nacht-Liste sind nur Tests mit einer Dauer von
mindestens ``--schwelle`` Sekunden (ein schneller Test bleibt immer im Commit-Satz) und keine Tests der Wächter-Liste. Die übrigen
Tests bilden den Grundsatz; aus den Kandidaten wählt eine gierige Überdeckung (neu gedeckte Zeilen je Sekunde, Gleichstand nach
nodeid) so lange, bis jede Zeile gedeckt ist, die die volle Suite ausführt. Was dann übrig bleibt, ist die Nacht-Liste.
Deterministisch: Dateien nach Pfad, Tests nach nodeid.

**Grenze.** Abdeckung zeigt, was ein Test ausführt, nicht, was er prüft. Ein Nacht-Test kann eine Zeile anders prüfen als der
Commit-Satz; er läuft deshalb jede Nacht und vor jedem Release.

Befehle (nur Standardbibliothek; Speicher mit ``ulimit -v`` begrenzen, die Abdeckungs-Datei hat ≈ 66 MB):
  commit_satz.py erzeugen --abdeckung A.coverage --junit J.xml [--schwelle 1.0] [--aus eedc/backend/tests/nacht_tests.txt]
  commit_satz.py pruefen  --abdeckung A.coverage --liste eedc/backend/tests/nacht_tests.txt [--junit J.xml]
      zählt die Zeilen, die die volle Suite deckt und der Commit-Satz nicht (muss 0 sein), und rechnet die Zeiten.
  beide: [--gegenproben eedc/backend/tests/gegenproben.txt] — diese Tests (Wochen-Lauf: Gegenproben, N9-Matrix-Zellen, Übergang) zählen nicht;
         [--sammlung S.txt] — nur Tests, die die heutige Sammlung kennt (``pytest --collect-only -q``, eine nodeid je Zeile).
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import heapq
import os
import sqlite3
import sys
import xml.etree.ElementTree as ET

#: Feste Wächter-Liste (CLAUDE.md Nr. 3) — dieselbe wie in scripts/smoke.sh und backend/tests/commit_satz.py.
WAECHTER_K = ("konformitaet or waechter or wurzelmuster or rechenstellen or komplexitaet or dateilaenge or layer or budget "
              "or uebersicht or schwester")
WAECHTER_WOERTER = tuple(w.strip() for w in WAECHTER_K.split(" or "))
LISTE_VORGABE = "eedc/backend/tests/nacht_tests.txt"
#: Gegenproben (Sprengsatz-Varianten) laufen weder im Commit-Satz noch in der Regel-Suite (Entscheid Gernot 2.12.2026,
#: ``eedc/backend/tests/gegenproben_auswahl.py``) — sie zählen weder zur vollen Suite noch zu den Kandidaten.
GEGENPROBEN_VORGABE = "eedc/backend/tests/gegenproben.txt"


def ist_waechter(nodeid: str) -> bool:
    """Näherung des ``-k``-Ausdrucks über die nodeid (Teilwort, ohne Groß/klein) — nimmt eher zu viele als zu wenige."""
    n = nodeid.lower()
    return any(w in n for w in WAECHTER_WOERTER)


def dauern(junit: str) -> dict[str, float]:
    """nodeid → Sekunden (setup + call + teardown) aus einer JUnit-Datei von pytest; Testklassen über das Attribut ``file``."""
    out: dict[str, float] = {}
    for tc in ET.parse(junit).iter("testcase"):
        datei, klasse, name = tc.get("file") or "", tc.get("classname") or "", tc.get("name") or ""
        modul = datei[:-3].replace("/", ".") if datei.endswith(".py") else ""
        if not modul or not klasse.startswith(modul):
            raise SystemExit(f"JUnit: classname {klasse!r} passt nicht zu file {datei!r}")
        teile = [datei] + [k for k in klasse[len(modul):].split(".") if k] + [name]
        out["::".join(teile)] = out.get("::".join(teile), 0.0) + float(tc.get("time") or 0)
    return out


def masken(abdeckung: str) -> tuple[dict[str, int], int]:
    """nodeid → Bitmaske der ausgeführten Produktzeilen (alle Phasen eines Tests zusammen); dazu die Zahl der Dateien."""
    c = sqlite3.connect(f"file:{abdeckung}?mode=ro", uri=True)
    try:
        dateien = sorted(c.execute("select id, path from file"), key=lambda r: r[1])
        breite = dict(c.execute("select file_id, max(length(numbits)) * 8 from line_bits group by file_id"))
        versatz, lauf = {}, 0
        for fid, _pfad in dateien:
            versatz[fid] = lauf
            lauf += breite.get(fid, 0)
        test_je_kontext = {}
        for cid, kontext in c.execute("select id, context from context"):
            test = kontext.rsplit("|", 1)[0] if "|" in kontext else ""
            if test:
                test_je_kontext[cid] = test
        out: dict[str, int] = collections.defaultdict(int)
        for fid, cid, bits in c.execute("select file_id, context_id, numbits from line_bits"):
            test = test_je_kontext.get(cid)
            if test:
                out[test] |= int.from_bytes(bits, "little") << versatz[fid]
        return dict(out), len(dateien)
    finally:
        c.close()


def waehlen(maske: dict[str, int], dauer: dict[str, float], schwelle: float) -> tuple[list[str], list[str], int]:
    """(Kandidaten, Nacht-Liste, Zahl der Zeilen der vollen Suite) — gierige Überdeckung, deterministisch."""
    alle_tests = sorted(maske)
    kandidaten = [t for t in alle_tests if dauer[t] >= schwelle and not ist_waechter(t)]
    kand = set(kandidaten)
    gedeckt = 0
    for t in alle_tests:
        if t not in kand:
            gedeckt |= maske[t]
    alle = gedeckt
    for t in kandidaten:
        alle |= maske[t]
    heap = []
    for t in kandidaten:
        neu = (maske[t] & ~gedeckt).bit_count()
        if neu:
            heap.append((-neu / max(dauer[t], 0.01), t))
    heapq.heapify(heap)
    gewaehlt = set()
    while heap:
        _wert, t = heapq.heappop(heap)
        neu = (maske[t] & ~gedeckt).bit_count()
        if not neu:
            continue
        eintrag = (-neu / max(dauer[t], 0.01), t)
        if heap and eintrag > heap[0]:               # veraltet: mit neuem Wert zurück, der beste kommt zuerst
            heapq.heappush(heap, eintrag)
            continue
        gewaehlt.add(t)
        gedeckt |= maske[t]
    if gedeckt != alle:
        raise SystemExit("Überdeckung unvollständig — Fehler in der Rechnung")
    return kandidaten, sorted(kand - gewaehlt), alle.bit_count()


def _md5(pfad: str) -> str:
    h = hashlib.md5()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def lies_liste(pfad: str) -> list[str]:
    with open(pfad, encoding="utf-8") as f:
        return [z.strip() for z in f if z.strip() and not z.startswith("#")]


def _ohne_gegenproben(maske: dict[str, int], pfad: str, sammlung: str | None = None) -> tuple[dict[str, int], int]:
    """Ohne die Gegenproben; mit ``sammlung`` (nodeids der heutigen Sammlung, eine je Zeile) auch ohne Tests, die es nicht mehr
    gibt (umbenannt/entfernt seit der Abdeckungs-Messung) — sonst stünde ein verwaister Eintrag in der Nacht-Liste."""
    ohne = {z.split("\t")[0] for z in lies_liste(pfad)} if pfad and os.path.exists(pfad) else set()   # «nodeid<TAB>Gruppe»
    da = set(lies_liste(sammlung)) if sammlung else None
    return {t: m for t, m in maske.items() if t not in ohne and (da is None or t in da)}, len(ohne)


def erzeugen(a) -> int:
    maske, n_dateien = masken(a.abdeckung)
    maske, n_gegen = _ohne_gegenproben(maske, a.gegenproben, a.sammlung)
    dauer = dauern(a.junit)
    ohne = sorted(t for t in maske if t not in dauer)
    if ohne:
        raise SystemExit(f"{len(ohne)} Tests der Abdeckung ohne Dauer in der JUnit, z. B. {ohne[:3]}")
    kandidaten, nacht, zeilen = waehlen(maske, dauer, a.schwelle)
    s_alle = sum(dauer[t] for t in maske)
    s_nacht = sum(dauer[t] for t in nacht)
    kopf = [
        "# Nacht-Liste des Commit-Satzes — erzeugt von scripts/commit_satz.py, nicht von Hand ändern.",
        "# Im Commit-Lauf (EEDC_COMMIT_SATZ=1, scripts/commit-gate.sh) laufen alle Tests AUSSER diesen; die volle Suite fährt alle.",
        f"# Erzeugt {dt.datetime.now().isoformat(timespec='seconds')} aus {os.path.basename(a.abdeckung)} "
        f"(md5 {_md5(a.abdeckung)}) und {os.path.basename(a.junit)} (md5 {_md5(a.junit)}).",
        f"# Tests der Abdeckung {len(maske)} · Produktzeilen der vollen Suite {zeilen} in {n_dateien} Dateien · Schwelle "
        f"{a.schwelle:g} s · Kandidaten {len(kandidaten)} · Nacht-Tests {len(nacht)} · ohne {n_gegen} Gegenproben "
        f"({os.path.basename(a.gegenproben)}).",
        f"# Gerechnet (Dauern der JUnit, -n 6): volle Suite {s_alle:.0f} s = {s_alle / 360:.1f} min · Commit-Satz "
        f"{s_alle - s_nacht:.0f} s = {(s_alle - s_nacht) / 360:.1f} min · Nacht-Tests {s_nacht:.0f} s.",
    ]
    with open(a.aus, "w", encoding="utf-8") as f:
        f.write("\n".join(kopf + nacht) + "\n")
    print("\n".join(kopf))
    return 0


def pruefen(a) -> int:
    maske, _n = masken(a.abdeckung)
    maske, _g = _ohne_gegenproben(maske, a.gegenproben, a.sammlung)
    nacht = set(lies_liste(a.liste))
    fremd = sorted(nacht - set(maske))
    alle, satz = 0, 0
    for t, m in maske.items():
        alle |= m
        if t not in nacht:
            satz |= m
    offen = (alle & ~satz).bit_count()
    print(f"Tests {len(maske)} · Nacht-Liste {len(nacht)} (davon ohne Abdeckung {len(fremd)}) · Zeilen der vollen Suite "
          f"{alle.bit_count()} · vom Commit-Satz gedeckt {satz.bit_count()} · offen {offen}")
    if a.junit:
        dauer = dauern(a.junit)
        s_alle = sum(dauer.get(t, 0.0) for t in maske)
        s_satz = sum(dauer.get(t, 0.0) for t in maske if t not in nacht)
        print(f"Gerechnet: volle Suite {s_alle:.0f} s = {s_alle / 360:.1f} min · Commit-Satz {s_satz:.0f} s = "
              f"{s_satz / 360:.1f} min (-n 6)")
    return 1 if offen or fremd else 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="befehl", required=True)
    e = sub.add_parser("erzeugen")
    e.add_argument("--abdeckung", required=True)
    e.add_argument("--junit", required=True)
    e.add_argument("--schwelle", type=float, default=1.0)
    e.add_argument("--aus", default=LISTE_VORGABE)
    e.add_argument("--gegenproben", default=GEGENPROBEN_VORGABE)
    e.add_argument("--sammlung")
    k = sub.add_parser("pruefen")
    k.add_argument("--abdeckung", required=True)
    k.add_argument("--liste", default=LISTE_VORGABE)
    k.add_argument("--junit")
    k.add_argument("--gegenproben", default=GEGENPROBEN_VORGABE)
    k.add_argument("--sammlung")
    a = p.parse_args(argv[1:])
    return erzeugen(a) if a.befehl == "erzeugen" else pruefen(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
