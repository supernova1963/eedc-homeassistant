"""Monatstext und Monatskarte — die Gerätezeilen (Bauplan 6.12.2026, Abschnitt 2.2 Block G).

Reihenfolge wie ``INVESTITION_TYP_ORDER`` (``utils/investition_filter.py``): Speicher · Balkonkraftwerk · Wärmepumpe(n) ·
Wallbox/Laden zu Hause · E-Auto · Sonstige. Speicher, Balkonkraftwerk, Wallbox und E-Auto führt die Monats-Antwort nur als
Summe des Typs — eine Zeile je Typ mit der Gerätezahl (Entscheid 4); Wärmepumpen und sonstige Geräte je Gerät.
Eine gemessene 0 ist ein Wert (Zeile bleibt, «0 kWh»); «geschätzte» Teile entfallen (Entscheid 6).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from backend.core.berechnungen.emob import QUELLE_GEMESSEN
from backend.services.monat_teilen.inhalt import GeraeteZeile, zahl

if TYPE_CHECKING:
    from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse

#: Wirkungsgrad-Quellen, die eedc als gemessen zeigt (Entscheid 6: ``roh-unkorrigiert`` und alle übrigen entfallen).
WIRKUNGSGRAD_GEMESSEN = frozenset({"soc_korrigiert", "fenster_lang"})

#: Titel eines einzelnen sonstigen Geräts = die Block-Überschrift in *Cockpit → Monat* (Entscheid G-2; Wortlaut aus
#: ``frontend/src/v4/KomponentenSektionen.tsx``, Blöcke ``k-sonstiges-*``).
SONSTIGES_BLOCK_TITEL: dict[str, str] = {
    "erzeuger": "Sonstiges – Erzeuger",
    "verbraucher": "Sonstiges – Verbraucher",
    "abgabe": "Sonstiges – Abgabe an Dritte",
}

#: Die Teilzahlen einer Wärmepumpe: Funktion (Achse), Wort, Feld des Werts.
_WP_FUNKTIONEN: tuple[tuple[str, str, str], ...] = (
    ("heizen", "Heizen", "jaz_heizen"),
    ("warmwasser", "Warmwasser", "jaz_warmwasser"),
    ("kuehlen", "Kühlen", "jaz_kuehlen"),
)


def _anzahl(antwort: "AktuellerMonatResponse", typ: str, mindestens: int) -> int:
    """Geräte eines Typs im Monat (``komponenten_geraete``, deckungsgleich mit der Aggregation), mindestens ``mindestens``."""
    return max(len(antwort.komponenten_geraete.get(typ, [])), mindestens)


def _titel_mit_zahl(wort: str, anzahl: int) -> str:
    """«Speicher» bzw. ab zwei Geräten «Speicher (2 Geräte)»."""
    return wort if anzahl < 2 else f"{wort} ({anzahl} Geräte)"


def _speicher(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    if a.speicher_ladung_kwh is None:
        return []
    teile = [f"{zahl(a.speicher_ladung_kwh, 0)} kWh geladen"]
    if a.speicher_vollzyklen is not None:
        teile.append(f"{zahl(a.speicher_vollzyklen, 1)} Vollzyklen")
    if a.speicher_wirkungsgrad_prozent is not None and a.speicher_wirkungsgrad_quelle in WIRKUNGSGRAD_GEMESSEN:
        teile.append(f"{zahl(a.speicher_wirkungsgrad_prozent, 0)} % Wirkungsgrad")
    n = _anzahl(a, "speicher", 1)
    return [GeraeteZeile(_titel_mit_zahl("Speicher", n), tuple(teile), n)]


def _balkonkraftwerk(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    if a.bkw_erzeugung_kwh is None:
        return []
    teile = [f"{zahl(a.bkw_erzeugung_kwh, 0)} kWh erzeugt"]
    if a.bkw_eigenverbrauch_quote_prozent is not None:
        teile.append(f"{zahl(a.bkw_eigenverbrauch_quote_prozent, 0)} % selbst verbraucht")
    n = _anzahl(a, "balkonkraftwerk", 1)
    return [GeraeteZeile(_titel_mit_zahl("Balkonkraftwerk", n), tuple(teile), n)]


def _wp_teile(g) -> tuple[str, ...]:
    """Arbeitszahl, dann je Funktion die Teilzahl — entfällt ohne Wert, mit Grund, und für Heizen/Warmwasser, wenn das Gerät
    nur diese eine Achse hat (dann gleich der Gesamtzahl, Entscheid M11; Kühlen ist keine Wärme-Achse)."""
    teile = [f"Arbeitszahl {zahl(g.jaz, 2)}"]
    for funktion, wort, feld in _WP_FUNKTIONEN:
        wert, grund = getattr(g, feld), getattr(g, f"{feld}_grund")
        if wert is None or grund:
            continue
        if funktion != "kuehlen" and list(g.achsen) == [funktion]:
            continue
        teile.append(f"{wort} {zahl(wert, 2)}")
    return tuple(teile)


def _waermepumpen(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    """Je Gerät eine Zeile (ohne Gesamt-Arbeitszahl keine); bei mehreren Wärmepumpen mit Namen (Entscheid 7)."""
    mehrere = _anzahl(a, "waermepumpe", len(a.wp_geraete)) >= 2
    return [
        GeraeteZeile(f"Wärmepumpe {g.name}" if mehrere else "Wärmepumpe", _wp_teile(g), 1)
        for g in a.wp_geraete if g.jaz is not None
    ]


def _wallbox(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    """Heimladung aller Ladepunkte; ohne Wallbox «Laden zu Hause» (Entscheid 5)."""
    if a.emob_ladung_kwh is None:
        return []
    teile = [f"{zahl(a.emob_ladung_kwh, 0)} kWh geladen"]
    if a.emob_pv_anteil_prozent is not None:
        teile.append(f"{zahl(a.emob_pv_anteil_prozent, 0)} % davon PV")
    n = len(a.komponenten_geraete.get("wallbox", []))
    titel = _titel_mit_zahl("Wallbox", n) if n else "Laden zu Hause"
    return [GeraeteZeile(titel, tuple(teile), max(n, 1))]


def _eauto(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    if a.emob_km is None:
        return []
    teile = [f"{zahl(a.emob_km, 0)} km gefahren"]
    if a.emob_verbrauch_100km is not None and a.emob_verbrauch_quelle == QUELLE_GEMESSEN:
        teile.append(f"{zahl(a.emob_verbrauch_100km, 1)} kWh/100 km")
    n = _anzahl(a, "e-auto", 1)
    return [GeraeteZeile(_titel_mit_zahl("E-Auto", n), tuple(teile), n)]


def _sonstiges_teile(g) -> tuple[str, ...]:
    """Die Teile je Kategorie (§9.2); leer, wenn die Menge der Kategorie fehlt (Gerät ohne Werte ⇒ keine Zeile)."""
    if g.kategorie == "erzeuger" and g.erzeugung_kwh is not None:
        return (f"{zahl(g.erzeugung_kwh, 0)} kWh erzeugt",)
    if g.kategorie == "verbraucher" and g.verbrauch_kwh is not None:
        teile = [f"{zahl(g.verbrauch_kwh, 0)} kWh verbraucht"]
        if g.pv_anteil_prozent is not None:
            teile.append(f"{zahl(g.pv_anteil_prozent, 0)} % aus PV")
        return tuple(teile)
    if g.kategorie == "abgabe" and g.abgabe_kwh is not None:
        return (f"{zahl(g.abgabe_kwh, 0)} kWh an Dritte abgegeben",)
    return ()


def _sonstige(a: "AktuellerMonatResponse") -> list[GeraeteZeile]:
    """Je Gerät; ein einzelnes heißt wie sein Block im Cockpit (G-2), mehrere tragen ihren Namen (Entscheid 7)."""
    mehrere = _anzahl(a, "sonstiges", len(a.sonstiges_geraete)) >= 2
    zeilen = []
    for g in a.sonstiges_geraete:
        teile = _sonstiges_teile(g)
        if teile:
            titel = g.bezeichnung if mehrere else SONSTIGES_BLOCK_TITEL[g.kategorie]
            zeilen.append(GeraeteZeile(titel, teile, 1))
    return zeilen


def geraete_zeilen(antwort: "AktuellerMonatResponse") -> tuple[GeraeteZeile, ...]:
    """Alle Gerätezeilen in ``INVESTITION_TYP_ORDER`` — der Text nennt immer alle."""
    zeilen: list[GeraeteZeile] = []
    for teil in (_speicher, _balkonkraftwerk, _waermepumpen, _wallbox, _eauto, _sonstige):
        zeilen.extend(teil(antwort))
    return tuple(zeilen)
