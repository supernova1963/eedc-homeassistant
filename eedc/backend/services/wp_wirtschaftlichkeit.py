"""WP-Wirtschaftlichkeit — Single Source of Truth für Ersparnis-Berechnung.

Anlass: 6-Sprachen-Drift bei der WP-Ersparnis-Anzeige (siehe Issue #178 +
`docs/archive/INVENTUR-DRIFT-AUDIT.md`, Domäne A1).

Vorher: vier Render-Stellen (Cockpit-Monatsbericht, Cockpit-Übersicht,
Cockpit-WP-Detail, Auswertungen-Komponenten) rechneten unterschiedliche
Werte für dieselbe Anlage — bis zu 54€ Drift bei detLANs WP (#178).

Nachher: alle Render-Stellen rufen `berechne_wp_ersparnis(...)` auf und
bekommen denselben Wert.

Formel:
    alte_heizung_kosten = waerme / wirkungsgrad × gaspreis_cent / 100
    wp_kosten = strom × wp_strompreis_cent / 100
    ersparnis = alte_heizung_kosten − wp_kosten

Wirkungsgrad: über den Layer-SoT `alter_wirkungsgrad` — 0.90 Gas, 0.85 Öl,
1.0 Strom-Direktheizung (kanon. in WP_WIRKUNGSGRAD_*_DEFAULT).
Gaspreis: monatlicher Override (Monatsdaten.gaspreis_cent_kwh) > params.alter_preis_cent_kwh > Default 12 ct.
WP-Strompreis: separater WP-Tarif > allgemeiner Tarif > Default 30 ct.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from backend.core.zahlenformat import fmt_euro, fmt_zahl

from backend.core.investition_parameter import (
    PARAM_WAERMEPUMPE,
    PARAM_WAERMEPUMPE_DEFAULTS,
)
from backend.core.berechnungen import (
    alter_wirkungsgrad,
    ersetzt_keine_heizung,
    gas_kosten_altanlage,
)
from backend.core.wirtschaftlichkeit_defaults import (
    GASPREIS_DEFAULT_CENT,
    NETZBEZUG_DEFAULT_CENT,
    WP_WIRKUNGSGRAD_GAS_DEFAULT,
)


@dataclass
class WPErsparnisErgebnis:
    """Ergebnis der WP-Ersparnis-Berechnung."""
    ersparnis_euro: float
    alte_heizung_kosten_euro: float
    wp_kosten_euro: float
    # Diagnostik: welcher Gaspreis wurde tatsächlich verwendet?
    verwendeter_gaspreis_cent: float
    verwendeter_wirkungsgrad: float
    # F-42: Konnte gegen eine alte Heizung gerechnet werden?
    #
    # `False` heißt: es gibt keinen Vergleichsgegenstand — entweder fehlt die
    # gemessene Wärme oder die WP hat laut Pflege nichts ersetzt. Die drei
    # Geld-/CO₂-Felder tragen dann eine **0, die keine Messung ist**, und genau
    # diese 0 darf nicht angezeigt werden (N-258-Klasse: „nicht bewertet heißt
    # keine Zahl"). Der Schnitt liegt bewusst hier und nicht in `Optional`-
    # Feldern: **Summieren darf 0 sein, Anzeigen nicht.** Wer über Geräte oder
    # Monate aufaddiert (`aktueller_monat`, `cockpit/uebersicht`,
    # `cockpit/komponenten`), addiert weiterhin korrekt 0 und braucht keine
    # None-Behandlung; wer eine Zahl **ausweist**, fragt dieses Flag.
    #
    # `wp_kosten_euro` ist davon ausgenommen und immer echt — *Strom × Preis*
    # hat mit der ersetzten Heizung nichts zu tun.
    bewertbar: bool = True

    # #263 K-2 (S4, Entscheid E-B): Stromkosten des **Kühlbetriebs**.
    # Kühlen ersetzt keine Heizung — es ist Komfortverbrauch. Diese Kosten
    # stecken in `wp_kosten_euro` mit drin (sie fallen ja an), gehen aber
    # **nicht** in den Ersparnis-Vergleich ein. 0.0 heißt „kein Kühlbetrieb
    # erfasst", nicht „kostenlos gekühlt".
    kuehl_kosten_euro: float = 0.0

    #: N-670 (Fachentscheid Master Wärme/Klima, 11.10.2026): das Etikett der Gerätezeile, wenn sie keine Ersparnis
    #: trägt, weil das Gerät im Zeitraum nur Strom ohne Wärme verbraucht hat ({@link WP_ETIKETT_STANDBY}). ``None`` bei
    #: jeder gewöhnlichen Zeile. Die Herleitung (``wp_ersparnis_berechnung``) nennt es statt einer Rechnung.
    etikett: Optional[str] = None


#: N-670: Etikett der Gerätezeile eines Monats mit gemessenem Strom > 0 und gemessener Wärme 0. Bewusst NICHT „kein
#: Heizbetrieb in diesem Zeitraum" — der Satz gehört dem Monat, in dem Strom UND Wärme 0 sind (§8a); hier lief das
#: Gerät, es gab nur keine Nutzenergie ab (Bereitschaft, Steuerung, Umwälzung).
WP_ETIKETT_STANDBY = "Standby"


def _wp_alter_wirkungsgrad(wp_parameter: Optional[dict]) -> float:
    """η der Altanlage aus den WP-Parametern — Wahl über den Layer-SoT.

    Vorher lokal als „0.85 für Öl, 0.90 sonst" — das traf die im Formular
    wählbare Strom-Direktheizung mit dem Gas-Kessel-Wirkungsgrad.
    """
    if wp_parameter is None:
        return alter_wirkungsgrad(None)
    return alter_wirkungsgrad(
        wp_parameter.get(PARAM_WAERMEPUMPE["ALTER_ENERGIETRAEGER"])
    )


#: B6/Y-3 (05.09.2026): der Formeltext, der die Rechnung von
#: `berechne_wp_ersparnis` beschreibt — und nur die. Bis dahin stand an drei
#: Stellen (Cockpit-Detailblock, T-Konto-Fallback im Client, PDF) ein Text ohne
#: Zusatzkosten und ohne den Kühlstrom-Abzug: bei einer Klimaanlage ergab der
#: gedruckte Rechenweg 10 €, während daneben 100 € standen (Style-Guide A6).
WP_ERSPARNIS_FORMEL = (
    "(Wärme ÷ Wirkungsgrad × Preis Alternative + Zusatzkosten ÷ 12) "
    "− (Strom − Kühlstrom) × WP-Strompreis"
)


def wp_ersparnis_berechnung(
    ergebnis: "WPErsparnisErgebnis",
    waerme_kwh: float,
    strom_kwh: float,
    strompreis_cent: float,
    wp_parameter: Optional[dict],
) -> str:
    """Die Rechnung hinter einer Ersparnis-Zahl, mit den Zahlen dieses Monats.

    Nennt Zusatzkosten und Kühlstrom nur, wenn sie größer 0 sind — sonst liest
    sich die Zeile wie früher: ``3.500,0 kWh / 0,90 × 12,0 ct − 1.000,0 kWh × 30,00 ct``.

    N-555 (§11): Der Docstring versprach schon immer die deutsche Schreibweise, der
    Code schrieb „3500.0 kWh / 0.90"; jetzt über ``core/zahlenformat.py``.

    N-670: Eine Standby-Zeile (``ergebnis.etikett``) trägt keine Rechnung — „0 kWh Wärme … − 40 kWh × 30 ct" ergäbe
    −12 € neben dem Wert 0 € (Style-Guide A6). Sie nennt Etikett und Mengen.
    """
    if ergebnis.etikett == WP_ETIKETT_STANDBY:
        return (
            f"{WP_ETIKETT_STANDBY}: {fmt_zahl(strom_kwh, 1)} kWh Strom, {fmt_zahl(waerme_kwh, 1)} kWh Wärme"
            " — ohne Wärme keine Ersparnis gegen die Alternative"
        )
    zusatz = _wp_zusatzkosten_jahr(wp_parameter) / 12
    alt = (
        f"{fmt_zahl(waerme_kwh, 1)} kWh / {fmt_zahl(ergebnis.verwendeter_wirkungsgrad, 2)}"
        f" × {fmt_zahl(ergebnis.verwendeter_gaspreis_cent, 1)} ct"
    )
    if zusatz > 0:
        alt += f" + {fmt_euro(zusatz)} Zusatzkosten"
    kuehl_kwh = (
        ergebnis.kuehl_kosten_euro * 100 / strompreis_cent if strompreis_cent else 0.0
    )
    if kuehl_kwh > 0:
        wp = (
            f"({fmt_zahl(strom_kwh, 1)} − {fmt_zahl(kuehl_kwh, 1)} Kühlstrom) kWh"
            f" × {fmt_zahl(strompreis_cent, 2)} ct"
        )
    else:
        wp = f"{fmt_zahl(strom_kwh, 1)} kWh × {fmt_zahl(strompreis_cent, 2)} ct"
    return f"{alt} − {wp}"


def _wp_zusatzkosten_jahr(wp_parameter: Optional[dict]) -> float:
    """Fixe Zusatzkosten der Altheizung je Jahr (€), 0 ohne Pflege."""
    if not wp_parameter:
        return 0.0
    return float(
        wp_parameter.get(PARAM_WAERMEPUMPE["ALTERNATIV_ZUSATZKOSTEN_JAHR"], 0) or 0
    )


def _wp_alter_preis_cent(wp_parameter: Optional[dict]) -> float:
    """Liest Gaspreis-Default aus WP-Parametern, sonst kanon. Default."""
    if wp_parameter is None:
        return GASPREIS_DEFAULT_CENT
    return wp_parameter.get(
        PARAM_WAERMEPUMPE["ALTER_PREIS_CENT_KWH"],
        PARAM_WAERMEPUMPE_DEFAULTS["alter_preis_cent_kwh"],
    ) or GASPREIS_DEFAULT_CENT


def berechne_wp_ersparnis(
    *,
    wp_waerme_kwh: float,
    wp_strom_kwh: float,
    wp_strompreis_cent: float,
    wp_parameter: Optional[dict] = None,
    monats_gaspreis_cent: Optional[float] = None,
    strom_kuehlen_kwh: float = 0.0,
) -> WPErsparnisErgebnis:
    """Berechnet WP-Ersparnis vs. fossile Heizung.

    Args:
        wp_waerme_kwh: Erzeugte Wärme (Heizung + Warmwasser) in kWh
        wp_strom_kwh: WP-Stromverbrauch in kWh
        wp_strompreis_cent: WP-Strompreis in ct/kWh (separater WP-Tarif oder
            allgemeiner Tarif als Fallback)
        wp_parameter: `Investition.parameter`-Dict für die Wärmepumpe.
            Wird genutzt für Wirkungsgrad-Wahl (Gas vs. Öl) und
            Default-Gaspreis (`alter_preis_cent_kwh`).
        monats_gaspreis_cent: Optionaler monatlicher Gaspreis-Override aus
            `Monatsdaten.gaspreis_cent_kwh`. Hat Vorrang vor dem Default
            aus den WP-Parametern.
        strom_kuehlen_kwh: #263 K-2 (Entscheid E-B) — der Anteil von
            `wp_strom_kwh`, der in den **Kühlbetrieb** ging. Er wird aus dem
            Ersparnis-Vergleich herausgenommen, bleibt aber in `wp_kosten_euro`
            enthalten. Default 0.0 = kein Split erfasst, Verhalten wie bisher.

    Returns:
        WPErsparnisErgebnis mit Ersparnis, Komponenten und Diagnostik.

    ⚑ **Warum der Kühlstrom herausgerechnet wird, und was ohne ihn passiert:**
    An einer eigenen Instanz gemessen (Klimaanlage, Juni: 26,4 kWh Heizen,
    158,4 kWh Kühlen, Gas ersetzt) stand vorher eine Ersparnis von **−45,04 €**
    und ein CO₂-Wert von **−52 kg** — weil die Formel die Stromkosten des
    *Kühlens* gegen die vermiedenen Gaskosten des *Heizens* stellte. Das ist
    kein Rechenfehler, sondern ein Kategorienfehler: eine Klimaanlage, die im
    Sommer kühlt, hat damit keine schlechtere Heizbilanz. Kühlen ersetzt keine
    Heizung — es gäbe ohne sie schlicht keine Kühlung.
    """
    # F-42: Die Stromkosten stehen auch dann fest, wenn der Vergleich entfällt —
    # sie hängen an Verbrauch und Tarif, nicht an der alten Heizung. Vorher gab
    # jeder der beiden Frühausstiege `wp_kosten_euro = 0` zurück; im Hub wurde
    # daraus „Stromkosten 0,00 €" neben 4.375 kWh Verbrauch.
    wp_kosten_ohne_vergleich = wp_strom_kwh * wp_strompreis_cent / 100
    # E-B: Der Kühlanteil wird nie negativ und nie größer als der Gesamtstrom —
    # die Invariante hält das schon im Schreibpfad, hier steht sie als Zusicherung
    # für Aufrufer, die ihre Zahlen aus einer anderen Quelle ziehen.
    kuehl_kwh = min(max(strom_kuehlen_kwh, 0.0), max(wp_strom_kwh, 0.0))
    kuehl_kosten = kuehl_kwh * wp_strompreis_cent / 100

    if wp_waerme_kwh <= 0:
        return WPErsparnisErgebnis(
            0.0, 0.0, wp_kosten_ohne_vergleich, 0.0,
            WP_WIRKUNGSGRAD_GAS_DEFAULT, bewertbar=False,
            kuehl_kosten_euro=kuehl_kosten,
        )

    # N-88/F2b: Wer nichts ersetzt hat, spart nichts ein — auch nicht die fixen
    # Zusatzkosten einer Anlage, die es nie gab. Der Wächter steht NEBEN dem
    # Wärme-Wächter darüber, nicht statt seiner: Ohne gemessene Wärme gibt es
    # keine Bezugsgröße, ohne ersetzte Heizung keinen Vergleichsgegenstand.
    if ersetzt_keine_heizung(
        (wp_parameter or {}).get(PARAM_WAERMEPUMPE["ALTER_ENERGIETRAEGER"])
    ):
        return WPErsparnisErgebnis(
            0.0, 0.0, wp_kosten_ohne_vergleich, 0.0,
            WP_WIRKUNGSGRAD_GAS_DEFAULT, bewertbar=False,
            kuehl_kosten_euro=kuehl_kosten,
        )

    wirkungsgrad = _wp_alter_wirkungsgrad(wp_parameter)

    if monats_gaspreis_cent is not None:
        gaspreis_cent = monats_gaspreis_cent
    else:
        gaspreis_cent = _wp_alter_preis_cent(wp_parameter)

    # B5/X-4 (05.09.2026): die fixen Zusatzkosten der Altheizung
    # (Schornsteinfeger, Wartung, Grundpreis — `alternativ_zusatzkosten_jahr`,
    # #141) gehören zu den vermiedenen Kosten, anteilig 1/12 je Monat.
    # ⛔ Bis hierher kannte diese Funktion sie nicht — die anlagenweite
    # Alternativkosten-Formel (`core/berechnungen/alternativkosten.py`), der
    # HA-Export-Sensor je Wärmepumpe und BERECHNUNGEN.md führten sie seit
    # v3.21.0. Gemessen an einem Monat mit 120 €/Jahr: Hub und Cockpit
    # 166,67 €, Export und Aussichten 176,67 € — dieselbe Wärmepumpe, zwei
    # Ersparnisse (SOLL §3.3 S1). Der Anteil steht NACH den beiden Wächtern
    # oben: ohne ersetzte Heizung gibt es auch keine Zusatzkosten einer
    # Anlage, die es nie gab (N-88).
    alte_heizung_kosten = (
        gas_kosten_altanlage(wp_waerme_kwh, wirkungsgrad, gaspreis_cent)
        + _wp_zusatzkosten_jahr(wp_parameter) / 12
    )
    wp_kosten = wp_strom_kwh * wp_strompreis_cent / 100
    # E-B: Verglichen wird die **Heizhälfte** — der Kühlstrom hat auf der
    # anderen Seite der Gleichung kein Gegenstück.
    ersparnis = alte_heizung_kosten - (wp_kosten - kuehl_kosten)

    return WPErsparnisErgebnis(
        ersparnis_euro=ersparnis,
        alte_heizung_kosten_euro=alte_heizung_kosten,
        wp_kosten_euro=wp_kosten,
        verwendeter_gaspreis_cent=gaspreis_cent,
        verwendeter_wirkungsgrad=wirkungsgrad,
        kuehl_kosten_euro=kuehl_kosten,
    )


# ═════════════════════════════════════════════════════════════════════════════
# N-609 — die EINE Gerätezeile und die Σ der Gerätezeilen eines Monats
# ═════════════════════════════════════════════════════════════════════════════
#
# Regel (N-605/N-609): die WP-Ersparnis einer Anlage ist in JEDER Sicht die Σ der Gerätezeilen je Monat. Die
# Gerätezeile hat EINE Fassung — diese Funktion —, und jede Sicht ruft sie: T-Konto (Cockpit → Monat), der Monat
# ohne Gerätezeile (laufend bzw. ohne Abschluss), Übersicht und Komponenten-Zeitreihe. Bis 04.10.2026 rechneten
# Übersicht, Komponenten-Zeitreihe und der Monat ohne Gerätezeile ein Aggregat über die Summenmengen mit dem
# Parametersatz der ERSTEN Wärmepumpe — zwei Geräte haben aber keine gemeinsame Referenz-WP (gemessen 50 statt 110 €;
# laufender Monat 1,44 statt 5,76 €). Die Übersicht rechnete dazu mit dem HEUTIGEN Tarif (P8, Tarifwechsel 0 statt
# 25 €) und ohne Monats-Gaspreis (25 statt 65 €).
#
# Technischer Grund für „je Zeile auf 2 Stellen gerundet": die Zeile ist ein ausgewiesener Betrag (T-Konto); die
# Summe der Sicht muss die Summe der ausgewiesenen Beträge sein, sonst steht neben fünf Zeilen à 10,81 € eine
# Jahreszahl von 54,07 € (gemessen).


def wp_ersparnis_zeile(
    *,
    waerme_kwh: Optional[float],
    strom_kwh: Optional[float],
    strom_kuehlen_kwh: Optional[float],
    strompreis_cent: float,
    parameter: Optional[dict],
    gaspreis_cent: Optional[float],
    null_ist_kein_betrieb: bool = False,
) -> Optional[WPErsparnisErgebnis]:
    """Die Ersparnis-Zeile EINES Geräts in EINEM Monat — oder ``None``, wenn es keine Zeile gibt.

    Eine Zeile entsteht nur bei **Wärme > 0 und Strom > 0** (die Bedingung der T-Konto-Zeile seit N-391): ein Monat
    ohne Wärme hat keine Bezugsgröße, ein Monat ohne Strom keinen Betrieb. Parameter des **Geräts**, Strompreis und
    Gaspreis **des Monats** (P8). ``strom_kuehlen_kwh`` ist die Teilmenge des Stroms im Kühlbetrieb (E-B).

    ⭐ **HA-Bauform E4d (Bauplan §8a, Rest N-585): kein Betrieb ist eine Ersparnis von 0 €.** Sind Strom UND Wärme
    GEMESSEN 0 (beide nicht ``None``) und kann der Aufrufer „gemessen 0" von „nicht erfasst" unterscheiden
    (``null_ist_kein_betrieb``), entsteht die Zeile mit 0 € — die Ergebnis-Leiter führt sie dann nicht als „fehlt".
    ⭐ **N-670 (Fachentscheid Master Wärme/Klima, 11.10.2026): Standby ist eine Zeile mit 0 €.** Strom GEMESSEN > 0
    und Wärme GEMESSEN 0 (derselbe Riegel ``null_ist_kein_betrieb``) ⇒ die Zeile entsteht: Strom wie gemessen (die
    Stromkosten ``wp_kosten_euro`` sind echt), Wärme 0, Ersparnis 0 €, Etikett {@link WP_ETIKETT_STANDBY}. Ohne Wärme
    gibt es keinen Vergleichsgegenstand (``bewertbar=False``) — der Strom wird deshalb in KEINER Sicht gegen die
    Alternative belastet (HA-Export und Jahresformel folgen dieser Zeile: ``alternativkosten.py``,
    ``investition_sensoren.py``). Bis hierher entstand keine Zeile; HA-Export und Aussichten zogen den Strom des
    Monats von der Ersparnis ab (gemessen 20 kWh × 30 ct: 19 statt 25 €).
    ⚠ Strom 0 bei Wärme > 0 bleibt ohne Zeile (Entscheid H-2).
    """
    if (null_ist_kein_betrieb and waerme_kwh is not None and strom_kwh is not None
            and float(waerme_kwh) == 0.0 and float(strom_kwh) == 0.0):
        return berechne_wp_ersparnis(
            wp_waerme_kwh=0.0, wp_strom_kwh=0.0, wp_strompreis_cent=strompreis_cent,
            wp_parameter=parameter, monats_gaspreis_cent=gaspreis_cent, strom_kuehlen_kwh=0.0,
        )
    if (null_ist_kein_betrieb and waerme_kwh is not None and strom_kwh is not None
            and float(waerme_kwh) == 0.0 and float(strom_kwh) > 0.0):
        return replace(
            berechne_wp_ersparnis(
                wp_waerme_kwh=0.0, wp_strom_kwh=float(strom_kwh), wp_strompreis_cent=strompreis_cent,
                wp_parameter=parameter, monats_gaspreis_cent=gaspreis_cent,
                strom_kuehlen_kwh=strom_kuehlen_kwh or 0.0,
            ),
            etikett=WP_ETIKETT_STANDBY,
        )
    if waerme_kwh is None or strom_kwh is None or waerme_kwh <= 0 or strom_kwh <= 0:
        return None
    return berechne_wp_ersparnis(
        wp_waerme_kwh=waerme_kwh,
        wp_strom_kwh=strom_kwh,
        wp_strompreis_cent=strompreis_cent,
        wp_parameter=parameter,
        monats_gaspreis_cent=gaspreis_cent,
        strom_kuehlen_kwh=strom_kuehlen_kwh or 0.0,
    )


def wp_ersparnis_monat(fakt, inv_by_id: dict) -> Optional[float]:
    """Σ der Gerätezeilen EINES Monats aus den Monats-Fakten (ADR-002/P10) — je Zeile auf 2 Stellen gerundet.

    Mengen aus ``fakt.wp.je_geraet``, Preis ``fakt.tarif.wp_preis_cent`` am Stichtag des Monats (ADR-002/P8): mit
    **eigenem** Wärmepumpen-Tarif dessen Kaskade (WP-Tarif, mit Zeitfenstern); **ohne** ihn hängt die Wärmepumpe am
    Hauszähler und trägt dessen Preis mit der ganzen Kaskade — abgerechneter Monats-Ø → gemessener Ø → Zeitfenster →
    Stammpreis (N-663, ``monats_fakten/tarif.py``). Gaspreis ``fakt.tarif.gaspreis_cent_kwh``. ``inv_by_id`` liefert
    die Parameter je Gerät.

    Returns:
        Die Summe, oder ``None``, wenn der Monat keine einzige Zeile trägt (z. B. Standby-Monat: Strom ohne Wärme).

    ⚑ N-670: Die Fakten tragen keine Messmarke je Gerät (``WpGeraetFakten`` sind drei Mengen) und können „Wärme
    gemessen 0" nicht von „nicht erfasst" trennen — der Standby-Monat liefert hier deshalb ``None`` statt der
    0-€-Zeile. Beide Aufrufer (Übersicht, Komponenten-Zeitreihe) summieren ``or 0.0``: dieselbe Zahl wie die Zeile.
    """
    summe: Optional[float] = None
    for inv_id, g in sorted(fakt.wp.je_geraet.items()):
        inv = inv_by_id.get(inv_id)
        if inv is None:
            continue
        zeile = wp_ersparnis_zeile(
            waerme_kwh=g.waerme_kwh,
            strom_kwh=g.strom_kwh,
            strom_kuehlen_kwh=g.strom_kuehlen_kwh,
            strompreis_cent=fakt.tarif.wp_preis_cent,
            parameter=inv.parameter,
            gaspreis_cent=fakt.tarif.gaspreis_cent_kwh,
        )
        if zeile is not None:
            summe = (summe or 0.0) + round(zeile.ersparnis_euro, 2)
    return None if summe is None else round(summe, 2)


def wp_ersparnis_monat_mit_luecke(fakt, inv_by_id: dict) -> tuple[Optional[float], bool]:
    """Etappe 1 Lauf 11 (Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 6): die Ersparnis EINES Monats und ob ihr
    eine Wärmepumpe fehlt — für die Summen der Übersicht und die Komponenten-Zeitreihe.

    Eine im Monat aktive Wärmepumpe ohne Gerätezeile in den Monats-Fakten (``fakt.wp.je_geraet``: die Quelle führt für
    sie im Monat nichts) hat keinen Wert. Fehlt er allen aktiven Wärmepumpen des Monats, ist der Monat ohne Wert
    (``None``, nicht 0); sonst gilt :func:`wp_ersparnis_monat` über die Geräte mit Zeile, und der Monat zählt als
    unvollständig. Ein Gerät **mit** Zeile, aber ohne Ersparnis-Zeile (Standby, Strom 0 bei Wärme 0 — N-670, E4d)
    bleibt eine 0 wie bisher. Ohne aktive Wärmepumpe: 0 wie bisher.

    Returns:
        ``(wert, fehlt)`` — ``fehlt`` ist True, wenn mindestens einer aktiven Wärmepumpe die Zeile fehlt.
    """
    aktive = [i.id for i in inv_by_id.values()
              if i.typ == "waermepumpe" and i.ist_aktiv_im_monat(fakt.jahr, fakt.monat)]
    ohne_zeile = [inv_id for inv_id in aktive if inv_id not in fakt.wp.je_geraet]
    if aktive and len(ohne_zeile) == len(aktive):
        return None, True
    return wp_ersparnis_monat(fakt, inv_by_id) or 0.0, bool(ohne_zeile)
