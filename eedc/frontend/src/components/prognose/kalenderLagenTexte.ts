/**
 * Texte der Blöcke «Fehlerkalender», «Nach Wetterlage und Monat» und «Stände eines Tages» (Auswertungen → Prognose;
 * «App: Prognose-Seiten», Stufe C4, O-7 und O-8). Eine Stelle für jeden Anwender-Satz dieser Blöcke — die Liste der
 * neuen Sätze im Bau-Bericht zeigt hierher. **Kein Satz rechnet:** jede Zahl kommt als Feld der Routen «guete/kalender»,
 * «guete/lagen» und «staende» herein und wird nur formatiert.
 *
 * Grundmengen (Stufen-Blatt C4): «gemeinsame Tage» heißen auch hier nur die Tage einer Güte-Tabelle — der Kalender färbt
 * die der Prognosegüte (bei einer fremden Quelle die davon, an denen sie einen Wert hat), die Gruppen nach Wetterlage und
 * Monat teilen die der Prognosegüte bzw. des Quellen-Vergleichs auf. «Tage des Zeitraums» sind alle Kalendertage des Fensters.
 */
import { fmtZahl, formatDatum } from '../../lib'
import { mitAnzahl } from '../../lib/plural'
import type { KalenderStufe, KalenderStufenGrenzen } from '../../api/prognoseKalender'
import { GRUND_TEXT, nichtGezaehltSatz, quelleName } from './gueteTexte'

// ─── Eine Wahl für drei Blöcke ──────────────────────────────────────────────────

/** Steht an jedem Block, der Zeitraum und Stand der Prognosegüte nutzt: die Wahl gilt für alle zugleich — auch für den
 *  Block «Quellen-Vergleich» (derselbe Abruf «guete»), der nur mit fremder Quelle steht und dann mitgenannt wird. */
export function wahlGemeinsamSatz(mitQuellenVergleich: boolean): string {
  const bloecke = mitQuellenVergleich
    ? '«Prognosegüte», «Quellen-Vergleich», «Fehlerkalender» und «Nach Wetterlage und Monat»'
    : '«Prognosegüte», «Fehlerkalender» und «Nach Wetterlage und Monat»'
  return `Zeitraum und Stand gelten für die Blöcke ${bloecke} gemeinsam.`
}

// ─── Fehlerkalender (O-7) ───────────────────────────────────────────────────────

export function kalenderEinleitung(quelle: string): string {
  return `Je Tag eine Kachel: die Farbe sagt, ob die Prognose von ${quelleName(quelle)} zu hoch oder zu niedrig lag oder`
    + ' ein Treffer war. Die Zahl in der Kachel ist die Abweichung in kWh (plus: die Prognose lag zu hoch).'
}

/** Die Grundmenge des Kalenders — alle Tage des Zeitraums stehen da, gefärbt sind die gemeinsamen Tage der Prognosegüte;
 *  bei einer fremden Quelle (`quelle_in_prognoseguete = false`) die davon, an denen sie einen Wert hat. */
export function kalenderGrundmengeSatz(
  tageZeitraum: number, tageGefaerbt: number, quelle: string, inPrognoseguete: boolean, tagePrognoseguete: number,
): string {
  const kopf = `Jeder Tag des Zeitraums steht als Kachel (${mitAnzahl(tageZeitraum, 'Tag', 'Tage')}).`
  if (inPrognoseguete) {
    return `${kopf} Gefärbt sind die gemeinsamen Tage (${tageGefaerbt}) — dieselben, über die die Prognosegüte zählt;`
      + ' die übrigen bleiben grau, ihr Grund steht im Tooltip der Kachel.'
  }
  return `${kopf} Gefärbt sind die gemeinsamen Tage der Prognosegüte (${tagePrognoseguete}), an denen auch`
    + ` ${quelleName(quelle)} eine Prognose hat (${tageGefaerbt}); die übrigen bleiben grau, ihr Grund steht im Tooltip`
    + ' der Kachel.'
}

/** Die Quelle der Seite hat in diesem Zeitraum und Stand für keinen Tag mit gemessenem Ertrag (und Tagesvergleich) eine
 *  Prognose (`zeile_vorhanden = false`). */
export function kalenderOhneZeileSatz(quelle: string): string {
  return `Für diesen Zeitraum und Stand liegt von ${quelleName(quelle)} für keinen Tag mit gemessenem Ertrag eine Prognose`
    + ' vor — deshalb ist keine Kachel gefärbt.'
}

export const STUFE_NAME: Record<KalenderStufe, string> = {
  treffer: 'Treffer',
  zu_hoch: 'zu hoch',
  zu_niedrig: 'zu niedrig',
}

/** Legende je Stufe — die Grenzen kommen aus dem Feld `stufen_grenzen` der Route. */
export function stufeLegende(stufe: KalenderStufe, g: KalenderStufenGrenzen): string {
  if (stufe === 'treffer') {
    return `Treffer: höchstens ${fmtZahl(g.treffer_anteil * 100, 0)} % des gemessenen Ertrags (mindestens ${fmtZahl(g.treffer_untergrenze_kwh, Number.isInteger(g.treffer_untergrenze_kwh) ? 0 : 1)}`
      + ' kWh) daneben'
  }
  return stufe === 'zu_hoch' ? 'zu hoch: die Prognose lag weiter darüber' : 'zu niedrig: die Prognose lag weiter darunter'
}

export const LEGENDE_OHNE = 'grau: der Tag zählt nicht — der Grund steht im Tooltip der Kachel'

/** «+2,3» — die Abweichung der Route mit Vorzeichen (eine Stelle). Ein negatives Vorzeichen setzt `fmtZahl`. */
export function abweichungKurz(v: number): string {
  return `${v > 0 ? '+' : ''}${fmtZahl(v, 1)}`
}

/** Tooltip einer Kachel: Tag, Stufe und Abweichung — oder der Grund, warum der Tag nicht zählt. */
export function kachelTipp(datum: string, abweichung: number | null, stufe: KalenderStufe | null, grund: string | null): string {
  const tag = formatDatum(datum)
  if (abweichung !== null && stufe !== null) {
    return `${tag}: ${STUFE_NAME[stufe]} — die Prognose lag ${abweichungKurz(abweichung)} kWh neben dem gemessenen Ertrag.`
  }
  return `${tag}: ${grund ? GRUND_TEXT[grund] ?? grund : 'zählt nicht'}.`
}

// ─── Nach Wetterlage und Monat (O-8) ────────────────────────────────────────────

export const LAGEN_EINLEITUNG = 'Dieselben Kennzahlen wie im Block «Prognosegüte», aufgeteilt nach der Wetterlage des'
  + ' Tages und nach Monat. Jede Gruppe zählt nur ihre eigenen Tage; eine Gruppe mit wenigen Tagen sagt wenig.'

export function lagenGrundmengeSatz(tage: number): string {
  return `Aufgeteilt werden die gemeinsamen Tage der Prognosegüte (${tage}): jeder Tag steht in genau einer Wetterlage und`
    + ' in genau einem Monat.'
}

/** Die zweite Gruppierung (nur mit fremder Quelle): die Quellen über die Tage des Quellen-Vergleichs. */
export const QUELLEN_LAGEN_TITEL = 'Quellen-Vergleich nach Wetterlage und Monat'

export function quellenLagenGrundmengeSatz(tage: number): string {
  return `Dieselben Kennzahlen wie im Block «Quellen-Vergleich», aufgeteilt werden dessen gemeinsame Tage (${tage}):`
    + ' jeder Tag steht in genau einer Wetterlage und in genau einem Monat.'
}

export const LAGE_REGEL_SATZ = 'Die Wetterlage eines Tages ist die Lage, in die die meisten seiner Stunden mit'
  + ' Sonnenstrahlung fallen; bei Gleichstand gilt «wechselhaft».'

export const LAGE_NAME: Record<string, string> = {
  klar: 'klar',
  diffus: 'diffus',
  wechselhaft: 'wechselhaft',
  ohne_wetter: 'ohne Wetterdaten',
}

/** Die Schwellen je Stunde wörtlich aus `services/wetter/utils.klassifiziere_stunde`; der Tag bekommt die häufigste
 *  Stundenlage (`klassifiziere_tag`) — der Satz dazu ist `LAGE_REGEL_SATZ`. */
const LAGE_TAG_SATZ = ` ${LAGE_REGEL_SATZ}`
const OHNE_NIEDERSCHLAG = 'weniger als 0,2 mm Niederschlag, kein Nebel, Regen, Schnee, Schauer oder Gewitter'
export const LAGE_TIPP: Record<string, string> = {
  klar: `klar — je Stunde: Bewölkung unter 30 %, ${OHNE_NIEDERSCHLAG}.${LAGE_TAG_SATZ}`,
  diffus: `diffus — je Stunde: Bewölkung über 70 %, ${OHNE_NIEDERSCHLAG} — gleichmäßig bedeckt.${LAGE_TAG_SATZ}`,
  wechselhaft: 'wechselhaft — je Stunde: Bewölkung von 30 bis 70 %, oder mindestens 0,2 mm Niederschlag, oder Nebel,'
    + ` Regen, Schnee, Schauer, Gewitter.${LAGE_TAG_SATZ}`,
  ohne_wetter: 'ohne Wetterdaten: für keine Stunde des Tages mit Sonnenstrahlung liegen Wetterdaten vor.',
}

export function lageName(lage: string): string {
  return LAGE_NAME[lage] ?? lage
}

export const SPALTE_WETTERLAGE = 'Wetterlage'
export const SPALTE_MONAT_GRUPPE = 'Monat'
export const SPALTE_ZEILE = 'Zeile'

/** «klar · 14 Tage» — der Name der Gruppe mit ihren Tagen (Feld `tage` der Gruppe). */
export function gruppeKopf(name: string, tage: number): string {
  return `${name} · ${mitAnzahl(tage, 'Tag', 'Tage')}`
}

// ─── Stände eines Tages (O-8) ───────────────────────────────────────────────────

export const STAENDE_EINLEITUNG = 'Was jede Quelle zu jeder Stunde für den ganzen Tag erwartet hat — vom Vortag bis zum'
  + ' Tag selbst, so wie eedc es stündlich mitgeschrieben hat. Darunter steht, was gemessen wurde.'

export const STAENDE_LEER = 'Für diesen Tag liegen keine mitgeschriebenen Stände vor.'

export const SPALTE_STAND = 'Stand'
export const ZEILE_IST = 'Ertrag gemessen'

/** «18 Uhr» am Tag selbst, sonst «04.12.2026, 18 Uhr» (Stand vom Vortag). */
export function standText(standTag: string, stunde: number, tag: string): string {
  return standTag === tag ? `${stunde} Uhr` : `${formatDatum(standTag)}, ${stunde} Uhr`
}

// ─── Diagramm «Stände eines Tages» (C5, Go Gernot 12.12.2026) ─────────────────────────────────────────────────

/** Legende des Treffer-Bands um den gemessenen Ertrag. */
export const TREFFER_BEREICH_NAME = 'Treffer-Bereich um den Ertrag'
/** Unter dem Diagramm, wenn das Band steht — dieselbe Regel wie die Kennzahl «Treffer». */
export const TREFFER_BEREICH_SATZ = 'Treffer-Bereich: ein Stand darin zählte als Treffer — höchstens 25 % des gemessenen'
  + ' Ertrags daneben, mindestens 1 kWh (dieselbe Regel wie «Treffer» in der Prognosegüte).'
/** Beschriftung der Trennung zwischen den Ständen vom Vortag und denen vom Tag selbst. */
export const TAGESWECHSEL_TEXT = 'Vortag | Tag selbst'
/** Unter dem Diagramm: wie man eine Quelle mit anderer Größenordnung beiseite nimmt. */
export const STAENDE_LEGENDE_SATZ = 'Ein Klick auf einen Namen in der Legende blendet die Linie aus; die Achse folgt den'
  + ' übrigen Linien.'

/** Warum beim Ertrag «—» steht (Feld `ist_grund`). */
export const IST_GRUND_TEXT: Record<string, string> = {
  kein_ist: 'kein PV-Messwert',
  pv_randluecke: 'PV-Zähler deckt den Tag nicht ganz',
  heute_laeuft: 'der Tag läuft noch',
}

export const OHNE_TAGESVERGLEICH_SATZ = 'An diesem Tag gibt es keinen Tagesvergleich (Energie über Mitternacht gebündelt'
  + ' oder Werte verworfen): der Ertrag steht hier, zählt aber in keiner Prognosegüte.'

/** Regel F-21 an der Stände-Tabelle und im Stundenvergleich: eine nicht gezählte Quelle hat keine Spalte. */
export function staendeNichtGezaehltSatz(grund: string, quellen: readonly string[]): string {
  return nichtGezaehltSatz(grund, quellen, 'Spalte')
}
