/**
 * Stände eines Tages («App: Prognose-Seiten», Stufe C4, O-8) an einer Antwort der Route «staende». Der Client rechnet
 * nichts: jeder Stand und das Ist erscheinen als Feld der Antwort. Das Ist ohne PV-Messwert steht als «—» mit Grund, nie
 * als 0,0; gemessene 0 kWh stehen als 0,0; ein Tag ohne Tagesvergleich sagt, dass er in keiner Güte zählt; Regel F-21
 * mit «keine Spalte»; leere Antwort mit Satz.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render } from '@testing-library/react'
import type { StaendeAntwort } from '../../api/prognoseKalender'
import { PrognoseStaendeTabelle } from './PrognoseStaendeTabelle'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; der Baustein liest die Uhr nicht.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-10T12:00:00')) })
afterEach(() => { vi.useRealTimers() })

const antwort = (over: Partial<StaendeAntwort> = {}): StaendeAntwort => ({
  anlage_id: 1, tag: '2026-12-04', quellen: ['eedc', 'sfml'],
  zeilen: [
    { stand_tag: '2026-12-03', stunde: 22, werte: { eedc: 9.4, sfml: 11.2 } },
    { stand_tag: '2026-12-04', stunde: 7, werte: { eedc: 8.1 } },
    { stand_tag: '2026-12-04', stunde: 13, werte: { eedc: 6.6, sfml: 7.3 } },
  ],
  ist_kwh: 5.9, ist_grund: null, tagesvergleich: true, quellen_nicht_gezaehlt: [],
  ...over,
})

const zeilen = (c: HTMLElement) => Array.from(c.querySelectorAll('tbody tr')).map((r) => r.textContent)

describe('O-8 · Stände eines Tages', () => {
  it('jeder Stand je Stunde und Quelle aus den Feldern, das Ist als Ziel; ohne Wert «—»', () => {
    const { container } = render(<PrognoseStaendeTabelle antwort={antwort()} />)
    expect(Array.from(container.querySelectorAll('thead th')).map((t) => t.textContent)).toEqual(
      ['Stand', 'eedc (kWh)', 'SFML (kWh)'])
    expect(zeilen(container)).toEqual(['03.12.2026, 22 Uhr9,411,2', '7 Uhr8,1—', '13 Uhr6,67,3'])
    expect(container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: 5,9 kWh')
    expect(container.querySelector('[data-testid="staende-ohne-tagesvergleich"]')).toBeNull()
  })

  it('Ist ohne PV-Messwert: «—» mit Grund, nie 0,0 — gemessene 0 kWh stehen als 0,0 (Gegenprobe)', () => {
    const ohne = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: null, ist_grund: 'kein_ist' })} />)
    expect(ohne.container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: — (kein PV-Messwert)')
    expect(ohne.container.textContent).not.toContain('0,0')
    ohne.unmount()
    const null0 = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: 0 })} />)
    expect(null0.container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: 0,0 kWh')
    null0.unmount()
    const laeuft = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: null, ist_grund: 'heute_laeuft' })} />)
    expect(laeuft.container.textContent).toContain('Ertrag gemessen: — (der Tag läuft noch)')
  })

  it('Tag ohne Tagesvergleich: das Ist steht, der Satz sagt, dass er in keiner Güte zählt', () => {
    const { container } = render(<PrognoseStaendeTabelle antwort={antwort({ tagesvergleich: false })} />)
    expect(container.textContent).toContain('Ertrag gemessen: 5,9 kWh')
    expect(container.textContent).toContain('zählt aber in keiner Prognosegüte')
  })

  it('F-21: eine nicht gezählte Quelle hat keine Spalte, ein Satz je Grund; leere Antwort mit Satz', () => {
    const a = antwort({
      quellen: [], zeilen: [], ist_kwh: null, ist_grund: 'kein_ist',
      quellen_nicht_gezaehlt: [{ quelle: 'noxcast', grund: 'keine_mitschrift' }, { quelle: 'solcast', grund: 'nicht_gewaehlt' }],
    })
    const { container } = render(<PrognoseStaendeTabelle antwort={a} />)
    expect(container.querySelector('table')).toBeNull()
    expect(container.textContent).toContain('Für diesen Tag liegen keine mitgeschriebenen Stände vor.')
    expect(container.textContent).toContain('Für NoxCast schreibt eedc an dieser Anlage keine Stände mit')
    expect(container.textContent).toContain('Deshalb steht hier keine Spalte.')
    expect(container.textContent).toContain('Solcast kommt aus Home Assistant und gehört zu keiner bestimmten Anlage.')
    expect(container.querySelector('a, button')).toBeNull()
  })
})
