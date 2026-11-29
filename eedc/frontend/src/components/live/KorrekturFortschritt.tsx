/**
 * KorrekturFortschritt — Fortschritt eines Korrektur-Laufs (Sensorwechsel mit Grund, Bauplan §10 Nr. 40, §11 Nr. 46/50;
 * Sitzung 3b und Korrekturrunde 3b-K).
 *
 * Liest `GET /datenquellen/{anlage}/korrektur-lauf/{lauf}` alle paar Sekunden, solange der Lauf `laeuft`; zeigt nur die
 * Backend-Zahlen (Tage gesamt, erledigt, Tage mit Fehler) — der Client rechnet nichts. Steht an der Datenquellen-Fläche
 * (nach «Übernehmen» im Dialog und für jeden laufenden Lauf beim Laden). Ein Abruf-Fehler hält das Nachfragen nicht an: es fragt mit wachsendem Abstand weiter,
 * höchstens `FORTSCHRITT_VERSUCHE` Mal hintereinander; ein unbekannter Lauf (404) beendet es sofort.
 *
 * U2 Lauf b (a2 E-2): der Lauf eines Wechsels «bleiben» (`art: 'ansetzen'`, nur noch aus 4.3.2) ist keine Korrektur — er liest
 * die Werte nach dem Sensorwechsel neu und bildet die Tage neu; seine Sätze sagen das. Weg B: der Lauf von «Daten vor der
 * Änderung löschen» (`art: 'loeschen'`) ebenso. «Ein Sensor je Feld», Abschnitt 3: der Einzug (`art: 'einzug'` — «Bisherige
 * Werte bleiben» auf einen Sensor aus Home Assistant und das Update) übernimmt die Werte des zugeordneten Sensors; wartet er auf
 * Home Assistant, sagt es `SATZ_FUELLEN_OFFEN` (die frühere Liste `WartendeWechsel` ist entfallen). Abschnitt 2r (H53): die Sätze
 * `saetze` (Ergebnis zu den gemeinsamen Tageswerten eines Geräts) zeigt es, wie das Backend sie schickt.
 */
import { useEffect, useState } from 'react'
import { Alert } from '../ui'
import { ApiError } from '../../api/client'
import { datenquellenApi, type KorrekturLaufStand } from '../../api/datenquellen'
import { fmtZahl } from '../../lib/einheiten'
import { plural } from '../../lib/plural'

export const FORTSCHRITT_INTERVALL_MS = 3000
/** Höchstens so viele Abruf-Fehler hintereinander, dann hört der Fortschritt auf zu fragen. */
export const FORTSCHRITT_VERSUCHE = 5
export const SATZ_FUELLEN_OFFEN =
  'Das Füllen aus Home Assistant steht noch aus — eedc versucht es jede Stunde und nach jedem Start von selbst wieder, ' +
  'bis es gelingt.'

export const ANSETZEN_LAEUFT = 'eedc liest die Werte nach dem Sensorwechsel aus Home Assistant neu …'
export const ANSETZEN_FERTIG = 'Werte nach dem Sensorwechsel neu gelesen.'
/** Lab-K W1: «1 Tag» / «2 Tage» — die Anzahl mit Ein- oder Mehrzahl (`lib/plural.ts`). */
export const tageText = (n: number) => `${fmtZahl(n)} ${plural(n, 'Tag', 'Tage')}`
export const ANSETZEN_FERTIG_TAGE = (tage: string) => `Werte nach dem Sensorwechsel neu gelesen, ${tage} neu gebildet.`
/** «Ein Sensor je Feld»: der Einzug — eedc übernimmt die Werte des zugeordneten Sensors aus Home Assistant. */
export const EINZUG_LAEUFT = 'eedc übernimmt die Werte des zugeordneten Sensors aus Home Assistant …'
export const EINZUG_FERTIG = 'Werte des zugeordneten Sensors aus Home Assistant übernommen.'
export const EINZUG_FERTIG_TAGE = (tage: string) => `Werte des zugeordneten Sensors aus Home Assistant übernommen, ${tage} neu gebildet.`
/** Weg B: der Lauf von «Daten vor der Änderung löschen» (Nachfüllen, Tage neu bilden). */
export const LOESCHEN_LAEUFT = 'Daten vor der Änderung gelöscht — eedc liest, was die neue Quelle führt, und bildet die Tage neu …'
export const LOESCHEN_FERTIG = 'Daten vor der Änderung gelöscht.'
export const LOESCHEN_FERTIG_TAGE = (tage: string) => `Daten vor der Änderung gelöscht, ${tage} neu gebildet.`
/** Ein Lauf aus einem Stand vor Weg B (Art `korrektur`, nur noch zu Ende geführt). */
export const LAUF_LAEUFT = 'Tage werden im Hintergrund neu gebildet …'
export const LAUF_FERTIG = 'Tage neu gebildet.'

/** Der Satz zum Stand — nur Anzeige der Backend-Zahlen. */
export function fortschrittSatz(z: KorrekturLaufStand): string {
  const fehler = z.fehler.filter((f) => f.tag != null).length
  const mitFehler = fehler > 0
    ? ` ${tageText(fehler)} ${plural(fehler, 'konnte', 'konnten')} nicht neu gebildet werden.` : ''
  if (z.art === 'loeschen') {
    if (z.status === 'fertig') return (z.tage > 0 ? LOESCHEN_FERTIG_TAGE(tageText(z.tage)) : LOESCHEN_FERTIG) + mitFehler
    if (z.erledigt === 0) return LOESCHEN_LAEUFT
    return `Tage werden im Hintergrund neu gebildet: ${fmtZahl(z.erledigt)} von ${fmtZahl(z.tage)}.${mitFehler}`
  }
  if (z.art === 'einzug') {
    if (z.status === 'fertig') return (z.tage > 0 ? EINZUG_FERTIG_TAGE(tageText(z.tage)) : EINZUG_FERTIG) + mitFehler
    if (z.tage === 0) return EINZUG_LAEUFT
    return `Tage werden im Hintergrund neu gebildet: ${fmtZahl(z.erledigt)} von ${fmtZahl(z.tage)}.${mitFehler}`
  }
  if (z.art === 'ansetzen') {
    if (z.status === 'fertig') return (z.tage > 0 ? ANSETZEN_FERTIG_TAGE(tageText(z.tage)) : ANSETZEN_FERTIG) + mitFehler
    if (z.tage === 0) return ANSETZEN_LAEUFT
    return `Tage werden im Hintergrund neu gebildet: ${fmtZahl(z.erledigt)} von ${fmtZahl(z.tage)}.${mitFehler}`
  }
  // Ein Lauf ohne Art (`korrektur`) stammt aus einem Stand vor Weg B — die Korrektur gibt es nicht mehr (B3b: neutrale Sätze).
  if (z.status === 'fertig') return z.tage > 0 ? `${tageText(z.tage)} neu gebildet.${mitFehler}` : LAUF_FERTIG
  if (z.tage === 0) return LAUF_LAEUFT
  return `Tage werden im Hintergrund neu gebildet: ${fmtZahl(z.erledigt)} von ${fmtZahl(z.tage)}.${mitFehler}`
}

export default function KorrekturFortschritt({ anlageId, lauf, label }: { anlageId: number; lauf: string; label?: string }) {
  const [stand, setStand] = useState<KorrekturLaufStand | null>(null)

  useEffect(() => {
    let aus = false
    let fehlschlaege = 0
    let timer: ReturnType<typeof setTimeout> | undefined
    const holen = () => {
      datenquellenApi.korrekturLauf(anlageId, lauf)
        .then((z) => {
          if (aus) return
          fehlschlaege = 0
          setStand(z)
          if (z.status === 'laeuft') timer = setTimeout(holen, FORTSCHRITT_INTERVALL_MS)
        })
        .catch((e) => {
          if (aus || (e instanceof ApiError && e.status === 404)) return      // ein verschwundener Lauf zeigt nichts mehr
          fehlschlaege += 1
          if (fehlschlaege < FORTSCHRITT_VERSUCHE) timer = setTimeout(holen, FORTSCHRITT_INTERVALL_MS * fehlschlaege)
        })
    }
    holen()
    return () => { aus = true; if (timer) clearTimeout(timer) }
  }, [anlageId, lauf])

  if (!stand) return null
  return (
    <Alert type={stand.status === 'fertig' ? 'success' : 'info'} title={label}>
      <span data-korrektur-fortschritt={lauf}>{fortschrittSatz(stand)}</span>
      {stand.fuellen_offen && <span className="mt-1 block">{SATZ_FUELLEN_OFFEN}</span>}
      {(stand.saetze ?? []).map((satz) => <span key={satz} className="mt-1 block" data-korrektur-ergebnis>{satz}</span>)}
    </Alert>
  )
}
