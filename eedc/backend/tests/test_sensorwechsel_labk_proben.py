"""Sensorwechsel — Korrekturrunde «Lab-K» (Bauplan Nr. 152–157; Diagnose ``opus-berichte/SENSORWECHSEL-LAB-DIAGNOSE-F1-F3-2026-11-20.md``,
Lab-Durchläufe 1 und 2a). Proben mit Sprengsatz — je Probe die Variante ``gebaut`` und eine benannte Variante ohne die
Reparatur (``monkeypatch`` im Prozess), die rot sein muss; dazu der Mutanten-Lauf der Ablage.

* **F1** das Ansetzen füllt bis zur Stunde, bis zu der seine Lage liest (``kanal/korrektur.fuell_ende`` = letzte volle Stunde
  vor jetzt): im Stundenlauf um :05 steht die Tausch-Stunde sofort; die abhängigen abgeleiteten Kanäle schreibt es bis jetzt
  fort (auch ohne verworfene Zeile). Seit «Ein Sensor je Feld» (Abschnitt 1) nur noch für den **Altbestand 4.3.2** (offene Zeile
  von Hand, ``_offen_von_hand``); «bleiben» im Dialog zwischen H:05 und H:10 legt den **Einzug** an, der ebenso bis
  ``fuell_ende`` liest (L1/L2).
* **W9/W5** (Verwerfen-Vorschau) und die Probe der Korrektur zu F1: entfernt mit der Korrektur (Weg B, Sitzung B3a).
* **F2** Überführung des Altbestands: entfernt mit der Überführung (Weg B, Sitzung B2).
* **F4** HA-Tag mit B-0: die frühere Entität eines Zählers, die heute ein anderer Zähler trägt, liest HAs eigene Reihe
  (``lts_aggregator._plan_anwenden(orig=…)``).
* **F5** «Der neue Sensor zählt ab» und **W1/W3/W4** (Sätze der Prüf-Antwort aus dem Ansetzen): entfallen mit dem Feld und dem
  Ansetzen («Ein Sensor je Feld», Abschnitt 3).
* **W6/W2** Wortlaute der Prüf-Antwort; **H1** Bezeichnungen von Home Assistant 2026.11 in Texten und Lösungswegen.

Schwesterdateien: test_sensorwechsel_u2a2_proben.py (Ansetzen), test_sensorwechsel_u2b_proben.py (Fragen, «zählt ab»),
test_sensorwechsel_s1_verzeichnen.py, test_sensorwechsel_u3b_proben.py.
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta
import re
from pathlib import Path

import pytest
from sqlalchemy import select, text

from backend.models import activity_log, mqtt_gateway_mapping  # noqa: F401 — Tabellen der Routen (Teil-Schema der Fixture)
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
from backend.models.sensor_snapshot import SensorSnapshot
from backend.models.zuordnung_wechsel import ZuordnungWechsel
from backend.services.zuordnung_wechsel import zeitpunkt as zw

STUNDE = 3600
ALT, NEU, PVC = "sensor.alt", "sensor.neu", "sensor.pv_kontrolle"
T1 = datetime(2026, 11, 3, 23)           # die Tausch-Stunde
FELDER = {"pv": ("1", "pv_erzeugung_kwh", "inv:1:pv_erzeugung_kwh"), "wb": ("2", "ladung_kwh", "inv:2:ladung_kwh"),
          "pvk": ("3", "pv_erzeugung_kwh", "inv:3:pv_erzeugung_kwh")}


def _ep(t: datetime) -> int:
    return int(time.mktime(t.timetuple()))


E1 = _ep(T1)


# ── Welt: Anlage, HA-Attrappe, Stundenlauf, Feld-Route ──────────────────────────────────────────────────────────────

class Welt:
    def __init__(self, db, svc, a, serien):
        self.db, self.svc, self.a, self.serien = db, svc, a, serien
        self.mids: dict[str, int] = {}
        self.summe: dict[str, float] = {}
        self.naechste: dict[str, int] = {}

    @property
    def sitzungen(self):
        from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

        return sitzungen_wie(self.db, None)

    def ha_bis(self, bis: int) -> None:
        """HA führt die Stundenzeilen mit ``start_ts ≤ bis`` (``sum`` = ``state`` = laufende Summe)."""
        zeilen = []
        for eid, (ab, fn) in self.serien.items():
            e = self.naechste.get(eid, ab)
            while e <= bis:
                z = fn(e)
                if z is not None:
                    self.summe[eid] = round(self.summe.get(eid, 0.0) + z, 6)
                    zeilen.append({"m": self.mids[eid], "t": e, "s": self.summe[eid]})
                e += STUNDE
            self.naechste[eid] = e
        if zeilen:
            from backend.tests.ha_lts_helfer import STAND_VERSATZ
            with self.svc._engine.begin() as c:
                c.execute(text(f"INSERT INTO statistics (metadata_id, start_ts, state, sum) VALUES (:m, :t, :s + {STAND_VERSATZ}, :s)"), zeilen)

    def kurz(self, eid: str, von: datetime, bis: datetime) -> None:
        """HAs Kurzzeitstatistik für ``eid`` in ``[von, bis)``: der Zuwachs der Stunde gleich auf zwölf Zeilen verteilt."""
        ab, fn = self.serien[eid]
        s, zeilen = 0.0, []
        for e in range(ab, _ep(bis), STUNDE):
            z = fn(e) or 0.0
            for k in range(12):
                s = round(s + z / 12, 6)
                if _ep(von) <= e + k * 300 < _ep(bis):
                    zeilen.append({"m": self.mids[eid], "t": e + k * 300, "s": s})
        from backend.tests.ha_lts_helfer import STAND_VERSATZ
        with self.svc._engine.begin() as c:
            c.execute(text(f"INSERT INTO statistics_short_term (metadata_id, start_ts, state, sum) VALUES (:m, :t, :s + {STAND_VERSATZ}, :s)"),
                      zeilen)


async def _welt(db, monkeypatch, serien: dict, zuordnung: dict) -> Welt:
    import backend.services.ha_statistics_service as hss
    import backend.services.zuordnung_wechsel.korrektur as kr
    from backend.services.live_power_service import LivePowerService
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service(thread_sicher=True)
    monkeypatch.setattr(hss, "_ha_statistics_service", svc)
    monkeypatch.setattr(kr, "ha_eingerichtet", lambda: True)

    async def kurve(self, anlage, db_, tage_zurueck=0, **_k):
        return {"serien": [], "punkte": [{"zeit": f"{h:02d}:00", "werte": {}} for h in range(24)],
                "vortagsrand": [{"zeit": "23:00", "werte": {}}]}
    monkeypatch.setattr(LivePowerService, "get_tagesverlauf", kurve)
    inv = {i: {"felder": {f: {"strategie": "sensor", "sensor_id": zuordnung[k]}}} for k, (i, f, _key) in FELDER.items()
           if k in zuordnung}
    basis = {"live": {"netzbezug_w": "sensor.netz_w"}}
    for feld in ("einspeisung", "netzbezug"):
        if feld in zuordnung:
            basis[feld] = {"strategie": "sensor", "sensor_id": zuordnung[feld]}
    a = Anlage(anlagenname="Lab-K", leistung_kwp=10.0, sensor_mapping={"basis": basis, "investitionen": inv})
    db.add(a)
    await db.flush()
    db.add(Investition(id=1, anlage_id=a.id, typ="pv-module", bezeichnung="PV", leistung_kwp=5.0, anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=2, anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=3, anlage_id=a.id, typ="pv-module", bezeichnung="PV2", leistung_kwp=5.0, anschaffungsdatum=date(2024, 1, 1)))
    await db.commit()
    w = Welt(db, svc, a, serien)
    for eid in serien:
        w.mids[eid] = H.sensor(svc, eid, "kWh", has_sum=True)
    return w


async def _laeufe() -> None:
    from backend.services.zuordnung_wechsel import korrektur_lauf

    for t in list(korrektur_lauf._AUFGABEN.values()):
        if not t.done():
            await t


def _frisch(w: Welt) -> None:
    w.db.expunge_all()
    zw.vergiss(w.db)


async def _anlage(w: Welt) -> Anlage:
    return (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()


async def _lauf(w: Welt, h: datetime) -> list:
    """Der Stundenlauf um ``h``:05 wie ``scheduler.sensor_snapshot_job`` (Reihe, Kanal-Spiegel, offene Läufe — auch der Einzug —,
    nacheinander: die In-Memory-Datenbank hat eine Verbindung). Returns die Zustände der angestoßenen Läufe."""
    from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf
    from backend.services.sensor_snapshot_service import snapshot_anlage
    from backend.services.zuordnung_wechsel import korrektur_lauf

    w.ha_bis(_ep(h) - STUNDE)
    a = await _anlage(w)
    await snapshot_anlage(w.db, a, zeitpunkt=h)
    await w.db.commit()
    await schreibe_kanaele_im_stundenlauf(w.db, a, h)
    await w.db.commit()
    async with w.sitzungen() as s_:
        offen = await korrektur_lauf.offene_laeufe(s_)
    erg = []
    for lauf in offen:
        aufgabe = korrektur_lauf.starten(lauf, sitzungen=w.sitzungen)
        if aufgabe is not None:
            await aufgabe
        async with w.sitzungen() as s_:
            erg.append(await korrektur_lauf.stand(s_, lauf))
    _frisch(w)
    return erg


async def _update(w: Welt) -> dict:
    """Das Update auf 4.3.3: die Start-Migration (``einzug_update.migriere``, ohne Home Assistant; legt die Läufe an)."""
    from backend.services.zuordnung_wechsel.einzug_update import migriere

    async with w.sitzungen() as s_:
        erg = await migriere(s_)
        await s_.commit()
    _frisch(w)
    return erg


async def _betrieb(w: Welt, von: datetime, bis: datetime) -> None:
    for e in range(_ep(von), _ep(bis) + 1, STUNDE):
        await _lauf(w, datetime.fromtimestamp(e))


def _uhr(monkeypatch, U: datetime) -> None:
    """Die Uhr der Routen (Abfrage, Prüf-Route, Vorschau) auf ``U``."""
    import backend.api.routes.datenquellen as dq
    import backend.services.zuordnung_wechsel.abfrage as ab
    import backend.services.zuordnung_wechsel.korrektur as kr

    class Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return U
    for m in (ab, dq, kr):
        monkeypatch.setattr(m, "datetime", Uhr)


def _uhr_aus(monkeypatch) -> None:
    import backend.api.routes.datenquellen as dq
    import backend.services.zuordnung_wechsel.abfrage as ab
    import backend.services.zuordnung_wechsel.korrektur as kr

    for m in (ab, dq, kr):
        monkeypatch.setattr(m, "datetime", datetime)


async def _umstellen(w: Welt, monkeypatch, U: datetime, feld: str, neu: str, **k):
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    w.ha_bis(_ep(U.replace(minute=0, second=0)) - STUNDE)
    _uhr(monkeypatch, U)
    try:
        inv, f, _key = FELDER[feld]
        out = await set_feld_quelle(w.a.id, f"inv_energy_{inv}_{f}", QuelleSetRequest(quelle="ha_app", entity_id=neu, **k), w.db)
    finally:
        _uhr_aus(monkeypatch)
    await _laeufe()
    _frisch(w)
    return out


async def _offen_von_hand(w: Welt, U: datetime, feld: str, neu: str) -> ZuordnungWechsel:
    """**Altbestand 4.3.2** — eine offene Zeile «bleiben» von Hand, wie ``verzeichne`` sie anlegte (``ansatz = offen``, ``ab_ts``
    = erste volle Stunde ab ``U``), die Zuordnung von Hand auf ``neu``. Seit «Ein Sensor je Feld» (L1) legt die Feld-Route den
    Einzug an und keine offene Zeile mehr; solche Zeilen aus 4.3.2 führt das Update über den Einzug (``einzug_update``, H5)."""
    import copy

    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, GRUND_FORTSETZUNG, HERKUNFT_WECHSEL
    from backend.services.zuordnung_wechsel.zeitpunkt import ab_ts_aus

    w.ha_bis(_ep(U.replace(minute=0, second=0)) - STUNDE)
    inv, f, key = FELDER[feld]
    a = await _anlage(w)
    m = copy.deepcopy(a.sensor_mapping)
    alt = m["investitionen"][inv]["felder"][f]["sensor_id"]
    m["investitionen"][inv]["felder"][f]["sensor_id"] = neu
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    row = ZuordnungWechsel(anlage_id=a.id, sensor_key=key, erklaert_ts=U, ab_ts=ab_ts_aus(U), vorher={"art": "ha", "entity_id": alt},
                           nachher={"art": "ha", "entity_id": neu}, grund=GRUND_FORTSETZUNG, herkunft=HERKUNFT_WECHSEL,
                           ansatz=ANSATZ_OFFEN)
    w.db.add(row)
    await w.db.commit()
    _frisch(w)
    return row


async def _pruefen(w: Welt, monkeypatch, U: datetime, feld: str, neu: str, **k) -> dict:
    from backend.api.routes.datenquellen import QuelleSetRequest, pruefe_feld_quelle

    _uhr(monkeypatch, U)
    try:
        inv, f, _key = FELDER[feld]
        out = await pruefe_feld_quelle(w.a.id, f"inv_energy_{inv}_{f}", QuelleSetRequest(quelle="ha_app", entity_id=neu, **k),
                                       w.db)
    finally:
        _uhr_aus(monkeypatch)
    _frisch(w)
    return out


async def _kanal(w: Welt, key: str) -> dict[int, float]:
    """``{start_ts: sum + Versatz der Quelle}`` des Schlüssels."""
    k = (await w.db.execute(select(Kanal).where(Kanal.anlage_id == w.a.id, Kanal.key == key))).scalar_one_or_none()
    if k is None:
        return {}
    quellen = (await w.db.execute(select(KanalQuelle.gueltig_ab, KanalQuelle.offset).where(KanalQuelle.kanal_id == k.id)
                                  .order_by(KanalQuelle.gueltig_ab))).all()
    zeilen = (await w.db.execute(select(KanalStatistik.start_ts, KanalStatistik.sum).where(KanalStatistik.kanal_id == k.id)))
    out = {}
    for t, s in zeilen.all():
        off = max((q for q in quellen if q[0] <= t), key=lambda q: q[0], default=(0, 0.0))[1]
        out[int(t)] = None if s is None else round(float(s) + float(off), 6)
    return out


def _stunde(kanal: dict[int, float], e: int):
    """Zuwachs der Kanal-Stunde ``e`` (``None``: die Zeile fehlt)."""
    if e not in kanal or e - STUNDE not in kanal:
        return None
    return round(kanal[e] - kanal[e - STUNDE], 6)


def _soll_ende(monkeypatch) -> None:
    """Sprengsatz F1: das Füllen endet wieder am Soll-Ende der Leser (70 Minuten Verzug), die Lage des Ansetzens liest wie
    am HEAD ``7311ad345`` bis zur letzten vollen Stunde (``ansatz.lage``)."""
    import sys

    import backend.services.kanal.korrektur as kk
    from backend.services.kanal.lesen import soll_ende

    def alt(jetzt_ts: int) -> int:
        if sys._getframe(1).f_code.co_name == "lage":
            return (int(jetzt_ts) // STUNDE) * STUNDE - STUNDE
        return soll_ende(jetzt_ts)
    monkeypatch.setattr(kk, "fuell_ende", alt)


START = T1 - timedelta(days=2)
_TAUSCH = {ALT: (_ep(START) - 5 * STUNDE, lambda e: 0.6 if e < E1 else (0.2 if e == E1 else None)),
           NEU: (E1, lambda e: 0.7 if e == E1 else 0.6), PVC: (_ep(START) - 5 * STUNDE, lambda e: 2.0)}


# ── F1 ────────────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("variante", ["gebaut", "soll_ende"])
async def test_f1_update_einzug_im_stundenlauf_fuellt_die_tauschstunde(db, monkeypatch, tmp_path, variante):
    """Altbestand 4.3.2 (offene Zeile von Hand, Wechsel 23:24), dann das Update (Start-Migration legt den Einzug an, H5 (b)):
    Tausch-Stunde 23:00 (alt +0,2, neu +0,7). Der Stundenlauf 00:05 führt den Einzug aus: T1 = 23:00, die Kanalzeile 23:00 steht
    sofort und zählt nur den neuen ab 0 (L2: 0,7), die offene Zeile ist aufgehoben, gültig nur die Zeile «eingefroren» ab
    T1 + 1 h. Sprengsatz «soll_ende» (70 Minuten Verzug ⇒ liest bis 22:00) ⇒ der Einzug findet keine Zeile des neuen, keine
    Zeile 23:00."""
    if variante == "soll_ende":
        _soll_ende(monkeypatch)
    _einzug_uhr(monkeypatch, T1 + timedelta(hours=1, minutes=5), tmp_path)
    w = await _welt(db, monkeypatch, _TAUSCH, {"pv": ALT, "pvk": PVC})
    await _betrieb(w, START, T1)
    await _offen_von_hand(w, T1 + timedelta(minutes=24), "pv", NEU)
    assert (await _update(w))["laeufe"] == 1
    w.ha_bis(E1)
    erg = await _lauf(w, T1 + timedelta(hours=1))
    stunde = _stunde(await _kanal(w, FELDER["pv"][2]), E1)
    if variante == "soll_ende":
        assert stunde is None
        return
    assert [(z["status"], z["fuellen"]["anlass"], z["fuellen"]["t1"]) for z in erg] == [("fertig", "update", E1)]
    zeilen = [(z.ab_ts, (z.vorher or {}).get("art")) for z in (await w.db.execute(
        select(ZuordnungWechsel).where(ZuordnungWechsel.aufgehoben_durch.is_(None)))).scalars()]
    assert zeilen == [(T1 + timedelta(hours=1), "eingefroren")]
    assert stunde == pytest.approx(0.7)                                    # L2: nur der neue, ab 0


def _einzug_uhr(monkeypatch, U: datetime, ordner: Path) -> None:
    """Die Uhr des Einzugs (``einzug.datetime``; der Lauf startet nach dem Commit der Route) auf ``U``, Sicherung nach
    ``ordner``."""
    from backend.services.zuordnung_wechsel import einzug

    class Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return U
    monkeypatch.setattr(einzug, "datetime", Uhr)
    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: ordner)


@pytest.mark.parametrize("variante", ["gebaut", "soll_ende"])
async def test_f1_dialog_zwischen_h05_und_h10_loescht_keine_zeile(db, monkeypatch, tmp_path, variante):
    """Der Stundenlauf 00:05 hat die Zeile 23:00 des alten geschrieben (0,2); «bleiben» um 00:07 legt den Einzug an («Ein Sensor
    je Feld», L1), der sofort läuft und bis zur letzten vollen Stunde liest (``fuell_ende`` = 23:00): T1 = 23:00 (erste Zeile
    des neuen), die Zeile 23:00 zählt nur den neuen ab 0 (L2: 0,7), die Zeile «Quelle gewechselt» steht an T1 + 1 h. Sprengsatz
    «soll_ende» (70 Minuten Verzug ⇒ bis 22:00) ⇒ keine Zeile des neuen bis dahin, nichts ersetzt (0,2) — seit Abschnitt 3
    (Entscheid H3) lehnt schon die Route «bleiben» ab (422), sie liest bis zur selben Stunde wie der Einzug; vorher wartete der
    Einzug."""
    if variante == "soll_ende":
        _soll_ende(monkeypatch)
    U = T1 + timedelta(hours=1, minutes=7)
    _einzug_uhr(monkeypatch, U, tmp_path)
    w = await _welt(db, monkeypatch, _TAUSCH, {"pv": ALT, "pvk": PVC})
    await _betrieb(w, START, T1 + timedelta(hours=1))
    assert _stunde(await _kanal(w, FELDER["pv"][2]), E1) == pytest.approx(0.2)        # der alte allein, vor dem Einzug
    if variante == "soll_ende":
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as e:
            await _umstellen(w, monkeypatch, U, "pv", NEU, grund="fortsetzung")
        assert e.value.status_code == 422
        await w.db.rollback()
    else:
        await _umstellen(w, monkeypatch, U, "pv", NEU, grund="fortsetzung")
    stunde = _stunde(await _kanal(w, FELDER["pv"][2]), E1)
    zeilen = [(z.ab_ts, (z.vorher or {}).get("art")) for z in (await w.db.execute(
        select(ZuordnungWechsel).where(ZuordnungWechsel.aufgehoben_durch.is_(None)))).scalars()]
    if variante == "soll_ende":
        assert stunde == pytest.approx(0.2) and ("eingefroren" not in [a for _t, a in zeilen])
        return
    assert stunde == pytest.approx(0.7)
    assert zeilen == [(T1 + timedelta(hours=1), "eingefroren")]


@pytest.mark.parametrize("variante", ["gebaut", "ohne_fortschreiben"])
async def test_f1_abgeleiteter_kanal_der_tauschstunde(db, monkeypatch, tmp_path, variante):
    """Altbestand 4.3.2 (offene Zeile von Hand): Ladezähler der Wallbox in der Tausch-Stunde getauscht (Wechsel 23:24), dann das
    Update (H5 (b)): der PV-Anteil der Heimladung (``abgeleitet:inv:2:ladung_pv_kwh``) trägt die Zeile 23:00 direkt nach dem
    Einzug um 00:05; die Wallbox zählt in der Stunde T1 nur den neuen (L2: 0,8). Sprengsatz «ohne_fortschreiben» (der Einzug zieht
    die abgeleiteten Kanäle nicht nach, ``konsistenz.abgeleitete_nachziehen`` ohne Wirkung) ⇒ die Zeile fehlt."""
    if variante == "ohne_fortschreiben":
        import backend.services.kanal.konsistenz as ko

        async def nichts(*_a, **_k):
            return 0
        monkeypatch.setattr(ko, "abgeleitete_nachziehen", nichts)
    _einzug_uhr(monkeypatch, T1 + timedelta(hours=1, minutes=5), tmp_path)
    ab0 = _ep(START) - 5 * STUNDE
    serien = {ALT: (ab0, lambda e: 1.2 if e < E1 else (0.4 if e == E1 else None)), NEU: (E1, lambda e: 0.8 if e == E1 else 1.2),
              PVC: (ab0, lambda e: 2.0), "sensor.einsp": (ab0, lambda e: 0.5), "sensor.netz": (ab0, lambda e: 0.3)}
    w = await _welt(db, monkeypatch, serien, {"wb": ALT, "pvk": PVC, "einspeisung": "sensor.einsp", "netzbezug": "sensor.netz"})
    await _betrieb(w, START, T1)
    await _offen_von_hand(w, T1 + timedelta(minutes=24), "wb", NEU)
    assert (await _update(w))["laeufe"] == 1
    w.ha_bis(E1)
    await _lauf(w, T1 + timedelta(hours=1))
    abgeleitet = await _kanal(w, "abgeleitet:inv:2:ladung_pv_kwh")
    assert (E1 in abgeleitet) is (variante == "gebaut")
    assert _stunde(await _kanal(w, FELDER["wb"][2]), E1) == pytest.approx(0.8)      # L2: nur der neue, ab 0


# ── W9 / W5: Verwerfen-Vorschau ────────────────────────────────────────────────────────────────────────────────────


# ── F4: HA-Tag mit B-0, eine Entität in zwei Zählern ───────────────────────────────────────────────────────────────

async def _f4_welt(db, monkeypatch, wechsel: list[tuple[str, str, str, datetime, str]], zuordnung: dict) -> tuple:
    """Anlage mit PV (inv 1) und Wallbox (inv 2), HA führt alle Sensoren stündlich vom 22. bis 26.10. (``sensor.wb_alt``
    1,08 kWh/h, ``sensor.pv_alt`` 0,36 kWh/h); ``wechsel``: ``(Schlüssel, vorher, nachher, ab_ts, ansatz)``."""
    import backend.services.ha_statistics_service as hss
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service(thread_sicher=True)
    monkeypatch.setattr(hss, "_ha_statistics_service", svc)
    raten = {"sensor.wb_alt": 1.08, "sensor.pv_alt": 0.36, "sensor.wb_neu": 1.32}
    for eid, rate in raten.items():
        mid = H.sensor(svc, eid, "kWh", has_sum=True)
        s, zeilen = 0.0, []
        for e in range(_ep(datetime(2026, 10, 22)), _ep(datetime(2026, 10, 27)), STUNDE):
            s = round(s + rate, 6)
            zeilen.append({"m": mid, "t": e, "s": s})
        with svc._engine.begin() as c:
            c.execute(text(f"INSERT INTO statistics (metadata_id, start_ts, state, sum) VALUES (:m, :t, :s + {H.STAND_VERSATZ}, :s)"), zeilen)
    inv = {"1": {"felder": {"pv_erzeugung_kwh": {"strategie": "sensor", "sensor_id": zuordnung["pv"]}}},
           "2": {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": zuordnung["wb"]}}}}
    a = Anlage(anlagenname="F4", leistung_kwp=10.0, sensor_mapping={"basis": {}, "investitionen": inv})
    db.add(a)
    await db.flush()
    db.add(Investition(id=1, anlage_id=a.id, typ="pv-module", bezeichnung="PV", leistung_kwp=5.0, anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=2, anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2024, 1, 1)))
    for key, alt, neu, ab, ansatz in wechsel:
        db.add(ZuordnungWechsel(anlage_id=a.id, sensor_key=key, erklaert_ts=ab, ab_ts=ab, vorher={"art": "ha", "entity_id": alt},
                                nachher={"art": "ha", "entity_id": neu}, grund="fortsetzung", herkunft="wechsel", ansatz=ansatz))
    await db.commit()
    return a, {"1": await db.get(Investition, 1), "2": await db.get(Investition, 2)}


@pytest.mark.parametrize("variante", ["gebaut", "ohne_orig"])
async def test_f4_frueherer_sensor_eines_zaehlers_ist_heute_der_eines_anderen(db, monkeypatch, variante):
    """Lab P3 (Drift-Hinweis «27,0 → 9,0 kWh am 25.10.»): die Wallbox wechselte von ``wb_alt`` auf ``wb_neu``, das PV-Feld
    danach irrtümlich von ``pv_alt`` auf ``wb_alt``. Der HA-Tag 24.10. liest für die Wallbox ``wb_alt`` (24 × 1,08 = 25,92)
    und für die PV ``pv_alt`` (8,64). Sprengsatz «ohne_orig» (Ersetzung in der schon ersetzten Reihe) ⇒ Wallbox 8,64."""
    import backend.services.snapshot.lts_aggregator as la
    from backend.services.snapshot.lts_aggregator import get_komponenten_tageskwh_lts, wechsel_kwargs

    if variante == "ohne_orig":
        original = la._plan_anwenden

        def ohne(reihen, plan, *, streng=True, orig=None):
            return original(reihen, plan, streng=streng)
        monkeypatch.setattr(la, "_plan_anwenden", ohne)
    a, invs = await _f4_welt(db, monkeypatch, [
        ("inv:2:ladung_kwh", "sensor.wb_alt", "sensor.wb_neu", datetime(2026, 11, 18, 11), "schnitt"),
        ("inv:1:pv_erzeugung_kwh", "sensor.pv_alt", "sensor.wb_alt", datetime(2026, 11, 20, 2), "schnitt")],
        {"pv": "sensor.wb_alt", "wb": "sensor.wb_neu"})
    ha = await get_komponenten_tageskwh_lts(a, invs, date(2026, 10, 24), **await wechsel_kwargs(db, a.id))
    assert ha.get("pv_1") == pytest.approx(8.64)
    assert ha.get("wallbox_2") == pytest.approx(25.92 if variante == "gebaut" else 8.64)


async def test_f4_zwei_zaehler_derselben_entitaet_mit_verschiedener_geschichte_lesen_nicht_aus_ha(db, monkeypatch):
    """Tragen zwei Zähler heute dieselbe Entität, aber an diesem Tag verschiedene (eine hatte vorher ``pv_alt``), führt die
    Tabelle je Entität nur eine Reihe — der Tag liest nicht aus HA (Snapshot-Pfad; der Drift-Hinweis schweigt für den Tag).
    Sprengsatz im Mutanten-Lauf: ohne die Prüfung in ``_slot_plan`` las ein Zähler die Geschichte des anderen."""
    from backend.services.snapshot.lts_aggregator import get_komponenten_tageskwh_lts, wechsel_kwargs

    a, invs = await _f4_welt(db, monkeypatch, [
        ("inv:1:pv_erzeugung_kwh", "sensor.pv_alt", "sensor.wb_alt", datetime(2026, 11, 20, 2), "schnitt")],
        {"pv": "sensor.wb_alt", "wb": "sensor.wb_alt"})
    assert await get_komponenten_tageskwh_lts(a, invs, date(2026, 10, 24), **await wechsel_kwargs(db, a.id)) == {}


# ── F5, W1, W3, W4: entfallen mit «Der neue Sensor zählt ab» und dem Ansetzen («Ein Sensor je Feld», Abschnitt 3) ──────────
# Die Prüf-Antwort zu «bleiben» nennt seither T1, die Werte davor und die Monate ab T1 (test_ein_sensor_je_feld_abschnitt3).

# ── W6, W2: Stände und erster Wert der Prüf-Antwort ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("variante", ["gebaut", "nur_stundenzeile"])
async def test_w6_stand_jetzt_aus_der_kurzzeitstatistik(monkeypatch, variante):
    """W6: in der Stunde des Tauschs führt HA für den neuen Sensor nur Fünf-Minuten-Zeilen — der Dialog nennt seinen Stand
    jetzt (0,5). Sprengsatz «nur_stundenzeile» ⇒ keine Angabe."""
    import backend.services.kanal.angaben as ag
    from backend.tests import ha_lts_helfer as H

    if variante == "nur_stundenzeile":
        monkeypatch.setattr(ag, "_stand_kurzzeit", lambda *a: None)
    jetzt = datetime(2026, 11, 19, 23, 44)

    class Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return jetzt
    monkeypatch.setattr(ag, "datetime", Uhr)
    svc = H.mach_service(thread_sicher=True)
    mid = H.sensor(svc, NEU, "kWh", has_sum=True)
    for k in range(1, 6):
        H.zeile(svc, mid, jetzt - timedelta(minutes=5 * k + 5), state=0.5 - 0.1 * (k - 1) + H.STAND_VERSATZ,
                sum_wert=0.5 - 0.1 * (k - 1), tabelle="statistics_short_term")
    stand = await ag.zaehlerstand_ha_jetzt(svc, 0, "sum", NEU)
    assert stand == (pytest.approx(0.5 + H.STAND_VERSATZ) if variante == "gebaut" else None)   # Stand = Summe + Versatz (Teil B)


async def test_w2_erster_eigener_wert_aus_kanal_oder_reihe(db):
    """W2: «Eigene Werte seit …» nennt den frühesten eigenen Wert — der Kanal (seit 08.10.) vor der Reihe (seit 29.10.)."""
    from backend.services.zuordnung_wechsel.abfrage import Frage, _details

    a = Anlage(anlagenname="W2", leistung_kwp=10.0, sensor_mapping={})
    db.add(a)
    await db.flush()
    db.add(Investition(id=2, anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2024, 1, 1)))
    k = Kanal(anlage_id=a.id, key="inv:2:ladung_kwh", einheit="kWh", art="sum")
    db.add(k)
    await db.flush()
    for d in range(8, 31):
        db.add(KanalStatistik(kanal_id=k.id, start_ts=int(datetime(2026, 10, d, 12).timestamp()), sum=float(d), state=float(d),
                              familie="spiegel"))
    db.add(SensorSnapshot(anlage_id=a.id, sensor_key="inv:2:ladung_kwh", zeitpunkt=datetime(2026, 10, 29, 12), wert_kwh=1.0,
                          quelle="ha_statistics"))
    await db.flush()
    f = Frage("inv:2:ladung_kwh", {"art": "keine"}, {"art": "keine"}, True)
    await _details(db, a.id, f, None, datetime(2026, 11, 20, 1))
    assert (f.erster_wert.date(), f.tage) == (date(2026, 10, 8), 23)


# ── H1: Bezeichnungen von Home Assistant 2026.11 ───────────────────────────────────────────────────────────────────

REPO = Path(__file__).resolve().parents[3]
_ORTE = (REPO / "docs" / "daten-checker", REPO / "eedc" / "backend" / "services", REPO / "eedc" / "frontend" / "src")


def _h1_verstoesse(texte: list[tuple[str, str]]) -> list[str]:
    """«Wert anpassen» gibt es in HA nicht; «Entwicklerwerkzeuge → Statistik» nur als älterer Weg neben dem neuen."""
    aus = []
    for name, t in texte:
        if "Wert anpassen" in t:
            aus.append(f"{name}: «Wert anpassen»")
        for teil in t.split("Entwicklerwerkzeuge → Statistik")[:-1]:
            if "Werkzeuge → Statistik" not in teil[-200:] and "Werkzeuge →\n" not in teil[-200:]:
                aus.append(f"{name}: «Entwicklerwerkzeuge → Statistik» ohne den Weg von HA 2026.11")
    return aus


def _h1_texte() -> list[tuple[str, str]]:
    """Dazu die Handbücher als ganze Dateien (Korrekturrunde U3-K, Nachmessung Lab-K LK-B4: der Handteil des Daten-Checker-
    Handbuchs außerhalb der erzeugten Abschnitte trug noch «Wert anpassen»), Zeilenumbrüche wie Leerzeichen."""
    out = []
    for ort in _ORTE:
        for p in ort.rglob("*"):
            if p.suffix in (".py", ".ts", ".tsx", ".md") and "test" not in p.name and p.is_file():
                out.append((p.name, p.read_text(encoding="utf-8").replace("*", "")))
    for p in (REPO / "docs").glob("HANDBUCH_*.md"):
        out.append((p.name, re.sub(r"\s+", " ", p.read_text(encoding="utf-8").replace("*", ""))))
    return out


def test_h1_bezeichnungen_von_home_assistant_2026_11():
    """H1 (Übersetzung des Lab-Frontends, HA 2026.11.2): Weg «Einstellungen → Werkzeuge → Statistik», Symbol «Summe anpassen»;
    der ältere Weg nur in Klammern daneben. Sprengsatz: ein eingeschobener Satz alter Fassung wird gefunden."""
    texte = _h1_texte()
    assert len(texte) > 300
    assert _h1_verstoesse(texte) == []
    alt = "Lösung in Home Assistant: Entwicklerwerkzeuge → Statistik → den Sensor suchen → beim Symbol „Wert anpassen“."
    assert len(_h1_verstoesse([("eingeschoben", alt)])) == 2
