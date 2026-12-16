/**
 * E-16 (Stufe 2b): Beschriftung der Kilometer je Fahrzeugart — `gefahrenLabel`, gelesen von der Kachel «Gefahren» im
 * E-Auto-Hub (`v4/komponentenAdapter.tsx`), der Schaubild-Kachel samt Tooltip (`emobKachelAnker.ts::fahrtKachel`) und der
 * Zeile der Karte «Heute» (`UeberblickKarteEmob.tsx`). Beim Plug-in-Hybrid zählen nur die elektrisch gefahrenen km.
 */
import { describe, it, expect } from 'vitest'
import { gefahrenLabel } from './investitionParameter'

describe('gefahrenLabel', () => {
  it.each([
    ['elektroauto', 'Gefahren', 'Gefahren heute'],
    ['plug_in_hybrid', 'Elektrisch gefahren', 'Elektrisch gefahren heute'],
    ['gastfahrzeug', 'Gefahren', 'Gefahren heute'],
    [undefined, 'Gefahren', 'Gefahren heute'],
    [null, 'Gefahren', 'Gefahren heute'],
    ['', 'Gefahren', 'Gefahren heute'],
  ] as const)('Fahrzeugart %s → «%s» / «%s»', (art, gesamt, heute) => {
    expect(gefahrenLabel(art, false)).toBe(gesamt)
    expect(gefahrenLabel(art, true)).toBe(heute)
  })

  it('der Wert wird wie der Parameter gelesen (Groß-/Kleinschreibung, Leerzeichen)', () => {
    expect(gefahrenLabel(' Plug_In_Hybrid ', true)).toBe('Elektrisch gefahren heute')
  })
})
