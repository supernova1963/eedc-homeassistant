/**
 * Herkunft der Strom-Aufteilung nach Betriebsart — die EINE Stelle, die aus der Antwort ein Etikett macht
 * (N-845 Schnitt 2, 8.12.2026).
 *
 * Seit «der Zähler ersetzt seine Betriebsart, die Ableitung bleibt» kann eine Aufteilung beides enthalten: Kühlen aus
 * dem Zähler, Heizen und Warmwasser aus dem Betriebsmodus. Das Backend liefert dafür `wp_modus_herkunft` bzw. im Hub
 * `modus_herkunft` — je Betriebsart `gemessen`, `abgeleitet` oder (über Geräte, Monate, Jahr gefaltet) `beides`.
 * `wp_modus_gemessen` heißt seitdem nur noch «mindestens ein Zähler» und ist kein Etikett mehr.
 *
 * ⚠ Der Client rechnet nichts: er ordnet die Betriebsarten der Antwort ihren Herkunfts-Zeilen zu. Cockpit (Tag,
 * Monat, Jahr) und Komponenten-Hub zeigen dieselben Zeilen (eine Komponenten-Klasse, eine SoT).
 *
 * Reine Lagen bleiben, wie sie waren: nur Zähler ⇒ «Herkunft: gemessen»; nur Betriebsmodus ⇒ «Modus erfasst:
 * n Stunden». Eine gemischte Lage heißt nie «gemessen».
 */
import { fmtCalc } from '../ui'

/** Herkunft je Betriebsart, wie das Backend sie liefert. */
export type ModusHerkunft = Record<string, string>

export interface HerkunftZeile {
  label: string
  wert: string
}

const BETRIEBSART_NAME: ReadonlyArray<[string, string]> = [
  ['heizen', 'Heizen'],
  ['warmwasser', 'Warmwasser'],
  ['kuehlen', 'Kühlen'],
  ['lueften', 'Lüften'],
  ['entfeuchten', 'Entfeuchten'],
]

function namen(herkunft: ModusHerkunft, marke: string): string[] {
  return BETRIEBSART_NAME.filter(([k]) => herkunft[k] === marke).map(([, n]) => n)
}

/** Ist die Aufteilung gemischt (verschiedene Herkunft oder eine Betriebsart «beides»)? */
export function herkunftGemischt(herkunft: ModusHerkunft | null | undefined): boolean {
  if (!herkunft) return false
  const marken = new Set(Object.values(herkunft))
  return marken.size > 1 || marken.has('beides')
}

/**
 * Die Herkunfts-Zeilen unter dem Balken der Strom-Aufteilung.
 *
 * @param herkunft `wp_modus_herkunft` bzw. `modus_herkunft` der Antwort (fehlt bei älteren Antworten)
 * @param gemessen `wp_modus_gemessen` bzw. `modus_gemessen` — «mindestens ein Zähler»
 * @param abdeckungH erfasste Stunden mit Betriebsmodus
 */
export function herkunftZeilen(
  herkunft: ModusHerkunft | null | undefined,
  gemessen: boolean | null | undefined,
  abdeckungH: number | null | undefined,
): HerkunftZeile[] {
  const stunden = `${fmtCalc(abdeckungH, 0, '—')} Stunden`
  if (!herkunft || !herkunftGemischt(herkunft)) {
    return gemessen
      ? [{ label: 'Herkunft', wert: 'gemessen' }]
      : [{ label: 'Modus erfasst', wert: stunden }]
  }
  const zeilen: HerkunftZeile[] = []
  const gemesseneNamen = namen(herkunft, 'gemessen')
  const abgeleiteteNamen = namen(herkunft, 'abgeleitet')
  const beideNamen = namen(herkunft, 'beides')
  if (gemesseneNamen.length) zeilen.push({ label: 'Gemessen', wert: gemesseneNamen.join(', ') })
  // Die erfassten Modus-Stunden stehen an der ersten Zeile, die aus dem Betriebsmodus kommt.
  if (abgeleiteteNamen.length) {
    zeilen.push({ label: 'Aus dem Betriebsmodus', wert: `${abgeleiteteNamen.join(', ')} · ${stunden} erfasst` })
  }
  if (beideNamen.length) {
    zeilen.push({
      label: 'Teils gemessen, teils aus dem Betriebsmodus',
      wert: abgeleiteteNamen.length ? beideNamen.join(', ') : `${beideNamen.join(', ')} · ${stunden} erfasst`,
    })
  }
  return zeilen
}
