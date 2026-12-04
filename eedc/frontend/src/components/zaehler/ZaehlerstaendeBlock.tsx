/**
 * ZaehlerstaendeBlock — Zählerstände in *Cockpit Tag / Monat / Jahr* (#377).
 *
 * **Eine Komponente für drei Sichten**, weil die Aussage in allen dreien
 * dieselbe ist: Stand am Anfang des Zeitraums, Stand am Ende, die Differenz
 * dazwischen — und darunter der Verlauf. Nur das Fenster wechselt.
 *
 * ⚠ **Ein Zählerstand ist eine Bestandsgröße** und wird deshalb *je Gerät*
 * gezeigt, nie summiert: Zwei Gaszähler mit 12.345 und 8.900 ergeben nicht
 * 21.245. Summierbar wäre allein die Differenz — und die steht ohnehin schon
 * in jeder Zeile.
 *
 * ⚠ **Unvollständige Fenster sagen es** (ADR-002/P4): Beginnt die Aufzeichnung
 * erst im Zeitraum, steht das an der Zahl, statt sie kommentarlos zu klein
 * hinzustellen.
 */
import { useApiData } from '../../hooks/useApiData'
import { fmtZahl } from '../../lib'
import { Table, TableBody, TableHead } from '../ui'
import { Parkbar, usePark } from '../park'
import { KOPF_ZELLE, ZELLE } from '../ui/tabelleMasse'
import { ZAEHLER_ART_LABELS } from '../../lib/constants'
import {
  zaehlerstaendeApi,
  type ZaehlerStand,
  type ZaehlerZeitraum,
} from '../../api/zaehlerstaende'
import ZaehlerVerlaufChart from './ZaehlerVerlaufChart'

const ZEITRAUM_WORT: Record<ZaehlerZeitraum, string> = {
  tag: 'an diesem Tag',
  monat: 'in diesem Monat',
  jahr: 'in diesem Jahr',
  gesamt: 'seit Aufzeichnungsbeginn',
}

/** Das Fenster, für das Zählerstände geholt wurden — Zeitraum plus sein Schlüssel. */
export interface ZaehlerFenster {
  zeitraum: ZaehlerZeitraum
  datum?: string
  jahr?: number
  monat?: number
}

/**
 * Die Antwort des Hooks **mit** ihrem Fenster.
 *
 * ⭐ Das Fenster gehört zur Nutzlast, nicht zum Aufrufer (Style-Guide A3a): Der
 * Hook hält seine Vordaten beim Fensterwechsel — ohne diese Marke stünden die
 * Zählerstände des alten Zeitraums unter den Zahlen des neuen, und keine der
 * drei Sichten könnte es merken.
 */
export interface ZaehlerAntwort {
  staende: ZaehlerStand[]
  fenster: ZaehlerFenster
}

export function useZaehlerstaende(
  anlageId: number | undefined,
  zeitraum: ZaehlerZeitraum,
  opts: { datum?: string; jahr?: number; monat?: number; enabled?: boolean } = {}
): ZaehlerAntwort | null {
  const { datum, jahr, monat, enabled = true } = opts
  // Über `useApiData` (Ladezeiten Stufe 2, Lab rc58): so lädt «Aktualisieren» auch diesen Block neu. Die Vordaten bleiben
  // beim Fensterwechsel stehen, bis die neue Antwort da ist (die Paarung über `fenster` trennt sie); nur die jüngste
  // Anfrage schreibt.
  const { data } = useApiData<ZaehlerAntwort>(
    () => {
      const fenster: ZaehlerFenster = { zeitraum, datum, jahr, monat }
      return zaehlerstaendeApi
        .get(anlageId!, { zeitraum, datum, jahr, monat })
        .then((r) => ({ staende: r, fenster }))
        // Still: wer keinen Zähler pflegt, soll keine Fehlermeldung über eine
        // Funktion sehen, die er nicht benutzt.
        .catch(() => ({ staende: [], fenster }))
    },
    [anlageId, zeitraum, datum, jahr, monat],
    // `enabled`: Cockpit → Tag fragt erst, wenn der Tag feststeht (N-834).
    { enabled: !!anlageId && enabled },
  )
  return data
}

/**
 * **Paarung** — die Stände, wenn sie zu genau diesem Fenster gehören, sonst `null`.
 *
 * `null` ist für die drei Sichten dasselbe wie „noch nichts geladen": Sie gaten
 * ohnehin auf `length > 0`, der Block entfällt dann. Das ist die bestehende
 * Bauform des Blocks — kein neuer Ladezustand, keine zweite Komponente.
 */
export function zaehlerstaendeFuer(
  antwort: ZaehlerAntwort | null,
  fenster: ZaehlerFenster,
): ZaehlerStand[] | null {
  if (!antwort) return null
  const f = antwort.fenster
  const passt = f.zeitraum === fenster.zeitraum
    && f.datum === fenster.datum && f.jahr === fenster.jahr && f.monat === fenster.monat
  return passt ? antwort.staende : null
}

/**
 * Die Park-IDs, die dieser Block bei DIESEN Daten wirklich rendert (2026-09-06).
 *
 * ⛔ Bis dahin gatete Cockpit Tag/Monat/Jahr mit einer FESTEN Zwei-Element-Liste
 * (`ZAEHLER_PARK_IDS`, hier ersatzlos entfallen).
 * Der Verlauf entsteht aber erst ab dem **zweiten** Messpunkt (`verlauf.length > 1`).
 * Wer einen frisch gepflegten Zähler hat, sah nur die Tabelle — parkte er sie, blieb
 * `alleGeparkt` bei `false` (die nie gerenderte Verlauf-ID war nicht geparkt), und der
 * Block „Zählerstände" stand **leer mit Titel und Summary** im Bild.
 *
 * Dieselbe Klasse wie `ueb-schwaechen` bei „3 Stärken · 0 Potenzial" (Gernot 2026-07-09) —
 * gefunden von `check:park-idliste` (Regel L2), nicht vom Laufzeit-Leertest: dessen
 * Demo-Datensatz trägt einen Verlauf, also konnte er den Fall nie sehen.
 */
export function zaehlerParkIds(staende: ZaehlerStand[]): string[] {
  if (staende.length === 0) return []
  return [
    'el:zaehlerstaende',
    ...(staende.some((z) => z.verlauf.length > 1) ? ['el:zaehlerstaende-verlauf'] : []),
  ]
}

export default function ZaehlerstaendeBlock({
  staende,
  zeitraum,
}: {
  staende: ZaehlerStand[]
  zeitraum: ZaehlerZeitraum
}) {
  const park = usePark()
  if (staende.length === 0) return null

  const hatVerlauf = staende.some((z) => z.verlauf.length > 1)
  const tabelleGeparkt = park.istGeparkt('el:zaehlerstaende')
  const verlaufGeparkt = park.istGeparkt('el:zaehlerstaende-verlauf')

  return (
    <div className="space-y-4">
      {/* Tabellen-SoT (Regel T) statt einer selbstgebauten Tabelle — der
          Wächter `check:tabellen` hat den ersten Entwurf zu Recht abgelehnt.
          (Er hat danach auch dieses Kommentar-Literal getroffen: er liest
          Zeilen, nicht Syntax. Deshalb steht das Element hier ausgeschrieben
          nirgends.) */}
      {!tabelleGeparkt && (
      <Parkbar id="el:zaehlerstaende" titel="Zählerstände">
      <Table zeilen={Math.min(staende.length, 12)}>
        <TableHead>
          <tr className="border-b border-gray-200 dark:border-gray-700">
            <th className={`${KOPF_ZELLE} text-left`}>Zähler</th>
            <th className={`${KOPF_ZELLE} text-right`}>Stand Anfang</th>
            <th className={`${KOPF_ZELLE} text-right`}>Stand Ende</th>
            <th className={`${KOPF_ZELLE} text-right`}>Verbrauch {ZEITRAUM_WORT[zeitraum]}</th>
          </tr>
        </TableHead>
        <TableBody>
          {staende.map((z) => (
            <tr key={z.investition_id} className="border-b border-gray-100 dark:border-gray-800">
              <td className={ZELLE}>
                <div className="font-medium text-gray-800 dark:text-gray-100">{z.name}</div>
                <div className="text-xs text-gray-500 dark:text-gray-400">
                  {ZAEHLER_ART_LABELS[z.art] ?? z.art}
                </div>
              </td>
              <td className={`${ZELLE} text-right tabular-nums text-gray-700 dark:text-gray-200`}>
                {z.stand_anfang != null ? (
                  <>
                    {fmtZahl(z.stand_anfang, 1)}{' '}
                    <span className="text-xs text-gray-500 dark:text-gray-400">{z.einheit}</span>
                  </>
                ) : (
                  /* Display-Token: kein Wert, keine 0 (Kanon `'—'`). */
                  <span className="text-gray-400 dark:text-gray-500">—</span>
                )}
              </td>
              <td className={`${ZELLE} text-right tabular-nums text-gray-700 dark:text-gray-200`}>
                {z.stand_ende != null ? (
                  <>
                    {fmtZahl(z.stand_ende, 1)}{' '}
                    <span className="text-xs text-gray-500 dark:text-gray-400">{z.einheit}</span>
                  </>
                ) : (
                  <span className="text-gray-400 dark:text-gray-500">—</span>
                )}
              </td>
              <td className={`${ZELLE} text-right tabular-nums font-semibold text-gray-800 dark:text-gray-100`}>
                {z.differenz != null ? (
                  <>
                    {fmtZahl(z.differenz, 1)}{' '}
                    <span className="text-xs font-normal text-gray-500 dark:text-gray-400">
                      {z.einheit}
                    </span>
                    {!z.anfang_vollstaendig && (
                      <div className="text-xs font-normal text-gray-500 dark:text-gray-400">
                        Aufzeichnung beginnt im Zeitraum — Teilwert
                      </div>
                    )}
                  </>
                ) : z.reihe_gebrochen ? (
                  /* Kein „—" ohne Grund: Der Stand ist gefallen, und das kann
                     eine Menge nicht. Wer hier nur einen Strich sieht, sucht
                     den Fehler bei sich. */
                  <span className="font-normal text-gray-500 dark:text-gray-400">
                    <span className="text-gray-400 dark:text-gray-500">—</span>
                    <div className="text-xs">
                      Der Stand ist gefallen — die Reihe hat einen Bruch
                    </div>
                  </span>
                ) : (
                  <span className="font-normal text-gray-400 dark:text-gray-500">—</span>
                )}
              </td>
            </tr>
          ))}
        </TableBody>
      </Table>
      </Parkbar>
      )}

      {hatVerlauf && !verlaufGeparkt && (
        <Parkbar id="el:zaehlerstaende-verlauf" titel="Zählerstände — Verlauf">
          <ZaehlerVerlaufChart staende={staende} zeitraum={zeitraum} />
        </Parkbar>
      )}

      <p className="text-xs text-gray-500 dark:text-gray-400">
        Verbrauchszähler werden erfasst und angezeigt, aber nicht bewertet — sie gehen in
        Energiebilanz, Autarkie, Wirtschaftlichkeit und CO₂-Bilanz bewusst nicht ein.
      </p>
    </div>
  )
}
