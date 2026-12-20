/**
 * CSV-Export der Werte-Tabelle — Header-/Zeilen-/Aggregat-Schema verhaltensgleich
 * aus `TabelleTab.handleExport`, jetzt granularitäts-agnostisch über `WerteZeile`.
 * Bei aktivem Vergleich wird jede Spalte zu drei Spalten (aktuell · Vergleich · Δ),
 * plus eine abschließende Aggregat-Zeile.
 */
import { exportToCSV } from '../../utils/export'
import type { WerteMetrik } from './registry'
import { PAARUNG_SPALTEN, type WerteZeile } from './zeile'
import { aggregiere, unvollstaendigeSpalten, FUSS_UNVOLLSTAENDIG } from './aggregate'
import { vergleichLookup, vergleichsAggregatBasis } from './vergleich'

export interface WerteCsvOptions {
  rows: WerteZeile[]
  /** Vergleichs-Zeilen (Vorjahr/Vergleichsmonat); null = kein Vergleich. */
  vorjahrRows: WerteZeile[] | null
  /** Label der aktuellen Spalte (z. B. "2025"). */
  jahrLabel: string | number
  /** Label der Vergleichsspalte (z. B. "2024"); null = kein Vergleich. */
  vergleichLabel: string | number | null
  /** Aktive Metriken in Anzeige-Reihenfolge. */
  metriken: WerteMetrik[]
  /** Einheit der Aggregat-Zeile ("Monate" / "Tage"). */
  einheitLabel: string
  dateiname: string
}

/** N-799 S3 (§7): Spalte «Kennzeichen» der Tagestabelle — nur, wenn eine Zeile eines trägt und eine der drei Spalten
 *  Überschuss, Defizit, Direktverbrauch exportiert wird; sonst bleibt der Export wie bisher. */
export const CSV_KENNZEICHEN_KOPF = 'Kennzeichen Überschuss/Defizit/Direktverbrauch'
export const CSV_KENNZEICHEN: Record<'fenster' | 'nicht_rechenbar', string> = {
  fenster: 'aus Zählerständen gerechnet',
  nicht_rechenbar: 'nicht bestimmbar',
}

export function exportWerteCsv({
  rows, vorjahrRows, jahrLabel, vergleichLabel, metriken, einheitLabel, dateiname,
}: WerteCsvOptions) {
  const vergleich = vorjahrRows != null && vergleichLabel != null
  const vorjahrLookup = vergleichLookup(vorjahrRows)

  const headers: string[] = ['Zeitraum']
  metriken.forEach((m) => {
    const base = m.unit ? `${m.label} (${m.unit})` : m.label
    if (vergleich) {
      headers.push(`${base} ${jahrLabel}`)
      headers.push(`${base} ${vergleichLabel}`)
      headers.push(`Δ vs. ${vergleichLabel}`)
    } else {
      headers.push(base)
    }
  })

  // C3/S20 (R3b, 2026-07-05): Rundung VOR dem Export — max. 4 NK. Kappt
  // Float-Artefakte (0.4−0.1 → „0,30000000000000004") ohne Datenverlust
  // (bewusst NICHT die Anzeige-decimals der Registry: die würden kWh auf 0 NK
  // stutzen — CSV bleibt maschinenlesbar präziser als die Tabelle).
  const rund = (v: number) => Math.round(v * 1e4) / 1e4
  const mitKennzeichen = rows.some((r) => r.paarung) && metriken.some((m) => PAARUNG_SPALTEN.includes(m.key))
  if (mitKennzeichen) headers.push(CSV_KENNZEICHEN_KOPF)

  const out: (string | number)[][] = rows.map((r) => {
    const prev = vergleich ? vorjahrLookup.get(r.vergleichKey) : undefined
    const zeile: (string | number)[] = [r.label]
    metriken.forEach((m) => {
      const v = r.wert(m.key)
      zeile.push(v != null ? rund(v) : '')
      if (vergleich) {
        const pv = prev ? prev.wert(m.key) : null
        zeile.push(pv != null ? rund(pv) : '')
        zeile.push(v != null && pv != null ? rund(v - pv) : '')
      }
    })
    if (mitKennzeichen) zeile.push(r.paarung ? CSV_KENNZEICHEN[r.paarung] : '')
    return zeile
  })

  // Aggregat-Zeile (Anzahl + Spalten-Aggregate). Vergleichs-Aggregat nur, wenn jede
  // exportierte Zeile ein Gegenstück hat — sonst bleiben die Zellen leer, wie die
  // Tabelle dort „—" zeigt (s. `vergleich.ts`).
  const agg = aggregiere(rows, metriken)
  const vorjahrAggBasis = vergleich ? vergleichsAggregatBasis(rows, vorjahrRows) : null
  const vorjahrAgg = vorjahrAggBasis ? aggregiere(vorjahrAggBasis, metriken) : null
  // Harte Regel Nr. 6 wie in der Tabelle: ein Aggregat über einen Teil der Zeilen nennt die erste Zelle der Zeile
  // («unvollständig: <Spalte>, …»), ihre Δ-Zelle bleibt leer.
  const unv = unvollstaendigeSpalten(rows, metriken)
  const vorjahrUnv = vorjahrAggBasis ? unvollstaendigeSpalten(vorjahrAggBasis, metriken) : new Set<string>()
  const teilweise = headers.slice(1).filter((_h, i) => {
    const m = metriken[vergleich ? Math.floor(i / 3) : i]
    if (!m) return false
    return vergleich ? (i % 3 === 0 && unv.has(m.key)) || (i % 3 === 1 && vorjahrUnv.has(m.key)) : unv.has(m.key)
  })
  const aggKopf = `${rows.length} ${einheitLabel}`
  const aggZeile: (string | number)[] = [teilweise.length ? `${aggKopf} (${FUSS_UNVOLLSTAENDIG}: ${teilweise.join(', ')})` : aggKopf]
  metriken.forEach((m) => {
    const v = agg[m.key]
    aggZeile.push(v != null ? rund(v) : '')
    if (vergleich) {
      const pv = vorjahrAgg?.[m.key] ?? null
      aggZeile.push(pv != null ? rund(pv) : '')
      aggZeile.push(v != null && pv != null && !unv.has(m.key) && !vorjahrUnv.has(m.key) ? rund(v - pv) : '')
    }
  })
  if (mitKennzeichen) aggZeile.push('')
  out.push(aggZeile)

  exportToCSV(headers, out, dateiname)
}
