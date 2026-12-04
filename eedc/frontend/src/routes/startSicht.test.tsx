/**
 * Start-Sicht (N-834): eedc öffnet ohne Hash die zuletzt gezeigte Sicht — gemerkt erst nach der ersten Adresse, nie
 * aus einem Deep-Link, nie mit Datum; eine ungültige oder unlesbare Ablage führt zu Live. Gegenprobe: ein Hash mit
 * Sicht-Pfad gewinnt.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { START_SICHT_SCHLUESSEL, StartSichtMerker, StartSichtWeiche, sichtZumMerken, startSicht } from './startSicht'

function Ziel({ name }: { name: string }) {
  const nav = useNavigate()
  return (
    <div>
      <span>{name}</span>
      <button onClick={() => nav('/cockpit/tag?datum=2026-12-01')}>tag</button>
      <button onClick={() => nav('/cockpit/monat?fokus=bilanz')}>fokus</button>
    </div>
  )
}

function App({ start }: { start: string }) {
  return (
    <MemoryRouter initialEntries={[start]}>
      <StartSichtMerker />
      <Routes>
        <Route path="/" element={<StartSichtWeiche />} />
        <Route path="/cockpit/:zeit" element={<Ziel name="cockpit" />} />
        <Route path="/auswertungen/:sub" element={<Ziel name="auswertungen" />} />
      </Routes>
    </MemoryRouter>
  )
}

describe('Start-Sicht', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.restoreAllMocks())

  it('merkt Pfad und nur h/block/doc; kein Deep-Link, keine unbekannte Sicht', () => {
    expect(sichtZumMerken('/cockpit/tag', '?datum=2026-12-01')).toBe('/cockpit/tag')
    expect(sichtZumMerken('/cockpit/aussicht', '?h=lang&x=1')).toBe('/cockpit/aussicht?h=lang')
    expect(sichtZumMerken('/einstellungen/daten', '?block=datenchecker&karte=werkbank')).toBe('/einstellungen/daten?block=datenchecker')
    expect(sichtZumMerken('/cockpit/monat', '?fokus=bilanz')).toBeNull()
    expect(sichtZumMerken('/cockpit/gibtsnicht', '')).toBeNull()
    expect(sichtZumMerken('/', '')).toBeNull()
  })

  it('liest die gemerkte Sicht; ungültig, leer oder Speicher wirft ⇒ Live', () => {
    expect(startSicht()).toBe('/cockpit/live')
    localStorage.setItem(START_SICHT_SCHLUESSEL, '/auswertungen/roi')
    expect(startSicht()).toBe('/auswertungen/roi')
    localStorage.setItem(START_SICHT_SCHLUESSEL, '/gibtsnicht/x')
    expect(startSicht()).toBe('/cockpit/live')
    localStorage.setItem(START_SICHT_SCHLUESSEL, 'https://fremd.example/')
    expect(startSicht()).toBe('/cockpit/live')
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('gesperrt', 'SecurityError') })
    expect(startSicht()).toBe('/cockpit/live')
  })

  it('Start ohne Hash öffnet die gemerkte Sicht; die erste Adresse und ein Deep-Link werden nicht gemerkt', async () => {
    localStorage.setItem(START_SICHT_SCHLUESSEL, '/auswertungen/roi')
    const { unmount } = render(<App start="/" />)
    expect(await screen.findByText('auswertungen')).toBeTruthy()
    fireEvent.click(screen.getByText('tag'))
    expect(await screen.findByText('cockpit')).toBeTruthy()
    expect(localStorage.getItem(START_SICHT_SCHLUESSEL)).toBe('/cockpit/tag')
    fireEvent.click(screen.getByText('fokus'))
    await screen.findByText('cockpit')
    expect(localStorage.getItem(START_SICHT_SCHLUESSEL)).toBe('/cockpit/tag')
    unmount()
    // Gegenprobe: eine Karte/ein Lesezeichen mit Sicht-Pfad gewinnt und wird beim Öffnen nicht gemerkt.
    render(<App start="/cockpit/jahr" />)
    expect(await screen.findByText('cockpit')).toBeTruthy()
    expect(localStorage.getItem(START_SICHT_SCHLUESSEL)).toBe('/cockpit/tag')
  })
})
