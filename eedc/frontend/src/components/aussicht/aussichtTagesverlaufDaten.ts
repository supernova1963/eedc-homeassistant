/**
 * Die Datenreihe des Tagesverlaufs «Heute» (O-2) — **nur umgelegt, nicht gerechnet:** je Backward-Slot die Felder
 * der Route (`tagesverlauf[]`) und das Stundenprofil jeder weiteren Quelle (`quellen_linien[].stundenprofil`), dazu
 * die Lage der Linie «Jetzt» aus der Uhr der Antwort (`stand`). Diagramm und Tabellen-Ablesung lesen dieselbe Reihe.
 */
import type { HeuteAntwort } from '../../api/aussichten'
import type { ChartTabelleSpalte } from '../ui/ChartDatenTabelle'
import { slotZeitspanne } from '../../lib'
import { BAND_LEGENDE, quelleName } from './aussichtHeuteTexte'

export interface TagesverlaufPunkt {
  slot: number
  zeitspanne: string
  ist: number | null
  erwartung: number | null
  morgen: number | null
  band: [number, number] | null
  band_unten: number | null
  band_oben: number | null
  [quelle: `q_${string}`]: number | null
}

/** Schlüssel einer weiteren Quelle in der Reihe (`q_solcast` …) — kein Zusammenstoß mit den festen Serien. */
export const quellenSchluessel = (q: string): `q_${string}` => `q_${q}`

export function tagesverlaufDaten(antwort: HeuteAntwort): TagesverlaufPunkt[] {
  return antwort.tagesverlauf.map((s) => {
    const punkt: TagesverlaufPunkt = {
      slot: s.slot,
      zeitspanne: slotZeitspanne(s.slot),
      ist: s.ist_kwh,
      erwartung: s.erwartung_kwh,
      morgen: s.morgen_kwh,
      band: s.band_unten_kwh != null && s.band_oben_kwh != null ? [s.band_unten_kwh, s.band_oben_kwh] : null,
      band_unten: s.band_unten_kwh,
      band_oben: s.band_oben_kwh,
    }
    for (const l of antwort.quellen_linien) punkt[quellenSchluessel(l.quelle)] = l.stundenprofil[s.slot] ?? null
    return punkt
  })
}

const WERT_FELDER = ['ist', 'erwartung', 'morgen', 'band_oben'] as const

/**
 * Der sichtbare Ausschnitt der Achse: von der Stunde vor dem ersten bis zur Stunde nach dem letzten Slot, in dem eine
 * Reihe einen Wert über 0 trägt (die Nacht bleibt weg, wie im Stundenprofil der Prognose); ohne einen solchen Slot
 * der ganze Tag. Liegt die Uhr der Antwort (`jetzt`) außerhalb, reicht der Ausschnitt bis zu ihr, damit die Linie
 * «Jetzt» sichtbar bleibt. Nur Achsen-Geometrie — keine Zahl der Anzeige entsteht daraus; die Tabellen-Ablesung
 * zeigt alle 24 Stunden.
 */
export function sichtbarerBereich(daten: TagesverlaufPunkt[], jetzt: number | null = null): [number, number] {
  const traegt = (d: TagesverlaufPunkt) =>
    WERT_FELDER.some((f) => (d[f] ?? 0) > 0)
    || Object.keys(d).some((key) => key.startsWith('q_') && ((d[key as `q_${string}`] ?? 0) > 0))
  const mit = daten.filter(traegt).map((d) => d.slot)
  if (mit.length === 0) return [0, 24]
  const von = Math.max(0, Math.min(...mit) - 1)
  const bis = Math.min(24, Math.max(...mit) + 1)
  if (jetzt == null) return [von, bis]
  return [Math.min(von, Math.floor(jetzt)), Math.max(bis, Math.ceil(jetzt))]
}

/** Lage der Linie «Jetzt» auf der Stunden-Achse aus der Uhr der Antwort («2026-12-11T13:20» → 13 Uhr 20). */
export function jetztPosition(stand: string | null | undefined): number | null {
  const m = stand?.match(/T(\d\d):(\d\d)/)
  if (!m) return null
  const stunde = Number(m[1])
  const minute = Number(m[2])
  return stunde + minute / 60
}

/** Die Spalten der Tabellen-Ablesung — dieselben Serien wie das Diagramm. Keine Summenzeile: die Summe der Stunden
 *  wäre keine Zahl, die der Kopf nennt (eine gebündelte Stunde ist leer, das Band je Stunde ist gekappt). */
export function tagesverlaufSpalten(antwort: HeuteAntwort): ChartTabelleSpalte[] {
  const k = antwort.kopf
  const spalten: ChartTabelleSpalte[] = [
    { key: 'ist', label: 'Ist (gemessen)', einheit: 'kWh', nachkomma: 2, summierbar: false },
    { key: 'erwartung', label: `Erwartung (${quelleName(k?.quelle)})`, einheit: 'kWh', nachkomma: 2, summierbar: false },
    {
      key: 'morgen', label: `Prognose am Morgen${k?.morgen_stand_stunde != null ? ` (${k.morgen_stand_stunde} Uhr)` : ''}`,
      einheit: 'kWh', nachkomma: 2, summierbar: false,
    },
  ]
  if (antwort.tagesverlauf.some((s) => s.band_unten_kwh != null)) {
    spalten.push(
      { key: 'band_unten', label: `${BAND_LEGENDE} unten`, einheit: 'kWh', nachkomma: 2, summierbar: false },
      { key: 'band_oben', label: `${BAND_LEGENDE} oben`, einheit: 'kWh', nachkomma: 2, summierbar: false },
    )
  }
  for (const l of antwort.quellen_linien) {
    spalten.push({
      key: quellenSchluessel(l.quelle), label: `${quelleName(l.quelle)} (Stand ${l.stand_stunde} Uhr)`, einheit: 'kWh',
      nachkomma: 2, summierbar: false,
    })
  }
  return spalten
}
