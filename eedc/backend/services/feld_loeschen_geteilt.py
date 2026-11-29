"""Löschen trifft genau dieses Feld — auch an Tagen, an denen eedc für das Gerät nur EINEN gemeinsamen Tageswert führt
(«Ein Sensor je Feld», Abschnitt 2r, H53 = A, Entscheid des Masters 26.11.2026).

**Lage.** An Tageszeilen-Tagen trägt ``komponenten_kwh[<gerät>_<id>]`` eine einzige Zahl aus mehreren Feldern des Geräts
(Speicher Ladung und Entladung, Wärmepumpe Heizen und Warmwasser, E-Auto Heimladung, Sonstiges Alt- und Neuname —
``verwerfen_vor_quellbeginn.BestandZiele.geteilt``). Löscht der Anwender die Werte von Feld A («Daten vor der Änderung
löschen», «Werte löschen» des Befunds, beide Werkbank-Formen über ``feld_loeschen.loesche_vor``), bleibt dieser Eintrag
stehen — er ist nicht trennbar (Abschnitt 2p/2q). An Kanal-Tagen nimmt der Lauf den Anteil von A schon heraus.

**Regel.** Die Tage im gelöschten Zeitraum mit einem solchen gemeinsamen Tageswert bildet der Lauf nach dem Löschen neu —
über denselben Tagesweg wie «Tag neu aggregieren» (``repair_orchestrator._reparatur_aggregat`` ohne Abruf, Wetter und Preise
wie vorher, ``korrektur_lauf._tag_vorher``/``_wetter_und_preis_wie_vorher``), zuerst als **Probe ohne Schreiben**. Übernommen
wird der Tag nur, wenn

* (a) das Gerät danach einen Wert hat (das andere Feld ist aus Home Assistant oder aus Gespeichertem herleitbar; ein
  Neu-Aufbau, der den Tag stehen lässt, gibt keinen), **und**
* (b) jeder andere Wert des Tages dabei gleich bleibt — andere Geräte und die Basisfelder, in der Tageszeile
  (``komponenten_kwh`` ohne die Schlüssel des Geräts, ``komponenten_starts`` anderer Geräte) und in den Stundenzeilen
  (``pv_kw``, ``einspeisung_kw``, ``netzbezug_kw``, ``komponenten`` ohne die Schlüssel des Geräts). Gleich heißt gleich auf
  die Genauigkeit, in der die Werte gespeichert sind (Teil 2s, H60 = B: ``_gleich``, nicht die Drift-Schwelle des Vergleichs
  mit Home Assistant).
  Nicht verglichen wird, was eedc aus den Gerätewerten rechnet (``haushalt``) — es folgt dem Gerät.

Sonst wird die Probe verworfen und der Tag bleibt, wie er war: die Entscheidung des Anwenders trifft nur dieses Feld.

**Zustand** im Lauf (``korrektur_lauf``, Feld ``geteilt``): ``{tage, erledigt, geraet, geteilt, inv_id, namen, label, neu,
ohne_wert, andere}`` — fortgeschrieben nach jedem Tag, ein Neustart setzt beim nächsten Tag fort. Die Fortschritts-Route
nennt das Ergebnis in Sätzen (``ergebnis_saetze``), das Protokoll ebenso.

Schwesterdateien: ``services/feld_loeschen.py`` (Baustein), ``services/verwerfen_vor_quellbeginn.py`` (Ziele, Vorschau-Satz),
``services/zuordnung_wechsel/korrektur_lauf.py`` (Lauf).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

NEU, OHNE_WERT, ANDERE = "neu", "ohne_wert", "andere"
#: Basisfelder der Stundenzeile, die gleich bleiben müssen (b).
STUNDE_BASIS = ("pv_kw", "einspeisung_kw", "netzbezug_kw")
#: Was eedc aus den Gerätewerten rechnet — folgt dem Gerät, gehört nicht zu (b).
AUS_DEM_GERAET = frozenset({"haushalt"})


# ── Welche Tage ─────────────────────────────────────────────────────────────


async def geteilte_tage(db: AsyncSession, anlage_id: int, ziele, bis_tag: date) -> list[date]:
    """Die Tageszeilen-Tage bis ``bis_tag`` (alle Monate), die einen gemeinsamen Tageswert des Felds tragen
    (``ziele.geteilt``) — dieselbe Auswahl wie ``verwerfen_vor_quellbeginn.zaehle_bestand`` (``geteilt_tage``)."""
    from backend.services import verwerfen_vor_quellbeginn as vq

    if not ziele.geteilt:
        return []
    return sorted({row.datum for row in await vq._tz_zeilen(db, anlage_id, bis_tag, vq.BestandZiele(tz_keys=ziele.geteilt))})


async def auftrag(db: AsyncSession, anlage, key: str, ziele, bis_tag: date, ohne: set[date]) -> Optional[dict[str, Any]]:
    """Der Auftrag an den Lauf (``Geloescht.geteilt``): die gemeinsamen Tage, die der Lauf nicht ohnehin neu bildet (``ohne``),
    die Schlüssel des Geräts und die Namen der anderen Felder. ``None``, wenn es keinen solchen Tag gibt."""
    from backend.services import verwerfen_vor_quellbeginn as vq

    tage = [d for d in await geteilte_tage(db, anlage.id, ziele, bis_tag) if d not in ohne]
    if not tage:
        return None
    invs = await vq._investitionen(db, anlage.id)
    return {"tage": [d.isoformat() for d in tage], "erledigt": 0, "geteilt": sorted(ziele.geteilt),
            "geraet": sorted(set(ziele.geteilt) | set(ziele.tz_keys)), "inv_id": ziele.inv_id,
            "namen": [vq.feld_label(k, invs) for k in ziele.mitbetroffen], "label": vq.feld_label(key, invs),
            NEU: [], OHNE_WERT: [], ANDERE: []}


# ── Probe: neu bilden, prüfen, übernehmen oder verwerfen ────────────────────


async def _abzug(db: AsyncSession, anlage_id: int, tag: date) -> tuple[dict, dict, dict]:
    """Was der Tag zeigt, als Kopie — über die Lesestellen der Sichten (Wächter S5-R6): die Tageskomponenten
    (``kanal_stunden.komponenten_der_tage``), die Zähler je Gerät (``komponenten_starts``) und je Stunde die Basisfelder und
    ``komponenten`` (``kanal_stunden.stunden_der_tage``)."""
    from backend.services.energie_profil.kanal_stunden import komponenten_der_tage, stunden_der_tage
    from backend.services.kanal import merken

    merken.invalidiere(anlage_id)
    komp = dict((await komponenten_der_tage(db, anlage_id, tag, tag)).get(tag) or {})
    stunden = {}
    for z in await stunden_der_tage(db, anlage_id, tag, tag):
        stunden[z.stunde] = ({c: getattr(z, c, None) for c in STUNDE_BASIS}, dict(getattr(z, "komponenten", None) or {}))
    return komp, await _starts(db, anlage_id, tag), stunden


async def _starts(db: AsyncSession, anlage_id: int, tag: date) -> dict:
    """``komponenten_starts`` der Tageszeile (Zähler je Gerät, keine Menge) als Kopie."""
    from backend.models.tages_energie_profil import TagesZusammenfassung

    starts = (await db.execute(select(TagesZusammenfassung.komponenten_starts).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == tag))).scalar_one_or_none()
    return {k: dict(v) for k, v in (starts or {}).items() if isinstance(v, dict)}


#: Teil 2s (H60 = B): höchstens so viele Nachkommastellen zählen beim Vergleich — ungerundet gespeicherte Werte (Stunden-
#: komponenten, Kanal-Tage) gelten auf 1e-6 kWh gleich, wie der Rücksprung-Vergleich (``ha_rueckgang.TOLERANZ_KWH``).
STELLEN_HOECHSTENS = 6


def _stellen(x: float) -> int:
    """Die Nachkommastellen, in denen ein Wert gespeichert ist (letzte von 0 verschiedene Stelle, höchstens
    ``STELLEN_HOECHSTENS``)."""
    from decimal import Decimal

    e = Decimal(repr(float(x))).normalize().as_tuple().exponent
    return min(max(-int(e), 0), STELLEN_HOECHSTENS)


def _gleich(a: Any, b: Any) -> bool:
    """Gleich auf die Genauigkeit, in der die Werte gespeichert sind (Teil 2s, H60 = B): beide leer, oder auf die feinere
    gespeicherte Stelle der beiden gerundet gleich (Tageszeile ``komponenten_kwh`` zwei, Stunden-Basis drei Stellen)."""
    if a is None or b is None:
        return a is None and b is None
    n = max(_stellen(a), _stellen(b))
    return round(float(a), n) == round(float(b), n)


def _je_schluessel_gleich(vor: dict, nach: dict, aus: frozenset) -> bool:
    return all(_gleich(vor.get(k), nach.get(k)) for k in set(vor) | set(nach) if k not in aus)


def _andere_gleich(vor: tuple, nach: tuple, geraet: frozenset, inv_id: Optional[int]) -> bool:
    """(b): jeder Wert anderer Geräte und der Basisfelder in Tages- und Stundenzeilen bleibt gleich."""
    aus = geraet | AUS_DEM_GERAET
    if not _je_schluessel_gleich(vor[0], nach[0], aus):
        return False
    eigen = str(inv_id)
    for feld in set(vor[1]) | set(nach[1]):
        a = {k: v for k, v in (vor[1].get(feld) or {}).items() if k != eigen}
        b = {k: v for k, v in (nach[1].get(feld) or {}).items() if k != eigen}
        if not _je_schluessel_gleich(a, b, frozenset()):
            return False
    for h in set(vor[2]) | set(nach[2]):
        (bv, kv), (bn, kn) = vor[2].get(h, ({}, {})), nach[2].get(h, ({}, {}))
        if not (_je_schluessel_gleich(bv, bn, frozenset()) and _je_schluessel_gleich(kv, kn, aus)):
            return False
    return True


def urteil(vor: tuple, nach: tuple, gebildet: bool, a: dict) -> str:
    """Die Regel: ``NEU`` nur mit (a) und (b); sonst ``OHNE_WERT`` (a) bzw. ``ANDERE`` (b)."""
    if not gebildet or any(nach[0].get(k) is None for k in a["geteilt"]):
        return OHNE_WERT
    if not _andere_gleich(vor, nach, frozenset(a["geraet"]), a.get("inv_id")):
        return ANDERE
    return NEU


async def tag_bilden(sitzungen, anlage_id: int, tag: date, a: dict) -> str:
    """Einen gemeinsamen Tag als Probe neu bilden und nur nach der Regel übernehmen (``urteil``); sonst zurückrollen."""
    from backend.models.anlage import Anlage
    from backend.services.energie_profil._helpers import ohne_abruf
    from backend.services.kanal import merken
    from backend.services.repair_orchestrator import _reparatur_aggregat
    from backend.services.zuordnung_wechsel import korrektur_lauf as kl

    async with sitzungen() as db:
        anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
        if anlage is None:
            raise LookupError(f"Anlage {anlage_id} gibt es nicht mehr")
        vor = await _abzug(db, anlage_id, tag)
        tz_alt, std_alt = await kl._tag_vorher(db, anlage_id, tag)
        boerse = {h: w["boersenpreis_cent"] for h, w in std_alt.items() if w.get("boersenpreis_cent") is not None}
        with ohne_abruf({tag: boerse}):
            neu, quelle = await _reparatur_aggregat(anlage, tag, db)
        await db.flush()
        if neu is not None:
            await kl._wetter_und_preis_wie_vorher(db, anlage, tag, tz_alt, std_alt)
            await db.flush()
        gebildet = neu is not None and not str(quelle).startswith("unveraendert")
        ergebnis = urteil(vor, await _abzug(db, anlage_id, tag), gebildet, a)
        if ergebnis == NEU:
            await db.commit()
        else:
            await db.rollback()
    merken.invalidiere(anlage_id)
    return ergebnis


async def bilden(sitzungen, lauf: str, z: dict) -> dict:
    """Im Lauf nach den übrigen Tagen: je gemeinsamen Tag ``tag_bilden``, fortgeschrieben nach jedem Tag; am Ende eine Zeile
    im Protokoll mit dem Ergebnis."""
    from backend.services.zuordnung_wechsel import korrektur_lauf as kl

    a = z.get("geteilt")
    if not isinstance(a, dict) or int(a.get("erledigt") or 0) >= len(a.get("tage") or []):
        return z
    tage = [date.fromisoformat(t) for t in a["tage"]]
    for i in range(int(a.get("erledigt") or 0), len(tage)):
        fehler = list(z.get("fehler") or [])
        try:
            ergebnis = await tag_bilden(sitzungen, int(z["anlage_id"]), tage[i], a)
            a = {**a, ergebnis: [*a.get(ergebnis, []), tage[i].isoformat()]}
        except Exception as e:  # noqa: BLE001 — ein Tag hält die übrigen nicht auf; der Grund steht im Zustand
            logger.warning("Lauf %s: gemeinsamer Tag %s nicht geprüft: %s: %s", lauf, tage[i], type(e).__name__, e)
            fehler.append({"tag": tage[i].isoformat(), "grund": f"{type(e).__name__}: {e}"})
        a = {**a, "erledigt": i + 1}
        z = await kl._schreibe(sitzungen, lauf, geteilt=a, fehler=fehler)
    await _protokoll(sitzungen, int(z["anlage_id"]), a)
    return z


async def _protokoll(sitzungen, anlage_id: int, a: dict) -> None:
    from backend.services.activity_service import log_activity

    saetze = _saetze(a)
    if not saetze:
        return
    async with sitzungen() as db:
        await log_activity(kategorie="sensor_mapping", aktion=f"Gemeinsame Tageswerte neu gebildet: {a.get('label') or ''}",
                           erfolg=True, details=" ".join(saetze), anlage_id=anlage_id, db=db)
        await db.commit()


# ── Sätze (Ergebnis) ────────────────────────────────────────────────────────

SATZ_NEU = ("An {tage} ({spanne}) hat eedc den gemeinsamen Tageswert des Geräts neu gebildet — dort zählt jetzt nur noch "
            "{andere}.")
SATZ_OHNE_WERT = ("An {tage} ({spanne}) bleibt der gemeinsame Tageswert stehen, wie er war: {andere} hätte dort danach keinen "
                  "Wert, weder aus Home Assistant noch aus den gespeicherten Zählerständen.")
SATZ_ANDERE = ("An {tage} ({spanne}) bleibt der gemeinsame Tageswert stehen, wie er war: beim Neubilden hätten sich dort "
               "andere Werte des Tages geändert.")


def _saetze(a: dict) -> list[str]:
    from backend.services.verwerfen_vor_quellbeginn import _anzahl, _spanne

    andere = ", ".join(f"«{n}»" for n in a.get("namen") or []) or "das andere Feld des Geräts"
    out = []
    for teil, satz in ((NEU, SATZ_NEU), (OHNE_WERT, SATZ_OHNE_WERT), (ANDERE, SATZ_ANDERE)):
        tage = sorted(date.fromisoformat(t) for t in a.get(teil) or [])
        if tage:
            out.append(satz.format(tage=_anzahl(len(tage), "Tag", "Tagen"), spanne=_spanne(tage), andere=andere))
    return out


def ergebnis_saetze(z: Optional[dict]) -> list[str]:
    """Das Ergebnis für die Fortschritts-Route: erst, wenn alle gemeinsamen Tage geprüft sind."""
    a = (z or {}).get("geteilt")
    if not isinstance(a, dict) or int(a.get("erledigt") or 0) < len(a.get("tage") or []):
        return []
    return _saetze(a)


__all__ = ["ANDERE", "NEU", "OHNE_WERT", "auftrag", "bilden", "ergebnis_saetze", "geteilte_tage", "tag_bilden", "urteil"]
