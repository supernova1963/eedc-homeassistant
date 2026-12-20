/**
 * JahrBilanz — KPI-Strip-Bauer + Energie-Bilanz-Block der Cockpit/Jahr-Sicht
 * (IA-V4 Muster A, Jahr = Variante von Monat mit Jahres-Granularität).
 *
 * Spiegelt {@link MonatBilanz} 1:1 auf Jahresebene:
 * - {@link baueJahrKpis}: Energie-Strip (5 Energie-Cards + Netto-Ertrag € +
 *   Jahresergebnis €), Vorjahr in der Zweitzeile, SOLL-Annotation am PV-KPI.
 * - {@link JahrBilanz}: IST / Vorjahr / Ø-Jahr-Vergleichstabelle + SOLL/IST-
 *   Fortschritt (Σ PVGIS) + PV-Verteilungs-Balken.
 *
 * Quelle = der Jahres-Aggregat-Shape aus der Jahresroute (`GET /cockpit/jahr`, Faltung im Backend-Layer seit
 * 03.10.2026), identisch zum Monat (gleiche Bauer-Bildsprache). Vergleichs-Chips (Delta/VglChip) aus `MonatBilanz`
 * wiederverwendet (eine SoT-Komponente). Vorjahr/Ø-Jahr kommen aus derselben Antwort.
 *
 * Vergleichs-Fenster (Fund N-37): Vorjahr und Ø-Jahr sind auf die Monate
 * beschnitten, für die das angezeigte Jahr Daten hat — sonst stünden im laufenden
 * Jahr sieben gelaufene Monate gegen zwölf volle. Beschnitten wird in
 * `jahrVergleichAus`; hier wird das Fenster nur AUSGEWIESEN (`vjFenster`/
 * `ojFenster` = `Jan–Jul` o. Ä., `null` bei voller Deckung).
 *
 * ZWEI Fenster seit P-12 (Fund N-65): die Kacheln zeigen „das Jahr bis heute"
 * (alle Monate mit Daten, `d`), die Vergleichstabelle darunter rechnet über die
 * ABGESCHLOSSENEN Monate (`dVgl`) — auf beiden Seiten, damit das Delta nicht acht
 * IST-Monate gegen sieben Vorjahres-Monate stellt. Ausgewiesen wird der Unterschied
 * in den beiden Block-Kopfzeilen (`CockpitJahrV4`), über der IST-Spalte
 * (`istFenster`) und im Tabellenfuß (`kennzahlenFenster`).
 *
 * Seit T89667 #276 (Burkard) nennen diese Stellen zusätzlich den GRUND. Die reine
 * Zeitraum-Angabe reichte nicht: Zwei richtige Zahlen übereinander („Kennzahlen
 * Jan–Aug: 9.860 kWh" über „Energie-Bilanz Jan–Jul: 8.428 kWh") lasen sich wie ein
 * Widerspruch, solange nirgends stand, warum die Fenster verschieden weit reichen.
 * Kurzform in den Kopfzeilen, ganzer Satz im Tabellenfuß, Erklärung im Handbuch
 * (`HANDBUCH_BEDIENUNG` §2.4).
 */
import { fmtCalc } from '../components/ui'
import { Table, TableHead, TableBody } from '../components/ui/Table'
import { ZELLE, KOPF_ZELLE } from '../components/ui/tabelleMasse'
import { VerteilungsBalken, GeraeteHinweis, GrundlastSollIstKachel, HerkunftZeile } from '../components/blocks'
import { unvollstaendigHerkunft } from '../lib/prognoseHinweise'
import { Parkbar } from '../components/park'
import { DATENROLLE } from '../lib'
import { KOMPONENTEN_FARBEN } from '../lib/colors'
import { BilanzUnterzeile, Delta, VglChip, baueNetzKostenKpis } from './MonatBilanz'
import { wandlungsverlusteUnterzeile, type Unterzeile } from '../lib/wandlungsverluste'
// R3b S7/A5: Datenrollen-Icons aus der SoT-Map (eine Datenrolle = ein Icon).
import { DATENROLLEN_ICONS } from '../lib/komponentenStyle'
import { sollErfuellungProzent, sollFensterText } from '../lib/sollErfuellung'
import type { KpiStripItem } from '../components/blocks'
import type { AktuellerMonatResponse } from '../api/aktuellerMonat'
import type { JahrVergleich } from '../api/cockpit'
import type { BefundVerweis as BefundVerweisDaten } from '../api/energie_profil'
import BefundVerweis from '../components/ui/BefundVerweis'
import { berechnungAus, ergebnisMitLuecken, ergebnisZeile, fehlendHinweis } from '../lib/ergebnisHerleitung'
import { pvErzeugerNamen } from './bilanzParkIds'

const fmt = (v: number | null | undefined, dec = 0) => fmtCalc(v, dec, '—')

/** D1-Strip: 5 Energie + Netto-Ertrag € + Jahresergebnis €. Vorjahr in der
 *  Zweitzeile, SOLL am PV.
 *
 *  `vjFenster` (z. B. `Jan–Jul`) benennt die Monate, über die der Vorjahres-Wert
 *  summiert ist — gesetzt genau dann, wenn das nicht die volle Grundgesamtheit des
 *  angezeigten Jahres ist (s. {@link monatsFenster}). Ohne diese Angabe wäre „VJ:
 *  3.890 kWh" im laufenden Jahr eine Behauptung über eine andere Zeitspanne.
 *
 *  Das Fenster der KACHELWERTE selbst (P-12/N-65 — die Kachel zeigt „das Jahr bis
 *  heute", der Vergleich darunter endet einen Monat früher) steht bewusst NICHT
 *  hier, sondern in der Block-Kopfzeile: s. Kommentar an `pvSoll`. */
export function baueJahrKpis(
  d: AktuellerMonatResponse,
  vj: JahrVergleich | null,
  vjFenster?: string | null,
): KpiStripItem[] {
  const VJ = vjFenster ? `VJ (${vjFenster})` : 'VJ'
  // Das Fenster der Kacheln steht NICHT in der Zweitzeile: die ist `truncate` und
  // fasst rund 22 Zeichen — an der Box gemessen (2026-08-02) schnitt ein Präfix
  // „IST Jan–Aug · " genau die Angabe ab, die es einordnen sollte („… VJ (Jan–…").
  // Es steht deshalb in der Block-Kopfzeile darüber (`kennzahlenSummary`), die
  // ungekürzt rendert, und über der IST-Spalte der Vergleichstabelle.
  // N-69: der laufende Monat steuert nur seine abgelaufenen Tage zum SOLL bei
  // (Backend, `core/berechnungen/monatsfenster.py`) — vorher stand hier sein
  // volles Monats-SOLL über ein paar Tagen Ertrag, an der Box 104 % statt 119 %.
  const sollPct = sollErfuellungProzent(d)
  const sollFenster = sollFensterText(d)
  const pvSoll = sollPct != null
    ? `SOLL ${fmt(d.soll_pv_kwh)} kWh · ${fmt(sollPct)} %`
    : vj?.pv != null ? `${VJ}: ${fmt(vj.pv)} kWh` : undefined

  // Netto-Ertrag und Jahresergebnis samt Herleitung aus der Ergebnis-Leiter des Backends (Jahressummen der Posten,
  // dieselbe None-Regel wie im Monat: fehlt einem Monat die Stromrechnung, gibt es kein Jahresergebnis — G2/E10).
  const herl = d.ergebnis_herleitung
  const jahresergebnis = d.ergebnis_euro ?? null

  return [
    {
      title: 'PV-Erzeugung', value: fmt(d.pv_erzeugung_kwh), unit: 'kWh', color: 'yellow',
      icon: DATENROLLEN_ICONS.pv, subtitle: pvSoll,
      formel: sollPct != null ? 'PV-Ertrag ÷ PVGIS-SOLL × 100' : undefined,
      berechnung: sollPct != null
        ? `${fmt(d.pv_erzeugung_kwh)} ÷ ${fmt(d.soll_pv_kwh)} kWh${sollFenster ? ` (${sollFenster})` : ''}`
        : undefined,
      ergebnis: sollPct != null ? `= ${fmtCalc(sollPct, 1)} %` : undefined,
    },
    {
      title: 'Autarkie', value: fmt(d.autarkie_prozent), unit: '%', color: 'green', icon: DATENROLLEN_ICONS.autarkie,
      subtitle: vj?.autarkie != null ? `${VJ}: ${fmt(vj.autarkie)} %` : undefined,
      formel: 'Eigenverbrauch ÷ Gesamtverbrauch × 100',
      // R-Q (N-584): Zähler und Nenner der PAARWEISE gebildeten Quote — über genau die Monate, die beide Größen
      // tragen. Die freien Summen (Σ EV über alle Monate ÷ Σ GV über weniger Monate) führten auf 198 %, und ihre
      // Herleitung „1.108 ÷ 559" ebenso. Das Fenster („aus 8 von 9 Monaten") steht dabei.
      berechnung: d.autarkie_zaehler_kwh != null && d.autarkie_nenner_kwh != null
        ? `${fmt(d.autarkie_zaehler_kwh)} ÷ ${fmt(d.autarkie_nenner_kwh)} kWh${d.autarkie_fenster ? ` (${d.autarkie_fenster})` : ''}`
        : undefined,
      ergebnis: d.autarkie_prozent != null ? `= ${fmtCalc(d.autarkie_prozent, 1)} %` : undefined,
    },
    {
      title: 'Eigenverbrauch', value: fmt(d.eigenverbrauch_kwh), unit: 'kWh', color: 'purple', icon: DATENROLLEN_ICONS.eigenverbrauch,
      subtitle: `EV-Quote ${fmt(d.eigenverbrauch_quote_prozent)} %${vj?.ev != null ? ` · ${VJ}: ${fmt(vj.ev)} kWh` : ''}`,
    },
    {
      title: 'Einspeisung', value: fmt(d.einspeisung_kwh), unit: 'kWh', color: 'green', icon: DATENROLLEN_ICONS.einspeisung,
      subtitle: vj?.einsp != null ? `${VJ}: ${fmt(vj.einsp)} kWh` : undefined,
    },
    {
      title: 'Netzbezug', value: fmt(d.netzbezug_kwh), unit: 'kWh', color: 'red', icon: DATENROLLEN_ICONS.netzbezug,
      subtitle: vj?.netz != null ? `${VJ}: ${fmt(vj.netz)} kWh` : undefined,
    },
    {
      title: 'Netto-Ertrag', value: fmtCalc(d.netto_ertrag_euro, 2, '—'), unit: '€', color: 'blue', icon: DATENROLLEN_ICONS.nettoErtrag,
      subtitle: 'vor Betriebskosten',
      // A6 — dieselbe Bauform wie `MonatBilanz`: Formel und Summanden aus der Leiter (Jahressummen der Posten).
      formel: herl?.netto_ertrag.formel ?? 'Einspeise-Erlös + Eigenverbrauchs-Ersparnis',
      berechnung: d.netto_ertrag_euro != null ? berechnungAus(herl?.netto_ertrag) : undefined,
      ergebnis: herl?.netto_ertrag.ergebnis_euro != null ? ergebnisZeile(d.netto_ertrag_euro) : undefined,
    },
    {
      title: 'Jahresergebnis', value: fmtCalc(jahresergebnis, 2, '—'), unit: '€',
      color: jahresergebnis != null && jahresergebnis < 0 ? 'red' : 'green', icon: DATENROLLEN_ICONS.ergebnis,
      subtitle: 'nach Betriebskosten',
      // Ohne Wert keine Formel, dafür der Grund — z. B. „fehlt: Stromrechnung (Sep 2026)" (G2/E10).
      formel: jahresergebnis != null ? (herl?.ergebnis.formel ?? 'Netto-Ertrag − Stromrechnung − Betriebskosten') : undefined,
      berechnung: jahresergebnis != null
        ? berechnungAus(herl?.ergebnis, {
          vorFeld: 'betriebskosten_anteilig_euro', wert: d.ergebnis_vor_betriebskosten_euro, label: 'vor Betriebskosten',
        })
        : undefined,
      ergebnis: ergebnisMitLuecken(jahresergebnis, d.fehlende_posten),
      hinweis: jahresergebnis == null ? fehlendHinweis(d.fehlende_posten) : undefined,
    },
    // R15-1: Kosten-Kacheln (geteilter Bauer, Jahres-Aggregat = Monats-Shape).
    ...baueNetzKostenKpis(d),
  ]
}

interface BilanzRow {
  label: string
  ist: number | null | undefined
  vj: number | null
  oj: number | null
  unit: string
  inv?: boolean
  besserVj?: boolean
  besserOj?: boolean
  /** Unterzeile am Label — die Wandlungsverluste unter „PV-Erzeugung" (HA-Bauform E4b, Bauform wie im Monat). */
  unterzeile?: Unterzeile | null
}

/** HP-1: was die Jahresroute zur Datenlage des Vergleichs liefert (`datenlage_verweise`, `datenlage_beschriftung`). */
export interface JahrDatenlage {
  verweise: BefundVerweisDaten[]
  beschriftung: string | null
}

export function JahrBilanz({
  d, dVgl, vj, oj, ojCount, vjFenster, ojFenster, istFenster, kennzahlenFenster, datenlage,
}: {
  /** Jahres-Aggregat der KOPFZAHL — alle Monate mit Daten, inkl. dem laufenden. */
  d: AktuellerMonatResponse
  /**
   * Aggregat der VERGLEICHS-Grundgesamtheit (nur abgeschlossene Monate). Ohne
   * Angabe = `d`; identisch, sobald das Jahr abgeschlossen ist.
   *
   * Getrennt, weil ein Delta beide Seiten über dasselbe Fenster rechnen muss
   * (P-12/N-65, Entscheid Gernot 2026-08-02). Nur die Vergleichsspalte zu
   * beschneiden hätte den laufenden Monat auf der IST-Seite gelassen — also genau
   * das, was N-37 verbietet, nur andersherum.
   */
  dVgl?: AktuellerMonatResponse
  vj: JahrVergleich | null
  oj: JahrVergleich | null
  ojCount: number
  /** Monatsfenster der Vergleichsspalte, `null` bei voller Deckung (s. `monatsFenster`). */
  vjFenster?: string | null
  ojFenster?: string | null
  /** Monatsfenster der IST-Spalte = die Vergleichs-Grundgesamtheit. */
  istFenster?: string | null
  /** Fenster der Kacheln darüber — gesetzt, wenn sie mehr Monate zählen als diese Tabelle. */
  kennzahlenFenster?: string | null
  /** HP-1: Symbol «siehe Daten-Checker» am Vergleich, wenn ein Befund einen Monat des Jahres nennt (Jahresroute). */
  datenlage?: JahrDatenlage
}) {
  const dv = dVgl ?? d
  // Eigenverbrauch-Färbung folgt der Autarkie-Richtung (analog Monat #337).
  const evBesser = (vglAutarkie: number | null | undefined): boolean | undefined =>
    dv.autarkie_prozent != null && vglAutarkie != null ? dv.autarkie_prozent >= vglAutarkie : undefined
  const rows: BilanzRow[] = [
    // E4b: die Verluste derselben Grundgesamtheit wie die IST-Zahl dieser Zeile (`dv`, abgeschlossene Monate).
    { label: 'PV-Erzeugung',    ist: dv.pv_erzeugung_kwh,   vj: vj?.pv ?? null,     oj: oj?.pv ?? null,     unit: 'kWh',
      unterzeile: wandlungsverlusteUnterzeile(dv) },
    { label: 'Eigenverbrauch',  ist: dv.eigenverbrauch_kwh,  vj: vj?.ev ?? null,     oj: oj?.ev ?? null,     unit: 'kWh',
      besserVj: evBesser(vj?.autarkie), besserOj: evBesser(oj?.autarkie) },
    { label: 'Direktverbrauch', ist: dv.direktverbrauch_kwh, vj: vj?.direkt ?? null, oj: oj?.direkt ?? null, unit: 'kWh' },
    { label: 'Einspeisung',     ist: dv.einspeisung_kwh,     vj: vj?.einsp ?? null,  oj: oj?.einsp ?? null,  unit: 'kWh' },
    // §9.2 — der dritte Weg der Verwendung (Σ der Monate); nur, wo es ihn gibt.
    ...(dv.abgabe_dritte_kwh != null ? [{ label: 'Abgabe an Dritte', ist: dv.abgabe_dritte_kwh, vj: null, oj: null, unit: 'kWh' } as BilanzRow] : []),
    { label: 'Netzbezug',       ist: dv.netzbezug_kwh,       vj: vj?.netz ?? null,   oj: oj?.netz ?? null,   unit: 'kWh', inv: true },
    { label: 'Gesamtverbrauch', ist: dv.gesamtverbrauch_kwh, vj: vj?.gesamt ?? null, oj: oj?.gesamt ?? null, unit: 'kWh', inv: true },
    { label: 'Autarkie',        ist: dv.autarkie_prozent,    vj: vj?.autarkie ?? null, oj: oj?.autarkie ?? null, unit: '%' },
  ]

  const dash = <span className="text-gray-300 dark:text-gray-600">—</span>
  const dec = (row: BilanzRow) => (row.unit === '%' ? 1 : 0)

  // Fund N-37: Vorjahr/Ø-Jahr sind auf die Monate beschnitten, für die das
  // angezeigte Jahr Daten hat. Steht ein Fenster an, MUSS es dranstehen — sonst
  // liest sich die Spalte wieder als ganzes Jahr. Formuliert als „gemeinsame
  // Monate", weil auch eine Lücke im VERGLEICHSjahr das Fenster verkleinert.
  // Ohne Ø-Spalte trägt deren Fenster auch nichts bei; je Spalte benannt wird nur,
  // wenn beide da sind UND sich unterscheiden (Vergleichsjahr mit eigener Lücke).
  const ojF = oj ? ojFenster : null
  const fensterText = vjFenster && ojF && vjFenster !== ojF
    ? `Vorjahr ${vjFenster} · Ø Jahre ${ojF}`
    : (vjFenster ?? ojF)
  const fensterNote = fensterText
    ? `Vergleich beschnitten auf die gemeinsamen Monate: ${fensterText}`
    : null
  // P-12/N-65: die Kacheln über der Tabelle zählen „das Jahr bis heute", diese
  // Tabelle endet einen Monat früher. Der Unterschied wird benannt, nicht verschwiegen.
  // ⭐ Seit T89667 #276 (Burkard) nennt die Notiz nicht nur die beiden Zeiträume,
  // sondern den GRUND: Er hatte 9.860 kWh über 8.428 kWh stehen sehen, beide Zahlen
  // richtig, beide Fenster bereits beschriftet — und hielt es trotzdem für einen
  // Widerspruch, weil nirgends stand, warum sie verschieden weit reichen. Die
  // Kopfzeilen tragen die Kurzform („bis heute"/„abgeschlossen", s. `CockpitJahrV4`),
  // hier ist Platz für den ganzen Satz.
  const kennzahlenNote = kennzahlenFenster
    ? `Kennzahlen oben: ${kennzahlenFenster} — sie zählen jeden Monat mit Daten, also auch den laufenden. `
      + 'Diese Tabelle rechnet nur über die abgeschlossenen Monate, damit das Delta nicht einen '
      + 'angefangenen Monat gegen einen vollen stellt.'
    : null
  const fussNoten = [
    oj ? `Ø aus ${ojCount} ${ojCount !== 1 ? 'Jahren' : 'Jahr'}` : null,
    fensterNote,
    kennzahlenNote,
  ].filter((t): t is string => t != null)
  // Kopf-Zusatz: dieselbe Angabe direkt über der Spalte (Desktop-Tabelle).
  const kopfFenster = (f: string | null | undefined) => (f
    ? <span className="block font-normal text-[10px] text-gray-400 dark:text-gray-500">{f}</span>
    : null)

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

  const pvGeraete = pvErzeugerNamen(d)

  // E11 / P4 (03.10.2026): die Hinweise des Jahres — Monate ohne Monatsabschluss (Werte aus Home Assistant), ein
  // nicht berechenbarer Monat, PV-Teilsummen der Monate — kommen fertig formuliert aus der Jahresroute
  // (`services/jahres_aggregat.py`, `falte_zeitraum`) und stehen über derselben Zeile wie im Monat.
  const jahrHerkunft = unvollstaendigHerkunft(d.hinweise, 'Jahr')

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
      {/* IST / Vorjahr / Ø-Jahr-Vergleich — eigene Parkbar (Doktrin). */}
      <Parkbar id="el:bilanz-vergleich" titel="Vergleich (IST/VJ/Ø)" className="lg:col-span-2">
        {jahrHerkunft && <HerkunftZeile herkunft={jahrHerkunft} className="mb-2" />}
        {/* HP-1 (Harte Regel Nr. 6): nennt ein Befund einen Monat des Jahres, steht hier das Symbol «siehe Daten-Checker»
            mit der Beschriftung der Summen — je Befund eine Zeile im Tooltip, ein Sprung. Text und Verweise aus der
            Antwort (`services/jahres_aggregat.py`); ohne Befund nichts. */}
        {datenlage?.beschriftung && datenlage.verweise.length > 0 && (
          <p className="mb-2 flex items-center text-xs text-gray-500 dark:text-gray-400" data-testid="jahr-datenlage">
            {datenlage.beschriftung}
            <BefundVerweis verweise={datenlage.verweise} />
          </p>
        )}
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
              <BilanzUnterzeile unterzeile={row.unterzeile} />
              <div className="flex flex-wrap gap-1.5 mt-1">
                {/* Mobil bleibt das Kürzel kurz; das Fenster steht im Tooltip und —
                    immer sichtbar — in der Fußnote unter der Anzeige. */}
                <VglChip prefix="VJ" lang={vjFenster ? `Vorjahr (${vjFenster})` : 'Vorjahr'} ist={row.ist} val={row.vj} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserVj} />
                {oj && <VglChip prefix="Ø Jahre" lang={ojFenster ? `Ø übrige Jahre (${ojFenster})` : 'Ø übrige Jahre'} ist={row.ist} val={row.oj} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserOj} />}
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
                <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>IST{kopfFenster(istFenster)}</th>
                <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Vorjahr{kopfFenster(vjFenster)}</th>
                {oj && <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Ø Jahre{kopfFenster(ojFenster)}</th>}
              </tr>
            </TableHead>
            <TableBody>
              {rows.map((row) => (
                // Kein eigener `border-b` — Zeilen-Trenner aus TableBody (`divide-y`,
                // Regel T); zusätzlicher `border-b` kollidiert (Dark-Mode-Linie nur
                // unter Zeile 1, gemessen 2026-07-11).
                <tr key={row.label}>
                  <td className={`${ZELLE} text-gray-600 dark:text-gray-400`}>
                    {row.label}
                    <BilanzUnterzeile unterzeile={row.unterzeile} />
                  </td>
                  <td className={`${ZELLE} text-right font-semibold text-gray-900 dark:text-white tabular-nums`}>
                    {fmt(row.ist, dec(row))}
                  </td>
                  <td className={`${ZELLE} text-left text-gray-500 dark:text-gray-400`}>{row.unit}</td>
                  {vglZellen(row.vj, row, row.besserVj)}
                  {oj && vglZellen(row.oj, row, row.besserOj)}
                </tr>
              ))}
            </TableBody>
          </Table>
        {fussNoten.length > 0 && (
          <p className="text-xs text-gray-400 dark:text-gray-500 mt-1.5">{fussNoten.join(' · ')}</p>
        )}
      </Parkbar>

      {/* Rechte Spalte: Grundlast-Kachel + PV-Verteilung + Geräte-Hinweis — je eigene
          Parkbar (Doktrin), gestapelt in EINER Grid-Zelle. */}
      <div>
        <Parkbar id="el:bilanz-grundlast" titel="Grundlast SOLL/IST">
          <GrundlastSollIstKachel d={d} />
        </Parkbar>

        {d.eigenverbrauch_kwh != null && d.einspeisung_kwh != null && (d.pv_erzeugung_kwh ?? 0) > 0 && (
          <Parkbar id="el:bilanz-verteilung" titel="PV-Verteilung" className="mt-4">
            <VerteilungsBalken
              titel="PV-Verteilung"
              segmente={[
                { label: 'Eigenverbr.', wert: d.eigenverbrauch_kwh, farbe: DATENROLLE.eigenverbrauch.bg },
                { label: 'Einspeisung', wert: d.einspeisung_kwh, farbe: DATENROLLE.einspeisung.bg },
                ...((d.abgabe_dritte_kwh ?? 0) > 0 ? [{ label: 'Abgabe an Dritte', wert: d.abgabe_dritte_kwh as number, farbe: KOMPONENTEN_FARBEN['sonstiges'].bg }] : []),
              ]}
            />
          </Parkbar>
        )}

        {pvGeraete.length >= 2 && (
          <Parkbar id="el:bilanz-geraete" titel="PV-Erzeugung aus" className="mt-3">
            <GeraeteHinweis label="PV-Erzeugung aus" namen={pvGeraete} />
          </Parkbar>
        )}
      </div>
    </div>
  )
}
