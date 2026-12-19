"""Einen umgelegten Kanal-Tag aus den gespeicherten Stundenwerten bilden (Ein Sensor je Feld, Nachtrag N4, Entscheid Master
H69 = Weg (b), 27.11.2026).

**Anlass (gemessen N3, Lab-Kopie Anl. 6):** der 01.11., 17.11. und 18.11. wurden als Kanal-Tage geschrieben — ihre Tageszeile
trägt die Mengen der Gruppen mit Wahl ``kanal`` nicht (``energie_profil/mengen_weiche.py``), die Sichten lasen sie aus den
Kanälen. Seit ein Modul mit Anschaffung in der Vergangenheit angelegt ist (sein Feld trägt vor dem 18.11. 22:00 keine Zeile),
haben die Tage Wahl ``bestand`` und zeigen in jedem Feld «—». Home Assistant hat für sie nicht für jeden Sensor Statistik
(der Lauf ``_reparatur_aggregat`` endet mit ``keine_daten``).

**Regel (H69 = Weg (b)):** ein Tag, der als Kanal-Tag geschrieben wurde und durch eine spätere Änderung seine Wahl verliert,
behält, was er vorher zeigte. Der Lauf «umgelegte Tage» (``umgelegte_tage.py``) schreibt — wenn der vorhandene Weg über Home
Assistant den Tag nicht bilden kann — für **genau diesen Tag** die Mengen in Tages- und Stundenzeile, je Feld aus den bei eedc
gespeicherten Stundenwerten, über dieselben Leser, über die der Kanal-Tag gelesen wurde:

* **Welche Gruppen:** die Gruppen, die die Tageszeile als «aus den Kanälen» nennt (``gruppen`` der Herkunft) und die heute nicht
  mehr Wahl ``kanal`` haben. Die übrigen bleiben, wie sie sind (sie kommen weiter aus den Kanälen).
* **Das Feld, das den Tag umgelegt hat** (je Gruppe die Felder, deren Kanal den Tag nicht deckt, weil er dort keine Zeile hat
  oder erst im Tag beginnt — ``keine_zeile``/``beginnt_nach_von``): es zählt, was für es gespeichert ist — ab seinem ersten
  gespeicherten Stand, davor nichts (``lesen.ab_erstem_stand``, dieselbe Lesart wie der erste Stand einer MQTT-Quelle). Deckt
  ein Feld den Tag aus einem anderen Grund nicht (endet vor dem Tagesende, Spanne), wird der Tag nicht gebildet.
* **Die Form:** ein Bestandstag wie jeder andere, den ``aggregate_day`` schreibt — die Stundenzeile Slot ``s`` = Stunde
  ``[s-1, s)`` (Slot 0 = Vortag 23–24 Uhr, ``slot_konvention.bestandszeile_fuer_stundenbeginn``), die Tageszeile im
  Rückwärts-Fenster ``[Vortag 23:00, Tag 23:00)`` mit Regelmarke. So trägt über jede Naht jede Stunde genau einmal
  (``tagesnaht.py``), und der Weg über Home Assistant ergäbe aus denselben Stunden dieselben Zahlen. Die Stunden der Gruppe
  aus ``stunden_adapter.stunden_aus_kanaelen`` (die Felder der Stundenzeile, wie ``/stunden`` sie am Kanal-Tag zeigte), die
  Bilanz-Schlüssel der Tageszeile aus der Komposition über das Fenster (``bilanz_leser.zeitraum_bilanz``, wie die Naht ihre
  Randstunde), die Geräte-Schlüssel als Σ der Stunden, Überschuss/Defizit als Σ der Stunden.
* **Herkunft:** ``boundary_range.TZ_QUELLE_GESPEICHERT`` (die Gruppen, die weiter aus den Kanälen kommen, im Eintrag) — der
  Tag ist danach kein umgelegter Kanal-Tag mehr; «Tag neu aggregieren» schlägt ihn (dieselbe Klasse wie der Kanal-Tag).

Kein anderer Tag wird angefasst; die Tageswahl (``bilanz_leser.kanal_tage``, ``quellenwahl``) bleibt. Was der Lauf liest,
merkt kein Speicher (``merken.je_tag``, Ausnahme gesetzt), und es liest in einer eigenen Sitzung.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.orm.attributes import flag_modified

#: Writer der Herkunft.
WRITER = "energieprofil:umgelegte_tage"


@dataclass(frozen=True)
class Gebildet:
    """Ein aus den gespeicherten Stundenwerten gebildeter Tag: die Gruppen und die Felder (Kanal-Schlüssel), die ab ihrem
    ersten gespeicherten Stand zählen."""

    gruppen: tuple[str, ...]
    felder: tuple[str, ...]


class NichtAusGespeichertem(RuntimeError):
    """Der Tag lässt sich nicht aus den gespeicherten Stundenwerten bilden — ``felder``: die Kanal-Schlüssel, die ihn nicht
    decken (für den Anwender-Satz)."""

    def __init__(self, felder: tuple[str, ...]):
        super().__init__(felder)
        self.felder = felder


def _ts(tag: date, stunde: int) -> int:
    from datetime import time

    return int(round(datetime.combine(tag, time(stunde)).timestamp()))


async def _verlorene(db, anlage_id: int, tag: date, gruppen: frozenset, jetzt: int) -> tuple[list[str], dict[str, str]]:
    """Die Gruppen der Kanal-Tag-Zeile, die heute nicht mehr Wahl ``kanal`` haben, und je nicht deckendem Feld der Grund."""
    from backend.services.kanal.quellenwahl import QUELLE_KANAL
    from backend.services.kanal.stunden_leser import GRUPPEN, _kanal_stundentag

    t = await _kanal_stundentag(db, anlage_id, tag, jetzt)
    verloren = [g for g in GRUPPEN if g in gruppen and (t.wahlen.get(g) is None or t.wahlen[g].quelle != QUELLE_KANAL)]
    gruende = {k: grund for g in verloren if t.wahlen.get(g) is not None
               for k, grund in (t.wahlen[g].gruende or {}).items()}
    return verloren, gruende


def _nur(t, gruppen) -> Any:
    from backend.services.kanal.stunden_leser import GRUPPE_BILANZ

    return dataclasses.replace(t, gruppen={g: gs for g, gs in t.gruppen.items() if g in gruppen},
                               bilanz=t.bilanz if GRUPPE_BILANZ in gruppen else None)


def _slots(tag: date, tage, gruppen) -> dict[int, Any]:
    """Die Adapter-Zeilen der Gruppen ``gruppen``, die in den Stundenzeilen des Bestandstags ``tag`` stehen (Slot → Zeile)."""
    from backend.core.berechnungen.slot_konvention import bestandszeile_fuer_stundenbeginn
    from backend.services.kanal.stunden_adapter import stunden_aus_kanaelen

    out: dict[int, Any] = {}
    for t in tage:
        for z in stunden_aus_kanaelen(_nur(t, gruppen)).zeilen:
            d, s = bestandszeile_fuer_stundenbeginn(t.datum, z.stunde)
            if d == tag:
                out[s] = z
    return out


async def _lesen(sitzungen, anlage_id: int, tag: date, verloren: list[str], ausnahme, jetzt: int):
    """Unter der Ausnahme ``ab_erstem_stand`` in einer eigenen Sitzung: die Kanal-Stundentage von Vortag und Tag und die
    Bilanz über das Rückwärts-Fenster. ``None``, wenn eine verlorene Gruppe den Tag auch so nicht deckt."""
    from backend.services.kanal.bilanz_leser import zeitraum_bilanz
    from backend.services.kanal.lesen import ab_erstem_stand
    from backend.services.kanal.quellenwahl import QUELLE_KANAL
    from backend.services.kanal.stunden_leser import GRUPPE_BILANZ, _kanal_stundentag

    async with sitzungen() as db:
        with ab_erstem_stand(ausnahme):
            heute = await _kanal_stundentag(db, anlage_id, tag, jetzt)
            if any(heute.wahlen.get(g) is not None and heute.wahlen[g].quelle != QUELLE_KANAL for g in verloren):
                return None
            vortag = await _kanal_stundentag(db, anlage_id, tag - timedelta(days=1), jetzt)
            fenster = None
            if GRUPPE_BILANZ in verloren:
                fenster = await zeitraum_bilanz(db, anlage_id, tag, _ts(tag - timedelta(days=1), 23), _ts(tag, 23),
                                                jetzt=jetzt)
                if fenster is None:
                    return None
        await db.rollback()
    return heute, vortag, fenster


def _stundenzeilen(db, anlage_id: int, tag: date, zeilen: list, slots: dict, verloren: list[str]) -> None:
    """Die Mengen-Felder und Spannen-Achsen der verlorenen Gruppen in die Stundenzeilen des Tages (fehlt eine Zeile mit
    Menge, wird sie angelegt)."""
    from backend.models.tages_energie_profil import TagesEnergieProfil
    from backend.services.energie_profil.kanal_stunden import achsen_der_gruppen, mische_spannen
    from backend.services.kanal.stunden_adapter import FELDER_JE_GRUPPE

    felder = [f for g in verloren for f in FELDER_JE_GRUPPE.get(g, ())]
    achsen = achsen_der_gruppen(verloren)
    je = {r.stunde: r for r in zeilen}
    for s in sorted(set(je) | set(slots)):
        z = slots.get(s)
        r = je.get(s)
        if r is None:
            if z is None or all(getattr(z, f, None) is None for f in felder):
                continue
            r = TagesEnergieProfil(anlage_id=anlage_id, datum=tag, stunde=s, source_provenance={})
            db.add(r)
        for f in felder:
            setattr(r, f, getattr(z, f, None) if z is not None else None)
        r.spannen = mische_spannen(r, z.spannen if z is not None else None, achsen)
        flag_modified(r, "spannen")


def _geraete_summe(slots_geraete: dict) -> dict[str, float]:
    from backend.core.berechnungen.energie import verbraucher_als_betrag

    out: dict[str, float] = {}
    for z in slots_geraete.values():
        for k, v in (z.komponenten or {}).items():
            if v is not None:
                out[k] = out.get(k, 0.0) + v
    return verbraucher_als_betrag({k: round(v, 2) for k, v in out.items()}) or {}


def _summe(slots: dict, feld: str) -> Optional[float]:
    """Σ der Stunden mit Wert; ohne Stunde mit Wert leer. Eine gerechnete 0 bleibt 0 (Harte Regel «Zähler und HA-Parität»
    Nr. 2 c — bis Etappe 1 Lauf 4 wurde sie leer geschrieben); eine negative Summe gibt es für Überschuss und Defizit
    nicht und bleibt leer."""
    werte = [getattr(z, feld, None) for z in slots.values()]
    werte = [w for w in werte if w is not None]
    if not werte:
        return None
    summe = sum(werte)
    return round(summe, 2) if summe >= 0 else None


def _herkunft(tz, gruppen_vorher: frozenset, verloren: list[str], neue_felder: list[str]) -> None:
    from backend.services.snapshot.boundary_range import TZ_QUELLE_GESPEICHERT, TZ_QUELLE_KANAL

    rest = sorted(g for g in gruppen_vorher if g not in verloren)
    at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    eintrag = {"source": TZ_QUELLE_GESPEICHERT, "writer": WRITER, "at": at, **({"gruppen": rest} if rest else {})}
    prov = {f: (dict(eintrag) if isinstance(e, dict) and e.get("source") == TZ_QUELLE_KANAL else e)
            for f, e in (tz.source_provenance or {}).items()}
    prov.update({f: {"source": TZ_QUELLE_GESPEICHERT, "writer": WRITER, "at": at} for f in neue_felder})
    tz.source_provenance = prov
    flag_modified(tz, "source_provenance")


def _tageszeile(tz, verloren: list[str], fenster, slots: dict, slots_geraete: dict, gruppen_vorher: frozenset) -> None:
    from backend.services.kanal.bilanz_leser import als_kanaltag
    from backend.services.kanal.stunden_leser import GRUPPE_BILANZ

    neu: dict[str, float] = {}
    if fenster is not None:
        neu.update(als_kanaltag(tz.datum, fenster).komponenten_kwh)
    neu.update(_geraete_summe(slots_geraete))
    tz.komponenten_kwh = {**(tz.komponenten_kwh or {}), **neu} or None
    flag_modified(tz, "komponenten_kwh")
    felder = [f"komponenten_kwh.{k}" for k in neu]
    if GRUPPE_BILANZ in verloren:
        tz.ueberschuss_kwh, tz.defizit_kwh = _summe(slots, "ueberschuss_kw"), _summe(slots, "defizit_kw")
        felder += [f for f in ("ueberschuss_kwh", "defizit_kwh") if getattr(tz, f) is not None]
    if tz.verworfen is None:          # die Regelmarke: die Tageszeile steht im Rückwärts-Fenster
        tz.verworfen = {}
        flag_modified(tz, "verworfen")
    _herkunft(tz, gruppen_vorher, verloren, felder)


async def _performance_ratio(db, anlage_id: int, tag: date, tz) -> None:
    """Gespeicherte GTI-Summe, neuer PV-Ertrag — dieselbe Stelle wie nach dem Weg über Home Assistant
    (``korrektur_lauf._performance_ratio``)."""
    from backend.models.anlage import Anlage
    from backend.models.tages_energie_profil import TagesEnergieProfil
    from backend.services.zuordnung_wechsel.korrektur_lauf import _performance_ratio as pr

    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
    zeilen = list((await db.execute(select(TagesEnergieProfil).where(and_(
        TagesEnergieProfil.anlage_id == anlage_id, TagesEnergieProfil.datum == tag)))).scalars().all())
    tz.performance_ratio = await pr(db, anlage, tag, tz, zeilen)


async def bilden(sitzungen, anlage_id: int, tag: date) -> Optional[Gebildet]:
    """Den umgelegten Kanal-Tag ``tag`` aus den gespeicherten Stundenwerten schreiben (Modul-Docstring). ``None``: der Tag
    ist kein umgelegter Kanal-Tag (nichts zu tun). Wirft ``NichtAusGespeichertem``, wenn ein Feld ihn nicht deckt."""
    from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
    from backend.services.kanal import umgelegte_tage
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lesen import GRUND_BEGINNT_NACH_VON, GRUND_KEINE_ZEILE, AbErstemStand, kanaele_laden
    from backend.services.kanal.stunden_leser import GRUPPE_BILANZ

    jetzt = uhr()
    async with sitzungen() as db:
        tz = (await db.execute(select(TagesZusammenfassung).where(and_(
            TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == tag)))).scalar_one_or_none()
        gruppen = umgelegte_tage._kanal_tag_gruppen(tz.source_provenance) if tz is not None else None
        if gruppen is None:
            return None
        gruppen = gruppen or frozenset({GRUPPE_BILANZ})
        verloren, gruende = await _verlorene(db, anlage_id, tag, gruppen, jetzt)
        if not verloren:
            return None
        andere = tuple(k for k, g in gruende.items() if g not in (GRUND_KEINE_ZEILE, GRUND_BEGINNT_NACH_VON))
        kanaele = await kanaele_laden(db, anlage_id, [k for k in gruende if k])
        if andere or set(gruende) - set(kanaele):
            raise NichtAusGespeichertem(andere or tuple(sorted(set(gruende) - set(kanaele))))
        ausnahme = AbErstemStand(anlage_id, frozenset(k.id for k in kanaele.values()), frozenset(kanaele))
        await db.rollback()
    gelesen = await _lesen(sitzungen, anlage_id, tag, verloren, ausnahme, jetzt)
    if gelesen is None:
        raise NichtAusGespeichertem(tuple(sorted(kanaele)))
    heute, vortag, fenster = gelesen
    slots = _slots(tag, (vortag, heute), verloren)
    slots_geraete = _slots(tag, (vortag, heute), [g for g in verloren if g != GRUPPE_BILANZ])
    async with sitzungen() as db:
        tz = (await db.execute(select(TagesZusammenfassung).where(and_(
            TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == tag)))).scalar_one()
        zeilen = list((await db.execute(select(TagesEnergieProfil).where(and_(
            TagesEnergieProfil.anlage_id == anlage_id, TagesEnergieProfil.datum == tag)))).scalars().all())
        _stundenzeilen(db, anlage_id, tag, zeilen, slots, verloren)
        _tageszeile(tz, verloren, fenster, slots, slots_geraete, gruppen)
        await db.flush()
        await _performance_ratio(db, anlage_id, tag, tz)
        await db.commit()
    return Gebildet(tuple(verloren), tuple(sorted(kanaele)))


__all__ = ["NichtAusGespeichertem", "bilden"]
