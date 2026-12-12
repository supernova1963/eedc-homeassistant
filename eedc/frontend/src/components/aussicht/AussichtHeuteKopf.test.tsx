/**
 * AussichtHeuteKopf (Stufe C4, O-1): jede Zahl ist ein Feld der Antwort, ein fehlendes Feld lässt die Unterzeile bzw.
 * den Satz entfallen, die Spanne trägt die Beschriftung «Weg 1» (Gernot 11.12.2026).
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import { AussichtHeuteKopf } from './AussichtHeuteKopf'
import { LUECKE_ERKLAERUNG, amMorgenErklaerung, amMorgenSatz, spanneErklaerung, spanneFuss } from './aussichtHeuteTexte'
import { heuteAntwort } from '../../test/heuteAntwort'

/** «Weg 1»: der Text nennt die letzten 90 Tage und verspricht nichts für den Tag. */
const weg1 = (t: string) =>
  t.includes('vier von fünf der letzten 90 Tage') && !/vergleichbar|Wahrscheinlichkeit|liegt heute zwischen|mit 80/.test(t)

describe('AussichtHeuteKopf', () => {
  // Feste Uhr (Wächter N7): die Fälle tragen Zeitpunkte vom 05.12.2026; die Uhr steht auf dem Stand der Probe-Antwort.
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 5, 13, 20), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('vier Zahlen, Unterzeilen und Lage-Satz — jede Zahl aus einem Feld der Antwort', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort()} />)
    // Erwartet heute ← erwartet_heute_kwh; darunter die Spanne heute; die Zeile «am Morgen» ← morgen_stand_kwh/-stunde.
    expect(screen.getByText('18,4')).toBeInTheDocument()
    expect(screen.getByText('Spanne 12,1–22,6 kWh')).toBeInTheDocument()
    expect(screen.getByTestId('heute-am-morgen')).toHaveTextContent('Am Morgen (7 Uhr) sah die Prognose für heute 17,9 kWh.')
    // Bis jetzt ← bis_jetzt_gemessen_kwh; darunter das Soll des Lage-Satzes.
    expect(screen.getByText('9,3')).toBeInTheDocument()
    expect(screen.getByText('die Prognose sah dafür 7,6 kWh')).toBeInTheDocument()
    // Rest heute ← rest_heute_kwh (nicht Erwartet − Bis jetzt = 9,1).
    expect(screen.getByText('8,6')).toBeInTheDocument()
    expect(screen.queryByText('9,1')).not.toBeInTheDocument()
    // Morgen ← morgen_kwh mit Spanne morgen.
    expect(screen.getByText('14,2')).toBeInTheDocument()
    expect(screen.getByText('Spanne 8,8–17,3 kWh')).toBeInTheDocument()
    // Die ursprüngliche Tagesprognose (19,7) gehört zu Cockpit → Live, nicht in den Kopf.
    expect(screen.queryByText('19,7')).not.toBeInTheDocument()
    // Lage-Satz aus dem Feld, mit dem Morgen-Stand am Satz.
    const satz = screen.getByTestId('heute-lage-satz')
    expect(satz).toHaveTextContent('Heller als vorhergesagt — gemessen bis 13 Uhr, verglichen mit der Prognose von 7 Uhr für dieselben Stunden')
    expect(screen.getByText(/^Quelle: eedc/)).toBeInTheDocument()
  })

  it('Beschriftung der Spanne nach «Weg 1» — mit Gegenprobe', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort()} />)
    const fuss = screen.getByText(/^Quelle: eedc/).textContent ?? ''
    expect(weg1(fuss)).toBe(true)
    expect(fuss).toContain('keine Zusage für heute oder morgen')
    const k = heuteAntwort().kopf!
    const tooltipHeute = spanneErklaerung(k.spanne_heute!, k.spanne_bezug, 'heute')
    expect(weg1(tooltipHeute)).toBe(true)
    expect(tooltipHeute).toContain('Gezählt sind 90 Tage')
    expect(spanneErklaerung(k.spanne_morgen!, k.spanne_bezug, 'morgen')).toContain('Gezählt sind 64 Tage')
    // Gegenprobe: der alte Entwurf («vergleichbare Tage») fällt durch die Prüfung.
    expect(weg1('Spanne: so weit lag der Ertrag an vier von fünf vergleichbaren Tagen um die Prognose.')).toBe(false)
    expect(weg1('Spanne: der Ertrag liegt heute zwischen 12 und 22 kWh — vier von fünf der letzten 90 Tage, vergleichbar.')).toBe(false)
  })

  it('fremde Spanne: nur «liefert die Quelle», keine Trefferquote', () => {
    const fremd = { quelle: 'solcast', unten_kwh: 10.2, oben_kwh: 20.4 }
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, {
      quelle: 'solcast', morgen_quelle: 'solcast', spanne_bezug: 'von der Quelle',
      spanne_heute: fremd, spanne_morgen: null,
    })} />)
    const fuss = screen.getByText(/^Quelle: Solcast/).textContent ?? ''
    expect(fuss).toContain('Spanne: liefert die Quelle (Solcast).')
    expect(fuss).not.toContain('vier von fünf')
    expect(spanneFuss('noxcast', 'von der Quelle')).toBe('Spanne: liefert die Quelle (NoxCast).')
    expect(screen.getByText('Spanne 10,2–20,4 kWh')).toBeInTheDocument()
  })

  it('Feld fehlt: kein Morgen-Stand, keine Spanne, keine Messgrenze — Unterzeilen und Satz entfallen, nichts ersetzt', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, {
      morgen_stand_kwh: null, morgen_stand_stunde: null, spanne_heute: null, spanne_morgen: null,
      bis_jetzt_gemessen_kwh: null, messgrenze_slot: null, bis_jetzt_kwh: 0,
      lage_satz: { quelle: 'eedc', satz: null, grund: 'keine_messgrenze', ist_kwh: null, soll_kwh: null, bis_slot: null, morgen_stand_kwh: null, morgen_stand_stunde: null },
    })} />)
    // «Bis jetzt» zeigt «—», nicht die 0,0 des alten Felds.
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.queryByText('0,0')).not.toBeInTheDocument()
    expect(screen.queryByTestId('heute-am-morgen')).not.toBeInTheDocument()
    expect(screen.queryByText(/am Morgen/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Spanne/)).not.toBeInTheDocument()
    expect(screen.queryByText(/die Prognose sah dafür/)).not.toBeInTheDocument()
    expect(screen.queryByTestId('heute-lage-satz')).not.toBeInTheDocument()
    // Die übrigen Zahlen stehen weiter.
    expect(screen.getByText('18,4')).toBeInTheDocument()
    expect(screen.getByText('8,6')).toBeInTheDocument()
    // Ohne Messgrenze kein Satz zur Stunde; «Rest heute» trägt weiter die Uhr aus `stand`.
    expect(screen.queryByTestId('heute-zeitgrenzen')).not.toBeInTheDocument()
    expect(screen.queryByText(/gemessen bis/)).not.toBeInTheDocument()
    expect(screen.getByText('ab jetzt (13:20 Uhr)')).toBeInTheDocument()
  })

  it('die drei Zahlen gehen nicht auf (20,1 ≠ 15,0 + 4,2): Messgrenze und Uhr aus den Feldern, die Tooltips erklären die Lücke', () => {
    // Die Zahlen des Beispiels (Produktiv-Kopie, Uhr 05.12.2026 13:20, Bericht der Sitzung 2).
    render(<AussichtHeuteKopf antwort={heuteAntwort({ stand: '2026-12-05T13:20' }, {
      erwartet_heute_kwh: 20.1, bis_jetzt_gemessen_kwh: 15.0, bis_jetzt_kwh: 15.0, messgrenze_slot: 13, rest_heute_kwh: 4.2,
      lage_satz: { quelle: 'eedc', satz: 'wie_vorhergesagt', grund: null, ist_kwh: 15.0, soll_kwh: 12.7, bis_slot: 13, morgen_stand_kwh: 20.1, morgen_stand_stunde: 7 },
    })} />)
    expect(screen.getByText('20,1')).toBeInTheDocument()
    expect(screen.getByText('15,0')).toBeInTheDocument()
    expect(screen.getByText('4,2')).toBeInTheDocument()
    // «Bis jetzt»: die Stunde der Messgrenze (`messgrenze_slot`), sichtbar in einer eigenen Zeile; das Soll bleibt Unterzeile.
    expect(screen.getByTestId('heute-zeitgrenzen')).toHaveTextContent(
      '«Bis jetzt» ist gemessen bis 13 Uhr. «Rest heute» zählt ab jetzt (13:20 Uhr). Was die Prognose für die Zeit'
      + ' dazwischen erwartet, steckt nur in «Erwartet heute».')
    expect(screen.getByText('die Prognose sah dafür 12,7 kWh')).toBeInTheDocument()
    // «Rest heute»: «ab jetzt» mit der Uhr aus `stand`.
    expect(screen.getByText('ab jetzt (13:20 Uhr)')).toBeInTheDocument()
    // Die Lücke von 0,9 kWh bildet die Seite nicht (der Client rechnet nichts).
    expect(screen.queryByText(/0,9/)).not.toBeInTheDocument()
    // Die Tooltips der drei Zahlen tragen den Satz zur Lücke.
    for (const z of ['20,1', '15,0', '4,2']) {
      fireEvent.mouseEnter(screen.getByText(z))
      expect(screen.getAllByText(new RegExp(LUECKE_ERKLAERUNG.slice(0, 40))).length).toBeGreaterThan(0)
      fireEvent.mouseLeave(screen.getByText(z))
    }
    expect(LUECKE_ERKLAERUNG).toContain('steckt in «Erwartet heute», aber weder in «Bis jetzt» noch in «Rest heute»')
    // Die Messgrenze kommt aus dem Feld: Slot 11 ⇒ «bis 11 Uhr» (keine Ableitung aus der Uhr).
    cleanup()
    render(<AussichtHeuteKopf antwort={heuteAntwort({ stand: '2026-12-05T13:20' }, { messgrenze_slot: 11 })} />)
    expect(screen.getByTestId('heute-zeitgrenzen')).toHaveTextContent('«Bis jetzt» ist gemessen bis 11 Uhr.')
  })

  it('Satz «soll zu klein»: kein Lage-Satz, das Soll steht als Unterzeile', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, {
      lage_satz: { quelle: 'eedc', satz: null, grund: 'soll_zu_klein', ist_kwh: 0.4, soll_kwh: 0.6, bis_slot: 9, morgen_stand_kwh: 17.9, morgen_stand_stunde: 7 },
    })} />)
    expect(screen.queryByTestId('heute-lage-satz')).not.toBeInTheDocument()
    expect(screen.getByText('die Prognose sah dafür 0,6 kWh')).toBeInTheDocument()
  })

  it('Tag der älteren Tagesart mit sonstigem Erzeuger: Satz aus dem Feld, kein Lage-Satz', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({ ohne_pv_stunden: true }, {
      lage_satz: { quelle: 'eedc', satz: 'trueber', grund: null, ist_kwh: 3, soll_kwh: 7, bis_slot: 13, morgen_stand_kwh: 17.9, morgen_stand_stunde: 7 },
    })} />)
    expect(screen.getByTestId('heute-ohne-pv-stunden')).toHaveTextContent('sonstiger Erzeuger')
    expect(screen.queryByTestId('heute-lage-satz')).not.toBeInTheDocument()
    expect(screen.queryByText(/Trüber/)).not.toBeInTheDocument()
  })

  it('Kachel «Morgen» zeigt das Wetter-Symbol aus morgen_wetter_symbol, ohne Symbol ein neutrales Bild', () => {
    const { container } = render(<AussichtHeuteKopf antwort={heuteAntwort()} />)
    expect(screen.getByTestId('tages-wetter').getAttribute('data-symbol')).toBe('partly_cloudy')
    expect(container.querySelectorAll('svg.lucide-calendar-days')).toHaveLength(0)
    cleanup()
    const ohne = render(<AussichtHeuteKopf antwort={heuteAntwort({}, { morgen_wetter_symbol: null })} />)
    expect(screen.queryByTestId('tages-wetter')).not.toBeInTheDocument()
    expect(ohne.container.querySelectorAll('svg.lucide-calendar-days')).toHaveLength(1)
    expect(ohne.container.querySelectorAll('svg.lucide-cloud-sun')).toHaveLength(0)
  })

  it('«Erwartet heute» trägt kein Wetter-Bild (N2): Zielscheibe statt Sonne', () => {
    const { container } = render(<AussichtHeuteKopf antwort={heuteAntwort({}, { morgen_wetter_symbol: null })} />)
    expect(container.querySelectorAll('svg.lucide-sun')).toHaveLength(0)
    expect(container.querySelectorAll('svg.lucide-target')).toHaveLength(1)
  })

  it('Morgen aus eedc, wo die Quelle der Seite nicht so weit reicht: Marke «eedc», keine fremde Spanne daran', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, {
      quelle: 'solcast', morgen_quelle: 'eedc', spanne_bezug: 'von der Quelle',
      spanne_morgen: { quelle: 'solcast', unten_kwh: 5, oben_kwh: 9 },
    })} />)
    expect(screen.getByText('Morgen (eedc)')).toBeInTheDocument()
    expect(screen.queryByText('Spanne 5,0–9,0 kWh')).not.toBeInTheDocument()
  })

  it('NoxCast: «am Morgen» sagt, dass es NoxCasts «Erwartung heute» ist — nicht die «Prognose heute» von Cockpit → Live', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, { quelle: 'noxcast', morgen_quelle: 'noxcast', spanne_heute: null, spanne_morgen: null })} />)
    expect(screen.getByTestId('heute-am-morgen')).toHaveTextContent('Am Morgen (7 Uhr) meldete NoxCast als «Erwartung heute» 17,9 kWh.')
    // Gegenprobe: bei eedc heißt derselbe Stand «Prognose», nicht «Erwartung heute».
    expect(amMorgenSatz('eedc', 17.9, 7)).not.toContain('Erwartung heute')
    expect(amMorgenSatz('eedc', 17.9, null)).toBe('Am Morgen sah die Prognose für heute 17,9 kWh.')
    expect(screen.getByText(/^Quelle: NoxCast/)).toBeInTheDocument()
    const t = amMorgenErklaerung('noxcast', 7)
    expect(t).toContain('«Erwartung heute»')
    expect(t).toContain('«Prognose heute» in Cockpit → Live ist ein anderer Wert')
    expect(amMorgenErklaerung('eedc', 7)).toBe('Am Morgen: die Prognose von heute früh um 7 Uhr, unverändert.')
  })

  it('Rückfall-Hinweis der Quelle steht, wie die Antwort ihn trägt', () => {
    render(<AussichtHeuteKopf antwort={heuteAntwort({}, { quelle_hinweis: 'Solcast nicht erreichbar — eedc-Prognose' })} />)
    expect(screen.getByText('Solcast nicht erreichbar — eedc-Prognose')).toBeInTheDocument()
  })
})
