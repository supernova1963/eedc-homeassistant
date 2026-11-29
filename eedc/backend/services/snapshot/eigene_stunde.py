"""Die eigene Stunde eines Bestandstags — Nachtrag N3 «Ein Sensor je Feld» (R4, ``kanal/tagesnaht``).

Nach einem Tag aus der Statistik gibt die Tageszeile eines Bestandstags ab, was der Tag für die Stunde Vortag 23–24 **selbst**
trägt: Slot 0 seiner eigenen Stundenzeile ``TagesEnergieProfil``. Gegenstand ist die gespeicherte Stunde des Tags (Bestands-
Tagespfad, Lesart 1), nicht die Sicht — deshalb liest diese Datei die Zeile roh (Wächter ``test_tep_mengen_leser_waechter``:
``services/snapshot/`` ist der Bestands-Tagespfad). Schwesterdatei: ``kanal/tagesnaht.py`` (der einzige Leser).
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def eigener_slot0(db: AsyncSession, anlage_id: int, tag: date, felder: Sequence[str]) -> Optional[dict]:
    """Slot 0 der eigenen Stundenzeile des Bestandstags ``tag`` — je Feld aus ``felder`` der gespeicherte Wert; ``None`` ohne
    Zeile."""
    from backend.models.tages_energie_profil import TagesEnergieProfil

    z = (await db.execute(select(TagesEnergieProfil).where(
        TagesEnergieProfil.anlage_id == anlage_id, TagesEnergieProfil.datum == tag, TagesEnergieProfil.stunde == 0,
    ))).scalars().first()
    return None if z is None else {f: getattr(z, f, None) for f in felder}
