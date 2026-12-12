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
import { bauePrognoseQuelleOptionen, fehlendeQuellenSatz, prognoseQuelleHinweis } from './AnlageForm'
import type { PrognoseQuellenStatus } from '../../api/aussichten'

/** Eine Antwort der Erkennung je Quelle (nur die Felder, die das Formular liest). */
const antwort = (je: Record<string, Partial<PrognoseQuellenStatus>>) =>
  Object.fromEntries(Object.entries(je).map(([q, s]) => [q, { integration: q, gefunden: true, grund_text: null, ...s }])) as
    unknown as Record<string, PrognoseQuellenStatus>
const SFML_DA = antwort({ sfml: { waehlbar: true }, noxcast: { gefunden: false, waehlbar: false } })

const sfml = (haVerbunden: boolean, s: Record<string, PrognoseQuellenStatus> | null = SFML_DA, behalten: string[] = []) =>
  bauePrognoseQuelleOptionen(haVerbunden, s, 'laedt', behalten).find(o => o.value === 'sfml')

describe('PV-Prognose-Quelle — Auswahl folgt der HA-Verbindung', () => {
  it('SFML ist mit verbundener HA-Instanz und erkannter Integration wählbar (Add-on ODER Token)', () => {
    expect(sfml(true)!.disabled).toBe(false)
    expect(sfml(true)!.label).toBe('SFML (pur, aus Home Assistant)')
  })

  it('SFML steht ohne HA-Verbindung nicht in der Liste; gespeichert bleibt sie, gesperrt mit Grund', () => {
    expect(sfml(false)).toBeUndefined()
    expect(sfml(false, SFML_DA, ['sfml'])!.disabled).toBe(true)
    expect(sfml(false, SFML_DA, ['sfml'])!.label).toMatch(/verbundenem Home Assistant/)
  })

  it('kein Text behauptet mehr, es gehe „nur im HA-Add-on"', () => {
    const texte = [
      ...bauePrognoseQuelleOptionen(true, SFML_DA, 'laedt', ['sfml', 'noxcast']).map(o => o.label),
      ...bauePrognoseQuelleOptionen(false, null, 'laedt', ['sfml', 'noxcast']).map(o => o.label),
      fehlendeQuellenSatz(true, null) ?? '', fehlendeQuellenSatz(false, null) ?? '',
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
  const status = (noxcast: Partial<PrognoseQuellenStatus>) => antwort({ noxcast })
  const nox = (haVerbunden: boolean, s: Record<string, PrognoseQuellenStatus> | null = null, behalten: string[] = [],
    lage: 'laedt' | 'fehler' = 'laedt') => bauePrognoseQuelleOptionen(haVerbunden, s, lage, behalten).find(o => o.value === 'noxcast')

  it('wählbar, wenn die Antwort `waehlbar` sagt', () => {
    expect(nox(true, status({ waehlbar: true }))).toEqual({
      value: 'noxcast', label: 'NoxCast (pur, aus Home Assistant)', disabled: false,
    })
  })

  it('gesperrt, wenn die Antwort es nicht sagt — auch bei «gefunden» (der Client entscheidet nicht selbst)', () => {
    expect(nox(true, status({ waehlbar: false }))!.disabled).toBe(true)
    // «gefunden», aber nicht wählbar: die Antwort sah Home Assistant nicht erreichbar (`quelle_waehlbar`) — C5 Punkt 21.
    expect(nox(true, status({ waehlbar: false }))!.label).toBe('NoxCast (pur) — nur mit verbundenem Home Assistant')
    // Nicht erkannt: nicht in der Liste — gespeichert bleibt sie, mit Grund (Gernot 12.12.2026).
    expect(nox(true, status({ waehlbar: false, gefunden: false }))).toBeUndefined()
    expect(nox(true, status({ waehlbar: false, gefunden: false }), ['noxcast'])!.label).toBe('NoxCast (pur) — in Home Assistant nicht erkannt')
    expect(nox(true, null)).toBeUndefined()                       // Antwort noch nicht da
  })

  it('eine gespeicherte, gesperrte Option nennt ihren Grund: lädt noch · nicht abrufbar · Klartext der Erkennung (C5 Punkt 21)', () => {
    expect(nox(true, null, ['noxcast'])!.label).toBe('NoxCast (pur) — Erkennung läuft noch')
    expect(nox(true, null, ['noxcast'], 'fehler')!.label).toBe('NoxCast (pur) — Status nicht abrufbar')
    // Vorhanden, aber nicht verwendbar (`grund_text`): in der Liste, gesperrt, auch ohne gespeicherte Wahl.
    const mitGrund = nox(true, status({
      waehlbar: false, gefunden: false, grund: 'mehrere Systeme',
      grund_text: 'Home Assistant führt mehr als ein NoxCast-System, eedc kann keines dieser Anlage zuordnen',
    }))
    expect(mitGrund).toEqual({
      value: 'noxcast', disabled: true,
      label: 'NoxCast (pur) — nicht verwendbar: Home Assistant führt mehr als ein NoxCast-System, eedc kann keines dieser'
        + ' Anlage zuordnen',
    })
    expect(mitGrund!.label).not.toContain('mehrere Systeme')     // kein internes Kürzel
  })

  it('ohne Home Assistant nicht in der Liste und nie wählbar, auch wenn eine alte Antwort `waehlbar` trüge', () => {
    expect(nox(false, status({ waehlbar: true }))).toBeUndefined()
    expect(nox(false, status({ waehlbar: true }), ['noxcast'])!.disabled).toBe(true)
    expect(nox(false, null, ['noxcast'])!.label).toMatch(/verbundenem Home Assistant/)
  })

  it('der Erklärtext ist der von NoxCast, nicht der von SFML', () => {
    expect(prognoseQuelleHinweis('noxcast', true)).toMatch(/^NoxCast-Prognose direkt aus der Integration/)
    expect(prognoseQuelleHinweis('noxcast', true)).not.toMatch(/Solar Forecast ML/)
  })
})

/**
 * Gernot 12.12.2026: Solar Forecast ML und NoxCast stehen nur in der Liste, wenn eedc die Integration erkennt — für beide
 * gleich, Sichtbarkeit aus `gefunden` (oder `grund_text`), Sperre aus `waehlbar`; ein Satz unter dem Feld sagt, was fehlt.
 */
describe('PV-Prognose-Quelle — SFML und NoxCast nur mit erkannter Integration', () => {
  const werte = (o: ReturnType<typeof bauePrognoseQuelleOptionen>) => o.map(x => x.value)

  it('nichts erkannt: nur eedc und Solcast; der Satz nennt beide', () => {
    const s = antwort({ sfml: { gefunden: false, waehlbar: false }, noxcast: { gefunden: false, waehlbar: false } })
    expect(werte(bauePrognoseQuelleOptionen(true, s))).toEqual(['eedc', 'solcast'])
    expect(fehlendeQuellenSatz(true, s)).toBe('SFML und NoxCast erscheinen hier, sobald eedc die Integration in'
      + ' Home Assistant erkennt — nach dem Einrichten in Home Assistant bis zu 20 Minuten; öffne das Formular danach neu.')
  })

  it('nur NoxCast erkannt: NoxCast wählbar, SFML fehlt, der Satz nennt nur SFML', () => {
    const s = antwort({ sfml: { gefunden: false, waehlbar: false }, noxcast: { waehlbar: true } })
    const o = bauePrognoseQuelleOptionen(true, s)
    expect(werte(o)).toEqual(['eedc', 'solcast', 'noxcast'])
    expect(o[2].disabled).toBe(false)
    expect(fehlendeQuellenSatz(true, s)).toMatch(/^SFML erscheint hier, sobald eedc die Integration/)
  })

  it('beide erkannt und wählbar: kein Satz', () => {
    const s = antwort({ sfml: { waehlbar: true }, noxcast: { waehlbar: true } })
    expect(werte(bauePrognoseQuelleOptionen(true, s))).toEqual(['eedc', 'solcast', 'sfml', 'noxcast'])
    expect(fehlendeQuellenSatz(true, s)).toBeNull()
  })

  it('gespeicherte Wahl SFML ohne erkannte Integration: bleibt, gesperrt, mit Grund; der Satz nennt nur NoxCast', () => {
    const s = antwort({ sfml: { gefunden: false, waehlbar: false }, noxcast: { gefunden: false, waehlbar: false } })
    const o = bauePrognoseQuelleOptionen(true, s, 'laedt', ['sfml', 'sfml'])
    expect(o.find(x => x.value === 'sfml')).toEqual({
      value: 'sfml', label: 'SFML (pur) — in Home Assistant nicht erkannt', disabled: true,
    })
    expect(fehlendeQuellenSatz(true, s, 'laedt', ['sfml'])).toMatch(/^NoxCast erscheint hier/)
  })

  it('lädt · nicht abrufbar · ohne Verbindung: keine der beiden, der Satz sagt warum', () => {
    expect(werte(bauePrognoseQuelleOptionen(true, null, 'laedt'))).toEqual(['eedc', 'solcast'])
    expect(werte(bauePrognoseQuelleOptionen(true, null, 'fehler'))).toEqual(['eedc', 'solcast'])
    expect(fehlendeQuellenSatz(true, null, 'laedt')).toMatch(/ — die Erkennung läuft noch\.$/)
    expect(fehlendeQuellenSatz(true, null, 'fehler')).toMatch(/ — die Erkennung ist gerade nicht abrufbar\.$/)
    expect(fehlendeQuellenSatz(false, null)).toBe(
      'SFML und NoxCast erscheinen hier, sobald eedc mit Home Assistant verbunden ist und die Integration erkennt.')
  })
})
