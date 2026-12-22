"""Fund-Päckchen E (22.11.2026) — Repo-Tests.

**E1 (N-818): Lückentag der Gerätegruppen wie in der Bilanz.** Hat ein Gerätekanal über einen abgeschlossenen Tag hinweg keine
Zeile (Spanne länger als der Tag), fiel seine Gruppe (E-Mobilität, Sonstiges, Wärmepumpe) an diesem Tag auf den Bestand
(``kanal/geraete_leser.waehle_gruppe`` streng ``voll``), während die Bilanz den Lückentag aus dem Kanal zählt
(``bilanz_leser._gedeckt``, «Lückentag wie HA»). An der Naht Bestandstag ↔ Kanal-Tag zählte die Stunde 23–24 Uhr in keinem
bzw. in beiden Tagen — gemessen an der Produktiv-Kopie (Wallbox März 2025 184,65 statt 188,12 kWh = HA). Seit E1 wählen die
Tages-Leser der Gerätegruppen mit derselben Regel am selben Ort (``bilanz_leser._gedeckt``, ``lueckentag=True``): die Menge der
Lücke steht in der ersten Stunde danach, wie in Home Assistant. **Seit HP-1** (docs/HA-PARITAET.md, Entscheid Gernot 18.12.2026)
hat ein Tag ganz in der Lücke keinen Wert («—», ``None``) statt 0: Home Assistant führt für eine Stunde ohne gültigen Stand keine
Zeile (HA-PARITAET §1) und für einen Zeitraum ganz ohne Zeile keinen Eintrag. Die Wahl bleibt ``kanal`` (kein Bestand), die
Monatssumme über Ausfall und Rückkehr bleibt gleich.

Welt: ``test_sensorwechsel_wegb_loeschen_proben`` (HA-Attrappe, stehende Uhr, echte Stundenläufe); die Lücke entsteht, indem die
HA-Attrappe die Zeilen eines Zeitraums nicht führt (wie ``test_funde_d::test_rd1_zaehlerluecke_mitten_in_der_quelle_wie_bisher``).

Schwesterdateien: test_funde_d.py (Zählerlücke mitten in der Quelle an der Bilanz), test_funde_c.py,
test_kanal_lesen.py (Abdeckungsregel der Lese-Schicht), test_sensorwechsel_wegb_loeschen_proben.py (Welt).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401 — Fixture

OKT = (2026, 10)
NOV = (2026, 11)


def _tagesbeginn(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time())


def _wb_rate(e: int) -> float:
    """Wallbox 1,32 kWh/h; in der Stunde 23–24 Uhr je Tag verschieden (2,0 … 3,5) — eine Naht mit fehlender oder doppelter
    Stunde verschiebt dann den Monat (bei gleicher Rate höben sich beide auf)."""
    t = datetime.fromtimestamp(e)
    return 2.0 + 0.5 * (t.day % 4) if t.hour == 23 else 1.32


def _ha_luecke(w, eid: str, von: datetime, bis: datetime) -> None:
    """Die HA-Attrappe führt für ``eid`` keine Zeile mit Beginn in ``[von, bis]`` (die Menge steht in der Zeile danach)."""
    echt = w.ha_bis

    def ha_bis(b: int) -> None:
        echt(b)
        with w.svc._engine.begin() as c:
            c.execute(text("delete from statistics where metadata_id = :m and start_ts between :a and :b"),
                      {"m": w.mids[eid], "a": P.ep(von), "b": P.ep(bis)})
    w.ha_bis = ha_bis


async def _welt_wb(db, monkeypatch, luecke: tuple[datetime, datetime] | None, *, bis: datetime = datetime(2026, 11, 2, 3)):
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), P.WB: (v, _wb_rate)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC, "wb": P.WB}, mqtt=False)
    if luecke is not None:
        _ha_luecke(w, P.WB, *luecke)
    await P.betrieb_bis(w, P.START, bis)
    P.UHR.stelle(bis + timedelta(minutes=20))
    return w


def _ha_tag(w, eid: str, d: date):
    """HAs Kalendertag (Σ ``change`` der Zeilen mit Beginn im Tag). Ein Tag ohne Zeile hat in HA keinen Eintrag
    (docs/HA-PARITAET.md §1, HP-1) — ``ha_summe`` nennt dort ``None``, eedc zeigt «—»."""
    return w.ha_summe(eid, _tagesbeginn(d), _tagesbeginn(d + timedelta(days=1)))


def _ha_monat(w, eid: str, jm: tuple[int, int]):
    von = datetime(jm[0], jm[1], 1)
    return w.ha_summe(eid, von, datetime(jm[0] + (jm[1] == 12), jm[1] % 12 + 1, 1))


async def _pruefe_wb_wie_ha(w, tage: list[date], monate: list[tuple[int, int]]) -> dict:
    bild = {}
    for jm in monate:
        s = await P.sichten(w, "wb", tage, jm)
        bild[jm] = s
        ha = _ha_monat(w, P.WB, jm)
        # Nachtrag N10 (Regel-Lage `geraete_leser._regel_lage` mit A1, Entscheid Master 28.11.2026): der abgeleitete PV-Anteil beginnt mit dem Ladezähler der Wallbox —
        # der Weltrand (am 26.10. las die E-Mob-Gruppe den Bestand, die Stunde 26.10. 23–24 fehlte der Monatssicht) entfällt;
        # die Monatssicht ist der HA-Kalendermonat (Σ der HA-Statistik der Attrappe, ``_ha_monat``).
        assert (s["monatssicht"], s["aus_ha_laden"]) == (ha, ha), (jm, s, ha)
        for d in tage:
            if (d.year, d.month) == jm:
                assert s["tage"][d] == _ha_tag(w, P.WB, d), (d, s["tage"][d], _ha_tag(w, P.WB, d))
    return bild


# ── E1: Lückentag der Gerätegruppen ─────────────────────────────────────────────────────────────────────────────────


async def test_e1_lueckentag_wallbox_mitten_im_monat_tag_und_monat_wie_ha(db, monkeypatch, stehende_uhr):
    """HA führt für die Wallbox vom 28.10. 06:00 bis 30.10. 05:00 keine Zeile: der 29.10. liegt ganz in der Lücke. Tage und
    Monat = HA-Kalendertag bzw. -monat; der Tag in der Lücke hat keinen Wert (HP-1), die Menge der Lücke steht am 30.10., der
    Monat mit Ausfall und Rückkehr bleibt der Monat von HA (Regel Nr. 3)."""
    w = await _welt_wb(db, monkeypatch, (datetime(2026, 10, 28, 6), datetime(2026, 10, 30, 5)))
    tage = [date(2026, 10, 27) + timedelta(days=i) for i in range(6)]
    bild = await _pruefe_wb_wie_ha(w, tage, [OKT])
    assert bild[OKT]["tage"][date(2026, 10, 29)] is None
    assert await P.kanal_deckung(w, tage[0], tage[-1]) == []


async def test_e1_lueckentag_am_monatsrand(db, monkeypatch, stehende_uhr):
    """Lücke vom 30.10. 20:00 bis 01.11. 03:00: der 31.10. liegt ganz in der Lücke, die Menge steht am 01.11. — Oktober und
    November je = HA-Kalendermonat."""
    w = await _welt_wb(db, monkeypatch, (datetime(2026, 10, 30, 20), datetime(2026, 11, 1, 3)),
                       bis=datetime(2026, 11, 3, 3))
    tage = [date(2026, 10, 29) + timedelta(days=i) for i in range(5)]
    await _pruefe_wb_wie_ha(w, tage, [OKT, NOV])


async def test_e1_luecke_ueber_mehrere_tage(db, monkeypatch, stehende_uhr):
    """Lücke vom 28.10. 06:00 bis 31.10. 05:00: zwei ganze Tage in der Lücke (29./30.10. je ohne Wert, HP-1), die Menge am
    31.10."""
    w = await _welt_wb(db, monkeypatch, (datetime(2026, 10, 28, 6), datetime(2026, 10, 31, 5)))
    tage = [date(2026, 10, 27) + timedelta(days=i) for i in range(6)]
    bild = await _pruefe_wb_wie_ha(w, tage, [OKT])
    assert [bild[OKT]["tage"][date(2026, 10, d)] for d in (29, 30)] == [None, None]


async def test_e1_gegenprobe_bilanz_und_geraet_ohne_luecke_unveraendert(db, monkeypatch, stehende_uhr):
    """Die Bilanz (PV) zeigt mit und ohne Lücke an der Wallbox dieselben Tage; eine Wallbox ohne Lücke zeigt je Tag HA."""
    tage = [date(2026, 10, 27) + timedelta(days=i) for i in range(6)]
    w = await _welt_wb(db, monkeypatch, (datetime(2026, 10, 28, 6), datetime(2026, 10, 30, 5)))
    assert (await P.sichten(w, "pv", tage, OKT))["tage"] == {d: 14.4 for d in tage}
    assert (await P.sichten(w, "pvk", tage, OKT))["tage"] == {d: 48.0 for d in tage}


async def test_e1_geraet_ohne_luecke_unveraendert(db, monkeypatch, stehende_uhr):
    """Gegenprobe: ohne Lücke zeigt die Wallbox je Tag und im Monat HA (wie vor E1)."""
    tage = [date(2026, 10, 27) + timedelta(days=i) for i in range(6)]
    w = await _welt_wb(db, monkeypatch, None)
    await _pruefe_wb_wie_ha(w, tage, [OKT])
    assert (await P.sichten(w, "pv", tage, OKT))["tage"] == {d: 14.4 for d in tage}


WPS, WPH = "sensor.wp_strom", "sensor.wp_waerme"


async def test_e1_lueckentag_waermepumpe_tag_wie_ha_auch_ohne_zeile(db, monkeypatch, stehende_uhr):
    """Wärmepumpe (Strom 0,8, Wärme 2,4 kWh/h), HA führt den Strom vom 28.10. 06:00 bis 30.10. 05:00 nicht: die WP-Gruppe
    kommt an allen Tagen aus den Kanälen; der Tag in der Lücke hat keinen Wert (HP-1, wie die Bilanz) — kein Bestand, keine 0."""
    import json

    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.investition import Investition
    from backend.services.energie_profil.kanal_stunden import kanal_gruppen_der_tage, komponenten_der_tage
    from backend.services.kanal import merken

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), WPS: (v, lambda _e: 0.8), WPH: (v, lambda _e: 2.4)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    m = json.loads(json.dumps(a.sensor_mapping))
    m["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WPS},
                                          "heizenergie_kwh": {"strategie": "sensor", "sensor_id": WPH}}}
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    _ha_luecke(w, WPS, datetime(2026, 10, 28, 6), datetime(2026, 10, 30, 5))
    bis = datetime(2026, 11, 2, 3)
    await P.betrieb_bis(w, P.START, bis)
    P.UHR.stelle(bis + timedelta(minutes=20))
    tage = [date(2026, 10, d) for d in range(27, 32)]
    P.frisch(w)
    merken.invalidiere(w.a.id)
    komp = await komponenten_der_tage(w.db, w.a.id, tage[0], tage[-1])
    gruppen = await kanal_gruppen_der_tage(w.db, w.a.id, tage[0], tage[-1])
    await w.db.commit()
    assert all("wp" in gruppen[d] for d in tage), gruppen
    assert {d: P.r3(komp[d].get("waermepumpe_4")) for d in tage} == {d: _ha_tag(w, WPS, d) for d in tage}
    assert "waermepumpe_4" not in komp[date(2026, 10, 29)]
    # Etappe 1, Lauf 2 (HP-1, Harte Regel Nr. 4): trägt die Tageszeile des Bestands am Tag ohne Zeile einen WP-Wert (etwa aus
    # der Leistung), füllt er die Lücke nicht — der Schlüssel ist «gewählt, ohne Wert» (bis 18.12.2026 stand dort 9,9).
    # Gegenprobe im selben Tag: ein Schlüssel ohne Zähler (Sonstiges 77) bleibt aus der Tageszeile stehen.
    from sqlalchemy import select

    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.energie_profil.kanal_stunden import ohne_wert_der

    tz = (await w.db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == w.a.id, TagesZusammenfassung.datum == date(2026, 10, 29)))).scalar_one()
    tz.komponenten_kwh = {**(tz.komponenten_kwh or {}), "waermepumpe_4": 9.9, "sonstiges_77": 1.5}
    flag_modified(tz, "komponenten_kwh")
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    k29 = (await komponenten_der_tage(w.db, w.a.id, date(2026, 10, 29), date(2026, 10, 29)))[date(2026, 10, 29)]
    await w.db.commit()
    assert ("waermepumpe_4" in k29, "waermepumpe_4" in ohne_wert_der(k29), k29.get("sonstiges_77")) == (False, True, 1.5)


async def test_e1_mqtt_wallbox_mit_luecke_zaehlt_wie_die_quelle(db, monkeypatch, stehende_uhr):
    """MQTT-Wallbox (eigene Summe aus den Rohständen, 1,32 kWh/h ab 26.10. 19:00), keine Rohstände vom 28.10. 06:00 bis 30.10.
    05:59. Gemessen am HEAD ``819a6fc92``: 28.–30.10. «—» (E-Mob-Gruppe Bestand, der Bestand kennt das MQTT-Feld an diesen Tagen
    nicht). Seit E1 derselbe Weg wie an HA: die Menge der Lücke im ersten Stand danach — nichts erfunden, nichts verworfen
    (Σ der Tage = Zuwachs der Rohstände 28.10. 00:00 … 31.10. 00:00, der Monat = Zuwachs des Monats). Seit HP-1 hat der Tag
    in der Lücke keinen Wert (wie an HA, Regel Nr. 1: Quellen ohne HA rechnen nach derselben Logik). Seit Lauf 5 kommt am
    Ende der Lücke ein nachgeholter Stand an (Zeitstempel seines Eingangs): er steht in der Stunde seines Eingangs und trägt
    die Menge der Lücke (Regel Nr. 3), Tage und Monat bleiben gleich."""
    import json

    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot

    beginn, luecke = datetime(2026, 10, 26, 19), (datetime(2026, 10, 28, 6), datetime(2026, 10, 30, 5, 59))
    # Lauf 5 (0e): ein nachgeholter Stand — der Snapshot schreibt einen gültigen Stand vor einer Nicht-Zahl einmal, zum
    # Zeitpunkt seines Eingangs (test_p433_2b_k3_mitschrift.py::test_energie_snapshot_nur_gueltige_staende_wie_ha).
    nachgeholt = datetime(2026, 10, 30, 5, 20)

    def stand(t: datetime) -> float:
        return round(500.0 + 1.32 * (t - beginn).total_seconds() / 3600, 6)

    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0)},
                          {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    a = await P.anlage(w)
    m = json.loads(json.dumps(a.sensor_mapping))
    m["quellen"] = {"inv_energy_2_ladung_kwh": {"quelle": "mqtt_inbound_standard"}}
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    echt = P.lauf_05

    async def lauf(w_, h):
        for mi in (-45, -30, -15, 0):
            t = h + timedelta(minutes=mi)
            if t >= beginn and not luecke[0] <= t <= luecke[1]:
                w_.db.add(MqttEnergySnapshot(anlage_id=w_.a.id, timestamp=t, energy_key="inv/2/ladung_kwh",
                                             value_kwh=stand(t)))
        if h - timedelta(hours=1) <= nachgeholt < h:
            w_.db.add(MqttEnergySnapshot(anlage_id=w_.a.id, timestamp=nachgeholt, energy_key="inv/2/ladung_kwh",
                                         value_kwh=stand(nachgeholt)))
        await w_.db.commit()
        await echt(w_, h)
    monkeypatch.setattr(P, "lauf_05", lauf)
    bis = datetime(2026, 11, 2, 3)
    await P.betrieb_bis(w, P.START, bis)
    P.UHR.stelle(bis + timedelta(minutes=20))
    tage = [date(2026, 10, d) for d in range(28, 32)]
    s = await P.sichten(w, "wb", tage, OKT)
    assert [s["tage"][d] for d in tage] == [7.92, None, 87.12, 31.68], s["tage"]
    zuwachs = stand(datetime(2026, 10, 31)) - stand(datetime(2026, 10, 28))
    assert sum(s["tage"][d] for d in tage[:3] if s["tage"][d] is not None) == pytest.approx(zuwachs, abs=1e-6)
    # Monat mit Ausfall und Rückkehr (Regel Nr. 3): der Zuwachs der Rohstände über die Kanal-Tage der Welt (ab 27.10.)
    assert s["monatssicht"] == pytest.approx(stand(datetime(2026, 11, 1)) - stand(datetime(2026, 10, 27)), abs=1e-3)
    # 0e · Snapshot → Kanal-Stunde: der nachgeholte Stand steht in der Stunde seines Eingangs (30.10. 05:00) und trägt die
    # Menge der Lücke seit dem letzten Stand davor (28.10. 05:45); die Stunde danach nur den Rest bis zu ihrem letzten Stand.
    # Gegenprobe im selben Lauf: keine Stunde der Lücke davor trägt eine Zeile (nichts verteilt), Tage und Monat oben gleich.
    rows = (await db.execute(text(
        "select start_ts, sum from kanal_statistik where kanal_id = (select id from kanal where key = :k and anlage_id = :a)"
        " and start_ts >= :v and start_ts < :b order by start_ts"),
        {"k": P.FELDER["wb"][2], "a": w.a.id, "v": P.ep(datetime(2026, 10, 28, 5)), "b": P.ep(datetime(2026, 10, 30, 7))}
    )).all()
    stunden = [datetime.fromtimestamp(ts) for ts, _s in rows]
    assert stunden == [datetime(2026, 10, 28, 5), datetime(2026, 10, 30, 5), datetime(2026, 10, 30, 6)], stunden
    menge = [b[1] - a_[1] for a_, b in zip(rows, rows[1:])]
    assert menge == pytest.approx([stand(nachgeholt) - stand(datetime(2026, 10, 28, 5, 45)),
                                   stand(datetime(2026, 10, 30, 6, 45)) - stand(nachgeholt)], abs=1e-6)


async def _hp1_monat_ohne_menge(w, bis: datetime, monkeypatch) -> None:
    """HP-1 an Monaten (Etappe 1 Lauf 7), auf derselben Welt: die Uhr steht im Januar 2027, die Zähler führen ab dem 03.11.
    keine Zeile mehr. Der Dezember 2026 ist abgeschlossen und ohne Menge — PV-Erzeugung und Einspeisung zeigen in Cockpit →
    Monat «—» mit dem Symbol «siehe Daten-Checker» (kein Grund-Satz), der Befund ``zaehler_ohne_monatswert`` nennt genau
    diesen Monat, Cockpit → Jahr trägt das Symbol am Vergleich mit «Summe unvollständig». Gegenproben im selben Test: der
    September (vor der ersten Zeile) und der laufende Januar ohne Symbol und ohne Befund; der Netzbezug ohne Zähler ohne
    Symbol; ein Monatsabschluss mit Einspeisung 0 kWh für den Dezember nimmt die Einspeisung aus Befund und Symbol (der
    Abschluss geht vor, Nr. 7; eine 0 ist ein Wert, Nr. 2 c) — die PV-Erzeugung bleibt. Ein Feld mit Symbol hat in Cockpit →
    Monat keinen Grund-Satz (H5), ein Monat mit Symbol in Cockpit → Jahr keinen Satz «… ohne Wert»; ohne jedes Symbol und
    mit einem Feld ohne Zähler bleibt der Satz (H2, Gegenprobe ohne Grundzähler)."""
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse
    from backend.api.routes.cockpit.jahr import CockpitJahrResponse, get_cockpit_jahr
    from backend.models.monatsdaten import Monatsdaten
    from backend.services.daten_checker.zaehler_ohne_monatswert import CODE
    from backend.services.kanal import merken

    async def monat(j: int, m: int):
        merken.invalidiere(w.a.id)
        P.frisch(w)
        r = await get_aktueller_monat(w.a.id, jahr=j, monat=m, db=w.db)
        await w.db.commit()
        return AktuellerMonatResponse.model_validate(r)

    async def jahr():
        merken.invalidiere(w.a.id)
        P.frisch(w)
        r = await get_cockpit_jahr(w.a.id, jahr=2026, db=w.db)
        await w.db.commit()
        return CockpitJahrResponse.model_validate(r)

    P.UHR.stelle(datetime(2027, 1, 10, 12))
    dez = await monat(2026, 12)
    assert {f: v.code for f, v in dez.datenlage_verweise.items()} == {"pv_erzeugung_kwh": CODE, "einspeisung_kwh": CODE}
    assert (dez.pv_erzeugung_kwh, dez.einspeisung_kwh) == (None, None)
    assert not any("ohne Monatswert" in str(g) for g in dez.datenlage_gruende.values()), dez.datenlage_gruende
    assert [(await monat(*jm)).datenlage_verweise for jm in ((2026, 9), (2027, 1))] == [{}, {}]
    (zeile,) = (await P.befunde(w))[CODE]
    assert zeile.startswith("2 Größen haben Monate ohne Monatswert || "), zeile
    assert "«PV-Erzeugung» (" in zeile and "«Einspeisung» (" in zeile and zeile.count(": 12/2026, 1 Monat ohne Wert.") == 2
    j = await jahr()
    # Der Netzbezug hat keinen Zähler; seine Monate Oktober und November nennt der bestehende Befund «… nicht erfasst»
    # (die Tage erfassen das Feld nicht) — ein Symbol je Befund, der schwerste zuerst.
    assert [(v.code, v.zeile) for v in j.datenlage_verweise] == [
        ("md_feld_nicht_erfasst", "Nicht erfasst: Netzbezug (Okt, Nov)"),
        (CODE, "Ohne Monatswert: PV-Erzeugung (Dez), Einspeisung (Dez)")], j.datenlage_verweise
    assert "md_feld_nicht_erfasst" in await P.befunde(w)
    assert j.datenlage_beschriftung == "Summe unvollständig"
    # Der Dezember trägt Symbole (PV-Erzeugung, Einspeisung): Symbol und «Summe unvollständig» sagen es, kein Satz «… ohne
    # Wert» daneben — auch wenn der Netzbezug ohne Zähler kein Symbol hat (Entscheid Master 20.12.2026 zu H2).
    assert [h for h in j.kopf.hinweise if "ohne Wert" in h] == [], j.kopf.hinweise
    # Gegenprobe: Monatsabschluss Dezember mit Einspeisung (eine gespeicherte 0 der Netzfelder nennt «… nicht erfasst»).
    w.db.add(Monatsdaten(anlage_id=w.a.id, jahr=2026, monat=12, einspeisung_kwh=5.0, netzbezug_kwh=0.0))
    await w.db.commit()
    dez = await monat(2026, 12)
    assert (dez.einspeisung_kwh, {f: v.code for f, v in dez.datenlage_verweise.items()}) == (5.0, {"pv_erzeugung_kwh": CODE, "netzbezug_kwh": "md_feld_nicht_erfasst"}), (
        dez.einspeisung_kwh, dez.netzbezug_kwh, dez.datenlage_verweise)
    # Symbol statt Satz (H5): ein Feld mit Symbol hat keinen Eintrag in ``datenlage_gruende``.
    assert not set(dez.datenlage_gruende) & set(dez.datenlage_verweise), dez.datenlage_gruende
    (zeile,) = (await P.befunde(w))[CODE]
    assert zeile.startswith("PV-Erzeugung: 1 Monat ohne Monatswert (12/2026) || "), zeile
    assert [v.zeile for v in (await jahr()).datenlage_verweise] == [
        "Nicht erfasst: Netzbezug (Okt, Nov, Dez)", "Ohne Monatswert: PV-Erzeugung (Dez)"]
    # Gegenprobe ohne zugeordneten Grundzähler: die Monate von «… nicht erfasst» tragen ihr Symbol weiter (eine Regel, ein
    # Ort), ``zaehler_ohne_monatswert`` nennt keinen Monat. Der abgeschlossene Dezember hat eine Monatszeile und am
    # PV-Modul keinen Wert — dort nennt ``pv_erzeugung_fehlt_monate`` den Monat, und das «—» der PV-Erzeugung trägt dessen
    # Symbol (22.12.2026; bis dahin stand es ohne Symbol, mit Satz).
    from backend.api.routes.aktueller_monat import quellen_leser

    async def _ohne_zaehler(db, anlage):
        return {}

    with monkeypatch.context() as mp:
        mp.setattr(quellen_leser, "zugeordnete_grundzaehler", _ohne_zaehler)
        assert [(v.code, v.zeile) for v in (await jahr()).datenlage_verweise] == [
            ("md_feld_nicht_erfasst", "Nicht erfasst: Netzbezug (Okt, Nov, Dez)"),
            ("pv_erzeugung_fehlt_monate", "Keine PV-Quelle: PV-Erzeugung (Dez)")]
        dez = await monat(2026, 12)
        assert {f: v.code for f, v in dez.datenlage_verweise.items()} == {
            "netzbezug_kwh": "md_feld_nicht_erfasst", "pv_erzeugung_kwh": "pv_erzeugung_fehlt_monate"}
        # H5 an beiden Feldern: ein Feld mit Symbol hat keinen Satz.
        assert not set(dez.datenlage_gruende) & set(dez.datenlage_verweise), dez.datenlage_gruende
        # H2, Gegenprobe: ohne Abschluss trägt der Dezember kein Symbol (kein Zähler, kein «… nicht erfasst»), und kein Feld
        # liegt vor einem ersten Wert — der Satz «… ohne Wert» bleibt (nichts fällt still aus der Summe, Nr. 6).
        await w.db.execute(text("delete from monatsdaten where anlage_id = :a"), {"a": w.a.id})
        await w.db.commit()
        j = await jahr()
        assert ([v.zeile for v in j.datenlage_verweise], [h for h in j.kopf.hinweise if "ohne Wert" in h]) == (
            ["Nicht erfasst: Netzbezug (Okt, Nov)"],
            ["Dez 2026 ohne Wert — für diesen Monat liegt keine Menge vor; die Summen des Jahres sind unvollständig."]), (
            j.datenlage_verweise, j.kopf.hinweise)
    await w.db.execute(text("delete from monatsdaten where anlage_id = :a"), {"a": w.a.id})
    await w.db.commit()
    P.UHR.stelle(bis + timedelta(minutes=20))
    merken.invalidiere(w.a.id)
    P.frisch(w)


async def test_hp1_tag_ohne_zeile_ohne_einspeisung_und_ohne_erloes(db, monkeypatch, stehende_uhr):
    """HP-1 (docs/HA-PARITAET.md, Etappe 1 Lauf 1): HA führt für Wallbox und Einspeisung (eigener Zähler, 1 kWh/h) am 01.11.
    keine Zeile, ab 02.11. 00:00 wieder. Der 01.11. hat an beiden keinen Wert, dazu keinen Einspeiseerlös, keinen
    Netto-Ertrag und keine Netto-Bilanz (Regel Nr. 6; bis 18.12.2026: 0 kWh und 0,00 €); die Menge der Lücke steht am 02.11.
    Gegenprobe 31.10. mit Zeile: 24 kWh und 24 × 8 ct. Die Ladung des Tages im Tag-Detail füllt die Lücke der Wallbox mit
    Zähler nicht aus einer Leistungs-Serie (Regel Nr. 4); Gegenprobe: ohne Zähler bleibt der Rückfall auf die Leistung."""
    import json

    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.strompreis import Strompreis
    from backend.services.energie_profil.tage_werte import baue_tage_werte
    from backend.services.kanal import merken

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), P.WB: (v, _wb_rate), "sensor.einsp": (v, lambda _e: 1.0)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC, "wb": P.WB}, mqtt=False)
    a = await P.anlage(w)
    m = json.loads(json.dumps(a.sensor_mapping))
    m["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": "sensor.einsp"}
    a.sensor_mapping = m
    flag_modified(a, "sensor_mapping")
    db.add(Strompreis(anlage_id=a.id, verwendung="allgemein", gueltig_ab=date(2024, 1, 1),
                      netzbezug_arbeitspreis_cent_kwh=30.0, einspeiseverguetung_cent_kwh=8.0))
    await db.commit()
    P.frisch(w)
    for eid in (P.WB, "sensor.einsp"):
        _ha_luecke(w, eid, datetime(2026, 11, 1), datetime(2026, 11, 1, 23))
    for eid in (P.ALT, P.PVC):                   # Lauf 2: beide PV-Zähler am 31.10. ohne Zeile, Einspeisung mit Zeile
        _ha_luecke(w, eid, datetime(2026, 10, 31), datetime(2026, 10, 31, 23))
    bis = datetime(2026, 11, 3, 3)
    await P.betrieb_bis(w, P.START, bis)
    P.UHR.stelle(bis + timedelta(minutes=20))
    okt, nov, nov2 = date(2026, 10, 31), date(2026, 11, 1), date(2026, 11, 2)
    s = await P.sichten(w, "wb", [nov, nov2], NOV)
    assert (s["tage"][nov], s["tage"][nov2]) == (None, _ha_tag(w, P.WB, nov2)), s
    merken.invalidiere(w.a.id)
    P.frisch(w)
    z = {x.datum: x for x in await baue_tage_werte(w.db, await P.anlage(w), okt, nov2)}
    await w.db.commit()
    assert (z[okt].einspeisung, round(z[okt].einspeise_erloes, 2)) == (24.0, 1.92)
    assert (z[nov].einspeisung, z[nov].einspeise_erloes, z[nov].netto_ertrag, z[nov].netto_bilanz) == (None, None, None, None)
    assert z[nov2].einspeisung == 48.0                                   # die Menge der Lücke am ersten Tag mit Zeile
    # Lauf 2 (HP-1): die PV-Zähler führen am 31.10. keine Zeile, die Einspeisung schon — der Tag hat kein PV-Ist (Lernfaktor,
    # Daten-Checker, Reparatur; bis 18.12.2026: 0,0) und keine PV-Module-Spalte; Gegenprobe 01.11. mit Zeile. Der 01.11. ist
    # der Tag der Rückkehr (er trägt die Menge der Lücke, ``feiner_als_spanne``): seit 19.12.2026 kein Vergleichstag der
    # Prognose (HP-3, ohne Ist), sein Wert gilt für Anzeige, Daten-Checker und Reparatur (``mit_randluecke``).
    from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag
    from backend.models.tages_energie_profil import TagesZusammenfassung as _TZ
    from sqlalchemy import select as _select

    tzs = list((await w.db.execute(_select(_TZ).where(_TZ.anlage_id == w.a.id, _TZ.datum.in_([okt, nov])))).scalars())
    ist = await pv_ist_je_tag(w.db, w.a.id, tzs)
    await w.db.commit()
    assert (ist[okt], z[okt].pv_anlage) == (None, None), (ist, z[okt].pv_anlage)
    wert = await pv_ist_je_tag(w.db, w.a.id, tzs, mit_randluecke=True)
    await w.db.commit()
    assert ist[nov] is None and wert[okt] is None, (ist, wert)
    assert wert[nov] > 0 and z[nov].pv_anlage == pytest.approx(wert[nov], abs=1e-3)
    # Dieselbe Marke für das Korrekturprofil (``PvStunden.randluecke_tage``); der 02.11. ist voll gedeckt (Gegenprobe).
    from backend.services.energie_profil.pv_ist_heute import pv_stunden_der_tage

    p = await pv_stunden_der_tage(w.db, w.a.id, okt, nov2)
    await w.db.commit()
    assert {okt, nov} <= p.randluecke_tage and nov2 not in p.randluecke_tage, p.randluecke_tage
    # Etappe 1 Lauf 7 (HP-3): in «Tage des Zeitraums» der Prognosegüte trägt der 01.11. (Zeile, Lücke am Rand) den eigenen
    # Grund, sein Ertrag bleibt «—»; Gegenproben: der 31.10. (ganz ohne Zeile) bleibt «kein PV-Messwert», der 02.11. (voll
    # gedeckt) hat sein Ist. Güte und Kalender zählen keinen dieser Tage anders als vorher.
    from backend.api.routes.prognose_guete import get_guete

    gt = {t.datum: t for t in (await get_guete(w.a.id, tage=7, stand=None, db=w.db)).tage_liste}
    await w.db.commit()
    assert (gt[nov.isoformat()].grund, gt[nov.isoformat()].ist_kwh) == ("pv_randluecke", None), gt[nov.isoformat()]
    assert (gt[okt.isoformat()].grund, gt[okt.isoformat()].ist_kwh) == ("kein_ist", None), gt[okt.isoformat()]
    assert gt[nov2.isoformat()].ist_kwh is not None and gt[nov2.isoformat()].grund != "pv_randluecke"
    # Der Fehlerkalender nennt dieselben Gründe (dieselbe Menge ``pv_randluecke_tage(mit_wert=True)``), ohne Abweichung.
    from backend.api.routes.prognose_guete import get_guete_kalender

    kt = {t.datum: t for t in (await get_guete_kalender(w.a.id, tage=7, stand=None, quelle=None, db=w.db)).tage_liste}
    await w.db.commit()
    assert [(kt[d.isoformat()].grund, kt[d.isoformat()].abweichung_kwh) for d in (okt, nov)] == [
        ("kein_ist", None), ("pv_randluecke", None)], kt
    assert kt[nov2.isoformat()].grund != "pv_randluecke", kt[nov2.isoformat()]
    # «Stände eines Tages» nennt denselben Grund (eine Abfrage ``pv_randluecke_tage(mit_wert=True)`` für den Tag).
    from backend.api.routes.prognose_guete import get_staende

    st = {d: await get_staende(w.a.id, tag=d, db=w.db) for d in (okt, nov, nov2)}
    await w.db.commit()
    assert [(st[d].ist_kwh, st[d].ist_grund) for d in (okt, nov)] == [(None, "kein_ist"), (None, "pv_randluecke")], st
    assert st[nov2].ist_kwh is not None and st[nov2].ist_grund is None, st[nov2]
    await _hp1_monat_ohne_menge(w, bis, monkeypatch)
    # Ladung des Tages im Tag-Detail (Harte Regel Nr. 4): die Stundenzeilen des 01.11. tragen eine Leistungs-Serie der
    # Wallbox und eines E-Autos ohne Zähler (dieselbe Ladung, je 1,5 kWh je Stunde). Die Wallbox hat einen Zähler ⇒ keine
    # Füllung aus der Leistung, auch nicht über die Serie des Autos (Fachregel E-1) — der Tag bleibt «—».
    from sqlalchemy import select

    from backend.api.routes.energie_profil import tag as tag_route
    from backend.models.investition import Investition
    from backend.models.tages_energie_profil import TagesEnergieProfil

    w.db.add(Investition(id=9, anlage_id=w.a.id, typ="e-auto", bezeichnung="Auto", anschaffungsdatum=date(2024, 1, 1)))
    for r in (await w.db.execute(select(TagesEnergieProfil).where(
            TagesEnergieProfil.anlage_id == w.a.id, TagesEnergieProfil.datum == nov))).scalars().all():
        r.komponenten = {**(r.komponenten or {}), "wallbox_2": 1.5, "eauto_9": 1.5}
        flag_modified(r, "komponenten")
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    td = {d: await tag_route.get_tag_detail(w.a.id, datum=d, db=w.db) for d in (okt, nov, nov2)}
    assert [(td[d].emob_ladung_kwh is not None, td[d].emob_ladung_quelle) for d in (okt, nov2)] == [(True, "zaehler")] * 2
    assert (td[nov].emob_ladung_kwh, td[nov].emob_ladung_quelle, td[nov].emob_pv_anteil_prozent) == (None, None, None)
    # Karte «Heute» der E-Mobilität (Etappe 1, Lauf 2; HP-1, Nr. 4): die Wallbox-Zeile des Tags ohne Zeile trägt die Marke
    # «Ladezähler ohne Zeile» und keine Ladung — die Karte zeigt «—» statt der Live-Ladung (bis 18.12.2026 fiel die Zeile
    # ohne Wert weg, und die Karte zeigte die Ladung aus der Leistung). Gegenprobe: Tage mit Zeile tragen Ladung, keine Marke.
    wb = {d: next(z for z in td[d].emob_heute if z.typ == "wallbox") if any(z.typ == "wallbox" for z in td[d].emob_heute)
          else None for d in (okt, nov, nov2)}
    assert (wb[nov].ladung_kwh, wb[nov].zaehler_ohne_zeile) == (None, True), td[nov].emob_heute
    assert [(wb[d].ladung_kwh is not None, wb[d].zaehler_ohne_zeile) for d in (okt, nov2)] == [(True, None)] * 2
    # Deckt die Wallbox die Ladung am Tag nicht ab (Lab-Kopie 27.10.2026), verdrängt ihre Serie die des Autos trotzdem —
    # die Serie des Autos trägt dieselbe Ladung und füllt die Lücke nicht.
    echt_deckung = tag_route._emob_komp_und_deckung

    async def _deckt_nicht(*a):
        return (await echt_deckung(*a))[0], False
    monkeypatch.setattr(tag_route, "_emob_komp_und_deckung", _deckt_nicht)
    t = await tag_route.get_tag_detail(w.a.id, datum=nov, db=w.db)
    assert (t.emob_ladung_kwh, t.emob_ladung_quelle) == (None, None)

    # Gegenprobe: dieselbe Wallbox ohne Zähler (keine Zuordnung am Tag) fällt wie bisher auf die Leistung zurück (die
    # Wallbox-Serie verdrängt die des Autos, N-555).
    async def _ohne_zaehler(*_a):
        return frozenset()
    monkeypatch.setattr("backend.api.routes.energie_profil.serien._geraete_mit_zaehler_am_kanal_tag", _ohne_zaehler)
    t = await tag_route.get_tag_detail(w.a.id, datum=nov, db=w.db)
    assert (t.emob_ladung_kwh, t.emob_ladung_quelle) == (pytest.approx(34.5), "leistung")      # 23 Zeilen × 1,5, einmal


# ── E2 (N-815): Drift-Vergleich am Kalendertag ──────────────────────────────────────────────────────────────────────
#
# Welt der Messung B-M2 (``golden-master/funde-b-2026-11-22/test_mess_m2.py``): Wärmepumpe (Strom 2,5 kWh/h, Wärme 7,5),
# Wallbox (1,32), zwei PV-Felder; alle Statistiken beginnen um 19:00 des ersten Welttags. Gemessen am HEAD ``819a6fc92``:
# «WP: 3 Tag(e) weichen … ab (2026-10-27: 67,5 → 60,0)» — der erste Tag der Statistik und die beiden Tage um die Nachtstunde
# 27.10. 23–24 Uhr (10,0 kWh); Tag und HA-Kalendertag sind gleich, der Vergleichswert las [Vortag 23:00, 23:00).


def _wp_zuordnen(w, db):
    import json

    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.investition import Investition

    async def _los():
        db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", anschaffungsdatum=date(2024, 1, 1)))
        a = await P.anlage(w)
        m = json.loads(json.dumps(a.sensor_mapping))
        m["investitionen"]["4"]["felder"]["heizenergie_kwh"] = {"strategie": "sensor", "sensor_id": WPH}
        a.sensor_mapping = m
        flag_modified(a, "sensor_mapping")
        await db.commit()
        P.frisch(w)
    return _los()


async def _welt_wp(db, monkeypatch, wp_fn, *, start: datetime = datetime(2026, 10, 26, 19), von: datetime = P.START,
                   bis: datetime = datetime(2026, 10, 30, 3), wb_fn=lambda _e: 1.32, luecke_wp=None):
    monkeypatch.setitem(P.FELDER, "wp", ("4", "stromverbrauch_kwh", "inv:4:stromverbrauch_kwh", "waermepumpe_4"))
    v = P.ep(start)
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), P.WB: (v, wb_fn), WPS: (v, wp_fn),
              WPH: (v, lambda _e: 7.5)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC, "wb": P.WB, "wp": WPS}, mqtt=False)
    await _wp_zuordnen(w, db)
    if luecke_wp is not None:
        _ha_luecke(w, WPS, *luecke_wp)
    await P.betrieb_bis(w, von, bis)
    P.UHR.stelle(bis + timedelta(minutes=20))
    return w


def _nacht(*stunden: datetime, wert: float = 10.0, sonst: float = 2.5):
    nacht = {P.ep(s) for s in stunden}
    return lambda e: wert if e in nacht else sonst


async def _drift_komponente(w) -> list[str]:
    from backend.services.kanal import merken

    merken.invalidiere(w.a.id)
    return (await P.befunde(w)).get("drift_komponente", [])


async def _stundenwerte(w) -> list[str]:
    """«Ein Sensor je Feld», Abschnitt 4b (C1): an einem Kanal-Tag fragt der Daten-Checker «gespeicherte Stundenwerte = Home
    Assistant?» — die Tageswert-Prüfung (``drift_komponente``) vergleicht den Schlüssel dort nicht mehr, auch nicht gegen HAs
    Kalendertag (N-815, der zweite Rechenweg ist entfernt)."""
    from backend.services.kanal import merken

    merken.invalidiere(w.a.id)
    return (await P.befunde(w)).get("stundenwerte_weichen_von_ha_ab", [])


async def _spiegel_plus(w, key: str, ab: datetime, plus: float) -> None:
    """Der Spiegel trägt ab ``ab`` eine Summe, die HA nicht führt (N-790 «Spiegel veraltet nach ‹Summe anpassen›»)."""
    from backend.services.kanal import merken

    await w.db.execute(text("update kanal_statistik set sum = sum + :p where start_ts >= :t and kanal_id = "
                            "(select id from kanal where key = :k and anlage_id = :a)"),
                       {"p": plus, "t": P.ep(ab), "k": key, "a": w.a.id})
    await w.db.commit()
    merken.invalidiere(w.a.id)


async def test_e2_nachtlauf_und_erster_tag_der_statistik_kein_befund(db, monkeypatch, stehende_uhr):
    """Nachtlauf (27.10. 23–24 Uhr 10,0 kWh) und erster Tag der Statistik (26.10. ab 19:00): eedc zeigt je Tag HAs
    Kalendertag, der Vergleich nimmt denselben — kein Befund (am HEAD drei Tage)."""
    w = await _welt_wp(db, monkeypatch, _nacht(datetime(2026, 10, 27, 23)))
    tage = [date(2026, 10, d) for d in (26, 27, 28, 29)]
    s = await P.sichten(w, "wp", tage, OKT)
    assert {d: s["tage"][d] for d in tage} == {d: _ha_tag(w, WPS, d) for d in tage}
    assert (s["tage"][date(2026, 10, 27)], s["tage"][date(2026, 10, 28)]) == (67.5, 60.0)
    assert await _drift_komponente(w) == []


async def test_e2_echter_fehler_am_kanal_tag_bleibt_befund_mit_handgriff(db, monkeypatch, stehende_uhr):
    """N-790: der Spiegel der Wärmepumpe trägt am 28.10. ab 12:00 10 kWh mehr als HA — Befund mit «Aus Home Assistant neu
    übernehmen». Seit 4b (C1) nennt ihn «gespeicherte Stundenwerte weichen ab» mit der ersten Stunde (bis 4b: «WP: 1 Tag(e)
    … 2026-10-28: 70,0 → 60,0 kWh» über HAs Kalendertag)."""
    w = await _welt_wp(db, monkeypatch, _nacht(datetime(2026, 10, 27, 23)))
    await _spiegel_plus(w, "inv:4:stromverbrauch_kwh", datetime(2026, 10, 28, 12), 10.0)
    assert await _drift_komponente(w) == []
    (zeile,) = await _stundenwerte(w)
    assert "ab 28.10.2026 12:00 Uhr" in zeile, zeile
    assert "„Aus Home Assistant neu übernehmen“" in zeile


async def test_e2_bestandstag_und_gemischter_tag(db, monkeypatch, stehende_uhr):
    """Der Spiegel des WP-Stroms endet am 27.10. um 12:00 — seit 19.12.2026 bleibt die WP-Gruppe an den abgeschlossenen
    27.–29.10. beim Kanal (andauernde Lücke wie HA: der 27.10. mit dem Teilwert bis 12:00, der 28./29.10. ohne Wert; vorher
    Bestand), die E-Mobilität an denselben Tagen aus den Kanälen mit einem Nachtlauf der Wallbox (27.10. 23–24 Uhr
    10,0 kWh): die Wallbox vergleicht am Kalendertag (kein Befund). Eine falsche Tageszeile am 28.10. zeigt eedc an diesem
    Kanal-Tag nicht (kein Wert, nichts füllt) und vergleicht sie nicht (seit 4b (C1)); den Ausfall nennt «Zähler ohne
    Tageswerte» (vorher: Bestandstag, Befund «WP: 1 Tag(e) … 30,0 → 60,0 kWh»). Den Vergleich an einem Bestandstag deckt
    test_ein_sensor_je_feld_4b.py::test_4b_w11_drift_komponente_wirkt."""
    w = await _welt_wp(db, monkeypatch, lambda _e: 2.5, wb_fn=_nacht(datetime(2026, 10, 27, 23), sonst=1.32))
    await db.execute(text("delete from kanal_statistik where start_ts >= :t and kanal_id = "
                          "(select id from kanal where key = 'inv:4:stromverbrauch_kwh')"),
                     {"t": P.ep(datetime(2026, 10, 27, 12))})
    await db.commit()
    for d in (26, 27, 28, 29):
        await P.aggregiere(w, datetime(2026, 10, 30, 3, 20), date(2026, 10, d))
    from backend.services.energie_profil.kanal_stunden import kanal_gruppen_der_tage
    from backend.services.kanal import merken

    merken.invalidiere(w.a.id)
    gruppen = await kanal_gruppen_der_tage(db, w.a.id, date(2026, 10, 27), date(2026, 10, 29))
    await db.commit()
    assert all("emob" in gruppen[d] and "wp" in gruppen[d] for d in gruppen), gruppen
    assert await _drift_komponente(w) == []
    await db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, "
                          "'$.waermepumpe_4', 30.0) where datum = '2026-10-28'"))
    await db.commit()
    assert await _drift_komponente(w) == []
    assert (await P.sichten(w, "wp", [date(2026, 10, 28)], OKT))["tage"][date(2026, 10, 28)] is None
    (zeile,) = (await P.befunde(w)).get("zaehler_ohne_tageswerte", [])
    assert "an 2 Tagen" in zeile and "seit 28.10.2026" in zeile, zeile


async def test_e2_randstunde_fehlt_in_ha_kein_vergleich(db, monkeypatch, stehende_uhr):
    """HA führt die Zeile 27.10. 23:00 der Wärmepumpe nicht (ihre Menge steht in der Zeile 28.10. 00:00). Seit 4b (C1) fragt
    der Daten-Checker die gespeicherten Stunden gegen HA — die Randstunde spielt keine Rolle mehr: der Spiegel-Fehler ab
    28.10. 12:00 ist Befund (bis 4b: am 28. still, weil die Randstunde des Kalendertags fehlte; am 29. Befund)."""
    w = await _welt_wp(db, monkeypatch, lambda _e: 2.5,
                       luecke_wp=(datetime(2026, 10, 27, 23), datetime(2026, 10, 27, 23)))
    await _spiegel_plus(w, "inv:4:stromverbrauch_kwh", datetime(2026, 10, 28, 12), 10.0)
    await _spiegel_plus(w, "inv:4:stromverbrauch_kwh", datetime(2026, 10, 29, 12), 10.0)
    assert await _drift_komponente(w) == []
    (zeile,) = await _stundenwerte(w)
    assert "ab 28.10.2026 12:00 Uhr" in zeile, zeile


async def test_e2_letzter_tag_gestern_mit_einem_read_von_heute(db, monkeypatch, stehende_uhr):
    """Nachtlauf am letzten geprüften Tag (29.10. 23–24 Uhr, heute 30.10.): kein Befund. Seit 4b (C1) liest die Prüfung den
    Tag von heute nicht mehr nach (bis 4b: EIN zusätzlicher Read je Lauf für die Randstunde des Kalendertags)."""
    import backend.services.snapshot.lts_aggregator as lts
    from backend.services.daten_checker import DatenChecker
    from backend.services.kanal import merken

    w = await _welt_wp(db, monkeypatch, _nacht(datetime(2026, 10, 29, 23)))
    echt = lts.get_komponenten_tageskwh_lts
    gelesen: list[date] = []

    async def _gezaehlt(anlage, invs_by_id, datum, **kw):
        gelesen.append(datum)
        return await echt(anlage, invs_by_id, datum, **kw)
    monkeypatch.setattr(lts, "get_komponenten_tageskwh_lts", _gezaehlt)
    P.frisch(w)
    merken.invalidiere(w.a.id)
    erg = await DatenChecker(db)._check_datenquelle_drift(await P.anlage(w))
    await db.rollback()
    assert [e.code for e in erg if e.code != "drift_ok" and "WP" in e.meldung] == []
    assert gelesen.count(date(2026, 10, 30)) == 0 and len(gelesen) == len(set(gelesen)), gelesen


async def test_e2_kanal_tag_vor_einer_luecke_der_tageszeilen_liest_den_folgetag_einmal(db, monkeypatch, stehende_uhr):
    """Der 29.10. hat keine Tageszeile (die Schleife liest ihn nicht). Seit 4b (C1) liest die Prüfung keinen Folgetag mehr nach
    (bis 4b: Entscheid Master H-E2 (a), der 29.10. einmal): Reads je Tageszeile einer (26.–28.10.); der echte Spiegel-Fehler am
    28.10. ist Befund der Frage «gespeicherte Stundenwerte = Home Assistant?»."""
    import backend.services.snapshot.lts_aggregator as lts
    from backend.services.daten_checker import DatenChecker
    from backend.services.kanal import merken

    w = await _welt_wp(db, monkeypatch, _nacht(datetime(2026, 10, 27, 23)))
    await _spiegel_plus(w, "inv:4:stromverbrauch_kwh", datetime(2026, 10, 28, 12), 10.0)
    await db.execute(text("delete from tages_zusammenfassung where datum = '2026-10-29'"))
    await db.commit()
    echt = lts.get_komponenten_tageskwh_lts
    gelesen: list[date] = []

    async def _gezaehlt(anlage, invs_by_id, datum, **kw):
        gelesen.append(datum)
        return await echt(anlage, invs_by_id, datum, **kw)
    monkeypatch.setattr(lts, "get_komponenten_tageskwh_lts", _gezaehlt)
    P.frisch(w)
    merken.invalidiere(w.a.id)
    erg = await DatenChecker(db)._check_datenquelle_drift(await P.anlage(w))
    await db.rollback()
    assert not [e.meldung for e in erg if "weichen von HA-Statistics ab" in e.meldung]
    assert sorted(gelesen) == [date(2026, 10, d) for d in (26, 27, 28)], gelesen
    (zeile,) = await _stundenwerte(w)
    assert "ab 28.10.2026 12:00 Uhr" in zeile, zeile


@pytest.mark.parametrize("fall", ["herbst_25h", "fruehjahr_23h"])
async def test_e2_zeitumstellung(db, monkeypatch, stehende_uhr, fall):
    """Umstellungstag mit 25 bzw. 23 Stunden (Europe/Berlin 25.10.2026 / 29.03.2026) und ein Nachtlauf am Vortag: Tag =
    HAs Kalendertag, kein Befund. In anderen Zeitzonen ist es ein gewöhnlicher Tag — dieselben Aussagen gelten."""
    tag = date(2026, 10, 25) if fall == "herbst_25h" else date(2026, 3, 29)
    vortag = tag - timedelta(days=1)
    w = await _welt_wp(db, monkeypatch, _nacht(datetime.combine(vortag, datetime.min.time()).replace(hour=23)),
                       start=datetime.combine(vortag - timedelta(days=1), datetime.min.time()).replace(hour=19),
                       von=datetime.combine(vortag, datetime.min.time()),
                       bis=datetime.combine(tag + timedelta(days=2), datetime.min.time()).replace(hour=3))
    tage = [vortag, tag, tag + timedelta(days=1)]
    s = await P.sichten(w, "wp", tage, (tag.year, tag.month))
    assert {d: s["tage"][d] for d in tage} == {d: _ha_tag(w, WPS, d) for d in tage}
    stunden = (P.ep(_tagesbeginn(tag + timedelta(days=1))) - P.ep(_tagesbeginn(tag))) // P.STUNDE   # Berlin: 25 bzw. 23
    assert s["tage"][tag] == round(2.5 * stunden, 3)
    assert await _drift_komponente(w) == []
