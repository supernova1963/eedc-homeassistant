"""«Ein Sensor je Feld», Abschnitt 2p — Proben mit Sprengsatz zu den Produkt-Funden der vierten Nachmessung
(Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Block «Nach der vierten Nachmessung», Sitzung 2p).

* **P1 — die Entscheidung trifft nur dieses Feld:** «Werte löschen» und die Werkbank leeren nur, was allein dieses Feld trägt
  (``verwerfen_vor_quellbeginn._inv_ziele`` mit ``nur_eigene``). Klassen-Probe über alle Feld-Paare mit geteiltem Tages-Schlüssel
  und Welt-Probe (E-Auto-Zähler ``ladung_kwh`` neben dem Bestandsfeld «Heim: Netz» auf «Keine»; Home Assistant führt die Zeit
  nicht mehr): E-Auto 27.–29.10. bleibt 36,0.
* **P2 — die erste verbliebene Zeile zählt ihren Zuwachs** (``kanal/verwerfen.teile_quelle`` mit ``anker``).
* **P3 — Ladeblöcke am Tag der eigenen Grenze des E-Auto-Zählers** (``snapshot/eingefroren.zusatz_slots``).
* **P6 — Vorschlag «gespeichert»:** (a) Rücksprung im Monat ⇒ kein Vorschlag, auch am Mengen-Kanal; (c) beginnen die Werte
  erst im Monat, heißt er ``gespeichert_teil`` und steht hinter jedem Vorschlag, der einen ganzen Monat nennt.
* **P7 — Diagnose-Register:** ``kennung`` der früheren Quelle bleibt lesbar.
* **P8 — (a)** die MQTT-Schlüssel einmal je Anfrage; **(b)** der Tag des Zeitpunkts nur, wenn das Feld dort etwas trug.

Schwesterdateien: test_ein_sensor_je_feld_keine.py (Welt «Keine»), test_ein_sensor_je_feld_2j.py (Werkbank), _2l/_2n.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2i as I
import backend.tests.test_ein_sensor_je_feld_2j as J
import backend.tests.test_ein_sensor_je_feld_2k as ZK
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

EA = "sensor.ea"
STD = 3600


# ── P1: Klassen — welche Feld-Paare teilen sich einen Tages-Schlüssel ─────────────────────────────────────────────────

def _sensor(e: str) -> dict:
    return {"strategie": "sensor", "sensor_id": e}


#: (Typ, Parameter, zugeordnete Felder, zu löschendes Feld, Soll: eigene Schlüssel, geteilte Schlüssel, andere Felder)
KLASSEN = {
    "eauto_netz_neben_gesamt": ("e-auto", {}, ("ladung_kwh",), "ladung_netz_kwh", set(), {"eauto_7"}, ("inv:7:ladung_kwh",)),
    "eauto_netz_neben_pv": ("e-auto", {}, ("ladung_pv_kwh", "ladung_netz_kwh"), "ladung_netz_kwh", set(), {"eauto_7"},
                            ("inv:7:ladung_pv_kwh",)),
    "eauto_gesamt_allein": ("e-auto", {}, ("ladung_kwh",), "ladung_kwh", {"eauto_7"}, set(), ()),
    "eauto_gesamt_neben_fahrverbrauch": ("e-auto", {}, ("ladung_kwh", "verbrauch_kwh"), "ladung_kwh", set(), {"eauto_7"},
                                         ("inv:7:verbrauch_kwh",)),
    "speicher_ladung_neben_entladung": ("speicher", {}, ("ladung_kwh", "entladung_kwh"), "ladung_kwh", set(), {"batterie_7"},
                                        ("inv:7:entladung_kwh",)),
    "speicher_ladung_allein": ("speicher", {}, ("ladung_kwh",), "ladung_kwh", {"batterie_7"}, set(), ()),
    "wp_heizen_neben_warmwasser": ("waermepumpe", {"getrennte_strommessung": True}, ("strom_heizen_kwh", "strom_warmwasser_kwh"),
                                   "strom_heizen_kwh", set(), {"waermepumpe_7"}, ("inv:7:strom_warmwasser_kwh",)),
    "wp_gesamt_allein": ("waermepumpe", {}, ("stromverbrauch_kwh",), "stromverbrauch_kwh", {"waermepumpe_7"}, set(), ()),
    "wallbox_ladung": ("wallbox", {}, ("ladung_kwh", "ladung_pv_kwh"), "ladung_kwh", {"wallbox_7"}, set(), ()),
    "pv_erzeugung": ("pv-module", {}, ("pv_erzeugung_kwh",), "pv_erzeugung_kwh", {"pv_7"}, set(), ()),
}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ganzer_eintrag"])
@pytest.mark.parametrize("klasse", list(KLASSEN))
def test_p1_klassen_geteilter_schluessel_bleibt(klasse, sprengsatz):
    """Je Klasse: der Schlüssel, den ein anderes Feld derselben Investition speist, gehört nicht diesem Feld allein — er
    bleibt stehen (``geteilt``) und fehlt in ``tz_keys``; ein Schlüssel, den nur das Feld trägt, wird geleert. Sprengsatz
    «ganzer Eintrag» (Stand 2n, ``nur_eigene`` aus) ⇒ der geteilte Schlüssel stünde in ``tz_keys`` und würde geleert."""
    from backend.services.verwerfen_vor_quellbeginn import _inv_ziele

    typ, params, felder, feld, eigen, geteilt, andere = KLASSEN[klasse]
    inv = SimpleNamespace(id=7, typ=typ, parameter=params, parent_investition_id=None)
    mapping = {"felder": {f: _sensor(f"sensor.{f}") for f in felder if f != feld}}
    z = _inv_ziele(inv, mapping, feld, set(), nur_eigene=sprengsatz == "gebaut")
    print("2p P1 Klasse", klasse, sprengsatz, sorted(z.tz_keys), sorted(z.geteilt), z.mitbetroffen)
    if sprengsatz == "ganzer_eintrag":
        assert z.tz_keys == eigen | geteilt and not z.geteilt, z
        return
    assert z.tz_keys == eigen and z.geteilt == geteilt and z.mitbetroffen == andere, z


# ── P1: Welt — E-Auto-Zähler neben dem Bestandsfeld «Heim: Netz» ─────────────────────────────────────────────────────

TAGE_EA = [date(2026, 10, 27), K.D28, K.D29]


async def _vorquelle_bis_zum_schnitt(db) -> None:
    """Nachtrag N10 (Entscheid Master H-N10-6, Weg a): die Welt physikalisch — die gelöschten Kanalzeilen gehörten einer früheren,
    eingefrorenen Quelle, die Spiegel-Quelle gilt ab dem Schnitt (29.10. 23:00), wie im Produkt nach einem Einzug. Dann bestätigt
    die erste verbliebene Zeile keinen Beginn der Statistik (``kanal/lesen._ha_beginn_sql``) und trägt nicht die Summe seit Beginn
    der Welt (bis H-N10-6: 29.10. E-Auto 115,5 statt 24 × 1,5 = 36,0 der HA-Attrappe)."""
    from backend.models.kanal import FAMILIE_EINGEFROREN, KanalQuelle

    t = P.ep(K.KANAL_AB)
    for kid, ab, sid in (await db.execute(text("select kanal_id, gueltig_ab, statistic_id from kanal_quelle where familie = "
                                                "'spiegel' and gueltig_ab < :t and statistic_id is not null"), {"t": t})).all():
        await db.execute(text("update kanal_quelle set gueltig_ab = :t where kanal_id = :k and gueltig_ab = :a and "
                              "familie = 'spiegel'"), {"t": t, "k": kid, "a": ab})
        db.add(KanalQuelle(kanal_id=kid, gueltig_ab=ab, familie=FAMILIE_EINGEFROREN, statistic_id=f"eingefroren:{sid}"))
    await db.flush()


async def _welt_ea(db, monkeypatch):
    """Testwelt «Keine» ohne Wallbox-Zähler, mit E-Auto 5 (``ladung_kwh`` = ``sensor.ea``, 1,5/h) und dem Bestandsfeld
    ``inv:5:ladung_netz_kwh`` auf «Keine» ohne Zeile mit 40 Zählerständen ab 27.10. (wie Nachbau ``inv:1``)."""
    from backend.models.investition import Investition

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {K.WB: (v, lambda _e: 1.32), K.PV: (v, lambda _e: 0.6), K.PVK: (v, lambda _e: 2.0), K.NB: (v, lambda _e: 0.9),
              EA: (v, lambda _e: 1.5)}
    w = await P.mach_welt(db, monkeypatch, serien, {"pv": K.PV, "pvk": K.PVK}, mqtt=False)
    db.add(Investition(id=5, anlage_id=w.a.id, typ="e-auto", bezeichnung="Auto", parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["5"] = {"felder": {"ladung_kwh": _sensor(EA)}}
    a.sensor_mapping["basis"]["netzbezug"] = _sensor(K.NB)
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, P.START, K.WECHSEL.replace(minute=0))
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(K.KANAL_AB)})
    await _vorquelle_bis_zum_schnitt(db)
    await db.commit()
    for d in TAGE_EA:
        await P.aggregiere(w, K.WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(K.WECHSEL)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    a = await P.anlage(w)
    a.sensor_mapping.setdefault("quellen", {})["inv_energy_5_ladung_netz_kwh"] = {"quelle": "keine"}
    a.sensor_mapping["investitionen"]["5"]["felder"]["ladung_netz_kwh"] = {"strategie": "keine"}
    flag_modified(a, "sensor_mapping")
    for i in range(40):
        await w.db.execute(text("insert into sensor_snapshots (anlage_id, sensor_key, zeitpunkt, wert_kwh, quelle) values "
                                "(:a, 'inv:5:ladung_netz_kwh', :z, :v, 'ha_statistics')"),
                           {"a": w.a.id, "z": (datetime(2026, 10, 27) + timedelta(hours=i)).isoformat(sep=" "), "v": 100 + 0.4 * i})
    await w.db.commit()
    P.frisch(w)
    P.UHR.stelle(K.WECHSEL.replace(hour=K.WECHSEL.hour + 1))
    return w


async def _plan_saetze(w, key: str, zeitpunkt: str) -> list[str]:
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, plan

    P.frisch(w)
    p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("verwerfen_vor_zeitpunkt"),
                                          params={"kanal": key, "zeitpunkt": zeitpunkt}), w.db)
    await w.db.rollback()
    return list(p.warnings or [])


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ganzer_eintrag"])
async def test_p1_werte_loeschen_laesst_den_e_auto_zaehler_stehen(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """«Werte löschen» (Befund ``feld_keine_mit_werten``) am Bestandsfeld «Heim: Netz», Home Assistant führt die Zeit des
    E-Auto-Zählers nicht mehr: E-Auto 27.–29.10. bleibt 36,0, die Vorschau nennt nur die 40 Zählerstände und sagt, dass der
    Tageswert stehen bleibt. Sprengsatz «ganzer Eintrag» ⇒ der Tageswert des E-Autos fällt weg (Nachmessung 4: «—»)."""
    import backend.services.verwerfen_vor_quellbeginn as VQ

    if sprengsatz == "ganzer_eintrag":
        echt = VQ._inv_ziele
        monkeypatch.setattr(VQ, "_inv_ziele", lambda *a, **k: echt(*a, **{**k, "nur_eigene": False}))
    w = await _welt_ea(db, monkeypatch)
    key = "inv:5:ladung_netz_kwh"
    vor = await K.sicht(w, "eauto_5", TAGE_EA)
    b = await J.befund(w)
    assert len(b) == 1, b
    zp = b[0].ziel.params["zeitpunkt"]
    saetze = await _plan_saetze(w, key, zp)
    ha_vor = {t: P.r3(w.ha_summe(EA, datetime.combine(t, datetime.min.time()), datetime.combine(t + timedelta(days=1),
                                                                                         datetime.min.time())))
              for t in TAGE_EA}
    with w.svc._engine.begin() as c:           # Home Assistant führt den E-Auto-Zähler vor 29.10. 23:00 nicht mehr
        c.execute(text("delete from statistics where metadata_id = :m and start_ts < :t"), {"m": w.mids[EA], "t": P.ep(K.KANAL_AB)})
    r = await J.werkbank_loeschen(w, key, zp)
    P.UHR.stelle(K.WECHSEL.replace(hour=K.WECHSEL.hour + 1))
    nach = await K.sicht(w, "eauto_5", TAGE_EA)
    print("2p P1 Welt", sprengsatz, vor, nach, r, saetze[1:2])
    # Soll je Tag = Summe der HA-Attrappe des E-Auto-Zählers (24 × 1,5); der 26.10. ist kein geprüfter Tag (die Welt hat seine
    # Kanalzeilen gelöscht, Weg a des Entscheids H-N10-6).
    assert vor == {d: ha_vor[d] for d in TAGE_EA} == {d: 36.0 for d in TAGE_EA}, (vor, ha_vor)
    assert r["aus"]["zaehlerstaende_geloescht"] == 40, r
    if sprengsatz == "ganzer_eintrag":
        assert all(v is None for v in nach.values()), nach
        return
    assert nach == vor, nach
    assert r["aus"]["tageszeilen_geleert"] == 0 and r["aus"]["tage_neu"] == 0, r
    assert "40 Zählerstände" in saetze[1] and "Tageswerte dieses Felds" not in saetze[1], saetze
    # Weg a (H-N10-6): der 26.10. trägt in der berichtigten Welt keinen gemeinsamen Tageswert mehr — seine Kanalzeilen gehören
    # der früheren, eingefrorenen Quelle und sind gelöscht; geprüft werden die drei Tageszeilen-Tage 27.–29.10. (bis H-N10-6:
    # «An 4 Tagen (26.10.2026 … 29.10.2026)»).
    assert ("An 3 Tagen (27.10.2026 … 29.10.2026) hat eedc für das Gerät nur einen gemeinsamen Tageswert gespeichert, den auch "
            "«Auto · Heim: gesamt» trägt.") in saetze[1], saetze
    assert "eauto_5" not in saetze[1], saetze                                   # 2q: keine Kennung im Satz


# ── P2: die erste verbliebene Zeile zählt ihren Zuwachs ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_anker"])
async def test_p2_erste_zeile_zaehlt_ihren_zuwachs(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox mit Zeile «Keine» und behaltenen Werten, Werkbank «vor einem Zeitpunkt verwerfen» vor 31.10. 00:00: der Tag
    31.10. zählt seine Stunden ab 00:00, nicht die Summe des Zählers (Nachmessung 4: 163,68). Teil 2t (Q3): der 31.10. ist
    Kanal-Tag mit allen 24 Stunden (24 × 1,32 = 31,68 wie Home Assistant; bis 2s 30,36 — Bestandstag ohne 23–24 Uhr). Sprengsatz «ohne Anker» (``anker_vor``
    ⇒ ``None``, Stand 2n) ⇒ 163,68."""
    import backend.services.kanal.verwerfen as KV

    if sprengsatz == "ohne_anker":
        async def _kein(*_a, **_k):
            return None
        monkeypatch.setattr(KV, "anker_vor", _kein)
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, J.WB_FID)
    r = await J.werkbank_loeschen(w, J.WB_KEY, "2026-10-31T00:00")
    P.UHR.stelle(K.JETZT)
    s = await K.sicht(w, "wallbox_2")
    print("2p P2", sprengsatz, r.get("aus"), s)
    if sprengsatz == "ohne_anker":
        assert s[date(2026, 10, 31)] == 163.68, s
        return
    assert s[date(2026, 10, 31)] == 31.68 and s[date(2026, 11, 1)] == 13.2, s
    assert all(s[d] is None for d in (K.D28, K.D29, date(2026, 10, 30))), s


# ── P3: Ladeblöcke am Tag der eigenen Grenze des E-Auto-Zählers ──────────────────────────────────────────────────────

def _ts(y, m, d, h=0, mi=0) -> int:
    return int(P._REAL_DT(y, m, d, h, mi).timestamp())


async def _welt_wb_ea(db, mp, start: int):
    """Wallbox 2 (``sensor.wb``, 1,32/h) und E-Auto 5 mit eigenem Zähler (``sensor.ea``, 1,5/h × 1,0…1,4) — Läufe in echter
    Zeit wie der Stundenlauf (Welt der Nachmessung 4, ``m``)."""
    from backend.models.investition import Investition

    ZK._ganzes_nachfuellen(mp)
    v = start - 5 * STD
    rate = {K.WB: 1.32, K.PV: 0.6, K.NB: 0.9, K.PVK: 2.0, EA: 1.5}
    serien = {e: (v, (lambda e_, r=r: round(r * (1.0 + ((e_ // STD) % 5) * 0.1), 6))) for e, r in rate.items()}
    w = await P.mach_welt(db, mp, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=False)
    db.add(Investition(id=5, anlage_id=w.a.id, typ="e-auto", bezeichnung="Auto 5", parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["5"] = {"felder": {"ladung_kwh": _sensor(EA)}}
    a.sensor_mapping["basis"]["netzbezug"] = _sensor(K.NB)
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    mp.setattr("backend.core.database.get_session", w.sitzungen)
    mp.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    return w


async def _aggregiere(w, t: int, tag: date) -> None:
    from backend.services.energie_profil._helpers import ohne_abruf
    from backend.services.energie_profil.aggregator import aggregate_day
    from backend.services.energie_profil.source import Source

    P.UHR.ts = float(t)
    P.frisch(w)
    with ohne_abruf({}):
        await aggregate_day(await P.anlage(w), tag, w.db, source=Source.SCHEDULER)
    await w.db.commit()


async def _lauf(w, t: int) -> None:
    from backend.services.kanal.nachfuellen import nachfuellen_spiegel
    from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf
    from backend.services.sensor_snapshot_service import snapshot_anlage
    from backend.services.zuordnung_wechsel import korrektur_lauf

    P.UHR.ts = float(t + 300)
    z = P._FDT.now().replace(minute=0, second=0, microsecond=0)
    w.ha_bis(t - STD)
    a = await P.anlage(w)
    await snapshot_anlage(w.db, a, zeitpunkt=z)
    await w.db.commit()
    await schreibe_kanaele_im_stundenlauf(w.db, a, z)
    await w.db.commit()
    await nachfuellen_spiegel(w.sitzungen, w.a.id, jetzt=P._FDT.now(), ha_svc=w.svc, nur_vorhandene=True)
    P.frisch(w)
    await korrektur_lauf.offene_anstossen(sitzungen=w.sitzungen)
    await P.laeufe()
    P.frisch(w)
    d = P._REAL_DT.fromtimestamp(t)
    if d.hour in (0, 2):
        await _aggregiere(w, t + 900, d.date() - timedelta(days=1))


async def _keine(w, fid: str) -> None:
    await K.pruefen(w, fid, {"quelle": "keine"})
    r = await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r


async def _bloecke(w, d: date) -> tuple:
    r = (await w.db.execute(text("select count(*), coalesce(sum(kwh), 0) from emob_ladebloecke where anlage_id = :a and ende >= :v "
                                 "and ende <= :b"), {"a": w.a.id, "v": str(datetime.combine(d, datetime.min.time())),
                                                     "b": str(datetime.combine(d, datetime.min.time()) + timedelta(hours=23))})).first()
    await w.db.rollback()
    return r[0], P.r3(r[1])


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_gespeichertes"])
async def test_p3_ladebloecke_bis_zur_letzten_gespeicherten_stunde(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox auf «Keine» 01.11. 10:20, danach der E-Auto-Zähler auf «Keine» 02.11. 10:20: der Tag 02.11. trägt die Blöcke
    bis zur letzten gespeicherten Stunde des E-Autos (Stunden 23:00 … 09:00, 11 Blöcke mit Ende im Tagesfenster, 10 davon nach
    Mitternacht), und «Tag neu aggregieren» des 01.11. lässt dessen Blöcke stehen (23, gemessen; Stand 2n: 0). Sprengsatz «ohne Gespeichertes»
    (``eingefroren.zusatz_slots`` leer, Stand 2n) ⇒ 0 Blöcke an beiden Tagen."""
    import backend.services.snapshot.eingefroren as EF

    if sprengsatz == "ohne_gespeichertes":
        async def _leer(*_a, **_k):
            return {}
        monkeypatch.setattr(EF, "zusatz_slots", _leer)
    s, g, ge, e = _ts(2026, 10, 31), _ts(2026, 11, 1, 10, 20), _ts(2026, 11, 2, 10, 20), _ts(2026, 11, 2, 12)
    w = await _welt_wb_ea(db, monkeypatch, s)
    h = s
    while h <= e:
        await _lauf(w, h)
        for t, fid in ((g, "inv_energy_2_ladung_kwh"), (ge, "inv_energy_5_ladung_kwh")):
            if h <= t < h + STD:
                P.UHR.ts = float(t)
                P.frisch(w)
                await _keine(w, fid)
        h += STD
    for d in (date(2026, 11, 1), date(2026, 11, 2)):
        await _aggregiere(w, e + 900, d)
    b1, b2 = await _bloecke(w, date(2026, 11, 1)), await _bloecke(w, date(2026, 11, 2))
    nach_mitternacht = (await w.db.execute(text("select count(*) from emob_ladebloecke where anlage_id = :a and ende >= :v and "
                                                "ende <= :b"), {"a": w.a.id, "v": "2026-11-02 00:00:01",
                                                                 "b": "2026-11-02 23:00:00"})).scalar_one()
    await w.db.rollback()
    print("2p P3", sprengsatz, b1, b2, nach_mitternacht)
    if sprengsatz == "ohne_gespeichertes":
        assert b1[0] == 0 and b2[0] == 0, (b1, b2)
        return
    # Die Mengen hängen an der Unix-Stunde (Rate × 1,0 … 1,4), also an der Zeitzone (Berlin 40,95 / 20,1) — geprüft wird die Zahl
    # der Blöcke.
    assert (b1[0], b2[0], nach_mitternacht) == (23, 11, 10) and b1[1] > 0 and b2[1] > 0, (b1, b2, nach_mitternacht)


# ── P6: Vorschlag «gespeichert» ───────────────────────────────────────────────────────────────────────────────────────

async def _vorschlaege(w, j: int, m: int, inv: int, feld: str) -> list[tuple]:
    from backend.api.routes.monatsabschluss.views import get_monatsabschluss

    P.frisch(w)
    r = await get_monatsabschluss(w.a.id, j, m, w.db)
    await w.db.rollback()
    for i in r.investitionen:
        for f in i.felder:
            if i.id == inv and f.feld == feld:
                return [(v.quelle, v.wert, v.konfidenz) for v in f.vorschlaege]
    return []


async def _welt_ohne_kuerzung(db, monkeypatch):
    """Nachtrag N10 (Entscheid Master H-N10-6, Weg b): die Welt aus ``test_ein_sensor_je_feld_keine.welt`` ohne die rohe Kürzung der
    Kanalzeilen vor 29.10. 23:00 (die Lage stellt kein Produktweg her) — Kanal und HA-Attrappe führen dieselbe Zeit."""
    from backend.models.investition import Investition

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {K.WB: (v, lambda _e: 1.32), K.PV: (v, lambda _e: 0.6), K.WP: (v, lambda _e: 0.8), K.NB: (v, lambda _e: 0.9),
              K.GAS: (v, lambda _e: 0.5), K.WB_NEU: (v, lambda _e: 1.1), K.PVK: (v, lambda _e: 2.0)}
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=False)
    db.add(Investition(id=4, anlage_id=w.a.id, typ="waermepumpe", bezeichnung="WP", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    db.add(Investition(id=9, anlage_id=w.a.id, typ="sonstiges", bezeichnung="Gas", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": _sensor(K.WP)}}
    a.sensor_mapping["investitionen"]["9"] = {"felder": {"zaehlerstand": _sensor(K.GAS)}}
    a.sensor_mapping["basis"]["netzbezug"] = _sensor(K.NB)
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


def test_n847_gespeicherter_wert_wertebereich():
    """N-847 (Korrektur-Runde 3, NM-7): der Wertebereich des Vorschlags «gespeichert» — 0 ist ein gültiger Wert, Rauschen
    unter ``TOLERANZ_KWH`` wird 0, erst ein negatives Ergebnis nimmt den Vorschlag; gerundet auf eine Nachkommastelle."""
    from backend.api.routes.monatsabschluss.views import _gespeicherter_wert
    from backend.services.kanal.feld_leser import Monatswert

    def w(delta):
        return _gespeicherter_wert(Monatswert(delta, 0, None))
    assert (w(0.0), w(-1e-7), w(12.34)) == (0.0, 0.0, 12.3)
    assert w(-0.01) is None and w(-336.3) is None and _gespeicherter_wert(None) is None


async def _alte_regel_p6a(monkeypatch):
    """Sprengsatz «alte Regel» (Stand 2p–4.3.6, P6 a): ein Rücksprung im Monat nimmt dem Mengen-Kanal die Antwort."""
    import backend.services.kanal.feld_leser as FL
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lesen import kanaele_laden, stunden_stapel

    echt = FL.kanal_monatszeitraeume

    async def alt(db_, aid, keys, von, bis):
        out = await echt(db_, aid, keys, von, bis)
        mit = [k for k in (await kanaele_laden(db_, aid, list(out))).values()]
        for key, st in (await stunden_stapel(db_, mit, FL._ts(von), FL._ts(bis), jetzt=uhr())).items():
            if any(w.change is not None and w.change < -1e-6 for w in st.werte):
                out.pop(key, None)
        return out
    monkeypatch.setattr(FL, "kanal_monatszeitraeume", alt)


# Die Id «nur_staende» bleibt (Gegenproben-Liste `gegenproben.txt`), auch wenn der Sprengsatz seit N-847 je Lage ein anderer ist.
@pytest.mark.parametrize("sprengsatz", ["gebaut", pytest.param("sprengsatz", id="nur_staende")])
@pytest.mark.parametrize("sprung", [-500.0, -50.0], ids=["negativ", "ruecksprung"])
async def test_p6a_ruecksprung_kein_vorschlag_gespeichert(db, monkeypatch, stehende_uhr, sprengsatz, sprung):  # noqa: F811
    """N-847 (Entscheid Gernot 8.12.2026, ersetzt hier P6 a vom 26.11.): die HA-Summe der Wallbox springt am 30.10. 12:00
    zurück (Mengen-Kanal). Um −50 (Monat positiv, ein Rücksprung im Zeitraum) ⇒ Vorschlag «gespeichert» mit dem Wert der
    Sicht ``/monat`` (bis N-847: kein Vorschlag); um −500 (Monat negativ) ⇒ kein Vorschlag (Wertebereich: nur ein negatives
    Ergebnis nimmt ihn, Stand 2n: «gespeichert −336,3»). Die Sicht bleibt, wie sie ist. Sprengsatz je Lage: bei −50 «alte
    Regel» (der Rücksprung nimmt die Antwort, Stand 2p) ⇒ kein Vorschlag; bei −500 «ohne Vorzeichen» (``_gespeicherter_wert``
    ohne die Grenze) ⇒ ein Vorschlag."""
    import backend.api.routes.monatsabschluss.views as V
    import backend.tests.welt_stundenlauf as PP

    if sprengsatz == "sprengsatz" and sprung == -50.0:
        await _alte_regel_p6a(monkeypatch)
    if sprengsatz == "sprengsatz" and sprung == -500.0:
        monkeypatch.setattr(V, "_gespeicherter_wert", lambda z: None if z is None else round(z.delta, 1))
    J.ohne_ha_vorschlag(monkeypatch)
    t_sprung, v, alt = P.ep(datetime(2026, 10, 30, 12)), P.ep(P.START) - 5 * P.STUNDE, PP.mach_welt

    async def mach(db_, m_, serien, zu, **kw):
        serien = dict(serien)
        serien[K.WB] = (v, lambda e: sprung if e == t_sprung else 1.32)
        return await alt(db_, m_, serien, zu, **kw)
    monkeypatch.setattr(PP, "mach_welt", mach)
    w = await _welt_ohne_kuerzung(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    vs = await _vorschlaege(w, 2026, 10, 2, "ladung_kwh")
    mo = [k.get("kwh") for k in (await K.monat(w, 2026, 10)).get("komponenten") or [] if k.get("key") == "wallbox_2"]
    # Soll = Summe der HA-Attrappe im Oktober (Stunden ab 26.10. 19:00 zu 1,32, der Sprung am 30.10. 12:00); bis H-N10-6 die Welt
    # mit gekürztem Kanal und HA − 1,32 (Weltrand S4-R-3c, mit A1 aufgehoben).
    monat = P.r3(w.ha_summe(K.WB, datetime(2026, 10, 1), datetime(2026, 11, 1)))
    print("2p P6a", sprengsatz, vs, mo, monat)
    assert P.r3(mo[0]) == monat, (mo, monat)
    gespeichert = [wert for q, wert, *_r in vs if q.startswith("gespeichert")]
    soll_da = (sprung == -50.0) is (sprengsatz == "gebaut")
    assert bool(gespeichert) is soll_da, vs
    if gespeichert and sprengsatz == "gebaut":
        assert gespeichert == [round(mo[0], 1)], (gespeichert, mo)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "wie_ganzer_monat"])
async def test_p6c_teil_des_monats_steht_hinten(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Oktober der Testwelt: die gespeicherten Werte beginnen am 29.10. — der Vorschlag heißt ``gespeichert_teil`` (der Client
    zählt ihn nicht als gemessene Quelle) und hat die kleinste Konfidenz der Liste. Sprengsatz «wie ganzer Monat» (Stand 2n)
    ⇒ ``gespeichert`` mit 85."""
    import backend.api.routes.monatsabschluss.views as V
    from backend.services.vorschlag_service import VorschlagQuelle

    if sprengsatz == "wie_ganzer_monat":
        monkeypatch.setattr(V, "KONFIDENZ_GESPEICHERT_TEIL", V.KONFIDENZ_GESPEICHERT)
        monkeypatch.setattr(V, "VorschlagQuelle", SimpleNamespace(**{**{q.name: q for q in VorschlagQuelle},
                                                                     "GESPEICHERT_TEIL": VorschlagQuelle.GESPEICHERT}))
    J.ohne_ha_vorschlag(monkeypatch)
    w = await K.welt(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    okt, nov = await _vorschlaege(w, 2026, 10, 2, "ladung_kwh"), await _vorschlaege(w, 2026, 11, 2, "ladung_kwh")
    print("2p P6c", sprengsatz, okt, nov)
    assert nov[:1] == [("gespeichert", 13.2, 85)], nov          # ganzer (laufender) Monat: wie bisher
    if sprengsatz == "wie_ganzer_monat":
        assert okt[0][0] == "gespeichert" and okt[0][2] == 85, okt
        return
    teil = [x for x in okt if x[0].startswith("gespeichert")]
    assert teil == [("gespeichert_teil", 165.0, 20)] and okt[-1] == teil[0], okt
    assert all(k > 20 for q, _w, k in okt if q != "gespeichert_teil"), okt


# ── P7: Diagnose-Register ────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_kennung"])
def test_p7_kennung_der_frueheren_quelle_im_paket(monkeypatch, sprengsatz):
    """Die Zeile des Einzugs trägt ``frueher`` = ``{"art": "mqtt", "kennung": …}`` (``einzug._beschreibung``): die Kennung steht
    im Paket lesbar. Sprengsatz «ohne Kennung» (Stand 2n) ⇒ ``⟨ersetzt…⟩``."""
    import json

    from backend.services.diagnose_paket import register as R
    from backend.services.diagnose_paket.bereinigung import filtere_json

    spalte = R.REGISTER["zuordnung_wechsel"].spalten["vorher"]
    if sprengsatz == "ohne_kennung":
        import dataclasses
        spalte = dataclasses.replace(spalte, oberschluessel=spalte.oberschluessel - {"kennung"},
                                     text_schluessel=spalte.text_schluessel - {"kennung"})
    zelle = json.dumps({"art": "eingefroren", "frueher": {"art": "mqtt", "kennung": "inv/50/ladung_kwh"}})
    aus = json.loads(filtere_json(spalte, zelle))
    print("2p P7", sprengsatz, aus)
    if sprengsatz == "ohne_kennung":
        assert aus["frueher"].get("kennung") != "inv/50/ladung_kwh", aus
        return
    assert aus == {"art": "eingefroren", "frueher": {"art": "mqtt", "kennung": "inv/50/ladung_kwh"}}, aus


# ── P8: Nebenwirkungen ────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "je_feld"])
async def test_p8a_mqtt_schluessel_einmal_je_anfrage(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Monatsabschluss einer Anlage mit Feldern ohne Sensor-Vorschlag (die Lage, in der ``_sicht_zeigt`` je Feld fragt): die
    Abfrage ``SELECT DISTINCT mqtt_energy_snapshots.energy_key`` läuft einmal je Anfrage. Sprengsatz «je Feld» (Stand 2n) ⇒
    mehrmals."""
    import backend.api.routes.monatsabschluss.views as V
    import backend.services.kanal.bilanz_adapter as BA
    from backend.services.kanal.lade_kontext import lese_anfrage
    from backend.services.snapshot import reader

    if sprengsatz == "je_feld":
        async def _ohne_kontext(db_, anlage_id):
            return frozenset(await reader.mqtt_zaehler_keys(db_, anlage_id))
        monkeypatch.setattr(BA, "_mqtt_schluessel", _ohne_kontext)
    J.ohne_ha_vorschlag(monkeypatch)
    w = await K.welt(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    n = [0]
    echt = reader.mqtt_zaehler_keys

    async def _zaehlend(*a, **k):
        n[0] += 1
        return await echt(*a, **k)
    monkeypatch.setattr(reader, "mqtt_zaehler_keys", _zaehlend)
    P.frisch(w)
    with lese_anfrage():
        await V.get_monatsabschluss(w.a.id, 2026, 10, w.db)
    await w.db.rollback()
    print("2p P8a", sprengsatz, n[0])
    if sprengsatz == "je_feld":
        assert n[0] > 2, n
        return
    assert n[0] <= 2, n            # ein Aufruf aus ``_sicht_zeigt`` (gemerkt) und höchstens einer der übrigen Leser


@pytest.mark.parametrize("sprengsatz", ["gebaut", "immer"])
async def test_p8b_tag_des_zeitpunkts_nur_mit_werten_des_felds(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Werkbank «vor einem Zeitpunkt verwerfen» an der Wallbox mit Zeile «Keine» (Grenze 01.11. 11:00): Zeitpunkt 03.11. 03:00
    — das Feld trägt dort nichts mehr (keine Kanalzeile, kein Stand): der Lauf bildet den 03.11. nicht neu, die Vorschau nennt
    den Tag nicht; Zeitpunkt 31.10. 10:00 — das Feld trägt dort Werte: der Tag wird neu gebildet. Sprengsatz «immer» (Stand
    2n) ⇒ der 03.11. auch."""
    import backend.services.feld_loeschen as FLO
    from backend.services import verwerfen_vor_zeitpunkt as VZ

    if sprengsatz == "immer":
        async def _ja(*_a, **_k):
            return True
        monkeypatch.setattr(FLO, "_traegt_am_tag_von_t", _ja)
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, J.WB_FID)
    P.UHR.stelle(K.JETZT)
    P.frisch(w)
    spaet = await VZ.lage(w.db, w.a.id, {"kanal": J.WB_KEY, "zeitpunkt": "2026-11-03T03:00"})
    frueh = await VZ.lage(w.db, w.a.id, {"kanal": J.WB_KEY, "zeitpunkt": "2026-10-31T10:00"})
    await w.db.rollback()
    print("2p P8b", sprengsatz, spaet.tag_neu, frueh.tag_neu, [s for s in VZ.klartext(spaet) if "Tag des Zeitpunkts" in s])
    assert frueh.tag_neu is True
    if sprengsatz == "immer":
        assert spaet.tag_neu is True
        return
    assert spaet.tag_neu is False and not any("Tag des Zeitpunkts" in s for s in VZ.klartext(spaet))
