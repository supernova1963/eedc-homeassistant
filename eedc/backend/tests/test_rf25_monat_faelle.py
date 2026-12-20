"""RF-25 Fall-Probe — Energieprofil → Monat: Schlüssel ohne Serie fallen aus Komponenten und Kategorien.

Kein bestehender Test und keine der drei DB-Kopien erreicht den Zweig `if not info: continue` der Komponenten-Phase
(gemessen: Spur über 46 Dateien und DB-Probe, `monat.py:349` am HEAD `766f4ab8`). Durch ihn laufen drei Fälle:
der V2H-Tagesschlüssel ``v2h_<id>`` (Konzept #110 §2.6, `_key_to_serie_info` gibt `None`), ein Schlüssel auf eine
fremde Investition und ein Schlüssel ohne Muster. Dazu eine Stunde ohne PV-Wert (Datenqualität #135).
"""
from __future__ import annotations

from datetime import date

from backend.api.routes.energie_profil.views import get_monatsauswertung
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.tests.factories import anlage, imd, investition, monatsdaten, netz_eingetragen

JAHR, MONAT = 2026, 6


async def test_v2h_fremder_und_kaputter_schluessel_fallen_heraus(db):
    a = await anlage(db)
    pv = await investition(db, a.id, "pv-module", leistung_kwp=5.0)
    ea = await investition(db, a.id, "e-auto", parameter={"v2h_faehig": True})
    d = date(JAHR, MONAT, 3)
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=12, pv_kw=3.0, verbrauch_kw=1.0))
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=13, pv_kw=None, verbrauch_kw=2.0))
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=d, komponenten_kwh={
        f"pv_{pv.id}": 10.0, f"eauto_{ea.id}": 4.0, f"v2h_{ea.id}": 2.0,
        "pv_999999": 5.0, "kaputt": 1.0, "haushalt": 3.0,
    }))
    await db.commit()

    res = await get_monatsauswertung(anlage_id=a.id, jahr=JAHR, monat=MONAT, top_n=10, db=db)

    # Reihenfolge: Quelle zuerst, dann Senke, dann übrige Seiten (das E-Auto ist bidirektional)
    assert [k.key for k in res.komponenten] == [f"pv_{pv.id}", "haushalt", f"eauto_{ea.id}"]
    # Lauf 10 (Harte Regel «Zähler und HA-Parität», Regel B): die Kategorie-Balken kommen aus den Monats-Fakten, nicht aus
    # den Tageszeilen. Juni 2026 ist ein vergangener Monat ohne Abschluss, den die Tage nicht tragen (N7 Q1) ⇒ kein Balken.
    # Bis Lauf 10: {"pv_module": 10.0, "wallbox_eauto": 4.0, "haushalt": 3.0} (Σ Tageszeilen).
    assert res.kategorien == []
    assert res.stunden_fehlend_pv == 1 and res.stunden_fehlend_verbrauch == 0


async def test_sonstiger_erzeuger_wird_ueber_sein_geraet_eingeordnet(db):
    """Die Detail-Kategorie eines Sonstiges-Geräts hängt an seinem Parameter — der Schlüssel muss aufs Gerät führen.

    Lauf 10: die Kategorie-Balken kommen aus den Monats-Fakten des Monats. Ohne Monatsabschluss trägt der vergangene Monat
    keinen Balken (die Tage tragen ihn nicht, N7 Q1); mit gespeicherter Monatszeile steht die gespeicherte Menge (4,0), nicht
    die Summe der Tageszeilen (2,5) — die Liste ``komponenten`` bleibt die Summe der Tageszeilen."""
    a = await anlage(db)
    so = await investition(db, a.id, "sonstiges", parameter={"kategorie": "erzeuger"})
    d = date(JAHR, MONAT, 4)
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=12, pv_kw=3.0, verbrauch_kw=1.0))
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=d, komponenten_kwh={f"sonstige_{so.id}": 2.5}))
    await db.commit()

    res = await get_monatsauswertung(anlage_id=a.id, jahr=JAHR, monat=MONAT, top_n=10, db=db)
    assert [(k.key, k.kategorie, k.seite) for k in res.komponenten] == [(f"sonstige_{so.id}", "sonstige_erzeuger", "quelle")]
    assert res.kategorien == []   # bis Lauf 10: ["sonstige_erzeuger"] aus der Tageszeile

    # Monatsabschluss: Monatszeile (Netz eingetragen) und Gerätezeile — der Balken trägt die gespeicherte Menge.
    netz_eingetragen(await monatsdaten(db, a.id, JAHR, MONAT, netzbezug_kwh=6.0, einspeisung_kwh=1.0))
    await imd(db, so.id, JAHR, MONAT, {"erzeugung_kwh": 4.0})
    await db.commit()
    res = await get_monatsauswertung(anlage_id=a.id, jahr=JAHR, monat=MONAT, top_n=10, db=db)
    assert [(k.key, k.kwh) for k in res.komponenten] == [(f"sonstige_{so.id}", 2.5)]
    # Restverbrauch = Gesamtverbrauch der Fakten (4,0 + 6,0 − 1,0) − getrennte Verbraucher; Anteil der Erzeugung gegen
    # Σ Erzeugungs-Balken, des Verbrauchs gegen den Gesamtverbrauch.
    assert [(k.kategorie, k.kwh, k.anteil_prozent) for k in res.kategorien] == [
        ("haushalt", 9.0, 100.0), ("sonstige_erzeuger", 4.0, 100.0)]
    # Dieselbe Quelle wie die Kennzahlen daneben (*Cockpit → Monat*).
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    km = await get_aktueller_monat(a.id, JAHR, MONAT, db)
    assert (km.gesamtverbrauch_kwh, km.sonstiges_erzeugung_kwh) == (9.0, 4.0), km


async def test_wirkungsgrad_erst_ab_einer_ladung_ueber_0_1_kwh(db):
    """Unter 0,1 kWh Ladung ist der Speicher-Wirkungsgrad keine Aussage (Schwelle der Route)."""
    a = await anlage(db)
    d = date(JAHR, MONAT, 5)
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=10, pv_kw=1.0, verbrauch_kw=0.5, batterie_kw=-0.05))
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=20, pv_kw=0.0, verbrauch_kw=0.5, batterie_kw=0.04))
    await db.commit()

    res = await get_monatsauswertung(anlage_id=a.id, jahr=JAHR, monat=MONAT, top_n=10, db=db)
    assert res.batterie_ladung_kwh == 0.05 and res.batterie_entladung_kwh == 0.04
    assert res.batterie_wirkungsgrad is None


async def test_komponentenwert_none_ist_kein_eintrag(db):
    """`None` im Tages-Rollup heißt «nicht gemessen» — kein Schlüssel mit 0 kWh (0-Werte: `is not None`)."""
    a = await anlage(db)
    d = date(JAHR, MONAT, 6)
    db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=12, pv_kw=3.0, verbrauch_kw=1.0))
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=d, komponenten_kwh={"haushalt": None}))
    await db.commit()

    res = await get_monatsauswertung(anlage_id=a.id, jahr=JAHR, monat=MONAT, top_n=10, db=db)
    assert res.komponenten == [] and res.kategorien == []


def test_balken_aus_dem_fakt_rest_null_und_wallbox():
    """Lauf 10 — ``balken_des_fakts`` ohne Welt: Rest = Gesamtverbrauch − Wärmepumpe − Wallbox − sonstige Verbraucher; eine
    getragene 0 bleibt ein Balken 0; der Wallbox-Balken ist die gespeicherte Ladung der Wallbox, nicht die Heimladung
    (docs/EMOBILITAET.md §4.1). Gegenproben in derselben Probe: fehlender Wert ⇒ kein Balken und kein Rest, negativer Rest ⇒
    kein Balken, ohne Wallbox die Heimladung, ``zulassen`` beschränkt, eine Wallbox-0 ohne getragene Tage ⇒ kein Balken."""
    from dataclasses import replace
    from types import SimpleNamespace as NS

    from backend.api.routes.energie_profil.monat_kategorien import balken_des_fakts
    from backend.services.monats_fakten.fakten import EmobFakten, ErzeugungFakten, MetaFakten, SonstigesFakten
    from backend.services.monats_fakten.fakten_wp import WpFakten
    from backend.tests.factories import mach_kennzahlen, mach_monats_fakt

    geraete = [NS(id=1, typ="pv-module", parameter={}), NS(id=2, typ="waermepumpe", parameter={}),
               NS(id=3, typ="wallbox", parameter={}), NS(id=4, typ="sonstiges", parameter={"kategorie": "verbraucher"})]
    meta = MetaFakten(netzbezug_erfasst=True, einspeisung_erfasst=True, aktive_investitionen=(1, 2, 3, 4),
                      mengen_mit_wert=frozenset({"bkw_erzeugung"}))
    fakt = mach_monats_fakt(
        erzeugung=ErzeugungFakten(pv_module_kwh=10.0, bkw_kwh=2.0), meta=meta,
        wp=WpFakten(strom_kwh=5.0, strom_gemessen=True),
        emob=EmobFakten(wallbox_in_betrieb=True, wallbox_hat_wert=True, wallbox_ladung_alle_kwh=3.0, ladung_kwh=7.0),
        sonstiges=SonstigesFakten(hat_verbraucher_zeile=True, verbrauch_kwh=0.0),
        kennzahlen=mach_kennzahlen(gesamtverbrauch_kwh=20.0))

    def b(f, zulassen=None):
        return {k.kategorie: (k.kwh, k.anteil_prozent) for k in balken_des_fakts(f, geraete, zulassen)}

    assert b(fakt) == {"pv_module": (10.0, 83.3), "bkw": (2.0, 16.7), "waermepumpe": (5.0, 25.0),
                       "wallbox_eauto": (3.0, 15.0), "sonstige_verbraucher": (0.0, 0.0), "haushalt": (12.0, 60.0)}
    # Gegenprobe: Wärmepumpe in Betrieb ohne Wert ⇒ kein WP-Balken und kein Rest.
    assert set(b(replace(fakt, wp=WpFakten()))) == {"pv_module", "bkw", "wallbox_eauto", "sonstige_verbraucher"}
    # Gegenprobe: Rest unter 0 ⇒ kein Rest-Balken.
    assert "haushalt" not in b(replace(fakt, kennzahlen=mach_kennzahlen(gesamtverbrauch_kwh=6.0)))
    # Gegenprobe: ohne Wallbox in Betrieb trägt der Balken die Heimladung.
    assert b(replace(fakt, emob=EmobFakten(ladung_kwh=7.0)))["wallbox_eauto"] == (7.0, 35.0)
    # Gegenprobe: ``zulassen`` ohne «gv» ⇒ nur die freigegebenen Mengen, kein Rest.
    assert set(b(fakt, frozenset({"pv_module"}))) == {"pv_module"}
    # Gegenprobe: eine Wallbox-0 aus Tageswerten, deren Tage die Wallbox nicht tragen ⇒ kein Balken; tragen sie sie ⇒ 0.
    null_wb = EmobFakten(wallbox_in_betrieb=True, wallbox_hat_wert=True)
    aus_tagen = replace(fakt, emob=null_wb, meta=replace(meta, tageswert_gruppen=frozenset({"zaehler", "pv"})))
    assert "wallbox_eauto" not in b(aus_tagen)
    getragen = replace(aus_tagen, meta=replace(aus_tagen.meta, tageswert_gruppen=frozenset({"zaehler", "pv", "emob"})))
    assert b(getragen)["wallbox_eauto"] == (0.0, 0.0)
