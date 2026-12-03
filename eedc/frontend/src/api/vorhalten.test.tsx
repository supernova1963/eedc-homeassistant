/**
 * Ladezeiten Stufe 2 (3.12.2026): Stand-Uhrzeit und «frisch rechnen» im Client (`api/vorhalten.ts`, `api/client.ts`).
 * Bruch hieße: «Stand HH:MM» nennt einen jüngeren Stand als den der ältesten Zahl der Sicht (der Anwender hielte alte Zahlen
 * für neu), oder «Aktualisieren» liefert nur die vorgehaltene Antwort statt einer neuen Rechnung.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, render, screen } from '@testing-library/react'
import { _vorhaltenZuruecksetzen, aeltesterStandSeit, frischAnfordern, frischGewuenscht, standGemeldet } from './vorhalten'
import { api } from './client'
import { datenCheckerApi } from './datenChecker'
import { StandUhrzeit } from '../v4/StandUhrzeit'
import { ReloadButton } from '../v4/ReloadButton'

beforeEach(() => _vorhaltenZuruecksetzen())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('Stand der Sicht', () => {
  it('der älteste Stand der sichteigenen Antworten seit der Auswahl; Statuszeile und Ältere zählen nicht', () => {
    vi.useFakeTimers()
    vi.setSystemTime(1000)
    standGemeldet('/cockpit/jahr/1?jahr=2026', '2026-12-03T08:00:00')        // vor der Auswahl
    vi.setSystemTime(2000)
    standGemeldet('/monatsdaten/aggregiert/1', '2026-12-03T10:15:00')
    standGemeldet('/aktueller-monat/1?jahr=2026&monat=12', '2026-12-03T10:02:00')
    standGemeldet('/system/daten-check/1', '2026-12-03T09:00:00')            // Statuszeile
    expect(aeltesterStandSeit(1500)).toBe('2026-12-03T10:02:00')
    expect(aeltesterStandSeit(3000)).toBeNull()
  })

  it('StandUhrzeit zeigt HH:MM und beginnt bei neuer Auswahl von vorn', () => {
    const { rerender } = render(<StandUhrzeit auswahl="1:2026-12" />)
    expect(screen.queryByTestId('stand-uhrzeit')).toBeNull()
    act(() => standGemeldet('/aktueller-monat/1?jahr=2026&monat=12', '2026-12-03T10:02:00'))
    expect(screen.getByTestId('stand-uhrzeit').textContent).toBe('Stand 10:02')
    rerender(<StandUhrzeit auswahl="1:2026-11" />)
    expect(screen.queryByTestId('stand-uhrzeit')).toBeNull()
  })
})

describe('frisch rechnen', () => {
  it('Fenster nach «Aktualisieren»: nur sichteigene Abrufe, nur kurz', () => {
    vi.useFakeTimers()
    vi.setSystemTime(10_000)
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(false)
    frischAnfordern()
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(true)
    expect(frischGewuenscht('/system/daten-check/1')).toBe(false)
    vi.setSystemTime(12_500)
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(false)
  })

  it('client: Kopf x-eedc-frisch gesetzt, Kopf x-eedc-stand gemerkt', async () => {
    const fetchMock = vi.fn(async () => new Response('{}', { status: 200, headers: { 'x-eedc-stand': '2026-12-03T10:15:00' } }))
    vi.stubGlobal('fetch', fetchMock)
    await api.get('/system/daten-check/1', { frisch: true })
    frischAnfordern()
    await api.get('/cockpit/jahr/1?jahr=2026')
    await api.get('/cockpit/jahr/1?jahr=2025')
    const koepfe = fetchMock.mock.calls.map((c) => ((c as unknown[])[1] as RequestInit).headers as Record<string, string>)
    expect(koepfe[0]['x-eedc-frisch']).toBe('1')
    expect(koepfe[1]['x-eedc-frisch']).toBe('1')
    expect(aeltesterStandSeit(0)).toBe('2026-12-03T10:15:00')
    // Gegenprobe: ohne Wunsch kein Kopf.
    _vorhaltenZuruecksetzen()
    await api.get('/cockpit/jahr/1?jahr=2026')
    const letzter = (fetchMock.mock.calls.at(-1) as unknown[])[1] as RequestInit
    expect((letzter.headers as Record<string, string>)['x-eedc-frisch']).toBeUndefined()
  })

  it('jeder «Aktualisieren»-Knopf (ReloadButton) rechnet frisch — vor seinem onClick (Nachmessung A6)', () => {
    const gesehen: boolean[] = []
    render(<ReloadButton onClick={() => gesehen.push(frischGewuenscht('/aussichten/langfristig/1?monate=12'))} loading={false} />)
    expect(frischGewuenscht('/aussichten/langfristig/1?monate=12')).toBe(false)
    screen.getByRole('button', { name: /Aktualisieren/ }).click()
    expect(gesehen).toEqual([true])
  })

  it('Daten-Checker: check(id, true) sendet den Kopf, check(id) nicht', async () => {
    const fetchMock = vi.fn(async () => new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await datenCheckerApi.check(1, true)
    await datenCheckerApi.check(1)
    const koepfe = fetchMock.mock.calls.map((c) => ((c as unknown[])[1] as RequestInit).headers as Record<string, string>)
    expect(koepfe[0]['x-eedc-frisch']).toBe('1')
    expect(koepfe[1]['x-eedc-frisch']).toBeUndefined()
  })
})
