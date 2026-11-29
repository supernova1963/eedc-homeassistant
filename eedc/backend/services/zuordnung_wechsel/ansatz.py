"""Rest des Ansetzens eines Wechsels «bleiben» zwischen zwei Home-Assistant-Sensoren (Sensorwechsel U2 a2, bis 4.3.2).

«Ein Sensor je Feld» hat das Ansetzen ersetzt: «Bisherige Werte bleiben» auf einen HA-Sensor legt den Einzug an
(``einzug.py``), offene Zeilen aus 4.3.2 (``ansatz`` = ``offen``/``offen_schnitt``) führt der Einzug beim Update
(``einzug_update.py``). Entfernt sind das Ansetzen selbst (``setze_an``, ``offene_ansetzen``; Abschnitt 2, Entscheid H5) und
seine lesende ``lage`` samt Helfern (Abschnitt 3: ihre Leser — die Prüf-Antwort ``bleiben.angaben`` und die Lese-Route
``wartende-wechsel`` — lesen den Einzug bzw. entfallen).

Es bleiben:

* ``ANSATZ_WARTET`` — die Arten einer offenen Zeile aus 4.3.2 (Leser ``einzug_update.felder``/``migriere``).
* ``mitruecken`` — der Nachlauf eines offenen Laufs der Art ``ansetzen`` aus 4.3.2 (``korrektur.nachlauf_aus_auftrag``): spätere
  Quellen einer anderen Entität rücken um die Änderung des Kanalwerts an ihrer Grenze mit (F4, Korrekturrunde a-K N3).
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import and_, select

from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT

logger = logging.getLogger(__name__)

ANSATZ_WARTET = frozenset({ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT})


async def _kanal(db, kanal_id: int):
    from backend.models.kanal import Kanal

    return (await db.execute(select(Kanal).where(Kanal.id == kanal_id))).scalar_one()


async def mitruecken(sitzungen, kanal_id: Optional[int], m: Optional[dict]) -> float:
    """Spätere Quellen einer anderen Entität rücken um die Änderung des Kanalwerts an ihrer Grenze mit (F4). Setzt die
    Versätze aus ``m["offsets"]`` + Verschiebung (nicht dazu addiert) — wiederholbar: der Nachlauf des Laufs holt es nach,
    wenn das Füllen nach dem Commit scheitert oder der Prozess neu startet (a-K N3)."""
    from backend.core.berechnungen.zaehler_naht import verschiebung
    from backend.models.kanal import KanalQuelle
    from backend.services.kanal.korrektur import _referenz

    if not m or kanal_id is None:
        return 0.0
    x = int(m["grenze"])
    async with sitzungen() as db:
        ref = await _referenz(db, await _kanal(db, kanal_id), x)
        d = verschiebung(None if ref is None else ref[1], m.get("vorher"))
        for q in (await db.execute(select(KanalQuelle).where(and_(KanalQuelle.kanal_id == kanal_id,
                                                                  KanalQuelle.gueltig_ab >= x)))).scalars().all():
            alt = (m.get("offsets") or {}).get(str(q.gueltig_ab))
            if alt is not None:
                q.offset = float(alt) + d
    return d


__all__ = ["ANSATZ_WARTET", "mitruecken"]
