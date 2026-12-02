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

**Obergrenze (Nachtrag 2.12.2026, Einwertung Master).** Ohne Schranke machte die Reihe aus einem einzelnen hängenden schweren
Abruf einen Stillstand aller schweren Sichten bis zum Neustart (vor dem Bau hing nur der eine Abruf). Deshalb hält ein Abruf
die Reihe höchstens ``REIHE_HOECHSTENS_S``; danach gibt die Middleware die Reihe frei (Warnung im Log mit dem Pfad), der Abruf
rechnet weiter — nichts wird abgebrochen —, und der nächste rechnet neben ihm wie vor dem Bau.
"""

from __future__ import annotations

import asyncio
import logging
import re
import weakref

logger = logging.getLogger(__name__)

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

#: Wie lange ein schwerer Abruf die Reihe höchstens hält. Längster gemessener schwerer Abruf an D1 mit dem gebauten Stand:
#: erster Aufruf nach Neustart, Auswertungen → ROI 6,7 s bis zum Inhalt; mit HA-Statistik-Attrappe der Daten-Checker 6–9 s
#: (Ladezeit-Tabelle 2.12.2026). Faktor gut 3 für schwächere Boxen (N100, echte HA-Abfragen) — ein Abruf, der länger braucht,
#: hängt eher, als dass er rechnet.
REIHE_HOECHSTENS_S = 30.0

_MUSTER = re.compile("|".join(f"(?:{m})" for m in SCHWERE_ROUTEN))


def ist_schwer(methode: str, pfad: str) -> bool:
    """True für einen GET auf eine Route der Liste (Pfad ohne Abfrageteil)."""
    return methode == "GET" and _MUSTER.fullmatch(pfad) is not None


class _Freigabe:
    """Gibt die Reihe genau einmal frei — am Ende des Abrufs oder nach der Obergrenze, was zuerst kommt."""

    def __init__(self, reihe: asyncio.Semaphore, pfad: str) -> None:
        self.reihe = reihe
        self.pfad = pfad
        self.frei = False

    def __call__(self) -> None:
        if not self.frei:
            self.frei = True
            self.reihe.release()

    def nach_obergrenze(self, hoechstens_s: float) -> None:
        if not self.frei:
            logger.warning("Schwerer Abruf hält die Reihe länger als %.0f s, Reihe freigegeben: %s", hoechstens_s, self.pfad)
            self()


class SchwereAbrufeNacheinander:
    """ASGI-Middleware: schwere Lese-Abrufe teilen sich **eine** Warteschlange (Semaphor 1) je Ereignisschleife; ein Abruf
    hält sie höchstens ``hoechstens_s`` (Standard ``REIHE_HOECHSTENS_S``).

    Je Schleife ein eigener Semaphor (``WeakKeyDictionary``), weil Tests mehrere Schleifen nacheinander öffnen und ein
    ``asyncio.Semaphore`` an die Schleife gebunden wird, in der es zum ersten Mal warten lässt.
    """

    def __init__(self, app, hoechstens_s: float = REIHE_HOECHSTENS_S) -> None:
        self.app = app
        self.hoechstens_s = hoechstens_s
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
        reihe = self._reihe()
        await reihe.acquire()
        freigabe = _Freigabe(reihe, scope.get("path", ""))
        wecker = asyncio.get_running_loop().call_later(self.hoechstens_s, freigabe.nach_obergrenze, self.hoechstens_s)
        try:
            await self.app(scope, receive, send)
        finally:
            wecker.cancel()
            freigabe()
