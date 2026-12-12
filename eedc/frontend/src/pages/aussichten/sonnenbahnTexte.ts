/**
 * Texte des Blocks «Sonnenbahn und Korrekturprofil» (*Auswertungen → Prognose*, Abschnitt Prognosegüte; C5, Konzept
 * `plans/konzept-sonnenbahn-2026-12-12.md`). Alle Zahlen kommen aus der Antwort der Route `…/sonnenbahn`; hier wird nur
 * formuliert und gezählt, nichts gerechnet.
 */
import type {
  SonnenbahnAntwort, SonnenbahnFeld, SonnenbahnHeuteStunde, SonnenbahnSicht, SonnenbahnStufe, Wetterklasse,
} from '../../api/korrekturprofil'
import { fmtZahl, formatDatum } from '../../lib'

export const SONNENBAHN_TITEL = 'Sonnenbahn und Korrekturprofil'

export type SonnenbahnReiter = SonnenbahnSicht | 'saison'

export const SONNENBAHN_REITER: { key: SonnenbahnReiter; label: string }[] = [
  { key: 'alle', label: 'Alle' },
  { key: 'klar', label: 'Klar' },
  { key: 'diffus', label: 'Diffus' },
  { key: 'wechselhaft', label: 'Wechselhaft' },
  { key: 'saison', label: 'Saison (Monat × Stunde)' },
]

/** Die Stufen der Kaskade, wie eedc sie nachschlägt (`korrekturprofil_lookup`), dazu Rückfall und «ohne». */
export const STUFE_NAME: Record<SonnenbahnStufe, string> = {
  sonnenstand_wetter: 'Sonnenstand × Wetter',
  stunde: 'Monat × Stunde',
  sonnenstand: 'Sonnenstand',
  skalar: 'Skalar des Korrekturprofils',
  rueckfall: 'Lernfaktor',
  ohne: 'ohne Korrektur',
}

const KLASSE_NAME: Record<Wetterklasse, string> = { klar: 'klar', diffus: 'diffus', wechselhaft: 'wechselhaft' }

export const SONNENBAHN_EINLEITUNG =
  'Wo die Sonne über der Anlage steht: Himmelsrichtung von links nach rechts, Höhe über dem Horizont von unten nach '
  + 'oben. Über jeder Stunde von heute steht der Faktor, mit dem eedc diese Stunde rechnet; dahinter die Felder des '
  + 'Korrekturprofils. Ein Faktor unter 1 heißt: in diesen Stunden lieferte die Anlage weniger als die rohe '
  + 'Prognose — warum, sagt das Diagramm nicht.'

export const TABELLE_EINLEITUNG =
  'Je Feld (10° Richtung × 10° Höhe) und Wetterklasse der Korrekturfaktor gemessen ÷ rohe Prognose; die Saison-Sicht '
  + 'zeigt das Profil Monat × Stunde. Blass: gesammelt, wirkt noch nicht (zu wenige Stunden). Nachgeschlagen wird in '
  + 'der Reihenfolge Sonnenstand × Wetter → Monat × Stunde → Sonnenstand → Skalar → Lernfaktor.'

export const LEGENDE_NAMEN: Record<string, string> = {
  heute: 'Bahn heute, volle Stunden',
  vergleich: '21. Juni · 20. März · 21. Dez.',
  horizont: 'Horizontprofil',
  felder: 'Felder des Korrekturprofils',
  faktoren: 'Faktor je Stunde heute',
  sonne: 'Sonne jetzt',
  pv: 'PV-Fläche (Ausrichtung)',
}

/** Name eines Legenden-Eintrags; am Telefon (``kompakt``) trägt «Sonne jetzt» die Uhrzeit, weil die Beschriftung im
 *  Diagramm dort die Stundenzahlen der Bahn überdecken würde. */
export function legendenName(v: string, kompakt: boolean, a: SonnenbahnAntwort): string {
  if (v === 'sonne' && kompakt && a.sonne_jetzt) return `${LEGENDE_NAMEN.sonne} (${a.sonne_jetzt.zeit} Uhr)`
  return LEGENDE_NAMEN[v] ?? v
}

export const FARBE_UNTER = 'unter 1: weniger als die rohe Prognose'
export const FARBE_UM = 'um 1'
export const FARBE_UEBER = 'über 1: mehr'
export const FARBE_SCHRAFFUR = 'Feld gesammelt, wirkt noch nicht'

export const BAHN_NAME: Record<string, string> = { sommer: '21. Juni', tagundnacht: '20. März', winter: '21. Dezember' }

export const OHNE_KOORDINATEN =
  'Für die Sonnenbahn braucht die Anlage Koordinaten: Einstellungen → Stammdaten → Anlage, Felder '
  + '«Breitengrad (Latitude)» und «Längengrad (Longitude)».'

export const SAISON_IM_DIAGRAMM =
  'Die Stufe «Monat × Stunde» hat keinen Ort am Himmel: im Diagramm steht sie als Faktor über den Stunden von heute, '
  + 'die ganze Tafel unter «Tabelle».'

export const LADE_TEXT = 'Lade Sonnenbahn…'

const stunden = (n: number) => `${n} ${n === 1 ? 'Stunde' : 'Stunden'}`
const f2 = (x: number | null | undefined) => fmtZahl(x, 2)

export function reiterText(key: SonnenbahnReiter, label: string, a: SonnenbahnAntwort | null): string {
  if (key === 'saison' || !a) return label
  const n = a.felder_zaehlung?.[key]?.gesamt ?? 0
  return n > 0 ? `${label} · ${n}` : label
}

function anzahlText(s: SonnenbahnHeuteStunde): string {
  if (s.anzahl == null) return ''
  return s.stufe === 'skalar' ? ` · ${s.anzahl} Tage` : ` · ${stunden(s.anzahl)}`
}

function grenzeText(an: 'oben' | 'unten' | null): string {
  if (an === 'oben') return ' (Obergrenze erreicht)'
  if (an === 'unten') return ' (Untergrenze erreicht)'
  return ''
}

/** Tooltip einer Stunde von heute (Pille bzw. Punkt am Telefon). */
export function stundeTitel(s: SonnenbahnHeuteStunde, ausgesetzt: boolean): string {
  const klasse = s.klasse && s.stufe === 'sonnenstand_wetter' ? `, ${KLASSE_NAME[s.klasse]}` : ''
  const basis = `${s.von}–${s.bis} Uhr: eedc rechnet ×${f2(s.faktor)}`
  const stufe = ` · Stufe «${STUFE_NAME[s.stufe] ?? s.stufe}${klasse}»${anzahlText(s)}`
  if (ausgesetzt) {
    return `${basis} — die Korrektur ist ausgesetzt${stufe} ergäbe ×${f2(s.faktor_kaskade)}${grenzeText(s.an_grenze)}`
  }
  return `${basis}${grenzeText(s.an_grenze)}${stufe}`
}

/** Tooltip eines Felds. `grenzen` aus der Antwort. */
export function feldTitel(f: SonnenbahnFeld, grenzen: SonnenbahnAntwort['grenzen']): string {
  const an = f.faktor != null && grenzen.faktor_max != null && f.faktor >= grenzen.faktor_max ? 'oben'
    : f.faktor != null && grenzen.faktor_min != null && f.faktor <= grenzen.faktor_min ? 'unten' : null
  const wirkt = f.wirkt ? 'wirkt' : `wirkt ab ${stunden(f.schwelle)}, noch nicht`
  return `Richtung ${f.az_bin}–${f.az_bin_bis}°, Höhe ${f.hoehe}–${f.hoehe_bis}°: ×${f2(f.faktor)}${grenzeText(an)}`
    + ` · ${stunden(f.stunden)} · ${wirkt}`
}

export function sonneTitel(s: NonNullable<SonnenbahnAntwort['sonne_jetzt']>): string {
  return `Sonne jetzt (${s.zeit} Uhr): ${s.richtung}, ${fmtZahl(s.az % 360, 0)}°, Höhe ${fmtZahl(s.hoehe, 1)}°`
}

export function pvTitel(p: SonnenbahnAntwort['pv'][number]): string {
  return `PV-Fläche ${p.richtung}: ` + p.flaechen
    .map((f) => `${fmtZahl(f.kwp, 1)} kWp, ${fmtZahl(f.neigung, 0)}° Neigung${f.typ === 'balkonkraftwerk' ? ' (Balkonkraftwerk)' : ''}`)
    .join(' · ')
}

export function pvZeile(f: { kwp: number; neigung: number }, kompakt: boolean): string {
  return kompakt ? `${fmtZahl(f.kwp, 1)} kWp` : `${fmtZahl(f.kwp, 1)} kWp · ${fmtZahl(f.neigung, 0)}°`
}

export function horizontTitel(h: NonNullable<SonnenbahnAntwort['horizont']>): string {
  return `Horizontprofil: ${h.anzahl} Punkte im Abstand von ${fmtZahl(h.schrittweite, 1)}°, ${fmtZahl(h.min, 1)}° bis ${fmtZahl(h.max, 1)}°`
}

function stufenSatz(a: SonnenbahnAntwort): string {
  if (!a.prognose_heute) return 'Für heute liegt keine Prognose vor — ohne sie gibt es keinen Faktor je Stunde.'
  const teile = a.stufen_zaehlung.filter((z) => z.stufe !== 'ohne')
  if (teile.length === 0) return 'Heute rechnet eedc ohne Korrektur (noch keine Felder gelernt, kein Lernfaktor).'
  const ohne = a.stufen_zaehlung.find((z) => z.stufe === 'ohne')
  const liste = teile.map((z) => `in ${stunden(z.stunden)} mit der Stufe «${STUFE_NAME[z.stufe] ?? z.stufe}»`)
  if (ohne) liste.push(`in ${stunden(ohne.stunden)} ohne Korrektur`)
  const ende = a.korrektur_ausgesetzt ? ' — die Korrektur ist ausgesetzt, gerechnet wird mit 1,00.' : '.'
  return `Heute rechnet eedc ${liste.join(', ')}${ende}`
}

/** Die Sätze unter dem Diagramm (bzw. der Tabelle). */
export function sonnenbahnSaetze(a: SonnenbahnAntwort, reiter: SonnenbahnReiter, diagramm: boolean): string[] {
  const t = [stufenSatz(a)]
  if (reiter === 'saison') {
    if (diagramm) t.push(SAISON_IM_DIAGRAMM)
  } else {
    const z = a.felder_zaehlung[reiter]
    const name = SONNENBAHN_REITER.find((r) => r.key === reiter)?.label ?? reiter
    t.push(z && z.gesamt > 0 ? `Felder «${name}»: ${z.gesamt}, davon wirken ${z.wirken}.` : 'Keine Felder in dieser Auswahl.')
  }
  if (a.winter_nahe_heute) {
    const hoch = (art: string) => a.bahnen.find((b) => b.art === art)?.hoechst_hoehe
    t.push(`Die Bahn vom 21. Dezember liegt fast unter der von heute (höchstens ${fmtZahl(hoch('winter'), 1)}° gegen `
      + `${fmtZahl(hoch('heute'), 1)}°).`)
  }
  if (!a.horizont) t.push('Kein Horizontprofil geladen — Einstellungen → Stammdaten → Solarprognose, Abschnitt «Horizontprofil».')
  if (a.sonne_jetzt && !a.sonne_jetzt.ueber_horizont) t.push(`Sonne jetzt (${a.sonne_jetzt.zeit} Uhr) unter dem Horizont.`)
  if (a.ausrichtung_fehlt) t.push('Eine PV-Fläche hat keine gepflegte Ausrichtung — eedc rechnet sie mit Süd, ein Dreieck fehlt.')
  return t
}

export function standText(a: SonnenbahnAntwort): string {
  const hz = a.horizont
    ? `${a.horizont.anzahl} Punkte, ${fmtZahl(a.horizont.min, 1)}–${fmtZahl(a.horizont.max, 1)}°`
    : 'keiner'
  return `Felder aus ${a.felder_tage ?? 0} Tagen · Bahnen für den ${formatDatum(a.datum)} · Horizont: ${hz}`
}
