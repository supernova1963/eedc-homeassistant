import { describe, it, expect, vi, beforeEach } from 'vitest'

// API-Module mocken — der Adapter normalisiert nur deren Felder.
const getSpeicherDashboard = vi.fn()
const getWaermepumpeDashboard = vi.fn()
const getEAutoDashboard = vi.fn()
const getWallboxDashboard = vi.fn()
const getBalkonkraftwerkDashboard = vi.fn()
const getSonstigesDashboard = vi.fn()
const list = vi.fn()
const getUebersicht = vi.fn()
const getPVStringsGesamtlaufzeit = vi.fn()
const listAggregiert = vi.fn()

vi.mock('../api/investitionen', () => ({
  investitionenApi: {
    getSpeicherDashboard: (...a: unknown[]) => getSpeicherDashboard(...a),
    getWaermepumpeDashboard: (...a: unknown[]) => getWaermepumpeDashboard(...a),
    getEAutoDashboard: (...a: unknown[]) => getEAutoDashboard(...a),
    getWallboxDashboard: (...a: unknown[]) => getWallboxDashboard(...a),
    getBalkonkraftwerkDashboard: (...a: unknown[]) => getBalkonkraftwerkDashboard(...a),
    getSonstigesDashboard: (...a: unknown[]) => getSonstigesDashboard(...a),
    list: (...a: unknown[]) => list(...a),
  },
}))
vi.mock('../api/cockpit', () => ({ cockpitApi: {
  getUebersicht: (...a: unknown[]) => getUebersicht(...a),
  getPVStringsGesamtlaufzeit: (...a: unknown[]) => getPVStringsGesamtlaufzeit(...a),
} }))
vi.mock('../api/monatsdaten', () => ({ monatsdatenApi: { listAggregiert: (...a: unknown[]) => listAggregiert(...a) } }))

import { KOMPONENTEN_ADAPTER } from './komponentenAdapter'
import { verlaufTooltipWert } from './KomponentenVerlaufChart'
import { MONAT_KURZ } from '../lib'
import {
  PV_MODUL_TEILWEISE_VERTEILT_HINWEIS, PV_MODUL_VERTEILT_HERKUNFT, KWP_ANTEIL_GESCHAETZT, BKW_KWP_ANTEIL_HINWEIS,
  BKW_ABGETRETEN_HINWEIS,
} from '../lib/pvHerkunft'

const inv = (over = {}) => ({ id: 1, anlage_id: 1, typ: 'x', bezeichnung: 'Gerät A', aktiv: true, ...over })
const titles = (ks: { title: string }[]) => ks.map((k) => k.title)

beforeEach(() => {
  vi.clearAllMocks(); list.mockResolvedValue([]); listAggregiert.mockResolvedValue([])
  // Default: keine Pro-String-Antwort → `pvVerlauf` fällt auf die kWp-Zerlegung
  // zurück (Fallback-Pfad, siehe eigener Test).
  getPVStringsGesamtlaufzeit.mockResolvedValue(null)
})

/** Antwort von `/cockpit/pv-strings-gesamtlaufzeit` — nur die Felder, die
 *  `pvVerlauf` liest (Modul × Jahr + Herkunft). */
const pvStringsAntwort = (
  strings: { id: number; jahr: number; ist: number; quelle?: 'gemessen' | 'verteilt' | 'fehlt' }[],
  ist_quelle: 'gemessen' | 'verteilt' | 'fehlt' = 'gemessen',
) => ({
  ist_quelle,
  strings: strings.map((s) => ({
    investition_id: s.id,
    ist_quelle: s.quelle ?? ist_quelle,
    ist_gesamt_kwh: s.ist,
    jahreswerte: [{ jahr: s.jahr, ist_kwh: s.ist }],
  })),
})

describe('KOMPONENTEN_ADAPTER', () => {
  it('Speicher: D2-KPIs + Ladequellen-Aufteilung (PV/Netz aus Arbitrage)', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 312, effizienz_prozent: 90, ist_wirkungsgrad_prozent: 92,
        gesamt_entladung_kwh: 4100, gesamt_ladung_kwh: 4500, arbitrage_kwh: 500, ersparnis_euro: 286,
        // Päckchen BB: die Kacheln-Größen rechnet das Backend (Layer `speicher_bilanz`) — der Adapter liest sie.
        pv_ladung_kwh: 4000, verlust_kwh: 400 },
      monatsdaten: [
        { jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } },
        { jahr: 2025, monat: 10, verbrauch_daten: { ladung_kwh: 80, entladung_kwh: 70 } },
      ],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(titles(g.status)).toEqual(['Vollzyklen', 'Wirkungsgrad η', 'Durchsatz', 'Ersparnis'])
    // bevorzugt ist_wirkungsgrad_prozent (92) vor effizienz_prozent (90)
    expect(g.status[1].value).toBe('92')
    expect(g.aufteilung?.segmente.map((s) => [s.label, s.wert])).toEqual([['PV-Ladung', 4000], ['Netz-Ladung', 500]])
    // N-448: Der Speicher hat einen Registry-Eintrag (`komponentenAnalyse.tsx`) —
    // die Weiche in `KomponentenTypV4` nimmt IHN, der Adapter-Zweig wäre
    // unerreichbar. Er ist deshalb entfernt; die Substanz (chronologische
    // Sortierung, Keys) prüft jetzt die Wallbox-Probe darunter, die als
    // generischer Typ beide Zweige wirklich rendert.
    expect(g.verlauf).toBeUndefined()
    expect(g.vergleich).toBeUndefined()
  })

  it('Wallbox (generischer Typ): Verlauf chronologisch + Jahresvergleich', async () => {
    // Die Verlauf-/Vergleich-Substanz aus der Speicher-Probe, umgezogen auf den
    // Typ, der beide Zweige TATSÄCHLICH rendert (kein Registry-Eintrag, N-448).
    getWallboxDashboard.mockResolvedValue([{
      investition: inv({ typ: 'wallbox' }),
      zusammenfassung: {
        gesamt_heim_ladung_kwh: 180, pv_anteil_prozent: 60, gesamt_ladevorgaenge: 12,
        ersparnis_vs_extern_euro: 40, ladung_pv_kwh: 108, ladung_netz_kwh: 72,
      },
      monatsdaten: [
        { jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100 } },
        { jahr: 2025, monat: 10, verbrauch_daten: { ladung_kwh: 80 } },
      ],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.wallbox.fetch(1)
    expect(g.verlauf?.bars.map((b) => b.key)).toEqual(['heim'])
    expect(g.verlauf?.rows.map((r) => [r.name, r.heim])).toEqual([['Okt 25', 80], ['Nov 25', 100]])
    expect(g.vergleich?.label).toBe('Heimladung')
    expect(g.vergleich?.jahre).toEqual([{ jahr: 2025, summe: 180 }])
  })

  it('Speicher ① Kennzahlen-Strip + Degradations-/Durchsatz-Alarm + η-Alarm-Farbe', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 312, effizienz_prozent: 80, ist_wirkungsgrad_prozent: 80,
        param_wirkungsgrad_prozent: 90, eta_degradation_alarm: true, durchsatz_inkonsistent: true,
        gesamt_entladung_kwh: 4100, gesamt_ladung_kwh: 4500, zyklen_pro_monat: 26, arbitrage_kwh: 0, ersparnis_euro: 286,
        verlust_kwh: 400, pv_ladung_kwh: 4500 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    // η-Kachel rot bei Degradations-Alarm
    expect(g.status[1].color).toBe('red')
    // Kennzahlen-Strip: Ladung/Entladung gesamt, Zyklen/Monat, Verlust (Backend-Feld `verlust_kwh`)
    expect(titles(g.kennzahlen!.kpis)).toEqual(['Ladung gesamt', 'Entladung gesamt', 'Zyklen/Monat', 'Verlust'])
    expect(g.kennzahlen!.kpis[3].value).toBe('400')
    // Zwei Alarme (Degradation + Durchsatz-Invariante)
    expect(g.hinweise).toHaveLength(2)
    expect(g.hinweise!.every((h) => h.ton === 'warning')).toBe(true)
    // vollständig: kein Symbol an den Summen
    expect(g.kennzahlen!.kpis.map((x) => x.verweis)).toEqual([undefined, undefined, undefined, undefined])
  })

  it('Speicher: fehlt einem Monat Ladung oder Entladung — Wirkungsgrad, Verlust und Euro der Paar-Monate mit Symbol', async () => {
    // R-Q (Entscheid 22.12.2026): das Backend rechnet Wirkungsgrad, Verlust und Ersparnis über die Monate mit Ladung
    // UND Entladung; der gemessene Wirkungsgrad ist dann wie der HA-Sensor `null`, die Kachel zeigt den Wirkungsgrad
    // der Paar-Monate. Jeder dieser Werte trägt das Symbol des Befunds, der den Monat nennt; Zyklen/Monat das der
    // Entladung. Bis 21.12.2026 standen sie als «—».
    const ent = { code: 'md_geraet_entladung_fehlt', schwere: 'warning' as const, zeile: 'Speicher-Entladung fehlt: 06/2025 — siehe Daten-Checker.' }
    const zusammenfassung = { vollzyklen: 40, effizienz_prozent: 80, ist_wirkungsgrad_prozent: null,
      gesamt_entladung_kwh: 400, gesamt_ladung_kwh: 500, zyklen_pro_monat: 20, zyklen_monate: 2,
      arbitrage_faehig: true, arbitrage_kwh: 50, ersparnis_euro: 30, pv_anteil_euro: 25, arbitrage_gewinn_euro: 5,
      verlust_kwh: 100, pv_ladung_kwh: 450, unvollstaendig: true, datenlage_verweise: [ent] }
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }), zusammenfassung,
      monatsdaten: [{ jahr: 2025, monat: 6, verbrauch_daten: { ladung_kwh: 100 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    const md = 'md_geraet_entladung_fehlt'
    expect(g.status.map((x) => [x.value, x.verweis?.code])).toEqual([
      ['40', undefined], ['80', md], ['400', md], ['30', md]])
    expect(g.kennzahlen!.kpis.map((x) => [x.title, x.verweis?.code])).toEqual([
      ['Ladung gesamt', undefined], ['Entladung gesamt', md], ['Zyklen/Monat', md], ['Verlust', md]])
    expect(g.kennzahlen!.kpis.find((x) => x.title === 'Zyklen/Monat')!.berechnung).toBe('40,0 Vollzyklen ÷ 2 Monate')
    // Gegenprobe: kein Monat trägt beide Mengen — «—» ohne Symbol, keine Wirtschaftlichkeits-Aufstellung
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { ...zusammenfassung, effizienz_prozent: null, ersparnis_euro: null, pv_anteil_euro: null,
        arbitrage_gewinn_euro: null, verlust_kwh: null },
      monatsdaten: [{ jahr: 2025, monat: 6, verbrauch_daten: { ladung_kwh: 100 } }],
    }])
    const [leer] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(leer.status.map((x) => [x.value, x.verweis?.code])).toEqual([
      ['40', undefined], ['—', undefined], ['400', md], ['—', undefined]])
    expect(leer.kennzahlen!.kpis.find((x) => x.title === 'Verlust')!.verweis).toBeUndefined()
    expect(leer.sekundaer!.kpis.find((x) => x.title === 'Arbitrage-Gewinn')!.value).toBe('—')
    expect(leer.wirtschaftlichkeit).toBeUndefined()
  })

  // ── A6 (N-365): „Zyklen/Monat" nennt seinen Divisor ──────────────────────
  //
  // Die Kachel zeigte eine Division, deren zweite Zahl NIRGENDS auf der Seite
  // stand: „Anzahl Monate" ist keine Kachel, keine Zweitzeile, keine Kopfzeile.
  // `zyklen_monate` liegt fertig in derselben Antwort und ist DERSELBE Wert,
  // mit dem das Backend `zyklen_pro_monat` bildet (die Monate, deren Entladung
  // zählt; bis 22.12.2026 `anzahl_monate`) — deshalb nachgerüstet statt als
  // Ausnahme geführt.
  it('Speicher A6: Zyklen/Monat nennt Vollzyklen und Monate einzeln', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 99.2, zyklen_pro_monat: 12.4, zyklen_monate: 8,
        effizienz_prozent: 90, gesamt_entladung_kwh: 4100, gesamt_ladung_kwh: 4500,
        arbitrage_kwh: 0, ersparnis_euro: 286 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    const zyklen = g.kennzahlen!.kpis.find((k) => k.title === 'Zyklen/Monat')!
    expect(zyklen.value).toBe('12,4')
    expect(zyklen.formel).toBe('Vollzyklen ÷ Monate mit Entladung')
    expect(zyklen.berechnung).toBe('99,2 Vollzyklen ÷ 8 Monate')
  })

  it('Speicher A6: ohne Vollzyklen steht keine Rechnung da', async () => {
    // Zweite Regelhälfte: ohne gepflegte Kapazität sperrt das Backend
    // Vollzyklen UND Zyklen/Monat (N127/P4). Eine Rechnung aus „—" wäre
    // Rauschen — der Grund steht als Hinweis daneben.
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: null, zyklen_pro_monat: null, zyklen_monate: 8,
        kapazitaet_fehlt: true, effizienz_prozent: 90, gesamt_entladung_kwh: 4100,
        gesamt_ladung_kwh: 4500, arbitrage_kwh: 0, ersparnis_euro: 286 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    const zyklen = g.kennzahlen!.kpis.find((k) => k.title === 'Zyklen/Monat')!
    expect(zyklen.formel).toBe('Vollzyklen ÷ Monate mit Entladung')
    expect(zyklen.berechnung).toBeUndefined()
  })

  it('Speicher A6: EIN Monat heißt „Monat", nicht „Monate"', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 3, zyklen_pro_monat: 3, zyklen_monate: 1,
        effizienz_prozent: 90, gesamt_entladung_kwh: 100, gesamt_ladung_kwh: 110,
        arbitrage_kwh: 0, ersparnis_euro: 7 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(g.kennzahlen!.kpis.find((k) => k.title === 'Zyklen/Monat')!.berechnung)
      .toBe('3,0 Vollzyklen ÷ 1 Monat')
  })

  // ⚠ Radiocarbonat (T89667 #294): Der Satz nannte genau EINE Ursache
  // („möglicher Hinweis auf Speicher-Degradation"), obwohl eedc die Kopplung als
  // erhobenes Feld kennt (#351) und ihr Formular-Hint sagt, dass sie festlegt,
  // WO Ladung und Entladung gemessen werden. Bei AC-Kopplung liegt zwischen
  // beiden Zählern eine Wandlung mehr, sofern hausseitig gezählt wird — dann
  // beschreibt ein niedriger Wert die Messstelle, nicht den Speicher.
  // ⛔ Die Probe hält, dass es EIN Hinweis bleibt: kein zusätzlicher, kein
  // Feld-Hint (Entscheid Gernot 03.09.2026 — Hinweise vermehren sich nicht,
  // die Erklärung steht im Handbuch).
  it('Der η-Hinweis nennt bei AC-Kopplung die Wandlung, nicht nur Degradation', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      // Ohne gepflegte Kopplung und ohne Träger-Zuordnung löst eedc auf `ac` auf
      // — Radiocarbonats Lage (Victron MultiPlus II, eigenständiger Speicher).
      investition: inv({ typ: 'speicher', parameter: {}, parent_investition_id: null }),
      zusammenfassung: { vollzyklen: 312, effizienz_prozent: 79.1, ist_wirkungsgrad_prozent: 79.1,
        param_wirkungsgrad_prozent: 90, eta_degradation_alarm: true,
        gesamt_entladung_kwh: 4100, gesamt_ladung_kwh: 4500, zyklen_pro_monat: 26,
        arbitrage_kwh: 0, ersparnis_euro: 286 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(g.hinweise).toHaveLength(1)
    const text = g.hinweise![0].text
    // Die Zahlen bleiben, und der Handlungssatz bleibt.
    expect(text).toContain('79,1 %')
    expect(text).toContain('90,0 %')
    expect(text).toContain('Wert prüfen')
    // Neu: die Kopplung dieses Geräts wird genannt.
    expect(text).toContain('AC-Kopplung')
    // Und die Ausschließlichkeit ist weg — Degradation ist eine von mehreren
    // Ursachen, nicht mehr die einzige genannte.
    expect(text).not.toContain('möglicher Hinweis auf Speicher-Degradation')
  })

  it('Bei DC-Kopplung nennt derselbe Hinweis die Wandlung NICHT', async () => {
    // Gegenprobe: ein DC-gekoppelter Speicher hängt am Träger, zwischen den
    // Zählern liegt keine zusätzliche Wandlung — der AC-Satz wäre dort falsch.
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher', parameter: { kopplung: 'dc' }, parent_investition_id: 7 }),
      zusammenfassung: { vollzyklen: 312, effizienz_prozent: 79.1, ist_wirkungsgrad_prozent: 79.1,
        param_wirkungsgrad_prozent: 90, eta_degradation_alarm: true,
        gesamt_entladung_kwh: 4100, gesamt_ladung_kwh: 4500, zyklen_pro_monat: 26,
        arbitrage_kwh: 0, ersparnis_euro: 286 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    const text = g.hinweise![0].text
    expect(text).not.toContain('AC-Kopplung')
    expect(text).toContain('Speicher-Alterung')
  })

  it('#358: die Wirtschaftlichkeits-Posten sind disjunkt (kein doppelter Netz-Anteil)', async () => {
    // Vorher stand im PV-Posten die GESAMT-Ersparnis, daneben zusätzlich der
    // Arbitrage-Gewinn — die netzgeladene kWh war damit zweimal gutgeschrieben
    // und die Aufstellung summierte über die ausgewiesene Ersparnis hinaus.
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 8, effizienz_prozent: 80, arbitrage_faehig: true,
        gesamt_entladung_kwh: 400, gesamt_ladung_kwh: 500, arbitrage_kwh: 100,
        ersparnis_euro: 86.4, pv_anteil_euro: 70.4, arbitrage_gewinn_euro: 16 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_kwh: 100, entladung_kwh: 90 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    const posten = g.wirtschaftlichkeit!.posten
    expect(posten.map((p) => [p.label, p.euro])).toEqual([
      ['Eigenverbrauchs-Ersparnis', 70.4],
      ['Arbitrage-Gewinn', 16],
    ])
    // Die Invariante: Σ Posten = ausgewiesene Ersparnis.
    expect(posten.reduce((s, p) => s + (p.euro ?? 0), 0)).toBeCloseTo(86.4, 2)
  })

  it('Vergleich: Jahressummen über mehrere Jahre, chronologisch', async () => {
    // Gegenstand ist `jahresSummen`. Er lief bis zum 13.09.2026 über den
    // Speicher — dessen Zweig ist mit N-448 als unerreichbar entfallen; der
    // Helfer selbst ist unverändert und wird von der Wallbox real gerendert.
    getWallboxDashboard.mockResolvedValue([{
      investition: inv({ typ: 'wallbox' }),
      zusammenfassung: {
        gesamt_heim_ladung_kwh: 0, pv_anteil_prozent: 0, gesamt_ladevorgaenge: 0,
        ersparnis_vs_extern_euro: 0, ladung_pv_kwh: 0, ladung_netz_kwh: 0,
      },
      monatsdaten: [
        { jahr: 2024, monat: 6, verbrauch_daten: { ladung_kwh: 50 } },
        { jahr: 2025, monat: 1, verbrauch_daten: { ladung_kwh: 30 } },
        { jahr: 2025, monat: 2, verbrauch_daten: { ladung_kwh: 40 } },
      ],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.wallbox.fetch(1)
    expect(g.vergleich?.jahre).toEqual([{ jahr: 2024, summe: 50 }, { jahr: 2025, summe: 70 }])
  })

  it('Wallbox: PV-Anteil 0 ist «0 %», ohne Monat mit PV-Wert (null) «—» (N-878)', async () => {
    const z = (pv: number | null) => ({
      gesamt_heim_ladung_kwh: 100, pv_anteil_prozent: pv, gesamt_ladevorgaenge: 0,
      ersparnis_vs_extern_euro: 0, ladung_pv_kwh: 0, ladung_netz_kwh: 100,
    })
    for (const [pv, erwartet] of [[0, '0'], [null, '—']] as const) {
      getWallboxDashboard.mockResolvedValue([{ investition: inv({ typ: 'wallbox' }), zusammenfassung: z(pv), monatsdaten: [] }])
      const [g] = await KOMPONENTEN_ADAPTER.wallbox.fetch(1)
      expect(g.status[1].value).toBe(erwartet)
    }
  })

  it('Wärmepumpe: Arbeitszahl (Gesamt, N-882) + Heizung/Warmwasser-Aufteilung', async () => {
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.8, gesamt_waerme_kwh: 12400, gesamt_stromverbrauch_kwh: 3300,
        gesamt_heizenergie_kwh: 9400, gesamt_warmwasser_kwh: 3000, ersparnis_euro: 410, co2_ersparnis_kg: 2100 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { heizenergie_kwh: 800, warmwasser_kwh: 200 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    // N-882 (Fachregel WK-12): «Gesamt» heißt «Arbeitszahl», nie «JAZ»; die Park-ID bleibt `kpi:status-jaz`.
    expect(titles(g.status)).toEqual(['Arbeitszahl', 'Wärme erzeugt', 'Strom verbraucht', 'Ersparnis vs. Alternative'])
    expect(g.status[0].parkSchluessel).toBe('JAZ')
    expect(g.aufteilung?.segmente.map((s) => s.label)).toEqual(['Heizung', 'Warmwasser'])
    // CO₂-Ersparnis als eigene Kennzahl (IST-getreu)
    expect(titles(g.kennzahlen!.kpis)).toEqual(['CO₂-Ersparnis'])
    expect(g.kennzahlen!.kpis[0].value).toBe('2.100')
  })

  it('E-Auto: Ø-Verbrauch null → „—" statt 0 (nie 0 erfinden)', async () => {
    getEAutoDashboard.mockResolvedValue([{
      investition: inv({ typ: 'e-auto' }),
      zusammenfassung: { gesamt_km: 14200, durchschnitt_verbrauch_kwh_100km: null, pv_anteil_heim_prozent: 61,
        ersparnis_vs_benzin_euro: 1120, gesamt_ladung_kwh: 1000, ladung_pv_kwh: 600, ladung_netz_kwh: 300, ladung_extern_kwh: 100,
        co2_ersparnis_kg: 1850 },
      monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { ladung_pv_kwh: 60, ladung_netz_kwh: 30 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER['e-auto'].fetch(1)
    expect(g.status[1].value).toBe('—')
    expect(g.aufteilung?.segmente.map((s) => s.label)).toEqual(['PV', 'Netz', 'Extern'])
    expect(titles(g.kennzahlen!.kpis)).toEqual(['CO₂-Ersparnis'])
  })

  it('Sonstiges: kategorie wählt die richtige 4er-KPI-Reihe', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      zusammenfassung: { kategorie: 'verbraucher', beschreibung: 'Pool', gesamt_verbrauch_kwh: 320,
        pv_anteil_prozent: 72, kosten_netz_euro: 40, ersparnis_pv_euro: 96, sonderkosten_euro: 0 },
      monatsdaten: [],
      monatsreihe: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(titles(g.status)).toEqual(['Verbrauch', 'PV-Anteil', 'Netzkosten', 'PV-Ersparnis'])
    // Kategorie-Badge am Selektor; kein Sonderkosten-Alert bei 0
    expect(g.selektorBadge).toBe('Verbraucher')
    expect(g.hinweise).toBeUndefined()
  })

  it('Sonstiges: Sonderkosten>0 → Warn-Hinweis; Erzeuger-Badge', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      zusammenfassung: { kategorie: 'erzeuger', beschreibung: 'BHKW', gesamt_erzeugung_kwh: 500,
        eigenverbrauch_quote_prozent: 80, gesamt_ersparnis_euro: 120, co2_ersparnis_kg: 200, sonderkosten_euro: 75 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(g.selektorBadge).toBe('Erzeuger')
    expect(g.hinweise).toHaveLength(1)
    expect(g.hinweise![0].text).toContain('Sonderkosten')
  })

  it('Sonstiges-Zähler (#377): Verlauf beschriftet jeden Monat mit seinem eigenen Namen (N-648)', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      zusammenfassung: { kategorie: 'zaehler', einheit: 'm³', stand_ende: 1200, differenz: 30,
        monatsverbrauch: [
          { jahr: 2026, monat: 1, verbrauch: 12 },
          { jahr: 2026, monat: 6, verbrauch: 3 },
          { jahr: 2026, monat: 12, verbrauch: 15 },
        ] },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(g.verlauf?.rows.map((r) => r.name)).toEqual([
      `${MONAT_KURZ[1]} 26`, `${MONAT_KURZ[6]} 26`, `${MONAT_KURZ[12]} 26`,
    ])
    expect(g.verlauf?.rows.map((r) => r.verbrauch)).toEqual([12, 3, 15])
  })

  it('PV-Anlage: cockpit-Übersicht + EV/Einspeisung-Summe aus aggregierten Monaten', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 9.8, pv_erzeugung_kwh: 38200,
      spezifischer_ertrag_kwh_kwp: 1040, eigenverbrauch_quote_prozent: 54 })
    listAggregiert.mockResolvedValue([
      { eigenverbrauch_kwh: 100, einspeisung_kwh: 200 }, { eigenverbrauch_kwh: 150, einspeisung_kwh: 50 },
    ])
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(titles(g.status)).toEqual(['Anlagenleistung', 'Gesamterzeugung', 'Spez. Ertrag', 'Eigenverbrauch'])
    expect(g.aufteilung?.segmente.map((s) => [s.label, s.wert])).toEqual([['Eigenverbrauch', 250], ['Einspeisung', 250]])
    // Handgriff Nr. 44a: der spezifische Ertrag ist ein hochgerechneter Jahreswert und sagt es.
    const spez = g.status.find((s) => s.title === 'Spez. Ertrag')
    expect(spez?.subtitle).toBe('hochgerechnet aufs Jahr')
  })

  /** Fixture-Muster aus `backend/tests/test_aggregiert_kwp_verteilung.py`:
   *  6/4 kWp, gemessen 700/300 gegen kWp-Anteil 600/400. Der Kontrast ist das
   *  Regressions-Gate — fällt jemand auf die kWp-Zerlegung zurück, steht hier 600.
   *
   *  Beide kWp-Felder gesetzt, weil die echte Antwort beide trägt (A26/N106):
   *  `leistung_kwp` = Rohspalte für Formulare, `leistung_kwp_effektiv` = der
   *  Wert, den Anzeige und Rechnung lesen. Der #229-Fall (nur `_effektiv`
   *  gefüllt) hat einen eigenen Test weiter unten. */
  const zweiModule = () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10 })
    list.mockResolvedValue([
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', leistung_kwp: 6, leistung_kwp_effektiv: 6 }),
      inv({ id: 12, typ: 'pv-module', bezeichnung: 'Nord', leistung_kwp: 4, leistung_kwp_effektiv: 4 }),
    ])
    listAggregiert.mockResolvedValue([
      { jahr: 2025, pv_erzeugung_kwh: 1000, eigenverbrauch_kwh: 400, einspeisung_kwh: 600 },
    ])
  }

  it('PV ④ Verlauf: die Wandlungsverluste-Zeile kommt aus der Übersicht (E4b) — nur mit Wert > 0', async () => {
    zweiModule()
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10, wandlungsverluste_kwh: 36, wandlungsverluste_prozent: 36 / 630 * 100 })
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.zeile?.text).toBe('Wandlungsverluste 36,0 kWh (5,7 %)')
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10, wandlungsverluste_kwh: null, wandlungsverluste_prozent: null })
    const [ohne] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(ohne.verlauf?.zeile).toBeNull()
  })

  it('PV ④ Verlauf: Modul-Balken sind GEMESSEN (700/300), nicht kWp-verteilt (600/400) — A4/b2', async () => {
    zweiModule()
    getPVStringsGesamtlaufzeit.mockResolvedValue(
      pvStringsAntwort([{ id: 11, jahr: 2025, ist: 700 }, { id: 12, jahr: 2025, ist: 300 }]))
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.rows[0]).toMatchObject({ name: '2025', m11: 700, m12: 300 })
    const erzeugung = g.verlauf?.verteilungen?.find((v) => v.titel === 'Erzeugung nach Modul')
    expect(erzeugung?.segmente.map((s) => s.wert)).toEqual([700, 300])
    // Gemessen ⇒ KEINE Kennzeichnung (weder am Chart-Kopf noch am Balken)
    expect(g.verlauf?.herkunft).toBeUndefined()
    expect(erzeugung?.herkunft).toBeUndefined()
  })

  it('PV ④ Verlauf: ein Jahr ohne Wert des Moduls trägt keinen Schlüssel (kein «0 kWh»), eine gemessene 0 bleibt 0', async () => {
    zweiModule()
    listAggregiert.mockResolvedValue([
      { jahr: 2024, pv_erzeugung_kwh: 800, eigenverbrauch_kwh: 300, einspeisung_kwh: 500 },
      { jahr: 2025, pv_erzeugung_kwh: 1000, eigenverbrauch_kwh: 400, einspeisung_kwh: 600 },
    ])
    getPVStringsGesamtlaufzeit.mockResolvedValue({
      ist_quelle: 'gemessen',
      strings: [
        { investition_id: 11, ist_quelle: 'gemessen', ist_gesamt_kwh: 1500,
          jahreswerte: [{ jahr: 2024, ist_kwh: 800 }, { jahr: 2025, ist_kwh: 700 }] },
        // Nord: 2024 ohne Wert (null), 2025 gemessen 0.
        { investition_id: 12, ist_quelle: 'gemessen', ist_gesamt_kwh: 0,
          jahreswerte: [{ jahr: 2024, ist_kwh: null }, { jahr: 2025, ist_kwh: 0 }] },
      ],
    })
    let [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    const [r24, r25] = g.verlauf!.rows
    expect(r24).toMatchObject({ name: '2024', m11: 800 })
    expect('m12' in r24).toBe(false)
    expect(r25).toMatchObject({ name: '2025', m11: 700, m12: 0 })
    // Verteilungsbalken: die gemessene Summe 0 bleibt 0; ein String ohne Jahr mit Wert hat keine Summe (null ⇒ «—»).
    const summen = () => g.verlauf?.verteilungen?.find((v) => v.titel === 'Erzeugung nach Modul')?.segmente.map((s) => s.wert)
    expect(summen()).toEqual([1500, 0])
    getPVStringsGesamtlaufzeit.mockResolvedValue({
      ist_quelle: 'gemessen',
      strings: [
        { investition_id: 11, ist_quelle: 'gemessen', ist_gesamt_kwh: 1500,
          jahreswerte: [{ jahr: 2024, ist_kwh: 800 }, { jahr: 2025, ist_kwh: 700 }] },
        { investition_id: 12, ist_quelle: 'fehlt', ist_gesamt_kwh: null,
          jahreswerte: [{ jahr: 2024, ist_kwh: null }, { jahr: 2025, ist_kwh: null }] },
      ],
    })
    ;[g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(summen()).toEqual([1500, null])
  })

  it('PV ④ Verlauf: quelle = verteilt ⇒ Werte vom Endpoint MIT Kennzeichnung (A4/b2)', async () => {
    zweiModule()
    getPVStringsGesamtlaufzeit.mockResolvedValue(
      pvStringsAntwort([{ id: 11, jahr: 2025, ist: 600 }, { id: 12, jahr: 2025, ist: 400 }], 'verteilt'))
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.rows[0]).toMatchObject({ name: '2025', m11: 600, m12: 400 })
    // Stelle 1: Chart-Kopf (Modul-Stapel)
    expect(g.verlauf?.herkunft?.zustand).toBe('geschaetzt')
    expect(g.verlauf?.herkunft?.quelleLabel).toBe('kWp-Anteil')
    expect(g.verlauf?.herkunft?.hinweis).toContain('anteilig nach kWp')
    // Stelle 2: Verteilungsbalken — gleiche Aussage, ohne doppeltes Bezugs-Label
    const erzeugung = g.verlauf?.verteilungen?.find((v) => v.titel === 'Erzeugung nach Modul')
    expect(erzeugung?.herkunft?.hinweis).toBe(g.verlauf?.herkunft?.hinweis)
    expect(erzeugung?.herkunft?.bezug).toBeUndefined()
    // Die gemessene Verwendungs-Aufteilung daneben bleibt UNgekennzeichnet
    const verwendung = g.verlauf?.verteilungen?.find((v) => v.titel === 'Verwendung der Erzeugung')
    expect(verwendung?.herkunft).toBeUndefined()
  })

  it('PV ④ Verlauf: Mischfall (ein String gemessen, einer verteilt) ⇒ Kennzeichnung mit dem Teilweise-Satz (N-653)', async () => {
    zweiModule()
    getPVStringsGesamtlaufzeit.mockResolvedValue(pvStringsAntwort([
      { id: 11, jahr: 2025, ist: 700, quelle: 'gemessen' },
      { id: 12, jahr: 2025, ist: 300, quelle: 'verteilt' },
    ], 'verteilt'))
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.herkunft?.zustand).toBe('geschaetzt')
    expect(g.verlauf?.herkunft?.hinweis).toBe(PV_MODUL_TEILWEISE_VERTEILT_HINWEIS)
    const erzeugung = g.verlauf?.verteilungen?.find((v) => v.titel === 'Erzeugung nach Modul')
    expect(erzeugung?.herkunft?.hinweis).toBe(PV_MODUL_TEILWEISE_VERTEILT_HINWEIS)
    // Gegenprobe: alles verteilt behält den bisherigen Satz
    getPVStringsGesamtlaufzeit.mockResolvedValue(pvStringsAntwort(
      [{ id: 11, jahr: 2025, ist: 600 }, { id: 12, jahr: 2025, ist: 400 }], 'verteilt'))
    const [alle] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(alle.verlauf?.herkunft?.hinweis).toBe(PV_MODUL_VERTEILT_HERKUNFT.hinweis)
  })

  it('PV ④ Verlauf: ohne String-Antwort bleibt die kWp-Zerlegung als Fallback (gekennzeichnet)', async () => {
    zweiModule()
    getPVStringsGesamtlaufzeit.mockResolvedValue(null)   // Endpoint-Ausfall
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.rows[0]).toMatchObject({ name: '2025', m11: 600, m12: 400 })
    expect(g.verlauf?.herkunft?.zustand).toBe('geschaetzt')
  })

  /** #229 an der API-Grenze (A26/N106): die Nennleistung des Süd-Moduls steht
   *  NUR im `parameter`-JSON, die Rohspalte ist leer. Auf der Rohspalte gerechnet
   *  wäre totalKwp = 4 → Süd bekäme 0 und Nord die vollen 1000 kWh. */
  it('PV ④ Verlauf: kWp-Fallback nutzt die EFFEKTIVE Nennleistung (#229) — A26/N106', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10 })
    list.mockResolvedValue([
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', parameter: { kwp: 6 }, leistung_kwp_effektiv: 6 }),
      inv({ id: 12, typ: 'pv-module', bezeichnung: 'Nord', leistung_kwp: 4, leistung_kwp_effektiv: 4 }),
    ])
    listAggregiert.mockResolvedValue([
      { jahr: 2025, pv_erzeugung_kwh: 1000, eigenverbrauch_kwh: 400, einspeisung_kwh: 600 },
    ])
    getPVStringsGesamtlaufzeit.mockResolvedValue(null)   // Not-Fallback greift

    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)

    // 600/400 nach 6/4 kWp — NICHT 0/1000, wie es die Rohspalte ergäbe.
    expect(g.verlauf?.rows[0]).toMatchObject({ name: '2025', m11: 600, m12: 400 })
  })

  it('PV ④ Verlauf: reine PV-Anlage bekommt KEINE toten Zusatz-Erzeuger-Balken', async () => {
    zweiModule()
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.verlauf?.bars.map((b) => b.key)).toEqual(['m11', 'm12', 'direkt', 'sladung', 'einsp'])
    expect(g.verlauf?.verteilungen?.[0].titel).toBe('Erzeugung nach Modul')
  })

  /** A15/N43: 1000 kWh Module + 200 BKW + 300 BHKW = 1500 hinter dem Hauszähler.
   *  Genau aus dieser Bilanz rechnet das Backend den Direktverbrauch
   *  (1500 − 600 Einspeisung − 300 Speicherladung = 600), also muss der
   *  Erzeugungs-Stapel dieselben 1500 zeigen. `eigenverbrauch_kwh` = 900 enthält
   *  zusätzlich 50 kWh V2H — der alte Weg (EV − Entladung) hätte 650 statt 600
   *  Direktverbrauch ergeben und die Verwendung über die Erzeugung gehoben. */
  const mitBkwUndBhkw = () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10 })
    list.mockResolvedValue([
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', leistung_kwp: 6, leistung_kwp_effektiv: 6 }),
      inv({ id: 12, typ: 'pv-module', bezeichnung: 'Nord', leistung_kwp: 4, leistung_kwp_effektiv: 4 }),
    ])
    listAggregiert.mockResolvedValue([{
      jahr: 2025, pv_erzeugung_kwh: 1200, pv_module_kwh: 1000, bkw_kwh: 200,
      sonstige_erzeugung_kwh: 300, direktverbrauch_kwh: 600, eigenverbrauch_kwh: 900,
      speicher_ladung_kwh: 300, speicher_entladung_kwh: 250, einspeisung_kwh: 600,
    }])
  }

  it('PV ④ Verlauf: Erzeugungs- und Verwendungs-Stapel sind summengleich (BKW + BHKW) — A15/N43', async () => {
    mitBkwUndBhkw()
    getPVStringsGesamtlaufzeit.mockResolvedValue(
      pvStringsAntwort([{ id: 11, jahr: 2025, ist: 700 }, { id: 12, jahr: 2025, ist: 300 }]))
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    const row = g.verlauf!.rows[0]
    const stapelSumme = (stapel: string) => g.verlauf!.bars
      .filter((b) => b.stapel === stapel)
      .reduce((s, b) => s + (row[b.key] as number), 0)
    expect(row).toMatchObject({ name: '2025', m11: 700, m12: 300, bkw: 200, sonstErz: 300, direkt: 600 })
    expect(stapelSumme('erz')).toBe(1500)
    expect(stapelSumme('verw')).toBe(1500)

    // Gleiche Summengleichheit im %-Aufteilungs-Balken darunter
    const erzeugung = g.verlauf!.verteilungen!.find((v) => v.titel === 'Erzeugung nach Quelle')!
    const verwendung = g.verlauf!.verteilungen!.find((v) => v.titel === 'Verwendung der Erzeugung')!
    expect(erzeugung.segmente.map((s) => [s.label, s.wert])).toEqual([
      ['Süd', 700], ['Nord', 300], ['Balkonkraftwerk', 200], ['Sonstige Erzeuger', 300],
    ])
    const summe = (segmente: { wert?: number | null }[]) => segmente.reduce((s, x) => s + (x.wert ?? 0), 0)
    expect(summe(erzeugung.segmente)).toBe(1500)
    expect(summe(verwendung.segmente)).toBe(1500)
  })

  /** N-621: Anlagenwert 1000, Strings 550 + 380 gemessen, Balkonkraftwerk ohne eigenen Wert. Der Anteil (70) steckt im
   *  `bkw_kwh` der Antwort (davon `bkw_aus_anlagenwert_kwh` 70); `pv_module_kwh` trägt nur die Module. Bis zur
   *  Nachmessung fehlte er im Erzeugungs-Stapel (930 gegen 1000 in der Verwendung). */
  const f5Zeile = (over = {}) => ({
    jahr: 2025, pv_erzeugung_kwh: 1000, pv_module_kwh: 930, bkw_kwh: 70, bkw_aus_anlagenwert_kwh: 70,
    sonstige_erzeugung_kwh: 0, direktverbrauch_kwh: 600, eigenverbrauch_kwh: 600,
    speicher_ladung_kwh: 0, speicher_entladung_kwh: 0, einspeisung_kwh: 400, ...over,
  })
  const stapel = (g: Awaited<ReturnType<typeof KOMPONENTEN_ADAPTER['pv-module']['fetch']>>[number]) => {
    const row = g.verlauf!.rows[0]
    const summe = (s: string) => g.verlauf!.bars.filter((b) => b.stapel === s).reduce((a, b) => a + (row[b.key] as number), 0)
    return { row, erz: summe('erz'), verw: summe('verw') }
  }

  it('PV ④ Verlauf: BKW ohne eigenen Wert — sein Anteil am Anlagenwert steht im BKW-Segment, Stapel summengleich (N-621)', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10.8 })
    list.mockResolvedValue([
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', leistung_kwp: 6, leistung_kwp_effektiv: 6 }),
      inv({ id: 12, typ: 'pv-module', bezeichnung: 'West', leistung_kwp: 4, leistung_kwp_effektiv: 4 }),
    ])
    listAggregiert.mockResolvedValue([f5Zeile()])
    getPVStringsGesamtlaufzeit.mockResolvedValue(
      pvStringsAntwort([{ id: 11, jahr: 2025, ist: 550 }, { id: 12, jahr: 2025, ist: 380 }]))
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    const { row, erz, verw } = stapel(g)
    expect(row).toMatchObject({ m11: 550, m12: 380, bkw: 70 })
    expect(erz).toBe(1000)
    expect(verw).toBe(1000)
    // Fachentscheid Master: das BKW-Segment nennt im Tooltip, wie viel davon geschätzt ist.
    expect(row.bkwGeschaetzt).toBe(70)
    const bkwBar = g.verlauf!.bars.find((b) => b.key === 'bkw')!
    expect(bkwBar.davonGeschaetzt).toBe('bkwGeschaetzt')
    expect(verlaufTooltipWert(g.verlauf!.bars, 'kWh')(70, bkwBar.label, row))
      .toBe('70 kWh · davon geschätzt (kWp-Anteil): 70 kWh')
  })

  it('PV ④ Verlauf: ein BKW mit eigenem Wert und ohne Anteil bekommt keinen Zusatz (N-621)', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10.8 })
    list.mockResolvedValue([inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', leistung_kwp: 6, leistung_kwp_effektiv: 6 })])
    listAggregiert.mockResolvedValue([f5Zeile({ pv_module_kwh: 930, bkw_kwh: 45, bkw_aus_anlagenwert_kwh: 0 })])
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    const row = g.verlauf!.rows[0]
    expect(row.bkwGeschaetzt).toBeUndefined()
    const bkwBar = g.verlauf!.bars.find((b) => b.key === 'bkw')!
    expect(verlaufTooltipWert(g.verlauf!.bars, 'kWh')(45, bkwBar.label, row)).toBe('45 kWh')
  })

  it('PV ④ Verlauf: kWp-Fallback verteilt nur die Module, der BKW-Anteil bleibt beim BKW (F5b, N-621)', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10.8 })
    list.mockResolvedValue([
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Süd', leistung_kwp: 6, leistung_kwp_effektiv: 6 }),
      inv({ id: 12, typ: 'pv-module', bezeichnung: 'West', leistung_kwp: 4, leistung_kwp_effektiv: 4 }),
    ])
    // F5b: Süd 550 gemessen, West und BKW ohne Wert ⇒ Module 925, BKW-Anteil 75.
    listAggregiert.mockResolvedValue([f5Zeile({ pv_module_kwh: 925, bkw_kwh: 75, bkw_aus_anlagenwert_kwh: 75 })])
    getPVStringsGesamtlaufzeit.mockResolvedValue(null)
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    const { row, erz, verw } = stapel(g)
    expect(row).toMatchObject({ m11: 555, m12: 370, bkw: 75 })
    expect(erz).toBe(1000)
    expect(verw).toBe(1000)
  })

  it('PV ④ Verlauf: kWp-Fallback verteilt nur die Modul-Erzeugung, nicht das BKW — A15/N43', async () => {
    mitBkwUndBhkw()
    getPVStringsGesamtlaufzeit.mockResolvedValue(null)   // Endpoint-Ausfall
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    // 1000 (pv_module_kwh) nach 6/4 kWp — NICHT 1200 (inkl. BKW → 720/480),
    // sonst zählte das BKW doppelt (eigenes Segment + Mitverteilung).
    expect(g.verlauf?.rows[0]).toMatchObject({ name: '2025', m11: 600, m12: 400, bkw: 200 })
    const erzeugung = g.verlauf!.verteilungen!.find((v) => v.titel === 'Erzeugung nach Quelle')!
    expect(erzeugung.segmente.reduce((s, x) => s + (x.wert ?? 0), 0)).toBe(1500)
  })
})

describe('KOMPONENTEN_ADAPTER — spezifische Blöcke (Inc. 3b)', () => {
  it('PV ② Topologie: WR→Module/Speicher via parent + Orphan, nur aktiv', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10 })
    list.mockResolvedValue([
      inv({ id: 10, typ: 'wechselrichter', bezeichnung: 'WR Süd', parameter: { max_leistung_kw: 8 } }),
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Dach Süd', parent_investition_id: 10, leistung_kwp: 6, leistung_kwp_effektiv: 6, ausrichtung: 'Süd' }),
      inv({ id: 12, typ: 'speicher', bezeichnung: 'DC-Speicher', parent_investition_id: 10, parameter: { kapazitaet_kwh: 10 } }),
      inv({ id: 13, typ: 'pv-module', bezeichnung: 'Garage (verwaist)' }), // ohne parent → Orphan
      inv({ id: 14, typ: 'pv-module', bezeichnung: 'inaktiv', parent_investition_id: 10, aktiv: false }), // raus
    ])
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.struktur?.art).toBe('topologie')
    if (g.struktur?.art !== 'topologie') throw new Error('topologie erwartet')
    expect(g.struktur.wr).toHaveLength(1)
    expect(g.struktur.wr[0].label).toBe('WR Süd')
    expect(g.struktur.wr[0].detail).toBe('8,0 kW')
    expect(g.struktur.wr[0].module.map((m) => m.label)).toEqual(['Dach Süd'])
    expect(g.struktur.wr[0].module[0].detail).toBe('6,0 kWp · Süd')
    expect(g.struktur.wr[0].speicher.map((s) => s.label)).toEqual(['DC-Speicher'])
    expect(g.struktur.orphanModule.map((m) => m.label)).toEqual(['Garage (verwaist)']) // inaktiv NICHT dabei
    // PV: verknüpfte Investitionen für den Einstellungen-Block (aktiv, ohne inaktiv)
    expect(g.verknuepfteInvs?.map((i) => i.id).sort()).toEqual([10, 11, 12, 13])
  })

  it('PV ② Topologie: kWp-Detail kommt aus dem effektiven Feld (#229) — A26/N106', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10 })
    list.mockResolvedValue([
      // Rohspalte leer, kWp nur im parameter-JSON — vor A26 stand hier nur „Süd".
      inv({ id: 11, typ: 'pv-module', bezeichnung: 'Dach Süd', parameter: { kwp: 8.4 },
        leistung_kwp_effektiv: 8.4, ausrichtung: 'Süd' }),
    ])

    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)

    if (g.struktur?.art !== 'topologie') throw new Error('topologie erwartet')
    expect(g.struktur.orphanModule[0].detail).toBe('8,4 kWp · Süd')
  })

  it('Speicher ① Arbitrage-Sekundär (nur wenn fähig+Netzladung) + ② Kopplungs-Referenz', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ id: 5, typ: 'speicher', parent_investition_id: 10 }),
      zusammenfassung: { vollzyklen: 100, effizienz_prozent: 90, gesamt_entladung_kwh: 1000, gesamt_ladung_kwh: 1000,
        ersparnis_euro: 100, arbitrage_faehig: true, arbitrage_kwh: 200, arbitrage_avg_preis_cent: 12, arbitrage_gewinn_euro: 30,
        // Päckchen BB: Menge × Ø-Ladepreis im Backend (`netzladung_kosten_euro`).
        netzladung_kosten_euro: 24, verlust_kwh: 0, pv_ladung_kwh: 800 },
      monatsdaten: [],
    }])
    list.mockResolvedValue([inv({ id: 10, typ: 'wechselrichter', bezeichnung: 'WR Nord' })])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(g.sekundaer?.titel).toBe('Arbitrage (Netzladung)')
    // R16-D-i: KPI „Anteil an Ladung" entfernt (redundant zum Balken „Ladung nach Quelle").
    expect(titles(g.sekundaer!.kpis)).toEqual(['Netzladung', 'Ø Ladepreis', 'Netzladung-Kosten', 'Arbitrage-Gewinn'])
    // R15-5a: Kosten = 200 kWh × 12 ct ÷ 100 = 24 € (Backend) — reiner Ausweis (in Netzbezug-Kosten enthalten)
    const kosten = g.sekundaer!.kpis.find((x) => x.title === 'Netzladung-Kosten')!
    expect(kosten.value).toBe('24,00')
    expect(kosten.subtitle).toContain('enthalten')
    expect(g.struktur?.art).toBe('referenz')
    if (g.struktur?.art !== 'referenz') throw new Error('referenz erwartet')
    // Der Wechselrichter-Name ist der WERT der Zeile; als Label steht dort
    // „Zuordnung", nicht mehr „DC-gekoppelt" — eedc kennt kein Kopplungs-Feld,
    // und ein AC-Speicher am Hybrid-WR wäre so falsch beschriftet worden
    // (JayJay, Forum v4.0.0).
    expect(g.struktur.zeilen[0].label).toBe('Zuordnung')
    expect(g.struktur.zeilen[0].wert).toBe('WR Nord')
    expect(g.struktur.zeilen[0].hinweis).not.toContain('DC-gekoppelt')
    // #351: die Kopplung steht in einer EIGENEN Zeile. Ohne gepflegtes Feld
    // wird sie aus der Zuordnung abgeleitet — und sagt das auch.
    expect(g.struktur.zeilen[1].label).toBe('Kopplung')
    expect(g.struktur.zeilen[1].wert).toBe('DC-gekoppelt')
    expect(g.struktur.zeilen[1].hinweis).toContain('abgeleitet')
  })

  it('Speicher ohne Wechselrichter: „Eigenständig" statt Fehlerzustand', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ id: 5, typ: 'speicher', parent_investition_id: undefined }),
      zusammenfassung: { vollzyklen: 100, effizienz_prozent: 90, gesamt_entladung_kwh: 1000,
        gesamt_ladung_kwh: 1000, ersparnis_euro: 100, arbitrage_faehig: false },
      monatsdaten: [],
    }])
    list.mockResolvedValue([])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    if (g.struktur?.art !== 'referenz') throw new Error('referenz erwartet')
    expect(g.struktur.zeilen[0].wert).toBe('Eigenständig')
    // #351: die Zuordnungs-Zeile sagt seither NICHTS mehr über die Kopplung —
    // sie ist die Struktur-Information. Die Bauform steht daneben.
    expect(g.struktur.zeilen[0].hinweis).not.toContain('gekoppelt')
    expect(g.struktur.zeilen[1].wert).toBe('AC-gekoppelt')
  })

  it('#351 Speicher: gepflegte Kopplung schlägt die Ableitung aus der Zuordnung', async () => {
    // Der Fall aus JayJays Meldung: AC-Speicher an einem Hybrid-Wechselrichter.
    // Zugeordnet (⇒ Ableitung wäre DC), gepflegt ist aber „ac".
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ id: 5, typ: 'speicher', parent_investition_id: 10, parameter: { kopplung: 'ac' } }),
      zusammenfassung: { vollzyklen: 100, effizienz_prozent: 90, gesamt_entladung_kwh: 1000,
        gesamt_ladung_kwh: 1000, ersparnis_euro: 100, arbitrage_faehig: false },
      monatsdaten: [],
    }])
    list.mockResolvedValue([inv({ id: 10, typ: 'wechselrichter', bezeichnung: 'Hybrid-WR' })])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    if (g.struktur?.art !== 'referenz') throw new Error('referenz erwartet')
    // Die Zuordnung bleibt bestehen — die Wirtschaftlichkeit rechnet weiter als
    // Teil des PV-Systems. Nur die Bauform ist eine andere.
    expect(g.struktur.zeilen[0].wert).toBe('Hybrid-WR')
    expect(g.struktur.zeilen[1].wert).toBe('AC-gekoppelt')
    expect(g.struktur.zeilen[1].hinweis).not.toContain('abgeleitet')
  })

  it('Speicher: keine Arbitrage-Sekundär wenn nicht fähig', async () => {
    getSpeicherDashboard.mockResolvedValue([{
      investition: inv({ id: 5, typ: 'speicher' }),
      zusammenfassung: { vollzyklen: 100, effizienz_prozent: 90, gesamt_entladung_kwh: 1000, gesamt_ladung_kwh: 1000,
        ersparnis_euro: 100, arbitrage_faehig: false, arbitrage_kwh: 0, arbitrage_gewinn_euro: 0 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.speicher.fetch(1)
    expect(g.sekundaer).toBeUndefined()
    expect(g.struktur?.art).toBe('referenz') // eigenständig
  })

  it('WP ① Sekundär: getrennte Arbeitszahlen + #238 nur wenn gepflegt', async () => {
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.8, gesamt_waerme_kwh: 100, gesamt_stromverbrauch_kwh: 30,
        gesamt_heizenergie_kwh: 80, gesamt_warmwasser_kwh: 20, ersparnis_euro: 100,
        // W-4 (26.08.): hieß bis dahin `cop_heizen`/`cop_warmwasser`. Der
        // ANZEIGEname war schon vorher „JAZ …" — nur das Feld hinkte hinterher.
        jaz_heizen: 4.1, jaz_warmwasser: 2.9, kompressor_starts_summe_erfasst: 1234, kompressor_starts_gesamt: 5678,
        betriebsstunden_summe_erfasst: 900, oe_laufzeit_pro_start_h: 0.73 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(titles(g.sekundaer!.kpis)).toEqual(['Arbeitszahl Heizen', 'Arbeitszahl Warmwasser', 'Kompressor-Starts', 'Betriebsstunden', 'Ø Laufzeit/Start'])
    expect(g.sekundaer!.titel).toBe('Betrieb & getrennte Arbeitszahlen')
    // Die Park-IDs der umbenannten Kacheln bleiben (`kpi:status-sekundaer-jaz-heizen` …).
    expect(g.sekundaer!.kpis.slice(0, 2).map((k) => k.parkSchluessel)).toEqual(['JAZ Heizen', 'JAZ Warmwasser'])
    // Lab rc13 (28.10.2026): Laufzeit als Dauer, nicht «0,73 h».
    const laufzeit = g.sekundaer!.kpis.find((x) => x.title === 'Ø Laufzeit/Start')!
    expect([laufzeit.value, laufzeit.unit]).toEqual(['44 min', undefined])
    // starts_pro_betriebsstunde fehlt → KPI nicht da
    expect(titles(g.sekundaer!.kpis)).not.toContain('Starts/Betriebsstunde')
  })

  it('WP ① W-4: gesperrte Arbeitszahl je Funktion zeigt „—" MIT Grund statt zu verschwinden', async () => {
    // **S3.** Bis 26.08.2026 lieferte das Backend hier eine 0 — „Arbeitszahl
    // null" statt „unbekannt" (ADR-002/P4). Jetzt kommt `null` plus Grund, und
    // die Kachel bleibt: ein erklärtes „—" sagt mehr als eine fehlende Kachel.
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.8, gesamt_waerme_kwh: 100, gesamt_stromverbrauch_kwh: 30,
        gesamt_heizenergie_kwh: 80, gesamt_warmwasser_kwh: 20, ersparnis_euro: 100,
        jaz_heizen: null, jaz_heizen_grund: 'Ein weiterer Verbraucher auf dem WP-Zähler (z. B. Heizstab)',
        jaz_warmwasser: null, jaz_warmwasser_grund: 'Ein weiterer Verbraucher auf dem WP-Zähler (z. B. Heizstab)' },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(titles(g.sekundaer!.kpis)).toEqual(['Arbeitszahl Heizen', 'Arbeitszahl Warmwasser'])
    expect(g.sekundaer!.kpis[0].value).toBe('—')
    expect(g.sekundaer!.kpis[0].subtitle).toBe('Ein weiterer Verbraucher auf dem WP-Zähler (z. B. Heizstab)')
  })

  it('WP B3/H-2: geschätzte Wärme trägt ihre Herkunft, Ersparnis und CO₂ den Vorbehalt', async () => {
    // F2b — der häufigste Fall: Gesamtstrom plus angenommener JAZ-Vorschlag. Bis
    // B3 (05.09.2026) stand die Wärme als nackte Zahl neben gemessenen; nur die
    // gesperrte JAZ verriet es (SOLL §3.3 Hub-Zeile, §6 Präzisierung).
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: null, durchschnitt_cop_grund: 'Wärme ist gerechnet, nicht gemessen',
        gesamt_waerme_kwh: 3500, gesamt_stromverbrauch_kwh: 1000, gesamt_heizenergie_kwh: 3500, gesamt_warmwasser_kwh: 0,
        ersparnis_euro: 166.67, co2_ersparnis_kg: 401.7, waerme_abgeleitet: true, waerme_abgeleitet_faktor: 3.5,
        waerme_herkunft: 'geschätzt: Strom × JAZ 3,5',
        ersparnis_vorbehalt: 'Wärme geschätzt — Ersparnis und CO₂ folgen aus der Schätzung' },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    const nach = (t: string) => g.status.find((k) => k.title === t)!
    expect(nach('Wärme erzeugt').subtitle).toBe('geschätzt: Strom × JAZ 3,5')
    expect(nach('Ersparnis vs. Alternative').subtitle).toBe('Wärme geschätzt — Ersparnis und CO₂ folgen aus der Schätzung')
    expect(nach('Strom verbraucht').subtitle).toBeUndefined()
    expect(g.kennzahlen!.kpis[0].subtitle).toContain('Wärme geschätzt')
  })

  it('WP B3/H-2: gemessene Wärme bleibt ohne Zusatz (vertraute Anzeige)', async () => {
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.5, gesamt_waerme_kwh: 3500, gesamt_stromverbrauch_kwh: 1000,
        gesamt_heizenergie_kwh: 3500, gesamt_warmwasser_kwh: 0, ersparnis_euro: 166.67, co2_ersparnis_kg: 401.7,
        waerme_abgeleitet: false, waerme_herkunft: 'gemessen', ersparnis_vorbehalt: null, hat_warmwasser_achse: false },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(g.status.every((k) => k.subtitle === undefined)).toBe(true)
    expect(g.kennzahlen!.kpis[0].subtitle).toBe('vs. fossile Heizung')
  })

  // ── A6 (N-365): die drei Arbeitszahlen je Funktion nennen ihre Zahlen ────
  //
  // Es ist die Kachel-Familie des Melders, dessen unmögliche Arbeitszahl von
  // 0,7 den Fund ausgelöst hat: „Heizwärme ÷ Strom Heizen" ohne die beiden
  // Zahlen ist keine Auskunft. Zähler und Nenner kommen aus dem Layer und
  // werden hier NICHT gebildet — der Layer entscheidet auch, ob es sie gibt.
  const wpMitFunktionsJaz = (over: Record<string, unknown> = {}) => ({
    investition: inv({ typ: 'waermepumpe' }),
    zusammenfassung: {
      durchschnitt_cop: 3.8, gesamt_waerme_kwh: 1150, gesamt_stromverbrauch_kwh: 300,
      gesamt_heizenergie_kwh: 1000, gesamt_warmwasser_kwh: 150, ersparnis_euro: 500,
      jaz_heizen: 4.0, jaz_heizen_zaehler_kwh: 1000, jaz_heizen_nenner_kwh: 250,
      jaz_warmwasser: 3.0, jaz_warmwasser_zaehler_kwh: 150, jaz_warmwasser_nenner_kwh: 50,
      jaz_kuehlen: 3.5, jaz_kuehlen_zaehler_kwh: 350, jaz_kuehlen_nenner_kwh: 100,
      ...over,
    },
    monatsdaten: [{ jahr: 2025, monat: 11, verbrauch_daten: { heizenergie_kwh: 1000 } }],
  })

  const sekundaer = (g: { sekundaer?: { kpis: { title: string; value?: string | number; formel?: string; berechnung?: string; subtitle?: string }[] } }, titel: string) => {
    const k = g.sekundaer!.kpis.find((x) => x.title === titel)
    expect(k, `Kachel „${titel}" muss es geben`).toBeDefined()
    return k!
  }

  it('WP A6: Arbeitszahl Heizen/Warmwasser/Kühlen nennen Zähler und Nenner einzeln', async () => {
    getWaermepumpeDashboard.mockResolvedValue([wpMitFunktionsJaz()])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    const heizen = sekundaer(g, 'Arbeitszahl Heizen')
    expect(heizen.formel).toBe('Heizwärme ÷ Strom Heizen')
    expect(heizen.berechnung).toBe('1.000,0 kWh ÷ 250,0 kWh')
    expect(sekundaer(g, 'Arbeitszahl Warmwasser').berechnung).toBe('150,0 kWh ÷ 50,0 kWh')
    expect(sekundaer(g, 'Arbeitszahl Kühlen').berechnung).toBe('350,0 kWh ÷ 100,0 kWh')
  })

  it('WP A6: ohne Nenner bleibt die Herleitung leer, die Formel steht weiter da', async () => {
    // Zweite Regelhälfte: eine halbe Rechnung ist keine. Die Kachel selbst
    // bleibt sichtbar — sie hat ja einen Wert.
    getWaermepumpeDashboard.mockResolvedValue([wpMitFunktionsJaz({
      jaz_heizen_nenner_kwh: null,
    })])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    const heizen = sekundaer(g, 'Arbeitszahl Heizen')
    expect(heizen.formel).toBe('Heizwärme ÷ Strom Heizen')
    expect(heizen.berechnung).toBeUndefined()
    // Gegenprobe in derselben Antwort: Warmwasser trägt seine Rechnung weiter.
    expect(sekundaer(g, 'Arbeitszahl Warmwasser').berechnung).toBe('150,0 kWh ÷ 50,0 kWh')
  })

  it('WP A6: eine gesperrte Arbeitszahl bleibt ihr Grund, ohne Rechnung', async () => {
    getWaermepumpeDashboard.mockResolvedValue([wpMitFunktionsJaz({
      jaz_heizen: null, jaz_heizen_grund: 'Wärme ist gerechnet, nicht gemessen',
      jaz_heizen_zaehler_kwh: null, jaz_heizen_nenner_kwh: null,
    })])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    const heizen = sekundaer(g, 'Arbeitszahl Heizen')
    expect(heizen.berechnung).toBeUndefined()
    expect(heizen.formel).toBeUndefined()
    expect(heizen.subtitle).toBe('Wärme ist gerechnet, nicht gemessen')
  })

  it('WP B3/N-391: ohne Warmwasser-Achse gibt es keine Ein-Segment-Aufteilung', async () => {
    // F6 — ein Gesamt-Wärmemengenzähler: „Wärme nach Zweck: Heizung 100 %" wäre
    // die Behauptung, alles sei Heizung — das weiß eedc nicht (N-391, Lage B).
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.5, gesamt_waerme_kwh: 3500, gesamt_stromverbrauch_kwh: 1000,
        gesamt_heizenergie_kwh: 3500, gesamt_warmwasser_kwh: 0, ersparnis_euro: 166.67, hat_warmwasser_achse: false },
      monatsdaten: [{ jahr: 2025, monat: 7, verbrauch_daten: { heizenergie_kwh: 3500 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(g.aufteilung).toBeUndefined()
    // N-448: Die WP hat einen Registry-Eintrag; der Adapter-Verlauf war
    // unerreichbar und ist entfernt. Die Aussage „ohne Warmwasser-Achse KEINE
    // Ein-Segment-Aufteilung" — der Gegenstand dieser Probe — bleibt oben.
    expect(g.verlauf).toBeUndefined()
  })

  it('WP N-682: Wärme gesamt + nur Warmwasser-Zähler ⇒ kein Balken „Warmwasser 100 %"', async () => {
    // Gesamt 300 kWh, davon 60 Warmwasser gemessen, Heizung „keine Angabe" (N-673:
    // die Lebensdauer-Summe ist dann 0). Ein Balken hätte EIN Segment mit 100 %.
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.0, gesamt_waerme_kwh: 300, gesamt_stromverbrauch_kwh: 100,
        gesamt_heizenergie_kwh: 0, gesamt_warmwasser_kwh: 60, ersparnis_euro: 10, hat_warmwasser_achse: true },
      monatsdaten: [{ jahr: 2025, monat: 7, verbrauch_daten: { waerme_kwh: 300, warmwasser_kwh: 60 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(g.status.find((k) => k.title === 'Wärme erzeugt')!.value).toContain('300')
    expect(g.aufteilung).toBeUndefined()
  })

  it('WP N-391: mit gemeinsamem Wärmemengenzähler steht die Menge, aber keine Heizwärme', async () => {
    // Lage B, wie die Route sie seit dem 14.09.2026 liefert: Die Wärme des
    // Geräts steht in `gesamt_waerme_kwh` (3.000), einen Heiz-EINZELwert gibt
    // es nicht — und die beiden Funktions-Arbeitszahlen tragen ihren Grund
    // statt einer Zahl. Vorher stand hier 3.000 unter „Heizwärme" und eine
    // Arbeitszahl Heizen von 5,0.
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.0, gesamt_waerme_kwh: 3000, gesamt_stromverbrauch_kwh: 1000,
        gesamt_heizenergie_kwh: 0, gesamt_warmwasser_kwh: 0, ersparnis_euro: 33.33,
        hat_warmwasser_achse: false, waerme_herkunft: 'gemessen',
        gesamt_strom_heizen_kwh: 600, gesamt_strom_warmwasser_kwh: 400,
        jaz_heizen: null, jaz_heizen_grund: 'Wärme nicht je Funktion gemessen',
        jaz_warmwasser: null, jaz_warmwasser_grund: 'Wärme nicht je Funktion gemessen' },
      monatsdaten: [{ jahr: 2025, monat: 7, verbrauch_daten: { waerme_kwh: 3000 } }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    const waerme = g.status.find((k) => k.title === 'Wärme erzeugt')!
    expect(waerme.value).toContain('3.000')
    // Keine Ein-Segment-Aufteilung, und nichts nennt die Gesamtmenge „Heizung".
    expect(g.aufteilung).toBeUndefined()
    // Die beiden Funktions-Zeilen sagen, warum es sie nicht gibt (S3).
    expect(sekundaer(g, 'Arbeitszahl Heizen').subtitle).toBe('Wärme nicht je Funktion gemessen')
    expect(String(sekundaer(g, 'Arbeitszahl Heizen').value ?? '')).not.toContain('5')
    expect(sekundaer(g, 'Arbeitszahl Warmwasser').subtitle).toBe('Wärme nicht je Funktion gemessen')
  })

  it('WP: keine Sekundär ohne getrennte/238-Daten', async () => {
    getWaermepumpeDashboard.mockResolvedValue([{
      investition: inv({ typ: 'waermepumpe' }),
      zusammenfassung: { durchschnitt_cop: 3.8, gesamt_waerme_kwh: 100, gesamt_stromverbrauch_kwh: 30,
        gesamt_heizenergie_kwh: 80, gesamt_warmwasser_kwh: 20, ersparnis_euro: 100 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.waermepumpe.fetch(1)
    expect(g.sekundaer).toBeUndefined()
  })

  it('E-Auto: eine Anzeigezeile „aus Wallbox-Rest" zählt nicht als erfasster Monat (N-564)', async () => {
    // Ein Auto ganz ohne eigene Monatszeilen, das Rest der Wallbox bekommt: die Tabelle trägt
    // Restzeilen, `monatswerte` bleibt 0 — der N-247-Hinweis „keine Monatswerte" bleibt stehen.
    getEAutoDashboard.mockResolvedValue([{
      investition: inv({ typ: 'e-auto' }),
      zusammenfassung: { gesamt_km: 0, durchschnitt_verbrauch_kwh_100km: null, pv_anteil_heim_prozent: 50,
        ersparnis_vs_benzin_euro: 0, gesamt_ladung_kwh: 400, ladung_pv_kwh: 200, ladung_netz_kwh: 200, ladung_extern_kwh: 0 },
      monatsdaten: [
        { id: null, jahr: 2026, monat: 5, verbrauch_daten: { ladung_pv_kwh: 200, ladung_netz_kwh: 200, ladung_aus_rest: true } },
      ],
    }, {
      investition: inv({ id: 2, typ: 'e-auto' }),
      zusammenfassung: { gesamt_km: 0, durchschnitt_verbrauch_kwh_100km: null, pv_anteil_heim_prozent: 0,
        ersparnis_vs_benzin_euro: 0, gesamt_ladung_kwh: 0, ladung_pv_kwh: 0, ladung_netz_kwh: 0, ladung_extern_kwh: 0 },
      monatsdaten: [
        { id: 7, jahr: 2026, monat: 4, verbrauch_daten: { km_gefahren: 100 } },
        { id: null, jahr: 2026, monat: 5, verbrauch_daten: { ladung_pv_kwh: 1, ladung_netz_kwh: 1, ladung_aus_rest: true } },
      ],
    }])
    const [nurRest, gemischt] = await KOMPONENTEN_ADAPTER['e-auto'].fetch(1)
    expect(nurRest.monatswerte).toBe(0)
    expect(gemischt.monatswerte).toBe(1)
  })

  it('E-Auto ③ V2H nur wenn entladen', async () => {
    getEAutoDashboard.mockResolvedValue([{
      investition: inv({ typ: 'e-auto' }),
      zusammenfassung: { gesamt_km: 100, durchschnitt_verbrauch_kwh_100km: 18, pv_anteil_heim_prozent: 50,
        ersparnis_vs_benzin_euro: 100, gesamt_ladung_kwh: 100, ladung_pv_kwh: 50, ladung_netz_kwh: 50, ladung_extern_kwh: 0,
        v2h_entladung_kwh: 120, v2h_ersparnis_euro: 36 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER['e-auto'].fetch(1)
    expect(g.subKomponente?.titel).toBe('Vehicle-to-Home (V2H)')
    expect(titles(g.subKomponente!.kpis)).toEqual(['V2H Entladung', 'V2H Ersparnis'])
  })

  it('BKW ③ integrierter Speicher nur wenn hat_speicher', async () => {
    getBalkonkraftwerkDashboard.mockResolvedValue([{
      investition: inv({ typ: 'balkonkraftwerk' }),
      zusammenfassung: { gesamt_erzeugung_kwh: 800, gesamt_eigenverbrauch_kwh: 600, gesamt_einspeisung_kwh: 200,
        eigenverbrauch_quote_prozent: 75, spezifischer_ertrag_kwh_kwp: 900, gesamt_ersparnis_euro: 200,
        hat_speicher: true, speicher_kapazitaet_wh: 2048, speicher_ladung_kwh: 120, speicher_entladung_kwh: 100, speicher_effizienz_prozent: 83 },
      monatsdaten: [],
      monatsreihe: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.balkonkraftwerk.fetch(1)
    expect(g.subKomponente?.titel).toBe('Integrierter Speicher')
    expect(g.subKomponente?.hinweis).toContain('2.048 Wh')
    expect(titles(g.subKomponente!.kpis)).toEqual(['Ladung', 'Entladung', 'Effizienz'])
  })

  it('N-664: BKW ohne eigenen Zähler — Kopf trägt das Kennzeichen „geschätzt (kWp-Anteil)", der Hub ist nicht leer', async () => {
    // F04 der PV-Matrix: keine eigene Zeile (`monatsdaten` leer), die Monats-Fakten geben 45 kWh kWp-Anteil.
    getBalkonkraftwerkDashboard.mockResolvedValue([{
      investition: inv({ typ: 'balkonkraftwerk' }),
      zusammenfassung: { gesamt_erzeugung_kwh: 45, erzeugung_aus_anlagenwert_kwh: 45, monate_abgetreten: 0 },
      monatsdaten: [],
      monatsreihe: [{ jahr: 2026, monat: 6, erzeugung_kwh: 45, erzeugung_quelle: 'kwp_anteil' }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.balkonkraftwerk.fetch(1)
    expect(g.monatswerte).toBe(1)
    expect(g.status[0].subtitle).toBe(KWP_ANTEIL_GESCHAETZT)
    expect(g.hinweise).toEqual([{ ton: 'info', text: BKW_KWP_ANTEIL_HINWEIS }])
  })

  it('N-671: abgetretenes BKW — Hinweis auf die Modul-Kinder, kein Kennzeichen „geschätzt"', async () => {
    getBalkonkraftwerkDashboard.mockResolvedValue([{
      investition: inv({ typ: 'balkonkraftwerk' }),
      zusammenfassung: { gesamt_erzeugung_kwh: 0, erzeugung_aus_anlagenwert_kwh: 0, monate_abgetreten: 1 },
      monatsdaten: [{ jahr: 2026, monat: 6, verbrauch_daten: { pv_erzeugung_kwh: 90 } }],
      monatsreihe: [{ jahr: 2026, monat: 6, erzeugung_kwh: 0, erzeugung_quelle: 'abgetreten' }],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.balkonkraftwerk.fetch(1)
    expect(g.status[0].subtitle).toBeUndefined()
    expect(g.hinweise).toEqual([{ ton: 'info', text: BKW_ABGETRETEN_HINWEIS }])
  })

  it('Wallbox ② PV/Netz-Aufteilungs-Referenz (aus E-Auto-Ladedaten)', async () => {
    getWallboxDashboard.mockResolvedValue([{
      investition: inv({ typ: 'wallbox' }),
      zusammenfassung: { gesamt_heim_ladung_kwh: 500, ladung_pv_kwh: 300, ladung_netz_kwh: 200, pv_anteil_prozent: 60,
        gesamt_ladevorgaenge: 40, ersparnis_vs_extern_euro: 120 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.wallbox.fetch(1)
    expect(g.struktur?.art).toBe('referenz')
    if (g.struktur?.art !== 'referenz') throw new Error('referenz erwartet')
    expect(g.struktur.zeilen[0].label).toBe('PV/Netz-Aufteilung')
  })

  it('Wallbox ④/⑤ aus eigener IMD (Heimladung je Monat / Jahr)', async () => {
    getWallboxDashboard.mockResolvedValue([{
      investition: inv({ typ: 'wallbox' }),
      zusammenfassung: { gesamt_heim_ladung_kwh: 500, ladung_pv_kwh: 300, ladung_netz_kwh: 200, pv_anteil_prozent: 60,
        gesamt_ladevorgaenge: 40, ersparnis_vs_extern_euro: 120 },
      monatsdaten: [
        { jahr: 2025, monat: 1, verbrauch_daten: { ladung_kwh: 100 } },
        { jahr: 2025, monat: 2, verbrauch_daten: { ladung_kwh: 80 } },
      ],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.wallbox.fetch(1)
    expect(g.verlauf?.bars.map((b) => b.key)).toEqual(['heim'])
    expect(g.verlauf?.rows).toHaveLength(2)
    expect(g.vergleich?.jahre).toEqual([{ jahr: 2025, summe: 180 }])
  })

  it('Sonstiges-Erzeuger ④/⑤ aus IMD (Erzeugung je Monat / Jahr)', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      zusammenfassung: { kategorie: 'erzeuger', gesamt_erzeugung_kwh: 300, gesamt_eigenverbrauch_kwh: 200,
        gesamt_einspeisung_kwh: 100, eigenverbrauch_quote_prozent: 67, gesamt_ersparnis_euro: 90, co2_ersparnis_kg: 150 },
      monatsdaten: [
        { jahr: 2025, monat: 1, verbrauch_daten: { erzeugung_kwh: 120 } },
        { jahr: 2025, monat: 2, verbrauch_daten: { erzeugung_kwh: 80 } },
      ],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(g.verlauf?.bars.map((b) => b.key)).toEqual(['erz'])
    expect(g.vergleich?.jahre).toEqual([{ jahr: 2025, summe: 200 }])
  })
})

describe('KOMPONENTEN_ADAPTER — Monatszeilen-Zähler (N-247)', () => {
  // Wächter über ALLE Geräte-Adapter: `monatswerte` ist der einzige Auslöser für
  // den Leer-Grund im Hub. Vergisst ein künftiger Adapter das Feld, bliebe die
  // Sicht wieder stumm — genau der Zustand, den CHI3fx117 gemeldet hat.
  // Die PV-Anlage ist bewusst NICHT dabei: sie ist ein anlagenweites Aggregat
  // ohne eigene Investition (`inv.id === 0`).
  const FAELLE: [string, ReturnType<typeof vi.fn>][] = [
    ['speicher', getSpeicherDashboard],
    ['waermepumpe', getWaermepumpeDashboard],
    ['e-auto', getEAutoDashboard],
    ['wallbox', getWallboxDashboard],
    ['balkonkraftwerk', getBalkonkraftwerkDashboard],
    ['sonstiges', getSonstigesDashboard],
  ]

  it.each(FAELLE)('%s: ohne Monatszeile ist der Zähler 0', async (typ, mock) => {
    mock.mockResolvedValue([{
      investition: inv({ typ }),
      zusammenfassung: { kategorie: 'verbraucher' },
      monatsdaten: [],
      monatsreihe: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER[typ].fetch(1)
    expect(g.monatswerte).toBe(0)
  })

  it.each(FAELLE)('%s: mit zwei Monatszeilen ist der Zähler 2', async (typ, mock) => {
    mock.mockResolvedValue([{
      investition: inv({ typ }),
      zusammenfassung: { kategorie: 'verbraucher' },
      monatsdaten: [
        { jahr: 2025, monat: 10, verbrauch_daten: {} },
        { jahr: 2025, monat: 11, verbrauch_daten: {} },
      ],
      monatsreihe: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER[typ].fetch(1)
    expect(g.monatswerte).toBe(2)
  })
})

describe('KOMPONENTEN_ADAPTER — Wirtschaftlichkeit + „nicht bewertet" (P2/P4)', () => {
  it('Sonstiger Erzeuger: CO₂/Ersparnis „nicht bewertet" (—), EV-Quote — wenn ungemessen, Aufteilung unterdrückt', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      // BHKW-Fall: Erzeugung real, EV/Einspeisung/Ersparnis/CO₂ alle 0 (kein Brennstoffmodell)
      zusammenfassung: { kategorie: 'erzeuger', gesamt_erzeugung_kwh: 1560, gesamt_eigenverbrauch_kwh: 0,
        gesamt_einspeisung_kwh: 0, eigenverbrauch_quote_prozent: 0, gesamt_ersparnis_euro: 0, co2_ersparnis_kg: 0 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(g.status[0].value).toBe('1.560')                       // Erzeugung real
    expect(g.status.slice(1).map((k) => k.value)).toEqual(['—', '—', '—'])  // kein Fake-0
    expect(g.status.slice(1).every((k) => k.color === 'gray')).toBe(true)
    expect(g.aufteilung).toBeUndefined()                          // zwei 0-Segmente unterdrückt
    expect(g.wirtschaftlichkeit?.nichtBewertet).toContain('Brennstoffmodell')
  })

  it('Sonstiger Erzeuger: EV-Quote bleibt Wert, wenn EV/Einspeisung gemessen (Ersparnis trotzdem nicht bewertet)', async () => {
    getSonstigesDashboard.mockResolvedValue([{
      investition: inv({ typ: 'sonstiges' }),
      zusammenfassung: { kategorie: 'erzeuger', gesamt_erzeugung_kwh: 300, gesamt_eigenverbrauch_kwh: 200,
        gesamt_einspeisung_kwh: 100, eigenverbrauch_quote_prozent: 67, gesamt_ersparnis_euro: 90, co2_ersparnis_kg: 150 },
      monatsdaten: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.sonstiges.fetch(1)
    expect(g.status[1].value).toBe('67')                          // EV-Quote gemessen → echter Wert
    expect(g.status[2].value).toBe('—')                           // Ersparnis bleibt nicht bewertet
    expect(g.aufteilung?.segmente.map((s) => s.wert)).toEqual([200, 100])
  })

  it('PV-Wirtschaftlichkeit: EV-Ersparnis + Einspeise-Erlös (2 Posten) + Netto-Ertrag', async () => {
    getUebersicht.mockResolvedValue({ anlagenleistung_kwp: 10, ev_ersparnis_euro: 4167, einspeise_erloes_euro: 1615, netto_ertrag_euro: 5222 })
    listAggregiert.mockResolvedValue([{ eigenverbrauch_kwh: 100, einspeisung_kwh: 50 }])
    const [g] = await KOMPONENTEN_ADAPTER['pv-module'].fetch(1)
    expect(g.wirtschaftlichkeit?.posten.map((p) => [p.label, p.euro])).toEqual([['Eigenverbrauchs-Ersparnis', 4167], ['Einspeise-Erlös', 1615]])
    expect(g.wirtschaftlichkeit?.gesamt).toEqual({ label: 'Netto-Ertrag', euro: 5222 })
  })

  it('BKW-Wirtschaftlichkeit: 1 Posten (EV-Ersparnis) + entgangener-Erlös-Hinweis', async () => {
    getBalkonkraftwerkDashboard.mockResolvedValue([{
      investition: inv({ typ: 'balkonkraftwerk' }),
      zusammenfassung: { gesamt_erzeugung_kwh: 800, gesamt_eigenverbrauch_kwh: 700, gesamt_einspeisung_kwh: 100,
        gesamt_ersparnis_euro: 291, co2_ersparnis_kg: 368, eigenverbrauch_quote_prozent: 88, spezifischer_ertrag_kwh_kwp: 1278,
        // Päckchen Z2: Wert und Annahme-Satz kommen aus dem Backend; bewusst ≠ 100 × 0,08, damit ein Client-Rest auffiele.
        entgangener_erloes_euro: 7.5, entgangener_erloes_annahme_cent: 7.5 },
      monatsdaten: [],
      monatsreihe: [],
    }])
    const [g] = await KOMPONENTEN_ADAPTER.balkonkraftwerk.fetch(1)
    expect(g.wirtschaftlichkeit?.posten).toHaveLength(1)
    expect(g.wirtschaftlichkeit?.hinweis).toContain('entgangener Erlös')
    expect(g.wirtschaftlichkeit?.hinweis).toContain('7,50 € (7.5 ct/kWh)')
    const kachel = g.kennzahlen?.kpis.find((x) => x.title === 'Entgangener Erlös')
    expect(kachel?.value).toBe('7,50')
    expect(kachel?.formel).toBe('Einspeisung × 7.5 ct/kWh')
  })
})
