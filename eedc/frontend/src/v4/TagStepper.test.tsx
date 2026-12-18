import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { TagStepper } from './TagStepper'
import { tagPvText, type TagRailEintrag } from './TagesRail'

// Die Datumsauswahl als Platzhalter, damit der Test ihre Grenzen (`min`/`max`) lesen kann.
const pickerProps = vi.hoisted(() => [] as { min?: string; max?: string }[])
vi.mock('../components/ui/DatumPicker', () => ({
  DatumPicker: (p: { min?: string; max?: string }) => { pickerProps.push(p); return null },
}))

// (B) detLAN-Vollbild-Bug 2026-06-30: Die Pfeile springen NUR zu Tagen mit Daten
// (= `entries`, inkl. des immer angehängten „heute"); echte Lücken werden über-
// sprungen, heute bleibt erreichbar.
const entries: TagRailEintrag[] = [
  { datum: '2026-06-20', pv_kwh: 10, heute: false },
  { datum: '2026-06-22', pv_kwh: 8, heute: false },
  { datum: '2026-06-25', pv_kwh: 0, heute: true }, // heute, ohne Ertrag
]

describe('TagStepper — ein Tag ohne Wert zeigt «—» (HP-1)', () => {
  it('`pv_kwh: null` ⇒ «—», eine 0 bleibt «0 kWh»', () => {
    render(<TagStepper entries={[{ datum: '2026-06-20', pv_kwh: null }, { datum: '2026-06-21', pv_kwh: 0 },
      { datum: '2026-06-25', pv_kwh: 0, heute: true }]} datum="2026-06-21" onSelect={vi.fn()} immerSichtbar />)
    expect(tagPvText({ datum: '2026-06-20', pv_kwh: null })).toBe('—')
    expect(tagPvText({ datum: '2026-06-21', pv_kwh: 0 })).toBe('0 kWh')
  })
})

describe('TagStepper — Pfeile überspringen Lücken (B)', () => {
  it('„voriger Tag mit Daten" springt über die Lücke (21.) auf den 20.', () => {
    const onSelect = vi.fn()
    render(<TagStepper entries={entries} datum="2026-06-22" onSelect={onSelect} />)
    fireEvent.click(screen.getByRole('button', { name: 'voriger Tag mit Daten' }))
    expect(onSelect).toHaveBeenCalledWith('2026-06-20')
  })

  it('„nächster Tag mit Daten" springt über die Lücke (23./24.) auf heute (25.)', () => {
    const onSelect = vi.fn()
    render(<TagStepper entries={entries} datum="2026-06-22" onSelect={onSelect} />)
    fireEvent.click(screen.getByRole('button', { name: 'nächster Tag mit Daten' }))
    expect(onSelect).toHaveBeenCalledWith('2026-06-25')
  })

  it('am neuesten Tag (heute) ist „nächster Tag mit Daten" deaktiviert', () => {
    render(<TagStepper entries={entries} datum="2026-06-25" onSelect={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'nächster Tag mit Daten' })).toBeDisabled()
  })
})

// #448 (ichbindaschaos, 23.11.2026): mit der vollständigen Tagesliste (`verfuegbare-tage`)
// blättern die Pfeile auch vor der 90-Tage-Liste; die Aufklapp-Liste bleibt die Schnellauswahl.
// Lücken: 12.–19.01.2025, 21.–31.01.2025 und Februar 2025 … Juni 2026 (nur 01.02.2025 dazwischen).
const alleTage = ['2025-01-10', '2025-01-11', '2025-01-20', '2025-02-01', '2026-06-20', '2026-06-22']

describe('TagStepper — alle Tage mit Tageswerten (#448)', () => {
  beforeEach(() => { pickerProps.length = 0 })

  // `null` = ohne Tagesliste (ein `undefined` griffe den Vorgabewert).
  const ziel = (name: string, datum: string, tage: string[] | null = alleTage) => {
    const onSelect = vi.fn()
    const { unmount } = render(<TagStepper entries={entries} datum={datum} onSelect={onSelect} alleTage={tage ?? undefined} />)
    const knopf = screen.getByRole('button', { name })
    const aus = (knopf as HTMLButtonElement).disabled
    fireEvent.click(knopf)
    unmount()
    return aus ? 'aus' : onSelect.mock.calls[0]?.[0]
  }

  it('gewählter Tag vor der 90-Tage-Liste: alle sechs Knöpfe mit dem richtigen Ziel', () => {
    expect(ziel('ältester Tag mit Daten', '2025-01-20')).toBe('2025-01-10')
    expect(ziel('~7 Tage zurück', '2025-01-20')).toBe('2025-01-11')       // Ziel 13.01. → letzter Tag davor mit Daten
    expect(ziel('voriger Tag mit Daten', '2025-01-20')).toBe('2025-01-11') // springt über 12.–19.01.
    expect(ziel('nächster Tag mit Daten', '2025-01-20')).toBe('2025-02-01') // springt über 21.–31.01.
    expect(ziel('~7 Tage vor', '2025-01-20')).toBe('2025-02-01')           // Ziel 27.01. → erster Tag danach mit Daten
    expect(ziel('neuester Tag', '2025-01-20')).toBe('2026-06-25')          // heute aus der Liste, wie bisher
  })

  it('eine lange Lücke wird übersprungen — vom letzten alten Tag in die 90-Tage-Liste und zurück', () => {
    expect(ziel('nächster Tag mit Daten', '2025-02-01')).toBe('2026-06-20')
    expect(ziel('~7 Tage vor', '2025-02-01')).toBe('2026-06-20')
    expect(ziel('voriger Tag mit Daten', '2026-06-20')).toBe('2025-02-01')
    expect(ziel('~7 Tage zurück', '2026-06-20')).toBe('2025-02-01')
  })

  it('am ältesten Tag sind die drei Zurück-Knöpfe aus', () => {
    expect(ziel('ältester Tag mit Daten', '2025-01-10')).toBe('aus')
    expect(ziel('~7 Tage zurück', '2025-01-10')).toBe('aus')
    expect(ziel('voriger Tag mit Daten', '2025-01-10')).toBe('aus')
  })

  it('ohne Tagesliste (lädt noch / Abruf gescheitert) verhält sich alles wie bisher', () => {
    // Ein über die Datumsauswahl gewählter alter Tag: nur die Liste ist navigierbar.
    expect(ziel('ältester Tag mit Daten', '2025-01-20', null)).toBe('2026-06-20')
    expect(ziel('~7 Tage zurück', '2025-01-20', null)).toBe('aus')
    expect(ziel('voriger Tag mit Daten', '2025-01-20', null)).toBe('aus')
    expect(ziel('nächster Tag mit Daten', '2025-01-20', null)).toBe('2026-06-20')
    expect(ziel('neuester Tag', '2025-01-20', null)).toBe('2026-06-25')
  })

  it('Aufklapp-Liste bleibt bei der Liste; die Datumsauswahl beginnt am ältesten Tag mit Tageswerten', () => {
    render(<TagStepper entries={entries} datum="2026-06-22" onSelect={vi.fn()} alleTage={alleTage} />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))
    expect(screen.getAllByRole('button', { name: /kWh|heute/ })).toHaveLength(entries.length)
    expect(pickerProps.at(-1)).toMatchObject({ min: '2025-01-10', max: '2026-06-25' })
  })

  it('ohne Tagesliste beginnt die Datumsauswahl am ältesten Listen-Tag', () => {
    render(<TagStepper entries={entries} datum="2026-06-22" onSelect={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { expanded: false }))
    expect(pickerProps.at(-1)).toMatchObject({ min: '2026-06-20', max: '2026-06-25' })
  })
})
