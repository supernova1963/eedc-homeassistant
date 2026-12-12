/**
 * Sonnenbahn und Korrekturprofil — eigener Block in *Auswertungen → Prognose*, nach «Prognosegüte» (Parkbar-Kennung
 * `card:heatmap`; bis 4.3.x «Korrekturprofil-Heatmap», bis 12.12.2026 eine Karte im Block «Prognosegüte»).
 * «App: Prognose-Seiten», fünfte Stufe «Abnahme», Go Gernot 12.12.2026 (Konzept `plans/konzept-sonnenbahn-2026-12-12.md`, E1;
 * eigener Block: Gernots Wort 12.12.2026).
 *
 * Zwei Ansichten über den eigenen Umschalter «Diagramm | Tabelle» im Kopf des Blocks und im Fokus (`ansicht`):
 * - **Diagramm** (`KorrekturprofilSonnenbahn`): die Sonnenbahn mit Horizont, den Feldern des Korrekturprofils und dem
 *   Faktor, mit dem eedc jede Stunde von heute rechnet — aus `GET …/sonnenbahn`.
 * - **Tabelle**: das Raster je Wetterklasse (Azimut × Elevation, eine Kachel je Feld) bzw. «Saison» (Monat × Stunde)
 *   aus `GET …/profile`; blass, was gesammelt ist, aber noch nicht wirkt (`wirkt` der Sonnenbahn-Antwort bzw.
 *   `saison[].wirkt`), im Tooltip die Stunden je Feld.
 * Reiter mit Anzahl der Felder, Vorwahl «Alle». Empty-State ohne Profil: «Neu aggregieren» stößt eine Aggregation an.
 * Keine eigene Überschrift — die trägt der Blockkopf (`SONNENBAHN_TITEL`, gesetzt in `v4/AuswertungenPrognoseV4.tsx`).
 *
 * Strikt eedc-intern (kein Quellen-Vergleich, siehe Tom-HA-Versprechen).
 */
import { useEffect, useMemo, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { Button, Card } from '../../components/ui'
import { ScrollSchatten } from '../../components/ui/ScrollSchatten'
import { fmtZahl, korrekturFaktorFarbe, SONNENBAHN_FARBEN } from '../../lib'
import { useTheme } from '../../context/ThemeContext'
import type { BlockAnsicht } from '../../components/blocks/types'
import {
  aggregateKorrekturprofil,
  getProfile,
  getSonnenbahn,
  ProfilEintrag,
  SonnenbahnAntwort,
  SonnenbahnFeld,
} from '../../api/korrekturprofil'
import { KorrekturprofilSonnenbahn } from './KorrekturprofilSonnenbahn'
import {
  LADE_TEXT, OHNE_KOORDINATEN, SONNENBAHN_EINLEITUNG, SONNENBAHN_REITER, TABELLE_EINLEITUNG,
  feldTitel, reiterText, sonnenbahnSaetze, standText, type SonnenbahnReiter,
} from './sonnenbahnTexte'

interface Props {
  anlageId: number
  /** Wahl des Umschalters «Diagramm | Tabelle» des Blocks (Standard: Diagramm). */
  ansicht?: BlockAnsicht
}

type Sicht = SonnenbahnReiter

// Sichtbare Bin-Range — Tageslicht-relevant
const AZIMUT_MIN = 60
const AZIMUT_MAX = 290
const ELEVATION_MIN = 0
const ELEVATION_MAX = 80
const STEP = 10

// Saison-Sicht: sichtbare Stunden-Slots (Backward: Slot h = [h-1, h) Uhr)
const SAISON_STUNDE_MIN = 5
const SAISON_STUNDE_MAX = 21

const MONAT_KURZ = [
  '', 'Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun',
  'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez',
]

function formatDatum(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    const d = new Date(iso)
    return d.toLocaleString('de-DE', {
      day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function KorrekturprofilHeatmapCard({ anlageId, ansicht = 'chart' }: Props) {
  const [profile, setProfile] = useState<ProfilEintrag[] | null>(null)
  const [loading, setLoading] = useState(true)
  const [aggregating, setAggregating] = useState(false)
  const [aggregateMsg, setAggregateMsg] = useState<string | null>(null)
  const [aggregateError, setAggregateError] = useState<string | null>(null)
  const [sicht, setSicht] = useState<Sicht>('alle')
  const [bahn, setBahn] = useState<SonnenbahnAntwort | null>(null)
  const [bahnFehler, setBahnFehler] = useState(false)
  const { isDark } = useTheme()
  const diagramm = ansicht !== 'tabelle'

  // D11-9(b): `silent` = ohne Voll-Spinner neu laden → nach „Neu aggregieren" bleibt
  // die Heatmap stehen und die Daten werden in-place getauscht (kein „Zucken"); das
  // Feedback liefert der „Aggregiert…"-Button-State.
  const reload = async (silent = false) => {
    if (!silent) setLoading(true)
    try {
      const [res, sb] = await Promise.all([getProfile(anlageId), getSonnenbahn(anlageId).catch(() => null)])
      setProfile(res.profile)
      if (sb) setBahn(sb)
    } finally {
      if (!silent) setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    getProfile(anlageId).then(res => {
      if (!cancelled) setProfile(res.profile)
    }).catch(() => {
      if (!cancelled) setProfile([])
    }).finally(() => {
      if (!cancelled) setLoading(false)
    })
    return () => { cancelled = true }
  }, [anlageId])

  useEffect(() => {
    let cancelled = false
    setBahn(null)
    setBahnFehler(false)
    getSonnenbahn(anlageId).then(res => {
      if (!cancelled) setBahn(res)
    }).catch(() => {
      if (!cancelled) setBahnFehler(true)
    })
    return () => { cancelled = true }
  }, [anlageId])

  const handleAggregate = async () => {
    setAggregating(true)
    setAggregateMsg(null)
    setAggregateError(null)
    try {
      const res = await aggregateKorrekturprofil(anlageId)
      if (res.status === 'ok') {
        setAggregateMsg(
          `${res.tage_eingegangen ?? 0} Tage, ` +
          `${res.bins_sonnenstand_wetter ?? 0} Bins (mit Wetter), ` +
          `${res.bins_stunde ?? 0} Zellen (Saison), ` +
          `${res.bins_sonnenstand ?? 0} Bins (Sonnenstand), ` +
          `Skalar ${fmtZahl(res.skalar, 3)}`
        )
        await reload(true)
      } else {
        setAggregateError(res.grund ?? 'Aggregator übersprungen')
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e)
      setAggregateError(msg)
    } finally {
      setAggregating(false)
    }
  }

  const sw = profile?.find(p => p.profil_typ === 'sonnenstand_wetter')
  const son = profile?.find(p => p.profil_typ === 'sonnenstand')
  const stundeP = profile?.find(p => p.profil_typ === 'stunde')
  const skalar = profile?.find(p => p.profil_typ === 'skalar')

  // Saison-Sicht (stunde-Profil): Monat × Stunde
  const saisonHeat = useMemo(() => {
    type Cell = { faktor: number | null; n: number }
    const matrix: Record<number, Record<number, Cell>> = {}
    const f = (stundeP?.faktoren as Record<string, Record<string, number>>) ?? {}
    const n = (stundeP?.datenpunkte_pro_bin as Record<string, number>) ?? {}
    for (const monatKey of Object.keys(f)) {
      const monat = Number(monatKey)
      if (!Number.isInteger(monat) || monat < 1 || monat > 12) continue
      for (const stundeKey of Object.keys(f[monatKey] ?? {})) {
        const stunde = Number(stundeKey)
        matrix[monat] ??= {}
        matrix[monat][stunde] = {
          faktor: f[monatKey][stundeKey],
          n: n[`${monatKey}_${stundeKey}`] ?? 0,
        }
      }
    }
    return matrix
  }, [stundeP])

  // Heatmap-Daten für aktive Sonnenstand-Sicht aufbauen — die Felder der Sonnenbahn-Antwort tragen `wirkt` und die
  // Stunden; ohne sie (Antwort fehlt) wie bisher aus dem Profil.
  const heat = useMemo(() => {
    type Cell = { faktor: number | null; n: number; feld?: SonnenbahnFeld }
    const matrix: Record<number, Record<number, Cell>> = {}
    if (sicht === 'saison') {
      return matrix // eigene Render-Branch über saisonHeat
    }
    const ausBahn = bahn?.felder?.[sicht]
    if (ausBahn) {
      for (const f of ausBahn) {
        matrix[f.hoehe] ??= {}
        matrix[f.hoehe][f.az_bin] = { faktor: f.faktor, n: f.stunden, feld: f }
      }
      return matrix
    }
    if (sicht === 'alle') {
      const f = (son?.faktoren as Record<string, number>) ?? {}
      const n = (son?.datenpunkte_pro_bin as Record<string, number>) ?? {}
      for (const key of Object.keys(f)) {
        const m = key.match(/^(\d+)_(\d+)$/)
        if (!m) continue
        const az = Number(m[1]), el = Number(m[2])
        matrix[el] ??= {}
        matrix[el][az] = { faktor: f[key], n: n[key] ?? 0 }
      }
    } else {
      const f = (sw?.faktoren as Record<string, number>) ?? {}
      const n = (sw?.datenpunkte_pro_bin as Record<string, number>) ?? {}
      const suffix = `_${sicht}`
      for (const key of Object.keys(f)) {
        if (!key.endsWith(suffix)) continue
        const m = key.replace(suffix, '').match(/^(\d+)_(\d+)$/)
        if (!m) continue
        const az = Number(m[1]), el = Number(m[2])
        matrix[el] ??= {}
        matrix[el][az] = { faktor: f[key], n: n[key] ?? 0 }
      }
    }
    return matrix
  }, [sicht, sw, son, bahn])
  const saisonWirkt = useMemo(() => new Map((bahn?.saison ?? []).map((m) => [m.monat, m])), [bahn])
  const zellFarbe = (f: number | null) => korrekturFaktorFarbe(f, isDark, bahn?.grenzen?.faktor_min, bahn?.grenzen?.faktor_max)
  const zellText = (isDark ? SONNENBAHN_FARBEN.dark : SONNENBAHN_FARBEN.light).pilleText

  const azimute: number[] = []
  // Spalten wenigstens 60–290°, weiter, wenn Felder außerhalb liegen (sonst fehlten sie in der Tabelle, stünden aber im
  // Diagramm und in der Zählung des Reiters).
  const azBins = Object.values(heat).flatMap((zeile) => Object.keys(zeile).map(Number))
  const azVon = Math.min(AZIMUT_MIN, ...azBins)
  const azBis = Math.max(AZIMUT_MAX, ...azBins)
  const elBis = Math.max(ELEVATION_MAX, ...Object.keys(heat).map(Number))
  for (let a = azVon; a <= azBis; a += STEP) azimute.push(a)
  const elevationen: number[] = []
  for (let e = elBis; e >= ELEVATION_MIN; e -= STEP) elevationen.push(e)
  const saisonStunden: number[] = []
  for (let h = SAISON_STUNDE_MIN; h <= SAISON_STUNDE_MAX; h += 1) saisonStunden.push(h)
  const monate = Array.from({ length: 12 }, (_, i) => i + 1)

  const isEmpty = !loading && (!profile || profile.length === 0)
  const swFaktoren = (sw?.faktoren as Record<string, number>) ?? {}
  const sFaktoren = (son?.faktoren as Record<string, number>) ?? {}
  const stZellen = (stundeP?.datenpunkte_pro_bin as Record<string, number>) ?? {}
  const hatBins =
    Object.keys(swFaktoren).length > 0 ||
    Object.keys(sFaktoren).length > 0 ||
    Object.keys(stZellen).length > 0
  const nurSkalar = !loading && !isEmpty && !hatBins && skalar?.faktor_skalar != null

  return (
    <Card>
      {/* Keine eigene Überschrift: der Kopf des Blocks «Sonnenbahn und Korrekturprofil» (und des Vollbilds) trägt sie
          (Entscheid Master-Sitzung 12.12.2026, H2). */}
      <div className="flex justify-end mb-2" data-testid="sonnenbahn-kartenkopf">
        {/* D12-13: kein nativer `title` mehr — der lange Hinweis ragte am rechten
            Seitenrand aus dem Viewport. Dieselbe Erklärung („Datenbasis: Day-Ahead-
            Snapshots + stündliche Wetter-Historie") steht sichtbar im Kartentext unten. */}
        <Button size="sm" onClick={handleAggregate} loading={aggregating}>
          {!aggregating && <RefreshCw className="h-3.5 w-3.5 mr-1.5 max-sm:hidden" />}
          {aggregating ? 'Aggregiert…' : 'Neu aggregieren'}
        </Button>
      </div>

      <div className="text-xs text-gray-500 dark:text-gray-400 mb-3">
        {diagramm ? SONNENBAHN_EINLEITUNG : TABELLE_EINLEITUNG}
      </div>

      {loading && (
        <div className="text-xs text-gray-400 dark:text-gray-500">Lädt Profile…</div>
      )}

      {/* Das Diagramm steht auch ohne Korrekturprofil (Bahn, Horizont, Sonne); nur die Tabelle braucht Felder. */}
      {diagramm && !loading && bahn && !bahn.hat_koordinaten && (
        <p className="text-xs text-gray-500 dark:text-gray-400" data-testid="sonnenbahn-ohne-koordinaten">{OHNE_KOORDINATEN}</p>
      )}
      {diagramm && !loading && !bahn && (
        <div className="text-xs text-gray-400 dark:text-gray-500">{bahnFehler ? 'Sonnenbahn nicht abrufbar.' : LADE_TEXT}</div>
      )}

      {isEmpty && !loading && !diagramm && (
        <div className="text-xs text-gray-500">
          Noch kein Korrekturprofil. eedc rechnet es jede Nacht um 02:30 Uhr
          neu, aus den Tagen, für die eedc am Vortag die rohe Prognose gespeichert
          hat und gemessene Stundenwerte vorliegen; Felder entstehen, sobald genug
          solche Stunden beisammen sind. „Neu aggregieren“ oben startet die
          Rechnung sofort.
        </div>
      )}

      {nurSkalar && (
        <div className="text-xs text-gray-500 mb-3 p-2 rounded bg-blue-50 dark:bg-blue-900/20">
          Bisher wirkt nur der Skalar des Korrekturprofils
          (×{fmtZahl(skalar?.faktor_skalar, 3)}). Die Felder je Sonnenstand und
          Wetter entstehen aus den gespeicherten Stundenprofilen der Prognose und
          füllen sich über die nächsten Wochen; ein Feld wirkt ab 10 Stunden
          (Sonnenstand × Wetter) bzw. 15 Stunden (Sonnenstand).
        </div>
      )}

      {!loading && (!isEmpty || (diagramm && !!bahn?.hat_koordinaten)) && (
        <>
          {/* Klassen-Tabs — D11-13: auf schmalen Screens (iPhone SE) ragten die 5 Labels
              aus dem Fenster → horizontal scrollbar statt Überlauf. */}
          {/* D12-13: horizontal scrollbare Tab-Zeile bekommt den Links/Rechts-Fade
              (ScrollSchatten) als Affordanz „da kommt noch was" — überlauf-getrieben,
              Karten-Fläche als Maske. */}
          <ScrollSchatten achse="horizontal" fadeFrom="from-white dark:from-gray-800"
            className="flex gap-1 mb-3 border-b border-gray-200 dark:border-gray-700">
            {SONNENBAHN_REITER.map(k => (
              <button
                key={k.key}
                type="button"
                onClick={() => setSicht(k.key)}
                className={`px-3 py-1 text-xs font-medium border-b-2 -mb-px transition-colors whitespace-nowrap shrink-0 ${
                  sicht === k.key
                    ? 'border-orange-500 text-orange-600 dark:text-orange-400'
                    : 'border-transparent text-gray-500 hover:text-gray-700 dark:hover:text-gray-300'
                }`}
              >
                {reiterText(k.key, k.label, bahn)}
              </button>
            ))}
          </ScrollSchatten>

          {diagramm && bahn?.hat_koordinaten && <KorrekturprofilSonnenbahn antwort={bahn} reiter={sicht} />}

          {/* Heatmap */}
          {diagramm ? null : sicht !== 'saison' ? (
            <ScrollSchatten achse="horizontal" fadeFrom="from-white dark:from-gray-800">
              <table className="text-[10px] border-collapse">
                <thead>
                  <tr>
                    {/* D12-6: dark:bg-gray-900 wirkte als tief-schwarzer Block gegen die
                        gray-800-Card → auf Card-Surface angeglichen (dezent, kein Schwarz). */}
                    <th className="text-right pr-1 font-medium text-gray-400 dark:text-gray-500 sticky left-0 bg-white dark:bg-gray-800">
                      Elev↓ \ Az→
                    </th>
                    {azimute.map(az => (
                      <th key={az} className="px-0.5 py-0.5 font-normal text-gray-400 dark:text-gray-500 text-center" style={{ minWidth: 22 }}>
                        {az}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {elevationen.map(el => (
                    <tr key={el}>
                      {/* D12-6: siehe oben — Card-Surface statt gray-900 (kein Schwarz). */}
                      <td className="text-right pr-1 text-gray-400 dark:text-gray-500 font-mono sticky left-0 bg-white dark:bg-gray-800">
                        {el}°
                      </td>
                      {azimute.map(az => {
                        const cell = heat[el]?.[az]
                        const f = cell?.faktor ?? null
                        const n = cell?.n ?? 0
                        const blass = cell?.feld != null && !cell.feld.wirkt
                        return (
                          <td
                            key={az}
                            className="text-center align-middle font-mono text-[9px]"
                            data-wirkt={cell?.feld ? (blass ? 'nein' : 'ja') : undefined}
                            style={{
                              backgroundColor: zellFarbe(f),
                              color: f != null ? zellText : 'transparent',
                              opacity: blass ? 0.45 : 1,
                              minWidth: 22,
                              height: 18,
                              border: '1px solid rgba(255,255,255,0.4)',
                            }}
                            title={
                              f == null ? ''
                                : cell?.feld && bahn ? feldTitel(cell.feld, bahn.grenzen)
                                  : `Richtung ${az}–${az + STEP}°, Höhe ${el}–${el + STEP}°: ×${fmtZahl(f, 2)} · ${n} ${n === 1 ? 'Stunde' : 'Stunden'}`
                            }
                          >
                            {f != null ? fmtZahl(f, 2) : ''}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </ScrollSchatten>
          ) : (
            <ScrollSchatten achse="horizontal" fadeFrom="from-white dark:from-gray-800">
              <table className="text-[10px] border-collapse">
                <thead>
                  <tr>
                    {/* D12-6: siehe oben — Card-Surface statt gray-900 (kein Schwarz). */}
                    <th className="text-right pr-1 font-medium text-gray-400 dark:text-gray-500 sticky left-0 bg-white dark:bg-gray-800">
                      Monat \ Slot→
                    </th>
                    {saisonStunden.map(h => (
                      <th key={h} className="px-0.5 py-0.5 font-normal text-gray-400 dark:text-gray-500 text-center" style={{ minWidth: 22 }}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {monate.map(m => (
                    <tr key={m}>
                      {/* D12-6: siehe oben — Card-Surface statt gray-900 (kein Schwarz). */}
                      <td className="text-right pr-1 text-gray-400 dark:text-gray-500 font-mono sticky left-0 bg-white dark:bg-gray-800">
                        {MONAT_KURZ[m]}
                      </td>
                      {saisonStunden.map(h => {
                        const cell = saisonHeat[m]?.[h]
                        const f = cell?.faktor ?? null
                        const n = cell?.n ?? 0
                        const monat = saisonWirkt.get(m)
                        const blass = monat != null && !monat.wirkt
                        return (
                          <td
                            key={h}
                            className="text-center align-middle font-mono text-[9px]"
                            style={{
                              backgroundColor: zellFarbe(f),
                              color: f != null ? zellText : 'transparent',
                              opacity: blass ? 0.45 : 1,
                              minWidth: 22,
                              height: 18,
                              border: '1px solid rgba(255,255,255,0.4)',
                            }}
                            title={
                              f != null
                                ? `${MONAT_KURZ[m]}, ${h - 1}–${h} Uhr: ×${fmtZahl(f, 2)} · ${n} Stunden`
                                  + (monat ? ` · im Monat ${monat.stunden} Stunden, ${monat.wirkt ? 'wirkt' : `wirkt ab ${bahn?.schwellen?.stunde_monat ?? 50}, noch nicht`}` : '')
                                : ''
                            }
                          >
                            {f != null ? fmtZahl(f, 2) : ''}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </ScrollSchatten>
          )}

          {/* Legende (Tabelle) */}
          {!diagramm && (
            <div className="flex items-center gap-2 mt-2 text-[10px] text-gray-500">
              <span>{fmtZahl(bahn?.grenzen?.faktor_min ?? 0.5, 1)}</span>
              <div
                className="h-2 flex-1 rounded"
                style={{
                  background: `linear-gradient(to right, ${zellFarbe(bahn?.grenzen?.faktor_min ?? 0.5)} 0%, ${zellFarbe(1)} 50%, ${zellFarbe(bahn?.grenzen?.faktor_max ?? 1.3)} 100%)`,
                }}
              />
              <span>{fmtZahl(bahn?.grenzen?.faktor_max ?? 1.3, 1)}</span>
            </div>
          )}

          {bahn?.hat_koordinaten && (
            <div className="mt-3 space-y-1 text-xs text-gray-600 dark:text-gray-400" data-testid="sonnenbahn-saetze">
              <p>{sonnenbahnSaetze(bahn, sicht, diagramm).join(' ')}</p>
              <p className="text-[11px] text-gray-400 dark:text-gray-500">{standText(bahn)}</p>
            </div>
          )}

          {/* Stats */}
          <div className="mt-3 grid grid-cols-2 sm:grid-cols-5 gap-2 text-[11px] text-gray-600 dark:text-gray-400">
            <div>
              <div className="text-gray-400 dark:text-gray-500">Tage eingegangen</div>
              <div className="font-mono">{sw?.tage_eingegangen ?? 0}</div>
            </div>
            <div>
              <div className="text-gray-400 dark:text-gray-500">Bins (×Wetter)</div>
              <div className="font-mono">{Object.keys(sw?.faktoren ?? {}).length}</div>
            </div>
            <div>
              <div className="text-gray-400 dark:text-gray-500">Zellen (Saison)</div>
              <div className="font-mono">{Object.keys(stZellen).length}</div>
            </div>
            <div>
              <div className="text-gray-400 dark:text-gray-500">Bins (Sonnenstand)</div>
              <div className="font-mono">{Object.keys(son?.faktoren ?? {}).length}</div>
            </div>
            <div>
              <div className="text-gray-400 dark:text-gray-500">Skalar (Fallback)</div>
              <div className="font-mono">
                {skalar?.faktor_skalar != null ? fmtZahl(skalar.faktor_skalar, 3) : '—'}
              </div>
            </div>
          </div>

          <div className="mt-2 text-[10px] text-gray-400 dark:text-gray-500">
            Aktualisiert: {formatDatum(sw?.aktualisiert_am ?? stundeP?.aktualisiert_am ?? son?.aktualisiert_am ?? skalar?.aktualisiert_am)}
          </div>
        </>
      )}

      {aggregateMsg && (
        <div className="mt-3 text-xs text-green-700 dark:text-green-400">
          ✓ {aggregateMsg}
        </div>
      )}
      {aggregateError && (
        <div className="mt-3 text-xs text-red-600 dark:text-red-400">
          Fehler: {aggregateError}
        </div>
      )}
    </Card>
  )
}
