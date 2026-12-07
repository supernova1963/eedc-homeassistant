"""Ablage des Vollbackups — die Ablage des Diagnose-Pakets (``services/diagnose_paket/ablage.py``) im Namensraum «vollbackup»
(Bauplan 7.12.2026 MA-6): eigenes Verzeichnis ``<tempdir>/eedc-vollbackup-<kennung>``, eigene Einträge und Sperren, dieselbe
Marke, derselbe Ablauf (``GUELTIG_S``). Schlüssel eines Eintrags ist die Nummer der Anlage oder ``ALLE``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from backend.services.diagnose_paket import ablage as _ablage

NAMENSRAUM = "vollbackup"
ALLE = "alle"
GUELTIG_S = _ablage.GUELTIG_S

Schluessel = Union[int, str]


def bereit(db_pfad: Optional[str] = None) -> Path:
    return _ablage.bereit(db_pfad, NAMENSRAUM)


def raeume_beim_start(db_pfad: Optional[str] = None) -> None:
    """Beim Start (``main.py``, auch ohne Schalter): Einträge und Dateien des Namensraums weg — ein fertiges Backup trägt
    Kundennummern und Adressen und soll nach einem Neustart nicht im Temp-Ordner liegen bleiben (Nachmessung S1 Nr. 4)."""
    _ablage.raeume_beim_start(db_pfad, NAMENSRAUM)


def raeume_verwaiste(db_pfad: Optional[str] = None) -> None:
    _ablage.raeume_verwaiste(db_pfad, NAMENSRAUM)


def sperre(schluessel: Schluessel):
    return _ablage.sperre(schluessel, NAMENSRAUM)


def neue_teil_datei(verz: Path, schluessel: Schluessel) -> Path:
    return _ablage.neue_teil_datei(verz, schluessel)


def ersetze(schluessel: Schluessel, pfad: Path, dateiname: str, felder: dict) -> _ablage.Eintrag:
    return _ablage.ersetze(schluessel, pfad, dateiname, felder, namensraum=NAMENSRAUM)


def gueltig(schluessel: Schluessel, marke: str) -> Optional[_ablage.Eintrag]:
    return _ablage.gueltig(schluessel, marke, namensraum=NAMENSRAUM)


def zaehle_auslieferung(schluessel: Schluessel, marke: str) -> None:
    _ablage.zaehle_auslieferung(schluessel, marke, NAMENSRAUM)


def eintrag(schluessel: Schluessel) -> Optional[_ablage.Eintrag]:
    """Der aktuelle Eintrag (für Tests und Werkzeug)."""
    return _ablage._eintraege(NAMENSRAUM).get(schluessel)
