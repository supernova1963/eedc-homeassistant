/**
 * Prognosen-Vergleich — geteilte Element-Bausteine (A.5 Sub 4, Blöcke ④+⑤).
 *
 * Eine Code-Wahrheit: IST-Tab `pages/aussichten/PrognoseVergleichTab.tsx` UND die
 * v4-Sicht komponieren aus diesen Teilen. Jeder Teil = ein parkbares Element (v4)
 * bzw. direkt gerendert (IST). Datenladung + alle Steuer-States liegen im Hook
 * `usePrognoseVergleich` (einmal pro Sicht), die Karten sind reine Darstellung.
 *
 * Block ④ (Genauigkeit): KPI-Matrix · Status · Lernfaktor O1+O2 · Stratifizierung ·
 * Heatmap · Genauigkeits-Tracking (Tage-Fenster 7/10/30 gekapselt).
 * Block ⑤ (Profil): Stundenprofil-Chart · 24h-Tabelle · 7-Tage-Tabelle.
 *
 * Format: R3 Quellen-Farben via `PROGNOSE_QUELLEN_TEXT`/`PROGNOSE_QUELLEN_COLORS`
 * (statt inline text-yellow/orange/blue/green). R1: de-DE-Zahlen via `fmtZahl`. NK
 * bewusst tages-/stunden-präzise (kWh 1 NK, kW 2 NK) — diese Vergleichswerte leben
 * im kWh/kW-Regime, R2-MWh-Umschaltung greift hier nicht (Regel-0a-Einzelfall).
 *
 * Teilung T4 (11.12.2026): Hook und Typ stehen in `usePrognoseVergleich.ts`, die Abweichungs-Sprache in
 * `PrognoseAbweichung.tsx`, die Tabellen samt Zellen in `PrognoseVergleichTabellen.tsx`. Diese Datei exportiert
 * deren Namen weiter, bis O-5 die Karten ersetzt — kein Importeur muss sich ändern.
 */
import { useState, useEffect, useRef } from 'react'
import { Cloud, BarChart3 } from 'lucide-react'
import { Button, Card, ChartLegende, Checkbox, SegmentControl, buttonClasses, Table, TableHead, TableBody, MobilKarte, MobilKarten, TabelleAbSm } from '../ui'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { useLegendenToggle } from '../../hooks'
import { Parkbar } from '../park'
import {
  GenauigkeitsResponse, GenauigkeitsZeitpunkt, AsymmetrieEintrag, Tageshaelfte,
} from '../../api/aussichten'
import { energieProfilApi } from '../../api/energie_profil'
import { Wetterklasse } from '../../api/korrekturprofil'
import { KorrekturprofilHeatmapCard } from '../../pages/aussichten/KorrekturprofilHeatmapCard'
import { PROGNOSE_QUELLEN_COLORS, PROGNOSE_DASH, fmtZahl, xAchse, yAchse, achsenEinheit, achsenTick, ACHSEN_MARGIN_TOP, slotZeitspanne, heuteIso } from '../../lib'
import { useChartTheme } from '../../context/ThemeContext'
import { useSperre } from '../../context/SperreContext'
import {
  ResponsiveContainer, ComposedChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ReferenceLine,
} from 'recharts'
import type { PrognoseVergleichVM } from './usePrognoseVergleich'
import { Abweichung, AbweichungKopf } from './PrognoseAbweichung'
import {
  Q, eedcKlasse, PrognoseColgroup, chartDatenVon, sichtbareStunden, formatDatum, ZEITPUNKT_LABEL,
  PvgPrognoseZelle, PvgWertZelle,
} from './PrognoseVergleichTabellen'

// Weiter-Export der verschobenen Namen (T4) — bis O-5 die Karten ersetzt.
export { usePrognoseVergleich } from './usePrognoseVergleich'
export type { PrognoseVergleichVM } from './usePrognoseVergleich'
export { prognoseSpaltenplan, PrognoseColgroup, stundenSummeVon, Pvg24hTabelle, Pvg7TageTabelle } from './PrognoseVergleichTabellen'
export type { SpaltenplanOpts, StundenSumme } from './PrognoseVergleichTabellen'

function fmtKwh(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  return `${fmtZahl(v, 1)} kWh`
}

// ── Hilfskomponenten ──────────────────────────────────────────────────────────
/*
 * ⭐ N-149: `TabelleAbSm` / `MobilKarten` / `MobilKarte` standen bis zum
 * 2026-08-29 HIER als lokale Komponenten — und waren damit der einzige Ort im
 * Baum, an dem das Muster überhaupt eine Komponente war; drei weitere Stellen
 * bauten es von Hand nach. Sie sind jetzt der SoT `components/ui/MobilKarte`
 * (Regel 0a Fall 2) und werden oben importiert.
 *
 * Die Regel dahinter bleibt unverändert: Vorher stand an dieser Stelle
 * `DatendichtFallback` — unter `sm` ersetzte er die Tabelle durch einen
 * Hinweiskasten („bitte Gerät ins Querformat drehen oder Desktop verwenden"),
 * im Querformat durch „Auflösung zu gering". Der Inhalt war auf dem Handy also
 * **gar nicht** erreichbar — und genau das schließt M1 aus (Gernot,
 * 2026-05-31): **nichts wird auf Mobile unerreichbar, nur de-priorisiert.**
 */
function IstUnvollstaendigPopover({ fehlendeStunden, anlageId, onReloaded }: { fehlendeStunden: number[]; anlageId: number; onReloaded: () => void }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'warning' | 'error'; msg: string } | null>(null)
  const ref = useRef<HTMLSpanElement>(null)
  const { entsperrt } = useSperre()
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])
  // `fehlendeStunden` sind Backward-Slots (Slot h = [h-1, h)) — die Zeitspanne
  // kommt deshalb aus demselben SoT wie die Chart-Tooltips, nicht aus `h + 1`.
  const stundenLabel = fehlendeStunden.length === 0 ? '—'
    : fehlendeStunden.length === 1 ? `Stunde ${slotZeitspanne(fehlendeStunden[0]).replace(' Uhr', '')}`
    : `Stunden ${fehlendeStunden.map(h => `${h}:00`).join(', ')}`
  const handleReaggregate = async () => {
    setBusy(true); setFeedback(null)
    try {
      // Lokales Datum (F-5): mit dem UTC-Datum hat dieser Knopf nachts
      // **gestern** neu berechnet — und die Meldung „0/24 Stunden mit Daten"
      // bezog sich dann auf den falschen Tag.
      const heute = heuteIso()
      const res = await energieProfilApi.reaggregateTag(anlageId, heute)
      if (res.stunden_mit_messdaten > 0) setFeedback({ tone: 'success', msg: `Neu berechnet: ${res.stunden_mit_messdaten}/24 Stunden mit Daten.` })
      else setFeedback({ tone: 'warning', msg: 'Reaggregiert, aber HA Statistics liefert noch keine Werte. In ~10 Min erneut versuchen.' })
      onReloaded()
    } catch (e) {
      setFeedback({ tone: 'error', msg: e instanceof Error ? e.message : 'Reaggregation fehlgeschlagen' })
    } finally { setBusy(false) }
  }
  return (
    <span ref={ref} className="relative inline-block">
      <button type="button" onClick={(e) => { e.stopPropagation(); setOpen(o => !o) }} className="ml-1 text-amber-500 hover:text-amber-600 cursor-pointer" aria-label="IST-Daten unvollständig">⚠</button>
      {open && (
        // D14-12 (detLAN #113): Pop-up-Kanon — dunkel in beiden Modi (= ChartTooltip/
        // SimpleTooltip-Linie); vorher als einziges Pop-up hell (bg-white).
        <div className="absolute right-0 top-full mt-1 z-[10000] w-72 max-w-[calc(100vw-2rem)] p-3 bg-gray-900 dark:bg-gray-950 border border-gray-700 rounded-lg shadow-xl text-left">
          <div className="text-xs font-semibold text-white mb-1">IST-Daten unvollständig</div>
          <div className="text-xs text-gray-300 leading-relaxed mb-2">
            Ohne Werte für {stundenLabel}. Falls eedc oder HA kürzlich neu gestartet wurden, schließt sich die Lücke beim nächsten Snapshot-Zyklus (max. 1 h). Bleibt sie bestehen, ist wahrscheinlich der kumulative Zähler unter Einstellungen → Datenquellen nicht zugeordnet.
          </div>
          {feedback && (
            // Chips auf dem dunklen Pop-up in beiden Modi in der Dark-Variante.
            <div className={`text-xs mb-2 px-2 py-1 rounded ${feedback.tone === 'success' ? 'bg-green-900/30 text-green-300' : feedback.tone === 'warning' ? 'bg-amber-900/30 text-amber-300' : 'bg-red-900/30 text-red-300'}`}>{feedback.msg}</div>
          )}
          <div className="flex gap-2">
            {/* Ausgeblendet statt abgewiesen, wenn eine Einstellungs-PIN gesetzt und
                die Sitzung nicht entsperrt ist — siehe v4/TagLeerGrund.tsx. Der
                Absprung ins Sensor-Mapping bleibt, er navigiert nur. */}
            {entsperrt && (
              <Button type="button" variant="primary" size="sm" className="flex-1" onClick={handleReaggregate} loading={busy}>{busy ? 'Berechne…' : 'Tag neu berechnen'}</Button>
            )}
            {/* Absprung in die Datenquellen-Fläche (Sensor-/Topic-Zuordnung). */}
            <a
              href="#/einstellungen/datenquellen"
              className={buttonClasses({ variant: 'secondary', size: 'sm' })}
            >Datenquellen</a>
          </div>
        </div>
      )}
    </span>
  )
}
function fmtKwhBand(v: number | null, p10: number | null, p90: number | null): JSX.Element {
  if (v === null) return <span className="text-gray-400 dark:text-gray-500">—</span>
  return (
    <span>
      <span className="font-semibold">{fmtZahl(v, 1)}</span>
      {p10 != null && p90 != null && (p10 > 0 || p90 > 0) && (
        <span className="text-gray-400 dark:text-gray-500 text-xs ml-1">({fmtZahl(p10, 0)}–{fmtZahl(p90, 0)})</span>
      )}
      <span className="text-gray-500 ml-1">kWh</span>
    </span>
  )
}
function fmtVmNm(th: { vormittag_kwh: number; nachmittag_kwh: number } | null): string {
  if (!th) return '—'
  return `${fmtZahl(th.vormittag_kwh, 0)} / ${fmtZahl(th.nachmittag_kwh, 0)}`
}
function MaeMbeCard({ label, mae, mbe, color, hint }: { label: string; mae: number | null; mbe: number | null; color: string; hint?: string }) {
  const fmtMbe = (v: number) => `${v > 0 ? '+' : ''}${fmtZahl(v, 0)} %`
  return (
    <div className="text-center p-3 rounded-lg bg-gray-50 dark:bg-gray-800/50">
      <div className="text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">{label}</div>
      <div className="flex items-baseline justify-center gap-3">
        <SimpleTooltip text="MAPE = Mean Absolute Percentage Error: durchschnittliche Abweichung |Prognose − IST| / IST in % — Streuung">
          <div><span className="text-xs text-gray-500 mr-1">MAPE</span><span className={`text-lg font-bold ${color}`}>{mae !== null ? `${fmtZahl(mae, 0)} %` : '—'}</span></div>
        </SimpleTooltip>
        <SimpleTooltip text="MPE = Mean Percentage Error: durchschnittliche vorzeichenbehaftete Abweichung in % vom IST — positiv = systematisch zu hoch. |MPE| ≪ MAPE → Streuung; |MPE| ≈ MAPE → systematischer Bias.">
          <div><span className="text-xs text-gray-500 mr-1">Bias</span><span className={`text-lg font-bold ${mbe === null ? 'text-gray-400' : 'text-gray-700 dark:text-gray-200'}`}>{mbe !== null ? fmtMbe(mbe) : '—'}</span></div>
        </SimpleTooltip>
      </div>
      {hint && <div className="text-[10px] text-gray-400 dark:text-gray-500 mt-1">{hint}</div>}
    </div>
  )
}
function AsymmetrieCard({ label, asym, color, hint }: { label: string; asym: AsymmetrieEintrag | null; color: string; hint?: string }) {
  const fmtPct = (v: number | null) => v === null ? '—' : `${v > 0 ? '+' : ''}${fmtZahl(v, 0)} %`
  const overCount = asym?.over_count ?? 0
  const underCount = asym?.under_count ?? 0
  const tagWord = (n: number) => n === 1 ? 'Tag' : 'Tage'
  return (
    <div className="text-center p-3 rounded-lg bg-gray-50 dark:bg-gray-800/50">
      <div className={`text-xs font-medium mb-2 ${color}`}>{label}</div>
      <div className="grid grid-cols-2 gap-2">
        <SimpleTooltip text="Tage an denen die Prognose über dem IST lag — durchschnittliche relative Überschätzung">
          <div className="px-2 py-1.5 rounded bg-white dark:bg-gray-900/60 border border-gray-200 dark:border-gray-700">
            <div className="text-[10px] text-gray-500 dark:text-gray-400">darüber</div>
            <div className="text-sm font-bold text-amber-600 dark:text-amber-400">{fmtPct(asym?.over_avg_prozent ?? null)}</div>
            <div className="text-[10px] text-gray-400 dark:text-gray-500">{overCount} {tagWord(overCount)}</div>
          </div>
        </SimpleTooltip>
        <SimpleTooltip text="Tage an denen die Prognose unter dem IST lag — durchschnittliche relative Unterschätzung">
          <div className="px-2 py-1.5 rounded bg-white dark:bg-gray-900/60 border border-gray-200 dark:border-gray-700">
            <div className="text-[10px] text-gray-500 dark:text-gray-400">darunter</div>
            <div className="text-sm font-bold text-sky-600 dark:text-sky-400">{fmtPct(asym?.under_avg_prozent ?? null)}</div>
            <div className="text-[10px] text-gray-400 dark:text-gray-500">{underCount} {tagWord(underCount)}</div>
          </div>
        </SimpleTooltip>
      </div>
      {hint && <div className="text-[10px] text-gray-400 dark:text-gray-500 mt-1">{hint}</div>}
    </div>
  )
}
interface StundenTooltipPayload { dataKey?: string; value?: number | null; stroke?: string; fill?: string }
function StundenTooltip({ active, payload, label, hasEedc }: { active?: boolean; payload?: StundenTooltipPayload[]; label?: string | number; hasEedc?: boolean }) {
  if (!active || !payload?.length) return null
  // Beschriftung aus dem Backward-SoT (`lib/stundenSlot.ts`) — dieselbe Quelle,
  // aus der auch Cockpit → Live seine Zeitspanne nimmt (#144/#297).
  const intervalLabel = slotZeitspanne(parseInt(String(label ?? '').replace(':00', '')))
  return (
    <div className="bg-gray-900 dark:bg-gray-950 text-white p-3 rounded-lg shadow-lg text-xs">
      <div className="font-medium mb-1">{intervalLabel}</div>
      {payload.map((p: StundenTooltipPayload) => {
        const key = p.dataKey ?? ''
        if (['solcast_p10', 'solcast_p90'].includes(key)) return null
        if (key === 'ist' && p.value === null) return null
        if (key === 'eedc' && !hasEedc) return null
        if (key === 'sfml' && p.value === null) return null
        const labels: Record<string, string> = { openmeteo: 'OpenMeteo (roh)', eedc: 'eedc (kalibriert)', solcast: 'Solcast', sfml: 'SFML (gewählte Quelle)', ist: 'IST' }
        return (
          <div key={key} className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-sm" style={{ backgroundColor: p.stroke || p.fill }} />
            <span className="text-gray-300">{labels[key] || key}:</span>
            <span className="font-mono font-medium">{fmtZahl(p.value ?? 0, 2)} kW</span>
          </div>
        )
      })}
    </div>
  )
}

// Präsenz-Prädikate — damit die v4-Sicht nur tatsächlich gerenderte Elemente in
// `Parkbar` hüllt (sonst phantom-leere Park-Boxen bei null-Rendern).
export const hatLernfaktorO12 = (vm: PrognoseVergleichVM) => vm.data?.eedc_lernfaktor_o12 != null
export const hatStratifizierung = (vm: PrognoseVergleichVM) => {
  const s = vm.stratifizierung
  return !!s && (s.stunden_klassifiziert > 0 || s.tage_ohne_wetter > 0 || s.tep_tage_ohne_wetter > 0)
}
export const hatTracking = (vm: PrognoseVergleichVM) => !!vm.genauigkeit && vm.genauigkeit.anzahl_tage > 0

// ════ BLOCK ④ — Genauigkeit ════════════════════════════════════════════════════
export function PvgKpiMatrix({ vm }: { vm: PrognoseVergleichVM }) {
  const { data } = vm
  if (!data) return null
  const hasSolcast = data.solcast_verfuegbar
  // SFML-Spalte: diese Tabelle führt selbst keine SFML-Werte, muss die Spalte
  // aber einplanen — sonst bricht die Flucht mit den Tabellen darunter genau
  // bei denen, die SFML als Quelle gewählt haben (Gernots Auflage vom 15.08.).
  const hasSfml = data.sfml_verfuegbar === true
  const hasEedc = data.eedc_lernfaktor !== null || data.eedc_heute_kwh !== null
  const lf = data.eedc_lernfaktor
  const progBasisLabel = 'OpenMeteo'
  // Mobil (< sm): je Tag eine Karte, Quellen als Zeilen — dieselbe Datenlage
  // transponiert. Die Tabelle ist quellen-spaltig, die Karte tag-weise; das ist
  // die Leserichtung, die auf einem schmalen Gerät trägt.
  const tagesKarten = [
    {
      titel: 'Heute',
      werte: [data.openmeteo_heute_kwh, data.eedc_heute_kwh, data.solcast_heute_kwh, data.ist_heute_kwh] as (number | null)[],
      haelften: 0,
      verbleibend: [data.verbleibend_om_kwh, data.verbleibend_eedc_kwh, data.verbleibend_solcast_kwh, data.verbleibend_kwh] as (number | null)[],
    },
    {
      titel: 'Morgen',
      werte: [data.openmeteo_morgen_kwh, data.eedc_morgen_kwh, data.solcast_morgen_kwh, null] as (number | null)[],
      haelften: 1,
      verbleibend: null,
    },
    {
      titel: 'Übermorgen',
      werte: [data.openmeteo_uebermorgen_kwh, data.eedc_uebermorgen_kwh, data.solcast_uebermorgen_kwh, null] as (number | null)[],
      haelften: 2,
      verbleibend: null,
    },
  ]
  const quellenSpalten: { label: string; klasse: string; haelften: (Tageshaelfte | null)[] | null | undefined }[] = [
    { label: 'OpenMeteo', klasse: Q.openmeteo, haelften: data.openmeteo_tageshaelften },
    { label: 'eedc', klasse: eedcKlasse(hasEedc), haelften: data.eedc_tageshaelften },
    { label: 'Solcast', klasse: Q.solcast, haelften: data.solcast_tageshaelften },
    { label: 'IST', klasse: Q.ist, haelften: null },
  ]
  return (
    <Card>
      <MobilKarten>
        {tagesKarten.map((tk) => (
          <MobilKarte
            key={tk.titel}
            titel={tk.titel}
            zeilen={quellenSpalten.flatMap((sp, idx) => {
              if (sp.label === 'Solcast' && !hasSolcast) return []
              if (sp.label === 'eedc' && !hasEedc) {
                return [{ label: 'eedc', klasse: sp.klasse, wert: '—' }]
              }
              const wert = tk.werte[idx]
              const th = sp.haelften?.[tk.haelften] ?? null
              const zusatzTeile: string[] = []
              if (th) zusatzTeile.push(`VM/NM ${fmtVmNm(th)}`)
              if (tk.verbleibend && tk.verbleibend[idx] != null) {
                zusatzTeile.push(`verbleibend ${fmtKwh(tk.verbleibend[idx])}`)
              }
              return [{
                label: sp.label,
                klasse: sp.klasse,
                wert: sp.label === 'IST' && tk.titel !== 'Heute' ? '—' : fmtKwh(wert),
                zusatz: zusatzTeile.length > 0
                  ? <span className="text-[10px] text-gray-400 dark:text-gray-500">{zusatzTeile.join(' · ')}</span>
                  : null,
              }]
            })}
          />
        ))}
      </MobilKarten>
      <TabelleAbSm>
        <Table className="table-fixed">
          <PrognoseColgroup hasSolcast={hasSolcast} hasSfml={hasSfml} />
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700">
              <th className={KOPF_ZELLE} aria-hidden="true" />
              <th className={`${KOPF_ZELLE} text-left text-gray-500 dark:text-gray-400`}></th>
              <th className={`${KOPF_ZELLE} text-right ${Q.openmeteo}`}>
                <SimpleTooltip text="Open-Meteo: GTI-basierte Prognose aus Wettermodell (ICON/ECMWF), 14 Tage Horizont"><span>OpenMeteo</span></SimpleTooltip>
              </th>
              <th className={KOPF_ZELLE} aria-hidden="true" />
              <th className={`${KOPF_ZELLE} text-right ${eedcKlasse(hasEedc)}`}>
                <SimpleTooltip text={hasEedc && lf != null ? `eedc: ${progBasisLabel} × Lernfaktor ${fmtZahl(lf, 3)} (MOS-kalibriert${data.eedc_lernfaktor_stufe ? ', ' + data.eedc_lernfaktor_stufe : ''})` : `eedc: Lernfaktor noch nicht verfügbar — siehe Hinweis unten`}>
                  <span>eedc {hasEedc && lf != null && <span className="text-xs font-normal">×{fmtZahl(lf, 2)}</span>}</span>
                </SimpleTooltip>
              </th>
              <th className={KOPF_ZELLE} aria-hidden="true" />
              {hasSolcast && (
                <th className={`${KOPF_ZELLE} text-right ${Q.solcast}`}>
                  <SimpleTooltip text={`Solcast: Satellitenbasierte PV-Prognose mit Konfidenzband, 7 Tage (${data.solcast_quelle === 'solcast_api' ? 'API' : 'HA-Sensor'})`}><span>Solcast</span></SimpleTooltip>
                </th>
              )}
              {hasSolcast && <th className={KOPF_ZELLE} aria-hidden="true" />}
              {hasSfml && <th className={`${KOPF_ZELLE} text-right ${Q.sfml}`}>SFML</th>}
              <th className={`${KOPF_ZELLE} text-right ${Q.ist}`}>
                <SimpleTooltip text="IST: Tatsächliche PV-Erzeugung aus Sensor-Daten (TagesEnergieProfil)"><span>IST</span></SimpleTooltip>
              </th>
            </tr>
          </TableHead>
          <TableBody>
            <tr className="border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/20">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} font-medium text-gray-900 dark:text-white`}>Heute</td>
              <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.openmeteo_heute_kwh)}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono ${hasEedc ? `font-semibold ${Q.eedc}` : 'text-gray-400 dark:text-gray-500'}`}>{hasEedc ? fmtKwh(data.eedc_heute_kwh) : '—'}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono`}>{fmtKwhBand(data.solcast_heute_kwh, data.solcast_p10_kwh, data.solcast_p90_kwh)}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.sfml_heute_kwh)}</td>}
              <td className={`${ZELLE} text-right font-mono font-semibold text-green-600 dark:text-green-400`}>
                {fmtKwh(data.ist_heute_kwh)}
                {data.ist_unvollstaendig && (
                  <IstUnvollstaendigPopover fehlendeStunden={data.ist_stundenprofil.filter(s => s.kw === null && s.stunde < new Date().getHours()).map(s => s.stunde)} anlageId={vm.anlageId} onReloaded={vm.reload} />
                )}
              </td>
            </tr>
            <tr className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-gray-500 dark:text-gray-400`}>
                <SimpleTooltip text="Tagesprojektion: IST bis zur letzten gemessenen Stunde + Prognose aller Stunden danach (auch der bis jetzt noch nicht gemessenen). Pro Spalte mit der jeweiligen Quelle; Gesamtspalte mit der in den Einstellungen gewählten Prognosequelle."><span>↳ Verbleibend</span></SimpleTooltip>
              </td>
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtKwh(data.verbleibend_om_kwh)}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{hasEedc ? fmtKwh(data.verbleibend_eedc_kwh) : <span className="text-gray-400 dark:text-gray-500">—</span>}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtKwh(data.verbleibend_solcast_kwh)}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtKwh(data.verbleibend_sfml_kwh)}</td>}
              <td className={`${ZELLE} text-right font-mono text-emerald-500`}>{fmtKwh(data.verbleibend_kwh)}</td>
            </tr>
            <tr className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-gray-400 dark:text-gray-500`}>↳ VM / NM</td>
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.openmeteo_tageshaelften?.[0])}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{hasEedc ? fmtVmNm(data.eedc_tageshaelften?.[0]) : <span className="text-gray-400 dark:text-gray-500">—</span>}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.solcast_tageshaelften?.[0])}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {/* VM/NM bleibt für SFML leer, und das ist kein vergessener Fall:
                  die Antwort trägt kein `sfml_tageshaelften`. Eine Hälfte aus
                  fremder Kurvenform zu schätzen wäre eine erfundene Zahl. */}
              {hasSfml && <td className={`${ZELLE} text-right font-mono text-gray-400 dark:text-gray-500`}>—</td>}
              <td className={`${ZELLE} text-right font-mono text-green-500`}>{fmtVmNm(data.ist_tageshaelfte)}</td>
            </tr>
            <tr className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} font-medium text-gray-900 dark:text-white`}>Morgen</td>
              <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.openmeteo_morgen_kwh)}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono ${eedcKlasse(hasEedc)}`}>{hasEedc ? fmtKwh(data.eedc_morgen_kwh) : '—'}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono`}>{fmtKwhBand(data.solcast_morgen_kwh, data.solcast_morgen_p10_kwh, data.solcast_morgen_p90_kwh)}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.sfml_morgen_kwh)}</td>}
              <td className={`${ZELLE} text-right text-gray-400 dark:text-gray-500`}>—</td>
            </tr>
            <tr className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-gray-400 dark:text-gray-500`}>↳ VM / NM</td>
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.openmeteo_tageshaelften?.[1])}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{hasEedc ? fmtVmNm(data.eedc_tageshaelften?.[1]) : <span className="text-gray-400 dark:text-gray-500">—</span>}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.solcast_tageshaelften?.[1])}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono text-gray-400 dark:text-gray-500`}>—</td>}
              <td className={ZELLE}></td>
            </tr>
            <tr className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} font-medium text-gray-900 dark:text-white`}>Übermorgen</td>
              <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.openmeteo_uebermorgen_kwh)}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono ${eedcKlasse(hasEedc)}`}>{hasEedc ? fmtKwh(data.eedc_uebermorgen_kwh) : '—'}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.solcast_uebermorgen_kwh)}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono`}>{fmtKwh(data.sfml_uebermorgen_kwh)}</td>}
              <td className={`${ZELLE} text-right text-gray-400 dark:text-gray-500`}>—</td>
            </tr>
            <tr>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-gray-400 dark:text-gray-500`}>↳ VM / NM</td>
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.openmeteo_tageshaelften?.[2])}</td>
              <td className={ZELLE} aria-hidden="true" />
              <td className={`${ZELLE} text-right font-mono text-gray-500`}>{hasEedc ? fmtVmNm(data.eedc_tageshaelften?.[2]) : <span className="text-gray-400 dark:text-gray-500">—</span>}</td>
              <td className={ZELLE} aria-hidden="true" />
              {hasSolcast && <td className={`${ZELLE} text-right font-mono text-gray-500`}>{fmtVmNm(data.solcast_tageshaelften?.[2])}</td>}
              {hasSolcast && <td className={ZELLE} aria-hidden="true" />}
              {hasSfml && <td className={`${ZELLE} text-right font-mono text-gray-400 dark:text-gray-500`}>—</td>}
              <td className={ZELLE}></td>
            </tr>
          </TableBody>
        </Table>
      </TabelleAbSm>
    </Card>
  )
}

export function PvgStatusHinweise({ vm, parkbar }: {
  vm: PrognoseVergleichVM
  /** v4: parkbar umhüllen (Chip-id/-titel). IST-Sicht ruft ohne Prop → DOM-gleich. */
  parkbar?: { id: string; titel: string }
}) {
  const { data, genauigkeit } = vm
  if (!data) return null
  const hasEedc = data.eedc_lernfaktor !== null || data.eedc_heute_kwh !== null
  const zeigeSolcast = !!(data.solcast_status && data.solcast_status !== 'ok' && data.solcast_hinweis)
  // D17-15/R17-5: kein Inhalt → nichts rendern (kein leerer parkbarer Rahmen).
  if (!zeigeSolcast && hasEedc) return null
  const inhalt = (
    <>
      {zeigeSolcast && (
        <div className={`rounded-lg p-4 text-sm ${data.solcast_status === 'tageslimit' ? 'bg-amber-50 dark:bg-amber-900/20 text-amber-800 dark:text-amber-200' : 'bg-blue-50 dark:bg-blue-900/20 text-blue-800 dark:text-blue-200'}`}>{data.solcast_hinweis}</div>
      )}
      {!hasEedc && (() => {
        const usableDays = (genauigkeit?.tage ?? []).filter(t => t.openmeteo_kwh != null && t.openmeteo_kwh > 0 && t.ist_kwh != null && t.ist_kwh > 0.5).length
        const fehlend = Math.max(0, 7 - usableDays)
        return (
          <div className="rounded-lg p-4 text-sm bg-blue-50 dark:bg-blue-900/20 text-blue-800 dark:text-blue-200">
            eedc-Prognose nicht verfügbar — benötigt mindestens 7 Tage mit IST-Ertragsdaten, um den Lernfaktor (Verhältnis IST/Prognose) zu berechnen
            {' '}(<strong>{usableDays} von 7 Tagen</strong>{fehlend > 0 ? `, noch ${fehlend} Tag${fehlend === 1 ? '' : 'e'}` : ''}).
            Der Lernfaktor kalibriert die OpenMeteo-Prognose anlagenspezifisch und gleicht systematische Abweichungen (Verschattung, Ausrichtung, Alterung) aus.
          </div>
        )
      })()}
    </>
  )
  return parkbar ? <Parkbar id={parkbar.id} titel={parkbar.titel}>{inhalt}</Parkbar> : inhalt
}

export function PvgLernfaktorO12({ vm }: { vm: PrognoseVergleichVM }) {
  const { data } = vm
  if (!data || data.eedc_lernfaktor_o12 == null) return null
  return (
    <Card>
      <h3 className="text-base font-semibold text-gray-900 dark:text-white mb-2 flex items-center gap-2">
        <BarChart3 className="h-4 w-4 text-orange-500" />Lernfaktor — Doppel-Variante O1+O2
      </h3>
      <div className="text-xs text-gray-500 dark:text-gray-400 mb-3">
        Trim-Mean (entfernt Ausreißer-Tage durch Sensor-Aussetzer) + Recency-Boost (gewichtet die letzten 30 Tage stärker). Läuft parallel zum Live-Faktor — eine Aktivierung als Default erfolgt erst nach mehrwöchiger Beobachtung.
      </div>
      <div className="grid grid-cols-2 gap-3 text-sm">
        <div><div className="text-xs text-gray-500 dark:text-gray-400">Live (Legacy)</div><div className="font-mono text-base font-semibold">{data.eedc_lernfaktor != null ? fmtZahl(data.eedc_lernfaktor, 3) : '—'}</div></div>
        <div><div className="text-xs text-gray-500 dark:text-gray-400">O1+O2</div><div className="font-mono text-base font-semibold">{fmtZahl(data.eedc_lernfaktor_o12, 3)}</div></div>
      </div>
      {data.eedc_lernfaktor_o12_delta_pct != null && (
        <div className="mt-2 text-xs">Δ{' '}
          <span className={Math.abs(data.eedc_lernfaktor_o12_delta_pct) < 0.5 ? 'text-gray-500' : data.eedc_lernfaktor_o12_delta_pct > 0 ? 'text-green-600' : 'text-red-600'}>
            {data.eedc_lernfaktor_o12_delta_pct >= 0 ? '+' : ''}{fmtZahl(data.eedc_lernfaktor_o12_delta_pct, 2)} %
          </span>{' '}<span className="text-gray-400 dark:text-gray-500">(O12 vs Legacy)</span>
        </div>
      )}
    </Card>
  )
}

export function PvgStratifizierung({ vm }: { vm: PrognoseVergleichVM }) {
  const { stratifizierung } = vm
  if (!stratifizierung) return null
  if (stratifizierung.stunden_klassifiziert > 0) {
    return (
      <Card>
        <h3 className="text-base font-semibold text-gray-900 dark:text-white mb-2 flex items-center gap-2"><Cloud className="h-4 w-4 text-gray-500" />Wetter-Stratifizierung</h3>
        <div className="text-xs text-gray-500 dark:text-gray-400 mb-3">
          Stündliche Day-Ahead-Genauigkeit pro Wetter-Klasse, letzte {stratifizierung.tage_zeitraum} Tage, {stratifizierung.stunden_klassifiziert} Tageslicht-Stunden. MAPE = Streuung, MPE = systematischer Bias (positiv = IST &gt; Prognose).
        </div>
        {/* tabelle-allow: Kennzahlen-Mini-Tabelle (max. 3 Zeilen klar/diffus/wechselhaft),
            kein Datensatz-Raster. Höhenfenster/sticky-Kopf greifen nie, eigene text-xs-Dichte
            bewusst — Regel-T-Sonderfall (Gernot 2026-07-10, KONZEPT-TABELLEN-SOT §6b.8). */}
        <table className="w-full text-xs">
          <thead><tr className="border-b border-gray-200 dark:border-gray-700">
            <th className="text-left py-1 pr-2 font-medium text-gray-500">Klasse</th>
            <th className="text-right py-1 px-2 font-medium text-gray-500">n</th>
            <th className="text-right py-1 px-2 font-medium text-gray-500">MAPE %</th>
            <th className="text-right py-1 pl-2 font-medium text-gray-500">MPE %</th>
          </tr></thead>
          <tbody>
            {(['klar', 'diffus', 'wechselhaft'] as Wetterklasse[]).map(k => {
              const e = stratifizierung.pro_klasse[k]
              if (!e || e.stunden_count === 0) return null
              return (
                <tr key={k} className="border-b border-gray-100 dark:border-gray-800">
                  <td className="py-1 pr-2 capitalize">{k}</td>
                  <td className="py-1 px-2 text-right font-mono">{e.stunden_count}</td>
                  <td className="py-1 px-2 text-right font-mono">{e.mae_pct != null ? fmtZahl(e.mae_pct, 1) : '—'}</td>
                  <td className="py-1 pl-2 text-right font-mono">{e.mbe_pct != null ? fmtZahl(e.mbe_pct, 1) : '—'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {vm.backfillResult && <div className="mt-3 text-xs text-green-700 dark:text-green-400">✓ Wetter-Historie nachgeladen: {vm.backfillResult}</div>}
      </Card>
    )
  }
  if (stratifizierung.tage_ohne_wetter > 0 || stratifizierung.tep_tage_ohne_wetter > 0) {
    return (
      <Card>
        <h3 className="text-base font-semibold text-gray-900 dark:text-white mb-2 flex items-center gap-2"><Cloud className="h-4 w-4 text-gray-500" />Wetter-Stratifizierung</h3>
        <div className="text-xs text-gray-500 dark:text-gray-400 mb-3">
          Wetter-Historie (Bewölkung, Niederschlag, WMO-Code) für {Math.max(stratifizierung.tage_ohne_wetter, stratifizierung.tep_tage_ohne_wetter)} Tage noch nicht geladen. eedc kann sie kostenlos aus dem Open-Meteo-Archiv nachholen. {stratifizierung.tage_mit_prognose > 0 ? (<>Danach zeigt diese Card MAPE/MPE getrennt nach <em>klar</em>, <em>diffus</em> und <em>wechselhaft</em>.</>) : (<>Solange noch keine Day-Ahead-Stundenprofile gespeichert sind, bleibt die Stratifizierungs-Tabelle leer — die Wetter-Daten dienen dann der Vorbereitung für das stündliche Korrekturprofil (Päckchen 2).</>)}
        </div>
        {/* B15: Aktions-Button → Button-SoT (primary; das frühere bg-blue-600 war
            eine lokale Improvisation neben dem primary-Kanon). */}
        <Button type="button" variant="primary" size="sm" onClick={vm.handleWetterBackfill} loading={vm.backfillRunning}>
          {vm.backfillRunning ? 'Lädt Wetter-Historie…' : 'Wetter-Historie nachladen (2 Jahre)'}
        </Button>
        {/* D11-9(a)/R12 (Gernot): Status-Zeile IMMER rendern — vorher (kein Ergebnis)
            ein neutraler Zustands-Hinweis, nach dem Klick Ergebnis/Fehler im selben Slot.
            So entsteht beim Erst-Klick kein „Zucken" (0→1 Zeile) mehr. */}
        <div className="mt-3 text-xs">
          {vm.backfillError
            ? <span className="text-red-600 dark:text-red-400">Fehler: {vm.backfillError}</span>
            : vm.backfillResult
              ? <span className="text-green-700 dark:text-green-400">✓ {vm.backfillResult}</span>
              : <span className="text-gray-500 dark:text-gray-400">Nachladen empfohlen — die fehlenden Tage werden kostenlos aus dem Open-Meteo-Archiv geholt.</span>}
        </div>
      </Card>
    )
  }
  return null
}

export function PvgHeatmap({ vm }: { vm: PrognoseVergleichVM }) {
  return <KorrekturprofilHeatmapCard anlageId={vm.anlageId} />
}

// ── N-782: Zeitpunkt des Genauigkeits-Trackings ───────────────────────────────
const ZEITPUNKT_OPTIONEN: { key: GenauigkeitsZeitpunkt; label: string }[] = [
  { key: 'day_ahead', label: 'Day-Ahead' },
  { key: 'mittag', label: 'Mittag' },
  { key: 'abend', label: 'Abend' },
]
const ZEITPUNKT_HINWEIS =
  'Day-Ahead = Stand in der Nacht: eedc, OpenMeteo und Solcast bis 00:45; SFML beim ersten Aufruf der Live-Sicht, ' +
  'ebenso Solcast an Tagen vor dem Update auf diese Version · Mittag = der Stand um 12 Uhr (erster Lauf bis 12:45): ' +
  'eedc nachgeführt aus dem gemessenen Vormittag, Solcast nachgeführt per Satellit, OpenMeteo der Modelllauf · ' +
  'Abend = nach Sonnenuntergang eingefrorener Stand; Solcast führt seinen Tageswert tagsüber per Satellit nach.'

/** Päckchen CC: Anzeigename der Quellen in der Empfehlung (die Wahl selbst trifft das Backend). */
const QUELLEN_NAME: Record<'eedc' | 'openmeteo' | 'solcast', string> = { eedc: 'eedc', openmeteo: 'OpenMeteo', solcast: 'Solcast' }

/** Päckchen CC (Quellen-Empfehlung): ein Satz unter den Kennzahlen — welche Quelle zu diesem Zeitpunkt am besten trifft. */
function PvgQuellenEmpfehlung({ genauigkeit, zeitpunkt }: { genauigkeit: GenauigkeitsResponse; zeitpunkt: GenauigkeitsZeitpunkt }) {
  const beste = genauigkeit.beste_quelle
  const mae = genauigkeit.beste_quelle_mae_prozent
  if (!beste || mae == null) return null
  const eedcMae = genauigkeit.eedc_mae_prozent
  const vergleich = beste !== 'eedc' && eedcMae != null ? ` gegen eedc ${fmtZahl(eedcMae, 1)} %` : ''
  const wahlSatz = beste === 'solcast' && genauigkeit.prognose_quelle !== 'solcast'
    ? ' Solcast kann unter Einstellungen → Stammdaten → Anlage («PV-Prognose-Quelle») gewählt werden.'
    : ''
  return (
    <p className="text-xs text-gray-600 dark:text-gray-400 mb-3">
      Zum Zeitpunkt {ZEITPUNKT_LABEL[zeitpunkt]} trifft an dieser Anlage <strong>{QUELLEN_NAME[beste]}</strong> am besten
      {' '}(MAPE {fmtZahl(mae, 1)} %{vergleich}).{wahlSatz}
    </p>
  )
}

/** Päckchen CC: Kopfzeile des Wächters «Korrektur nur, wenn sie hilft» — nur, wenn die Korrektur ausgesetzt ist. */
function PvgKorrekturAusgesetzt({ genauigkeit }: { genauigkeit: GenauigkeitsResponse }) {
  const k = genauigkeit.korrektur_status
  if (!k?.ausgesetzt) return null
  const maeText = k.mae_kaskade_prozent != null && k.mae_roh_prozent != null
    ? ` (MAPE ${fmtZahl(k.mae_kaskade_prozent, 1)} % gegen ${fmtZahl(k.mae_roh_prozent, 1)} %)`
    : ''
  return (
    <p className="text-xs text-amber-700 dark:text-amber-400 mb-3">
      Korrektur ausgesetzt — die letzten 30 Tage war die Korrektur schlechter als OpenMeteo roh{maeText}; eedc zeigt bis
      auf Weiteres den Rohwert.
    </p>
  )
}

/** Eine Prognose ohne aufgezeichneten Stand — gedimmt, damit sie nicht wie 0 gelesen wird. */
function NichtErhoben() {
  return <span className="font-sans text-[10px] text-gray-400 dark:text-gray-500">nicht erhoben</span>
}

export function PvgGenauigkeitsTracking({ vm }: { vm: PrognoseVergleichVM }) {
  const { genauigkeit } = vm
  if (!genauigkeit || genauigkeit.anzahl_tage === 0) return null
  // Dieselben Quellen-Flags wie die zwei Tabellen weiter oben — ohne sie
  // fluchtet diese Tabelle nur zufällig (rapahl, PN 16.08.2026).
  const hasSolcast = vm.data?.solcast_verfuegbar === true
  const hasSfml = vm.data?.sfml_verfuegbar === true
  return (
    <Card>
      <div className="flex items-center justify-between flex-wrap gap-3 mb-4">
        {/* D19-1 (detlan): Kopf zeigt das GEWÄHLTE Fenster; weicht die Datenlage ab,
            steht das ehrlich daneben (vorher: Kopf = Backend-anzahl_tage → „7 T"
            gewählt, aber „(letzte 1 Tage)" — drei widersprüchliche Zeitangaben). */}
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white">Genauigkeits-Tracking <span className="text-sm font-normal text-gray-500 ml-2">(letzte {vm.genauigkeitsTage} Tage{genauigkeit.anzahl_tage < vm.genauigkeitsTage ? ` · ${genauigkeit.anzahl_tage} ${genauigkeit.anzahl_tage === 1 ? 'Tag' : 'Tage'} mit Daten` : ''})</span></h3>
        {/* D14-19 (detLAN #107 v7): Controls umbruchfähig + Gruppen shrink-0 — vorher
            klemmte das `overflow-hidden` der Toggle-Gruppe „Diagnostisch" auf
            „Diagnost" und die Ausreißer-Checkbox lief mobil rechts aus dem Bild. */}
        <div className="flex flex-wrap items-center gap-3">
          {/* B15/S4: 1-aus-N-Umschalter → SegmentControl-SoT (löst zwei handgebaute
              Pillen-Gruppen ab); Ausreißer-Filter → Checkbox-SoT. */}
          <SegmentControl
            ariaLabel="Zeitraum (Tage)" size="sm"
            optionen={([7, 10, 30] as const).map((t) => ({ key: String(t), label: `${t} T` }))}
            value={String(vm.genauigkeitsTage)}
            onChange={(k) => vm.setGenauigkeitsTage(Number(k) as 7 | 10 | 30)}
          />
          <SegmentControl
            ariaLabel="Darstellung" size="sm"
            optionen={[{ key: 'kompakt', label: 'Kompakt' }, { key: 'diagnostisch', label: 'Diagnostisch' }]}
            value={vm.genauigkeitsModus}
            onChange={(k) => vm.setGenauigkeitsModus(k as 'kompakt' | 'diagnostisch')}
          />
          {/* N-782: welcher Prognosestand je Quelle verglichen wird — Day-Ahead
              vergleicht gleich lange Vorlaufzeiten (Standard). */}
          <SegmentControl
            ariaLabel="Zeitpunkt" size="sm"
            optionen={ZEITPUNKT_OPTIONEN}
            value={vm.genauigkeitsZeitpunkt}
            onChange={(k) => vm.setGenauigkeitsZeitpunkt(k as GenauigkeitsZeitpunkt)}
          />
          <SimpleTooltip text={`Ausreißer = Tage, an denen eine Quelle > ${fmtZahl(genauigkeit.ausreisser_schwelle_prozent ?? 50, 0)} % daneben lag (z. B. Sensor-Aussetzer). Standardmäßig bleiben sie in der Statistik — gerade Schlechtprognose-Tage haben Erkenntniswert. Hier optional ausblenden.`}>
            <span className={`inline-block select-none ${(genauigkeit.anzahl_ausreisser ?? 0) === 0 ? 'opacity-50' : ''}`}>
              <Checkbox
                checked={vm.ausreisserAusblenden}
                onChange={(e) => vm.setAusreisserAusblenden(e.target.checked)}
                label={<span className="text-xs text-gray-600 dark:text-gray-400">Ausreißer ausblenden{(genauigkeit.anzahl_ausreisser ?? 0) > 0 ? ` (${genauigkeit.anzahl_ausreisser})` : ''}</span>}
              />
            </span>
          </SimpleTooltip>
        </div>
      </div>
      <PvgKorrekturAusgesetzt genauigkeit={genauigkeit} />
      <p className="text-xs text-gray-500 dark:text-gray-400 -mt-2 mb-3">{ZEITPUNKT_HINWEIS}</p>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
        {vm.genauigkeitsModus === 'kompakt' ? (
          <>
            <MaeMbeCard label="OpenMeteo" mae={genauigkeit.openmeteo_mae_prozent} mbe={genauigkeit.openmeteo_mbe_prozent} color={Q.openmeteo} />
            <MaeMbeCard label="eedc" mae={genauigkeit.eedc_mae_prozent} mbe={genauigkeit.eedc_mbe_prozent} color={Q.eedc} />
            <MaeMbeCard label="Solcast" mae={genauigkeit.solcast_mae_prozent} mbe={genauigkeit.solcast_mbe_prozent} color={Q.solcast} />
          </>
        ) : (
          <>
            <AsymmetrieCard label="OpenMeteo" asym={genauigkeit.openmeteo_asymmetrie} color={Q.openmeteo} />
            <AsymmetrieCard label="eedc" asym={genauigkeit.eedc_asymmetrie} color={Q.eedc} />
            <AsymmetrieCard label="Solcast" asym={genauigkeit.solcast_asymmetrie} color={Q.solcast} />
          </>
        )}
      </div>
      <PvgQuellenEmpfehlung genauigkeit={genauigkeit} zeitpunkt={vm.genauigkeitsZeitpunkt} />
      <div className="text-xs text-gray-500 dark:text-gray-400 mb-2">
        MAPE/Bias oben über {genauigkeit.anzahl_tage} {genauigkeit.anzahl_tage === 1 ? 'Tag' : 'Tage'} mit Daten{vm.ausreisserAusblenden && (genauigkeit.anzahl_ausreisser ?? 0) > 0 ? ` (ohne ${genauigkeit.anzahl_ausreisser} Ausreißer)` : ''} · Tabelle unten: {Math.min(7, genauigkeit.tage.length) === 1 ? 'letzter Tag' : `letzte ${Math.min(7, genauigkeit.tage.length)} Tage`}
      </div>
      <MobilKarten>
        {genauigkeit.tage.slice(-7).reverse().map((tag) => {
          const ausgeschlossen = vm.ausreisserAusblenden && tag.ist_ausreisser
          const quellen: { label: string; klasse: string; wert: number | null }[] = [
            { label: 'OpenMeteo', klasse: Q.openmeteo, wert: tag.openmeteo_kwh },
            { label: 'eedc', klasse: Q.eedc, wert: tag.eedc_kwh },
            { label: 'Solcast', klasse: Q.solcast, wert: tag.solcast_kwh },
          ]
          return (
            <MobilKarte
              key={tag.datum}
              rahmenKlasse={`${tag.ist_ausreisser ? 'border-l-2 border-l-amber-400 dark:border-l-amber-500' : ''} ${ausgeschlossen ? 'opacity-40' : ''}`}
              titel={
                <>
                  {formatDatum(tag.datum)}
                  {tag.ist_ausreisser && <span className="ml-1 text-amber-500 text-[10px]">⚠</span>}
                </>
              }
              kopfWert={
                <span className={`font-mono font-semibold tabular-nums ${Q.ist}`}>
                  IST {tag.ist_kwh !== null ? fmtZahl(tag.ist_kwh, 1) : '—'}
                </span>
              }
              zeilen={quellen.map((q) => ({
                label: q.label,
                klasse: q.klasse,
                wert: q.wert !== null ? fmtZahl(q.wert, 1) : <NichtErhoben />,
                zusatz: q.wert !== null && tag.ist_kwh !== null
                  ? <Abweichung prognose={q.wert} ist={tag.ist_kwh} gemessen stellen={1} />
                  : null,
              }))}
            />
          )
        })}
      </MobilKarten>
      <TabelleAbSm>
        <Table className="table-fixed">
          <PrognoseColgroup hasSolcast={hasSolcast} hasSfml={hasSfml} />
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700">
              {/* Platzhalter der Wetter-Spalte — hält die Flucht mit dem
                  Stundenvergleich und dem 7-Tage-Vergleich (SoT-Plan oben). */}
              <th className={KOPF_ZELLE} aria-hidden="true" />
              <th className={`${KOPF_ZELLE} text-left text-gray-500`}>Datum</th>
              <th className={`${KOPF_ZELLE} text-right ${Q.openmeteo}`}>OpenMeteo</th>
              <AbweichungKopf quelle="OpenMeteo" klasse={Q.openmeteo} />
              <th className={`${KOPF_ZELLE} text-right ${Q.eedc}`}>
                <SimpleTooltip text="eedc = die Prognose, die eedc an dem Tag angezeigt hat (Korrekturprofil-Kaskade) — zum gewählten Zeitpunkt"><span>eedc</span></SimpleTooltip>
              </th>
              <AbweichungKopf quelle="eedc" klasse={Q.eedc} />
              {hasSolcast && <th className={`${KOPF_ZELLE} text-right ${Q.solcast}`}>Solcast</th>}
              {hasSolcast && <AbweichungKopf quelle="Solcast" klasse={Q.solcast} />}
              {hasSfml && <th className={`${KOPF_ZELLE} text-right ${Q.sfml}`}>SFML</th>}
              <th className={`${KOPF_ZELLE} text-right ${Q.ist}`}>IST</th>
            </tr>
          </TableHead>
          <TableBody>
            {genauigkeit.tage.slice(-7).reverse().map((tag) => {
              const ausgeschlossen = vm.ausreisserAusblenden && tag.ist_ausreisser
              return (
                <tr key={tag.datum} className={`border-b border-gray-100 dark:border-gray-800 ${tag.ist_ausreisser ? 'border-l-2 border-l-amber-400 dark:border-l-amber-500' : ''} ${ausgeschlossen ? 'opacity-40' : ''}`}>
                  <td className={ZELLE} aria-hidden="true" />
                  <td className={`${ZELLE} text-gray-900 dark:text-white`}>
                    {formatDatum(tag.datum)}
                    {tag.ist_ausreisser && (<SimpleTooltip text={ausgeschlossen ? 'Ausreißer — aus MAPE/Bias ausgeschlossen' : 'Ausreißer — große Abweichung, bleibt in der Statistik'}><span className="ml-1 text-amber-500 text-[10px]">⚠</span></SimpleTooltip>)}
                  </td>
                  {/* N-782: ohne aufgezeichneten Stand «nicht erhoben» (gedimmt), nie ein Strich, der wie 0 aussieht. */}
                  <PvgPrognoseZelle wert={tag.openmeteo_kwh} ist={tag.ist_kwh} stellen={1} leerText={<NichtErhoben />} />
                  <PvgPrognoseZelle wert={tag.eedc_kwh} ist={tag.ist_kwh} stellen={1} leerText={<NichtErhoben />} />
                  {hasSolcast && <PvgPrognoseZelle wert={tag.solcast_kwh} ist={tag.ist_kwh} stellen={1} leerText={<NichtErhoben />} />}
                  {/* ⚠ NICHT `PvgPrognoseZelle`: die rendert ZWEI Zellen (Wert +
                      Abweichung), und SFML hat im Spaltenplan nur EINE
                      (`if (hasSfml) gewichte.push(G.wert)` — anders als eedc und
                      Solcast, die je eine Abweichungsspalte tragen). Der erste
                      Anlauf hat genau das übersehen; die Spaltenflucht-Probe hat
                      es gefangen („11 Zellen statt 10"). */}
                  {hasSfml && <PvgWertZelle wert={tag.sfml_kwh ?? null} klasse={Q.sfml} stellen={1} />}
                  <td className={`${ZELLE} text-right font-mono font-semibold text-green-600 dark:text-green-400`}>{tag.ist_kwh !== null ? fmtZahl(tag.ist_kwh, 1) : '—'}</td>
                </tr>
              )
            })}
          </TableBody>
        </Table>
      </TabelleAbSm>
    </Card>
  )
}

// ════ BLOCK ⑤ — Profil ═════════════════════════════════════════════════════════
export function PvgStundenprofil({ vm }: { vm: PrognoseVergleichVM }) {
  const achsen = useChartTheme()
  const legende = useLegendenToggle()
  const { data } = vm
  if (!data) return null
  const hasSolcast = data.solcast_verfuegbar
  const hasEedc = data.eedc_lernfaktor !== null || data.eedc_heute_kwh !== null
  const hasSfml = data.sfml_verfuegbar === true
  const visibleChartData = sichtbareStunden(chartDatenVon(data))
  return (
    <Card>
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">Tagesverlauf — Stundenprofil</h3>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={visibleChartData} margin={{ top: ACHSEN_MARGIN_TOP, right: 20, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} opacity={0.3} />
            <XAxis dataKey="stunde" {...xAchse()} tickFormatter={(v) => v.replace(':00', '')} padding={{ left: 8, right: 8 }} /* achsen-allow: Zeit-/Kategorie-Achse */ />
            <YAxis {...yAchse(false)} tickFormatter={achsenTick} label={achsenEinheit('kW')} />
            <Tooltip content={<StundenTooltip hasEedc={hasEedc} />} />
            {/* Roh- und Korrektur-Kurve müssen in der Legende unterscheidbar
                sein (Backlog-Beifang R21-1). „×Faktor" stand hier noch aus der
                Zeit des reinen Skalars; korrigiert wird längst pro Stunden-Slot
                (Korrekturprofil-Kaskade) — der Skalar ist nur noch Fallback. */}
            <Legend content={<ChartLegende onItemClick={legende.onItemClick} formatter={(v) => ({ ist: 'IST', eedc: 'eedc (kalibriert)', solcast: 'Solcast', openmeteo: 'OpenMeteo (roh)', sfml: 'SFML (gewählte Quelle)' }[v] || v)} />} />
            {data.aktuelle_stunde !== null && (<ReferenceLine x={`${data.aktuelle_stunde}:00`} stroke={achsen.referenz} strokeDasharray="3 3" label={{ value: 'Jetzt', position: 'top', fontSize: 10, fill: achsen.achse }} />)}
            <Area dataKey="ist" stroke={PROGNOSE_QUELLEN_COLORS.ist} fill={PROGNOSE_QUELLEN_COLORS.ist} fillOpacity={0.3} strokeWidth={2} dot={false} name="ist" connectNulls={false} hide={legende.istVersteckt('ist')} />
            {hasSfml && <Line dataKey="sfml" stroke={PROGNOSE_QUELLEN_COLORS.sfml} strokeWidth={2} strokeDasharray={PROGNOSE_DASH} dot={false} name="sfml" connectNulls={false} hide={legende.istVersteckt('sfml')} />}
            {hasSolcast && <Line dataKey="solcast" stroke={PROGNOSE_QUELLEN_COLORS.solcast} strokeWidth={2} strokeDasharray={PROGNOSE_DASH} dot={false} name="solcast" hide={legende.istVersteckt('solcast')} />}
            {hasEedc && <Line dataKey="eedc" stroke={PROGNOSE_QUELLEN_COLORS.eedc} strokeWidth={2} strokeDasharray={PROGNOSE_DASH} dot={false} name="eedc" hide={legende.istVersteckt('eedc')} />}
            <Line dataKey="openmeteo" stroke={PROGNOSE_QUELLEN_COLORS.openmeteo} strokeWidth={1.5} strokeDasharray={PROGNOSE_DASH} dot={false} name="openmeteo" hide={legende.istVersteckt('openmeteo')} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </Card>
  )
}
