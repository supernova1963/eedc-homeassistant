"""N-585 — eine gemessene 0 bleibt eine 0; ein Feld ohne Messung bleibt ``None``.

**Der Fund.** Die Sammler des laufenden Monats (und des abgeschlossenen Monats ohne Monatsabschluss) ließen nur Werte
über 0 durch. Ein autarker Monat (Netzbezugs-Zähler flach) verlor Gesamtverbrauch, Autarkie, Stromrechnung und Ergebnis
und bekam den Rat „Den Zähler dieser Größe zuordnen" — obwohl der Zähler zugeordnet ist und 0 misst. Eine
Nulleinspeisung verlor Eigenverbrauch, Quote, Erlös und Netto-Ertrag.

**Die Regel** (Bauplan N-585, Fassung 2; ``KONZEPT-UNVOLLSTAENDIGE-WERTE.md`` §3): ein Feld, für das eine Quelle im Monat
**gemessen** hat, trägt deren Wert auch dann, wenn er 0 ist. Gemessen heißt bei der HA-Statistik mindestens ein
Intervall (Anker + eine Zeile oder zwei Zeilen — ``SensorMonatswert.intervalle``), bei der Tagesebene mindestens eine
Stunde mit Wert (``*_erfasst``). Eine einzelne Statistik-Zeile misst kein Intervall; ihre 0 wäre erfunden. Die 0 gilt für
Einspeisung, Netzbezug, den Anlagen-PV-Zähler und die Gerätefelder von Speicher, Balkonkraftwerk, Wallbox und E-Auto;
seit N-881 (17.12.2026, Grundregel Quellentreue) für jedes Zählerfeld jedes Geräts, auch den PV-String (bis dahin
ausgenommen, Halteprobe ``test_halteprobe_string_flach_tage_tragen_nicht`` jetzt umgedreht). Die Wärmepumpe folgt seit HA-Bauform E4d
(Bauplan §8a, Rest N-585): Strom 0 und Wärme 0 gemessen ist „kein Betrieb im Zeitraum".

**Datenstand wie im Betrieb** (Matrix-Bausteine, ``pv_achse_matrix.py``): HA-Langzeitstatistik im Recorder-Schema mit
dem echten ``HAStatisticsService``, Tageszeilen über den echten ``aggregate_day`` für Juni und die drei Juli-Tage — HA
UND Tagesebene zugleich, wie im Betrieb. Dazu Speicher, Wärmepumpe und Wallbox mit eigenen HA-Zählern (Bauform der
T3-Probe ``test_n624_quellen_laufender_monat.py``). Juli 2026 läuft (``JETZT`` = 04.07. 00:30), der Juni ist
abgeschlossen, aber ohne Monatsabschluss. Standalone: Zählerstände in ``sensor_snapshots``, kein HA.

Je Juli-Tag: Süd 12 · West 6 · Balkon 3 (Σ PV 21), Einspeisung 6, Netzbezug 7,2; Akku Ladung 3 / Entladung 2, WP Strom
7,2 / Wärme 21,6, Wallbox 3. Tarif 30 ct / 8 ct.
"""

from __future__ import annotations

import shutil
import tempfile
import time as _zeit
from datetime import datetime, timedelta
from typing import Optional
from unittest.mock import patch

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm.attributes import flag_modified

from backend.models import Anlage, Investition
from backend.tests import ha_lts_helfer
from backend.tests import pv_achse_matrix as mx


def _null(_t):
    return 0.0


def _sonne(rate):
    return lambda t: rate if t.hour in mx.PROD_STUNDEN else 0.0


#: Weitere Geräte mit eigenen HA-Zählern — ``name: (typ, parameter, {feld: rate_fn})`` (T3-Probe).
def _zusatz(**ersetze):
    e = {
        "Akku": ("speicher", {"kapazitaet_kwh": 10.0},
                 {"ladung_kwh": _sonne(0.5), "entladung_kwh": lambda t: 0.4 if 18 <= t.hour <= 22 else 0.0}),
        "WP": ("waermepumpe", None, {"stromverbrauch_kwh": lambda t: 0.3, "waerme_kwh": lambda t: 0.9}),
        "Wallbox": ("wallbox", None, {"ladung_kwh": lambda t: 1.0 if 11 <= t.hour <= 13 else 0.0}),
    }
    e.update(ersetze)
    return e


class _Lauf:
    """``async with _Lauf(form, zusatz, abweichung) as (db, aid, ids)`` — Seed, HA-Dienst, Tageszeilen Juni + Juli."""

    def __init__(self, form_id: str, zusatz: Optional[dict] = None, abweichung: Optional[dict] = None,
                 *, ohne_basis: tuple[str, ...] = (), tage=mx.TAGE_JUNI + mx.TAGE_JULI):
        self.form = mx.FORMEN[form_id]
        self.zusatz, self.abw, self.ohne_basis, self.tage = zusatz, abweichung, ohne_basis, tage

    async def __aenter__(self):
        self.verz = tempfile.mkdtemp(prefix="eedc-n585-")
        self.engine, self.db = await mx._neue_db(f"{self.verz}/x.db")
        db = self.db
        aid, ids = await mx.seed_anlage(db, self.form)
        svc = mx.seed_ha(self.form, abweichung=self.abw)
        a = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        m = dict(a.sensor_mapping)
        inv_map = dict(m.get("investitionen") or {})
        for name, (typ, param, felder) in (self.zusatz or {}).items():
            kw = dict(anlage_id=aid, typ=typ, bezeichnung=name, anschaffungsdatum=mx.D0, anschaffungskosten_gesamt=1000.0)
            if param:
                kw["parameter"] = dict(param)
            inv = Investition(**kw)
            db.add(inv)
            await db.flush()
            ids[name] = inv.id
            fm = {}
            for feld, fn in felder.items():
                sid = f"sensor.{name.lower()}_{feld}"
                fm[feld] = {"strategie": "sensor", "sensor_id": sid}
                mid = ha_lts_helfer.sensor(svc, sid, "kWh", has_sum=True)
                stand, zeilen, t = 500.0, [], mx.REIHE_VON
                while t < mx.REIHE_BIS:
                    stand += fn(t)
                    zeilen.append({"m": mid, "t": _zeit.mktime(t.timetuple()), "w": round(stand, 4),
                                   "s": round(stand - 500.0, 4)})
                    t += timedelta(hours=1)
                with svc._engine.begin() as conn:     # ``sum`` ab dem Nullpunkt wie HA, ``state`` = Zählerstand
                    conn.execute(text("INSERT INTO statistics (metadata_id, start_ts, state, sum) "
                                      "VALUES (:m, :t, :w, :s)"), zeilen)
            inv_map[str(inv.id)] = {"felder": fm}
        m["investitionen"] = inv_map
        if self.ohne_basis:
            m["basis"] = {k: v for k, v in m["basis"].items() if k not in self.ohne_basis}
        a.sensor_mapping = m
        flag_modified(a, "sensor_mapping")
        await db.commit()
        self.st = mx._umgebung(svc)
        self.st.__enter__()
        await mx.aggregiere_tage(db, self.form, aid, self.tage)
        self.aid, self.ids = aid, ids
        return db, aid, ids

    async def __aexit__(self, *exc):
        self.st.__exit__(*exc)
        await self.db.close()
        await self.engine.dispose()
        shutil.rmtree(self.verz, ignore_errors=True)


async def _monat(db, aid, monat: int) -> dict:
    import backend.api.routes.aktueller_monat as am

    r = await am.get_aktueller_monat(anlage_id=aid, jahr=mx.JAHR, monat=monat, db=db)
    return r.model_dump(mode="json")


def _r(x, n=2):
    return None if x is None else round(float(x), n)


def _bilanz(d: dict) -> dict:
    return {
        "netz": _r(d["netzbezug_kwh"]), "einsp": _r(d["einspeisung_kwh"]), "ev": _r(d["eigenverbrauch_kwh"]),
        "quote": _r(d["eigenverbrauch_quote_prozent"], 1), "gv": _r(d["gesamtverbrauch_kwh"]),
        "autarkie": _r(d["autarkie_prozent"], 1), "kosten": _r(d["netzbezug_kosten_euro"]),
        "ergebnis": _r(d["ergebnis_euro"]), "fehlend": d["fehlende_posten"], "gruende": sorted(d["datenlage_gruende"]),
    }


# ── Bilanzfälle: Netzbezug 0 · Einspeisung 0 · Volleinspeiser · beide 0 ─────────────────────────────────────────────

#: ``name: (form, zusatz, abweichung, {monat: {feld: soll}})`` — Soll aus dem Bauplan, Abschnitt „Erwartete Zahlen".
BILANZ = {
    "netzbezug-0": ("F06", _zusatz(), {"sensor.netz": (_null, None)}, {
        mx.JULI: {"netz": 0.0, "gv": 42.0, "autarkie": 100.0, "kosten": 0.0, "ergebnis": 16.2},
        mx.JUNI: {"netz": 0.0, "gv": 420.0, "autarkie": 100.0, "kosten": 0.0, "ergebnis": 162.0},
    }),
    "einspeisung-0": ("F06", _zusatz(), {"sensor.einsp": (_null, None)}, {
        mx.JULI: {"einsp": 0.0, "ev": 60.0, "quote": 95.2, "autarkie": 73.5, "gv": 81.6, "ergebnis": 13.68},
        mx.JUNI: {"einsp": 0.0, "ev": 600.0, "ergebnis": 136.8},
    }),
    "volleinspeiser": ("F06", None, {"sensor.netz": (_null, None), "sensor.einsp": (_sonne(3.5), None)}, {
        mx.JULI: {"netz": 0.0, "einsp": 63.0, "ev": 0.0, "gv": 0.0, "ergebnis": 5.04},
        mx.JUNI: {"netz": 0.0, "einsp": 630.0, "gv": 0.0, "ergebnis": 50.4},
    }),
    "beide-0": ("F06", _zusatz(), {"sensor.netz": (_null, None), "sensor.einsp": (_null, None)}, {
        mx.JULI: {"netz": 0.0, "einsp": 0.0, "autarkie": 100.0, "gv": 60.0, "ergebnis": 20.16},
    }),
}


@pytest.mark.parametrize("fall", list(BILANZ))
async def test_bilanz_gemessene_null(fall):
    form_id, zusatz, abw, soll = BILANZ[fall]
    async with _Lauf(form_id, zusatz, abw) as (db, aid, _ids):
        for monat, felder in soll.items():
            b = _bilanz(await _monat(db, aid, monat))
            assert {k: b[k] for k in felder} == felder, (fall, monat, b)
            # Die Ergebnis-Leiter nennt keinen Posten als fehlend, der gemessen 0 ist — und der Rat
            # „Zähler zuordnen" erscheint nicht für einen Zähler, der zugeordnet ist und liefert.
            assert "Stromrechnung" not in b["fehlend"], (fall, monat, b)
            assert "Einspeise-Erlös" not in b["fehlend"], (fall, monat, b)
            assert not {"netzbezug_kwh", "einspeisung_kwh"} & set(b["gruende"]), (fall, monat, b)


# ── Gegenproben: ohne Messung bleibt None ──────────────────────────────────────────────────────────────────────────


async def test_nicht_zugeordnet_bleibt_none_mit_grund():
    """Netzbezug nicht zugeordnet: die Tagesebene trägt 72 Stunden ohne Wert — ohne ``erfasst`` wäre es 0 / 100 %.

    Seit Etappe 1 Lauf 7 (Symbol statt Satz, Entscheid 20.12.2026): im abgeschlossenen Juni nennt der Befund
    ``md_feld_nicht_erfasst`` den Netzbezug — er trägt dessen Symbol und keinen Satz; der laufende Juli behält den Satz."""
    async with _Lauf("F06", _zusatz(), ohne_basis=("netzbezug",)) as (db, aid, _ids):
        for monat in (mx.JULI, mx.JUNI):
            d = await _monat(db, aid, monat)
            b = _bilanz(d)
            assert (b["netz"], b["gv"], b["autarkie"], b["kosten"]) == (None, None, None, None), (monat, b)
            verweis = (d["datenlage_verweise"].get("netzbezug_kwh") or {}).get("code")
            soll = (True, None) if monat == mx.JULI else (False, "md_feld_nicht_erfasst")
            assert ("netzbezug_kwh" in b["gruende"], verweis) == soll, (monat, b, d["datenlage_verweise"])


async def test_zugeordnet_ohne_zeilen_im_abgeschlossenen_monat_bleibt_none():
    """Netz-Sensor zugeordnet, aber ab Juni ohne Statistik-Zeilen — der ABGESCHLOSSENE Juni bleibt ohne Wert.

    (Im laufenden Juli liefert die Randstunde der Tagesebene 0,4 kWh — das ist eine andere Frage, Bauplan N-585.)
    Nachtrag N7 (Q1, 28.11.2026): N6 hatte hier die Randstunde des 01.06. (0,4 kWh, eine Stunde des Mai) als Monatswert gezeigt —
    im vergangenen Monat trägt ein Feld die Tage seither nur, wenn seine Tagesspur bis zum Monatsletzten reicht.
    Seit Etappe 1 Lauf 7 (Harte Regel Nr. 2 b, Entscheid Gernot 19.12.2026): der Zähler hat vor dem Juni keine Zeile in
    ``kanal_statistik`` — der Juni liegt vor seinem ersten Wert und zeigt «—» ohne Satz und ohne Symbol.
    """
    ab_juni = lambda t: t >= datetime(2026, 6, 1)  # noqa: E731
    async with _Lauf("F06", None, {"sensor.netz": (None, ab_juni)}) as (db, aid, _ids):
        d = await _monat(db, aid, mx.JUNI)
        b = _bilanz(d)
        assert (b["netz"], b["gv"], b["autarkie"]) == (None, None, None), b
        assert ("netzbezug_kwh" in b["gruende"], d["datenlage_verweise"]) == (False, {}), (b, d["datenlage_verweise"])


async def test_eine_zeile_ohne_anker_ist_keine_messung():
    """Der Netz-Sensor hat überhaupt nur EINE Statistik-Zeile (03.07. 22:00). Seit der Regel «Anfangsstand 0 am Beginn einer
    HA-Statistik» (21.11.2026) misst sie wie in HA ein Intervall ab 0: ihre Stunde (0,4 kWh) — bis dahin (0,0, 0 Intervalle)."""
    async with _Lauf("F06", None, {"sensor.netz": (None, lambda t: t != datetime(2026, 7, 3, 22))},
                     tage=mx.TAGE_JULI) as (db, aid, _ids):
        import backend.services.ha_statistics_service as hss
        w = hss._ha_statistics_service.get_monatswerte(["sensor.netz"], mx.JAHR, mx.JULI).sensoren
        assert [(x.differenz, x.intervalle) for x in w] == [(0.4, 1)]
        b = _bilanz(await _monat(db, aid, mx.JULI))
        assert (b["netz"], b["gv"], b["autarkie"]) == (0.4, 45.4, 99.1), b     # bis 21.11.2026: (None, None, None)


# ── Cockpit → Jahr ─────────────────────────────────────────────────────────────────────────────────────────────────


async def test_jahr_kopf_autarker_monat():
    from backend.services.jahres_aggregat import baue_jahr

    async with _Lauf("F06", _zusatz(), {"sensor.netz": (_null, None)}) as (db, aid, _ids):
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        ist = {k: _r(kopf.get(k), 1 if k == "autarkie_prozent" else 2)
               for k in ("netzbezug_kwh", "gesamtverbrauch_kwh", "autarkie_prozent", "ergebnis_euro")}
        assert ist == {"netzbezug_kwh": 0.0, "gesamtverbrauch_kwh": 462.0, "autarkie_prozent": 100.0,
                       "ergebnis_euro": 178.2}, ist
        assert not any("Stromrechnung" in p for p in kopf.get("fehlende_posten") or []), kopf.get("fehlende_posten")
        # Etappe 1 Lauf 11 (Harte Regel Nr. 6, R-Q), dieselbe Welt: die Eingänge des Solar-Anteils paarweise (kein Monat
        # trägt Ladung UND Netzladung) und die Monate mit Speicher in Betrieb ohne Ladung und Entladung.
        from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse
        sp = {k: kopf.get(k) for k in ("speicher_solaranteil_ladung_kwh", "speicher_solaranteil_netzladung_kwh",
                                       "speicher_monate_ohne_wert")}
        assert sp == {"speicher_solaranteil_ladung_kwh": None, "speicher_solaranteil_netzladung_kwh": None,
                      "speicher_monate_ohne_wert": 0}, sp
        assert AktuellerMonatResponse.model_validate(kopf).speicher_solaranteil_prozent is None   # kein Paar ⇒ «—»


async def test_jahr_kopf_speicher_in_betrieb_ohne_wert():
    """Etappe 1 Lauf 11 (Harte Regel Nr. 6): ein Speicher in Betrieb, dessen Ladung und Entladung kein Monat trägt,
    zählt im Kopf als Monat ohne Wert — die Gesamtzeile der Speicher-Tabelle heißt dann «unvollständig»."""
    from backend.services.jahres_aggregat import baue_jahr

    async with _Lauf("F06", _zusatz(Akku=("speicher", {"kapazitaet_kwh": 10.0}, {}))) as (db, aid, _ids):
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        sp = {k: kopf.get(k) for k in ("speicher_solaranteil_ladung_kwh", "speicher_solaranteil_netzladung_kwh",
                                       "speicher_monate_ohne_wert")}
        assert sp == {"speicher_solaranteil_ladung_kwh": None, "speicher_solaranteil_netzladung_kwh": None,
                      "speicher_monate_ohne_wert": 2}, sp
        assert [(m["monat"], m["hat_speicher"], m["speicher_ladung_kwh"]) for m in j["monate"]] == [
            (mx.JUNI, True, None), (mx.JULI, True, None)]


# ── Der Korb: Speicher · Balkonkraftwerk · Wallbox · Anlagen-PV-Zähler ─────────────────────────────────────────────

#: ``name: (form, zusatz, abweichung, {feld der Antwort: soll})`` — Juli laufend, Juni ohne Abschluss = × 10.
KORB = {
    "bkw-flach": ("F06", _zusatz(), {"sensor.pv_balkon": (_null, None)},
                  {"bkw_erzeugung_kwh": 0.0, "pv_erzeugung_kwh": 54.0}),
    "speicher-flach": ("F06", _zusatz(Akku=("speicher", {"kapazitaet_kwh": 10.0},
                                            {"ladung_kwh": _null, "entladung_kwh": _null})), {},
                       {"speicher_ladung_kwh": 0.0, "speicher_entladung_kwh": 0.0, "eigenverbrauch_kwh": 45.0}),
    "wallbox-flach": ("F06", _zusatz(Wallbox=("wallbox", None, {"ladung_kwh": _null})), {},
                      {"emob_ladung_kwh": 0.0}),
    "anlagenzaehler-flach-neben-einzelzaehlern": ("F02", _zusatz(), {"sensor.pv_gesamt": (_null, None)},
                                                  {"pv_erzeugung_kwh": 63.0}),
    "nur-anlagenzaehler-flach": ("F01", _zusatz(), {"sensor.pv_gesamt": (_null, None)},
                                 {"pv_erzeugung_kwh": 0.0}),
}


@pytest.mark.parametrize("fall", list(KORB))
async def test_korb_gemessene_null(fall):
    form_id, zusatz, abw, soll = KORB[fall]
    async with _Lauf(form_id, zusatz, abw) as (db, aid, _ids):
        for monat, mal in ((mx.JULI, 1), (mx.JUNI, 10)):
            d = await _monat(db, aid, monat)
            ist = {k: _r(d[k]) for k in soll}
            assert ist == {k: round(v * mal, 2) for k, v in soll.items()}, (fall, monat, ist)


# ── Wärmepumpe: eine gemessene 0 ist erfasst (HA-Bauform E4d, Bauplan §8a, Rest N-585) ──────────────────────────────


async def test_wp_kein_betrieb_strom_und_waerme_gemessen_null():
    """Strom 0 UND Wärme 0 gemessen: Mengen 0 (nicht leer), Arbeitszahl „—" mit dem Zeitraum-Grund der Kette (Stufe 3,
    „kein Heizbetrieb in diesem Zeitraum", Klasse Zeitraum), Ersparnis 0 €, die Ergebnis-Leiter führt die Zeile nicht
    als „fehlt" — im laufenden Monat und im Juni ohne Abschluss (Bauplan §8a)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import GRUND_KEIN_HEIZBETRIEB, grund_klasse

    zusatz = _zusatz(WP=("waermepumpe", None, {"stromverbrauch_kwh": _null, "waerme_kwh": _null}))
    async with _Lauf("F06", zusatz) as (db, aid, _ids):
        for monat in (mx.JULI, mx.JUNI):
            d = await _monat(db, aid, monat)
            assert (d["wp_strom_kwh"], d["wp_waerme_kwh"]) == (0.0, 0.0), (monat, d["wp_strom_kwh"], d["wp_waerme_kwh"])
            assert d["wp_jaz"] is None and d["wp_jaz_grund"] == GRUND_KEIN_HEIZBETRIEB, (monat, d["wp_jaz_grund"])
            assert grund_klasse(d["wp_jaz_grund"]) == "zeitraum"
            assert d["wp_ersparnis_euro"] == 0.0, (monat, d["wp_ersparnis_euro"])
            assert not any("WP" in p for p in d["fehlende_posten"]), (monat, d["fehlende_posten"])


async def test_wp_kein_betrieb_je_geraet_und_im_abgeschlossenen_monat():
    """Dieselbe Regel je Gerät (Tabelle „Zahlen je Gerät": Zeile mit 0/0 und dem Zeitraum-Grund) und im Monat MIT
    Monatszeile (Strom 0 und Wärme 0 gespeichert): die T-Konto-Zeile nennt 0,00 €, nicht „fehlt"."""
    from backend.core.berechnungen.waermepumpe_kennzahl import GRUND_KEIN_HEIZBETRIEB
    from backend.models import InvestitionMonatsdaten

    zusatz = _zusatz(WP=("waermepumpe", None, {"stromverbrauch_kwh": _null, "waerme_kwh": _null}))
    async with _Lauf("F06", zusatz) as (db, aid, ids):
        d = await _monat(db, aid, mx.JULI)
        zeile = next(g for g in d["wp_geraete"] if g["investition_id"] == ids["WP"])
        assert (zeile["strom_kwh"], zeile["waerme_kwh"], zeile["jaz"], zeile["jaz_grund"]) == (
            0.0, 0.0, None, GRUND_KEIN_HEIZBETRIEB), zeile
        db.add(InvestitionMonatsdaten(investition_id=ids["WP"], jahr=mx.JAHR, monat=mx.JUNI,
                                      verbrauch_daten={"stromverbrauch_kwh": 0.0, "waerme_kwh": 0.0}))
        await db.commit()
        d = await _monat(db, aid, mx.JUNI)
        wp_zeile = next(f for f in d["investitionen_financials"] if f["typ"] == "waermepumpe")
        assert wp_zeile["ersparnis_euro"] == 0.0, wp_zeile
        assert (d["wp_strom_kwh"], d["wp_waerme_kwh"], d["wp_ersparnis_euro"]) == (0.0, 0.0, 0.0)
        assert not any("WP" in p for p in d["fehlende_posten"]), d["fehlende_posten"]


async def test_wp_kein_betrieb_im_jahr_uebersicht_und_cockpit_jahr():
    """H-4 (Entscheid Master, §8a gilt für alle Sichten): ein Jahr, dessen Monat mit Zeile Strom 0 und Wärme 0 trägt,
    nennt in der Übersicht und in Cockpit → Jahr den Zeitraum-Grund wie Cockpit → Monat — ohne Zeile („nicht
    erfasst") bleibt es bei Stufe 1."""
    from backend.api.routes.cockpit.komponenten import get_komponenten_zeitreihe
    from backend.api.routes.cockpit.uebersicht import get_cockpit_uebersicht
    from backend.core.berechnungen.waermepumpe_kennzahl import GRUND_KEIN_HEIZBETRIEB, GRUND_KEIN_STROM
    from backend.models import Investition, InvestitionMonatsdaten
    from backend.services.jahres_aggregat import baue_jahr

    zusatz = _zusatz(WP=("waermepumpe", None, {"stromverbrauch_kwh": _null, "waerme_kwh": _null}))
    async with _Lauf("F06", zusatz) as (db, aid, ids):
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        assert (u.wp_cop, u.wp_cop_grund) == (None, GRUND_KEIN_STROM)        # ohne Zeile: nicht erfasst
        # PDF-Jahresbericht (22.12.2026, Harte Regel Nr. 2 b/Nr. 6), dieselbe Welt ohne Zeile der Wärmepumpe: Strom «–»
        # statt «0 kWh», keine CO₂-Einsparung der Wärmepumpe, die Gesamt-Zeile zählt die übrigen Posten und heißt
        # «unvollständig». Gegenprobe unten mit der Zeile Strom 0 / Wärme 0.
        from backend.services.pdf.builders.jahresbericht import build_jahresbericht_context
        from backend.services.pdf.engine import render_html
        ctx = await build_jahresbericht_context(db, aid, jahr=mx.JAHR)
        co2 = ctx["co2"]
        assert (ctx["waermepumpe"]["strom_kwh"], co2["wp_kg"], co2["gesamt_unvollstaendig"]) == (None, None, True)
        assert co2["gesamt_kg"] == pytest.approx(co2["pv_kg"] + max(0, co2["emob_kg"]))
        html = render_html("jahresbericht.html", ctx)
        assert "<th>Stromverbrauch</th><td>–</td>" in html and "(vs. Gas)</th><td>–</td>" in html
        db.add(InvestitionMonatsdaten(investition_id=ids["Akku"], jahr=mx.JAHR, monat=mx.JUNI,
                                      verbrauch_daten={"ladung_kwh": 10.0, "entladung_kwh": 8.0}))
        await db.commit()
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        kz = (await get_komponenten_zeitreihe(anlage_id=aid, jahr=mx.JAHR, db=db)).model_dump()
        # Etappe 1 Lauf 11 (Harte Regel Nr. 2 b/Nr. 6), dieselbe Welt: der Juni hat eine Monatszeile (Akku), die aktive
        # Wärmepumpe führt in ihm keine — kein Wert statt 0 €, und die Übersicht nennt den Monat.
        assert (u.wp_ersparnis_euro, u.wp_ersparnis_monate_ohne_wert) == (None, 1)
        assert [(w["monat"], w["wp_ersparnis_euro"]) for w in kz["monatswerte"]] == [(mx.JUNI, None)]
        # Paket A (21.12.2026, Harte Regel Nr. 6): fehlt die WP-Ersparnis eines Monats, ist die Rendite «–» — der
        # Speicher bekommt Kosten, damit die Rendite ohne die Lücke eine Zahl wäre (Gegenprobe unten, Zeile WP 0/0).
        akku = await db.get(Investition, ids["Akku"])
        akku.anschaffungskosten_gesamt, akku.betriebskosten_jahr = 1000.0, 120.0
        await db.commit()
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        assert (u.wp_ersparnis_euro, u.wp_ersparnis_monate_ohne_wert, u.jahres_rendite_prozent) == (None, 1, None)
        db.add(InvestitionMonatsdaten(investition_id=ids["WP"], jahr=mx.JAHR, monat=mx.JUNI,
                                      verbrauch_daten={"stromverbrauch_kwh": 0.0, "waerme_kwh": 0.0}))
        await db.commit()
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        assert (u.wp_cop, u.wp_cop_grund) == (None, GRUND_KEIN_HEIZBETRIEB)
        kz = (await get_komponenten_zeitreihe(anlage_id=aid, jahr=mx.JAHR, db=db)).model_dump()
        # Gegenprobe Lauf 11: dieselbe Wärmepumpe mit Zeile Strom 0 und Wärme 0 (E4d, N-670) — eine 0 €, kein Monat fehlt.
        assert (u.wp_ersparnis_euro, u.wp_ersparnis_monate_ohne_wert) == (0.0, 0)
        assert u.jahres_rendite_prozent is not None                         # Gegenprobe Paket A: ohne Lücke eine Zahl
        assert [(w["monat"], w["wp_ersparnis_euro"]) for w in kz["monatswerte"]] == [(mx.JUNI, 0.0)]
        # Gegenprobe PDF-Jahresbericht: die gespeicherte 0 ist ein Wert (Nr. 2 c) — «0 kWh», die CO₂-Einsparung eine Zahl.
        ctx = await build_jahresbericht_context(db, aid, jahr=mx.JAHR)
        assert (ctx["waermepumpe"]["strom_kwh"], ctx["co2"]["gesamt_unvollstaendig"]) == (0.0, False)
        assert ctx["co2"]["wp_kg"] is not None
        assert "<th>Stromverbrauch</th><td>0 kWh</td>" in render_html("jahresbericht.html", ctx)
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        assert (kopf["wp_jaz"], kopf["wp_jaz_grund"]) == (None, GRUND_KEIN_HEIZBETRIEB), kopf["wp_jaz_grund"]
        # R1 (Lauf 13), dieselbe Welt: eine Wärmepumpe allein trägt keinen Lücken-Vermerk — eine zweite, aktive
        # Wärmepumpe ohne Zeile im Juni macht die Summe der ersten «unvollständig»: in Monat, Übersicht und Jahr.
        from backend.core.berechnungen.waermepumpe_kennzahl import VORBEHALT_UNVOLLSTAENDIG
        from backend.models import Investition
        assert (u.wp_ersparnis_vorbehalt, kopf["wp_ersparnis_vorbehalt"]) == (None, None)
        wp1 = await db.get(Investition, ids["WP"])
        db.add(Investition(anlage_id=aid, typ="waermepumpe", bezeichnung="WP 2", aktiv=True,
                           anschaffungsdatum=wp1.anschaffungsdatum, parameter=dict(wp1.parameter or {})))
        await db.commit()
        db.expire_all()                                      # die Anlage lädt ihre Investitionen neu
        d = await _monat(db, aid, mx.JUNI)
        assert (d["wp_ersparnis_euro"], d["wp_ersparnis_vorbehalt"]) == (0.0, VORBEHALT_UNVOLLSTAENDIG), d[
            "wp_ersparnis_vorbehalt"]
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        assert (u.wp_ersparnis_euro, u.wp_ersparnis_vorbehalt) == (0.0, VORBEHALT_UNVOLLSTAENDIG)
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        assert kopf["wp_ersparnis_vorbehalt"] == VORBEHALT_UNVOLLSTAENDIG
        # G1/G3 (Lauf 13, WK-13), dieselbe Welt mit zwei Wärmepumpen: Zähler beider Geräte am selben Juni-Tag. Monat
        # und Jahr tragen den Wert je Gerät (Summe der Tage, Max/Tag des Geräts); der Jahresbericht eine Zeile je Gerät
        # ohne gemeinsame Laufzeit je Start und am Posten «+ WP-Ersparnis» der Rendite die Lücke (R1).
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.services.pdf.builders.jahresbericht import build_jahresbericht_context
        wp2 = (await db.execute(select(Investition).where(
            Investition.anlage_id == aid, Investition.bezeichnung == "WP 2"))).scalar_one()
        tag = (await db.execute(select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == aid, TagesZusammenfassung.datum == mx.TAGE_JUNI[0]))).scalar_one()
        tag.komponenten_starts = {"wp_starts_anzahl": {str(ids["WP"]): 12, str(wp2.id): 3},
                                  "wp_betriebsstunden": {str(ids["WP"]): 9.0, str(wp2.id): 1.5}}
        await db.commit()
        d = await _monat(db, aid, mx.JUNI)
        zaehler = [(g["investition_id"], g["wp_starts"], g["wp_starts_max_tag"], g["wp_betriebsstunden"],
                    g["wp_betriebsstunden_max_tag"]) for g in d["wp_geraete"]]
        assert (ids["WP"], 12, 12, 9.0, 9.0) in zaehler, zaehler
        # Harte Regel Nr. 2 / WK-13 (21.12.2026): «WP 2» hat im Juni nur Zählerwerte, weder Strom noch Wärme — es
        # bekommt seine Zeile, Strom und Wärme «—» (bis 21.12.2026 stand es nur in der Summe der Kachel).
        assert (wp2.id, 3, 3, 1.5, 1.5) in zaehler, zaehler
        assert [(g["strom_kwh"], g["waerme_kwh"], g["jaz"]) for g in d["wp_geraete"]
                if g["investition_id"] == wp2.id] == [(None, None, None)]
        # Dieselbe Regel am Tag (Tag-Detail, `_mit_wp_zaehlern`): auch ohne eine andere Zeile; Gegenprobe ohne Zählerwert.
        from backend.api.routes.energie_profil.tag import _mit_wp_zaehlern
        invs = {str(i.id): i for i in (await db.execute(
            select(Investition).where(Investition.anlage_id == aid))).scalars()}
        anlage = await db.get(Anlage, aid)
        tag_zeilen = await _mit_wp_zaehlern(db, anlage, invs, mx.TAGE_JUNI[0], [])
        assert [(z.investition_id, z.name, z.strom_kwh, z.waerme_kwh, z.wp_starts, z.wp_betriebsstunden)
                for z in tag_zeilen] == [(ids["WP"], "WP", None, None, 12, 9.0), (wp2.id, "WP 2", None, None, 3, 1.5)]
        assert await _mit_wp_zaehlern(db, anlage, invs, mx.TAGE_JUNI[1], []) == []
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        assert [(g["investition_id"], g["wp_starts"], g["wp_betriebsstunden"]) for g in kopf["wp_geraete"]
                if g["investition_id"] == ids["WP"]] == [(ids["WP"], 12, 9.0)]
        ctx = await build_jahresbericht_context(db, aid, jahr=mx.JAHR)
        assert ctx["waermepumpe"]["zaehler_je_geraet"] == [
            {"name": "WP", "starts": 12, "betriebsstunden": 9.0, "laufzeit_pro_start_h": 0.75},
            {"name": "WP 2", "starts": 3, "betriebsstunden": 1.5, "laufzeit_pro_start_h": 0.5}]
        assert ctx["waermepumpe"]["laufzeit_pro_start_h"] is None
        assert ctx["kpis"]["rendite_wp_ersparnis_luecke"] == VORBEHALT_UNVOLLSTAENDIG
        assert ctx["kpis"]["rendite_prozent"] is None                       # Paket A: Rendite «–» bei Lücke


def test_wp_strom_null_ohne_waerme_layer():
    """Gegenfall (Bauplan §8a, Nachtrag aus der Nachmessung E4d) am Layer: Strom GEMESSEN 0 und Wärme NICHT erfasst ⇒
    Stufe 5 „kein Wärmemengenzähler zugeordnet" (bzw. der Wärme-Grund des Aufrufers) — Stufe 1 trifft nur den nicht
    erfassten Strom."""
    from backend.core.berechnungen.waermepumpe_kennzahl import (
        GRUND_KEIN_HEIZBETRIEB, GRUND_KEIN_STROM, GRUND_KEINE_WAERMEMESSUNG, arbeitszahl, grund_klasse, systemarbeitszahl,
    )

    assert systemarbeitszahl(None, 0.0).grund == GRUND_KEINE_WAERMEMESSUNG
    assert systemarbeitszahl(None, 0.0, waerme_fehlt_grund="Zählerrücksprung").grund == "Zählerrücksprung"
    assert grund_klasse(GRUND_KEINE_WAERMEMESSUNG) == "ausstattung"
    # Gegenproben: Strom nicht erfasst bleibt Stufe 1, beide gemessen 0 bleibt Stufe 3, Wärme > 0 bleibt Stufe 1 (H-2)
    assert systemarbeitszahl(None, None).grund == GRUND_KEIN_STROM
    assert systemarbeitszahl(0.0, 0.0, kein_betrieb_grund=GRUND_KEIN_HEIZBETRIEB).grund == GRUND_KEIN_HEIZBETRIEB
    assert systemarbeitszahl(100.0, 0.0, kein_betrieb_grund=GRUND_KEIN_HEIZBETRIEB).grund == GRUND_KEIN_STROM
    # arbeitszahl (je Gerät, je Funktion): mit dem Riegel des Aufrufers (kein_betrieb_grund)
    assert arbeitszahl(None, 0.0, kein_betrieb_grund=GRUND_KEIN_HEIZBETRIEB).grund == GRUND_KEINE_WAERMEMESSUNG
    assert arbeitszahl(0.0, 0.0, kein_betrieb_grund=GRUND_KEIN_HEIZBETRIEB,
                       waerme_fehlt_grund="kein Wert für diesen Tag").grund == "kein Wert für diesen Tag"
    assert arbeitszahl(0.0, 0.0, kein_betrieb_grund=GRUND_KEIN_HEIZBETRIEB).grund == GRUND_KEIN_HEIZBETRIEB
    assert arbeitszahl(None, 0.0).grund == GRUND_KEIN_STROM


async def test_wp_strom_null_ohne_waermezaehler_monat_geraet_und_jahr():
    """Gegenfall in den Sichten: eine Wärmepumpe mit Stromzähler (gemessen 0) und OHNE Wärmemengenzähler nennt in
    Cockpit → Monat (laufend und Juni ohne Abschluss), in der Übersicht und im Kopf von Cockpit → Jahr „kein
    Wärmemengenzähler zugeordnet" — vorher „kein Stromverbrauch erfasst". (Die Tabelle „Zahlen je Gerät" führt ein Gerät
    ohne Menge über 0 nur bei „kein Betrieb" — unverändert; die Geräte-Kennzahl prüft die Probe darunter.)"""
    from backend.api.routes.cockpit.uebersicht import get_cockpit_uebersicht
    from backend.core.berechnungen.waermepumpe_kennzahl import GRUND_KEINE_WAERMEMESSUNG
    from backend.models import InvestitionMonatsdaten
    from backend.services.jahres_aggregat import baue_jahr

    zusatz = _zusatz(WP=("waermepumpe", None, {"stromverbrauch_kwh": _null}))
    async with _Lauf("F06", zusatz) as (db, aid, ids):
        for monat in (mx.JULI, mx.JUNI):
            d = await _monat(db, aid, monat)
            assert (d["wp_strom_kwh"], d["wp_waerme_kwh"]) == (0.0, None), (monat, d["wp_strom_kwh"], d["wp_waerme_kwh"])
            assert (d["wp_jaz"], d["wp_jaz_grund"]) == (None, GRUND_KEINE_WAERMEMESSUNG), (monat, d["wp_jaz_grund"])
        db.add(InvestitionMonatsdaten(investition_id=ids["WP"], jahr=mx.JAHR, monat=mx.JUNI,
                                      verbrauch_daten={"stromverbrauch_kwh": 0.0}))
        await db.commit()
        u = await get_cockpit_uebersicht(anlage_id=aid, jahr=mx.JAHR, db=db)
        assert (u.wp_cop, u.wp_cop_grund) == (None, GRUND_KEINE_WAERMEMESSUNG)
        j = await baue_jahr(db, aid, mx.JAHR, heute=mx.JETZT.date())
        kopf = j["kopf"] if isinstance(j["kopf"], dict) else j["kopf"].model_dump()
        assert (kopf["wp_jaz"], kopf["wp_jaz_grund"]) == (None, GRUND_KEINE_WAERMEMESSUNG), kopf["wp_jaz_grund"]


def test_wp_strom_null_ohne_waerme_je_geraet():
    """Gegenfall je Gerät (`kennzahlen_aus_mengen`, die eine Rechenstelle für Hub, Tabelle und Monat): Strom gemessen 0,
    Wärme nicht erfasst ⇒ „kein Wärmemengenzähler zugeordnet"; beide gemessen 0 ⇒ „kein Heizbetrieb …"; ohne Marke
    bleibt Stufe 1."""
    from backend.core.berechnungen.waermepumpe_kennzahl import (
        GRUND_KEIN_HEIZBETRIEB, GRUND_KEIN_STROM, GRUND_KEINE_WAERMEMESSUNG,
    )
    from backend.services.waermepumpe_kennzahlen_je_geraet import GeraetMengen, kennzahlen_aus_mengen

    def _g(**kw):
        return kennzahlen_aus_mengen(GeraetMengen(inv_id=1, name="WP", **kw)).gesamt.grund

    assert _g(strom_gemessen=True) == GRUND_KEINE_WAERMEMESSUNG
    assert _g(strom_gemessen=True, waerme_gemessen=True) == GRUND_KEIN_HEIZBETRIEB
    assert _g() == GRUND_KEIN_STROM
    assert _g(waerme_gemessen=True) == GRUND_KEIN_STROM


async def test_halteprobe_wp_strom_flach_bei_waerme():
    """WP-Strom gemessen 0 bei gemessener Wärme: die 0 ist erfasst (F-5, Bauplan §8a) und wird gezeigt — eine Ersparnis
    entsteht nicht (die eine Zeilenregel `wp_ersparnis_zeile`: Strom > 0 und Wärme > 0).

    ⚑ **Halteprobe, kein Soll:** für Strom 0 bei Wärme > 0 (physikalisch eine fehlerhafte Messung) gibt es keine
    Darstellungsregel — §8a regelt nur Strom 0 UND Wärme 0. Bis E4d stand hier `wp_strom_kwh is None` (vor N-609
    entstand über den damaligen Aggregat-Zweig zusätzlich eine Phantom-Ersparnis von 8,64 / 86,40 €). Offen im
    Bericht E4d; der Grund der Arbeitszahl bleibt Stufe 1 („kein Stromverbrauch erfasst")."""
    zusatz = _zusatz(WP=("waermepumpe", None, {"stromverbrauch_kwh": _null, "waerme_kwh": lambda t: 0.9}))
    async with _Lauf("F06", zusatz) as (db, aid, _ids):
        for monat in (mx.JULI, mx.JUNI):
            d = await _monat(db, aid, monat)
            assert d["wp_strom_kwh"] == 0.0, (monat, d["wp_strom_kwh"])
            assert d["wp_ersparnis_euro"] is None, (monat, d["wp_ersparnis_euro"])


async def test_halteprobe_string_flach_neben_anlagenzaehler():
    """Ein String gemessen 0 neben dem Anlagenzähler: *Cockpit → Monat* ist seit Nachtrag N5/N6 (Entscheid H-N5-3 = Weg (B),
    27.11.2026) die Summe der Tage — am Tag nimmt der String mit seiner gemessenen 0 dem Anlagenzähler den Rest (West 6 +
    Balkon 3 je Tag ⇒ 27, Quelle «Tageswerte»); den Fall nennt der Daten-Checker (``messpunkt_zaehler_mehr_als_strings``, auch im
    laufenden Monat). Bis N5: 63 aus der HA-Monatsstatistik (Monatsregel N-585) — eine zweite Zahl neben den Tagen."""
    async with _Lauf("F02", _zusatz(), {"sensor.pv_sued": (_null, None)}) as (db, aid, _ids):
        d = await _monat(db, aid, mx.JULI)
        assert _r(d["pv_erzeugung_kwh"]) == 27.0, d["pv_erzeugung_kwh"]
        assert d["feld_quellen"]["pv_erzeugung_kwh"]["quelle"] == "tagesebene"


async def test_halteprobe_string_flach_tage_tragen_nicht():
    """Der Weg, auf dem die Tage den Monat nicht tragen (Tagesspur beginnt nach dem Ersten, Entscheid H-N5-1): seit N-881
    (17.12.2026, Grundregel Quellentreue) ist die gemessene 0 eines Strings auch hier ein Wert — PV 27 wie auf dem Weg mit
    Tagen (bis dahin 63: Halteprobe der Monatsregel N-585, der stehende String bekam den Rest des Anlagenzählers). In
    derselben Welt: ein Sonstiges-Verbraucher mit flachem Zähler trägt im HA-Sammler 0 (bis dahin fiel der Typ heraus);
    Gegenprobe: das Ladepreis-Feld des Speichers (kein Zählerfeld, der HA-Wert wäre die Preis-Spreizung) kommt mit 0 nicht
    als Wert (bis dahin galt jede 0 eines Speicherfelds)."""
    import backend.api.routes.aktueller_monat as am

    akku = _zusatz()["Akku"]
    zusatz = _zusatz(Sonstig=("sonstiges", {"kategorie": "verbraucher"}, {"verbrauch_sonstig_kwh": _null}),
                     Akku=(akku[0], akku[1], {**akku[2], "speicher_ladepreis_cent": _null}))
    async with _Lauf("F02", zusatz, {"sensor.pv_sued": (_null, None)}, tage=mx.TAGE_JUNI + mx.TAGE_JULI[1:]) as (db, aid, ids):
        d = await _monat(db, aid, mx.JULI)
        assert _r(d["pv_erzeugung_kwh"]) == 27.0, d["pv_erzeugung_kwh"]
        a = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        ha = await am._collect_ha_statistics_data(a, mx.JAHR, mx.JULI)
        assert ha[f"inv_{ids['Sonstig']}_verbrauch_sonstig_kwh"][0] == 0.0
        assert f"inv_{ids['Akku']}_speicher_ladepreis_cent" not in ha


# ── Standalone: Tagesebene aus Zählerständen, kein HA ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("fall,soll", [
    ("netzbezug-0", {"netz": 0.0, "autarkie": 100.0, "ergebnis": 14.94}),
    ("nicht-zugeordnet", {"netz": None, "gv": None, "autarkie": None}),
    ("zugeordnet-ohne-staende", {"netz": None, "gv": None, "autarkie": None}),
])
async def test_standalone_tagesebene(fall, soll):
    form = mx.FORMEN["F06"]
    echte = mx._reihen

    def reihen(f):
        r = dict(echte(f))
        if fall == "netzbezug-0":
            r["sensor.netz"] = (_null, r["sensor.netz"][1], r["sensor.netz"][2])
        else:
            r.pop("sensor.netz")
        return r

    verz = tempfile.mkdtemp(prefix="eedc-n585-sa-")
    try:
        engine, db = await mx._neue_db(f"{verz}/sa.db")
        try:
            aid, ids = await mx.seed_anlage(db, form)
            if fall == "nicht-zugeordnet":
                a = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
                m = dict(a.sensor_mapping)
                m["basis"] = {k: v for k, v in m["basis"].items() if k != "netzbezug"}
                a.sensor_mapping = m
                flag_modified(a, "sensor_mapping")
                await db.commit()
            with patch.object(mx, "_reihen", reihen):
                await mx.seed_snapshots(db, form, aid, ids)
            with mx._umgebung(mx._ha_aus()):
                await mx.aggregiere_tage(db, form, aid, mx.TAGE_JULI)
                b = _bilanz(await _monat(db, aid, mx.JULI))
            assert {k: b[k] for k in soll} == soll, (fall, b)
            if soll["netz"] is None:
                assert "netzbezug_kwh" in b["gruende"], (fall, b)
            else:
                assert "Stromrechnung" not in b["fehlend"] and "netzbezug_kwh" not in b["gruende"], (fall, b)
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)
