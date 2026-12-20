/**
 * AuswertungenFinanzenV4 — Smoke-Test (A.5 Sub 3): die 3 Blöcke rendern, Geld in €
 * (R1 fmtZahl/formatGeld), T-Konto erbt das Filter-Jahr (R5: KEIN eigener Jahr-<select>).
 * Daten-Hooks/API gestubbt → isoliert auf die Sicht-Komposition.
 * R18-3 (Option B): `basis` kommt als Prop (Jahr-Filter in der Dispatcher-
 * Steuerleiste — die Sicht selbst hat KEINEN Jahr-Select mehr); R18-3b: bei
 * „Alle Jahre" kennzeichnet das T-Konto sichtbar, dass es das neueste Jahr zeigt.
 */
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import type { AuswertungBasis } from './useAuswertungBasis'

vi.mock('../hooks', async (importOriginal) => ({
  // R18-2: useApiData (SWR-Sicht-Cache) läuft ECHT — nur Anlage/Achse gemockt.
  ...(await importOriginal<typeof import('../hooks')>()),
  useSelectedAnlage: () => ({
    anlagen: [{ id: 1, anlagenname: 'Test' }], selectedAnlageId: 1,
    selectedAnlage: { id: 1, anlagenname: 'Test' }, loading: false,
  }),
  useSchmaleAchse: () => false,
}))

const basisMock = {
  loading: false, jahr: 2025 as number | 'alle', setJahr: vi.fn(), jahre: [2025],
  zeitraumLabel: '2025',
  strompreis: { netzbezug_arbeitspreis_cent_kwh: 30, einspeiseverguetung_cent_kwh: 8, grundpreis_euro_monat: 10 },
  alleTarife: [], daten: [{ jahr: 2025, monat: 5 }],
  gefiltert: [{
    jahr: 2025, monat: 5, pv_erzeugung_kwh: 12000, eigenverbrauch_kwh: 6000,
    einspeisung_kwh: 6000, netzbezug_kwh: 3000, gesamtverbrauch_kwh: 9000,
    direktverbrauch_kwh: 4000, autarkie_prozent: 70, eigenverbrauchsquote_prozent: 50,
    // Geld kommt aus der Monatsreihe (N-22: der Client rechnet nicht). Bis Lauf 8 zeigte die Kachel ohne diese Felder
    // «0 €»; ein fehlender Wert ist seitdem «—» (Harte Regel Nr. 4).
    einspeise_erloes_euro: 480, ev_ersparnis_euro: 1800, netzbezug_kosten_euro: 1020, netto_ertrag_euro: 2280,
  }],
  stats: { anzahlMonate: 1, gesamtEinspeisung: 6000, gesamtEigenverbrauch: 6000, gesamtNetzbezug: 3000 },
  statsGesamt: { anzahlMonate: 1, gesamtEinspeisung: 6000, gesamtEigenverbrauch: 6000, gesamtNetzbezug: 3000 },
}
const basis = () => basisMock as unknown as AuswertungBasis

// A1 (03.10.2026): die Komponenten-Zeitreihe liefert die Sonstigen Positionen nur noch zum AUSWEIS. Der Mock ist
// umschaltbar, damit die W3-Probe unten April (Ausgabe 120 €) und Juni (Ertrag 150 €) mitgeben kann.
const komponentenZeitreihe = vi.hoisted(() => ({ monatswerte: [] as Array<Record<string, number>> }))
vi.mock('../api/cockpit', () => ({ cockpitApi: { getKomponentenZeitreihe: vi.fn(async () => komponentenZeitreihe) } }))
vi.mock('../api/aktuellerMonat', () => ({ aktuellerMonatApi: { getData: vi.fn().mockResolvedValue(null) } }))
vi.mock('../api/import', () => ({ importApi: { getPdfZipExportUrl: () => '/api/export.zip' } }))

import AuswertungenFinanzenV4 from './AuswertungenFinanzenV4'
import w3 from '../test/w3-antworten.fixture.json'

describe('AuswertungenFinanzenV4 (Sub 3)', () => {
  it('rendert die 3 Blöcke; Einspeiseerlös in € (R1); KEIN Jahr-Select in der Sicht (R5/R18-3)', async () => {
    render(<AuswertungenFinanzenV4 basis={basis()} />)
    expect(await screen.findByText('Finanz-Übersicht')).toBeInTheDocument()
    expect(screen.getByText('SOLL/HABEN-T-Konto')).toBeInTheDocument()
    expect(screen.getByText('Berichte & Dokumente')).toBeInTheDocument()
    // 6.000 kWh × 8 ct = 480 € Einspeiseerlös → € sichtbar.
    expect(screen.getAllByText('€').length).toBeGreaterThan(0)
    // R5 + R18-3: der EINE Jahr-Select sitzt im Dispatcher — hier keiner.
    expect(screen.queryByLabelText('Jahr filtern')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Jahr wählen')).not.toBeInTheDocument()
  })

  it('R18-3b: bei „Alle Jahre" kennzeichnet das T-Konto sichtbar das gezeigte Jahr', async () => {
    Object.assign(basisMock, { jahr: 'alle' })
    render(<AuswertungenFinanzenV4 basis={basis()} />)
    expect(await screen.findByText(/das T-Konto bildet einen Monat oder ein Jahr ab und zeigt das Jahr 2025/)).toBeInTheDocument()
    cleanup()
    Object.assign(basisMock, { jahr: 2025 })
  })

  // ── #402 (rilmor-mhrs, 06.09.2026): die zwei Ertragswege werden auseinander-
  //    gehalten — und der dritte wird genannt, statt still zu fehlen ──
  //
  // Sein Fall: zwei Geräte mit EIGENEM Vergütungssatz (Allgemeinstrom,
  // Victron-EG) tragen zusammen 372,51 € gepflegten Erlös. Vor §9.2/E1 stand
  // der im T-Konto und in KEINER Kachel darüber („nicht mehr in den Grafen").
  //
  // Die beiden Kacheln behandeln ihn ABSICHTLICH verschieden, und genau das
  // prüft diese Probe:
  //   · **Einspeiseerlös** = Anlagenzähler × dem EINEN Satz der Anlage. Ein
  //     eigener Satz ist per Definition ein anderer (§8/9) ⇒ er bleibt
  //     DRAUSSEN, und die Kachel sagt das.
  //   · **Netto-Ertrag (PV)** = was die Anlage einbringt. Die Abgabe ist
  //     derselbe PV-Strom auf dem dritten Weg ⇒ er ist DRIN (fünfter Summand,
  //     wie in Cockpit → Jahr, HA-Sensor, PDF und Aussichten), und die Kachel
  //     sagt auch das.
  //
  // ⚠ Der Tooltip hängt am WERT, nicht am Kacheltitel (`KPICard.tsx:91`) —
  // eine Probe, die den Titel hovert, öffnet nichts und misst am Gegenstand
  // vorbei (N-365 hat genau diese Fassung schon einmal produziert).
  const finanzBasis = (erzeugerErloes: number) => ({
    ...basisMock,
    gefiltert: [{
      ...basisMock.gefiltert[0],
      einspeise_erloes_euro: 480, einspeise_nicht_verguetet_euro: 0,
      ev_ersparnis_euro: 300, bkw_ersparnis_euro: 0, ust_eigenverbrauch_euro: 0,
      netzbezug_kosten_euro: 200,
      // Der Vertrag der Route: `netto_ertrag_euro` ENTHÄLT den Erlös seit E1
      // (`monatsdaten.py` reicht ihn in `berechne_finanz_aggregat`).
      netto_ertrag_euro: 780 + erzeugerErloes,
      netto_bilanz_euro: 580 + erzeugerErloes,
      erzeuger_erloes_euro: erzeugerErloes,
    }],
  }) as unknown as AuswertungBasis

  /** Öffnet den Formel-Tooltip der Kachel mit diesem Titel und liefert den Text. */
  const tooltipTextVon = (titel: string) => {
    const karte = screen.getByText(titel).closest('div')?.parentElement
    const trigger = karte?.querySelector('.cursor-help')
    if (!trigger) throw new Error(`Kein Formel-Tooltip an der Kachel „${titel}"`)
    fireEvent.mouseEnter(trigger)
    return document.body.textContent ?? ''
  }

  it('#402: Einspeiseerlös grenzt den eigenen Vergütungssatz AUS — und die Zahl bleibt der Anlagenzähler', async () => {
    render(<AuswertungenFinanzenV4 basis={finanzBasis(372.51)} />)
    await screen.findByText('Finanz-Übersicht')

    expect(tooltipTextVon('Einspeiseerlös')).toContain('ohne Erzeuger mit eigenem Vergütungssatz')
    // ⭐ Der Kern: 480 €, NICHT 852,51 €. Sonst wäre die Formel daneben
    // („Einspeisung × Einspeisevergütung") eine falsche Aussage.
    expect(document.body.textContent).toContain('480')
    expect(document.body.textContent).not.toContain('852,51')
  })

  it('#402/E1: Netto-Ertrag (PV) SCHLIESST den dritten Weg ein und nennt ihn', async () => {
    render(<AuswertungenFinanzenV4 basis={finanzBasis(372.51)} />)
    await screen.findByText('Finanz-Übersicht')

    const text = tooltipTextVon('Netto-Ertrag (PV)')
    expect(text).toContain('Abgabe an Dritte')
    expect(text).toContain('372,51')
    // Die alte Abgrenzung darf an DIESER Kachel nicht mehr stehen — sie hat
    // die Abweichung zu Cockpit → Jahr festgeschrieben, statt sie zu heilen.
    expect(text).not.toContain('ohne Erzeuger mit eigenem Vergütungssatz')
  })

  it('#402: ohne solche Erzeuger bleibt beides weg (kein Posten, den es nicht gibt)', async () => {
    render(<AuswertungenFinanzenV4 basis={finanzBasis(0)} />)
    await screen.findByText('Finanz-Übersicht')
    expect(tooltipTextVon('Einspeiseerlös')).not.toContain('eigenem Vergütungssatz')
    cleanup()

    render(<AuswertungenFinanzenV4 basis={finanzBasis(0)} />)
    await screen.findByText('Finanz-Übersicht')
    expect(tooltipTextVon('Netto-Ertrag (PV)')).not.toContain('Abgabe an Dritte')
  })

  it('N-633: Netto-Ertrag (PV) nennt die dienstlichen Ladekosten im Rechenweg — und nur, wenn es sie gibt', async () => {
    // Der Vertrag der Route: `netto_ertrag_euro` ist SCHON um den Posten gekürzt (780 − 78 = 702).
    const mitDienstwagen = {
      ...basisMock,
      gefiltert: [{
        ...finanzBasis(0).gefiltert[0],
        netto_ertrag_euro: 702, netto_bilanz_euro: 502, dienstliche_ladekosten_euro: 78,
      }],
    } as unknown as AuswertungBasis
    render(<AuswertungenFinanzenV4 basis={mitDienstwagen} />)
    await screen.findByText('Finanz-Übersicht')
    const text = tooltipTextVon('Netto-Ertrag (PV)')
    expect(text).toContain('− Dienstliche Ladekosten')
    expect(text).toContain('− 78,00 € Dienstliche Ladekosten')
    expect(text).toContain('= 702,00 €')
    cleanup()

    render(<AuswertungenFinanzenV4 basis={finanzBasis(0)} />)
    await screen.findByText('Finanz-Übersicht')
    expect(tooltipTextVon('Netto-Ertrag (PV)')).not.toContain('Dienstliche Ladekosten')
  })

  it('zeigt bei Basis-Fetch-Fehler den B8-Fehler-Baustein mit Retry statt 0-KPIs (S15)', () => {
    const refresh = vi.fn()
    Object.assign(basisMock, { error: 'Fehler beim Laden der aggregierten Daten', refresh })
    render(<AuswertungenFinanzenV4 basis={basis()} />)
    expect(screen.getByText('Fehler beim Laden der aggregierten Daten')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Erneut versuchen/ }))
    expect(refresh).toHaveBeenCalledTimes(1)
    cleanup()
    Object.assign(basisMock, { error: null, refresh: undefined })
  })

  // ── A1 (Entscheid Fable-Master 03.10.2026): die Sicht LIEST den Netto-Ertrag der Monatsreihe ──────────────
  // Die Reihe trägt die Sonstigen Positionen seit A1 im Feld (Stufe 1 der Ergebnis-Leiter). Bis dahin addierte diese
  // Sicht `netto_ertrag + sonstige_netto` aus der Komponenten-Zeitreihe — mit dem neuen Feld wäre das +30 € an der
  // W3-Fixture (`backend/tests/test_ergebnis_symmetrie_monat_jahr.py::anlage_alle_achsen`, 12 Monate 2025).
  it('W3/A1: Σ Netto-Ertrag (PV) der Sicht == Σ Monat der Ergebnis-Leiter (1.462,46 €), Sonstige nur ausgewiesen', async () => {
    const fixture = w3 as unknown as { reihe: Array<Record<string, number>>; monate: Array<Record<string, number>> }
    komponentenZeitreihe.monatswerte = fixture.monate.map((m) => ({
      jahr: m.jahr, monat: m.monat,
      sonstige_ertraege_euro: m.sonstige_ertraege_euro ?? 0, sonstige_ausgaben_euro: m.sonstige_ausgaben_euro ?? 0,
      sonstige_netto_euro: m.sonstige_netto_euro ?? 0,
    }))
    const summeMonat = fixture.monate.reduce((s, m) => s + m.netto_ertrag_euro, 0)
    expect(summeMonat).toBeCloseTo(1462.46, 2)
    const w3Basis = {
      ...basisMock,
      daten: fixture.reihe, gefiltert: fixture.reihe,
      stats: { anzahlMonate: 12, gesamtEinspeisung: 5200, gesamtEigenverbrauch: 0, gesamtNetzbezug: 4150 },
    } as unknown as AuswertungBasis
    render(<AuswertungenFinanzenV4 basis={w3Basis} />)
    await screen.findByText('Finanz-Übersicht')
    // Der Ausweis ist da (Untertitel der Kachel), sobald die Komponenten-Zeitreihe geladen ist …
    await screen.findByText(/inkl\. \+150 € \/ −120 € Sonstige/)
    // … und die Zahl ist die Σ des Felds — nicht Σ Feld + 30 €.
    const text = tooltipTextVon('Netto-Ertrag (PV)')
    expect(text).toContain('= 1.462,46 €')
    expect(text).toContain('150,00 € Sonstige Erträge')
    expect(text).toContain('120,00 € Sonderkosten')
    komponentenZeitreihe.monatswerte = []
  })
  it('Etappe 1, Lauf 8: Summe über einen Teil der Monate heißt «unvollständig», Ø teilt durch die Monate mit Wert; 0 ist ein Wert', async () => {
    const monat = (m: number, e: number | null, n: number | null) => ({
      jahr: 2025, monat: m, pv_erzeugung_kwh: 100, eigenverbrauch_kwh: 50, einspeisung_kwh: 50, netzbezug_kwh: 10,
      einspeise_erloes_euro: e, ev_ersparnis_euro: 20, netzbezug_kosten_euro: 0, netto_ertrag_euro: n,
    })
    const mitLuecke = {
      ...basisMock, daten: [monat(5, 40, 60), monat(6, null, null), monat(7, 0, 20)],
      gefiltert: [monat(5, 40, 60), monat(6, null, null), monat(7, 0, 20)],
      stats: { anzahlMonate: 3, gesamtEinspeisung: 150, gesamtEigenverbrauch: 150, gesamtNetzbezug: 30 },
    } as unknown as AuswertungBasis
    render(<AuswertungenFinanzenV4 basis={mitLuecke} />)
    await screen.findByText('Finanz-Übersicht')
    // Kacheln: Einspeiseerlös und Netto über zwei von drei Monaten → gekennzeichnet; EV-Ersparnis und Netzbezug
    // (0 € in jedem Monat) tragen alle drei → ohne Kennzeichnung.
    expect(screen.getAllByText(/^unvollständig · /).length).toBe(2)
    expect(screen.getByText('vermiedener Netzbezug')).toBeInTheDocument()
    expect(screen.getByText('inkl. Grundpreis, historische Tarife')).toBeInTheDocument()
    // Ø je Monat teilt durch die Monate mit Wert: Einspeiseerlös 40 € / 2 = 20 €, Netto 80 € / 2 = 40 €,
    // EV-Ersparnis 60 € / 3 = 20 €, Netzbezug 0 € / 3 = 0 € (eine 0 ist ein Wert, kein «—»).
    const zelle = (titel: string) => screen.getByText(titel).nextElementSibling?.textContent
    expect(zelle('Ø Einspeiseerlös/Monat')).toBe('20 €unvollständig')
    expect(zelle('Ø Netto-Ertrag (PV)/Monat')).toBe('40 €unvollständig')
    expect(zelle('Ø EV-Ersparnis/Monat')).toBe('20 €')
    expect(zelle('Ø Netzbezug-Kosten/Monat')).toBe('0 €')
    expect(screen.getByText('Gesamt nach 3 Monaten:').nextElementSibling?.textContent).toBe('80 €unvollständig')
    cleanup()
    // Gegenprobe: kein Monat trägt den Erlös → «—», nie 0 €.
    const ohne = { ...mitLuecke, gefiltert: [monat(6, null, null)], daten: [monat(6, null, null)],
      stats: { ...basisMock.stats, anzahlMonate: 1 } } as unknown as AuswertungBasis
    render(<AuswertungenFinanzenV4 basis={ohne} />)
    await screen.findByText('Finanz-Übersicht')
    expect(screen.getByText('Ø Einspeiseerlös/Monat').nextElementSibling?.textContent).toBe('—')
    expect(screen.getByText('Gesamt nach 1 Monaten:').nextElementSibling?.textContent).toBe('—')
    expect(screen.queryAllByText(/^unvollständig/).length).toBe(0)
  })
})
