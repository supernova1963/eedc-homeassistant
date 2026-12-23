"""Die Feld-Registries: Basis-, bedingte und optionale Felder, `INVESTITION_FELDER` je Typ, Live- und Preisfelder,
Legacy-Feldnamen. Reine Daten.
"""
# Reiner Umzug aus `core/field_definitions.py` (18.09.2026, Vorlage 3 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py` exportiert
# alle Namen weiter, die Aufrufer und Tests bisher aus dem Modul importierten.




# =============================================================================
# Basis-Felder (Monatsdaten — Zählerwerte)
# =============================================================================

BASIS_FELDER = [
    {"feld": "einspeisung_kwh",        "label": "Einspeisung",     "einheit": "kWh",    "mapping_key": "einspeisung",    "gruppe": "zaehler",
     "hinweis": "Kumulativer kWh-Zähler (oder Tagessensor mit 0:00-Reset) der ins Netz eingespeisten Energie. Immer ≥ 0; bei Zweirichtungszähler nur den Einspeise-Anteil."},
    {"feld": "netzbezug_kwh",          "label": "Netzbezug",       "einheit": "kWh",    "mapping_key": "netzbezug",      "gruppe": "zaehler",
     "hinweis": "Kumulativer kWh-Zähler (oder Tagessensor mit 0:00-Reset) der aus dem Netz bezogenen Energie. Immer ≥ 0; bei Zweirichtungszähler nur den Bezugs-Anteil."},
    {"feld": "globalstrahlung_kwh_m2", "label": "Globalstrahlung", "einheit": "kWh/m²", "mapping_key": "globalstrahlung","gruppe": "wetter",
     "hinweis": "Globalstrahlung im Monat (kWh/m²). eedc holt sie automatisch vom Wetterdienst des Standorts (Bright Sky/DWD in Deutschland, sonst Open-Meteo) — nur in ein leeres Feld; ein selbst eingetragener Wert bleibt stehen."},
    # N-426 (Nachbesserung): derselbe Halbsatz wie bei der Globalstrahlung
    # darüber. Seit alle drei Wetterfelder nur noch LÜCKEN füllen, ist er für
    # beide wahr — vorher versprach ihn nur das eine Feld, und keines hielt ihn.
    {"feld": "sonnenstunden",          "label": "Sonnenstunden",   "einheit": "h",      "mapping_key": "sonnenstunden",  "gruppe": "wetter",
     "hinweis": "Sonnenstunden im Monat (h). eedc holt sie automatisch vom Wetterdienst des Standorts (Bright Sky/DWD in Deutschland, sonst Open-Meteo) — nur in ein leeres Feld; ein selbst eingetragener Wert bleibt stehen."},
    # N-426: Bis v4.0.44 stand hier „Wird automatisch von Open-Meteo geholt" —
    # eine Zusage, die der V4-Auto-Fill nicht mehr einlöste (er füllte nur die
    # zwei Felder darüber). Der Hinweis sagt jetzt, was der Knopf wirklich tut,
    # UND woher der Wert kommt: die eigene Messreihe schlägt das Archiv.
    {"feld": "durchschnittstemperatur","label": "Ø Temperatur",    "einheit": "°C",     "mapping_key": "temperatur",     "gruppe": "wetter",
     "hinweis": "Monatsdurchschnittstemperatur (°C). „Auto-Fill\" holt sie aus den gemessenen Außentemperaturen des Monats, sonst vom Wetterdienst des Standorts — ein selbst eingetragener Wert bleibt stehen und lässt sich jederzeit überschreiben."},
]

# =============================================================================
# Bedingte Basis-Felder (Anlage-Ebene)
#
# Diese Felder sind Monatsdaten-Spalten (wie BASIS_FELDER), werden aber nur
# angezeigt wenn eine Anlage-Bedingung erfüllt ist.
#
# bedingung_basis:
#   "dynamischer_tarif"    — Anlage hat einen dynamischen Stromtarif ODER einen
#                            Zeittarif mit Fenstern (N-267). Beides stellt
#                            dieselbe Frage: „welcher EINE Preis beschreibt
#                            diesen Monat?" — deshalb dasselbe Feld und keine
#                            zweite Bedingung. Seit N-887 (#455) ebenso ein
#                            Monat mit Tarifwechsel und einer mit gespeichertem
#                            Ø. Der Name ist historisch.
#   "variable_einspeisung" — der Tarif trägt „Einspeisevergütung wechselt
#                            monatlich" (#392) — bewusst eine EIGENE Bedingung,
#                            nicht `dynamischer_tarif`: gruaGits Fall ist fixer
#                            Bezug + variable Einspeisung
#   "hat_eauto"            — Anlage hat mindestens eine aktive E-Auto-Investition
#   "hat_waermepumpe"      — Anlage hat mindestens eine aktive Wärmepumpe
# =============================================================================

BEDINGTE_BASIS_FELDER = [
    {
        "feld": "netzbezug_durchschnittspreis_cent",
        "label": "Ø Strompreis",
        "einheit": "ct/kWh",
        "bedingung_basis": "dynamischer_tarif",
        "mapping_key": "strompreis",
        "gruppe": "preise",
        "hinweis": "Dein abgerechneter Ø-Arbeitspreis dieses Monats (ct/kWh) — er schlägt jede Berechnung. Wechselt der Tarif im Lauf des Monats, trägst du hier den Ø aus deiner Abrechnung ein: ohne Eintrag gilt der Tarif vom Monatsersten für den ganzen Monat. Trägst du nichts ein, rechnet eedc mit dem verbrauchsgewichteten Ø deiner mitgeschriebenen Stundenpreise (Tibber/aWATTar/EPEX) und bei einem Zeittarif (HT/NT) mit dem über deinen Netzbezug gewichteten Tarifpreis. Erst wenn beides fehlt — etwa bei handgetragenen Monatswerten — gilt der Preis aus den Stammdaten.",
    },
    {
        "feld": "einspeise_durchschnittspreis_cent",
        "label": "Einspeisevergütung (Monat)",
        "einheit": "ct/kWh",
        "bedingung_basis": "variable_einspeisung",
        "gruppe": "preise",
        "hinweis": "Vergütungssatz dieses Monats (ct/kWh), z. B. der OeMAG-Marktpreis. Schlägt den Stammwert des Tarifs; ohne Eintrag rechnet der Monat mit dem Stammwert. eedc holt den Satz nicht automatisch ab.",
    },
    {
        "feld": "kraftstoffpreis_euro",
        "label": "Ø Benzinpreis",
        "einheit": "€/L",
        "bedingung_basis": "hat_eauto",
        "gruppe": "preise",
        "hinweis": "Ø Kraftstoffpreis des Monats (€/L) für den E-Auto-vs-Verbrenner-Vergleich. Wird sonst automatisch aus dem EU Weekly Oil Bulletin geholt.",
    },
    {
        "feld": "gaspreis_cent_kwh",
        "label": "Ø Gas-/Ölpreis",
        "einheit": "ct/kWh",
        "bedingung_basis": "hat_waermepumpe",
        "gruppe": "preise",
        "hinweis": "Ø Gas-/Ölpreis des Monats (ct/kWh) für den Wärmepumpe-vs-fossile-Heizung-Vergleich.",
    },
]

# =============================================================================
# Optionale Felder (manuelle Eingabe, keine HA-Quelle)
# =============================================================================

OPTIONALE_FELDER = [
    {"feld": "sonderkosten_euro",        "label": "Sonderkosten",  "einheit": "€",  "typ": "number",
     "hinweis": "Einmalige Sonderkosten des Monats (€), z. B. Wartung oder Reparatur. Optional."},
    {"feld": "sonderkosten_beschreibung","label": "Beschreibung",  "einheit": "",   "typ": "text",
     "hinweis": "Kurzbeschreibung der Sonderkosten (Freitext). Optional."},
    {"feld": "notizen",                  "label": "Notizen",       "einheit": "",   "typ": "text",
     "hinweis": "Freie Notizen zum Monat (Freitext). Optional."},
]

# =============================================================================
# Investitions-Felder nach Typ
#
# Bedingungsfelder werden über get_felder_fuer_investition() aufgelöst.
# "bedingung" ist ein informativer String für Dokumentation/Debugging.
#
# Import-Attribute (csv_suffix, aggregiert_in, typ) werden von
# _import_investition_monatsdaten_v09() und _build_investition_felder()
# automatisch ausgewertet — keine hardcodierten Typ-Checks mehr nötig.
# =============================================================================

# ── #263: die gemessenen Betriebsart-Felder einer Split-Klimaanlage ─────────
#
# **Erzeugt statt achtmal getippt.** Die Feldnamen selbst stehen ausgeschrieben
# im Kanon (`core/betriebsmodus.py`) — dort ist die Grep-Barkeit, die dieses
# Projekt braucht. Hier entsteht daraus nur die Registry-Zeile, damit Hinweis
# und Einheit nicht achtmal auseinanderdriften können (dieselbe Bauform wie
# `_sonstiges_felder_*`, N-259).
#
# **Warum `bedingung: luft_luft` — und warum sie seit dem 26.08.2026 WEICH ist.**
# Eine Betriebsart im Sinne von Heizen · Kühlen · Lüften · Entfeuchten hat
# typischerweise ein Klimagerät. Eine Luft-Wasser-WP hat Heizen und Warmwasser —
# dafür gibt es `strom_heizen_kwh`/`strom_warmwasser_kwh`, und die bedeuten
# etwas anderes (Summanden, nicht Teilmengen). Die zwei Familien unbeschriftet
# nebeneinander anzubieten wäre genau die Zweideutigkeit, an der ein Tester
# schon einmal zwei Felder addiert hat (Forum simon42 #89667/62).
#
# ⛔ **Das spricht gegen ACHT Felder in der ersten Reihe jeder Wärmepumpe —
# nicht gegen die Kühl-Achse dort, wo ein Zähler sie belegt** (Befund W-2,
# SOLL §3.2a/R1). MartyBr hat seit dem Sommer 2026 einen getrennten Kühlzähler
# an einer Wärmepumpe und konnte ihn nirgends hinterlegen; pipp086 fragt nach
# derselben Größe (T89667 #199/#200). `weich` löst beides: hart entfernt das
# Feld, weich stellt es hinter „Weitere Größen erfassen" (s.
# `bedingungs_urteil`).
_BETRIEBSART_HINWEIS_STROM = (
    "Elektrische Energie, die dieses Gerät im {label} verbraucht hat (kWh, "
    "kumulativer Zähler oder Tagessensor). Teilmenge des Gesamtverbrauchs — "
    "eedc addiert sie nie dazu. Liegt dieser Wert vor, ersetzt er für diese "
    "Betriebsart die Aufteilung, die eedc sonst aus dem Betriebsmodus ableitet. "
    "Die übrigen Betriebsarten bleiben aus dem Betriebsmodus — dieselben Zahlen "
    "wie ohne den Zähler, zusammen höchstens der Strom des Geräts minus die "
    "Zähler. "
    "In Home Assistant bekommt man ihn mit einem Utility Meter (Helfer) auf "
    "den Energie-Sensor des Geräts, mit einem Tarif je Betriebsart. "
    "⚠ An Multisplit-Geräten misst kein Innengerät seinen eigenen Anteil: Was "
    "dort als Verbrauch erscheint, ist der Anteil des Außengeräts, der dem "
    "gerade anfordernden Innengerät zugeschrieben wird."
)

_BETRIEBSART_HINWEIS_NUTZ = (
    "Abgegebene Nutzenergie im {label} (kWh, kumulativer Zähler oder "
    "Tagessensor) — thermisch, NICHT Strom. Beim Kühlen ist das die abgeführte "
    "Wärme. Optional; ohne Wärmemengenzähler gibt es diesen Wert nicht, und "
    "eedc rechnet ihn nicht herbei."
)

#: P-433-2 (Lehre pipp086, T89667 #438, 24.10.2026): der Betriebsart-Zähler Heizen steht seit Variante C im
#: Block «Heizen» neben dem Summanden „Strom Heizen“. Misst er dasselbe, zählt eedc nur ihn
#: (`core/berechnungen/betriebsart_gemessen.py`) — der Satz steht deshalb vorn im Hinweis dieses einen Felds.
_BETRIEBSART_HINWEIS_VORRANG_HEIZEN = (
    "Betriebsart-Zähler; hat Vorrang vor „Strom Heizen“. Wer getrennt misst, lässt dieses Feld leer. "
)

#: P-433-2 (Datenquellen Variante C, #431): **die Betriebsart, zu der ein Wärmepumpen-Feld gehört** —
#: Registry-Attribut `betriebsart` an jedem Feld von `INVESTITION_FELDER["waermepumpe"]` und
#: `LIVE_FELDER_INV["waermepumpe"]`. Die Zuordnungs-Fläche bündelt danach ihre Blöcke; welche Blöcke ein
#: Gerät zeigt, entscheidet weiter allein `bedingung`/`weich` (→ `erweitert`), nie die Bauart im Client.
#: Die Werte sind die Kanon-Wörter (`core/betriebsmodus.py`) plus `geraet` für Felder, die das ganze Gerät
#: messen (Gesamtstrom, Wärme gesamt, Leistung gesamt, Betriebsmodus, Raumtemperaturen). Wächter:
#: `test_p433_2_datenquellen_betriebsart.py` (jedes WP-Feld genau eine Betriebsart aus dieser Liste).
WP_BETRIEBSART_GERAET = "geraet"
WP_BETRIEBSARTEN: tuple[str, ...] = (
    WP_BETRIEBSART_GERAET, "heizen", "warmwasser", "kuehlen", "lueften", "entfeuchten",
)

#: CSV-Spaltenteil je Betriebsart — **ohne Umlaute**, wie jede bestehende
#: CSV-Spalte dieses Projekts (`Strom_Heizen_kWh`, `Ladung_PV_kWh`). Ein „ü" im
#: Spaltennamen überlebt die Runde durch Tabellenkalkulation und
#: Zeichensatz-Wechsel nicht zuverlässig, und die Spalte ist der Schlüssel, an
#: dem der Import wiederfindet, wohin ein Wert gehört.
_BETRIEBSART_CSV: dict[str, str] = {
    "heizen": "Heizbetrieb",
    "kuehlen": "Kuehlbetrieb",
    "lueften": "Lueftbetrieb",
    "entfeuchten": "Entfeuchtung",
}

def _modus_codes() -> str:
    """Die MQTT-Zahlencodes des Betriebsmodus für den Registry-Hinweis — aus der Werte-Tabelle des Kanons."""
    from backend.core.betriebsmodus import betriebsmodus_codes_klartext

    return betriebsmodus_codes_klartext()


def _betriebsart_felder() -> list[dict]:
    from backend.core.betriebsmodus import (
        BETRIEBSART_LABEL,
        BETRIEBSART_NUTZENERGIE_FELD,
        BETRIEBSART_STROM_FELD,
        HEIZEN,
        KUEHLEN,
        MESSBARE_MODI,
    )
    out: list[dict] = []
    # P-433-2 (H1): die Kühl-Achse folgt der Funktion `kuehlt` (Klimagerät oder Stammdatum
    # `kuehlung_art`), die übrigen Betriebsarten weiter der Geräteklasse Luft-Luft. Beides weich.
    bedingung_je_modus = {modus: "kuehlt" if modus == KUEHLEN else "luft_luft" for modus in MESSBARE_MODI}

    for modus in MESSBARE_MODI:
        label = BETRIEBSART_LABEL[modus]
        out.append({
            "feld": BETRIEBSART_STROM_FELD[modus],
            "label": f"Strom {label}",
            "einheit": "kWh",
            "bedingung": bedingung_je_modus[modus],
            "weich": (bedingung_je_modus[modus],),
            "je_innengeraet": True,
            "csv_suffix": f"Strom_{_BETRIEBSART_CSV[modus]}_kWh",
            "betriebsart": modus,
            "hinweis": (_BETRIEBSART_HINWEIS_VORRANG_HEIZEN if modus == HEIZEN else "")
            + _BETRIEBSART_HINWEIS_STROM.format(label=label),
        })
    for modus in MESSBARE_MODI:
        label = BETRIEBSART_LABEL[modus]
        out.append({
            "feld": BETRIEBSART_NUTZENERGIE_FELD[modus],
            "label": f"Nutzenergie {label}",
            "einheit": "kWh",
            "bedingung": bedingung_je_modus[modus],
            "weich": (bedingung_je_modus[modus],),
            "je_innengeraet": True,
            "csv_suffix": f"Nutzenergie_{_BETRIEBSART_CSV[modus]}_kWh",
            "betriebsart": modus,
            "hinweis": _BETRIEBSART_HINWEIS_NUTZ.format(label=label),
        })
    return out

_BETRIEBSART_FELDER: list[dict] = _betriebsart_felder()

#: Die reinen Feldnamen — für die Ausnahmelisten weiter unten, die (typ, feld)
#: erwarten. Aus derselben Quelle wie die Registry-Zeilen, damit eine spätere
#: Betriebsart nicht in der einen Liste steht und in der anderen fehlt.
_BETRIEBSART_STROM_FELDNAMEN: tuple[str, ...] = tuple(
    f["feld"] for f in _BETRIEBSART_FELDER if f["feld"].startswith("betriebsart_strom_")
)

_BETRIEBSART_NUTZENERGIE_FELDNAMEN: tuple[str, ...] = tuple(
    f["feld"] for f in _BETRIEBSART_FELDER
    if f["feld"].startswith("betriebsart_nutzenergie_")
)

INVESTITION_FELDER: dict = {
    "pv-module": [
        {
            "feld": "pv_erzeugung_kwh", "label": "PV-Erzeugung", "einheit": "kWh",
            "csv_suffix": "kWh",
            "aggregiert_in": "pv_erzeugung_sum",
            "hinweis": "Kumulativer kWh-Zähler (oder Tagessensor) der erzeugten Energie dieses PV-Strings. Immer ≥ 0. Alternativ anteilig per kWp aus dem PV-Gesamt-Sensor verteilt.",
        },
    ],

    # ⛔ **Der Wechselrichter ist KEIN PV-Erzeuger** (Entscheid Gernot 24.08.2026).
    # Das Feld bleibt nur noch stehen, damit eine BESTEHENDE Zuordnung sichtbar
    # und entfernbar ist — `nur_manuell` nimmt es sonst von der Flaeche
    # (`routes/datenquellen.py::ohne_nicht_zuordenbare`), und im Monatsabschluss
    # erscheint es gar nicht mehr.
    #
    # **Warum es weg musste, gemessen 24.08.:**
    # 1. Ein Wert hier wird von NIEMANDEM gelesen. Baumweit gilt
    #    `PV_ERZEUGER_TYPEN = ("pv-module", "balkonkraftwerk")`; der
    #    Wechselrichter steht in `live_sensor_config.SKIP_TYPEN` und fehlt in
    #    `snapshot/komponenten_beitraege._TYP_KEY_PREFIX`. Gemessen an der
    #    Fakten-Schicht: 900 kWh am Wechselrichter ⇒ `erzeugung.pv_kwh = 0.0`,
    #    dieselben 900 an einem PV-Modul ⇒ 900.0.
    # 2. Schlimmer als folgenlos: Das Feld war `("pflicht", "pv_energie")` und
    #    hat damit die Alternativ-Gruppe BESETZT. Wer seinen Zaehler hier
    #    zuordnete — auf der Zuordnungs-Flaeche ging das, obwohl der
    #    Monatsabschluss das Feld bei vorhandenen Modulen laengst ausblendete —,
    #    bekam eine Sackgasse: `basis:pv_gesamt` **und** das Modul-Feld meldeten
    #    „bereits an anderer Stelle zugeordnet", waehrend die einzige belegte
    #    Quelle nirgends gelesen wurde. Die Live-Kachel fiel auf die
    #    Trapez-Hochrechnung zurueck (+31 %, #388/F-57).
    # 3. Der Hinweistext sagte „Nur noetig, wenn keine separaten
    #    PV-Modul-Investitionen erfasst werden" — genau diese Lage ergibt aber
    #    **0 kWh PV** (gemessen: Anlagen-Aggregat 1000 ohne Modul-Komponente ⇒
    #    0.0) und wird vom Daten-Checker bereits als ERROR gemeldet
    #    („keine PV-Module angelegt"). Das Feld beschrieb ein Modell, das die
    #    Rechnung nicht kennt.
    #
    # **Der Weg ohne dieses Feld** ist gemessen und offen: der anlagenweite
    # Zaehler `basis:pv_gesamt` speist seit 2026-08-07 den Monatswert
    # (`snapshot/keys.py`: `basis["pv_gesamt"]` -> `Monatsdaten.pv_erzeugung_kwh`),
    # und von dort verteilt `resolve_pv_je_modul` kWp-gewichtet auf die Module.
    #
    # ⚠ `bedingung_anlage: keine_pv_module` ist bewusst ENTFALLEN: es blendete
    # das Feld genau dann aus, wenn Module existierten — also im Regelfall — und
    # liess es stehen, wenn es nichts bewirken konnte. Genau verkehrt herum.
    "wechselrichter": [
        {
            "feld": "pv_erzeugung_kwh", "label": "PV-Erzeugung", "einheit": "kWh",
            "csv_suffix": "kWh",
            "aggregiert_in": "pv_erzeugung_sum",
            "nur_manuell": True,
            "nur_bestand": True,
            "hinweis": (
                "\u26a0 Nicht mehr verwenden. Die PV-Erzeugung geh\u00f6rt an die "
                "PV-Module (oder an das Balkonkraftwerk); der anlagenweite Z\u00e4hler "
                "steht unter Anlage (Basis) als \u201ePV-Erzeugung Z\u00e4hlerstand\u201c. "
                "Ein Wert an dieser Stelle wird nicht ausgewertet. Das Feld erscheint "
                "nur noch, solange hier eine alte Zuordnung h\u00e4ngt \u2014 entferne "
                "sie und ordne den Z\u00e4hler neu zu."
            ),
        },
    ],

    "speicher": [
        {
            "feld": "ladung_kwh", "label": "Ladung", "einheit": "kWh",
            # #281: Mit Netzladung ist "Ladung" mehrdeutig (Gesamt vs. PV-Anteil).
            # `ladung_kwh` ist die Gesamtladung, `ladung_netz_kwh` ⊆ `ladung_kwh`.
            "label_wenn": {"laedt_aus_netz": "Ladung (gesamt, inkl. Netz)"},
            "csv_suffix": "Ladung_kWh",
            "aggregiert_in": "batterie_ladung_sum",
            # N-60/#351: Die Messstelle war nicht genannt — und ohne sie sind ein
            # DC-Zähler an der Batterie und ein AC-Zähler am Batterie-Wechsel-
            # richter **beide** vertragskonform und liefern trotzdem verschiedene
            # Zahlen (dazwischen liegt der Wandlungsverlust). Der Kanon ist
            # deshalb an die Kopplung gebunden: sie ist die einzige Angabe, die
            # für beide Bauformen erhebbar ist — bei einem DC-gekoppelten
            # Speicher gibt es zwischen Batterie und Hybrid-Wechselrichter gar
            # keinen AC-Punkt, ein „immer AC"-Vertrag wäre dort nicht messbar.
            "hinweis": "Gesamte in den Speicher geladene Energie, Netzladung eingeschlossen (kWh, kumulativer Zähler oder Tagessensor). Immer ≥ 0. Messstelle passend zur Kopplung: bei AC hausseitig hinter dem Batterie-Wechselrichter, bei DC am Batterie-Anschluss. Ladung und Entladung von derselben Seite — sonst enthält der Wirkungsgrad die Wandlung nur in eine Richtung.",
        },
        {
            "feld": "entladung_kwh", "label": "Entladung", "einheit": "kWh",
            "csv_suffix": "Entladung_kWh",
            "aggregiert_in": "batterie_entladung_sum",
            "hinweis": "Gesamte aus dem Speicher entladene Energie (kWh, kumulativer Zähler oder Tagessensor). Immer ≥ 0. Dieselbe Messstelle wie die Ladung (s. dort) — bei gemischten Seiten misst der Wirkungsgrad die Messstelle statt den Speicher.",
        },
        # Konditionell — nur wenn laedt_aus_netz=true (arbitrage_faehig impliziert das):
        {
            "feld": "ladung_netz_kwh", "label": "Netzladung", "einheit": "kWh",
            "bedingung": "laedt_aus_netz",
            "csv_suffix": "Netzladung_kWh",
            "hinweis": "Anteil der Ladung, der aus dem Netz kam (kWh, kumulativ oder Tagessensor). Optional und muss ≤ Ladung sein. Nur nötig, wenn der Speicher aus dem Netz lädt — bei reiner PV-Ladung leer lassen.",
        },
        # Ladepreis nur bei echter Arbitrage relevant — Backup-/Notladung läuft zum Bezugspreis.
        # `nur_manuell`: ein MONATSWERT, kein Messwert. Es gibt keinen Erfassungsweg,
        # der ihn aus einem Sensor oder Topic zöge (`snapshot/keys.py` schließt ihn
        # ausdrücklich aus) — angeboten wurde er auf der Zuordnungs-Fläche trotzdem,
        # und ein Tester hat dort einen Preis-Sensor hinterlegt, der nichts bewirkte,
        # aber eine Daten-Checker-Meldung auslöste (Forum simon42 #89667/54 + /64,
        # MartyBr; dort stand zudem ein €/kWh-Sensor in einem ct/kWh-Feld). Erfassbar
        # bleibt er im Monatsabschluss, im CSV-Import und über den errechneten
        # Vorschlag bei dynamischem Tarif.
        {
            "feld": "speicher_ladepreis_cent", "label": "Ø Ladepreis", "einheit": "ct/kWh",
            "bedingung": "arbitrage_faehig",
            "nur_manuell": True,
            "csv_suffix": "Ladepreis_Cent",
            "hinweis": "Ø Preis der Netzladung in ct/kWh. Nur bei Arbitrage relevant (gezielt günstig laden) — Backup-/Notladung läuft zum normalen Bezugspreis. Im Monatsabschluss schlägt eedc einen Wert aus Netzladung und mitgeschriebenen Stundenpreisen vor; überschreibbar, etwa mit dem Preis aus der Rechnung.",
        },
    ],

    "waermepumpe": [
        # Default-Modus (getrennte_strommessung=false):
        {
            "feld": "stromverbrauch_kwh", "label": "Stromverbrauch", "einheit": "kWh",
            "betriebsart": WP_BETRIEBSART_GERAET,
            # **Weich seit dem 26.08.2026 (K3).** Ein gesetztes Kennzeichen darf
            # einen vorhandenen Gesamtzähler niemals entwerten — genau daran
            # verschwand bei OB73-gif der ganze Block *Wärme/Klima* (#263). Die
            # Auswertung hat das seit `530996f5` gelernt; die **Pflege** nicht:
            # im Monatsabschluss war das Feld hart weg, wer seine Aufteilung erst
            # halb eingerichtet hatte, konnte die Gesamtmenge nicht mehr
            # nachtragen. Auf der Zuordnungs-Fläche war es ohnehin schon sichtbar
            # (dort filtert nur die Geräteklasse) — die beiden Flächen sagten
            # also Gegenteiliges.
            "bedingung": "!getrennte_strommessung",
            "weich": ("getrennte_strommessung",),
            "csv_suffix": "Strom_kWh",
            # ⛔ Der Hinweis endete bis zum 14.09.2026 mit „Bei getrennter
            # Messung: Summe aus Heizen + Warmwasser." Das war die Zusage, die
            # WK-16d aufgehoben hat: Der Zähler misst, was er misst — und wenn
            # das mehr ist als die beiden Achsen, gilt seither er und die
            # Differenz heißt „nicht aufgeteilt" (K1/K5).
            "hinweis": "Gesamter elektrischer Energieverbrauch der WP (kWh, kumulativ oder Tagessensor). Auch bei getrennter Messung sinnvoll: misst er mehr als Heizen + Warmwasser zusammen (Standby, Steuerung, Umwälzpumpen), gilt sein Wert als Verbrauch des Geräts und die Differenz erscheint als „nicht aufgeteilt“.",
        },
        # Getrennte-Strommessung-Modus (getrennte_strommessung=true):
        {
            "feld": "strom_heizen_kwh", "label": "Strom Heizen", "einheit": "kWh",
            "betriebsart": "heizen",
            # ⚠ **Zwei Bedingungen verschiedener Härte** — der Fall, für den
            # `weich` die Schlüssel nennt statt ein Bool zu sein:
            # `getrennte_strommessung` ist **hart** (ohne Kennzeichen gibt es
            # die getrennte Achse nicht), `!brauchwasser` ist **weich** (eine
            # Brauchwasser-WP heizt typischerweise nicht — wer doch einen
            # Heizzähler hat, ordnet ihn unter „Weitere Größen erfassen" zu).
            "bedingung": ["getrennte_strommessung", "!brauchwasser"],
            "weich": ("brauchwasser",),
            "csv_suffix": "Strom_Heizen_kWh",
            "hinweis": "Elektrische Energie für den Heizbetrieb (kWh, kumulativ oder Tagessensor). Nur bei getrennter Strommessung.",
        },
        {
            "feld": "strom_warmwasser_kwh", "label": "Strom Warmwasser", "einheit": "kWh",
            "betriebsart": "warmwasser",
            # B5 (Entscheid Gernot 2026-08-22) — **die zweite Hälfte von N-304.**
            # Dort bekam `warmwasser_kwh` sein `!luft_luft`, weil eine
            # Split-Klimaanlage keinen Warmwasserkreis hat. Für den zugehörigen
            # STROM galt derselbe Satz und stand trotzdem nicht da: das Feld
            # wurde einer Klimaanlage mit getrennter Strommessung weiter
            # angeboten, und der Daten-Checker verlangte es unter dem Label
            # „Strom Heizen/Warmwasser".
            #
            # ⚠ **Zwei Bedingungen, nicht eine** — deshalb die Liste (UND, siehe
            # `bedingung_erfuellt`): `getrennte_strommessung` sagt, ob die Achse
            # überhaupt getrennt erfasst wird, `!luft_luft`, ob es die zweite
            # Seite der Achse an diesem Gerät gibt. Vorher konnte die Auswertung
            # nur eine Bedingung tragen — genau daran ist N-304 hier hängen
            # geblieben.
            #
            # `strom_heizen_kwh` bleibt bewusst OHNE `!luft_luft`: die
            # Heiz-Achse existiert an einer Klimaanlage sehr wohl (dieselbe
            # Trennlinie wie bei `heizenergie_kwh` in N-304).
            "bedingung": ["getrennte_strommessung", "!luft_luft"],
            "csv_suffix": "Strom_Warmwasser_kWh",
            "hinweis": "Elektrische Energie für die Warmwasserbereitung (kWh, kumulativ oder Tagessensor). Nur bei getrennter Strommessung.",
        },
        # Immer vorhanden:
        # #120: Wording-Schaerfung — abgegebene thermische Waerme, nicht Strom.
        # CSV-Suffix bleibt fuer Backwards-Kompat unveraendert.
        {
            "feld": "heizenergie_kwh", "label": "Heizwärme", "einheit": "kWh",
            "betriebsart": "heizen",
            # Eine Brauchwasser-WP gibt keine Heizwärme ab (SOLL §2.1/A6).
            # **Weich, nicht hart:** die Bauart ist eine Anwender-Angabe, und
            # ein Gerät, das doch beides kann, soll seinen Zähler behalten
            # dürfen. Die Warmwasser-Achse daneben bleibt hart erwartet.
            "bedingung": "!brauchwasser",
            "weich": ("brauchwasser",),
            "csv_suffix": "Heizung_kWh",
            "hinweis": "Abgegebene Heizwärme (thermisch, NICHT Strom!) in kWh, kumulativ oder Tagessensor. Ohne Wärmemengenzähler aus Stromverbrauch × JAZ berechnet.",
        },
        {
            # #120-Schaerfung, zweite Haelfte (01.09.2026, dietmar1968 T89667 #283).
            # `heizenergie_kwh` bekam mit #120 ausdruecklich "abgegebene thermische
            # Waerme, nicht Strom" ins LABEL — dieses Schwesterfeld blieb bei
            # "Warmwasser" stehen. Das Label ist die einzige Beschriftung, die
            # die Custom-Import-Zuordnung zeigt (`custom_import/analyze.py` baut
            # die Option aus `label` + Einheit), und genau dort ordnete ein
            # Melder eine Umgebungswaerme-Spalte auf dieses Feld zu. Bei
            # "Heizwaerme" daneben ist ihm das nicht passiert.
            # CSV-Suffix bleibt unveraendert — wie bei #120.
            "feld": "warmwasser_kwh", "label": "Warmwasser-Wärme", "einheit": "kWh",
            "betriebsart": "warmwasser",
            "csv_suffix": "Warmwasser_kWh",
            # N-304: **eine Split-Klimaanlage hat keinen Warmwasserkreis.** Das
            # Feld war dort nicht nur überflüssig, sondern schädlich: es fließt
            # in dieselbe Summe `wp_waerme` wie die Heizwärme
            # (`imd_monatsaggregat`, D1) und speist damit `gas_kosten_altanlage`
            # und die CO₂-Bilanz — ein gefüllter Wert erzeugt an einem Gerät
            # ohne Warmwasserbereitung eine **erfundene Ersparnis**.
            #
            # ⚠ `heizenergie_kwh` bleibt bewusst OHNE diese Bedingung: eine
            # Klimaanlage gibt sehr wohl Wärme ab, und genau daran hängen die
            # Gas- und CO₂-Ersparnis, die vor dem #263-Konzept ganz fehlten
            # (Gernot, 2026-08-21). Nur die Warmwasser-Achse gibt es nicht.
            #
            # Die Entscheidung selbst ist älter: `64826a40` (N-86, 16.08.) hat
            # eine Klimaanlage von der Heizwärme-PFLICHT befreit, weil „die
            # Größe am Gerät nicht existiert" — umgesetzt aber nur in
            # `get_feld_bedarf`, also auf der Zuordnungs-Fläche. Der
            # Monatsabschluss liest `get_felder_fuer_investition` und kannte
            # die Unterscheidung nicht. Genau das Muster, das jener Commit
            # selbst beklagt: „dieselbe Anlage, zwei Flächen, gegenteilige
            # Aussage."
            "bedingung": "!luft_luft",
            "hinweis": "Abgegebene Warmwasser-Wärme (thermisch) in kWh, kumulativ oder Tagessensor. Optional — misst EIN Zähler Heizung und Warmwasser zusammen, gehört sein Wert unter „Wärme gesamt“.",
        },
        {
            # N-391 — **der Ort für EINEN gemeinsamen Wärmemengenzähler.**
            #
            # ⛔ **Warum es das Feld bis zum 14.09.2026 nicht gab und was das
            # gekostet hat.** Eine Luft-Wasser-Wärmepumpe mit Umschaltventil hat
            # EINEN Vorlauf; der Wärmemengenzähler sitzt dort und misst Heizung
            # **und** Warmwasser. Wer so misst, trug seine Zahl mangels
            # Alternative unter *Heizwärme* ein (so stand es im Handbuch) — und
            # bei getrennter Strommessung (F5) rechnete eedc daraus
            # `Gesamtwärme ÷ Heizstrom`: gemessen **5,0** statt 3,0, ohne
            # jeden Grund daneben. Eine Zahl, die gut aussieht und nichts misst.
            #
            # ⭐ **Der LESE-Vertrag stand schon** (D1,
            # `waermepumpe_kennzahl.waerme_gesamt_kwh`, seit 26.08.): „Liegt eine
            # gemessene Gesamtwärme vor, gilt sie. Sonst ist die Wärme die Summe
            # ihrer beiden Achsen." Es fehlte allein der **Erfassungsweg** —
            # ohne Registry-Eintrag gibt es kein Formularfeld, keinen
            # Zuordnungs-Slot und keinen `csv_suffix`.
            #
            # ⚠ **Keine `bedingung`** (Entscheid 14.09.): Die Bilanzgröße gibt es
            # an jedem Gerät, wie `stromverbrauch_kwh` auf der Stromseite. Sie an
            # eine Bauart zu binden wäre die Bauform, die R1 abgelöst hat — was
            # ein Gerät liefern kann, sagt der zugeordnete Zähler.
            #
            # ⭐ **Und die Vorrangregel ist seit WK-16d dieselbe wie auf der
            # Stromseite:** Gesamtwert ⇒ Menge, Aufteilung ⇒ daneben, Rest ⇒
            # *nicht aufgeteilt* (K1/K5). ⛔ Bis zum 14.09.2026 stand hier das
            # Gegenteil — *„auf der Stromseite gewinnt die vollständige feine
            # Aufteilung, weil `getrennte_strommessung` erklärt, dass die zwei
            # Zähler zusammen das Ganze sind"*. Das Kennzeichen erklärt, dass die
            # zwei Zähler **Summanden** sind; dass sie zusammen **alles** messen,
            # erklärt es nicht (Standby, Steuerung, Umwälzpumpen). Die beiden
            # Seiten sagen jetzt denselben Satz.
            "feld": "waerme_kwh", "label": "Wärme gesamt", "einheit": "kWh",
            "betriebsart": WP_BETRIEBSART_GERAET,
            "csv_suffix": "Waerme_Gesamt_kWh",
            "hinweis": "Abgegebene Wärme GESAMT (thermisch, NICHT Strom!) in kWh, kumulativ oder Tagessensor — für EINEN Wärmemengenzähler, der Heizung und Warmwasser zusammen misst. Wer getrennte Zähler hat, lässt das Feld leer. Trägt hier ein Wert, gilt er als die Wärme des Geräts; Heizwärme und Warmwasser-Wärme stehen dann nur noch als Aufteilung daneben.",
        },
        {
            # P-433-3 S2 (#432, E-P3-4): der **Heizstab-Zähler** — Strom, den die Zusatz-/Notheizung des Geräts
            # verbraucht hat. Konvention **H-B** (Konzept Wärme/Klima §5.7): der Heizstab hängt HINTER dem
            # WP-Zähler, sein Strom steckt also schon in „Stromverbrauch" und seine Wärme im Wärmemengenzähler.
            # Dieses Feld ist deshalb eine **Teilmenge** des Gerätestroms und kein Summand — es trägt keinen
            # Bilanzbeitrag (`_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG`, kein `_categorize_counter`) und ändert weder
            # Stromverbrauch noch Ersparnis, CO₂, Community oder HA-Sensoren. Gelesen wird es allein für die
            # Ausweis-Zahl „Arbeitszahl ohne Zusatzheizung" (bis N-882 „AZ …") neben der Arbeitszahl (B2: nur mit Zähler, nie aus der
            # Leistung hochgerechnet). Keine Bedingung: an jeder Wärmepumpe zuordenbar (B1/P13).
            "feld": "heizstab_strom_kwh", "label": "Strom Zusatzheizung", "einheit": "kWh",
            "betriebsart": WP_BETRIEBSART_GERAET,
            "csv_suffix": "Strom_Zusatzheizung_kWh",
            "hinweis": (
                "Strom, den der Heizstab bzw. die Zusatz- oder Notheizung dieses Geräts verbraucht hat (kWh, "
                "kumulativer Zähler). Optional. Gemeint ist ein Heizstab HINTER dem Stromzähler der Wärmepumpe: "
                "sein Strom steckt schon im Stromverbrauch und wird nie dazugezählt. eedc zeigt damit neben der "
                "Arbeitszahl eine zweite Zahl „Arbeitszahl ohne Zusatzheizung“ (Heizstab mit Wirkungsgrad 1 aus Wärme und "
                "Strom herausgerechnet). Hat der Heizstab einen eigenen Zähler am Hausnetz, gehört er als "
                "Sonstiger Verbraucher erfasst, nicht hierher. Liefert das Gerät nur eine Leistung (W), bildet in "
                "Home Assistant der Helfer „Integral“ (Riemann-Summe) daraus einen Zähler; ein Tageszähler "
                "(Utility Meter mit täglichem Reset) ist kein kumulativer Zähler."
            ),
        },
        {
            # N-770 (Bauplan `bauplan-n770-wp-tarif-netzbezug.md` F1, 30.10.2026): der **Netzbezug zum WP-Tarif** —
            # die Menge, die der Versorger zum eigenen Wärmepumpen-Tarif abrechnet. Eine **Teilmenge** des Gerätestroms
            # (S = PV-Anteil P + Netzanteil N) wie der Heizstab: kein Bilanzbeitrag (`_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG`),
            # keine Mengenart (`WP_TEILMENGE_OHNE_MENGENART`). Gelesen von der Stromrechnung ((Netzbezug − N) × Haushalt
            # + N × WP-Tarif) und der Eigenverbrauchs-Ersparnis (P = S − N zum WP-Tarif) — `monats_fakten/tarif.py::
            # komponenten_anteile`. `tarif_verwendung` (F1): auf der Datenquellen-Fläche in der ersten Reihe nur mit
            # eigenem WP-Tarif, sonst hinter «Weitere Größen erfassen» (`routes/datenquellen.py`).
            "feld": "netzbezug_eigener_tarif_kwh", "label": "Netzbezug zum WP-Tarif", "einheit": "kWh",
            "betriebsart": WP_BETRIEBSART_GERAET,
            "csv_suffix": "Netzbezug_WP_Tarif_kWh",
            "tarif_verwendung": "waermepumpe",
            "hinweis": (
                "Die Menge, die dein Versorger zum Wärmepumpen-Tarif abrechnet (kWh, kumulativer Zähler). Optional — "
                "nur mit eigenem Wärmepumpen-Tarif wirksam. Zählerkaskade (Z1 am Netzanschluss, Z2 für Haus und PV, "
                "Wärmepumpe dazwischen): Z1-Bezug minus Z2-Bezug, als Template-Sensor mit state_class „total“ (nicht "
                "„total_increasing“). Eigener Zähler, der nicht hinter der PV hängt: derselbe Sensor wie "
                "„Stromverbrauch“. eedc rechnet damit die Stromrechnung mit beiden Tarifen und bewertet den PV-Anteil "
                "der Wärmepumpe zum Wärmepumpen-Tarif."
            ),
        },
        # #263 — GEMESSENER Verbrauch je Betriebsart (Split-Klimaanlage).
        # Erzeugt aus dem Kanon (`core/betriebsmodus.py`), siehe
        # `_betriebsart_felder` unter dieser Tabelle.
        *_BETRIEBSART_FELDER,
    ],

    "e-auto": [
        # E-15/E-19 Satz 5 (Stufe 2b, 15.12.2026): beim Plug-in-Hybrid heißt das Feld «Elektrisch gefahrene km» — eedc rechnet
        # mit ihm wie beim Elektroauto (E-16); dass der Sensor nur elektrische km zählen darf, steht als Text am Feld, nicht als
        # Befund (der Daten-Checker kennt kein Quittieren). Ein Gastfahrzeug hat keine km (Geräteklasse `gastfahrzeug`).
        {
            "feld": "km_gefahren", "label": "Gefahrene km", "einheit": "km",
            "placeholder": "z.B. 1200",
            "csv_suffix": "km",
            "bedingung": "!gastfahrzeug",
            "label_wenn": {"plug_in_hybrid": "Elektrisch gefahrene km"},
            "hinweis": (
                "Gefahrene Kilometer im Monat — kumulativer km-Zähler (Auto-Integration/OBD) oder Tagessensor, sonst "
                "manuell. Beim Plug-in-Hybrid nur die elektrisch gefahrenen Kilometer: ein zugeordneter Sensor darf nur "
                "sie zählen, nicht den Kilometerstand des Fahrzeugs."
            ),
        },
        # #407 (8ear): der TACHOSTAND als Handeingabe — das Zählerstand-Modell
        # aus #377 auf das Auto übertragen: eedc führt den Stand, die einzige
        # Rechnung darauf ist Ende − Anfang, und die landet als Vorschlag auf
        # „Gefahrene km" (`vorschlag_service._get_berechnete_werte`). Das Feld
        # darüber bleibt unverändert die MENGE — alle Leser (Effizienz, Benzin-
        # Vergleich, HA-Export, Community) lesen weiter nur `km_gefahren`.
        #
        # `stand: True` — eine Bestandsgröße, keine Menge (kein Vormonats-/
        # Durchschnitts-Vorschlag: ein Tachostand hat keinen Mittelwert, s.
        # `ist_stand_feld`). `nur_manuell` — der SENSOR-Weg existiert schon:
        # ein Kilometerstand-Sensor gehört auf `km_gefahren`, dort bildet die
        # HA-Statistik bzw. die MQTT-Reihe (#396) die Differenz selbst. Ein
        # zweiter Sensor-Slot für denselben Stand wäre Doppelerfassung.
        # ⛔ Kein Parameter „Kilometerstand bei Anschaffung": der erste Monat
        # hat keinen Anfang, und das Modell weist eine fehlende Anfangsmessung
        # aus (`anfang_vollstaendig`), statt sie zu erfinden.
        {
            "feld": "km_stand", "label": "Tachostand", "einheit": "km",
            "placeholder": "z.B. 45230",
            "csv_suffix": "Tachostand",
            "stand": True,
            "nur_manuell": True,
            # E-19 Satz 5 (Stufe 2b): der Tachostand zählt alle Kilometer — beim Plug-in-Hybrid ist er erweitert (nur mit
            # gespeichertem Wert sichtbar, kein Vorschlag daraus), beim Gastfahrzeug gibt es ihn nicht.
            "bedingung": ["!gastfahrzeug", "!plug_in_hybrid"],
            "weich": ("plug_in_hybrid",),
            "hinweis": (
                "Kilometerstand am Monatsende, wie er im Auto steht. eedc rechnet "
                "daraus die gefahrenen Kilometer (Stand dieses Monats minus Stand des "
                "Vormonats) und schlägt sie oben vor. Nur für die Handeingabe — ein "
                "Kilometerstand-Sensor gehört auf „Gefahrene km“, dort bildet eedc die "
                "Differenz selbst."
            ),
        },
        {
            "feld": "verbrauch_kwh", "label": "Verbrauch", "einheit": "kWh",
            "placeholder": "z.B. 216",
            "csv_suffix": "Verbrauch_kWh",
            "bedingung": "!gastfahrzeug",  # E-15: kein Fahrverbrauch am Gastfahrzeug
            "hinweis": "Kumulativer kWh-Zähler des gefahrenen Energieverbrauchs (zählt fortlaufend hoch, Tagessensor geht auch) — der reine Fahrverbrauch, NICHT pro Fahrt und NICHT kWh/100 km. eedc errechnet daraus mit den km die Effizienz. Optional: fehlt der Wert, nähert eedc die kWh/100 km aus der geladenen Energie an (inkl. Ladeverluste).",
        },
        # ⭐ N-555 Stufe 2 (Konzept Heimladung/Fahrverbrauch, Regel 2 + 8): die Wallbox ist die SUMME
        # (Regel 0); ein Auto, dem die Ladeseite eine eigene Zahl zuordnet, trägt sie, die Wallbox den Rest
        # (Regel 2). Hier stand bis 26.09.2026 `bedingung_anlage: keine_wallbox` (Phase 2a). Nur ein
        # Dienstwagen neben einer dienstlichen Wallbox in Betrieb bekommt die Felder nicht (Regel 3).
        # ⛔ **E-14 (Gernot 13./14./15.12.2026):** «Heim: PV» und «Heim: Netz» am PRIVATEN E-Auto sind keine
        # Eingabefelder mehr — die Registry behält sie (gespeicherte Werte, Dienstwagen E-6, CSV-Import alter
        # Dateien); welche Fläche sie wo nicht anbietet, entscheidet `heimladung.pv_netz_ohne_eingabe`.
        {
            "feld": "ladung_pv_kwh", "label": "Heim: PV", "einheit": "kWh",
            "placeholder": "z.B. 130",
            "csv_suffix": "Ladung_PV_kWh",
            "bedingung_anlage": "keine_dienstliche_wallbox",
            "hinweis": "Nur am Dienstwagen: zu Hause aus PV in dieses Auto geladene Energie, wie die Ladeseite sie diesem Auto zuordnet (kWh, kumulativ oder Tagessensor). Am privaten E-Auto kein Eingabefeld — den PV-Teil führt die Wallbox („Ladung PV“).",
        },
        {
            "feld": "ladung_netz_kwh", "label": "Heim: Netz", "einheit": "kWh",
            "placeholder": "z.B. 50",
            "csv_suffix": "Ladung_Netz_kWh",
            "bedingung_anlage": "keine_dienstliche_wallbox",  # s. ladung_pv_kwh
            "hinweis": "Nur am Dienstwagen: zu Hause aus dem Netz in dieses Auto geladene Energie, wie die Ladeseite sie diesem Auto zuordnet (kWh, kumulativ oder Tagessensor). Am privaten E-Auto kein Eingabefeld — den PV-Teil führt die Wallbox („Ladung PV“).",
        },
        # N-555 Stufe 2 (E5, Fable-Runde 7): „Heim: gesamt" liegt auf dem BESTEHENDEN Schlüssel `ladung_kwh` —
        # er ist in allen Pfaden schon die Gesamt-Heimladung des Autos (Kategorie, Tages-/Stundenauswahl,
        # Heimlade-Felder, MQTT, Snapshot). Ein Wert mit Herkunft `legacy:unknown` oder ohne Herkunft ist der ALTE
        # Gesamtwert und zählt nur ohne Wallbox (Lesezeit-Regel, `field_definitions/heimladung.py::ist_heim_gesamt`);
        # kein Bestand wird angefasst. E-4b (Gernot 13./15.12.2026): die Zahl, die die Ladeseite diesem Auto
        # zuordnet (Zähler je Ladekarte, evcc „Ladevorgänge: Energie [Fzg.]") — geteilt mit dem PV-Anteil der
        # Wallbox im Monat, ohne Wallbox abgeleitet (BERECHNUNGEN «Heimladung und Fahrverbrauch», Regel 2).
        {
            "feld": "ladung_kwh", "label": "Heim: gesamt", "einheit": "kWh",
            "placeholder": "z.B. 180",
            "csv_suffix": "Ladung_Heim_kWh",
            "bedingung_anlage": "keine_dienstliche_wallbox",  # s. ladung_pv_kwh
            "hinweis": "Zu Hause in dieses Auto geladene Energie – die Zahl, die Wallbox oder evcc diesem Auto zuordnen (Zähler je Ladekarte, Fahrzeug-Zähler). Die Wallbox trägt den Rest. Geteilt wird mit dem PV-Anteil der Wallbox (ohne Wallbox mit dem PV-Anteil des Tages).",
        },
        {
            "feld": "ladung_extern_kwh", "label": "Extern", "einheit": "kWh",
            "placeholder": "z.B. 36",
            "csv_suffix": "Ladung_Extern_kWh",
            "bedingung": "!gastfahrzeug",  # E-15: ein Gastfahrzeug führt nur «Heim: gesamt»
            "hinweis": "Unterwegs geladene Energie (Autobahn, Arbeit) in kWh. Meist manuell im Monatsabschluss. Optional.",
        },
        {
            "feld": "ladung_extern_euro", "label": "Extern Kosten", "einheit": "€",
            "placeholder": "z.B. 18.00",
            "csv_suffix": "Ladung_Extern_Euro",
            "bedingung": "!gastfahrzeug",
            "hinweis": "Kosten der externen Ladung (€). Manuell. Optional.",
        },
        # Konditionell — nur wenn v2h_faehig=true oder nutzt_v2h=true:
        {
            "feld": "v2h_entladung_kwh", "label": "V2H Entladung", "einheit": "kWh",
            "bedingung": "v2h_faehig",
            "placeholder": "z.B. 25",
            "csv_suffix": "V2H_kWh",
            "hinweis": "Vehicle-to-Home zurück ins Haus gespeiste Energie (kWh, kumulativ oder Tagessensor). Nur bei V2H-fähigem Fahrzeug. Optional.",
        },
    ],

    "wallbox": [
        {
            "feld": "ladung_kwh", "label": "Ladung gesamt", "einheit": "kWh",
            "placeholder": "z.B. 200",
            "csv_suffix": "Ladung_kWh",
            "hinweis": "Gesamte von der Wallbox abgegebene Ladeenergie (kWh, kumulativer Zähler oder Tagessensor). Die Quelle der Heimladung — den Zähler hier zuordnen, nicht am E-Auto.",
        },
        {
            "feld": "ladung_pv_kwh", "label": "Ladung PV", "einheit": "kWh",
            "placeholder": "z.B. 80",
            "csv_suffix": "Ladung_PV_kWh",
            "hinweis": "PV-Anteil der Wallbox-Ladung (kWh, kumulativ oder Tagessensor). Optional — manche Wallboxen messen das separat.",
        },
        {
            "feld": "ladevorgaenge", "label": "Ladevorgänge", "einheit": "",
            "placeholder": "z.B. 12",
            "csv_suffix": "Ladevorgaenge",
            "typ": "int",
            "hinweis": "Anzahl der Ladevorgänge (kumulativer Zähler oder Tagessensor). Optional.",
        },
        {
            # N-771 (Bauplan N-770 F8): dieselbe Bauform wie an der Wärmepumpe — die Menge, die der Versorger zum
            # eigenen Wallbox-Tarif abrechnet; Teilmenge der Ladung, kein Bilanzbeitrag. Gelesen allein von der
            # Stromrechnung ((Netzbezug − N) × Haushalt + N × Wallbox-Tarif); die E-Mob-Ersparnis bleibt (F8).
            "feld": "netzbezug_eigener_tarif_kwh", "label": "Netzbezug zum Wallbox-Tarif", "einheit": "kWh",
            "csv_suffix": "Netzbezug_Wallbox_Tarif_kWh",
            "tarif_verwendung": "wallbox",
            "hinweis": (
                "Die Menge, die dein Versorger zum Wallbox-Tarif abrechnet (kWh, kumulativer Zähler). Optional — nur "
                "mit eigenem Wallbox-Tarif wirksam. Zählerkaskade: Bezug des Zählers am Netzanschluss minus Bezug des "
                "Haus-Zählers, als Template-Sensor mit state_class „total“. eedc rechnet damit die Stromrechnung mit "
                "beiden Tarifen."
            ),
        },
    ],

    # N-266: Hängen `pv-module` unter dem Balkonkraftwerk (seit 2026-08-17
    # möglich, damit zwei Module über Eck zwei Ausrichtungen tragen können),
    # dann wird `pv_erzeugung_kwh` zum **Aggregat seiner Kinder** — genau die
    # Rolle, die `Monatsdaten.pv_erzeugung_kwh` für die ganze Anlage hat: die
    # gemessenen Modulwerte gewinnen, das Aggregat füllt nur deren Lücken
    # (ADR-002/**P7**, aufgelöst in `services/pv_monatswerte.py`).
    #
    # ⛔ **Bewusst NICHT das `nur_manuell`-Muster des BKW-Akkus zwei Felder
    # weiter unten**, obwohl der Auftrag es als Blaupause vorsah. Beim Akku ist
    # der Kind-Weg strikt reicher (Live-Leistung, SoC, Energiefluss, Zählerpfad)
    # — das eigene Feld kennt nur einen Monatswert, es zu sperren verliert
    # nichts. Hier ist es umgekehrt: der Wechselrichter des BKW ist oft der
    # **einzige** Zähler, den es gibt, und die Module darunter haben gar keinen
    # eigenen Sensor. Das Feld zu sperren hätte dem Melder-Fall (ein Set, zwei
    # Ausrichtungen, ein Sensor) jede Erfassung genommen. Also bleibt es
    # vollständig zuordenbar; die Doppelzählung verhindert die **Leserichtung**,
    # nicht ein Erfassungsverbot.
    "balkonkraftwerk": [
        {
            "feld": "pv_erzeugung_kwh", "label": "Erzeugung", "einheit": "kWh",
            "csv_suffix": "Erzeugung_kWh",
            "csv_suffix_alt": "kWh",  # Rückwärtskompatibilität
            "aggregiert_in": "pv_erzeugung_sum",
            "hinweis": "Kumulativer kWh-Zähler (oder Tagessensor) der BKW-Erzeugung vom Wechselrichter. Immer ≥ 0. Sind dem Balkonkraftwerk PV-Module zugeordnet, gilt dieser Wert als deren Gesamtsumme: eigene Modulwerte haben Vorrang, dieser hier füllt die Lücken.",
        },
        {
            "feld": "eigenverbrauch_kwh", "label": "Eigenverbrauch", "einheit": "kWh",
            "csv_suffix": "Eigenverbrauch_kWh",
            "hinweis": "Direkt im Haushalt verbrauchte BKW-Erzeugung (kWh, kumulativ oder Tagessensor). Optional — leer lassen: eedc leitet den Eigenverbrauch aus der Bilanz am Hauszähler ab. Nur eintragen, wenn für den Monat keine Erzeugung vorliegt.",
        },
        # Konditionell — nur wenn hat_speicher=true. ALTBESTAND, `nur_manuell`:
        # Der Kanon für einen BKW-Akku ist seit 2026-07-31 die **eigene
        # Speicher-Investition mit Parent Balkonkraftwerk** (Weg A) — die trägt
        # Live-Leistung, SoC, Energiefluss-Knoten und Zählerpfad, während diese
        # beiden Felder nur einen Monatswert kennen. Sie bleiben erfassbar,
        # damit gepflegte Werte lesbar bleiben, sind aber nicht mehr
        # **zuordenbar**: kein Sensor, kein MQTT-Topic. Wer sie gepflegt hat,
        # wird vom Daten-Checker auf Weg A gewiesen (`daten_checker/stammdaten.py`).
        {
            "feld": "speicher_ladung_kwh", "label": "Speicher Ladung", "einheit": "kWh",
            "bedingung": "hat_speicher",
            "nur_manuell": True,
            "csv_suffix": "Speicher_Ladung_kWh",
            "aggregiert_in": "batterie_ladung_sum",
            "hinweis": "In den BKW-Akku geladene Energie (kWh). Nur manuell oder per Import — für Sensor-/MQTT-Zuordnung den Akku als eigene Speicher-Investition mit Parent Balkonkraftwerk erfassen.",
        },
        {
            "feld": "speicher_entladung_kwh", "label": "Speicher Entladung", "einheit": "kWh",
            "bedingung": "hat_speicher",
            "nur_manuell": True,
            "csv_suffix": "Speicher_Entladung_kWh",
            "aggregiert_in": "batterie_entladung_sum",
            "hinweis": "Aus dem BKW-Akku entladene Energie (kWh). Nur manuell oder per Import — für Sensor-/MQTT-Zuordnung den Akku als eigene Speicher-Investition mit Parent Balkonkraftwerk erfassen.",
        },
    ],

    # Sonstiges: Felder hängen von der Kategorie ab (via get_felder_fuer_sonstiges)
    "sonstiges": {
        "erzeuger": [
            {
                "feld": "erzeugung_kwh", "label": "Erzeugung", "einheit": "kWh",
                "csv_suffix": "Erzeugung_kWh",
                "aggregiert_in": "pv_erzeugung_sum",
                "hinweis": "Erzeugte Energie (z. B. BHKW, Windrad) in kWh, kumulativer Zähler oder Tagessensor. Zählt wie PV-Strom hinter dem Hauszähler in Eigenverbrauch und Autarkie.",
            },
            {
                "feld": "eigenverbrauch_kwh", "label": "Eigenverbrauch", "einheit": "kWh",
                "csv_suffix": "Eigenverbrauch_kWh",
                "hinweis": "Direkt selbst verbrauchter Anteil der Erzeugung (kWh, kumulativ oder Tagessensor). Optional.",
            },
            {
                "feld": "einspeisung_kwh", "label": "Einspeisung", "einheit": "kWh",
                "csv_suffix": "Einspeisung_kWh",
                "hinweis": "Ins Netz eingespeister Anteil der Erzeugung (kWh, kumulativ oder Tagessensor). Optional.",
            },
            # Konzept-Wirtschaftlichkeit §9 Weg 2 (Bauschritt 9): eedc kennt
            # genau EINEN Einspeisesatz je Anlage (`Strompreis.anlage_id`). Wer
            # einen zweiten Erzeuger mit eigenem Vergütungssatz betreibt, kann
            # dessen Erlös deshalb nicht von eedc ausrechnen lassen — wohl aber
            # von Home Assistant: ein Template-Sensor kennt beide Sätze und
            # liefert den Betrag monatsgenau. Damit entfällt der geschätzte
            # Jahresbetrag aus §8/1 für diesen Fall.
            #
            # ⚠ KEIN Abzug von der Anlagen-Bewertung (Entscheid Maintainer,
            # 2026-08-10): zwei Vergütungssätze bedeuten zwei Messungen — sonst
            # könnte der Netzbetreiber nicht abrechnen. In den Anlagen-
            # Einspeisezähler gehört ohnehin nur die zum Anlagentarif vergütete
            # Menge; dieser Betrag kommt zusätzlich dazu. Der Hinweis sagt das.
            {
                "feld": "einspeise_erloes_euro", "label": "Einspeise-Erlös", "einheit": "€",
                "placeholder": "z. B. 42.30",
                "csv_suffix": "Einspeise_Erloes_Euro",
                "hinweis": (
                    "Erlös DIESES Erzeugers in € — für einen eigenen Einspeisetarif, "
                    "den eedc nicht kennen kann (es gibt einen Satz je Anlage). Am besten "
                    "als kumulativer Helfer-Sensor aus Home Assistant (state_class "
                    "total, device_class monetary), dann wird der Wert im "
                    "Monatsabschluss vorgeschlagen. Wichtig: In den Anlagen-Einspeisezähler "
                    "gehört nur die Menge, die zum Anlagentarif abgerechnet wird — dieser "
                    "Betrag kommt zusätzlich dazu."
                ),
            },
        ],
        "verbraucher": [
            {
                "feld": "verbrauch_sonstig_kwh", "label": "Verbrauch", "einheit": "kWh",
                "csv_suffix": "Verbrauch_kWh",
                "hinweis": "Verbrauchte Energie (z. B. Sauna, Pool) in kWh, kumulativer Zähler oder Tagessensor.",
            },
            {
                "feld": "bezug_pv_kwh", "label": "davon PV", "einheit": "kWh",
                "csv_suffix": "Bezug_PV_kWh",
                "hinweis": "PV-gedeckter Anteil des Verbrauchs (kWh, kumulativ oder Tagessensor). Optional.",
            },
            {
                "feld": "bezug_netz_kwh", "label": "davon Netz", "einheit": "kWh",
                "csv_suffix": "Bezug_Netz_kWh",
                "hinweis": "Netz-gedeckter Anteil des Verbrauchs (kWh, kumulativ oder Tagessensor). Optional.",
            },
        ],
        # Abgabe an Dritte — der dritte Weg der Netzpunkt-Bilanz (KONZEPT-
        # WIRTSCHAFTLICHKEITSRECHNUNG §9.2, Entscheid 05.09.2026, #402/N-378).
        # Mieterstrom, Allgemeinstrom, Nachbarhaus: Energie, die das Haus hinter
        # dem Hausanschluss verlässt, ohne Eigenverbrauch und ohne Netz-
        # Einspeisung zu sein. Die Menge ist ein ZÄHLER an der Übergabestelle —
        # gemessen, nie geschätzt; ohne Zähler bleibt die Handbuch-Grenze.
        "abgabe": [
            {
                "feld": "abgabe_kwh", "label": "Abgabe", "einheit": "kWh",
                "csv_suffix": "Abgabe_kWh",
                "hinweis": (
                    "An Dritte abgegebene Energie (Mieterstrom, Allgemeinstrom, "
                    "Nachbarhaus) in kWh — Zähler an der Übergabestelle, kumulativ "
                    "oder Tagessensor. eedc zieht sie vom Eigenverbrauch ab; sie ist "
                    "weder Eigenverbrauch noch Netz-Einspeisung."
                ),
            },
            {
                "feld": "einspeise_erloes_euro", "label": "Erlös", "einheit": "€",
                "placeholder": "z. B. 42.30",
                "csv_suffix": "Erloes_Euro",
                "hinweis": (
                    "Erlös aus der Abgabe in € (eigener Satz, den eedc nicht kennen "
                    "kann). Am besten als kumulativer Helfer-Sensor aus Home Assistant; "
                    "die Abrechnung an die Abnehmer ist nicht Sache von eedc."
                ),
            },
        ],
        "speicher": [
            # Hinweis: cockpit/komponenten.py liest erzeugung_kwh/verbrauch_sonstig_kwh
            # für Sonstiges-Speicher — diese Feldnamen sind bindend.
            {
                "feld": "erzeugung_kwh", "label": "Erzeugung/Entladung", "einheit": "kWh",
                "csv_suffix": "Erzeugung_kWh",
                "aggregiert_in": "batterie_entladung_sum",
                "hinweis": "Aus dem Speicher entladene Energie (kWh, kumulativer Zähler oder Tagessensor).",
            },
            {
                "feld": "verbrauch_sonstig_kwh", "label": "Verbrauch/Ladung", "einheit": "kWh",
                "csv_suffix": "Verbrauch_kWh",
                "aggregiert_in": "batterie_ladung_sum",
                "hinweis": "In den Speicher geladene Energie (kWh, kumulativer Zähler oder Tagessensor).",
            },
        ],
        # #377 / N-294 — Verbrauchszähler für Gas, Öl, Wasser: **erfassen und
        # anzeigen, nicht bewerten.** Die Kategorie führt genau EINEN Wert, den
        # **Zählerstand**; die einzige Rechnung darauf ist `Ende − Anfang` des
        # betrachteten Fensters. Die Einheit hängt am **Gerät**
        # (`zaehler_einheit`), nicht am Feld — deshalb steht hier `""`.
        #
        # ⚑ **Die leere Einheit IST die Sicherung, nicht eine Auslassung.**
        # `einheit_klasse("")` ist `None` (s. u.) ⇒ das Feld kann strukturell
        # nie als Energie gelesen werden: es fällt aus
        # `kumulative_zaehler_felder_je_typ()` heraus, aus der Energiebilanz,
        # aus Autarkie/Eigenverbrauch, aus dem Community-Datensatz. Wer hier
        # „m³" oder gar „kWh" einträgt — auch „nur der Klarheit halber" —,
        # hebt genau diesen Schutz auf und lässt Gas in die Strombilanz laufen.
        # Die Anzeige-Einheit kommt aus `einheit_fuer(feld, investition)`.
        "zaehler": [
            {
                "feld": "zaehlerstand", "label": "Zählerstand", "einheit": "",
                "einheit_je_geraet": "zaehler_einheit",
                "csv_suffix": "Zaehlerstand",
                # ⚑ **`stand: True` — der Marker, an dem F-58 hing** (dietmar1968,
                # T89667 #185, 21.08.2026). Der stündliche Snapshot-Job holte den
                # Wert wie jeden anderen Zähler über `get_value_at`, und das nimmt
                # bei `has_sum` **ausschließlich HAs `sum`**: die reset-bereinigte
                # **Verbrauchssumme seit Aufzeichnungsbeginn**. Für einen
                # Energiezähler ist das richtig und ausdrücklich so entschieden
                # (v3.25.18 / #184) — für einen **Zählerstand** ist es die falsche
                # Größe. Sein Wasserzähler meldete 47,360 m³, eedc zeigte 90.
                #
                # Ein Zählerstand ist eine **Bestandsgröße**: die Zahl, die auf dem
                # Zähler steht. Sie kommt aus `state`, nie aus `sum`, und sie wird
                # **nicht umgerechnet** (§3 des Modells). Der Marker steht am Feld
                # und nicht als Liste in `snapshot/keys.py` — das war N-259, wo
                # genau so eine zweite Handliste auseinandergelaufen ist.
                "stand": True,
                "hinweis": (
                    "Der abgelesene Zählerstand — die Zahl, die auf dem Zähler steht "
                    "(Gas, Wasser, Heizöl …). eedc rechnet daraus nur die Differenz "
                    "zwischen Anfang und Ende des angezeigten Zeitraums; in "
                    "Energiebilanz, Autarkie, Wirtschaftlichkeit und CO₂ geht der Wert "
                    "bewusst nicht ein. Aus einem Sensor (stündlich) oder im "
                    "Monatsabschluss von Hand."
                ),
            },
        ],
    },
}

# =============================================================================
# Live-Felder pro Investitionstyp (Echtzeit: W, kW, %, °C)
#
# Diese Felder werden als MQTT-Topics und im Sensor-Mapping-Wizard verwendet.
# "key"     — MQTT-Topic-Suffix / Sensor-Mapping-Key
# "label"   — Anzeigename
# "einheit" — W, %, °C
# "bedingung" — optional, gleiche Semantik wie in INVESTITION_FELDER
# =============================================================================

# P-433-2b K1 (Überblick E-Mobilität, Bauplan E1): die Live-Felder für Zustand und Sitzung am Ladepunkt und am Fahrzeug.
# Gemeinsame Eigenschaften (`_EMOB_LIVE_BASIS`):
#   * `nur_live`   — K-1: der Wert wird live gelesen und **nicht gespeichert**; der Kanal-Katalog legt keinen Kanal an
#                    (Ausnahme-Klasse `nur_live_anzeige`), der MQTT-Snapshot schreibt kein Mittel mit.
#   * `erweitert`  — an keinem Gerät erwartet; die Datenquellen-Fläche stellt sie hinter «Weitere Größen erfassen», bis
#                    eine Quelle zugeordnet ist (R1).
#   * `abschnitt`  — Datenquellen-Abschnitt «Zustand & Sitzung» statt der Einheiten-Abschnitte (eine kWh der Sitzung
#                    ist kein Zähler der Energiebilanz).
# Ein Zustandsfeld trägt `zustand: True` (Weiche aller Live-Pfade, `ZUSTAND_LIVE_FELDER`) und `kanon` (Tabelle in
# `core/zustands_kanon.py`); `ha_domaenen` öffnet den HA-Picker für die Domains, in denen die belegten Integrationen
# den Zustand führen (evcc-Lademodus ist ein `select`, der Standort ein `device_tracker`).
_EMOB_LIVE_BASIS: dict = {"nur_live": True, "erweitert": True, "abschnitt": "zustand"}
# P-433-2b K3 (Bauplan K3 §1 K3-1, D5): die drei Zustände, deren **Anteil je Stunde** eedc mitschreibt (Karte «Betrieb
# heute»): `mitschrift: True` statt `nur_live` — gespeichert wird, was eedc selbst über Zeit baut (Leitsatz 7), nie der
# Momentwert. Kanal `zustand:inv:<id>:<feld>:<wert>` (`kanal/katalog.py`), abgeleitete Menge `MITSCHRIFT_LIVE_FELDER`
# (`karten.py`). `lademodus` (D7), die evcc-Rollen-Felder und das Textfeld bleiben `nur_live`.
_EMOB_MITSCHRIFT_BASIS: dict = {"mitschrift": True, "erweitert": True, "abschnitt": "zustand"}
_MITSCHRIFT_SATZ = (" Wird ab der Zuordnung stündlich mitgeschrieben (Karte «Betrieb heute», nicht rückwirkend).")

_WEG_B = ("Andere Integrationen über einen Template-Sensor in Home Assistant, der genau diese Wörter liefert "
          "(Werte-Tabelle am Feld und im Handbuch).")

_EMOB_LIVE_WALLBOX: list[dict] = [
    {"key": "ladezustand", "label": "Ladezustand", "einheit": "", "zustand": True, "kanon": "ladezustand",
     "ha_domaenen": ("sensor", "select", "input_select"), **_EMOB_MITSCHRIFT_BASIS,
     "hinweis": "Was am Ladepunkt gerade geschieht: kein Fahrzeug · verbunden · wartet · lädt · fertig · gesperrt · "
                "Fehler — ein Zustand, kein Messwert. Erscheint als Chip an der Wallbox im Überblick und an der "
                "Kachel im Energiefluss. Verstanden werden die Kanon-Wörter und die Werte des SMA EV Charger; über "
                "MQTT auch die go-eCharger-Codes 0–5. " + _WEG_B + _MITSCHRIFT_SATZ},
    {"key": "lademodus", "label": "Lademodus", "einheit": "", "zustand": True, "kanon": "lademodus",
     "ha_domaenen": ("sensor", "select", "input_select"), **_EMOB_LIVE_BASIS,
     "hinweis": "Lademodus der Steuerung: aus · PV · Smart · Schnell · Plan · Eco — steht im Chip hinter «Lädt» "
                "und «Wartet». Verstanden werden die Kanon-Wörter, evcc (`select.evcc_…_mode`) und der SMA EV "
                "Charger; über MQTT auch die go-eCharger-Codes. Eine Angabe der Steuerung, eedc bewertet sie nicht. "
                + _WEG_B},
    # P-433-2b K2a (Bauplan K2 §1 K2-3): die erste Feldart **Text** — `zustand: True` (alle Zustands-Weichen: kein
    # 5-s-Poller, Inbound-Zustands-Zweig, Gateway reicht Text weiter (K2b), kein Kanal) plus `text: True`
    # (`TEXT_LIVE_FELDER`): kein Kanon, keine Werte-Tabelle, kein Checker «fremder Wert»; ein leerer Text ist ein Wert
    # (Gast), kein fehlender.
    {"key": "fahrzeug_am_ladepunkt", "label": "Fahrzeug am Ladepunkt", "einheit": "", "zustand": True, "text": True,
     "ha_domaenen": ("select", "sensor", "input_text"), **_EMOB_LIVE_BASIS,
     "hinweis": "Name des Fahrzeugs, das die Steuerung am Ladepunkt erkennt (evcc `select.evcc_…_vehicle_name`, "
                "openWB «Angeschlossenes Fahrzeug») — ein Text, kein Messwert. Stimmt er mit der «Kennung in der "
                "Steuerung» eines E-Autos überein, nennt die Wallbox-Karte genau dieses Auto, auch bei mehreren "
                "Wallboxen. Leer heißt Gast, fehlend heißt nichts: meldet die Steuerung kein Fahrzeug (evcc `null`), "
                "während ein Auto verbunden ist oder lädt, zeigt die Karte «Gastfahrzeug». Ein leerer `input_text` "
                "in Home Assistant ist von «nicht verfügbar» nicht zu unterscheiden und gilt nicht als Gast."},
    # P-433-2b K2b Option A (Bauplan K2 §1 K2-7): evcc meldet den Ladepunkt in drei Binär-Sensoren statt in einem
    # Zustand. Drei Rollen-Felder mit dem Kanon an/aus (`core/zustands_kanon.py`); der Leser setzt daraus den
    # Ladezustand zusammen, **nur wenn kein gemessener `ladezustand` vorliegt** (`_kombiniere_option_a`).
    *({"key": _key, "label": _label, "einheit": "", "zustand": True, "kanon": _key,
       "ha_domaenen": ("binary_sensor", "sensor", "input_boolean"), **_EMOB_LIVE_BASIS,
       "hinweis": f"{_satz} Nur nötig ohne Ladezustand-Sensor: eedc setzt aus «verbunden», «lädt» und «freigegeben» "
                  "den Ladezustand-Chip zusammen (kein Fahrzeug · verbunden · wartet · lädt); ein zugeordneter "
                  "Ladezustand geht immer vor. Verstanden werden on/off (Home Assistant) und true/false (evcc über "
                  "MQTT); über MQTT auch 1/0."}
      for _key, _label, _satz in (
          ("evcc_verbunden", "evcc: Fahrzeug verbunden",
           "Ob ein Fahrzeug am Ladepunkt angesteckt ist (evcc `binary_sensor.evcc_…_connected`, MQTT `connected`)."),
          ("evcc_laedt", "evcc: lädt",
           "Ob gerade geladen wird (evcc `binary_sensor.evcc_…_charging`, MQTT `charging`)."),
          ("evcc_freigegeben", "evcc: Laden freigegeben",
           "Ob die Steuerung das Laden freigegeben hat (evcc `binary_sensor.evcc_…_enabled`, MQTT `enabled`) — "
           "verbunden, aber nicht freigegeben heißt «wartet»."),
      )),
    {"key": "sitzung_kwh", "label": "Energie dieser Sitzung", "einheit": "kWh", **_EMOB_LIVE_BASIS,
     "hinweis": "Seit dem Anstecken geladene Energie in kWh (evcc `session_energy`, SMA `energie_ladevorgang`, "
                "go-e `wh`). Reine Anzeige im Überblick — keine Monatsmenge, kein Zähler der Bilanz. ⚠ SMA, go-e "
                "und evcc über MQTT liefern Wh: eedc rechnet die Einheit hier nicht um — einen kWh-Sensor wählen "
                "oder in Home Assistant die Anzeigeeinheit auf kWh stellen (das MQTT-Preset «evcc Ladepunkt» "
                "rechnet `sessionEnergy` mit Faktor 0,001 um)."},
    {"key": "sitzung_dauer_s", "label": "Dauer dieser Sitzung", "einheit": "s", **_EMOB_LIVE_BASIS,
     "hinweis": "Ladedauer der laufenden Sitzung in Sekunden (evcc `charge_duration`, MQTT `chargeDuration`). "
                "Reine Anzeige."},
    {"key": "ladestrom_a", "label": "Ladestrom", "einheit": "A", **_EMOB_LIVE_BASIS,
     "hinweis": "Ladestrom in A (evcc `charge_current`, go-e `amp`). Reine Anzeige."},
    {"key": "phasen_aktiv", "label": "Aktive Phasen", "einheit": "", **_EMOB_LIVE_BASIS,
     "hinweis": "Anzahl der Phasen, über die gerade geladen wird (evcc `phases_active`, go-e `pnp`). Reine Anzeige."},
    {"key": "ziel_ladestand_prozent", "label": "Ladeziel", "einheit": "%", **_EMOB_LIVE_BASIS,
     "hinweis": "Ladeziel der Steuerung in % (evcc `effective_limit_soc`) — die Zielmarke an der Ladestand-Leiste. "
                "Reine Anzeige."},
    {"key": "restzeit_min", "label": "Restzeit", "einheit": "min", **_EMOB_LIVE_BASIS,
     "hinweis": "Verbleibende Ladezeit in Minuten. Reine Anzeige. ⚠ evcc liefert Sekunden "
                "(`charge_remaining_duration`): eedc rechnet nicht um — Sensor in Minuten wählen (das MQTT-Preset "
                "«evcc Ladepunkt» rechnet `chargeRemainingDuration` mit Faktor 1/60 um)."},
]

_EMOB_LIVE_EAUTO: list[dict] = [
    {"key": "ladezustand_fahrzeug", "label": "Ladezustand (Fahrzeug)", "einheit": "", "zustand": True,
     "kanon": "ladezustand_fahrzeug", "ha_domaenen": ("sensor", "input_select"), **_EMOB_MITSCHRIFT_BASIS,
     "hinweis": "Was das Auto selbst meldet: nicht verbunden · verbunden · lädt · lädt DC · fertig · Fehler. "
                "Erscheint als Chip an der Auto-Karte, wenn das Auto keiner Wallbox zugeordnet ist (an der Wallbox "
                "sagt es deren Chip). Verstanden werden die Kanon-Wörter und die Werte der Smart-Integration "
                "(`sensor.smart_ladesanschluss` oder `sensor.smart_ladezustand`). " + _WEG_B + _MITSCHRIFT_SATZ},
    {"key": "reichweite_km", "label": "Reichweite", "einheit": "km", **_EMOB_LIVE_BASIS,
     "hinweis": "Restreichweite in km. Reine Anzeige. ⚠ evcc meldet sie nur, solange das Auto am Ladepunkt hängt "
                "(danach 0 — dann lieber den Sensor der Fahrzeug-Integration)."},
    {"key": "ziel_ladestand_prozent", "label": "Ladeziel", "einheit": "%", **_EMOB_LIVE_BASIS,
     "hinweis": "Ladeziel des Fahrzeugs in % — die Zielmarke an der Ladestand-Leiste. Reine Anzeige."},
    {"key": "restzeit_min", "label": "Restzeit", "einheit": "min", **_EMOB_LIVE_BASIS,
     "hinweis": "Verbleibende Ladezeit laut Fahrzeug in Minuten. Reine Anzeige."},
    {"key": "zu_hause", "label": "Zu Hause", "einheit": "", "zustand": True, "kanon": "zu_hause",
     "ha_domaenen": ("device_tracker", "sensor", "input_select"), **_EMOB_MITSCHRIFT_BASIS,
     "hinweis": "Ist das Auto zu Hause? Der `device_tracker` des Fahrzeugs (Zone `home`/`not_home`) — nur die "
                "Zone, nie eine Position. Andere Zonennamen versteht eedc nicht (Template-Sensor: zu_hause · "
                "unterwegs)." + _MITSCHRIFT_SATZ},
]

LIVE_FELDER_INV: dict = {
    # Live-Felder speisen ausschließlich das Live-Dashboard (Momentanwerte in W/%).
    # Für Monatswerte, Statistik und Wirtschaftlichkeit zählen die kWh-Felder oben —
    # ein fehlender Live-Sensor kostet also nur die Echtzeit-Anzeige.
    "pv-module": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane Leistung dieses Strings in W. Ohne eigenen Sensor je Modul "
                    "nutzt eedc „PV gesamt (W)“ der Anlage — sobald hier einer zugeordnet "
                    "ist, hat er Vorrang."},
    ],
    "wechselrichter": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane AC-Ausgangsleistung des Wechselrichters in W."},
    ],
    "speicher": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane Lade-/Entladeleistung in W. Ein vorzeichenbehafteter Sensor "
                    "genügt (+ laden / − entladen); zeigt er in die falsche Richtung, dreht "
                    "ihn das ⇅-Symbol am Wert."},
        {"key": "soc",        "label": "Ladestand", "einheit": "%",
         "hinweis": "Ladestand des Speichers in Prozent (0–100)."},
    ],
    "e-auto": [
        {"key": "leistung_w", "label": "Ladeleistung", "einheit": "W",
         "hinweis": "Momentane Ladeleistung des Fahrzeugs in W. Lädt das Auto an einer Wallbox mit eigenem "
                    "Leistungssensor, zählt eedc die Ladeleistung einmal, an der Wallbox; hat auch das Auto "
                    "einen Leistungssensor, steht es darunter."},
        {"key": "soc",        "label": "Ladestand",    "einheit": "%",
         "hinweis": "Ladestand der Fahrzeugbatterie in Prozent (0–100)."},
        # P-433-2b K1 (Blatt §2/§5a): was das Fahrzeug selbst meldet — Felder des Hub-Überblicks E-Auto.
        # Leitsatz K-1: Registry-Feld = Vertrag, Wert live aus der Integration, **nichts gespeichert**
        # (`nur_live` ⇒ kein Kanal, `kanal/katalog.py`). Alle `erweitert` (hinter «Weitere Größen erfassen»), alle im
        # Datenquellen-Abschnitt «Zustand & Sitzung» (`abschnitt`). Die Kanon-Tabellen der Zustände stehen in
        # `core/zustands_kanon.py`.
        *_EMOB_LIVE_EAUTO,
    ],
    "wallbox": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane Ladeleistung der Wallbox in W."},
        # P-433-2b K1 (Blatt §1/§5a): Zustand und Sitzung am Ladepunkt — Felder des Hub-Überblicks Wallbox und des
        # Zustands-Chips an der Energiefluss-Kachel (K-12). Bauform wie am E-Auto oben.
        *_EMOB_LIVE_WALLBOX,
    ],
    "waermepumpe": [
        {"key": "leistung_w",              "label": "Leistung gesamt",      "einheit": "W",
         "betriebsart": WP_BETRIEBSART_GERAET,
         # #263: mit Innengeräte-Liste gibt es ihn zusätzlich je Innengerät —
         # das Gerätefeld bleibt der Anlagenwert, die Kopien sind die Aufschlüsselung.
         "je_innengeraet": True,
         "label_je_innengeraet": "Leistung",
         "hinweis": "Momentane elektrische Leistungsaufnahme der Wärmepumpe in W "
                    "(nicht die abgegebene Wärmeleistung)."},
        {"key": "leistung_heizen_w",       "label": "Leistung Heizen",      "einheit": "W",
         "betriebsart": "heizen",
         # P-433-2 (H1): dieselbe weiche Bedingung wie `heizenergie_kwh` — an einer Brauchwasser-WP
         # untypisch, steht dort unter „Weitere Größen erfassen".
         "bedingung": "!brauchwasser", "weich": ("brauchwasser",),
         "hinweis": "Elektrische Leistungsaufnahme im Heizbetrieb in W. Nur sinnvoll, wenn "
                    "Heizen und Warmwasser getrennt gemessen werden."},
        {"key": "leistung_warmwasser_w",   "label": "Leistung Warmwasser",  "einheit": "W",
         "betriebsart": "warmwasser",
         # P-433-2 (H1): an einer Split-Klimaanlage untypisch — weich, nicht hart wie `warmwasser_kwh`:
         # eine bestehende Live-Zuordnung bleibt sichtbar und erreichbar.
         "bedingung": "!luft_luft", "weich": ("luft_luft",),
         "hinweis": "Elektrische Leistungsaufnahme der Warmwasserbereitung in W. Nur "
                    "sinnvoll bei getrennter Messung."},
        # ⭐ **W-13 (26.08.2026) — die dritte Leistung, die es bis dahin nicht gab.**
        # `leistung_heizen_w` und `leistung_warmwasser_w` stehen hier seit Langem
        # und an JEDER Wärmepumpe; für den Kühlbetrieb gab es kein Gegenstück —
        # an keiner Bauart. MartyBr schreibt am 25.08. (T89667 #200): „getrennte
        # Zähler für Heizung, Warmwassererwärmung … und seit dem Sommer auch für
        # den **Kühlbetrieb**. Es werden sowohl die **Live-Werte (Power in W)**
        # als auch die kumulierten Werte (Energy in kWh) [erfasst]."
        #
        # ⚠ **Ohne diese Zeile erreicht R1 seinen Fall nur zur Hälfte:** die
        # Energie-Achse wird mit `betriebsart_strom_kuehlen_kwh` zuordenbar, seine
        # Live-Leistung bliebe heimatlos.
        #
        # ⛔ **Bewusst KEINE vier `betriebsart_leistung_*_w`.** An einem
        # Luft-Luft-Gerät stünden dann `leistung_heizen_w` und
        # `betriebsart_leistung_heizen_w` nebeneinander — dieselbe Zweideutigkeit
        # zweier Familien, an der ein Tester schon einmal zwei Felder addiert hat
        # (#89667/62). Eine Zeile in der bestehenden Familie — seit P-433-2 (H1,
        # 24.10.2026) wie ihre beiden Nachbarn mit einer weichen Bedingung (`kuehlt`).
        # ⭐ **Der Anzeigepfad kam am 13.09.2026 nach** (N-439, Entscheid Gernot
        # Tor G-K). Das Feld war seit W-13 zuordenbar und wurde an keiner
        # Station gelesen — „Live-Wert" stand als Zusage in WAS-IST-NEU, ohne
        # dass irgendetwas ihn zeigte. Jetzt läuft er den Weg der Nachbarn:
        # Live-Bild (Summe + Symbol), Live-Tagesverlauf und Tag-Stundenverlauf
        # (eigene Fläche), MQTT-Snapshot. **„Reine Anzeige" bleibt wörtlich
        # gültig:** aus diesem Feld entsteht keine kWh, keine Integration und
        # keine Kennzahl — die Mengen kommen aus dem Zähler (E4).
        {"key": "leistung_kuehlen_w",      "label": "Leistung Kühlen",      "einheit": "W",
         "betriebsart": "kuehlen",
         # P-433-2 (H1): weich an der Funktion `kuehlt` (Klimagerät oder `kuehlung_art`) — wie die
         # Kühl-Zähler. MartyBrs Fall (Kühl-Leistung an einer Luft-Wasser-WP ohne Stammdatum) bleibt
         # erreichbar: zugeordnet steht das Feld oben, sonst unter „Weitere Größen erfassen".
         "bedingung": "kuehlt", "weich": ("kuehlt",),
         "hinweis": "Elektrische Leistungsaufnahme im Kühlbetrieb in W. Nur sinnvoll, "
                    "wenn der Kühlbetrieb getrennt gemessen wird — reine Anzeige: "
                    "erscheint im Live-Bild und als eigene Fläche im Tagesverlauf, "
                    "die Mengen kommen aus dem kWh-Zähler."},
        {"key": "warmwasser_temperatur_c", "label": "Warmwasser-Temperatur","einheit": "°C",
         "betriebsart": "warmwasser",
         "bedingung": "!luft_luft", "weich": ("luft_luft",),  # P-433-2 (H1), wie Leistung Warmwasser
         "hinweis": "Temperatur im Warmwasserspeicher in °C — reine Anzeige, geht in keine "
                    "Berechnung ein."},
        # P-433-3 S1 (#432/#433 Stufe 3, Mathek): Vorlauf, Rücklauf und die Leistung der Zusatzheizung — Live-Felder
        # des GERÄTS (`geraet`), **ohne Bedingung** (P13: an jeder Wärmepumpe zuordenbar, der Zähler entscheidet, nicht
        # die Bauart). Reine Anzeige im Live-Pfad je Gerät (`live_komponenten_builder._wp_geraete_werte` → Hub-Überblick).
        # Der Kanal legt sie als Mittelwert-Kanal an (`kanal/katalog.py::_regel_mean`, °C/W) und füllt ihn aus HAs
        # Langzeitstatistik nach — Voraussetzung `state_class: measurement` (Daten-Checker «Sensor ohne
        # Langzeitstatistik»). ⛔ Aus der Heizstab-Leistung entsteht keine kWh (WK §2.2, B2): die Menge kommt mit dem
        # eigenen Zähler (P-433-3 S2), nie aus einer Hochrechnung dieses Felds.
        {"key": "vorlauf_temperatur_c", "label": "Vorlauf", "einheit": "°C",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "hinweis": "Vorlauftemperatur des Heizkreises in °C — reine Anzeige, geht in keine Berechnung ein. "
                    "Stündliche Mittelwerte entstehen aus der HA-Langzeitstatistik des Sensors "
                    "(`state_class: measurement`), über MQTT aus der Mitschrift von eedc ab der "
                    "Zuordnung (nicht rückwirkend)."},
        {"key": "ruecklauf_temperatur_c", "label": "Rücklauf", "einheit": "°C",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "hinweis": "Rücklauftemperatur des Heizkreises in °C — reine Anzeige, geht in keine Berechnung ein. "
                    "Stündliche Mittelwerte entstehen aus der HA-Langzeitstatistik des Sensors "
                    "(`state_class: measurement`), über MQTT aus der Mitschrift von eedc ab der "
                    "Zuordnung (nicht rückwirkend)."},
        {"key": "heizstab_leistung_w", "label": "Leistung Zusatzheizung", "einheit": "W",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "hinweis": "Momentane elektrische Leistung der Zusatzheizung (Heizstab) in W — reine Anzeige: "
                    "aus diesem Feld entsteht keine kWh, und es geht in keine Summe ein. Über 0 W steht "
                    "an der Gerätekarte im Überblick „Zusatzheizung aktiv“. Stündliche Mittelwerte "
                    "entstehen aus der HA-Langzeitstatistik des Sensors (`state_class: measurement`)."},
        # #263 K-2: der erste Wert in eedc, der ein ZUSTAND ist statt einer Zahl.
        # `zustand: True` ist keine Kosmetik, sondern die Weiche — siehe
        # ZUSTAND_LIVE_FELDER unter der Tabelle.
        # HA-Bauform §9 (Standalone-Gleichstand S1, 25.10.2026): seit dem Zustands-Zweig des
        # MQTT-Inbound (roher String statt `float(payload)`) auch über das eedc-Topic
        # `…/live/inv/<id>/betriebsmodus` — Kanon-Wort oder Zahlencode. Die Codes im Hinweis kommen
        # aus der Werte-Tabelle (`_modus_codes`), nicht aus einer zweiten Liste. Das Gateway bleibt
        # für dieses Feld aus (D3, Gernot 27.10.2026): seit P-433-2b K2b reicht es an jedes andere
        # Zustandsfeld den Text weiter (`mqtt_gateway_service._als_text`), am Modus bleibt es beim Zahlen-Weg
        # und die Fläche bietet den Knopf nicht an.
        {"key": "betriebsmodus", "label": "Betriebsmodus", "einheit": "",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "zustand": True,
         "hinweis": "Die `climate`-Entität der Klimaanlage/Wärmepumpe (z. B. "
                    "`climate.wohnzimmer`) — sie meldet Heizen, Kühlen, Entfeuchten "
                    "oder Aus. Optional: ohne sie zählt eedc den Stromverbrauch wie "
                    "bisher als eine Zahl, mit ihr kann es sagen, welcher Teil davon "
                    "ins Heizen und welcher ins Kühlen ging. Ein Zustand, kein "
                    "Messwert. Über MQTT (Inbound-Topic, nicht über das Gateway) "
                    "versteht eedc dieselben Wörter oder einen Zahlencode: "
                    f"{_modus_codes()}. Leerlauf gibt es nur über Home Assistant."},
        # #263 — Raumtemperaturen einer Split-Klimaanlage. Bewusst **ohne
        # Auswertung**: sie gehen in keine Bilanz, keine Effizienz und keine
        # Bewertung ein, sondern stehen im Live-Block, weil sie da sind
        # (Entscheid Gernots, 2026-08-21). Mit Innengeräte-Liste je Gerät.
        {"key": "soll_temperatur_c", "label": "Soll-Temperatur", "einheit": "°C",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "bedingung": "luft_luft", "je_innengeraet": True,
         "hinweis": "Eingestellte Zieltemperatur in °C — reine Anzeige, geht in keine "
                    "Berechnung ein."},
        {"key": "ist_temperatur_c", "label": "Raumtemperatur", "einheit": "°C",
         "betriebsart": WP_BETRIEBSART_GERAET,
         "bedingung": "luft_luft", "je_innengeraet": True,
         "hinweis": "Gemessene Raumtemperatur in °C — reine Anzeige, geht in keine "
                    "Berechnung ein."},
    ],
    "balkonkraftwerk": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane Leistung des Balkonkraftwerks in W. Sind ihm PV-Module "
                    "zugeordnet, gilt hier dieselbe Regel wie beim Monatswert: die Module "
                    "tragen die Leistung, dieser Wert füllt nur noch ihre Lücken — messen "
                    "alle selbst, wird er nicht mehr gelesen."},
    ],
    "sonstiges": [
        {"key": "leistung_w", "label": "Leistung", "einheit": "W",
         "hinweis": "Momentane Leistung in W — bei einem Erzeuger positiv als Erzeugung, "
                    "bei einem Verbraucher als Verbrauch gewertet."},
    ],
}

# Live-Felder auf Anlage-Ebene (kein Investment-Bezug).
#
# `bedarf`/`bedarf_gruppe` steuern die Zuordnungs-Fläche (Datenquellen-V4):
# „pflicht" wird rot und aufgeklappt gezeigt, solange weder das Feld selbst noch
# ein anderes Mitglied seiner `bedarf_gruppe` eine Quelle hat; „optional" bleibt
# leise grau und zählt nicht als offener Punkt. Live-Felder sind durchweg
# optional — ohne sie bleibt nur das Live-Dashboard leer, die Statistik läuft
# über die kWh-Zählerstände weiter.
BASIS_LIVE_FELDER: list[dict] = [
    {"key": "einspeisung_w",       "label": "Einspeisung",              "einheit": "W",
     "hinweis": "Momentane Einspeiseleistung in W — nur für das Live-Dashboard. "
                "Alternative: ein einzelner Sensor mit Vorzeichen unter „Netz kombiniert (±)“."},
    {"key": "netzbezug_w",         "label": "Netzbezug",                "einheit": "W",
     "hinweis": "Momentane Bezugsleistung in W — nur für das Live-Dashboard. "
                "Alternative: ein einzelner Sensor mit Vorzeichen unter „Netz kombiniert (±)“."},
    {"key": "netz_kombi_w",        "label": "Netz kombiniert (±)",      "einheit": "W",
     "hinweis": "EIN Netz-Sensor mit Vorzeichen (+ Bezug / − Einspeisung) statt zweier getrennter; "
                "wirkt nur, wenn „Einspeisung (W)“ und „Netzbezug (W)“ auf „keine“ stehen. Zeigt er "
                "in die falsche Richtung, dreht ihn das ⇅-Symbol am Wert. Die kWh-Zähler für "
                "Einspeisung und Netzbezug bleiben daneben zugeordnet — sie liefern die Mengen."},
    {"key": "pv_gesamt_w",         "label": "PV gesamt",                "einheit": "W",
     "hinweis": "Momentane PV-Leistung der ganzen Anlage in W. Nur nötig, wenn die PV-Module "
                "keine eigenen Leistungs-Sensoren haben — sobald dort einer zugeordnet ist, "
                "wird diese Angabe ignoriert."},
    {"key": "aussentemperatur_c",  "label": "Außentemperatur",          "einheit": "°C",
     "hinweis": "Außentemperatur in °C für Live-Anzeige und Wärmepumpen-Kontext. Optional — "
                "fehlt sie, nutzt eedc die Wetterdaten des Standorts."},
    # SFML- und Solcast-Sensoren werden per Auto-Discovery erkannt (prognose_discovery.py),
    # kein manuelles Mapping mehr nötig.
]

# Preis-Felder auf Anlage-Ebene — weder Zähler noch Live-Leistung.
#
# Eigene Familie, weil ein Preis an drei Stellen anders behandelt wird als die
# übrigen Basis-Felder:
#   1. **Kein MQTT.** Der Wert wird ausschließlich als HA-Sensor gelesen
#      (stündlicher LTS-Mittelwert, `energie_profil/_helpers.py`). Deshalb steht
#      er NICHT in `BASIS_ENERGY_TOPICS` — dort wäre er ein erwartetes
#      MQTT-Topic, das niemand bedient, und der Abdeckungs-Check (#134) würde
#      ihn als Lücke melden.
#   2. **Kein Zähler.** `state_class: measurement` ist hier richtig; der
#      LTS-Summen-Check ist nicht zuständig (`daten_checker/sensoren.py`).
#   3. **Nur bei dynamischem Tarif sichtbar.** Bei einem Festpreis gehört der
#      Preis in die Stammdaten, nicht an einen Sensor — und ein angebotener
#      Preis-Slot verleitet genau dazu (Forum simon42 #89667/54, MartyBr hatte
#      seinen Festpreis-Template-Sensor mangels Alternative an den
#      Speicher-Ø-Ladepreis gehängt).
#
# Der Slot existierte bis v3 im Sensor-Mapping-Wizard („Basis-Sensoren") und ist
# beim V4-Umbau ersatzlos entfallen — das Backend las `basis.strompreis` weiter,
# nur setzen konnte man ihn nicht mehr. Bestehende v3-Zuordnungen waren davon
# nie betroffen.
BASIS_PREIS_FELDER: list[dict] = [
    {"key": "strompreis", "label": "Strompreis (dynamischer Tarif)", "einheit": "ct/kWh",
     "bedingung_basis": "dynamischer_tarif",
     "hinweis": "HA-Sensor mit dem aktuellen Arbeitspreis (Tibber, aWATTar, EPEX-Endpreis). "
                "eedc schreibt daraus die Stundenpreise mit und rechnet damit den "
                "verbrauchsgewichteten Ø-Bezugspreis des Monats sowie den Ø-Ladepreis der "
                "Speicher-Netzladung. Einheit ct/kWh, €/kWh oder €/MWh — eedc rechnet um. "
                "Ohne Sensor gilt der Arbeitspreis aus den Stammdaten."},
]

# =============================================================================
# Alte Feldnamen → neue kanonische Namen (für Lese-Kompatibilität mit alten DB-Einträgen)
LEGACY_FELDNAMEN: dict[str, str] = {
    "speicher_ladung_netz_kwh": "ladung_netz_kwh",   # Speicher Arbitrage
    "entladung_v2h_kwh":        "v2h_entladung_kwh", # E-Auto V2H
}

# Summen-Keys die _import_investition_monatsdaten_v09 zurückgibt
IMPORT_SUMMEN_KEYS = ("pv_erzeugung_sum", "batterie_ladung_sum", "batterie_entladung_sum")
