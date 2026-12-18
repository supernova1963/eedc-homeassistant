"""E-Auto/Wallbox-Wirtschaftlichkeit — Single Source of Truth.

Anlass: Drift-Audit Domäne A2 (`docs/archive/INVENTUR-DRIFT-AUDIT.md`).
Cockpit/Monatsbericht hatten 7 L/100km und 1,80 €/L hartcodiert, ignorierten
User-gepflegte Werte — User sahen 7-9% falsche Ersparnis vs. Aussichten/PDF.

Vorher: vier Code-Pfade, zwei verschiedene Defaults (7 vs. 7,5 L; 1,80 vs.
1,65 €/L). Nachher: ein Helper mit kanonischen Defaults aus
`PARAM_E_AUTO_DEFAULTS`.

Formel:
    benzin_kosten  = (km / 100) × verbrauch_l_100km × benzinpreis_euro
    strom_kosten   = ladung_netz_kwh × wallbox_strompreis_cent / 100
                   + ladung_pv_kwh × pv_strompreis_cent / 100          (N-672)
                   + ladung_extern_euro
    ersparnis      = benzin_kosten - strom_kosten

Plug-in-Hybrid (E-16, 15.12.2026): eedc schätzt keinen Fahranteil und keinen Kraftstoff-Posten mehr. Seine
km sind «elektrisch gefahrene km» und rechnen wie die eines Elektroautos; sind sie in einem Monat nicht erfasst
(`investition_parameter.km_des_monats` ⇒ ``None``), ruft der Aufrufer diese Rechnung für das Auto nicht.

Verbrauch: aus `params.vergleich_verbrauch_l_100km`, Default 7,5 L/100km.
Benzinpreis: monatlicher Override (Monatsdaten.kraftstoffpreis_euro) >
             params.benzinpreis_euro > Default 1,65 €/L.
Strompreis: **der zum jeweiligen Monat gültige** separate Wallbox-Tarif >
            allgemeiner Tarif (ADR-002/P8, seit 2026-08-08 über
            `aufgeloester_strompreis_cent`). Vorher war die Preisachse die
            letzte, die noch vier verschiedene Formen hatte, während die
            Benzinachse längst monatsgenau war — F-18/N-181.
PV-Ladung:  ⭐ **N-672 (11.10.2026): eine kWh ist einmal Geld.** Die PV-Ladung
            trägt den Preis, zu dem die Eigenverbrauchs-Ersparnis derselben
            Sicht sie gutschreibt (``pv_strompreis_cent``, je Monat über
            ``monats_ev_preis_lookup``). Bis dahin war sie hier „kostenlos" —
            und stand damit zweimal als Geld da: einmal im Eigenverbrauch der
            Anlage, einmal als nicht bezahlte Ladung. Regel und Begründung:
            `core/berechnungen/heimladung_kosten.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping, Optional

from backend.core.berechnungen.heimladung_kosten import heimladung_stromkosten_euro
from backend.core.field_definitions import (
    get_eauto_ladung_kwh,
    get_emob_pv_netz_kwh,
)
from backend.core.field_definitions.reader import hat_pv_aufteilung
from backend.utils.investition_value import param_zahl
from backend.core.investition_parameter import (
    FAHRZEUGART_PLUG_IN_HYBRID,
    KM_BESTAETIGT_OFFEN,
    PARAM_E_AUTO,
    PARAM_E_AUTO_DEFAULTS,
    km_der_verteilung,
)
from backend.core.wirtschaftlichkeit_defaults import (
    BENZIN_PREIS_DEFAULT_EURO_L,
    BENZIN_VERBRAUCH_DEFAULT_L_100KM,
)


@dataclass
class EAutoErsparnisErgebnis:
    """Ergebnis der E-Auto-Ersparnis-Berechnung vs. Verbrenner.

    Die Felder des Plug-in-Hybrids (#331: Kraftstoff-Posten, km elektrisch/Verbrenner, Quelle des Anteils) sind mit
    E-16 (15.12.2026) entfallen — eedc schätzt beim Hybrid nichts.
    """
    ersparnis_euro: float
    benzin_kosten_euro: float
    strom_kosten_euro: float
    # Diagnostik: welche Werte wurden tatsächlich verwendet?
    verwendeter_verbrauch_l_100km: float
    verwendeter_benzinpreis_euro: float
    #: F-18/ADR-002/P8: der tatsächlich angewendete Netzbezugspreis in ct/kWh —
    #: bei einer Periode mit Tarifwechsel der mengengewichtete Ø, sonst der
    #: übergebene Skalar. Diagnostik-Feld: es macht die Preisachse in Tests und
    #: in der `berechnung`-Zeile des HA-Exports **sichtbar**, statt sie im
    #: Ergebnis verschwinden zu lassen (genau daran driftete sie unbemerkt).
    verwendeter_strompreis_cent: float = 0.0
    #: ⭐ N-672: der Anteil der Stromkosten, den die **PV-Ladung** trägt (€) — Teil
    #: von ``strom_kosten_euro``, kein eigener Posten. Diagnostik wie das Feld darüber.
    pv_ladung_kosten_euro: float = 0.0
    #: N-672: der Preis, mit dem die PV-Ladung belastet wurde (ct/kWh) — der Preis der
    #: Eigenverbrauchs-Ersparnis derselben Sicht, über die Periode PV-gewichtet.
    verwendeter_pv_strompreis_cent: float = 0.0


def _vergleich_verbrauch(eauto_parameter: Optional[dict]) -> float:
    """Liest Benzin-Vergleichsverbrauch aus params, sonst kanon. Default 7,5."""
    if eauto_parameter is None:
        return BENZIN_VERBRAUCH_DEFAULT_L_100KM
    return eauto_parameter.get(
        PARAM_E_AUTO["VERGLEICH_VERBRAUCH_L_100KM"],
        PARAM_E_AUTO_DEFAULTS["vergleich_verbrauch_l_100km"],
    ) or BENZIN_VERBRAUCH_DEFAULT_L_100KM


def eigener_verbrauch_l_100km(eauto_parameter: Optional[dict]) -> Optional[float]:
    """Der REAL getankte Verbrauch — ``None``, wenn nicht gepflegt.

    Seit E-16 (15.12.2026) rechnet keine Zahl mehr damit; einziger Leser ist ``fahrzeugart_aus_altbestand`` (Start-Umstellung
    und Schreib-Route): ein gepflegter Wert erkennt einen bestehenden Plug-in-Hybrid.

    ⚠ **Hier gibt es bewusst keinen Default** (Entscheidung 3 des Konzepts): das
    gesetzte Feld *ist* die Aussage „dieses Fahrzeug hat einen Verbrenner". Ein
    Fallback-Wert würde aus jedem Bestands-BEV einen Hybrid machen und Zahlen
    bei Anwendern bewegen, die von #331 gar nicht betroffen sind.

    Nicht zu verwechseln mit ``_vergleich_verbrauch`` — das ist der *fiktive*
    Vergleichs-Benziner mit sieben Produktions-Lesern.
    """
    if not eauto_parameter:
        return None
    wert = eauto_parameter.get(PARAM_E_AUTO["EIGENER_VERBRAUCH_L_100KM"])
    try:
        wert = float(wert) if wert is not None else None
    except (TypeError, ValueError):
        return None
    return wert if wert and wert > 0 else None


def fahrzeugart_aus_altbestand(eauto_parameter: Optional[dict]) -> Optional[dict]:
    """Die Umstellung eines bestehenden Plug-in-Hybrids (E-16/E-19 Satz 4) — für ein Parameter-Dict, ``None`` ohne Änderung.

    Ein E-Auto mit gepflegtem «Eigener Verbrauch (L/100 km)» (``eigener_verbrauch_l_100km``) und **ohne** Schlüssel
    ``fahrzeugart`` bekommt ``fahrzeugart = "plug_in_hybrid"`` und ``km_bestaetigt_ab = "offen"``: seine bisherigen
    Kilometer stammen vom Gesamt-Kilometerstand und zählen erst nach «Kilometer bestätigen». Die eine Regel für die
    Start-Umstellung (``database._migrate_eauto_fahrzeugart_backfill``) und die Wege, auf denen ein E-Auto von außen
    hereinkommt (POST/PUT ``/investitionen``, Nachbesserung 2b N5). Steht ``fahrzeugart`` schon, bleibt alles. Eine Kopie —
    nichts wird gelöscht, der gepflegte Verbrauch bleibt."""
    if not isinstance(eauto_parameter, dict) or PARAM_E_AUTO["FAHRZEUGART"] in eauto_parameter:
        return None
    if eigener_verbrauch_l_100km(eauto_parameter) is None:
        return None
    neu = dict(eauto_parameter)
    neu[PARAM_E_AUTO["FAHRZEUGART"]] = FAHRZEUGART_PLUG_IN_HYBRID
    neu[PARAM_E_AUTO["KM_BESTAETIGT_AB"]] = KM_BESTAETIGT_OFFEN
    return neu


def _benzinpreis_default(eauto_parameter: Optional[dict]) -> float:
    """Liest Benzinpreis-Default aus params, sonst kanon. 1,65 €/L."""
    if eauto_parameter is None:
        return BENZIN_PREIS_DEFAULT_EURO_L
    return eauto_parameter.get(
        PARAM_E_AUTO["BENZINPREIS_EURO"],
        PARAM_E_AUTO_DEFAULTS["benzinpreis_euro"],
    ) or BENZIN_PREIS_DEFAULT_EURO_L


@dataclass
class BenzinpreisAufloesung:
    """Aufgelöster Benzinpreis für eine Berechnung + Quelle für Diagnostik."""
    preis_euro: float
    quelle: str  # "slider" | "parameter" | "monatsdaten" | "default"


def km_gewichtete_eauto_params(
    *,
    eauto_params_und_km: Iterable[tuple[Optional[dict], float]],
) -> tuple[float, float]:
    """km-gewichtetes Mittel von `vergleich_verbrauch_l_100km` und
    `benzinpreis_euro` über mehrere E-Autos.

    Bei Anlagen mit nur einem E-Auto = dessen Wert (kein Verhaltens-
    Unterschied). Bei mehreren E-Autos mit unterschiedlichen Parametern
    gewichtet nach gefahrenen km. Ersetzt das verbreitete `for ea: …` mit
    last-write-wins-Variable, das bei zwei E-Autos den letzten gewann.

    Args:
        eauto_params_und_km: Iterable von `(inv.parameter, km_im_zeitraum)`.
            E-Autos mit `km <= 0` werden ignoriert. Bei leerer Eingabe oder
            ausschließlich km-0-Einträgen liefert der Helper die kanonischen
            Defaults zurück.

    Returns:
        `(vergleich_l_100km, benzinpreis_default_euro)` — beide km-gewichtet.
    """
    eintraege = [
        (km, params or {})
        for params, km in eauto_params_und_km
        if km is not None and km > 0
    ]
    if not eintraege:
        return (
            float(PARAM_E_AUTO_DEFAULTS["vergleich_verbrauch_l_100km"]),
            float(PARAM_E_AUTO_DEFAULTS["benzinpreis_euro"]),
        )
    km_sum = sum(km for km, _ in eintraege)
    vergleich = sum(
        km * (
            p.get(PARAM_E_AUTO["VERGLEICH_VERBRAUCH_L_100KM"])
            or PARAM_E_AUTO_DEFAULTS["vergleich_verbrauch_l_100km"]
        )
        for km, p in eintraege
    ) / km_sum
    benzinpreis = sum(
        km * (
            p.get(PARAM_E_AUTO["BENZINPREIS_EURO"])
            or PARAM_E_AUTO_DEFAULTS["benzinpreis_euro"]
        )
        for km, p in eintraege
    ) / km_sum
    return float(vergleich), float(benzinpreis)


def resolve_eauto_benzinpreis(
    *,
    query_override: Optional[float],
    eauto_parameter: Optional[dict],
    letzter_monats_benzinpreis: Optional[float],
) -> BenzinpreisAufloesung:
    """Auflösungs-Kette für annuelle E-Auto-ROI-Berechnung (`get_roi_dashboard`).

    Anders als die periodische Ersparnis (`berechne_eauto_ersparnis_periode`)
    rechnet ROI mit Jahresfahrleistung × einmaligem Preis. Reihenfolge:

    1. **Query-Override** (ROI-Slider): bewusste User-Eingabe, gilt für alle E-Autos.
    2. **`inv.parameter['benzinpreis_euro']`**: per-Investition gepflegter Wert.
    3. **Letzter `Monatsdaten.kraftstoffpreis_euro`** (EU Weekly Oil Bulletin):
       aktueller Marktpreis aus der Realität.
    4. `PARAM_E_AUTO_DEFAULTS['benzinpreis_euro']` (1,65 €) als letzter Fallback.

    Vorher las `get_roi_dashboard` nur den Query-Param (Default 1,85 €) und
    ignorierte die per-Investition gespeicherten Werte — gleiche Bug-Klasse
    wie der v3.25.0-Fix für `jahresfahrleistung_km` etc., aber für
    `benzinpreis_euro` damals vergessen.
    """
    if query_override is not None:
        return BenzinpreisAufloesung(float(query_override), "slider")
    if eauto_parameter is not None:
        # N-571: param_zahl — `float("")` eines geleerten Felds beendete sonst
        # die ROI-Route mit ValueError/500. Nicht gepflegt ⇒ nächste Stufe
        # der Kaskade (Monatsdaten-Preis, dann Default).
        param_preis = param_zahl(eauto_parameter, PARAM_E_AUTO["BENZINPREIS_EURO"])
        if param_preis is not None:
            return BenzinpreisAufloesung(float(param_preis), "parameter")
    if letzter_monats_benzinpreis is not None:
        return BenzinpreisAufloesung(float(letzter_monats_benzinpreis), "monatsdaten")
    return BenzinpreisAufloesung(
        float(PARAM_E_AUTO_DEFAULTS["benzinpreis_euro"]), "default",
    )


def letzter_kraftstoffpreis_aus_lookup(
    lookup: dict[tuple[int, int], Optional[float]],
) -> Optional[float]:
    """Letzter nicht-leerer `kraftstoffpreis_euro` aus dem Monatsdaten-Lookup.

    Iteriert in absteigender Reihenfolge (jüngster Monat zuerst) und liefert
    den ersten nicht-None Preis. Wird als Hinweis-Wert (Slider-Placeholder)
    und als Stufe 3 der `resolve_eauto_benzinpreis`-Kette genutzt.
    """
    if not lookup:
        return None
    for (_, _), preis in sorted(lookup.items(), reverse=True):
        if preis is not None:
            return float(preis)
    return None


def berechne_eauto_ersparnis(
    *,
    km_gefahren: float,
    ladung_netz_kwh: float,
    ladung_pv_kwh: float,
    pv_strompreis_cent: float,
    ladung_extern_euro: float,
    wallbox_strompreis_cent: float,
    eauto_parameter: Optional[dict] = None,
    monats_benzinpreis_euro: Optional[float] = None,
) -> EAutoErsparnisErgebnis:
    """Berechnet E-Auto-Ersparnis vs. Verbrenner.

    Args:
        km_gefahren: Kilometer im Zeitraum
        ladung_netz_kwh: Heim-Netzladung in kWh
        ladung_pv_kwh: Heim-PV-Ladung in kWh. ⭐ **N-672: Pflicht ohne
            Vorgabewert** — bis 11.10.2026 hieß es hier „PV-Ladung ist kostenlos
            und wird ignoriert", und jede Sicht zählte sie damit zweimal (im
            Eigenverbrauch der Anlage und als kostenlose Ladung).
        pv_strompreis_cent: Preis, zu dem die Eigenverbrauchs-Ersparnis derselben
            Sicht diese kWh gutschreibt (ct/kWh) — belastet = gutgeschrieben.
        ladung_extern_euro: tatsächliche Kosten externer Ladevorgänge in €
        wallbox_strompreis_cent: Strompreis für Heim-Netzladung in ct/kWh
            (separater Wallbox-Tarif oder allgemeiner Tarif als Fallback)
        eauto_parameter: `Investition.parameter`-Dict für das E-Auto.
            Wird genutzt für Vergleichsverbrauch und Default-Benzinpreis.
        monats_benzinpreis_euro: Optionaler monatlicher Benzinpreis-Override
            aus `Monatsdaten.kraftstoffpreis_euro`. Hat Vorrang vor Param-Default.

    Returns:
        EAutoErsparnisErgebnis mit Ersparnis, Komponenten und Diagnostik.
    """
    if km_gefahren <= 0:
        # ⭐ N-555 Stufe 2 (Konzept Regel 2, E6): ohne km gibt es keinen vermiedenen
        # Verbrenner — die Stromrechnung eines Autos, das geladen hat, bleibt aber
        # stehen. Bis 26.09.2026 stand hier „alles 0"; ein Auto mit Zahl je Auto, das im
        # Monat nicht gefahren ist, verlor so still seine Stromkosten (dasselbe
        # `km > 0`-Tor wie in Übersicht und T-Konto). Ohne Ladung bleibt es bei 0.
        pv_kosten_0 = heimladung_stromkosten_euro(
            netz_kwh=0.0, netz_preis_cent=0.0,
            pv_kwh=ladung_pv_kwh, pv_preis_cent=pv_strompreis_cent,
        )
        strom_kosten_0 = heimladung_stromkosten_euro(
            netz_kwh=ladung_netz_kwh, netz_preis_cent=wallbox_strompreis_cent,
            pv_kwh=ladung_pv_kwh, pv_preis_cent=pv_strompreis_cent,
        ) + ladung_extern_euro
        return EAutoErsparnisErgebnis(
            -strom_kosten_0, 0.0, strom_kosten_0,
            # wie die Periode-Variante: der gepflegte Vergleichsverbrauch, nicht der
            # Default (F4 der Nachmessung; bewegt keine Zahl, nur die Diagnostik).
            _vergleich_verbrauch(eauto_parameter),
            BENZIN_PREIS_DEFAULT_EURO_L,
            pv_ladung_kosten_euro=pv_kosten_0,
            verwendeter_pv_strompreis_cent=pv_strompreis_cent,
        )

    verbrauch_l_100km = _vergleich_verbrauch(eauto_parameter)

    if monats_benzinpreis_euro is not None:
        benzinpreis_euro = monats_benzinpreis_euro
    else:
        benzinpreis_euro = _benzinpreis_default(eauto_parameter)

    benzin_kosten = (km_gefahren / 100) * verbrauch_l_100km * benzinpreis_euro
    # ⭐ N-672: Netz zum Wallbox-Preis, PV zum Preis der Eigenverbrauchs-Ersparnis.
    pv_kosten = heimladung_stromkosten_euro(
        netz_kwh=0.0, netz_preis_cent=0.0,
        pv_kwh=ladung_pv_kwh, pv_preis_cent=pv_strompreis_cent,
    )
    strom_kosten = heimladung_stromkosten_euro(
        netz_kwh=ladung_netz_kwh, netz_preis_cent=wallbox_strompreis_cent,
        pv_kwh=ladung_pv_kwh, pv_preis_cent=pv_strompreis_cent,
    ) + ladung_extern_euro

    ersparnis = benzin_kosten - strom_kosten

    return EAutoErsparnisErgebnis(
        ersparnis_euro=ersparnis,
        benzin_kosten_euro=benzin_kosten,
        strom_kosten_euro=strom_kosten,
        verwendeter_verbrauch_l_100km=verbrauch_l_100km,
        verwendeter_benzinpreis_euro=benzinpreis_euro,
        verwendeter_strompreis_cent=wallbox_strompreis_cent,
        pv_ladung_kosten_euro=pv_kosten,
        verwendeter_pv_strompreis_cent=pv_strompreis_cent,
    )


def aufgeloester_strompreis_cent(
    *,
    wallbox_strompreis_cent: float,
    monats_strompreis_lookup: Optional[dict[tuple[int, int], Optional[float]]] = None,
    gewichte: Optional[Iterable[tuple[int, int, float]]] = None,
) -> float:
    """Der über eine Periode **mengengewichtete** Netzbezugspreis in ct/kWh.

    ADR-002/P8 für die E-Mob-Fläche. Vor 2026-08-08 lösten vier Sichten diese
    eine Größe auf vier verschiedene Arten auf (F-18 · N-181):

    ==============================  ====================================
    Cockpit → Jahr, HA-Export (2×)  der **heute** gültige Tarif
    Komponenten-Hub                 mengengewichteter Monats-Ø
    Aussichten                      echter Monatspreis inkl. Flex-Ø
    ==============================  ====================================

    Der heutige Tarif ist schlicht falsch — eine Preiserhöhung bewertete die
    ganze Historie rückwirkend neu. Die anderen beiden sind **beide** richtig,
    aber verschieden genau, und genau daran driften die Sichten.

    ⚠ **Warum hier gemittelt und nicht monatsweise multipliziert wird:** im
    Wallbox-Pool-Fall (#262, evcc) ersetzt ``attribute_emob_pool_by_km`` die
    Monatswerte durch EINEN nach km verteilten Gesamtwert — eine
    Monatsaufteilung der Netzladung **existiert dort nicht**. Ein reiner
    Monatspreis-Lookup hätte in diesem Fall nichts zu multiplizieren. Deshalb
    nimmt diese Funktion die Gewichte, die der Aufrufer tatsächlich hat
    (Netzladung je Monat, sonst km je Monat), und liefert **einen** Preis
    zurück, den der Aufrufer auf seinen Gesamtwert anwendet.

    Für eine Anlage **ohne** Tarifwechsel ist das Ergebnis identisch zum
    bisherigen Wert — die Umstellung bewegt dort keine Zahl.

    Args:
        wallbox_strompreis_cent: Fallback (ct/kWh), wenn keine Gewichte oder
            kein Lookup vorliegen. Bleibt der einzige Wert, wenn der Aufrufer
            keine Monatsauflösung anbieten kann.
        monats_strompreis_lookup: ``{(jahr, monat): preis_cent_oder_None}`` —
            der **zum Monat gültige** Tarif, idealerweise bereits inklusive
            Flex-Ø (`resolve_netzbezug_preis_cent`). Einträge mit ``None``
            fallen auf ``wallbox_strompreis_cent`` zurück.
        gewichte: ``(jahr, monat, menge)`` — Netzladung je Monat, wo sie
            existiert; sonst km je Monat (derselbe Schlüssel, nach dem der
            Pool attribuiert). Nicht-positive Mengen werden übersprungen.

    Returns:
        ct/kWh. Ohne Lookup oder ohne positive Gewichte exakt
        ``wallbox_strompreis_cent``.
    """
    if not monats_strompreis_lookup or gewichte is None:
        return wallbox_strompreis_cent

    summe_gewicht = 0.0
    summe_gewichteter_preis = 0.0
    for jahr, monat, menge in gewichte:
        if menge is None or menge <= 0:
            continue
        preis = monats_strompreis_lookup.get((jahr, monat))
        if preis is None:
            preis = wallbox_strompreis_cent
        summe_gewicht += menge
        summe_gewichteter_preis += menge * preis

    if summe_gewicht <= 0:
        return wallbox_strompreis_cent
    return summe_gewichteter_preis / summe_gewicht


def berechne_eauto_ersparnis_periode(
    *,
    km_pro_monat: Iterable[tuple[int, int, float]],
    ladung_netz_kwh_gesamt: float,
    ladung_pv_kwh_gesamt: float,
    pv_strompreis_cent: float,
    ladung_extern_euro_gesamt: float,
    wallbox_strompreis_cent: float,
    eauto_parameter: Optional[dict] = None,
    monats_benzinpreis_lookup: Optional[dict[tuple[int, int], Optional[float]]] = None,
    monats_strompreis_lookup: Optional[dict[tuple[int, int], Optional[float]]] = None,
    netz_pro_monat: Optional[Iterable[tuple[int, int, float]]] = None,
    monats_ev_preis_lookup: Optional[dict[tuple[int, int], Optional[float]]] = None,
    pv_pro_monat: Optional[Iterable[tuple[int, int, float]]] = None,
) -> EAutoErsparnisErgebnis:
    """E-Auto-Ersparnis über eine Periode mit per-Monat-korrektem Benzinpreis.

    Drift-Fix #260 (NongJoWo): das E-Auto-Dashboard summierte zuvor `km`
    über die ganze Periode und rief `berechne_eauto_ersparnis` einmal mit
    einem festen Default-Benzinpreis (1,65 €/L) auf. Die Cockpit-Übersicht
    las hingegen pro Monat den dynamischen Preis aus
    `Monatsdaten.kraftstoffpreis_euro` (EU Weekly Oil Bulletin, seit v3.17.0).
    Ergebnis: zwei Sichten, zwei Ersparniszahlen, keine erkennbare Ursache.

    Korrektur: `benzin_kosten = Σ (km_monat × verbrauch × preis_monat)` mit
    Fallback-Kette pro Monat: Lookup → params.benzinpreis_euro → Default 1,65.

    `ladung_netz_kwh_gesamt` und `ladung_extern_euro_gesamt` bleiben Gesamt-
    Werte — der Wallbox-Pool-Anteil aus `attribute_emob_pool_by_km` wird
    ebenfalls auf Gesamtbasis verteilt und nicht pro Monat.

    Args:
        km_pro_monat: Iterable von `(jahr, monat, km)`-Tupeln für die Periode.
        ladung_netz_kwh_gesamt: Heim-Netzladung gesamt in kWh.
        ladung_pv_kwh_gesamt: Heim-PV-Ladung gesamt in kWh. ⭐ **N-672: Pflicht ohne
            Vorgabewert** — die PV-Ladung ist nicht kostenlos, sie steckt schon im
            Eigenverbrauch der Anlage (eine kWh ist einmal Geld).
        pv_strompreis_cent: Rückfallpreis der PV-Ladung (ct/kWh) — der Preis, mit dem
            die Eigenverbrauchs-Ersparnis derselben Sicht bewertet, wenn
            ``monats_ev_preis_lookup`` einen Monat nicht kennt.
        monats_ev_preis_lookup: ``{(jahr, monat): ev_preis_cent}`` — der Preis der
            Eigenverbrauchs-Ersparnis DES MONATS (gepflegt · gemessen · Zeitfenster ·
            Stamm, `services/finanz_zeilen.ev_preis_je_monat`). Gemittelt wird mit
            ``pv_pro_monat`` (sonst ``km_pro_monat``) — dieselbe Bauform wie der
            Netzpreis, und für die PV-Gewichte exakt Σ PV_m × Preis_m.
        pv_pro_monat: ``(jahr, monat, pv_kwh)`` — die Gewichte der PV-Preis-Mittelung.
        ladung_extern_euro_gesamt: tatsächliche Kosten externer Ladung in € (gesamt).
        wallbox_strompreis_cent: Strompreis Heim-Netzladung in ct/kWh.
        eauto_parameter: `Investition.parameter` für Vergleichsverbrauch + Default-Benzinpreis.
        monats_benzinpreis_lookup: `{(jahr, monat): kraftstoffpreis_euro_oder_None}`
            aus `Anlage.monatsdaten`. Einträge mit `None` werden wie fehlende
            Monate behandelt (Fallback greift).
        monats_strompreis_lookup: ``{(jahr, monat): netzbezugspreis_cent}`` — der
            **zum Monat gültige** Tarif (ADR-002/P8), idealerweise inklusive
            Flex-Ø. Ohne ihn bleibt es bei ``wallbox_strompreis_cent``, und die
            Funktion rechnet exakt wie vor 2026-08-08.
        netz_pro_monat: ``(jahr, monat, netz_kwh)`` — die Gewichte für die
            Preis-Mittelung. ⚠ Im Wallbox-Pool-Fall existiert diese Aufteilung
            **nicht**; dann übergibt der Aufrufer ``km_pro_monat`` (derselbe
            Schlüssel, nach dem attribuiert wird). Fehlt beides, greift
            ``km_pro_monat`` automatisch.

    Returns:
        EAutoErsparnisErgebnis. `verwendeter_benzinpreis_euro` ist der
        km-gewichtete Durchschnitt der tatsächlich angewendeten Preise.
    """
    verbrauch_l_100km = _vergleich_verbrauch(eauto_parameter)
    fallback_preis = _benzinpreis_default(eauto_parameter)
    lookup = monats_benzinpreis_lookup or {}

    # `km_pro_monat` wird zweimal gebraucht (Benzin-Schleife + ggf. als
    # Preis-Gewicht) — ein Iterator wäre nach dem ersten Durchlauf leer.
    km_liste = list(km_pro_monat)

    # ADR-002/P8: der Strompreis der Periode, mengengewichtet über die Monate,
    # in denen tatsächlich geladen wurde. Ohne Lookup exakt der übergebene
    # Skalar — Bestandsaufrufer bewegen keine Zahl.
    strompreis_cent = aufgeloester_strompreis_cent(
        wallbox_strompreis_cent=wallbox_strompreis_cent,
        monats_strompreis_lookup=monats_strompreis_lookup,
        gewichte=netz_pro_monat if netz_pro_monat is not None else km_liste,
    )
    # ⭐ N-672: der Preis der PV-Ladung ist der der Eigenverbrauchs-Ersparnis DES MONATS,
    # PV-gewichtet über die Periode — dieselbe Mittelung wie beim Netzpreis.
    pv_preis_cent = aufgeloester_strompreis_cent(
        wallbox_strompreis_cent=pv_strompreis_cent,
        monats_strompreis_lookup=monats_ev_preis_lookup,
        gewichte=pv_pro_monat if pv_pro_monat is not None else km_liste,
    )
    pv_kosten = heimladung_stromkosten_euro(
        netz_kwh=0.0, netz_preis_cent=0.0,
        pv_kwh=ladung_pv_kwh_gesamt, pv_preis_cent=pv_preis_cent,
    )

    gesamt_km = 0.0
    gesamt_benzin = 0.0
    summe_gewichteter_preis = 0.0

    for jahr, monat, km in km_liste:
        if km is None or km <= 0:
            continue
        preis = lookup.get((jahr, monat))
        if preis is None:
            preis = fallback_preis
        gesamt_km += km
        gesamt_benzin += (km / 100) * verbrauch_l_100km * preis
        summe_gewichteter_preis += km * preis

    if gesamt_km <= 0:
        # ⭐ N-555 Stufe 2 (Konzept Regel 2, E6): kein vermiedener Verbrenner, aber die
        # Stromrechnung bleibt — s. `berechne_eauto_ersparnis`. Bis 26.09.2026 „alles 0".
        strom_kosten_0 = heimladung_stromkosten_euro(
            netz_kwh=ladung_netz_kwh_gesamt, netz_preis_cent=strompreis_cent,
            pv_kwh=ladung_pv_kwh_gesamt, pv_preis_cent=pv_preis_cent,
        ) + ladung_extern_euro_gesamt
        return EAutoErsparnisErgebnis(
            -strom_kosten_0, 0.0, strom_kosten_0,
            verbrauch_l_100km, fallback_preis,
            verwendeter_strompreis_cent=strompreis_cent,
            pv_ladung_kosten_euro=pv_kosten,
            verwendeter_pv_strompreis_cent=pv_preis_cent,
        )

    strom_kosten = heimladung_stromkosten_euro(
        netz_kwh=ladung_netz_kwh_gesamt, netz_preis_cent=strompreis_cent,
        pv_kwh=ladung_pv_kwh_gesamt, pv_preis_cent=pv_preis_cent,
    ) + ladung_extern_euro_gesamt

    ersparnis = gesamt_benzin - strom_kosten

    return EAutoErsparnisErgebnis(
        ersparnis_euro=ersparnis,
        benzin_kosten_euro=gesamt_benzin,
        strom_kosten_euro=strom_kosten,
        verwendeter_verbrauch_l_100km=verbrauch_l_100km,
        verwendeter_benzinpreis_euro=summe_gewichteter_preis / gesamt_km,
        verwendeter_strompreis_cent=strompreis_cent,
        pv_ladung_kosten_euro=pv_kosten,
        verwendeter_pv_strompreis_cent=pv_preis_cent,
    )


@dataclass
class EmobPoolAttribution:
    """Pool-Aggregat über E-Auto- und Wallbox-IMDs für evcc-artige Setups.

    Wallbox = Loadpoint-Wahrheit (evcc/Portal-Import schreibt hier),
    E-Auto = Vehicle-Wahrheit (km + ggf. eigene Ladedaten).
    `use_wb_pool` ist True, sobald eine Wallbox überhaupt Heimladung trägt
    (Phase-2a-Regel, strukturell statt magnitudenabhängig) — dann fließen die
    Wallbox-Ladedaten anteilig nach km in die E-Auto-Sichten zurück.
    """
    wb_pool_pv: float
    wb_pool_netz: float
    wb_pool_extern_kwh: float
    wb_pool_extern_euro: float
    eauto_total_km: float
    use_wb_pool: bool


@dataclass
class EmobPoolShare:
    """Km-anteilige Verteilung des Wallbox-Pools auf ein einzelnes E-Auto."""
    pv_kwh: float
    netz_kwh: float
    extern_kwh: float
    extern_euro: float


def compute_emob_pool_attribution(
    *,
    eauto_imd_data: Iterable[dict],
    wallbox_imd_data: Iterable[dict],
    eauto_km: Optional[Iterable[float]] = None,
) -> EmobPoolAttribution:
    """Aggregiert das Wallbox-IMD-`verbrauch_daten` zum km-verteilbaren Pool und
    entscheidet **strukturell**, ob dieser Pool die E-Auto-Sichten speist.

    Phase-2a-Regel (Entscheidung 1, Archiv `docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md`): sobald eine
    Wallbox-Investition Heimladung trägt, ist sie die kanonische Quelle
    (`use_wb_pool=True`) — unabhängig davon, wie viel (ggf. verirrte) Heimladung
    auf den E-Auto-IMD steht. Das löst den früheren Magnituden-Vergleich ab, der
    bei Streudaten die falsche Quelle wählte (#262). Gleiche Quellen-Entscheidung
    wie `get_emob_heimladung_canonical`, damit alle Sichten dieselbe Zahl zeigen.

    Aufrufer übergibt bereits gefilterte Iterables (nach `ist_aktiv_im_monat`
    und ggf. `ist_dienstlich`). ``eauto_km`` (E-19 Satz 1): die km der Verteilung je E-Auto
    (``investition_parameter.km_der_verteilung``) für den Nenner; ohne: ``km_gefahren`` der Zeilen.
    """
    wb_pool_pv = 0.0
    wb_pool_netz = 0.0
    wb_pool_extern_kwh = 0.0
    wb_pool_extern_euro = 0.0
    for d in wallbox_imd_data:
        pv, netz = get_emob_pv_netz_kwh(d)
        wb_pool_pv += pv
        wb_pool_netz += netz
        wb_pool_extern_kwh += d.get("ladung_extern_kwh", 0) or 0
        wb_pool_extern_euro += d.get("ladung_extern_euro", 0) or 0

    eauto_total_km = 0.0
    for km in (eauto_km if eauto_km is not None else (d.get("km_gefahren", 0) or 0 for d in eauto_imd_data)):
        eauto_total_km += km

    # Strukturell: Wallbox vorhanden + hat Heimladung → Pool-Quelle (Entsch. 1).
    use_wb_pool = (wb_pool_pv + wb_pool_netz) > 0

    return EmobPoolAttribution(
        wb_pool_pv=wb_pool_pv,
        wb_pool_netz=wb_pool_netz,
        wb_pool_extern_kwh=wb_pool_extern_kwh,
        wb_pool_extern_euro=wb_pool_extern_euro,
        eauto_total_km=eauto_total_km,
        use_wb_pool=use_wb_pool,
    )


_ZERO_SHARE = EmobPoolShare(0.0, 0.0, 0.0, 0.0)


def attribute_emob_pool_by_km(
    attribution: EmobPoolAttribution, eauto_km: float,
) -> EmobPoolShare:
    """Liefert den km-anteiligen Wallbox-Pool-Anteil für ein einzelnes E-Auto.

    Gibt einen geteilten Null-Share zurück, wenn `use_wb_pool` falsch ist oder
    km fehlt — der Aufrufer darf bedenkenlos abrufen ohne vorher zu prüfen.
    """
    if (
        not attribution.use_wb_pool
        or attribution.eauto_total_km <= 0
        or eauto_km <= 0
    ):
        return _ZERO_SHARE
    anteil = eauto_km / attribution.eauto_total_km
    return EmobPoolShare(
        pv_kwh=attribution.wb_pool_pv * anteil,
        netz_kwh=attribution.wb_pool_netz * anteil,
        extern_kwh=attribution.wb_pool_extern_kwh * anteil,
        extern_euro=attribution.wb_pool_extern_euro * anteil,
    )


def build_wb_pool_by_month(
    wallbox_imd: Iterable[tuple[int, int, dict]],
) -> dict[tuple[int, int], EmobPoolShare]:
    """Summiert Wallbox-IMD pro `(jahr, monat)` zu einem PV/Netz/Extern-Topf.

    Gegenstück zu `compute_emob_pool_attribution`, aber monatsweise — für die
    Pro-Monat-Attribution in der E-Auto-Detailtabelle (#262). `netz` über den
    SoT-Helper `get_emob_pv_netz_kwh` (liest `ladung_netz_kwh` oder leitet
    `Total − PV` ab). Aufrufer übergibt bereits aktiv-gefilterte Tripel.
    """
    acc: dict[tuple[int, int], list[float]] = {}
    for jahr, monat, d in wallbox_imd:
        d = d or {}
        pv, netz = get_emob_pv_netz_kwh(d, total_kwh=get_eauto_ladung_kwh(d))
        a = acc.setdefault((jahr, monat), [0.0, 0.0, 0.0, 0.0])
        a[0] += pv
        a[1] += netz
        a[2] += d.get("ladung_extern_kwh", 0) or 0
        a[3] += d.get("ladung_extern_euro", 0) or 0
    return {k: EmobPoolShare(v[0], v[1], v[2], v[3]) for k, v in acc.items()}


def build_eauto_km_by_month(
    eauto_imd: Iterable[tuple[int, int, dict]],
) -> dict[tuple[int, int], float]:
    """Σ gefahrene km ALLER E-Autos pro `(jahr, monat)` — der Nenner für die
    km-anteilige Pool-Verteilung. Aufrufer übergibt aktiv-gefilterte Tripel."""
    acc: dict[tuple[int, int], float] = {}
    for jahr, monat, d in eauto_imd:
        acc[(jahr, monat)] = acc.get((jahr, monat), 0.0) + ((d or {}).get("km_gefahren", 0) or 0)
    return acc


def attribute_month_share(
    wb_pool_month: Optional[EmobPoolShare],
    eauto_km_month: float,
    eauto_km_total_month: float,
) -> EmobPoolShare:
    """km-anteiliger Wallbox-Pool-Anteil eines E-Autos für EINEN Monat.

    Liefert den geteilten Null-Share, wenn kein Wallbox-Topf existiert oder km
    fehlen — der Aufrufer darf bedenkenlos abrufen.
    """
    if not wb_pool_month or eauto_km_total_month <= 0 or eauto_km_month <= 0:
        return _ZERO_SHARE
    f = eauto_km_month / eauto_km_total_month
    return EmobPoolShare(
        pv_kwh=wb_pool_month.pv_kwh * f,
        netz_kwh=wb_pool_month.netz_kwh * f,
        extern_kwh=wb_pool_month.extern_kwh * f,
        extern_euro=wb_pool_month.extern_euro * f,
    )


@dataclass
class EmobPoolCtx:
    """Phase-2a-Pool-Kontext einer Anlage, monatsweise aufgelöst.

    Liegt die E-Mob-Heimladung kanonisch auf der Wallbox (evcc-Setup), sehen
    die E-Auto-Sichten sonst leere IMD → PV-Anteil fehlt, Ersparnis überhöht
    (kein Netzstrom abgezogen). Mit diesem Kontext zieht jede E-Auto-Sicht den
    km-anteiligen Wallbox-Pool.

    ⚠ **Lag bis 2026-08-08 privat in `api/routes/ha_export.py`** — und genau
    deshalb hatte `aussichten/finanzen.py` als einzige der fünf E-Mob-Sichten **gar
    keine** Pool-Attribution (F-17): sie hätte den Nachbau abschreiben müssen.
    Ein Mechanismus, den nur eine Route besitzt, ist für jede andere Sicht
    unsichtbar; die vierte Sicht baut ihn dann nicht nach, sondern gar nicht.
    """
    use_wb_pool: bool
    wb_pool_by_month: dict[tuple[int, int], EmobPoolShare]
    eauto_km_by_month: dict[tuple[int, int], float]
    #: Die Monatszeilen **mit** abgeleitetem PV-Anteil (F-16), nach
    #: ``(inv_id, jahr, monat)``. Sie liegen hier und nicht bei jedem Aufrufer,
    #: weil der Torwächter („ein gepflegter Wert gewinnt") über E-Auto **und**
    #: Wallbox eines Monats zusammen entscheidet — eine per-Investition-Schleife
    #: sieht aber immer nur ein Gerät. Wer dort selbst anreicherte, hielte eine
    #: gepflegte Wallbox-Zeile für nicht vorhanden und schätzte über eine
    #: Messung hinweg.
    daten_by_key: dict = field(default_factory=dict)
    #: N-555: der Entscheid der einen Funktion je Monat (``(jahr, monat) →``). Er
    #: sagt, ob der Monat der Wallbox, den Autos, der 0 oder der Schätzung gehört —
    #: die Leser fragen ihn über ``emob_heimladung_im_monat``.
    entscheide: dict = field(default_factory=dict)


def build_emob_pool_ctx(
    inv_daten: dict[tuple[int, int, int], dict],
    eauto_ids: set[int],
    wallbox_ids: set[int],
    *,
    wallbox_in_betrieb: Optional[Callable[[int, int], bool]] = None,
    quoten: Optional[Mapping[tuple[int, int], float]] = None,
    quellen_je_monat: Optional[Mapping[tuple[int, int], frozenset]] = None,
    dienstwagen_ids: Iterable[int] = (),
    dienstliche_wallbox_ids: Iterable[int] = (),
    dienstliche_wallbox_in_betrieb: Optional[Callable[[int, int], bool]] = None,
    heim_gesamt_keys: Iterable[tuple[int, int, int]] = (),
    eauto_in_betrieb: Optional[Callable[[int, int], Iterable[int]]] = None,
    dienstwagen_in_betrieb: Optional[Callable[[int, int], Iterable[int]]] = None,
    bloecke_je_monat: Optional[Mapping[tuple[int, int], Mapping[int, Any]]] = None,
    speicher_quoten: Optional[Mapping[tuple[int, int], float]] = None,
    gastfahrzeug_ids: Iterable[int] = (),
    fahrzeug_je_inv: Optional[Mapping[int, Any]] = None,
) -> EmobPoolCtx:
    """Baut den Pool-Kontext aus bereits aktiv-gefilterten IMD.

    ``inv_daten`` ist ``{(inv_id, jahr, monat): verbrauch_daten}``.
    ``use_wb_pool`` ist **strukturell**: True, sobald eine Wallbox überhaupt
    Heimladung trägt (Entscheidung 1 des Konzepts) — nicht magnitudenabhängig,
    sonst wählt Streudatenlage die falsche Quelle (#262).

    N-555: zusätzlich je Monat der Entscheid der einen Funktion
    (``entscheide_emob_heimladung``). ``wallbox_in_betrieb(jahr, monat)`` sagt, ob
    eine private Wallbox in Betrieb ist (ohne ⇒ „es gibt eine Wallbox-Zeile");
    ``quoten`` ist der abgeleitete PV-Anteil je Monat für die Schätzung
    (``emob_ladeanteil.reichere_monatszeilen_an_mit_quoten``). ``quellen_je_monat``
    trägt für den **laufenden** Monat die Heimlade-Quellen (Regel 1:
    ``services/emob_heimlade_quellen.laufende_heimlade_quellen``) — abgeschlossene
    Monate entscheiden nur nach dem gespeicherten Wert.

    N-555 Stufe 2: ``dienstwagen_ids`` / ``dienstliche_wallbox_ids`` nehmen die dienstlichen
    Zeilen derselben ``inv_daten`` mit in den Entscheid (Regel 3: eine gemessene dienstliche
    Ladung fehlt im Rest der privaten Wallbox; eine dienstliche Wallbox in Betrieb macht die
    Felder der Dienstwagen wirkungslos). ``heim_gesamt_keys`` sind die Zeilen, deren
    ``ladung_kwh`` „Heim: gesamt" ist (Herkunft, ``field_definitions.ist_heim_gesamt``).
    Die privaten Zeilen dürfen schon angereichert sein (Phase 5), die dienstlichen nicht.
    ``eauto_in_betrieb(jahr, monat)`` nennt die privaten E-Autos in Betrieb, auch ohne
    Zeile — sie sind Empfänger des Rests (Regel 2 Schritt 3).
    ``bloecke_je_monat`` (N-555 Stufe 3): ``(jahr, monat) → {inv_id: BlockMonat}`` der
    geltenden Ladeblöcke (``monats_aus_tagen.emob_je_auto_monate``, W-C geprüft).
    ``gastfahrzeug_ids`` (E-15/E-19 Satz 2): die Gastfahrzeuge — ihre Zeilen gehen als ``gast_je_inv`` in den Entscheid.
    ``fahrzeug_je_inv`` (E-19 Satz 1): ``inv_id →`` Investition (oder ihre Parameter) der privaten E-Autos — die km
    der Rest-Verteilung und der Nenner des Extern-Anteils kommen aus ``km_der_verteilung`` (ein Plug-in-Hybrid ohne
    erfasste km zählt 0). Ohne Eintrag gilt die Regel des Elektroautos (``km_gefahren`` der Zeile).
    """
    dienstwagen_ids = set(dienstwagen_ids or ())
    gastfahrzeug_ids = set(gastfahrzeug_ids or ())
    dienstliche_wallbox_ids = set(dienstliche_wallbox_ids or ())
    heim_gesamt_keys = set(heim_gesamt_keys or ())
    wb_pool_by_month = build_wb_pool_by_month(
        (jahr, monat, daten)
        for (inv_id, jahr, monat), daten in inv_daten.items()
        if inv_id in wallbox_ids
    )
    fahrzeug_je_inv = fahrzeug_je_inv or {}
    km_je_key = {
        (inv_id, jahr, monat): km_der_verteilung(fahrzeug_je_inv.get(inv_id, {}), daten, jahr, monat)
        for (inv_id, jahr, monat), daten in inv_daten.items()
        if inv_id in eauto_ids
    }
    eauto_km_by_month = build_eauto_km_by_month(
        (jahr, monat, {"km_gefahren": km}) for (_i, jahr, monat), km in km_je_key.items()
    )
    use_wb_pool = any(
        (s.pv_kwh + s.netz_kwh) > 0 for s in wb_pool_by_month.values()
    )
    # je Monat: (private E-Autos, private Wallbox-Zeilen, Dienstwagen, dienstliche Wallboxen, Gastfahrzeuge)
    je_monat: dict[tuple[int, int], tuple[dict, list, dict, dict, dict]] = {}
    for (i, j, m), d in inv_daten.items():
        topf = je_monat.setdefault((j, m), ({}, [], {}, {}, {}))
        if i in eauto_ids:
            topf[0][i] = d
        elif i in wallbox_ids:
            topf[1].append(d)
        elif i in dienstwagen_ids:
            topf[2][i] = d
        elif i in dienstliche_wallbox_ids:
            topf[3][i] = d
        elif i in gastfahrzeug_ids:
            topf[4][i] = d
    entscheide = {}
    for (jahr, monat), (ea_je_inv, wb_zeilen, dw_je_inv, dwb_je_inv, gast_je_inv) in je_monat.items():
        entscheide[(jahr, monat)] = entscheide_emob_heimladung(
            eauto_je_inv=ea_je_inv,
            wallbox_zeilen=wb_zeilen,
            wallbox_in_betrieb=(
                wallbox_in_betrieb(jahr, monat) or bool(wb_zeilen)
                if wallbox_in_betrieb is not None else None
            ),
            dienstwagen_je_inv=dw_je_inv,
            dienstliche_wallbox_je_inv=dwb_je_inv,
            dienstliche_wallbox_in_betrieb=(
                dienstliche_wallbox_in_betrieb(jahr, monat) or bool(dwb_je_inv)
                if dienstliche_wallbox_in_betrieb is not None else None
            ),
            pv_quote=(quoten or {}).get((jahr, monat)),
            heimlade_quellen=(quellen_je_monat or {}).get((jahr, monat), frozenset()),
            heim_gesamt={
                i for i in (*ea_je_inv, *dw_je_inv, *gast_je_inv) if (i, jahr, monat) in heim_gesamt_keys
            },
            wallbox_ids=wallbox_ids,
            eauto_in_betrieb=(
                eauto_in_betrieb(jahr, monat) if eauto_in_betrieb is not None else None
            ),
            dienstwagen_in_betrieb=(
                dienstwagen_in_betrieb(jahr, monat)
                if dienstwagen_in_betrieb is not None else None
            ),
            bloecke=(bloecke_je_monat or {}).get((jahr, monat)),
            speicher_quote=(speicher_quoten or {}).get((jahr, monat)),
            gast_je_inv=gast_je_inv or None,
            km_je_inv={i: km_je_key[(i, jahr, monat)] for i in ea_je_inv},
        )
    return EmobPoolCtx(
        use_wb_pool, wb_pool_by_month, eauto_km_by_month, dict(inv_daten),
        entscheide,
    )


def emob_month_share(
    ctx: Optional[EmobPoolCtx],
    typ: str,
    km: float,
    jahr: int,
    monat: int,
) -> Optional[EmobPoolShare]:
    """km-anteiliger Wallbox-Pool-Anteil eines E-Autos für ``(jahr, monat)``.

    ``None`` heißt „keine Attribution" — kein Kontext, keine Wallbox-Heimladung
    oder ``typ != "e-auto"``. Dann verwendet der Aufrufer die eigenen IMD-Werte.
    Die Wallbox-Sicht behält immer ihre eigenen Daten (sie **ist** die Quelle).

    ⚠ Seit N-555 fragen die E-Auto-Leser ``emob_heimladung_im_monat`` — sie kennt
    auch die Monate, in denen die Wallbox **nicht** die Quelle ist.
    """
    if ctx is None or not ctx.use_wb_pool or typ != "e-auto":
        return None
    ms = attribute_month_share(
        ctx.wb_pool_by_month.get((jahr, monat)),
        km,
        ctx.eauto_km_by_month.get((jahr, monat), 0),
    )
    return ms if (ms.pv_kwh + ms.netz_kwh) > 0 else None


def monate_des_autos(
    ctx: Optional[EmobPoolCtx],
    inv_id: int,
    inv_daten: Mapping[tuple[int, int, int], dict],
) -> list[tuple[int, int, dict]]:
    """``(jahr, monat, zeile)`` aller Monate, in denen ein privates Auto Heimladung trägt.

    N-555 Stufe 2 (Konzept Regel 2 Schritt 3, ``eauto_in_betrieb``): den Rest der Wallbox
    bekommt auch ein Auto in Betrieb **ohne** Monatszeile. Ein Leser, der nur über die
    Zeilen des Autos läuft, verlöre diesen Anteil — der Topf (Σ je_auto) und die Summe
    der Fahrzeuge gingen auseinander. Deshalb: die Zeilen des Autos plus jeder Monat des
    Kontexts, in dem der Entscheid ihm eine Menge über 0 gibt, mit leerer Zeile (0 km).
    """
    zeilen = [(j, m, d) for (i, j, m), d in inv_daten.items() if i == inv_id]
    vorhanden = {(j, m) for j, m, _ in zeilen}
    if ctx is not None:
        for (j, m), e in sorted(ctx.entscheide.items()):
            a = e.je_auto.get(inv_id)
            if (j, m) not in vorhanden and a is not None and a.ladung_kwh > 0:
                zeilen.append((j, m, {}))
    return zeilen


def emob_extern_im_monat(
    ctx: Optional[EmobPoolCtx],
    km: float,
    jahr: int,
    monat: int,
    zeile: Optional[dict],
) -> tuple[float, float]:
    """``(kWh, €)`` der externen Ladung eines E-Autos in ``(jahr, monat)`` — nach der Topf-Regel.

    Der Weg für die Leser, die je Fahrzeug und Monat rechnen (HA-Export). Ist die Wallbox
    im Monat die Quelle, konkurrieren ihr km-Anteil am Extern der Wallbox-Zeilen und das
    eigene Extern des Autos — das Paar mit den höheren Kosten gewinnt
    (``waehle_extern_paar``, dieselbe Regel wie Topf, Hub und T-Konto). Sonst ist es das
    eigene Extern des Autos.
    """
    zeile = zeile or {}
    eigen = (
        float(zeile.get("ladung_extern_kwh", 0) or 0),
        float(zeile.get("ladung_extern_euro", 0) or 0),
    )
    entscheid = ctx.entscheide.get((jahr, monat)) if ctx is not None else None
    if entscheid is None or entscheid.quelle != QUELLE_WALLBOX:
        return eigen
    anteil = attribute_month_share(
        ctx.wb_pool_by_month.get((jahr, monat)),
        km,
        ctx.eauto_km_by_month.get((jahr, monat), 0),
    )
    return waehle_extern_paar(anteil.extern_kwh, anteil.extern_euro, *eigen)


def emob_heimladung_im_monat(
    ctx: Optional[EmobPoolCtx],
    inv_id: int,
    km: float,
    jahr: int,
    monat: int,
    zeile: Optional[dict],
) -> tuple[float, float]:
    """``(pv, netz)`` der privaten Heimladung eines E-Autos in ``(jahr, monat)`` — nach Regel 2.

    Der eine Weg für die Leser, die ``InvestitionMonatsdaten`` je Fahrzeug selbst
    laden (Aussichten, HA-Export, Hub-Tabelle). Bis N-555 stand an jeder dieser
    Stellen ``get_emob_pv_netz_kwh(zeile)`` mit dem Wallbox-Anteil als Override —
    und damit der still eingesetzte Fahrverbrauch, sobald die Wallbox im Monat
    nichts trug.

    ⭐ Stufe 2: die Antwort ist ``entscheid.je_auto[inv_id]`` — die eine Funktion verteilt
    den Rest selbst (nach km, bei 0 km gleich, E6); ``km`` bleibt als Argument für die
    Aufrufer und wirkt nicht mehr (die km stehen in der Zeile).

    Ohne Kontext (``ctx is None``) entscheidet die Funktion für diese eine Zeile
    allein — so, als gäbe es keine Wallbox.
    """
    entscheid = ctx.entscheide.get((jahr, monat)) if ctx is not None else None
    if entscheid is None:
        entscheid = entscheide_emob_heimladung(
            eauto_je_inv={inv_id: zeile or {}}, wallbox_zeilen=[],
        )
    return heimladung_des_autos(entscheid, inv_id)


def emob_pv_hat_wert_im_monat(
    ctx: Optional[EmobPoolCtx], inv_id: int, jahr: int, monat: int, zeile: Optional[dict],
) -> bool:
    """N-878: trägt der PV-Teil der privaten Heimladung dieses Autos im Monat einen Wert (erfasst oder abgeleitet)? —
    derselbe Entscheid wie ``emob_heimladung_im_monat`` (``je_auto[inv_id].pv_hat_wert``). Ein Monat ohne Wert zählt
    nicht in den PV-Anteil eines Zeitraums (E-11b)."""
    entscheid = ctx.entscheide.get((jahr, monat)) if ctx is not None else None
    if entscheid is None:
        entscheid = entscheide_emob_heimladung(
            eauto_je_inv={inv_id: zeile or {}}, wallbox_zeilen=[],
        )
    a = entscheid.je_auto.get(inv_id)
    return a is not None and a.pv_hat_wert


@dataclass
class EmobLadungPool:
    """Konsistentes E-Mobilitäts-Ladungs-Aggregat aus genau EINER Quelle.

    Garantie: `pv_kwh + netz_kwh == ladung_kwh`. Anders als feldweises
    `max()` über getrennte E-Auto- und Wallbox-Töpfe — das kann `pv` aus
    Quelle A und `netz` aus Quelle B nehmen und einen PV-Anteil > 100 %
    erzeugen (#262 junky84: Auswertungen → Komponenten zeigte PV 48 % +
    Netz 85 % = 133 %, weil die drei Felder aus drei `max()`-Aufrufen
    stammten). Die Heimladungs-Trias kommt hier immer geschlossen aus der
    Quelle mit der größeren Heimladung.
    """
    ladung_kwh: float       # Heimladung gesamt = pv_kwh + netz_kwh
    pv_kwh: float
    netz_kwh: float
    extern_kwh: float
    extern_euro: float
    ladevorgaenge: float
    quelle: str             # "wallbox" | "e-auto" | "leer"
    #: N-878 (Entscheid Gernot 17.12.2026, E-11b): der Teil von ``ladung_kwh``, dessen PV-Teil einen Wert trägt —
    #: erfasst («PV»/«Netz» an der Zeile, auch 0) oder abgeleitet (angereicherte Zeile, Tages-Quote). Eine Ladung ohne
    #: Aufteilung hat PV 0 als «kein Wert». Der PV-Anteil ist ``pv_kwh ÷ ladung_mit_pv_wert_kwh`` (Layer
    #: ``pv_anteil_prozent``); 0 ⇒ keine Aussage («—»). Trägt jede Ladung einen Wert, ist er bitgleich ``ladung_kwh``.
    ladung_mit_pv_wert_kwh: float = 0.0
    #: N-881 Teil 3 (Entscheid Gernot 17.12.2026: «Wenn der Monatsabschluss (manuell oder Import) = 0 ist, dann zeigt Monat
    #: und Jahr 0»): die Pool-Mengen, für die eine gelesene Zeile einen Wert trägt — auch 0. Namen ``emob_extern_kwh``,
    #: ``emob_extern_euro``, ``emob_ladevorgaenge`` (``POOL_MENGEN``); gesetzt beim Lesen der Zeilen
    #: (``summiere_emob_quelle``) und im Topf für die gewählte Extern-Seite (``emob_heimladung_phasen._topf_des_monats``).
    #: Die Monats-Fakten führen sie in ``MetaFakten.mengen_mit_wert``.
    mengen_mit_wert: frozenset = frozenset()


#: N-881 Teil 3: die Pool-Mengen mit Marke «hat Wert» und ihr Feld an der Zeile.
POOL_MENGEN: dict[str, str] = {
    "emob_extern_kwh": "ladung_extern_kwh",
    "emob_extern_euro": "ladung_extern_euro",
    "emob_ladevorgaenge": "ladevorgaenge",
}


def summiere_emob_quelle(imd_data: Iterable[dict]) -> EmobLadungPool:
    """Summiert eine Quelle (alle Wallbox- ODER alle E-Auto-IMD) zu einer in
    sich konsistenten Trias. `netz` über den SoT-Helper `get_emob_pv_netz_kwh`
    (liest `ladung_netz_kwh` direkt oder leitet `Total − PV` ab).

    Öffentlich seit S6: es gibt Sichten, die die Quellen **getrennt** ausweisen
    müssen (der Community-Payload trägt `eauto_*` und `wallbox_*` als eigene
    Felder). Sie dürfen die Felder trotzdem nicht selbst aus dem
    `verbrauch_daten`-Dict lesen — genau dort saß #262. `quelle` bleibt hier
    leer; die Quellen-WAHL trifft ausschließlich
    `get_emob_heimladung_canonical`.
    """
    pv = netz = extern_kwh = extern_euro = ladevorgaenge = 0.0
    mit_wert = 0.0
    ohne_wert = False
    marken: set[str] = set()
    for d in imd_data:
        d = d or {}
        marken.update(menge for menge, feld in POOL_MENGEN.items() if d.get(feld) is not None)
        p, n = get_emob_pv_netz_kwh(d, total_kwh=get_eauto_ladung_kwh(d))
        pv += p
        netz += n
        # N-878: welche Ladung einen PV-Wert trägt (die eine Frage `hat_pv_aufteilung`).
        if hat_pv_aufteilung(d):
            mit_wert += p + n
        elif p + n > 0:
            ohne_wert = True
        extern_kwh += d.get("ladung_extern_kwh", 0) or 0
        extern_euro += d.get("ladung_extern_euro", 0) or 0
        ladevorgaenge += d.get("ladevorgaenge", 0) or 0
    # Trägt jede Ladung einen Wert, ist die Basis genau `pv + netz` (bitgleich `ladung_kwh`, kein Rundungsunterschied).
    return EmobLadungPool(pv + netz, pv, netz, extern_kwh, extern_euro,
                          ladevorgaenge, "", mit_wert if ohne_wert else pv + netz, frozenset(marken))


def waehle_extern_paar(
    wallbox_kwh: float, wallbox_euro: float, eauto_kwh: float, eauto_euro: float,
) -> tuple[float, float]:
    """Das Extern-Paar ``(kWh, €)`` aus der Quelle mit den **höheren** externen Kosten.

    Die eine Regel für die externe Ladung (Topf, #260): Extern ist orthogonal zur
    Heimlade-Quelle und kommt geschlossen aus EINER Seite — der Wallbox-Seite (bzw. dem
    Wallbox-Anteil eines Autos) oder den eigenen Zeilen des Autos, je nachdem, welche die
    höheren Kosten trägt. Bei Kosten-Gleichstand die größere Menge (N-728), bei gleicher Menge die Wallbox.

    ⚑ N-555 F-5: Bis 25.09.2026 stand diese Regel nur im Topf. Der E-Auto-Hub und die
    T-Konto-Zeile ersetzten im Wallbox-Fall das Extern des Autos durch den Extern-Anteil
    der **Wallbox** — die Registry führt Extern aber am Auto, die Wallbox hat kein
    Extern-Feld. Folge: Extern 0 und 0 € externe Kosten, obwohl am Auto erfasst, und eine
    Ersparnis vs. Verbrenner, die um genau diese Kosten zu hoch war.
    """
    if extern_von_der_autoseite(wallbox_kwh, wallbox_euro, eauto_kwh, eauto_euro):
        return eauto_kwh, eauto_euro
    return wallbox_kwh, wallbox_euro


def extern_von_der_autoseite(
    wallbox_kwh: float, wallbox_euro: float, eauto_kwh: float, eauto_euro: float,
) -> bool:
    """Kommt das Extern-Paar von der **Auto-Seite**? Die Entscheidung von ``waehle_extern_paar`` als eigener Name.

    N-873 (13.12.2026): der Topf braucht neben dem Paar auch die Seite — nur das Extern der Auto-Seite gehört zu einem
    Auto (``EmobHeimladungEntscheid.extern_je_auto``); das der Wallbox-Zeile (Altbestand) zu keinem
    (``extern_ohne_auto_kwh``).
    """
    if wallbox_euro != eauto_euro:
        return eauto_euro > wallbox_euro
    # ⭐ N-728 (12.10.2026, Entscheid Master): bei Kosten-Gleichstand gewinnt die größere Menge — extern am Auto ohne
    # Euro (0 € gegen 0 € der Wallbox-Seite) zählte sonst in keiner Sicht (gemessen: Kopf 0 statt 80 kWh). Erst bei
    # gleicher Menge die Wallbox (wie bisher).
    return eauto_kwh > wallbox_kwh


def _traegt_heimladung(pool: "EmobLadungPool") -> bool:
    """Die Schwelle der Phase-2a-Quellenwahl — **genau einmal** ausgeschrieben.

    Beide Einstiege (``wallbox_ist_heimlade_quelle`` und
    ``get_emob_heimladung_canonical``) lesen sie von hier, damit die Regel nicht
    an zwei Stellen driften kann.
    """
    return pool.ladung_kwh > 0


def wallbox_ist_heimlade_quelle(wallbox_imd_data: Iterable[dict]) -> bool:
    """Ist die **Wallbox** die kanonische Heimlade-Quelle dieses Monats?

    Die Phase-2a-Regel als eigener Name, damit sie **einmal** existiert.
    ``get_emob_heimladung_canonical`` wendet sie auf die gepoolte Trias an;
    ``services/emob_ladeanteil`` braucht sie **vor** dem Poolen, um zu
    entscheiden, wessen ``ladung_pv_kwh`` uberhaupt zaehlt.

    ⚑ **Warum sie herausgezogen ist.** Bis 2026-08-24 stand die Quellenwahl nur
    hier, der Torwaechter der PV-Ableitung fragte dagegen **beide** Seiten. Zwei
    unserer eigenen Regeln widersprachen sich damit: diese hier erklaerte den
    E-Auto-Wert bei vorhandener Wallbox fuer unbeachtlich, jene gab genau ihm
    ein Vetorecht gegen die Ableitung. Ende zu Ende gemessen hiess das
    **PV-Anteil 0 %** statt der abgeleiteten 62 % — nicht eine falsche Zahl,
    sondern gar keine. Eine Regel, die an zwei Stellen verschieden gelesen wird,
    ist keine Regel; deshalb steht sie jetzt an einer.
    """
    return _traegt_heimladung(summiere_emob_quelle(wallbox_imd_data))


def get_emob_heimladung_canonical(
    *,
    eauto_imd_data: Iterable[dict],
    wallbox_imd_data: Iterable[dict],
) -> EmobLadungPool:
    """Kanonische E-Mob-Heimladung über eine **strukturelle** Quellen-Regel.

    Phase-2a-Helfer (Entscheidung 1, Archiv `docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md`). Wählt die
    Quelle deterministisch — nicht magnitudenabhängig (die frühere Magnituden-
    Heuristik `wb.ladung_kwh >= ea.ladung_kwh` kippte bei verirrten Streudaten):

        Existiert eine Wallbox-Investition mit Heimladung → Wallbox ist Quelle.
        Sonst (keine Wallbox, oder Wallbox ohne Heimladung — z. B. Steckerlader/
        Schuko) → E-Auto ist Quelle.

    Die Wallbox misst den Stromfluss am Ladepunkt (evcc/Portal-Import schreibt
    hierher); ist sie vorhanden und hat sie Heimladung, ist sie die Wahrheit —
    unabhängig davon, wie viel verirrte Heimladung auf der E-Auto-IMD steht
    (#262 junky84: ~3.300 kWh Streudaten auf dem E-Auto — ein Magnituden-Pool
    hätte die falsche Quelle gewählt, sobald die Streudaten die echte übertreffen).

    Multi-Wallbox (Entscheidung 4): jede Wallbox = eigener Ladepunkt, alle
    WB-IMD werden summiert (Heimladung gesamt über alle Loadpoints). Für den
    0/1-Wallbox-Fall ist das mit der einfachen Summe identisch.

    Externe Ladung bleibt orthogonal: das Paar `(kWh, €)` kommt aus der Quelle
    mit den höheren externen Kosten.

    Aufrufer übergibt bereits gefilterte Iterables (nach `ist_aktiv_im_monat`
    und `ist_dienstlich`). Die `pv + netz == ladung_kwh`-Garantie von
    `EmobLadungPool` bleibt erhalten (Trias kommt geschlossen aus einer Quelle).

    ⭐ **Seit N-555 nur noch die Kurzform der einen Funktion**
    (``entscheide_emob_heimladung``, Konzept Heimladung/Fahrverbrauch Regel 2-Ü):
    für Aufrufer, die EINEN Monat als zwei Listen halten und keine Quelle, keine
    Investitionsliste und keine Tages-Quote kennen. „Wallbox in Betrieb" heißt dann
    „es gibt eine Wallbox-Zeile". Eine Regel, zwei Einstiege — kein zweiter Rechenweg.
    """
    return entscheide_emob_heimladung(
        eauto_je_inv=dict(enumerate(eauto_imd_data)),
        wallbox_zeilen=list(wallbox_imd_data),
    ).pool


# ═════════════════════════════════════════════════════════════════════════════
# N-555 Stufe 1 — die EINE Funktion: wer trägt die Heimladung dieses Monats?
# ═════════════════════════════════════════════════════════════════════════════
#
# Konzept Heimladung/Fahrverbrauch, Fassung 7.1, Abschnitt 3: Regel 1 (der
# Fahrverbrauch springt nur ein, wenn über die Heimladung nichts bekannt ist),
# Regel 2-Ü (die heutige Rangfolge, jetzt nach Regel 1) und Regel 6 (eine Stelle
# entscheidet, alle Sichten folgen).
#
# ⛔ **Warum das hier steht und nicht mehr in den Lese-Hilfen.** Bis 25.09.2026
# setzten `get_eauto_ladung_kwh` und `get_emob_pv_netz_kwh` (`core/field_definitions/
# reader.py`) den Fahrverbrauch **still** als Ladung ein, sobald keine Ladung
# eingetragen war — auch neben einer Wallbox, die im Monat gemessen 0 kWh geladen
# hatte (Johnny_1993, T89667 #363–#374: 1.364 kWh „Ladung" bei einer Wallbox, die
# nicht geladen hatte). Eine 0 und „nichts erfasst" sahen dort gleich aus. Jetzt
# lesen die Helfer nur noch Ladefelder, und die Schätzung aus dem Fahrverbrauch
# entsteht **ausschließlich** hier — ausdrücklich als Schätzung gekennzeichnet,
# nie gespeichert (Wächter `test_n555_fahrverbrauch_bleibt_fahrverbrauch.py`).
#
# Stufe 1 gibt den **Topf** aus wie bisher (`EmobLadungPool`, Garantie
# `pv + netz == ladung_kwh`); die Leser behalten ihre Verteilung nach Kilometern.
# Die Eingänge sind schon je Auto (Stufe 2 tauscht nur die Rangfolge und ergänzt
# eine Ausgabe je Auto — zurückgebaut wird nichts).

#: Quelle des Entscheids (`EmobLadungPool.quelle`). `"wallbox"`/`"e-auto"` wie bisher.
QUELLE_WALLBOX = "wallbox"
QUELLE_EAUTO = "e-auto"
#: Regel 2-Ü Schritt 3: über die Heimladung ist etwas bekannt (Wert, auch 0, oder im
#: laufenden Monat eine Quelle) — sie ist **0**.
QUELLE_NULL = "null"
#: Regel 2-Ü Schritt 4: nichts bekannt — der Fahrverbrauch der privaten Autos ist die
#: **Schätzung** der Heimladung.
QUELLE_SCHAETZUNG = "schaetzung"
#: Nichts bekannt und kein Fahrverbrauch — der alte Name für „keine Heimladung".
QUELLE_LEER = "leer"


@dataclass(frozen=True)
class DienstlicheLadung:
    """Die dienstliche Ladung EINES Dienstwagens bzw. einer dienstlichen Wallbox im Monat.

    Stufe 1 rechnet sie **wie bisher** (Konzept Regel 2-Ü, letzter Absatz): seine Felder,
    sonst sein Fahrverbrauch als Netzstrom. Neu ist nur, dass das ausdrücklich hier
    geschieht und ``gemessen`` es sagt, statt dass ein Leser es still einsetzt. Die
    Doppelzählung an der privaten Wallbox (F4) bleibt bis Stufe 2.
    """
    pv_kwh: float
    netz_kwh: float
    #: ``False`` ⇒ die Menge ist der Fahrverbrauch (Schätzung), nicht gemessen.
    gemessen: bool


#: Art der Heimladung EINES privaten Autos im Monat (Stufe 2, Regel 2).
#: Schritt 1: Zahl je Auto („Heim: PV/Netz/gesamt" mit Wert, auch 0, oder — laufend — Quelle). Der Name
#: ``gemessen`` meint die Zahl, die Wallbox oder evcc dem Auto zuordnen (E-4b), keinen Wert der Fahrzeug-Seite;
#: er bleibt (gespeicherte Art, Schnittstellen), docs/EMOBILITAET.md §8.
ART_GEMESSEN = "gemessen"
#: Schritt 3: sein Anteil am Rest der Wallbox (nach km, bei 0 km zusammen gleich verteilt — E6).
ART_REST = "rest"
#: Regel 1: nichts bekannt — der Fahrverbrauch als Schätzung (nie gespeichert).
ART_SCHAETZUNG = "schaetzung"
#: 0 — über die Heimladung ist etwas bekannt, aber für dieses Auto bleibt nichts.
ART_NULL = "null"


@dataclass(frozen=True)
class AutoHeimladung:
    """Die Heimladung EINES privaten Autos in EINEM Monat — die Ausgabe je Auto (Stufe 2)."""
    pv_kwh: float
    netz_kwh: float
    art: str
    #: ⭐ N-569-Ergänzung (Anhang E): **davon aus dem Speicher** — Teilmenge von ``pv_kwh``,
    #: nur Ausweis (keine Kosten-/Ersparnisrechnung liest ihn). ``None`` = keine Aussage
    #: (ohne Speicherzähler bzw. ohne Tages-/Blockanteil).
    speicher_kwh: Optional[float] = None
    #: N-878: trägt der PV-Teil einen Wert (erfasst oder abgeleitet)? ``False`` ⇒ PV 0 heißt «kein Wert» — der Rest
    #: einer Wallbox ohne «Ladung PV», die Zahl je Auto ohne Anteil, eine Schätzung ohne Tages-Quote.
    pv_hat_wert: bool = False

    @property
    def ladung_kwh(self) -> float:
        return self.pv_kwh + self.netz_kwh


@dataclass(frozen=True)
class EmobHeimladungEntscheid:
    """Das Ergebnis der einen Funktion für EINEN Monat."""
    #: Der Topf: die **private Heimladung** (Garantie ``pv + netz == ladung_kwh``) — seit
    #: Stufe 2 in JEDEM Fall ``Σ je_auto``: eigene Messungen, zugeordneter Rest und
    #: Schätzungen der privaten Autos (Konzept Regel 3, „Was ‚die Heimladung‘ ist“, G1).
    #: Gastfahrzeuge (``gast_je_auto``), der nicht zugeordnete Rest und Dienstwagen stehen NICHT
    #: darin — sie haben für den Haushalt keine Ersparnis (E-15, E-17). Die Messung der Wallbox (Regel 0) steht getrennt in
    #: ``wallbox_summe``; trägt sie über 0, gilt ``wallbox_summe = Topf + Rest nicht
    #: zugeordnet + Gastfahrzeuge + Dienstwagen mit Zahl`` (solange die Autos sie nicht übersteigen, E2).
    #: ``pool.quelle`` ∈ {wallbox, e-auto, null, schaetzung, leer} sagt, was den Monat
    #: **bestimmt** (``wallbox``: die Wallbox trägt einen Wert über 0), nicht, woraus der
    #: Topf besteht.
    pool: EmobLadungPool
    #: Regel 1 je privatem Auto: ``inv_id → (pv, netz)`` der Schätzung. Leer, wenn im Monat
    #: kein Auto geschätzt ist. (Stufe 1; bleibt für die Leser, die „geschätzt" anzeigen.)
    schaetzung_je_auto: dict[int, tuple[float, float]]
    #: Dienstliche Menge je Dienstwagen/dienstlicher Wallbox (``inv_id →``, Regel 3).
    dienstlich_je_inv: dict[int, DienstlicheLadung]
    #: Ist im Monat eine private Wallbox in Betrieb?
    wallbox_in_betrieb: bool
    #: Trägt eine Menge einen aus der Tagesebene abgeleiteten PV-Anteil (Schätzung oder
    #: „Heim: gesamt" ohne Wallbox-Anteil)?
    anteil_abgeleitet: bool = False
    #: ⭐ Stufe 2: die Heimladung JEDES privaten Autos des Monats (``inv_id →``) —
    #: gemessen, Rest-Anteil, Schätzung oder 0. Die Leser, die je Fahrzeug rechnen (T-Konto,
    #: Übersicht, Hub, Aussichten, HA-Export), lesen hier statt selbst zu verteilen.
    je_auto: dict[int, AutoHeimladung] = field(default_factory=dict)
    #: Schritt 2: der Rest der Wallbox (PV, Netz) — ``rest_zugeordnet`` sagt, ob er an
    #: private Autos ohne Zahl je Auto ging (sonst «nicht zugeordnet», E-17: Fahrzeuge ohne Eintrag, Verluste — nur
    #: Verbrauch). Gastfahrzeuge mit Zahl sind schon abgezogen (``gast_je_auto``).
    rest_pv_kwh: float = 0.0
    rest_netz_kwh: float = 0.0
    rest_zugeordnet: bool = False
    #: Trägt eine private Wallbox im Monat einen Wert (auch 0) oder — laufend — eine Quelle?
    wallbox_hat_wert: bool = False
    #: Dienstwagen mit Zahl je Auto an „Heim: …", deren Menge vom Rest abgezogen ist (Regel 3). Der Name
    #: ``dienstwagen_gemessen`` meint diese Zahl der Ladeseite (E-4b), docs/EMOBILITAET.md §8.
    dienstwagen_gemessen: frozenset = frozenset()
    #: Dienstwagen ohne Zahl je Auto (Schätzung oder nichts) — nicht an einer
    #: dienstlichen Wallbox. Community E3 und Checker-Hinweis E7 fragen danach.
    dienstwagen_ungemessen: frozenset = frozenset()
    #: Ist im Monat eine dienstliche Wallbox in Betrieb (Regel 3)?
    dienstliche_wallbox_in_betrieb: bool = False
    #: Regel 0: die **Messung der Wallbox** — Summe der privaten Wallboxen in Betrieb (mit
    #: Gast und Dienstwagen), eigener Name neben dem Topf. Leser: Daten-Checker Regel 7.
    wallbox_summe: EmobLadungPool = field(
        default_factory=lambda: EmobLadungPool(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "")
    )
    #: ⭐ Stufe 3: je Auto die Ladeblöcke (``BlockMonat``), die in diesem Monat seine Messung
    #: sind — Menge, Anteil, Zahl der Ladevorgänge, Kennzeichen. Leer ⇒ Stufe 2.
    bloecke_je_auto: dict = field(default_factory=dict)
    #: Teil 2t (Punkt 4): je Auto die Blöcke im Monat eines Wechsels — nur ihre Ladevorgänge (``BlockMonat.nur_vorgaenge``);
    #: die Menge kommt aus den Tagen. Leser: das E-Auto-Dashboard (``ladevorgaenge_bloecke``).
    vorgaenge_je_auto: dict = field(default_factory=dict)
    #: N-873 (13.12.2026): die externe Ladung JEDES privaten Autos (``inv_id → kWh``) — nur wenn das Extern-Paar des Topfs
    #: von der Auto-Seite kommt (``extern_von_der_autoseite``), dann ist ``Σ = pool.extern_kwh``; sonst leer. Leser: die
    #: kWh/100 km der Anlage je Auto (``core/berechnungen/emob.py::eauto_effizienz_monat``).
    extern_je_auto: dict = field(default_factory=dict)
    #: N-873: das Extern des Topfs, das zu keinem Auto gehört — die Wallbox-Zeile (Altbestand), wenn ihr Paar gewinnt
    #: (dann ``= pool.extern_kwh``), sonst 0.
    extern_ohne_auto_kwh: float = 0.0
    #: E-15/E-19 Satz 2: die Zahl je Gastfahrzeug (``inv_id → AutoHeimladung``), vom Rest abgezogen — Verbrauch der
    #: Wallbox neben der Heimladung der eigenen Autos, nie im Topf, nie in der Ersparnis. Leer ohne Gastfahrzeug mit Zahl.
    gast_je_auto: dict = field(default_factory=dict)

    @property
    def gast_pv_kwh(self) -> float:
        return sum(a.pv_kwh for a in self.gast_je_auto.values())

    @property
    def gast_netz_kwh(self) -> float:
        return sum(a.netz_kwh for a in self.gast_je_auto.values())

    @property
    def quelle(self) -> str:
        return self.pool.quelle

    @property
    def dienstlich_pv_kwh(self) -> float:
        return sum(d.pv_kwh for d in self.dienstlich_je_inv.values())

    @property
    def dienstlich_netz_kwh(self) -> float:
        return sum(d.netz_kwh for d in self.dienstlich_je_inv.values())

    @property
    def rest_nicht_zugeordnet_kwh(self) -> float:
        """Regel 2 Schritt 3 / E-17: der Rest ohne Empfänger («nicht zugeordnet»: Fahrzeuge ohne Eintrag, Verluste) —
        nur Verbrauch. Gastfahrzeuge mit Zahl stehen getrennt (``gast_je_auto``)."""
        if self.rest_zugeordnet:
            return 0.0
        return self.rest_pv_kwh + self.rest_netz_kwh


def eauto_zeile_ohne_altwert(
    zeile: Optional[dict], *, wallbox_in_betrieb: bool, heim_gesamt: bool = False,
) -> dict:
    """Die Heimlade-Felder EINER E-Auto-Zeile, wie Regel 2 sie liest.

    Ein **alter Gesamtwert** ``ladung_kwh`` am Auto (Herkunft ``legacy:unknown`` oder ohne
    Herkunft, ``field_definitions.ist_heim_gesamt``) zählt nur, wenn **keine** private
    Wallbox in Betrieb ist (Steckerlader). Ist ``ladung_kwh`` „Heim: gesamt"
    (``heim_gesamt=True``, Stufe 2), zählt es auch neben der Wallbox. Gibt eine Kopie
    zurück, wenn etwas wegfällt.
    """
    zeile = zeile or {}
    if wallbox_in_betrieb and not heim_gesamt and "ladung_kwh" in zeile:
        zeile = {k: v for k, v in zeile.items() if k != "ladung_kwh"}
    return zeile


def dienstliche_ladung_der_zeile(zeile: Optional[dict]) -> DienstlicheLadung:
    """Die dienstliche Menge EINER Zeile — bitgleich zur Rechnung bis 25.09.2026.

    Bis dahin stand an ``monats_fakten/roh.py`` ``get_emob_pv_netz_kwh(data)`` ohne
    ``total_kwh``, und die Lese-Hilfe nahm ``ladung_kwh or verbrauch_kwh``. Genau das
    steht hier ausdrücklich: gemessen ist, was Ladefelder trägt; sonst ist der
    Fahrverbrauch die Schätzung, als Netzstrom (Konzept Regel 2-Ü, Dienstwagen).

    Stufe 2: gilt noch für die **dienstliche Wallbox** (ihre Menge ist die dienstliche
    Ladung, Regel 3) und für Einzelsichten ohne Monatskontext; den Dienstwagen
    entscheidet ``entscheide_emob_heimladung``.
    """
    zeile = zeile or {}
    pv = float(zeile.get("ladung_pv_kwh") or 0)
    if zeile.get("ladung_netz_kwh") is not None:
        return DienstlicheLadung(pv, float(zeile["ladung_netz_kwh"]), True)
    if zeile.get("ladung_kwh"):
        return DienstlicheLadung(pv, max(0.0, float(zeile["ladung_kwh"]) - pv), True)
    fahrverbrauch = float(zeile.get("verbrauch_kwh") or 0)
    if fahrverbrauch:
        return DienstlicheLadung(pv, max(0.0, fahrverbrauch - pv), False)
    return DienstlicheLadung(pv, 0.0, pv > 0)


def _hat_heim_pv_netz(zeile: Optional[dict]) -> bool:
    """Trägt die Zeile „Heim: PV" oder „Heim: Netz" (auch 0)? Dann gehen sie vor (D-5)."""
    zeile = zeile or {}
    return zeile.get("ladung_pv_kwh") is not None or zeile.get("ladung_netz_kwh") is not None


def eigene_messung_des_autos(
    zeile: Optional[dict],
    *,
    wallbox_in_betrieb: bool,
    heim_gesamt: bool = False,
    hat_quelle: bool = False,
    wallbox_pv_anteil: Optional[float] = None,
    pv_quote: Optional[float] = None,
    block=None,
    wallbox_pv_hat_wert: bool = False,
) -> Optional[tuple[float, float, bool, bool]]:
    """Regel 2 Schritt 1: die Zahl EINES Autos an „Heim: …" — ``(pv, netz, anteil_abgeleitet, pv_hat_wert)``
    oder ``None`` (keine Zahl). ``pv_hat_wert`` (N-878): trägt der PV-Teil einen Wert — eigene «Heim: PV/Netz», ein
    Wallbox-Anteil aus einer Wallbox mit Wert (``wallbox_pv_hat_wert``), die Tages-Quote oder Blockstunden mit Anteil.

    Der Name ``eigene_messung_des_autos`` stammt aus der Zeit vor E-2 und bleibt: gemeint ist die Zahl,
    die Wallbox oder evcc dem Auto an „Heim: PV/Netz/gesamt" zuordnen (E-4b) — kein Wert der Fahrzeug-Seite
    (docs/EMOBILITAET.md §8).

    * „Heim: PV" oder „Heim: Netz" tragen einen Wert (auch 0) ⇒ diese. Ist nur eines
      erfasst, zählt das andere als 0 — außer „Heim: gesamt" steht daneben: dann ist das
      andere ``gesamt − erfasstes`` (der SoT-Leser ``get_emob_pv_netz_kwh``, #262).
    * Sonst „Heim: gesamt" (``ladung_kwh``, neben einer Wallbox nur mit Herkunft ≠
      Altwert): geteilt mit dem PV-Anteil der Wallbox im Monat
      (``wallbox_pv_anteil``); ohne Wallbox-Anteil mit der Tages-Quote (Phase 5,
      ``pv_quote``), ohne beide ganz Netz.
    * Sonst im **laufenden** Monat eine Quelle an einem Heim-Feld ⇒ gemessen, 0.

    ⭐ **Stufe 3 (Konzept 7.2 Regel 9 Punkt 3, Anhang D):** trägt das Auto im Monat
    **Ladeblöcke** (``block``, ``emob_ladebloecke.BlockMonat`` — der Leser
    ``monats_aus_tagen.emob_je_auto`` hat die Tages-Bedingung W-C schon geprüft), sind sie
    seine Messung, Menge **und** Anteil: Σ der monatsverteilten Sprünge, der PV-Teil aus den
    Blockstunden, der Teil ohne ableitbare Stunde mit dem Wallbox-Monatsanteil (D-2). Sie
    stehen an der Stelle von „Heim: gesamt"; „Heim: PV/Netz" gehen weiter vor (D-5).
    """
    zeile = zeile or {}
    pv_w = zeile.get("ladung_pv_kwh")
    netz_w = zeile.get("ladung_netz_kwh")
    gesamt = zeile.get("ladung_kwh")
    if wallbox_in_betrieb and not heim_gesamt:
        gesamt = None  # alter Gesamtwert zählt neben einer Wallbox in Betrieb nicht
    if pv_w is not None or netz_w is not None:
        pv = float(pv_w or 0)
        netz = float(netz_w) if netz_w is not None else max(0.0, float(gesamt or 0) - pv)
        return pv, netz, False, True
    # N-878: hat der Anteil, mit dem geteilt wird, einen Wert?
    anteil_hat_wert = wallbox_pv_hat_wert if wallbox_pv_anteil is not None else pv_quote is not None
    if block is not None:
        anteil = wallbox_pv_anteil if wallbox_pv_anteil is not None else pv_quote
        pv, netz = block.aufteilung(anteil)
        abgeleitet = (
            wallbox_pv_anteil is None and pv_quote is not None and block.kwh_ohne_pv > 0
        )
        return pv, netz, abgeleitet, anteil_hat_wert or block.kwh_ohne_pv < block.kwh
    if gesamt is not None:
        g = float(gesamt)
        if wallbox_pv_anteil is not None:
            pv = g * wallbox_pv_anteil
            return pv, g - pv, False, anteil_hat_wert
        if pv_quote is not None:
            pv = g * pv_quote
            return pv, g - pv, True, True
        return 0.0, g, False, False
    if hat_quelle:
        return 0.0, 0.0, False, False
    return None


def entscheide_emob_heimladung(
    *,
    eauto_je_inv: Mapping[int, dict],
    wallbox_zeilen: Iterable[dict],
    wallbox_in_betrieb: Optional[bool] = None,
    dienstwagen_je_inv: Optional[Mapping[int, dict]] = None,
    dienstliche_wallbox_je_inv: Optional[Mapping[int, dict]] = None,
    dienstliche_wallbox_in_betrieb: Optional[bool] = None,
    heimlade_quellen: Iterable = (),
    pv_quote: Optional[float] = None,
    heim_gesamt: Iterable[int] = (),
    wallbox_ids: Optional[Iterable[int]] = None,
    eauto_in_betrieb: Optional[Iterable[int]] = None,
    dienstwagen_in_betrieb: Optional[Iterable[int]] = None,
    bloecke: Optional[Mapping[int, Any]] = None,
    speicher_quote: Optional[float] = None,
    gast_je_inv: Optional[Mapping[int, dict]] = None,
    km_je_inv: Optional[Mapping[int, float]] = None,
) -> EmobHeimladungEntscheid:
    """Regel 0 + 1 + 2 + 3 für EINEN Monat — die eine Stelle (Regel 6).

    Stufe 2 (Konzept Heimladung/Fahrverbrauch, Fassung 7.1, §4 — Gernots Modell vom
    24.09.2026), ersetzt Regel 2-Ü:

    1. **Jedes Auto mit Zahl je Auto trägt sie** (``eigene_messung_des_autos``) —
       private Autos und Dienstwagen gleich, auch neben einer Wallbox, unabhängig von km.
    2. **Der Rest der Wallbox:** trägt eine private Wallbox in Betrieb einen Wert (auch 0)
       oder — laufend — eine Quelle, ist Rest = Σ Wallbox − Σ eigene Messungen, nie unter 0;
       sein PV-Teil = PV der Wallbox − PV der Autos, in ``[0, Rest]``. Autos + Rest = Wallbox.
    3. **Wer den Rest bekommt:** nach km die privaten Autos ohne Zahl je Auto, bei 0 km
       zusammen gleich verteilt (E6); ohne Empfänger «nicht zugeordnet» (E-17). Ein Gastfahrzeug ist nie Empfänger.

    Ist die Wallbox **leer** oder keine private Wallbox in Betrieb, gilt für jedes private
    Auto ohne Zahl je Auto Regel 1: ein Heimlade-Feld mit Wert (auch 0) ⇒ 0, sonst der
    Fahrverbrauch als Schätzung.

    **Dienstwagen (Regel 3):** mit Zahl je Auto ist sie die dienstliche Ladung und fehlt
    im Rest; ohne ist der Fahrverbrauch die Schätzung (als Netz) und wird **nie** vom Rest
    abgezogen. Ist eine **dienstliche Wallbox in Betrieb**, ist ihre Menge die dienstliche
    Ladung, Felder und Schätzung der Dienstwagen zählen dann nicht.

    Args:
        eauto_je_inv: ``inv_id → verbrauch_daten`` der **privaten** E-Autos des Monats
            (in Betrieb gefiltert; mit ``km_gefahren`` für Schritt 3). Die Zeilen dürfen den
            abgeleiteten PV-Anteil tragen (Phase 5, ``emob_ladeanteil``).
        wallbox_zeilen: ``verbrauch_daten`` der **privaten** Wallboxen in Betrieb
            (Phase 5 angereichert).
        wallbox_in_betrieb: Ist eine private Wallbox im Monat in Betrieb — auch ohne Zeile?
            ``None`` ⇒ „es gibt eine Wallbox-Zeile".
        dienstwagen_je_inv: ``inv_id → verbrauch_daten`` der Dienstwagen (E-Autos).
            ⚠ Bis Stufe 2 kamen hier Dienstwagen **und** dienstliche Wallboxen gemischt; eine
            Zeile mit Wallbox-Form (``ladung_kwh`` ohne Fahrzeug-Felder) zählte dort wie
            eine Messung — das bleibt so, wenn ein Aufrufer die dienstliche Wallbox noch
            hier übergibt.
        dienstliche_wallbox_je_inv: ``inv_id → verbrauch_daten`` der dienstlichen Wallboxen.
        dienstliche_wallbox_in_betrieb: ``None`` ⇒ „es gibt eine dienstliche Wallbox-Zeile".
        heimlade_quellen: nur im **laufenden** Monat: ``{(inv_id, feld), …}`` mit Quelle.
        pv_quote: der aus der Tagesebene abgeleitete PV-Anteil (0…1) dieses Monats.
        heim_gesamt: Investitions-IDs, deren ``ladung_kwh`` „Heim: gesamt" ist (Herkunft ≠
            Altwert, ``field_definitions.ist_heim_gesamt``). Ohne Wallbox belanglos.
        wallbox_ids: die privaten Wallboxen — für die Frage „hat die Wallbox eine Quelle?".
            ``None`` ⇒ jede Quelle, die zu keinem übergebenen Auto gehört.
        eauto_in_betrieb: die **privaten E-Autos in Betrieb** im Monat — auch die ohne
            Monatszeile. Schritt 3 verteilt den Rest auf die privaten Autos ohne eigene
            Messung; ein Auto ohne Zeile ist eines davon (mit 0 km, E6), sonst ginge der
            Rest eines Monats, in dem nur die Wallbox erfasst ist, an niemanden und fiele
            aus dem Topf. ``None`` ⇒ nur die Autos mit Zeile (Aufrufer ohne
            Investitionsliste).
        dienstwagen_in_betrieb: die Dienstwagen in Betrieb im Monat — auch die ohne
            Monatszeile. Für die Frage „nur eine Wallbox?" (W-1, unten) und — ohne Zeile,
            ohne dienstliche Wallbox in Betrieb — als Dienstwagen ohne Zahl je Auto
            (``dienstwagen_ungemessen``, Community E3). ``None`` ⇒ nur die Dienstwagen mit Zeile.

        bloecke: N-555 Stufe 3 — ``inv_id → BlockMonat`` der Autos (privat und Dienstwagen),
            deren Ladeblöcke in diesem Monat gelten (``monats_aus_tagen.emob_je_auto``, W-C
            geprüft). Sie sind die Zahl je Auto an der Stelle von „Heim: gesamt"
            (Regel 9 Punkt 3); Regel 7 vergleicht damit dieselbe Größe. ``None`` ⇒ Stufe 2.
        speicher_quote: N-569-Ergänzung — der Speicheranteil der Heimladung dieses Monats aus
            der Tagesebene (``TagesMonatsSumme.abgeleiteter_speicher_anteil``, 0…1). Er füllt
            nur ``AutoHeimladung.speicher_kwh`` (Ausweis „davon aus dem Speicher", je Auto
            höchstens sein PV-Teil); PV, Netz, Topf, Rest und Dienstwagen bleiben unberührt.
        gast_je_inv: E-15/E-19 Satz 2 — ``inv_id → verbrauch_daten`` der **Gastfahrzeuge** in Betrieb. Nie Empfänger
            des Rests, nie im Topf; trägt eines eine Zahl je Auto («Heim: gesamt», Ladeblöcke), wird sie vom Rest
            abgezogen wie beim Dienstwagen mit eigener Zahl und steht in ``gast_je_auto``. Ohne Zahl wirkungslos (E-4c).
            Ein Gastfahrzeug zählt für W-1 nicht als Fahrzeug.
        km_je_inv: E-19 Satz 1 — ``inv_id → km`` der privaten Autos, nach denen Schritt 3 den Rest verteilt
            (``investition_parameter.km_der_verteilung``: ein Plug-in-Hybrid ohne erfasste km zählt 0). Ein Auto ohne
            Eintrag teilt nach ``km_gefahren`` seiner Zeile (Regel des Elektroautos); Aufrufer mit Investitionsliste
            übergeben die Abbildung.

    **Nur eine Wallbox (W-1, Master 26.09., Konzept Regel 2 Schritt 3):** Ist im Monat weder
    ein privates E-Auto noch ein Dienstwagen in Betrieb, gilt die Wallbox als das private
    Auto — der Rest geht in den Topf (``rest_zugeordnet``). „Nicht zugeordnet" setzt
    bekannte Nutznießer voraus, denen der Rest nicht gegeben werden konnte; ein Dienstwagen
    ohne privates Auto ist so ein Nutznießer (der Rest bleibt dann nicht zugeordnet).
    """
    # RF-24: die Phasen stehen in `services/emob_heimladung_phasen.py` (Datei unter netto 900); der Import
    # steht hier, weil das Phasenmodul seine Bausteine aus diesem Modul holt (kein Kreis beim Laden).
    from backend.services.emob_heimladung_phasen import (
        _autos_ohne_messung,
        _bloecke_der_messungen,
        _dienstliche_ladung_des_monats,
        _eigene_messungen_privat,
        _eingaenge_des_monats,
        _gastfahrzeuge_des_monats,
        _quelle_des_monats,
        _quellen_der_privaten_heimladung,
        _rest_der_wallbox,
        _speicher_je_auto,
        _topf_des_monats,
        _wallbox_des_monats,
    )

    e = _eingaenge_des_monats(
        eauto_je_inv=eauto_je_inv,
        wallbox_zeilen=wallbox_zeilen,
        wallbox_in_betrieb=wallbox_in_betrieb,
        dienstwagen_je_inv=dienstwagen_je_inv,
        dienstliche_wallbox_je_inv=dienstliche_wallbox_je_inv,
        dienstliche_wallbox_in_betrieb=dienstliche_wallbox_in_betrieb,
        heimlade_quellen=heimlade_quellen,
        pv_quote=pv_quote,
        heim_gesamt=heim_gesamt,
        wallbox_ids=wallbox_ids,
        eauto_in_betrieb=eauto_in_betrieb,
        dienstwagen_in_betrieb=dienstwagen_in_betrieb,
        bloecke=bloecke,
        speicher_quote=speicher_quote,
        gast_je_inv=gast_je_inv,
        km_je_inv=km_je_inv,
    )
    wallbox_quelle, quellen_privat = _quellen_der_privaten_heimladung(e)
    wb, wallbox_hat_wert, wb_pv_anteil = _wallbox_des_monats(e, wallbox_quelle)
    wb_pv_hat_wert = wb.ladung_mit_pv_wert_kwh > 0  # N-878
    gemessen, abgeleitet, mit_pv_wert = _eigene_messungen_privat(e, wb_pv_anteil, wb_pv_hat_wert)
    dienstlich_je_inv, dw_gemessen, dw_ungemessen = _dienstliche_ladung_des_monats(e, wb_pv_anteil)
    gast, gast_mit_pv_wert = _gastfahrzeuge_des_monats(e, wb_pv_anteil, wb_pv_hat_wert)
    abzug = {**dw_gemessen, **gast} if gast else dw_gemessen
    rest_pv, rest_netz = _rest_der_wallbox(wb, wallbox_hat_wert, gemessen, abzug)
    autos = _autos_ohne_messung(e, gemessen, wallbox_hat_wert, rest_pv, rest_netz, mit_pv_wert, wb_pv_hat_wert)
    _speicher_je_auto(e, autos.je_auto)
    name = _quelle_des_monats(e, wb, wallbox_hat_wert, gemessen, autos.schaetzung, quellen_privat)

    pool, extern_je_auto, extern_ohne_auto_kwh = _topf_des_monats(e, wb, autos, rest_pv, rest_netz, name)
    return EmobHeimladungEntscheid(
        pool=pool,
        schaetzung_je_auto=autos.schaetzung,
        dienstlich_je_inv=dienstlich_je_inv,
        wallbox_in_betrieb=e.wallbox_in_betrieb,
        anteil_abgeleitet=abgeleitet or autos.abgeleitet,
        je_auto=autos.je_auto,
        rest_pv_kwh=rest_pv,
        rest_netz_kwh=rest_netz,
        rest_zugeordnet=autos.rest_zugeordnet,
        wallbox_hat_wert=wallbox_hat_wert,
        dienstwagen_gemessen=frozenset(dw_gemessen),
        dienstwagen_ungemessen=frozenset(dw_ungemessen),
        dienstliche_wallbox_in_betrieb=e.dienstliche_wallbox_in_betrieb,
        wallbox_summe=wb,
        bloecke_je_auto=_bloecke_der_messungen(e, gemessen, abzug),
        vorgaenge_je_auto=dict(e.vorgaenge),
        extern_je_auto=extern_je_auto,
        extern_ohne_auto_kwh=extern_ohne_auto_kwh,
        gast_je_auto={
            i: AutoHeimladung(p, n, ART_GEMESSEN, pv_hat_wert=i in gast_mit_pv_wert) for i, (p, n) in gast.items()
        },
    )


def heimladung_des_autos(
    entscheid: EmobHeimladungEntscheid,
    inv_id: int,
    zeile: Optional[dict] = None,
    *,
    wallbox_anteil: Optional[EmobPoolShare] = None,
) -> tuple[float, float]:
    """``(pv, netz)`` der privaten Heimladung EINES Autos in EINEM Monat — nach dem Entscheid.

    ⭐ Stufe 2: die Antwort steht im Entscheid (``je_auto``) — gemessen, Rest-Anteil nach km
    (E6 bei 0 km), Schätzung oder 0. Der Leser verteilt nichts mehr selbst; bis 26.09.2026
    übergab er hier seinen km-Anteil am Wallbox-Topf (``wallbox_anteil``), und ein Auto mit
    0 km bekam nichts, obwohl es geladen hatte (die drei ``km > 0``-Tore). Die Argumente
    ``zeile`` und ``wallbox_anteil`` bleiben aus Rücksicht auf die Aufrufer und wirken nicht
    mehr. Ein Auto, das der Entscheid nicht kennt (keine Zeile im Monat), hat 0.
    """
    a = entscheid.je_auto.get(inv_id)
    if a is None:
        return (0.0, 0.0)
    return (a.pv_kwh, a.netz_kwh)
