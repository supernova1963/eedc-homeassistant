"""«Ein Sensor je Feld», Abschnitt 2r — Proben mit Sprengsatz zu den Entscheiden des Masters vom 26.11.2026 (Auftrag
`auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Nach Teil 2q»).

* **H53 = A — Löschen trifft genau dieses Feld, auch an Tagen mit EINEM gemeinsamen Tageswert je Gerät**
  (``services/feld_loeschen_geteilt.py``): «Daten vor der Änderung löschen» an Feld A ⇒ der Lauf bildet die Tageszeilen-Tage
  mit dem gemeinsamen Schlüssel des Geräts geprüft neu. Übernommen nur, wenn (a) das Gerät danach einen Wert hat und (b) kein
  anderer Wert des Tages sich ändert (Toleranz wie der Vergleich mit Home Assistant); sonst bleibt der Tag stehen, und das
  Ergebnis des Laufs sagt es.
* **H54 = A — ein Satz in der Vorschau** von «Werte eines Felds vor einem Zeitpunkt verwerfen», nur wo die erste Stunde ab dem
  Zeitpunkt nicht mitzählt (``verwerfen_vor_zeitpunkt._erste_stunde_fehlt``).
* **H57 = A — Toleranz des Vorschlags «gespeichert»** — seit N-847 (Entscheid Gernot 8.12.2026) ersetzt: der Vorschlag
  übersieht keinen Rücksprung mehr, er nimmt den Wert der Sicht; nur ein negatives Monatsergebnis nimmt ihn
  (``monatsabschluss/views._gespeicherter_wert``).

**Welt H53** (wie die Messung der Sitzung 2q, ``k2q/test_zz_k2q_p1.py``): Betrieb ab 27.10., Gerät 7 mit zwei Feldern
(``KLASSEN``), Kanalzeilen vor 29.10. 23:00 gelöscht und 27.–29.10. neu aggregiert ⇒ 27./28.10. sind Tageszeilen-Tage mit EINEM
Eintrag je Gerät, ab 30.10. Kanal-Tage. Löschen am 01.11. 10:20 über die Feld-Route («Keine», «Daten vor der Änderung
löschen»), danach ist der Lauf fertig (``P.laeufe``). Geprüft wird der 28.10.

Stehende Uhr, keine Zeitumstellung im Zeitraum; läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.
Schwesterdateien: test_ein_sensor_je_feld_2q.py, test_ein_sensor_je_feld_2p.py.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2i as I
import backend.tests.test_ein_sensor_je_feld_2j as J
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

D27 = date(2026, 10, 27)
TAGE = [D27, K.D28]


def _s(e):
    return {"strategie": "sensor", "sensor_id": e}


#: Klasse → (Typ, Parameter, {feld: (entity, rate je Stunde)}, Feld A, Schlüssel, vorher, nach dem Löschen am 28.10.)
KLASSEN = {
    "speicher_ladung": ("speicher", {}, {"ladung_kwh": ("sensor.x_l", 0.5), "entladung_kwh": ("sensor.x_e", 0.3)},
                        "ladung_kwh", "batterie_7", -4.8, 7.2),
    "speicher_entladung": ("speicher", {}, {"ladung_kwh": ("sensor.x_l", 0.5), "entladung_kwh": ("sensor.x_e", 0.3)},
                           "entladung_kwh", "batterie_7", -4.8, -12.0),
    "wp_heizen": ("waermepumpe", {"getrennte_strommessung": True},
                  {"strom_heizen_kwh": ("sensor.x_h", 0.7), "strom_warmwasser_kwh": ("sensor.x_w", 0.2)}, "strom_heizen_kwh",
                  "waermepumpe_7", 21.6, 4.8),
    "eauto_netz_neben_pv": ("e-auto", {}, {"ladung_pv_kwh": ("sensor.x_pv", 0.4), "ladung_netz_kwh": ("sensor.x_n", 0.6)},
                            "ladung_netz_kwh", "eauto_7", 24.0, 9.6),
    "eauto_pv_neben_netz": ("e-auto", {}, {"ladung_pv_kwh": ("sensor.x_pv", 0.4), "ladung_netz_kwh": ("sensor.x_n", 0.6)},
                            "ladung_pv_kwh", "eauto_7", 24.0, 14.4),
    "eauto_gesamt_neben_fahrverbrauch": ("e-auto", {}, {"ladung_kwh": ("sensor.x_g", 1.1), "verbrauch_kwh": ("sensor.x_v", 0.9)},
                                         "ladung_kwh", "eauto_7", 26.4, 21.6),
    "sonstiges_neuname": ("sonstiges", {"kategorie": "verbraucher"},
                          {"verbrauch_sonstig_kwh": ("sensor.x_s", 0.35), "verbrauch_kwh": ("sensor.x_a", 0.15)},
                          "verbrauch_sonstig_kwh", "sonstige_7", 8.4, 3.6),
    # A trägt nichts zum gemeinsamen Eintrag bei — der Tag bleibt, wie er war.
    "eauto_gesamt_neben_netz": ("e-auto", {}, {"ladung_kwh": ("sensor.x_g", 1.1), "ladung_netz_kwh": ("sensor.x_n", 0.6)},
                                "ladung_kwh", "eauto_7", 14.4, 14.4),
    "sonstiges_altname": ("sonstiges", {"kategorie": "verbraucher"},
                          {"verbrauch_sonstig_kwh": ("sensor.x_s", 0.35), "verbrauch_kwh": ("sensor.x_a", 0.15)},
                          "verbrauch_kwh", "sonstige_7", 8.4, 8.4),
}


async def welt(db, mp, klasse):
    from backend.models.investition import Investition

    typ, params, felder, *_r = KLASSEN[klasse]
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {K.PV: (v, lambda _e: 0.6), K.PVK: (v, lambda _e: 2.0), K.NB: (v, lambda _e: 0.9)}
    for e, r in felder.values():
        serien[e] = (v, lambda _e, r=r: r)
    w = await P.mach_welt(db, mp, serien, {"pv": K.PV, "pvk": K.PVK}, mqtt=False)
    db.add(Investition(id=7, anlage_id=w.a.id, typ=typ, bezeichnung="Gerät", parameter=params, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["7"] = {"felder": {f: _s(e) for f, (e, _r) in felder.items()}}
    a.sensor_mapping["basis"]["netzbezug"] = _s(K.NB)
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    mp.setattr("backend.core.database.get_session", w.sitzungen)
    mp.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, P.START, K.WECHSEL.replace(minute=0))
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(K.KANAL_AB)})
    await db.commit()
    for d in (D27, K.D28, K.D29):
        await P.aggregiere(w, K.WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(K.WECHSEL)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


async def loeschen(w, feld: str) -> tuple[dict, list[str]]:
    """«Daten vor der Änderung löschen» an Feld ``feld`` («Keine»), Lauf fertig; dazu die Ergebnis-Sätze der Fortschritts-Route."""
    from backend.api.routes.sensorwechsel import korrektur_lauf_stand

    r = await K.setzen(w, f"inv_energy_7_{feld}", {"quelle": "keine", "grund": "loeschen"})
    assert r.get("gespeichert") is True, r
    P.UHR.stelle(K.WECHSEL.replace(hour=K.WECHSEL.hour + 1))
    stand = await korrektur_lauf_stand(w.a.id, r["korrektur"][0]["lauf"], w.db)
    await w.db.rollback()
    P.frisch(w)
    return stand, list(stand.get("saetze") or [])


def _sprengsatz_ohne_neubildung(m) -> None:
    """Stand 2q: der Lauf bildet die gemeinsamen Tage nicht neu."""
    import backend.services.feld_loeschen_geteilt as G

    async def _keiner(*_a, **_k):
        return None
    m.setattr(G, "auftrag", _keiner)


def _sprengsatz_ohne_pruefung(m) -> None:
    """Die Regel ohne (a) und (b): jeder Neu-Aufbau wird übernommen (Regel C der Halt-Frage H53)."""
    import backend.services.feld_loeschen_geteilt as G

    m.setattr(G, "urteil", lambda *_a, **_k: G.NEU)


# ── H53: neu gebildet je Klasse ──────────────────────────────────────────────────────────────────────────────────────

FAELLE_NEU = [(k, "gebaut") for k in KLASSEN] + [(k, "ohne_neubildung") for k in
                                                 ("speicher_ladung", "wp_heizen", "eauto_netz_neben_pv", "sonstiges_neuname")]


@pytest.mark.parametrize("klasse, sprengsatz", FAELLE_NEU)
async def test_h53_gemeinsamer_tageswert_neu_gebildet(db, monkeypatch, stehende_uhr, klasse, sprengsatz):  # noqa: F811
    """Nach dem Löschen von Feld A zeigt der Tageszeilen-Tag 28.10. nur noch das andere Feld (Soll-Zahlen der 2q-Tabelle); trägt
    A nichts zum Eintrag bei, bleibt er. Das Ergebnis nennt die neu gebildeten Tage in Anwender-Sprache. Sprengsatz «ohne
    Neubildung» (Stand 2q) ⇒ der Tag zeigt weiter die Summe beider Felder."""
    _typ, _p, _f, fa, key, vorher, soll = KLASSEN[klasse]
    if sprengsatz == "ohne_neubildung":
        _sprengsatz_ohne_neubildung(monkeypatch)
    w = await welt(db, monkeypatch, klasse)
    vor = await K.sicht(w, key, TAGE)
    stand, saetze = await loeschen(w, fa)
    nach = await K.sicht(w, key, TAGE)
    print("2r H53 neu", klasse, sprengsatz, vor, nach, saetze)
    assert vor == {D27: vorher, K.D28: vorher}, vor
    if sprengsatz == "ohne_neubildung":
        assert nach[K.D28] == vorher and not saetze, (nach, saetze)
        return
    assert nach == {D27: soll, K.D28: soll}, nach
    assert stand["status"] == "fertig" and not [f for f in stand["fehler"] if f.get("tag")], stand
    if soll != vorher:          # E-Auto: die Welt trägt den Eintrag auch am 26. und 29.10. (Spanne und weitere Sätze)
        assert saetze[0].startswith("An ") and "(27.10.2026 … " in saetze[0], saetze
        assert "hat eedc den gemeinsamen Tageswert des Geräts neu gebildet — dort zählt jetzt nur noch «Gerät · " in saetze[0]
        assert "«Gerät · " in saetze[0] and "_7" not in " ".join(saetze), saetze


# ── H53: bleibt stehen (a) und (b) ───────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_pruefung"])
async def test_h53_bleibt_stehen_ohne_wert(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """(a) Speicher, Ladung gelöscht; Home Assistant führt die Entladung vor 29.10. 23:00 nicht mehr: der Neu-Aufbau gäbe dem
    Gerät am 28.10. keinen Wert — der Tag bleibt bei −4,8 (nicht «—»), das Ergebnis nennt ihn. Sprengsatz «ohne Prüfung» ⇒
    «—» (Datenverlust der Entladung, Nachmessung 4 P1)."""
    if sprengsatz == "ohne_pruefung":
        _sprengsatz_ohne_pruefung(monkeypatch)
    w = await welt(db, monkeypatch, "speicher_ladung")
    with w.svc._engine.begin() as c:
        c.execute(text("delete from statistics where metadata_id = :m and start_ts < :t"),
                  {"m": w.mids["sensor.x_e"], "t": P.ep(K.KANAL_AB)})
    _stand, saetze = await loeschen(w, "ladung_kwh")
    nach = await K.sicht(w, "batterie_7", TAGE)
    print("2r H53 (a)", sprengsatz, nach, saetze)
    if sprengsatz == "ohne_pruefung":
        assert nach[K.D28] is None, nach
        return
    assert nach == {D27: -4.8, K.D28: -4.8}, nach
    assert saetze == ["An 2 Tagen (27.10.2026 … 28.10.2026) bleibt der gemeinsame Tageswert stehen, wie er war: «Gerät · "
                      "Entladung» hätte dort danach keinen Wert, weder aus Home Assistant noch aus den gespeicherten "
                      "Zählerständen."], saetze


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_pruefung"])
async def test_h53_bleibt_stehen_andere_werte(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """(b) Speicher, Ladung gelöscht; Home Assistant führt den Netzbezug am 28.10. ab 12:00 um 5 kWh höher als gespeichert
    (21,6 → 26,6): das Neubilden änderte den Netzbezug des Tages — der Tag bleibt ganz, wie er war (Speicher −4,8, Netzbezug
    21,6). Sprengsatz «ohne Prüfung» ⇒ Speicher 7,2 und Netzbezug 26,6."""
    if sprengsatz == "ohne_pruefung":
        _sprengsatz_ohne_pruefung(monkeypatch)
    w = await welt(db, monkeypatch, "speicher_ladung")
    ab = P.ep(datetime(2026, 10, 28, 12))
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 5, state = state + 5 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[K.NB], "t": ab})
    w.summe[K.NB] = round(w.summe[K.NB] + 5, 6)
    vor_netz = await K.sicht(w, "netzbezug", TAGE)
    _stand, saetze = await loeschen(w, "ladung_kwh")
    nach = await K.sicht(w, "batterie_7", TAGE)
    netz = await K.sicht(w, "netzbezug", TAGE)
    print("2r H53 (b)", sprengsatz, vor_netz, nach, netz, saetze)
    assert vor_netz[K.D28] == 21.6, vor_netz
    if sprengsatz == "ohne_pruefung":
        assert nach[K.D28] == 7.2 and netz[K.D28] == 26.6, (nach, netz)
        return
    assert nach[K.D28] == -4.8 and netz[K.D28] == 21.6, (nach, netz)
    assert any(s.startswith("An 1 Tag (28.10.2026) bleibt der gemeinsame Tageswert stehen, wie er war: beim Neubilden hätten "
                            "sich dort andere Werte des Tages geändert.") for s in saetze), saetze


async def test_h53_vorschau_nennt_neubildung(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Die Vorschau des Dialogs sagt, dass eedc die gemeinsamen Tage neu bildet und wann ein Tag stehen bleibt — ohne Kennung
    und ohne die Wörter, die der Anwender nicht kennt."""
    w = await welt(db, monkeypatch, "speicher_ladung")
    p = await K.pruefen(w, "inv_energy_7_ladung_kwh", {"quelle": "keine"})
    saetze = (p.get("loeschen") or {}).get("saetze") or []
    treffer = [x for x in saetze if "nur einen gemeinsamen Tageswert gespeichert" in x]
    print("2r H53 Vorschau", treffer)
    assert len(treffer) == 1 and "eedc bildet diese Tage danach im Hintergrund neu" in treffer[0], saetze
    assert "«Gerät · Entladung»" in treffer[0] and "batterie_" not in treffer[0], treffer
    for wort in ("Rückhalt", "gehalten", "Regel-Null", "Grenze", "eingefroren", "Einzug", "Notbehelf", "Phase"):
        assert wort not in " ".join(saetze), (wort, saetze)


# ── H54: der Satz zur ersten Stunde ──────────────────────────────────────────────────────────────────────────────────

async def _vorschau(w, key: str, zp: str) -> list[str]:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan

    P.frisch(w)
    p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("verwerfen_vor_zeitpunkt"),
                                          params={"kanal": key, "zeitpunkt": zp}), w.db)
    await w.db.rollback()
    return list(p.warnings or [])


@pytest.mark.parametrize("sprengsatz", ["gebaut", "umgekehrt"])
@pytest.mark.parametrize("lage, zp, soll", [
    # Teil 2t (Q3): die Teilung trägt den Stand bei t (``kanal/lesen._teilung_sql``) — gemessen 19 von 19 bzw. 24 von 24 Stunden
    ("mqtt", "2026-11-02T05:00", False),          # bis 2s: 18 von 19 Stunden (True)
    ("ha_mit_zeile", "2026-10-31T00:00", False),  # bis 2s: 23 von 24 Stunden (True)
    ("ha_mit_zeile", "2026-10-28T05:00", False),  # Tageszeilen-Tag ohne Kanalzeilen davor: 18 von 18 Stunden
])
async def test_h54_satz_erste_stunde(db, monkeypatch, stehende_uhr, lage, zp, soll, sprengsatz):  # noqa: F811
    """Der Satz «Die erste Stunde ab diesem Zeitpunkt zählt nicht mit, …» steht genau dort, wo die erste Stunde fehlt.
    Sprengsatz «umgekehrt» (``_erste_stunde_fehlt`` verneint) ⇒ der Satz fehlt bzw. steht falsch."""
    import backend.services.verwerfen_vor_zeitpunkt as VZ

    if sprengsatz == "umgekehrt":
        echt = VZ._erste_stunde_fehlt

        async def _um(*a, **k):
            return not await echt(*a, **k)
        monkeypatch.setattr(VZ, "_erste_stunde_fehlt", _um)
    if lage == "mqtt":
        w = await P.mach_welt(db, monkeypatch, {}, {}, mqtt=True, live=False, mqtt_neu=None)
        await P._bis_zum_wechsel(w, P.T0)
        key = P.NETZ_KEY
    else:
        w = await K.welt(db, monkeypatch)
        await I.keine_bis_ende(w, J.WB_FID)
        key = J.WB_KEY
    saetze = await _vorschau(w, key, zp)
    print("2r H54", lage, zp, sprengsatz, saetze[:1])
    da = VZ.SATZ_ERSTE_STUNDE in " ".join(saetze)
    assert da is (soll if sprengsatz == "gebaut" else not soll), saetze
    assert "Home Assistant" not in VZ.SATZ_ERSTE_STUNDE


# ── H57: Toleranz des Vorschlags «gespeichert» ───────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_toleranz"])
@pytest.mark.parametrize("rueckgang, alt", [(1e-12, True), (1e-3, False)])  # alt = Vorschlag unter der Regel bis N-847 (die Ids führt die Nacht-Liste)
async def test_h57_vorschlag_gespeichert_mit_toleranz(db, monkeypatch, stehende_uhr, rueckgang, alt, sprengsatz):  # noqa: F811
    """Wallbox ohne Sensor-Vorschlag, Oktober: eine Kanalstunde (30.10. 09:00) fällt um ``rueckgang`` unter die Vorstunde.
    N-847 (Entscheid Gernot 8.12.2026, ersetzt hier H57 = A vom 26.11.): Rundungsrauschen (1e-12, Lab Anl. 5: −7,39·10⁻¹³)
    und ein Rückgang von 0,001 kWh (Lab Anl. 1: −0,001/−0,003; bis N-847 ohne Vorschlag) lassen den Vorschlag «gespeichert»
    stehen — Fehler der Datenbasis nennt der Daten-Checker. Sprengsatz «alte Regel» (Stand 2r: ein Rücksprung über
    ``TOLERANZ_KWH`` nimmt die Antwort; der Name «ohne_toleranz» bleibt, die Nacht-Liste führt ihn) ⇒ der Rückgang 0,001
    nimmt ihn, das Rauschen nicht."""
    from backend.tests.test_ein_sensor_je_feld_2p import _alte_regel_p6a

    if sprengsatz == "ohne_toleranz":
        await _alte_regel_p6a(monkeypatch)
    J.ohne_ha_vorschlag(monkeypatch)
    w = await K.welt(db, monkeypatch)
    t = P.ep(datetime(2026, 10, 30, 9))
    kid = (await w.db.execute(text("select id from kanal where anlage_id = :a and key = :k"),
                              {"a": w.a.id, "k": J.WB_KEY})).scalar_one()
    vorher = (await w.db.execute(text("select sum from kanal_statistik where kanal_id = :k and start_ts = :t"),
                                 {"k": kid, "t": t - P.STUNDE})).scalar_one()
    await w.db.execute(text("update kanal_statistik set sum = :s, state = :s where kanal_id = :k and start_ts = :t"),
                       {"s": vorher - rueckgang, "k": kid, "t": t})
    await w.db.commit()
    okt = await I.vorschlaege(w, 2026, 10, 2, "ladung_kwh")
    print("2r H57", rueckgang, sprengsatz, okt)
    da = any(q.startswith("gespeichert") for q, *_r in okt)
    assert da is (True if sprengsatz == "gebaut" else alt), okt
    # NM-7: nicht nur vorhanden — der Wert ist die Summe der Zählerstände des Monats (netto: der Rückgang einer Stunde
    # holt die Folgestunde wieder ein), gerundet wie der Vorschlag.
    soll = round(w.ha_summe(K.WB, datetime(2026, 10, 1), datetime(2026, 11, 1)), 1)
    gesp = [wert for q, wert, *_r in okt if q.startswith("gespeichert")]
    print("2r H57 Wert", gesp, soll)
    assert gesp == ([soll] if da else []), (gesp, soll)
