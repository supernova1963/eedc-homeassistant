/**
 * **N-845 Schnitt 2** — Herkunft je Betriebsart unter dem Balken der Strom-Aufteilung.
 *
 * Seit «der Zähler ersetzt seine Betriebsart, die Ableitung bleibt» kann eine Aufteilung Kühlen aus dem Zähler und
 * Heizen/Warmwasser aus dem Betriebsmodus tragen. Regel (Entscheid Fachverantwortung F6, Gegenentwurf Punkt 9):
 * **eine gemischte Aufteilung heißt nie «gemessen»**; reine Lagen bleiben, wie sie waren. Erwartungen aus der Regel,
 * nicht aus dem Code; je Zusicherung die Gegenprobe im selben Test.
 */
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { herkunftZeilen } from './modusHerkunft'
import { WaermepumpeModusSplit, type ModusSplitDaten } from './WaermepumpeModusSplit'

describe('herkunftZeilen — die eine Stelle für das Etikett', () => {
  it('gemischt: «Gemessen: Kühlen» und «Aus dem Betriebsmodus: Heizen, Warmwasser · n Stunden erfasst»', () => {
    const zeilen = herkunftZeilen({ heizen: 'abgeleitet', warmwasser: 'abgeleitet', kuehlen: 'gemessen' }, true, 161)
    expect(zeilen).toEqual([
      { label: 'Gemessen', wert: 'Kühlen' },
      { label: 'Aus dem Betriebsmodus', wert: 'Heizen, Warmwasser · 161 Stunden erfasst' },
    ])
    // Gegenprobe: eine gemischte Zeile heißt nie «Herkunft: gemessen».
    expect(zeilen).not.toContainEqual({ label: 'Herkunft', wert: 'gemessen' })
  })

  it('gefaltet: zwei Monate gemessen + abgeleitet ⇒ «Teils gemessen, teils aus dem Betriebsmodus»', () => {
    const zeilen = herkunftZeilen({ heizen: 'beides', kuehlen: 'gemessen' }, true, 40)
    expect(zeilen).toEqual([
      { label: 'Gemessen', wert: 'Kühlen' },
      { label: 'Teils gemessen, teils aus dem Betriebsmodus', wert: 'Heizen · 40 Stunden erfasst' },
    ])
    expect(zeilen.map((z) => z.wert)).not.toContain('gemessen')
    // Eine einzige Betriebsart «beides» ist gemischt — nie «Herkunft: gemessen».
    expect(herkunftZeilen({ heizen: 'beides' }, true, 12)).toEqual([
      { label: 'Teils gemessen, teils aus dem Betriebsmodus', wert: 'Heizen · 12 Stunden erfasst' },
    ])
  })

  it('rein gemessen und rein abgeleitet bleiben wie bisher', () => {
    expect(herkunftZeilen({ heizen: 'gemessen', kuehlen: 'gemessen' }, true, 0))
      .toEqual([{ label: 'Herkunft', wert: 'gemessen' }])
    expect(herkunftZeilen({ heizen: 'abgeleitet', kuehlen: 'abgeleitet' }, false, 17))
      .toEqual([{ label: 'Modus erfasst', wert: '17 Stunden' }])
    // Ältere Antwort ohne Herkunft: der Boolean entscheidet wie bisher.
    expect(herkunftZeilen(undefined, true, 0)).toEqual([{ label: 'Herkunft', wert: 'gemessen' }])
    expect(herkunftZeilen(null, false, 5)).toEqual([{ label: 'Modus erfasst', wert: '5 Stunden' }])
  })
})

const HUB_GEMISCHT: ModusSplitDaten = {
  gesamt_stromverbrauch_kwh: 1000,
  modus_strom_heizen_kwh: 700,
  modus_strom_warmwasser_kwh: 200,
  modus_strom_kuehlen_kwh: 4,
  modus_nicht_aufgeteilt_kwh: 96,
  modus_abdeckung_h: 700,
  modus_strom_bezug_kwh: 1000,
  modus_gemessen: true,
  modus_herkunft: { heizen: 'abgeleitet', warmwasser: 'abgeleitet', kuehlen: 'gemessen' },
}

describe('Komponenten-Hub — Herkunft je Betriebsart', () => {
  it('gemischt: zwei Herkunfts-Zeilen und der Absatz «Betriebsarten mit eigenem Zähler …»', () => {
    render(<WaermepumpeModusSplit zusammenfassung={HUB_GEMISCHT} />)
    expect(screen.getByText('Gemessen')).toBeInTheDocument()
    expect(screen.getByText('Kühlen', { selector: 'dd' })).toBeInTheDocument()
    expect(screen.getByText('Aus dem Betriebsmodus')).toBeInTheDocument()
    expect(screen.getByText('Heizen, Warmwasser · 700 Stunden erfasst')).toBeInTheDocument()
    expect(screen.getByText(/Betriebsarten mit eigenem Zähler zeigt eedc aus dem Zähler/)).toBeInTheDocument()
    // Gegenprobe: weder «Herkunft: gemessen» noch der Satz «… stammt aus zugeordneten Zählern …».
    expect(screen.queryByText('Herkunft')).not.toBeInTheDocument()
    expect(screen.queryByText(/stammt aus/)).not.toBeInTheDocument()
  })

  it('rein gemessen: wie bisher «Herkunft: gemessen» und der Satz zu den Zählern (ohne die Vorrang-Regel von vor N-845)', () => {
    render(<WaermepumpeModusSplit zusammenfassung={{
      ...HUB_GEMISCHT, modus_strom_warmwasser_kwh: 0, modus_abdeckung_h: 0,
      modus_herkunft: { heizen: 'gemessen', kuehlen: 'gemessen' },
    }} />)
    expect(screen.getByText('Herkunft')).toBeInTheDocument()
    expect(screen.getByText(/stammt aus/)).toBeInTheDocument()
    expect(screen.queryByText(/Vorrang/)).not.toBeInTheDocument()
    expect(screen.queryByText('Aus dem Betriebsmodus')).not.toBeInTheDocument()
  })
})
