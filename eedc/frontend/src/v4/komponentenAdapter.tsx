/**
 * Komponenten-Hub Daten-Adapter (IA v4 Phase A.2 — SPEC-KOMPONENTEN.md).
 *
 * Pro Komponententyp EIN Adapter, der die bestehende Dashboard-Quelle
 * (`investitionenApi.get<Typ>Dashboard` bzw. `cockpitApi` für PV-Anlage) auf das
 * generische Hub-Modell normalisiert: je **Gerät** (mehrere desselben Typs →
 * Geräte-Selektor, Art ①) ein {@link KompGeraet} mit den 4 D2-Status-KPIs
 * (Stil-Records aus `lib/komponentenStyle`, SoT) + Aufteilung (VerteilungsBalken,
 * K-B11). Hub = **Gesamtzeitraum/kumulativ** (K-B5): es werden die Lebensdauer-
 * `zusammenfassung`-Felder gelesen, kein Datums-Parameter.
 *
 * Liefert Pflicht-Blöcke (① Status+Aufteilung, ④ Verlauf, ⑤ Vergleich) UND die
 * investitionsspezifischen Blöcke: ① Sekundär-KPIs (WP getrennte JAZ +
 * #238 Starts/Betriebsstunden, Speicher-Arbitrage), ② Struktur/Verknüpfung
 * (PV-Topologie WR→Module→Speicher+Orphan / Kopplungs-Referenz bei Speicher/Wallbox),
 * ③ Sub-Komponente (E-Auto V2H, BKW integrierter Speicher).
 *
 * Aussicht (⑥) entfällt im Hub (Gernot 2026-06-21): rein zeitliche Differenzierung
 * → lebt in Cockpit/Aussicht. Typ-spezifische IST-Analysen (PV-SOLL/IST je String)
 * kommen aus `komponentenAnalyse.tsx`, nicht aus diesem Daten-Adapter.
 */
import { Activity, Battery, Clock, Droplet, Euro, Flame, Leaf, Power, Snowflake, TrendingUp, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { fmtCalc } from '../components/ui'
import { fmtStundenDauer, formatEnergie, formatEffizienz } from '../lib/einheiten'
import { MONAT_KURZ, PV_MODUL_FARBEN, PV_MODUL_BG, SONSTIGES_KATEGORIE_LABELS } from '../lib'
import { CHART_COLORS, ENERGIE_KATEGORIE, KOMPONENTEN_FARBEN, LADEQUELLEN_FARBEN, ROLLEN_BG, SONSTIGES_ERZEUGER_FARBE } from '../lib/colors'
import {
  pvVerteiltHerkunft, PV_MODUL_TEILWEISE_VERTEILT_HINWEIS, KWP_ANTEIL_GESCHAETZT, BKW_KWP_ANTEIL_HINWEIS,
  BKW_ABGETRETEN_HINWEIS,
} from '../lib/pvHerkunft'
import { istAbgabeKategorie, istZaehlerKategorie } from '../lib/fieldDefinitions'
import {
  FAHRZEUGART_OPTIONEN, SPEICHER_KOPPLUNG_LABELS, aufgeloesteSpeicherKopplung, gefahrenLabel, speicherParameter,
} from '../lib/investitionParameter'
import { cockpitApi, type PVStringsGesamtlaufzeitResponse } from '../api/cockpit'
import {
  investitionenApi, type InvestitionMonatsdaten, type SonstigesAbgabeMonat, type SonstigesMonatsWert,
  type SonstigesSpeicherMonat,
} from '../api/investitionen'
import { istRestZeile, speicherUnterzeile } from '../components/eauto/EAutoCharts'
import { wandlungsverlusteVerlaufZeile, type Unterzeile } from '../lib/wandlungsverluste'
import { monatsdatenApi, type AggregierteMonatsdaten } from '../api/monatsdaten'
import {
  PV_ANLAGE_KPI, SPEICHER_KPI, WP_KPI, EAUTO_KPI, WALLBOX_KPI, BKW_KPI,
  ARBEITSZAHL_TITEL, ARBEITSZAHL_JE_FUNKTION, ARBEITSZAHL_PARK_SCHLUESSEL,
  SONSTIGES_ERZEUGER_KPI, SONSTIGES_VERBRAUCHER_KPI, SONSTIGES_SPEICHER_KPI,
  SONSTIGES_ZAEHLER_KPI, SONSTIGES_ABGABE_KPI,
  type KpiStyle, type KomponentenColor,
} from '../lib/komponentenStyle'
import type { KpiStripItem } from '../components/blocks'
import type { VerteilungSegment, WertHerkunft } from '../components/blocks'
import type { VerlaufBar, VerlaufRow } from './KomponentenVerlaufChart'
import type { Investition } from '../types'
import type { BefundVerweis as BefundVerweisDaten } from '../api/energie_profil'
import { herleitungMengen } from './wpFunktionsGruppen'
import { emobRestGastZeilen } from '../lib/emobRestGast'

/** Datenrollen→bg-Klassen für Aufteilungs-Segmente — SoT in `lib/colors.ts`. */
const SEG = ROLLEN_BG

/** Ein Knoten im Block ② „Struktur" (PV-Topologie): Modul / Speicher unter einem WR. */
export interface TopoItem { label: string; detail?: string }
/** Ein Wechselrichter mit seinen zugeordneten Modulen/Speichern (Block ②, PV voll). */
export interface WrGruppe { label: string; detail?: string; module: TopoItem[]; speicher: TopoItem[] }

/** Block ② Struktur/Verknüpfung — PV = volle Topologie, sonst dünne Referenzzeilen. */
export type KompStruktur =
  | { art: 'topologie'; wr: WrGruppe[]; orphanModule: TopoItem[]; orphanSpeicher: TopoItem[] }
  | { art: 'referenz'; zeilen: { label: string; wert?: string; hinweis?: string }[] }

/** Ein Gerät (oder UI-Aggregat) eines Typs — generisch von der Sicht konsumiert. */
export interface KompGeraet {
  inv: Investition
  label: string
  /** Anzahl der Monatszeilen hinter diesem Gerät (N-247). `0` ⇒ der Hub zeigt
   *  überall Nullen, und {@link HubLeerGrund} holt den Grund dafür vom Server.
   *  `undefined` bei Aggregat-Sichten ohne eigene Investition (PV-Anlage). */
  monatswerte?: number
  /** Optionales Badge am Geräte-Selektor (z. B. Sonstiges-Kategorie Erzeuger/
   *  Verbraucher/Speicher) — macht heterogene Geräte gleichen Typs unterscheidbar. */
  selektorBadge?: string
  status: KpiStripItem[]
  aufteilung?: { titel: string; einheit?: string; segmente: VerteilungSegment[] }
  /** Block ① Kennzahlen-Strip (IST-Summary-Karten, numerisch — z. B. Speicher
   *  Ladung/Entladung gesamt, Zyklen/Monat, Verlust). Vor `aufteilung`. */
  kennzahlen?: { titel: string; kpis: KpiStripItem[] }
  /** Block ① Hinweise/Alarme (Speicher-Degradation, Durchsatz-Inkonsistenz …) —
   *  als Alert im Status-Block, direkt unter den D2-KPIs. */
  /**
   * Hinweise über der Status-Zeile. `ton` geht 1:1 an {@link Alert}, das
   * `info` von jeher kennt — hier stand es bis #377 nicht, weil es bis dahin
   * nur Warnungen gab. **`info` ist kein schwaches `warning`:** Es trägt eine
   * Aussage, die kein Problem meldet, sondern eine Grenze erklärt („dieser
   * Wert wird bewusst nicht bewertet"). Ohne diese Unterscheidung stünde ein
   * ganz normaler Gaszähler unter einem gelben Warnbanner.
   */
  hinweise?: { ton: 'info' | 'warning' | 'error'; text: string }[]
  /** Block ① Sekundär-KPIs (numerisch, im Strip unter den 4 D2-KPIs). */
  sekundaer?: { titel: string; kpis: KpiStripItem[] }
  /** Block ② Struktur/Verknüpfung (spezifisch: PV-Topologie / Verknüpfungs-Referenz). */
  struktur?: KompStruktur
  /** Block ③ Sub-Komponente (spezifisch, In-Wirt: E-Auto V2H, BKW-Speicher). */
  subKomponente?: { titel: string; kpis: KpiStripItem[]; hinweis?: string }
  /** Block ④ Verlauf: Zeitreihe (gesamte Historie). `gestapelt=false` = gruppierte
   *  Balken, sonst gestapelt; Bars mit `stapel`-Gruppe stehen paarweise nebeneinander.
   *  `verteilungen` = optionale %-Aufteilungs-Balken (Gesamtzeitraum) unter dem Chart.
   *  `herkunft` = Kennzeichnung am Chart, wenn dessen Werte gerechnet sind (PV je
   *  Modul nach kWp) — je Verteilung separat, weil in derselben Zeile gemessene
   *  und gerechnete Aufteilungen nebeneinander stehen können. */
  verlauf?: {
    bars: VerlaufBar[]; rows: VerlaufRow[]; einheit?: string; gestapelt?: boolean
    herkunft?: WertHerkunft
    verteilungen?: { titel: string; einheit?: string; segmente: VerteilungSegment[]; herkunft?: WertHerkunft }[]
    /** Eine Textzeile unter dem Chart (gesamte Historie) mit Hinweistext als Tooltip — heute nur die
     *  Wandlungsverluste der PV-Anlage (HA-Bauform E4b); `null`/fehlend = keine Zeile. */
    zeile?: (Unterzeile & { titel: string }) | null
  }
  /** Block ⑤ Vergleich (dünn): Jahressummen einer Leitkennzahl je Jahr. */
  vergleich?: { label: string; einheit: string; farbe: string; jahre: { jahr: number; summe: number }[] }
  /** Block „Wirtschaftlichkeit" — **Ertrags-Zusammensetzung** (generischer Modus
   *  für Typen OHNE Alternativ-Vergleich: PV/Speicher/BKW/Sonstiges). Schlüsselt
   *  das wirtschaftliche Ergebnis in seine Ertragsposten (€) auf: 1 Posten → nur
   *  Kennzahl, ≥2 → zusätzlich €-Aufteilungsbalken. Typen MIT Alternative (WP/
   *  E-Auto/Wallbox) liefern stattdessen einen Registry-Vergleich (`komponentenAnalyse`).
   *  `nichtBewertet` = ehrlicher „nicht bewertbar"-Hinweis statt Fake (Sonstiger
   *  Erzeuger ohne Brennstoffmodell, Konzept Gernot 2026-06-22). */
  wirtschaftlichkeit?: {
    posten: { label: string; euro: number | null | undefined; farbe: string; hinweis?: string }[]
    gesamt?: { label: string; euro: number | null | undefined }
    hinweis?: string
    nichtBewertet?: string
  }
  /** Einstellungen-Block: alle verknüpften Investitionen, deren Parameter +
   *  Sensor-/MQTT-Zuordnungen gezeigt werden (PV = WR+Module+Speicher; sonst [inv]). */
  verknuepfteInvs?: Investition[]
}

/** N-664 / N-671: der Kopf eines Balkonkraftwerks sagt, woher seine Erzeugung kommt, wenn nicht aus der eigenen
 *  Messung — kWp-Anteil am Anlagenzähler (geschätzt) bzw. an die Modul-Kinder abgetreten. `undefined` ohne beides. */
export function bkwHerkunftHinweise(
  z: { erzeugung_aus_anlagenwert_kwh?: number; monate_abgetreten?: number },
): KompGeraet['hinweise'] {
  const h: NonNullable<KompGeraet['hinweise']> = []
  if ((z.erzeugung_aus_anlagenwert_kwh ?? 0) > 0) h.push({ ton: 'info', text: BKW_KWP_ANTEIL_HINWEIS })
  if ((z.monate_abgetreten ?? 0) > 0) h.push({ ton: 'info', text: BKW_ABGETRETEN_HINWEIS })
  return h.length ? h : undefined
}

/** Jahressummen einer Leitkennzahl aus den Monatsdaten (für Block ⑤ dünn). */
function jahresSummen(
  md: InvestitionMonatsdaten[],
  wert: (vd: Record<string, number>) => number,
): { jahr: number; summe: number }[] {
  const m = new Map<number, number>()
  for (const r of md) m.set(r.jahr, (m.get(r.jahr) ?? 0) + Math.max(0, wert(r.verbrauch_daten) || 0))
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([jahr, summe]) => ({ jahr, summe }))
}

/** Monatszeilen aus InvestitionMonatsdaten (chronologisch) — ein Extraktor je
 *  Serie liest den passenden `verbrauch_daten`-Key (gegen Demo verifiziert). */
function rowsAusMd(
  md: InvestitionMonatsdaten[],
  serien: { key: string; wert: (vd: Record<string, number>) => number }[],
): VerlaufRow[] {
  return [...md]
    .sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat))
    .map((m) => {
      const row: VerlaufRow = { name: `${MONAT_KURZ[m.monat]} ${String(m.jahr).slice(2)}` }
      for (const s of serien) row[s.key] = Math.max(0, s.wert(m.verbrauch_daten) || 0)
      return row
    })
}

/** N-645: Verlauf und Vergleich eines sonstigen Verbrauchers aus der bewerteten Monatsreihe
 *  (`monatsreihe`, dieselbe Rechnung wie die Kacheln) — nicht aus `verbrauch_daten`.
 *
 *  Bis 4.1.3 summierte der Vergleich den Legacy-Zwilling `verbrauch_kwh` (M07 Pool 108 statt 72,
 *  M10 Sauna 0 statt 24), und der Verlauf stapelte nur PV- und Netzbezug — ein Verbraucher ohne
 *  diese Messung hatte keinen Balken, obwohl die Kachel seinen Verbrauch nannte. **Fachentscheid
 *  Master 09.10.2026:** was keine PV-/Netz-Messung aufteilt, steht als EIN Segment „nicht
 *  aufgeteilt" in der Farbe des sonstigen Verbrauchers (vorhandene Datenrolle, kein neues
 *  Muster). PV/Netz erscheinen, sobald ein Monat sie trägt; „nicht aufgeteilt", sobald ein Monat
 *  einen Rest hat. Σ Segmente je Monat = Verbrauch des Monats; Σ Monate = Kachel. */
function verbraucherVerlauf(reihe: SonstigesMonatsWert[]): KompGeraet['verlauf'] {
  if (!reihe.length) return undefined
  const sortiert = [...reihe].sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat))
  const hatQuelle = sortiert.some((m) => m.bezug_pv_kwh > 0 || m.bezug_netz_kwh > 0)
  const hatRest = sortiert.some((m) => m.nicht_aufgeteilt_kwh > 0)
  const bars: VerlaufBar[] = [
    ...(hatQuelle || !hatRest ? [
      { key: 'pv', label: 'PV', farbe: LADEQUELLEN_FARBEN.pv },
      { key: 'netz', label: 'Netz', farbe: LADEQUELLEN_FARBEN.netz },
    ] : []),
    ...(hatRest ? [{ key: 'rest', label: 'nicht aufgeteilt', farbe: CHART_COLORS.modusNichtAufgeteilt }] : []),
  ]
  return {
    bars,
    rows: sortiert.map((m) => ({
      name: `${MONAT_KURZ[m.monat]} ${String(m.jahr).slice(2)}`,
      pv: Math.max(0, m.bezug_pv_kwh),
      netz: Math.max(0, m.bezug_netz_kwh),
      rest: Math.max(0, m.nicht_aufgeteilt_kwh),
    })),
  }
}

/** N-645: Jahressummen des Verbrauchs aus der Reihe (Lesetür `get_sonstiges_verbrauch_kwh`). */
function verbraucherJahre(reihe: SonstigesMonatsWert[]): { jahr: number; summe: number }[] {
  const m = new Map<number, number>()
  for (const r of reihe) m.set(r.jahr, (m.get(r.jahr) ?? 0) + Math.max(0, r.verbrauch_kwh))
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([jahr, summe]) => ({ jahr, summe }))
}

/** #443/N-785: Verlauf eines Abgabe-Geräts — die Abgabe je Monat aus `abgabe_monatsreihe` (Monats-Fakten des
 *  Backends), eine Balkenreihe in der Identitätsfarbe `sonstiges`. Ein Alt-Monat, der seinen Wert noch im Feld
 *  Erzeugung trägt, steht hier mit 0 — wie in der Bilanz. */
function abgabeVerlauf(reihe: SonstigesAbgabeMonat[]): KompGeraet['verlauf'] {
  if (!reihe.length) return undefined
  const sortiert = [...reihe].sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat))
  return {
    bars: [{ key: 'abgabe', label: 'Abgabe', farbe: KOMPONENTEN_FARBEN['sonstiges'].hex }],
    rows: sortiert.map((m) => ({
      name: `${MONAT_KURZ[m.monat]} ${String(m.jahr).slice(2)}`,
      abgabe: Math.max(0, m.abgabe_kwh),
    })),
  }
}

/** #443/N-785: Jahressummen der Abgabe aus der Reihe des Backends (der Client summiert nur). */
function abgabeJahre(reihe: SonstigesAbgabeMonat[]): { jahr: number; summe: number }[] {
  const m = new Map<number, number>()
  for (const r of reihe) m.set(r.jahr, (m.get(r.jahr) ?? 0) + Math.max(0, r.abgabe_kwh))
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([jahr, summe]) => ({ jahr, summe }))
}

/** Beipack N-799 S1: Verlauf «Ladung ⟷ Entladung» eines Sonstiges-Speichers aus `speicher_monatsreihe` (die Feldwahl
 *  steht im Backend: Registry-Felder `verbrauch_sonstig_kwh`/`erzeugung_kwh`, Altschlüssel als Rückfall). Bis hier las der
 *  Hub `ladung_kwh`/`entladung_kwh` aus `verbrauch_daten` — das Formular schreibt sie nicht, der Verlauf blieb 0. */
function speicherRows(reihe: SonstigesSpeicherMonat[]): VerlaufRow[] {
  return [...reihe]
    .sort((a, b) => (a.jahr !== b.jahr ? a.jahr - b.jahr : a.monat - b.monat))
    .map((m) => ({
      name: `${MONAT_KURZ[m.monat]} ${String(m.jahr).slice(2)}`,
      ladung: Math.max(0, m.ladung_kwh),
      entladung: Math.max(0, m.entladung_kwh),
    }))
}

/** Beipack N-799 S1: Jahressummen der Entladung aus der Reihe des Backends (der Client summiert nur). */
function speicherEntladungJahre(reihe: SonstigesSpeicherMonat[]): { jahr: number; summe: number }[] {
  const m = new Map<number, number>()
  for (const r of reihe) m.set(r.jahr, (m.get(r.jahr) ?? 0) + Math.max(0, r.entladung_kwh))
  return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([jahr, summe]) => ({ jahr, summe }))
}

export interface KompAdapter {
  /** Lädt alle Geräte dieses Typs (Gesamtzeitraum). */
  fetch: (anlageId: number) => Promise<KompGeraet[]>
}

/** KPI-Helfer: Stil-Record (Titel/Icon/Farbe) + Wert/Einheit → KpiStripItem. */
function kpi(stil: KpiStyle, value: string | number, unit?: string): KpiStripItem {
  return { ...stil, value, unit }
}

/** Ad-hoc-KPI-Helfer für Sekundär-/Sub-Blöcke (kein D2-Kanon-Record). */
function k(
  title: string, value: string | number, unit: string | undefined,
  color: KomponentenColor, icon: LucideIcon,
  extra?: { subtitle?: string; formel?: string; berechnung?: string; subtitleUmbruch?: boolean },
): KpiStripItem {
  return { title, value, unit, color, icon, ...extra }
}

/** Symbol «siehe Daten-Checker» an einer Kachel (Style-Guide A7), nur wenn die Antwort einen Befund trägt. */
function mitVerweis(item: KpiStripItem, verweis: BefundVerweisDaten | undefined): KpiStripItem {
  return verweis ? { ...item, onClick: undefined, verweis } : item
}

/** KPI als **„nicht bewertet"** statt Fake-0 — abgeleitete Kennzahl, deren
 *  Quellgröße fehlt bzw. (Sonstiger Erzeuger/BHKW) ohne Brennstoffmodell nicht
 *  bewertbar ist. Wert `—`, neutrale Farbe, erklärende Zweitzeile. Setzt die
 *  bestehende Regel „abgeleitete Größe nur zeigen, wenn die Quelle vorliegt" für
 *  den 0-Fall fort (Konzept Sonstiger Erzeuger, Gernot 2026-06-22). */
function unbewertet(stil: KpiStyle, hinweis: string): KpiStripItem {
  return { title: stil.title, icon: stil.icon, color: 'gray', value: '—', subtitle: hinweis }
}

/** Energie-KPI über die formatEnergie-SoT (C3/S17): kWh bis < 10.000, dann MWh
 *  mit 2 NK — statt unbedingter kWh→MWh-Umrechnung. `referenzKwh` koppelt
 *  zusammengehörige KPIs einer Sicht an EINE Skala (kein kWh/MWh-Mix im Strip). */
const energie = (kwh: number | null | undefined, referenzKwh?: number) => formatEnergie(kwh, referenzKwh)
const n0 = (v: number | null | undefined) => fmtCalc(v, 0, '—')
const n1 = (v: number | null | undefined) => fmtCalc(v, 1, '—')
const n2 = (v: number | null | undefined) => fmtCalc(v, 2, '—')

/** E-15 (Stufe 2b): Badge am Geräte-Selektor des E-Auto-Hubs — nur für Plug-in-Hybrid und Gastfahrzeug. */
function fahrzeugartBadge(art: string | undefined): string | undefined {
  if (art !== 'plug_in_hybrid' && art !== 'gastfahrzeug') return undefined
  return FAHRZEUGART_OPTIONEN.find((o) => o.value === art)?.label
}

/** E-15/E-16/E-19 (Stufe 2b): der Grund einer fehlenden Ersparnis im E-Auto-Hub — beim Hybrid die Monate ohne
 *  Kilometer-Wert (`monate_ohne_km`), beim Gast ein Satz zur Fahrzeugart. */
function eautoFahrzeugartHinweise(
  art: string | undefined, monateOhneKm: number | undefined,
): { ton: 'info'; text: string }[] | undefined {
  if (art === 'gastfahrzeug') {
    return [{ ton: 'info', text: 'Gastfahrzeug: es zählt nur die geladene Energie – keine Kilometer, keine Ersparnis, keine Kosten.' }]
  }
  if (art === 'plug_in_hybrid' && (monateOhneKm ?? 0) > 0) {
    const n = monateOhneKm!
    return [{ ton: 'info', text: `${n} ${n === 1 ? 'Monat' : 'Monate'} ohne Kilometer-Wert: keine Ersparnis, kein Verbrauch je 100 km.` }]
  }
  return undefined
}

/** Zahl aus dem parameter-JSON (`Record<string, unknown>`) defensiv lesen. */
function pnum(p: Record<string, unknown> | undefined, key: string): number | null {
  const v = p?.[key]
  return typeof v === 'number' ? v : null
}

/** Topologie-Zeile eines PV-Moduls.
 *
 *  kWp aus `leistung_kwp_effektiv`, nicht aus der Rohspalte (A26/N106): wer
 *  seine Nennleistung nur im `parameter`-JSON gepflegt hat (#229), stand hier
 *  ohne kWp-Angabe da. */
function pvModItem(m: Investition): TopoItem {
  const teile = [m.leistung_kwp_effektiv != null ? `${n1(m.leistung_kwp_effektiv)} kWp` : null, m.ausrichtung].filter(Boolean)
  return { label: m.bezeichnung, detail: teile.join(' · ') || undefined }
}
function pvSpItem(s: Investition): TopoItem {
  const kap = pnum(s.parameter, 'nutzbare_kapazitaet_kwh') ?? pnum(s.parameter, 'kapazitaet_kwh')
  return { label: s.bezeichnung, detail: kap != null ? `${n1(kap)} kWh` : undefined }
}

/** Block ② PV-System-Topologie: WR → Module/Speicher via `parent_investition_id`
 *  + Orphan-Listen (Modul/Speicher ohne gültige WR-Zuordnung) — wie IST-PVAnlageDashboard.
 *  Nur aktive Investitionen (aktiv=False = wie gelöscht, [[feedback_aktiv_inaktiv_semantik]]). */
function bauePvTopologie(invs: Investition[]): KompStruktur {
  const aktiv = invs.filter((i) => i.aktiv)
  const wrs = aktiv.filter((i) => i.typ === 'wechselrichter')
  const module = aktiv.filter((i) => i.typ === 'pv-module')
  const speicher = aktiv.filter((i) => i.typ === 'speicher')
  const wrIds = new Set(wrs.map((w) => w.id))
  const zugeordnet = (i: Investition) => i.parent_investition_id != null && wrIds.has(i.parent_investition_id)
  return {
    art: 'topologie',
    wr: wrs.map((w) => {
      const maxKw = pnum(w.parameter, 'max_leistung_kw')
      return {
        label: w.bezeichnung,
        detail: maxKw != null ? `${n1(maxKw)} kW` : undefined,
        module: module.filter((m) => m.parent_investition_id === w.id).map(pvModItem),
        speicher: speicher.filter((s) => s.parent_investition_id === w.id).map(pvSpItem),
      }
    }),
    orphanModule: module.filter((m) => !zugeordnet(m)).map(pvModItem),
    orphanSpeicher: speicher.filter((s) => !zugeordnet(s)).map(pvSpItem),
  }
}

/** Kennzeichnung der Modul-Werte in Block ④, wenn sie NICHT gemessen sind
 *  (Rainer/rapahl 2026-07-25): Modulwerte kommen seit A4 aus
 *  `/cockpit/pv-strings-gesamtlaufzeit`, also aus den Pro-String-Sensoren. Wer nur
 *  einen Gesamt-Sensor hat, bekommt dort die nach kWp verteilten Werte — dann
 *  (und nur dann) steht diese Kennzeichnung dran, datengetrieben über
 *  `ist_quelle`. Wortlaut-SoT: `lib/pvHerkunft` (geteilt mit Block ⑤).
 *  `bezug` gilt nur für den Erzeugungs-Stapel — die Verwendung daneben ist
 *  gemessen. */
const PV_MODUL_HERKUNFT: WertHerkunft = pvVerteiltHerkunft('Erzeugung je Modul')
/** N-653: Mischfall (mindestens ein Modul gemessen) — dieselbe Kennzeichnung, Satz sagt „teilweise". */
const PV_MODUL_HERKUNFT_TEILWEISE: WertHerkunft = pvVerteiltHerkunft('Erzeugung je Modul', PV_MODUL_TEILWEISE_VERTEILT_HINWEIS)

/** Erzeuger, die hinter DEMSELBEN Hauszähler einspeisen, aber keine PV-Module
 *  dieser Karte sind: Balkonkraftwerk und sonstiger Erzeuger (BHKW, `sonstiges`
 *  + Kategorie `erzeuger`, seit v3.45.4 Teil der Bilanz). Sie gehören in den
 *  Erzeugungs-Stapel, weil die Verwendungsseite daneben genau ihre Energie
 *  mitverteilt — sonst stehen zwei Stapel nebeneinander, die nicht zusammenpassen.
 *  Label/Balkenfarbe aus derselben SoT wie die Kategorien-Leiste im Energieprofil
 *  ({@link ENERGIE_KATEGORIE}), Chart-Hex aus der Komponenten-Identität. */
const ERZ_ZUSATZ = [
  {
    key: 'bkw', label: ENERGIE_KATEGORIE.bkw.label, bg: ENERGIE_KATEGORIE.bkw.bg,
    hex: KOMPONENTEN_FARBEN['balkonkraftwerk'].hex,
    wert: (r: AggregierteMonatsdaten) => r.bkw_kwh ?? 0,
  },
  {
    key: 'sonstErz', label: ENERGIE_KATEGORIE.sonstige_erzeuger.label, bg: ENERGIE_KATEGORIE.sonstige_erzeuger.bg,
    hex: SONSTIGES_ERZEUGER_FARBE.hex,
    wert: (r: AggregierteMonatsdaten) => r.sonstige_erzeugung_kwh ?? 0,
  },
] as const

/** PV-Verlauf = pro Jahr zwei Stapel nebeneinander: **Erzeugung** ⟷
 *  **Verwendung** (Direktverbrauch · Speicherladung · Einspeisung). Plus zwei
 *  %-Aufteilungs-Balken (Gesamtzeitraum).
 *
 *  Die Modul-Stapel kommen aus `strings[].jahreswerte[].ist_kwh` — der Achse
 *  Jahr × Modul, die dieser Block braucht (A4/b2). Fehlt die Antwort (alte
 *  Instanz, Fehler), bleibt die kWp-Zerlegung aus der anlagenweiten
 *  `/monatsdaten/aggregiert`-Response als Fallback — dann gekennzeichnet.
 *
 *  **Beide Stapel sind summengleich** (A15/N43): der Erzeugungs-Stapel zeigt
 *  neben den PV-Modulen auch BKW und sonstige Erzeuger ({@link ERZ_ZUSATZ}) —
 *  genau die Zusammensetzung, aus der die Verwendungsseite gerechnet ist
 *  (`erzeugung_hinter_zaehler_kwh`). Vorher zeigte die Erzeugungsseite nur die
 *  Module und die Verwendung daneben die ganze Anlagenbilanz; dass die Differenz
 *  bis A4 nicht auffiel, lag allein daran, dass die kWp-Zerlegung die
 *  BKW-Erzeugung stillschweigend auf die Dachflächen mitverteilt hat. */
function pvVerlauf(
  agg: AggregierteMonatsdaten[],
  module: Investition[],
  pvStrings?: PVStringsGesamtlaufzeitResponse | null,
): NonNullable<KompGeraet['verlauf']> {
  // Not-Fallback-Bezugsgröße: `leistung_kwp_effektiv`, nicht die Rohspalte
  // (A26/N106). Auf der Rohspalte bekam ein nur im `parameter` gepflegtes Modul
  // (#229) hier 0 zugeteilt — und die übrigen Module entsprechend zu viel.
  const totalKwp = module.reduce((s, m) => s + (m.leistung_kwp_effektiv ?? 0), 0)
  type JahrWerte = { erz: number; direkt: number; speicher: number; einsp: number; zusatz: Record<string, number>; bkwGeschaetzt: number }
  const jahr = new Map<number, JahrWerte>()
  for (const r of agg) {
    const y = jahr.get(r.jahr) ?? { erz: 0, direkt: 0, speicher: 0, einsp: 0, zusatz: {}, bkwGeschaetzt: 0 }
    // Bezugsgröße der Modul-Zerlegung ist die PV-Anlage OHNE BKW — sonst
    // verteilt der Fallback die BKW-Erzeugung auf die Dachflächen mit und
    // doppelt sie gegen das eigene BKW-Segment.
    y.erz += r.pv_module_kwh ?? r.pv_erzeugung_kwh ?? 0
    // Direktverbrauch kanonisch aus der Response statt lokal aus
    // EV − Speicher-Entladung: der Eigenverbrauch enthält zusätzlich V2H
    // (E-Auto → Haus), das keine Verwendung der Erzeugung dieses Monats ist und
    // den Verwendungs-Stapel über die Erzeugung hinausgehoben hätte.
    y.direkt += r.direktverbrauch_kwh ?? 0
    y.speicher += r.speicher_ladung_kwh ?? 0
    y.einsp += r.einspeisung_kwh ?? 0
    for (const z of ERZ_ZUSATZ) y.zusatz[z.key] = (y.zusatz[z.key] ?? 0) + z.wert(r)
    // N-621: wie viel vom BKW-Segment geschätzt ist (Anteil am Anlagenwert, `bkw_kwh` enthält ihn) — nur
    // für die Kennzeichnung im Tooltip, Jahressumme der gelieferten Monatswerte wie die Segmente darüber.
    y.bkwGeschaetzt += r.bkw_aus_anlagenwert_kwh ?? 0
    jahr.set(r.jahr, y)
  }
  // Nur tatsächlich vorhandene Zusatz-Erzeuger bekommen Balken/Segment — eine
  // reine PV-Anlage soll keine toten Legenden-Einträge sehen.
  const zusatzAktiv = ERZ_ZUSATZ.filter((z) => agg.some((r) => z.wert(r) > 0))
  // Gemessene Modulwerte je Jahr, sofern der String-Endpoint sie liefert.
  // Ein Jahr ohne Wert des Moduls kommt als `null` (Harte Regel Nr. 6); im Stapel ist es kein Segment.
  const gemessen = new Map<number, Map<number, number | null>>()  // invId → jahr → kWh
  for (const s of pvStrings?.strings ?? []) {
    gemessen.set(s.investition_id, new Map(s.jahreswerte.map((j) => [j.jahr, j.ist_kwh])))
  }
  const hatModulwerte = module.some((m) => gemessen.has(m.id))
  const kwpAnteil = (m: Investition, erz: number) => totalKwp > 0 ? erz * (m.leistung_kwp_effektiv ?? 0) / totalKwp : 0
  // Ein Jahr ohne Wert des Moduls ist `null` — die Zeile trägt dann keinen Schlüssel des Moduls: Tooltip und
  // Monatstabelle zeigen kein «0 kWh» (Tabelle «—»); eine gemessene 0 bleibt 0 (Harte Regel Nr. 2 c und Nr. 6).
  const modulWert = (m: Investition, j: number, erz: number): number | null => hatModulwerte
    ? (gemessen.get(m.id)?.get(j) ?? null)
    : kwpAnteil(m, erz)
  // Kennzeichnung datengetrieben: nur wenn das Backend die Werte als verteilt
  // meldet (oder der Fallback greift), ist hier gerechnet statt gemessen.
  const teilweiseGemessen = (pvStrings?.strings ?? []).some((s) => s.ist_quelle === 'gemessen')
  const herkunft: WertHerkunft | undefined = hatModulwerte
    ? (pvStrings?.ist_quelle === 'verteilt'
        ? (teilweiseGemessen ? PV_MODUL_HERKUNFT_TEILWEISE : PV_MODUL_HERKUNFT)
        : undefined)
    : PV_MODUL_HERKUNFT
  const bars: VerlaufBar[] = [
    ...module.map((m, i) => ({ key: `m${m.id}`, label: m.bezeichnung, farbe: PV_MODUL_FARBEN[i % PV_MODUL_FARBEN.length], stapel: 'erz' })),
    ...zusatzAktiv.map((z) => ({
      key: z.key, label: z.label, farbe: z.hex, stapel: 'erz',
      ...(z.key === 'bkw' ? { davonGeschaetzt: 'bkwGeschaetzt' } : {}),
    })),
    { key: 'direkt', label: 'Direktverbrauch', farbe: CHART_COLORS.eigenverbrauch, stapel: 'verw' },
    { key: 'sladung', label: 'Speicherladung', farbe: CHART_COLORS.speicherLadung, stapel: 'verw' },
    { key: 'einsp', label: 'Einspeisung', farbe: CHART_COLORS.einspeisung, stapel: 'verw' },
  ]
  const rows: VerlaufRow[] = [...jahr.keys()].sort((a, b) => a - b).map((j) => {
    const y = jahr.get(j)!
    const row: VerlaufRow = { name: String(j), direkt: Math.round(y.direkt), sladung: Math.round(y.speicher), einsp: Math.round(y.einsp) }
    for (const m of module) {
      const w = modulWert(m, j, y.erz)
      if (w != null) row[`m${m.id}`] = Math.round(w)
    }
    for (const z of zusatzAktiv) row[z.key] = Math.round(y.zusatz[z.key] ?? 0)
    if (y.bkwGeschaetzt > 0) row.bkwGeschaetzt = Math.round(y.bkwGeschaetzt)
    return row
  })
  const ges = [...jahr.values()].reduce((a, v) => ({ erz: a.erz + v.erz, direkt: a.direkt + v.direkt, speicher: a.speicher + v.speicher, einsp: a.einsp + v.einsp }), { erz: 0, direkt: 0, speicher: 0, einsp: 0 })
  const gesZusatz = (key: string) => [...jahr.values()].reduce((s, v) => s + (v.zusatz[key] ?? 0), 0)
  // Ein String ohne Jahr mit Wert hat keine Summe (`null`): der Verteilungsbalken zeigt «—», nicht «0 kWh» (wie `modulWert`).
  const modulSumme = (m: Investition): number | null => hatModulwerte
    ? (pvStrings?.strings.find((s) => s.investition_id === m.id)?.ist_gesamt_kwh ?? null)
    : kwpAnteil(m, ges.erz)
  return {
    bars, rows, gestapelt: true,
    // Chart-Stapel und Verteilungsbalken speisen sich aus derselben Quelle →
    // beide tragen dieselbe Kennzeichnung (oder eben keine).
    herkunft,
    verteilungen: [
      // Ohne `bezug`: der Balken trägt den Titel schon in der Kopfzeile. Titel
      // folgt dem Inhalt: mit BKW/BHKW sind es nicht mehr nur Module.
      {
        titel: zusatzAktiv.length ? 'Erzeugung nach Quelle' : 'Erzeugung nach Modul',
        herkunft: herkunft && { ...herkunft, bezug: undefined },
        segmente: [
          ...module.map((m, i) => ({ label: m.bezeichnung, wert: modulSumme(m), farbe: PV_MODUL_BG[i % PV_MODUL_BG.length] })),
          ...zusatzAktiv.map((z) => ({ label: z.label, wert: gesZusatz(z.key), farbe: z.bg })),
        ],
      },
      { titel: 'Verwendung der Erzeugung', segmente: [
        { label: 'Direktverbrauch', wert: ges.direkt, farbe: SEG.ev },
        { label: 'Speicherladung', wert: ges.speicher, farbe: SEG.ladung },
        { label: 'Einspeisung', wert: ges.einsp, farbe: SEG.einspeisung },
      ] },
    ],
  }
}

export const KOMPONENTEN_ADAPTER: Record<string, KompAdapter> = {
  // PV-Anlage = anlage-weites UI-Aggregat (cockpit-Übersicht + aggregierte Monate
  // für die EV/Einspeisung-Aufteilung). Genau ein „Gerät".
  'pv-module': {
    async fetch(anlageId) {
      // Vierter paralleler Call (A4/b2): die Pro-Modul-Messwerte für Block ④.
      // Fällt er aus, bleibt der kWp-Fallback in `pvVerlauf` — kein leerer Block.
      const [u, agg, invs, pvStrings] = await Promise.all([
        cockpitApi.getUebersicht(anlageId),
        monatsdatenApi.listAggregiert(anlageId).catch(() => []),
        investitionenApi.list(anlageId).catch(() => [] as Investition[]),
        cockpitApi.getPVStringsGesamtlaufzeit(anlageId).catch(() => null),
      ])
      const ev = agg.reduce((s, m) => s + (m.eigenverbrauch_kwh ?? 0), 0)
      const einsp = agg.reduce((s, m) => s + (m.einspeisung_kwh ?? 0), 0)
      const topo = bauePvTopologie(invs)
      const hatTopo = topo.art === 'topologie' && (topo.wr.length > 0 || topo.orphanModule.length > 0 || topo.orphanSpeicher.length > 0)
      const pvModule = invs.filter((i) => i.aktiv && i.typ === 'pv-module')
      const mv = pvModule.length ? pvVerlauf(agg, pvModule, pvStrings) : null
      return [{
        inv: { id: 0, anlage_id: anlageId, typ: 'pv-module', bezeichnung: 'PV-Anlage', aktiv: true } as Investition,
        label: 'PV-Anlage',
        status: [
          kpi(PV_ANLAGE_KPI.leistung, n1(u.anlagenleistung_kwp), 'kWp'),
          kpi(PV_ANLAGE_KPI.erzeugung, energie(u.pv_erzeugung_kwh).wert, energie(u.pv_erzeugung_kwh).einheit),
          // Handgriff Nr. 44a (12.10.2026): der Wert ist ein JAHRESwert, saisonal hochgerechnet (`core/berechnungen/
          // spez_ertrag.py`, BERECHNUNGEN „Spezifischer Ertrag") — neben „Gesamterzeugung" eines einzigen Monats las
          // er sich sonst als dessen Quotient (648 kWh/kWp bei 630 kWh).
          { ...kpi(PV_ANLAGE_KPI.spezErtrag, n0(u.spezifischer_ertrag_kwh_kwp), 'kWh/kWp'), subtitle: 'hochgerechnet aufs Jahr' },
          kpi(PV_ANLAGE_KPI.eigenverbrauch, n0(u.eigenverbrauch_quote_prozent), '%'),
        ],
        aufteilung: (ev > 0 || einsp > 0) ? {
          titel: 'Verwendung der Erzeugung', segmente: [
            { label: 'Eigenverbrauch', wert: ev, farbe: SEG.ev },
            { label: 'Einspeisung', wert: einsp, farbe: SEG.einspeisung },
          ],
        } : undefined,
        // ④ Verlauf = Erzeugung je Modul ⟷ Verwendung (paarweise Stapel) + %-Aufteilungen.
        // E4b: dazu die Wandlungsverluste über die gesamte Historie — Summe und Prozent aus der Übersicht (Layer),
        // derselbe Zeitraum wie die Erzeugung oben; ohne Anlagenzähler bzw. bei 0 keine Zeile.
        verlauf: (agg.length && mv) ? { ...mv, zeile: wandlungsverlusteVerlaufZeile(u) } : undefined,
        // ⑤ Vergleich = echte IST-Analyse SOLL-IST pro String (komponentenAnalyse-Registry).
        vergleich: undefined,
        // Wirtschaftlichkeit = Ertrags-Zusammensetzung: EV-Ersparnis (vermiedener
        // Netzbezug) + Einspeise-Erlös → Netto-Ertrag.
        wirtschaftlichkeit: (ev > 0 || einsp > 0) ? {
          posten: [
            { label: 'Eigenverbrauchs-Ersparnis', euro: u.ev_ersparnis_euro, farbe: SEG.ev, hinweis: 'vermiedener Netzbezug' },
            { label: 'Einspeise-Erlös', euro: u.einspeise_erloes_euro, farbe: SEG.einspeisung },
          ],
          gesamt: { label: 'Netto-Ertrag', euro: u.netto_ertrag_euro },
          // Bis 03.10.2026 stand hier „nach Betriebskosten und USt" — Betriebskosten zieht die Übersicht im
          // Netto-Ertrag nie ab (Vorlage Ergebnisgrößen §1 Nr. 5). Der Satz nennt, was die Zahl über die zwei
          // Posten hinaus enthält.
          hinweis: 'Netto-Ertrag inkl. Sonstiger Positionen, bei Regelbesteuerung nach USt auf den Eigenverbrauch.',
        } : undefined,
        struktur: hatTopo ? topo : undefined,
        // Einstellungen: alle aktiven PV-System-Investitionen (WR/Module/Speicher).
        verknuepfteInvs: invs.filter((i) => i.aktiv && ['wechselrichter', 'pv-module', 'speicher'].includes(i.typ)),
      }]
    },
  },

  speicher: {
    async fetch(anlageId) {
      const [ds, invs] = await Promise.all([
        investitionenApi.getSpeicherDashboard(anlageId),
        investitionenApi.list(anlageId).catch(() => [] as Investition[]),
      ])
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md }) => {
      // Symbol «siehe Daten-Checker» an den Mengen-Summen: je Summe der Befund ihres Feldes (die Antwort trägt ihn nur,
      // wenn ein Befund den fehlenden Monat nennt); die Summe zählt die vorhandenen Werte.
      const verweisLadung = z.datenlage_verweise?.find((v) => v.code === 'geraet_feld_fehlt_monate')
      const verweisEntladung = z.datenlage_verweise?.find((v) => v.code === 'md_geraet_entladung_fehlt')
      // R-Q (22.12.2026): Wirkungsgrad, Verlust und Ersparnis rechnet das Backend über die Monate mit Ladung UND
      // Entladung — fehlt einem Monat eine der beiden, trägt der Wert das Symbol des Befunds, der den Monat nennt;
      // ohne Wert («—», kein Monat trägt beide) kein Symbol.
      const verweisPaar = verweisLadung ?? verweisEntladung
      const mitPaarVerweis = (item: KpiStripItem, wert: number | null | undefined, verweis = verweisPaar) =>
        wert != null ? mitVerweis(item, verweis) : item
      // η-Alarm färbt die Wirkungsgrad-Kachel rot (IST-getreu, #264). Der gemessene Wirkungsgrad hat bei einem Monat
      // ohne Wert keinen (wie der HA-Sensor); dann steht der Wirkungsgrad der Paar-Monate.
      const wirkungsgradWert = z.ist_wirkungsgrad_prozent ?? z.effizienz_prozent
      const wirkungsgradKpi = mitPaarVerweis(kpi(SPEICHER_KPI.wirkungsgrad, n0(wirkungsgradWert), '%'), wirkungsgradWert)
      // R15-5a: Netzladung-Kosten als reiner AUSWEIS — die Energie läuft über
      // den Hauszähler, die Kosten stecken bereits in den Netzbezug-Kosten der
      // Anlage (kein neuer Kostenposten, sonst Doppelzählung).
      const nlPreis = z.effektiver_ladepreis_cent ?? z.arbitrage_avg_preis_cent
      if (z.eta_degradation_alarm) wirkungsgradKpi.color = 'red'
      // ① Alarme (IST-getreu): Degradation + Durchsatz-Invariante.
      const hinweise: NonNullable<KompGeraet['hinweise']> = []
      // ⚠ Der Satz nennt NICHT mehr genau eine Ursache (Radiocarbonat, T89667 #294:
      // „Das ich bei ca. 80 % liege, hat nach meiner Meinung mit der reinen
      // AC-Kopplung zu tun ... Das könnte man zusätzlich im Hinweis aufnehmen").
      // Er hatte recht, und eedc weiß es sogar: die Kopplung ist ein erhobenes Feld
      // (#351), und ihr eigener Hint im Formular sagt, dass sie festlegt, WO Ladung
      // und Entladung gemessen werden. Bei AC-Kopplung liegt zwischen beiden Zählern
      // eine Wandlung mehr, sofern hausseitig gezählt wird — dann beschreibt ein
      // niedriger Wert die Messstelle, nicht den Speicher (so auch
      // HANDBUCH_EINSTELLUNGEN „Kopplung — AC oder DC?" und SENSOR-REFERENZ zu
      // `entladung_kwh`). ⛔ Bewusst KEIN zusätzlicher Hinweis und kein Feld-Hint:
      // derselbe eine Satz, nur ohne die falsche Ausschließlichkeit.
      // ⛔ Und bewusst KEINE Ableitung „AC ⇒ Parameter senken": eedc weiß nicht, wo
      // die Zähler des Anwenders sitzen (F-11 — „das kann kein Code beantworten").
      if (z.eta_degradation_alarm && z.ist_wirkungsgrad_prozent != null && z.param_wirkungsgrad_prozent != null) {
        const acGekoppelt = aufgeloesteSpeicherKopplung(inv.parameter, inv.parent_investition_id != null) === 'ac'
        const kopf = `Gemessener Wirkungsgrad (${n1(z.ist_wirkungsgrad_prozent)} %) liegt mehr als 5 Prozentpunkte unter dem gepflegten Wert (${n1(z.param_wirkungsgrad_prozent)} %).`
        const ursachen = acGekoppelt
          ? 'Bei AC-Kopplung enthält die Messung die Wandlung des Batterie-Wechselrichters, sofern Ladung und Entladung hausseitig gezählt werden; sonst kommt die Abweichung von Speicher-Alterung oder von den erfassten Mengen.'
          : 'Möglich sind Speicher-Alterung, die erfassten Mengen oder eine Ladung und Entladung, die von verschiedenen Messstellen kommen.'
        hinweise.push({ ton: 'warning', text: `${kopf} ${ursachen} Wert prüfen, ggf. Parameter anpassen.` })
      }
      if (z.durchsatz_inkonsistent) {
        hinweise.push({ ton: 'warning', text: 'Die kumulierte Entladung übersteigt die kumulierte Ladung — über die gesamte Historie physikalisch unmöglich. Bitte die erfassten Lade- und Entlade-Werte prüfen (beim Datenübertrag leicht vertauscht).' })
      }
      // N127 / P4: ohne gepflegte Kapazität stehen Vollzyklen und Zyklen/Monat
      // auf „—" statt auf einer Zahl, die aus 10 kWh Annahme entstand. Der
      // Grund gehört sichtbar daneben, sonst liest sich das „—" wie ein Bug.
      if (z.kapazitaet_fehlt) {
        hinweise.push({ ton: 'warning', text: 'Für diesen Speicher ist keine Kapazität gepflegt — Vollzyklen und Zyklen pro Monat lassen sich daraus nicht berechnen. Kapazität in den Einstellungen unter Investitionen nachtragen.' })
      }
      return {
        inv, label: inv.bezeichnung,
        monatswerte: md.length,
        status: [
          kpi(SPEICHER_KPI.vollzyklen, n0(z.vollzyklen)),
          wirkungsgradKpi,
          mitVerweis(kpi(SPEICHER_KPI.durchsatz, energie(z.gesamt_entladung_kwh).wert, energie(z.gesamt_entladung_kwh).einheit), verweisEntladung),
          mitPaarVerweis(kpi(SPEICHER_KPI.ersparnis, n0(z.ersparnis_euro), '€'), z.ersparnis_euro),
        ],
        hinweise: hinweise.length ? hinweise : undefined,
        // ① Kennzahlen (IST-Summary-Karten): Ladung/Entladung gesamt, Zyklen/Monat, Verlust.
        kennzahlen: {
          titel: 'Kennzahlen', kpis: [
            mitVerweis(k('Ladung gesamt', n0(z.gesamt_ladung_kwh), 'kWh', 'blue', Battery), verweisLadung),
            mitVerweis(k('Entladung gesamt', n0(z.gesamt_entladung_kwh), 'kWh', 'green', Zap), verweisEntladung),
            // A6 (K-3): Der Divisor stand auf keiner Fläche — „Anzahl Monate"
            // war eine Division, deren zweite Zahl nirgends zu sehen war.
            // `zyklen_monate` ist DERSELBE Wert, mit dem das Backend
            // `zyklen_pro_monat` bildet (die Monate, deren Entladung in den
            // Vollzyklen zählt; 22.12.2026) — keine Client-Rechnung.
            mitPaarVerweis(k('Zyklen/Monat', n1(z.zyklen_pro_monat), undefined, 'purple', Activity, {
              formel: 'Vollzyklen ÷ Monate mit Entladung',
              berechnung: (z.vollzyklen != null && z.zyklen_monate > 0)
                ? `${n1(z.vollzyklen)} Vollzyklen ÷ ${z.zyklen_monate} ${z.zyklen_monate === 1 ? 'Monat' : 'Monate'}`
                : undefined,
            }), z.zyklen_pro_monat, verweisEntladung),
            // Päckchen BB: die Differenz kommt aus dem Backend (`zusammenfassung.verlust_kwh`, Layer `speicher_bilanz`).
            mitPaarVerweis(k('Verlust', n0(z.verlust_kwh), 'kWh', 'gray', TrendingUp, { formel: 'Ladung − Entladung' }), z.verlust_kwh),
          ],
        },
        // ① Sekundär: Arbitrage (Netzladung) — schlanker Hinweis, Tiefe in #142/B11 (K-O2).
        sekundaer: (z.arbitrage_faehig && z.arbitrage_kwh > 0) ? {
          titel: 'Arbitrage (Netzladung)',
          kpis: [
            k('Netzladung', n0(z.arbitrage_kwh), 'kWh', 'red', Zap),
            k('Ø Ladepreis', n1(nlPreis), 'ct/kWh', 'yellow', Euro),
            // Päckchen BB: Menge × Ø-Ladepreis im Backend (`zusammenfassung.netzladung_kosten_euro`); ohne Preis null.
            k('Netzladung-Kosten', z.netzladung_kosten_euro != null ? n2(z.netzladung_kosten_euro) : '—', '€', 'red', Euro, {
              subtitle: 'in den Netzbezug-Kosten enthalten',
              formel: 'Netzladung × Ø Ladepreis — reiner Ausweis, kein zusätzlicher Kostenposten',
            }),
            k('Arbitrage-Gewinn', n0(z.arbitrage_gewinn_euro), '€', 'green', TrendingUp),
          ],
        } : undefined,
        // ② Verknüpfung (dünn): ZWEI Zeilen, seit #351 bewusst getrennt.
        // „Zuordnung" ist die Struktur (rechnet als Teil des PV-Systems oder
        // eigenständig), „Kopplung" die Bauform. Bis v4.0.8 gab es nur die
        // Zuordnung und sie musste beides tragen — ein AC-Speicher am Hybrid-
        // Wechselrichter war dadurch nicht abbildbar (JayJay, Forum v4.0.0).
        struktur: {
          art: 'referenz',
          zeilen: [
            inv.parent_investition_id != null
              ? {
                label: 'Zuordnung',
                wert: invs.find((i) => i.id === inv.parent_investition_id)?.bezeichnung ?? '—',
                hinweis: 'Einem Wechselrichter zugeordnet — die Wirtschaftlichkeit wird als Teil des PV-Systems gerechnet.',
              }
              : {
                label: 'Zuordnung',
                wert: 'Eigenständig',
                hinweis: 'Keinem Wechselrichter zugeordnet — eigene Wirtschaftlichkeits-Rechnung.',
              },
            (() => {
              const gepflegt = speicherParameter(inv.parameter).kopplung
              const kopplung = aufgeloesteSpeicherKopplung(inv.parameter, inv.parent_investition_id != null)
              return {
                label: 'Kopplung',
                wert: SPEICHER_KOPPLUNG_LABELS[kopplung],
                hinweis: gepflegt
                  ? 'Bestimmt, an welcher Stelle Ladung und Entladung gemessen werden — bei AC-Kopplung hausseitig hinter dem Batterie-Wechselrichter, bei DC-Kopplung am Batterie-Anschluss.'
                  : 'Nicht gepflegt — aus der Zuordnung abgeleitet. Bei einem AC-Speicher am Hybrid-Wechselrichter in der Investitionspflege nachtragen.',
              }
            })(),
          ],
        } as KompStruktur,
        aufteilung: z.gesamt_ladung_kwh != null && z.gesamt_ladung_kwh > 0 && z.pv_ladung_kwh != null ? {
          titel: 'Ladung nach Quelle', segmente: [
            { label: 'PV-Ladung', wert: z.pv_ladung_kwh, farbe: SEG.pv },
            { label: 'Netz-Ladung', wert: z.arbitrage_kwh ?? 0, farbe: SEG.netz },
          ],
        } : undefined,
        // ⛔ N-448: KEIN `verlauf`/`vergleich` für diesen Typ. `KomponentenTypV4`
        // entscheidet die Registry ZUERST (`analyse?.verlauf ? … : g.verlauf ? …`),
        // und `komponentenAnalyse.tsx` setzt für ihn beide Schlüssel — ein Zweig
        // hier wäre unerreichbar. Der WP-Zweig bildete zuletzt die Jahressumme
        // WÄRME, während die sichtbare Sicht Strom bzw. Arbeitszahl zeigt: andere
        // Größe, andere Achse, und niemand hätte es gemerkt, wenn die Weiche kippt.
        // Die Probe dazu: `komponentenAdapter.registry-tote-zweige.test.tsx`.
        // Wirtschaftlichkeit = Ertrags-Zusammensetzung: Eigenverbrauchs-Ersparnis
        // (höhere PV-Nutzung) + Arbitrage-Gewinn (Netzladung billig → teuer), wenn vorhanden.
        // #358: Der erste Posten ist die PV-HÄLFTE (`pv_anteil_euro`), nicht die
        // Gesamt-Ersparnis — sonst steckte die netzgeladene Energie in beiden
        // Posten und die Aufstellung summierte über die tatsächliche Ersparnis
        // hinaus. Σ Posten = `ersparnis_euro`.
        wirtschaftlichkeit: (z.ersparnis_euro ?? 0) > 0 || (z.arbitrage_gewinn_euro ?? 0) > 0 ? {
          posten: [
            { label: 'Eigenverbrauchs-Ersparnis', euro: z.pv_anteil_euro ?? z.ersparnis_euro, farbe: SEG.ev, hinweis: 'erhöhter PV-Eigenverbrauch' },
            ...(z.arbitrage_faehig && (z.arbitrage_gewinn_euro ?? 0) > 0
              ? [{ label: 'Arbitrage-Gewinn', euro: z.arbitrage_gewinn_euro, farbe: SEG.netz, hinweis: 'günstig laden, teuer nutzen' }]
              : []),
          ],
        } : undefined,
      }
      })
    },
  },

  waermepumpe: {
    async fetch(anlageId) {
      const ds = await investitionenApi.getWaermepumpeDashboard(anlageId)
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md }) => {
      // ① Sekundär: getrennte JAZ (W-4) + #238 Starts/Betriebsstunden — nur was gepflegt ist.
      //
      // ⚠ **Der Grund steht jetzt neben dem „—", nicht nur die fehlende Zahl**
      // (S3). Bis 26.08.2026 lieferte das Backend hier eine **0**, wo die Zahl
      // gesperrt war — „Arbeitszahl null" statt „unbekannt", und die Kachel
      // erschien mit einer Aussage, die niemand gemeint hatte. Jetzt kommt
      // `null` plus Grund; die Kachel erscheint auch dann, weil ein erklärtes
      // „—" mehr sagt als eine fehlende Kachel.
      const sek: KpiStripItem[] = []
      // ⭐ Der gesperrte Fall nutzt `unbewertet` — die SoT-Bauform für
      // „abgeleitete Kennzahl ohne Quelle" (Konzept Sonstiger Erzeuger,
      // Gernot 2026-06-22). Sie existierte bereits und trägt genau diesen Fall:
      // Wert „—", neutrale Farbe, Grund als Zweitzeile. Eine eigene Variante
      // daneben wäre die zweite Komponente für ein bestehendes Muster (Regel 0a).
      // ⭐ A6 (N-365): `zaehler`/`nenner` sind die Zahlen, mit denen der LAYER
      // gerechnet hat — sie kommen fertig aus der Antwort und werden hier NICHT
      // gebildet. ⛔ Nicht, weil ein Abzug drinsteckte (je Funktion zieht der
      // Layer bewusst nichts ab, SOLL-§9-E7), sondern weil er entscheidet, OB
      // es eine Zahl geben darf: bei abgeleiteter Wärme oder einer
      // Abgrenzungs-Störung stehen `gesamt_strom_heizen_kwh` und die Wärme
      // weiter in derselben Antwort, die Arbeitszahl aber ist gesperrt. Ein
      // hier gebauter Quotient zeigte dann eine Rechnung, die es nicht geben
      // darf — neben einem „—" mit Grund. Dieselbe Haltung wie an der
      // Gesamt-Arbeitszahl in `KomponentenSektionen`.
      const jazJeFunktion = (
        wert: number | null | undefined, grund: string | null | undefined,
        label: string, parkSchluessel: string, farbe: KomponentenColor, icon: typeof Flame, formel: string,
        zaehler?: number | null, nenner?: number | null,
      ) => {
        if (wert != null) {
          // Ohne beide Zahlen bleibt die Herleitung leer, statt eine halbe
          // Rechnung zu zeigen — A3-Kopplung, Präzedenz `MonatBilanz`.
          const berechnung = (zaehler != null && nenner != null)
            ? `${n1(zaehler)} kWh ÷ ${n1(nenner)} kWh`
            : undefined
          sek.push({ ...k(label, formatEffizienz(wert).wert, undefined, farbe, icon, { formel, berechnung }), parkSchluessel })
        } else if (grund) {
          // `color` wird von `unbewertet` auf 'gray' überschrieben — die
          // Farbrolle der Kennzahl gilt nur, wo es eine Zahl gibt.
          sek.push({ ...unbewertet({ title: label, icon, color: farbe }, grund), parkSchluessel })
        }
      }
      // P-433-3 S2 (#432, E-P3-5): «Arbeitszahl ohne Zusatzheizung» (bis N-882 «AZ …») — die Ausweis-Zahl NEBEN der
      // Arbeitszahl, nur mit Heizstab-Zähler
      // (B2). Wert ODER Grund, Zähler/Nenner und der Herkunfts-Satz kommen fertig aus dem Layer (H-B bleibt die
      // Hauptzahl, Ersparnis und CO₂ lesen sie nicht).
      if (z.gesamt_heizstab_kwh != null) {
        if (z.jaz_ohne_zusatzheizung != null) {
          sek.push({ ...k(ARBEITSZAHL_JE_FUNKTION.ohneZusatzheizung, formatEffizienz(z.jaz_ohne_zusatzheizung).wert, undefined, 'orange', WP_KPI.jaz.icon, {
            subtitle: z.jaz_ohne_zusatzheizung_hinweis ?? undefined,
            formel: '(Wärme − Heizstab-Strom) ÷ (Strom − Heizstab-Strom)',
            // P-433-3 S3-9: dieselbe Herleitung wie am Tag («Je Funktion»), eine Formatierungsstelle.
            berechnung: herleitungMengen(z.jaz_ohne_zusatzheizung_zaehler_kwh, z.jaz_ohne_zusatzheizung_nenner_kwh)
              ?? undefined,
          }), parkSchluessel: ARBEITSZAHL_PARK_SCHLUESSEL.ohneZusatzheizung })
        } else if (z.jaz_ohne_zusatzheizung_grund) {
          sek.push({
            ...unbewertet({ title: ARBEITSZAHL_JE_FUNKTION.ohneZusatzheizung, icon: WP_KPI.jaz.icon, color: 'orange' }, z.jaz_ohne_zusatzheizung_grund),
            parkSchluessel: ARBEITSZAHL_PARK_SCHLUESSEL.ohneZusatzheizung,
          })
        }
      }
      jazJeFunktion(z.jaz_heizen, z.jaz_heizen_grund, ARBEITSZAHL_JE_FUNKTION.heizen, ARBEITSZAHL_PARK_SCHLUESSEL.heizen,
        'orange', Flame, 'Heizwärme ÷ Strom Heizen',
        z.jaz_heizen_zaehler_kwh, z.jaz_heizen_nenner_kwh)
      jazJeFunktion(z.jaz_warmwasser, z.jaz_warmwasser_grund, ARBEITSZAHL_JE_FUNKTION.warmwasser,
        ARBEITSZAHL_PARK_SCHLUESSEL.warmwasser, 'cyan', Droplet, 'Warmwasser ÷ Strom Warmwasser',
        z.jaz_warmwasser_zaehler_kwh, z.jaz_warmwasser_nenner_kwh)
      // W-5: „Arbeitszahl Kühlen" (bis N-882 „JAZ Kühlen"), nicht „SEER" — dieselbe Bauform, andere Größe.
      // Farbe `blue`: Die KPI-Palette kennt kein `sky` (die Rollenfarbe der
      // Kühlung in `ROLLEN_BG`), und `cyan` trägt hier schon das Warmwasser.
      // `blue` ist von beiden Nachbarn unterscheidbar — keine neue Farbe für
      // eine Achse, die es in der Palette nicht gibt.
      jazJeFunktion(z.jaz_kuehlen, z.jaz_kuehlen_grund, ARBEITSZAHL_JE_FUNKTION.kuehlen, ARBEITSZAHL_PARK_SCHLUESSEL.kuehlen,
        'blue', Snowflake, 'Kältemenge ÷ Strom Kühlen',
        z.jaz_kuehlen_zaehler_kwh, z.jaz_kuehlen_nenner_kwh)
      if (z.kompressor_starts_summe_erfasst != null) sek.push(k('Kompressor-Starts', n0(z.kompressor_starts_summe_erfasst), undefined, 'purple', Power, {
        subtitle: z.kompressor_starts_max_tag != null ? `Max/Tag: ${n0(z.kompressor_starts_max_tag)}` : undefined,
        berechnung: z.kompressor_starts_gesamt != null ? `Zählerstand (Lebensdauer): ${n0(z.kompressor_starts_gesamt)}` : undefined,
      }))
      if (z.betriebsstunden_summe_erfasst != null) sek.push(k('Betriebsstunden', n0(z.betriebsstunden_summe_erfasst), 'h', 'blue', Clock, {
        subtitle: z.betriebsstunden_max_tag != null ? `Max/Tag: ${fmtStundenDauer(z.betriebsstunden_max_tag)}` : undefined,
      }))
      if (z.oe_laufzeit_pro_start_h != null) sek.push(k('Ø Laufzeit/Start', fmtStundenDauer(z.oe_laufzeit_pro_start_h), undefined, 'gray', Clock, { formel: 'Betriebsstunden ÷ Kompressor-Starts' }))
      if (z.starts_pro_betriebsstunde != null) sek.push(k('Starts/Betriebsstunde', n2(z.starts_pro_betriebsstunde), undefined, 'gray', Activity, { formel: 'Kompressor-Starts ÷ Betriebsstunden' }))
      // Gemeinsame Skalen-Referenz für Wärme+Strom (größerer Wert bestimmt kWh/MWh).
      const wpEnergieRef = Math.max(z.gesamt_waerme_kwh ?? 0, z.gesamt_stromverbrauch_kwh ?? 0)
      return {
        inv, label: inv.bezeichnung,
        monatswerte: md.length,
        status: [
          // W-15: Die Gesamt-Arbeitszahl trägt jetzt dieselben zwei Zusätze wie
          // die getrennten daneben — den **Grund**, wenn es sie nicht gibt, und
          // den **Heizstab-Satz**, wenn sie unter 2 liegt. Beides kommt seit dem
          // 26.08. aus dem Layer; der Endpoint rechnete vorher selbst und konnte
          // deshalb keines von beidem liefern. ⭐ Genau diesen Satz sagt die
          // Melder-Antwort an dietmar1968 für **diese** Fläche zu.
          // N-882: «Arbeitszahl» (Gesamt, `ARBEITSZAHL_TITEL.gesamt`); die Park-ID bleibt `kpi:status-jaz`.
          z.durchschnitt_cop == null && z.durchschnitt_cop_grund
            ? { ...unbewertet({ ...WP_KPI.jaz, title: ARBEITSZAHL_TITEL.gesamt }, z.durchschnitt_cop_grund),
                parkSchluessel: ARBEITSZAHL_PARK_SCHLUESSEL.gesamt }
            : {
                ...kpi({ ...WP_KPI.jaz, title: ARBEITSZAHL_TITEL.gesamt }, formatEffizienz(z.durchschnitt_cop).wert),
                parkSchluessel: ARBEITSZAHL_PARK_SCHLUESSEL.gesamt,
                ...(z.durchschnitt_cop_hinweis
                  ? { subtitle: z.durchschnitt_cop_hinweis } : {}),
              },
          // Wärme+Strom an EINER Referenz skaliert (kein kWh/MWh-Mix im Strip, C3).
          //
          // B3/H-2 (SOLL §3.3 Hub-Zeile: „zusätzlich die Herkunft jeder Zahl";
          // §6 Präzisierung 05.09.2026): Eine aus Strom × JAZ **geschätzte** Wärme
          // stand hier als nackte Zahl neben gemessenen — nur die gesperrte
          // Arbeitszahl verriet es. Jetzt trägt die Kachel die Herkunft, und
          // Ersparnis wie CO₂ den Vorbehalt; beide Sätze kommen fertig aus dem
          // Layer, gemessene Wärme bleibt ohne Zusatz (vertraute Anzeige).
          {
            ...kpi(WP_KPI.waerme, energie(z.gesamt_waerme_kwh, wpEnergieRef).wert, energie(z.gesamt_waerme_kwh, wpEnergieRef).einheit),
            ...(z.waerme_abgeleitet && z.waerme_herkunft ? { subtitle: z.waerme_herkunft } : {}),
          },
          kpi(WP_KPI.strom, energie(z.gesamt_stromverbrauch_kwh, wpEnergieRef).wert, energie(z.gesamt_stromverbrauch_kwh, wpEnergieRef).einheit),
          {
            ...kpi(WP_KPI.ersparnis, n0(z.ersparnis_euro), '€'),
            ...(z.ersparnis_vorbehalt ? { subtitle: z.ersparnis_vorbehalt } : {}),
          },
        ],
        sekundaer: sek.length ? { titel: 'Betrieb & getrennte Arbeitszahlen', kpis: sek } : undefined,
        // ① CO₂-Ersparnis gegenüber fossiler Heizung (IST-getreu, eigene Kennzahl).
        kennzahlen: z.co2_ersparnis_kg != null ? {
          titel: 'Umwelt', kpis: [k('CO₂-Ersparnis', n0(z.co2_ersparnis_kg), 'kg', 'green', Leaf, {
            // B3/H-2: derselbe Vorbehalt wie an der Ersparnis — das CO₂ folgt aus
            // derselben Wärme.
            subtitle: z.ersparnis_vorbehalt ? `vs. fossile Heizung — ${z.ersparnis_vorbehalt}` : 'vs. fossile Heizung',
          })],
        } : undefined,
        // N-379 / SOLL §3.3/S2 — „Ein Balken sagt, was er zeigt."
        // Aufteilung, Verlauf-Legende und Jahresvergleich standen als FESTES
        // Paar Heizung/Warmwasser da, unabhängig vom Gerät. An einer
        // Split-Klimaanlage gibt es keinen Warmwasserkreis (N-304) — dietmar1968
        // sah dort „Warmwasser 889 kWh · 100 %" (T89667 #295); an einer
        // Wärmepumpe ohne Warmwasser-Zähler stand eine Dauer-Null (8ear, #404).
        //
        // ⚠ **Die Achse fällt weg, die Menge nicht.** Das Backend liest
        // `warmwasser_kwh` an so einem Gerät gar nicht erst (`get_wp_warmwasser_kwh`),
        // deshalb sind die Summen hier bereits ohne sie — hier fällt nur noch die
        // leere Beschriftung. ⛔ Kein „fehlt"-Hinweis: Abdeckung ist Sache des
        // Daten-Checkers, nicht dieses Blocks.
        //
        // `!== false` statt `=== true`: eine ältere Antwort ohne das Feld zeigt
        // unverändert beide Achsen.
        //
        // B3/N-391 (05.09.2026): **Nur mit beiden Achsen.** Ohne Warmwasser-Achse
        // hatte der Balken EIN Segment „Heizung · 100 %" — an einem Gerät mit einem
        // Gesamt-Wärmemengenzähler (Lage B in N-391) ist das die Behauptung, alles
        // sei Heizung, und die kann eedc nicht wissen. Ein Balken mit einem Segment
        // teilt nichts auf; die Menge steht in der Kachel darüber.
        //
        // ⭐ **Die Modellfrage ist seit dem 14.09.2026 entschieden** (N-391, Weg 1):
        // Der gemeinsame Zähler bekommt ein eigenes Feld *Wärme gesamt*, keinen
        // Schalter. Wer es pflegt, hat `gesamt_heizenergie_kwh` = 0 — dieser Zweig
        // greift dann aus dem zweiten Grund nicht, und die Menge steht als
        // *Wärme erzeugt* in der Kachel.
        //
        // N-682 (11.10.2026, KONZEPT-WAERME-KLIMA K1 + N-673): **Nur mit einer
        // Heizmenge.** Mit *Wärme gesamt* und einem eigenen Warmwasser-Zähler
        // ist die Heizwärme „keine Angabe" (N-673) — ihre Summe hier also 0,
        // und der Balken zeigte „Heizung 0 kWh · Warmwasser 100 %" unter
        // „Wärme erzeugt 300 kWh". Das ist dieselbe Behauptung wie im B3-Fall,
        // nur mit dem anderen Zweck: ein Segment allein teilt nichts auf. Die
        // Menge steht in der Kachel; ein Hinweis „nicht aufgeteilt" kommt nicht
        // dazu — Abdeckung ist Sache des Daten-Checkers (s. o.). Eine gemessene
        // Warmwasser-0 neben einer Heizmenge bleibt ein Balken (HANDBUCH
        // WÄRME/KLIMA: „auch mit dem Wert 0 … eine Messung").
        aufteilung: (z.hat_warmwasser_achse !== false && z.gesamt_heizenergie_kwh > 0) ? {
          titel: 'Wärme nach Zweck', segmente: [
            { label: 'Heizung', wert: z.gesamt_heizenergie_kwh, farbe: SEG.heizung },
            { label: 'Warmwasser', wert: z.gesamt_warmwasser_kwh, farbe: SEG.warmwasser },
          ],
        } : undefined,
        // ⛔ N-448: KEIN `verlauf`/`vergleich` für diesen Typ. `KomponentenTypV4`
        // entscheidet die Registry ZUERST (`analyse?.verlauf ? … : g.verlauf ? …`),
        // und `komponentenAnalyse.tsx` setzt für ihn beide Schlüssel — ein Zweig
        // hier wäre unerreichbar. Der WP-Zweig bildete zuletzt die Jahressumme
        // WÄRME, während die sichtbare Sicht Strom bzw. Arbeitszahl zeigt: andere
        // Größe, andere Achse, und niemand hätte es gemerkt, wenn die Weiche kippt.
        // Die Probe dazu: `komponentenAdapter.registry-tote-zweige.test.tsx`.
      }
      })
    },
  },

  'e-auto': {
    async fetch(anlageId) {
      const ds = await investitionenApi.getEAutoDashboard(anlageId)
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md }) => ({
        inv, label: inv.bezeichnung,
        // N-564: nur erfasste Monatszeilen — eine Anzeigezeile „aus Wallbox-Rest" ist kein
        // erfasster Monat; der N-247-Hinweis „keine Monatswerte" bleibt damit wie bisher.
        monatswerte: md.filter((m) => !istRestZeile(m)).length,
        // E-15 (Stufe 2b): die Fahrzeugart am Geräte-Selektor (Elektroauto ist die Vorgabe und bleibt ohne Badge) und
        // der Grund einer fehlenden Ersparnis beim Hybrid bzw. Gast.
        selektorBadge: fahrzeugartBadge(z.fahrzeugart),
        hinweise: eautoFahrzeugartHinweise(z.fahrzeugart, z.monate_ohne_km),
        status: [
          // E-16 (Stufe 2b): beim Plug-in-Hybrid «Elektrisch gefahren» — Cockpit → Monat (dieselbe Vorlage) summiert alle
          // Autos und bleibt «Gefahren».
          kpi({ ...EAUTO_KPI.gefahren, title: gefahrenLabel(z.fahrzeugart, false) }, n0(z.gesamt_km), 'km'),
          kpi(EAUTO_KPI.verbrauch, n1(z.durchschnitt_verbrauch_kwh_100km), 'kWh/100km'),
          // N-569-Ergänzung: „davon aus dem Speicher" als Unterzeile — nur mit Wert > 0.
          { ...kpi(EAUTO_KPI.pvAnteil, n0(z.pv_anteil_heim_prozent), '%'),
            ...(speicherUnterzeile(z.speicher_anteil_heim_prozent) ? { subtitle: speicherUnterzeile(z.speicher_anteil_heim_prozent) } : {}) },
          kpi(EAUTO_KPI.ersparnis, n0(z.ersparnis_vs_benzin_euro), '€'),
        ],
        // ① CO₂-Ersparnis vs. Verbrenner (IST-getreu, eigene Kennzahl). E-16 (Stufe 2a/2b): die Kacheln
        //    «Verbrenner-Anteil» und «Kraftstoffkosten» des Plug-in-Hybrids sind entfallen — eedc schätzt keinen Fahranteil.
        kennzahlen: z.co2_ersparnis_kg != null ? {
          titel: 'Umwelt', kpis: [
            k('CO₂-Ersparnis', n0(z.co2_ersparnis_kg), 'kg', 'green', Leaf, { subtitle: 'vs. Verbrenner' }),
          ],
        } : undefined,
        aufteilung: z.gesamt_ladung_kwh > 0 ? {
          titel: 'Ladequellen', segmente: [
            { label: 'PV', wert: z.ladung_pv_kwh, farbe: SEG.pv },
            { label: 'Netz', wert: z.ladung_netz_kwh, farbe: SEG.netz },
            { label: 'Extern', wert: z.ladung_extern_kwh, farbe: SEG.extern },
          ],
        } : undefined,
        // ⛔ N-448: KEIN `verlauf`/`vergleich` für diesen Typ. `KomponentenTypV4`
        // entscheidet die Registry ZUERST (`analyse?.verlauf ? … : g.verlauf ? …`),
        // und `komponentenAnalyse.tsx` setzt für ihn beide Schlüssel — ein Zweig
        // hier wäre unerreichbar. Der WP-Zweig bildete zuletzt die Jahressumme
        // WÄRME, während die sichtbare Sicht Strom bzw. Arbeitszahl zeigt: andere
        // Größe, andere Achse, und niemand hätte es gemerkt, wenn die Weiche kippt.
        // Die Probe dazu: `komponentenAdapter.registry-tote-zweige.test.tsx`.
        // ③ Sub-Komponente: V2H (Vehicle-to-Home) — nur wenn entladen wurde.
        subKomponente: (z.v2h_entladung_kwh ?? 0) > 0 ? {
          titel: 'Vehicle-to-Home (V2H)',
          kpis: [
            k('V2H Entladung', n1(z.v2h_entladung_kwh), 'kWh', 'purple', Battery),
            k('V2H Ersparnis', n0(z.v2h_ersparnis_euro), '€', 'green', TrendingUp),
          ],
        } : undefined,
      }))
    },
  },

  wallbox: {
    async fetch(anlageId) {
      const ds = await investitionenApi.getWallboxDashboard(anlageId)
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md }) => ({
        inv, label: inv.bezeichnung,
        monatswerte: md.length,
        status: [
          kpi(WALLBOX_KPI.heimladung, energie(z.gesamt_heim_ladung_kwh).wert, energie(z.gesamt_heim_ladung_kwh).einheit),
          kpi(WALLBOX_KPI.pvAnteil, n0(z.pv_anteil_prozent), '%'),
          kpi(WALLBOX_KPI.ladevorgaenge, n0(z.gesamt_ladevorgaenge)),
          kpi(WALLBOX_KPI.ersparnis, n0(z.ersparnis_vs_extern_euro), '€'),
        ],
        // E-17 / E-19 Satz 2 (Stufe 2b): «Nicht zugeordnet» und «Gastfahrzeuge» — Verbrauch der Wallbox neben der
        // Heimladung der eigenen Autos (nicht in Kosten und Ersparnis); nur mit Wert > 0.
        kennzahlen: emobRestGastZeilen(z).length > 0 ? {
          titel: 'Weitere Ladung an der Wallbox',
          kpis: emobRestGastZeilen(z).map((r) => k(r.titel, n0(r.kwh), 'kWh', 'gray', Zap, {
            subtitle: (r.pvKwh != null && r.netzKwh != null ? `PV ${n0(r.pvKwh)} · Netz ${n0(r.netzKwh)} kWh · ` : '')
              + r.hinweis,
            subtitleUmbruch: true,
          })),
        } : undefined,
        aufteilung: z.gesamt_heim_ladung_kwh > 0 ? {
          titel: 'Heimladung nach Quelle', segmente: [
            { label: 'PV', wert: z.ladung_pv_kwh, farbe: SEG.pv },
            { label: 'Netz', wert: z.ladung_netz_kwh, farbe: SEG.netz },
          ],
        } : undefined,
        // ② Verknüpfung (dünn): PV/Netz-Split ist aus E-Auto-Ladedaten abgeleitet (IST-treu);
        //    die eigene Heimladung/Vorgänge-Zeitreihe steht in der Wallbox-IMD.
        struktur: {
          art: 'referenz',
          zeilen: [{ label: 'PV/Netz-Aufteilung', wert: 'aus E-Auto-Ladedaten', hinweis: 'Die PV-/Netz-Aufteilung der Heimladung wird aus den E-Auto-Ladedaten dieser Anlage abgeleitet.' }],
        } as KompStruktur,
        // ④ Verlauf: Heimladung je Monat (PV/Netz-Split nur als Gesamt-Aufteilung, s. ①).
        verlauf: md.length ? {
          bars: [{ key: 'heim', label: 'Heimladung', farbe: CHART_COLORS.emobLadung }],
          rows: rowsAusMd(md, [{ key: 'heim', wert: (vd) => vd.ladung_kwh }]),
        } : undefined,
        vergleich: md.length ? {
          label: 'Heimladung', einheit: 'kWh', farbe: CHART_COLORS.emobLadung,
          jahre: jahresSummen(md, (vd) => vd.ladung_kwh),
        } : undefined,
      }))
    },
  },

  balkonkraftwerk: {
    async fetch(anlageId) {
      const ds = await investitionenApi.getBalkonkraftwerkDashboard(anlageId)
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md, monatsreihe: reihe }) => ({
        inv, label: inv.bezeichnung,
        // N-664: ein BKW ohne eigenen Zähler hat keine Zeile, die Monats-Fakten geben ihm trotzdem Monate
        // (kWp-Anteil) — dann ist der Hub nicht leer und der Leer-Grund (N-247) stünde über gefüllten Blöcken.
        monatswerte: md.length || reihe.length,
        // N-664 / N-671: woher die Erzeugung kommt, wenn nicht aus der eigenen Messung.
        hinweise: bkwHerkunftHinweise(z),
        status: [
          {
            ...kpi(BKW_KPI.erzeugung, n0(z.gesamt_erzeugung_kwh), 'kWh'),
            ...((z.erzeugung_aus_anlagenwert_kwh ?? 0) > 0 ? { subtitle: KWP_ANTEIL_GESCHAETZT } : {}),
          },
          kpi(BKW_KPI.eigenverbrauch, n0(z.eigenverbrauch_quote_prozent), '%'),
          kpi(BKW_KPI.ersparnis, n0(z.gesamt_ersparnis_euro), '€'),
          kpi(BKW_KPI.spezErtrag, n0(z.spezifischer_ertrag_kwh_kwp), 'kWh/kWp'),
        ],
        // ① IST-Summary-Karten: CO₂, Eigenverbrauch-Summe, Einspeisung, entgangener
        //    Erlös (unvergütete BKW-Einspeisung; Wert und Annahme-Satz rechnet das Backend, Päckchen Z2).
        kennzahlen: {
          titel: 'Kennzahlen', kpis: [
            k('CO₂-Ersparnis', n0(z.co2_ersparnis_kg), 'kg', 'green', Leaf, { subtitle: 'Eigenverbrauch × 0,4 kg/kWh' }),
            k('Eigenverbrauch', n0(z.gesamt_eigenverbrauch_kwh), 'kWh', 'green', Zap),
            k('Einspeisung', n0(z.gesamt_einspeisung_kwh), 'kWh', 'orange', TrendingUp, { subtitle: 'unvergütet' }),
            k('Entgangener Erlös', n2(z.entgangener_erloes_euro), '€', 'gray', Euro, { formel: `Einspeisung × ${z.entgangener_erloes_annahme_cent} ct/kWh` }),
          ],
        },
        aufteilung: z.gesamt_erzeugung_kwh > 0 ? {
          titel: 'Verwendung der Erzeugung', segmente: [
            { label: 'Eigenverbrauch', wert: z.gesamt_eigenverbrauch_kwh, farbe: SEG.ev },
            { label: 'Einspeisung', wert: z.gesamt_einspeisung_kwh, farbe: SEG.einspeisung },
          ],
        } : undefined,
        // ⛔ N-448: KEIN `verlauf`/`vergleich` für diesen Typ. `KomponentenTypV4`
        // entscheidet die Registry ZUERST (`analyse?.verlauf ? … : g.verlauf ? …`),
        // und `komponentenAnalyse.tsx` setzt für ihn beide Schlüssel — ein Zweig
        // hier wäre unerreichbar. Der WP-Zweig bildete zuletzt die Jahressumme
        // WÄRME, während die sichtbare Sicht Strom bzw. Arbeitszahl zeigt: andere
        // Größe, andere Achse, und niemand hätte es gemerkt, wenn die Weiche kippt.
        // Die Probe dazu: `komponentenAdapter.registry-tote-zweige.test.tsx`.
        // Wirtschaftlichkeit = Ertrags-Zusammensetzung: 1 Posten (Eigenverbrauchs-
        // Ersparnis); BKW-Einspeisung ist unvergütet → als Hinweis (entgangener Erlös), kein Posten.
        wirtschaftlichkeit: (z.gesamt_ersparnis_euro ?? 0) > 0 ? {
          posten: [{ label: 'Eigenverbrauchs-Ersparnis', euro: z.gesamt_ersparnis_euro, farbe: SEG.ev, hinweis: 'vermiedener Netzbezug' }],
          hinweis: (z.gesamt_einspeisung_kwh ?? 0) > 0
            ? `Einspeisung unvergütet — entgangener Erlös rechnerisch ${n2(z.entgangener_erloes_euro)} € (${z.entgangener_erloes_annahme_cent} ct/kWh).`
            : undefined,
        } : undefined,
        // ③ Sub-Komponente: integrierter Speicher (Eigenschaft des BKW-Wirts).
        subKomponente: z.hat_speicher ? {
          titel: 'Integrierter Speicher',
          hinweis: z.speicher_kapazitaet_wh ? `Kapazität: ${n0(z.speicher_kapazitaet_wh)} Wh` : undefined,
          kpis: [
            k('Ladung', n1(z.speicher_ladung_kwh), 'kWh', 'purple', Battery),
            k('Entladung', n1(z.speicher_entladung_kwh), 'kWh', 'green', Zap),
            k('Effizienz', n1(z.speicher_effizienz_prozent), '%', 'blue', Activity),
          ],
        } : undefined,
      }))
    },
  },

  sonstiges: {
    async fetch(anlageId) {
      const ds = await investitionenApi.getSonstigesDashboard(anlageId)
      return ds.map(({ investition: inv, zusammenfassung: z, monatsdaten: md, monatsreihe: reihe, abgabe_monatsreihe, speicher_monatsreihe }) => {
        // Kategorie-Badge (Selektor-Differenzierung, SoT-Map R3b S7) + Sonderkosten-Alert (IST-getreu).
        const selektorBadge = SONSTIGES_KATEGORIE_LABELS[z.kategorie] ?? 'Sonstiges'
        const hinweise: KompGeraet['hinweise'] = (z.sonderkosten_euro ?? 0) > 0
          ? [{ ton: 'warning', text: `Sonderkosten (Reparaturen, Wartung): ${n2(z.sonderkosten_euro)} €` }]
          : undefined
        if (z.kategorie === 'verbraucher') {
          return {
            inv, label: inv.bezeichnung, selektorBadge, hinweise,
            monatswerte: md.length,
            status: [
              kpi(SONSTIGES_VERBRAUCHER_KPI.verbrauch, n0(z.gesamt_verbrauch_kwh), 'kWh'),
              kpi(SONSTIGES_VERBRAUCHER_KPI.pvAnteil, n0(z.pv_anteil_prozent), '%'),
              kpi(SONSTIGES_VERBRAUCHER_KPI.netzkosten, n0(z.kosten_netz_euro), '€'),
              kpi(SONSTIGES_VERBRAUCHER_KPI.pvErsparnis, n0(z.ersparnis_pv_euro), '€'),
            ],
            aufteilung: (z.bezug_pv_kwh != null || z.bezug_netz_kwh != null) ? {
              titel: 'Strombezug', segmente: [
                { label: 'PV', wert: z.bezug_pv_kwh, farbe: SEG.pv },
                { label: 'Netz', wert: z.bezug_netz_kwh, farbe: SEG.netz },
              ],
            } : undefined,
            // ④ Verlauf: Verbrauch je Monat nach Quelle (PV ⟷ Netz ⟷ nicht aufgeteilt, gestapelt) —
            //    N-645: aus der bewerteten Monatsreihe, s. `verbraucherVerlauf`.
            verlauf: verbraucherVerlauf(reihe),
            vergleich: reihe.length ? {
              label: 'Verbrauch', einheit: 'kWh', farbe: CHART_COLORS.netzbezug,
              jahre: verbraucherJahre(reihe),
            } : undefined,
            // Wirtschaftlichkeit = Ertrags-Zusammensetzung: PV-Ersparnis (PV-Bezug
            // statt Netz) — 1 Posten.
            wirtschaftlichkeit: (z.ersparnis_pv_euro ?? 0) > 0 ? {
              posten: [{ label: 'PV-Ersparnis', euro: z.ersparnis_pv_euro, farbe: SEG.pv, hinweis: 'PV-Bezug statt Netz' }],
            } : undefined,
          }
        }
        if (z.kategorie === 'speicher') {
          return {
            inv, label: inv.bezeichnung, selektorBadge, hinweise,
            monatswerte: md.length,
            status: [
              kpi(SONSTIGES_SPEICHER_KPI.ladung, n0(z.gesamt_ladung_kwh), 'kWh'),
              kpi(SONSTIGES_SPEICHER_KPI.entladung, n0(z.gesamt_entladung_kwh), 'kWh'),
              kpi(SONSTIGES_SPEICHER_KPI.effizienz, n0(z.effizienz_prozent), '%'),
              kpi(SONSTIGES_SPEICHER_KPI.ersparnis, n0(z.ersparnis_euro), '€'),
            ],
            aufteilung: (z.gesamt_ladung_kwh ?? 0) > 0 ? {
              titel: 'Ladung / Entladung', segmente: [
                { label: 'Ladung', wert: z.gesamt_ladung_kwh, farbe: SEG.ladung },
                { label: 'Entladung', wert: z.gesamt_entladung_kwh, farbe: SEG.entladung },
              ],
            } : undefined,
            // ④ Verlauf: Ladung ⟷ Entladung je Monat (wie Haupt-Speicher).
            verlauf: md.length ? {
              bars: [
                { key: 'ladung', label: 'Ladung', farbe: CHART_COLORS.speicherLadung },
                { key: 'entladung', label: 'Entladung', farbe: CHART_COLORS.speicherEntladung },
              ],
              rows: speicherRows(speicher_monatsreihe ?? []),
            } : undefined,
            vergleich: md.length ? {
              label: 'Entladung', einheit: 'kWh', farbe: CHART_COLORS.speicherEntladung,
              jahre: speicherEntladungJahre(speicher_monatsreihe ?? []),
            } : undefined,
            // Wirtschaftlichkeit = Ertrags-Zusammensetzung: Ersparnis durch erhöhten
            // Eigenverbrauch — 1 Posten.
            wirtschaftlichkeit: (z.ersparnis_euro ?? 0) > 0 ? {
              posten: [{ label: 'Eigenverbrauchs-Ersparnis', euro: z.ersparnis_euro, farbe: SEG.ev }],
            } : undefined,
          }
        }
        if (istAbgabeKategorie(z.kategorie)) {
          // #443/N-785 — Abgabe an Dritte (§9.2): weder Eigenverbrauch noch Netz-Einspeisung. Bis 4.2.2 fiel das Gerät
          // hier in die Erzeuger-Sicht (Erzeugung «—», Verlauf aus `erzeugung_kwh`). Keine Ersparnis- und keine CO₂-
          // Kachel; der Erlös steht nur, wenn er am Gerät gepflegt ist (sonst «nicht bewertet» mit dem Backend-Grund).
          const abgabeReihe = abgabe_monatsreihe ?? []
          const erloes = z.erloes_abgabe_euro ?? null
          return {
            inv, label: inv.bezeichnung, selektorBadge, hinweise,
            monatswerte: md.length,
            status: [
              kpi(SONSTIGES_ABGABE_KPI.abgabe, n0(z.gesamt_abgabe_kwh), 'kWh'),
              z.bewertet
                ? kpi(SONSTIGES_ABGABE_KPI.erloes, n2(erloes), '€')
                : unbewertet(SONSTIGES_ABGABE_KPI.erloes, 'Erlös am Gerät nicht gepflegt'),
              kpi(SONSTIGES_ABGABE_KPI.monate, n0(z.monate_mit_abgabe), ''),
            ],
            verlauf: abgabeVerlauf(abgabeReihe),
            vergleich: abgabeReihe.length ? {
              label: 'Abgabe', einheit: 'kWh', farbe: KOMPONENTEN_FARBEN['sonstiges'].hex,
              jahre: abgabeJahre(abgabeReihe),
            } : undefined,
            // Wirtschaftlichkeit = der gepflegte Erlös als EIN Posten; ohne Erlös der Grund aus dem Backend.
            wirtschaftlichkeit: (erloes ?? 0) > 0
              ? { posten: [{ label: 'Erlös aus der Abgabe', euro: erloes, farbe: KOMPONENTEN_FARBEN['sonstiges'].bg }] }
              : z.bewertet ? undefined : { posten: [], nichtBewertet: z.nicht_bewertet_grund ?? '' },
          }
        }
        if (istZaehlerKategorie(z.kategorie)) {
          // #377 — ein Verbrauchszähler wird ERFASST, nicht bewertet.
          //
          // Nur zwei Kennzahlen, und keine davon ist eine Bilanzgröße: der
          // aktuelle Stand und was er sich seit Aufzeichnungsbeginn bewegt hat.
          // Es gibt hier bewusst **keine** Ersparnis-, CO₂- oder PV-Anteil-
          // Kachel: Gas oder Wasser sind Haushaltskosten und gehören nicht in
          // die Rechnung der PV-Anlage. Vier Kacheln mit Nullen zu füllen wäre
          // der v4.0.17-Befund von der Klimaanlage.
          const einheit = (z.einheit as string) ?? ''
          const monatsverbrauch = (z.monatsverbrauch ?? []) as Array<{
            jahr: number; monat: number; verbrauch: number
          }>
          return {
            inv, label: inv.bezeichnung, selektorBadge,
            // Der GRUND gehört auf die Fläche, nicht nur in die Antwort: Ohne
            // ihn fehlt der Wirtschaftlichkeits-Block einfach, und der
            // Anwender sieht nicht, ob eedc nichts weiß oder bewusst nichts
            // sagt. Das ist der Unterschied zwischen „unbekannt" und „nicht
            // anwendbar" (v4.0.17-Muster).
            hinweise: [
              ...(hinweise ?? []),
              {
                ton: 'info' as const,
                text: (z.nicht_bewertet_grund as string) ?? '',
              },
            ].filter((h) => h.text),
            monatswerte: md.length,
            status: [
              kpi(SONSTIGES_ZAEHLER_KPI.stand, n1(z.stand_ende), einheit),
              kpi(SONSTIGES_ZAEHLER_KPI.verbrauch, n1(z.differenz), einheit),
            ],
            // ④ Verlauf: der Verbrauch JE MONAT — eine Flussgröße, deshalb
            // Balken. Der Stand selbst wäre hier falsch dargestellt: eine
            // monoton steigende Bestandsgröße als Balkenreihe lädt dazu ein,
            // sie zu addieren. Die Stand-Linie steht in Cockpit Tag/Monat/Jahr.
            verlauf: monatsverbrauch.length ? {
              einheit,
              bars: [{ key: 'verbrauch', label: 'Verbrauch', farbe: KOMPONENTEN_FARBEN['sonstiges'].hex }],
              rows: monatsverbrauch.map((r) => ({
                // MONAT_KURZ ist 1-basiert (Index 0 = leer) — wie `rowsAusMd` oben (N-648).
                name: `${MONAT_KURZ[r.monat]} ${String(r.jahr).slice(2)}`,
                verbrauch: r.verbrauch,
              })),
            } : undefined,
            // Keine `aufteilung` (es gibt keine zwei Seiten) und keine
            // `wirtschaftlichkeit` (nicht anwendbar, nicht bloß unbekannt).
          }
        }
        // Default: Erzeuger. Sonstiger Erzeuger (BHKW/Pellet/Brennstoffzelle) speist
        // hinter den Hauszähler → seine Erzeugung zählt in die Netzpunkt-Bilanz
        // (EV/Autarkie, Backend v3.45.4). Die GERÄTESCHARFE Identität bleibt aber
        // getrennt: ohne Brennstoffmodell sind CO₂-Ersparnis und Wirtschaftlichkeit
        // nicht bewertbar (kein Fake-0), und der EV/Einspeisung-Split wird je Gerät
        // nicht gemessen (Konzept Gernot 2026-06-22, [[feedback_keine_erfundenen_ausnahmeregeln]]).
        const erzEvGemessen = (z.gesamt_eigenverbrauch_kwh ?? 0) > 0 || (z.gesamt_einspeisung_kwh ?? 0) > 0
        return {
          inv, label: inv.bezeichnung, selektorBadge, hinweise,
          monatswerte: md.length,
          status: [
            kpi(SONSTIGES_ERZEUGER_KPI.erzeugung, n0(z.gesamt_erzeugung_kwh), 'kWh'),
            erzEvGemessen
              ? kpi(SONSTIGES_ERZEUGER_KPI.eigenverbrauch, n0(z.eigenverbrauch_quote_prozent), '%')
              : unbewertet(SONSTIGES_ERZEUGER_KPI.eigenverbrauch, 'je Gerät nicht gemessen'),
            unbewertet(SONSTIGES_ERZEUGER_KPI.ersparnis, 'Brennstoffkosten unbekannt'),
            unbewertet(SONSTIGES_ERZEUGER_KPI.co2, 'Brennstoff-CO₂ unbekannt'),
          ],
          // Aufteilung nur, wenn der EV/Einspeisung-Split tatsächlich erfasst ist
          // (sonst zwei 0-Segmente = Fake).
          aufteilung: erzEvGemessen ? {
            titel: 'Verwendung der Erzeugung', segmente: [
              { label: 'Eigenverbrauch', wert: z.gesamt_eigenverbrauch_kwh, farbe: SEG.ev },
              { label: 'Einspeisung', wert: z.gesamt_einspeisung_kwh, farbe: SEG.einspeisung },
            ],
          } : undefined,
          // ④ Verlauf: Erzeugung je Monat (EV/Einspeisung-Split nur als Gesamt-Aufteilung, s. ①).
          // Eigene Identitätsfarbe (Lime) — ein sonstiger Erzeuger/Mini-BHKW ist NICHT PV (Regel A).
          verlauf: md.length ? {
            bars: [{ key: 'erz', label: 'Erzeugung', farbe: SONSTIGES_ERZEUGER_FARBE.hex }],
            rows: rowsAusMd(md, [{ key: 'erz', wert: (vd) => vd.erzeugung_kwh }]),
          } : undefined,
          vergleich: md.length ? {
            label: 'Erzeugung', einheit: 'kWh', farbe: SONSTIGES_ERZEUGER_FARBE.hex,
            jahre: jahresSummen(md, (vd) => vd.erzeugung_kwh),
          } : undefined,
          // Wirtschaftlichkeit ehrlich „nicht bewertet": Brennstoffkosten und
          // Brennstoff-CO₂ eines sonstigen Erzeugers (BHKW/Pellet/Brennstoffzelle)
          // sind ohne Brennstoffmodell nicht bewertbar — kein Fake-Ersparnis.
          wirtschaftlichkeit: {
            posten: [],
            nichtBewertet: 'Brennstoffkosten und -CO₂ eines sonstigen Erzeugers (z. B. BHKW) sind ohne hinterlegtes Brennstoffmodell nicht bewertbar. Die Erzeugung zählt energetisch in die Anlagenbilanz (Eigenverbrauch/Autarkie); eine eigene Wirtschaftlichkeits- oder CO₂-Bewertung wäre an dieser Stelle Spekulation.',
          },
        }
      })
    },
  },
}
