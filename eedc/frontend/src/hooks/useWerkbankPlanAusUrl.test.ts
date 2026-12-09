/**
 * Vorbelegung der Werkbank aus der Adresse: «Werte eines Felds vor einem Zeitpunkt verwerfen» (Fix 4.3.3) und — Vollbackup S6
 * (G-7) — «Lücken aus HA-LTS nachfüllen» mit Zeitraum aus dem Ergebnis des Zurückspielens. Unlesbares wird nicht vorbelegt.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { vorbelegungAusAdresse } from './useWerkbankPlanAusUrl'

const p = (q: string) => new URLSearchParams(q)

// Feste Uhr (Wächter N7): die Proben tragen Datums-Literale.
beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 8, 12, 0), shouldAdvanceTime: true }) })
afterEach(() => { vi.useRealTimers() })

describe('vorbelegungAusAdresse', () => {
  it('vollbackfill mit von/bis', () => {
    expect(vorbelegungAusAdresse(p('operation=vollbackfill&von=2026-11-29&bis=2026-12-07')))
      .toEqual({ operation: 'vollbackfill', von: '2026-11-29', bis: '2026-12-07' })
    expect(vorbelegungAusAdresse(p('operation=vollbackfill&von=29.11.2026&bis=2026-12-07'))).toBeNull()
    expect(vorbelegungAusAdresse(p('operation=vollbackfill&von=2026-11-29'))).toBeNull()
  })

  it('verwerfen_vor_zeitpunkt wie bisher; andere Operationen nicht', () => {
    expect(vorbelegungAusAdresse(p('operation=verwerfen_vor_zeitpunkt&kanal=basis:pv&zeitpunkt=2026-05-01T13:00')))
      .toEqual({ operation: 'verwerfen_vor_zeitpunkt', kanal: 'basis:pv', datum: '2026-05-01', stunde: '13' })
    expect(vorbelegungAusAdresse(p('operation=reaggregate_range&von=2026-11-29&bis=2026-12-07'))).toBeNull()
  })
})
