"""«Ein Sensor je Feld», Nachtrag N11 — die Funde der Nachmessung N10 (Auftrag Master 29.11.2026).

* **Fund 1 — Monat des Beginns = Summe der Tage auch für «Heim: Netz» (Regel 2).** Beginnt im Monat die Quelle eines
  Regel-Felds (bestätigter Beginn), deckt die E-Mob-Gruppe den Monat aus den Tagen (``kanal/geraete_leser._monat_aus_tagen``).
  *Cockpit → Monat* nimmt dann je Gerät genau die Felder dieser Tage — ein Feld, das an keinem Tag des Monats in der Auswahl
  stand (vor dem Beginn bzw. am Tag des Beginns, Regel 2 tagesgenau), steht im Monat nicht mit seinem HA-Monatswert neben ihnen.
  Die Monatsregel N-555 («die Zahl je Auto hat im Monat Vorrang», «Heim: Netz» vor «Heim: gesamt») bleibt, wie sie ist;
  sie sieht nur die Felder der Tage. Hat das neue «Heim: Netz» im Monat gezählte Tage, kommen die Tage davor in die Aufteilung
  des Autos (``geraete_leser._netz_ab_dem_beginn``, Entscheid Master H-N11-1); ein Abschluss und der Vorschlag je Feld bleiben.
* **Fund 2 — Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen»:** die Sperre am Tag des Ladezähler-Beginns entfällt;
  es sperrt nur die allgemeine Regel (``verwerfen_vor_zeitpunkt._ha_bestandstage``), dort, wo ein Neuaufbau den Wert wieder aus
  Home Assistant schriebe. Nach Werkbank und Neuaufbau bleiben die verworfenen Tage «—».
* **Fund 4 — A1** (``kanal/lesen._abgeleitet_beginn_sql``): der abgeleitete PV-Anteil beginnt mit dem Ladezähler (Anfangsstand 0)
  — sichtbar in *Cockpit → Monat* im Monat des Beginns: die Aufteilung PV/Netz der Ladung.
* **Regel 6 (Leistungspfad):** an einem Tag, an dem die Leistungsreihe der Wallbox Werte hat, steht nur die Wallbox; die
  E-Auto-Kurve erscheint nur, wo die Wallbox an dem Tag keine Werte hat — entschieden an den Daten der Reihe, nicht am Beginn
  ihres eedc-Kanals.

Die Raten der Geräte sind verschieden (E-Auto 1,5 · «Heim: Netz» 0,9 · Wallbox 1,32 kWh/h), damit keine Probe blind ist. Die
Datei liest keine Wanduhr (stehende Uhr). Schwesterdateien: test_ein_sensor_je_feld_n10.py (Welt, Sicht), test_ein_sensor_je_feld_n9.py.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta

import pytest

import backend.tests.test_ein_sensor_je_feld_n10 as T
import backend.tests.test_ein_sensor_je_feld_n9 as N9
import backend.tests.welt_stundenlauf as P
from backend.tests.test_ein_sensor_je_feld_n9 import dbs  # noqa: F401
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

#: Der Monat des Beginns mit einem vollen Tag danach (T1 02.11. 04:00, Läufe bis 04.11. 00:00).
NOV_FOLGETAG = T.Zeit(datetime(2026, 11, 2, 4), datetime(2026, 11, 2, 10, 20), datetime(2026, 11, 4, 0),
                      (date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 3)))
#: T1 im Oktober (31.10. 04:00), Oktober ohne Abschluss der E-Mobilität (der Abschluss der Welt trägt nur Netz und Einspeisung).
OKT_TAGE = T.Zeit(T.OKT.t1, T.OKT.wechsel, T.OKT.ende,
                  (date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1)))
WB_NETZ = T.FeldA("inv:2:ladung_netz_kwh", 0.9, 0.7)

#: Fall → (Zeit, Felder der Welt, Feld A, Lage, Tages-Schlüssel, Monat, Soll Σ Tage = Cockpit → Monat ``emob_ladung_kwh``).
FAELLE = {
    "nov_v": (T.NOV, T.EAUTO_GESAMT, T.NETZ, "V", ("eauto_5",), "2026-11", 72.0),
    "nov_s": (T.NOV, T.EAUTO_GESAMT, T.NETZ, "S", ("eauto_5",), "2026-11", 72.0),
    "nov_folgetag": (NOV_FOLGETAG, T.EAUTO_GESAMT, T.NETZ, "V", ("eauto_5",), "2026-11", 93.6),
    "nov2_v": (T.NOV2, T.EAUTO_GESAMT, T.NETZ, "V", ("eauto_5",), "2026-11", 57.6),
    "okt_v": (OKT_TAGE, T.EAUTO_GESAMT, T.NETZ, "V", ("eauto_5",), "2026-10", 108.0),
    "okt_l": (OKT_TAGE, T.EAUTO_GESAMT, T.NETZ, "L", ("eauto_5",), "2026-10", 108.0),
    "netz_neben_fahrverbrauch": (T.NOV, {"inv:5:verbrauch_kwh": 1.5}, T.NETZ, "V", ("eauto_5",), "2026-11", 72.0),
    "netz_neben_fahrverbrauch_folgetag": (NOV_FOLGETAG, {"inv:5:verbrauch_kwh": 1.5}, T.NETZ, "V", ("eauto_5",), "2026-11",
                                          93.6),
    "wb_netz_neben_wb_gesamt": (T.NOV, {"inv:2:ladung_kwh": 1.32}, WB_NETZ, "V", ("wallbox_2",), "2026-11", 63.36),
    "eauto_unter_zaehlender_wallbox": (T.NOV, {**T.EAUTO_GESAMT, "inv:2:ladung_kwh": 1.32}, T.NETZ, "V",
                                       ("eauto_5", "wallbox_2"), "2026-11", 63.36),
    # Kontrollen, die schon stimmen: die frühere Quelle bleibt (B), A von Anfang an (M).
    "nov_b": (T.NOV, T.EAUTO_GESAMT, T.NETZ, "B", ("eauto_5",), "2026-11", 37.6),
    "nov_m": (T.NOV, T.EAUTO_GESAMT, T.NETZ, "M", ("eauto_5",), "2026-11", 43.2),
}


#: Fälle, in denen *Cockpit → Monat* nicht die Σ der Tage zeigt — mit Grund (Entscheid Master H-N11-1):
#: ``"ha"`` = der Kalendermonat aus der HA-Attrappe für «Ladung gesamt» des Autos.
COCKPIT_ANDERS = {
    # Die vom Monat gewählte Quelle (die Zahl je Auto, «Ladung gesamt») deckt den Monat ganz: N-555 gilt — der
    # Monat folgt der Zahl je Auto (72,0), die Tage zeigen die zählende Wallbox (63,36).
    "eauto_unter_zaehlender_wallbox": 72.0,
    # Oktober: «Heim: Netz» hat im Oktober keinen gezählten Tag (Beginn 31.10. 04:00), der Monat nimmt «Ladung gesamt» des
    # Kalendermonats (HA). Die Stunde 31.10. 23–24 Uhr gehört zum Tag 01.11. (Tagesfenster des Bestands), zählt aber im
    # Kalendermonat — kein Gegenstand von N10/N11.
    "okt_v": "ha",
    "okt_l": "ha",
    # Entscheid Master H-N11-2: die Schätzung zählt im Monat nur, wenn kein Heimlade-Feld einen Wert hat; die Tage vor dem
    # Beginn von «Heim: Netz» zeigen sie weiter (N-555 Regel 1 unverändert) — der Monat ist «Heim: Netz» allein.
    "netz_neben_fahrverbrauch_folgetag": 21.6,
}


class _AlleTage:
    """Sprengsatz H-N11-2: jeder Tag mit abgeleitetem Anteil gilt als Tag mit Ladefeld (Stand vor N11)."""

    def __and__(self, _andere):
        return {True}
#: Sprengsatz je Fall (Fund 1 nach H-N11-1): die Wahl für den ganzen Monat ohne die Tage vor dem Beginn von «Heim: Netz».
#: Seit Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-b) zählt der Tag des Beginns (02.11. bzw. 01.11.) im Sprengsatz als
#: Tag ohne Aufteilung mit: «Ladung gesamt» 36,0 ohne seinen abgeleiteten PV-Teil 18,4 = +17,6 (vorher 38,4 bzw. 21,6).
SPRENG_GANZER_MONAT = {"nov_folgetag": 56.0, "nov2_v": 39.2}


async def _monat_und_tage(w, zeit, keys, mon) -> tuple:
    s = await T.sicht(w, zeit)
    tage = T._tage_der(s, keys)
    summe = round(sum(sum(x or 0 for x in z) for d, z in tage.items() if d.startswith(mon)), 2)
    return summe, s["cockpit"][mon].get("emob_ladung_kwh"), tage


@pytest.mark.parametrize("fall", list(FAELLE))
async def test_fund1_monat_des_beginns_ist_die_summe_der_tage(dbs, monkeypatch, stehende_uhr, fall):  # noqa: F811
    """*Cockpit → Monat* ``emob_ladung_kwh`` im Monat des Beginns = Σ der Tage (Energieprofil → Tage) — für «Heim: Netz» neben
    «Ladung gesamt», neben dem Fahrverbrauch, an der Wallbox und unter einer zählenden Wallbox; laufender und abgeschlossener Monat,
    Lagen V/S/L; B und M als Kontrolle. Sprengsatz (Fall ``nov_v``): ohne die Felder der Tage (``_ohne_felder_vor_beginn`` wirkt
    nicht) ⇒ der Monat nimmt «Heim: Netz» allein (18,0). **Entscheid Master H-N11-1:** beginnt die Quelle, die der Monat nach
    N-555 wählt («Heim: Netz»), erst im Monat und hat sie dort gezählte Tage, ist der Monat die Σ der Tage
    (``geraete_leser._netz_ab_dem_beginn``); Sprengsatz (``nov_folgetag``, ``nov2_v``): ohne sie die Wahl für den ganzen Monat
    (56,0 bzw. 39,2; bis Etappe 1 «HA-Parität», Lauf 6: 38,4 bzw. 21,6). Deckt die gewählte Quelle den Monat, gilt N-555 unverändert (``COCKPIT_ANDERS``)."""
    import backend.services.kanal.geraete_leser as GL

    zeit, grund, a, lage, keys, mon, soll = FAELLE[fall]
    with monkeypatch.context() as m:
        w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
        summe, cockpit, tage = await _monat_und_tage(w, zeit, keys, mon)
        anders = COCKPIT_ANDERS.get(fall, soll)
        if anders == "ha":
            j, mo = map(int, mon.split("-"))
            anders = w.ha_summe(T._eid("inv:5:ladung_kwh"), datetime(j, mo, 1), datetime(j + mo // 12, mo % 12 + 1, 1))
    spreng = None
    if fall == "nov_v":
        import backend.api.routes.aktueller_monat.quellen_leser as QL

        with monkeypatch.context() as m:
            m.setattr(QL, "_ohne_felder_vor_beginn", lambda *a, **k: None)
            w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
            spreng = (await _monat_und_tage(w, zeit, keys, mon))[1]
    if fall == "netz_neben_fahrverbrauch_folgetag":
        with monkeypatch.context() as m:
            m.setattr(GL, "_LADEFELDER", _AlleTage())
            w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
            spreng = (await _monat_und_tage(w, zeit, keys, mon))[1]
    if fall in SPRENG_GANZER_MONAT:
        async def _ohne(_db, _stamm, _fenster, _zeilen, pv, ladung, _je_inv, _gesamt_tage):
            return pv, ladung

        with monkeypatch.context() as m:
            m.setattr(GL, "_netz_ab_dem_beginn", _ohne)
            w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
            spreng = (await _monat_und_tage(w, zeit, keys, mon))[1]
    T._protokoll({"probe": "n11_fund1", "fall": fall, "tage": tage, "summe": summe, "cockpit": cockpit, "soll_cockpit": anders,
                  "sprengsatz": spreng})
    print(f"N11 Fund 1 ({fall}): Tage {tage} · Σ {summe} · Cockpit {cockpit} (Soll {anders}) · Sprengsatz {spreng}")
    assert summe == soll and round(cockpit or 0, 2) == round(anders, 2), (summe, cockpit, soll, anders)
    if fall == "nov_v":
        assert spreng == 18.0, spreng
    if fall in SPRENG_GANZER_MONAT:
        assert round(spreng or 0, 2) == SPRENG_GANZER_MONAT[fall], spreng
    if fall == "netz_neben_fahrverbrauch_folgetag":        # Lauf 6 (H-b): +17,6 aus dem 02.11. wie oben (vorher 38,4)
        assert round(spreng or 0, 2) == 56.0, spreng


async def _abschluss_november(w, werte: dict) -> None:
    """Ein gespeicherter Abschluss des Novembers mit den Feldern ``werte`` des E-Autos (Weg wie der Client)."""
    from fastapi import BackgroundTasks

    from backend.api.routes.monatsabschluss.wizard import FeldWert, InvestitionWerte, MonatsabschlussInput, save_monatsabschluss

    P.frisch(w)
    invs = [InvestitionWerte(investition_id=5, felder=[FeldWert(feld=f, wert=v) for f, v in werte.items()])]
    await save_monatsabschluss(w.a.id, 2026, 11, MonatsabschlussInput(investitionen=invs), BackgroundTasks(), w.db)
    await w.db.commit()
    P.frisch(w)


@pytest.mark.parametrize("abschluss", ["gespeichert", "ohne"])
async def test_fund1_monat_mit_abschluss_bleibt(dbs, monkeypatch, stehende_uhr, abschluss):  # noqa: F811
    """Ein gespeicherter Abschluss hat absoluten Vorrang: im Monat des Beginns (Fall ``nov_folgetag``) zeigt *Cockpit → Monat*
    den gespeicherten Wert (50,0 «Ladung gesamt»), nicht die Σ der Tage (93,6). Kontrolle ohne Abschluss: 93,6."""
    zeit, grund, a, lage, keys, mon, soll = FAELLE["nov_folgetag"]
    with monkeypatch.context() as m:
        w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
        if abschluss == "gespeichert":
            await _abschluss_november(w, {"ladung_kwh": 50.0})
        summe, cockpit, _tage = await _monat_und_tage(w, zeit, keys, mon)
    print(f"N11 Abschluss ({abschluss}): Σ {summe} · Cockpit {cockpit}")
    assert summe == soll
    assert cockpit == (50.0 if abschluss == "gespeichert" else soll), cockpit


async def test_fund1_vorschlag_im_abschluss_bleibt_teilmonat(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Der Vorschlag je Feld im Monatsabschluss bleibt, wie er ist: «Heim: Netz» trägt im Monat des Beginns nur seine Werte ab
    T1 (HA-Attrappe 02.11. 04:00 bis zur Uhr), mit der Warnung «teilmonat» — er rechnet die Tage davor nicht dazu (Σ Tage
    93,6 gilt nur für die Sicht)."""
    from backend.api.routes.monatsabschluss.views import SATZ_TEILMONAT, get_monatsabschluss

    zeit, grund, a, lage, keys, mon, soll = FAELLE["nov_folgetag"]
    with monkeypatch.context() as m:
        w = await T.welt(await dbs.neu(), m, zeit, grund, a, lage)
        P.frisch(w)
        r = await get_monatsabschluss(w.a.id, 2026, 11, w.db)
        await w.db.rollback()
        ha = w.ha_summe(T._eid(a.key, "_neu"), datetime(2026, 11, 1), datetime(2026, 12, 1))
    feld = next(f for i in r.investitionen if i.id == 5 for f in i.felder if f.feld == "ladung_netz_kwh")
    werte = [(v.quelle, v.wert, v.beschreibung) for v in feld.vorschlaege]
    warn = [(x.typ, x.meldung) for x in feld.warnungen]
    print(f"N11 Vorschlag «Heim: Netz»: {werte} · Warnungen {warn} · HA ab T1 {ha}")
    assert werte and all(round(v, 2) == round(ha, 2) for _q, v, _b in werte), (werte, ha)
    assert round(ha, 2) != soll
    assert any(t == "teilmonat" and m == SATZ_TEILMONAT.format(ab="02.11.") for t, m in warn), warn


# ── Fund 2: die Werkbank verwirft vor dem Beginn des Ladezählers wieder ──────────────────────────────────────────────────

WERKBANK = {
    #: (Felder der Welt, Zeitpunkt) → Soll nach Werkbank und Neuaufbau je Tag (eauto_5, wallbox_2) — gemessen in der
    #: Nachmessung mit abgeschalteter Sperre (``scratchpad/nm10/c2.jsonl``).
    ("wb_mit_heim_pv_netz", "2026-10-30T10:00"): ({"inv:2:ladung_pv_kwh": 0.5, "inv:2:ladung_netz_kwh": 0.82},
                                                 {"2026-10-29": (None, None), "2026-10-30": (None, 15.4),
                                                  "2026-10-31": (None, 30.8), "2026-11-01": (None, 31.68)}, 35),
    ("wb_mit_heim_pv_netz", "2026-10-31T04:00"): ({"inv:2:ladung_pv_kwh": 0.5, "inv:2:ladung_netz_kwh": 0.82},
                                                 {"2026-10-29": (None, None), "2026-10-30": (None, None),
                                                  "2026-10-31": (None, 25.08), "2026-11-01": (None, 31.68)}, 53),
    ("wb_mit_eauto", "2026-10-31T04:00"): (T.EAUTO_GESAMT,
                                          {"2026-10-29": (None, None), "2026-10-30": (None, None),
                                           "2026-10-31": (7.5, 25.08), "2026-11-01": (None, 31.68)}, 53),
}


@pytest.mark.parametrize("welt,zeitpunkt", list(WERKBANK))
async def test_fund2_werkbank_verwirft_vor_dem_beginn_des_ladezaehlers(dbs, monkeypatch, stehende_uhr, welt, zeitpunkt):  # noqa: F811
    """Lage B (A → B «bleiben», B ab 31.10. 04:00): die Werkbank führt aus (35 bzw. 53 Kanalzeilen); nach Werkbank **und** dem
    Neuaufbau der Tage 28.–31.10. (``aggregate_day``) bleiben die verworfenen Tage «—» — kein Wert kommt aus Home Assistant
    zurück, der Grund einer Sperre trifft nicht zu. Sprengsatz: die allgemeine Sperre nennt einen Tag ⇒ die Werkbank lehnt ab."""
    import backend.services.verwerfen_vor_zeitpunkt as V

    grund, soll, zeilen = WERKBANK[(welt, zeitpunkt)]
    keys = ("eauto_5", "wallbox_2")
    with monkeypatch.context() as m:
        w = await T.welt(await dbs.neu(), m, T.OKT, grund, T.WALLBOX, "B")
        r = await N9._werkbank(w, "verwerfen_vor_zeitpunkt", {"kanal": T.WALLBOX.key, "zeitpunkt": zeitpunkt})
        P.UHR.stelle(T.OKT.jetzt)
        for d in OKT_TAGE.tage[:4]:
            await P.aggregiere(w, T.OKT.jetzt, d)
        P.UHR.stelle(T.OKT.jetzt)
        nach = T._tage_der(await T.sicht(w, OKT_TAGE), keys)
    with monkeypatch.context() as m:
        async def _ein_tag(*_a, **_k):
            return (date(2026, 10, 28),)
        m.setattr(V, "_ha_bestandstage", _ein_tag)
        w = await T.welt(await dbs.neu(), m, T.OKT, grund, T.WALLBOX, "B")
        spreng = await N9._werkbank(w, "verwerfen_vor_zeitpunkt", {"kanal": T.WALLBOX.key, "zeitpunkt": zeitpunkt})
    T._protokoll({"probe": "n11_fund2", "welt": welt, "t": zeitpunkt, "r": str(r)[:300], "nach": nach, "sprengsatz": str(spreng)[:200]})
    print(f"N11 Fund 2 ({welt}, {zeitpunkt}): {str(r)[:200]} · nach {nach} · Sprengsatz {str(spreng)[:120]}")
    assert "fehler" not in r, r
    assert r.get("kanalzeilen_geloescht") == zeilen, r
    assert {d: nach[d] for d in soll} == soll, nach
    assert "nicht möglich" in str(spreng.get("fehler")), spreng


# ── Fund 4: A1 — der abgeleitete PV-Anteil beginnt mit dem Ladezähler ───────────────────────────────────────────────────

async def test_fund4_pv_anteil_im_monat_des_beginns_des_ladezaehlers(dbs, monkeypatch, stehende_uhr):  # noqa: F811
    """Wallbox-Ladezähler ab 31.10. 04:00 (Lage V, keine eigene PV/Netz-Messung): *Cockpit → Monat* Oktober teilt die Ladung
    (26,4 = 20 × 1,32) nach dem abgeleiteten PV-Anteil, dessen erste Zeile ein Anfang wie die erste Zeile einer HA-Statistik ist
    (A1) — PV = die Summe des abgeleiteten Kanals im Oktober (seine letzte Zeile, Anfangsstand 0), Netz = Ladung − PV. Sprengsatz:
    A1 abgeschaltet ⇒ Oktober ohne PV-Anteil (die ganze Ladung als Netz)."""
    import backend.services.kanal.lesen as L
    from sqlalchemy import text

    async def _lauf(m):
        w = await T.welt(await dbs.neu(), m, T.OKT, {}, T.WALLBOX, "V")
        ck = (await T.sicht(w, T.OKT))["cockpit"]["2026-10"]
        pv_kanal = (await w.db.execute(text(
            "select s.sum from kanal_statistik s join kanal k on k.id = s.kanal_id where k.key = 'abgeleitet:inv:2:ladung_pv_kwh' "
            "and s.start_ts < :t order by s.start_ts desc limit 1"), {"t": P.ep(datetime(2026, 11, 1))})).scalar()
        await w.db.rollback()
        return ck, pv_kanal
    with monkeypatch.context() as m:
        ck, pv_kanal = await _lauf(m)
    with monkeypatch.context() as m:
        teile = [L._abgeleitet_beginn_sql(k, t) for k, t in (("p.kid", "n.start_ts"), ("r.kid", "s.start_ts"), ("w.kid", "s.start_ts"))]
        for name, wert in list(vars(L).items()):
            if isinstance(wert, str) and any(x in wert for x in teile):
                for x in teile:
                    wert = wert.replace(x, "(SELECT 0)")
                m.setattr(L, name, wert)
        spreng, _ = await _lauf(m)
    T._protokoll({"probe": "n11_fund4", "cockpit": ck, "pv_kanal": pv_kanal, "sprengsatz": spreng})
    print(f"N11 Fund 4: Cockpit Oktober {ck} · Kanal PV {pv_kanal} · Sprengsatz {spreng}")
    assert ck.get("emob_ladung_kwh") == 26.4, ck
    assert pv_kanal and ck.get("emob_ladung_pv_kwh") == round(pv_kanal, 2), (ck, pv_kanal)
    assert round(ck["emob_ladung_pv_kwh"] + ck["emob_ladung_netz_kwh"], 2) == 26.4, ck
    assert spreng.get("emob_ladung_pv_kwh") is None and spreng.get("emob_ladung_netz_kwh") == 26.4, spreng


# ── Regel 6: die Daten der Leistungsreihe entscheiden ──────────────────────────────────────────────────────────────────

async def _r6_welt(db, monkeypatch, *, wb_verlauf_am_30: bool, auto_verlauf_am_30: bool = True):
    """Wallbox und E-Auto mit je eigenem Leistungssensor (1 000 W um 10 und 11 Uhr); der Leistungs-Kanal der Wallbox in eedc
    beginnt am 31.10. 00:00. ``wb_verlauf_am_30``: der Sensor der Wallbox hat am 30.10. schon Verlauf in Home Assistant;
    ``auto_verlauf_am_30`` ebenso für das E-Auto (N12)."""
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.models.kanal import ART_MEAN, FAMILIE_SPIEGEL, Kanal, KanalNachfuellung, KanalQuelle, KanalStatistik
    from backend.services import live_tagesverlauf_service as ltv
    from backend.services import strompreis_markt_service as sms
    from backend.services.ha_state_service import get_ha_state_service

    beginn = datetime(2026, 10, 31)

    async def keine_preise(land, tag):
        return {}

    async def history(ids, start, end):
        out = {}
        for eid in ids:
            if eid == "sensor.wb_w" and start < beginn and not wb_verlauf_am_30:
                out[eid] = []
            elif eid == "sensor.auto_w" and start < beginn and not auto_verlauf_am_30:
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
    monkeypatch.setattr(ltv, "datetime", P._FDT)       # die Uhr des Leistungspfads steht (der Tag aus ``tage_zurueck``)
    return a, wb, auto


async def _r6_kurven(a, db) -> dict:
    from backend.services import live_tagesverlauf_service as ltv

    out = {}
    for zurueck, tag in ((3, "2026-10-30"), (2, "2026-10-31")):
        erg = await ltv.get_tagesverlauf(a, db, tage_zurueck=zurueck)
        keys = sorted(s["key"] for s in erg["serien"] if s["key"].startswith(("wallbox_", "eauto_")))
        out[tag] = {k: [p["werte"].get(k) for p in erg["punkte"] if p["werte"].get(k)] for k in keys}
    return out


@pytest.mark.parametrize("wb_verlauf_am_30", [True, False], ids=["wallbox_mit_verlauf", "wallbox_ohne_verlauf"])
async def test_regel6_die_daten_der_leistungsreihe_entscheiden(db, monkeypatch, stehende_uhr, wb_verlauf_am_30):  # noqa: F811
    """*Live → Tagesverlauf* (HA-Weg): hat die Leistungsreihe der Wallbox am 30.10. Werte, steht nur sie da (wie vor N10, auch
    wenn ihr eedc-Kanal erst am 31.10. beginnt — Hinweis der Nachmessung: sonst zwei Kurven derselben Ladung); hat sie keine,
    steht die Kurve des E-Autos da. Am 31.10. nur die Wallbox. Sprengsatz: die Regel ohne die Daten (jede Wallbox-Serie
    verdrängt, wie vor N10) ⇒ ohne Verlauf der Wallbox fehlt am 30.10. das E-Auto."""
    import backend.services.live_sensor_config as LSC

    a, wb, auto = await _r6_welt(db, monkeypatch, wb_verlauf_am_30=wb_verlauf_am_30)
    ist = await _r6_kurven(a, db)
    with monkeypatch.context() as m:
        m.setattr(LSC, "wallbox_hat_werte", lambda *_a, **_k: True)
        spreng = await _r6_kurven(a, db)
    T._protokoll({"probe": "n11_regel6", "wb_verlauf_am_30": wb_verlauf_am_30, "ist": ist, "sprengsatz": spreng})
    print(f"N11 Regel 6 (Verlauf der Wallbox am 30.10.: {wb_verlauf_am_30}): {json.dumps(ist)} · Sprengsatz {json.dumps(spreng)}")
    w, e = f"wallbox_{wb.id}", f"eauto_{auto.id}"
    if wb_verlauf_am_30:
        assert ist["2026-10-30"] == {w: [-1.0, -1.0]}, ist
    else:
        assert ist["2026-10-30"].get(e) == [-1.0, -1.0] and not ist["2026-10-30"].get(w), ist
        assert e not in spreng["2026-10-30"], spreng
    assert ist["2026-10-31"] == {w: [-1.0, -1.0]}, ist


# ── N12: Basis-Serien im LTS-Weg (Fund A der Nachmessung N11) und keine leere Auto-Serie (H25) ────────────────────────────

#: Stunden-Leistungen der LTS-Welt (W): PV nur über «PV Gesamt» 4 kW 8–17 Uhr, Netzbezug 0,5 kW nachts, Einspeisung 1,5 kW tags,
#: Ladung 7 kW um 10 und 11 Uhr — Soll je Tag wie in 4.3.2: Peak PV 4,0 · Netzbezug 0,5 · Einspeisung 1,5 · PV Gesamt 40,0 kWh.
_N12_PLAN = {"sensor.pv_w": {h: 4000.0 for h in range(8, 18)},
             "sensor.bezug_w": {h: 500.0 for h in list(range(0, 8)) + list(range(18, 24))},
             "sensor.einsp_w": {h: 1500.0 for h in range(8, 18)}}
_N12_LADUNG = {10: 7000.0, 11: 7000.0}


async def _n12_lts_welt(db, monkeypatch, wb_tage: set, auto_tage: set, tage: list):
    """Anlage mit «PV Gesamt», Netzbezug/Einspeisung, Wallbox und E-Auto mit je eigenem Leistungssensor; die Langzeitstatistik
    (HA-Attrappe als Singleton) trägt die Basis an allen ``tage``, die Ladung der Wallbox an ``wb_tage``, die des Autos an
    ``auto_tage``."""
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.services import strompreis_markt_service as sms
    import backend.services.ha_statistics_service as HSS
    from backend.tests import ha_lts_helfer as H

    async def keine_preise(land, tag):
        return {}

    monkeypatch.setattr(sms, "get_strompreis_stunden", keine_preise)
    a = Anlage(anlagenname="N12", leistung_kwp=10.0, sensor_mapping={})
    db.add(a)
    await db.flush()
    wb = Investition(anlage_id=a.id, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2024, 1, 1))
    auto = Investition(anlage_id=a.id, typ="e-auto", bezeichnung="Auto", anschaffungsdatum=date(2024, 1, 1))
    db.add_all([wb, auto])
    await db.flush()
    a.sensor_mapping = {"basis": {"live": {"pv_gesamt_w": "sensor.pv_w", "netzbezug_w": "sensor.bezug_w",
                                           "einspeisung_w": "sensor.einsp_w"}},
                        "investitionen": {str(wb.id): {"live": {"leistung_w": "sensor.wb_w"}},
                                          str(auto.id): {"live": {"leistung_w": "sensor.auto_w"}}}}
    await db.commit()
    svc = H.mach_service(thread_sicher=True)
    ids = {eid: H.sensor(svc, eid, "W", has_sum=False, has_mean=True)
           for eid in (*_N12_PLAN, "sensor.wb_w", "sensor.auto_w")}
    for tag in tage:
        plan = dict(_N12_PLAN)
        plan["sensor.wb_w"] = _N12_LADUNG if tag in wb_tage else {}
        plan["sensor.auto_w"] = _N12_LADUNG if tag in auto_tage else {}
        for eid, werte in plan.items():
            for h, w in werte.items():
                H.zeile(svc, ids[eid], datetime.combine(tag, datetime.min.time()) + timedelta(hours=h), mean=w)
    monkeypatch.setattr(HSS, "_ha_statistics_service", svc)
    return a, wb, auto


async def _n12_tag(db, a, tag) -> dict:
    from sqlalchemy import select
    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ

    tz = (await db.execute(select(TZ).where(TZ.anlage_id == a.id, TZ.datum == tag))).scalars().first()
    if tz is None:
        return {}
    return {"peak_pv_kw": tz.peak_pv_kw, "peak_netzbezug_kw": tz.peak_netzbezug_kw,
            "peak_einspeisung_kw": tz.peak_einspeisung_kw, "komponenten_kwh": tz.komponenten_kwh}


async def test_n12_fund_a_tag_neu_aggregieren_ueber_lts_behaelt_pv_gesamt_und_netz(db, monkeypatch):
    """Fund A, Ein-Tages-Abruf: *Tag neu aggregieren* über die Langzeitstatistik (``_reparatur_aggregat``, Quelle ``lts``) mit
    «PV Gesamt» + Netz + Wallbox mit Werten + E-Auto. Die Wallbox verdrängt das Auto; «PV Gesamt» und Netz bleiben — Soll wie
    4.3.2: Peak PV 4,0 · Netzbezug 0,5 · Einspeisung 1,5 · ``komponenten_kwh.pv_gesamt`` 40,0. Sprengsatz (Bericht N12): die
    Vereinigung der Serien nach der Regel neu gebaut wie in N11 ⇒ Peak PV 0,5, Netz-Spitzen leer, ``pv_gesamt`` fehlt."""
    from backend.services.repair_orchestrator import _reparatur_aggregat

    tag = date(2026, 6, 20)
    a, wb, auto = await _n12_lts_welt(db, monkeypatch, {tag}, {tag}, [tag])
    _z, quelle = await _reparatur_aggregat(a, tag, db)
    await db.commit()
    ist = await _n12_tag(db, a, tag)
    print(f"N12 Fund A (ein Tag): Quelle {quelle} · {json.dumps(ist)}")
    assert quelle == "lts", quelle
    assert (ist["peak_pv_kw"], ist["peak_netzbezug_kw"], ist["peak_einspeisung_kw"]) == (4.0, 0.5, 1.5), ist
    assert ist["komponenten_kwh"].get("pv_gesamt") == 40.0, ist
    assert ist["komponenten_kwh"].get(f"wallbox_{wb.id}") == -14.0 and f"eauto_{auto.id}" not in ist["komponenten_kwh"], ist


async def test_n12_fund_a_vollbackfill_mehrere_tage_wallbox_beginnt_mitten_im_zeitraum(db, monkeypatch):
    """Fund A, mehrtägiger Abruf: Vollbackfill über die Langzeitstatistik (``backfill_from_statistics``) 28.–31.10.; die Reihe
    der Wallbox hat erst ab dem 30.10. Werte, das E-Auto an allen Tagen. An jedem Tag Peak PV 4,0 · Netzbezug 0,5 · Einspeisung
    1,5 · ``pv_gesamt`` 40,0 (wie 4.3.2); am 28./29.10. trägt das Auto die Ladung (Regel 6), ab dem 30.10. die Wallbox."""
    from backend.services.energie_profil.backfill import backfill_from_statistics

    tage = [date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31)]
    a, wb, auto = await _n12_lts_welt(db, monkeypatch, set(tage[2:]), set(tage), tage)
    status = await backfill_from_statistics(a, tage[0], tage[-1], db)
    ist = {t.isoformat(): await _n12_tag(db, a, t) for t in tage}
    print(f"N12 Fund A (Vollbackfill): {status} · {json.dumps(ist)}")
    assert status["geschrieben"] == 4, status
    w, e = f"wallbox_{wb.id}", f"eauto_{auto.id}"
    for t in tage:
        z = ist[t.isoformat()]
        assert (z["peak_pv_kw"], z["peak_netzbezug_kw"], z["peak_einspeisung_kw"]) == (4.0, 0.5, 1.5), (t, z)
        assert z["komponenten_kwh"].get("pv_gesamt") == 40.0, (t, z)
        traeger, ohne = (w, e) if t in tage[2:] else (e, w)
        assert z["komponenten_kwh"].get(traeger) == -14.0 and ohne not in z["komponenten_kwh"], (t, z)


async def test_n12_h25_keine_leere_auto_serie_live_und_lts(db, monkeypatch, stehende_uhr):  # noqa: F811
    """H25 (Entscheid Master 30.11.2026): hat am Tag **weder** die Wallbox **noch** das E-Auto Werte, entfällt die Auto-Serie wie
    in 4.3.2 — keine leere Serie, aus der die Tabellen-Ablesung und das CSV eine Spalte 0,00 machten. *Live → Tagesverlauf*
    (HA-Weg) und Langzeitstatistik entscheiden gleich; hat das Auto Werte, steht seine Kurve (Regel 6). Sprengsatz (Bericht N12):
    die Zusatzbedingung «auch das Auto ohne Werte» ausgebaut ⇒ die leere Serie ``eauto_*`` steht wieder in beiden Wegen."""
    from backend.services import live_tagesverlauf_service as ltv
    from backend.services.energie_profil.lts_tagesverlauf import lade_tagesverlauf_aus_lts

    a, wb, auto = await _r6_welt(db, monkeypatch, wb_verlauf_am_30=False, auto_verlauf_am_30=False)
    live = await ltv.get_tagesverlauf(a, db, tage_zurueck=3)          # 30.10.: keine Werte, weder Wallbox noch Auto
    live_keys = sorted(s["key"] for s in live["serien"] if s["key"].startswith(("wallbox_", "eauto_")))

    tag, nachbar = date(2026, 6, 20), date(2026, 6, 21)
    b, wb2, auto2 = await _n12_lts_welt(db, monkeypatch, set(), {nachbar}, [tag, nachbar])
    lts = await lade_tagesverlauf_aus_lts(db, b, tag, nachbar)
    lts_keys = {t.isoformat(): sorted(s["key"] for s in lts.tage[t]["serien"] if s["key"].startswith(("wallbox_", "eauto_")))
                for t in (tag, nachbar)}
    print(f"N12 H25: Live {live_keys} · LTS {json.dumps(lts_keys)}")
    assert live_keys == [f"wallbox_{wb.id}"], live_keys
    assert lts_keys[tag.isoformat()] == [f"wallbox_{wb2.id}"], lts_keys
    assert lts_keys[nachbar.isoformat()] == sorted([f"eauto_{auto2.id}", f"wallbox_{wb2.id}"]), lts_keys


def test_n12_tag_ansicht_entscheidet_ueber_dieselbe_stelle():
    """*Tag-Ansicht* (``tag._emob_ladung_leistung``, Leistungspfad aus den gespeicherten Stunden): dieselbe Entscheidung — Wallbox
    mit Werten ⇒ nur die Wallbox; Wallbox ohne Werte, Auto mit Werten ⇒ das Auto; beide ohne Werte ⇒ keine Auto-Serie (die
    Summe ist dann 0, wie in 4.3.2)."""
    from types import SimpleNamespace

    from backend.api.routes.energie_profil.tag import _emob_ladung_leistung

    invs = {"1": SimpleNamespace(id=1, typ="wallbox", bezeichnung="WB", ist_aktiv_an=lambda d: True),
            "2": SimpleNamespace(id=2, typ="e-auto", bezeichnung="Auto", ist_aktiv_an=lambda d: True)}

    def zeilen(wb, auto):
        return [SimpleNamespace(komponenten={"wallbox_1": wb, "eauto_2": auto}) for _ in range(2)]

    tag = date(2026, 6, 20)
    ist = {fall: _emob_ladung_leistung(zeilen(*werte), ["1", "2"], invs, tag)
           for fall, werte in {"wb_mit": (-7.0, -5.0), "wb_ohne": (None, -5.0), "beide_ohne": (None, None)}.items()}
    print(f"N12 Tag-Ansicht: {ist}")
    assert ist == {"wb_mit": 14.0, "wb_ohne": 10.0, "beide_ohne": 0}, ist


#: N13 (Weg 1, Entscheid Master 30.11.2026) — je Fall: Wallbox (``None`` = keine, sonst ob ihre Reihe am Tag Werte hat) und ob die
#: gespeicherten Stunden 8/9 auch die Wallbox tragen (Altstunden vor dem 25.09.2026: beide Serien).
_N13_FAELLE = {"A_wallbox_ohne_werte": (False, False), "B_ohne_wallbox": (None, False),
               "C_wallbox_mit_werten": (True, False), "D_altstunden_beider_serien": (True, True)}
#: Soll: Stunden des Autos · Stunden der Wallbox · Tagesladung der Tag-Ansicht (Leistungspfad).
_N13_AUTO = {8: -3.0, 9: -3.0, **{h: 0.0 for h in range(13, 24)}, 15: -7.0, 16: -7.0}
_N13_SOLL = {"A_wallbox_ohne_werte": (_N13_AUTO, {}, 20.0), "B_ohne_wallbox": (_N13_AUTO, None, 20.0),
             "C_wallbox_mit_werten": ({}, {15: -7.0, 16: -7.0}, 14.0),
             "D_altstunden_beider_serien": ({}, {8: -3.0, 9: -3.0, 15: -7.0, 16: -7.0}, 20.0)}


async def _n13_welt(db, monkeypatch, fall):
    """E-Auto mit eigenem Leistungssensor, dessen Statistik am Tag erst 12:00 beginnt (7 kW um 14 und 15 Uhr, sonst 0 W); der Tag
    trägt gespeicherte Stunden mit dem Auto −3,0 um 8 und 9 Uhr (vor dem Beginn). Dazu je Fall eine Wallbox in Betrieb mit
    Leistungssensor (Werte 7 kW um 14/15 Uhr oder keine). Langzeitstatistik als HA-Attrappe (Singleton)."""
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.models.tages_energie_profil import TagesEnergieProfil as TEP
    from backend.services import strompreis_markt_service as sms
    import backend.services.ha_statistics_service as HSS
    from backend.tests import ha_lts_helfer as H

    async def keine_preise(land, tag):
        return {}

    monkeypatch.setattr(sms, "get_strompreis_stunden", keine_preise)
    wb_werte, alt_wb = _N13_FAELLE[fall]
    tag = date(2026, 6, 20)
    a = Anlage(anlagenname="N13", leistung_kwp=10.0, sensor_mapping={})
    db.add(a)
    await db.flush()
    auto = Investition(anlage_id=a.id, typ="e-auto", bezeichnung="Auto", anschaffungsdatum=date(2024, 1, 1))
    wb = None if wb_werte is None else Investition(anlage_id=a.id, typ="wallbox", bezeichnung="WB",
                                                   anschaffungsdatum=date(2024, 1, 1))
    invs = [auto] + ([wb] if wb is not None else [])
    db.add_all(invs)
    await db.flush()
    mapping = {str(i.id): {"live": {"leistung_w": f"sensor.{i.typ}_w"}} for i in invs}
    a.sensor_mapping = {"basis": {"live": {"pv_gesamt_w": "sensor.pv_w", "netzbezug_w": "sensor.bezug_w"}},
                        "investitionen": mapping}
    for h in range(24):
        komp = {"netz": 0.5}
        if h in (8, 9):
            komp[f"eauto_{auto.id}"] = -3.0
            if alt_wb:
                komp[f"wallbox_{wb.id}"] = -3.0
        db.add(TEP(anlage_id=a.id, datum=tag, stunde=h, komponenten=komp))
    await db.commit()
    svc = H.mach_service(thread_sicher=True)
    plan = {"sensor.pv_w": {h: 4000.0 for h in range(8, 18)}, "sensor.bezug_w": {h: 500.0 for h in range(24)},
            "sensor.e-auto_w": {h: (7000.0 if h in (14, 15) else 0.0) for h in range(12, 24)}}
    if wb is not None:
        plan["sensor.wallbox_w"] = {14: 7000.0, 15: 7000.0} if wb_werte else {}
    null = datetime.combine(tag, datetime.min.time())
    for eid, werte in plan.items():
        mid = H.sensor(svc, eid, "W", has_sum=False, has_mean=True)
        for h, w in werte.items():
            H.zeile(svc, mid, null + timedelta(hours=h), mean=w)
    monkeypatch.setattr(HSS, "_ha_statistics_service", svc)
    return a, auto, wb, tag


@pytest.mark.parametrize("fall", list(_N13_FAELLE))
async def test_n13_verlauf_vor_dem_beginn_folgt_regel6(db, monkeypatch, fall):
    """N13 (Fehler P4 aus N12, Weg 1): «Tag neu aggregieren» über die Langzeitstatistik (``_reparatur_aggregat``). Der gespeicherte
    Verlauf vor dem Beginn des Auto-Sensors (0.4, ``leistung_vor_beginn``) folgt derselben Regel-6-Entscheidung wie die Kurve des
    Tags (``verdraengte_autos`` mit den Werten der Kurve): A — Wallbox in Betrieb ohne Werte, die Auto-Kurve steht ⇒ die Stunden 8/9
    des Autos bleiben, Tagesladung 20,0; B — ohne Wallbox gleich; C — Wallbox mit Werten ⇒ das Auto fällt ganz, 14,0 von der
    Wallbox; D — dazu Altstunden beider Serien ⇒ keine Doppelkurve, die Wallbox behält ihre Stunden vor dem Beginn.
    Sprengsätze (Bericht N13): Behebung zurück (Regel ohne Werte im Serien-Bau) ⇒ A rot (14,0, Stunden 8/9 fehlen); nur
    ``emob_regel=False`` (Weg 2) ⇒ C und D rot (Auto-Stunden 8/9 neben der Wallbox)."""
    from sqlalchemy import select

    from backend.api.routes.energie_profil.tag import _emob_ladung_leistung
    from backend.models.tages_energie_profil import TagesEnergieProfil as TEP
    from backend.services.repair_orchestrator import _reparatur_aggregat

    a, auto, wb, tag = await _n13_welt(db, monkeypatch, fall)
    _z, quelle = await _reparatur_aggregat(a, tag, db)
    await db.commit()
    zeilen = sorted((await db.execute(select(TEP).where(TEP.anlage_id == a.id, TEP.datum == tag))).scalars().all(),
                    key=lambda z: z.stunde)

    def serie(key):
        return {z.stunde: z.komponenten[key] for z in zeilen if (z.komponenten or {}).get(key) is not None}

    geraete = [auto] + ([wb] if wb is not None else [])
    ist = (serie(f"eauto_{auto.id}"), None if wb is None else serie(f"wallbox_{wb.id}"),
           _emob_ladung_leistung(zeilen, [str(i.id) for i in geraete], {str(i.id): i for i in geraete}, tag))
    print(f"N13 {fall}: Quelle {quelle} · {ist}")
    assert quelle == "lts", quelle
    assert ist == _N13_SOLL[fall], ist
