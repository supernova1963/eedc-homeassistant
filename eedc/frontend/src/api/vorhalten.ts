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
 * (`api/datenCheckLauf.ts`, ausdrücklich je Abruf) und jeder Aktualisieren-Knopf `v4/ReloadButton.tsx` über einen
 * **Aktualisieren-Durchgang** (`aktualisieren`).
 *
 * **Durchgang (Lab-Befund rc58, 3.12.2026):** bis dahin rechneten nur die Abrufe der ersten 2 s nach dem Klick frisch, und
 * der Knopf lud nur den Hauptabruf der Sicht — in Cockpit → Monat gingen 2 von 7 vorgehaltenen Abrufen neu hinaus, «Stand»
 * blieb stehen. Jetzt lädt der Knopf **jede eingehängte Abfrage** neu, die sich hier angemeldet hat (`useApiData` meldet
 * jede an, `aktualisierenAnmelden`; die Statuszeile hat ihre eigenen Lader und ist nicht dabei), und der Durchgang bleibt
 * offen, **bis alle diese Ladevorgänge fertig sind** — jeder sichteigene Abruf, der in dieser Zeit beginnt, rechnet frisch,
 * auch einer, der hinter einem anderen wartet oder erst nach einer ersten Antwort gestellt wird. Keine Uhr entscheidet;
 * nur eine Sicherung (`FRISCH_HOECHSTENS_MS`) schließt einen Durchgang, dessen Abruf nie zurückkommt — sonst rechnete
 * danach jeder Abruf frisch und die Ablage wäre still abgeschaltet.
 */
import { useEffect, useReducer, useState } from 'react'
import { istHintergrund } from './abrufRuhe'

export const KOPF_STAND = 'x-eedc-stand'
export const KOPF_FRISCH = 'x-eedc-frisch'
/** Sicherung: ein Durchgang endet spätestens so lange nach dem Klick (ein Abruf hält die Reihe höchstens 30 s, Stufe 1). */
export const FRISCH_HOECHSTENS_MS = 120_000

interface Gemeldet {
  stand: string
  empfangen: number
}

const staende = new Map<string, Gemeldet>()
const hoerer = new Set<() => void>()
/** Lader, die ein «Aktualisieren» neu anstößt (je eingehängter `useApiData`-Abfrage einer). */
const lader = new Set<() => unknown>()
/** Offene Aktualisieren-Durchgänge (frisch, solange > 0). */
let durchgaengeOffen = 0
let durchgangNr = 0
/** Nummer des Durchgangs, solange seine Lader angestoßen werden (synchron im Klick), sonst 0. */
let imAnstoss = 0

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

/** Ein Lader, den «Aktualisieren» neu anstößt (`hooks/useApiData.ts`); er gibt das Versprechen seines Ladevorgangs zurück.
 *  Rückgabe: Abmelden. */
export function aktualisierenAnmelden(fn: () => unknown): () => void {
  lader.add(fn)
  return () => {
    lader.delete(fn)
  }
}

/** Die Nummer des Durchgangs, dessen Lader gerade angestoßen werden (0 außerhalb) — `useApiData` lädt je Durchgang einmal. */
export function durchgangImAnstoss(): number {
  return imAnstoss
}

/**
 * «Aktualisieren»: alle angemeldeten Lader und `zusatz` (die Aktion des Knopfs) neu anstoßen; jeder sichteigene GET-Abruf,
 * der beginnt, bevor der letzte dieser Ladevorgänge fertig ist, rechnet frisch. Erfüllt sich, wenn der Durchgang endet.
 */
export function aktualisieren(zusatz?: () => unknown): Promise<void> {
  durchgangNr += 1
  durchgaengeOffen += 1
  imAnstoss = durchgangNr
  const laeufe: Promise<unknown>[] = []
  const stossAn = (fn: () => unknown) => {
    try {
      laeufe.push(Promise.resolve(fn()))
    } catch (e) {
      laeufe.push(Promise.reject(e))
    }
  }
  try {
    Array.from(lader).forEach(stossAn)
    if (zusatz) stossAn(zusatz)
  } finally {
    imAnstoss = 0
  }
  let offen = true
  const ende = () => {
    if (!offen) return
    offen = false
    durchgaengeOffen -= 1
  }
  const sicherung = setTimeout(ende, FRISCH_HOECHSTENS_MS)
  return Promise.allSettled(laeufe).then(() => {
    clearTimeout(sicherung)
    ende()
  })
}

/** Soll dieser Abruf frisch gerechnet werden? (`api/client.ts`) — solange ein Aktualisieren-Durchgang offen ist. */
export function frischGewuenscht(endpoint: string): boolean {
  return durchgaengeOffen > 0 && !istHintergrund(endpoint)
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
  lader.clear()
  durchgaengeOffen = 0
  imAnstoss = 0
}
