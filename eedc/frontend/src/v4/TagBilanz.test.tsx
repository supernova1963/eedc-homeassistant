/**
 * TagBilanz — KPI-Bauer der Tages-Sicht.
 *
 * Schwerpunkt: die Kosten-Kacheln (R15-1) und ihre Sichtbarkeits-Regel.
 * „0 kWh aus dem Netz geladen" ist eine Aussage und bleibt sichtbar
 * (Rainer-PN 2026-07-25); ein fehlender Speicher blendet die Kachel aus.
 */
import { describe, it, expect } from 'vitest'
import { screen } from '@testing-library/react'
import { baueTagKpis, tagesPreisFormel, TagBilanz } from './TagBilanz'
import { KpiStrip } from '../components/blocks'
import { renderMitProvidern, stubMatchMedia } from '../test/render'
import type { TagWerte } from '../api/energie_profil'
import { tagWerte } from '../test/factories'

const tag = (over: Partial<TagWerte> = {}) =>
  tagWerte('2026-07-25', {
    stunden_verfuegbar: 24,
    datenquelle: 'ha',
    erzeugung: 7, pv_anlage: 6, bkw: 1,
    eigenverbrauch: 2, einspeisung: 5, netzbezug: 0,
    gesamtverbrauch: 4, direktverbrauch: 2,
    autarkie: 98.9, evQuote: 30, spezErtrag: 0.5,
    speicher_ladung: 1, speicher_entladung: 0.9, speicher_effizienz: 90,
    wp_strom: null,
    einspeise_erloes: 0.4, ev_ersparnis: 0.45, netzbezug_kosten: 0,
    netto_ertrag: 0.85, netto_bilanz: 0.85,
    ...over,
  })

const kachel = (kpis: ReturnType<typeof baueTagKpis>, titel: string) =>
  kpis.find((k) => k.title === titel)

describe('baueTagKpis — Kosten-Kacheln', () => {
  it('zeigt „Batterieladung Netz" auch bei 0 kWh, Kosten „—" ohne Ladepreis', () => {
    const k = kachel(baueTagKpis(tag(), null, null, { kwh: 0, preis_cent: null }), 'Batterieladung Netz')!
    expect(k).toBeDefined()
    expect(k.value).toBe('—')
    expect(k.subtitle).toBe('0,0 kWh')
    expect(k.berechnung).toBeUndefined()
  })

  it('zeigt 0,00 € wenn ein Ladepreis bekannt ist, aber nichts geladen wurde', () => {
    const k = kachel(baueTagKpis(tag(), null, null, { kwh: 0, preis_cent: 22.5, kosten_euro: 0 }), 'Batterieladung Netz')!
    expect(k.value).toBe('0,00')
    expect(k.subtitle).toBe('0,0 kWh · Ø 22,5 ct/kWh')
  })

  it('rechnet bei echter Netzladung wie bisher', () => {
    // Päckchen Z-Client: die Kosten kommen aus `tagDetail.speicher_ladung_netz_kosten_euro` (Layer
    // `netzladung_kosten_euro`: 2,5 kWh × 22,5 ct = 0,5625 €) — der Client zeigt sie und nennt die Faktoren.
    const k = kachel(baueTagKpis(tag(), null, null, { kwh: 2.5, preis_cent: 22.5, kosten_euro: 0.5625 }), 'Batterieladung Netz')!
    expect(k.value).toBe('0,56')
    expect(k.ergebnis).toBe('= 0,56 €')
    expect(k.berechnung).toBe('2,5 kWh × 22,5 ct/kWh')
  })

  it('Päckchen Z-Client: der Client rechnet die Kosten nicht selbst — ohne Backend-Feld „—"', () => {
    const k = kachel(baueTagKpis(tag(), null, null, { kwh: 2.5, preis_cent: 22.5 }), 'Batterieladung Netz')!
    expect(k.value).toBe('—')
    expect(k.ergebnis).toBeUndefined()
  })

  it('ohne Speicher (kwh null / kein tagDetail) bleibt die Kachel aus', () => {
    expect(kachel(baueTagKpis(tag(), null, null, { kwh: null, preis_cent: null }), 'Batterieladung Netz')).toBeUndefined()
    expect(kachel(baueTagKpis(tag(), null, null, undefined), 'Batterieladung Netz')).toBeUndefined()
  })

  it('„Ø-Preis Netz" entfällt ohne Netzbezug — 0 ÷ 0 ist kein Preis', () => {
    expect(kachel(baueTagKpis(tag({ netzbezug: 0 }), null), 'Ø-Preis Netz')).toBeUndefined()
    const mitBezug = kachel(baueTagKpis(tag({ netzbezug: 4, netzbezug_kosten: 1.2 }), null, null, undefined, 30), 'Ø-Preis Netz')!
    expect(mitBezug.value).toBe('30,0')
  })

  it('„Ø-Preis Netz" nimmt den Tarif, nicht den Quotienten zweier Anzeigewerte', () => {
    // Knallfrosch (T89667 #163): 0,19 kWh Netzbezug ⇒ die Kachel zeigte
    // 31,6 ct/kWh, während dieselbe Seite mit ~29,5 ct rechnete. Der Quotient
    // erbte die Rundung der beiden Zahlen, aus denen er gebildet wurde.
    const t = tag({ netzbezug: 0.19, netzbezug_kosten: 0.06 })
    const k = kachel(baueTagKpis(t, null, null, undefined, 29.53), 'Ø-Preis Netz')!
    expect(k.value).toBe('29,5')
    expect(k.formel).toContain('Netzbezugspreis des Tages')
    // Die Menge daneben bleibt die gemessene — nur der Preis kommt vom Tarif.
    expect(k.subtitle).toBe('0,2 kWh · 0,06 €')
  })
})

describe('Päckchen BB — Tag-Felder aus dem Backend, kein Rückfall', () => {
  it('ohne Tagesdetail (kein Tarif) zeigt „Ø-Preis Netz" „—" statt Kosten ÷ Menge aus gerundeten Werten (Z-Client H3)', () => {
    const k = kachel(baueTagKpis(tag({ netzbezug: 0.19, netzbezug_kosten: 0.06 }), null), 'Ø-Preis Netz')!
    expect(k.value).toBe('—')
    expect(k.subtitle).toBe('0,2 kWh · 0,06 €')
  })

  it('die SOLL-Erreichung kommt aus dem Tagesdetail — der Client teilt nicht', () => {
    // 77 ist aus 8 kWh ÷ 40 kWh nicht ableitbar: stünde hier die alte Rechnung, käme 20 % heraus.
    const mit = kachel(baueTagKpis(tag({ erzeugung: 8 }), null, 40, undefined, null, undefined, 77), 'PV-Erzeugung')!
    expect(mit.subtitle).toContain('SOLL 40,0 kWh · 77 %')
    const ohne = kachel(baueTagKpis(tag({ erzeugung: 8 }), null, 40), 'PV-Erzeugung')!
    expect(ohne.subtitle).toContain('SOLL 40,0 kWh')
    expect(ohne.subtitle).not.toContain('%')
  })
})

describe('baueTagKpis — ein Eigenverbrauch, dieselbe Formel wie Monat und Live (N-635)', () => {
  // Bis 05.10.2026 (F3, 29.07.) hieß die Kachel „PV-Eigenverbrauch · inkl.
  // Speicherladung" und rechnete „PV − Einspeisung" vor — der Tag hatte eine
  // andere Formel als Live/Monat/Jahr. Seit N-635 rechnet er Direktverbrauch +
  // Speicher-Entladung (Entscheid Gernot: umrechnen statt benennen).
  it('nennt den Tages-Wert „Eigenverbrauch", ohne „inkl. Speicherladung"', () => {
    const kpis = baueTagKpis(tag(), null)
    expect(kachel(kpis, 'PV-Eigenverbrauch')).toBeUndefined()
    const k = kachel(kpis, 'Eigenverbrauch')!
    expect(k.value).toBe('2,0')
    expect(k.subtitle).not.toContain('Speicherladung')
    expect(k.formel).toBe('Direktverbrauch + Speicher-Entladung')
  })

  it('rechnet mit Speicher (PV − Einspeisung − Ladung) + Entladung vor', () => {
    const k = kachel(baueTagKpis(tag({
      erzeugung: 18, einspeisung: 6, speicher_ladung: 3, speicher_entladung: 2, eigenverbrauch: 11,
    }), null), 'Eigenverbrauch')!
    expect(k.berechnung).toBe('(18,0 − 6,0 − 3,0) + 2,0 kWh')
    expect(k.ergebnis).toBe('= 11,0 kWh')
  })

  // #110 V2H-Tageswert: die Rückspeisung ist der dritte Summand — die Zahl kommt vom
  // Backend (Doubles des Bauberichts: PV 20, Einspeisung 6, Speicher 3/2, V2H 2 ⇒ EV 15).
  it('nennt die V2H-Rückspeisung im Rechenweg, wenn der Tag sie trägt', () => {
    const k = kachel(baueTagKpis(tag({
      erzeugung: 20, einspeisung: 6, speicher_ladung: 3, speicher_entladung: 2, v2h_entladung: 2, eigenverbrauch: 15,
    }), null), 'Eigenverbrauch')!
    expect(k.formel).toBe('Direktverbrauch + Speicher-Entladung + V2H-Rückspeisung')
    expect(k.berechnung).toBe('(20,0 − 6,0 − 3,0) + 2,0 + 2,0 kWh')
    expect(k.ergebnis).toBe('= 15,0 kWh')
  })

  it('V2H ohne Speicher: Direktverbrauch + V2H-Rückspeisung; V2H 0 oder null ändert nichts', () => {
    const k = kachel(baueTagKpis(tag({
      erzeugung: 20, einspeisung: 6, speicher_ladung: null, speicher_entladung: null, v2h_entladung: 2, eigenverbrauch: 16,
    }), null), 'Eigenverbrauch')!
    expect(k.formel).toBe('Direktverbrauch + V2H-Rückspeisung')
    expect(k.berechnung).toBe('(20,0 − 6,0) + 2,0 kWh')
    for (const v2h_entladung of [0, null, undefined]) {
      const ohne = kachel(baueTagKpis(tag({ v2h_entladung }), null), 'Eigenverbrauch')!
      expect(ohne.formel).toBe('Direktverbrauch + Speicher-Entladung')
    }
  })

  it('ohne Speicher-Bewegung bleibt der kurze Rechenweg PV − Einspeisung', () => {
    for (const ohne of [{ speicher_ladung: null, speicher_entladung: null }, { speicher_ladung: 0, speicher_entladung: 0 }]) {
      const k = kachel(baueTagKpis(tag({ erzeugung: 7, einspeisung: 5, eigenverbrauch: 2, ...ohne }), null), 'Eigenverbrauch')!
      expect(k.formel).toBe('PV-Erzeugung − Einspeisung')
      expect(k.berechnung).toBe('7,0 − 5,0 kWh')
      expect(k.ergebnis).toBe('= 2,0 kWh')
    }
  })
})

describe('baueTagKpis — Autarkie-Rechenweg passt zum Prozentwert', () => {
  it('rechnet mit (Gesamtverbrauch − Netzbezug), nicht mit dem Eigenverbrauch', () => {
    // N129: das Backend rechnet seit v4.0.2 mit dem netzunabhängig gedeckten
    // Verbrauch. Der alte Rechenweg „Eigenverbrauch ÷ Gesamtverbrauch" las sich
    // an realen Tagen als 111 % — ein Wert, den es nicht geben kann.
    const k = kachel(baueTagKpis(tag({ gesamtverbrauch: 11.3, netzbezug: 0.15, autarkie: 98.7, eigenverbrauch: 12.6 }), null), 'Autarkie')!
    expect(k.formel).toBe('(Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch × 100')
    expect(k.berechnung).toBe('(11,3 − 0,2) ÷ 11,3 kWh')
    expect(k.ergebnis).toBe('= 98,7 %')
    // Der Rechenweg darf den angezeigten Wert nicht überschreiten können.
    expect(k.berechnung).not.toContain('13')
  })
})

describe('baueTagKpis — ohne erfasste PV wird nichts behauptet', () => {
  // Forum kaba-kakao (T89667 #109, 2026-08-07): PV nur als Anlagen-Aggregat
  // zugeordnet ⇒ die Tagesebene hat keinen PV-Wert. Vorher stand dort
  // „0 kWh · SOLL 40 kWh · 0 %" neben einem Eigenverbrauch von −25 kWh.
  const ohnePv = () => tag({
    erzeugung: null, eigenverbrauch: null, evQuote: null, spezErtrag: null,
    einspeisung: 25, netzbezug: 0, gesamtverbrauch: 0, direktverbrauch: 0,
  })

  it('zeigt „—" statt 0 kWh bei Erzeugung und Eigenverbrauch', () => {
    const kpis = baueTagKpis(ohnePv(), null)
    expect(kachel(kpis, 'PV-Erzeugung')!.value).toBe('—')
    expect(kachel(kpis, 'Eigenverbrauch')!.value).toBe('—')
    // Die gemessene Einspeisung bleibt sichtbar — sie ist kein Teil der Lücke.
    expect(kachel(kpis, 'Einspeisung')!.value).toBe('25,0')
  })

  it('nennt das SOLL, aber keine Erfüllung in Prozent', () => {
    const k = kachel(baueTagKpis(ohnePv(), null, 40), 'PV-Erzeugung')!
    expect(k.subtitle).toContain('SOLL 40,0 kWh')
    expect(k.subtitle).not.toContain('%')
  })

  it('lässt den Vortag weg, wenn dessen Erzeugung nicht erfasst ist', () => {
    const k = kachel(baueTagKpis(tag(), ohnePv()), 'PV-Erzeugung')!
    expect(k.subtitle ?? '').not.toContain('VT:')
  })
})

/**
 * ⭐ **Der Tag nennt die Herkunft seines Preises** (17.09.2026, SOLL Flex-Tarife
 * H-1, F2).
 *
 * Bis dahin stand über der Kachel pauschal „bei flexiblem Tarif der Monats-Ø" —
 * wahr, solange der Tag tatsächlich mit dem Monatswert rechnete. Seit dem
 * Entscheid *„Tage bleiben Messung, Monat bleibt Abrechnung"* kann dieselbe
 * Kachel vier verschiedene Quellen zeigen, und ein gemessener Tages-Ø sieht
 * sonst aus wie ein über den Monat verteilter Wert.
 */
describe('Ø-Preis Netz (Tag) — die Formel nennt die Herkunft', () => {
  const preisKachel = (herkunft: Parameters<typeof tagesPreisFormel>[0]) =>
    kachel(
      baueTagKpis(tag({ netzbezug: 4, netzbezug_kosten: 1.2 }), null, null, undefined, 30, herkunft),
      'Ø-Preis Netz',
    )!

  it('gemessen: nennt die Stundenpreise DIESES Tages', () => {
    expect(preisKachel('gemessen').formel).toContain('dieses Tages')
    expect(preisKachel('gemessen').formel).toContain('gemessenen')
  })

  it('abgerechnet: sagt „verteilt", nicht „gemessen"', () => {
    // ⚠ Der Kern von H-1: Ein über den Monat verteilter Wert darf nicht wie
    // eine Messung dieses Tages klingen.
    const f = preisKachel('abgerechnet').formel!
    expect(f).toContain('verteilt')
    expect(f).not.toContain('gemessen')
  })

  it('vertrag: bleibt beim Arbeitspreis', () => {
    expect(preisKachel('vertrag').formel).toContain('Arbeitspreis')
  })

  it('ohne Feld (alte Antwort) behauptet die Kachel keine Herkunft', () => {
    const f = preisKachel(undefined).formel!
    expect(f).not.toContain('gemessen')
    expect(f).not.toContain('verteilt')
  })
})

// #426 (rapahl): An einem Tag sind die Mengen klein — ganzzahlig stand „0 kWh"
// Netzbezug neben einer Autarkie unter 100 %. Tages-kWh tragen eine
// Nachkommastelle; Prozent und € bleiben, wie sie sind.
describe('Cockpit → Tag — kWh mit einer Nachkommastelle (#426)', () => {
  const klein = () => tag({ netzbezug: 0.3, gesamtverbrauch: 9.3, autarkie: 96.8, einspeisung: 5.26 })

  it('Kacheln und Vortag-Zeile zeigen eine Nachkommastelle, % bleibt ganzzahlig', () => {
    const kpis = baueTagKpis(klein(), tag({ netzbezug: 1.24, einspeisung: 4.05 }))
    expect(kachel(kpis, 'Netzbezug')!.value).toBe('0,3')
    expect(kachel(kpis, 'Netzbezug')!.subtitle).toBe('VT: 1,2 kWh')
    expect(kachel(kpis, 'Einspeisung')!.value).toBe('5,3')
    expect(kachel(kpis, 'Einspeisung')!.subtitle).toBe('VT: 4,1 kWh')
    expect(kachel(kpis, 'PV-Erzeugung')!.value).toBe('7,0')
    // Prozent und € unverändert.
    expect(kachel(kpis, 'Autarkie')!.value).toBe('97')
    expect(kachel(kpis, 'Netto-Ertrag')!.value).toBe('0,85')
  })

  it('die Energie-Bilanz-Tabelle zeigt IST und Vortag mit einer Nachkommastelle', () => {
    stubMatchMedia()
    renderMitProvidern(
      <TagBilanz t={klein()} vt={tag({ netzbezug: 1.24 })} wtStats={null} wochentagName="Samstag" />,
    )
    // Netzbezug IST 0,3 (vorher „0") und Vortag 1,2; Gesamtverbrauch 9,3.
    expect(screen.getAllByText('0,3').length).toBeGreaterThan(0)
    expect(screen.getAllByText('1,2').length).toBeGreaterThan(0)
    expect(screen.getAllByText('9,3').length).toBeGreaterThan(0)
    // Autarkie trägt in der Tabelle wie bisher eine Nachkommastelle.
    expect(screen.getAllByText('96,8').length).toBeGreaterThan(0)
  })
})

// N-799 Sitzung 2 (E-11 b): ein Tag mit Zähler-Rechnung nennt sie sichtbar unter der Bilanz — Zeichen «aus Zählerständen gerechnet» (F5), der
// Satz aus `tage-werte` und der Link auf den Befund im Daten-Checker. Ohne Kennzeichen keine Zeile.
describe('Cockpit → Tag — Herkunft der drei stundengepaarten Größen (N-799)', () => {
  const GRUND = 'Für die Stunden von 6 bis 18 Uhr gab es keine Stundenwerte — Überschuss, Defizit und Direktverbrauch sind dort aus den Zählerständen gerechnet.'

  it('mit Fenster-Rechnung: Satz, Zeichen und Link', () => {
    stubMatchMedia()
    renderMitProvidern(
      <TagBilanz t={tag({ stundenpaarung: 'fenster', stundenpaarung_grund: GRUND })} vt={null} wtStats={null} wochentagName="Donnerstag" />,
    )
    expect(screen.getByText(GRUND, { exact: false })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'aus Zählerständen gerechnet' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Im Daten-Checker nachlesen' }).getAttribute('href'))
      .toBe('/einstellungen/daten?block=datenchecker&befund=erfassung_stillstand')
  })

  it('ohne Kennzeichen keine Herkunftszeile', () => {
    stubMatchMedia()
    renderMitProvidern(<TagBilanz t={tag()} vt={null} wtStats={null} wochentagName="Donnerstag" />)
    expect(screen.queryByRole('link', { name: 'Im Daten-Checker nachlesen' })).toBeNull()
  })
})

// Symbol «siehe Daten-Checker» am «—» (Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 6): steht nur, wenn die Antwort
// für den Wert einen Befund nennt — Code, Schwere und Zeile kommen aus `tage-werte`, der Client bildet nichts davon.
describe('Cockpit → Tag — Symbol «siehe Daten-Checker» am fehlenden Wert', () => {
  const ZL = 'Der Zähler hat an diesem Tag keine Werte geliefert — siehe Daten-Checker.'
  const PV = 'Der PV-Zähler hat an diesem Tag keine Stundenwerte geliefert — siehe Daten-Checker.'
  const zeichneStrip = (t: TagWerte) => {
    stubMatchMedia()
    renderMitProvidern(<KpiStrip kpis={baueTagKpis(t, null)} />)
  }

  it('mit Befund: das Symbol steht neben dem «—» der Werte, die der Befund nennt, und springt zu ihm', () => {
    const t = tag({
      erzeugung: null, einspeisung: null, netzbezug: 0,
      verweise: {
        erzeugung: { code: 'pv_zaehler_ohne_stundenwerte', schwere: 'info', zeile: PV },
        einspeisung: { code: 'zaehler_ohne_tageswerte', schwere: 'info', zeile: ZL },
      },
    })
    const kpis = baueTagKpis(t, null)
    expect(kachel(kpis, 'PV-Erzeugung')!.verweis?.code).toBe('pv_zaehler_ohne_stundenwerte')
    expect(kachel(kpis, 'Einspeisung')!.verweis?.code).toBe('zaehler_ohne_tageswerte')
    expect(kachel(kpis, 'Netzbezug')!.verweis).toBeUndefined()
    zeichneStrip(t)
    const pv = screen.getByRole('link', { name: `Daten-Checker: ${PV}` })
    expect(pv.getAttribute('href')).toBe('/einstellungen/daten?block=datenchecker&befund=pv_zaehler_ohne_stundenwerte')
    expect(screen.getByRole('link', { name: `Daten-Checker: ${ZL}` }).getAttribute('href'))
      .toBe('/einstellungen/daten?block=datenchecker&befund=zaehler_ohne_tageswerte')
    // Neben dem Wert in derselben Zeile: Wert und Symbol teilen sich die Wertzeile der Kachel.
    expect(pv.closest('div')!.textContent).toContain('—')
    expect(screen.getAllByRole('link', { name: /^Daten-Checker:/ })).toHaveLength(2)
  })

  it('ohne Befund kein Symbol — auch nicht am «—» (Tag außerhalb des Fensters) und nicht an einer 0', () => {
    zeichneStrip(tag({ erzeugung: null, einspeisung: null, netzbezug: 0, verweise: null }))
    expect(screen.getAllByText('—').length).toBeGreaterThan(0)
    expect(screen.queryByRole('link', { name: /^Daten-Checker:/ })).toBeNull()
  })
})
