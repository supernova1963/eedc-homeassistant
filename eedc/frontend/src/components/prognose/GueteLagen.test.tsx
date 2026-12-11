/**
 * Güte nach Wetterlage und Monat («App: Prognose-Seiten», Stufe C4, O-8) an einer Antwort der Route «guete/lagen».
 * Der Client rechnet nichts: jede Kennzahl und die Tage je Gruppe erscheinen als Feld der Antwort; Gruppen und Zeilen in
 * der Reihenfolge der Antwort (keine Reihenfolge nach Rang); leere Antwort mit Satz; kein «Ausreißer».
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import type { GueteZeile } from '../../api/prognoseGuete'
import type { LagenAntwort } from '../../api/prognoseKalender'
import { GueteLagen } from './GueteLagen'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; der Baustein liest die Uhr nicht.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-10T12:00:00')) })
afterEach(() => { vi.useRealTimers() })

const z = (quelle: string, art: 'quelle' | 'vergleich', tf: number, sl: number, fe: number | null, tp: number, tt: number): GueteZeile =>
  ({ quelle, art, tagesfehler_kwh: tf, schieflage_kwh: sl, fehler_je_ertrag_prozent: fe, treffer_prozent: tp, treffer_tage: tt })

const antwort = (over: Partial<LagenAntwort> = {}): LagenAntwort => ({
  anlage_id: 1, von: '2026-09-11', bis: '2026-12-09', stand: 'vortag', tage: 62,
  lagen: [
    { gruppe: 'klar', tage: 14, zeilen: [z('eedc', 'quelle', 6.1, 1.2, 21, 43, 6), z('wie_gestern', 'vergleich', 3.3, -0.8, 12, 71, 10)] },
    { gruppe: 'diffus', tage: 22, zeilen: [z('eedc', 'quelle', 2.4, -1.5, 40, 59, 13), z('wie_gestern', 'vergleich', 4.4, 0.2, 77, 27, 6)] },
    { gruppe: 'wechselhaft', tage: 26, zeilen: [z('eedc', 'quelle', 3.9, 0.7, 33, 46, 12), z('wie_gestern', 'vergleich', 5.0, 0.1, 44, 31, 8)] },
  ],
  monate: [
    { gruppe: '2026-11', tage: 30, zeilen: [z('eedc', 'quelle', 2.9, -0.3, null, 50, 15)] },
    { gruppe: '2026-12', tage: 9, zeilen: [z('eedc', 'quelle', 1.8, 0.4, 41, 67, 6)] },
  ],
  korrektur_nutzen_je_monat: [], quellen_nicht_gezaehlt: [], lage_regel: '…', grundmenge: {},
  ...over,
})

const tabellenZeilen = (c: HTMLElement) => Array.from(c.querySelectorAll('tbody tr')).map((r) => r.textContent)

describe('O-8 · Güte nach Wetterlage und Monat', () => {
  it('Wetterlage: jede Kennzahl und die Tage je Gruppe aus den Feldern, in der Reihenfolge der Antwort', () => {
    const { container } = render(<GueteLagen antwort={antwort()} art="lagen" />)
    expect(tabellenZeilen(container)).toEqual([
      'klar · 14 Tageeedc6,1 kWh+1,2 kWh21 %43 % (6 T.)',
      'wie gestern3,3 kWh-0,8 kWh12 %71 % (10 T.)',
      'diffus · 22 Tageeedc2,4 kWh-1,5 kWh40 %59 % (13 T.)',
      'wie gestern4,4 kWh+0,2 kWh77 %27 % (6 T.)',
      'wechselhaft · 26 Tageeedc3,9 kWh+0,7 kWh33 %46 % (12 T.)',
      'wie gestern5,0 kWh+0,1 kWh44 %31 % (8 T.)',
    ])
    expect(container.textContent).toContain('bei Gleichstand gilt «wechselhaft»')
    expect(container.textContent).not.toMatch(/Ausreißer|am besten|empfehl/i)
  })

  it('keine Reihenfolge nach Rang — Gegenprobe: vertauschte Gruppen in der Antwort stehen vertauscht', () => {
    const a = antwort()
    a.lagen = [a.lagen[2], a.lagen[0]]
    const rows = tabellenZeilen(render(<GueteLagen antwort={a} art="lagen" />).container)
    expect(rows[0]).toMatch(/^wechselhaft · 26 Tage/)
    expect(rows[2]).toMatch(/^klar · 14 Tage/)
  })

  it('Monat: Monatsname, Tage je Monat; ein fehlender Wert steht als «—»; die Karten fürs Telefon tragen dieselben Zahlen', () => {
    const { container } = render(<GueteLagen antwort={antwort()} art="monate" />)
    expect(tabellenZeilen(container)).toEqual([
      'November 2026 · 30 Tageeedc2,9 kWh-0,3 kWh—50 % (15 T.)',
      'Dezember 2026 · 9 Tageeedc1,8 kWh+0,4 kWh41 %67 % (6 T.)',
    ])
    expect(container.textContent).not.toContain('bei Gleichstand') // die Lage-Regel nur bei der Wetterlage
    const karten = within(screen.getByTestId('guete-monate-karten-2026-12'))
    expect(karten.getByText('Dezember 2026 · 9 Tage')).toBeInTheDocument()
    for (const w of ['1,8 kWh', '+0,4 kWh', '41 %', '67 % (6 T.)']) expect(karten.getByText(w)).toBeInTheDocument()
  })

  it('leere Antwort: ein Satz, keine Tabelle', () => {
    const { container } = render(<GueteLagen antwort={antwort({ tage: 0, lagen: [], monate: [] })} art="lagen" />)
    expect(container.querySelector('table')).toBeNull()
    expect(container.textContent).toContain('Für diesen Zeitraum und Stand gibt es noch keinen Tag')
  })
})
