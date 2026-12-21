/**
 * TagWerteTabelle — Stundenwerte-Tabelle eines Tages (24 Zeilen, Σ = kWh/Tag).
 *
 * Aus der IST-„Tagesdetail"-Sicht (`pages/auswertung/EnergieprofilTab.tsx`)
 * extrahiert (hieß dort `TagesdetailTabelle`), damit Cockpit/Tag (v4) und die
 * IST-Seite EINE Code-Wahrheit teilen (Konvergenz). Spalten-Picker (localStorage),
 * Sortierung, CSV-Export, Summenzeile. Reine Darstellung aus `StundenWert[]`.
 */
import { useState, useEffect, useMemo, useCallback, useRef } from 'react'
import { ChevronUp, ChevronDown, ChevronsUpDown, Columns } from 'lucide-react'
import { Card, Button, CsvExportButton, Table, TableHead, TableBody, TableFoot } from '../ui'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { exportToCSV } from '../../utils/export'
import type { StundenWert, SerieInfo } from '../../api/energie_profil'
import { HerkunftZeile } from '../blocks'
import { unvollstaendigHerkunft } from '../../lib/prognoseHinweise'
import { fmtZahl } from '../../lib/einheiten'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { stundenBereich, stundenZahl } from '../../lib/stundenBereich'

function round2(v: number): number {
  return Math.round(v * 100) / 100
}

/** Schlüssel der Senken, die `berechneHausverbrauch` abzieht. */
export type SenkenKey = 'waermepumpe_kw' | 'wallbox_kw' | string

/**
 * Welche Senken hat dieser Tag **überhaupt** erfasst?
 *
 * Dieselbe Idee wie `TagesBilanz.*_erfasst` eine Ebene tiefer: *True, sobald EINE
 * Stunde einen Wert trug.* Damit wird trennbar, was am Einzelwert nicht trennbar
 * ist — ein `null` heißt „Gerät gibt es nicht" (nirgends am Tag ein Wert) **oder**
 * „diese Stunde wurde nicht gemessen" (andere Stunden haben Werte). Nur der
 * zweite Fall ist eine Lücke.
 *
 * ⭐ Für die Extra-Senken beantwortet es schon der Vertrag: `serien` wird vom
 * Backend nur befüllt, wenn die Komponente am Tag etwas beigetragen hat
 * (`live_tagesverlauf_service.py`, `if any("…" in p["werte"] …)`). Für die beiden
 * **dedizierten** Felder `waermepumpe_kw`/`wallbox_kw` gibt es keine solche
 * Deklaration — deshalb diese Erhebung über den Tag.
 */
export function erfassteSenken(daten: StundenWert[], extraVerbraucher: SerieInfo[]): Set<SenkenKey> {
  const erfasst = new Set<SenkenKey>()
  if (daten.some((s) => s.waermepumpe_kw != null)) erfasst.add('waermepumpe_kw')
  if (daten.some((s) => s.wallbox_kw != null)) erfasst.add('wallbox_kw')
  for (const es of extraVerbraucher) {
    if (daten.some((s) => s.komponenten?.[es.key] != null)) erfasst.add(es.key)
  }
  return erfasst
}

/**
 * Restverbrauch einer Stunde (bis 03.10.2026 „Hausverbrauch", N-603) = Gesamtverbrauch − Wärmepumpe − Wallbox − sonstige Senken.
 *
 * Eine **Differenz**: fehlt ihr Ausgangswert, ist sie nicht bestimmbar und die Zelle
 * bleibt leer („—"), statt eine Zahl zu behaupten
 * (`docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md` §3 — Differenz ⇒ unterdrücken).
 *
 * Das Backend liefert `verbrauch_kw` bewusst als `null`, solange die Bilanz
 * PV/Einspeisung/Netzbezug nicht vollständig hat (`snapshot/aggregator.py`,
 * `lts_aggregator.py`: „nur wenn pv und einsp und bez"). Der Client machte daraus per
 * `?? 0` eine **0,00** — direkt neben der Spalte „Gesamtverbrauch", die denselben
 * fehlenden Wert als „—" zeigt. Genau dieser Riss war der Befund (PN Rainer 89905).
 *
 * ⭐ **N-95 (29.08.2026): jetzt gelten auch die SUBTRAHENDEN.** §3 Regel 1 wörtlich:
 * *„Eine Differenz erbt die Unvollständigkeit jedes Summanden."* Fehlt einer Senke,
 * die dieser Tag sonst erfasst, der Wert dieser Stunde, dann ist der Hausverbrauch
 * um genau diesen Betrag **zu hoch** — und sah bisher gültig aus. Der Fund nannte
 * das nicht trennbar; trennbar wird es über `erfassteSenken` (s. dort).
 *
 * `erfasst` leer = „keine Senke ist als erfasst bekannt" ⇒ keine Unterdrückung.
 * Das ist die ehrliche Bedeutung eines leeren Sets, kein Rückfall: wer den Tag
 * nicht kennt, kann eine Lücke nicht von einer fehlenden Komponente unterscheiden.
 */
export function berechneHausverbrauch(
  s: StundenWert,
  extraVerbraucher: SerieInfo[],
  erfasst: Set<SenkenKey> = new Set(),
): number | null {
  if (s.verbrauch_kw == null) return null
  if (erfasst.has('waermepumpe_kw') && s.waermepumpe_kw == null) return null
  if (erfasst.has('wallbox_kw') && s.wallbox_kw == null) return null
  let vbrS = 0
  for (const es of extraVerbraucher) {
    const roh = s.komponenten?.[es.key]
    if (roh == null) {
      if (erfasst.has(es.key)) return null
      continue
    }
    vbrS += Math.abs(Math.min(0, roh))
  }
  return round2(Math.max(0, s.verbrauch_kw - (s.waermepumpe_kw ?? 0) - (s.wallbox_kw ?? 0) - vbrS))
}

/**
 * «Verfügbare Energie» einer Stunde = PV + Batterie-Entladung + sonstige Erzeuger — eine **Summe**.
 *
 * Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 6: trägt **kein** Summand der Stunde einen Wert, hat die Zelle
 * keinen Wert («—»), keine 0. Trägt mindestens einer einen, steht die Summe der vorhandenen — ohne Marke je Stunde: die
 * Menge einer Stunde ohne Zeile steht am Messpunkt der Rückkehr (Nr. 3), sie fehlt nicht. Eine Batterie-Stunde mit
 * Ladung (negativ) ist ein Wert mit Entladung 0; eine gemessene 0 bleibt 0.
 *
 * Bis 21.12.2026 rechnete die Spalte `(pv ?? 0) + max(0, batterie ?? 0) + …` und zeigte «0,00» in jeder Stunde, in
 * der PV und Batterie «—» waren (Lab, PV-Zähler ohne Nachtzeilen).
 */
export function verfuegbareEnergie(s: StundenWert, extraErzeuger: SerieInfo[]): number | null {
  const entladung = s.batterie_kw == null ? null : Math.max(0, s.batterie_kw)
  const erzeuger = extraErzeuger.map((es) => {
    const roh = s.komponenten?.[es.key]
    return roh == null ? null : Math.max(0, roh)
  })
  const vorhanden = [s.pv_kw, entladung, ...erzeuger].filter((v): v is number => v != null)
  if (vorhanden.length === 0) return null
  return round2(vorhanden.reduce((a, v) => a + v, 0))
}

/**
 * Text einer Zahl in Zelle und Σ-Zeile — ein negativer Rest, der auf die Stellen gerundet 0 ist, steht als «0,00»,
 * nicht als «-0,00» (Lab 21.12.2026, Batterie-Spalte). Jede andere Zahl unverändert.
 */
export function zellenText(v: number, dec: number): string {
  const text = v.toLocaleString('de-DE', { minimumFractionDigits: dec, maximumFractionDigits: dec })
  return /^-0(,0*)?$/.test(text) ? text.slice(1) : text
}

/**
 * Dieselbe Regel für die CSV-Zelle: Maschinenformat (Punkt, keine Tausender), ein negativer Rest, der auf die Stellen
 * gerundet 0 ist, ohne Minus — bis 21.12.2026 stand er dort als «-0.00», in der Tabelle als «0,00».
 */
export function csvZahl(v: number, dec: number): string {
  const text = v.toFixed(dec) /* de-de-allow: CSV-Zellenwert (maschinenlesbar, kein Display) */
  return /^-0(\.0*)?$/.test(text) ? text.slice(1) : text
}

/**
 * Rohwert einer Komponenten-Serie → **Anzeigewert** für Tabelle, Σ-Zeile und CSV.
 *
 * **Der Befund (N-261).** `TagesEnergieProfil.komponenten` trägt die Vorzeichen-
 * Konvention des **Tagesverlauf-Diagramms**: Quellen nach oben, Senken nach
 * unten, deshalb bekommt jede Senke ein Minus
 * (`live_tagesverlauf_service.py`, `seite === 'senke'` ⇒ `-abs(...)`). Für ein
 * gestapeltes Diagramm ist das richtig. Die Stundentabelle gibt dieselben Werte
 * jedoch **roh** aus — und dort behauptet ein Minus „so viel wurde *nicht*
 * verbraucht". Gemeldet hat es rapahl, ohne es als Fehler zu benennen: Sein
 * Heizstab stand mit **−3,14 / −2,45**, Σ **−5,59 kWh** in der Spalte.
 *
 * Betroffen ist ausschließlich, was **aus `komponenten` kommt** — an der
 * dev-Box gemessen: `sonstige_12` 355 negative Stunden, `waermepumpe_4` 2838,
 * `wallbox_3/5` je 336, während jede Quelle ausnahmslos positiv steht. Die
 * eigenen Spalten (`waermepumpe_kw`, `wallbox_kw`, `verbrauch_kw`) kommen aus
 * dem Zähler-Pfad und waren nie betroffen.
 *
 * ⚠ **`bidirektional` behält sein Vorzeichen** — genau wie die Batterie-Spalte
 * daneben: dort *ist* die Richtung die Aussage (Laden gegen Entladen).
 *
 * ⚠ **Diese Funktion fasst die Arithmetik NICHT an.** `berechneHausverbrauch`
 * oben liest die Rohwerte direkt aus `StundenWert.komponenten` und braucht das
 * Minus (`Math.abs(Math.min(0, …))`). Wer beides zusammenlegt, zieht die
 * Sonstiges-Verbraucher zweimal ab.
 */
export function alsAnzeigewert(roh: number | null | undefined, seite: string): number | null {
  if (roh == null) return null
  return seite === 'senke' ? Math.abs(roh) : roh
}

/**
 * Zählerlücken wie HA (R2): wie viele **reale** Stunden trägt diese Zeile?
 *
 * Fehlt in Home Assistant eine Stundenzeile, zeigt HA die Energie der Lücke in
 * der ersten Stunde danach — eedc legt genau das ab und schreibt die Spanne in
 * `spannen`. Die Tabelle beschriftet eine solche Zeile („enthält n Stunden"),
 * damit sie nicht als Spitze gelesen wird. 1 = die Zeile trägt ihre Stunde.
 */
export function spanneDerZeile(s: StundenWert | undefined): number {
  const werte = Object.values(s?.spannen ?? {}).filter((n): n is number => typeof n === 'number')
  return werte.length ? Math.max(1, ...werte) : 1
}

/**
 * Erfassungs-Stillstand (N-799): der Server markiert die Stunden, in denen die
 * ganze Erfassung stand, mit Spanne 0 — die Zeile trägt keine eigene Menge,
 * ihre Energie steht in der Zeile, in der die Erfassung wieder einsetzte (die
 * trägt die Spanne n > 1). Der Client liest nur die Marke, er rechnet nichts.
 */
export function zeileOhneEigeneMenge(s: StundenWert | undefined): boolean {
  return Object.values(s?.spannen ?? {}).some((n) => n === 0)
}

/** Tooltip der Zeile, die die Energie mehrerer Stunden trägt — neutral für Lücke und Stillstand. */
export const TEXT_ZEILE_ENTHAELT = (n: number) =>
  `Diese Zeile enthält ${n} Stunden: Home Assistant hat die Energie dieser Stunden erst hier eingetragen — `
  + 'nach einer Lücke oder einem Stillstand der Erfassung, wie im HA-Energie-Dashboard.'

/** Tooltip einer Stunde ohne eigene Menge (Spanne 0). */
export const TEXT_ZEILE_SPAETER =
  'Für diese Stunde hat Home Assistant keine eigene Menge erfasst — die Erfassung stand. Die Energie steht in der '
  + 'Zeile, in der sie wieder einsetzte, wie im HA-Energie-Dashboard.'

/**
 * Σ-Zeile „Gesamtverbrauch" = **der Tageswert vom Server** (R7, Vorlage §2).
 *
 * Der Tag rechnet seinen Verbrauch nach der HA-Formel (PV + Netz + Entladung −
 * Einspeisung − Ladung) — auch dann, wenn einzelne Stunden keinen
 * Stundenverbrauch tragen (verschiedene Spannen, R6). Die Summe der
 * Stundenzellen wäre dort zu niedrig. `undefined` = der Aufrufer kennt den
 * Tageswert nicht ⇒ die Stundensumme wie bisher; `null` = der Server sagt
 * „nicht bildbar" (Total-Fall) ⇒ „—".
 */
export function summeVerbrauchTag(
  stundenSumme: number | null,
  serverGesamtverbrauch: number | null | undefined,
): number | null {
  return serverGesamtverbrauch === undefined ? stundenSumme : serverGesamtverbrauch
}

/** Achsen, die in „Verfügbare Energie" eingehen (PV + Batterie-Entladung). */
const ACHSEN_VERFUEGBAR: Record<string, string> = { pv: 'PV', batterie: 'Batterie' }

/**
 * Hinweis „Verfügbare Energie" (N-94) — **nur noch, wenn der Tag etwas verworfen
 * hat** (R4, Vorlage §2). Eine fehlende Stunde allein macht die Summe nicht
 * mehr zu niedrig: ihre Energie steht in der nächsten Stunde, wie im
 * HA-Dashboard. Zu niedrig ist die Summe nur, wo eedc eine unplausible Menge
 * verworfen hat (Deckel oder Zähler-Rücksprung).
 */
export function verworfenHerkunft(verworfen: Record<string, number> | null | undefined) {
  const teile = Object.entries(verworfen ?? {})
    .filter(([achse, kwh]) => achse in ACHSEN_VERFUEGBAR && kwh > 0)
    .map(([achse, kwh]) => `${ACHSEN_VERFUEGBAR[achse]} ${fmtZahl(kwh, 1)} kWh`)
  if (teile.length === 0) return undefined
  return unvollstaendigHerkunft(
    [
      `An diesem Tag hat eedc eine unplausible Zählermenge verworfen (${teile.join(', ')}) — `
      + 'einen Sprung oder Rücksprung, den keine Anlage erzeugen kann. Die Summe '
      + '„Verfügbare Energie" enthält ihn nicht und ist deshalb zu niedrig.',
    ],
    'Verfügbare Energie',
  )
}

type TdGroup = 'erzeugung' | 'netz' | 'verbrauch' | 'bilanz' | 'qualitaet'

interface TdColDef {
  key: string
  label: string
  unit: string
  group: TdGroup
  decimals: number
  isSum: boolean        // kW × 1h = kWh in Summenzeile
  defaultVisible: boolean
  calc?: boolean        // berechnete Spalte (kein direktes StundenWert-Feld)
  /** Definition im Spaltenkopf-Tooltip (N-603 „jede Zahl trägt ihre Formel") — eine Begriffsdefinition, keine
   *  Rechnung mit eingesetzten Werten (die stehen je Zelle in der Zeile selbst). */
  definition?: string
}

const TD_COLUMNS: TdColDef[] = [
  // Erzeugung
  { key: 'gesamterzeugung', label: 'Verfügbare Energie', unit: 'kW', group: 'erzeugung', decimals: 2, isSum: true,  defaultVisible: true,  calc: true  },
  { key: 'pv_kw',           label: 'PV',              unit: 'kW', group: 'erzeugung', decimals: 2, isSum: true,  defaultVisible: true                },
  { key: 'batterie_kw',     label: 'Batterie',        unit: 'kW', group: 'erzeugung', decimals: 2, isSum: true,  defaultVisible: true                },
  // Netz
  { key: 'netzbezug_kw',   label: 'Netzbezug',       unit: 'kW', group: 'netz',      decimals: 2, isSum: true,  defaultVisible: true                },
  { key: 'einspeisung_kw', label: 'Einspeisung',     unit: 'kW', group: 'netz',      decimals: 2, isSum: true,  defaultVisible: false               },
  // Verbrauch
  { key: 'verbrauch_kw',   label: 'Gesamtverbrauch', unit: 'kW', group: 'verbrauch', decimals: 2, isSum: true,  defaultVisible: true,
    // Teil 2u: die Stunde rechnet die Formel des Hauses (Ladung abgezogen, je Stunde nicht unter 0) — mit Netzladung des
    // Speichers ist das nicht Eigenverbrauch + Netzbezug.
    definition: 'Gesamtverbrauch = PV + Netzbezug + Batterie-Entladung − Einspeisung − Batterie-Ladung, je Stunde nicht unter 0' },
  // N-603 (03.10.2026): hieß „Hausverbrauch" — dasselbe Wort stand in der Live-Kachel für den GESAMTverbrauch.
  // Der Schlüssel bleibt (gespeicherte Spaltenauswahl).
  { key: 'hausverbrauch',  label: 'Restverbrauch',   unit: 'kW', group: 'verbrauch', decimals: 2, isSum: true,  defaultVisible: true,  calc: true,
    definition: 'Restverbrauch = Gesamtverbrauch − Wärmepumpe − Wallbox − sonstige erfasste Verbraucher' },
  { key: 'waermepumpe_kw', label: 'Wärmepumpe',      unit: 'kW', group: 'verbrauch', decimals: 2, isSum: true,  defaultVisible: true                },
  { key: 'wp_starts_anzahl', label: 'WP-Starts',     unit: '',   group: 'verbrauch', decimals: 0, isSum: true,  defaultVisible: false               },
  { key: 'wp_betriebsstunden', label: 'WP-Betriebsstd.', unit: 'h', group: 'verbrauch', decimals: 2, isSum: true, defaultVisible: false             },
  { key: 'wallbox_kw',     label: 'Wallbox',         unit: 'kW', group: 'verbrauch', decimals: 2, isSum: true,  defaultVisible: true                },
  // Bilanz
  { key: 'ueberschuss_kw', label: 'Überschuss',      unit: 'kW', group: 'bilanz',    decimals: 2, isSum: true,  defaultVisible: false               },
  { key: 'defizit_kw',     label: 'Defizit',         unit: 'kW', group: 'bilanz',    decimals: 2, isSum: true,  defaultVisible: false               },
  // Qualität
  { key: 'soc_prozent',        label: 'SoC',         unit: '%',    group: 'qualitaet', decimals: 1, isSum: false, defaultVisible: false             },
  { key: 'temperatur_c',       label: 'Temperatur',  unit: '°C',   group: 'qualitaet', decimals: 1, isSum: false, defaultVisible: false             },
  { key: 'globalstrahlung_wm2',label: 'Strahlung',   unit: 'W/m²', group: 'qualitaet', decimals: 0, isSum: false, defaultVisible: false             },
]

/**
 * Welche der **festen** Spalten bietet dieser Tag an?
 *
 * `waermepumpe_kw` und `wallbox_kw` sind die einzigen Gerätespalten mit
 * `defaultVisible: true` — jedes andere Gerät reist als `extraSerien` an und
 * erscheint nur, wenn das Backend es für den Tag liefert. JayJayX (simon42
 * T89667 #307/#309, 08.09.2026) besitzt weder das eine noch das andere und
 * bekam beide trotzdem zu sehen, im Diagramm wie in dieser Tabelle.
 *
 * ⛔ Die Spalte fällt auch aus dem **Picker** — eine anwählbare Spalte, die
 * danach leer bliebe, ist dieselbe Frage aus einer anderen Richtung.
 *
 * Rein (statt inline im `useMemo`), damit die Regel ohne DOM prüfbar ist: diese
 * Komponente lässt sich in jsdom nicht rendern, auch unverändert nicht — die
 * bestehenden Proben dieser Datei prüfen deshalb ausschließlich reine
 * Funktionen. Gemessen am 09.09.2026.
 */
export function angeboteneSpalten(senkenErfasst: Set<SenkenKey>): TdColDef[] {
  return TD_COLUMNS.filter(
    c => (c.key !== 'waermepumpe_kw' && c.key !== 'wallbox_kw') || senkenErfasst.has(c.key),
  )
}

const TD_GROUP_LABELS: Record<TdGroup, string> = {
  erzeugung: 'Erzeugung',
  netz:      'Netz',
  verbrauch: 'Verbrauch',
  bilanz:    'Bilanz',
  qualitaet: 'Qualität',
}
const TD_GROUPS: TdGroup[] = ['erzeugung', 'netz', 'verbrauch', 'bilanz', 'qualitaet']
const TD_STORAGE_KEY = 'eedc_tagesprofil_visible_cols'

/** N-566: der Default der optionalen Prop `erzeugerSerien` — EINE Referenz für alle Renders.
 *  Ein `= []` im Parameter erzeugte je Render ein neues Array; über `erzeugerSpalten` lief es
 *  in den Spalten-Effekt, der State setzt ⇒ Endlosschleife, sobald ein Aufrufer die Prop
 *  weglässt (gemessen im Lücken-Bau, Vitest hing bis `timeout 60`). */
const KEINE_ERZEUGER_SERIEN: SerieInfo[] = []

export function TagWerteTabelle({
  daten, extraSerien, erzeugerSerien = KEINE_ERZEUGER_SERIEN, datum, gesamtverbrauchTag, verworfen,
}: {
  daten: StundenWert[]
  extraSerien: SerieInfo[]
  /** Zählerlücken wie HA (R7): der Tages-Gesamtverbrauch vom Server — trägt die
   *  Σ-Zeile „Gesamtverbrauch". Nicht gesetzt ⇒ Stundensumme wie bisher. */
  gesamtverbrauchTag?: number | null
  /** Zählerlücken wie HA (R4): verworfene Mengen des Tages — einziger Anlass
   *  für den Hinweis „Verfügbare Energie" (N-94). */
  verworfen?: Record<string, number> | null
  /** PV-Strings/BKW mit eigenem Sensor (#350, Rainer) — je Gerät eine Spalte,
   *  eingehängt hinter „PV". Sie sind bewusst **keine** `extraSerien`: die gehen
   *  in `calcGesamterzeugung` ein, und da die Strings Bestandteile der bereits
   *  gezählten `pv_kw` sind, stünde die Erzeugung dann doppelt in der Bilanz. */
  erzeugerSerien?: SerieInfo[]
  datum: string
}) {
  // Memoisiert → stabile Referenzen (sonst re-rennt jede abhängige useMemo/useCallback je Render).
  const extraErzeuger    = useMemo(() => extraSerien.filter(s => s.seite === 'quelle'), [extraSerien])
  const extraVerbraucher = useMemo(() => extraSerien.filter(s => s.seite === 'senke'), [extraSerien])
  // Ab zwei Geräten — bei einem wäre die Gerätespalte die PV-Spalte (`lib/erzeugerSpalten`).
  const erzeugerSpalten  = useMemo(
    () => (erzeugerSerien.length >= 2 ? erzeugerSerien : []),
    [erzeugerSerien],
  )

  // Berechnete Werte pro Stunde
  const calcGesamterzeugung = useCallback(
    (s: StundenWert) => verfuegbareEnergie(s, extraErzeuger),
    [extraErzeuger],
  )
  // N-95: die Abdeckung des TAGES, einmal erhoben — sie trennt „Gerät gibt es
  // nicht" von „diese Stunde fehlt". Nur mit ihr ist die Differenz unten
  // entscheidbar (`erfassteSenken`).
  const senkenErfasst = useMemo(
    () => erfassteSenken(daten, extraVerbraucher),
    [daten, extraVerbraucher],
  )
  const calcHausverbrauch = useCallback(
    (s: StundenWert) => berechneHausverbrauch(s, extraVerbraucher, senkenErfasst),
    [extraVerbraucher, senkenErfasst],
  )
  // N-94: „Verfügbare Energie" ist eine **additive Summe** — sie wird nach §3
  // BESCHRIFTET, nicht unterdrückt. Fehlen einer erfassten Quelle Stunden, ist
  // die Summe richtungssicher zu niedrig; der Nutzer weiß dann, in welche
  // Richtung er korrigieren muss. Die Zeile ist dieselbe wie im Komponenten-Hub
  // (`HerkunftZeile`, Regel 0a) — keine zweite Bauform für dieselbe Aussage.
  // ⭐ Zählerlücken wie HA (§2): der Hinweis feuert nur noch bei VERWORFENEN
  // Mengen. Der frühere Anlass („nicht jede Stunde hat einen Messwert") ist
  // entfallen — die Energie einer fehlenden Stunde steht in der nächsten.
  const erzeugungHerkunft = useMemo(() => verworfenHerkunft(verworfen), [verworfen])

  // Sichtbare Spalten aus localStorage
  const [visibleCols, setVisibleCols] = useState<Set<string>>(() => {
    try {
      const stored = localStorage.getItem(TD_STORAGE_KEY)
      if (stored) {
        const keys = JSON.parse(stored) as string[]
        return new Set(keys)
      }
    } catch { /* ignore */ }
    const defaults = new Set(TD_COLUMNS.filter(c => c.defaultVisible).map(c => c.key))
    extraSerien.forEach(es => defaults.add(es.key))
    erzeugerSerien.forEach(es => defaults.add(es.key))
    return defaults
  })
  useEffect(() => {
    // Neue extra Serien immer als sichtbar hinzufügen
    setVisibleCols(prev => {
      const next = new Set(prev)
      extraSerien.forEach(es => { if (!next.has(es.key)) next.add(es.key) })
      erzeugerSpalten.forEach(es => { if (!next.has(es.key)) next.add(es.key) })
      return next
    })
  }, [extraSerien, erzeugerSpalten])
  useEffect(() => {
    try { localStorage.setItem(TD_STORAGE_KEY, JSON.stringify([...visibleCols])) } catch { /* ignore */ }
  }, [visibleCols])

  function toggleCol(key: string) {
    setVisibleCols(prev => { const n = new Set(prev); n.has(key) ? n.delete(key) : n.add(key); return n })
  }

  // Spaltenauswahl-Picker
  const [pickerOpen, setPickerOpen] = useState(false)
  const pickerRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    function onOut(e: MouseEvent) {
      if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) setPickerOpen(false)
    }
    if (pickerOpen) document.addEventListener('mousedown', onOut)
    return () => document.removeEventListener('mousedown', onOut)
  }, [pickerOpen])

  // Sortierung
  const [sortKey, setSortKey] = useState<string | null>(null)
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  function handleSort(key: string) {
    if (sortKey === key) setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    else { setSortKey(key); setSortDir('desc') }
  }

  // HA-Bauform S4 (S4-E2 A): die Stunde als Bereich nach dem Raster des Tages (Kanal-Tag Beginn, Bestandstag Ende).
  const tagesRaster = daten.find((d) => d.raster)?.raster ?? 'ende'

  // Stunden-Daten (0-23, mit berechneten Feldern)
  const rows = useMemo(() => {
    // Ein Sensor je Feld 2t-N: ein Bestandstag vor einem Kanal-Tag trägt die Stunde 23–24 als Zeile 24 (Ende-Raster).
    const all = Array.from({ length: stundenZahl(daten) }, (_, h) => {
      const s = daten.find(d => d.stunde === h)
      const raw = s ? (s as unknown as Record<string, number | null>) : {}
      return {
        h,
        s,
        vals: {
          ...raw,
          gesamterzeugung: s ? calcGesamterzeugung(s) : null,
          hausverbrauch:   s ? calcHausverbrauch(s)   : null,
          // N-261: Senken kommen mit dem Minus des Butterfly-Diagramms herein.
          // `alsAnzeigewert` streift es hier ab — EINE Stelle für Zelle,
          // Σ-Zeile und CSV-Export, die alle drei aus `vals` lesen.
          ...Object.fromEntries(extraSerien.map(es => [es.key, alsAnzeigewert(s?.komponenten?.[es.key], es.seite)])),
          ...Object.fromEntries(erzeugerSpalten.map(es => [es.key, alsAnzeigewert(s?.komponenten?.[es.key], es.seite)])),
        } as Record<string, number | null>,
      }
    })
    if (!sortKey) return all
    return [...all].sort((a, b) => {
      const av = a.vals[sortKey] ?? (sortDir === 'desc' ? -Infinity : Infinity)
      const bv = b.vals[sortKey] ?? (sortDir === 'desc' ? -Infinity : Infinity)
      return sortDir === 'asc' ? av - bv : bv - av
    })
  }, [daten, sortKey, sortDir, extraSerien, erzeugerSpalten, calcGesamterzeugung, calcHausverbrauch])

  // Welche festen Spalten bietet dieser Tag überhaupt an?
  //
  // JayJayX (simon42 T89667 #307/#309, 08.09.2026) besitzt weder Wärmepumpe
  // noch Wallbox und bekam beide trotzdem überall zu sehen. `waermepumpe_kw`
  // und `wallbox_kw` sind die einzigen Gerätespalten mit `defaultVisible: true`
  // — alle anderen Geräte reisen als `extraSerien` an und erscheinen nur, wenn
  // das Backend sie liefert. `senkenErfasst` beantwortet die Frage seit N-95
  // direkt darüber; sie wurde bisher nur für den Hausverbrauch gelesen.
  //
  // ⛔ Die Spalte verschwindet auch aus dem **Picker**: eine anwählbare Spalte,
  // die danach leer bleibt, ist die Frage aus einer anderen Richtung.
  const angeboteneCols = useMemo(() => angeboteneSpalten(senkenErfasst), [senkenErfasst])

  // Aktive Spalten in Reihenfolge: TD_COLUMNS + extra Serien (eingebettet in Gruppe)
  const allCols = useMemo(() => {
    const cols: (TdColDef | (SerieInfo & { unit: string; decimals: number; isSum: boolean; group: TdGroup }))[] = []
    for (const c of angeboteneCols) {
      cols.push(c)
      // Die Strings stehen direkt hinter ihrer Summe „PV" — sie schlüsseln sie auf.
      if (c.key === 'pv_kw') erzeugerSpalten.forEach(es => cols.push({ ...es, unit: 'kW', decimals: 2, isSum: true, group: 'erzeugung' }))
      if (c.key === 'batterie_kw') extraErzeuger.forEach(es => cols.push({ ...es, unit: 'kW', decimals: 2, isSum: true, group: 'erzeugung' }))
      if (c.key === 'wallbox_kw') extraVerbraucher.forEach(es => cols.push({ ...es, unit: 'kW', decimals: 2, isSum: true, group: 'verbrauch' }))
    }
    return cols.filter(c => visibleCols.has(c.key))
  }, [visibleCols, extraErzeuger, extraVerbraucher, erzeugerSpalten, angeboteneCols])

  // Summenzeile
  const summen = useMemo(() => {
    const r: Record<string, number | null> = {}
    for (const col of allCols) {
      if (!col.isSum) { r[col.key] = null; continue }
      const vals = rows.map(row => row.vals[col.key]).filter(v => v != null) as number[]
      r[col.key] = vals.length ? vals.reduce((a, b) => a + b, 0) : null
    }
    // Zählerlücken wie HA (R7): der Tages-Gesamtverbrauch kommt vom Server.
    if ('verbrauch_kw' in r) r.verbrauch_kw = summeVerbrauchTag(r.verbrauch_kw, gesamtverbrauchTag)
    return r
  }, [rows, allCols, gesamtverbrauchTag])

  // CSV Export
  function handleExport() {
    const headers = ['Stunde', ...allCols.map(c => c.unit ? `${c.label} (${c.unit})` : c.label)]
    const csvRows = rows.map(row => [
      stundenBereich(row.h, row.s?.raster ?? tagesRaster),
      ...allCols.map(c => {
        const v = row.vals[c.key]
        return v != null ? csvZahl(v, c.decimals) : ''
      }),
    ])
    // Summenzeile
    csvRows.push(['Σ/kWh', ...allCols.map(c => {
      const v = summen[c.key]
      return v != null ? csvZahl(v, c.decimals) : '—'
    })])
    exportToCSV(headers, csvRows, `energieprofil_${datum}.csv`) /* de-de-allow: Dateiname (ISO sortierbar) */
  }

  function SortIcon({ colKey }: { colKey: string }) {
    if (sortKey !== colKey) return <ChevronsUpDown className="h-3 w-3 opacity-30 shrink-0" />
    return sortDir === 'asc'
      ? <ChevronUp className="h-3 w-3 text-primary-500 shrink-0" />
      : <ChevronDown className="h-3 w-3 text-primary-500 shrink-0" />
  }

  const dash = <span className="text-gray-300 dark:text-gray-600">—</span>
  function cell(v: number | null, dec: number) {
    return v != null ? zellenText(v, dec) : dash
  }

  return (
    <Card padding="none" className="overflow-hidden">
      {/* Toolbar */}
      <div className="flex items-center justify-between gap-2 px-3 py-2 border-b border-gray-200 dark:border-gray-700 flex-wrap">
        <div className="min-w-0">
          <span className="text-xs text-gray-500 dark:text-gray-400">
            Stundenwerte in kW · Σ-Zeile = kWh/Tag
          </span>
          {/* N-94: additive Summe mit Lücke ⇒ beschriften (§3). */}
          {erzeugungHerkunft && <HerkunftZeile herkunft={erzeugungHerkunft} className="mt-1" />}
        </div>
        <div className="flex items-center gap-2">
          {/* Spaltenauswahl */}
          <div className="relative" ref={pickerRef}>
            <Button variant="secondary" size="sm" onClick={() => setPickerOpen(o => !o)}>
              <Columns className="h-4 w-4 mr-1.5" />
              Spalten ({visibleCols.size})
            </Button>
            {pickerOpen && (
              <div className="absolute right-0 top-full mt-1 z-20 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg shadow-lg p-3 w-56 max-h-96 overflow-y-auto">
                {TD_GROUPS.map(group => {
                  const fixedInGroup = angeboteneCols.filter(c => c.group === group)
                  const extraInGroup = group === 'erzeugung' ? extraErzeuger
                    : group === 'verbrauch' ? extraVerbraucher : []
                  const allInGroup = [...fixedInGroup, ...extraInGroup.map(es => ({ key: es.key, label: es.label }))]
                  return (
                    <div key={group} className="mb-3 last:mb-0">
                      <p className="text-[10px] font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wide mb-1">
                        {TD_GROUP_LABELS[group]}
                      </p>
                      {allInGroup.map(c => (
                        <label key={c.key} className="flex items-center gap-2 py-0.5 cursor-pointer">
                          <input type="checkbox" className="rounded shrink-0"
                            checked={visibleCols.has(c.key)}
                            onChange={() => toggleCol(c.key)} />
                          <span className="text-xs text-gray-700 dark:text-gray-300 truncate">{c.label}</span>
                        </label>
                      ))}
                    </div>
                  )
                })}
                <button type="button"
                  onClick={() => setVisibleCols(new Set(angeboteneCols.filter(c => c.defaultVisible).map(c => c.key)))}
                  className="mt-1 w-full text-xs text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 text-center py-1">
                  Standard wiederherstellen
                </button>
              </div>
            )}
          </div>
          {/* D13-10: Icon + Wort immer, Breakpoint lg (CsvExportButton-SoT). */}
          <CsvExportButton onClick={handleExport} />
        </div>
      </div>

      {/* Tabelle — Zentrale `ui/Table` (Regel T). Vorher: `sticky thead` in einem
          ScrollSchatten OHNE Höhe ⇒ der Kopf klebte nie (der alte Kommentar
          „klebt beim Seiten-Scroll" beruhte auf einer CSS-Fehlannahme: sticky
          haftet am Scroll-Container, nicht am Viewport). Mit dem Höhenfenster
          (24 Zeilen = fachliche Fenstergröße) kleben Kopf UND Summe.
          G16-1 („alle 24 h ohne inneres Scrollen") gilt damit nur noch, solange
          das Fenster unter dem 70dvh-Deckel bleibt — auf flachen Bildschirmen
          scrollt die Tabelle intern. Bewusst abgenommen (Gernot 2026-07-10). */}
      <Table zeilen={24} mitFuss flaeche="karte" className="w-full">
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700">
              <th
                className={`${KOPF_ZELLE} text-left text-gray-500 dark:text-gray-400 cursor-pointer select-none`}
                onClick={() => { setSortKey(null); setSortDir('asc') }}
              >
                <span className="flex items-center gap-1">Std {!sortKey && <ChevronUp className="h-3 w-3 text-primary-500" />}</span>
              </th>
              {allCols.map(c => (
                <th key={c.key}
                  className={`${KOPF_ZELLE} text-right text-gray-500 dark:text-gray-400 cursor-pointer select-none hover:text-gray-700 dark:hover:text-gray-200`}
                  onClick={() => handleSort(c.key)}
                >
                  <span className="flex items-center justify-end gap-1">
                    <SortIcon colKey={c.key} />
                    {'definition' in c && c.definition ? <SimpleTooltip text={c.definition}><span>{c.label}</span></SimpleTooltip> : <span>{c.label}</span>}
                  </span>
                  <span className="font-normal text-[10px] opacity-60">{c.unit}</span>
                </th>
              ))}
            </tr>
          </TableHead>
          <TableBody>
            {rows.map(({ h, s, vals }) => (
              <tr key={h} className="border-b border-gray-100 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/40">
                <td className={`${ZELLE} font-medium text-gray-600 dark:text-gray-300 tabular-nums`}>
                  {stundenBereich(h, s?.raster ?? tagesRaster)}
                  {/* Zählerlücken wie HA (R2): Zeile trägt n reale Stunden */}
                  {spanneDerZeile(s) > 1 && (
                    <span
                      className="ml-1 text-[10px] font-normal text-gray-400 dark:text-gray-500"
                      title={TEXT_ZEILE_ENTHAELT(spanneDerZeile(s))}
                    >
                      · enthält {spanneDerZeile(s)} h
                    </span>
                  )}
                  {/* Erfassungs-Stillstand (N-799): die Stunde trägt keine eigene Menge */}
                  {zeileOhneEigeneMenge(s) && (
                    <span
                      className="ml-1 text-[10px] font-normal text-gray-400 dark:text-gray-500"
                      title={TEXT_ZEILE_SPAETER}
                    >
                      · in späterer Zeile
                    </span>
                  )}
                </td>
                {allCols.map(c => (
                  <td key={c.key} className={`${ZELLE} text-right tabular-nums text-gray-700 dark:text-gray-300`}>
                    {cell(vals[c.key], c.decimals)}
                  </td>
                ))}
              </tr>
            ))}
          </TableBody>
          <TableFoot>
            {/* Betonung + deckender Grund kommen aus der Zentrale (FUSS_GRUND). */}
            <tr>
              <td className={`${ZELLE} text-gray-500 dark:text-gray-400`}>Σ kWh</td>
              {allCols.map(c => (
                <td key={c.key} className={`${ZELLE} text-right tabular-nums text-gray-700 dark:text-gray-200`}>
                  {cell(summen[c.key], c.decimals)}
                </td>
              ))}
            </tr>
          </TableFoot>
      </Table>
    </Card>
  )
}
