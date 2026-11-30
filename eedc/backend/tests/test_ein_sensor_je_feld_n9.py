"""«Ein Sensor je Feld», Nachtrag N9 — **eine Quellen-Änderung löscht und bildet alle abgeleiteten Werte neu** (Regel Gernot
28.11.2026: «Es müssen selbstverständlich auch alle aus einem geänderten Sensor gebildeten Werte gelöscht und auf Basis des neuen
Sensors neu gebildet werden» — «für alle anderen Quellen-Änderungen» auch). Die geschlossene Probe Feldart × Weg × Speicher.

**Feldarten** kommen aus der Registry (``kanal/katalog.zuweisungen``: jedes Zähler- und Stand-Feld mit Spiegel/Mitschrift); jede
ist in ``KLASSE`` einer Feldart mit eigenem Schreibweg in einen abgeleiteten Speicher zugeordnet — ein neues Feld ohne Zeile ist
rot (``test_jedes_feld_der_registry_hat_eine_feldart``). Je Feldart steht ein Vertreter in der Welt (``FELDARTEN``).

**Wege mit Löschen** (Hälfte 1): W1 Quelle ändern mit «Daten vor der Änderung löschen» · W3 «Keine» mit «löschen» · W6a Werkbank
«Werte vor dem Sensorbeginn verwerfen» (Werkbank-Form ohne Einzug) · W6b dieselbe Operation mit behaltenen Werten («Behaltene
Werte löschen») · W6c Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» (W7, der Befund-Knopf «Werte löschen», öffnet
dieselbe Operation). **Maß:** zwei Welten, die sich nur in den gelöschten Werten unterscheiden (der frühere Sensor zählt einmal
gleichmäßig, einmal nur jede zweite Stunde doppelt) — nach dem Weg und seinem Nachlauf trägt kein Speicher und keine Sicht
einen Unterschied (``speicher``: A1 Ladeblöcke · A2/A3 Stundenzeilen · A4–A6 Tageszeilen mit Kennzahlen und
``emob_ladung_*_abgeleitet_kwh`` · A7/A8 Kanäle und abgeleitete Kanäle als Zuwachs je Stunde · A9/A10 Stände als Zuwachs ·
A12/A13 Monats-Rollup und Lauf-Schlüssel der Gerätemonate; Sicht: Tage, Monatsauswertung, *Cockpit → Monat*).

**Wege ohne Löschen** (Hälfte 2): W2 Quelle ändern mit «Bisherige Werte bleiben» auf einen HA-Sensor mit Statistik vor dem
Wechsel · W4 erste Zuordnung eines leeren Felds. **Maß:** die Vergleichswelt, in der der neue Sensor von Anfang an zugeordnet
ist — ab der ersten Stunde des neuen Sensors gleicht jeder aus Werten gebildete Speicher (A1–A8, A12/A13; die Stände A9/A10
sind Rohwerte der Quelle) und jede Sicht ihr; davor bleibt alles, wie es vor dem Weg war.

Die Datei liest keine Wanduhr (stehende Uhr) und hat keine Zeitumstellung im Zeitraum der Welt.

Schwesterdateien: test_ein_sensor_je_feld_keine.py (Welt-Helfer, «Keine»), test_ein_sensor_je_feld_2l.py (Wallbox und E-Auto,
Ladeblöcke), test_ein_sensor_je_feld_feldarten.py und test_fix433_feldarten_zusammensetzung.py (Proben je Feldart an einzelnen
Speichern), test_sensorwechsel_wegb_loeschen_proben.py (Welt).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

START = datetime(2026, 10, 30)
#: Wechsel A → B «bleiben» für die Werkbank-Wege (W6a/W6b); die Statistik von B beginnt um T1.
T_B, T1 = datetime(2026, 10, 31, 10, 20), datetime(2026, 10, 31, 4)
WECHSEL = datetime(2026, 11, 1, 10, 20)
#: Werkbank «vor einem Zeitpunkt» (W6c): in den behaltenen Werten von A vor T1 — Werte innerhalb der Statistik in Home
#: Assistant verwirft die Operation nicht (``verwerfen_vor_zeitpunkt``, Matrix H1).
T_ZEIT = datetime(2026, 10, 30, 10)
ENDE = datetime(2026, 11, 2, 3)
JETZT = ENDE + timedelta(minutes=20)
TAGE = [date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1)]


@dataclass(frozen=True)
class Feldart:
    """Der Vertreter einer Feldart in der Welt."""

    key: str            # sensor_key
    fid: str            # Feld-ID der Fläche
    alt: str            # Sensor A
    neu: str            # Sensor B
    rate: float         # kWh je Stunde (A und B)


FELDARTEN = {
    "eauto_heim_gesamt": Feldart("inv:5:ladung_kwh", "inv_energy_5_ladung_kwh", "sensor.ea", "sensor.ea_neu", 1.5),
    "wallbox": Feldart("inv:2:ladung_kwh", "inv_energy_2_ladung_kwh", "sensor.wb", "sensor.wb_neu", 1.32),
    "netz": Feldart("basis:netzbezug", "basis_energy_netzbezug_kwh", "sensor.netz_bezug", "sensor.netz_bezug_neu", 0.9),
    "pv": Feldart("inv:1:pv_erzeugung_kwh", "inv_energy_1_pv_erzeugung_kwh", "sensor.alt", "sensor.alt_neu", 0.6),
    "speicher": Feldart("inv:7:ladung_kwh", "inv_energy_7_ladung_kwh", "sensor.sp_lad", "sensor.sp_lad_neu", 0.5),
    "wp_strom": Feldart("inv:4:stromverbrauch_kwh", "inv_energy_4_stromverbrauch_kwh", "sensor.wp", "sensor.wp_neu", 0.8),
    "stand": Feldart("inv:9:zaehlerstand", "inv_energy_9_zaehlerstand", "sensor.gas", "sensor.gas_neu", 0.5),
    "tageswert": Feldart("inv:4:waerme_kwh", "inv_energy_4_waerme_kwh", "sensor.wp_waerme", "sensor.wp_waerme_neu", 2.4),
}

#: Die übrigen Sensoren der Welt (nie geändert).
DAZU = {"sensor.pv_kontrolle": 2.0, "sensor.einsp": 0.2, "sensor.sp_ent": 0.3}


def _gleich(r):
    return lambda _e: r


def _jede_zweite(r):
    return lambda e: 2 * r if (e // 3600) % 2 == 0 else 0.0


def _bis(fn_vor, fn_nach, t: datetime):
    g = P.ep(t)
    return lambda e: fn_vor(e) if e < g else fn_nach(e)


def _mapping_feld(a, key: str, eid: str | None) -> None:
    teile = key.split(":")
    cfg = {"strategie": "sensor", "sensor_id": eid} if eid else {"strategie": "keine"}
    if teile[0] == "basis":
        a.sensor_mapping.setdefault("basis", {})[teile[1]] = cfg
    else:
        a.sensor_mapping.setdefault("investitionen", {}).setdefault(teile[1], {}).setdefault("felder", {})[teile[2]] = cfg


async def welt(db, monkeypatch, art: str, *, fn_alt=None, alt_zugeordnet: bool = True, neu_ab: datetime | None = None,
               neu_von_anfang: bool = False, bis: datetime = WECHSEL):
    """Die Welt bis ``bis``: alle Feldarten mit Sensor A (``fn_alt`` für die Feldart ``art``); ``alt_zugeordnet`` ``False`` —
    das Feld ist leer; ``neu_von_anfang`` — das Feld trägt Sensor B von Anfang an (Vergleichswelt); ``neu_ab`` — Beginn der
    Statistik von B (sonst wie A)."""
    from backend.models.investition import Investition

    fa = FELDARTEN[art]
    v = P.ep(START) - 25 * P.STUNDE      # 28.10. 23:00 — der 29.10. ist ein voller Kanal-Tag (Werkbank W6c, Matrix H1)
    serien = {}
    for name, f in FELDARTEN.items():
        serien[f.alt] = (v, (fn_alt if name == art and fn_alt else _gleich(f.rate)))
    for eid, r in DAZU.items():
        serien[eid] = (v, _gleich(r))
    serien[fa.neu] = (P.ep(neu_ab) if neu_ab else v, _gleich(fa.rate))
    pv = FELDARTEN["pv"]
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": FELDARTEN["wallbox"].alt, "pv": pv.alt,
                                                    "pvk": "sensor.pv_kontrolle"}, mqtt=False)
    for i, typ, bez in ((4, "waermepumpe", "WP"), (5, "e-auto", "Auto"), (7, "speicher", "Speicher"), (9, "sonstiges", "Gas")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    for name, f in FELDARTEN.items():
        _mapping_feld(a, f.key, f.alt)
    _mapping_feld(a, "basis:einspeisung", "sensor.einsp")
    _mapping_feld(a, "inv:7:entladung_kwh", "sensor.sp_ent")
    if neu_von_anfang:
        _mapping_feld(a, fa.key, fa.neu)
    elif not alt_zugeordnet:
        _mapping_feld(a, fa.key, None)
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await betrieb(w, START, bis.replace(minute=0))
    P.UHR.stelle(bis)
    w.ha_bis(P.ep(bis.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


#: Der Oktober wird nach dem Nachtlauf des 01.11. abgeschlossen (Monatsdaten-Zeile mit festen Zahlen des Anwenders, dann
#: der Lauf des Monatsabschlusses: Rollup und Strom je Betriebsart) — A12/A13 tragen danach Werte aus den Tagen.
ABSCHLUSS = datetime(2026, 11, 1, 3)


async def abschluss_oktober(w) -> None:
    from backend.models.monatsdaten import Monatsdaten
    from backend.services.energie_profil.modus_split_schreiben import schreibe_modus_split_monat
    from backend.services.energie_profil.rollup import rollup_month

    P.frisch(w)
    w.db.add(Monatsdaten(anlage_id=w.a.id, jahr=2026, monat=10, einspeisung_kwh=10.0, netzbezug_kwh=50.0))
    await w.db.commit()
    await rollup_month(w.a.id, 2026, 10, w.db)
    await schreibe_modus_split_monat(w.db, w.a.id, 2026, 10)
    await w.db.commit()
    P.frisch(w)


async def betrieb(w, von: datetime, bis: datetime) -> None:
    """``P.betrieb_bis`` mit dem Abschluss des Oktobers nach der Stunde ``ABSCHLUSS``."""
    if von <= ABSCHLUSS <= bis:
        await P.betrieb_bis(w, von, ABSCHLUSS)
        await abschluss_oktober(w)
        von = ABSCHLUSS + timedelta(hours=1)
    if von <= bis:
        await P.betrieb_bis(w, von, bis)


async def nach_dem_weg(w) -> None:
    """Stunden- und Nachtläufe bis ``ENDE``, die Uhr steht danach auf ``JETZT``."""
    await betrieb(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(JETZT)
    P.frisch(w)



# ── Alle Speicher und die Sicht ──────────────────────────────────────────────────────────────────────────────────────


def _r(x):
    if isinstance(x, float):
        return round(x, 3)
    if isinstance(x, dict):
        return {k: _r(v) for k, v in sorted(x.items())}
    if isinstance(x, list):
        return [_r(v) for v in x]
    return x


def _js(x):
    if isinstance(x, str) and x[:1] in "[{":
        try:
            return _r(json.loads(x))
        except ValueError:
            return x
    return _r(x)


def _tag(x) -> date:
    """Tag eines Zeitwerts der Speicher (Epoche, ``YYYY-MM-DD…``-Text)."""
    if isinstance(x, (int, float)):
        return datetime.fromtimestamp(x).date()
    return date.fromisoformat(str(x)[:10])


def _monat(j: int, m: int) -> tuple[date, date]:
    from calendar import monthrange

    return date(j, m, 1), date(j, m, monthrange(j, m)[1])


async def _zeilen(w, sql: str) -> list:
    rows = (await w.db.execute(text(sql), {"a": w.a.id})).all()
    return [tuple(_js(v) for v in r) for r in rows]


def _zuwachs(rows: list[tuple], grenzen: dict, stand: bool) -> list[tuple]:
    """``(schlüssel, zeit, wert, …)`` je Schlüssel als Zuwachs zur Zeile davor — ohne Wert die erste Zeile je Schlüssel und je
    Kanal-Quelle (``grenzen``: Beginn der Quellen je Schlüssel; über einen Quellenwechsel hinweg ist die Differenz zweier
    Summen kein Wert, den eedc zeigt). ``stand``: die Zeit ist ein Ablesezeitpunkt (gehört zur Stunde davor)."""
    from bisect import bisect_right

    out, vor = [], {}
    for r in rows:
        k, t, v, *rest = r
        ts = t if isinstance(t, (int, float)) else P.ep(datetime.fromisoformat(str(t)[:19]))
        seg = bisect_right(grenzen.get(k, []), ts - 1 if stand else ts)
        d = None if (k, seg) not in vor or v is None or vor[(k, seg)] is None else round(v - vor[(k, seg)], 3)
        vor = {kk: vv for kk, vv in vor.items() if kk[0] != k}
        vor[(k, seg)] = v
        out.append((k, t, d, *rest))
    return out


#: Speicher → (SQL, Spalte der Zeit bzw. ``monat``, als Zuwachs?). A11 (Wechsel-Zeilen), A14 (Korrekturprofil, P6), A15–A18
#: (Zustand, Cache, Protokoll) sind keine Werte des Felds in einer Sicht.
SPEICHER = {
    "A1_ladebloecke": ("select investition_id, beginn, ende, kwh, pv_kwh, netz_kwh, speicher_kwh, stunden from emob_ladebloecke "
                       "where anlage_id = :a order by ende, investition_id", 2, False),
    "A2_stunden": ("select datum, stunde, pv_kw, verbrauch_kw, einspeisung_kw, netzbezug_kw, batterie_kw, waermepumpe_kw, "
                   "wallbox_kw, wp_starts_anzahl, wp_betriebsstunden, ueberschuss_kw, defizit_kw, komponenten, spannen from "
                   "tages_energie_profil where anlage_id = :a order by datum, stunde", 0, False),
    "A4_tage": ("select datum, komponenten_kwh, komponenten_starts, ueberschuss_kwh, defizit_kwh, peak_pv_kw, "
                "peak_netzbezug_kw, peak_einspeisung_kw, batterie_vollzyklen, performance_ratio, emob_ladung_pv_abgeleitet_kwh, "
                "emob_ladung_netz_abgeleitet_kwh, emob_ladung_speicher_abgeleitet_kwh, stunden_verfuegbar from "
                "tages_zusammenfassung where anlage_id = :a order by datum", 0, False),
    "A7_kanal": ("select k.key, s.start_ts, s.sum, s.mean from kanal_statistik s join kanal k on k.id = s.kanal_id where "
                 "k.anlage_id = :a order by k.key, s.start_ts", 1, True),
    "A9_staende": ("select sensor_key, zeitpunkt, wert_kwh from sensor_snapshots where anlage_id = :a order by sensor_key, "
                   "zeitpunkt", 1, True),
    "A10_mqtt": ("select energy_key, timestamp, value_kwh from mqtt_energy_snapshots where anlage_id = :a order by energy_key, "
                 "timestamp", 1, True),
    "A12_monat": ("select jahr, monat, ueberschuss_kwh, defizit_kwh, batterie_vollzyklen, performance_ratio, peak_netzbezug_kw "
                  "from monatsdaten where anlage_id = :a order by jahr, monat", "monat", False),
    "A13_geraetemonat": ("select m.jahr, m.monat, m.investition_id, m.verbrauch_daten from investition_monatsdaten m join "
                         "investitionen i on i.id = m.investition_id where i.anlage_id = :a order by 1, 2, 3", "monat", False),
}


def _lauf_schluessel(d) -> dict:
    """A13: nur die Schlüssel, die der Monatsabschluss-Lauf schreibt (die Abschluss-Felder des Anwenders bleiben immer)."""
    return {k: v for k, v in (d or {}).items() if k.startswith(("modus_strom_", "modus_abdeckung"))}


async def abzug(w) -> list[tuple]:
    """Alle Speicher und die Sicht als Zeilen ``(speicher, von, bis, zeile)`` — ``von``/``bis`` der Tag bzw. Monat der Zeile."""
    out, grenzen = [], {}
    for k, ab in (await w.db.execute(text("select k.key, q.gueltig_ab from kanal_quelle q join kanal k on k.id = q.kanal_id "
                                          "where k.anlage_id = :a order by q.gueltig_ab"), {"a": w.a.id})).all():
        grenzen.setdefault(k, []).append(int(ab))
    for name, (sql, zeit, zuwachs) in SPEICHER.items():
        rows = await _zeilen(w, sql)
        if zuwachs:
            rows = _zuwachs(rows, grenzen, stand=name != "A7_kanal")
        for r in rows:
            if name == "A13_geraetemonat":
                r = (*r[:3], _lauf_schluessel(r[3]))
            von, bis = _monat(r[0], r[1]) if zeit == "monat" else (_tag(r[zeit]),) * 2
            out.append((name, von, bis, repr(r)))
    await w.db.rollback()
    for name, von, bis, wert in await sicht(w):
        out.append((name, von, bis, repr(wert)))
    return out


async def sicht(w) -> list[tuple]:
    """Die Sicht als Zahl: Tageswerte (``/energie-profil/…/tage``), Monatsauswertung und *Cockpit → Monat* (Oktober und
    November)."""
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen
    from backend.services.kanal import merken

    out = []
    P.frisch(w)
    merken.invalidiere(w.a.id)
    for t in await get_tages_zusammenfassungen(w.a.id, TAGE[0], TAGE[-1], w.db):
        out.append(("S_tag", t.datum, t.datum, (t.komponenten_kwh and _r(t.komponenten_kwh), _r(t.komponenten_starts))))
    await w.db.rollback()
    for j, m in ((2026, 10), (2026, 11)):
        von, bis = _monat(j, m)
        d = await K.monat(w, j, m)
        out.append(("S_monat", von, bis, {"komponenten": {k.get("key"): _r(k.get("kwh")) for k in (d.get("komponenten") or [])},
                                          **_zahlen(d)}))
        P.frisch(w)
        merken.invalidiere(w.a.id)
        r = await get_aktueller_monat(w.a.id, j, m, w.db)
        await w.db.rollback()
        out.append(("S_cockpit", von, bis, _zahlen(r.model_dump() if hasattr(r, "model_dump") else dict(r))))
    merken.invalidiere(w.a.id)
    return out


def _zahlen(d: dict) -> dict:
    return {k: _r(v) for k, v in sorted(d.items()) if isinstance(v, (int, float)) and not isinstance(v, bool)}


def unterschiede(a: list, b: list, *, nur=lambda _von, _bis: True, grenze: int = 4) -> dict:
    """Je Speicher die Zeilen, die nur in einem der beiden Abzüge stehen (eingeschränkt auf ``nur(von, bis)``)."""
    out: dict = {}
    for name in sorted({x[0] for x in a} | {x[0] for x in b}):
        sa = {(str(v), z) for n, v, bi, z in a if n == name and nur(v, bi)}
        sb = {(str(v), z) for n, v, bi, z in b if n == name and nur(v, bi)}
        if sa != sb:
            out[name] = {"nur_a": sorted(sa - sb)[:grenze], "nur_b": sorted(sb - sa)[:grenze], "n": (len(sa - sb), len(sb - sa))}
    return out


# ── Wege ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


async def _werkbank(w, op: str, params: dict) -> dict:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType(op), params=params), w.db)
        r = await execute(p.plan_id, w.db)
        await w.db.commit()
    except Exception as e:  # noqa: BLE001 — die Probe nennt den Satz
        await w.db.rollback()
        P.frisch(w)
        return {"fehler": str(e)}
    await P.laeufe()
    P.frisch(w)
    return dict(r.operation_summary or {})


async def _bleiben_bei_t_b(w, fa: Feldart) -> None:
    """Wechsel A → B am ``T_B`` über die Route mit «Bisherige Werte bleiben» (Einzug ab T1), danach Läufe bis zum
    ``WECHSEL`` — die Werte von A vor T1 sind behaltene Werte (W6b, W6c)."""
    r = await K.setzen(w, fa.fid, {"quelle": "ha_app", "entity_id": fa.neu, "grund": "fortsetzung"})
    assert r.get("gespeichert"), r
    await betrieb(w, T_B.replace(minute=0) + timedelta(hours=1), WECHSEL.replace(minute=0))
    P.UHR.stelle(WECHSEL)
    w.ha_bis(P.ep(WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)


async def _zweite_quelle(w, fa: Feldart) -> None:
    """Werkbank-Form ohne Einzug (W6a): ein Kanal mit zwei Quellen ohne Wechsel-Zeile — der Bestand aus der Zeit vor «Ein
    Sensor je Feld» (seit L1 räumt der Stundenlauf eine solche Lage auf, deshalb unmittelbar vor der Werkbank gesetzt):
    B ab ``T_B`` + 1 h zugeordnet."""
    from backend.models.kanal import KanalQuelle

    a = await P.anlage(w)
    _mapping_feld(a, fa.key, fa.neu)
    flag_modified(a, "sensor_mapping")
    kid = (await w.db.execute(text("select id from kanal where anlage_id = :a and key = :k"),
                              {"a": w.a.id, "k": fa.key})).scalar_one()
    w.db.add(KanalQuelle(kanal_id=kid, gueltig_ab=P.ep(T_B.replace(minute=0)) + P.STUNDE, familie="spiegel",
                         statistic_id=fa.neu, offset=0.0))
    await w.db.commit()
    P.frisch(w)


async def _quellbeginn(w, key: str) -> str:
    """Beginn der jüngsten Kanal-Quelle als Text der Werkbank."""
    ts = (await w.db.execute(text("select max(q.gueltig_ab) from kanal_quelle q join kanal k on k.id = q.kanal_id where "
                                  "k.anlage_id = :a and k.key = :k"), {"a": w.a.id, "k": key})).scalar()
    await w.db.rollback()
    return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%dT%H:%M")


async def weg_w1(w, fa: Feldart) -> dict:
    return await K.setzen(w, fa.fid, {"quelle": "ha_app", "entity_id": fa.neu, "grund": "loeschen"})


async def weg_w3(w, fa: Feldart) -> dict:
    return await K.setzen(w, fa.fid, {"quelle": "keine", "grund": "loeschen"})


async def weg_w6a(w, fa: Feldart) -> dict:
    return await _werkbank(w, "verwerfen_vor_quellbeginn", {"kanal": fa.key, "zeitpunkt": await _quellbeginn(w, fa.key)})


async def weg_w6b(w, fa: Feldart) -> dict:
    return await _werkbank(w, "verwerfen_vor_quellbeginn", {"kanal": fa.key})


async def weg_w6c(w, fa: Feldart) -> dict:
    return await _werkbank(w, "verwerfen_vor_zeitpunkt", {"kanal": fa.key, "zeitpunkt": T_ZEIT.strftime("%Y-%m-%dT%H:%M")})


#: Löschweg → (Weg, Vorlauf, Statistik von B ab). Vorlauf ``bleiben``: A → B am ``T_B`` mit «Bisherige Werte bleiben»;
#: ``zweite_quelle``: die Werkbank-Form ohne Einzug.
LOESCHWEGE = {
    "W1": (weg_w1, None, None),
    "W3": (weg_w3, None, None),
    "W6a": (weg_w6a, "zweite_quelle", None),
    "W6b": (weg_w6b, "bleiben", T1),
    "W6c": (weg_w6c, "bleiben", T1),
}


def _fassungen(weg: str, r: float) -> tuple:
    """Die zwei Fassungen der gelöschten Werte (A gleichmäßig · A jede zweite Stunde doppelt); W6c nur vor dem Zeitpunkt."""
    if weg == "W6c":
        return _gleich(r), _bis(_jede_zweite(r), _gleich(r), T_ZEIT)
    return _gleich(r), _jede_zweite(r)


# ── Zwei Welten in einem Test ────────────────────────────────────────────────────────────────────────────────────────


class _Datenbanken:
    """Weitere In-Memory-Datenbanken wie die Fixture ``db`` (je Welt eine), am Ende geschlossen."""

    def __init__(self):
        self._offen = []

    async def neu(self):
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

        from backend.core.database import Base

        engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        s = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)()
        self._offen.append((s, engine))
        return s

    async def schliessen(self):
        for s, e in self._offen:
            await s.close()
            await e.dispose()


@pytest.fixture
async def dbs():
    d = _Datenbanken()
    try:
        yield d
    finally:
        await d.schliessen()


async def loeschzelle(dbs, monkeypatch, art: str, weg: str) -> tuple[dict, list]:
    """Beide Welten, derselbe Weg, Nachlauf und Läufe bis ``ENDE``. Returns: ``(Unterschiede, Antworten des Wegs)``."""
    fa = FELDARTEN[art]
    fn_weg, vorlauf, neu_ab = LOESCHWEGE[weg]
    abzuege, antworten = [], []
    for fn in _fassungen(weg, fa.rate):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, art, fn_alt=fn, neu_ab=neu_ab, bis=T_B if vorlauf == "bleiben" else WECHSEL)
            if vorlauf == "bleiben":
                await _bleiben_bei_t_b(w, fa)
            elif vorlauf == "zweite_quelle":
                await _zweite_quelle(w, fa)
            antworten.append(await fn_weg(w, fa))
            await nach_dem_weg(w)
            abzuege.append(await abzug(w))
    return unterschiede(*abzuege), antworten


ROHSTAENDE = ("A9_staende", "A10_mqtt")
#: Weg ohne Löschen → (Probe: Feld zugeordnet?, Grund).
OHNE_LOESCHEN = {"W2": (True, "fortsetzung"), "W4": (False, None)}


async def ohne_loeschen_zelle(dbs, monkeypatch, art: str, weg: str) -> tuple[dict, dict, dict]:
    """Probe: bis zum ``WECHSEL`` A (W2) bzw. leer (W4), dann B (Statistik ab T1) über die Route; Vergleichswelt: B von Anfang
    an. Returns: ``(ab T1 ≠ Vergleichswelt, vor T1 ≠ vorher, Antwort)`` — der Tag von T1 und der Monat von T1 sind gemischt
    und zählen in keinem der beiden Vergleiche."""
    fa = FELDARTEN[art]
    zugeordnet, grund = OHNE_LOESCHEN[weg]
    with monkeypatch.context() as m:
        w = await welt(await dbs.neu(), m, art, alt_zugeordnet=zugeordnet, neu_ab=T1)
        vorher = await abzug(w)
        r = await K.setzen(w, fa.fid, {"quelle": "ha_app", "entity_id": fa.neu, **({"grund": grund} if grund else {})})
        await nach_dem_weg(w)
        nachher = await abzug(w)
    with monkeypatch.context() as m:
        v = await welt(await dbs.neu(), m, art, neu_ab=T1, neu_von_anfang=True)
        await nach_dem_weg(v)
        vergleich = await abzug(v)
    t1 = T1.date()
    # Das Maß der Wege ohne Löschen sind A1–A8, A12/A13 und die Sicht (Auftrag N9) — die Stände (A9/A10) sind Rohwerte der
    # Quelle, keine aus ihr gebildeten Werte.
    nachher, vorher, vergleich = ([x for x in z if x[0] not in ROHSTAENDE] for z in (nachher, vorher, vergleich))
    ab = unterschiede(nachher, vergleich, nur=lambda von, _bis: von > t1)
    davor = unterschiede(nachher, vorher, nur=lambda _von, bis: bis < t1)
    _protokoll({"art": art, "weg": weg, "davor_gegen_vergleich": unterschiede(nachher, vergleich, nur=lambda _v, bis: bis < t1)})
    return ab, davor, r


# ── Die Registry: jedes Zähler- und Stand-Feld gehört einer Feldart ─────────────────────────────────────────────────

_PV = {("pv-module", "pv_erzeugung_kwh"), ("balkonkraftwerk", "pv_erzeugung_kwh"), ("sonstiges", "erzeugung_kwh"),
       (None, "pv_gesamt")}
_WP_STROM = {("waermepumpe", f) for f in ("stromverbrauch_kwh", "strom_heizen_kwh", "strom_warmwasser_kwh",
                                          "heizstab_strom_kwh", "betriebsart_strom_heizen_kwh", "betriebsart_strom_kuehlen_kwh",
                                          "betriebsart_strom_lueften_kwh", "betriebsart_strom_entfeuchten_kwh")}
#: (Typ, Feld) → Feldart (Schreibweg in einen abgeleiteten Speicher): ``eauto_heim_gesamt`` Ladeblöcke (A1) ohne Schlüssel in der
#: Tageszeile an Tagen mit Wallbox · ``wallbox`` Tageszeile, Spalte ``wallbox_kw``, Stunden der Ladeblöcke, PV-Anteil (A6, A8) ·
#: ``netz`` Achsenspalte, Überschuss/Defizit, Kosten-Kanäle · ``pv`` Spalte ``pv_kw``, Performance Ratio, Korrekturprofil ·
#: ``speicher`` Spalte ``batterie_kw``, Vollzyklen · ``wp_strom`` Spalte ``waermepumpe_kw``, Strom je Betriebsart (A8, A13) ·
#: ``stand`` ``komponenten_starts`` · ``tageswert`` nur der Tageswert in ``komponenten_kwh``.
KLASSE: dict = {
    **{k: "pv" for k in _PV}, **{k: "wp_strom" for k in _WP_STROM},
    (None, "einspeisung_kwh"): "netz", (None, "netzbezug_kwh"): "netz", (None, "einspeisung"): "netz",
    (None, "netzbezug"): "netz",
    ("speicher", "ladung_kwh"): "speicher", ("speicher", "entladung_kwh"): "speicher", ("speicher", "ladung_netz_kwh"): "speicher",
    ("e-auto", "ladung_kwh"): "eauto_heim_gesamt", ("wallbox", "ladung_kwh"): "wallbox",
    **{(t, f): "stand" for t, f in (("e-auto", "km_gefahren"), ("wallbox", "ladevorgaenge"), ("sonstiges", "zaehlerstand"),
                                    ("waermepumpe", "wp_starts_anzahl"), ("waermepumpe", "wp_betriebsstunden"),
                                    (None, "km_gefahren"), (None, "ladevorgaenge"))},
    **{(t, f): "tageswert" for t, f in (
        ("waermepumpe", "heizenergie_kwh"), ("waermepumpe", "warmwasser_kwh"), ("waermepumpe", "waerme_kwh"),
        ("waermepumpe", "netzbezug_eigener_tarif_kwh"), ("waermepumpe", "betriebsart_nutzenergie_heizen_kwh"),
        ("waermepumpe", "betriebsart_nutzenergie_kuehlen_kwh"), ("waermepumpe", "betriebsart_nutzenergie_lueften_kwh"),
        ("waermepumpe", "betriebsart_nutzenergie_entfeuchten_kwh"), ("e-auto", "verbrauch_kwh"), ("e-auto", "ladung_pv_kwh"),
        ("e-auto", "ladung_netz_kwh"), ("wallbox", "ladung_pv_kwh"), ("wallbox", "ladung_netz_kwh"),
        ("wallbox", "netzbezug_eigener_tarif_kwh"), ("sonstiges", "verbrauch_sonstig_kwh"), ("sonstiges", "abgabe_kwh"),
        ("sonstiges", "verbrauch_kwh"))},
}
#: Felder ohne Quellen-Wechsel eines Zählers — mit Grund.
OHNE_FELDART = {("wallbox", "ladezustand"): "Wechsel-Zähler aus der Mitschrift des Ladezustands (Live-Feld): kein Zähler, "
                                            "den ein Lösch-Weg der Quelle trifft"}


def test_jedes_feld_der_registry_hat_eine_feldart():
    """Jedes Zähler- und Stand-Feld der Registry (``kanal/katalog.zuweisungen``, Art ``sum``/``stand`` mit Spiegel oder
    Mitschrift) gehört einer Feldart mit Vertreter in ``FELDARTEN`` oder steht mit Grund in ``OHNE_FELDART``."""
    from backend.services.kanal.katalog import zuweisungen

    felder = {(z.typ, z.feld) for z in zuweisungen() if z.art in ("sum", "stand") and z.familien}
    ohne = sorted(f for f in felder if f not in KLASSE and f not in OHNE_FELDART)
    assert not ohne, f"Feld ohne Feldart in der Probe N9: {ohne}"
    assert set(KLASSE.values()) == set(FELDARTEN), set(KLASSE.values()) ^ set(FELDARTEN)


#: Zellen, in denen die Werkbank ablehnt (benannte Sperre ``verwerfen_vor_zeitpunkt``, Matrix H1: am ersten Tag der Statistik
#: schriebe jeder Neu-Aufbau den Wert des Geräts wieder aus Home Assistant) — der Weg ist dort nicht ausführbar.
#: Nachtrag N11 (Entscheid Master 29.11.2026): die Zellen «Wallbox» und «E-Auto Heim: gesamt» führen aus — der Tag ist seit
#: N10 ein Kanal-Tag, der Grund der Sperre trifft dort nicht zu (gemessen: nach Werkbank und Nachlauf unterscheiden sich die zwei
#: Fassungen der gelöschten Werte in keinem Speicher und keiner Sicht).
GESPERRT = {("wp_strom", "W6c")}


def _protokoll(zeile: dict) -> None:
    """Eine Zeile je Zelle in die Datei aus ``N9_PROTOKOLL`` (Tabelle des Berichts); ohne die Variable nichts."""
    pfad = os.environ.get("N9_PROTOKOLL")
    if pfad:
        with open(pfad, "a", encoding="utf-8") as f:
            f.write(json.dumps(zeile, default=str, ensure_ascii=False) + "\n")


# ── Die Matrix ───────────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("weg", list(LOESCHWEGE))
@pytest.mark.parametrize("art", list(FELDARTEN))
async def test_loeschweg_laesst_nichts_aus_den_geloeschten_werten(dbs, monkeypatch, stehende_uhr, art, weg):  # noqa: F811
    """Hälfte 1: nach dem Weg und seinem Nachlauf unterscheidet sich kein Speicher und keine Sicht zwischen den zwei Fassungen
    der gelöschten Werte."""
    u, antworten = await loeschzelle(dbs, monkeypatch, art, weg)
    _protokoll({"art": art, "weg": weg, "rot": sorted(u), "u": u, "antwort": str(antworten[0])[:300]})
    if (art, weg) in GESPERRT:
        assert all("nicht möglich" in str(a.get("fehler")) for a in antworten), antworten
        return
    print(f"N9 {art} {weg}: rot {sorted(u)} · {json.dumps(u, default=str, ensure_ascii=False)[:1500]} · "
          f"{str(antworten[0])[:300]}")
    assert all("fehler" not in a for a in antworten), antworten
    assert u == {}


@pytest.mark.parametrize("weg", list(OHNE_LOESCHEN))
@pytest.mark.parametrize("art", list(FELDARTEN))
async def test_ohne_loeschen_ab_t1_wie_die_vergleichswelt(dbs, monkeypatch, stehende_uhr, art, weg):  # noqa: F811
    """Hälfte 2: ab dem ersten Wert von B gleicht jeder Speicher und jede Sicht der Vergleichswelt; davor bleibt alles."""
    ab, davor, r = await ohne_loeschen_zelle(dbs, monkeypatch, art, weg)
    _protokoll({"art": art, "weg": weg, "rot": sorted(ab), "rot_davor": sorted(davor), "ab": ab, "davor": davor,
                "antwort": str(r)[:300]})
    print(f"N9 {art} {weg}: ab T1 rot {sorted(ab)} · vor T1 rot {sorted(davor)} · "
          f"{json.dumps({'ab': ab, 'davor': davor}, default=str, ensure_ascii=False)[:1500]} · {str(r)[:200]}")
    assert "fehler" not in r, r
    assert (ab, davor) == ({}, {})


# ── P7: ein Abschluss-Feld leeren (Modell · Route; die Oberfläche in frontend/src/test/n9-abschluss-feld-leeren.test.tsx) ──


async def test_p7_geleertes_abschluss_feld_ist_geloescht(db):
    """«Heim: PV» 74 + «Heim: Netz» 50 am E-Auto 03/2025, Wallbox-Zeile 188,1: über die Route *Einstellungen → Daten →
    Monatsdaten* (PUT) mit beiden Feldern leer (``null``, so schickt es das Formular seit N9) ist der Wert gelöscht (nicht 0),
    und *Cockpit → Monat* zeigt die Wallbox-Zeile statt 124."""
    from fastapi import BackgroundTasks

    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.monatsdaten import MonatsdatenUpdate, update_monatsdaten
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition, InvestitionMonatsdaten
    from backend.models.monatsdaten import Monatsdaten

    a = Anlage(anlagenname="P7", leistung_kwp=10.0, sensor_mapping={})
    db.add(a)
    await db.flush()
    db.add(Investition(id=2, anlage_id=a.id, typ="wallbox", bezeichnung="WB", parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=5, anlage_id=a.id, typ="e-auto", bezeichnung="Smart", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    md = Monatsdaten(anlage_id=a.id, jahr=2025, monat=3, einspeisung_kwh=300.0, netzbezug_kwh=200.0)
    db.add(md)
    db.add(InvestitionMonatsdaten(investition_id=5, jahr=2025, monat=3,
                                  verbrauch_daten={"ladung_pv_kwh": 74.0, "ladung_netz_kwh": 50.0, "km_gefahren": 900.0}))
    db.add(InvestitionMonatsdaten(investition_id=2, jahr=2025, monat=3, verbrauch_daten={"ladung_kwh": 188.1}))
    await db.commit()
    aid, mid = a.id, md.id

    async def cockpit():
        r = await get_aktueller_monat(aid, 2025, 3, db)
        await db.rollback()
        return P.r3(r.emob_ladung_kwh)

    vorher = await cockpit()
    await update_monatsdaten(mid, MonatsdatenUpdate(investitionen_daten={"5": {"ladung_pv_kwh": None,
                                                                                "ladung_netz_kwh": None}}),
                             BackgroundTasks(), db)
    await db.commit()                                    # die Sitzung der Route (``get_db``) schreibt beim Ende fest
    vd = (await db.execute(text("select verbrauch_daten from investition_monatsdaten where investition_id = 5"))).scalar()
    await db.rollback()
    vd = json.loads(vd) if isinstance(vd, str) else vd
    nachher = await cockpit()
    print(f"N9 P7: Cockpit 03/2025 vorher {vorher} · nachher {nachher} · gespeichert {vd}")
    assert vorher == 124.0
    assert vd.get("ladung_pv_kwh") is None and vd.get("ladung_netz_kwh") is None and vd["km_gefahren"] == 900.0
    assert nachher == 188.1


# ── P5: Gerät löschen ────────────────────────────────────────────────────────────────────────────────────────────────


async def test_p5_geraet_loeschen_keine_zahl_und_kein_abgeleiteter_kanal(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Die Wallbox (Gerät 2) über die Route löschen: danach zeigt keine Sicht (Tage, Monatsauswertung, *Cockpit → Monat*)
    einen Wert des Geräts, und kein Kanal ``…inv:2:…`` bleibt — auch nicht der abgeleitete PV-Anteil der Heimladung
    (``abgeleitet:inv:2:ladung_pv_kwh``, bis N9 blieb er liegen)."""
    from backend.api.routes.investitionen.crud import delete_investition

    w = await welt(await dbs.neu(), monkeypatch, "wallbox")
    kanaele = lambda: w.db.execute(text("select key from kanal where anlage_id = :a and key like '%inv:2:%'"),  # noqa: E731
                                   {"a": w.a.id})
    vorher = sorted(r[0] for r in (await kanaele()).all())
    await w.db.rollback()
    await delete_investition(2, w.db)
    await w.db.commit()
    P.frisch(w)
    nachher = sorted(r[0] for r in (await kanaele()).all())
    await w.db.rollback()
    s = await sicht(w)
    zeigt = [(n, str(v)) for n, v, _b, z in s if "wallbox_2" in repr(z)]
    print(f"N9 P5: Kanäle vorher {vorher} · nachher {nachher} · Sicht mit wallbox_2 {zeigt[:4]}")
    assert any(k.startswith("abgeleitet:") for k in vorher), vorher
    assert nachher == []
    assert zeigt == []


# Die Probe «Regel B» (H-N9-1: die Wallbox deckt erst ab ihrem ersten Wert) ist in Nachtrag N10 aufgegangen:
# ``test_ein_sensor_je_feld_n10.py::test_regel1_wallbox_deckt_erst_ab_ihrem_ersten_wert`` (vier Lagen, Sprengsatz).
