"""«Ein Sensor je Feld», 0.4 (Entscheid Master nach Abschnitt 0: Option a) — **der gespeicherte Leistungsverlauf vor dem Beginn
der Statistik des zugeordneten Leistungs-Sensors bleibt stehen.**

Ein Neu-Aufbau schreibt den Verlauf je Gerät (``TagesEnergieProfil.komponenten``) aus dem heute zugeordneten Leistungs-Sensor
(Live-Historie bzw. Langzeitstatistik). Für Stunden, in denen dieser Sensor noch keine Statistik führte, hat er keinen Wert — der
gespeicherte Verlauf dieser Stunden ging verloren (gemessen am Tag von T1: PV 14,4 → 11,7, WP −19,2 → −15,6; Bericht Teil 0,
0.4), und mit ihm die Gewichte der Aufteilung nach Betriebsart (``modus_split``). Hier wird je Stunde gemischt: Stunden **vor
dem Beginn** der Statistik des zugeordneten Sensors aus dem gespeicherten ``komponenten`` des Tags, ab dann aus Home Assistant.

* Die Grenze kommt **je Lauf aus den Daten** — die erste Stundenzeile der Statistik (``ha_statistik_rand.erste_zeile``), keine
  Zeile, keine gespeicherte Marke. Nur «vor dem Beginn»: eine Lücke mitten in der Statistik füllt diese Regel nie.
* Ein Wert, den die Kurve für die Stunde trägt, gewinnt immer; gefüllt wird nur eine Stunde ohne Wert des Geräts.
* Ohne Home Assistant, ohne gespeicherte Stundenzeilen oder ohne Leistungs-Sensor: nichts zu tun.

Slot-Raster wie ``aggregator.bucket_nach_slot``: Punkt ``"HH:00"`` = Slot ``h`` = Leistung in ``[h − 1, h)``.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


async def _beginn_je_serie(anlage, datum: date, keys: set[str], ha_svc, db: AsyncSession) -> dict[str, Optional[float]]:
    """Je Serie der Beginn der Statistik ihrer Sensoren (frühester ``start_ts``; ``None`` = keine Statistik bis Tagesende)."""
    from backend.models.investition import Investition
    from backend.services.ha_statistik_rand import erste_zeile
    from backend.services.live_sensor_config import baue_investitions_serien, extract_live_config

    _basis, inv_live_map, _x, _y = extract_live_config(anlage)
    if not inv_live_map:
        return {}
    invs = {str(i.id): i for i in (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id))).scalars()}
    _core, entities = baue_investitions_serien(inv_live_map, invs, tag=datum)
    tagesende = datetime.combine(datum + timedelta(days=1), datetime.min.time()).timestamp()
    out: dict[str, Optional[float]] = {}
    for key in keys:
        beginne = []
        for eid in entities.get(key) or ():
            z = await asyncio.to_thread(erste_zeile, ha_svc, eid, tagesende)
            if z is not None:
                beginne.append(float(z["start_ts"]))
        if key in entities:
            out[key] = min(beginne) if beginne else None
    return out


async def mische(db: AsyncSession, anlage, datum: date, punkte: list) -> list:
    """Die Stundenpunkte (``aggregator.mittel_je_stunde``, nur belegte Slots) um den gespeicherten Verlauf vor dem Beginn
    ergänzen; ein Slot ohne Punkt bekommt einen, wenn der gespeicherte Verlauf ihn trägt. Returns die Punkte, nach Slot."""
    from backend.models.tages_energie_profil import TagesEnergieProfil
    from backend.services.ha_statistics_service import get_ha_statistics_service

    if not punkte:
        return punkte
    gespeichert = {r.stunde: r.komponenten for r in (await db.execute(select(TagesEnergieProfil).where(
        TagesEnergieProfil.anlage_id == anlage.id, TagesEnergieProfil.datum == datum))).scalars() if r.komponenten}
    if not gespeichert:
        return punkte
    svc = get_ha_statistics_service()
    if not svc.is_available:
        return punkte
    keys = {k for komp in gespeichert.values() for k in komp if k != "strompreis"}
    beginn = await _beginn_je_serie(anlage, datum, keys, svc, db)
    null = datetime.combine(datum, datetime.min.time())
    je_slot = {int(str(p.get("zeit", "0"))[:2]): p for p in punkte}
    for h in range(24):
        slot_beginn = (null + timedelta(hours=h - 1)).timestamp()
        werte = dict((je_slot.get(h) or {}).get("werte") or {})
        neu = {key: (gespeichert.get(h) or {}).get(key) for key, b in beginn.items()
               if key not in werte and (b is None or slot_beginn < b)
               and isinstance((gespeichert.get(h) or {}).get(key), (int, float))}
        if not neu:
            continue
        if h in je_slot:
            je_slot[h].setdefault("werte", {}).update(neu)
        else:                      # eine Stunde ohne Punkt der Kurve (die Kurve begann später): nur mit gespeichertem Wert
            je_slot[h] = {"zeit": f"{h:02d}:00", "werte": neu}
    return [je_slot[h] for h in sorted(je_slot)]
