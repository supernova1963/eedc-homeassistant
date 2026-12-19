"""Daten-Checker — das Symbol «siehe Daten-Checker» am Wert eines Tages (Cockpit → Tag).

**Warum es das gibt.** Ein Tag, für den die Quelle beim Zähler keine Zeile führt, zeigt «—» (Harte Regel «Zähler und
HA-Parität» Nr. 2 b, Fall HP-1). Nennt ein Befund des Daten-Checkers genau diesen Tag, steht neben dem «—» ein Symbol
mit einer Zeile Text und dem Sprung zum Befund (Entscheid Gernot 18.12.2026: ein Hinweis zur Datenlage ist das Symbol,
nicht ein Satz; ein Symbol mit einer Zeile gilt als beschriftet, Regel Nr. 6). Steht kein Befund dahinter, steht kein
Symbol — auch nicht an einem Tag außerhalb des Fensters des Befunds und nie an einem Wert, auch nicht an einer 0.

**Eine Regel, ein Ort.** Ob das Symbol steht, entscheidet die Deckung des Befunds selbst — dieselbe Funktion, aus der
der Befund seine Tage nimmt: ``zaehler_luecke.lade_deckung`` (Befund ``zaehler_ohne_tageswerte``) und
``pv_zaehler_luecke.lade_pv_deckung`` (Befund ``pv_zaehler_ohne_stundenwerte``). Die Antwort trägt Code, Schwere und
die eine Zeile; der Client bildet nichts davon.

**Welche Werte.** Die drei Zähler-Werte der Kennzahlen-Leiste von Cockpit → Tag:

* ``erzeugung`` — PV-Erzeugung; der Befund der PV-Zähler (PV-Module, Balkonkraftwerke, Anlagenzähler) nennt den Tag;
* ``einspeisung`` — der Zähler ``basis:einspeisung``;
* ``netzbezug`` — der Zähler ``basis:netzbezug``.

Die übrigen Werte des Tages (Komponenten, abgeleitete Größen) tragen kein Symbol (noch nicht gebaut).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional, Sequence

from backend.models.anlage import Anlage

from . import pv_zaehler_luecke as pv
from . import zaehler_luecke as zl
from .kategorien import CheckSeverity

#: Wert der Tageszeile → Kanal-Schlüssel seines Zählers (Befund ``zaehler_ohne_tageswerte``).
FELD_ZAEHLER: dict[str, str] = {"einspeisung": "basis:einspeisung", "netzbezug": "basis:netzbezug"}
#: Der Wert der PV-Erzeugung (Befund ``pv_zaehler_ohne_stundenwerte``).
FELD_PV = "erzeugung"


def _verweis(code: str, schwere: CheckSeverity, zeile: str):
    # Lazy-Import wie ``energie_profil/tage_werte.py``: das Schema liegt bei der Route (Zyklus routes ↔ Service).
    from backend.api.routes.energie_profil._shared import BefundVerweisResponse

    return BefundVerweisResponse(code=code, schwere=schwere.value, zeile=zeile)


def _wert(zeile, feld: str) -> Optional[float]:
    return getattr(zeile, feld)


def _offen(zeilen: Sequence, frueheste) -> list:
    """Die Tageszeilen im Fenster, an denen einer der drei Werte fehlt — nur für sie lohnt die Deckung."""
    felder = (FELD_PV, *FELD_ZAEHLER)
    return [z for z in zeilen if z.datum >= frueheste and any(_wert(z, f) is None for f in felder)]


async def setze_tages_verweise(db, anlage: Anlage, zeilen: Sequence) -> None:
    """Setzt ``verweise`` (``{feld: {code, schwere, zeile}}``) an jeder Tageszeile, an der ein Wert fehlt und ein
    Befund den Tag nennt; sonst bleibt das Feld leer."""
    frueheste = zl.uhr().date() - timedelta(days=max(zl.FENSTER_TAGE, pv.FENSTER_TAGE))
    offen = _offen(zeilen, frueheste)
    if not offen:
        return
    deckung = await zl.lade_deckung(db, anlage)
    pv_deckung = await pv.lade_pv_deckung(db, anlage)
    for z in offen:
        verweise: dict = {}
        if _wert(z, FELD_PV) is None and pv_deckung.deckt(z.datum):
            verweise[FELD_PV] = _verweis(pv.CODE, pv.SCHWERE, pv.ZEILE_VERWEIS)
        for feld, schluessel in FELD_ZAEHLER.items():
            if _wert(z, feld) is None and deckung.deckt(schluessel, z.datum):
                verweise[feld] = _verweis(zl.CODE, zl.SCHWERE, zl.ZEILE_VERWEIS)
        if verweise:
            z.verweise = verweise


__all__ = ["FELD_PV", "FELD_ZAEHLER", "setze_tages_verweise"]
