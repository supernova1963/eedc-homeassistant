/**
 * Vollbackup S6 — «Aus Vollbackup wiederherstellen»: Ablehnung beim Prüfen mit den Sätzen des Backends; Vorschau des Ganzen mit
 * Abschnitten und Bestätigungs-Haken («Zurückspielen» erst frei, wenn jeder gesetzt ist); bei abgelehntem Ganzen bleiben die
 * Teile (Frage 2); Teil Monatswerte mit vorbelegter Auswahl der abweichenden Monate; Bestätigen ⇒ Auftrag gemerkt, Warten auf
 * den Neustart über die Startzeit; Willkommens-Schritt nur das Ganze; Dateifilter nur am Computer (Frage 8); Backup-Seite ohne
 * Anlage mit «Aus Vollbackup wiederherstellen» (Frage 3) und das Ergebnis nach dem Neustart einmal (Frage 9).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import type { VorschauGanzes, TeilVorschau, ErgebnisAntwort } from '../../api/vollbackup'

const { api, istAddon, warten, merke, speicher, imHaRahmen } = vi.hoisted(() => ({
  api: {
    pruefen: vi.fn(), vorschau: vi.fn(), bestaetigen: vi.fn(), ergebnis: vi.fn(), teilVorschau: vi.fn(),
    teilZurueckholen: vi.fn(), zuordnungen: vi.fn(), bereitstellen: vi.fn(), sicherungBereitstellen: vi.fn(),
  },
  istAddon: vi.fn(() => true), warten: vi.fn(), merke: vi.fn(), speicher: { gemerkt: null as string | null },
  imHaRahmen: vi.fn(() => false),
}))
vi.mock('../../api/vollbackup', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/vollbackup')>()),
  vollbackupApi: api,
}))
vi.mock('../../hooks/useHAAvailable', () => ({ useHAAvailable: () => istAddon(), useHAVerbunden: () => true }))
vi.mock('../../hooks/useNeustartWarten', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../hooks/useNeustartWarten')>()),
  useNeustartWarten: () => ({ wartet: false, hinweis: null, warten }),
}))
vi.mock('./ergebnisNachStart', () => ({
  merkeAuftrag: (a: string) => merke(a), zurBackupSeite: vi.fn(),
  nimmAuftrag: () => { const a = speicher.gemerkt; speicher.gemerkt = null; return a },
}))
vi.mock('../../hooks', () => ({ useSelectedAnlage: () => ({ selectedAnlageId: 1, setSelectedAnlageId: vi.fn() }) }))
vi.mock('../../lib/download', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../lib/download')>()),
  istImHaRahmen: () => imHaRahmen(),
}))

import WiederherstellenDialog, { TEXT_STANDALONE, dateiFilter, ganzesBereit, teilBereit } from './WiederherstellenDialog'
import { HAKEN_BESTAETIGEN } from './VorschauGanzesAnsicht'
import { BackupVerwaltung, SCHNELL_ADDON, SCHNELL_STANDALONE } from '../../pages/BackupTeile'

const NUMMERN = '17 Einträge des Vollbackups tragen Nummern, die in dieser Installation schon vergeben sind; …'
const NACHFRAGE = 'Das Vollbackup ist 9 Tage alt. Für 2 Felder liefert die Quelle diese Zeit nicht nach …'

function vorschau(teil: Partial<VorschauGanzes> = {}): VorschauGanzes {
  return {
    kennung: 'k1', moeglich: true, ablehnungen: [], bestaetigungen: [], hinweise: [],
    backup: { umfang: 'anlage', eedc_version: '4.3.6', installation: 'standalone',
      alter_text: 'Das Vollbackup ist 9 Tage alt (erstellt am 29.11.2026 um 18:36).', anlagen: [{ id: 1, name: 'Demo-Anlage' }] },
    lage: { code: 'ersetzen_bei_weiteren', text: 'Die Anlage «Demo-Anlage» wird durch den Stand des Vollbackups ersetzt; …', anlage_id: 1 },
    sicherheits_backup_text: 'Vorher sichert eedc den heutigen Stand der Anlage (die letzten drei Sicherungen bleiben).',
    teile_moeglich: true,
    ein_teil_moeglich: true,
    ha_abgleich: [], seit_dem_backup: { felder: [] }, monate_ohne_monatszeile: [{ text: 'Demo-Anlage, November 2026: …' }],
    ersetzen: { geraete_nur_im_ziel: [{ text: 'Das Gerät «Bosch» gibt es nur in dieser Installation …' }],
      felder_andere_zuordnung: [{ text: 'Daikin · Heizwärme: im Vollbackup «a», heute «b» …' }], monate: [], tage: { text: null },
      sonst: { text: 'Alles, was seit dem Vollbackup …' } },
    zugang: [{ text: 'Passwort des MQTT-Brokers: bleibt …' }], einstellungen_installation: [], zwilling: { text: null },
    ...teil,
  }
}

// Feste Uhr (Wächter N7): die Fixtures tragen Datums-Literale.
beforeEach(() => { vi.useFakeTimers({ now: new Date(2026, 11, 8, 21, 40), shouldAdvanceTime: true }) })
afterEach(() => { vi.useRealTimers() })

const datei = () => new File(['PK'], 'eedc_backup_Demo-Anlage_2026-11-29.zip', { type: 'application/zip' })

function oeffnen(props: { nurGanzes?: boolean } = {}) {
  render(<MemoryRouter><WiederherstellenDialog isOpen onClose={() => undefined} datei={datei()} {...props} /></MemoryRouter>)
}

describe('WiederherstellenDialog', () => {
  beforeEach(() => { Object.values(api).forEach((f) => f.mockReset()); warten.mockReset(); merke.mockReset(); istAddon.mockReturnValue(true) })

  it('Ablehnung beim Prüfen: die Sätze des Backends und «Andere Datei wählen»', async () => {
    api.pruefen.mockResolvedValue({ status: 'abgelehnt', gruende: [{ code: 'kein_zip', text: 'Die Datei ist kein vollständiges eedc-Vollbackup …' }] })
    oeffnen()
    await screen.findByText('Die Datei ist kein vollständiges eedc-Vollbackup …')
    fireEvent.click(screen.getByText('Andere Datei wählen'))
    expect(screen.getByText('Vollbackup-Datei hierher ziehen oder klicken')).toBeTruthy()
  })

  it('Vorschau: Abschnitte, Haken sperrt «Zurückspielen», Bestätigen merkt den Auftrag und wartet auf die Startzeit', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau({ bestaetigungen: [{ code: 'nachfrage_pflicht', text: NACHFRAGE }] }))
    api.bestaetigen.mockResolvedValue({ status: 'neustart', auftrag: 'a-1', bestaetigt: '2026-12-08T21:36:20+01:00', text: 'eedc startet neu …' })
    oeffnen()
    await screen.findByText('Was dabei verloren geht')
    for (const t of ['Andere Zuordnung im Vollbackup', 'Seit dem Vollbackup', 'Zugangsdaten und Einstellungen', 'Gesichert mit eedc 4.3.6 (Standalone)',
      'Vorher sichert eedc den heutigen Stand der Anlage (die letzten drei Sicherungen bleiben).']) expect(screen.getByText(t)).toBeTruthy()
    const knopf = screen.getByText('Zurückspielen').closest('button') as HTMLButtonElement
    expect(knopf.disabled).toBe(true)
    fireEvent.click(screen.getByLabelText(HAKEN_BESTAETIGEN))
    expect(knopf.disabled).toBe(false)
    expect(screen.queryByText(TEXT_STANDALONE)).toBeNull()                    // Add-on: kein Satz zu den 15 Minuten
    fireEvent.click(knopf)
    await waitFor(() => expect(api.bestaetigen).toHaveBeenCalledWith('k1', ['nachfrage_pflicht']))
    expect(merke).toHaveBeenCalledWith('a-1')
    expect(warten).toHaveBeenCalledTimes(1)
    const bereit = warten.mock.calls[0][1].bereit as () => Promise<boolean>
    api.ergebnis.mockResolvedValueOnce({ gestartet_am: '2026-12-08T21:36:00+01:00' }).mockResolvedValueOnce({ gestartet_am: '2026-12-08T21:36:40+01:00' })
    expect(await bereit()).toBe(false)                                       // der alte Prozess antwortet noch
    expect(await bereit()).toBe(true)
  })

  it('Ganzes abgelehnt (belegte Nummern): die Teile bleiben, vorgewählt; Monatswerte mit vorbelegter Auswahl', async () => {
    istAddon.mockReturnValue(false)
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau({ moeglich: false, ablehnungen: [{ code: 'nummern_belegt', text: NUMMERN }] }))
    const tv: TeilVorschau = {
      teil: 'monatswerte', moeglich: true, ablehnungen: [], backup: { stand_text: 'Stand des Vollbackups: 29.11.2026 18:36.' },
      text: 'Zurückgeholt werden 2 Monate; …', monate: [
        { monat: '2026-05', zustand: 'anders', felder: [{ text: 'Netzbezug: heute leer, im Vollbackup 16,82 kWh' }], text: 'Mai 2026: …' },
        { monat: '2026-06', zustand: 'anders', felder: [], text: 'Juni 2026: …' },
        { monat: '2026-04', zustand: 'gleich', felder: [], text: 'April 2026: gleich wie im Vollbackup — nichts zu tun.' },
      ],
    }
    api.teilVorschau.mockResolvedValue(tv)
    api.teilZurueckholen.mockResolvedValue({ status: 'zurueckgeholt', text: '2 Monate aus dem Vollbackup zurückgeholt.' })
    oeffnen()
    await screen.findByText(NUMMERN)
    expect(screen.queryByText('Zurückspielen')).toBeNull()
    await screen.findByText('Netzbezug: heute leer, im Vollbackup 16,82 kWh')
    expect(screen.getByText('1 Monat ist gleich wie im Vollbackup.')).toBeTruthy()
    fireEvent.click(screen.getByText('Mai 2026: …'))                       // einen abwählen
    fireEvent.click(screen.getByText('Monatswerte zurückholen'))
    await screen.findByText('2 Monate aus dem Vollbackup zurückgeholt.')
    expect(api.teilZurueckholen).toHaveBeenCalledWith('monatswerte', 'k1', 1, ['2026-06'])
  })

  it('Willkommens-Schritt: nur das Ganze; Standalone nennt die 15 Minuten', async () => {
    istAddon.mockReturnValue(false)
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau())
    oeffnen({ nurGanzes: true })
    await screen.findByText('Was dabei verloren geht')
    expect(screen.queryByText('Einzelne Teile zurückholen')).toBeNull()
    expect(screen.getByText(TEXT_STANDALONE)).toBeTruthy()
  })

  it('Ablehnung beim Bestätigen steht da; der Lage-Satz «wird ersetzt» nur bei möglichem Ganzen', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau())
    api.bestaetigen.mockResolvedValue({ status: 'abgelehnt', gruende: [{ code: 'laeuft_schon', text: 'Ein Zurückspielen ist schon bestätigt …' }] })
    oeffnen()
    fireEvent.click(await screen.findByText('Zurückspielen'))
    expect(await screen.findByText('Ein Zurückspielen ist schon bestätigt …')).toBeTruthy()
    expect(merke).not.toHaveBeenCalled()
  })

  it('Ganzes und Teile abgelehnt: kein «Zurückspielen», keine Teile, kein Lage-Satz — nur der Grund', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau({ moeglich: false, teile_moeglich: false, ein_teil_moeglich: false,
      ablehnungen: [{ code: 'nummern_belegt', text: NUMMERN }] }))
    oeffnen()
    await screen.findByText(NUMMERN)
    expect(screen.queryByText('Zurückspielen')).toBeNull()
    expect(screen.queryByText('Einzelne Teile zurückholen')).toBeNull()
    expect(screen.queryByText(/wird durch den Stand des Vollbackups ersetzt/)).toBeNull()
    // Vorwahl bleibt beim Ganzen (die Teile sind nicht angeboten): die Vorschau steht da, kein leerer Bereich.
    expect(screen.getByText('Das Vollbackup ist 9 Tage alt (erstellt am 29.11.2026 um 18:36).')).toBeTruthy()
    expect(api.teilVorschau).not.toHaveBeenCalled()
  })

  it('K2-M2: Ganzes abgelehnt, Monatswerte/Infothek nicht, aber «Einstellungen» geht ⇒ Teile angeboten und vorgewählt', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau({ moeglich: false, teile_moeglich: false, ein_teil_moeglich: true,
      ablehnungen: [{ code: 'nummern_belegt', text: NUMMERN }] }))
    api.teilVorschau.mockResolvedValue({ teil: 'monatswerte', moeglich: false, ablehnungen: [{ code: 'anlage_fehlt', text: 'Die Anlage … gibt es hier nicht …' }], monate: [] })
    oeffnen()
    expect(await screen.findByText('Einzelne Teile zurückholen')).toBeTruthy()
    expect(await screen.findByText('Die Anlage … gibt es hier nicht …')).toBeTruthy()    // Reiter «Monatswerte» vorgewählt
  })

  it('Upload-Fehler wird gezeigt, nicht verschluckt', async () => {
    api.pruefen.mockRejectedValue(new Error('eedc hat auf das Hochladen keine lesbare Antwort gegeben … (Antwort 413)'))
    oeffnen()
    expect(await screen.findByText(/keine lesbare Antwort gegeben … \(Antwort 413\)/)).toBeTruthy()
  })

  it('eine ältere Prüfung überschreibt die Vorschau einer neueren Datei nicht', async () => {
    let ersteFertig: (v: unknown) => void = () => undefined
    api.pruefen.mockImplementationOnce(() => new Promise((r) => { ersteFertig = r }))
      .mockResolvedValueOnce({ status: 'bereit', kennung: 'k2' })
    api.vorschau.mockImplementation(async (k: string) => vorschau({ backup: { ...vorschau().backup, alter_text: `Vorschau ${k}` } }))
    const { rerender } = render(<MemoryRouter><WiederherstellenDialog isOpen onClose={() => undefined} datei={datei()} /></MemoryRouter>)
    rerender(<MemoryRouter><WiederherstellenDialog isOpen onClose={() => undefined} datei={datei()} /></MemoryRouter>)   // neue Datei abgelegt
    await screen.findByText('Vorschau k2')
    ersteFertig({ status: 'bereit', kennung: 'k1' })
    await new Promise((r) => setTimeout(r, 50))
    expect(screen.getByText('Vorschau k2')).toBeTruthy()
    expect(screen.queryByText('Vorschau k1')).toBeNull()
  })

  it('Teil abgelehnt: Knopf gesperrt; Gründe des Ergebnisses stehen da', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau())
    api.teilVorschau.mockResolvedValueOnce({ teil: 'monatswerte', moeglich: false, ablehnungen: [{ code: 'andere_anlage', text: 'Die Anlage im Vollbackup … andere …' }], monate: [] })
      .mockResolvedValueOnce({ teil: 'infothek', moeglich: false, ablehnungen: [{ code: 'andere_anlage', text: 'Infothek: andere Anlage …' }],
        eintraege: [{ zustand: 'neu', text: '«A»: kommt hinzu.' }] })
      .mockResolvedValue({ teil: 'einstellungen', moeglich: true, ablehnungen: [], einstellungen: [{ zustand: 'aus_backup', text: 'MQTT-Export: …' }] })
    api.teilZurueckholen.mockResolvedValue({ status: 'abgelehnt', gruende: [{ code: 'laeuft_schon', text: 'Ein Zurückspielen wartet …' }] })
    api.ergebnis.mockResolvedValue({ gestartet_am: null })
    oeffnen()
    fireEvent.click(await screen.findByText('Einzelne Teile zurückholen'))
    await screen.findByText('Die Anlage im Vollbackup … andere …')
    expect((screen.getByText('Monatswerte zurückholen').closest('button') as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByText('Infothek mit Foto'))
    await screen.findByText('Infothek: andere Anlage …')                  // ohne Monatsauswahl: gesperrt allein wegen der Ablehnung
    expect((screen.getByText('Infothek zurückholen').closest('button') as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByText('Einstellungen'))
    fireEvent.click(await screen.findByText('Einstellungen zurückholen'))
    expect(await screen.findByText('Ein Zurückspielen wartet …')).toBeTruthy()
  })

  it('Teil Einstellungen: nach dem Zurückholen wartet der Dialog auf den neuen Prozess', async () => {
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau())
    api.teilVorschau.mockResolvedValue({ teil: 'einstellungen', moeglich: true, ablehnungen: [], text: 'Zurückgeholt werden 2 Einstellungen …',
      einstellungen: [{ zustand: 'aus_backup', text: 'MQTT-Broker (Empfang): kommt aus dem Vollbackup …' }] })
    api.teilZurueckholen.mockResolvedValue({ status: 'zurueckgeholt', text: '2 Einstellungen … eedc startet neu, damit sie gelten.', neustart: { erfolg: true } })
    api.ergebnis.mockResolvedValueOnce({ gestartet_am: 'S1' })
    oeffnen()
    fireEvent.click(await screen.findByText('Einzelne Teile zurückholen'))
    fireEvent.click(screen.getByText('Einstellungen'))
    fireEvent.click(await screen.findByText('Einstellungen zurückholen'))
    await waitFor(() => expect(warten).toHaveBeenCalledTimes(1))
    const bereit = warten.mock.calls[0][1].bereit as () => Promise<boolean>
    api.ergebnis.mockResolvedValueOnce({ gestartet_am: 'S1' }).mockResolvedValueOnce({ gestartet_am: 'S2' })
    expect(await bereit()).toBe(false)
    expect(await bereit()).toBe(true)
  })

  it('L2 9.12.2026: nichts zurückzuholen ⇒ in jedem Reiter Knopf gesperrt, kein Sicherungs-Satz; sonst frei mit Satz', async () => {
    const SATZ = 'Vorher sichert eedc den heutigen Stand der Anlage (die letzten drei Sicherungen bleiben).'
    const NICHTS = { monatswerte: 'Die Monatswerte dieser Anlage sind gleich wie im Vollbackup — es gibt nichts zurückzuholen.',
      infothek: 'Die Infothek und das Foto dieser Anlage sind gleich wie im Vollbackup — es gibt nichts zurückzuholen.',
      einstellungen: 'Die Einstellungen der Installation sind gleich wie im Vollbackup — es gibt nichts zurückzuholen.' }
    const KNOPF = { monatswerte: 'Monatswerte zurückholen', infothek: 'Infothek zurückholen', einstellungen: 'Einstellungen zurückholen' }
    const REITER = { monatswerte: 'Monatswerte', infothek: 'Infothek mit Foto', einstellungen: 'Einstellungen' }
    let zuTun: boolean | undefined = false
    api.pruefen.mockResolvedValue({ status: 'bereit', kennung: 'k1' })
    api.vorschau.mockResolvedValue(vorschau())
    api.zuordnungen.mockResolvedValue({ anlagen: [], text: 'Zuordnungen holt eedc nicht zurück.' })
    api.teilVorschau.mockImplementation(async (teil: keyof typeof NICHTS) => ({
      teil, moeglich: true, ablehnungen: [], zu_tun: zuTun, sicherheits_backup_text: SATZ, text: zuTun === false ? NICHTS[teil] : `Zurückgeholt wird ${teil}.`,
      ...(teil === 'monatswerte' ? { monate: [{ monat: '2026-05', zustand: zuTun === false ? 'gleich' : 'anders', felder: [], text: 'Mai 2026: …' }] } : {}),
      ...(teil === 'infothek' ? { eintraege: [{ zustand: 'gleich', text: '«Vertrag»: gleich wie im Vollbackup.' }] } : {}),
      ...(teil === 'einstellungen' ? { einstellungen: [{ zustand: 'gleich', text: 'Vorlagen des eigenen Imports: gleich wie im Vollbackup — nichts zu tun.' }] } : {}),
    }))
    oeffnen()
    fireEvent.click(await screen.findByText('Einzelne Teile zurückholen'))
    const knopf = (t: keyof typeof KNOPF) => screen.getByText(KNOPF[t]).closest('button') as HTMLButtonElement
    for (const [stand, frei] of [[false, false], [true, true], [undefined, true]] as const) {   // undefined: Gegenprobe ohne Feld
      zuTun = stand
      for (const t of ['monatswerte', 'infothek', 'einstellungen'] as const) {
        fireEvent.click(screen.getByText(REITER[t]))
        await screen.findByText(stand === false ? NICHTS[t] : `Zurückgeholt wird ${t}.`)
        expect(knopf(t).disabled, `${t} ${stand}`).toBe(!frei)
        expect(!!screen.queryByText(SATZ), `${t} ${stand}`).toBe(frei)
      }
      fireEvent.click(screen.getByText('Zuordnungen'))                    // neu laden im nächsten Durchgang
    }
  })

  it('L2 9.12.2026: das Warten nach dem Bestätigen endet auch am eigenen Ergebnis (Neustart abgelehnt oder zurückgezogen)', () => {
    const a = { auftrag: 'a-1', bestaetigt: '2026-12-09T07:56:00+01:00' }
    const alt = { gestartet_am: '2026-12-09T07:00:00+01:00', auftrag_offen: false }
    expect(ganzesBereit({ ...alt, auftrag_offen: true, ergebnis: null }, a)).toBe(false)                     // wartet noch
    expect(ganzesBereit({ ...alt, ergebnis: { auftrag: 'fremd', zustand: 'uebernommen', text: '…' } }, a)).toBe(false)
    expect(ganzesBereit({ ...alt, ergebnis: { auftrag: 'a-1', zustand: 'zurueckgezogen', text: '…' } }, a)).toBe(true)
    expect(ganzesBereit({ ...alt, gestartet_am: '2026-12-09T07:56:14+01:00', ergebnis: null }, a)).toBe(true)
    // Teil «Einstellungen»: genau diese Ablehnung ⇒ der Satz; eine fremde nicht; ein neuer Prozess ⇒ true.
    const abgelehnt = { kennung: 'n-1', text: 'Die zurückgeholten Einstellungen gelten erst nach einem Neustart von eedc — …' }
    expect(teilBereit({ gestartet_am: 'S1', teil_neustart_abgelehnt: abgelehnt }, 'S1', 'n-1')).toBe(abgelehnt.text)
    expect(teilBereit({ gestartet_am: 'S1', teil_neustart_abgelehnt: abgelehnt }, 'S1', 'n-2')).toBe(false)
    expect(teilBereit({ gestartet_am: 'S2', teil_neustart_abgelehnt: null }, 'S1', 'n-2')).toBe(true)
  })

  it('Dateifilter: am Computer nur .zip, in den Apps von Home Assistant ohne Filter', () => {
    imHaRahmen.mockReturnValue(false)
    expect(dateiFilter({ userAgent: 'Mozilla/5.0 (Windows NT 10.0)', maxTouchPoints: 0 })).toContain('.zip')
    imHaRahmen.mockReturnValue(true)
    expect(dateiFilter({ userAgent: 'Mozilla/5.0 (Linux; Android 14) Home Assistant/2026.12', maxTouchPoints: 5 })).toBeUndefined()
    expect(dateiFilter({ userAgent: 'Mozilla/5.0 (Windows NT 10.0)', maxTouchPoints: 0 })).toContain('.zip')
    imHaRahmen.mockReturnValue(false)
  })
})

describe('Backup-Seite', () => {
  const ergebnis: ErgebnisAntwort = {
    gestartet_am: null, auftrag_offen: false,
    ergebnis: { auftrag: 'a-1', zustand: 'uebernommen', text: 'Das Vollbackup ist zurückgespielt.', zeit: '2026-12-08T21:36:20+01:00',
      sicherheits_backup: { name: '1-20261208-213620.zip', bytes: 270168 },
      nachfuellen: [{ anlage_id: 1, von: '2026-11-29', bis: '2026-12-07', link: '/einstellungen/daten?…', knopf: 'Lücken aus HA-LTS nachfüllen', text: 'Demo-Anlage: …',
        tag: '2026-11-29', tag_link: '/einstellungen/daten?…&operation=reaggregate_day&datum=2026-11-29', tag_knopf: 'Tag neu aggregieren' }] },
    sicherungen: [{ name: '1-20261208-213620.zip', bytes: 270168, megabyte: 0.270168, text: '08.12.2026 21:36 · Anlage «Demo-Anlage»' }],
  }
  beforeEach(() => { Object.values(api).forEach((f) => f.mockReset()); api.ergebnis.mockResolvedValue(ergebnis) })

  it('ohne Anlage: Wiederherstellen und schneller Weg, kein Herunterladen; Standalone-Kasten', async () => {
    istAddon.mockReturnValue(false)
    render(<MemoryRouter><BackupVerwaltung anlageId={undefined} /></MemoryRouter>)
    expect(screen.getByText('Aus Vollbackup wiederherstellen')).toBeTruthy()
    expect(screen.queryByText('Vollbackup herunterladen')).toBeNull()
    expect(screen.getByText(SCHNELL_STANDALONE.titel)).toBeTruthy()
    expect(screen.getByText(/Stoppe eedc vorher, damit die Kopie vollständig ist\./)).toBeTruthy()      // E2 (Gernot 9.12.2026)
    await screen.findByText('Sicherungen vor dem Zurückspielen')
    // K5 (Nachmessung N6-6): gesichert wird beim Ersetzen und bevor ein Teil etwas ändert — nicht «vor jedem Zurückspielen»
    // (K4 U1 9.12.2026: nicht «vor jedem Teil» — ohne etwas zurückzuholen entsteht keine Sicherung).
    expect(screen.getByText('Bevor das Zurückspielen eine Anlage ersetzt und bevor ein Teil etwas ändert, sichert eedc den heutigen Stand; die letzten drei bleiben.')).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/JSON/)
  })

  it('K4 U3: der Kasten «Letztes Zurückspielen» trägt das Nachfüll-Angebot dauerhaft (ohne Dialog); ohne Angebot kein Knopf', async () => {
    speicher.gemerkt = null
    const { unmount } = render(<MemoryRouter><BackupVerwaltung anlageId={1} /></MemoryRouter>)
    await screen.findByText('Letztes Zurückspielen')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByText('Demo-Anlage: …')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Lücken aus HA-LTS nachfüllen' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Tag neu aggregieren' })).toBeTruthy()          // K4 Z-B1: zweiter Sprung
    unmount()
    // Gegenprobe Z-B1: ein Angebot ohne Tag-Sprung (Ergebnis vor K4) ⇒ nur «Lücken aus HA-LTS nachfüllen»
    const { tag: _t, tag_link: _l, tag_knopf: _k, ...ohneTag } = ergebnis.ergebnis!.nachfuellen![0]
    api.ergebnis.mockResolvedValue({ ...ergebnis, ergebnis: { ...ergebnis.ergebnis!, nachfuellen: [ohneTag] } })
    const zwei = render(<MemoryRouter><BackupVerwaltung anlageId={1} /></MemoryRouter>)
    await screen.findByRole('button', { name: 'Lücken aus HA-LTS nachfüllen' })
    expect(screen.queryByRole('button', { name: 'Tag neu aggregieren' })).toBeNull()
    zwei.unmount()
    // Gegenprobe: dasselbe Ergebnis ohne Angebot ⇒ Satz ja, Knopf nein
    api.ergebnis.mockResolvedValue({ ...ergebnis, ergebnis: { ...ergebnis.ergebnis!, nachfuellen: [] } })
    render(<MemoryRouter><BackupVerwaltung anlageId={1} /></MemoryRouter>)
    await screen.findByText(/Das Vollbackup ist zurückgespielt\./)
    expect(screen.queryByRole('button', { name: 'Lücken aus HA-LTS nachfüllen' })).toBeNull()
  })

  it('ein fremder gemerkter Auftrag öffnet keinen Dialog', async () => {
    speicher.gemerkt = 'fremd'
    render(<MemoryRouter><BackupVerwaltung anlageId={1} /></MemoryRouter>)
    await screen.findByText('Letztes Zurückspielen')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('nach dem Neustart: das Ergebnis einmal als Dialog, mit Sicherung und Nachfüllen; danach nicht wieder', async () => {
    istAddon.mockReturnValue(true)
    speicher.gemerkt = 'a-1'
    const { unmount } = render(<MemoryRouter><BackupVerwaltung anlageId={1} anlagenname="Demo-Anlage" /></MemoryRouter>)
    expect(screen.getByText(SCHNELL_ADDON.titel)).toBeTruthy()
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText('Das Vollbackup ist zurückgespielt.')).toBeTruthy()
    expect(within(dialog).getByText('Lücken aus HA-LTS nachfüllen')).toBeTruthy()
    expect(within(dialog).getByText('1-20261208-213620.zip')).toBeTruthy()
    unmount()
    render(<MemoryRouter><BackupVerwaltung anlageId={1} /></MemoryRouter>)
    await screen.findByText('Letztes Zurückspielen')
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
