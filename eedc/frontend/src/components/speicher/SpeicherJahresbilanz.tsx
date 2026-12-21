/**
 * SpeicherJahresbilanz — Block ⑤ „Vergleich" des Speicher-Typs (IA-v4-Hub).
 *
 * Pro Jahr ZWEI gestapelte Säulen nebeneinander als echte Energiebilanz:
 *   Säule 1 „Ladung" = PV-Ladung + Netz-Ladung (Arbitrage, wenn vorhanden)
 *   Säule 2 „Entladung" = Entladung + Verlust
 * Beide Säulen sind gleich hoch (Ladung = Entladung + Verlust) → der Vergleich
 * zeigt Herkunft ⟷ Verwendung + Speicherverlust je Jahr. %-Anteile am
 * Jahres-Ladungsvolumen im Tooltip (und in der aufklappbaren Tabelle).
 */
import { useEffect } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { CHART_COLORS, COLORS, VERLUST_FARBE, xAchse, achsenEinheit, achsenTick, ACHSEN_MARGIN_TOP, fmtZahl } from '../../lib'
import { ChartLegende, eedcTooltipProps, Table, TableHead, TableBody } from '../ui'
import BefundVerweis from '../ui/BefundVerweis'
import { useLegendenToggle } from '../../hooks'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { Parkbar } from '../park'
import type { SpeicherJahresWert } from '../../api/investitionen'
import type { BefundVerweis as BefundVerweisDaten } from '../../api/energie_profil'
import { mitAnzahl } from '../../lib/plural'

const KEINE_IDS: string[] = []
const BILANZ_IDS = ['info:speicher-bilanz', 'chart:speicher-jahresbilanz', 'tabelle:speicher-jahre']

interface JahrBilanz {
  jahr: number
  /** `null`: kein Monat des Jahres trägt eine Ladung */
  pvLadung: number | null
  netzLadung: number
  /** `null`: kein Monat des Jahres trägt eine Entladung — «—», kein Balken (dann auch kein Verlust) */
  entladung: number | null
  /** `null` auch, wenn ein Monat des Jahres keine Ladung oder keine Entladung trägt */
  verlust: number | null
  ladungGesamt: number | null
  /** Symbol «siehe Daten-Checker» am Jahr: einem Monat fehlt Ladung oder Entladung, ein Befund nennt ihn
   *  (Harte Regel Nr. 6, die Summen zählen die vorhandenen Werte); leer ohne Befund */
  verweise: BefundVerweisDaten[]
}

const SERIEN = [
  { key: 'pvLadung', name: 'PV-Ladung', stapel: 'lad', farbe: CHART_COLORS.speicherLadung },
  { key: 'netzLadung', name: 'Netz-Ladung', stapel: 'lad', farbe: COLORS.grid },
  { key: 'entladung', name: 'Entladung', stapel: 'ent', farbe: CHART_COLORS.speicherEntladung },
  { key: 'verlust', name: 'Verlust', stapel: 'ent', farbe: VERLUST_FARBE },
] as const

/** Jahresbilanz aus der Antwort (`jahresbilanz`, Päckchen BB) — nur umbenannt, nicht gerechnet.
 *
 * Σ je Jahr und Verlust (Ladung − Entladung, nie < 0) faltet das Backend aus der bewerteten Monatsreihe
 * (`dashboard_speicher._jahresbilanz`, Layer `speicher_bilanz`); bis Päckchen BB stand die Faltung hier.
 * N-642 gilt dort weiter: die Netzladung kommt aus `monatsreihe[].netzladung_kwh` (Lesetür
 * `get_speicher_netzladung_kwh`), nicht aus dem Legacy-Schlüssel `speicher_ladung_netz_kwh`. */
export function prepSpeicherJahresbilanz(jahresbilanz: SpeicherJahresWert[]): JahrBilanz[] {
  return jahresbilanz.map((j) => ({
    jahr: j.jahr,
    pvLadung: j.pv_ladung_kwh,
    netzLadung: j.netzladung_kwh,
    entladung: j.entladung_kwh,
    verlust: j.verlust_kwh,
    ladungGesamt: j.ladung_gesamt_kwh,
    verweise: j.verweise ?? [],
  }))
}

const fmt = (v: number | null) => (v === null ? '—' : Math.round(v).toLocaleString('de-DE'))
const pct = (v: number | null, ganz: number | null) => (v !== null && ganz !== null && ganz > 0 ? `${fmtZahl((v / ganz) * 100, 0)} %` : '—')

export function SpeicherJahresbilanz({ jahresbilanz, embed = false, melde }: { jahresbilanz: SpeicherJahresWert[]; embed?: boolean; melde?: (ids: string[]) => void }) {
  const daten = prepSpeicherJahresbilanz(jahresbilanz)
  const legende = useLegendenToggle()
  const leer = daten.length === 0
  // v4-Hub-Auto-Hide: 3 feste Anzeigen (Hinweis · Chart · Tabelle); leer → nichts melden.
  useEffect(() => { melde?.(leer ? KEINE_IDS : BILANZ_IDS) }, [melde, leer])
  if (leer) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Keine Jahresdaten erfasst.</p>
  }
  const hatNetz = daten.some((d) => d.netzLadung > 0)
  const serien = SERIEN.filter((s) => s.key !== 'netzLadung' || hatNetz)

  return (
    <div className={embed ? 'space-y-4' : 'space-y-6'}>
      <Parkbar id="info:speicher-bilanz" titel="Bilanz-Erklärung">
      <p className="text-sm text-gray-500 dark:text-gray-400">
        Je Jahr links die <span className="font-medium">Ladung</span> nach Herkunft, rechts
        <span className="font-medium"> Entladung + Verlust</span> — beide Säulen gleich hoch (Ladung = Entladung + Verlust).
      </p>
      </Parkbar>
      <Parkbar id="chart:speicher-jahresbilanz" titel="Jahres-Energiebilanz">
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={daten} margin={{ top: ACHSEN_MARGIN_TOP, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200 dark:stroke-gray-700" />
            <XAxis dataKey="jahr" {...xAchse()} /* achsen-allow: Zeit-/Kategorie-Achse (Jahr) */ />
            <YAxis tick={{ fontSize: 10 }} width={56} tickFormatter={achsenTick} label={achsenEinheit('kWh')} />
            <Tooltip {...eedcTooltipProps({ unit: ' kWh', decimals: 0, percentOf: 'ladungGesamt' })} />
            <Legend wrapperStyle={{ fontSize: 11 }} content={<ChartLegende onItemClick={legende.onItemClick} />} />
            {serien.map((s) => (
              <Bar key={s.key} dataKey={s.key} name={s.name} stackId={s.stapel} fill={s.farbe} hide={legende.istVersteckt(s.key)} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      </Parkbar>

      <Parkbar id="tabelle:speicher-jahre" titel="Jahres-Tabelle">
      <details className="border-t border-gray-100 dark:border-gray-800 pt-3">
        <summary className="cursor-pointer text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white">
          Werte anzeigen ({mitAnzahl(daten.length, 'Jahr', 'Jahre')})
        </summary>
        <Table aussenClassName="mt-3">
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400">
              {/* B2/C3 (#237): Einheit im Header — Zellen tragen nur Zahl + %-Anteil
                  (Anteil am Jahres-Ladungsvolumen, eigene Einheit → bleibt in der Zelle). */}
              <th className={`${KOPF_ZELLE} text-left`}>Jahr</th>
              <th className={`${KOPF_ZELLE} text-right`}>PV-Ladung (kWh)</th>
              {hatNetz && <th className={`${KOPF_ZELLE} text-right`}>Netz-Ladung (kWh)</th>}
              <th className={`${KOPF_ZELLE} text-right`}>Entladung (kWh)</th>
              <th className={`${KOPF_ZELLE} text-right`}>Verlust (kWh)</th>
            </tr>
          </TableHead>
          <TableBody>
            {[...daten].reverse().map((d) => (
              <tr key={d.jahr} className="border-b border-gray-100 dark:border-gray-800">
                <td className={`${ZELLE} text-gray-700 dark:text-gray-300`}>
                  <span className="inline-flex items-center">
                    {d.jahr}
                    {d.verweise.length > 0 && <BefundVerweis verweise={d.verweise} />}
                  </span>
                </td>
                <td className={`${ZELLE} text-right tabular-nums text-gray-900 dark:text-white`}>{fmt(d.pvLadung)} <span className="text-gray-400 dark:text-gray-500">({pct(d.pvLadung, d.ladungGesamt)})</span></td>
                {hatNetz && <td className={`${ZELLE} text-right tabular-nums text-gray-900 dark:text-white`}>{fmt(d.netzLadung)} <span className="text-gray-400 dark:text-gray-500">({pct(d.netzLadung, d.ladungGesamt)})</span></td>}
                <td className={`${ZELLE} text-right tabular-nums text-gray-900 dark:text-white`}>{fmt(d.entladung)} <span className="text-gray-400 dark:text-gray-500">({pct(d.entladung, d.ladungGesamt)})</span></td>
                <td className={`${ZELLE} text-right tabular-nums text-gray-900 dark:text-white`}>{fmt(d.verlust)} <span className="text-gray-400 dark:text-gray-500">({pct(d.verlust, d.ladungGesamt)})</span></td>
              </tr>
            ))}
          </TableBody>
        </Table>
      </details>
      </Parkbar>
    </div>
  )
}
