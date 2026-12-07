/**
 * Ableitungslogik Erfassungs-Zustände (Monatsabschluss-V4 §4) — deckt die
 * Vorrang-Hierarchie manuell > gemessen > geschätzt > leer ab (P3b) sowie
 * R1/R2-Prefill und den „weicht ab"-Sonderfall.
 */
import { describe, it, expect } from 'vitest'
import type { FeldStatus, Vorschlag } from '../api/monatsabschluss'
import { ermittleZustand, prefillWert, besterVorschlag, istGemesseneQuelle, rollupZustand, zaehleAmpel, vergleichsStellen, gleichWieVorschlag, behaltenEintrag, bestaetigungGilt, abgeleiteteMarke } from './erfassungZustand'

function feld(partial: Partial<FeldStatus>): FeldStatus {
  return {
    feld: 'einspeisung_kwh', label: 'Einspeisung', einheit: 'kWh',
    aktueller_wert: null, aktueller_text: null, quelle: null,
    vorschlaege: [], warnungen: [], strategie: null, sensor_id: null,
    typ: 'number', gruppe: 'zaehler', ...partial,
  }
}
/** N-843: das Backend kennzeichnet Messungen als Vorgabewert (`vorschlag_vorgabe.py`) — die Proben spiegeln das. */
const VORGABE_QUELLEN: ReadonlySet<string> = new Set(['ha_statistics', 'mqtt_inbound', 'local_connector', 'zaehlerstand', 'gespeichert'])
function vorschlag(wert: number, quelle: Vorschlag['quelle'], konfidenz: number): Vorschlag {
  return { wert, quelle, konfidenz, beschreibung: '', vorgabe: VORGABE_QUELLEN.has(quelle) }
}

describe('istGemesseneQuelle', () => {
  it('Sensor/Import/Connector + manuell = gemessen; Historie/Berechnung = nicht', () => {
    expect(istGemesseneQuelle('ha_statistics')).toBe(true)
    expect(istGemesseneQuelle('local_connector')).toBe(true)
    expect(istGemesseneQuelle('manuell')).toBe(true)
    expect(istGemesseneQuelle('manual')).toBe(true)
    expect(istGemesseneQuelle('vorjahr')).toBe(false)
    expect(istGemesseneQuelle('durchschnitt')).toBe(false)
    expect(istGemesseneQuelle(null)).toBe(false)
  })
})

describe('besterVorschlag = höchste Konfidenz', () => {
  it('wählt den Kandidaten mit der höchsten Konfidenz', () => {
    const best = besterVorschlag([vorschlag(100, 'vorjahr', 60), vorschlag(120, 'ha_statistics', 92)])
    expect(best?.wert).toBe(120)
  })
  it('leere Liste → null', () => {
    expect(besterVorschlag([])).toBeNull()
    expect(prefillWert(feld({}))).toBeNull()
  })
})

describe('N-843 — ein nicht gemessener Vorschlag kommt nicht ins Feld', () => {
  const nurGeschaetzt = feld({ vorschlaege: [vorschlag(180.7, 'vormonat', 80), vorschlag(170, 'vorjahr', 70)] })
  it('nur geschätzte Vorschläge: kein Prefill, das leere Pflichtfeld bleibt offen', () => {
    expect(prefillWert(nurGeschaetzt)).toBeNull()
    expect(ermittleZustand('', nurGeschaetzt).zustand).toBe('fehlt')
    // optional: ein leeres Feld ohne Erwartung zählt weiter nicht (Ampel unverändert)
    expect(ermittleZustand('', { ...nurGeschaetzt, gruppe: null }).zustand).toBe('optional')
  })
  it('ein Vorgabewert füllt das Feld, auch hinter einem höher eingestuften Schätzwert', () => {
    const f = feld({ vorschlaege: [vorschlag(180.7, 'vormonat', 80), { ...vorschlag(30, 'berechnung', 60), vorgabe: true }] })
    expect(prefillWert(f)).toBe(30)
    expect(ermittleZustand('30', f)).toEqual({ zustand: 'gemessen', quelle: 'berechnung' })
  })
  it('ausgewählt: der Wert trägt das Etikett SEINER Quelle (auch hinter dem besten)', () => {
    expect(ermittleZustand('170', nurGeschaetzt)).toEqual({ zustand: 'geschaetzt', quelle: 'vorjahr' })
    expect(ermittleZustand('180.7', nurGeschaetzt, true)).toEqual({ zustand: 'geprueft', quelle: 'vormonat' })
  })
  it('Gegenprobe: ohne das Kennzeichen wäre der Messwert kein Prefill (das Backend entscheidet, nicht die Quelle)', () => {
    const ohne = feld({ vorschlaege: [{ ...vorschlag(120, 'ha_statistics', 92), vorgabe: false }] })
    expect(prefillWert(ohne)).toBeNull()
  })
})

describe('Toleranz nach Vorschlags-Genauigkeit (PN 90128)', () => {
  it('vergleichsStellen: geklammert auf 1..3', () => {
    expect(vergleichsStellen(2.3)).toBe(1)
    expect(vergleichsStellen(2.33)).toBe(2)
    expect(vergleichsStellen(1.2345)).toBe(3)   // 4-stelliger Sensor wird gedeckelt
    expect(vergleichsStellen(2)).toBe(1)        // glatter Wert ≠ ganzzahlig genau
  })

  it('gleichWieVorschlag: Rundung tolerant, echte Abweichung nicht', () => {
    expect(gleichWieVorschlag(2.33, 2.3)).toBe(true)      // 1-stelliger Sensor
    expect(gleichWieVorschlag(454.74, 453.7)).toBe(false) // 1,04 kWh = echte Abweichung
    expect(gleichWieVorschlag(2.33, 2.34)).toBe(false)    // 2-stelliger Sensor: streng
    expect(gleichWieVorschlag(1.23456, 1.23454)).toBe(true) // beide auf 3 Stellen gleich
    expect(gleichWieVorschlag(2.33, 2)).toBe(false)       // glatter Sensor: 1 Stelle, nicht 0
  })
})

describe('ermittleZustand', () => {
  it('leeres Feld ohne Vorschlag → fehlt', () => {
    expect(ermittleZustand('', feld({})).zustand).toBe('fehlt')
  })

  it('gespeicherter Wert (form == gespeichert) → gemessen mit dessen Quelle', () => {
    const r = ermittleZustand('1318.13', feld({ aktueller_wert: 1318.13, quelle: 'portal_import' }))
    expect(r.zustand).toBe('gemessen')
    expect(r.quelle).toBe('portal_import')
  })

  it('manuell gespeicherter Wert → geprüft (von Hand = bewusste Bestätigung)', () => {
    const r = ermittleZustand('9.43', feld({ aktueller_wert: 9.43, quelle: 'manuell' }))
    expect(r.zustand).toBe('geprueft')
    expect(r.quelle).toBe('manuell')
  })

  it('R1 frisch: Prefill == gemessener Vorschlag → gemessen', () => {
    const r = ermittleZustand('120', feld({ vorschlaege: [vorschlag(120, 'ha_statistics', 92)] }))
    expect(r.zustand).toBe('gemessen')
    expect(r.quelle).toBe('ha_statistics')
  })

  it('R1 frisch: Prefill == geschätzter Vorschlag → geschaetzt', () => {
    const r = ermittleZustand('95', feld({ vorschlaege: [vorschlag(95, 'vorjahr', 60)] }))
    expect(r.zustand).toBe('geschaetzt')
    expect(r.quelle).toBe('vorjahr')
  })

  it('vom Nutzer eingetippt (≠ gespeichert, ≠ Vorschlag) → geprüft', () => {
    const r = ermittleZustand('500', feld({ aktueller_wert: 1318.13, quelle: 'portal_import', vorschlaege: [vorschlag(1318.13, 'portal_import', 90)] }))
    expect(r.zustand).toBe('geprueft')
    expect(r.quelle).toBe('manuell')
  })

  it('bestätigte Schätzung (✓ passt) → geprüft', () => {
    const f = feld({ vorschlaege: [vorschlag(95, 'vorjahr', 60)] })
    expect(ermittleZustand('95', f, false).zustand).toBe('geschaetzt')
    expect(ermittleZustand('95', f, true).zustand).toBe('geprueft')
  })

  it('leeres Feld: erwartet (Zähler/Sensor) → offen, sonst → optional', () => {
    expect(ermittleZustand('', feld({ gruppe: 'zaehler' })).zustand).toBe('fehlt')
    expect(ermittleZustand('', feld({ gruppe: null, sensor_id: 'sensor.x' })).zustand).toBe('fehlt')
    expect(ermittleZustand('', feld({ gruppe: null, sensor_id: null, vorschlaege: [] })).zustand).toBe('optional')
  })

  it('weicht ab: gespeicherter Wert + abweichender gemessener Vorschlag, form noch == gespeichert', () => {
    const r = ermittleZustand('9.43', feld({
      aktueller_wert: 9.43, quelle: 'manuell',
      vorschlaege: [vorschlag(9.80, 'ha_statistics', 92)],
    }))
    expect(r.zustand).toBe('weicht_ab')
    expect(r.weichtAb).toEqual({ sensorWert: 9.80, gespeichert: 9.43 })
  })

  it('kein „weicht ab" bei reiner Rundung: 1-stelliger Sensor ↔ 2-stellig gespeichert (PN 90128)', () => {
    // Rainers Screenshot Nov 2025: Einspeisung Sensor 2,3 ↔ gespeichert 2,33.
    const r = ermittleZustand('2.33', feld({
      aktueller_wert: 2.33, quelle: 'ha_import',
      vorschlaege: [vorschlag(2.3, 'ha_statistics', 92)],
    }))
    expect(r.zustand).toBe('gemessen')
    expect(r.weichtAb).toBeUndefined()
  })

  it('„weicht ab" bleibt bei echter Abweichung (Netzbezug 453,7 ↔ 454,74)', () => {
    const r = ermittleZustand('454.74', feld({
      aktueller_wert: 454.74, quelle: 'ha_import',
      vorschlaege: [vorschlag(453.7, 'ha_statistics', 92)],
    }))
    expect(r.zustand).toBe('weicht_ab')
    expect(r.weichtAb).toEqual({ sensorWert: 453.7, gespeichert: 454.74 })
  })

  it('4-stelliger Sensor wird auf 3 Nachkommastellen gedeckelt', () => {
    const r = ermittleZustand('0.3457', feld({
      aktueller_wert: 0.3457, quelle: 'ha_import',
      vorschlaege: [vorschlag(0.34566, 'ha_statistics', 92)],
    }))
    expect(r.zustand).toBe('gemessen')  // beide auf 3 Stellen = 0,346
  })

  it('kein „weicht ab", wenn der abweichende Vorschlag nur geschätzt ist', () => {
    const r = ermittleZustand('9.43', feld({
      aktueller_wert: 9.43, quelle: 'manuell',
      vorschlaege: [vorschlag(11.0, 'vorjahr', 60)],
    }))
    expect(r.zustand).toBe('geprueft') // gespeicherter manueller Wert bleibt (geprüft)
  })

  it('bewusst behalten (in dieser Sitzung) → geprüft, Abweichung bleibt sichtbar', () => {
    const f = feld({
      aktueller_wert: 454.74, quelle: 'ha_import',
      vorschlaege: [vorschlag(453.7, 'ha_statistics', 92)],
    })
    const r = ermittleZustand('454.74', f, true)
    expect(r.zustand).toBe('geprueft')
    expect(r.weichtAb).toEqual({ sensorWert: 453.7, gespeichert: 454.74 })
  })

  it('gespeicherte Bestätigung überlebt das Neuladen → geprüft ohne Sitzungs-Flag', () => {
    const f = feld({
      aktueller_wert: 454.74, quelle: 'ha_import',
      vorschlaege: [vorschlag(453.7, 'ha_statistics', 92)],
      geprueft_gegen: { sensor: 453.7, wert: 454.74 },
    })
    const r = ermittleZustand('454.74', f, false)
    expect(r.zustand).toBe('geprueft')
    expect(r.weichtAb).toEqual({ sensorWert: 453.7, gespeichert: 454.74 })
  })

  it('meldet der Sensor etwas Neues, ist die Bestätigung gegenstandslos → wieder weicht ab', () => {
    const f = feld({
      aktueller_wert: 454.74, quelle: 'ha_import',
      vorschlaege: [vorschlag(450.1, 'ha_statistics', 92)],   // Sensor hat sich geändert
      geprueft_gegen: { sensor: 453.7, wert: 454.74 },
    })
    expect(ermittleZustand('454.74', f, false).zustand).toBe('weicht_ab')
  })

  it('wurde der gespeicherte Wert geändert, gilt die Bestätigung nicht mehr', () => {
    const f = feld({
      aktueller_wert: 460.0, quelle: 'ha_import',            // Wert wurde gepflegt
      vorschlaege: [vorschlag(453.7, 'ha_statistics', 92)],
      geprueft_gegen: { sensor: 453.7, wert: 454.74 },
    })
    expect(ermittleZustand('460.0', f, false).zustand).toBe('weicht_ab')
  })

  it('behaltenEintrag: nur bei geprüft MIT Abweichung, sonst null', () => {
    const mitAbweichung = feld({
      aktueller_wert: 454.74, quelle: 'ha_import',
      vorschlaege: [vorschlag(453.7, 'ha_statistics', 92)],
    })
    expect(behaltenEintrag(ermittleZustand('454.74', mitAbweichung, true)))
      .toEqual({ sensor: 453.7, wert: 454.74 })
    // offene Abweichung (nicht bestätigt) wird NICHT gespeichert
    expect(behaltenEintrag(ermittleZustand('454.74', mitAbweichung, false))).toBeNull()
    // bestätigte Schätzung ist keine behaltene Abweichung
    const schaetzung = feld({ vorschlaege: [vorschlag(95, 'vorjahr', 60)] })
    expect(behaltenEintrag(ermittleZustand('95', schaetzung, true))).toBeNull()
  })

  it('bestaetigungGilt prüft beide Seiten mit der Vorschlags-Toleranz', () => {
    const gg = { sensor: 453.7, wert: 454.74 }
    expect(bestaetigungGilt(gg, 453.7, 454.74)).toBe(true)
    // Sensorseite mit der Genauigkeit des AKTUELLEN Vorschlags (1 Stelle → 0,05)
    expect(bestaetigungGilt({ sensor: 453.74, wert: 454.74 }, 453.7, 454.74)).toBe(true)
    expect(bestaetigungGilt(gg, 450.1, 454.74)).toBe(false)   // Sensor meldet Neues
    expect(bestaetigungGilt(gg, 453.7, 460.0)).toBe(false)    // Wert wurde geändert
    expect(bestaetigungGilt(null, 453.7, 454.74)).toBe(false)
  })

  it('weicht ab entfällt, sobald der Nutzer den Sensorwert übernommen hat (form == Sensor)', () => {
    const r = ermittleZustand('9.80', feld({
      aktueller_wert: 9.43, quelle: 'manuell',
      vorschlaege: [vorschlag(9.80, 'ha_statistics', 92)],
    }))
    expect(r.zustand).toBe('gemessen')
    expect(r.quelle).toBe('ha_statistics')
  })
})

describe('rollupZustand (§6.7 schlechtester Zustand)', () => {
  it('leere Gruppe → gemessen (grün, klappt zu)', () => {
    expect(rollupZustand([])).toBe('gemessen')
  })
  it('alle gemessen → gemessen', () => {
    expect(rollupZustand(['gemessen', 'gemessen'])).toBe('gemessen')
  })
  it('ein offener Wert schlägt alles', () => {
    expect(rollupZustand(['gemessen', 'geschaetzt', 'weicht_ab', 'fehlt'])).toBe('fehlt')
  })
  it('weicht_ab schlägt geschätzt/gemessen', () => {
    expect(rollupZustand(['gemessen', 'geschaetzt', 'weicht_ab'])).toBe('weicht_ab')
  })
  it('geschätzt schlägt gemessen', () => {
    expect(rollupZustand(['gemessen', 'geschaetzt'])).toBe('geschaetzt')
  })
  it('optional wird ignoriert; nur optional/leer → gemessen (grün, klappt zu)', () => {
    expect(rollupZustand(['gemessen', 'optional'])).toBe('gemessen')
    expect(rollupZustand(['optional', 'optional'])).toBe('gemessen')
    expect(rollupZustand(['geprueft', 'optional'])).toBe('geprueft')
  })
})

describe('zaehleAmpel (§6.2)', () => {
  it('fertig = gemessen+geprüft, prüfen = geschätzt+weicht_ab, offen = fehlt, optional zählt nicht', () => {
    const z = zaehleAmpel(['gemessen', 'geprueft', 'geschaetzt', 'weicht_ab', 'fehlt', 'optional'])
    expect(z).toEqual({ fertig: 2, pruefen: 2, offen: 1 })
  })
})

describe('abgeleiteteMarke (#352) — ein gerechneter Wert behauptet keine Messung', () => {
  const zerlegt = (wert: number): Vorschlag => ({
    wert, quelle: 'local_connector', konfidenz: 85,
    beschreibung: 'Vom Wechselrichter — Gesamtwert, anteilig nach kWp verteilt',
    abgeleitet: 'kwp_anteil',
  })
  const gemessen = (wert: number): Vorschlag => ({
    wert, quelle: 'local_connector', konfidenz: 90,
    beschreibung: 'Vom Wechselrichter (Zählerstand-Differenz)',
  })

  it('meldet die Marke, wenn genau der zerlegte Vorschlag im Feld steht', () => {
    expect(abgeleiteteMarke(600, [zerlegt(600)])).toBe('kwp_anteil')
  })

  it('schweigt bei einem eigenen Wert daneben', () => {
    expect(abgeleiteteMarke(742, [zerlegt(600)])).toBeUndefined()
  })

  it('schweigt, wenn der übernommene Vorschlag eine Messung ist', () => {
    expect(abgeleiteteMarke(600, [gemessen(600), zerlegt(410)])).toBeUndefined()
  })

  it('gilt mit der Genauigkeit des Vorschlags (PN 90128)', () => {
    // Der Vorschlag ist auf eine Stelle gerundet — 2,33 im Feld ist derselbe Wert.
    expect(abgeleiteteMarke(2.33, [zerlegt(2.3)])).toBe('kwp_anteil')
  })

  it('schweigt, wenn ein gleich hoher Vorschlag OHNE Marke danebensteht', () => {
    // Mehrdeutig: HA-Statistik und der zerlegte Connector-Wert fallen auf
    // dieselbe Zahl. Dann lieber keine Marke als eine falsche.
    expect(abgeleiteteMarke(600, [gemessen(600), zerlegt(600)])).toBeUndefined()
    expect(abgeleiteteMarke(600, [zerlegt(600), gemessen(600)])).toBeUndefined()
  })

  it('ohne Vorschläge und bei NaN passiert nichts', () => {
    expect(abgeleiteteMarke(600, undefined)).toBeUndefined()
    expect(abgeleiteteMarke(NaN, [zerlegt(600)])).toBeUndefined()
  })
})
