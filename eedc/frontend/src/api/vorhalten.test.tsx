/**
 * Ladezeiten Stufe 2 (3.12.2026): Stand-Uhrzeit und «frisch rechnen» im Client (`api/vorhalten.ts`, `api/client.ts`).
 * Bruch hieße: «Stand HH:MM» nennt einen jüngeren Stand als den der ältesten Zahl der Sicht (der Anwender hielte alte Zahlen
 * für neu), oder «Aktualisieren» liefert nur die vorgehaltene Antwort statt einer neuen Rechnung — für einen Teil der Sicht
 * (Lab rc58: Cockpit → Monat holte 2 von 7 Abrufen neu, «Stand» blieb stehen).
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import {
  _vorhaltenZuruecksetzen, aeltesterStandSeit, aktualisieren, aktualisierenAnmelden, frischGewuenscht, standGemeldet,
} from './vorhalten'
import { api } from './client'
import { datenCheckerApi } from './datenChecker'
import { StandUhrzeit } from '../v4/StandUhrzeit'
import { ReloadButton } from '../v4/ReloadButton'
import CockpitMonatV4 from '../v4/CockpitMonatV4'
import { _clearSwrCacheForTests } from '../hooks/useApiData'
import { renderMitProvidern, stubMatchMedia } from '../test/render'
import { aktuellerMonat, monatsZeile, tagWerte } from '../test/factories'

beforeEach(() => _vorhaltenZuruecksetzen())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('Stand der Sicht', () => {
  it('der älteste Stand der sichteigenen Antworten seit der Auswahl; Statuszeile und Ältere zählen nicht', () => {
    vi.useFakeTimers()
    vi.setSystemTime(1000)
    standGemeldet('/cockpit/jahr/1?jahr=2026', '2026-12-03T08:00:00')        // vor der Auswahl
    vi.setSystemTime(2000)
    standGemeldet('/monatsdaten/aggregiert/1', '2026-12-03T10:15:00')
    standGemeldet('/aktueller-monat/1?jahr=2026&monat=12', '2026-12-03T10:02:00')
    standGemeldet('/system/daten-check/1', '2026-12-03T09:00:00')            // Statuszeile
    expect(aeltesterStandSeit(1500)).toBe('2026-12-03T10:02:00')
    expect(aeltesterStandSeit(3000)).toBeNull()
  })

  it('StandUhrzeit zeigt HH:MM und beginnt bei neuer Auswahl von vorn', () => {
    const { rerender } = render(<StandUhrzeit auswahl="1:2026-12" />)
    expect(screen.queryByTestId('stand-uhrzeit')).toBeNull()
    act(() => standGemeldet('/aktueller-monat/1?jahr=2026&monat=12', '2026-12-03T10:02:00'))
    expect(screen.getByTestId('stand-uhrzeit').textContent).toBe('Stand 10:02')
    rerender(<StandUhrzeit auswahl="1:2026-11" />)
    expect(screen.queryByTestId('stand-uhrzeit')).toBeNull()
  })
})

/** Kopf `x-eedc-frisch` je Aufruf des Fetch-Stubs. */
function frischKoepfe(fetchMock: ReturnType<typeof vi.fn>): (string | undefined)[] {
  return fetchMock.mock.calls.map((c) => (((c as unknown[])[1] as RequestInit).headers as Record<string, string>)['x-eedc-frisch'])
}

describe('frisch rechnen', () => {
  it('Durchgang: frisch bis zum Ende aller Ladevorgänge — auch ein Abruf, der erst nach 3 s beginnt; danach nicht mehr', async () => {
    vi.useFakeTimers()
    const fetchMock = vi.fn(async () => new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    // Ein Lader, dessen zweiter Abruf erst 3 s nach dem Klick gestellt wird (hinter einer ersten, langen Antwort).
    aktualisierenAnmelden(async () => {
      await api.get('/aktueller-monat/1?jahr=2026&monat=12')
      await new Promise((r) => setTimeout(r, 3000))
      await api.get('/energie-profil/1/waerme-verteilung?sicht=monat&jahr=2026&monat=12')
    })
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(false)
    const fertig = aktualisieren()
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(true)
    expect(frischGewuenscht('/system/daten-check/1')).toBe(false)       // Statuszeile nie
    await vi.advanceTimersByTimeAsync(3000)
    await fertig
    expect(frischGewuenscht('/monatsdaten/aggregiert/1')).toBe(false)
    await api.get('/monatsdaten/aggregiert/1')                         // nach dem Durchgang wieder aus der Ablage
    expect(frischKoepfe(fetchMock)).toEqual(['1', '1', undefined])
  })

  it('client: Kopf x-eedc-frisch gesetzt, Kopf x-eedc-stand gemerkt', async () => {
    const fetchMock = vi.fn(async () => new Response('{}', { status: 200, headers: { 'x-eedc-stand': '2026-12-03T10:15:00' } }))
    vi.stubGlobal('fetch', fetchMock)
    await api.get('/system/daten-check/1', { frisch: true })
    await aktualisieren(async () => {
      await api.get('/cockpit/jahr/1?jahr=2026')
      await api.get('/cockpit/jahr/1?jahr=2025')
    })
    const koepfe = fetchMock.mock.calls.map((c) => ((c as unknown[])[1] as RequestInit).headers as Record<string, string>)
    expect(koepfe[0]['x-eedc-frisch']).toBe('1')
    expect(koepfe[1]['x-eedc-frisch']).toBe('1')
    expect(aeltesterStandSeit(0)).toBe('2026-12-03T10:15:00')
    // Gegenprobe: ohne Wunsch kein Kopf.
    _vorhaltenZuruecksetzen()
    await api.get('/cockpit/jahr/1?jahr=2026')
    const letzter = (fetchMock.mock.calls.at(-1) as unknown[])[1] as RequestInit
    expect((letzter.headers as Record<string, string>)['x-eedc-frisch']).toBeUndefined()
  })

  it('jeder «Aktualisieren»-Knopf (ReloadButton) rechnet frisch — in seinem onClick (Nachmessung A6)', () => {
    const gesehen: boolean[] = []
    render(<ReloadButton onClick={() => gesehen.push(frischGewuenscht('/aussichten/langfristig/1?monate=12'))} loading={false} />)
    expect(frischGewuenscht('/aussichten/langfristig/1?monate=12')).toBe(false)
    screen.getByRole('button', { name: /Aktualisieren/ }).click()
    expect(gesehen).toEqual([true])
  })

  it('Daten-Checker: check(id, true) sendet den Kopf, check(id) nicht', async () => {
    const fetchMock = vi.fn(async () => new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await datenCheckerApi.check(1, true)
    await datenCheckerApi.check(1)
    const koepfe = fetchMock.mock.calls.map((c) => ((c as unknown[])[1] as RequestInit).headers as Record<string, string>)
    expect(koepfe[0]['x-eedc-frisch']).toBe('1')
    expect(koepfe[1]['x-eedc-frisch']).toBeUndefined()
  })
})

// ── Cockpit → Monat: «Aktualisieren» holt die ganze Sicht frisch (Lab rc58) ─────────────────────────────────────────────

/** Die vorgehaltenen Routen dieser Sicht (Muster wie `backend/core/vorhalten.py::VORHALTBAR`, Pfad ohne `./api`). */
const VORGEHALTEN = [/^\/monatsdaten\/aggregiert\/\d+$/, /^\/aktueller-monat\/\d+$/,
  /^\/energie-profil\/\d+\/(?:tage-werte|monat|waerme-verlauf|waerme-verteilung)$/]

function monatsAntwort(pfad: string): unknown {
  const p = pfad.split('?')[0]
  if (/^\/monatsdaten\/aggregiert\//.test(p)) return [monatsZeile(2025, 1, { pv_erzeugung_kwh: 111, autarkie_prozent: 60 })]
  if (p.endsWith('/verfuegbare-monate')) return [{ jahr: 2025, monat: 1 }]
  if (p.endsWith('/tage-werte')) return [tagWerte('2025-01-05', { erzeugung: 10 })]
  if (p.startsWith('/aktueller-monat/')) return aktuellerMonat(2025, 1, { pv_erzeugung_kwh: 111, autarkie_prozent: 60 })
  if (p.endsWith('/monat')) {
    return {
      jahr: 2025, monat: 1, tage_im_monat: 31, tage_mit_daten: 20, pv_kwh: 0, verbrauch_kwh: 0, einspeisung_kwh: 0,
      netzbezug_kwh: 0, ueberschuss_kwh: 0, defizit_kwh: 0, autarkie_prozent: null, eigenverbrauch_prozent: null,
      performance_ratio_avg: null, performance_ratio_tage: 0, batterie_vollzyklen_summe: null, grundbedarf_kw: null,
      batterie_ladung_kwh: null, batterie_entladung_kwh: null, batterie_wirkungsgrad: null, direkt_eigenverbrauch_kwh: null,
      pv_tag_best_kwh: null, pv_tag_schnitt_kwh: null, pv_tag_schlecht_kwh: null, typisches_tagesprofil: [], kategorien: [],
      komponenten: [], peak_netzbezug: [], peak_einspeisung: [],
    }
  }
  if (p.endsWith('/waerme-verlauf') || p.startsWith('/zaehlerstaende/')) return []
  if (p.endsWith('/waerme-verteilung')) return null
  return undefined
}

describe('Cockpit → Monat: «Aktualisieren» rechnet jeden Abruf der Sicht frisch, «Stand» springt', () => {
  beforeEach(() => {
    localStorage.clear()
    stubMatchMedia()
    _clearSwrCacheForTests()
  })

  it('alle sieben vorgehaltenen Abrufe gehen je einmal frisch hinaus; Stand 20:59 → 21:05', async () => {
    let stand = '2026-12-03T20:59:00'
    const gesendet: { pfad: string; frisch: boolean }[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const pfad = url.replace(/^\.\/api/, '')
      gesendet.push({ pfad, frisch: (init?.headers as Record<string, string>)['x-eedc-frisch'] === '1' })
      const body = monatsAntwort(pfad)
      if (body === undefined) return new Response('{"detail":"nicht da"}', { status: 404 })
      const vorgehalten = VORGEHALTEN.some((m) => m.test(pfad.split('?')[0]))
      return new Response(JSON.stringify(body), { status: 200, headers: vorgehalten ? { 'x-eedc-stand': stand } : {} })
    }))
    renderMitProvidern(<CockpitMonatV4 anlageId={1} />, { route: '/v4/cockpit/monat?jahr=2025&monat=1' })
    await waitFor(() => expect(screen.getByTestId('stand-uhrzeit').textContent).toBe('Stand 20:59'))
    await waitFor(() => expect(gesendet.filter((g) => g.pfad.endsWith('/waerme-verteilung?sicht=monat&jahr=2025&monat=1'))).toHaveLength(1))
    const vorgehalten = (liste: typeof gesendet) =>
      liste.filter((g) => VORGEHALTEN.some((m) => m.test(g.pfad.split('?')[0]))).map((g) => g.pfad).sort()
    const beimOeffnen = vorgehalten(gesendet)
    expect(beimOeffnen).toHaveLength(7)
    expect(gesendet.every((g) => !g.frisch)).toBe(true)

    stand = '2026-12-03T21:05:53'
    gesendet.length = 0
    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(screen.getByTestId('stand-uhrzeit').textContent).toBe('Stand 21:05'))
    // Jeder vorgehaltene Abruf der Sicht genau einmal neu (kein doppelter durch Knopf-Aktion + Anmeldung), jeder frisch —
    // auch die Blöcke, die nicht am Hauptabruf hängen (Wärme, Kategorien, Zählerstände).
    expect(vorgehalten(gesendet)).toEqual(beimOeffnen)
    expect(gesendet.some((g) => g.pfad.startsWith('/zaehlerstaende/'))).toBe(true)
    expect(gesendet.filter((g) => !g.frisch)).toEqual([])
  })
})
