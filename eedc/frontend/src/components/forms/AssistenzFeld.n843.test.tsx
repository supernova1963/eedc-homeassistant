/**
 * N-843 (Entscheid Gernot 7.12.2026, „Weg 1"): ein nicht gemessener Vorschlag steht nicht als Wert im Feld. Das leere
 * Feld zeigt ihn als Platzhalter, seine Quelle in der Zeile darunter, und bietet „andere Quelle" an — auch an einem ruhigen (optionalen) Feld im
 * Geräte-Raster; erst das Auswählen übernimmt ihn. Gegenprobe im selben Test: ein gefülltes ruhiges Feld bleibt still.
 */
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import AssistenzFeld from './AssistenzFeld'
import type { FeldStatus } from '../../api/monatsabschluss'

const status: FeldStatus = {
  feld: 'ladung_kwh', label: 'Ladung', einheit: 'kWh', aktueller_wert: null, aktueller_text: null, quelle: null,
  vorschlaege: [
    { wert: 180.7, quelle: 'vormonat', konfidenz: 80, beschreibung: 'Wert vom Vormonat', vorgabe: false },
    { wert: 170, quelle: 'vorjahr', konfidenz: 70, beschreibung: 'Wert vom 12/2025', vorgabe: false },
  ],
  warnungen: [], strategie: null, sensor_id: null, typ: 'number', gruppe: null,
}

describe('AssistenzFeld — N-843', () => {
  it('leer: Platzhalter mit Wert und Quelle, „andere Quelle" erreichbar, ein Klick setzt den Wert', () => {
    const onChange = vi.fn()
    const { rerender } = render(
      <AssistenzFeld label="Ladung" name="inv-1-ladung_kwh" value="" onChange={onChange} feldStatus={status} nurBeiAufmerksamkeit />,
    )
    const input = document.querySelector('input[name="inv-1-ladung_kwh"]') as HTMLInputElement
    expect(input.value).toBe('')
    expect(input.placeholder).toBe('Vorschlag: 180,7')          // die Zahl im Feld, die Quelle in der Zeile darunter
    expect(screen.getByText('Quelle: Vormonat')).toBeTruthy()
    fireEvent.click(screen.getByText('andere Quelle'))
    expect(screen.getByText('180,7')).toBeTruthy()                 // Auswahl in deutscher Schreibweise wie der Platzhalter
    fireEvent.click(screen.getByText('170'))
    expect(onChange).toHaveBeenCalledWith('170')

    // neben der Meldung «Pflichtfeld» (Speichern mit leerem Pflichtfeld) bleibt „andere Quelle" erreichbar
    rerender(
      <AssistenzFeld label="Ladung" name="inv-1-ladung_kwh" value="" onChange={onChange} feldStatus={status} error="Pflichtfeld" />,
    )
    expect(screen.getByText('andere Quelle')).toBeTruthy()

    // ausgewählt: das Etikett nennt die Quelle des gewählten Vorschlags
    rerender(
      <AssistenzFeld label="Ladung" name="inv-1-ladung_kwh" value="170" onChange={onChange} feldStatus={status} nurBeiAufmerksamkeit />,
    )
    expect(document.body.textContent).toContain('Vorjahr')

    // Gegenprobe: ein ruhiges Feld mit Messwert zeigt keine Zeile
    const gemessen: FeldStatus = { ...status, vorschlaege: [{ wert: 12, quelle: 'ha_statistics', konfidenz: 92, beschreibung: '', vorgabe: true }] }
    rerender(
      <AssistenzFeld label="Ladung" name="inv-1-ladung_kwh" value="12" onChange={onChange} feldStatus={gemessen} nurBeiAufmerksamkeit />,
    )
    expect(screen.queryByText('andere Quelle')).toBeNull()

    // ein vorbelegter gerechneter Vorschlag heißt „berechnet", Tooltip = seine Beschreibung; Gegenprobe: ein Messwert
    // heißt weiter „gemessen"
    const kraftstoff: FeldStatus = { ...status, feld: 'kraftstoffpreis_euro', gruppe: 'preise', vorschlaege: [
      { wert: 1.942, quelle: 'berechnung', konfidenz: 85, beschreibung: 'Monatsdurchschnitt aus EU Weekly Oil Bulletin', vorgabe: true },
    ] }
    rerender(<AssistenzFeld label="Ø Benzinpreis" name="kraftstoffpreis_euro" value="1.942" onChange={onChange} feldStatus={kraftstoff} />)
    expect(screen.getByText('berechnet')).toBeTruthy()
    expect(screen.getByTitle('Monatsdurchschnitt aus EU Weekly Oil Bulletin')).toBeTruthy()
    rerender(<AssistenzFeld label="Ladung" name="inv-1-ladung_kwh" value="12" onChange={onChange} feldStatus={gemessen} />)
    expect(screen.queryByText('berechnet')).toBeNull()
    expect(screen.getByText('gemessen')).toBeTruthy()
  })
})
