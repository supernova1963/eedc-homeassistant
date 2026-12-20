/**
 * BefundVerweis — das Symbol «siehe Daten-Checker» neben einem Wert: Zeichen, Farbe je Schwere, die eine Zeile Text,
 * der Sprung zum Befund und die Bedienung mit Maus und Finger.
 *
 * jsdom kennt kein `PointerEvent`; die Zeigerart steht als Eigenschaft an einem `pointerover`/`pointerdown` (wie
 * `FormelTooltip.test.tsx`).
 */
import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom'
import BefundVerweis, { VERWEIS_FARBE } from './BefundVerweis'
import { BEFUND_SCHWERE_TEXT_CLASS } from '../../lib/colors'
import { befundPfad } from '../../lib/zielPfad'
import { SEVERITY_CONFIG } from '../../config/datenCheckerKategorien'
import type { BefundVerweis as BefundVerweisDaten } from '../../api/energie_profil'

const ZEILE = 'Der Zähler hat an diesem Tag keine Werte geliefert — siehe Daten-Checker.'
const VERWEIS: BefundVerweisDaten = { code: 'zaehler_ohne_tageswerte', schwere: 'info', zeile: ZEILE }

function Ort() {
  const l = useLocation()
  return <p data-testid="ort">{l.pathname}{l.search}</p>
}

function zeichne(verweis: BefundVerweisDaten | BefundVerweisDaten[] = VERWEIS) {
  const el = Array.isArray(verweis) ? <BefundVerweis verweise={verweis} /> : <BefundVerweis verweis={verweis} />
  return render(
    <MemoryRouter initialEntries={['/cockpit/tag']}>
      <Routes>
        <Route path="*" element={<>{el}<Ort /></>} />
      </Routes>
    </MemoryRouter>,
  )
}

function zeiger(el: HTMLElement, typ: 'pointerover' | 'pointerdown', art: 'touch' | 'mouse') {
  const ev = new MouseEvent(typ, { bubbles: true })
  Object.defineProperty(ev, 'pointerType', { value: art })
  fireEvent(el, ev)
}

const symbol = () => screen.getByRole('link')
const ort = () => screen.getByTestId('ort').textContent

describe('BefundVerweis', () => {
  it('zeigt das Zeichen der Status-Leiste, nennt die Zeile im aria-label und springt zum Befund', () => {
    zeichne()
    const link = symbol()
    expect(link.getAttribute('aria-label')).toBe(`Daten-Checker: ${ZEILE}`)
    expect(link.getAttribute('href')).toBe(befundPfad('zaehler_ohne_tageswerte'))
    expect(link.getAttribute('href')).toBe('/einstellungen/daten?block=datenchecker&befund=zaehler_ohne_tageswerte')
    expect(link.querySelector('svg')?.getAttribute('class')).toContain('lucide-list-checks')
    // Kein `title`: der app-weite Touch-Ersatz zeigte die Zeile sonst ein zweites Mal.
    expect(link.closest('[title]')).toBeNull()
    expect(screen.queryByText(ZEILE)).toBeNull()
  })

  // Dieselbe Zuordnung wie der Daten-Checker in der Status-Fußzeile (`SEVERITY_CONFIG`), «Warnung» amber (Gernot 19.12.2026).
  it.each([
    ['error', 'text-red-500'],
    ['warning', 'text-amber-500'],
    ['info', 'text-blue-500'],
    ['ok', 'text-green-500'],
  ] as const)('Farbe nach der Schwere des Befunds wie der Daten-Checker: %s', (schwere, klasse) => {
    expect(BEFUND_SCHWERE_TEXT_CLASS[schwere]).toBe(klasse)
    expect(SEVERITY_CONFIG[schwere].colorClass).toBe(klasse)
    zeichne({ ...VERWEIS, schwere })
    expect(VERWEIS_FARBE[schwere]).toBe(klasse)
    expect(symbol().querySelector('svg')?.getAttribute('class')).toContain(klasse)
  })

  it('Maus: Überfahren zeigt die eine Zeile, ein Klick springt zum Befund', () => {
    zeichne()
    const ausloeser = symbol().parentElement as HTMLElement
    zeiger(ausloeser, 'pointerover', 'mouse')
    fireEvent.mouseEnter(ausloeser)
    expect(screen.getByText(ZEILE)).toBeTruthy()
    zeiger(symbol(), 'pointerdown', 'mouse')
    fireEvent.click(symbol())
    expect(ort()).toBe(befundPfad('zaehler_ohne_tageswerte'))
  })

  it('Finger: das erste Antippen zeigt die Zeile und springt nicht, das zweite springt', () => {
    zeichne()
    const ausloeser = symbol().parentElement as HTMLElement
    zeiger(ausloeser, 'pointerover', 'touch')
    fireEvent.mouseEnter(ausloeser)
    zeiger(symbol(), 'pointerdown', 'touch')
    fireEvent.click(symbol())
    expect(screen.getByText(ZEILE)).toBeTruthy()
    expect(ort()).toBe('/cockpit/tag')
    zeiger(symbol(), 'pointerdown', 'touch')
    fireEvent.click(symbol())
    expect(ort()).toBe(befundPfad('zaehler_ohne_tageswerte'))
  })

  it('Finger: ein Tipp daneben schließt die Zeile, danach zeigt das nächste Antippen sie wieder zuerst', () => {
    zeichne()
    zeiger(symbol(), 'pointerdown', 'touch')
    fireEvent.click(symbol())
    expect(screen.getByText(ZEILE)).toBeTruthy()
    fireEvent.click(document.body)
    expect(screen.queryByText(ZEILE)).toBeNull()
    zeiger(symbol(), 'pointerdown', 'touch')
    fireEvent.click(symbol())
    expect(screen.getByText(ZEILE)).toBeTruthy()
    expect(ort()).toBe('/cockpit/tag')
  })

  it('mehrere Befunde: ein Zeichen in der Farbe des schwersten, die Anzahl daneben, je Befund eine Zeile, ein Sprung', () => {
    const liste: BefundVerweisDaten[] = [
      { code: 'md_feld_nicht_erfasst', schwere: 'error', zeile: 'Nicht erfasst: Netzbezug (Sep)' },
      { code: 'zaehler_ohne_monatswert', schwere: 'info', zeile: 'Ohne Monatswert: PV-Erzeugung (Okt)' },
    ]
    zeichne(liste)
    const link = symbol()
    expect(screen.getAllByRole('link')).toHaveLength(1)
    expect(link.querySelector('svg')?.getAttribute('class')).toContain('text-red-500')
    expect(link.textContent).toBe('2')
    expect(link.getAttribute('aria-label')).toBe('Daten-Checker: Nicht erfasst: Netzbezug (Sep) · Ohne Monatswert: PV-Erzeugung (Okt)')
    const ausloeser = link.parentElement as HTMLElement
    zeiger(ausloeser, 'pointerover', 'mouse')
    fireEvent.mouseEnter(ausloeser)
    expect(screen.getByText('Nicht erfasst: Netzbezug (Sep)')).toBeTruthy()
    expect(screen.getByText('Ohne Monatswert: PV-Erzeugung (Okt)')).toBeTruthy()
    zeiger(link, 'pointerdown', 'mouse')
    fireEvent.click(link)
    expect(ort()).toBe(befundPfad('md_feld_nicht_erfasst'))
  })

  it('ein Befund in der Liste: keine Anzahl', () => {
    zeichne([VERWEIS])
    expect(symbol().textContent).toBe('')
  })

  it('eine leere Liste zeigt nichts', () => {
    zeichne([])
    expect(screen.queryByRole('link')).toBeNull()
  })
})
