"""Vollbackup S3 — das Sicherheits-Backup vor dem Ersetzen (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §3.3, §5 S3 Regel 10;
Entscheid Gernot 7.12.2026 GF-2: vor dem Ersetzen und vor jedem Teil, die letzten drei bleiben).

* **Über den Weg von S1** (``sichern._baue_zip``, eine Lese-Transaktion, mit den Zugangsdaten der Anlage — intern, ohne PIN): ein Vollbackup der Anlage, die
  ersetzt wird, so wie sie unmittelbar vor dem Ersetzen in dieser Installation steht.
* **Ort:** ``<daten>/vollbackup/vor-rueckspiel/<anlage>-<JJJJMMTT-HHMMSS>.zip`` (Ordner 0700, Datei 0600); geschrieben wird erst
  in eine Teil-Datei, die nach dem Bau umbenannt wird — eine halbe Datei bleibt nie stehen.
* **Die letzten drei bleiben** (``BEHALTEN``): nach jedem neuen werden die älteren nach dem Namen (Zeitstempel) gelöscht; Dateien,
  die nicht dem Muster folgen, rührt eedc nicht an.

Schwesterdateien: ``auftrag.py`` (Auftrag, Start-Schritt), ``rueckspiel.py`` (die Übernahme), ``sichern.py`` (das Format).
"""

from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from backend.services.vollbackup import sichern

ORDNER_NAME = "vor-rueckspiel"
BEHALTEN = 3
MUSTER = re.compile(r"^(\d+)-(\d{8}-\d{6})\.zip$")


def ordner(daten_verz: Path) -> Path:
    from backend.services.vollbackup import buehne

    return buehne.ordner(daten_verz) / ORDNER_NAME


def liste(daten_verz: Path) -> list[Path]:
    """Die Sicherheits-Backups, älteste zuerst (Ordnung nach Zeitstempel im Namen, dann Anlage)."""
    o = ordner(daten_verz)
    if not o.is_dir():
        return []
    treffer = [(MUSTER.match(p.name), p) for p in o.iterdir() if p.is_file() and not p.is_symlink()]
    return [p for m, p in sorted(((m, p) for m, p in treffer if m), key=lambda x: (x[0].group(2), int(x[0].group(1))))]


def raeume(daten_verz: Path, behalten: int = BEHALTEN) -> list[str]:
    """Alle bis auf die ``behalten`` jüngsten löschen; Antwort = gelöschte Namen."""
    alle = liste(daten_verz)
    weg = alle[:-behalten] if behalten else alle
    for p in weg:
        p.unlink(missing_ok=True)
    return [p.name for p in weg]


def sichere(db_pfad: str, daten_verz: Path, anlage_id: int, jetzt: datetime) -> dict:
    """Das Sicherheits-Backup der Anlage ``anlage_id`` schreiben (im Thread, vor der Transaktion der Übernahme). Antwort
    ``{name, bytes, zeilen}``; jeder Fehler wirft (der Aufrufer ersetzt dann nichts)."""
    o = ordner(daten_verz)
    o.mkdir(parents=True, exist_ok=True)
    o.chmod(0o700)
    name = f"{int(anlage_id)}-{jetzt.strftime('%Y%m%d-%H%M%S')}.zip"
    ziel = o / name
    teil = o / (name + ".teil")
    try:
        teil.unlink(missing_ok=True)
        os.close(os.open(teil, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600))   # von Anfang an 0600
        inhalt = sichern._baue_zip(teil, db_pfad, int(anlage_id), Path(daten_verz), jetzt)
        os.replace(teil, ziel)
    except BaseException:
        teil.unlink(missing_ok=True)
        raise
    raeume(daten_verz)
    return {"name": name, "bytes": ziel.stat().st_size,
            "zeilen": sum(t["zeilen"] for t in inhalt["tabellen"].values())}
