/**
 * Monat teilen (Bauplan Monatstext und Monatskarte 6.12.2026, Abschnitte 9 und 10, P3): Knopf im Kopf von
 * *Cockpit → Monat* nur, wenn die Sicht ihn reicht; Dialog lädt mit der gespeicherten Wahl, Umschalten schreibt
 * `eedc-monatstext:schalter`; nur angebotene Schalter; «Text kopieren» übergibt den geladenen Text; ohne Monatstext der
 * Grund, kein Bild; Bild-Adresse erst nach der Text-Antwort; Speicherweg je Plattform (HA-Rahmen ohne Apple ⇒ Navigation,
 * sonst `downloadFile`); Bildfehler ⇒ Wortlaut.
 *
 * Schwesterdateien: `src/components/datenchecker/DiagnosePaketDialog.test.tsx` (Speicherweg je Plattform),
 * `backend/tests/test_monat_teilen_route.py` (die Text- und Bild-Route).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { screen, fireEvent, waitFor } from '@testing-library/react'
import { renderMitProvidern, stubMatchMedia } from '../test/render'
import { MonatTeilenKnopf, SPEICHER_SCHLUESSEL } from './MonatTeilen'
import { MonatHeader } from './MonatRahmen'
import type { MonatTeilenText } from '../api/monatTeilen'

const download = vi.fn().mockResolvedValue(undefined)
const imHaRahmen = vi.fn(() => false)
const appleMobil = vi.fn(() => false)
vi.mock('../lib/download', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/download')>()),
  downloadFile: (...a: unknown[]) => download(...a),
  istImHaRahmen: () => imHaRahmen(),
  istAppleMobil: () => appleMobil(),
}))
const getText = vi.fn()
vi.mock('../api/monatTeilen', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/monatTeilen')>()),
  monatTeilenApi: { getText: (...a: unknown[]) => getText(...a) },
}))

const JAHR = 2026
const MONAT = 10
const TEXT = 'Monatsbilanz PV-Anlage – Oktober 2026\n12,3 kWp · Nordrhein-Westfalen\n\nPV-Erzeugung: 1.047 kWh'

function antwort(teil: Partial<MonatTeilenText> = {}): MonatTeilenText {
  return {
    verfuegbar: true, grund: null, text: TEXT,
    bundesland_angeboten: true, community_angeboten: true, euro_angeboten: true,
    bild_dateiname: `eedc-monatskarte-${JAHR}-${MONAT}.png`,
    ...teil,
  }
}

function oeffnen() {
  renderMitProvidern(<MonatTeilenKnopf anlageId={7} jahr={JAHR} monat={MONAT} />)
  fireEvent.click(screen.getByRole('button', { name: /Teilen/ }))
}

const bild = () => screen.getByAltText('Monatskarte Oktober 2026') as HTMLImageElement

let vorherLocation: Location

describe('MonatTeilen', () => {
  beforeEach(() => {
    stubMatchMedia()
    window.localStorage.clear()
    getText.mockReset().mockResolvedValue(antwort())
    download.mockReset().mockResolvedValue(undefined)
    imHaRahmen.mockReturnValue(false)
    appleMobil.mockReturnValue(false)
    vorherLocation = window.location
  })

  afterEach(() => {
    Object.defineProperty(window, 'location', { configurable: true, value: vorherLocation })
    vi.unstubAllGlobals()
  })

  it('MonatHeader zeigt den Knopf nur, wenn die Sicht ihn reicht', () => {
    const { rerender } = renderMitProvidern(<MonatHeader titel="Okt 2026" laufend={false} d={null} />)
    expect(screen.queryByRole('button', { name: /Teilen/ })).toBeNull()
    rerender(<MonatHeader titel="Okt 2026" laufend={false} d={null}
      teilen={<MonatTeilenKnopf anlageId={7} jahr={JAHR} monat={MONAT} />} />)
    expect(screen.getByRole('button', { name: /Teilen/ })).toBeTruthy()
  })

  it('lädt mit der gespeicherten Wahl, Umschalten schreibt sie und lädt neu; Bild erst nach der Antwort', async () => {
    window.localStorage.setItem(SPEICHER_SCHLUESSEL, JSON.stringify({ bundesland: false, community: true, hinweis: true, euro: true, thema: 'dunkel' }))
    let loese: (a: MonatTeilenText) => void = () => {}
    getText.mockImplementationOnce(() => new Promise((r) => { loese = r }))
    oeffnen()
    expect(screen.getByText('Monat teilen – Oktober 2026')).toBeTruthy()
    expect(screen.getByText('Monatstext wird erstellt …')).toBeTruthy()
    expect(screen.queryByAltText('Monatskarte Oktober 2026')).toBeNull()      // keine Bild-Adresse vor der Antwort
    expect(getText).toHaveBeenCalledWith(7, JAHR, MONAT, { bundesland: false, community: true, hinweis: true, euro: true })
    loese(antwort())
    await waitFor(() => expect(bild().getAttribute('src')).toContain('thema=dunkel'))
    expect(bild().getAttribute('src')).toContain('bundesland=false')
    expect((screen.getByLabelText('Monatstext') as HTMLTextAreaElement).value).toBe(TEXT)

    fireEvent.click(screen.getByRole('switch', { name: 'Monatsergebnis in Euro' }))
    await waitFor(() => expect(getText).toHaveBeenCalledTimes(2))
    expect(getText).toHaveBeenLastCalledWith(7, JAHR, MONAT, { bundesland: false, community: true, hinweis: true, euro: false })
    expect(JSON.parse(window.localStorage.getItem(SPEICHER_SCHLUESSEL)!)).toEqual(
      { bundesland: false, community: true, hinweis: true, euro: false, thema: 'dunkel' })

    // Thema wechselt nur das Bild — der Text hängt nicht am Thema.
    fireEvent.click(screen.getByRole('button', { name: 'Hell' }))
    await waitFor(() => expect(bild().getAttribute('src')).toContain('thema=hell'))
    expect(getText).toHaveBeenCalledTimes(2)
    expect(JSON.parse(window.localStorage.getItem(SPEICHER_SCHLUESSEL)!).thema).toBe('hell')
  })

  it('zeigt nur die angebotenen Schalter; «Text kopieren» übergibt den geladenen Text', async () => {
    getText.mockResolvedValue(antwort({ community_angeboten: false, euro_angeboten: false }))
    const schreibe = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText: schreibe } })
    oeffnen()
    await screen.findByLabelText('Monatstext')
    expect(screen.getByRole('switch', { name: 'Bundesland nennen' })).toBeTruthy()
    expect(screen.getByRole('switch', { name: 'Hinweis auf eedc' })).toBeTruthy()
    expect(screen.queryByRole('switch', { name: 'Community-Vergleich' })).toBeNull()
    expect(screen.queryByRole('switch', { name: 'Monatsergebnis in Euro' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /Text kopieren/ }))
    await waitFor(() => expect(schreibe).toHaveBeenCalledWith(TEXT))
    expect(await screen.findByText('Kopiert')).toBeTruthy()
  })

  it('ohne Monatstext: der Grund vom Backend, kein Text, kein Bild, keine Schalter', async () => {
    const grund = 'Für den Monatstext brauchen PV-Erzeugung, Einspeisung und Netzbezug einen Wert.\nPV-Erzeugung: für diesen Monat liegt kein Wert vor.'
    getText.mockResolvedValue(antwort({
      verfuegbar: false, grund, text: null, bundesland_angeboten: false, community_angeboten: false, euro_angeboten: false,
    }))
    oeffnen()
    expect(await screen.findByText('Für Oktober 2026 gibt es keinen Monatstext.')).toBeTruthy()
    // Zeilen bleiben erhalten: jede Zeile des Backends steht in ihrem eigenen Absatz, Wortlaut unverändert.
    const absaetze = [...screen.getByTestId('monat-teilen-grund').querySelectorAll('p')].map((p) => p.textContent)
    expect(absaetze).toEqual(grund.split('\n'))
    expect(absaetze).toHaveLength(2)
    expect(screen.queryByLabelText('Monatstext')).toBeNull()
    expect(screen.queryByAltText('Monatskarte Oktober 2026')).toBeNull()
    expect(screen.queryByRole('switch')).toBeNull()
  })

  it('Textfeld wächst mit dem Inhalt: Höhe = scrollHeight + Rahmen, ohne festes rows-Limit, neu nach Schalter und Fensterbreite', async () => {
    // jsdom rechnet kein Layout (scrollHeight/offsetHeight/clientHeight sind 0) — die Höhen werden gestellt; geprüft wird,
    // dass das Feld die gemessene Inhaltshöhe übernimmt und wann es neu misst, nicht der Umbruch selbst (Sichtprobe).
    let inhalt = 300
    const proto = HTMLTextAreaElement.prototype
    const MASSE = ['scrollHeight', 'offsetHeight', 'clientHeight'] as const
    // Die drei Größen erbt das Textfeld von Element/HTMLElement; eigene Eigenschaften am Prototyp überdecken sie nur hier.
    expect(MASSE.some((m) => Object.getOwnPropertyDescriptor(proto, m))).toBe(false)
    Object.defineProperty(proto, 'scrollHeight', { configurable: true, get: () => inhalt })
    Object.defineProperty(proto, 'offsetHeight', { configurable: true, get: () => 42 })
    Object.defineProperty(proto, 'clientHeight', { configurable: true, get: () => 40 })
    try {
      oeffnen()
      const feld = (await screen.findByLabelText('Monatstext')) as HTMLTextAreaElement
      expect(feld.style.height).toBe('302px')
      expect(feld.getAttribute('rows')).toBe('1')
      expect(feld.className).toContain('overflow-hidden')
      expect(feld.readOnly).toBe(true)

      inhalt = 360
      getText.mockResolvedValueOnce(antwort({ text: `${TEXT}\n\nMonatsergebnis: 242,89 €` }))
      fireEvent.click(screen.getByRole('switch', { name: 'Monatsergebnis in Euro' }))
      await waitFor(() => expect(feld.style.height).toBe('362px'))

      inhalt = 420                                           // schmaleres Fenster ⇒ mehr umbrochene Zeilen
      fireEvent(window, new Event('resize'))
      expect(feld.style.height).toBe('422px')
    } finally {
      for (const m of MASSE) delete (proto as unknown as Record<string, unknown>)[m]
    }
  })

  it('Bild speichern: erst nach dem Laden; HA-Rahmen ohne Apple navigiert, sonst Blob-Weg mit Dateiname', async () => {
    imHaRahmen.mockReturnValue(true)
    const assign = vi.fn()
    Object.defineProperty(window, 'location', { configurable: true, value: { ...vorherLocation, assign } })
    oeffnen()
    await screen.findByLabelText('Monatstext')
    const knopf = screen.getByRole('button', { name: /Bild speichern/ }) as HTMLButtonElement
    expect(knopf.disabled).toBe(true)
    fireEvent.load(bild())
    expect(knopf.disabled).toBe(false)
    fireEvent.click(knopf)
    expect(assign).toHaveBeenCalledWith(bild().getAttribute('src'))
    expect(download).not.toHaveBeenCalled()

    appleMobil.mockReturnValue(true)
    fireEvent.click(knopf)
    await waitFor(() => expect(download).toHaveBeenCalledWith(bild().getAttribute('src'), `eedc-monatskarte-${JAHR}-${MONAT}-hell.png`))
    expect((await screen.findByTestId('monat-teilen-gespeichert')).textContent)
      .toBe(`Heruntergeladen: eedc-monatskarte-${JAHR}-${MONAT}-hell.png`)
    expect(assign).toHaveBeenCalledTimes(1)

    download.mockRejectedValueOnce(new Error('HTTP 503'))
    fireEvent.click(knopf)
    expect(await screen.findByText('Das Bild konnte nicht gespeichert werden.')).toBeTruthy()
  })

  it('Bildfehler: Wortlaut statt Bild, Speichern bleibt gesperrt; Textfehler: FehlerZustand mit erneutem Versuch', async () => {
    oeffnen()
    await screen.findByLabelText('Monatstext')
    fireEvent.error(bild())
    expect(screen.getByTestId('monat-teilen-bildfehler').textContent)
      .toBe('Das Bild konnte nicht erstellt werden. Den Text kannst du trotzdem kopieren.')
    expect((screen.getByRole('button', { name: /Bild speichern/ }) as HTMLButtonElement).disabled).toBe(true)

    getText.mockRejectedValueOnce(new Error('HTTP 500'))
    fireEvent.click(screen.getByRole('switch', { name: 'Hinweis auf eedc' }))
    expect(await screen.findByText('Der Monatstext konnte nicht geladen werden.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Erneut versuchen/ }))
    await screen.findByLabelText('Monatstext')
  })
})
