import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { createElement } from 'react'
import { render, renderHook, waitFor, within } from '@testing-library/react'
import { usePrognoseVsIst, PvgisDetailTabelle } from './PrognoseVsIstTeile'
import { monatsdatenApi, pvgisApi } from '../../api'
import type { AggregierteMonatsdaten } from '../../api/monatsdaten'
import { monatsZeile } from '../../test/factories'

// Paket Q (Doppel-Fetch-Bereinigung): der V4-Dispatcher hält die aggregierten
// Monatsdaten in useAuswertungBasis und reicht sie als 3. Argument herein —
// dann darf der Hook listAggregiert NICHT selbst rufen. Ohne 3. Argument
// (V3 pages/PrognoseVsIst) bleibt der Eigen-Fetch-Vertrag erhalten.
// Bewusst vi.spyOn statt vi.mock aufs api-Barrel: das Modul-Mocking des
// Barrels ließ den jsdom-Worker im Import-Graph dieses Files OOM-sterben.

const MD = [monatsZeile(2026, 5), monatsZeile(2025, 5)]
// ⚠️ Identitäts-Vertrag des 3. Arguments (wie jede Effekt-Dependency): Aufrufer
// müssen eine RENDER-STABILE Referenz übergeben (State/useMemo) — ein Inline-
// Literal erzeugt eine Refetch-Schleife. Genau das passierte hier im ersten
// Wurf (inline [] → Endlos-Loop → jsdom-Worker-OOM).
const LEER: AggregierteMonatsdaten[] = []

let listSpy: ReturnType<typeof vi.fn>

beforeEach(() => {
  listSpy = vi.spyOn(monatsdatenApi, 'listAggregiert').mockResolvedValue(MD) as unknown as ReturnType<typeof vi.fn>
  vi.spyOn(pvgisApi, 'getAktivePrognose').mockResolvedValue(
    { jahresertrag_kwh: 1000, monatswerte: [] } as unknown as Awaited<ReturnType<typeof pvgisApi.getAktivePrognose>>,
  )
})
afterEach(() => vi.restoreAllMocks())

describe('usePrognoseVsIst — vorgeladene Monatsdaten (Paket Q)', () => {
  it('mit vorgeladenen Daten: KEIN listAggregiert-Call, Daten kommen aus dem Argument', async () => {
    const { result } = renderHook(() => usePrognoseVsIst(1, 2026, MD))
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(listSpy).not.toHaveBeenCalled()
    expect(result.current.monatsdaten).toEqual(MD)
    expect(result.current.verfuegbareJahre).toEqual([2026, 2025])
  })

  it('leeres Array gilt als vorgeladen (ehrlich leer) — kein Fallback-Fetch', async () => {
    const { result } = renderHook(() => usePrognoseVsIst(1, 2026, LEER))
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(listSpy).not.toHaveBeenCalled()
    expect(result.current.monatsdaten).toEqual([])
  })

  it('Gegenprobe (V3-Vertrag): ohne 3. Argument fetcht der Hook selbst', async () => {
    const { result } = renderHook(() => usePrognoseVsIst(1, 2026))
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(listSpy).toHaveBeenCalledTimes(1)
    expect(result.current.monatsdaten).toEqual(MD)
  })
})

// Harte Regel «Zähler und HA-Parität» Nr. 2 und Nr. 6 (Etappe 1, Lauf 8): ein Monat ohne IST bleibt «—», eine 0 ist ein
// Wert; der Fuß zählt die Monate mit Wert, heißt «unvollständig» und vergleicht nicht gegen die Prognose des ganzen
// Jahres. Gegenprobe im selben Test: mit zwölf Monaten (einer davon 0) vergleicht er.
describe('usePrognoseVsIst — Monat ohne IST und Fuß (Etappe 1, Lauf 8)', () => {
  it('ohne Wert «—», 0 ist ein Wert; Fuß «unvollständig» ohne Abweichung; zwölf Monate ⇒ Abweichung', async () => {
    vi.spyOn(pvgisApi, 'getAktivePrognose').mockResolvedValue({
      jahresertrag_kwh: 1200, monatswerte: Array.from({ length: 12 }, (_, i) => ({ monat: i + 1, e_m: 100 })),
    } as unknown as Awaited<ReturnType<typeof pvgisApi.getAktivePrognose>>)
    const teil = [monatsZeile(2026, 1, { pv_erzeugung_kwh: 50 }), monatsZeile(2026, 2, { pv_erzeugung_kwh: 0 }),
                  monatsZeile(2026, 3, { pv_erzeugung_kwh: null })]
    const { result } = renderHook(() => usePrognoseVsIst(1, 2026, teil))
    await waitFor(() => expect(result.current.vergleichsDaten).toHaveLength(12))
    const [jan, feb, mrz] = result.current.vergleichsDaten
    expect([jan.ist, feb.ist, mrz.ist]).toEqual([50, 0, null])
    expect([feb.abweichung, mrz.abweichung, mrz.abweichungProzent]).toEqual([-100, null, null])
    expect(result.current.monateMitDaten).toBe(2)
    expect(result.current.istVollstaendig).toBe(false)
    const { unmount } = render(createElement(PvgisDetailTabelle, { vm: result.current }))
    let fuss = within(document.querySelector('tfoot tr') as HTMLElement).getAllByRole('cell')
    expect(fuss[2]).toHaveTextContent('unvollständig')
    expect(fuss[3]).toHaveTextContent(/^—$/)
    expect(fuss[4]).toHaveTextContent(/^—$/)
    unmount()

    const voll = Array.from({ length: 12 }, (_, i) => monatsZeile(2026, i + 1, { pv_erzeugung_kwh: i === 1 ? 0 : 110 }))
    const { result: r2 } = renderHook(() => usePrognoseVsIst(1, 2026, voll))
    await waitFor(() => expect(r2.current.istVollstaendig).toBe(true))
    render(createElement(PvgisDetailTabelle, { vm: r2.current }))
    fuss = within(document.querySelector('tfoot tr') as HTMLElement).getAllByRole('cell')
    expect(fuss[2]).not.toHaveTextContent('unvollständig')
    expect(fuss[3]).toHaveTextContent('+10')
  })
})
