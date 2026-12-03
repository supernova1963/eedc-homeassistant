/**
 * Vorgehaltene Antworten — Stand-Uhrzeit und «frisch rechnen» (Ladezeiten, Stufe 2 — 3.12.2026).
 *
 * Das Backend hält die fertigen Antworten der schweren Abrufe vor (`backend/core/vorhalten.py`) und nennt an jeder solchen
 * Antwort im Kopf `x-eedc-stand` die Uhrzeit ihrer Rechnung (Ortszeit der Anlage, ISO `JJJJ-MM-TTTHH:MM:SS`). Hier wird
 * sie je Abruf gemerkt (`api/client.ts` meldet sie), und eine Sicht fragt den **ältesten** Stand ihrer Antworten seit
 * ihrer letzten Auswahl ab (`useAeltesterStand`, angezeigt von `v4/StandUhrzeit.tsx`). Der Client rechnet nichts: er
 * vergleicht und zeigt die Zeichenkette des Backends.
 *
 * «Frisch rechnen» (Kopf `x-eedc-frisch`, gleicher Schlüssel): der Daten-Checker bei «Aktualisieren» und nach «Anwenden»
 * (`api/datenCheckLauf.ts`, ausdrücklich je Abruf) und jeder Aktualisieren-Knopf `v4/ReloadButton.tsx` (er ruft selbst
 * `frischAnfordern`: die sichteigenen Abrufe der nächsten `FRISCH_FENSTER_MS`).
 */
import { useEffect, useReducer, useState } from 'react'
import { istHintergrund } from './abrufRuhe'

export const KOPF_STAND = 'x-eedc-stand'
export const KOPF_FRISCH = 'x-eedc-frisch'
export const FRISCH_FENSTER_MS = 2000

interface Gemeldet {
  stand: string
  empfangen: number
}

const staende = new Map<string, Gemeldet>()
const hoerer = new Set<() => void>()
let frischBis = 0

/** Von `api/client.ts` je Antwort mit Kopf `x-eedc-stand` gerufen. */
export function standGemeldet(endpoint: string, stand: string): void {
  staende.set(endpoint, { stand, empfangen: Date.now() })
  hoerer.forEach((h) => h())
}

/** Der älteste Stand der sichteigenen Antworten, die seit `seit` (ms) eingetroffen sind; `null`, wenn keine. */
export function aeltesterStandSeit(seit: number): string | null {
  let aeltester: string | null = null
  staende.forEach((g, endpoint) => {
    if (g.empfangen < seit || istHintergrund(endpoint)) return
    if (aeltester === null || g.stand < aeltester) aeltester = g.stand
  })
  return aeltester
}

/** Die nächsten sichteigenen GET-Abrufe (`FRISCH_FENSTER_MS`) rechnen frisch statt aus der Ablage. */
export function frischAnfordern(): void {
  frischBis = Date.now() + FRISCH_FENSTER_MS
}

/** Soll dieser Abruf frisch gerechnet werden? (`api/client.ts`) */
export function frischGewuenscht(endpoint: string): boolean {
  return Date.now() < frischBis && !istHintergrund(endpoint)
}

/**
 * Der älteste Stand der Antworten einer Sicht seit ihrer letzten Auswahl (`auswahl` = z. B. `${anlageId}:${jahr}-${monat}`).
 * Aktualisiert sich mit jeder eintreffenden Antwort.
 */
export function useAeltesterStand(auswahl: string): string | null {
  const [seit, setSeit] = useState<{ auswahl: string; ab: number }>(() => ({ auswahl, ab: Date.now() }))
  const [, neu] = useReducer((x: number) => x + 1, 0)
  useEffect(() => {
    hoerer.add(neu)
    return () => {
      hoerer.delete(neu)
    }
  }, [])
  useEffect(() => {
    setSeit((s) => (s.auswahl === auswahl ? s : { auswahl, ab: Date.now() }))
  }, [auswahl])
  return seit.auswahl === auswahl ? aeltesterStandSeit(seit.ab) : null
}

/** Nur für Tests. */
export function _vorhaltenZuruecksetzen(): void {
  staende.clear()
  hoerer.clear()
  frischBis = 0
}
