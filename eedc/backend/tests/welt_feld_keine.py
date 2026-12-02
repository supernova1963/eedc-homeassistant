"""Welt «Ein Sensor je Feld» mit den Feldarten für «Keine» (Wallbox, PV, Wärmepumpe, Netzbezug, Gaszähler) — Helfer der Proben.

Aus ``test_ein_sensor_je_feld_keine.py`` ausgelagert (Test-Index Stufe 3, Phase B, 2.12.2026), damit eine Änderung an den Proben
jener Datei nicht alle Dateien in den Commit-Lauf zieht, die nur diese Welt brauchen. Beschreibung der Welt und der Regel: Docstring
von ``test_ein_sensor_je_feld_keine.py``; Stundenbetrieb: ``welt_stundenlauf.py``.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

WB, PV, PVK, WP, NB, GAS, WB_NEU = (P.WB, P.ALT, P.PVC, "sensor.wp", "sensor.netz_bezug", "sensor.gas", "sensor.wb_neu")
WECHSEL = datetime(2026, 11, 1, 10, 20)
GRENZE = datetime(2026, 11, 1, 11)
ENDE = datetime(2026, 11, 3, 3)
JETZT = ENDE + timedelta(minutes=20)
#: Kanalzeilen davor werden gelöscht ⇒ 27.–29.10. Tageszeilen-Tage, ab 30.10. Kanal-Tage.
KANAL_AB = datetime(2026, 10, 29, 23)
D28, D29, D30, D31, N01, N02 = (date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31),
                                date(2026, 11, 1), date(2026, 11, 2))
TAGE = [D28, D29, D30, D31, N01, N02]
#: Die geprüften Tage vor dem Wechsel: Tageszeilen-Tag 28.10., Kanal-Tage 30./31.10.
GEPRUEFT = (D28, D30, D31)

#: Feldart → (Feld-ID der Fläche, sensor_key, wie die Route den Wert zeigt (Komponenten-Schlüssel bzw. ``starts``), Wert je
#: Tag vor dem Wechsel = 24 × Rate).
FELDARTEN = {
    "pv_unter_mehreren": ("inv_energy_1_pv_erzeugung_kwh", "inv:1:pv_erzeugung_kwh", "pv_1", 14.4),
    "pv_einzig": ("inv_energy_1_pv_erzeugung_kwh", "inv:1:pv_erzeugung_kwh", "pv_1", 14.4),
    "wallbox": ("inv_energy_2_ladung_kwh", "inv:2:ladung_kwh", "wallbox_2", 31.68),
    "waermepumpe": ("inv_energy_4_stromverbrauch_kwh", "inv:4:stromverbrauch_kwh", "waermepumpe_4", 19.2),
    "netzbezug": ("basis_energy_netzbezug_kwh", "basis:netzbezug", "netzbezug", 21.6),
    "stand": ("inv_energy_9_zaehlerstand", "inv:9:zaehlerstand", "starts:zaehlerstand:9", 12.0),
}


async def _ohne_boerse(*_a, **_k):
    return None


async def welt(db, monkeypatch, *, einzig: bool = False, wb_neu_ab: datetime | None = None):
    from backend.models.investition import Investition

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {WB: (v, lambda _e: 1.32), PV: (v, lambda _e: 0.6), WP: (v, lambda _e: 0.8), NB: (v, lambda _e: 0.9),
              GAS: (v, lambda _e: 0.5), WB_NEU: (P.ep(wb_neu_ab) if wb_neu_ab else v, lambda _e: 1.1)}
    if not einzig:
        serien[PVK] = (v, lambda _e: 2.0)
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": WB, "pv": PV, **({} if einzig else {"pvk": PVK})}, mqtt=False)
    if einzig:
        await db.execute(text("delete from investitionen where id = 3"))
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=9, anlage_id=w.a.id, typ="sonstiges", bezeichnung="Gas", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WP}}}
    a.sensor_mapping["investitionen"]["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": GAS}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": NB}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(KANAL_AB)})
    await db.commit()
    for d in (date(2026, 10, 27), D28, D29):
        await P.aggregiere(w, WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(WECHSEL)
    w.ha_bis(P.ep(WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


async def nach_dem_update(w) -> list:
    """Nachtrag N2 (H63 = A): der Lauf der Start-Migration beim Update — die Welt trägt einen als Kanal-Tag geschriebenen Tag
    ohne Kanal-Deckung (26.10., die Kanalzeilen davor sind gelöscht), den eedc beim Update neu bildet; ohne ihn bildete ihn
    der Lauf der ersten Zuordnung in der Probe und «vorher» stünde vor dem Update. Returns: die neu gebildeten Tage."""
    from backend.services.kanal.umgelegte_tage import lauf_anlegen
    from backend.services.zuordnung_wechsel import korrektur_lauf

    async with w.sitzungen() as s:
        lauf = await lauf_anlegen(s, w.a.id)
    z = await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf) if lauf else None
    P.frisch(w)
    return list((z or {}).get("tage") or [])


async def pruefen(w, fid: str, body: dict) -> dict:
    from fastapi import HTTPException

    from backend.api.routes.datenquellen import QuelleSetRequest, pruefe_feld_quelle

    P.frisch(w)
    try:
        return await pruefe_feld_quelle(w.a.id, fid, QuelleSetRequest(**body), w.db)
    except HTTPException as e:
        return {"fehler": e.status_code, "detail": str(e.detail)}


async def setzen(w, fid: str, body: dict) -> dict:
    from fastapi import HTTPException

    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    P.frisch(w)
    try:
        r = await set_feld_quelle(w.a.id, fid, QuelleSetRequest(**body), w.db)
    except HTTPException as e:
        await w.db.rollback()
        P.frisch(w)
        return {"fehler": e.status_code, "detail": str(e.detail)}
    await P.laeufe()
    P.frisch(w)
    return r


async def sicht(w, zeig: str, tage=TAGE) -> dict:
    """Die Route ``/api/energie-profil/<a>/tage``: je Tag der Wert des Felds (Komponente bzw. Stand-Feld aus ``starts``)."""
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    rows = {t.datum: t for t in await get_tages_zusammenfassungen(w.a.id, min(tage), max(tage), w.db)}
    await w.db.rollback()
    merken.invalidiere(w.a.id)

    def wert(t):
        if t is None:
            return None
        if zeig.startswith("starts:"):
            _s, feld, inv = zeig.split(":")
            return P.r3(((t.komponenten_starts or {}).get(feld) or {}).get(inv))
        return P.r3((t.komponenten_kwh or {}).get(zeig))
    return {d: wert(rows.get(d)) for d in tage}


async def monat(w, jahr: int = 2026, m: int = 10) -> dict:
    """Die Route ``/api/energie-profil/<a>/monat``: alle Komponenten und die Bilanz des Monats."""
    from backend.api.routes.energie_profil.monat import get_monatsauswertung
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    mon = await get_monatsauswertung(w.a.id, jahr, m, 10, w.db)
    await w.db.rollback()
    merken.invalidiere(w.a.id)
    d = mon.model_dump() if hasattr(mon, "model_dump") else dict(mon)
    return json.loads(json.dumps(d, default=str))


async def tag_neu(w, d: date) -> dict:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("reaggregate_day"),
                                              params={"datum": d.isoformat()}), w.db)
        r = await execute(p.plan_id, w.db)
        await w.db.commit()
    except Exception as e:  # noqa: BLE001 — die Probe liest den Satz
        await w.db.rollback()
        P.frisch(w)
        return {"fehler": str(e)}
    await P.laeufe()
    P.frisch(w)
    return dict(r.operation_summary or {})


async def zeilen(w, key: str) -> list[tuple]:
    rows = (await w.db.execute(text(
        "select ab_ts, json_extract(vorher, '$.art'), json_extract(vorher, '$.frueher.art'), json_extract(nachher, '$.art'), "
        "grund, aufgehoben_durch is null from zuordnung_wechsel where anlage_id = :a and sensor_key = :k order by id"),
        {"a": w.a.id, "k": key})).all()
    await w.db.rollback()
    return [(str(r[0])[:16], r[1], r[2], r[3], r[4], bool(r[5])) for r in rows]


async def quellen(w, key: str) -> list[tuple]:
    rows = (await w.db.execute(text(
        "select q.familie, q.statistic_id from kanal_quelle q join kanal k on k.id = q.kanal_id where k.anlage_id = :a and "
        "k.key = :k order by q.gueltig_ab"), {"a": w.a.id, "k": key})).all()
    await w.db.rollback()
    return [tuple(r) for r in rows]


async def _keine_sperre(*_a, **_k):
    return {}, {}


def nur_grenze_fehlt(m) -> None:
    """Sprengsatz «Grenze fehlt», die Sperre H20 bleibt: die Werkbank lehnt «Tag neu aggregieren» des Tageszeilen-Tags ab
    (der Neu-Aufbau ließe das Feld weg)."""
    import backend.services.snapshot.feld_bis_grenze as G

    m.setattr(G, "mapping_am_tag", lambda mapping, _g, _d: mapping or {})
    m.setattr(G, "felder_bis_grenze", lambda _m, _g: {})


def grenze_fehlt(m) -> None:
    """Sprengsatz «Grenze fehlt in der Auswahl»: die eine Regel ohne Wirkung. Die letzte Sperre am Schreibpunkt (H20,
    ``eingefroren.sperre_vor_t1``) nimmt er mit zurück — sie hielte den gespeicherten Wert des Stand-Felds sonst (gemessen:
    12,0 bleibt), und die Probe soll ihren eigenen Mechanismus treffen (wie ``test_ein_sensor_je_feld_proben.ohne_sperre_h20``)."""
    import backend.services.snapshot.eingefroren as EF
    import backend.services.snapshot.feld_bis_grenze as G

    async def _keine(*_a, **_k):
        return {}, {}
    m.setattr(G, "mapping_am_tag", lambda mapping, _g, _d: mapping or {})
    m.setattr(G, "felder_bis_grenze", lambda _m, _g: {})
    m.setattr(EF, "_gesperrte_felder", _keine)
