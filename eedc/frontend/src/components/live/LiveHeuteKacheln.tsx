/**
 * LiveHeuteKacheln — die „Heute"-Tageswerte des Live-Dashboards (Live-KPI-Strip).
 *
 * Aus `pages/LiveDashboard.tsx` extrahiert (IA-V4 A.3): EINE Code-Wahrheit für
 * IST-Live (rechte Sidebar) UND `v4/CockpitLiveV4` (rechte 1/3-Spalte). Bewusst
 * das kompakte 2-Spalten-Micro-Tile-Grid (kein KpiStrip — dessen 248px-Mindest-
 * breite würde die 1/3-Spalte zu hoch machen und die „auf einen Blick"-Balance
 * mit dem Energiefluss-SVG brechen). „Live-KPI-Strip" (KONZEPT Z.76) = Rolle,
 * nicht KPICard-Geometrie.
 *
 * Reihenfolge nach Energiebilanz (#157 detLAN):
 *   Quellen:    PV + Batterie-Entladung      → Σ Eigenverbrauch
 *   Verbrauch:  PV + Netzbezug + Entladung − Einspeisung − Ladung → Gesamtverbrauch
 *   Einspeisung als PV-Überschuss separat am Ende.
 *
 * Teil 2u «Netzstrom über den Speicher» (Gernot 26.11.2026): Eigenverbrauch, Gesamtverbrauch, Autarkie und
 * Eigenverbrauchsquote rechnet das Backend (Layer); mit Netzlade-Zähler ist Netzstrom aus dem Speicher kein
 * Eigenverbrauch — der Posten steht im Rechenweg, wenn er > 0 ist. Der Client rechnet nichts.
 */
import { Info } from 'lucide-react'
import type { LiveDashboardResponse } from '../../api/liveDashboard'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { fmtZahl } from '../../lib'

export default function LiveHeuteKacheln({ data }: { data: LiveDashboardResponse }) {
  if (data.heute_pv_kwh === null && data.heute_einspeisung_kwh === null && data.heute_netzbezug_kwh === null) {
    return null
  }
  const netzstrom = data.heute_netzstrom_ueber_speicher_kwh ?? 0
  const evText = netzstrom > 0
    ? `Selbst genutzter PV-Strom: Direktverbrauch + PV-Anteil der Batterieentladung. Nicht darin: Netzstrom über den Speicher ${fmtZahl(netzstrom, 1)} kWh`
    : 'Selbst genutzter PV-Strom (Direktverbrauch + Batterieentladung)'
  const gesamtText = 'Gesamtverbrauch = PV-Erzeugung + Netzbezug + Batterie-Entladung − Einspeisung − Batterie-Ladung'
    + (netzstrom > 0 ? ` | davon Netzstrom über den Speicher ${fmtZahl(netzstrom, 1)} kWh` : '')
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">Heute</h3>
      <div className="grid grid-cols-2 gap-2">
        {data.heute_pv_kwh !== null && (
          <div className="bg-amber-50 dark:bg-amber-900/20 rounded-lg px-3 py-2"
               title={data.gestern_pv_kwh !== null ? `Gestern: ${fmtZahl(data.gestern_pv_kwh, 1)} kWh` : undefined}>
            <div className="text-xs text-gray-500 dark:text-gray-400">PV-Erzeugung</div>
            <div className="text-lg font-bold text-amber-600 dark:text-amber-400">{fmtZahl(data.heute_pv_kwh, 1)}<span className="text-xs font-normal ml-0.5">kWh</span></div>
          </div>
        )}
        {/* Batterie heute (Ladung/Entladung) */}
        {(() => {
          const komp = data.heute_kwh_pro_komponente
          if (!komp) return null
          let ladung = 0, entladung = 0, found = false
          for (const [k, v] of Object.entries(komp)) {
            if (k.endsWith('_ladung') && k.startsWith('batterie_')) { ladung += v; found = true }
            if (k.endsWith('_entladung') && k.startsWith('batterie_')) { entladung += v; found = true }
          }
          if (!found) return null
          return (
            <div className="bg-teal-50 dark:bg-teal-900/20 rounded-lg px-3 py-2"
                 title={`Batterie heute\nLadung: ${fmtZahl(ladung, 1)} kWh\nEntladung: ${fmtZahl(entladung, 1)} kWh`}>
              <div className="text-xs text-gray-500 dark:text-gray-400">Batterie</div>
              <div className="text-lg font-bold text-teal-600 dark:text-teal-400">
                <span title="Ladung (in den Speicher)">&#9660;{fmtZahl(ladung, 1)}</span>
                <span className="text-gray-400 dark:text-gray-500 mx-0.5">/</span>
                <span title="Entladung (aus dem Speicher)">&#9650;{fmtZahl(entladung, 1)}</span>
                <span className="text-xs font-normal ml-0.5">kWh</span>
              </div>
            </div>
          )
        })()}
        {data.heute_eigenverbrauch_kwh !== null && (
          <div className="bg-violet-50 dark:bg-violet-900/20 rounded-lg px-3 py-2">
            <div className="text-xs text-gray-500 dark:text-gray-400">Eigenverbrauch <SimpleTooltip text={`${evText}${data.gestern_eigenverbrauch_kwh !== null ? ` | Gestern: ${fmtZahl(data.gestern_eigenverbrauch_kwh, 1)} kWh` : ''}`}><Info className="inline w-3 h-3 opacity-50 cursor-help" /></SimpleTooltip></div>
            <div className="text-lg font-bold text-violet-600 dark:text-violet-400">{fmtZahl(data.heute_eigenverbrauch_kwh, 1)}<span className="text-xs font-normal ml-0.5">kWh</span></div>
          </div>
        )}
        {data.heute_netzbezug_kwh !== null && (
          <div className="bg-red-50 dark:bg-red-900/20 rounded-lg px-3 py-2">
            <div className="text-xs text-gray-500 dark:text-gray-400">Netzbezug <SimpleTooltip text={`Strom der aus dem Netz bezogen wird (nicht durch PV gedeckt)${data.gestern_netzbezug_kwh !== null ? ` | Gestern: ${fmtZahl(data.gestern_netzbezug_kwh, 1)} kWh` : ''}`}><Info className="inline w-3 h-3 opacity-50 cursor-help" /></SimpleTooltip></div>
            <div className="text-lg font-bold text-red-600 dark:text-red-400">{fmtZahl(data.heute_netzbezug_kwh, 1)}<span className="text-xs font-normal ml-0.5">kWh</span></div>
          </div>
        )}
        {/* Gesamtverbrauch heute (Backend-Layer; N-603: kein „Hausverbrauch" mehr) */}
        {data.heute_kwh_pro_komponente?.haushalt != null && (
          <div className="bg-indigo-50 dark:bg-indigo-900/20 rounded-lg px-3 py-2">
            <div className="text-xs text-gray-500 dark:text-gray-400">Gesamtverbrauch <SimpleTooltip text={gesamtText}><Info className="inline w-3 h-3 opacity-50 cursor-help" /></SimpleTooltip></div>
            <div className="text-lg font-bold text-indigo-600 dark:text-indigo-400">{fmtZahl(data.heute_kwh_pro_komponente.haushalt, 1)}<span className="text-xs font-normal ml-0.5">kWh</span></div>
          </div>
        )}
        {/* Einspeisung als PV-Überschuss zum Schluss */}
        {data.heute_einspeisung_kwh !== null && (
          <div className="bg-emerald-50 dark:bg-emerald-900/20 rounded-lg px-3 py-2"
               title={`PV-Strom der ins Netz eingespeist wird${data.gestern_einspeisung_kwh !== null ? `\nGestern: ${fmtZahl(data.gestern_einspeisung_kwh, 1)} kWh` : ''}`}>
            <div className="text-xs text-gray-500 dark:text-gray-400">Einspeisung</div>
            <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400">{fmtZahl(data.heute_einspeisung_kwh, 1)}<span className="text-xs font-normal ml-0.5">kWh</span></div>
          </div>
        )}
      </div>
      {/* Autarkie + Eigenverbrauchsquote — Felder aus dem Backend (Teil 2u; bis dahin rechnete der Client sie) */}
      {(() => {
        const autarkie = data.heute_autarkie_prozent ?? null
        const evQuote = data.heute_eigenverbrauch_quote_prozent ?? null
        if (autarkie === null && evQuote === null) return null
        return (
          <div className="grid grid-cols-2 gap-2 mt-2">
            {autarkie !== null && (
              <div className="bg-emerald-50 dark:bg-emerald-900/20 rounded-lg px-3 py-1.5">
                <div className="text-xs text-gray-500 dark:text-gray-400">Autarkie</div>
                <div className="text-base font-bold text-emerald-600 dark:text-emerald-400">{fmtZahl(autarkie, 0)}{' '}<span className="text-xs font-normal">%</span></div>
              </div>
            )}
            {evQuote !== null && (
              <div className="bg-sky-50 dark:bg-sky-900/20 rounded-lg px-3 py-1.5">
                <div className="text-xs text-gray-500 dark:text-gray-400">Eigenverbrauch</div>
                <div className="text-base font-bold text-sky-600 dark:text-sky-400">{fmtZahl(evQuote, 0)}{' '}<span className="text-xs font-normal">%</span></div>
              </div>
            )}
          </div>
        )
      })()}
    </div>
  )
}
