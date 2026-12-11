/**
 * Prognosen-Vergleich auf dem Handy — Karten statt Wegnahme (N-127).
 *
 * Bis v4.0.8 stand um KPI-Matrix, Genauigkeits-Tracking und 7-Tage-Vergleich
 * ein `DatendichtFallback`: unter `sm` ersetzte er die Tabelle durch einen
 * Hinweiskasten („bitte Gerät ins Querformat drehen oder Desktop verwenden"),
 * im Querformat durch „Auflösung zu gering". Der Inhalt war mobil **nicht**
 * erreichbar — was die Mobile-Regel ausschließt (Gernot, 2026-05-31:
 * „nichts wird auf Mobile unerreichbar, nur de-priorisiert").
 *
 * jsdom hat keine Media-Queries: geprüft wird deshalb, dass **beide**
 * Render-Pfade im DOM stehen (Tabelle in `hidden sm:block`, Karten in
 * `sm:hidden`) und dass die Karten dieselben Zahlen tragen wie die Tabelle.
 * Der Hinweistext selbst darf nirgends mehr vorkommen — das ist die Zusage.
 *
 * Dazu N-128: die relative Abweichung ist gekappt. Das Genauigkeits-Tracking (N-782 Zeitpunkt, Päckchen CC Empfehlung
 * und Wächter-Zeile) ist mit O-5 (Stufe C4) entfallen: Stand, Wächter-Satz und Mobil-Karten der Prognosegüte prüft
 * `GueteTeile.test.tsx`; eine Empfehlung gibt es nicht mehr (O-6).
 */
import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'

import { PvgKpiMatrix, PvgNichtGezaehlt } from './PrognoseVergleichTeile'
import { Pvg24hTabelle } from './PrognoseVergleichTabellen'
import { Pvg7TageTabelle } from './PrognoseVergleichTabellen'
import type { PrognoseVergleichVM } from './usePrognoseVergleich'
import type { PrognosenVergleich, VergleichsTageAntwort, VergleichsTag, StundenProfilEintrag } from '../../api/aussichten'

const profil = (werte: Record<number, number | null>): StundenProfilEintrag[] =>
  Object.entries(werte).map(([h, kw]) => ({ stunde: Number(h), kw, p10_kw: null, p90_kw: null }))

const daten = (over: Partial<PrognosenVergleich> = {}): PrognosenVergleich => ({
  openmeteo_heute_kwh: 12.4, openmeteo_morgen_kwh: 9.1, openmeteo_uebermorgen_kwh: 7.7,
  openmeteo_tage: [], openmeteo_tageshaelften: [],
  eedc_heute_kwh: 12.0, eedc_morgen_kwh: 8.8, eedc_uebermorgen_kwh: 7.4,
  eedc_stundenprofil: profil({ 10: 3.5 }), eedc_lernfaktor: 0.97, eedc_lernfaktor_stufe: 'gut',
  eedc_prognose_basis: 'eedc', eedc_tageshaelften: [],
  solcast_verfuegbar: true, solcast_status: 'ok', solcast_hinweis: null, solcast_quelle: 'api',
  solcast_heute_kwh: 11.0, solcast_p10_kwh: null, solcast_p90_kwh: null,
  solcast_morgen_kwh: 8.2, solcast_morgen_p10_kwh: null, solcast_morgen_p90_kwh: null,
  solcast_uebermorgen_kwh: 6.9,
  solcast_stundenprofil: profil({ 10: 3.4 }), solcast_tage: [],
  solcast_tageshaelften: [null, { vormittag_kwh: 8.2, nachmittag_kwh: 0.0 }, null],
  ist_heute_kwh: 3.93, ist_stundenprofil: profil({ 9: 2.69 }), ist_tageshaelfte: null,
  verbleibend_kwh: null, verbleibend_om_kwh: null, verbleibend_eedc_kwh: null, verbleibend_solcast_kwh: null,
  openmeteo_stundenprofil: profil({ 10: 3.5 }),
  solcast_letzter_abruf: null, openmeteo_modell: 'icon_d2', aktuelle_stunde: 10,
  ...over,
})

/** Ein zurückliegender Tag des 7-Tage-Vergleichs, wie ihn die Güte-Route liefert (Stufe C4, O-10). */
const tag = (datum: string, ist_kwh: number | null, werte: Record<string, number>): VergleichsTag => ({
  datum, ist_kwh, grund: null, werte, wetter_symbol: null, temperatur_max_c: null,
})

const vergleichsTage = (tage?: VergleichsTag[]): VergleichsTageAntwort => ({
  tage_liste: tage ?? [
    tag('2026-08-03', 12.0, { openmeteo: 14.0, eedc: 13.6, solcast: 12.9 }),
    tag('2026-08-04', 10.5, { openmeteo: 11.0, eedc: 10.7, solcast: 10.2, sfml: 11.5 }),
  ],
  lernfaktor_lerntage: null,
})

const vmVon = (over: Partial<PrognosenVergleich> = {}, t?: VergleichsTageAntwort) => ({
  data: daten(over),
  vergleichsTage: t ?? vergleichsTage(),
  anlageId: 1,
  reload: () => {},
} as unknown as PrognoseVergleichVM)

/** Der mobile Pfad: alles unterhalb eines `sm:hidden`-Containers. */
const mobilText = (container: HTMLElement): string =>
  Array.from(container.querySelectorAll('.sm\\:hidden')).map(e => e.textContent ?? '').join(' ')

/** Der Breit-Pfad: die Tabelle, versteckt bis `sm`. */
const breitContainer = (container: HTMLElement) => container.querySelector('.hidden.sm\\:block')

describe('Prognosen-Vergleich mobil — beide Render-Pfade, kein Wegsperren', () => {
  it.each([
    ['KPI-Matrix', (vm: PrognoseVergleichVM) => <PvgKpiMatrix vm={vm} />],
    ['7-Tage-Vergleich', (vm: PrognoseVergleichVM) => <Pvg7TageTabelle vm={vm} />],
  ])('%s: Tabelle ab sm UND Karten darunter', (_name, renderBlock) => {
    const { container } = render(renderBlock(vmVon()))

    const breit = breitContainer(container)
    expect(breit, 'die Tabelle bleibt der Breit-Pfad').not.toBeNull()
    expect(breit!.querySelector('table')).not.toBeNull()

    // Die Karten stehen daneben — und tragen echte Werte, keinen Ersatztext.
    const mobil = mobilText(container)
    expect(mobil.length).toBeGreaterThan(0)
    expect(mobil).not.toMatch(/Querformat|Desktop verwenden|Auflösung zu gering/)
  })

  it('der Ersatztext ist nirgends mehr im DOM', () => {
    for (const block of [
      <PvgKpiMatrix vm={vmVon()} key="a" />,
      <Pvg7TageTabelle vm={vmVon()} key="c" />,
    ]) {
      const { container } = render(block)
      expect(container.textContent).not.toMatch(/bitte Gerät ins Querformat drehen/)
    }
  })

  it('KPI-Matrix: je Tag eine Karte mit allen Quellen', () => {
    const { container } = render(<PvgKpiMatrix vm={vmVon()} />)
    const mobil = mobilText(container)

    expect(mobil).toContain('Heute')
    expect(mobil).toContain('Morgen')
    expect(mobil).toContain('Übermorgen')
    // Dieselben Zahlen wie in der Tabelle — Morgen über alle drei Quellen.
    expect(mobil).toContain('9,1')   // OpenMeteo
    expect(mobil).toContain('8,8')   // eedc
    expect(mobil).toContain('8,2')   // Solcast
    // Die Tageshälften reisen als Zusatz mit, statt zu verschwinden.
    expect(mobil).toContain('VM/NM')
  })

  it('7-Tage-Vergleich: Karte je Tag, SFML mit Δ wie jede Quelle (Stufe C4, O-10)', () => {
    const { container } = render(
      <Pvg7TageTabelle vm={vmVon({ sfml_verfuegbar: true } as Partial<PrognosenVergleich>)} />
    )
    const mobil = mobilText(container)

    expect(mobil).toContain('Open-Meteo')       // C5 (Lesedurchgang Punkt 24): in der Karte der volle Name
    expect(mobil).toContain('Solcast')
    expect(mobil).toContain('SFML')
    // SFML 11,5 gegen IST 10,5 am 04.08. — bis zur Stufe C4 stand SFML hier ohne Einwertung.
    expect(mobil).toContain('▲ 1,0 (10 %)')
  })
})

describe('N-128 — die relative Abweichung ist gekappt', () => {
  // Seit O-5 (Stufe C4) trägt der 7-Tage-Vergleich die Probe — das Genauigkeits-Tracking ist entfallen.
  it('zeigt „> 999 %" statt einer vierstelligen Prozentzahl', () => {
    // Ausfalltag: IST 0,2 kWh, Prognosen im normalen Bereich.
    const t = vergleichsTage([tag('2026-08-04', 0.2, { openmeteo: 5.0, eedc: 4.8, solcast: 4.5 })])
    const { container } = render(<Pvg7TageTabelle vm={vmVon({}, t)} />)

    expect(container.textContent).toContain('> 999 %')
    expect(container.textContent).not.toMatch(/\(\d{4,} %\)/)
    // Der absolute Wert bleibt unangetastet — dort steht die Größenordnung.
    expect(container.textContent).toContain('▲ 4,8')
  })

  it('lässt gewöhnliche Prozentzahlen unverändert', () => {
    const { container } = render(<Pvg7TageTabelle vm={vmVon()} />)

    expect(container.textContent).toContain('(5 %)')
    expect(container.textContent).not.toContain('> 999 %')
  })
})

// Regel F-21 (N-869): ohne Solcast an dieser Anlage nennt der Block «Tages-/Stundenprofil» den Grund mit dem Satz der
// Prognosegüte — keine Solcast-Spalte, keine Solcast-Zahl, kein Knopf.
describe('N-869 — Solcast aus Home Assistant an einer Anlage, an der es nicht zählt', () => {
  const ohneSolcast: Partial<PrognosenVergleich> = {
    solcast_verfuegbar: false, solcast_status: null, solcast_hinweis: null, solcast_quelle: null,
    solcast_heute_kwh: null, solcast_morgen_kwh: null, solcast_uebermorgen_kwh: null,
    solcast_stundenprofil: [], solcast_tage: [], solcast_tageshaelften: [null, null, null],
    quellen_nicht_gezaehlt: [{ quelle: 'solcast', grund: 'nicht_gewaehlt' }],
  }

  it('nennt den Grund im Satz der Prognosegüte; die Matrix und die Tabellen tragen kein Solcast', () => {
    const vm = vmVon(ohneSolcast, vergleichsTage([tag('2026-08-04', 10.5, { openmeteo: 11.0, eedc: 10.7 })]))
    const satz = render(<PvgNichtGezaehlt vm={vm} />).container.textContent
    expect(satz).toBe('Solcast kommt aus Home Assistant und gehört zu keiner bestimmten Anlage. eedc zeigt sie nur an'
      + ' der Anlage, deren Prognosequelle sie ist.')
    for (const block of [<PvgKpiMatrix vm={vm} key="m" />, <Pvg24hTabelle vm={vm} key="s" />, <Pvg7TageTabelle vm={vm} key="t" />]) {
      expect(render(block).container.textContent).not.toMatch(/Solcast|SC/)
    }
  })

  it('fehlende Mitschrift: «keine Spalte»; ohne Grund rendert nichts', () => {
    const vm = vmVon({ ...ohneSolcast, quellen_nicht_gezaehlt: [{ quelle: 'solcast', grund: 'keine_mitschrift' }] })
    expect(render(<PvgNichtGezaehlt vm={vm} />).container.textContent).toMatch(/Deshalb steht hier keine Spalte\.$/)
    expect(render(<PvgNichtGezaehlt vm={vmVon()} />).container.innerHTML).toBe('')
    expect(render(<PvgNichtGezaehlt vm={vmVon({ quellen_nicht_gezaehlt: [] })} />).container.innerHTML).toBe('')
  })
})
