/**
 * Tagesleiste («Heute steuern», Vorschlag A, 12.12.2026): Lage auf der Achse aus den Zeitpunkten der Antwort, die Plätze
 * der Stundenreihen über das Feld `tagesachse` (nie «Platz = Stunde»), zusammenhängende Heizstunden als ein Stück, das
 * Fenster, das der Sensor meint, und kein Wert der Antwort ohne Ort in Kachel, Leiste oder Tooltip.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { Tagesleiste, lageProzent } from './Tagesleiste'
import { gemeintesFenster, heizStuecke, herkunftAbschnitt, leistenZeilen } from './heuteSteuernLeiste'
import { steuernAntwort } from '../../test/steuernAntwort'
import { steuernDemo } from '../../test/steuernDemo'

describe('Tagesleiste', () => {
  // Feste Uhr (Wächter N7): die Fälle tragen Zeitpunkte vom 05.12. und 12.12.2026.
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 12, 7, 26), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('Lage: Uhrzeit des Tages in Prozent, andere Tage an den Rand', () => {
    expect(lageProzent('2026-12-12T00:00:00+01:00', '2026-12-12')).toBe(0)
    expect(lageProzent('2026-12-12T07:30:00+01:00', '2026-12-12')).toBeCloseTo(31.25, 5)
    expect(lageProzent('2026-12-13T00:00:00+01:00', '2026-12-12')).toBe(100)
    expect(lageProzent('2026-12-11T23:00:00+01:00', '2026-12-12')).toBe(0)
  })

  it('Plätze über die Achse der Antwort: eine verschobene Achse verschiebt die Säulen (Gegenprobe zu «Platz = Stunde»)', () => {
    const a = steuernDemo()
    const vorher = leistenZeilen(a).find((z) => z.id === 'ueberschuss')!
    const saeulen = vorher.spuren[0]
    expect(saeulen.art === 'saeulen' && saeulen.stunden.map((s) => s.ab)).toEqual(
      ['2026-12-12T10:00:00+01:00', '2026-12-12T11:00:00+01:00'])
    // Dieselbe Reihe mit einer Achse, die Platz s auf s Uhr legt: die Säulen wandern mit der Achse, nicht mit dem Index.
    a.tagesachse = a.tagesachse!.map((p) => ({ ...p, ab: p.bis, bis: p.bis }))
    const nachher = leistenZeilen(a).find((z) => z.id === 'ueberschuss')!.spuren[0]
    expect(nachher.art === 'saeulen' && nachher.stunden[0].ab).toBe('2026-12-12T11:00:00+01:00')
    // Ohne Achse keine Säulen — die Sicht legt keinen Platz selbst auf eine Uhrzeit.
    a.tagesachse = []
    const ohne = leistenZeilen(a).find((z) => z.id === 'ueberschuss')!
    expect(ohne.spuren.flatMap((s) => (s.art === 'saeulen' ? s.stunden : []))).toHaveLength(0)
  })

  it('Heizstunden: zusammenhängende Stunden ein Stück, eine Lücke trennt; 23:00 ist die letzte Stunde von heute', () => {
    const achse = steuernDemo().tagesachse!
    const stuecke = heizStuecke(['07:00', '08:00', '09:00', '12:00', '23:00'], achse, '2026-12-12T07:26:20')
    expect(stuecke.map((s) => [s.ab.slice(11, 16), s.bis!.slice(0, 16)])).toEqual([
      ['07:00', '2026-12-12T10:00'], ['12:00', '2026-12-12T13:00'], ['23:00', '2026-12-13T00:00'],
    ])
  })

  it('das Fenster, das der Sensor meint: dauer_2h, sonst die Dauer mit seinem Beginn', () => {
    const w = steuernDemo().ueberschuss.find((x) => x.sensor.key === 'eedc_bestes_fenster_ab')!
    expect(gemeintesFenster(w)?.stunden).toBe(2)
    delete w.sensor.attribute.dauer_2h
    w.sensor.value = '2026-12-12T09:00:00+01:00'
    expect(gemeintesFenster(w)?.stunden).toBe(3)
  })

  it('kein Wert verloren: jeder Sensor von Speicher, Überschuss-Prognose, bestem Fenster und Geräte-Fenstern steht im «i» einer Zeile', () => {
    const a = steuernAntwort()
    const titel = leistenZeilen(a).flatMap((z) => z.herkunft.map((h) => h.titel))
    const erwartet = [
      ...a.speicher.map((w) => w.sensor.name),
      'Überschuss-Prognose heute', 'Bestes Fenster ab',
      ...a.fenster.flatMap((g) => g.fenster.map((f) => `${g.bezeichnung} · ${f.wert.sensor.name}`)),
    ]
    for (const name of erwartet) expect(titel.some((t) => t.startsWith(`${name}:`)), name).toBe(true)
  })

  it('Zeichnung: Titel, Text an der Zeile, Werte je Stunde für Bildschirmleser, Achse mit Stand', () => {
    const a = steuernDemo()
    render(<Tagesleiste zeilen={leistenZeilen(a)} standIso={a.stand} />)
    const zeilen = screen.getAllByTestId('leiste-zeile')
    expect(zeilen.map((z) => within(z).getByTestId('leiste-titel').textContent)).toEqual(['Überschuss erwartet', 'Kosten je kWh', 'Heizen'])
    expect(screen.getAllByRole('img', { name: /^Kosten je kWh: günstigste 2 Stunden 10–12 Uhr/ })).toHaveLength(1)
    expect(within(zeilen[1]).getByTestId('leiste-stunden-text').children).toHaveLength(24)
    const stand = screen.getAllByTestId('leiste-stand')[0]
    expect(parseFloat(stand.style.left)).toBeCloseTo(30.97, 1)
  })

  it('«i»: die Berechnung steht nur neben einem Wert (Regel N-579, seit N1 auch im «i» der Kacheln), die Formel immer', () => {
    const a = steuernDemo()
    const w = a.ueberschuss.find((x) => x.sensor.key === 'eedc_ueberschuss_heute_kwh')!
    const mit = herkunftAbschnitt(w, a).zeilen
    expect(mit).toContain('Berechnung: Σ der Stundenüberschüsse heute, die Zahl von Cockpit → Tag')
    expect(mit.some((z) => z.startsWith('Formel: '))).toBe(true)
    // Gegenprobe: derselbe Sensor ohne Wert — Formel bleibt, Berechnung entfällt.
    w.sensor.value = null
    const ohne = herkunftAbschnitt(w, a).zeilen
    expect(ohne.some((z) => z.startsWith('Berechnung: '))).toBe(false)
    expect(ohne.some((z) => z.startsWith('Formel: '))).toBe(true)
  })

  it('Marke dicht am «Stand»: das Wort steht auf der freien Seite (N4), sonst rechts bzw. in der zweiten Tageshälfte links', () => {
    // Stand 07:26 Uhr ≈ 30,97 %. Marken: 07:00 (29,2 %, Stand rechts daneben ⇒ Wort links), 08:00 (33,3 %, Stand links
    // daneben ⇒ Wort rechts), 03:00 (fern ⇒ rechts), 20:00 (fern, zweite Hälfte ⇒ links), 00:30 (Rand ⇒ rechts).
    const marken = ['07:00', '08:00', '03:00', '20:00', '00:30']
    const zeile = {
      id: 'probe', titel: 'Poolpumpe', unter: null, text: [], satz: null, herkunft: [],
      spuren: [{ art: 'stuecke' as const, farbe: 'bg-gray-500',
        stuecke: marken.map((u) => ({ ab: `2026-12-12T${u}:00+01:00`, bis: null, tipp: u, marke: 'ab' })) }],
    }
    const seiten = (standIso: string) => {
      const { unmount } = render(<Tagesleiste zeilen={[zeile]} standIso={standIso} />)
      const s = screen.getAllByTestId('leiste-marke').map((m) => (within(m).getByText('ab').className.includes('right-1.5') ? 'links' : 'rechts'))
      unmount()
      return s
    }
    expect(seiten('2026-12-12T07:26:00+01:00')).toEqual(['links', 'rechts', 'rechts', 'links', 'rechts'])
    // Gegenprobe: derselbe Satz Marken, Stand weit weg (14:00) — die Seite folgt nur der Tageshälfte.
    expect(seiten('2026-12-12T14:00:00+01:00')).toEqual(['rechts', 'rechts', 'rechts', 'links', 'rechts'])
  })
})
