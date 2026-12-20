/**
 * Footer-Aggregation der Werte-Tabelle: pro Metrik Summe (`sum`), Durchschnitt
 * (`avg`) oder mengengewichteter Durchschnitt (`gewichtet`, Gewicht = Spalte
 * `gewicht`); `none` → null. null-Werte werden übersprungen, leere
 * Spalte → null. Verhaltensgleich aus `TabelleTab.aggregateRows`, jetzt
 * granularitäts-agnostisch über `WerteZeile`.
 */
import type { WerteMetrik } from './registry'
import type { WerteZeile } from './zeile'

export function aggregiere(
  rows: WerteZeile[],
  metriken: WerteMetrik[],
): Record<string, number | null> {
  const result: Record<string, number | null> = {}
  for (const m of metriken) {
    const vals = rows
      .map((r) => r.wert(m.key))
      .filter((v): v is number => v != null)
    if (vals.length === 0) {
      result[m.key] = null
      continue
    }
    if (m.aggregation === 'sum') result[m.key] = vals.reduce((s, v) => s + v, 0)
    else if (m.aggregation === 'avg') result[m.key] = vals.reduce((s, v) => s + v, 0) / vals.length
    else if (m.aggregation === 'gewichtet' && m.gewicht) {
      // Mengengewichtet (A-1): nur Zeilen, die Wert UND Gewicht tragen; ohne
      // Gewicht (Σ = 0) gibt es keinen Ø — null, nicht 0.
      let zaehler = 0, nenner = 0
      for (const r of rows) {
        const v = r.wert(m.key); const w = r.wert(m.gewicht)
        if (v == null || w == null || w <= 0) continue
        zaehler += v * w; nenner += w
      }
      result[m.key] = nenner > 0 ? zaehler / nenner : null
    }
    else result[m.key] = null
  }
  return result
}

/** Die Kennzeichnung einer Fußzelle, die aus einer Teilmenge der Zeilen entsteht (Harte Regel Nr. 6) — ein Wort, kein Satz. */
export const FUSS_UNVOLLSTAENDIG = 'unvollständig'

/**
 * Harte Regel «Zähler und HA-Parität» Nr. 6: die Spalten, deren Fuß nur einen Teil der Zeilen zählt — mindestens eine
 * Zeile trägt einen Wert, mindestens eine nicht. Eine Zeile mit 0 ist ein Wert (Nr. 2 c). Beim mengengewichteten Ø fehlt
 * eine Zeile, wenn Wert oder Gewicht fehlen; eine Zeile mit Gewicht 0 trägt nichts zum Ø bei und fehlt nicht. Eine Spalte
 * ganz ohne Wert zeigt ohnehin «—» und steht hier nicht.
 */
export function unvollstaendigeSpalten(rows: WerteZeile[], metriken: WerteMetrik[]): Set<string> {
  const out = new Set<string>()
  for (const m of metriken) {
    if (m.aggregation === 'none' || (m.aggregation === 'gewichtet' && !m.gewicht)) continue
    let mit = 0, ohne = 0
    for (const r of rows) {
      const v = r.wert(m.key)
      const w = m.aggregation === 'gewichtet' && m.gewicht ? r.wert(m.gewicht) : 1
      if (w != null && w <= 0) continue
      if (v == null || w == null) ohne++
      else mit++
    }
    if (mit > 0 && ohne > 0) out.add(m.key)
  }
  return out
}

/**
 * Laufende Summe einer Monatsreihe (Chart «kumuliert»), Harte Regel «Zähler und HA-Parität» Nr. 6: ein Monat ohne
 * Wert hat keinen Punkt (`null`, Lücke in der Linie, leere CSV-Zelle), danach läuft die Summe der vorhandenen Monate
 * weiter; eine 0 ist ein Wert. Bis Etappe 1 Lauf 11 zählte ein Monat ohne Wert als 0 und die Linie lief waagerecht weiter.
 */
export function laufendeSumme(werte: (number | null | undefined)[]): (number | null)[] {
  let summe = 0
  return werte.map((w) => {
    if (w == null) return null
    summe += w
    return summe
  })
}
