/**
 * Stände eines Tages («App: Prognose-Seiten», Stufe C4, O-8) an einer Antwort der Route «staende». Der Client rechnet
 * nichts: jeder Stand und das Ist erscheinen als Feld der Antwort. Das Ist ohne PV-Messwert steht als «—» mit Grund, nie
 * als 0,0; gemessene 0 kWh stehen als 0,0; ein Tag ohne Tagesvergleich sagt, dass er in keiner Güte zählt; Regel F-21
 * mit «keine Spalte»; leere Antwort mit Satz.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render } from '@testing-library/react'
import { renderMitProvidern, stubMatchMedia } from '../../test/render'
import type { StaendeAntwort } from '../../api/prognoseKalender'
import { PrognoseStaendeTabelle } from './PrognoseStaendeTabelle'
import { staendeAchse, staendeDiagrammDaten } from './staendeDiagrammDaten'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; der Baustein liest die Uhr nicht.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-10T12:00:00')) })
afterEach(() => { vi.useRealTimers() })

const antwort = (over: Partial<StaendeAntwort> = {}): StaendeAntwort => ({
  anlage_id: 1, tag: '2026-12-04', quellen: ['eedc', 'sfml'],
  zeilen: [
    { stand_tag: '2026-12-03', stunde: 22, werte: { eedc: 9.4, sfml: 11.2 } },
    { stand_tag: '2026-12-04', stunde: 7, werte: { eedc: 8.1 } },
    { stand_tag: '2026-12-04', stunde: 13, werte: { eedc: 6.6, sfml: 7.3 } },
  ],
  ist_kwh: 5.9, ist_grund: null, tagesvergleich: true, treffer_unten_kwh: 4.9, treffer_oben_kwh: 6.9,
  quellen_nicht_gezaehlt: [],
  ...over,
})

const zeilen = (c: HTMLElement) => Array.from(c.querySelectorAll('tbody tr')).map((r) => r.textContent)

describe('O-8 · Stände eines Tages', () => {
  it('jeder Stand je Stunde und Quelle aus den Feldern, das Ist als Ziel; ohne Wert «—»', () => {
    const { container } = render(<PrognoseStaendeTabelle antwort={antwort()} />)
    expect(Array.from(container.querySelectorAll('thead th')).map((t) => t.textContent)).toEqual(
      ['Stand', 'eedc (kWh)', 'SFML (kWh)'])
    expect(zeilen(container)).toEqual(['03.12.2026, 22 Uhr9,411,2', '7 Uhr8,1—', '13 Uhr6,67,3'])
    expect(container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: 5,9 kWh')
    expect(container.querySelector('[data-testid="staende-ohne-tagesvergleich"]')).toBeNull()
  })

  it('Ist ohne PV-Messwert: «—» mit Grund, nie 0,0 — gemessene 0 kWh stehen als 0,0 (Gegenprobe)', () => {
    const ohne = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: null, ist_grund: 'kein_ist' })} />)
    expect(ohne.container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: — (kein PV-Messwert)')
    expect(ohne.container.textContent).not.toContain('0,0')
    ohne.unmount()
    const null0 = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: 0 })} />)
    expect(null0.container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: 0,0 kWh')
    null0.unmount()
    const laeuft = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: null, ist_grund: 'heute_laeuft' })} />)
    expect(laeuft.container.textContent).toContain('Ertrag gemessen: — (der Tag läuft noch)')
    laeuft.unmount()
    const rand = render(<PrognoseStaendeTabelle antwort={antwort({ ist_kwh: null, ist_grund: 'pv_randluecke' })} />)
    expect(rand.container.querySelector('[data-testid="staende-ist"]')?.textContent)
      .toBe('Ertrag gemessen: — (PV-Zähler deckt den Tag nicht ganz)')
  })

  it('Tag ohne Tagesvergleich: das Ist steht, der Satz sagt, dass er in keiner Güte zählt', () => {
    const { container } = render(<PrognoseStaendeTabelle antwort={antwort({ tagesvergleich: false })} />)
    expect(container.textContent).toContain('Ertrag gemessen: 5,9 kWh')
    expect(container.textContent).toContain('zählt aber in keiner Prognosegüte')
  })

  it('F-21: eine nicht gezählte Quelle hat keine Spalte, ein Satz je Grund; leere Antwort mit Satz', () => {
    const a = antwort({
      quellen: [], zeilen: [], ist_kwh: null, ist_grund: 'kein_ist',
      quellen_nicht_gezaehlt: [{ quelle: 'noxcast', grund: 'keine_mitschrift' }, { quelle: 'solcast', grund: 'nicht_gewaehlt' }],
    })
    const { container } = render(<PrognoseStaendeTabelle antwort={a} />)
    expect(container.querySelector('table')).toBeNull()
    expect(container.textContent).toContain('Für diesen Tag liegen keine mitgeschriebenen Stände vor.')
    expect(container.textContent).toContain('Für NoxCast schreibt eedc an dieser Anlage keine Stände mit')
    expect(container.textContent).toContain('Deshalb steht hier keine Spalte.')
    expect(container.textContent).toContain('Solcast kommt aus Home Assistant und gehört zu keiner bestimmten Anlage.')
    expect(container.querySelector('a, button')).toBeNull()
  })

  it('Ansicht «Diagramm» (C5): Punkte und Band nur aus den Feldern, Trennung am Tageswechsel; Sätze wie in der Tabelle', () => {
    // Jeder Punkt trägt die Felder der Antwort — Stand je Quelle, das Ist, das Band aus treffer_unten/oben_kwh.
    const d = staendeDiagrammDaten(antwort())
    expect(d.punkte.map((p) => [p.stand_tag, p.stunde, p.eedc ?? null, p.sfml ?? null, p.ist, p.band])).toEqual([
      ['2026-12-03', 22, 9.4, 11.2, 5.9, [4.9, 6.9]], ['2026-12-04', 7, 8.1, null, 5.9, [4.9, 6.9]],
      ['2026-12-04', 13, 6.6, 7.3, 5.9, [4.9, 6.9]]])
    expect([d.tageswechsel, d.mitIst, d.mitBand]).toEqual([1, true, true])
    // Gegenproben: ohne Ist kein Ist, ohne Grenzen kein Band; nur Stände vom Tag selbst ⇒ keine Trennung.
    const laeuft = staendeDiagrammDaten(antwort({ ist_kwh: null, ist_grund: 'heute_laeuft', treffer_unten_kwh: null,
      treffer_oben_kwh: null, zeilen: [{ stand_tag: '2026-12-04', stunde: 3, werte: { eedc: 13.2 } }] }))
    expect([laeuft.tageswechsel, laeuft.mitIst, laeuft.mitBand, 'ist' in laeuft.punkte[0], 'band' in laeuft.punkte[0]])
      .toEqual([null, false, false, false, false])
    expect(staendeDiagrammDaten(antwort({ treffer_unten_kwh: null, treffer_oben_kwh: null })).mitBand).toBe(false)

    // Im Block: das Diagramm statt Tabelle und Karten; Ist-Zeile, Satz zum Band und F-21 bleiben.
    stubMatchMedia()
    const { container } = renderMitProvidern(<PrognoseStaendeTabelle antwort={antwort({
      quellen_nicht_gezaehlt: [{ quelle: 'solcast', grund: 'nicht_gewaehlt' }] })} ansicht="chart" />)
    expect(container.querySelector('[data-testid="staende-diagramm"]')).not.toBeNull()
    expect(container.querySelector('table')).toBeNull()
    expect(container.querySelector('[data-testid="staende-ist"]')?.textContent).toBe('Ertrag gemessen: 5,9 kWh')
    expect(container.querySelector('[data-testid="staende-treffer-satz"]')?.textContent).toContain('höchstens 25 %')
    expect(container.textContent).toContain('Solcast kommt aus Home Assistant')
    // Ohne Band kein Satz dazu; ohne Stände kein Achsenkreuz, sondern der Leer-Satz.
    const ohneBand = renderMitProvidern(<PrognoseStaendeTabelle antwort={antwort({ treffer_unten_kwh: null, treffer_oben_kwh: null })} ansicht="chart" />)
    expect(ohneBand.container.querySelector('[data-testid="staende-treffer-satz"]')).toBeNull()
    const leer = renderMitProvidern(<PrognoseStaendeTabelle antwort={antwort({ zeilen: [], quellen: [] })} ansicht="chart" />)
    expect(leer.container.querySelector('[data-testid="staende-diagramm"]')).toBeNull()
    expect(leer.container.textContent).toContain('Für diesen Tag liegen keine mitgeschriebenen Stände vor.')
  })

  it('Achse (Darstellung): eng beieinander knapp unter der kleinsten Linie, eine Quelle nah an 0 ⇒ ab 0', () => {
    // Lage Mockup: Stände 15–25 kWh, Ist 17,2, Band 12,9–21,5 ⇒ Rand 1,21 ⇒ 11,69 … 26,21 ⇒ Schritt 5: 10 bis 30.
    expect(staendeAchse([12.9, 25])).toEqual([10, 30])
    // Lage Lab: eedc/Open-Meteo 13–14 kWh, NoxCast 1,7 kWh (8 statt 20 kWp) ⇒ ab 0, Schritt 4.
    expect(staendeAchse([1.7, 14.2])).toEqual([0, 16])
    // Gegenprobe an der Grenze: kleinste Linie über einem Viertel der größten ⇒ nicht ab 0 (3 … 15, Schritt 3).
    expect(staendeAchse([4, 14])).toEqual([3, 15])
    // Lage Server-Kopie 04.12.: Band 2,84 … Stände 8,2 ⇒ 2 bis 10, Marken 2 · 4 · 6 · 8 · 10 (vorher 2 · 4 · 6 · 9).
    expect(staendeAchse([2.84, 8.2])).toEqual([2, 10])
    // Eine flache Linie bekommt trotzdem eine Höhe; ein Band unter 0 (Ist unter 1 kWh) beginnt bei 0.
    expect(staendeAchse([13.8, 13.8])).toEqual([13, 17])
    expect(staendeAchse([-0.5, 1.5])).toEqual([0, 4])
    expect(staendeAchse([Infinity, -Infinity])).toEqual([0, 4])
    // Immer vier gleiche Teile auf einer runden Schrittweite.
    for (const [u, o] of [[0.3, 60], [12.9, 25], [40, 41], [100, 900]] as const) {
      const [von, bis] = staendeAchse([u, o])
      expect(von <= u || u < 0).toBe(true)
      expect(bis).toBeGreaterThanOrEqual(o)
      expect([1, 2, 3, 4, 5, 10, 15, 20, 25, 50, 75, 100, 150, 200, 250, 500, 1000]).toContain((bis - von) / 4)
    }
  })
})
