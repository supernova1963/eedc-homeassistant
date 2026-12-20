/**
 * Fehlerkalender, Güte nach Wetterlage und Monat, Stände eines Tages (Auswertungen → Prognose; «App: Prognose-Seiten»,
 * Stufe C4, O-7 und O-8) — Routen K3-9 `GET /aussichten/prognosen/{id}/guete/kalender`, `…/guete/lagen` und
 * `…/prognosen/{id}/staende`.
 *
 * Jede Zahl kommt fertig aus der Route (der Client rechnet nichts): Abweichung und Stufe je Tag mit den Stufen-Grenzen
 * als Feld, die Kennzahlen je Gruppe über die gemeinsamen Tage dieser Gruppe, die Stände je Stunde und Quelle mit dem
 * gemessenen Ist als Ziel. Regel F-21 als Feld wie in der Route «guete».
 */
import { api } from './client'
import type { GueteStand, GueteZeile, GueteZeitraum, NutzenMonat, QuelleNichtGezaehlt } from './prognoseGuete'

/** Stufe eines Kalendertags (Grenzen im Feld `stufen_grenzen`). */
export type KalenderStufe = 'treffer' | 'zu_hoch' | 'zu_niedrig'

export interface KalenderTag {
  datum: string
  /** Prognose − Ist (kWh, eine Stelle; + = zu hoch) — nur an den gemeinsamen Tagen der Güte. */
  abweichung_kwh: number | null
  stufe: KalenderStufe | null
  /** Ohne Abweichung: `kein_ist` · `ohne_tagesvergleich` · `keine_prognose` · `nicht_in_allen_zeilen` · `pv_randluecke` (der PV-Zähler deckt den Tag nicht ganz). */
  grund: string | null
}

export interface KalenderStufenGrenzen {
  stufen: KalenderStufe[]
  /** Anteil des Ists, bis zu dem ein Tag ein Treffer ist (0,25 = 25 %). */
  treffer_anteil: number
  /** … mindestens so viele kWh. */
  treffer_untergrenze_kwh: number
  regel: string
}

export interface KalenderAntwort {
  anlage_id: number
  von: string
  bis: string
  stand: GueteStand
  quelle: string
  zeile_vorhanden: boolean
  /** Ist die Quelle eine Zeile der Prognosegüte (eedc, Wetterdienst ohne Korrektur)? Dann sind die gefärbten Tage genau
   *  deren gemeinsame Tage; bei einer fremden Quelle die davon, an denen auch sie einen Wert hat. */
  quelle_in_prognoseguete: boolean
  quelle_nicht_gezaehlt: string | null
  /** Die gemeinsamen Tage der Prognosegüte desselben Zeitraums und Stands. */
  tage: number
  /** Gefärbte Tage (Grundmenge im Feld `grundmenge.tage_mit_abweichung`). */
  tage_mit_abweichung: number
  stufen_grenzen: KalenderStufenGrenzen
  tage_liste: KalenderTag[]
  quellen_nicht_gezaehlt: QuelleNichtGezaehlt[]
  grundmenge: Record<string, string>
}

/** Die Güte einer Wetterlage oder eines Monats über die gemeinsamen Tage dieser Gruppe. */
export interface GueteGruppe {
  /** `klar` · `diffus` · `wechselhaft` · `ohne_wetter` bzw. `JJJJ-MM`. */
  gruppe: string
  tage: number
  zeilen: GueteZeile[]
}

/** Eine Tabelle nach Wetterlage und nach Monat — die Tage aller Gruppen ergeben `tage`. */
export interface GruppenTabelle {
  tage: number
  lagen: GueteGruppe[]
  monate: GueteGruppe[]
}

export interface LagenAntwort {
  anlage_id: number
  von: string
  bis: string
  stand: GueteStand
  /** Die gemeinsamen Tage der Prognosegüte; die Tage aller Gruppen ergeben zusammen diese Zahl. */
  tage: number
  lagen: GueteGruppe[]
  monate: GueteGruppe[]
  /** Die Quellen über die gemeinsamen Tage des Quellen-Vergleichs (die Seite zeigt sie nur mit fremder Quelle). */
  quellen_vergleich: GruppenTabelle | null
  korrektur_nutzen_je_monat: NutzenMonat[]
  quellen_nicht_gezaehlt: QuelleNichtGezaehlt[]
  lage_regel: string
  grundmenge: Record<string, string>
}

/** Eine Stunde der Mitschrift: je gezählter Quelle der Tagesertrag, den sie in dieser Stunde für den Tag nannte. */
export interface StandZeile {
  stand_tag: string
  stunde: number
  werte: Record<string, number>
}

export interface StaendeAntwort {
  anlage_id: number
  tag: string
  quellen: string[]
  zeilen: StandZeile[]
  /** Das gemessene Ist des Tages; `null` mit `ist_grund`. */
  ist_kwh: number | null
  /** `kein_ist` (kein PV-Messwert) · `pv_randluecke` (der PV-Zähler deckt den Tag nicht ganz) · `heute_laeuft` (der Tag ist
   *  nicht vorbei). */
  ist_grund: string | null
  /** `false` an einem Tag ohne Tagesvergleich — das Ist steht, zählt aber in keiner Güte. */
  tagesvergleich: boolean
  /** Treffer-Bereich um das Ist (Regel der Kennzahl «Treffer», vom Backend gerechnet): eine Prognose zwischen den zwei
   *  Grenzen zählte als Treffer. `null` ohne Ist und an einem Tag ohne Tagesvergleich; die untere Grenze kann unter 0 liegen. */
  treffer_unten_kwh: number | null
  treffer_oben_kwh: number | null
  quellen_nicht_gezaehlt: QuelleNichtGezaehlt[]
}

export const prognoseKalenderApi = {
  getKalender(anlageId: number, tage: GueteZeitraum, stand: GueteStand): Promise<KalenderAntwort> {
    return api.get<KalenderAntwort>(`/aussichten/prognosen/${anlageId}/guete/kalender?tage=${tage}&stand=${stand}`)
  },
  getLagen(anlageId: number, tage: GueteZeitraum, stand: GueteStand): Promise<LagenAntwort> {
    return api.get<LagenAntwort>(`/aussichten/prognosen/${anlageId}/guete/lagen?tage=${tage}&stand=${stand}`)
  },
  /** Ohne `tag` gilt heute (Route). */
  getStaende(anlageId: number, tag: string | null): Promise<StaendeAntwort> {
    return api.get<StaendeAntwort>(`/aussichten/prognosen/${anlageId}/staende${tag ? `?tag=${tag}` : ''}`)
  },
}
