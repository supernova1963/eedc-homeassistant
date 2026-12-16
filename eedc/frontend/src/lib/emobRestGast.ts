/**
 * E-17 / E-19 Satz 2 (Vorhaben «E-Mobilität abschließen», Stufe 2b): die zwei Zeilen neben der Heimladung der eigenen
 * Autos — «Nicht zugeordnet» (der Rest der Wallbox, den kein eigenes Auto trägt) und «Gastfahrzeuge» (die Zahl, die die
 * Ladeseite den Gastfahrzeugen zuordnet). Die Zahlen kommen fertig aus dem Backend (`emob_nicht_zugeordnet_und_gast`);
 * hier stehen nur Beschriftung, Hinweis-Text und die Regel «Zeile nur, wenn > 0» — eine Stelle für Cockpit → Monat,
 * Cockpit → Jahr und den Wallbox-Hub. Die Zeile des Rests heißt nie «Gast» (E-17).
 */

export interface EmobRestGastFelder {
  emob_nicht_zugeordnet_kwh?: number | null
  emob_nicht_zugeordnet_pv_kwh?: number | null
  emob_nicht_zugeordnet_netz_kwh?: number | null
  emob_gast_kwh?: number | null
  emob_gast_pv_kwh?: number | null
  emob_gast_netz_kwh?: number | null
}

export interface EmobRestGastZeile {
  titel: string
  hinweis: string
  kwh: number
  pvKwh: number | null
  netzKwh: number | null
}

export const EMOB_NICHT_ZUGEORDNET_TITEL = 'Nicht zugeordnet'
export const EMOB_NICHT_ZUGEORDNET_HINWEIS =
  'Ladung der Wallbox, die kein eigenes Auto trägt – zählt als Verbrauch, nicht in der Ersparnis.'
export const EMOB_GAST_TITEL = 'Gastfahrzeuge'
export const EMOB_GAST_HINWEIS =
  'Was die Ladeseite den Gastfahrzeugen zuordnet – Verbrauch der Wallbox, nicht Heimladung der eigenen Autos.'

/** Die Zeilen mit Wert über 0, in fester Reihenfolge. */
export function emobRestGastZeilen(d: EmobRestGastFelder): EmobRestGastZeile[] {
  const zeilen: EmobRestGastZeile[] = []
  if ((d.emob_nicht_zugeordnet_kwh ?? 0) > 0) {
    zeilen.push({
      titel: EMOB_NICHT_ZUGEORDNET_TITEL, hinweis: EMOB_NICHT_ZUGEORDNET_HINWEIS, kwh: d.emob_nicht_zugeordnet_kwh!,
      pvKwh: d.emob_nicht_zugeordnet_pv_kwh ?? null, netzKwh: d.emob_nicht_zugeordnet_netz_kwh ?? null,
    })
  }
  if ((d.emob_gast_kwh ?? 0) > 0) {
    zeilen.push({
      titel: EMOB_GAST_TITEL, hinweis: EMOB_GAST_HINWEIS, kwh: d.emob_gast_kwh!,
      pvKwh: d.emob_gast_pv_kwh ?? null, netzKwh: d.emob_gast_netz_kwh ?? null,
    })
  }
  return zeilen
}
