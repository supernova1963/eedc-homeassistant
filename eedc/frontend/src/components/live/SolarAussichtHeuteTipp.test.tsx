/**
 * Live-Kachel «Solar-Aussicht», Zeile «Heute» entschlackt (Gernot 11.12.2026: «das zugetextete Feld … über Tooltipps»).
 *
 * Zusagen: sichtbar stehen nur die Zahl mit VM/NM und das Lage-Wort · jede Angabe, die vorher unter der Zahl stand, steht
 * Wort für Wort und Zahl für Zahl im einen Tooltip an «Heute ⓘ», mit ihrer bisherigen Erklärung · ohne Lage-Satz keine
 * Kurzzeile und keine Lage-Angabe im Tooltip · ohne Spanne keine Spannen-Angabe · eine fremde Spanne «liefert die Quelle»
 * (Gegenprobe «vergleichbar» bleibt) · der Tooltip öffnet auf Antippen: die am Telefon gemessene Folge `pointerenter`
 * (Finger) → `mouseenter` → `click` lässt ihn offen · «Morgen» bleibt unverändert.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, within } from '@testing-library/react'
import SolarAussicht3Tage from './SolarAussicht3Tage'
import type { LiveWetterResponse } from '../../api/liveDashboard'
import type { SolarPrognoseTag } from '../../api/wetter'
import type { LageSatz, SpanneTag } from '../../api/aussichten'

// Feste Uhr (Wächter N7): vor Sonnenuntergang, damit der Rest steht.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-05T13:20:00')) })
afterEach(() => { vi.useRealTimers() })

const tag = (datum: string, kwh: number): SolarPrognoseTag =>
  ({ datum, pv_ertrag_kwh: kwh, eedc_kwh: kwh, eedc_morgens_kwh: 10.4, eedc_nachmittags_kwh: 6.7 } as unknown as SolarPrognoseTag)
const drei = [tag('2026-12-05', 17.1), tag('2026-12-06', 17.1), tag('2026-12-07', 17.1)]
const spanne = (over: Partial<SpanneTag> = {}): SpanneTag =>
  ({ quelle: 'eedc', unten_kwh: 10.1, oben_kwh: 23.6, tage: 90, stunden_unten_kwh: null, stunden_oben_kwh: null, ...over })
const lage = (over: Partial<LageSatz> = {}): LageSatz => ({
  quelle: 'eedc', satz: 'wie_vorhergesagt', grund: null, ist_kwh: 15.0, soll_kwh: 12.7, bis_slot: 13,
  morgen_stand_kwh: 20.1, morgen_stand_stunde: 7, ...over,
})
// Die Lage des Bildes der Sitzung 5 (Produktiv-Kopie, Uhr 5.12.2026 13:20): Route `GET /api/live/1/wetter`.
const wetter = (over: Record<string, unknown> = {}) => ({
  sunset: '16:30', verbrauchsprofil: [], prognose_quelle: 'eedc', pv_prognose_kwh: 17.1, pv_prognose_rest_kwh: 4.2,
  pv_prognose_heute_rollend_kwh: 20.1, pv_prognose_nachfuehr_prozent: 16, spanne_heute: spanne(), spanne_morgen: null,
  lage_satz: lage(), ...over,
} as unknown as LiveWetterResponse)

const zeileHeute = () => screen.getByText('Heute').closest('.grid') as HTMLElement
const oeffne = () => {
  fireEvent.click(screen.getByTestId('aussicht-heute-info'))
  return screen.getByTestId('aussicht-heute-tipp')
}

describe('Zeile «Heute»: sichtbar nur Zahl und Lage-Wort', () => {
  it('alle Felder: die fünf Angaben ziehen in den einen Tooltip, Wort für Wort', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter()} heutePvKwh={15.0} />)
    const zeile = zeileHeute()
    // sichtbar: Zahl, Lage-Wort, VM/NM — sonst nichts
    expect(within(zeile).getByText('20,1')).toBeInTheDocument()
    expect(within(zeile).getByTestId('aussicht-lage-kurz')).toHaveTextContent(/^Wie vorhergesagt$/)
    expect(zeile.textContent).toBe('Heute20,1kWhWie vorhergesagt10,4/6,7')
    expect(screen.queryByTestId('aussicht-heute-tipp')).not.toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/Prognose 17,1|verbl\.|Spanne|Rest nach|gemessen bis/)

    const tipp = oeffne()
    expect(screen.getAllByTestId('aussicht-heute-tipp')).toHaveLength(1)
    expect(screen.getByTestId('aussicht-prognose-heute')).toHaveTextContent(/^Prognose 17,1 kWh$/)
    expect(screen.getByTestId('aussicht-verbleibend')).toHaveTextContent(/^~4,2 verbl\. \(\+18 % ggü\. Prognose\)$/)
    expect(screen.getByTestId('aussicht-spanne-heute')).toHaveTextContent(/^Spanne 10,1–23,6 kWh$/)
    expect(screen.getByTestId('aussicht-nachfuehrung')).toHaveTextContent(/^Rest nach dem bisherigen Tag um 16 % angehoben$/)
    expect(screen.getByTestId('aussicht-lage-satz')).toHaveTextContent(
      /^Wie vorhergesagt — gemessen bis 13 Uhr, verglichen mit der Prognose von 7 Uhr für dieselben Stunden$/)
    // die bisherigen Erklärungen (vorher `title` bzw. Tooltip der Zeile) stehen dabei
    const text = tipp.textContent ?? ''
    for (const satz of [
      // C5 (Lesedurchgang Punkt 3): der eedc-Wert folgt jedem Wetterabruf — nicht «von heute Morgen, unverändert».
      'Die Tagesprognose von eedc, ohne das bisher Gemessene — sie folgt dem jeweils letzten Wetterbericht. Die große Zahl'
        + ' zeigt, worauf der Tag nach dem bisher Gemessenen hinausläuft.',
      'Noch ~4,2 kWh erwartet (Prognose der restlichen Stunden)',
      'Tag läuft auf ~20,1 kWh hinaus (bisher gemessen + Prognose der Stunden danach)',
      'Spanne: so weit lag der Ertrag an vier von fünf der letzten 90 Tage um die Prognose. Gezählt sind 90 Tage mit'
        + ' Prognose und gemessenem Ertrag. Sie beschreibt die vergangenen Tage und ist keine Zusage für heute.',
      'eedc vergleicht das bisher Gemessene mit der Prognose bis zur selben Stunde und führt den Rest des Tages nach —'
        + ' gedämpft, solange erst ein kleiner Teil des Tages vorbei ist.',
      'Der Satz vergleicht, was bis jetzt gemessen ist, mit dem, was die Prognose vom Morgen für dieselben Stunden'
        + ' vorhergesagt hat.',
    ]) expect(text).toContain(satz)
    const verboten = /vergleichbar|mit 80 %|liegt heute zwischen/i
    expect(text).not.toMatch(verboten)
    expect('Spanne: an vier von fünf vergleichbaren Tagen lag der Ertrag darin.').toMatch(verboten)  // Gegenprobe
  })

  it('ohne Lage-Satz: keine Kurzzeile, im Tooltip keine Lage — die übrigen Angaben bleiben', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter({ lage_satz: lage({ satz: null, grund: 'soll_zu_klein' }) })}
      heutePvKwh={15.0} />)
    expect(screen.queryByTestId('aussicht-lage-kurz')).not.toBeInTheDocument()
    expect(zeileHeute().textContent).toBe('Heute20,1kWh10,4/6,7')
    oeffne()
    expect(screen.queryByTestId('aussicht-lage-satz')).not.toBeInTheDocument()
    expect(screen.getByTestId('aussicht-prognose-heute')).toBeInTheDocument()
    expect(screen.getByTestId('aussicht-spanne-heute')).toBeInTheDocument()
  })

  it('ohne Spanne: keine Spannen-Angabe im Tooltip', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter({ spanne_heute: null })} heutePvKwh={15.0} />)
    const tipp = oeffne()
    expect(screen.queryByTestId('aussicht-spanne-heute')).not.toBeInTheDocument()
    expect(tipp.textContent).not.toMatch(/Spanne/)
    expect(screen.getByTestId('aussicht-lage-satz')).toBeInTheDocument()
  })

  it('fremde Spanne: «Die Spanne liefert die Quelle (Solcast).» — eedc beschreibt sie nicht', () => {
    const w = wetter({
      prognose_quelle: 'solcast', spanne_heute: spanne({ quelle: 'solcast', unten_kwh: 14.2, oben_kwh: 21.9, tage: null }),
      pv_prognose_nachfuehr_prozent: null,
    })
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={w} heutePvKwh={15.0} />)
    const tipp = oeffne()
    expect(screen.getByTestId('aussicht-spanne-heute')).toHaveTextContent(/^Spanne 14,2–21,9 kWh$/)
    expect(tipp.textContent).toContain('Die Spanne liefert die Quelle (Solcast).')
    expect(tipp.textContent).not.toMatch(/90 Tage|vier von fünf|vergleichbar/)
  })

  it('Antippen: die am Telefon gemessene Folge pointerenter (Finger) → mouseenter → click lässt den Tooltip offen; ein zweites Antippen schließt', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} wetter={wetter()} heutePvKwh={15.0} />)
    const ausloeser = screen.getByTestId('aussicht-heute-info')
    // jsdom kennt kein PointerEvent: die Zeigerart des Antippens steht als Eigenschaft am `pointerover` (React: onPointerEnter).
    const finger = new MouseEvent('pointerover', { bubbles: true })
    Object.defineProperty(finger, 'pointerType', { value: 'touch' })
    fireEvent(ausloeser.parentElement as HTMLElement, finger)
    fireEvent.mouseEnter(ausloeser.parentElement as HTMLElement)
    fireEvent.click(ausloeser)
    expect(screen.getByTestId('aussicht-heute-tipp')).toBeInTheDocument()
    fireEvent.click(ausloeser)
    expect(screen.queryByTestId('aussicht-heute-tipp')).not.toBeInTheDocument()
  })

  it('«Morgen» bleibt, wie es war: Spanne sichtbar unter der Zahl, kein Tooltip an «Morgen»', () => {
    render(<SolarAussicht3Tage prognose3Tage={drei} heutePvKwh={15.0}
      wetter={wetter({ spanne_morgen: spanne({ unten_kwh: 9.0, oben_kwh: 18.0 }) })} />)
    expect(screen.getByTestId('aussicht-spanne-morgen')).toHaveTextContent('Spanne 9,0–18,0 kWh')
    expect(screen.getAllByTestId('aussicht-heute-info')).toHaveLength(1)
  })
})
