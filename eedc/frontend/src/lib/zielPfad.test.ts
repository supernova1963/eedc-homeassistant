/**
 * W-5/W-3 (Etappe E5): der Client bildet den Pfad eines Sprung-Ziels wie das Backend (`link_aus_ziel`) — jedes Ziel des
 * Exports `backend/tests/fixtures/sprungziele.json` (Abschnitt `pfade`, aus den Ziel-Bauern erzeugt) ergibt denselben Pfad.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { CheckZiel } from '../api/datenChecker'
import { zielPfad } from './zielPfad'

const EXPORT = JSON.parse(readFileSync(join(__dirname, '../../../backend/tests/fixtures/sprungziele.json'), 'utf8')) as {
  pfade: { ziel: CheckZiel; pfad: string }[]
}

// Feste Uhr (Wächter N7): die Probe zu von/bis trägt Datums-Literale.
beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 8, 12, 0) }) })
afterEach(() => { vi.useRealTimers() })

describe('zielPfad', () => {
  it('bildet jeden Pfad des Backend-Exports', () => {
    expect(EXPORT.pfade.length).toBeGreaterThan(50)
    for (const { ziel, pfad } of EXPORT.pfade) expect(zielPfad(ziel)).toBe(pfad)
  })
  it('Vollbackup S6 (G-7): von/bis in der Reihenfolge des Backends (`kategorien.ZIEL_PARAMETER`, Link im Ergebnis)', () => {
    const ziel = { bereich: 'daten', block: 'energieprofil', anker: 'werkbank',
      params: { karte: 'werkbank', operation: 'vollbackfill', von: '2026-11-10', bis: '2026-12-06' } } as unknown as CheckZiel
    expect(zielPfad(ziel)).toBe('/einstellungen/daten?block=energieprofil&karte=werkbank&operation=vollbackfill&von=2026-11-10&bis=2026-12-06')
  })
  it('ohne Ziel kein Pfad', () => {
    expect(zielPfad(null)).toBeNull()
    expect(zielPfad(undefined)).toBeNull()
  })
})
