/**
 * ROI-Tabelle: „—" und das Symbol «siehe Daten-Checker» statt Fake-0 (N-87, N-888).
 *
 * Eine nicht bewertete Zeile darf NICHT „0 €" zeigen — das wäre die Behauptung
 * „spart nichts", während in Wahrheit der Wert fehlt. Den Grund nennt der
 * Daten-Checker; auf der Seite steht nur das Symbol, das dorthin führt.
 */
import { cloneElement, type ReactElement } from 'react'
import { describe, it, expect, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react'

// jsdom misst 0×0: ohne feste Größe zeichnet Recharts nichts. Nur der
// Diagramm-Test schaltet sie ein, damit die Tabellen-Tests ihre Texte allein
// in der Tabelle finden.
const diagramm = vi.hoisted(() => ({ zeichnen: false }))
vi.mock('recharts', async (importOriginal) => ({
  ...(await importOriginal<typeof import('recharts')>()),
  ResponsiveContainer: ({ children }: { children: ReactElement }) =>
    diagramm.zeichnen ? cloneElement(children, { width: 600, height: 320 }) : null,
}))

vi.mock('../../api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api')>()),
  investitionenApi: {
    getROIDashboard: vi.fn(() => Promise.resolve({
      gesamt_investition: 8000,
      gesamt_relevante_kosten: 8000,
      gesamt_sonstige_ausgaben_euro: 0,
      gesamt_kapitaleinsatz: 8000,
      gesamt_jahres_einsparung: 0,
      gesamt_roi_prozent: null,
      gesamt_amortisation_jahre: null,
      gesamt_co2_einsparung_kg: 0,
      benzinpreis_hinweis_euro: 1.7,
      berechnungen: [{
        investition_id: 1, investition_typ: 'waermepumpe', investition_bezeichnung: 'Daikin Split',
        relevante_kosten: 8000, kapitaleinsatz: 8000, anschaffungskosten: 8000, anschaffungskosten_alternativ: 0,
        jahres_einsparung: 0, roi_prozent: null, amortisation_jahre: null, co2_einsparung_kg: null,
        detail_berechnung: {
          nicht_bewertet: true,
          hinweis: 'Klimaanlage (Luft-Luft): eine Wirtschaftlichkeit gegenüber Gas oder Öl wird hier nicht berechnet.',
        },
        verweise: [{ code: 'roi_nicht_bewertet', schwere: 'info', zeile: 'Symbol-Zeile aus der Antwort' }],
        komponenten: [],
      }, {
        investition_id: 2, investition_typ: 'pv-system', investition_bezeichnung: 'PV Dach',
        relevante_kosten: 12000, kapitaleinsatz: 12000, anschaffungskosten: 12000, anschaffungskosten_alternativ: 0,
        jahres_einsparung: 900, roi_prozent: 7.5, amortisation_jahre: 13.3, co2_einsparung_kg: 1000,
        detail_berechnung: {},
        verweise: [],
        komponenten: [],
      }],
    })),
  },
}))

// Der gemessene Ertrag je Zeile: an der nicht bewerteten Zeile nur ihre Betriebskosten (−528 € wären −6,6 %).
vi.mock('../../api/aussichten', () => ({
  aussichtenApi: {
    getFinanzPrognose: vi.fn(() => Promise.resolve({
      amortisations_fortschritt_prozent: 27.4, amortisation_erreicht: false, bisherige_ertraege_euro: 5472,
      investition_gesamt_euro: 20000, kapitaleinsatz_euro: 20000, amortisation_ertraege_euro: 5472,
      amortisation_prognose_jahr: null, amortisation_annahme: null,
      ertraege_je_investition: [
        { investition_id: 1, bisherige_ertraege_euro: -528 },
        { investition_id: 2, bisherige_ertraege_euro: 6000 },
      ],
    })),
  },
}))

import { RoiAnalyse, RoiVergleichBar, useRoiAnalyse } from './RoiAnalyse'

describe('RoiAnalyse — nicht bewertete Komponente', () => {
  it('ein Symbol an der nicht bewerteten Zeile, kein Grund auf der Seite (N-888)', async () => {
    const { container } = render(<RoiAnalyse anlageId={1} />, { wrapper: MemoryRouter })
    const zeile = (await screen.findByText('Daikin Split')).closest('tr')!
    const symbole = container.querySelectorAll('[data-befund]')
    expect(symbole).toHaveLength(1)
    expect(symbole[0].getAttribute('data-befund')).toBe('roi_nicht_bewertet')
    // Neben dem „—" der Einsparung, an der nicht bewerteten Zeile.
    expect(symbole[0].closest('td')).toBe(zeile.querySelectorAll('td')[2])
    expect(zeile.querySelectorAll('td')[2].textContent).toBe('—')

    // Weder Fußzeile noch Zusatz am Namen noch `title` mit dem Grund.
    expect(container.textContent).not.toMatch(/nicht bewertet/i)
    expect(container.textContent).not.toContain('Gas oder Öl')
    expect(container.querySelectorAll('[title*="Gas oder Öl"]')).toHaveLength(0)
  })

  it('zeigt in der Komponenten-Zeile Leerwerte statt einer 0-€-Ersparnis', async () => {
    render(<RoiAnalyse anlageId={1} />, { wrapper: MemoryRouter })
    const name = (await screen.findAllByText(/Daikin Split/))[0]
    const zeile = name.closest('tr')
    expect(zeile).not.toBeNull()

    const zellen = Array.from(zeile!.querySelectorAll('td')).map((td) => td.textContent?.trim())
    // Die Kosten stehen weiter da — unbewertet heißt nicht unsichtbar.
    expect(zellen.some((t) => t?.includes('8.000'))).toBe(true)
    // Ersparnis, ROI, Amortisation und CO₂ sind Leerwerte, keine Nullen.
    expect(zellen).toContain('—')
    expect(zellen.some((t) => t === '0 €')).toBe(false)
    expect(zellen.some((t) => t === '0 %')).toBe(false)

    // Spalte «Fortschritt»: an der nicht bewerteten Zeile „—", keine Quote aus den Betriebskosten allein;
    // an der bewerteten Zeile daneben steht die gemessene Quote (6.000 € ÷ 12.000 €).
    const pvZeile = screen.getByText('PV Dach').closest('tr')!
    await waitFor(() => expect(pvZeile.querySelectorAll('td')[5].textContent).toBe('50,0 %'))
    expect(zeile!.querySelectorAll('td')[5].textContent).toBe('—')
    expect(zellen.some((t) => t?.includes('6,6'))).toBe(false)
  })

  it('Diagramm „Investitionen im Vergleich": kein Einsparungs-Wert, Tooltip zeigt „—" (N-888)', async () => {
    const { result } = renderHook(() => useRoiAnalyse({ anlageId: 1 }))
    await waitFor(() => expect(result.current.investitionenChart).toHaveLength(2))
    const [split, pv] = result.current.investitionenChart
    expect(split).toMatchObject({ kosten: 8000, einsparung: null })
    expect(pv).toMatchObject({ kosten: 12000, einsparung: 900 })

    diagramm.zeichnen = true
    try {
      const { container } = render(<RoiVergleichBar vm={result.current} />)
      const flaeche = container.querySelector('.recharts-wrapper')!
      // Recharts drosselt die Mausbewegung — deshalb je Versuch eine neue.
      const erwarte = (y: number, text: string) => waitFor(() => {
        fireEvent.mouseMove(flaeche, { clientX: 300, clientY: y })
        expect(container.querySelector('.recharts-tooltip-wrapper')!.textContent).toBe(text)
      })
      await erwarte(60, 'Daikin SplitRelevante Kosten:8.000 €Jährliche Einsparung:—')
      await erwarte(200, 'PV DachRelevante Kosten:12.000 €Jährliche Einsparung:900 €/Jahr')
      // Eine per Legende ausgeblendete Reihe steht auch nicht im Tooltip.
      fireEvent.click(within(container.querySelector('.recharts-legend-wrapper')!).getByText('Jährliche Einsparung'))
      await erwarte(60, 'Daikin SplitRelevante Kosten:8.000 €')
    } finally {
      diagramm.zeichnen = false
    }
  })
})
