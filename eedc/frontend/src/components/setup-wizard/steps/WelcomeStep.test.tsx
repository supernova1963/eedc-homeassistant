/**
 * K4 (CV1, Lesedurchgang Vollbackup 9.12.2026): in einer Installation ohne Anlage zeigt eedc nach dem Neustart wieder den
 * Willkommens-Schritt — ist das Zurückspielen nicht gelungen, nennt er den Satz des Backends über «Aus Vollbackup
 * wiederherstellen»; ohne Ergebnis oder nach einem gelungenen Zurückspielen steht dort nichts. Der Schritt läuft ohne Router.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { ErgebnisAntwort } from '../../../api/vollbackup'

const { ergebnis, nimm } = vi.hoisted(() => ({ ergebnis: vi.fn(), nimm: vi.fn() }))
vi.mock('../../../api/vollbackup', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/vollbackup')>()),
  vollbackupApi: { ergebnis },
}))
vi.mock('../../backup/ergebnisNachStart', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../backup/ergebnisNachStart')>()),
  nimmAuftrag: () => nimm(),
}))
vi.mock('../../../hooks/useHAAvailable', () => ({ useHAAvailable: () => true, useHAVerbunden: () => true }))

import WelcomeStep from './WelcomeStep'

const ZURUECK = 'Der Neustart ist nicht zustande gekommen — eedc hat nichts ersetzt. Lade die Datei erneut hoch.'

function antwort(zustand: string | null, text = ZURUECK): ErgebnisAntwort {
  return {
    gestartet_am: '2026-12-09T08:00:00+01:00', auftrag_offen: false, sicherungen: [],
    ergebnis: zustand === null ? null : { auftrag: 'a-1', zustand, text, zeit: '2026-12-09T07:56:00+01:00' },
  }
}

describe('WelcomeStep — Ergebnis eines nicht gelungenen Zurückspielens', () => {
  // Feste Uhr (Wächter N7): die Ergebnisse tragen Datums-Literale.
  beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 9, 8, 0), shouldAdvanceTime: true }); ergebnis.mockReset(); nimm.mockReset() })
  afterEach(() => { vi.useRealTimers() })

  it('zurückgezogen: der Satz des Backends steht über «Aus Vollbackup wiederherstellen»; der gemerkte Auftrag ist verbraucht', async () => {
    ergebnis.mockResolvedValue(antwort('zurueckgezogen'))
    const { container } = render(<WelcomeStep onNext={() => undefined} />)
    const satz = await screen.findByText(new RegExp(ZURUECK))
    const knopf = screen.getByRole('button', { name: /Aus Vollbackup wiederherstellen/ })
    // Reihenfolge im Dokument: Hinweis vor dem Knopf
    expect(satz.compareDocumentPosition(knopf) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(container.textContent).toMatch(/09\.12\.2026/)
    expect(nimm).toHaveBeenCalled()
  })

  it('verfallen und gescheitert stehen ebenso da', async () => {
    ergebnis.mockResolvedValue(antwort('gescheitert', 'Das Zurückspielen ist gescheitert — eedc hat nichts ersetzt und startet mit dem bisherigen Stand.'))
    render(<WelcomeStep onNext={() => undefined} />)
    expect(await screen.findByText(/Das Zurückspielen ist gescheitert/)).toBeTruthy()
  })

  it('Gegenprobe: kein Ergebnis, ein gelungenes oder ein Fehler beim Abruf ⇒ kein Hinweis', async () => {
    const lagen: (() => Promise<ErgebnisAntwort>)[] = [
      () => Promise.resolve(antwort(null)),
      () => Promise.resolve(antwort('uebernommen', 'Das Vollbackup ist zurückgespielt.')),
      () => Promise.reject(new Error('HTTP 500')),
    ]
    for (const lage of lagen) {
      ergebnis.mockImplementationOnce(lage)
      const { unmount, container } = render(<WelcomeStep onNext={() => undefined} />)
      await vi.waitFor(() => expect(ergebnis).toHaveBeenCalled())
      await new Promise((r) => setTimeout(r, 0))
      expect(container.textContent).not.toMatch(/nicht zustande gekommen|zurückgespielt\.|HTTP 500/)
      expect(container.textContent).not.toMatch(/09\.12\.2026/)
      unmount()
      ergebnis.mockClear()
    }
  })
})
