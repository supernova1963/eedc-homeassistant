import { describe, expect, it } from 'vitest'
import { emobRestGastZeilen, EMOB_GAST_TITEL, EMOB_NICHT_ZUGEORDNET_TITEL } from './emobRestGast'

// E-17 / E-19 Satz 2 (Stufe 2b): die Zeilen «Nicht zugeordnet» und «Gastfahrzeuge» stehen nur mit Wert über 0.
describe('emobRestGastZeilen', () => {
  it('ohne Felder oder mit 0 keine Zeile', () => {
    expect(emobRestGastZeilen({})).toEqual([])
    expect(emobRestGastZeilen({ emob_nicht_zugeordnet_kwh: 0, emob_gast_kwh: 0 })).toEqual([])
    expect(emobRestGastZeilen({ emob_nicht_zugeordnet_kwh: null, emob_gast_kwh: null })).toEqual([])
  })

  it('beide Zeilen in fester Reihenfolge mit PV- und Netz-Teil', () => {
    const z = emobRestGastZeilen({
      emob_gast_kwh: 50, emob_gast_pv_kwh: 20, emob_gast_netz_kwh: 30,
      emob_nicht_zugeordnet_kwh: 63, emob_nicht_zugeordnet_pv_kwh: 40, emob_nicht_zugeordnet_netz_kwh: 23,
    })
    expect(z.map((r) => r.titel)).toEqual([EMOB_NICHT_ZUGEORDNET_TITEL, EMOB_GAST_TITEL])
    expect(z[0]).toMatchObject({ kwh: 63, pvKwh: 40, netzKwh: 23 })
    expect(z[1]).toMatchObject({ kwh: 50, pvKwh: 20, netzKwh: 30 })
  })

  it('der Rest heißt nie «Gast» (E-17)', () => {
    const [rest] = emobRestGastZeilen({ emob_nicht_zugeordnet_kwh: 5 })
    expect(rest.titel).toBe('Nicht zugeordnet')
    expect(rest.hinweis).not.toMatch(/Gast/)
    expect(rest.pvKwh).toBeNull()
  })
})
