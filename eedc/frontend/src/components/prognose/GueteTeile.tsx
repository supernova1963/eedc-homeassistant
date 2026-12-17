/**
 * Prognosegüte und Quellen-Vergleich — Bausteine der Seite *Auswertungen → Prognose* («App: Prognose-Seiten», Stufe C4,
 * Regelblätter O-5 und O-6). Ersetzt die Karten «KPI-Matrix» und «Genauigkeits-Tracking» des Blocks
 * «Quellen-Genauigkeit» (MAPE in Prozent, Ausreißer, Empfehlung).
 *
 * Der Client rechnet nichts: jede Zahl ist ein Feld der Route «guete» (`api/prognoseGuete.ts`) — Kennzahlen je Zeile
 * über die gemeinsamen Tage ihrer Tabelle (`guete` = Prognosegüte im Mindestfall, `quellen_vergleich` = jede gezählte
 * Quelle; jede Tabelle mit eigenen Tagen), die Tage des Zeitraums mit dem gezählten Ist, der Nutzen der Korrektur je Monat, die
 * Quelle der Anlage, Regel F-21. Keine Reihenfolge nach Rang, keine Empfehlung, keine Sterne (O-6 Punkt 1).
 *
 * Ansichten (fünfte Stufe «Abnahme», Go Gernot 12.12.2026): «Prognosegüte» und «Quellen-Vergleich» zeigen ihre Kennzahlen
 * als Balkenfelder (`KennzahlenBalken`, Standard) oder als diese Tabelle — umgeschaltet im Kopf des Blocks und im Fokus
 * («Weg 2», `Block.umschalter`). Die Sätze über und unter der Tabelle stehen in beiden Ansichten; die Tabelle samt
 * Spaltenplan bleibt unverändert.
 *
 * Grundmengen (Stufen-Blatt C4): «gemeinsame Tage» heißen nur die Tage der Kennzahlen; die Tage des Zeitraums, die Tage
 * des Nutzens je Monat und die Tage des Korrektur-Wächters tragen je ihre eigene Beschriftung. Kein Baustein blendet einen
 * Tag aus oder markiert ihn als Ausreißer: ein Tag ohne PV-Messwert steht mit «—» und Grund, ein Tag mit 0 kWh mit 0.
 */
import type { ReactNode } from 'react'
import { Card, SegmentControl, Table, TableHead, TableBody, MobilKarte, MobilKarten, TabelleAbSm } from '../ui'
import { ZELLE, KOPF_ZELLE } from '../ui/tabelleMasse'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { KENNZAHLEN_BALKEN_FARBEN, PROGNOSE_QUELLEN_BG, PROGNOSE_QUELLEN_TEXT, fmtZahl, formatDatum, formatZeitraumKurz } from '../../lib'
import type { GueteAntwort, GueteStand, GueteTabelle, GueteZeile, GueteZeitraum } from '../../api/prognoseGuete'
import type { PrognoseGueteVM } from './usePrognoseGuete'
import { fremdeZeilen } from './usePrognoseGuete'
import { KennzahlenBalken, type BalkenZeile } from './KennzahlenBalken'
import {
  ZEITRAUM_OPTIONEN, STAND_OPTIONEN, STAND_ERKLAERUNG,
  SPALTE_TAGESFEHLER, SPALTE_SCHIEFLAGE, SPALTE_FEHLER_JE_ERTRAG, SPALTE_TREFFER,
  TIPP_TAGESFEHLER, TIPP_SCHIEFLAGE, TIPP_FEHLER_JE_ERTRAG, TIPP_TREFFER,
  MARKE_NICHT_BELASTBAR, nichtBelastbarSatz, gemeinsameTageSatz, MINDESTFALL_EINLEITUNG, LEER_SATZ,
  MONATSMITTEL_FEHLT_SATZ, MINDESTFALL_ZEILEN, ZEILE_TIPP, mindestfallName, quelleName,
  QUELLEN_VERGLEICH_EINLEITUNG, QUELLEN_VERGLEICH_LEER, MARKE_QUELLE_DER_ANLAGE, SFML_VORTAG_SATZ, seitSatz, nichtGezaehltSatz,
  type NichtGezaehltOrt,
  TAGE_EINLEITUNG, SPALTE_IST, SPALTE_ZAEHLT, grundText,
  NUTZEN_EINLEITUNG, NUTZEN_GRUNDMENGE, SPALTE_MONAT, SPALTE_NUTZEN, SPALTE_NUTZEN_TAGE, monatText,
  korrekturAusgesetztSatz,
} from './gueteTexte'

const KOPF = `${KOPF_ZELLE} text-gray-500 dark:text-gray-400`
const LEER = '—'
const MARKE = 'rounded-full px-2 py-0.5 text-xs'

const kwh = (v: number | null | undefined) => (v === null || v === undefined ? LEER : `${fmtZahl(v, 1)} kWh`)
const mitVorzeichen = (v: number | null | undefined) =>
  (v === null || v === undefined ? LEER : `${v > 0 ? '+' : ''}${fmtZahl(v, 1)} kWh`)
const prozent = (v: number | null | undefined) => (v === null || v === undefined ? LEER : `${fmtZahl(v, 0)} %`)
const treffer = (z: GueteZeile) => (z.treffer_prozent === null ? LEER : `${fmtZahl(z.treffer_prozent, 0)} % (${z.treffer_tage} T.)`)
const quellenKlasse = (q: string) => (PROGNOSE_QUELLEN_TEXT as Record<string, string>)[q] ?? 'text-gray-700 dark:text-gray-300'

/** Zeitraum und Stand — gelten für beide Blöcke (ein Abruf). */
export function GueteWahl({ vm }: { vm: PrognoseGueteVM }) {
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-3">
        <SegmentControl
          ariaLabel="Zeitraum" size="sm"
          optionen={ZEITRAUM_OPTIONEN}
          value={String(vm.zeitraum)}
          onChange={(k) => vm.setZeitraum(Number(k) as GueteZeitraum)}
        />
        <SegmentControl
          ariaLabel="Stand" size="sm"
          optionen={STAND_OPTIONEN}
          value={vm.stand}
          onChange={(k) => vm.setStand(k as GueteStand)}
        />
      </div>
      <p className="text-xs text-gray-500 dark:text-gray-400">{STAND_ERKLAERUNG[vm.stand]}</p>
    </div>
  )
}

/** Grundmenge und «noch nicht belastbar» einer Tabelle — jede Tabelle nennt ihre eigenen Tage (erster bis letzter
 *  gemeinsamer Tag) und den Stand, für den die Antwort gezählt hat (`g.stand`, nicht die Wahl: beim Umschalten steht
 *  noch die vorige Antwort da). */
function Kopfzeile({ antwort, g }: { antwort: GueteAntwort; g: GueteTabelle }) {
  const erster = g.erster_tag ? formatDatum(g.erster_tag) : null
  const letzter = g.letzter_tag ? formatDatum(g.letzter_tag) : null
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500 dark:text-gray-400">
      <span>{gemeinsameTageSatz(g.tage, erster, letzter, formatZeitraumKurz(antwort.von, antwort.bis), g.stand)}</span>
      {!g.belastbar && (
        <SimpleTooltip text={nichtBelastbarSatz(antwort.belastbar_ab_tagen)}>
          <span className={`${MARKE} bg-amber-50 dark:bg-amber-900/20 text-amber-700 dark:text-amber-300`}>
            {MARKE_NICHT_BELASTBAR}
          </span>
        </SimpleTooltip>
      )}
    </div>
  )
}

/**
 * Spaltenplan der sechs Kennzahlen-Tabellen (Prognosegüte, Quellen-Vergleich und je Tabelle «Nach Wetterlage» und «Nach
 * Monat») in Prozent, Summe 100: die vier Zahlenspalten stehen in allen sechs Tabellen in einer Flucht, und in den Tabellen
 * nach Wetterlage und Monat auch «Gruppe» und «Zeile» (Gernot 12.12.2026 im Lab: «Die Spalte Zeile springt über die 4
 * Tabellen horizontal»). Vorher bestimmte der längste Zeilenname jeder Tabelle ihre Spaltenbreiten.
 * Prozente statt fester Breiten wie im Spaltenplan der Vergleichstabellen (`PrognoseVergleichTabellen.tsx`,
 * `prognoseSpaltenplan`): es bleibt nichts zu verteilen. Die Tabelle behält das automatische Layout — wird der Block zu
 * schmal (unter 1024 px Fensterbreite), schiebt der Inhalt die Spalten auseinander und die Tabelle rollt wie bisher, statt
 * Kopf und Zahl abzuschneiden. Namen brechen innerhalb ihrer Spalte um.
 */
const ZAHL_SPALTE_PROZENT = 13
const GRUPPE_SPALTE_PROZENT = 20
export const KENNZAHLEN_SPALTEN = {
  /** Namensspalte und vier Zahlenspalten (Prognosegüte, Quellen-Vergleich). */
  name: [100 - 4 * ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT],
  /** Gruppe, Zeile und vier Zahlenspalten (Nach Wetterlage, Nach Monat) — Gruppe + Zeile = die Namensspalte oben. */
  gruppe: [GRUPPE_SPALTE_PROZENT, 100 - 4 * ZAHL_SPALTE_PROZENT - GRUPPE_SPALTE_PROZENT,
    ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT, ZAHL_SPALTE_PROZENT],
} as const

/** Der Spaltenplan als `<colgroup>` — eine Stelle für alle sechs Tabellen. */
export function KennzahlenColgroup({ plan }: { plan: keyof typeof KENNZAHLEN_SPALTEN }) {
  return (
    <colgroup>
      {/* Breite als Prozent-Style (keine Klassen-Skala ergibt genau 100 %), wie `PrognoseColgroup`. */}
      {KENNZAHLEN_SPALTEN[plan].map((prozent, i) => <col key={i} style={{ width: `${prozent}%` }} />)}
    </colgroup>
  )
}

/** Zelle eines Namens: wie `ZELLE`, aber mit Umbruch — ein langer Name bricht in seiner Spalte um, statt sie zu verbreitern. */
const ZELLE_NAME = ZELLE.replace('whitespace-nowrap', 'whitespace-normal')

interface ZeilenAnsicht { zeile: GueteZeile; name: ReactNode; klasse: string; tipp?: string; zusatz?: ReactNode }

/** Ansicht der Kennzahlen eines Blocks (Umschalter «Diagramm | Tabelle»). */
export type KennzahlenAnsicht = 'chart' | 'tabelle'

/** Eine Zeile als Balken: dieselben Felder und Texte wie in der Tabelle; Vergleichszeilen grau. */
function alsBalken(z: ZeilenAnsicht): BalkenZeile {
  const q = z.zeile
  const balken = q.art === 'quelle'
    ? (PROGNOSE_QUELLEN_BG as Record<string, string>)[q.quelle] ?? KENNZAHLEN_BALKEN_FARBEN.vergleich
    : KENNZAHLEN_BALKEN_FARBEN.vergleich
  return {
    schluessel: q.quelle, name: z.tipp ? <SimpleTooltip text={z.tipp}><span>{z.name}</span></SimpleTooltip> : z.name,
    zusatz: z.zusatz, klasse: z.klasse, balken,
    werte: { tagesfehler: q.tagesfehler_kwh, schieflage: q.schieflage_kwh, fehler_je_ertrag: q.fehler_je_ertrag_prozent,
      treffer: q.treffer_prozent },
    texte: { tagesfehler: kwh(q.tagesfehler_kwh), schieflage: mitVorzeichen(q.schieflage_kwh),
      fehler_je_ertrag: prozent(q.fehler_je_ertrag_prozent), treffer: treffer(q) },
  }
}

/** Die Kennzahlen eines Blocks in der gewählten Ansicht. */
function Kennzahlen({ zeilen, kopf, ansicht }: { zeilen: ZeilenAnsicht[]; kopf: string; ansicht: KennzahlenAnsicht }) {
  return ansicht === 'chart'
    ? <KennzahlenBalken zeilen={zeilen.map(alsBalken)} kopf={kopf} />
    : <KennzahlenTabelle zeilen={zeilen} kopf={kopf} />
}

/** Die Kennzahlen-Tabelle (eine Bauform für beide Blöcke) — Tabelle ab `sm`, Karten darunter. */
function KennzahlenTabelle({ zeilen, kopf }: { zeilen: ZeilenAnsicht[]; kopf: string }) {
  return (
    <>
      <MobilKarten>
        {zeilen.map((z) => (
          <MobilKarte
            key={z.zeile.quelle}
            titel={<span className={z.klasse}>{z.name}</span>}
            unterzeile={z.zusatz}
            zeilen={[
              { label: SPALTE_TAGESFEHLER, wert: kwh(z.zeile.tagesfehler_kwh) },
              { label: SPALTE_SCHIEFLAGE, wert: mitVorzeichen(z.zeile.schieflage_kwh) },
              { label: SPALTE_FEHLER_JE_ERTRAG, wert: prozent(z.zeile.fehler_je_ertrag_prozent) },
              { label: SPALTE_TREFFER, wert: treffer(z.zeile) },
            ]}
          />
        ))}
      </MobilKarten>
      <TabelleAbSm>
        <Table>
          <KennzahlenColgroup plan="name" />
          <TableHead>
            <tr className="border-b border-gray-200 dark:border-gray-700">
              <th className={`${KOPF} text-left`}>{kopf}</th>
              <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_TAGESFEHLER}><span>{SPALTE_TAGESFEHLER}</span></SimpleTooltip></th>
              <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_SCHIEFLAGE}><span>{SPALTE_SCHIEFLAGE}</span></SimpleTooltip></th>
              <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_FEHLER_JE_ERTRAG}><span>{SPALTE_FEHLER_JE_ERTRAG}</span></SimpleTooltip></th>
              <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_TREFFER}><span>{SPALTE_TREFFER}</span></SimpleTooltip></th>
            </tr>
          </TableHead>
          <TableBody>
            {zeilen.map((z) => (
              <tr key={z.zeile.quelle} className="border-b border-gray-100 dark:border-gray-800">
                <td className={`${ZELLE_NAME} ${z.klasse}`}>
                  {z.tipp ? <SimpleTooltip text={z.tipp}><span>{z.name}</span></SimpleTooltip> : z.name}
                  {z.zusatz && <span className="ml-2 text-xs text-gray-500 dark:text-gray-400">{z.zusatz}</span>}
                </td>
                <td className={`${ZELLE} text-right tabular-nums`}>{kwh(z.zeile.tagesfehler_kwh)}</td>
                <td className={`${ZELLE} text-right tabular-nums`}>{mitVorzeichen(z.zeile.schieflage_kwh)}</td>
                <td className={`${ZELLE} text-right tabular-nums`}>{prozent(z.zeile.fehler_je_ertrag_prozent)}</td>
                <td className={`${ZELLE} text-right tabular-nums`}>{treffer(z.zeile)}</td>
              </tr>
            ))}
          </TableBody>
        </Table>
      </TabelleAbSm>
    </>
  )
}

/** O-5 · Prognosegüte im Mindestfall: eedc gegen «wie gestern», den Wetterdienst ohne Korrektur und das Monatsmittel —
 *  für jede Anlage, auch ohne fremde Quelle. */
export function GueteMindestfall({ antwort, ansicht = 'tabelle' }: { antwort: GueteAntwort; ansicht?: KennzahlenAnsicht }) {
  const g = antwort.guete
  const zeilen = MINDESTFALL_ZEILEN
    .map((q) => g.zeilen.find((z) => z.quelle === q))
    .filter((z): z is GueteZeile => !!z)
    .map((z) => ({
      zeile: z, name: mindestfallName(z.quelle), tipp: ZEILE_TIPP[z.quelle],
      klasse: z.art === 'quelle' ? quellenKlasse(z.quelle) : 'text-gray-700 dark:text-gray-300',
    }))
  return (
    <Card>
      <div className="space-y-3">
        <p className="text-sm text-gray-600 dark:text-gray-300">{MINDESTFALL_EINLEITUNG}</p>
        {g.zeilen.length === 0 ? (
          <p className="text-sm text-gray-500 dark:text-gray-400">{LEER_SATZ}</p>
        ) : (
          <>
            <Kopfzeile antwort={antwort} g={g} />
            <Kennzahlen zeilen={zeilen} kopf="Zeile" ansicht={ansicht} />
          </>
        )}
        {g.monatsmittel_fehlt && <p className="text-xs text-gray-500 dark:text-gray-400">{MONATSMITTEL_FEHLT_SATZ}</p>}
      </div>
    </Card>
  )
}

/** O-6 · Quellen-Vergleich: jede gezählte Quelle mit denselben Kennzahlen über die gemeinsamen Tage dieser Tabelle (eigene
 *  Tage, nicht die der Prognosegüte); die Quelle der Anlage markiert; an SFML im Stand «Vortag» der Satz aus K2-5; für SFML
 *  und NoxCast «seit …». */
export function GueteQuellenVergleich({ antwort, ansicht = 'tabelle' }: { antwort: GueteAntwort; ansicht?: KennzahlenAnsicht }) {
  const g = antwort.quellen_vergleich
  const zeilen = g.zeilen.filter((z) => z.art === 'quelle').map((z) => {
    const seit = antwort.mitschrift_seit[z.quelle]
    const teile = [
      z.quelle === antwort.quelle_der_anlage ? MARKE_QUELLE_DER_ANLAGE : null,
      seit ? seitSatz(formatDatum(seit)) : null,
    ].filter((t): t is string => !!t)
    return {
      zeile: z, name: quelleName(z.quelle), klasse: quellenKlasse(z.quelle),
      zusatz: teile.length > 0 ? teile.join(' · ') : undefined,
    }
  })
  const zeigtSfml = g.stand === 'vortag' && g.zeilen.some((z) => z.quelle === 'sfml')
  return (
    <Card>
      <div className="space-y-3">
        <p className="text-sm text-gray-600 dark:text-gray-300">{QUELLEN_VERGLEICH_EINLEITUNG}</p>
        {hatFremdeZeile(antwort) ? (
          <>
            <Kopfzeile antwort={antwort} g={g} />
            <Kennzahlen zeilen={zeilen} kopf="Quelle" ansicht={ansicht} />
          </>
        ) : (
          <p className="text-sm text-gray-500 dark:text-gray-400">{QUELLEN_VERGLEICH_LEER}</p>
        )}
        {zeigtSfml && <p className="text-xs text-gray-500 dark:text-gray-400">SFML: {SFML_VORTAG_SATZ}</p>}
      </div>
    </Card>
  )
}

/** Hat der Quellen-Vergleich eine Tabelle (eine fremde Quelle mit Zeile für diesen Zeitraum und Stand)? */
export function hatFremdeZeile(antwort: GueteAntwort): boolean {
  return fremdeZeilen(antwort).length > 0
}

/** Regel F-21: ein Satz je Grund für die Quellen, die an dieser Anlage nicht gezählt werden — keine leere Zeile, kein
 *  Knopf, kein Sprung. `ort`: was im Block fehlt («Zeile» im Quellen-Vergleich; im Block «Prognosegüte» `null` — dort
 *  steht eine fremde Quelle nie). */
export function GueteNichtGezaehlt({ antwort, ort = 'Zeile' }: { antwort: GueteAntwort; ort?: NichtGezaehltOrt }) {
  const jeGrund = new Map<string, string[]>()
  for (const q of antwort.quellen_nicht_gezaehlt) jeGrund.set(q.grund, [...(jeGrund.get(q.grund) ?? []), q.quelle])
  if (jeGrund.size === 0) return null
  return (
    <div className="space-y-1 text-xs text-gray-500 dark:text-gray-400">
      {[...jeGrund.entries()].map(([grund, quellen]) => <p key={grund}>{nichtGezaehltSatz(grund, quellen, ort)}</p>)}
    </div>
  )
}

/** Tages-Ist neben der Güte: jeder Tag des Zeitraums, jüngster zuerst — gemessener Ertrag, Prognose je Zeile der
 *  Prognosegüte, ob er zu deren gemeinsamen Tagen gehört (sonst der Grund). */
export function GueteTageTabelle({ antwort }: { antwort: GueteAntwort }) {
  const spalten = antwort.guete.zeilen.map((z) => z.quelle)
  const tage = [...antwort.tage_liste].reverse()
  const ist = (v: number | null) => (v === null ? LEER : fmtZahl(v, 1))
  const wert = (v: number | undefined) => (v === undefined ? LEER : fmtZahl(v, 1))
  return (
    <Card>
      <div className="space-y-3">
        <p className="text-xs text-gray-500 dark:text-gray-400">{TAGE_EINLEITUNG}</p>
        <MobilKarten>
          {tage.map((t) => (
            <MobilKarte
              key={t.datum}
              titel={formatDatum(t.datum)}
              kopfWert={<span className={`tabular-nums ${quellenKlasse('ist')}`}>{t.ist_kwh === null ? LEER : `${ist(t.ist_kwh)} kWh`}</span>}
              unterzeile={t.grund === null ? undefined : grundText(t.grund)}
              zeilen={spalten.map((q) => ({ label: quelleName(q), klasse: quellenKlasse(q), wert: wert(t.werte[q]) }))}
            />
          ))}
        </MobilKarten>
        <TabelleAbSm>
          <Table>
            <TableHead>
              <tr className="border-b border-gray-200 dark:border-gray-700">
                <th className={`${KOPF} text-left`}>Tag</th>
                <th className={`${KOPF} text-right`}>{SPALTE_IST} (kWh)</th>
                {spalten.map((q) => <th key={q} className={`${KOPF} text-right`}>{quelleName(q)} (kWh)</th>)}
                <th className={`${KOPF} text-left`}>{SPALTE_ZAEHLT}</th>
              </tr>
            </TableHead>
            <TableBody>
              {tage.map((t) => (
                <tr key={t.datum} className="border-b border-gray-100 dark:border-gray-800">
                  <td className={ZELLE}>{formatDatum(t.datum)}</td>
                  <td className={`${ZELLE} text-right tabular-nums font-semibold ${quellenKlasse('ist')}`}>{ist(t.ist_kwh)}</td>
                  {spalten.map((q) => <td key={q} className={`${ZELLE} text-right tabular-nums`}>{wert(t.werte[q])}</td>)}
                  <td className={`${ZELLE} text-gray-500 dark:text-gray-400`}>{grundText(t.grund)}</td>
                </tr>
              ))}
            </TableBody>
          </Table>
        </TabelleAbSm>
      </div>
    </Card>
  )
}

/** K3-4 · Was die gelernte Korrektur bringt, je Monat — darunter, mit eigener Grundmenge, der Stand des Wächters. */
export function KorrekturNutzen({ antwort }: { antwort: GueteAntwort }) {
  const monate = antwort.korrektur_nutzen_je_monat
  const w = antwort.korrektur_status
  return (
    <Card>
      <div className="space-y-3">
        <p className="text-sm text-gray-600 dark:text-gray-300">{NUTZEN_EINLEITUNG}</p>
        {monate.length > 0 && (
          <>
            <MobilKarten>
              {monate.map((m) => (
                <MobilKarte
                  key={m.monat}
                  titel={monatText(m.monat)}
                  zeilen={[
                    { label: SPALTE_NUTZEN, wert: mitVorzeichen(m.nutzen_kwh_je_tag) },
                    { label: SPALTE_NUTZEN_TAGE, wert: String(m.tage) },
                  ]}
                />
              ))}
            </MobilKarten>
            <TabelleAbSm>
              <Table>
                <TableHead>
                  <tr className="border-b border-gray-200 dark:border-gray-700">
                    <th className={`${KOPF} text-left`}>{SPALTE_MONAT}</th>
                    <th className={`${KOPF} text-right`}>{SPALTE_NUTZEN}</th>
                    <th className={`${KOPF} text-right`}>{SPALTE_NUTZEN_TAGE}</th>
                  </tr>
                </TableHead>
                <TableBody>
                  {monate.map((m) => (
                    <tr key={m.monat} className="border-b border-gray-100 dark:border-gray-800">
                      <td className={ZELLE}>{monatText(m.monat)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{mitVorzeichen(m.nutzen_kwh_je_tag)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{m.tage}</td>
                    </tr>
                  ))}
                </TableBody>
              </Table>
            </TabelleAbSm>
          </>
        )}
        <p className="text-xs text-gray-500 dark:text-gray-400">{NUTZEN_GRUNDMENGE}</p>
        {w?.ausgesetzt && (
          <p className="text-xs text-amber-700 dark:text-amber-400">{korrekturAusgesetztSatz(w.fenster_tage, w.tage)}</p>
        )}
      </div>
    </Card>
  )
}

/** Die Formatierer der Kennzahlen für die Bausteine der Stufe C4, Sitzung 5 (Güte nach Wetterlage und Monat) — dieselbe
 *  Form wie in den Tabellen oben, eine Stelle. */
export const GUETE_FORMAT = { kwh, mitVorzeichen, prozent, treffer, quellenKlasse, KOPF, LEER, ZELLE_NAME } as const
