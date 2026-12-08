/**
 * N-847 (Entscheide Gernot 8.12.2026): das Monatsabschluss-Formular weist auf Befunde der Schwere «Fehler» des
 * Daten-Checkers hin, außer denen, deren Sprungziel der Monat des Formulars ist — Quelle sind die Befunde im Context der
 * Status-Leiste (`datencheckErgebnisse`), kein eigener Lauf. Gegenproben im selben Test: nur Fehler des eigenen Monats,
 * nur Warnungen/Hinweise, noch kein Ergebnis, eine andere Anlage, kein Provider ⇒ kein Hinweis.
 */
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import DatenCheckerHinweis, { datenCheckerHinweisText, LINK_DATEN_CHECKER_OEFFNEN } from './DatenCheckerHinweis'
import { GlobalStatusContext, type GlobalStatus } from '../../v4/status/useGlobalStatus'
import type { CheckErgebnis } from '../../api/datenChecker'

function status(teil: Partial<GlobalStatus>): GlobalStatus {
  return {
    update: null, offenerMonat: null, mqtt: null, datencheck: null, datencheckErgebnisse: null,
    communityGeteilt: null, anlageId: 1, ...teil,
  }
}

function zeige(wert: GlobalStatus | null, anlageId = 1) {
  return render(
    <MemoryRouter>
      <GlobalStatusContext.Provider value={wert}>
        <DatenCheckerHinweis anlageId={anlageId} jahr={2026} monat={11} />
      </GlobalStatusContext.Provider>
    </MemoryRouter>,
  )
}

/** Ein Befund; `erfassen` = Monat seines Sprungziels («JJJJ-MM»), `undefined` = kein Monats-Ziel. */
const befund = (schwere: CheckErgebnis['schwere'], erfassen?: string): CheckErgebnis => ({
  kategorie: 'monatsdaten', schwere, meldung: 'x',
  ziel: erfassen ? { bereich: 'daten', block: 'monatsdaten', params: { erfassen } } : null,
} as CheckErgebnis)

describe('DatenCheckerHinweis (N-847)', () => {
  it('zählt die Fehler außerhalb des Formular-Monats, nennt Wortlaut und Link', () => {
    // eigener Monat (zählt nicht) + ein anderer Monat + einer ohne Monats-Ziel ⇒ n = 2; Warnung zählt nicht
    zeige(status({ datencheckErgebnisse: [befund('error', '2026-11'), befund('error', '2026-10'), befund('error'),
      befund('warning', '2026-09')] }))
    expect(screen.getByText(/Der Daten-Checker meldet außerhalb dieses Monats 2 Fehler\./)).toBeTruthy()
    expect(datenCheckerHinweisText(1)).toBe(
      'Der Daten-Checker meldet außerhalb dieses Monats 1 Fehler. Sie können die Werte betreffen, die eedc hier vorschlägt – '
      + 'kläre sie am besten zuerst im Daten-Checker. Du kannst den Monat trotzdem abschließen: Was du hier einträgst und '
      + 'speicherst, gilt.')
    const link = screen.getByRole('link', { name: LINK_DATEN_CHECKER_OEFFNEN })
    expect(link.getAttribute('href')).toBe('/einstellungen/daten?block=datenchecker')
  })

  it('eigener Monat und ein anderer ⇒ 1; Gegenproben ohne Hinweis', () => {
    const { container: einer } = zeige(status({ datencheckErgebnisse: [befund('error', '2026-11'), befund('error', '2025-03')] }))
    expect(einer.textContent).toContain('außerhalb dieses Monats 1 Fehler')
    const { container: nurEigener } = zeige(status({ datencheckErgebnisse: [befund('error', '2026-11'), befund('error', '2026-11')] }))
    expect(nurEigener.textContent).toBe('')
    const { container: nurWarnungen } = zeige(status({ datencheckErgebnisse: [befund('warning'), befund('info', '2026-10')] }))
    expect(nurWarnungen.textContent).toBe('')
    const { container: ohneErgebnis } = zeige(status({ datencheckErgebnisse: null }))
    expect(ohneErgebnis.textContent).toBe('')
    const { container: andereAnlage } = zeige(status({ datencheckErgebnisse: [befund('error')] }), 2)
    expect(andereAnlage.textContent).toBe('')
    const { container: ohneProvider } = zeige(null)
    expect(ohneProvider.textContent).toBe('')
  })
})
