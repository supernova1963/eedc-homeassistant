"""«Ein Sensor je Feld», Abschnitt 4a (L6) — **Vermerk der Tage, die der Tagesweg wegen behaltener Werte stehen lässt.**

Der Tagesweg bildet einen Tag nicht neu, wenn ein Feld dort behaltene Werte aus der Zeit vor seinem T1 trägt und

* für diese Zeit nichts Gespeichertes hat, woraus der Tag neu gebildet werden könnte (Rückhalt H19, ``eingefroren.tag_bleibt``,
  Grund ``ohne_stunden``), oder
* ein Neu-Aufbau den behaltenen Tageswert ändern würde (Sperre H20, ``eingefroren.sperre_vor_t1``, Grund ``anderer_wert``).

Beides entscheidet nur der Tagesweg selbst, beim Versuch. Damit der Daten-Checker die Tage nennen kann (Auskunft
``tage_mit_behaltenen_werten``, ``daten_checker/datenquelle/behalten.py``), vermerkt der Tagesweg jeden gehaltenen Tag mit Feld,
Grund und dem behaltenen Wert in **einer** Einstellung je Anlage (``gehaltene_tage:<anlage_id>``,
``{Kanal-Schlüssel: {Tag: [Grund, behaltener Wert]}}``). Der Vermerk ist kein Rechenwert: keine Sicht liest ihn; der Checker
prüft jeden vermerkten Tag gegen den heutigen Stand (Zeile noch gültig, Rückhalt noch gegeben bzw. behaltener Wert unverändert),
ein überholter Vermerk bleibt ohne Wirkung.

Ein Fehler beim Vermerken hält den Tagesweg nicht auf (nur Protokoll).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

PRAEFIX = "gehaltene_tage:"
GRUND_OHNE_STUNDEN = "ohne_stunden"
GRUND_ANDERER_WERT = "anderer_wert"


async def vermerke(db: AsyncSession, anlage_id: int, datum: date, felder: dict[str, tuple[str, Optional[float]]]) -> None:
    """Die gehaltenen Felder eines Tages vermerken (``{Kanal-Schlüssel: (Grund, behaltener Wert)}``)."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.settings import Settings

    if not felder:
        return
    try:
        row = await db.get(Settings, PRAEFIX + str(anlage_id))
        wert = dict(row.value) if row is not None and isinstance(row.value, dict) else {}
        for key, (grund, gespeichert) in felder.items():
            wert[key] = {**(wert.get(key) or {}), datum.isoformat(): [grund, gespeichert]}
        if row is None:
            db.add(Settings(key=PRAEFIX + str(anlage_id), value=wert))
        else:
            row.value = wert
            flag_modified(row, "value")
    except Exception as e:  # noqa: BLE001 — der Vermerk ist Auskunft, der Tagesweg läuft weiter
        logger.warning("Gehaltene Tage Anlage %s, %s: Vermerk nicht möglich: %s: %s", anlage_id, datum, type(e).__name__, e)


async def lade(db: AsyncSession, anlage_id: int) -> dict[str, dict[date, tuple[str, Optional[float]]]]:
    """Die vermerkten Tage der Anlage ``{Kanal-Schlüssel: {Tag: (Grund, behaltener Wert)}}`` (ohne Vermerk ``{}``)."""
    from backend.models.settings import Settings

    row = await db.get(Settings, PRAEFIX + str(anlage_id))
    if row is None or not isinstance(row.value, dict):
        return {}
    out: dict = {}
    for key, tage in row.value.items():
        if isinstance(tage, dict):
            out[key] = {date.fromisoformat(d): (v[0], v[1]) for d, v in tage.items() if isinstance(v, list) and len(v) == 2}
    return out


async def loeschen(db: AsyncSession, anlage_id: int) -> None:
    """Den Vermerk einer gelöschten Anlage mitlöschen (Abschnitt 4b, Punkt 3) — gerufen von jedem Weg, der eine Anlage löscht
    (``anlagen.delete_anlage``, Import «ersetzen», Demo löschen). Sonst bliebe er stehen und träfe eine neue Anlage, die die
    Datenbank unter derselben Nummer anlegt (bis N-883 vergab SQLite die höchste freie Nummer erneut; seither sperrt
    ``core/nummernvergabe.py`` sie)."""
    from sqlalchemy import delete

    from backend.models.settings import Settings

    await db.execute(delete(Settings).where(Settings.key == PRAEFIX + str(anlage_id)))


__all__ = ["GRUND_ANDERER_WERT", "GRUND_OHNE_STUNDEN", "PRAEFIX", "lade", "loeschen", "vermerke"]
