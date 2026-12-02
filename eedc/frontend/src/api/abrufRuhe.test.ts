/**
 * L1 (Ladezeiten Stufe 1, 2.12.2026): Ruhe = kein sichteigener Abruf offen seit RUHE_MS, und die Sicht hat einen gestellt
 * (sonst nach OHNE_ABRUF_MS). Abrufe der Shell/Statuszeile zählen nicht. Bruch hieße: der Daten-Checker rechnet wieder
 * neben dem Inhalt der Sicht (Sicht Sekunden später da).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { _abrufRuheZuruecksetzen, abrufBeginnt, OHNE_ABRUF_MS, RUHE_MS, warteAufAbrufRuhe } from './abrufRuhe'

beforeEach(() => {
  vi.useFakeTimers()
  _abrufRuheZuruecksetzen()
})
afterEach(() => vi.useRealTimers())

function beobachte() {
  const w = warteAufAbrufRuhe()
  const z = { fertig: false }
  w.fertig.then(() => { z.fertig = true })
  return { z, w }
}

describe('warteAufAbrufRuhe', () => {
  it('Kette der Sicht: wartet über Lücken zwischen Abrufen und bis RUHE_MS nach dem letzten', async () => {
    const { z } = beobachte()
    const erster = abrufBeginnt('/monatsdaten/aggregiert/1')
    await vi.advanceTimersByTimeAsync(OHNE_ABRUF_MS + 1000)
    expect(z.fertig).toBe(false)
    erster()
    await vi.advanceTimersByTimeAsync(RUHE_MS - 300)
    const zweiter = abrufBeginnt('/cockpit/jahr/1?jahr=x') // nächste Welle der Sicht
    await vi.advanceTimersByTimeAsync(2000)
    expect(z.fertig).toBe(false)
    zweiter()
    zweiter() // doppelt gemeldetes Ende zählt einmal
    await vi.advanceTimersByTimeAsync(RUHE_MS + 200)
    expect(z.fertig).toBe(true)
  })

  it('Abrufe der Shell/Statuszeile zählen nicht; ohne Sicht-Abruf erst nach OHNE_ABRUF_MS', async () => {
    const { z } = beobachte()
    for (const e of ['/anlagen/', '/anlagen/1', '/sperre/status', '/updates/check', '/live/mqtt/status',
      '/monatsabschluss/naechster/1', '/system/daten-check/1']) abrufBeginnt(e)
    await vi.advanceTimersByTimeAsync(OHNE_ABRUF_MS - 200)
    expect(z.fertig).toBe(false)
    await vi.advanceTimersByTimeAsync(400)
    expect(z.fertig).toBe(true)
  })

  it('abbrechen: kein Erfüllen mehr', async () => {
    const { z, w } = beobachte()
    w.abbrechen()
    await vi.advanceTimersByTimeAsync(OHNE_ABRUF_MS * 2)
    expect(z.fertig).toBe(false)
  })
})
