/**
 * Abruf-Ruhe — wann der Inhalt einer Sicht da ist (Ladezeiten, Stufe 1, L1 — 2.12.2026).
 *
 * **Defekt (gemessen 2.12.2026):** beim App-Start rief die Statuszeile (`v4/status/useGlobalStatus.ts`) den vollen
 * Daten-Checker in derselben Millisekunde wie die Sicht; beide rechnen im selben Backend-Prozess, der Inhalt der Sicht
 * kam dadurch 0,5–5,2 s später (mit HA-Statistik bis 7,3 s).
 *
 * **Regel:** der Daten-Checker der Statuszeile beginnt erst, wenn **kein sichteigener Abruf mehr offen ist**. Gezählt
 * wird an der einen Stelle, durch die alle eedc-Abrufe gehen (`api/client.ts`). Nicht sichteigen sind die Abrufe der
 * Shell und der Statuszeile selbst (`HINTERGRUND`) — sie tragen keinen Inhalt einer Sicht.
 *
 * «Ruhe» heißt: seit `RUHE_MS` (2 s) kein sichteigener Abruf offen, und seit dem Warten wurde mindestens einer gestellt
 * (sonst stünde die Statuszeile schon bereit, während der Code der Sicht noch lädt). Stellt die Sicht binnen
 * `OHNE_ABRUF_MS` keinen Abruf (Hilfe, leere Sicht), gilt die Ruhe danach trotzdem.
 *
 * **Warum 2 s (Entscheid nach Messung 2.12.2026, Mess-Datensatz D1, App-Start auf Cockpit → Tag, dann Klick in Jahr/Monat):**
 * mit 500 ms begann der Checker, bevor der Anwender den zweiten Klick setzte; dessen schwere Abrufe warteten dann hinter ihm
 * (Klick 0,8 s nach dem ersten Inhalt: Jahr 5,0 s statt 3,5 s, mit HA-Statistik 11,4 s statt 5,3 s). Mit 2 s Ruhe wartet bei
 * einem Klick bis 2 s nach dem Inhalt nichts (Jahr 3,3–3,4 s, mit HA 5,2–5,3 s); klickt er später, kann der laufende
 * Checker die Sicht weiter aufhalten (offene Grenze; ein Abbruch des laufenden Checkers ist nicht sicher gebaut).
 *
 * **Obere Schranke (Nachtrag 2.12.2026, Einwertung Master):** spätestens `WARTEN_HOECHSTENS_MS` (20 s) nach Beginn des Wartens
 * gilt die Ruhe auch ohne 2 s Pause — sonst begänne der Checker in einer Sicht, die dauernd fragt, nie (Cockpit → Live fragt
 * alle 5 s; dauert ein Live-Abruf auf einer langsamen Box länger als etwa 3 s, entstünde nie eine Pause von 2 s).
 */

/** Abrufe der Shell/Statuszeile — zählen nicht als Inhalt einer Sicht (Pfad ohne `./api`, ohne Abfrageteil). */
const HINTERGRUND: RegExp[] = [
  /^\/anlagen\/(\d+)?$/,
  /^\/sperre\/status$/,
  /^\/updates\/check$/,
  /^\/live\/mqtt\/status$/,
  /^\/monatsabschluss\/naechster\/\d+$/,
  /^\/system\/daten-check\/\d+$/,
]

export const RUHE_MS = 2000
export const OHNE_ABRUF_MS = 3000
export const WARTEN_HOECHSTENS_MS = 20_000
const TAKT_MS = 100

let offen = 0
let begonnen = 0
let letzteBewegung = 0

/** Abruf der Shell/Statuszeile (kein Inhalt einer Sicht)? Auch `api/vorhalten.ts` (Stand der Sicht). */
export function istHintergrund(endpoint: string): boolean {
  const pfad = endpoint.split('?')[0]
  return HINTERGRUND.some((m) => m.test(pfad))
}

/** Von `api/client.ts` je Abruf gerufen; die zurückgegebene Funktion meldet das Ende (genau einmal wirksam). */
export function abrufBeginnt(endpoint: string): () => void {
  if (istHintergrund(endpoint)) return () => {}
  offen += 1
  begonnen += 1
  letzteBewegung = Date.now()
  let beendet = false
  return () => {
    if (beendet) return
    beendet = true
    offen -= 1
    letzteBewegung = Date.now()
  }
}

/** Wartet auf Ruhe (s. Kopf). `abbrechen` beendet das Warten, ohne dass `fertig` sich erfüllt. */
export function warteAufAbrufRuhe(): { fertig: Promise<void>; abbrechen: () => void } {
  const start = Date.now()
  const begonnenBeiStart = begonnen
  let gesehen = offen > 0
  let takt: ReturnType<typeof setInterval> | undefined
  const fertig = new Promise<void>((resolve) => {
    takt = setInterval(() => {
      const jetzt = Date.now()
      if (offen > 0 || begonnen > begonnenBeiStart) gesehen = true
      if (jetzt - start >= WARTEN_HOECHSTENS_MS) {
        clearInterval(takt)
        resolve()
        return
      }
      if (offen > 0) return
      const ruhig = jetzt - Math.max(letzteBewegung, start) >= RUHE_MS
      if (ruhig && (gesehen || jetzt - start >= OHNE_ABRUF_MS)) {
        clearInterval(takt)
        resolve()
      }
    }, TAKT_MS)
  })
  return { fertig, abbrechen: () => clearInterval(takt) }
}

/** Nur für Tests: Zähler auf null. */
export function _abrufRuheZuruecksetzen(): void {
  offen = 0
  begonnen = 0
  letzteBewegung = 0
}
