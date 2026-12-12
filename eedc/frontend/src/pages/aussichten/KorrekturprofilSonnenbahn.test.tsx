/**
 * «Sonnenbahn und Korrekturprofil» (Auswertungen → Prognose, C5): die Karte zeichnet, was die Route `…/sonnenbahn`
 * liefert — ein Feld, das nicht wirkt, schraffiert (Diagramm) bzw. blass (Tabelle); kein Sonnenpunkt unter dem Horizont;
 * Umschalter Diagramm ⇄ Tabelle über `ansicht`; Satz statt Feldern in der Saison-Sicht; ohne Koordinaten nur der Weg.
 * Recharts zeichnet in jsdom mit fester Größe (der `ResponsiveContainer` reicht 800 × 400 durch).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { cloneElement, type ReactElement } from 'react'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { renderMitProvidern, stubMatchMedia } from '../../test/render'
import type { SonnenbahnAntwort } from '../../api/korrekturprofil'

vi.mock('recharts', async (orig) => ({
  ...(await orig<Record<string, unknown>>()),
  ResponsiveContainer: ({ children }: { children: ReactElement }) => cloneElement(children, { width: 800, height: 400 } as never),
}))

const api = vi.hoisted(() => ({ getProfile: vi.fn(), getSonnenbahn: vi.fn(), aggregateKorrekturprofil: vi.fn() }))
vi.mock('../../api/korrekturprofil', async (orig) => ({ ...(await orig<Record<string, unknown>>()), ...api }))

import { KorrekturprofilHeatmapCard } from './KorrekturprofilHeatmapCard'
import { legendenName } from './sonnenbahnTexte'

const feld = (az: number, hoehe: number, faktor: number, stunden: number, wirkt: boolean) => ({
  az, az_bis: az + 10, az_bin: az, az_bin_bis: az + 10, hoehe, hoehe_bis: hoehe + 10, faktor, stunden, schwelle: 15, wirkt,
})

function antwort(teil: Partial<SonnenbahnAntwort> = {}): SonnenbahnAntwort {
  return {
    anlage_id: 1, hat_koordinaten: true, datum: '2026-12-12',
    achse: { mitte: 180, von: 45, bis: 315, hoehe_bis: 70, ticks: [{ az: 90, name: 'Ost', kurz: 'O' }, { az: 180, name: 'Süd', kurz: 'S' }] },
    bahnen: [
      { art: 'sommer', datum: '2026-06-21', punkte: [[50, 0], [180, 65], [310, 0]], hoechst_hoehe: 65, stunden: [] },
      { art: 'heute', datum: '2026-12-12', punkte: [[128, 0], [180, 18.8], [232, 0]], hoechst_hoehe: 18.8,
        stunden: [{ stunde: 12, az: 175, hoehe: 18.7 }] },
    ],
    winter_nahe_heute: true,
    sonne_jetzt: { zeit: '08:11', az: 128, richtung: 'Südost', hoehe: -1.2, ueber_horizont: false },
    horizont: null,
    felder: { alle: [feld(170, 10, 0.8, 20, true), feld(180, 10, 1.2, 4, false)], klar: [], diffus: [], wechselhaft: [] },
    felder_zaehlung: { alle: { gesamt: 2, wirken: 1 }, klar: { gesamt: 0, wirken: 0 }, diffus: { gesamt: 0, wirken: 0 }, wechselhaft: { gesamt: 0, wirken: 0 } },
    felder_tage: 8, saison: [{ monat: 12, stunden: 30, wirkt: false }],
    heute_stunden: [{ stunde: 12, von: 11, bis: 12, az: 170, hoehe: 18.5, faktor: 0.88, faktor_kaskade: 0.88, stufe: 'stunde',
      klasse: 'klar', anzahl: 9, an_grenze: null }],
    stufen_zaehlung: [{ stufe: 'stunde', stunden: 1 }], prognose_heute: true, korrektur_ausgesetzt: false,
    pv: [{ az: 180, richtung: 'Süd', flaechen: [{ kwp: 12, neigung: 30, typ: 'pv-module' }] }], ausrichtung_fehlt: false,
    grenzen: { faktor_min: 0.5, faktor_max: 1.3 }, schwellen: { stunde_monat: 50 },
    ...teil,
  }
}

const profil = {
  anlage_id: 1,
  profile: [
    { profil_typ: 'sonnenstand', bin_definition: {}, faktoren: { '170_10': 0.8, '180_10': 1.2 }, datenpunkte_pro_bin: { '170_10': 20, '180_10': 4 },
      tage_eingegangen: 8, faktor_skalar: null, aktualisiert_am: null },
    { profil_typ: 'stunde', bin_definition: {}, faktoren: { 12: { 12: 0.88 } }, datenpunkte_pro_bin: { '12_12': 30 },
      tage_eingegangen: 8, faktor_skalar: null, aktualisiert_am: null },
  ],
}

describe('KorrekturprofilHeatmapCard — Sonnenbahn und Korrekturprofil', () => {
  beforeEach(() => {
    // Feste Uhr (Wächter N7): nur `Date` ist gestellt, damit `waitFor` mit echten Zeitgebern weiterläuft.
    vi.useFakeTimers({ now: new Date('2026-12-12T08:11:00+01:00'), toFake: ['Date'] })
    stubMatchMedia()
    api.getProfile.mockResolvedValue(profil)
    api.getSonnenbahn.mockResolvedValue(antwort())
  })
  afterEach(() => vi.useRealTimers())

  it('Diagramm: wirkende Felder voll, nicht wirkende schraffiert; kein Sonnenpunkt unter dem Horizont; Saison ⇒ Satz', async () => {
    const { container } = renderMitProvidern(<KorrekturprofilHeatmapCard anlageId={1} />)
    await waitFor(() => expect(container.querySelector('[data-testid="sonnenbahn-diagramm"] svg')).not.toBeNull())
    expect(container.querySelectorAll('[data-wirkt="ja"]')).toHaveLength(1)
    expect(container.querySelectorAll('[data-wirkt="nein"]')).toHaveLength(1)
    expect(container.querySelector('[data-wirkt="nein"]')?.closest('[data-title]')?.getAttribute('data-title'))
      .toContain('4 Stunden · wirkt ab 15 Stunden, noch nicht')
    expect(container.querySelector('[data-testid="sonnenbahn-sonne"]')).toBeNull()
    expect(container.querySelector('[data-pille="12"]')?.textContent).toBe('×0,88')
    expect(container.querySelectorAll('[data-testid="sonnenbahn-pv"]')).toHaveLength(1)
    expect(screen.getByText(/Felder «Alle»: 2, davon wirken 1\./)).toBeInTheDocument()
    expect(screen.getByText(/Sonne jetzt \(08:11 Uhr\) unter dem Horizont\./)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Alle · 2' })).toBeInTheDocument()
    // Keine eigene Überschrift in der Karte (der Blockkopf trägt sie, H2); «Neu aggregieren» bleibt, ebenso die Einleitung.
    expect(screen.queryByRole('heading', { name: 'Sonnenbahn und Korrekturprofil' })).toBeNull()
    expect(screen.queryByText('Sonnenbahn und Korrekturprofil')).toBeNull()
    expect(screen.getByRole('button', { name: /Neu aggregieren/ })).toBeInTheDocument()
    expect(screen.getByText(/^Wo die Sonne über der Anlage steht/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /^Saison/ }))
    expect(container.querySelectorAll('[data-wirkt]')).toHaveLength(0)
    expect(screen.getByText(/hat keinen Ort am Himmel/)).toBeInTheDocument()
  })

  it('Sonne über dem Horizont ⇒ Punkt; Tabelle: dasselbe Feld blass statt schraffiert, kein Diagramm', async () => {
    api.getSonnenbahn.mockResolvedValue(antwort({ sonne_jetzt: { zeit: '11:00', az: 165, richtung: 'Süd', hoehe: 14, ueber_horizont: true } }))
    const { container, unmount } = renderMitProvidern(<KorrekturprofilHeatmapCard anlageId={1} />)
    await waitFor(() => expect(container.querySelector('[data-testid="sonnenbahn-sonne"]')).not.toBeNull())
    expect(container.querySelector('[data-testid="sonnenbahn-sonne-zeit"]')?.textContent).toBe('jetzt 11:00')
    unmount()
    // Telefon (schmale Achse): der Punkt bleibt, die Beschriftung «jetzt HH:MM» entfällt (sie lag über den Stundenzahlen der
    // Bahn); die Uhrzeit steht in der Legende.
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({
      matches: true, media: '', onchange: null, addEventListener: vi.fn(), removeEventListener: vi.fn(),
      addListener: vi.fn(), removeListener: vi.fn(), dispatchEvent: vi.fn(),
    }))
    const k = renderMitProvidern(<KorrekturprofilHeatmapCard anlageId={1} />)
    await waitFor(() => expect(k.container.querySelector('[data-testid="sonnenbahn-sonne"]')).not.toBeNull())
    expect(k.container.querySelector('[data-testid="sonnenbahn-sonne-zeit"]')).toBeNull()
    expect(legendenName('sonne', true, antwort({ sonne_jetzt: { zeit: '11:00', az: 165, richtung: 'Süd', hoehe: 14, ueber_horizont: true } })))
      .toBe('Sonne jetzt (11:00 Uhr)')
    expect(legendenName('sonne', false, antwort())).toBe('Sonne jetzt')
    k.unmount()
    stubMatchMedia()

    const t = renderMitProvidern(<KorrekturprofilHeatmapCard anlageId={1} ansicht="tabelle" />)
    await waitFor(() => expect(t.container.querySelector('table')).not.toBeNull())
    expect(t.container.querySelector('[data-testid="sonnenbahn-diagramm"]')).toBeNull()
    const blass = t.container.querySelector('td[data-wirkt="nein"]') as HTMLElement
    expect(blass.style.opacity).toBe('0.45')
    expect(blass.getAttribute('title')).toContain('wirkt ab 15 Stunden, noch nicht')
    expect((t.container.querySelector('td[data-wirkt="ja"]') as HTMLElement).style.opacity).toBe('1')
  })

  it('ohne Koordinaten: kein Diagramm, der Weg zu den Feldern', async () => {
    api.getSonnenbahn.mockResolvedValue({ anlage_id: 1, hat_koordinaten: false } as SonnenbahnAntwort)
    const { container } = renderMitProvidern(<KorrekturprofilHeatmapCard anlageId={1} />)
    await waitFor(() => expect(screen.getByTestId('sonnenbahn-ohne-koordinaten')).toBeInTheDocument())
    expect(screen.getByTestId('sonnenbahn-ohne-koordinaten').textContent).toContain('«Breitengrad (Latitude)»')
    expect(container.querySelector('[data-testid="sonnenbahn-diagramm"]')).toBeNull()
  })
})
