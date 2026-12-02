"""Hintergrund-Aufgaben eines Tests vor dem Abbau abwarten (Test-Index Stufe 3, Phase B, H-A1, 2.12.2026).

Das Produkt startet manche Läufe absichtlich als Hintergrund-Aufgabe und wartet sie nicht ab: die Feld-Route den Korrektur-Lauf
(``zuordnung_wechsel/korrektur_lauf.starten``), der Stundenlauf den Anstoß offener Läufe (``offene_anstossen``). Im Betrieb lebt
die Ereignisschleife weiter; im Test endet sie mit dem Test. Ein Test, der so einen Lauf auslöst und nicht abwartet, schloss die
Datenbank unter dem noch laufenden Lauf (gemessen: ``KeyError 'connection'`` im Abbau der Fixture ``db`` und «Cannot operate on a
closed database»), oder der Lauf stand beim Schließen der Schleife noch im aiosqlite-Faden («Event loop is closed»).
``hintergrund_abwarten()`` am Ende eines solchen Tests wartet jede noch offene Aufgabe der Schleife ab.
"""

from __future__ import annotations

import asyncio


async def hintergrund_abwarten(frist_s: float = 120.0) -> None:
    """Alle offenen Aufgaben der laufenden Schleife außer der eigenen abwarten; was nach ``frist_s`` noch läuft, ist ein Fehler."""
    eigene = asyncio.current_task()
    offen = {t for t in asyncio.all_tasks() if t is not eigene and not t.done()}
    if not offen:
        return
    _fertig, haengt = await asyncio.wait(offen, timeout=frist_s)
    assert not haengt, f"Hintergrund-Aufgaben laufen nach {frist_s} s noch: {sorted(t.get_coro().__qualname__ for t in haengt)}"
