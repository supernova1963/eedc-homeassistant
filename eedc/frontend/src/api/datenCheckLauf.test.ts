/**
 * L2 (Ladezeiten Stufe 1, 2.12.2026): je Anlage ein Daten-Checker-Lauf zur Zeit; Seite, Block und Statuszeile teilen das
 * Ergebnis; «Aktualisieren» stößt genau einen neuen Lauf an, der nach dem Wunsch beginnt. Bruch hieße: zwei volle Läufe
 * parallel (Seite doppelt so langsam) oder nach «Anwenden» ein Ergebnis von vor der Änderung.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { _datenCheckLaufZuruecksetzen, aufDatenCheck, datenCheckLauf } from './datenCheckLauf'
import type { DatenCheckResponse } from './datenChecker'

const check = vi.fn()
vi.mock('./datenChecker', () => ({ datenCheckerApi: { check: (id: number, frisch?: boolean) => check(id, frisch) } }))

function offenerLauf() {
  let erfuelle!: (r: DatenCheckResponse) => void
  const p = new Promise<DatenCheckResponse>((r) => { erfuelle = r })
  return { p, erfuelle }
}
const antwort = (n: number) => ({ zusammenfassung: { error: n, warning: 0, info: 0, ok: 0 }, ergebnisse: [] }) as unknown as DatenCheckResponse

beforeEach(() => {
  check.mockReset()
  _datenCheckLaufZuruecksetzen()
})

describe('datenCheckLauf', () => {
  it('Seite, Block und Statuszeile während eines Laufs: ein Abruf, ein Ergebnis für alle', async () => {
    const a = offenerLauf()
    check.mockReturnValueOnce(a.p)
    const gehoert: number[] = []
    aufDatenCheck(7, (r) => gehoert.push(r.zusammenfassung.error))
    const seite = datenCheckLauf(7)
    const block = datenCheckLauf(7)
    const status = datenCheckLauf(7, 'mitlaufen')
    a.erfuelle(antwort(4))
    expect((await seite).zusammenfassung.error).toBe(4)
    expect(await block).toBe(await status)
    expect(check).toHaveBeenCalledTimes(1)
    expect(gehoert).toEqual([4])
  })

  it('«Aktualisieren» während eines Laufs: genau ein neuer, der nach dem laufenden beginnt', async () => {
    const a = offenerLauf()
    const b = offenerLauf()
    check.mockReturnValueOnce(a.p).mockReturnValueOnce(b.p)
    const alt = datenCheckLauf(7)
    const neu1 = datenCheckLauf(7, 'frisch')
    const neu2 = datenCheckLauf(7, 'frisch')
    await Promise.resolve()
    expect(check).toHaveBeenCalledTimes(1) // der neue wartet auf den laufenden
    a.erfuelle(antwort(1))
    expect((await alt).zusammenfassung.error).toBe(1)
    await vi.waitFor(() => expect(check).toHaveBeenCalledTimes(2))
    b.erfuelle(antwort(0))
    expect((await neu1).zusammenfassung.error).toBe(0)
    expect(await neu2).toBe(await neu1)
    expect(check).toHaveBeenCalledTimes(2)
    // Ladezeiten Stufe 2: der neue Lauf rechnet auch im Backend frisch (Kopf `x-eedc-frisch`), der laufende nahm die Ablage.
    expect(check.mock.calls).toEqual([[7, false], [7, true]])
  })

  it('nach dem Ende eines Laufs startet «mitlaufen» einen neuen; andere Anlage eigener Lauf; Abmelden wirkt', async () => {
    check.mockResolvedValueOnce(antwort(1)).mockResolvedValueOnce(antwort(2)).mockResolvedValueOnce(antwort(3))
    const gehoert: number[] = []
    const ab = aufDatenCheck(7, (r) => gehoert.push(r.zusammenfassung.error))
    await datenCheckLauf(7)
    await datenCheckLauf(8)
    ab()
    await datenCheckLauf(7)
    expect(check.mock.calls).toEqual([[7, false], [8, false], [7, false]])
    // «Aktualisieren» ohne laufenden Lauf: sofort und frisch.
    check.mockResolvedValueOnce(antwort(4))
    await datenCheckLauf(7, 'frisch')
    expect(check.mock.calls[3]).toEqual([7, true])
    expect(gehoert).toEqual([1])
  })
})
