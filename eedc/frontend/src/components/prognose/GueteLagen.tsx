/**
 * Güte nach Wetterlage bzw. nach Monat — Baustein der Seite *Auswertungen → Prognose* («App: Prognose-Seiten», Stufe C4,
 * Regelblatt O-8).
 *
 * Eine Tabelle: je Gruppe (Wetterlage klar · diffus · wechselhaft · ohne Wetterdaten, bzw. Monat) die Zeilen der Güte mit
 * denselben vier Kennzahlen wie im Block «Prognosegüte». **Jede Zahl ist ein Feld der Route** «guete/lagen» — die Kennzahlen
 * je Gruppe über die gemeinsamen Tage dieser Gruppe, die Tage je Gruppe; der Client rechnet nichts. Die Reihenfolge der
 * Gruppen und der Zeilen ist die der Antwort (keine Reihenfolge nach Rang). Ein Baustein für beide Einteilungen (`art`)
 * und beide Tabellen (`tabelle`: die Zeilen der Prognosegüte über deren gemeinsame Tage, oder die Quellen über die Tage
 * des Quellen-Vergleichs), je eine `<Parkbar>` in der Sicht.
 */
import { Card, Table, TableHead, TableBody, MobilKarte, MobilKarten, TabelleAbSm } from '../ui'
import { ZELLE } from '../ui/tabelleMasse'
import { SimpleTooltip } from '../ui/FormelTooltip'
import type { GueteZeile } from '../../api/prognoseGuete'
import type { GueteGruppe, LagenAntwort } from '../../api/prognoseKalender'
import { GUETE_FORMAT, KennzahlenColgroup } from './GueteTeile'
import {
  SPALTE_TAGESFEHLER, SPALTE_SCHIEFLAGE, SPALTE_FEHLER_JE_ERTRAG, SPALTE_TREFFER,
  TIPP_TAGESFEHLER, TIPP_SCHIEFLAGE, TIPP_FEHLER_JE_ERTRAG, TIPP_TREFFER, LEER_SATZ, mindestfallName, monatText, quelleName,
} from './gueteTexte'
import {
  LAGE_REGEL_SATZ, LAGE_TIPP, SPALTE_MONAT_GRUPPE, SPALTE_WETTERLAGE, SPALTE_ZEILE, gruppeKopf, lageName,
} from './kalenderLagenTexte'

const { kwh, mitVorzeichen, prozent, treffer, quellenKlasse, KOPF, ZELLE_NAME } = GUETE_FORMAT

const zeilenKlasse = (z: GueteZeile) => (z.art === 'quelle' ? quellenKlasse(z.quelle) : 'text-gray-700 dark:text-gray-300')

function gruppenName(art: 'lagen' | 'monate', gruppe: string): string {
  return art === 'lagen' ? lageName(gruppe) : monatText(gruppe)
}

function GruppenKopf({ art, g }: { art: 'lagen' | 'monate'; g: GueteGruppe }) {
  const text = gruppeKopf(gruppenName(art, g.gruppe), g.tage)
  const tipp = art === 'lagen' ? LAGE_TIPP[g.gruppe] : undefined
  return tipp ? <SimpleTooltip text={tipp}><span className="cursor-help">{text}</span></SimpleTooltip> : <span>{text}</span>
}

export function GueteLagen({ antwort, art, tabelle = 'prognoseguete' }: {
  antwort: LagenAntwort; art: 'lagen' | 'monate'; tabelle?: 'prognoseguete' | 'quellen_vergleich'
}) {
  const quellen = tabelle === 'quellen_vergleich'
  const teil = quellen ? antwort.quellen_vergleich : antwort
  const gruppen = (art === 'lagen' ? teil?.lagen : teil?.monate) ?? []
  const zeileName = quellen ? quelleName : mindestfallName
  const spalteGruppe = art === 'lagen' ? SPALTE_WETTERLAGE : SPALTE_MONAT_GRUPPE
  const id = `${quellen ? 'quellen' : 'guete'}-${art}`
  return (
    <Card>
      <div className="space-y-3" data-testid={id}>
        {art === 'lagen' && <p className="text-xs text-gray-500 dark:text-gray-400">{LAGE_REGEL_SATZ}</p>}
        {gruppen.length === 0 ? (
          <p className="text-sm text-gray-500 dark:text-gray-400">{LEER_SATZ}</p>
        ) : (
          <>
            {/* Telefon: je Gruppe eine Überschrift, darunter je Zeile eine Karte wie im Block «Prognosegüte». */}
            <MobilKarten>
              {gruppen.map((g) => (
                <div key={g.gruppe} className="space-y-2" data-testid={`${id}-karten-${g.gruppe}`}>
                  <p className="pt-1 text-sm font-medium text-gray-700 dark:text-gray-300"><GruppenKopf art={art} g={g} /></p>
                  {g.zeilen.map((z) => (
                    <MobilKarte
                      key={z.quelle}
                      titel={<span className={zeilenKlasse(z)}>{zeileName(z.quelle)}</span>}
                      zeilen={[
                        { label: SPALTE_TAGESFEHLER, wert: kwh(z.tagesfehler_kwh) },
                        { label: SPALTE_SCHIEFLAGE, wert: mitVorzeichen(z.schieflage_kwh) },
                        { label: SPALTE_FEHLER_JE_ERTRAG, wert: prozent(z.fehler_je_ertrag_prozent) },
                        { label: SPALTE_TREFFER, wert: treffer(z) },
                      ]}
                    />
                  ))}
                </div>
              ))}
            </MobilKarten>
            <TabelleAbSm>
              {/* Ein Spaltenplan für alle vier Tabellen des Blocks und die zwei darüber (`KENNZAHLEN_SPALTEN`): die Spalten
                  stehen in einer Flucht, ein langer Zeilenname bricht in seiner Spalte um. */}
              <Table>
                <KennzahlenColgroup plan="gruppe" />
                <TableHead>
                  <tr className="border-b border-gray-200 dark:border-gray-700">
                    <th className={`${KOPF} text-left`}>{spalteGruppe}</th>
                    <th className={`${KOPF} text-left`}>{SPALTE_ZEILE}</th>
                    <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_TAGESFEHLER}><span>{SPALTE_TAGESFEHLER}</span></SimpleTooltip></th>
                    <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_SCHIEFLAGE}><span>{SPALTE_SCHIEFLAGE}</span></SimpleTooltip></th>
                    <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_FEHLER_JE_ERTRAG}><span>{SPALTE_FEHLER_JE_ERTRAG}</span></SimpleTooltip></th>
                    <th className={`${KOPF} text-right`}><SimpleTooltip text={TIPP_TREFFER}><span>{SPALTE_TREFFER}</span></SimpleTooltip></th>
                  </tr>
                </TableHead>
                <TableBody>
                  {gruppen.flatMap((g) => g.zeilen.map((z, i) => (
                    <tr
                      key={`${g.gruppe}:${z.quelle}`}
                      className={`border-b border-gray-100 dark:border-gray-800 ${i === 0 ? 'border-t-2 border-t-gray-200 dark:border-t-gray-700' : ''}`}
                    >
                      <td className={`${ZELLE_NAME} text-gray-700 dark:text-gray-300`}>{i === 0 ? <GruppenKopf art={art} g={g} /> : null}</td>
                      <td className={`${ZELLE_NAME} ${zeilenKlasse(z)}`}>{zeileName(z.quelle)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{kwh(z.tagesfehler_kwh)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{mitVorzeichen(z.schieflage_kwh)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{prozent(z.fehler_je_ertrag_prozent)}</td>
                      <td className={`${ZELLE} text-right tabular-nums`}>{treffer(z)}</td>
                    </tr>
                  )))}
                </TableBody>
              </Table>
            </TabelleAbSm>
          </>
        )}
      </div>
    </Card>
  )
}
