/**
 * Vollbackup S6 — «Vollbackup herunterladen»: Auswahl «Diese Anlage» / «Alle Anlagen», Erstellen mit Größe und dem Hinweis des
 * Backends zu den Kennwörtern, Herunterladen (Blob-Weg außerhalb des HA-Rahmens), Rückmeldung und `onHeruntergeladen` einmal;
 * Fehler beim Erstellen. Dazu Willkommens-Schritt und Lösch-Dialog: Vollbackup statt JSON (Entscheide Gernot 8.12.2026).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

const download = vi.fn().mockResolvedValue(undefined)
vi.mock('../../lib/download', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../lib/download')>()),
  downloadFile: (...a: unknown[]) => download(...a),
  istImHaRahmen: () => false,
  istAppleMobil: () => false,
}))
const bereitstellen = vi.fn()
vi.mock('../../api/vollbackup', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/vollbackup')>()),
  vollbackupApi: {
    bereitstellen: (...a: unknown[]) => bereitstellen(...a),
    // K4 (CV1): der Willkommens-Schritt fragt das Ergebnis des letzten Zurückspielens ab — hier keines.
    ergebnis: () => Promise.resolve({ gestartet_am: null, auftrag_offen: false, ergebnis: null, sicherungen: [] }),
  },
}))
vi.mock('../../hooks/useHAAvailable', () => ({ useHAAvailable: () => true, useHAVerbunden: () => true }))
const { anlagenListe } = vi.hoisted(() => ({ anlagenListe: { werte: [{ id: 1 }] as { id: number }[] } }))
vi.mock('../../hooks', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../hooks')>()),
  useAnlagen: () => ({ anlagen: anlagenListe.werte, loading: false, error: null, refresh: async () => undefined }),
}))

import VollbackupHerunterladen, { KNOPF_ERSTELLEN, TEXT_FEHLER, TEXT_UMFANG } from './VollbackupHerunterladen'
import WelcomeStep from '../setup-wizard/steps/WelcomeStep'
import DestructiveActionDialog, { FRAGE_VOLLBACKUP, WARNSATZ, WARNSATZ_MEHRERE } from '../ui/DestructiveActionDialog'
import { buttonClasses } from '../ui/Button'

const HINWEIS = 'Die Datei enthält Kennwörter und Zugangsschlüssel deiner Anlage und deine Kundennummern. Bewahre sie geschützt auf und gib sie nicht weiter.'
const datei = { marke: 'm1', dateiname: 'eedc_backup_Demo-Anlage_2026-12-08.zip', bytes: 270134, megabyte: 0.270134, gueltig_s: 900, hinweis: HINWEIS }

describe('VollbackupHerunterladen', () => {
  beforeEach(() => { bereitstellen.mockReset(); download.mockClear() })

  it('erstellt «Diese Anlage», zeigt Größe und Hinweis, lädt herunter und meldet einmal', async () => {
    bereitstellen.mockResolvedValue(datei)
    const fertig = vi.fn()
    render(<VollbackupHerunterladen anlageId={1} anlagenname="Demo-Anlage" onHeruntergeladen={fertig} />)
    expect(screen.getByText('Diese Anlage („Demo-Anlage“)')).toBeTruthy()
    expect(screen.getByText('Alle Anlagen')).toBeTruthy()
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText(HINWEIS)
    expect(bereitstellen).toHaveBeenCalledWith(1)
    expect(screen.getByText(/Größe: 0,3 MB/)).toBeTruthy()
    expect(screen.getByText('Die Datei steht 15 Minuten zum Herunterladen bereit.')).toBeTruthy()
    fireEvent.click(screen.getByText('Herunterladen'))
    await screen.findByTestId('download-fertig')
    expect(download).toHaveBeenCalledWith('./api/vollbackup/herunterladen?anlage=1&marke=m1', datei.dateiname)
    await waitFor(() => expect(fertig).toHaveBeenCalledTimes(1))
  })

  it('«Alle Anlagen» stellt «alle» bereit; ohne Auswahl (Dialoge) nur diese Anlage', async () => {
    bereitstellen.mockResolvedValue(datei)
    const { unmount } = render(<VollbackupHerunterladen anlageId={1} anlagenname="Demo-Anlage" />)
    fireEvent.click(screen.getByText('Alle Anlagen'))
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText(HINWEIS)
    expect(bereitstellen).toHaveBeenCalledWith('alle')
    unmount()
    render(<VollbackupHerunterladen anlageId={4} nurDieseAnlage />)
    expect(screen.queryByText('Alle Anlagen')).toBeNull()
  })

  it('L2 9.12.2026: «Umfang:» vor der Auswahl, der Knopf in einer eigenen Zeile; ohne Auswahl kein «Umfang:»', () => {
    const { unmount } = render(<VollbackupHerunterladen anlageId={1} anlagenname="Demo-Anlage" />)
    const wort = screen.getByText(TEXT_UMFANG)
    const auswahl = screen.getByRole('group', { name: 'Umfang des Vollbackups' })
    expect(wort.parentElement).toBe(auswahl.parentElement)                    // Wort und Auswahl in einer Zeile
    const knopf = screen.getByText(KNOPF_ERSTELLEN).closest('button') as HTMLButtonElement
    expect(knopf.parentElement).not.toBe(auswahl.parentElement)               // Gegenprobe: der Knopf steht nicht in der Zeile der Auswahl
    expect(knopf.parentElement?.contains(auswahl)).toBe(false)
    expect(knopf.parentElement?.tagName).toBe('DIV')                          // eigener Block unter der Auswahl
    unmount()
    render(<VollbackupHerunterladen anlageId={4} nurDieseAnlage />)
    expect(screen.queryByText(TEXT_UMFANG)).toBeNull()
    expect(screen.getByText(KNOPF_ERSTELLEN)).toBeTruthy()
  })

  it('scheitert das Erstellen, steht der Satz da und der Knopf wieder', async () => {
    bereitstellen.mockRejectedValue(new Error('500'))
    render(<VollbackupHerunterladen anlageId={1} />)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText((t) => t.startsWith(TEXT_FEHLER))
    expect(screen.getByText(KNOPF_ERSTELLEN)).toBeTruthy()
  })
})

describe('Willkommens-Schritt und Lösch-Dialog (Vollbackup statt JSON)', () => {
  it('Willkommens-Schritt: «Aus Vollbackup wiederherstellen», kein JSON, Anrede «du»', () => {
    const { container } = render(<MemoryRouter><WelcomeStep onNext={() => undefined} onLoadDemo={async () => undefined} /></MemoryRouter>)
    expect(screen.getByText('Aus Vollbackup wiederherstellen')).toBeTruthy()
    expect(screen.getByText(/Hast du ein Vollbackup von eedc\?/)).toBeTruthy()
    expect(container.textContent).not.toMatch(/JSON/)
    expect(container.textContent).not.toMatch(/\b(Sie|Ihr|Ihre|Ihrer)\b/)
  })

  it('Lösch-Dialog: ein vollständiger Download gibt «Endgültig löschen» frei; «Ohne Backup fortfahren» ebenso', async () => {
    bereitstellen.mockResolvedValue(datei)
    const { unmount } = render(<MemoryRouter><DestructiveActionDialog isOpen onClose={() => undefined} onConfirm={() => undefined}
      title="Anlage löschen" itemLabel="x" warningMessage="y" anlageId={1} anlageName="Demo-Anlage" /></MemoryRouter>)
    const loeschen = () => screen.getByText('Endgültig löschen').closest('button') as HTMLButtonElement
    expect(loeschen().disabled).toBe(true)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    fireEvent.click(await screen.findByText('Herunterladen'))
    await screen.findByText('Backup heruntergeladen.')
    expect(loeschen().disabled).toBe(false)
    unmount()
    render(<MemoryRouter><DestructiveActionDialog isOpen onClose={() => undefined} onConfirm={() => undefined}
      title="Anlage löschen" itemLabel="x" warningMessage="y" anlageId={1} anlageName="Demo-Anlage" /></MemoryRouter>)
    // Gernot 22.12.2026: «Ohne Backup fortfahren» ist ein zweiter Knopf (Variante secondary), kein grauer Textlink.
    const ohne = screen.getByRole('button', { name: 'Ohne Backup fortfahren' })
    expect(ohne.className).toBe(buttonClasses({ variant: 'secondary', size: 'sm', className: 'mt-3' }))
    fireEvent.click(ohne)
    expect(loeschen().disabled).toBe(false)
  })

  it('E1: mehrere Anlagen ⇒ langer Satz und «Alle Anlagen» vorgewählt; eine Anlage ⇒ kurzer Satz, nur «Diese Anlage»', async () => {
    bereitstellen.mockReset()
    bereitstellen.mockResolvedValue(datei)
    const dialog = () => (<MemoryRouter><DestructiveActionDialog isOpen onClose={() => undefined} onConfirm={() => undefined}
      title="Anlage löschen" itemLabel="x" warningMessage="y" anlageId={1} anlageName="Demo-Anlage" /></MemoryRouter>)
    anlagenListe.werte = [{ id: 1 }, { id: 2 }]
    const { unmount } = render(dialog())
    expect(screen.getByText(WARNSATZ_MEHRERE)).toBeTruthy()
    expect(screen.queryByText(WARNSATZ)).toBeNull()
    expect(screen.getByText('Alle Anlagen')).toBeTruthy()
    const hinweisMehrere = 'Vorgewählt ist „Alle Anlagen“ (siehe oben); „Diese Anlage“ lädt nur „Demo-Anlage".'
    expect(document.body.textContent).toContain(hinweisMehrere)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText(HINWEIS)
    expect(bereitstellen).toHaveBeenLastCalledWith('alle')                       // vorgewählt: alle
    unmount()
    anlagenListe.werte = [{ id: 1 }]
    render(dialog())
    expect(screen.getByText(WARNSATZ)).toBeTruthy()
    expect(screen.queryByText(WARNSATZ_MEHRERE)).toBeNull()
    expect(screen.queryByText('Alle Anlagen')).toBeNull()
    expect(document.body.textContent).not.toContain('Vorgewählt ist')
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText(HINWEIS)
    expect(bereitstellen).toHaveBeenLastCalledWith(1)
  })

  it('Lösch-Dialog bietet das Vollbackup an und nennt den Rückweg', () => {
    render(<MemoryRouter><DestructiveActionDialog isOpen onClose={() => undefined} onConfirm={() => undefined} title="Anlage löschen"
      itemLabel="x" warningMessage="y" anlageId={1} anlageName="Demo-Anlage" /></MemoryRouter>)
    expect(screen.getByText(FRAGE_VOLLBACKUP)).toBeTruthy()
    expect(screen.getByText(WARNSATZ)).toBeTruthy()
    expect(screen.getByText(KNOPF_ERSTELLEN)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/JSON/)
  })
})
