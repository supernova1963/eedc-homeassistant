"""«Ein Sensor je Feld» (Abschnitt 1, Teil-Auftrag D1) — Proben mit Sprengsatz für die Feldarten, die Abschnitt 0 nicht gemessen
hat (Bericht ``BAU-EIN-SENSOR-JE-FELD-2026-11-24.md`` Teil 0 «Nicht gemessen», Risiko [c]: in ``baue_tagestabelle`` sehen
Entweder-oder, PV-Präzedenz und BKW-Rest Einträge mit Kanal-Schlüssel neben HA-Entitäten).

**Welt** (Ablauf wie ``test_ein_sensor_je_feld_proben.py``, Helfer von dort): PV-Modul 1 ``sensor.alt`` 0,6 kWh/h, Netzbezug 0,9,
Einspeisung 0,45, Wärmepumpe ``sensor.wp`` 0,8 (andere Felder, HA); Betrieb ab 27.10. mit Stunden- und Nachtläufen,
Monatsabschluss Oktober, Wechsel am 01.11. 10:20 über die **Feld-Route «Bisherige Werte bleiben»** auf einen neuen HA-Sensor,
dessen Statistik **T1 = 29.10. 10:00** (vor dem Wechsel) beginnt — der Einzug läuft nach dem Commit. Danach berichtigt Home
Assistant den FRÜHEREN Sensor (+5 kWh ab der Zeile 28.10. 12:00). Feldarten (eingefrorenes Feld fett):

* **Speicher-Paar** — Speicher 5: **Ladung** ``sensor.sp_lad`` 0,5 → ``sensor.sp_lad_neu`` 600 Wh/h; Entladung ``sensor.sp_ent``
  0,3 bleibt HA. ``batterie_5`` = Entladung − Ladung (Ladung zählt negativ).
* **PV gesamt** — **``basis:pv_gesamt``** ``sensor.pvg`` 2,0 → ``sensor.pvg_neu`` 1 800 Wh/h; PV-Modul 1 mit eigenem Zähler (HA),
  PV-Modul 3 ohne Zähler ⇒ Aggregat-Tag (PV-Präzedenz): ``pv_1`` gemessen, ``pv_3`` = Aggregat − ``pv_1``.
* **Sonstiges-Erzeuger** — Sonstiges 6 (Kategorie ``erzeuger``, Entweder-oder-Gruppe): **``erzeugung_kwh``** ``sensor.so`` 0,7 →
  ``sensor.so_neu`` 500 Wh/h. Ziel ``sonstige_6``.
* **Balkonkraftwerk** — BKW 7: **``pv_erzeugung_kwh``** ``sensor.bkw`` 0,8 → ``sensor.bkw_neu`` 900 Wh/h. ``bkw_rest``: Kind PV-Modul 8
  (``parent`` 7) mit Zähler ``sensor.bkw_kind`` 0,3 (HA) ⇒ BKW-Rest ``bkw_7`` = BKW − Kind (Bestandspfad E4).
  ``bkw_kind_luecke``: Kind 8 ohne Zähler ⇒ am Kanal-Tag füllt das BKW die Lücke seines Kinds, ``pv_8`` = BKW (W2-R2).

Alle Felder gehören zur Bilanz-Gruppe — mit vollem Kanal ist jeder Tag ein **Kanal-Tag** (Art ``kanal``: die Sicht liest den
Kanal, ``aggregate_day`` schreibt keine Mengen, ``mengen_weiche``). Art ``bestand``: dieselbe Welt, der Kanal des Netzbezugs
beginnt erst am 31.10. 00:00 (nach dem Einzug gekürzt, seit Lauf 6 der Etappe «HA-Parität», ``_ohne_netz_kanal``) ⇒ jeder Tag
27.–30.10. ist ein **Bestandstag**
— der Tagesweg rechnet das eingefrorene Feld (Kanal-Schlüssel, gelesen aus dem Kanal) mit den HA-Entitäten der anderen Felder in
EINER Tagestabelle (``baue_tagestabelle``), die Sicht liest die Tageszeile. BKW-Rest gibt es nur an Bestandstagen, die Kindlücke
des BKW nur am Kanal-Tag (``FAELLE``).

**Soll** (von Hand aus den Zahlen der Welt, Regel L2/L4; Zahlen je Feldart in ``FELDARTEN``): vor T1 (27./28.10.) 24 × Rate des
früheren Sensors; Tag von T1 — Tageszeile (Fenster 23–23 Uhr) 11 Slots früher + 13 Slots neu (die Stunde T1 zählt nur den neuen
Sensor, Anfangsstand 0), Stundenspalte 11 × früher + 13 × neu; Kanal-Tag (Kalendertag) 10 Stunden früher + 14 neu; 30.10. 24 × neu.
Die Berichtigung des früheren Sensors ändert nichts. Die anderen Felder (Tageszeile, Sicht, Stundenspalten) sind bitgleich zur
Referenz: derselbe Neu-Aufbau 27.–30.10. vor der Route (Lauf ohne Wechsel).

**Sprengsatz** je Probe: ``bestand`` — die Zeile nennt als Quelle davor wieder den früheren HA-Sensor ⇒ Nachtlauf 28.10. liest ihn;
``kanal`` — die Kanal-Quelle vor T1 ist wieder ``spiegel`` des früheren Sensors ⇒ «Aus Home Assistant neu übernehmen» 28.10. Beide
zeigen am 28.10. den berichtigten früheren Sensor (``berichtigt``: + 5 kWh, beim Speicher − 5). An Bestandstagen dazu
``snapshot/eingefroren.trenne`` aus ⇒ das Feld liest am Tag von T1 nur den zugeordneten Sensor (keine Mischung, Wert ≠ Soll).

Die Datei liest keine Wanduhr (stehende Uhr) und hat keine Zeitumstellung im Zeitraum der Welt.

Schwesterdateien: test_ein_sensor_je_feld_proben.py (Welt und Kern-Proben), test_ein_sensor_je_feld_lagen.py (Lagen).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_stundenlauf as P
from backend.tests.test_ein_sensor_je_feld_proben import (
    D27, D28, D29, D30, ENDE, HIST, JETZT, T1, TABS, WECHSEL, nachtlauf, werkbank, zurueck,
)
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

WP, NB, ES, PV = "sensor.wp", "sensor.netz_bezug", "sensor.netz_einsp", P.ALT
SPALTEN = ("pv_kw", "einspeisung_kw", "netzbezug_kw", "batterie_kw", "waermepumpe_kw", "wallbox_kw")


@dataclass(frozen=True)
class Feldart:
    """Eine Feldart: das eingefrorene Feld, seine Sensoren, die übrigen Sensoren der Welt und das Soll von Hand."""

    key: str
    fid: str
    alt: str
    neu: str
    r_alt: float
    r_neu_wh: float
    ziel: str                   # ``komponenten_kwh``-Schlüssel des Felds
    spalte: str                 # Stundenspalte des Felds
    dazu: dict                  # weitere HA-Sensoren {eid: kWh/h}
    soll: dict                  # vor · t1_fenster · t1_tag · nach · berichtigt · stunde (früher, neu)
    inv: list = field(default_factory=list)


FELDARTEN = {
    # batterie_5 = 0,3 − Ladung: vor −0,2/h, neu −0,3/h ⇒ vor 24 × −0,2 = −4,8; Fenster 11 × −0,2 + 13 × −0,3 = −6,1;
    # Kalendertag 10 × −0,2 + 14 × −0,3 = −6,2; nach 24 × −0,3 = −7,2; berichtigt −4,8 − 5 = −9,8. Stunde batterie_kw −0,2 / −0,3.
    "speicher": Feldart("inv:5:ladung_kwh", "inv_energy_5_ladung_kwh", "sensor.sp_lad", "sensor.sp_lad_neu", 0.5, 600.0,
                        "batterie_5", "batterie_kw", {"sensor.sp_ent": 0.3},
                        {"vor": -4.8, "t1_fenster": -6.1, "t1_tag": -6.2, "nach": -7.2, "berichtigt": -9.8,
                         "stunde": (-0.2, -0.3)},
                        inv=[("speicher", 5, None, {"ladung_kwh": "sensor.sp_lad", "entladung_kwh": "sensor.sp_ent"})]),
    # Aggregat 2,0 → 1,8/h, pv_1 0,6/h gemessen (14,4/Tag) ⇒ pv_3 = Aggregat − 14,4: vor 48 − 14,4 = 33,6; Fenster
    # 11 × 2,0 + 13 × 1,8 = 45,4 ⇒ 31,0; Kalendertag 10 × 2,0 + 14 × 1,8 = 45,2 ⇒ 30,8; nach 43,2 ⇒ 28,8; berichtigt 38,6.
    # Stunde pv_kw = Aggregat 2,0 / 1,8 (pv_1 steckt darin).
    "pv_gesamt": Feldart("basis:pv_gesamt", "basis_energy_pv_gesamt_kwh", "sensor.pvg", "sensor.pvg_neu", 2.0, 1800.0,
                         "pv_3", "pv_kw", {},
                         {"vor": 33.6, "t1_fenster": 31.0, "t1_tag": 30.8, "nach": 28.8, "berichtigt": 38.6,
                          "stunde": (2.0, 1.8)}),
    # sonstige_6: vor 24 × 0,7 = 16,8; Fenster 11 × 0,7 + 13 × 0,5 = 14,2; Kalendertag 10 × 0,7 + 14 × 0,5 = 14,0; nach 12,0;
    # berichtigt 21,8. Stunde pv_kw = PV-Modul 0,6 + Erzeuger = 1,3 / 1,1.
    "sonstiges": Feldart("inv:6:erzeugung_kwh", "inv_energy_6_erzeugung_kwh", "sensor.so", "sensor.so_neu", 0.7, 500.0,
                         "sonstige_6", "pv_kw", {},
                         {"vor": 16.8, "t1_fenster": 14.2, "t1_tag": 14.0, "nach": 12.0, "berichtigt": 21.8,
                          "stunde": (1.3, 1.1)},
                         inv=[("sonstiges", 6, None, {"erzeugung_kwh": "sensor.so"})]),
    # BKW-Rest (Bestandspfad E4, ``bkw_restwerte``): bkw_7 = BKW − Kind 0,3: vor 0,5/h, neu 0,6/h ⇒ vor 12,0; Fenster
    # 11 × 0,5 + 13 × 0,6 = 13,3; nach 24 × 0,6 = 14,4; berichtigt 17,0. Stunde pv_kw = PV-Modul 0,6 + Kind + Rest = 0,6 + BKW
    # = 1,4 / 1,5. Nur an Bestandstagen: am Kanal-Tag trägt das abtretende BKW mit gemessenem Kind nach W2-R2 nichts
    # (``pv_verteilung.loese_pv_zeitraum_auf``: ``selbst`` nur nicht abtretende BKW) — auch ohne Wechsel.
    "bkw_rest": Feldart("inv:7:pv_erzeugung_kwh", "inv_energy_7_pv_erzeugung_kwh", "sensor.bkw", "sensor.bkw_neu", 0.8, 900.0,
                        "bkw_7", "pv_kw", {"sensor.bkw_kind": 0.3},
                        {"vor": 12.0, "t1_fenster": 13.3, "nach": 14.4, "berichtigt": 17.0, "stunde": (1.4, 1.5)},
                        inv=[("balkonkraftwerk", 7, None, {"pv_erzeugung_kwh": "sensor.bkw"}),
                             ("pv-module", 8, 7, {"pv_erzeugung_kwh": "sensor.bkw_kind"})]),
    # Kanal-Tag (W2-R2): das abtretende BKW füllt die Lücke seines Kinds ohne Zähler ⇒ pv_8 = BKW: vor 24 × 0,8 = 19,2;
    # Kalendertag 10 × 0,8 + 14 × 0,9 = 20,6; nach 21,6; berichtigt 24,2.
    "bkw_kind_luecke": Feldart("inv:7:pv_erzeugung_kwh", "inv_energy_7_pv_erzeugung_kwh", "sensor.bkw", "sensor.bkw_neu", 0.8,
                               900.0, "pv_8", "pv_kw", {},
                               {"vor": 19.2, "t1_tag": 20.6, "nach": 21.6, "berichtigt": 24.2},
                               inv=[("balkonkraftwerk", 7, None, {"pv_erzeugung_kwh": "sensor.bkw"}),
                                    ("pv-module", 8, 7, {})]),
}
#: (Feldart, Art) — BKW-Rest gibt es nur an Bestandstagen, die Kindlücke des BKW nur am Kanal-Tag.
FAELLE = [(n, a) for n in ("speicher", "pv_gesamt", "sonstiges") for a in ("bestand", "kanal")] + [
    ("bkw_rest", "bestand"), ("bkw_kind_luecke", "kanal")]


async def _ohne_boerse(*_a, **_k):
    return None


def _investitionen(w, fa: Feldart, a) -> None:
    from backend.models.investition import Investition

    w.db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                         anschaffungsdatum=date(2024, 1, 1)))
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WP}}}
    for typ, iid, parent, felder in fa.inv:
        w.db.add(Investition(id=iid, anlage_id=w.a.id, typ=typ, bezeichnung=f"{typ} {iid}", anschaffungsdatum=date(2024, 1, 1),
                             parameter={"kategorie": "erzeuger"} if typ == "sonstiges" else {},
                             leistung_kwp=0.8 if typ == "balkonkraftwerk" else (0.4 if parent else None),
                             parent_investition_id=parent))
        a.sensor_mapping["investitionen"][str(iid)] = {"felder": {f: {"strategie": "sensor", "sensor_id": e}
                                                                  for f, e in felder.items()}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": NB}
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": ES}
    if fa.key == "basis:pv_gesamt":
        a.sensor_mapping["basis"]["pv_gesamt"] = {"strategie": "sensor", "sensor_id": fa.alt}


async def _tabellen(w, von: str, nach: str) -> None:
    for t in TABS:
        await w.db.execute(text(f"drop table if exists {nach}{t}"))
        await w.db.execute(text(f"create table {nach}{t} as select * from {von}{t}"))
    await w.db.commit()


async def _ohne_netz_kanal(w, vorsatz: str) -> None:
    """Art ``bestand``: der Kanal des Netzbezugs beginnt erst am 31.10. 00:00 (seine Zeilen davor gelöscht, die Nachfüllung
    mit Grund — seine Statistik beginnt nicht dort) ⇒ er deckt keinen Tag bis 30.10. ⇒ die Bilanz-Gruppe wählt den Bestand; der
    Tagesweg liest den Netzbezug aus HA. Bis Etappe 1 «HA-Parität», Lauf 6 endete der Kanal mit der Zeile 26.10. 23:00; seitdem
    ist ein abgeschlossener Tag nach dem Ende einer Quelle gedeckt ohne Wert (Harte Regel Nr. 2 b und Nr. 3), kein Bestandstag —
    die Welt bildet ihre Bestandstage darum über eine Quelle, die erst nach ihnen beginnt (Entscheid Master H-a)."""
    kid = "(select id from kanal where key = 'basis:netzbezug' and anlage_id = :a)"
    await w.db.execute(text(f"delete from {vorsatz}kanal_statistik where start_ts < :v and kanal_id = {kid}"),
                       {"v": P.ep(datetime(2026, 10, 31)), "a": w.a.id})
    await w.db.execute(text(f"update {vorsatz}kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{{}}'), '$.grund', "
                            f"'probe') where kanal_id = {kid}"), {"a": w.a.id})
    await w.db.commit()


async def _referenz(w, fa: Feldart, art: str) -> dict:
    """Der Lauf ohne Wechsel: vor der Route 27.–29.10. neu gebildet (Art ``bestand`` mit der Netz-Lücke), danach der Stand
    wie vorher."""
    from backend.services.kanal import merken

    await _tabellen(w, "", "_ref_")
    if art == "bestand":
        await _ohne_netz_kanal(w, "")
    for d in (D27, D28, D29, D30):
        await nachtlauf(w, d)
    ref = {d: await _stand(w, d) for d in (D27, D28, D29, D30)}
    for t in TABS:
        await w.db.execute(text(f"delete from {t}"))
        await w.db.execute(text(f"insert into {t} select * from _ref_{t}"))
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    P.UHR.stelle(WECHSEL)
    return ref


async def feld_welt(db, monkeypatch, tmp_path, fa: Feldart, art: str):
    """Die Welt der Feldart (Ablauf wie ``test_ein_sensor_je_feld_proben.welt``); ``w.ref`` ist die Referenz ohne Wechsel."""
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.services.zuordnung_wechsel import einzug

    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: tmp_path / "sicherung-sensoruebernahme")
    serien = {fa.alt: (HIST, lambda _e: fa.r_alt), fa.neu: (P.ep(T1), lambda _e: fa.r_neu_wh), WP: (HIST, lambda _e: 0.8),
              PV: (HIST, lambda _e: 0.6), NB: (HIST, lambda _e: 0.9), ES: (HIST, lambda _e: 0.45)}
    serien.update({eid: (HIST, lambda _e, r=r: r) for eid, r in fa.dazu.items()})
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": PV}, mqtt=False)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[fa.neu]})
    a = await P.anlage(w)
    _investitionen(w, fa, a)
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    P.UHR.stelle(datetime(2026, 11, 1, 10, 15))
    await P.monatsabschluss_oktober(w)
    P.UHR.stelle(WECHSEL)
    w.ha_bis(P.ep(WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    w.ref = await _referenz(w, fa, art)
    w.route = await set_feld_quelle(w.a.id, fa.fid, QuelleSetRequest(quelle="ha_app", entity_id=fa.neu, grund="fortsetzung"),
                                    w.db)
    await P.laeufe()
    P.frisch(w)
    await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(JETZT)
    with w.svc._engine.begin() as c:       # HA berichtigt den FRÜHEREN Sensor
        c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[fa.alt], "t": P.ep(datetime(2026, 10, 28, 12))})
    await _tabellen(w, "", "_bak_")
    if art == "bestand":
        await _ohne_netz_kanal(w, "_bak_")
    return w


# ── Lesen (roh, für «bitgleich») ─────────────────────────────────────────────────────────────────────────────────────

async def _stand(w, d: date) -> dict:
    """Tageszeile (``komponenten_kwh`` roh), Sicht (``komponenten_der_tage`` roh) und Stundenspalten roh."""
    from backend.services.energie_profil.kanal_stunden import KOMPONENTEN_GRUPPEN, komponenten_der_tage
    from backend.services.kanal import merken

    r = (await w.db.execute(text("select komponenten_kwh from tages_zusammenfassung where anlage_id=:a and datum=:d"),
                            {"a": w.a.id, "d": d.isoformat()})).scalar_one_or_none()
    zeile = (json.loads(r) if isinstance(r, str) else r) or {}
    st = (await w.db.execute(text(f"select stunde, {', '.join(SPALTEN)} from tages_energie_profil where anlage_id=:a and "
                                  "datum=:d order by stunde"), {"a": w.a.id, "d": d.isoformat()})).all()
    await w.db.rollback()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    sicht = (await komponenten_der_tage(w.db, w.a.id, d, d, gruppen=KOMPONENTEN_GRUPPEN)).get(d) or {}
    await w.db.rollback()
    return {"zeile": dict(zeile), "sicht": dict(sicht), "stunden": {s[0]: dict(zip(SPALTEN, s[1:])) for s in st}}


def _andere(fa: Feldart, vor: dict, nach: dict) -> dict:
    """Die Abweichungen der anderen Felder (Tageszeile, Sicht, Stundenspalten außer der des Felds) — ``{}`` = bitgleich."""
    diff = {}
    for teil in ("zeile", "sicht"):
        for k in set(vor[teil]) | set(nach[teil]):
            if k != fa.ziel and vor[teil].get(k) != nach[teil].get(k):
                diff[f"{teil}.{k}"] = (vor[teil].get(k), nach[teil].get(k))
    for h in set(vor["stunden"]) | set(nach["stunden"]):
        for s in SPALTEN:
            a, b = (vor["stunden"].get(h) or {}).get(s), (nach["stunden"].get(h) or {}).get(s)
            if s != fa.spalte and a != b:
                diff[f"stunde.{h}.{s}"] = (a, b)
    return diff


def _feld(stand: dict, fa: Feldart, art: str) -> dict:
    """Der sichtbare Wert des Felds (Sicht); an Bestandstagen dazu die Tageszeile, die die Sicht liest."""
    out = {"sicht": P.r3(stand["sicht"].get(fa.ziel))}
    if art == "bestand":
        out["zeile"] = P.r3(stand["zeile"].get(fa.ziel))
    return out


# ── Die Messung je Welt (Ist-Tabelle) und das Soll von Hand ────────────────────────────────────────────────────────────

async def _einzug(w, fa: Feldart) -> dict:
    zeilen = (await w.db.execute(text("select ab_ts, json_extract(vorher,'$.art') from zuordnung_wechsel where sensor_key=:k and "
                                      "aufgehoben_durch is null"), {"k": fa.key})).all()
    quellen = (await w.db.execute(text("select q.gueltig_ab, q.familie, q.statistic_id from kanal_quelle q join kanal k on "
                                       "k.id=q.kanal_id where k.key=:k and k.anlage_id=:a order by q.gueltig_ab"),
                                  {"k": fa.key, "a": w.a.id})).all()
    await w.db.rollback()
    return {"zeilen": [(str(z[0])[:16], z[1]) for z in zeilen],
            "quellen": [(q[1], q[2]) for q in quellen],
            "t1_quelle": str(datetime.fromtimestamp(quellen[-1][0]))[:16] if quellen else None}


async def _je_tag(fn, tage):
    """``fn`` je Tag; gibt das letzte Ergebnis mit einem Fehler (Werkbank) zurück, sonst das letzte."""
    r = None
    for d in tage:
        e = await fn(d)
        r = e if (e or {}).get("fehler") or r is None else r
    return r


async def _laeufe_vor_t1(w, fa: Feldart, art: str) -> dict:
    """27. und 28.10. neu gebildet (Art ``bestand``: die Tageszeilen im Ausgangsstand stammen aus Kanal-Tagen)."""
    out = {}
    for titel, fn in (("nachtlauf", lambda: _je_tag(lambda d: nachtlauf(w, d), (D27, D28))),
                      ("tag_neu", lambda: _je_tag(lambda d: werkbank(w, "reaggregate_day", {"datum": d.isoformat()}),
                                                  (D27, D28))),
                      ("bereich", lambda: werkbank(w, "reaggregate_range", {"von": "2026-10-27", "bis": "2026-10-28"}))):
        await zurueck(w)
        r = await fn()
        s27, s28 = await _stand(w, D27), await _stand(w, D28)
        out[titel] = {"27": _feld(s27, fa, art), "28": _feld(s28, fa, art), "fehler": (r or {}).get("fehler"),
                      "andere": {**_andere(fa, w.ref[D27], s27), **_andere(fa, w.ref[D28], s28)}}
    return out


async def _tag_von_t1(w, fa: Feldart, art: str) -> dict:
    out = {}
    for titel, fn in (("nachtlauf", lambda: nachtlauf(w, D29)),
                      ("tag_neu", lambda: werkbank(w, "reaggregate_day", {"datum": D29.isoformat()}))):
        await zurueck(w)
        r = await fn()
        s = await _stand(w, D29)
        out[titel] = {**_feld(s, fa, art), "fehler": (r or {}).get("fehler"), "andere": _andere(fa, w.ref[D29], s)}
        if art == "bestand":
            out[titel]["stunden"] = [P.r3((s["stunden"].get(h) or {}).get(fa.spalte)) for h in range(24)]
    await zurueck(w)
    await nachtlauf(w, D30)
    out["30"] = P.r3((await _stand(w, D30))["sicht"].get(fa.ziel))
    return out


def _soll(fa: Feldart, art: str) -> dict:
    s = fa.soll
    vor_feld = {"sicht": s["vor"], **({"zeile": s["vor"]} if art == "bestand" else {})}
    # Bis Etappe 1 «HA-Parität», Lauf 6 war an Bestandstagen der 26.10. Kanal-Tag (der Netz-Kanal endete mit seiner Zeile
    # 23:00) und die Sicht des 27.10. nahm Slot 0 heraus (Nachtrag 2t-N, H62 = A). Seit der Netz-Kanal erst am 31.10. beginnt
    # (``_ohne_netz_kanal``), ist auch der 26.10. Bestandstag — keine Naht vor dem 27.10., die Sicht zählt alle 24 Stunden.
    vor = {"27": vor_feld, "28": vor_feld, "fehler": None, "andere": {}}
    if art == "bestand":
        t1 = {"sicht": s["t1_fenster"], "zeile": s["t1_fenster"], "fehler": None, "andere": {},
              "stunden": [s["stunde"][0]] * 11 + [s["stunde"][1]] * 13}
    else:
        t1 = {"sicht": s["t1_tag"], "fehler": None, "andere": {}}
    return {"einzug": {"zeilen": [("2026-10-29 11:00", "eingefroren")],
                       "quellen": [("eingefroren", "eingefroren:" + fa.alt), ("spiegel", fa.neu)],
                       "t1_quelle": "2026-10-29 10:00"},
            "vor_t1": {"nachtlauf": vor, "tag_neu": vor, "bereich": vor},
            "tag_von_t1": {"nachtlauf": t1, "tag_neu": t1, "30": s["nach"]}}


async def _sprengsatz(w, fa: Feldart, art: str):
    """``bestand``: Zeile ``vorher`` wieder der frühere HA-Sensor, Nachtlauf 28.10.; ``kanal``: Kanal-Quelle vor T1 wieder
    ``spiegel`` des früheren Sensors, «Aus Home Assistant neu übernehmen» 28.10. Gibt den sichtbaren Wert am 28.10."""
    if art == "bestand":
        await w.db.execute(text("update _bak_zuordnung_wechsel set vorher=:v where sensor_key=:k and aufgehoben_durch is null"),
                           {"v": json.dumps({"art": "ha", "entity_id": fa.alt}), "k": fa.key})
    else:
        await w.db.execute(text("update _bak_kanal_quelle set familie='spiegel', statistic_id=:s where familie='eingefroren'"),
                           {"s": fa.alt})
    await w.db.commit()
    await zurueck(w)
    if art == "bestand":
        await nachtlauf(w, D28)
    else:
        await werkbank(w, "spiegel_abgleich_tag", {"datum": D28.isoformat()})
    return P.r3((await _stand(w, D28))["sicht"].get(fa.ziel))


async def _ohne_trenne(w, monkeypatch, fa: Feldart):
    """Zweiter Sprengsatz (nur Bestandstage): ``snapshot/eingefroren.trenne`` aus — das Feld steht mit der HA-Entität des
    zugeordneten Sensors in der Tagestabelle, nicht mit dem Kanal-Schlüssel. Gibt die Tageszeile des Tags von T1."""
    import backend.services.snapshot.eingefroren as EF

    async def _aus(_db, _a, _d, eintraege):
        return eintraege, {}
    orig = EF.trenne
    monkeypatch.setattr(EF, "trenne", _aus)
    try:
        await zurueck(w)
        await nachtlauf(w, D29)
        return P.r3((await _stand(w, D29))["zeile"].get(fa.ziel))
    finally:
        monkeypatch.setattr(EF, "trenne", orig)


@pytest.mark.parametrize("name,art", FAELLE)
async def test_feldart_behaelt_vor_t1_und_mischt_am_tag_von_t1(db, monkeypatch, stehende_uhr, tmp_path, name, art):  # noqa: F811
    """Je Feldart und Art: Einzug (eine Zeile «eingefroren», Kanal-Marke), behaltener Wert vor T1 nach Nachtlauf, «Tag neu
    aggregieren» und Bereich trotz Berichtigung des früheren Sensors, Tag von T1 als Mischung, andere Felder bitgleich zum Lauf
    ohne Wechsel. Sprengsatz (Kopf-Docstring) ⇒ der 28.10. zeigt den berichtigten früheren Sensor; an Bestandstagen zweiter
    Sprengsatz ``trenne`` aus ⇒ der Tag von T1 ist keine Mischung mehr (Wert ≠ Soll)."""
    fa = FELDARTEN[name]
    w = await feld_welt(db, monkeypatch, tmp_path, fa, art)
    ist = {"einzug": await _einzug(w, fa), "vor_t1": await _laeufe_vor_t1(w, fa, art),
           "tag_von_t1": await _tag_von_t1(w, fa, art)}
    assert ist == _soll(fa, art)
    if art == "bestand":
        t1_ohne = await _ohne_trenne(w, monkeypatch, fa)
        assert t1_ohne != fa.soll["t1_fenster"], t1_ohne
        print(f"SPRENGSATZ {name}/{art} trenne aus: Tag von T1 {t1_ohne} statt {fa.soll['t1_fenster']}")
    gelesen = await _sprengsatz(w, fa, art)
    print(f"SPRENGSATZ {name}/{art} früherer Sensor: 28.10. {gelesen} statt {fa.soll['vor']}")
    assert gelesen == fa.soll["berichtigt"]
