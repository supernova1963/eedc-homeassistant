"""N-835 (Entscheid Gernot/Master 5.12.2026): die gespeicherten eedc-Mittagsstände einmalig leeren.

Der Stand «Mittag» der eedc-Spalte im Genauigkeits-Tracking (``tages_zusammenfassung.pv_prognose_eedc_mittag_kwh``,
first-write 12:00–13:59) ist ``KanonPrognose.heute_rollend_kwh``. Bis v4.3.6 zählte diese Zahl das Gemessene bis zur
letzten Messstunde, die Prognose aber erst ab der Uhr — die Stunde(n) dazwischen fehlten, jeder gespeicherte Mittagsstand
liegt um ein bis zwei Stunden Erzeugung zu niedrig (gemessen an einer Produktiv-Kopie, ``messung-2026-12-05/prognose-a5``).
Nachrechnen lässt er sich nicht (die IST-Grenze des damaligen Laufs ist nirgends festgehalten) — deshalb «nicht erhoben»
(``NULL``), wie ein Tag ohne Mittagslauf; ab dem ersten Mittag nach dem Update schreibt der Kanon nach der neuen Regel.

Unberührt: ``pv_prognose_om_mittag_kwh``, ``solcast_mittag_kwh``, ``sfml_mittag_kwh`` (eigene Quellen), der eedc-Abendstand
``pv_prognose_eedc_final_kwh`` und alle Profile (Day-Ahead). Einmal je Installation über ``core/database._apply_once``.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

NAME = "n835_eedc_mittag_zuruecksetzen"


async def migriere(session: AsyncSession) -> int:
    """Setzt ``pv_prognose_eedc_mittag_kwh`` aller Zeilen mit Wert auf ``NULL``; gibt die Zahl der Zeilen zurück."""
    ergebnis = await session.execute(text(
        "UPDATE tages_zusammenfassung SET pv_prognose_eedc_mittag_kwh = NULL "
        "WHERE pv_prognose_eedc_mittag_kwh IS NOT NULL"
    ))
    return ergebnis.rowcount or 0
