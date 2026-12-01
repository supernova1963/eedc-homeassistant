"""Sensorwechsel U2 Lauf b «Fragen» (Rechenweg ``opus-berichte/SENSORWECHSEL-U2-RECHENWEG-2026-11-19.md`` F8, F9, F10; Bauplan
Nr. 138–145). Proben mit Sprengsatz — **über die Routen**, in der Welt der a2-Proben (Lab-Zeilen, HA-Attrappe, Stundenlauf
«:05»; die Welt ist hier kopiert, Stand 25.11.2026, weil ``test_sensorwechsel_u2a2_proben`` sich mit «Ein Sensor je Feld»
ändert).

**Seit «Ein Sensor je Feld» (Abschnitt 1, Konzept ``konzept-ein-sensor-je-feld-2026-11-24.md`` §3):** «Bisherige Werte bleiben»
auf einen HA-Sensor legt den **Einzug** an (L1): ab T1 (der ersten Stunde, für die HA dem zugeordneten Sensor Statistik führt)
gilt nur er, die Stunde T1 zählt ihn ab 0 (L2), die Zeile «Quelle gewechselt» steht an T1 + 1 h mit ``vorher`` eingefroren (L3).
Das Ansetzen (``ansatz.py``) gilt nur noch für den **Altbestand 4.3.2** — offene Zeilen von Hand (``_offen_von_hand``), angesetzt
vom Stundenlauf, ohne Stundenwahl und ohne Schritt 1.

* F9 — die Prüf-Antwort ``…/quelle/pruefen`` nennt seit Abschnitt 3 T1 und die Werte davor (``bleiben.angaben``); «Der neue
  Sensor zählt ab» und seine Ablehnungen (422) sind entfallen. Vorschau = Lauf: ``test_ein_sensor_je_feld_abschnitt3``.
* F10 — «Grund nachtragen» mit derselben Frage: entfernt mit «Grund nachtragen» (Weg B, Sitzung B2), ebenso a-K N2/N3.
* Nachlauf sichtbar — der Lauf des Ansetzens trägt ``art = ansetzen``, der des Einzugs ``art = einzug`` (die Lese-Route
  ``wartende-wechsel`` ist mit Abschnitt 3 entfallen).
* F8 — Live heute/gestern je Geltungsabschnitt.

Schwesterdateien: test_sensorwechsel_u2a2_proben.py (der Dienst), test_sensorwechsel_u2a1_proben.py (die Leser),
test_ein_sensor_je_feld_proben.py (Einzug).
"""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm.attributes import flag_modified

from backend.models import activity_log, mqtt_gateway_mapping  # noqa: F401 — Tabellen der Routen (Teil-Schema der Fixture)
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import Kanal
from backend.models.zuordnung_wechsel import ZuordnungWechsel
from backend.services.zuordnung_wechsel import zeitpunkt as zw
from backend.tests.test_sensorwechsel_u2a1_proben import ALT, NEU, QA, QN, Lab, _ep, _im_slot, _im_tag

STUNDE = 3600
KEY, FID = "inv:2:ladung_kwh", "inv_energy_2_ladung_kwh"
KEYS = (KEY, "inv:2:ladung_pv_kwh")
T1 = datetime(2026, 11, 10, 7)          # die Tausch-Stunde (vergangen, damit keine Sicht die Uhr des Laufs liest)


# ═══ Welt der a2-Proben (kopiert aus test_sensorwechsel_u2a2_proben, Stand 25.11.2026) ═════════════════════════════════

class Welt:
    def __init__(self, db, lab: Lab, svc, a, mids):
        self.db, self.lab, self.svc, self.a, self.mids = db, lab, svc, a, mids
        self.bis = -1                      # HA führt Zeilen mit start_ts ≤ bis

    @property
    def sitzungen(self):
        from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

        return sitzungen_wie(self.db, None)


async def _welt(db, monkeypatch, lab: Lab) -> Welt:
    """Anlage mit Wallbox (``ladung_kwh`` heute ``sensor.alt``), HA-Attrappe mit beiden Statistiken (Zeilen erst nach ihrer
    Stunde), kein Kanal, keine Reihe — die schreibt der Betrieb. Sicherungen des Einzugs in ein Wegwerf-Verzeichnis."""
    import tempfile
    from pathlib import Path

    import backend.services.ha_statistics_service as hss
    import backend.services.zuordnung_wechsel.korrektur as kr
    from backend.services.live_power_service import LivePowerService
    from backend.services.zuordnung_wechsel import einzug
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service(thread_sicher=True)
    mids = {ALT: H.sensor(svc, ALT, "kWh", has_sum=True), NEU: H.sensor(svc, NEU, "kWh", has_sum=True)}
    monkeypatch.setattr(hss, "_ha_statistics_service", svc)
    monkeypatch.setattr(kr, "ha_eingerichtet", lambda: True)
    ordner = Path(tempfile.mkdtemp(prefix="eedc-u2b-einzug-"))
    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: ordner)

    async def kurve(self, anlage, db_, tage_zurueck=0, **_k):
        return {"serien": [], "punkte": [{"zeit": f"{h:02d}:00", "werte": {}} for h in range(24)],
                "vortagsrand": [{"zeit": "23:00", "werte": {}}]}
    monkeypatch.setattr(LivePowerService, "get_tagesverlauf", kurve)
    a = Anlage(anlagenname="Lab", leistung_kwp=10.0, sensor_mapping={
        "basis": {"live": {"netzbezug_w": "sensor.netz_w"}},
        "investitionen": {"2": {"felder": {f: {"strategie": "sensor", "sensor_id": ALT} for f in ("ladung_kwh", "ladung_pv_kwh")}}}})
    db.add(a)
    await db.flush()
    db.add(Investition(anlage_id=a.id, typ="pv-module", bezeichnung="PV", leistung_kwp=10.0, anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=2, anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2025, 1, 1)))
    await db.commit()
    return Welt(db, lab, svc, a, mids)


def _ha_bis(w: Welt, bis: int) -> None:
    """HA führt die Zeilen beider Sensoren mit ``start_ts ≤ bis``."""
    if bis <= w.bis:
        return
    zeilen = [{"m": w.mids[eid], "t": e, "s": s} for eid, reihe in ((ALT, w.lab.alt), (NEU, w.lab.neu))
              for e, (_z, s) in reihe.items() if w.bis < e <= bis]
    if zeilen:
        from backend.tests.ha_lts_helfer import STAND_VERSATZ
        with w.svc._engine.begin() as c:
            c.execute(text(f"INSERT INTO statistics (metadata_id, start_ts, state, sum) VALUES (:m, :t, :s + {STAND_VERSATZ}, :s)"), zeilen)
    w.bis = bis


async def _laeufe() -> None:
    from backend.services.zuordnung_wechsel import korrektur_lauf

    for t in list(korrektur_lauf._AUFGABEN.values()):
        if not t.done():
            await t


def _frisch(w: "Welt") -> None:
    """Der Hintergrund-Lauf schreibt in eigenen Sitzungen — die Sitzung der Probe vergisst ihre geladenen Zeilen."""
    w.db.expunge_all()
    zw.vergiss(w.db)


async def _stunde(w: Welt, h: datetime) -> None:
    """Der Lauf «:05» um ``h`` wie ``scheduler.sensor_snapshot_job``: Reihe, Kanal, offene Läufe anstoßen (auch der Einzug;
    offene Zeilen des Altbestands setzt seit Entscheid H5 niemand mehr an); danach um 00:05 der Tagesabschluss des Vortags."""
    from backend.services.energie_profil._helpers import ohne_abruf
    from backend.services.energie_profil.aggregator import aggregate_day
    from backend.services.energie_profil.source import Source
    from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf
    from backend.services.sensor_snapshot_service import snapshot_anlage
    from backend.services.zuordnung_wechsel import korrektur_lauf

    _ha_bis(w, _ep(h) - STUNDE)
    a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    await snapshot_anlage(w.db, a, zeitpunkt=h)
    await w.db.commit()
    await schreibe_kanaele_im_stundenlauf(w.db, a, h)
    await w.db.commit()
    # Offene Läufe (auch die Einzüge beider Wallbox-Felder) wie ``korrektur_lauf.offene_anstossen`` — hier nacheinander: die
    # In-Memory-Datenbank der Probe hat EINE Verbindung; zwei Läufe nebeneinander mischten dort ihre Anweisungen (gemessen: drei
    # Stundenzeilen bekamen in einem Flush dieselbe ID 25 ⇒ SAWarning «Identity map already had an identity», Bericht Teil 1b
    # Nr. 6). In eedc hat jede Sitzung eine eigene Verbindung (Probe ``test_ein_sensor_je_feld_halte::test_zwei_einzuege…``).
    async with w.sitzungen() as s_:
        offen = await korrektur_lauf.offene_laeufe(s_)
    for lauf in offen:
        aufgabe = korrektur_lauf.starten(lauf, sitzungen=w.sitzungen)
        if aufgabe is not None:
            await aufgabe
    _frisch(w)
    if h.hour == 0:
        a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
        with ohne_abruf({}):                          # kein Netz: Wetter und Börsenpreis bleiben leer
            await aggregate_day(a, h.date() - timedelta(days=1), w.db, source=Source.SCHEDULER)
        await w.db.commit()


async def _wechsel(db) -> ZuordnungWechsel:
    zw.vergiss(db)
    return (await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == KEY)
                             .order_by(ZuordnungWechsel.id.desc()))).scalars().first()


async def _zeilen(db) -> list[ZuordnungWechsel]:
    zw.vergiss(db)
    return list((await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == KEY)
                                  .order_by(ZuordnungWechsel.id))).scalars().all())


async def sichten(w: Welt) -> dict:
    """Stunde, Tag, Folgetag und Monat in jeder Sicht: Kanal (Kalendertag), Tagesansicht und Tagestabelle aus der Reihe,
    Tagesabschluss aus HA-Slots und gespeichert (Rückwärts-Raster), Bereichs-Leser, Monat «Aus HA laden» und laufender Monat."""
    from backend.api.routes import aktueller_monat as am
    from backend.api.routes.ha_statistics import get_monatswerte
    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.kanal import lesen, merken
    from backend.services.snapshot.aggregator import TAGESDETAIL_AUSGABE, snapshot_tagestabelle
    from backend.services.snapshot.bereichs_leser import lade_tageswerte_je_feld
    from backend.services.snapshot.lts_aggregator import lts_tagestabelle, mischform_kwargs, wechsel_kwargs

    db, lab = w.db, w.lab
    zw.vergiss(db)
    merken.invalidiere(w.a.id)
    a = (await db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    invs = {"2": await db.get(Investition, 2)}
    D = lab.t1.replace(hour=0)
    k = (await db.execute(select(Kanal).where(Kanal.anlage_id == a.id, Kanal.key == KEY))).scalar_one()
    out = {"kanal_stunde": None, "kanal_tag": {}}
    st = await lesen.stunden(db, k, lab.e1, lab.e1 + STUNDE)
    out["kanal_stunde"] = next((round(x.change, 3) for x in st.werte if x.change is not None), None)
    for d in (D, D + timedelta(days=1), D + timedelta(days=2)):
        z = await lesen.zeitraum(db, k, _ep(d), _ep(d + timedelta(days=1)))
        out["kanal_tag"][d.date().isoformat()] = None if z.delta is None else round(z.delta, 3)
    tag, h = lab.ab_ts.date(), lab.ab_ts.hour       # der Naht-Slot im Rückwärts-Raster (Slot h endet um Tag + h)
    reihe = await snapshot_tagestabelle(db, a, invs, tag)
    lts = await lts_tagestabelle(a, invs, tag, **await wechsel_kwargs(db, a.id),     # wie der Tagesabschluss (aggregate_day)
                                 **await mischform_kwargs(db, a.id))
    out["reihe_slot"], out["reihe_tag"] = reihe.stunden[h]["wallbox"], reihe.komponenten_kwh.get("wallbox_2")
    out["ha_slot"], out["ha_tag"] = lts.stunden[h]["wallbox"], lts.komponenten_kwh.get("wallbox_2")
    tz = (await db.execute(select(TagesZusammenfassung).where(TagesZusammenfassung.anlage_id == a.id,
                                                               TagesZusammenfassung.datum == tag))).scalar_one_or_none()
    out["gespeichert_tag"] = None if tz is None else (tz.komponenten_kwh or {}).get("wallbox_2")
    feld = ("wallbox", "ladung_pv_kwh")              # dieselben Sensoren wie ``ladung_kwh`` (die Ausgabe kennt nur die Anteile)
    je = await lade_tageswerte_je_feld(db, a, invs, tag, tag, {feld: TAGESDETAIL_AUSGABE[feld]},
                                       rueckwaerts_tage=frozenset({tag}), kanal_zuerst=False)
    out["bereichs_leser"] = (je.get(tag) or {}).get(TAGESDETAIL_AUSGABE[feld])
    monat = (lab.t1.year, lab.t1.month)
    route = await get_monatswerte(a.id, *monat, db)
    out["monat_aus_ha_laden"] = next((f.differenz for i in route.investitionen for f in i.felder if f.feld == "ladung_kwh"),
                                     None)
    laufend = await am._collect_ha_statistics_data(a, *monat)
    out["monat_laufend"] = (laufend.get("inv_2_ladung_kwh") or laufend.get("inv_2_ladung_pv_kwh") or (None,))[0]
    await db.commit()
    return out


def soll(w: Welt) -> dict:
    """Das Soll jeder Sicht aus ``lab.zeilen()`` bis zur letzten Zeile, die HA führt; der Monat aus ``lab.monat_zeilen()``."""
    lab, bis = w.lab, w.bis
    D = lab.t1.replace(hour=0)
    tag, h = lab.ab_ts.date(), lab.ab_ts.hour

    def bis_jetzt(wo):
        return lambda t: _ep(t) <= bis and wo(t)
    rt = lab.soll(bis_jetzt(_im_tag(tag)))
    im_monat = bis_jetzt(lambda t: (t.year, t.month) == (lab.t1.year, lab.t1.month))
    monat = round(sum(z for e, z in lab.monat_zeilen() if im_monat(datetime.fromtimestamp(e))), 3)
    return {
        "kanal_stunde": lab.soll(bis_jetzt(lambda t: t == lab.t1)),
        "kanal_tag": {(D + timedelta(days=i)).date().isoformat(): lab.soll(bis_jetzt(
            lambda t, i=i: D + timedelta(days=i) <= t < D + timedelta(days=i + 1))) for i in range(3)},
        "reihe_slot": lab.soll(bis_jetzt(_im_slot(tag, h))), "reihe_tag": rt,
        "ha_slot": lab.soll(bis_jetzt(_im_slot(tag, h))), "ha_tag": rt, "gespeichert_tag": rt, "bereichs_leser": rt,
        "monat_aus_ha_laden": monat, "monat_laufend": monat,
    }


def _vergleich(ist: dict, s: dict) -> dict:
    """Die Sichten, die vom Soll abweichen (Kanal-Tage ohne volle Deckung zählen nicht: ``None``)."""
    falsch = {}
    for k, v in s.items():
        if k == "kanal_tag":
            for d, x in v.items():
                y = ist["kanal_tag"].get(d)
                if y is not None and abs(y - x) > 1e-6:
                    falsch[f"kanal_tag {d}"] = (y, x)
        elif ist[k] is None or abs(ist[k] - v) > 1e-6:
            falsch[k] = (ist[k], v)
    return falsch


def ende(U: datetime, t1: datetime = T1) -> datetime:
    """Bis zum Tagesabschluss des Tags nach dem Tausch, mindestens drei Stunden nach der Umstellung."""
    return max(U.replace(minute=0, second=0) + timedelta(hours=3), t1.replace(hour=0) + timedelta(days=2, hours=1))


class LabEinzug(Lab):
    """Die Lab-Zeilen nach der Regel «Ein Sensor je Feld»: T1 = die erste Zeile des neuen (``g``); vor T1 zählt der alte (aus
    den gespeicherten Werten), ab T1 nur der neue — die Zeile T1 mit ihrem Zuwachs ab 0 (L2), der alte zählt in T1 nichts mehr.
    Der Monat von T1 trägt nur den zugeordneten Sensor (Konzept §6 Nr. 5)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.g = min(self.neu)

    def zeilen(self) -> list[tuple[int, float]]:
        return [(e, z) for e, (z, _s) in self.alt.items() if e < self.g] + \
            [(e, z) for e, (z, _s) in self.neu.items() if e >= self.g]

    def monat_zeilen(self) -> list[tuple[int, float]]:
        return [(e, z) for e, (z, _s) in self.neu.items()]


U1030 = T1 + timedelta(hours=3, minutes=30)


class _Uhr:
    """Die Uhr der Abfrage (``abfrage.datetime``) auf ``t``."""

    def __init__(self, monkeypatch, t: datetime):
        import backend.services.zuordnung_wechsel.abfrage as ab

        class Uhr(datetime):
            @classmethod
            def now(cls, tz=None):
                return t
        self.mp, self.ab = monkeypatch, ab
        monkeypatch.setattr(ab, "datetime", Uhr)

    def aus(self):
        self.mp.setattr(self.ab, "datetime", datetime)


def _body(**k):
    from backend.api.routes.datenquellen import QuelleSetRequest

    return QuelleSetRequest(quelle="ha_app", entity_id=NEU, **k)


async def _pruefen(w: Welt, monkeypatch, U: datetime, **k) -> dict:
    from backend.api.routes.datenquellen import pruefe_feld_quelle

    uhr = _Uhr(monkeypatch, U)
    try:
        return await pruefe_feld_quelle(w.a.id, FID, _body(**k), w.db)
    finally:
        uhr.aus()


async def _abgelehnt(aufruf) -> HTTPException:
    with pytest.raises(HTTPException) as e:
        await aufruf
    return e.value


async def _umstellen(w: Welt, monkeypatch, U: datetime, **k) -> list[dict]:
    """Beide Felder der Wallbox über die Feld-Route auf den neuen Sensor (Grund «bleiben», mit ``k``)."""
    from backend.api.routes.datenquellen import set_feld_quelle

    out = []
    uhr = _Uhr(monkeypatch, U)
    try:
        for fid in (FID, "inv_energy_2_ladung_pv_kwh"):
            out.append(await set_feld_quelle(w.a.id, fid, _body(grund="fortsetzung", **k), w.db))
            await _laeufe()
            _frisch(w)
    finally:
        uhr.aus()
    return out


async def _betrieb(w: Welt, von: datetime, bis: datetime) -> None:
    for e in range(_ep(von), _ep(bis) + 1, STUNDE):
        await _stunde(w, datetime.fromtimestamp(e))


async def _bis_zur_umstellung(w: Welt, U: datetime, *, vorlauf: int = 30) -> None:
    """Der Betrieb ab ``T1 − vorlauf`` Stunden bis zur Stunde der Umstellung (der Kanal beginnt eine Stunde davor)."""
    await _betrieb(w, T1 - timedelta(hours=vorlauf), U.replace(minute=0, second=0))
    _ha_bis(w, _ep(U.replace(minute=0, second=0)) - STUNDE)


async def _update(w: Welt) -> dict:
    """Das Update auf 4.3.3: die Start-Migration (``einzug_update.migriere``, ohne Home Assistant; legt die Läufe an)."""
    from backend.services.zuordnung_wechsel.einzug_update import migriere

    async with w.sitzungen() as s_:
        erg = await migriere(s_)
        await s_.commit()
    _frisch(w)
    return erg


async def _offen_von_hand(w: Welt, U: datetime) -> list[ZuordnungWechsel]:
    """**Altbestand 4.3.2**: je Feld der Wallbox eine offene Zeile «bleiben» von Hand, wie ``verzeichne`` sie anlegte
    (``ansatz = offen``, ``ab_ts`` = erste volle Stunde ab ``U``), die Zuordnung von Hand auf den neuen Sensor. Seit «Ein Sensor
    je Feld» (L1) legt die Feld-Route den Einzug an und keine offene Zeile mehr."""
    from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, GRUND_FORTSETZUNG, HERKUNFT_WECHSEL

    a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    m = copy.deepcopy(a.sensor_mapping)
    for f in ("ladung_kwh", "ladung_pv_kwh"):
        m["investitionen"]["2"]["felder"][f]["sensor_id"] = NEU
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    zeilen = [ZuordnungWechsel(anlage_id=a.id, sensor_key=k, erklaert_ts=U, ab_ts=zw.ab_ts_aus(U), vorher=QA, nachher=QN,
                               grund=GRUND_FORTSETZUNG, herkunft=HERKUNFT_WECHSEL, ansatz=ANSATZ_OFFEN) for k in KEYS]
    w.db.add_all(zeilen)
    await w.db.commit()
    ids = [z.id for z in zeilen]
    _frisch(w)
    return [await w.db.get(ZuordnungWechsel, i) for i in ids]


# ═══ F9 — Prüf-Antwort = Lauf ═════════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_f9_pruef_antwort_ohne_ueberlappung_ist_der_lauf(db, monkeypatch, sprengsatz):
    """Umstellung 10:30, ohne Überlappung: die Prüf-Antwort nennt T1 = 07:00 (erste Zeile des neuen) und die Werte davor bis
    T1 (``bleiben.angaben``, «Ein Sensor je Feld» Abschnitt 3 — vorher aus ``ansatz.lage``: «zählt beide», Stunden, Tage). Der
    Lauf ist der Einzug (L1, Vorschau = Lauf): die Zeile «Quelle gewechselt» an T1 + 1 h mit ``vorher`` eingefroren (früher: der
    alte Sensor), Rand ``schnitt`` (L3); sie hebt die verzeichnete Zeile (``ab_ts`` 11:00) auf. Der Lauf trägt ``art = einzug``
    und bildet den 10.11. neu (die Stunden 07:00–09:00 ändern sich). Sprengsatz: ohne die Angaben (kein HA-Sensor) fehlt
    ``bleiben``."""
    import backend.services.zuordnung_wechsel.bleiben as bl
    from backend.services.zuordnung_wechsel import korrektur_lauf

    if sprengsatz:
        monkeypatch.setattr(bl, "ist_ha", lambda *_a: False)
    w = await _welt(db, monkeypatch, Lab(T1))
    await _bis_zur_umstellung(w, U1030)
    p = await _pruefen(w, monkeypatch, U1030)
    assert p["grund_erforderlich"]
    if sprengsatz:
        assert p["bleiben"] is None
        return
    b = p["bleiben"]
    assert (b["lage"], b["seit"], b["werte_bis"], b["monate"]) == ("werte_davor", T1.isoformat(), T1.isoformat(), [])
    assert b["kopf"][0] == bl.SATZ_SEIT.format(neu=NEU, seit="10.11.2026 07:00")
    r = await _umstellen(w, monkeypatch, U1030)
    verzeichnet, row = await _zeilen(db)
    assert (row.ansatz, row.ab_ts - timedelta(hours=1), row.vorher, row.nachher) == (
        "schnitt", T1, {"art": "eingefroren", "frueher": QA, "tag_von_t1_ohne_wert": True}, QN)   # 2k (N3): Vermerk «Tag von T1 vor dem Einzug ohne Wert»
    assert (verzeichnet.ab_ts, verzeichnet.aufgehoben_durch) == (T1 + timedelta(hours=4), row.id)
    lauf = next(x for x in r[0]["korrektur"] if x["sensor_key"] == KEY)
    assert lauf["art"] == "einzug" and "wartet" not in r[0]
    z = await korrektur_lauf.stand(db, lauf["lauf"])
    assert (korrektur_lauf.art(z), z["status"], z["tage"]) == ("einzug", korrektur_lauf.FERTIG, ["2026-11-10"])


# ═══ F9 — Überlappung: der Einzug ab der ersten Zeile des neuen ═════════════════════════════════════════════════════════

@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_f9_ueberlappung_einzug_ab_t1(db, monkeypatch, sprengsatz):
    """Der neue zählt schon einen Tag vorher (Überlappung, erste Zeile 09.11. 00:00); eedc läuft seit 08.11. 21:00 (Werte vor
    T1). Die Prüf-Antwort nennt T1 = die erste Zeile des neuen (kein Feld «Der neue Sensor zählt ab» mehr, Abschnitt 3); der
    Einzug (L1) zieht ab T1 ein (Zeile ``schnitt`` an T1 + 1 h, L3), danach nennt jede Sicht die Zahlen «alt bis T1
    (gespeichert), neu ab T1 ab 0» (``LabEinzug``). Sprengsatz: der Einzug bildet keinen Tag neu (``tage_der_stunden`` leer) ⇒
    der gespeicherte 09.11. trägt weiter den alten Sensor."""
    from backend.services.zuordnung_wechsel import einzug

    if sprengsatz:
        monkeypatch.setattr(einzug, "tage_der_stunden", lambda *_a: [])
    lab = LabEinzug(T1, vorgeschichte=True, schnitt=T1)
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030, vorlauf=34)
    b = (await _pruefen(w, monkeypatch, U1030))["bleiben"]
    erste = datetime.fromtimestamp(min(lab.neu))
    assert (b["lage"], b["seit"], b["werte_bis"]) == ("werte_davor", erste.isoformat(), erste.isoformat())
    await _umstellen(w, monkeypatch, U1030)
    await _betrieb(w, U1030.replace(minute=0) + timedelta(hours=1), ende(U1030))
    row = await _wechsel(db)
    assert (row.ansatz, row.ab_ts, row.vorher["art"]) == ("schnitt", erste + timedelta(hours=1), "eingefroren")
    ist, s = await sichten(w), soll(w)
    if sprengsatz:
        assert _vergleich(ist, s) != {}
        return
    assert _vergleich(ist, s) == {}, (ist, s)


# ═══ Nachlauf sichtbar ══════════════════════════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_lauf_des_updates_traegt_seine_art(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2 (offene Zeilen von Hand, Wechsel 06:40), dann das Update (H5 (b)), bevor HA eine Zeile des neuen führt:
    Fortschritt-Route und laufende Läufe tragen ``art = einzug`` (die Fläche zeigt den wartenden Einzug als laufenden Lauf; die
    Lese-Route ``wartende-wechsel`` ist mit Abschnitt 3 entfallen). Nach dem Einzug (Stundenlauf 08:05) ist die offene Zeile
    aufgehoben. Sprengsatz: der Lauf wird ohne Art angelegt ⇒ «korrektur»."""
    from backend.api.routes.sensorwechsel import korrektur_lauf_stand, korrektur_laeufe
    from backend.services.zuordnung_wechsel import korrektur_lauf

    if sprengsatz:
        alt = korrektur_lauf.anlegen

        async def ohne_art(*a, art=None, **k):
            return await alt(*a, **k)
        monkeypatch.setattr(korrektur_lauf, "anlegen", ohne_art)
    w = await _welt(db, monkeypatch, Lab(T1))
    U = T1 - timedelta(minutes=20)
    await _betrieb(w, T1 - timedelta(hours=30), T1 - timedelta(hours=1))
    _ha_bis(w, _ep(T1) - 2 * STUNDE)
    await _offen_von_hand(w, U)
    assert (await _update(w))["laeufe"] == 2
    laufend = [x for x in await korrektur_laeufe(w.a.id, db) if x["sensor_key"] == KEY]
    stand = await korrektur_lauf_stand(w.a.id, laufend[0]["lauf"], db)
    erwartet = "korrektur" if sprengsatz else "einzug"
    assert stand["art"] == erwartet and [x["art"] for x in laufend] == [erwartet]
    await _betrieb(w, T1, T1 + timedelta(hours=1))
    assert [(z.vorher["art"], z.ansatz) for z in await _zeilen(db) if z.aufgehoben_durch is None] == [("eingefroren", "schnitt")]


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_einzug_wartet_und_traegt_seine_art(db, monkeypatch, sprengsatz):
    """«bleiben» um 06:40, während Home Assistant **nicht erreichbar** ist (L1; Entscheid H3: ohne Statistik in einem
    erreichbaren Home Assistant lehnt die Route «bleiben» ab — ``test_ein_sensor_je_feld_abschnitt3``): die Route nennt den
    Lauf des Einzugs (``art = einzug``); der Lauf bleibt offen mit dem Satz «nicht erreichbar»
    (``korrektur.SATZ_NICHT_ERREICHBAR``), es steht nur die verzeichnete Zeile. Die Fortschritt-Route und die laufenden Läufe
    tragen ``art = einzug``. Der Stundenlauf 08:05 stößt ihn an, sobald HA erreichbar ist und die Zeile 07:00 führt: Zeile
    «Quelle gewechselt» an 08:00 (T1 + 1 h). Sprengsatz: der Lauf wird ohne Art angelegt ⇒ «korrektur»."""
    from backend.api.routes.sensorwechsel import korrektur_lauf_stand, korrektur_laeufe
    from backend.services.zuordnung_wechsel import korrektur_lauf
    from backend.services.zuordnung_wechsel.korrektur import SATZ_NICHT_ERREICHBAR

    if sprengsatz:
        alt = korrektur_lauf.anlegen

        async def ohne_art(*a, art=None, **k):
            return await alt(*a, **k)
        monkeypatch.setattr(korrektur_lauf, "anlegen", ohne_art)
    w = await _welt(db, monkeypatch, Lab(T1))
    U = T1 - timedelta(minutes=20)
    await _betrieb(w, T1 - timedelta(hours=30), T1 - timedelta(hours=1))
    _ha_bis(w, _ep(T1) - 2 * STUNDE)
    with monkeypatch.context() as m:
        m.setattr(type(w.svc), "is_available", property(lambda _s: False))
        r = await _umstellen(w, monkeypatch, U)
    lauf = next(x for x in r[0]["korrektur"] if x["sensor_key"] == KEY)["lauf"]
    assert [(x["sensor_key"], x["art"]) for x in r[0]["korrektur"]] == [(KEY, "einzug")] and "wartet" not in r[0]
    stand = await korrektur_lauf_stand(w.a.id, lauf, db)
    laufend = [x for x in await korrektur_laeufe(w.a.id, db) if x["lauf"] == lauf]
    erwartet = "korrektur" if sprengsatz else "einzug"
    assert stand["art"] == erwartet and [x["art"] for x in laufend] == [erwartet]
    z = await korrektur_lauf.stand(db, lauf)
    assert z["status"] == korrektur_lauf.LAEUFT and SATZ_NICHT_ERREICHBAR in str(z["fehler"])
    assert [(x.vorher, x.ansatz) for x in await _zeilen(db)] == [(QA, None)]
    await _betrieb(w, T1, T1 + timedelta(hours=1))
    row = await _wechsel(db)
    assert (row.ab_ts, row.vorher["art"], row.ansatz) == (T1 + timedelta(hours=1), "eingefroren", "schnitt")


# ═══ F8 — Live heute/gestern je Geltungsabschnitt ═══════════════════════════════════════════════════════════════════════

async def _live(w: Welt, monkeypatch, jetzt: datetime, tage_zurueck: int) -> dict:
    """``get_tages_kwh`` mit der Uhr ``jetzt``; die Zustands-Geschichte aus denselben Zeilen (wie die Saat), dazu ein
    Leistungssensor der Wallbox (Live-Komponente)."""
    import backend.services.ha_state_service as hst
    import backend.services.live_history_service as lh

    class Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return jetzt

    async def geschichte(ids, start, end):
        hist, units = {}, {}
        with w.svc._engine.begin() as c:
            for eid in ids:
                rows = c.execute(text("SELECT s.start_ts, s.state FROM statistics s JOIN statistics_meta m ON "
                                      "m.id = s.metadata_id WHERE m.statistic_id = :e AND s.start_ts >= :a AND s.start_ts < :b "
                                      "ORDER BY s.start_ts"), {"e": eid, "a": _ep(start) - STUNDE, "b": _ep(end)}).fetchall()
                if rows:
                    hist[eid] = [(datetime.fromtimestamp(t + STUNDE), float(st)) for t, st in rows]
                    units[eid] = "kWh"
        hist["sensor.wb_w"] = [(start, 0.0), (end, 0.0)]
        units["sensor.wb_w"] = "W"
        return hist, units

    class Erreichbar:
        is_available = True
    monkeypatch.setattr(lh, "get_history_normalized", geschichte)
    monkeypatch.setattr(lh, "datetime", Uhr)
    monkeypatch.setattr(hst, "get_ha_state_service", lambda: Erreichbar())
    a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    a.sensor_mapping = {**a.sensor_mapping, "investitionen": {"2": {**a.sensor_mapping["investitionen"]["2"],
                                                                     "live": {"leistung_w": "sensor.wb_w"}}}}
    try:
        return await lh.get_tages_kwh(a, w.db, tage_zurueck)
    finally:
        monkeypatch.setattr(lh, "datetime", datetime)
        await w.db.rollback()


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_f8_live_gestern_und_heute_je_abschnitt(db, monkeypatch, sprengsatz):
    """Nach dem Einzug (Umstellung 10:30, T1 = 07:00, L1–L3): Live «gestern» am Folgetag = der Tausch-Tag nach der Regel
    «Ein Sensor je Feld» — der alte bis vor T1 (00:00–07:00: 6,0), der neue ab T1 ab 0 (0,7 + 16 × 0,5 = 8,7), zusammen 14,7;
    «heute» am Tausch-Tag um 12:00 = 6,0 + 0,7 + 4 × 0,5 = 8,7; «heute» am Folgetag = nur der neue (4,5). Der eingefrorene Teil
    kommt aus dem Gespeicherten (Entscheid H6, ``snapshot/eingefroren.live_teile``), nie aus HA. Sprengsatz: ohne den
    eingefrorenen Teil (``live_teile`` leer) zählt nur der neue ab seinem ersten Stand — 8,0 (die Zahl am HEAD)."""
    import backend.services.snapshot.eingefroren as ef

    if sprengsatz:
        async def keine(*_a, **_k):
            return {}
        monkeypatch.setattr(ef, "live_teile", keine)
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030)
    await _umstellen(w, monkeypatch, U1030)
    await _betrieb(w, U1030.replace(minute=0) + timedelta(hours=1), ende(U1030))
    D = T1.replace(hour=0)
    gestern = (await _live(w, monkeypatch, D + timedelta(days=1, hours=9), 1)).get("wallbox_2")
    heute = (await _live(w, monkeypatch, D + timedelta(hours=12), 0)).get("wallbox_2")
    folgetag = (await _live(w, monkeypatch, D + timedelta(days=1, hours=9), 0)).get("wallbox_2")
    soll_tag = lab.soll(lambda t: D <= t < D + timedelta(days=1))
    soll_heute = lab.soll(lambda t: D <= t < D + timedelta(hours=12))
    soll_folgetag = lab.soll(lambda t: D + timedelta(days=1) <= t < D + timedelta(days=1, hours=9))
    assert (soll_tag, soll_heute, soll_folgetag) == (pytest.approx(14.7), pytest.approx(8.7), pytest.approx(4.5))
    if sprengsatz:
        assert gestern == pytest.approx(8.0)          # wie am HEAD: nur der neue, ab seinem ersten Stand
        return
    assert (gestern, heute, folgetag) == (pytest.approx(soll_tag), pytest.approx(round(soll_heute, 1)),
                                          pytest.approx(round(soll_folgetag, 1)))


async def test_f8_ohne_wechsel_wie_bisher(db, monkeypatch):
    """Ohne angesetzten Wechsel liest Live wörtlich wie vorher (``_energy_delta_via_statistics`` ohne Zeilen)."""
    import backend.services.live_history_service as lh

    w = await _welt(db, monkeypatch, Lab(T1))
    await _betrieb(w, T1 - timedelta(hours=30), T1 + timedelta(hours=2))
    D = T1.replace(hour=0)
    assert lh._energy_delta_via_statistics(ALT, D, D + timedelta(hours=6), []) == \
        lh._energy_delta_via_statistics(ALT, D, D + timedelta(hours=6))
    assert await lh._wechsel_der_anlage(db, (await db.execute(select(Anlage))).scalar_one()) == {}


def test_tagesmenge_aus_abschnitten():
    from backend.core.berechnungen.zaehler_naht import tagesmenge_aus_abschnitten

    assert tagesmenge_aus_abschnitten([(10.0, 16.6), (0.0, 8.7)]) == pytest.approx(15.3)
    assert tagesmenge_aus_abschnitten([(10.0, None)]) is None and tagesmenge_aus_abschnitten([]) is None
    assert tagesmenge_aus_abschnitten([(5.0, 4.0), (0.0, 1.0)]) == 1.0


# ═══ Texte aus den Vorläufen (Punkt 5) ══════════════════════════════════════════════════════════════════════════════════


def test_f8_live_schnitt_der_alte_zaehlt_nur_bis_g():
    """Live je Abschnitt mit Überlappung (``schnitt``): der alte Sensor zählt nach G weiter, gezählt wird er nur bis G (sein
    Stand um G), der neue ab G (sein Stand um G als Anker). Sprengsatz-Gegenstück: der Stand des alten am Fensterende zählte
    seine Menge nach G mit."""
    from backend.services.live_history_service import _delta_je_abschnitt
    from backend.services.zuordnung_wechsel.monat import unix

    D, G, E = datetime(2026, 11, 10), datetime(2026, 11, 10, 10), datetime(2026, 11, 11)

    class Stats:
        def get_value_at(self, eid, t, toleranz_minuten=120, short_term=False):
            stunden = (t - D).total_seconds() / 3600
            return {"alt": 100.0 + stunden, "neu": 500.0 + 0.5 * stunden}[eid]   # beide zählen den ganzen Tag

    teile = [("alt", unix(D), unix(G), False), ("neu", unix(G), unix(E), False)]
    assert _delta_je_abschnitt(Stats(), teile, E) == pytest.approx(10.0 + 7.0)     # alt 00–10 Uhr, neu 10–24 Uhr


# ═══ Korrekturrunde a-K ═════════════════════════════════════════════════════════════════════════════════════════════════

# a-K N1 (Stand-Feld, Nullpunkt), N5 (Rand-Stand epoch-genau), N8 E6 (G frühestens T1 + 1 h) und «ungeprüft» (b) prüften die
# lesende ``ansatz.lage`` — sie ist mit «Ein Sensor je Feld», Abschnitt 3 entfallen (die Prüf-Antwort liest den Einzug).

@pytest.mark.parametrize("fall", ["e8_unterstunde", "e10_gespeicherter_rand"])
async def test_ak_n8_schritte_des_ansetzens(db, monkeypatch, fall):
    """Mutanten E8, E10 am Altbestand 4.3.2 (offene Zeilen von Hand, Wechsel 10:30, Lab-Zeilen), seit H5 (b) über den Einzug
    beim Update (Stundenlauf 11:05): E8 — ein Unterstunden-Stand des alten nach T1 ist danach weg (der Einzug bildet die Stände
    ab T1 aus den Zeilen des zugeordneten Sensors); E10 — der gespeicherte Stand um T1 ist der Rand (H2), nicht HAs Wert des
    alten (M3). E7 (Schritt 1) ist entfallen («Ein Sensor je Feld»: kein Lauf liest den früheren Sensor nach)."""
    from backend.models.sensor_snapshot import SensorSnapshot

    lab = Lab(T1)
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030)
    if fall == "e8_unterstunde":                                 # ein 5-Minuten-Stand des alten um 08:30
        db.add(SensorSnapshot(anlage_id=w.a.id, sensor_key=KEY, zeitpunkt=T1 + timedelta(hours=1, minutes=30),
                              wert_kwh=999.0, quelle="ha_statistics"))
    else:                                                        # der gespeicherte Stand um T1 liegt 0,3 über HAs Wert
        st = (await db.execute(select(SensorSnapshot).where(SensorSnapshot.sensor_key == KEY,
                                                            SensorSnapshot.zeitpunkt == T1))).scalar_one()
        gespeichert = st.wert_kwh
        st.wert_kwh += 0.3
    await db.commit()
    await _offen_von_hand(w, U1030)
    await _update(w)
    await _stunde(w, U1030.replace(minute=0) + timedelta(hours=1))
    row = await _wechsel(db)
    assert (row.vorher["art"], row.ansatz, row.ab_ts) == ("eingefroren", "schnitt", T1 + timedelta(hours=1))
    if fall == "e8_unterstunde":
        assert (await db.execute(select(SensorSnapshot).where(SensorSnapshot.sensor_key == KEY,
                                                              SensorSnapshot.wert_kwh == 999.0))).first() is None
    else:
        assert row.stand_alt_ende == pytest.approx(gespeichert + 0.3)


async def test_ak_n8_e11_fremder_kanal_zieht_beim_update_ein(db, monkeypatch):
    """Mutante E11 am Altbestand 4.3.2 (offene Zeilen von Hand, Wechsel 10:30): trägt der Kanal vor T1 einen fremden Spiegel
    (``sensor.dritter``), legt das Update den Einzug an (Kriterium (q) und (z)); der Stundenlauf 11:05 führt ihn aus: ab T1 =
    07:00 Quelle ``sensor.neu``, davor die Marke ``eingefroren:sensor.dritter`` (L4), die offene Zeile aufgehoben (H5 (b)) — bis
    4.3.2 gab das Ansetzen hier auf (die Zeile verlor ``offen``)."""
    from backend.models.kanal import KanalQuelle

    w = await _welt(db, monkeypatch, Lab(T1))
    await _bis_zur_umstellung(w, U1030)
    k = (await db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    await db.execute(text("UPDATE kanal_quelle SET statistic_id = 'sensor.dritter' WHERE kanal_id = :k"), {"k": k.id})
    await db.commit()
    await _offen_von_hand(w, U1030)
    assert (await _update(w))["laeufe"] == 2
    await _stunde(w, U1030.replace(minute=0) + timedelta(hours=1))
    q = [(x.statistic_id, x.gueltig_ab) for x in (await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id)
                                                                   .order_by(KanalQuelle.gueltig_ab))).scalars()]
    assert [sid for sid, _t in q] == ["eingefroren:sensor.dritter", NEU] and q[-1][1] == _ep(T1)
    assert [(z.vorher["art"], z.ansatz) for z in await _zeilen(db) if z.aufgehoben_durch is None] == [("eingefroren", "schnitt")]


class _WsAttrappe:
    """Ein WebSocket-Transport über Stundenzeilen ``{start_ts: sum}`` (kopiert aus test_sensorwechsel_u2a2_proben):
    ``statistiken`` fasst zu month/day zusammen wie HA."""

    def __init__(self, zeilen: dict):
        self.zeilen, self.aufrufe = zeilen, []

    def statistiken(self, sids, von, bis, period="hour", types=None):
        a, b = von.timestamp(), bis.timestamp()
        roh = [(t, s) for t, s in sorted(self.zeilen.items()) if a <= t < b]
        if period in ("day", "month"):
            gruppe = {}
            for t, s in roh:
                d = datetime.fromtimestamp(t)
                k = d.replace(hour=0) if period == "day" else d.replace(day=1, hour=0)
                gruppe.setdefault(_ep(k), s)
            roh = sorted(gruppe.items())
        self.aufrufe.append((period, len(roh)))
        return {sids[0]: [{"start_ts": float(t), "sum": s, "state": s} for t, s in roh]}


def _ws_dienst(monkeypatch, zeilen: dict):
    from contextlib import contextmanager

    from backend.services.ha_statistics_service import HAStatisticsService
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service()
    ws = _WsAttrappe(zeilen)

    @contextmanager
    def ohne():
        yield None
    monkeypatch.setattr(svc, "_verbindung", ohne)
    monkeypatch.setattr(svc, "get_metadata", lambda conn, sid: object())
    monkeypatch.setattr(HAStatisticsService, "_ws", property(lambda self: ws))
    return svc, ws


def test_ak_n8_e22_ws_erste_zeile_sieht_keine_zeile_nach_bis(monkeypatch):
    """Mutante E22: über WebSocket zählt für «erste Zeile» keine Zeile nach ``bis_ts`` — wie HA führt die Attrappe die
    Monats- und Tageszeile ab ihrem Beginn, auch wenn die Stunden darin erst nach ``bis_ts`` liegen (sonst setzte eedc an,
    bevor HA die Stunde abgeschlossen hat)."""
    from backend.services import ha_statistik_rand as hr
    from backend.services.ha_statistics_service import HAStatisticsService

    zeilen = {_ep(datetime(2026, 5, 1, 10)) + i * STUNDE: float(i) for i in range(5)}
    svc, ws = _ws_dienst(monkeypatch, zeilen)

    class WieHA:
        def statistiken(self, sids, von, bis, period="hour", types=None):
            a, b = von.timestamp(), bis.timestamp()
            if period == "hour":
                return ws.statistiken(sids, von, bis, period, types)
            gruppe = {}
            for t, s_ in sorted(zeilen.items()):
                d = datetime.fromtimestamp(t)
                k = _ep(d.replace(hour=0) if period == "day" else d.replace(day=1, hour=0))
                if a <= k < b:
                    gruppe.setdefault(k, s_)
            return {sids[0]: [{"start_ts": float(t), "sum": s_, "state": s_} for t, s_ in sorted(gruppe.items())]}
    monkeypatch.setattr(HAStatisticsService, "_ws", property(lambda self: WieHA()))
    assert hr.erste_zeile(svc, "sensor.x", float(_ep(datetime(2026, 5, 1, 8)))) is None
    assert hr.erste_zeile(svc, "sensor.x", float(_ep(datetime(2026, 5, 1, 12))))["start_ts"] == _ep(datetime(2026, 5, 1, 10))


async def _umstellen_auf(w: Welt, monkeypatch, U: datetime, eid: str) -> None:
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    uhr = _Uhr(monkeypatch, U)
    try:
        for fid in (FID, "inv_energy_2_ladung_pv_kwh"):
            await set_feld_quelle(w.a.id, fid, QuelleSetRequest(quelle="ha_app", entity_id=eid, grund="fortsetzung"), w.db)
            await _laeufe()
            _frisch(w)
    finally:
        uhr.aus()


async def _quellen(db) -> list:
    from backend.models.kanal import Kanal, KanalQuelle

    k = (await db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    return [(q.gueltig_ab, q.statistic_id, round(q.offset, 3)) for q in
            (await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id).order_by(KanalQuelle.gueltig_ab))).scalars()]


async def test_ak_n4_zurueck_in_derselben_stunde_heben_sich_auf(db, monkeypatch):
    """a-K N4 nach «Ein Sensor je Feld»: A → B um 10:20 und zurück um 10:40, beide «bleiben» (je ein Einzug, L1). eedc hat vor
    T1 von A (31.10., Beginn seiner Statistik) nichts — der Einzug legt keine Zeile an, A gilt für alle Zeit (L3, «wie Daten vor
    der Änderung löschen»): der Kanal führt nur A (ab 31.10.), der Tag zählt nur A wie HA (10.11.: 6,0 + 0,6 = 6,6), und es
    bleibt keine Naht in der Reihe."""
    from backend.services.kanal import lesen
    from backend.services.zuordnung_wechsel.zeitpunkt import fortsetzungs_naehte

    lab = Lab(T1, vorgeschichte=True, schnitt=T1 + timedelta(hours=3))
    w = await _welt(db, monkeypatch, lab)
    U1 = T1 + timedelta(hours=3, minutes=20)
    await _bis_zur_umstellung(w, U1)
    await _umstellen_auf(w, monkeypatch, U1, NEU)
    await _umstellen_auf(w, monkeypatch, U1 + timedelta(minutes=20), ALT)
    await _betrieb(w, U1.replace(minute=0) + timedelta(hours=1), ende(U1))
    assert await _quellen(db) == [(lab.start, ALT, 0.0)]
    k = (await db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    D = T1.replace(hour=0)
    assert (await lesen.zeitraum(db, k, _ep(D), _ep(D + timedelta(days=1)))).delta == pytest.approx(6.6)
    zw.vergiss(db)
    assert await fortsetzungs_naehte(db, w.a.id, KEY) == []


async def test_einzug_ohne_werte_vor_t1_gilt_fuer_alle_zeit(db, monkeypatch):
    """L3: hat eedc vor T1 nichts (der Betrieb beginnt 09.11. 01:00, der Kanal 09.11. 00:00 = T1, die erste Zeile des neuen),
    legt der Einzug keine Zeile an — der neue Sensor gilt für alle Zeit («wie Daten vor der Änderung löschen»). Keine Zeile
    bleibt wirksam (auch nicht die verzeichnete mit ``ab_ts`` 10.11. 11:00), und der Tag 09.11. (Fenster 08.11. 23:00 –
    09.11. 23:00) zählt nur den neuen: 23 × 0,2 = 4,6 — aus HA wie gespeichert, nie den alten aus HA."""
    from backend.services.zuordnung_wechsel.zeitpunkt import fortsetzungs_naehte

    lab = LabEinzug(T1, vorgeschichte=True, schnitt=T1)
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030)
    await _umstellen(w, monkeypatch, U1030)
    await _betrieb(w, U1030.replace(minute=0) + timedelta(hours=1), ende(U1030))
    assert await _quellen(db) == [(min(lab.neu), NEU, 0.0)]
    ist = await sichten(w)
    zw.vergiss(db)
    assert (ist["ha_tag"], ist["gespeichert_tag"]) == (pytest.approx(4.6), pytest.approx(4.6))
    assert [z.id for z in await _zeilen(db) if z.aufgehoben_durch is None] == []
    assert await fortsetzungs_naehte(db, w.a.id, KEY) == []


async def test_ak_n8_e12_abgeleitete_kanaele_ab_g_verworfen(db, monkeypatch):
    """Mutante E12: der Einzug («bleiben», L1; früher das Ansetzen) verwirft die abhängigen abgeleiteten Kanäle ab T1 = G
    (hier der PV-Anteil der Heimladung der Wallbox) — ein Wert, der aus dem alten Kanal gerechnet war, bleibt nicht stehen."""
    from backend.models.kanal import FAMILIE_ABGELEITET, Kanal, KanalStatistik

    w = await _welt(db, monkeypatch, Lab(T1))
    await _bis_zur_umstellung(w, U1030)
    k = Kanal(anlage_id=w.a.id, key="abgeleitet:inv:2:ladung_pv_kwh", einheit="kWh", art="sum")
    db.add(k)
    await db.flush()
    db.add_all([KanalStatistik(kanal_id=k.id, start_ts=_ep(T1) + i * STUNDE, sum=999.0, state=None,
                               familie=FAMILIE_ABGELEITET) for i in range(-2, 3)])
    await db.commit()
    await _umstellen(w, monkeypatch, U1030)
    rest = [(z.start_ts, z.sum) for z in (await db.execute(select(KanalStatistik).where(KanalStatistik.kanal_id == k.id)))
            .scalars()]
    assert all(t < _ep(T1) for t, s_ in rest if s_ == 999.0) and any(t < _ep(T1) for t, _s in rest)


async def test_ak_ungeprueft_c_erste_zeile_mit_grosser_summe_zeigt_was_ha_fuehrt(db, monkeypatch):
    """«Ungeprüft» (c): beginnt die Statistik des neuen mit einer großen Summe (500,7 in der ersten Zeile), zählt eedc am
    Tag des Wechsels diese erste Zeile ab 0 — so wie Home Assistant sie als ``change`` führt (Quellentreue, L2); der alte zählt
    in der Stunde T1 nichts mehr (L2): der Tag zeigt 6,0 (alt 00:00–07:00) + 500,7 + 16 × 0,5 = 14,7 + 500. Der Befund
    «Zählerstand springt» (Lauf c) ist der Ort, das zu melden."""
    from backend.models.kanal import Kanal
    from backend.services.kanal import lesen

    lab = Lab(T1)
    lab.neu = {e: (z + (500.0 if e == lab.e1 else 0.0), s_ + 500.0) for e, (z, s_) in lab.neu.items()}
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030)
    await _umstellen(w, monkeypatch, U1030)
    await _betrieb(w, U1030.replace(minute=0) + timedelta(hours=1), ende(U1030))
    k = (await db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    tag = (await lesen.zeitraum(db, k, _ep(T1.replace(hour=0)), _ep(T1.replace(hour=0) + timedelta(days=1)))).delta
    assert tag == pytest.approx(14.7 + 500.0)
