/**
 * Texte der Blöcke «Prognosegüte» und «Quellen-Vergleich» (Auswertungen → Prognose; «App: Prognose-Seiten», Stufe C4,
 * O-5 und O-6). Eine Stelle für jeden Anwender-Satz dieser Blöcke — die Liste der neuen Sätze im Bau-Bericht zeigt
 * hierher. Entwürfe: Regelblätter K3-3 Punkt 11, K3-4 Punkt 11, K2-5 Punkt 11; Regel F-21 im Wortlaut der Seite
 * «Aussicht» (`components/aussicht/aussichtHeuteTexte.ts::nichtGezaehltSatz`).
 */
import { MONAT_NAMEN, PROGNOSE_QUELLEN_NAME } from '../../lib'
import { mitAnzahl } from '../../lib/plural'
import type { GueteStand, GueteZeitraum } from '../../api/prognoseGuete'

export const ZEITRAUM_OPTIONEN: { key: `${GueteZeitraum}`; label: string }[] = [
  { key: '14', label: '14 Tage' },
  { key: '30', label: '30 Tage' },
  { key: '90', label: '90 Tage' },
]

export const STAND_OPTIONEN: { key: GueteStand; label: string }[] = [
  { key: 'vortag', label: 'Vortag' },
  { key: 'morgen', label: 'Morgen' },
  { key: 'mittag', label: 'Mittag' },
  { key: 'abend', label: 'Abend' },
]

/** Was der gewählte Stand je Quelle meint (K3-3 Punkt 2, K2-2, K2-5). */
export const STAND_ERKLAERUNG: Record<GueteStand, string> = {
  vortag: 'Stand «Vortag»: für eedc, Open-Meteo und Solcast die erste Prognose, die eedc für den Tag gespeichert hat —'
    + ' normalerweise in der Nacht bis 00:45; für SFML und NoxCast der letzte Stand des Vortags.',
  morgen: 'Stand «Morgen»: der letzte Stand zwischen 6 und 8 Uhr, aus den Ständen, die eedc stündlich mitschreibt.',
  mittag: 'Stand «Mittag»: der erste Stand zwischen 12 und 14 Uhr.',
  abend: 'Stand «Abend»: für eedc und Open-Meteo der Stand, den eedc nach Sonnenuntergang festhält; für Solcast der'
    + ' letzte Wert des Tages; für SFML der letzte Stand des Tages; für NoxCast «Prognose heute», die NoxCast um 6 Uhr'
    + ' festschreibt.',
}

/** Kurzbedeutung des Stands für die Kopfzeile der Blöcke «Prognosegüte» und «Quellen-Vergleich». */
export const STAND_KURZ: Record<GueteStand, string> = {
  vortag: 'Vorhersage vom Vorabend',
  morgen: 'Stand zwischen 6 und 8 Uhr',
  mittag: 'Stand zwischen 12 und 14 Uhr',
  abend: 'letzter Prognosewert des Tages',
}

const STAND_NAME: Record<GueteStand, string> = { vortag: 'Vortag', morgen: 'Morgen', mittag: 'Mittag', abend: 'Abend' }

/** «Stand «Abend» (letzter Prognosewert des Tages)» — der Stand, für den die Antwort gezählt hat. */
export function standKurzSatz(stand: GueteStand): string {
  return `Stand «${STAND_NAME[stand]}» (${STAND_KURZ[stand]})`
}

// ─── Kennzahlen (K3-3 Punkt 11) ─────────────────────────────────────────────────

export const SPALTE_TAGESFEHLER = 'Tagesfehler'
export const SPALTE_SCHIEFLAGE = 'Schieflage'
export const SPALTE_FEHLER_JE_ERTRAG = 'Fehler ÷ Ertrag'
export const SPALTE_TREFFER = 'Treffer'

export const TIPP_TAGESFEHLER = 'Tagesfehler: um wie viele kWh die Prognose im Mittel neben dem gemessenen Ertrag lag.'
export const TIPP_SCHIEFLAGE = 'Schieflage: plus heißt, die Prognose lag im Mittel zu hoch.'
export const TIPP_FEHLER_JE_ERTRAG =
  'Fehler ÷ Ertrag: alle Abweichungen der gemeinsamen Tage zusammen, geteilt durch den ganzen gemessenen Ertrag dieser Tage.'
export const TIPP_TREFFER =
  'Treffer: Anteil der Tage, an denen die Prognose höchstens 25 % des gemessenen Ertrags (mindestens 1 kWh) danebenlag.'

/** Balkenfeld «Schieflage» (C5): die zwei Richtungen von der Null aus — minus links, plus rechts. */
export const SCHIEFLAGE_LINKS = 'zu wenig erwartet'
export const SCHIEFLAGE_RECHTS = 'zu viel erwartet'

export const MARKE_NICHT_BELASTBAR = 'noch nicht belastbar'
export function nichtBelastbarSatz(abTagen: number): string {
  return `Unter ${abTagen} gemeinsamen Tagen sind die Zahlen noch nicht belastbar.`
}

/**
 * Die Grundmenge der Kennzahlen — «gemeinsame Tage» heißen auf der Seite nur hier so. Genannt werden die gezählten Tage
 * (erster und letzter gemeinsamer Tag der Tabelle, schon formatiert), nicht das Abfrage-Fenster; ohne gemeinsamen Tag das
 * Fenster (`zeitraum`). Dazu der Stand der Antwort.
 */
export function gemeinsameTageSatz(
  tage: number, erster: string | null, letzter: string | null, zeitraum: string, stand: GueteStand,
): string {
  const erklaerung = 'Tage, an denen jede Zeile der Tabelle einen Wert hat, mit Tagesvergleich und gemessenem Ertrag.'
  if (tage === 0 || !erster || !letzter) {
    return `Kein gemeinsamer Tag im Zeitraum ${zeitraum} · ${standKurzSatz(stand)}. Gezählt werden ${erklaerung}`
  }
  const spanne = erster === letzter ? `am ${erster}` : `vom ${erster} bis ${letzter}`
  return `Gezählt über ${mitAnzahl(tage, 'gemeinsamen Tag', 'gemeinsame Tage')} ${spanne} · ${standKurzSatz(stand)}:`
    + ` ${erklaerung}`
}

export const MINDESTFALL_EINLEITUNG = 'Wie weit die eedc-Prognose neben dem gemessenen Ertrag lag — und zum Vergleich:'
  + ' «wie gestern», der Wetterdienst ohne Korrektur und das langjährige Monatsmittel.'

export const LEER_SATZ = 'Für diesen Zeitraum und Stand gibt es noch keinen Tag, an dem jede Zeile dieser Tabelle eine'
  + ' Prognose hat und ein Ertrag gemessen ist.'

export const MONATSMITTEL_FEHLT_SATZ = 'Ohne aktive PVGIS-Prognose für diese Anlage fehlt die Zeile «Monatsmittel».'

/** Name einer Zeile im Block «Prognosegüte» (Mindestfall). */
const MINDESTFALL_NAME: Record<string, string> = {
  eedc: 'eedc',
  openmeteo: 'Wetterdienst ohne Korrektur (Open-Meteo)',
  wie_gestern: 'wie gestern',
  monatsmittel: 'Monatsmittel (PVGIS)',
}
export const MINDESTFALL_ZEILEN = ['eedc', 'openmeteo', 'wie_gestern', 'monatsmittel'] as const

export const ZEILE_TIPP: Record<string, string> = {
  eedc: 'eedc: die Prognose, die eedc an dem Tag gezeigt hat — der Wetterdienst mit der gelernten Korrektur.',
  openmeteo: 'Wetterdienst ohne Korrektur: die Prognose von Open-Meteo, bevor eedc sie mit dem Gelernten korrigiert.',
  wie_gestern: 'wie gestern: als Prognose gilt der gemessene Ertrag des Vortags.',
  monatsmittel: 'Monatsmittel: der Monatsertrag der aktiven PVGIS-Prognose, geteilt durch die Tage des Monats — das'
    + ' langjährige Mittel, ohne Wetter.',
}

export function mindestfallName(quelle: string): string {
  return MINDESTFALL_NAME[quelle] ?? quelleName(quelle)
}

/** Name einer Quelle (Quellen-Vergleich, Tage-Tabelle) — eine Quelle, überall derselbe Name. */
export function quelleName(quelle: string): string {
  return PROGNOSE_QUELLEN_NAME[quelle] ?? MINDESTFALL_NAME[quelle] ?? quelle
}

// ─── Quellen-Vergleich (O-6) ────────────────────────────────────────────────────

export const QUELLEN_VERGLEICH_EINLEITUNG = 'Jede Quelle mit denselben Kennzahlen wie im Block «Prognosegüte» — gezählt'
  + ' über die Tage, an denen jede Quelle dieser Tabelle einen Wert hat, in der Reihenfolge der Quellen, nicht nach Rang.'
  + ' Eine Quelle mit wenigen Tagen kürzt nur diese Tabelle. Zeitraum und Stand gelten wie dort eingestellt.'
/** Der Block steht, weil die Prognosequelle der Anlage eine fremde ist — für diesen Stand fehlt ihr aber jeder Wert. */
export const QUELLEN_VERGLEICH_LEER = 'Für diesen Zeitraum und Stand liegt von keiner fremden Quelle eine Prognose für'
  + ' einen Tag mit gemessenem Ertrag vor.'
export const MARKE_QUELLE_DER_ANLAGE = 'Quelle dieser Anlage'
/** K2-5 Punkt 11 — an der Zeile SFML im Stand «Vortag». */
export const SFML_VORTAG_SATZ = 'SFML legt den Wert für morgen am Morgen fest und ändert ihn danach nicht mehr.'

export function seitSatz(datumText: string): string {
  return `Mitschrift seit ${datumText}`
}

/**
 * Die Bedingung der Mitschrift (`prognose_staende.schreibt_mitschrift`: Koordinaten und ein aktiver Erzeuger mit
 * mindestens einem Abruf, `pv_orientation.erzeuger_abrufe`: kWp > 0 — die Ausrichtung fällt ohne Eintrag auf Süd und wird
 * nicht verlangt). Ein Wortlaut für alle Stellen, die sie nennen (Prognosegüte, Quellen-Vergleich, Stände, Stundenvergleich,
 * Aussicht → Heute).
 */
export const MITSCHRIFT_BEDINGUNG = 'Koordinaten und ein aktives PV-Modul oder Balkonkraftwerk mit eingetragener Leistung (kWp)'

/** Was an der Stelle fehlt, an der der Satz steht — `null`: die Stelle zeigt die Quelle ohnehin nie (Block «Prognosegüte»). */
export type NichtGezaehltOrt = 'Zeile' | 'Spalte' | 'Linie' | null

/**
 * Regel F-21 (Stufen-Blatt C4, Gesetzt 5): ein Satz je Grund für die Quellen, die an dieser Anlage nicht gezählt werden.
 * Er nennt die Regel und fordert zu nichts auf — kein «wähle», kein Knopf, kein Sprung. **Die eine Stelle des Wortlauts**
 * für beide Seiten (Auswertungen → Prognose und Aussicht → Heute); `ort` nennt, was an der Stelle fehlt.
 */
export function nichtGezaehltSatz(grund: string, quellen: readonly string[], ort: NichtGezaehltOrt = 'Zeile'): string {
  const namen = quellen.map(quelleName)
  const liste = namen.length > 1 ? `${namen.slice(0, -1).join(', ')} und ${namen[namen.length - 1]}` : namen[0]
  const mehrere = namen.length > 1
  if (grund === 'nicht_gewaehlt') {
    return `${liste} ${mehrere ? 'kommen' : 'kommt'} aus Home Assistant und ${mehrere ? 'gehören' : 'gehört'} zu keiner`
      + ` bestimmten Anlage. eedc zeigt ${mehrere ? 'jede davon' : 'sie'} nur an der Anlage, deren Prognosequelle sie ist.`
  }
  if (grund === 'keine_mitschrift') {
    const folge = ort ? ` Deshalb steht hier keine ${ort}.` : ''
    return `Für ${liste} schreibt eedc an dieser Anlage keine Stände mit — dafür braucht die Anlage ${MITSCHRIFT_BEDINGUNG}.`
      + folge
  }
  return `${liste}: an dieser Anlage nicht gezählt.`
}

// ─── Tage des Zeitraums (Tages-Ist neben der Güte) ──────────────────────────────

export const TAGE_EINLEITUNG = 'Jeder Tag des Zeitraums mit dem gemessenen Ertrag und der Prognose jeder Zeile. «—» beim'
  + ' Ertrag heißt: für den Tag gibt es keinen PV-Messwert. Ein Tag mit 0 kWh zählt wie jeder andere. Ein Tag, für den'
  + ' der PV-Zähler keine Zeile führt, hat keinen PV-Messwert und zählt nicht; den Ausfall nennt der Daten-Checker.'
export const SPALTE_IST = 'Ertrag gemessen'
export const SPALTE_ZAEHLT = 'gezählt'

/** Warum ein Tag nicht unter den gemeinsamen Tagen ist (Grund der Route). */
export const GRUND_TEXT: Record<string, string> = {
  kein_ist: 'kein PV-Messwert',
  ohne_tagesvergleich: 'kein Tagesvergleich (Energie über Mitternacht gebündelt oder Werte verworfen)',
  keine_prognose: 'keine Prognose',
  nicht_in_allen_zeilen: 'nicht jede Zeile der Prognosegüte hat einen Wert',
  pv_randluecke: 'PV-Zähler deckt den Tag nicht ganz',
}
export function grundText(grund: string | null): string {
  if (grund === null) return 'ja'
  return GRUND_TEXT[grund] ?? grund
}

// ─── Nutzen der gelernten Korrektur (K3-4 Punkt 11) ─────────────────────────────

export const NUTZEN_EINLEITUNG = 'Was die gelernte Korrektur bringt: um so viele kWh je Tag lag die korrigierte Prognose im'
  + ' Monat näher am gemessenen Ertrag als die Prognose des Wetterdienstes ohne Korrektur.'
export const NUTZEN_GRUNDMENGE = 'Gezählt sind die Tage des Monats im Zeitraum mit Tagesvergleich, gemessenem Ertrag und'
  + ' beiden Prognosen vom Vortag (mit und ohne Korrektur) — unabhängig vom gewählten Stand und von den Quellen der'
  + ' Tabelle oben.'
export const SPALTE_MONAT = 'Monat'
export const SPALTE_NUTZEN = 'Nutzen je Tag'
export const SPALTE_NUTZEN_TAGE = 'Tage mit beiden Prognosen'

export function monatText(jjjjMm: string): string {
  const [jahr, monat] = jjjjMm.split('-')
  return `${MONAT_NAMEN[Number(monat)] ?? monat} ${jahr}`
}

/** Der Stand des Korrektur-Wächters — er zählt anders als der Nutzen je Monat, deshalb mit eigener Grundmenge. */
export function korrekturAusgesetztSatz(fensterTage: number, tage: number): string {
  return `Die Korrektur ist zurzeit ausgesetzt: in den letzten ${fensterTage} Tagen lag sie im Mittel weiter neben dem`
    + ' gemessenen Ertrag als die Prognose ohne Korrektur; bis auf Weiteres zeigt eedc die Prognose ohne Korrektur.'
    + ` Der Wächter zählt dafür nur Tage mit mehr als 0,5 kWh Ertrag (${mitAnzahl(tage, 'Tag', 'Tage')}).`
}
