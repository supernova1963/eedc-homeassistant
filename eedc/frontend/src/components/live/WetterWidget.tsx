/**
 * WetterWidget — Aktuelles Wetter + Stundenprognose + PV/Verbrauch-Chart.
 *
 * Breites Layout (volle Breite): Hero links, Stundenverlauf Mitte, KPI rechts.
 * Darunter: PV-Ertrag vs. gestapelter Verbrauch — IST (solid) + Prognose (dashed), volle 24h.
 *
 * **Zeitraster = Backward-Slots** (`lib/stundenSlot.ts`, #144/#297): Spalte `h`
 * trägt, was zwischen `h-1` und `h` passiert ist. Die Prognose kommt so schon
 * aus dem Backend (OpenMeteo-Stundenwert@`h` = Mittel der Stunde davor); die
 * IST-Kurve wird hier aus den 10-Minuten-Punkten des Tagesverlaufs auf
 * dasselbe Raster gelegt — die Punkte tragen ihren **Slot-Beginn**.
 */

import { useMemo, useState, useEffect } from 'react'
import { AreaChart, Area, XAxis, YAxis, ResponsiveContainer, Tooltip, ReferenceLine } from 'recharts'
import ChartTooltip from '../ui/ChartTooltip'
import SegmentControl from '../ui/SegmentControl'
import { Sun, Cloud, CloudRain, CloudSnow, CloudDrizzle, CloudFog, CloudLightning, Droplets, Thermometer, CloudSun, Zap, BatteryCharging } from 'lucide-react'
import type { LiveWetterResponse, TagesverlaufResponse } from '../../api/liveDashboard'
import { CHART_COLORS, COLORS, KATEGORIE_FARBEN, NICHT_ENERGIE_KATEGORIEN, xAchse, achsenEinheit, achsenTick, ACHSEN_MARGIN_TOP, fmtStundenDauer, fmtZahl, slotZeitspanne, slotAusIntervallStart, slotAusZeitpunkt, verbrauchsprofilBasis, pvPrognoseKwDerQuelle } from '../../lib'
import { useChartTheme } from '../../context/ThemeContext'
import { liesSpeicher, schreibeSpeicher } from '../../lib/browserSpeicher'
import { PROGNOSE_QUELLEN_NAME } from '../../lib/constants'

// Wetter-Symbol zu Lucide-Icon Mapping
function WetterIcon({ symbol, className = 'h-5 w-5' }: { symbol: string; className?: string }) {
  switch (symbol) {
    case 'sunny': return <Sun className={`${className} text-yellow-400`} />
    case 'mostly_sunny': return <CloudSun className={`${className} text-yellow-400`} />
    case 'partly_cloudy': return <CloudSun className={`${className} text-yellow-300`} />
    case 'cloudy': return <Cloud className={`${className} text-gray-400 dark:text-gray-500`} />
    case 'foggy': return <CloudFog className={`${className} text-gray-400 dark:text-gray-500`} />
    case 'drizzle': return <CloudDrizzle className={`${className} text-blue-300`} />
    case 'rainy':
    case 'showers': return <CloudRain className={`${className} text-blue-400`} />
    case 'snowy':
    case 'snow_showers': return <CloudSnow className={`${className} text-blue-200`} />
    case 'thunderstorm': return <CloudLightning className={`${className} text-purple-400`} />
    default: return <Cloud className={`${className} text-gray-400 dark:text-gray-500`} />
  }
}

/** Anzeigename der gewählten Prognosequelle (Quellenvermerk und Kopfzahl-Titel) — aus der einen Namensliste
 *  (`PROGNOSE_QUELLEN_NAME`, mit NoxCast; Stufe C4). */
function prognoseQuellenName(q: string): string {
  return PROGNOSE_QUELLEN_NAME[q] ?? q
}

// Verbrauchs-Kategorien für gestapeltes Chart
const VERBRAUCH_KATEGORIEN = [
  { key: 'haushalt', label: 'Restverbrauch', farbe: KATEGORIE_FARBEN.haushalt },
  { key: 'batterie_ladung', label: 'Speicher-Ladung', farbe: KATEGORIE_FARBEN.batterie },
  { key: 'wallbox', label: 'Wallbox', farbe: KATEGORIE_FARBEN.wallbox },
  { key: 'waermepumpe', label: 'Wärmepumpe', farbe: KATEGORIE_FARBEN.waermepumpe },
  { key: 'sonstige', label: 'Sonstige', farbe: KATEGORIE_FARBEN.sonstige },
] as const

interface WetterWidgetProps {
  wetter: LiveWetterResponse | null
  tagesverlauf?: TagesverlaufResponse | null
  loading?: boolean
  anlageId?: number | null
}

type ChartView = 'beides' | 'pv' | 'verbrauch'

export interface IstStundenWerte {
  pv: number
  haushalt: number
  batterie_ladung: number
  wallbox: number
  waermepumpe: number
  sonstige: number
  verbrauch_gesamt: number
}

/**
 * Prognose je Slot für das Chart: PV aus der gewählten Quelle
 * (`pvPrognoseKwDerQuelle`, N-761/#434 — die Kurve trägt dieselbe Quelle wie
 * Kopfzahl und Quellenvermerk), Verbrauch aus dem Verbrauchsprofil.
 * Exportiert als Probe der gezeichneten Reihe.
 */
export function prognoseStundenSlots(
  wetter: Pick<LiveWetterResponse, 'verbrauchsprofil' | 'prognose_quelle' | 'prognose_quelle_hat_profil'>,
): Record<number, { pv: number; verbrauch: number }> {
  const prognoseMap: Record<number, { pv: number; verbrauch: number }> = {}
  for (const v of wetter.verbrauchsprofil) {
    const h = parseInt(v.zeit.replace(':00', ''))
    prognoseMap[h] = { pv: pvPrognoseKwDerQuelle(wetter, v), verbrauch: v.verbrauch_kw }
  }
  return prognoseMap
}

/**
 * 10-Minuten-Punkte des Tagesverlaufs → mittlere Leistung je **Backward-Slot**
 * (`lib/stundenSlot.ts`): ein Punkt, der um `10:xx` beginnt, gehört in Slot 11
 * — denselben Slot, in dem die Prognose die Stunde 10:00–11:00 führt.
 *
 * Exportiert, weil genau diese Zuordnung der Regressionstest ist: sie war die
 * Stelle, an der die Live-Sicht eine Stunde neben der Prognose lag (PN 90106).
 * Der Slot 24 (letzte Tagesstunde) gehört bereits dem Folgetag und fällt raus.
 */
export function istStundenSlots(tagesverlauf: TagesverlaufResponse | null | undefined): {
  istDaten: Record<number, IstStundenWerte> | null
  vorhandeneKategorien: Set<string>
  serienKategorien: Set<string>
} {
  if (!tagesverlauf?.punkte?.length || !tagesverlauf?.serien?.length) {
    return { istDaten: null, vorhandeneKategorien: new Set<string>(), serienKategorien: new Set<string>() }
  }

  const pvKeys = tagesverlauf.serien
    .filter(s => s.kategorie === 'pv')
    .map(s => s.key)

  // Kategorien der Serien indexieren
  const keyKategorie: Record<string, string> = {}
  for (const s of tagesverlauf.serien) {
    keyKategorie[s.key] = s.kategorie
  }
  // E-Auto überspringen wenn Wallbox existiert (Wallbox misst bereits die Ladeleistung)
  const hasWallbox = tagesverlauf.serien.some(s => s.kategorie === 'wallbox')
  const skipKeys = new Set(
    tagesverlauf.serien
      .filter(s => s.kategorie === 'eauto' && hasWallbox)
      .map(s => s.key)
  )

  const kategorienGesehen = new Set<string>()
  const result: Record<number, IstStundenWerte> = {}

  // Stunden-Mittelwert über alle 10-Min-Slots (statt letzten Slot zu nehmen).
  // Konsistent mit der Mean-Konvention der Open-Meteo-Prognose im selben Chart.
  type StundenAcc = IstStundenWerte & { count: number }
  const accumulators: Record<number, StundenAcc> = {}

  for (const punkt of tagesverlauf.punkte) {
    // `zeit` ist der BEGINN des 10-Minuten-Intervalls → Backward-Slot = Stunde+1.
    const slot = slotAusIntervallStart(parseInt(punkt.zeit.split(':')[0]))
    if (slot > 23) continue  // letzte Tagesstunde → Slot 0 des Folgetags

    let pvSum = 0
    let haushalt = 0
    let batterie_ladung = 0
    let wallbox = 0
    let waermepumpe = 0
    let sonstige = 0
    const netzValue = punkt.werte['netz'] ?? 0

    for (const [key, val] of Object.entries(punkt.werte)) {
      if (skipKeys.has(key)) continue
      const kat = keyKategorie[key]

      if (pvKeys.includes(key)) {
        pvSum += val
      } else if (kat === 'batterie') {
        // Batterie: negativ = Ladung (Verbrauch), positiv = Entladung (Quelle)
        if (val < 0) {
          batterie_ladung += Math.abs(val)
          kategorienGesehen.add('batterie_ladung')
        }
      } else if (kat === 'netz') {
        // Netz wird separat behandelt (in Energiebilanz)
      } else if (kat === 'haushalt') {
        haushalt += Math.abs(val)
        if (val !== 0) kategorienGesehen.add('haushalt')
      } else if (kat === 'wallbox' || kat === 'eauto') {
        wallbox += Math.abs(val)
        if (val !== 0) kategorienGesehen.add('wallbox')
      } else if (kat === 'waermepumpe') {
        waermepumpe += Math.abs(val)
        if (val !== 0) kategorienGesehen.add('waermepumpe')
      } else if (kat && kat !== 'pv' && !NICHT_ENERGIE_KATEGORIEN.has(kat)) {
        sonstige += Math.abs(val)
        if (val !== 0) kategorienGesehen.add('sonstige')
      }
    }

    // Energiebilanz: Gesamtverbrauch = PV + Netz
    const verbrauch_gesamt = Math.max(0, pvSum + netzValue)

    // Wenn wir keine Kategorien-Aufschlüsselung haben,
    // Haushalt als Residual berechnen
    const kategorien_summe = haushalt + batterie_ladung + wallbox + waermepumpe + sonstige
    if (kategorien_summe === 0 && verbrauch_gesamt > 0) {
      haushalt = verbrauch_gesamt
      kategorienGesehen.add('haushalt')
    }

    const acc = accumulators[slot] ??= {
      pv: 0, haushalt: 0, batterie_ladung: 0, wallbox: 0,
      waermepumpe: 0, sonstige: 0, verbrauch_gesamt: 0, count: 0,
    }
    acc.pv += pvSum
    acc.haushalt += haushalt
    acc.batterie_ladung += batterie_ladung
    acc.wallbox += wallbox
    acc.waermepumpe += waermepumpe
    acc.sonstige += sonstige
    acc.verbrauch_gesamt += verbrauch_gesamt
    acc.count += 1
  }

  for (const [slotStr, acc] of Object.entries(accumulators)) {
    const c = acc.count
    result[parseInt(slotStr)] = {
      pv: acc.pv / c,
      haushalt: acc.haushalt / c,
      batterie_ladung: acc.batterie_ladung / c,
      wallbox: acc.wallbox / c,
      waermepumpe: acc.waermepumpe / c,
      sonstige: acc.sonstige / c,
      verbrauch_gesamt: acc.verbrauch_gesamt / c,
    }
  }

  // Nur Kategorien behalten, die tatsächlich als Investition/Serie existieren
  const serienKategorien = new Set(tagesverlauf.serien.map(s => {
    if (s.kategorie === 'batterie') return 'batterie_ladung'
    if (s.kategorie === 'eauto') return 'wallbox'
    return s.kategorie
  }))
  // Haushalt ist immer erlaubt (Residualwert)
  serienKategorien.add('haushalt')
  for (const kat of kategorienGesehen) {
    if (!serienKategorien.has(kat)) kategorienGesehen.delete(kat)
  }

  return {
    istDaten: Object.keys(result).length > 0 ? result : null,
    vorhandeneKategorien: kategorienGesehen,
    serienKategorien,
  }
}

/**
 * Slot für einen Sonnen-Marker (Aufgang, Höchststand, Untergang) — oder `null`,
 * wenn es keinen gibt bzw. er außerhalb des Tagesrasters 0…23 läge. Ohne diese
 * Grenze zöge Recharts eine Linie auf eine Kategorie, die es nicht gibt.
 */
function sonnenSlot(zeit: string | null | undefined): number | null {
  if (!zeit) return null
  const slot = slotAusZeitpunkt(zeit)
  return slot !== null && slot >= 0 && slot <= 23 ? slot : null
}

export default function WetterWidget({ wetter, tagesverlauf, loading, anlageId }: WetterWidgetProps) {
  const achsen = useChartTheme()
  const now = new Date()
  const currentHour = now.getHours()

  // Chart-Ansicht (PV / Verbrauch / Beides) — pro Anlage in localStorage
  const storageKey = anlageId != null ? `wetterChartView_${anlageId}` : 'wetterChartView'
  const [chartView, setChartView] = useState<ChartView>('beides')
  useEffect(() => {
    const saved = liesSpeicher(storageKey)
    if (saved === 'pv' || saved === 'verbrauch' || saved === 'beides') {
      setChartView(saved)
    } else {
      setChartView('beides')
    }
  }, [storageKey])
  const updateChartView = (v: ChartView) => {
    setChartView(v)
    schreibeSpeicher(storageKey, v)
  }
  const showPv = chartView === 'pv' || chartView === 'beides'
  const showVerbrauch = chartView === 'verbrauch' || chartView === 'beides'
  // Wortlaut-SoT `lib/verbrauchsprofilHerkunft` — denselben Satz trägt der
  // Verbrauchs-Tooltip der 3-Tage-Aussicht. Seit N-48 nennt er auch die gemessene
  // Abdeckung: die Tageszahl allein las sich wie die Güte des Profils.
  const verbrProfilBasis = verbrauchsprofilBasis(
    wetter?.profil_typ, wetter?.profil_tage, wetter?.profil_slots,
  )

  // IST-Daten aus Tagesverlauf aggregieren — gestapelt nach Kategorie,
  // im selben Backward-Raster wie die Prognose (siehe `istStundenSlots`).
  const { istDaten, vorhandeneKategorien, serienKategorien } = useMemo(
    () => istStundenSlots(tagesverlauf), [tagesverlauf])

  // Chart-Daten: 24h mit IST (gestapelt) + Prognose
  const chartData = useMemo(() => {
    if (!wetter?.verfuegbar) return []

    const prognoseMap = prognoseStundenSlots(wetter)

    const data: Array<Record<string, number | string | null>> = []

    for (let h = 0; h < 24; h++) {
      const punkt: Record<string, number | string | null> = { zeit: String(h) }
      const prognose = prognoseMap[h]
      const ist = istDaten?.[h]

      // Prognose immer setzen (volle 24h, für Vergleich)
      if (prognose) {
        punkt.pv_prognose = prognose.pv
        punkt.verbrauch_prognose = prognose.verbrauch
      }

      // Backward: Slot `currentHour` = `[currentHour-1, currentHour)` und damit
      // die letzte VOLLSTÄNDIGE Stunde. Die laufende Stunde liegt in Slot
      // `currentHour+1` und bleibt draußen — ein Mittel über die ersten paar
      // Minuten sähe sonst wie ein Einbruch der IST-Kurve aus.
      if (h <= currentHour) {
        if (ist) {
          punkt.pv_ist = ist.pv
          // 0 als 0 belassen (nicht null) — Recharts braucht das für korrektes Stacking
          punkt.haushalt_ist = ist.haushalt
          punkt.batterie_ladung_ist = ist.batterie_ladung
          punkt.wallbox_ist = ist.wallbox
          punkt.waermepumpe_ist = ist.waermepumpe
          punkt.sonstige_ist = ist.sonstige
        } else if (prognose) {
          // Fallback auf Prognose wenn kein IST
          punkt.pv_ist = prognose.pv
          punkt.haushalt_ist = prognose.verbrauch
        }
      }

      data.push(punkt)
    }

    return data
  }, [wetter, istDaten, currentHour])

  // Echte Gerätenamen für "Sonstige" aus Tagesverlauf-Serien
  const sonstigeLabel = useMemo(() => {
    if (!tagesverlauf?.serien?.length) return 'Sonstige'
    const namen = tagesverlauf.serien
      .filter(s => s.kategorie === 'sonstige')
      .map(s => s.label)
    return namen.length > 0 ? namen.join(', ') : 'Sonstige'
  }, [tagesverlauf?.serien])

  // Nur vorhandene Kategorien in Legende anzeigen
  const aktiveKategorien = useMemo(() =>
    VERBRAUCH_KATEGORIEN
      .filter(k => vorhandeneKategorien.has(k.key))
      .map(k => k.key === 'sonstige' ? { ...k, label: sonstigeLabel } : k),
    [vorhandeneKategorien, sonstigeLabel]
  )

  // Stunden-Index für 24h-Timeline (Wetter-Icons über dem Chart). Nur die
  // Stunden-Liste ist der Trigger — nicht das ganze Wetter-Objekt.
  const wetterStunden = wetter?.stunden
  const stundenMap = useMemo(() => {
    if (!wetterStunden) return {}
    const map: Record<number, NonNullable<typeof wetterStunden>[0]> = {}
    for (const s of wetterStunden) {
      const h = parseInt(s.zeit.split(':')[0])
      map[h] = s
    }
    return map
  }, [wetterStunden])

  if (loading) {
    return (
      <div className="flex items-center justify-center py-8">
        <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-primary-600" />
      </div>
    )
  }

  if (!wetter?.verfuegbar) {
    // Nicht reflexhaft Konfigurations-Schuld zuweisen: nur bei echter Koordinaten-
    // Lücke zum Hinterlegen auffordern. Bei 'abruf_fehlgeschlagen' (Koordinaten da,
    // OpenMeteo/Cache vorübergehend down) ehrlich als temporär kennzeichnen.
    const istKoordinatenLuecke = wetter?.grund === 'keine_koordinaten'
    return (
      <div className="text-center py-6">
        <Cloud className="h-8 w-8 text-gray-400 dark:text-gray-500 mx-auto mb-2" />
        <p className="text-sm text-gray-500 dark:text-gray-400">
          {istKoordinatenLuecke ? 'Keine Wetterdaten verfügbar' : 'Wetterdaten momentan nicht verfügbar'}
        </p>
        <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
          {istKoordinatenLuecke
            ? 'Standort-Koordinaten in den Stammdaten hinterlegen'
            : 'Abruf vorübergehend gestört – wird automatisch erneut versucht.'}
        </p>
      </div>
    )
  }

  const { aktuell, stunden } = wetter

  // Tooltip-Labels für gestapelte Kategorien
  const tooltipLabels: Record<string, string> = {
    pv_ist: 'PV (IST)',
    pv_prognose: 'PV (Prognose)',
    haushalt_ist: 'Restverbrauch',
    batterie_ladung_ist: 'Speicher-Ladung',
    wallbox_ist: 'Wallbox',
    waermepumpe_ist: 'Wärmepumpe',
    sonstige_ist: sonstigeLabel,
    verbrauch_prognose: 'Verbrauch (Prognose)',
  }

  return (
    <div className="space-y-4">
      {/* Obere Zeile: Hero + KPIs */}
      <div className="flex flex-col sm:flex-row gap-4 sm:gap-6">
        {/* Aktuelles Wetter — Hero */}
        {aktuell && (
          <div className="flex items-center gap-3 shrink-0">
            <WetterIcon symbol={aktuell.wetter_symbol} className="h-12 w-12" />
            <div>
              <div className="text-4xl font-bold text-gray-900 dark:text-white leading-none">
                {aktuell.temperatur_c !== null ? `${fmtZahl(aktuell.temperatur_c, 0)}°` : '–'}
              </div>
              <div className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                {wetterBeschreibung(aktuell.wetter_symbol)}
              </div>
            </div>
          </div>
        )}

        {/* KPIs */}
        <div className="flex flex-wrap sm:flex-row gap-3 sm:gap-4 text-xs">
          {wetter.temperatur_min_c !== null && wetter.temperatur_max_c !== null && (
            <div className="flex items-center gap-1.5 text-gray-500 dark:text-gray-400">
              <Thermometer className="h-3.5 w-3.5" />
              <span>{fmtZahl(wetter.temperatur_min_c, 0)}° / {fmtZahl(wetter.temperatur_max_c, 0)}°</span>
            </div>
          )}
          {wetter.sonnenstunden !== null && (
            <div className="flex items-center gap-1.5 text-yellow-600 dark:text-yellow-400">
              <Sun className="h-3.5 w-3.5" />
              <span>{fmtStundenDauer(wetter.sonnenstunden)} Sonne</span>
            </div>
          )}
{/* SA/SU/Noon werden als vertikale Linien im Chart angezeigt */}
          {wetter.pv_prognose_kwh !== null && (
            <div className="flex items-center gap-1.5 text-green-600 dark:text-green-400 font-medium"
                 title={wetter.prognose_quelle && wetter.prognose_quelle !== 'eedc'
                   ? `PV-Tagesprognose aus ${prognoseQuellenName(wetter.prognose_quelle)}`
                   : 'eedc PV-Tagesprognose (GTI-basiert)'}>
              <BatteryCharging className="h-3.5 w-3.5" />
              <span>~{wetter.pv_prognose_kwh} kWh PV</span>
            </div>
          )}
          {wetter.grundlast_kw != null && wetter.grundlast_kw > 0 && (
            <div
              className="flex items-center gap-1.5 text-gray-500 dark:text-gray-400"
              title={'Grundlast aus dem Verbrauchsprofil dieser Sicht — eine Prognose, kein Messwert.\n'
                + 'Die gemessene Grundlast (Median der Nachtstunden 0–5 Uhr) steht in Cockpit → Monat und Jahr;\n'
                + 'sie kann abweichen, weil sie einen anderen Zeitraum und eine andere Quelle hat.'}
            >
              <Zap className="h-3.5 w-3.5" />
              {/* N-332: „Grundlast" bezeichnete in eedc ZWEI Zahlen — hier die
                  aus dem (ggf. modellierten) Verbrauchsprofil, in Cockpit →
                  Monat/Jahr die gemessene. Der Zusatz trennt sie, ohne eine der
                  beiden zu entfernen: sie sollen nicht dieselbe Zahl sein, sie
                  sollen nur nicht denselben Namen tragen. */}
              <span>Grundlast (Prognose) {fmtZahl(wetter.grundlast_kw * 1000, 0)} W</span>
            </div>
          )}
          {stunden.some((s) => (s.niederschlag_mm || 0) > 0) && (
            <div className="flex items-center gap-1.5 text-blue-500 dark:text-blue-400">
              <Droplets className="h-3.5 w-3.5" />
              <span>
                {fmtZahl(stunden.reduce((sum, s) => sum + (s.niederschlag_mm || 0), 0), 1)} mm
              </span>
            </div>
          )}
        </div>
      </div>

      {/* PV-Ertrag vs. Verbrauch — IST (gestapelt) + Prognose */}
      {chartData.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-1 gap-2 flex-wrap">
            <div className="text-xs text-gray-500 dark:text-gray-400">
              {chartView === 'pv' ? 'PV-Ertrag — IST + Prognose'
                : chartView === 'verbrauch' ? 'Verbrauch — IST + Prognose'
                : 'PV-Ertrag vs. Verbrauch — IST + Prognose'}
            </div>
            {/* B15/S4: 1-aus-3-Umschalter → SegmentControl-SoT (statt handgebauter Pillen-Gruppe). */}
            <SegmentControl
              ariaLabel="Chart-Ansicht" size="sm" className="shrink-0"
              optionen={[
                { key: 'pv', label: 'Nur PV' },
                { key: 'verbrauch', label: 'Nur Verbrauch' },
                { key: 'beides', label: 'Beides' },
              ]}
              value={chartView}
              onChange={(k) => updateChartView(k as 'pv' | 'verbrauch' | 'beides')}
            />
          </div>
          {/* Wetter-Timeline: 24h-Grid, aligned mit Chart-X-Achse.
              Recharts plot-area startet bei container_x + margin.left + YAxis.width.
              Mit margin.left=0 und YAxis.width=45 → padding-left=45 (rechts: margin.right=5). */}
          <div className="flex" style={{ paddingLeft: 45, paddingRight: 5 }}>
            {Array.from({ length: 24 }, (_, h) => {
              const s = stundenMap[h]
              // Backward: Slot `h` deckt `[h-1, h)` ab → die laufende Stunde ist
              // Slot `currentHour+1`, alles davor ist vorbei.
              const istJetzt = h === currentHour + 1
              const istVergangen = h <= currentHour
              return (
                <div
                  key={h}
                  className={`flex-1 flex flex-col items-center py-0.5 rounded transition-opacity ${
                    istVergangen ? 'opacity-40' : ''
                  } ${istJetzt ? 'ring-1 ring-primary-400 bg-primary-50 dark:bg-primary-900/20' : ''}`}
                  title={s ? `${slotZeitspanne(h)}: ${fmtZahl(s.temperatur_c, 1)}°C, ${fmtZahl(s.globalstrahlung_wm2, 0)} W/m²` : slotZeitspanne(h)}
                >
                  {s ? (
                    <>
                      <WetterIcon symbol={s.wetter_symbol} className="h-4 w-4" />
                      <span className="text-[9px] text-gray-600 dark:text-gray-400 leading-none">
                        {s.temperatur_c !== null ? `${fmtZahl(s.temperatur_c, 0)}°` : ''}
                      </span>
                    </>
                  ) : (
                    <div className="h-4" />
                  )}
                </div>
              )
            })}
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <AreaChart data={chartData} margin={{ top: ACHSEN_MARGIN_TOP, right: 5, left: 0, bottom: 0 }}>
              <defs>
                {/* PV-Gradienten */}
                <linearGradient id="pvIstGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.solar} stopOpacity={0.5} />
                  <stop offset="95%" stopColor={COLORS.solar} stopOpacity={0.1} />
                </linearGradient>
                <linearGradient id="pvProgGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.solar} stopOpacity={0.2} />
                  <stop offset="95%" stopColor={COLORS.solar} stopOpacity={0.02} />
                </linearGradient>
                {/* Verbrauch-Gradienten pro Kategorie */}
                <linearGradient id="haushaltGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={KATEGORIE_FARBEN.haushalt} stopOpacity={0.4} />
                  <stop offset="95%" stopColor={KATEGORIE_FARBEN.haushalt} stopOpacity={0.05} />
                </linearGradient>
                <linearGradient id="batterieGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={KATEGORIE_FARBEN.batterie} stopOpacity={0.6} />
                  <stop offset="95%" stopColor={KATEGORIE_FARBEN.batterie} stopOpacity={0.2} />
                </linearGradient>
                <linearGradient id="wallboxGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={KATEGORIE_FARBEN.wallbox} stopOpacity={0.4} />
                  <stop offset="95%" stopColor={KATEGORIE_FARBEN.wallbox} stopOpacity={0.05} />
                </linearGradient>
                <linearGradient id="wpGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={KATEGORIE_FARBEN.waermepumpe} stopOpacity={0.4} />
                  <stop offset="95%" stopColor={KATEGORIE_FARBEN.waermepumpe} stopOpacity={0.05} />
                </linearGradient>
                <linearGradient id="sonstigeGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={KATEGORIE_FARBEN.sonstige} stopOpacity={0.35} />
                  <stop offset="95%" stopColor={KATEGORIE_FARBEN.sonstige} stopOpacity={0.05} />
                </linearGradient>
                {/* Prognose-Verbrauch */}
                <linearGradient id="vrbProgGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={COLORS.consumption} stopOpacity={0.15} />
                  <stop offset="95%" stopColor={COLORS.consumption} stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <XAxis
                dataKey="zeit"
                {...xAchse()}
                className="fill-gray-400 dark:fill-gray-500"
                interval={2}
                padding={{ left: 8, right: 8 }}
                /* achsen-allow: Zeit-/Kategorie-Achse */
              />
              <YAxis
                width={45}
                tick={{ fontSize: 10 }}
                className="fill-gray-400 dark:fill-gray-500"
                tickFormatter={achsenTick}
                label={achsenEinheit('kW')}
              />
              <Tooltip content={<ChartTooltip
                lineStyle /* D12-2: IST (durchgezogen) vs. Prognose (gestrichelt) bei gleicher Farbe unterscheidbar */
                /* Beschriftung aus derselben Quelle wie die Einsortierung der
                   Werte — Backward-SoT `lib/stundenSlot.ts` (#144/#297). */
                labelFormatter={(label) => slotZeitspanne(parseInt(String(label)))}
                nameFormatter={(name) => tooltipLabels[name] ?? name}
                formatter={(value, name) => {
                  if (value === null || value === undefined) return null
                  // Verbrauchs-Kategorien nur anzeigen, wenn Investition existiert
                  if (name.endsWith('_ist')) {
                    const katKey = name.replace('_ist', '')
                    if (!serienKategorien.has(katKey)) return null
                  }
                  return `${fmtZahl(value, 2)} kW`
                }}
                itemSorter={() => 0}
              />} />
              {/* Trennlinie IST/Prognose: Slot `currentHour` ist die letzte
                  vollständig gemessene Stunde, danach beginnt die Prognose. */}
              <ReferenceLine
                x={String(currentHour)}
                stroke={achsen.referenz}
                strokeDasharray="3 3"
                strokeWidth={1}
                label={{ value: 'Jetzt', position: 'top', fontSize: 9, fill: achsen.referenz }}
              />
              {/* Sonnenaufgang — in dem Slot, der den Zeitpunkt enthält
                  (05:56 liegt in `[05:00, 06:00)` = Slot 6), nicht in dem, der
                  zufällig dieselbe Stundenzahl trägt. */}
              {sonnenSlot(wetter.sunrise) !== null && (
                <ReferenceLine
                  x={String(sonnenSlot(wetter.sunrise))}
                  stroke={COLORS.solar}
                  strokeDasharray="4 3"
                  strokeWidth={0.8}
                  label={{ value: `SA ${wetter.sunrise}`, position: 'insideTopLeft', fontSize: 10, fill: COLORS.solar }}
                />
              )}
              {/* Solar Noon */}
              {sonnenSlot(wetter.solar_noon) !== null && (
                <ReferenceLine
                  x={String(sonnenSlot(wetter.solar_noon))}
                  stroke={CHART_COLORS.solarNoon}
                  strokeDasharray="4 3"
                  strokeWidth={0.8}
                  label={{ value: `Noon ${wetter.solar_noon}`, position: 'insideTopLeft', fontSize: 10, fill: CHART_COLORS.solarNoon }}
                />
              )}
              {/* Sonnenuntergang */}
              {sonnenSlot(wetter.sunset) !== null && (
                <ReferenceLine
                  x={String(sonnenSlot(wetter.sunset))}
                  stroke={COLORS.solar}
                  strokeDasharray="4 3"
                  strokeWidth={0.8}
                  label={{ value: `SU ${wetter.sunset}`, position: 'insideTopLeft', fontSize: 10, fill: COLORS.solar }}
                />
              )}

              {/* IST: PV — solid, kräftig (kein Stack) */}
              {showPv && (
                <Area
                  type="monotone"
                  dataKey="pv_ist"
                  stroke={COLORS.solar}
                  fill="url(#pvIstGrad)"
                  strokeWidth={2}
                  connectNulls={false}
                  dot={false}
                />
              )}

              {/* IST: Gestapelter Verbrauch */}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="haushalt_ist"
                  stackId="verbrauch"
                  stroke={KATEGORIE_FARBEN.haushalt}
                  fill="url(#haushaltGrad)"
                  strokeWidth={1.5}
                  connectNulls={false}
                  dot={false}
                />
              )}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="batterie_ladung_ist"
                  stackId="verbrauch"
                  stroke={KATEGORIE_FARBEN.batterie}
                  fill="url(#batterieGrad)"
                  strokeWidth={1.5}
                  connectNulls={false}
                  dot={false}
                />
              )}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="wallbox_ist"
                  stackId="verbrauch"
                  stroke={KATEGORIE_FARBEN.wallbox}
                  fill="url(#wallboxGrad)"
                  strokeWidth={1.5}
                  connectNulls={false}
                  dot={false}
                />
              )}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="waermepumpe_ist"
                  stackId="verbrauch"
                  stroke={KATEGORIE_FARBEN.waermepumpe}
                  fill="url(#wpGrad)"
                  strokeWidth={1.5}
                  connectNulls={false}
                  dot={false}
                />
              )}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="sonstige_ist"
                  stackId="verbrauch"
                  stroke={KATEGORIE_FARBEN.sonstige}
                  fill="url(#sonstigeGrad)"
                  strokeWidth={1}
                  connectNulls={false}
                  dot={false}
                />
              )}

              {/* Prognose: PV — dashed, blass */}
              {showPv && (
                <Area
                  type="monotone"
                  dataKey="pv_prognose"
                  stroke={COLORS.solar}
                  fill="url(#pvProgGrad)"
                  strokeWidth={1.5}
                  strokeDasharray="6 3"
                  connectNulls={false}
                  dot={false}
                />
              )}
              {/* Prognose: Verbrauch — dashed, blass (nur Gesamt) */}
              {showVerbrauch && (
                <Area
                  type="monotone"
                  dataKey="verbrauch_prognose"
                  stroke={COLORS.consumption}
                  fill="url(#vrbProgGrad)"
                  strokeWidth={1}
                  strokeDasharray="4 2"
                  connectNulls={false}
                  dot={false}
                />
              )}
            </AreaChart>
          </ResponsiveContainer>
          {/* Legende — DOKUMENTIERTER EINZELFALL (D18-5, Gernot 2026-07-11):
              handgebaut statt ChartLegende-SoT, weil die Linien-Marker hier echte
              Information tragen (durchgezogen = IST vs. gestrichelt = Prognose bei
              gleicher Farbe) — reine Quadrat-Swatches (ChartLegende) würden
              IST/Prognose ununterscheidbar machen. Flächen-Kategorien nutzen den
              SoT-Swatch (w-2.5 h-2.5, echtes Quadrat = ChartLegende.tsx). Offener
              Entscheid D18-5b: ChartLegende um Linien-/Flächen-Marker für
              Composite-Charts erweitern (Regel 0a Fall 2) — nur mit Gernot. */}
          {/* Schrift wie der ChartLegende-Standard (text-xs / gray-600/300), detLAN T5. */}
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-600 dark:text-gray-300 mt-1 justify-center">
            {showPv && (
              <span className="flex items-center gap-1">
                <span className="w-3 h-0.5 bg-amber-500 rounded" /> PV (IST)
              </span>
            )}
            {showPv && (
              <span className="flex items-center gap-1">
                <span className="w-3 h-0.5 bg-amber-500/40 rounded" style={{ borderTop: `1px dashed ${COLORS.solar}` }} /> PV (Prognose)
              </span>
            )}
            {showVerbrauch && aktiveKategorien.map(k => (
              <span key={k.key} className="flex items-center gap-1">
                {/* D18-5 (detlan #217 „Quadratisch sieht anders aus"): SoT-Maß
                    w-2.5 h-2.5 — vorher h-2 = gestauchtes Rechteck. */}
                <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: k.farbe, opacity: 0.7 }} /> {k.label}
              </span>
            ))}
            {showVerbrauch && (
              <span className="flex items-center gap-1"
                    title={verbrProfilBasis
                      ? `Basiert auf ${verbrProfilBasis} — History aus ${wetter.profil_quelle === 'mqtt' ? 'MQTT' : 'HA'}`
                      : 'Standardlastprofil — wird durch individuelles Profil ersetzt sobald History verfügbar'
                    }>
                <span className="w-3 h-0.5 bg-violet-500/40 rounded" style={{ borderTop: `1px dashed ${COLORS.consumption}` }} />
                {wetter.profil_typ?.startsWith('individuell')
                  ? `Verbr. (ind., ${wetter.profil_typ === 'individuell_wochenende' ? 'WE' : 'WT'})`
                  : 'Verbr. (BDEW H0)'
                }
              </span>
            )}
          </div>
          {/* Quellen-Hinweis (nur wenn nicht eedc-Default) */}
          {wetter.prognose_quelle && wetter.prognose_quelle !== 'eedc' && (
            <p className="text-[10px] text-center text-gray-400 dark:text-gray-500 mt-0.5">
              Quelle: {prognoseQuellenName(wetter.prognose_quelle)}
            </p>
          )}
          {wetter.prognose_quelle_hinweis && (
            <p className="text-[10px] text-center text-amber-500 dark:text-amber-400 mt-0.5">
              {wetter.prognose_quelle_hinweis}
            </p>
          )}
          {/* N-690 (P4): Tageswert und PV-Kurve stammen aus einem unvollständigen
              Wetterabruf — die Zahl bleibt, der Satz sagt es (Wortlaut vom Backend). */}
          {wetter.pv_prognose_hinweis && (
            <p className="text-[10px] text-center text-amber-500 dark:text-amber-400 mt-0.5">
              {wetter.pv_prognose_hinweis}
            </p>
          )}
        </div>
      )}
    </div>
  )
}

function wetterBeschreibung(symbol: string): string {
  switch (symbol) {
    case 'sunny': return 'Sonnig'
    case 'partly_cloudy': return 'Teilweise bewölkt'
    case 'cloudy': return 'Bewölkt'
    case 'foggy': return 'Nebelig'
    case 'drizzle': return 'Nieselregen'
    case 'rainy': return 'Regen'
    case 'showers': return 'Schauer'
    case 'snowy': return 'Schnee'
    case 'snow_showers': return 'Schneeschauer'
    case 'thunderstorm': return 'Gewitter'
    default: return 'Bewölkt'
  }
}
