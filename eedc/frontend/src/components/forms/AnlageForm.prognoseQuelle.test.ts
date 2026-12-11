/**
 * F-28 — die PV-Prognose-Quelle hängt an der VERBINDUNG, nicht an der Betriebsart.
 *
 * Der Backend-Weg ist seit N-156 offen (`prognose_router.resolve_prognose_quelle`
 * liefert SFML auch über eine Token-Anbindung, Solcast findet seine Sensoren dort
 * ohne eigenen API-Schlüssel). Das Auswahlfeld sperrte SFML trotzdem weiter am
 * Supervisor-Flag `ha_integration_available` — der Backend-Fix war damit für genau
 * den Betrieb unerreichbar, für den er gebaut wurde.
 */
import { describe, it, expect } from 'vitest'
import { bauePrognoseQuelleOptionen, prognoseQuelleHinweis } from './AnlageForm'
import type { PrognoseQuellenStatus } from '../../api/aussichten'

const sfml = (haVerbunden: boolean) =>
  bauePrognoseQuelleOptionen(haVerbunden).find(o => o.value === 'sfml')!

describe('PV-Prognose-Quelle — Auswahl folgt der HA-Verbindung', () => {
  it('SFML ist mit verbundener HA-Instanz wählbar (Add-on ODER Token)', () => {
    expect(sfml(true).disabled).toBe(false)
    expect(sfml(true).label).not.toMatch(/Add-on/)
  })

  it('SFML bleibt ohne HA-Verbindung gesperrt und sagt warum', () => {
    expect(sfml(false).disabled).toBe(true)
    expect(sfml(false).label).toMatch(/verbundenem Home Assistant/)
  })

  it('kein Text behauptet mehr, es gehe „nur im HA-Add-on"', () => {
    const texte = [
      ...bauePrognoseQuelleOptionen(true).map(o => o.label),
      ...bauePrognoseQuelleOptionen(false).map(o => o.label),
      ...['eedc', 'solcast', 'sfml', 'noxcast'].flatMap(q => [
        prognoseQuelleHinweis(q, true),
        prognoseQuelleHinweis(q, false),
      ]),
    ]
    expect(texte.filter(t => /nur im HA-Add-on|nur HA-Add-on/.test(t))).toEqual([])
  })

  it('der Solcast-Hinweis nennt bei bestehender Verbindung keinen eigenen API-Schlüssel als Bedingung', () => {
    expect(prognoseQuelleHinweis('solcast', true)).toMatch(/ohne eigenen API-Schlüssel/)
    expect(prognoseQuelleHinweis('solcast', false)).toMatch(/API-Token muss konfiguriert sein/)
  })

  it('eedc bleibt unabhängig von Home Assistant', () => {
    const eedc = bauePrognoseQuelleOptionen(false).find(o => o.value === 'eedc')!
    expect(eedc.disabled).toBeUndefined()
    expect(prognoseQuelleHinweis('eedc', false)).toMatch(/auch standalone/)
  })
})

/**
 * Stufe C4 («App: Prognose-Seiten», O-10): NoxCast als Option — wählbar nur, wenn die Antwort der Erkennung es sagt
 * (Feld `waehlbar` aus `/aussichten/prognose-quellen/status`, Regel im Backend), nie ohne Home Assistant.
 */
describe('PV-Prognose-Quelle — NoxCast wählbar je Feld der Antwort', () => {
  const status = (noxcast: Partial<PrognoseQuellenStatus>) =>
    ({ noxcast: { integration: 'noxcast', gefunden: true, ...noxcast } }) as unknown as Record<string, PrognoseQuellenStatus>
  const nox = (haVerbunden: boolean, s: Record<string, PrognoseQuellenStatus> | null = null) =>
    bauePrognoseQuelleOptionen(haVerbunden, s).find(o => o.value === 'noxcast')!

  it('wählbar, wenn die Antwort `waehlbar` sagt', () => {
    expect(nox(true, status({ waehlbar: true }))).toEqual({
      value: 'noxcast', label: 'NoxCast (pur, aus Home Assistant)', disabled: false,
    })
  })

  it('gesperrt, wenn die Antwort es nicht sagt — auch bei «gefunden» (der Client entscheidet nicht selbst)', () => {
    expect(nox(true, status({ waehlbar: false })).disabled).toBe(true)
    // «gefunden», aber nicht wählbar: die Antwort sah Home Assistant nicht erreichbar (`quelle_waehlbar`) — C5 Punkt 21.
    expect(nox(true, status({ waehlbar: false })).label).toBe('NoxCast (pur) — nur mit verbundenem Home Assistant')
    expect(nox(true, status({ waehlbar: false, gefunden: false })).label).toBe('NoxCast (pur) — in Home Assistant nicht erkannt')
    expect(nox(true, null).disabled).toBe(true)        // Antwort noch nicht da
  })

  it('eine gesperrte Option nennt ihren Grund wie SFML: lädt noch · nicht abrufbar · Klartext der Erkennung (C5 Punkt 21)', () => {
    expect(nox(true, null).label).toBe('NoxCast (pur) — Erkennung läuft noch')
    expect(bauePrognoseQuelleOptionen(true, null, 'fehler').find(o => o.value === 'noxcast')!.label)
      .toBe('NoxCast (pur) — Status nicht abrufbar')
    const mitGrund = nox(true, status({
      waehlbar: false, gefunden: false, grund: 'mehrere Systeme',
      grund_text: 'Home Assistant führt mehr als ein NoxCast-System, eedc kann keines dieser Anlage zuordnen',
    }))
    expect(mitGrund).toEqual({
      value: 'noxcast', disabled: true,
      label: 'NoxCast (pur) — nicht verwendbar: Home Assistant führt mehr als ein NoxCast-System, eedc kann keines dieser'
        + ' Anlage zuordnen',
    })
    expect(mitGrund.label).not.toContain('mehrere Systeme')     // kein internes Kürzel
  })

  it('ohne Home Assistant nie wählbar, auch wenn eine alte Antwort `waehlbar` trüge', () => {
    expect(nox(false, status({ waehlbar: true })).disabled).toBe(true)
    expect(nox(false).label).toMatch(/verbundenem Home Assistant/)
  })

  it('der Erklärtext ist der von NoxCast, nicht der von SFML', () => {
    expect(prognoseQuelleHinweis('noxcast', true)).toMatch(/^NoxCast-Prognose direkt aus der Integration/)
    expect(prognoseQuelleHinweis('noxcast', true)).not.toMatch(/Solar Forecast ML/)
  })
})
