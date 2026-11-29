/**
 * «Ein Sensor je Feld», Abschnitt 3 (L7) — der Dialog beim Wechsel der Quelle eines Felds mit eigenen Werten, je Lage.
 *
 * (1) **Frage** (Sensor aus Home Assistant, Werte vor seinem ersten Wert): über den Antworten seit wann Home Assistant den
 * Sensor führt und der Zeitraum der Werte davor (`bleiben.kopf`), Beschriftungen für einen Sensor aus Home Assistant, unter
 * «bleiben» die Sätze des Backends; «Übernehmen» sendet `fortsetzung`; kein Feld «Der neue Sensor zählt ab». (2) **Nur
 * Bestätigung** (keine Werte davor, `frage: false`): keine Antworten zur Wahl, «Übernehmen» ist sofort bereit und sendet
 * `fortsetzung`. (3) **Ablehnung** (Home Assistant führt noch keine Statistik, `moeglich: false`): nur «löschen» wählbar, der
 * Satz des Backends steht da. (4) **«Keine»**: Beschriftungen zur Lage (kein «neuer Sensor»), der Satz mit `werte_bis` vom
 * Backend. (5) Ohne `bleiben` (MQTT): die bisherigen Beschriftungen. (6) Der Lauf des Einzugs heißt nicht «Korrektur» und
 * nennt kein internes Wort. Der Client rechnet nichts.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import SensorwechselDialog, {
  BESTAETIGEN_TITEL, DIALOG_TITEL, GRUND_BLEIBEN_HA_FOLGE, GRUND_FORTSETZUNG, GRUND_FORTSETZUNG_FOLGE, GRUND_FORTSETZUNG_HA,
  GRUND_FORTSETZUNG_KEINE, GRUND_LOESCHEN, GRUND_LOESCHEN_KEINE, VORSCHAU_TITEL,
} from './SensorwechselDialog'
import {
  ANSETZEN_FERTIG_TAGE, ANSETZEN_LAEUFT, EINZUG_FERTIG, EINZUG_FERTIG_TAGE, EINZUG_LAEUFT, LAUF_LAEUFT, fortschrittSatz,
} from './KorrekturFortschritt'
import type { BleibenAngaben, KorrekturLaufStand, QuellePruefung } from '../../api/datenquellen'

const KOPF = ['Home Assistant führt für sensor.neu Statistik seit 22.11.2026 10:00 Uhr. Ab dann übernimmt eedc seine Werte — '
  + 'auch für die Zeit vor diesem Wechsel.', 'Davor hat eedc für dieses Feld Werte vom 08.10.2026 00:00 bis 22.11.2026 10:00 Uhr '
  + 'aus der bisherigen Quelle.']
const BLEIBEN: BleibenAngaben = {
  lage: 'werte_davor', moeglich: true, frage: true, seit: '2026-11-22T10:00:00', werte_von: '2026-10-08T00:00:00',
  werte_bis: '2026-11-22T10:00:00', monate: [], kopf: KOPF, saetze: ['Die Werte bis 22.11.2026 10:00 Uhr bleiben, wie sie sind.'],
  antwort: 'Bisherige Werte bleiben — ab 22.11.2026 10:00 Uhr zählt der neue Sensor',
}
const FRAGE: QuellePruefung = {
  grund_erforderlich: true, frage: true, ziel: 'ha', erster_wert: '2026-10-08T00:00:00', tage: 47, stand_alt: null,
  stand_neu: null, sensor_key: 'inv:2:ladung_kwh', label: 'Wallbox – Ladung', verzeichnet: true, bleiben: BLEIBEN,
  loeschen: { saetze: ['Gelöscht werden nur die Daten dieses Felds vor der Änderung.'], monate: [] },
}

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale.
beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 10, 26, 12, 0), shouldAdvanceTime: true }) })
afterEach(() => { vi.useRealTimers() })

const radio = (wert: 'fortsetzung' | 'loeschen') =>
  document.querySelector(`input[type="radio"][value="${wert}"]`) as HTMLInputElement | null
const ok = () => screen.getByRole('button', { name: /Übernehmen/ })

function dialog(f: QuellePruefung) {
  const onBestaetigen = vi.fn()
  render(<SensorwechselDialog isOpen fragen={[f]} onBestaetigen={onBestaetigen} onAbbrechen={vi.fn()} />)
  return onBestaetigen
}

describe('Ein Sensor je Feld — der Dialog je Lage', () => {
  it('(1) Frage: Kopf mit T1 und Zeitraum, Beschriftungen für Home Assistant, sendet «bleiben»', () => {
    const onBestaetigen = dialog(FRAGE)
    expect(screen.getByText(DIALOG_TITEL)).toBeInTheDocument()
    expect(DIALOG_TITEL).toBe('Was soll mit den bisherigen Werten geschehen?')        // Wortlaut Gernot 26.11.2026
    expect(screen.getByText(KOPF.join(' '))).toBeInTheDocument()
    // Antwort 1 mit dem Zeitpunkt vom Backend (`bleiben.antwort`), der Client formuliert nicht
    expect(radio('fortsetzung')?.closest('label')?.textContent).toContain(
      'Bisherige Werte bleiben — ab 22.11.2026 10:00 Uhr zählt der neue Sensor')
    expect(radio('loeschen')?.closest('label')?.textContent).toContain(GRUND_LOESCHEN)
    expect(screen.getByText(GRUND_BLEIBEN_HA_FOLGE)).toBeInTheDocument()
    expect(ok()).toBeDisabled()
    fireEvent.click(radio('fortsetzung')!)
    expect(screen.getByText('Die Werte bis 22.11.2026 10:00 Uhr bleiben, wie sie sind.')).toBeInTheDocument()
    expect(document.querySelector('input[type="datetime-local"]')).toBeNull()      // kein «Der neue Sensor zählt ab»
    fireEvent.click(ok())
    expect(onBestaetigen).toHaveBeenCalledWith({ 'inv:2:ladung_kwh': { grund: 'fortsetzung' } })
  })

  it('(2) nur Bestätigung: keine Wahl, «Übernehmen» sofort bereit und sendet «bleiben»', () => {
    const kopf = [KOPF[0], 'Davor hat eedc für dieses Feld keine Werte — es gibt nichts zu behalten.']
    const onBestaetigen = dialog({ ...FRAGE, frage: false, bleiben: { ...BLEIBEN, lage: 'ohne_werte_davor', frage: false, kopf,
      werte_von: null, werte_bis: null, saetze: ['eedc ersetzt die Werte dieses Felds durch die von sensor.neu.'] } })
    expect(screen.getByText(BESTAETIGEN_TITEL)).toBeInTheDocument()
    expect(radio('fortsetzung')).toBeNull()
    expect(radio('loeschen')).toBeNull()
    expect(screen.getByText(kopf.join(' '))).toBeInTheDocument()
    expect(screen.getByText(VORSCHAU_TITEL)).toBeInTheDocument()
    expect(ok()).not.toBeDisabled()
    fireEvent.click(ok())
    expect(onBestaetigen).toHaveBeenCalledWith({ 'inv:2:ladung_kwh': { grund: 'fortsetzung' } })
  })

  it('(3) Ablehnung: ohne Statistik in Home Assistant nur «löschen», der Satz des Backends steht da', () => {
    const satz = 'Home Assistant führt für sensor.neu noch keine Statistik. «Bisherige Werte bleiben» geht deshalb noch nicht.'
    const onBestaetigen = dialog({ ...FRAGE, bleiben: { ...BLEIBEN, lage: 'ohne_statistik', moeglich: false, seit: null,
      werte_von: null, werte_bis: null, kopf: [satz], saetze: [] } })
    expect(radio('fortsetzung')).toBeNull()
    expect(radio('loeschen')).not.toBeNull()
    expect(screen.getByText(satz)).toBeInTheDocument()
    fireEvent.click(radio('loeschen')!)
    fireEvent.click(ok())
    expect(onBestaetigen).toHaveBeenCalledWith({ 'inv:2:ladung_kwh': { grund: 'loeschen' } })
  })

  it('(3b) Home Assistant nicht erreichbar (kein Zeitpunkt): «Bisherige Werte bleiben» ohne Zusatz', () => {
    dialog({ ...FRAGE, bleiben: { ...BLEIBEN, lage: 'ha_nicht_erreichbar', seit: null, werte_von: null, werte_bis: null,
      kopf: ['Home Assistant ist gerade nicht erreichbar.'], saetze: [], antwort: 'Bisherige Werte bleiben' } })
    const label = radio('fortsetzung')?.closest('label')?.textContent ?? ''
    expect(label).toContain(GRUND_FORTSETZUNG_HA)
    expect(label).not.toContain('zählt der neue Sensor')
  })

  it('(4) «Keine»: Beschriftungen zur Lage, der Satz mit dem Ende der Werte vom Backend', () => {
    const satz = 'Die gespeicherten Werte bis 23.11.2026 04:00 Uhr bleiben sichtbar und werden nicht mehr verändert. '
      + 'Danach zählt das Feld 0; gelöscht wird nichts.'
    dialog({ ...FRAGE, ziel: 'keine', bleiben: null, bleiben_satz: satz, werte_bis: '2026-11-23T04:00:00' })
    const bleiben = radio('fortsetzung')?.closest('label')?.textContent ?? ''
    const loeschen = radio('loeschen')?.closest('label')?.textContent ?? ''
    expect(bleiben).toContain(GRUND_FORTSETZUNG_KEINE)
    expect(loeschen).toContain(GRUND_LOESCHEN_KEINE)
    expect(bleiben + loeschen).not.toMatch(/neue[nr]? Sensor/)        // Sprengsatz: die alten Beschriftungen nennen ihn
    expect(screen.getByText(satz)).toBeInTheDocument()
  })

  it('(5) ohne bleiben (MQTT): die bisherigen Beschriftungen und der bisherige Satz', () => {
    dialog({ ...FRAGE, ziel: 'mqtt', bleiben: null })
    expect(radio('fortsetzung')?.closest('label')?.textContent).toContain(GRUND_FORTSETZUNG)
    expect(screen.getByText(GRUND_FORTSETZUNG_FOLGE)).toBeInTheDocument()
  })
})

describe('Ein Sensor je Feld — der Lauf an der Fläche', () => {
  const stand = (z: Partial<KorrekturLaufStand>): KorrekturLaufStand => ({
    lauf: 'l', sensor_key: 'inv:2:ladung_kwh', status: 'laeuft', tage: 0, erledigt: 0, fehler: [], beginn: null, ende: null,
    fuellen_offen: false, ...z,
  })

  it('(6) der Einzug: eigene Sätze in Anwender-Sprache, nicht «Korrektur», kein internes Wort', () => {
    expect(fortschrittSatz(stand({ art: 'einzug' }))).toBe(EINZUG_LAEUFT)
    expect(fortschrittSatz(stand({ art: 'einzug', status: 'fertig' }))).toBe(EINZUG_FERTIG)
    expect(fortschrittSatz(stand({ art: 'einzug', status: 'fertig', tage: 5, erledigt: 5 }))).toBe(EINZUG_FERTIG_TAGE('5 Tage'))
    for (const z of [stand({ art: 'einzug' }), stand({ art: 'einzug', status: 'fertig', tage: 1 })]) {
      expect(fortschrittSatz(z)).not.toMatch(/Korrektur|Einzug|eingefroren/)
      expect(fortschrittSatz(z)).not.toBe(LAUF_LAEUFT)                      // Sprengsatz: ohne eigene Art der neutrale Satz
    }
  })

  it('(7) ein offener Lauf aus 4.3.2 (Ansetzen) heißt weiter nicht «Korrektur»', () => {
    expect(fortschrittSatz(stand({ art: 'ansetzen' }))).toBe(ANSETZEN_LAEUFT)
    expect(fortschrittSatz(stand({ art: 'ansetzen', status: 'fertig', tage: 4, erledigt: 4 }))).toBe(ANSETZEN_FERTIG_TAGE('4 Tage'))
    expect(fortschrittSatz(stand({}))).toBe(LAUF_LAEUFT)
  })
})
