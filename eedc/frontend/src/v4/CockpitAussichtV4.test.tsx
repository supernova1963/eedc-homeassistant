/**
 * CockpitAussichtV4 (IA-V4 A.4) — Struktur-Smoke-Test: „Vorwärts-Teleskop".
 * Sichert den Kern-Vertrag der Spec: Horizont-Selektor (7 T · 14 T · 12 Monate,
 * Default 14 T), stabiler Kopf (Kennzahlen + Prognose-Verlauf), horizont-gescopte
 * Detailblöcke + Komponenten-Teaser-Platzhalter, und der Wechsel auf 12 Monate
 * zieht die Langfrist-Blöcke (Saison/Degradation) nach.
 *
 * «App: Prognose-Seiten», Stufe C4 (O-1): davor steht der Horizont «Heute», die Seite öffnet mit
 * ihm (ohne Merken), `?h=` gilt weiter. Die Fälle der Horizonte «Kurzfristig» und «Langfristig»
 * öffnen die Seite deshalb mit `?h=kurz` — ihr Inhalt ist unverändert.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { screen, fireEvent, waitFor, cleanup } from '@testing-library/react'

vi.mock('../hooks', async (importOriginal) => ({
  // R18-2: useApiData (SWR-Sicht-Cache) läuft ECHT — nur Anlage/Achse gemockt.
  ...(await importOriginal<typeof import('../hooks')>()),
  useSelectedAnlage: () => ({ selectedAnlage: { id: 1, latitude: 50.1, longitude: 8.7 } }),
  useSchmaleAchse: () => false,
}))

const solar = {
  anlage_id: 1, anlagenname: 'Demo', kwp_gesamt: 10, neigung: 30, ausrichtung: 0,
  system_losses_prozent: 14, prognose_zeitraum: { von: null, bis: null },
  summe_kwh: 120, durchschnitt_kwh_tag: 8.6, datenquelle: 'Open-Meteo Solar (GTI)',
  abgerufen_am: '2026-06-23T06:00:00Z', hinweise: [],
  // eedc-korrigierte Werte + Aggregate (v4.0.1): die Anzeige zeigt DIESE,
  // die Rohwerte daneben bleiben als Fallback/Basis erhalten.
  eedc_summe_kwh: 108, eedc_durchschnitt_kwh_tag: 7.7, anzeige_quelle: 'eedc',
  tage: [
    { datum: '2026-06-23', pv_ertrag_kwh: 9.1, gti_kwh_m2: 5, ghi_kwh_m2: 5, sonnenstunden: 8, temperatur_max_c: 24, wetter_symbol: 'sunny', pv_ertrag_morgens_kwh: 4, pv_ertrag_nachmittags_kwh: 5.1, eedc_kwh: 8.2, eedc_morgens_kwh: 3.6, eedc_nachmittags_kwh: 4.6 },
    { datum: '2026-06-24', pv_ertrag_kwh: 7.3, gti_kwh_m2: 4, ghi_kwh_m2: 4, sonnenstunden: 6, temperatur_max_c: 22, wetter_symbol: 'partly_cloudy', pv_ertrag_morgens_kwh: 3, pv_ertrag_nachmittags_kwh: 4.3, eedc_kwh: 6.6, eedc_morgens_kwh: 2.7, eedc_nachmittags_kwh: 3.9 },
  ],
  tageswerte: [], anlage: { id: 1, name: 'Demo', leistung_kwp: 10, neigung: 30, azimut: 0 },
}

const vergleich = {
  openmeteo_heute_kwh: 9, openmeteo_morgen_kwh: 7, openmeteo_uebermorgen_kwh: 8, openmeteo_tage: [], openmeteo_tageshaelften: [],
  eedc_heute_kwh: 8.5, eedc_morgen_kwh: 6.8, eedc_uebermorgen_kwh: 7.5,
  eedc_stundenprofil: [{ stunde: 11, kw: 2.1, p10_kw: null, p90_kw: null }, { stunde: 12, kw: 3.4, p10_kw: null, p90_kw: null }],
  eedc_lernfaktor: 0.95, eedc_lernfaktor_stufe: null, eedc_prognose_basis: 'eedc', eedc_tageshaelften: [],
  solcast_verfuegbar: false, solcast_status: null, solcast_hinweis: null, solcast_quelle: null,
  solcast_heute_kwh: null, solcast_p10_kwh: null, solcast_p90_kwh: null, solcast_morgen_kwh: null,
  solcast_morgen_p10_kwh: null, solcast_morgen_p90_kwh: null, solcast_uebermorgen_kwh: null,
  solcast_stundenprofil: [], solcast_tage: [], solcast_tageshaelften: [],
  ist_heute_kwh: 4.2, ist_stundenprofil: [], ist_tageshaelfte: null,
  verbleibend_kwh: null, verbleibend_om_kwh: null, verbleibend_eedc_kwh: null, verbleibend_solcast_kwh: null,
  openmeteo_stundenprofil: [], solcast_letzter_abruf: null, openmeteo_modell: null, aktuelle_stunde: 12,
}

const langfrist = {
  anlage_id: 1, anlagenname: 'Demo', anlagenleistung_kwp: 10, prognose_zeitraum: { von: null, bis: null },
  jahresprognose_kwh: 9800,
  monatswerte: [
    { jahr: 2026, monat: 7, monat_name: 'Juli', pvgis_prognose_kwh: 1200, trend_korrigiert_kwh: 1250, konfidenz_min_kwh: 1100, konfidenz_max_kwh: 1400, historische_performance_ratio: 0.96 },
  ],
  trend_analyse: { durchschnittliche_performance_ratio: 0.94, trend_richtung: 'stabil', datenbasis_monate: 18 },
  datenquellen: ['PVGIS', 'Trend'],
}

const trend = {
  anlage_id: 1, anlagenname: 'Demo', anlagenleistung_kwp: 10, analyse_zeitraum: { von: 2023, bis: 2026 },
  jahres_vergleich: [], saisonale_muster: { beste_monate: ['Juni', 'Juli'], schlechteste_monate: ['Dezember', 'Januar'] },
  degradation: { geschaetzt_prozent_jahr: -0.4, hinweis: 'normal', methode: 'vollstaendig', zuverlaessig: true },
  datenquellen: ['Monatsdaten'],
}

const finanz = {
  anlage_id: 1, anlagenname: 'Demo', prognose_zeitraum: { von: null, bis: null },
  einspeiseverguetung_cent_kwh: 8.2, netzbezug_preis_cent_kwh: 32, grundpreis_euro_monat: 12,
  jahres_erzeugung_kwh: 9800, jahres_eigenverbrauch_kwh: 3200, jahres_einspeisung_kwh: 6600, eigenverbrauchsquote_prozent: 33,
  jahres_einspeise_erloes_euro: 541, jahres_ev_ersparnis_euro: 1024, jahres_netto_ertrag_euro: 1565,
  komponenten_beitraege: [],
  speicher_ev_erhoehung_kwh: 0, speicher_ev_erhoehung_euro: 0,
  v2h_rueckspeisung_kwh: 0, v2h_ersparnis_euro: 0, eauto_ladung_pv_kwh: 0, eauto_ersparnis_euro: 0,
  wp_stromverbrauch_kwh: 0, wp_pv_anteil_kwh: 0, wp_pv_ersparnis_euro: 0,
  wp_alternativ_ersparnis_euro: 0, eauto_alternativ_ersparnis_euro: 0,
}

vi.mock('../api/wetter', () => ({ wetterApi: { getSolarPrognose: vi.fn(() => Promise.resolve(solar)) } }))
vi.mock('../api/energie_profil', () => ({ energieProfilApi: { getTagesprognose: vi.fn(() => Promise.resolve(null)) } }))
vi.mock('../api/investitionen', () => ({ investitionenApi: { getWaermepumpeDashboard: vi.fn(() => Promise.resolve([])) } }))
vi.mock('../api/aussichten', () => ({
  aussichtenApi: {
    getPrognosenVergleich: vi.fn(() => Promise.resolve(vergleich)),
    getLangfristPrognose: vi.fn(() => Promise.resolve(langfrist)),
    getTrendAnalyse: vi.fn(() => Promise.resolve(trend)),
    getFinanzPrognose: vi.fn(() => Promise.resolve(finanz)),
    getHeute: vi.fn(async () => (await import('../test/heuteAntwort')).heuteAntwort()),
    getHeuteSteuern: vi.fn(async () => (await import('../test/steuernAntwort')).steuernAntwort()),
  },
}))

import CockpitAussichtV4 from './CockpitAussichtV4'
import { _clearSwrCacheForTests } from '../hooks/useApiData'
import { renderMitProvidern, stubMatchMedia } from '../test/render'

// ⚠ Der Bestand hatte den Turm vertauscht (ThemeProvider außen). Der Tausch auf
// die gemeinsame Reihenfolge ist an der Fallzahl gemessen: 5 → 5, grün.
function renderView(route = '/v4/cockpit/aussicht?h=kurz') {
  return renderMitProvidern(<CockpitAussichtV4 anlageId={1} />, { route })
}

describe('CockpitAussichtV4 — Vorwärts-Teleskop', () => {
  beforeEach(() => {
    localStorage.clear()
    _clearSwrCacheForTests() // SWR-Modul-Cache je Test frisch (R18-2)
    // ThemeProvider liest window.matchMedia (in jsdom nicht implementiert).
    stubMatchMedia()
  })

  it('zeigt Titel + 3-stufigen Horizont-Selektor', async () => {
    renderView()
    expect(screen.getByRole('heading', { name: 'Aussicht' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Heute' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Kurzfristig' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Langfristig' })).toBeInTheDocument()
  })

  it('ohne ?h= öffnet die Seite mit «Heute» (Gernot 10.12.2026), ?h=kurz mit «Kurzfristig»', () => {
    renderView('/v4/cockpit/aussicht')
    expect(screen.getByRole('button', { name: 'Heute' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Kurzfristig' })).toHaveAttribute('aria-pressed', 'false')
    cleanup()
    renderView()
    expect(screen.getByRole('button', { name: 'Kurzfristig' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Heute' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Langfristig' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('«Heute»: Kopf, Tagesverlauf und nächste Tage aus EINEM Abruf; kein Kurzfrist-Abruf, kein Finanz-Teaser', async () => {
    const { aussichtenApi } = await import('../api/aussichten')
    const { wetterApi } = await import('../api/wetter')
    vi.mocked(aussichtenApi.getFinanzPrognose).mockClear()
    vi.mocked(wetterApi.getSolarPrognose).mockClear()
    vi.mocked(aussichtenApi.getHeuteSteuern).mockClear()
    vi.mocked(aussichtenApi.getHeute).mockClear()
    renderView('/v4/cockpit/aussicht')
    expect(await screen.findByText('Erwartet heute')).toBeInTheDocument()
    expect(screen.getByText('Tagesverlauf')).toBeInTheDocument()
    expect(screen.getByText('Nächste Tage')).toBeInTheDocument()
    expect(screen.getByText('Erwartet 18,4 kWh · Quelle eedc')).toBeInTheDocument()
    expect(screen.queryByText('Tages-Prognose')).not.toBeInTheDocument()
    expect(screen.queryByText('Finanzen')).not.toBeInTheDocument()
    expect(wetterApi.getSolarPrognose).not.toHaveBeenCalled()
    expect(aussichtenApi.getFinanzPrognose).not.toHaveBeenCalled()
    // «Heute steuern» (O-4): eigener Abruf, einmal beim Öffnen des Horizonts.
    expect(screen.getByText('Heute steuern')).toBeInTheDocument()
    expect(await screen.findByText('Speicher lädt aus Überschuss')).toBeInTheDocument()
    expect(aussichtenApi.getHeuteSteuern).toHaveBeenCalledTimes(1)
    // Wechsel auf Kurzfristig: dort bleibt alles beim Alten, kein Abruf von «steuern».
    vi.mocked(aussichtenApi.getHeuteSteuern).mockClear()
    fireEvent.click(screen.getByRole('button', { name: 'Kurzfristig' }))
    await waitFor(() => expect(screen.getByText('Tages-Prognose')).toBeInTheDocument())
    expect(screen.queryByText('Erwartet heute')).not.toBeInTheDocument()
    expect(screen.queryByText('Heute steuern')).not.toBeInTheDocument()
    expect(aussichtenApi.getHeuteSteuern).not.toHaveBeenCalled()
  })

  it('«Heute steuern» hält Kopf, Tagesverlauf und «Nächste Tage» nicht auf — eigener Lade-Zustand, Fehler im Block', async () => {
    const { aussichtenApi } = await import('../api/aussichten')
    let fertig: (v: unknown) => void = () => {}
    vi.mocked(aussichtenApi.getHeuteSteuern).mockImplementationOnce(() => new Promise((r) => { fertig = r as never }))
    renderView('/v4/cockpit/aussicht')
    expect(await screen.findByText('Erwartet heute')).toBeInTheDocument()
    expect(screen.getByText('Nächste Tage')).toBeInTheDocument()
    expect(screen.getByTestId('steuern-laedt')).toHaveTextContent('Lade «Heute steuern»…')
    fertig((await import('../test/steuernAntwort')).steuernAntwort({ nichts_zu_verschieben: true }))
    expect(await screen.findByTestId('steuern-nichts-zu-verschieben')).toBeInTheDocument()
    cleanup()
    _clearSwrCacheForTests()
    vi.mocked(aussichtenApi.getHeuteSteuern).mockImplementationOnce(() => Promise.reject(new Error('HTTP 500')))
    renderView('/v4/cockpit/aussicht')
    expect(await screen.findByText('«Heute steuern» ließ sich nicht laden: HTTP 500')).toBeInTheDocument()
    expect(screen.getByText('Erwartet heute')).toBeInTheDocument()
  })

  it('Kurzfristig: Kopf (Kennzahlen + gemergte Tages-Prognose) + Stunden-Chart + Teaser, KEIN Quellen-Vergleich', async () => {
    renderView()
    expect(await screen.findByText('Kennzahlen')).toBeInTheDocument()
    // Prognose-Verlauf + Wetter sind zu EINEM „Tages-Prognose"-Block gemergt (Gernot 2026-06-23).
    expect(screen.getByText('Tages-Prognose')).toBeInTheDocument()
    expect(screen.queryByText('Wetter & PV je Tag')).not.toBeInTheDocument()
    // Beide Blöcke tragen ihren Tag im Kopf — der Stundenwerte-Block zeigt
    // standardmäßig MORGEN und sagt das jetzt auch (Rainer-Nachtrag 2026-07-25).
    expect(screen.getByText(/^Stunden-Prognose · /)).toBeInTheDocument()
    expect(screen.getByText(/^Stundenwerte · /)).toBeInTheDocument()
    // Dezenter Vorwärts-€-Teaser ganz unten (D2, Gernot 2026-06-23).
    expect(screen.getByText('Finanzen')).toBeInTheDocument()
    // Kein generischer Komponenten-Teaser (AO3 verworfen, Gernot 2026-06-23).
    expect(screen.queryByText('Aussicht je Komponente')).not.toBeInTheDocument()
    // Quellen-Vergleich gehört nicht in Aussicht (Gernot 2026-06-23).
    expect(screen.queryByText(/Quellen-Vergleich/)).not.toBeInTheDocument()
  })

  it('KPI „Morgen" und die Summenzeile zeigen die eedc-Werte, nicht die Rohwerte', async () => {
    renderView()
    await screen.findByText('Kennzahlen')
    // „Morgen" = eedc-Wert des zweiten Tages (6,6), nicht der Rohwert 7,3.
    expect(screen.getByText('6,6')).toBeInTheDocument()
    expect(screen.queryByText('7,3')).not.toBeInTheDocument()
    // „Heute" bleibt der Vergleichs-Wert (days=4-Snapshot wie Live/MQTT).
    expect(screen.getByText('8,5')).toBeInTheDocument()
    // Summe/Ø der Kachel UND die Block-Zusammenfassung ziehen mit — sonst
    // widerspräche sich die Seite an anderer Stelle erneut.
    expect(screen.getByText('108')).toBeInTheDocument()
    expect(screen.queryByText('120')).not.toBeInTheDocument()
    expect(screen.getByText(/108 kWh in 2 Tagen · Ø 7,7 kWh\/Tag/)).toBeInTheDocument()
    // Beschriftung passt zur Zahl: BEIDE Blockköpfe (Balken + Tabelle) nennen
    // die Quelle der gezeigten Werte.
    expect(screen.getAllByText(/Quelle eedc-Prognose \(Open-Meteo \+ Korrektur\)/)).toHaveLength(2)
  })

  it('Wechsel auf Langfristig zieht Langfrist-Blöcke (Saison/Degradation) nach', async () => {
    renderView()
    await screen.findByText('Kennzahlen')
    fireEvent.click(screen.getByRole('button', { name: 'Langfristig' }))
    await waitFor(() => expect(screen.getByText('Saisonale Muster')).toBeInTheDocument())
    expect(screen.getByText('Degradations-Prognose')).toBeInTheDocument()
    // Kurzfrist-spezifische Blöcke sind im Langfrist-Horizont weg.
    expect(screen.queryByText('Tages-Prognose')).not.toBeInTheDocument()
    expect(screen.queryByText(/^Stunden-Prognose/)).not.toBeInTheDocument()
  })
})
