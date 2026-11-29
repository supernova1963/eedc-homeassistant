"""«Ein Sensor je Feld», Abschnitt 2g (K2, Entscheid des Masters nach der Messung K1/K2) — **der Rest eines haltenden Felds aus
der Stundenzeile**, geschrieben vor Phase 1 des ersten Einzugs-Laufs der Anlage (``einzug_anlage.anlage_lauf``).

Hat ein eingefrorenes Feld an einem Tag ganz vor seinem T1 einen Tageswert, aber weder Kanalzeilen noch Stände, bleibt der Tag
heute ganz stehen (H19, ``snapshot/eingefroren.ohne_gespeichertes``) — dann zeigt auch ein Nachbarfeld, dessen Sensor gerade
einzieht, weiter den alten Wert. Die Stundenzeile speichert die Energie je Spalte (``pv_kw``, ``wallbox_kw`` …), nicht je Feld;
die übrigen Felder der Spalte stehen aber noch mit ihren alten Stundenbeiträgen im Kanal (vor Phase 1 ist nichts ersetzt).
Der **Rest** je Stunde = Spalte der Stundenzeile − alte Stundenbeiträge der übrigen Felder mit Tageswert ist dann der
Stundenbeitrag des haltenden Felds — nichts geschätzt, jede Zahl aus Gespeichertem. Er wird **nur** übernommen, wenn

* (a) jedes übrige Feld der Spalte mit Tageswert den Tag voll deckt (jeder Slot belegt, Spanne wie das Raster) und seine
  Stundensumme = sein Tageswert ist (auf die gespeicherte Rundung, 2 Stellen),
* (b) jeder Rest ≥ 0 ist (Rundung der Stundenzeile: 3 Stellen, Toleranz ``_TOL``),
* (c) Σ Rest = Tageswert des haltenden Felds (2 Stellen; dieselbe Gleichheit, die die Sperre H20 am Schreibpunkt prüft),

und der Tag kein weiteres haltendes Feld hat, das der Rest nicht löst (Stand-Feld, zweites haltendes Feld derselben Spalte,
Spalte, die nicht die Summe ihrer Felder ist — Batterie, Sonstiges —, Feld nur teilweise vor T1). Sonst bleibt der Tag
gehalten (H19/H20 unverändert). Danach findet ``eingefroren.gespeicherte_slots`` Kanalzeilen, und der unveränderte Tagesweg
bildet den Tag ganz neu.

**Zeilen:** Kanalzeilen des haltenden Felds in der Familie ``stundenrest`` (``models/kanal.FAMILIE_STUNDENREST``; keine
Quelle in ``kanal_quelle`` — keine Spiegel-Quelle, kein Abschnitt für Nachfüllen, Konsistenzlauf, Abgleich), im Raster der
Stundenzeile (``slot_konvention.slot_start_ts``: Slot h ↔ Zeile (h−1):00; die Herbst-Doppelstunde liegt wie in der
Stundenzeile in EINEM Slot mit Spanne 2), Wert = ``sum + offset`` der dort geltenden Quelle. Kumuliert je Folge
aufeinanderfolgender Tage: **ab dem Stand vor dem Tag** (letzte Zeile des Felds davor; liegt eine Lücke dazwischen, trägt der
erste Slot sie wie HAs Lückenregel); hat das Feld davor keine Zeile, **rückwärts vom ersten Stand danach**, wenn er im letzten
Tag der Folge liegt (sein Zuwachs wird der Rest seines Slots), sonst ab einem Anker-Stand vor dem ersten Slot (eine Zeile ohne
Zuwachs). Je Folge ein Savepoint mit Gegenprobe über den Leser des Tagesweges (``eingefroren.kanal_slots``): jeder Tag der Folge
liefert genau den Rest, der Tag davor unverändert — sonst wird die Folge zurückgenommen.

**Wiederholbar:** ein Feld mit Kanalzeilen am Tag ist kein Kandidat mehr (ein zweiter Lauf schreibt keinen zweiten Rest), und
der Rest läuft nur, solange kein Einzug der Anlage Phase 1 hinter sich hat (sonst stünden nicht mehr die alten Zeilen im Kanal).
**Eine Transaktion je Anlage** (ein Commit am Ende): die Zeilen einer Folge hängen aneinander (kumuliert), und Phase 1 beginnt
erst nach dem Commit — ein abgebrochener Lauf hinterlässt keinen halben Tag und keine halbe Folge, der nächste Lauf rechnet neu.
Die Zeilen nennt die Sicherung der Phase 2 (``einzug.sichern_tage``, Tabelle ``kanal_statistik_stundenrest``).

Schwesterdateien: ``einzug_anlage.py`` (Aufruf), ``einzug.py`` (Einzug, Sicherung), ``snapshot/eingefroren.py`` (Tagesweg).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_STUNDE = 3600
_SLOTS = range(24)
#: Achse (``core/berechnungen/spannen.achse_der_kategorie``) → Spalte der Stundenzeile — nur Achsen, deren Spalte die Summe
#: ihrer Felder ist (Batterie: Netto zweier Richtungen; Sonstiges, V2H: keine eigene Spalte).
_SPALTE = {"pv": "pv_kw", "einspeisung": "einspeisung_kw", "netzbezug": "netzbezug_kw", "waermepumpe": "waermepumpe_kw",
           "wallbox": "wallbox_kw"}
#: Rundung der Stundenzeile (``aggregator.rund(…, 3)``).
_TOL = 0.001
_GLEICH = 1e-6


@dataclass
class Ergebnis:
    """Was der Rest geschrieben bzw. warum er einen Tag ausgelassen hat (für Log und Messung)."""

    zeilen: int = 0
    tage: dict[str, list[str]] = field(default_factory=dict)          # sensor_key → Tage mit Rest
    ausgelassen: dict[str, str] = field(default_factory=dict)          # Tag → Grund


class _Zurueck(Exception):
    """Intern: die Folge wird zurückgenommen (Savepoint)."""


def raster(datum: date) -> list[tuple[int, Optional[int], int]]:
    """Je Slot ``(h, start_ts der Zeile, die ihn schließt, Spanne n)`` — ``start_ts`` ``None`` für einen Slot ohne eigene
    Stunde (Frühjahr); n = 2 für die Herbst-Doppelstunde (``slot_konvention.slot_start_ts``)."""
    from backend.core.berechnungen.slot_konvention import slot_start_ts

    vor = slot_start_ts(datum - timedelta(days=1), 23)
    out: list[tuple[int, Optional[int], int]] = []
    for h in _SLOTS:
        ts = slot_start_ts(datum, h)
        if ts is None:
            out.append((h, None, 0))
            continue
        out.append((h, ts, (ts - vor) // _STUNDE if vor is not None else 1))
        vor = ts
    return out


# ── T1 und Kandidaten ─────────────────────────────────────────────────────────────────────────────────────────────────

_SQL_DAVOR = ("SELECT EXISTS (SELECT 1 FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a "
              "AND k.key = :k AND s.start_ts < :t AND (CASE k.art WHEN 'stand' THEN s.state WHEN 'mean' THEN s.mean ELSE s.sum "
              "END) IS NOT NULL) OR EXISTS (SELECT 1 FROM sensor_snapshots WHERE "
              "anlage_id = :a AND sensor_key = :k AND zeitpunkt < :z)")


async def _t1_je_feld(db: AsyncSession, anlage, laeufe: list[tuple[str, dict]],
                      svc) -> tuple[dict[str, int], set[str], Optional[int]]:
    """T1 je Feld, das eingefroren ist oder durch einen offenen Einzug wird: offene Einzüge — T1 wie der Einzug selbst
    (``ha_statistik_rand.erste_zeile`` des zugeordneten Sensors) und nur, wenn das Feld vor T1 Kanalzeilen oder Stände hat
    (sonst entsteht keine Zeile, H4); Felder mit gültiger Zeile der Art ``eingefroren`` — ``einzug.t1_der_zeile``.
    Returns ``({sensor_key: t1}, Felder mit Zeile, frühestes T1 aller offenen Einzüge)`` — ab dessen Tag bildet Phase 2 neu."""
    from backend.services.ha_statistik_rand import erste_zeile
    from backend.services.kanal.korrektur import fuell_ende
    from backend.services.snapshot.eingefroren import schluessel_mit_zeile
    from backend.services.zuordnung_wechsel.einzug import t1_der_zeile
    from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

    quellen = await lade_wirksame_quellen(db, anlage)
    bis = float(fuell_ende(int(datetime.now().replace(microsecond=0).timestamp())))
    out: dict[str, int] = {}
    frueheste: Optional[int] = None
    for _lauf, z in laeufe:
        key = (z.get("fuellen") or {}).get("key")
        q = quellen.get(key) or {}
        if not key or q.get("art") != ART_HA or not q.get("entity_id"):
            continue
        erste = await asyncio.to_thread(erste_zeile, svc, q["entity_id"], bis)
        if erste is None:
            continue
        t1 = int(round(erste["start_ts"]))
        frueheste = t1 if frueheste is None else min(frueheste, t1)
        if (await db.execute(text(_SQL_DAVOR), {"a": anlage.id, "k": key, "t": t1,
                                                "z": datetime.fromtimestamp(t1).isoformat(sep=" ")})).scalar():
            out[key] = t1
    mit_zeile = set()
    for key in await schluessel_mit_zeile(db, anlage.id):
        if key not in out and (t1 := await t1_der_zeile(db, anlage.id, key)) is not None:
            out[key] = t1
            mit_zeile.add(key)
    return out, mit_zeile, frueheste


@dataclass
class _Tag:
    """Was ein Tag zum Rest braucht: Tageszeile, Auswahl, Stundenzeile, Raster."""

    datum: date
    kwh: dict
    starts: dict
    eintraege: dict           # sensor_key → TabellenEintrag
    ziel: dict                # sensor_key → target_key
    stunden: dict             # stunde → {spalte: wert}
    raster: list


async def _lade_tag(db: AsyncSession, anlage, datum: date) -> Optional[_Tag]:
    from backend.models.investition import Investition
    from backend.models.tages_energie_profil import TagesEnergieProfil as TEP
    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ
    from backend.services.kanal.bilanz_adapter import zaehler_eintraege
    from backend.utils.investition_filter import aktiv_am_tag

    zeile = (await db.execute(select(TZ.komponenten_kwh, TZ.komponenten_starts)
                              .where(TZ.anlage_id == anlage.id, TZ.datum == datum))).first()
    if zeile is None:
        return None
    invs = (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id, aktiv_am_tag(datum)))).scalars()
    eintraege = {e.sensor_key: e for e in await zaehler_eintraege(db, anlage, {str(i.id): i for i in invs}, datum)}
    spalten = [getattr(TEP, s) for s in _SPALTE.values()]
    stunden = {r[0]: dict(zip(_SPALTE.values(), r[1:])) for r in (await db.execute(
        select(TEP.stunde, *spalten).where(TEP.anlage_id == anlage.id, TEP.datum == datum))).all()}
    return _Tag(datum, zeile[0] or {}, zeile[1] or {}, eintraege, {k: e.target_key for k, e in eintraege.items()}, stunden,
                raster(datum))


#: Stände des Felds im Fenster der eingefrorenen Slots und ob davor einer liegt — gelesen, nie geheilt.
_SQL_STAENDE = ("SELECT (SELECT COUNT(*) FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND zeitpunkt >= :zv "
                "AND zeitpunkt <= :zb), EXISTS (SELECT 1 FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND "
                "zeitpunkt < :zv)")


async def _haelt(db: AsyncSession, anlage, datum: date, key: str, es: frozenset[int]) -> bool:
    """Dieselbe Prüfung wie ``eingefroren.ohne_gespeichertes`` für EIN Feld und seine eingefrorenen Slots ``es`` (die Zeile
    des Einzugs steht vor Phase 1 noch nicht): nichts im Kanal und in den Ständen, oder die erste Kanalzeile des Felds liegt
    ohne Vorgänger im Fenster (H8), oder der Tagesweg fände weder Kanal-Slots noch Stände, aus denen ein Slot entsteht (H15).
    **Ohne Self-Healing:** vor Phase 1 hat das Feld noch keine Zeile «eingefroren», ``snapshot.reader.get_snapshot`` heilte
    fehlende Stände aus dem ZUGEORDNETEN Sensor (gemessen: 826 Stände vor T1 an zwei Stand-Feldern der Lab-Kopie) — deshalb
    zählt hier die Abfrage die vorhandenen Stände (ein Slot entsteht aus einem Stand im Fenster mit einem Stand davor)."""
    from backend.services.snapshot.eingefroren import _SQL_GESPEICHERT, kanal_slots

    null = datetime.combine(datum, datetime.min.time())
    von, bis = null + timedelta(hours=min(es) - 1), null + timedelta(hours=max(es))
    werte = {"a": anlage.id, "k": key, "v": int(von.timestamp()), "b": int(bis.timestamp()),
             "zv": von.isoformat(sep=" "), "zb": bis.isoformat(sep=" ", timespec="microseconds")}
    n, ohne_anker = (await db.execute(text(_SQL_GESPEICHERT), werte)).one()
    if not n or ohne_anker:
        return True
    if any(h in es for h in await kanal_slots(db, anlage.id, key, datum)):
        return False
    im, davor = (await db.execute(text(_SQL_STAENDE), werte)).one()
    return not (im >= 2 or (im and davor))


async def _haltende(db: AsyncSession, anlage, tag: _Tag, t1: dict[str, int]) -> dict[str, bool]:
    """Die Felder, die den Tag halten würden (H19 mit H8/H15, ``_haelt``): eingefrorene Slots am Tag (Zeile vor T1), Tageswert
    ``is not None``. ``{sensor_key: ganz vor T1}``."""
    from backend.services.snapshot.eingefroren import _wert_des_felds

    out: dict[str, bool] = {}
    belegt = [ts for _h, ts, _n in tag.raster if ts is not None]
    for key, t in t1.items():
        es = frozenset(h for h, ts, _n in tag.raster if ts is not None and ts < t)
        if not es or _wert_des_felds(tag.kwh, tag.starts, tag.ziel, key) is None:
            continue
        if await _haelt(db, anlage, tag.datum, key, es):
            out[key] = len(es) == len(belegt)
    return out


def eindeutig(je_spalte: dict[str, str], spalte: str) -> bool:
    """Genau ein haltendes Feld je Spalte — sonst ist der Rest nicht eindeutig einem Feld zuzuordnen."""
    return spalte not in je_spalte


# ── Der Rest eines Tags ───────────────────────────────────────────────────────────────────────────────────────────────

def _spalte(eintrag) -> Optional[str]:
    from backend.core.berechnungen.spannen import achse_der_kategorie

    return _SPALTE.get(achse_der_kategorie(eintrag.kategorie)) if eintrag is not None else None


async def _alte_beitraege(db: AsyncSession, anlage, tag: _Tag, key: str, spalte: str, t1: dict[str, int],
                          mit_zeile: set[str]) -> tuple[Optional[dict[int, float]], str]:
    """Σ der alten Stundenbeiträge der übrigen Felder der Spalte mit Tageswert, Slot für Slot — Bedingung (a)."""
    from backend.services.snapshot.eingefroren import _wert_des_felds, kanal_slots

    summe = {h: 0.0 for h in _SLOTS}
    letzte = max(ts for _h, ts, _n in tag.raster if ts is not None)
    for o, e in tag.eintraege.items():
        if o == key or _spalte(e) != spalte:
            continue
        if e.target_key == tag.ziel.get(key):
            return None, f"{o} teilt das Ziel {e.target_key}"
        tw = _wert_des_felds(tag.kwh, tag.starts, tag.ziel, o)
        if tw is None:
            continue
        if o in mit_zeile and t1[o] <= letzte:
            return None, f"{o}: Kanal ab T1 schon ersetzt"
        slots = await kanal_slots(db, anlage.id, o, tag.datum)
        if not deckt(slots, tag.raster):
            return None, f"{o} deckt den Tag nicht"
        if not summe_gleich(sum(v for v, _n in slots.values()), tw):
            return None, f"{o}: Stundensumme {round(sum(v for v, _n in slots.values()), 3)} ≠ Tageswert {tw}"
        for h, (v, _n) in slots.items():
            summe[h] += v
    return summe, ""


def deckt(slots: dict[int, tuple[float, int]], raster_des_tags: list) -> bool:
    """(a) jeder Slot mit eigener Stunde belegt, mit der Spanne des Rasters (keine Lücke, kein Bündel)."""
    return all(ts is None or (h in slots and slots[h][1] == n) for h, ts, n in raster_des_tags)


def summe_gleich(summe: float, tageswert) -> bool:
    """(a)/(c) auf die gespeicherte Rundung (2 Stellen) — dieselbe Gleichheit wie die Sperre H20."""
    return round(float(summe), 2) == round(float(tageswert), 2)


def nicht_negativ(rest: float) -> bool:
    """(b) Rest ≥ 0 bis auf die Rundung der Stundenzeile."""
    return rest >= -_TOL


def _rest_der_stunden(tag: _Tag, spalte: str, summe: dict[int, float], tw: float) -> tuple[Optional[dict[int, float]], str]:
    """Rest je Slot = Spalte − Σ alte Beiträge — Bedingungen (b) und (c)."""
    rest: dict[int, float] = {}
    for h, ts, _n in tag.raster:
        r = float((tag.stunden.get(h) or {}).get(spalte) or 0.0) - summe[h]
        if not nicht_negativ(r):
            return None, f"Rest Slot {h} = {round(r, 3)} < 0"
        r = 0.0 if -_TOL <= r < 0 else r
        if ts is None:
            if abs(r) > _TOL:
                return None, f"Slot {h} ohne eigene Stunde trägt {round(r, 3)}"
            continue
        rest[h] = r
    if not summe_gleich(sum(rest.values()), tw):
        return None, f"Σ Rest {round(sum(rest.values()), 3)} ≠ Tageswert {tw}"
    return rest, ""


async def plan_tag(db: AsyncSession, anlage, datum: date, t1: dict[str, int],
                   mit_zeile: set[str]) -> tuple[Optional[dict[str, tuple[str, dict[int, float]]]], str]:
    """Der Rest eines Tags je haltendem Feld (``{sensor_key: (target_key, {slot: menge})}``) — ``None`` mit Grund, wenn der
    Tag gehalten bleibt; ``({}, "")`` ohne haltendes Feld."""
    from backend.services.snapshot.eingefroren import _wert_des_felds

    tag = await _lade_tag(db, anlage, datum)
    if tag is None:
        return {}, ""
    halt = await _haltende(db, anlage, tag, t1)
    if not halt:
        return {}, ""
    je_spalte: dict[str, str] = {}
    for key, ganz in sorted(halt.items()):
        sp = _spalte(tag.eintraege.get(key))
        if not ganz or sp is None:
            return None, f"{key}: " + ("nur teilweise vor T1" if not ganz else "keine Spalte der Stundenzeile")
        if not eindeutig(je_spalte, sp):
            return None, f"{key}: zweites haltendes Feld in {sp}"
        je_spalte[sp] = key
    plan: dict[str, tuple[str, dict[int, float]]] = {}
    for sp, key in je_spalte.items():
        summe, grund = await _alte_beitraege(db, anlage, tag, key, sp, t1, mit_zeile)
        if summe is None:
            return None, f"{key}: {grund}"
        rest, grund = _rest_der_stunden(tag, sp, summe, _wert_des_felds(tag.kwh, tag.starts, tag.ziel, key))
        if rest is None:
            return None, f"{key}: {grund}"
        plan[key] = (tag.ziel[key], rest)
    return plan, ""


# ── Schreiben ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def folgen(tage: list[date]) -> list[list[date]]:
    """Aufeinanderfolgende Tage zu Folgen."""
    out: list[list[date]] = []
    for d in sorted(tage):
        if out and out[-1][-1] + timedelta(days=1) == d:
            out[-1].append(d)
        else:
            out.append([d])
    return out


async def _kanalwerte(db: AsyncSession, kanal_id: int) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Kanalwerte ``(start_ts, sum + offset)`` des Felds und die Quellen ``(gueltig_ab, offset)``."""
    quellen = [(int(g), float(o or 0.0)) for g, o in (await db.execute(text(
        'SELECT gueltig_ab, "offset" FROM kanal_quelle WHERE kanal_id = :k ORDER BY gueltig_ab'), {"k": kanal_id})).all()]
    zeilen = [(int(t), float(s) + offset_bei(quellen, int(t))) for t, s in (await db.execute(text(
        "SELECT start_ts, sum FROM kanal_statistik WHERE kanal_id = :k AND sum IS NOT NULL ORDER BY start_ts"),
        {"k": kanal_id})).all()]
    return zeilen, quellen


def offset_bei(quellen: list[tuple[int, float]], ts: int) -> float:
    o = 0.0
    for g, off in quellen:
        if g <= ts:
            o = off
    return o


def kette(punkte: list[tuple[int, float]], zeilen: list[tuple[int, float]]) -> tuple[Optional[list[tuple[int, float]]], str]:
    """Die Kanalwerte der Folge ``[(start_ts, wert)]`` (mit Anker) aus den Rest-Punkten ``[(start_ts, rest)]`` und den
    vorhandenen Zeilen des Felds — Regeln im Modul-Docstring; ``None`` mit Grund, wenn die Folge so nicht passt."""
    erst, letzt = punkte[0][0], punkte[-1][0]
    davor = [z for z in zeilen if z[0] < erst]
    drin = [z for z in zeilen if erst <= z[0] <= letzt]
    danach = [z for z in zeilen if z[0] > letzt]
    if drin:
        k = next((i for i, (ts, _r) in enumerate(punkte) if ts == drin[0][0]), None)
        if davor or k is None or k == 0 or [ts for ts, _r in punkte[k:]] != [ts for ts, _w in drin]:
            return None, "vorhandene Zeilen mitten in der Folge"
        if any(abs((drin[i][1] - drin[i - 1][1]) - punkte[k + i][1]) > _TOL for i in range(1, len(drin))):
            return None, "vorhandene Zeilen der Folge weichen vom Rest ab"
        werte = [drin[0][1] - punkte[k][1]]
        for j in range(k - 1, 0, -1):
            werte.insert(0, werte[0] - punkte[j][1])
        return [(erst - _STUNDE, werte[0] - punkte[0][1])] + list(zip([ts for ts, _r in punkte[:k]], werte)), ""
    if davor:
        start, anker = davor[-1][1], []
    elif danach:
        return None, "erster Stand des Felds nach der Folge (bekäme einen Zuwachs)"
    else:
        start, anker = 0.0, [(erst - _STUNDE, 0.0)]
    werte, w = [], start
    for ts, r in punkte:
        w += r
        werte.append((ts, w))
    if danach and danach[0][1] - w < -_TOL:
        return None, f"Stand danach {round(danach[0][1], 3)} unter dem Ende der Folge {round(w, 3)}"
    return anker + werte, ""


_SQL_TAGESWERT = ("SELECT json_extract(komponenten_kwh, '$.\"' || :z || '\"') FROM tages_zusammenfassung WHERE anlage_id = :a "
                  "AND datum = :d")


async def _schreibe_folge(db: AsyncSession, anlage_id: int, kanal_id: int, key: str, ziel: str, folge: list[date],
                          rest_je_tag: dict[date, dict[int, float]]) -> tuple[int, str]:
    """Eine Folge in einem Savepoint schreiben und über den Leser des Tagesweges gegenprüfen. Ohne Zeile des Felds vor der
    Folge ist die erste neue Zeile ein Anker im Slot 23 des Vortags — der Leser des Tagesweges läse sie dort ab dem
    Anfangsstand 0 (``ha_statistics_service.get_hourly_slots_for_day``, «kein Anker»); deshalb nur, wenn das Feld am Vortag
    einen Tageswert hat: dann hält H8 (erste Kanalzeile ohne Vorgänger im Fenster) den Vortag, wie er ist."""
    from backend.models.kanal import FAMILIE_STUNDENREST
    from backend.services.kanal.schreiber import _zeile, _zeilen_einfuegen
    from backend.services.snapshot.eingefroren import kanal_slots

    punkte = [(ts, rest_je_tag[d][h]) for d in folge for h, ts, _n in raster(d) if ts is not None]
    zeilen, quellen = await _kanalwerte(db, kanal_id)
    werte, grund = kette(punkte, zeilen)
    if werte is None:
        return 0, grund
    vortag = folge[0] - timedelta(days=1)
    mit_anker = not any(ts < punkte[0][0] for ts, _w in zeilen)
    if mit_anker and (await db.execute(text(_SQL_TAGESWERT), {"z": ziel, "a": anlage_id, "d": vortag})).scalar() is None:
        return 0, f"Anker-Tag {vortag} ohne Tageswert"
    vorher = None if mit_anker else await kanal_slots(db, anlage_id, key, vortag)
    try:
        async with db.begin_nested():
            n = await _zeilen_einfuegen(db, [_zeile(kanal_id, ts, FAMILIE_STUNDENREST, sum=w - offset_bei(quellen, ts))
                                             for ts, w in werte])
            if n != len(werte):
                raise _Zurueck(f"{len(werte) - n} Zeilen standen schon da")
            if vorher is not None and await kanal_slots(db, anlage_id, key, vortag) != vorher:
                raise _Zurueck(f"Vortag {vortag} änderte sich")
            for d in folge:
                ist = {h: v for h, (v, _n) in (await kanal_slots(db, anlage_id, key, d)).items()}
                if set(ist) != set(rest_je_tag[d]) or any(abs(ist[h] - r) > _GLEICH for h, r in rest_je_tag[d].items()):
                    raise _Zurueck(f"Gegenprobe {d}: Leser {ist} ≠ Rest")
    except _Zurueck as e:
        return 0, str(e)
    return n, ""


async def vor_phase1(sitzungen, anlage_id: int, laeufe: list[tuple[str, dict]]) -> Optional[Ergebnis]:
    """Der Rest vor Phase 1 (Modul-Docstring). Nur, solange kein offener Einzug der Anlage Phase 1 hinter sich hat und Home
    Assistant erreichbar ist (T1 der Einzugs-Felder); eine Transaktion, ein Commit. Returns ``None``, wenn nichts zu tun war.
    Ein Fehler hier hält den Einzug nicht auf: nichts ist geschrieben, die Tage bleiben gehalten wie ohne Rest (H19)."""
    try:
        return await _vor_phase1(sitzungen, anlage_id, laeufe)
    except Exception as e:  # noqa: BLE001 — der Einzug läuft weiter, der Grund steht im Log
        logger.warning("Einzug Anlage %s: Rest aus der Stundenzeile nicht gebildet: %s: %s", anlage_id, type(e).__name__, e)
        return None


async def _vor_phase1(sitzungen, anlage_id: int, laeufe: list[tuple[str, dict]]) -> Optional[Ergebnis]:
    from backend.models.anlage import Anlage
    from backend.models.kanal import Kanal
    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ
    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.services.kanal import merken

    if not laeufe or any((z.get("fuellen") or {}).get("erledigt") for _l, z in laeufe):
        return None
    svc = get_ha_statistics_service()
    if not svc.is_available:
        return None
    erg = Ergebnis()
    async with sitzungen() as db:
        anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
        t1, mit_zeile, frueheste = await _t1_je_feld(db, anlage, laeufe, svc)
        if frueheste is None or not t1:
            return None
        von, bis = datetime.fromtimestamp(frueheste).date(), datetime.fromtimestamp(max(t1.values())).date()
        rest: dict[str, dict[date, dict[int, float]]] = {}
        ziele: dict[str, str] = {}
        for d in (await db.execute(select(TZ.datum).where(TZ.anlage_id == anlage_id, TZ.datum >= von, TZ.datum <= bis)
                                   .order_by(TZ.datum))).scalars().all():
            plan, grund = await plan_tag(db, anlage, d, t1, mit_zeile)
            if plan is None:
                erg.ausgelassen[d.isoformat()] = grund
            for key, (z, r) in (plan or {}).items():
                rest.setdefault(key, {})[d] = r
                ziele[key] = z
        await db.rollback()                 # die Planung schreibt nichts (auch kein Lese-Nebenweg)
    async with sitzungen() as db:
        for key, je_tag in sorted(rest.items()):
            kanal_id = (await db.execute(select(Kanal.id).where(Kanal.anlage_id == anlage_id, Kanal.key == key,
                                                                Kanal.art == "sum"))).scalar()
            for folge in folgen(list(je_tag)) if kanal_id is not None else []:
                n, grund = await _schreibe_folge(db, anlage_id, kanal_id, key, ziele[key], folge, je_tag)
                erg.zeilen += n
                for d in folge:
                    if n:
                        erg.tage.setdefault(key, []).append(d.isoformat())
                    else:
                        erg.ausgelassen[d.isoformat()] = f"{key}: {grund}"
        await db.commit()
    merken.invalidiere(anlage_id)
    logger.info("Einzug Anlage %s: Rest aus der Stundenzeile — %s Zeilen, Tage %s, gehalten %s", anlage_id, erg.zeilen,
                erg.tage, erg.ausgelassen)
    return erg
