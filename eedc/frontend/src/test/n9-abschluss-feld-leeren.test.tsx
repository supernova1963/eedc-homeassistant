/**
 * **Nachtrag N9 (P7, «Ein Sensor je Feld», 28.11.2026) — ein gespeichertes Feld im Monatsabschluss leeren.**
 *
 * Bis N9 schickte das Formular (*Einstellungen → Daten → Monatsdaten*, auch der Weg «Monatsabschluss») ein geleertes Feld
 * nicht mit (`hasValue` ließ es weg) — der gespeicherte Wert blieb, und ein Monat konnte nicht zur neuen Quelle passen
 * (Produktiv-Kopie: «Heim: PV» 74 + «Heim: Netz» 50 am E-Auto 03/2025 hielten *Cockpit → Monat* fest). Jetzt geht ein Feld,
 * das beim Öffnen einen gespeicherten Wert trug und leer gespeichert wird, als `null` mit (das Backend löscht den Wert);
 * ein Feld, das leer war und leer bleibt, geht nicht mit.
 *
 * Gerüst (Mocks, `speichere`) aus `n785-abgabe-formular.test.tsx`.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, fireEvent, waitFor, screen } from '@testing-library/react'
import type { Investition } from '../types'
import type { FeldStatus, MonatsabschlussResponse, Vorschlag } from '../api/monatsabschluss'
import type { MonatsdatenSubmitData } from '../components/forms/MonatsdatenForm'

interface Zeile {
  investition_id: number
  verbrauch_daten: Record<string, number>
  abgeleitet_felder?: Record<string, string>
}

const zustand: {
  invs: Investition[]
  /** `null` = der Status-Abruf scheitert (Herkunft F5). */
  status: MonatsabschlussResponse | null
  rows: Zeile[]
} = { invs: [], status: null, rows: [] }

vi.mock('../hooks', () => ({
  useInvestitionen: () => ({ investitionen: zustand.invs, loading: false }),
  useAktuellerStrompreis: () => ({ strompreis: null }),
}))
vi.mock('../api', () => ({
  wetterApi: { getMonatsdaten: () => Promise.reject(new Error('kein Wetter im Test')) },
  monatsabschlussApi: {
    getStatus: () => (zustand.status ? Promise.resolve(zustand.status) : Promise.reject(new Error('Status aus'))),
  },
  investitionenApi: {
    getMonatsdatenByMonth: () => Promise.resolve(zustand.rows.map((r, i) => ({
      id: i + 1, jahr: 2026, monat: 9, einsparung_monat_euro: null, co2_einsparung_kg: null, ...r,
    }))),
  },
}))

const MonatsdatenForm = (await import('../components/forms/MonatsdatenForm')).default

const WP_ID = 12

function feld(
  name: string,
  opt: { vorschlaege?: Array<Partial<Vorschlag>>; wert?: number | null; sensor?: string } = {},
): FeldStatus {
  return {
    feld: name, label: name, einheit: 'kWh', aktueller_wert: opt.wert ?? null, aktueller_text: null,
    quelle: opt.wert != null ? 'manuell' : null,
    vorschlaege: (opt.vorschlaege ?? []).map(v => ({ beschreibung: 'Probe', konfidenz: 50, quelle: 'vormonat', wert: 0, ...v }) as Vorschlag),
    warnungen: [],
    strategie: opt.sensor ? 'sensor' : null,
    sensor_id: opt.sensor ?? null,
    typ: 'number', gruppe: null,
  }
}

function statusMit(typ: string, felder: FeldStatus[]): MonatsabschlussResponse {
  return {
    anlage_id: 1, anlage_name: 'Probe', jahr: 2026, monat: 9, ist_abgeschlossen: false,
    ha_mapping_konfiguriert: false, connector_konfiguriert: false, cloud_import_konfiguriert: false,
    mqtt_inbound_konfiguriert: false, portal_import_vorhanden: false, datenquelle: null,
    // Beim Neuanlegen belegt der Status die Pflichtzähler vor (sonst sperrt V2 das Speichern).
    basis_felder: [
      feld('einspeisung_kwh', { wert: 300, vorschlaege: [{ quelle: 'vormonat', wert: 300, konfidenz: 80 }] }),
      feld('netzbezug_kwh', { wert: 200, vorschlaege: [{ quelle: 'vormonat', wert: 200, konfidenz: 80 }] }),
    ],
    optionale_felder: [],
    investitionen: [{ id: WP_ID, typ, bezeichnung: 'Geraet', felder, sonstige_positionen: [] }],
  } as MonatsabschlussResponse
}

const eingabe = (name: string) => document.querySelector(`input[name="${name}"]`) as HTMLInputElement | null

/** Formular öffnen, warten bis Status + Gerätedaten da sind, optional tippen, speichern. */
async function speichere(opt: {
  bearbeiten: boolean
  tippe?: Record<string, string>
  /** Wird nach dem Laden (vor dem Tippen) mit dem geöffneten Formular gerufen. */
  pruefe?: () => void
}) {
  const onSubmit = vi.fn((_d: MonatsdatenSubmitData) => Promise.resolve())
  render(
    <MonatsdatenForm
      anlageId={1} onSubmit={onSubmit} onCancel={() => {}}
      monatsdaten={opt.bearbeiten ? ({ id: 1, anlage_id: 1, jahr: 2026, monat: 9, einspeisung_kwh: 300, netzbezug_kwh: 200 } as never) : null}
      voreingestellterMonat={{ jahr: 2026, monat: 9 }}
    />,
  )
  if (zustand.status) {
    // Status geladen = Kopf-Ampel steht; die Vorbelegung läuft im selben Durchgang.
    await waitFor(() => expect(document.body.textContent).toMatch(/\d+ fertig/))
  } else {
    // Ohne Status gibt es keine Ampel — dann auf das geladene Gerät warten (die Sektion kann noch zu sein).
    await waitFor(() => expect(screen.queryAllByRole('button', { expanded: false }).length + document.querySelectorAll('input[name^="inv-"]').length).toBeGreaterThan(0))
  }
  // Eingeklappte Sektionen (grün) öffnen, damit alle Eingaben im DOM sind —
  // verschachtelt (Typ → Gerät), also bis keine mehr zu ist. Sonst wäre ein
  // „Feld ist nicht da" auch dann wahr, wenn es nur eingeklappt ist.
  for (let runde = 0; runde < 5; runde++) {
    const zu = screen.queryAllByRole('button', { expanded: false })
    if (zu.length === 0) break
    zu.forEach(knopf => fireEvent.click(knopf))
  }
  expect(screen.queryAllByRole('button', { expanded: false })).toHaveLength(0)
  opt.pruefe?.()
  for (const [name, wert] of Object.entries(opt.tippe ?? {})) {
    const input = await waitFor(() => {
      const el = eingabe(`inv-${WP_ID}-${name}`)
      expect(el).not.toBeNull()
      return el!
    })
    fireEvent.change(input, { target: { value: wert } })
  }
  fireEvent.submit(document.querySelector('form')!)
  await waitFor(() => expect(onSubmit).toHaveBeenCalled())
  const nutzlast = onSubmit.mock.calls[0][0]
  return (nutzlast.investitionen_daten?.[String(WP_ID)] ?? {}) as Record<string, unknown>
}

const eauto: Investition = {
  id: WP_ID, anlage_id: 1, typ: 'e-auto', bezeichnung: 'Smart', anschaffungsdatum: '2024-01-01', aktiv: true, parameter: {},
}

beforeEach(() => {
  zustand.invs = [eauto]
  vi.setSystemTime(new Date(2026, 9, 15, 12, 0))
})
afterEach(() => { vi.useRealTimers() })

describe('N9 P7 — ein gespeichertes Feld leeren', () => {
  it('«Heim: PV» und «Heim: Netz» geleert: beide gehen als null mit, das übrige Feld bleibt', async () => {
    zustand.rows = [{ investition_id: WP_ID, verbrauch_daten: { ladung_pv_kwh: 74, ladung_netz_kwh: 50, km_gefahren: 1000 } }]
    zustand.status = statusMit('e-auto', [
      feld('ladung_pv_kwh', { wert: 74 }), feld('ladung_netz_kwh', { wert: 50 }), feld('km_gefahren', { wert: 1000 }),
    ])
    const g = await speichere({
      bearbeiten: true,
      tippe: { ladung_pv_kwh: '', ladung_netz_kwh: '' },
      pruefe: () => expect(eingabe(`inv-${WP_ID}-ladung_pv_kwh`)?.value).toBe('74'),
    })
    expect(g).toHaveProperty('ladung_pv_kwh', null)
    expect(g).toHaveProperty('ladung_netz_kwh', null)
    expect(g.km_gefahren).toBe(1000)
  })

  it('ein Feld, das leer war und leer bleibt, geht nicht mit', async () => {
    zustand.rows = [{ investition_id: WP_ID, verbrauch_daten: { km_gefahren: 1000 } }]
    zustand.status = statusMit('e-auto', [feld('ladung_pv_kwh'), feld('km_gefahren', { wert: 1000 })])
    const g = await speichere({ bearbeiten: true })
    expect(g).not.toHaveProperty('ladung_pv_kwh')
    expect(g.km_gefahren).toBe(1000)
  })
})

describe('N-887 (#455) — «Ø Strompreis» richtet sich nach dem Monat des Formulars', () => {
  const PREIS = 'netzbezug_durchschnittspreis_cent'

  /** Formular des Monats 9/2026 bei einem heutigen Festpreis-Tarif; `gespeichert` = der Ø der Monatszeile. */
  async function oeffne(statusFeld: FeldStatus | null, gespeichert: number | null) {
    zustand.rows = []
    zustand.status = statusMit('e-auto', [])
    if (statusFeld) zustand.status.basis_felder.push(statusFeld)
    const onSubmit = vi.fn((_d: MonatsdatenSubmitData) => Promise.resolve())
    render(
      <MonatsdatenForm
        anlageId={1} onSubmit={onSubmit} onCancel={() => {}} voreingestellterMonat={{ jahr: 2026, monat: 9 }}
        monatsdaten={{ id: 1, anlage_id: 1, jahr: 2026, monat: 9, einspeisung_kwh: 300, netzbezug_kwh: 200,
          [PREIS]: gespeichert } as never}
      />,
    )
    await waitFor(() => expect(document.body.textContent).toMatch(/\d+ fertig/))
    for (const knopf of screen.queryAllByRole('button', { expanded: false })) fireEvent.click(knopf)
    return onSubmit
  }

  it('Tarifwechsel im Monat (Feld in der Feldliste des Backends): sichtbar; Eingabe geht mit', async () => {
    const onSubmit = await oeffne(feld(PREIS), null)
    fireEvent.change(await waitFor(() => { const el = eingabe(PREIS); expect(el).not.toBeNull(); return el! }),
      { target: { value: '36.6' } })
    fireEvent.submit(document.querySelector('form')!)
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onSubmit.mock.calls[0][0][PREIS]).toBe(36.6)
  })

  it('ohne Wechsel und ohne gespeicherten Wert: kein Feld', async () => {
    await oeffne(null, null)
    expect(eingabe('netzbezug_kwh')).not.toBeNull()
    expect(eingabe(PREIS)).toBeNull()
  })

  it('gespeicherter Ø geleert: geht als null mit (löschen)', async () => {
    const onSubmit = await oeffne(feld(PREIS, { wert: 36 }), 36)
    fireEvent.change(eingabe(PREIS)!, { target: { value: '' } })
    fireEvent.submit(document.querySelector('form')!)
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onSubmit.mock.calls[0][0]).toHaveProperty(PREIS, null)
  })
})
