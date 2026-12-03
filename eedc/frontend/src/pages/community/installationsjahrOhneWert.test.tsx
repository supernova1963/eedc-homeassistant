import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ThemeProvider } from '../../context/ThemeContext'
import { stubMatchMedia } from '../../test/render'
import { DeineAnlage } from './CommunityStatistikenTeile'
import { RegionaleEinordnung, type RegionalStats } from './CommunityRegionalTeile'
import { zeitraumOptionen } from '../../v4/CommunityV4'
import type { CommunityBenchmarkResponse } from '../../api/community'

// ─── N-833 (3.12.2026): ohne Installationsdatum kein Installationsjahr ────────
//
// Bis 4.3.4 sandte eedc ohne gepflegtes Installationsdatum das laufende Jahr — ein
// erfundener Wert. Seitdem geht kein Jahr mit, und der Community-Server liefert für
// die eigene Anlage `installation_jahr: null`. Vorher zeigte die Kachel «Installation»
// dann «null», die Regional-Zeile stand leer, und «Seit Installation» war wählbar,
// obwohl der Server darauf mit den letzten 12 Monaten antwortet.

beforeEach(() => {
  stubMatchMedia()
})

function benchmark(installation_jahr: number | null): CommunityBenchmarkResponse {
  return {
    anlage: { kwp: 9.8, ausrichtung: 'süd', neigung_grad: 30, region: 'BY', installation_jahr },
  } as unknown as CommunityBenchmarkResponse
}

const REGIONAL: RegionalStats = {
  region: 'BY', regionName: 'Bayern', spezErtrag: null, regionDurchschnitt: null, communityDurchschnitt: null,
  rang: null, anzahlAnlagen: 3, abweichungRegion: null, abweichungCommunity: null, perzentilRegion: null,
}

describe('Installationsjahr ohne Wert', () => {
  it('Kachel und Regional-Zeile fehlen ohne Jahr; mit Jahr stehen sie da (Gegenprobe)', () => {
    const { unmount } = render(<ThemeProvider><DeineAnlage benchmark={benchmark(null)} ausstattung={[]} /></ThemeProvider>)
    expect(screen.queryByText('Installation')).toBeNull()
    expect(screen.queryByText('null')).toBeNull()
    unmount()

    render(<ThemeProvider><DeineAnlage benchmark={benchmark(2021)} ausstattung={[]} /></ThemeProvider>)
    expect(screen.getByText('Installation')).toBeInTheDocument()
    expect(screen.getByText('2021')).toBeInTheDocument()
  })

  it('Regional: keine leere Zeile «Installation:» ohne Jahr', () => {
    const { unmount } = render(<ThemeProvider><RegionaleEinordnung benchmark={benchmark(null)} regionalStats={REGIONAL} /></ThemeProvider>)
    expect(screen.queryByText('Installation:')).toBeNull()
    unmount()

    render(<ThemeProvider><RegionaleEinordnung benchmark={benchmark(2021)} regionalStats={REGIONAL} /></ThemeProvider>)
    expect(screen.getByText('Installation:')).toBeInTheDocument()
  })

  it('«Seit Installation» ist ohne Jahr nicht wählbar, vor dem Laden und mit Jahr schon', () => {
    const werte = (j: number | null | undefined) => zeitraumOptionen(j).map((o) => o.value)
    expect(werte(null)).not.toContain('seit_installation')
    expect(werte(null)).toContain('letzte_12_monate')
    expect(werte(2021)).toContain('seit_installation')
    expect(werte(undefined)).toContain('seit_installation')
  })
})
