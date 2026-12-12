/**
 * HeuteSteuern (Stufe C4, O-4): jede Zahl ist ein Feld der Antwort, je Wert Sensor und «geht / geht nicht an Home
 * Assistant» im Tooltip am «i» (seit 12.12.2026 keine Statuszeile mehr), kein Betrag ohne Sensor (das Kühlfenster trägt keinen), «nichts zu verschieben» und die fehlende Grundlage
 * aus dem Feld der Antwort, die drei Grenz-Sätze an der Stelle, nach Mitternacht die Stunde aus der Antwort.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { HeuteSteuern } from './HeuteSteuern'
import {
  EXPORT_AUS_SATZ, GEHT_AN_HA_ERKLAERUNG, GEHT_NICHT_AN_HA_ERKLAERUNG, GEMEINSAMES_HEIZFENSTER_SATZ, KEIN_SENSOR,
  MQTT_EXPORT_HREF, NUR_SONNE_SATZ, OHNE_GRUNDLAGE_SATZ, ZWEI_ANNAHMEN_SATZ, UEBERSCHUSS_PROGNOSE_ERKLAERUNG,
} from './heuteSteuernTexte'
import { steuernAntwort } from '../../test/steuernAntwort'

/** Die Zeile eines Werts: das Element, das Name, «i» und Wert trägt (gefunden über den Namen des «i»). */
function zeile(name: string): HTMLElement {
  const el = screen.getAllByRole('img', { name: `Herkunft von «${name}»` }).map((n) => n.closest('.py-1\\.5')).find(Boolean)
  if (!el) throw new Error(`keine Zeile «${name}»`)
  return el as HTMLElement
}

describe('HeuteSteuern', () => {
  // Feste Uhr (Wächter N7): die Fälle tragen Zeitpunkte vom 05.12.2026; die Uhr steht auf dem Stand der Probe-Antwort.
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 5, 13, 20), shouldAdvanceTime: true }) })
  afterEach(() => { vi.useRealTimers() })

  it('Werte = Felder: Sensor-Wert, Stunde aus dem Attribut, Sensor-Name und «an Home Assistant» je Wert', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    // Speicher.
    expect(within(zeile('Ladestand')).getByText('41,5 %')).toBeInTheDocument()
    expect(within(zeile('Speicher reicht bis Mitternacht')).getByText('aus')).toBeInTheDocument()
    // Überschuss: gemessen mit der Stunde aus der Antwort.
    const heute = zeile('Überschuss heute')
    expect(heute).toHaveTextContent('· bis 13:00 Uhr')
    expect(within(heute).getByText('9 kWh')).toBeInTheDocument()
    const letzte = zeile('Überschuss letzte Stunde')
    expect(letzte).toHaveTextContent('Stunde 12:00–13:00 Uhr')
    expect(within(letzte).getByText('3,18 kW')).toBeInTheDocument()
    // Ein Zeitpunkt an einem anderen Tag als dem des Laufs trägt den Tag.
    expect(within(zeile('Bestes Fenster ab')).getByText('So., 06.12., 09:00 Uhr')).toBeInTheDocument()
    const auto = zeile('Überschuss vor dem Auto')
    expect(within(auto).getByText('10,4 kWh')).toBeInTheDocument()
    // Die Gruppe «Prognose-Abweichung» der Antwort steht nicht im Block (O-4 nennt sie nicht; der Kopf trägt den Lage-Satz).
    expect(screen.queryByText('Prognose-Abweichung heute')).not.toBeInTheDocument()
    expect(screen.queryByText('18,3 %')).not.toBeInTheDocument()
    // Gegenprobe: keine Zahl, die der Client bildete (6 + 10,4 = 16,4; 9 − 5,575 = 3,4) und kein Euro-Betrag.
    expect(screen.queryByText(/16,4|3,4 kWh/)).not.toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/€/)
    // Stand aus der Antwort; die Modell-Erklärung steht nicht mehr im Fuß, sondern im Tooltip am «i».
    const fuss = screen.getByTestId('steuern-fuss')
    expect(fuss).toHaveTextContent(/^Stand 13:20 Uhr · /)
    expect(fuss).not.toHaveTextContent('Modell')
  })

  it('keine Statuszeile unter den Werten: Herkunft, Sensor und «an Home Assistant» im Tooltip am «i»; ein Sprung am Fuß', () => {
    // Gernot 12.12.2026: «gemessen · Sensor … · geht (nicht) an Home Assistant» ist Auskunft über eedc — hinter ein «i».
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    for (const name of ['Überschuss heute', 'Überschuss letzte Stunde', 'Überschuss-Prognose heute', 'Überschuss vor dem Auto']) {
      const z = zeile(name)
      expect(z).not.toHaveTextContent(/Home Assistant|Sensor|eedc_|Modell|gemessen ·/)
      expect(z.querySelectorAll('p')).toHaveLength(0) // keine Zeile unter dem Wert
    }
    // Ein «i» je Wert, mit Namen: 3 Speicher + 4 Überschuss + «vor dem Auto» + 4 Fenster.
    const knoepfe = screen.getAllByTestId('steuern-herkunft')
    expect(knoepfe).toHaveLength(12)
    expect(screen.getByRole('img', { name: 'Herkunft von «Überschuss heute»' })).toBe(within(zeile('Überschuss heute')).getByTestId('steuern-herkunft'))
    // Das «i» steht direkt hinter dem Namen, vor dem Bezug, und hängt am letzten Wort des Namens (bricht nie allein um).
    const letzte = within(zeile('Überschuss letzte Stunde'))
    expect(letzte.getByTestId('steuern-name')).toHaveTextContent(/^Überschuss letzte Stunde · Stunde 12:00–13:00 Uhr$/)
    const zusammen = letzte.getByTestId('steuern-herkunft').closest('.whitespace-nowrap') as HTMLElement
    expect(zusammen.textContent).toBe('Stunde')
    expect(zusammen.nextElementSibling).toHaveTextContent(/^· Stunde 12:00–13:00 Uhr$/)
    // Gemessen, mit Sensor, geht an Home Assistant.
    fireEvent.click(within(zeile('Überschuss heute')).getByTestId('steuern-herkunft'))
    expect(screen.getByText('Herkunft: gemessen')).toBeInTheDocument()
    expect(screen.getByText('Sensor «Überschuss heute» (eedc_ueberschuss_heute_kwh)')).toBeInTheDocument()
    expect(screen.getByText(GEHT_AN_HA_ERKLAERUNG)).toBeInTheDocument()
    fireEvent.click(document.body)
    expect(screen.queryByText(GEHT_AN_HA_ERKLAERUNG)).not.toBeInTheDocument()
    // Modell A mit der Beschreibung aus der Antwort; geht nicht an Home Assistant.
    fireEvent.click(within(zeile('Überschuss-Prognose heute')).getByTestId('steuern-herkunft'))
    expect(screen.getByText('Herkunft: Modell A — 7-Tage-Profil der Live-Kachel (Überschuss, Fenster)')).toBeInTheDocument()
    expect(screen.getByText('Sensor «Überschuss-Prognose heute» (eedc_ueberschuss_prognose_heute_kwh)')).toBeInTheDocument()
    expect(screen.getByText(GEHT_NICHT_AN_HA_ERKLAERUNG)).toBeInTheDocument()
    fireEvent.click(document.body)
    // Ohne Sensor: kein Satz zu Home Assistant.
    fireEvent.click(within(zeile('Überschuss vor dem Auto')).getByTestId('steuern-herkunft'))
    expect(screen.getByText(KEIN_SENSOR)).toBeInTheDocument()
    expect(screen.getByText(/^Herkunft: Modell A — /)).toBeInTheDocument()
    expect(screen.queryByText(GEHT_NICHT_AN_HA_ERKLAERUNG)).not.toBeInTheDocument()
    expect(screen.queryByText(GEHT_AN_HA_ERKLAERUNG)).not.toBeInTheDocument()
    fireEvent.click(document.body)
    // Genau ein Sprung zu Einstellungen → Integration → MQTT-Export, am Fuß.
    const spruenge = screen.getAllByRole('link')
    expect(spruenge).toHaveLength(1)
    expect(spruenge[0]).toHaveAttribute('href', MQTT_EXPORT_HREF)
    expect(spruenge[0]).toHaveTextContent('Einstellungen → Integration → MQTT-Export')
    expect(screen.getByTestId('steuern-fuss')).toHaveTextContent(
      'Welche Werte als Sensor an Home Assistant gehen, stellst du unter Einstellungen → Integration → MQTT-Export ein.')
  })

  it('Karten aus genau diesen Werten, höchstens drei, in der Reihenfolge der Antwort; Beträge nur, wo ein Sensor sie trägt', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const karten = screen.getByTestId('steuern-karten')
    const k = within(karten)
    expect(karten.children).toHaveLength(3)
    expect(k.getByText('Speicher lädt aus Überschuss')).toBeInTheDocument()
    expect(k.getByText('voll um 15:00 Uhr')).toBeInTheDocument()
    expect(k.getAllByText('Gerät ins günstigste Fenster')).toHaveLength(2)
    expect(k.getByText('Wärmepumpe Keller · Warmwasser-Fenster ab')).toBeInTheDocument()
    expect(k.getByText('14:00–16:00 Uhr')).toBeInTheDocument()
    expect(k.getByText('Kosten 41 ct · Ersparnis 12 ct gegenüber jetzt')).toBeInTheDocument()
    expect(k.getByText('günstige Stunden: 14:00, 15:00, 22:00 Uhr')).toBeInTheDocument()
    expect(k.getByText('Ersparnis 7 ct gegenüber dem Heizprofil')).toBeInTheDocument()
    // Kühlfenster und Trockner haben keine Karte mehr (drei sind voll), stehen aber in der Liste.
    expect(k.queryByText(/Kühlfenster/)).not.toBeInTheDocument()
    expect(screen.getByText('Trockner')).toBeInTheDocument()
    expect(screen.queryByTestId('steuern-nichts-zu-verschieben')).not.toBeInTheDocument()
  })

  it('Kühlfenster ohne Betrag — auch keine 0; ein Sensor mit Ersparnis 0 zeigt seine 0 (Gegenprobe)', () => {
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const kuehl = zeile('Kühlfenster ab')
    expect(kuehl).toHaveTextContent('13:00–15:00 Uhr')
    expect(kuehl).not.toHaveTextContent(/ct|€|Kosten|Ersparnis|0,00/)
    expect(zeile('Fenster ab')).toHaveTextContent('Ersparnis 0 ct gegenüber jetzt')
    // Ein Fenster an einem anderen Tag nennt den Tag einmal; über Mitternacht beide Tage.
    const morgen = steuernAntwort({ nichts_zu_verschieben: true })
    morgen.fenster[1].fenster[0].wert.sensor.attribute = { ab: '2026-12-06T09:00:00+01:00', bis: '2026-12-06T11:00:00+01:00' }
    morgen.fenster[0].fenster[0].wert.sensor.attribute = { ab: '2026-12-05T23:00:00+01:00', bis: '2026-12-06T01:00:00+01:00' }
    const m = render(<HeuteSteuern antwort={morgen} />)
    expect(m.getByText('So., 06.12., 09:00–11:00 Uhr')).toBeInTheDocument()
    expect(m.getByText('23:00–So., 06.12., 01:00 Uhr')).toBeInTheDocument()
    // Auch eine Kühlfenster-Antwort MIT Kosten-Feld zeigt keinen Betrag (das Fenster trägt kein Ersparnis-Attribut).
    const a = steuernAntwort()
    a.fenster[0].fenster[2].kosten_cent = 5
    a.nichts_zu_verschieben = true
    const { container } = render(<HeuteSteuern antwort={a} />)
    const zweite = within(container).getAllByRole('img', { name: 'Herkunft von «Kühlfenster ab»' })[0].closest('.py-1\\.5') as HTMLElement
    expect(zweite).not.toHaveTextContent(/ct|Kosten/)
  })

  it('«Heute gibt es nichts zu verschieben» aus dem Feld — statt der Karten, mit der Schwelle aus der Antwort', () => {
    render(<HeuteSteuern antwort={steuernAntwort({ nichts_zu_verschieben: true, nichts_zu_verschieben_schwelle_kwh: 3 })} />)
    expect(screen.getByTestId('steuern-nichts-zu-verschieben')).toHaveTextContent(
      'Heute gibt es nichts zu verschieben: es wird kaum Überschuss erwartet (unter 3,0 kWh), und kein Zeitfenster bringt eine Ersparnis.')
    expect(screen.queryByTestId('steuern-karten')).not.toBeInTheDocument()
    expect(screen.queryByText(OHNE_GRUNDLAGE_SATZ)).not.toBeInTheDocument()
    // Die Werte stehen weiter.
    expect(screen.getByText('41,5 %')).toBeInTheDocument()
  })

  it('ohne Verbrauchsprofil: der Satz zur fehlenden Grundlage, nicht «nichts zu verschieben», keine Karten', () => {
    render(<HeuteSteuern antwort={steuernAntwort({
      nichts_zu_verschieben: null, erwarteter_ueberschuss_aus: null, ueberschuss_vor_dem_auto_kwh: null,
      ueberschuss: [], fenster: [],
    })} />)
    expect(screen.getByTestId('steuern-ohne-grundlage')).toHaveTextContent(OHNE_GRUNDLAGE_SATZ)
    expect(screen.queryByTestId('steuern-nichts-zu-verschieben')).not.toBeInTheDocument()
    expect(screen.queryByTestId('steuern-karten')).not.toBeInTheDocument()
    expect(screen.queryByText('Überschuss vor dem Auto')).not.toBeInTheDocument()
  })

  it('MQTT-Export aus: kein Wert geht an Home Assistant, ein Satz sagt warum', () => {
    const a = steuernAntwort({ export_aktiviert: false })
    for (const g of [a.speicher, a.ueberschuss]) for (const w of g) w.an_home_assistant = false
    for (const g of a.fenster) for (const f of g.fenster) f.wert.an_home_assistant = false
    render(<HeuteSteuern antwort={a} />)
    expect(screen.getByTestId('steuern-export-aus')).toHaveTextContent(EXPORT_AUS_SATZ)
    // Der Fuß wiederholt den Sprung nicht: ein Link, der des Satzes oben.
    expect(screen.getByTestId('steuern-fuss')).toHaveTextContent(/^Stand 13:20 Uhr$/)
    expect(screen.getAllByRole('link')).toHaveLength(1)
    fireEvent.click(within(zeile('Überschuss heute')).getByTestId('steuern-herkunft'))
    expect(screen.getByText(GEHT_NICHT_AN_HA_ERKLAERUNG)).toBeInTheDocument()
  })

  it('die drei Grenz-Sätze an der Stelle; das Heizfenster-Satz nur mit Heizfenster', () => {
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

  it('Überschuss-Prognose: die Zeile sagt «für den ganzen Tag, aus der Prognose» — neben dem gemessenen Überschuss', () => {
    // Nacharbeit (Sitzung 5): «Überschuss-Prognose heute 6 kWh» stand neben «Überschuss heute 9 kWh bis 13:00 Uhr» und las
    // sich wie ein Rest. Der Sensor zählt Σ max(0; PV-Prognose − Verbrauchsprognose) über alle 24 Stunden des Modells.
    render(<HeuteSteuern antwort={steuernAntwort()} />)
    const prognose = zeile('Überschuss-Prognose heute')
    expect(prognose).toHaveTextContent('Überschuss-Prognose heute · für den ganzen Tag, aus der Prognose')
    expect(within(prognose).getByText('6 kWh')).toBeInTheDocument()
    fireEvent.mouseEnter(within(prognose).getByTestId('steuern-bezug-tipp'))
    expect(screen.getByText(UEBERSCHUSS_PROGNOSE_ERKLAERUNG)).toBeInTheDocument()
    expect(UEBERSCHUSS_PROGNOSE_ERKLAERUNG).toContain('Was heute schon gemessen ist, ist nicht eingerechnet')
    // Gegenprobe: der gemessene Überschuss behält seine Stunde und bekommt den Zusatz nicht.
    const gemessen = zeile('Überschuss heute')
    expect(gemessen).toHaveTextContent('· bis 13:00 Uhr')
    expect(gemessen).not.toHaveTextContent('für den ganzen Tag')
  })

  it('nach Mitternacht: die Sicht zeigt, was die Antwort trägt — 0 bis 00:00 Uhr und die letzte Stunde des Vortags', () => {
    const a = steuernAntwort({ stand: '2026-12-06T00:20:00', fenster: [], nichts_zu_verschieben: true })
    a.ueberschuss = [
      { ...a.ueberschuss[0], sensor: { ...a.ueberschuss[0].sensor, value: 0, attribute: { stand: '00:00' } } },
      { ...a.ueberschuss[1], sensor: { ...a.ueberschuss[1].sensor, value: 1.07, attribute: { stunde_von: '23:00', stunde_bis: '00:00' } } },
    ]
    render(<HeuteSteuern antwort={a} />)
    const heute = zeile('Überschuss heute')
    expect(heute).toHaveTextContent('· bis 00:00 Uhr')
    expect(within(heute).getByText('0 kWh')).toBeInTheDocument()
    expect(zeile('Überschuss letzte Stunde')).toHaveTextContent('Stunde 23:00–00:00 Uhr1,07 kW')
    expect(screen.getByText(/^Stand 00:20 Uhr/)).toBeInTheDocument()
    // Der Speicher-Zeitpunkt vom Vortag trägt seinen Tag.
    expect(zeile('Speicher voll um (Zeitstempel)')).toHaveTextContent('Sa., 05.12., 15:00 Uhr')
  })
})
