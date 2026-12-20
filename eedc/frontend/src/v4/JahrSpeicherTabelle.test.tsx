/**
 * JahrSpeicherTabelle — die Aggregations-Regeln von #358 Phase 1.
 *
 * Der eigentliche Prüfgegenstand ist die **Auslastung**: sie darf nicht als
 * Mittelwert der Monats-Prozente entstehen. Genau deshalb liefert das Backend
 * die Basis (Kapazität × Tage) als eigenes, additives Feld.
 */
import { describe, it, expect } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import {
  JahrSpeicherTabelle, baueSpeicherZeilen, summiereSpeicher, auslastungAus, solarAnteilFuss, jahrSpeicherParkIds,
} from './JahrSpeicherTabelle'
import type { AktuellerMonatResponse } from '../api/aktuellerMonat'
import { aktuellerMonat } from '../test/factories'

// Die Speicher-Felder stehen ohnehin auf Nullstellung — hier bleibt nur der Monat.
const monat = (m: number, werte: Partial<AktuellerMonatResponse> = {}) =>
  aktuellerMonat(2026, m, werte)

describe('baueSpeicherZeilen', () => {
  it('lässt Monate ohne Speicher-Bewegung weg', () => {
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_ladung_kwh: 100, speicher_entladung_kwh: 90 }),
      monat(2),
      monat(3, { speicher_entladung_kwh: 50 }),
    ])
    expect(zeilen.map((z) => z.monat)).toEqual([3, 1])  // absteigend, Regel 0a
  })
  // Harte Regel «Zähler und HA-Parität» Nr. 2 c: ein Monat mit Wert 0/0 bleibt in der Tabelle (0, nicht «—»); eine
  // Richtung ohne Wert bleibt `null` («—»), ein Monat ganz ohne Wert fehlt.
  it('ein Monat mit 0/0 bleibt, eine Richtung ohne Wert ist null', () => {
    const zeilen = baueSpeicherZeilen([
      monat(4, { speicher_ladung_kwh: 0, speicher_entladung_kwh: 0 }),
      monat(5, { speicher_ladung_kwh: 12 }),
      monat(6),
    ])
    expect(zeilen.map((z) => [z.monat, z.ladung, z.entladung])).toEqual([[5, 12, null], [4, 0, 0]])
    expect(summiereSpeicher(zeilen)).toMatchObject({ ladung: 12, entladung: 0, monate: 2 })
  })
})

describe('Auslastung', () => {
  it('entsteht aus den SUMMEN, nicht aus gemittelten Prozenten', () => {
    // Januar: 124 von 310 = 40 %, Februar: 171 von 280 = 61,07 %.
    // Der arithmetische Mittelwert wäre 50,5 % — richtig sind 50,0 %.
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_entladung_kwh: 124, speicher_ladung_kwh: 150,
                 speicher_auslastungs_basis_kwh: 310 }),
      monat(2, { speicher_entladung_kwh: 171, speicher_ladung_kwh: 200,
                 speicher_auslastungs_basis_kwh: 280 }),
    ])
    const summe = summiereSpeicher(zeilen)
    expect(summe.auslastungsBasis).toBe(590)
    expect(auslastungAus(summe)).toBeCloseTo(50.0, 1)
    expect(auslastungAus(summe)).not.toBeCloseTo(50.5, 1)
  })

  it('ist ohne Basis unbekannt, nicht 0', () => {
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_entladung_kwh: 100, speicher_ladung_kwh: 120 }),
    ])
    expect(auslastungAus(summiereSpeicher(zeilen))).toBeNull()
  })

  // Harte Regel «Zähler und HA-Parität» Nr. 2 c: Entladung 0 mit Wert ⇒ 0 %; Gegenprobe ohne Entladungswert ⇒ «—».
  it('Entladung 0 mit Wert ⇒ 0 %, ohne Wert ⇒ null', () => {
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_entladung_kwh: 0, speicher_ladung_kwh: 0, speicher_auslastungs_basis_kwh: 310 }),
    ])
    expect(auslastungAus(summiereSpeicher(zeilen))).toBe(0)
    expect(auslastungAus({ entladung: zeilen[0].entladung, auslastungsBasis: 310 })).toBe(0)
    const ohne = baueSpeicherZeilen([monat(2, { speicher_ladung_kwh: 12, speicher_auslastungs_basis_kwh: 280 })])
    const summe = summiereSpeicher(ohne)
    expect(summe.entladung).toBeNull()
    expect(auslastungAus(summe)).toBeNull()
    expect(summe.ladung).toBe(12)
  })
})

describe('Solar-Anteil (Päckchen BB: aus dem Backend)', () => {
  it('die Monatszeile zeigt das Feld der Antwort — der Client rechnet nicht', () => {
    // 42 lässt sich aus 1000/250 nicht ableiten: stünde hier eine Rechnung, käme 75 heraus.
    const [z] = baueSpeicherZeilen([
      monat(1, { speicher_ladung_kwh: 1000, speicher_entladung_kwh: 900, speicher_ladung_netz_kwh: 250, speicher_solaranteil_prozent: 42 }),
    ])
    expect(z.solaranteil).toBe(42)
  })

  it('ohne Feld (keine Netzladung erfasst) unbekannt statt 100 %', () => {
    const [z] = baueSpeicherZeilen([monat(1, { speicher_ladung_kwh: 1000, speicher_entladung_kwh: 900 })])
    expect(z.solaranteil).toBeNull()
  })

  it('die Fußzeile liest den Jahr-Kopf wie die Zeile: gemessene 0 ⇒ 100 %, kein Wert ⇒ «—»', () => {
    expect(solarAnteilFuss(monat(1, { speicher_ladung_netz_kwh: 250, speicher_solaranteil_prozent: 75 }))).toBe(75)
    // Päckchen CC: gemessene 0 kWh Netzladung ⇒ 100 % wie die Monatszeile (ADR-002/P4), kein Wert ⇒ «—».
    expect(solarAnteilFuss(monat(1, { speicher_ladung_netz_kwh: 0, speicher_solaranteil_prozent: 100 }))).toBe(100)
    expect(solarAnteilFuss(monat(1, { speicher_ladung_netz_kwh: null, speicher_solaranteil_prozent: null }))).toBeNull()
    expect(solarAnteilFuss(null)).toBeNull()
  })
})

describe('Summen', () => {
  it('halten null von 0 getrennt', () => {
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_entladung_kwh: 100, speicher_ladung_kwh: 120 }),
    ])
    const s = summiereSpeicher(zeilen)
    // Weder Vollzyklen (keine Kapazität) noch Ersparnis (keine Finanz-Zeile)
    // liegen vor — beide bleiben null und erscheinen in der Tabelle als „—".
    expect(s.vollzyklen).toBeNull()
    expect(s.ersparnis).toBeNull()
    expect(s.entladung).toBe(100)
  })

  it('summiert Vollzyklen und Ersparnis, sobald sie vorliegen', () => {
    const zeilen = baueSpeicherZeilen([
      monat(1, { speicher_entladung_kwh: 100, speicher_ladung_kwh: 120,
                 speicher_vollzyklen: 2, speicher_ersparnis_euro: 22 }),
      monat(2, { speicher_entladung_kwh: 150, speicher_ladung_kwh: 180,
                 speicher_vollzyklen: 3, speicher_ersparnis_euro: 33 }),
    ])
    const s = summiereSpeicher(zeilen)
    expect(s.vollzyklen).toBe(5)
    expect(s.ersparnis).toBe(55)
  })

  // Harte Regel Nr. 6 (Etappe 1, Lauf 8): eine Summe über einen Teil der Monate heißt «unvollständig», die Auslastung
  // aus ihr zeigt «—» — Fuß- und Saisonzeile. Gegenprobe im selben Test: derselbe Monat mit Entladung 0 ist vollständig.
  it('Summe über einen Teil der Monate: «unvollständig», Auslastung «—»; eine 0 ist ein Wert', () => {
    const jan = monat(1, { speicher_entladung_kwh: 100, speicher_ladung_kwh: 120, speicher_auslastungs_basis_kwh: 310,
                           speicher_vollzyklen: 2, speicher_ersparnis_euro: 22 })
    const feb = (entladung: number | null) => monat(2, {
      speicher_entladung_kwh: entladung, speicher_ladung_kwh: 50, speicher_auslastungs_basis_kwh: 280,
      speicher_vollzyklen: 1, speicher_ersparnis_euro: 11,
    })
    const teil = summiereSpeicher(baueSpeicherZeilen([jan, feb(null)]))
    expect(teil.entladung).toBe(100)
    expect(teil.teilweise).toEqual({ ladung: false, entladung: true, vollzyklen: false, ersparnis: false, basis: false })
    expect(auslastungAus(teil)).toBeNull()
    const { unmount } = render(<JahrSpeicherTabelle monate={[jan, feb(null)]} />)
    const tabellen = screen.getAllByRole('table')
    const fuss = within(within(tabellen[0]).getAllByRole('row').at(-1)!).getAllByRole('cell')
    expect(fuss[1]).toHaveTextContent(/^170$/)
    expect(fuss[2]).toHaveTextContent('100unvollständig')
    expect(fuss[5]).toHaveTextContent('—')
    const winter = within(within(tabellen[1]).getAllByRole('row').at(-1)!).getAllByRole('cell')
    expect(winter[1]).toHaveTextContent('100unvollständig')
    expect(winter[3]).toHaveTextContent('—')
    unmount()

    const voll = summiereSpeicher(baueSpeicherZeilen([jan, feb(0)]))
    expect(voll.teilweise.entladung).toBe(false)
    expect(auslastungAus(voll)).toBeCloseTo(100 / 590 * 100, 6)
    render(<JahrSpeicherTabelle monate={[jan, feb(0)]} />)
    expect(screen.queryByText('unvollständig')).not.toBeInTheDocument()
  })

  // Etappe 1 Lauf 11 (Harte Regel Nr. 6): ein Monat mit Speicher in Betrieb ohne Wert hat keine Zeile — die Zahl steht im
  // Jahr-Kopf, die Gesamtzeile heißt «unvollständig»; den Solar-Anteil bildet der Kopf paarweise (R-Q), die Fußzeile zeigt
  // ihn ohne eigene Regel («—» nur, wenn der Kopf keinen trägt). Gegenprobe: vollständiger Kopf ⇒ kein «unvollständig».
  it('Kopf nennt Monate ohne Wert: «unvollständig»; Solar-Anteil wie der Kopf', () => {
    const zeilen = [monat(1, { speicher_ladung_kwh: 120, speicher_entladung_kwh: 100, speicher_ladung_netz_kwh: 20,
                               speicher_vollzyklen: 2, speicher_ersparnis_euro: 22 })]
    const kopf = (werte: Partial<AktuellerMonatResponse>) => monat(1, {
      speicher_ladung_kwh: 120, speicher_ladung_netz_kwh: 20, speicher_solaranteil_prozent: 83, ...werte })
    const fussZellen = () => within(within(screen.getAllByRole('table')[0]).getAllByRole('row').at(-1)!)
      .getAllByRole('cell')
    const { unmount } = render(<JahrSpeicherTabelle monate={zeilen} kopf={kopf({ speicher_monate_ohne_wert: 1 })} />)
    let fuss = fussZellen()
    expect(fuss[1]).toHaveTextContent('120unvollständig')
    expect(fuss[2]).toHaveTextContent('100unvollständig')
    expect(fuss[4]).toHaveTextContent('83 %')
    expect(fuss[6]).toHaveTextContent('unvollständig')
    unmount()

    const { unmount: weg } = render(<JahrSpeicherTabelle monate={zeilen} kopf={kopf({
      speicher_solaranteil_prozent: null, speicher_monate_ohne_wert: 0 })} />)
    expect(fussZellen()[4]).toHaveTextContent(/^—$/)
    weg()

    render(<JahrSpeicherTabelle monate={zeilen} kopf={kopf({ speicher_monate_ohne_wert: 0 })} />)
    fuss = fussZellen()
    expect(fuss[1]).toHaveTextContent(/^120$/)
    expect(fuss[4]).toHaveTextContent('83 %')
    expect(screen.queryByText('unvollständig')).not.toBeInTheDocument()
  })
})

describe('jahrSpeicherParkIds (N-248)', () => {
  // Der Block „Speicher im Jahr" blieb beim Voll-Park als leere Hülle stehen,
  // weil er allein an `speicherZeilen.length > 0` hing. Das Gate liest jetzt
  // die IDs aus DIESER Datei — die Probe hält beide Seiten zusammen.
  it('nennt nur die Parkbars, die auch gerendert werden', () => {
    // Ein einzelner Monat im Sommerfenster ⇒ Saison-Tabelle existiert.
    const mitSaison = jahrSpeicherParkIds([
      monat(6, { speicher_ladung_kwh: 100, speicher_entladung_kwh: 90 }),
    ])
    expect(mitSaison).toEqual(['tabelle:speicher-monate', 'tabelle:speicher-saison'])
  })

  it('meldet nichts, wenn die Sicht selbst nichts rendert', () => {
    // `JahrSpeicherTabelle` gibt bei null Zeilen `null` zurück — dann darf auch
    // keine ID übrig bleiben, sonst wäre der Block nie wegzuparken.
    expect(jahrSpeicherParkIds([monat(3)])).toEqual([])
  })

  it('lässt die Saison-ID weg, wo keine Saison-Tabelle entsteht', () => {
    // April liegt in KEINEM der beiden Fenster (`sommer` 6–8, `winter` 11–2,
    // am Kanon nachgemessen): die Monatstabelle steht, die Saison-Tabelle
    // nicht. Eine feste Zweier-Liste hätte hier die Hülle stehen lassen —
    // genau die Drift, gegen die das Gate gebaut ist. Deshalb exakt geprüft
    // und nicht „höchstens zwei": eine weiche Schranke wäre auch dann grün,
    // wenn die Ableitung die Saison-ID fälschlich mitliefert.
    expect(jahrSpeicherParkIds([
      monat(4, { speicher_ladung_kwh: 10, speicher_entladung_kwh: 9 }),
    ])).toEqual(['tabelle:speicher-monate'])
  })
})
