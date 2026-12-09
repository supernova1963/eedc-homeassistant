/**
 * Reparatur-Werkbank — Vorbelegung aus der Adresse (Fix 4.3.3, F2).
 *
 * Der Befund «Zählerstand springt» im Fall «Summe beginnt neu» springt mit «Werte davor verwerfen» in die Werkbank
 * (`operation=verwerfen_vor_zeitpunkt&kanal=…&zeitpunkt=…`, Backend `daten_checker/ziele.py::ziel_werkbank`): die Operation
 * ist gewählt, Feld, Tag und Uhrzeit sind gefüllt — **kein Plan erstellt, nichts ausgeführt**; die Parameter verschwinden aus
 * der Adresse. Eine unbekannte Operation oder ein unlesbarer Zeitpunkt belegt nichts vor.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import type { KanalAuswahlEintrag } from '../../api/repair'
import { vorbelegungAusAdresse } from '../../hooks/useWerkbankPlanAusUrl'

const kanalAuswahl = vi.fn()
const planFn = vi.fn()
const executeFn = vi.fn()

vi.mock('../../api/repair', async (importOriginal) => {
  const echt = await importOriginal<typeof import('../../api/repair')>()
  return {
    ...echt,
    repairApi: {
      ...echt.repairApi,
      listPlans: vi.fn(() => Promise.resolve({ plans: [] })),
      kanalAuswahl: (...args: unknown[]) => kanalAuswahl(...args),
      plan: (...args: unknown[]) => planFn(...args),
      execute: (...args: unknown[]) => executeFn(...args),
    },
  }
})

import RepairWorkbench from './RepairWorkbench'
import { renderMitProvidern, stubMatchMedia } from '../../test/render'

const AUSWAHL: KanalAuswahlEintrag[] = [{
  key: 'inv:1:km_gefahren', label: 'Smart #1 · Gefahrene km', investition_id: 1, typ: 'e-auto',
  quellen: [{ gueltig_ab: '2024-11-01T00:00', familie: 'spiegel', statistic_id: 'sensor.smart_km', verworfen_am: null }],
  vorbelegung: '2024-11-01T00:00',
}]

const ADRESSE = '/einstellungen/daten?block=energieprofil&karte=werkbank&operation=verwerfen_vor_zeitpunkt'
  + '&kanal=inv:1:km_gefahren&zeitpunkt=2025-05-10T06:00'

describe('RepairWorkbench — Vorbelegung aus der Adresse (Fix 4.3.3, F2)', () => {
  beforeEach(() => {
    kanalAuswahl.mockReset()
    planFn.mockReset()
    executeFn.mockReset()
    stubMatchMedia()
    // feste Uhr (Wächter «feste Uhr in Proben»): der vorbelegte Tag liegt vor «heute», nur `Date` ist gestellt
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 10, 24, 12, 0))
  })
  afterEach(() => { vi.useRealTimers() })

  it('wählt die Operation und füllt Feld, Tag und Uhrzeit — ohne Plan, ohne Ausführen', async () => {
    kanalAuswahl.mockResolvedValue({ kanaele: AUSWAHL })
    renderMitProvidern(<RepairWorkbench anlageId={7} />, { route: ADRESSE })
    await waitFor(() => expect(kanalAuswahl).toHaveBeenCalledWith(7, true))
    expect((screen.getAllByRole('combobox')[0] as HTMLSelectElement).value).toBe('verwerfen_vor_zeitpunkt')
    expect((await screen.findByRole('combobox', { name: 'Feld' }) as HTMLSelectElement).value).toBe('inv:1:km_gefahren')
    expect((screen.getByRole('combobox', { name: 'Uhrzeit' }) as HTMLSelectElement).value).toBe('06')
    expect(screen.getByText(/10\. Mai 2025/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Plan erstellen/ })).toBeInTheDocument()
    expect(planFn).not.toHaveBeenCalled()
    expect(executeFn).not.toHaveBeenCalled()
  })

  it('K4 Z-B1: «Tag neu aggregieren» mit dem Tag des Vollbackups — gewählt und gefüllt, der Plan geht mit diesem Tag', async () => {
    kanalAuswahl.mockResolvedValue({ kanaele: AUSWAHL })
    planFn.mockReturnValue(new Promise(() => undefined))
    renderMitProvidern(<RepairWorkbench anlageId={7} />,
      { route: '/einstellungen/daten?block=energieprofil&karte=werkbank&operation=reaggregate_day&datum=2026-11-10' })
    await waitFor(() => expect((screen.getAllByRole('combobox')[0] as HTMLSelectElement).value).toBe('reaggregate_day'))
    expect(screen.getByText(/10\. November 2026/)).toBeInTheDocument()
    expect(planFn).not.toHaveBeenCalled()
    screen.getByRole('button', { name: /Plan erstellen/ }).click()
    await waitFor(() => expect(planFn).toHaveBeenCalled())
    expect(planFn.mock.calls[0][0]).toMatchObject({ anlage_id: 7, operation: 'reaggregate_day', params: { datum: '2026-11-10' } })
    // Gegenprobe: ein unlesbarer Tag belegt nichts vor
    expect(vorbelegungAusAdresse(new URLSearchParams('operation=reaggregate_day&datum=10.11.2026'))).toBeNull()
    expect(vorbelegungAusAdresse(new URLSearchParams('operation=reaggregate_day&datum=2026-11-10')))
      .toEqual({ operation: 'reaggregate_day', datum: '2026-11-10' })
  })

  it('liest nur eine bekannte Operation mit lesbarem Zeitpunkt', () => {
    const p = (q: string) => vorbelegungAusAdresse(new URLSearchParams(q))
    expect(p('operation=verwerfen_vor_zeitpunkt&kanal=inv:1:km_gefahren&zeitpunkt=2025-05-10T06:00'))
      .toEqual({ operation: 'verwerfen_vor_zeitpunkt', kanal: 'inv:1:km_gefahren', datum: '2025-05-10', stunde: '06' })
    expect(p('operation=delete_monatsdaten&kanal=inv:1:km_gefahren&zeitpunkt=2025-05-10T06:00')).toBeNull()
    expect(p('operation=verwerfen_vor_zeitpunkt&kanal=inv:1:km_gefahren&zeitpunkt=gestern')).toBeNull()
    expect(p('operation=verwerfen_vor_zeitpunkt&zeitpunkt=2025-05-10T06:00')).toBeNull()
  })
})
