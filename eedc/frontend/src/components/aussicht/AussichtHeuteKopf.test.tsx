/**
 * AussichtHeuteKopf (Stufe C4, O-1): jede Zahl ist ein Feld der Antwort, ein fehlendes Feld lässt die Unterzeile bzw.
 * den Satz entfallen, die Spanne trägt die Beschriftung «Weg 1» (Gernot 11.12.2026).
 */
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AussichtHeuteKopf } from './AussichtHeuteKopf'
import { amMorgenErklaerung, amMorgenSatz, spanneErklaerung, spanneFuss } from './aussichtHeuteTexte'
import { heuteAntwort } from '../../test/heuteAntwort'

/** «Weg 1»: der Text nennt die letzten 90 Tage und verspricht nichts für den Tag. */
const weg1 = (t: string) =>
  t.includes('vier von fünf der letzten 90 Tage') && !/vergleichbar|Wahrscheinlichkeit|liegt heute zwischen|mit 80/.test(t)

describe('AussichtHeuteKopf', () => {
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
