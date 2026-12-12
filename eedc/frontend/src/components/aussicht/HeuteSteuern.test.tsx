/**
 * HeuteSteuern (Stufe C4, O-4; seit 12.12.2026 als «Tagesleiste», Vorschlag A): vier Kacheln und die Tagesleiste — jede Zahl
 * ist ein Feld der Antwort; je Kachel und Zeile ein «i» mit Herkunft, Sensor und «an Home Assistant»; Geräte mit demselben
 * gemeinsamen Heizfenster in einer Zeile, der Betrag einmal; kein Betrag ohne Sensor (Kühlfenster); «nichts zu verschieben»
 * und die fehlende Grundlage aus dem Feld der Antwort; die drei Grenz-Sätze; nach Mitternacht die Stunde aus der Antwort.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { HeuteSteuern } from './HeuteSteuern'
import {
  EXPORT_AUS_SATZ, GEHT_AN_HA_ERKLAERUNG, GEHT_NICHT_AN_HA_ERKLAERUNG, GEMEINSAMES_HEIZFENSTER_SATZ, KEIN_SENSOR,
  MQTT_EXPORT_HREF, NUR_SONNE_SATZ, OHNE_GRUNDLAGE_SATZ, ZWEI_ANNAHMEN_SATZ, UEBERSCHUSS_PROGNOSE_ERKLAERUNG,
} from './heuteSteuernTexte'
import { steuernAntwort } from '../../test/steuernAntwort'
import { steuernDemo } from '../../test/steuernDemo'

const herkunft = (name: string) => screen.getByRole('img', { name: `Herkunft von «${name}»` })
/** Die Kachel mit diesem Titel (Karte um das «i»). */
const kachel = (name: string) => herkunft(name).closest('.rounded-xl') as HTMLElement
/** Die Zeile der Tagesleiste mit dieser Kennung. */
const zeile = (id: string) => document.querySelector(`[data-zeile="${id}"]`) as HTMLElement
/** Öffnet den Tooltip am «i» und gibt seinen Text zurück. */
function tooltip(name: string): string {
  fireEvent.click(herkunft(name))
  const t = document.querySelector('div.fixed.z-\\[10000\\]')?.textContent ?? ''
  fireEvent.click(document.body)
  return t
}

describe('HeuteSteuern — Demo-Lage (Lab rc73, Anlage 4, 12.12.2026 07:26)', () => {
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 12, 7, 26), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('vier Kacheln aus den Feldern: bis jetzt, erwartet (ganzer Tag · Fenster · vor dem Auto), letzte Stunde, günstigste 2 Stunden', () => {
    render(<HeuteSteuern antwort={steuernDemo()} />)
    expect(kachel('Überschuss bis jetzt')).toHaveTextContent(/^Überschuss bis jetzt0kWhbis 07:00 Uhr/)
    expect(kachel('Überschuss erwartet heute')).toHaveTextContent(
      'Überschuss erwartet heute2kWhfür den ganzen Tag, aus der Prognose · 10–12 Uhr · vor dem Auto 2,8 kWh')
    // Kein Live-Wert: die letzte volle Stunde, «kein Überschuss» aus «Überschuss verfügbar» = aus.
    expect(kachel('Letzte Stunde')).toHaveTextContent('Letzte StundekeinÜberschuss06–07 Uhr: -2,53 kW, mehr verbraucht als erzeugt')
    expect(screen.queryByText(/^Jetzt/)).not.toBeInTheDocument()
    expect(kachel('Günstigste 2 Stunden')).toHaveTextContent('Günstigste 2 Stunden10–12Uhr27,2 ct/kWh günstiger als jetzt')
    // Gegenprobe: die Summe des Blocks (2,35 kWh) steht nicht neben der Zahl des Sensors (2 kWh, gerundet).
    expect(document.body.textContent).not.toMatch(/2,35/)
    // Die anderen Dauern im «i» der Kachel.
    expect(tooltip('Günstigste 2 Stunden')).toContain('Günstigste Stunde: 11–12 Uhr, im Mittel 0 ct/kWh')
  })

  it('Tagesleiste: Überschuss je Stunde auf den Plätzen der Achse (Platz 11 = 10–11 Uhr), Kosten mit Rahmen, ein Heizfenster', () => {
    render(<HeuteSteuern antwort={steuernDemo()} />)
    const ue = zeile('ueberschuss')
    expect(within(ue).getAllByTestId('leiste-saeule')).toHaveLength(2)
    expect(within(ue).getByTestId('leiste-stunden-text')).toHaveTextContent(
      '10–11 Uhr: 0,81 kWh Überschuss erwartet11–12 Uhr: 1,54 kWh Überschuss erwartet')
    // Lage: 10 Uhr = 41,67 % der Achse. Gegenprobe: «Platz = Stunde» läge bei 11 Uhr (45,83 %).
    const erste = within(ue).getAllByTestId('leiste-saeule')[0]
    expect(parseFloat(erste.style.left)).toBeCloseTo(41.667, 2)
    expect(within(ue).getByText('10–12 Uhr')).toBeInTheDocument()
    const kosten = zeile('kosten')
    expect(within(kosten).getAllByTestId('leiste-streifen')).toHaveLength(24)
    expect(within(kosten).getByTestId('leiste-text')).toHaveTextContent('günstigste 2 Stunden 10–12 Uhr, im Mittel 2,85 ct/kWh')
    expect(within(kosten).getByTestId('leiste-stunden-text')).toHaveTextContent('10–11 Uhr: Kosten 5,7 ct/kWh · Preis 30 ct/kWh')
    const rahmen = within(kosten).getByTestId('leiste-rahmen')
    expect(parseFloat(rahmen.style.left)).toBeCloseTo(41.667, 2)
    expect(parseFloat(rahmen.style.width)).toBeCloseTo(8.333, 2)
    // Zwei Wärmepumpen, ein gemeinsames Heizfenster: eine Zeile, die Ersparnis einmal (Gegenprobe: nie 128 ct).
    const heiz = document.querySelectorAll('[data-zeile^="heizen"]')
    expect(heiz).toHaveLength(1)
    expect(heiz[0]).toHaveTextContent('Daikin Altherma 3 H HT, Bosch Climate 5000 Multisplit')
    expect(within(heiz[0] as HTMLElement).getByTestId('leiste-text')).toHaveTextContent(
      'günstig 07–17 Uhr · 10 von 16 Stunden der Heizzeit · Ersparnis 64 ct gegenüber dem Heizprofil')
    expect(within(heiz[0] as HTMLElement).getAllByTestId('leiste-balken')).toHaveLength(1)
    expect(document.body.textContent?.match(/Ersparnis 64 ct/g)).toHaveLength(1)
    expect(document.body.textContent).not.toMatch(/128/)
    // Stand 07:26 als Linie in jeder Zeile mit Spur, die Uhr einmal über der Achse.
    expect(screen.getByTestId('leiste-stand-uhr')).toHaveTextContent('07:26')
    expect(screen.getAllByTestId('leiste-stand')).toHaveLength(3)
    // Keine Karten und keine Liste «Fenster je Gerät» mehr; der Speicher fehlt (die Antwort trägt ihn nicht).
    expect(screen.queryByText('Gerät ins günstigste Fenster')).not.toBeInTheDocument()
    expect(screen.queryByText('Fenster je Gerät')).not.toBeInTheDocument()
    expect(zeile('speicher')).toBeNull()
    expect(screen.getByRole('region', { name: 'Tagesleiste von 0 bis 24 Uhr' })).toBeInTheDocument()
  })

  it('ein «i» je Kachel und je Zeile; Herkunft, Modell, Sensor, «an Home Assistant», Formel im Tooltip; ein Sprung am Fuß', () => {
    render(<HeuteSteuern antwort={steuernDemo()} />)
    // 4 Kacheln + 3 Zeilen (Überschuss, Kosten, Heizen): je genau ein «i».
    expect(screen.getAllByTestId('steuern-herkunft')).toHaveLength(7)
    // N1: in den vier Kacheln steht je Kachel nur das eine «i» — kein zweiter Tooltip an der Zahl (Formel/Hinweis).
    const kacheln = screen.getByTestId('steuern-kacheln')
    expect(within(kacheln).getAllByTestId('steuern-herkunft')).toHaveLength(4)
    const huellen = [...kacheln.querySelectorAll('span.cursor-help')]
    expect(huellen.filter((h) => !h.querySelector('[data-testid="steuern-herkunft"]'))).toHaveLength(0)
    // N2: «Überschuss erwartet heute» ohne Wetter-Bild.
    expect(kacheln.querySelectorAll('svg.lucide-sun')).toHaveLength(0)
    expect(kacheln.querySelectorAll('svg.lucide-target')).toHaveLength(1)
    for (const z of document.querySelectorAll('[data-testid="leiste-zeile"]')) {
      expect(within(z as HTMLElement).getAllByTestId('steuern-herkunft')).toHaveLength(1)
    }
    const bis = tooltip('Überschuss bis jetzt')
    expect(bis).toContain('Herkunft: gemessen')
    expect(bis).toContain('Sensor «Überschuss heute» (eedc_ueberschuss_heute_kwh)')
    expect(bis).toContain(GEHT_AN_HA_ERKLAERUNG)
    const erwartet = tooltip('Überschuss erwartet heute')
    expect(erwartet).toContain(UEBERSCHUSS_PROGNOSE_ERKLAERUNG)
    expect(erwartet).toContain('Herkunft: Modell A — 7-Tage-Profil der Live-Kachel (Überschuss, Fenster)')
    expect(erwartet).toContain(GEHT_NICHT_AN_HA_ERKLAERUNG)
    expect(erwartet).toContain(`Überschuss vor dem Auto: 2,8 kWh${'Überschuss vor dem Auto: der erwartete'}`)
    expect(erwartet).toContain(KEIN_SENSOR)
    // Beide Sensoren der Kachel «Letzte Stunde» mit ihrer Formel.
    const letzte = tooltip('Letzte Stunde')
    expect(letzte).toContain('Überschuss letzte Stunde: -2,53 kW')
    expect(letzte).toContain('Überschuss verfügbar: aus')
    expect(letzte).toContain('Formel: AN, wenn der Überschuss der letzten vollen Stunde über 0 liegt')
    const heizen = tooltip('Heizen')
    expect(heizen).toContain('Daikin Altherma 3 H HT · Günstige Heizstunden heute: 10 h')
    expect(heizen).toContain('Bosch Climate 5000 Multisplit · Günstige Heizstunden heute: 10 h')
    expect(heizen).toContain('Berechnung: 10 von 16 Stunden der erwarteten Heizzeit')
    const spruenge = screen.getAllByRole('link')
    expect(spruenge).toHaveLength(1)
    expect(spruenge[0]).toHaveAttribute('href', MQTT_EXPORT_HREF)
    expect(screen.getByTestId('steuern-fuss')).toHaveTextContent(
      /^Stand 07:26 Uhr · Welche Werte als Sensor an Home Assistant gehen, stellst du unter Einstellungen → Integration → MQTT-Export ein\.$/)
  })
})

describe('HeuteSteuern — Probe-Antwort (05.12.2026 13:20): Speicher, Geräte-Fenster, Fenster morgen', () => {
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 5, 13, 20), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('Speicher: «voll um» und «leer um» als Marken, alle Werte als Text an der Zeile', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const sp = zeile('speicher')
    expect(within(sp).getAllByTestId('leiste-marke')).toHaveLength(2)
    expect(within(sp).getByTestId('leiste-stunden-text')).toHaveTextContent('voll um 15:00 Uhrleer um 22:00 Uhr')
    expect(within(sp).getByTestId('leiste-text')).toHaveTextContent(
      'Ladestand 41,5 % · voll um 15:00 Uhr · leer um 22:00 Uhr · reicht bis Mitternacht: nein')
    const t = tooltip('Speicher')
    expect(t).toContain('Speicher voll um (Zeitstempel): 15:00 Uhr')
    expect(t).toContain('Herkunft: Modell B — 8-Wochen-Profil der Speicher-Simulation')
  })

  it('Heizstunden nicht zusammenhängend: zwei Stücke; Warmwasser mit Beträgen, Kühlfenster ohne, Ersparnis 0 zeigt ihre 0', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const heiz = document.querySelector('[data-zeile^="heizen"]') as HTMLElement
    expect(within(heiz).getAllByTestId('leiste-balken')).toHaveLength(2)
    expect(within(heiz).getByTestId('leiste-text')).toHaveTextContent(
      'günstig 14–16 Uhr, 22–23 Uhr · 3 von 9 Stunden der Heizzeit · Ersparnis 7 ct gegenüber dem Heizprofil')
    expect(within(heiz).getAllByTestId('leiste-saeule').length).toBeGreaterThan(0)
    expect(zeile('7:wp_warmwasser_fenster_ab')).toHaveTextContent('WarmwasserWärmepumpe Keller')
    expect(within(zeile('7:wp_warmwasser_fenster_ab')).getByTestId('leiste-text')).toHaveTextContent(
      '14–16 Uhr · Kosten 41 ct · Ersparnis 12 ct gegenüber jetzt')
    const kuehl = within(zeile('7:wp_kuehlfenster_ab')).getByTestId('leiste-text')
    expect(kuehl).toHaveTextContent(/^13–15 Uhr$/)
    expect(within(zeile('9:sonstiges_fenster_ab')).getByTestId('leiste-text')).toHaveTextContent(
      '19–21 Uhr · Ersparnis 0 ct gegenüber jetzt')
    expect(zeile('9:sonstiges_fenster_ab')).toHaveTextContent('Trocknersonstiger Verbraucher')
  })

  it('das günstigste Fenster liegt morgen: Kachel mit dem Tag, kein Rahmen auf der Achse von heute', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    expect(kachel('Günstigste 2 Stunden')).toHaveTextContent('09–11Uhr · So., 06.12.16,3 ct/kWh günstiger als jetzt')
    expect(within(zeile('kosten')).queryByTestId('leiste-rahmen')).not.toBeInTheDocument()
    expect(within(zeile('kosten')).getByTestId('leiste-text')).toHaveTextContent(
      'günstigste 2 Stunden So., 06.12., 09:00–11:00 Uhr, im Mittel 11,5 ct/kWh')
    // «Letzte Stunde» ohne «Überschuss verfügbar»: der Wert mit seiner Stunde.
    expect(kachel('Letzte Stunde')).toHaveTextContent('Letzte Stunde3,18kWStunde 12–13 Uhr')
  })

  it('«Heute gibt es nichts zu verschieben» aus dem Feld, mit der Schwelle; die Werte stehen weiter', () => {
    render(<HeuteSteuern antwort={steuernAntwort({ nichts_zu_verschieben: true, nichts_zu_verschieben_schwelle_kwh: 3 })} />)
    expect(screen.getByTestId('steuern-nichts-zu-verschieben')).toHaveTextContent(
      'Heute gibt es nichts zu verschieben: es wird kaum Überschuss erwartet (unter 3,0 kWh), und kein Zeitfenster bringt eine Ersparnis.')
    expect(screen.queryByText(OHNE_GRUNDLAGE_SATZ)).not.toBeInTheDocument()
    expect(screen.getByTestId('tagesleiste')).toBeInTheDocument()
    expect(kachel('Überschuss bis jetzt')).toHaveTextContent('9kWh')
  })

  it('MQTT-Export aus: ein Satz sagt warum, im «i» «geht nicht an Home Assistant», der Fuß wiederholt den Sprung nicht', () => {
    const a = steuernAntwort({ export_aktiviert: false })
    for (const g of [a.speicher, a.ueberschuss]) for (const w of g) w.an_home_assistant = false
    render(<HeuteSteuern antwort={a} />)
    expect(screen.getByTestId('steuern-export-aus')).toHaveTextContent(EXPORT_AUS_SATZ)
    expect(screen.getByTestId('steuern-fuss')).toHaveTextContent(/^Stand 13:20 Uhr$/)
    expect(screen.getAllByRole('link')).toHaveLength(1)
    expect(tooltip('Überschuss bis jetzt')).toContain(GEHT_NICHT_AN_HA_ERKLAERUNG)
  })

  it('die drei Grenz-Sätze an der Stelle; der Heizfenster-Satz nur mit Heizfenster', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const g = screen.getByTestId('steuern-grenzen')
    expect(g).toHaveTextContent(ZWEI_ANNAHMEN_SATZ)
    expect(g).toHaveTextContent(NUR_SONNE_SATZ)
    expect(g).toHaveTextContent(GEMEINSAMES_HEIZFENSTER_SATZ)
    const ohneHeiz = steuernAntwort()
    ohneHeiz.fenster[0].fenster.splice(1, 1)
    const { container } = render(<HeuteSteuern antwort={ohneHeiz} />)
    expect(within(container).getByTestId('steuern-grenzen')).not.toHaveTextContent(GEMEINSAMES_HEIZFENSTER_SATZ)
  })

  it('nach Mitternacht: 0 bis 00:00 Uhr und die letzte Stunde des Vortags aus der Antwort; «voll um» vom Vortag mit Tag', () => {
    const a = steuernAntwort({ stand: '2026-12-06T00:20:00', fenster: [], nichts_zu_verschieben: true })
    a.ueberschuss = [
      { ...a.ueberschuss[0], sensor: { ...a.ueberschuss[0].sensor, value: 0, attribute: { stand: '00:00' } } },
      { ...a.ueberschuss[1], sensor: { ...a.ueberschuss[1].sensor, value: 1.07, attribute: { stunde_von: '23:00', stunde_bis: '00:00' } } },
    ]
    render(<HeuteSteuern antwort={a} />)
    expect(kachel('Überschuss bis jetzt')).toHaveTextContent('0kWhbis 00:00 Uhr')
    expect(kachel('Letzte Stunde')).toHaveTextContent('1,07kWStunde 23–00 Uhr')
    expect(screen.getByTestId('steuern-fuss')).toHaveTextContent(/^Stand 00:20 Uhr/)
    // Der Zeitpunkt vom Vortag trägt seinen Tag und steht nicht als Marke auf der Achse von heute.
    expect(within(zeile('speicher')).getByTestId('leiste-text')).toHaveTextContent('voll um Sa., 05.12., 15:00 Uhr')
    expect(within(zeile('speicher')).queryAllByTestId('leiste-marke')).toHaveLength(0)
  })
})

describe('HeuteSteuern — ohne Grundlage (Lab rc73, Anlage 1 und 5: kein Verbrauchsprofil, einheitlicher Preis)', () => {
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 12, 7, 26), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('der Satz zur fehlenden Grundlage; nur die Kachel zum Fenster, ohne Vorteil; statt Kostenstreifen ein Satz, keine Achse', () => {
    const a = steuernDemo()
    const fenster = a.ueberschuss.find((w) => w.sensor.key === 'eedc_bestes_fenster_ab')!
    fenster.sensor.value = '2026-12-12T07:00:00+01:00'
    for (const [k, h] of [['dauer_1h', 1], ['dauer_2h', 2], ['dauer_3h', 3], ['dauer_4h', 4]] as const) {
      fenster.sensor.attribute[k] = {
        ab: '2026-12-12T07:00:00+01:00', bis: `2026-12-12T${String(7 + h).padStart(2, '0')}:00:00+01:00`, stunden: h,
        kosten_cent_kwh: 31.5, delta_cent_kwh_vs_jetzt: 0,
      }
    }
    fenster.sensor.attribute.kosten_profil_cent_kwh = Array.from({ length: 25 }, () => 31.5)
    Object.assign(a, {
      ueberschuss: [fenster], speicher: [], fenster: [], ueberschuss_vor_dem_auto_kwh: null, erwarteter_ueberschuss_aus: null,
      nichts_zu_verschieben: null,
    })
    render(<HeuteSteuern antwort={a} />)
    expect(screen.getByTestId('steuern-ohne-grundlage')).toHaveTextContent(OHNE_GRUNDLAGE_SATZ)
    expect(screen.queryByTestId('steuern-nichts-zu-verschieben')).not.toBeInTheDocument()
    expect(screen.getAllByTestId('steuern-herkunft')).toHaveLength(2)
    expect(kachel('Günstigste 2 Stunden')).toHaveTextContent('07–09Uhrnicht günstiger als jetzt — das günstigste Fenster kostet im Mittel 31,5 ct/kWh')
    expect(within(zeile('kosten')).getByTestId('leiste-satz')).toHaveTextContent(
      'Bis zum Ende der Vorschau ist kein Fenster von 2 Stunden günstiger als jetzt; das günstigste kostet im Mittel 31,5 ct/kWh.')
    expect(screen.queryAllByTestId('leiste-streifen')).toHaveLength(0)
    expect(screen.queryByTestId('leiste-stand-uhr')).not.toBeInTheDocument()
    expect(screen.queryByText('Überschuss vor dem Auto')).not.toBeInTheDocument()
  })
})
