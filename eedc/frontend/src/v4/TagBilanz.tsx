/**
 * TagBilanz — KPI-Strip-Bauer + Energie-Bilanz-Block der Cockpit/Tag-Sicht
 * (IA-V4 Muster A, Tag = Variante von Monat mit Tages-Granularität).
 *
 * Spiegelt {@link MonatBilanz} 1:1 auf Tagesebene:
 * - {@link baueTagKpis}: Energie-Strip (5 Energie-Cards + Netto-Ertrag €),
 *   Vortag in der Zweitzeile.
 * - {@link TagBilanz}: IST / Vortag / Ø-gleicher-Wochentag-Vergleichstabelle +
 *   Tages-Spitzen (Peak-PV / PR / Temperatur) + PV-Verteilungs-Balken.
 *
 * Quelle = der Tages-Werte-SoT `getTageWerte` (`TagWerte`), identisch zum Monat
 * (KPI/Bilanz aus dem Tages-SoT, NICHT aus Stunden summiert). Vergleichs-Chips
 * (Delta/VglChip) aus `MonatBilanz` wiederverwendet (eine SoT-Komponente).
 * Ø-Wochentag = client-seitiges Mittel vorab-aggregierter Tageswerte (wie Monat
 * `glMonStats`), keine Roh-Daten-Aggregation.
 */
import { fmtCalc } from '../components/ui'
import FormelTooltip from '../components/ui/FormelTooltip'
import { Table, TableHead, TableBody } from '../components/ui/Table'
import { ZELLE, KOPF_ZELLE } from '../components/ui/tabelleMasse'
import { VerteilungsBalken } from '../components/blocks'
import HerkunftZeile from '../components/blocks/HerkunftZeile'
import { BEFUND_ERFASSUNG_STILLSTAND, befundPfad } from '../lib/zielPfad'
import { LINK_DATEN_CHECKER } from '../lib/werte'
import { Parkbar } from '../components/park'
import { DATENROLLE, AMPEL_TEXT_CLASS } from '../lib'
import { BilanzKachel } from '../components/blocks/GrundlastSollIstKachel'
import { Delta, VglChip, type GleicheMonatStats } from './MonatBilanz'
// R3b S7/A5: Datenrollen-Icons aus der SoT-Map (eine Datenrolle = ein Icon).
import { DATENROLLEN_ICONS } from '../lib/komponentenStyle'
import type { KpiStripItem } from '../components/blocks'
import type { TagWerte } from '../api/energie_profil'

/** Ø-Werte über die gleichen Wochentage im Fenster (Tag-Pendant zu GleicheMonatStats). */
export type GleicheWochentagStats = GleicheMonatStats

const fmt = (v: number | null | undefined, dec = 0) => fmtCalc(v, dec, '—')
/** #426 (rapahl): Tages-kWh mit einer Nachkommastelle — an einem Tag sind die
 *  Mengen klein, und ganzzahlig stand „0 kWh" Netzbezug neben einer Autarkie unter 100 %.
 *  Nur die Tagesansicht; Monat und Jahr (`MonatBilanz`/`JahrBilanz`) bleiben
 *  ganzzahlig, % und € unverändert. */
const KWH_DEC = 1
const fmtKwh = (v: number | null | undefined) => fmt(v, KWH_DEC)

/** Woher der Preis dieses Tages stammt — als Satz über der Rechnung.
 *
 *  Gegenstück zu `preisFormel()` in `MonatBilanz.tsx`, eine Ebene tiefer: Dort
 *  beschreibt der Satz die Stufe der **Monats**kaskade, hier die der
 *  **Slot**kaskade (SOLL Flex-Tarife P-6).
 *
 *  ⚠ `abgerechnet` ist bewusst als *verteilt* benannt: Der Wert ist der
 *  abgerechnete Monats-Ø, nicht eine Messung dieses Tages. Beides gleich zu
 *  beschriften wäre genau die Falschaussage, gegen die H-1 steht.
 */
export type TagDetailPreisHerkunft =
  'gemessen' | 'gemischt' | 'abgerechnet' | 'vertrag' | 'keine' | null | undefined

export function tagesPreisFormel(herkunft: TagDetailPreisHerkunft): string {
  switch (herkunft) {
    case 'gemessen':
      return 'Ø der gemessenen Stundenpreise dieses Tages, verbrauchsgewichtet'
    case 'gemischt':
      return 'Ø dieses Tages — teils gemessene Stundenpreise, teils Monatswert'
    case 'abgerechnet':
      return 'Abgerechneter Monats-Ø, auf die Stunden dieses Tages verteilt'
    case 'vertrag':
      return 'Arbeitspreis aus deinem Tarif'
    default:
      // Ältere Antwort ohne das Feld: keine Herkunft behaupten, die der Client
      // nicht kennt — dieselbe Zurückhaltung wie im Monat.
      return 'Netzbezugspreis des Tages'
  }
}

/** Energie-Strip: 5 Energie + Netto-Ertrag €. Vortag in der Zweitzeile.
 *  `sollPvKwh` (OM-Tagesprognose × eedc-Lernfaktor, optional) → SOLL-Annotation am
 *  PV-KPI wie im Monat. `netzladung` (tagDetail, optional) → Kosten-Kacheln R15-1. */
export function baueTagKpis(
  t: TagWerte,
  vt: TagWerte | null,
  sollPvKwh?: number | null,
  netzladung?: { kwh?: number | null; preis_cent?: number | null; kosten_euro?: number | null },
  /** Tarif des Tages (`tagDetail.netzbezug_preis_cent`, bei flexiblem Tarif der
   *  Monats-Ø) — dieselbe Zahl, mit der das Backend die Tages-Netzbezugskosten
   *  bildet. Sie ist der Ø-Preis; der Quotient Kosten ÷ Menge ist nur seine
   *  Rekonstruktion und bei kleinen Mengen ungenau (T89667 #163). */
  netzbezugPreisCent?: number | null,
  /** Herkunft des Preises daneben (`tagDetail.netzbezug_preis_herkunft`, seit
   *  17.09.2026). Getrennter Parameter, weil er aus derselben Detail-Antwort
   *  kommt wie `netzbezugPreisCent` — `TagWerte` (die Tabellenzeile) trägt ihn
   *  nicht. */
  netzbezugPreisHerkunft?: TagDetailPreisHerkunft,
  /** SOLL-Erreichung des Tages (`tagDetail.soll_erreichung_prozent`, Päckchen BB): PV des Tages ÷ SOLL im Backend
   *  aus derselben Tag-Zeile (`ergebnis.quote`; ein liefernder sonstiger Erzeuger zählt nicht mit, N-854) — bis dahin
   *  teilte hier der Client zwei Antworten. Die Kachel zeigt daneben die Erzeugung der Bilanz (mit BHKW). */
  sollErreichungProzent?: number | null,
): KpiStripItem[] {
  // Ohne erfasste Tages-Erzeugung bleibt das SOLL stehen, die Erfüllung aber
  // leer — sonst stünde dort „0 %" für einen Tag, an dem nur nichts gemessen
  // wurde (Forum kaba-kakao 2026-08-07). Das Backend liefert dann `null`.
  const sollTxt = sollPvKwh != null && sollPvKwh > 0
    ? (sollErreichungProzent != null
        ? `SOLL ${fmtKwh(sollPvKwh)} kWh · ${fmt(sollErreichungProzent)} %`
        : `SOLL ${fmtKwh(sollPvKwh)} kWh`)
    : null
  const spezTxt = t.spezErtrag != null ? `${fmt(t.spezErtrag, 2)} kWh/kWp` : null
  const vtTxt = vt && vt.erzeugung != null ? `VT: ${fmtKwh(vt.erzeugung)} kWh` : null
  // N-635: ein Tag mit Speicher-Bewegung zeigt den vollen Rechenweg des Eigenverbrauchs.
  const mitSpeicher = (t.speicher_ladung ?? 0) > 0 || (t.speicher_entladung ?? 0) > 0
  // #110: V2H-Rückspeisung des Tages (Backend, Zählerpfad) — nur im Rechenweg, wenn > 0.
  const mitV2h = (t.v2h_entladung ?? 0) > 0
  // Teil 2u «Netzstrom über den Speicher» (Gernot 26.11.2026): mit Netzlade-Zähler ist der Netz-Anteil der Entladung
  // kein Eigenverbrauch und kein Beitrag zur Autarkie — im Rechenweg nur, wenn er > 0 ist. Ohne Zähler nennt der
  // Rechenweg die Kappung bei 0, wenn sie greift (`bilanz_gekappt`). Gerechnet wird im Backend.
  const netzstrom = t.netzstrom_ueber_speicher ?? 0
  const mitNetzstrom = netzstrom > 0
  const gekappt = !mitNetzstrom && t.bilanz_gekappt === true
  const v2hTxt = mitV2h ? ` + ${fmtKwh(t.v2h_entladung)}` : ''

  // R15-1: Kosten-Kacheln — nur wenn die Tagesdaten es hergeben. Netzladung-
  // Kosten brauchen den TEP-Tages-Ladepreis (#264); der Tages-Ø-Bezugspreis
  // ist implizit exakt (Backend: kosten = netzbezug × Monats-Finanzzeilen-Preis).
  // Gate ist `!= null` (= Speicher vorhanden), NICHT `> 0`: „0 kWh aus dem Netz
  // geladen" ist eine Aussage und muss sichtbar sein, sonst muss der Nutzer
  // woanders nachsehen, ob wirklich nichts lief (Rainer-PN 2026-07-25).
  const kostenKpis: KpiStripItem[] = []
  if (netzladung?.kwh != null) {
    // Päckchen Z-Client: die Kosten kommen fertig aus dem Backend (`tagDetail.speicher_ladung_netz_kosten_euro`,
    // Menge × Ø-Ladepreis im Layer) — der Client zeigt sie und nennt die Faktoren.
    const kosten = netzladung.kosten_euro ?? null
    const preisTxt = netzladung.preis_cent != null ? ` · Ø ${fmtCalc(netzladung.preis_cent, 1)} ct/kWh` : ''
    kostenKpis.push({
      title: 'Batterieladung Netz',
      value: fmtCalc(kosten, 2, '—'), unit: '€', color: 'red', icon: DATENROLLEN_ICONS.netzladungKosten,
      subtitle: `${fmtKwh(netzladung.kwh)} kWh${preisTxt}`,
      // N-444/K3: Die beiden Faktoren haben **verschiedene Herkünfte**, und das
      // muss die Formel sagen. Die Menge ist der Boundary-Diff des Zählers
      // `ladung_netz_kwh`; der Preis entsteht in
      // `services/speicher_wirtschaftlichkeit.py` aus den Stundenzeilen des Tages
      // über eine ANDERE Netzladungs-Definition (`min(Ladung, Netzbezug)` je
      // Stunde). Seit N-444 stimmen wenigstens die **Fenster** überein — beide
      // liegen im Rückwärtsfenster der Tageszeile. Die Vereinheitlichung der
      // Definitionen gehört zu N-197/N-290 und ist hier bewusst nicht gebaut.
      formel: 'Menge aus dem Netzladungs-Zähler × Ø-Preis aus den Ladestunden',
      berechnung: netzladung.preis_cent != null
        ? `${fmtKwh(netzladung.kwh)} kWh × ${fmtCalc(netzladung.preis_cent, 1)} ct/kWh`
        : undefined,
      ergebnis: kosten != null ? `= ${fmtCalc(kosten, 2)} €` : undefined,
    })
  }
  // Die Kachel steht nur an einem Tag mit Netzbezug (wie bisher; im Monat trägt
  // die gleichnamige Kachel den Tarif-/Ø-Preis auch ohne Bezug).
  if (t.netzbezug != null && t.netzbezug > 0 && t.netzbezug_kosten != null) {
    // Der Tarif schlägt den Quotienten (Melder Knallfrosch, T89667 #163): Die
    // Kachel teilte zwei bereits gerundete Zahlen und zeigte an einem Tag mit
    // 0,19 kWh Netzbezug 31,6 ct/kWh, während dieselbe Seite die EV-Ersparnis
    // mit ~29,5 ct rechnete. Beides war derselbe Tarif — nur einmal über die
    // Rundung gelaufen.
    // ⛔ Päckchen BB (Z-Client-Halt H3, Empfehlung A): der Rückfall auf diesen
    // Quotienten für Antworten ohne Tagesdetail ist gestrichen — ohne Tarif
    // steht «—», keine Rekonstruktion aus gerundeten Anzeigewerten.
    const ausTarif = netzbezugPreisCent != null
    kostenKpis.push({
      title: 'Ø-Preis Netz',
      value: fmtCalc(ausTarif ? netzbezugPreisCent : null, 1, '—'),
      unit: 'ct/kWh',
      color: 'red', icon: DATENROLLEN_ICONS.netzpreis,
      subtitle: `${fmtKwh(t.netzbezug)} kWh · ${fmtCalc(t.netzbezug_kosten, 2)} €`,
      // ⛔ Hier stand bis 17.09.2026 „bei flexiblem Tarif der Monats-Ø" — das
      // war wahr und ist es nicht mehr: Seit dem Entscheid „Tage bleiben
      // Messung" rechnet der Tag mit seinen eigenen Slot-Preisen, wo sie
      // mitgeschrieben sind (SOLL Flex-Tarife P-2). Der Satz nennt jetzt die
      // Herkunft, die das Backend mitliefert (H-1) — ein gemessener Tages-Ø
      // und ein über den Monat verteilter Wert sehen sonst gleich aus.
      formel: ausTarif ? tagesPreisFormel(netzbezugPreisHerkunft) : 'Tarif des Tages nicht geladen (Tagesdetail fehlt)',
    })
  }

  return [
    {
      title: 'PV-Erzeugung', value: fmtKwh(t.erzeugung), unit: 'kWh', color: 'yellow', icon: DATENROLLEN_ICONS.pv,
      subtitle: [sollTxt, spezTxt, vtTxt].filter(Boolean).join(' · ') || undefined,
      // Symbol «siehe Daten-Checker» am «—»: nur, wenn die Antwort einen Befund nennt (Backend `daten_checker/verweis.py`).
      verweis: t.verweise?.erzeugung,
    },
    {
      // Der Zähler ist der netzunabhängig gedeckte Verbrauch, NICHT `eigenverbrauch`
      // (Backend-SoT `core/berechnungen/tagesbilanz.py`: `verbrauch − netzbezug`).
      // Bis v4.0.3 stand hier der Tages-Eigenverbrauch im Rechenweg — seit dem
      // N129-Fix passte er nicht mehr zum angezeigten Prozentwert und las sich an
      // realen Tagen als „12,6 ÷ 11,3 = 111 %", eine Zahl, die es nicht geben kann.
      title: 'Autarkie', value: fmt(t.autarkie), unit: '%', color: 'green', icon: DATENROLLEN_ICONS.autarkie,
      subtitle: vt ? `VT: ${fmt(vt.autarkie)} %` : undefined,
      ...(mitNetzstrom
        ? {
            formel: 'Eigenverbrauch ÷ Gesamtverbrauch × 100 — Gesamtverbrauch = Eigenverbrauch + Netzbezug direkt + Netzstrom über den Speicher',
            berechnung: t.gesamtverbrauch != null && t.gesamtverbrauch > 0
              ? `${fmtKwh(t.eigenverbrauch)} ÷ (${fmtKwh(t.eigenverbrauch)} + ${fmtKwh(t.netzbezug_direkt)} + ${fmtKwh(netzstrom)}) kWh`
              : undefined,
          }
        : {
            formel: gekappt
              ? '(Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch × 100, nicht unter 0 (wie Home Assistant)'
              : '(Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch × 100',
            berechnung: t.gesamtverbrauch != null && t.gesamtverbrauch > 0
              ? `(${fmtKwh(t.gesamtverbrauch)} − ${fmtKwh(t.netzbezug)}) ÷ ${fmtKwh(t.gesamtverbrauch)} kWh`
              : undefined,
          }),
      ergebnis: t.autarkie != null ? `= ${fmtCalc(t.autarkie, 1)} %` : undefined,
    },
    {
      // N-635 (05.10.2026, Entscheid Gernot: umrechnen statt benennen — hebt F3
      // vom 29.07. auf): der Tag rechnet den Eigenverbrauch mit derselben Formel
      // wie Live, Monat, Jahr und das HA-Energie-Dashboard — Direktverbrauch +
      // Speicher-Entladung (`core/berechnungen/tagesbilanz.py`). Bis dahin rechnete
      // er `PV − Einspeisung` und hieß deshalb „PV-Eigenverbrauch · inkl.
      // Speicherladung". Ohne Speicher sind beide Formeln gleich; dann bleibt der
      // kürzere Rechenweg stehen statt zweier Null-Glieder.
      // #110: die V2H-Rückspeisung ist der dritte Summand (wie im Monat) — im
      // Rechenweg nur, wenn der Tag sie trägt (> 0). Gerechnet wird im Backend.
      title: 'Eigenverbrauch', value: fmtKwh(t.eigenverbrauch), unit: 'kWh', color: 'purple', icon: DATENROLLEN_ICONS.eigenverbrauch,
      subtitle: `EV-Quote ${fmt(t.evQuote)} %${vt ? ` · VT: ${fmtKwh(vt.eigenverbrauch)} kWh` : ''}`,
      ...(mitNetzstrom
        ? {
            // Teil 2u: PV in den Speicher = Ladung − Netzladung; von der Entladung zählt nur der PV-Anteil.
            formel: `Direktverbrauch + PV-Anteil der Speicher-Entladung${mitV2h ? ' + V2H-Rückspeisung' : ''} — ohne Netzstrom über den Speicher`,
            berechnung: `(${fmtKwh(t.erzeugung)} − ${fmtKwh(t.einspeisung)} − (${fmtKwh(t.speicher_ladung)} − ${fmtKwh(t.speicher_netzladung)})) + (${fmtKwh(t.speicher_entladung)} − ${fmtKwh(netzstrom)})${v2hTxt} kWh`,
          }
        : mitSpeicher && gekappt
        ? {
            formel: `Direktverbrauch (nicht unter 0) + Speicher-Entladung${mitV2h ? ' + V2H-Rückspeisung' : ''} — der Speicher lud mehr, als die PV übrig hatte`,
            berechnung: `0 (statt ${fmtKwh(t.erzeugung)} − ${fmtKwh(t.einspeisung)} − ${fmtKwh(t.speicher_ladung)}) + ${fmtKwh(t.speicher_entladung)}${v2hTxt} kWh`,
          }
        : mitSpeicher
        ? {
            formel: mitV2h ? 'Direktverbrauch + Speicher-Entladung + V2H-Rückspeisung' : 'Direktverbrauch + Speicher-Entladung',
            berechnung: `(${fmtKwh(t.erzeugung)} − ${fmtKwh(t.einspeisung)} − ${fmtKwh(t.speicher_ladung)}) + ${fmtKwh(t.speicher_entladung)}${v2hTxt} kWh`,
          }
        : mitV2h
          ? {
              formel: 'Direktverbrauch + V2H-Rückspeisung',
              berechnung: `(${fmtKwh(t.erzeugung)} − ${fmtKwh(t.einspeisung)}) + ${fmtKwh(t.v2h_entladung)} kWh`,
            }
          : {
              formel: 'PV-Erzeugung − Einspeisung',
              berechnung: `${fmtKwh(t.erzeugung)} − ${fmtKwh(t.einspeisung)} kWh`,
            }),
      ergebnis: `= ${fmtKwh(t.eigenverbrauch)} kWh`,
    },
    {
      title: 'Einspeisung', value: fmtKwh(t.einspeisung), unit: 'kWh', color: 'green', icon: DATENROLLEN_ICONS.einspeisung,
      subtitle: vt ? `VT: ${fmtKwh(vt.einspeisung)} kWh` : undefined,
      verweis: t.verweise?.einspeisung,
    },
    {
      title: 'Netzbezug', value: fmtKwh(t.netzbezug), unit: 'kWh', color: 'red', icon: DATENROLLEN_ICONS.netzbezug,
      subtitle: vt ? `VT: ${fmtKwh(vt.netzbezug)} kWh` : undefined,
      verweis: t.verweise?.netzbezug,
    },
    {
      title: 'Netto-Ertrag', value: fmtCalc(t.netto_ertrag, 2, '—'), unit: '€', color: 'blue', icon: DATENROLLEN_ICONS.nettoErtrag,
      subtitle: 'Einspeise-Erlös + EV-Ersparnis',
      formel: 'Einspeise-Erlös + Eigenverbrauchs-Ersparnis',
      berechnung: `${fmtCalc(t.einspeise_erloes, 2)} + ${fmtCalc(t.ev_ersparnis, 2)} €`,
      ergebnis: `= ${fmtCalc(t.netto_ertrag, 2)} €`,
    },
    ...kostenKpis,
  ]
}

interface BilanzRow {
  label: string
  ist: number | null | undefined
  vt: number | null | undefined
  wt: number | null
  unit: string
  inv?: boolean
  besserVt?: boolean
  besserWt?: boolean
}

// Park-IDs des Tag-Bilanz-Blocks → `./bilanzParkIds` (reines Modul, kein react-refresh-Treffer).

export function TagBilanz({
  t, vt, wtStats, wochentagName,
}: {
  t: TagWerte
  vt: TagWerte | null
  wtStats: GleicheWochentagStats | null
  wochentagName: string
}) {
  // Eigenverbrauch-Färbung folgt der Autarkie-Richtung (EV ÷ Gesamtverbrauch), nicht
  // dem absoluten EV-Wert (analog Monat #337).
  const evBesser = (vglAutarkie: number | null | undefined): boolean | undefined =>
    t.autarkie != null && vglAutarkie != null ? t.autarkie >= vglAutarkie : undefined
  const rows: BilanzRow[] = [
    { label: 'PV-Erzeugung',    ist: t.erzeugung,      vt: vt?.erzeugung,      wt: wtStats?.pv ?? null,       unit: 'kWh' },
    // Name wie in der Kachel: seit N-635 dieselbe Größe wie in Live/Monat/Jahr.
    { label: 'Eigenverbrauch', ist: t.eigenverbrauch, vt: vt?.eigenverbrauch, wt: wtStats?.ev ?? null,     unit: 'kWh',
      besserVt: evBesser(vt?.autarkie), besserWt: evBesser(wtStats?.autarkie) },
    { label: 'Direktverbrauch', ist: t.direktverbrauch, vt: vt?.direktverbrauch, wt: wtStats?.direkt ?? null, unit: 'kWh' },
    { label: 'Einspeisung',     ist: t.einspeisung,    vt: vt?.einspeisung,    wt: wtStats?.einsp ?? null,    unit: 'kWh' },
    { label: 'Netzbezug',       ist: t.netzbezug,      vt: vt?.netzbezug,      wt: wtStats?.netz ?? null,     unit: 'kWh', inv: true },
    // Teil 2u: der Netz-Anteil der Speicher-Entladung — nur, wenn er > 0 ist (Netzlade-Zähler zugeordnet).
    ...((t.netzstrom_ueber_speicher ?? 0) > 0
      ? [{ label: 'Netzstrom über den Speicher', ist: t.netzstrom_ueber_speicher, vt: vt?.netzstrom_ueber_speicher, wt: null, unit: 'kWh', inv: true }]
      : []),
    { label: 'Gesamtverbrauch', ist: t.gesamtverbrauch, vt: vt?.gesamtverbrauch, wt: wtStats?.gesamt ?? null, unit: 'kWh', inv: true },
    { label: 'Autarkie',        ist: t.autarkie,       vt: vt?.autarkie,       wt: wtStats?.autarkie ?? null, unit: '%'   },
  ]

  const dash = <span className="text-gray-300 dark:text-gray-600">—</span>
  const dec = (row: BilanzRow) => (row.unit === '%' ? 1 : KWH_DEC)
  const wtLabel = `Ø ${wochentagName}`

  const vglZellen = (val: number | null | undefined, row: BilanzRow, besser?: boolean) => (
    <>
      <td className={`${ZELLE} text-right tabular-nums text-gray-400 dark:text-gray-500 hidden sm:table-cell`}>
        {val != null ? fmt(val, dec(row)) : dash}
      </td>
      <td className={`${ZELLE} text-right tabular-nums`}>
        {val != null ? <Delta a={row.ist} b={val} dec={dec(row)} inv={row.inv} besser={besser} /> : dash}
      </td>
    </>
  )

  // PR-Ampel = Tages-Pendant zum Monats-SOLL/IST: PR = Ertrag ÷ (gemessene
  // Einstrahlung × kWp) = IST gegen das physikalische Optimum bei der heutigen
  // Sonne. Selbsttragend (Einstrahlung liegt im Tageswert vor) → kein per-Tag-
  // PVGIS-SOLL/Backfill nötig (Gernot-Entscheid 2026-06-24). R3b S6: EINE
  // Stufen-Quelle → Farbe (AMPEL_TEXT_CLASS-Zwilling, Regel G) + Wort daraus.
  const prPct = t.performance_ratio != null ? t.performance_ratio * 100 : null
  const prStufe = prPct == null ? null
    : prPct >= 80 ? 'gut' as const
    : prPct >= 70 ? 'maessig' as const
    : prPct >= 60 ? 'hoch' as const
    : 'kritisch' as const
  const PR_WORT = { gut: 'sehr gut', maessig: 'solide', hoch: 'mäßig', kritisch: 'auffällig niedrig' } as const
  // N-384: Die Performance Ratio wird gegen die MODULEBENEN-Einstrahlung gerechnet
  // (GTI, `aggregator.py`) — hier stand bis zum 03.09.2026 `strahlung_summe_wh_m2`,
  // also die HORIZONTALE Globalstrahlung. Die Kachel setzte damit in ihre eigene Formel
  // („Ertrag ÷ (Einstrahlung × kWp)") eine Größe ein, die nicht in ihr vorkommt: wer
  // nachrechnete, bekam zwangsläufig eine andere Zahl. Bei 38° Neigung im September
  // liegt GTI grob 5–30 % über GHI. Aufgefallen an coolxmad (#353), der genau das tat.
  // ⛔ `null` für Tage vor der Spalte: dann steht die Bezugsgröße GAR NICHT da. Wieder
  // die GHI einzusetzen wäre derselbe Fehler mit neuem Etikett.
  const gtiKwh = t.gti_summe_wh_m2 != null ? t.gti_summe_wh_m2 / 1000 : null

  // Tages-Spitzen (Tag-native) — Peak PV + Temperatur (PR steht prominent oben).
  const spitzen: { label: string; value: string }[] = []
  if (t.peak_pv_kw != null) spitzen.push({ label: 'Peak PV', value: `${fmtCalc(t.peak_pv_kw, 2)} kW` })
  if (t.temperatur_min_c != null && t.temperatur_max_c != null)
    spitzen.push({ label: 'Temperatur', value: `${fmtCalc(t.temperatur_min_c, 1)} / ${fmtCalc(t.temperatur_max_c, 1)} °C` })

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
      {/* IST / Vortag / Ø-Wochentag-Vergleich — eigene Parkbar (Doktrin). */}
      <Parkbar id="el:bilanz-vergleich" titel="Vergleich (IST/VT/Ø)" className="lg:col-span-2">
        {/* Mobil (< sm): gestapelte Karten + Vergleichs-Chips. */}
        <div className="sm:hidden divide-y divide-gray-100 dark:divide-gray-700/50">
          {rows.map((row) => (
            <div key={row.label} className="py-2">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-sm text-gray-600 dark:text-gray-400 truncate">{row.label}</span>
                <span className="shrink-0 text-sm font-semibold tabular-nums text-gray-900 dark:text-white">
                  {fmt(row.ist, dec(row))} <span className="text-xs font-normal text-gray-500 dark:text-gray-400">{row.unit}</span>
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 mt-1">
                <VglChip prefix="VT" lang="Vortag" ist={row.ist} val={row.vt} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserVt} />
                {wtStats && <VglChip prefix={wtLabel} lang={wtLabel} ist={row.ist} val={row.wt} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserWt} />}
              </div>
            </div>
          ))}
        </div>

        {/* Desktop (≥ sm): aligned Tabelle über die Zentrale `ui/Table` (Regel T).
            Mobil zeigt der Block darüber die Kachel-Variante. */}
        <Table aussenClassName="hidden sm:block" flaeche="karte">
            <TableHead>
              <tr className="text-gray-500 dark:text-gray-400 border-b border-gray-100 dark:border-gray-700">
                <th className={`${KOPF_ZELLE} text-left`}><span className="sr-only">Kennzahl</span></th>
                <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>IST</th>
                <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Vortag</th>
                {wtStats && <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>{wtLabel}</th>}
              </tr>
            </TableHead>
            <TableBody>
              {rows.map((row) => (
                // Kein eigener `border-b` — der Zeilen-Trenner kommt aus TableBody
                // (`divide-y`, Regel T). Ein zusätzlicher `border-b` kollidiert mit
                // `divide-y` (nullt untere Ränder außer bei Zeile 1) → im Dark-Mode
                // blieb nur unter der 1. Zeile eine sichtbare Linie (gemessen 2026-07-11).
                <tr key={row.label}>
                  <td className={`${ZELLE} text-gray-600 dark:text-gray-400`}>{row.label}</td>
                  <td className={`${ZELLE} text-right font-semibold text-gray-900 dark:text-white tabular-nums`}>
                    {fmt(row.ist, dec(row))}
                  </td>
                  <td className={`${ZELLE} text-left text-gray-500 dark:text-gray-400`}>{row.unit}</td>
                  {vglZellen(row.vt, row, row.besserVt)}
                  {wtStats && vglZellen(row.wt, row, row.besserWt)}
                </tr>
              ))}
            </TableBody>
          </Table>
        {wtStats && (
          <p className="text-xs text-gray-400 dark:text-gray-500 mt-1.5">
            Ø aus {wtStats.count} {wochentagName}{wtStats.count !== 1 ? '-Tagen' : '-Tag'} (letzte 90 Tage)
          </p>
        )}
        {/* N-799 (E-11 b): Direktverbrauch, Überschuss, Defizit eines Tages mit Zähler-Rechnung bzw. ohne
            Stunden-Paarung — sichtbar, mit dem Befund im Daten-Checker (Style-Guide A7). */}
        {t.stundenpaarung_grund && (
          <HerkunftZeile
            className="mt-2"
            herkunft={{
              zustand: t.stundenpaarung === 'fenster' ? 'gerechnet' : 'fehlt',
              bezug: 'Direktverbrauch, Überschuss, Defizit',
              hinweis: t.stundenpaarung_grund,
            }}
            ziel={{ pfad: befundPfad(BEFUND_ERFASSUNG_STILLSTAND), text: LINK_DATEN_CHECKER }}
          />
        )}
      </Parkbar>

      {/* PR-Ampel + Spitzen + PV-Verteilung — je eigene Parkbar (Doktrin), gestapelt.
          R3b S6: geteilter Kachel-Kern BilanzKachel (GrundlastSollIstKachel-SoT)
          statt Markup-Kopie; Wert-Farbe als AMPEL_TEXT_CLASS-Klasse statt Inline-Hex. */}
      <div className="space-y-4">
        <Parkbar id="el:bilanz-pr" titel="Performance Ratio">
          {prPct != null && prStufe != null ? (
            <BilanzKachel
              label="Performance Ratio"
              formel="Ertrag ÷ (Einstrahlung auf die Modulfläche × kWp)"
              berechnung={gtiKwh != null ? `bei ${fmt(gtiKwh, 1)} kWh/m² auf der Modulfläche` : undefined}
              ergebnis={`= ${fmt(prPct, 0)} %`}
              wert={`${fmt(prPct, 0)} %`}
              wertClass={AMPEL_TEXT_CLASS[prStufe]}
              subtitle={<>{PR_WORT[prStufe]}{gtiKwh != null ? ` · bei ${fmt(gtiKwh, 1)} kWh/m² auf der Modulfläche` : ''}</>}
              subtitleRechts
            />
          ) : (
            <>
              <p className="text-xs font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wider mb-2">
                <FormelTooltip formel="Ertrag ÷ (Einstrahlung auf die Modulfläche × kWp)">Performance Ratio</FormelTooltip>
              </p>
              <p className="text-xs text-gray-400 dark:text-gray-500">Keine Einstrahlungsdaten für diesen Tag — PR nicht berechenbar.</p>
            </>
          )}
        </Parkbar>

        {spitzen.length > 0 && (
          <Parkbar id="el:bilanz-spitzen" titel="Tages-Spitzen">
            <dl className="space-y-1.5">
              {spitzen.map((s) => (
                <div key={s.label} className="flex justify-between text-sm">
                  <dt className="text-gray-500 dark:text-gray-400">{s.label}</dt>
                  <dd className="tabular-nums text-gray-800 dark:text-gray-200">{s.value}</dd>
                </div>
              ))}
            </dl>
          </Parkbar>
        )}

        {/* Gate wortgleich in `bilanzParkIds.ts::tagBilanzParkIds` — eine
            Parkbar, eine Bedingung ([[feedback_park_doktrin_atomar]]). */}
        {t.eigenverbrauch != null && t.einspeisung != null && (t.erzeugung ?? 0) > 0 && (
          <Parkbar id="el:bilanz-verteilung" titel="PV-Verteilung">
            <VerteilungsBalken
              titel="PV-Verteilung"
              segmente={[
                { label: 'Eigenverbr.', wert: t.eigenverbrauch, farbe: DATENROLLE.eigenverbrauch.bg },
                { label: 'Einspeisung', wert: t.einspeisung, farbe: DATENROLLE.einspeisung.bg },
              ]}
            />
          </Parkbar>
        )}
      </div>
    </div>
  )
}
