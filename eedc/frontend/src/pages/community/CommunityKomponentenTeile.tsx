/**
 * Community-Komponenten — geteilte Teile (Daten-Hook + Präsentations-Sektionen).
 * EINE Code-Wahrheit für IST (`KomponentenTab`) und IA-V4 (`CommunityKomponentenV4`).
 * Sektionen rendern den Body OHNE äußere Card UND ohne Card-Kopf
 * (Icon-Box + Titel + Untertitel + RangBadge) — den wickelt der Aufrufer
 * (IST = Card-Kopf, V4 = Block.title/summary/badge). Zahlen de-DE (`fmtZahl`),
 * Farben/Achsen aus der Zentrale.
 */
import { useEffect, useMemo, useState } from 'react'
import {
  Battery,
  Home,
  Car,
  Plug,
  Sun,
  TrendingUp,
  TrendingDown,
  Award,
  Lightbulb,
  BarChart3,
  Zap,
  Gauge,
  BatteryCharging,
  Thermometer,
  Route,
  Users,
  MapPin,
} from 'lucide-react'
import ChartTooltip from '../../components/ui/ChartTooltip'
import { AnteilDonut, ChartLegende, Table, TableHead, TableBody } from '../../components/ui'
import { ZELLE, KOPF_ZELLE } from '../../components/ui/tabelleMasse'
import { Parkbar } from '../../components/park'
import { useChartTheme } from '../../context/ThemeContext'
import { useLegendenToggle } from '../../hooks'
import { SERIEN_PALETTE, EIGENE_SERIE_FARBEN, LADEQUELLEN_FARBEN, ACHSEN_TICK, LEER_TOKEN, fmtZahl, formatProzent, jazVergleichAnzeige } from '../../lib'
import { communityApi } from '../../api'
import type {
  CommunityBenchmarkResponse,
  KPIVergleich,
  SpeicherByClass,
  WPByRegion,
  WPByArt,
  EAutoByUsage,
} from '../../api/community'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  LabelList,
  Legend,
} from 'recharts'
import { useSchmaleAchse } from '../../hooks'
import { plural } from '../../lib/plural'

// ─── Daten-Hook (lädt Speicher-/WP-/E-Auto-Deep-Dive-Statistiken) ─────────────

export interface KomponentenDaten {
  speicherByClass: SpeicherByClass | null
  wpByRegion: WPByRegion | null
  wpByArt: WPByArt | null
  eautoByUsage: EAutoByUsage | null
  verfuegbareKomponenten: string[]
  extraLoading: boolean
}

export function useKomponentenDaten(benchmark: CommunityBenchmarkResponse | null): KomponentenDaten {
  const [speicherByClass, setSpeicherByClass] = useState<SpeicherByClass | null>(null)
  const [wpByRegion, setWpByRegion] = useState<WPByRegion | null>(null)
  const [wpByArt, setWpByArt] = useState<WPByArt | null>(null)
  const [eautoByUsage, setEautoByUsage] = useState<EAutoByUsage | null>(null)
  const [extraLoading, setExtraLoading] = useState(false)

  // Deep-Dive Statistiken laden (unabhängig vom Zeitraum)
  useEffect(() => {
    let ab = false
    setExtraLoading(true)
    Promise.all([
      communityApi.getSpeicherByClass().catch(() => null),
      communityApi.getWaermepumpeByRegion().catch(() => null),
      communityApi.getWaermepumpeByArt().catch(() => null),
      communityApi.getEAutoByUsage().catch(() => null),
    ])
      .then(([speicher, wp, wpArt, eauto]) => {
        if (!ab) {
          setSpeicherByClass(speicher)
          setWpByRegion(wp)
          setWpByArt(wpArt)
          setEautoByUsage(eauto)
        }
      })
      .finally(() => { if (!ab) setExtraLoading(false) })
    return () => { ab = true }
  }, [])

  // Verfügbare Komponenten ermitteln
  const verfuegbareKomponenten = useMemo(() => {
    if (!benchmark) return []

    const komponenten: string[] = []

    if (benchmark.anlage.speicher_kwh && benchmark.benchmark_erweitert?.speicher) {
      komponenten.push('speicher')
    }
    if (benchmark.anlage.hat_waermepumpe && benchmark.benchmark_erweitert?.waermepumpe) {
      komponenten.push('waermepumpe')
    }
    if (benchmark.anlage.hat_eauto && benchmark.benchmark_erweitert?.eauto) {
      komponenten.push('eauto')
    }
    if (benchmark.anlage.hat_wallbox && benchmark.benchmark_erweitert?.wallbox) {
      komponenten.push('wallbox')
    }
    if (benchmark.anlage.hat_balkonkraftwerk && benchmark.benchmark_erweitert?.balkonkraftwerk) {
      komponenten.push('bkw')
    }

    return komponenten
  }, [benchmark])

  return { speicherByClass, wpByRegion, wpByArt, eautoByUsage, verfuegbareKomponenten, extraLoading }
}

// =============================================================================
// Element-Park-IDs je Deep-Dive (Element-Park-Doktrin Gernot 2026-06-27)
// -----------------------------------------------------------------------------
// JEDE Anzeige (KPI-Karte, Chart, Pie, Tabelle, Tipps) ist einzeln parkbar; die
// `Parkbar`-Wrapper sitzen in den Deep-Dive-Sektionen (KPI-Karte: INNEN, nach dem
// `if(!kpi) return null`, damit kein leerer Div an datenloser Stelle steht).
// Da die KPI-/Chart-Präsenz DATENABHÄNGIG ist, liefern diese Funktionen GENAU die
// IDs, die die jeweilige Sektion tatsächlich rendert — gleiche Bedingungen wie die
// `CommunityVergleichsKPI`/Chart/Pie/Tabelle/Tipps-Zweige. Der V4-Builder nutzt sie
// für `alleGeparkt`: ein Block entfällt erst, wenn ALLE seine Element-IDs geparkt
// sind. Ohne ParkProvider sind die Wrapper inert → der IST-`KomponentenTab` bleibt
// optisch identisch.
// =============================================================================

export function speicherParkIds(
  benchmark: CommunityBenchmarkResponse,
  communityStats: SpeicherByClass | null,
): string[] {
  const speicher = benchmark.benchmark_erweitert?.speicher
  if (!speicher) return []
  const ids: string[] = []
  if (speicher.zyklen_jahr) ids.push('komp-speicher-kpi-zyklen')
  if (speicher.wirkungsgrad) ids.push('komp-speicher-kpi-wirkungsgrad')
  if (speicher.netz_anteil) ids.push('komp-speicher-kpi-netzanteil')
  // Vergleichs-Chart: rendert nur, wenn Wirkungsgrad ODER Netz-Anteil community_avg hat.
  if (speicher.wirkungsgrad?.community_avg || speicher.netz_anteil?.community_avg) {
    ids.push('komp-speicher-chart')
  }
  // Community-Verteilung (Pie + Tabelle): nur wenn Klassen mit Anlagen vorhanden.
  if (communityStats?.klassen?.some((k) => k.anzahl > 0)) {
    ids.push('komp-speicher-pie', 'komp-speicher-tabelle')
  }
  ids.push('komp-speicher-tipps')
  return ids
}

export function bkwParkIds(benchmark: CommunityBenchmarkResponse): string[] {
  const bkw = benchmark.benchmark_erweitert?.balkonkraftwerk
  if (!bkw) return []
  const ids: string[] = []
  if (bkw.spez_ertrag) ids.push('komp-bkw-kpi-spezertrag')
  if (bkw.erzeugung) ids.push('komp-bkw-kpi-erzeugung')
  if (bkw.eigenverbrauch) ids.push('komp-bkw-kpi-eigenverbrauch')
  ids.push('komp-bkw-tipps')
  return ids
}

export function waermepumpeParkIds(
  benchmark: CommunityBenchmarkResponse,
  communityStats: WPByRegion | null,
  artStats?: WPByArt | null,
): string[] {
  const wp = benchmark.benchmark_erweitert?.waermepumpe
  if (!wp) return []
  const ids: string[] = []
  // Dieselbe Bedingung wie die Kachel selbst (N-350): sie rendert bei
  // `jazVergleichAnzeige(...).kpi`, nicht mehr bei `wp.jaz` allein.
  if (jazVergleichAnzeige(wp, benchmark.anlage.wp_art).kpi) ids.push('komp-wp-kpi-jaz')
  if (wp.stromverbrauch) ids.push('komp-wp-kpi-stromverbrauch')
  if (wp.waermeerzeugung) ids.push('komp-wp-kpi-waermeerzeugung')
  // JAZ-nach-Region-Block (Chart bzw. Hinweis-Box): nur wenn ≥1 Region mit JAZ.
  const regionVorhanden = communityStats?.regionen?.some(
    (r) => r.anzahl > 0 && r.durchschnitt_jaz != null,
  )
  if (regionVorhanden) ids.push('komp-wp-chart')
  // Bauart-Balken: dieselbe Bedingung wie der Block selbst (`artData.length > 1`).
  // ⚠ Eine Park-ID-Liste, die eine andere Bedingung stellt als die Anzeige, ist
  // genau die Drift, die den Block leer-aber-sichtbar stehen laesst.
  const artenMitWert = artStats?.arten?.filter(
    (a) => a.anzahl > 0 && a.durchschnitt_jaz != null,
  ).length ?? 0
  if (artenMitWert > 1) ids.push('komp-wp-chart-bauart')
  ids.push('komp-wp-tipps')
  return ids
}

export function wallboxParkIds(benchmark: CommunityBenchmarkResponse): string[] {
  const wallbox = benchmark.benchmark_erweitert?.wallbox
  if (!wallbox) return []
  const ids: string[] = []
  if (wallbox.pv_anteil) ids.push('komp-wallbox-kpi-pvanteil')
  if (wallbox.ladung) ids.push('komp-wallbox-kpi-ladung')
  if (wallbox.ladevorgaenge) ids.push('komp-wallbox-kpi-ladevorgaenge')
  ids.push('komp-wallbox-tipps')
  return ids
}

export function eautoParkIds(
  benchmark: CommunityBenchmarkResponse,
  communityStats: EAutoByUsage | null,
): string[] {
  const eauto = benchmark.benchmark_erweitert?.eauto
  if (!eauto) return []
  const ids: string[] = []
  if (eauto.pv_anteil) ids.push('komp-eauto-kpi-pvanteil')
  if (eauto.ladung_gesamt) ids.push('komp-eauto-kpi-ladung')
  if (eauto.verbrauch_100km) ids.push('komp-eauto-kpi-verbrauch')
  if (eauto.km) ids.push('komp-eauto-kpi-km')
  if (eauto.v2h && eauto.v2h.wert > 0) ids.push('komp-eauto-kpi-v2h')
  // Ladequellen-Chart: nur wenn PV-Anteil bekannt.
  if (eauto.pv_anteil) ids.push('komp-eauto-chart')
  // Community-Verteilung (Pie + Tabelle): nur wenn Klassen mit Anlagen vorhanden.
  if (communityStats?.klassen?.some((k) => k.anzahl > 0)) {
    ids.push('komp-eauto-pie', 'komp-eauto-tabelle')
  }
  ids.push('komp-eauto-tipps')
  return ids
}

// =============================================================================
// Speicher Deep-Dive (Body ohne Card/Kopf)
// =============================================================================

export function SpeicherDeepDive({
  benchmark,
  communityStats,
}: {
  benchmark: CommunityBenchmarkResponse
  communityStats: SpeicherByClass | null
}) {
  const achsen = useChartTheme()
  const legende = useLegendenToggle()
  const speicher = benchmark.benchmark_erweitert?.speicher
  const kapazitaet = benchmark.anlage.speicher_kwh || 0

  // Eigene Kapazitätsklasse ermitteln.
  //
  // ⚠ Die Grenzen MÜSSEN denen des Servers entsprechen (`components.py`,
  // `klassen_def`) — dieser String wird gegen das Server-Label verglichen, um
  // die eigene Zeile mit „(Du)" zu markieren. Vorher standen hier fünf Klassen
  // gegen drei des Servers: Speicher über 15 kWh landeten in „15-20 kWh" bzw.
  // „>20 kWh", die es serverseitig nie gab, und wurden deshalb NIE markiert.
  // ⚠ Verglichen wird mit dem Label, das `klassenData` aus `von_kwh`/`bis_kwh`
  // ERZEUGT (der Server sendet sein Label nicht) — für die kleinste Klasse also
  // „0-5 kWh". Hier stand bis 12.10.2026 „bis 5 kWh" (N-745-Umfeld): Speicher
  // unter 5 kWh bekamen nie ihr „(Du)".
  const eigeneKlasse = useMemo(() => {
    if (kapazitaet < 5) return '0-5 kWh'
    if (kapazitaet < 10) return '5-10 kWh'
    if (kapazitaet < 15) return '10-15 kWh'
    return '>15 kWh'
  }, [kapazitaet])

  // Chart-Daten für Vergleich
  const vergleichsData = useMemo(() => {
    const data: { name: string; du: number; community: number }[] = []
    if (!speicher) return data

    if (speicher.wirkungsgrad?.community_avg) {
      data.push({
        name: 'Wirkungsgrad',
        du: speicher.wirkungsgrad.wert,
        community: speicher.wirkungsgrad.community_avg,
      })
    }

    if (speicher.netz_anteil?.community_avg) {
      data.push({
        name: 'Netz-Anteil',
        du: speicher.netz_anteil.wert,
        community: speicher.netz_anteil.community_avg,
      })
    }

    return data
  }, [speicher])

  // Community-Verteilung nach Kapazitätsklasse
  const klassenData = useMemo(() => {
    if (!communityStats?.klassen) return []
    // Nur Klassen mit mindestens einer Anlage anzeigen
    return communityStats.klassen
      .filter((k) => k.anzahl > 0)
      .map((k, i) => {
        // Klassen-Label aus von_kwh/bis_kwh erzeugen
        const label = k.bis_kwh
          ? `${k.von_kwh}-${k.bis_kwh} kWh`
          : `>${k.von_kwh} kWh`
        return {
          name: label,
          anzahl: k.anzahl,
          fill: SERIEN_PALETTE[i % SERIEN_PALETTE.length],
          // N-745: `null` heißt «unter drei Werten kein Median» (Server
          // `components.py::_median`) — es bleibt `null` bis in die Zelle und wird
          // dort «—». Hier stand `?? 0`: die Tabelle zeigte 0 Zyklen und 0,0 %.
          avg_zyklen: k.durchschnitt_zyklen,
          avg_wirkungsgrad: k.durchschnitt_wirkungsgrad,
        }
      })
  }, [communityStats])

  // Gesamtanzahl berechnen
  const gesamtAnzahl = useMemo(() => {
    if (!communityStats?.klassen) return 0
    return communityStats.klassen.reduce((sum, k) => sum + k.anzahl, 0)
  }, [communityStats])

  // Tipps generieren
  const tipps = useMemo(() => {
    const tips: string[] = []
    if (!speicher) return tips

    if (speicher.netz_anteil && speicher.netz_anteil.wert > 20) {
      tips.push('Hoher Netzlade-Anteil: Prüfe, ob die PV-Überschussladung optimal konfiguriert ist.')
    }

    if (speicher.wirkungsgrad && speicher.wirkungsgrad.wert < 85) {
      tips.push('Der Wirkungsgrad liegt unter 85%. Bei älteren Speichern kann die Kapazität nachlassen.')
    }

    if (speicher.zyklen_jahr && speicher.zyklen_jahr.wert < 200) {
      tips.push('Wenige Zyklen: Der Speicher wird nicht voll genutzt. Überlege, mehr Eigenverbrauch zu priorisieren.')
    }

    if (tips.length === 0) {
      tips.push('Dein Speicher arbeitet im normalen Bereich.')
    }

    return tips
  }, [speicher])

  if (!speicher) return null

  return (
    <>
      {/* D13-5: KPIs als Kachelreihe (wie WP/Wallbox/BKW) statt gestapelter
          Spalte neben dem Chart — konsistentes V4-Muster, kein Leerraum. */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <CommunityVergleichsKPI
          label="Zyklen/Jahr"
          icon={<BatteryCharging className="h-5 w-5 text-green-500" />}
          kpi={speicher.zyklen_jahr}
          einheit=""
          // N-524: worauf die Zahl steht — unter zwölf Monaten ist sie hochgerechnet (#387-Klasse).
          beschreibung={
            speicher.basis_monate != null && speicher.basis_monate < 12
              ? `Vollständige Lade-/Entladezyklen — hochgerechnet aus ${fmtZahl(speicher.basis_monate, 0)} von 12 Monaten`
              : 'Vollständige Lade-/Entladezyklen'
          }
          parkId="komp-speicher-kpi-zyklen"
          parkTitel="Speicher · Zyklen/Jahr"
        />
        <CommunityVergleichsKPI
          label="Wirkungsgrad"
          icon={<Gauge className="h-5 w-5 text-blue-500" />}
          kpi={speicher.wirkungsgrad}
          einheit="%"
          beschreibung="Entladen / Geladen"
          parkId="komp-speicher-kpi-wirkungsgrad"
          parkTitel="Speicher · Wirkungsgrad"
        />
        <CommunityVergleichsKPI
          label="Netzlade-Anteil"
          icon={<Zap className="h-5 w-5 text-yellow-500" />}
          kpi={speicher.netz_anteil}
          einheit="%"
          beschreibung="Anteil Ladung aus Netz statt PV"
          invertColors
          parkId="komp-speicher-kpi-netzanteil"
          parkTitel="Speicher · Netzlade-Anteil"
        />
      </div>

      {/* Vergleichs-Chart (Full-Width unter den KPIs) */}
      {vergleichsData.length > 0 && (
        <Parkbar id="komp-speicher-chart" titel="Speicher · Vergleich mit Community">
          <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
            <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
              Vergleich mit Community
            </h4>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={vergleichsData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tick={ACHSEN_TICK} tickFormatter={(v) => `${fmtZahl(v, 0)} %`} /* achsen-allow: Wert-Achse waagerecht, Einheit/Format pro Tick (de-DE) */ />
                  <YAxis type="category" dataKey="name" tick={ACHSEN_TICK} width={90} /* achsen-allow: Kategorie-Namen */ />
                  <Tooltip content={<ChartTooltip unit="%" decimals={1} />} />
                  {/* Legende über ChartLegende (S1) statt hand-gebauter Farb-Kästchen —
                      liest die echte Serienfarbe (die frühere Hand-Legende zeigte „Du"
                      grün, obwohl die Bar EIGENE_SERIE_FARBEN.du = blau ist). */}
                  <Legend content={<ChartLegende onItemClick={legende.onItemClick} />} />
                  <Bar dataKey="du" name="Du" fill={EIGENE_SERIE_FARBEN.du} radius={[0, 2, 2, 0]} hide={legende.istVersteckt('du')} />
                  <Bar dataKey="community" name="Community Ø" fill={achsen.referenz} radius={[0, 2, 2, 0]} hide={legende.istVersteckt('community')} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Parkbar>
      )}

      {/* Community Speicher-Verteilung */}
      {klassenData.length > 0 && (
        <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2 mb-4">
            <Users className="h-5 w-5 text-gray-500" />
            <h4 className="font-medium text-gray-700 dark:text-gray-300">
              Community: Speicher nach Kapazitätsklasse
            </h4>
            <span className="text-xs text-gray-400 dark:text-gray-500">
              ({fmtZahl(gesamtAnzahl, 0)} {plural(gesamtAnzahl, 'Anlage', 'Anlagen')})
            </span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Verteilungs-Donut (SoT) */}
            <Parkbar id="komp-speicher-pie" titel="Speicher · Verteilung (Diagramm)">
              <AnteilDonut
                data={klassenData.map((k) => ({ name: k.name, value: k.anzahl, color: k.fill }))}
                unit="Anlagen"
                hervorhebung={eigeneKlasse}
                hervorhebungLabel="(Du)"
                chartHoehe="h-48"
              />
            </Parkbar>
            {/* Tabelle mit Details */}
            <Parkbar id="komp-speicher-tabelle" titel="Speicher · Verteilung (Tabelle)">
            <div className="text-sm">
              <Table>
                <TableHead>
                  <tr className="text-gray-500 dark:text-gray-400">
                    <th className={`${KOPF_ZELLE} text-left`}>Klasse</th>
                    <th className={`${KOPF_ZELLE} text-right`}>Ø Zyklen/Jahr</th>
                    <th className={`${KOPF_ZELLE} text-right`}>Ø Wirkungsgrad</th>
                  </tr>
                </TableHead>
                <TableBody>
                  {klassenData.map((k) => (
                    <tr
                      key={k.name}
                      className={k.name === eigeneKlasse ? 'bg-primary-50 dark:bg-primary-900/20 font-medium' : ''}
                    >
                      <td className={`${ZELLE} flex items-center gap-2`}>
                        <div className="w-3 h-3 rounded" style={{ backgroundColor: k.fill }} />
                        {k.name}
                        {k.name === eigeneKlasse && <span className="text-xs text-primary-500">(Du)</span>}
                      </td>
                      <td className={`${ZELLE} text-right`}>{fmtZahl(k.avg_zyklen, 0)}</td>
                      <td className={`${ZELLE} text-right`}>{formatProzent(k.avg_wirkungsgrad).text}</td>
                    </tr>
                  ))}
                </TableBody>
              </Table>
            </div>
            </Parkbar>
          </div>
        </div>
      )}

      {/* Tipps */}
      <TippsSection tipps={tipps} parkId="komp-speicher-tipps" parkTitel="Speicher · Tipps" />
    </>
  )
}

// =============================================================================
// Wärmepumpe Deep-Dive (Body ohne Card/Kopf)
// =============================================================================

export function WaermepumpeDeepDive({
  benchmark,
  communityStats,
  artStats,
}: {
  benchmark: CommunityBenchmarkResponse
  communityStats: WPByRegion | null
  artStats?: WPByArt | null
}) {
  const achsen = useChartTheme()
  const schmal = useSchmaleAchse()
  const wp = benchmark.benchmark_erweitert?.waermepumpe
  const eigeneRegion = benchmark.anlage.region
  // SoT fuer den JAZ-Vergleich (N-350): art-spezifisch, wo der Server ihn liefert.
  // Bis zum 29.08.2026 las diese Seite `wp.jaz` — den Schnitt ueber ALLE Arten —
  // waehrend *Community → Uebersicht* laengst `jaz_typ` bevorzugte; dieselbe Anlage
  // bekam damit auf zwei Seiten zwei verschiedene Abweichungen.
  const jaz = useMemo(
    () => jazVergleichAnzeige(wp, benchmark.anlage.wp_art),
    [wp, benchmark.anlage.wp_art],
  )

  // Community-Daten nach Region
  //
  // ⛔ **Hier stand bis zum 06.09.2026 `.sort(JAZ absteigend).slice(0, 10)`** — der
  // Balken zeigte damit die zehn BESTEN Regionen. Am 06.09. an der oeffentlichen
  // API gemessen: von dreizehn Regionen mit Wert fielen genau die drei
  // schwaechsten heraus (BY 1,64 · HE 0,98 · BE 0,00). Jede Region rutschte in
  // diesem Bild systematisch nach unten, und die Ueberschrift zaehlte trotzdem
  // ALLE Anlagen — „(54 Anlagen)" ueber einem Bild, das 46 zeigte.
  // Gemeldet von rapahl (PN 92196): „Viel mehr als 3,6 sind mit einer
  // Luft-Wasser-WP nicht wirklich erreichbar."
  //
  // ⭐ Jetzt entscheidet die **Belegdichte**, nicht der Rang: die zehn Regionen
  // mit den meisten Beitraegen. Ein Balken auf zwei Anlagen ist keine Auskunft
  // ueber eine Region — er ist eine Anlage mit einem Nachbarn.
  // ⚠ Die **eigene** Region ist immer dabei, auch wenn sie duenn belegt ist:
  // Sie ist der Bezugspunkt des Anwenders, und ohne sie zeigt das Bild alles
  // ausser dem, wofuer er es geoeffnet hat.
  const regionData = useMemo(() => {
    if (!communityStats?.regionen) return []
    const mitWert = communityStats.regionen
      .filter((r) => r.anzahl > 0 && r.durchschnitt_jaz != null)
    const top = mitWert
      .slice()
      .sort((a, b) => b.anzahl - a.anzahl)
      .slice(0, 10)
    const eigene = mitWert.find((r) => r.region === eigeneRegion)
    const sichtbar = eigene && !top.some((r) => r.region === eigene.region)
      ? [...top, eigene]
      : top
    return sichtbar
      .sort((a, b) => (b.durchschnitt_jaz ?? 0) - (a.durchschnitt_jaz ?? 0))
      .map((r) => ({
        name: r.region.replace('_', ' '),
        region: r.region,
        jaz: r.durchschnitt_jaz ?? 0,
        anzahl: r.anzahl,
      }))
  }, [communityStats, eigeneRegion])

  // Die Zahl neben der Ueberschrift zaehlt, was IM BILD steht — nicht, was der
  // Server insgesamt kennt. Vorher summierte sie ueber alle Regionen und stand
  // damit ueber einem beschnittenen Bild (s. `regionData`).
  const gesamtAnzahlWP = useMemo(
    () => regionData.reduce((sum, r) => sum + r.anzahl, 0),
    [regionData],
  )

  // ⭐ **Der faire Vergleich (06.09.2026, rapahl per PN 92196).** Eine
  // Luft-Wasser-Waermepumpe erreicht bauartbedingt andere Arbeitszahlen als eine
  // Sole-Wasser-Anlage, eine Split-Klimaanlage wieder andere. Der Regionalbalken
  // darueber mischt sie — er gruppiert nach Bundesland, nicht nach Physik.
  // Der Server liefert die getrennte Sicht seit Langem; sie hatte bis heute
  // keinen Konsumenten.
  const artData = useMemo(() => {
    if (!artStats?.arten) return []
    return artStats.arten
      .filter((a) => a.anzahl > 0 && a.durchschnitt_jaz != null)
      .sort((a, b) => (b.durchschnitt_jaz ?? 0) - (a.durchschnitt_jaz ?? 0))
      .map((a) => ({
        // ⭐ Die Belegzahl steht IM Bild, nicht im Hover: „Sole-Wasser" auf fuenf
        // Anlagen ist eine andere Auskunft als „Luft-Wasser" auf 33, und ein
        // Tooltip erreicht weder Ausdruck noch Screenshot.
        name: `${a.label} (${a.anzahl})`,
        wp_art: a.wp_art,
        jaz: a.durchschnitt_jaz ?? 0,
        anzahl: a.anzahl,
      }))
  }, [artStats])

  const artAnzahl = useMemo(
    () => artData.reduce((sum, a) => sum + a.anzahl, 0),
    [artData],
  )

  // Tipps generieren - berücksichtigt Community-Größe
  const tipps = useMemo(() => {
    const tips: string[] = []
    if (!wp) return tips

    if (wp.jaz && wp.jaz.wert < 3.0) {
      tips.push('JAZ unter 3.0: Prüfe Vorlauftemperaturen und Wärmedämmung. Höhere Temperaturen senken die Effizienz.')
    }

    // Nur Community-Vergleich wenn genug Anlagen vorhanden.
    // ⚠ Gegen DIESELBE Bezugsgruppe wie die Kachel darueber (N-350) — ein Tipp, der
    // eine andere Vergleichsgruppe nimmt als die Zahl, die er kommentiert, waere der
    // Fund eine Ebene tiefer.
    if (gesamtAnzahlWP >= 3 && jaz.kpi?.community_avg && jaz.kpi.wert < jaz.kpi.community_avg * 0.9) {
      tips.push(
        jaz.artSpezifisch
          ? 'Deine JAZ liegt deutlich unter dem Schnitt vergleichbarer Anlagen. Eine Optimierung der Heizkurve könnte helfen.'
          : 'Deine JAZ liegt deutlich unter dem Community-Durchschnitt. Eine Optimierung der Heizkurve könnte helfen.',
      )
    }

    if (tips.length === 0 && wp.jaz && wp.jaz.wert >= 3.5) {
      // Absolute Bewertung statt Vergleich bei wenig Daten
      tips.push('Gute Effizienz! Eine JAZ von 3.5+ ist ein solider Wert für Wärmepumpen.')
    } else if (tips.length === 0) {
      tips.push('Deine Wärmepumpe arbeitet im normalen Effizienzbereich.')
    }

    return tips
  }, [wp, jaz, gesamtAnzahlWP])

  if (!wp) return null

  return (
    <>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <CommunityVergleichsKPI
          label={`Jahresarbeitszahl (JAZ)${jaz.artLabel ? ` · ${jaz.artLabel}` : ''}`}
          icon={<Thermometer className="h-5 w-5 text-blue-500" />}
          kpi={jaz.kpi}
          einheit=""
          beschreibung={
            jaz.artSpezifisch
              ? 'Wärmeenergie / Stromverbrauch · Vergleich mit gleicher Bauart'
              : 'Wärmeenergie / Stromverbrauch'
          }
          large
          parkId="komp-wp-kpi-jaz"
          parkTitel="Wärmepumpe · JAZ"
        />
        <CommunityVergleichsKPI
          label="Stromverbrauch"
          icon={<Zap className="h-5 w-5 text-yellow-500" />}
          kpi={wp.stromverbrauch}
          einheit="kWh"
          beschreibung="Gesamt im Zeitraum"
          parkId="komp-wp-kpi-stromverbrauch"
          parkTitel="Wärmepumpe · Stromverbrauch"
        />
        <CommunityVergleichsKPI
          label="Wärmeerzeugung"
          icon={<Home className="h-5 w-5 text-red-500" />}
          kpi={wp.waermeerzeugung}
          einheit="kWh"
          beschreibung="Heizung + Warmwasser"
          parkId="komp-wp-kpi-waermeerzeugung"
          parkTitel="Wärmepumpe · Wärmeerzeugung"
        />
      </div>

      {/* Community Wärmepumpen nach BAUART — der bauartgleiche Vergleich.
          Steht bewusst VOR dem Regionalbalken: Er beantwortet die Frage, die die
          Kachel oben aufwirft („−x % vs. Ø derselben Bauart"), waehrend der
          Regionalbalken eine andere Grundgesamtheit zeigt. */}
      {artData.length > 1 && (
        <Parkbar id="komp-wp-chart-bauart" titel="Wärmepumpe · JAZ nach Bauart">
        <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2 mb-4">
            <Thermometer className="h-5 w-5 text-gray-500" />
            <h4 className="font-medium text-gray-700 dark:text-gray-300">
              Community: JAZ nach Bauart
            </h4>
            <span className="text-xs text-gray-400 dark:text-gray-500">
              ({fmtZahl(artAnzahl, 0)} {artAnzahl === 1 ? 'Anlage' : 'Anlagen'})
            </span>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={artData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} horizontal={false} />
                <XAxis type="number" tick={ACHSEN_TICK} tickFormatter={(v) => fmtZahl(v, 2)} /* achsen-allow: Wert-Achse waagerecht (JAZ), Format pro Tick (de-DE) */ />
                <YAxis
                  type="category"
                  dataKey="name"
                  tick={ACHSEN_TICK}
                  width={schmal ? 88 : 116}
                  /* achsen-allow: Kategorie-Namen */
                />
                <Tooltip content={<ChartTooltip formatter={(value) => `JAZ: ${fmtZahl(value, 2)}`} />} />
                <Bar dataKey="jaz" radius={[0, 2, 2, 0]}>
                  {artData.map((entry, index) => (
                    <Cell
                      key={`art-${index}`}
                      fill={entry.wp_art === benchmark.anlage.wp_art ? EIGENE_SERIE_FARBEN.du : achsen.referenz}
                    />
                  ))}
                  <LabelList
                    dataKey="jaz"
                    position="right"
                    formatter={(value: number) => fmtZahl(value, 2)}
                    style={{ fill: achsen.achse, fontSize: 11 }}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-2">
            Jede Bauart erreicht andere Arbeitszahlen — die Kachel oben vergleicht dich
            deshalb nur mit deiner eigenen.
          </p>
        </div>
        </Parkbar>
      )}

      {/* Community Wärmepumpen nach Region - nur bei mehreren Regionen sinnvoll */}
      {regionData.length > 0 && (
        <Parkbar id="komp-wp-chart" titel="Wärmepumpe · JAZ nach Region">
        <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2 mb-4">
            <MapPin className="h-5 w-5 text-gray-500" />
            <h4 className="font-medium text-gray-700 dark:text-gray-300">
              Community: JAZ nach Region
            </h4>
            <span className="text-xs text-gray-400 dark:text-gray-500">
              ({fmtZahl(gesamtAnzahlWP, 0)} {gesamtAnzahlWP === 1 ? 'Anlage' : 'Anlagen'})
            </span>
          </div>
          {gesamtAnzahlWP < 3 ? (
            // Bei weniger als 3 Anlagen: Hinweis statt Chart
            <div className="p-4 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
              <p className="text-sm text-blue-700 dark:text-blue-300">
                <strong>Noch nicht genug Vergleichsdaten.</strong> Für einen aussagekräftigen
                regionalen Vergleich werden mindestens 3 Anlagen mit Wärmepumpe benötigt.
              </p>
              {regionData.length === 1 && (
                <p className="text-sm text-blue-600 dark:text-blue-400 mt-2">
                  Aktuell: {regionData[0].name} mit JAZ {fmtZahl(regionData[0].jaz, 2)} ({fmtZahl(regionData[0].anzahl, 0)} {plural(regionData[0].anzahl, 'Anlage', 'Anlagen')})
                </p>
              )}
            </div>
          ) : (
            <>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={regionData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} horizontal={false} />
                    <XAxis type="number" domain={[0, 5]} tick={ACHSEN_TICK} tickFormatter={(v) => fmtZahl(v, 2)} /* achsen-allow: Wert-Achse waagerecht (JAZ), Format pro Tick (de-DE) */ />
                    <YAxis
                      type="category"
                      dataKey="name"
                      tick={ACHSEN_TICK}
                      width={schmal ? 48 : 72}
                      /* achsen-allow: Kategorie-Namen */
                    />
                    <Tooltip content={<ChartTooltip formatter={(value) => `JAZ: ${fmtZahl(value, 2)}`} />} />
                    <Bar dataKey="jaz" radius={[0, 2, 2, 0]}>
                      {regionData.map((entry, index) => (
                        <Cell
                          key={`cell-${index}`}
                          fill={entry.region === eigeneRegion ? EIGENE_SERIE_FARBEN.du : achsen.referenz}
                        />
                      ))}
                      <LabelList
                        dataKey="jaz"
                        position="right"
                        formatter={(value: number) => fmtZahl(value, 2)}
                        style={{ fill: achsen.achse, fontSize: 11 }}
                      />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="flex items-center justify-center gap-6 mt-2 text-xs">
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-blue-500 rounded" />
                  <span className="text-gray-500">Deine Region</span>
                </div>
                <div className="flex items-center gap-1">
                  <div className="w-3 h-3 bg-gray-400 rounded" />
                  <span className="text-gray-500">Andere Regionen</span>
                </div>
              </div>
            </>
          )}
        </div>
        </Parkbar>
      )}

      {/* Tipps */}
      <TippsSection tipps={tipps} parkId="komp-wp-tipps" parkTitel="Wärmepumpe · Tipps" />
    </>
  )
}

// =============================================================================
// E-Auto Deep-Dive (Body ohne Card/Kopf)
// =============================================================================

export function EAutoDeepDive({
  benchmark,
  communityStats,
}: {
  benchmark: CommunityBenchmarkResponse
  communityStats: EAutoByUsage | null
}) {
  const achsen = useChartTheme()
  const eauto = benchmark.benchmark_erweitert?.eauto

  // Eigene Nutzungsklasse ermitteln (basierend auf km)
  const eigeneKlasse = useMemo(() => {
    if (!eauto?.km?.wert) return null
    const kmMonat = eauto.km.wert / 12 // Grobe Schätzung wenn Jahreswert
    if (kmMonat <= 500) return 'Wenig'
    if (kmMonat <= 1000) return 'Normal'
    if (kmMonat <= 2000) return 'Viel'
    return 'Intensiv'
  }, [eauto?.km])

  // Community-Daten nach Nutzungsintensität
  const nutzungData = useMemo(() => {
    if (!communityStats?.klassen) return []
    return communityStats.klassen
      .filter((k) => k.anzahl > 0)
      .map((k, i) => ({
        name: k.klasse.charAt(0).toUpperCase() + k.klasse.slice(1), // Capitalize
        beschreibung: k.beschreibung,
        anzahl: k.anzahl,
        fill: SERIEN_PALETTE[i % SERIEN_PALETTE.length],
        // N-745-Klasse: `null` (Klasse ohne bildbaren Wert, Server
        // `components.py::get_eauto_by_usage`) bleibt `null` und wird «—».
        avg_pv_anteil: k.durchschnitt_pv_anteil,
        avg_verbrauch: k.durchschnitt_verbrauch_100km,
      }))
  }, [communityStats])

  // Gesamtanzahl E-Autos
  const gesamtAnzahlEAuto = useMemo(() => {
    if (!communityStats?.klassen) return 0
    return communityStats.klassen.reduce((sum, k) => sum + k.anzahl, 0)
  }, [communityStats])

  // Chart-Daten für Ladequellen
  const ladequellenData = useMemo(() => {
    if (!eauto?.pv_anteil) return []

    const pvAnteil = eauto.pv_anteil.wert
    return [
      { name: 'PV', wert: pvAnteil, fill: LADEQUELLEN_FARBEN.pv },
      { name: 'Netz/Extern', wert: 100 - pvAnteil, fill: LADEQUELLEN_FARBEN.netz },
    ]
  }, [eauto])

  // Tipps generieren
  const tipps = useMemo(() => {
    const tips: string[] = []
    if (!eauto) return tips

    if (eauto.pv_anteil && eauto.pv_anteil.wert < 50) {
      tips.push('Unter 50% PV-Anteil: Versuche, das Laden tagsüber bei PV-Überschuss zu priorisieren.')
    }

    if (eauto.verbrauch_100km && eauto.verbrauch_100km.wert > 20) {
      tips.push('Hohe Ladung je 100 km: Prüfe Reifendruck, Fahrweise und Klimaanlagen-Nutzung.')
    }

    if (eauto.v2h && eauto.v2h.wert > 0) {
      tips.push('V2H aktiv: Du nutzt dein Auto als zusätzlichen Speicher - sehr gut!')
    }

    if (tips.length === 0) {
      tips.push('Dein E-Auto ist gut in das Energiesystem integriert.')
    }

    return tips
  }, [eauto])

  if (!eauto) return null

  return (
    <>
      {/* D13-5: KPIs als Kachelreihe (wie WP/Wallbox/BKW) statt gestapelter
          Spalte neben dem Chart — konsistentes V4-Muster, kein Leerraum. */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <CommunityVergleichsKPI
          label="PV-Ladeanteil"
          icon={<Sun className="h-5 w-5 text-yellow-500" />}
          kpi={eauto.pv_anteil}
          einheit="%"
          beschreibung="Anteil PV an Gesamtladung"
          parkId="komp-eauto-kpi-pvanteil"
          parkTitel="E-Auto · PV-Ladeanteil"
        />
        <CommunityVergleichsKPI
          label="Ladung gesamt"
          icon={<BatteryCharging className="h-5 w-5 text-purple-500" />}
          kpi={eauto.ladung_gesamt}
          einheit="kWh"
          beschreibung="Gesamte Lademenge"
          parkId="komp-eauto-kpi-ladung"
          parkTitel="E-Auto · Ladung gesamt"
        />
        <CommunityVergleichsKPI
          label="Ladung je 100 km"
          icon={<Gauge className="h-5 w-5 text-blue-500" />}
          kpi={eauto.verbrauch_100km}
          einheit="kWh/100km"
          beschreibung="Zu Hause und unterwegs geladen, mit Ladeverlusten"
          invertColors
          parkId="komp-eauto-kpi-verbrauch"
          parkTitel="E-Auto · Ladung je 100 km"
        />
        {eauto.km && (
          <CommunityVergleichsKPI
            label="Gefahrene km"
            icon={<Route className="h-5 w-5 text-gray-500" />}
            kpi={eauto.km}
            einheit="km"
            beschreibung="Im Zeitraum"
            parkId="komp-eauto-kpi-km"
            parkTitel="E-Auto · Gefahrene km"
          />
        )}
        {eauto.v2h && eauto.v2h.wert > 0 && (
          <CommunityVergleichsKPI
            label="V2H Entladung"
            icon={<Zap className="h-5 w-5 text-green-500" />}
            kpi={eauto.v2h}
            einheit="kWh"
            beschreibung="Rückspeisung ins Haus"
            parkId="komp-eauto-kpi-v2h"
            parkTitel="E-Auto · V2H Entladung"
          />
        )}
      </div>

      {/* Ladequellen-Verteilung (Full-Width unter den KPIs) */}
      {ladequellenData.length > 0 && (
        <Parkbar id="komp-eauto-chart" titel="E-Auto · Ladequellen-Verteilung">
          <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
            <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
              Ladequellen-Verteilung
            </h4>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ladequellenData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tick={ACHSEN_TICK} tickFormatter={(v) => `${fmtZahl(v, 0)} %`} /* achsen-allow: Wert-Achse waagerecht, Einheit/Format pro Tick (de-DE) */ />
                  <YAxis type="category" dataKey="name" tick={ACHSEN_TICK} width={80} /* achsen-allow: Kategorie-Namen */ />
                  <Tooltip content={<ChartTooltip unit="%" decimals={1} />} />
                  <Bar dataKey="wert" radius={[0, 2, 2, 0]}>
                    {ladequellenData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Parkbar>
      )}

      {/* Community E-Auto nach Nutzungsintensität */}
      {nutzungData.length > 0 && (
        <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2 mb-4">
            <Users className="h-5 w-5 text-gray-500" />
            <h4 className="font-medium text-gray-700 dark:text-gray-300">
              Community: E-Autos nach Nutzungsintensität
            </h4>
            <span className="text-xs text-gray-400 dark:text-gray-500">
              ({fmtZahl(gesamtAnzahlEAuto, 0)} E-Autos)
            </span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Verteilungs-Donut (SoT) */}
            <Parkbar id="komp-eauto-pie" titel="E-Auto · Nutzungsintensität (Diagramm)">
              <AnteilDonut
                data={nutzungData.map((k) => ({ name: k.name, value: k.anzahl, color: k.fill }))}
                unit="E-Autos"
                hervorhebung={eigeneKlasse ?? undefined}
                hervorhebungLabel="(Du)"
                chartHoehe="h-48"
              />
            </Parkbar>
            {/* Tabelle mit Details */}
            <Parkbar id="komp-eauto-tabelle" titel="E-Auto · Nutzungsintensität (Tabelle)">
            <div className="text-sm">
              <Table>
                <TableHead>
                  <tr className="text-gray-500 dark:text-gray-400">
                    <th className={`${KOPF_ZELLE} text-left`}>Nutzung</th>
                    <th className={`${KOPF_ZELLE} text-right`}>Ø Ladung je 100 km</th>
                    <th className={`${KOPF_ZELLE} text-right`}>Ø PV-Anteil</th>
                  </tr>
                </TableHead>
                <TableBody>
                  {nutzungData.map((k) => (
                    <tr
                      key={k.name}
                      className={k.name.toLowerCase() === eigeneKlasse?.toLowerCase() ? 'bg-primary-50 dark:bg-primary-900/20 font-medium' : ''}
                    >
                      <td className={`${ZELLE} flex items-center gap-2`}>
                        <div className="w-3 h-3 rounded" style={{ backgroundColor: k.fill }} />
                        <span title={k.beschreibung}>{k.name}</span>
                        {k.name.toLowerCase() === eigeneKlasse?.toLowerCase() && <span className="text-xs text-primary-500">(Du)</span>}
                      </td>
                      <td className={`${ZELLE} text-right`}>{k.avg_verbrauch == null ? LEER_TOKEN : `${fmtZahl(k.avg_verbrauch, 1)} kWh/100km`}</td>
                      <td className={`${ZELLE} text-right`}>{k.avg_pv_anteil == null ? LEER_TOKEN : `${fmtZahl(k.avg_pv_anteil, 0)} %`}</td>
                    </tr>
                  ))}
                </TableBody>
              </Table>
            </div>
            </Parkbar>
          </div>
        </div>
      )}

      {/* Tipps */}
      <TippsSection tipps={tipps} parkId="komp-eauto-tipps" parkTitel="E-Auto · Tipps" />
    </>
  )
}

// =============================================================================
// Wallbox Deep-Dive (Body ohne Card/Kopf)
// =============================================================================

export function WallboxDeepDive({ benchmark }: { benchmark: CommunityBenchmarkResponse }) {
  const wallbox = benchmark.benchmark_erweitert?.wallbox

  // Tipps generieren
  const tipps = useMemo(() => {
    const tips: string[] = []
    if (!wallbox) return tips

    if (wallbox.pv_anteil && wallbox.pv_anteil.wert < 60) {
      tips.push('Der PV-Anteil könnte höher sein. Nutze PV-geführtes Laden für mehr Eigenverbrauch.')
    }

    if (wallbox.pv_anteil && wallbox.pv_anteil.wert >= 80) {
      tips.push('Exzellenter PV-Anteil! Deine Wallbox ist optimal ins PV-System integriert.')
    }

    if (tips.length === 0) {
      tips.push('Deine Wallbox arbeitet im normalen Bereich.')
    }

    return tips
  }, [wallbox])

  if (!wallbox) return null

  return (
    <>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <CommunityVergleichsKPI
          label="PV-Ladeanteil"
          icon={<Sun className="h-5 w-5 text-yellow-500" />}
          kpi={wallbox.pv_anteil}
          einheit="%"
          beschreibung="Anteil PV an Gesamtladung"
          large
          parkId="komp-wallbox-kpi-pvanteil"
          parkTitel="Wallbox · PV-Ladeanteil"
        />
        <CommunityVergleichsKPI
          label="Ladung gesamt"
          icon={<Zap className="h-5 w-5 text-cyan-500" />}
          kpi={wallbox.ladung}
          einheit="kWh"
          beschreibung="Im Zeitraum"
          parkId="komp-wallbox-kpi-ladung"
          parkTitel="Wallbox · Ladung gesamt"
        />
        <CommunityVergleichsKPI
          label="Ladevorgänge"
          icon={<BarChart3 className="h-5 w-5 text-gray-500" />}
          kpi={wallbox.ladevorgaenge}
          einheit=""
          beschreibung="Anzahl"
          parkId="komp-wallbox-kpi-ladevorgaenge"
          parkTitel="Wallbox · Ladevorgänge"
        />
      </div>

      {/* Tipps */}
      <TippsSection tipps={tipps} parkId="komp-wallbox-tipps" parkTitel="Wallbox · Tipps" />
    </>
  )
}

// =============================================================================
// Balkonkraftwerk Deep-Dive (Body ohne Card/Kopf)
// =============================================================================

export function BKWDeepDive({ benchmark }: { benchmark: CommunityBenchmarkResponse }) {
  const bkw = benchmark.benchmark_erweitert?.balkonkraftwerk

  // Tipps generieren
  const tipps = useMemo(() => {
    const tips: string[] = []
    if (!bkw) return tips

    if (bkw.spez_ertrag && bkw.spez_ertrag.community_avg) {
      const abweichung = ((bkw.spez_ertrag.wert - bkw.spez_ertrag.community_avg) / bkw.spez_ertrag.community_avg) * 100
      if (abweichung < -15) {
        tips.push('Dein spezifischer Ertrag liegt deutlich unter dem Durchschnitt. Prüfe Verschattung und Ausrichtung.')
      }
    }

    if (bkw.eigenverbrauch && bkw.eigenverbrauch.wert < 70) {
      tips.push('Der Eigenverbrauchsanteil könnte höher sein. Versuche, Verbraucher tagsüber zu nutzen.')
    }

    if (tips.length === 0) {
      tips.push('Dein Balkonkraftwerk arbeitet gut!')
    }

    return tips
  }, [bkw])

  if (!bkw) return null

  return (
    <>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <CommunityVergleichsKPI
          label="Spezifischer Ertrag"
          icon={<TrendingUp className="h-5 w-5 text-amber-500" />}
          kpi={bkw.spez_ertrag}
          einheit="kWh/kWp"
          beschreibung="Normierter Ertrag"
          large
          parkId="komp-bkw-kpi-spezertrag"
          parkTitel="Balkonkraftwerk · Spezifischer Ertrag"
        />
        <CommunityVergleichsKPI
          label="Erzeugung"
          icon={<Zap className="h-5 w-5 text-yellow-500" />}
          kpi={bkw.erzeugung}
          einheit="kWh"
          beschreibung="Im Zeitraum"
          parkId="komp-bkw-kpi-erzeugung"
          parkTitel="Balkonkraftwerk · Erzeugung"
        />
        <CommunityVergleichsKPI
          label="Eigenverbrauch"
          icon={<Home className="h-5 w-5 text-green-500" />}
          kpi={bkw.eigenverbrauch}
          einheit="%"
          beschreibung="Direkt genutzt"
          parkId="komp-bkw-kpi-eigenverbrauch"
          parkTitel="Balkonkraftwerk · Eigenverbrauch"
        />
      </div>

      {/* Tipps */}
      <TippsSection tipps={tipps} parkId="komp-bkw-tipps" parkTitel="Balkonkraftwerk · Tipps" />
    </>
  )
}

// =============================================================================
// Hilfskomponenten
// =============================================================================

export function RangBadge({ rang, von }: { rang: number; von: number }) {
  const prozent = (rang / von) * 100

  let bgColor = 'bg-gray-100 dark:bg-gray-800'
  let textColor = 'text-gray-600 dark:text-gray-400'

  if (prozent <= 10) {
    bgColor = 'bg-yellow-100 dark:bg-yellow-900/30'
    textColor = 'text-yellow-600 dark:text-yellow-400'
  } else if (prozent <= 25) {
    bgColor = 'bg-blue-100 dark:bg-blue-900/30'
    textColor = 'text-blue-600 dark:text-blue-400'
  } else if (prozent <= 50) {
    bgColor = 'bg-green-100 dark:bg-green-900/30'
    textColor = 'text-green-600 dark:text-green-400'
  }

  return (
    <div className={`flex items-center gap-1 px-3 py-1 rounded-full ${bgColor}`}>
      <Award className={`h-4 w-4 ${textColor}`} />
      <span className={`text-sm font-medium ${textColor}`}>
        #{fmtZahl(rang, 0)} von {fmtZahl(von, 0)}
      </span>
    </div>
  )
}

/**
 * Dokumentierter Sonderfall der KPICard-SoT (Style-Guide B9): Community-Vergleichs-
 * Kachel mit community_avg-Delta + invertColors-Logik. Bewusst NICHT die zentrale
 * `components/ui/KPICard`, weil die Vergleichsmechanik (Abweichung %, Trend-Färbung)
 * dort nicht hingehört. Farb-/Größenlogik bleibt an die SoT-Konventionen angelehnt.
 */
function CommunityVergleichsKPI({
  label,
  icon,
  kpi,
  einheit,
  beschreibung,
  invertColors,
  large,
  parkId,
  parkTitel,
}: {
  label: string
  icon: React.ReactNode
  kpi?: KPIVergleich | null
  einheit: string
  beschreibung: string
  invertColors?: boolean
  large?: boolean
  /** Element-Park-Doktrin: macht DIESE KPI-Karte einzeln parkbar. Da die Karte
   *  bei `!kpi` null zurückgibt, MUSS der Wrapper INNEN (nach dem null-Guard)
   *  sitzen — sonst stünde ein leerer Park-Div an einer datenlosen Stelle. */
  parkId?: string
  parkTitel?: string
}) {
  if (!kpi) return null

  const hasComparison = kpi.community_avg !== undefined && kpi.community_avg !== null
  const abweichung = hasComparison ? ((kpi.wert - kpi.community_avg!) / kpi.community_avg!) * 100 : null
  const isPositive = abweichung !== null ? (invertColors ? abweichung < 0 : abweichung > 0) : null

  const inhalt = (
    <div className={`bg-gray-50 dark:bg-gray-800 rounded-lg p-4 ${large ? 'md:col-span-1' : ''}`}>
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <span className="text-sm text-gray-500 dark:text-gray-400">{label}</span>
      </div>
      <div className="flex items-baseline gap-2">
        <span className={`font-bold text-gray-900 dark:text-white ${large ? 'text-3xl' : 'text-xl'}`}>
          {fmtZahl(kpi.wert, einheit === '%' ? 1 : einheit === '' ? 1 : 0)}
        </span>
        {einheit && (
          <span className="text-gray-500 dark:text-gray-400">{einheit}</span>
        )}
      </div>
      {hasComparison && abweichung !== null && (
        <div className={`flex items-center gap-1 mt-1 text-sm ${
          isPositive
            ? 'text-green-600 dark:text-green-400'
            : 'text-red-600 dark:text-red-400'
        }`}>
          {isPositive ? (
            <TrendingUp className="h-3 w-3" />
          ) : (
            <TrendingDown className="h-3 w-3" />
          )}
          <span>
            {abweichung >= 0 ? '+' : ''}{fmtZahl(abweichung, 1)} % vs. Ø
          </span>
          {/* F-76 (18.09.2026): ein Ø ohne Grundgesamtheit ist keine Auskunft — der
              Server liefert n seither auf jeder Vergleichsachse (KPIVergleich.von). */}
          {kpi.von != null && (
            <span className="text-gray-400 dark:text-gray-500">
              (Ø von {fmtZahl(kpi.von, 0)} {kpi.von === 1 ? 'Anlage' : 'Anlagen'})
            </span>
          )}
        </div>
      )}
      <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">{beschreibung}</p>
    </div>
  )

  return parkId ? <Parkbar id={parkId} titel={parkTitel ?? label}>{inhalt}</Parkbar> : inhalt
}

function TippsSection({ tipps, parkId, parkTitel }: { tipps: string[]; parkId?: string; parkTitel?: string }) {
  const inhalt = (
    <div className="mt-6 pt-4 border-t border-gray-200 dark:border-gray-700">
      <div className="flex items-center gap-2 mb-3">
        <Lightbulb className="h-5 w-5 text-yellow-500" />
        <span className="font-medium text-gray-700 dark:text-gray-300">Tipps</span>
      </div>
      <ul className="space-y-2">
        {tipps.map((tipp, idx) => (
          <li key={idx} className="flex items-start gap-2 text-sm text-gray-600 dark:text-gray-400">
            <span className="text-primary-500 mt-0.5">•</span>
            <span>{tipp}</span>
          </li>
        ))}
      </ul>
    </div>
  )
  return parkId ? <Parkbar id={parkId} titel={parkTitel ?? 'Tipps'}>{inhalt}</Parkbar> : inhalt
}

// ─── Kopf-Metadaten je Komponente (Untertitel-String für IST/V4) ──────────────

export function speicherUntertitel(benchmark: CommunityBenchmarkResponse): string {
  return `${fmtZahl(benchmark.anlage.speicher_kwh || 0, 0)} kWh Kapazität`
}

export function bkwUntertitel(benchmark: CommunityBenchmarkResponse): string {
  const leistung = benchmark.anlage.bkw_wp
  return leistung ? `${fmtZahl(leistung, 0)} Wp` : 'Mini-PV'
}

export function wallboxUntertitel(benchmark: CommunityBenchmarkResponse): string {
  const leistung = benchmark.anlage.wallbox_kw
  return leistung ? `${fmtZahl(leistung, 0)} kW Ladeleistung` : 'Ladeverhalten'
}

// Re-Export der Icons für die Aufrufer (Card-/Block-Köpfe).
export { Battery, Sun, Home, Plug, Car }
