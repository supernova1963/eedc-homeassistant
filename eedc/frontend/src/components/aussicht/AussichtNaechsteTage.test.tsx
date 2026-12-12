/**
 * AussichtNaechsteTage (Stufe C4, O-3): je Tag der Wert aus `naechste_tage[]`, morgen mit Spanne, danach ohne; die
 * Marke «eedc», wo die Quelle der Seite nicht so weit reicht; ein Tag ohne Wert zeigt «—».
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AussichtNaechsteTage } from './AussichtNaechsteTage'
import { wetterSymbolErklaerung } from './aussichtHeuteTexte'
import { heuteAntwort } from '../../test/heuteAntwort'

// Feste Uhr (Wächter «feste Uhr in Proben»): die Fälle tragen Kalendertage; nur `Date` wird gestellt.
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 11, 11, 13, 20))
})
afterEach(() => { vi.useRealTimers() })

describe('AussichtNaechsteTage', () => {
  it('jede Zahl aus naechste_tage[]; Spanne nur an morgen', () => {
    render(<AussichtNaechsteTage antwort={heuteAntwort()} />)
    expect(screen.getByText('Morgen · Sa., 12.12.')).toBeInTheDocument()
    expect(screen.getByText('14,2')).toBeInTheDocument()
    expect(screen.getByText('6,4')).toBeInTheDocument()
    expect(screen.getByText('11,8')).toBeInTheDocument()
    expect(screen.getAllByText(/^Spanne /)).toHaveLength(1)
    expect(screen.getByText('Spanne 8,8–17,3 kWh')).toBeInTheDocument()
    expect(screen.getAllByText('Quelle: eedc')).toHaveLength(2)
  })

  it('Wetter-Symbol je Tag aus wetter_symbol; ohne Symbol ein neutrales Bild, nie die Sonne des Default-Zweigs', () => {
    const { container } = render(<AussichtNaechsteTage antwort={heuteAntwort()} />)
    expect(screen.getAllByTestId('tages-wetter').map(e => e.getAttribute('data-symbol'))).toEqual(['partly_cloudy', 'rainy'])
    // Der dritte Tag (ohne Symbol) trägt kein Wetter-Bild — Gegenprobe gegen den Default-Zweig von WetterIcon (Sonne).
    const kacheln = Array.from(container.querySelectorAll('.rounded-xl.flex-shrink-0'))
    expect(kacheln.map(e => e.querySelector('[data-testid="tages-wetter"]')?.getAttribute('data-symbol') ?? null))
      .toEqual(['partly_cloudy', 'rainy', null])
    expect(container.querySelectorAll('svg.lucide-sun')).toHaveLength(0)
    expect(container.querySelectorAll('svg.lucide-calendar-days')).toHaveLength(1)
    expect(screen.getAllByTestId('tages-wetter')[1].querySelector('svg')?.getAttribute('class')).toContain('lucide-cloud-rain')
  })

  it('Erklärung des Symbols: Open-Meteo, und eine fremde kWh-Zahl kann auf anderem Wetter beruhen', () => {
    expect(wetterSymbolErklaerung('eedc')).toBe(
      'Das Wetter-Symbol ist die Tages-Vorhersage von Open-Meteo; aus ihr rechnet auch die eedc-Prognose.')
    expect(wetterSymbolErklaerung('noxcast')).toBe('Das Wetter-Symbol ist die Tages-Vorhersage von Open-Meteo; '
      + 'die kWh-Zahl kommt von NoxCast und kann auf einer anderen Wetter-Vorhersage beruhen.')
  })

  it('Rückfall auf eedc: Marke am Tag, keine fremde Spanne an der eedc-Zahl', () => {
    const a = heuteAntwort({
      naechste_tage: [
        { datum: '2026-12-12', kwh: 14.2, quelle: 'eedc', rueckfall: true },
        { datum: '2026-12-13', kwh: 7.7, quelle: 'noxcast', rueckfall: false },
      ],
    }, { quelle: 'noxcast', spanne_morgen: { quelle: 'noxcast', unten_kwh: 9, oben_kwh: 15 } })
    render(<AussichtNaechsteTage antwort={a} />)
    expect(screen.getByText('Morgen · Sa., 12.12. (eedc)')).toBeInTheDocument()
    expect(screen.queryByText(/^Spanne /)).not.toBeInTheDocument()
    expect(screen.getByText('Quelle: NoxCast')).toBeInTheDocument()
  })

  it('Feld fehlt: Tag ohne Wert zeigt «—», ohne Tage kein Baustein', () => {
    const a = heuteAntwort({ naechste_tage: [{ datum: '2026-12-12', kwh: null, quelle: 'eedc', rueckfall: false }] }, { spanne_morgen: null })
    render(<AussichtNaechsteTage antwort={a} />)
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.queryByText(/^Spanne /)).not.toBeInTheDocument()
    const { container } = render(<AussichtNaechsteTage antwort={heuteAntwort({ naechste_tage: [] })} />)
    expect(container).toBeEmptyDOMElement()
  })
})
