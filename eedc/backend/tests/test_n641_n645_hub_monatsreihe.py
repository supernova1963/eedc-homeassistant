"""N-641 … N-645 — Hub-Verläufe von Speicher, Wärmepumpe (samt Aussicht) und Sonstiges lesen die bewertete Monatsreihe.

Bauform N-638 (Balkonkraftwerk): Die Komponenten-Route liefert je Gerät ein Feld ``monatsreihe`` aus DERSELBEN Rechnung
wie ihre Kopfzahlen; der Frontend-Verlauf liest es statt ``monatsdaten[].verbrauch_daten``. Bis 4.1.3 lasen die
Verläufe die Rohfelder:

* **N-641** Speicher — Vollzyklen je Monat = Ladung ÷ Kapazität; Kopf und Layer nehmen die Entladung.
* **N-642** Speicher — Netzladung aus dem Legacy-Schlüssel ``speicher_ladung_netz_kwh``; die Zeile trägt den Kanon.
* **N-643/N-644** Wärmepumpe und Aussicht — ``heizenergie_kwh``/``warmwasser_kwh``/``stromverbrauch_kwh`` roh: ein
  gemeinsamer Wärmezähler, Betriebsart-Nutzenergie und getrennte Strommessung standen als 0 da.
* **N-645** Sonstiges — Vergleich aus dem Legacy-Zwilling ``verbrauch_kwh``; ein Verbraucher ohne PV-/Netz-Messung
  hatte im Verlauf gar kein Segment (Fachentscheid Master 09.10.: ein Segment „nicht aufgeteilt").

Die Abnahme-Matrix prüft dieselben Sichten über ihre Formen (``test_achsen_matrix.py``, Größen ``hub_*``); hier
stehen die Fälle als einzelne Proben mit Σ Reihe = Kopf, dazu, was die Matrix nicht sät (Legacy-Schlüssel der
Netzladung, Speicher ohne Kapazität, Verbraucher mit Teilmessung, Erzeuger ohne Reihe).
"""

from __future__ import annotations

from datetime import date

import pytest

from backend.api.routes.investitionen.dashboard_sonstiges import get_sonstiges_dashboard
from backend.api.routes.investitionen.dashboard_speicher import get_speicher_dashboard
from backend.api.routes.investitionen.dashboard_waermepumpe import get_waermepumpe_dashboard
from backend.models import Anlage, Investition, Monatsdaten, Strompreis
from backend.models.investition import InvestitionMonatsdaten

ANSCHAFFUNG = date(2024, 1, 1)


async def _anlage(db, name: str) -> Anlage:
    anlage = Anlage(anlagenname=name, leistung_kwp=10.0)
    db.add(anlage)
    await db.flush()
    db.add(Strompreis(anlage_id=anlage.id, gueltig_ab=date(2023, 1, 1), netzbezug_arbeitspreis_cent_kwh=30.0,
                      einspeiseverguetung_cent_kwh=8.0, grundpreis_euro_monat=0.0))
    return anlage


async def _inv(db, anlage, typ: str, name: str, **parameter) -> Investition:
    inv = Investition(anlage_id=anlage.id, typ=typ, bezeichnung=name, anschaffungsdatum=ANSCHAFFUNG,
                      anschaffungskosten_gesamt=1000.0, parameter=parameter or None)
    db.add(inv)
    await db.flush()
    return inv


def _zeile(inv, monat: int, **vd) -> InvestitionMonatsdaten:
    return InvestitionMonatsdaten(investition_id=inv.id, jahr=2026, monat=monat, verbrauch_daten=vd)


SPEICHER_BEFUNDE = ("geraet_feld_fehlt_monate", "md_geraet_entladung_fehlt")


def _hub_befunde(karte) -> set[tuple[str, str]]:
    """(Code, «MM/JJJJ») je Verweis des Hub-Kopfs — die Monate stehen in der Zeile «…: 06/2026, 07/2026 — …»."""
    return {(v["code"], monat.strip())
            for v in karte.zusammenfassung["datenlage_verweise"]
            for monat in v["zeile"].split(": ", 1)[1].split(" — ")[0].split(",")}


async def _checker_befunde(db, anlage, namen: dict[int, str]) -> dict[str, set[tuple[str, str]]]:
    """Dieselben Paare aus dem echten Daten-Checker: «Speicher-Ladung fehlt» (Feld ``ladung_kwh``, Monate im Detail)
    und «Entladung nicht erfasst» (je Monat, Monat im Sprung-Ziel)."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from backend.services.daten_checker import DatenChecker

    geladen = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen).selectinload(
        Investition.monatsdaten)).where(Anlage.id == anlage.id).execution_options(populate_existing=True))).scalar_one()
    monatsdaten = list((await db.execute(select(Monatsdaten).where(Monatsdaten.anlage_id == anlage.id)
                                         .order_by(Monatsdaten.jahr, Monatsdaten.monat))).scalars())
    checker = DatenChecker(db)
    # Die zwei Prüfer, die die Befunde erzeugen (der Gesamtlauf `check_anlage` braucht Tabellen, die diese Welt nicht hat).
    ergebnisse = checker._check_investitionen(geladen, monatsdaten) + await checker._check_monatsdaten_plausibilitaet(
        geladen, monatsdaten)
    befunde: dict[str, set[tuple[str, str]]] = {name: set() for name in namen.values()}
    for e in ergebnisse:
        if e.code not in SPEICHER_BEFUNDE or e.ziel is None or e.ziel.params.get("geraet") not in namen:
            continue
        if e.code == "geraet_feld_fehlt_monate":
            if e.ziel.params.get("feld") != "ladung_kwh":
                continue
            monate = [m.strip() for m in e.details.split(",")]
        else:
            jahr, monat = e.ziel.params["erfassen"].split("-")
            monate = [f"{monat}/{jahr}"]
        befunde[namen[e.ziel.params["geraet"]]].update((e.code, m) for m in monate)
    return befunde


# ── Speicher (N-641, N-642) ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_n641_vollzyklen_je_monat_aus_der_entladung_summe_gleich_kopf(db):
    """M02-Lage: Ladung 90, Entladung 60, 10 kWh — der Verlauf las 9,0 je Monat (Ladung), der Kopf 6,0 (Entladung).
    Jetzt trägt die Reihe den Layer-Wert ``berechne_vollzyklen`` je Monat, und Σ Monate = Kopf."""
    anlage = await _anlage(db, "Zyklen")
    akku = await _inv(db, anlage, "speicher", "Akku", kapazitaet_kwh=10.0)
    db.add(_zeile(akku, 6, ladung_kwh=90.0, entladung_kwh=60.0))
    db.add(_zeile(akku, 7, ladung_kwh=50.0, entladung_kwh=40.0))
    await db.commit()

    (karte,) = await get_speicher_dashboard(anlage_id=anlage.id, strompreis_cent=None,
                                            einspeiseverguetung_cent=None, db=db)
    assert [(m.monat, m.vollzyklen) for m in karte.monatsreihe] == [(6, pytest.approx(6.0)), (7, pytest.approx(4.0))]
    assert round(sum(m.vollzyklen for m in karte.monatsreihe), 1) == karte.zusammenfassung["vollzyklen"] == 10.0
    assert round(sum(m.ladung_kwh for m in karte.monatsreihe), 1) == karte.zusammenfassung["gesamt_ladung_kwh"]
    assert round(sum(m.entladung_kwh for m in karte.monatsreihe), 1) == karte.zusammenfassung["gesamt_entladung_kwh"]


@pytest.mark.asyncio
async def test_n641_ohne_kapazitaet_keine_zyklenzahl_wie_der_kopf(db):
    """N127 je Monat: ohne gepflegte Kapazität gibt es keine Zyklenzahl — ``None`` wie im Kopf, nicht 0 und nicht
    eine erfundene 10-kWh-Basis. Ein Monat mit gespeicherter Entladung 0 bei gepflegter Kapazität ist 0.

    Harte Regel «Zähler und HA-Parität» Nr. 2 b/2 c/6 (Etappe 1 Lauf 4): ein Monat, dessen Zeile keine Entladung trägt,
    hat keine Entladung und keine Vollzyklen (bis dahin 0 kWh und 0 Zyklen); Kopf und Jahresbilanz summieren die Monate
    mit Wert, ohne einen davon kein Wert (auch kein Verlust). Gegenprobe: ein Monat mit 0 bleibt 0 und zählt mit.

    Lauf 5 (Fall HP-2): die Ladung folgt derselben Regel — ohne Schlüssel kein Wert, eine gespeicherte 0 bleibt 0; die
    Summen «Ladung» und «Entladung» zählen die vorhandenen Werte. Verlust, PV-Ladung, Wirkungsgrad und Zyklen je Monat
    sind Differenzen bzw. Quoten: trägt eine Zeile des Zeitraums keine Ladung oder keine Entladung, hat der Zeitraum
    keinen Wert (Jahr des Geräts «mit»: Verlust bis dahin 20 kWh aus Ladung 20 gegen Entladung 0 nur des Juni).
    Gegenprobe «voll»: gespeicherte 0 und vollständige Monate behalten jeden Wert.

    21.12.2026 (Harte Regel Nr. 6): dasselbe gilt für Ersparnis, PV-Anteil, Arbitrage-Gewinn und den gemessenen
    Wirkungsgrad (bis dahin rechneten sie mit den Teilsummen); Kopf und Jahr tragen «unvollständig» und das Symbol
    «siehe Daten-Checker», je Befund eine Zeile, nur für Monate, die der Befund nennt (die Anlage hat dort eine
    Monatszeile). Gegenprobe «voll»: Euro mit Wert, nicht unvollständig, kein Symbol.

    Variante A (21.12.2026): ein Monat mit Monatszeile der Anlage ab der Anschaffung, für den der Speicher keine Zeile
    hat, ist Nr. 2 b — der Wert fehlt («ohne» und «leer» im Juli): unvollständig, das Symbol nennt «Speicher-Ladung
    fehlt» für den Monat; Monatsreihe und Jahresbilanz tragen für ihn keine Zeile mit 0. Hub und Daten-Checker nennen
    je Speicher dieselben Paare (Code, Monat), in beide Richtungen.

    R-Q (Entscheid Gernot 22.12.2026): Wirkungsgrad, Verlust und Ersparnis des Kopfs rechnen über genau die Monate, die
    Ladung und Entladung tragen (wie *Cockpit → Jahr*, ROI und HA-Sensor), Zyklen je Monat teilen durch die Monate mit
    Entladung; «—» nur, wenn kein Monat beide trägt («leer»). Die Jahresbilanz bleibt: ein Jahr mit Lücke hat keinen
    Verlust. Gegenprobe «leer»: kein Paar-Monat, kein Wert."""
    anlage = await _anlage(db, "ohne Kapazität")
    ohne = await _inv(db, anlage, "speicher", "ohne")
    mit = await _inv(db, anlage, "speicher", "mit", kapazitaet_kwh=5.0)
    leer = await _inv(db, anlage, "speicher", "leer", kapazitaet_kwh=5.0)
    ohne_ladung = await _inv(db, anlage, "speicher", "ohne Ladung", kapazitaet_kwh=5.0)
    voll = await _inv(db, anlage, "speicher", "voll", kapazitaet_kwh=5.0)
    db.add(_zeile(ohne, 6, ladung_kwh=30.0, entladung_kwh=20.0))
    db.add(_zeile(mit, 6, ladung_kwh=10.0, entladung_kwh=0.0))
    db.add(_zeile(mit, 7, ladung_kwh=10.0))
    db.add(_zeile(leer, 6, ladung_kwh=10.0))
    db.add(_zeile(ohne_ladung, 6, entladung_kwh=20.0))
    db.add(_zeile(ohne_ladung, 7, ladung_kwh=30.0, entladung_kwh=5.0))
    db.add(_zeile(voll, 6, ladung_kwh=0.0, entladung_kwh=0.0))
    db.add(_zeile(voll, 7, ladung_kwh=30.0, entladung_kwh=25.0))
    for monat in (6, 7):
        db.add(Monatsdaten(anlage_id=anlage.id, jahr=2026, monat=monat))
    await db.commit()

    karten = {k.investition.bezeichnung: k for k in await get_speicher_dashboard(
        anlage_id=anlage.id, strompreis_cent=None, einspeiseverguetung_cent=None, db=db)}
    assert karten["ohne"].zusammenfassung["vollzyklen"] is None
    assert [m.vollzyklen for m in karten["ohne"].monatsreihe] == [None]
    mit_r = karten["mit"]
    assert [(m.monat, m.entladung_kwh, m.vollzyklen) for m in mit_r.monatsreihe] == [(6, 0.0, 0.0), (7, None, None)]
    assert (mit_r.zusammenfassung["gesamt_entladung_kwh"], mit_r.zusammenfassung["vollzyklen"]) == (0.0, 0.0)
    assert [(j.entladung_kwh, j.verlust_kwh) for j in mit_r.jahresbilanz] == [(0.0, None)]
    # Paar-Monat Juni (10 gegen 0): Verlust 10, Wirkungsgrad 0 %; Zyklen je Monat 0 ÷ 1 Monat mit Entladung
    assert (mit_r.zusammenfassung["verlust_kwh"], mit_r.zusammenfassung["effizienz_prozent"],
            mit_r.zusammenfassung["zyklen_pro_monat"], mit_r.zusammenfassung["zyklen_monate"]) == (10.0, 0.0, 0.0, 1)
    leer_r = karten["leer"]
    assert [(m.entladung_kwh, m.vollzyklen) for m in leer_r.monatsreihe] == [(None, None)]
    z = leer_r.zusammenfassung
    assert (z["gesamt_entladung_kwh"], z["vollzyklen"], z["zyklen_pro_monat"], z["verlust_kwh"]) == (None, None, None, None)
    assert (z["effizienz_prozent"], z["effizienz_quelle"]) == (None, None)        # kein Monat trägt beide Mengen
    assert [(j.entladung_kwh, j.verlust_kwh, j.ladung_gesamt_kwh) for j in leer_r.jahresbilanz] == [(None, None, 10.0)]

    ol = karten["ohne Ladung"]
    assert [(m.monat, m.ladung_kwh, m.pv_ladung_kwh, m.entladung_kwh) for m in ol.monatsreihe] == [
        (6, None, None, 20.0), (7, 30.0, 30.0, 5.0)]
    z = ol.zusammenfassung
    assert (z["gesamt_ladung_kwh"], z["gesamt_entladung_kwh"]) == (30.0, 25.0)      # Σ der vorhandenen Werte
    # Paar-Monat Juli (30 gegen 5); die PV-Ladung ist eine Differenz ungleicher Teilsummen der Ladung — kein Wert
    assert (z["verlust_kwh"], z["pv_ladung_kwh"]) == (25.0, None)
    assert (z["effizienz_prozent"], z["effizienz_quelle"] is not None) == (pytest.approx(16.7), True)
    assert (z["zyklen_pro_monat"], z["zyklen_monate"]) == (pytest.approx(2.5), 2)  # jede Zeile trägt die Entladung
    assert [(j.ladung_gesamt_kwh, j.pv_ladung_kwh, j.entladung_kwh, j.verlust_kwh) for j in ol.jahresbilanz] == [
        (30.0, 30.0, 25.0, None)]
    assert [e["effizienz_prozent"] for e in ol.effizienz_verlauf] == [None, None]
    voll_r = karten["voll"]
    assert [(m.ladung_kwh, m.pv_ladung_kwh, m.entladung_kwh) for m in voll_r.monatsreihe] == [
        (0.0, 0.0, 0.0), (30.0, 30.0, 25.0)]
    zv = voll_r.zusammenfassung
    assert (zv["gesamt_ladung_kwh"], zv["gesamt_entladung_kwh"], zv["verlust_kwh"], zv["pv_ladung_kwh"]) == (
        30.0, 25.0, 5.0, 30.0)
    assert zv["effizienz_prozent"] is not None and zv["zyklen_pro_monat"] is not None
    assert [j.verlust_kwh for j in voll_r.jahresbilanz] == [5.0]
    assert voll_r.effizienz_verlauf[-1]["effizienz_prozent"] is not None
    # Euro über die Paar-Monate (R-Q): mit Wert, sobald ein Monat Ladung und Entladung trägt; «leer» hat keinen
    euro = ("ersparnis_euro", "pv_anteil_euro", "arbitrage_gewinn_euro")
    for name in ("mit", "leer", "ohne Ladung", "ohne"):
        zu = karten[name].zusammenfassung
        assert [zu[k] is None for k in euro] == [name == "leer"] * 3, name
        assert zu.get("ist_wirkungsgrad_prozent") is None and "eta_degradation_alarm" not in zu, name
        assert zu["unvollstaendig"] is True and [j.unvollstaendig for j in karten[name].jahresbilanz] == [True], name
    verweise = {name: [(v["code"], v["zeile"]) for v in karten[name].zusammenfassung["datenlage_verweise"]]
                for name in ("mit", "leer", "ohne Ladung", "ohne")}
    assert verweise == {
        "mit": [("md_geraet_entladung_fehlt", "Speicher-Entladung fehlt: 07/2026 — siehe Daten-Checker.")],
        "leer": [("md_geraet_entladung_fehlt", "Speicher-Entladung fehlt: 06/2026 — siehe Daten-Checker."),
                 ("geraet_feld_fehlt_monate", "Speicher-Ladung fehlt: 07/2026 — siehe Daten-Checker.")],
        "ohne Ladung": [("geraet_feld_fehlt_monate", "Speicher-Ladung fehlt: 06/2026 — siehe Daten-Checker.")],
        # Monat ohne Zeile des Speichers (Variante A): die Monatsreihe trägt ihn nicht, das Jahr ist unvollständig
        "ohne": [("geraet_feld_fehlt_monate", "Speicher-Ladung fehlt: 07/2026 — siehe Daten-Checker.")],
    }
    assert [[v.code for v in j.verweise] for j in ol.jahresbilanz] == [["geraet_feld_fehlt_monate"]]
    assert [m.monat for m in karten["ohne"].monatsreihe] == [6]
    assert [[v.code for v in j.verweise] for j in karten["ohne"].jahresbilanz] == [["geraet_feld_fehlt_monate"]]
    # Der fehlende Monat steht im gleitenden Wirkungsgrad als Monat ohne Wert, der Juni davor behält seinen
    assert [(e["monat"], e["effizienz_prozent"] is None) for e in karten["ohne"].effizienz_verlauf] == [
        (6, False), (7, True)]
    # Gegenprobe: der vollständige Speicher behält jeden Euro-Wert, ohne Marke und ohne Symbol
    zu = karten["voll"].zusammenfassung
    assert all(zu[k] is not None for k in euro) and zu["ersparnis_euro"] > 0
    assert zu["unvollstaendig"] is False and zu["datenlage_verweise"] == []
    assert [(j.unvollstaendig, j.verweise) for j in karten["voll"].jahresbilanz] == [(False, [])]
    # Gleichlauf Symbol ⇔ Befund (Style-Guide A7): der echte Daten-Checker auf derselben Welt nennt je Speicher genau
    # die Paare (Code, Monat), für die der Hub einen Verweis trägt — kein Symbol ohne Befund, kein Befund ohne Symbol.
    hub = {name: _hub_befunde(k) for name, k in karten.items()}
    checker = await _checker_befunde(db, anlage, {k.investition.id: name for name, k in karten.items()})
    assert hub == checker, (hub, checker)


@pytest.mark.asyncio
async def test_n642_netzladung_ueber_die_lesetuer_kanon_und_legacy(db):
    """M04-Lage: die Zeile trägt den Kanon ``ladung_netz_kwh`` (30) — der Verlauf las den Legacy-Schlüssel (0) und
    zeigte 120 als PV-Ladung. Jetzt die Lesetür ``get_speicher_netzladung_kwh``: Kanon zuerst, Legacy als Rückfall;
    PV-Ladung = Ladung − Netzladung. Σ Netzladung = Kopf ``arbitrage_kwh``."""
    anlage = await _anlage(db, "Netzladung")
    akku = await _inv(db, anlage, "speicher", "Akku A", kapazitaet_kwh=10.0)
    db.add(_zeile(akku, 6, ladung_kwh=120.0, entladung_kwh=60.0, ladung_netz_kwh=30.0))
    db.add(_zeile(akku, 7, ladung_kwh=40.0, entladung_kwh=30.0, speicher_ladung_netz_kwh=10.0))
    await db.commit()

    (karte,) = await get_speicher_dashboard(anlage_id=anlage.id, strompreis_cent=None,
                                            einspeiseverguetung_cent=None, db=db)
    juni, juli = karte.monatsreihe
    assert (juni.netzladung_kwh, juni.pv_ladung_kwh) == (30.0, 90.0)
    assert (juli.netzladung_kwh, juli.pv_ladung_kwh) == (10.0, 30.0)
    assert round(sum(m.netzladung_kwh for m in karte.monatsreihe), 1) == karte.zusammenfassung["arbitrage_kwh"] == 40.0


# ── Wärmepumpe (N-643, N-644) ───────────────────────────────────────────────


async def _wp_karten(db, anlage) -> dict:
    return {k.investition.bezeichnung: k for k in await get_waermepumpe_dashboard(
        anlage_id=anlage.id, strompreis_cent=None, db=db)}


def _wp_summen_wie_kopf(karte) -> None:
    z, r = karte.zusammenfassung, karte.monatsreihe
    assert round(sum(m.strom_kwh for m in r), 1) == z["gesamt_stromverbrauch_kwh"]
    # N-673: eine ungemessene Achse ist in der Zeile None (keine Angabe) und trägt zur Kopf-Summe 0 bei.
    assert round(sum(m.heizung_kwh or 0.0 for m in r), 1) == z["gesamt_heizenergie_kwh"]
    assert round(sum(m.warmwasser_kwh or 0.0 for m in r), 1) == z["gesamt_warmwasser_kwh"]
    assert round(sum(m.waerme_kwh for m in r), 1) == z["gesamt_waerme_kwh"]


@pytest.mark.asyncio
async def test_n643_gemeinsamer_waermezaehler_traegt_die_gesamtwaerme(db):
    """W1 (M05): Gesamtstrom + EIN Wärmezähler ``waerme_kwh`` — keine Heiz-/Warmwasser-Achse. Der Verlauf las
    ``heizenergie_kwh`` (0), der Kopf nennt 648. Die Reihe trägt die Gesamtwärme (D1: Gesamtwert vor Summanden);
    Heizwärme und Warmwasser sind seit N-673 „keine Angabe" (None) — die Aufteilung ist nicht gemessen (K1: nur eine
    gemessene 0 ist 0). Die Kopf-Summen bleiben 0 (Σ ohne die ungemessenen Zeilen)."""
    anlage = await _anlage(db, "W1")
    wp = await _inv(db, anlage, "waermepumpe", "WP", alter_energietraeger="gas", alter_preis_cent_kwh=10.0)
    db.add(_zeile(wp, 6, stromverbrauch_kwh=216.0, waerme_kwh=648.0))
    await db.commit()

    karte = (await _wp_karten(db, anlage))["WP"]
    (m,) = karte.monatsreihe
    assert (m.strom_kwh, m.heizung_kwh, m.warmwasser_kwh, m.waerme_kwh) == (216.0, None, None, 648.0)
    assert karte.zusammenfassung["hat_warmwasser_achse"] is False
    _wp_summen_wie_kopf(karte)


@pytest.mark.asyncio
async def test_n643_betriebsart_nutzenergie_und_getrennte_strommessung(db):
    """M06: ein Klimagerät mit Betriebsart-Zählern (Heizwärme aus ``betriebsart_nutzenergie_heizen_kwh``, N-398) und
    eine Wärmepumpe mit getrennter Strommessung (die Rohspalte ``stromverbrauch_kwh`` ist leer). Der Verlauf las
    Heizung 0 bzw. die Aussicht Strom 0; die Reihe nennt die Werte der Lesetüren."""
    anlage = await _anlage(db, "M06")
    hw = await _inv(db, anlage, "waermepumpe", "WP HW", alter_energietraeger="gas", alter_preis_cent_kwh=10.0,
                    getrennte_strommessung=True)
    klima = await _inv(db, anlage, "waermepumpe", "Klima", wp_art="luft_luft", alter_energietraeger="strom",
                       alter_preis_cent_kwh=30.0)
    db.add(_zeile(hw, 6, strom_heizen_kwh=180.0, strom_warmwasser_kwh=36.0, heizenergie_kwh=540.0,
                  warmwasser_kwh=108.0))
    db.add(_zeile(klima, 6, betriebsart_strom_heizen_kwh=18.0, betriebsart_strom_kuehlen_kwh=36.0,
                  betriebsart_nutzenergie_heizen_kwh=54.0, betriebsart_nutzenergie_kuehlen_kwh=108.0))
    await db.commit()

    karten = await _wp_karten(db, anlage)
    (m_hw,) = karten["WP HW"].monatsreihe
    assert (m_hw.strom_kwh, m_hw.heizung_kwh, m_hw.warmwasser_kwh, m_hw.waerme_kwh) == (216.0, 540.0, 108.0, 648.0)
    (m_kl,) = karten["Klima"].monatsreihe
    assert (m_kl.strom_kwh, m_kl.heizung_kwh, m_kl.waerme_kwh) == (54.0, 54.0, 54.0)
    for karte in karten.values():
        _wp_summen_wie_kopf(karte)


# ── Sonstiges (N-645) ───────────────────────────────────────────────────────


async def _sonst_karten(db, anlage) -> dict:
    return {k.investition.bezeichnung: k for k in await get_sonstiges_dashboard(
        anlage_id=anlage.id, strompreis_cent=None, einspeiseverguetung_cent=None, db=db)}


@pytest.mark.asyncio
async def test_n645_verbrauch_ueber_die_lesetuer_und_segment_nicht_aufgeteilt(db):
    """M07 Pool (Alt- UND Neuname: 72 Kanon, 108 Legacy) und M10 Sauna (nur Kanon 24): der Vergleich las den
    Legacy-Zwilling (108 bzw. 0). Ohne PV-/Netz-Messung trägt die Reihe den ganzen Verbrauch als „nicht aufgeteilt"
    (Fachentscheid Master 09.10.) — Σ PV + Netz + nicht aufgeteilt = Kopf ``gesamt_verbrauch_kwh``."""
    anlage = await _anlage(db, "Verbraucher")
    pool = await _inv(db, anlage, "sonstiges", "Pool", kategorie="verbraucher")
    sauna = await _inv(db, anlage, "sonstiges", "Sauna", kategorie="verbraucher")
    db.add(_zeile(pool, 6, verbrauch_sonstig_kwh=72.0, verbrauch_kwh=108.0))
    db.add(_zeile(sauna, 6, verbrauch_sonstig_kwh=24.0))
    await db.commit()

    karten = await _sonst_karten(db, anlage)
    for name, menge in (("Pool", 72.0), ("Sauna", 24.0)):
        karte = karten[name]
        (m,) = karte.monatsreihe
        assert (m.verbrauch_kwh, m.bezug_pv_kwh, m.bezug_netz_kwh, m.nicht_aufgeteilt_kwh) == (menge, 0.0, 0.0, menge)
        assert m.verbrauch_kwh == karte.zusammenfassung["gesamt_verbrauch_kwh"]


@pytest.mark.asyncio
async def test_n645_teilweise_gemessen_rest_ist_nicht_aufgeteilt_nie_negativ(db):
    """Mit PV-/Netz-Messung ist „nicht aufgeteilt" der Rest Verbrauch − PV − Netz, nie < 0 (K5-Bauform: die
    Aufteilung steht neben der Gesamtmenge, nie über ihr)."""
    anlage = await _anlage(db, "Teilmessung")
    wb = await _inv(db, anlage, "sonstiges", "Werkstatt", kategorie="verbraucher")
    db.add(_zeile(wb, 6, verbrauch_sonstig_kwh=100.0, bezug_pv_kwh=30.0, bezug_netz_kwh=50.0))
    db.add(_zeile(wb, 7, verbrauch_sonstig_kwh=40.0, bezug_pv_kwh=30.0, bezug_netz_kwh=20.0))
    await db.commit()

    karte = (await _sonst_karten(db, anlage))["Werkstatt"]
    assert [(m.monat, m.nicht_aufgeteilt_kwh) for m in karte.monatsreihe] == [(6, 20.0), (7, 0.0)]
    z = karte.zusammenfassung
    assert round(sum(m.verbrauch_kwh for m in karte.monatsreihe), 1) == z["gesamt_verbrauch_kwh"]
    assert round(sum(m.bezug_pv_kwh for m in karte.monatsreihe), 1) == z["bezug_pv_kwh"]
    assert round(sum(m.bezug_netz_kwh for m in karte.monatsreihe), 1) == z["bezug_netz_kwh"]


@pytest.mark.asyncio
async def test_n645_nur_der_verbraucher_traegt_eine_reihe(db):
    """Erzeuger, Speicher und Zähler unter *Sonstiges* lesen ihren Verlauf weiter aus den Monatszeilen (dort ist
    Kopf = Rohfeld, keine rote Zelle) — ihre Reihe bleibt leer statt eine zweite Lesart anzubieten."""
    anlage = await _anlage(db, "Erzeuger")
    bhkw = await _inv(db, anlage, "sonstiges", "BHKW", kategorie="erzeuger")
    db.add(_zeile(bhkw, 6, erzeugung_kwh=180.0))
    await db.commit()

    karte = (await _sonst_karten(db, anlage))["BHKW"]
    assert karte.monatsreihe == []
    assert karte.zusammenfassung["gesamt_erzeugung_kwh"] == 180.0
