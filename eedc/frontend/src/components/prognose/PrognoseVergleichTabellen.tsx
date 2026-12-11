/**
 * Prognosen-Vergleich — die Tabellen «Stundenvergleich heute» (`Pvg24hTabelle`) und «7-Tage-Vergleich»
 * (`Pvg7TageTabelle`) samt Zellen (Teilung T4 aus `PrognoseVergleichTeile.tsx`).
 *
 * Hier stehen auch die Teile, die die Karten in `PrognoseVergleichTeile.tsx` mit diesen Tabellen teilen —
 * Quellen-Klassen, Spaltenplan, abgeleitete Daten, Datumsformat, Zeitpunkt-Namen, die Zellen —, damit die
 * Abhängigkeit nur in eine Richtung läuft (Karten → Tabellen, nie zurück).
 */
import { Sun, CloudSun, Cloud, CloudRain, CloudSnow, CloudLightning } from 'lucide-react'
import { Card, Table, TableHead, TableBody, TableFoot, MobilKarte, MobilKarten, TabelleAbSm } from '../ui'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { PrognosenVergleich, GenauigkeitsResponse, GenauigkeitsZeitpunkt } from '../../api/aussichten'
import { PROGNOSE_QUELLEN_TEXT, fmtZahl, heuteIso, verschiebeIsoTage } from '../../lib'
import type { PrognoseVergleichVM } from './usePrognoseVergleich'
import { Abweichung, AbweichungKopf } from './PrognoseAbweichung'

export const Q = PROGNOSE_QUELLEN_TEXT
export const eedcKlasse = (hasEedc: boolean) => (hasEedc ? Q.eedc : 'text-gray-400 dark:text-gray-500')

// ── Ein Spaltenraster für alle Quellen-Tabellen dieser Seite ────────────────
//
// **Warum es das gibt (rapahl, PN 16.08.2026).** Mit `2f30a0e6` (v4.0.16) sind
// Stundenvergleich und 7-Tage-Vergleich zur Deckung gebracht worden — 110 px
// Versatz. Seine Meldung war aber die **ganze Seite**: „In jedem Block fangen
// die Spalten an anderer Position an, obwohl es im Grunde immer die gleichen
// Kandidaten sind." Er hatte recht; gemessen waren es vier verschiedene
// `colgroup`-Raster für dieselben vier Quellen (OpenMeteo · eedc · Solcast ·
// IST). Zwei davon passten zueinander — genau die zwei aus dem Fix.
//
// Deshalb steht der Plan jetzt an **einer** Stelle. Wer eine Spalte ändert,
// ändert sie für alle; wer eine Tabelle hinzufügt, erbt das Raster.
// Gewächtert in `PrognoseVergleichTeile.stundenvergleich.test.tsx`
// (§„Spaltenflucht"): verglichen werden die **gerenderten Prozentbreiten** aller
// vier Quellen-Tabellen — nicht die Klassenfolgen. Die waren zeichengleich,
// während die Spalten trotzdem auseinanderliefen (s. `prognoseSpaltenplan`).
// Pixel kann der Test nicht messen (jsdom rechnet kein Layout); er prüft
// stattdessen die Bedingung, unter der die Flucht eintreten kann — jede Spalte
// trägt eine Breite, Summe exakt 100 %. Der Pixel-Beleg ist die Messung an der
// laufenden Box.
//
// Ausgenommen ist die Wetter-Stratifizierung: ihre Spalten (Klasse · n · MAPE ·
// MPE) sind keine Quellen, es gibt nichts, wozu sie fluchten könnte.
export interface SpaltenplanOpts {
  hasSolcast: boolean
  hasSfml: boolean
}

/**
 * Der Spaltenplan als **Prozentbreiten**, die sich zu genau 100 % summieren.
 *
 * ⚠ **Zwei Anläufe waren nötig, beide an der laufenden Box widerlegt — die
 * Lehre steckt darin, dass ein grüner Unit-Test hier nichts beweist:**
 *
 * 1. *Gleiche `colgroup`-Klassenfolge genügt.* **Falsch.** Bei
 *    `table-layout: fixed` gilt die `colgroup` nur, wo eine Breite gesetzt ist;
 *    eine Spalte **ohne** Breite holt sie aus der ersten Zeile. Dieselbe
 *    OpenMeteo-Spalte war so im Genauigkeits-Tracking (Kopf „OpenMeteo")
 *    **464 px** breit und im Stundenvergleich (Kopf „OM") **381 px**. Damit ist
 *    auch die Begründung des Fixes vom 15.08. widerlegt („bei `table-fixed`
 *    bestimmt allein sie die Spaltengrenzen").
 * 2. *Also jeder Spalte eine feste Breite geben.* **Reichte nicht.** Die Summe
 *    fester Breiten (704 px) liegt unter der Tabellenbreite; den Rest verteilt
 *    der Browser, und einzelne Zellen holen sich dabei mehr, als der Plan
 *    vorsieht (gemessen: Label-Spalte 232 gegen 188 px). Die Quellen standen
 *    danach immer noch bis zu 39 px auseinander.
 *
 * **Prozente lösen beides**, weil nichts zu verteilen übrig bleibt: Die Summe
 * ist exakt 100 %, unabhängig von Containerbreite und Kopftext. Die Gewichte
 * unten sind relativ — die Umrechnung passiert hier, damit jede Tabelle
 * dieselbe bekommt.
 */
const SPALTEN_GEWICHT = {
  platzhalter: 1,   // Wetter-Symbol (7-Tage) bzw. Platzhalter
  label: 2,         // Zeit / Datum / Zeilen-Label
  wert: 3,          // Quellen-Wertspalte (OM · eedc · Solcast · SFML · IST)
  delta: 2,         // Abweichung daneben
} as const

/** Die Spaltenbreiten in Prozent, Summe exakt 100. */
export function prognoseSpaltenplan({
  hasSolcast, hasSfml,
}: SpaltenplanOpts): number[] {
  const G = SPALTEN_GEWICHT
  const gewichte = [G.platzhalter, G.label, G.wert, G.delta, G.wert, G.delta]
  if (hasSolcast) gewichte.push(G.wert, G.delta)
  if (hasSfml) gewichte.push(G.wert)
  gewichte.push(G.wert)  // IST
  const summe = gewichte.reduce((a, b) => a + b, 0)
  // Die letzte Spalte bekommt den Rest, damit Rundungsfehler die 100 % nicht
  // verfehlen — sonst bliebe ein Pixel-Spalt, der je Tabelle anders ausfällt.
  const breiten = gewichte.map(g => Math.round((g / summe) * 10000) / 100)
  const rest = Math.round((100 - breiten.slice(0, -1).reduce((a, b) => a + b, 0)) * 100) / 100
  breiten[breiten.length - 1] = rest
  return breiten
}

/** Der Plan als `<colgroup>` — eine Zeile je Tabelle statt einer Kopie. */
export function PrognoseColgroup(opts: SpaltenplanOpts) {
  return (
    <colgroup>
      {/* Breite als Prozent-Style statt Tailwind-Klasse: die Summe muss exakt
          100 % ergeben, und dafür gibt es keine Klassen-Skala (s. oben). */}
      {prognoseSpaltenplan(opts).map((prozent, i) => (
        <col key={i} style={{ width: `${prozent}%` }} />
      ))}
    </colgroup>
  )
}

// ── Abgeleitete Daten (Chart/Tabellen) ────────────────────────────────────────
export function chartDatenVon(data: PrognosenVergleich) {
  return Array.from({ length: 24 }, (_, h) => {
    const om = data.openmeteo_stundenprofil.find(s => s.stunde === h)
    const eedc = data.eedc_stundenprofil.find(s => s.stunde === h)
    const sc = data.solcast_stundenprofil.find(s => s.stunde === h)
    const sfml = (data.sfml_stundenprofil ?? []).find(s => s.stunde === h)
    const ist = data.ist_stundenprofil.find(s => s.stunde === h)
    return {
      stunde: `${h}:00`, openmeteo: om?.kw ?? 0, eedc: eedc?.kw ?? null,
      solcast: sc?.kw ?? 0, solcast_p10: sc?.p10_kw ?? 0, solcast_p90: sc?.p90_kw ?? 0,
      sfml: sfml?.kw ?? null, ist: ist?.kw ?? null,
    }
  })
}
type ChartZeile = ReturnType<typeof chartDatenVon>[number]

/** Ab dieser Leistung gilt eine Stunde dem Chart als *hell*. */
const HELL_KW = 0.05
/** Ab dieser Leistung bekommt eine Stunde eine Tabellenzeile. */
const ZEILE_MIN_KW = 0.01

/**
 * Trägt diese Stunde einen Wert? — EINE Definition davon, **welche** Spalten
 * dabei zählen (N-51). Der Zeilenfilter der 24h-Tabelle kannte `eedc` nicht,
 * der Chart-Helfer schon: zwei Fassungen derselben Frage.
 *
 * Die **Schwelle** bleibt bewusst beim Aufrufer, und damit auch der Unterschied,
 * der keiner Drift entspringt: der Chart sucht den *hellen Bereich* und legt
 * absichtlich eine Randstunde daneben (`slice`), die Tabelle *wählt* Zeilen aus.
 * Beides zu vereinheitlichen wäre eine andere Tabelle gewesen — gemessen am
 * 04.08. gegen die Anlage: +2 Zeilen (6:00 und 22:00, beide ohne Ertrag).
 * Die Ergänzung um `eedc` selbst ändert dort 0 Zeilen (15 vorher wie nachher).
 */
function hatWert(r: ChartZeile, schwelleKw: number): boolean {
  return Math.max(r.openmeteo || 0, r.solcast || 0, r.eedc ?? 0, r.sfml ?? 0, r.ist ?? 0) > schwelleKw
}

export function sichtbareStunden(chartData: ReturnType<typeof chartDatenVon>) {
  const helle: number[] = []
  for (let i = 0; i < chartData.length; i++) {
    if (hatWert(chartData[i], HELL_KW)) helle.push(i)
  }
  const hMin = helle.length > 0 ? Math.max(0, helle[0] - 1) : 0
  const hMax = helle.length > 0 ? Math.min(23, helle[helle.length - 1] + 1) : 23
  return chartData.slice(hMin, hMax + 1)
}
export interface StundenSumme {
  /** Letzte volle Stunde mit IST — `null`, wenn der Tag noch kein IST hat. */
  bisStunde: number | null
  /** Ganzer Tag abgedeckt ⇒ die Zeile trägt keine „bis HH:00"-Kennzeichnung. */
  vollerTag: boolean
  openmeteo: number
  eedc: number
  solcast: number
  sfml: number
  /** Σ IST derselben Stunden — `null`, solange nichts gemessen ist. */
  ist: number | null
}

/**
 * Σ-Zeile des Stundenvergleichs: sie vergleicht **nur den bisher gelaufenen
 * Tag** (Entscheid B4, Rainer PN 90004/89980).
 *
 * Vorher stand die Prognose des **ganzen** Tages gegen das IST **bis jetzt** —
 * „Σ eedc 64,1 ▲ 59,7" gegen „IST 4,4". Die Abweichung maß damit vor allem,
 * wie spät am Tag man hinsieht.
 *
 * Grenze ist die letzte Stunde, für die ein IST vorliegt, höchstens jedoch
 * `aktuelleStunde`: nach der Backward-Konvention trägt Slot N die Energie von
 * [N-1, N), Slot `aktuelleStunde + 1` läuft also noch. Stunden ohne IST bleiben
 * in **allen** Spalten außen vor, damit die vier Summen paarweise dasselbe
 * Fenster meinen — auch bei einer Messlücke mittendrin.
 *
 * Kein IST im Tag (Prognose für morgen) ⇒ `bisStunde === null`: die Zeile zeigt
 * die volle Prognosesumme und **kein** Delta — keine 0-%-Behauptung.
 */
export function stundenSummeVon(chartData: ReturnType<typeof chartDatenVon>, aktuelleStunde: number | null): StundenSumme {
  const grenze = aktuelleStunde ?? 23
  const mitIst = chartData.filter((r, h) => h <= grenze && r.ist !== null)
  const bisStunde = mitIst.length > 0 ? parseInt(mitIst[mitIst.length - 1].stunde) : null
  const zeilen = bisStunde === null ? chartData : mitIst
  const summe = (f: (r: ReturnType<typeof chartDatenVon>[number]) => number) => zeilen.reduce((s, r) => s + f(r), 0)
  return {
    bisStunde,
    vollerTag: bisStunde !== null && mitIst.length === chartData.length,
    openmeteo: summe(r => r.openmeteo),
    eedc: summe(r => r.eedc ?? 0),
    solcast: summe(r => r.solcast),
    sfml: summe(r => r.sfml ?? 0),
    ist: bisStunde === null ? null : summe(r => r.ist ?? 0),
  }
}

function vergleichsTageVon(data: PrognosenVergleich, genauigkeit: GenauigkeitsResponse | null, hasEedc: boolean) {
  // LOKALES Datum (F-5): mit `toISOString()` stand hier zwischen 00:00 und 02:00
  // Ortszeit noch gestern, während `data.*_heute_kwh` vom Backend den heutigen
  // Tag beschreibt. Die „heute"-Zeile trug dann das Datum D−1 mit den Werten
  // von D, und `zukunft` (Filter `> heute`) lieferte D gleich noch einmal —
  // zwei Zeilen mit identischen Zahlen in allen drei Quellenspalten.
  const heute = heuteIso()
  const historisch = (genauigkeit?.tage ?? []).filter(t => t.datum < heute).slice(-4).map(t => ({
    datum: t.datum, om_kwh: t.openmeteo_kwh, eedc_kwh: t.eedc_kwh, sc_kwh: t.solcast_kwh,
    sc_p10: null as number | null, sc_p90: null as number | null,
    // SFML hat für die Vergangenheit keinen Wert: eedc führt darüber bewusst keine
    // Mitschrift — genau die wäre das „rolling", gegen das die Tom-HA-Zusage geht.
    sfml_kwh: null as number | null,
    wetter_symbol: t.wetter_symbol ?? null, temp_max: t.temperatur_max_c ?? null, ist_kwh: t.ist_kwh, ist_partiell: false,
  }))
  const omHeute = data.openmeteo_tage.find(om => om.datum === heute)
  const heuteZeile = {
    datum: heute, om_kwh: data.openmeteo_heute_kwh, eedc_kwh: hasEedc ? data.eedc_heute_kwh : null,
    sc_kwh: data.solcast_heute_kwh, sc_p10: data.solcast_p10_kwh ?? null, sc_p90: data.solcast_p90_kwh ?? null,
    sfml_kwh: data.sfml_heute_kwh ?? null,
    wetter_symbol: (omHeute?.wetter_symbol ?? null) as string | null, temp_max: (omHeute?.temperatur_max_c ?? null) as number | null,
    ist_kwh: data.ist_heute_kwh, ist_partiell: true,
  }
  // SFML liefert zwei Zukunftstage (morgen, übermorgen); der dritte bleibt leer.
  // Zuordnung über das **Datum**, nicht über die Position in der OpenMeteo-Liste:
  // fehlt dort ein Tag, säße der Übermorgen-Wert sonst auf dem falschen Datum.
  const tagPlus = (n: number) => verschiebeIsoTage(heute, n)
  const sfmlJeDatum: Record<string, number | null> = {
    [tagPlus(1)]: data.sfml_morgen_kwh ?? null,
    [tagPlus(2)]: data.sfml_uebermorgen_kwh ?? null,
  }
  const zukunft = data.openmeteo_tage.filter(om => om.datum > heute).slice(0, 3).map((om) => {
    const sc = data.solcast_tage.find(s => s.datum === om.datum)
    return {
      datum: om.datum, om_kwh: om.pv_prognose_kwh as number | null,
      // Prognose-Kanon: eedc je Tag kommt jetzt vom Backend (kein client-
      // seitiges `om × Lernfaktor`-Nachrechnen mehr — war eine Drift-Quelle).
      eedc_kwh: hasEedc ? (om.eedc_kwh ?? null) : null,
      sc_kwh: sc?.kwh ?? null, sc_p10: sc?.p10 ?? null, sc_p90: sc?.p90 ?? null,
      sfml_kwh: sfmlJeDatum[om.datum] ?? null,
      wetter_symbol: om.wetter_symbol as string | null, temp_max: om.temperatur_max_c as number | null,
      ist_kwh: null as number | null, ist_partiell: false,
    }
  })
  return [...historisch, heuteZeile, ...zukunft]
}

function WetterIcon({ symbol, className = 'h-5 w-5' }: { symbol: string; className?: string }) {
  switch (symbol) {
    case 'sunny': return <Sun className={`${className} text-yellow-500`} />
    case 'mostly_sunny': return <CloudSun className={`${className} text-yellow-400`} />
    case 'partly_cloudy': return <CloudSun className={`${className} text-yellow-300`} />
    case 'cloudy': return <Cloud className={`${className} text-gray-500`} />
    case 'rainy': case 'drizzle': case 'showers': return <CloudRain className={`${className} text-blue-500`} />
    case 'snowy': case 'snow_showers': return <CloudSnow className={`${className} text-blue-300`} />
    case 'thunderstorm': return <CloudLightning className={`${className} text-purple-500`} />
    default: return <Sun className={`${className} text-yellow-400`} />
  }
}
export function formatDatum(datum: string): string {
  return new Date(datum).toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' })
}

export const ZEITPUNKT_LABEL: Record<GenauigkeitsZeitpunkt, string> = { day_ahead: 'Day-Ahead', mittag: 'Mittag', abend: 'Abend' }

/**
 * Eine Prognose-Spalte: **zwei** Zellen — der Wert, daneben seine Einwertung
 * (Entscheid Gernot, 04.08.). Vorher standen beide in einer Zelle; sobald die
 * Prozentangabe dazukam (P-5), wanderte die rechtsbündige Zahl mit der Länge des
 * Δ und die Werte fluchteten nicht mehr untereinander. Getrennt bleibt die
 * Wert-Achse ruhig und die Einwertung wird selbst zu einer Leseachse.
 *
 * Die Delta-Bedingung stand davor dreimal nebeneinander in der Zeile, je Spalte
 * leicht anders (PN 90004); seit P-5 rendert auch das Genauigkeits-Tracking
 * hierüber, das bis dahin eine eigene Zelle mit eigener Sprache hatte.
 *
 * `leerGedimmt` = ein fehlender Wert heißt hier „diese Quelle gibt es nicht"
 * (kein Lernfaktor, kein Solcast) und nicht „Messlücke".
 */
export function PvgPrognoseZelle({ wert, ist, klasse = '', stellen = 2, leerGedimmt = false, gemessen = true, wertKlasse = '', extra, leerText }: {
  wert: number | null; ist: number | null; klasse?: string; stellen?: number
  leerGedimmt?: boolean; gemessen?: boolean; wertKlasse?: string; extra?: React.ReactNode
  /** Inhalt der leeren Zelle statt des Strichs (N-782: «nicht erhoben» im Genauigkeits-Tracking). */
  leerText?: React.ReactNode
}) {
  return (
    <>
      <td className={`${ZELLE} text-right font-mono ${klasse}`}>
        {wert === null
          ? (leerText ?? (leerGedimmt ? <span className="text-gray-400 dark:text-gray-500">—</span> : '—'))
          : <span className={wertKlasse}>{fmtZahl(wert, stellen)}</span>}
        {wert !== null && extra}
      </td>
      <td className={`${ZELLE} text-right font-mono ${klasse}`}>
        {wert !== null && ist !== null && <Abweichung prognose={wert} ist={ist} gemessen={gemessen} stellen={stellen} />}
      </td>
    </>
  )
}

/**
 * Eine Prognose-Zelle **ohne** Einwertung — der Weg, auf dem SFML in den
 * Vergleich kommt.
 *
 * Warum ohne Δ: eedc hat Tom-HA zugesagt, SFML in **keine** Genauigkeits-
 * Gegenüberstellung gegen eedc/Solcast zu stellen. Die Zusage steht seit jeher
 * im Backend, an genau der Stelle, die die SFML-Werte liefert
 * (`api/routes/prognosen.py`: „Einzelquellen-Treue (#110 A) … KEIN
 * Cross-Quellen-Genauigkeits-Ranking").
 *
 * Den **Wert treu anzuzeigen** ist davon ausdrücklich nicht betroffen — und er
 * fehlte bisher ausgerechnet denen, die SFML als Quelle gewählt haben: das
 * Backend liefert `sfml_*` seit jeher mit, der Vergleich las es nie. Sie sahen
 * drei Zahlen, aber nicht die, mit der eedc bei ihnen rechnet.
 */
export function PvgWertZelle({ wert, klasse = '', stellen = 2 }: { wert: number | null; klasse?: string; stellen?: number }) {
  return (
    <td className={`${ZELLE} text-right font-mono ${klasse}`}>
      {wert === null ? <span className="text-gray-400 dark:text-gray-500">—</span> : fmtZahl(wert, stellen)}
    </td>
  )
}

export function Pvg24hTabelle({ vm }: { vm: PrognoseVergleichVM }) {
  const { data } = vm
  if (!data) return null
  const hasSolcast = data.solcast_verfuegbar
  const hasEedc = data.eedc_lernfaktor !== null || data.eedc_heute_kwh !== null
  const hasSfml = data.sfml_verfuegbar === true
  const chartData = chartDatenVon(data)
  const summe = stundenSummeVon(chartData, data.aktuelle_stunde)
  return (
    <Card>
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">Stundenvergleich heute</h3>
      <Table zeilen={24} mitFuss className="table-fixed">
        {/* Spaltenplan IDENTISCH zur 7-Tage-Tabelle darunter (Gernot 2026-08-15):
            beide stehen im selben Block „Tages-/Stundenprofil" unmittelbar
            untereinander, und OM/eedc/SC sollen dabei fluchten. Die erste Spalte
            ist deshalb ein Platzhalter für deren Wetter-Symbol — ohne ihn beginnt
            die OM-Spalte hier 112 px weiter links (w-16 gegen w-20 + w-24; am
            Screenshot mit ~110 px Versatz gemessen). Der Versatz stammt aus dem
            IA-V4-Umbau (`eda34e7a`, v4.0.0) und fiel erst auf, als P-5 alle
            übrigen Spalten zur Deckung brachte. Wächter:
            `PrognoseVergleichTeile.stundenvergleich.test.tsx` — „beide Tabellen
            tragen denselben Spaltenplan". Wer hier eine Spalte ändert, ändert
            sie in `Pvg7TageTabelle` mit. */}
        <PrognoseColgroup hasSolcast={hasSolcast} hasSfml={hasSfml} />
        <TableHead>
          <tr className="border-b border-gray-200 dark:border-gray-700">
            {/* Platzhalter der Wetter-Spalte der 7-Tage-Tabelle — hält den
                Spaltenplan beider Tabellen deckungsgleich (s. colgroup oben). */}
            <th className={KOPF_ZELLE} aria-hidden="true" />
            <th className={`${KOPF_ZELLE} text-left text-gray-500`}>Std.</th>
            <th className={`${KOPF_ZELLE} text-right ${Q.openmeteo}`}>OM</th>
            <AbweichungKopf quelle="OpenMeteo" klasse={Q.openmeteo} />
            <th className={`${KOPF_ZELLE} text-right ${eedcKlasse(hasEedc)}`}>eedc</th>
            <AbweichungKopf quelle="eedc" klasse={eedcKlasse(hasEedc)} />
            {hasSolcast && <th className={`${KOPF_ZELLE} text-right ${Q.solcast}`}>SC</th>}
            {hasSolcast && <AbweichungKopf quelle="Solcast" klasse={Q.solcast} />}
            {hasSfml && (
              <th className={`${KOPF_ZELLE} text-right ${Q.sfml}`}>
                <SimpleTooltip text="Solar Forecast ML — deine gewählte Prognosequelle. Wird als Wert gezeigt, aber nicht gegen die anderen Quellen bewertet.">
                  <span>SFML</span>
                </SimpleTooltip>
              </th>
            )}
            <th className={`${KOPF_ZELLE} text-right ${Q.ist}`}>IST</th>
          </tr>
        </TableHead>
        <TableBody>
          {chartData.filter(r => hatWert(r, ZEILE_MIN_KW)).map((row) => {
            const h = parseInt(row.stunde)
            const isPast = data.aktuelle_stunde !== null && h <= data.aktuelle_stunde
            const istVal = row.ist
            return (
              <tr key={row.stunde} className={`border-b border-gray-50 dark:border-gray-800 ${isPast ? 'bg-gray-50/50 dark:bg-gray-800/30' : ''}`}>
                <td className={ZELLE} aria-hidden="true" />
                <td className={`${ZELLE} font-mono text-gray-900 dark:text-white`}>{row.stunde}</td>
                <PvgPrognoseZelle wert={row.openmeteo} ist={istVal} />
                <PvgPrognoseZelle wert={hasEedc ? row.eedc : null} ist={istVal} klasse={eedcKlasse(hasEedc)} />
                {hasSolcast && <PvgPrognoseZelle wert={row.solcast} ist={istVal} />}
                {hasSfml && <PvgWertZelle wert={row.sfml} klasse={Q.sfml} />}
                <td className={`${ZELLE} text-right font-mono font-semibold text-green-600 dark:text-green-400`}>{istVal !== null ? fmtZahl(istVal, 2) : <span className="text-gray-400 dark:text-gray-500">—</span>}</td>
              </tr>
            )
          })}
        </TableBody>
        <TableFoot>
          <tr>
            <td className={ZELLE} aria-hidden="true" />
            <td className={`${ZELLE} text-gray-900 dark:text-white`}>
              Σ
              {summe.bisStunde !== null && !summe.vollerTag && (
                <SimpleTooltip text={`Verglichen wird nur der bereits gelaufene Tag: Prognose und IST derselben Stunden, bis ${summe.bisStunde}:00. Die Tagesprognose steht in den Kacheln darüber.`}>
                  <span className="block text-[10px] font-normal text-gray-500 dark:text-gray-400">bis {summe.bisStunde}:00</span>
                </SimpleTooltip>
              )}
            </td>
            <PvgPrognoseZelle wert={summe.openmeteo} ist={summe.ist} klasse={Q.openmeteo} stellen={1} />
            <PvgPrognoseZelle wert={hasEedc ? summe.eedc : null} ist={summe.ist} klasse={eedcKlasse(hasEedc)} stellen={1} />
            {hasSolcast && <PvgPrognoseZelle wert={summe.solcast} ist={summe.ist} klasse={Q.solcast} stellen={1} />}
            {hasSfml && <PvgWertZelle wert={summe.sfml} klasse={Q.sfml} stellen={1} />}
            <td className={`${ZELLE} text-right font-mono ${Q.ist}`}>{summe.ist !== null ? fmtZahl(summe.ist, 1) : '—'}</td>
          </tr>
        </TableFoot>
      </Table>
    </Card>
  )
}

export function Pvg7TageTabelle({ vm }: { vm: PrognoseVergleichVM }) {
  const { data, genauigkeit } = vm
  if (!data) return null
  const hasSolcast = data.solcast_verfuegbar
  const hasEedc = data.eedc_lernfaktor !== null || data.eedc_heute_kwh !== null
  const hasSfml = data.sfml_verfuegbar === true
  const vergleichsTage = vergleichsTageVon(data, genauigkeit, hasEedc)
  return (
    <Card>
      <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">7-Tage-Vergleich{genauigkeit && genauigkeit.tage.length > 0 && <span className="text-sm font-normal text-gray-500 ml-2">(zurückliegende Tage: Stand {ZEITPUNKT_LABEL[vm.genauigkeitsZeitpunkt]}, wie im Genauigkeits-Tracking)</span>}</h3>
      <MobilKarten>
        {vergleichsTage.map((tag) => {
          const ref = tag.ist_kwh
          const prognosen = [tag.om_kwh, tag.eedc_kwh, tag.sc_kwh].filter((v): v is number => v !== null)
          const mean = prognosen.length > 1 ? prognosen.reduce((a, b) => a + b, 0) / prognosen.length : null
          const devRef = tag.ist_partiell ? mean : (ref ?? mean)
          const devGemessen = !tag.ist_partiell && ref !== null
          const quellen: { label: string; klasse: string; wert: number | null; bewertet: boolean; extra?: React.ReactNode }[] = [
            { label: 'OM', klasse: Q.openmeteo, wert: tag.om_kwh, bewertet: true },
            { label: 'eedc', klasse: eedcKlasse(hasEedc), wert: hasEedc ? tag.eedc_kwh : null, bewertet: true },
          ]
          if (hasSolcast) quellen.push({
            label: 'Solcast', klasse: Q.solcast, wert: tag.sc_kwh, bewertet: true,
            extra: tag.sc_p10 !== null && tag.sc_p90 !== null
              ? <span className="text-gray-400 dark:text-gray-500 text-[10px] ml-1">({fmtZahl(tag.sc_p10, 0)}–{fmtZahl(tag.sc_p90, 0)})</span>
              : null,
          })
          // SFML steht als Wert, ohne Δ und ohne Bewertung — dieselbe Linie wie
          // in der Tabelle (kein Cross-Quellen-Ranking).
          if (hasSfml) quellen.push({ label: 'SFML', klasse: Q.sfml, wert: tag.sfml_kwh, bewertet: false })
          return (
            <MobilKarte
              key={tag.datum}
              titel={
                <span className="flex items-center gap-1.5">
                  {tag.wetter_symbol !== null && <WetterIcon symbol={tag.wetter_symbol} className="h-4 w-4" />}
                  {formatDatum(tag.datum)}
                  {tag.temp_max !== null && <span className="text-xs font-normal text-gray-500">{tag.temp_max}°</span>}
                </span>
              }
              kopfWert={
                <span className={`font-mono font-semibold tabular-nums ${tag.ist_kwh !== null ? Q.ist : 'text-gray-400 dark:text-gray-500'}`}>
                  {tag.ist_kwh !== null
                    ? <>IST {fmtZahl(tag.ist_kwh, 1)}{tag.ist_partiell && <span className="text-gray-400 dark:text-gray-500 text-[10px] font-normal ml-1">bisher</span>}</>
                    : <span className="text-xs">⌀ {mean != null ? fmtZahl(mean, 0) : '—'}</span>}
                </span>
              }
              zeilen={quellen.map((q) => ({
                label: q.label,
                klasse: q.klasse,
                wert: <>{q.wert !== null ? fmtZahl(q.wert, 1) : '—'}{q.extra}</>,
                zusatz: q.bewertet && q.wert !== null && devRef !== null
                  ? <Abweichung prognose={q.wert} ist={devRef} gemessen={devGemessen} stellen={1} />
                  : null,
              }))}
            />
          )
        })}
      </MobilKarten>
      <TabelleAbSm>
        <Table className="table-fixed">
          <PrognoseColgroup hasSolcast={hasSolcast} hasSfml={hasSfml} />
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700">
              <th className={KOPF_ZELLE} aria-label="Wetter"></th>
              <th className={`${KOPF_ZELLE} text-left text-gray-500`}>Datum</th>
              <th className={`${KOPF_ZELLE} text-right ${Q.openmeteo}`}>OM</th>
              <AbweichungKopf quelle="OpenMeteo" klasse={Q.openmeteo} />
              <th className={`${KOPF_ZELLE} text-right ${eedcKlasse(hasEedc)}`}>eedc</th>
              <AbweichungKopf quelle="eedc" klasse={eedcKlasse(hasEedc)} />
              {hasSolcast && <th className={`${KOPF_ZELLE} text-right ${Q.solcast}`}>Solcast</th>}
              {hasSolcast && <AbweichungKopf quelle="Solcast" klasse={Q.solcast} />}
              {hasSfml && (
                <th className={`${KOPF_ZELLE} text-right ${Q.sfml}`}>
                  <SimpleTooltip text="Solar Forecast ML — deine gewählte Prognosequelle. Wird als Wert gezeigt, aber nicht gegen die anderen Quellen bewertet; für zurückliegende Tage führt eedc dazu keine Mitschrift.">
                    <span>SFML</span>
                  </SimpleTooltip>
                </th>
              )}
              <th className={`${KOPF_ZELLE} text-right ${Q.ist}`}>IST</th>
            </tr>
          </TableHead>
          <TableBody>
            {vergleichsTage.map((tag, idx) => {
              const ref = tag.ist_kwh
              const prognosen = [tag.om_kwh, tag.eedc_kwh, tag.sc_kwh].filter((v): v is number => v !== null)
              const mean = prognosen.length > 1 ? prognosen.reduce((a, b) => a + b, 0) / prognosen.length : null
              const devRef = tag.ist_partiell ? mean : (ref ?? mean)
              // Die Referenz ist nur dann ein gemessenes IST, wenn der Tag durch ist.
              // Beim laufenden Tag und in der Zukunft steht dort das Mittel der
              // Prognosen — dagegen ist ein „± 0,0" keine Aussage über die Welt.
              // Vorher rief diese Tabelle als einzige nie mit `gemessen`, weshalb sie
              // auch für abgeschlossene Tage unterdrückte (P-5, am Code gefunden).
              const devGemessen = !tag.ist_partiell && ref !== null
              const isFirstFuture = idx > 0 && vergleichsTage[idx - 1].ist_kwh !== null && tag.ist_kwh === null
              return (
                <tr key={tag.datum} className={`border-b border-gray-100 dark:border-gray-800${isFirstFuture ? ' border-t-2 border-t-gray-300 dark:border-t-gray-600' : ''}`}>
                  <td className={`${ZELLE} text-center`}>{tag.wetter_symbol !== null ? (<div className="flex items-center justify-center gap-1"><WetterIcon symbol={tag.wetter_symbol} className="h-4 w-4" />{tag.temp_max !== null && <span className="text-xs text-gray-500">{tag.temp_max}°</span>}</div>) : null}</td>
                  <td className={`${ZELLE} text-gray-900 dark:text-white`}>{formatDatum(tag.datum)}</td>
                  <PvgPrognoseZelle wert={tag.om_kwh} ist={devRef} stellen={1} gemessen={devGemessen} />
                  <PvgPrognoseZelle wert={hasEedc ? tag.eedc_kwh : null} ist={devRef} klasse={eedcKlasse(hasEedc)} stellen={1} gemessen={devGemessen} />
                  {hasSolcast && (
                    <PvgPrognoseZelle
                      wert={tag.sc_kwh} ist={devRef} stellen={1} gemessen={devGemessen} wertKlasse="font-semibold"
                      extra={tag.sc_p10 !== null && tag.sc_p90 !== null
                        ? <span className="text-gray-400 dark:text-gray-500 text-xs ml-1">({fmtZahl(tag.sc_p10, 0)}–{fmtZahl(tag.sc_p90, 0)})</span>
                        : null}
                    />
                  )}
                  {hasSfml && <PvgWertZelle wert={tag.sfml_kwh} klasse={Q.sfml} stellen={1} />}
                  <td className={`${ZELLE} text-right font-mono font-semibold text-green-600 dark:text-green-400`}>{tag.ist_kwh !== null ? (<>{fmtZahl(tag.ist_kwh, 1)}{tag.ist_partiell && <span className="text-gray-400 dark:text-gray-500 text-[10px] font-normal ml-1">bisher</span>}</>) : <span className="text-gray-400 dark:text-gray-500 text-xs">⌀{mean != null ? fmtZahl(mean, 0) : '—'}</span>}</td>
                </tr>
              )
            })}
          </TableBody>
        </Table>
      </TabelleAbSm>
    </Card>
  )
}
