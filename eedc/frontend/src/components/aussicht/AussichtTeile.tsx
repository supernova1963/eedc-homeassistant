/**
 * Aussicht-Präsentationsteile (IA-V4 A.4) — die Vorwärts-Charts/Tabellen/Streifen
 * des Cockpit/Aussicht-Musters, aus den IST-Aussichten-Tabs gezogen, damit
 * Cockpit/Aussicht (v4) und — beim Flip — die Donor-Sichten EINE Code-Wahrheit
 * teilen (Konvergenz-Leitprinzip). Reine Darstellung, kein Daten-Laden, keine
 * Card-Hülle (die `BlockShell`-Sektion rahmt). Farben ausschließlich aus
 * `lib/colors.ts` (kein Inline-Hex, Regel 0a).
 */
import {
  Sun, Cloud, CloudSun, CloudRain, CloudSnow, CloudLightning, Thermometer,
  TrendingDown, TrendingUp, Minus, ArrowRight,
} from 'lucide-react'
import {
  ResponsiveContainer, ComposedChart, Bar, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts'
import ChartTooltip from '../ui/ChartTooltip'
import { SimpleTooltip } from '../ui/FormelTooltip'
import ScrollSchatten from '../ui/ScrollSchatten'
import { Table, TableHead, TableBody, TableFoot } from '../ui/Table'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { Parkbar } from '../park'
import { fmtCalc, ChartLegende } from '../ui'
import { ARBEITSZAHL_TITEL, CHART_COLORS, SOLAR_INTENSITAET, SOLL_IST_COLORS, CHART_HOVER_CURSOR, HILFSLINIE_DASH, KONFIDENZ_BAND_OPACITY, STATUS_ICONS, DATENROLLE, TREND_TEXT_CLASS, AMPEL_TEXT_CLASS, achsenEinheit, achsenTick, yAchse, ACHSEN_MARGIN_TOP, fmtZahl, pvErtragKwh, pvVormittagKwh, pvNachmittagKwh } from '../../lib'
import { useChartTheme } from '../../context/ThemeContext'
import { useLegendenToggle } from '../../hooks'
import type { SolarPrognoseTag } from '../../api/wetter'
import type { FinanzPrognose, LangfristPrognose, TrendAnalyseResponse } from '../../api/aussichten'
import type { WaermepumpeDashboardResponse } from '../../api/investitionen'
import { mitAnzahl } from '../../lib/plural'

// ─── Helfer ──────────────────────────────────────────────────────────────────

export function WetterIcon({ symbol, className = 'h-6 w-6' }: { symbol: string; className?: string }) {
  switch (symbol) {
    case 'sunny': return <Sun className={`${className} text-yellow-500`} />
    case 'mostly_sunny': return <CloudSun className={`${className} text-yellow-400`} />
    case 'partly_cloudy': return <CloudSun className={`${className} text-yellow-300`} />
    case 'cloudy': return <Cloud className={`${className} text-gray-500 dark:text-gray-400`} />
    case 'rainy': case 'drizzle': case 'showers': return <CloudRain className={`${className} text-blue-500`} />
    case 'snowy': case 'snow_showers': return <CloudSnow className={`${className} text-blue-300`} />
    case 'thunderstorm': return <CloudLightning className={`${className} text-purple-500`} />
    case 'foggy': return <Cloud className={`${className} text-gray-300`} />
    default: return <Sun className={`${className} text-yellow-400`} />
  }
}

function formatDatum(datum: string): string {
  return new Date(datum).toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' })
}

// ─── Kurzfristig: Tages-Prognose (Verlauf-Hauptblock) ─────────────────────────
// Merge aus „Prognose-Verlauf" (Tagesbalken) + „Wetter & PV je Tag" (Gernot
// 2026-06-23): EIN spaltengleicher Block — je Tag eine Spalte mit kWh-Wert,
// VM/NM-Balken, Wettersymbol, Temperatur, Datum, exakt untereinander ausgerichtet
// (ein CSS-Grid statt Chart+Streifen, damit die Spalten garantiert fluchten).
// R12-4 Redesign (Gernot 2026-06-29): Wetter-Symbol + Temperatur wieder OBERHALB
// der Säule und GRÖSSER (an Spaltenbreite skaliert via w-Anteil), Chart deutlich
// HÖHER; mobil (< lg) Wechsel Säulen → horizontale Balken (löst die Schmal-Enge).

const BALKEN_PX = 170 // Höhe der vertikalen Balken-Spur (Desktop) — R12-4: deutlich höher (war 110)
const BALKEN_LABEL_PX = 22 // R20-3a: Kopfraum in der Spur für den kWh-Wert direkt über dem Balken

// R13-4a (Rainer #77): die grüne „heute"-Umrandung (1. Spalte) ersatzlos entfernt
// (überstimmt D12-3). „Heute" ist ohnehin die erste Spalte/Zeile.

// `quelleLabel`: welche Zahl der Balken zeigt (eedc-korrigiert oder OpenMeteo
// roh). Steht in der Fuß-Legende direkt bei der Einheit — wo der Fallback
// greift, darf nicht „eedc" darüberstehen (Rainer-Nachtrag 2026-07-25).
export function TagesPrognose({ tage, quelleLabel }: { tage: SolarPrognoseTag[]; quelleLabel?: string }) {
  const maxKwh = Math.max(...tage.map(pvErtragKwh), 0.1)
  const hasVmNm = tage.some((t) => pvVormittagKwh(t) != null)
  return (
    <div className="space-y-2">
      {/* ── Desktop (≥ lg): vertikale Säulen ── */}
      <ScrollSchatten achse="horizontal" aussenClassName="hidden lg:block" className="p-0.5" fadeFrom="from-white dark:from-gray-800">
        <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${tage.length}, minmax(52px, 1fr))` }}>
          {tage.map((tag) => {
            // R20-3a: Balken skaliert auf die Spur MINUS Label-Kopfraum, damit der
            // kWh-Wert immer direkt ÜBER dem Balken sitzt (auch beim höchsten Tag).
            const kwh = pvErtragKwh(tag)
            const totalPx = (kwh / maxKwh) * (BALKEN_PX - BALKEN_LABEL_PX)
            const vm = pvVormittagKwh(tag) ?? 0
            const nm = pvNachmittagKwh(tag) ?? 0
            const summe = vm + nm
            const vmPx = summe > 0 ? totalPx * (vm / summe) : 0
            const nmPx = summe > 0 ? totalPx * (nm / summe) : 0
            return (
              <div
                key={tag.datum}
                className="flex flex-col items-center gap-1 rounded-md px-0.5 pt-1.5 pb-1"
              >
                {/* Wetter-Symbol GRÖSSER + an die Spaltenbreite gekoppelt (w-3/5 der
                    1fr-Spalte, gedeckelt) — wächst mit, ohne die Spalte zu sprengen. */}
                <div className="w-3/5 max-w-[44px]"><WetterIcon symbol={tag.wetter_symbol} className="w-full h-auto" /></div>
                <span className="flex items-center gap-0.5 text-sm font-medium text-gray-600 dark:text-gray-300 tabular-nums">
                  <Thermometer className="h-3.5 w-3.5" />{tag.temperatur_max_c != null ? `${fmtZahl(tag.temperatur_max_c, 0)}°` : '—'}
                </span>
                {/* R20-3a (Rainer): kWh-Wert sitzt jetzt DIREKT über dem Balken (in der
                    Spur, justify-end) statt frei zwischen Temperatur und Balken — klare
                    Zuordnung; Einheit steht in der Fuß-Legende „Balkenlänge = … (kWh)". */}
                <div className="flex flex-col justify-end items-center w-full" style={{ height: BALKEN_PX }}>
                  <span className="text-sm font-semibold text-gray-900 dark:text-white tabular-nums leading-none mb-0.5">{fmtCalc(kwh, 0)}</span>
                  {hasVmNm && summe > 0 ? (
                    <>
                      <div className="w-1/2 rounded-t" style={{ height: nmPx, backgroundColor: SOLAR_INTENSITAET[1] }} title={`Nachmittag ${fmtCalc(nm, 1)} kWh`} />
                      <div className="w-1/2" style={{ height: vmPx, backgroundColor: SOLAR_INTENSITAET[2] }} title={`Vormittag ${fmtCalc(vm, 1)} kWh`} />
                    </>
                  ) : (
                    <div className="w-1/2 rounded-t" style={{ height: totalPx, backgroundColor: CHART_COLORS.erzeugung }} title={`${fmtCalc(kwh, 1)} kWh`} />
                  )}
                </div>
                {/* R13-4j: Datums-Zeile fetter/abgesetzter (Rainer #77) */}
                <span className="text-[11px] font-medium text-gray-600 dark:text-gray-300 text-center leading-tight">{formatDatum(tag.datum)}</span>
              </div>
            )
          })}
        </div>
      </ScrollSchatten>

      {/* ── Mobil (< lg): horizontale Balken (Gernot R12-4) ── */}
      <div className="lg:hidden space-y-1 p-0.5">
        {tage.map((tag) => {
          const kwh = pvErtragKwh(tag)
          const totalPct = (kwh / maxKwh) * 100
          const vm = pvVormittagKwh(tag) ?? 0
          const nm = pvNachmittagKwh(tag) ?? 0
          const summe = vm + nm
          const vmPct = summe > 0 ? totalPct * (vm / summe) : 0
          const nmPct = summe > 0 ? totalPct * (nm / summe) : 0
          return (
            <div key={tag.datum} className="flex items-center gap-2 rounded-md px-1 py-1">
              {/* Wetter + Temperatur links neben dem Balken, GRÖSSER */}
              <WetterIcon symbol={tag.wetter_symbol} className="h-8 w-8 shrink-0" />
              <div className="w-24 shrink-0 leading-tight">
                <div className="text-xs font-medium text-gray-700 dark:text-gray-200">{formatDatum(tag.datum)}</div>
                <div className="flex items-center gap-0.5 text-[11px] text-gray-500 dark:text-gray-400 tabular-nums">
                  <Thermometer className="h-3 w-3" />{tag.temperatur_max_c != null ? `${fmtZahl(tag.temperatur_max_c, 0)}°` : '—'}
                </div>
              </div>
              {/* Horizontaler Balken (Balkenlänge = PV-Ertrag), wächst nach rechts */}
              <div className="flex-1 min-w-0 h-6 flex items-center">
                <div className="flex h-6 rounded-sm overflow-hidden" style={{ width: `${Math.max(totalPct, 1.5)}%` }}>
                  {hasVmNm && summe > 0 ? (
                    <>
                      <div className="h-full" style={{ width: `${(vmPct / Math.max(totalPct, 0.01)) * 100}%`, backgroundColor: SOLAR_INTENSITAET[2] }} title={`Vormittag ${fmtCalc(vm, 1)} kWh`} />
                      <div className="h-full" style={{ width: `${(nmPct / Math.max(totalPct, 0.01)) * 100}%`, backgroundColor: SOLAR_INTENSITAET[1] }} title={`Nachmittag ${fmtCalc(nm, 1)} kWh`} />
                    </>
                  ) : (
                    <div className="h-full w-full" style={{ backgroundColor: CHART_COLORS.erzeugung }} title={`${fmtCalc(kwh, 1)} kWh`} />
                  )}
                </div>
              </div>
              <span className="w-14 shrink-0 text-right text-sm font-semibold text-gray-900 dark:text-white tabular-nums">{fmtCalc(kwh, 0)}</span>
            </div>
          )
        })}
      </div>

      {/* R20-3a: Einheit-Hinweis IMMER sichtbar (nicht nur im VM/NM-Fall), damit der
          kWh-Wert am Balken eindeutig zugeordnet ist. VM/NM-Chips nur bei Teilung. */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-gray-400 dark:text-gray-500">
        {hasVmNm && (
          <>
            <span className="flex items-center gap-1"><span className="inline-block h-2 w-2 rounded" style={{ backgroundColor: SOLAR_INTENSITAET[2] }} /> Vormittag</span>
            <span className="flex items-center gap-1"><span className="inline-block h-2 w-2 rounded" style={{ backgroundColor: SOLAR_INTENSITAET[1] }} /> Nachmittag</span>
          </>
        )}
        <span>Balkenlänge = PV-Ertrag (kWh)</span>
        {quelleLabel && <span>Quelle: {quelleLabel}</span>}
      </div>
    </div>
  )
}

// ─── Kurzfristig: Detail-Tabelle (numerischer Zwilling der Tages-Prognose) ─────

// Quellen-Kürzel der Prognose-Kaskade (IST KurzfristTab).
const QUELLEN_KUERZEL: Record<string, { label: string; color: string }> = {
  icon_seamless:       { label: 'ICON-SL', color: 'text-cyan-400' },
  meteoswiss_seamless: { label: 'MS-SL', color: 'text-blue-400' },
  ecmwf_seamless:      { label: 'ECMWF-SL', color: 'text-purple-400' },
  meteoswiss_icon_ch2: { label: 'MeteoSwiss', color: 'text-blue-400' },
  icon_d2:             { label: 'ICON-D2', color: 'text-cyan-400' },
  icon_eu:             { label: 'ICON-EU', color: 'text-green-400' },
  ecmwf_ifs04:         { label: 'ECMWF', color: 'text-purple-400' },
  best_match:          { label: 'Best Match', color: 'text-gray-400 dark:text-gray-500' },
}

/** 14-Tage-Detail-Tabelle (Datum · Wetter · PV · VM/NM · GTI · Bewölkung · Temp ·
 *  Niederschlag · Quelle) — IST KurzfristTab „Details", read-only Werte-Embed. */
export function KurzfristDetails({ tage }: { tage: SolarPrognoseTag[] }) {
  const hasVmNm = tage.some((t) => pvVormittagKwh(t) != null)
  const hasKaskade = tage.some((t) => t.datenquelle && t.datenquelle !== 'best_match')
  return (
    <Table mitFuss flaeche="karte">
        <TableHead>
          <tr className="border-b border-gray-200 dark:border-gray-700 text-xs text-gray-500 dark:text-gray-400">
            {/* R20-3b (Rainer): Header-Ausrichtung == Wert-Ausrichtung (Regel-T-Kanon)
                — Zahlenspalten rechtsbündig wie ihre Zellen, Datum/Wetter linksbündig. */}
            <th className={`${KOPF_ZELLE}`}>Datum</th>
            <th className={`${KOPF_ZELLE}`}>Wetter</th>
            {/* B2/C3 (#237): Einheit im Header „Name (Einheit)", nicht pro Zelle. */}
            <th className={`${KOPF_ZELLE} text-right`}>PV-Prognose (kWh)</th>
            {hasVmNm && <th className={`${KOPF_ZELLE} text-right`}>VM (kWh)</th>}
            {hasVmNm && <th className={`${KOPF_ZELLE} text-right`}>NM (kWh)</th>}
            {/* N34: kWp-gewichtetes Mittel über alle Ausrichtungen = die
                Einstrahlung auf die Modulflächen DIESER Anlage. Vorher stand
                hier ein ungewichteter Strings-Durchschnitt. */}
            <th className={`${KOPF_ZELLE} text-right`}>
              <SimpleTooltip text="GTI (Global Tilted Irradiance) — Einstrahlung auf die geneigte Modulfläche. Bei mehreren Ausrichtungen das kWp-gewichtete Mittel über alle Strings, passend zur Ertragssumme derselben Zeile.">
                <span>GTI Modulfläche (kWh/m²)</span>
              </SimpleTooltip>
            </th>
            <th className={`${KOPF_ZELLE} text-right`}>Bewölkung (%)</th>
            <th className={`${KOPF_ZELLE} text-right`}>Temperatur (°C)</th>
            <th className={`${KOPF_ZELLE} text-right`}>Niederschlag (mm)</th>
            {hasKaskade && <th className={`${KOPF_ZELLE} text-right`}>Quelle</th>}
          </tr>
        </TableHead>
        <TableBody>
          {/* R13-4a-Folge: keine grüne „heute"-Zeile (1. Zeile) — konsistent mit
              der entfärbten Tages-Prognose (Gernot 2026-07-01). */}
          {tage.map((tag) => (
            <tr key={tag.datum} className="border-b border-gray-100 dark:border-gray-800">
              <td className={`${ZELLE} font-medium`}>{formatDatum(tag.datum)}</td>
              <td className={ZELLE}><WetterIcon symbol={tag.wetter_symbol} className="h-5 w-5" /></td>
              <td className={`${ZELLE} text-right font-semibold ${DATENROLLE.pv.text} tabular-nums`}>{fmtZahl(pvErtragKwh(tag), 1)}</td>
              {hasVmNm && <td className={`${ZELLE} text-right ${DATENROLLE.pv.text} tabular-nums`}>{pvVormittagKwh(tag) != null ? fmtCalc(pvVormittagKwh(tag)!, 1) : '—'}</td>}
              {hasVmNm && <td className={`${ZELLE} text-right ${DATENROLLE.pv.text} tabular-nums`}>{pvNachmittagKwh(tag) != null ? fmtCalc(pvNachmittagKwh(tag)!, 1) : '—'}</td>}
              <td className={`${ZELLE} text-right tabular-nums`}>{tag.gti_kwh_m2 != null ? fmtZahl(tag.gti_kwh_m2, 2) : '—'}</td>
              <td className={`${ZELLE} text-right tabular-nums`}>{tag.bewoelkung_prozent != null ? fmtZahl(tag.bewoelkung_prozent, 0) : '—'}</td>
              <td className={`${ZELLE} text-right tabular-nums`}>{tag.temperatur_max_c != null ? fmtZahl(tag.temperatur_max_c, 0) : '—'}</td>
              <td className={`${ZELLE} text-right tabular-nums`}>
                {tag.niederschlag_mm != null && tag.niederschlag_mm > 0
                  ? <span className="text-blue-500">{fmtZahl(tag.niederschlag_mm, 1)}</span>
                  : '—'}
              </td>
              {hasKaskade && (
                <td className={`${ZELLE} text-right`}>
                  <span className={`text-xs font-mono ${QUELLEN_KUERZEL[tag.datenquelle || 'best_match']?.color || 'text-gray-400 dark:text-gray-500'}`}>
                    {QUELLEN_KUERZEL[tag.datenquelle || 'best_match']?.label || tag.datenquelle}
                  </span>
                </td>
              )}
            </tr>
          ))}
        </TableBody>
      </Table>
  )
}

// ─── 12 Monate: Verlauf-Hauptblock-Renderer ───────────────────────────────────

/** Monats-Balken PVGIS vs. Trend-korrigiert + Konfidenzband — IST LangfristTab-Chart. */
export function LangfristVerlaufChart({ prognose }: { prognose: LangfristPrognose }) {
  // B7-Legenden-Toggle — ersetzt die frühere separate „Konfidenzband"-Checkbox
  // (EIN Mechanismus, Regel 0; Gernot-Abnahme 2026-07-18).
  const { istVersteckt, onItemClick } = useLegendenToggle()
  const achsen = useChartTheme()
  const chartData = prognose.monatswerte.map((m) => ({
    name: `${m.monat_name.substring(0, 3)} ${m.jahr}`,
    pvgis: m.pvgis_prognose_kwh,
    trend: m.trend_korrigiert_kwh,
    konfidenz: [m.konfidenz_min_kwh, m.konfidenz_max_kwh],
  }))
  return (
    <div>
      <div className="h-[350px]">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chartData} margin={{ top: ACHSEN_MARGIN_TOP }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200 dark:stroke-gray-700" />
            <XAxis dataKey="name" tick={{ fontSize: 10 }} angle={-45} textAnchor="end" height={60} className="text-gray-600 dark:text-gray-400" /* achsen-allow: Zeit-/Kategorie-Achse */ />
            <YAxis {...yAchse(false)} className="text-gray-600 dark:text-gray-400" tickFormatter={achsenTick} label={achsenEinheit('kWh')} />
            <Tooltip cursor={CHART_HOVER_CURSOR} content={<ChartTooltip formatter={(value: number, name: string) => {
              if (name === 'Konfidenzband') return null
              return `${fmtCalc(value, 0)} kWh`
            }} />} />
            <Legend content={<ChartLegende onItemClick={onItemClick} />} />
            <Area type="monotone" dataKey="konfidenz" name="Konfidenzband" fill={SOLL_IST_COLORS.soll} fillOpacity={KONFIDENZ_BAND_OPACITY} stroke="none" hide={istVersteckt('konfidenz')} />
            {/* PVGIS = Referenz/Basis-Modell, KEINE IST-Serie im Chart (vs. die genauere
                trend-korrigierte Prognose) → HILFSLINIE_DASH statt PROGNOSE_DASH (Regel C). */}
            <Bar dataKey="pvgis" name="PVGIS-Prognose" fill={achsen.referenz} stroke={achsen.referenz} strokeWidth={1} strokeDasharray={HILFSLINIE_DASH} radius={[2, 2, 0, 0]} hide={istVersteckt('pvgis')} />
            <Bar dataKey="trend" name="Trend-korrigiert" fill={CHART_COLORS.erzeugung} radius={[2, 2, 0, 0]} hide={istVersteckt('trend')} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

/** Monatswerte-Tabelle (Monat · PVGIS · Trend-korrigiert · Min · Max · Hist. PR
 *  + Gesamt + Datenquellen) — IST LangfristTab, read-only Werte-Embed. */
export function LangfristMonatswerte({ prognose }: { prognose: LangfristPrognose }) {
  // B2/C3: Einheit steht im Header „Hist. PR (%)", nicht mehr an der Zelle.
  // C3/S19 (R3b, dokumentierte Ausnahme): PR-%-Darstellung GANZZAHLIG (0 NK) —
  // etablierte Konvention aller PR-Anzeigen (TagBilanz, Trend, Aussicht).
  const pr = (v: number | null) =>
    v == null ? <span className="text-gray-400 dark:text-gray-500">—</span>
    : <span className={v > 1 ? TREND_TEXT_CLASS.positiv : v < 0.9 ? TREND_TEXT_CLASS.negativ : TREND_TEXT_CLASS.neutral}>{fmtZahl(v * 100, 0)}</span>
  return (
    <div className="space-y-2">
      <Table mitFuss flaeche="karte">
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700 text-xs text-gray-500 dark:text-gray-400">
              {/* B2/C3 (#237): Einheit im Header „Name (Einheit)", nicht pro Zelle. */}
              <th className={`${KOPF_ZELLE}`}>Monat</th>
              <th className={`${KOPF_ZELLE}`}>PVGIS (kWh)</th>
              <th className={`${KOPF_ZELLE}`}>Trend-korrigiert (kWh)</th>
              <th className={`${KOPF_ZELLE}`}>Min (kWh)</th>
              <th className={`${KOPF_ZELLE}`}>Max (kWh)</th>
              <th className={`${KOPF_ZELLE}`}>Hist. PR (%)</th>
            </tr>
          </TableHead>
          <TableBody>
            {prognose.monatswerte.map((m) => (
              <tr key={`${m.jahr}-${m.monat}`} className="border-b border-gray-100 dark:border-gray-800">
                <td className={`${ZELLE} font-medium`}>{m.monat_name} {m.jahr}</td>
                <td className={`${ZELLE} text-right text-gray-500 dark:text-gray-400 tabular-nums`}>{fmtZahl(m.pvgis_prognose_kwh, 0)}</td>
                <td className={`${ZELLE} text-right font-semibold ${DATENROLLE.pv.text} tabular-nums`}>{fmtZahl(m.trend_korrigiert_kwh, 0)}</td>
                <td className={`${ZELLE} text-right text-gray-400 dark:text-gray-500 tabular-nums`}>{fmtZahl(m.konfidenz_min_kwh, 0)}</td>
                <td className={`${ZELLE} text-right text-gray-400 dark:text-gray-500 tabular-nums`}>{fmtZahl(m.konfidenz_max_kwh, 0)}</td>
                <td className={`${ZELLE} text-right tabular-nums`}>{pr(m.historische_performance_ratio)}</td>
              </tr>
            ))}
          </TableBody>
          <TableFoot>
            <tr className="border-t-2 border-gray-300 dark:border-gray-600 font-semibold">
              <td className={ZELLE}>Gesamt</td>
              <td className={`${ZELLE} text-right text-gray-500 dark:text-gray-400 tabular-nums`}>{fmtZahl(prognose.monatswerte.reduce((s, m) => s + m.pvgis_prognose_kwh, 0), 0)}</td>
              <td className={`${ZELLE} text-right ${DATENROLLE.pv.text} tabular-nums`}>{fmtZahl(prognose.jahresprognose_kwh, 0)}</td>
              <td colSpan={3} />
            </tr>
          </TableFoot>
        </Table>
      {prognose.datenquellen?.length > 0 && (
        <p className="text-xs text-gray-400 dark:text-gray-500">Datenquellen: {prognose.datenquellen.join(', ')}</p>
      )}
    </div>
  )
}

/** Saisonale Muster (beste/schwächste Monate) — IST TrendTab. */
export function SaisonMuster({ muster }: { muster: TrendAnalyseResponse['saisonale_muster'] }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      <div>
        <h4 className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Beste Monate</h4>
        <div className="flex flex-wrap gap-2">
          {muster.beste_monate.map((monat, index) => (
            <span key={monat} className={`px-3 py-1 rounded-full text-xs font-medium ${
              index === 0 ? 'bg-green-50 text-green-800 dark:bg-green-900/20 dark:text-green-400' : 'bg-green-50 text-green-700 dark:bg-green-900/20 dark:text-green-500'
            }`}>{monat}</span>
          ))}
        </div>
      </div>
      <div>
        <h4 className="text-sm font-medium text-gray-500 dark:text-gray-400 mb-2">Schwächste Monate</h4>
        <div className="flex flex-wrap gap-2">
          {muster.schlechteste_monate.map((monat, index) => (
            <span key={monat} className={`px-3 py-1 rounded-full text-xs font-medium ${
              index === 0 ? 'bg-orange-50 text-orange-800 dark:bg-orange-900/20 dark:text-orange-400' : 'bg-orange-50 text-orange-700 dark:bg-orange-900/20 dark:text-orange-500'
            }`}>{monat}</span>
          ))}
        </div>
      </div>
    </div>
  )
}

// ─── Mehrjahr (an 12 M angehängt, AO1): Degradations-PROGNOSE ──────────────────

/** Degradations-Prognose (Vorwärts-Teil aus Trend). Historie → Cockpit/Jahr. */
export function DegradationsPrognose({ trend }: { trend: TrendAnalyseResponse }) {
  const d = trend.degradation
  const grad = d.geschaetzt_prozent_jahr
  return (
    <div className="space-y-3">
      <div className="p-4 bg-gray-50 dark:bg-gray-800 rounded-lg">
        {grad !== null ? (
          <div className="space-y-2">
            {/* C3/S19 (R3b, dokumentierte Ausnahme): Degradation = 2 NK
                (typisch 0,3–0,5 %/Jahr — der 1-NK-%-Kanon verlöre Information). */}
            <p className="text-lg font-medium">
              {grad === 0 ? (
                <span className={TREND_TEXT_CLASS.positiv}>Keine messbare Degradation</span>
              ) : grad < -1 ? (
                <span className={TREND_TEXT_CLASS.negativ}>{fmtZahl(grad, 2)} % pro Jahr</span>
              ) : (
                <span className={AMPEL_TEXT_CLASS.maessig}>{fmtZahl(grad, 2)} % pro Jahr</span>
              )}
            </p>
            <p className="text-sm text-gray-500 dark:text-gray-400">{d.hinweis}</p>
            {d.methode === 'tmy_ergaenzt' && (
              <p className="text-sm text-blue-600 dark:text-blue-400">Unvollständige Jahre wurden mit PVGIS-TMY-Prognosewerten ergänzt.</p>
            )}
            {d.zuverlaessig === false && (
              <div className="flex items-start gap-1.5 text-sm text-amber-600 dark:text-amber-400">
                <STATUS_ICONS.warnung className="h-4 w-4 mt-0.5 flex-shrink-0" />
                <span>Weniger als 3 vollständige Jahre – Wert ist durch Wetterschwankungen beeinflusst und nur eingeschränkt aussagekräftig.</span>
              </div>
            )}
            {grad < -1 && (
              <p className="text-sm text-yellow-600 dark:text-yellow-400">
                Eine Degradation über 1 % pro Jahr kann auf Probleme hinweisen. Typisch sind 0,3–0,5 % pro Jahr.
              </p>
            )}
          </div>
        ) : (
          <div className="flex items-center gap-2 text-gray-500 dark:text-gray-400">
            <Minus className="h-4 w-4" />
            <p className="text-sm">{d.hinweis}</p>
          </div>
        )}
      </div>
      <a href="#/cockpit/jahr" className="inline-flex items-center gap-1 text-sm text-primary-700 dark:text-primary-300 hover:underline">
        Jahres-/Mehrjahres-Rückblick (Erträge, PR, Degradations-Analyse) <ArrowRight className="h-4 w-4" />
      </a>
      <p className="text-xs text-gray-400 dark:text-gray-500 flex items-center gap-1">
        <TrendingDown className="h-3 w-3" /> Aussicht zeigt nur die Degradations-Prognose; der historische Rückblick liegt in Cockpit/Jahr.
      </p>
    </div>
  )
}

// ─── Langfristig: WP-Aussicht (data-gated, schlank aus vorhandenen Daten) ──────
// Gernot 2026-06-23: einziger echter Komponenten-Mehrwert. Heimat = Cockpit/
// Aussicht (21.06.-Regel: Komponenten-Temporales → Cockpit/Aussicht), NICHT der
// Hub. Schlank: JAZ-Effizienz-Trend + Ø-Heizsaison-Erwartung aus Historie; voller
// Heizgradtage-Bedarf bleibt späterer Slice. Kosten → Auswertungen.

const HEIZ_MONATE = [10, 11, 12, 1, 2, 3]

const mittel = (xs: number[]): number | null => (xs.length ? xs.reduce((s, x) => s + x, 0) / xs.length : null)

/** Eine Monatszeile der Layer-Arbeitszahl (ADR-002/P12). */
type JazMonat = NonNullable<WaermepumpeDashboardResponse['zusammenfassung']['jaz_je_monat']>[number]

/**
 * Sigma Q / Sigma E ueber eine Monatsmenge — nie der Durchschnitt der
 * Monatswerte (SOLL Paragraph 5: eine Arbeitszahl wird neu berechnet, nicht
 * gemittelt). Monate ohne gueltige Kennzahl gehen nicht ein.
 */
function jazUeber(zeilen: JazMonat[]): number | null {
  let q = 0, e = 0
  for (const z of zeilen) {
    if (z.zaehler_kwh == null || z.nenner_kwh == null) continue
    q += z.zaehler_kwh; e += z.nenner_kwh
  }
  return e > 0 ? q / e : null
}

/**
 * Effizienz-Trend aus der Layer-Zeitreihe.
 *
 * **Bis zum 02.09.2026 rechnete diese Datei die Monats-COPs selbst**
 * (`monatsCop`: Waerme durch Stromverbrauch) und bildete daraus zwei
 * Mittelwerte. Zwei Fehler in einem: Die Einzelwerte kannten weder den
 * funktionsfremden Strom noch die abgeleitete Waerme — eine aus `Strom x JAZ`
 * gerechnete Waerme haette hier exakt die gepflegte JAZ als „Messung"
 * ausgewiesen —, und ein **Mittelwert von Quotienten** ist keine Arbeitszahl.
 * Beide Haelften kommen jetzt als Sigma Q / Sigma E aus bereinigten Groessen.
 */
function wpTrend(zeilen: JazMonat[]): { richtung: 'steigend' | 'stabil' | 'sinkend'; recent: number | null; prior: number | null } {
  const gueltig = zeilen.filter((z) => z.zaehler_kwh != null && z.nenner_kwh != null)
  if (gueltig.length < 4) return { richtung: 'stabil', recent: jazUeber(gueltig), prior: null }
  const half = Math.floor(gueltig.length / 2)
  const prior = jazUeber(gueltig.slice(0, half))
  const recent = jazUeber(gueltig.slice(half))
  if (prior == null || recent == null) return { richtung: 'stabil', recent, prior }
  const diff = recent - prior
  return { richtung: diff > 0.1 ? 'steigend' : diff < -0.1 ? 'sinkend' : 'stabil', recent, prior }
}

export function WpAussicht({ wpDashboards }: { wpDashboards: WaermepumpeDashboardResponse[] }) {
  return (
    <div className="space-y-3">
      {wpDashboards.map((wp, i) => {
        const z = wp.zusammenfassung
        // N-644: die Monatswerte der bewerteten Reihe (dieselbe Faltung wie die Kacheln im
        // Wärmepumpen-Hub) — hier standen `stromverbrauch_kwh` und `heizenergie_kwh +
        // warmwasser_kwh` roh: bei getrennter Strommessung 0 kWh Strom, bei gemeinsamem
        // Wärmezähler oder Betriebsart-Zählern 0 kWh Wärme.
        const md = [...wp.monatsreihe].sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat))
        const t = wpTrend(
          [...(z.jaz_je_monat ?? [])]
            .sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat)),
        )
        const heiz = md.filter((m) => HEIZ_MONATE.includes(m.monat))
        const avgStrom = mittel(heiz.map((m) => m.strom_kwh))
        const avgWaerme = mittel(heiz.map((m) => m.waerme_kwh))
        const TrendIcon = t.richtung === 'steigend' ? TrendingUp : t.richtung === 'sinkend' ? TrendingDown : Minus
        // A2/S18: Trend-Wertung aus TREND_TEXT_CLASS — steigende JAZ = positiv (Richtung bestimmt der Konsument).
        const trendFarbe = t.richtung === 'steigend' ? TREND_TEXT_CLASS.positiv
          : t.richtung === 'sinkend' ? TREND_TEXT_CLASS.negativ : TREND_TEXT_CLASS.neutral
        return (
          <div key={i} className="rounded-lg border border-gray-200 dark:border-gray-700 p-3 space-y-2">
            <p className="font-medium text-gray-900 dark:text-white">{wp.investition.bezeichnung}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div>
                <p className="text-gray-500 dark:text-gray-400">Effizienz-Ausblick ({ARBEITSZAHL_TITEL.gesamt})</p>
                <p className="flex items-center gap-1.5">
                  <span className="font-semibold tabular-nums">{fmtCalc(z.durchschnitt_cop, 2)}</span>
                  <span className={`inline-flex items-center gap-0.5 text-xs ${trendFarbe}`}>
                    <TrendIcon className="h-3.5 w-3.5" /> {t.richtung}
                  </span>
                </p>
                {t.recent != null && t.prior != null && (
                  <p className="text-xs text-gray-400 dark:text-gray-500">zuletzt {fmtZahl(t.recent, 2)} vs. früher {fmtZahl(t.prior, 2)}</p>
                )}
              </div>
              <div>
                <p className="text-gray-500 dark:text-gray-400">Erwartete kommende Heizsaison (Ø)</p>
                {avgStrom != null && avgWaerme != null ? (
                  <p className="tabular-nums">~{fmtZahl(avgStrom * 6, 0)} kWh Strom · ~{fmtZahl(avgWaerme * 6, 0)} kWh Wärme</p>
                ) : <p className="text-gray-400 dark:text-gray-500">noch zu wenig Heizsaison-Daten</p>}
                <p className="text-xs text-gray-400 dark:text-gray-500">Ø aus {mitAnzahl(heiz.length, 'erfasstem Heizmonat', 'erfassten Heizmonaten')} × 6</p>
              </div>
            </div>
          </div>
        )
      })}
      <a href="#/auswertungen/finanzen" className="inline-flex items-center gap-1 text-sm text-primary-700 dark:text-primary-300 hover:underline">
        WP-Kosten &amp; Ersparnis (Vergleich Gas/Öl) <ArrowRight className="h-4 w-4" />
      </a>
      <p className="text-xs text-gray-400 dark:text-gray-500">
        Schätzung aus historischen Werten · voller Heizgradtage-Bedarf folgt separat.
      </p>
    </div>
  )
}

// ─── Vorwärts-Finanz-Teaser (D2, Gernot 2026-06-23) ──────────────────────────
// Dezenter €-Teaser: Jahres-Netto-Ertrag-Prognose + Aufschlüsselung + Cross-Link.
// Bewusste Lockerung der Spec-F2-a-Linie (Gernot 2026-06-23): EIN schlanker
// Forward-Teaser bleibt in der Aussicht — analog dem Finanz-Teaser in Cockpit/
// Monat (`MonatRahmen.finanzTeaserBlock`). Die volle Finanzrechnung (T-Konto,
// zeitraum-parametrisiert) lebt weiterhin in Auswertungen/Finanzen.
// Zahlen aus `aussichten/finanzen` (Backend-Aggregat, ADR-001) — keine FE-Rechnung.
// `euro` spiegelt bewusst den Monat-Teaser (`+X €` via fmtCalc, mit Vorzeichen),
// damit beide Finanz-Teaser EINE Darstellung teilen (eine Komponenten-Klasse = eine SoT).
export const euroVz = (v: number | null | undefined) => (v == null ? '—' : `${v >= 0 ? '+' : ''}${fmtCalc(v, 2)} €`)

// Park-IDs des Teasers (immer beide): 'el:aussicht-finanz-bilanz' + 'el:aussicht-finanz-link'
// — im Block-Gate der Sicht inline geprüft (kein Export → kein react-refresh-Treffer).
export function AussichtFinanzTeaser({ finanz }: { finanz: FinanzPrognose }) {
  return (
    <div className="space-y-3">
      {/* Finanz-Bilanz + zugehörige Tarif-Info in EINER Parkbar (Annotation parkt mit Wert). */}
      <Parkbar id="el:aussicht-finanz-bilanz" titel="Finanz-Prognose">
        <dl className="text-sm space-y-1.5">
          <div className="flex justify-between"><dt className="text-gray-500 dark:text-gray-400">Einspeise-Erlös</dt><dd className="tabular-nums text-gray-800 dark:text-gray-200">{euroVz(finanz.jahres_einspeise_erloes_euro)}</dd></div>
          <div className="flex justify-between"><dt className="text-gray-500 dark:text-gray-400">EV-Ersparnis</dt><dd className="tabular-nums text-gray-800 dark:text-gray-200">{euroVz(finanz.jahres_ev_ersparnis_euro)}</dd></div>
          <div className="flex justify-between border-t border-gray-200 dark:border-gray-700 pt-1.5 font-semibold"><dt className="text-gray-700 dark:text-gray-200">Netto-Ertrag (Jahresprognose)</dt><dd className="tabular-nums text-gray-900 dark:text-white">{euroVz(finanz.jahres_netto_ertrag_euro)}</dd></div>
        </dl>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-400 dark:text-gray-500 mt-2">
          <span>Einspeisung {fmtCalc(finanz.einspeiseverguetung_cent_kwh, 2)} ct/kWh</span>
          <span>Netzbezug {fmtCalc(finanz.netzbezug_preis_cent_kwh, 2)} ct/kWh</span>
        </div>
      </Parkbar>
      <Parkbar id="el:aussicht-finanz-link" titel="Cross-Link Finanzrechnung">
        <div className="space-y-3">
          <a href="#/auswertungen/finanzen" className="inline-flex items-center gap-1 text-sm text-primary-700 dark:text-primary-300 hover:underline">
            volle Finanzrechnung (T-Konto) <ArrowRight className="h-4 w-4" />
          </a>
          <p className="text-xs text-gray-400 dark:text-gray-500">
            Vorwärts-Schätzung auf Jahresbasis. Das vollständige SOLL/HABEN-T-Konto (zeitraum-parametrisiert) liegt in Auswertungen/Finanzen.
          </p>
        </div>
      </Parkbar>
    </div>
  )
}
