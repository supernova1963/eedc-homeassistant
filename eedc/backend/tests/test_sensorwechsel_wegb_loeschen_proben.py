"""Sensorwechsel Weg B, Bau-Sitzung B1 (Bauplan Nr. 176–180) — Proben zu «Daten vor der Änderung löschen» und zur Lese-Regel
«Anfangsstand 0 am Beginn einer HA-Statistik».

**Welt** (wie die Messung der Stufe A2, ``golden-master/sensorwechsel-saat/wegb/``, kürzer): Anlage 10 kWp mit drei HA-Feldern —
Feld B = PV-Modul 1 (``sensor.alt`` 0,6 kWh/h), Kontroll-PV Modul 3 (2,0) und Wallbox (1,32) — und einem MQTT-Feld Netzbezug
(Rohstände alle 15 min, 0,9 kWh/h), Raten unter dem Plausibilitätsdeckel; HA-Attrappe (``ha_lts_helfer``, eine Zeile erst, wenn
ihre Stunde vorbei ist), stehende Uhr, echter Stundenlauf zu :05 (Reihe, Kanal, Nachfüllen wie der Scheduler, offene Läufe),
Tagesabschluss 00:15 und Self-Healing 02:15; Monatsabschluss Oktober gespeichert; Wechsel **mitten im Monat** (04.11. 10:20) über
die echte Feld-Route mit ``grund = loeschen``. Gelesen wird über die Routen der Oberfläche (Tageswerte, Monatssicht, «Aus HA
laden», Monatsabschluss-Vorschlag) und den Daten-Checker.

**Soll** (Tabelle A2, Halt-Kriterium der Sitzung): der Tag der ersten HA-Zeile des neuen Sensors = HA; der Monat in Monatssicht,
«Aus HA laden» und Vorschlag dreimal gleich = HA; die anderen Felder = HA (auch mittags am Tag des Wechsels); Kanal-Deckung an
jedem Tag; kein neuer Befund außer der Auskunft ``daten_vor_aenderung_geloescht``; der gespeicherte Oktober bleibt. Lagen: junger
Sensor, Sensor ab dem Vormonat, Sensor ab Beginn, zwei Vorquellen (A «bleiben» B, dann «löschen» auf C), Monatserster, Sensor
ab der laufenden Stunde, nur dieses Feld (F2: bewusst leere Tage ohne Befund), MQTT-Feld; dazu (a) importierte Statistik (erste
Zeile ``sum`` 1 000 — eedc zeigt denselben Sprung wie HA, kein Befund nennt ihn: benannte Grenze), (b) Home Assistant im
Augenblick von «löschen» nicht erreichbar (die Geschichte kommt mit dem nächsten Stundenlauf), (c) MQTT-Feld allein (sichtbare
Netz-Tageswerte).

Die Datei liest keine Wanduhr (stehende Uhr) und läuft auch mit ``TZ=Pacific/Auckland`` und ``TZ=UTC`` (keine Zeitumstellung im
Zeitraum der Welt).

Schwesterdateien: test_sensorwechsel_labk_proben.py (Welt mit HA-Attrappe), test_sensorwechsel_u3b_proben.py (MQTT),
test_werkbank_verwerfen_kommt_nicht_zurueck.py (Platzhalter nur bei «löschen»: die Werkbank bleibt ein Halt fürs Nachfüllen),
test_ha_lts_monatswerte_lookup.py (Regel «Anfangsstand 0» am HA-Monatsleser), test_kanal_lesen.py.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from backend.tests.welt_stundenlauf import (  # noqa: F401 — Welt-Helfer (Test-Index Stufe 3)
    ALT,
    FELDER,
    NETZ_FID,
    NETZ_KEY,
    NETZ_MK,
    PVC,
    START,
    STUNDE,
    T0,
    UHR,
    WB,
    _bis_zum_wechsel,
    _nach_dem_wechsel,
    _pruefe_soll,
    _tage,
    _welt_der_lage,
    befunde,
    betrieb_bis,
    ep,
    gespeichert_okt,
    loeschen,
    mach_welt,
    netz_tage,
    sichten,
    stehende_uhr,
)


@pytest.mark.parametrize("lage", ["jung", "vormonat", "ab_beginn", "zwei_vorquellen", "monatserster", "laufende_stunde"])
async def test_loeschen_tag_und_monat_wie_ha_andere_felder_unberuehrt(db, monkeypatch, stehende_uhr, lage):
    w, T, e_neu, neu = await _welt_der_lage(db, monkeypatch, lage)
    okt = await _bis_zum_wechsel(w, T, vorquellen=lage == "zwei_vorquellen")
    p, r = await loeschen(w, T, "inv_energy_1_pv_erzeugung_kwh", quelle="ha_app", entity_id=neu)
    assert p["grund_erforderlich"] and p["loeschen"]["monate"] == ["2026-10"]
    assert [x["art"] for x in r["korrektur"]] == ["loeschen"]
    # gelöscht: die Zählerstände des Schlüssels vor dem Wechsel und seine Wechsel-Zeilen (auch die von «bleiben»)
    for sql in ("select count(*) from sensor_snapshots where sensor_key = :k and zeitpunkt < :t",
                "select count(*) from zuordnung_wechsel where sensor_key = :k"):
        assert (await w.db.execute(text(sql), {"k": FELDER["pv"][2], "t": T})).scalar_one() == 0, sql
    await _nach_dem_wechsel(w, T)
    erg = await _pruefe_soll(w, T, e_neu, neu, okt)
    # nur dieses Feld ist gelöscht: vor der ersten HA-Zeile des neuen Sensors «—»
    vortag = e_neu.date() - timedelta(days=1)
    if lage != "ab_beginn" and vortag >= START.date():
        assert (await sichten(w, "pv", [vortag], (vortag.year, vortag.month)))["tage"][vortag] is None


async def test_loeschen_junger_sensor_zahlen_der_tabelle(db, monkeypatch, stehende_uhr):
    """Die Zahlen der Tabelle A2 (Lage «jung»): Tag des Wechsels 6,4 (16 Stunden zu 0,4 ab 08:00, die erste zählt ab 0 wie HA),
    Monat 7,6 in drei Sichten; mittags am Tag des Wechsels die anderen Felder wie HA."""
    w, T, e_neu, neu = await _welt_der_lage(db, monkeypatch, "jung")
    okt = await _bis_zum_wechsel(w, T)
    await loeschen(w, T, "inv_energy_1_pv_erzeugung_kwh", quelle="ha_app", entity_id=neu)
    mittag = await _nach_dem_wechsel(w, T, mittag=True)
    assert mittag["mittag"] == {"pv": 1.6, "pvk": 24.0, "wb": 15.84}
    assert (mittag["mittag_ha"][neu], mittag["mittag_ha"][PVC], mittag["mittag_ha"][WB]) == (1.6, 24.0, 15.84)
    erg = await _pruefe_soll(w, T, e_neu, neu, okt)
    pv = erg["bild"][("pv", (2026, 11))]
    assert (pv["tage"][T.date()], pv["monatssicht"], pv["aus_ha_laden"], pv["vorschlag"]) == (6.4, 7.6, 7.6, 7.6)
    meldung, details = erg["befunde"]["daten_vor_aenderung_geloescht"][0].split(" || ")
    assert meldung == "PV Feld – PV-Erzeugung: Daten vor dem 04.11.2026 10:20 Uhr gelöscht"
    assert "Home Assistant führt den neuen Sensor seit dem 04.11.2026 08:00 Uhr" in details
    assert "Der 04.11.2026 ist für dieses Feld deshalb nicht vollständig: eedc zählt ihn, wie Home Assistant, erst ab 08:00 Uhr." \
        in details
    assert "Für 10/2026 ist ein Monatswert gespeichert. Was dort eingetragen ist, bleibt, wie es ist; was eedc aus den Tagen bildet (Überschuss, Defizit, Vollzyklen, Performance Ratio, Spitzen-Netzbezug), bildet es neu." in details


async def test_f2_nur_dieses_feld_bewusst_leere_tage_ohne_befund(db, monkeypatch, stehende_uhr):
    w, T, e_neu, neu = await _welt_der_lage(db, monkeypatch, "nur_ein_feld")
    okt = await _bis_zum_wechsel(w, T)
    await loeschen(w, T, "inv_energy_1_pv_erzeugung_kwh", quelle="ha_app", entity_id=neu)
    await _nach_dem_wechsel(w, T)
    s = await sichten(w, "pv", _tage(T, e_neu), (2026, 11))
    assert (s["tage"][T.date()], s["monatssicht"], s["aus_ha_laden"], s["vorschlag"]) == (6.4, 7.6, 7.6, 7.6)
    assert s["tage"][T.date() - timedelta(days=1)] is None
    b = await befunde(w)
    assert "tage_ohne_kanal_deckung" not in b and len(b["daten_vor_aenderung_geloescht"]) == 1
    from backend.services.kanal.bilanz_leser import GRUND_BEWUSST_LEER, bewusst_leere_tage, tage_bilanz

    leer = await bewusst_leere_tage(w.db, w.a.id, [START.date() + timedelta(days=i) for i in range(8)])
    assert leer == {START.date() + timedelta(days=i) for i in range(8)}
    tb = await tage_bilanz(w.db, w.a.id, START.date() + timedelta(days=1), START.date() + timedelta(days=1))
    assert tb[START.date() + timedelta(days=1)].wahl.gruende.get("") == GRUND_BEWUSST_LEER
    assert await gespeichert_okt(w) == okt


async def test_a_importierte_statistik_zeigt_den_sprung_wie_ha(db, monkeypatch, stehende_uhr):
    """(a) Die erste Zeile der neuen Statistik trägt ``sum`` 1 000 (importiert): Tag, Monatssicht, «Aus HA laden» und Vorschlag
    zählen sie ab dem Anfangsstand 0 — wie HA. Seit Fund-Päckchen B (22.11.2026) nennt «Zählerstand springt» die erste Stunde
    (Fall «Beginn nicht bei 0»; bis dahin kein Befund, benannte Grenze 2)."""
    w, T, e_neu, neu = await _welt_der_lage(db, monkeypatch, "import_1000")
    okt = await _bis_zum_wechsel(w, T)
    p, _r = await loeschen(w, T, "inv_energy_1_pv_erzeugung_kwh", quelle="ha_app", entity_id=neu)
    assert p["stand_neu"] == 6000.8                        # der Dialog zeigt den Stand der neuen Quelle (Summe + H.STAND_VERSATZ)
    await _nach_dem_wechsel(w, T)
    # Bis Abschnitt 4a nannte die Drift-Prüfung den Tag — ihr LTS-Tagesweg verwarf die Stunde mit 1 000 kWh als unplausibel
    # (PV 1.054,4 → HA 53,6), obwohl Tagesansicht und Monat sie wie HAs Energie-Dashboard zählen. Seit «Ein Sensor je Feld»
    # (Abschnitt 4a/4b: Vergleich je Feld mit dem zugeordneten Sensor, Frage «Tageszeile = Neu-Aufbau?») stimmt die Prüfung mit
    # der Sicht überein und nennt den Tag nicht mehr (gemessen 27.11.2026: Tag 1 006,4 = HA, kein ``drift_tag``); den Sprung
    # nennt «Zählerstand springt».
    erg = await _pruefe_soll(w, T, e_neu, neu, okt, drift_tage=(), erwartet=("ha_zaehlerstand_springt",))
    assert "+1.000,4 kWh (Stand 0,0 → 1.000,4, die Statistik beginnt mit diesem Stand statt bei 0)" in \
        erg["befunde"]["ha_zaehlerstand_springt"][0]
    pv = erg["bild"][("pv", (2026, 11))]
    assert (pv["tage"][T.date()], pv["monatssicht"], pv["aus_ha_laden"], pv["vorschlag"]) == (1006.4, 1007.6, 1007.6, 1007.6)


async def test_b_ha_nicht_erreichbar_die_geschichte_kommt_mit_dem_naechsten_stundenlauf(db, monkeypatch, stehende_uhr):
    """(b) Ist Home Assistant im Augenblick von «löschen» nicht erreichbar, löscht eedc trotzdem; der Lauf bleibt offen
    (Füllen gescheitert), der nächste Stundenlauf holt die Geschichte des neuen Sensors (Nachfüllen), der Lauf endet."""
    from backend.services.ha_statistics_service import HAStatisticsService
    from backend.services.zuordnung_wechsel import korrektur_lauf

    w, T, e_neu, neu = await _welt_der_lage(db, monkeypatch, "ha_weg")
    okt = await _bis_zum_wechsel(w, T)
    echt = HAStatisticsService.is_available
    monkeypatch.setattr(HAStatisticsService, "is_available", property(lambda self: False))
    await loeschen(w, T, "inv_energy_1_pv_erzeugung_kwh", quelle="ha_app", entity_id=neu)
    lauf = (await w.db.execute(text("select key from settings where key like 'korrektur_lauf:%'"))).scalar_one()
    z = await korrektur_lauf.stand(w.db, lauf[len(korrektur_lauf.PRAEFIX):])
    assert z["status"] == korrektur_lauf.LAEUFT and korrektur_lauf.fuellen_offen(z)
    monkeypatch.setattr(HAStatisticsService, "is_available", echt)
    await _nach_dem_wechsel(w, T)
    z = await korrektur_lauf.stand(w.db, lauf[len(korrektur_lauf.PRAEFIX):])
    assert z["status"] == korrektur_lauf.FERTIG and not korrektur_lauf.fuellen_offen(z)
    erg = await _pruefe_soll(w, T, e_neu, neu, okt)
    assert erg["bild"][("pv", (2026, 10))]["monatssicht"] == 16.0          # 30.10. ab 08:00 (6,4) + 31.10. (9,6)


async def test_mqtt_feld_beginnt_mit_dem_ersten_stand_danach(db, monkeypatch, stehende_uhr):
    """MQTT-Feld in einer Anlage mit HA-Feldern: «löschen» beim Wechsel Standard → Gateway (neuer Zähler ab 0) — Kanal, Stände
    und Rohstände des Schlüssels vor dem Wechsel sind weg, der Kanal beginnt mit dem ersten Stand danach; die HA-Felder bleiben."""
    w = await mach_welt(db, monkeypatch, {ALT: (ep(START) - 5 * STUNDE, lambda _e: 0.6),
                                          PVC: (ep(START) - 5 * STUNDE, lambda _e: 2.0)},
                        {"pv": ALT, "pvk": PVC}, mqtt=True, mqtt_neu=T0)
    await _bis_zum_wechsel(w, T0)
    p, r = await loeschen(w, T0, NETZ_FID, quelle="mqtt_gateway", quell_topic="neu/zaehler/netz")
    assert p["grund_erforderlich"] and r["korrektur"][0]["art"] == "loeschen"
    for sql in ("select count(*) from sensor_snapshots where sensor_key = :k and zeitpunkt < :t",
                "select count(*) from mqtt_energy_snapshots where energy_key = :m and timestamp < :t",
                "select count(*) from kanal_statistik s join kanal k on k.id = s.kanal_id where k.key = :k"):
        assert (await w.db.execute(text(sql), {"k": NETZ_KEY, "m": NETZ_MK, "t": T0})).scalar_one() == 0, sql
    await _nach_dem_wechsel(w, T0)
    kanal = (await w.db.execute(text("select min(s.start_ts) from kanal_statistik s join kanal k on k.id = s.kanal_id "
                                     "where k.key = :k"), {"k": NETZ_KEY})).scalar_one()
    assert datetime.fromtimestamp(kanal) == T0.replace(minute=0)
    s = await sichten(w, "pv", [T0.date()], (2026, 11))
    assert s["tage"][T0.date()] == w.ha_summe(ALT, datetime.combine(T0.date(), datetime.min.time()),
                                              datetime.combine(T0.date() + timedelta(days=1), datetime.min.time()))
    assert "daten_vor_aenderung_geloescht" in await befunde(w)


async def test_c_mqtt_feld_allein_sichtbare_netz_tageswerte(db, monkeypatch, stehende_uhr):
    """(c) Nur das MQTT-Feld ist zugeordnet (die Tagesansicht zeigt den Netzbezug): nach «löschen» zeigen die Tage davor «—»,
    der Tag des Wechsels zählt ab dem ersten gespeicherten Stand der neuen Quelle (wie jede neue MQTT-Zuordnung: Rohstände
    ab 10:20 von 0, gespeicherte Stände ab 11:00 ⇒ seit Fund-Päckchen D 11:00 … 24:00 = 13 × 0,9, Kalendertag aus dem Kanal),
    der Folgetag bis 03:00 wie ohne Wechsel."""
    w = await mach_welt(db, monkeypatch, {}, {}, mqtt=True, live=False, mqtt_neu=T0)
    await _bis_zum_wechsel(w, T0)
    tage = [T0.date() - timedelta(days=1), T0.date(), T0.date() + timedelta(days=1)]
    assert (await netz_tage(w, tage))[tage[0]] == 21.6
    await loeschen(w, T0, NETZ_FID, quelle="mqtt_gateway", quell_topic="neu/zaehler/netz")
    await _nach_dem_wechsel(w, T0)
    # Fund-Päckchen D (R-D1, 22.11.2026): der Tag des Wechsels ist seitdem ein Kanal-Tag — der erste gespeicherte Stand der
    # neuen Quelle (11:00) ist der Anfangsstand, gezählt bis zum Ende des Kalendertags: 11:00 … 24:00 = 13 × 0,9 = 11,7. Bis
    # dahin las der Tag den Bestand mit dem Fenster bis 23:00 (12 × 0,9 = 10,8).
    assert await netz_tage(w, tage) == {tage[0]: None, tage[1]: 11.7, tage[2]: 2.7}
    b = await befunde(w)
    meldung, details = b["daten_vor_aenderung_geloescht"][0].split(" || ")
    assert meldung == "Netzbezug: Daten vor dem 04.11.2026 10:20 Uhr gelöscht"
    # WEGB-K (Nachmessung B3): «die neue Quelle» statt «der neue Sensor», die Zeit des ersten gespeicherten Stands (11:00), nicht
    # die volle Stunde davor (10:00, Beginn der ersten Kanal-Zeile = Nullpunkt)
    assert "als wäre die neue Quelle von Anfang an zugeordnet." in details
    assert ("eedc zählt die neue Quelle ab ihrem ersten gespeicherten Zählerstand am 04.11.2026 11:00 Uhr; davor zeigt das Feld "
            "«—»." in details)


async def test_dialog_zwei_antworten_und_kein_verwerfen(db, monkeypatch, stehende_uhr):
    """Der Abfrage-Vertrag: «löschen» und «bleiben»; «korrektur» (verwerfen) ist an der Feld-Route kein Grund mehr (400),
    ohne Antwort 422 mit dem Satz, der beide Antworten nennt. «Der neue Sensor zählt ab» gibt es nicht mehr («Ein Sensor je
    Feld», Abschnitt 3: kein Feld im Body)."""
    from fastapi import HTTPException

    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle

    w, T, _e_neu, neu = await _welt_der_lage(db, monkeypatch, "jung")
    await betrieb_bis(w, START, START + timedelta(days=1))
    UHR.stelle(START + timedelta(days=1, hours=1, minutes=20))
    w.ha_bis(ep(START + timedelta(days=1)))
    fid = "inv_energy_1_pv_erzeugung_kwh"
    assert "falsch_seit" not in QuelleSetRequest.model_fields and "zaehlt_ab" not in QuelleSetRequest.model_fields
    for body, status, satz in (
        ({"grund": "korrektur"}, 400, "Unbekannter Grund: korrektur"),
        ({}, 422, "Sag eedc, ob die bisherigen Werte bleiben oder die Daten vor der Änderung gelöscht werden."),
    ):
        with pytest.raises(HTTPException) as e:
            await set_feld_quelle(w.a.id, fid, QuelleSetRequest(quelle="ha_app", entity_id=neu, **body), w.db)
        await w.db.rollback()
        assert e.value.status_code == status, (body, e.value.detail)
        assert satz is None or satz in str(e.value.detail), (body, e.value.detail)
    # Vollbackup S6 (Frage 7): der letzte Satz zu «löschen» nennt den Rückweg aus einem Vollbackup von vorher.
    from backend.services import feld_loeschen

    angaben = await feld_loeschen.angaben(w.db, w.a.id, {"art": "ha"}, None, START + timedelta(days=1))
    await w.db.rollback()
    assert angaben["saetze"][-1] == ("Das lässt sich nicht rückgängig machen — außer aus einem Vollbackup, das vor der Änderung "
                                     "entstanden ist."), angaben["saetze"]


def test_put_monatsdaten_leerer_netzbezug_ist_422_nicht_typeerror():
    """Bauplan Nr. 178 (Kleineres): ``PUT /monatsdaten/{id}`` mit ``netzbezug_kwh: null`` endete in ``TypeError`` beim Ableiten
    (``gesamtverbrauch_kwh``) — jetzt lehnt das Schema ab (FastAPI antwortet 422); ein nicht gesendetes Feld bleibt erlaubt."""
    from pydantic import ValidationError

    from backend.api.routes.monatsdaten import MonatsdatenUpdate

    for feld in ("netzbezug_kwh", "einspeisung_kwh"):
        with pytest.raises(ValidationError, match="kann nicht leer sein"):
            MonatsdatenUpdate(**{feld: None})
    assert MonatsdatenUpdate(notizen="x").model_dump(exclude_unset=True) == {"notizen": "x"}
    assert MonatsdatenUpdate(netzbezug_kwh=0.0).netzbezug_kwh == 0.0
