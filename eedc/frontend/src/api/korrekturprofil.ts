/**
 * Korrekturprofil API
 *
 * Endpoints rund um das Korrekturprofil-Konzept:
 * - Wetter-Backfill aus Open-Meteo Archive
 * - Wetter-stratifizierte Stunden-Genauigkeit (interne eedc-Diagnose)
 *
 * Siehe docs/archive/KONZEPT-KORREKTURPROFIL.md
 */

import { api } from './client'

// =============================================================================
// Wetter-Backfill
// =============================================================================

export interface WetterBackfillResponse {
  status: 'ok' | 'skipped' | 'error'
  grund?: string | null
  fehler?: string | null
  tage_geupdated?: number | null
  stunden_geupdated?: number | null
  von?: string | null
  bis?: string | null
}

export const wetterBackfill = async (
  anlageId: number,
  maxTage = 730,
): Promise<WetterBackfillResponse> => {
  return api.post<WetterBackfillResponse>(
    `/korrekturprofil/${anlageId}/wetter-backfill?max_tage=${maxTage}`,
  )
}

// =============================================================================
// Wetter-Stratifizierung
// =============================================================================

export type Wetterklasse = 'klar' | 'diffus' | 'wechselhaft'

export interface StratifizierungEintrag {
  stunden_count: number
  mae_pct: number | null
  mbe_pct: number | null
}

export interface StratifizierungResponse {
  anlage_id: number
  tage_zeitraum: number
  stunden_klassifiziert: number
  tage_mit_prognose: number
  tage_ohne_wetter: number
  tep_tage_ohne_wetter: number
  pro_klasse: Record<Wetterklasse, StratifizierungEintrag>
  pro_klasse_stunde: Record<string, StratifizierungEintrag>  // key "klasse.stunde"
  // N-547: je Profil-Typ die Bin-Marken 'neu' (gegen das rohe, gekappte
  // Lern-SOLL gelernt) oder 'alt' (noch der zirkulaer gelernte Bestand,
  // gehalten bis zum Gate seiner Stufe). Schluesselraum wie
  // `datenpunkte_pro_bin` der jeweiligen Stufe.
  // `Partial`, weil das Backend nur die Typen liefert, deren Zeile schon
  // Marken traegt — eine Stufe ohne Profil fehlt im Objekt ganz.
  lern_basis_pro_bin: Partial<Record<ProfilTyp, Record<string, 'neu' | 'alt'>>>
  // Beginn der 365-Tage-Uebergangsregel (ISO-Datum) oder null.
  lern_umstellung_am: string | null
}

export const getStratifizierung = async (
  anlageId: number,
  tage = 90,
): Promise<StratifizierungResponse> => {
  return api.get<StratifizierungResponse>(
    `/korrekturprofil/${anlageId}/stratifizierung?tage=${tage}`,
  )
}

// =============================================================================
// Korrekturprofil — Aggregator + Lesen
// =============================================================================

export type ProfilTyp =
  | 'sonnenstand_wetter'
  | 'sonnenstand'
  | 'stunde'
  | 'skalar'

export interface ProfilEintrag {
  profil_typ: ProfilTyp
  bin_definition: Record<string, unknown>
  faktoren: Record<string, number | Record<string, number>>
  datenpunkte_pro_bin: Record<string, number>
  tage_eingegangen: number
  faktor_skalar: number | null
  aktualisiert_am: string | null
}

export interface ProfilResponse {
  anlage_id: number
  profile: ProfilEintrag[]
}

export const getProfile = async (anlageId: number): Promise<ProfilResponse> => {
  return api.get<ProfilResponse>(`/korrekturprofil/${anlageId}/profile`)
}

export interface AggregateResponse {
  status: 'ok' | 'skipped' | 'error'
  grund?: string | null
  tage_eingegangen?: number | null
  bins_sonnenstand_wetter?: number | null
  bins_stunde?: number | null
  bins_sonnenstand?: number | null
  skalar?: number | null
}

export const aggregateKorrekturprofil = async (
  anlageId: number,
  lookbackTage = 730,
): Promise<AggregateResponse> => {
  return api.post<AggregateResponse>(
    `/korrekturprofil/${anlageId}/aggregate?lookback_tage=${lookbackTage}`,
  )
}

// =============================================================================
// Sonnenbahn und Korrekturprofil (C5, Konzept plans/konzept-sonnenbahn-2026-12-12.md)
// Rechnet das Backend (services/korrekturprofil_sonnenbahn.py); Azimute kommen gewickelt
// um die Achsen-Mitte (180 = Süd, 360 = Nord), der Client skaliert nur.
// =============================================================================

/** Stufe, mit der der Prognose-Kanon eine Stunde gerechnet hat (`rueckfall` = Lernfaktor der Prognose,
 *  `ohne` = ohne Korrektur, ×1,00). */
export type SonnenbahnStufe = ProfilTyp | 'rueckfall' | 'ohne'
export type SonnenbahnSicht = Wetterklasse | 'alle'

export interface SonnenbahnFeld {
  az: number
  az_bis: number
  az_bin: number
  az_bin_bis: number
  hoehe: number
  hoehe_bis: number
  faktor: number | null
  stunden: number
  schwelle: number
  wirkt: boolean
}

export interface SonnenbahnHeuteStunde {
  stunde: number
  von: number
  bis: number
  az: number
  hoehe: number
  faktor: number
  faktor_kaskade: number
  stufe: SonnenbahnStufe
  klasse: Wetterklasse | null
  anzahl: number | null
  an_grenze: 'oben' | 'unten' | null
}

export interface SonnenbahnBahn {
  art: 'heute' | 'sommer' | 'tagundnacht' | 'winter'
  datum: string
  /** [Azimut, Höhe]; Höhe `null` = die Linie bricht. */
  punkte: [number, number | null][]
  hoechst_hoehe: number | null
  stunden: { stunde: number; az: number; hoehe: number }[]
}

export interface SonnenbahnAntwort {
  anlage_id: number
  hat_koordinaten: boolean
  datum: string | null
  achse: {
    mitte: number; von: number; bis: number; hoehe_bis: number
    ticks: { az: number; name: string; kurz: string }[]
  } | null
  bahnen: SonnenbahnBahn[]
  winter_nahe_heute: boolean
  sonne_jetzt: { zeit: string; az: number; richtung: string; hoehe: number; ueber_horizont: boolean } | null
  horizont: { anzahl: number; min: number; max: number; schrittweite: number; punkte: [number, number][] } | null
  felder: Partial<Record<SonnenbahnSicht, SonnenbahnFeld[]>>
  felder_zaehlung: Partial<Record<SonnenbahnSicht, { gesamt: number; wirken: number }>>
  felder_tage: number | null
  saison: { monat: number; stunden: number; wirkt: boolean }[]
  heute_stunden: SonnenbahnHeuteStunde[]
  stufen_zaehlung: { stufe: SonnenbahnStufe; stunden: number }[]
  prognose_heute: boolean
  korrektur_ausgesetzt: boolean
  pv: { az: number; richtung: string; flaechen: { kwp: number; neigung: number; typ: string }[] }[]
  ausrichtung_fehlt: boolean
  grenzen: { faktor_min?: number; faktor_max?: number }
  schwellen: { sonnenstand_wetter?: number; sonnenstand?: number; stunde_monat?: number; lernfaktor_tage?: number }
}

export const getSonnenbahn = async (anlageId: number): Promise<SonnenbahnAntwort> => {
  return api.get<SonnenbahnAntwort>(`/korrekturprofil/${anlageId}/sonnenbahn`)
}
