/**
 * AussichtTagesverlauf (Stufe C4, O-2): die Reihe des Diagramms ist die Antwort, Feld für Feld umgelegt; eine leere
 * Stunde bleibt leer; Spanne nach «Weg 1»; der Tag der älteren Tagesart und die Regel F-21 stehen als Satz.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { screen } from '@testing-library/react'
import { AussichtTagesverlauf } from './AussichtTagesverlauf'
import { tagesverlaufDaten, tagesverlaufSpalten, sichtbarerBereich, jetztPosition } from './aussichtTagesverlaufDaten'
import { nichtGezaehltSatz } from './aussichtHeuteTexte'
import { heuteAntwort } from '../../test/heuteAntwort'
import { renderMitProvidern, stubMatchMedia } from '../../test/render'

const weg1 = (t: string) =>
  t.includes('vier von fünf der letzten 90 Tage') && !/vergleichbar|Wahrscheinlichkeit|liegt heute zwischen|mit 80/.test(t)

// Feste Uhr (Wächter «feste Uhr in Proben»): die Fälle tragen Kalendertage; nur `Date` wird gestellt.
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 11, 11, 13, 20))
})
afterEach(() => { vi.useRealTimers() })

describe('AussichtTagesverlauf — Datenreihe', () => {
  it('jeder Punkt ist ein Feld der Antwort (Ist, Erwartung, Morgen, Band, weitere Quelle)', () => {
    const a = heuteAntwort()
    const d = tagesverlaufDaten(a)
    expect(d).toHaveLength(24)
    for (const s of a.tagesverlauf) {
      const p = d[s.slot]
      expect([p.ist, p.erwartung, p.morgen, p.band_unten, p.band_oben])
        .toEqual([s.ist_kwh, s.erwartung_kwh, s.morgen_kwh, s.band_unten_kwh, s.band_oben_kwh])
      expect(p.band).toEqual(s.band_unten_kwh != null && s.band_oben_kwh != null ? [s.band_unten_kwh, s.band_oben_kwh] : null)
      expect(p.q_solcast).toBe(a.quellen_linien[0].stundenprofil[s.slot])
    }
    // Ist nur bis zur Messgrenze (Slot 13), Erwartung erst danach — so, wie die Route es trägt.
    expect(d[13].ist).not.toBeNull()
    expect(d[14].ist).toBeNull()
    expect(d[14].erwartung).not.toBeNull()
    expect(d[13].erwartung).toBeNull()
  })

  it('Feld fehlt: leere Stunde bleibt leer (keine 0), kein Band ohne beide Grenzen', () => {
    const a = heuteAntwort()
    a.tagesverlauf[11] = { ...a.tagesverlauf[11], ist_kwh: null, band_oben_kwh: null }
    const d = tagesverlaufDaten(a)
    expect(d[11].ist).toBeNull()
    expect(d[11].band).toBeNull()
    expect(d[11].band_unten).toBe(a.tagesverlauf[11].band_unten_kwh)
  })

  it('Achse und «Jetzt»: Ausschnitt um die Stunden mit Wert, Linie aus der Uhr der Antwort', () => {
    expect(sichtbarerBereich(tagesverlaufDaten(heuteAntwort()))).toEqual([7, 18])
    expect(sichtbarerBereich([])).toEqual([0, 24])
    // Abends nach dem letzten Wert reicht der Ausschnitt bis zur Uhr, die Linie «Jetzt» bleibt im Bild.
    expect(sichtbarerBereich(tagesverlaufDaten(heuteAntwort()), 20.5)).toEqual([7, 21])
    expect(sichtbarerBereich(tagesverlaufDaten(heuteAntwort()), 13.3)).toEqual([7, 18])
    expect(jetztPosition('2026-12-11T13:30')).toBe(13.5)
    expect(jetztPosition(null)).toBeNull()
  })

  it('Tabellen-Ablesung: dieselben Serien, keine Summenzeile', () => {
    const sp = tagesverlaufSpalten(heuteAntwort())
    expect(sp.map((s) => s.key)).toEqual(['ist', 'erwartung', 'morgen', 'band_unten', 'band_oben', 'q_solcast'])
    expect(sp.every((s) => s.summierbar === false)).toBe(true)
    expect(sp[2].label).toBe('Prognose am Morgen (7 Uhr)')
    const ohneBand = heuteAntwort({ tagesverlauf: heuteAntwort().tagesverlauf.map((s) => ({ ...s, band_unten_kwh: null, band_oben_kwh: null })) })
    expect(tagesverlaufSpalten(ohneBand).map((s) => s.key)).not.toContain('band_unten')
  })
})

describe('AussichtTagesverlauf — Sätze', () => {
  it('Spanne nach «Weg 1» unter dem Diagramm — mit Gegenprobe', () => {
    stubMatchMedia()
    renderMitProvidern(<AussichtTagesverlauf antwort={heuteAntwort()} />)
    const satz = screen.getByText(/^Spanne: so weit lag/).textContent ?? ''
    expect(weg1(satz)).toBe(true)
    expect(satz).toContain('keine Zusage für heute')
    expect(weg1(satz.replace('der letzten 90 Tage', 'vergleichbarer Tage'))).toBe(false)
  })

  it('ohne Band (fremde Quelle, unter 60 Tagen): kein Spannen-Satz', () => {
    stubMatchMedia()
    const a = heuteAntwort({ tagesverlauf: heuteAntwort().tagesverlauf.map((s) => ({ ...s, band_unten_kwh: null, band_oben_kwh: null })) }, { spanne_heute: null })
    renderMitProvidern(<AussichtTagesverlauf antwort={a} />)
    expect(screen.queryByText(/Spanne/)).not.toBeInTheDocument()
  })

  it('Tag der älteren Tagesart mit sonstigem Erzeuger: Satz aus dem Feld der Antwort', () => {
    stubMatchMedia()
    renderMitProvidern(<AussichtTagesverlauf antwort={heuteAntwort({ ohne_pv_stunden: true })} />)
    expect(screen.getByTestId('verlauf-ohne-pv-stunden')).toHaveTextContent('keine gemessenen PV-Stunden')
  })

  it('Regel F-21: ein Satz je Grund, er nennt die Regel und fordert zu nichts auf', () => {
    stubMatchMedia()
    renderMitProvidern(<AussichtTagesverlauf antwort={heuteAntwort({
      quellen_nicht_gezaehlt: [{ quelle: 'sfml', grund: 'nicht_gewaehlt' }, { quelle: 'noxcast', grund: 'nicht_gewaehlt' }],
    })} />)
    const s = screen.getByText(/kommen aus Home Assistant/).textContent ?? ''
    expect(s).toBe('SFML und NoxCast kommen aus Home Assistant und gehören zu keiner bestimmten Anlage. eedc zeigt jede davon nur an der Anlage, deren Prognosequelle sie ist.')
    expect(s).not.toMatch(/wähle|wechsle|stelle/i)
    expect(nichtGezaehltSatz('nicht_gewaehlt', ['solcast'])).toBe(
      'Solcast kommt aus Home Assistant und gehört zu keiner bestimmten Anlage. eedc zeigt sie nur an der Anlage, deren Prognosequelle sie ist.')
  })
})
