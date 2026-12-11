/**
 * AussichtTagesverlauf — Diagramm des Tages im Horizont «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4,
 * O-2).
 *
 * Zeigt für heute das Gemessene (Fläche «Ist»), die Erwartung für den Rest (nach der Messgrenze), die Prognose vom
 * Morgen (Stand «Morgen» der Quelle der Seite) und die Spanne je Stunde (nur eedc, K3-5); die übrigen an dieser Anlage
 * gezählten Quellen sind über die Legende zuschaltbar (anfangs aus). **Jeder Punkt ist ein Feld der Route**
 * (`tagesverlauf[]`, `quellen_linien[]`, `stand`); der Baustein rechnet nichts — eine leere Stunde (nach der
 * Messgrenze, gebündelte Stunde einer Zählerlücke, Tag der älteren Tagesart) bleibt leer.
 *
 * Die Zahlen hinter dem Diagramm liest die Sicht im Fokus-Overlay ab (`tagesverlaufSpalten`, `ChartDatenTabelle`, Schalter
 * «Diagramm ⇄ Tabelle»). Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in eine `<Parkbar>`.
 */
import {
  ResponsiveContainer, ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ReferenceLine,
} from 'recharts'
import { ChartLegende } from '../ui'
import { eedcTooltipProps } from '../ui/eedcTooltip'
import {
  PROGNOSE_QUELLEN_COLORS, PROGNOSE_DASH, HILFSLINIE_DASH, KONFIDENZ_BAND_OPACITY, ACHSEN_MARGIN_TOP,
  achsenEinheit, achsenTick, yAchse, xAchse, fmtZahl, slotZeitspanne,
} from '../../lib'
import { useChartTheme } from '../../context/ThemeContext'
import { useLegendenToggle } from '../../hooks'
import type { HeuteAntwort } from '../../api/aussichten'
import { BAND_LEGENDE, OHNE_PV_STUNDEN_SATZ, nichtGezaehltSatz, quelleName, spanneErklaerung } from './aussichtHeuteTexte'
import { tagesverlaufDaten, sichtbarerBereich, jetztPosition, quellenSchluessel } from './aussichtTagesverlaufDaten'

const farbe = (q: string | null | undefined): string =>
  (q && (PROGNOSE_QUELLEN_COLORS as Record<string, string>)[q]) || PROGNOSE_QUELLEN_COLORS.eedc

export function AussichtTagesverlauf({ antwort }: { antwort: HeuteAntwort }) {
  const achsen = useChartTheme()
  const legende = useLegendenToggle()
  const k = antwort.kopf
  const quelle = k?.quelle ?? null
  const daten = tagesverlaufDaten(antwort)
  const jetzt = jetztPosition(antwort.stand)
  const [von, bis] = sichtbarerBereich(daten, jetzt)
  // Das Diagramm zeigt nur den Ausschnitt (Recharts dehnt eine feste Achse sonst auf alle Daten); die Tabelle zeigt alle Stunden.
  const imBild = daten.filter((d) => d.slot >= von && d.slot <= bis)
  const hatBand = daten.some((d) => d.band != null)
  const morgenName = `Prognose am Morgen${k?.morgen_stand_stunde != null ? ` (${k.morgen_stand_stunde} Uhr)` : ''}`
  // Die weiteren Quellen sind zuschaltbar: anfangs aus, ein Klick auf die Legende holt sie dazu.
  const aus = (key: string) => !legende.istVersteckt(key)
  const namen: Record<string, string> = {
    ist: 'Ist (gemessen)',
    erwartung: `Erwartung (${quelleName(quelle)})`,
    morgen: morgenName,
    band: BAND_LEGENDE,
    ...Object.fromEntries(antwort.quellen_linien.map((l) => [quellenSchluessel(l.quelle), `${quelleName(l.quelle)} (Stand ${l.stand_stunde} Uhr)`])),
  }
  // Regel F-21: ein Satz je Grund (Stufen-Blatt C4, Gesetzt 5), in der Reihenfolge der Antwort.
  const gruende = [...new Set(antwort.quellen_nicht_gezaehlt.map((q) => q.grund))]
  const nichtGezaehlt = gruende.map((g) => [g, antwort.quellen_nicht_gezaehlt.filter((q) => q.grund === g).map((q) => q.quelle)] as const)
  const ticks = Array.from({ length: 25 }, (_, h) => h).filter((h) => h >= von && h <= bis && h % 2 === 0)

  return (
    <div className="space-y-2">
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={imBild} margin={{ top: ACHSEN_MARGIN_TOP, right: 20, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} opacity={0.3} />
            <XAxis
              dataKey="slot" type="number" domain={[von, bis]} ticks={ticks} allowDecimals={false}
              {...xAchse()} tickFormatter={(h: number) => `${h}:00`} /* achsen-allow: Uhrzeit-Achse (Stunde des Tages) */
            />
            <YAxis {...yAchse(false)} tickFormatter={achsenTick} label={achsenEinheit('kWh')} />
            <Tooltip {...eedcTooltipProps({
              cursor: false,
              labelFormatter: (s) => slotZeitspanne(Number(s)),
              nameFormatter: (n) => namen[n] ?? n,
              formatter: (v, name) => {
                if (name === 'band') {
                  const b = v as unknown as [number, number] | null
                  return b ? `${fmtZahl(b[0], 2)}–${fmtZahl(b[1], 2)} kWh` : null
                }
                return typeof v === 'number' ? `${fmtZahl(v, 2)} kWh` : null
              },
            })} />
            <Legend content={<ChartLegende onItemClick={legende.onItemClick} formatter={(v: string) => namen[v] ?? v} />} />
            {jetzt != null && jetzt >= von && jetzt <= bis && (
              <ReferenceLine x={jetzt} stroke={achsen.referenz} strokeDasharray="3 3" label={{ value: 'Jetzt', position: 'top', fontSize: 10, fill: achsen.achse }} />
            )}
            {hatBand && (
              <Area dataKey="band" name="band" fill={farbe(quelle)} fillOpacity={KONFIDENZ_BAND_OPACITY} stroke="none" connectNulls={false} isAnimationActive={false} hide={legende.istVersteckt('band')} />
            )}
            <Area dataKey="ist" name="ist" stroke={PROGNOSE_QUELLEN_COLORS.ist} fill={PROGNOSE_QUELLEN_COLORS.ist} fillOpacity={0.3} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} hide={legende.istVersteckt('ist')} />
            <Line dataKey="morgen" name="morgen" stroke={achsen.referenz} strokeWidth={1.5} strokeDasharray={HILFSLINIE_DASH} dot={false} connectNulls={false} isAnimationActive={false} hide={legende.istVersteckt('morgen')} />
            <Line dataKey="erwartung" name="erwartung" stroke={farbe(quelle)} strokeWidth={2} strokeDasharray={PROGNOSE_DASH} dot={false} connectNulls={false} isAnimationActive={false} hide={legende.istVersteckt('erwartung')} />
            {antwort.quellen_linien.map((l) => {
              const key = quellenSchluessel(l.quelle)
              return <Line key={key} dataKey={key} name={key} stroke={farbe(l.quelle)} strokeWidth={1.5} strokeDasharray={PROGNOSE_DASH} dot={false} connectNulls={false} isAnimationActive={false} hide={aus(key)} />
            })}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="space-y-1 text-[11px] text-gray-500 dark:text-gray-400">
        {antwort.ohne_pv_stunden && <p data-testid="verlauf-ohne-pv-stunden">{OHNE_PV_STUNDEN_SATZ}</p>}
        {hatBand && k?.spanne_heute && <p>{spanneErklaerung(k.spanne_heute, k.spanne_bezug, 'heute')}</p>}
        {antwort.quellen_linien.length > 0 && <p>Weitere Quellen: ein Klick auf ihren Namen in der Legende blendet sie ein.</p>}
        {nichtGezaehlt.map(([grund, qs]) => <p key={grund}>{nichtGezaehltSatz(grund, qs)}</p>)}
      </div>
    </div>
  )
}
