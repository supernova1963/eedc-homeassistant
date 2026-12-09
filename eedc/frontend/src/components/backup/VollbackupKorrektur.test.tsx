/**
 * Vollbackup S6, Korrektur-Runde 1 (Nachmessung N6-5/N6-7): geschärfte Proben gegen die Fehler, die die ersten Tests nicht
 * sahen — Ergebnis (Ton, Sicherung mit Schlüssel und Namen, Nachfüllen mit Anlagenwahl und Link des Backends), «einmal» im
 * Speicher, Ablauf der Marke, 404 beim Download, Prüfabruf im HA-Rahmen, Grund des Backends beim Scheitern, Upload ohne
 * JSON-Antwort, der Backup-Block ohne Anlage.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import type { ErgebnisAntwort } from '../../api/vollbackup'

const { api, download, imHaRahmen, pruefabruf, waehle, fetchApiMock } = vi.hoisted(() => ({
  api: { bereitstellen: vi.fn(), sicherungBereitstellen: vi.fn(), ergebnis: vi.fn() },
  download: vi.fn(), imHaRahmen: vi.fn(() => false), pruefabruf: vi.fn(), waehle: vi.fn(), fetchApiMock: vi.fn(),
}))
vi.mock('../../lib/download', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../lib/download')>()),
  downloadFile: (...a: unknown[]) => download(...a),
  istImHaRahmen: () => imHaRahmen(),
  istAppleMobil: () => false,
}))
vi.mock('../../api/fetchApi', () => ({ fetchApi: (...a: unknown[]) => fetchApiMock(...a) }))
vi.mock('../../api/vollbackup', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/vollbackup')>()),
  vollbackupApi: api,
  herunterladenPruefen: (...a: unknown[]) => pruefabruf(...a),
}))
vi.mock('../../hooks', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../hooks')>()),
  useSelectedAnlage: () => ({ selectedAnlageId: undefined, selectedAnlage: undefined, setSelectedAnlageId: waehle }),
}))
vi.mock('../../hooks/useHAAvailable', () => ({ useHAAvailable: () => true, useHAVerbunden: () => true }))

import { DownloadFehler } from '../../lib/download'
import VollbackupErgebnis from './VollbackupErgebnis'
import VollbackupHerunterladen, { KNOPF_ERSTELLEN, TEXT_FEHLER } from './VollbackupHerunterladen'
import { TEXT_ABGELAUFEN } from './useVollbackupDatei'
import { merkeAuftrag, nimmAuftrag } from './ergebnisNachStart'
import { EINSTELLUNGEN_KATALOG } from '../../config/einstellungenKatalog'
import { TEXT_UPLOAD_OHNE_ANTWORT, UploadFehler } from '../../api/vollbackup'

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale.
beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 8, 22, 0), shouldAdvanceTime: true }) })
afterEach(() => { vi.useRealTimers() })

const datei = { marke: 'm1', dateiname: 'eedc_backup_Demo-Anlage_2026-12-08.zip', bytes: 270134, megabyte: 0.27, gueltig_s: 900, hinweis: 'H' }

function Ort() {
  const o = useLocation()
  return <span data-testid="ort">{o.pathname + o.search}</span>
}

const antwort = (zustand: string, text: string): ErgebnisAntwort => ({
  gestartet_am: null, auftrag_offen: false,
  ergebnis: { auftrag: 'a-1', zustand, text, sicherheits_backup: { name: '3-20261208-213620.zip', bytes: 270168 },
    nachfuellen: [{ anlage_id: 3, von: '2026-11-29', bis: '2026-12-07', knopf: 'Lücken aus HA-LTS nachfüllen', text: 'Haus: …',
      link: '/einstellungen/daten?block=energieprofil&karte=werkbank&operation=vollbackfill&von=2026-11-29&bis=2026-12-07' }] },
  sicherungen: [{ name: '3-20261208-213620.zip', bytes: 270168, megabyte: 0.27, text: '08.12.2026 21:36 · Anlage «Haus»' }],
})

describe('VollbackupErgebnis', () => {
  beforeEach(() => { Object.values(api).forEach((f) => f.mockReset()); download.mockReset(); waehle.mockReset() })

  it('«gescheitert» steht als Fehler, «übernommen» als Erfolg', () => {
    const { unmount } = render(<MemoryRouter><VollbackupErgebnis antwort={antwort('gescheitert', 'Das Zurückspielen ist gescheitert …')} /></MemoryRouter>)
    expect(screen.getByText('Das Zurückspielen ist gescheitert …').closest('.bg-red-50')).not.toBeNull()
    unmount()
    render(<MemoryRouter><VollbackupErgebnis antwort={antwort('uebernommen', 'Das Vollbackup ist zurückgespielt.')} /></MemoryRouter>)
    expect(screen.getByText('Das Vollbackup ist zurückgespielt.').closest('.bg-green-50')).not.toBeNull()
  })

  it('Nachfüllen: wählt die Anlage des Backends und springt auf den Link des Backends', () => {
    render(<MemoryRouter><VollbackupErgebnis antwort={antwort('uebernommen', 'x')} /><Ort /></MemoryRouter>)
    fireEvent.click(screen.getByText('Lücken aus HA-LTS nachfüllen'))
    expect(waehle).toHaveBeenCalledWith(3)
    expect(screen.getByTestId('ort').textContent).toBe(antwort('x', 'x').ergebnis!.nachfuellen![0].link)
  })

  it('Sicherung: stellt genau diese bereit und lädt sie unter dem Schlüssel «sicherung»', async () => {
    api.sicherungBereitstellen.mockResolvedValue({ ...datei, marke: 's1', dateiname: 'eedc_sicherung_3-20261208-213620.zip' })
    download.mockResolvedValue(undefined)
    render(<MemoryRouter><VollbackupErgebnis antwort={antwort('uebernommen', 'x')} /></MemoryRouter>)
    fireEvent.click(screen.getByText('Herunterladen'))
    await screen.findByTestId('download-fertig')
    expect(api.sicherungBereitstellen).toHaveBeenCalledWith('3-20261208-213620.zip')
    expect(download).toHaveBeenCalledWith('./api/vollbackup/herunterladen?anlage=sicherung&marke=s1', 'eedc_sicherung_3-20261208-213620.zip')
  })
})

describe('Ergebnis nach dem Neustart — «einmal» im Produkt', () => {
  it('der gemerkte Auftrag kommt einmal zurück, danach nicht mehr', () => {
    merkeAuftrag('a-7')
    expect(nimmAuftrag()).toBe('a-7')
    expect(nimmAuftrag()).toBeNull()
  })
})

describe('Herunterladen: Ablauf, 404, HA-Rahmen, Grund des Backends', () => {
  beforeEach(() => { api.bereitstellen.mockReset(); download.mockReset(); pruefabruf.mockReset(); imHaRahmen.mockReturnValue(false) })

  it('nach `gueltig_s` ist die Datei abgelaufen', async () => {
    api.bereitstellen.mockResolvedValue({ ...datei, gueltig_s: 2 })
    render(<VollbackupHerunterladen anlageId={1} />)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    await screen.findByText('Herunterladen')
    expect(screen.queryByText(TEXT_ABGELAUFEN)).toBeNull()
    await vi.advanceTimersByTimeAsync(2100)
    expect(await screen.findByText(TEXT_ABGELAUFEN)).toBeTruthy()
  })

  it('404 beim Download heißt «abgelaufen», kein Fehler', async () => {
    api.bereitstellen.mockResolvedValue(datei)
    download.mockRejectedValue(new DownloadFehler('weg', 404))
    render(<VollbackupHerunterladen anlageId={1} />)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    fireEvent.click(await screen.findByText('Herunterladen'))
    expect(await screen.findByText(TEXT_ABGELAUFEN)).toBeTruthy()
    expect(screen.queryByText('Die Datei konnte nicht heruntergeladen werden.')).toBeNull()
  })

  it('im HA-Rahmen erst der Prüfabruf — nicht mehr bereit ⇒ «abgelaufen», keine Navigation', async () => {
    imHaRahmen.mockReturnValue(true)
    pruefabruf.mockResolvedValue(null)
    api.bereitstellen.mockResolvedValue(datei)
    render(<VollbackupHerunterladen anlageId={1} />)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    fireEvent.click(await screen.findByText('Herunterladen'))
    expect(await screen.findByText(TEXT_ABGELAUFEN, {}, { timeout: 800 })).toBeTruthy()
    expect(pruefabruf).toHaveBeenCalledWith(1, 'm1')
    expect(download).not.toHaveBeenCalled()
  })

  it('scheitert das Erstellen, steht der Grund des Backends dabei', async () => {
    api.bereitstellen.mockRejectedValue(new Error('SicherungFehlgeschlagen: tages_energie_profil: Teilfehler'))
    render(<VollbackupHerunterladen anlageId={1} />)
    fireEvent.click(screen.getByText(KNOPF_ERSTELLEN))
    expect(await screen.findByText(`${TEXT_FEHLER} SicherungFehlgeschlagen: tages_energie_profil: Teilfehler`)).toBeTruthy()
  })
})

describe('Hochladen ohne JSON-Antwort', () => {
  it('eigener Satz statt Rohtext', async () => {
    const { vollbackupApi: echt } = await vi.importActual<typeof import('../../api/vollbackup')>('../../api/vollbackup')
    fetchApiMock.mockResolvedValue(new Response('<html>413</html>', { status: 413, headers: { 'content-type': 'text/html' } }))
    const fehler = await echt.pruefen(new File(['PK'], 'x.zip')).catch((e) => e)
    expect(fehler).toBeInstanceOf(UploadFehler)
    expect(fehler.message).toContain(TEXT_UPLOAD_OHNE_ANTWORT)
    expect(fehler.message).toContain('413')
  })

  it('das Formularfeld heißt «datei» (Route `UploadFile datei`); eine Fehlerantwort mit JSON nennt den Text des Backends', async () => {
    const { vollbackupApi: echt } = await vi.importActual<typeof import('../../api/vollbackup')>('../../api/vollbackup')
    fetchApiMock.mockResolvedValue(new Response(JSON.stringify({ status: 'bereit', kennung: 'k9' }), { status: 200, headers: { 'content-type': 'application/json' } }))
    expect(await echt.pruefen(new File(['PK'], 'x.zip'))).toEqual({ status: 'bereit', kennung: 'k9' })
    const form = fetchApiMock.mock.calls.at(-1)![1].body as FormData
    expect(form.get('datei')).toBeInstanceOf(File)
    fetchApiMock.mockResolvedValue(new Response(JSON.stringify({ detail: 'Einstellungen sind gesperrt.' }), { status: 423, headers: { 'content-type': 'application/json' } }))
    const fehler = await echt.pruefen(new File(['PK'], 'x.zip')).catch((e) => e)
    expect(fehler.message).toBe('Einstellungen sind gesperrt.')
    expect(fehler.status).toBe(423)
  })
})

describe('Backup-Block im Katalog ohne Anlage', () => {
  it('«Aus Vollbackup wiederherstellen» steht da, «Vollbackup herunterladen» nicht', async () => {
    api.ergebnis.mockResolvedValue({ gestartet_am: null, auftrag_offen: false, ergebnis: null, sicherungen: [] })
    const eintrag = EINSTELLUNGEN_KATALOG.find((e) => e.id === 'backup')!
    render(<MemoryRouter>{eintrag.inhalt(false, undefined as never)}</MemoryRouter>)
    expect(screen.getByText('Aus Vollbackup wiederherstellen')).toBeTruthy()
    expect(screen.queryByText('Vollbackup herunterladen')).toBeNull()
    await waitFor(() => expect(api.ergebnis).toHaveBeenCalled())
  })
})
