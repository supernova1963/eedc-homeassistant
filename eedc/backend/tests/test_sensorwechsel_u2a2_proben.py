"""Sensorwechsel über die Route und den Stundenlauf — seit «Ein Sensor je Feld» (Konzept ``konzept-ein-sensor-je-feld-2026-11-24.md``
§3, Abschnitt 1) **der Einzug** (L1–L4); dazu der Einzug beim Update für offene Zeilen aus 4.3.2 (L9, Entscheid H5 = (b);
früher der Ansatz-Dienst, Rechenweg ``opus-berichte/SENSORWECHSEL-U2-RECHENWEG-2026-11-19.md``). Proben mit Sprengsatz.

**Welt.** Die Lab-Zeilen der a1-Proben (``test_sensorwechsel_u2a1_proben.Lab``: alter Zähler 1 kWh/h, die Stunde vor dem Tausch
ohne Zuwachs, in der Tausch-Stunde +0,6; neuer Zähler erste Zeile 0,7, danach 0,5 kWh/h). Home Assistant (Attrappe) führt eine
Zeile erst, wenn ihre Stunde vorbei ist (``_ha_bis``); eedc läuft je Stunde wie der Lauf «:05» (Reihe, Kanal, offene Zeilen aus
4.3.2, offene Läufe — auch der Einzug), nach Mitternacht der Tagesabschluss.

**Einzug** (Feld-Route mit Grund «Fortsetzung», die Uhr der Abfrage auf die Umstellzeit gestellt): ab T1 (erste Zeile des neuen
in HA) gilt nur der neue Sensor, die erste Zeile mit ihrem Zuwachs; der alte zählt ab T1 nichts mehr. Soll ``LabEinzug``: Stunde
0,7 · Kalendertag 14,7 · Folgetage 12,0 in jeder Sicht, Monat von T1 nur der neue (Konzept §6 Nr. 5).

**Altbestand 4.3.2** (``von_hand``): die offene Zeile wie ``verzeichne`` sie anlegt mit ``ansatz = offen``, Zuordnung von Hand
umgestellt; danach das Update (``einzug_update.migriere``, die Start-Migration): sie legt je Feld den Lauf «einzug» an, der
Stundenlauf führt ihn aus. Soll wie über die Route (``LabEinzug``: ab T1 der zugeordnete Sensor, Stunde T1 ohne Sprungmenge,
davor eingefroren); die offene Zeile ist aufgehoben (Entscheid H5 = (b)). Das Ansetzen (``beide``/``schnitt``) gibt es nicht
mehr.

Schwesterdateien: test_sensorwechsel_u2a1_proben.py (die Leser mit von Hand gesetzten Zeilen), test_sensorwechsel_s3_korrektur.py (der Lauf, den das Ansetzen mitbenutzt).
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, text

from backend.models import activity_log, mqtt_gateway_mapping  # noqa: F401 — Tabellen der Routen (Teil-Schema der Fixture)
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
from backend.models.sensor_snapshot import SensorSnapshot
from backend.models.zuordnung_wechsel import ZuordnungWechsel
from backend.services.zuordnung_wechsel import zeitpunkt as zw
from backend.tests.test_sensorwechsel_u2a1_proben import ALT, NEU, Lab, _im_slot, _im_tag

STUNDE = 3600
KEY, FID = "inv:2:ladung_kwh", "inv_energy_2_ladung_kwh"
T1 = datetime(2026, 11, 10, 7)          # die Tausch-Stunde (vergangen, damit keine Sicht die Uhr des Laufs liest)


class LabEinzug(Lab):
    """Die Lab-Zeilen unter «Ein Sensor je Feld» (Konzept §3, L1/L2): T1 = die erste Zeile, die HA dem zugeordneten (neuen) Sensor
    führt — mit Vorgeschichte deren Beginn. Es zählen der alte Sensor **vor** T1 und der neue ab T1, dessen erste Zeile mit ihrem
    Zuwachs (Anfangsstand 0); der Rest des alten in der Stunde T1 (Lab: 0,6) zählt nicht. Lab-Soll: Stunde T1 0,7 · Kalendertag
    von T1 6,0 + 0,7 + 16 × 0,5 = 14,7 · Folgetage 24 × 0,5 = 12,0. ``g`` = T1, ``ab_ts`` = T1 + 1 h (erster Stand der Quelle)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.g = min(self.neu)

    def zeilen(self) -> list[tuple[int, float]]:
        return [(e, z) for e, (z, _s) in self.alt.items() if e < self.g] + \
            [(e, z) for e, (z, _s) in self.neu.items() if e >= self.g]

    def neu_im_monat(self, wo) -> float:
        """Konzept §6 Nr. 5: der Vorschlag für den Monat von T1 trägt nur den zugeordneten Sensor (ab seiner ersten Zeile)."""
        return round(sum(z for e, (z, _s) in self.neu.items() if wo(datetime.fromtimestamp(e))), 3)


def _ep(t: datetime) -> int:
    # Örtliche Wand-Uhr ⇒ Epoch über ``fold`` (die doppelte Herbststunde eindeutig). ``time.mktime`` wählte dort je nach dem
    # vorigen Aufruf im Prozess die erste oder die zweite Stunde — das Flackern von ``u2a2::…0740[herbst_doppelt]`` unter Last.
    return int(t.timestamp())


class Welt:
    def __init__(self, db, lab: Lab, svc, a, mids):
        self.db, self.lab, self.svc, self.a, self.mids = db, lab, svc, a, mids
        self.bis = -1                      # HA führt Zeilen mit start_ts ≤ bis

    @property
    def sitzungen(self):
        from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

        return sitzungen_wie(self.db, None)


async def _welt(db, monkeypatch, lab: Lab, *, alt_entfernt: bool = False) -> Welt:
    """Anlage mit Wallbox (``ladung_kwh`` heute ``sensor.alt``), HA-Attrappe mit beiden Statistiken (Zeilen erst nach ihrer
    Stunde), kein Kanal, keine Reihe — die schreibt der Betrieb."""
    import backend.services.ha_statistics_service as hss
    import backend.services.zuordnung_wechsel.korrektur as kr
    from backend.services.live_power_service import LivePowerService
    from backend.tests import ha_lts_helfer as H

    svc = H.mach_service(thread_sicher=True)
    mids = {ALT: H.sensor(svc, ALT, "kWh", has_sum=True), NEU: H.sensor(svc, NEU, "kWh", has_sum=True)}
    monkeypatch.setattr(hss, "_ha_statistics_service", svc)
    monkeypatch.setattr(kr, "ha_eingerichtet", lambda: True)

    async def kurve(self, anlage, db_, tage_zurueck=0, **_k):
        return {"serien": [], "punkte": [{"zeit": f"{h:02d}:00", "werte": {}} for h in range(24)],
                "vortagsrand": [{"zeit": "23:00", "werte": {}}]}
    monkeypatch.setattr(LivePowerService, "get_tagesverlauf", kurve)
    if alt_entfernt:                                  # die Entität verschwindet in der Tausch-Stunde (Lab M1): keine Zeile danach
        lab.alt = {e: v for e, v in lab.alt.items() if e <= lab.e1}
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


async def _umstellen(w: Welt, U: datetime, monkeypatch, *, grund: str = "fortsetzung", von_hand: bool = False):
    """Über die Feld-Route (Grund «Fortsetzung» ⇒ Einzug, L1) oder ``von_hand`` (Altbestand 4.3.2: Zeile wie ``verzeichne`` sie
    anlegt mit ``ansatz = offen``, Zuordnung von Hand umgestellt)."""
    if von_hand:
        await _offen_von_hand(w, U)
        await _update(w)
        return
    import backend.services.zuordnung_wechsel.abfrage as ab
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    class Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return U
    monkeypatch.setattr(ab, "datetime", Uhr)
    try:
        for fid in (FID, "inv_energy_2_ladung_pv_kwh"):
            await set_feld_quelle(w.a.id, fid, QuelleSetRequest(quelle="ha_app", entity_id=NEU, grund=grund), w.db)
            await _laeufe()        # die In-Memory-Datenbank hat eine Verbindung: der Lauf nicht neben der nächsten Route
            _frisch(w)
    finally:
        monkeypatch.setattr(ab, "datetime", datetime)
    await _laeufe()


async def _offen_von_hand(w: Welt, U: datetime) -> None:
    """Eine offene Zeile aus 4.3.2 (``ansatz = offen``) für beide Felder — so, wie die Route sie bis 4.3.2 anlegte."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, GRUND_FORTSETZUNG
    from backend.services.zuordnung_wechsel.quelle import lade_wirksame_quellen
    from backend.services.zuordnung_wechsel.verzeichnen import verzeichne

    a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    vorher = await lade_wirksame_quellen(w.db, a)
    for f in ("ladung_kwh", "ladung_pv_kwh"):
        a.sensor_mapping["investitionen"]["2"]["felder"][f] = {"strategie": "sensor", "sensor_id": NEU}
    flag_modified(a, "sensor_mapping")
    await w.db.flush()
    zeilen = await verzeichne(w.db, a, vorher, jetzt=U, gruende={k: GRUND_FORTSETZUNG for k in (KEY, "inv:2:ladung_pv_kwh")})
    assert sorted(r.sensor_key for r in zeilen) == sorted([KEY, "inv:2:ladung_pv_kwh"])
    for r in zeilen:
        r.ansatz = ANSATZ_OFFEN
    await w.db.commit()
    _frisch(w)


async def _update(w: Welt) -> dict:
    """Das Update auf 4.3.3: die Start-Migration ``einzug_update.migriere`` (ohne Home Assistant; legt die Läufe an)."""
    from backend.services.zuordnung_wechsel.einzug_update import migriere

    async with w.sitzungen() as s_:
        erg = await migriere(s_)
        await s_.commit()
    _frisch(w)
    return erg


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
    """Der Lauf «:05» um ``h`` (Reihe, Kanal, offene Läufe — auch der Einzug —, wie ``scheduler.sensor_snapshot_job``; offene
    Zeilen aus 4.3.2 setzt seit Entscheid H5 niemand mehr an, sie führt der Einzug beim Update), danach um 00:05 der
    Tagesabschluss des Vortags."""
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
    # Offene Läufe (auch der Einzug) wie ``korrektur_lauf.offene_anstossen`` im Lauf «:05» — hier nacheinander: die
    # In-Memory-Datenbank der Probe hat eine Verbindung (zwei Läufe nebeneinander stören sich dort, nicht in eedc).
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


async def betrieb(w: Welt, monkeypatch, von: datetime, bis: datetime, U: datetime | None, **k) -> None:
    """Je Epoch-Stunde der Lauf «:05» (in der doppelten Herbststunde zweimal 02:05, die fehlende Frühjahrsstunde gibt es
    nicht); die Umstellung vor dem Lauf, in dessen Stunde sie fällt."""
    um = U is None
    for e in range(_ep(von), _ep(bis) + 1, STUNDE):
        h = datetime.fromtimestamp(e)
        if not um and _ep(U) < e + 300:
            _ha_bis(w, _ep(U.replace(minute=0, second=0)) - STUNDE)
            await _umstellen(w, U, monkeypatch, **k)
            um = True
        await _stunde(w, h)


async def _wechsel(db) -> ZuordnungWechsel:
    zw.vergiss(db)
    return (await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == KEY)
                             .order_by(ZuordnungWechsel.id.desc()))).scalars().first()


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
    lts = await lts_tagestabelle(a, invs, tag, **await wechsel_kwargs(db, a.id), **await mischform_kwargs(db, a.id))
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
    """Das Soll aus den Lab-Zeilen bis zur letzten Zeile, die HA führt. ``LabEinzug`` (die Route, L1/L2): Monat von T1 nur der
    zugeordnete Sensor (Konzept §6 Nr. 5); ``Lab`` (Altbestand 4.3.2, Ansatz ``beide``): beide Sensoren wie HA."""
    lab, bis = w.lab, w.bis
    D = lab.t1.replace(hour=0)
    tag, h = lab.ab_ts.date(), lab.ab_ts.hour

    def bis_jetzt(wo):
        return lambda t: _ep(t) <= bis and wo(t)
    rt = lab.soll(bis_jetzt(_im_tag(tag)))
    im_monat = bis_jetzt(lambda t: (t.year, t.month) == (lab.t1.year, lab.t1.month))
    monat = lab.neu_im_monat(im_monat) if isinstance(lab, LabEinzug) else lab.soll(im_monat)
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


TABELLEN = ("kanal_statistik", "kanal_quelle", "sensor_snapshots", "zuordnung_wechsel", "settings", "tages_zusammenfassung",
           "tages_energie_profil")


async def stand_der_tabellen(db) -> dict:
    """Inhalt je Tabelle (ohne Zeilen-Nummern und ohne die Zustände der Läufe — ein zweiter Einzug ist ein eigener Lauf):
    ändert ein Lauf etwas?"""
    out = {}
    for t in TABELLEN:
        rows = [r for r in (await db.execute(text(f"SELECT * FROM {t}"))).mappings().all()
                if not (t == "settings" and str(r.get("key", "")).startswith("korrektur_lauf:"))]
        out[t] = sorted(repr(sorted((k, v) for k, v in r.items() if k not in ("id", "erstellt_am", "aktualisiert_am",
                                                                               "updated_at", "created_at"))) for r in rows)
    return out


async def zweiter_aufruf_und_konsistenz(w: Welt, jetzt: datetime) -> tuple[dict, list, int]:
    """Ein zweiter Einzug (wiederholbar: dieselbe Zeile, derselbe Kanal), das Update (Start-Migration: ein eingezogenes Feld
    bekommt keinen Lauf) und der Konsistenzlauf 02:45: was ändert sich?"""
    from backend.services.kanal.konsistenz import konsistenz_anlage
    from backend.services.zuordnung_wechsel import einzug, korrektur_lauf

    vorher = await stand_der_tabellen(w.db)
    row = await _wechsel(w.db)
    laeufe = [await einzug.lauf_anlegen(w.db, w.a.id, k, anlass="bleiben") for k in (KEY, "inv:2:ladung_pv_kwh")]
    await w.db.commit()
    for lauf in laeufe:
        await korrektur_lauf.starten(lauf, sitzungen=w.sitzungen)
    _frisch(w)
    zweiter = await _update(w)
    await _laeufe()
    erg = await konsistenz_anlage(w.sitzungen, w.a.id, ha_svc=w.svc)
    nachher = await stand_der_tabellen(w.db)
    return ({t: (len(vorher[t]), len(nachher[t])) for t in TABELLEN if vorher[t] != nachher[t]} if not zweiter["laeufe"]
            else {"zweiter_aufruf": True}), erg.korrigiert, erg.fehler


UMSTELLUNG = {
    "0820": T1 + timedelta(minutes=80),
    "1030": T1 + timedelta(hours=3, minutes=30),
    "zwei_tage": T1 + timedelta(days=2, hours=3, minutes=30),
    "voll_0800": T1 + timedelta(hours=1),                   # genau zur vollen Stunde (``ab_ts_aus``: 08:00 → 08:00)
}
#: Bevor HA eine Statistik-Stunde des neuen führt: «bleiben» abgelehnt (Entscheid H3, Abschnitt 3) — eigene Probe unten. Auch
#: 07:40 (in der ersten Stunde des neuen: HA schreibt die Zeile 07:00 erst um 08:00) gehört seither dazu.
ABGELEHNT = {"vor_erster_zeile": T1 - timedelta(minutes=20), "0740": T1 + timedelta(minutes=40)}


async def _einzug_zeile_und_marke(w: Welt, lab: Lab, *, vermerk: bool) -> ZuordnungWechsel:
    """L3/L4: die Zeile des Einzugs (``vorher`` eingefroren mit dem alten unter ``frueher``, ``ab_ts`` = T1 + 1 h, Rand = gespeicherter
    Stand um T1 / 0) — die einzige gültige Zeile des Felds ab ihrem ``ab_ts``; Kanal-Quellen vor T1 eingefroren, ab T1 der neue
    mit dem Kanalwert davor als Versatz. ``vermerk``: 2k (N3) — trägt ``vorher`` den Vermerk «Tag von T1 vor dem Einzug ohne
    Wert» (die Tageszeile des Tags von T1 trug vor dem Einzug keinen Wert des Felds)? Abschnitt 2o (M10): je Lage ausdrücklich
    erwartet, damit «Vermerk nie» und «Vermerk immer» die Probe rot machen."""
    row = await _wechsel(w.db)
    t1 = datetime.fromtimestamp(lab.g)
    soll_vorher = {"art": "eingefroren", "frueher": {"art": "ha", "entity_id": ALT}, **({"tag_von_t1_ohne_wert": True} if vermerk else {})}
    assert (row.vorher, row.nachher) == (soll_vorher, {"art": "ha", "entity_id": NEU})
    assert (row.ansatz, row.ab_ts, row.stand_neu_null, row.aufgehoben_durch) == ("schnitt", lab.ab_ts, 0.0, None)
    assert row.stand_alt_ende == pytest.approx(lab.alt[lab.g - STUNDE][1])          # Stand um T1 = Summe des alten davor
    k = (await w.db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    q = sorted((await w.db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id))).scalars().all(),
               key=lambda x: x.gueltig_ab)
    assert [(x.familie, x.statistic_id) for x in q] == [("eingefroren", "eingefroren:" + ALT), ("spiegel", NEU)]
    assert q[1].gueltig_ab == lab.g and q[1].offset == pytest.approx(lab.alt[lab.g - STUNDE][1])
    return row


@pytest.mark.parametrize("fall", list(UMSTELLUNG), ids=list(UMSTELLUNG))
async def test_lab_umstellung_jede_sicht_wie_ha(db, monkeypatch, fall):
    """L1–L4 von Ende zu Ende: Feld-Route (Grund «Fortsetzung») ⇒ Einzug ab T1 (sofort, wenn HA den neuen schon führt, sonst im
    Stundenlauf, sobald die erste Zeile da ist) ⇒ Zeile «eingefroren» an T1 + 1 h. Danach nennt jede Sicht Stunde 0,7, Tag
    14,7, Folgetage 12,0 und den Monat von T1 nur mit dem neuen Sensor (Konzept §6 Nr. 5). Ein zweiter Einzug ändert nichts;
    der Konsistenzlauf korrigiert 0 Zeilen."""
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = UMSTELLUNG[fall]
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), ende(U), U)
    # 2o: der Vermerk steht, wenn der Tag von T1 vor dem Einzug noch nicht gebildet war — bei «zwei_tage» war er es (gemessen).
    await _einzug_zeile_und_marke(w, lab, vermerk=fall != "zwei_tage")
    ist, s = await sichten(w), soll(w)
    assert _vergleich(ist, s) == {}, (ist, s)
    assert ist["kanal_stunde"] == pytest.approx(0.7) and ist["kanal_tag"][T1.date().isoformat()] == pytest.approx(14.7)
    assert ist["kanal_tag"][(T1 + timedelta(days=1)).date().isoformat()] == pytest.approx(12.0)
    assert await zweiter_aufruf_und_konsistenz(w, ende(U) + timedelta(minutes=10)) == ({}, [], 0)


@pytest.mark.parametrize("fall", list(ABGELEHNT), ids=list(ABGELEHNT))
async def test_lab_umstellung_vor_erster_zeile_abgelehnt(db, monkeypatch, fall):
    """Entscheid H3 («Ein Sensor je Feld», Abschnitt 3; vorher der Fall ``[vor_erster_zeile]`` oben, rot benannt «bis Abschnitt
    3», und ``[0740]``): Umstellung T1 − 0:20 bzw. T1 + 0:40, bevor Home Assistant eine Zeile des neuen führt — die
    Schreib-Route lehnt «bleiben» ab (422 mit
    dem Satz «Home Assistant führt für … noch keine Statistik …»). Keine Wechsel-Zeile, kein Lauf, die Zuordnung bleibt beim
    alten; der Betrieb zählt mit dem alten weiter (Kanal nur ``sensor.alt``)."""
    from fastapi import HTTPException

    from backend.services.zuordnung_wechsel import korrektur_lauf
    from backend.services.zuordnung_wechsel.bleiben import SATZ_OHNE_STATISTIK

    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = ABGELEHNT[fall]
    with pytest.raises(HTTPException) as e:
        await betrieb(w, monkeypatch, T1 - timedelta(hours=30), ende(U), U)
    assert (e.value.status_code, e.value.detail) == (422, SATZ_OHNE_STATISTIK.format(neu=NEU))
    await w.db.rollback()
    _frisch(w)
    assert (await w.db.execute(select(ZuordnungWechsel))).scalars().all() == []
    async with w.sitzungen() as s_:
        assert await korrektur_lauf.offene_laeufe(s_) == []
    await betrieb(w, monkeypatch, U.replace(minute=0, second=0) + timedelta(hours=1), ende(U), None)
    a = (await w.db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    assert a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"]["sensor_id"] == ALT
    k = (await w.db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    q = (await w.db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id))).scalars().all()
    assert {(x.familie, x.statistic_id) for x in q} == {("spiegel", ALT)}


async def test_lab_umstellung_sprengsatz_rest_des_frueheren(db, monkeypatch):
    """Sprengsatz zu L2: zählt der frühere Sensor seinen Rest in der Stunde T1 (Versatz an T1 um 0,6 zu hoch — die alte Regel
    «beide»), zeigt der Kanal Stunde 1,3 und Tag 15,3 statt 0,7 und 14,7."""
    import backend.services.kanal.schreiber as sch

    echt = sch.versatz

    async def mit_rest(*a, **k):
        return await echt(*a, **k) + 0.6
    monkeypatch.setattr(sch, "versatz", mit_rest)
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = UMSTELLUNG["0820"]
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), ende(U), U)
    ist, s = await sichten(w), soll(w)
    assert (ist["kanal_stunde"], ist["kanal_tag"][T1.date().isoformat()]) == (pytest.approx(1.3), pytest.approx(15.3))
    assert (s["kanal_stunde"], s["kanal_tag"][T1.date().isoformat()]) == (pytest.approx(0.7), pytest.approx(14.7))


ZEITEN = {
    "herbst_doppelt": datetime(2026, 10, 25, 2, fold=1),  # Berlin: «02:00», die zweite der doppelten Stunden (``fold=1``)
                                                          # (die erste: test_sensorwechsel_u2b_proben, Korrekturrunde a-K N5)
    "fruehjahr_davor": datetime(2026, 3, 29, 1),          # Berlin: Tausch 01:00–02:00, die Stunde vor der fehlenden (a-K N5)
    "fruehjahr_fehlt": datetime(2026, 3, 29, 3),          # Berlin: 02:00 fehlt, die Tausch-Stunde ist 03:00
    "mitternacht": datetime(2026, 11, 9, 23),             # der erste Stand des neuen ist 00:00 des Folgetags
    "monatsgrenze": datetime(2026, 10, 31, 23),           # … und des Folgemonats
}


@pytest.mark.parametrize("zeit", list(ZEITEN), ids=list(ZEITEN))
async def test_zeit_proben_umstellung_0840(db, monkeypatch, zeit):
    """Tausch in der doppelten Herbststunde, in der Stunde nach der fehlenden Frühjahrsstunde, über Mitternacht und die
    Monatsgrenze; Umstellung über die Route 1:40 nach Beginn der Tausch-Stunde (Einzug, L1–L3; bis Abschnitt 3 nach 0:40 —
    dort lehnt die Route «bleiben» seit Entscheid H3 ab, Home Assistant führt die erste Stunde des neuen noch nicht). Jede Sicht
    = die Regel (``LabEinzug``; Datei läuft auch mit ``TZ=Pacific/Auckland`` und ``TZ=UTC``)."""
    t1 = ZEITEN[zeit]
    lab = LabEinzug(t1)
    w = await _welt(db, monkeypatch, lab)
    U = datetime.fromtimestamp(lab.e1 + 100 * 60)
    await betrieb(w, monkeypatch, datetime.fromtimestamp(lab.e1 - 30 * STUNDE), ende(U, t1), U)
    row = await _wechsel(db)
    assert (row.vorher["art"], row.ansatz, row.ab_ts) == ("eingefroren", "schnitt", lab.ab_ts)
    ist, s = await sichten(w), soll(w)
    vorher = datetime.fromtimestamp(lab.e1 - STUNDE).hour
    umstellung = vorher == t1.hour or (vorher + 1) % 24 != t1.hour        # doppelte bzw. fehlende Stunde in dieser Zone
    assert _vergleich(ist, s) == (DST_GRENZE.get(zeit, {}) if umstellung else {}), (ist, s)
    assert ist["kanal_stunde"] == pytest.approx(0.7)


#: **Benannte Grenze (Bestand, nicht U2):** der Schreiber der Reihe liest den Stand um ``t`` mit ``get_value_at(t)`` aus der
#: Zeile ``t − 1 h`` in Wand-Uhr-Zeit. In der doppelten Herbststunde trifft «02:00» die erste (Sommerzeit-)Stunde — beginnt die
#: Statistik des neuen erst in der zweiten, schreibt eedc um 03:00 keinen Stand (gemessen: ``get_value_at(03:00)`` = None);
#: in der Stunde nach der fehlenden Frühjahrsstunde steht der Stand 03:00 eine Stunde zu spät. Seit der Korrekturrunde a-K (N5)
#: liest das Ansetzen den Rand-Stand epoch-genau aus der Zeile — bei Umstellung am Tag des Tauschs **treffen Tag und Monat
#: das Soll in jeder Sicht**; es bleibt die Verschiebung der Stunde in der Reihe (der Naht-Slot zeigt einen Teil, der Rest steht
#: im Slot daneben). Bei Umstellung nach dem Tag liest der Schreiber die Stände neu (dort bleibt sein Bestand, BERECHNUNGEN
#: Grenze (4)). Kanal, Tagesabschluss aus HA-Slots und Monat treffen das Soll. Fund-Päckchen F (N-817): fehlt der Stand um
#: 03:00 (doppelte Herbststunde), füllt eedc ihn nicht mehr linear (bis 23.11.2026: Naht-Slot 0,9) — der Slot bleibt leer, die
#: Menge steht im Slot danach (Tag unverändert, ``reihe_tag`` = Soll).
#: **Seit «Ein Sensor je Feld» (Entscheide H1/H2, 25.11.2026) besteht diese Grenze nicht mehr:** der Einzug liest die Stände ab
#: T1 + 1 h aus den Kanalzeilen (epoch-genau, auch in der doppelten Herbststunde) und setzt den Rand aus dem letzten
#: gespeicherten Wert vor T1 — gemessen treffen in beiden Lagen alle Sichten das Soll (``_vergleich`` = {}). Die Tabelle bleibt
#: leer, damit eine wiederkehrende Abweichung hier rot wird.
DST_GRENZE: dict = {}


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_vorgeschichte_ist_schnitt_an_der_stunde_der_umstellung(db, monkeypatch, sprengsatz):
    """Überlappung (der neue zählt schon ab dem Vortag 00:00 0,2 kWh/h, eedc hat davor Werte des alten): T1 = der Beginn der
    Vorgeschichte (L1, Konzept §3 R2), ab dort gilt der neue Sensor — auch für die Zeit vor der Umstellung (10:30); die Zeile
    der Route (11:00) ist aufgehoben. Jede Sicht = Soll (alt vor dem Vortag 00:00, neu ab dort; Tag nach dem Tausch 0,2 × 7 +
    0,7 + 16 × 0,5 = 10,1). Sprengsatz: T1 an der Stunde der Umstellung (10:00, der frühere ``schnitt``) ⇒ der alte zählt bis
    10:00, der Tag zeigt 13,6."""
    import backend.services.ha_statistik_rand as hr

    if sprengsatz:
        echt = hr.erste_zeile

        def an_der_umstellung(svc, eid, *a, **k):
            z = echt(svc, eid, *a, **k)
            return z if eid != NEU or z is None else {**z, "start_ts": float(_ep(T1 + timedelta(hours=3)))}
        monkeypatch.setattr(hr, "erste_zeile", an_der_umstellung)
    lab = LabEinzug(T1, vorgeschichte=True)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(hours=3, minutes=30)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=40), ende(U), U)
    ist, s = await sichten(w), soll(w)
    tag = T1.date().isoformat()
    if sprengsatz:
        assert ist["kanal_tag"][tag] == pytest.approx(13.6) and s["kanal_tag"][tag] == pytest.approx(10.1)
        return
    row = await _einzug_zeile_und_marke(w, lab, vermerk=False)      # 2o: Tag von T1 vor dem Einzug gebildet (gemessen)
    assert row.ab_ts == datetime(2026, 11, 9, 1)
    zw.vergiss(db)
    alle = (await db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == KEY))).scalars().all()
    assert [(r.ab_ts, r.aufgehoben_durch) for r in alle if r.id != row.id] == [(T1 + timedelta(hours=4), row.id)]
    assert _vergleich(ist, s) == {}, (ist, s)
    assert ist["kanal_tag"][tag] == pytest.approx(10.1)
    assert await zweiter_aufruf_und_konsistenz(w, ende(U) + timedelta(minutes=10)) == ({}, [], 0)


async def test_alte_entitaet_vor_dem_stundenende_geloescht(db, monkeypatch):
    """Lab M1: die alte Entität verschwindet in der Tausch-Stunde; HA führt ihren Zuwachs nur bis zum letzten abgeschlossenen
    5-Minuten-Fenster (0,4 von 0,6) und danach keine Zeile. Mit dem Einzug (L2) zählt der alte ab T1 nichts mehr — auch nicht
    diesen Rest: ``stand_alt_ende`` = der gespeicherte Stand um T1, die Stunde T1 = 0,7 (nur der neue), kein Stück ergänzt."""
    lab = LabEinzug(T1)
    s_vor = lab.alt[lab.e1 - STUNDE][1]
    lab.alt = {e: v for e, v in lab.alt.items() if e < lab.e1}
    lab.alt[lab.e1] = (0.4, round(s_vor + 0.4, 6))
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(hours=3, minutes=30)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), ende(U), U)
    row = await _wechsel(db)
    assert (row.vorher["art"], row.ansatz, row.stand_alt_ende) == ("eingefroren", "schnitt", pytest.approx(s_vor))
    ist, s = await sichten(w), soll(w)
    assert _vergleich(ist, s) == {}, (ist, s)
    assert ist["kanal_stunde"] == pytest.approx(0.7)


async def _einzug_stand(w: Welt) -> list[tuple]:
    """Die Läufe ``einzug``: ``(Schlüssel, Status, Anlass, letzter Fehler)``."""
    import json

    rows = (await w.db.execute(text("SELECT value FROM settings WHERE key LIKE 'korrektur_lauf:%'"))).scalars().all()
    await w.db.rollback()
    z = [x if isinstance(x, dict) else json.loads(x) for x in rows]
    return sorted((x["sensor_key"], x["status"], x["fuellen"].get("anlass"), (x.get("fehler") or [{}])[-1].get("grund"))
                  for x in z if (x.get("fuellen") or {}).get("art") == "einzug")


async def _gueltige(db) -> list[tuple]:
    zw.vergiss(db)
    return [(z.ab_ts, (z.vorher or {}).get("art"), z.ansatz) for z in (await db.execute(select(ZuordnungWechsel).where(
        ZuordnungWechsel.sensor_key == KEY, ZuordnungWechsel.aufgehoben_durch.is_(None)).order_by(ZuordnungWechsel.ab_ts)))
        .scalars()]


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_offene_zeile_wird_beim_update_eingezogen_ha_nicht_erreichbar(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2 (Zeile von Hand, 06:40, vor der ersten Zeile des neuen), dann das Update (H5 (b)): der Lauf «einzug»
    wartet (07:05: HA führt den neuen noch nicht; danach HA nicht erreichbar), der Stundenlauf spiegelt den Schlüssel so lange
    nicht (sonst setzte er die neue Quelle mit dem Versatz 438,0 an). Mit der ersten Zeile des neuen läuft der Einzug: die offene
    Zeile zum zugeordneten Sensor ist derselbe Übergang und wird aufgehoben, gültig nur die Zeile «eingefroren» ab T1 + 1 h;
    jede Sicht = ``LabEinzug``. Sprengsatz: die offene Zeile wird wie eine frühere eingefroren (``einzug._offen_zu`` aus) ⇒ eine
    zweite gültige Zeile ab 07:00 ohne Rand, die Reihe teilt dort (Reihen-Slot und Reihen-Tag weichen ab)."""
    from backend.services.zuordnung_wechsel import einzug, korrektur_lauf
    from backend.services.zuordnung_wechsel.korrektur import SATZ_NICHT_ERREICHBAR

    if sprengsatz:
        monkeypatch.setattr(einzug, "_offen_zu", lambda *_a: False)
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 - timedelta(minutes=20)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), T1, U, von_hand=True)
    assert [(k, st, an) for k, st, an, _f in await _einzug_stand(w)] == [(KEY, "laeuft", "update"),
                                                                         ("inv:2:ladung_pv_kwh", "laeuft", "update")]
    assert await _gueltige(db) == [(T1, "ha", "offen")]
    k = (await db.execute(select(Kanal).where(Kanal.key == KEY))).scalar_one()
    assert (await db.execute(select(KanalStatistik).where(KanalStatistik.kanal_id == k.id,
                                                          KanalStatistik.start_ts >= _ep(T1) - STUNDE))).first() is None
    assert [q.statistic_id for q in (await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id))).scalars()] \
        == [ALT]
    _ha_bis(w, _ep(T1))
    with monkeypatch.context() as m:                       # HA nicht erreichbar: der Lauf bleibt offen
        m.setattr(type(w.svc), "is_available", property(lambda _s: False))
        async with w.sitzungen() as s_:
            offen = await korrektur_lauf.offene_laeufe(s_)
        for lauf in offen:
            await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf)
    _frisch(w)
    assert {(st, f) for _k, st, _an, f in await _einzug_stand(w)} == {("laeuft", f"Füllen: KorrekturNichtStartbar: "
                                                                       f"{SATZ_NICHT_ERREICHBAR}")}
    await betrieb(w, monkeypatch, T1 + timedelta(hours=1), ende(U), None)
    assert {st for _k, st, _an, _f in await _einzug_stand(w)} == {"fertig"}
    ist, s = await sichten(w), soll(w)
    if sprengsatz:
        assert len(await _gueltige(db)) == 2 and _vergleich(ist, s) != {}, (ist, s)
        return
    assert await _gueltige(db) == [(T1 + timedelta(hours=1), "eingefroren", "schnitt")]
    assert _vergleich(ist, s) == {}, (ist, s)


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_offener_korrektur_lauf_am_schluessel_wartet(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2: ein anderer Lauf am selben Schlüssel, dessen Füllen aussteht (etwa ein Lauf «ansetzen» aus 4.3.2), hält
    den Einzug des Updates auf (wie bis 4.3.2 das Ansetzen, ``WARTET_LAUF``): 08:05 bleibt der Einzug offen mit
    ``einzug.SATZ_FREMDER_LAUF``, die offene Zeile gültig; ist der andere Lauf fertig, läuft der Einzug (09:05), jede Sicht =
    ``LabEinzug``. Sprengsatz: ohne die Regel (``einzug._fremder_lauf`` ⇒ keiner) läuft der Einzug schon 08:05."""
    from backend.services.zuordnung_wechsel import einzug, korrektur_lauf

    if sprengsatz:
        async def keiner(*_a, **_k):
            return None
        monkeypatch.setattr(einzug, "_fremder_lauf", keiner)
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(minutes=40)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), T1, None)
    await korrektur_lauf.anlegen(db, "lauf1", w.a.id, KEY, [], fuellen={"erledigt": False})
    await db.commit()
    _ha_bis(w, _ep(U.replace(minute=0)) - STUNDE)
    await _umstellen(w, U, monkeypatch, von_hand=True)
    await _stunde(w, T1 + timedelta(hours=1))
    stand = {k: (st, f) for k, st, _an, f in await _einzug_stand(w)}
    if sprengsatz:
        assert stand[KEY][0] == "fertig"
        return
    assert stand[KEY] == ("laeuft", f"Füllen: KorrekturNichtStartbar: {einzug.SATZ_FREMDER_LAUF}")
    assert await _gueltige(db) == [(T1 + timedelta(hours=1), "ha", "offen")]
    await korrektur_lauf._schreibe(w.sitzungen, "lauf1", status=korrektur_lauf.FERTIG, fuellen={"erledigt": True})
    await betrieb(w, monkeypatch, T1 + timedelta(hours=2), ende(U), None)
    assert {k: st for k, st, _an, _f in await _einzug_stand(w)}[KEY] == "fertig"
    assert await _gueltige(db) == [(T1 + timedelta(hours=1), "eingefroren", "schnitt")]
    ist, s = await sichten(w), soll(w)
    assert _vergleich(ist, s) == {}, (ist, s)


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_update_einzug_aendert_nichts_ausserhalb_von_schluessel_und_zeitraum(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2 (Zeilen von Hand, 10:30), dann das Update. Was der Einzug anfasst: Kanal und Stände der Schlüssel ab T1,
    die Wechsel-Zeilen, der Zustand der Läufe. Die Zeit vor T1 bleibt Zeile für Zeile (Kanalzeilen beider Schlüssel, alle
    Stände bis T1); die Stände 08:00 … 10:00 tragen danach HAs Summe des neuen. Sprengsatz: der Einzug löscht die Stände ab
    T1 − 2 h (``einzug._staende_aus_kanal`` zwei Stunden früher) ⇒ die Stände vor T1 ändern sich."""
    from backend.services.zuordnung_wechsel import einzug

    if sprengsatz:
        echt = einzug._staende_aus_kanal

        async def frueher(db_, anlage_id, key, art, t1, zeilen):
            return await echt(db_, anlage_id, key, art, t1 - 2 * STUNDE, zeilen)
        monkeypatch.setattr(einzug, "_staende_aus_kanal", frueher)
    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(hours=3, minutes=30)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), T1 + timedelta(hours=3), None)
    g = _ep(T1)

    async def teile():
        kanal = {key: [tuple(r) for r in (await db.execute(text(
            "SELECT s.start_ts, s.sum, s.state FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.key = :k "
            "AND s.start_ts < :g ORDER BY 1"), {"k": key, "g": g})).all()] for key in (KEY, "inv:2:ladung_pv_kwh")}
        alle = [tuple(r) for r in (await db.execute(select(
            SensorSnapshot.sensor_key, SensorSnapshot.zeitpunkt, SensorSnapshot.wert_kwh).order_by(
            SensorSnapshot.sensor_key, SensorSnapshot.zeitpunkt))).all()]
        reihe = [r for r in alle if r[1] <= T1]
        neu = [r for r in alle if r[0] == KEY and T1 + timedelta(hours=1) <= r[1] < T1 + timedelta(hours=4)]
        return kanal, reihe, neu
    vorher = await teile()
    _ha_bis(w, _ep(U.replace(minute=0)) - STUNDE)
    await _umstellen(w, U, monkeypatch, von_hand=True)
    await _stunde(w, T1 + timedelta(hours=4))
    nachher = await teile()
    if sprengsatz:
        assert vorher[1] != nachher[1]
        return
    assert {st for _k, st, _an, _f in await _einzug_stand(w)} == {"fertig"}
    assert vorher[0] == nachher[0] and vorher[1] == nachher[1] and len(vorher[1]) > 50
    assert [(t, round(x, 3)) for _k, t, x in nachher[2]] == [
        (T1 + timedelta(hours=h), lab.neu[lab.e1 + (h - 1) * STUNDE][1]) for h in (1, 2, 3)]


# «Nur Home Assistant → Home Assistant bekommt einen Ansatz» (``ansatz.wird_angesetzt``) ist mit «Ein Sensor je Feld», Abschnitt 3
# entfallen: «bleiben» auf einen HA-Sensor ist der Einzug, gleich von welcher Quelle (test_ein_sensor_je_feld_abschnitt3).


# ═══ F11 — Abgleiche (F10 «Grund nachtragen» mit «bleiben» ist seit Weg B, Sitzung B2, entfernt) ═════════════════════════════════════════════════════════════════════════════


async def _kanal_inhalt(db) -> tuple:
    q = [tuple(r) for r in (await db.execute(text(
        'SELECT q.gueltig_ab, q.statistic_id, round(q."offset", 6), q.verworfen_ts FROM kanal_quelle q JOIN kanal k ON '
        "k.id = q.kanal_id WHERE k.key = :k ORDER BY 1"), {"k": KEY})).all()]
    z = [tuple(r) for r in (await db.execute(text(
        "SELECT s.start_ts, s.sum, s.state FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.key = :k "
        "ORDER BY 1"), {"k": KEY})).all()]
    return q, z


# ═══ F11 — Abgleiche, die den Ansatz nicht brechen dürfen ═══════════════════════════════════════════════════════════════

async def test_f11_abgleiche_aendern_nichts(db, monkeypatch):
    """Nach dem Einzug (Umstellung 10:30 über die Route, L1): «HA-Spiegel jetzt abgleichen» samt Neu-Aggregation des Tages, «Tag neu
    aggregieren», die Tagesansicht mit Self-Healing, der Startlauf des Kanal-Nachfüllens und weitere Stundenläufe — keine
    Sicht ändert ihre Zahl, keine Tabelle des Schlüssels ändert sich (außer der Neu-Aggregation derselben Werte)."""
    from backend.api.routes.energie_profil.repair import spiegel_abgleich_tag_lauf
    from backend.api.routes.energie_profil.tag import get_tag_detail
    from backend.services.energie_profil._helpers import ohne_abruf
    from backend.services.kanal.nachfuellen import nachfuellen_anlage
    from backend.services.repair_orchestrator import _reparatur_aggregat

    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(hours=3, minutes=30)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), ende(U), U)
    s = soll(w)
    vorher = await sichten(w)
    assert _vergleich(vorher, s) == {}
    kanal, reihe = await _kanal_inhalt(db), await _reihe(db)
    with ohne_abruf({}):
        await spiegel_abgleich_tag_lauf(db, w.a.id, T1.date())
        a = (await db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
        await _reparatur_aggregat(a, T1.date(), db)
    await db.commit()
    await get_tag_detail(anlage_id=w.a.id, datum=T1.date(), db=db)
    await db.commit()
    await nachfuellen_anlage(w.sitzungen, w.a.id, jetzt=ende(U) + timedelta(minutes=5), ha_svc=w.svc)
    _frisch(w)
    assert (await _kanal_inhalt(db), await _reihe(db)) == (kanal, reihe)
    assert _vergleich(await sichten(w), s) == {}


async def _reihe(db) -> list:
    return [tuple(r) for r in (await db.execute(text(
        "SELECT zeitpunkt, wert_kwh FROM sensor_snapshots WHERE sensor_key = :k ORDER BY 1"), {"k": KEY})).all()]


# ═══ F2 — Höhe der Reihe und Rückfall (Bauplan Nr. 143 (2), Nr. 144) ════════════════════════════════════════════════════

@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_hoehe_passt_nicht_kein_stand_auf_anderer_hoehe(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2 (Zeile von Hand, 07:40), dann das Update. Die gespeicherte Reihe des alten liegt 1 000 unter HAs Summe
    (wie die Produktiv-Kopie 1 906,5), der Stand um 07:00 (T1) fehlt. Der Einzug liest den alten nicht aus HA (M3) und füllt keinen
    Stand davor; der Rand ist nach H14 der letzte Stand vor T1 plus der Kanal-Zuwachs bis T1. Soll aus der Welt: die Reihe vor T1 bleibt Zeile für
    Zeile (alte Höhe, der fehlende Stand bleibt leer), danach die Stände des neuen; Reihen-Tag und -Slot wie ``LabEinzug`` (die
    Stunde T1 nur der neue, 0,7) — Entscheid H14 (a): Rand = letzter Stand vor T1 + Kanal-Zuwachs bis T1. Sprengsatz: der Rand
    nimmt HAs Stand des alten um T1 ⇒ der Bereichs-Leser der Reihe springt um 1 000 (vor H14: der Kanalwert vor T1 ⇒ Reihen-Slot 1 000,7)."""
    from sqlalchemy import delete

    from backend.services.zuordnung_wechsel import einzug

    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(minutes=40)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), T1, None)
    await db.execute(text("UPDATE sensor_snapshots SET wert_kwh = wert_kwh - 1000 WHERE zeitpunkt <= :ab"), {"ab": T1})
    await db.execute(delete(SensorSnapshot).where(SensorSnapshot.zeitpunkt == T1))           # ein fehlender Stand des alten
    await db.commit()
    if sprengsatz:
        async def ha_rand(*_a, **_k):
            return lab.alt[lab.e1 - STUNDE][1]
        monkeypatch.setattr(einzug, "_rand_alt", ha_rand)
    vorher = [r for r in await _reihe(db) if datetime.fromisoformat(str(r[0])) < T1]
    _ha_bis(w, _ep(U.replace(minute=0)) - STUNDE)
    await _umstellen(w, U, monkeypatch, von_hand=True)
    await betrieb(w, monkeypatch, T1 + timedelta(hours=1), ende(U), None)
    row = await _wechsel(db)
    ist, s = await sichten(w), soll(w)
    if sprengsatz:      # seit H15 liest auch der Snapshot-Rückfall das eingefrorene Feld aus dem Kanal — den Rand liest der
        assert ist["bereichs_leser"] > 999.0       # Bereichs-Leser der Reihe (vor H15 auch der Reihen-Tag)
        return
    assert (row.ab_ts, row.vorher["art"], row.ansatz) == (T1 + timedelta(hours=1), "eingefroren", "schnitt")
    reihe = await _reihe(db)
    assert [r for r in reihe if datetime.fromisoformat(str(r[0])) < T1] == vorher
    assert not any(datetime.fromisoformat(str(t)) == T1 for t, _w in reihe)          # der fehlende Stand blieb leer
    assert min(wert for t, wert in reihe if datetime.fromisoformat(str(t)) < T1) < 0          # die alte Höhe blieb
    assert _vergleich(ist, s) == {}, (ist, s)


@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_ha_fuehrt_den_alten_nicht_mehr_rueckfall_nur_aus_has_statistik(db, monkeypatch, sprengsatz):
    """Altbestand 4.3.2 (Zeile von Hand, 07:40), dann das Update. HA führt die Statistik des alten nicht mehr; ein Rückfall-Stand
    07:30 mit 438,5 (Live). Der Einzug liest den alten nie (M3): der Rand ist der gespeicherte Stand um T1 (07:00, H2), der
    Rückfall-Stand nach T1 weicht den Ständen des neuen. Sprengsatz: der Rand nimmt den letzten gespeicherten Stand vor T1 + 1 h
    gleich welcher Herkunft ⇒ 438,5."""
    from backend.services.zuordnung_wechsel import einzug

    lab = LabEinzug(T1)
    w = await _welt(db, monkeypatch, lab)
    U = T1 + timedelta(minutes=40)
    await betrieb(w, monkeypatch, T1 - timedelta(hours=30), T1, None)
    with w.svc._engine.begin() as c:                       # «Statistik löschen» in HA
        c.execute(text("DELETE FROM statistics WHERE metadata_id = :m"), {"m": w.mids[ALT]})
        c.execute(text("DELETE FROM statistics_meta WHERE id = :m"), {"m": w.mids[ALT]})
    w.svc._meta_cache = {} if hasattr(w.svc, "_meta_cache") else None
    db.add(SensorSnapshot(anlage_id=w.a.id, sensor_key=KEY, zeitpunkt=T1 + timedelta(minutes=30), wert_kwh=438.5,
                          quelle="live_fallback"))
    await db.commit()
    if sprengsatz:
        async def jeder(db_, anlage_id, key, t1, _wert):
            return (await db_.execute(text("SELECT wert_kwh FROM sensor_snapshots WHERE anlage_id = :a AND sensor_key = :k AND "
                                           "zeitpunkt < :z ORDER BY zeitpunkt DESC LIMIT 1"),
                                      {"a": anlage_id, "k": key, "z": (T1 + timedelta(hours=1)).isoformat(sep=" ")})).scalar()
        monkeypatch.setattr(einzug, "_rand_alt", jeder)
    _ha_bis(w, _ep(U.replace(minute=0)) - STUNDE)
    await _umstellen(w, U, monkeypatch, von_hand=True)
    await _stunde(w, T1 + timedelta(hours=1))
    row = await _wechsel(db)
    alt_07 = lab.alt[lab.e1 - STUNDE][1]
    assert row.ansatz == "schnitt" and row.vorher["art"] == "eingefroren"
    assert row.stand_alt_ende == pytest.approx(438.5 if sprengsatz else alt_07)
    if not sprengsatz:
        assert all(w_ != 438.5 for _t, w_ in await _reihe(db))


# ═══ M8a — «Alle Monatswerte» und Import-Vorschau ═══════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("sprengsatz", [False, True])
async def test_m8a_monat_nur_mit_dem_alten_sensor_steht_in_der_liste(db, monkeypatch, sprengsatz):
    """Ein Monat, in dem nur der alte Sensor Werte hat (Oktober; der neue beginnt am 03.11.), steht in «Alle Monatswerte» und in
    der Import-Vorschau — mit dem Wert, den «Aus HA laden» für den Monat nennt. Sprengsatz (HEAD): die Liste fragt nur die
    heutigen Entitäten ⇒ der Monat fehlt."""
    from backend.api.routes.ha_statistics import get_alle_monatswerte, get_import_vorschau, get_monatswerte
    from backend.services.zuordnung_wechsel import monat as mo
    from backend.tests.test_sensorwechsel_u2a1_proben import _lab_welt

    if sprengsatz:
        monkeypatch.setattr(mo, "alle_monatswerte", lambda db_, aid, svc, ids, ab=None: _gleich(svc.get_alle_monatswerte(ids, ab)))
    lab = Lab(datetime(2026, 11, 3, 7), start=datetime(2026, 9, 29))
    a, _svc = await _lab_welt(db, monkeypatch, lab)
    okt = lab.soll(lambda t: (t.year, t.month) == (2026, 10))

    def wert(r):
        return next((f.differenz for i in r.investitionen for f in i.felder if f.feld == "ladung_kwh"), None)
    alle = {(r.jahr, r.monat): wert(r) for r in await get_alle_monatswerte(a.id, None, None, db)}
    vorschau = {(m.jahr, m.monat) for m in (await get_import_vorschau(a.id, db)).monate}
    einzel = wert(await get_monatswerte(a.id, 2026, 10, db))
    if sprengsatz:
        assert (2026, 10) not in alle and (2026, 10) not in vorschau and einzel == pytest.approx(okt)
        return
    assert alle[(2026, 10)] == pytest.approx(okt) == pytest.approx(einzel) and (2026, 10) in vorschau


async def _gleich(x):
    return x


# ═══ P-1 — Korrektur zwischen zwei Sensoren: Rand-Stände an «Falsch seit» ══════════════════════════════════════════════


# ═══ Erste und letzte Zeile über WebSocket (Bauplan Nr. 143 (3)) ════════════════════════════════════════════════════════

class _WsAttrappe:
    """Ein WebSocket-Transport über Stundenzeilen ``{start_ts: sum}``: ``statistiken`` fasst zu month/day zusammen wie HA und
    zählt die Aufrufe (Periode, Zahl der gelieferten Zeilen)."""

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


@pytest.mark.parametrize("sprengsatz", [False, True])
def test_ws_erste_und_letzte_zeile_gestuft(monkeypatch, sprengsatz):
    """Über WebSocket: die erste Zeile gestuft month → day → hour; ``get_stundenzeile_bis`` mit leerem 24-h-Fenster (die letzte
    Zeile liegt 200 Tage zurück) gestuft statt «alles bis t» (Lab M2: 3 Aufrufe statt 5 mit 19 776 Zeilen). Sprengsatz: nur der
    Monat von t ⇒ die Zeile im Vormonat wird nicht gefunden."""
    from backend.services import ha_statistik_rand as hr

    beginn, ende_ = datetime(2026, 1, 15, 5), datetime(2026, 4, 30, 22)
    zeilen = {e: float(i) for i, e in enumerate(range(_ep(beginn), _ep(ende_) + 1, STUNDE))}
    spaeter = _ep(datetime(2026, 11, 16, 13))            # eine Zeile kurz NACH t (12:30): Monat und Tag von t tragen sie —
    zeilen[spaeter] = 9999.0                            # die gesuchte Zeile liegt im Monat davor
    svc, ws = _ws_dienst(monkeypatch, zeilen)
    if sprengsatz:
        monkeypatch.setattr(hr, "_ws_letzte", lambda s, sid, ts: None)
    erste = hr.erste_zeile(svc, "sensor.x", float(_ep(datetime(2026, 11, 1))))
    assert erste["start_ts"] == _ep(beginn) and [p for p, _n in ws.aufrufe] == ["month", "day", "hour"]
    ws.aufrufe.clear()
    t = _ep(datetime(2026, 11, 16, 12, 30))                 # 200 Tage nach der letzten Zeile
    z = svc.get_stundenzeile_bis("sensor.x", float(t))
    if sprengsatz:
        assert z is None
        return
    assert z["start_ts"] == _ep(ende_) and z["sum"] == zeilen[_ep(ende_)]
    assert sum(n for _p, n in ws.aufrufe) < 100 and all(p != "hour" or n <= 25 for p, n in ws.aufrufe)


def test_stand_und_spiegel():
    """Die Höhen-Prüfung des Ansetzens (``ansatz.lage``: ``hoehe_passt``): ein gespeicherter Stand passt zum HA-Spiegel, wenn er
    um höchstens 0,01 kWh von ``summe + offset`` abweicht (bis Weg B, Sitzung B3a, in ``core/berechnungen/zaehler_versatz.py``
    und den Proben des Befunds ``zaehler_versatz``)."""
    from backend.core.berechnungen.zaehler_naht import stand_passt_zum_spiegel

    assert stand_passt_zum_spiegel(511.641, 511.6414, 0.0)
    assert stand_passt_zum_spiegel(303.0, 511.0, -208.0)
    assert not stand_passt_zum_spiegel(1415.586, 3322.086, 0.0)
    assert not stand_passt_zum_spiegel(1.0, None, 0.0)


