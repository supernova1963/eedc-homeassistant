"""N-848 — der Zuordnungs-Vorschlag des Import-Assistenten «Eigene Datei importieren» (`analyze._auto_detect_mapping`).

Bis 4.3.6 nahm jedes Zielfeld in fester Reihenfolge die erste Spalte, in der eines seiner Suchwörter als Teilwort
steckte: «ladung» steckt in «entladung», «charge» in «discharge», «bezug» in «Netzbezug-Kosten (€)». Gemessen über
die Routen (8.12.2026): `batterie_entladung_kwh` → Batterie-Ladung, `netzbezug_durchschnittspreis_cent` → Netzbezug,
nach dem Import Netzbezug 0,0 statt 1,84 kWh. Jetzt gewinnt je Spalte das längste Suchwort über alle Zielfelder, je
Zielfeld die beste Spalte; Geld-, Preis-, Anteil- und Quotienten-Spalten bekommen kein Mengenfeld; die Geräte-Spalten
einer eedc-CSV-Vorlage (erkennbar an «<Gerät>_Sonderkosten_Euro») bekommen kein Feld der Anlage.

Reine Tests ohne Datenbank. Gegenprobe: mit der alten Regel (HEAD 4941aa8f6) sind die Tests 1, 2, 3, 5 und 6 rot.
"""
import pytest

from backend.api.routes.custom_import import analyze


def vorschlag(*kopf: str) -> dict[str, str]:
    return analyze._auto_detect_mapping(list(kopf))


@pytest.mark.parametrize("kopf", [
    ("Batterie Entladung kWh", "Batterie Ladung kWh"),
    ("Batterie Ladung kWh", "Batterie Entladung kWh"),
    ("Entladung kWh", "Ladung kWh"),
    ("batterie_entladung_kwh", "batterie_ladung_kwh"),
    ("Batterieentladung", "Batterieladung"),
])
def test_entladung_wird_nie_als_ladung_vorgeschlagen(kopf):
    v = vorschlag(*kopf)
    assert v == {
        spalte: "batterie_entladung_kwh" if "entladung" in spalte.lower() else "batterie_ladung_kwh"
        for spalte in kopf
    }


@pytest.mark.parametrize("kopf", [
    ("Battery Discharge", "Battery Charge"),
    ("Discharge", "Charge"),
    ("Charge", "Discharge"),
])
def test_discharge_wird_nie_als_charge_vorgeschlagen(kopf):
    v = vorschlag(*kopf)
    assert v == {
        spalte: "batterie_entladung_kwh" if "discharge" in spalte.lower() else "batterie_ladung_kwh"
        for spalte in kopf
    }
    # «EV Charge» bleibt die Wallbox, auch neben den Batterie-Spalten.
    assert vorschlag("EV Charge", *kopf)["EV Charge"] == "wallbox_ladung_kwh"


def test_geld_preis_anteil_und_quotient_bekommen_kein_mengenfeld():
    kopf = [
        "Jahr", "Monat", "netzbezug_durchschnittspreis_cent", "einspeise_durchschnittspreis_cent", "netzbezug_kwh",
        "Netzbezug-Kosten (€)", "Einspeisevergütung €", "Netzbezug Preis ct/kWh", "Grid Import Cost",
        "Feed-in Price", "Autarkie %", "Eigenverbrauchsanteil %", "Verbrauch kWh/100 km", "Einspeisung EUR",
    ]
    assert vorschlag(*kopf) == {"Jahr": "jahr", "Monat": "monat", "netzbezug_kwh": "netzbezug_kwh"}
    # Steht nur die Geld-Spalte in der Datei, bleibt Netzbezug ohne Vorschlag (bis 4.3.6: Netzbezug kWh).
    assert vorschlag("Monat", "Netzbezug-Kosten (€)") == {"Monat": "monat"}
    # Auch Jahr und Monat nicht (bis 4.3.6: Jahr und Monat); Gegenprobe: Jahr, Monat, Abrechnungsjahr bleiben richtig.
    assert vorschlag("zaehlergebuehr_euro_jahr", "grundpreis_euro_monat") == {}
    assert vorschlag("Abrechnungsjahr", "Monat", "zaehlergebuehr_euro_jahr") == {"Abrechnungsjahr": "jahr", "Monat": "monat"}
    assert vorschlag("Jahr", "grundpreis_euro_monat") == {"Jahr": "jahr"}


def test_bisher_richtige_vorschlaege_bleiben():
    werte_tabelle = ["Zeitraum", "PV-Erzeugung (kWh)", "Eigenverbrauch (kWh)", "Einspeisung (kWh)", "Netzbezug (kWh)",
                     "Speicher Ladung (kWh)", "Speicher Entladung (kWh)", "E-Auto (km)", "Wallbox Ladung (kWh)"]
    assert vorschlag(*werte_tabelle) == {
        "PV-Erzeugung (kWh)": "pv_erzeugung_kwh", "Eigenverbrauch (kWh)": "eigenverbrauch_kwh",
        "Einspeisung (kWh)": "einspeisung_kwh", "Netzbezug (kWh)": "netzbezug_kwh",
        "Speicher Ladung (kWh)": "batterie_ladung_kwh", "Speicher Entladung (kWh)": "batterie_entladung_kwh",
        "E-Auto (km)": "eauto_km_gefahren", "Wallbox Ladung (kWh)": "wallbox_ladung_kwh",
    }
    assert vorschlag("Year", "Month", "PV Production", "Grid Export", "Grid Import", "Self Consumption", "Mileage") == {
        "Year": "jahr", "Month": "monat", "PV Production": "pv_erzeugung_kwh", "Grid Export": "einspeisung_kwh",
        "Grid Import": "netzbezug_kwh", "Self Consumption": "eigenverbrauch_kwh", "Mileage": "eauto_km_gefahren",
    }
    assert vorschlag("Jahr", "Monat", "Wallbox_kWh", "Gefahrene km", "Gesamt_Einspeisung_kWh", "PV_Eigenverbrauch_kWh") == {
        "Jahr": "jahr", "Monat": "monat", "Wallbox_kWh": "wallbox_ladung_kwh", "Gefahrene km": "eauto_km_gefahren",
        "Gesamt_Einspeisung_kWh": "einspeisung_kwh", "PV_Eigenverbrauch_kWh": "eigenverbrauch_kwh",
    }


def test_geraete_spalten_der_eedc_vorlage_bekommen_kein_feld_der_anlage():
    geraete = ["BYD_HVS_Ladung_kWh", "BYD_HVS_Entladung_kWh", "E_Auto_km", "E_Auto_Ladung_PV_kWh",
               "Wallbox_Garage_Ladung_kWh", "Balkonkraftwerk_Erzeugung_kWh", "Balkonkraftwerk_Eigenverbrauch_kWh"]
    sonderkosten = ["BYD_HVS_Sonderkosten_Euro", "E_Auto_Sonderkosten_Euro", "Wallbox_Garage_Sonderkosten_Euro",
                    "Balkonkraftwerk_Sonderkosten_Euro"]
    basis = {"Jahr": "jahr", "Monat": "monat", "Einspeisung_kWh": "einspeisung_kwh", "Netzbezug_kWh": "netzbezug_kwh"}
    assert vorschlag(*basis, *geraete, *sonderkosten, "Notizen") == basis
    # Grenze der Regel: ohne die Sonderkosten-Spalten ist die Datei keine eedc-Vorlage; dann gilt der Teilwort-Vergleich.
    # «E_Auto_Ladung_PV_kWh» bleibt auch dann ohne Vorschlag («ladung» und «pv_kwh» gleich lang, bis 4.3.6 PV-Erzeugung).
    ohne = vorschlag(*basis, *geraete)
    assert ohne["BYD_HVS_Ladung_kWh"] == "batterie_ladung_kwh"
    assert "E_Auto_Ladung_PV_kWh" not in ohne


def test_je_zielfeld_die_beste_spalte():
    # Das längere Suchwort gewinnt das Zielfeld, auch wenn die schwächere Spalte vorn steht.
    assert vorschlag("Erzeugung kWh", "PV-Erzeugung kWh") == {"PV-Erzeugung kWh": "pv_erzeugung_kwh"}
    assert vorschlag("Bezug kWh", "Netzbezug kWh") == {"Netzbezug kWh": "netzbezug_kwh"}
    # Die genaue Übereinstimmung geht vor.
    assert vorschlag("Jahr der Messung", "Jahr") == {"Jahr": "jahr"}
