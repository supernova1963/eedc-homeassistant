/**
 * VerteilungsBalken — SoT für 2..n-Wege-Aufteilungen (PV EV/Einspeisung, WP
 * Heizung/Warmwasser, Lade-Mix, BKW): Label · proportionaler Balken · Wert + %.
 *
 * Ersetzt den früheren Aufteilungs-Donut (B7-Revision 2026-06-19) UND die
 * Inline-Balken der PV-Verteilung — EINE Bildsprache für alle Aufteilungen
 * (konsistenter + vollständiger als ein Donut: Werte inline statt Legende/Hover).
 *
 * Farben als Tailwind-bg-Klassen (Inline-Hex verboten); der Aufrufer gibt die
 * Rollenfarbe je Segment. Prozent = Anteil an der Segment-Summe; rendert nichts,
 * wenn die Summe 0 ist. Ein Segment ohne Wert (`null`/`undefined`) steht mit «—»
 * — nie als «0 kWh»; eine gemessene 0 bleibt 0. Fehlt einem Segment der Wert, ist
 * die Summe unvollständig: alle Segmente zeigen beim Anteil «—» und keinen
 * Balken, die Kilowattstunden der übrigen bleiben — kein Anteil aus einer
 * Teilsumme, weder als Zahl noch als Balkenbreite (Harte Regel «Zähler und
 * HA-Parität» Nr. 2 c und Nr. 6).
 *
 * Optionales `herkunft` kennzeichnet Aufteilungen, deren Werte gerechnet statt
 * gemessen sind (PV je Modul nach kWp) — über die geteilte {@link HerkunftZeile},
 * siehe {@link WertHerkunft}.
 */
import { fmtCalc } from '../ui'
import { HerkunftZeile } from './HerkunftZeile'
import type { WertHerkunft } from './types'

export interface VerteilungSegment {
  label: string
  wert: number | null | undefined
  /** Tailwind-bg-Klasse, z. B. 'bg-purple-500' (Rollenfarbe, keine Inline-Hex). */
  farbe: string
}

export function VerteilungsBalken({
  segmente,
  einheit = 'kWh',
  titel,
  herkunft,
}: {
  segmente: VerteilungSegment[]
  einheit?: string
  titel?: string
  /** Kennzeichnet gerechnete (nicht gemessene) Werte — Badge + Erklärsatz. */
  herkunft?: WertHerkunft
}) {
  const werte = segmente.map((s) => (s.wert == null ? null : Math.max(0, s.wert)))
  const total = werte.reduce<number>((a, b) => a + (b ?? 0), 0)
  if (total <= 0) return null
  const vollstaendig = werte.every((w) => w != null)
  return (
    <div>
      <HerkunftZeile titel={titel} herkunft={herkunft} className="mb-2" />
      {/* S2: feste Label- UND Wert-Spalte (`w-20`/`w-28`) → die Grau-Tracks sind
          dazwischen IMMER gleich lang (100 %-Baseline), unabhängig von der Länge
          des Werttextes. Klare Kanten (`rounded-sm` statt Pille) = sachlicher. */}
      <div className="space-y-2.5">
        {segmente.map((s, i) => {
          const w = werte[i]
          const pct = w == null || !vollstaendig ? null : Math.round((w / total) * 100)
          return (
            <div key={s.label} className="flex items-center gap-3 text-xs">
              {/* D12-10: Label-Spalte w-20→w-28 — Labels wie „Direktverbrauch"/
                  „Eigenverbrauchs-Ersparnis" drängten sonst an den Balken (fehlender
                  Abstand). Feste Breite bleibt (S2: gleich lange Tracks). */}
              <span className="w-28 text-gray-600 dark:text-gray-400 shrink-0">{s.label}</span>
              <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-sm h-2 min-w-[2rem]">
                <div className={`h-2 rounded-sm ${s.farbe}`} style={{ width: `${pct ?? 0}%` }} />
              </div>
              <span className="w-28 text-right text-gray-700 dark:text-gray-300 font-medium tabular-nums whitespace-nowrap shrink-0">
                {w == null ? '—' : `${fmtCalc(w, 0)} ${einheit} · ${pct == null ? '—' : `${pct} %`}`}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
