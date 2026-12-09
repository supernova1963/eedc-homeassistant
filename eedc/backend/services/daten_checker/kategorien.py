"""
Daten-Checker — Enums, Dataclasses & gemeinsame Labels.

Reiner Move aus dem früheren Modul `daten_checker.py` (Tier-4 Achse C).
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ─── Enums & Dataclasses ────────────────────────────────────────────────────

class CheckSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    OK = "ok"


class CheckKategorie(str, Enum):
    STAMMDATEN = "stammdaten"
    STROMPREISE = "strompreise"
    INVESTITIONEN = "investitionen"
    MONATSDATEN_VOLLSTAENDIGKEIT = "monatsdaten_vollstaendigkeit"
    MONATSDATEN_PLAUSIBILITAET = "monatsdaten_plausibilitaet"
    # #349 (OliS2811): Messwerte einzelner Komponenten (InvestitionMonatsdaten)
    # für einen Monat, dessen Zählerzeile (Monatsdaten) gelöscht wurde. Der
    # Monat verschwindet damit aus allen Listen — die Gerätewerte bleiben aber
    # stehen und weisen einen erneuten Import ab („Felder durch manuell
    # gepflegte Werte geschützt"), ohne dass der Anwender sehen kann, woran es
    # liegt. Trägt die Reparatur-Action `geraetewerte_loeschen`: ohne sie wäre
    # es ein Hinweis, den niemand auflösen kann (die Zeile, über die man den
    # Monat sonst aufräumt, existiert ja gerade nicht) — die P-6-Falle.
    GERAETEWERTE_OHNE_MONATSZEILE = "geraetewerte_ohne_monatszeile"
    # Issue #135: Deckungsgrad kumulativer kWh-Zähler für Energieprofil
    ENERGIEPROFIL_ABDECKUNG = "energieprofil_abdeckung"
    # Issue #134: Drift-Schutz Publisher (HA-Automation) ↔ Konsument (field_definitions.py)
    MQTT_TOPIC_ABDECKUNG = "mqtt_topic_abdeckung"
    # N-341 (28.08.2026): Ein zugeordneter Zähler springt zurück — ein
    # „…heute"-Feld statt eines fortlaufenden Standes. eedc liefert für so einen
    # Zähler bewusst KEINEN Wert (`reader.delta`), und ohne diesen Hinweis sieht
    # der Anwender nur ein leeres Feld. Der Daten-Checker rät beim **Anlegen**
    # längst zum richtigen Sensor (`sensoren.py`, „Zurücksetzen nie") — wer den
    # falschen bereits zugeordnet hat, erfuhr es nie. Dieselbe Klasse wie W-18:
    # ein erkannter Zustand, der nur als Logzeile existierte.
    ZAEHLER_RUECKSPRUNG = "zaehler_ruecksprung"
    # N-586 (HA-Bauform E4a-2): ein Phantomsprung in HAs Statistik (Sensor meldet kurz 0 und kehrt zurück, HA
    # bucht den Zählerstand als Zuwachs). eedc rechnet seither wie das HA-Energie-Dashboard ohne Deckel — der
    # Sprung steht in Tag und Monat, diese Kategorie benennt ihn und den Reparaturweg in HA.
    HA_ZAEHLERSPRUNG = "ha_zaehlersprung"
    # N-639 (Frank85, 08.10.2026): HAs Summe eines Sensors FÄLLT in einer Stunde (Anpassung nach unten, `total`-Sensor
    # mit negativem Delta). eedc rechnet wie das HA-Energie-Dashboard ohne Rücksprung-Verwurf — die Stunde steht negativ
    # in Tag und Monat; diese Kategorie benennt sie über den ganzen Spiegel und den Reparaturweg in HA.
    HA_ZAEHLER_RUECKGANG = "ha_zaehler_rueckgang"
    # Sensorwechsel U2 Lauf c (Rechenweg F12, Leitlinie Gernot 19.11.2026): HA führt nach einem Gerätetausch dieselbe Entität
    # weiter und zählt den Sprung des Zählerstands (nach oben, oder ein Neubeginn nicht bei 0) als Menge der Stunde. eedc rechnet
    # wie HA und berichtigt nichts; Erzeuger `datenquelle/standsprung.py`, Regel `core/berechnungen/zaehlerstand_sprung.py`.
    HA_ZAEHLERSTAND_SPRINGT = "ha_zaehlerstand_springt"
    # Sensorwechsel U3 a (Rechenweg G2): ein gespeicherter Monatswert eines Monats, den ein Wechsel berührt,
    # weicht um mindestens 1 kWh von dem ab, was die Quelle heute für den Monat ergibt. Erzeuger
    # `datenquelle/monatswert.py`, Vergleich `core/berechnungen/monatswert_vergleich.py`.
    MONATSWERT_UEBERHOLT = "monatswert_ueberholt"
    # Sensorwechsel U3 b (Rechenweg G4): der Zählerstand einer MQTT-Reihe springt (Sprung, Neubeginn nicht bei 0, Rückgang) —
    # eedc zählt den Unterschied als Menge der Stunde. Erzeuger `datenquelle/mqtt_standsprung.py`; Sprung «Zähler getauscht».
    MQTT_ZAEHLERSTAND_SPRINGT = "mqtt_zaehlerstand_springt"
    # Sensorwechsel Weg B (Bauplan Nr. 179/180): beim Wechsel der Quelle hat der Anwender «Daten vor der Änderung löschen»
    # gewählt — Auskunft je Feld: gelöscht vor …, Home Assistant führt den neuen Sensor seit …, ein Tag, der für das Feld nicht
    # vollständig ist. Erzeuger `datenquelle/geloescht.py`.
    DATEN_VOR_AENDERUNG_GELOESCHT = "daten_vor_aenderung_geloescht"
    # «Ein Sensor je Feld», K1 «Keine», Abschnitt 2j: ein Feld steht ohne Zeile «Keine» (Bestand) auf «Keine» und hat noch
    # gespeicherte Werte — Sprung «Werte löschen» in die Werkbank; Erzeuger `datenquelle/keine_bestand.py`.
    FELD_KEINE_MIT_WERTEN = "feld_keine_mit_werten"
    # «Ein Sensor je Feld», L6 (Abschnitt 4a): Felder mit behaltenen Werten aus der Zeit vor dem zugeordneten Sensor — Auskunft
    # «Quelle gewechselt», Warnung bei doppelt gezählter Menge, Tage, die eedc deshalb nicht neu bildet, und ein Feld, dessen
    # Sensor keine Langzeitstatistik führt; Erzeuger `datenquelle/behalten.py`.
    BEHALTENE_WERTE = "behaltene_werte"
    # v3.24.1: Sensoren im Mapping, die nicht in HA-Long-Term-Statistics landen
    # (kein state_class) — Korrektur-Werkzeuge in der Datenverwaltung wirken
    # auf solche Sensoren nicht (Vollbackfill, Verlauf nachrechnen,
    # Per-Tag-Reaggregation lesen alle aus HA's LTS).
    SENSOR_MAPPING_LTS = "sensor_mapping_lts"
    # v3.25.x: Counter-Spikes im Tagesprofil (z. B. nach Update-Restarts mit
    # Off-by-one-Bug). Erkennt Stundenwerte, die physikalisch unmöglich sind
    # (> Anlagenleistung × 1.5). Behebung über "Tag neu aggregieren" oder
    # "Verlauf nachrechnen" — beide rufen seit v3.25.x intern Resnap auf.
    ENERGIEPROFIL_PLAUSIBILITAET = "energieprofil_plausibilitaet"
    # Etappe 3d P3: Felder mit ≥ 2 distinct sources im Audit-Log der letzten
    # 30 Tage. Hinweis-Charakter ohne Quittier-Knopf — Diagnose für die
    # Reparatur-Werkbank (P4). Memory-Linie feedback_daten_checker_kein_akzeptiert.md.
    PROVENANCE_CONFLICT = "provenance_conflict"
    # Etappe 4 v3.31.0: zeigt, welcher Datenquellen-Pfad für die
    # Energie-Aggregate aktiv ist (HA-LTS direkt vs Sensor-Snapshot-Fallback
    # vs Standalone-MQTT). Info-Charakter, transparent für den Anwender.
    DATENQUELLE_STATUS = "datenquelle_status"
    # Etappe 6 v3.31.1: Per-Tag-Drift zwischen TagesZusammenfassung-PV und
    # HA-LTS-Daily-Read. Pro betroffenem Tag ein eigener Eintrag mit
    # Reparatur-Action (reaggregate_day). Schließt die Anwender-Lücke aus
    # Etappe 4: bestehende Tage bleiben nach Update auf ihren alten
    # Mix-Source-Werten, ohne dieses Werkzeug sieht der Anwender das nicht.
    DATENQUELLE_DRIFT = "datenquelle_drift"
    # PR-Plausi v3.31.5 (rapahl-PN 2026-05-19): Performance Ratio > 1.05 oder
    # spez. Tagesertrag > kwp × 7 kWh über mehrere Tage hindurch — beides
    # physikalisch implausibel und typisches Symptom einer Doppelerfassung
    # (z. B. BKW-Sensor im WR-Smart-Meter schon enthalten + zusätzlich
    # gemappt). Diagnose statt stillem Cap — feedback_grenze_externe_daten_diagnose.
    PV_UEBER_ERFASSUNG = "pv_ueber_erfassung"
    # N-588 F5 (10.10.2026): Messpunkt — Anlagenzähler gegen String-Zähler. Seit N-588 bewerten Ersparnis, USt und
    # CO₂ den Eigenverbrauch ohne Wandlungsverluste, wenn der Messpunkt-Vertrag hält; diese Kategorie nennt, warum er
    # nicht hält (> 10 %, Balkonkraftwerk außerhalb des Anlagenzählers, DC-Speicher), wenn der Anlagenzähler mehr zählt
    # als die Strings, und den Handgriff für einen Volleinspeiser ohne Anlagenzähler. Kein Reparatur-Knopf.
    MESSPUNKT = "messpunkt"
    # N-662 (10.10.2026): der Anlagenzähler „PV gesamt" steht über Tage still, während die Einspeisung bzw. die
    # String-Zähler wachsen — die Ursache negativer Autarkie in Cockpit → Tag/Monat. Die Anzeige bleibt (Entscheid
    # Gernot), diese Kategorie benennt die Ursache. Bewusst KEINE Regel für Einspeisung, Netzbezug oder Verbraucher
    # und keine für einzelne Strings (Nulleinspeisung, autarke Tage, Schnee, Teilbeschattung sind richtige
    # Datenlagen). Kein Reparatur-Knopf.
    PV_ZAEHLER_STEHT = "pv_zaehler_steht"
    # Wallbox/E-Auto Phase 2a aus KONZEPT-WALLBOX-EAUTO.md: wenn EAuto-
    # Investition UND Wallbox-Investition beide Heimladungs-Werte tragen,
    # messen sie häufig denselben Stromfluss aus zwei Perspektiven. Die
    # Read-Sites wählen die Quelle strukturell (Wallbox vorhanden → Wallbox),
    # die einmalige Migration konsolidiert Bestände in den Wallbox-Slot. Was
    # die Migration NICHT verlustfrei auflösen kann (Total auf der einen,
    # PV-Split nur auf der anderen Seite) bleibt stehen — dieser Diagnose-
    # Eintrag lenkt den Anwender dann auf eine bewusste Entscheidung: nur eine
    # Quelle pflegen.
    EMOB_POOL_PFLEGE = "emob_pool_pflege"
    # N-186: gespeicherte Tage, in denen Wallbox UND E-Auto denselben
    # Ladevorgang tragen — die Hinterlassenschaft von F-14 (#356). Der Fix hat
    # die Regel für NEUE Tage gebaut; bereits geschriebene `komponenten_kwh`
    # bleiben stehen und zeichnen die Ladung weiter doppelt.
    # ⚠ Bewusst ein Checker mit Reparatur-Knopf und **keine Start-Migration**
    # ([[feedback_kein_grosser_heiler_knopf]]): der Lauf überschreibt Tageswerte
    # und muss eine bewusste Entscheidung des Anwenders bleiben.
    EMOB_DOPPELZAEHLUNG_TAGE = "emob_doppelzaehlung_tage"
    # #331 Phase 4: Ein Fahrzeug trägt einen gepflegten Verbrenner-Verbrauch
    # (`eigener_verbrauch_l_100km`), aber eedc kann den elektrischen Anteil
    # nicht bestimmen — weder ist der monatliche Fahrverbrauch (`verbrauch_kwh`)
    # erfasst noch ein `elektrischer_fahranteil_prozent` gepflegt. Dann rechnet
    # eedc **still 100 % elektrisch**, und Ersparnis wie CO₂ fallen zu gut aus.
    # Das ist genau die Sorte stiller Annahme, die diese Diagnose-Linie
    # sichtbar machen soll — melden und erklären, kein „Akzeptiert"-Knopf und
    # keine stille Datenänderung.
    PHEV_ANTEIL_UNBESTIMMT = "phev_anteil_unbestimmt"
    # Sensor-Mapping-Einheit (mameier1234 #674 + #200): prüft Leistung↔Energie
    # in BEIDE Richtungen über ALLE gemappten Slots, einheiten-getrieben aus
    # field_definitions (FELD_EINHEITEN). Energie-Sensor (kWh) in einem
    # Leistungs-Slot (W) → der Zählerstand wird als Momentanleistung gelesen
    # (7130 kWh → 7130 W), der Live-Hausverbrauch klemmt auf 0 (#674, ERROR).
    # Leistungssensor (W) in einem kWh-Slot → state-Differenz ist keine kWh
    # (#200, WARNING; Laufzeit fällt auf Trapez-Integration zurück). Nur die
    # eindeutig gefährliche Leistung/Energie-Verwechslung; %/°C/Preis/km bewusst
    # ausgenommen (legitime Einheiten-Varianten → Fehlalarm-Risiko).
    SENSOR_MAPPING_EINHEIT = "sensor_mapping_einheit"
    # P-433-3 S1 (#432, Konzept #433 Stufe 3, Ü6 der Gegenprüfung): ein zugeordneter Vorlauf-, Rücklauf- oder
    # Zusatzheizungs-Sensor einer Wärmepumpe trägt in HA kein `state_class: measurement`. Live zeigt eedc den Wert
    # trotzdem; die Stundenmittel (Mittelwert-Kanal, `kanal/katalog.py::_regel_mean`) entstehen aber nur aus HAs
    # Langzeitstatistik — ohne sie bleibt der Tagesverlauf leer, still. INFO je Gerät, «Live ja, Tagesverlauf nein».
    # Gelesen wird der aktuelle HA-State (`state_class` aus den Attributen, derselbe Abruf `fetch_selected_states`
    # wie die Einheit im Nachbar `SENSOR_MAPPING_EINHEIT`); ohne HA keine Meldung. Kein Reparatur-Knopf — der Weg
    # liegt in HA (`customize` oder ein Template-Sensor mit `state_class`).
    SENSOR_OHNE_LANGZEITSTATISTIK = "sensor_ohne_langzeitstatistik"
    # N-426-Nachtrag (13.09.2026): **die erste Kategorie für Wetterfelder.**
    # `Monatsdaten.durchschnittstemperatur` wurde mit dem V4-Flip vom
    # Auto-Fill abgehängt und ist seit dem 25.07.2026 in jedem abgeschlossenen
    # Monat leer, sofern niemand die Zahl von Hand getippt hat. Der Auto-Fill
    # ist mit WK-03 zurück — er wirkt aber nur **nach vorn**; die Historie
    # bleibt leer, und der Anwender hätte sie Monat für Monat aufmachen müssen.
    #
    # ⚠ **Der Name nennt die Klasse, nicht das eine Feld.** Die Route liefert
    # drei Wetterwerte (Ø Temperatur, Globalstrahlung, Sonnenstunden); heute
    # trägt die Kategorie nur den ersten, weil nur für ihn eine Quelle ohne
    # Netzabruf existiert (die eigene Messreihe). Ein Label „…Ø Temperatur"
    # würde beim zweiten Feld zur Falschaussage.
    #
    # ⛔ **Eine Zeile je Anlage, kein Heiler-Knopf über alles**
    # ([[feedback_kein_grosser_heiler_knopf]]): Die Zeile nennt, wie viele
    # Monate leer sind UND wie viele davon die Messreihe überhaupt erreicht.
    # Für die übrigen sagt sie, dass nur der Auto-Fill im Monat selbst hilft —
    # ein Netzabruf je Monat ist keine Aktion, die eedc von allein auslöst.
    WETTERWERT_FEHLT = "wetterwert_fehlt"
    # v3.45.9: Alt-Tage, die VOR dem Batterie-Vorzeichen-Fix (v3.45.7/8, SoT
    # batterie_kw_spalte: ENTLADUNG positiv) aggregiert wurden, tragen das
    # gespeicherte Batterie-Tagesnetto noch in vertauschter Richtung. Erkennung
    # per Daten-Signal: gespeichertes Netto (summe_batterie_netto_kwh aus
    # TagesZusammenfassung.komponenten_kwh) gegen einen frischen HA-LTS-Read mit
    # aktueller Konvention — entgegengesetztes Vorzeichen bei beidseitig
    # nennenswertem Betrag = Alt-Tag. Bietet einen MANUELLEN Re-Aggregations-
    # Trigger (Einzeltag + Bereich, max 31 Tage/Lauf) — NIE als Start-Migration
    # (feedback_migration_startup_kein_http: der v3.45.7-Versuch hat das Add-on
    # gebrickt). Nur HA-LTS-Modus; Standalone hat keine Referenz zum Vergleich.
    BATTERIE_VORZEICHEN_HISTORIE = "batterie_vorzeichen_historie"
    # N-239 (2026-08-12): Anlagen mit MEHREREN Speichern, deren Historie vor
    # dem Fix aggregiert wurde. Bis dahin nahm `_get_soc_history` den ERSTEN
    # gemappten SoC-Sensor und brach ab — `soc_prozent` trug den Ladestand
    # eines Geräts, während Vollzyklen, SoC-Hübe, Potential-Heatmap und
    # Sizing-Kalibrierung ihn als anlagenweit lasen. Erkennung ohne HA-Read
    # und ohne Heuristik: ≥ 2 Speicher mit gemapptem SoC-Sensor UND Stunden
    # mit `soc_je_speicher IS NULL` — die Spalte gibt es erst seit dem Fix,
    # ihr Fehlen IST die Signatur. Aktion = dieselbe Neu-Aggregation wie beim
    # Vorzeichen-Befund, user-getriggert, NIE als Start-Migration
    # (feedback_migration_startup_kein_http, feedback_kein_grosser_heiler_knopf).
    # Anlagen mit EINEM Speicher tauchen hier nie auf — dort war die alte
    # Rechnung wertgleich (s. `anlagen_soc_prozent`).
    SOC_NUR_EIN_SPEICHER = "soc_nur_ein_speicher"
    # Teil 2u «Netzstrom über den Speicher» (Regel 3, Gernot 26.11.2026): der Speicher lädt aus dem Netz, ein
    # Netzlade-Zähler ist nicht zugeordnet — eedc kennt die Herkunft der Entladung nicht und schätzt nichts. Sprung zur
    # Zuordnung des Felds «Netzladung» am Speicher (`datenquelle/speicher.py`).
    SPEICHER_NETZLADUNG = "speicher_netzladung"
    # v4.0.4 (Nachlauf v4.0.3): Tage, an denen ein Zähler zugeordnet ist und
    # HA-Statistics einen Wert liefert, die gespeicherte Tageszeile aber leer
    # bzw. 0 ist. Genau die Lücke, in der drei Melder nach dem v4.0.3-Fix
    # hängenblieben: die Zuordnung ist geheilt, die Historie bleibt leer, und
    # „Zähler-Abdeckung: OK" ist technisch richtig, für den Anwender aber
    # irreführend. Erkennung per Daten-Signal (frischer HA-LTS-Read gegen die
    # gespeicherte TagesZusammenfassung), Aktion = Bereichs- + Einzeltag-
    # Reparatur — user-getriggert, NIE als Start-Migration
    # (feedback_migration_startup_kein_http, feedback_kein_grosser_heiler_knopf).
    # Abgrenzung: PV auf bestehenden Tageszeilen gehört DATENQUELLE_DRIFT —
    # kein zweiter Turm über denselben Sachverhalt.
    TAGESWERTE_FEHLEN = "tageswerte_fehlen"
    # v4.0.10 (N-161): eedc und Home Assistant laufen in verschiedenen Zeitzonen.
    # eedc mischt zwei Zeitwelten — 28 Stellen rechnen hart in
    # `ZoneInfo("Europe/Berlin")`, 85 Stellen nehmen die Systemzeit
    # (`date.today()`). Solange der Container auf der HA-Zeitzone steht, sind
    # beide deckungsgleich; auf UTC — dem Docker-Default ohne `TZ` — driften sie
    # **an der Tageskante**, also genau dort, wo Tageszeilen entstehen.
    # Verglichen wird der aktuelle **UTC-Offset**, nicht der Zonenname: Wien,
    # Zürich und Amsterdam teilen sich Berlins Offset, ein Namensvergleich
    # meldete dort einen Fehler, den es nicht gibt. Ohne erreichbares HA
    # schweigt der Check (kein Hinweis, den niemand auflösen kann — P-6).
    # Bereits schief gespeicherte Tage heilt er NICHT und behauptet das auch
    # nicht: er misst den Zustand von jetzt.
    ZEITZONE_ABWEICHUNG = "zeitzone_abweichung"
    # Konzept-Wirtschaftlichkeit §8.1, Regel 1: dieselbe Bezeichnung taucht an
    # einer Komponente in mehreren Monaten als sonstige Position auf. Das Modell
    # verlagert die Entscheidung „einmalig oder wiederkehrend" vom Code zum
    # **Erfassungsort** (§2) — genau dort kann ein Anwender es verfehlen, und
    # nur dort ist es erkennbar. Erkannt wird die **Wiederholung**, nie die
    # Bedeutung eines Wortes: aus „Restwert" oder „Förderung" auf einen
    # Kapitalzufluss zu schließen wäre eine erfundene Regel über Freitext
    # (§8.1, ⛔-Kasten; dieselbe Klasse wie das verworfene Feld `art`).
    POSITION_WIEDERKEHREND = "position_wiederkehrend"
    # §8.1, Regel 2: der Jahresbetrag ist an der Komponente gepflegt **und**
    # derselbe Posten wird zusätzlich monatlich gebucht. Im Monatsabschluss
    # gehört nur die **Abweichung** vom Plan (§2/3) — sonst zählt der Betrag
    # doppelt. Beide Regeln sind Hinweise, keine Fehler, und beide nennen einen
    # Weg zur Behebung statt eines „Akzeptiert"-Knopfs
    # ([[feedback_daten_checker_kein_akzeptiert]]).
    POSITION_DOPPELERFASSUNG = "position_doppelerfassung"
    # #263 K-2: Eine Split-Klimaanlage (`wp_art = luft_luft`) heizt und kühlt
    # über DENSELBEN Zähler. Ohne zugeordneten Modus-Sensor kann eedc nicht
    # sagen, welcher Teil des Stroms ins Heizen ging — die Aufteilung ist aus
    # keinem vorhandenen Feld rekonstruierbar. INFO, nie WARNING: das Feld ist
    # optional, ohne es rechnet alles weiter wie bisher, nur ohne Aufteilung.
    #
    # ⚠ **Nur bei `luft_luft`, obwohl das FELD jeder Wärmepumpe angeboten wird**
    # (Konzept §7 E-E). Das ist kein Widerspruch, sondern dieselbe Trennlinie
    # wie bei F-41: *Messbarkeit hängt an der Bauart, Bewertbarkeit an der
    # Pflege.* Ob ein Gerät überhaupt kühlen kann, ist Bauart — eine
    # Luft-Wasser-Wärmepumpe bekäme sonst einen Hinweis auf eine Aufteilung,
    # die sie nicht hat. Wer trotzdem eine Kühlfunktion hat, findet das Feld
    # auf der Zuordnungs-Fläche.
    KLIMA_MODUS_SENSOR = "klima_modus_sensor"
    # P-433-0 (Konzept #433 E12 b, 24.10.2026): der zugeordnete Betriebsmodus-Sensor liefert einen Wert, der nicht in
    # der Werte-Tabelle steht (`core/betriebsmodus.py::_ZUSTAND_ZU_KANON`) — etwa die Slugs eines eigenen
    # Prioritäts-Template-Sensors (`heating`, `standby`, `pool`). eedc zählt diese Stunden still als `unbestimmt`, ihr
    # Strom steht unter „nicht aufgeteilt“. KLIMA_MODUS_SENSOR meldet nur den FEHLENDEN Sensor; dieser Fall war
    # ungedeckt. INFO, je Gerät, mit der Werte-Liste aus dem Kanon. Gelesen wird der aktuelle HA-State (Muster
    # `_check_sensor_mapping_einheit`); ohne HA, bei `unknown`/`unavailable` und für die bewusst unbestimmten Zustände
    # (`auto`, `heat_cool`, `automatik`) keine Meldung. Kein Reparatur-Knopf — der Weg ist ein Template-Sensor in HA.
    KLIMA_MODUS_WERT = "klima_modus_wert"
    # P-433-2b K1 (Blatt §5a, E12-Muster von KLIMA_MODUS_WERT): ein zugeordneter Zustand der E-Mobilität (Ladezustand,
    # Lademodus, Fahrzeug-Ladezustand, Standort) liefert einen Wert, der nicht in der Werte-Tabelle steht
    # (`core/zustands_kanon.py`). eedc zeigt dann keinen Chip — still, ohne diesen Hinweis. INFO je Gerät und Feld mit
    # der Werte-Liste aus dem Kanon; gelesen wird der aktuelle Wert (HA-State bzw. MQTT-Inbound-Cache).
    EMOB_ZUSTAND_WERT = "emob_zustand_wert"
    # P-433-2b K2a (Bauplan K2 K2-10, P8 / #431-Prinzip): die Steuerung meldet am Ladepunkt einen Fahrzeugnamen
    # (`fahrzeug_am_ladepunkt`), den kein E-Auto der Anlage als «Kennung in der Steuerung» trägt. Die Wallbox-Karte sagt
    # dann nur «Fahrzeug der Steuerung unbekannt» (D2: Rohtext nicht auf der Karte); hier stehen Rohtext und Handgriff.
    # INFO je Wallbox, gelesen wird der aktuelle Wert; ein leerer Text (Gast) meldet nichts.
    EMOB_KENNUNG_UNBEKANNT = "emob_kennung_unbekannt"
    # N-767 (24.10.2026): ein eigener Wärmepumpen-Tarif, dessen Arbeitspreis vom allgemeinen abweicht. eedc bewertet
    # jede Eigenverbrauchs-kWh zum Haushaltstarif — auch die, die die Wärmepumpe verbraucht hat; ihr PV-Anteil ist
    # unbekannt. Benannte Grenze (BERECHNUNGEN, Kasten „Der WP-Strom trägt den vollen Netztarif"), keine Zahl wird
    # geändert. INFO mit der Obergrenze (WP-Strom der letzten 12 abgeschlossenen Monate × Tarifdifferenz) — nur, wenn
    # WP-Strom gemessen ist. Kein Reparatur-Knopf: es gibt nichts zu reparieren.
    WP_EIGENER_TARIF = "wp_eigener_tarif"
    # #377 / N-294 (D3, 22.08.2026): Ein Zählerstand ist eine BESTANDSgröße und
    # läuft nicht rückwärts. Fällt er doch, ist nicht die Menge negativ — die
    # **Reihe** ist gebrochen: Zähler getauscht ohne Stilllegung, Sensor
    # ersetzt, oder der gemischte Fall aus Sensor und Handeingabe.
    #
    # **Eigene Kategorie, nicht MONATSDATEN_PLAUSIBILITAET** (Entscheid Gernot
    # 22.08.): Der Bruch hat mit der Monatszeile nichts zu tun — er kann
    # zwischen zwei Stunden-Snapshots liegen, und die Kategorie trägt außerdem
    # die beiden anderen Zähler-Aussagen (gar keine Quelle, auf inaktiv
    # gesetzt), die auch keine Monatsdaten-Fragen sind.
    #
    # ⛔ **Ohne Reparatur-Action, und das ist der Punkt** (Konzept #377 §4):
    # eedc kann den Bruch nicht heilen, ohne zu raten, welcher der beiden
    # Stände „richtig" ist. Es gibt einen Weg, und der ist eine Entscheidung
    # des Anwenders — **erklären und den Weg danebenstellen, nicht heilen**
    # ([[feedback_kein_grosser_heiler_knopf]] ·
    # [[feedback_daten_checker_kein_akzeptiert]]).
    ZAEHLERSTAND_REIHE = "zaehlerstand_reihe"
    # Discussion #394 (gruaGit, 23.08.2026): Der Monatsdurchschnitts-Benzinpreis
    # aus dem EU Weekly Oil Bulletin fehlt in einer Monatszeile. Er ist die
    # Grundlage des E-Auto-Alternativvergleichs (Fortschritt, kumulierte
    # Ersparnis) — fehlt er, rechnet die Kette still mit dem Modellwert
    # (Investitions-Parameter bzw. 1,65 €/L) weiter, und im Monatsabschluss
    # steht ein leeres Feld ohne Erklärung.
    #
    # ⭐ **MIT Reparatur-Action, anders als ZAEHLERSTAND_REIHE darüber:** Hier muss
    # nichts geraten werden — die Wochenpreise sind öffentlich, das
    # Nachpflegen ist eindeutig, und der Pfad existiert seit Etappe 3d
    # (RepairOperationType.KRAFTSTOFFPREIS_BACKFILL). Er war nur von nirgends
    # aus erreichbar außer über die Reparatur-Werkbank.
    VERGLEICHSPREIS_FEHLT = "vergleichspreis_fehlt"
    # 4.12.2026: in Home Assistant stehen noch MQTT-Sensoren gelöschter Anlagen (Broker beim Löschen nicht erreichbar, oder
    # gelöscht, bevor «Anlage löschen» sie mitnahm). Der Befund gehört keiner Anlage und steht bei jeder gleich; er liest nur
    # die Ablage des Nacht-Laufs (`services/mqtt_export_reste.py`), nie den Broker. Erzeuger `mqtt_export.py`.
    MQTT_EXPORT_RESTE = "mqtt_export_reste"


@dataclass
class Ziel:
    """Sprung-Ziel eines Befunds (Etappe E2, Konzept Daten-Checker §3.1 R2/§3.3) — gebaut nur über `ziele.py`.

    `bereich` = Einstellungs-Kategorie (`einstellungenKatalog.tsx`) bzw. `komponenten-hub`; `block` = Block-Id im Bereich;
    `params` = Deep-Link-Parameter (Schema Konzept §3.3: `erfassen`, `bearbeiten`, `neu`, `tarif`, `art`, `ab`, `geraet`,
    `feld`, `karte`, `plan`, `wizard`, seit N-799 S2 `befund` — der Sprung auf einen Befund des Checkers, seit Sensorwechsel U3 b
    `getauscht` — «Zähler getauscht»; seit E4 liest jede Zielseite jeden davon — Wächter W-5 `src/test/sprungziele.test.ts`);
    `anker` = das Element, auf dem der Sprung landen soll (Formular-Name, Feld-Schlüssel oder `data-karte`).
    """
    bereich: str
    block: Optional[str] = None
    params: dict = field(default_factory=dict)
    anker: Optional[str] = None


@dataclass
class Aktion:
    """Inline-Handgriff eines Befunds in **Plan/Execute-Form** (Etappe E3, Konzept §3.1 R6): `operation` ist ein Wert von
    `repair_orchestrator.RepairOperationType`, `params` sind die Plan-Parameter ohne `anlage_id` (die Anlage trägt der
    Prüflauf). Der Client ruft `POST /api/repair/plan` → Vorschau → `POST /api/repair/execute/{plan_id}`.
    Der Knopf-Text kommt aus dem Katalog (`handgriffe.knopf_text`, `CheckErgebnis.knopf`)."""
    operation: str
    params: dict


#: Parameter des Ziel-Schemas in der Reihenfolge, in der sie im Link stehen (Konzept §3.3; E4: volle Lesart). Jede Zielseite
#: liest jeden Parameter, den ein Ziel-Bauer für sie erzeugt (W-5: `frontend/src/test/sprungziele.test.ts` liest
#: `tests/fixtures/sprungziele.json`, erzeugt aus den Ziel-Bauern).
ZIEL_PARAMETER = ("erfassen", "bearbeiten", "neu", "tarif", "art", "ab", "geraet", "feld", "karte", "plan", "operation",
                  "kanal", "zeitpunkt", "wizard", "befund", "getauscht", "von", "bis", "datum")


def link_aus_ziel(ziel: Optional[Ziel]) -> Optional[str]:
    """Der Link eines `Ziel` (E4: alle Parameter des Schemas). `block=` entfällt, wo `erfassen` den Monatsdaten-Block
    selbst aufklappt; die Datenquellen-Fläche leitet ihren Block aus `geraet`/`feld` ab (kein Katalog-Block)."""
    if ziel is None:
        return None
    if ziel.bereich == "komponenten-hub":
        return f"/komponenten/{ziel.block}?geraet={ziel.params['geraet']}"
    teile = [f"block={ziel.block}"] if ziel.block and "erfassen" not in ziel.params else []
    teile += [f"{k}={ziel.params[k]}" for k in ZIEL_PARAMETER if ziel.params.get(k) is not None]
    return f"/einstellungen/{ziel.bereich}" + (f"?{'&'.join(teile)}" if teile else "")


@dataclass
class Gruppe:
    """Gruppenzeile eines Befunds (Etappe E5, Konzept §6 V2): gleiche Befunde eines Codes (je Gerät/Feld) stehen in der
    Oberfläche als **eine** Zeile mit Gliedern — jedes Glied bleibt ein Befund mit eigenem Handgriff (Zählung unverändert).
    Gebildet nach dem Prüflauf in `gruppen.py`; `titel`/`details` aus dem Katalog (`handgriffe.GRUPPEN`), `glied` aus dem
    Datum bzw. Monat des Befunds, `weitere` = Befunde über der Anzeige-Grenze des Erzeugers (die frühere Restzeile)."""
    schluessel: str
    titel: str
    glied: str
    weitere: int = 0
    details: Optional[str] = None


@dataclass
class CheckErgebnis:
    """Ein Befund. Der Handgriff steht in `ziel` (Sprung) bzw. `action` (Aktion); die Altfelder `link`/`action_*` sind mit
    Etappe E5 entfallen (Wächter W-3). `knopf` ist der Knopf-Text aller drei Klassen, abgeleitet aus Katalog und Klasse
    (E5.7 L1); `gruppe` setzt der Gruppenbau nach dem Prüflauf (E5 V2). Kein Erzeuger setzt `knopf` oder `gruppe`."""
    kategorie: str
    schwere: str
    meldung: str
    details: Optional[str] = None
    # E2: Sprung-Ziel (Teil B) bzw. Inline-Handgriff; die Klasse ist abgeleitet (Aktion · Sprung · Auskunft).
    ziel: Optional[Ziel] = None
    action: Optional[Aktion] = None
    # IA-V4 #243: optionale Komponenten-Zuordnung. Nur komponenten-bezogene
    # Checks (Stammdaten/Monatsdaten/Energieprofil-Abdeckung/E-Mob-Pflege je
    # Investition) füllen das Feld, damit der Komponenten-Hub seine Befunde
    # sauber je Gerät filtern kann. Anlagen-aggregierte Werte-Anomalien
    # (Plausibilität, Drift, Provenance) lassen es bewusst None — die gehören
    # in den Reparatur-Pfad, nicht in den Hub.
    investition_id: Optional[int] = None
    # Etappe E1 «Diagnose-Paket» (10.11.2026, Konzept Daten-Checker §3.1 R5): die Zahlen der Meldung zusätzlich
    # strukturiert — für das Diagnose-Paket und die Zahlen-Invarianz des Text-Golden-Masters; keine neue Rechnung,
    # nur Werte, die der Erzeuger für seinen Text ohnehin hat. `code` = Befund-Schlüssel (Erhebung Teil B), seit E2
    # an jedem Erzeuger (Wächter W-1, Katalog `handgriffe.py`).
    werte: Optional[dict] = None
    code: Optional[str] = None
    gruppe: Optional[Gruppe] = None

    @property
    def klasse(self) -> str:
        """Laufzeit-Klasse (R2): Aktion vor Sprung vor Auskunft. Der Katalog führt die Soll-Klasse je Code."""
        return "aktion" if self.action else ("sprung" if self.ziel else "auskunft")

    @property
    def knopf(self) -> Optional[str]:
        """Knopf-Text des einen Handgriffs (E5.7 L1): Aktion aus der Operation, Sprung aus dem Katalog, Auskunft «Was gilt»,
        OK ohne Knopf (`handgriffe.knopf_fuer`)."""
        from backend.services.daten_checker.handgriffe import knopf_fuer

        return knopf_fuer(self)


@dataclass
class MonatsdatenAbdeckung:
    vorhanden: int
    erwartet: int
    prozent: float


@dataclass
class DatenCheckResult:
    anlage_id: int
    anlage_name: str
    ergebnisse: list[CheckErgebnis]
    zusammenfassung: dict
    monatsdaten_abdeckung: Optional[MonatsdatenAbdeckung] = None
    # E5 V4: Prüfungen, die in dieser Installation nicht laufen können (Abbruchpfade der Erzeuger: kein Home Assistant,
    # MQTT-Import aus) — je `{"pruefung": …, "grund": …}`; die Oberfläche zählt sie im Kopf.
    nicht_ausfuehrbar: list = field(default_factory=list)


# ─── Konstanten / Labels ───────────────────────────────────────────────────

# Ziel aller „hier zuordnen"-Verweise. Der frühere Sensor-Mapping-Wizard ist mit
# v4.0.0 durch die Datenquellen-Fläche abgelöst; `/einstellungen/sensor-mapping`
# leitet zwar um (`routeManifest.ts`), stand aber weiter als sichtbarer Link in
# den Meldungen. Eine Konstante, damit die sechs Fundstellen nicht wieder
# auseinanderlaufen.
LINK_DATENQUELLEN = "/einstellungen/datenquellen"

# Ziel der Connector-Hinweise (F-51, #390). Der Ausweg bei fehlenden Snapshots
# ist „Jetzt ablesen" im Geräte-Connector-Assistenten — der liegt unter
# Integration → Import-Assistenten, NICHT auf der Datenquellen-Fläche. Dorthin
# zeigte der Hinweis bis v4.0.22 und ließ den Melder ohne Weg stehen.
LINK_INTEGRATION = "/einstellungen/integration"

# Ziele auf der Daten-Fläche selbst (Radiocarbonat, simon42 T89667 #268).
# ⚠ Der Daten-Checker läuft als Block IN `/einstellungen/daten`. Ein Link auf
# eine Alt-Route, die dorthin umgeleitet wird (`einstellungen/monatsdaten`,
# `einstellungen/energieprofil` → `daten`, s. `routeManifest.ts`), navigiert
# also auf die Seite, auf der der Anwender bereits steht: der „Beheben"-Knopf
# tut sichtbar NICHTS. Achtzehn Meldungen liefen so ins Leere.
# Der Ausweg liegt seit dem V4-Flip bereit und wird hier benutzt: `?block=<id>`
# klappt einen Katalog-Block auf, `?erfassen=YYYY-MM` klappt den Monatsdaten-
# Block auf UND öffnet die Erfassung des Monats (`EinstellungenV4.tsx:186`,
# `MonatsdatenTeile.tsx:344`). Beide tragen einen Query, den die Seite liest —
# deshalb wirkt die Navigation auch von der Seite auf sich selbst.
LINK_MONATSDATEN = "/einstellungen/daten?block=monatsdaten"
# #440 (gruaGit, 10.11.2026): `&karte=werkbank` springt im aufgeklappten Block zur Reparatur-Werkbank
# (`data-karte="werkbank"`, `useKarteAnspringen`). Jede Meldung mit diesem Link nennt als Handgriff eine Operation
# der Werkbank (Tag/Bereich neu aggregieren, Wetterreihe nachziehen, Wetterquelle festhalten, Benzinpreise,
# HA-Spiegel); die Werkbank liegt am Ende des Blocks — ohne Sprung sah der Klick auf «Beheben» wirkungslos aus.
LINK_ENERGIEPROFIL = "/einstellungen/daten?block=energieprofil&karte=werkbank"

# N-790 (ottokar, simon42 PN T95600): der Handgriff der Befunde «eedc ≠ Home Assistant» an einer Anlage mit HA-Spiegel —
# Drift (beide Achsen), Zählersprung, Rückgang. Der Knopf ruft `POST /api/energie-profil/{id}/spiegel-abgleich-tag`
# (Abgleich mit der HA-Statistik, danach der Tag neu aufgebaut); «Tag reparieren» allein liest an einem Kanal-Tag
# denselben Spiegel, der die Abweichung trägt.
AKTION_SPIEGEL_ABGLEICH_TAG = "spiegel_abgleich_tag"


def aktion_spiegel_abgleich_tag(anlage_id: int, datum) -> Aktion:
    """Die Aktion «Aus Home Assistant neu übernehmen» eines ``CheckErgebnis`` (``datum``: ``date``) — Operation
    ``SPIEGEL_ABGLEICH_TAG`` (E3, ``services/repair_operationen_checker.py``). ``anlage_id`` bleibt Argument der Aufrufer."""
    return Aktion(AKTION_SPIEGEL_ABGLEICH_TAG, {"datum": datum.isoformat()})


def link_monat_erfassen(label: str) -> str:
    """`"MM/YYYY"` → Deep-Link, der die Erfassung genau dieses Monats öffnet.

    Fällt auf den bloßen Block-Aufklapper zurück, wenn das Label nicht die
    erwartete Form hat — ein Link, der die Fläche zeigt, ist immer noch besser
    als einer, der nichts tut.
    """
    teile = (label or "").split("/")
    if len(teile) == 2 and teile[0].isdigit() and teile[1].isdigit():
        monat, jahr = teile
        return f"/einstellungen/daten?erfassen={jahr}-{int(monat):02d}"
    return LINK_MONATSDATEN

# Sprechende Kurz-Labels für Provenance-Quellen (Daten-Checker Detail-Zeile,
# Safi105 #301). Die technischen Source-Strings aus core/source_priority.py
# (z. B. "manual:form", "external:cloud_import:fronius_solarweb") sollen dem
# Anwender als „manuell" / „Cloud-Import (Fronius)" begegnen.
#: Herkünfte, die eedc selbst schreibt (`core/source_priority.py`), als Anwender-Wort (Päckchen «Kleineres» 16.11.2026,
#: N3): `auto:kanal_tag` ist die Tageszeile eines Tags aus dem gespiegelten HA-Zähler — die Oberfläche nennt das
#: «HA-Spiegel»; `legacy:unknown` ist der Bestand der Erst-Migration ohne bekannte Herkunft. `fallback:*` vergibt kein
#: Produktivpfad (Kommentar dort) und bleibt ohne Wort.
_QUELLE_WORT = {
    "auto:monatsabschluss": "Monatsabschluss",
    "auto:kanal_tag": "Gespeicherte Stundenwerte aus Home Assistant",
    "auto:gespeicherte_stunden": "Gespeicherte Stundenwerte",
    "auto:preserve_restore": "Wiederherstellung",
    "auto:demo_data": "Demo-Daten",
    "legacy:unknown": "Altbestand",
}


def _quelle_label(source: str) -> str:
    s = (source or "").strip()
    if not s:
        return ""
    if s == "repair":
        return "Reparatur"
    if s in _QUELLE_WORT:
        return _QUELLE_WORT[s]
    if s.startswith("manual:"):
        return "manuell"
    if s.startswith("external:ha_statistics"):
        return "HA-Statistik"
    if s.startswith("external:cloud_import:"):
        provider = s.split(":")[-1].split("_")[0].capitalize()
        return f"Cloud-Import ({provider})"
    if s.startswith("external:"):
        return s.split(":", 1)[1].replace("_", " ")
    return s
