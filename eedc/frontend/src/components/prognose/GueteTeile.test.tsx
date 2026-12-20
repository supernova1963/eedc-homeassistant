/**
 * Prognosegüte und Quellen-Vergleich («App: Prognose-Seiten», Stufe C4, O-5 und O-6) — die Bausteine an einer Antwort
 * der Route «guete», wie sie die Route liefert. Der Client rechnet nichts: geprüft wird, dass jede Zahl als Feld der
 * Antwort erscheint, und die Regeln der Darstellung.
 *
 * Zusagen: Marke «noch nicht belastbar» unter 20 gemeinsamen Tagen (mit Gegenprobe) · die Zeile «Monatsmittel» entfällt
 * ohne PVGIS-Prognose mit Satz · der Block «Quellen-Vergleich» nur mit fremder Quelle · eine nicht gezählte Quelle
 * bekommt einen Satz, der zu nichts auffordert (kein «wähle», kein Knopf, kein Link) · ein Tag ohne PV-Messwert steht
 * mit «—», ein Tag mit gemessenen 0 kWh mit 0 · der Wächter-Satz nur, wenn die Korrektur ausgesetzt ist · jede Tabelle
 * nennt ihre eigenen gemeinsamen Tage (Prognosegüte `guete`, Quellen-Vergleich `quellen_vergleich`).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, fireEvent, within } from '@testing-library/react'

import type { GueteAntwort, GueteZeile } from '../../api/prognoseGuete'
import {
  GueteWahl, GueteMindestfall, GueteQuellenVergleich, GueteNichtGezaehlt, GueteTageTabelle, KorrekturNutzen,
} from './GueteTeile'
import { hatQuellenVergleich, type PrognoseGueteVM } from './usePrognoseGuete'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale; die Bausteine lesen die Uhr nicht, die Probe hängt so
// trotzdem an keinem Tag der Maschine.
beforeEach(() => { vi.useFakeTimers(); vi.setSystemTime(new Date('2026-12-10T12:00:00')) })
afterEach(() => { vi.useRealTimers() })

const zeile = (quelle: string, art: 'quelle' | 'vergleich', tagesfehler: number, over: Partial<GueteZeile> = {}): GueteZeile => ({
  quelle, art, tagesfehler_kwh: tagesfehler, schieflage_kwh: -0.4, fehler_je_ertrag_prozent: 18,
  treffer_tage: 21, treffer_prozent: 70, ...over,
})

const antwort = (
  over: Partial<GueteAntwort> = {}, guete: Partial<GueteAntwort['guete']> = {},
  quellen: Partial<GueteAntwort['quellen_vergleich']> = {},
): GueteAntwort => ({
  anlage_id: 1, von: '2026-11-10', bis: '2026-12-09', zeitraum_tage: 30,
  guete: {
    stand: 'vortag', tage: 30, belastbar: true, monatsmittel_fehlt: null,
    erster_tag: '2026-11-08', letzter_tag: '2026-12-09',
    zeilen: [
      zeile('eedc', 'quelle', 2.3), zeile('openmeteo', 'quelle', 3.1),
      zeile('wie_gestern', 'vergleich', 5.7), zeile('monatsmittel', 'vergleich', 6.2),
    ],
    ...guete,
  },
  quellen_vergleich: {
    stand: 'vortag', tage: 30, belastbar: true, monatsmittel_fehlt: null,
    erster_tag: '2026-11-08', letzter_tag: '2026-12-09',
    zeilen: [zeile('eedc', 'quelle', 2.3), zeile('openmeteo', 'quelle', 3.1)],
    ...quellen,
  },
  belastbar_ab_tagen: 20, quellen_nicht_gezaehlt: [], korrektur_nutzen_je_monat: [], grundmenge: {},
  quelle_der_anlage: 'eedc', mitschrift_seit: {}, tage_liste: [], korrektur_status: null,
  ...over,
})

const mitSolcast = (over: Partial<GueteAntwort> = {}) => {
  const a = antwort(over)
  a.quellen_vergleich.zeilen.push(zeile('solcast', 'quelle', 1.9))
  return a
}

describe('O-5 · Prognosegüte im Mindestfall', () => {
  it('zeigt jede Zahl als Feld der Antwort — vier Zeilen, die Grundmenge «gemeinsame Tage»', () => {
    const { container } = render(<GueteMindestfall antwort={antwort()} />)
    const text = container.textContent ?? ''
    // Spaltenplan wie die Tabellen nach Wetterlage und Monat (Flucht, Gernot 12.12.2026): Name 48 %, je Zahl 13 %.
    expect(Array.from(container.querySelectorAll('table col')).map((c) => (c as HTMLElement).style.width)).toEqual(['48%', '13%', '13%', '13%', '13%'])
    for (const name of ['eedc', 'Wetterdienst ohne Korrektur (Open-Meteo)', 'wie gestern', 'Monatsmittel (PVGIS)']) {
      expect(text).toContain(name)
    }
    expect(text).toContain('2,3 kWh')
    expect(text).toContain('6,2 kWh')
    expect(text).toContain('-0,4 kWh')
    expect(text).toContain('70 % (21 T.)')
    // Die gezählten Tage (erster bis letzter gemeinsamer Tag der Tabelle), nicht das Abfrage-Fenster, und der Stand.
    expect(text).toContain('Gezählt über 30 gemeinsame Tage vom 08.11.2026 bis 09.12.2026 · Stand «Vortag» (Vorhersage vom Vorabend):')
    expect(text).not.toContain('10.11.')
    // Keine Reihenfolge nach Rang (O-6 Punkt 1): eedc steht vorn, obwohl Open-Meteo hier nicht besser ist — und die
    // Reihenfolge bleibt, wenn eedc schlechter liegt.
    const schlechter = antwort({}, { zeilen: [zeile('eedc', 'quelle', 9.9), zeile('openmeteo', 'quelle', 1.0)] })
    const zeilen = Array.from(render(<GueteMindestfall antwort={schlechter} />).container.querySelectorAll('tbody tr'))
    expect(zeilen.map((z) => z.textContent)).toEqual([expect.stringContaining('eedc'), expect.stringContaining('Open-Meteo')])
  })

  it('Ansicht «Diagramm» (C5): Balkenfelder je Spalte mit denselben Texten; Schieflage von der Null, Vergleichszeilen grau', () => {
    const a = antwort({}, { tage: 12, belastbar: false, zeilen: [
      zeile('eedc', 'quelle', 2.3, { schieflage_kwh: -1.6 }), zeile('openmeteo', 'quelle', 3.1, { schieflage_kwh: 0.8 }),
      zeile('wie_gestern', 'vergleich', 5.7, { schieflage_kwh: 0 }), zeile('monatsmittel', 'vergleich', 6.2, {
        schieflage_kwh: 3.2, fehler_je_ertrag_prozent: null, treffer_prozent: null, treffer_tage: 0 }),
    ] })
    const { container } = render(<GueteMindestfall antwort={a} ansicht="chart" />)
    expect(container.querySelector('table')).toBeNull()
    const breit = container.querySelector('[data-testid="kennzahlen-balken"] > div') as HTMLElement
    // Ab lg: eine Zeile je Quelle, je Feld der Text wie in der Tabelle.
    expect(breit.querySelectorAll('[data-zeile]')).toHaveLength(4)
    const text = (q: string, f: string) => breit.querySelector(`[data-zeile="${q}"] [data-feld="${f}"]`)?.textContent
    expect(text('eedc', 'tagesfehler')).toBe('2,3 kWh')
    expect(text('eedc', 'schieflage')).toBe('-1,6 kWh')
    expect(text('openmeteo', 'schieflage')).toBe('+0,8 kWh')
    expect(text('eedc', 'treffer')).toBe('70 % (21 T.)')
    // Ab lg bricht der Wert nicht um («100 % (30» / «T.)», Bild 12.12.2026).
    expect((breit.querySelector('[data-zeile="eedc"] [data-feld="treffer"]') as HTMLElement).className).toContain('lg:whitespace-nowrap')
    expect(text('monatsmittel', 'fehler_je_ertrag')).toBe('—')
    // Länge: Betrag relativ zum größten der Spalte (Monatsmittel 6,2 kWh = ganze Spur).
    const balken = (q: string, f: string) => {
      const wert = breit.querySelector(`[data-zeile="${q}"] [data-feld="${f}"]`) as HTMLElement
      return wert.parentElement!.firstElementChild as HTMLElement
    }
    expect((balken('monatsmittel', 'tagesfehler').firstElementChild as HTMLElement).style.width).toBe('100%')
    expect(parseFloat((balken('eedc', 'tagesfehler').firstElementChild as HTMLElement).style.width)).toBeCloseTo(2.3 / 6.2 * 100, 3)
    // Treffer ist ein Anteil der Tage: volle Spur = 100 %, nicht der beste Wert (70 % füllt 70 %).
    expect((balken('eedc', 'treffer').firstElementChild as HTMLElement).style.width).toBe('70%')
    // Schieflage: minus liegt in der linken Hälfte («zu wenig erwartet»), plus in der rechten; 0 ohne Balken.
    const haelften = (q: string) => Array.from(balken(q, 'schieflage').children) as HTMLElement[]
    expect([haelften('eedc')[0].childElementCount, haelften('eedc')[2].childElementCount]).toEqual([1, 0])
    expect([haelften('openmeteo')[0].childElementCount, haelften('openmeteo')[2].childElementCount]).toEqual([0, 1])
    expect([haelften('wie_gestern')[0].childElementCount, haelften('wie_gestern')[2].childElementCount]).toEqual([0, 0])
    expect(container.textContent).toContain('zu wenig erwartet')
    expect(container.textContent).toContain('zu viel erwartet')
    // Farbe: Quellen in ihrer Farbe, Vergleichszeilen grau; ohne Wert kein Balken.
    expect((balken('eedc', 'tagesfehler').firstElementChild as HTMLElement).className).toContain('bg-orange-500')
    expect((balken('wie_gestern', 'tagesfehler').firstElementChild as HTMLElement).className).toContain('bg-gray-400')
    expect(balken('monatsmittel', 'fehler_je_ertrag').childElementCount).toBe(0)
    // Die Sätze über der Tabelle stehen auch über dem Diagramm; unter lg dieselben Werte je Feld (Kästen).
    expect(container.textContent).toContain('Gezählt über 12 gemeinsame Tage')
    expect(container.textContent).toContain('noch nicht belastbar')
    expect(container.querySelectorAll('[data-feld-kasten]')).toHaveLength(4)
    // Gegenprobe: ohne Ansicht steht die Tabelle, kein Balkenfeld.
    const tabelle = render(<GueteMindestfall antwort={a} />).container
    expect(tabelle.querySelector('table')).not.toBeNull()
    expect(tabelle.querySelector('[data-testid="kennzahlen-balken"]')).toBeNull()
  })

  it('setzt unter 20 gemeinsamen Tagen die Marke «noch nicht belastbar» — Gegenprobe ab 20 ohne Marke', () => {
    const unter = render(<GueteMindestfall antwort={antwort({}, { tage: 12, belastbar: false })} />)
    expect(unter.container.textContent).toContain('noch nicht belastbar')
    expect(unter.container.textContent).toContain('Gezählt über 12 gemeinsame Tage')
    unter.unmount()
    const ab = render(<GueteMindestfall antwort={antwort({}, { tage: 20, belastbar: true })} />)
    expect(ab.container.textContent).not.toContain('noch nicht belastbar')
  })

  it('ohne aktive PVGIS-Prognose entfällt die Zeile «Monatsmittel» — mit Satz', () => {
    const a = antwort({}, {
      monatsmittel_fehlt: 'keine_aktive_prognose',
      zeilen: [zeile('eedc', 'quelle', 2.3), zeile('openmeteo', 'quelle', 3.1), zeile('wie_gestern', 'vergleich', 5.7)],
    })
    const { container } = render(<GueteMindestfall antwort={a} />)
    expect(container.textContent).not.toContain('Monatsmittel (PVGIS)')
    expect(container.textContent).toContain('Ohne aktive PVGIS-Prognose für diese Anlage fehlt die Zeile «Monatsmittel».')
    // Gegenprobe: mit Monatsmittel kein Satz.
    expect(render(<GueteMindestfall antwort={antwort()} />).container.textContent).not.toContain('Ohne aktive PVGIS-Prognose')
  })

  it('nennt in der Kopfzeile den Stand der Antwort, nicht die Wahl — beim Umschalten steht noch die vorige Antwort da', () => {
    // Wahl schon «Vortag», die angezeigte Antwort ist noch die für «Abend» (keepPreviousData).
    const vm = { zeitraum: 30, stand: 'vortag', setZeitraum: () => {}, setStand: () => {} } as unknown as PrognoseGueteVM
    const a = antwort({}, { stand: 'abend' }, { stand: 'abend' })
    a.quellen_vergleich.zeilen.push(zeile('noxcast', 'quelle', 2.7))
    const { container } = render(<>
      <GueteWahl vm={vm} />
      <GueteMindestfall antwort={a} />
      <GueteQuellenVergleich antwort={a} />
    </>)
    const text = container.textContent ?? ''
    expect(text.match(/Stand «Abend» \(letzter Prognosewert des Tages\)/g)).toHaveLength(2)   // beide Blöcke
    expect(text).not.toContain('Stand «Vortag» (Vorhersage vom Vorabend)')
    // Gegenprobe: die Erklärung der Wahl folgt der Wahl.
    expect(text).toContain('Stand «Vortag»: für eedc, Open-Meteo und Solcast')
  })

  it('Erklärung «Abend»: NoxCast mit «Prognose heute», die NoxCast um 6 Uhr festschreibt', () => {
    const vm = { zeitraum: 30, stand: 'abend', setZeitraum: () => {}, setStand: () => {} } as unknown as PrognoseGueteVM
    const text = render(<GueteWahl vm={vm} />).container.textContent ?? ''
    expect(text).toContain('für SFML der letzte Stand des Tages; für NoxCast «Prognose heute», die NoxCast um 6 Uhr festschreibt.')
    expect(text).not.toContain('für SFML und NoxCast der letzte Stand des Tages')
  })

  it('ohne einen einzigen gemeinsamen Tag ein Satz statt einer leeren Tabelle', () => {
    const { container } = render(<GueteMindestfall antwort={antwort({}, { tage: 0, belastbar: false, zeilen: [] })} />)
    expect(container.querySelector('table')).toBeNull()
    expect(container.textContent).toContain('noch keinen Tag')
  })

  it('zeigt eine fremde Quelle nicht im Mindestfall — sie gehört in den Quellen-Vergleich', () => {
    const { container } = render(<GueteMindestfall antwort={mitSolcast()} />)
    expect(container.textContent).not.toContain('Solcast')
  })

  it('Zeitraum und Stand gehen als Wahl an den Abruf; der Stand trägt seine Erklärung', () => {
    const gesetzt: unknown[] = []
    const vm = {
      zeitraum: 30, stand: 'vortag', setZeitraum: (t: number) => gesetzt.push(t), setStand: (s: string) => gesetzt.push(s),
    } as unknown as PrognoseGueteVM
    const { getByRole, container } = render(<GueteWahl vm={vm} />)
    fireEvent.click(within(getByRole('group', { name: 'Zeitraum' })).getByRole('button', { name: '90 Tage' }))
    fireEvent.click(within(getByRole('group', { name: 'Stand' })).getByRole('button', { name: 'Mittag' }))
    expect(gesetzt).toEqual([90, 'mittag'])
    expect(container.textContent).toContain('Stand «Vortag»')
  })
})

describe('O-6 · Quellen-Vergleich', () => {
  it('steht nur mit fremder Quelle', () => {
    expect(hatQuellenVergleich(antwort())).toBe(false)
    expect(hatQuellenVergleich(mitSolcast())).toBe(true)
    // Die Quelle der Anlage hält den Block, auch wenn sie für diesen Stand keinen Wert hat.
    expect(hatQuellenVergleich(antwort({ quelle_der_anlage: 'sfml' }))).toBe(true)
    // Eine nur nicht gezählte Quelle öffnet ihn nicht (ihr Satz steht dann im Block «Prognosegüte»).
    expect(hatQuellenVergleich(antwort({ quellen_nicht_gezaehlt: [{ quelle: 'solcast', grund: 'nicht_gewaehlt' }] }))).toBe(false)
    expect(hatQuellenVergleich(null)).toBe(false)
  })

  it('jede gezählte Quelle mit denselben Kennzahlen, die Quelle der Anlage markiert, «seit» für SFML', () => {
    const a = antwort({ quelle_der_anlage: 'sfml', mitschrift_seit: { sfml: '2026-10-09' } })
    a.quellen_vergleich.zeilen.push(zeile('sfml', 'quelle', 1.7))
    const { container } = render(<GueteQuellenVergleich antwort={a} />)
    // Derselbe Spaltenplan wie die Prognosegüte — die Zahlenspalten beider Tabellen fluchten.
    expect(Array.from(container.querySelectorAll('table col')).map((c) => (c as HTMLElement).style.width)).toEqual(['48%', '13%', '13%', '13%', '13%'])
    const zeilen = Array.from(container.querySelectorAll('tbody tr')).map((z) => z.textContent ?? '')
    expect(zeilen).toHaveLength(3) // eedc, Open-Meteo, SFML — keine Vergleichsgrößen
    expect(zeilen[2]).toContain('SFML')
    expect(zeilen[2]).toContain('Quelle dieser Anlage · Mitschrift seit 09.10.2026')
    expect(zeilen[2]).toContain('1,7 kWh')
    expect(zeilen[0]).not.toContain('Quelle dieser Anlage')
    // K2-5: an SFML im Stand «Vortag» der Satz zur Festlegung am Morgen.
    expect(container.textContent).toContain('SFML legt den Wert für morgen am Morgen fest')
    // Keine Empfehlung, kein Rang, keine Sterne — und keine Aufforderung zur Wahl einer Quelle (Gesetzt 5).
    expect(container.textContent).not.toMatch(/am besten|empfehl|★|⭐|wähl/i)
  })

  it('nennt seine eigenen gemeinsamen Tage — eine Quelle mit einem Tag Mitschrift kürzt nur diese Tabelle', () => {
    // Lage der Messung (Produktiv-Kopie mit gestellter Mitschrift): SFML und NoxCast mit einem Tag; die Prognosegüte
    // zählt über ihre 30 Tage, der Quellen-Vergleich über einen.
    const a = antwort({ quelle_der_anlage: 'eedc' }, {}, {
      tage: 1, belastbar: false, erster_tag: '2026-12-09', letzter_tag: '2026-12-09' })
    a.quellen_vergleich.zeilen.push(zeile('sfml', 'quelle', 1.7), zeile('noxcast', 'quelle', 2.7))
    const qv = render(<GueteQuellenVergleich antwort={a} />).container.textContent ?? ''
    expect(qv).toContain('Gezählt über 1 gemeinsamen Tag am 09.12.2026 · Stand «Vortag»')
    expect(qv).toContain('noch nicht belastbar')
    expect(qv).toContain('Eine Quelle mit wenigen Tagen kürzt nur diese Tabelle.')
    // Gegenprobe: die Prognosegüte derselben Antwort nennt ihre 30 Tage, ohne Marke.
    const mf = render(<GueteMindestfall antwort={a} />).container.textContent ?? ''
    expect(mf).toContain('Gezählt über 30 gemeinsame Tage vom 08.11.2026 bis 09.12.2026')
    expect(mf).not.toContain('noch nicht belastbar')
    expect(qv).not.toContain('30 gemeinsame Tage')
    // Zeilen mit Wert, aber kein Tag, an dem jede einen hat: dann nennt der Satz das Abfrage-Fenster.
    const b = antwort({ quelle_der_anlage: 'eedc' }, {}, { tage: 0, belastbar: false, erster_tag: null, letzter_tag: null })
    b.quellen_vergleich.zeilen.push(zeile('noxcast', 'quelle', 2.7))
    expect(render(<GueteQuellenVergleich antwort={b} />).container.textContent).toContain(
      'Kein gemeinsamer Tag im Zeitraum 10.11.–09.12.2026 · Stand «Vortag» (Vorhersage vom Vorabend).')
  })

  it('ohne Wert der fremden Quelle für diesen Stand ein Satz statt einer Tabelle', () => {
    const { container } = render(<GueteQuellenVergleich antwort={antwort({ quelle_der_anlage: 'sfml' })} />)
    expect(container.querySelector('table')).toBeNull()
    expect(container.textContent).toContain('liegt von keiner fremden Quelle eine Prognose für einen Tag mit gemessenem Ertrag vor')
  })

  it('F-21: eine nicht gezählte Quelle bekommt einen Satz je Grund — er fordert zu nichts auf', () => {
    const a = antwort({
      quellen_nicht_gezaehlt: [
        { quelle: 'solcast', grund: 'nicht_gewaehlt' }, { quelle: 'noxcast', grund: 'nicht_gewaehlt' },
        { quelle: 'sfml', grund: 'keine_mitschrift' },
      ],
    })
    const { container } = render(<GueteNichtGezaehlt antwort={a} />)
    const saetze = Array.from(container.querySelectorAll('p')).map((p) => p.textContent ?? '')
    expect(saetze).toEqual([
      'Solcast und NoxCast kommen aus Home Assistant und gehören zu keiner bestimmten Anlage. eedc zeigt jede davon nur'
        + ' an der Anlage, deren Prognosequelle sie ist.',
      'Für SFML schreibt eedc an dieser Anlage keine Stände mit — dafür braucht die Anlage Koordinaten und ein aktives'
        + ' PV-Modul oder Balkonkraftwerk mit eingetragener Leistung (kWp). Deshalb steht hier keine Zeile.',
    ])
    // C5 (Lesedurchgang Punkt 15): im Block «Prognosegüte» steht eine fremde Quelle nie — dort ohne «Deshalb …».
    const imBlockGuete = render(<GueteNichtGezaehlt antwort={a} ort={null} />).container
    expect(Array.from(imBlockGuete.querySelectorAll('p')).map((p) => p.textContent)[1]).toBe(
      'Für SFML schreibt eedc an dieser Anlage keine Stände mit — dafür braucht die Anlage Koordinaten und ein aktives'
        + ' PV-Modul oder Balkonkraftwerk mit eingetragener Leistung (kWp).')
    // Gegenprobe Gesetzt 5: kein «wähle», kein Knopf, kein Sprung.
    expect(container.textContent).not.toMatch(/wähl/i)
    expect(container.querySelector('button, a')).toBeNull()
    // Ohne nicht gezählte Quelle: nichts.
    expect(render(<GueteNichtGezaehlt antwort={antwort()} />).container.innerHTML).toBe('')
  })
})

describe('Tages-Ist neben der Güte', () => {
  const a = antwort({
    tage_liste: [
      { datum: '2026-12-07', ist_kwh: 10.0, grund: null, werte: { eedc: 9.0, openmeteo: 11.5, solcast: 12.0 } },
      { datum: '2026-12-08', ist_kwh: 0.0, grund: null, werte: { eedc: 0.4, openmeteo: 0.6 } },
      { datum: '2026-12-09', ist_kwh: null, grund: 'kein_ist', werte: { eedc: 3.0 } },
    ],
  })

  it('zeigt jeden Tag, jüngster zuerst: ohne PV-Messwert «—», gemessene 0 kWh als 0 — kein Tag fehlt, keiner ist Ausreißer', () => {
    const { container } = render(<GueteTageTabelle antwort={a} />)
    const zeilen = Array.from(container.querySelectorAll('tbody tr')).map((r) =>
      Array.from(r.querySelectorAll('td')).map((td) => td.textContent ?? ''))
    expect(zeilen).toHaveLength(3)
    // Spalten: Tag · Ertrag · eedc · Open-Meteo · wie gestern · Monatsmittel · gezählt
    expect(zeilen[0].slice(0, 4)).toEqual(['09.12.2026', '—', '3,0', '—'])
    expect(zeilen[0][6]).toBe('kein PV-Messwert')
    expect(zeilen[1].slice(0, 4)).toEqual(['08.12.2026', '0,0', '0,4', '0,6'])
    expect(zeilen[1][6]).toBe('ja')
    expect(container.textContent).not.toMatch(/Ausreißer/)
    // Die Spalten sind die Zeilen der Prognosegüte — eine fremde Quelle (Solcast im Wert des 07.12.) hat keine Spalte.
    expect(Array.from(container.querySelectorAll('thead th')).map((th) => th.textContent)).not.toContain('Solcast (kWh)')
    // Die Karten unter sm tragen dasselbe.
    const mobil = Array.from(container.querySelectorAll('.sm\\:hidden')).map((e) => e.textContent ?? '').join(' ')
    // C5 (Lesedurchgang Punkt 25): ohne Wert «—» ohne Einheit; gemessene 0 kWh mit Einheit.
    expect(mobil).not.toContain('— kWh')
    expect(mobil).toContain('09.12.2026—kein PV-Messwert')
    expect(mobil).toContain('0,0 kWh')
  })

  it('HP-3: ein Tag, den der PV-Zähler nicht ganz deckt, nennt seinen eigenen Grund — der Ertrag bleibt «—»', () => {
    const r = antwort({
      tage_liste: [
        { datum: '2026-12-09', ist_kwh: null, grund: 'kein_ist', werte: { eedc: 3.0 } },
        { datum: '2026-12-10', ist_kwh: null, grund: 'pv_randluecke', werte: { eedc: 4.0 } },
      ],
    })
    const { container } = render(<GueteTageTabelle antwort={r} />)
    const zeilen = Array.from(container.querySelectorAll('tbody tr')).map((z) =>
      Array.from(z.querySelectorAll('td')).map((td) => td.textContent ?? ''))
    expect(zeilen[0].slice(0, 2)).toEqual(['10.12.2026', '—'])
    expect(zeilen[0][6]).toBe('PV-Zähler deckt den Tag nicht ganz')
    // Gegenprobe: ein Tag ganz ohne Zeile bleibt «kein PV-Messwert».
    expect(zeilen[1][6]).toBe('kein PV-Messwert')
  })
})

describe('K3-4 · Nutzen der Korrektur und Stand des Wächters', () => {
  it('je Monat der Nutzen aus der Antwort mit eigener Grundmenge', () => {
    const a = antwort({ korrektur_nutzen_je_monat: [{ monat: '2026-11', nutzen_kwh_je_tag: 0.8, tage: 18 }] })
    const { container } = render(<KorrekturNutzen antwort={a} />)
    expect(container.textContent).toContain('November 2026')
    expect(container.textContent).toContain('+0,8 kWh')
    expect(container.textContent).toContain('Tage mit beiden Prognosen')
    expect(container.textContent).not.toContain('ausgesetzt')
  })

  it('den Wächter-Satz nur, wenn die Korrektur ausgesetzt ist — mit seiner Grundmenge (Ist über 0,5 kWh)', () => {
    const aus = render(<KorrekturNutzen antwort={antwort({ korrektur_status: { ausgesetzt: true, tage: 27, fenster_tage: 30 } })} />)
    expect(aus.container.textContent).toContain('Die Korrektur ist zurzeit ausgesetzt: in den letzten 30 Tagen')
    expect(aus.container.textContent).toContain('nur Tage mit mehr als 0,5 kWh Ertrag (27 Tage)')
    aus.unmount()
    const an = render(<KorrekturNutzen antwort={antwort({ korrektur_status: { ausgesetzt: false, tage: 27, fenster_tage: 30 } })} />)
    expect(an.container.textContent).not.toContain('ausgesetzt')
  })
})
