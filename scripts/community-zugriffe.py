#!/usr/bin/env python3
"""Zugriffe auf den Community-Server je Tag und Variante — aus dem Zähler des Servers.

**Quelle (seit 13.12.2026):** die Tabelle ``zugriffe_tag`` der Datenbank des Community-Servers. Der Server zählt
selbst (``eedc-community/backend/core/zugriffe_zaehler.py``, Regel im Docstring dort und in der ``CLAUDE.md`` des
Community-Repos, Abschnitt «Zugriffe je Tag»). Das Skript liest sie per ssh auf dem Docker-Server mit **einem
lesenden SELECT** in einer Transaktion ``READ ONLY``::

    ssh -o BatchMode=yes <host> docker exec -i eedc-community-db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" …'

Benutzer und Datenbank kommen aus den Umgebungsvariablen des Datenbank-Containers; ein Passwort braucht ``psql`` im
Container nicht und steht hier nirgends. Gelesen werden nur **abgeschlossene** Tage (Datum in UTC nach der Uhr des
Servers; ein Tag gilt erst fünf Minuten nach Mitternacht UTC als abgeschlossen, weil der Server seine Zähler alle
30 Sekunden schreibt).

**Ziel:** ``~/claude/github-traffic/community-zugriffe.csv`` (anderer Pfad mit ``--csv``), je Tag eine Zeile je Variante::

    date,ua,anfragen,adressen,anlagen_hashes,submits_ok,submits_fehler,anlagen_gesendet

* ``date`` — Tag (UTC). ``ua`` — Variante: ``eedc-homeassistant/<Version>`` · ``eedc/<Version>`` · ``python-httpx``
  (ältere eedc-Clients) · ``browser`` (alles andere, also die Website) · ``sonstige`` (ab der 41. Version eines Tages).
* ``anfragen`` — Anfragen auf ``/api/…``.
* ``adressen`` — **ab dem Zähler leer**: der Server speichert keine Adressen. Nur die Zeilen bis 19.11.2026 tragen hier
  die Zahl verschiedener Client-Adressen (Adress-Tage, keine Installationen; vor dem 16.09.2026 immer 1).
* ``anlagen_hashes`` — verschiedene Anlagen, die die Community-Seite ihrer Anlage abriefen
  (``GET /api/benchmark/anlage/<Kennung>``). Ab dem Zähler: nur Abrufe mit 200, und eine Kennung und ihr Alias sind
  eine Anlage; bis 19.11.2026: verschiedene Kennungen in solchen Abrufen, gleich welcher Status.
* ``submits_ok`` / ``submits_fehler`` — ``POST /api/submit`` mit 200 bzw. jedem anderen Status.
* ``anlagen_gesendet`` — verschiedene Anlagen mit erfolgreicher Sendung. Neu mit dem Zähler; die Zeilen bis
  19.11.2026 haben das Feld leer.

**Lücke:** Bis 19.11.2026 kam die Zählung aus dem Zugriffs-Log des Nginx Proxy Managers; der ist seit 20.11.2026
gestoppt (Internet-Eingang über Node64, das angenommene Anfragen nicht protokolliert). Der Zähler des Servers läuft
mit dem Stand, den der Server am 13.12.2026 gegen 05:40 bekam; der erste Tag in ``zugriffe_tag`` (13.12.2026) ist
deshalb unvollständig. **Vom 20.11. bis 12.12.2026 gibt es keine Zahlen.**

**Lesen der Zahlen:** ``browser`` ist überwiegend Gernots eigene Überwachung der Seite (alle 120 s, also rund 720
Anfragen am Tag), nicht Besucher. Installationen zählen ``anlagen_hashes`` und ``anlagen_gesendet``, nicht ``anfragen``.

**Wiederholbar:** eine Zeile wird nur geschrieben, wenn ``(date, ua)`` noch nicht in der CSV steht. Trägt die CSV noch
den Kopf ohne ``anlagen_gesendet``, hebt der erste Schreiblauf ihn an: vorher eine Sicherungskopie neben der Datei
(``<name>.vor-anlagen-gesendet-<Datum>.bak``), dann bekommen alle alten Zeilen ein leeres neues Feld.

Aufruf:  python3 scripts/community-zugriffe.py [--host gernot@192.168.40.3] [--csv PFAD] [--nur-anzeigen]
"""
from __future__ import annotations

import argparse
import csv
import os
import shlex
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

CSV_PFAD = Path.home() / "claude" / "github-traffic" / "community-zugriffe.csv"
SPALTEN = ["date", "ua", "anfragen", "adressen", "anlagen_hashes", "submits_ok", "submits_fehler", "anlagen_gesendet"]
SPALTEN_ALT = SPALTEN[:-1]  # Kopf bis zum Proxy-Log (bis 19.11.2026)
HOST_DEFAULT = "gernot@192.168.40.3"
DB_CONTAINER = "eedc-community-db"

# Ein lesender SELECT; nur abgeschlossene Tage (fünf Minuten Puffer für den 30-s-Schreiblauf des Servers).
ABFRAGE = """\
BEGIN READ ONLY;
SELECT tag, variante, anfragen, anlagen, sendungen_ok, sendungen_fehler, anlagen_gesendet
FROM zugriffe_tag
WHERE tag < ((now() AT TIME ZONE 'utc') - interval '5 minutes')::date
ORDER BY tag, variante;
COMMIT;
"""
PSQL = 'exec psql -X -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -A -t -F ,'


def server_zeilen(host: str) -> list[list[str]]:
    """Die Zeilen von ``zugriffe_tag`` (abgeschlossene Tage) — lesend, über ssh und psql im Datenbank-Container."""
    remote = f"docker exec -i {DB_CONTAINER} sh -c {shlex.quote(PSQL)}"
    ergebnis = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", host, remote],
        input=ABFRAGE, capture_output=True, text=True, timeout=60, check=False,
    )
    if ergebnis.returncode != 0:
        sys.exit(f"ssh/docker/psql fehlgeschlagen ({ergebnis.returncode}): {ergebnis.stderr.strip()[:300]}")
    zeilen = []
    for raw in ergebnis.stdout.splitlines():
        if not raw.strip():
            continue
        felder = raw.split(",")
        if len(felder) != 7:
            sys.exit(f"unerwartete Zeile aus zugriffe_tag: {raw[:200]!r}")
        zeilen.append(felder)
    return zeilen


def als_csv_zeile(felder: list[str]) -> list[str]:
    """Server-Zeile (tag, variante, anfragen, anlagen, ok, fehler, gesendet) → Zeile der CSV; ``adressen`` leer."""
    tag, variante, anfragen, anlagen, ok, fehler, gesendet = felder
    return [tag, variante, anfragen, "", anlagen, ok, fehler, gesendet]


def csv_kopf(pfad: Path) -> list[str] | None:
    if not pfad.exists():
        return None
    with pfad.open(encoding="utf-8", newline="") as f:
        return next(csv.reader(f), None)


def vorhandene_schluessel(pfad: Path) -> set[tuple[str, str]]:
    if not pfad.exists():
        return set()
    with pfad.open(encoding="utf-8", newline="") as f:
        return {(z["date"], z["ua"]) for z in csv.DictReader(f)}


def kopf_anheben(pfad: Path) -> Path:
    """Alten Kopf (ohne ``anlagen_gesendet``) anheben: Sicherungskopie, dann jede Zeile um ein leeres Feld erweitern."""
    sicherung = pfad.with_name(f"{pfad.name}.vor-anlagen-gesendet-{date.today().isoformat()}.bak")
    if sicherung.exists():
        sys.exit(f"Sicherungskopie liegt schon da, nichts geändert: {sicherung}")
    shutil.copy2(pfad, sicherung)
    with pfad.open(encoding="utf-8", newline="") as f:
        alt = list(csv.reader(f))
    zwischen = pfad.with_name(pfad.name + ".neu")
    with zwischen.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(SPALTEN)
        w.writerows(zeile + [""] for zeile in alt[1:])
    os.replace(zwischen, pfad)
    return sicherung


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default=HOST_DEFAULT)
    parser.add_argument("--csv", type=Path, default=CSV_PFAD, help=f"Ziel-CSV (Standard: {CSV_PFAD})")
    parser.add_argument("--nur-anzeigen", action="store_true", help="nichts schreiben")
    args = parser.parse_args()
    pfad: Path = args.csv
    heute = date.today()

    kopf = csv_kopf(pfad)
    if kopf is not None and kopf not in (SPALTEN, SPALTEN_ALT):
        sys.exit(f"unbekannter Kopf in {pfad}: {','.join(kopf)} — nichts geschrieben")

    server = server_zeilen(args.host)
    tage = sorted({z[0] for z in server})
    bereich = f"{tage[0]} bis {tage[-1]}" if tage else "keine"
    print(f"[{heute}] zugriffe_tag: {len(server)} Zeile(n), {len(tage)} abgeschlossene(r) Tag(e): {bereich}")

    vorhanden = vorhandene_schluessel(pfad)
    neue = [als_csv_zeile(z) for z in server if (z[0], z[1]) not in vorhanden]

    for zeile in neue:
        print(",".join(zeile))
    if args.nur_anzeigen:
        print(f"[{heute}] community-zugriffe: {len(neue)} neue Zeile(n) — nicht geschrieben")
        return
    if not neue:
        print(f"[{heute}] community-zugriffe: 0 neue Zeile(n) -> {pfad}")
        return

    pfad.parent.mkdir(parents=True, exist_ok=True)
    if kopf == SPALTEN_ALT:
        sicherung = kopf_anheben(pfad)
        print(f"[{heute}] community-zugriffe: Kopf um anlagen_gesendet erweitert, Sicherung {sicherung}")
    neu_anlegen = kopf is None
    with pfad.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neu_anlegen:
            w.writerow(SPALTEN)
        w.writerows(neue)
    print(f"[{heute}] community-zugriffe: {len(neue)} neue Zeile(n) -> {pfad}")


if __name__ == "__main__":
    main()
