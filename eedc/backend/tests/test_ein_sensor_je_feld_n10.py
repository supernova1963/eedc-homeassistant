"""«Ein Sensor je Feld», Nachtrag N10 — **ein Feld, das an einem Tag leer ist, steht nicht in der Auswahl des Tags**
(Konzept N10 Fassung 2, Entscheid Gernot 28.11.2026, Option I).

Die Regel führt zwei Bausteine zusammen: H59 (Teil 2s — gelöschte Werte eines Auswahl-Felds des E-Autos) und R-D1 (Gernot
22.11.2026 — ein Feld zählt vor dem **bestätigten** Beginn seiner Quelle nicht). Ein leeres Regel-Feld (Wallbox und E-Auto:
«Ladung gesamt», «Heim: PV», «Heim: Netz») steht in der Auswahl des Tags wie «Keine»; davor zählt, was ohne das Feld zählt.

**Maß ist die Sicht** (Energieprofil → Tage, Cockpit → Tag, Cockpit → Monat) in vier Lagen des Felds A:

* ``V`` — A von Anfang an zugeordnet, seine Quelle beginnt erst um T1;
* ``S`` — A später zugeordnet (erste Zuordnung nach T1, Statistik ab T1);
* ``B`` — A hatte eine frühere Quelle, Wechsel mit «Bisherige Werte bleiben» (die alten Werte bleiben bis T1);
* ``L`` — derselbe Wechsel mit «Daten vor der Änderung löschen» (vor T1 zählt A nichts, die Auswahl gilt wie ohne A).

Vergleichswelten: ``O`` — A nie zugeordnet; ``M`` — A mit der neuen Quelle, Statistik von Anfang an; ``MA`` — A mit der alten
Quelle, nie gewechselt. Am Tag von T1 gilt für die Wallbox-Regel (Regel 1) die Stunde (2l), für jede andere Regel die
Tagesgrenze (Konzept §5: am Tag des Beginns zählt der bisherige Wert den ganzen Tag).

Die Proben der Regeln 4 (Betriebsart-Zähler der Wärmepumpe), 5 (K3 der Wärmepumpe) und 6 (Leistungspfad) messen, ob die Lage
in v4.3.2 schon richtig ist (Konzept §5: bauen nur bei Rot).

Die Datei liest keine Wanduhr (stehende Uhr) und hat keine Zeitumstellung im Zeitraum der Welt.

Schwesterdateien: test_ein_sensor_je_feld_n9.py (Welt, Läufe, Sicht), test_ein_sensor_je_feld_2s.py (H59),
test_ein_sensor_je_feld_2l.py (Wallbox am Tag der Grenze stundengenau), test_sensorwechsel_wegb_loeschen_proben.py (Welt).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_feld_keine as K
import backend.tests.test_ein_sensor_je_feld_n9 as N
import backend.tests.welt_stundenlauf as P
from backend.tests.test_ein_sensor_je_feld_n9 import dbs  # noqa: F401
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

START = N.START                     # 30.10. 00:00; die Statistiken beginnen am 28.10. 23:00


@dataclass(frozen=True)
class Zeit:
    """Die Zeitachse einer Welt: Beginn der Quelle von A (``t1``), Zeitpunkt des Wechsels (Lagen S/B/L), Ende der Läufe."""

    t1: datetime
    wechsel: datetime
    ende: datetime
    tage: tuple

    @property
    def jetzt(self) -> datetime:
        return self.ende + timedelta(minutes=20)

    @property
    def t1_tag(self) -> date:
        return self.t1.date()


#: T1 im abgeschlossenen Oktober (die Welt der roten Probe aus N9: 31.10. 04:00).
OKT = Zeit(datetime(2026, 10, 31, 4), datetime(2026, 11, 1, 10, 20), datetime(2026, 11, 2, 3),
           (date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1)))
#: T1 im laufenden November, ein Tag davor (Monat des Beginns): 02.11. 04:00; die Läufe enden mit dem 02.11. (kein
#: angebrochener Tag im Monat).
NOV = Zeit(datetime(2026, 11, 2, 4), datetime(2026, 11, 2, 10, 20), datetime(2026, 11, 3, 0),
           (date(2026, 11, 1), date(2026, 11, 2)))
#: T1 am 01.11. 04:00 (Regeln 3 und 4): drei Oktobertage davor, der Tag von T1, ein Tag danach — abgeleitete Kanäle (H-2)
#: entstehen in der Welt mit dem ersten Lauf (Oktober), die Läufe enden mit dem 02.11.
NOV2 = Zeit(datetime(2026, 11, 1, 4), datetime(2026, 11, 1, 10, 20), datetime(2026, 11, 3, 0),
            (date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1), date(2026, 11, 2)))

#: Grundausstattung jeder Welt (HA-Sensor je Feld, kWh je Stunde): zwei PV-Felder, Netzbezug, Einspeisung.
GRUND = {"inv:1:pv_erzeugung_kwh": 0.6, "inv:3:pv_erzeugung_kwh": 2.0, "basis:netzbezug": 0.9, "basis:einspeisung": 0.2}


@dataclass(frozen=True)
class FeldA:
    key: str
    rate: float                     # neue Quelle (kWh je Stunde)
    alt: float                      # frühere Quelle (Lagen B, L, MA)

    @property
    def fid(self) -> str:
        _i, inv_id, feld = self.key.split(":")
        return f"inv_energy_{inv_id}_{feld}"


def _eid(key: str, zusatz: str = "") -> str:
    return "sensor." + key.replace(":", "_") + zusatz


def _gleich(r):
    return lambda _e: r


def _mapping(a, key: str, eid: Optional[str]) -> None:
    N._mapping_feld(a, key, eid)


async def _mitschrift(w, inv_id: int, modus: str, von: int, bis: int) -> None:
    """Regel 4: eine Betriebsart-Mitschrift ``modus:inv:<id>:<modus>`` mit Anteil 1,0 in jeder Stunde ``[von, bis)``."""
    from backend.models.kanal import ART_MEAN, FAMILIE_MITSCHRIFT, Kanal, KanalQuelle, KanalStatistik

    k = Kanal(anlage_id=w.a.id, key=f"modus:inv:{inv_id}:{modus}", einheit="", art=ART_MEAN)
    w.db.add(k)
    await w.db.flush()
    w.db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=von, familie=FAMILIE_MITSCHRIFT, statistic_id=f"probe:{modus}"))
    for ts in range(von, bis, P.STUNDE):
        w.db.add(KanalStatistik(kanal_id=k.id, start_ts=ts, mean=1.0, familie=FAMILIE_MITSCHRIFT))
    await w.db.commit()


def _mqtt_laeufe(monkeypatch, ab: datetime, energy_key: str, rate: float, start: float = 500.0) -> None:
    """MQTT-Rohstände eines Felds ab ``ab`` (viertelstündlich, Zähler beginnt bei ``start``), vor jedem Stundenlauf geschrieben."""
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot

    echt = P.lauf_05

    async def _lauf(w, h: datetime) -> None:
        for m in (-45, -30, -15, 0):
            t = h + timedelta(minutes=m)
            if t >= ab:
                w.db.add(MqttEnergySnapshot(anlage_id=w.a.id, timestamp=t, energy_key=energy_key,
                                            value_kwh=round(start + rate * (t - ab).total_seconds() / 3600, 6)))
        await w.db.commit()
        await echt(w, h)
    monkeypatch.setattr(P, "lauf_05", _lauf)


async def welt(db, monkeypatch, zeit: Zeit, grund: dict, a: FeldA, lage: str, *,
               mitschrift: Optional[tuple] = None, mqtt_a: bool = False, neu_ab: Optional[datetime] = None,
               mqtt_start: float = 500.0):
    """Eine Welt bis ``zeit.ende`` mit den Feldern ``GRUND`` + ``grund`` (je ein HA-Sensor ab Weltbeginn) und dem Feld A in
    der Lage ``lage`` (Modul-Docstring); der Ladezähler der Wallbox ist nur zugeordnet, wo er A ist. ``mitschrift``: ``(inv_id, modus)`` einer Betriebsart-Mitschrift über die ganze Zeit. ``mqtt_a``: A kommt aus
    MQTT (Lage V), sein erster Stand ist T1."""
    from backend.models.investition import Investition

    v = P.ep(START) - 25 * P.STUNDE
    felder = {**GRUND, **grund}
    serien = {_eid(k): (v, _gleich(r)) for k, r in felder.items()}
    if lage in ("V", "S", "B", "L") and not mqtt_a:
        serien[_eid(a.key, "_neu")] = (P.ep(neu_ab or zeit.t1), _gleich(a.rate))
    if lage == "M":
        serien[_eid(a.key, "_neu")] = (v, _gleich(a.rate))
    if lage in ("B", "L", "MA"):
        serien[_eid(a.key, "_alt")] = (v, _gleich(a.alt))
    w = await P.mach_welt(db, monkeypatch, serien, {}, mqtt=False)
    for i, typ, bez in ((4, "waermepumpe", "WP"), (5, "e-auto", "Auto")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    an = await P.anlage(w)
    for k in felder:
        _mapping(an, k, _eid(k))
    if lage in ("V", "M") and not mqtt_a:
        _mapping(an, a.key, _eid(a.key, "_neu"))
    elif lage in ("B", "L", "MA"):
        _mapping(an, a.key, _eid(a.key, "_alt"))
    if mqtt_a:
        an.sensor_mapping.setdefault("quellen", {})[a.fid] = {"quelle": "mqtt_inbound_standard"}
        _i, inv_id, feld = a.key.split(":")
        _mqtt_laeufe(monkeypatch, zeit.t1, f"inv/{inv_id}/{feld}", a.rate, mqtt_start)
    flag_modified(an, "sensor_mapping")
    await db.commit()
    if mitschrift:
        await _mitschrift(w, *mitschrift, v, P.ep(zeit.ende) + P.STUNDE)
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    bis = zeit.wechsel.replace(minute=0)
    await N.betrieb(w, START, bis)
    P.UHR.stelle(zeit.wechsel)
    w.ha_bis(P.ep(bis) - P.STUNDE)
    P.frisch(w)
    if lage in ("S", "B", "L"):
        # E-14 (15.12.2026): an «Heim: PV/Netz» des privaten E-Autos (``inv:5``) nimmt die Route keine neue Quelle mehr an
        # (``datenquellen._quelle_zulaessig``). Eine bestehende Zuordnung zählt weiter (Halt-Entscheid Master 15.12.2026,
        # Option A) — die Welt legt sie deshalb wie ein Bestand von vor E-14 an, am Riegel vorbei; geprüft wird das Lesen.
        async def _vor_e14(*_a, **_k):
            return False

        monkeypatch.setattr("backend.api.routes.datenquellen._ist_pv_netz_ohne_eingabe", _vor_e14)
        body = {"quelle": "ha_app", "entity_id": _eid(a.key, "_neu")}
        if lage != "S":
            body["grund"] = "fortsetzung" if lage == "B" else "loeschen"
        r = await K.setzen(w, a.fid, body)
        assert "fehler" not in r, r
    await N.betrieb(w, bis + timedelta(hours=1), zeit.ende)
    P.UHR.stelle(zeit.jetzt)
    P.frisch(w)
    return w


def _r(x):
    return N._r(x)


async def sicht(w, zeit: Zeit, *, tag_detail: bool = False) -> dict:
    """Die Sicht als Zahl: ``tage`` (Energieprofil → Tage, ``komponenten_kwh``), ``cockpit`` (Cockpit → Monat, Oktober und
    November) und mit ``tag_detail`` je Tag Cockpit → Tag (E-Mob- und WP-Felder)."""
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.energie_profil.tag import get_tag_detail
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen
    from backend.services.kanal import merken

    out: dict = {"tage": {}, "cockpit": {}, "tag": {}}
    P.frisch(w)
    merken.invalidiere(w.a.id)
    for t in await get_tages_zusammenfassungen(w.a.id, zeit.tage[0], zeit.tage[-1], w.db):
        out["tage"][str(t.datum)] = _r(t.komponenten_kwh or {})
    await w.db.rollback()
    for j, m in ((2026, 10), (2026, 11)):
        P.frisch(w)
        merken.invalidiere(w.a.id)
        r = await get_aktueller_monat(w.a.id, j, m, w.db)
        await w.db.rollback()
        d = r.model_dump() if hasattr(r, "model_dump") else dict(r)
        out["cockpit"][f"{j}-{m:02d}"] = {k: _r(v) for k, v in sorted(d.items())
                                         if isinstance(v, (int, float)) and not isinstance(v, bool)
                                         and (k.startswith(("emob", "wp_", "wallbox", "eauto")))}
    if tag_detail:
        for d in zeit.tage:
            P.frisch(w)
            merken.invalidiere(w.a.id)
            r = await get_tag_detail(w.a.id, d, w.db)
            await w.db.rollback()
            z = r.model_dump() if hasattr(r, "model_dump") else dict(r)
            out["tag"][str(d)] = {k: _r(v) for k, v in sorted(z.items())
                                  if k.startswith(("emob_ladung", "wp_modus_strom", "wp_strom")) and not isinstance(v, (list, dict))}
    merken.invalidiere(w.a.id)
    return out


def _protokoll(zeile: dict) -> None:
    """Eine Zeile je Probe in die Datei aus ``N10_PROTOKOLL`` (Tabelle des Berichts); ohne die Variable nichts."""
    pfad = os.environ.get("N10_PROTOKOLL")
    if pfad:
        with open(pfad, "a", encoding="utf-8") as f:
            f.write(json.dumps(zeile, default=str, ensure_ascii=False) + "\n")


def _tage_der(s: dict, keys: tuple) -> dict:
    """Je Tag die Werte der Schlüssel ``keys`` (``None`` = der Tag trägt den Schlüssel nicht)."""
    return {d: tuple(z.get(k) for k in keys) for d, z in s["tage"].items()}


# ── Regel 1: Wallbox-Ladezähler gegen E-Auto (stundengenau am Tag von T1) ──────────────────────────────────────────────

WALLBOX = FeldA("inv:2:ladung_kwh", 1.32, 1.1)
EAUTO_GESAMT = {"inv:5:ladung_kwh": 1.5}
#: Soll je Lage: Tag → (eauto_5, wallbox_2). V/S/L: vor T1 das E-Auto (24 × 1,5), am Tag von T1 das E-Auto bis 04:00
#: (4 × 1,5) und die Wallbox ab 04:00 (20 × 1,32), danach die Wallbox (24 × 1,32). B: die frühere Quelle (1,1) bis T1.
SOLL_R1 = {
    "V": {"2026-10-30": (36.0, None), "2026-10-31": (6.0, 26.4), "2026-11-01": (None, 31.68)},
    "B": {"2026-10-30": (None, 26.4), "2026-10-31": (None, 30.8), "2026-11-01": (None, 31.68)},
}
SOLL_R1["S"] = SOLL_R1["L"] = SOLL_R1["V"]


@pytest.mark.parametrize("auto", ["nur_gesamt", "mit_heim_pv"])
async def test_regel1_wallbox_deckt_erst_ab_ihrem_ersten_wert(dbs, monkeypatch, stehende_uhr, auto):  # noqa: F811
    """Regel 1 in vier Lagen; das E-Auto trägt «Ladung gesamt» (1,5) bzw. dazu «Heim: PV» (0,5) — die Heimladung ist in
    beiden Welten «Ladung gesamt». Sprengsatz (nach dem Bau): die Menge ohne «vor Beginn» ⇒ der 30.10. trägt in V keinen Wert
    des E-Autos."""
    grund = {**EAUTO_GESAMT, **({"inv:5:ladung_pv_kwh": 0.5} if auto == "mit_heim_pv" else {})}
    ist = {}
    for lage in ("V", "S", "B", "L"):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, OKT, grund, WALLBOX, lage)
            ist[lage] = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
    rot = {lage: {d: (ist[lage].get(d), s) for d, s in SOLL_R1[lage].items() if ist[lage].get(d) != s} for lage in ist}
    rot = {k: v for k, v in rot.items() if v}
    spreng = None
    if auto == "nur_gesamt":
        import backend.services.kanal.bilanz_adapter as BA

        async def _ohne_vor_beginn(*_a, **_k):
            return frozenset()
        with monkeypatch.context() as m:
            m.setattr(BA, "_vor_beginn_felder", _ohne_vor_beginn)
            w = await welt(await dbs.neu(), m, OKT, grund, WALLBOX, "V")
            spreng = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
    _protokoll({"probe": "regel1", "welt": auto, "ist": ist, "rot": rot, "sprengsatz": spreng})
    print(f"N10 Regel 1 ({auto}): {json.dumps(ist)} · rot {json.dumps(rot)} · Sprengsatz {spreng}")
    assert rot == {}
    if spreng is not None:              # die Menge ohne «vor Beginn»: der 30.10. ohne Wert des E-Autos
        assert spreng["2026-10-30"][0] is None, spreng


# ── Regel 2: Heimladung nach Quelle («Heim: Netz» gegen «Ladung gesamt»), ohne Wallbox-Zähler ───────────────────────────

NETZ = FeldA("inv:5:ladung_netz_kwh", 0.9, 0.7)
#: Soll ``eauto_5`` je Lage: V/S/L vor T1 und am Tag von T1 «Ladung gesamt» (36,0), danach «Heim: Netz» allein (21,6; «Heim: PV»
#: hat keine Quelle). B: die frühere Netz-Quelle (0,7) bis T1, dann die neue (4 × 0,7 + 20 × 0,9 = 20,8).
SOLL_R2 = {"V": {"2026-10-30": 36.0, "2026-10-31": 36.0, "2026-11-01": 21.6},
           "B": {"2026-10-30": 16.8, "2026-10-31": 20.8, "2026-11-01": 21.6}}
SOLL_R2["S"] = SOLL_R2["L"] = SOLL_R2["V"]


async def test_regel2_heimladung_nach_quelle_erst_ab_dem_ersten_wert(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    ist = {}
    for lage in ("V", "S", "B", "L"):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, NETZ, lage)
            ist[lage] = {d: z.get("eauto_5") for d, z in (await sicht(w, OKT))["tage"].items()}
    rot = {lage: {d: (ist[lage].get(d), s) for d, s in SOLL_R2[lage].items() if ist[lage].get(d) != s} for lage in ist}
    rot = {k: v for k, v in rot.items() if v}
    import backend.services.snapshot.feld_bis_grenze as G

    echt = G.tag_art
    with monkeypatch.context() as m:         # Sprengsatz (Befund F1): die Merkliste ohne die Tagesart der leeren Felder
        m.setattr(G, "tag_art", lambda g, d, leer=frozenset(): echt(g, d))
        w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, NETZ, "L")
        spreng = {d: z.get("eauto_5") for d, z in (await sicht(w, OKT))["tage"].items()}
    _protokoll({"probe": "regel2", "ist": ist, "rot": rot, "sprengsatz": spreng})
    print(f"N10 Regel 2: {json.dumps(ist)} · rot {json.dumps(rot)} · Sprengsatz L {spreng}")
    assert rot == {}
    assert spreng["2026-11-01"] == 36.0, spreng       # die Auswahl des 30.10. gälte für den 01.11.


# ── Vergleichswelten: Soll aus O (A nie), M (A neu von Anfang an), MA (A alt, nie gewechselt) ─────────────────────────────


def _soll_aus_vergleich(zeit: Zeit, lage: str, wert, o: dict, mm: dict, ma: dict, *, l_wie_o: bool = False) -> dict:
    """Soll je Tag: V/S/L bis einschließlich Tag von T1 wie O, danach wie M; B vor dem Tag von T1 wie MA, danach wie M (der
    Tag von T1 ist dort gemischt und zählt nicht). L in einem abgeschlossenen Monat vor T1: kein Wert (die früheren Werte sind
    gelöscht, ein abgeleiteter entsteht dort nicht — H-2). ``l_wie_o`` (Regel 4, N-845): der abgeleitete Strom je Betriebsart
    ist dort mitgeschrieben worden, während der frühere Zähler noch zählte (seit N-845 auch neben einem Zähler) — nach dem
    Löschen der früheren Werte zeigt der Tag ihn wie ohne A."""
    out = {}
    for d in zeit.tage:
        k, dd = str(d), d
        if lage == "B":
            if dd == zeit.t1_tag:
                continue
            out[k] = wert(ma, k) if dd < zeit.t1_tag else wert(mm, k)
        elif lage == "L" and not l_wie_o and (dd.year, dd.month) < (zeit.t1.year, zeit.t1.month):
            # L: die früheren Werte sind gelöscht; im abgeschlossenen Monat davor entsteht kein abgeleiteter Wert (H-2).
            out[k] = None
        else:
            out[k] = wert(o, k) if dd <= zeit.t1_tag else wert(mm, k)
    return out


async def _vergleichsprobe(dbs, monkeypatch, name: str, zeit: Zeit, grund: dict, a: FeldA, wert, *, l_wie_o: bool = False,
                           **kw) -> dict:
    s = {}
    for lage in ("O", "M", "MA", "V", "S", "B", "L"):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, zeit, grund, a, lage, **kw)
            s[lage] = await sicht(w, zeit, tag_detail=True)
    rot, ist = {}, {}
    for lage in ("V", "S", "B", "L"):
        soll = _soll_aus_vergleich(zeit, lage, wert, s["O"], s["M"], s["MA"], l_wie_o=l_wie_o)
        ist[lage] = {str(d): wert(s[lage], str(d)) for d in zeit.tage}
        r = {d: (ist[lage][d], x) for d, x in soll.items() if ist[lage][d] != x}
        if r:
            rot[lage] = r
    vergleich = {lage: {str(d): wert(s[lage], str(d)) for d in zeit.tage} for lage in ("O", "M", "MA")}
    cockpit = {lage: s[lage]["cockpit"] for lage in s}
    _protokoll({"probe": name, "ist": ist, "vergleich": vergleich, "rot": rot, "cockpit": cockpit})
    print(f"N10 {name}: ist {json.dumps(ist)} · vergleich {json.dumps(vergleich)} · rot {json.dumps(rot)}")
    return rot


# ── Regel 3: abgeleiteter PV-Anteil gegen «Heim: PV» (Gerät auf der Wallbox-Achse ohne deckende Wallbox) ────────────────

HEIM_PV = FeldA("inv:5:ladung_pv_kwh", 0.5, 0.4)


async def test_regel3_pv_anteil_vor_dem_ersten_wert_von_heim_pv(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """«Heim: PV» ab T1 = 01.11. 04:00 neben «Ladung gesamt» (kein Wallbox-Zähler). Den PV-Anteil eines Tags zeigt keine
    Tagessicht (Cockpit → Tag nur gemessen); Maß ist *Cockpit → Monat* (``emob_ladung_pv_kwh``). Soll V/S/L: Oktober wie
    ohne «Heim: PV» (O, abgeleitet), November = der Tag von T1 wie O + der 02.11. wie M (je die Hälfte des Monats, gleiche
    Tage). B: Oktober wie MA (frühere Quelle), November = 01.11. 4 h MA + 20 h M, 02.11. M."""
    s = {}
    for lage in ("O", "M", "MA", "V", "S", "B", "L"):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, NOV2, EAUTO_GESAMT, HEIM_PV, lage)
            s[lage] = (await sicht(w, NOV2))["cockpit"]
    pv = {lage: {mon: z[mon].get("emob_ladung_pv_kwh") for mon in z} for lage, z in s.items()}
    o, mm, ma = pv["O"], pv["M"], pv["MA"]
    soll = {"V": {"2026-10": o["2026-10"], "2026-11": round(o["2026-11"] / 2 + mm["2026-11"] / 2, 2)},
            "B": {"2026-10": ma["2026-10"],
                  "2026-11": round(ma["2026-11"] / 2 * 4 / 24 + mm["2026-11"] / 2 * 20 / 24 + mm["2026-11"] / 2, 2)}}
    soll["S"] = soll["V"]
    # L: die früheren Werte von «Heim: PV» sind gelöscht; einen abgeleiteten Anteil gibt es im abgeschlossenen Oktober nicht
    # (H-2: er entsteht nur im laufenden Monat, im Oktober trug die frühere Quelle) — die Ladung zählt dort ohne Aufteilung.
    soll["L"] = {"2026-10": None, "2026-11": soll["V"]["2026-11"]}
    ist = {lage: {mon: None if v is None else round(v, 2) for mon, v in pv[lage].items()} for lage in ("V", "S", "B", "L")}
    rot = {lage: {mon: (ist[lage][mon], x) for mon, x in soll[lage].items() if ist[lage][mon] != x} for lage in ist}
    rot = {k: v for k, v in rot.items() if v}
    _protokoll({"probe": "regel3", "pv": pv, "soll": soll, "rot": rot, "cockpit": s})
    print(f"N10 Regel 3: PV {json.dumps(pv)} · rot {json.dumps(rot)}")
    assert rot == {}


# ── Regel 5: K3 der Wärmepumpe (Gesamtzähler gegen feine Achsen) ──────────────────────────────────────────────────────

WP_GESAMT = FeldA("inv:4:stromverbrauch_kwh", 1.0, 0.9)
WP_FEIN = {"inv:4:strom_heizen_kwh": 0.5, "inv:4:strom_warmwasser_kwh": 0.3}
#: Soll ``waermepumpe_4``: V/S/L vor T1 und am Tag von T1 die feinen Achsen (24 × 0,8), danach der Gesamtzähler (24 × 1,0).
#: B: der frühere Gesamtzähler (0,9) bis T1, dann der neue (4 × 0,9 + 20 × 1,0 = 23,6).
SOLL_R5 = {"V": {"2026-10-30": 19.2, "2026-10-31": 19.2, "2026-11-01": 24.0},
           "B": {"2026-10-30": 21.6, "2026-10-31": 23.6, "2026-11-01": 24.0}}
SOLL_R5["S"] = SOLL_R5["L"] = SOLL_R5["V"]


async def test_regel5_wp_gesamtzaehler_erst_ab_seinem_ersten_wert(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Regel 5 in vier Lagen (``/tage``). Dazu je Tag: dieselbe K3-Stufe im Tagesweg und im Nenner-Abzug der Arbeitszahl
    (``get_wp_strom_stufe_je_investition`` mit dem Tag, Klasse N-462 — «fein», solange der Gesamtzähler leer ist und am Tag
    seines Beginns, danach «gesamt»; B immer «gesamt») und, solange die feinen Achsen zählen, Cockpit → Tag (Heizen +
    Warmwasser) = Energieprofil → Tage (Befund F3)."""
    from backend.models.investition import Investition
    from backend.services.snapshot.aggregator import get_wp_strom_stufe_je_investition
    from sqlalchemy import select

    ist, td, stufe, f3, spreng = {}, {}, {}, {}, None
    for lage in ("V", "S", "B", "L"):
        with monkeypatch.context() as m:
            w = await welt(await dbs.neu(), m, OKT, WP_FEIN, WP_GESAMT, lage)
            s = await sicht(w, OKT, tag_detail=True)
            ist[lage] = {d: z.get("waermepumpe_4") for d, z in s["tage"].items()}
            td[lage] = s["tag"]
            an = await P.anlage(w)
            invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(
                Investition.anlage_id == w.a.id))).scalars()}
            stufe[lage] = {str(d): (await get_wp_strom_stufe_je_investition(w.db, an, invs, tag=d)).get("4")
                           for d in OKT.tage}
            if lage == "V":                 # Sprengsatz: die Stufe ohne den Tag (wie vor N10) ⇒ «gesamt» vor T1 (N-462)
                import backend.services.snapshot.aggregator as AG

                async def _nie(*_a, **_k):
                    return False
                m.setattr(AG, "_wp_feld_leer", _nie)
                spreng = (await get_wp_strom_stufe_je_investition(w.db, an, invs, tag=OKT.tage[0])).get("4")
            await w.db.rollback()
            f3[lage] = {d: (round((z.get("wp_strom_heizen_kwh") or 0) + (z.get("wp_strom_warmwasser_kwh") or 0), 2),
                            ist[lage].get(d)) for d, z in td[lage].items() if date.fromisoformat(d) <= OKT.t1_tag}
    rot = {lage: {d: (ist[lage].get(d), s) for d, s in SOLL_R5[lage].items() if ist[lage].get(d) != s} for lage in ist}
    rot = {k: v for k, v in rot.items() if v}
    soll_stufe = {lage: {str(d): ("gesamt" if lage == "B" or d > OKT.t1_tag else "fein") for d in OKT.tage} for lage in ist}
    _protokoll({"probe": "regel5", "ist": ist, "rot": rot, "tag_detail": td, "stufe": stufe, "f3": f3})
    print(f"N10 Regel 5: {json.dumps(ist)} · rot {json.dumps(rot)} · Stufe {json.dumps(stufe)} · F3 {json.dumps(f3)}")
    assert rot == {}
    assert stufe == soll_stufe, stufe
    assert all(a == b for lage in ("V", "S", "L") for a, b in f3[lage].values()), f3
    assert spreng == "gesamt", spreng


# ── Regel 4: gemessener Betriebsart-Zähler gegen den abgeleiteten Strom je Betriebsart ──────────────────────────────────

BA_HEIZEN = FeldA("inv:4:betriebsart_strom_heizen_kwh", 0.8, 0.7)


async def test_regel4_strom_je_betriebsart_vor_dem_ersten_wert_des_zaehlers(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Cockpit → Tag «Strom Heizen» (``wp_modus_strom_heizen_kwh``): bis zum Tag von T1 wie ohne den Betriebsart-Zähler
    (abgeleitet aus der Mitschrift), danach der gemessene Zähler. Seit N-845 schreibt eedc den abgeleiteten Kanal auch neben
    dem Zähler weiter (K2 im Schreiber gefallen; die Tagesregel «ab dem ersten ganz gedeckten Tag» bleibt beim Leser) —
    Sprengsatz: K2 im Schreiber zurück (ein Gerät mit Betriebsart-Zähler bekommt keinen Kanal) ⇒ vor T1 kein Wert."""
    wert = lambda s, d: (s["tag"].get(d) or {}).get("wp_modus_strom_heizen_kwh")      # noqa: E731
    rot = await _vergleichsprobe(dbs, monkeypatch, "regel4", NOV2, {"inv:4:stromverbrauch_kwh": 0.8}, BA_HEIZEN, wert,
                                 mitschrift=(4, "heizen"), l_wie_o=True)
    import backend.services.kanal.modus_strom as MS

    echt = MS.abzuleitende_geraete

    async def _mit_k2(db, anlage, invs, hat_feld):
        inv_map = ((anlage.sensor_mapping or {}).get("investitionen") or {})
        mit_zaehler = {i.id for i in invs if MS.hat_gemessene_betriebsart_zaehler(i, inv_map, hat_feld)}
        return {i: f for i, f in (await echt(db, anlage, invs, hat_feld)).items() if i not in mit_zaehler}
    with monkeypatch.context() as m:
        m.setattr(MS, "abzuleitende_geraete", _mit_k2)
        w = await welt(await dbs.neu(), m, NOV2, {"inv:4:stromverbrauch_kwh": 0.8}, BA_HEIZEN, "V", mitschrift=(4, "heizen"))
        spreng = wert(await sicht(w, NOV2, tag_detail=True), "2026-10-30")
    print(f"N10 regel4 Sprengsatz (K2 im Schreiber): 30.10. {spreng}")
    assert rot == {}
    assert spreng is None, spreng


# ── Monat des Beginns und laufender Monat = Summe der Tage ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("auto", ["gesamt", "fahrverbrauch"])
async def test_monat_des_beginns_ist_die_summe_der_tage(dbs, monkeypatch, stehende_uhr, auto):  # noqa: F811
    """Wallbox ab T1 (02.11. 04:00, laufender Monat; die Läufe enden mit dem 02.11.), Raten verschieden (Wallbox 1,32, E-Auto 1,5).
    ``fahrverbrauch`` (am Auto steht nur der Fahrverbrauch): *Cockpit → Monat* November (``emob_ladung_kwh``) = Σ der Tage
    (``eauto_5`` + ``wallbox_2``) — der Monat des Beginns nimmt die Tage (``geraete_leser._beginn_im_fenster``). ``gesamt`` (am
    Auto hängt eine Quelle an «Ladung gesamt»): es gilt die Monatsregel N-555 «die Zahl je Auto hat im Monat Vorrang» (kein Gegenstand
    von N10, Nachmessung Fund 3) — der Monat ist die Summe der HA-Attrappe des Autos im November. Sprengsatz (``fahrverbrauch``):
    ohne «Monat des Beginns» ⇒ der Monat ist nicht die Σ der Tage. (Nachtrag N11: bis dahin gleiche Raten, blind.)"""
    import backend.services.kanal.geraete_leser as GL

    feld = "inv:5:ladung_kwh" if auto == "gesamt" else "inv:5:verbrauch_kwh"
    wb = FeldA("inv:2:ladung_kwh", 1.32, 1.1)

    async def _lauf(m):
        w = await welt(await dbs.neu(), m, NOV, {feld: 1.5}, wb, "V")
        s = await sicht(w, NOV)
        tage = {d: (z.get("eauto_5"), z.get("wallbox_2")) for d, z in s["tage"].items()}
        summe = round(sum((e or 0) + (b or 0) for d, (e, b) in tage.items() if d.startswith("2026-11")), 2)
        ha_auto = round(w.ha_summe(_eid(feld), datetime(2026, 11, 1), datetime(2026, 12, 1)), 2)
        return tage, summe, s["cockpit"]["2026-11"].get("emob_ladung_kwh"), ha_auto
    with monkeypatch.context() as m:
        tage, summe, cockpit, ha_auto = await _lauf(m)
    spreng = None
    if auto == "fahrverbrauch":
        async def _nie(*_a, **_k):
            return False
        with monkeypatch.context() as m:
            m.setattr(GL, "_beginn_im_fenster", _nie)
            spreng = (await _lauf(m))[2]
    _protokoll({"probe": "monat", "welt": auto, "tage": tage, "summe": summe, "cockpit": cockpit, "ha_auto": ha_auto,
                "sprengsatz": spreng})
    print(f"N10 Monat ({auto}): Tage {tage} · Σ {summe} · Cockpit {cockpit} · HA Auto {ha_auto} · Sprengsatz {spreng}")
    if auto == "fahrverbrauch":
        assert round(cockpit or 0, 2) == summe, (cockpit, summe)
        assert round(spreng or 0, 2) != summe, spreng
    else:
        assert round(cockpit or 0, 2) == ha_auto != summe, (cockpit, ha_auto, summe)


# ── MQTT-Wallbox mit späterem ersten Stand ────────────────────────────────────────────────────────────────────────────


#: Soll MQTT: die Stunde des ersten Stands trägt bei MQTT keinen Zuwachs (R-D1, ``lesen._mqtt_beginn_sql``) — die Wallbox zählt
#: am 31.10. ab 05:00 (19 × 1,32 = 25,08), das E-Auto bis dahin (5 × 1,5 = 7,5); jede Stunde genau einmal.
SOLL_MQTT = {"2026-10-30": (36.0, None), "2026-10-31": (7.5, 25.08), "2026-11-01": (None, 31.68)}


async def test_mqtt_wallbox_deckt_erst_ab_ihrem_ersten_stand(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Die Wallbox liefert über MQTT, ihr erster Stand ist T1 (31.10. 04:00): vorher zählt das E-Auto, am 31.10. bis zur
    ersten Stunde mit Zuwachs der Wallbox. Sprengsatz: nur den klassischen Eintrag entfernen (nicht «wie Keine») ⇒ die
    MQTT-Wallbox deckt am 30.10. weiter, das E-Auto fehlt."""
    with monkeypatch.context() as m:
        w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, WALLBOX, "V", mqtt_a=True)
        ist = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
    rot = {d: (ist.get(d), s) for d, s in SOLL_MQTT.items() if ist.get(d) != s}
    import backend.services.snapshot.feld_bis_grenze as G

    def _nur_klassisch(mapping, keys):
        invs = dict(mapping.get("investitionen") or {})
        for key in keys:
            _i, inv_id, feld = key.split(":")
            inv = invs.get(inv_id)
            if isinstance(inv, dict) and feld in (inv.get("felder") or {}):
                invs[inv_id] = {**inv, "felder": {f: c for f, c in inv["felder"].items() if f != feld}}
        return {**mapping, "investitionen": invs}
    with monkeypatch.context() as m:
        m.setattr(G, "_ohne_felder", _nur_klassisch)
        w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, WALLBOX, "V", mqtt_a=True)
        spreng = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
    _protokoll({"probe": "mqtt_wallbox", "ist": ist, "rot": rot, "sprengsatz": spreng})
    print(f"N10 MQTT-Wallbox: {ist} · rot {rot} · Sprengsatz {spreng}")
    assert rot == {}
    assert spreng["2026-10-30"][0] is None, spreng


# ── Unbestätigte Nachfüll-Marke: es gilt der Beginn der HA-Statistik (N10, Regel 1) ─────────────────────────────────────

#: Gemessen am 1.12.2026 mit frischem Sitzungs-Merker (``test-index/stufe3/merker_frisch/``, Ist ``(36.0, None)/(7.5, 25.08)/
#: (None, 31.68)``) — die Regel 1 aus N10: die Wallbox deckt erst ab ihrem ersten Wert in Home Assistant, davor zählt das
#: E-Auto. Bis 2.12.2026 stand hier ``(None, None)/(None, 25.08)/(None, 31.68)`` («die Auswahl bleibt»): das entstand nur, weil die
#: Testwelt den Merker aus einer früheren Uhr über die simulierten Tage behielt (Entscheid Gernot 2.12.2026: an die geltende Regel
#: anpassen).
SOLL_HA_BEGINN = {"2026-10-30": (36.0, None), "2026-10-31": (7.5, 25.08), "2026-11-01": (None, 31.68)}


async def test_unbestaetigte_marke_aendert_nichts_es_gilt_der_beginn_der_ha_statistik(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Wie Produktiv Wallbox 2: die Marke der Nachfüllung trägt den Grund ``vorgeschichte_andere_quelle`` (Beginn «nicht
    bestätigt»). Für ein Feld mit HA-Sensor entscheidet N10 am Beginn der HA-Statistik (``bilanz_adapter._ha_regel_felder``),
    nicht an der Marke: vor dem ersten Wert der Wallbox zählt das E-Auto (Regel 1), ab ihm die Wallbox. Die frühere Gegenprobe
    («``MIN(start_ts)`` statt des bestätigten Beginns ⇒ die Tage davor verlieren die Wallbox») ergibt jetzt dieselbe Zahl wie die
    Regel und hat keine eigene Aussage mehr — sie ist entfallen (Bericht Test-Index Stufe 3, Phase B)."""
    with monkeypatch.context() as m:
        w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, WALLBOX, "V")
        n = (await w.db.execute(text(
            "update kanal_nachfuellung set ergebnis = json('{\"grund\": \"vorgeschichte_andere_quelle\"}') where kanal_id = "
            "(select id from kanal where anlage_id = :a and key = 'inv:2:ladung_kwh')"), {"a": w.a.id})).rowcount
        await w.db.commit()
        for d in OKT.tage:
            await P.aggregiere(w, OKT.jetzt, d)
        P.UHR.stelle(OKT.jetzt)
        ist = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
    _protokoll({"probe": "unbestaetigt", "marken": n, "ist": ist})
    print(f"N10 unbestätigte Marke: Marken {n} · {ist}")
    assert n == 1
    assert ist == SOLL_HA_BEGINN


# ── Regel 6: Leistungspfad (kW-Kurve des E-Autos vor dem ersten Wert des Leistungssensors der Wallbox) ──────────────────


async def test_regel6_kw_kurve_des_eautos_vor_dem_ersten_wert_der_wallbox(db, monkeypatch, stehende_uhr):  # noqa: F811
    """*Live → Tagesverlauf* (HA-Weg) am 30.10.: die Wallbox hat einen Leistungssensor, der erst am 31.10. Werte führt
    (Statistik und Leistungs-Kanal ab 31.10. 00:00); das E-Auto hat seinen eigenen (1 000 W um 10 und 11 Uhr). Soll: die
    Kurve des E-Autos steht da (die Leistungsreihe der Wallbox hat an dem Tag keine Werte — Nachtrag N11: entschieden an den
    Daten der Reihe, nicht am Beginn ihres Kanals); ab dem 31.10. nur die Wallbox (Regel unverändert)."""
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.services import live_tagesverlauf_service as ltv
    from backend.services import strompreis_markt_service as sms
    from backend.services.ha_state_service import get_ha_state_service

    beginn = datetime(2026, 10, 31)

    async def keine_preise(land, tag):
        return {}

    async def history(ids, start, end):
        out = {}
        for eid in ids:
            if eid == "sensor.wb_w" and start < beginn:
                out[eid] = []
            else:
                out[eid] = [(start + timedelta(hours=10), 1000.0), (start + timedelta(hours=11), 1000.0)]
        return out, {eid: "W" for eid in ids}

    monkeypatch.setattr(sms, "get_strompreis_stunden", keine_preise)
    monkeypatch.setattr(ltv, "get_history_normalized", history)
    svc = get_ha_state_service()
    monkeypatch.setattr(svc, "api_url", "http://ha.example:8123/api")
    monkeypatch.setattr(svc, "token", "token")
    a = Anlage(anlagenname="R6", leistung_kwp=10.0, sensor_mapping={})
    db.add(a)
    await db.flush()
    wb = Investition(anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2024, 1, 1))
    auto = Investition(anlage_id=a.id, typ="e-auto", bezeichnung="Auto", anschaffungsdatum=date(2024, 1, 1))
    db.add_all([wb, auto])
    await db.flush()
    a.sensor_mapping = {"basis": {"live": {"netzbezug_w": "sensor.netz_w"}},
                        "investitionen": {str(wb.id): {"live": {"leistung_w": "sensor.wb_w"}},
                                          str(auto.id): {"live": {"leistung_w": "sensor.auto_w"}}}}
    await db.commit()
    # Der Leistungs-Kanal der Wallbox (Mittelwert, Spiegel der HA-Statistik) beginnt am 31.10. 00:00, bestätigt durch die
    # Marke der Nachfüllung — so, wie der Stundenlauf ihn anlegt.
    from backend.models.kanal import ART_MEAN, FAMILIE_SPIEGEL, Kanal, KanalNachfuellung, KanalQuelle, KanalStatistik

    k = Kanal(anlage_id=a.id, key=f"inv:{wb.id}:leistung_w", einheit="W", art=ART_MEAN)
    db.add(k)
    await db.flush()
    t0 = P.ep(beginn)
    db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=t0, familie=FAMILIE_SPIEGEL, statistic_id="sensor.wb_w"))
    db.add(KanalNachfuellung(kanal_id=k.id, statistic_id="sensor.wb_w", abgeschlossen_ts=t0, ergebnis={}))
    for h in range(60):
        db.add(KanalStatistik(kanal_id=k.id, start_ts=t0 + h * P.STUNDE, mean=1000.0, familie=FAMILIE_SPIEGEL))
    await db.commit()
    P.UHR.stelle(datetime(2026, 11, 2, 12))
    from backend.services import live_sensor_config as LSC

    ist, spreng = {}, None
    monkeypatch.setattr(ltv, "datetime", P._FDT)       # die Uhr des Leistungspfads steht (der Tag aus ``tage_zurueck``)
    for zurueck, tag in ((3, "2026-10-30"), (2, "2026-10-31"), (1, "2026-11-01")):
        erg = await ltv.get_tagesverlauf(a, db, tage_zurueck=zurueck)
        ist[tag] = sorted(s["key"] for s in erg["serien"] if s["key"].startswith(("wallbox_", "eauto_")))
    with monkeypatch.context() as m:          # Sprengsatz: jede Wallbox-Serie verdrängt (wie vor N10) ⇒ das Auto fällt am 30.10.
        m.setattr(LSC, "wallbox_hat_werte", lambda *_a, **_k: True)
        erg = await ltv.get_tagesverlauf(a, db, tage_zurueck=3)
        spreng = sorted(s["key"] for s in erg["serien"] if s["key"].startswith(("wallbox_", "eauto_")))
    # 30.10.: die Kurve des E-Autos steht da; die Serie der Wallbox bleibt (ohne Wert — ihr Sensor führt noch keinen).
    soll = {"2026-10-30": sorted([f"eauto_{auto.id}", f"wallbox_{wb.id}"]), "2026-10-31": [f"wallbox_{wb.id}"],
            "2026-11-01": [f"wallbox_{wb.id}"]}
    rot = {d: (ist.get(d), s) for d, s in soll.items() if ist.get(d) != s}
    _protokoll({"probe": "regel6", "ist": ist, "rot": rot, "sprengsatz": spreng})
    print(f"N10 Regel 6: {ist} · rot {rot} · Sprengsatz {spreng}")
    assert rot == {}
    assert spreng == [f"wallbox_{wb.id}"], spreng


# ── Klasse K (Entscheid Master zu H-N10-2): im Tagesweg aus Home Assistant gilt der Beginn der HA-Statistik ────────────────


async def test_tagesweg_aus_ha_liest_den_beginn_der_ha_statistik(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Welt aus ``test_ein_sensor_je_feld_keine`` (Kanalzeilen vor dem 29.10. 23:00 gelöscht, die Marke der Nachfüllung steht,
    Home Assistant führt die Wallbox seit dem 26.10.): der Neuaufbau der Tage beim Update behält am 28.10. den Wert der Wallbox
    (24 × 1,32 = 31,68) — Gernots Prämisse «es gilt der zugeordnete Sensor, soweit Home Assistant ihm Statistik führt».
    Sprengsatz: der Tagesweg ohne den HA-Beginn (nur die erste Kanalzeile) ⇒ der 28.10. verliert die Wallbox."""
    import backend.services.kanal.bilanz_adapter as BA

    ist = {}
    for variante in ("gebaut", "sprengsatz"):
        with monkeypatch.context() as m:
            if variante == "sprengsatz":
                async def _ohne_ha(*_a, **_k):
                    return frozenset(), {}
                m.setattr(BA, "_ha_regel_felder", _ohne_ha)
            w = await K.welt(db if variante == "gebaut" else await _zweite_db(m), m)
            await K.nach_dem_update(w)
            ist[variante] = (await K.sicht(w, "wallbox_2", [K.D28]))[K.D28]
    _protokoll({"probe": "klasse_k", "ist": ist})
    print(f"N10 Klasse K: {ist}")
    assert ist == {"gebaut": 31.68, "sprengsatz": None}, ist


# ── Heim: PV am Tag seines Beginns · Grund vor dem ersten Wert (Entscheid Master H-N10-4) ────────────────────────────────

WB_HEIM_PV = FeldA("inv:2:ladung_pv_kwh", 0.5, 0.4)


async def _ohne_abgeleitet(w) -> None:
    """Die Lage der Produktiv-Kopie/Nachbau (18.03.2026): kein abgeleiteter PV-Anteil (abgeschlossener Monat, H-2)."""
    await w.db.execute(text("delete from kanal_statistik where kanal_id in (select id from kanal where key like 'abgeleitet:%')"))
    await w.db.execute(text("delete from kanal_quelle where kanal_id in (select id from kanal where key like 'abgeleitet:%')"))
    await w.db.execute(text("delete from kanal where key like 'abgeleitet:%'"))
    await w.db.commit()


async def test_heim_pv_bleibt_am_tag_seines_beginns_ohne_wert_derselben_groesse(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """«Heim: PV» der Wallbox beginnt am 31.10. 04:00, «Ladung gesamt» deckt den Tag, einen abgeleiteten PV-Anteil gibt es nicht:
    an die Stelle des Felds tritt kein Wert derselben Größe — es bleibt am Tag seines Beginns stehen und zählt ab seiner
    ersten Stunde wie in Home Assistant (20 × 0,5 = 10,0; Nachbau 18.03.2026: 1,31 wie in 4.3.2). Vor dem Beginn (30.10.)
    nennt *Cockpit → Tag* den Grund «Zähler zugeordnet, aber für diesen Tag liegen keine Zählerstände vor …», nicht «Kein
    Zähler zugeordnet». Sprengsätze: das Geschwister «Ladung gesamt» als Ersatz (wie vor H-N10-4) ⇒ 31.10. «—»; ohne die Menge
    «vor Beginn» im Tagesweg des Grunds ⇒ «Kein Zähler zugeordnet»."""
    import backend.services.kanal.bilanz_adapter as BA
    import backend.services.snapshot.aggregator as AG
    from backend.api.routes.energie_profil.tag import get_tag_detail
    from backend.core.tageswert_grund import GRUND_KEINE_ZAEHLERSTAENDE, tageswert_grund_text
    from backend.services.kanal import merken

    async def _lauf(m, variante):
        if variante == "ersatz_geschwister":
            m.setattr(BA, "GLEICHE_GROESSE", {})
        if variante == "grund_ohne_menge":
            async def _keine(*_a, **_k):
                return frozenset()
            m.setattr(AG, "_vor_beginn_des_tags", _keine)
        w = await welt(await dbs.neu(), m, OKT, {"inv:2:ladung_kwh": 1.32}, WB_HEIM_PV, "V")
        await _ohne_abgeleitet(w)
        out = {}
        for d in (date(2026, 10, 30), date(2026, 10, 31)):
            P.frisch(w)
            merken.invalidiere(w.a.id)
            td = await get_tag_detail(w.a.id, d, w.db)
            await w.db.rollback()
            out[str(d)] = (_r(td.emob_ladung_pv_kwh), td.emob_ladung_pv_grund)
        return out
    ist = {}
    for variante in ("gebaut", "ersatz_geschwister", "grund_ohne_menge"):
        with monkeypatch.context() as m:
            ist[variante] = await _lauf(m, variante)
    _protokoll({"probe": "heim_pv_tag_des_beginns", "ist": ist})
    print(f"N10 Heim: PV am Tag des Beginns: {ist}")
    keine = tageswert_grund_text(GRUND_KEINE_ZAEHLERSTAENDE, "emob_ladung_pv_kwh")
    assert ist["gebaut"]["2026-10-31"][0] == 10.0, ist
    assert ist["gebaut"]["2026-10-30"] == (None, keine), ist
    assert ist["ersatz_geschwister"]["2026-10-31"][0] is None, ist
    assert ist["grund_ohne_menge"]["2026-10-30"][1] != keine, ist


# ── Der Kanal wird über einen Produktweg gekürzt — die erste verbliebene Zeile zählt nie die Summe seit Beginn (H-N10-5) ──

def _kanal_roh_kuerzen_sql() -> str:
    """Sprengsatz der beiden Proben: der Kanal der Wallbox wird roh vor dem 31.10. gekürzt (die Marke bleibt) — der Zustand der
    Testwelt «Keine», den kein Produktweg herstellt."""
    return ("delete from kanal_statistik where start_ts < :t and kanal_id in "
            "(select id from kanal where key in ('inv:2:ladung_kwh', 'abgeleitet:inv:2:ladung_pv_kwh'))")


async def _roh_gekuerzt(w) -> None:
    await w.db.execute(text(_kanal_roh_kuerzen_sql()), {"t": P.ep(datetime(2026, 10, 31))})
    await w.db.commit()


@pytest.mark.parametrize("weg", ["werkbank_verwerfen", "daten_vor_der_aenderung_loeschen"])
async def test_gekuerzter_kanal_zeigt_den_stundenwert_aus_ha(dbs, monkeypatch, stehende_uhr, weg):  # noqa: F811
    """Den Kanal einer Wallbox mitten in der Reihe kürzen — über die Produktwege: (a) Werkbank «Werte eines Felds vor einem
    Zeitpunkt verwerfen» (31.10. 00:00, innerhalb der HA-Statistik: die Werkbank lehnt ab, E1), (b) «Daten vor der Änderung
    löschen» auf einen Sensor, dessen Statistik lange vor dem Wechsel beginnt. Der erste Tag danach zeigt den Stundenwert aus
    Home Assistant (24 × 1,32 = 31,68), nicht die Summe seit Beginn. Sprengsatz: der Kanal roh gekürzt (die Marke bleibt) ⇒ der
    31.10. trägt die Summe seit Beginn."""
    import backend.tests.test_ein_sensor_je_feld_n9 as N9

    ist, spreng = {}, None
    for variante in ("gebaut", "sprengsatz"):
        with monkeypatch.context() as m:
            if weg == "werkbank_verwerfen":
                w = await welt(await dbs.neu(), m, OKT, {}, WALLBOX, "M")
                r = await N9._werkbank(w, "verwerfen_vor_zeitpunkt", {"kanal": WALLBOX.key, "zeitpunkt": "2026-10-31T00:00"})
            else:
                w = await welt(await dbs.neu(), m, OKT, {}, WALLBOX, "L", neu_ab=START - timedelta(hours=25))
                r = {}
            if variante == "sprengsatz":
                await _roh_gekuerzt(w)
            tage = _tage_der(await sicht(w, OKT), ("wallbox_2",))
            if variante == "gebaut":
                ist = {"r": r, "tage": tage}
            else:
                spreng = tage
    _protokoll({"probe": "gekuerzter_kanal", "weg": weg, "ist": ist, "sprengsatz": spreng})
    print(f"N10 gekürzter Kanal ({weg}): {ist} · Sprengsatz {spreng}")
    if weg == "werkbank_verwerfen":
        assert "verwirft eedc nicht" in str(ist["r"].get("fehler")), ist
    assert ist["tage"] == {"2026-10-30": (31.68,), "2026-10-31": (31.68,), "2026-11-01": (31.68,)}, ist
    assert spreng["2026-10-31"] != (31.68,), spreng


async def test_mqtt_wallbox_grosser_erster_stand_zaehlt_nicht(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """MQTT-Wallbox, deren erster Zählerstand 5 000 kWh beträgt: die erste Stunde zählt nicht 5 000 — «Anfangsstand 0» gilt für eine
    HA-Summe, nicht für einen Zählerstand (bei MQTT trägt die Stunde des ersten Stands keinen Zuwachs). Die Mitschrift-Zeilen tragen
    hier den Zählerstand als Summe. Soll wie bei 500 (``SOLL_MQTT``). Sprengsatz: der erste MQTT-Stand gilt wie der Beginn einer
    HA-Statistik ⇒ der 31.10. trägt den Stand."""
    import backend.services.kanal.lesen as L

    ist, spreng = None, None
    for variante in ("gebaut", "sprengsatz"):
        with monkeypatch.context() as m:
            if variante == "sprengsatz":
                alt, neu = f"THEN '{L.BEGINN_MQTT}'", f"THEN '{L.BEGINN_HA}'"
                for name, wert in list(vars(L).items()):
                    if isinstance(wert, str) and name.isupper() and alt in wert:
                        m.setattr(L, name, wert.replace(alt, neu))
            w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, WALLBOX, "V", mqtt_a=True, mqtt_start=5000.0)
            # Die Mitschrift-Zeilen tragen die Zählerstände als Summe (5 000 ab dem ersten Stand) — so liest ein Rand den Stand.
            await w.db.execute(text("update kanal_statistik set sum = state where state is not null and kanal_id in "
                                    "(select id from kanal where key = 'inv:2:ladung_kwh')"))
            await w.db.commit()
            tage = _tage_der(await sicht(w, OKT), ("eauto_5", "wallbox_2"))
            if variante == "gebaut":
                ist = tage
            else:
                spreng = tage
    _protokoll({"probe": "mqtt_grosser_erster_stand", "ist": ist, "sprengsatz": spreng})
    print(f"N10 MQTT erster Stand 5000: {ist} · Sprengsatz {spreng}")
    assert ist == SOLL_MQTT, ist
    assert (spreng["2026-10-31"][1] or 0) > 1000, spreng


async def test_tag_status_vor_dem_ersten_wert(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Mini-Welt mit einem einzigen Feld (Ladezähler der Wallbox, Statistik ab 31.10. 04:00): der 26.10. (vor dem Betrieb, ohne
    Tageszeile — nur dort fragt die Sicht den Tag-Status) liegt ganz vor dem Beginn — der Tag-Status sagt «Für diesen Tag führt der zugeordnete Sensor noch keine Werte.» (Lage ``vor_erstem_wert``), nicht
    «kein kWh-Zähler zugeordnet». Sprengsatz: die Prüfung ohne die Zuordnung von vor dem Beginn ⇒ ``keine_zuordnung``."""
    import backend.services.energie_profil.tag_status as TS

    w = await P.mach_welt(db, monkeypatch, {P.WB: (P.ep(OKT.t1), _gleich(1.32))}, {"wb": P.WB}, mqtt=False)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, START, OKT.ende)
    P.UHR.stelle(OKT.jetzt)

    async def _status():
        P.frisch(w)
        an = await P.anlage(w)
        s = await TS.baue_tag_status(w.db, an, date(2026, 10, 26))
        await w.db.rollback()
        return s.lage, s.meldung
    ist = await _status()
    echt = TS._erwartete_keys

    async def _immer_mit_beginn(db_, anlage_, datum_, **_k):
        return await echt(db_, anlage_, datum_)
    monkeypatch.setattr(TS, "_erwartete_keys", _immer_mit_beginn)
    spreng = await _status()
    _protokoll({"probe": "tag_status_vor_erstem_wert", "ist": ist, "sprengsatz": spreng})
    print(f"N10 Tag-Status vor dem ersten Wert: {ist} · Sprengsatz {spreng}")
    assert ist == ("vor_erstem_wert", "Für diesen Tag führt der zugeordnete Sensor noch keine Werte."), ist
    assert spreng[0] == "keine_zuordnung", spreng


# ── Bleibt bei der Zuordnung von heute (Konzept N10 Fassung 2 §3): Abdeckungs-Check und MQTT-Topic-Erwartung ──────────────


async def _checker_heute(w) -> tuple:
    """Daten-Checker «Komponente ohne Zähler» (Meldungen) und die E-Autos unter einer Wallbox (MQTT-Topic-Erwartung)."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    await w.db.rollback()
    meldung = sorted(e.meldung for e in res.ergebnisse if e.code in ("komponenten_ohne_zaehler", "komponenten_zaehler_ok"))
    P.frisch(w)
    an = await P.anlage(w)
    invs = list((await w.db.execute(select(Investition).where(Investition.anlage_id == an.id))).scalars())
    autos = await DatenChecker(w.db)._eautos_unter_wallbox(an, set(), invs)
    await w.db.rollback()
    return meldung, sorted(autos)


async def test_abdeckung_und_topic_erwartung_bleiben_bei_der_zuordnung_von_heute(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Welt der Regel 1, Lage V (der Ladezähler der Wallbox ist von Anfang an zugeordnet, seine Statistik beginnt am 31.10.
    04:00). «Heute» vor dem Beginn (30.10. 12:00) zeigen Abdeckungs-Check und MQTT-Topic-Erwartung dasselbe wie nach dem Beginn:
    die Wallbox hat ihren Zähler, das E-Auto steht unter der Wallbox — kein Befund kommt hinzu oder verschwindet (Konzept §3
    «Bleibt bei der Zuordnung von heute»; gemessen im Golden Master gm26, Lab-Kopie Anlage 4). Sprengsatz: die Zuordnung des
    Tags mit der Menge «vor Beginn» ⇒ am 30.10. fehlt der Wallbox der Zähler und das E-Auto steht nicht mehr unter ihr."""
    import backend.services.snapshot.feld_bis_grenze as FBG

    echt = FBG.mapping_des_tags

    async def _mit_vor_beginn(db, anlage, datum, **_k):
        return await echt(db, anlage, datum)
    ist = {}
    for variante in ("gebaut", "sprengsatz"):
        with monkeypatch.context() as m:
            if variante == "sprengsatz":
                m.setattr(FBG, "mapping_des_tags", _mit_vor_beginn)
            w = await welt(await dbs.neu(), m, OKT, EAUTO_GESAMT, WALLBOX, "V")
            nach = await _checker_heute(w)
            P.UHR.stelle(datetime(2026, 10, 30, 12))
            vor = await _checker_heute(w)
            P.UHR.stelle(OKT.jetzt)
            ist[variante] = {"vor": vor, "nach": nach}
    _protokoll({"probe": "zuordnung_von_heute", "ist": ist})
    print(f"N10 Zuordnung von heute: {ist}")
    assert ist["gebaut"]["vor"] == ist["gebaut"]["nach"], ist["gebaut"]
    assert ist["gebaut"]["nach"][1] == ["5"], ist["gebaut"]
    assert ist["sprengsatz"]["vor"] != ist["sprengsatz"]["nach"] and ist["sprengsatz"]["vor"][1] == [], ist["sprengsatz"]


async def _zweite_db(monkeypatch):
    """Eine zweite In-Memory-Datenbank für den Sprengsatz (wie die Fixture ``db``)."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from backend.core.database import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)()
