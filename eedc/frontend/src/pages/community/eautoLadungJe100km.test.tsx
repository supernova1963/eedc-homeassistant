import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ThemeProvider } from '../../context/ThemeContext'
import { stubMatchMedia } from '../../test/render'
import { EAutoDeepDive, eautoParkIds } from './CommunityKomponentenTeile'
import { KomponentenBenchmarks } from './CommunityUebersichtTeile'
import type { CommunityBenchmarkResponse } from '../../api/community'

// ─── Fachregel E-20 (Fund N-874): «Ladung je 100 km» im Community-Reiter ──────
//
// Seit dem Feldpaar der Sendung (`eauto_verbrauch_basis_kwh`/`_km`) liefert der Server für eine Anlage, die nur
// Wallbox-Wert und Paar sendet, `ladung_gesamt: null` und `verbrauch_100km` gefüllt (`eedc-community`
// `api/benchmark.py::berechne_eauto_kpis`). Die Kachel «Ladung gesamt» entfällt, «Ladung je 100 km» steht — mit dem
// Hinweis «mit Ladeverlusten»; nichts bricht.

beforeEach(() => {
  stubMatchMedia()
})

function benchmark(eauto: Record<string, unknown>): CommunityBenchmarkResponse {
  return {
    anlage: { hat_eauto: true },
    benchmark_erweitert: { eauto },
  } as unknown as CommunityBenchmarkResponse
}

const NUR_PAAR = { ladung_gesamt: null, pv_anteil: null, km: null, verbrauch_100km: { wert: 44.6 }, v2h: null }

describe('E-Auto im Community-Reiter: «Ladung je 100 km»', () => {
  it('Komponenten: ohne «Ladung gesamt» steht die Kachel «Ladung je 100 km» mit dem Hinweis', () => {
    render(<ThemeProvider><EAutoDeepDive benchmark={benchmark(NUR_PAAR)} communityStats={null} /></ThemeProvider>)
    expect(screen.getByText('Ladung je 100 km')).toBeInTheDocument()
    expect(screen.getByText('45')).toBeInTheDocument()
    expect(screen.getByText('Zu Hause und unterwegs geladen, mit Ladeverlusten')).toBeInTheDocument()
    expect(screen.queryByText('Ladung gesamt')).toBeNull()
    expect(screen.queryByText('Verbrauch')).toBeNull()
    // Der Tipp über 20 heißt jetzt nach der Zahl.
    expect(screen.getByText(/Hohe Ladung je 100 km/)).toBeInTheDocument()
    const ids = eautoParkIds(benchmark(NUR_PAAR), null)
    expect(ids).toContain('komp-eauto-kpi-verbrauch')
    expect(ids).not.toContain('komp-eauto-kpi-ladung')
  })

  it('Übersicht: die Zeile heißt «Ladung je 100 km», «Ladung gesamt» fehlt', () => {
    render(<KomponentenBenchmarks benchmark={benchmark(NUR_PAAR)} />)
    expect(screen.getByText('Ladung je 100 km')).toBeInTheDocument()
    expect(screen.getByText('45 kWh/100km')).toBeInTheDocument()
    expect(screen.queryByText('Ladung gesamt')).toBeNull()
    expect(screen.queryByText('Verbrauch')).toBeNull()
  })

  it('Gegenprobe: mit Ladung steht auch «Ladung gesamt»', () => {
    render(<KomponentenBenchmarks benchmark={benchmark({ ...NUR_PAAR, ladung_gesamt: { wert: 150 } })} />)
    expect(screen.getByText('Ladung gesamt')).toBeInTheDocument()
    expect(screen.getByText('Ladung je 100 km')).toBeInTheDocument()
  })
})
