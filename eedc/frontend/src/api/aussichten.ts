/**
 * Aussichten API
 *
 * Prognosen und Vorhersagen für PV-Erträge.
 */

import { api } from './client'
import type { SensorExportItem } from './ha'
import type { GueteTag, QuelleNichtGezaehlt } from './prognoseGuete'

// =============================================================================
// Tages-Prognose Types (Prognosen → Vergleich, `openmeteo_tage`)
// =============================================================================

export interface TagesPrognose {
  datum: string
  pv_prognose_kwh: number
  // eedc-Tageswert (Prognose-Kanon) je Tag — Backend-geliefert, damit das
  // Frontend KEIN client-seitiges `om × Lernfaktor` mehr nachrechnet.
  eedc_kwh: number | null
  globalstrahlung_kwh_m2: number | null
  sonnenstunden: number | null
  temperatur_max_c: number | null
  temperatur_min_c: number | null
  niederschlag_mm: number | null
  bewoelkung_prozent: number | null
  wetter_symbol: string
}

// =============================================================================
// Langfrist-Prognose Types
// =============================================================================

export interface MonatsPrognose {
  jahr: number
  monat: number
  monat_name: string
  pvgis_prognose_kwh: number
  trend_korrigiert_kwh: number
  konfidenz_min_kwh: number
  konfidenz_max_kwh: number
  historische_performance_ratio: number | null
}

export interface TrendAnalyse {
  durchschnittliche_performance_ratio: number
  trend_richtung: 'positiv' | 'stabil' | 'negativ'
  datenbasis_monate: number
}

export interface LangfristPrognose {
  anlage_id: number
  anlagenname: string
  anlagenleistung_kwp: number
  prognose_zeitraum: {
    von: string | null
    bis: string | null
  }
  jahresprognose_kwh: number
  /** Päckchen Z-Client: spezifischer Ertrag der Prognose = Jahresprognose ÷ kWp (Layer
   *  `kennzahlen.spezifischer_ertrag_kwh_kwp`); `null` ohne kWp. */
  spezifischer_ertrag_zeitraum_kwh_kwp?: number | null
  monatswerte: MonatsPrognose[]
  trend_analyse: TrendAnalyse
  datenquellen: string[]
}

// =============================================================================
// Trend-Analyse Types
// =============================================================================

export interface JahresVergleich {
  jahr: number
  gesamt_kwh: number
  spezifischer_ertrag_kwh_kwp: number
  performance_ratio: number | null
  anzahl_monate: number
  ist_vollstaendig: boolean
}

export interface SaisonaleMuster {
  beste_monate: string[]
  schlechteste_monate: string[]
}

export interface Degradation {
  geschaetzt_prozent_jahr: number | null
  hinweis: string
  methode: string | null
  zuverlaessig?: boolean
}

export interface TrendAnalyseResponse {
  anlage_id: number
  anlagenname: string
  anlagenleistung_kwp: number
  analyse_zeitraum: {
    von: number
    bis: number
  }
  jahres_vergleich: JahresVergleich[]
  saisonale_muster: SaisonaleMuster
  degradation: Degradation
  datenquellen: string[]
}

// =============================================================================
// Finanz-Prognose Types
// =============================================================================

export interface FinanzPrognoseMonat {
  jahr: number
  monat: number
  monat_name: string
  pv_erzeugung_kwh: number
  eigenverbrauch_kwh: number
  einspeisung_kwh: number
  einspeise_erloes_euro: number
  ev_ersparnis_euro: number
  netto_ertrag_euro: number
  // Komponenten-Details
  speicher_beitrag_kwh: number
  v2h_beitrag_kwh: number
  wp_verbrauch_kwh: number
}

export interface KomponentenBeitrag {
  typ: string
  bezeichnung: string
  beitrag_kwh_jahr: number
  beitrag_euro_jahr: number
  beschreibung: string
}

export interface FinanzPrognose {
  anlage_id: number
  anlagenname: string
  prognose_zeitraum: {
    von: string | null
    bis: string | null
  }

  // Strompreise
  einspeiseverguetung_cent_kwh: number
  netzbezug_preis_cent_kwh: number
  grundpreis_euro_monat: number

  // Jahresprognose
  jahres_erzeugung_kwh: number
  jahres_eigenverbrauch_kwh: number
  jahres_einspeisung_kwh: number
  eigenverbrauchsquote_prozent: number

  // Finanzen
  jahres_einspeise_erloes_euro: number
  jahres_ev_ersparnis_euro: number
  jahres_netto_ertrag_euro: number

  // Komponenten-Beiträge
  komponenten_beitraege: KomponentenBeitrag[]

  // Speicher-spezifisch
  speicher_ev_erhoehung_kwh: number
  speicher_ev_erhoehung_euro: number

  // E-Auto/V2H-spezifisch
  v2h_rueckspeisung_kwh: number
  v2h_ersparnis_euro: number
  eauto_ladung_pv_kwh: number
  eauto_ersparnis_euro: number

  // Wärmepumpe-spezifisch
  wp_stromverbrauch_kwh: number
  wp_pv_anteil_kwh: number
  wp_pv_ersparnis_euro: number

  // Alternativkosten-Einsparungen
  wp_alternativ_ersparnis_euro: number  // vs. Gas/Öl
  eauto_alternativ_ersparnis_euro: number  // vs. Benzin

  // Investitionen (mit Alternativkosten-Berechnung)
  investition_pv_system_euro: number  // PV, Speicher, Wallbox (volle Kosten)
  investition_wp_mehrkosten_euro: number  // WP minus Gasheizung
  investition_eauto_mehrkosten_euro: number  // E-Auto minus Verbrenner
  investition_sonstige_euro: number  // Andere Investitionen
  investition_gesamt_euro: number  // Relevante Kosten (inkl. Mehrkosten-Ansatz)
  // F-19: der Nenner des Fortschritts (relevante Kosten + sonstige Ausgaben − sonstige Erträge).
  kapitaleinsatz_euro: number
  // N-719: der Zähler des Fortschritts (bisherige Erträge ohne beide Seiten der sonstigen Positionen).
  amortisation_ertraege_euro: number
  bisherige_ertraege_euro: number  // Kumulierte Erträge seit Inbetriebnahme (Zeitraum-Bilanz)
  amortisations_fortschritt_prozent: number  // Wie viel % bereits amortisiert (kumuliert)
  amortisation_erreicht: boolean
  amortisation_prognose_jahr: number | null
  /**
   * Konzept §5/§8-6: die Annahme hinter Restlaufzeit und Prognosejahr. Der
   * Fortschritt in Prozent ist eine Messung und braucht sie nicht — die
   * Restlaufzeit rechnet in die Zukunft und schon.
   */
  amortisation_annahme: string | null
  restlaufzeit_bis_amortisation_monate: number | null
  // Bauschritt 5: derselbe Zähler, auf die ROI-Zeilen zerlegt. Der Nenner je
  // Zeile kommt aus dem ROI-Dashboard (`kapitaleinsatz`).
  ertraege_je_investition?: { investition_id: number; bisherige_ertraege_euro: number }[]
  // Was zu keiner Zeile gehören kann (anlagenweite Monatspositionen).
  ertraege_nicht_zurechenbar_euro?: number

  // Monatswerte
  monatswerte: FinanzPrognoseMonat[]

  datenquellen: string[]
}

// =============================================================================
// Prognosen-Vergleich Types
// =============================================================================

export interface StundenProfilEintrag {
  stunde: number
  // kw=null → Datenlücke (z.B. IST-Stunde ohne gemappten Zähler, Issue #135)
  kw: number | null
  p10_kw: number | null
  p90_kw: number | null
}

export interface SolcastTag {
  datum: string
  kwh: number
  p10: number
  p90: number
}

export interface Tageshaelfte {
  vormittag_kwh: number
  nachmittag_kwh: number
}

export interface PrognosenVergleich {
  // OpenMeteo (roh)
  openmeteo_heute_kwh: number | null
  openmeteo_morgen_kwh: number | null
  openmeteo_uebermorgen_kwh: number | null
  openmeteo_tage: TagesPrognose[]
  openmeteo_tageshaelften: (Tageshaelfte | null)[]  // [heute, morgen, übermorgen]

  // eedc (OpenMeteo × Lernfaktor)
  eedc_heute_kwh: number | null
  eedc_morgen_kwh: number | null
  eedc_uebermorgen_kwh: number | null
  eedc_stundenprofil: StundenProfilEintrag[]
  eedc_lernfaktor: number | null
  eedc_lernfaktor_stufe: string | null
  // Doppel-Variante O1+O2 (Trim-Mean + Recency-Boost) — parallel zum Legacy-
  // Faktor zu Diagnose-Zwecken. Live-Pfad nutzt nur eedc_lernfaktor.
  eedc_lernfaktor_o12?: number | null
  eedc_lernfaktor_o12_delta_pct?: number | null  // 100 * (O12 - Legacy) / Legacy
  eedc_prognose_basis: string  // "eedc" | "solcast"
  eedc_tageshaelften: (Tageshaelfte | null)[]

  // Solcast
  solcast_verfuegbar: boolean
  solcast_status: string | null  // "ok"|"nicht_konfiguriert"|"tageslimit"|"auth_fehler"|"ha_nicht_erreichbar"|"fehler"
  solcast_hinweis: string | null
  solcast_quelle: string | null
  solcast_heute_kwh: number | null
  solcast_p10_kwh: number | null
  solcast_p90_kwh: number | null
  solcast_morgen_kwh: number | null
  solcast_morgen_p10_kwh: number | null
  solcast_morgen_p90_kwh: number | null
  solcast_uebermorgen_kwh: number | null
  solcast_stundenprofil: StundenProfilEintrag[]
  solcast_tage: SolcastTag[]
  solcast_tageshaelften: (Tageshaelfte | null)[]

  // SFML (bei verbundener HA-Instanz, wenn als Quelle gewählt) — echtes mehrtägiges
  // Stundenprofil; in der Prognosegüte zählt SFML wie jede Quelle (Stufe C4, O-10)
  sfml_verfuegbar?: boolean
  sfml_heute_kwh?: number | null
  sfml_morgen_kwh?: number | null
  sfml_uebermorgen_kwh?: number | null
  sfml_stundenprofil?: StundenProfilEintrag[]
  sfml_tageshaelften?: (Tageshaelfte | null)[]

  // IST-Ertrag heute
  ist_heute_kwh: number | null
  ist_stundenprofil: StundenProfilEintrag[]
  ist_tageshaelfte: Tageshaelfte | null
  // True = mindestens eine Vergangenheits-Stunde hat keinen pv_kw-Wert
  // (kein kumulativer Zähler gemappt, Issue #135)
  ist_unvollstaendig?: boolean

  // Verbleibend (IST + Prognose Rest)
  verbleibend_kwh: number | null
  verbleibend_om_kwh: number | null
  verbleibend_eedc_kwh: number | null
  verbleibend_solcast_kwh: number | null
  verbleibend_sfml_kwh?: number | null

  // OpenMeteo Stundenprofil (GTI-basiert)
  openmeteo_stundenprofil: StundenProfilEintrag[]

  // Meta
  solcast_letzter_abruf: string | null
  openmeteo_modell: string | null
  aktuelle_stunde: number | null

  /** Regel F-21: Quellen des Home Assistant, die an dieser Anlage nicht gezeigt werden, mit Grund — dann tragen die
   *  Solcast-Felder oben nichts (`solcast_verfuegbar` falsch). Seit «App: Prognose-Seiten» C4 (N-869). */
  quellen_nicht_gezaehlt?: QuelleNichtGezaehlt[]
}

/** Ergebnis der Sensor-Auto-Erkennung je Rolle — damit sichtbar wird, WAS
 *  gefunden wurde und was nicht. Bis 2026-08-30 gab es nur „gefunden" oder eine
 *  Fehlermeldung; dass vier von sechs Rollen fehlten, stand nirgends. */
export interface PrognoseQuellenStatus {
  integration: string
  gefunden: boolean
  fehler: string | null
  rollen: Array<{
    rolle: string
    label: string
    gefunden: boolean
    entity_id: string | null
    wert: number | null
    wesentlich: boolean
    /** Welche Stufe der Kaskade die Rolle fand: unique_id · name · muster. */
    stufe: 'unique_id' | 'name' | 'muster' | null
  }>
  anzahl_gefunden: number
  anzahl_gesamt: number
  fehlend_wesentlich: string[]
  /**
   * Woher die Entitäten der Integration stammen. `integration_entities` = HA hat
   * sie selbst benannt; `praefix` = HA hat die Auskunft nicht gegeben, es gilt
   * wieder die alte, sprachabhängige Namensliste. Der Unterschied entscheidet,
   * welchen Rat ein Anwender bekommt.
   */
  menge_quelle: 'integration_entities' | 'praefix'
  rolle_quelle: 'unique_id' | 'name' | 'muster'
  anzahl_entities: number
  /** Warum eine vorhandene Integration «nicht erkannt» ist (nur NoxCast), sonst `null`. */
  grund?: string | null
  /** Derselbe Grund in Anwender-Sprache (`prognose_discovery.GRUND_TEXT`, derselbe Text wie im Daten-Checker) — die
   *  Oberfläche zeigt nur ihn, nie das Kürzel `grund`. */
  grund_text?: string | null
  /** Ob die Quelle im Feld «PV-Prognose-Quelle» wählbar ist (Regel `prognose_router.quelle_waehlbar`, C3 K3-1). */
  waehlbar?: boolean
}

/**
 * Die zurückliegenden Tage des 7-Tage-Vergleichs (Auswertungen → Prognose, «Tages-/Stundenprofil») — die Tage der
 * Güte-Route (`…/guete?tage=7&stand=vortag`, Feld `tage_liste`) mit Wettersymbol und Höchsttemperatur, dazu der Stand
 * der Lerntage für den Status-Hinweis. Seit «App: Prognose-Seiten» Stufe C4 (O-10) statt der alten Felder der Route
 * `/genauigkeit` (`tage[]`); `ist_kwh` ist `null` nur ohne PV-Messwert (die Tabelle zeigt «—»), gemessene 0 kWh stehen als 0.
 */
export interface VergleichsTag extends GueteTag {
  wetter_symbol: string | null
  temperatur_max_c: number | null
}

/** Tage, aus denen der Lernfaktor (Stufe «gesamt») lernt: Tage der letzten `fenster_tage` mit mehr als 0,5 kWh
 *  Prognose und Ertrag und mit Tagesvergleich; er braucht `mindest_tage` davon. */
export interface LerntageStand {
  tage: number
  mindest_tage: number
  fenster_tage: number
}

export interface VergleichsTageAntwort {
  tage_liste: VergleichsTag[]
  lernfaktor_lerntage: LerntageStand | null
}

// =============================================================================
// API Functions
// =============================================================================

// =============================================================================
// «Heute» (Cockpit → Aussicht, Horizont «Heute») — Route K3-9 `GET /aussichten/heute/{id}`
// =============================================================================
// Jede Zahl kommt fertig aus der Route (der Client rechnet nichts); ein fehlendes
// Feld ist `null` und lässt die Unterzeile bzw. den Satz entfallen.

/** Die Spanne eines Tages der Quelle der Seite (K3-5): `tage` und das Band je
 *  Stunde nur bei eedc, das Band nur für heute. */
export interface SpanneTag {
  quelle: string
  unten_kwh: number
  oben_kwh: number
  tage?: number | null
  stunden_unten_kwh?: (number | null)[] | null
  stunden_oben_kwh?: (number | null)[] | null
}

/** Der Lage-Satz (K3-7): `satz` oder `null` mit `grund`. */
export interface LageSatz {
  quelle: string
  satz: 'heller' | 'wie_vorhergesagt' | 'trueber' | null
  grund: 'kein_morgen_stand' | 'ohne_pv_stunden' | 'keine_messgrenze' | 'soll_zu_klein' | null
  ist_kwh: number | null
  soll_kwh: number | null
  bis_slot: number | null
  morgen_stand_kwh: number | null
  morgen_stand_stunde: number | null
}

export interface HeuteKopf {
  quelle: string | null
  quelle_hinweis: string | null
  prognose_heute_kwh: number | null
  erwartet_heute_kwh: number | null
  bis_jetzt_kwh: number | null
  /** «Bis jetzt»: leer, solange es keine Messgrenze gibt. */
  bis_jetzt_gemessen_kwh: number | null
  messgrenze_slot: number | null
  rest_heute_kwh: number | null
  nachfuehr_faktor: number | null
  morgen_kwh: number | null
  morgen_quelle: string | null
  /** Wetter-Symbol von morgen (= `naechste_tage[0].wetter_symbol`); `null` ohne Symbol. */
  morgen_wetter_symbol?: string | null
  morgen_stand_kwh: number | null
  morgen_stand_stunde: number | null
  spanne_heute: SpanneTag | null
  spanne_morgen: SpanneTag | null
  /** «der letzten 90 Tage» (eedc) oder «von der Quelle». */
  spanne_bezug: string | null
  lage_satz: LageSatz | null
}

export interface HeuteSlot {
  slot: number
  zeit: string
  ist_kwh: number | null
  prognose_kwh: number | null
  erwartung_kwh: number | null
  morgen_kwh: number | null
  band_unten_kwh: number | null
  band_oben_kwh: number | null
}

export interface HeuteQuellenLinie {
  quelle: string
  stand_stunde: number
  kwh: number
  stundenprofil: (number | null)[]
}

export interface HeuteNaechsterTag {
  datum: string
  kwh: number | null
  quelle: string | null
  rueckfall: boolean
  /** Wetter-Symbol des Tages vom Wetterdienst (Open-Meteo, über den Kanon); `null`, wenn keines bekannt ist. */
  wetter_symbol?: string | null
}

export interface HeuteAntwort {
  anlage_id: number
  verfuegbar: boolean
  grund: string | null
  /** Die Uhr der Antwort (ISO, Ortszeit der Installation) — Linie «Jetzt». */
  stand?: string | null
  kopf: HeuteKopf | null
  /** Tag der älteren Tagesart mit lieferndem sonstigem Erzeuger: Fläche «Ist» leer, kein Lage-Satz. */
  ohne_pv_stunden: boolean
  tagesverlauf: HeuteSlot[]
  quellen_linien: HeuteQuellenLinie[]
  naechste_tage: HeuteNaechsterTag[]
  quellen_nicht_gezaehlt: { quelle: string; grund: string }[]
  grundmenge: Record<string, string>
}

// «Heute steuern» (Horizont «Heute», Stufe C4, O-4) — Route K3-9 `GET /aussichten/heute/{id}/steuern`.
// Jeder Wert ist ein Export-Sensor desselben Sensor-Laufs wie REST und MQTT (gerundet wie dort); der Client rechnet nichts.

/** Ein Export-Sensor mit seinen Attributen (`attribute`: wie MQTT sie publiziert). */
export interface SteuerSensor extends Omit<SensorExportItem, 'value'> {
  /** Wie die Route ihn trägt — die Schalt-Sensoren («Überschuss verfügbar», «Speicher voll» …) als `true`/`false`. */
  value: number | string | boolean | null
  attribute: Record<string, unknown>
}

/** Ein Wert des Sensor-Laufs: Sensor, Verbrauchsmodell (`null` = gemessen) und ob er an Home Assistant geht. */
export interface SteuerWert {
  sensor: SteuerSensor
  modell: 'A' | 'B' | null
  an_home_assistant: boolean
}

/** Ein Geräte-Fenster: Kosten und Ersparnis aus seinen Attributen; ohne `ersparnis_attribut` (Kühlfenster) kein Betrag. */
export interface SteuerFenster {
  wert: SteuerWert
  kosten_cent: number | null
  ersparnis_cent: number | null
  ersparnis_attribut: 'ersparnis_cent_vs_jetzt' | 'ersparnis_cent_vs_profil' | null
}

export interface SteuerGeraet {
  investition_id: number
  bezeichnung: string | null
  typ: string | null
  fenster: SteuerFenster[]
}

export interface SteuernAntwort {
  anlage_id: number
  /** Die Uhr des Sensor-Laufs (ISO, Ortszeit der Installation). */
  stand: string
  /** Der MQTT-Export ist an — sonst geht kein Wert an Home Assistant. */
  export_aktiviert: boolean
  speicher: SteuerWert[]
  ueberschuss: SteuerWert[]
  abweichung: SteuerWert[]
  /** K3-6 (Modell A, kein Sensor): der erwartete Überschuss, wenn das Auto heute nicht lädt. */
  ueberschuss_vor_dem_auto_kwh: number | null
  erwarteter_ueberschuss_aus: string | null
  /** K3-11: `null` ohne erwarteten Überschuss (keine Grundlage). */
  nichts_zu_verschieben: boolean | null
  nichts_zu_verschieben_schwelle_kwh: number
  fenster: SteuerGeraet[]
  /** Modell → Beschreibung (N-392): A = Überschuss und Fenster, B = Speicher-Simulation. */
  modelle: Record<string, string>
  /** Tagesleiste (12.12.2026): welche Stunde von heute ein Platz der Stundenreihen in den Attributen trägt (Plätze
   *  1 … 24, Backward-Slot) — die Sicht legt die Plätze nicht selbst auf Uhrzeiten. */
  tagesachse?: AchsenStunde[]
}

/** Ein Platz der Stundenreihen und seine Stunde von heute (`ab`/`bis` ISO, wie die Fenster-Attribute). */
export interface AchsenStunde {
  platz: number
  ab: string
  bis: string
}

export const aussichtenApi = {
  /**
   * «Heute» (K3-9): Kopf, Tagesverlauf, weitere Quellen, nächste Tage.
   */
  async getHeute(anlageId: number): Promise<HeuteAntwort> {
    return api.get<HeuteAntwort>(`/aussichten/heute/${anlageId}`)
  },

  /**
   * «Heute steuern» (K3-9): Speicher, Überschuss, Fenster je Gerät, «nichts zu verschieben». Die Route rechnet je Aufruf
   * einen vollen Sensor-Lauf — beim Öffnen abrufen, nicht im Takt.
   */
  async getHeuteSteuern(anlageId: number): Promise<SteuernAntwort> {
    return api.get<SteuernAntwort>(`/aussichten/heute/${anlageId}/steuern`)
  },

  /**
   * Holt die Langfrist-PV-Prognose (Monate).
   */
  async getLangfristPrognose(anlageId: number, monate: number = 12): Promise<LangfristPrognose> {
    return api.get<LangfristPrognose>(`/aussichten/langfristig/${anlageId}?monate=${monate}`)
  },

  /**
   * Holt die Trend-Analyse basierend auf historischen Daten.
   */
  async getTrendAnalyse(anlageId: number, jahre: number = 3): Promise<TrendAnalyseResponse> {
    return api.get<TrendAnalyseResponse>(`/aussichten/trend/${anlageId}?jahre=${jahre}`)
  },

  /**
   * Holt die Finanzprognose mit ROI und Amortisation.
   */
  async getFinanzPrognose(anlageId: number, monate: number = 12): Promise<FinanzPrognose> {
    return api.get<FinanzPrognose>(`/aussichten/finanzen/${anlageId}?monate=${monate}`)
  },

  /**
   * Holt den Prognosen-Vergleich (OpenMeteo + Solcast + SFML).
   */
  async getPrognosenVergleich(anlageId: number): Promise<PrognosenVergleich> {
    return api.get<PrognosenVergleich>(`/aussichten/prognosen/${anlageId}`)
  },

  /**
   * Die zurückliegenden Tage des 7-Tage-Vergleichs (Stand «Vortag») und die Lerntage — aus der Güte-Route.
   */
  async getVergleichsTage(anlageId: number): Promise<VergleichsTageAntwort> {
    return api.get<VergleichsTageAntwort>(`/aussichten/prognosen/${anlageId}/guete?tage=7&stand=vortag`)
  },

  /**
   * Was die Auto-Erkennung für SFML/Solcast je Rolle findet.
   * Anlagenunabhängig — die Erkennung fragt die HA-Instanz, nicht die Anlage.
   */
  async getPrognoseQuellenStatus(): Promise<Record<string, PrognoseQuellenStatus>> {
    return api.get<Record<string, PrognoseQuellenStatus>>('/aussichten/prognose-quellen/status')
  },
}
