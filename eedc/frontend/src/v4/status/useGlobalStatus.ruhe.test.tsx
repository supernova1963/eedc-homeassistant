/**
 * Ladezeiten Stufe 1 (2.12.2026) — L1: der Daten-Checker der Statuszeile beginnt erst, wenn kein sichteigener Abruf mehr
 * offen ist (`api/abrufRuhe.ts`); L2: die Statuszeile zeigt auch das Ergebnis eines Laufs, den die Seite angestoßen hat
 * (`api/datenCheckLauf.ts`). Regel, deren Bruch der Anwender sähe: der Inhalt der Sicht käme Sekunden später (L1) bzw.
 * die Statuszeile zeigte nach «Aktualisieren» eine alte Zahl (L2).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, act } from '@testing-library/react'
import { GlobalStatusProvider } from './GlobalStatusProvider'
import { useGlobalStatus } from './useGlobalStatus'
import { _datenCheckLaufZuruecksetzen, datenCheckLauf } from '../../api/datenCheckLauf'
import { _abrufRuheZuruecksetzen, abrufBeginnt, OHNE_ABRUF_MS, RUHE_MS } from '../../api/abrufRuhe'

const datenCheck = vi.fn()

vi.mock('../../api/system', () => ({ systemApi: { checkUpdate: () => Promise.resolve(null) } }))
vi.mock('../../api/monatsabschluss', () => ({ monatsabschlussApi: { getNaechsterMonat: () => Promise.resolve(null) } }))
vi.mock('../../api/liveDashboard', () => ({ liveDashboardApi: { getMqttStatus: () => Promise.resolve(null) } }))
vi.mock('../../api/datenChecker', () => ({ datenCheckerApi: { check: () => datenCheck() } }))
vi.mock('../../api/anlagen', () => ({ anlagenApi: { get: () => Promise.resolve({ id: 7 }) } }))
vi.mock('../../hooks', () => ({ useSelectedAnlage: () => ({ selectedAnlage: { id: 7 } }) }))

const antwort = (fehler: number) => ({ zusammenfassung: { error: fehler, warning: 0, info: 0, ok: 5 }, ergebnisse: [] })

let fehlerZahl: number | null = null
function Fusszeile() {
  const { datencheck } = useGlobalStatus()
  fehlerZahl = datencheck?.error ?? null
  return null
}

beforeEach(() => {
  vi.useFakeTimers()
  datenCheck.mockReset()
  _datenCheckLaufZuruecksetzen()
  _abrufRuheZuruecksetzen()
  fehlerZahl = null
})
afterEach(() => vi.useRealTimers())

describe('Statuszeile: Daten-Checker nach dem Inhalt der Sicht (L1) und geteiltes Ergebnis (L2)', () => {
  it('wartet, solange ein sichteigener Abruf offen ist; startet danach genau einen Lauf', async () => {
    datenCheck.mockResolvedValue(antwort(2))
    const sichtFertig = abrufBeginnt('/cockpit/jahr/7')
    const hintergrundFertig = abrufBeginnt('/system/daten-check/7') // Abruf der Statuszeile zählt nicht als Sicht
    render(<GlobalStatusProvider><Fusszeile /></GlobalStatusProvider>)
    await act(async () => { await vi.advanceTimersByTimeAsync(OHNE_ABRUF_MS + 2000) })
    expect(datenCheck).not.toHaveBeenCalled()
    sichtFertig()
    await act(async () => { await vi.advanceTimersByTimeAsync(RUHE_MS - 200) })
    expect(datenCheck).not.toHaveBeenCalled()
    await act(async () => { await vi.advanceTimersByTimeAsync(400) })
    expect(datenCheck).toHaveBeenCalledTimes(1)
    expect(fehlerZahl).toBe(2)
    hintergrundFertig()
  })

  it('Sicht ohne eigenen Abruf: Lauf nach OHNE_ABRUF_MS', async () => {
    datenCheck.mockResolvedValue(antwort(0))
    render(<GlobalStatusProvider><Fusszeile /></GlobalStatusProvider>)
    await act(async () => { await vi.advanceTimersByTimeAsync(OHNE_ABRUF_MS - 500) })
    expect(datenCheck).not.toHaveBeenCalled()
    await act(async () => { await vi.advanceTimersByTimeAsync(1000) })
    expect(datenCheck).toHaveBeenCalledTimes(1)
  })

  it('Lauf der Seite während des Wartens: die Statuszeile zeigt ihn und startet keinen eigenen; «Aktualisieren» erreicht sie', async () => {
    datenCheck.mockResolvedValueOnce(antwort(3)).mockResolvedValueOnce(antwort(1))
    const sichtFertig = abrufBeginnt('/settings')
    render(<GlobalStatusProvider><Fusszeile /></GlobalStatusProvider>)
    await act(async () => { await datenCheckLauf(7, 'mitlaufen') }) // die Seite öffnet
    sichtFertig()
    await act(async () => { await vi.advanceTimersByTimeAsync(RUHE_MS + 500) })
    expect(datenCheck).toHaveBeenCalledTimes(1)
    expect(fehlerZahl).toBe(3)
    await act(async () => { await datenCheckLauf(7, 'frisch') }) // «Aktualisieren» auf der Seite
    expect(datenCheck).toHaveBeenCalledTimes(2)
    expect(fehlerZahl).toBe(1)
  })
})
