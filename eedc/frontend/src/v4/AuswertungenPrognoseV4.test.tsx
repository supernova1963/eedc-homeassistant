/**
 * AuswertungenPrognoseV4 — Smoke-Test (A.5 Sub 4, Element-Rebuild): die 5 Blöcke
 * rendern (Mehrjahres data-gated auf „Alle Jahre"). Die geteilten Prognose-Teile
 * (Hooks/Elemente) sind gestubbt → isoliert auf die Sicht-Komposition + Park-Hülle.
 * R18-3 (Option B): `basis` kommt als Prop (Jahr-Filter in der Dispatcher-
 * Steuerleiste, KEIN Select in der Sicht); R18-3a: Block ① kennzeichnet bei
 * „Alle Jahre" sichtbar, dass er das neueste Jahr zeigt.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import type { AuswertungBasis } from './useAuswertungBasis'

vi.mock('../hooks', () => ({
  useSchmaleAchse: () => false,
  useSelectedAnlage: () => ({
    anlagen: [{ id: 1, anlagenname: 'Test' }], selectedAnlageId: 1,
    selectedAnlage: { id: 1, anlagenname: 'Test' }, loading: false,
  }),
}))

const basisMock = {
  loading: false, jahr: 'alle' as number | 'alle', setJahr: vi.fn(), jahre: [2025, 2024],
  zeitraumLabel: '2024–2025', daten: [], gefiltert: [],
  stats: { anzahlMonate: 0 }, statsGesamt: { anzahlMonate: 0 }, strompreis: null, alleTarife: [],
}
const basis = () => basisMock as unknown as AuswertungBasis

// Geteilte Prognose-Teile neutralisiert (Hooks → loading, Elemente → null/[]),
// damit keine echten API-Calls laufen und die Komposition isoliert prüfbar ist.
vi.mock('../components/prognose/PrognoseVsIstTeile', () => ({
  usePrognoseVsIst: () => ({ loading: true }),
  pvgisKpiItems: () => [],
  PvgisSpeichern: () => null, PvgisMonatsChart: () => null, PvgisDetailTabelle: () => null, PvgisErklaerung: () => null,
}))
vi.mock('../components/prognose/PvStringsTeile', () => ({
  usePvStrings: () => ({ loading: true, data: null, jahresvergleichData: [] }),
  pvStringsKpiItems: () => [], exportPvStringsCsv: vi.fn(),
  PvStringHeaderZeile: () => null, PvStringBestSchlecht: () => null, PvStringSollIstBar: () => null,
  PvStringMonatsverlauf: () => null, PvStringTabelle: () => null, PvStringMehrjahr: () => null,
}))
vi.mock('../components/prognose/usePrognoseVergleich', () => ({
  usePrognoseVergleich: () => ({ loading: true }),
}))
vi.mock('../components/prognose/PrognoseVergleichTeile', () => ({
  hatLernfaktorO12: () => false, hatStratifizierung: () => false,
  PvgKpiMatrix: () => null, PvgStatusHinweise: () => null, PvgLernfaktorO12: () => null,
  PvgStratifizierung: () => null, PvgHeatmap: () => null, PvgStundenprofil: () => null,
}))
vi.mock('../components/prognose/PrognoseVergleichTabellen', () => ({
  Pvg24hTabelle: () => null, Pvg7TageTabelle: () => null,
}))
// Prognosegüte (O-5/O-6): der Abruf liegt auf Sicht-Ebene; `guete.quelle` stellt die Quelle der Anlage.
const guete = { quelle: 'eedc', nichtGezaehlt: [] as { quelle: string; grund: string }[] }
vi.mock('../components/prognose/usePrognoseGuete', () => ({
  usePrognoseGuete: () => ({
    loading: false, error: null, zeitraum: 30, stand: 'vortag', setZeitraum: () => {}, setStand: () => {},
    antwort: {
      quelle_der_anlage: guete.quelle, quellen_nicht_gezaehlt: guete.nichtGezaehlt, tage_liste: [],
      guete: { zeilen: [] },
    },
  }),
  hatQuellenVergleich: (a: { quelle_der_anlage: string }) => a.quelle_der_anlage !== 'eedc',
}))
vi.mock('../components/prognose/GueteTeile', () => ({
  GueteWahl: () => null, GueteMindestfall: () => <p>Mindestfall</p>, GueteQuellenVergleich: () => <p>Vergleichstabelle</p>,
  GueteNichtGezaehlt: () => <p>Satz F-21</p>, GueteTageTabelle: () => null, KorrekturNutzen: () => null,
}))

import AuswertungenPrognoseV4 from './AuswertungenPrognoseV4'

describe('AuswertungenPrognoseV4 (Sub 4)', () => {
  beforeEach(() => { localStorage.clear(); guete.quelle = 'eedc'; guete.nichtGezaehlt = [] })

  it('rendert 5 Blöcke (Mehrjahres data-gated bei „Alle Jahre"); KEIN Jahr-Select in der Sicht (R18-3)', () => {
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    for (const titel of [
      'Jahres-SOLL/IST gegen PVGIS',
      'SOLL/IST pro PV-String',
      'Mehrjahres-Performance',
      'Prognosegüte',
      'Tages-/Stundenprofil',
    ]) {
      expect(screen.getByText(titel)).toBeInTheDocument()
    }
    // O-6: ohne fremde Quelle kein Block «Quellen-Vergleich».
    expect(screen.queryByText('Quellen-Vergleich')).not.toBeInTheDocument()
    // R18-3: der EINE Jahr-Select sitzt im Dispatcher — hier keiner.
    expect(screen.queryByLabelText('Jahr filtern')).not.toBeInTheDocument()
  })

  it('R18-3a: Block ① kennzeichnet bei „Alle Jahre" sichtbar das gezeigte Einzeljahr', () => {
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    // Block ① ist defaultOpen → Hinweis sichtbar (neuestes Jahr = 2025).
    expect(screen.getByText(/Einzeljahr-Vergleich und zeigt das Jahr 2025/)).toBeInTheDocument()
  })

  it('zeigt bei Basis-Fetch-Fehler den B8-Fehler-Baustein mit Retry statt stiller Leere (S15)', () => {
    const refresh = vi.fn()
    Object.assign(basisMock, { error: 'Fehler beim Laden der aggregierten Daten', refresh })
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.getByText('Fehler beim Laden der aggregierten Daten')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Erneut versuchen/ }))
    expect(refresh).toHaveBeenCalledTimes(1)
    cleanup()
    Object.assign(basisMock, { error: null, refresh: undefined })
  })

  it('O-6: mit fremder Quelle steht der Block «Quellen-Vergleich» nach der Prognosegüte', () => {
    guete.quelle = 'solcast'
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    const gueteKopf = screen.getByText('Prognosegüte')
    const vergleich = screen.getByText('Quellen-Vergleich')
    const profil = screen.getByText('Tages-/Stundenprofil')
    expect(gueteKopf.compareDocumentPosition(vergleich) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(vergleich.compareDocumentPosition(profil) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('F-21: der Satz einer nicht gezählten Quelle steht ohne fremde Quelle im Block «Prognosegüte»', () => {
    guete.nichtGezaehlt = [{ quelle: 'solcast', grund: 'nicht_gewaehlt' }]
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.queryByText('Quellen-Vergleich')).not.toBeInTheDocument()
    fireEvent.click(screen.getByText('Prognosegüte'))
    expect(screen.getByText('Satz F-21')).toBeInTheDocument()
  })

  it('Gesetzt 2: eine gespeicherte Park-ID des entfallenen Genauigkeits-Trackings löst keinen Fehler aus und verbirgt keinen Block', () => {
    // So steht es im Browser eines Anwenders, der die Karte vor O-5 geparkt hatte — dazu die zwei Karten, die
    // seitdem im Tages-/Stundenprofil stehen.
    localStorage.setItem('eedc-park:v4-auswertungen-prognose', JSON.stringify([
      { id: 'card:genauigkeits-tracking', titel: 'Genauigkeits-Tracking' },
      { id: 'matrix:genauigkeit', titel: 'KPI-Matrix (Quellen × Zeiträume)' },
    ]))
    guete.quelle = 'sfml'
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    for (const titel of ['Prognosegüte', 'Quellen-Vergleich', 'Tages-/Stundenprofil']) {
      expect(screen.getByText(titel)).toBeInTheDocument()
    }
    // Der verwaiste Eintrag bleibt als Chip auf dem Parkplatz stehen (hinnehmbar, im Bericht benannt).
    expect(screen.getByText(/Parkplatz \(2\)/)).toBeInTheDocument()
    fireEvent.click(screen.getByText('Prognosegüte'))
    expect(screen.getByText('Mindestfall')).toBeInTheDocument()
  })
})
