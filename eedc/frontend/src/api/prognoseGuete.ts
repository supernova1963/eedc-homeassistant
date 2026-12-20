/**
 * Prognosegüte (Auswertungen → Prognose, Blöcke «Prognosegüte» und «Quellen-Vergleich») — Route K3-9
 * `GET /aussichten/prognosen/{id}/guete` («App: Prognose-Seiten», Stufe C4, O-5 und O-6).
 *
 * Jede Zahl kommt fertig aus der Route (der Client rechnet nichts): Kennzahlen je Zeile über die gemeinsamen Tage,
 * Tage des Fensters mit gezähltem Ist, Nutzen der gelernten Korrektur je Monat, Regel F-21 als Feld. Die alten Felder
 * der Route `/genauigkeit` (MAPE, Ausreißer, Empfehlung, `tage[]`) liest diese Fläche nicht.
 */
import { api } from './client'

/** Stand der Prognose, gegen den gezählt wird (K3-3). */
export type GueteStand = 'vortag' | 'morgen' | 'mittag' | 'abend'
/** Zeitraum in Tagen, den die Seite anbietet (O-5). */
export type GueteZeitraum = 14 | 30 | 90

/** Eine Zeile der Güte-Tabelle: eine Quelle oder eine Vergleichsgröße. */
export interface GueteZeile {
  /** `eedc` · `openmeteo` · `solcast` · `sfml` · `noxcast` · `wie_gestern` · `monatsmittel` */
  quelle: string
  art: 'quelle' | 'vergleich'
  tagesfehler_kwh: number | null
  schieflage_kwh: number | null
  fehler_je_ertrag_prozent: number | null
  treffer_tage: number
  treffer_prozent: number | null
}

/** Eine Güte-Tabelle: «Prognosegüte» (Mindestfall) oder «Quellen-Vergleich» — jede mit ihren eigenen gemeinsamen Tagen. */
export interface GueteTabelle {
  stand: GueteStand
  /** Gemeinsame Tage DIESER Tabelle: jede ihrer Zeilen hat an jedem dieser Tage einen Wert, mit Tagesvergleich und gemessenem Ist. */
  tage: number
  belastbar: boolean
  /** Erster und letzter gemeinsamer Tag DIESER Tabelle (ISO); `null` ohne gemeinsamen Tag. Dazwischen können Tage fehlen. */
  erster_tag: string | null
  letzter_tag: string | null
  zeilen: GueteZeile[]
  /** `keine_aktive_prognose`, wenn die Zeile «Monatsmittel» fehlt. */
  monatsmittel_fehlt: string | null
}

/** Regel F-21: eine Quelle des Home Assistant, die an dieser Anlage nicht gezählt wird, mit Grund. */
export interface QuelleNichtGezaehlt {
  quelle: string
  grund: 'nicht_gewaehlt' | 'keine_mitschrift'
}

export interface NutzenMonat {
  /** `JJJJ-MM` */
  monat: string
  nutzen_kwh_je_tag: number | null
  tage: number
}

/** Ein Kalendertag des Fensters (Tages-Ist neben der Güte). */
export interface GueteTag {
  datum: string
  /** Gezähltes Ist; `null` nur ohne PV-Schlüssel (dann «—»), gemessene 0 kWh stehen als 0. */
  ist_kwh: number | null
  /** `null` an den gemeinsamen Tagen der Prognosegüte; sonst `kein_ist` · `ohne_tagesvergleich` · `keine_prognose` · `nicht_in_allen_zeilen` · `pv_randluecke` (der PV-Zähler deckt den Tag nicht ganz; `ist_kwh` bleibt `null`). */
  grund: string | null
  /** Prognose je Zeile beider Tabellen (Name → kWh). */
  werte: Record<string, number>
}

/** Stand des Wächters «Korrektur nur, wenn sie hilft» — zählt nur Tage mit mehr als 0,5 kWh Ist. */
export interface KorrekturStand {
  ausgesetzt: boolean
  tage: number
  fenster_tage: number
}

export interface GueteAntwort {
  anlage_id: number
  von: string
  bis: string
  zeitraum_tage: number
  /** Tabelle «Prognosegüte» (Mindestfall): eedc, Wetterdienst ohne Korrektur, «wie gestern», Monatsmittel. */
  guete: GueteTabelle
  /** Tabelle «Quellen-Vergleich»: jede gezählte Quelle, über ihre eigenen gemeinsamen Tage. */
  quellen_vergleich: GueteTabelle
  belastbar_ab_tagen: number
  quellen_nicht_gezaehlt: QuelleNichtGezaehlt[]
  korrektur_nutzen_je_monat: NutzenMonat[]
  grundmenge: Record<string, string>
  quelle_der_anlage: string
  /** Für SFML und NoxCast (nur gezählt): erster Tag der Mitschrift (ISO). */
  mitschrift_seit: Record<string, string>
  tage_liste: GueteTag[]
  korrektur_status: KorrekturStand | null
}

export const prognoseGueteApi = {
  getGuete(anlageId: number, tage: GueteZeitraum, stand: GueteStand): Promise<GueteAntwort> {
    return api.get<GueteAntwort>(`/aussichten/prognosen/${anlageId}/guete?tage=${tage}&stand=${stand}`)
  },
}
