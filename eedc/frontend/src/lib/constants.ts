/**
 * Zentrale Konstanten für das gesamte Frontend.
 *
 * Monatsnamen, Investitionstyp-Labels und andere wiederverwendbare
 * Definitionen, die in vielen Seiten dupliziert waren.
 */

import type { InvestitionTyp } from '../types'

// ─── z-Index-Skala ───────────────────────────────────────────────────────────

/**
 * Tooltip-Layer (P3-Kanon): über Modals (z-50) und Popovers. Für className
 * die Tailwind-Entsprechung `z-[10000]` verwenden — dieser Wert ist die SoT
 * für JS-Inline-Styles (z. B. `useTouchTitleTooltip`).
 */
export const Z_TOOLTIP = 10000

// ─── Monatsnamen ─────────────────────────────────────────────────────────────

/** Kurze Monatsnamen, 1-basiert (Index 0 = leer). Für Chart-Labels, Tabellen. */
export const MONAT_KURZ = ['', 'Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']

/** Volle Monatsnamen, 1-basiert (Index 0 = leer). Für Überschriften, Formulare. */
export const MONAT_NAMEN = ['', 'Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']

// ─── Wochentagsnamen (R3b S7: SoT statt 7 lokaler Kopien) ────────────────────

/**
 * Kurze Wochentagsnamen — **Index = `Date.getDay()` (0 = Sonntag)**.
 * Mo-first-Ansichten (Kalender-Header, Backend-`wochentag` = Python-weekday
 * 0 = Montag) leiten per Rotation ab: `[...WT_KURZ.slice(1), WT_KURZ[0]]` —
 * KEINE zweite Basis-Konstante (Off-by-one-Falle, s. DatumPicker/EnergieprofilTab).
 */
export const WT_KURZ = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa']

/** Volle Wochentagsnamen — Index = `Date.getDay()` (0 = Sonntag). */
export const WT_LANG = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag']

// ─── Investitionstyp-Labels ──────────────────────────────────────────────────

/** Lesbare Labels für Investitionstypen. */
export const TYP_LABELS: Record<string, string> = {
  'pv-module': 'PV-Module',
  'wechselrichter': 'Wechselrichter',
  'speicher': 'Speicher',
  'e-auto': 'E-Auto',
  'wallbox': 'Wallbox',
  'waermepumpe': 'Wärmepumpe',
  'balkonkraftwerk': 'Balkonkraftwerk',
  'sonstiges': 'Sonstiges',
  'pv-system': 'PV-System',
}

/** Lesbare Labels für Wärmepumpen-Arten (`WPArt` in lib/investitionParameter.ts). */
export const WP_ART_LABELS: Record<string, string> = {
  luft_wasser: 'Luft/Wasser',
  sole_wasser: 'Sole/Wasser',
  grundwasser: 'Grundwasser',
  luft_luft: 'Luft/Luft',
  brauchwasser: 'Brauchwasser',
}

/**
 * Daten-Provenance: Roh-Enum → Klartext-Label (R3b S7/ORD-4 — vorher 3 lokale,
 * bereits gedriftete Kopien in Tag-/Monat-/JahrRahmen). EINE Map für BEIDE
 * Enums: `TagWerte.datenquelle` UND `feld_quellen[*].quelle`
 * (`api/routes/aktueller_monat.py` emittiert ha_statistics/local_connector/
 * gespeichert/mqtt_inbound — die alten 6-Key-Maps kannten KEINEN davon, daher
 * standen Roh-Enums in der UI, [[feedback_typ_labels_pattern]]).
 * Unbekannte Werte: Konsumenten fallen auf den Roh-Wert zurück (`?? quelle`).
 */
export const DATENQUELLE_LABELS: Record<string, string> = {
  ha_sensor: 'HA',
  ha_statistics: 'HA-Statistik',
  ha_statistiken: 'HA-Statistik',
  mqtt: 'MQTT',
  mqtt_inbound: 'MQTT',
  connector: 'Connector',
  local_connector: 'Connector',
  scheduler: 'gespeichert',
  gespeichert: 'gespeichert',
  // N-472: die fünfte Quelle des laufenden Monats — Σ über die lokal
  // aggregierten Tage. Sie heißt bewusst NICHT „gespeichert": dahinter steckt
  // kein Monatsabschluss, und wer danach sucht, findet keine Zeile.
  tagesebene: 'Tageswerte',
  monatsabschluss: 'Abschluss',
  manuell: 'manuell',
  wetter_prognose: 'Prognose',
  csv: 'CSV',
  custom_import: 'Import',
  portal_import: 'Import',
}

/** Sonstiges-Investitionen: `kategorie`-Enum → Label (R3b S7/ORD-5 — vorher 3 lokale Kopien). */
export const SONSTIGES_KATEGORIE_LABELS: Record<string, string> = {
  erzeuger: 'Erzeuger',
  verbraucher: 'Verbraucher',
  // §9.2 — der dritte Weg: weder Eigenverbrauch noch Netz-Einspeisung.
  abgabe: 'Abgabe an Dritte',
  speicher: 'Speicher',
  // #377 — der dritte Zustand, ohne Stromrichtung.
  zaehler: 'Verbrauchszähler',
}

/**
 * #377: Medium-Art eines Verbrauchszählers → Label. Reine Anzeige.
 * Spiegel von `core/investition_parameter.py::ZAEHLER_ARTEN`.
 */
export const ZAEHLER_ART_LABELS: Record<string, string> = {
  gas: 'Gas',
  wasser: 'Wasser',
  heizoel: 'Heizöl',
  pellets: 'Pellets',
  fluessiggas: 'Flüssiggas',
  sonstiges: 'Sonstiges',
}

/**
 * Anzeige-Reihenfolge der DB-Investitions-Typen — Single Source of Truth.
 * Reihenfolge: Wechselrichter → PV-Module → Speicher → Balkonkraftwerk →
 * Verbraucher nach Wirkung auf Hausverbrauch (#214 detLAN: WP vor Wallbox).
 * `pv-system` ist nicht enthalten — virtueller Aggregat-Typ in der ROI-Tabelle
 * mit eigenem Container, wird nicht in dieser Reihe sortiert.
 * Spiegel im Backend: `backend/utils/investition_filter.py:INVESTITION_TYP_ORDER`.
 */
export const INVESTITION_TYP_ORDER: InvestitionTyp[] = [
  'wechselrichter',
  'pv-module',
  'speicher',
  'balkonkraftwerk',
  'waermepumpe',
  'wallbox',
  'e-auto',
  'sonstiges',
]

/** Sort-Comparator für Listen mit `.typ`-Feld. Unbekannte Typen ans Ende. */
export function compareTyp(a: { typ?: string | null }, b: { typ?: string | null }): number {
  const len = INVESTITION_TYP_ORDER.length
  const idxA = a.typ ? (INVESTITION_TYP_ORDER as readonly string[]).indexOf(a.typ) : -1
  const idxB = b.typ ? (INVESTITION_TYP_ORDER as readonly string[]).indexOf(b.typ) : -1
  return (idxA === -1 ? len : idxA) - (idxB === -1 ? len : idxB)
}

// ─── Regionen (Bundesländer + DACH) ─────────────────────────────────────────

/** Kurzcode → Klartext für deutsche Bundesländer + AT/CH. */
export const REGION_NAMEN: Record<string, string> = {
  BW: 'Baden-Württemberg',
  BY: 'Bayern',
  BE: 'Berlin',
  BB: 'Brandenburg',
  HB: 'Bremen',
  HH: 'Hamburg',
  HE: 'Hessen',
  MV: 'Mecklenburg-Vorpommern',
  NI: 'Niedersachsen',
  NW: 'Nordrhein-Westfalen',
  RP: 'Rheinland-Pfalz',
  SL: 'Saarland',
  SN: 'Sachsen',
  ST: 'Sachsen-Anhalt',
  SH: 'Schleswig-Holstein',
  TH: 'Thüringen',
  AT: 'Österreich',
  CH: 'Schweiz',
  XX: 'Unbekannt',
}

// ─── Komponenten-Aggregation ─────────────────────────────────────────────────

/**
 * Key-Prefixe in `TagesZusammenfassung.komponenten_kwh`, die zur PV-Tages-
 * erzeugung beitragen (z. B. für die PV-Ertrag-Spalte der Energieprofil-
 * Tagestabelle).
 *
 * Spiegel im Backend: `backend/core/berechnungen/energie.py:PV_KOMPONENTEN_PREFIXE`
 * (Berechnungs-Layer, ADR-001). Ein neues PV-Prefix muss in BEIDEN Dateien
 * ergänzt werden — sonst entsteht Drift wie bei der BKW-Doppelzählung.
 */
export const PV_KOMPONENTEN_PREFIXE = ['pv_', 'bkw_'] as const

// ─── Saison-Fenster ──────────────────────────────────────────────────────────

/**
 * Fokus-Fenster für Saison-Vergleiche (WP-Saisonvergleich im Cockpit, #195).
 *
 * `startMonat` ist der erste Monat der Saison; Monate kleiner als `startMonat`
 * zählen zum Folgejahr (Jahresgrenzen-Überlauf bei Winter/Heizperiode). Die
 * Fenster überlappen bewusst — es sind alternative Fokus-Fenster, keine
 * Partition des Jahres. Bekommt #195 Punkt 3 (HDD) ein Backend-Pendant, ist
 * diese Map die Spiegel-Vorlage.
 *
 * ⭐ **Der Fall ist eingetreten und bewusst OHNE Spiegel gelöst** (12.09.2026,
 * Wetternormierung SOLL §4.1): Das Backend liefert die Heizgradtage **je
 * Monat**; welche Monate ein Fenster fasst, entscheidet weiterhin allein der
 * Client — genau wie schon bei Σ Q / Σ E. Ein Backend-Pendant hätte ein zweites
 * Paar für `check:spiegel-backend` erzeugt, ohne dass eine Backend-Sicht die
 * Fenster je bräuchte.
 */
export const SAISON_FENSTER = {
  winter:      { label: 'Winter',      bereich: 'Nov–Feb', startMonat: 11, monate: [11, 12, 1, 2] },
  heizperiode: { label: 'Heizperiode', bereich: 'Okt–Apr', startMonat: 10, monate: [10, 11, 12, 1, 2, 3, 4] },
  sommer:      { label: 'Sommer',      bereich: 'Jun–Aug', startMonat: 6,  monate: [6, 7, 8] },
} as const

// ─── Speicher-Wirtschaftlichkeit: Quellen-Labels (Etappe C, #264) ────────────

/**
 * Klartext-Labels für die `quelle`-Felder der Speicher-KPIs (effektiver
 * Ladepreis, η-IST). Roh-Enum-Werte gehören nie in die UI — diese Maps sind
 * die Spiegel-Vorlage zum Backend (`speicher_wirtschaftlichkeit.py`).
 */
export const LADEPREIS_QUELLE_LABELS: Record<string, string> = {
  'dyn-tarif': 'dyn. Tarif',
  'boersenpreis': 'Börsenpreis',
  // Festpreis-Tarif: kein stündlicher Ladepreis ermittelbar, die Kosten laufen
  // über den Arbeitspreis. NICHT „Datenbasis dünn" — es fehlt nichts.
  'kein-dyn-tarif': 'Festpreis-Tarif',
  'datenbasis-zu-duenn': 'Datenbasis dünn',
  'keine-netzladung': 'keine Netzladung',
  // N-799 F5: die Netzladung stand in einer Stunde nach einer Erfassungslücke (Mengen mehrerer Stunden in einer) —
  // ob und zu welchem Preis aus dem Netz geladen wurde, ist nicht bestimmbar. NICHT „keine Netzladung".
  'erfassungsluecke': 'nicht bestimmbar (Erfassungslücke)',
  'keine-tep-daten': 'keine Profildaten',
  'bezugspreis-fallback': 'Bezugspreis',
  'param': 'Parameter',
}

/**
 * Herkunft des Netzladungs-Preises (Backend `speicher_ladung_netz_preis_quelle`,
 * Preis-Kette in `core/berechnungen/speicher_wirtschaftlichkeit.py`). Als
 * Halbsatz formuliert — die Kachel setzt ihn in Klammern hinter den Kennwert.
 */
export const NETZLADUNG_PREIS_HERKUNFT: Record<string, string> = {
  tep: 'aus der Strompreis-Mitschrift',
  imd: 'aus deiner Eingabe im Monatsabschluss',
  bezugspreis: 'Arbeitspreis deines Tarifs',
  keine: 'keine Netzladung',
}

/**
 * #427 (Melder rapahl): Herkunft der Netzladungs-MENGE in einem Monat ohne Monatsabschluss — laufend
 * oder vergangen, seit Päckchen P (13.10.2026) überall dort, wo Cockpit → Monat auch Ladung/Entladung
 * nennt (Backend `speicher_ladung_netz_herkunft === 'tageswerte'`): die Summe der abgelaufenen Tage,
 * dieselbe Zahl wie Cockpit → Tag. Der Monatsabschluss ersetzt sie.
 */
export const NETZLADUNG_AUS_TAGEN = 'Menge aus Tageswerten: Summe der abgelaufenen Tage (wie Cockpit → Tag), bis zum Monatsabschluss'

/**
 * Die geschätzten Änderungen einer Reparatur-Vorschau (`estimated_changes`).
 *
 * Die Reparatur-Werkbank zeigte bis zum 06.09.2026 die **rohen Schlüssel** des
 * Backends — „0 boundaries_changed · 0 slots_changed · 0 counter_fields_changed"
 * stand so auf Deutsch daneben (Screenshot Knallfrosch, Forum T89667 #304).
 * Regel 0: eine Bezeichnung, die der Anwender liest, ist eine Anzeige und
 * kommt aus einer Label-Map — auch in einem Werkzeug für Fortgeschrittene.
 *
 * Unbekannte Schlüssel bleiben roh stehen (sichtbarer Rückfall statt leerer
 * Chip), damit ein neuer Zähler nicht still verschwindet.
 */
export const REPARATUR_AENDERUNG_LABELS: Record<string, string> = {
  boundaries_changed: 'Zählerstände',
  slots_changed: 'Stundenwerte',
  counter_fields_changed: 'Zählerfelder',
  audit_log_count: 'Audit-Einträge',
  // HA-Bauform S3, E-S3-5: „Werte vor dem Sensorbeginn verwerfen" (Vorschau · Ergebnis)
  kanalzeilen: 'Kanalzeilen vor dem Zeitpunkt',
  bestand_tage: 'Tage mit Werten des Feldes',
  stundenzeilen: 'Stundenzeilen',
  tageszeilen: 'Tageszeilen',
  abschluss_monate: 'Monate mit Abschluss (bleiben)',
  tage_ohne_werte: 'Tage danach ohne Wert',
  kanalzeilen_geloescht: 'Kanalzeilen gelöscht',
  quellen_markiert: 'Quellen markiert',
  stundenzeilen_geleert: 'Stundenzeilen geleert',
  tageszeilen_geleert: 'Tageszeilen geleert',
  felder_geleert: 'Werte geleert',
  // Fund-Päckchen H: „Werte eines Felds vor einem Zeitpunkt verwerfen" (Vorschau · Ergebnis, `services/verwerfen_vor_zeitpunkt.py`)
  zaehlerstaende: 'Zählerstände vor dem Zeitpunkt',
  mqtt_rohwerte: 'MQTT-Rohwerte vor dem Zeitpunkt',
  // Teil 3 (4c): Tage mit Kanalzeilen vor dem Zeitpunkt oder gespeichertem Wert des Felds (`verwerfen_vor_zeitpunkt.geschaetzt`)
  tage_mit_werten: 'Tage mit Werten des Feldes',
  monate_gespeichert: 'Monate mit gespeichertem Monatswert (bleiben)',
  zaehlerstaende_geloescht: 'Zählerstände gelöscht',
  mqtt_rohwerte_geloescht: 'MQTT-Rohwerte gelöscht',
  wechsel_geloescht: 'Sensorwechsel aufgehoben',
  abgeleitet_verworfen: 'abgeleitete Stundenwerte neu zu bilden',
  quelle_geteilt: 'Quellen geteilt',
  tage_neu: 'Tage werden neu gebildet',
  // E3 Daten-Checker: Vorschau-Zähler der Aktionen (eine Zeile im Vorschau-Kasten; Wächter W-4 —
  // keine Mechanik-Wörter, `backend/tests/test_daten_checker_texte.py`).
  anzahl_tage: 'Tage neu aufgebaut',
  tage_mit_bestehender_zusammenfassung: 'davon mit gespeicherten Tageswerten',
  monats_offen: 'Monate erhalten einen Benzinpreis',
  tages_offen: 'Tage erhalten einen Benzinpreis',
  monate_gesamt: 'abgeschlossene Monate',
  monate_mit_werten: 'davon mit Wetterwerten (werden ersetzt)',
  monate_ohne_werte: 'davon ohne Wetterwerte',
  monate_temperatur_gefuellt: 'Monate erhalten eine Ø Temperatur',
  monate_ohne_temperatur: 'Monate ohne Ø Temperatur',
  monate_wert_entfernt: 'Monate verlieren den Wert',
  // 4.12.2026: «MQTT-Sensoren gelöschter Anlagen entfernen» (Vorschau · Ergebnis, `services/mqtt_export_reste.py`)
  geloeschte_anlagen: 'gelöschte Anlagen',
  sensoren_in_ha: 'Sensoren in Home Assistant',
  anlagen_entfernt: 'gelöschte Anlagen geräumt',
  topics_entfernt: 'Einträge am Broker entfernt',
  geraetewerte_zeilen_geloescht: 'Gerätewerte entfernt',
  spiegel_kanaele: 'Zähler aus Home Assistant',
  spiegel_abschnitte: 'Zeitabschnitte',
  tage_neu_aufgebaut: 'Tag neu aufgebaut',
  // K4 Z-A3 (Lab rc66 9.12.2026): «Lücken aus HA-LTS nachfüllen» (Vorschau `repair_orchestrator._plan_vollbackfill` · Ergebnis
  // `_execute_vollbackfill`); `verarbeitet` zählt auch «Tag neu aggregieren» im Bereich (`repair_bereich.py`) — dort ebenfalls Tage.
  tage_im_zeitraum: 'Tage im Zeitraum',
  verarbeitet: 'Tage verarbeitet',
  geschrieben: 'Tage geschrieben',
  uebersprungen_keine_daten: 'Tage ohne Werte in Home Assistant',
  uebersprungen_existiert: 'Tage schon vorhanden (bleiben)',
  // K4 Runde 2: «Tag neu aggregieren» (Ergebnis `repair_orchestrator._execute_reaggregate_day`) — Ziel des zweiten Sprungs nach dem
  // Zurückspielen eines Vollbackups.
  stunden_verfuegbar: 'Stunden mit Werten',
  komponenten_erwartet: 'Gerätewerte erwartet',
  komponenten_geschrieben: 'Gerätewerte geschrieben',
}

/** Einzahl zu `REPARATUR_AENDERUNG_LABELS` für den Zähler 1 (Regel 0a, `lib/plural.ts`) — nur wo sie sich von der
 *  Mehrzahl unterscheidet; ohne Eintrag gilt die Bezeichnung oben. Lab-Probe rc49 (24.11.2026): «1 Zählerstände»,
 *  «1 Quellen markiert», «1 Tage werden neu gebildet» an der Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen». */
export const REPARATUR_AENDERUNG_LABELS_EINZAHL: Record<string, string> = {
  geloeschte_anlagen: 'gelöschte Anlage',
  sensoren_in_ha: 'Sensor in Home Assistant',
  anlagen_entfernt: 'gelöschte Anlage geräumt',
  topics_entfernt: 'Eintrag am Broker entfernt',
  kanalzeilen: 'Kanalzeile vor dem Zeitpunkt',
  tage_mit_werten: 'Tag mit Werten des Feldes',
  kanalzeilen_geloescht: 'Kanalzeile gelöscht',
  quellen_markiert: 'Quelle markiert',
  stundenzeilen_geleert: 'Stundenzeile geleert',
  tageszeilen_geleert: 'Tageszeile geleert',
  felder_geleert: 'Wert geleert',
  zaehlerstaende: 'Zählerstand vor dem Zeitpunkt',
  mqtt_rohwerte: 'MQTT-Rohwert vor dem Zeitpunkt',
  monate_gespeichert: 'Monat mit gespeichertem Monatswert (bleibt)',
  zaehlerstaende_geloescht: 'Zählerstand gelöscht',
  mqtt_rohwerte_geloescht: 'MQTT-Rohwert gelöscht',
  abgeleitet_verworfen: 'abgeleiteter Stundenwert neu zu bilden',
  quelle_geteilt: 'Quelle geteilt',
  tage_neu: 'Tag wird neu gebildet',
  tage_im_zeitraum: 'Tag im Zeitraum',
  verarbeitet: 'Tag verarbeitet',
  geschrieben: 'Tag geschrieben',
  uebersprungen_keine_daten: 'Tag ohne Werte in Home Assistant',
  uebersprungen_existiert: 'Tag schon vorhanden (bleibt)',
  stunden_verfuegbar: 'Stunde mit Werten',
  komponenten_erwartet: 'Gerätewert erwartet',
  komponenten_geschrieben: 'Gerätewert geschrieben',
}

export const WIRKUNGSGRAD_QUELLE_LABELS: Record<string, string> = {
  'fenster_lang': 'Langzeit-Messung',
  'soc_korrigiert': 'SoC-korrigiert',
  'fenster-zu-kurz': 'Fenster zu kurz',
  'keine-ladung': 'keine Ladung',
  'param': 'Parameter',
}

/** Quellen, deren KPI-Wert belastbar ist (Badge neutral statt amber). */
export const QUELLE_BELASTBAR: ReadonlySet<string> = new Set([
  'dyn-tarif', 'boersenpreis', 'fenster_lang', 'soc_korrigiert',
])

/** Werte-Quelle der Solar-Prognose-Anzeige (Backend `anzeige_quelle`).
 *  Beschriftung muss zur Zahl passen: wo der eedc-korrigierte Wert steht, darf
 *  nicht „Open-Meteo" darüberstehen — und beim Fallback nicht „eedc". */
export const PROGNOSE_QUELLE_LABEL: Record<string, string> = {
  'eedc': 'eedc-Prognose (Open-Meteo + Korrektur)',
  'openmeteo': 'Open-Meteo (ohne Korrektur)',
  'gemischt': 'teils eedc-Prognose, teils Open-Meteo',
}

/** Name einer Prognosequelle, wie die Seiten sie nennen (Schlüssel der Routen:
 *  `quelle` in «heute», Güte, Mitschrift). Eine Quelle = überall derselbe Name;
 *  Farbe dazu: `PROGNOSE_QUELLEN_COLORS` / `PROGNOSE_QUELLEN_TEXT`. */
export const PROGNOSE_QUELLEN_NAME: Record<string, string> = {
  eedc: 'eedc',
  openmeteo: 'Open-Meteo',
  solcast: 'Solcast',
  sfml: 'SFML',
  noxcast: 'NoxCast',
}

// ─── Sonstige Konstanten ─────────────────────────────────────────────────────

/** CO2-Emissionsfaktor Strommix Deutschland (kg CO2 pro kWh). */
export const CO2_FAKTOR_KG_KWH = 0.38
