"""Nachtrag N6 «Ein Sensor je Feld» — Rest N5 und Funde der siebten Nachmessung und der Abnahme an der Produktiv-Kopie
(Auftrag ``auftrag-bau-nachtrag-n6-2026-11-27.md``, Regel Gernot «der Monat ist die Summe der Tage»).

Je Punkt eine Probe, die mit der Regel fällt (Sprengsatz), lauffähig in Berlin, UTC und Auckland:

* Punkt 1 (R2) — Wärmepumpe im laufenden Monat, Zustand «Bestand», 04.07. 12:20: der Heute-Lauf hat den Strom des 04.07.
  geschrieben, die Wärme des Tages fehlt noch. Strom und Wärme kommen aus derselben Tagesmenge oder beide wie in 4.3.2
  (Arbeitszahl 3,0). Sprengsatz «nur der Beginn zählt» ⇒ Wärme ohne den heutigen Tag (Arbeitszahl < 3).
* Punkt 2 (R3) — gespeicherte Monatszeile im laufenden Monat ist ein Zwischenstand: *Cockpit → Monat* = Σ der Tage (820,8).
  Sprengsatz «Zwischenstand gilt» ⇒ die Modul-Felder der HA-Monatsstatistik (226,8).
* Punkt 3 (R5) — der Daten-Checker nennt den flachen String neben dem Anlagenzähler im laufenden Monat (Zustand «Bestand»).
  Sprengsatz «nur vergangene Kanal-Monate» ⇒ kein Befund.
* Punkt 4 (R4) — ein vergangener Monat ohne Abschluss folgt den Tagen wie der laufende: Juni mit Tageslücke = Σ Tage (522).
  Sprengsatz «Tage tragen nicht» ⇒ die HA-Monatsstatistik (540).
* Punkt 5 — ein Tag, den der Lauf wegen behaltener Werte stehen lässt, bleibt im Vermerk (Befund «… wird nicht neu gebildet»).
  Sprengsatz «ohne Commit» ⇒ der Vermerk ist weg.
* Punkt P1 (Abnahme F1/F2) — Übernahme beim Update ohne Werte davor: der Daten-Checker nennt «Quelle gewechselt» und den
  gespeicherten Monatswert, der danach abweicht. Sprengsatz «keine Spur» ⇒ beides fehlt.

Schwesterdateien: ``test_ein_sensor_je_feld_n5.py`` (Welt P1/P4), ``test_ein_sensor_je_feld_update.py`` (Welt des Updates),
``achsen_matrix.py`` / ``pv_achse_matrix.py`` (gestellte Anlagen).
"""

from __future__ import annotations

import shutil
import tempfile
import time as _zeit
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, text

from backend.tests import achsen_matrix as am
from backend.tests import pv_achse_matrix as mx

FORM_F1 = am.Form("N6F1", "N6: Netz, Speicher, Wärmepumpe", ("netz", "speicher", "wp"), ("P1",), pv="F15", geraete=(
    am.Geraet("Akku", "speicher", {"ladung_kwh": am.stunden(0.5, 10, 16), "entladung_kwh": am.stunden(0.4, 18, 23)},
              parameter={"kapazitaet_kwh": 10.0}),
    am.Geraet("WP", "waermepumpe", {"stromverbrauch_kwh": am.immer(0.3), "waerme_kwh": am.immer(0.9)},
              parameter={"alter_energietraeger": "gas", "alter_preis_cent_kwh": 10.0}),
))


async def _cockpit(db, aid: int, monat: int) -> dict:
    import backend.api.routes.aktueller_monat as AM
    from backend.services.kanal import merken

    merken.invalidiere(aid)
    r = await AM.get_aktueller_monat(anlage_id=aid, jahr=mx.JAHR, monat=monat, db=db)
    await db.rollback()
    merken.invalidiere(aid)
    return r.model_dump(mode="json")


def _ts(t: datetime) -> float:
    return _zeit.mktime(t.timetuple())


# ── Punkt 1 · Wärmepumpe: Strom und Wärme aus denselben Tagen ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "nur_beginn"])
async def test_p1_wp_strom_und_waerme_aus_denselben_tagen(monkeypatch, sprengsatz):
    """04.07. 12:20, Zustand «Bestand»: der Heute-Lauf hat den 04.07. geschrieben (Strom 3,6 bis 12:00), die Wärme des 04.07.
    liegt noch nicht in den Tageswerten. Gebaut: Strom- und Wärme-Tage sind nicht dieselben ⇒ beide wie in 4.3.2 (HA-Statistik):
    25,2 / 75,6, Arbeitszahl 3,0. Sprengsatz (nur der gemeinsame Beginn zählt, wie N5) ⇒ Wärme ohne den heutigen Tag."""
    import backend.api.routes.aktueller_monat.tage_tragen as TT

    if sprengsatz == "nur_beginn":
        monkeypatch.setattr(TT, "_wp_tage_gleich", lambda _m: True)
    t2345, t1220 = datetime(2026, 7, 3, 23, 45), datetime(2026, 7, 4, 12, 20)
    monkeypatch.setattr(mx, "JETZT", t2345)
    monkeypatch.setattr(am, "JETZT", t2345, raising=False)
    monkeypatch.setattr(mx, "REIHE_BIS", datetime(2026, 7, 4, 12))
    verz = tempfile.mkdtemp(prefix="eedc-n6-p1-")
    try:
        engine, db = await mx._neue_db(f"{verz}/x.db")
        try:
            svc = am.seed_ha(FORM_F1)
            aid, _ids = await am.seed_anlage(db, FORM_F1)
            with am.umgebung(FORM_F1, svc):
                await mx.aggregiere_tage(db, FORM_F1.pvform, aid, am.TAGE_JUNI + am.TAGE_JULI)
                await mx.baue_abgeleitete_nach_tagen(engine, aid)
            monkeypatch.setattr(mx, "JETZT", t1220)
            monkeypatch.setattr(am, "JETZT", t1220, raising=False)
            with am.umgebung(FORM_F1, svc):
                await mx.aggregiere_tage(db, FORM_F1.pvform, aid, (date(2026, 7, 3), date(2026, 7, 4)))
                await mx.baue_abgeleitete_nach_tagen(engine, aid)
                c = await _cockpit(db, aid, 7)
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)
    strom, waerme = c["wp_strom_kwh"], c["wp_waerme_kwh"]
    print("N6-P1", sprengsatz, strom, waerme)
    if sprengsatz == "gebaut":
        assert strom == pytest.approx(25.2, abs=0.05) and waerme == pytest.approx(75.6, abs=0.05), (strom, waerme)
        assert waerme / strom == pytest.approx(3.0, abs=0.01)
    else:
        assert waerme / strom < 2.9, (strom, waerme)


# ── Punkt 2 · gespeicherte Monatszeile im laufenden Monat ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "zwischenstand_gilt"])
async def test_p2_zwischenstand_im_laufenden_monat(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Welt N5-P1 (PV-Modul 1 wechselt am 15.11. mit «bleiben», MQTT-Modul 3 daneben), dazu eine gespeicherte Monatszeile
    November (Modul 1 = 100,0). *Cockpit → Monat* = Σ der Tage; Sprengsatz ⇒ die Modul-Felder der HA-Monatsstatistik."""
    import backend.api.routes.aktueller_monat as AM
    import backend.tests.test_ein_sensor_je_feld_keine as K
    import backend.tests.test_ein_sensor_je_feld_n5 as N5
    import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
    from backend.api.routes.monatsdaten import MonatsdatenCreate, create_monatsdaten

    if sprengsatz == "zwischenstand_gilt":
        monkeypatch.setattr(AM, "_zwischenstand", lambda *_a, **_k: frozenset())
    w = await N5._welt_bis_jetzt(db, monkeypatch)
    tage = [date(2026, 11, d) for d in range(1, N5.JETZT.day + 1)]
    summe = round(sum((await K.sicht(w, "pv_1", tage)).values()) + sum((await K.sicht(w, "pv_3", tage)).values()), 2)
    await create_monatsdaten(MonatsdatenCreate.model_validate({
        "anlage_id": w.a.id, "jahr": 2026, "monat": 11, "einspeisung_kwh": 0.0, "netzbezug_kwh": 0.0, "geprueft_gegen": {},
        "investitionen_daten": {"1": {"pv_erzeugung_kwh": 100.0, "geprueft_gegen": {}}}}), None, w.db)
    await w.db.commit()
    res = await N5._cockpit_monat(w, 2026, 11)
    print("N6-P2", sprengsatz, res.pv_erzeugung_kwh, "Σ Tage", summe)
    if sprengsatz == "gebaut":
        assert res.pv_erzeugung_kwh == pytest.approx(summe, abs=0.01), (res.pv_erzeugung_kwh, summe)
        assert res.feld_quellen["pv_erzeugung_kwh"].quelle == "tagesebene"
        from backend.services.jahres_aggregat import baue_jahr

        P.frisch(w)
        jahr = await baue_jahr(w.db, w.a.id, 2026, heute=N5.JETZT.date())
        await w.db.rollback()
        assert next(d for d in jahr["monate"] if d["monat"] == 11)["pv_erzeugung_kwh"] == pytest.approx(summe, abs=0.01)
    else:
        assert abs(res.pv_erzeugung_kwh - summe) > 100, (res.pv_erzeugung_kwh, summe)


from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: E402,F401


# ── Punkt 3 · flacher String neben dem Anlagenzähler, laufender Monat ─────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "nur_vergangene"])
async def test_p3_checker_nennt_flachen_string_im_laufenden_monat(monkeypatch, sprengsatz):
    """Form F02 (Anlagenzähler 21 je Tag, Süd-Zähler flach, West 6, Balkon 3), Juli läuft (01.–03.07.), Zustand «Bestand» (kein
    Spiegel). Der Befund «Anlagenzähler zählt mehr als die Strings» nennt 07/2026, den Anlagenzähler (63), die Summe der Geräte
    (27) und den String Süd mit 0 kWh. Sprengsatz (nur abgeschlossene Kanal-Monate wie bis N6) ⇒ kein Befund für Juli."""
    from backend.services.daten_checker import DatenChecker
    from backend.services.daten_checker.datenquelle import messpunkt as MP

    if sprengsatz == "nur_vergangene":
        async def _nichts(*_a, **_k):
            return None
        monkeypatch.setattr(MP.MesspunktChecks, "_messpunkt_laufend", _nichts)
    form = mx.FORMEN["F02"]
    verz = tempfile.mkdtemp(prefix="eedc-n6-p3-")
    try:
        engine, db = await mx._neue_db(f"{verz}/x.db")
        try:
            aid, _ids = await mx.seed_anlage(db, form)
            svc = mx.seed_ha(form, abweichung={"sensor.pv_sued": ((lambda _t: 0.0), None)})
            with mx._umgebung(svc):
                await mx.aggregiere_tage(db, form, aid, mx.TAGE_JULI)
                res = await DatenChecker(db).check_anlage(aid)
                await db.rollback()
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)
    bef = [e for e in res.ergebnisse if e.code == "messpunkt_zaehler_mehr_als_strings"]
    print("N6-P3", sprengsatz, [(e.meldung, e.details) for e in bef])
    if sprengsatz == "gebaut":
        assert len(bef) == 1, [e.code for e in res.ergebnisse]
        d = bef[0].details
        assert "07/2026" in d and "63" in d and "27" in d and "Süd" in d, d
    else:
        assert not bef


# ── Punkt 4 · vergangener Monat ohne Abschluss folgt den Tagen ───────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "tage_tragen_nicht"])
async def test_p4_vergangener_monat_folgt_den_tagen(monkeypatch, sprengsatz):
    """Form wie N7-F2, Zustand «Bestand», Uhr 04.07.: Juni ohne Abschluss, der 15.06. ohne Tages- und Stundenzeilen. *Cockpit →
    Monat* Juni = Σ der Tage (522, der Tag fehlt wie in *Energieprofil → Monat*; der Daten-Checker nennt ihn). Sprengsatz (die
    Tage tragen den vergangenen Monat nicht, wie bis N6) ⇒ die HA-Monatsstatistik (540)."""
    import backend.api.routes.aktueller_monat as AM

    if sprengsatz == "tage_tragen_nicht":
        monkeypatch.setattr(AM, "_tage_tragen", lambda *_a, **_k: frozenset())
    verz = tempfile.mkdtemp(prefix="eedc-n6-p4-")
    try:
        engine, db = await mx._neue_db(f"{verz}/x.db")
        try:
            svc = am.seed_ha(FORM_F1)
            aid, _ids = await am.seed_anlage(db, FORM_F1)
            with am.umgebung(FORM_F1, svc):
                await mx.aggregiere_tage(db, FORM_F1.pvform, aid, am.TAGE_JUNI + am.TAGE_JULI)
                for tab in ("tages_zusammenfassung", "tages_energie_profil"):
                    await db.execute(text(f"delete from {tab} where anlage_id=:a and datum=:d"), {"a": aid, "d": "2026-06-15"})
                await db.commit()
                c = await _cockpit(db, aid, 6)
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)
    print("N6-P4", sprengsatz, c["pv_erzeugung_kwh"], (c.get("feld_quellen") or {}).get("pv_erzeugung_kwh"))
    if sprengsatz == "gebaut":
        assert c["pv_erzeugung_kwh"] == pytest.approx(522.0, abs=0.05), c["pv_erzeugung_kwh"]
        assert c["feld_quellen"]["pv_erzeugung_kwh"]["quelle"] == "tagesebene"
    else:
        assert c["pv_erzeugung_kwh"] == pytest.approx(540.0, abs=0.05), c["pv_erzeugung_kwh"]


# ── Punkt 5 · der Vermerk eines gehaltenen Tags überlebt den Lauf ─────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_commit"])
async def test_p5_vermerk_ueberlebt_den_lauf(db, monkeypatch, sprengsatz):
    """Der Lauf bildet einen Tag (``korrektur_lauf._ein_tag``); der Tagesweg hält ihn wegen behaltener Werte und vermerkt das
    Feld (``gehaltene_tage.vermerke``), dann ``TagBleibtEingefroren``. Gebaut: der Vermerk steht danach in der Datenbank.
    Sprengsatz (der Lauf nimmt die Sitzung ohne Commit zurück, wie bis N6) ⇒ kein Vermerk."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from backend.models.anlage import Anlage
    from backend.services import repair_orchestrator as RO
    from backend.services.snapshot import gehaltene_tage
    from backend.services.snapshot.eingefroren import TagBleibtEingefroren
    from backend.services.zuordnung_wechsel import korrektur_lauf as KL

    a = Anlage(anlagenname="N6-P5", leistung_kwp=5.0)
    db.add(a)
    await db.commit()
    tag = date(2026, 11, 21)

    async def _haelt(anlage, datum, s):
        await gehaltene_tage.vermerke(s, anlage.id, datum, {"inv:1:pv_erzeugung_kwh": (gehaltene_tage.GRUND_OHNE_STUNDEN, None)})
        raise TagBleibtEingefroren("Der Tag bleibt unverändert")
    monkeypatch.setattr(RO, "_reparatur_aggregat", _haelt)
    if sprengsatz == "ohne_commit":
        monkeypatch.setattr(KL, "_vermerk_sichern", lambda *_a, **_k: _nichts_async())
    sitzungen = async_sessionmaker(db.bind, class_=AsyncSession, expire_on_commit=False)
    with pytest.raises(TagBleibtEingefroren):
        await KL._ein_tag(sitzungen, a.id, tag)
    async with sitzungen() as s:
        vermerk = await gehaltene_tage.lade(s, a.id)
    print("N6-P5", sprengsatz, vermerk)
    if sprengsatz == "gebaut":
        assert vermerk == {"inv:1:pv_erzeugung_kwh": {tag: (gehaltene_tage.GRUND_OHNE_STUNDEN, None)}}
    else:
        assert vermerk == {}


async def _nichts_async():
    return None


# ── Punkt P1 · Übernahme beim Update ohne Werte davor (Abnahme Produktiv-Kopie F1/F2) ───────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "keine_spur"])
async def test_pp1_uebernahme_ohne_werte_davor(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    """Welt des Updates (Wallbox A → B wie bis 4.3.2), aber die Statistik von B beginnt am 25.09., vor jedem Wert, den eedc für
    das Feld hat (A ab 30.09.) — wie die Wallbox an der Produktiv-Kopie (ab 31.10.2024). Der Einzug legt keine Zeile an (keine
    behaltenen Werte). Gespeichert ist für Oktober 500 kWh, die Quelle ergibt danach 24 × 1,1 × 31 (+ 1 h). Gebaut: der
    Daten-Checker nennt «Quelle gewechselt» (ohne Werte davor, mit der Zahl der neu gebildeten Tage) und den Oktober als
    «gespeicherter Monatswert passt nicht mehr». Sprengsatz (keine Spur, wie bis N6) ⇒ beide fehlen."""
    import backend.services.zuordnung_wechsel.uebernahme as UE
    import backend.tests.test_ein_sensor_je_feld_proben as E
    import backend.tests.test_ein_sensor_je_feld_update as U
    import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
    from backend.models.investition import InvestitionMonatsdaten
    from backend.services.daten_checker import DatenChecker

    if sprengsatz == "keine_spur":
        async def _keine(*_a, **_k):
            return {}
        monkeypatch.setattr(UE, "uebernahmen", _keine)
    b_ab = datetime(2026, 9, 25, 0)
    serien = {E.WB: (E.HIST, lambda _e: 1.32), E.WB_NEU: (P.ep(b_ab), lambda _e: 1100.0)}
    w = await U.altbestand(db, monkeypatch, tmp_path, "kanal", serien=serien)
    await U.update(w)
    zeilen = await w.db.execute(text("select count(*) from zuordnung_wechsel where sensor_key=:k and aufgehoben_durch is null"),
                                {"k": E.KEY})
    assert zeilen.scalar() == 0, "ohne Werte davor keine Zeile (H4)"
    w.db.add(InvestitionMonatsdaten(investition_id=2, jahr=2026, monat=10, verbrauch_daten={"ladung_kwh": 500.0}))
    await w.db.commit()
    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    await w.db.rollback()
    qg = [e for e in res.ergebnisse if e.code == "quelle_gewechselt"]
    mu = [e for e in res.ergebnisse if e.code == "monatswert_ueberholt"]
    print("N6-PP1", sprengsatz, [(e.meldung, e.details) for e in qg + mu])
    if sprengsatz == "gebaut":
        assert len(qg) == 1 and "25.09.2026" in qg[0].meldung and "keine Werte" in qg[0].details, qg
        assert [(e.werte["jahr"], e.werte["monat"]) for e in mu] == [(2026, 10)], mu
    else:
        assert not qg and not mu


# ── Punkt P2 · Pfad der Sicherung in der Protokoll-Zeile ──────────────────────────────────────────────────────────────

def test_pp2_pfad_der_sicherung_ohne_doppelten_schraegstrich():
    """Im Add-on liefert ``settings.database_path`` aus ``sqlite+aiosqlite:////data/eedc.db`` den Pfad ``//data/eedc.db`` (POSIX
    behält zwei führende Schrägstriche; Abnahme O2). Die Protokoll-Zeile zeigt ``/data/…``; die Herleitung bleibt. Sprengsatz
    (die Anzeige wie bis N6, ``str(pfad)``) ⇒ ``//data/…``."""
    from pathlib import Path

    from backend.core.config import Settings
    from backend.services.zuordnung_wechsel.einzug import SICHERUNG_ORDNER, _pfad_anzeige

    roh = Path(Settings(database_url="sqlite+aiosqlite:////data/eedc.db").database_path).parent / SICHERUNG_ORDNER / "1-x.zip"
    assert str(roh).startswith("//data/"), str(roh)                     # die Herleitung bleibt, wie sie ist
    assert _pfad_anzeige(roh) == "/data/sicherung-sensoruebernahme/1-x.zip"
    assert str(roh) != _pfad_anzeige(roh)                               # Sprengsatz: die Anzeige wie bis N6
    assert _pfad_anzeige(Path("/tmp/a/b.zip")) == "/tmp/a/b.zip"
