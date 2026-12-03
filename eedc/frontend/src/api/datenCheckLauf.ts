/**
 * Daten-Checker-Lauf je Anlage — ein Lauf zur Zeit, ein Ergebnis für alle (Ladezeiten, Stufe 1, L2 — 2.12.2026).
 *
 * **Defekt (gemessen 2.12.2026):** die Daten-Checker-Seite (`pages/DatenCheckerTeile.tsx`) startete ihren Lauf
 * gleichzeitig mit dem der Statuszeile (`v4/status/useGlobalStatus.ts`), der Block «Daten-Qualität»
 * (`v4/KomponentenTypV4.tsx`) einen weiteren — zwei volle Läufe parallel im selben Backend-Prozess (Seite D1 4,0 s statt
 * 2,1 s, mit HA-Statistik 12,4 statt 6,3 s).
 *
 * **Regel:** je Anlage läuft höchstens ein Lauf. Wer ihn braucht, während er läuft, bekommt sein Ergebnis; jedes Ergebnis
 * geht an alle Hörer (`aufDatenCheck`, die Statuszeile). Die Prüfung selbst bleibt die eine Route
 * `GET /system/daten-check/{id}` (`datenCheckerApi.check`) — nichts wird hier gerechnet oder zwischengespeichert.
 *
 * - `'mitlaufen'` (Seite und Block beim Öffnen, Statuszeile): läuft einer, dessen Ergebnis; sonst ein neuer Lauf.
 * - `'frisch'` («Aktualisieren», nach «Anwenden»): ein Lauf, der **nach** dem Aufruf beginnt — läuft gerade einer, beginnt
 *   der neue nach ihm (sonst zeigte die Seite ein Ergebnis von vor der Änderung); mehrere solche Wünsche in dieser Zeit
 *   teilen sich den einen neuen Lauf. Seit Ladezeiten Stufe 2 rechnet er auch im Backend frisch (Kopf `x-eedc-frisch`) und
 *   ersetzt dort die vorgehaltene Antwort; `'mitlaufen'` nimmt sie (bis 15 min alt).
 */
import { datenCheckerApi, type DatenCheckResponse } from './datenChecker'

export type LaufArt = 'mitlaufen' | 'frisch'
type Hoerer = (r: DatenCheckResponse) => void

const laufend = new Map<number, Promise<DatenCheckResponse>>()
const danach = new Map<number, Promise<DatenCheckResponse>>()
const hoererJe = new Map<number, Set<Hoerer>>()

function starte(anlageId: number, frisch = false): Promise<DatenCheckResponse> {
  const p = datenCheckerApi.check(anlageId, frisch).then((r) => {
    hoererJe.get(anlageId)?.forEach((h) => h(r))
    return r
  })
  laufend.set(anlageId, p)
  const ende = () => { if (laufend.get(anlageId) === p) laufend.delete(anlageId) }
  p.then(ende, ende)
  return p
}

export function datenCheckLauf(anlageId: number, art: LaufArt = 'mitlaufen'): Promise<DatenCheckResponse> {
  const wartend = danach.get(anlageId)
  if (wartend) return wartend
  const l = laufend.get(anlageId)
  if (!l) return starte(anlageId, art === 'frisch')
  if (art === 'mitlaufen') return l
  const n = l.then(() => undefined, () => undefined).then(() => {
    danach.delete(anlageId)
    return starte(anlageId, true)
  })
  danach.set(anlageId, n)
  return n
}

/** Hört auf jedes Ergebnis eines Laufs dieser Anlage; gibt die Abmeldung zurück. */
export function aufDatenCheck(anlageId: number, hoerer: Hoerer): () => void {
  let s = hoererJe.get(anlageId)
  if (!s) { s = new Set(); hoererJe.set(anlageId, s) }
  s.add(hoerer)
  return () => { hoererJe.get(anlageId)?.delete(hoerer) }
}

/** Nur für Tests: alle Läufe und Hörer vergessen. */
export function _datenCheckLaufZuruecksetzen(): void {
  laufend.clear()
  danach.clear()
  hoererJe.clear()
}
