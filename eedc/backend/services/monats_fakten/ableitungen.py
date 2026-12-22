"""Monats-Fakten — Ableitungen für Aufrufer: `FinanzZeileEingabe` aus einem Fakt, Kennzahlen-Summen, der Hinweis
auf unvollständige PV-Monate (N42) und der PV-Ladeanteil (N-314).
"""
# Reiner Umzug aus `services/monats_fakten.py` (19.09.2026, Vorlage 10 des Refactorings grosser Dateien):
# Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py` exportiert die Namen weiter, die
# Aufrufer und Tests bisher aus dem Modul importierten (ADR-002/P10 bleibt: die Schicht ist das Paket).

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.berechnungen import (
    EffizienzWert,
    VerbrauchsKennzahlen,
    eauto_effizienz_monat,
    berechne_verbrauchs_kennzahlen,
    bewertbare_wandlungsverluste_kwh,
)
from backend.core.berechnungen.bkw_finanz import BkwEigenverbrauchsAnteil, bkw_eigenverbrauch_anteil
from backend.core.berechnungen.pv_verteilung import eigenverbrauch_ohne_verluste_kwh
from backend.core.berechnungen.speicher_bilanz import SpeicherPaarSummen, speicher_paar_summen
from backend.services.eauto_wirtschaftlichkeit import ART_GEMESSEN, ART_REST
from backend.services.finanz_zeilen import FinanzZeileEingabe
from backend.services.monats_fakten.fakten import EmobFakten, MonatsFakt, MonatsSchluessel
from backend.services.monats_fakten.laden import lade_monats_fakten
from backend.services.monats_fakten.tarif import komponenten_anteile_des_fakts


async def ist_pv_ladeanteil_prozent(
    db: AsyncSession,
    anlage_id: int,
    *,
    von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
) -> Optional[float]:
    """Wie viel Prozent der Heimladung kam bisher aus eigener Sonne? (N-188)

    Der **gemessene bzw. abgeleitete IST-Anteil** über den Zeitraum, in Prozent
    — für die Prognose-Achse, die ihn bisher als Handwert mit Default 60 %
    führte. Dieselbe Anlage stand damit auf 60 % in der Prognose und 0 % im IST;
    seit der Ableitung (N-141 Weg c) gibt es einen belegten Wert, und die
    Prognose darf ihn nehmen, statt eine Zahl zu raten.

    ⚠ **Gewichtet über die Ladung, nicht über die Monate.** Ein Monat mit 5 kWh
    Heimladung darf den Jahresanteil nicht so stark bewegen wie einer mit 300.
    Deshalb Σ PV ÷ Σ Ladung und nicht der Mittelwert der Monatsanteile.

    ⚠ **Ein gepflegter Parameter schlägt diesen Wert** — die Entscheidung trifft
    der Aufrufer, nicht diese Funktion. Sie sagt nur, was das IST hergibt.

    ⚠ **Woher die Obergrenze kommt — sie steht NICHT in dieser Funktion.**
    Der Wert ist ein Rechen-**Eingang**: fehlt am Fahrzeug der gepflegte
    Handwert, zieht ``investitionen/roi.py`` ihn als ``pv_anteil_prozent`` in
    die E-Auto-Wirtschaftlichkeit, und ``core/calculations.py`` bildet daraus
    ``netz_anteil = 1 − pv_anteil/100``. Über 100 % würde dieser Faktor negativ
    und das Laden *verdiente* Geld. Dass das nicht passieren kann, ist eine
    **geerbte** Garantie, keine hiesige: ``summiere_emob_quelle`` konstruiert
    ``ladung_kwh`` als ``pv + netz`` (statt das Feld zu lesen), und
    ``get_emob_pv_netz_kwh`` klemmt den abgeleiteten Netz-Anteil mit
    ``max(0, total − pv)``. Damit gilt ``ladung_kwh ≥ pv`` strukturell — auch
    wenn eine erfasste Zeile ``ladung_pv_kwh > ladung_kwh`` trägt (an Anlage 1
    real vorhanden, 2026-06: 100,5 kWh PV bei 86,0 kWh Gesamt). Das war der
    #262-Befund und ist dort gelöst.

    ⚠ **Hier deshalb bewusst KEIN eigener Deckel** (N-314, am Code widerlegt):
    er würde einen Zustand abfangen, den die Schicht darunter nicht mehr
    zulässt, und dabei die echte Garantie verdecken — bräche jemand
    ``get_emob_pv_netz_kwh``, bliebe der Fehler unter dem Deckel unsichtbar.
    Gewächtert wird die Garantie stattdessen dort, wo sie entsteht:
    ``test_n314_pv_ladeanteil_spanne.py``.

    ⚠ **Was davon NICHT gedeckt ist:** dass die widersprüchliche Zeile selbst
    niemandem gemeldet wird. Das ist ein eigener offener Fund (**N-201**,
    fehlende Plausibilitätsregel im Daten-Checker).

    ⚠ **Nur Monate mit PV-Wert** (N-878, Fachregel E-11b, Entscheid Gernot 17.12.2026): der Nenner ist
    ``EmobFakten.ladung_mit_pv_wert_kwh`` — die Ladung, deren PV-Teil einen Wert trägt (erfasst, auch 0, oder
    abgeleitet). Eine Ladung ohne Wert zählte bis dahin als 0 % PV und zog den Anteil nach unten.

    Returns:
        ``0…100``, oder ``None``, wenn im Zeitraum keine Heimladung mit PV-Wert
        stattfand — „keine Aussage", nicht 0 %; der Aufrufer fällt dann auf
        seinen Rückfall (``roi_standalone.py``: Vorgabe der E-Auto-Parameter).
    """
    fakten = await lade_monats_fakten(db, anlage_id, von=von, bis=bis)
    ladung = sum(f.emob.ladung_mit_pv_wert_kwh for f in fakten)
    if ladung <= 0:
        return None
    return sum(f.emob.ladung_pv_kwh for f in fakten) / ladung * 100

def finanz_zeile_eingabe(fakt: MonatsFakt) -> FinanzZeileEingabe:
    """Übersetzt einen ``MonatsFakt`` in die Eingabe des Finanz-Zeilen-Builders.

    Damit wird ``baue_finanz_zeile`` **Konsument** dieser Schicht: die zwölf
    site-eigenen Dicts, aus denen die vier Finanz-Sichten ihre Zeile bisher jede
    für sich zusammengesetzt haben, entstehen ab jetzt an einer Stelle.

    Zwei Punkte, an denen die Übersetzung nicht beliebig ist:

    - ``pv_erzeugung_kwh`` ist ``erzeugung.hinter_zaehler_kwh`` — Module, BKW
      **und** die sonstigen Erzeuger, weil der Aggregat-Helfer daraus den
      Eigenverbrauch ableitet (P9) und der Zähler am EINEN Netzanschluss die
      Summe aller dahinter liegenden Erzeuger misst.

      ⛔ **Hier stand bis 2026-09-03 ``erzeugung.pv_kwh`` (ohne Sonstiges).** Das
      war eine **Entscheidung** (v3.45.4: „ein Erdgas-BHKW verdrängt Netzbezug,
      aber nicht kostenlos"), gewächtert von zwei Proben und der F-1-Regel.
      ⚑ **Ihre Begründung deckte die Kategorie nie ab** — ein Windrad und eine
      Wasserkraftanlage haben keinen Brennstoff; dort schloss die Regel eine
      tatsächlich kostenlose Kilowattstunde ohne Grund aus dem Geldwert aus.
      Der Entscheid ist —
      **abgelöst am 2026-09-03 durch den Maintainer**, wörtlich: *„Sonstige
      Erzeuger werden nicht wirtschaftlich ausgewertet, und deren produzierter
      Strom geht vollständig in der EV-Ersparnis und Einspeisung auf."* Nicht
      wirtschaftlich ausgewertet heißt: **als Komponente** (keine eigene Zeile,
      Wirtschaftlichkeit „nicht bewertet", Ertrag über „Ertrag/Jahr"); sein Strom
      zählt in der **Anlagen**-Bilanz voll — auf beiden Achsen, Menge wie Geld.

      ⚑ **Die Umsetzung war zusätzlich in sich falsch, und das hat den Anlass
      gegeben:** Der
      Subtrahend derselben Formel ist ``zaehler.einspeisung_kwh`` — der
      **Hauszähler**, der die Einspeisung *aller* Erzeuger misst. Die
      beabsichtigte Abgrenzung (PV-rein) kam damit nur heraus, solange der
      sonstige Erzeuger **nichts einspeiste** — genau der Fall beider damaliger
      Proben. Sobald er einspeist, wurde seine **ganze Erzeugung** von der PV
      abgezogen, nicht etwa sein Eigenverbrauch. An einer Probe-Anlage gemessen (PV 1000, BHKW 200
      davon 150 eingespeist, Hauszähler-Einspeisung 750): Diese Sicht lieferte
      **250 kWh / 75,00 €**, während sie die Menge **450,0 kWh** in derselben
      Zeile auswies — und Cockpit und T-Konto 135,00 € nannten. Weder 450 noch
      400 (Bilanz minus BHKW-Eigenverbrauch), sondern 250: **kein Entscheid
      ergibt diese Zahl.**

      ⚑ **Der geltende Vertrag** (Maintainer, 2026-09-03): *Ein sonstiger
      Erzeuger wird nicht wirtschaftlich ausgewertet — als **Komponente** —, aber
      sein erzeugter Strom geht **vollständig** in der EV-Ersparnis und der
      Einspeisung der **Anlage** auf.* Die Einspeise-Seite tat das schon (sie
      liest den Hauszähler); die Eigenverbrauchs-Seite zieht damit nach.
      ⭐ Und sie liest jetzt dasselbe Feld wie ``kennzahlen_aus_fakten`` weiter
      unten: Menge und Geldwert stimmen **konstruktionsbedingt** überein, nicht
      durch Nachrechnen. Genau das war der Gegenstand von **N-131** und **N-375**.
    - ``bkw_eigenverbrauch_kwh`` ist der **Rest**-Eigenverbrauch aus
      ``bkw_finanz_beitrag``, nie der gemessene Rohwert — sonst zählt derselbe
      Fluss zweimal. ⚠ Unberührt: ``hinter_zaehler_kwh`` ist ``pv_kwh`` **plus**
      ``sonstiges_erzeugung``; das BKW steckt in beiden gleichermaßen, die
      P9-Mechanik ändert sich nicht.
    """
    _anteile = komponenten_anteile_des_fakts(fakt)
    return FinanzZeileEingabe(
        jahr=fakt.jahr,
        monat=fakt.monat,
        einspeisung_kwh=fakt.zaehler.einspeisung_kwh,
        netzbezug_kwh=fakt.zaehler.netzbezug_kwh,
        pv_erzeugung_kwh=fakt.erzeugung.hinter_zaehler_kwh,
        speicher_ladung_kwh=fakt.speicher.ladung_kwh,
        speicher_entladung_kwh=fakt.speicher.entladung_kwh,
        v2h_entladung_kwh=fakt.emob.v2h_entladung_kwh,
        abgabe_dritte_kwh=fakt.sonstiges.abgabe_kwh,
        speicher_netzladung_kwh=fakt.speicher.netzladung_kwh,
        speicher_wirkungsgrad_prozent=fakt.speicher.wirkungsgrad_prozent,
        speicher_teile=fakt.speicher.teile,
        bkw_eigenverbrauch_kwh=fakt.bkw.rest_eigenverbrauch_kwh,
        neg_preis_kwh=fakt.eeg.neg_preis_kwh,
        monatsdaten=fakt.meta.monatsdaten,
        # N-588: der Aggregat-Helper bewertet den Eigenverbrauch ohne die Wandlungsverluste, wenn der Vertrag hält.
        wandlungsverluste_kwh=fakt.erzeugung.wandlungsverluste_kwh,
        verluste_grund=fakt.erzeugung.verluste_grund,
        # N-770 (Bauplan §1): mit gemessenem Netzbezug zum WP-Tarif der PV-Anteil der Wärmepumpe P = S − N und der Preis
        # des eigenen WP-Tarifs — die Ersparnis bewertet P zum WP-Tarif (`finanz_aggregat.bewerte_eigenverbrauch`).
        wp_pv_kwh=_anteile.wp_pv_kwh if _anteile is not None else None,
        wp_tarif_cent=_anteile.wp_cent if _anteile is not None else None,
    )

def eauto_effizienz_des_fakts(emob: EmobFakten) -> EffizienzWert:
    """kWh/100 km der Anlage in einem Monat aus den Mengen **je Auto** des Fakts (N-873, Layer ``eauto_effizienz_monat``).

    Je privatem Auto Fahrverbrauch, Heimladung (``je_auto``: gemessen, zugeordneter Rest, Schätzung) und Extern
    (``extern_je_fahrzeug``) gegen seine km; dazu das Extern ohne Auto (Wallbox-Zeile, Altbestand). Der eine Eingang für
    Cockpit → Komponenten, Übersicht und Auswertungen → Tabelle; *Cockpit → Monat* fragt denselben Layer mit den Werten
    seiner Quellen (``aktueller_monat/finanzen.py``).
    """
    return eauto_effizienz_monat(
        fahrverbrauch_je_auto=emob.fahrverbrauch_je_fahrzeug,
        heimladung_je_auto={i: a.ladung_kwh for i, a in emob.je_auto.items()},
        extern_je_auto=emob.extern_je_fahrzeug,
        km_je_auto=emob.km_je_fahrzeug,
        extern_ohne_auto_kwh=emob.extern_ohne_auto_kwh,
    )


def eauto_ladung_je_100km_des_fakts(emob: EmobFakten) -> EffizienzWert:
    """«Ladung je 100 km» der Anlage in einem Monat — das Feldpaar der Community-Sendung (Fachregel E-20, Fund N-874).

    Je privatem Auto (``je_auto``; Dienstwagen und Gastfahrzeug stehen dort nicht) seine Heimladung, wenn sie die Zahl
    je Auto an «Heim: gesamt» (Art ``gemessen``) oder sein Teil vom Rest der Wallbox (Art ``rest``) ist — **nie die
    Schätzung aus dem Fahrverbrauch** (dann 0) — plus sein Extern (``extern_je_fahrzeug``), gegen seine km. Der
    Fahrverbrauch ersetzt die Ladung nicht: der Layer ``eauto_effizienz_monat`` bekommt keinen. Damit zählt ein Auto
    nur mit km > 0 und Energie > 0, und das Extern der Wallbox-Zeile (``extern_ohne_auto_kwh``, Altbestand) geht in
    den Zähler, sobald ein Auto zählt. ``basis_kwh`` und ``km`` des Ergebnisses sind das Paar; ohne zählendes Auto ist
    ``wert`` ``None``.

    ⚠ Nicht die Kachel *Cockpit → Monat* (``eauto_effizienz_des_fakts``): die nimmt einen gepflegten Fahrverbrauch vor
    der Ladung und die Schätzung als Heimladung. Ladung je 100 km enthält die Ladeverluste.
    """
    return eauto_effizienz_monat(
        fahrverbrauch_je_auto={},
        heimladung_je_auto={
            i: a.ladung_kwh for i, a in emob.je_auto.items() if a.art in (ART_GEMESSEN, ART_REST)
        },
        extern_je_auto=emob.extern_je_fahrzeug,
        km_je_auto=emob.km_je_fahrzeug,
        extern_ohne_auto_kwh=emob.extern_ohne_auto_kwh,
    )


def extern_euro_der_ersparnis(emob: EmobFakten) -> float:
    """Die externen Ladekosten des Monats, die in die E-Mob-Ersparnis eingehen (E-19 Satz 3).

    ``extern_euro`` ohne das Extern der Plug-in-Hybride ohne erfasste km (``km_nicht_erfasst``): ein Auto ohne
    Kilometer-Wert hat im Monat keine Ersparnis, also zieht sein Extern auch keine ab — so rechnen Cockpit → Monat,
    Cockpit → Jahr und der E-Auto-Hub je Auto. Abgezogen wird nur, wenn das Extern-Paar von der Auto-Seite kommt
    (``extern_je_fahrzeug``); das Extern der Wallbox-Zeilen gehört keinem Auto und geht nach den km der Verteilung an
    die Autos mit km.
    """
    if not emob.km_nicht_erfasst or not emob.extern_je_fahrzeug:
        return emob.extern_euro
    ohne_km = sum(
        float((emob.ladedaten_je_inv.get(i) or {}).get("ladung_extern_euro") or 0)
        for i in emob.km_nicht_erfasst
    )
    return emob.extern_euro - ohne_km


def emob_ladung_der_co2_bilanz(emob: EmobFakten) -> tuple[float, float]:
    """``(PV-kWh, Netz-kWh)`` der privaten Heimladung, die in die CO₂-Bilanz der E-Mobilität eingeht (CO₂ wie Geld).

    Die private Heimladung ohne die Ladung der Plug-in-Hybride ohne erfasste km (``km_nicht_erfasst``, E-19 Satz 3;
    Gernot 15.12.2026: «CO₂ wie Geld») — ein Monat ohne Kilometer-Wert hat keine Ersparnis und keine CO₂-Bilanz. Eine
    eingetragene 0 ist ein Wert: dann trägt die Ladung ihr Strom-CO₂ wie beim Elektroauto.
    """
    ohne_km = [emob.je_auto[i] for i in emob.km_nicht_erfasst if i in emob.je_auto]
    if not ohne_km:
        return emob.ladung_pv_kwh, emob.ladung_netz_kwh
    return (
        emob.ladung_pv_kwh - sum(a.pv_kwh for a in ohne_km),
        emob.ladung_netz_kwh - sum(a.netz_kwh for a in ohne_km),
    )


#: Die Antwortfelder von `emob_nicht_zugeordnet_und_gast` (Cockpit → Monat/Jahr, Wallbox-Hub; Anzeige in Stufe 2b).
EMOB_REST_GAST_FELDER: tuple[str, ...] = (
    "emob_nicht_zugeordnet_kwh", "emob_nicht_zugeordnet_pv_kwh", "emob_nicht_zugeordnet_netz_kwh",
    "emob_gast_kwh", "emob_gast_pv_kwh", "emob_gast_netz_kwh",
)


def _kwh_2(x: float) -> float:
    """Auf 2 Stellen gerundet, nachdem das Gleitkomma-Rauschen entfernt ist (erst 9 Stellen, dann 2).

    Gemessen (Test N9 ``wallbox``/W6b, 16.12.2026): der PV-Teil des Rests der Wallbox war in zwei Welten, die sich nur in
    gelöschten Werten unterscheiden, 0,5250000000000128 gegen 0,5249999999999986 — ``round(x, 2)`` ergab 0,53 gegen 0,52
    (Netz-Teil 0,61 gegen 0,62), obwohl beide Zahlen dieselbe Menge sind.
    """
    return round(round(x, 9), 2)


def emob_nicht_zugeordnet_und_gast(quelle) -> dict[str, Optional[float]]:
    """E-17 und E-19 Satz 2: «Nicht zugeordnet» (Rest der Wallbox ohne Empfänger) und «Gastfahrzeuge» (die Zahl je
    Gastfahrzeug) — kWh, PV-Teil, Netz-Teil als fertige Zahlen. Beides ist Verbrauch der Wallbox, nicht Heimladung der
    eigenen Autos und nicht in der E-Mob-Ersparnis.

    ``quelle`` ist ein ``EmobFakten`` oder ein ``EmobHeimladungEntscheid`` (beide tragen ``rest_*``,
    ``rest_zugeordnet``, ``gast_je_auto`` und ``wallbox_in_betrieb``). Ohne Quelle oder ohne private Wallbox in Betrieb
    sind alle Felder ``None`` (kein Rest, den es geben könnte).
    """
    if quelle is None or not quelle.wallbox_in_betrieb:
        return dict.fromkeys(EMOB_REST_GAST_FELDER)
    nz_pv = 0.0 if quelle.rest_zugeordnet else quelle.rest_pv_kwh
    nz_netz = 0.0 if quelle.rest_zugeordnet else quelle.rest_netz_kwh
    gast_pv = sum(a.pv_kwh for a in quelle.gast_je_auto.values())
    gast_netz = sum(a.netz_kwh for a in quelle.gast_je_auto.values())
    return {
        "emob_nicht_zugeordnet_kwh": _kwh_2(nz_pv + nz_netz),
        "emob_nicht_zugeordnet_pv_kwh": _kwh_2(nz_pv),
        "emob_nicht_zugeordnet_netz_kwh": _kwh_2(nz_netz),
        "emob_gast_kwh": _kwh_2(gast_pv + gast_netz),
        "emob_gast_pv_kwh": _kwh_2(gast_pv),
        "emob_gast_netz_kwh": _kwh_2(gast_netz),
    }


def kennzahlen_aus_fakten(fakten: Iterable[MonatsFakt]) -> VerbrauchsKennzahlen:
    """Verbrauchs-Kennzahlen über MEHRERE Monate — Mengen summieren, dann rechnen.

    **Nicht dasselbe wie die Summe der Monats-Kennzahlen**, und der Unterschied
    ist keine Rundung: ``direktverbrauch = max(0, PV − Einspeisung − Ladung)``
    klemmt bei 0. Monatsweise geklemmt und dann summiert kommt ein anderer (in der
    Regel höherer) Eigenverbrauch heraus als aus den Perioden-Summen. Die vier
    Finanz-Sichten rechnen heute über die Perioden-Summen — genau das tut diese
    Funktion, damit ein Umhängen auf die Schicht keine Zahl **still** verschiebt.
    Wer die Monatszahl braucht, nimmt ``fakt.kennzahlen``.
    """
    fakten = list(fakten)
    return berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=sum(f.erzeugung.hinter_zaehler_kwh for f in fakten),
        einspeisung_kwh=sum(f.zaehler.einspeisung_kwh for f in fakten),
        netzbezug_kwh=sum(f.zaehler.netzbezug_kwh for f in fakten),
        speicher_ladung_kwh=sum(f.speicher.ladung_kwh for f in fakten),
        speicher_entladung_kwh=sum(f.speicher.entladung_kwh for f in fakten),
        v2h_entladung_kwh=sum(f.emob.v2h_entladung_kwh for f in fakten),
        abgabe_dritte_kwh=sum(f.sonstiges.abgabe_kwh for f in fakten),
        **netzladung_der_fakten(fakten),
    )


def netzladung_der_fakten(fakten: Iterable[MonatsFakt]) -> dict:
    """Teil 2u «Netzstrom über den Speicher»: die Eingänge der Teilung für Sichten, die über MEHRERE Monate aus
    Perioden-Summen rechnen — ``{speicher_netzladung_kwh: Σ Netzladung, speicher_wirkungsgrad_prozent: kleinster η}``
    als Schlüsselwörter für ``berechne_verbrauchs_kennzahlen``. Ohne Netzladung Σ 0 ⇒ bitgleich zur Formel davor."""
    from backend.core.berechnungen.speicher_wirtschaftlichkeit import summiere_teile

    fakten = list(fakten)
    mit_netz = [f for f in fakten if f.speicher.netzladung_kwh > 0]
    # Nachtrag N2: bei mehreren Speichern die Teilung je Speicher — nur, wenn jeder Monat mit Netzladung seine Teile trägt.
    teile = summiere_teile(f.speicher.teile for f in mit_netz) if mit_netz and all(f.speicher.teile for f in mit_netz) else ()
    # Nachtrag N3 (R2, Entscheid Master 27.11.2026): der Zeitraum ist die Summe seiner Monate, jeder nach seiner Art —
    # die Teilung ist Σ der Teilungen der Monate (mit Abschluss aus den Monatssummen, ohne aus den Tagen), nicht eine
    # neue Teilung der Perioden-Summen. Ohne Monat mit Netzladung ``None`` ⇒ bitgleich.
    mit_teilung = [f for f in fakten if f.kennzahlen.speicher_netzladung_kwh is not None]
    return {
        "speicher_netzladung_kwh": sum(f.speicher.netzladung_kwh for f in fakten),
        "speicher_wirkungsgrad_prozent": min((f.speicher.wirkungsgrad_prozent for f in fakten), default=95.0),
        "speicher_teile": teile or None,
        "netzstrom_ueber_speicher_kwh": (sum(f.kennzahlen.netzstrom_ueber_speicher_kwh for f in mit_teilung)
                                         if mit_teilung else None),
    }

def bewertbare_wandlungsverluste_aus_fakten(fakten: Iterable[MonatsFakt]) -> float:
    """Σ der Wandlungsverluste, die Geld, USt und CO₂ abziehen (N-588) — je Monat nach dem Messpunkt-Vertrag
    (``bewertbare_wandlungsverluste_kwh``), dann summiert.

    Für Sichten, die den Eigenverbrauch über MEHRERE Monate aus Perioden-Summen bilden (``kennzahlen_aus_fakten``,
    Übersicht, HA-Export): ``eigenverbrauch_ohne_verluste_kwh(ev, bewertbare_wandlungsverluste_aus_fakten(f), None)``
    — der Vertrag ist dann schon je Monat entschieden (``None`` = „gilt"). Ohne Verluste 0, der Eigenverbrauch bleibt
    bitgleich."""
    return sum(
        bewertbare_wandlungsverluste_kwh(f.erzeugung.wandlungsverluste_kwh, f.erzeugung.verluste_grund)
        for f in fakten
    )


def speicher_entladung_mit_wert(fakt: MonatsFakt) -> Optional[float]:
    """Die Entladung des Monats, wenn sie einen Wert hat — auch 0 (Harte Regel «Zähler und HA-Parität» Nr. 2 c): die
    Marke ``speicher_entladung`` in ``meta.mengen_mit_wert`` (Monatsabschluss oder Zeile der Tage, der Monatsabschluss
    geht vor, ``bau._marken_aus_tagen``) oder eine Menge über 0; sonst ``None`` (Nr. 2 b). Eingang von ``vollzyklen``."""
    e = fakt.speicher.entladung_kwh
    return e if "speicher_entladung" in fakt.meta.mengen_mit_wert or e > 0 else None


def pv_kwh_mit_wert(fakt: MonatsFakt) -> Optional[float]:
    """Die PV-Erzeugung des Monats (Module + Balkonkraftwerk), wenn sie einen Wert hat — auch 0 (Harte Regel «Zähler und
    HA-Parität» Nr. 2 c): die Marke ``pv`` in ``meta.mengen_mit_wert`` (``bau._mengen_mit_wert``) oder eine Menge über
    0; sonst ``None`` (Nr. 2 b, Befund ``pv_erzeugung_fehlt_monate``). Dieselbe Regel wie Cockpit → Monat."""
    pv = fakt.erzeugung.pv_kwh
    return pv if "pv" in fakt.meta.mengen_mit_wert or pv > 0 else None


def speicher_entladung_der_fakten(fakten: Iterable[MonatsFakt]) -> Optional[float]:
    """Σ der Entladung über die Monate mit Wert (``speicher_entladung_mit_wert``); ``None``, wenn kein Monat einen Wert
    trägt — eine Summe zählt die vorhandenen Werte (Nr. 6), ohne einen davon ist sie kein Wert."""
    werte = [w for w in (speicher_entladung_mit_wert(f) for f in fakten) if w is not None]
    return sum(werte) if werte else None


def speicher_ladung_mit_wert(fakt: MonatsFakt) -> Optional[float]:
    """Die Ladung des Monats, wenn sie einen Wert hat — auch 0 (Harte Regel Nr. 2 c): die Marke ``speicher_ladung`` in
    ``meta.mengen_mit_wert`` oder eine Menge über 0; sonst ``None`` (Nr. 2 b). Dieselbe Regel wie die Entladung."""
    lad = fakt.speicher.ladung_kwh
    return lad if "speicher_ladung" in fakt.meta.mengen_mit_wert or lad > 0 else None


def speicher_paar_der_fakten(fakten: Iterable[MonatsFakt]) -> SpeicherPaarSummen:
    """Ladung, Entladung und Netzladung über genau die Monate, die Ladung UND Entladung mit Wert tragen (R-Q,
    ``speicher_paar_summen``) — der Eingang des Wirkungsgrads im PDF-Jahresbericht wie am Speicher-Hub."""
    return speicher_paar_summen([
        (f.jahr, f.monat, speicher_ladung_mit_wert(f), speicher_entladung_mit_wert(f), f.speicher.netzladung_kwh)
        for f in fakten
    ])


def pv_erzeugungs_monate(fakten: Iterable[MonatsFakt]) -> set[MonatsSchluessel]:
    """Die Monate, in denen die Anlage PV erzeugt hat — der Nenner des spezifischen Ertrags.

    Ein Monat zählt, wenn die Modul-Auflösung einen Eintrag hat (gemessen, über den
    Anlagenwert verteilt oder als Lücke), ein Balkonkraftwerk einen eigenen Wert > 0
    meldet oder ein Balkonkraftwerk ohne eigenen Wert seinen Anteil am gespeicherten
    Anlagenwert trägt (N-621, ``ErzeugungFakten.bkw_aus_anlagenwert_kwh``). Ein Monat
    ohne jede dieser Spuren trägt 0 zur PV-Summe bei und würde als Nenner-Monat den
    Jahreswert verzerren.

    ⭐ **Eine Stelle für die Kachel und den HA-Sensor** (N-621 H1, Entscheid des Masters
    04.10.2026): *Cockpit → Übersicht* (``cockpit/uebersicht.py``) und der HA-Sensor
    ``spezifischer_ertrag_kwh_kwp`` (``ha_export/anlage_energie.py``) nennen für dieselbe
    Anlage denselben Wert, also dieselbe Monatsmenge. Bis dahin zählte der HA-Export nur
    Monate mit Modul-Eintrag: eine reine Balkonkraftwerk-Anlage stand dort bei 143,75
    statt 586,73 kWh/kWp (Übersicht), und mit dem BKW-Anteil aus N-621 allein wären es
    1 105,77 geworden.

    Nicht dieselbe Frage wie ``hat_pv_imd`` in ``api/routes/monatsdaten.py``: dort geht es
    je **Zeile** um „Wert oder Lücke anzeigen" (P4, ``None`` statt 0) — eine BKW-Zeile mit
    gepflegter 0 und die Tagesebene zählen dort mit, hier nicht.
    """
    return {
        f.schluessel for f in fakten
        if f.erzeugung.pv_je_modul
        or f.bkw.erzeugung_kwh > 0
        or f.erzeugung.bkw_aus_anlagenwert_kwh > 0
    }

def pv_unvollstaendig_monate(fakten: Iterable[MonatsFakt]) -> list[MonatsSchluessel]:
    """Die Monate, deren PV-Achse eine **Teilsumme** ist — chronologisch.

    ``pv_vollstaendig is False`` heißt: mindestens ein im Monat aktives Modul
    hat keinen Wert und es gibt kein Anlagen-Aggregat, das die Lücke füllt
    (``pv_summe_je_monat`` → ``None``). ``ErzeugungFakten.pv_kwh`` trägt dann
    die vorhandenen Werte (seit N-626: die gemessenen Module plus Balkonkraftwerk;
    bis 04.10.2026 fiel die ganze Modulsumme weg und mit einem BKW stand dessen
    Erzeugung allein da) — eine Teilsumme. Sie ist nie zu hoch; ob sie zu niedrig
    ist, hängt am fehlenden Modul: war es im Monat wirklich außer Betrieb, stimmt
    sie (Gernot zu N-626, 04.10.2026: ein Modul-Ausfall kann auch korrekt sein).
    """
    return [
        (f.jahr, f.monat) for f in fakten if not f.erzeugung.pv_vollstaendig
    ]

def pv_unvollstaendig_hinweis(fakten: Iterable[MonatsFakt]) -> Optional[str]:
    """**Der eine Satz**, mit dem eine Sicht eine PV-Teilsumme beschriftet.

    ``None`` heißt „vollständig" — die Sicht rendert dann nichts.

    Warum es diese Funktion gibt und nicht je Route einen eigenen Satz: Das
    Flag ``ErzeugungFakten.pv_vollstaendig`` wurde gesetzt, getestet — und von
    **keiner** Route gelesen (0 Treffer in ``backend/api``, gemessen 29.08.2026).
    Genau das nennt ``docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md`` §2.4 den
    schärfsten Einzelbefund der Inventur: *ein Provenance-Flag ohne Leser ist
    kein Provenance.* §3 Regel 2 verlangt deshalb: wer eines einführt, liefert
    es im selben Schritt aus.

    **Beschriften, nicht unterdrücken** — ``pv_kwh`` ist eine **additive Summe**
    und damit nie zu hoch (§3): fehlt dem Modul Erzeugung, ist sie zu niedrig;
    war es wirklich außer Betrieb, stimmt sie (N-626). Der Satz sagt deshalb
    beides, bedingt — nicht mehr „zu niedrig" schlechthin. Der Nutzer weiß, in
    welche Richtung er korrigieren muss; eine Unterdrückung nähme ihm eine
    brauchbare Zahl. Die Gegenprobe steht eine Ebene tiefer: ``tagesbilanz`` unterdrückt
    ``eigenverbrauch``, weil das eine **Differenz** ist.

    ⛔ **Ausdrücklich KEIN zweiter Melder.** Dass PV-Werte fehlen, meldet der
    Daten-Checker längst (``daten_checker/energieprofil.py::_check_pv_erzeugung``
    → WARNING „PV-Erzeugung unvollständig in N Monat(en)", ERROR „PV-Erzeugung
    fehlt"), samt Link auf den Monatsabschluss. Diese Funktion baut daneben
    keine zweite Befundliste auf, sondern beantwortet die andere Frage: der
    Checker sagt *„was musst du nachtragen?"* (anlagenweit, mit Reparaturweg),
    die Beschriftung sagt *„worauf beruht **diese** Zahl?"* (genau der gezeigte
    Zeitraum, am Wert). Das ist die Zuständigkeitsgrenze aus §4 des Konzepts —
    und die Trennung, die beim Rückbau von N-346 gerissen war: dort stand eine
    **zweite Kategorie** über einem schon gemeldeten Sachverhalt.
    """
    monate = pv_unvollstaendig_monate(fakten)
    if not monate:
        return None
    namen = ", ".join(f"{m:02d}/{j}" for j, m in monate[:6])
    if len(monate) > 6:
        namen += f" (+{len(monate) - 6} weitere)"
    return (
        f"Die PV-Erzeugung ist in {len(monate)} Monat(en) eine Teilsumme "
        f"({namen}): dort fehlt mindestens einem Modul der Monatswert und es gibt "
        "keinen Gesamtwert zum Verteilen. War das Modul in diesem Monat wirklich "
        "außer Betrieb, stimmt die Zahl; sonst fehlt seine Erzeugung — in der "
        "PV-Erzeugung, im spezifischen Ertrag und im daraus gerechneten Ertrag."
    )


#: N-664/N-671 (K4): woher die Erzeugung eines Balkonkraftwerks in einem Monat kommt — aus den Monats-Fakten.
BKW_ERZEUGUNG_GEMESSEN = "gemessen"        # der eigene Wert des Geräts (``BkwFakten.erzeugung_je_investition``)
BKW_ERZEUGUNG_KWP_ANTEIL = "kwp_anteil"    # Anteil am Anlagenzähler nach kWp (``bkw_aus_anlagenwert_je_investition``)
BKW_ERZEUGUNG_ABGETRETEN = "abgetreten"    # an die Modul-Kinder abgetreten (ADR-002/P11) — dort steht sie, hier 0


@dataclass(frozen=True)
class BkwMonatsBeitrag:
    """Was EIN Balkonkraftwerk in EINEM Monat beiträgt — Erzeugung, Herkunft und die zwei Eigenverbrauchs-Anteile.

    ``anteil`` ist der Anteil an der Hausbilanz (Menge: Eigenverbrauch, Einspeisung, Quote), ``anteil_bewertet``
    derselbe Anteil am Eigenverbrauch OHNE die bewertbaren Wandlungsverluste (Geld und CO₂, N-588/P15).
    ``eigene_zeile_traegt`` sagt, ob die gespeicherte Zeile des Geräts gilt (gemessener EV, gespeicherte Einspeisung).
    """

    erzeugung_kwh: float
    erzeugung_quelle: str
    eigenverbrauch_gemessen_kwh: float
    eigene_zeile_traegt: bool
    anteil: BkwEigenverbrauchsAnteil
    anteil_bewertet: BkwEigenverbrauchsAnteil


def bkw_beitrag_im_monat(
    bkw_id: int,
    fakt: Optional[MonatsFakt],
    *,
    zeile_erzeugung_kwh: float,
    zeile_eigenverbrauch_kwh: float,
    abgetreten: bool,
) -> BkwMonatsBeitrag:
    """Der Beitrag EINES Balkonkraftwerks in EINEM Monat — **eine** Stelle für *Komponenten → Balkonkraftwerk* und die
    Zeile „Balkon" im T-Konto von *Cockpit → Monat* (N-724).

    Bis 12.10.2026 stand diese Rechnung nur im Hub; das T-Konto setzte daneben die **ganze** Erzeugung als
    Eigenverbrauch an (``eigenverbrauch_kwh or pv_erzeugung_kwh``) — gemessen 27,00 € gegen 18,82 € im Hub für denselben
    Monat, und ein an Modul-Kinder abgetretenes Gerät trug dort weiter 27,00 €, obwohl seine Erzeugung schon über die
    Kinder im Anlagen-Eigenverbrauch steckt.

    Erzeugung (N-664/N-671): abgetreten (ADR-002/P11) ⇒ 0; sonst der eigene Wert aus den Fakten, und wo das Gerät
    Empfänger des Anlagenwerts ist, sein kWp-Anteil (N-621). Ohne Fakt bleibt der Wert der Zeile. Der gemessene
    Eigenverbrauch gilt nur, wenn die eigene Zeile trägt (P9-Zusatzregel wie ``roh.py::falte``). Den Anteil am
    Eigenverbrauch entscheidet ``bkw_eigenverbrauch_anteil`` (ADR-002/P9, ``core/berechnungen/bkw_finanz.py``) — ohne
    Zählerzeile ist er nicht bewertbar (P4), keine 0 und keine ganze Erzeugung.
    """
    if abgetreten:
        erzeugung, quelle = 0.0, BKW_ERZEUGUNG_ABGETRETEN
    elif fakt is None:
        erzeugung, quelle = zeile_erzeugung_kwh, BKW_ERZEUGUNG_GEMESSEN
    elif bkw_id in fakt.erzeugung.bkw_aus_anlagenwert_je_investition:
        erzeugung = fakt.erzeugung.bkw_aus_anlagenwert_je_investition[bkw_id]
        quelle = BKW_ERZEUGUNG_KWP_ANTEIL
    else:
        erzeugung = fakt.bkw.erzeugung_je_investition.get(bkw_id, 0.0)
        quelle = BKW_ERZEUGUNG_GEMESSEN
    eigene_zeile_traegt = quelle == BKW_ERZEUGUNG_GEMESSEN
    ev_gemessen = zeile_eigenverbrauch_kwh if eigene_zeile_traegt else 0.0
    hinter_zaehler = fakt.erzeugung.hinter_zaehler_kwh if fakt else 0.0
    # N-736: „bewertbar" erst mit erfassten Netzfeldern — eine Einspeisung 0 ohne Herkunft ist keine Bilanz (wie ohne Zeile).
    hat_zaehlerzeile = bool(fakt and fakt.meta.hat_zaehlerzeile and fakt.meta.netz_erfasst)
    ev_anlage = fakt.kennzahlen.eigenverbrauch_kwh if fakt else 0.0
    anteil = bkw_eigenverbrauch_anteil(
        bkw_erzeugung_kwh=erzeugung,
        bkw_eigenverbrauch_gemessen_kwh=ev_gemessen,
        erzeugung_hinter_zaehler_kwh=hinter_zaehler,
        eigenverbrauch_gesamt_kwh=ev_anlage,
        hat_zaehlerzeile=hat_zaehlerzeile,
    )
    # N-588 (Entscheid Master 10.10.2026, F-1 (A)): Ersparnis und CO₂ bewerten den Anteil am Eigenverbrauch OHNE die
    # Verluste, wenn der Messpunkt-Vertrag hält — sonst sind beide Anteile gleich.
    anteil_bewertet = bkw_eigenverbrauch_anteil(
        bkw_erzeugung_kwh=erzeugung,
        bkw_eigenverbrauch_gemessen_kwh=ev_gemessen,
        erzeugung_hinter_zaehler_kwh=hinter_zaehler,
        eigenverbrauch_gesamt_kwh=(
            eigenverbrauch_ohne_verluste_kwh(
                ev_anlage, fakt.erzeugung.wandlungsverluste_kwh, fakt.erzeugung.verluste_grund,
            ) if fakt else 0.0
        ),
        hat_zaehlerzeile=hat_zaehlerzeile,
    )
    return BkwMonatsBeitrag(
        erzeugung_kwh=erzeugung,
        erzeugung_quelle=quelle,
        eigenverbrauch_gemessen_kwh=ev_gemessen,
        eigene_zeile_traegt=eigene_zeile_traegt,
        anteil=anteil,
        anteil_bewertet=anteil_bewertet,
    )
