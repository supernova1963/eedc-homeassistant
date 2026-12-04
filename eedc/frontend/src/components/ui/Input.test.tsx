import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import Input from './Input'

/**
 * SoT-Probe zum Autofill-Riegel (`suchfeld`), N-425.
 *
 * Der Anlass ist ein Melderfall, kein Komfortwunsch: Radiocarbonat (simon42
 * T89667 #316/#319) hielt die Einstellungen für kaputt, weil sein Firefox
 * „frank" in das Suchfeld schrieb — jeder der sieben Reiter zeigte dieselbe
 * leere Trefferliste. Nach **jedem** Löschen füllte der Browser sofort nach; er
 * hat sich am Ende beholfen, indem er Autofill global abschaltete.
 *
 * ⚠ Diese Probe misst, was WIR ausliefern — das gerenderte Attribut. Sie misst
 * NICHT, ob ein bestimmter Browser sich daran hält; das ist browserabhängig und
 * von uns nicht geprüft. Ein grüner Lauf hier ist deshalb kein Beleg dafür, dass
 * Radiocarbonats Fall gelöst ist.
 */
describe('ui/Input — Autofill-Riegel für Such- und Filterfelder', () => {
  it('setzt autocomplete="off", wenn das Feld als Suchfeld deklariert ist', () => {
    render(<Input suchfeld aria-label="Suchen" value="" onChange={vi.fn()} />)
    expect(screen.getByLabelText('Suchen')).toHaveAttribute('autocomplete', 'off')
  })

  it('lässt ein Datenfeld unberührt — der Riegel gilt nur, wo er deklariert ist', () => {
    render(<Input aria-label="Zählerstand" value="" onChange={vi.fn()} />)
    expect(screen.getByLabelText('Zählerstand')).not.toHaveAttribute('autocomplete')
  })

  it('ein ausdrückliches autoComplete des Aufrufers gewinnt gegen den SoT', () => {
    // Der SoT setzt den Standard, er nimmt die Entscheidung nicht weg. Ohne
    // diese Reihenfolge (Attribut VOR `{...props}`) wäre der Aufrufer stumm
    // überstimmt — und niemand hätte es gemerkt.
    render(<Input suchfeld autoComplete="on" aria-label="Suchen" value="" onChange={vi.fn()} />)
    expect(screen.getByLabelText('Suchen')).toHaveAttribute('autocomplete', 'on')
  })
})

/**
 * Zweiter Melder (JayJayX, simon42 T89667 #481): `off` am Suchfeld hält Firefox nicht ab,
 * gespeicherte HA-Zugangsdaten einzusetzen, sobald ein Passwortfeld auf der Seite steht —
 * der Benutzername landet im Textfeld davor (erschlossen, nicht im Browser gemessen).
 * Deshalb setzt der SoT für die Kategorie Passwortfeld den Standard `new-password`.
 * Gemessen wird auch hier nur das ausgelieferte Attribut.
 */
describe('ui/Input — Passwortfelder', () => {
  it('ein Passwortfeld trägt den Standard autocomplete="new-password"', () => {
    render(<Input type="password" aria-label="PIN" value="" onChange={vi.fn()} />)
    expect(screen.getByLabelText('PIN')).toHaveAttribute('autocomplete', 'new-password')
  })

  it('ein ausdrückliches autoComplete gewinnt — der Entsperr-Dialog bleibt füllbar', () => {
    render(<Input type="password" autoComplete="current-password" aria-label="PIN" value="" onChange={vi.fn()} />)
    expect(screen.getByLabelText('PIN')).toHaveAttribute('autocomplete', 'current-password')
  })
})
