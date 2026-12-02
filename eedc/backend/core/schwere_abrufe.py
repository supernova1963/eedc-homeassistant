"""
Schwere Lese-Abrufe nacheinander rechnen (Ladezeiten, Stufe 1, L3 — 2.12.2026).

**Defekt (gemessen 2.12.2026, Mess-Bericht «Ladezeiten je Sicht» §3).** Eine Sicht feuert ihre Abrufe gleichzeitig ab
(der Browser bis zu sechs je Host). Das Backend rechnet in einem Prozess; jede Anfrage hält eine eigene SQLite-Verbindung
mit eigenem aiosqlite-Faden. Laufen mehrere schwere Abrufe zugleich, kämpfen diese Fäden mit dem Hauptfaden um die
Python-Sperre (GIL) — dieselbe Arbeit (gleiche Zahl SQL-Anweisungen) kostet dann das 1,2- bis 3,6-Fache an CPU
(Auswertungen → ROI: nacheinander 4,0 s, gleichzeitig 14,5 s CPU / 8,6 s Wand).

**Regel.** Höchstens **ein** schwerer Lese-Abruf ist zur Zeit in Rechnung; weitere warten in Ankunftsreihenfolge.
Leichte Abrufe (Live, Status, Einstellungen, alles unter 0,3 s) und alle schreibenden Methoden laufen wie bisher sofort —
sie stehen nicht in der Liste und warten nie auf einen schweren. Keine Antwort ändert sich, nur der Zeitpunkt der Rechnung.

**Die Liste** nennt die Lese-Routen, die am Mess-Datensatz (Abruf 2/3, warmer Server) mehr als 0,3 s rechnen
(Mess-Bericht §2). `energie-profil/…/tage-werte` steht bewusst nicht darin: über 90 Tage 0,3–0,5 s, über einen Monat
0,1–0,2 s (Cockpit → Monat, Tagesliste) — als schwer eingestuft, würde der Monatsabruf hinter den schweren warten.
Eine neue schwere Route wird hier eingetragen, nachdem sie gemessen ist (`~/.claude/plans/ladezeiten-werkzeug/`).
"""

from __future__ import annotations

import asyncio
import re
import weakref

#: Lese-Routen über 0,3 s (gemessen 2.12.2026, D1/D2, Abruf 2/3). Nur GET; `{id}` = Anlage.
SCHWERE_ROUTEN: tuple[str, ...] = (
    r"/api/system/daten-check/\d+",
    r"/api/cockpit/jahr/\d+",
    r"/api/cockpit/nachhaltigkeit/\d+",
    r"/api/cockpit/komponenten-zeitreihe/\d+",
    r"/api/aussichten/finanzen/\d+",
    r"/api/aussichten/langfristig/\d+",
    r"/api/aussichten/trend/\d+",
    r"/api/investitionen/roi/\d+",
    r"/api/investitionen/dashboard/speicher/\d+",
    r"/api/investitionen/dashboard/waermepumpe/\d+",
    r"/api/aktueller-monat/\d+",
    r"/api/monatsdaten/aggregiert/\d+",
)

_MUSTER = re.compile("|".join(f"(?:{m})" for m in SCHWERE_ROUTEN))


def ist_schwer(methode: str, pfad: str) -> bool:
    """True für einen GET auf eine Route der Liste (Pfad ohne Abfrageteil)."""
    return methode == "GET" and _MUSTER.fullmatch(pfad) is not None


class SchwereAbrufeNacheinander:
    """ASGI-Middleware: schwere Lese-Abrufe teilen sich **eine** Warteschlange (Semaphor 1) je Ereignisschleife.

    Je Schleife ein eigener Semaphor (``WeakKeyDictionary``), weil Tests mehrere Schleifen nacheinander öffnen und ein
    ``asyncio.Semaphore`` an die Schleife gebunden wird, in der es zum ersten Mal warten lässt.
    """

    def __init__(self, app) -> None:
        self.app = app
        self._reihen: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()

    def _reihe(self) -> asyncio.Semaphore:
        schleife = asyncio.get_running_loop()
        s = self._reihen.get(schleife)
        if s is None:
            s = self._reihen[schleife] = asyncio.Semaphore(1)
        return s

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http" or not ist_schwer(scope.get("method", ""), scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        async with self._reihe():
            await self.app(scope, receive, send)
