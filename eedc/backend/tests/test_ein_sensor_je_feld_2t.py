"""«Ein Sensor je Feld», Teil 2t — Proben mit Sprengsatz zu Q2/Q3/Q4 der Nachmessung 5, den Ladevorgängen im Monat eines
Wechsels, der Frühjahrsnacht und dem Kopf «bis» = T1 (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Nach
Teil 2s», Sitzung 2t).

* **Q2 — Tag der Grenze, dem der Kanal nur einen Teil der Stunden trägt:** seit Etappe 1 «HA-Parität», Lauf 6 (Entscheid
  Master H-c) füllen die Stände nichts: mit einer echten Zeile vor der Grenze gilt der Wert bis zu ihr, ohne eine der Tag
  «—» (``kanal/lesen._vor_der_grenze_ohne_zeile``). Vorher: Kanalzeilen ab 01.11. 00:00 entfernt ⇒ 01.11. aus den Ständen.
* **Q3 — der Tag des Zeitpunkts trägt alle Stunden** (``kanal/lesen._teilung_sql``): «Werte eines Felds vor einem Zeitpunkt
  verwerfen» vor 31.10. 00:00 ⇒ 31.10. ist Kanal-Tag mit 24 Stunden wie Home Assistant (Wallbox 31,68, Netzbezug 21,6) statt
  des Bestandstags ohne 23–24 Uhr (30,36 / 20,7); der Satz «Die erste Stunde … zählt nicht mit» entfällt.
* **Q4 — Stand-Feld: die Sicht folgt dem Löschen** (``verwerfen_vor_quellbeginn.BestandZiele.starts``,
  ``kanal/verwerfen.werkbank_grenzen``): Gaszähler, verwerfen vor 31.10. 05:00 ⇒ 30.10. «—», 31.10. 9,5 (ab 05:00), 01.11. 5,0.
* **Punkt 4 — Ladevorgänge im Monat eines Wechsels** (``BlockMonat.nur_vorgaenge``): E-Auto misst, Wallbox «Keine» 05.11. ⇒
  November 1 140,48 (Σ Tage, Q1 aus 2s) und im E-Auto-Dashboard 719 Ladevorgänge (ohne «aus»).
* **Punkt 5 — Stände der Frühjahrsnacht** (``snapshot/fruehjahr_staende.py``): der gespeicherte Stand 03:00, der den Stand von
  04:00 trägt, wird über den Schreiber der Stunde neu aus Home Assistant gelesen.
* **Punkt 6 — Kopf «bis» = T1** (``bleiben.werte_vor``, ``BIS_T1``): ist der Stand bei T1 gespeichert, reichen die Werte bis T1.

Stehende Uhr; läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland`` (Punkt 5 in UTC: keine Frühjahrsnacht,
die Probe prüft dann, dass kein Lauf entsteht). Schwesterdateien: test_ein_sensor_je_feld_2s.py, test_ein_sensor_je_feld_2r.py.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, text

import backend.tests.test_ein_sensor_je_feld_2i as I
import backend.tests.test_ein_sensor_je_feld_2j as J
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

D30, D31, N01 = date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1)


async def mitglied_ab(w, inv_id: int, tag: date) -> None:
    """Ein Mitglied der Gruppe kommt am ``tag`` hinzu: Anschaffung am Tag, seine Kanalzeilen vor dem Folgetag gelöscht, die
    Nachfüllung mit Grund (seine Statistik beginnt nicht dort) ⇒ der Vortag ist Kanal-Tag, ``tag`` Bestandstag der Gruppe.
    Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-a): nach dem Ende einer Quelle ist ein abgeschlossener Tag gedeckt ohne
    Wert, kein Bestandstag — die Naht «Kanal-Tag → Bestandstag» entsteht darum über ein Mitglied, das erst nach ihm beginnt."""
    from backend.services.kanal import merken

    kids = "(select id from kanal where anlage_id = :a and key like :k)"
    werte = {"a": w.a.id, "k": f"inv:{inv_id}:%"}
    await w.db.execute(text("update investitionen set anschaffungsdatum = :d where id = :i"), {"d": tag, "i": inv_id})
    await w.db.execute(text(f"delete from kanal_statistik where start_ts < :t and kanal_id in {kids}"),
                       {**werte, "t": P.ep(datetime.combine(tag + timedelta(days=1), datetime.min.time()))})
    await w.db.execute(text(f"update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{{}}'), '$.grund', 'probe') "
                            f"where kanal_id in {kids}"), werte)
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)


async def zweite_waermepumpe(w) -> None:
    """Wärmepumpe 10 (``sensor.wb_neu``, 1,1 kWh/h) — das Mitglied der WP-Gruppe, das ``mitglied_ab`` zum 01.11. hinzukommen
    lässt (Etappe 1 «HA-Parität», Lauf 6, Entscheid Master H-a)."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.investition import Investition

    w.db.add(Investition(id=10, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP 2", parameter={},
                         anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["10"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": K.WB_NEU}}}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)


# ── Q2: Tag, dem der Kanal nur einen Teil der Stunden vor der Grenze trägt ────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "kanal_oder_staende"])
async def test_q2_je_stunde_kanal_sonst_stand(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox «Keine» (bleiben) zur Grenze 01.11. 11:00. Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-c, Harte Regel
    Nr. 2 b und Nr. 4): bis zur Grenze ist das Feld ein zugeordneter Zähler, die gedachten Zeilen der Regel-Null sind keine
    Zeile der Quelle, die Stände füllen nichts. Drei Lagen nacheinander auf derselben Welt, die Zeile 31.10. 23:00 bleibt:
    (1) Gegenprobe — Wallbox-Zeilen ab 01.11. 05:00 entfernt ⇒ 01.11. = der Wert bis zur letzten echten Zeile vor der Grenze
    (5 × 1,32 = 6,6); (2) nur der Kanal des Felds fällt ab 01.11. 00:00 aus ⇒ «—»; (3) alle Kanäle ab 01.11. 00:00 ⇒ «—»
    (vor Lauf 6: 13,2 aus den Ständen). Sprengsatz «Kanal oder Stände» (die gedachten Zeilen zählen als Zeile,
    ``lesen._vor_der_grenze_ohne_zeile`` aus) ⇒ 0,0 in (2) und (3)."""
    import backend.services.kanal.lesen as L
    from backend.services.kanal import merken

    if sprengsatz != "gebaut":
        monkeypatch.setattr(L, "_vor_der_grenze_ohne_zeile", lambda *_a: False)
    w = await K.welt(db, monkeypatch)
    assert (await K.setzen(w, K.FELDARTEN["wallbox"][0], {"quelle": "keine", "grund": "fortsetzung"})).get("gespeichert")
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)

    async def ohne_zeilen_ab(ab: datetime, nur_wallbox: bool):
        P.UHR.stelle(K.JETZT)
        filt = " and key = 'inv:2:ladung_kwh'" if nur_wallbox else ""
        await w.db.execute(text("delete from kanal_statistik where start_ts >= :t and kanal_id in "
                                f"(select id from kanal where anlage_id=:a{filt})"), {"t": P.ep(ab), "a": w.a.id})
        await w.db.commit()
        merken.invalidiere(w.a.id)
        P.frisch(w)
        await P.aggregiere(w, K.JETZT, N01)
        P.UHR.stelle(K.JETZT)
        return (await K.sicht(w, "wallbox_2", [N01]))[N01]

    s_teil = await ohne_zeilen_ab(datetime(2026, 11, 1, 5), True)
    s_feld = await ohne_zeilen_ab(datetime(2026, 11, 1), True)
    s = await ohne_zeilen_ab(datetime(2026, 11, 1), False)
    print("2t Q2", sprengsatz, s_teil, s_feld, s)
    assert s_teil == 6.6, s_teil
    soll = None if sprengsatz == "gebaut" else 0.0
    assert s_feld == soll and s == soll, (s_feld, s)


# ── Q3: der Tag des Zeitpunkts nach «Werte eines Felds vor einem Zeitpunkt verwerfen» ─────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_teilung"])
# Nachtrag 2t-N (H62 = A): ohne Teilung ist der 31.10. Bestandstag vor dem Kanal-Tag 01.11. — die Naht bringt die Stunde 23–24
# des Netzbezugs (Bilanz) aus dem Kanal dazu (21,6 statt 20,7); die Wallbox (E-Mobilität am 01.11. nicht aus dem Kanal) bleibt 30,36.
@pytest.mark.parametrize("art, soll, alt", [("wallbox", [None, 31.68, 13.2], 30.36), ("netzbezug", [None, 21.6, 9.0], 21.6)])
async def test_q3_tag_des_zeitpunkts_alle_stunden(db, monkeypatch, stehende_uhr, art, soll, alt, sprengsatz):  # noqa: F811
    """Feld mit Zeile «Keine» (bleiben bis Ende), verwerfen vor 31.10. 00:00: ``/tage`` 30.10. «—», 31.10. = Home Assistant ab
    dem Zeitpunkt bis 24:00 (alle 24 Stunden), 01.11. unverändert; die Vorschau nennt keine fehlende erste Stunde. Sprengsatz
    «ohne Teilung» (die Leser kennen ``BEGINN_TEILUNG`` nicht, Stand 2s) ⇒ der 31.10. wird Bestandstag ohne 23–24 Uhr (``alt``)."""
    import backend.services.kanal.lesen as L
    import backend.services.verwerfen_vor_zeitpunkt as VZ
    import backend.tests.test_ein_sensor_je_feld_2r as R

    if sprengsatz != "gebaut":
        monkeypatch.setattr(L, "BEGINN_TEILUNG", "aus")
    fid, key, zeig, _tw = K.FELDARTEN[art]
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, fid)
    saetze = await R._vorschau(w, key, "2026-10-31T00:00")
    r = await J.werkbank_loeschen(w, key, "2026-10-31T00:00")
    assert not r.get("fehler"), r
    P.UHR.stelle(K.JETZT)
    s = await K.sicht(w, zeig, [D30, D31, N01])
    print("2t Q3", art, sprengsatz, [s[d] for d in (D30, D31, N01)])
    if sprengsatz != "gebaut":
        assert s[D31] == alt, s
        return
    assert [s[d] for d in (D30, D31, N01)] == soll, s
    assert VZ.SATZ_ERSTE_STUNDE not in " ".join(saetze), saetze


# ── Q4: Stand-Feld — die Sicht folgt dem Löschen ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz, soll", [("gebaut", [None, 9.5, 5.0]), ("ohne_grenze", [None, None, 5.0]),
                                              ("ohne_tageswert", [12.0, 12.0, 5.0])])
async def test_q4_stand_feld_folgt_dem_loeschen(db, monkeypatch, stehende_uhr, sprengsatz, soll):  # noqa: F811
    """Gaszähler mit Zeile «Keine», verwerfen vor 31.10. 05:00: 30.10. «—» (der Tageswert ist gelöscht), 31.10. = Stand 24:00 −
    Stand 05:00 = 9,5 (Home Assistant ab dem Zeitpunkt), 01.11. 5,0. Sprengsätze: «ohne Grenze» (der Tag zählt ab 00:00, Stand
    2s; der Stand 00:00 ist gelöscht) ⇒ 31.10. «—» · «ohne Tageswert» (das Löschen kennt ``komponenten_starts`` nicht, Stand
    2s) ⇒ 30.10. und 31.10. bleiben 12,0 (der gespeicherte Tageswert geht dem Neu-Aufbau vor)."""
    import backend.services.kanal.verwerfen as KV
    import backend.services.verwerfen_vor_quellbeginn as VQ

    if sprengsatz == "ohne_grenze":
        async def _keine(*_a, **_k):
            return {}
        monkeypatch.setattr(KV, "werkbank_grenzen", _keine)
    elif sprengsatz == "ohne_tageswert":
        monkeypatch.setattr(VQ, "starts_der_zeile", lambda row, ziele: False)
    fid, key, zeig, _tw = K.FELDARTEN["stand"]
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, fid)
    r = await J.werkbank_loeschen(w, key, "2026-10-31T05:00")
    assert not r.get("fehler"), r
    P.UHR.stelle(K.JETZT)
    s = await K.sicht(w, zeig, [D30, D31, N01])
    print("2t Q4", sprengsatz, [s[d] for d in (D30, D31, N01)])
    assert [s[d] for d in (D30, D31, N01)] == soll, s


# ── Punkt 4: Ladevorgänge im Monat eines Wechsels ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_vorgaenge", "vorgaenge_als_messung"])
async def test_p4_ladevorgaenge_im_monat_eines_wechsels(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """E-Auto misst, Wallbox «Keine» 05.11.: *Cockpit → Monat* November = Σ Tage 1 140,48 (Q1 aus 2s bleibt), das E-Auto-Dashboard
    nennt in der Monatszeile November (wie nach dem Monatsabschluss) die Ladevorgänge der Blöcke (719 — der Block der Stunde
    30.11. 23–24 entsteht mit dem 01.12.) ohne «Menge aus Ladevorgängen». Sprengsätze: «ohne Vorgänge» (Stand 2s: im Monat eines Wechsels keine Blöcke) ⇒ keine Zahl ·
    «Vorgänge als Messung» (die Blöcke zählen als Messung des Autos, Stand 2r) ⇒ 1 139,16."""
    from dataclasses import replace

    import backend.services.energie_profil.monats_aus_tagen as MT
    import backend.tests.test_ein_sensor_je_feld_2q as Q
    import backend.tests.test_ein_sensor_je_feld_2s as S2
    from backend.api.routes.investitionen.dashboard_eauto import get_eauto_dashboard

    if sprengsatz != "gebaut":
        echt = MT.emob_je_auto_monate

        async def _um(*a, **k):
            out = await echt(*a, **k)
            if sprengsatz == "ohne_vorgaenge":
                return {m: {i: b for i, b in v.items() if not b.nur_vorgaenge} for m, v in out.items()}
            return {m: {i: replace(b, nur_vorgaenge=False) for i, b in v.items()} for m, v in out.items()}
        monkeypatch.setattr(MT, "emob_je_auto_monate", _um)
    autos, keine = S2.LAGEN_Q1["eauto_misst_wallbox_mitte"]
    s, e = Q._ts(2026, 10, 28), Q._ts(2026, 12, 1, 3)
    w = await S2._welt_q1(db, monkeypatch, s, autos)
    await Q._fahre(w, s, e, sorted((S2._ts(d, 10, 20), S2._fid(i)) for i, d in keine.items()))
    P.UHR.ts = float(e + 1200)
    c = await S2._cockpit(w, 11)
    from backend.models.investition import InvestitionMonatsdaten
    w.db.add(InvestitionMonatsdaten(investition_id=5, jahr=2026, monat=11, verbrauch_daten={"km_gefahren": 500}))
    await w.db.commit()                                    # wie nach dem Monatsabschluss: die Zeile des Monats
    P.frisch(w)
    dash = await get_eauto_dashboard(w.a.id, None, w.db)
    await w.db.rollback()
    nov = [md.verbrauch_daten for x in dash for md in x.monatsdaten if (md.jahr, md.monat) == (2026, 11)]
    zahl = [v.get("ladevorgaenge_bloecke") for v in nov if v.get("ladevorgaenge_bloecke")]
    aus_bloecken = [v.get("ladung_aus_bloecken") for v in nov if v.get("ladung_aus_bloecken")]
    print("2t P4", sprengsatz, c, zahl, aus_bloecken)
    if sprengsatz == "ohne_vorgaenge":
        assert zahl == [], zahl
        return
    if sprengsatz == "vorgaenge_als_messung":
        assert P.r3(c[0]) != 1140.48, c
        return
    assert P.r3(c[0]) == 1140.48 and zahl == [719] and aus_bloecken == [], (c, zahl, aus_bloecken)


# ── Punkt 5: Stände der Frühjahrsnacht ───────────────────────────────────────────────────────────────────────────────

def test_p5_nachtzeitpunkte_nur_die_fruehjahrsstunde():
    """Je Prozesszone die Stunde nach dem Sprung im Frühjahr (Berlin 29.03.2026 03:00, Auckland 27.09.2026 03:00), in UTC keine;
    die Herbstnacht nie (H56 A)."""
    from backend.services.snapshot.fruehjahr_staende import nachtzeitpunkte

    zone = datetime(2026, 1, 15).astimezone().tzname()
    soll = {"CET": [datetime(2026, 3, 29, 3)], "NZDT": [datetime(2026, 9, 27, 3)]}.get(zone, [])
    assert nachtzeitpunkte(date(2026, 1, 1), date(2026, 12, 31)) == soll, zone


@pytest.mark.parametrize("sprengsatz", ["gebaut", "periode_auf_der_wanduhr"])
async def test_p5_fruehjahrsstand_neu_aus_home_assistant(db, monkeypatch, sprengsatz):
    """Gespeicherter Stand zur Frühjahrsstunde ``z`` trägt den Stand von ``z`` + 1 h (wie bis 2q gelesen): die Start-Migration legt
    ohne Home Assistant einen Lauf an, der Nachlauf liest ``z`` über den Schreiber der Stunde neu ⇒ der Stand von ``z``. Sprengsatz
    «Periode auf der Wanduhr» (``_periode_vor`` wie vor 2q) ⇒ der Stand bleibt der von ``z`` + 1 h. In UTC: kein Lauf."""
    import backend.services.ha_statistics_service as HS
    import backend.tests.ha_lts_helfer as h
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.models.settings import Settings
    from backend.services.snapshot import fruehjahr_staende as FS
    from backend.services.zuordnung_wechsel import korrektur_lauf
    from backend.tests.test_sensorwechsel_s1_zeitpunkt import KEY, _anlage

    if sprengsatz != "gebaut":
        monkeypatch.setattr(HS, "_periode_vor", lambda zp, period: HS._unix(zp - period))
    a = await _anlage(db)
    nacht = FS.nachtzeitpunkte(date(2026, 1, 1), date(2026, 12, 31))
    z = nacht[0] if nacht else datetime(2026, 3, 29, 3)

    def stand(u: float) -> float:
        return round(1000.0 + (u - HS._unix(datetime(2026, 1, 1))) / 3600 * 0.5, 3)
    u = HS._unix(z)
    db.add(SensorSnapshot(anlage_id=a.id, sensor_key=KEY, zeitpunkt=z, wert_kwh=stand(u + 3600), quelle="ha_statistics"))
    db.add(SensorSnapshot(anlage_id=a.id, sensor_key=KEY, zeitpunkt=z + timedelta(hours=1), wert_kwh=stand(u + 3600),
                          quelle="ha_statistics"))
    await db.flush()
    erg = await FS.migriere(db)
    if not nacht:
        assert erg == {"laeufe": 0}, erg
        return
    zeile = (await db.execute(select(Settings).where(Settings.key.like(korrektur_lauf.PRAEFIX + "%")))).scalars().one()
    assert zeile.value["fuellen"]["punkte"] == [[z.isoformat(), [KEY]]], zeile.value
    svc = h.mach_service(thread_sicher=True)
    mid = h.sensor(svc, "sensor.b", "kWh", has_sum=True)
    for k in range(-3, 4):
        e = u + k * 3600                                   # Stand am Ende der Stunde ⇒ HA-Zeile start_ts = Ende − 1 h
        h.zeile(svc, mid, datetime.fromtimestamp(e - 3600), state=stand(e) + h.STAND_VERSATZ, sum_wert=stand(e))

    @asynccontextmanager
    async def sitzungen():
        yield db
    n = await FS.nachlauf(sitzungen, a.id, zeile.value["fuellen"], ha_svc=svc)
    wert = (await db.execute(select(SensorSnapshot.wert_kwh).where(SensorSnapshot.anlage_id == a.id,
                                                                   SensorSnapshot.zeitpunkt == z))).scalar_one()
    print("2t P5", sprengsatz, z, n, wert, stand(u), stand(u + 3600))
    assert wert == (stand(u) if sprengsatz == "gebaut" else stand(u + 3600)), (wert, stand(u))


# ── Punkt 6: Kopf «bis» = T1 ─────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_stand_bei_t1"])
async def test_p6_werte_bis_t1_wenn_der_stand_gespeichert_ist(db, monkeypatch, sprengsatz):
    """Werte vor T1 nur aus Ständen (kein Kanal), Stände 04:00, 05:00 und 06:00 = T1 gespeichert ⇒ ``werte_vor`` = T1 (06:00), der
    Kopf nennt «bis … 06:00 Uhr». Sprengsatz «ohne Stand bei T1» (Stand 2s: nur Stände vor T1) ⇒ 05:00."""
    import backend.services.zuordnung_wechsel.bleiben as B
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.tests.test_sensorwechsel_s1_zeitpunkt import KEY, _anlage

    if sprengsatz != "gebaut":
        monkeypatch.setattr(B, "BIS_T1", timedelta(0))
    a = await _anlage(db)
    t1 = datetime(2026, 10, 29, 6)
    for h_ in (4, 5, 6):
        db.add(SensorSnapshot(anlage_id=a.id, sensor_key=KEY, zeitpunkt=datetime(2026, 10, 29, h_), wert_kwh=100.0 + h_,
                              quelle="ha_statistics"))
    await db.flush()
    bis = await B.werte_vor(db, a.id, KEY, t1)
    assert bis == (t1 if sprengsatz == "gebaut" else datetime(2026, 10, 29, 5)), bis


# ── Nachtrag 2t-N, Punkt 1 (H62 = A): die Naht zwischen Bestandstag und Kanal-Tag ─────────────────────────────────────

async def _stunden_netzbezug(w, d) -> tuple[int, float]:
    from backend.api.routes.energie_profil.serien import get_stundenwerte

    P.frisch(w)
    r = await get_stundenwerte(w.a.id, d, w.db)
    await w.db.rollback()
    return len(r.stunden), round(sum(z.netzbezug_kw or 0.0 for z in r.stunden), 3)


async def _tage_werte_netzbezug(w, tage) -> dict:
    from backend.services.energie_profil.tage_werte import baue_tage_werte

    P.frisch(w)
    z = {x.datum: P.r3(x.netzbezug) for x in await baue_tage_werte(w.db, await P.anlage(w), min(tage), max(tage))}
    await w.db.rollback()
    return {d: z.get(d) for d in tage}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_naht"])
@pytest.mark.parametrize("lage", ["ende", "anfang"])
async def test_naht_bestandstag_kanal_tag_jede_stunde_einmal(db, monkeypatch, stehende_uhr, lage, sprengsatz):  # noqa: F811
    """Netzbezug 0,9 kWh je Stunde. «ende»: die Kanalzeilen des Netzbezugs vor 30.10. 22:00 gelöscht (seine Statistik beginnt
    nicht dort — Nachfüllung mit Grund) ⇒ 30.10. Bestandstag ([29.10. 23:00, 30.10. 23:00), neu gebildet), 31.10. Kanal-Tag;
    die Stunde 30.10. 23–24 steht im Kanal und kommt zum Bestandstag: ``/tage``, ``/stunden`` (Zeile 24) und ``tage-werte``
    30.10. = 25 × 0,9 = 22,5, Σ 30./31.10. = 44,1 = Home Assistant [29.10. 23:00, 01.11. 00:00). «anfang»: PV-Modul 3 kommt am
    01.11. hinzu (``mitglied_ab``) ⇒ 31.10. Kanal-Tag, 01.11. Bestandstag der Bilanz-Gruppe; Slot 0 (31.10. 23–24) zählt der
    Kanal-Tag: 01.11. = 23 × 0,9 = 20,7. (Bis Etappe 1 «HA-Parität», Lauf 6 entstand der Bestandstag über gelöschte
    Kanalzeilen ab 01.11.; seitdem ist ein Tag nach dem Ende einer Quelle gedeckt ohne Wert — Entscheid Master H-a.)
    Sprengsatz «ohne Naht» (Stand 2t) ⇒ 21,6 (die Stunde fehlt bzw. zählt doppelt)."""
    import backend.services.kanal.tagesnaht as TN
    from backend.services.kanal import merken

    if sprengsatz != "gebaut":
        async def _keine(*_a, **_k):
            return {}
        monkeypatch.setattr(TN, "naehte", _keine)
    w = await K.welt(db, monkeypatch)
    if lage == "ende":
        kid = "(select id from kanal where anlage_id = :a and key = 'basis:netzbezug')"
        await w.db.execute(text(f"delete from kanal_statistik where start_ts < :t and kanal_id = {kid}"),
                           {"t": P.ep(datetime(2026, 10, 30, 22)), "a": w.a.id})
        await w.db.execute(text(f"update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{{}}'), '$.grund', "
                                f"'probe') where kanal_id = {kid}"), {"a": w.a.id})
        await w.db.commit()
        merken.invalidiere(w.a.id)
        await P.aggregiere(w, K.WECHSEL, D30)
        P.UHR.stelle(K.WECHSEL)
        tag, nachbar = D30, D31
    else:
        await P.betrieb_bis(w, K.GRENZE, K.ENDE)
        P.UHR.stelle(K.JETZT)
        await mitglied_ab(w, 3, N01)
        await P.aggregiere(w, K.JETZT, N01)
        P.UHR.stelle(K.JETZT)
        tag, nachbar = N01, D31
    s = await K.sicht(w, "netzbezug", [tag, nachbar])
    n, st = await _stunden_netzbezug(w, tag)
    tw = await _tage_werte_netzbezug(w, [tag, nachbar])
    print("2t-N Naht", lage, sprengsatz, s, n, st, tw)
    soll = (22.5 if lage == "ende" else 20.7) if sprengsatz == "gebaut" else 21.6
    assert (s[tag], tw[tag]) == (soll, soll), (s, tw)
    assert s[nachbar] == tw[nachbar] == 21.6, (s, tw)
    # ``/stunden``: der 01.11. ist reiner Bestandstag (Ende-Raster, Slot 0 ohne Bilanz). Der 30.10. trägt Geräte-Gruppen aus dem
    # Kanal und zeigt darum seit S4 den Kalendertag im Beginn-Raster aus den Stundenzeilen (20,7, vor und nach 2t-N) — benannt
    # im Bericht 2t-N; die Randzeile 24 eines reinen Bestandstags prüft die Lab-Messung (Anl. 7/8 08.10.).
    # Seit Etappe 1 «HA-Parität», Lauf 6 (``mitglied_ab``) ist der 01.11. kein reiner Bestandstag mehr — Wallbox, Wärmepumpe
    # und Gas bleiben dort Kanal-Gruppen, nur die Bilanz-Gruppe ist Bestand —, und ``/stunden`` folgt dort nicht der Naht:
    # gemessen 24 Zeilen, Σ 20,7 mit und ohne Naht (gleich dem Tageswert des gebauten Stands).
    if lage == "anfang":
        assert (n, st) == (24, 20.7), (n, st)


# ── Nachtrag 2t-N, Punkt 2: das Merkmal «Fortsetzung einer Teilung» an der Quellen-Zeile ───────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "merkmal_aus"])
async def test_teilung_ist_merkmal_der_quellen_zeile(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox mit Zeile «Keine», verwerfen vor 31.10. 00:00: die Fortsetzung (``kanal_quelle`` mit ``gueltig_ab`` = 31.10.
    00:00) trägt ``teilung`` = 1, ``settings`` trägt keinen Vermerk, das Diagnose-Paket führt die Spalte; ``/tage`` [—, 31,68,
    13,2] wie in 2t. Sprengsatz «Merkmal aus» (die Zeile ohne Merkmal) ⇒ der 31.10. verliert die Kanal-Deckung (erste Zeile ohne
    Stand davor): «—»."""
    from backend.services.diagnose_paket.register import REGISTER
    from backend.services.kanal import merken

    fid, key, zeig, _tw = K.FELDARTEN["wallbox"]
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, fid)
    r = await J.werkbank_loeschen(w, key, "2026-10-31T00:00")
    assert not r.get("fehler"), r
    t = P.ep(datetime(2026, 10, 31))
    q = (await w.db.execute(text("select q.teilung from kanal_quelle q join kanal k on k.id = q.kanal_id "
                                 "where k.anlage_id = :a and k.key = :k and q.gueltig_ab = :t"),
                            {"a": w.a.id, "k": key, "t": t})).scalars().all()
    vermerke = (await w.db.execute(text("select count(*) from settings where key like 'kanal_teilung:%'"))).scalar_one()
    assert q == [1] and vermerke == 0 and "teilung" in REGISTER["kanal_quelle"].spalten, (q, vermerke)
    if sprengsatz != "gebaut":
        await w.db.execute(text("update kanal_quelle set teilung = 0 where gueltig_ab = :t"), {"t": t})
        await w.db.commit()
        merken.invalidiere(w.a.id)
    P.UHR.stelle(K.JETZT)
    s = await K.sicht(w, zeig, [D30, D31, N01])
    print("2t-N Teilung", sprengsatz, [s[d] for d in (D30, D31, N01)])
    assert [s[d] for d in (D30, D31, N01)] == ([None, 31.68, 13.2] if sprengsatz == "gebaut" else [None, None, 13.2]), s


# ── Nachtrag N2, Punkt 2 (H63 = A): ein neues Gerät mit Beginn in der Vergangenheit legt Kanal-Tage um ───────────────────

N2_NEU = "sensor.pv_neu"
N2_NEU_AB = datetime(2026, 10, 31, 22)


async def _n2_neues_geraet(w, monkeypatch) -> dict:
    """PV-Modul 5 (Anschaffung 01.09.) mit ``sensor.pv_neu`` (0,5 kWh/h), dessen Kanal 31.10. 22:00 beginnt — die Nachfüllung
    trägt einen Grund (wie die Naht-Probe: die Statistik beginnt nicht an der ersten Kanalzeile, Lab Anl. 6 Modul 58
    ``beginnt_nach_von``) —, zugeordnet über die Feld-Route; danach drei Stundenläufe (Kanal anlegen, füllen, offene Läufe)."""
    import backend.services.kanal.nachfuellen as NF
    from backend.models.investition import Investition
    from backend.tests import ha_lts_helfer as H

    echt = NF._fuelle_kanal

    async def _mit_grund(sitzungen, anlage_id, ziel, *a, **k):
        kid, grund, neu = await echt(sitzungen, anlage_id, ziel, *a, **k)
        return kid, grund or ("probe" if ziel.key == "inv:5:pv_erzeugung_kwh" else None), neu
    monkeypatch.setattr(NF, "_fuelle_kanal", _mit_grund)

    w.serien[N2_NEU] = (P.ep(N2_NEU_AB), lambda _e: 0.5)
    w.mids[N2_NEU] = H.sensor(w.svc, N2_NEU, "kWh", has_sum=True)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)
    w.db.add(Investition(id=5, anlage_id=w.a.id, typ="pv-module", bezeichnung="PV neu", leistung_kwp=2.0,
                         anschaffungsdatum=date(2026, 9, 1)))
    await w.db.commit()
    P.frisch(w)
    r = await K.setzen(w, "inv_energy_5_pv_erzeugung_kwh", {"quelle": "ha_app", "entity_id": N2_NEU})
    h = K.WECHSEL.replace(minute=0) + timedelta(hours=1)
    await P.betrieb_bis(w, h, h + timedelta(hours=2))
    return r


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_lauf"])
async def test_n2_neues_geraet_bildet_umgelegte_kanal_tage_neu(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Die Welt der Wallbox-Proben: 30./31.10. sind Kanal-Tage (die Tageszeile trägt ihre Mengen nicht). Ein neues PV-Modul mit
    Anschaffung 01.09. und einem Sensor, dessen Statistik 31.10. 22:00 beginnt, macht sie zu Bestandstagen
    (``beginnt_nach_von``) — ohne Lauf zeigt jedes Feld «—» (Lab Anl. 6 18.11.). Mit dem Lauf (angelegt von der Zuordnung,
    ausgeführt vom Stundenlauf, sobald der neue Kanal gefüllt ist) werden genau diese Tage neu gebildet (der Lauf nennt
    26., 29., 30., 31.10. — alle als Kanal-Tag geschriebenen Tage ohne Deckung): 30.10. PV-Modul 1 24 × 0,6 = 14,4, Netzbezug
    24 × 0,9 = 21,6; 31.10. Bestandstag vor dem Kanal-Tag 01.11. mit der Stunde 23–24 (H62): 25 × 0,6 = 15,0, 25 × 0,9 = 22,5,
    das neue Modul ab seiner ersten Stunde 22:00: 2 × 0,5 = 1,0. Sprengsatz «ohne Lauf» (``lauf_anlegen`` aus) ⇒ 30./31.10. in
    jedem Feld «—»."""
    from backend.services.kanal import umgelegte_tage as UT

    if sprengsatz != "gebaut":
        async def _kein(*_a, **_k):
            return None
        monkeypatch.setattr(UT, "lauf_anlegen", _kein)
    w = await K.welt(db, monkeypatch)
    vorher = {z: await K.sicht(w, z, [D30, D31]) for z in ("pv_1", "netzbezug")}
    assert vorher == {"pv_1": {D30: 14.4, D31: 14.4}, "netzbezug": {D30: 21.6, D31: 21.6}}, vorher
    r = await _n2_neues_geraet(w, monkeypatch)
    assert r.get("gespeichert"), r
    P.UHR.stelle(K.WECHSEL + timedelta(hours=3))
    ist = {z: await K.sicht(w, z, [D30, D31]) for z in ("pv_1", "netzbezug", "pv_5")}
    laeufe = (await w.db.execute(text("select value from settings where key like 'korrektur_lauf:%'"))).scalars().all()
    print("N2 H63", sprengsatz, ist, [str(v)[:200] for v in laeufe])
    if sprengsatz == "gebaut":
        assert ist == {"pv_1": {D30: 14.4, D31: 15.0}, "netzbezug": {D30: 21.6, D31: 22.5}, "pv_5": {D30: None, D31: 1.0}}, ist
        assert len(laeufe) == 1 and '"tage": ["2026-10-26", "2026-10-29", "2026-10-30", "2026-10-31"]' in laeufe[0], laeufe
    else:
        assert ist == {z: {D30: None, D31: None} for z in ("pv_1", "netzbezug", "pv_5")}, ist


# ── Nachtrag N2, Punkt 3 (H64 = A): das Fenster der Zählerstände am Naht-Tag folgt seinem Bezug ─────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "rueckwaerts_fenster"])
async def test_n2_naht_fenster_der_zaehlerstaende(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wärmepumpe 0,8 kWh/h. 31.10. Kanal-Tag (auch die WP-Gruppe), 01.11. Bestandstag — seit Lauf 6 nicht mehr über gelöschte
    Kanalzeilen (nach dem Ende einer Quelle ist ein abgeschlossener Tag gedeckt ohne Wert), sondern über zwei Mitglieder, die am
    01.11. hinzukommen und deren Kanal erst danach beginnt: PV-Kontrolle 3 (Bilanz-Gruppe) und eine zweite Wärmepumpe 10 (WP-Gruppe,
    Sensor wie die neue Wallbox ab 01.11.). ``/tage`` 01.11. ``waermepumpe_4`` = Tageszeile 19,2 − Stunde 31.10. 23–24 (zählt der Kanal-Tag, H62) = 18,4. *Cockpit →
    Tag* liest den WP-Strom aus den Zählerständen (``tages_eingaenge`` → ``get_tagesdetail_kwh``, ``wp_strom_gesamt_kwh``) im
    Fenster seines Bezugs: [01.11. 00:00, 23:00) = 23 × 0,8 = 18,4 — dieselbe Zahl. Sprengsatz «Rückwärts-Fenster»
    (``fenster_naehte`` leer, Stand 2u) ⇒ [31.10. 23:00, 01.11. 23:00) = 19,2 (die Stunde zählt doppelt)."""
    import backend.services.kanal.tagesnaht as TN
    from backend.models.investition import Investition
    from backend.services.energie_profil.kanal_stunden import tages_eingaenge
    from backend.services.kanal import merken

    if sprengsatz != "gebaut":
        async def _keine(*_a, **_k):
            return {}
        monkeypatch.setattr(TN, "fenster_naehte", _keine)
    w = await K.welt(db, monkeypatch, wb_neu_ab=datetime(2026, 11, 1))
    await zweite_waermepumpe(w)
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)
    await mitglied_ab(w, 3, N01)
    await mitglied_ab(w, 10, N01)
    await P.aggregiere(w, K.JETZT, N01)
    P.UHR.stelle(K.JETZT)
    s = await K.sicht(w, "waermepumpe_4", [D31, N01])
    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    merken.invalidiere(w.a.id)
    e = await tages_eingaenge(w.db, a, invs, N01)
    await w.db.rollback()
    cockpit = P.r3(e.detail.werte["wp_strom_gesamt_kwh"])
    print("N2 H64", sprengsatz, s, cockpit)
    assert s == {D31: 19.2, N01: 18.4}, s
    # Lauf 6: die Summe trägt die Wärmepumpe 10 mit 13,2 (12 × 1,1 aus den Zählerständen ab dem Betrieb 01.11. 11:00) —
    # in beiden Fällen gleich; der Anteil der Wärmepumpe 4 ist 18,4 gebaut, 19,2 mit dem Sprengsatz.
    assert cockpit == (31.6 if sprengsatz == "gebaut" else 32.4), cockpit
