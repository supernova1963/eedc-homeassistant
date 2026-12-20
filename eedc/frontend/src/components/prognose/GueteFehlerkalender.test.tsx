/**
 * Fehlerkalender («App: Prognose-Seiten», Stufe C4, O-7) an einer Antwort der Route «guete/kalender», wie sie die Route
 * liefert. Der Client rechnet nichts: geprüft wird, dass Stufe, Abweichung und Stufen-Grenzen als Felder der Antwort
 * erscheinen, und die Regeln der Darstellung.
 *
 * Zusagen: jeder Tag des Zeitraums steht als Kachel, keiner wird ausgeblendet · die Tönung folgt dem Feld `stufe` (nicht
 * einer Rechnung im Client — Gegenprobe: gleiche Abweichung, andere Stufe) · ein Tag ohne PV-Messwert steht mit «—» und
 * Grund, ohne Fehlerfarbe, nie als 0,0 · ein Tag mit gemessenen 0 kWh steht wie jeder andere · die Treffer-Grenze kommt
 * aus `stufen_grenzen` (Gegenprobe: anderes Feld, anderer Text) · kein «Ausreißer» · leere Antwort · für eine Quelle
 * außerhalb der Prognosegüte nennt der Satz beide Grundmengen (Feld `quelle_in_prognoseguete`).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import type { KalenderAntwort, KalenderTag } from '../../api/prognoseKalender'
import { FEHLERKALENDER_STUFE } from '../../lib'
import { GueteFehlerkalender } from './GueteFehlerkalender'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; der Baustein liest die Uhr nicht.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-10T12:00:00')) })
afterEach(() => { vi.useRealTimers() })

const tag = (datum: string, abweichung_kwh: number | null, stufe: KalenderTag['stufe'], grund: string | null = null): KalenderTag =>
  ({ datum, abweichung_kwh, stufe, grund })

const antwort = (over: Partial<KalenderAntwort> = {}): KalenderAntwort => ({
  anlage_id: 1, von: '2026-11-30', bis: '2026-12-06', stand: 'vortag', quelle: 'eedc', zeile_vorhanden: true,
  quelle_in_prognoseguete: true, quelle_nicht_gezaehlt: null, tage: 5, tage_mit_abweichung: 5,
  stufen_grenzen: {
    stufen: ['treffer', 'zu_hoch', 'zu_niedrig'], treffer_anteil: 0.25, treffer_untergrenze_kwh: 1.0, regel: 'treffer: …',
  },
  tage_liste: [
    tag('2026-11-30', 0.4, 'treffer'), // Montag
    tag('2026-12-01', 4.7, 'zu_hoch'),
    tag('2026-12-02', -3.2, 'zu_niedrig'),
    tag('2026-12-03', null, null, 'kein_ist'),
    tag('2026-12-04', 2.6, 'zu_hoch'), // gemessene 0 kWh: die Abweichung ist die Prognose
    tag('2026-12-05', null, null, 'ohne_tagesvergleich'),
    tag('2026-12-06', 0.9, 'treffer'),
  ],
  quellen_nicht_gezaehlt: [], grundmenge: {},
  ...over,
})

const kacheln = (c: HTMLElement) => Array.from(c.querySelectorAll('[role="img"]'))

describe('O-7 · Fehlerkalender', () => {
  it('jeder Tag eine Kachel; Abweichung und Stufe aus den Feldern; Tag ohne PV-Messwert «—» ohne Fehlerfarbe', () => {
    const { container } = render(<GueteFehlerkalender antwort={antwort()} />)
    const k = kacheln(container)
    expect(k).toHaveLength(7)
    expect(k.map((e) => e.getAttribute('data-stufe'))).toEqual(
      ['treffer', 'zu_hoch', 'zu_niedrig', 'ohne', 'zu_hoch', 'ohne', 'treffer'])
    expect(k.map((e) => e.textContent)).toEqual(['30.11.+0,4', '1.12.+4,7', '2-3,2', '3—', '4+2,6', '5—', '6+0,9'])
    // Kein Tag ohne Messwert als 0,0, keine Fehlerfarbe: die Kachel trägt die neutrale Tönung.
    expect(k[3].className).toContain(FEHLERKALENDER_STUFE.ohne)
    expect(k[3].getAttribute('aria-label')).toBe('03.12.2026: kein PV-Messwert.')
    // HP-3: ein Tag, an dem der PV-Zähler den Tag nicht ganz deckt, nennt denselben Grund wie die Tage neben der Güte.
    const { container: c2 } = render(<GueteFehlerkalender antwort={antwort({ tage_liste: [
      tag('2026-11-30', null, null, 'pv_randluecke')] })} />)
    expect(kacheln(c2)[0].getAttribute('aria-label')).toBe('30.11.2026: PV-Zähler deckt den Tag nicht ganz.')
    expect(container.textContent).not.toContain('0,0')
    // Grundmengen: alle Tage des Zeitraums, gefärbt die gemeinsamen Tage aus dem Feld.
    expect(container.textContent).toContain('Jeder Tag des Zeitraums steht als Kachel (7 Tage).')
    expect(container.textContent).toContain('Gefärbt sind die gemeinsamen Tage (5)')
    expect(container.textContent).not.toMatch(/Ausreißer/i)
    // Tooltip aus den Feldern.
    fireEvent.mouseEnter(k[1].parentElement as HTMLElement)
    expect(screen.getByText('01.12.2026: zu hoch — die Prognose lag +4,7 kWh neben dem gemessenen Ertrag.')).toBeInTheDocument()
  })

  it('fremde Quelle: gefärbt die Tage der Prognosegüte, an denen auch sie eine Prognose hat — beide Zahlen aus Feldern', () => {
    const a = antwort({ quelle: 'solcast', quelle_in_prognoseguete: false, tage: 5, tage_mit_abweichung: 2 })
    const t = render(<GueteFehlerkalender antwort={a} />).container.textContent ?? ''
    expect(t).toContain('Gefärbt sind die gemeinsamen Tage der Prognosegüte (5), an denen auch Solcast eine Prognose hat (2);')
    // Gegenprobe: dieselbe Antwort mit der Quelle in der Prognosegüte nennt nur eine Zahl.
    expect(t).not.toContain('dieselben, über die die Prognosegüte zählt')
  })

  it('die Tönung folgt dem Feld «stufe» — Gegenprobe: dieselbe Abweichung mit anderer Stufe tönt anders', () => {
    const a = antwort({ tage_liste: [tag('2026-11-30', 0.4, 'zu_hoch')] })
    const k = kacheln(render(<GueteFehlerkalender antwort={a} />).container)
    expect(k[0].getAttribute('data-stufe')).toBe('zu_hoch')
    expect(k[0].className).toContain(FEHLERKALENDER_STUFE.zu_hoch)
  })

  it('die Treffer-Grenze kommt aus «stufen_grenzen» — Gegenprobe mit anderem Feld', () => {
    const { container, unmount } = render(<GueteFehlerkalender antwort={antwort()} />)
    expect(container.textContent).toContain('Treffer: höchstens 25 % des gemessenen Ertrags (mindestens 1 kWh) daneben')
    unmount()
    const anders = antwort()
    anders.stufen_grenzen = { ...anders.stufen_grenzen, treffer_anteil: 0.3, treffer_untergrenze_kwh: 1.5 }
    const zwei = render(<GueteFehlerkalender antwort={anders} />).container
    expect(zwei.textContent).toContain('Treffer: höchstens 30 % des gemessenen Ertrags (mindestens 1,5 kWh) daneben')
  })

  it('Wochenraster ab Montag: ein Zeitraum, der am Mittwoch beginnt, hat zwei leere Felder davor', () => {
    const a = antwort({ tage_liste: [tag('2026-12-02', -3.2, 'zu_niedrig')] })
    const { container } = render(<GueteFehlerkalender antwort={a} />)
    const raster = container.querySelector('.grid-cols-7') as HTMLElement
    // 7 Kopfzellen, 2 leere Felder, 1 Kachel.
    expect(raster.children).toHaveLength(10)
  })

  it('ohne Zeile der Quelle: alle Tage grau mit Grund und ein Satz; leere Antwort ohne Kachel', () => {
    const a = antwort({
      quelle: 'sfml', zeile_vorhanden: false, tage: 0, tage_mit_abweichung: 0,
      tage_liste: [tag('2026-11-30', null, null, 'keine_prognose')],
    })
    const { container, unmount } = render(<GueteFehlerkalender antwort={a} />)
    expect(container.textContent).toContain('liegt von SFML für keinen Tag mit gemessenem Ertrag eine Prognose vor')
    expect(kacheln(container)[0].getAttribute('aria-label')).toBe('30.11.2026: keine Prognose.')
    unmount()
    const leer = render(<GueteFehlerkalender antwort={antwort({ tage_liste: [], tage: 0, tage_mit_abweichung: 0 })} />)
    expect(kacheln(leer.container)).toHaveLength(0)
    expect(leer.container.textContent).toContain('Jeder Tag des Zeitraums steht als Kachel (0 Tage).')
  })
})
