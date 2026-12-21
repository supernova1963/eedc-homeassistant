/**
 * Zählerlücken wie HA — die Tagessicht im Client (Vorlage Fassung 7, §2, Schnitt 9).
 *
 * Fehlt in Home Assistant eine Stundenzeile, steht die Energie der Lücke in der
 * ersten Stunde danach — eedc legt genau das ab und schreibt die Spanne in
 * `StundenWert.spannen`. Der Client
 *
 *  - beschriftet eine solche Zeile in Tabelle und Chart („enthält n Stunden"),
 *  - nimmt die Σ-Zeile „Gesamtverbrauch" vom Server (HA-Formel, R7), weil
 *    Stunden mit verschiedenen Spannen keinen Stundenverbrauch tragen (R6),
 *  - zeigt den Hinweis „Verfügbare Energie" (N-94) **nur noch**, wenn der Tag
 *    etwas verworfen hat (R4) — eine fehlende Stunde allein macht die Summe
 *    nicht mehr zu niedrig,
 *  - sagt in der Reparatur-Rückmeldung, wie viel der neuen PV aus einer Lücke
 *    stammt,
 *  - nimmt in der Tages-Komponenten-Sicht den Zählerpfad vor dem
 *    Leistungspfad (BKW, Sonstiges).
 */
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import {
  TagWerteTabelle, spanneDerZeile, summeVerbrauchTag, verworfenHerkunft,
  zeileOhneEigeneMenge, TEXT_ZEILE_ENTHAELT, TEXT_ZEILE_SPAETER,
} from './TagWerteTabelle'
import { baueChartDaten, stundenTooltipLabel, tagTooltipWert } from './TagVerlaufChart'
import { baueTagesMeldung } from '../../pages/datenCheckerMeldungen'
import { baueTagAlsMonat } from '../../v4/TagKomponenten'
import { tagWerte } from '../../test/factories'
import type { StundenWert, SerieInfo } from '../../api/energie_profil'

const stunde = (h: number, over: Partial<StundenWert> = {}): StundenWert => ({
  stunde: h,
  pv_kw: null, verbrauch_kw: null, einspeisung_kw: null, netzbezug_kw: null,
  batterie_kw: null, waermepumpe_kw: null, wallbox_kw: null,
  ueberschuss_kw: null, defizit_kw: null,
  temperatur_c: null, globalstrahlung_wm2: null, soc_prozent: null,
  komponenten: null, wp_starts_anzahl: null, wp_betriebsstunden: null,
  ...over,
})

describe('spanneDerZeile — wie viele reale Stunden trägt die Zeile?', () => {
  it('1 ohne Spanne (die Zeile trägt ihre Stunde)', () => {
    expect(spanneDerZeile(stunde(3))).toBe(1)
    expect(spanneDerZeile(undefined)).toBe(1)
  })
  it('die größte Spanne über die Achsen', () => {
    expect(spanneDerZeile(stunde(3, { spannen: { pv: 3, netzbezug: 2 } }))).toBe(3)
  })
})

describe('summeVerbrauchTag — die Σ-Zeile ist der Tageswert vom Server (R7)', () => {
  it('Server-Wert gewinnt über die Stundensumme', () => {
    expect(summeVerbrauchTag(4.0, 12.5)).toBe(12.5)
  })
  it('Server sagt „nicht bildbar" ⇒ „—"', () => {
    expect(summeVerbrauchTag(4.0, null)).toBeNull()
  })
  it('ohne Tageswert bleibt die Stundensumme', () => {
    expect(summeVerbrauchTag(4.0, undefined)).toBe(4.0)
  })
})

describe('verworfenHerkunft — Hinweis N-94 nur bei verworfener Menge', () => {
  it('schweigt ohne verworfen und bei leerem {}', () => {
    expect(verworfenHerkunft(undefined)).toBeUndefined()
    expect(verworfenHerkunft(null)).toBeUndefined()
    expect(verworfenHerkunft({})).toBeUndefined()
  })
  it('schweigt bei einer Achse, die nicht in „Verfügbare Energie" eingeht', () => {
    expect(verworfenHerkunft({ wallbox: 1906.5, einspeisung: 33 })).toBeUndefined()
  })
  it('nennt verworfene PV (Lab 24.05.2026: SMA 37 kWh)', () => {
    const h = verworfenHerkunft({ pv: 37, einspeisung: 33 })
    expect(h).toBeDefined()
    expect(JSON.stringify(h)).toContain('PV 37,0 kWh')
  })
})

describe('TagWerteTabelle — gerendert', () => {
  // Ein-Achsen-Lücke (Lab 06.11.2025): Netzbezug trägt in Stunde 10 neun Stunden,
  // PV und Einspeisung eine ⇒ R6: kein Stundenverbrauch in dieser Zeile; der
  // Tag hat trotzdem einen Gesamtverbrauch nach HA-Formel.
  const daten: StundenWert[] = [
    stunde(9, { pv_kw: 1.0, netzbezug_kw: 0.2, einspeisung_kw: 0.1, verbrauch_kw: 1.1 }),
    stunde(10, { pv_kw: 1.5, netzbezug_kw: 4.0, einspeisung_kw: 0.2, verbrauch_kw: null, spannen: { netzbezug: 9 } }),
    // Stunde 11 fehlt ganz — früher löste das den N-94-Hinweis aus.
    stunde(12, { pv_kw: 2.0, netzbezug_kw: 0.1, einspeisung_kw: 0.4, verbrauch_kw: 1.7 }),
  ]
  // `erzeugerSerien` wird hier wie in `CockpitTagV4` übergeben. Bis N-566 (26.09.2026)
  // war das Pflicht: der Default `= []` im Parameter lief je Render neu in den
  // Spalten-Effekt — Endlosschleife ohne die Prop. Seitdem ist der Default eine
  // Modul-Konstante; die Probe ohne Prop steht in `n566ArrayDefault.test.tsx`.
  const KEINE: SerieInfo[] = []

  it('Σ „Gesamtverbrauch" = Server-Tageswert, nicht die Stundensumme', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2025-11-06" gesamtverbrauchTag={9.6} verworfen={{}} />)
    expect(screen.getAllByText('9,60')).toHaveLength(1)
    // Die Stundensumme wäre 2,80. Sie steht jetzt nur noch EINMAL da — in der
    // Spalte „Restverbrauch" (bis 03.10.2026 „Hausverbrauch"; 1,10 + 1,70), nicht mehr unter „Gesamtverbrauch".
    expect(screen.getAllByText('2,80')).toHaveLength(1)
  })

  it('Gegenprobe: ohne Server-Tageswert trägt die Σ-Zeile die Stundensumme', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2025-11-06" verworfen={{}} />)
    expect(screen.queryByText('9,60')).toBeNull()
    expect(screen.getAllByText('2,80')).toHaveLength(2)
  })

  it('beschriftet die gebündelte Zeile mit ihrer Spanne', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2025-11-06" gesamtverbrauchTag={9.6} verworfen={{}} />)
    expect(screen.getByText(/enthält 9 h/)).toBeInTheDocument()
    expect(screen.getAllByText(/enthält/)).toHaveLength(1)
  })

  it('kein Hinweis „Verfügbare Energie" bei fehlender Stunde, solange nichts verworfen ist', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2025-11-06" gesamtverbrauchTag={9.6} verworfen={{}} />)
    expect(screen.queryByText(/unplausible Zählermenge/)).toBeNull()
    expect(screen.queryByText(/nicht jede Stunde/i)).toBeNull()
  })

  it('Hinweis erscheint bei verworfener PV', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2025-11-06" gesamtverbrauchTag={9.6} verworfen={{ pv: 37 }} />)
    expect(screen.getAllByText(/unplausible Zählermenge/).length).toBeGreaterThan(0)
  })
})

describe('Tagesverlauf-Chart — gebündelter Balken ist beschriftet', () => {
  const daten: StundenWert[] = [
    stunde(3, { pv_kw: 0, netzbezug_kw: 1.0, einspeisung_kw: 0, spannen: { netzbezug: 2 } }),
    stunde(4, { pv_kw: 0, netzbezug_kw: 0.4, einspeisung_kw: 0 }),
  ]
  const punkte = baueChartDaten({
    daten, extraErzeuger: [], extraVerbraucher: [], erzeugerSerien: [],
    pvAufgeschluesselt: false, zeigePvRest: false,
  })

  // HA-Bauform S4 (S4-E2 A): die Achse nennt die Stunde als Bereich — ein Bestandstag (ohne `raster` = Ende) trägt im
  // Slot 3 die Stunde [2, 3) ⇒ „2–3".
  it('der Tooltip nennt die Spanne des gebündelten Balkens (neutral für Lücke und Stillstand, N-799)', () => {
    expect(stundenTooltipLabel('2–3', punkte)).toBe('2–3 · enthält 2 Stunden (in Home Assistant nachgetragen)')
  })
  it('eine gewöhnliche Stunde bleibt der Bereich', () => {
    expect(stundenTooltipLabel('3–4', punkte)).toBe('3–4')
  })
  it('die Achse trägt den Bereich (keine lange Beschriftung am Tick)', () => {
    expect(punkte[3].stunde).toBe('2–3')
  })
})

describe('Erfassungs-Stillstand (N-799, E-11 a) — Nachtragszeile n > 1, Nullzeile n = 0', () => {
  // Kanal-Tag (Beginn-Raster): die Erfassung stand in Stunde 6 und 7, Stunde 8 trägt den Nachtrag (n = 3).
  const daten: StundenWert[] = [
    stunde(6, { pv_kw: 0, netzbezug_kw: 0, einspeisung_kw: 0, raster: 'beginn', spannen: { pv: 0, netzbezug: 0, einspeisung: 0 } }),
    stunde(7, { pv_kw: 0, netzbezug_kw: 0, einspeisung_kw: 0, raster: 'beginn', spannen: { pv: 0, netzbezug: 0, einspeisung: 0 } }),
    stunde(8, { pv_kw: 3.0, netzbezug_kw: 1.2, einspeisung_kw: 0.4, raster: 'beginn', spannen: { pv: 3, netzbezug: 3, einspeisung: 3 } }),
    stunde(9, { pv_kw: 1.0, netzbezug_kw: 0.1, einspeisung_kw: 0.2, raster: 'beginn' }),
  ]
  const KEINE: SerieInfo[] = []

  it('zeileOhneEigeneMenge liest nur die Marke 0', () => {
    expect(zeileOhneEigeneMenge(daten[0])).toBe(true)
    expect(zeileOhneEigeneMenge(daten[2])).toBe(false)
    expect(zeileOhneEigeneMenge(daten[3])).toBe(false)
    expect(zeileOhneEigeneMenge(undefined)).toBe(false)
    // spanneDerZeile bleibt ≥ 1 — die Nullzeile ist keine Mehr-Stunden-Zeile
    expect(spanneDerZeile(daten[0])).toBe(1)
  })

  it('Tabelle: Nullzeilen «· in späterer Zeile», Nachtragszeile «· enthält 3 h», beide mit Tooltip', () => {
    render(<TagWerteTabelle daten={daten} extraSerien={KEINE} erzeugerSerien={KEINE} datum="2026-11-12" verworfen={{}} />)
    expect(screen.getAllByText(/in späterer Zeile/)).toHaveLength(2)
    expect(screen.getAllByText(/enthält 3 h/)).toHaveLength(1)
    expect(screen.getAllByTitle(TEXT_ZEILE_SPAETER)).toHaveLength(2)
    expect(screen.getAllByTitle(TEXT_ZEILE_ENTHAELT(3))).toHaveLength(1)
    expect(TEXT_ZEILE_ENTHAELT(3)).toContain('Lücke oder einem Stillstand')
  })

  it('Chart: Tooltip neutral, Nullzeile nennt die spätere Stunde', () => {
    const p = baueChartDaten({
      daten, extraErzeuger: [], extraVerbraucher: [], erzeugerSerien: [], pvAufgeschluesselt: false, zeigePvRest: false,
    })
    expect(stundenTooltipLabel('6–7', p)).toBe('6–7 · Energie in einer späteren Stunde (Erfassung stand)')
    expect(stundenTooltipLabel('8–9', p)).toBe('8–9 · enthält 3 Stunden (in Home Assistant nachgetragen)')
    expect(stundenTooltipLabel('9–10', p)).toBe('9–10')
  })
})

describe('Tagesverlauf-Chart — Stunde als Bereich je Raster (HA-Bauform S4, S4-E2 A)', () => {
  const bau = (raster?: 'beginn' | 'ende') => baueChartDaten({
    daten: [stunde(11, { pv_kw: 2.0, raster }), stunde(23, { pv_kw: 0, raster })],
    extraErzeuger: [], extraVerbraucher: [], erzeugerSerien: [], pvAufgeschluesselt: false, zeigePvRest: false,
  })
  it('Kanal-Tag (Beginn): Stunde 11 ist „11–12", Stunde 23 „23–24", auch die Stunden ohne Zeile', () => {
    const p = bau('beginn')
    expect([p[11].stunde, p[23].stunde, p[0].stunde]).toEqual(['11–12', '23–24', '0–1'])
  })
  it('Bestandstag (Ende): Slot 11 ist „10–11", Slot 0 „23–24"', () => {
    const p = bau('ende')
    expect([p[11].stunde, p[0].stunde]).toEqual(['10–11', '23–24'])
  })
})

/**
 * Harte Regel «Zähler und HA-Parität» Nr. 2 b, Nr. 4, Nr. 6 (21.12.2026): die Linie «Verfügbare Energie» trägt die
 * Regel der Stundentabelle (`verfuegbareEnergie`) — ohne Summanden mit Wert kein Punkt (und keine überbrückte Lücke),
 * sonst die Summe der vorhandenen; eine gemessene 0 bleibt 0. Die Flächen bleiben für die Zeichnung auf der Nulllinie;
 * der Tooltip zeigt für eine Reihe ohne Wert keine Zahl.
 */
describe('Tagesverlauf-Chart — Verfügbare Energie ohne Wert ist keine 0', () => {
  const BKW: SerieInfo[] = [{ key: 'bkw_7', label: 'Balkon', typ: 'balkonkraftwerk', kategorie: 'pv', seite: 'quelle' }]
  it('Lücke ohne Wert und ohne Zeile, echte 0 bleibt 0, Summe der vorhandenen; Tooltip ohne erfundene 0', () => {
    const p = baueChartDaten({
      daten: [
        stunde(2, { netzbezug_kw: 0.3 }),                       // Zeile, aber kein Summand mit Wert
        stunde(3, { pv_kw: 0, batterie_kw: null }),             // gemessene PV-0
        stunde(4, { batterie_kw: -0.8 }),                       // Ladung: Wert mit Entladung 0
        stunde(5, { batterie_kw: 0.4 }),                        // nur Entladung
        stunde(6, { pv_kw: 1.0, batterie_kw: 0.5, komponenten: { bkw_7: 0.2 } }),
        stunde(7, { pv_kw: 1.0, netzbezug_kw: 0.15, einspeisung_kw: 0.12, verbrauch_kw: 1.03 }), // beide Richtungen
      ],
      extraErzeuger: BKW, extraVerbraucher: [], erzeugerSerien: [], pvAufgeschluesselt: false, zeigePvRest: false,
    })
    expect(p[0].gesamterzeugung).toBeNull()                    // Stunde ohne Zeile
    expect(p[2].gesamterzeugung).toBeNull()                    // Zeile ohne Summanden mit Wert (vorher 0)
    expect(p[3].gesamterzeugung).toBe(0)                       // Gegenprobe: echte 0 bleibt 0
    expect(p[4].gesamterzeugung).toBe(0)
    expect(p[5].gesamterzeugung).toBe(0.4)
    expect(p[6].gesamterzeugung).toBe(1.7)
    // Flächen bleiben für die Zeichnung auf der Nulllinie.
    expect([p[2].pv, p[2].bat_pos, p[2].bkw_7]).toEqual([0, 0, 0])

    // Tooltip: «kein Wert» und Nulllinie stehen nicht da, ein Wert schon — nie «0,00» für eine Reihe ohne Wert.
    expect(tagTooltipWert(null)).toBeNull()
    expect(tagTooltipWert(undefined)).toBeNull()
    expect(tagTooltipWert(p[2].pv as number)).toBeNull()
    expect(tagTooltipWert(1.7)).toBe('▲ 1,70 kW')
    expect(tagTooltipWert(-0.4)).toBe('▼ 0,40 kW')

    // Netz (Harte Regel Nr. 1, 21.12.2026): beide Richtungen einer Stunde stehen getrennt mit dem Wert ihres Zählers
    // wie in der Tabelle — nicht verrechnet (vorher eine Fläche ▲ 0,03). Der Stapel bleibt im Gleichgewicht.
    expect(p[7].netz_pos).toBe(0.15)
    expect(p[7].netz_neg).toBe(-0.12)
    expect(tagTooltipWert(p[7].netz_pos as number)).toBe('▲ 0,15 kW')
    expect(tagTooltipWert(p[7].netz_neg as number)).toBe('▼ 0,12 kW')
    const quellen = (p[7].pv as number) + (p[7].bat_pos as number) + (p[7].netz_pos as number)
    const senken = (p[7].hausverbrauch as number) + (p[7].bat_neg as number) + (p[7].netz_neg as number)
    expect(quellen + senken).toBeCloseTo(0, 10)
    // Gegenprobe: eine Stunde ohne Netzwert liegt auf der Nulllinie und zeigt keine Zahl.
    expect([p[3].netz_pos, Math.abs(p[3].netz_neg as number)]).toEqual([0, 0])
    expect(tagTooltipWert(p[3].netz_neg as number)).toBeNull()
  })
})

describe('Reparatur-Rückmeldung — Δ „aus einer Lücke"', () => {
  it('nennt den Anteil aus einer Lücke', () => {
    const m = baueTagesMeldung({ pv_kwh_alt: 10, pv_kwh_neu: 28, pv_kwh_aus_luecke: 18 }, '2025-11-05')
    expect(m.text).toContain('PV 10,0 → 28,0 kWh (davon 18,0 kWh aus einer Lücke in Home Assistant)')
  })
  it('schweigt ohne Lücken-Anteil (auch bei älterem Backend)', () => {
    expect(baueTagesMeldung({ pv_kwh_alt: 10, pv_kwh_neu: 28, pv_kwh_aus_luecke: 0 }, '2025-11-05').text)
      .not.toContain('Lücke')
    expect(baueTagesMeldung({ pv_kwh_alt: 10, pv_kwh_neu: 28 }, '2025-11-05').text).not.toContain('Lücke')
  })
})

describe('Tages-Komponenten — Zählerpfad vor Leistungspfad (§2)', () => {
  const BKW: SerieInfo[] = [{ key: 'bkw_7', label: 'Balkon', typ: 'balkonkraftwerk', kategorie: 'pv', seite: 'quelle' }]
  const stundenBkw = [stunde(12, { komponenten: { bkw_7: 1.2 } })]

  it('BKW aus dem Tageswert (Zählerpfad), wenn der Server ihn hat', () => {
    const d = baueTagAlsMonat(tagWerte('2025-11-06', { bkw: 3.4 }), stundenBkw, BKW)
    expect(d.bkw_erzeugung_kwh).toBe(3.4)
  })
  it('Rückfall auf die Stunden, wenn der Tag keinen Wert trägt (Gerät ohne Zähler)', () => {
    const d = baueTagAlsMonat(tagWerte('2025-11-06', { bkw: null }), stundenBkw, BKW)
    expect(d.bkw_erzeugung_kwh).toBe(1.2)
  })
  // Harte Regel «Zähler und HA-Parität» Nr. 2 c / Nr. 4: eine 0 des Zählers bleibt 0 (kein Rückfall auf die Leistung);
  // ein Balkonkraftwerk mit Zähler ohne Zeile bleibt «—» (Gegenprobe: ohne Zähler der Rückfall oben).
  it('BKW-Zähler mit 0 bleibt 0, BKW mit Zähler ohne Zeile bleibt «—»', () => {
    expect(baueTagAlsMonat(tagWerte('2025-11-06', { bkw: 0 }), stundenBkw, BKW).bkw_erzeugung_kwh).toBe(0)
    const mitZaehler: SerieInfo[] = [{ ...BKW[0], zaehler: true }]
    expect(baueTagAlsMonat(tagWerte('2025-11-06', { bkw: null }), stundenBkw, mitZaehler).bkw_erzeugung_kwh).toBeNull()
  })
  it('Sonstiges aus dem Tageswert', () => {
    const d = baueTagAlsMonat(
      tagWerte('2025-11-06', { sonstiges_erzeugung: 5.5, sonstiges_verbrauch: 2.0 }), [], [],
    )
    expect(d.sonstiges_erzeugung_kwh).toBe(5.5)
    expect(d.sonstiges_verbrauch_kwh).toBe(2.0)
  })
  // HP-1 (docs/HA-PARITAET.md, Regel Nr. 4): ein Gerät MIT Zähler, dessen Quelle am Tag keine Zeile führt, wird nicht aus der
  // Leistung gefüllt — es bleibt «—»; ein Gerät OHNE Zähler behält den Rückfall auf die Stunden (diese Etappe unverändert).
  const SONST: SerieInfo[] = [
    { key: 'sonstiges_8', label: 'BHKW', typ: 'sonstiges', kategorie: 'sonstige', seite: 'quelle', zaehler: true },
    { key: 'sonstiges_9', label: 'Pool', typ: 'sonstiges', kategorie: 'sonstige', seite: 'senke' },
  ]
  const stundenSonst = [stunde(12, { komponenten: { sonstiges_8: 2.5, sonstiges_9: -1.5 } })]
  it('Sonstiges ohne Tageswert: Gerät mit Zähler bleibt «—», Gerät ohne Zähler aus den Stunden', () => {
    const d = baueTagAlsMonat(tagWerte('2025-11-06', { sonstiges_erzeugung: null, sonstiges_verbrauch: null }),
      stundenSonst, SONST)
    expect(d.sonstiges_erzeugung_kwh).toBeNull()
    expect(d.sonstiges_verbrauch_kwh).toBe(1.5)
  })
  // Harte Regel Nr. 2 c: in der Geräteliste steht ein Gerät mit Zähler auch mit 0, wenn eine Stunde seinen Schlüssel
  // trägt; ohne jeden Wert fehlt es. Ein Gerät ohne Zähler nur mit Menge (wie bisher).
  it('Geräteliste: Gerät mit Zähler und 0 steht da, ohne Wert nicht; ohne Zähler nur mit Menge', () => {
    const null0 = [stunde(12, { komponenten: { sonstiges_8: 0, sonstiges_9: 0 } })]
    const liste = baueTagAlsMonat(tagWerte('2025-11-06'), null0, SONST).sonstiges_geraete ?? []
    expect(liste.map((g) => [g.bezeichnung, g.erzeugung_kwh ?? g.verbrauch_kwh])).toEqual([['BHKW', 0]])
    expect(baueTagAlsMonat(tagWerte('2025-11-06'), [stunde(12, { komponenten: {} })], SONST).sonstiges_geraete)
      .toEqual([])
  })
})

describe('Kompressor-Starts und Betriebsstunden am Tag — der Tageswert der Antwort (Nachtrag F, N1)', () => {
  // Messung `golden-master/funde-f-2026-11-23/test_mess_n1_kachel.py` (aggregate_day, Stände in sensor_snapshots):
  // 5 Starts / 0,5 h am Vortag 23–24 Uhr ⇒ Stunden Σ 5 / 0,5, Tageswert (Kalendertag) 0 / 0 ⇒ `wp_starts` 0 (seit der
  // Harten Regel «Zähler und HA-Parität» Nr. 2: ein Zähler mit 0 ist 0, nicht «—»); ohne Schlüssel null.
  const nacht = [stunde(0, { wp_starts_anzahl: 5, wp_betriebsstunden: 0.5 })]

  it('Starts am Vortag 23–24 Uhr zählen nicht zum Tag (Kalendertag wie Home Assistant und Monat)', () => {
    const d = baueTagAlsMonat(tagWerte('2026-10-28', { wp_starts: 0, wp_betriebszeit_min: 0 }), nacht, [])
    expect(d.wp_starts_summe_monat).toBe(0)
    expect(d.wp_betriebsstunden_summe_monat).toBe(0)
    const ohne = baueTagAlsMonat(tagWerte('2026-10-28', { wp_starts: null, wp_betriebszeit_min: null }), nacht, [])
    expect(ohne.wp_starts_summe_monat).toBeNull()
    expect(ohne.wp_betriebsstunden_summe_monat).toBeNull()
  })
  it('Starts am Tag 23–24 Uhr zählen zum Tag, obwohl die Stunden sie erst am Folgetag tragen', () => {
    const d = baueTagAlsMonat(tagWerte('2026-10-28', { wp_starts: 3, wp_betriebszeit_min: 45 }), [], [])
    expect(d.wp_starts_summe_monat).toBe(3)
    expect(d.wp_betriebsstunden_summe_monat).toBe(0.75)
  })
})
