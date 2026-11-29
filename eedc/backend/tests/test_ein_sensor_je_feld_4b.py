"""«Ein Sensor je Feld», Abschnitt 4b (C1, C2, 27.11.2026) — der Daten-Checker fragt je Schlüssel und Tag, was sein Knopf
beantwortet; je neuem oder geändertem Befund eine Probe mit Sprengsatz.

* **C1 — die Weiche des Schreibers entscheidet** (``energie_profil/mengen_weiche_bereich``): ein Schlüssel aus den gespeicherten
  Stundenwerten wird nicht als Tageswert gegen Home Assistant verglichen; dort fragt ``stundenwerte_weichen_von_ha_ab``
  «gespeichert = Home Assistant?» (Knopf «Aus Home Assistant neu übernehmen», nur wo der Abgleich übernimmt), die Schutzfälle
  sind die Auskunft ``stundenwerte_ha_fuehrt_teil_nicht``. Gegenrichtung: ``tageswert_ohne_betrieb``.
* **Bereichsform = Schreiber:** ``weichen_der_tage`` gibt je Tag dieselbe Weiche wie ``mengen_weiche``.
* **C2 — Tagesliste:** «Tage neu aufbauen» bekommt die Tage des Befunds (``params.tage``), nie einen Tag, den eedc wegen
  behaltener Werte hält; die Operation fasst keinen Tag dazwischen an.
* ``ha_zaehlersprung`` prüft dasselbe Fenster wie der Vergleich (90 Tage).
* Punkt 3: der Vermerk der gehaltenen Tage geht mit der Anlage.

Welt: die Achsen-Matrix (``kg.datenstand``, Juni/Juli 2026, «heute» 04.07.) über die Helfer der W-11-Szenarien
(``test_daten_checker_handgriff_wirkt``). Die Datei liest keine Wanduhr außer über ``heute_fest`` und läuft mit
``TZ=Pacific/Auckland`` und ``TZ=UTC``.

Schwesterdateien: test_daten_checker_handgriff_wirkt.py (W-11, Szenarien), test_ein_sensor_je_feld_4a.py (Abschnitt 4a),
test_n790_drift_handgriff.py (Spiegel veraltet), test_n586_checker_ha_zaehlersprung.py (Zählersprung).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from backend.tests.test_daten_checker_handgriff_wirkt import (
    E54_TAG, E54_TAG2, _e54_anlage, _e54_lage, _e54_pruefe, _e54_spiegel_ts, _e54_tz, _e54_wirkung,
)
from backend.tests.test_s5_e2_checker_kanal_mengen import uhr  # noqa: F401 — Fixture `uhr`
from backend.tests.werkzeug_befund import befund_op, befund_params

PV = "inv:1:pv_erzeugung_kwh"


async def _ha_zeilen_loeschen(ds, entity: str, von: datetime, bis: datetime) -> None:
    """Home Assistant verliert die Stunden ``[von, bis)`` eines Sensors (Recorder der Welt)."""
    from sqlalchemy import text

    with ds.svc._engine.begin() as c:
        c.execute(text("DELETE FROM statistics WHERE metadata_id = (SELECT id FROM statistics_meta WHERE statistic_id = :s) "
                       "AND start_ts >= :a AND start_ts < :b"), {"s": entity, "a": von.timestamp(), "b": bis.timestamp()})


async def _pv_entity(ds) -> str:
    from sqlalchemy import select

    from backend.models.kanal import FAMILIE_SPIEGEL, Kanal, KanalQuelle

    return (await ds.db.execute(select(KanalQuelle.statistic_id).join(Kanal, Kanal.id == KanalQuelle.kanal_id).where(
        Kanal.anlage_id == ds.aid, Kanal.key == PV, KanalQuelle.familie == FAMILIE_SPIEGEL))).scalars().first()


# ── C1: gespeicherte Stundenwerte gegen Home Assistant ─────────────────────────────────────────────────────────────────


async def test_4b_w11_stundenwerte_weichen_ab_wirkt(uhr, monkeypatch):  # noqa: F811
    """W-11: der PV-Spiegel trägt ab 10.06. 12:00 +10 kWh, Home Assistant nicht (dort berichtigt) ⇒ Befund mit «Aus Home
    Assistant neu übernehmen» am 10.06.; der Knopf übernimmt HAs Statistik ⇒ die Prüfung ist still."""
    from backend.tests.test_n790_drift_handgriff import _spiegel_veraltet

    async with _e54_lage("M01", monkeypatch, spiegel=True) as ds:
        await _spiegel_veraltet(ds, PV, _e54_spiegel_ts(E54_TAG, 12), 10.0)
        nachher = await _e54_wirkung(ds, "_check_stundenwerte_gegen_ha", "stundenwerte_weichen_von_ha_ab",
                                     "spiegel_abgleich_tag", {"datum": E54_TAG.isoformat()})
    assert nachher == []


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_weiche"])
async def test_4b_kanal_tag_fragt_gespeichert_gleich_ha(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """Dieselbe Lage an einem Kanal-Tag: die Tageswert-Prüfung meldet nichts (der Schlüssel kommt aus den gespeicherten
    Stunden — ein «Tag neu aufbauen» änderte dort nichts), die Frage «gespeichert = HA?» meldet die erste Stunde.
    Sprengsatz: ohne Weiche (jeder Schlüssel gilt als Tageszeile) ⇒ die Tageswert-Prüfung meldet den Tag zusätzlich."""
    from backend.services.energie_profil import mengen_weiche_bereich as wb
    from backend.tests.test_n790_drift_handgriff import _spiegel_veraltet

    if sprengsatz == "ohne_weiche":
        monkeypatch.setattr(wb.WeichenBereich, "aus_kanal", lambda self, d, k: False)
    async with _e54_lage("M01", monkeypatch, spiegel=True) as ds:
        await _spiegel_veraltet(ds, PV, _e54_spiegel_ts(E54_TAG, 12), 10.0)
        drift = [e.code for e in await _e54_pruefe(ds, "_check_datenquelle_drift")]
        stunden = await _e54_pruefe(ds, "_check_stundenwerte_gegen_ha")
    (e,) = stunden
    assert e.code == "stundenwerte_weichen_von_ha_ab" and "10.06.2026 12:00 Uhr" in e.meldung
    if sprengsatz == "gebaut":
        assert drift == ["drift_ok"]
    else:
        assert "drift_tag" in drift


@pytest.mark.parametrize("sprengsatz", ["gebaut", "uebernimmt_immer"])
async def test_4b_ha_ohne_zeilen_im_block_auskunft_ohne_knopf(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """Home Assistant verliert die Stunden ab 10.06. (dort gelöscht), eedc hat sie gespeichert: der Abgleich ließe sie stehen
    (er wirft keine Historie weg) ⇒ Auskunft ohne Knopf (M1). Sprengsatz: die Prüfung «übernimmt der Abgleich?» sagt immer
    ja ⇒ ein Knopf, nach dem der Befund bleibt."""
    from backend.services.daten_checker.datenquelle import stundenwerte as sw

    if sprengsatz == "uebernimmt_immer":
        async def _ja(*_a, **_k):
            return True
        monkeypatch.setattr(sw, "_uebernimmt", _ja)
    async with _e54_lage("M01", monkeypatch, spiegel=True) as ds:
        await _ha_zeilen_loeschen(ds, await _pv_entity(ds), datetime(2026, 6, 10), datetime(2026, 8, 1))
        vorher = await _e54_pruefe(ds, "_check_stundenwerte_gegen_ha")
        if sprengsatz == "gebaut":
            (e,) = vorher
            assert e.code == "stundenwerte_ha_fuehrt_teil_nicht" and e.action is None
            assert "einen Teil der Stunden nicht mehr" in e.meldung
            return
        (e,) = [x for x in vorher if x.code == "stundenwerte_weichen_von_ha_ab"]
        nachher = await _e54_wirkung(ds, "_check_stundenwerte_gegen_ha", e.code, befund_op(e), befund_params(e))
    assert "stundenwerte_weichen_von_ha_ab" in nachher      # der Knopf beseitigt ihn nicht — darum gibt es ihn nicht


@pytest.mark.parametrize("sprengsatz", ["gebaut", "als_kanal"])
async def test_4b_w11_drift_komponente_wirkt(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """W-11 (seit 4b): die Tageszeile des 10.06. trägt für die Wallbox 10 kWh mehr, als ein Neu-Aufbau aus Home Assistant
    schriebe (Bestandstag) ⇒ «Wallbox: 1 Tag(e) weichen … ab» mit «Tag neu aufbauen»; neu aufgebaut ⇒ still. Bis 4b belegte
    ``test_n790::test_c_kette_ueber_plan_und_ausfuehren`` den Code am Kanal-Tag — dort fragt seitdem
    ``stundenwerte_weichen_von_ha_ab``. Sprengsatz: die Weiche nennt den Tag Kanal-Tag ⇒ die Prüfung vergleicht ihn nicht."""
    from backend.services.energie_profil import mengen_weiche_bereich as wb

    if sprengsatz == "als_kanal":
        monkeypatch.setattr(wb.WeichenBereich, "aus_kanal", lambda self, d, k: True)
    async with _e54_lage("M08", monkeypatch, spiegel=False) as ds:
        tz = await _e54_tz(ds, E54_TAG)
        tz.komponenten_kwh = {k: (v - 10.0 if k.startswith("wallbox_") else v) for k, v in tz.komponenten_kwh.items()}
        await ds.db.commit()
        if sprengsatz == "als_kanal":
            assert "drift_komponente" not in [x.code for x in await _e54_pruefe(ds, "_check_datenquelle_drift")]
            return
        nachher = await _e54_wirkung(ds, "_check_datenquelle_drift", "drift_komponente", "reaggregate_day",
                                     {"datum": E54_TAG.isoformat()})
    assert nachher == ["drift_ok"]


# ── C1 Gegenrichtung: Tageswert eines Geräts ohne Betrieb ─────────────────────────────────────────────────────────────


async def _wallbox_still(ds, ab: date) -> int:
    a = await _e54_anlage(ds)
    (wb,) = [i for i in a.investitionen if i.typ == "wallbox"]
    wb.stilllegungsdatum = ab
    await ds.db.commit()
    return wb.id


async def test_4b_w11_tageswert_ohne_betrieb_wirkt(uhr, monkeypatch):  # noqa: F811
    """W-11: die Wallbox ist ab 10.06. stillgelegt, die Tageszeilen danach tragen noch ihre Ladung ⇒ Befund mit der Tagesliste;
    neu aufgebaut schreibt eedc für sie nichts mehr ⇒ der Befund ist weg."""
    async with _e54_lage("M08", monkeypatch, spiegel=False) as ds:
        await _wallbox_still(ds, E54_TAG)
        (e,) = [x for x in await _e54_pruefe(ds, "_check_datenquelle_drift") if x.code == "tageswert_ohne_betrieb"]
        tage = befund_params(e)["tage"]
        assert befund_op(e) == "reaggregate_range" and E54_TAG.isoformat() not in tage and tage
        # Abschnitt 6 (Wortlaut): Home Assistant führt den Wert weiter; eedc rechnet ihn nur nicht mit — kein «wie in HA».
        assert "Danach steht dort kein Wert mehr." in e.details and "wie in Home Assistant" not in e.details, e.details
        nachher = await _e54_wirkung(ds, "_check_datenquelle_drift", "tageswert_ohne_betrieb", "reaggregate_range",
                                     {"tage": tage})
    assert "tageswert_ohne_betrieb" not in nachher


@pytest.mark.parametrize("sprengsatz", ["gebaut", "in_betrieb"])
async def test_4b_tageswert_ohne_betrieb_nur_ausser_betrieb(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """Ohne Stilllegung meldet die Gegenrichtung nichts (das Gerät hat an jedem Tag ein Ziel); Sprengsatz: die Wallbox gilt als
    an keinem Tag in Betrieb ⇒ jeder Tag mit Ladung erscheint."""
    from backend.models.investition import Investition

    if sprengsatz == "in_betrieb":
        echt = Investition.ist_aktiv_an
        monkeypatch.setattr(Investition, "ist_aktiv_an", lambda self, d: False if self.typ == "wallbox" else echt(self, d))
    async with _e54_lage("M08", monkeypatch, spiegel=False) as ds:
        codes = [x.code for x in await _e54_pruefe(ds, "_check_datenquelle_drift")]
    assert ("tageswert_ohne_betrieb" in codes) == (sprengsatz == "in_betrieb")


# ── Bereichsform = Schreiber ────────────────────────────────────────────────────────────────────────────────────────


async def test_4b_weichen_der_tage_gleich_mengen_weiche(uhr, monkeypatch):  # noqa: F811
    """Je Tag des Juni dieselbe Weiche wie der Schreiber (Gruppen, Bilanz-Ziele, Geräte-Schlüssel, Präfixe); Sprengsatz am
    Ende: ein Tag ohne Kanal-Tag gilt als Bestandstag (``KEINE_WEICHE``)."""
    from backend.services.energie_profil.mengen_weiche import KEINE_WEICHE, mengen_weiche
    from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage

    async with _e54_lage("M08", monkeypatch, spiegel=True) as ds:
        a = await _e54_anlage(ds)
        von, bis = date(2026, 6, 1), date(2026, 6, 30)
        wb = await weichen_der_tage(ds.db, ds.aid, von, bis)
        kanal = 0
        for i in range((bis - von).days + 1):
            d = von + timedelta(days=i)
            w1, w2 = await mengen_weiche(ds.db, a, d), wb.weiche(d)
            assert (w1.gruppen, w1.bilanz_ziele, w1.geraete_schluessel, w1.praefixe) == (
                w2.gruppen, w2.bilanz_ziele, w2.geraete_schluessel, w2.praefixe), d
            kanal += bool(w1.gruppen)
        assert kanal > 20
        assert wb.weiche(date(2025, 1, 1)) is KEINE_WEICHE


# ── C2: Tagesliste ohne gehaltene Tage ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_vermerk"])
async def test_4b_tagesliste_ohne_gehaltene_tage(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """Zwei Tage ohne Tageswerte (10./11.06.); der 11.06. ist als gehalten vermerkt (behaltene Werte, der Tagesweg bildet ihn
    nicht neu) ⇒ «Tage neu aufbauen» nur über den 10.06., keine Einzelzeile mit Knopf über den 11.06. Sprengsatz: ohne Vermerk
    ⇒ beide Tage."""
    from backend.services.daten_checker.datenquelle import behalten, ha_vergleich
    from backend.services.snapshot import gehaltene_tage
    from backend.tests.test_daten_checker_handgriff_wirkt import _e54_tage_loeschen

    async def _haelt(*_a, **_k):
        return True

    async def _vermerk(_db, _aid, _eingefroren):   # der Vermerk des Tagesweges (Feld mit behaltenen Werten)
        return {E54_TAG2: [(PV, gehaltene_tage.GRUND_OHNE_STUNDEN, None)]} if sprengsatz == "gebaut" else {}

    monkeypatch.setattr(behalten, "_haelt_noch", _haelt)
    monkeypatch.setattr(ha_vergleich, "_gehaltene_tage", _vermerk)
    async with _e54_lage("M01", monkeypatch, spiegel=False) as ds:
        await _e54_tage_loeschen(ds, (E54_TAG, E54_TAG2))
        befunde = await _e54_pruefe(ds, "_check_leere_tage_trotz_zaehler")
    (summe,) = [x for x in befunde if x.code == "tageswerte_fehlen_tage"]
    einzeln = [befund_params(x)["datum"] for x in befunde if x.code == "tageswerte_fehlen_tag"]
    if sprengsatz == "gebaut":
        assert befund_params(summe) == {"tage": [E54_TAG.isoformat()]} and einzeln == [E54_TAG.isoformat()]
        assert "2026-06-11" not in summe.meldung      # der gehaltene Tag ist kein Befund (der Vergleich nimmt ihn aus)
    else:
        assert befund_params(summe) == {"tage": [E54_TAG.isoformat(), E54_TAG2.isoformat()]}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "bereich"])
async def test_4b_tagesliste_fasst_keinen_tag_dazwischen_an(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """``reaggregate_range`` mit ``params.tage`` [08.06., 10.06.] baut genau diese zwei Tage; der 09.06. bleibt unberührt
    (seine Tageszeile behält eine Marke). Sprengsatz: derselbe Lauf mit ``von``/``bis`` baut auch den 09.06."""
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    async with _e54_lage("M01", monkeypatch, spiegel=False) as ds:
        mitte = await _e54_tz(ds, date(2026, 6, 9))
        mitte.komponenten_kwh = {**mitte.komponenten_kwh, "marke_4b": 1.0}
        await ds.db.commit()
        params = ({"tage": ["2026-06-08", "2026-06-10"]} if sprengsatz == "gebaut"
                  else {"von": "2026-06-08", "bis": "2026-06-10"})
        p = await plan(RepairOperationRequest(anlage_id=ds.aid, operation=RepairOperationType.REAGGREGATE_RANGE,
                                              params=params), ds.db)
        r = await execute(p.plan_id, ds.db)
        ds.db.expire_all()
        mitte = await _e54_tz(ds, date(2026, 6, 9))
    assert r.operation_summary["erfolgreich"] == (2 if sprengsatz == "gebaut" else 3)
    assert ("marke_4b" in (mitte.komponenten_kwh or {})) == (sprengsatz == "gebaut")


async def test_4b_tagesliste_grenzen_des_plans():
    """Die Tagesliste: höchstens 31 Tage, nur Tage vor heute — sonst sagt der Plan, warum."""
    from types import SimpleNamespace

    from backend.services.repair_bereich import plan_tagesliste
    from backend.tests.test_s5_e2_checker_kanal_mengen import HEUTE, heute_fest

    zu_viele = SimpleNamespace(anlage_id=1, params={"tage": [(HEUTE - timedelta(days=i + 1)).isoformat() for i in range(32)]})
    mit_heute = SimpleNamespace(anlage_id=1, params={"tage": [HEUTE.isoformat()]})
    with heute_fest():
        with pytest.raises(ValueError, match="32 Tage übersteigen"):
            await plan_tagesliste(zu_viele, None)
        with pytest.raises(ValueError, match="erst morgen"):
            await plan_tagesliste(mit_heute, None)


# ── ha_zaehlersprung: dasselbe Fenster wie der Vergleich ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "fenster_30"])
async def test_4b_zaehlersprung_im_fenster_des_vergleichs(db, monkeypatch, sprengsatz):
    """Ein Sprung 60 Tage vor «jetzt» liegt im Fenster des Vergleichs (90 Tage) ⇒ Befund; Sprengsatz: das alte Fenster
    (30 Tage) ⇒ still — die Spitze am Tag aus den gespeicherten Stunden wäre stumm (Lab Anl. 5, 25.10.)."""
    from backend.models.anlage import Anlage
    from backend.models.kanal import ART_SUM, FAMILIE_SPIEGEL, Kanal, KanalQuelle, KanalStatistik
    from backend.services.daten_checker.datenquelle import ha_sprung
    from backend.tests.test_n586_checker_ha_zaehlersprung import JETZT, _reihe

    if sprengsatz == "fenster_30":
        monkeypatch.setattr(ha_sprung, "FENSTER_TAGE", 30)
    a = Anlage(anlagenname="4b", leistung_kwp=10.0)
    db.add(a)
    await db.flush()
    k = Kanal(anlage_id=a.id, key="basis:pv_gesamt", einheit="kWh", art=ART_SUM)
    db.add(k)
    await db.flush()
    z = _reihe(48, reset_bei=20, rueckkehr_bei=23)
    db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=z[0][0] - 3600, familie=FAMILIE_SPIEGEL, statistic_id="sensor.pv", offset=0.0))
    db.add_all([KanalStatistik(kanal_id=k.id, start_ts=ts, state=st, sum=su, familie=FAMILIE_SPIEGEL) for ts, st, su in z])
    await db.commit()

    class _P(ha_sprung.HaZaehlersprungChecks):
        def __init__(self, db):
            self.db = db

    funde = await _P(db)._check_ha_zaehlersprung(a, jetzt=JETZT + timedelta(days=60))
    assert [e.code for e in funde] == (["ha_zaehlersprung"] if sprengsatz == "gebaut" else [])


# ── Punkt 3: der Vermerk geht mit der Anlage ─────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_aufraeumen"])
async def test_4b_vermerk_geht_mit_der_anlage(db, monkeypatch, sprengsatz):
    """«Anlage löschen» löscht den Vermerk ``gehaltene_tage:<Anlage>``; Sprengsatz: ohne Aufräumen bleibt er stehen."""
    from backend.api.routes.anlagen import delete_anlage
    from backend.models.anlage import Anlage
    from backend.models.settings import Settings
    from backend.services.snapshot import gehaltene_tage

    if sprengsatz == "ohne_aufraeumen":
        async def _nichts(*_a, **_k):
            return None
        monkeypatch.setattr(gehaltene_tage, "loeschen", _nichts)
    a = Anlage(anlagenname="4b-weg", leistung_kwp=5.0)
    db.add(a)
    await db.flush()
    await gehaltene_tage.vermerke(db, a.id, date(2026, 11, 1), {PV: (gehaltene_tage.GRUND_OHNE_STUNDEN, None)})
    await db.commit()
    await delete_anlage(a.id, db)
    await db.commit()
    bleibt = await db.get(Settings, gehaltene_tage.PRAEFIX + str(a.id))
    assert (bleibt is None) == (sprengsatz == "gebaut")


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_gehalten"])
async def test_4b_tagesliste_nennt_nur_wirksame_tage(monkeypatch, sprengsatz):
    """``neu_aufbau.tagesliste`` (alle Sammelzeilen): ohne heute, ohne gehaltene Tage, höchstens 31 (die jüngsten), der Rest als
    Zahl; der Satz nennt die Tage und die gehaltenen. Sprengsatz: kein gehaltener Tag ⇒ der Tag steht in der Liste."""
    from backend.services.daten_checker.datenquelle import neu_aufbau
    from backend.tests.test_s5_e2_checker_kanal_mengen import HEUTE as heute, heute_fest

    tage = [heute - timedelta(days=i) for i in range(0, 40)]
    gehalten = heute - timedelta(days=3)

    async def _gehalten(_db, _anlage, _tage):
        return {gehalten} if sprengsatz == "gebaut" else set()

    monkeypatch.setattr(neu_aufbau, "gehaltene_tage", _gehalten)
    with heute_fest():
        liste, weitere, n = await neu_aufbau.tagesliste(None, object(), tage)
    assert heute not in liste and len(liste) == 31 and liste == sorted(liste)
    assert (gehalten in liste) == (sprengsatz == "ohne_gehalten")
    assert weitere == (39 - 31 - (1 if sprengsatz == "gebaut" else 0)) and n == (1 if sprengsatz == "gebaut" else 0)
    satz = neu_aufbau.liste_text(liste, weitere, n)
    assert "diese 31 Tage neu auf" in satz and ("wegen behaltener Werte nicht neu" in satz) == (sprengsatz == "gebaut")


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_pruefung"])
async def test_4b_aeltere_quelle_ohne_wirkung_ohne_knopf(uhr, monkeypatch, sprengsatz):  # noqa: F811
    """M1 an «Aggregate aus älterer Quelle» (gemessen an der Lab-Kopie, Anl. 4: der Knopf baute 0 Tage, «keine_live_zuordnung»):
    ohne Leistungs-/Zählerzuordnung bietet die Zeile keinen Knopf und sagt, warum. Sprengsatz: ohne die Prüfung ⇒ ein Knopf,
    der nichts schreibt."""
    from backend.services.daten_checker.datenquelle import quellen

    if sprengsatz == "ohne_pruefung":
        async def _immer(*_a, **_k):
            return None
        monkeypatch.setattr(quellen, "_neuaufbau_schreibt", _immer)
    async with _e54_lage("M01", monkeypatch, spiegel=False) as ds:
        a = await _e54_anlage(ds)
        a.sensor_mapping = {**a.sensor_mapping, "basis": {k: v for k, v in (a.sensor_mapping.get("basis") or {}).items()
                                                          if k != "live"}}
        tz = await _e54_tz(ds, date(2026, 7, 3))
        tz.source_provenance = {k: {**v, "source": "auto:monatsabschluss"} for k, v in tz.source_provenance.items()}
        await ds.db.commit()
        (e,) = [x for x in await _e54_pruefe(ds, "_check_datenquelle_status")
                if x.code == "datenquelle_aggregate_aeltere_quelle"]
    if sprengsatz == "gebaut":
        assert e.action is None and "Leistungs- oder Zähler-Zuordnung" in e.details
    else:
        assert befund_op(e) == "reaggregate_range"
