"""«Ein Sensor je Feld», Nachtrag N7 (28.11.2026) — Proben mit Sprengsatz.

**Punkt 2 (H81 = Weg (A)):** eine erste Zuordnung eines Home-Assistant-Sensors an ein Feld ohne eigene Werte bildet die vorhandenen
Tage ab dem Beginn seiner Statistik neu (``zuordnung_wechsel/erste_zuordnung.py``, derselbe Lauf wie ein neues Gerät mit Beginn in
der Vergangenheit, ``kanal/umgelegte_tage.py``). Prüfwelt n624 F03 (``test_n624_quellen_laufender_monat.antwort``): Anlagenzähler
am 03.07. über die Feld-Route zugeordnet, Statistik seit 31.05. — gebaut je Tag 21 und *Cockpit → Monat* 63; Sprengsatz «kein
Feld der ersten Zuordnung» ⇒ 01./02.07. bleiben 3, Monat 27 (Stand N6).

**Punkt 1 (H80)** ist nicht gebaut: die Ursache lag in der Attrappe der Messung (Bericht N7) — keine Probe.

**Punkt Q (Funde der achten Nachmessung):** Q1 vergangener Monat — ein Bruchstück trägt nicht (Sprengsatz «nur der Beginn» ⇒
0,4 kWh); Q2 Vermerk gehaltener Tage überlebt den Savepoint der Sperre (Sprengsatz ⇒ kein Vermerk); Q6 Messpunkt im laufenden
Monat nur über die abgeschlossenen Tage, am Ersten nicht (Sprengsatz ⇒ «+14,3 %»); Q8 gespeicherte Monatszeile im laufenden
Monat ist auch für die Wärmepumpe ein Zwischenstand (Sprengsatz ⇒ 7,2 / 21,6).

Schwesterdateien: ``test_ein_sensor_je_feld_n6.py`` (Welt F1, Zwischenstand der übrigen Felder), ``test_n624_quellen_laufender_monat.py``
(Welt F03 und der Weg über die Feld-Route), ``test_n585_gemessene_null.py`` (Welt des vergangenen Juni).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from backend.tests import pv_achse_matrix as mx
from backend.tests import test_n624_quellen_laufender_monat as T


@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_p2_erste_zuordnung_bildet_tage_ab_t1(fall, monkeypatch):
    from backend.services.zuordnung_wechsel import erste_zuordnung

    if fall == "sprengsatz":
        monkeypatch.setattr(erste_zuordnung, "felder", lambda _geaendert: [])
    d = await T.antwort("F03", spaet_zugeordnet="route")
    tage = d["_n7"]["tage"]
    gewechselt = [m for c, m in d["_n7"]["checker"] if c == "quelle_gewechselt"]
    if fall == "gebaut":
        assert tage == {t.isoformat(): pytest.approx(21.0) for t in mx.TAGE_JULI}
        assert d["pv_erzeugung_kwh"] == pytest.approx(63.0)
        assert d["_n7"]["ep_monat_pv"] == pytest.approx(63.0)
        assert gewechselt == ["PV Erzeugung Gesamt: Quelle gewechselt, der Sensor gilt seit 31.05.2026 18:00 Uhr"]
    else:
        assert [tage[t.isoformat()] for t in mx.TAGE_JULI] == [pytest.approx(3.0), pytest.approx(3.0), pytest.approx(21.0)]
        assert d["pv_erzeugung_kwh"] == pytest.approx(27.0)
        assert gewechselt == []


@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_p2_neueinrichtung_ohne_tage_kein_lauf(fall, monkeypatch, tmp_path):
    """Eine Anlage ohne Tage (Neueinrichtung): die erste Zuordnung legt keinen Lauf an — keine stille Rückfüllung der Geschichte.
    Sprengsatz «Anlage hat Tage» ⇒ ein Lauf mit dem Feld."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.models import Anlage
    from backend.services.zuordnung_wechsel import erste_zuordnung

    if fall == "sprengsatz":
        async def _ja(_db, _aid):
            return True
        monkeypatch.setattr(erste_zuordnung, "hat_tage", _ja)
    form = mx.FORMEN["F03"]
    engine, db = await mx._neue_db(str(tmp_path / "x.db"))
    try:
        aid, _ids, svc = await T._seed(db, form)
        a = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
        voll = dict(a.sensor_mapping)
        a.sensor_mapping = {**voll, "basis": {k: v for k, v in voll["basis"].items() if k != "pv_gesamt"},
                            "quellen": {k: v for k, v in (voll.get("quellen") or {}).items() if "pv_gesamt" not in k}}
        T.flag_modified(a, "sensor_mapping")
        await db.commit()
        sitz = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        monkeypatch.setattr("backend.core.database.get_session", sitz)
        with mx._umgebung(svc):
            await set_feld_quelle(aid, "basis_energy_pv_gesamt_kwh",
                                  QuelleSetRequest(quelle="ha_app", entity_id="sensor.pv_gesamt"), db)
        laeufe = (await db.execute(text("SELECT value FROM settings WHERE key LIKE 'korrektur_lauf:%'"))).scalars().all()
    finally:
        await db.close()
        await engine.dispose()
    if fall == "gebaut":
        assert laeufe == []
    else:
        assert len(laeufe) == 1 and "basis:pv_gesamt" in str(laeufe[0])


def test_p2_nur_home_assistant_ohne_eigene_werte():
    """Die Auswahl der Felder: nur HA-Sensoren an Feldern ohne eigene Werte — MQTT bleibt wie bisher, ein Feld mit eigenen Werten
    geht durch die Frage «Sensor übernehmen?» (Einzug)."""
    from backend.services.zuordnung_wechsel.erste_zuordnung import felder

    ha = {"art": "ha", "entity_id": "sensor.neu"}
    g = [SimpleNamespace(sensor_key="basis:pv_gesamt", vorher=None, nachher=ha, eigene_werte=False),
         SimpleNamespace(sensor_key="basis:einspeisung", vorher=None, nachher={"art": "mqtt", "mqtt_key": "x"}, eigene_werte=False),
         SimpleNamespace(sensor_key="basis:netzbezug", vorher={"art": "ha", "entity_id": "sensor.alt"}, nachher=ha, eigene_werte=True),
         SimpleNamespace(sensor_key="inv:3:pv_erzeugung_kwh", vorher=ha, nachher={"art": "keine"}, eigene_werte=False)]
    assert felder(g) == [{"key": "basis:pv_gesamt", "sensor": "sensor.neu"}]


# ── Q2 (Nachmessung 8 S2) · der Vermerk gehaltener Tage überlebt die Sperre ─────────────────────────────────────────────

@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_q2_vermerk_ueberlebt_den_savepoint_der_sperre(db, monkeypatch, fall):
    """Der Tag hat ein gesperrtes Feld (``eingefroren._gesperrte_felder`` ⇒ der Tagesweg läuft im Savepoint der Hülle
    ``sperre_vor_t1``) und ein Feld ohne gespeicherte Stundenwerte (Rückhalt ``tag_bleibt``: vermerkt und wirft). Der Lauf ruft den
    echten Weg — ``korrektur_lauf._ein_tag`` → ``_reparatur_aggregat`` → ``aggregate_day`` mit Hülle. Gebaut: der Vermerk steht
    danach in der Datenbank. Sprengsatz (der Rückhalt gibt der Hülle keinen Vermerk mit, wie bis N7) ⇒ der Savepoint nimmt ihn
    zurück, kein Vermerk (gemessen an Lab 6: 08./09.10. fehlten im Befund)."""
    from datetime import date

    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from backend.models.anlage import Anlage
    from backend.services.snapshot import eingefroren as E
    from backend.services.snapshot import gehaltene_tage
    from backend.services.zuordnung_wechsel import korrektur_lauf as KL

    a = Anlage(anlagenname="N7-Q2", leistung_kwp=5.0)
    db.add(a)
    await db.commit()
    tag = date(2026, 10, 9)

    async def _ohne(_db, _aid, _datum, _anlage=None):
        return ["inv:1:pv_erzeugung_kwh"]

    async def _gesperrt(_db, _anlage, _datum):
        return {"inv:2:pv_erzeugung_kwh": 5.0}, {}

    async def _namen(_db, _aid, _keys):
        return "Modul · PV-Erzeugung"
    monkeypatch.setattr(E, "ohne_gespeichertes", _ohne)
    monkeypatch.setattr(E, "_gesperrte_felder", _gesperrt)
    monkeypatch.setattr(E, "feld_namen", _namen)
    if fall == "sprengsatz":
        orig = E.tag_bleibt

        async def _ohne_vermerk(*args, **kw):
            try:
                return await orig(*args, **kw)
            except E.TagBleibtEingefroren as e:
                e.vermerk = {}
                raise
        monkeypatch.setattr(E, "tag_bleibt", _ohne_vermerk)
    sitzungen = async_sessionmaker(db.bind, class_=AsyncSession, expire_on_commit=False)
    with pytest.raises(E.TagBleibtEingefroren):
        await KL._ein_tag(sitzungen, a.id, tag)
    async with sitzungen() as s:
        vermerk = await gehaltene_tage.lade(s, a.id)
    if fall == "gebaut":
        assert vermerk == {"inv:1:pv_erzeugung_kwh": {tag: (gehaltene_tage.GRUND_OHNE_STUNDEN, None)}}
    else:
        assert vermerk == {}


# ── Q8 (Nachmessung 8 S8) · gespeicherte Monatszeile im laufenden Monat: auch die Wärmepumpe folgt den Tagen ─────────────

@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_q8_wp_zwischenstand_im_laufenden_monat(monkeypatch, tmp_path, fall):
    """Welt N6-F1 (Strings, Speicher, Wärmepumpe 7,2 / 21,6 je Tag) mit Home Assistant, Uhr 04.07. 00:30, Tage 01.–03.07.; die
    Mengen EINES Tages als Monatszeile Juli gespeichert (Formular «Monatsdaten», jeder Monat wählbar). Gebaut: *Cockpit → Monat*
    zeigt für die Wärmepumpe die Summe der Tage 21,6 / 64,8 wie für die übrigen Felder. Sprengsatz (die gespeicherten
    WP-Summen bleiben) ⇒ 7,2 / 21,6."""
    import backend.api.routes.aktueller_monat as AM
    from backend.api.routes.monatsdaten import MonatsdatenCreate, create_monatsdaten
    from backend.tests import achsen_matrix as am
    from backend.tests.test_ein_sensor_je_feld_n6 import FORM_F1, _cockpit

    if fall == "sprengsatz":
        monkeypatch.setattr(AM, "_ohne_wp_zwischenstand", lambda saved, *_a, **_k: saved)
    engine, db = await mx._neue_db(str(tmp_path / "x.db"))
    try:
        svc = am.seed_ha(FORM_F1)
        aid, ids = await am.seed_anlage(db, FORM_F1)
        with am.umgebung(FORM_F1, svc):
            await mx.aggregiere_tage(db, FORM_F1.pvform, aid, am.TAGE_JUNI + am.TAGE_JULI)
            await mx.baue_abgeleitete_nach_tagen(engine, aid)
            await create_monatsdaten(MonatsdatenCreate.model_validate({
                "anlage_id": aid, "jahr": mx.JAHR, "monat": mx.JULI, "einspeisung_kwh": 6.0, "netzbezug_kwh": 7.2,
                "geprueft_gegen": {}, "investitionen_daten": {
                    str(ids["WP"]): {"stromverbrauch_kwh": 7.2, "waerme_kwh": 21.6, "geprueft_gegen": {}}}}), None, db)
            await db.commit()
            c = await _cockpit(db, aid, mx.JULI)
    finally:
        await db.close()
        await engine.dispose()
    strom, waerme = c["wp_strom_kwh"], c["wp_waerme_kwh"]
    if fall == "gebaut":
        assert (strom, waerme) == (pytest.approx(21.6, abs=0.05), pytest.approx(64.8, abs=0.05)), (strom, waerme)
        assert c["feld_quellen"]["wp_strom_kwh"]["quelle"] == "tagesebene"
    else:
        assert (strom, waerme) == (pytest.approx(7.2), pytest.approx(21.6)), (strom, waerme)


# ── Q6 (Nachmessung 8 S6) · Messpunkt im laufenden Monat nur über die abgeschlossenen Tage ─────────────────────────────

def _vorlauf(t):
    """Der Anlagenzähler zählt in der ersten Erzeugungsstunde 4,0 statt 3,5 kWh und holt es in der letzten nach (Tag gleich 21)."""
    if t.hour not in mx.PROD_STUNDEN:
        return 0.0
    return 4.0 if t.hour == mx.PROD_STUNDEN[0] else (3.0 if t.hour == mx.PROD_STUNDEN[-1] else 3.5)


@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_q6_messpunkt_am_monatsersten_ohne_befund(monkeypatch, tmp_path, fall):
    """Form F02 (alle Zähler laufen), Uhr 01.07. 11:30, Zustand «Bestand»: der Anlagenzähler liegt in der ersten Stunde vorn
    (4,0 gegen 3,5). Gebaut: am Ersten prüft der Befund den laufenden Monat nicht. Sprengsatz (der Monat bis jetzt, wie N6) ⇒
    «07/2026 (+14,3 %, …)»."""
    from datetime import datetime

    from backend.services.daten_checker import DatenChecker
    from backend.services.daten_checker.datenquelle import messpunkt as MP

    jetzt = datetime(2026, 7, 1, 11, 30)
    monkeypatch.setattr(mx, "JETZT", jetzt)
    monkeypatch.setattr(mx, "REIHE_BIS", jetzt.replace(minute=0))
    if fall == "sprengsatz":
        orig = MP.MesspunktChecks._messpunkt_laufend

        async def _wie_n6(self, anlage, heute, kanal_zustand):
            from datetime import timedelta
            return await orig(self, anlage, heute + timedelta(days=1), kanal_zustand)   # nicht der Erste; Fenster bis «heute»
        monkeypatch.setattr(MP.MesspunktChecks, "_messpunkt_laufend", _wie_n6)
    form = mx.FORMEN["F02"]
    engine, db = await mx._neue_db(str(tmp_path / "x.db"))
    try:
        aid, _ids = await mx.seed_anlage(db, form)
        svc = mx.seed_ha(form, abweichung={"sensor.pv_gesamt": (_vorlauf, None)})
        with mx._umgebung(svc):
            await mx.aggregiere_tage(db, form, aid, mx.TAGE_JUNI)
            res = await DatenChecker(db).check_anlage(aid)
            await db.rollback()
    finally:
        await db.close()
        await engine.dispose()
    bef = [e for e in res.ergebnisse if e.code == "messpunkt_zaehler_mehr_als_strings"]
    if fall == "gebaut":
        assert not bef, [(e.meldung, e.details) for e in bef]
    else:
        assert bef and "07/2026 (+14,3 %" in bef[0].details, [(e.meldung, e.details) for e in bef]


# ── Q1 (Nachmessung 8 S1) · vergangener Monat: die Tage tragen nur bis zum Monatsletzten ─────────────────────────────────

@pytest.mark.parametrize("fall", ["gebaut", "sprengsatz"])
async def test_q1_vergangener_monat_bruchstueck_traegt_nicht(monkeypatch, fall):
    """Welt ``test_n585…::test_zugeordnet_ohne_zeilen_im_abgeschlossenen_monat_bleibt_none`` (Netz-Zähler zugeordnet, ab Juni ohne
    Statistik): der vergangene Juni ohne Abschluss. Gebaut: Netzbezug «—», Stromrechnung als fehlender Posten (wie 4.3.2);
    seit Etappe 1 Lauf 7 ohne Satz und ohne Symbol — der Zähler hat vor dem Juni keine Zeile in ``kanal_statistik``, der Juni
    liegt vor seinem ersten Wert (Harte Regel Nr. 2 b, Entscheid Gernot 19.12.2026). Sprengsatz (nur der Beginn zählt, wie N6)
    ⇒ 0,4 kWh — eine Stunde des Mai als Monatswert."""
    from datetime import datetime

    import backend.api.routes.aktueller_monat as AM
    from backend.tests.test_n585_gemessene_null import _Lauf, _monat

    if fall == "sprengsatz":
        orig = AM._tage_tragen
        monkeypatch.setattr(AM, "_tage_tragen", lambda *a, monat_ende=None, **k: orig(*a, **k))
    ab_juni = lambda t: t >= datetime(2026, 6, 1)  # noqa: E731
    async with _Lauf("F06", None, {"sensor.netz": (None, ab_juni)}) as (db, aid, _ids):
        d = await _monat(db, aid, mx.JUNI)
    if fall == "gebaut":
        assert (d["netzbezug_kwh"], "netzbezug_kwh" in d["datenlage_gruende"], d["datenlage_verweise"]) == (None, False, {}), (
            d["netzbezug_kwh"], d["datenlage_gruende"], d["datenlage_verweise"])
        assert "Stromrechnung" in (d.get("fehlende_posten") or [])
    else:
        assert d["netzbezug_kwh"] == pytest.approx(0.4)
