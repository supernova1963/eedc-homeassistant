"""Kanal-Tage, die ihre Deckung verloren haben, neu bilden (Ein Sensor je Feld, Nachtrag N2, Entscheid Master H63 = A,
26.11.2026).

**Anlass (gemessen 2t-N, Lab Anl. 6):** der 18.11. wurde als Kanal-Tag geschrieben (Mengen-Weiche: die Tageszeile trägt die
Mengen der Gruppen mit Wahl ``kanal`` nicht). Am 21.11. kam Modul 58 mit Anschaffung 01.09. dazu, sein Kanal beginnt
18.11. 22:00 ⇒ der 18.11. hat seither Wahl ``bestand`` (``inv:58 beginnt_nach_von``), die Tageszeile trägt keine Mengen ⇒ jedes
Feld «—», auch die vom Kanal voll getragenen. v4.3.2 zeigt dasselbe (gemessen am HEAD-Schnappschuss).

**Regel (H63 = A):** legt eine neue oder geänderte Investition bzw. Zuordnung frühere Kanal-Tage zu Bestandstagen um, werden
genau diese Tage neu gebildet — der Weg der Mengen-Weiche («verliert ein Tag seine Kanal-Deckung, schreibt die nächste
Aggregation wieder Mengen», ``energie_profil/mengen_weiche.py``) bekommt seinen Auslöser.

* **Welche Tage** (``umgelegte_tage``): abgeschlossene Tage, deren Tageszeile die Herkunft ``auto:kanal_tag`` trägt (die
  Weiche hat die Mengen ihrer Gruppen nicht geschrieben, ``gruppen`` im Eintrag) und an denen heute eine dieser Gruppen nicht
  mehr Wahl ``kanal`` hat. Ein Tag, dessen Bilanz bewusst leer ist (der Anwender hat die Werte verworfen bzw. gelöscht,
  ``bilanz_leser.GRUND_BEWUSST_LEER``), bleibt leer.
* **Der Lauf** (vorhanden: ``zuordnung_wechsel/korrektur_lauf``, Art ``ART``, ohne Feld): angelegt in der Transaktion der
  Änderung (``lauf_anlegen`` — Investition anlegen, ändern, löschen; jede Zuordnung über ``verzeichnen.verzeichne``), nur wenn
  die Anlage Kanal-Tage hat, noch kein Lauf dieser Art auf seinen Nachlauf wartet und die Erkennung im Stand der Änderung
  mindestens einen Tag findet (Abschnitt 4a, Punkt 0: eine Änderung ohne betroffenen Tag hinterlässt keinen Lauf). Ausgeführt vom Stundenlauf
  (``offene_anstossen``) bzw. nach dem Start — nach dem Schreiben der Kanäle, damit ein neuer Kanal angelegt ist. Der Nachlauf
  bestimmt die Tage erst, wenn alles bereit ist, sonst bleibt der Lauf offen und wartet (``KorrekturNichtStartbar``): Home
  Assistant eingerichtet, aber nicht erreichbar · ein Kanal der Anlage ist noch nicht aus Home Assistant gefüllt (ohne
  Nachfüll-Marke für seine heutige Entität) · ein anderer Lauf der Anlage läuft. Gebildet wird über ``korrektur_lauf._ein_tag``
  (derselbe Weg wie «Tag neu aggregieren», Wetter und Börsenpreis bleiben).
* **Beim Update** (``NAME``, Start-Migration): je Anlage mit Kanal-Tagen, an der die Erkennung Tage findet, derselbe Lauf,
  ohne Home Assistant angelegt — für Bestände, die die Lage schon tragen.

Ohne Home Assistant (nicht eingerichtet, MQTT/Standalone) läuft der Lauf sofort; der Tag zeigt danach, was gespeichert ist.

**Nachtrag N7 (H81 = A):** derselbe Lauf bildet nach einer **ersten Zuordnung** eines HA-Sensors an ein Feld ohne eigene Werte die
vorhandenen Tage ab T1 des Sensors neu (``zuordnung_wechsel/erste_zuordnung.py``; die Felder stehen im Nachlauf unter ``erste``).

**Nachtrag N4 (H69 = Weg (b)):** gibt der Weg über Home Assistant für einen Tag nichts zurück (HA führt nicht für jedes Feld
Statistik), bildet der Lauf ihn aus den gespeicherten Stundenwerten (``aus_gespeicherten_stunden`` →
``umgelegte_tage_bilden.bilden``) — genau diesen Tag; geht auch das nicht, steht er mit Grund unter ``fehler``. Das Protokoll
nennt die so gebildeten Tage und das Feld, das dort ab seinem ersten gespeicherten Stand zählt, mit Namen.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import String, and_, cast, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

NAME = "ein_sensor_je_feld_umgelegte_tage"
#: Art des Laufs und seines Nachlaufs (``korrektur_lauf``, Zustand ``fuellen``).
ART = "umgelegte_tage"
SATZ_KANAELE_OFFEN = "eedc füllt die Werte eines Geräts noch aus Home Assistant — die Tage werden danach neu gebildet."
SATZ_ANDERER_LAUF = "Ein anderer Lauf dieser Anlage ist noch nicht fertig — die Tage werden danach neu gebildet."


def _ist_kanal_eintrag(e: Any) -> bool:
    """Ein Herkunfts-Eintrag eines Kanal-Tags — auch eines Tags, den der Lauf aus den gespeicherten Stundenwerten geschrieben
    hat und dessen übrige Gruppen weiter aus den Kanälen kommen (Nachtrag N4, ``gruppen`` im Eintrag)."""
    from backend.services.snapshot.boundary_range import TZ_QUELLE_GESPEICHERT, TZ_QUELLE_KANAL

    return isinstance(e, dict) and (e.get("source") == TZ_QUELLE_KANAL
                                    or (e.get("source") == TZ_QUELLE_GESPEICHERT and bool(e.get("gruppen"))))


def _kanal_tag_gruppen(prov: Any) -> Optional[frozenset[str]]:
    """Die Gruppen, deren Mengen die Weiche an einem Kanal-Tag leer gelassen hat (``None``: keine Kanal-Tag-Zeile)."""
    if not isinstance(prov, dict):
        return None
    eintraege = [e for e in prov.values() if _ist_kanal_eintrag(e)]
    return frozenset(g for e in eintraege for g in (e.get("gruppen") or ())) if eintraege else None


def _herkunft_bedingung():
    """Die Tageszeilen, die eine Kanal-Tag-Herkunft tragen können (Vorauswahl in SQL, ``_kanal_tag_gruppen`` entscheidet)."""
    from sqlalchemy import or_

    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.snapshot.boundary_range import TZ_QUELLE_GESPEICHERT, TZ_QUELLE_KANAL

    text = cast(TagesZusammenfassung.source_provenance, String)
    return or_(text.like(f"%{TZ_QUELLE_KANAL}%"), text.like(f"%{TZ_QUELLE_GESPEICHERT}%"))


async def _kanal_tag_zeilen(db: AsyncSession, anlage_id: int) -> dict[date, frozenset[str]]:
    """``{datum: Gruppen}`` der Tageszeilen der Anlage mit Herkunft ``auto:kanal_tag``."""
    from backend.models.tages_energie_profil import TagesZusammenfassung

    rows = (await db.execute(select(TagesZusammenfassung.datum, TagesZusammenfassung.source_provenance).where(and_(
        TagesZusammenfassung.anlage_id == anlage_id, _herkunft_bedingung())))).all()
    out = {}
    for datum, prov in rows:
        g = _kanal_tag_gruppen(prov)
        if g is not None:
            out[datum] = g
    return out


def _umgelegt(tag, gruppen: frozenset[str]) -> bool:
    """Hat eine der Gruppen heute nicht mehr Wahl ``kanal`` — und ist der Tag nicht bewusst leer?"""
    from backend.services.kanal.bilanz_leser import GRUND_BEWUSST_LEER
    from backend.services.kanal.quellenwahl import QUELLE_KANAL
    from backend.services.kanal.stunden_leser import GRUPPE_BILANZ

    bilanz = tag.wahlen.get(GRUPPE_BILANZ)
    if bilanz is not None and GRUND_BEWUSST_LEER in (bilanz.gruende or {}).values():
        return False
    return any(tag.wahlen.get(g) is None or tag.wahlen[g].quelle != QUELLE_KANAL for g in (gruppen or {GRUPPE_BILANZ}))


async def umgelegte_tage(db: AsyncSession, anlage_id: int, *, jetzt: Optional[int] = None) -> list[date]:
    """Die abgeschlossenen Kanal-Tag-Zeilen der Anlage, deren Gruppen heute nicht mehr aus dem Kanal kommen (Modul-Docstring).
    Gelesen je Monat über ``kanal_stundentage`` (ein Stapel je Gruppe und Monat)."""
    from backend.services.kanal import bilanz_leser, merken
    from backend.services.kanal.stunden_leser import kanal_stundentage

    jetzt = bilanz_leser.uhr() if jetzt is None else int(jetzt)
    kandidaten = {d: g for d, g in (await _kanal_tag_zeilen(db, anlage_id)).items() if merken.abgeschlossen(d, jetzt)}
    out: list[date] = []
    monate = sorted({(d.year, d.month) for d in kandidaten})
    for j, m in monate:
        von = date(j, m, 1)
        bis = (von + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        tage = await kanal_stundentage(db, anlage_id, von, bis, jetzt=jetzt)
        out += [d for d in sorted(kandidaten) if von <= d <= bis and d in tage and _umgelegt(tage[d], kandidaten[d])]
    return out


async def _hat_kanal_tage(db: AsyncSession, anlage_id: int) -> bool:
    from backend.models.tages_energie_profil import TagesZusammenfassung

    return (await db.execute(select(TagesZusammenfassung.id).where(and_(
        TagesZusammenfassung.anlage_id == anlage_id, _herkunft_bedingung())).limit(1))).first() is not None


async def _laeufe_der_anlage(db: AsyncSession, anlage_id: int) -> list[tuple[str, dict]]:
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import LAEUFT, PRAEFIX

    rows = (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all()
    return [(r.key[len(PRAEFIX):], r.value) for r in rows if isinstance(r.value, dict)
            and r.value.get("status") == LAEUFT and r.value.get("anlage_id") == anlage_id]


async def _erkennung_findet_tage(db: AsyncSession, anlage_id: int) -> bool:
    """Abschnitt 4a, Punkt 0: findet die Erkennung im Stand der Sitzung (die Änderung ist geflusht) mindestens einen Tag?
    Ohne betroffenen Tag hinterlässt eine Änderung keinen Lauf und keinen Protokoll-Eintrag. Die gemerkten Tage der Anlage
    werden davor und danach verworfen (und beim ``commit`` der Sitzung noch einmal), damit die Erkennung die Änderung sieht
    und kein Leser ihren Zwischenstand behält."""
    from backend.services.kanal import merken

    await db.flush()
    merken.invalidiere(anlage_id)
    try:
        return bool(await umgelegte_tage(db, anlage_id))
    finally:
        merken.invalidiere(anlage_id, db=db)


async def _erste_dazu(db: AsyncSession, lauf: str, erste: list[dict]) -> None:
    """Nachtrag N7: die Felder einer ersten Zuordnung in den Nachlauf eines wartenden Laufs dieser Art."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel import erste_zuordnung
    from backend.services.zuordnung_wechsel.korrektur_lauf import PRAEFIX

    row = (await db.execute(select(Settings).where(Settings.key == PRAEFIX + lauf))).scalar_one()
    f = dict(row.value["fuellen"])
    f[erste_zuordnung.SCHLUESSEL] = erste_zuordnung.vereinigen(f.get(erste_zuordnung.SCHLUESSEL), erste)
    row.value = {**row.value, "fuellen": f}
    flag_modified(row, "value")
    await db.flush()


async def lauf_anlegen(db: AsyncSession, anlage_id: int, *, erste: Optional[list[dict]] = None) -> Optional[str]:
    """In der Transaktion einer Änderung an Investition oder Zuordnung: den Lauf anlegen (nicht starten — der Stundenlauf führt
    ihn nach dem Schreiben der Kanäle aus). Nichts, wenn die Anlage keine Kanal-Tage hat, schon ein Lauf dieser Art auf
    seinen Nachlauf wartet (er bestimmt die Tage erst, wenn er läuft) oder die Erkennung keinen Tag findet (Abschnitt 4a,
    Punkt 0: auch beim Update). Returns: die Kennung des Laufs bzw. ``None``.

    **Nachtrag N7 (H81 = A):** ``erste`` — die Felder einer ersten Zuordnung eines HA-Sensors (``erste_zuordnung.felder``). Hat
    die Anlage Tage, legt die Zuordnung den Lauf auch ohne Kanal-Tage an (bzw. gibt die Felder dem wartenden Lauf mit); der
    Nachlauf bildet dann auch die vorhandenen Tage ab T1 des Sensors neu. Ohne Tage (Neueinrichtung) nichts."""
    from backend.services.zuordnung_wechsel import erste_zuordnung, korrektur_lauf

    if anlage_id is None:
        return None
    if erste and not await erste_zuordnung.hat_tage(db, anlage_id):
        erste = None
    if not erste and not await _hat_kanal_tage(db, anlage_id):
        return None
    for lauf, z in await _laeufe_der_anlage(db, anlage_id):
        f = z.get("fuellen")
        if ist_nachlauf(f) and not f.get("erledigt"):
            if erste:
                await _erste_dazu(db, lauf, erste)
            return None
    if not erste and not await _erkennung_findet_tage(db, anlage_id):
        return None
    lauf = uuid.uuid4().hex[:12]
    await korrektur_lauf.anlegen(db, lauf, anlage_id, "", [], fuellen={
        "art": ART, "lauf": lauf, "erledigt": False, **({erste_zuordnung.SCHLUESSEL: erste} if erste else {})}, art=ART)
    return lauf


async def migriere(session: AsyncSession) -> dict[str, Any]:
    """Die Start-Migration: je Anlage mit Kanal-Tagen einen Lauf anlegen (ohne Home Assistant). Commit macht ``_apply_once``."""
    from backend.models.anlage import Anlage

    laeufe = 0
    for anlage_id in (await session.execute(select(Anlage.id).order_by(Anlage.id))).scalars().all():
        if await lauf_anlegen(session, anlage_id) is not None:
            laeufe += 1
    logger.info("Umgelegte Kanal-Tage: %d Läufe angelegt", laeufe)
    return {"laeufe": laeufe}


def ist_nachlauf(f: Any) -> bool:
    return isinstance(f, dict) and f.get("art") == ART


async def _bereit(db: AsyncSession, anlage_id: int, eigener: Optional[str]) -> None:
    """Wirft ``KorrekturNichtStartbar``, solange ein anderer Lauf der Anlage läuft oder ein Kanal noch nicht gefüllt ist."""
    from backend.models.anlage import Anlage
    from backend.services.kanal.nachfuellen import _marken, _ziele
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.zuordnung_wechsel.korrektur import KorrekturNichtStartbar

    if any(lauf != eigener and not ist_nachlauf(z.get("fuellen")) for lauf, z in await _laeufe_der_anlage(db, anlage_id)):
        raise KorrekturNichtStartbar(SATZ_ANDERER_LAUF)
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
    marken = await _marken(db, anlage_id)
    stunde = datetime.fromtimestamp(uhr()).replace(minute=0, second=0, microsecond=0)
    for ziel in await _ziele(db, anlage, stunde):
        kid, sid = marken.get(ziel.key, (None, None))
        if kid is not None and sid != ziel.eid:
            raise KorrekturNichtStartbar(SATZ_KANAELE_OFFEN)


async def nachlauf(sitzungen, anlage_id: int, f: dict, *, ha_svc=None) -> dict[str, Any]:
    """Die Tage bestimmen (``tage`` geht in den Zustand des Laufs; ``korrektur_lauf.tage_neu_bilden`` bildet sie). Home
    Assistant eingerichtet, aber nicht erreichbar, oder noch nicht bereit ⇒ ``KorrekturNichtStartbar`` (der Lauf bleibt offen)."""
    from backend.services.kanal import merken
    from backend.services.zuordnung_wechsel import erste_zuordnung
    from backend.services.zuordnung_wechsel.korrektur import ha_dienst

    ha_dienst(ha_svc)
    async with sitzungen() as db:
        await _bereit(db, anlage_id, f.get("lauf"))
        merken.invalidiere(anlage_id)
        tage = await umgelegte_tage(db, anlage_id)
        # Nachtrag N7 (H81 = A): erste Zuordnung — die vorhandenen Tage ab T1 des Sensors, die Spur in die Marke.
        ab_t1, spuren = await erste_zuordnung.tage(db, anlage_id, f.get(erste_zuordnung.SCHLUESSEL), ha_svc=ha_svc)
        if spuren:
            await erste_zuordnung.spuren_in_die_marke(db, anlage_id, spuren)
            await db.commit()
    if spuren:     # Nachtrag N9: die abgeleiteten Kanäle ab T1 aus dem neuen Sensor (dieselben Bausteine wie der Einzug)
        await _abgeleitete_ab(sitzungen, anlage_id, min(int(s["t1"]) for s in spuren))
    alle = sorted(set(tage) | set(ab_t1))
    return {"tage": [d.isoformat() for d in alle], "umgelegt": len(tage),
            **({erste_zuordnung.SCHLUESSEL: spuren} if f.get(erste_zuordnung.SCHLUESSEL) is not None else {})}


async def _abgeleitete_ab(sitzungen, anlage_id: int, t1: int) -> int:
    """Nachtrag N9 (Regel Gernot 28.11.2026, zweite Hälfte): nach einer ersten Zuordnung mit Statistik vor der Zuordnung die
    abgeleiteten Kanäle der Anlage ab T1 verwerfen und neu schreiben (PV-Anteil der Heimladung, Strom je Betriebsart, Kosten) —
    sonst blieben Stunden, die ohne das neue Feld gerechnet sind (gemessen: der PV-Anteil der Wallbox ab T1 0,0 statt 0,62 je
    Stunde nach der ersten Zuordnung des Netzbezugs). Wie beim Einzug (``einzug.py``: ``verwerfe_ab`` und
    ``konsistenz.abgeleitete_nachziehen``). Returns: neu geschriebene Zeilen."""
    from backend.services.kanal import merken
    from backend.services.kanal.abgeleitet import verwerfe_ab
    from backend.services.kanal.konsistenz import abgeleitete_nachziehen

    async with sitzungen() as db:
        await verwerfe_ab(db, anlage_id, t1)
        merken.invalidiere(anlage_id, db=db)
        await db.commit()
    merken.invalidiere(anlage_id)
    return int(await abgeleitete_nachziehen(sitzungen, anlage_id, jetzt=datetime.now()) or 0)


async def aus_gespeicherten_stunden(sitzungen, anlage_id: int, tag: date, quelle: str,
                                    gespeichert: Optional[list]) -> None:
    """Nachtrag N4 (H69 = Weg (b)): der Weg über Home Assistant hat den Tag nicht gebildet (``quelle``: sein Grund) — eedc
    bildet ihn aus den gespeicherten Stundenwerten (``umgelegte_tage_bilden.bilden``) und vermerkt Tag und Felder in
    ``gespeichert`` (für das Protokoll). Geht auch das nicht, wirft es ``LaufTagNichtGebildet`` mit Grund."""
    from backend.services.kanal import umgelegte_tage_bilden as UB
    from backend.services.zuordnung_wechsel.korrektur_lauf import SATZ_NICHT_GEBILDET, LaufTagNichtGebildet

    try:
        geb = await UB.bilden(sitzungen, anlage_id, tag)
    except UB.NichtAusGespeichertem as e:
        async with sitzungen() as db:
            from backend.services.snapshot.eingefroren import feld_namen

            # ein abgeleiteter Kanal («abgeleitet:<Feld>») trägt den Namen seines Felds
            keys = dict.fromkeys(k.split(":", 1)[1] if k.startswith("abgeleitet:") else k for k in e.felder if k)
            namen = await feld_namen(db, anlage_id, list(keys))
        raise LaufTagNichtGebildet(SATZ_NICHT_GEBILDET.format(
            grund=f"{quelle}; nicht für jede Stunde gespeichert: {namen}" if namen else quelle)) from None
    if geb is None:
        raise LaufTagNichtGebildet(SATZ_NICHT_GEBILDET.format(grund=quelle))
    if gespeichert is not None:
        gespeichert.append({"tag": tag.isoformat(), "felder": list(geb.felder)})


def _tage_text(tage: list[date]) -> str:
    return f"{', '.join(d.strftime('%d.%m.%Y') for d in tage[:10])}{' …' if len(tage) > 10 else ''}"


async def _feld_namen(db, anlage_id: int, keys) -> str:
    from backend.services.snapshot.eingefroren import feld_namen

    return await feld_namen(db, anlage_id, keys)


async def protokoll(db: AsyncSession, anlage_id: int, z: dict) -> None:
    """Nachtrag N3 (R6): nach dem Lauf die Protokoll-Zeile — sie zählt nur die gebildeten Tage; die Tage, die der Lauf
    nicht bilden konnte, nennt sie mit dem Hinweis auf den Grund (er steht im Zustand des Laufs, ``fehler``)."""
    from backend.services.activity_service import log_activity

    alle = [date.fromisoformat(t) for t in z.get("tage") or []]
    nicht = {f.get("tag") for f in z.get("fehler") or [] if isinstance(f, dict) and f.get("tag")}
    aus_gespeichert = {g["tag"]: g.get("felder") or [] for g in z.get("gespeichert") or [] if isinstance(g, dict)}
    gebildet = [d for d in alle if d.isoformat() not in nicht and d.isoformat() not in aus_gespeichert]
    gespeichert = [d for d in alle if d.isoformat() not in nicht and d.isoformat() in aus_gespeichert]
    offen = [d for d in alle if d.isoformat() in nicht]
    if not alle:
        return
    teile = [f"{_tage_text(gebildet)} — ein Gerät oder eine Zuordnung gilt jetzt schon für diese Tage; eedc hat sie mit "
             "den Werten aller Geräte neu gebildet"] if gebildet else []
    if gespeichert:
        felder = sorted({k for d in gespeichert for k in aus_gespeichert[d.isoformat()]})
        namen = await _feld_namen(db, anlage_id, felder) if felder else ""
        teile.append(f"{_tage_text(gespeichert)} — ein Gerät oder eine Zuordnung gilt jetzt schon für diese Tage; Home "
                     "Assistant hat für sie nicht für jedes Gerät Werte, eedc hat sie aus den gespeicherten Stundenwerten "
                     "gebildet und zeigt dort die Werte der übrigen Geräte"
                     + (f"; {namen} zählt dort, was eedc für das Feld gespeichert hat (vor dem ersten gespeicherten Wert "
                        "nichts)" if namen else ""))
    if offen:
        teile.append(f"nicht gebildet: {_tage_text(offen)} — für sie hat eedc weder für jede Stunde gespeicherte Werte "
                     "noch Werte aus Home Assistant")
    details = "; ".join(teile)
    gebildet = gebildet + gespeichert
    await log_activity(kategorie="energieprofil", aktion=f"{len(gebildet)} Tage neu gebildet", details=details,
                       anlage_id=anlage_id, db=db)


__all__ = ["ART", "NAME", "aus_gespeicherten_stunden", "ist_nachlauf", "lauf_anlegen", "migriere", "nachlauf", "umgelegte_tage"]
