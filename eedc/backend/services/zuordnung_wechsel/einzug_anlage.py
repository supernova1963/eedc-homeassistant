"""«Ein Sensor je Feld», Entscheid H16 — **der Einzug je Anlage in zwei Phasen** (Auftrag
`auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Entscheide des Masters nach der Nachmessung»).

Ein Lauf der Art ``einzug`` (``einzug.py``) wird nie für sich allein ausgeführt: ``korrektur_lauf.tage_neu_bilden`` gibt ihn an
``anlage_lauf`` weiter, und der führt **alle** offenen Einzüge der Anlage zusammen:

* **Phase 1** — für jedes Einzugs-Feld, dessen Kanal-Teil noch aussteht, nacheinander der Einzug selbst (T1, Sicherung des
  Felds, Zeile, Marke, Kanal ersetzen, Stände; je Feld eine Transaktion, ``korrektur_lauf._nachlauf``). Ein Feld, für dessen
  Sensor Home Assistant noch keine Statistik führt (``einzug.SATZ_OHNE_STATISTIK``), hält Phase 1 der anderen nicht auf.
* **Phase 2** — erst wenn kein anderes Feld der Anlage Phase 1 noch vor sich hat: die Vereinigung der vermerkten Tage EINMAL
  sichern (``einzug.sichern_tage``, ein ZIP je Satz Läufe, nie zweimal) und EINMAL neu bilden (``korrektur_lauf._ein_tag``);
  der Fortschritt steht je Lauf (``erledigt`` = Zahl seiner Tage bis zum zuletzt gebildeten), danach sind die Läufe fertig.

Kein Tag der Anlage wird neu gebildet, solange ein Einzugs-Feld noch nicht eingefroren ist — sonst läse der Neu-Aufbau dessen
behaltene Zeit aus einer Quelle, die das Feld nicht mehr führt (gemessen: 39 Tage `pv_41`, Bericht Teil 2b). **Abschnitt 2k (N2):**
das gilt auch für ein Feld, das auf Statistik wartet — es ist noch nicht eingefroren, und Phase 2 ließe seine behaltenen Werte
verlieren (gemessen: 34 Werte 11,52 → kein Wert). Ein dauerhaft wartendes Feld hält damit den Neu-Aufbau der Tage seiner Anlage
an (Auskunft im Daten-Checker, Abschnitt 4); Phase 1 der übrigen Felder läuft trotzdem. **Einzüge laufen
nacheinander** (eine Sperre je Ereignisschleife, ``_sperre``), auch wenn der Stundenlauf sie anstößt (``offene_anstossen``
startet eine Aufgabe je Lauf; die erste führt die Anlage, die übrigen finden nichts mehr) — gemessen vorher: 54 × «database is
locked», 19 von 22 Läufen fertig nach drei Stunden.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import select

logger = logging.getLogger(__name__)

_SPERREN: dict[int, asyncio.Lock] = {}


def _sperre() -> asyncio.Lock:
    """Die eine Sperre der laufenden Ereignisschleife (Proben laufen je Test in einer eigenen)."""
    schleife = asyncio.get_running_loop()
    return _SPERREN.setdefault(id(schleife), asyncio.Lock())


async def _einzuege(sitzungen, anlage_id: int) -> list[tuple[str, dict]]:
    """Die laufenden Einzüge der Anlage ``(lauf, zustand)``, ältester zuerst."""
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel import einzug
    from backend.services.zuordnung_wechsel.korrektur_lauf import LAEUFT, PRAEFIX

    async with sitzungen() as db:
        rows = (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all()
        out = [(r.key[len(PRAEFIX):], dict(r.value)) for r in rows if isinstance(r.value, dict)
               and r.value.get("status") == LAEUFT and r.value.get("anlage_id") == anlage_id
               and einzug.ist_nachlauf(r.value.get("fuellen"))]
    return sorted(out, key=lambda x: (str(x[1].get("beginn") or ""), x[0]))


def _halten_phase2(laeufe: list[tuple[str, dict]]) -> list[str]:
    """Die Läufe, die Phase 2 der Anlage aufhalten: jeder Einzug, dessen Phase 1 noch aussteht — **auch einer, der auf Statistik
    wartet** (Abschnitt 2k, N2: er ist noch nicht eingefroren)."""
    return [lauf for lauf, z in laeufe if not (z.get("fuellen") or {}).get("erledigt")]


async def _phase1(sitzungen, laeufe: list[tuple[str, dict]]) -> None:
    from backend.services.zuordnung_wechsel.korrektur_lauf import _nachlauf

    for lauf, z in laeufe:
        if not (z.get("fuellen") or {}).get("erledigt"):
            await _nachlauf(sitzungen, lauf, z)


async def _phase2(sitzungen, anlage_id: int, laeufe: list[tuple[str, dict]]) -> None:
    from backend.services.kanal import merken
    from backend.services.zuordnung_wechsel import einzug
    from backend.services.zuordnung_wechsel.korrektur_lauf import FERTIG, _ein_tag, _schreibe, monatsabschluss_nachziehen

    tage_je = {lauf: [date.fromisoformat(t) for t in z.get("tage") or []] for lauf, z in laeufe}
    stand = {lauf: int(z.get("erledigt") or 0) for lauf, z in laeufe}
    fehler = {lauf: list(z.get("fehler") or []) for lauf, z in laeufe}
    offen = sorted({d for lauf, t in tage_je.items() for d in t[stand[lauf]:]})
    if offen:
        async with sitzungen() as db:
            await einzug.sichern_tage(db, anlage_id, offen, sorted(tage_je))
            await db.rollback()
    for d in offen:
        try:
            await _ein_tag(sitzungen, anlage_id, d)
            grund = None
        except Exception as e:  # noqa: BLE001 — ein Tag hält die übrigen nicht auf; der Grund steht im Zustand
            logger.warning("Einzug Anlage %s: Tag %s nicht neu gebildet: %s: %s", anlage_id, d, type(e).__name__, e)
            grund = f"{type(e).__name__}: {e}"
        for lauf, t in tage_je.items():
            if d in t:
                if grund is not None:
                    fehler[lauf].append({"tag": d.isoformat(), "grund": grund})
                stand[lauf] = sum(1 for x in t if x <= d)
                await _schreibe(sitzungen, lauf, erledigt=stand[lauf], fehler=fehler[lauf])
    await monatsabschluss_nachziehen(sitzungen, anlage_id, offen)     # Nachtrag N9 (P3)
    merken.invalidiere(anlage_id)
    for lauf in tage_je:
        await _schreibe(sitzungen, lauf, status=FERTIG, ende=datetime.now().replace(microsecond=0).isoformat())


async def anlage_lauf(sitzungen, anlage_id: int) -> None:
    """Alle Einzüge der Anlage in zwei Phasen (Modul-Docstring); nie zwei Einzüge zugleich."""
    from backend.services.zuordnung_wechsel.einzug_rest import vor_phase1

    async with _sperre():
        offen = await _einzuege(sitzungen, anlage_id)
        await vor_phase1(sitzungen, anlage_id, offen)          # Abschnitt 2g (K2): Rest aus der Stundenzeile, vor Phase 1
        await _phase1(sitzungen, offen)
        laeufe = await _einzuege(sitzungen, anlage_id)
        bereit = [(lauf, z) for lauf, z in laeufe if (z.get("fuellen") or {}).get("erledigt")]
        haelt = _halten_phase2(laeufe)
        if haelt:
            logger.info("Einzug Anlage %s: Phase 2 wartet auf %s", anlage_id, haelt)
            return
        if bereit:
            await _phase2(sitzungen, anlage_id, bereit)


async def ist_einzug(sitzungen, lauf: str) -> Optional[int]:
    """Die Anlage, wenn ``lauf`` ein laufender Einzug ist, sonst ``None``."""
    from backend.services.zuordnung_wechsel import einzug
    from backend.services.zuordnung_wechsel.korrektur_lauf import LAEUFT, stand

    async with sitzungen() as db:
        z: Optional[dict[str, Any]] = await stand(db, lauf)
    if z is None or z.get("status") != LAEUFT or not einzug.ist_nachlauf(z.get("fuellen")):
        return None
    return int(z["anlage_id"])
