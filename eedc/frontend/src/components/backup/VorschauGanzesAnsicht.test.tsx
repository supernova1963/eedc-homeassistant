/**
 * Lab-Abnahme L2 (9.12.2026, Bild Gernot an rc65): «Seit dem Vollbackup» zeigte je Feld eine Zeile ohne das Feld — bei der
 * Demo-Anlage seitenlang wortgleich. Jetzt je Satz eine Zeile mit den Feldern darunter (bis fünf ausgeschrieben, darüber zum
 * Aufklappen), bei mehreren Anlagen je Anlage; `monate_ohne_monatszeile` bleibt darunter. Gegenprobe im selben Fall: dieselbe
 * Prüfung an der Darstellung «je Feld eine Zeile» (Zusammenfassung aus) ist rot.
 */
import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, within } from '@testing-library/react'
import type { VorschauGanzes } from '../../api/vollbackup'
import VorschauGanzesAnsicht, { UEBERSCHRIFTEN } from './VorschauGanzesAnsicht'
import { AUSGESCHRIEBEN_BIS, betrifftSatz, betrifftZahl } from './zeilenGruppen'

const MQTT = 'MQTT: für die Zeit seit der letzten gesicherten Stunde (09.12.2026 06:00) bleibt das Feld leer.'
const MQTT_MENGE = 'MQTT: für die Zeit seit der letzten gesicherten Stunde (09.12.2026 06:00) bleibt das Feld leer; die Menge kommt nur bei einem Gesamtzähler gebündelt in der ersten Stunde nach dem Zurückspielen nach.'
const HA_WEG = 'Home Assistant: nicht erreichbar — ob eedc die Zeit seit dem Backup nachholen kann, lässt sich jetzt nicht prüfen.'
const MONAT = 'Demo-Anlage, November 2026: das Vollbackup trägt keinen Monatsabschluss — …'
const VIELE = Array.from({ length: 8 }, (_, i) => `PV-Leistung String ${i + 1}`)

function vorschau(felder: VorschauGanzes['seit_dem_backup']['felder'], anlagen = [{ id: 4, name: 'Demo-Anlage' }]): VorschauGanzes {
  return {
    kennung: 'k1', moeglich: true, ablehnungen: [], bestaetigungen: [], hinweise: [],
    backup: { umfang: anlagen.length > 1 ? 'alle' : 'anlage', eedc_version: '4.3.7', installation: 'addon', alter_text: 'Das Vollbackup ist 2 Stunden alt.', anlagen },
    lage: { code: 'einzige_ersetzen', text: null, anlage_id: 4 }, sicherheits_backup_text: null, teile_moeglich: true, ein_teil_moeglich: true,
    ha_abgleich: [], seit_dem_backup: { felder }, monate_ohne_monatszeile: [{ text: MONAT }], ersetzen: null,
    zugang: [], einstellungen_installation: [], zwilling: { text: null },
  }
}

const feld = (label: string, text: string, anlage_id = 4) => ({ key: `inv:1:${label}`, anlage_id, label, text })

/** Die Prüfung des Abschnitts: kein Satz doppelt, jedes Feld genannt. Leere Liste ⇒ in Ordnung. */
function maengel(abschnitt: HTMLElement, saetze: string[], felder: string[]): string[] {
  const text = abschnitt.textContent ?? ''
  const doppelt = saetze.filter((s) => text.split(s).length - 1 > 1).map((s) => `doppelt: ${s.slice(0, 30)}`)
  const fehlt = felder.filter((f) => !text.includes(f)).map((f) => `fehlt: ${f}`)
  return [...doppelt, ...fehlt]
}

describe('VorschauGanzesAnsicht · «Seit dem Vollbackup» fasst gleichlautende Sätze zusammen', () => {
  it('viele gleiche Sätze ⇒ eine Zeile mit Zahl zum Aufklappen; wenige ⇒ Namen ausgeschrieben; Monate darunter', () => {
    const felder = [...VIELE.map((l) => feld(l, MQTT)), feld('Netzbezug', MQTT_MENGE), feld('Einspeisung', MQTT_MENGE)]
    const { container } = render(<VorschauGanzesAnsicht vorschau={vorschau(felder)} bestaetigt={[]} onBestaetigt={() => undefined} />)
    const abschnitt = screen.getByText(UEBERSCHRIFTEN.seit).closest('section') as HTMLElement
    const zeilen = abschnitt.querySelectorAll(':scope > div > div > ul > li')
    expect(zeilen.length).toBe(3)                                                     // zwei Sätze + ein Monat, statt 10 + 1
    expect(within(abschnitt).getAllByText(MQTT)).toHaveLength(1)
    expect(within(abschnitt).getAllByText(MQTT_MENGE)).toHaveLength(1)
    expect(within(abschnitt).getByText(betrifftSatz(['Netzbezug', 'Einspeisung']))).toBeTruthy()
    expect(VIELE.length).toBeGreaterThan(AUSGESCHRIEBEN_BIS)
    const summary = within(abschnitt).getByText(betrifftZahl(8))
    const details = summary.closest('details') as HTMLDetailsElement
    expect(details.open).toBe(false)
    for (const l of VIELE) expect(within(details).getByText(l)).toBeTruthy()          // vollständige Liste beim Aufklappen
    fireEvent.click(summary)
    expect(details.open).toBe(true)
    expect(zeilen[2].textContent).toBe(MONAT)                                        // monate_ohne_monatszeile bleibt darunter
    expect(maengel(abschnitt, [MQTT, MQTT_MENGE], [...VIELE, 'Netzbezug', 'Einspeisung'])).toEqual([])
    // Gegenprobe: «je Feld eine Zeile» (die Darstellung vor dem 9.12.) fällt durch dieselbe Prüfung.
    container.remove()
    const alt = document.createElement('section')
    alt.innerHTML = `<ul>${felder.map((f) => `<li>${f.text}</li>`).join('')}</ul>`
    expect(maengel(alt, [MQTT, MQTT_MENGE], [...VIELE, 'Netzbezug', 'Einspeisung']).length).toBeGreaterThan(0)
  })

  it('mehrere Anlagen ⇒ je Anlage getrennt mit Namen, in der Reihenfolge der Antwort', () => {
    const anlagen = [{ id: 1, name: 'Haus' }, { id: 4, name: 'Demo-Anlage' }]
    const felder = [feld('PV', HA_WEG, 1), feld('Netzbezug', HA_WEG, 1), feld('Speicher', MQTT, 4), feld('Wallbox', MQTT, 4)]
    render(<VorschauGanzesAnsicht vorschau={vorschau(felder, anlagen)} bestaetigt={[]} onBestaetigt={() => undefined} />)
    const abschnitt = screen.getByText(UEBERSCHRIFTEN.seit).closest('section') as HTMLElement
    const namen = [...abschnitt.querySelectorAll('p.font-medium')].map((p) => p.textContent)
    expect(namen).toEqual(['Haus', 'Demo-Anlage'])
    expect(within(abschnitt).getByText(betrifftSatz(['PV', 'Netzbezug']))).toBeTruthy()
    expect(within(abschnitt).getByText(betrifftSatz(['Speicher', 'Wallbox']))).toBeTruthy()
  })
})
