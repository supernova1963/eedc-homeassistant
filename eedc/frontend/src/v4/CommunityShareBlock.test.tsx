/**
 * CommunityShareBlock — Kern der Rainer-Transparenz (2026-07-04):
 * 1. Die aufklappbare Feldliste zeigt GENAU die Felder des echten Submit-Payloads
 *    (vorhandene erscheinen, nicht gesendete nicht; Beispielwert = jüngster Monat).
 * 2. Einschalten des Teilen-Schalters löst die Erst-Übertragung aus (Variante A).
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { GeteilteFelderDetail, CommunityTeilenSchalter, CommunityShareBlockInhalt } from './CommunityShareBlock'
import { communityApi, type CommunityDataPreview } from '../api/community'

const refreshMock = vi.fn()
// Veränderlich für den Löschen-Knopf (N-833 Nachtrag); Standard: nicht geteilt.
const ANLAGE_NICHT_GETEILT = { id: 1, anlagenname: 'Demo', community_auto_share: false, community_hash: null as string | null }
let aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT }
const deleteMock = vi.fn()
const updateMock = vi.fn().mockResolvedValue({})
const shareMock = vi.fn().mockResolvedValue({ success: true })

vi.mock('../hooks', () => ({
  useSelectedAnlage: () => ({
    selectedAnlage: aktuelleAnlage,
    selectedAnlageId: 1,
    refresh: refreshMock,
  }),
}))
vi.mock('../api', () => ({ anlagenApi: { update: (...a: unknown[]) => updateMock(...a) } }))
vi.mock('../api/community', () => ({
  communityApi: {
    share: (...a: unknown[]) => shareMock(...a),
    getPreview: vi.fn().mockResolvedValue(null),
    getNachsendeStatus: vi.fn().mockResolvedValue({ erledigt: true, offen: [] }),
    delete: (...a: unknown[]) => deleteMock(...a),
  },
}))

const PAYLOAD: CommunityDataPreview = {
  region: 'BY',
  kwp: 20,
  ausrichtung: 'ost-west',
  neigung_grad: 26,
  speicher_kwh: 15.4,
  installation_jahr: 2022,
  hat_waermepumpe: true,
  hat_eauto: true,
  hat_wallbox: false,
  hat_balkonkraftwerk: false,
  hat_sonstiges: false,
  wp_art: 'luft_wasser',
  wallbox_kw: null,
  bkw_wp: null,
  sonstiges_bezeichnung: null,
  monatswerte: [
    {
      jahr: 2026, monat: 5, ertrag_kwh: 2100, einspeisung_kwh: 1500, netzbezug_kwh: 120,
      autarkie_prozent: 81.5, eigenverbrauch_prozent: 28.6,
      speicher_ladung_kwh: 300, speicher_entladung_kwh: 280,
      wp_stromverbrauch_kwh: 90, eauto_km: 512,
    },
    {
      // Juni: kein eauto_km → Beispielwert dafür muss aus Mai kommen
      jahr: 2026, monat: 6, ertrag_kwh: 2400, einspeisung_kwh: 1800, netzbezug_kwh: 90,
      autarkie_prozent: 84.2, eigenverbrauch_prozent: 25.1,
      speicher_ladung_kwh: 310, speicher_entladung_kwh: 290,
      wp_stromverbrauch_kwh: 60,
    },
  ],
}

describe('GeteilteFelderDetail', () => {
  it('listet genau die im Payload vorhandenen Felder mit jüngstem Beispielwert', () => {
    render(<GeteilteFelderDetail v={PAYLOAD} />)

    // Anlagendaten: Pflichtfelder + nur gesendete Komponenten-Angaben
    expect(screen.getByText('Installationsjahr')).toBeInTheDocument()
    expect(screen.getByText('Wärmepumpen-Art')).toBeInTheDocument()
    expect(screen.getByText('Luft/Wasser')).toBeInTheDocument()
    expect(screen.queryByText('Wallbox-Ladeleistung')).toBeNull()

    // Monats-Kennzahlen: vorhandene erscheinen (inkl. der „unbequemen")
    expect(screen.getByText('Netzbezug')).toBeInTheDocument()
    expect(screen.getByText('E-Auto gefahrene Kilometer')).toBeInTheDocument()
    // Referenz-Monat steht EINMAL in der Überschrift, nicht hinter jedem Wert
    // (R15-8: letzter abgeschlossener Monat — Fixture-Juni liegt in der Vergangenheit)
    expect(screen.getByText(/Beispielwerte aus Juni 2026 \(letzter abgeschlossener Monat\)/)).toBeInTheDocument()
    expect(screen.getByText('2.400,0 kWh')).toBeInTheDocument()
    // % mit Leerzeichen (Regel 0a)
    expect(screen.getByText('84,2 %')).toBeInTheDocument()
    // Nur ABWEICHENDE Werte tragen ihre Monatsangabe: eauto_km fehlt im Juni → Mai
    expect(screen.getByText('512,0 km (Mai 2026)')).toBeInTheDocument()

    // Nicht gesendete Felder erscheinen NICHT
    expect(screen.queryByText('Wallbox-Ladung')).toBeNull()
    expect(screen.queryByText('BKW-Erzeugung')).toBeNull()

    // Feld-Zähler in der Summary: 7 Anlagendaten + 9 Monats-Kennzahlen
    expect(screen.getByText(/16 Felder/)).toBeInTheDocument()
  })

  it('die übrigen gesendeten Felder (SOLL, CO₂, Eigenverbrauch, Kühlung, Arbeitszahl) stehen nur, wenn die Sendung sie trägt', () => {
    const MIT = ['SOLL im Jahr (PVGIS)', 'Kühlung', 'SOLL (PVGIS)', 'Eigenverbrauch', 'CO₂ eingespart', 'Wärmepumpe Strom Kühlen',
      'Wärmepumpe Strom-Abzug für die Arbeitszahl (Kühlen · Lüften · Entfeuchten)', 'Wärmepumpe Arbeitszahl belastbar']
    // Gegenprobe: ohne die Felder in der Sendung keine Zeile.
    const { unmount } = render(<GeteilteFelderDetail v={PAYLOAD} />)
    for (const label of MIT) expect(screen.queryByText(label)).toBeNull()
    unmount()

    const juni = PAYLOAD.monatswerte[1]
    render(<GeteilteFelderDetail v={{
      ...PAYLOAD, kuehlung_art: 'passiv', soll_jahr_kwh: 11984.1,
      monatswerte: [PAYLOAD.monatswerte[0], {
        ...juni, soll_ertrag_kwh: 1650, eigenverbrauch_kwh: 600, co2_vermieden_kg: 228.4,
        wp_jaz_belastbar: false, wp_strom_kuehlen_kwh: 0, wp_strom_funktionsfremd_abzug_kwh: 0,
      }],
    }} />)
    for (const label of MIT) expect(screen.getByText(label)).toBeInTheDocument()
    expect(screen.getByText('11.984 kWh')).toBeInTheDocument()
    expect(screen.getByText('Passiv (nur Umwälzpumpen, „natural cooling")')).toBeInTheDocument()
    expect(screen.getByText('228,4 kg')).toBeInTheDocument()
    // ja/nein statt Zahl; eine gesendete 0 ist ein Wert und steht da.
    expect(screen.getByText('nein')).toBeInTheDocument()
    expect(screen.getAllByText('0,0 kWh')).toHaveLength(2)
    // 7 + 2 Anlagendaten, 9 + 6 Monats-Kennzahlen
    expect(screen.getByText(/24 Felder/)).toBeInTheDocument()
  })

  it('E-20: das Feldpaar «Ladung je 100 km» steht als zwei Zeilen, auch als 0 und 0 («kein Wert»)', () => {
    const LABELS = ['E-Auto Ladung für „Ladung je 100 km“', 'E-Auto Kilometer für „Ladung je 100 km“']
    // Gegenprobe: ohne das Paar in der Sendung keine Zeile.
    const { unmount } = render(<GeteilteFelderDetail v={PAYLOAD} />)
    for (const label of LABELS) expect(screen.queryByText(label)).toBeNull()
    unmount()

    const [mai, juni] = PAYLOAD.monatswerte
    const { unmount: weg } = render(<GeteilteFelderDetail v={{
      ...PAYLOAD,
      monatswerte: [mai, { ...juni, eauto_verbrauch_basis_kwh: 120, eauto_verbrauch_basis_km: 336 }],
    }} />)
    for (const label of LABELS) expect(screen.getByText(label)).toBeInTheDocument()
    expect(screen.getByText('120,0 kWh')).toBeInTheDocument()
    expect(screen.getByText('336,0 km')).toBeInTheDocument()
    expect(screen.getByText(/18 Felder/)).toBeInTheDocument()
    weg()

    // 0/0 ist ein gesendeter Wert und steht da.
    render(<GeteilteFelderDetail v={{
      ...PAYLOAD,
      monatswerte: [mai, { ...juni, eauto_verbrauch_basis_kwh: 0, eauto_verbrauch_basis_km: 0 }],
    }} />)
    for (const label of LABELS) expect(screen.getByText(label)).toBeInTheDocument()
    expect(screen.getByText('0,0 kWh')).toBeInTheDocument()
    expect(screen.getByText('0,0 km')).toBeInTheDocument()
  })

  it('C-8: die Leistung für «Ertrag je kWp» steht, wenn die Sendung sie trägt', () => {
    const LABEL = 'Leistung für „Ertrag je kWp“'
    // Gegenprobe: ohne das Feld in der Sendung keine Zeile.
    const { unmount } = render(<GeteilteFelderDetail v={PAYLOAD} />)
    expect(screen.queryByText(LABEL)).toBeNull()
    unmount()

    const [mai, juni] = PAYLOAD.monatswerte
    render(<GeteilteFelderDetail v={{ ...PAYLOAD, monatswerte: [mai, { ...juni, spez_ertrag_nenner_kwp: 10.8 }] }} />)
    expect(screen.getByText(LABEL)).toBeInTheDocument()
    expect(screen.getByText('10,8 kWp')).toBeInTheDocument()
  })

  it('R15-8: der laufende Monat ist NICHT der Beispiel-Monat', () => {
    const heute = new Date()
    const lauf = { jahr: heute.getFullYear(), monat: heute.getMonth() + 1 }
    const vor = lauf.monat === 1
      ? { jahr: lauf.jahr - 1, monat: 12 }
      : { jahr: lauf.jahr, monat: lauf.monat - 1 }
    render(<GeteilteFelderDetail v={{
      ...PAYLOAD,
      monatswerte: [
        { jahr: vor.jahr, monat: vor.monat, ertrag_kwh: 100, einspeisung_kwh: 80, netzbezug_kwh: 10, autarkie_prozent: 90, eigenverbrauch_prozent: 20 },
        { jahr: lauf.jahr, monat: lauf.monat, ertrag_kwh: 50, einspeisung_kwh: 40, netzbezug_kwh: 5, autarkie_prozent: 91, eigenverbrauch_prozent: 21 },
      ],
    }} />)
    // Überschrift referenziert den Vormonat (abgeschlossen), nicht den laufenden
    expect(screen.getByText(new RegExp(`Beispielwerte aus \\S+ ${vor.jahr} \\(letzter abgeschlossener Monat\\)`))).toBeInTheDocument()
    // Beispielwert kommt aus dem abgeschlossenen Monat …
    expect(screen.getByText('100,0 kWh')).toBeInTheDocument()
    // … der laufende Wert erscheint nicht als Beispiel
    expect(screen.queryByText('50,0 kWh')).toBeNull()
  })
})

describe('CommunityTeilenSchalter', () => {
  beforeEach(() => { updateMock.mockClear(); shareMock.mockClear(); refreshMock.mockClear() })

  it('Einschalten speichert auto_share UND stößt die Erst-Übertragung an', async () => {
    render(<CommunityTeilenSchalter />)
    fireEvent.click(screen.getByRole('switch'))
    await waitFor(() => expect(refreshMock).toHaveBeenCalled())
    expect(updateMock).toHaveBeenCalledWith(1, { community_auto_share: true })
    expect(shareMock).toHaveBeenCalledWith(1)
  })

  it('bleibt eingeschaltet, auch wenn die Erst-Übertragung fehlschlägt', async () => {
    shareMock.mockRejectedValueOnce(new Error('Server offline'))
    render(<CommunityTeilenSchalter />)
    fireEvent.click(screen.getByRole('switch'))
    await waitFor(() => expect(refreshMock).toHaveBeenCalled())
    expect(updateMock).toHaveBeenCalledWith(1, { community_auto_share: true })
  })
})

// ─── N-833 (3.12.2026): Kennung, Version, Herkunft, Installationsjahr, Demo-Anlage ───
describe('Vorschau «Was wird geteilt» (N-833)', () => {
  it('zeigt Version und Herkunft, nennt die Kennung, ohne Installationsdatum keine Jahres-Zeile', () => {
    render(<GeteilteFelderDetail v={{ ...PAYLOAD, installation_jahr: null, eedc_version: '4.3.5', herkunft: 'addon' }} />)
    expect(screen.queryByText('Installationsjahr')).toBeNull()
    expect(screen.getByText('eedc-Version')).toBeInTheDocument()
    expect(screen.getByText('4.3.5')).toBeInTheDocument()
    expect(screen.getByText('Home-Assistant-Add-on')).toBeInTheDocument()
    expect(screen.getByText(/zufällige Kennung/)).toBeInTheDocument()
    // 8 Anlagendaten (7 bisher − Jahr + Version + Herkunft) + 9 Monats-Kennzahlen
    expect(screen.getByText(/17 Felder/)).toBeInTheDocument()
  })

  it('Demo-Anlage: der Satz ersetzt den Übertragungsstatus, kein «Jetzt übertragen»', async () => {
    const grund = 'Die Demo-Anlage wird nicht geteilt: ihre Beispielwerte würden den Community-Vergleich mit echten Anlagen verfälschen.'
    vi.mocked(communityApi.getPreview).mockResolvedValueOnce({
      vorschau: { ...PAYLOAD, installation_jahr: null }, anzahl_monate: 2, community_url: 'x',
      bereits_geteilt: false, nicht_teilbar_grund: grund,
    })
    render(<CommunityShareBlockInhalt />)
    expect(await screen.findByText(grund)).toBeInTheDocument()
    expect(screen.queryByText('Jetzt übertragen')).toBeNull()
    expect(screen.queryByText(/würden geteilt/)).toBeNull()
    expect(screen.queryByText(/Teilen ist ausgeschaltet/)).toBeNull()
  })

  it('«Jetzt übertragen» scheitert: der Grund aus der Antwort steht sichtbar da; der nächste Versuch räumt ihn ab', async () => {
    aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT, community_auto_share: true }
    vi.mocked(communityApi.getPreview).mockResolvedValue({
      vorschau: PAYLOAD, anzahl_monate: 2, community_url: 'x', bereits_geteilt: false, nicht_teilbar_grund: null,
    })
    shareMock.mockClear()
    shareMock.mockRejectedValueOnce(new Error('Community-Server antwortet nicht. Bitte später erneut versuchen.'))
    try {
      render(<CommunityShareBlockInhalt />)
      fireEvent.click(await screen.findByText('Jetzt übertragen'))
      expect(await screen.findByText('Übertragung fehlgeschlagen')).toBeInTheDocument()
      expect(screen.getByText('Community-Server antwortet nicht. Bitte später erneut versuchen.')).toBeInTheDocument()
      // Gegenprobe: gelingt der nächste Versuch, verschwindet die Meldung.
      fireEvent.click(screen.getByText('Jetzt übertragen'))
      await waitFor(() => expect(screen.queryByText('Übertragung fehlgeschlagen')).toBeNull())
      expect(shareMock).toHaveBeenCalledTimes(2)
    } finally {
      aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT }
      vi.mocked(communityApi.getPreview).mockResolvedValue(null as never) // Standard der Datei (vi.mock oben)
    }
  })

  it('Gegenprobe echte Anlage: Status wie bisher, kein Demo-Satz', async () => {
    vi.mocked(communityApi.getPreview).mockResolvedValueOnce({
      vorschau: PAYLOAD, anzahl_monate: 2, community_url: 'x', bereits_geteilt: false, nicht_teilbar_grund: null,
    })
    render(<CommunityShareBlockInhalt />)
    expect(await screen.findByText(/2 Monatswerte würden geteilt/)).toBeInTheDocument()
    expect(screen.queryByText(/Demo-Anlage/)).toBeNull()
    // Gernot 11.12.2026: der Absatz über die öffentlichen Auswertungen steht am Schalter, als eigener Absatz.
    const absatz = screen.getByText(/Die Auswertungen sind öffentlich: auf energy\.raunet\.eu und als offene Daten/)
    expect(absatz.textContent).toMatch(/einzige ihres Bundeslands oder ihrer\s+Größenklasse, ist die dort gezeigte Zahl ihr Wert — ohne Namen, Adresse und Kennung\./)
    expect(absatz.textContent).toMatch(/bereits heruntergeladene\s+Dateien bleiben\.$/)
    expect(absatz.textContent).not.toMatch(/Kennzahlen deiner Anlage/) // eigener Absatz, nicht an den Einleitungssatz gehängt
  })
})

// ─── N-833 Nachtrag (3.12.2026): «Geteilte Daten löschen» ───────────────────────────
describe('Geteilte Daten löschen (N-833 Nachtrag)', () => {
  beforeEach(() => { deleteMock.mockReset(); refreshMock.mockReset(); aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT } })

  it('kein Knopf ohne bestätigte Kennung', async () => {
    render(<CommunityShareBlockInhalt />)
    await waitFor(() => expect(communityApi.getPreview).toHaveBeenCalled())
    expect(screen.queryByText('Geteilte Daten löschen')).toBeNull()
  })

  it('Rückfrage nennt Server, Auto-Teilen und eedc; Löschen ruft die Route, danach «nicht geteilt»', async () => {
    aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT, community_auto_share: true, community_hash: 'b'.repeat(64) }
    deleteMock.mockResolvedValue({ success: true, message: 'Daten erfolgreich gelöscht.', anzahl_geloeschte_monate: 3 })
    refreshMock.mockImplementation(() => { aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT } })
    const { rerender } = render(<CommunityShareBlockInhalt />)

    fireEvent.click(screen.getByText('Geteilte Daten löschen'))
    expect(screen.getByText(/Daten dieser Anlage auf dem Community-Server.*automatische Teilen wird ausgeschaltet.*Daten in eedc bleiben/)).toBeInTheDocument()
    expect(deleteMock).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))
    await waitFor(() => expect(refreshMock).toHaveBeenCalled())
    expect(deleteMock).toHaveBeenCalledWith(1)

    rerender(<CommunityShareBlockInhalt />)
    expect(screen.queryByRole('button', { name: 'Geteilte Daten löschen' })).toBeNull()
    expect(screen.getByText('Daten erfolgreich gelöscht.')).toBeInTheDocument()
  })

  it('Fehler des Servers steht im Dialog, der Zustand bleibt «geteilt»', async () => {
    aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT, community_hash: 'b'.repeat(64) }
    deleteMock.mockRejectedValue(new Error('Community-Server antwortet nicht. Bitte später erneut versuchen.'))
    render(<CommunityShareBlockInhalt />)
    fireEvent.click(screen.getByText('Geteilte Daten löschen'))
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))
    expect(await screen.findByText('Community-Server antwortet nicht. Bitte später erneut versuchen.')).toBeInTheDocument()
    expect(refreshMock).not.toHaveBeenCalled()
  })
})

// ─── Fachregel C-6 (16.12.2026): Text am Schalter und Hinweis nach dem Update ───
describe('Senden nach dem Update (C-6)', () => {
  it('Schalter nennt das Update; geteilte Anlage ohne Auto-Teilen sieht den Hinweis bis «Jetzt übertragen»', async () => {
    aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT, community_hash: 'b'.repeat(64) }
    vi.mocked(communityApi.getPreview).mockResolvedValue({
      vorschau: PAYLOAD, anzahl_monate: 2, community_url: 'x', bereits_geteilt: true, nicht_teilbar_grund: null,
    })
    vi.mocked(communityApi.getNachsendeStatus).mockResolvedValue({ erledigt: true, offen: [{ anlage_id: 1, anlagenname: 'Demo' }] })
    shareMock.mockClear()
    shareMock.mockResolvedValueOnce({ success: true, hinweise: [] })
    try {
      render(<CommunityShareBlockInhalt />)
      expect(screen.getByText(/danach automatisch mit jedem Monatsabschluss und einmal nach jedem Update\./)).toBeInTheDocument()
      const hinweis = await screen.findByText(/eedc wurde aktualisiert\. Übertrage deine Daten einmal neu, damit die Community mit\s+dem Stand dieser Version rechnet\./)
      expect(hinweis).toBeInTheDocument()
      expect(screen.queryByText(/Seit deinem letzten Teilen/)).toBeNull()
      // Gegenprobe: nach dem Knopf verschwindet der Hinweis.
      fireEvent.click(screen.getByText('Jetzt übertragen'))
      await waitFor(() => expect(screen.queryByText(/eedc wurde aktualisiert/)).toBeNull())
      expect(shareMock).toHaveBeenCalledWith(1)
    } finally {
      aktuelleAnlage = { ...ANLAGE_NICHT_GETEILT }
      vi.mocked(communityApi.getPreview).mockResolvedValue(null as never)
      vi.mocked(communityApi.getNachsendeStatus).mockResolvedValue({ erledigt: true, offen: [] })
    }
  })
})
