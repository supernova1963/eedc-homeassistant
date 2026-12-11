/**
 * Tooltip-Regel für jeden `SimpleTooltip` (kurz und `ausfuehrlich`) und `FormelTooltip`: Hover öffnet nur mit einer
 * echten Maus, Antippen öffnet und schließt (gemessen 11.12.2026, Chromium mit Touch: ein Antippen schickt
 * `pointerover`/`pointerenter` mit `pointerType` «touch», danach `mouseenter` und `click` — vorher öffnete `mouseenter`
 * und `click` schloss sofort wieder).
 *
 * jsdom kennt kein `PointerEvent`; die Zeigerart steht deshalb als Eigenschaft an einem `pointerover` (daraus bildet React
 * `onPointerEnter`).
 */
import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import FormelTooltip, { SimpleTooltip } from './FormelTooltip'

function zeiger(el: HTMLElement, art: 'touch' | 'pen' | 'mouse') {
  const ev = new MouseEvent('pointerover', { bubbles: true })
  Object.defineProperty(ev, 'pointerType', { value: art })
  fireEvent(el, ev)
}

const FAELLE = [
  ['SimpleTooltip', () => render(<SimpleTooltip text="Erklärung"><span>Auslöser</span></SimpleTooltip>), 'Erklärung'],
  ['SimpleTooltip ausfuehrlich', () => render(<SimpleTooltip ausfuehrlich text="Erklärung"><span>Auslöser</span></SimpleTooltip>), 'Erklärung'],
  ['FormelTooltip', () => render(<FormelTooltip formel="A × B"><span>Auslöser</span></FormelTooltip>), 'A × B'],
] as const

describe.each(FAELLE)('%s', (_name, zeichne, inhalt) => {
  const ausloeser = () => screen.getByText('Auslöser').parentElement as HTMLElement
  const offen = () => screen.queryByText(inhalt) !== null

  it('Antippen (Finger, Stift): die Folge pointerenter → mouseenter → click öffnet; ein zweites Antippen schließt', () => {
    for (const art of ['touch', 'pen'] as const) {
      const { unmount } = zeichne()
      zeiger(ausloeser(), art)
      fireEvent.mouseEnter(ausloeser())
      expect(offen()).toBe(false)              // mouseenter eines Fingers öffnet nicht …
      fireEvent.click(ausloeser())
      expect(offen()).toBe(true)               // … der Klick des Antippens öffnet
      fireEvent.mouseLeave(ausloeser())
      expect(offen()).toBe(true)               // mouseleave eines Fingers schließt nicht
      zeiger(ausloeser(), art)
      fireEvent.click(ausloeser())
      expect(offen()).toBe(false)              // zweites Antippen schließt
      unmount()
    }
  })

  it('Antippen daneben schließt', () => {
    zeichne()
    zeiger(ausloeser(), 'touch')
    fireEvent.mouseEnter(ausloeser())
    fireEvent.click(ausloeser())
    expect(offen()).toBe(true)
    fireEvent.click(document.body)
    expect(offen()).toBe(false)
  })

  it('Maus wie bisher: Hover öffnet, Verlassen schließt, Klick schaltet um', () => {
    zeichne()
    zeiger(ausloeser(), 'mouse')
    fireEvent.mouseEnter(ausloeser())
    expect(offen()).toBe(true)
    fireEvent.mouseLeave(ausloeser())
    expect(offen()).toBe(false)
    zeiger(ausloeser(), 'mouse')
    fireEvent.mouseEnter(ausloeser())
    fireEvent.click(ausloeser())
    expect(offen()).toBe(false)                // Klick nach Hover schließt (wie bisher)
    fireEvent.click(ausloeser())
    expect(offen()).toBe(true)
    // Ein Gerät mit Finger und Maus: nach einem Antippen öffnet die Maus wieder per Hover.
    fireEvent.click(document.body)
    zeiger(ausloeser(), 'touch')
    fireEvent.click(ausloeser())
    fireEvent.click(document.body)
    zeiger(ausloeser(), 'mouse')
    fireEvent.mouseEnter(ausloeser())
    expect(offen()).toBe(true)
  })
})
