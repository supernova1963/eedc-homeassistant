import { describe, it, expect, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { BlockShell } from './BlockShell'
import type { Block } from './types'

// IA-V4 E3 Slice 1: das aus dem Skelett promovierte universelle Block-Modell.
// Geprüft werden die strukturkritischen Invarianten: Einklappen, Fokus/Vollbild,
// ↑↓-Reihenfolge und die localStorage-Persistenz pro Sicht.

function bloecke(): Block[] {
  return [
    { id: 'a', title: 'Block A', defaultOpen: true, render: () => <p>Inhalt A</p> },
    { id: 'b', title: 'Block B', defaultOpen: true, render: () => <p>Inhalt B</p> },
    { id: 'c', title: 'Block C', defaultOpen: true, render: () => <p>Inhalt C</p> },
  ]
}

const KEY = 'test-sicht'

describe('BlockShell', () => {
  beforeEach(() => localStorage.clear())

  it('rendert alle Blöcke und ihren Inhalt (offen)', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Block A')).toBeInTheDocument()
    expect(screen.getByText('Inhalt A')).toBeInTheDocument()
    expect(screen.getByText('Inhalt C')).toBeInTheDocument()
  })

  it('klappt einen Block ein (Inhalt verschwindet)', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt A')).toBeInTheDocument()
    fireEvent.click(screen.getAllByLabelText('einklappen')[0])
    // Erstes Toggle betrifft Block A (erster „einklappen"-Button).
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    // Andere Blöcke bleiben offen.
    expect(screen.getByText('Inhalt B')).toBeInTheDocument()
  })

  it('Reset-Button erscheint bei Abweichung und stellt den Default wieder her', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.queryByText('zurücksetzen')).not.toBeInTheDocument() // Default → kein Button
    fireEvent.click(screen.getAllByLabelText('einklappen')[0])         // A einklappen → weicht ab
    expect(screen.getByText('zurücksetzen')).toBeInTheDocument()
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    fireEvent.click(screen.getByText('zurücksetzen'))
    expect(screen.getByText('Inhalt A')).toBeInTheDocument()          // wieder offen
    expect(screen.queryByText('zurücksetzen')).not.toBeInTheDocument() // wieder Default
  })

  it('zeigt im Fokus nur den gewählten Block + Zurück', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    const fokusButtons = screen.getAllByLabelText('Fokus / Vollbild')
    fireEvent.click(fokusButtons[1]) // Block B
    expect(screen.getByText('Inhalt B')).toBeInTheDocument()
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    expect(screen.getByText('Zurück')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Zurück'))
    expect(screen.getByText('Inhalt A')).toBeInTheDocument()
  })

  it('«Weg 2» (Gernot 12.12.2026): Umschalter «Diagramm | Tabelle» im Kopf, derselbe Zustand im Fokus, gemerkt wie das Klappen', () => {
    const mitUmschalter = (): Block[] => [
      { id: 'a', title: 'Block A', defaultOpen: true, render: () => <p>Inhalt A</p> },
      { id: 'u', title: 'Block U', defaultOpen: true, umschalter: true, render: (_f, ansicht) => <p>{`Ansicht ${ansicht}`}</p> },
    ]
    const { unmount } = render(<BlockShell bloecke={mitUmschalter()} persistKey={KEY} />)
    // Standard: Diagramm; Gegenprobe: ein Block ohne `umschalter` trägt keinen Umschalter.
    const kopf = screen.getByRole('group', { name: 'Darstellung Block U' })
    expect(screen.queryByRole('group', { name: 'Darstellung Block A' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Diagramm', pressed: true })).toBeInTheDocument()
    expect(screen.getByText('Ansicht chart')).toBeInTheDocument()
    expect(localStorage.getItem('eedc-bloecke:' + KEY)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Tabelle' }))
    expect(screen.getByText('Ansicht tabelle')).toBeInTheDocument()
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:' + KEY)!).tabelle).toEqual(['u'])
    expect(kopf).toBeInTheDocument()
    // Im Fokus derselbe Zustand, der Inhalt zeichnet die Tabelle selbst (kein `renderTabelle`); Wechsel dort gilt im Block.
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[1])
    expect(screen.getByRole('button', { name: 'Tabelle', pressed: true })).toBeInTheDocument()
    expect(screen.getByText('Ansicht tabelle')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Diagramm' }))
    expect(screen.getByText('Ansicht chart')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Zurück'))
    expect(screen.getByRole('button', { name: 'Diagramm', pressed: true })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Tabelle' }))
    unmount()
    // Gemerkt über einen Neuaufbau der Sicht; «zurücksetzen» stellt das Diagramm wieder her.
    render(<BlockShell bloecke={mitUmschalter()} persistKey={KEY} />)
    expect(screen.getByText('Ansicht tabelle')).toBeInTheDocument()
    fireEvent.click(screen.getByText('zurücksetzen'))
    expect(screen.getByText('Ansicht chart')).toBeInTheDocument()
    // Zugeklappt: kein Umschalter im Kopf (er schaltete nichts um).
    fireEvent.click(screen.getAllByLabelText('einklappen')[1])
    expect(screen.queryByRole('group', { name: 'Darstellung Block U' })).toBeNull()
  })

  it('verschiebt einen Block per ↑↓ (nur wenn sortierbar)', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    const titelVorher = screen.getAllByText(/^Block [ABC]$/).map((e) => e.textContent)
    expect(titelVorher).toEqual(['Block A', 'Block B', 'Block C'])
    // Block B nach oben.
    const hoch = screen.getAllByLabelText('nach oben')
    fireEvent.click(hoch[1])
    const titelNachher = screen.getAllByText(/^Block [ABC]$/).map((e) => e.textContent)
    expect(titelNachher).toEqual(['Block B', 'Block A', 'Block C'])
  })

  it('ohne sortierbar gibt es keine ↑↓-Buttons', () => {
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.queryByLabelText('nach oben')).not.toBeInTheDocument()
  })

  // ── Lücken-Tag-Härtung (detLAN-Vollbild-Bug 2026-06-30) ──

  it('Vollbild übersteht das Verschwinden des fokussierten Blocks (kein Rücksprung)', () => {
    const { rerender } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[1]) // Block B in Vollbild
    expect(screen.getByText('Inhalt B')).toBeInTheDocument()
    // Navigation auf Lücken-Tag: nur Block A bleibt übrig.
    rerender(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} />)
    // Vollbild bleibt OFFEN (kein Standard-Rücksprung): „Zurück" + keine-Daten-Hinweis,
    // und der Standard-Block A wird NICHT als Liste gezeigt.
    expect(screen.getByText('Zurück')).toBeInTheDocument()
    expect(screen.getByText(/keine Daten vor/)).toBeInTheDocument()
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    // Zurück auf einen Daten-Tag: Block B rendert wieder im Vollbild.
    rerender(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt B')).toBeInTheDocument()
  })

  it('behält die Reihenfolge, wenn Blöcke kurz verschwinden und zurückkommen', () => {
    const { rerender } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    fireEvent.click(screen.getAllByLabelText('nach oben')[2]) // C über B → [a, c, b]
    rerender(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} sortierbar />) // Lücken-Tag: nur A
    rerender(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)       // zurück: voll
    const titel = screen.getAllByText(/^Block [ABC]$/).map((e) => e.textContent)
    expect(titel).toEqual(['Block A', 'Block C', 'Block B'])
  })

  it('R13-1 (Rainer #101): verschiebt den SICHTBAREN Nachbarn, wenn `order` absente IDs enthält', () => {
    const vier = (): Block[] => [
      { id: 'a', title: 'Block A', defaultOpen: true, render: () => <p>A</p> },
      { id: 'b', title: 'Block B', defaultOpen: true, render: () => <p>B</p> },
      { id: 'c', title: 'Block C', defaultOpen: true, render: () => <p>C</p> },
      { id: 'd', title: 'Block D', defaultOpen: true, render: () => <p>D</p> }, // „E-Mobilität": nur an manchen Tagen
    ]
    const { rerender } = render(<BlockShell bloecke={vier()} persistKey={KEY} sortierbar />)
    // C fällt weg (Komponente an diesem Tag ohne Daten) → order behält [a,b,c,d],
    // sichtbar bleibt [a,b,d]. Damit order.length(4) > ordered.length(3) = der Bug-Fall.
    rerender(<BlockShell bloecke={[vier()[0], vier()[1], vier()[3]]} persistKey={KEY} sortierbar />)
    expect(screen.getAllByText(/^Block [ABD]$/).map((e) => e.textContent)).toEqual(['Block A', 'Block B', 'Block D'])
    // D (sichtbarer Index 2) nach oben → muss mit dem sichtbaren Nachbarn B tauschen,
    // NICHT das absente C anfassen. Vor dem Fix wechselten stattdessen b/c unsichtbar.
    fireEvent.click(screen.getAllByLabelText('nach oben')[2])
    expect(screen.getAllByText(/^Block [ABD]$/).map((e) => e.textContent)).toEqual(['Block A', 'Block D', 'Block B'])
    // Persistierte Order: C bleibt an seiner Stelle, nur B↔D getauscht.
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:' + KEY)!).order).toEqual(['a', 'd', 'c', 'b'])
  })

  it('Persistenz bleibt heil über einen Remount auf einem Lücken-Tag', () => {
    const { unmount } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    fireEvent.click(screen.getAllByLabelText('nach oben')[2]) // C über B → order [a, c, b]
    unmount()
    // Remount auf reduziertem Stand (nur Block A) — darf die gespeicherte
    // Reihenfolge [a,c,b] NICHT auf [a] schrumpfen (das war der Bug).
    const r2 = render(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} sortierbar />)
    r2.unmount()
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    const titel = screen.getAllByText(/^Block [ABC]$/).map((e) => e.textContent)
    expect(titel).toEqual(['Block A', 'Block C', 'Block B'])
    expect(JSON.parse(localStorage.getItem('eedc-bloecke:' + KEY)!).order).toEqual(['a', 'c', 'b'])
  })

  it('persistiert Klappzustand + Reihenfolge pro Sicht in localStorage', () => {
    const { unmount } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    // Block A einklappen + Block C nach oben.
    fireEvent.click(screen.getAllByLabelText('einklappen')[0])
    fireEvent.click(screen.getAllByLabelText('nach oben')[2]) // C über B

    const gespeichert = JSON.parse(localStorage.getItem('eedc-bloecke:' + KEY)!)
    expect(gespeichert.zu).toContain('a')
    expect(gespeichert.order).toEqual(['a', 'c', 'b'])

    // Neu mounten: Zustand wird aus localStorage rekonstruiert.
    unmount()
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} sortierbar />)
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument() // A bleibt zu
    const titel = screen.getAllByText(/^Block [ABC]$/).map((e) => e.textContent)
    expect(titel).toEqual(['Block A', 'Block C', 'Block B'])
  })
})

// ── Spät erscheinende Blöcke (Entscheid Gernot 3.12.2026) ─────────────────────
// Ein Block, der erst mit einem späteren Abruf in die Liste kommt (`co2`/`zaehlerstaende` in Cockpit → Jahr), folgt seiner
// Voreinstellung und steht an seiner Stelle der Block-Liste, solange in der Sicht nichts gespeichert ist; gespeichert wird
// nur, was der Anwender stellt. Vorher hing das Bild davon ab, ob die Antwort vor oder nach dem ersten Render kam.

describe('BlockShell — spät erscheinende Blöcke', () => {
  const blk = (id: string, offen = true): Block => ({ id, title: `Block ${id}`, defaultOpen: offen, render: () => <p>Inhalt {id}</p> })
  const titel = () => screen.getAllByText(/^Block /).map((e) => e.textContent)
  const gespeichert = () => localStorage.getItem('eedc-bloecke:' + KEY)
  beforeEach(() => localStorage.clear())

  it('ohne gespeicherten Zustand: eingeklappt und an seiner Stelle der Liste — nichts gespeichert, auch beim nächsten Öffnen', () => {
    // Zwei Besuche, die Antworten der beiden späten Blöcke kommen in umgekehrter Reihenfolge — das Bild ist dasselbe.
    for (const zuerst of ['x', 'y']) {
      const { rerender, unmount } = render(<BlockShell bloecke={[blk('a'), blk('c')]} persistKey={KEY} sortierbar />)
      rerender(<BlockShell bloecke={[blk('a'), blk(zuerst, false), blk('c')]} persistKey={KEY} sortierbar />)
      rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('y', false), blk('c')]} persistKey={KEY} sortierbar />)
      expect(titel()).toEqual(['Block a', 'Block x', 'Block y', 'Block c'])
      expect(screen.queryByText('Inhalt x')).not.toBeInTheDocument()
      expect(screen.queryByText('Inhalt y')).not.toBeInTheDocument()
      expect(screen.getByText('Inhalt a')).toBeInTheDocument()
      expect(gespeichert()).toBeNull()
      unmount()
    }
    // Lücken-Tag: der Block fällt weg und kommt wieder — diese Instanz kennt ihn, der Anwender klappt ihn auf, er bleibt auf.
    const { rerender } = render(<BlockShell bloecke={[blk('a'), blk('x', false), blk('c')]} persistKey={KEY} />)
    fireEvent.click(screen.getAllByLabelText('aufklappen')[0])
    rerender(<BlockShell bloecke={[blk('a'), blk('c')]} persistKey={KEY} />)
    rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('c')]} persistKey={KEY} />)
    expect(screen.getByText('Inhalt x')).toBeInTheDocument()
    // Gespeichert ist nur der Klapp-Zustand, den der Anwender gestellt hat — keine Reihenfolge.
    expect(JSON.parse(gespeichert()!)).toEqual({ zu: [] })
  })

  it('Anwender-Klick vor dem Eintreffen bleibt; der späte Block folgt trotzdem seiner Voreinstellung', () => {
    const { rerender } = render(<BlockShell bloecke={[blk('a'), blk('b')]} persistKey={KEY} />)
    fireEvent.click(screen.getAllByLabelText('einklappen')[0]) // A zu — vor dem zweiten Abruf
    rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('b')]} persistKey={KEY} />)
    expect(screen.queryByText('Inhalt a')).not.toBeInTheDocument()
    expect(screen.queryByText('Inhalt x')).not.toBeInTheDocument()
    expect(screen.getByText('Inhalt b')).toBeInTheDocument()
    expect(titel()).toEqual(['Block a', 'Block x', 'Block b'])
    expect(new Set(JSON.parse(gespeichert()!).zu)).toEqual(new Set(['a', 'x']))
  })

  it('mit gespeichertem Zustand wie gespeichert (Reihenfolge: hinten); «zurücksetzen» löscht ihn, danach gilt die Regel', () => {
    localStorage.setItem('eedc-bloecke:' + KEY, JSON.stringify({ order: ['a', 'c'], zu: [] }))
    const { rerender } = render(<BlockShell bloecke={[blk('a'), blk('c')]} persistKey={KEY} />)
    rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('c')]} persistKey={KEY} />)
    expect(screen.getByText('Inhalt x')).toBeInTheDocument()
    expect(titel()).toEqual(['Block a', 'Block c', 'Block x'])
    expect(JSON.parse(gespeichert()!)).toEqual({ order: ['a', 'c', 'x'], zu: [] })
    fireEvent.click(screen.getByText('zurücksetzen'))
    expect(gespeichert()).toBeNull()
    expect(screen.queryByText('Inhalt x')).not.toBeInTheDocument()
    expect(titel()).toEqual(['Block a', 'Block x', 'Block c'])
    rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('y', false), blk('c')]} persistKey={KEY} />)
    expect(screen.queryByText('Inhalt y')).not.toBeInTheDocument()
    expect(titel()).toEqual(['Block a', 'Block x', 'Block y', 'Block c'])
    expect(gespeichert()).toBeNull()
  })

  it('Deep-Link (`oeffneBeimMount`) hat Vorrang: der angesteuerte Block bleibt offen, auch wenn er spät kommt', () => {
    const { rerender } = render(<BlockShell bloecke={[blk('a')]} persistKey={KEY} oeffneBeimMount="x" />)
    rerender(<BlockShell bloecke={[blk('a'), blk('x', false), blk('y', false)]} persistKey={KEY} oeffneBeimMount="x" />)
    expect(screen.getByText('Inhalt x')).toBeInTheDocument()
    expect(screen.queryByText('Inhalt y')).not.toBeInTheDocument()
    expect(gespeichert()).toBeNull()
  })
})

// ── FD: Fokus-Deep-Link (`#/<sicht>?fokus=<block-id>`) ────────────────────────
// ⚠ Die Proben setzen `window.location.hash` — NICHT `renderMitProvidern({ route })`.
// Der füllt nur `MemoryRouter.initialEntries` und lässt `window.location` unberührt;
// der Hook liest aber den echten Hash (unter `HashRouter` steht die Query dort).

describe('BlockShell — Fokus-Deep-Link (FD-1/FD-5)', () => {
  const URSPRUNG = window.location.hash
  beforeEach(() => { localStorage.clear(); window.location.hash = '' })
  afterEach(() => { window.location.hash = URSPRUNG })

  it('?fokus=b öffnet Block B als Deep-Link-Ansicht — ohne Zurück, ohne Unterzeile', () => {
    window.location.hash = '#/x?fokus=b'
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt B')).toBeInTheDocument()
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    expect(screen.queryByText('Zurück')).not.toBeInTheDocument()
    expect(screen.queryByText('Fokus / Vollbild')).not.toBeInTheDocument()
  })

  it('ohne ?fokus= bleibt alles wie bisher (lokaler Fokus-State)', () => {
    window.location.hash = '#/x'
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt A')).toBeInTheDocument()
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[1])
    expect(screen.getByText('Zurück')).toBeInTheDocument()
    // Der Deep-Link schreibt die Adresse NICHT — ⤢ ändert den Hash nicht.
    expect(window.location.hash).toBe('#/x')
  })

  it('?fokus=gibtesnicht ⇒ Hinweis-Overlay OHNE den Schließen-Satz (FD-5 Fall 1)', () => {
    window.location.hash = '#/x?fokus=gibtesnicht'
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} fokusKopf={<p>Zeitraum-Nav</p>} />)
    expect(screen.getByText(/gibt es in dieser Sicht nicht/)).toBeInTheDocument()
    expect(screen.getByText(/nicht für diesen Zeitraum/)).toBeInTheDocument()
    // Kein Ausweg, kein Bestandssatz aus dem normalen Lücken-Tag-Zweig.
    expect(screen.queryByText('Zurück')).not.toBeInTheDocument()
    expect(screen.queryByText(/schließe die Vollansicht/)).not.toBeInTheDocument()
    // Die Sicht dahinter bleibt verdeckt — kein Leerbild, kein normaler Block-Stack.
    expect(screen.queryByText('Inhalt A')).not.toBeInTheDocument()
    // Die Zeitraum-Nav läuft mit (FD-5 Fall 2: weiterblättern bis Daten da sind).
    expect(screen.getByText('Zeitraum-Nav')).toBeInTheDocument()
  })

  it('fokusKopf als Funktion: der Kopf je fokussiertem Block — Gegenprobe: als Knoten für jeden Block gleich', () => {
    window.location.hash = '#/x'
    const kopfFuer = (id: string) => (id === 'b' ? <p>Wahl für B</p> : null)
    const { unmount } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} fokusKopf={kopfFuer} />)
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[1])
    expect(screen.getByText('Wahl für B')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Zurück'))
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[0])
    expect(screen.queryByText('Wahl für B')).toBeNull()
    unmount()
    // Deep-Link auf einen Block, den es nicht gibt: die Funktion bekommt seine ID.
    window.location.hash = '#/x?fokus=b'
    const { unmount: weg } = render(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} fokusKopf={kopfFuer} />)
    expect(screen.getByText(/gibt es in dieser Sicht nicht/)).toBeInTheDocument()
    expect(screen.getByText('Wahl für B')).toBeInTheDocument()
    weg()
    window.location.hash = '#/x'
    render(<BlockShell bloecke={bloecke()} persistKey={KEY} fokusKopf={<p>Zeitraum-Nav</p>} />)
    fireEvent.click(screen.getAllByLabelText('Fokus / Vollbild')[0])
    expect(screen.getByText('Zeitraum-Nav')).toBeInTheDocument()
  })

  it('Nachzügler: der Block kommt mit dem ZWEITEN Abruf und wird im selben Render fokussiert', () => {
    // Der reale Fall: `co2` auf Cockpit/Jahr, `bilanz` an einem Lücken-Tag. Ein
    // `useState`-Initialisierer hätte hier für immer den Hinweis stehen lassen.
    window.location.hash = '#/x?fokus=c'
    const { rerender } = render(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} />)
    expect(screen.getByText(/gibt es in dieser Sicht nicht/)).toBeInTheDocument()
    rerender(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt C')).toBeInTheDocument()
    expect(screen.queryByText(/gibt es in dieser Sicht nicht/)).not.toBeInTheDocument()
  })

  it('… und verschwindet der Block wieder, steht der Hinweis statt des Bestandssatzes', () => {
    window.location.hash = '#/x?fokus=c'
    const { rerender } = render(<BlockShell bloecke={bloecke()} persistKey={KEY} />)
    expect(screen.getByText('Inhalt C')).toBeInTheDocument()
    rerender(<BlockShell bloecke={[bloecke()[0]]} persistKey={KEY} />)
    expect(screen.getByText(/gibt es in dieser Sicht nicht/)).toBeInTheDocument()
    expect(screen.queryByText(/keine Daten vor/)).not.toBeInTheDocument()
  })

  it('?ansicht=tabelle startet in der Tabellen-Ablesung (CT-5)', () => {
    window.location.hash = '#/x?fokus=b&ansicht=tabelle'
    const mitTabelle: Block[] = [
      { id: 'b', title: 'Block B', defaultOpen: true, render: () => <p>Chart B</p>, renderTabelle: () => <p>Tabelle B</p> },
    ]
    render(<BlockShell bloecke={mitTabelle} persistKey={KEY} />)
    expect(screen.getByText('Tabelle B')).toBeInTheDocument()
    expect(screen.queryByText('Chart B')).not.toBeInTheDocument()
  })

  it('«Weg 2» im Deep-Link: `&ansicht=tabelle` startet den Block mit Umschalter in der Tabelle, ohne die Wahl zu merken', () => {
    window.location.hash = '#/x?fokus=u&ansicht=tabelle'
    const mitUmschalter: Block[] = [
      { id: 'u', title: 'Block U', defaultOpen: true, umschalter: true, render: (_f, ansicht) => <p>{`Ansicht ${ansicht}`}</p> },
    ]
    render(<BlockShell bloecke={mitUmschalter} persistKey={KEY} />)
    expect(screen.getByText('Ansicht tabelle')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Diagramm' }))
    expect(screen.getByText('Ansicht chart')).toBeInTheDocument()
    expect(localStorage.getItem('eedc-bloecke:' + KEY)).toBeNull()
  })

  it('ohne ansicht-Param startet der Deep-Link beim Chart', () => {
    window.location.hash = '#/x?fokus=b'
    const mitTabelle: Block[] = [
      { id: 'b', title: 'Block B', defaultOpen: true, render: () => <p>Chart B</p>, renderTabelle: () => <p>Tabelle B</p> },
    ]
    render(<BlockShell bloecke={mitTabelle} persistKey={KEY} />)
    expect(screen.getByText('Chart B')).toBeInTheDocument()
  })
})
