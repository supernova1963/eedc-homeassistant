"""Mitschrift der Prognose-Stände («App: Prognose-Seiten», Stufe C2; Regelblätter K2-1, K2-2, K2-4, K2-5, Quellen aus K2-3).

eedc hält jede Stunde fest, was die eedc-Prognose und Open-Meteo in dieser Stunde als Tagesertrag für heute und für morgen
nennen (Tabelle ``prognose_staende``, ``models/prognose_stand.py``). Ein Stand lässt sich nicht nachträglich herstellen —
deshalb wird er nie geändert und nie nachgefüllt; fehlt eine Stunde, fehlt ihr Stand. Bis C3 liest das niemand.

**Sammeln** aus EINEM Kanon-Lauf je Anlage (``kanon_tagesprognose(db, anlage, days=KANON_MIN_DAYS, skip_jitter=True,
heute=stand_tag)``), nur an Anlagen mit Koordinaten und aktiver PV (dieselbe Bedingung wie der Prefetch):

* ``eedc`` heute: ``heute_rollend_kwh`` («PV-Prognose heute (nachgeführt)»); dazu ``grenze_slot`` ← ``ist_bisher_bis_slot``,
  ``ist_bis_grenze_kwh`` ← ``ist_bisher_kwh``, ``soll_bis_grenze_kwh`` ← ``soll_bisher_kwh`` (die drei gemeinsam gesetzt oder
  gemeinsam leer — ohne Messung liefert der Kanon ein Ist 0,0 ohne Grenze, die Mitschrift schreibt dann ``NULL``),
  ``modell_tag_kwh`` ← Σ ``tage[0].profil.stunden_kwh`` (zwei Stellen), ``rest_modell_kwh``, ``faktor`` ← ``nachfuehr_faktor``;
  Profil ``tage[0].profil.stundenprofil_export_kwh``.
* ``eedc`` morgen: ``tage[1].eedc_kwh``.
* ``openmeteo`` heute/morgen: ``tage[i].om_kwh``, nur bei ``om_vollstaendig`` und vorhandener Stundenreihe (wie der Prefetch
  ``lern_soll_kwh``); Profil ``tage[0].om_stundenprofil_kwh``.

**Die drei Integrationen (K2-3)** — jede, die eedc erkennt, nicht nur die gewählte; was sie nennt, unverändert:

* ``solcast`` über Home Assistant (``get_solcast_forecast`` wie der Prefetch): heute/morgen = Eintrag von ``tage_voraus`` mit
  dem Datum ``stand_tag`` bzw. ``stand_tag + 1`` (nicht ``daily_kwh``/``tomorrow_kwh`` — die meinen den Tag des Abrufs und
  tragen eine 0 von eedc, wo die Quelle den Tag nicht nennt); Profil ``profil_fuer(stand_tag)``. Mit API-Schlüssel (Modus
  ``api``) nur die Zeile für morgen aus dem Zwischenspeicher (``solcast_api_zwischenspeicher``) — kein eigener Abruf (F-20),
  keine Zeile für heute (F-22).
* ``sfml``: Rollen ``heute_kwh``/``morgen_kwh``; Profil über ``prognose_adapter.sfml_profil_heute`` mit ``stand_tag``.
* ``noxcast``: heute = «Erwartung heute» (``heute_erwartung_kwh``, F-8), morgen = ``morgen_kwh``; Profil aus dem Attribut
  ``hourly`` von «Prognose heute» (``prognose_adapter.noxcast_stundenprofil_aus_hourly``). Die Zeile für heute trägt dazu
  «Prognose heute» (``heute_kwh``) in ``modell_tag_kwh`` (N-880) — den Tageswert, den NoxCast um 6 Uhr festschreibt und
  danach nicht nachführt; ohne Wert ``NULL``, die Zeile entsteht weiter aus «Erwartung heute».

``modell_tag_kwh`` hat damit je Quelle eine Bedeutung, beide «der nicht nachgeführte Tageswert»: an der Zeile ``eedc`` die
Σ der Modell-Slots des Kanon-Laufs, an der Zeile ``noxcast`` «Prognose heute» der Quelle. Gelesen wird es für NoxCast nur
von :func:`stand_abend_fest` (Stand «Abend» der Güte).

Die Erkennung gilt für das Home Assistant: jede Anlage bekommt dieselben Zeilen; je Stundenlauf liest eedc jede Integration
einmal (Zwischenspeicher der Erkennung 5 Minuten). Ein Fehler einer Quelle kostet nur ihre Zeilen.

Kein Wert ⇒ keine Zeile, eine gelieferte 0,0 ist ein Wert (``is not None``). Das Profil steht nur an ``zieltag = stand_tag``,
am ersten Stand des Tages je Quelle und an jedem Stand der Stunden 6, 7, 8.

**Schreiber und Anstoß (F-7):** der Stundenlauf stößt ``staende_anstossen`` nach seiner Sitzung an und wartet nicht;
höchstens ein Schreiber zur Zeit. Der Schreiber wartet einmal 1–30 s; liegt die Uhr danach nicht mehr in der Stunde des
Anstoßes, schreibt er nichts. Der Kanon-Lauf (jeder Abruf nach außen) liegt in einer Sitzung ohne Schreibvorgang, das Schreiben
(``INSERT … ON CONFLICT DO NOTHING`` — der erste Stand gilt) in einer eigenen kurzen Sitzung. Ein Fehler steht als Warnung im Log
und höchstens einmal je Tag im Aktivitäts-Protokoll.

**Lesestellen** «Morgen» (K2-2), «Vortag» (K2-5), dazu «Mittag» und «Abend» für die Güte (K3-3, Stufe C3; «Abend» für NoxCast
über :func:`stand_abend_fest`, N-880); **Aufräumen** nach 400 Tagen aus dem Job «API-Cache Cleanup» (F-11), ohne
Zeile im Aktivitäts-Protokoll. Keine Änderung an ``aggregate_day`` oder einem Lösch-Weg der Messwerte (K2-4): die Zeilen fallen
nur mit der Anlage (Fremdschlüssel) und nach 400 Tagen.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.models.prognose_stand import PrognoseStand

logger = logging.getLogger(__name__)

#: Stunden, deren Stand für den laufenden Tag das Profil trägt — das Fenster des Stands «Morgen» (K2-2).
PROFIL_STUNDEN = (6, 7, 8)
#: Stunden des Stands «Mittag» der Güte (K3-3) — wie die Mittags-Spalten der Tageszeile (first-write 12:00–13:59).
MITTAG_STUNDEN = (12, 13)
AUFBEWAHRUNG_TAGE = 400
#: Wartezeit vor dem Kanon-Lauf, einmal je Anstoß (Spanne wie ``wetter/cache.py`` vor einem Wetter-Abruf, F-7).
WARTE_SPANNE_S = (1.0, 30.0)
AKTION_FEHLER = "Prognose-Mitschrift fehlgeschlagen"


@dataclass
class Stand:
    quelle: str
    zieltag: date
    kwh: float
    profil: Optional[list] = None
    ist_bis_grenze_kwh: Optional[float] = None
    grenze_slot: Optional[int] = None
    soll_bis_grenze_kwh: Optional[float] = None
    modell_tag_kwh: Optional[float] = None
    rest_modell_kwh: Optional[float] = None
    faktor: Optional[float] = None


def _eedc_heute(kanon: Any, tag0: Any, heute: date) -> Optional[Stand]:
    """Der eedc-Stand für heute — nur mit Profil und nachgeführtem Wert; Grenze, Ist und Soll gemeinsam gesetzt oder leer."""
    if tag0 is None or tag0.profil is None or kanon.heute_rollend_kwh is None:
        return None
    grenze = kanon.ist_bisher_bis_slot
    return Stand(
        "eedc", heute, kanon.heute_rollend_kwh, list(tag0.profil.stundenprofil_export_kwh),
        ist_bis_grenze_kwh=kanon.ist_bisher_kwh if grenze is not None else None,
        grenze_slot=grenze,
        soll_bis_grenze_kwh=kanon.soll_bisher_kwh if grenze is not None else None,
        modell_tag_kwh=round(sum(float(v or 0.0) for v in tag0.profil.stunden_kwh), 2),
        rest_modell_kwh=kanon.rest_modell_kwh,
        faktor=kanon.nachfuehr_faktor,
    )


def staende_aus_kanon(kanon: Any, heute: date) -> list[Stand]:
    """Die Stände für heute und morgen aus EINEM Kanon-Lauf. Kein Wert ⇒ kein Stand; nichts wird ersetzt."""
    if kanon is None:
        return []
    tage = list(kanon.tage or [])
    tag0 = tage[0] if len(tage) > 0 else None
    tag1 = tage[1] if len(tage) > 1 else None
    out: list[Stand] = []
    eedc0 = _eedc_heute(kanon, tag0, heute)
    if eedc0 is not None:
        out.append(eedc0)
    if tag1 is not None and tag1.eedc_kwh is not None:
        out.append(Stand("eedc", heute + timedelta(days=1), tag1.eedc_kwh))
    for off, tag in ((0, tag0), (1, tag1)):
        if tag is not None and tag.om_vollstaendig and tag.om_stundenprofil_kwh is not None and tag.om_kwh is not None:
            out.append(Stand("openmeteo", heute + timedelta(days=off), tag.om_kwh, list(tag.om_stundenprofil_kwh)))
    return out


async def schreibt_mitschrift(db, anlage) -> bool:
    """Die Bedingung «an diese Anlage schreibt die Mitschrift» (K2-1 Nr. 4) — dieselbe wie der Prefetch: Koordinaten, aktive
    PV-Module bzw. Balkonkraftwerke, mindestens ein String. Der Schreiber ruft sie je Anlage; ``None`` (Anlage fehlt) ⇒ nein."""
    from backend.core.berechnungen.erzeuger_traeger import erzeuger_traeger
    from backend.models.investition import Investition
    from backend.services.pv_orientation import erzeuger_string_configs
    from backend.utils.investition_filter import aktiv_jetzt

    if anlage is None or anlage.latitude is None or anlage.longitude is None:
        return False
    r = await db.execute(select(Investition).where(
        Investition.anlage_id == anlage.id, Investition.typ.in_(["pv-module", "balkonkraftwerk"]), aktiv_jetzt()))
    traeger = erzeuger_traeger(r.scalars().all())
    return bool(traeger) and bool(erzeuger_string_configs(traeger))


def _zwei_staende(quelle: str, stand_tag: date, heute: Optional[float], morgen: Optional[float],
                  profil: Optional[list]) -> list[Stand]:
    """Stand für heute (mit Profil) und für morgen — je nur mit Wert; eine gelieferte 0,0 ist ein Wert."""
    out: list[Stand] = []
    if heute is not None:
        out.append(Stand(quelle, stand_tag, heute, list(profil) if profil is not None else None))
    if morgen is not None:
        out.append(Stand(quelle, stand_tag + timedelta(days=1), morgen))
    return out


def _tag_kwh(tage_voraus, tag: date) -> Optional[float]:
    """``kwh`` des Eintrags mit dem Datum ``tag`` aus Solcasts ``tage_voraus`` — kein Eintrag ⇒ ``None``."""
    eintrag = next((t for t in tage_voraus or [] if t.get("datum") == tag.isoformat()), None)
    return eintrag.get("kwh") if eintrag is not None else None


async def _staende_solcast(anlage, stand_tag: date) -> list[Stand]:
    """Solcast über das Datum (K2-3); mit API-Schlüssel nur morgen, aus dem Zwischenspeicher, ohne Abruf (F-20, F-22)."""
    from backend.services import solcast_service as scs

    cfg = (anlage.sensor_mapping or {}).get("solcast_config") or {}
    if cfg.get("modus") == "api":
        fc = scs.solcast_api_zwischenspeicher(anlage)
        return _zwei_staende("solcast", stand_tag, None, _tag_kwh(fc.tage_voraus, stand_tag + timedelta(days=1)), None) \
            if fc is not None else []
    fc = await scs.get_solcast_forecast(anlage)
    if fc is None:
        return []
    profil = fc.profil_fuer(stand_tag)
    return _zwei_staende("solcast", stand_tag, _tag_kwh(fc.tage_voraus, stand_tag),
                         _tag_kwh(fc.tage_voraus, stand_tag + timedelta(days=1)), profil.p50 if profil else None)


async def _staende_sfml(stand_tag: date) -> list[Stand]:
    from backend.services.prognose_adapter import sfml_profil_heute
    from backend.services.prognose_discovery import discover_prognose_sensoren

    disc = await discover_prognose_sensoren("sfml")
    if not disc.gefunden:
        return []
    profil, _tage = sfml_profil_heute(disc.attribut("stundenprofil"), disc.attribut("heute_kwh"), stand_tag)
    return _zwei_staende("sfml", stand_tag, disc.wert("heute_kwh"), disc.wert("morgen_kwh"), profil)


async def _staende_noxcast(stand_tag: date) -> list[Stand]:
    from backend.services.prognose_adapter import noxcast_stundenprofil_aus_hourly
    from backend.services.prognose_discovery import discover_prognose_sensoren

    disc = await discover_prognose_sensoren("noxcast")
    if not disc.gefunden:
        return []
    prognose_heute = disc.sensoren.get("heute_kwh")
    profil = noxcast_stundenprofil_aus_hourly(prognose_heute.attribute.get("hourly"), stand_tag) if prognose_heute else None
    staende = _zwei_staende("noxcast", stand_tag, disc.wert("heute_erwartung_kwh"), disc.wert("morgen_kwh"), profil)
    for s in staende:
        if s.zieltag == stand_tag:
            # N-880: «Prognose heute» (um 6 Uhr festgeschrieben) — der Wert des Stands «Abend» (:func:`stand_abend_fest`).
            s.modell_tag_kwh = disc.wert("heute_kwh")
    return staende


async def staende_der_integrationen(anlage, stand_tag: date) -> list[Stand]:
    """Solcast, SFML, NoxCast (K2-3) — jede für sich; ein Fehler einer Quelle kostet nur ihre Zeilen."""
    out: list[Stand] = []
    for quelle, lesen in (("solcast", lambda: _staende_solcast(anlage, stand_tag)),
                          ("sfml", lambda: _staende_sfml(stand_tag)),
                          ("noxcast", lambda: _staende_noxcast(stand_tag))):
        try:
            out += await lesen()
        except Exception as e:  # noqa: BLE001 — eine Quelle darf die anderen nicht aufhalten
            logger.warning("Prognose-Mitschrift: Quelle %s ohne Stand: %s: %s", quelle, type(e).__name__, e)
    return out


async def sammeln(db, anlage, stand_tag: date) -> list[Stand]:
    """EIN Kanon-Lauf (nur lesend, er hat schon gewartet), daraus die Stände von eedc und Open-Meteo; dazu die Stände der
    Integrationen (keine Schreib-Transaktion offen — die Sitzung des Aufrufers liest nur)."""
    from backend.services.prognose_kanon import KANON_MIN_DAYS, kanon_tagesprognose

    kanon = await kanon_tagesprognose(db, anlage, days=KANON_MIN_DAYS, skip_jitter=True, heute=stand_tag)
    return staende_aus_kanon(kanon, stand_tag) + await staende_der_integrationen(anlage, stand_tag)


async def schreiben(db, anlage_id: int, stand_tag: date, stunde: int, staende: list[Stand],
                    erstellt_am: Optional[datetime] = None) -> int:
    """Die Stände einer Stunde schreiben; ein vorhandener Stand desselben Schlüssels bleibt (der zweite Versuch wird verworfen).

    Profil nur an ``zieltag = stand_tag``, am ersten Stand des Tages je Quelle und an den Ständen der Stunden 6, 7, 8.
    Returns die Zahl der neuen Zeilen."""
    if not staende:
        return 0
    erstellt_am = erstellt_am or datetime.now()
    vorhanden = set((await db.execute(select(PrognoseStand.quelle).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.stand_tag == stand_tag,
        PrognoseStand.zieltag == stand_tag).distinct())).scalars().all())
    zeilen = []
    for s in staende:
        mit_profil = s.zieltag == stand_tag and (s.quelle not in vorhanden or stunde in PROFIL_STUNDEN)
        zeilen.append({
            "anlage_id": anlage_id, "quelle": s.quelle, "stand_tag": stand_tag, "stunde": stunde, "zieltag": s.zieltag,
            "kwh": s.kwh, "ist_bis_grenze_kwh": s.ist_bis_grenze_kwh, "grenze_slot": s.grenze_slot,
            "soll_bis_grenze_kwh": s.soll_bis_grenze_kwh, "modell_tag_kwh": s.modell_tag_kwh,
            "rest_modell_kwh": s.rest_modell_kwh, "faktor": s.faktor,
            "stundenprofil": s.profil if mit_profil else None, "erstellt_am": erstellt_am,
        })
    r = await db.execute(sqlite_insert(PrognoseStand).values(zeilen).on_conflict_do_nothing())
    return r.rowcount or 0


async def stand_morgen(db, anlage_id: int, quelle: str, tag: date) -> Optional[PrognoseStand]:
    """«Morgen» (K2-2): der letzte Stand mit ``stunde`` 6, 7 oder 8 für den laufenden Tag — sonst ``None``."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle, PrognoseStand.stand_tag == tag,
        PrognoseStand.zieltag == tag, PrognoseStand.stunde.in_(PROFIL_STUNDEN),
    ).order_by(PrognoseStand.stunde.desc()).limit(1))).scalar_one_or_none()


async def stand_vortag(db, anlage_id: int, quelle: str, zieltag: date) -> Optional[PrognoseStand]:
    """«Vortag» (K2-5): der letzte Stand des Vortags für ``zieltag`` — sonst ``None``."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle,
        PrognoseStand.stand_tag == zieltag - timedelta(days=1), PrognoseStand.zieltag == zieltag,
    ).order_by(PrognoseStand.stunde.desc()).limit(1))).scalar_one_or_none()


async def stand_mittag(db, anlage_id: int, quelle: str, tag: date) -> Optional[PrognoseStand]:
    """«Mittag» (K3-3 Punkt 2, für ``sfml`` und ``noxcast``): der erste Stand mit ``stunde`` 12 oder 13 für den laufenden Tag
    — wie die Mittags-Spalten der Tageszeile (first-write 12:00–13:59); sonst ``None``."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle, PrognoseStand.stand_tag == tag,
        PrognoseStand.zieltag == tag, PrognoseStand.stunde.in_(MITTAG_STUNDEN),
    ).order_by(PrognoseStand.stunde.asc()).limit(1))).scalar_one_or_none()


async def stand_abend(db, anlage_id: int, quelle: str, tag: date) -> Optional[PrognoseStand]:
    """«Abend» (K3-3 Punkt 2, für ``sfml`` und ``noxcast``): der letzte Stand des Tages für den Tag selbst — sonst ``None``."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle, PrognoseStand.stand_tag == tag,
        PrognoseStand.zieltag == tag,
    ).order_by(PrognoseStand.stunde.desc()).limit(1))).scalar_one_or_none()


async def stand_abend_fest(db, anlage_id: int, quelle: str, tag: date) -> Optional[PrognoseStand]:
    """«Abend» für ``noxcast`` (N-880): der letzte Stand des Tages für den Tag selbst, der ``modell_tag_kwh`` trägt
    («Prognose heute», von NoxCast um 6 Uhr festgeschrieben) — sonst ``None``. «Erwartung heute» (``kwh``) ist am Abend der
    Ertrag, den NoxCast selbst gezählt hat, keine Vorhersage. Ältere Stände tragen den Wert nicht; nichts wird nachgefüllt."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle, PrognoseStand.stand_tag == tag,
        PrognoseStand.zieltag == tag, PrognoseStand.modell_tag_kwh.isnot(None),
    ).order_by(PrognoseStand.stunde.desc()).limit(1))).scalar_one_or_none()


async def staende_des_tags(db, anlage_id: int, tag: date) -> list[PrognoseStand]:
    """K3-9 Route «staende»: jeder Stand für ``tag`` (``zieltag``) vom Vortag und vom Tag selbst — je Quelle und Stunde der
    Tagesertrag, den die Quelle in dieser Stunde nannte («ganzer Tag»); sortiert nach Stand-Tag, Stunde, Quelle."""
    return list((await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.zieltag == tag,
        PrognoseStand.stand_tag.in_((tag - timedelta(days=1), tag)),
    ).order_by(PrognoseStand.stand_tag, PrognoseStand.stunde, PrognoseStand.quelle))).scalars().all())


async def letztes_profil(db, anlage_id: int, quelle: str, tag: date) -> Optional[PrognoseStand]:
    """K3-9 Route «heute» (Quellen-Linien): der letzte Stand des Tages für den Tag selbst, der ein Stundenprofil trägt (das
    Profil steht am ersten Stand des Tages und an den Ständen 6, 7, 8 Uhr) — sonst ``None``."""
    return (await db.execute(select(PrognoseStand).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == quelle, PrognoseStand.stand_tag == tag,
        PrognoseStand.zieltag == tag, PrognoseStand.stundenprofil.isnot(None),
    ).order_by(PrognoseStand.stunde.desc()).limit(1))).scalar_one_or_none()


async def quellen_mit_staenden(db, anlage_id: int) -> set[str]:
    """Die Quellen, für die an dieser Anlage überhaupt ein Stand steht — die Güte fragt die Lesestellen nur für diese."""
    return set((await db.execute(select(PrognoseStand.quelle).where(
        PrognoseStand.anlage_id == anlage_id).distinct())).scalars().all())


async def erster_stand_je_quelle(db, anlage_id: int) -> dict[str, date]:
    """O-6 (Stufe C4): je Quelle der erste Tag, an dem die Mitschrift an dieser Anlage einen Stand trägt («seit …» an der
    Zeile des Quellen-Vergleichs). Die Mitschrift fällt nach 400 Tagen — gemeint ist der älteste Stand, der noch steht."""
    rows = await db.execute(select(PrognoseStand.quelle, func.min(PrognoseStand.stand_tag)).where(
        PrognoseStand.anlage_id == anlage_id).group_by(PrognoseStand.quelle))
    return {q: d for q, d in rows.all() if d is not None}


async def aufraeumen(db, heute: Optional[date] = None) -> int:
    """Stände mit ``stand_tag`` älter als 400 Tage löschen (der Tag genau 400 Tage zurück bleibt)."""
    grenze = (heute or date.today()) - timedelta(days=AUFBEWAHRUNG_TAGE)
    r = await db.execute(delete(PrognoseStand).where(PrognoseStand.stand_tag < grenze))
    return r.rowcount or 0


async def aufraeumen_lauf() -> int:
    """Aus dem Job «API-Cache Cleanup» (F-11): aufräumen, nur eine Log-Zeile — kein Eintrag im Aktivitäts-Protokoll."""
    from backend.core.database import get_session

    async with get_session() as db:
        n = await aufraeumen(db)
    if n > 0:
        logger.info("Prognose-Mitschrift: %s Stände älter als %s Tage gelöscht", n, AUFBEWAHRUNG_TAGE)
    return n


async def _fehler_melden(sitzungen, details: str, anlage_id: Optional[int] = None) -> None:
    """Ein Fehler des Schreibers — im Aktivitäts-Protokoll höchstens einmal je Tag (Kategorie ``scheduler``, nur Text)."""
    from backend.models.activity_log import ActivityLog
    from backend.services.activity_service import log_activity

    try:
        async with sitzungen() as db:
            schon = (await db.execute(select(ActivityLog.id).where(
                ActivityLog.kategorie == "scheduler", ActivityLog.aktion == AKTION_FEHLER,
                ActivityLog.timestamp >= datetime.combine(date.today(), time.min)).limit(1))).first()
            if schon is None:
                await log_activity(kategorie="scheduler", aktion=AKTION_FEHLER, erfolg=False, details=details,
                                   anlage_id=anlage_id, db=db)
    except Exception as e:  # noqa: BLE001 — das Melden darf den Schreiber nicht stören
        logger.warning("Prognose-Mitschrift: Fehler nicht protokolliert: %s: %s", type(e).__name__, e)


async def _anlage_lauf(sitzungen, aid: int, stand_tag: date, stunde: int) -> int:
    """Eine Anlage: lesen in einer Sitzung ohne Schreibvorgang, schreiben in einer eigenen kurzen Sitzung."""
    from backend.models.anlage import Anlage

    async with sitzungen() as db:
        anlage = await db.get(Anlage, aid)
        staende = await sammeln(db, anlage, stand_tag) if await schreibt_mitschrift(db, anlage) else []
        await db.rollback()
    if not staende:
        return 0
    async with sitzungen() as db:
        return await schreiben(db, aid, stand_tag, stunde, staende)


async def schreiber_lauf(zeitpunkt: datetime, *, sitzungen=None) -> dict:
    """Ein Schreiber-Lauf für die Stunde ``zeitpunkt`` (volle Stunde des Anstoßes): einmal warten, dann je Anlage mit
    Koordinaten sammeln und schreiben. Liegt die Uhr nach der Wartezeit nicht mehr in dieser Stunde, schreibt er nichts.
    Ein Fehler einer Anlage bleibt bei ihr. Returns ``{anlage_id: neue Zeilen | "fehler:<Art>"}``."""
    from backend.core.database import get_session
    from backend.models.anlage import Anlage

    sitzungen = sitzungen or get_session
    await asyncio.sleep(random.uniform(*WARTE_SPANNE_S))
    jetzt = datetime.now()
    if jetzt.replace(minute=0, second=0, microsecond=0) != zeitpunkt:
        logger.warning("Prognose-Mitschrift: Stand %s entfällt — die Uhr steht nach der Wartezeit bei %s",
                       zeitpunkt.isoformat(), jetzt.isoformat(timespec="seconds"))
        return {}
    async with sitzungen() as db:
        ids = (await db.execute(select(Anlage.id).where(
            Anlage.latitude.isnot(None), Anlage.longitude.isnot(None)).order_by(Anlage.id))).scalars().all()
    erg: dict = {}
    for aid in ids:
        try:
            erg[aid] = await _anlage_lauf(sitzungen, aid, zeitpunkt.date(), zeitpunkt.hour)
        except Exception as e:  # noqa: BLE001 — eine Anlage darf die übrigen nicht aufhalten
            logger.warning("Prognose-Mitschrift Anlage %s fehlgeschlagen: %s: %s", aid, type(e).__name__, e)
            await _fehler_melden(sitzungen, f"{type(e).__name__}: {e}", aid)
            erg[aid] = f"fehler:{type(e).__name__}"
    return erg


#: Die laufende Schreiber-Aufgabe (Referenz gehalten, damit sie nicht eingesammelt wird; höchstens eine).
_ANSTOSS: Optional[asyncio.Task] = None


async def _anstoss_lauf(zeitpunkt: datetime) -> None:
    try:
        await schreiber_lauf(zeitpunkt)
    except Exception as e:  # noqa: BLE001 — eine Hintergrund-Aufgabe darf den Prozess nicht stören
        from backend.core.database import get_session

        logger.warning("Prognose-Mitschrift (Anstoß Stundenlauf) fehlgeschlagen: %s: %s", type(e).__name__, e)
        await _fehler_melden(get_session, f"{type(e).__name__}: {e}")


def _anstoss_ende(aufgabe: asyncio.Task) -> None:
    """Fehler der angestoßenen Aufgabe protokollieren (der Lauf fängt seine eigenen; das hier fängt den Rest)."""
    if not aufgabe.cancelled() and aufgabe.exception() is not None:
        e = aufgabe.exception()
        logger.warning("Prognose-Mitschrift nach dem Stundenlauf fehlgeschlagen: %s: %s", type(e).__name__, e)


def staende_anstossen(zeitpunkt: datetime) -> Optional[asyncio.Task]:
    """Vom Stundenlauf NACH seiner Sitzung gerufen (``zeitpunkt`` = die eben geschriebene volle Stunde): den Schreiber als
    eigene Aufgabe anstoßen, nicht abwarten — weder Dauer noch Fehler erreichen den Stundenlauf.

    Returns die Aufgabe (Proben warten darauf) oder ``None``, wenn die vorige noch läuft."""
    global _ANSTOSS
    if _ANSTOSS is not None and not _ANSTOSS.done():
        return None
    _ANSTOSS = asyncio.get_running_loop().create_task(_anstoss_lauf(zeitpunkt.replace(minute=0, second=0, microsecond=0)))
    _ANSTOSS.add_done_callback(_anstoss_ende)
    return _ANSTOSS
