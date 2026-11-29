"""«Ein Sensor je Feld», Nachtrag N7 (Entscheid Master H81 = Weg (A), 28.11.2026) — **die erste Zuordnung eines Felds** bildet die
vorhandenen Tage ab dem Beginn der Statistik des Sensors neu.

**Anlass (gemessen N6, Prüfwelt n624 F03):** der Anlagenzähler wird am 03.07. über die Feld-Route zum ersten Mal zugeordnet, seine
Statistik in Home Assistant beginnt vor dem 01.07. Ohne eigene Werte des Felds wird weder gefragt noch verzeichnet (Bauplan
Sensorwechsel §8 Nr. 17: nichts zu schützen) — und es lief kein Lauf: die Tage 01./02.07. blieben ohne den Zähler (3,0 je Tag),
*Cockpit → Monat* 27,0 statt 63. Die Regel «je Feld gilt der zugeordnete Sensor ab dem ersten Wert seiner Statistik» galt nur
für die Tage ab der Zuordnung.

**Regel:** eine Zuordnung eines Home-Assistant-Sensors an ein Feld **ohne eigene Werte** (die erste Zuordnung, oder eine Quelle,
die nie Werte geliefert hat) behandelt eedc wie die Übernahme ohne Werte davor (Einzug, ``einzug.py``): die **vorhandenen**
abgeschlossenen Tage ab dem Tag der ersten Stunde seiner Statistik (T1, ``ha_statistik_rand.erste_zeile``) werden im
Hintergrund neu gebildet. Es ist derselbe Lauf wie bei einem neuen Gerät mit Beginn in der Vergangenheit (Nachtrag N2,
``kanal/umgelegte_tage.py``, Art ``umgelegte_tage``): angelegt in der Transaktion der Zuordnung (``verzeichnen.verzeichne`` —
durch sie laufen Feld-Route, Energie-Vorschläge und Preset; das Gateway setzt nur MQTT), ausgeführt vom Stundenlauf bzw. nach
dem Start, wenn die Kanäle der Anlage gefüllt sind; jeder Tag über ``korrektur_lauf._ein_tag``.

* **Keine neuen Tage:** nur Tage, für die eedc schon eine Tageszeile führt — eine Neueinrichtung (keine Tage) legt keinen Lauf
  an, und die Geschichte vor dem ersten Tag von eedc wird nicht still gefüllt.
* **Behaltene Werte eines anderen Felds:** ein solcher Tag bleibt stehen (``snapshot/eingefroren``, ``TagBleibtEingefroren``) und
  steht im Befund «… wird nicht neu gebildet» (Vermerk ``gehaltene_tage``).
* **MQTT** bleibt wie bisher (kein Statistikbeginn); Standalone ohne Home Assistant: kein T1, kein Tag.
* **Die Spur** wie beim Einzug ohne Werte davor (Nachtrag N6, P1, ``uebernahme.py``): der Lauf trägt je Feld T1, Sensor, Zeitpunkt
  und Zahl der Tage in ``fuellen["erste"]``; hat der Kanal des Felds schon die Marke des Sensors, steht sie auch dort
  (``uebernahme.SCHLUESSEL``). Der Daten-Checker nennt das Feld damit unter «Quelle gewechselt» (ohne behaltene Werte) und prüft
  gespeicherte Monatswerte ab T1 (``monatswert_ueberholt``).

Keine neue Frage im Dialog: der Dialog «Sensor übernehmen?» erscheint für ein Feld ohne eigene Werte nicht (Handbuch
Einstellungen §7.7), die Prüf-Route bleibt unverändert.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import Any, Iterable, Optional

from sqlalchemy import and_, distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

#: Schlüssel der Felder einer ersten Zuordnung im Nachlauf des Laufs ``umgelegte_tage`` (``fuellen``).
SCHLUESSEL = "erste"


def felder(geaendert: Iterable[Any]) -> list[dict[str, str]]:
    """Aus ``quelle.aenderungen``: die Felder ohne eigene Werte, denen jetzt ein Home-Assistant-Sensor zugeordnet ist."""
    from backend.services.zuordnung_wechsel.quelle import ART_HA

    return [{"key": a.sensor_key, "sensor": a.nachher["entity_id"]} for a in geaendert
            if not a.eigene_werte and isinstance(a.nachher, dict) and a.nachher.get("art") == ART_HA
            and a.nachher.get("entity_id")]


async def hat_tage(db: AsyncSession, anlage_id: int) -> bool:
    """Führt eedc für die Anlage schon Tage? Ohne (Neueinrichtung) entsteht kein Lauf."""
    from backend.models.tages_energie_profil import TagesZusammenfassung

    return (await db.execute(select(TagesZusammenfassung.id).where(
        TagesZusammenfassung.anlage_id == anlage_id).limit(1))).first() is not None


def vereinigen(alt: Optional[list], neu: list[dict]) -> list[dict]:
    """Die Felder eines wartenden Laufs um neue ergänzen (je Feld der jüngste Sensor)."""
    je = {e["key"]: e for e in (alt or []) if isinstance(e, dict) and e.get("key")}
    je.update({e["key"]: e for e in neu})
    return list(je.values())


def _dienst(ha_svc):
    if ha_svc is not None:
        return ha_svc if ha_svc.is_available else None
    from backend.services.ha_statistics_service import get_ha_statistics_service

    svc = get_ha_statistics_service()
    return svc if svc.is_available else None


async def _tage_ab(db: AsyncSession, anlage_id: int, ab: date, jetzt: int) -> list[date]:
    """Die vorhandenen, abgeschlossenen Tage der Anlage ab ``ab``."""
    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.kanal import merken

    tage = (await db.execute(select(distinct(TagesZusammenfassung.datum)).where(and_(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum >= ab)))).scalars().all()
    return sorted(d for d in tage if merken.abgeschlossen(d, jetzt))


async def tage(db: AsyncSession, anlage_id: int, erste: Optional[list], *, ha_svc=None,
               jetzt: Optional[int] = None) -> tuple[list[date], list[dict]]:
    """Je Feld der ersten Zuordnung, dessen wirksame Quelle noch dieser Sensor ist: T1 aus Home Assistant und die vorhandenen
    Tage ab dem Tag von T1. Returns ``(Tage, Spuren)`` — ohne Home Assistant oder ohne Statistik des Sensors nichts."""
    from backend.models.anlage import Anlage
    from backend.services.ha_statistik_rand import erste_zeile
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

    felder_ = [e for e in (erste or []) if isinstance(e, dict) and e.get("key") and e.get("sensor")]
    svc = _dienst(ha_svc) if felder_ else None
    if svc is None:
        return [], []
    jetzt = uhr() if jetzt is None else int(jetzt)
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
    wirksam = await lade_wirksame_quellen(db, anlage)
    alle: set[date] = set()
    spuren: list[dict] = []
    for e in felder_:
        q = wirksam.get(e["key"]) or {}
        if q.get("art") != ART_HA or q.get("entity_id") != e["sensor"]:
            continue                      # inzwischen anders zugeordnet: die spätere Zuordnung entscheidet selbst
        erste_ = await asyncio.to_thread(erste_zeile, svc, e["sensor"], float(jetzt))
        if erste_ is None:
            continue                      # Home Assistant führt noch keine Statistik: der Sensor gilt ab seiner ersten Stunde
        t1 = int(round(erste_["start_ts"]))
        ds = await _tage_ab(db, anlage_id, datetime.fromtimestamp(t1).date(), jetzt)
        alle.update(ds)
        spuren.append({"key": e["key"], "sensor": e["sensor"], "t1": t1, "tage": len(ds),
                       "eingetragen": datetime.fromtimestamp(jetzt).isoformat(timespec="minutes")})
    return sorted(alle), spuren


async def spuren_in_die_marke(db: AsyncSession, anlage_id: int, spuren: list[dict]) -> int:
    """Die Spur in die Marke des Kanals (wie ``einzug._schreibe``), wenn der Kanal die Marke seines Sensors schon trägt und
    noch keine Spur eines Einzugs. Returns: Zahl der geschriebenen Spuren (Commit macht der Aufrufer)."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.kanal import Kanal, KanalNachfuellung
    from backend.services.zuordnung_wechsel.uebernahme import SCHLUESSEL as SPUR, spur

    n = 0
    for s in spuren:
        m = (await db.execute(select(KanalNachfuellung).join(Kanal, Kanal.id == KanalNachfuellung.kanal_id).where(and_(
            Kanal.anlage_id == anlage_id, Kanal.key == s["key"], KanalNachfuellung.statistic_id == s["sensor"])))).scalar_one_or_none()
        if m is None or SPUR in (m.ergebnis or {}):
            continue
        m.ergebnis = {**(m.ergebnis or {}), **spur(s["t1"], s["sensor"], datetime.fromisoformat(s["eingetragen"]),
                                                     s["tage"], False)}
        flag_modified(m, "ergebnis")
        n += 1
    return n


def spuren_aus_lauf(z: dict) -> list[dict]:
    """Die Spuren eines fertigen Laufs (``uebernahme.uebernahmen``, solange der Lauf aufbewahrt ist)."""
    f = z.get("fuellen") if isinstance(z.get("fuellen"), dict) else {}
    return [s for s in (f.get(SCHLUESSEL) or []) if isinstance(s, dict) and s.get("t1") is not None and s.get("key")]


__all__ = ["SCHLUESSEL", "felder", "hat_tage", "spuren_aus_lauf", "spuren_in_die_marke", "tage", "vereinigen"]
