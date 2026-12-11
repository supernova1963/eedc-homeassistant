/**
 * Prognosen-Vergleich — Abweichungs-Sprache, Σ-Zeile und Zeilenfilter.
 *
 * Vier Zusagen hält dieser Test fest:
 *
 * (a) **In jeder Zeile mit gemessenem IST trägt jede Prognosespalte eine
 *     Abweichung** — auch „± 0,0". Vorher unterdrückte sich die Annotation bei
 *     |Δ| < 0,03 kWh, was je Spalte unterschiedlich zuschlug: im Bild trugen OM
 *     und SC eine Abweichung, die eedc-Spalte daneben nicht.
 *
 * (b) **Die Σ-Zeile vergleicht nur den gelaufenen Tag** (Entscheid B4). Vorher
 *     stand die Prognose des ganzen Tages gegen das IST bis jetzt — die
 *     Abweichung maß vor allem die Tageszeit.
 *
 * (c) **Dieselbe (Prognose, IST)-Paarung erzeugt in allen Tabellen
 *     dieselbe Annotation** (P-5 / N-50; seit O-5, Stufe C4, ohne das entfallene
 *     Genauigkeits-Tracking: Stundenvergleich und 7-Tage-Vergleich). Das ist der eigentliche Beweis der
 *     einen Sprache: vorher sagte das Genauigkeits-Tracking „+19 %", während
 *     Stundenvergleich und 7-Tage-Vergleich „▲ 0,8" sagten — über dieselben
 *     Tage, die beide Tabellen aus `genauigkeit.tage` ziehen.
 *     ⚑ **Seit dem 29.08.2026 wird die Aussage verglichen, nicht die
 *     Zeichenkette** (N-253, Entscheid Gernot): Die Annotation spricht in der
 *     Genauigkeit der Zahlen, die sie erklärt — der Stundenvergleich setzt
 *     seine Werte zweistellig („5,00 · 4,20"), die beiden Tagestabellen
 *     einstellig. Pfeil, Zahl und Prozentwert sind dieselben, die Auflösung
 *     folgt der Zeile. Die frühere Zeichenketten-Gleichheit war nur wahr,
 *     weil die Annotation ihre eigenen Nachbarn ignorierte.
 *
 * (d) **Der Zeilenfilter der 24h-Tabelle kennt die eedc-Spalte** (P-5 / N-51).
 *
 * **Spalten-Layout:** seit dem 04.08. trägt jede Quelle *zwei* Zellen — Wert und
 * Einwertung getrennt (Entscheid Gernot), damit die Prozentangabe die
 * rechtsbündige Zahl nicht mehr verschiebt. Die Tests adressieren deshalb
 * benannte Spalten, nicht Positionen im Fließtext.
 */
import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'

import { PvgKpiMatrix } from './PrognoseVergleichTeile'
import { Pvg24hTabelle, Pvg7TageTabelle, prognoseSpaltenplan } from './PrognoseVergleichTabellen'
import type { PrognoseVergleichVM } from './usePrognoseVergleich'
import type { PrognosenVergleich, StundenProfilEintrag, VergleichsTageAntwort, VergleichsTag } from '../../api/aussichten'

const profil = (werte: Record<number, number | null>): StundenProfilEintrag[] =>
  Object.entries(werte).map(([h, kw]) => ({ stunde: Number(h), kw, p10_kw: null, p90_kw: null }))

/** Tagesgang mit einem Wert je Stunde 6–11 — bewusst klein, damit die
 *  Rundung auf eine Nachkommastelle nachrechenbar bleibt. */
const TAGESGANG: Record<number, number> = { 6: 0.04, 7: 0.3, 8: 0.9, 9: 2.69, 10: 3.5, 11: 5.0 }
const bis = (grenze: number, quelle = TAGESGANG) =>
  Object.fromEntries(Object.entries(quelle).filter(([h]) => Number(h) <= grenze))

const daten = (over: Partial<PrognosenVergleich> = {}): PrognosenVergleich => ({
  openmeteo_heute_kwh: 12.4, openmeteo_morgen_kwh: null, openmeteo_uebermorgen_kwh: null,
  openmeteo_tage: [], openmeteo_tageshaelften: [],
  eedc_heute_kwh: 12.0, eedc_morgen_kwh: null, eedc_uebermorgen_kwh: null,
  eedc_stundenprofil: profil(TAGESGANG), eedc_lernfaktor: 0.97, eedc_lernfaktor_stufe: 'gut',
  eedc_prognose_basis: 'eedc', eedc_tageshaelften: [],
  solcast_verfuegbar: true, solcast_status: 'ok', solcast_hinweis: null, solcast_quelle: 'api',
  solcast_heute_kwh: 11.0, solcast_p10_kwh: null, solcast_p90_kwh: null,
  solcast_morgen_kwh: null, solcast_morgen_p10_kwh: null, solcast_morgen_p90_kwh: null,
  solcast_uebermorgen_kwh: null,
  solcast_stundenprofil: profil({ ...TAGESGANG, 9: 2.39 }), solcast_tage: [], solcast_tageshaelften: [],
  ist_heute_kwh: 3.93, ist_stundenprofil: profil(bis(9)), ist_tageshaelfte: null,
  verbleibend_kwh: null, verbleibend_om_kwh: null, verbleibend_eedc_kwh: null, verbleibend_solcast_kwh: null,
  openmeteo_stundenprofil: profil(TAGESGANG),
  solcast_letzter_abruf: null, openmeteo_modell: 'icon_d2', aktuelle_stunde: 10,
  ...over,
})

/** Spalten der 24h-Tabelle. Jede Quelle: Wert, dann Einwertung.
 *  Spalte 0 ist ein Platzhalter — sie hält den Spaltenplan deckungsgleich zur
 *  7-Tage-Tabelle, die direkt darunter steht (Wetter-Symbol, Gernot 2026-08-15). */
const SP24 = { platz: 0, std: 1, om: 2, omD: 3, eedc: 4, eedcD: 5, sc: 6, scD: 7, ist: 8 } as const
/** Dieselbe Tabelle, wenn SFML die gewählte Quelle ist — Wert und Δ wie jede Quelle (Stufe C4, O-10). */
const SP24_SFML = { ...SP24, sfml: 8, sfmlD: 9, ist: 10 } as const
/** Spalten der 7-Tage-Tabelle (Wetter-Icon und Datum vorweg). */
const SP7 = { wetter: 0, datum: 1, om: 2, omD: 3, eedc: 4, eedcD: 5, sc: 6, scD: 7, ist: 8 } as const
/** Dieselbe Tabelle, wenn SFML die gewählte Quelle ist — Wert und Δ wie jede Quelle (Stufe C4, O-10). */
const SP7_SFML = { ...SP7, sfml: 8, sfmlD: 9, ist: 10 } as const

/** Ein zurückliegender Tag des 7-Tage-Vergleichs, wie ihn die Güte-Route liefert (`tage_liste`, Stufe C4, O-10). */
const vtag = (datum: string, ist_kwh: number | null, werte: Record<string, number>): VergleichsTag => ({
  datum, ist_kwh, grund: ist_kwh === null ? 'kein_ist' : null, werte, wetter_symbol: 'cloudy', temperatur_max_c: 18,
})
const vTage = (...tage: VergleichsTag[]): VergleichsTageAntwort => ({ tage_liste: tage, lernfaktor_lerntage: null })

const zellen = (tr: Element) => Array.from(tr.querySelectorAll('td')).map(td => td.textContent ?? '')

const zeige = (over: Partial<PrognosenVergleich> = {}) => {
  const vm = { data: daten(over) } as PrognoseVergleichVM
  const { container } = render(<Pvg24hTabelle vm={vm} />)
  return {
    stunde: (label: string) => {
      const tr = Array.from(container.querySelectorAll('tbody tr'))
        .find(r => (zellen(r)[SP24.std] ?? '') === label)
      if (!tr) throw new Error(`Stundenzeile ${label} nicht gerendert`)
      return zellen(tr)
    },
    stundenLabels: () => Array.from(container.querySelectorAll('tbody tr'))
      .map(r => zellen(r)[SP24.std] ?? ''),
    summe: () => zellen(container.querySelector('tfoot tr') as Element),
  }
}

describe('Stundenvergleich — Abweichung je Prognosespalte', () => {
  it('annotiert jede Prognosespalte, auch wenn die Abweichung 0,0 ist', () => {
    // 9:00: OM und eedc treffen das IST exakt (2,69), Solcast liegt 0,3 darunter.
    const z = zeige().stunde('9:00')

    expect(z[SP24.ist]).toBe('2,69')
    expect(z[SP24.om]).toBe('2,69')
    // Zwei Nachkommastellen, weil die Zahlen links davon zweistellig stehen
    // (2,69 · 2,39) — die Annotation spricht deren Genauigkeit (N-253).
    expect(z[SP24.omD]).toBe('± 0,00 (0 %)')
    expect(z[SP24.eedc]).toBe('2,69')
    expect(z[SP24.eedcD]).toBe('± 0,00 (0 %)')
    expect(z[SP24.sc]).toBe('2,39')
    expect(z[SP24.scD]).toBe('▼ 0,30 (11 %)')
  })

  it('lässt die Annotation weg, wo kein IST vorliegt', () => {
    // 10:00 liegt hinter der IST-Grenze — dort wäre jede Abweichung erfunden.
    const z = zeige().stunde('10:00')

    expect(z[SP24.ist]).toBe('—')
    expect(z[SP24.om]).toBe('3,50')
    expect(z[SP24.omD]).toBe('')
    expect(z[SP24.eedcD]).toBe('')
    expect(z[SP24.scD]).toBe('')
  })

  it('trägt die Prozentangabe auch bei kleinem, aber tragfähigem IST', () => {
    // 7:00: IST 0,3 — über der Referenz-Grenze 0,05, aber unter der 0,5, an der
    // das Genauigkeits-Tracking früher jede Annotation abschaltete.
    const z = zeige({ solcast_stundenprofil: profil({ ...TAGESGANG, 7: 0.14 }) }).stunde('7:00')

    expect(z[SP24.ist]).toBe('0,30')
    // ⛔ Hier stand bis zum 29.08.2026 „▼ 0,2" — neben 0,30 und 0,14. Der
    //    Abstand dieser beiden Zahlen ist 0,16; die Annotation erklärte ihn
    //    als 0,2, weil sie fest auf einer Stelle stand (N-253).
    expect(z[SP24.scD]).toBe('▼ 0,16 (53 %)')
  })

  it('lässt die Prozentangabe weg, wo die Referenz sie nicht trägt', () => {
    // IST 0,04 liegt unter 0,05 — ein Prozentwert dagegen wäre erfunden.
    const z = zeige({ ist_stundenprofil: profil({ 6: 0.04 }), aktuelle_stunde: 6 }).stunde('6:00')

    expect(z[SP24.ist]).toBe('0,04')
    expect(z[SP24.omD]).toBe('± 0,00')
  })
})

describe('Stundenvergleich — Σ vergleicht nur den gelaufenen Tag', () => {
  it('Rumpftag: Σ endet bei der letzten Stunde mit IST und nennt sie', () => {
    const z = zeige().summe()

    // 0,04 + 0,3 + 0,9 + 2,69 = 3,93 — die Stunden 10 und 11 zählen nicht mit,
    // obwohl für sie eine Prognose vorliegt.
    expect(z[SP24.std]).toBe('Σbis 9:00')
    expect(z[SP24.ist]).toBe('3,9')
    expect(z[SP24.om]).toBe('3,9')
    expect(z[SP24.omD]).toBe('± 0,0 (0 %)')
    expect(z[SP24.eedcD]).toBe('± 0,0 (0 %)')
    // Solcast: 3,63 gegen 3,93 = 0,3 kWh = 8 %.
    expect(z[SP24.sc]).toBe('3,6')
    expect(z[SP24.scD]).toBe('▼ 0,3 (8 %)')
  })

  it('Rumpftag: die Prognose des Resttags fließt nicht in die Σ-Abweichung', () => {
    const z = zeige().summe()

    // Vor B4 stand hier die Tagessumme 12,4 gegen IST 3,9 — eine Abweichung von
    // 8,5 kWh, die nur besagte, dass der Tag noch läuft.
    expect(z[SP24.om]).not.toContain('12,4')
    expect(z[SP24.omD]).not.toContain('8,5')
  })

  it('Volltag: alle Stunden gemessen ⇒ keine Kennzeichnung, Summe wie bisher', () => {
    const alle = Object.fromEntries(Array.from({ length: 24 }, (_, h) => [h, TAGESGANG[h] ?? 0]))
    const z = zeige({
      openmeteo_stundenprofil: profil(alle), eedc_stundenprofil: profil(alle),
      solcast_stundenprofil: profil(alle), ist_stundenprofil: profil(alle),
      aktuelle_stunde: 23,
    }).summe()

    expect(z[SP24.std]).toBe('Σ')
    expect(z[SP24.ist]).toBe('12,4')
    expect(z[SP24.om]).toBe('12,4')
    expect(z[SP24.omD]).toBe('± 0,0 (0 %)')
  })

  it('Tag ohne jedes IST: volle Prognosesumme, aber kein Delta', () => {
    const z = zeige({ ist_stundenprofil: [], ist_heute_kwh: null, aktuelle_stunde: null }).summe()

    expect(z[SP24.std]).toBe('Σ')
    expect(z[SP24.ist]).toBe('—')
    expect(z[SP24.om]).toBe('12,4')
    expect(z[SP24.eedc]).toBe('12,4')
    expect(z[SP24.sc]).toBe('12,1')
    expect([z[SP24.omD], z[SP24.eedcD], z[SP24.scD]].join()).not.toMatch(/[▲▼±%]/)
  })

  it('Messlücke mitten im Tag: die Stunde fehlt in allen vier Spalten', () => {
    // 8:00 ohne Messwert (kein Zähler / Datenlücke) — die 0,9 kWh Prognose
    // dieser Stunde dürfen die Σ-Abweichung nicht als Fehlprognose belasten.
    const z = zeige({ ist_stundenprofil: profil({ ...bis(9), 8: null }) }).summe()

    expect(z[SP24.std]).toBe('Σbis 9:00')
    expect(z[SP24.ist]).toBe('3,0')
    expect(z[SP24.om]).toBe('3,0')
    expect(z[SP24.omD]).toBe('± 0,0 (0 %)')
  })
})

describe('Zeilenfilter kennt jede Quelle (N-51)', () => {
  it('zeigt eine Stunde, für die nur die eedc-Spalte einen Wert hat', () => {
    // OM und Solcast liegen auf der Filter-Schwelle, IST fehlt — nur eedc trägt.
    // Vorher fiel diese Zeile heraus, obwohl der Chart daneben sie zeichnete.
    const labels = zeige({
      openmeteo_stundenprofil: profil({ 5: 0.01, ...TAGESGANG }),
      solcast_stundenprofil: profil({ 5: 0.0, ...TAGESGANG }),
      eedc_stundenprofil: profil({ 5: 0.4, ...TAGESGANG }),
    }).stundenLabels()

    expect(labels).toContain('5:00')
  })

  it('lässt die Zeilenmenge eines normalen Tages unverändert', () => {
    // Der Tagesgang hat Werte für 6–11; alle liegen über der Schwelle, keine
    // Stunde kommt durch die eedc-Ergänzung hinzu oder fällt weg.
    expect(zeige().stundenLabels()).toEqual(['6:00', '7:00', '8:00', '9:00', '10:00', '11:00'])
  })
})

describe('SFML — gewählte Quelle, bewertet wie jede Quelle (Stufe C4, O-10)', () => {
  const mitSfml = (over: Partial<PrognosenVergleich> = {}) => daten({
    sfml_verfuegbar: true,
    sfml_heute_kwh: 11.7, sfml_morgen_kwh: 9.2, sfml_uebermorgen_kwh: null,
    sfml_stundenprofil: profil({ ...TAGESGANG, 9: 2.9 }),
    ...over,
  })

  it('bleibt ganz weg, solange SFML nicht die gewählte Quelle ist', () => {
    // Ohne `sfml_verfuegbar` darf keine Spalte erscheinen — sonst stünde bei
    // jedem Anwender eine leere Spalte für eine Quelle, die er nicht nutzt.
    const { container } = render(<Pvg24hTabelle vm={{ data: daten() } as PrognoseVergleichVM} />)
    const kopf = Array.from(container.querySelectorAll('thead th')).map(th => th.textContent ?? '')

    expect(kopf).not.toContain('SFML')
    // 9 statt 8: die führende Platzhalter-Spalte zählt mit (s. SP24).
    expect(kopf).toHaveLength(9)
  })

  it('zeigt im Stundenvergleich den SFML-Wert — und die Abweichung dazu', () => {
    // Bis zur Stufe C4 stand SFML hier als Wert ohne Δ (neun statt zehn Spalten mit Δ); seit O-10 zählt SFML wie
    // jede Quelle: eine Wertspalte und ein Δ mehr.
    const { container } = render(<Pvg24hTabelle vm={{ data: mitSfml() } as PrognoseVergleichVM} />)
    const kopf = Array.from(container.querySelectorAll('thead th')).map(th => th.textContent ?? '')
    const tr = Array.from(container.querySelectorAll('tbody tr'))
      .find(r => (zellen(r)[SP24.std] ?? '') === '9:00')
    if (!tr) throw new Error('Stundenzeile 9:00 nicht gerendert')
    const z = zellen(tr)

    expect(kopf).toEqual(['', 'Std.', 'OM', 'Δ', 'eedc', 'Δ', 'SC', 'Δ', 'SFML', 'Δ', 'IST'])
    expect(kopf.filter(k => k === 'Δ')).toHaveLength(4)
    expect(z[SP24_SFML.sfml]).toBe('2,90')               // SFML-Wert steht
    expect(z[SP24_SFML.sfmlD]).toBe('▲ 0,21 (8 %)')      // 2,90 gegen IST 2,69 — eingewertet wie OM, eedc, SC
    expect(z[SP24_SFML.ist]).toBe('2,69')                // IST daneben unverändert
  })

  it('zeigt im 7-Tage-Vergleich zurückliegende Tage aus der Mitschrift, heute und morgen', () => {
    // Bis zur Stufe C4 blieb die SFML-Spalte für zurückliegende Tage leer; seit O-10 kommt der Wert aus der Mitschrift
    // (Feld `werte.sfml` der Güte-Route) und wird gegen das gemessene IST eingewertet.
    const vm = { data: mitSfml(), vergleichsTage: vTage(vtag('2020-06-11', 4.2, { openmeteo: 5.0, eedc: 5.0, sfml: 4.6 })) } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    const kopf = Array.from(container.querySelectorAll('thead th')).map(th => th.textContent ?? '')
    const zeilen = Array.from(container.querySelectorAll('tbody tr'))
    const heute = zeilen.find(r => zellen(r)[SP7_SFML.ist].includes('bisher'))
    if (!heute) throw new Error('Heute-Zeile nicht gerendert')
    const gestern = zellen(zeilen[0])

    expect(kopf).toContain('SFML')
    expect(kopf.filter(k => k === 'Δ')).toHaveLength(4)
    expect(zellen(heute)[SP7_SFML.sfml]).toBe('11,7')
    expect(gestern[SP7_SFML.sfml]).toBe('4,6')
    expect(gestern[SP7_SFML.sfmlD]).toBe('▲ 0,4 (10 %)')
    expect(gestern[SP7_SFML.ist]).toBe('4,2')
  })

  it('setzt den Übermorgen-Wert aufs Datum, nicht auf die Position', () => {
    // Fehlt in der OpenMeteo-Liste ein Tag, rutscht eine positionsweise
    // Zuordnung um einen Tag weiter — der Übermorgen-Wert stünde dann beim
    // übernächsten. Die Erwartung leitet sich aus derselben Uhr ab wie der Code,
    // hängt also nicht an einem festen Datum.
    const tagPlus = (n: number) => {
      const d = new Date(`${new Date().toISOString().slice(0, 10)}T12:00:00Z`)
      d.setUTCDate(d.getUTCDate() + n)
      return d.toISOString().slice(0, 10)
    }
    const omTag = (datum: string) => ({
      datum, pv_prognose_kwh: 10.0, eedc_kwh: 10.0, wetter_symbol: 'sunny', temperatur_max_c: 20,
    })
    const vm = {
      // Übermorgen fehlt; der Tag danach ist da.
      data: mitSfml({
        sfml_uebermorgen_kwh: 7.4,
        openmeteo_tage: [omTag(tagPlus(1)), omTag(tagPlus(3))],
      } as Partial<PrognosenVergleich>),
      vergleichsTage: null,
    } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    const zeilen = Array.from(container.querySelectorAll('tbody tr')).map(r => zellen(r))

    // morgen trägt 9,2; der Übermorgen-Wert 7,4 gehört zu einem Datum, das die
    // Liste nicht enthält — er darf nirgends auftauchen. Positionsweise stünde
    // er in der letzten Zeile.
    expect(zeilen.map(z => z[SP7_SFML.sfml])).toContain('9,2')
    expect(zeilen[zeilen.length - 1][SP7_SFML.sfml]).toBe('—')
    expect(zeilen.map(z => z[SP7_SFML.sfml])).not.toContain('7,4')
  })

  it('nimmt SFML in den Zeilenfilter auf', () => {
    // Dieselbe Regel wie für eedc (N-51): eine Stunde, die nur SFML kennt,
    // gehört in die Tabelle — sonst fehlt sie ausgerechnet der Quelle, mit der
    // dieser Anwender rechnet.
    const vm = {
      data: mitSfml({
        openmeteo_stundenprofil: profil({ 5: 0.0, ...TAGESGANG }),
        solcast_stundenprofil: profil({ 5: 0.0, ...TAGESGANG }),
        eedc_stundenprofil: profil({ 5: 0.0, ...TAGESGANG }),
        sfml_stundenprofil: profil({ 5: 0.6, ...TAGESGANG }),
      }),
    } as PrognoseVergleichVM
    const { container } = render(<Pvg24hTabelle vm={vm} />)
    const labels = Array.from(container.querySelectorAll('tbody tr'))
      .map(r => zellen(r)[SP24.std] ?? '')

    expect(labels).toContain('5:00')
  })
})

describe('Eine Abweichungs-Sprache in allen drei Tabellen (N-50)', () => {
  // Bewusst weit in der Vergangenheit: `vergleichsTageVon` filtert gegen das
  // heutige Datum, und ein Test darf nicht an der Uhr der Maschine hängen.
  const TAG = '2020-06-11'
  const vergleichsTage = (ist: number | null = 4.2, wert = 5.0) =>
    vTage(vtag(TAG, ist, { openmeteo: wert, eedc: wert, solcast: wert }))

  /** Dieselbe Paarung: Prognose 5,0 gegen IST 4,2 ⇒ Δ 0,8 kWh = 19 %. */
  const ERWARTET = '▲ 0,8 (19 %)'

  /**
   * Zerlegt eine Annotation in ihre AUSSAGE — Pfeil, Zahl, Prozentwert.
   *
   * N-50 verlangt, dass dieselbe Paarung überall dasselbe sagt. Verglichen wurde
   * dafür bis zum 29.08.2026 die Zeichenkette; das ging nur, solange die
   * Annotation fest auf einer Nachkommastelle stand und damit die Genauigkeit
   * ihrer eigenen Nachbarn ignorierte (N-253). Jetzt wird die Aussage geprüft:
   * „▲ 0,80 (19 %)" und „▲ 0,8 (19 %)" sind dieselbe, „+19 %" wäre eine andere —
   * und genau das war der Defekt, den N-50 beseitigt hat.
   */
  const aussage = (text: string) => {
    const m = text.match(/^(.) (\d+,\d+)(?: \((\d+) %\))?$/)
    if (!m) throw new Error(`unerwartete Annotation: ${text}`)
    return { pfeil: m[1], wert: Number(m[2].replace(',', '.')), pct: m[3] ?? null }
  }

  it('7-Tage-Vergleich sagt zu demselben Tag dasselbe', () => {
    const vm = { data: daten(), vergleichsTage: vergleichsTage() } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    const tr = Array.from(container.querySelectorAll('tbody tr'))
      .find(r => zellen(r)[SP7.ist] === '4,2')
    if (!tr) throw new Error('Vergangenheits-Zeile nicht gerendert')
    const z = zellen(tr)

    expect(z[SP7.om]).toBe('5,0')
    expect(z[SP7.omD]).toBe(ERWARTET)
  })

  it('Stundenvergleich sagt zu derselben Paarung dasselbe', () => {
    const z = zeige({
      openmeteo_stundenprofil: profil({ 9: 5.0 }), eedc_stundenprofil: profil({ 9: 5.0 }),
      solcast_stundenprofil: profil({ 9: 5.0 }), ist_stundenprofil: profil({ 9: 4.2 }),
      aktuelle_stunde: 9,
    }).stunde('9:00')

    // Dieselbe Aussage wie in den beiden Tagestabellen — eine Stelle feiner,
    // weil die Stundenwerte daneben zweistellig stehen.
    for (const spalte of [SP24.omD, SP24.eedcD, SP24.scD]) {
      expect(aussage(z[spalte])).toEqual(aussage(ERWARTET))
    }
    // Und die Auflösung folgt wirklich der Zeile, statt fest zu sein.
    expect(z[SP24.omD]).toBe('▲ 0,80 (19 %)')
  })

  it('die drei Tabellen unterscheiden sich in der Auflösung, nicht in der Sprache', () => {
    // Der eigentliche N-50-Beweis, unabhängig von Nachkommastellen: hätte eine
    // Tabelle wieder eine eigene Sprache (etwa „+19 %" ohne Pfeil und ohne
    // absoluten Wert), schlüge `aussage` beim Zerlegen fehl.
    const vm = { data: daten(), vergleichsTage: vergleichsTage() } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    // Die erste Zeile ist der zurückliegende Tag (11.06.2020) — danach heute und die nächsten Tage.
    const tr = container.querySelector('tbody tr')
    if (!tr) throw new Error('Vergangenheits-Zeile nicht gerendert')
    const tag = zellen(tr)[SP7.omD]

    const std = zeige({
      openmeteo_stundenprofil: profil({ 9: 5.0 }), eedc_stundenprofil: profil({ 9: 5.0 }),
      solcast_stundenprofil: profil({ 9: 5.0 }), ist_stundenprofil: profil({ 9: 4.2 }),
      aktuelle_stunde: 9,
    }).stunde('9:00')[SP24.omD]

    expect(aussage(tag)).toEqual(aussage(std))
    expect(tag).not.toBe(std)          // verschiedene Auflösung …
    expect(aussage(tag).wert).toBe(0.8) // … gleiche Zahl
  })

  it('zwei gleich aussehende Tageswerte bekommen kein „▲ 0,1" (N-253)', () => {
    // ⭐ Der scharfe Fall der einstelligen Tabellen: Prognose 5,04 gegen IST 4,98
    //    steht als „5,0" gegen „5,0" da. Aus den Rohwerten war der Abstand 0,06 —
    //    über der alten Schwelle `ABW_NULL_KWH = 0.05` — und die Annotation
    //    behauptete daneben „▲ 0,1". Jetzt sagt sie „± 0,0": die beiden Zahlen
    //    auf dem Schirm sind gleich.
    const vm = { data: daten(), vergleichsTage: vergleichsTage(4.98, 5.04) } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    // Die erste Zeile ist der zurückliegende Tag (11.06.2020) — danach heute und die nächsten Tage.
    const tr = container.querySelector('tbody tr')
    if (!tr) throw new Error('Vergangenheits-Zeile nicht gerendert')
    const z = zellen(tr)

    expect(z[SP7.om]).toBe('5,0')
    expect(z[SP7.ist]).toBe('5,0')
    expect(aussage(z[SP7.omD]).pfeil).toBe('±')
    expect(aussage(z[SP7.omD]).wert).toBe(0)
  })

  it('GEGENPROBE — der Rohwert-Weg hätte hier „▲ 0,1" behauptet', () => {
    // Der zurückgebaute Rechenweg, wörtlich: Differenz der ROHwerte, Pfeil an
    // der Schwelle 0,05, Anzeige auf einer Stelle.
    const rohDiff = 5.04 - 4.98
    expect(Math.abs(rohDiff)).toBeGreaterThan(0.05)        // ⇒ alter Pfeil war „▲"
    expect(rohDiff.toFixed(1)).toBe('0.1')                 // ⇒ alte Anzeige war „0,1"
    // Neben zwei Zellen, die beide „5,0" zeigen — genau der Widerspruch.
  })

  it('7-Tage-Vergleich: ohne gemessenes IST bleibt die Unterdrückung', () => {
    // Die Zukunfts-/Heute-Zeilen vergleichen gegen das Mittel der Prognosen —
    // dort ist ein „± 0,0" keine Aussage über die Wirklichkeit.
    const vm = { data: daten(), vergleichsTage: vergleichsTage() } as PrognoseVergleichVM
    const { container } = render(<Pvg7TageTabelle vm={vm} />)
    const heute = Array.from(container.querySelectorAll('tbody tr'))
      .find(r => zellen(r)[SP7.ist].includes('bisher'))
    if (!heute) throw new Error('Heute-Zeile nicht gerendert')

    // OM 12,4 · eedc 12,0 · SC 11,0 ⇒ Mittel 11,8; die Abweichungen stehen,
    // aber sie messen die Streuung der Prognosen, nicht die Wirklichkeit.
    expect(zellen(heute)[SP7.omD]).toMatch(/▲/)
  })

  it('7-Tage-Vergleich: ein zurückliegender Tag ohne PV-Messwert zeigt «—», gemessene 0 kWh stehen als 0,0', () => {
    // Stufe C4 (O-10): die Güte-Route liefert für einen Tag ohne PV-Messwert kein IST (`null`). Die Zeile zeigt «—»
    // und keine Abweichung — weder gegen 0 noch gegen das Mittel der Prognosen (das gilt nur für heute und die
    // nächsten Tage). Über die alten Felder stand hier «IST 0,0» mit «▲ 5,0».
    const zeileVon = (ist: number | null) => {
      const vm = { data: daten(), vergleichsTage: vergleichsTage(ist) } as PrognoseVergleichVM
      const { container } = render(<Pvg7TageTabelle vm={vm} />)
      const breit = container.querySelector('.hidden.sm\\:block') as Element
      const mobil = Array.from(container.querySelectorAll('.sm\\:hidden')).map(e => e.textContent ?? '').join(' ')
      return { z: zellen(breit.querySelector('tbody tr') as Element), mobil }
    }
    const ohne = zeileVon(null)
    expect(ohne.z[SP7.om]).toBe('5,0')                    // die Prognose des Tages steht
    expect(ohne.z[SP7.ist]).toBe('—')
    expect([ohne.z[SP7.omD], ohne.z[SP7.eedcD], ohne.z[SP7.scD]]).toEqual(['', '', ''])
    expect(ohne.mobil).not.toMatch(/IST 0,0|⌀ 5/)
    // Gegenprobe: gemessene 0 kWh sind ein Messwert — IST 0,0 und die Abweichung dazu.
    const null_kwh = zeileVon(0)
    expect(null_kwh.z[SP7.ist]).toBe('0,0')
    expect(null_kwh.z[SP7.omD]).toMatch(/^▲ 5,0/)
    expect(null_kwh.mobil).toContain('IST 0,0')
  })
})

/**
 * Stundenvergleich und 7-Tage-Vergleich stehen im selben Block
 * „Tages-/Stundenprofil" **unmittelbar untereinander** — OM, eedc und SC sollen
 * dabei fluchten (Gernot 2026-08-15, gemeldet von rapahl).
 *
 * Gemessen wird der **Spaltenplan**, nicht die Optik: beide Tabellen laufen auf
 * `table-fixed`, dort bestimmt allein die `colgroup` die Spaltengrenzen. Sind
 * beide `colgroup`s zeichengleich, stehen die Spalten übereinander — ohne dass
 * ein Test Pixel messen müsste (kein Gate misst Pixel).
 *
 * Vorher trug der Stundenvergleich EINE führende Spalte (`w-16`), der
 * 7-Tage-Vergleich ZWEI (`w-20` fürs Wetter-Symbol + `w-24` fürs Datum): 64
 * gegen 176 px, und genau um diese 112 px begann die OM-Spalte weiter links (am
 * Screenshot ~110 px). Der Versatz stammt aus dem IA-V4-Umbau (`eda34e7a`,
 * v4.0.0) und fiel erst auf, als P-5 alle übrigen Spalten zur Deckung brachte.
 */
describe('Spaltenflucht: alle Quellen-Tabellen tragen denselben Spaltenplan', () => {
  /** Der gerenderte Spaltenplan: die Prozentbreiten der `<col>`-Elemente.
   *  (Bis 16.08. waren es Klassennamen — die haben die Flucht nicht bewiesen,
   *  s. `prognoseSpaltenplan`.) */
  const spaltenplan = (c: Element) =>
    Array.from(c.querySelectorAll('colgroup col')).map(col => (col as HTMLElement).style.width)

  const beide = (data: PrognosenVergleich) => {
    const vm = { data, vergleichsTage: null } as PrognoseVergleichVM
    return {
      stunden: spaltenplan(render(<Pvg24hTabelle vm={vm} />).container),
      tage: spaltenplan(render(<Pvg7TageTabelle vm={vm} />).container),
    }
  }

  it('deckungsgleich im Regelfall (mit Solcast, ohne SFML)', () => {
    const { stunden, tage } = beide(daten())

    expect(stunden).toEqual(tage)
    // Und der Plan ist wirklich der SoT-Plan — ohne diese Zeile wäre der Test
    // auch mit zwei gleich falschen Plänen grün.
    expect(stunden).toEqual(
      prognoseSpaltenplan({ hasSolcast: true, hasSfml: false }).map(b => `${b}%`),
    )
  })

  it('deckungsgleich auch mit SFML als gewählter Quelle', () => {
    // Gernots Auflage vom 15.08.: die SFML-Spalte ist mit einzuplanen, sonst
    // bricht die Flucht genau bei denen, die SFML gewählt haben.
    const { stunden, tage } = beide(daten({
      sfml_verfuegbar: true,
      sfml_heute_kwh: 11.7, sfml_morgen_kwh: 9.2, sfml_uebermorgen_kwh: null,
      sfml_stundenprofil: profil({ ...TAGESGANG, 9: 2.9 }),
    }))

    expect(stunden).toEqual(tage)
  })

  it('deckungsgleich auch ohne Solcast', () => {
    const { stunden, tage } = beide(daten({ solcast_verfuegbar: false }))

    expect(stunden).toEqual(tage)
  })

  /**
   * ⚑ **Erweitert am 16.08.2026 auf ALLE Quellen-Tabellen der Seite.** Der Fix
   * vom 15.08. brachte zwei von ihnen zur Deckung — Rainers Meldung war aber
   * das Gesamtbild: „In jedem Block fangen die Spalten an anderer Position an,
   * obwohl es im Grunde immer die gleichen Kandidaten sind." Gemessen waren es
   * VIER verschiedene `colgroup`-Raster für dieselben vier Quellen.
   *
   * Seither kommt der Plan aus `prognoseSpaltenplan` — eine Stelle statt vier
   * Kopien. Dieser Block prüft, dass jede Tabelle ihn wirklich benutzt.
   */
  const tageFix = (): VergleichsTageAntwort => vTage(vtag('2020-06-11', 4.2, { openmeteo: 5.0, eedc: 5.0, solcast: 5.0 }))

  const alleVier = (data: PrognosenVergleich, vergleichsTage: VergleichsTageAntwort) => {
    const vm = { data, vergleichsTage } as PrognoseVergleichVM
    return {
      quellen: spaltenplan(render(<PvgKpiMatrix vm={vm} />).container),
      stunden: spaltenplan(render(<Pvg24hTabelle vm={vm} />).container),
      tage: spaltenplan(render(<Pvg7TageTabelle vm={vm} />).container),
    }
  }

  /**
   * ⛔ **Der Prüfer, den es vorher nicht gab — und ohne den der Fix vom 16.08.
   * wirkungslos blieb.** Die Klassenfolgen waren zeichengleich, die Spalten
   * fluchteten trotzdem nicht: Bei `table-layout: fixed` holt eine Spalte
   * **ohne** Breite ihre Breite aus der ersten Zeile, und die Kopftexte sind
   * verschieden lang („OpenMeteo" gegen „OM" ⇒ 464 px gegen 381 px, an der
   * laufenden Box gemessen).
   *
   * jsdom rechnet kein Layout, ein Unit-Test kann die Pixel also nicht messen.
   * Was er messen kann, ist die Bedingung, unter der die Flucht überhaupt
   * eintreten kann: **keine Spalte ohne Breite.**
   */
  it('jede Spalte trägt eine Breite und die Summe ist exakt 100 %', () => {
    for (const opts of [
      { hasSolcast: true, hasSfml: false },
      { hasSolcast: false, hasSfml: false },
      { hasSolcast: true, hasSfml: true },
      { hasSolcast: false, hasSfml: true },
    ]) {
      const plan = prognoseSpaltenplan(opts)
      const ohne = plan.map((b, i) => (b > 0 ? null : i)).filter(i => i !== null)
      expect(ohne, `Spalten ohne Breite bei ${JSON.stringify(opts)}: ${ohne}`).toEqual([])
      // Auf zwei Nachkommastellen exakt — bleibt ein Rest, verteilt der Browser
      // ihn, und genau daran ist der zweite Anlauf gescheitert.
      const summe = Math.round(plan.reduce((a, b) => a + b, 0) * 100) / 100
      expect(summe, `Summe bei ${JSON.stringify(opts)}`).toBe(100)
    }
  })

  it('alle drei Tabellen fluchten — Regelfall (das Genauigkeits-Tracking ist mit O-5 entfallen)', () => {
    const { quellen, stunden, tage } = alleVier(daten(), tageFix())
    expect(stunden).toEqual(tage)
    expect(quellen).toEqual(tage)
  })

  it('alle drei fluchten auch ohne Solcast und mit SFML', () => {
    const d = daten({
      solcast_verfuegbar: false,
      sfml_verfuegbar: true,
      sfml_heute_kwh: 11.7, sfml_morgen_kwh: 9.2, sfml_uebermorgen_kwh: null,
      sfml_stundenprofil: profil(TAGESGANG),
    })
    const { quellen, stunden, tage } = alleVier(d, tageFix())
    expect(stunden).toEqual(tage)
    expect(quellen).toEqual(tage)
  })

  /**
   * Ein Spaltenplan allein beweist die Flucht noch nicht: Trägt eine Zeile
   * weniger Zellen als der Plan Spalten hat, rutscht ihr Inhalt trotzdem. Genau
   * das ist beim Einbau der Platzhalter in die Quellen-Genauigkeit die
   * naheliegende Fehlerquelle — sieben Zeilen, je vier Einfügungen.
   */
  it.each([
    ['ohne SFML', false],
    // ⚑ **Der SFML-Fall gehört dazu, und zwar wegen einer stummen
    // Sprengsatz-Probe:** Die SFML-Spalte aus dem Plan zu nehmen ließ die
    // Flucht-Tests grün — alle Tabellen teilen den Plan, also fluchten sie
    // dann eben alle falsch. Erst der Abgleich Plan gegen **gerenderte
    // Zellen** bei gewählter SFML-Quelle deckt es auf. Dieselbe Lehre wie im
    // Block darüber („zwei gleich falsche Pläne wären grün").
    ['mit SFML als Quelle', true],
  ])('jede Zeile trägt so viele Zellen, wie der Plan Spalten hat (%s)', (_name, mitSfml) => {
    const data = mitSfml
      ? daten({
          sfml_verfuegbar: true,
          sfml_heute_kwh: 11.7, sfml_morgen_kwh: 9.2, sfml_uebermorgen_kwh: null,
          sfml_stundenprofil: profil(TAGESGANG),
        })
      : daten()
    const vm = { data, vergleichsTage: tageFix() } as PrognoseVergleichVM
    const soll = prognoseSpaltenplan({ hasSolcast: true, hasSfml: mitSfml }).length
    for (const [name, el] of [
      ['Quellen-Genauigkeit', <PvgKpiMatrix vm={vm} />],
      ['Stundenvergleich', <Pvg24hTabelle vm={vm} />],
      ['7-Tage-Vergleich', <Pvg7TageTabelle vm={vm} />],
    ] as const) {
      const c = render(el).container
      const zeilen = Array.from(c.querySelectorAll('table tr'))
      expect(zeilen.length, `${name}: keine Zeilen gerendert`).toBeGreaterThan(0)
      for (const [i, tr] of zeilen.entries()) {
        const n = tr.querySelectorAll('th, td').length
        expect(n, `${name}, Zeile ${i + 1}: ${n} Zellen statt ${soll}`).toBe(soll)
      }
    }
  })
})
