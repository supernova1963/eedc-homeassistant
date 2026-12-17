/**
 * Community API - Anonyme Datenübertragung an Community-Server
 */

import { api } from './client'
import { DEMO_DEFAULT } from '../lib/flags'
import {
  demoBenchmark, demoDistribution, demoMonthlyAverages,
  demoSpeicherByClass, demoWaermepumpeByArt,
  demoWaermepumpeByRegion, demoEAutoByUsage,
  demoRegionalStatistics, demoTrends, demoDegradation,
  demoGlobalStatistics, demoRanking, demoMonatsBenchmark,
} from './communityDemo'

// =============================================================================
// Types
// =============================================================================

/**
 * Ein Monatswert, wie er 1:1 an den Community-Server geht (Spiegel von
 * `prepare_community_data` / eedc-community `MonatswertInput`). Komponenten-
 * Felder sind nur gesetzt, wenn die Komponente im Monat Werte hatte.
 */
export interface MonatswertPreview {
  jahr: number
  monat: number
  ertrag_kwh: number
  einspeisung_kwh: number | null
  netzbezug_kwh: number | null
  autarkie_prozent: number | null
  eigenverbrauch_prozent: number | null
  eigenverbrauch_kwh?: number
  /** Leistung, durch die die Community «Ertrag je kWp» dieses Monats teilt (Fachregel C-8): Erzeuger mit
   *  Balkonkraftwerk am Monatsende, wie Cockpit → Monat. */
  spez_ertrag_nenner_kwp?: number
  /** PVGIS-SOLL des Monats — nur mit aktiver PVGIS-Prognose. */
  soll_ertrag_kwh?: number
  /** Vermiedenes CO₂ des Monats (PV, Wärmepumpe, E-Mobilität) — nur, wenn größer 0. */
  co2_vermieden_kg?: number
  // Speicher
  speicher_ladung_kwh?: number
  speicher_entladung_kwh?: number
  speicher_ladung_netz_kwh?: number
  // Wärmepumpe
  wp_stromverbrauch_kwh?: number
  wp_heizwaerme_kwh?: number
  wp_warmwasser_kwh?: number
  /** Ob der Server die Arbeitszahl dieses Monats verwenden darf (ja/nein). */
  wp_jaz_belastbar?: boolean
  wp_strom_kuehlen_kwh?: number
  /** Strom, den der Server von der Arbeitszahl abzieht (Kühlen · Lüften · Entfeuchten). */
  wp_strom_funktionsfremd_abzug_kwh?: number
  // E-Auto
  eauto_ladung_gesamt_kwh?: number
  eauto_ladung_pv_kwh?: number
  eauto_ladung_extern_kwh?: number
  eauto_km?: number
  eauto_v2h_kwh?: number
  /** «Ladung je 100 km» (Fachregel E-20): Ladung zu Hause und unterwegs der privaten E-Autos mit Kilometern und Ladung —
   *  in jedem Monat mit privatem E-Auto, 0 und 0 heißt «kein Wert». */
  eauto_verbrauch_basis_kwh?: number
  /** Die Kilometer dieser Autos — das Gegenstück zu `eauto_verbrauch_basis_kwh`. */
  eauto_verbrauch_basis_km?: number
  // Wallbox
  wallbox_ladung_kwh?: number
  wallbox_ladung_pv_kwh?: number
  wallbox_ladevorgaenge?: number
  // Balkonkraftwerk
  bkw_erzeugung_kwh?: number
  bkw_eigenverbrauch_kwh?: number
  bkw_speicher_ladung_kwh?: number
  bkw_speicher_entladung_kwh?: number
  // Sonstiges
  sonstiges_verbrauch_kwh?: number
}

export interface CommunityDataPreview {
  region: string
  kwp: number
  ausrichtung: string
  neigung_grad: number
  speicher_kwh: number | null
  /** N-833: `null` ohne gepflegtes Installationsdatum — dann geht kein Jahr mit. */
  installation_jahr: number | null
  hat_waermepumpe: boolean
  hat_eauto: boolean
  hat_wallbox: boolean
  hat_balkonkraftwerk: boolean
  hat_sonstiges: boolean
  wp_art: string | null
  /** Kühlung der (ersten) Wärmepumpe: `keine` · `aktiv` · `passiv`; `null` ohne Wärmepumpe. */
  kuehlung_art?: string | null
  wallbox_kw: number | null
  bkw_wp: number | null
  sonstiges_bezeichnung: string | null
  /** PVGIS-SOLL im Jahr — `null` ohne aktive PVGIS-Prognose. */
  soll_jahr_kwh?: number | null
  monatswerte: MonatswertPreview[]
  /** N-833: sendende eedc-Fassung (App-Version) und Herkunft. */
  eedc_version?: string
  herkunft?: 'addon' | 'standalone'
}

export interface PreviewResponse {
  vorschau: CommunityDataPreview
  anzahl_monate: number
  community_url: string
  bereits_geteilt: boolean
  /** N-833: gesetzt, wenn die Anlage nie gesendet wird (Demo-Anlage) — ein Satz für die Oberfläche. */
  nicht_teilbar_grund?: string | null
}

/**
 * Vergleichsdaten der eigenen Anlage.
 *
 * ⚠ Die Ertragsfelder duerfen `null` sein (Community-Server seit eedc #387,
 * Server-Haelfte gebaut 17.09.2026). Der Jahreswert entsteht aus **zwoelf
 * lueckenlosen Kalendermonaten**; hat die Anlage weniger, rechnet der Server
 * **saisonal** hoch — mit der PVGIS-Erwartung des eigenen Standorts als
 * Massstab, nicht mit dem Faktor zwoelf — und `basis_monate` sagt, worauf der
 * Wert beruht. Keinen Wert und keinen Rang gibt es nur mit Grund: veraltete
 * Daten (`basis_veraltet`) oder kein Massstab (`basis_grund`).
 *
 * Die Anzeige-Regel steht in `lib/communityFenster.ts` — sie ist der SoT, nicht
 * dieser Kommentar. (Hier stand bis zum 17.09.2026 die am 19.08. abgelehnte
 * Fassung „wer die zwoelf Monate nicht hat, bekommt keinen Wert und keinen
 * Rang" — ein Kommentar, den beim Aendern niemand angefasst hat.)
 */
export interface BenchmarkData {
  spez_ertrag_anlage: number | null
  spez_ertrag_durchschnitt: number | null
  spez_ertrag_region: number | null
  rang_gesamt: number | null
  anzahl_anlagen_gesamt: number
  rang_region: number | null
  anzahl_anlagen_region: number
  /** Lueckenlose Monate ab dem juengsten abgeschlossenen Monat rueckwaerts. */
  basis_monate?: number
  /** Laenge des Vergleichsfensters (12). */
  fenster_monate?: number
  /** Ende des Fensters — zum Beschriften („Stand 07/2026"). */
  basis_bis_jahr?: number | null
  basis_bis_monat?: number | null
  /** Juengster Monat liegt mehr als ein Jahr zurueck. */
  basis_veraltet?: boolean
  /**
   * Warum es keinen Jahreswert gibt (`veraltet` · `kein_massstab` ·
   * `keine_monate` · `kein_kwp`), sonst `null`. Server seit 17.09.2026.
   */
  basis_grund?: string | null
}

export interface ShareResponse {
  success: boolean
  message: string
  /** N-523: Monate, die der Server übersprungen oder als sehr hoch vermerkt hat
   *  („2026-07 übersprungen: unrealistischer Ertrag (212 kWh/kWp)"). Der Rest
   *  wurde angenommen — vorher wies ein solcher Monat den ganzen Datensatz ab. */
  hinweise?: string[]
  anlage_hash: string | null
  anzahl_monate: number | null
  benchmark: BenchmarkData | null
}

export interface CommunityStatus {
  online: boolean
  url: string
  version?: string
  error?: string
}

export interface DeleteResponse {
  success: boolean
  message: string
  anzahl_geloeschte_monate: number
}

// Zeitraum-Typ für Benchmark-Abfragen
export type ZeitraumTyp = 'letzter_monat' | 'letzte_12_monate' | 'letztes_vollstaendiges_jahr' | 'jahr' | 'seit_installation'

// =============================================================================
// Erweiterte Benchmark Types (vom Community-Server)
// =============================================================================

export interface KPIVergleich {
  wert: number
  community_avg?: number | null
  rang?: number | null
  von?: number | null
}

export interface PVBenchmark {
  /** `null`, solange die Anlage kein volles 12-Monats-Fenster hat (#387). */
  spez_ertrag?: KPIVergleich | null
}

export interface SpeicherBenchmark {
  kapazitaet?: KPIVergleich | null
  zyklen_jahr?: KPIVergleich | null
  /** N-524: Monate mit Speicherwert im Fenster — unter 12 ist Zyklen/Jahr hochgerechnet (×12/n). */
  basis_monate?: number | null
  wirkungsgrad?: KPIVergleich | null
  netz_anteil?: KPIVergleich | null
}

export interface WaermepumpeBenchmark {
  jaz?: KPIVergleich | null
  jaz_typ?: KPIVergleich | null  // typ-spezifischer Vergleich (nur gleiche WP-Art)
  wp_art?: string | null
  stromverbrauch?: KPIVergleich | null
  waermeerzeugung?: KPIVergleich | null
}

export interface EAutoBenchmark {
  ladung_gesamt?: KPIVergleich | null
  pv_anteil?: KPIVergleich | null
  km?: KPIVergleich | null
  verbrauch_100km?: KPIVergleich | null
  v2h?: KPIVergleich | null
}

export interface WallboxBenchmark {
  ladung?: KPIVergleich | null
  pv_anteil?: KPIVergleich | null
  ladevorgaenge?: KPIVergleich | null
}

export interface BKWBenchmark {
  erzeugung?: KPIVergleich | null
  spez_ertrag?: KPIVergleich | null
  eigenverbrauch?: KPIVergleich | null
}

export interface ErweiterteBenchmarkData {
  /** `null` ohne volles 12-Monats-Fenster (#387) — nur die Monatsvergleiche bleiben. */
  pv?: PVBenchmark | null
  speicher?: SpeicherBenchmark | null
  waermepumpe?: WaermepumpeBenchmark | null
  eauto?: EAutoBenchmark | null
  wallbox?: WallboxBenchmark | null
  balkonkraftwerk?: BKWBenchmark | null
}

export interface MonatswertOutput {
  jahr: number
  monat: number
  ertrag_kwh: number
  einspeisung_kwh?: number | null
  netzbezug_kwh?: number | null
  autarkie_prozent?: number | null
  eigenverbrauch_prozent?: number | null
  spez_ertrag_kwh_kwp?: number | null
  // Komponenten-KPIs
  speicher_ladung_kwh?: number | null
  speicher_entladung_kwh?: number | null
  speicher_ladung_netz_kwh?: number | null
  wp_stromverbrauch_kwh?: number | null
  wp_heizwaerme_kwh?: number | null
  wp_warmwasser_kwh?: number | null
  eauto_ladung_gesamt_kwh?: number | null
  eauto_ladung_pv_kwh?: number | null
  eauto_ladung_extern_kwh?: number | null
  eauto_km?: number | null
  eauto_v2h_kwh?: number | null
  wallbox_ladung_kwh?: number | null
  wallbox_ladung_pv_kwh?: number | null
  wallbox_ladevorgaenge?: number | null
  bkw_erzeugung_kwh?: number | null
  bkw_eigenverbrauch_kwh?: number | null
  bkw_speicher_ladung_kwh?: number | null
  bkw_speicher_entladung_kwh?: number | null
  sonstiges_verbrauch_kwh?: number | null
}

export interface AnlageOutput {
  anlage_hash: string
  region: string
  kwp: number
  ausrichtung: string
  neigung_grad: number
  speicher_kwh?: number | null
  /** N-833: `null`, wenn ohne Installationsjahr geteilt — «seit Installation» antwortet dann mit den letzten 12 Monaten. */
  installation_jahr: number | null
  hat_waermepumpe: boolean
  hat_eauto: boolean
  hat_wallbox: boolean
  hat_balkonkraftwerk: boolean
  hat_sonstiges: boolean
  wallbox_kw?: number | null
  bkw_wp?: number | null
  sonstiges_bezeichnung?: string | null
  wp_art?: string | null
  monatswerte: MonatswertOutput[]
}

export interface CommunityBenchmarkResponse {
  anlage: AnlageOutput
  benchmark: BenchmarkData
  benchmark_erweitert: ErweiterteBenchmarkData
  zeitraum: ZeitraumTyp
  zeitraum_label: string
}

// =============================================================================
// Erweiterte Statistik Types (Phase 5)
// =============================================================================

export interface AusstattungsQuoten {
  speicher: number
  waermepumpe: number
  eauto: number
  wallbox: number
  balkonkraftwerk: number
}

export interface TypischeAnlage {
  kwp: number
  ausrichtung: string
  neigung_grad: number
  speicher_kwh: number | null
}

export interface GlobaleStatistik {
  anzahl_anlagen: number
  anzahl_regionen: number
  durchschnitt: {
    kwp: number
    spez_ertrag: number
    speicher_kwh: number | null
    autarkie_prozent: number | null
    eigenverbrauch_prozent: number | null
  }
  ausstattungsquoten: AusstattungsQuoten
  typische_anlage: TypischeAnlage
  stand: string
}

export interface MonatsDurchschnitt {
  jahr: number
  monat: number
  spez_ertrag_avg: number
  anzahl_anlagen: number
}

export interface MonatlicheDurchschnitte {
  monate: MonatsDurchschnitt[]
}

export interface RegionStatistik {
  region: string
  anzahl_anlagen: number
  durchschnitt_kwp: number
  durchschnitt_spez_ertrag: number
  durchschnitt_autarkie: number | null
  anteil_mit_speicher: number
  anteil_mit_waermepumpe: number
  anteil_mit_eauto: number
  anteil_mit_wallbox: number
  anteil_mit_balkonkraftwerk: number
  // Performance-Durchschnitte (Ø pro Monat, nur Anlagen mit dem Gerät)
  avg_speicher_ladung_kwh: number | null
  avg_speicher_entladung_kwh: number | null
  /**
   * **Energiegewichtet**: Σ Wärme ÷ Σ Strom über alle Monatszeilen der Region.
   *
   * ⛔ **Keine Arbeitszahl je Anlage** — Zähler und Nenner stammen aus
   * verschiedenen Anlagen (Wärme/Klima-SOLL **R2**). Die Anzeige heißt deshalb
   * „Wärme je kWh Strom", nicht „JAZ". Die Arbeitszahl der **typischen Anlage**
   * ist eine andere Größe und steht in `/components/waermepumpe/by-region`;
   * beide bleiben nebeneinander bestehen (Entscheid Maintainer 07.09.2026, (c)).
   * Der Feldname bleibt, weil ein Umbenennen nur Vertrag kostet.
   */
  avg_wp_jaz: number | null
  /** Zahl der Anlagen hinter `avg_wp_jaz` — nicht `anzahl_anlagen`. */
  wp_jaz_anzahl?: number | null
  avg_eauto_km: number | null
  avg_eauto_ladung_kwh: number | null
  avg_wallbox_kwh: number | null
  avg_wallbox_pv_anteil: number | null
  avg_bkw_kwh: number | null
}

export interface VerteilungsBin {
  von: number
  bis: number
  anzahl: number
}

export interface VerteilungsStatistik {
  min: number
  max: number
  median: number
  durchschnitt: number
  stdabweichung: number
}

export interface Verteilung {
  metric: string
  einheit: string
  bins: VerteilungsBin[]
  statistik: VerteilungsStatistik
}

export interface RankingEintrag {
  rang: number
  wert: number
  region: string
  kwp: number
  /** Nur `spez_ertrag`: Monate hinter dem Wert — unter 12 ist er saisonal hochgerechnet (#387). */
  basis_monate?: number | null
}

export interface Ranking {
  category: string
  label: string
  einheit: string
  zeitraum: string
  ranking: RankingEintrag[]
  eigener_rang?: number | null
  eigener_wert?: number | null
}

// Komponenten Types - angepasst an tatsächliche Server-Antwort
export interface SpeicherKlasse {
  von_kwh: number
  bis_kwh: number | null
  anzahl: number
  durchschnitt_wirkungsgrad: number | null
  durchschnitt_zyklen: number | null
  durchschnitt_netz_anteil: number | null
}

export interface SpeicherByClass {
  klassen: SpeicherKlasse[]
}

export interface WPRegion {
  region: string
  anzahl: number
  durchschnitt_jaz: number | null
  durchschnitt_stromverbrauch: number | null
}

export interface WPByRegion {
  regionen: WPRegion[]
}

/**
 * Ein Bauart-Segment des Community-Vergleichs.
 *
 * ⭐ Der Server liefert das seit Langem (`/components/waermepumpe/by-art`,
 * Docstring dort: „Ermoeglicht fairen Vergleich"). Bis zum 06.09.2026 hatte
 * der Endpunkt **keinen einzigen Konsumenten** im Client — waehrend der
 * Regionalbalken daneben Luft-Wasser, Sole-Wasser und Luft-Luft in dieselben
 * Werte warf. Gemeldet von rapahl (PN 92196).
 */
export interface WPArtStats {
  wp_art: string
  label: string
  anzahl: number
  durchschnitt_jaz: number | null
}

export interface WPByArt {
  arten: WPArtStats[]
}

export interface EAutoKlasse {
  klasse: string
  beschreibung: string
  anzahl: number
  durchschnitt_pv_anteil: number | null
  durchschnitt_verbrauch_100km: number | null
}

export interface EAutoByUsage {
  klassen: EAutoKlasse[]
}

// Trend Types
export interface TrendPunkt {
  monat: string
  wert: number
}

export interface TrendDaten {
  period: string
  trends: {
    anzahl_anlagen: TrendPunkt[]
    durchschnitt_kwp: TrendPunkt[]
    speicher_quote: TrendPunkt[]
    waermepumpe_quote: TrendPunkt[]
    eauto_quote: TrendPunkt[]
  }
}

export interface AlterErtrag {
  alter_jahre: number
  anzahl: number
  durchschnitt_spez_ertrag: number
}

export interface DegradationsAnalyse {
  nach_alter: AlterErtrag[]
  durchschnittliche_degradation_prozent_jahr: number
}

export type TrendPeriod = '12_monate' | '24_monate' | 'gesamt'

// =============================================================================
// Monats-Benchmark Types
// =============================================================================

export interface MonatsKPI {
  durchschnitt: number | null
  median: number | null
  min: number | null
  max: number | null
  anzahl_anlagen: number
}

export interface MonatsVergleich {
  jahr: number
  monat: number
  anzahl_anlagen: number
  spez_ertrag: MonatsKPI | null
  autarkie: MonatsKPI | null
  eigenverbrauch: MonatsKPI | null
  einspeisung: MonatsKPI | null
  netzbezug: MonatsKPI | null
  speicher_ladung?: MonatsKPI | null
  speicher_entladung?: MonatsKPI | null
  wp_stromverbrauch?: MonatsKPI | null
  eauto_ladung?: MonatsKPI | null
  bkw_erzeugung?: MonatsKPI | null
}

// =============================================================================
// API Client
// =============================================================================

/** Antwort von `GET /community/nachsende-status` (Fachregel C-6). */
export interface NachsendeStatus {
  /** Lief der automatische Lauf für diese Version schon durch? */
  erledigt: boolean
  /** Anlagen, die geteilt haben, nicht automatisch senden und in dieser Version noch nicht übertragen haben. */
  offen: { anlage_id: number; anlagenname: string }[]
}

export const communityApi = {
  /**
   * Prüft ob der Community-Server erreichbar ist
   */
  async getStatus(): Promise<CommunityStatus> {
    return api.get<CommunityStatus>('/community/status')
  },

  /**
   * Gibt eine Vorschau der zu teilenden Daten zurück
   */
  async getPreview(anlageId: number): Promise<PreviewResponse> {
    return api.get<PreviewResponse>(`/community/preview/${anlageId}`)
  },

  /**
   * Überträgt anonymisierte Anlagendaten an den Community-Server
   */
  async share(anlageId: number): Promise<ShareResponse> {
    return api.post<ShareResponse>(`/community/share/${anlageId}`)
  },

  /**
   * Wer muss seinen Datensatz nach dem Update einmal neu teilen? (Fachregel C-6)
   *
   * Anlagen mit `community_auto_share` senden einmal je Version von selbst;
   * alle anderen, die geteilt haben, stehen in `offen` und bekommen den Hinweis
   * samt vorhandenem Teilen-Knopf, bis sie in dieser Version übertragen haben.
   */
  async getNachsendeStatus(): Promise<NachsendeStatus> {
    return api.get<NachsendeStatus>('/community/nachsende-status')
  },

  /**
   * Löscht die geteilten Daten vom Community-Server
   */
  async delete(anlageId: number): Promise<DeleteResponse> {
    return api.delete<DeleteResponse>(`/community/delete/${anlageId}`)
  },

  /**
   * Ruft erweiterte Benchmark-Daten vom Community-Server ab.
   * WICHTIG: Nur verfügbar wenn Anlage bereits mit Community geteilt wurde!
   */
  async getBenchmark(
    anlageId: number,
    zeitraum: ZeitraumTyp = 'letzte_12_monate',
    jahr?: number,
  ): Promise<CommunityBenchmarkResponse> {
    if (DEMO_DEFAULT) return Promise.resolve(demoBenchmark(zeitraum))
    const params = new URLSearchParams({ zeitraum })
    if (jahr) {
      params.append('jahr', jahr.toString())
    }
    return api.get<CommunityBenchmarkResponse>(
      `/community/benchmark/${anlageId}?${params.toString()}`
    )
  },

  // =============================================================================
  // Erweiterte Statistiken (Phase 5)
  // =============================================================================

  /**
   * Globale Community-Statistiken
   */
  async getGlobalStatistics(): Promise<GlobaleStatistik> {
    if (DEMO_DEFAULT) return Promise.resolve(demoGlobalStatistics())
    return api.get<GlobaleStatistik>('/community/statistics/global')
  },

  /**
   * Monatliche Community-Durchschnitte
   */
  async getMonthlyAverages(monate: number = 12): Promise<MonatlicheDurchschnitte> {
    if (DEMO_DEFAULT) return Promise.resolve(demoMonthlyAverages())
    return api.get<MonatlicheDurchschnitte>(`/community/statistics/monthly-averages?monate=${monate}`)
  },

  /**
   * Regionale Statistiken (alle Bundesländer)
   */
  async getRegionalStatistics(): Promise<RegionStatistik[]> {
    if (DEMO_DEFAULT) return Promise.resolve(demoRegionalStatistics())
    return api.get<RegionStatistik[]>('/community/statistics/regional')
  },

  /**
   * Details zu einer Region
   */
  async getRegionalDetails(region: string): Promise<RegionStatistik> {
    return api.get<RegionStatistik>(`/community/statistics/regional/${region}`)
  },

  /**
   * Verteilungsdaten für Histogramme
   */
  async getDistribution(metric: string, bins: number = 10): Promise<Verteilung> {
    if (DEMO_DEFAULT) return Promise.resolve(demoDistribution())
    return api.get<Verteilung>(`/community/statistics/distributions/${metric}?bins=${bins}`)
  },

  /**
   * Top-N Ranglisten
   */
  async getRanking(category: string, limit: number = 10): Promise<Ranking> {
    if (DEMO_DEFAULT) return Promise.resolve(demoRanking())
    return api.get<Ranking>(`/community/statistics/rankings/${category}?limit=${limit}`)
  },

  // =============================================================================
  // Komponenten Deep-Dives
  // =============================================================================

  /**
   * Speicher-Statistiken nach Kapazitätsklasse
   */
  async getSpeicherByClass(): Promise<SpeicherByClass> {
    if (DEMO_DEFAULT) return Promise.resolve(demoSpeicherByClass())
    return api.get<SpeicherByClass>('/community/components/speicher/by-class')
  },

  /**
   * Wärmepumpen-Statistiken nach Region
   */
  async getWaermepumpeByRegion(): Promise<WPByRegion> {
    if (DEMO_DEFAULT) return Promise.resolve(demoWaermepumpeByRegion())
    return api.get<WPByRegion>('/community/components/waermepumpe/by-region')
  },

  /**
   * Waermepumpen-Statistiken nach BAUART — der faire Vergleich.
   *
   * Eine Luft-Wasser-Waermepumpe erreicht bauartbedingt andere Arbeitszahlen
   * als eine Sole-Wasser-Anlage; eine Split-Klimaanlage wieder andere. Wer sie
   * in einen Topf wirft, vergleicht die Physik, nicht die Anlage.
   */
  async getWaermepumpeByArt(): Promise<WPByArt> {
    if (DEMO_DEFAULT) return Promise.resolve(demoWaermepumpeByArt())
    return api.get<WPByArt>('/community/components/waermepumpe/by-art')
  },

  /**
   * E-Auto-Statistiken nach Nutzungsintensität
   */
  async getEAutoByUsage(): Promise<EAutoByUsage> {
    if (DEMO_DEFAULT) return Promise.resolve(demoEAutoByUsage())
    return api.get<EAutoByUsage>('/community/components/eauto/by-usage')
  },

  // =============================================================================
  // Trends
  // =============================================================================

  /**
   * Zeitliche Trends der Community-Daten
   */
  async getTrends(period: TrendPeriod): Promise<TrendDaten> {
    if (DEMO_DEFAULT) return Promise.resolve(demoTrends())
    return api.get<TrendDaten>(`/community/trends/${period}`)
  },

  /**
   * Degradations-Analyse nach Anlagenalter
   */
  async getDegradation(): Promise<DegradationsAnalyse> {
    if (DEMO_DEFAULT) return Promise.resolve(demoDegradation())
    return api.get<DegradationsAnalyse>('/community/trends/degradation')
  },

  /**
   * Öffentlicher Monats-Benchmark — kein Hash nötig
   */
  async getMonatsBenchmark(jahr: number, monat: number): Promise<MonatsVergleich> {
    if (DEMO_DEFAULT) return Promise.resolve(demoMonatsBenchmark(jahr, monat))
    return api.get<MonatsVergleich>(`/community/benchmark/monat/${jahr}/${monat}`)
  },
}
