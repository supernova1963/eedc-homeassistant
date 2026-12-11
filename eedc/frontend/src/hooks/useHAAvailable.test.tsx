/**
 * `useHAVerbunden` / `useHAAvailable` — ein Baustein, der vor der Antwort von `/settings` rendert und dessen Effekt erst
 * danach läuft, übernimmt den inzwischen vorhandenen Wert (gemessen 11.12.2026: im Anlagen-Formular blieben SFML und
 * NoxCast bis zum Neuladen gesperrt, obwohl Home Assistant verbunden war).
 *
 * Die Lage wird ohne Uhr gestellt: `api.get` gibt ein Thenable zurück, dessen Antwort der Test selbst auslöst — im
 * Layout-Effekt eines Geschwisters, also nach dem Rendern und vor dem (passiven) Effekt des zweiten Bausteins.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { useLayoutEffect } from 'react'

type SettingsAntwort = { ha_integration_available?: boolean; ha_verbunden?: boolean }
const { antworten, get } = vi.hoisted(() => {
  const antworten: Array<(d: SettingsAntwort) => void> = []
  const get = vi.fn(() => ({
    then(cb: (d: SettingsAntwort) => void) {
      antworten.push(cb)
      return { catch: () => undefined }
    },
  }))
  return { antworten, get }
})
vi.mock('../api/client', () => ({ api: { get } }))

beforeEach(() => {
  vi.resetModules()
  antworten.length = 0
  get.mockClear()
})

describe('useHAAvailable — Antwort zwischen Rendern und Effekt', () => {
  it('der später gerenderte Baustein zeigt «verbunden» bzw. «Add-on», ohne eigene Abfrage', async () => {
    const { useHAVerbunden, useHAAvailable } = await import('./useHAAvailable')
    function Anzeige({ id }: { id: string }) {
      return <span data-testid={id}>{`${useHAVerbunden() ? 'verbunden' : 'aus'}/${useHAAvailable() ? 'addon' : 'aus'}`}</span>
    }
    /** Löst im Layout-Effekt die ausstehende Antwort aus: nach dem Rendern von «b», vor dessen Effekt. */
    function Antwort() {
      useLayoutEffect(() => { antworten.forEach(cb => cb({ ha_integration_available: true, ha_verbunden: true })) }, [])
      return null
    }

    const { rerender } = render(<Anzeige id="a" />)
    expect(get).toHaveBeenCalledTimes(2)          // je Flag eine Abfrage des ersten Bausteins (wie bisher)
    expect(screen.getByTestId('a').textContent).toBe('aus/aus')

    rerender(<><Anzeige id="a" /><Anzeige id="b" /><Antwort /></>)
    expect(screen.getByTestId('a').textContent).toBe('verbunden/addon')
    // Kern: «b» hat vor der Antwort gerendert (Startwert «aus») und übernimmt den Wert in seinem Effekt.
    expect(screen.getByTestId('b').textContent).toBe('verbunden/addon')
    expect(get).toHaveBeenCalledTimes(2)          // keine zusätzliche Abfrage für «b»

    // Ein dritter Baustein nach der Antwort startet gleich mit dem Wert, ebenfalls ohne Abfrage.
    rerender(<><Anzeige id="a" /><Anzeige id="b" /><Anzeige id="c" /></>)
    expect(screen.getByTestId('c').textContent).toBe('verbunden/addon')
    expect(get).toHaveBeenCalledTimes(2)
  })
})
