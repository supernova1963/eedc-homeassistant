/**
 * Start-Sicht — eedc öffnet die zuletzt gezeigte Sicht (N-834, Go Gernot 4.12.2026).
 *
 * Anlass (Ingress-Messung 4.12.2026): Home Assistant entfernt den eedc-Rahmen beim Wechsel auf ein anderes Dashboard; die
 * Rückkehr lädt ihn ohne Hash neu, eedc stand jedes Mal wieder auf Live (43 von 43 Öffnungen). Seitdem gilt:
 *
 * - **Gemerkt** wird die Route (Pfad und nur die Parameter `h`, `block`, `doc`) im Browser-Speicher unter
 *   `eedc-start:sicht` — erst bei einer Navigation **nach** der ersten Adresse (der Start-Hash einer Dashboard-Karte
 *   oder eines Deep-Links wird nie gemerkt), nie in einer Deep-Link-Ansicht (`?fokus=`). Datum, Monat, Jahr, Sprungziele
 *   (`datum`, `jahr`, `monat`, `karte`, `erfassen`, `plan`, `operation`) werden bewusst nicht gemerkt: ein Tag von gestern
 *   als Start wäre falsch.
 * - **Gelesen** wird sie nur von der Index-Route `/` (Start ohne Hash bzw. `#/`). Ein Hash mit Sicht-Pfad gewinnt immer.
 *   Gültig ist nur, was eine echte Route trifft (`REAL_ROUTE_PATHS`, Cockpit nur mit einer der fünf Zeit-Sichten); sonst
 *   und ohne lesbaren Speicher: Live.
 * - Die Anlage merkt sich `useSelectedAnlage` getrennt — beides zusammen ergibt «dieselbe Anlage, dieselbe Sicht».
 */
import { useEffect, useRef } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { liesSpeicher, schreibeSpeicher } from '../lib/browserSpeicher'
import { REAL_ROUTE_PATHS } from './routeManifest'

export const START_SICHT_SCHLUESSEL = 'eedc-start:sicht'
export const START_RUECKFALL = '/cockpit/live'
const GEMERKTE_PARAMETER = ['h', 'block', 'doc']
const COCKPIT_ZEITEN = new Set(['live', 'tag', 'monat', 'jahr', 'aussicht'])

function segmente(pfad: string): string[] {
  return pfad.replace(/^\/+/, '').split('/').filter(Boolean)
}

function istEchteRoute(pfad: string): boolean {
  const t = segmente(pfad)
  if (t.length === 0) return false
  if (t[0] === 'cockpit' && t.length === 2 && !COCKPIT_ZEITEN.has(t[1])) return false
  return REAL_ROUTE_PATHS.some((muster) => {
    const p = segmente(muster)
    return p.length === t.length && p.every((s, i) => s.startsWith(':') || s === t[i])
  })
}

/** Die zu merkende Form einer Adresse (`/pfad?h=…`), `null` für eine Deep-Link-Ansicht oder einen Pfad ohne Sicht. */
export function sichtZumMerken(pfad: string, suche: string): string | null {
  const q = new URLSearchParams(suche)
  if (q.has('fokus') || !istEchteRoute(pfad)) return null
  const behalten = new URLSearchParams()
  GEMERKTE_PARAMETER.forEach((n) => {
    const w = q.get(n)
    if (w) behalten.set(n, w)
  })
  const rest = behalten.toString()
  return '/' + segmente(pfad).join('/') + (rest ? `?${rest}` : '')
}

/** Die Start-Sicht: die gemerkte, wenn sie gültig ist; sonst Live. */
export function startSicht(): string {
  const roh = liesSpeicher(START_SICHT_SCHLUESSEL)
  if (!roh || !roh.startsWith('/')) return START_RUECKFALL
  const [pfad, suche = ''] = roh.split('?', 2)
  return sichtZumMerken(pfad, suche ? `?${suche}` : '') ?? START_RUECKFALL
}

/** Index-Route `/`: weiter zur Start-Sicht. */
export function StartSichtWeiche() {
  return <Navigate to={startSicht()} replace />
}

/** Merkt jede Sicht, zu der nach der ersten Adresse navigiert wird (im HashRouter eingehängt, rendert nichts). */
export function StartSichtMerker() {
  const { pathname, search } = useLocation()
  const erste = useRef<string | null>(null)
  const bewegt = useRef(false)
  useEffect(() => {
    const adresse = pathname + search
    if (erste.current === null) erste.current = adresse
    // Die erste Adresse (auch ein zweiter Effekt-Lauf auf ihr, React StrictMode) wird nicht gemerkt — erst ab der
    // ersten Navigation, danach jede, auch zurück auf die erste.
    if (!bewegt.current && adresse === erste.current) return
    bewegt.current = true
    const sicht = sichtZumMerken(pathname, search)
    if (sicht) schreibeSpeicher(START_SICHT_SCHLUESSEL, sicht)
  }, [pathname, search])
  return null
}
