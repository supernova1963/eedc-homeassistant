/**
 * Die stündlichen Stände eines Tages als Liniendiagramm — Ansicht «Diagramm» des Blocks «Stände eines Tages»
 * (*Auswertungen → Prognose*; «App: Prognose-Seiten», fünfte Stufe «Abnahme», Go Gernot 12.12.2026). Die Tabelle
 * (`PrognoseStaendeTabelle`) bleibt die Ansicht «Tabelle» desselben Blocks.
 *
 * x = die Stände in der Reihenfolge der Antwort (Vortag, dann der Tag selbst; Trennung am Tageswechsel), y = kWh für den
 * ganzen Tag, eine Linie je gezählter Quelle in ihrer Farbe. Ist der Ertrag gemessen, steht er als waagerechte Linie, darum
 * das Treffer-Band (die zwei Grenzen rechnet das Backend nach der Regel der Kennzahl «Treffer»); die Prognose-Linien sind
 * dann gestrichelt (Regel C). **Der Baustein rechnet nichts** (`staendeDiagrammDaten.ts`); die Achse ist Darstellung
 * (`staendeAchse`). Legenden-Toggle (B7): eine Quelle mit anderer Größenordnung lässt sich ausblenden, die Achse folgt.
 *
 * Keine Marken «Vortag · Morgen · Mittag · Abend» (entschieden Gernot 12.12.2026): die Prognosegüte liest für eedc,
 * Open-Meteo und Solcast die Stände «Vortag», «Mittag» und «Abend» aus der Tageszeile, die keine Uhrzeit trägt. Das
 * Diagramm zeichnet die Mitschrift je Stunde, eine Marke stünde also an einer Stunde, aus der der Wert nicht stammt.
 */
import {
  ResponsiveContainer, ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ReferenceLine,
} from 'recharts'
import { ChartLegende } from '../ui'
import { eedcTooltipProps } from '../ui/eedcTooltip'
import {
  PROGNOSE_QUELLEN_COLORS, PROGNOSE_DASH, KONFIDENZ_BAND_OPACITY, ACHSEN_MARGIN_TOP,
  achsenEinheit, achsenTick, yAchse, xAchse, fmtZahl,
} from '../../lib'
import { useChartTheme } from '../../context/ThemeContext'
import { useLegendenToggle } from '../../hooks'
import type { StaendeAntwort } from '../../api/prognoseKalender'
import { quelleName } from './gueteTexte'
import { STAENDE_LEGENDE_SATZ, TAGESWECHSEL_TEXT, TREFFER_BEREICH_NAME, TREFFER_BEREICH_SATZ, ZEILE_IST, standText } from './kalenderLagenTexte'
import { ACHSEN_TEILE, staendeAchse, staendeDiagrammDaten } from './staendeDiagrammDaten'

const farbe = (q: string): string => (PROGNOSE_QUELLEN_COLORS as Record<string, string>)[q] ?? PROGNOSE_QUELLEN_COLORS.eedc

export function PrognoseStaendeDiagramm({ antwort }: { antwort: StaendeAntwort }) {
  const achsen = useChartTheme()
  const legende = useLegendenToggle(antwort.tag)
  const { punkte, tageswechsel, mitIst, mitBand } = staendeDiagrammDaten(antwort)
  const namen: Record<string, string> = {
    ist: ZEILE_IST, band: TREFFER_BEREICH_NAME,
    ...Object.fromEntries(antwort.quellen.map((q) => [q, quelleName(q)])),
  }
  const standVon = (i: unknown) => {
    const p = punkte[Number(i)]
    return p ? standText(p.stand_tag, p.stunde, antwort.tag) : ''
  }
  return (
    <div className="space-y-2" data-testid="staende-diagramm">
      <div className="h-64 sm:h-80">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={punkte} margin={{ top: ACHSEN_MARGIN_TOP, right: 12, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} opacity={0.3} />
            <XAxis
              dataKey="i" type="category" {...xAchse()} tickFormatter={(i: number) => `${punkte[i]?.stunde ?? ''} Uhr`}
              /* achsen-allow: Stand-Achse (Stunde der Mitschrift) */
            />
            <YAxis {...yAchse(false)} tickFormatter={achsenTick} label={achsenEinheit('kWh')} domain={staendeAchse} tickCount={ACHSEN_TEILE + 1} allowDataOverflow allowDecimals={false} />
            <Tooltip {...eedcTooltipProps({
              cursor: false,
              labelFormatter: standVon,
              nameFormatter: (n) => namen[n] ?? n,
              formatter: (v, name) => {
                if (name === 'band') {
                  const b = v as unknown as [number, number] | null
                  return b ? `${fmtZahl(b[0], 1)}–${fmtZahl(b[1], 1)} kWh` : null
                }
                return typeof v === 'number' ? `${fmtZahl(v, 1)} kWh` : null
              },
            })} />
            <Legend content={<ChartLegende onItemClick={legende.onItemClick} formatter={(v: string) => namen[v] ?? v} />} />
            {tageswechsel !== null && (
              <ReferenceLine
                x={tageswechsel} stroke={achsen.referenz} strokeDasharray="3 3"
                label={{ value: TAGESWECHSEL_TEXT, position: 'top', fontSize: 10, fill: achsen.achse }}
              />
            )}
            {mitBand && (
              <Area dataKey="band" name="band" fill={PROGNOSE_QUELLEN_COLORS.ist} fillOpacity={KONFIDENZ_BAND_OPACITY * 2} stroke="none" isAnimationActive={false} hide={legende.istVersteckt('band')} />
            )}
            {mitIst && (
              <Line dataKey="ist" name="ist" stroke={PROGNOSE_QUELLEN_COLORS.ist} strokeWidth={2} dot={false} activeDot={false} isAnimationActive={false} hide={legende.istVersteckt('ist')} />
            )}
            {antwort.quellen.map((q) => (
              <Line
                key={q} dataKey={q} name={q} stroke={farbe(q)} strokeWidth={2} strokeDasharray={mitIst ? PROGNOSE_DASH : undefined}
                dot={{ r: 2.5, fill: farbe(q), strokeWidth: 0 }} connectNulls={false} isAnimationActive={false} hide={legende.istVersteckt(q)}
              />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="space-y-1 text-[11px] text-gray-500 dark:text-gray-400">
        {mitBand && <p data-testid="staende-treffer-satz">{TREFFER_BEREICH_SATZ}</p>}
        <p>{STAENDE_LEGENDE_SATZ}</p>
      </div>
    </div>
  )
}
