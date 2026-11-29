"""Werkbank «Tag neu aggregieren» und «Mehrere Tage neu aggregieren» an einem **gehaltenen Tag** («Ein Sensor je Feld»,
Abschnitt 2k, N4/N5; Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Entscheide des Masters nach der zweiten
Nachmessung»).

Ein Tag mit behaltenen Werten eines eingefrorenen Felds, den der Tagesweg nicht neu bilden kann (Rückhalt H19,
``snapshot/eingefroren.tag_bleibt``) oder dessen Neu-Aufbau einen gespeicherten Wert vor T1 änderte (Sperre H20,
``eingefroren.sperre_vor_t1``), meldet sich bei der Werkbank mit ``TagBleibtEingefroren`` und dem Satz samt Lösungsweg. Bis
2k wurde daraus HTTP 500 (Einzeltag) bzw. ein Absturz mitten im Bereich (``MissingGreenlet`` nach dem Rollback, die übrigen Tage
ungeschrieben). Jetzt:

* **Einzeltag** (``repair_orchestrator._execute_reaggregate_day``): Antwort mit ``status = "gehalten"`` und dem Satz als
  ``quelle_text`` — die Route ``reaggregate-tag`` antwortet 200, Tages- und Stundenzeilen bleiben.
* **Bereich** (``execute_reaggregate_range``, hierher aus ``repair_orchestrator.py`` verlegt — Dateilänge): die übrigen Tage
  werden gebildet, die gehaltenen stehen in ``gehalten`` (Datum und Satz).

Was davor schon geschah, bleibt wie bisher: mit ``mit_resnap`` holt die Werkbank die Stände des Tags vor dem Tagesweg aus Home
Assistant neu (H22, belassen).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from backend.services.repair_orchestrator import RepairOperationRequest

logger = logging.getLogger(__name__)

#: Status der Antwort an einem gehaltenen Tag (Einzeltag; Route ``reaggregate-tag``).
STATUS_GEHALTEN = "gehalten"
#: Abschnitt 2m (Punkt 6): HTTP-Status der Absage, wenn ein Tag nicht gebildet werden kann (``TagNichtGebildet``).
HTTP_TAG_NICHT_GEBILDET = 422


class TagNichtGebildet(RuntimeError):
    """**Abschnitt 2m (Punkt 6):** «Tag neu aggregieren» kann den Tag nicht bilden — weder Home Assistant noch eedc tragen für
    ihn Werte (``repair_orchestrator._execute_reaggregate_day``: «Aggregation für … nicht möglich — <Grund>», N-596 «Tag …
    nicht neu geschrieben — <Grund>»). Das ist eine Absage mit Grund, kein Absturz: die Routen ``reaggregate-tag`` und
    ``/api/repair/execute`` antworten mit ``HTTP_TAG_NICHT_GEBILDET`` und dem Satz statt mit HTTP 500. Als ``RuntimeError``
    bleibt jeder andere Aufrufer (Bereich, Hintergrund-Läufe) unverändert."""


async def aggregat_oder_gehalten(anlage, datum: date, db: AsyncSession) -> tuple[Any, Optional[str], Optional[str]]:
    """``repair_orchestrator._reparatur_aggregat`` — hält der Tag (``TagBleibtEingefroren``), ``(None, None, Satz)``; sonst
    ``(zusammenfassung, quelle, None)``. Geschrieben ist am gehaltenen Tag nichts (der Rückhalt prüft vor dem Schreiben, die Sperre
    nimmt ihren Savepoint zurück)."""
    from backend.services.repair_orchestrator import _reparatur_aggregat
    from backend.services.snapshot.eingefroren import TagBleibtEingefroren

    try:
        zusammenfassung, quelle = await _reparatur_aggregat(anlage, datum, db)
    except TagBleibtEingefroren as e:
        return None, None, str(e)
    return zusammenfassung, quelle, None


async def execute_reaggregate_range(req: RepairOperationRequest, db: AsyncSession) -> dict[str, Any]:
    """Seriell pro Tag: optional Resnap, dann `_reparatur_aggregat`, db.commit.

    Per-Tag-Commit bewusst gewählt (statt atomar): bei 31 Tagen und HTTP-
    Timeout-/Worker-Restart-Risiko ist "bereits aggregierte Tage drin"
    deutlich nutzerfreundlicher als ein finales Rollback.

    Der LTS-Rückfall (s. `_reparatur_aggregat`) holt hier pro Tag einen eigenen
    LTS-Read — anders als der Vollbackfill, der einen Bulk-Read über die ganze
    Range macht. Bewusst: der Rückfall greift nur, wenn der reguläre Weg leer
    bleibt, und die Bereichs-Reparatur ist auf 31 Tage gedeckelt.

    Abschnitt 2k (N5): ein gehaltener Tag steht in ``gehalten`` (Datum, Satz) und hält die übrigen nicht auf. Nach dem Rollback
    eines gescheiterten Tags liest die Schleife die Anlage neu (vorher ``MissingGreenlet`` am abgelaufenen Objekt).
    """
    from backend.services.repair_orchestrator import _load_anlage
    from backend.services.sensor_snapshot_service import resnap_anlage_range

    tage = tage_des_laufs(req.params)
    von, bis = tage[0], tage[-1]
    mit_resnap = bool(req.params.get("mit_resnap", True))
    anlage_id = req.anlage_id
    anlage = await _load_anlage(db, anlage_id)

    erfolgreich = 0
    keine_daten = 0
    fehlgeschlagen = 0
    fehler_details: list[dict[str, str]] = []
    gehalten: list[dict[str, str]] = []

    for current in tage:
        try:
            if mit_resnap:
                try:
                    tag_start = datetime.combine(current, datetime.min.time())
                    von_dt = tag_start - timedelta(hours=1)
                    bis_dt = tag_start + timedelta(days=1, hours=1)
                    await resnap_anlage_range(
                        db, anlage, von=von_dt, bis=bis_dt, include_5min=True,
                    )
                except Exception as e:
                    logger.warning(
                        f"Range-Reaggregate Anlage {anlage_id} {current}: "
                        f"Resnap fehlgeschlagen (Aggregat läuft trotzdem): "
                        f"{type(e).__name__}: {e}"
                    )

            zusammenfassung, quelle, satz = await aggregat_oder_gehalten(anlage, current, db)
            if satz is not None:
                gehalten.append({"datum": current.isoformat(), "satz": satz})
            elif zusammenfassung is None:
                keine_daten += 1
                fehler_details.append({
                    "datum": current.isoformat(),
                    # Trägt jetzt den echten Grund (`keine_live_zuordnung` /
                    # `ha_nicht_verfuegbar` / `keine_daten`) statt pauschal
                    # „keine_daten" — der Bereichs-Lauf lief über Alttage sonst
                    # komplett ins Leere, ohne zu sagen warum. N-596: ein stehen
                    # gelassener Tag meldet sich als „unveraendert:<LTS-Grund>".
                    "grund": quelle,
                })
            else:
                erfolgreich += 1
            await db.commit()
        except Exception as e:
            await db.rollback()
            fehlgeschlagen += 1
            fehler_details.append({
                "datum": current.isoformat(),
                "grund": f"{type(e).__name__}: {e}",
            })
            logger.error(
                f"Range-Reaggregate Anlage {anlage_id} {current} fehlgeschlagen: "
                f"{type(e).__name__}: {e}",
                exc_info=True,
            )
            anlage = await _load_anlage(db, anlage_id)

        verarbeitet = erfolgreich + keine_daten + fehlgeschlagen + len(gehalten)
        gesamt = len(tage)
        if verarbeitet % 5 == 0 or verarbeitet == gesamt:
            logger.info(
                f"Range-Reaggregate Anlage {anlage_id}: "
                f"{verarbeitet}/{gesamt} Tage verarbeitet "
                f"(erfolgreich={erfolgreich}, keine_daten={keine_daten}, "
                f"fehlgeschlagen={fehlgeschlagen}, gehalten={len(gehalten)})"
            )

    return {
        "von": von.isoformat(),
        "bis": bis.isoformat(),
        **({"tage": [d.isoformat() for d in tage]} if req.params.get("tage") is not None else {}),
        "verarbeitet": erfolgreich + keine_daten + fehlgeschlagen + len(gehalten),
        "erfolgreich": erfolgreich,
        "keine_daten": keine_daten,
        "fehlgeschlagen": fehlgeschlagen,
        # Cap die Detail-Liste, damit der Response-Body bei vielen Fehlern
        # nicht explodiert. Vollständiges Log steht im Backend-Logger.
        "fehler_details": fehler_details[:20],
        # Abschnitt 2k (N5): die gehaltenen Tage mit dem Satz (Grund und Lösungsweg); höchstens 31 je Lauf.
        "gehalten": gehalten,
    }


# ── «Ein Sensor je Feld», Abschnitt 4b (C2): die Tagesliste eines Befunds statt ``von``/``bis`` ─────────────────────────
#
# Ein Sammel-Befund des Daten-Checkers («Tage neu aufbauen») nennt genau die Tage, an denen der Knopf wirkt — ohne die Tage
# dazwischen (Gegenprüfung Ü7: ``von``/``bis`` fasste jeden Tag des Bereichs an, auch Kanal-Tage und Tage ohne Befund). Die
# Operation bleibt ``reaggregate_range``; ``params.tage`` (höchstens ``REAGGREGATE_RANGE_MAX_DAYS``, alle vor heute) ersetzt
# den Bereich. Ohne ``tage`` wie bisher (Werkbank «Mehrere Tage neu aggregieren»).


def tage_des_laufs(params: dict) -> list[date]:
    """Die Tage eines Laufs: ``params.tage`` (aufsteigend, ohne Doppel) oder jeder Tag ``von`` … ``bis``."""
    if params.get("tage") is not None:
        return sorted({date.fromisoformat(str(t)) for t in params["tage"]})
    von, bis = date.fromisoformat(params["von"]), date.fromisoformat(params["bis"])
    return [von + timedelta(days=i) for i in range((bis - von).days + 1)]


async def plan_tagesliste(req: RepairOperationRequest, db: AsyncSession) -> tuple[dict, list[str], dict]:
    """Plan von ``reaggregate_range`` mit ``params.tage`` — dieselben Grenzen und Warnungen wie der Bereich."""
    from sqlalchemy import func, select

    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.repair_orchestrator import (
        BEREICH_WARNUNGEN, REAGGREGATE_RANGE_MAX_DAYS, _kanal_hinweis, _load_anlage,
    )

    try:
        tage = tage_des_laufs(req.params)
    except (TypeError, ValueError) as e:
        raise ValueError("REAGGREGATE_RANGE: params.tage ist eine Liste von Tagen (YYYY-MM-DD)") from e
    if not tage:
        raise ValueError("REAGGREGATE_RANGE: params.tage ist leer")
    if len(tage) > REAGGREGATE_RANGE_MAX_DAYS:
        raise ValueError(f"{len(tage)} Tage übersteigen das Maximum von {REAGGREGATE_RANGE_MAX_DAYS} Tagen pro Lauf.")
    from datetime import date as _date   # beim Aufruf (Proben stellen «heute» über ``sys.modules``)

    if tage[-1] >= _date.today():
        raise ValueError(f"Die Liste reicht bis heute ({tage[-1]:%d.%m.%Y}). Der laufende Tag lässt sich erst morgen neu "
                         "aufbauen.")
    anlage = await _load_anlage(db, req.anlage_id)
    vorhandene = await db.scalar(select(func.count(TagesZusammenfassung.id)).where(
        TagesZusammenfassung.anlage_id == anlage.id, TagesZusammenfassung.datum.in_(tage))) or 0
    warnings = [*BEREICH_WARNUNGEN, *await _kanal_hinweis(db, anlage.id, tage[0], tage[-1], tage)]
    liste = [d.isoformat() for d in tage]
    return ({"anzahl_tage": len(tage), "tage_mit_bestehender_zusammenfassung": int(vorhandene)}, warnings,
            {"von": liste[0], "bis": liste[-1], "tage": liste, "anzahl_tage": len(tage)})
