"""«Ein Sensor je Feld», Abschnitt 2m — **Wechsel und Grenze** (Funde der dritten Nachmessung M1, M5, M6a, M11, H34 und der
Absturz «Tag neu aggregieren» an einem Tag ohne Werte). Proben mit Sprengsatz.

* **M1** A → «Keine» → B, B hat seine erste Statistik-Stunde in der Stunde des Wechsels: der Einzug legt seine eigene Zeile an
  (``zuordnung_wechsel/einzug._zeile`` verwendet eine Zeile «Keine» nie wieder), die Zeile «Keine» bleibt als Geschichte gültig,
  ihre Spanne endet an der Zeile des Einzugs (``feld_bis_grenze.null_spannen``: leer).
* **M5** die Prüf-Antwort nennt die Stunde, bis zu der wirklich gezählt wird (``keine.werte_bis``); in der Herbstnacht steht die
  zweite 02:00-Stunde um 03:05 schon im Kanal (``kanal/schreiber._spiegel`` in Unix-Sekunden) — Wechsel 03:20 ⇒ Wallbox wie HA
  bis 03:00.
* **H34 = a** der neue abgeleitete Kanal des E-Autos beginnt eine Stunde vor dem Kalendertag seiner ersten Stunde
  (``abgeleitet._beginn_am_kalendertag``) — Wechsel in der letzten Stunde eines Monats bzw. Jahres.
* **M11** MQTT-Feld von «Keine» zurück: der erste Stand nach dem Wechsel ist der neue Anfang (``feld_bis_grenze.
  anfang_nach_spanne`` in ``schreiber._eigene_summe``); die Zeit auf «Keine» bleibt 0.
* **M6a** Sperre H20 je Feld: ein eingefrorenes Feld, das seinen Schlüssel mit einem nicht eingefrorenen teilt und dessen
  gespeicherte Stunden den Tag einzeln tragen, hält den Tag nicht (``eingefroren._geteilt_und_gedeckt``).
* **Punkt 6** «Tag neu aggregieren» an einem Tag ohne Werte antwortet 422 mit dem Satz statt HTTP 500
  (``repair_bereich.TagNichtGebildet``).

Welt: ``test_ein_sensor_je_feld_2l.welt`` (Wallbox 1,32 kWh/h, E-Auto 5 1,5, späterer Wallbox-Sensor B 1,1), für M11 Netzbezug
über MQTT (0,9 kWh/h), für M6a die Speicher-Welt der Nachmessung (Ladung 0,5, Entladung 0,3; Tageszeilen-Tag 28.10.).
Läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``; die Herbstnacht ist nur in Berlin eine Umstellung (sonst
gilt dieselbe Regel an einem gewöhnlichen Tag).

Schwesterdateien: test_ein_sensor_je_feld_2l.py, test_ein_sensor_je_feld_keine.py (Welt-Helfer), test_ein_sensor_je_feld_proben.py.
"""

from __future__ import annotations

import dataclasses
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2k as ZK
import backend.tests.test_ein_sensor_je_feld_2l as L
import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

WB_FID, WB_KEY, EA = L.WB_FID, L.WB_KEY, L.EA
D31, N01, N02, N03, N04 = K.D31, K.N01, K.N02, date(2026, 11, 3), date(2026, 11, 4)


def _alte_null_spannen(liste):
    """Sprengsatz M1 (Stand 2l): eine Spanne endet nur an einer Zeile mit SPÄTEREM ``ab_ts``."""
    from backend.services.snapshot.feld_bis_grenze import ist_keine_zeile

    gueltig = sorted((w for w in liste or () if w.aufgehoben_durch is None), key=lambda w: (w.ab_ts, w.id or 0))
    out = []
    for i, w in enumerate(gueltig):
        if ist_keine_zeile(w):
            nach = next((x.ab_ts for x in gueltig[i + 1:] if x.ab_ts > w.ab_ts), None)
            out.append((int(w.ab_ts.timestamp()), None if nach is None else int(nach.timestamp())))
    return out


# ── 1. M1 — A → «Keine» → B in der Stunde des Wechsels ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "keine_wiederverwendet", "spanne_offen"])
async def test_m1_b_beginnt_in_der_stunde_des_wechsels(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox A auf «Keine» am 01.11. 10:20 (gezählt bis 10:00); B führt Statistik ab 01.11. 10:00 und wird am 02.11. 10:20 mit
    «bleiben» zugeordnet. Soll: 01.11. A 10 × 1,32 + B 14 × 1,1 = 28,6, 02.–04.11. je 26,4 (= HA), das E-Auto zählt nicht; die
    Zeile «Keine» bleibt gültig, daneben die Zeile des Einzugs mit demselben ``ab_ts``. Sprengsätze: «Keine wiederverwendet»
    (Stand 2l, ``einzug._ist_keine`` ohne Wirkung) und «Spanne offen» (``null_spannen`` endet nur bei späterem ``ab_ts``) ⇒
    02.11. Wallbox 0,0, E-Auto 36,0."""
    import backend.services.snapshot.feld_bis_grenze as G
    import backend.services.zuordnung_wechsel.einzug as EZ

    if sprengsatz == "keine_wiederverwendet":
        monkeypatch.setattr(EZ, "_ist_keine", lambda _r: False)
    if sprengsatz == "spanne_offen":
        monkeypatch.setattr(G, "null_spannen", _alte_null_spannen)
    w = await L.welt(db, monkeypatch, wb_neu_ab=datetime(2026, 11, 1, 10))
    await L.keine(w, datetime(2026, 11, 2, 10), datetime(2026, 11, 2, 10, 20))
    r = await K.setzen(w, WB_FID, {"quelle": "ha_app", "entity_id": K.WB_NEU, "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, datetime(2026, 11, 2, 11), datetime(2026, 11, 5, 3))
    P.UHR.stelle(datetime(2026, 11, 5, 3, 20))
    wb = await K.sicht(w, "wallbox_2", [N01, N02, N03, N04])
    ea = await K.sicht(w, "eauto_5", [N01, N02, N03, N04])
    zeilen = await K.zeilen(w, WB_KEY)
    print("2m M1", sprengsatz, wb, ea, zeilen)
    if sprengsatz != "gebaut":
        assert wb[N02] == 0.0 and ea[N02] == 36.0, (wb, ea)
        return
    assert wb == {N01: 28.6, N02: 26.4, N03: 26.4, N04: 26.4} and set(ea.values()) == {None}, (wb, ea)
    assert ("2026-11-01 11:00", "eingefroren", "ha", "keine", "fortsetzung", True) in zeilen, zeilen
    assert ("2026-11-01 11:00", "eingefroren", "eingefroren", "ha", "fortsetzung", True) in zeilen, zeilen
    for d in (N02, N03):
        assert w.ha_summe(K.WB_NEU, datetime.combine(d, datetime.min.time()), datetime.combine(d + timedelta(days=1),
                                                                                                 datetime.min.time())) == wb[d]


# ── 2. M5 — Wortlaut der Prüf-Antwort · Herbstnacht ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "nur_die_uhr"])
@pytest.mark.parametrize("lage", ["regel", "letzte_stunde_fehlt"])
async def test_m5_pruef_antwort_nennt_die_gezaehlte_stunde(db, monkeypatch, stehende_uhr, lage, sprengsatz):  # noqa: F811
    """Wechsel 01.11. 10:20: ``werte_bis`` = 10:00 (nicht 11:00) und die Wallbox zählt genau bis dahin (13,2 = HA bis 10:00).
    Fehlt die Kanalzeile der letzten vollen Stunde (Wechsel vor dem Lauf um :05), zählt sie bis 09:00 — die Prüf-Antwort sagt
    09:00, die Wallbox zeigt 11,88. Sprengsatz «nur die Uhr» (``werte_bis`` = Stunde des Wechsels − 1 h ohne Blick ins
    Gespeicherte) ⇒ bei fehlender Zeile 10:00 gegen 11,88."""
    import backend.services.zuordnung_wechsel.keine as KE

    if sprengsatz == "nur_die_uhr":
        from backend.services.zuordnung_wechsel.zeitpunkt import ab_ts_aus

        async def _uhr(_db, _a, _k, jetzt):
            return datetime.fromtimestamp(ab_ts_aus(jetzt).timestamp() - 3600)
        monkeypatch.setattr(KE, "werte_bis", _uhr)
    w = await L.welt(db, monkeypatch)
    if lage == "letzte_stunde_fehlt":
        await w.db.execute(text("delete from kanal_statistik where kanal_id = (select id from kanal where anlage_id = :a and "
                                "key = :k) and start_ts >= :t"), {"a": w.a.id, "k": WB_KEY, "t": P.ep(datetime(2026, 11, 1, 9))})
        await w.db.commit()
    p = await K.pruefen(w, WB_FID, {"quelle": "keine"})
    await L.keine(w, K.ENDE, K.JETZT)
    wb = (await K.sicht(w, "wallbox_2", [N01]))[N01]
    bis = datetime.fromisoformat(p["werte_bis"])
    ha = w.ha_summe(K.WB, datetime(2026, 11, 1), bis)
    print("2m M5", lage, sprengsatz, p["werte_bis"], wb, ha)
    soll = "2026-11-01T10:00:00" if lage == "regel" else "2026-11-01T09:00:00"
    if sprengsatz == "nur_die_uhr" and lage == "letzte_stunde_fehlt":
        assert p["werte_bis"] == "2026-11-01T10:00:00" and wb != ha, (p, wb, ha)
        return
    assert p["werte_bis"] == soll and wb == ha, (p, wb, ha)


def _wanduhr_spiegel(m) -> None:
    """Sprengsatz M5 (Stand 2l): der Spiegel rechnet «die Stunde vor ``zeitpunkt``» als Wanduhr (``zeitpunkt − 1 h``) — in der
    Herbstnacht um 03:05 ist das die ERSTE 02:00-Stunde; die zweite stünde erst um 04:05 im Kanal."""
    import backend.services.kanal.schreiber as S

    echt = S._spiegel

    async def _alt(db, k, ha_svc):
        zp = datetime.fromtimestamp(S._unix(k.zeitpunkt - timedelta(hours=1)) + 3600)
        return await echt(db, dataclasses.replace(k, zeitpunkt=zp), ha_svc)
    m.setattr(S, "_spiegel", _alt)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "wanduhr"])
async def test_m5_herbstnacht_wallbox_wie_ha(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wechsel 25.10. 03:20 (Berlin: Winterzeit seit 03:00 Sommerzeit): die Wallbox zeigt 5,28 = HA bis 03:00 (die zweite
    02:00-Stunde zählt), das E-Auto 31,5 (21 Stunden ab 03:00); zusammen die 25 Stunden. In UTC/Auckland ein gewöhnlicher Tag
    (dieselbe Regel, 24 Stunden). Sprengsatz «Wanduhr» (Berlin) ⇒ Wallbox 3,96."""
    if sprengsatz == "wanduhr":
        _wanduhr_spiegel(monkeypatch)
    wechsel = datetime(2026, 10, 25, 3, 20)
    w = await L.welt(db, monkeypatch, datetime(2026, 10, 21), wechsel)
    p = await K.pruefen(w, WB_FID, {"quelle": "keine"})
    g = await L.keine(w, datetime(2026, 10, 27, 3), datetime(2026, 10, 27, 3, 20))
    d = wechsel.date()
    wb = (await K.sicht(w, "wallbox_2", [d]))[d]
    ea = (await K.sicht(w, "eauto_5", [d]))[d]
    n_tag = L._stunden_des_tags(d, 0, 2 ** 40)
    n_ea = L._stunden_des_tags(d, P.ep(g) - P.STUNDE, 2 ** 40)
    ha = w.ha_summe(K.WB, datetime.combine(d, datetime.min.time()), datetime.fromisoformat(p["werte_bis"]))
    print("2m M5 Herbstnacht", sprengsatz, n_tag, p["werte_bis"], wb, ea, ha)
    if sprengsatz == "wanduhr" and n_tag == 25:
        assert wb == 3.96, wb
        return
    assert wb == ha == P.r3((n_tag - n_ea) * 1.32) and ea == P.r3(n_ea * 1.5), (wb, ea, ha, n_tag, n_ea)
    if n_tag == 25:
        assert (wb, ea, p["werte_bis"]) == (5.28, 31.5, "2026-10-25T03:00:00"), (wb, ea, p)


# ── 3. H34 — Wechsel in der letzten Stunde eines Monats bzw. Jahres ──────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "beginn_nach_h2"])
@pytest.mark.parametrize("lage", ["monatsende", "jahresende"])
async def test_h34_letzte_stunde_des_monats(db, monkeypatch, stehende_uhr, lage, sprengsatz):  # noqa: F811
    """Wechsel 31.10. bzw. 31.12. um 23:20: der Tag zeigt Wallbox 30,36 (Stunden 0–22) + E-Auto 1,5 (Stunde 23), 24 Stunden,
    Σ Stunden = Σ Teile; der abgeleitete Kanal des E-Autos beginnt eine Stunde vor dem Kalendertag (30.10. bzw. 30.12. 23:00).
    Sprengsatz «Beginn nach H-2» (``_beginn_am_kalendertag`` ohne Wirkung) ⇒ E-Auto «—», Stunde 23 ohne Wert."""
    import backend.services.kanal.abgeleitet as AB

    if sprengsatz != "gebaut":
        async def _keiner(*_a, **_k):
            return {}
        monkeypatch.setattr(AB, "_beginn_am_kalendertag", _keiner)
    start, wechsel = ((datetime(2026, 10, 27), datetime(2026, 10, 31, 23, 20)) if lage == "monatsende"
                      else (datetime(2026, 12, 27), datetime(2026, 12, 31, 23, 20)))
    w = await L.welt(db, monkeypatch, start, wechsel)
    ende = wechsel.replace(hour=0, minute=0) + timedelta(days=2, hours=3)
    await L.keine(w, ende, ende + timedelta(minutes=20))
    d = wechsel.date()
    wb = (await K.sicht(w, "wallbox_2", [d]))[d]
    ea = (await K.sicht(w, "eauto_5", [d]))[d]
    st = await L.stunden(w, d)
    beginn = (await w.db.execute(text("select min(s.start_ts) from kanal_statistik s join kanal k on k.id = s.kanal_id where "
                                      "k.anlage_id = :a and k.key = 'abgeleitet:inv:5:ladung_pv_kwh'"), {"a": w.a.id})).scalar()
    await w.db.rollback()
    print("2m H34", lage, sprengsatz, wb, ea, st, beginn and datetime.fromtimestamp(beginn))
    if sprengsatz != "gebaut":
        assert ea is None and st[23] is None, (ea, st)
        return
    assert (wb, ea) == (30.36, 1.5) and st == [1.32] * 23 + [1.5], (wb, ea, st)
    assert datetime.fromtimestamp(beginn) == datetime.combine(d, datetime.min.time()) - timedelta(hours=1), beginn


# ── 4. M11 — MQTT-Feld von «Keine» zurück ─────────────────────────────────────────────────────────────────────────────

HA2 = "sensor.netz_neu"


async def mqtt_welt(db, monkeypatch, *, ha2_ab=None, ha2=False):
    """Welt aus 2l mit Netzbezug über MQTT (0,9 kWh/h, Rohstände je Viertelstunde) und dem ganzen Nachfüllen; ``ha2``: ein
    HA-Sensor ``HA2`` (Statistik ab ``ha2_ab``, ohne = ohne Statistik)."""
    from backend.models.investition import Investition
    from backend.tests import ha_lts_helfer as H

    ZK._ganzes_nachfuellen(monkeypatch)
    v = P.ep(P.START) - 5 * P.STUNDE
    raten = {K.WB: 1.32, K.PV: 0.6, K.WP: 0.8, K.GAS: 0.5, L.EINSP: 0.2, K.PVK: 2.0, EA: 1.5}
    serien = {e: (v, (lambda _e, r=r: r)) for e, r in raten.items()}
    if ha2_ab:
        serien[HA2] = (P.ep(ha2_ab), lambda _e: 0.75)
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=True)
    if ha2 and not ha2_ab:
        w.mids[HA2] = H.sensor(w.svc, HA2, "kWh", has_sum=True)
    for i, typ, bez in ((4, "waermepumpe", "WP"), (9, "sonstiges", "Gas"), (5, "e-auto", "Auto 5")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    inv = a.sensor_mapping["investitionen"]
    inv["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": K.WP}}}
    inv["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": K.GAS}}}
    inv["5"] = {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": EA}}}
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": L.EINSP}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, P.START, K.WECHSEL.replace(minute=0))
    P.UHR.stelle(K.WECHSEL)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


async def _netz_stunden(w, d: date) -> list:
    from backend.api.routes.energie_profil.serien import get_stundenwerte

    P.frisch(w)
    r = await get_stundenwerte(w.a.id, d, w.db)
    await w.db.rollback()
    return [P.r3(z.netzbezug_kw) for z in r.stunden]


ZIELE = {"mqtt": {"quelle": "mqtt_inbound_standard"}, "mqtt_gateway": {"quelle": "mqtt_gateway", "quell_topic": "fremd/netz"},
         "ha_ohne_statistik": {"quelle": "ha_app", "entity_id": HA2}, "ha_mit_statistik": {"quelle": "ha_app", "entity_id": HA2}}


@pytest.mark.parametrize("ziel,sprengsatz", [("mqtt", "gebaut"), ("mqtt", "kein_neuer_anfang"), ("mqtt_gateway", "gebaut"),
                                             ("ha_ohne_statistik", "gebaut"), ("ha_mit_statistik", "gebaut")])
async def test_m11_mqtt_feld_zurueck_von_keine(db, monkeypatch, stehende_uhr, ziel, sprengsatz):  # noqa: F811
    """Netzbezug über MQTT auf «Keine» am 01.11. 10:20 (bis 10:00 gezählt), zurück am 03.11. 03:20 mit «bleiben». MQTT (dieselbe
    oder eine andere MQTT-Quelle): 02.11. 0,0; 03.11. Stunden 0–2 je 0, Stunde 3 0,225 (vom ersten Stand nach dem Wechsel,
    03:30, bis 03:45), ab 04:00 je 0,9 ⇒ 18,225; 04.11. 21,6 — die Zeit auf «Keine» bleibt 0, nichts verteilt. HA-Sensor ohne
    Statistik: seit Abschnitt 3 (Entscheid H3) lehnt die Route «bleiben» ab (422), das Feld bleibt auf «Keine» und zählt 0
    (bis dahin: angenommen, 04.11. «—»). HA-Sensor mit Statistik (ab 30.10.): der Einzug gilt,
    jeder Tag = HA (18,0). Sprengsatz «kein neuer Anfang» (Stand 2l, ``anfang_nach_spanne`` ohne Wirkung) ⇒ 03.11. 55,12."""
    import backend.services.snapshot.feld_bis_grenze as G

    if sprengsatz != "gebaut":
        monkeypatch.setattr(G, "anfang_nach_spanne", lambda _l, _ab: None)
    w = await mqtt_welt(db, monkeypatch, ha2=ziel.startswith("ha"),
                        ha2_ab=datetime(2026, 10, 30) if ziel == "ha_mit_statistik" else None)
    assert (await K.setzen(w, P.NETZ_FID, {"quelle": "keine", "grund": "fortsetzung"})).get("gespeichert") is True
    await P.betrieb_bis(w, K.GRENZE, datetime(2026, 11, 3, 3))
    P.UHR.stelle(datetime(2026, 11, 3, 3, 20))
    r = await K.setzen(w, P.NETZ_FID, {**ZIELE[ziel], "grund": "fortsetzung"})
    if ziel == "ha_ohne_statistik":       # Abschnitt 3 (Entscheid H3): «bleiben» ohne Statistik abgelehnt, das Feld bleibt «Keine»
        assert r.get("fehler") == 422 and "noch keine Statistik" in r.get("detail", ""), r
    else:
        assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, datetime(2026, 11, 3, 4), datetime(2026, 11, 5, 3))
    P.UHR.stelle(datetime(2026, 11, 5, 3, 20))
    s = await K.sicht(w, "netzbezug", [N01, N02, N03, N04])
    st = await _netz_stunden(w, N03)
    print("2m M11", ziel, sprengsatz, s, st)
    if sprengsatz != "gebaut":
        assert s[N03] == 55.12, s
        return
    if ziel.startswith("mqtt"):
        assert s == {N01: 9.0, N02: 0.0, N03: 18.22, N04: 21.6} and st == [0.0] * 3 + [0.225] + [0.9] * 20, (s, st)
    elif ziel == "ha_ohne_statistik":     # bis Abschnitt 3: angenommen, 04.11. «—»; jetzt bleibt «Keine» und zählt 0
        assert s == {N01: 9.0, N02: 0.0, N03: 0.0, N04: 0.0} and set(st) == {0.0}, (s, st)
    else:
        assert s == {N01: 18.0, N02: 18.0, N03: 18.0, N04: 18.0}, s


# ── 5. M6a — die Sperre H20 je Feld ───────────────────────────────────────────────────────────────────────────────────

BL, BE, WP_S = "sensor.bat_l", "sensor.bat_e", "sensor.wp"
SPEICHER = {"ladung": ("inv_energy_5_ladung_kwh", "inv:5:ladung_kwh", BL, BE), "entladung": ("inv_energy_5_entladung_kwh",
                                                                                          "inv:5:entladung_kwh", BE, BL)}


async def speicher_welt(db, monkeypatch, tmp_path, feld: str):
    """Speicher 5 (Ladung 0,5 kWh/h, Entladung 0,3), Wärmepumpe 4 (0,8); Kanalzeilen vor 29.10. 23:00 gelöscht, 27.–29.10. neu
    gebildet (28.10. Tageszeilen-Tag, ``batterie_5`` −4,8). Einzug des Felds ``feld`` (B ab T1 29.10. 10:00) mit «bleiben»,
    Betrieb bis 03.11. 03:00 (Welt der dritten Nachmessung, Fork X)."""
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.models.investition import Investition
    from backend.services.zuordnung_wechsel import einzug

    fid, _key, alt, _partner = SPEICHER[feld]
    monkeypatch.setattr(einzug, "sicherungs_ordner", lambda: tmp_path / "sicherung-sensoruebernahme")
    serien = {e: (E.HIST, (lambda r: (lambda _e: r))(r)) for e, r in ((BL, 0.5), (BE, 0.3), (WP_S, 0.8))}
    serien[alt + "_neu"] = (P.ep(E.T1), lambda _e: 0.9)
    w = await P.mach_welt(db, monkeypatch, serien, {}, mqtt=False)
    await db.execute(text("delete from investitionen where id in (1, 2, 3)"))
    for i, typ, bez in ((4, "waermepumpe", "WP"), (5, "speicher", "Akku")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"] = {
        "4": {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": WP_S}}},
        "5": {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": BL},
                         "entladung_kwh": {"strategie": "sensor", "sensor_id": BE}}}}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", E._ohne_boerse)
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(datetime(2026, 10, 29, 23))})
    await db.commit()
    for d in (E.D27, E.D28, E.D29):
        await P.aggregiere(w, E.WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(E.WECHSEL)
    P.frisch(w)
    await set_feld_quelle(w.a.id, fid, QuelleSetRequest(quelle="ha_app", entity_id=alt + "_neu", grund="fortsetzung"), w.db)
    await P.laeufe()
    P.frisch(w)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    return w


async def _batterie_28(w):
    return (await K.sicht(w, "batterie_5", [E.D28]))[E.D28]


@pytest.mark.parametrize("sprengsatz", ["gebaut", "netto"])
@pytest.mark.parametrize("feld", ["ladung", "entladung"])
async def test_m6a_berichtigung_des_anderen_felds_bildet_den_tag(db, monkeypatch, stehende_uhr, tmp_path, feld, sprengsatz):  # noqa: F811
    """Eingefroren ist ``feld``; Home Assistant berichtigt das ANDERE Speicher-Feld ab 28.10. 12:00 um + 5 (und den früheren
    Sensor des Felds — ihn liest niemand). Der Nachtlauf bildet den 28.10. neu: Ladung eingefroren ⇒ ``batterie_5`` −4,8 → +0,2;
    Entladung eingefroren ⇒ −4,8 → −9,8; die eingefrorenen 12,0 bzw. 7,2 bleiben. Sprengsatz «netto» (Stand 2l: der Schlüssel
    wird als Summe verglichen) ⇒ der Tag bleibt −4,8."""
    import backend.services.snapshot.eingefroren as EF

    if sprengsatz != "gebaut":
        async def _nie(*_a, **_k):
            return False
        monkeypatch.setattr(EF, "_geteilt_und_gedeckt", _nie)
    _fid, _key, alt, partner = SPEICHER[feld]
    w = await speicher_welt(db, monkeypatch, tmp_path, feld)
    vor = await _batterie_28(w)
    with w.svc._engine.begin() as c:
        for sensor in (partner, alt):
            c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                      {"m": w.mids[sensor], "t": P.ep(datetime(2026, 10, 28, 12))})
    await E.nachtlauf(w, E.D28)
    nach = await _batterie_28(w)
    print("2m M6a", feld, sprengsatz, vor, nach)
    assert vor == -4.8, vor
    if sprengsatz != "gebaut":
        assert nach == -4.8, nach
        return
    assert nach == (0.2 if feld == "ladung" else -9.8), nach


async def test_m6a_satz_nennt_das_eingefrorene_feld(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Ändert sich die eingefrorene Ladung selbst (ihr Kanal trägt am 28.10. nur Stunde 0 — Teildeckung, Lab-Bild H20), hält die
    Sperre den Tag, und der Satz der Werkbank nennt die Ladung, nicht die Entladung."""
    w = await speicher_welt(db, monkeypatch, tmp_path, "ladung")
    kid = (await w.db.execute(text("select id from kanal where anlage_id = :a and key = 'inv:5:ladung_kwh'"), {"a": w.a.id})).scalar()
    await w.db.execute(text("insert into kanal_statistik (kanal_id, start_ts, sum, state, familie) values (:k, :t, 0.5, 0.5, "
                            "'spiegel')"), {"k": kid, "t": P.ep(datetime(2026, 10, 27, 23))})
    await w.db.commit()
    erg = await E.werkbank(w, "reaggregate_day", {"datum": E.D28.isoformat(), "mit_resnap": False})
    satz = str(erg.get("quelle_text") or erg.get("fehler"))
    print("2m M6a Satz", erg.get("status"), satz[:300])
    # Abschnitt 4a (H47): der Satz nennt das Feld mit Gerät und Feldnamen («Akku · Ladung»), nicht die Kennung.
    assert erg.get("status") == "gehalten" and "«Akku · Ladung»" in satz and "Entladung" not in satz, erg
    assert "inv:5:" not in satz, satz
    tz = (await w.db.execute(text("select json_extract(komponenten_kwh, '$.batterie_5') from tages_zusammenfassung where "
                                  "anlage_id = :a and datum = :d"), {"a": w.a.id, "d": E.D28.isoformat()})).scalar()
    await w.db.rollback()
    assert P.r3(tz) == -4.8, tz                  # die Tageszeile bleibt, wie sie war


# ── 6. «Tag neu aggregieren» an einem Tag ohne Werte: Absage statt HTTP 500 ───────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "runtime_error"])
async def test_tag_ohne_werte_antwortet_geordnet(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """«Tag neu aggregieren» an einem Tag, für den weder Home Assistant noch eedc Werte tragen (Lab-Kopie 24.11.: die Attrappe
    endet am 23.11. 03:00): die Route ``reaggregate-tag`` und die Werkbank (``/api/repair/execute``) antworten 422 mit dem Satz
    «Aggregation für … nicht möglich — …» statt HTTP 500. Sprengsatz «RuntimeError» (Stand 2l) ⇒ 500."""
    from fastapi import HTTPException

    import backend.services.repair_bereich as RB
    from backend.api.routes.energie_profil.repair import reaggregate_tag
    from backend.api.routes.repair import execute_plan
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan

    from backend.services.live_power_service import LivePowerService

    if sprengsatz != "gebaut":
        monkeypatch.setattr(RB, "TagNichtGebildet", RuntimeError)
    w = await L.welt(db, monkeypatch)

    async def _ohne_kurve(self, anlage, db_, tage_zurueck=0, **_k):     # wie an der Lab-Kopie: kein Leistungsverlauf
        return {"serien": [], "punkte": []}
    monkeypatch.setattr(LivePowerService, "get_tagesverlauf", _ohne_kurve)
    tag = date(2026, 10, 10)            # vor dem Beginn der Welt: weder HA noch Kanal noch Stände
    P.frisch(w)
    with pytest.raises(HTTPException) as e1:
        await reaggregate_tag(w.a.id, tag, False, w.db)
    await w.db.rollback()
    P.frisch(w)
    p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("reaggregate_day"),
                                          params={"datum": tag.isoformat(), "mit_resnap": False}), w.db)
    with pytest.raises(HTTPException) as e2:
        await execute_plan(p.plan_id, w.db)
    await w.db.rollback()
    antworten = [(e.value.status_code, str(e.value.detail)[:80]) for e in (e1, e2)]
    print("2m Tag ohne Werte", sprengsatz, antworten)
    soll = 422 if sprengsatz == "gebaut" else 500
    assert all(s == soll and "nicht möglich" in d for s, d in antworten), antworten
