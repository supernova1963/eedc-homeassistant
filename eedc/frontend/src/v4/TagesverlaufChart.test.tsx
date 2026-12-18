import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { TagesverlaufChart, baueChartDaten } from './TagesverlaufChart'
import type { TagWerte } from '../api/energie_profil'

// TagesverlaufChart nutzt seit B3 useNavigate (Drill-in) → Router-Context nötig.
function renderChart(tage: TagWerte[]) {
  return render(<MemoryRouter><TagesverlaufChart tage={tage} /></MemoryRouter>)
}

function tw(datum: string, over: Partial<TagWerte> = {}): TagWerte {
  return {
    datum, stunden_verfuegbar: 24, datenquelle: 'ha_sensor',
    erzeugung: 30, eigenverbrauch: 18, einspeisung: 12, netzbezug: 6,
    pv_anlage: 24, bkw: 6,
    gesamtverbrauch: 24, direktverbrauch: 15,
    autarkie: 75, evQuote: 60, spezErtrag: 3,
    speicher_ladung: null, speicher_entladung: null, speicher_effizienz: null, speicher_effizienz_quelle: null,
    speicher_vollzyklen: null,
    wp_strom: null,
    sonstiges_erzeugung: null, sonstiges_verbrauch: null,
    einspeise_erloes: 1, ev_ersparnis: 2, netzbezug_kosten: 1.5,
    netto_ertrag: 3, netto_bilanz: 1.5, co2_einsparung: 11.4,
    ueberschuss_kwh: 8, defizit_kwh: 2, peak_pv_kw: 6.2,
    peak_netzbezug_kw: 1.1, peak_einspeisung_kw: 4.0, grundlast_kw: 0.38,
    performance_ratio: 0.85, batterie_vollzyklen: 0.4,
    temperatur_min_c: 10, temperatur_max_c: 22,
    strahlung_summe_wh_m2: 5000, gti_summe_wh_m2: null, boersenpreis_avg_cent: 9.5,
    boersenpreis_min_cent: -1, negative_preis_stunden: 1,
    einspeisung_neg_preis_kwh: 0,
    ...over,
  }
}

describe('baueChartDaten', () => {
  it('eine Zeile je Tag, aufsteigend sortiert, Netzbezug positiv, mit Direktverbrauch + Speicher-Entladung', () => {
    const d = baueChartDaten([tw('2026-05-11'), tw('2026-05-10', { speicher_entladung: 3 })])
    expect(d.map((p) => p.tag)).toEqual([10, 11])
    expect(d[0].eigenverbrauch).toBe(18)
    expect(d[0].einspeisung).toBe(12)
    expect(d[0].netzbezug).toBe(6)         // positiv (gestapelt, kein Vorzeichen-Flip)
    expect(d[0].direktverbrauch).toBe(15)
    expect(d[0].speicherEntladung).toBe(3)
  })

  // Harte Regel «Zähler und HA-Parität» Nr. 2: `null` (keine Zeile der Quelle) bleibt eine Lücke, eine 0 mit Zeile bleibt 0.
  it('speicher, PV-Anlage, Balkonkraftwerk, §51: null bleibt Lücke, 0 bleibt 0', () => {
    const [ohne] = baueChartDaten([tw('2026-05-10', {
      speicher_entladung: null, speicher_ladung: null, pv_anlage: null, bkw: null, einspeisung_neg_preis_kwh: null,
    })])
    expect([ohne.speicherEntladung, ohne.speicherLadung, ohne.pvAnlage, ohne.bkw, ohne.neg51])
      .toEqual([null, null, null, null, null])
    const [mit] = baueChartDaten([tw('2026-05-10', {
      speicher_entladung: 0, speicher_ladung: 0, pv_anlage: 0, bkw: 0, einspeisung_neg_preis_kwh: 0,
    })])
    expect([mit.speicherEntladung, mit.speicherLadung, mit.pvAnlage, mit.bkw, mit.neg51]).toEqual([0, 0, 0, 0, 0])
  })

  it('trägt das ISO-Datum je Punkt (Drill-in-Ziel, B3)', () => {
    const d = baueChartDaten([tw('2026-05-11'), tw('2026-05-10')])
    expect(d.map((p) => p.datum)).toEqual(['2026-05-10', '2026-05-11'])
  })
})

describe('TagesverlaufChart', () => {
  it('Toggle Erzeugung ⇄ Verbrauch ändert die Stapel-Beschreibung (Direktverbrauch)', () => {
    renderChart([tw('2026-05-10')])
    // N-635: die Erzeugung stapelt die Verwendung wie im PV-Hub; ohne Speicher-Ladung
    // im Monat ohne dieses Glied (bis 05.10.2026: „Eigenverbrauch + Einspeisung").
    expect(screen.getByText(/^Gestapelt: Direktverbrauch \+ Einspeisung = PV-Erzeugung$/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Verbrauch' }))
    expect(screen.getByText(/Direktverbrauch \+ Speicher-Entladung \+ Netzbezug = Gesamtverbrauch/)).toBeInTheDocument()
  })

  it('mit Speicher-Ladung stapelt die Erzeugung Direktverbrauch + Speicherladung + Einspeisung (N-635)', () => {
    renderChart([tw('2026-05-10', { speicher_ladung: 3, speicher_entladung: 2 }), tw('2026-05-11')])
    expect(screen.getByText(/Direktverbrauch \+ Speicherladung \+ Einspeisung = PV-Erzeugung/)).toBeInTheDocument()
  })

  it('Autarkie %-Toggle vorhanden', () => {
    renderChart([tw('2026-05-10')])
    expect(screen.getByRole('button', { name: 'Autarkie %' })).toBeInTheDocument()
  })

  it('leerer Monat → Hinweis statt Chart', () => {
    renderChart([])
    expect(screen.getByText(/Keine Tagesdaten/)).toBeInTheDocument()
  })
})
