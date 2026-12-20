/**
 * Cockpit → Jahr — die Hinweise der Jahresroute stehen über dem Vergleich (E11, ADR-002/P4).
 *
 * Entscheid Gernot 03.10.2026 (E11, N-584): ein abgeschlossener Monat ohne Monatsabschluss bleibt mit seinen Werten aus
 * Home Assistant in der Kopfzahl und wird in einer Hinweiszeile genannt. Der Satz kommt fertig aus dem Backend
 * (`services/jahres_aggregat.py::hinweis_ohne_abschluss`); die Sicht rendert ihn über `HerkunftZeile` — dieselbe Zeile wie
 * die PV-Teilsumme in Cockpit → Monat.
 *
 * Schwesterdateien: backend/tests/test_jahresroute_hinweise.py, JahrVergleichFenster.test.tsx.
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { ThemeProvider } from '../context/ThemeContext'
import { JahrBilanz, type JahrDatenlage } from './JahrBilanz'
import { aktuellerMonat } from '../test/factories'
import { stubMatchMedia } from '../test/render'

const SATZ = '1 Monat ohne Monatsabschluss (Sep), Werte aus Home Assistant — Übersicht und Jahresbericht zählen ihn nicht mit.'

const rendere = (hinweise: string[], datenlage?: JahrDatenlage) => render(
  <MemoryRouter>
    <ThemeProvider>
      <JahrBilanz
        d={aktuellerMonat(2025, 0, { monat_name: '2025', pv_erzeugung_kwh: 5000, hinweise })}
        vj={null} oj={null} ojCount={0} datenlage={datenlage}
      />
    </ThemeProvider>
  </MemoryRouter>,
)

describe('JahrBilanz — Hinweise der Jahresroute (E11)', () => {
  beforeEach(() => { stubMatchMedia() })

  it('nennt den Monat ohne Monatsabschluss', () => {
    rendere([SATZ])
    expect(screen.getByText(SATZ, { exact: false })).toBeInTheDocument()
  })

  it('ohne Hinweis keine Zeile', () => {
    rendere([])
    expect(screen.queryByText(/ohne Monatsabschluss/)).toBeNull()
  })

  // HP-1: nennt ein Befund einen Monat des Jahres, steht am Vergleich das Symbol mit «Summe unvollständig» — je Befund
  // eine Zeile, ein Zeichen mit der Anzahl; Text und Verweise kommen aus der Antwort.
  it('mit Befund: Beschriftung und ein Symbol mit Anzahl am Vergleich', () => {
    rendere([], {
      beschriftung: 'Summe unvollständig',
      verweise: [
        { code: 'md_feld_nicht_erfasst', schwere: 'error', zeile: 'Nicht erfasst: Netzbezug (Sep)' },
        { code: 'zaehler_ohne_monatswert', schwere: 'info', zeile: 'Ohne Monatswert: PV-Erzeugung (Okt, Nov)' },
      ],
    })
    const zeile = screen.getByTestId('jahr-datenlage')
    expect(zeile.textContent).toBe('Summe unvollständig2')
    const link = screen.getByRole('link')
    expect(link.getAttribute('data-befund')).toBe('md_feld_nicht_erfasst zaehler_ohne_monatswert')
    expect(link.getAttribute('aria-label')).toContain('Ohne Monatswert: PV-Erzeugung (Okt, Nov)')
  })

  it('ohne Befund: keine Beschriftung, kein Symbol', () => {
    rendere([], { beschriftung: null, verweise: [] })
    expect(screen.queryByTestId('jahr-datenlage')).toBeNull()
    expect(screen.queryByText(/Summe unvollständig/)).toBeNull()
    expect(screen.queryByRole('link')).toBeNull()
  })
})
