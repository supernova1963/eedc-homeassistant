"""Börsenpreise nachholen: Tage ohne Börsenpreis bekommen ihn nachts, in begrenzter Menge je Lauf (N-841, 6.12.2026).

**Anlass.** Der Börsenpreis (aWATTar/EPEX) kommt aus einem Abruf je Tag, den ``aggregate_day`` beim Bilden des Tages macht.
Lehnt der Dienst ab (HTTP 429 — im Lab am 4.12.2026 440-mal in einem Vollbackfill), bleibt der Tag ohne Börsenpreis; bis
hierher holte ihn kein Lauf nach (Lab-Kopie 23.11.2026: 551 von 712 Tagen ohne Börsenpreis). Mit dem Börsenpreis fehlen
Ø/Min der Börse, die negativen Preisstunden und — bei «§51 EEG» — die Einspeisung bei negativem Preis.

**Regel.** Der Self-Healing-Lauf um 02:15 (``scheduler.energie_profil_aggregation_recovery_job``) ruft ``nachholen_alle``:
höchstens ``NACHHOL_TAGE_JE_LAUF`` Tage je Lauf, die jüngsten zuerst, je Anlage aufsteigend geschrieben (damit Slot 0 eines
Tages die Stunde 23 des Vortags findet). Ein Tag gilt als «ohne Börsenpreis», wenn seine Tageszeile ``boersenpreis_avg_cent``
leer hat und keine seiner Stundenzeilen einen ``boersenpreis_cent`` trägt; nur vergangene Tage. Abgefragt wird über
``strompreis_markt_service.get_strompreis_stunden`` — derselbe Abruf wie ``aggregate_day``, für jede Anlage (dort heißt es
«Börsenpreis, immer»). Lehnt der Dienst ab, endet der Lauf (``pause_aktiv``); scheitert der Abruf am Netz, ebenso; hat der
Dienst für einen Tag keine Preise, merkt sich der Prozess den Tag und fragt ihn nicht erneut.

**Was geschrieben wird — nur bisher leere Felder:** je Stundenzeile ``boersenpreis_cent`` (Zeile ``h`` = Preis der Stunde
``[h, h+1)``, wie ``aggregator.baue_stundenzeile``); in der Tageszeile ``boersenpreis_avg_cent``, ``boersenpreis_min_cent``,
``negative_preis_stunden`` und, wenn leer, ``einspeisung_neg_preis_kwh``. Gerechnet wird an den Stellen, die ``aggregate_day``
benutzt: ``aggregator.tages_kennzahlen`` (Ø, Min, negative Stunden; §51 an einem Bestandstag, Slot ``h`` mit dem Preis
``h − 1``, Slot 0 mit Stunde 23 des Vortags) bzw. ``kanal_stunden.einspeisung_neg_preis_der_kanal_stunden`` an einem Kanal-Tag
der Bilanz (Mischzeilen von ``stunden_der_tage``, Beginn-Raster). Trägt eine Stundenzeile des Tages noch die alte
Slot-Konvention (``slot_konvention.zeile_traegt_backward_kw`` falsch), bleibt §51 leer — die Paarung wäre eine andere.
Kein Tag, der schon einen Börsenpreis trägt, wird angefasst; auch nicht der Folgetag eines nachgeholten Tages (sein Slot 0
bleibt, wie er gebildet wurde).
"""

from __future__ import annotations

import logging
from datetime import date
from types import SimpleNamespace
from typing import Optional

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.anlage import Anlage
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung

logger = logging.getLogger(__name__)

#: Höchstens so viele Tage fragt ein Lauf ab (über alle Anlagen).
NACHHOL_TAGE_JE_LAUF = 30
#: Tage, für die der Dienst in diesem Prozess keine Preise hatte (Markt, Tag) — nicht erneut fragen.
_ohne_preise: set[tuple[str, date]] = set()


async def tage_ohne_boerse(db: AsyncSession, anlage_id: int, bis: date) -> list[date]:
    """Tage vor ``bis`` mit Tageszeile ohne ``boersenpreis_avg_cent``, mit Stundenzeilen, keine davon mit Börsenpreis."""
    tz, tep = TagesZusammenfassung, TagesEnergieProfil
    mit_zeile = exists().where(tep.anlage_id == anlage_id, tep.datum == tz.datum)
    mit_preis = exists().where(tep.anlage_id == anlage_id, tep.datum == tz.datum, tep.boersenpreis_cent.is_not(None))
    rows = await db.execute(select(tz.datum).where(
        tz.anlage_id == anlage_id, tz.datum < bis, tz.boersenpreis_avg_cent.is_(None), mit_zeile, ~mit_preis,
    ).order_by(tz.datum.desc()))
    return [r[0] for r in rows.all()]


async def _stunden_einspeisung(db: AsyncSession, anlage_id: int, tag: date) -> tuple[Optional[list], bool, dict]:
    """Die Stunden des Tages über die Lesestelle ``stunden_der_tage`` (S5-R1/R6): ``(Zeilen, Kanal-Tag?, {Stunde: Einspeisung > 0})``;
    ``None`` statt der Zeilen, wenn eine Bestandszeile noch die alte Slot-Konvention trägt (§51 bliebe leer)."""
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster, zeile_traegt_backward_kw
    from backend.services.energie_profil.kanal_stunden import stunden_der_tage

    zeilen = [z for z in await stunden_der_tage(db, anlage_id, tag, tag, felder=("einspeisung_kw", "boersenpreis_cent"))
              if z.datum == tag]
    kanal_tag = bool(zeilen) and all(ist_beginn_raster(z) for z in zeilen)
    if not kanal_tag and not all(zeile_traegt_backward_kw(z) for z in zeilen):
        return None, False, {}
    return zeilen, kanal_tag, {z.stunde: z.einspeisung_kw for z in zeilen if z.einspeisung_kw is not None and z.einspeisung_kw > 0}


async def tag_nachholen(db: AsyncSession, anlage: Anlage, tag: date, preise: dict[int, float]) -> int:
    """Die abgerufenen Preise in die leeren Börsen-Felder des Tages schreiben. Returns: Zahl der gesetzten Felder."""
    from backend.services.energie_profil._helpers import StrompreisStunden
    from backend.services.energie_profil.aggregator import TagesAkkumulator, _boerse_vortag_23, tages_kennzahlen
    from backend.services.energie_profil.kanal_stunden import einspeisung_neg_preis_der_kanal_stunden

    tz = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage.id, TagesZusammenfassung.datum == tag))).scalar_one_or_none()
    zeilen = list((await db.execute(select(TagesEnergieProfil).where(
        TagesEnergieProfil.anlage_id == anlage.id, TagesEnergieProfil.datum == tag)
        .order_by(TagesEnergieProfil.stunde))).scalars().all())
    if tz is None or tz.boersenpreis_avg_cent is not None or not zeilen \
            or any(z.boersenpreis_cent is not None for z in zeilen):
        return 0
    stunden, kanal_tag, einspeisung = await _stunden_einspeisung(db, anlage.id, tag)
    akku = TagesAkkumulator()
    if stunden is not None and not kanal_tag:
        akku.einspeisung_pro_stunde = einspeisung
    avg, minimum, neg_stunden, einsp_neg, _zyklen, _pr = tages_kennzahlen(
        anlage, tag, [], akku, StrompreisStunden(sensor={}, boerse=preise), await _boerse_vortag_23(db, anlage.id, tag))
    if kanal_tag:
        einsp_neg = einspeisung_neg_preis_der_kanal_stunden(SimpleNamespace(zeilen=stunden), preise)
    elif stunden is None:
        einsp_neg = None
    gesetzt = 0
    for z in zeilen:
        if preise.get(z.stunde) is not None:
            z.boersenpreis_cent = preise[z.stunde]
            gesetzt += 1
    for feld, wert in (("boersenpreis_avg_cent", avg), ("boersenpreis_min_cent", minimum),
                       ("negative_preis_stunden", neg_stunden), ("einspeisung_neg_preis_kwh", einsp_neg)):
        if wert is not None and getattr(tz, feld) is None:
            setattr(tz, feld, wert)
            gesetzt += 1
    await db.flush()
    return gesetzt


async def nachholen_alle(heute: Optional[date] = None, grenze: int = NACHHOL_TAGE_JE_LAUF, sitzung=None) -> dict:
    """Ein Lauf über alle Anlagen. Returns ``{"tage": geschrieben, "felder": n, "gefragt": n, "abbruch": Grund | None}``."""
    from backend.services import strompreis_markt_service as smp

    heute = heute or date.today()
    if sitzung is None:
        from backend.core.database import get_session as sitzung
    erg: dict = {"tage": 0, "felder": 0, "gefragt": 0, "abbruch": None}
    async with sitzung() as db:
        anlagen = list((await db.execute(select(Anlage).order_by(Anlage.id))).scalars().all())
        offen: list[tuple[date, Anlage, str]] = []
        for anlage in anlagen:
            markt = smp.markt_des_landes(getattr(anlage, "standort_land", None))
            offen += [(t, anlage, markt) for t in await tage_ohne_boerse(db, anlage.id, heute)
                      if (markt, t) not in _ohne_preise]
        auswahl = sorted(sorted(offen, key=lambda x: x[0], reverse=True)[:grenze], key=lambda x: (x[1].id, x[0]))
        for tag, anlage, markt in auswahl:
            if smp.pause_aktiv(markt):
                erg["abbruch"] = "Dienst lehnt ab (HTTP 429)"
                break
            erg["gefragt"] += 1
            preise = await smp.get_strompreis_stunden(getattr(anlage, "standort_land", None), tag)
            if not preise:
                if smp.pause_aktiv(markt):
                    erg["abbruch"] = "Dienst lehnt ab (HTTP 429)"
                    break
                if smp.abruf_gescheitert(tag, markt):
                    erg["abbruch"] = "Abruf gescheitert (Netz oder Dienst)"
                    break
                _ohne_preise.add((markt, tag))
                continue
            n = await tag_nachholen(db, anlage, tag, preise)
            if n:
                erg["tage"] += 1
                erg["felder"] += n
            await db.commit()
    if erg["tage"] or erg["abbruch"]:
        logger.info("Börsenpreise nachgeholt: %d Tage, %d Felder (%d gefragt)%s", erg["tage"], erg["felder"], erg["gefragt"],
                    f" — Lauf beendet: {erg['abbruch']}" if erg["abbruch"] else "")
    return erg


async def scheduler_lauf() -> None:
    """Der Teil des Self-Healing-Laufs um 02:15 (``scheduler.energie_profil_aggregation_recovery_job``): ``nachholen_alle`` und,
    wenn Tage geschrieben wurden, eine Zeile im Aktivitätsprotokoll (Kategorie Scheduler-Jobs). Ein Fehler hält den Job nicht an."""
    from backend.services.activity_service import log_activity

    try:
        erg = await nachholen_alle()
        if erg["tage"]:
            await log_activity(kategorie="scheduler", aktion="Börsenpreise nachgeholt", erfolg=True,
                               details=f"{erg['tage']} Tage" + (f"; Lauf beendet: {erg['abbruch']}" if erg["abbruch"] else ""))
    except Exception as e:  # noqa: BLE001 — der Nachhol-Lauf darf den Self-Healing-Job nicht abbrechen
        logger.warning("Börsenpreise nachholen fehlgeschlagen: %s: %s", type(e).__name__, e)
