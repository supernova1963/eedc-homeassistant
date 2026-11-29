"""«Ein Sensor je Feld», L1/L2/L3 — **der Einzug**: ab T1 gilt der zugeordnete Sensor (Auftrag
`auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Abschnitt 1; Konzept `konzept-ein-sensor-je-feld-2026-11-24.md` §3).

**T1** = die erste Stunde, für die Home Assistant dem zugeordneten Sensor Statistik führt (``ha_statistik_rand.erste_zeile``),
nie wählbar. Ein Baustein für den Dialog («Bisherige Werte bleiben», ``abfrage.vollziehe``), den Stundenlauf (ein neuer Sensor,
``kanal/schreiber.py``; Nachfüllen ``kanal/nachfuellen.py``) und das Update (``core/database.py``, Abschnitt 2): ein Lauf der Art
``einzug`` in ``korrektur_lauf`` (wiederholbar, unterbrechbar, stündlich angestoßen, solange Home Assistant fehlt).

Ablauf (``nachlauf``):

1. T1 lesen; die Zeilen des Sensors ab T1 aus Home Assistant ins Gedächtnis (Einheit wie der Spiegel, ``_zeilen_aus_ha``).
2. Versatz an T1 nach der Regel des Schreibers (``schreiber.versatz``: Menge ab 0 — die Stunde T1 zählt ihren Zuwachs —, Stand
   ohne Zuwachs).
3. **Tage**: neu gebildet werden nur Tage ab dem Tag von T1, an denen für mindestens eine Stunde die alte Kanalzeile fehlt oder
   ihr Zuwachs vom neuen abweicht (Entscheid Master nach Abschnitt 0) — jede Stunde zählt für ihren Kalendertag und den Tag,
   in dessen Fenster ``[Vortag 23:00, 23:00)`` sie liegt.
4. **Sicherung** (0.10, H18): ZIP im Format des Diagnose-Auszugs unter ``<Datenverzeichnis>/sicherung-sensoruebernahme/`` mit den Zeilen
   des Felds ab T1 (Kanalzeilen, Quellen, Stände, Wechsel-Zeilen, abgeleitete Kanäle der Anlage) — je Lauf eine Datei, ein
   wiederholter Versuch schreibt keine zweite; die Tage sichert ``einzug_anlage`` (Phase 2) einmal je Anlage. Scheitert sie,
   läuft der Einzug nicht (der Lauf bleibt offen).
5. **Eine Transaktion**: die Zeile «Quelle gewechselt» (``vorher`` Art ``eingefroren``, ``ab_ts`` = T1 + 1 h, Rand: Stand um
   T1, sonst der letzte Stand vor T1 + Kanal-Zuwachs bis T1 (H14) / 0 bzw. erster Stand) — sie hebt jede andere gültige Zeile des Felds mit
   gleichem oder späterem Zeitpunkt auf, frühere stellt sie auf «eingefroren» —, die Kanal-Marke
   (Quellen vor T1 Familie ``eingefroren``, ``statistic_id`` mit Vorsatz ``eingefroren:``), der Kanal ab T1 (alle Familien,
   Quelle des zugeordneten Sensors ab T1), die Stände ab T1 aus den Kanalzeilen (Ortszeit; Herbst-Doppelstunde: die spätere
   Zeile) und die Marke des Nachfüllens. Die Sicht sieht den Stand davor oder danach, nie dazwischen (gemessen: der Kanal
   der Produktiv-Kopie, 15 930 Zeilen, in ≈ 0,3 s).
6. Abgeleitete Kanäle ab T1; die Tage aus 3 bildet ``einzug_anlage`` (Phase 2) für alle Einzüge der Anlage einmal (H16).

Ohne Werte vor T1 (weder Kanalzeile noch Stand) entsteht keine Zeile und keine Marke — der Sensor gilt für alle Zeit, jede
gültige Zeile des Felds wird aufgehoben (Entscheid H4), verworfene Quellen vor T1 entfallen (Entscheid H13). **Nachtrag N6
(P1):** jeder Einzug, mit oder ohne Werte davor, hinterlässt in der Marke des Kanals die Spur ``uebernahme`` (``uebernahme.py``:
T1, Sensor, Zeitpunkt, Zahl der neu gebildeten Tage) — ohne Zeile liest der Daten-Checker sie («Quelle gewechselt»,
``monatswert_ueberholt``).
Steht schon eine gültige Zeile der Art ``eingefroren`` mit demselben ``ab_ts``, wird sie wiederverwendet (wiederholbar).
Offene Zeilen aus 4.3.2 (``offen``/``offen_schnitt``) führt der Einzug mit (Entscheid H5 = (b)): eine spätere wird aufgehoben,
eine frühere eingefroren und wartet nicht mehr. Anlass ``update`` (``einzug_update.py``): eine Protokoll-Zeile mit T1 und dem Ort
der Sicherung.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import uuid
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import and_, delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

#: Art des Nachlaufs (``fuellen``) im Zustand eines ``korrektur_lauf``.
ART = "einzug"
#: Unterordner des Datenverzeichnisses für die Sicherungen.
SICHERUNG_ORDNER = "sicherung-sensoruebernahme"
_STUNDE = 3600
_TOL = 1e-6
#: Lesen aus Home Assistant in Blöcken (wie ``nachfuellen.BLOCK_STUNDEN``).
_BLOCK = 24 * 31

SATZ_FREMDER_LAUF = "Ein anderer Lauf an diesem Feld ist noch nicht fertig — eedc übernimmt die Werte danach."
SATZ_OHNE_STATISTIK = ("Home Assistant führt für {eid} noch keine Langzeitstatistik — eedc übernimmt die Werte, sobald die "
                       "erste Stunde vorliegt.")


class SicherungFehlgeschlagen(RuntimeError):
    """Die Sicherung vor dem Einzug ließ sich nicht schreiben — der Einzug läuft nicht."""


def ist_nachlauf(f: Any) -> bool:
    return isinstance(f, dict) and f.get("art") == ART


async def _offene(db: AsyncSession) -> list[tuple[str, dict]]:
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import LAEUFT, PRAEFIX

    out = []
    for row in (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all():
        z = row.value if isinstance(row.value, dict) else {}
        if z.get("status") == LAEUFT and ist_nachlauf(z.get("fuellen")) and not (z.get("fuellen") or {}).get("erledigt"):
            out.append((row.key[len(PRAEFIX):], z))
    return out


async def offener_lauf(db: AsyncSession, anlage_id: int, key: str) -> Optional[str]:
    """Der offene Einzug dieses Felds (sein Kanal-Teil ist noch nicht gelaufen), sonst ``None``."""
    return next((lauf for lauf, z in await _offene(db) if z.get("anlage_id") == anlage_id and z.get("sensor_key") == key), None)


async def offene_schluessel(db: AsyncSession, anlage_id: int) -> set[str]:
    """Die Felder der Anlage mit offenem Einzug — der Stundenlauf schreibt ihren Kanal erst danach (``schreiber._spiegel``)."""
    return {z.get("sensor_key") for _lauf, z in await _offene(db) if z.get("anlage_id") == anlage_id}


async def lauf_anlegen(db: AsyncSession, anlage_id: int, key: str, *, anlass: str) -> str:
    """Den Lauf ``einzug`` anlegen (in der Transaktion des Aufrufers); steht schon ein offener für das Feld, ist er es.
    ``anlass``: ``bleiben`` · ``stundenlauf`` · ``nachfuellen`` · ``update``. Returns: die Kennung."""
    from backend.services.zuordnung_wechsel import korrektur_lauf

    offen = await offener_lauf(db, anlage_id, key)
    if offen is not None:
        return offen
    lauf = uuid.uuid4().hex[:12]
    await korrektur_lauf.anlegen(db, lauf, anlage_id, key, [], fuellen={"art": ART, "key": key, "anlass": anlass},
                                 art=korrektur_lauf.ART_EINZUG)
    return lauf


async def t1_der_zeile(db: AsyncSession, anlage_id: int, key: str) -> Optional[int]:
    """T1 eines Felds mit behaltenen Werten: ``ab_ts`` − 1 h der gültigen Einzugs-Zeile (Art ``eingefroren``, Quelle danach HA),
    sonst ``None``. Leser: die Werkbank «Behaltene Werte löschen» (L8)."""
    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN, ART_HA

    rows = (await db.execute(select(ZuordnungWechsel).where(and_(
        ZuordnungWechsel.anlage_id == anlage_id, ZuordnungWechsel.sensor_key == key,
        ZuordnungWechsel.aufgehoben_durch.is_(None))))).scalars().all()
    ab = max((r.ab_ts for r in rows if (r.vorher or {}).get("art") == ART_EINGEFROREN
              and (r.nachher or {}).get("art") == ART_HA), default=None)
    return None if ab is None else int((ab - timedelta(hours=1)).timestamp())


# ── Lesen ───────────────────────────────────────────────────────────────────


async def _ha_zeilen(ha_svc, eid: str, kanal, t1: int, bis_ts: int) -> list[dict]:
    """Die Zeilen des Sensors ``[t1, bis_ts]`` als Kanalzeilen (Einheit wie der Spiegel)."""
    from backend.services.kanal.nachfuellen import _ha_erreichbar, _zeilen_aus_ha

    out: list[dict] = []
    cursor = t1 - 1
    while cursor < bis_ts:
        ende = min(bis_ts, cursor + _BLOCK * _STUNDE)
        gelesen = await asyncio.to_thread(ha_svc.get_stundenzeilen_mehrere, {eid: cursor}, ende)
        if eid not in gelesen:
            _ha_erreichbar(ha_svc)
            raise RuntimeError(f"Home Assistant kennt {eid} nicht")
        meta, roh = gelesen[eid]
        zeilen = _zeilen_aus_ha(kanal.id, kanal.art, meta, roh)
        if zeilen is None:
            raise RuntimeError(f"{eid}: Menge ohne Summe und ohne Energie-Einheit — kein Kanal")
        out.extend(zeilen)
        cursor = ende
    return out


async def _alte_zeilen(db: AsyncSession, kanal_id: int, ab_ts: int) -> tuple[list[tuple[int, float]], Optional[tuple]]:
    """Kanalwerte ``(start_ts, Wert + offset)`` ab ``ab_ts`` (alle Familien) und die letzte Zeile davor samt Quelle."""
    from backend.models.kanal import KanalQuelle, KanalStatistik
    from backend.services.kanal.schreiber import _wertspalte

    kanal_art = (await db.execute(text("SELECT art FROM kanal WHERE id = :k"), {"k": kanal_id})).scalar_one()
    spalte = getattr(KanalStatistik, _wertspalte(kanal_art))
    quellen = sorted((await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == kanal_id))).scalars().all(),
                     key=lambda q: q.gueltig_ab)

    def offset(ts: int) -> float:
        o = 0.0
        for q in quellen:
            if q.gueltig_ab <= ts:
                o = float(q.offset or 0.0)
        return o

    vor = (await db.execute(select(KanalStatistik).where(and_(KanalStatistik.kanal_id == kanal_id, KanalStatistik.start_ts < ab_ts,
                                                              spalte.is_not(None)))
                            .order_by(KanalStatistik.start_ts.desc()).limit(1))).scalar_one_or_none()
    rows = (await db.execute(select(KanalStatistik.start_ts, spalte).where(and_(
        KanalStatistik.kanal_id == kanal_id, KanalStatistik.start_ts >= ab_ts, spalte.is_not(None)))
        .order_by(KanalStatistik.start_ts))).all()
    davor = None
    if vor is not None:
        q = next((q for q in reversed(quellen) if q.gueltig_ab <= vor.start_ts), None)
        davor = {"start_ts": int(vor.start_ts), "wert": float(getattr(vor, _wertspalte(kanal_art))) + offset(int(vor.start_ts)),
                 "quelle": None if q is None else {"familie": q.familie, "statistic_id": q.statistic_id}}
    return [(int(t), float(v) + offset(int(t))) for t, v in rows], davor


def _zuwaechse(werte: list[tuple[int, float]], vorher: Optional[float]) -> dict[int, float]:
    out, letzter = {}, vorher
    for ts, w in werte:
        if letzter is not None:
            out[ts] = w - letzter
        letzter = w
    return out


def tage_der_stunden(stunden: set[int], ab_tag: date, bis_tag: date) -> list[date]:
    """Kalendertag der Zeile und Tag, in dessen Fenster ``[Vortag 23:00, 23:00)`` sie liegt; nur ``[ab_tag, bis_tag]``."""
    tage: set[date] = set()
    for ts in stunden:
        for d in (datetime.fromtimestamp(ts).date(), datetime.fromtimestamp(ts + _STUNDE).date()):
            if ab_tag <= d <= bis_tag:
                tage.add(d)
    return sorted(tage)


def geaenderte_stunden(alt: dict[int, float], neu: dict[int, float]) -> set[int]:
    """Stunden, deren Zuwachs fehlt, neu ist oder abweicht."""
    return {ts for ts in set(alt) | set(neu)
            if ts not in alt or ts not in neu or abs(alt[ts] - neu[ts]) > _TOL * max(1.0, abs(neu[ts]))}


# ── Sicherung (0.10) ────────────────────────────────────────────────────────


def sicherungs_ordner() -> Path:
    from backend.core.config import settings

    return Path(settings.database_path).parent / SICHERUNG_ORDNER


async def _tabelle(db: AsyncSession, sql: str, werte: dict) -> dict:
    res = await db.execute(text(sql), werte)
    return {"spalten": list(res.keys()), "zeilen": [[None if v is None else (v if isinstance(v, (int, float, str)) else str(v))
                                                      for v in r] for r in res.all()]}


def _zip_schreiben(pfad: Path, info: dict, daten: dict) -> None:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("info.json", json.dumps(info, ensure_ascii=False))
        for t, d in daten.items():
            z.writestr(f"tabellen/{t}.json", json.dumps(d, ensure_ascii=False, default=str))
    pfad.write_bytes(puffer.getvalue())


async def sichern(db: AsyncSession, anlage_id: int, key: str, kanal_id: int, t1: int, tage: list[date],
                  ordner: Optional[Path] = None, lauf: Optional[str] = None) -> tuple[Path, dict[str, int]]:
    """Phase 1 (Entscheide 0.10, H18): die ersetzten Werte DES FELDS in ein ZIP (Format des Diagnose-Auszugs:
    ``tabellen/<t>.json`` mit ``spalten`` und ``zeilen``) — Kanalzeilen, Quellen, Marke, Stände und Wechsel-Zeilen ab T1 und die
    Zeilen der abgeleiteten Kanäle der Anlage ab T1 (``verwerfe_ab``). Die Tage sichert Phase 2 einmal je Anlage
    (``sichern_tage``). Mit ``lauf`` heißt die Datei nach dem Lauf; steht sie schon da (ein wiederholter Versuch), bleibt sie
    unverändert und es entsteht keine zweite. Wirft ``SicherungFehlgeschlagen``. Returns ``(pfad, zeilen je Tabelle)``."""
    t1_z = datetime.fromtimestamp(t1).isoformat(sep=" ")
    teile = {
        "kanal_statistik": ("SELECT * FROM kanal_statistik WHERE kanal_id = :k AND start_ts >= :t", {"k": kanal_id, "t": t1}),
        "kanal_quelle": ("SELECT * FROM kanal_quelle WHERE kanal_id = :k", {"k": kanal_id}),
        "kanal_nachfuellung": ("SELECT * FROM kanal_nachfuellung WHERE kanal_id = :k", {"k": kanal_id}),
        "sensor_snapshots": ("SELECT * FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :s AND zeitpunkt >= :z",
                             {"a": anlage_id, "s": key, "z": t1_z}),
        "zuordnung_wechsel": ("SELECT * FROM zuordnung_wechsel WHERE anlage_id = :a AND sensor_key = :s", {"a": anlage_id, "s": key}),
        "kanal_statistik_abgeleitet": ("SELECT s.* FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a "
                                       "AND k.key LIKE 'abgeleitet:%' AND s.start_ts >= :t", {"a": anlage_id, "t": t1}),
    }
    try:
        ziel = ordner or sicherungs_ordner()
        name = f"{anlage_id}-{key.replace(':', '_')}-" + (lauf or datetime.now().strftime("%Y%m%d-%H%M%S"))
        pfad = ziel / f"{name}.zip"
        if lauf and pfad.exists():
            return pfad, {}
        daten = {t: await _tabelle(db, sql, w) for t, (sql, w) in teile.items()}
        ziel.mkdir(parents=True, exist_ok=True)
        _zip_schreiben(pfad, {"anlage_id": anlage_id, "sensor_key": key, "t1": t1_z, "tage": [d.isoformat() for d in tage],
                              "erstellt": datetime.now().isoformat(timespec="seconds")}, daten)
    except Exception as e:  # noqa: BLE001 — jeder Fehler hält den Einzug an
        raise SicherungFehlgeschlagen(f"Sicherung vor der Übernahme des Sensors nicht möglich: {type(e).__name__}: {e}") from e
    return pfad, {t: len(d["zeilen"]) for t, d in daten.items()}


async def sichern_tage(db: AsyncSession, anlage_id: int, tage: list[date], laeufe: list[str],
                       ordner: Optional[Path] = None) -> Path:
    """Phase 2 (Entscheid H18): die Tage, die die Einzüge der Anlage neu bilden, EINMAL mit ihrem Original — Tages- und
    Stundenzeilen, Ladeblöcke und Stände aller Schlüssel der Anlage im Fenster der Tage — dazu ``verzeichnis.json``: was der
    Neu-Aufbau ersetzt (Tabelle, Anlage, Zeitraum); was danach dort steht und hier fehlt, ist neu entstanden. Der Name hängt an
    den Läufen; steht die Datei schon da, bleibt sie unverändert. Wirft ``SicherungFehlgeschlagen``."""
    import hashlib

    tage_iso = [d.isoformat() for d in sorted(tage)]
    von = datetime.combine(min(tage), datetime.min.time()) - timedelta(hours=1)
    bis = datetime.combine(max(tage), datetime.min.time()) + timedelta(days=1)
    teile = {
        "tages_zusammenfassung": ("SELECT * FROM tages_zusammenfassung WHERE anlage_id = :a AND datum IN (SELECT value FROM "
                                  "json_each(:d))", {"a": anlage_id, "d": json.dumps(tage_iso)}),
        "tages_energie_profil": ("SELECT * FROM tages_energie_profil WHERE anlage_id = :a AND date(datum) IN (SELECT value FROM "
                                 "json_each(:d))", {"a": anlage_id, "d": json.dumps(tage_iso)}),
        "emob_ladebloecke": ("SELECT * FROM emob_ladebloecke WHERE anlage_id = :a AND ende >= :v AND beginn < :b",
                             {"a": anlage_id, "v": von.isoformat(sep=" "), "b": bis.isoformat(sep=" ")}),
        "sensor_snapshots": ("SELECT * FROM sensor_snapshots WHERE anlage_id = :a AND zeitpunkt >= :v AND zeitpunkt <= :b",
                             {"a": anlage_id, "v": von.isoformat(sep=" "), "b": bis.isoformat(sep=" ")}),
        "kanal_statistik_stundenrest": ("SELECT s.* FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a "
                                        "AND s.familie = 'stundenrest'", {"a": anlage_id}),
    }
    verzeichnis = {"anlage_id": anlage_id, "tage": tage_iso, "zeitraum": [von.isoformat(sep=" "), bis.isoformat(sep=" ")],
                   "ersetzt": {"tages_zusammenfassung": "die Zeilen dieser Tage", "tages_energie_profil": "die Stundenzeilen dieser Tage",
                               "emob_ladebloecke": "die Ladeblöcke der Anlage, die den Zeitraum berühren",
                               "sensor_snapshots": "Stände aller Schlüssel der Anlage im Zeitraum, die der Neu-Aufbau schreibt"},
                   "neu": "Jede Zeile dieser Tabellen in diesem Zeitraum, die nach der Übernahme des Sensors dort steht und hier fehlt, ist neu.",
                   "neu_kanal": "kanal_statistik_stundenrest: Kanalzeilen der Familie «stundenrest», die eedc bei der Übernahme des "
                                "Sensors vor dem Ersetzen aus der Stundenzeile geschrieben hat (einzug_rest.py) — vorher nicht vorhanden; beim "
                                "Zurückspielen löschen."}
    try:
        ziel = ordner or sicherungs_ordner()
        kennung = hashlib.sha1(",".join(sorted(laeufe)).encode()).hexdigest()[:10]
        pfad = ziel / f"{anlage_id}-tage-{kennung}.zip"
        if pfad.exists():
            return pfad
        daten = {t: await _tabelle(db, sql, w) for t, (sql, w) in teile.items()}
        ziel.mkdir(parents=True, exist_ok=True)
        _zip_schreiben(pfad, {**verzeichnis, "laeufe": sorted(laeufe), "erstellt": datetime.now().isoformat(timespec="seconds")},
                       {**daten, "verzeichnis": verzeichnis})
    except Exception as e:  # noqa: BLE001
        raise SicherungFehlgeschlagen(f"Sicherung der Tage vor der Übernahme des Sensors nicht möglich: {type(e).__name__}: {e}") from e
    return pfad


# ── Schreiben ───────────────────────────────────────────────────────────────


def _beschreibung(q: Optional[dict]) -> Optional[dict]:
    """Die Quelle vor T1 für die Auskunft (``frueher``)."""
    from backend.models.kanal import FAMILIE_MITSCHRIFT, FAMILIE_SPIEGEL

    if q is None:
        return None
    sid = q.get("statistic_id") or ""
    if q.get("familie") == FAMILIE_SPIEGEL and sid:
        return {"art": "ha", "entity_id": sid}
    if q.get("familie") == FAMILIE_MITSCHRIFT and sid:
        return {"art": "mqtt", "kennung": sid}
    return {"art": q.get("familie"), "kennung": sid or None}


async def _rand_alt(db: AsyncSession, anlage_id: int, key: str, t1: int, wert_vor_t1: Optional[float]) -> Optional[float]:
    """Der Rand ``stand_alt_ende`` (Entscheide H2, H14): der gespeicherte Stand genau um T1; fehlt er (Umstellung vor der ersten
    Zeile, fehlende Frühjahrsstunde), der letzte gespeicherte Stand vor T1 **plus der Kanal-Zuwachs von dessen Zeit bis T1** — die
    Höhe der Reihe, die Menge aus dem Kanal (liegt die Reihe nicht auf der Höhe des Kanals, sprang sie sonst um den Unterschied);
    ohne Stand vor T1 der Kanalwert vor T1. Nichts aus Home Assistant (M3)."""
    z = datetime.fromtimestamp(t1).isoformat(sep=" ")
    stand = (await db.execute(text("SELECT wert_kwh FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND "
                                   "substr(zeitpunkt, 1, 16) = :z"), {"a": anlage_id, "k": key, "z": z[:16]})).scalar()
    if stand is not None:
        return stand
    letzter = (await db.execute(text("SELECT zeitpunkt, wert_kwh FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k "
                                     "AND zeitpunkt < :z AND wert_kwh IS NOT NULL ORDER BY zeitpunkt DESC LIMIT 1"),
                                {"a": anlage_id, "k": key, "z": z})).one_or_none()
    if letzter is None:
        return wert_vor_t1
    von = int(datetime.fromisoformat(str(letzter[0])).timestamp())
    return float(letzter[1]) + await _kanal_zuwachs(db, anlage_id, key, von, t1)


async def _kanal_zuwachs(db: AsyncSession, anlage_id: int, key: str, von: int, bis: int) -> float:
    """H14: Kanalwert am Ende ``bis`` minus Kanalwert am Ende ``von`` (je die letzte Zeile, die bis dahin endet, mit dem Versatz
    ihrer Quelle); fehlt einer, 0 — eine Stunde ohne Kanalzeile zählt nichts."""
    from backend.services.kanal.schreiber import _wertspalte

    k = (await db.execute(text("SELECT id, art FROM kanal WHERE anlage_id = :a AND key = :k"), {"a": anlage_id, "k": key})).one_or_none()
    if k is None:
        return 0.0
    sp = _wertspalte(k[1])

    async def wert(ende: int) -> Optional[float]:
        return (await db.execute(text(
            f"SELECT s.{sp} + coalesce((SELECT q.\"offset\" FROM kanal_quelle q WHERE q.kanal_id = s.kanal_id AND q.gueltig_ab <= "
            f"s.start_ts ORDER BY q.gueltig_ab DESC LIMIT 1), 0) FROM kanal_statistik s WHERE s.kanal_id = :k AND s.{sp} IS NOT "
            f"NULL AND s.start_ts + 3600 <= :e ORDER BY s.start_ts DESC LIMIT 1"), {"k": k[0], "e": ende})).scalar()
    a, b = await wert(von), await wert(bis)
    return 0.0 if a is None or b is None else float(b) - float(a)


async def _zeile(db: AsyncSession, anlage_id: int, key: str, t1: int, eid: str, art: str, erste: dict, frueher: Optional[dict],
                 jetzt: datetime, wert_vor_t1: Optional[float] = None) -> tuple[int, int]:
    """Die Zeile «Quelle gewechselt» (L3) setzen oder wiederverwenden; gültige Zeilen des Felds mit gleichem oder späterem
    ``ab_ts`` aufheben (Entscheid H1), frühere auf die Quelle davor «eingefroren» stellen (Rand und Naht bleiben). Returns
    ``(id, aufgehoben)``. **Abschnitt 2m (M1):** eine Zeile «Keine» mit gleichem ``ab_ts`` (A → «Keine» → B, B beginnt in der
    Stunde des Wechsels auf «Keine») wird weder wiederverwendet noch aufgehoben — sie bleibt als Geschichte gültig, ihre
    Spanne endet an der Zeile des Einzugs (``feld_bis_grenze.null_spannen``: leer)."""
    from backend.models.kanal import ART_SUM
    from backend.models.zuordnung_wechsel import (ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT, ANSATZ_SCHNITT, GRUND_FORTSETZUNG,
                                                  HERKUNFT_WECHSEL, ZuordnungWechsel)
    from backend.services.kanal.schreiber import _wertspalte
    from backend.services.snapshot.eingefroren import MARKE_TAG_T1_OHNE_WERT
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN, ART_HA

    ab = datetime.fromtimestamp(t1) + timedelta(hours=1)
    rows = list((await db.execute(select(ZuordnungWechsel).where(and_(
        ZuordnungWechsel.anlage_id == anlage_id, ZuordnungWechsel.sensor_key == key,
        ZuordnungWechsel.aufgehoben_durch.is_(None))))).scalars().all())
    zeile = next((r for r in rows if r.ab_ts == ab and (r.vorher or {}).get("art") == ART_EINGEFROREN
                  and not _ist_keine(r)), None)
    if zeile is None:
        vermerk = {MARKE_TAG_T1_OHNE_WERT: True} if await _tag_von_t1_ohne_wert(db, anlage_id, key, t1) else {}
        zeile = ZuordnungWechsel(
            anlage_id=anlage_id, sensor_key=key, erklaert_ts=jetzt, ab_ts=ab, eingetragen_ts=jetzt,
            vorher={"art": ART_EINGEFROREN, "frueher": frueher, **vermerk}, nachher={"art": ART_HA, "entity_id": eid},
            grund=GRUND_FORTSETZUNG, herkunft=HERKUNFT_WECHSEL, ansatz=ANSATZ_SCHNITT,
            stand_alt_ende=await _rand_alt(db, anlage_id, key, t1, wert_vor_t1),
            stand_neu_null=0.0 if art == ART_SUM else erste.get(_wertspalte(art)))
        db.add(zeile)
        await db.flush()
    n = 0
    for r in rows:
        if r.id == zeile.id:
            continue
        if r.ab_ts > ab or (r.ab_ts == ab and not _ist_keine(r)) or _offen_zu(r, eid):   # H1; 2m: «Keine» bleibt
            r.aufgehoben_durch = zeile.id
            n += 1
        else:
            if (r.vorher or {}).get("art") != ART_EINGEFROREN:
                # Entscheid Master (Halt-Punkt «frühere Zeilen»): eine frühere Zeile bleibt mit Rand und Naht, ihre Quelle davor
                # wird «eingefroren» — kein Leser gewinnt aus ihr einen Sensor zum Nachlesen; die Quelle bleibt für die Auskunft.
                r.vorher = {"art": ART_EINGEFROREN, "frueher": r.vorher}
            if r.ansatz in (ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT):
                r.ansatz = None     # H5 (b): eine offene Zeile aus 4.3.2 wartet nicht mehr — Naht ohne Rand, wie bisher
    return zeile.id, n


async def _tag_von_t1_ohne_wert(db: AsyncSession, anlage_id: int, key: str, t1: int) -> bool:
    """Abschnitt 2k (N3): der Vermerk an der Zeile — trägt die Tageszeile des Tags von T1 (der Tag, dessen Slots nur teils vor T1
    liegen; endet T1 um 23 Uhr, gibt es ihn nicht) VOR dem Einzug keinen Wert für das Feld (oder gibt es sie nicht), dann hat den
    Wert dort später der Einzug selbst geschrieben, und der Tag wird wegen dieses Felds nicht gehalten
    (``eingefroren.ohne_gespeichertes``). Gelesen wird nur die gespeicherte Tageszeile (``eingefroren._mit_tageswert``)."""
    from backend.services.snapshot.eingefroren import _mit_tageswert

    t = datetime.fromtimestamp(t1)
    return t.hour != 23 and not await _mit_tageswert(db, None, anlage_id, t.date(), [key])


def _ist_keine(r) -> bool:
    """Abschnitt 2m (M1): eine gültige Zeile «Keine» mit «bleiben» (``feld_bis_grenze.ist_keine_zeile``) — ``_zeile`` verwendet
    sie nie wieder und hebt sie bei gleichem ``ab_ts`` nicht auf."""
    from backend.services.snapshot.feld_bis_grenze import ist_keine_zeile

    return ist_keine_zeile(r)


def _offen_zu(r, eid: str) -> bool:
    """H5 (b): eine offene Zeile aus 4.3.2 zum zugeordneten Sensor beschreibt denselben Übergang wie der Einzug — ihr ``ab_ts``
    war vorläufig (das Ansetzen legte es erst fest: ``beide`` an T1, ``schnitt`` an die Stunde des Wechsels) ⇒ aufheben."""
    from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT

    return r.ansatz in (ANSATZ_OFFEN, ANSATZ_OFFEN_SCHNITT) and (r.nachher or {}).get("entity_id") == eid


async def _fremder_lauf(db: AsyncSession, anlage_id: int, key: str) -> Optional[str]:
    """Ein anderer offener Lauf am Feld, dessen Nachlauf (Füllen) aussteht (etwa ein Lauf «ansetzen» aus 4.3.2) — der Einzug
    wartet auf ihn (wie bis 4.3.2 das Ansetzen, ``WARTET_LAUF``), sonst schriebe der spätere Nachlauf über den Kanal ab T1."""
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import LAEUFT, PRAEFIX

    for row in (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all():
        z = row.value if isinstance(row.value, dict) else {}
        f = z.get("fuellen")
        if (z.get("status") == LAEUFT and z.get("anlage_id") == anlage_id and z.get("sensor_key") == key and isinstance(f, dict)
                and not f.get("erledigt") and not ist_nachlauf(f)):
            return row.key[len(PRAEFIX):]
    return None


async def _alle_aufheben(db: AsyncSession, anlage_id: int, key: str) -> int:
    """Entscheid H4: ohne Werte vor T1 gilt der Sensor für alle Zeit (Konzept §6 Nr. 9) — jede gültige Zeile des Felds wird
    aufgehoben. Es gibt keine Einzugs-Zeile, die sie aufhebt: die Zeile trägt ihre eigene ID («durch den Einzug aufgehoben»)."""
    from backend.models.zuordnung_wechsel import ZuordnungWechsel

    return (await db.execute(update(ZuordnungWechsel).where(and_(
        ZuordnungWechsel.anlage_id == anlage_id, ZuordnungWechsel.sensor_key == key,
        ZuordnungWechsel.aufgehoben_durch.is_(None))).values(aufgehoben_durch=ZuordnungWechsel.id))).rowcount


async def _ortszeiten_frei(db: AsyncSession, anlage_id: int, key: str, je_z: dict[str, float]) -> None:
    """Entscheid H9: vor dem Einfügen auch die Ortszeiten der neuen Stände selbst löschen (Herbst: T1 + 1 h hat dieselbe
    Ortszeit wie T1) — die spätere Zeile gewinnt, wie ``je_z`` sie hält."""
    await db.execute(text("DELETE FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND substr(zeitpunkt, 1, 16) "
                          "IN (SELECT value FROM json_each(:z))"),
                     {"a": anlage_id, "k": key, "z": json.dumps(sorted({z[:16] for z in je_z}))})


async def _staende_aus_kanal(db: AsyncSession, anlage_id: int, key: str, art: str, t1: int, zeilen: list[dict]) -> int:
    """Stände ab T1 + 1 h aus den gespiegelten Zeilen (Stand um z = Wert der Zeile, die um z endet; Ortszeit wie der Schreiber;
    Herbst-Doppelstunde: die spätere Zeile)."""
    from backend.services.kanal.schreiber import _wertspalte

    spalte = _wertspalte(art)
    await db.execute(text("DELETE FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND zeitpunkt > :z"),
                     {"a": anlage_id, "k": key, "z": datetime.fromtimestamp(t1).isoformat(sep=" ", timespec="microseconds")})
    je_z: dict[str, float] = {}
    for z in zeilen:
        if z.get(spalte) is not None:
            je_z[datetime.fromtimestamp(z["start_ts"] + _STUNDE).isoformat(sep=" ", timespec="microseconds")] = float(z[spalte])
    if je_z:
        await _ortszeiten_frei(db, anlage_id, key, je_z)
        await db.execute(text("INSERT INTO sensor_snapshots (anlage_id, sensor_key, zeitpunkt, wert_kwh, quelle) VALUES "
                              "(:a, :k, :z, :w, 'ha_statistics')"),
                         [{"a": anlage_id, "k": key, "z": z, "w": w} for z, w in je_z.items()])
    return len(je_z)


async def _schreibe(db: AsyncSession, anlage_id: int, key: str, kanal, eid: str, t1: int, neue: list[dict], versatz: float,
                    davor, jetzt: datetime, n_tage: int = 0) -> dict:
    """Schritt 5 in der Transaktion des Aufrufers."""
    from backend.models.kanal import FAMILIE_EINGEFROREN, FAMILIE_SPIEGEL, KanalNachfuellung, KanalQuelle, KanalStatistik
    from backend.services.kanal.schreiber import _zeilen_einfuegen

    from backend.services.kanal.nachfuellen import GRUND_EINZUG, _bestaetigter_beginn
    from backend.services.zuordnung_wechsel.uebernahme import spur

    erg: dict[str, Any] = {}
    beginn = await _bestaetigter_beginn(db, kanal.id)      # Entscheid H11: der Beginn der Statistik bleibt in der Marke
    mit_davor = davor is not None or bool((await db.execute(text(
        "SELECT 1 FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND zeitpunkt < :z LIMIT 1"),
        {"a": anlage_id, "k": key, "z": datetime.fromtimestamp(t1).isoformat(sep=" ")})).scalar())
    if mit_davor:
        erg["zeile"], erg["aufgehoben"] = await _zeile(db, anlage_id, key, t1, eid, kanal.art, neue[0],
                                                       _beschreibung(davor["quelle"] if davor else None), jetzt,
                                                       davor["wert"] if davor else None)
        erg["marke"] = (await db.execute(update(KanalQuelle).where(and_(
            KanalQuelle.kanal_id == kanal.id, KanalQuelle.gueltig_ab < t1, KanalQuelle.statistic_id.is_not(None),
            KanalQuelle.familie != FAMILIE_EINGEFROREN)).values(
            familie=FAMILIE_EINGEFROREN, statistic_id="eingefroren:" + KanalQuelle.statistic_id))).rowcount
    else:
        erg["aufgehoben"] = await _alle_aufheben(db, anlage_id, key)
        # Entscheid H13 (a): der Sensor gilt für alle Zeit — verworfene Quellen vor T1 (ihre Zeilen sind gelöscht) entfallen;
        # sonst erkennte ``kanal/lesen._ha_beginn_sql`` den Beginn der Statistik an T1 nicht und die erste Stunde fehlte.
        erg["verworfene_quellen"] = (await db.execute(delete(KanalQuelle).where(and_(
            KanalQuelle.kanal_id == kanal.id, KanalQuelle.gueltig_ab < t1, KanalQuelle.verworfen_ts.is_not(None))))).rowcount
    erg["kanal_geloescht"] = (await db.execute(delete(KanalStatistik).where(and_(
        KanalStatistik.kanal_id == kanal.id, KanalStatistik.start_ts >= t1)))).rowcount
    await db.execute(delete(KanalQuelle).where(and_(KanalQuelle.kanal_id == kanal.id, KanalQuelle.gueltig_ab >= t1)))
    db.add(KanalQuelle(kanal_id=kanal.id, gueltig_ab=t1, familie=FAMILIE_SPIEGEL, statistic_id=eid, offset=versatz))
    erg["kanal_neu"] = await _zeilen_einfuegen(db, neue)
    erg["staende_neu"] = await _staende_aus_kanal(db, anlage_id, key, kanal.art, t1, neue)
    if beginn and not beginn.startswith("eingefroren:"):
        beginn = "eingefroren:" + beginn       # die Quelle des Beginns ist jetzt eingefroren (``lesen._ha_beginn_sql``)
    if beginn and (await db.execute(select(KanalQuelle.gueltig_ab).where(and_(        # nur, solange es die Quelle vor T1 gibt
            KanalQuelle.kanal_id == kanal.id, KanalQuelle.statistic_id == beginn)).limit(1))).scalar() is None:
        beginn = None
    # Abschnitt 2k (N1): die Marke schließt auch das Nachfüllen aus den Ständen ab (``nachfuellen._schon_gefuellt``) — nach dem
    # Einzug schreibt es für das Feld nichts vor T1 und legt keine Quelle vor der ersten Quelle des Einzugs an.
    await db.merge(KanalNachfuellung(kanal_id=kanal.id, statistic_id=eid, abgeschlossen_ts=int(jetzt.timestamp()),
                                     ergebnis={"zeilen": len(neue), **({"einzug": t1} if mit_davor else {}),
                                               **({"beginn": beginn} if beginn else {}),
                                               "staende": {"zeilen": 0, "grund": GRUND_EINZUG},
                                               **spur(t1, eid, jetzt, n_tage, mit_davor)}))
    return erg


# ── Der Lauf ────────────────────────────────────────────────────────────────


async def _tage_vermerken(db: AsyncSession, anlage_id: int, key: str, tage: list[date]) -> None:
    """In der Transaktion des Einzugs: der Lauf vermerkt seine Tage und das erledigte Füllen (§8 Nr. 7, unterbrechbar). Endet der
    Prozess nach dem Commit, setzt der Lauf bei den Tagen fort — ein zweiter Einzug fände keine geänderte Stunde mehr und bildete
    keinen Tag neu (gemessen: Tageszeilen 29.–31.10. blieben 31,68 statt 28,82 / 26,4)."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import PRAEFIX

    for lauf, z in await _offene(db):
        if z.get("anlage_id") == anlage_id and z.get("sensor_key") == key:
            row = (await db.execute(select(Settings).where(Settings.key == PRAEFIX + lauf))).scalar_one()
            row.value = {**z, "tage": [d.isoformat() for d in tage], "fuellen": {**z["fuellen"], "erledigt": True}}
            flag_modified(row, "value")


def _pfad_anzeige(pfad: Path) -> str:
    """Nachtrag N6 (P2, Abnahme O2): der Pfad der Sicherung für die Anzeige — im Add-on liefert ``settings.database_path`` aus
    ``sqlite+aiosqlite:////data/eedc.db`` den Pfad ``//data/…`` (POSIX behält zwei führende Schrägstriche); angezeigt wird
    ``/data/…``. Die Herleitung selbst (``core/config.py``) und ihre Leser bleiben."""
    text_ = str(pfad)
    return "/" + text_.lstrip("/") if text_.startswith("//") else text_


async def _protokoll_update(db: AsyncSession, anlage_id: int, key: str, eid: str, t1: int, pfad: Path, n_tage: int) -> None:
    """L9: die Protokoll-Zeile des Einzugs beim Update (in der Transaktion des Einzugs)."""
    from backend.services.activity_service import log_activity

    from backend.services.snapshot.eingefroren import feld_namen

    ab = datetime.fromtimestamp(t1).strftime("%d.%m.%Y %H:%M")
    # Abschnitt 4a (H47): in Anwender-Sprache, das Feld mit seinem Namen (bis dahin «Einzug beim Update fertig», Kennung).
    await log_activity(kategorie="sensorwechsel", aktion="Update: Werte des zugeordneten Sensors übernommen",
                       details=f"{await feld_namen(db, anlage_id, [key])}: ab {ab} Uhr gelten die Werte von {eid} aus Home "
                               f"Assistant; {n_tage} Tage werden neu gebildet. Die ersetzten Werte sind gesichert unter "
                               f"{_pfad_anzeige(pfad)}",
                       anlage_id=anlage_id, db=db)


async def nachlauf(sitzungen, anlage_id: int, f: dict, *, ha_svc=None, jetzt: Optional[datetime] = None,
                   sicherung_ordner: Optional[Path] = None) -> dict:
    """Den Einzug ausführen (Nachlauf eines ``korrektur_lauf``). Wirft ``KorrekturNichtStartbar`` ohne Home Assistant bzw. ohne
    Statistik des Sensors und ``SicherungFehlgeschlagen`` — der Lauf bleibt dann offen. Returns die Mengen und ``tage``."""
    from backend.models.anlage import Anlage
    from backend.models.kanal import Kanal
    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.services.ha_statistik_rand import erste_zeile
    from backend.services.kanal import merken
    from backend.services.kanal.abgeleitet import verwerfe_ab
    from backend.services.kanal.konsistenz import abgeleitete_nachziehen
    from backend.services.kanal.korrektur import fuell_ende
    from backend.services.kanal.schreiber import _mengen_faktor, versatz as versatz_regel
    from backend.services.zuordnung_wechsel.korrektur import SATZ_NICHT_ERREICHBAR, KorrekturNichtStartbar
    from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen
    from backend.services.zuordnung_wechsel.zeitpunkt import vergiss

    key = f["key"]
    jetzt = (jetzt or datetime.now()).replace(microsecond=0)
    svc = ha_svc or get_ha_statistics_service()
    if not svc.is_available:
        raise KorrekturNichtStartbar(SATZ_NICHT_ERREICHBAR)
    async with sitzungen() as db:
        if await _fremder_lauf(db, anlage_id, key) is not None:
            raise KorrekturNichtStartbar(SATZ_FREMDER_LAUF)
        anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
        q = (await lade_wirksame_quellen(db, anlage)).get(key) or {}
        kanal = (await db.execute(select(Kanal).where(and_(Kanal.anlage_id == anlage_id, Kanal.key == key)))).scalar_one_or_none()
    if q.get("art") != ART_HA or not q.get("entity_id"):
        return {"einzug": "keine_ha_quelle", "tage": []}
    if kanal is None:
        return {"einzug": "kein_kanal", "tage": []}       # das Nachfüllen legt ihn an, mit der ganzen Statistik
    eid = q["entity_id"]
    bis_ts = fuell_ende(int(jetzt.timestamp()))
    erste = await asyncio.to_thread(erste_zeile, svc, eid, float(bis_ts))
    if erste is None:
        raise KorrekturNichtStartbar(SATZ_OHNE_STATISTIK.format(eid=eid))
    t1 = int(round(erste["start_ts"]))
    neue = await _ha_zeilen(svc, eid, kanal, t1, bis_ts)
    if not neue:
        raise KorrekturNichtStartbar(SATZ_OHNE_STATISTIK.format(eid=eid))
    async with sitzungen() as db:
        alt, davor = await _alte_zeilen(db, kanal.id, t1)
    bisher = davor["wert"] if davor else None
    meta = (await asyncio.to_thread(svc.get_stundenzeilen_mehrere, {eid: t1 - 1}, t1)).get(eid, (None, None))[0]
    faktor = 1.0 if kanal.art != "sum" or meta is None else (_mengen_faktor(meta) or 1.0)
    versatz = await versatz_regel(svc, kanal.art, bisher, eid, davor["start_ts"] if davor else None, faktor, neue[0])
    from backend.services.kanal.schreiber import _wertspalte

    sp = _wertspalte(kanal.art)
    neu_werte = [(z["start_ts"], float(z[sp]) + versatz) for z in neue if z.get(sp) is not None]
    stunden = geaenderte_stunden(_zuwaechse(alt, bisher), _zuwaechse(neu_werte, bisher))
    tage = tage_der_stunden(stunden, datetime.fromtimestamp(t1).date(), jetzt.date())
    async with sitzungen() as db:
        pfad, gesichert = await sichern(db, anlage_id, key, kanal.id, t1, tage, sicherung_ordner,
                                        lauf=await offener_lauf(db, anlage_id, key))
        await db.rollback()
    async with sitzungen() as db:
        erg = await _schreibe(db, anlage_id, key, kanal, eid, t1, neue, versatz, davor, jetzt, len(tage))
        await verwerfe_ab(db, anlage_id, t1)
        merken.invalidiere(anlage_id, db=db)
        vergiss(db, anlage_id)
        if f.get("anlass") == "update":
            await _protokoll_update(db, anlage_id, key, eid, t1, pfad, len(tage))
        await _tage_vermerken(db, anlage_id, key, tage)
        await db.commit()
    merken.invalidiere(anlage_id)
    abg = int(await abgeleitete_nachziehen(sitzungen, anlage_id, jetzt=jetzt) or 0)
    return {"einzug": "fertig", "t1": t1, "versatz": versatz, "stunden_geaendert": len(stunden), "sicherung": str(pfad),
            "gesichert": gesichert, "abgeleitet_neu": abg, **{k: v for k, v in erg.items() if k != "zeile"},
            "zeile": erg.get("zeile"), "tage": [d.isoformat() for d in tage]}
