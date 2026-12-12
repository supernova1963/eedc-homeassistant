/**
 * Die stündlichen Stände eines Tages als Tabelle — Baustein der Seite *Auswertungen → Prognose* («App: Prognose-Seiten»,
 * Stufe C4, Regelblatt O-8).
 *
 * Je Stunde der Mitschrift (vom Vortag und vom Tag selbst) und je gezählter Quelle der Stand «ganzer Tag», darunter das
 * gemessene Ist als Ziel. **Jede Zahl ist ein Feld der Route** «staende»; der Client rechnet nichts (keine Abweichung je
 * Zelle). Das Ist ohne PV-Messwert bzw. an einem laufenden Tag steht als «—» mit Grund, nie als 0,0; ein Tag ohne
 * Tagesvergleich zeigt sein Ist mit dem Satz, dass er in keiner Güte zählt. Regel F-21: eine nicht gezählte Quelle hat
 * keine Spalte, sie steht mit einem Satz je Grund darunter. Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in
 * eine `<Parkbar>`.
 *
 * Seit der fünften Stufe «Abnahme» (Go Gernot 12.12.2026) trägt der Block zwei Ansichten, umgeschaltet im Kopf des Blocks
 * und im Fokus («Weg 2», `Block.umschalter`): `ansicht="chart"` zeigt die Stände als Liniendiagramm
 * (`PrognoseStaendeDiagramm`, Standard), `ansicht="tabelle"` diese Tabelle (am Telefon Karten), unverändert. Einleitung,
 * Ist-Zeile, der Satz ohne Tagesvergleich, die nicht gezählten Quellen und der Leer-Zustand stehen in beiden Ansichten
 * gleich; ohne Stände gibt es kein leeres Achsenkreuz.
 */
import { Card, Table, TableHead, TableBody, MobilKarte, MobilKarten, TabelleAbSm } from '../ui'
import { ZELLE } from '../ui/tabelleMasse'
import { fmtZahl } from '../../lib'
import type { StaendeAntwort } from '../../api/prognoseKalender'
import { GUETE_FORMAT } from './GueteTeile'
import { PrognoseStaendeDiagramm } from './PrognoseStaendeDiagramm'
import { quelleName } from './gueteTexte'
import {
  IST_GRUND_TEXT, OHNE_TAGESVERGLEICH_SATZ, SPALTE_STAND, STAENDE_EINLEITUNG, STAENDE_LEER, ZEILE_IST,
  staendeNichtGezaehltSatz, standText,
} from './kalenderLagenTexte'

const { quellenKlasse, KOPF, LEER } = GUETE_FORMAT

const wert = (v: number | undefined) => (v === undefined ? LEER : fmtZahl(v, 1))
const wertKwh = (v: number | undefined) => (v === undefined ? LEER : `${fmtZahl(v, 1)} kWh`)

function IstZeile({ antwort }: { antwort: StaendeAntwort }) {
  const grund = antwort.ist_grund ? IST_GRUND_TEXT[antwort.ist_grund] ?? antwort.ist_grund : null
  return (
    <p className="text-sm text-gray-700 dark:text-gray-200" data-testid="staende-ist">
      {ZEILE_IST}:{' '}
      <span className={`font-semibold tabular-nums ${quellenKlasse('ist')}`}>
        {antwort.ist_kwh !== null ? `${fmtZahl(antwort.ist_kwh, 1)} kWh` : LEER}
      </span>
      {grund && <span className="text-gray-500 dark:text-gray-400"> ({grund})</span>}
    </p>
  )
}

function NichtGezaehlt({ antwort }: { antwort: StaendeAntwort }) {
  const jeGrund = new Map<string, string[]>()
  for (const q of antwort.quellen_nicht_gezaehlt) jeGrund.set(q.grund, [...(jeGrund.get(q.grund) ?? []), q.quelle])
  if (jeGrund.size === 0) return null
  return (
    <div className="space-y-1 text-xs text-gray-500 dark:text-gray-400">
      {[...jeGrund.entries()].map(([grund, quellen]) => <p key={grund}>{staendeNichtGezaehltSatz(grund, quellen)}</p>)}
    </div>
  )
}

export function PrognoseStaendeTabelle({ antwort, ansicht = 'tabelle' }: {
  antwort: StaendeAntwort
  /** Ansicht des Blocks (Umschalter «Diagramm | Tabelle»); ohne Angabe die Tabelle. */
  ansicht?: 'chart' | 'tabelle'
}) {
  const quellen = antwort.quellen
  const zeilen = antwort.zeilen
  return (
    <Card>
      <div className="space-y-3" data-testid="staende-tabelle">
        <p className="text-sm text-gray-600 dark:text-gray-300">{STAENDE_EINLEITUNG}</p>
        {zeilen.length === 0 ? (
          <p className="text-sm text-gray-500 dark:text-gray-400">{STAENDE_LEER}</p>
        ) : ansicht === 'chart' ? (
          <PrognoseStaendeDiagramm antwort={antwort} />
        ) : (
          <>
            <MobilKarten>
              {zeilen.map((z) => (
                <MobilKarte
                  key={`${z.stand_tag}:${z.stunde}`}
                  titel={standText(z.stand_tag, z.stunde, antwort.tag)}
                  zeilen={quellen.map((q) => ({ label: quelleName(q), klasse: quellenKlasse(q), wert: wertKwh(z.werte[q]) }))}
                />
              ))}
            </MobilKarten>
            <TabelleAbSm>
              <Table>
                <TableHead>
                  <tr className="border-b border-gray-200 dark:border-gray-700">
                    <th className={`${KOPF} text-left`}>{SPALTE_STAND}</th>
                    {quellen.map((q) => (
                      <th key={q} className={`${KOPF} text-right ${quellenKlasse(q)}`}>{quelleName(q)} (kWh)</th>
                    ))}
                  </tr>
                </TableHead>
                <TableBody>
                  {zeilen.map((z) => (
                    <tr key={`${z.stand_tag}:${z.stunde}`} className="border-b border-gray-100 dark:border-gray-800">
                      <td className={ZELLE}>{standText(z.stand_tag, z.stunde, antwort.tag)}</td>
                      {quellen.map((q) => <td key={q} className={`${ZELLE} text-right tabular-nums`}>{wert(z.werte[q])}</td>)}
                    </tr>
                  ))}
                </TableBody>
              </Table>
            </TabelleAbSm>
          </>
        )}
        <IstZeile antwort={antwort} />
        {!antwort.tagesvergleich && (
          <p className="text-xs text-gray-500 dark:text-gray-400" data-testid="staende-ohne-tagesvergleich">{OHNE_TAGESVERGLEICH_SATZ}</p>
        )}
        <NichtGezaehlt antwort={antwort} />
      </div>
    </Card>
  )
}
