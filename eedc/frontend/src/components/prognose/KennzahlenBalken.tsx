/**
 * Kennzahlen als Balkenfelder — Ansicht «Diagramm» der Blöcke «Prognosegüte» und «Quellen-Vergleich» (*Auswertungen →
 * Prognose*; «App: Prognose-Seiten», fünfte Stufe «Abnahme», Go Gernot 12.12.2026). Ein Bauteil für beide Blöcke; die
 * Tabelle (`GueteTeile.tsx::KennzahlenTabelle`) bleibt die Ansicht «Tabelle», unverändert.
 *
 * Je Spalte der Tabelle ein Feld (Tagesfehler, Schieflage, Fehler ÷ Ertrag, Treffer), je Zeile ein Balken in der Farbe der
 * Quelle, Vergleichszeilen («wie gestern», Monatsmittel) grau; der Wert steht als Text an jedem Balken, so wie in der
 * Tabelle (Treffer mit der Zahl der Tage). Die Schieflage läuft von der Null nach links («zu wenig erwartet», Mittel von
 * Prognose − Ist unter 0) und nach rechts («zu viel erwartet», über 0) — Vorzeichen aus
 * `core/berechnungen/prognose_genauigkeit.py::guete_kennzahlen` (`schieflage_kwh` = Mittel von P − I, + = zu hoch).
 * **Der Baustein rechnet nichts**: jeder Wert ist ein Feld der Route «guete»; die Balkenlänge (Wert relativ zum größten
 * Betrag seiner Spalte) ist Darstellung. Ab `lg` stehen die vier Felder nebeneinander mit einer Namensspalte, darunter
 * untereinander (am Telefon eines unter dem anderen, je Feld mit den Namen).
 */
import type { ReactNode } from 'react'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { KENNZAHLEN_BALKEN_FARBEN } from '../../lib'
import {
  SPALTE_TAGESFEHLER, SPALTE_SCHIEFLAGE, SPALTE_FEHLER_JE_ERTRAG, SPALTE_TREFFER,
  TIPP_TAGESFEHLER, TIPP_SCHIEFLAGE, TIPP_FEHLER_JE_ERTRAG, TIPP_TREFFER,
  SCHIEFLAGE_LINKS, SCHIEFLAGE_RECHTS,
} from './gueteTexte'

export type KennzahlFeld = 'tagesfehler' | 'schieflage' | 'fehler_je_ertrag' | 'treffer'

/** Eine Zeile der Balkenfelder: Name, Farbe, je Feld der Wert der Antwort (für die Länge) und sein Text (wie in der Tabelle). */
export interface BalkenZeile {
  schluessel: string
  name: ReactNode
  zusatz?: ReactNode
  /** Text-Klasse des Namens (Quellenfarbe oder grau). */
  klasse: string
  /** bg-Klasse des Balkens (Quellenfarbe oder grau für Vergleichszeilen). */
  balken: string
  werte: Record<KennzahlFeld, number | null>
  texte: Record<KennzahlFeld, string>
}

const FELDER: { feld: KennzahlFeld; titel: string; tipp: string }[] = [
  { feld: 'tagesfehler', titel: SPALTE_TAGESFEHLER, tipp: TIPP_TAGESFEHLER },
  { feld: 'schieflage', titel: SPALTE_SCHIEFLAGE, tipp: TIPP_SCHIEFLAGE },
  { feld: 'fehler_je_ertrag', titel: SPALTE_FEHLER_JE_ERTRAG, tipp: TIPP_FEHLER_JE_ERTRAG },
  { feld: 'treffer', titel: SPALTE_TREFFER, tipp: TIPP_TREFFER },
]

/** Breite eines Balkens in Prozent seiner Spur: der Betrag relativ zum größten Betrag der Spalte (Darstellung). */
function breite(wert: number, groesster: number): string {
  return `${groesster > 0 ? (Math.abs(wert) / groesster) * 100 : 0}%`
}

/** Die volle Spur: «Treffer» ist ein Anteil der Tage — volle Spur = 100 %, sonst sähe der beste Wert wie «jeder Tag» aus
 *  (Bild 12.12.2026: 57 % füllte die Spur). Die übrigen Felder: der größte Betrag der Spalte. */
function groessterBetrag(zeilen: BalkenZeile[], feld: KennzahlFeld): number {
  if (feld === 'treffer') return 100
  return Math.max(0, ...zeilen.map((z) => Math.abs(z.werte[feld] ?? 0)))
}

const SPUR = `relative h-3 flex-1 min-w-[2rem] overflow-hidden rounded-sm ${KENNZAHLEN_BALKEN_FARBEN.spur}`
/** Ab `lg` (Zeilen nebeneinander) bricht der Wert nie um: «100 % (90 T.)» braucht mehr als `w-20` (Bild 12.12.2026:
 *  «100 % (30» / «T.)»); die Kästen unter `lg` behalten `w-20`. */
const WERT = 'w-20 lg:w-24 lg:whitespace-nowrap shrink-0 text-right text-xs tabular-nums text-gray-700 dark:text-gray-200'

function Balken({ zeile, feld, groesster }: { zeile: BalkenZeile; feld: KennzahlFeld; groesster: number }) {
  const wert = zeile.werte[feld]
  const text = <span className={WERT} data-feld={feld}>{zeile.texte[feld]}</span>
  if (feld === 'schieflage') {
    // Von der Null aus: links «zu wenig erwartet» (P − I im Mittel unter 0), rechts «zu viel erwartet».
    return (
      <div className="flex items-center gap-2">
        <div className="flex h-3 flex-1 min-w-[2rem] items-stretch" aria-hidden="true">
          <div className={`relative flex flex-1 justify-end overflow-hidden rounded-l-sm ${KENNZAHLEN_BALKEN_FARBEN.spur}`}>
            {wert !== null && wert < 0 && <div className={`h-full ${zeile.balken}`} style={{ width: breite(wert, groesster) }} />}
          </div>
          <div className={`w-px ${KENNZAHLEN_BALKEN_FARBEN.null}`} />
          <div className={`relative flex flex-1 overflow-hidden rounded-r-sm ${KENNZAHLEN_BALKEN_FARBEN.spur}`}>
            {wert !== null && wert > 0 && <div className={`h-full ${zeile.balken}`} style={{ width: breite(wert, groesster) }} />}
          </div>
        </div>
        {text}
      </div>
    )
  }
  return (
    <div className="flex items-center gap-2">
      <div className={SPUR} aria-hidden="true">
        {wert !== null && <div className={`h-full ${zeile.balken}`} style={{ width: breite(wert, groesster) }} />}
      </div>
      {text}
    </div>
  )
}

function FeldTitel({ titel, tipp }: { titel: string; tipp: string }) {
  return (
    <SimpleTooltip text={tipp}>
      <span className="text-xs font-medium text-gray-500 dark:text-gray-400">{titel}</span>
    </SimpleTooltip>
  )
}

function SchieflageRichtung() {
  return (
    <div className="flex pr-[5.5rem] lg:pr-[6.5rem] text-[10px] text-gray-500 dark:text-gray-400">
      <span className="flex-1">{SCHIEFLAGE_LINKS}</span>
      <span className="flex-1 text-right">{SCHIEFLAGE_RECHTS}</span>
    </div>
  )
}

function Name({ zeile }: { zeile: BalkenZeile }) {
  return (
    <div className="min-w-0 text-sm">
      <span className={zeile.klasse}>{zeile.name}</span>
      {zeile.zusatz && <span className="ml-2 text-xs text-gray-500 dark:text-gray-400">{zeile.zusatz}</span>}
    </div>
  )
}

export function KennzahlenBalken({ zeilen, kopf }: { zeilen: BalkenZeile[]; kopf: string }) {
  const groesster = Object.fromEntries(FELDER.map(({ feld }) => [feld, groessterBetrag(zeilen, feld)])) as Record<KennzahlFeld, number>
  return (
    <div data-testid="kennzahlen-balken">
      {/* Ab lg: eine Namensspalte, die vier Felder nebeneinander. */}
      <div className="hidden lg:grid grid-cols-[minmax(8rem,14rem)_repeat(4,minmax(0,1fr))] items-center gap-x-6 gap-y-2">
        <span className="text-xs font-medium text-gray-500 dark:text-gray-400">{kopf}</span>
        {FELDER.map(({ feld, titel, tipp }) => <FeldTitel key={feld} titel={titel} tipp={tipp} />)}
        {zeilen.map((z) => (
          <div key={z.schluessel} className="contents" data-zeile={z.schluessel}>
            <Name zeile={z} />
            {FELDER.map(({ feld }) => <Balken key={feld} zeile={z} feld={feld} groesster={groesster[feld]} />)}
          </div>
        ))}
        <span />
        <span />
        <SchieflageRichtung />
      </div>
      {/* Unter lg: je Feld ein Kasten mit den Namen — am Telefon untereinander. */}
      <div className="grid gap-3 sm:grid-cols-2 lg:hidden">
        {FELDER.map(({ feld, titel, tipp }) => (
          <div key={feld} className="space-y-2 rounded-lg border border-gray-100 p-3 dark:border-gray-700" data-feld-kasten={feld}>
            <FeldTitel titel={titel} tipp={tipp} />
            {zeilen.map((z) => (
              <div key={z.schluessel} className="space-y-0.5">
                <Name zeile={z} />
                <Balken zeile={z} feld={feld} groesster={groesster[feld]} />
              </div>
            ))}
            {feld === 'schieflage' && <SchieflageRichtung />}
          </div>
        ))}
      </div>
    </div>
  )
}
