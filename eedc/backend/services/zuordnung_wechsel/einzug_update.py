"""«Ein Sensor je Feld», L9 — **der Einzug beim Update** (Auftrag ``auftrag-bau-ein-sensor-je-feld-2026-11-24.md``, Abschnitt 2;
Konzept ``konzept-ein-sensor-je-feld-2026-11-24.md`` §3 L9, R5).

Bestehende Anlagen: nach dem Update gilt der zugeordnete Sensor von selbst, ohne Knopf. Eine Start-Migration
(``core/database.py``, ``_apply_once``, Name ``NAME``) legt **ohne Home Assistant** je Feld einen Lauf ``einzug`` an
(``einzug.lauf_anlegen``, Anlass ``update``); T1 liest erst der Lauf, wenn Home Assistant erreichbar ist (Stundenlauf
``korrektur_lauf.offene_anstossen``, nach dem Start ``fortsetzen_nach_dem_start``). Den Ablauf (Sicherung, eine Transaktion,
Tage) trägt ``einzug.nachlauf`` — derselbe Baustein wie «Bisherige Werte bleiben».

**Welches Feld einen Lauf bekommt** (aus den Daten): die wirksame Quelle ist ein Home-Assistant-Sensor ``E``, das Feld hat
einen Kanal, und mindestens eins von
* (q) der Kanal trägt eine Quelle, die nicht ``E`` ist — eine andere Entität, eine Mitschrift (MQTT, ``sensor_snapshots:``),
  ein Bestand; nicht der Platzhalter ohne Entität (nach «löschen»), keine verworfene (ihre Zeilen sind gelöscht) und keine
  schon eingefrorene Quelle;
* (z) eine gültige Zeile «Quelle gewechselt» des Felds, die nicht schon eine Zeile des Einzugs ist (Art davor ≠
  ``eingefroren``) — auch offene Zeilen aus 4.3.2 (``offen``/``offen_schnitt``, Entscheid H5 = (b)) und angesetzte
  (``beide``/``schnitt``);
* (m) eine Marke ``verworfen_ts`` an einer Quelle von ``E`` (innerhalb der Statistik des zugeordneten Sensors verliert sie
  ihre Wirkung, E1).
Ein Feld, dessen Kanal nur ``E`` trägt und das keine Zeile und keine Marke hat, bekommt keinen Lauf. Leistungs-, Ladezustands-
und Temperaturfelder haben keine wirksame Quelle in ``lade_wirksame_quellen`` und keinen Einzug (Konzept §6 Nr. 10).

**Offene Zeilen aus 4.3.2** (H5): eine offene Zeile eines Felds mit Lauf führt der Einzug (aufgehoben bzw. eingefroren,
``einzug._zeile``); eine offene Zeile eines Felds ohne Lauf (kein Kanal, Quelle heute nicht Home Assistant) verliert ``offen``
und rechnet als Naht ohne Rand — wie bisher eine Zeile, die nie angesetzt werden konnte. Danach gibt es kein Ansetzen mehr.

**Signal** (L9, Anwender-Information im Backend): die Migration schreibt eine Protokoll-Zeile «Update: Werte der zugeordneten
Sensoren werden übernommen» mit der Zahl und den Namen der Felder (Abschnitt 4a, H47); jeder fertige Lauf des Anlasses ``update`` eine Zeile mit Feld, T1 und dem Ort der Sicherung
(``einzug.nachlauf``). Wiederholbar ohne Wirkung: ein Feld mit offenem Lauf bekommt keinen zweiten (``einzug.lauf_anlegen``),
ein eingezogenes Feld erfüllt keins der Kriterien mehr.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

NAME = "ein_sensor_je_feld_einzug_update"
ANLASS = "update"
#: Protokoll-Zeile der Migration (Abschnitt 4a, H47: Anwender-Sprache, keine Kennungen).
AKTION_ANGELEGT = "Update: Werte der zugeordneten Sensoren werden übernommen"
SATZ_ANGELEGT = ("{n} Feld(er): {felder} — eedc übernimmt die Werte des zugeordneten Sensors ab dem Beginn seiner Statistik in "
                 "Home Assistant, sobald Home Assistant erreichbar ist. Werte aus der Zeit davor bleiben; was je Feld gilt, "
                 "nennt der Daten-Checker («Quelle gewechselt»).")


def _gruende(e: str, quellen: list, zeilen: list) -> list[str]:
    """Die Kriterien (q, z, m), die das Feld erfüllt."""
    from backend.models.kanal import FAMILIE_EINGEFROREN, FAMILIE_SPIEGEL
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN

    q = any(x.statistic_id is not None and x.familie != FAMILIE_EINGEFROREN and x.verworfen_ts is None
            and not (x.familie == FAMILIE_SPIEGEL and x.statistic_id == e) for x in quellen)
    z = any((r.vorher or {}).get("art") != ART_EINGEFROREN for r in zeilen)
    m = any(x.verworfen_ts is not None and x.statistic_id == e for x in quellen)
    return [g for g, ja in (("q", q), ("z", z), ("m", m)) if ja]


async def felder(db: AsyncSession) -> list[dict[str, Any]]:
    """Je Feld mit Einzug ``{anlage_id, sensor_key, entity_id, gruende}``; dazu die offenen Zeilen ohne Lauf (``offen_ohne_lauf``)
    als eigene Einträge mit ``gruende = []``. Liest nur die Datenbank."""
    from backend.models.anlage import Anlage
    from backend.models.kanal import Kanal, KanalQuelle
    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.zuordnung_wechsel.ansatz import ANSATZ_WARTET
    from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

    kanaele = {(k.anlage_id, k.key): k.id for k in (await db.execute(select(Kanal))).scalars().all()}
    quellen: dict[int, list] = {}
    for q in (await db.execute(select(KanalQuelle))).scalars().all():
        quellen.setdefault(q.kanal_id, []).append(q)
    zeilen: dict[tuple, list] = {}
    for r in (await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.aufgehoben_durch.is_(None)))).scalars().all():
        zeilen.setdefault((r.anlage_id, r.sensor_key), []).append(r)
    out = []
    for anlage in (await db.execute(select(Anlage).order_by(Anlage.id))).scalars().all():
        wq = await lade_wirksame_quellen(db, anlage)
        for key in sorted(set(wq) | {k for a, k in zeilen if a == anlage.id}):
            q = wq.get(key) or {}
            e = q.get("entity_id") if q.get("art") == ART_HA else None
            kid = kanaele.get((anlage.id, key))
            zs = zeilen.get((anlage.id, key), [])
            gruende = _gruende(e, quellen.get(kid, []), zs) if e and kid is not None else []
            if gruende:
                out.append({"anlage_id": anlage.id, "sensor_key": key, "entity_id": e, "gruende": gruende})
            elif any(r.ansatz in ANSATZ_WARTET for r in zs):
                out.append({"anlage_id": anlage.id, "sensor_key": key, "entity_id": e, "gruende": [], "offen_ohne_lauf": True})
    return out


async def migriere(session: AsyncSession) -> dict[str, Any]:
    """Die Start-Migration: je Feld einen Lauf ``einzug`` anlegen (ohne Home Assistant), offene Zeilen ohne Lauf schließen,
    eine Protokoll-Zeile. Commit macht ``_apply_once``. Returns die Zahlen."""
    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.activity_service import log_activity
    from backend.services.zuordnung_wechsel import einzug
    from backend.services.zuordnung_wechsel.ansatz import ANSATZ_WARTET

    liste = await felder(session)
    laeufe, geschlossen = [], 0
    for f in liste:
        if f.get("offen_ohne_lauf"):
            geschlossen += (await session.execute(ZuordnungWechsel.__table__.update().where(and_(
                ZuordnungWechsel.anlage_id == f["anlage_id"], ZuordnungWechsel.sensor_key == f["sensor_key"],
                ZuordnungWechsel.aufgehoben_durch.is_(None), ZuordnungWechsel.ansatz.in_(sorted(ANSATZ_WARTET))))
                .values(ansatz=None))).rowcount or 0
            continue
        laeufe.append((f["anlage_id"], f["sensor_key"],
                       await einzug.lauf_anlegen(session, f["anlage_id"], f["sensor_key"], anlass=ANLASS)))
    je_anlage: dict[int, list[str]] = {}
    for a, k, _lauf in laeufe:
        je_anlage.setdefault(a, []).append(k)
    from backend.services.snapshot.eingefroren import feld_namen

    for a, keys in je_anlage.items():
        # Abschnitt 4a (H47): in Anwender-Sprache, Felder mit ihrem Namen aus der Oberfläche (bis dahin «Einzug beim Update
        # angelegt — 1 Felder: inv:2:ladung_kwh …»).
        await log_activity(kategorie="sensorwechsel", aktion=AKTION_ANGELEGT,
                           details=SATZ_ANGELEGT.format(n=len(keys), felder=await feld_namen(session, a, keys)),
                           anlage_id=a, db=session)
    logger.info("Einzug beim Update: %d Läufe angelegt, %d offene Zeilen ohne Lauf geschlossen", len(laeufe), geschlossen)
    return {"laeufe": len(laeufe), "offen_geschlossen": geschlossen}
