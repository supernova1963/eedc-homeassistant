/**
 * Live-Kachel «Solar-Aussicht» («App: Prognose-Seiten», Stufe C4, O-9): Spanne und Lage-Satz aus den Feldern der
 * Live-Antwort, im selben Wortlaut wie der Kopf «Heute» (Cockpit → Aussicht).
 *
 * Zusagen: die Spanne steht nur an einer Zahl derselben Quelle · ihr Text sagt nach «Weg 1», was gemessen ist (die letzten
 * 90 Tage), verspricht nichts für den Tag und nennt keine «vergleichbaren Tage» (Gegenprobe: der alte Entwurf wäre rot) ·
 * eine fremde Spanne «liefert die Quelle» · der Lage-Satz nur mit `satz`, mit Bezug auf Messgrenze und Morgen-Stand ·
 * ohne die neuen Felder bleibt die Kachel wie vorher · Titel « (NoxCast)» wie « (SFML)».
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import SolarAussicht3Tage from './SolarAussicht3Tage'
import type { LiveWetterResponse } from '../../api/liveDashboard'
import type { SolarPrognoseTag } from '../../api/wetter'
import type { LageSatz, SpanneTag } from '../../api/aussichten'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; vor Sonnenuntergang (der Rest steht).
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-05T13:20:00')) })
afterEach(() => { vi.useRealTimers() })

const tag = (datum: string, kwh: number, eedc: number | null = kwh): SolarPrognoseTag =>
  ({ datum, pv_ertrag_kwh: kwh, eedc_kwh: eedc } as SolarPrognoseTag)
const drei = [tag('2026-12-05', 20.1), tag('2026-12-06', 17.1), tag('2026-12-07', 12.0)]

const spanne = (over: Partial<SpanneTag> = {}): SpanneTag =>
  ({ quelle: 'eedc', unten_kwh: 10.1, oben_kwh: 23.6, tage: 90, stunden_unten_kwh: null, stunden_oben_kwh: null, ...over })
const lage = (over: Partial<LageSatz> = {}): LageSatz => ({
  quelle: 'eedc', satz: 'wie_vorhergesagt', grund: null, ist_kwh: 15.0, soll_kwh: 12.7, bis_slot: 13,
  morgen_stand_kwh: 20.1, morgen_stand_stunde: 7, ...over,
})
const wetter = (over: Record<string, unknown> = {}) => ({
  sunset: '16:30', verbrauchsprofil: [], prognose_quelle: 'eedc', pv_prognose_kwh: 20.1, pv_prognose_rest_kwh: 4.2,
  pv_prognose_heute_rollend_kwh: 19.2, spanne_heute: spanne(), spanne_morgen: null, lage_satz: lage(), ...over,
} as unknown as LiveWetterResponse)

// Entschlackt (11.12.2026): Spanne und Lage-Satz von «Heute» stehen im Tooltip an «Heute ⓘ» — öffnen per Antippen/Klick.
const oeffneHeute = () => {
  fireEvent.click(screen.getByTestId('aussicht-heute-info'))
  return screen.getByTestId('aussicht-heute-tipp').textContent ?? ''
}

describe('O-9 · Spanne in der Live-Kachel', () => {
  it('eedc: «Spanne a–b kWh» unter «Heute», der Text nach «Weg 1» — Gegenprobe «vergleichbar» wäre rot', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter()} heutePvKwh={15.0} />)
    expect(screen.queryByTestId('aussicht-spanne-heute')).not.toBeInTheDocument()  // nicht mehr sichtbar unter der Zahl
    const text = oeffneHeute()
    expect(screen.getByTestId('aussicht-spanne-heute')).toHaveTextContent('Spanne 10,1–23,6 kWh')
    expect(text).toContain('Spanne: so weit lag der Ertrag an vier von fünf der letzten 90 Tage um die Prognose.')
    expect(text).toContain('Gezählt sind 90 Tage mit Prognose und gemessenem Ertrag.')
    expect(text).toContain('Sie beschreibt die vergangenen Tage und ist keine Zusage für heute.')
    const verboten = /vergleichbar|mit 80 %|liegt heute zwischen/i
    expect(text).not.toMatch(verboten)
    // Gegenprobe: der verworfene Entwurf aus K3-5 hätte die Prüfung nicht bestanden.
    expect('Spanne: an vier von fünf vergleichbaren Tagen lag der Ertrag darin.').toMatch(verboten)
  })

  it('fremde Quelle: «Die Spanne liefert die Quelle» — eedc beschreibt sie nicht mit eigenen Worten', () => {
    const w = wetter({
      prognose_quelle: 'solcast', spanne_heute: spanne({ quelle: 'solcast', unten_kwh: 14.2, oben_kwh: 21.9, tage: null }),
      lage_satz: null,
    })
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={w} heutePvKwh={15.0} />)
    const text = oeffneHeute()
    expect(screen.getByTestId('aussicht-spanne-heute')).toHaveTextContent('Spanne 14,2–21,9 kWh')
    expect(text).toContain('Die Spanne liefert die Quelle (Solcast).')
    expect(text).not.toMatch(/90 Tage|vier von fünf/)
  })

  it('die Spanne steht nur an einer Zahl derselben Quelle — morgen mit Rückfall auf eedc keine Solcast-Spanne', () => {
    const w = wetter({
      prognose_quelle: 'solcast', spanne_heute: null,
      spanne_morgen: spanne({ quelle: 'solcast', unten_kwh: 9.0, oben_kwh: 18.0, tage: null }),
      prognose_quelle_tage: [
        { datum: '2026-12-05', kwh: 20.1, vm_kwh: null, nm_kwh: null, rueckfall: null },
        { datum: '2026-12-06', kwh: null, vm_kwh: null, nm_kwh: null, rueckfall: 'eedc' },
      ],
      lage_satz: null,
    })
    const { unmount } = render(<SolarAussicht3Tage prognose3Tage={drei} wetter={w} heutePvKwh={15.0} />)
    expect(screen.queryByTestId('aussicht-spanne-morgen')).not.toBeInTheDocument()
    unmount()
    // Gegenprobe: liefert Solcast den Tag selbst, steht seine Spanne an «Morgen».
    const mit = wetter({
      prognose_quelle: 'solcast', spanne_heute: null,
      spanne_morgen: spanne({ quelle: 'solcast', unten_kwh: 9.0, oben_kwh: 18.0, tage: null }),
      prognose_quelle_tage: [
        { datum: '2026-12-05', kwh: 20.1, vm_kwh: null, nm_kwh: null, rueckfall: null },
        { datum: '2026-12-06', kwh: 16.0, vm_kwh: null, nm_kwh: null, rueckfall: null },
      ],
      lage_satz: null,
    })
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={mit} heutePvKwh={15.0} />)
    expect(screen.getByTestId('aussicht-spanne-morgen')).toHaveTextContent('Spanne 9,0–18,0 kWh')
  })
})

describe('O-9 · Lage-Satz in der Live-Kachel', () => {
  it('der Satz aus dem Feld, mit Messgrenze und Morgen-Stand — Wortlaut wie im Kopf «Heute»', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter()} heutePvKwh={15.0} />)
    expect(screen.getByTestId('aussicht-lage-kurz')).toHaveTextContent(/^Wie vorhergesagt$/)  // sichtbar: das Lage-Wort
    oeffneHeute()
    expect(screen.getByTestId('aussicht-lage-satz')).toHaveTextContent(
      'Wie vorhergesagt — gemessen bis 13 Uhr, verglichen mit der Prognose von 7 Uhr für dieselben Stunden')
  })

  it('ohne Satz (Grund statt Satz) und ohne die neuen Felder: keine Zeile, die übrigen Zeilen wie vorher', () => {
    const ohne = wetter({ lage_satz: lage({ satz: null, grund: 'ohne_pv_stunden' }), spanne_heute: null })
    const { unmount } = render(<SolarAussicht3Tage prognose3Tage={drei} wetter={ohne} heutePvKwh={15.0} />)
    expect(screen.queryByTestId('aussicht-lage-kurz')).not.toBeInTheDocument()
    oeffneHeute()
    expect(screen.queryByTestId('aussicht-lage-satz')).not.toBeInTheDocument()
    unmount()
    const alt = wetter({ lage_satz: undefined, spanne_heute: undefined })
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={alt} heutePvKwh={15.0} />)
    expect(screen.getByText('19,2')).toBeInTheDocument()            // nachgeführt, oben
    oeffneHeute()
    expect(screen.queryByTestId('aussicht-lage-satz')).not.toBeInTheDocument()
    expect(screen.queryByText(/Spanne/)).not.toBeInTheDocument()
    expect(screen.getByText(/Prognose 20,1 kWh/)).toBeInTheDocument() // Ursprung, im Tooltip
    expect(screen.getByText(/~4,2 verbl\./)).toBeInTheDocument()
  })

  it('Titel: « (NoxCast)» wie « (SFML)» und « (Solcast)»', () => {
    const { unmount } = render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter({ prognose_quelle: 'noxcast' })} heutePvKwh={15.0} />)
    expect(screen.getByRole('heading')).toHaveTextContent('Solar-Aussicht (NoxCast)')
    unmount()
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter({ prognose_quelle: 'sfml' })} heutePvKwh={15.0} />)
    expect(screen.getByRole('heading')).toHaveTextContent('Solar-Aussicht (SFML)')
  })
})
