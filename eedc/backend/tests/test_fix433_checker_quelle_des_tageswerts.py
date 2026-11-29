"""Fix 4.3.3 (24.11.2026), F1 — seit «Ein Sensor je Feld» (L5, Abschnitt 4a, 27.11.2026): der Daten-Checker vergleicht je
Feld mit dem **zugeordneten Sensor**, an jedem Tag (``daten_checker/datenquelle/ha_vergleich.py``).

Anlass (Produktiv-Anlage nach dem Update auf 4.3.2): die Wallbox hatte zwei Quellen im HA-Spiegel (bis 18.10.2026 der alte
Zähler mit einer Lücke am 05.10., danach ein neuer Zähler in Wh mit eigener Vorgeschichte). Bis L5 las der Vergleich an
Kanal-Tagen «den Sensor, der am Tag galt»; seit «Ein Sensor je Feld» übernimmt eedc die Werte des zugeordneten Sensors für die
ganze Zeit seiner Statistik (Einzug, L1) — Sicht und Vergleich lesen denselben Sensor, ein früherer Sensor wird nie mehr
gelesen (M2, M3).

**Welt** (``test_sensorwechsel_wegb_loeschen_proben``: HA-Attrappe, stehende Uhr, echte Stundenläufe): Wallbox zuerst an
``sensor.wb`` (kWh, 1,32 kWh/h) mit einer Lücke in HA vom 28.10. 22:00 bis 30.10. 07:00, daneben ``sensor.wb_neu`` (Wh,
1 100 Wh/h) mit eigener Geschichte seit Weltbeginn. Am 01.11. 10:20 zeigt die Zuordnung auf den neuen Zähler — **ohne**
verzeichneten Wechsel (so wie die Produktiv-Anlage vor «Sensorwechsel mit Grund»). Betrieb bis 03.11. 03:00.

Proben:

* nach dem Wechsel trägt der Kanal nur den neuen Zähler; Sicht und Vergleich zeigen an jedem Tag dessen Werte (26,4) — kein
  Befund an der Wallbox, auch nicht am 29.10. (Lücke des alten Zählers);
* eine echte Abweichung am zugeordneten Sensor (HA ändert den 31.10. nach dem Spiegeln) wird gemeldet, und ihre Aktion
  «Aus Home Assistant neu übernehmen» beseitigt sie;
* je Feldart dieselben zwei Fälle (Nachtrag unten) und die Ablehnung der Werkbank in der Statistik (E1).

Die Datei liest keine Wanduhr und läuft mit ``TZ=Pacific/Auckland`` und ``TZ=UTC`` (keine Zeitumstellung im Zeitraum).

Schwesterdateien: test_funde_e.py (Kalendertag an Kanal-Tagen, N-815), test_funde_c.py (Knopf an der E-Mobilität),
test_sensorwechsel_s2_b0_rest.py (verzeichnete Wechsel an den Lesern), test_sensorwechsel_wegb_k_proben.py
(``test_r2_bleiben_drift_tage_wie_vorher``: eingefrorene Zeit und Tag von T1 werden nicht verglichen, L5).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401 — Fixture

WB_NEU = "sensor.wb_neu"
WECHSEL = datetime(2026, 11, 1, 10, 20)
ENDE = datetime(2026, 11, 3, 3)
LUECKE = (datetime(2026, 10, 28, 22), datetime(2026, 10, 30, 7))
WB_BEFUNDE = ("drift_komponente", "tageswerte_fehlen_tag", "tageswerte_fehlen_tage", "stundenwerte_weichen_von_ha_ab")


def _tag(d: date) -> tuple[datetime, datetime]:
    return datetime.combine(d, datetime.min.time()), datetime.combine(d + timedelta(days=1), datetime.min.time())


async def _welt(db, monkeypatch):
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), P.WB: (v, lambda _e: 1.32),
              WB_NEU: (v, lambda _e: 1100.0)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC, "wb": P.WB}, mqtt=False)
    with w.svc._engine.begin() as c:                         # der neue Zähler führt Wh (wie die Produktiv-Anlage)
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[WB_NEU]})
    echt = w.ha_bis

    def ha_bis(b: int) -> None:                              # HA führt den alten Zähler in der Lücke nicht
        echt(b)
        with w.svc._engine.begin() as c:
            c.execute(text("delete from statistics where metadata_id = :m and start_ts between :a and :b"),
                      {"m": w.mids[P.WB], "a": P.ep(LUECKE[0]), "b": P.ep(LUECKE[1])})
    w.ha_bis = ha_bis
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)   # der Abgleich öffnet eigene Sitzungen

    async def _ohne_boerse(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)

    await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
    P.UHR.stelle(WECHSEL)
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"]["sensor_id"] = WB_NEU   # ohne verzeichneten Wechsel
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(ENDE + timedelta(minutes=20))
    return w


async def _quellen(w) -> list[tuple]:
    return (await w.db.execute(text(
        "select q.gueltig_ab, q.statistic_id from kanal_quelle q join kanal k on k.id = q.kanal_id "
        "where k.anlage_id = :a and k.key = 'inv:2:ladung_kwh' order by q.gueltig_ab"), {"a": w.a.id})).all()


async def _vergleich_je_tag(w, tage: list[date]) -> dict:
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.daten_checker.datenquelle.ha_vergleich import lade_ha_vergleich
    from backend.services.snapshot import lts_aggregator as lts

    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    vergleich = await lade_ha_vergleich(w.db, a, min(tage), max(tage))
    out = {}
    for d in tage:
        neu, heute = await vergleich.tag(invs, d), await lts.get_komponenten_tageskwh_lts(a, invs, d)
        out[d] = {"wb": P.r3(neu.get("wallbox_2")), "wb_heute": P.r3(heute.get("wallbox_2")), "pv": P.r3(neu.get("pv_1")),
                  "wb_erste": P.r3(getattr(neu, "erste_stunde", {}).get("wallbox_2"))}
    await w.db.rollback()
    return out


async def _eedc_wallbox(w, tage: list[date]) -> dict:
    from backend.services.energie_profil.kanal_stunden import KOMPONENTEN_GRUPPEN, komponenten_der_tage

    P.frisch(w)
    k = await komponenten_der_tage(w.db, w.a.id, min(tage), max(tage), gruppen=KOMPONENTEN_GRUPPEN)
    await w.db.rollback()
    return {d: P.r3((k.get(d) or {}).get("wallbox_2")) for d in tage}


async def test_l5_wechsel_ohne_zeile_der_zugeordnete_sensor_gilt_an_jedem_tag(db, monkeypatch, stehende_uhr):  # noqa: F811
    """L5: der Kanal trägt nach dem Wechsel nur den neuen Zähler (Einzug ab dem Beginn seiner Statistik); Sicht, Vergleich und
    heutige Zuordnung zeigen an jedem Tag 26,4 (24 × 1 100 Wh) — kein Befund an der Wallbox, auch am 29.10. nicht (die Lücke
    des alten Zählers liest niemand mehr). Bis L5: Kanal-Tage mit dem alten Zähler (31,68), der Vergleich las ihn mit."""
    w = await _welt(db, monkeypatch)
    assert [sid for _ab, sid in await _quellen(w)] == [WB_NEU]
    befunde = await P.befunde(w)
    assert not {c: befunde[c] for c in WB_BEFUNDE if c in befunde}, befunde

    tage = [date(2026, 10, 28) + timedelta(days=i) for i in range(6)]          # 28.10. … 02.11.
    eedc = await _eedc_wallbox(w, tage)
    vgl = await _vergleich_je_tag(w, tage)
    for d in tage:
        assert vgl[d]["wb"] == vgl[d]["wb_heute"] == eedc[d] == 26.4, (d, vgl[d], eedc[d])
    assert vgl[date(2026, 10, 29)]["pv"] == 14.4


async def test_l5_echte_abweichung_am_zugeordneten_sensor_wird_gemeldet_und_der_knopf_beseitigt_sie(
        db, monkeypatch, stehende_uhr):  # noqa: F811
    """In HA nachträglich +6 kWh am 31.10. am zugeordneten Zähler (in Wh geführt) ⇒ genau ein Befund am 31.10.; «Aus Home
    Assistant neu übernehmen» übernimmt sie (26,4 + 6,0 = 32,4), danach kein Befund. Bis L5 am alten Zähler gestellt. Seit
    Abschnitt 4b (C1) ist der 31.10. für die Wallbox ein Tag aus den gespeicherten Stundenwerten — der Befund heißt
    «gespeicherte Stundenwerte weichen ab» (bis 4b: «Abweichung zu Home Assistant» über den Tageswert, ``drift_komponente``)."""
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    w = await _welt(db, monkeypatch)
    ab = P.ep(datetime(2026, 10, 31, 12))
    with w.svc._engine.begin() as c:                         # in HA nachträglich +6 kWh am 31.10. (zugeordneter Zähler, Wh)
        c.execute(text("update statistics set sum = sum + 6000.0, state = state + 6000.0 where metadata_id = :m "
                       "and start_ts >= :t"), {"m": w.mids[WB_NEU], "t": ab})
    befunde = await P.befunde(w)
    assert list(befunde) and "stundenwerte_weichen_von_ha_ab" in befunde and "drift_komponente" not in befunde, befunde
    assert len(befunde["stundenwerte_weichen_von_ha_ab"]) == 1 and "31.10.2026" in befunde["stundenwerte_weichen_von_ha_ab"][0]
    assert not {c for c in ("tageswerte_fehlen_tag", "tageswerte_fehlen_tage") if c in befunde}, befunde

    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    aktion = next(e.action for e in res.ergebnisse if e.code == "stundenwerte_weichen_von_ha_ab")
    await w.db.rollback()
    assert (aktion.operation, aktion.params) == ("spiegel_abgleich_tag", {"datum": "2026-10-31"})
    P.frisch(w)
    p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType(aktion.operation),
                                          params=dict(aktion.params)), w.db)
    r = await execute(p.plan_id, w.db)
    await w.db.commit()
    assert r.operation_summary.get("fehlgeschlagen", 0) == 0, r.operation_summary
    await P.laeufe()
    P.frisch(w)
    nachher = await P.befunde(w)
    assert not {c: nachher[c] for c in WB_BEFUNDE if c in nachher}, nachher
    assert (await _eedc_wallbox(w, [date(2026, 10, 31)]))[date(2026, 10, 31)] == P.r3(24 * 1.1 + 6.0) == 32.4


# Gestrichen mit L5 (Abschnitt 4a): ``test_f1_bestandstag_liest_die_heutige_zuordnung`` (Kanal-Tag und Bestandstag lesen
# seit L5 denselben, den zugeordneten Sensor — die Unterscheidung gibt es nicht mehr) und
# ``test_f1_spiegel_wechsel_aus_quellen`` (die Funktion «Sensor, der am Tag galt» ist entfernt).

@pytest.mark.parametrize("quellen,erwartet", [
    ([(0, None)], []),                                                                     # nie verworfen
    ([(P.ep(datetime(2026, 10, 26, 19)), P.ep(datetime(2026, 10, 31, 12)))],
     [(date(2026, 10, 26), date(2026, 10, 31))]),                                         # bis zur Marke, Tag der Marke mit
    ([(P.ep(datetime(2026, 10, 26, 19)), P.ep(datetime(2026, 11, 2))),                    # höchstens bis zur nächsten Quelle
      (P.ep(datetime(2026, 10, 29, 10)), None)], [(date(2026, 10, 26), date(2026, 10, 29))]),
    ([(P.ep(datetime(2026, 10, 26, 19)), P.ep(datetime(2026, 10, 28)))],                  # Marke um Mitternacht: der Tag davor
     [(date(2026, 10, 26), date(2026, 10, 27))]),
])
def test_l5_verworfene_tage(quellen, erwartet):
    """L5: die Tage verworfener Zeit eines Kanals (dort vergleicht eedc das Feld nicht) aus ``(gueltig_ab, verworfen_ts)``."""
    from backend.services.daten_checker.datenquelle.ha_vergleich import verworfene_tage

    assert verworfene_tage(quellen) == erwartet


# ═══ Nachtrag (Master 24.11.): Reichweite über die Feldarten — je Feldart (a) Quellenwechsel ohne Befund (seit L5: der Kanal
# trägt nur den zugeordneten Sensor), (b) echte Abweichung am zugeordneten Sensor gemeldet und vom Knopf beseitigt (bis L5 an
# der damaligen Quelle gestellt), (c) Werkbank «Werte eines Felds vor einem Zeitpunkt
# verwerfen» in der Statistik — seit «Ein Sensor je Feld» (E1) abgelehnt, nichts ändert sich. Gerät = Investition 2 der Welt (Typ und Zuordnung je Feldart), Bilanz =
# ``basis``-Zuordnung. Alter Sensor kWh mit Lücke, neuer Sensor Wh mit eigener Vorgeschichte (wie oben). ════════════════════

ALT_X, NEU_X, NEBEN = "sensor.x_alt", "sensor.x_neu", "sensor.x_neben"
#: Feldart → (Investition-Typ, Parameter, Feld, Kanal-Schlüssel, Komponenten-Schlüssel, Nebenfeld oder None)
FELDARTEN = {
    "bilanz_netzbezug": (None, None, "netzbezug", "basis:netzbezug", "netzbezug", None),
    "speicher_ladung": ("speicher", {}, "ladung_kwh", "inv:2:ladung_kwh", "batterie_2", "entladung_kwh"),
    "wp_gesamt": ("waermepumpe", {}, "stromverbrauch_kwh", "inv:2:stromverbrauch_kwh", "waermepumpe_2", None),
    "wp_heizen": ("waermepumpe", {"getrennte_strommessung": True}, "strom_heizen_kwh", "inv:2:strom_heizen_kwh",
                  "waermepumpe_2", "strom_warmwasser_kwh"),
    "sonstiges_verbraucher": ("sonstiges", {"kategorie": "verbraucher"}, "verbrauch_sonstig_kwh",
                              "inv:2:verbrauch_sonstig_kwh", "sonstige_2", None),
    "wallbox": ("wallbox", {}, "ladung_kwh", "inv:2:ladung_kwh", "wallbox_2", None),
}
#: Raten je Stunde: alter Sensor (kWh), neuer Sensor (Wh, eigene Geschichte), Nebenfeld (kWh). Beim Speicher Entladung 2,0
#: und Ladung 1,32 (Netto +16,3 je Tag); der neue Ladezähler 3 000 Wh/h kehrte das Netto um (−24).
RATEN = {"speicher_ladung": (1.32, 3000.0, 2.0)}
VERGLEICH_CODES = ("drift_tag", "drift_komponente", "tageswerte_fehlen_tag", "tageswerte_fehlen_tage",
                   "batterie_vorzeichen_tage", "batterie_vorzeichen_tag", "stundenwerte_weichen_von_ha_ab",
                   "tageswert_ohne_betrieb")


def _zuordnen(a, art: str, sensor: str, feld: str | None = None) -> None:
    typ, _param, f, _key, _komp, _neben = FELDARTEN[art]
    if typ is None:
        a.sensor_mapping.setdefault("basis", {})[feld or f] = {"strategie": "sensor", "sensor_id": sensor}
    else:
        a.sensor_mapping["investitionen"].setdefault("2", {"felder": {}})["felder"][feld or f] = {
            "strategie": "sensor", "sensor_id": sensor}
    flag_modified(a, "sensor_mapping")


async def _welt_feldart(db, monkeypatch, art: str, *, wechsel: bool):
    from backend.models.investition import Investition

    typ, param, _f, _key, _komp, neben = FELDARTEN[art]
    r_alt, r_neu, r_neben = RATEN.get(art, (1.32, 1100.0, 0.3))
    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {P.ALT: (v, lambda _e: 0.6), P.PVC: (v, lambda _e: 2.0), ALT_X: (v, lambda _e, r=r_alt: r),
              NEU_X: (v, lambda _e, r=r_neu: r)}
    if neben:
        serien[NEBEN] = (v, lambda _e, r=r_neben: r)
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics_meta set unit_of_measurement = 'Wh' where id = :m"), {"m": w.mids[NEU_X]})
    if typ is not None:
        inv = (await db.execute(text("select id from investitionen where id = 2"))).scalar_one()
        g = await db.get(Investition, inv)
        g.typ, g.parameter = typ, dict(param)
    a = await P.anlage(w)
    _zuordnen(a, art, ALT_X)
    if neben:
        _zuordnen(a, art, NEBEN, neben)
    await db.commit()
    P.frisch(w)
    if wechsel:
        echt = w.ha_bis

        def ha_bis(b: int) -> None:
            echt(b)
            with w.svc._engine.begin() as c:
                c.execute(text("delete from statistics where metadata_id = :m and start_ts between :a and :b"),
                          {"m": w.mids[ALT_X], "a": P.ep(LUECKE[0]), "b": P.ep(LUECKE[1])})
        w.ha_bis = ha_bis
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)

    async def _ohne_boerse(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    if wechsel:
        await P.betrieb_bis(w, P.START, WECHSEL.replace(minute=0))
        P.UHR.stelle(WECHSEL)
        a = await P.anlage(w)
        _zuordnen(a, art, NEU_X)                      # ohne verzeichneten Wechsel
        await w.db.commit()
        P.frisch(w)
        await P.betrieb_bis(w, WECHSEL.replace(minute=0) + timedelta(hours=1), ENDE)
    else:
        await P.betrieb_bis(w, P.START, ENDE)
    P.UHR.stelle(ENDE + timedelta(minutes=20))
    return w


async def _befundliste(w) -> list:
    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    out = [e for e in res.ergebnisse if str(getattr(e.schwere, "value", e.schwere)) != "ok"]
    await w.db.rollback()
    P.frisch(w)
    return out


async def _knopf(w, aktion) -> None:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    P.frisch(w)
    p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType(aktion.operation),
                                          params=dict(aktion.params)), w.db)
    r = await execute(p.plan_id, w.db)
    await w.db.commit()
    assert r.operation_summary.get("fehlgeschlagen", 0) == 0, r.operation_summary
    await P.laeufe()
    P.frisch(w)


@pytest.mark.parametrize("art", [a for a in FELDARTEN if a != "wallbox"])
async def test_feldart_a_quellenwechsel_ohne_befund(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    w = await _welt_feldart(db, monkeypatch, art, wechsel=True)
    quellen = (await w.db.execute(text(
        "select q.statistic_id from kanal_quelle q join kanal k on k.id = q.kanal_id where k.anlage_id = :a and k.key = :k "
        "order by q.gueltig_ab"), {"a": w.a.id, "k": FELDARTEN[art][3]})).scalars().all()
    assert list(quellen) == [NEU_X], quellen                 # L5/L1: der zugeordnete Sensor für die Zeit seiner Statistik
    befunde = await _befundliste(w)
    treffer = [f"{e.code}: {e.meldung}" for e in befunde if e.code in VERGLEICH_CODES
               and not e.meldung.startswith(P.WELTBEGINN.isoformat())]
    assert not treffer, treffer


#: Feldarten, deren echte Abweichung eine Prüfung meldet, und der Code. Der Speicher steht eigens unten: «Batterie-Vorzeichen»
#: meldet nur, wenn das Netto die Richtung wechselt; sein Knopf ist an einem Tag aus dem HA-Spiegel seit Fix 4.3.3 (P1)
#: «Aus Home Assistant neu übernehmen» (vorher «Tag neu aufbauen», ohne Wirkung an einem Kanal-Tag — gemessen 24.11.2026).
#: Seit Abschnitt 4b (C1) sind die Tage nach dem Wechsel Tage aus den gespeicherten Stundenwerten — die Abweichung meldet
#: «gespeicherte Stundenwerte weichen ab» (bis 4b ``drift_komponente``).
ABWEICHUNG = {a: ("stundenwerte_weichen_von_ha_ab", 6.0)
              for a in ("bilanz_netzbezug", "wp_gesamt", "wp_heizen", "sonstiges_verbraucher")}


@pytest.mark.parametrize("art", list(ABWEICHUNG))
async def test_feldart_b_echte_abweichung_am_zugeordneten_sensor_gemeldet_und_beseitigt(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    code, menge = ABWEICHUNG[art]
    w = await _welt_feldart(db, monkeypatch, art, wechsel=True)
    with w.svc._engine.begin() as c:                         # der zugeordnete Sensor führt Wh
        c.execute(text("update statistics set sum = sum + :x, state = state + :x where metadata_id = :m and start_ts >= :t"),
                  {"x": menge * 1000.0, "m": w.mids[NEU_X], "t": P.ep(datetime(2026, 10, 31, 12))})
    befunde = [e for e in await _befundliste(w) if e.code == code]
    assert len(befunde) == 1 and "2026-10-31" in (befunde[0].meldung + str(befunde[0].werte)), \
        [f"{e.code}: {e.meldung}" for e in await _befundliste(w)]
    await _knopf(w, befunde[0].action)
    assert not [e for e in await _befundliste(w) if e.code == code]


async def test_feldart_b_speicher_abweichung_am_zugeordneten_sensor_gemeldet_und_vom_knopf_beseitigt(
        db, monkeypatch, stehende_uhr):  # noqa: F811
    """Speicher: seit L5 liest der Kanal den zugeordneten Ladezähler (3 000 Wh/h, Netto Entladung − Ladung −24 je Tag); +40 kWh
    am Entladezähler am 31.10. in Home Assistant. Seit Abschnitt 4b (C1) ist der 31.10. ein Tag aus den gespeicherten
    Stundenwerten: «Batterie-Vorzeichen» vergleicht ihn nicht mehr, «gespeicherte Stundenwerte weichen ab» nennt den
    Entladezähler ab 31.10. 12:00 mit «Aus Home Assistant neu übernehmen»; der Knopf beseitigt ihn (bis 4b: die Vorzeichen-Zeile
    mit demselben Knopf)."""
    w = await _welt_feldart(db, monkeypatch, "speicher_ladung", wechsel=True)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 40.0, state = state + 40.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[NEBEN], "t": P.ep(datetime(2026, 10, 31, 12))})
    befunde = await _befundliste(w)
    assert not [e for e in befunde if e.code.startswith("batterie_vorzeichen_")], befunde
    (e,) = [e for e in befunde if e.code == "stundenwerte_weichen_von_ha_ab"]
    assert "31.10.2026 12:00 Uhr" in e.meldung and (e.action.operation, e.action.params) == (
        "spiegel_abgleich_tag", {"datum": "2026-10-31"})
    await _knopf(w, e.action)
    nachher = [f"{e.code}: {e.meldung}" for e in await _befundliste(w) if e.code in VERGLEICH_CODES
               and not e.meldung.startswith(P.WELTBEGINN.isoformat())]   # Weltbeginn: benannte Grenze (drift_tag.md)
    assert not nachher, nachher


async def test_feldart_b_speicher_gemischt_bestandstag_behaelt_tag_neu_aufbauen(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Auswahl je Tag über die Weiche des Schreibers (Abschnitt 4b, C1/C2): zwei Tage mit gekipptem Netto (27.10. und 31.10.;
    +40 kWh am Entladezähler); nur der 27.10. gilt als Bestandstag (``weichen_der_tage`` gestellt) ⇒ die Vorzeichen-Prüfung nennt
    nur ihn — «Tag neu aufbauen» und «Tage neu aufbauen» mit der Tagesliste [27.10.]; den 31.10. fragt «gespeicherte
    Stundenwerte weichen ab». Bis 4b: der 31.10. stand mit «Aus Home Assistant neu übernehmen» in der Vorzeichen-Prüfung."""
    from backend.services.energie_profil import mengen_weiche_bereich as wb
    from backend.services.energie_profil.mengen_weiche import Weiche

    w = await _welt_feldart(db, monkeypatch, "speicher_ladung", wechsel=True)
    for tag in (27, 31):
        with w.svc._engine.begin() as c:
            c.execute(text("update statistics set sum = sum + 40.0, state = state + 40.0 where metadata_id = :m and start_ts >= :t"),
                      {"m": w.mids[NEBEN], "t": P.ep(datetime(2026, 10, tag, 12))})
    echt = wb.weichen_der_tage

    async def _ohne_27(db_, aid, von, bis):
        b = await echt(db_, aid, von, bis)
        b.je_tag.pop(date(2026, 10, 27), None)
        b.je_tag.setdefault(date(2026, 10, 31), Weiche(gruppen=("bilanz",), bilanz_ziele=frozenset()))
        return b
    monkeypatch.setattr(wb, "weichen_der_tage", _ohne_27)
    befunde = [e for e in await _befundliste(w) if e.code.startswith("batterie_vorzeichen_")]
    aktionen = sorted((e.code, e.action.operation, tuple(sorted((k, tuple(v) if isinstance(v, list) else v)
                                                                for k, v in e.action.params.items()))) for e in befunde)
    assert aktionen == [
        ("batterie_vorzeichen_tag", "reaggregate_day", (("datum", "2026-10-27"),)),
        ("batterie_vorzeichen_tage", "reaggregate_range", (("tage", ("2026-10-27",)),)),
    ], aktionen


@pytest.mark.parametrize("art", list(FELDARTEN))
async def test_feldart_c_werkbank_verwerfen_in_der_statistik_abgelehnt_nichts_aendert_sich(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    """«Ein Sensor je Feld», E1: «Werte eines Felds vor einem Zeitpunkt verwerfen» an einem HA-Feld nur noch vor T1 (Beginn der
    Spiegel-Quelle des zugeordneten Sensors im Kanal). In dieser Welt (ohne Wechsel) führt Home Assistant ``sensor.x_alt`` seit
    dem Weltbeginn (26.10. 19:00 = T1); der Zeitpunkt 31.10. 12:00 liegt in der Statistik ⇒ jede Feldart lehnt mit dem Satz
    ``SATZ_IN_DER_STATISTIK`` ab (Lösungsweg in Home Assistant bzw. Template-Helfer), vor jeder anderen Prüfung der Werkbank
    (bis E1 lehnten wallbox/wp_gesamt/wp_heizen/sonstiges_verbraucher mit «nicht möglich» ab, die übrigen verwarfen). Danach sind
    Befunde und Kanal unverändert."""
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan
    from backend.services.verwerfen_vor_zeitpunkt import SATZ_IN_DER_STATISTIK

    w = await _welt_feldart(db, monkeypatch, art, wechsel=False)
    key = FELDARTEN[art][3]
    zeilen_sql = text("select count(*), sum(coalesce(s.sum, 0)) from kanal_statistik s join kanal k on k.id = s.kanal_id "
                      "where k.anlage_id = :a and k.key = :k")
    vorher = {(e.code, e.meldung) for e in await _befundliste(w)}
    kanal_vorher = tuple((await w.db.execute(zeilen_sql, {"a": w.a.id, "k": key})).one())
    await w.db.rollback()
    P.frisch(w)
    with pytest.raises(ValueError) as fehler:
        await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType.VERWERFEN_VOR_ZEITPUNKT,
                                          params={"kanal": key, "zeitpunkt": "2026-10-31T12:00"}), w.db)
    await w.db.rollback()
    assert str(fehler.value) == SATZ_IN_DER_STATISTIK.format(eid=ALT_X, t1="26.10.2026 19:00"), (art, str(fehler.value))
    assert kanal_vorher[0] > 0
    assert tuple((await w.db.execute(zeilen_sql, {"a": w.a.id, "k": key})).one()) == kanal_vorher
    await w.db.rollback()
    assert {(e.code, e.meldung) for e in await _befundliste(w)} == vorher


#: Neue Befunde ohne Knopf nach der Operation (gemessen, im Bericht wörtlich). Seit E1 hier nicht mehr gelesen; Leser:
#: ``test_fix433_feldarten_zusammensetzung.py`` (``F.NEU_OHNE_KNOPF``).
NEU_OHNE_KNOPF = {"tage_ohne_kanal_deckung"}
