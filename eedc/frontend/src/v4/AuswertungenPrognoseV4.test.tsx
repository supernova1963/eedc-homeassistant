/**
 * AuswertungenPrognoseV4 — Smoke-Test (A.5 Sub 4, Element-Rebuild): die 5 Blöcke
 * rendern (Mehrjahres data-gated auf „Alle Jahre"). Die geteilten Prognose-Teile
 * (Hooks/Elemente) sind gestubbt → isoliert auf die Sicht-Komposition + Park-Hülle.
 * R18-3 (Option B): `basis` kommt als Prop (Jahr-Filter in der Dispatcher-
 * Steuerleiste, KEIN Select in der Sicht); R18-3a: Block ① kennzeichnet bei
 * „Alle Jahre" sichtbar, dass er das neueste Jahr zeigt.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, cleanup, within } from '@testing-library/react'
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
  PvgKpiMatrix: () => null, PvgStatusHinweise: () => null, PvgNichtGezaehlt: () => null, PvgLernfaktorO12: () => null,
  PvgStratifizierung: () => null, PvgStundenprofil: () => null,
  // Sonnenbahn und Korrekturprofil (eigener Block seit 12.12.2026): die Karte zeigt, welche Ansicht ihr Block ihr gibt.
  PvgHeatmap: ({ ansicht }: { ansicht?: string }) => <p data-ansicht={ansicht}>Sonnenbahn-Karte</p>,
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
  GueteWahl: () => null,
  GueteMindestfall: ({ ansicht }: { ansicht?: string }) => <p data-ansicht={ansicht}>Mindestfall</p>,
  GueteQuellenVergleich: ({ ansicht }: { ansicht?: string }) => <p data-ansicht={ansicht}>Vergleichstabelle</p>,
  GueteNichtGezaehlt: () => <p>Satz F-21</p>, GueteTageTabelle: () => null, KorrekturNutzen: () => null,
}))

// Fehlerkalender, Wetterlage/Monat, Stände (O-7/O-8): je Block ein Abruf, erst beim Aufklappen — die Hooks zählen mit.
const abrufe = vi.hoisted(() => ({ kalender: [] as unknown[][], lagen: [] as unknown[][], staende: [] as unknown[][] }))
vi.mock('../components/prognose/useKalenderLagen', () => ({
  useGueteKalender: (...args: unknown[]) => { abrufe.kalender.push(args); return { loading: false, error: null, antwort: { tage_liste: [] } } },
  useGueteLagen: (...args: unknown[]) => {
    abrufe.lagen.push(args)
    return { loading: false, error: null, antwort: { tage: 0, quellen_vergleich: { tage: 1, lagen: [], monate: [] } } }
  },
  useStaende: (...args: unknown[]) => {
    abrufe.staende.push(args)
    return { loading: false, error: null, antwort: { tag: new Date().toISOString().slice(0, 10) }, tag: null, setTag: () => {} }
  },
}))
vi.mock('../components/prognose/GueteFehlerkalender', () => ({ GueteFehlerkalender: () => <p>Kalender</p> }))
vi.mock('../components/prognose/GueteLagen', () => ({
  GueteLagen: ({ art, tabelle }: { art: string; tabelle?: string }) =>
    <p>{`Gruppen ${art}${tabelle === 'quellen_vergleich' ? ' Quellen' : ''}`}</p>,
}))
vi.mock('../components/prognose/PrognoseStaendeTabelle', () => ({
  PrognoseStaendeTabelle: ({ ansicht }: { ansicht?: string }) => <p data-ansicht={ansicht}>Stände-Tabelle</p>,
}))

import AuswertungenPrognoseV4 from './AuswertungenPrognoseV4'
import { wahlGemeinsamSatz, quellenLagenGrundmengeSatz } from '../components/prognose/kalenderLagenTexte'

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

  it('O-7/O-8: drei neue Blöcke nach Prognosegüte und Quellen-Vergleich, vor dem Tages-/Stundenprofil', () => {
    guete.quelle = 'solcast'
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    const folge = ['Prognosegüte', 'Quellen-Vergleich', 'Fehlerkalender', 'Nach Wetterlage und Monat', 'Stände eines Tages',
      'Tages-/Stundenprofil'].map((t) => screen.getByText(t))
    for (let i = 1; i < folge.length; i++) {
      expect(folge[i - 1].compareDocumentPosition(folge[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    }
  })

  it('O-7/O-8: kein Abruf, solange die Blöcke zu sind — Aufklappen ruft je Block seine Route, mit der Wahl der Prognosegüte', () => {
    abrufe.kalender.length = 0; abrufe.lagen.length = 0; abrufe.staende.length = 0
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect([abrufe.kalender.length, abrufe.lagen.length, abrufe.staende.length]).toEqual([0, 0, 0])
    fireEvent.click(screen.getByText('Fehlerkalender'))
    expect(abrufe.kalender.at(-1)).toEqual([1, 30, 'vortag'])
    expect(screen.getByText('Kalender')).toBeInTheDocument()
    // Ohne fremde Quelle steht kein Block «Quellen-Vergleich» — der Satz nennt ihn dann nicht (C5, Lesedurchgang Punkt 9).
    expect(screen.getByText(wahlGemeinsamSatz(false))).toBeInTheDocument()
    expect(screen.queryByText(wahlGemeinsamSatz(true))).toBeNull()
    expect([abrufe.lagen.length, abrufe.staende.length]).toEqual([0, 0])
    fireEvent.click(screen.getByText('Nach Wetterlage und Monat'))
    expect(abrufe.lagen.at(-1)).toEqual([1, 30, 'vortag'])
    expect(screen.getByText('Gruppen lagen')).toBeInTheDocument()
    expect(screen.getByText('Gruppen monate')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Stände eines Tages'))
    expect(abrufe.staende.at(-1)).toEqual([1])
    expect(screen.getByText('Stände-Tabelle')).toBeInTheDocument()
    // Die gemeinsame Wahl steht an jedem der drei Blöcke, die sie nutzen (Prognosegüte, Kalender, Lagen).
    fireEvent.click(screen.getByText('Prognosegüte'))
    expect(screen.getAllByText(wahlGemeinsamSatz(false))).toHaveLength(3)
    // Ohne fremde Quelle keine zweite Gruppierung, auch wenn die Antwort das Feld trägt.
    expect(screen.queryByText('Gruppen lagen Quellen')).toBeNull()
  })

  it('C5 «Weg 2»: Umschalter «Diagramm | Tabelle» an Prognosegüte, Quellen-Vergleich und Stände — Standard Diagramm, gemerkt', () => {
    guete.quelle = 'solcast'
    const { unmount } = render(<AuswertungenPrognoseV4 basis={basis()} />)
    for (const titel of ['Prognosegüte', 'Quellen-Vergleich', 'Stände eines Tages', 'Fehlerkalender']) fireEvent.click(screen.getByText(titel))
    for (const titel of ['Prognosegüte', 'Quellen-Vergleich', 'Stände eines Tages']) {
      expect(screen.getByRole('group', { name: `Darstellung ${titel}` })).toBeInTheDocument()
    }
    // Gegenprobe: der Fehlerkalender (ein Diagramm ohne gepflegte Tabelle) trägt keinen.
    expect(screen.queryByRole('group', { name: 'Darstellung Fehlerkalender' })).toBeNull()
    expect(['Mindestfall', 'Vergleichstabelle', 'Stände-Tabelle'].map((t) => screen.getByText(t).dataset.ansicht))
      .toEqual(['chart', 'chart', 'chart'])
    const staende = screen.getByRole('group', { name: 'Darstellung Stände eines Tages' })
    fireEvent.click(within(staende).getByRole('button', { name: 'Tabelle' }))
    expect(['Mindestfall', 'Vergleichstabelle', 'Stände-Tabelle'].map((t) => screen.getByText(t).dataset.ansicht))
      .toEqual(['chart', 'chart', 'tabelle'])
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:v4-auswertungen-prognose')!).tabelle).toEqual(['staende'])
    unmount()
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.getByText('Stände-Tabelle').dataset.ansicht).toBe('tabelle')
  })

  it('O-8: mit fremder Quelle die zweite Gruppierung — die Quellen über die Tage des Quellen-Vergleichs, Satz aus dem Feld', () => {
    guete.quelle = 'solcast'
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    fireEvent.click(screen.getByText('Nach Wetterlage und Monat'))
    expect(screen.getByText('Gruppen lagen')).toBeInTheDocument()
    expect(screen.getByText('Gruppen lagen Quellen')).toBeInTheDocument()
    expect(screen.getByText('Gruppen monate Quellen')).toBeInTheDocument()
    expect(screen.getByText(quellenLagenGrundmengeSatz(1))).toBeInTheDocument()
  })

  it('Block «Sonnenbahn und Korrekturprofil»: eigener Block nach der Prognosegüte, eigener Umschalter, gemerkt', () => {
    guete.quelle = 'solcast'
    const { unmount } = render(<AuswertungenPrognoseV4 basis={basis()} />)
    const folge = ['Prognosegüte', 'Sonnenbahn und Korrekturprofil', 'Quellen-Vergleich'].map((t) => screen.getByText(t))
    for (let i = 1; i < folge.length; i++) {
      expect(folge[i - 1].compareDocumentPosition(folge[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    }
    // Lazy: zu ⇒ keine Karte; die Prognosegüte allein aufgeklappt rendert sie nicht mehr.
    fireEvent.click(screen.getByText('Prognosegüte'))
    expect(screen.queryByText('Sonnenbahn-Karte')).toBeNull()
    fireEvent.click(screen.getByText('Sonnenbahn und Korrekturprofil'))
    expect(screen.getAllByText('Sonnenbahn-Karte')).toHaveLength(1)
    expect(screen.getByText('Sonnenbahn-Karte').dataset.ansicht).toBe('chart')
    // Der Umschalter der Prognosegüte schaltet die Karte nicht mehr …
    fireEvent.click(within(screen.getByRole('group', { name: 'Darstellung Prognosegüte' })).getByRole('button', { name: 'Tabelle' }))
    expect(screen.getByText('Mindestfall').dataset.ansicht).toBe('tabelle')
    expect(screen.getByText('Sonnenbahn-Karte').dataset.ansicht).toBe('chart')
    // … der eigene schon, und er wird je Block gemerkt.
    fireEvent.click(within(screen.getByRole('group', { name: 'Darstellung Sonnenbahn und Korrekturprofil' })).getByRole('button', { name: 'Tabelle' }))
    expect(screen.getByText('Sonnenbahn-Karte').dataset.ansicht).toBe('tabelle')
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:v4-auswertungen-prognose')!).tabelle.sort()).toEqual(['genauigkeit', 'sonnenbahn'])
    unmount()
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.getByText('Sonnenbahn-Karte').dataset.ansicht).toBe('tabelle')
  })

  it('Vollbild «Quellen-Vergleich»: die Wahl von Zeitraum und Stand steht im Kopf und bleibt, wenn der Block für den Stand wegfällt', () => {
    guete.quelle = 'solcast'
    const { rerender } = render(<AuswertungenPrognoseV4 basis={basis()} />)
    // Im Seitenfluss zeigt der Quellen-Vergleich keine Wahl (wie bisher).
    fireEvent.click(screen.getByText('Quellen-Vergleich'))
    expect(screen.queryByText(wahlGemeinsamSatz(true))).toBeNull()
    const kopf = screen.getByText('Quellen-Vergleich').closest('section')!
    fireEvent.click(within(kopf as HTMLElement).getByRole('button', { name: 'Fokus / Vollbild' }))
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent(/^Quellen-Vergleich/)
    expect(screen.getByText('Vergleichstabelle')).toBeInTheDocument()
    expect(screen.getAllByText(wahlGemeinsamSatz(true))).toHaveLength(1)
    // Für den neuen Stand keine fremde Quelle mit Wert ⇒ der Block fällt aus der Liste; die Wahl bleibt im Kopf stehen.
    guete.quelle = 'eedc'
    rerender(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.queryByText('Vergleichstabelle')).toBeNull()
    expect(screen.getByText(/Für diesen Zeitraum liegen keine Daten vor/)).toBeInTheDocument()
    expect(screen.getAllByText(wahlGemeinsamSatz(false))).toHaveLength(1)
    // Gegenprobe: das Vollbild eines anderen Blocks trägt keine Wahl im Kopf.
    fireEvent.click(screen.getByRole('button', { name: 'Zurück' }))
    const sonne = screen.getByText('Sonnenbahn und Korrekturprofil').closest('section')!
    fireEvent.click(within(sonne as HTMLElement).getByRole('button', { name: 'Fokus / Vollbild' }))
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent(/^Sonnenbahn und Korrekturprofil/)
    expect(screen.queryByText(wahlGemeinsamSatz(false))).toBeNull()
  })

  it('Block «Sonnenbahn»: geparkte Karte (card:heatmap) ⇒ Block verborgen, Karte einmal auf dem Parkplatz; Fokus zeigt die Karte', () => {
    localStorage.setItem('eedc-park:v4-auswertungen-prognose', JSON.stringify([{ id: 'card:heatmap', titel: 'Sonnenbahn und Korrekturprofil' }]))
    const { unmount } = render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(screen.queryByText('Sonnenbahn-Karte')).toBeNull()
    expect(screen.getByText(/Parkplatz \(1\)/)).toBeInTheDocument()
    expect(screen.queryByText('Sonnenbahn und Korrekturprofil')).toBeNull()
    fireEvent.click(screen.getByText(/Parkplatz \(1\)/))
    expect(screen.getAllByText('Sonnenbahn und Korrekturprofil')).toHaveLength(1)
    unmount(); localStorage.clear()
    // Gespeicherte Reihenfolge von vor dem Block (Sonnenbahn unbekannt) ⇒ der Block reiht sich hinter die Prognosegüte ein.
    localStorage.setItem('eedc-bloecke:v4-auswertungen-prognose', JSON.stringify({
      order: ['genauigkeit', 'pvgis', 'pvstrings', 'mehrjahr', 'sonnenangebot', 'fehlerkalender', 'guete-lagen', 'staende', 'profil'], zu: [],
    }))
    render(<AuswertungenPrognoseV4 basis={basis()} />)
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:v4-auswertungen-prognose')!).order.slice(0, 3)).toEqual(['genauigkeit', 'sonnenbahn', 'pvgis'])
    const kopf = screen.getByText('Sonnenbahn und Korrekturprofil').closest('section')!
    fireEvent.click(within(kopf as HTMLElement).getByRole('button', { name: 'Fokus / Vollbild' }))
    // Fokus: nur dieser Block, mit seinem Titel, seiner Karte und seinem Umschalter.
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent(/^Sonnenbahn und Korrekturprofil/)
    expect(screen.getAllByText('Sonnenbahn-Karte')).toHaveLength(1)
    expect(screen.queryByText('Prognosegüte')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Tabelle' }))
    expect(screen.getByText('Sonnenbahn-Karte').dataset.ansicht).toBe('tabelle')
  })
})
