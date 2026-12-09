/**
 * useNeustartWarten — nach «Neustart» (System → Protokolle) auf eedc warten (E5.7 L5, Lab rc29: der Knopf drehte endlos,
 * bis der Anwender die Seite neu lud). Nach dem Aufruf fragt der Hook `/api/health` alle 2 s, höchstens 90 s lang: meldet
 * eedc `healthy`, lädt die Seite neu; nach Ablauf steht der Satz da und der Knopf ist wieder frei.
 *
 * E6.B G1 (Lab rc32 Nr. 8: «dauert ohne Hinweis auf Aktivität etwas, dann blitzt es kurz»): `warten(aufruf)` setzt
 * `wartet` **vor** dem Neustart-Aufruf — Knopf und Satz `NEUSTART_LAEUFT` stehen ab dem ersten Moment, auch solange der
 * Aufruf im Add-on auf den Supervisor wartet. Gefragt wird erst, wenn der Aufruf zurück ist (oder die Verbindung brach):
 * vorher antwortet noch das alte eedc `healthy`, und die Seite lüde neu, bevor der Neustart begonnen hat.
 *
 * Vollbackup S3 (Bauplan 7.12.2026, B-1a (7), noch ohne Oberfläche): `warten(aufruf, { bereit, hoechstensMs })` — statt
 * `/api/health` fragt der Hook `bereit()` (die Ergebnis-Route: lädt erst neu, wenn die Startzeit des antwortenden Prozesses
 * jünger ist als die Bestätigung — `startzeitJuenger`) und wartet länger (`NEUSTART_VOLLBACKUP_HOECHSTENS_MS`: der Start
 * übernimmt dabei das Backup). Ohne Optionen unverändert.
 *
 * Lab-Abnahme L2 (9.12.2026): `bereit()` darf statt `true`/`false` einen Satz liefern — der Neustart kommt nicht (der Supervisor hat
 * ihn abgelehnt); der Hook hört dann auf zu warten und zeigt den Satz als `hinweis`.
 */
import { useEffect, useRef, useState } from 'react'
import { systemApi } from '../api/system'

export const NEUSTART_TAKT_MS = 2000
export const NEUSTART_HOECHSTENS_MS = 90000
export const NEUSTART_ZU_LANG = 'Der Neustart dauert länger als erwartet — Seite neu laden.'
export const NEUSTART_LAEUFT = 'eedc startet neu — die Seite lädt gleich von selbst.'
/** Vollbackup: der Neustart übernimmt das Backup — länger warten (der Auftrag gilt 15 Minuten, Bauplan B-1a (4)). */
export const NEUSTART_VOLLBACKUP_HOECHSTENS_MS = 300000

export interface NeustartOptionen {
  /** Statt `/api/health`: `true`, sobald der neu gestartete Prozess antwortet (Fehler = startet noch); ein Satz ⇒ der Neustart
   *  kommt nicht, der Hook zeigt ihn und wartet nicht weiter. */
  bereit?: () => Promise<boolean | string>
  hoechstensMs?: number
}

/** Ist der antwortende Prozess nach der Bestätigung gestartet? (ISO-Zeiten mit Zeitzone; fehlt eine, nein.) */
export function startzeitJuenger(gestartetAm: string | null | undefined, bestaetigt: string | null | undefined): boolean {
  if (!gestartetAm || !bestaetigt) return false
  const start = Date.parse(gestartetAm)
  const bestaetigung = Date.parse(bestaetigt)
  return Number.isFinite(start) && Number.isFinite(bestaetigung) && start > bestaetigung
}

export function useNeustartWarten(neuLaden: () => void = () => window.location.reload()) {
  const [wartet, setWartet] = useState(false)
  const [hinweis, setHinweis] = useState<string | null>(null)
  const uhr = useRef<ReturnType<typeof setInterval> | null>(null)

  const stopp = () => {
    if (uhr.current) clearInterval(uhr.current)
    uhr.current = null
  }
  useEffect(() => stopp, [])

  const warten = async (aufruf?: () => Promise<unknown>, optionen: NeustartOptionen = {}) => {
    const hoechstens = optionen.hoechstensMs ?? NEUSTART_HOECHSTENS_MS
    const bereit = optionen.bereit ?? (async () => (await systemApi.health()).status === 'healthy')
    stopp()
    setHinweis(null)
    setWartet(true)
    if (aufruf) {
      try { await aufruf() } catch { /* Verbindung bricht ab — erwartet */ }
    }
    const beginn = Date.now()
    uhr.current = setInterval(async () => {
      if (Date.now() - beginn >= hoechstens) {
        stopp()
        setWartet(false)
        setHinweis(NEUSTART_ZU_LANG)
        return
      }
      try {
        const r = await bereit()
        if (typeof r === 'string') {
          stopp()
          setWartet(false)
          setHinweis(r)
        } else if (r) {
          stopp()
          neuLaden()
        }
      } catch { /* eedc startet noch */ }
    }, NEUSTART_TAKT_MS)
  }

  return { wartet, hinweis, warten }
}
