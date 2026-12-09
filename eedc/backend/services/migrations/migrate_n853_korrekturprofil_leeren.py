"""N-853 (Entscheid Gernot 9.12.2026: gespeicherte Faktoren «Leeren, wo ein Erzeuger ist»): die gespeicherten
Korrekturprofile einmalig leeren — nur an Anlagen mit einem Gerät «Sonstiges» der Kategorie Erzeuger mit zugeordnetem
Erzeugungszähler.

Bis zu dieser Version lernte das Korrekturprofil der eedc-Prognose aus ``pv_kw`` — PV **und** sonstige Erzeuger hinter dem
Zähler (BHKW, Wind). An einer solchen Anlage stehen die gespeicherten Faktoren (Stunden, Sonnenstand, Sonnenstand × Wetter,
Saison, Skalar) zu hoch; die Übergangsregel N-547 hielte einen Teil der alten Bins nach dem Fix bis zu 365 Tage (gemessen
an einer Produktiv-Kopie mit gestelltem BHKW von 0,2 kW: eedc-Prognose 10,3 statt 9,9 kWh nach dem ersten Lauf ohne
Leeren). Gelöscht werden deshalb **die Zeilen dieser Anlagen in ``korrekturprofile``**; der Lauf um 02:30
(``scheduler.korrekturprofil_aggregation_job``) lernt aus der gespeicherten Historie neu, ohne Übergangsregel (eine neue
Zeile hält nichts). Bis dahin rechnet die eedc-Prognose der Anlage ohne Korrekturprofil.

**Grobes Kriterium (bewusst, Auftrag N-853 Teil 3):** Gerät ``investitionen.typ = 'sonstiges'`` mit
``parameter.kategorie = 'erzeuger'`` und einer Zuordnung des Felds ``erzeugung_kwh`` — Sensor aus Home Assistant
(``sensor_mapping.investitionen.<id>.felder.erzeugung_kwh``, Strategie ``sensor`` mit ``sensor_id``) oder eine Quelle wie
MQTT bzw. Connector (``sensor_mapping.quellen.inv_energy_<id>_erzeugung_kwh``, nicht «Keine») — dieselbe Lesart wie
``kanal/bilanz_adapter._zugeordnete_felder``. Ob der Zähler je geliefert hat, liest die Migration nicht (kein Kanal-Leser
beim Start); eine Anlage, deren Erzeuger nie lieferte, lernt dieselben Faktoren neu.

Unberührt: Messwerte, Stunden- und Tageszeilen, Prognose-Stände, die Korrekturprofile aller übrigen Anlagen. Einmal je
Installation über ``core/database._apply_once``.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

NAME = "n853_korrekturprofil_sonstige_erzeuger_leeren"

_FELD = "erzeugung_kwh"
_KEINE = "keine"


def _json(wert: Any) -> dict:
    if isinstance(wert, dict):
        return wert
    if not wert:
        return {}
    try:
        geladen = json.loads(wert)
    except (TypeError, ValueError):
        return {}
    return geladen if isinstance(geladen, dict) else {}


def zaehler_zugeordnet(mapping: Optional[dict], inv_id: int) -> bool:
    """Ist dem Feld ``erzeugung_kwh`` des Geräts ``inv_id`` ein Zähler zugeordnet (HA-Sensor oder Quelle ≠ «Keine»)?"""
    m = mapping or {}
    inv = (m.get("investitionen") or {}).get(str(inv_id)) if isinstance(m.get("investitionen"), dict) else None
    cfg = ((inv or {}).get("felder") or {}).get(_FELD) if isinstance(inv, dict) else None
    if isinstance(cfg, dict) and cfg.get("strategie") == "sensor" and cfg.get("sensor_id"):
        return True
    q = (m.get("quellen") or {}).get(f"inv_energy_{inv_id}_{_FELD}") if isinstance(m.get("quellen"), dict) else None
    return isinstance(q, dict) and q.get("quelle") not in (None, _KEINE)


async def betroffene_anlagen(session: AsyncSession) -> list[int]:
    """Die Anlagen mit einem Gerät «Sonstiges» der Kategorie Erzeuger mit zugeordnetem Erzeugungszähler."""
    mappings = {aid: _json(m) for aid, m in (await session.execute(text(
        "SELECT id, sensor_mapping FROM anlagen"))).all()}
    out: set[int] = set()
    for inv_id, aid, parameter in (await session.execute(text(
            "SELECT id, anlage_id, parameter FROM investitionen WHERE typ = 'sonstiges'"))).all():
        if _json(parameter).get("kategorie") == "erzeuger" and zaehler_zugeordnet(mappings.get(aid), inv_id):
            out.add(aid)
    return sorted(out)


async def migriere(session: AsyncSession) -> int:
    """Löscht die Korrekturprofile der betroffenen Anlagen; gibt die Zahl der gelöschten Zeilen zurück."""
    geloescht = 0
    for aid in await betroffene_anlagen(session):
        geloescht += (await session.execute(text(
            "DELETE FROM korrekturprofile WHERE anlage_id = :a"), {"a": aid})).rowcount or 0
    return geloescht
