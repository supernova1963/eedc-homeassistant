/**
 * CockpitTagV4 — Struktur-Smoke-Test: Einzeltag als Monat-Variante.
 * Sichert: Datum-Stepper-Kopf + die vier Blöcke (Kennzahlen / Energie-Bilanz aus
 * dem Tages-SoT, Stundenverlauf / Stundenwerte aus den Stunden).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import type { StundenAntwort } from '../api/energie_profil'

// Default-Datum der Sicht = gestern (TZ-stabil über toISOString).
const iso = (d: Date) => d.toISOString().slice(0, 10)
const gestern = (() => { const d = new Date(); d.setDate(d.getDate() - 1); return iso(d) })()

const tag = tagWerte(gestern, {
  stunden_verfuegbar: 24, datenquelle: 'HA',
  erzeugung: 20, eigenverbrauch: 8, einspeisung: 12, netzbezug: 5,
  gesamtverbrauch: 13, direktverbrauch: 6,
  autarkie: 62, evQuote: 40, spezErtrag: 2,
  speicher_ladung: 11, speicher_entladung: 9.5, speicher_effizienz: 86, wp_strom: 4.2,
  einspeise_erloes: 1.2, ev_ersparnis: 2.3, netzbezug_kosten: 1.6, netto_ertrag: 3.5, netto_bilanz: 1.9,
  co2_einsparung: 4, ueberschuss_kwh: 7, defizit_kwh: 2,
  peak_pv_kw: 4, peak_netzbezug_kw: 1, peak_einspeisung_kw: 3,
  performance_ratio: 0.8,
  temperatur_min_c: 10, temperatur_max_c: 22, strahlung_summe_wh_m2: 4200,
})

const stundenAntwort = {
  stunden: Array.from({ length: 24 }, (_, h) => ({
    stunde: h, pv_kw: h >= 8 && h <= 16 ? 2 : 0, verbrauch_kw: 1,
    einspeisung_kw: h >= 8 && h <= 16 ? 1 : 0, netzbezug_kw: h < 8 ? 1 : 0,
    batterie_kw: 0, waermepumpe_kw: 0, wallbox_kw: 0, ueberschuss_kw: 0, defizit_kw: 0,
    temperatur_c: 15, globalstrahlung_wm2: 200, soc_prozent: null, komponenten: null,
    wp_starts_anzahl: null, wp_betriebsstunden: null,
  })),
  serien: [],
} as unknown as StundenAntwort

vi.mock('../api/energie_profil', () => ({
  energieProfilApi: {
    getStunden: vi.fn(() => Promise.resolve(stundenAntwort)),
    getTageWerte: vi.fn(() => Promise.resolve([tag])),
    // R5-F2: Tag holt den ältesten verfügbaren Tag für die Datumsauswahl-Untergrenze.
    getVerfuegbareTage: vi.fn(() => Promise.resolve({ tage: [] })),
    getTagDetail: vi.fn(() => Promise.resolve({
      datum: gestern,
      wp_strom_heizen_kwh: 3.0, wp_strom_warmwasser_kwh: 1.2,
      speicher_ladung_netz_kwh: 2.5, speicher_effektiver_ladepreis_cent: 22.5,
      speicher_effektiver_ladepreis_quelle: 'dyn-tarif',
    })),
  },
}))

import CockpitTagV4 from './CockpitTagV4'
import { renderMitProvidern, stubMatchMedia } from '../test/render'
import { tagWerte } from '../test/factories'
import { energieProfilApi } from '../api/energie_profil'
import { heuteIso, verschiebeIsoTage } from '../lib'
import { _clearSwrCacheForTests } from '../hooks/useApiData'

// CockpitTagV4 liest seit B3 `?datum=` via useSearchParams → Router-Context nötig.
function renderView(initialEntry = '/v4/cockpit/tag') {
  return renderMitProvidern(<CockpitTagV4 anlageId={1} />, { route: initialEntry })
}

describe('CockpitTagV4 — Einzeltag', () => {
  beforeEach(() => {
    localStorage.clear()
    stubMatchMedia()
  })

  it('zeigt Header (Status-Badge) + Auswahl (Rail/Stepper) + Aktualisieren', async () => {
    renderView()
    // gestern ≠ heute → keine Marke (Gernot 22.12.2026: ein vergangener Tag trägt kein «abgeschlossen», nur der
    // laufende sagt «heute»; die Auswahl-Leiste nennt den heutigen Tag weiter).
    expect(await screen.findByRole('button', { name: 'Aktualisieren' })).toBeInTheDocument()
    expect(screen.queryByText('abgeschlossen')).not.toBeInTheDocument()
    // Stepper-Navigation (mobil) + Datums-Direktsprung (Rail/Stepper).
    expect(screen.getByRole('button', { name: 'voriger Tag mit Daten' })).toBeInTheDocument()
    expect(screen.getAllByLabelText('Datum wählen').length).toBeGreaterThan(0)
  })

  it('rendert die Monat-Block-Reihe auf Tagesebene (inkl. Komponenten + Finanzen)', async () => {
    renderView()
    expect(await screen.findByText('Kennzahlen')).toBeInTheDocument()
    expect(screen.getByText('Energie-Bilanz')).toBeInTheDocument()
    expect(screen.getByText('Stundenverlauf')).toBeInTheDocument()
    expect(screen.getByText('Stundenwerte')).toBeInTheDocument()
    // Komponenten-/Finanz-Blöcke wie im Monat (aus Tagesdaten gegated).
    expect(screen.getByText('Speicher')).toBeInTheDocument()
    expect(screen.getByText('Wärme/Klima')).toBeInTheDocument()
    expect(screen.getByText('Finanzen')).toBeInTheDocument()
  })

  it('L4 (Ladezeiten Stufe 1): Rail und gewählter Tag (gestern) teilen EIN 90-Tage-Fenster statt zwei', async () => {
    vi.mocked(energieProfilApi.getTageWerte).mockClear()
    renderView()
    expect(await screen.findByText('Kennzahlen')).toBeInTheDocument()
    const heute = heuteIso()
    const gesternLokal = verschiebeIsoTage(heute, -1)
    const aufrufe = vi.mocked(energieProfilApi.getTageWerte).mock.calls.map((c) => `${c[1]}..${c[2]}`)
    expect(aufrufe).toContain(`${verschiebeIsoTage(gesternLokal, -90)}..${heute}`)
    // Gegenprobe: die beiden früheren Fenster werden nicht mehr gefragt.
    expect(aufrufe).not.toContain(`${verschiebeIsoTage(heute, -90)}..${heute}`)
    expect(aufrufe).not.toContain(`${verschiebeIsoTage(gesternLokal, -90)}..${gesternLokal}`)
    expect(aufrufe.filter((a) => a.endsWith(`..${heute}`))).toHaveLength(1)
  })

  it('N-834: erstes Öffnen fragt gleich den neuesten Tag der Leiste — kein Satz «gestern» vorweg, ein Fenster', async () => {
    _clearSwrCacheForTests()
    const heute = heuteIso()
    vi.mocked(energieProfilApi.getTageWerte).mockClear().mockImplementation(() => Promise.resolve([tag, tagWerte(heute, { erzeugung: 5 })]))
    vi.mocked(energieProfilApi.getStunden).mockClear()
    vi.mocked(energieProfilApi.getTagDetail).mockClear()
    try {
      renderView()
      // findBy + sofortige Prüfung: ein Aufblitzen der leeren Sicht vor dem Skelett (Block neu eingehängt) fiele hier auf.
      expect(await screen.findByText('Kennzahlen')).toBeInTheDocument()
      expect(vi.mocked(energieProfilApi.getStunden).mock.calls.map((c) => c[1])).toEqual([heute])
      expect(vi.mocked(energieProfilApi.getTagDetail).mock.calls.map((c) => c[1])).toEqual([heute])
      expect(vi.mocked(energieProfilApi.getTageWerte).mock.calls).toHaveLength(1)
    } finally {
      vi.mocked(energieProfilApi.getTageWerte).mockImplementation(() => Promise.resolve([tag]))
    }
    // Gegenprobe: Drill-in mit `?datum=` wartet nicht auf die Leiste und fragt genau diesen Tag.
    _clearSwrCacheForTests()
    vi.mocked(energieProfilApi.getStunden).mockClear()
    renderView(`/v4/cockpit/tag?datum=${gestern}`)
    await waitFor(() => expect(vi.mocked(energieProfilApi.getStunden)).toHaveBeenCalled())
    expect(vi.mocked(energieProfilApi.getStunden).mock.calls.map((c) => c[1])).toEqual([gestern])
  })
})
