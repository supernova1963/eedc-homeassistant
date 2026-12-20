/**
 * Cockpit API
 *
 * Aggregierte Übersicht für das Cockpit-Dashboard.
 */

import { api } from './client'
import type { AktuellerMonatResponse, WpGeraetZeile, WpMoeglichZeile } from './aktuellerMonat'
import type { BefundVerweis } from './energie_profil'

// =============================================================================
// Types
// =============================================================================

export interface CockpitUebersicht {
  // Energie-Bilanz (kWh)
  pv_erzeugung_kwh: number
  gesamtverbrauch_kwh: number
  netzbezug_kwh: number
  einspeisung_kwh: number
  direktverbrauch_kwh: number
  eigenverbrauch_kwh: number
  /** HA-Bauform E4b: Wandlungsverluste des Zeitraums samt Prozent aus dem
   *  Layer; `null` ohne Anlagenzähler bzw. ohne Monat mit Kanal-Deckung. */
  wandlungsverluste_kwh?: number | null
  wandlungsverluste_bezug_kwh?: number | null
  wandlungsverluste_prozent?: number | null
  /** N-588: bewerteter Eigenverbrauch und Grund nicht bewerteter Wandlungsverluste (Backend). */
  eigenverbrauch_ohne_verluste_kwh?: number | null
  verluste_grund?: string | null

  // Quoten (%)
  autarkie_prozent: number
  eigenverbrauch_quote_prozent: number
  direktverbrauch_quote_prozent: number
  spezifischer_ertrag_kwh_kwp: number | null
  anlagenleistung_kwp: number

  // Speicher aggregiert
  speicher_ladung_kwh: number
  speicher_entladung_kwh: number
  speicher_effizienz_prozent: number | null
  speicher_vollzyklen: number | null
  speicher_kapazitaet_kwh: number
  hat_speicher: boolean

  // Wärmepumpe aggregiert
  wp_waerme_kwh: number
  wp_strom_kwh: number
  wp_cop: number | null
  /** Etappe 1 Lauf 11 (Harte Regel Nr. 6): Σ der Monate mit Wert; `null`, wenn kein Monat einen Wert trägt. */
  wp_ersparnis_euro: number | null
  /** Lauf 11: Monate, denen eine aktive Wärmepumpe ohne Zeile fehlt — die Summe ist dann unvollständig. */
  wp_ersparnis_monate_ohne_wert?: number
  hat_waermepumpe: boolean
  /** B4 (05.09.2026, C-1): der ganze Kennzahl-Satz der Wärmepumpe für Cockpit → Jahr,
   *  aus dem Layer (SOLL §3.3: im Jahr NEU gerechnet, nie gemittelt — und nie im Client).
   *  Die Jahresroute reicht ihn durch; bis B4 fielen 16 WP-Felder im (bis 03.10.2026) Client-Aggregat weg. */
  wp_cop_grund?: string | null
  wp_cop_hinweis?: string | null
  wp_jaz_zaehler_kwh?: number | null
  wp_jaz_nenner_kwh?: number | null
  wp_waerme_abgeleitet?: boolean
  wp_waerme_herkunft?: string | null
  wp_ersparnis_vorbehalt?: string | null
  wp_strom_heizen_kwh?: number | null
  wp_strom_warmwasser_kwh?: number | null
  wp_jaz_heizen?: number | null
  wp_jaz_heizen_grund?: string | null
  wp_jaz_warmwasser?: number | null
  wp_jaz_warmwasser_grund?: string | null
  wp_jaz_kuehlen?: number | null
  wp_jaz_kuehlen_grund?: string | null
  /** E1b — siehe {@link WpGeraetZeile}. */
  wp_cop_ist_schranke?: boolean | null
  /** Der EINE Satz unter der Schranke: „Klimaanlage: Strom ohne Wärmemessung
   *  enthalten". Fertig formuliert aus dem Layer. */
  wp_cop_schranke_hinweis?: string | null
  /** D-Sicht 3: die Kennzahlen **je Gerät**, im Block selbst. */
  wp_geraete?: WpGeraetZeile[] | null
  /** D-Sicht 1: was die Ausstattung nicht hergibt — **einmal je Sicht**, mit
   *  Handgriff. Eine Größe, deren Grund hier steht, bekommt **keine** Kachel
   *  mit „—"; eine Größe mit einem Zeitraum-Grund bleibt als „—" ohne Text. */
  wp_moeglich?: WpMoeglichZeile[] | null
  /** Bauschnitt 8: Kältemenge des Jahres aus dem Layer (> 0, sonst `null`). */
  wp_kaelte_kwh?: number | null
  wp_modus_strom_heizen_kwh?: number | null
  wp_modus_strom_kuehlen_kwh?: number | null
  wp_modus_strom_warmwasser_kwh?: number | null
  wp_modus_strom_lueften_kwh?: number | null
  wp_modus_strom_entfeuchten_kwh?: number | null
  /** **R-C (WK-16f, N-398): die abgegebene Nutzenergie** derselben zwei
   *  Betriebsarten — als **Menge** neben ihrem Strom. E4 bleibt: daraus
   *  entsteht keine Arbeitszahl, weil eedc den Nutzen von Lüften und
   *  Entfeuchten nicht bewerten kann. Nur gesetzt, wenn ein Zähler etwas
   *  gemeldet hat; sonst steht die Zeile nicht da (D-Sicht). */
  wp_modus_nutzenergie_lueften_kwh?: number | null
  wp_modus_nutzenergie_entfeuchten_kwh?: number | null
  wp_modus_nicht_aufgeteilt_kwh?: number | null
  wp_modus_abdeckung_h?: number | null
  wp_modus_strom_bezug_kwh?: number | null
  wp_modus_gemessen?: boolean | null

  // E-Mobilität aggregiert
  emob_km: number
  emob_ladung_kwh: number
  emob_pv_anteil_prozent: number | null
  emob_ersparnis_euro: number
  // Ø Verbrauch (kWh/100 km) — null wenn keine Basis; quelle für ehrliches Label
  emob_verbrauch_100km: number | null
  emob_verbrauch_quelle: 'gemessen' | 'ladung' | 'keine'
  hat_emobilitaet: boolean

  // Balkonkraftwerk aggregiert
  bkw_erzeugung_kwh: number
  bkw_eigenverbrauch_kwh: number
  hat_balkonkraftwerk: boolean

  // Sonstiges aggregiert (Pool, Sauna, Klima ohne WP-Kategorie etc.)
  sonstiges_erzeugung_kwh: number
  sonstiges_verbrauch_kwh: number
  hat_sonstiges: boolean

  // Finanzen (Euro)
  einspeise_erloes_euro: number
  // §51 EEG: durch negative Börsenpreise nicht vergütete Einspeisung.
  // `null` = keine Strompreis-Mitschrift / kein Börsenpreis-Sensor;
  // `0`   = Mitschrift vorhanden, aber kein Negativpreis im Zeitraum.
  einspeise_neg_preis_kwh: number | null
  nicht_vergueteter_erloes_euro: number | null
  ev_ersparnis_euro: number
  netzbezug_kosten_euro: number           // Netzbezugskosten inkl. Grundpreis
  ust_eigenverbrauch_euro: number | null  // USt auf Eigenverbrauch (nur bei Regelbesteuerung)
  netto_ertrag_euro: number
  bkw_ersparnis_euro: number             // BKW Eigenverbrauch-Ersparnis
  sonstige_netto_euro: number            // Sonstige Positionen netto (BHKW, THG-Quote etc.)
  jahres_rendite_prozent: number | null  // Jahres-Ertrag / Investition (Rendite p.a.)
  investition_gesamt_euro: number        // Hybrid (PV voll, WP/E-Auto Mehrkosten) – historisch
  investition_vollkosten_euro: number    // Summe aller Anschaffungskosten (Gesamtkosten-Sicht)
  investition_mehrkosten_euro: number    // Σ (Anschaffung − Alternativ) (Mehrkosten-Sicht)
  steuerliche_behandlung: string | null  // 'regelbesteuerung' wenn aktiv

  // Umwelt (kg CO2)
  co2_pv_kg: number
  co2_wp_kg: number
  co2_emob_kg: number
  co2_gesamt_kg: number

  // Meta
  anzahl_monate: number
  zeitraum_von: string | null
  zeitraum_bis: string | null
  /** P4-Beschriftung für Teilsummen — über `unvollstaendigHerkunft` rendern. */
  hinweise?: string[]
}

// =============================================================================
// Prognose vs. IST Types
// =============================================================================

export interface MonatsvergleichItem {
  monat: number
  monat_name: string
  prognose_kwh: number
  ist_kwh: number
  abweichung_kwh: number
  abweichung_prozent: number | null
  performance_ratio: number | null
}

export interface PrognoseVsIst {
  anlage_id: number
  jahr: number
  hat_prognose: boolean
  prognose_jahresertrag_kwh: number
  ist_jahresertrag_kwh: number
  abweichung_kwh: number
  abweichung_prozent: number | null
  performance_ratio: number | null
  monatswerte: MonatsvergleichItem[]
  prognose_quelle: string | null
  prognose_datum: string | null
}

// =============================================================================
// Nachhaltigkeit Types
// =============================================================================

export interface NachhaltigkeitMonat {
  jahr: number
  monat: number
  monat_name: string
  co2_pv_kg: number
  co2_wp_kg: number
  co2_emob_kg: number
  co2_gesamt_kg: number
  co2_kumuliert_kg: number
  /** N-736: `null` = Einspeisung oder Netzbezug des Monats nicht erfasst — Autarkie nicht ermittelbar. */
  autarkie_prozent: number | null
  /** Päckchen Y: Äquivalente von `co2_gesamt_kg` aus dem Layer (`core/berechnungen/co2_aequivalente.py`), ungerundet —
   *  linear, der Client summiert sie über die Monate wie die kg. */
  co2_aequivalente: Co2Aequivalente
}

/** Eine CO₂-Menge in Anschauungsgrößen — gebildet im Backend, nie im Client (`check:co2-roh`, Regel 2). */
export interface Co2Aequivalente {
  baeume: number
  auto_km: number
  fluege: number
  fluege_km: number
}

/** Die Faktoren der Äquivalente — nur für Methodik-Texte, nie zum Rechnen. */
export interface Co2Faktoren {
  kg_co2_je_baum_jahr: number
  kg_co2_je_auto_km: number
  kg_co2_je_flug_km: number
  km_je_kurzstreckenflug: number
  kg_co2_je_flug: number
}

export interface Nachhaltigkeit {
  anlage_id: number
  co2_gesamt_kg: number
  co2_pv_kg: number
  co2_wp_kg: number
  co2_emob_kg: number
  aequivalent_baeume: number
  aequivalent_auto_km: number
  aequivalent_fluege: number
  aequivalent_fluege_km: number
  co2_faktoren: Co2Faktoren
  monatswerte: NachhaltigkeitMonat[]
  /** `null` ohne einen Monat mit Autarkie («—», Harte Regel «Zähler und HA-Parität» Nr. 6). */
  autarkie_durchschnitt_prozent: number | null
  /** B6/Y-4: Vorbehalt an der WP-CO₂ (Wärme geschätzt · zweiter Erzeuger) — dieselben Worte wie unter der Ersparnis. */
  co2_wp_vorbehalt?: string | null
}

// =============================================================================
// Komponenten-Zeitreihe Types
// =============================================================================

export interface KomponentenMonat {
  jahr: number
  monat: number
  monat_name: string

  // Speicher
  speicher_ladung_kwh: number
  speicher_entladung_kwh: number
  speicher_effizienz_prozent: number | null
  speicher_arbitrage_kwh: number
  speicher_arbitrage_preis_cent: number | null

  // Wärmepumpe
  wp_waerme_kwh: number
  wp_strom_kwh: number
  wp_cop: number | null
  /** N-673: `null` = keine Angabe (kein Gerät misst die Achse), nicht 0. */
  wp_heizung_kwh: number | null
  wp_warmwasser_kwh: number | null
  wp_strom_heizen_kwh: number
  wp_strom_warmwasser_kwh: number
  /** Lauf 11 (Harte Regel Nr. 2 b): `null`, wenn im Monat keine aktive Wärmepumpe eine Zeile führt. */
  wp_ersparnis_euro: number | null

  // E-Mobilität
  emob_km: number
  emob_ladung_kwh: number
  emob_pv_anteil_prozent: number | null
  emob_ladung_pv_kwh: number
  emob_ladung_netz_kwh: number
  emob_ladung_extern_kwh: number
  emob_ladung_extern_euro: number
  emob_v2h_kwh: number
  // Ø Verbrauch (kWh/100 km) pro Monat — zentral berechnet, null wenn keine Basis
  emob_verbrauch_kwh: number
  emob_verbrauch_100km: number | null
  emob_verbrauch_quelle: 'gemessen' | 'ladung' | 'keine'

  // Balkonkraftwerk
  bkw_erzeugung_kwh: number
  bkw_eigenverbrauch_kwh: number
  bkw_speicher_ladung_kwh: number
  bkw_speicher_entladung_kwh: number

  // Sonstiges
  sonstiges_erzeugung_kwh: number
  sonstiges_verbrauch_kwh: number

  // Sonstige Erträge & Ausgaben
  sonderkosten_euro: number
  sonstige_ertraege_euro: number
  sonstige_ausgaben_euro: number
  sonstige_netto_euro: number

  // Finanzen mit historisch korrektem Tarif
  netzbezug_kosten_euro: number
  einspeise_erloes_euro: number
}

export interface KomponentenZeitreihe {
  anlage_id: number
  hat_speicher: boolean
  hat_waermepumpe: boolean
  hat_emobilitaet: boolean
  hat_balkonkraftwerk: boolean
  hat_sonstiges: boolean
  hat_arbitrage: boolean
  hat_v2h: boolean
  monatswerte: KomponentenMonat[]
  anzahl_monate: number
  // Aggregat-Ø-Verbrauch (kWh/100 km) über alle Monate — Backend rechnet via Helper
  emob_verbrauch_100km_gesamt: number | null
  emob_verbrauch_quelle_gesamt: 'gemessen' | 'ladung' | 'keine'
}

// =============================================================================
// PV-String-Vergleich Types
// =============================================================================

/**
 * Herkunft eines IST-Werts je PV-Modul (Backend-SoT `core/berechnungen/
 * pv_verteilung.py`): `gemessen` = eigener Pro-String-Sensor/Eintrag,
 * `verteilt` = anteilig nach kWp aus der Anlagen-Gesamterzeugung gerechnet,
 * `fehlt` = keine Quelle. Steuert Kennzeichnung UND Ranking-Sperre.
 */
export type PVIstQuelle = 'gemessen' | 'verteilt' | 'fehlt'

export interface PVStringMonat {
  monat: number
  monat_name: string
  prognose_kwh: number
  /** `null` = der Monat hat keinen Wert («—», Harte Regel «Zähler und HA-Parität» Nr. 2 b); eine 0 bleibt 0. */
  ist_kwh: number | null
  /** `null` ohne IST und im Verlauf «Summe aller Jahre» (Päckchen BB4: dort nur SOLL und IST je Monat). */
  abweichung_kwh: number | null
  abweichung_prozent: number | null
  performance_ratio: number | null
  ist_quelle: PVIstQuelle
}

export interface PVStringDaten {
  investition_id: number
  bezeichnung: string
  leistung_kwp: number
  ausrichtung: string | null
  neigung_grad: number | null
  wechselrichter_id: number | null
  wechselrichter_name: string | null

  // Jahressummen
  prognose_jahr_kwh: number
  /** Σ der Monate mit Wert; `null`, wenn kein Monat des Jahres einen Wert trägt (dann auch keine Abweichung) */
  ist_jahr_kwh: number | null
  abweichung_jahr_kwh: number | null
  abweichung_jahr_prozent: number | null
  performance_ratio_jahr: number | null
  spezifischer_ertrag_kwh_kwp: number | null
  /** Herkunft der IST-Jahreswerte (Rollup über die beitragenden Monate). */
  ist_quelle: PVIstQuelle

  // Monatswerte
  monatswerte: PVStringMonat[]
}

export interface PVStringsResponse {
  anlage_id: number
  jahr: number
  hat_prognose: boolean
  /** Diagnose-Hinweis bei stale/oversize PVGIS-Prognose (null = plausibel) */
  prognose_warnung: string | null
  anlagen_leistung_kwp: number

  // Gesamt-Summen
  prognose_gesamt_kwh: number
  /** `null`: kein String trägt im Jahr einen Wert — dann auch keine Abweichung (Harte Regel Nr. 6) */
  ist_gesamt_kwh: number | null
  abweichung_gesamt_kwh: number | null
  abweichung_gesamt_prozent: number | null

  // Einzelne Strings
  strings: PVStringDaten[]

  // Beste/schlechteste Performance — leer, wenn die Werte verteilt sind
  bester_string: string | null
  schlechtester_string: string | null
  /** Herkunft der IST-Werte über alle Strings. */
  ist_quelle: PVIstQuelle
  /** Erklärt, warum es keine Platzierung gibt (null = Ranking gültig). */
  vergleich_hinweis: string | null
  // Päckchen CC: der Fall hinter `vergleich_hinweis` (Backend) — 'verteilt' · 'teilweise_verteilt' · 'nicht_alle_werte'
  vergleich_grund?: string | null
  /** Päckchen BB4: spezifischer Ertrag des Zeitraums = IST gesamt ÷ Anlagen-kWp (Backend, Layer
   *  `kennzahlen.spezifischer_ertrag_kwh_kwp`); `null` ohne kWp. */
  spezifischer_ertrag_kwh_kwp?: number | null
  /** Monatsverlauf SOLL/IST der Anlage (Σ der Strings) samt Abweichung aus dem Backend. Fehlt bei älteren Backends. */
  monatsverlauf?: PVStringVerlaufMonat[]
}

/** Ein Monat des Monatsverlaufs der Anlage — `ist_kwh`/`abweichung_kwh` `null`, wenn kein String einen Wert hat. */
export interface PVStringVerlaufMonat {
  monat: number
  monat_name: string
  prognose_kwh: number
  ist_kwh: number | null
  abweichung_kwh: number | null
}

// =============================================================================
// Gesamtlaufzeit SOLL-IST Vergleich Types (NEU)
// =============================================================================

export interface PVStringJahreswert {
  jahr: number
  prognose_kwh: number
  /** `null` ohne einen Monat mit Wert im Jahr («—», Harte Regel Nr. 6). */
  ist_kwh: number | null
  abweichung_prozent: number | null
  performance_ratio: number | null
  ist_quelle: PVIstQuelle
}

export interface PVStringSaisonalwert {
  monat: number
  monat_name: string
  prognose_kwh: number
  /** `null` ohne ein Jahr mit Wert im Kalendermonat («—», Harte Regel Nr. 6). */
  ist_durchschnitt_kwh: number | null
  ist_summe_kwh: number | null
  anzahl_jahre: number
}

/** Päckchen BB4: ein Kalendermonat eines Strings, summiert über alle Jahre (Monatsverlauf «Summe aller Jahre»). */
export interface PVStringMonatSumme {
  monat: number
  monat_name: string
  prognose_summe_kwh: number
  /** `null` ohne ein Jahr mit Wert im Kalendermonat. */
  ist_summe_kwh: number | null
}

export interface PVStringGesamtlaufzeit {
  investition_id: number
  bezeichnung: string
  leistung_kwp: number
  ausrichtung: string | null
  neigung_grad: number | null
  wechselrichter_name: string | null

  // Gesamtlaufzeit-Statistik
  prognose_gesamt_kwh: number
  /** `null` ohne ein Jahr mit Wert («—», Harte Regel Nr. 6); dann auch keine Abweichung. */
  ist_gesamt_kwh: number | null
  abweichung_gesamt_prozent: number | null
  performance_ratio_gesamt: number | null
  spezifischer_ertrag_kwh_kwp: number | null
  /** Herkunft der IST-Werte über die gesamte Laufzeit. */
  ist_quelle: PVIstQuelle

  // Jahreswerte für Chart
  jahreswerte: PVStringJahreswert[]

  // Saisonale Werte (Jan-Dez)
  saisonalwerte: PVStringSaisonalwert[]

  /** Päckchen BB4: IST − SOLL der Laufzeit (kWh); `null` ohne IST. Fehlt bei älteren Backends. */
  abweichung_gesamt_kwh?: number | null
  /** Päckchen BB4: je Kalendermonat Σ SOLL/IST über die Jahre. Fehlt bei älteren Backends. */
  monatswerte_summe?: PVStringMonatSumme[]
}

export interface PVStringsGesamtlaufzeitResponse {
  anlage_id: number
  hat_prognose: boolean
  /** Diagnose-Hinweis bei stale/oversize PVGIS-Prognose (null = plausibel) */
  prognose_warnung: string | null
  anlagen_leistung_kwp: number

  // Zeitraum
  erstes_jahr: number
  letztes_jahr: number
  anzahl_jahre: number
  anzahl_monate: number

  // Gesamt-Summen
  prognose_gesamt_kwh: number
  /** `null` ohne einen String mit Wert — kein IST, keine Abweichung (wie die Jahres-Antwort). */
  ist_gesamt_kwh: number | null
  abweichung_gesamt_kwh: number | null
  abweichung_gesamt_prozent: number | null
  /** Päckchen Z-Client: spezifischer Ertrag der Laufzeit = IST gesamt ÷ Anlagen-kWp (Layer
   *  `kennzahlen.spezifischer_ertrag_kwh_kwp`, **nicht** aufs Jahr normiert); `null` ohne kWp. */
  spezifischer_ertrag_zeitraum_kwh_kwp?: number | null

  // Einzelne Strings
  strings: PVStringGesamtlaufzeit[]

  // Saisonale Aggregation
  saisonal_aggregiert: PVStringSaisonalwert[]

  // Performance-Ranking — leer, wenn die Werte verteilt sind
  bester_string: string | null
  schlechtester_string: string | null
  /** Herkunft der IST-Werte über alle Strings. */
  ist_quelle: PVIstQuelle
  /** Erklärt, warum es keine Platzierung gibt (null = Ranking gültig). */
  vergleich_hinweis: string | null
  // Päckchen CC: der Fall hinter `vergleich_hinweis` (Backend) — 'verteilt' · 'teilweise_verteilt' · 'nicht_alle_werte'
  vergleich_grund?: string | null
  /** Monatsverlauf «Summe aller Jahre» der Anlage samt Abweichung (Backend). Fehlt bei älteren Backends. */
  monatsverlauf?: PVStringVerlaufMonat[]
}

// =============================================================================
// Prognose-Vergleich Types (eedc vs. IST)
// =============================================================================

export interface PrognoseVergleichMonat {
  monat: number
  monat_name: string
  eedc_kwh: number
  ist_kwh: number
  eedc_abweichung_pct: number | null
  tage_mit_daten: number
}

export interface PrognoseVergleich {
  anlage_id: number
  jahr: number
  eedc_jahres_kwh: number
  ist_jahres_kwh: number
  eedc_abweichung_pct: number | null
  monatswerte: PrognoseVergleichMonat[]
  tage_mit_eedc: number
}

// =============================================================================
// Cockpit → Jahr (Jahresroute, 03.10.2026)
// =============================================================================

/** Σ der Monatsreihe EINES Jahres über die Vergleichs-Grundgesamtheit (Autarkie paarweise, Backend-Layer). */
export interface JahrVergleich {
  jahr: number
  pv: number | null
  ev: number | null
  direkt: number | null
  einsp: number | null
  netz: number | null
  gesamt: number | null
  autarkie: number | null
  autarkie_zaehler?: number | null
  autarkie_nenner?: number | null
  /** Die Monate, die eingegangen sind; leer ⇒ keine Überschneidung, kein Vergleich. */
  monate: number[]
}

/** Ø über die übrigen Jahre, die die Grundgesamtheit GANZ abdecken. */
export interface JahrVergleichMittel extends JahrVergleich {
  count: number
}

/**
 * Antwort der Jahresroute `GET /cockpit/jahr/{id}?jahr=` — die Monatsantworten UND ihre Faltung im Backend-Layer
 * (`core/berechnungen/ergebnis.py::falte_zeitraum`). Bis 03.10.2026 faltete der Browser (`v4/JahrAggregat.tsx`).
 */
export interface CockpitJahr {
  jahr: number
  /** Die geladenen Monatsantworten (nur Monate mit gemessenen Mengen), aufsteigend. */
  monate: AktuellerMonatResponse[]
  /** „Das Jahr bis heute" — alle Monate, mit den WP-Kennzahlen der Übersicht. */
  kopf: AktuellerMonatResponse
  /** Nur die abgeschlossenen Monate; `null` ⇒ dieselben Monate wie `kopf`. */
  vergleich: AktuellerMonatResponse | null
  monate_nr: number[]
  vergleichs_monate: number[]
  vorjahr: JahrVergleich | null
  oe_jahr: JahrVergleichMittel | null
  /** HP-1: je Befund, der einen Monat des Jahres nennt, ein Verweis mit einer Zeile — das Symbol am Vergleich. */
  datenlage_verweise?: BefundVerweis[]
  /** Die Beschriftung der Summen dazu («Summe unvollständig»); `null` ohne Befund. */
  datenlage_beschriftung?: string | null
}

// =============================================================================
// API Functions
// =============================================================================

export const cockpitApi = {
  /**
   * Holt die aggregierte Cockpit-Übersicht für eine Anlage.
   */
  async getUebersicht(anlageId: number, jahr?: number): Promise<CockpitUebersicht> {
    const params = jahr ? `?jahr=${jahr}` : ''
    return api.get<CockpitUebersicht>(`/cockpit/uebersicht/${anlageId}${params}`)
  },

  /**
   * Cockpit → Jahr: Monatsantworten + Jahres-Faltung aus dem Backend (ein Abruf statt zwölf).
   */
  async getJahr(anlageId: number, jahr: number): Promise<CockpitJahr> {
    return api.get<CockpitJahr>(`/cockpit/jahr/${anlageId}?jahr=${jahr}`)
  },

  /**
   * Vergleicht PVGIS-Prognose mit IST-Daten für ein Jahr.
   */
  async getPrognoseVsIst(anlageId: number, jahr: number): Promise<PrognoseVsIst> {
    return api.get<PrognoseVsIst>(`/cockpit/prognose-vs-ist/${anlageId}?jahr=${jahr}`)
  },

  /**
   * Holt Nachhaltigkeits-Daten mit CO2-Zeitreihe.
   */
  async getNachhaltigkeit(anlageId: number): Promise<Nachhaltigkeit> {
    return api.get<Nachhaltigkeit>(`/cockpit/nachhaltigkeit/${anlageId}`)
  },

  /**
   * Holt Komponenten-Zeitreihe für Auswertungen.
   * Enthält Monatswerte für Speicher, WP, E-Auto, BKW, Sonstiges.
   */
  async getKomponentenZeitreihe(anlageId: number, jahr?: number): Promise<KomponentenZeitreihe> {
    const params = jahr ? `?jahr=${jahr}` : ''
    return api.get<KomponentenZeitreihe>(`/cockpit/komponenten-zeitreihe/${anlageId}${params}`)
  },

  /**
   * Holt PV-String-Vergleich (SOLL vs IST pro PV-Modul).
   * Vergleicht PVGIS-Prognose (anteilig nach kWp) mit tatsächlichen Erträgen.
   */
  async getPVStrings(anlageId: number, jahr?: number): Promise<PVStringsResponse> {
    const params = jahr ? `?jahr=${jahr}` : ''
    return api.get<PVStringsResponse>(`/cockpit/pv-strings/${anlageId}${params}`)
  },

  /**
   * Holt PV-String-Vergleich für die gesamte Laufzeit.
   * Enthält Jahresübersicht und saisonalen Vergleich.
   */
  async getPVStringsGesamtlaufzeit(anlageId: number): Promise<PVStringsGesamtlaufzeitResponse> {
    return api.get<PVStringsGesamtlaufzeitResponse>(`/cockpit/pv-strings-gesamtlaufzeit/${anlageId}`)
  },

  /**
   * Holt Prognose-Vergleich (eedc vs. ML vs. IST) für ein Jahr.
   * Aggregiert Tagesprognosen aus TagesZusammenfassung.
   */
  async getPrognoseVergleich(anlageId: number, jahr: number): Promise<PrognoseVergleich> {
    return api.get<PrognoseVergleich>(`/cockpit/prognose-vergleich/${anlageId}?jahr=${jahr}`)
  },
}
