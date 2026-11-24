"""Fix 4.3.3 (24.11.2026), F1 — der Daten-Checker vergleicht einen Kanal-Tag mit der Quelle, aus der der Tageswert entstand.

Anlass (Produktiv-Anlage nach dem Update auf 4.3.2): die Wallbox hat zwei Quellen im HA-Spiegel (bis 18.10.2026 der alte
Zähler mit einer Lücke am 05.10., danach ein neuer Zähler in Wh mit eigener Vorgeschichte). eedc zeigt an Kanal-Tagen die Quelle,
die damals galt; «Abweichung zu Home Assistant» (``drift_komponente``) und «Tage ohne Werte trotz zugeordnetem Zähler»
(``tageswerte_fehlen_tag``/``_tage``) lasen Home Assistant aber mit der HEUTIGEN Zuordnung — drei Befunde, deren Knöpfe nichts
ändern konnten (gemessen am Nachbau des Diagnose-Pakets, ``~/.claude/plans/golden-master/fix-433-2026-11-24/``). Seit F1 liest
der Vergleich über ``daten_checker/datenquelle/ha_vergleich.py``.

**Welt** (``test_sensorwechsel_wegb_loeschen_proben``: HA-Attrappe, stehende Uhr, echte Stundenläufe): Wallbox zuerst an
``sensor.wb`` (kWh, 1,32 kWh/h) mit einer Lücke in HA vom 28.10. 22:00 bis 30.10. 07:00 (der 29.10. hat keine Zeile, die Menge
steht am 30.10.), daneben ``sensor.wb_neu`` (Wh, 1 100 Wh/h) mit eigener Geschichte seit Weltbeginn. Am 01.11. 10:20 zeigt die
Zuordnung auf den neuen Zähler — **ohne** verzeichneten Wechsel (so wie die Produktiv-Anlage vor «Sensorwechsel mit Grund»);
der Stundenlauf legt die zweite Spiegel-Quelle an (``gueltig_ab`` 01.11. 10:00). Betrieb bis 03.11. 03:00.

Proben:

* vor dem Wechsel und am Tag des Wechsels (stückweise je Quelle) kein Befund an der Wallbox — am HEAD meldet der Checker
  den 29.10. als «Tag ohne Werte» und mehrere Tage als Abweichung;
* der Vergleichswert je Tag: Kanal-Tag = die damalige Quelle; 29.10. nicht verglichen (HA führt die damalige Quelle nicht),
  die übrigen Felder des Tages werden weiter verglichen; Tag des Wechsels = 10 Stunden alt + 14 Stunden neu;
* eine echte Abweichung an der damaligen Quelle (HA ändert den 31.10. nach dem Spiegeln) wird gemeldet, und ihre Aktion
  «Aus Home Assistant neu übernehmen» beseitigt sie;
* ein Bestandstag der Gruppe liest weiter mit der heutigen Zuordnung.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Pacific/Auckland`` und ``TZ=UTC`` (keine Zeitumstellung im Zeitraum).

Schwesterdateien: test_funde_e.py (Kalendertag an Kanal-Tagen, N-815), test_funde_c.py (Knopf an der E-Mobilität),
test_sensorwechsel_s2_b0_rest.py (verzeichnete Wechsel an den Lesern).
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
WB_BEFUNDE = ("drift_komponente", "tageswerte_fehlen_tag", "tageswerte_fehlen_tage")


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
                  "gruppen": vergleich.kanal_gruppen.get(d, ()),
                  "wb_erste": P.r3(getattr(neu, "erste_stunde", {}).get("wallbox_2"))}
    await w.db.rollback()
    return out


async def _eedc_wallbox(w, tage: list[date]) -> dict:
    from backend.services.energie_profil.kanal_stunden import KOMPONENTEN_GRUPPEN, komponenten_der_tage

    P.frisch(w)
    k = await komponenten_der_tage(w.db, w.a.id, min(tage), max(tage), gruppen=KOMPONENTEN_GRUPPEN)
    await w.db.rollback()
    return {d: P.r3((k.get(d) or {}).get("wallbox_2")) for d in tage}


async def test_f1_vor_und_am_tag_des_wechsels_kein_befund_an_der_wallbox(db, monkeypatch, stehende_uhr):  # noqa: F811
    w = await _welt(db, monkeypatch)
    assert [sid for _ab, sid in await _quellen(w)] == [P.WB, WB_NEU]
    assert datetime.fromtimestamp((await _quellen(w))[1][0]) == datetime(2026, 11, 1, 10)
    befunde = await P.befunde(w)
    assert not {c: befunde[c] for c in WB_BEFUNDE if c in befunde}, befunde   # am HEAD: 29.10. «ohne Werte», Abweichungen

    tage = [date(2026, 10, 28) + timedelta(days=i) for i in range(6)]          # 28.10. … 02.11.
    eedc = await _eedc_wallbox(w, tage)
    vgl = await _vergleich_je_tag(w, tage)
    assert all("emob" in vgl[d]["gruppen"] for d in tage), vgl
    # Kanal-Tage vor dem Wechsel: die damalige Quelle (= eedc); heute zugeordnet wäre der neue Zähler (26,4 je Tag).
    d = date(2026, 10, 31)
    assert vgl[d]["wb"] == eedc[d] == 31.68 != vgl[d]["wb_heute"] == 26.4, (d, vgl[d], eedc[d])
    # 30.10.: die Menge der Lücke (seit 28.10. 22:00) steht in der ersten Zeile danach — HA-Fenster [29.10. 23:00, 30.10.
    # 23:00) = 49 Stunden des alten Zählers, eedc zeigt den Kalendertag (50 Stunden); die zweite Achse setzt aus dem Fenster
    # den Kalendertag zusammen (``drift_kalendertag``) — daher oben kein Befund.
    d = date(2026, 10, 30)
    assert (vgl[d]["wb"], eedc[d], vgl[d]["wb_heute"]) == (P.r3(49 * 1.32), P.r3(50 * 1.32), 26.4), vgl[d]
    # 29.10.: HA führt die damalige Quelle nicht — die Wallbox wird nicht verglichen, PV des Tages schon.
    assert vgl[date(2026, 10, 29)]["wb"] is None and vgl[date(2026, 10, 29)]["pv"] == 14.4
    assert vgl[date(2026, 10, 29)]["wb_heute"] == 26.4
    # Tag des Wechsels: stückweise je Quelle — 10 Stunden alter Zähler (Slots bis 10:00) + 14 Stunden neuer (in Wh gelesen).
    # HA-Fenster [31.10. 23:00, 01.11. 23:00) = 11 Stunden alt + 13 Stunden neu; der Kalendertag der zweiten Achse
    # (Fenster − Stunde 23–24 Uhr des Vortags + Stunde 23–24 Uhr des Tags, ``kalendertag_aus_fenster``) = eedc.
    t = date(2026, 11, 1)
    assert vgl[t]["wb"] == P.r3(11 * 1.32 + 13 * 1.1)
    assert (vgl[t]["wb_erste"], vgl[t + timedelta(days=1)]["wb_erste"]) == (1.32, 1.1)
    assert P.r3(vgl[t]["wb"] - 1.32 + 1.1) == eedc[t] == P.r3(10 * 1.32 + 14 * 1.1) == 28.6
    assert vgl[t]["wb_heute"] == 26.4
    # nach dem Wechsel: die heutige Quelle
    assert vgl[date(2026, 11, 2)]["wb"] == vgl[date(2026, 11, 2)]["wb_heute"] == eedc[date(2026, 11, 2)] == 26.4


async def test_f1_echte_abweichung_an_der_damaligen_quelle_wird_gemeldet_und_der_knopf_beseitigt_sie(
        db, monkeypatch, stehende_uhr):  # noqa: F811
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    w = await _welt(db, monkeypatch)
    ab = P.ep(datetime(2026, 10, 31, 12))
    with w.svc._engine.begin() as c:                         # in HA nachträglich +6 kWh am 31.10. (alter Zähler)
        c.execute(text("update statistics set sum = sum + 6.0, state = state + 6.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[P.WB], "t": ab})
    befunde = await P.befunde(w)
    assert list(befunde) and "drift_komponente" in befunde, befunde
    assert len(befunde["drift_komponente"]) == 1 and "2026-10-31" in befunde["drift_komponente"][0], befunde
    assert not {c for c in ("tageswerte_fehlen_tag", "tageswerte_fehlen_tage") if c in befunde}, befunde

    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    aktion = next(e.action for e in res.ergebnisse if e.code == "drift_komponente")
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
    assert (await _eedc_wallbox(w, [date(2026, 10, 31)]))[date(2026, 10, 31)] == P.r3(24 * 1.32 + 6.0)


async def test_f1_bestandstag_liest_die_heutige_zuordnung(db, monkeypatch, stehende_uhr):  # noqa: F811
    """An einem Tag, dessen Gruppe nicht aus dem Spiegel liest, bleibt der Vergleich bei der heutigen Zuordnung — hier
    erzwungen, indem die Kanal-Gruppen des Tages leer sind (der Bestandsweg hat mit der Zuordnung des Laufs geschrieben)."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.daten_checker.datenquelle.ha_vergleich import lade_ha_vergleich

    w = await _welt(db, monkeypatch)
    d = date(2026, 10, 30)
    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    vergleich = await lade_ha_vergleich(w.db, a, d, d)
    assert "emob" in vergleich.kanal_gruppen[d]
    kanal_tag = P.r3((await vergleich.tag(invs, d)).get("wallbox_2"))
    vergleich.kanal_gruppen[d] = ("bilanz",)                 # Bestandstag der E-Mobilität
    bestand = P.r3((await vergleich.tag(invs, d)).get("wallbox_2"))
    await w.db.rollback()
    assert bestand == 26.4 != kanal_tag


@pytest.mark.parametrize("quellen,erwartet", [
    ({"k": [(100, "spiegel", "sensor.a")]}, {}),                                           # eine Quelle: nichts zu tun
    ({"k": [(7200, "spiegel", "sensor.b"), (0, "spiegel", "sensor.a")]}, {"k": ["sensor.a", "sensor.b"]}),
    ({"k": [(0, "mitschrift", "inv/2/x"), (7200, "spiegel", "sensor.b")]}, {"k": ["mqtt", "sensor.b"]}),
    # Nachtrag (Option A): Platzhalter von «Daten vor der Änderung löschen» (Spiegel ohne Sensor) ist keine Quelle — der
    # Vergleich liest den Sensor der neuen Quelle wie vor F1 (Erwartung «Drift am Tag der Änderung» in
    # test_sensorwechsel_wegb_loeschen_proben::test_a_importierte_statistik_zeigt_den_sprung_wie_ha bleibt).
    ({"k": [(0, "spiegel", None), (7200, "spiegel", "sensor.b")]}, {}),
    ({"k": [(0, "spiegel", None), (3600, "spiegel", "sensor.a"), (7200, "spiegel", "sensor.b")]}, {"k": ["sensor.a", "sensor.b"]}),
])
def test_f1_spiegel_wechsel_aus_quellen(quellen, erwartet):
    from backend.services.daten_checker.datenquelle.ha_vergleich import spiegel_wechsel_aus_quellen

    aus = spiegel_wechsel_aus_quellen(quellen)
    assert {k: [w.vorher.get("entity_id") or w.vorher["art"] for w in v] for k, v in aus.items()} == erwartet
    for liste in aus.values():                               # die Vorquelle gilt bis einschließlich der Stunde vor G
        assert liste[0].ab_ts == datetime.fromtimestamp(7200) + timedelta(hours=1)


# ═══ Nachtrag (Master 24.11.): Reichweite über die Feldarten — je Feldart (a) Quellenwechsel ohne Befund, (b) echte
# Abweichung an der damaligen Quelle gemeldet und vom Knopf beseitigt, (c) Werkbank «Werte eines Felds vor einem Zeitpunkt
# verwerfen» ohne Befund, dessen Knopf nichts ändert. Gerät = Investition 2 der Welt (Typ und Zuordnung je Feldart), Bilanz =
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
                   "batterie_vorzeichen_tage", "batterie_vorzeichen_tag")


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
    assert list(quellen) == [ALT_X, NEU_X], quellen
    befunde = await _befundliste(w)
    treffer = [f"{e.code}: {e.meldung}" for e in befunde if e.code in VERGLEICH_CODES
               and not e.meldung.startswith(P.WELTBEGINN.isoformat())]
    assert not treffer, treffer


#: Feldarten, deren echte Abweichung eine Prüfung meldet, und der Code: der Speicher nur, wenn das Netto die Richtung wechselt.
#: Der Speicher steht nicht hier: «Batterie-Vorzeichen» meldet die Abweichung an der damaligen Quelle (Test unten), sein Knopf
#: «Tag neu aufbauen» liest an einem Kanal-Tag aber nicht neu aus Home Assistant — gemessen 24.11.2026, an den Master gemeldet
#: (Bericht FIX-433 «Punkt 2»), nicht in diesem Päckchen gebaut.
ABWEICHUNG = {"bilanz_netzbezug": ("drift_komponente", 6.0), "wp_gesamt": ("drift_komponente", 6.0),
              "wp_heizen": ("drift_komponente", 6.0), "sonstiges_verbraucher": ("drift_komponente", 6.0)}


@pytest.mark.parametrize("art", list(ABWEICHUNG))
async def test_feldart_b_echte_abweichung_an_der_damaligen_quelle_gemeldet_und_beseitigt(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    code, menge = ABWEICHUNG[art]
    w = await _welt_feldart(db, monkeypatch, art, wechsel=True)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + :x, state = state + :x where metadata_id = :m and start_ts >= :t"),
                  {"x": menge, "m": w.mids[ALT_X], "t": P.ep(datetime(2026, 10, 31, 12))})
    befunde = [e for e in await _befundliste(w) if e.code == code]
    assert len(befunde) == 1 and "2026-10-31" in (befunde[0].meldung + str(befunde[0].werte)), \
        [f"{e.code}: {e.meldung}" for e in await _befundliste(w)]
    await _knopf(w, befunde[0].action)
    assert not [e for e in await _befundliste(w) if e.code == code]


async def test_feldart_b_speicher_abweichung_an_der_damaligen_quelle_wird_gemeldet(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Speicher: +40 kWh am damaligen Ladezähler am 31.10. kippen das Netto ⇒ «Batterie-Vorzeichen» nennt genau diesen Tag
    (der Vergleich liest die damalige Quelle; am Tag des Wechsels und davor sonst kein Befund — Fall (a))."""
    w = await _welt_feldart(db, monkeypatch, "speicher_ladung", wechsel=True)
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 40.0, state = state + 40.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[ALT_X], "t": P.ep(datetime(2026, 10, 31, 12))})
    tage = [e.werte.get("datum") for e in await _befundliste(w) if e.code == "batterie_vorzeichen_tag"]
    assert tage == ["2026-10-31"], tage


@pytest.mark.parametrize("art", list(FELDARTEN))
async def test_feldart_c_werkbank_verwerfen_ohne_befund_mit_knopf_der_nichts_aendert(db, monkeypatch, stehende_uhr, art):  # noqa: F811
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    w = await _welt_feldart(db, monkeypatch, art, wechsel=False)
    vorher = {(e.code, e.meldung) for e in await _befundliste(w)}
    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType.VERWERFEN_VOR_ZEITPUNKT,
                                              params={"kanal": FELDARTEN[art][3], "zeitpunkt": "2026-10-31T12:00"}), w.db)
    except ValueError as e:                              # die Werkbank lehnt ab, wo ein Bestandstag den Wert zurückschriebe
        assert "nicht möglich" in str(e) and art in ABGELEHNT, (art, str(e))
        return
    assert art not in ABGELEHNT
    await execute(p.plan_id, w.db)
    await w.db.commit()
    await P.laeufe()
    neu = [e for e in await _befundliste(w) if (e.code, e.meldung) not in vorher]
    assert not [e for e in neu if e.code in VERGLEICH_CODES], [f"{e.code}: {e.meldung}" for e in neu]
    for e in [e for e in neu if e.action is not None]:   # jeder neue Befund mit Knopf: der Knopf beseitigt ihn
        await _knopf(w, e.action)
        assert (e.code, e.meldung) not in {(x.code, x.meldung) for x in await _befundliste(w)}, e.meldung
    assert {e.code for e in neu} <= NEU_OHNE_KNOPF, [f"{e.code}: {e.meldung}" for e in neu]


#: Feldarten, an denen die Werkbank in dieser Welt ablehnt (gemessen; Grund im Text der Ablehnung).
ABGELEHNT = {"wallbox", "wp_gesamt", "wp_heizen", "sonstiges_verbraucher"}
#: Neue Befunde ohne Knopf nach der Operation (gemessen, im Bericht wörtlich).
NEU_OHNE_KNOPF = {"tage_ohne_kanal_deckung"}
