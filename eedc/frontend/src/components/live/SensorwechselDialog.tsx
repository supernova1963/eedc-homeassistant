/**
 * SensorwechselDialog — die Abfrage beim Wechsel der Quelle eines Zählers mit eigenen Werten (Sensorwechsel mit Grund,
 * Bauplan B-2, Konzept S-1/S-8; Sitzung 3b). **Die eine Komponente** für alle Wege der Fläche: Feld (HA-Picker, Gateway,
 * Inbound, Keine) und «Preset anwenden» (eine Zeile je Feld).
 *
 * Ablauf: der Aufrufer hat die Änderung schon geprüft (`…/quelle/pruefen` bzw. `…/presets/apply/pruefen`) und öffnet den
 * Dialog nur, wenn eine Zeile `grund_erforderlich` trägt. **Beim Wechsel genau zwei Antworten** (Weg B, Entscheid Gernot
 * 21.11.2026): «Bisherige Werte bleiben» und «Daten vor der Änderung löschen» — was «löschen» tut, sagen die Sätze der
 * Prüf-Antwort (`loeschen`). «Abbrechen» lässt die bisherige Zuordnung stehen. Der Client rechnet nichts: Zahlen und Sätze
 * kommen aus dem Backend; die Beschriftungen wählt er nach `ziel` (Art der neuen Quelle).
 *
 * **«Ein Sensor je Feld», Abschnitt 3 (L7):** bei einem Sensor aus Home Assistant trägt die Prüf-Antwort `bleiben`
 * (`BleibenAngaben`): `kopf` (seit wann Home Assistant den Sensor führt, Zeitraum der Werte davor) steht über den Antworten,
 * `saetze` unter «Bisherige Werte bleiben». Ohne Werte vor dem ersten Wert des Sensors fragt der Dialog nicht
 * (`frage: false`), er bittet nur um Bestätigung und sendet «bleiben». Führt Home Assistant für den Sensor noch keine
 * Statistik (`bleiben.moeglich: false`), bietet er nur «löschen» an. Das frühere Feld «Der neue Sensor zählt ab» ist entfallen.
 */
import { useEffect, useMemo, useState } from 'react'
import { Alert, Button, Modal, RadioGroup } from '../ui'
import type { GrundAngabe, QuellePruefung, WechselGrund } from '../../api/datenquellen'
import { formatDatum } from '../../lib/datum'
import { fmtZahl } from '../../lib/einheiten'
import { plural } from '../../lib/plural'
import VorherVollbackup from '../backup/VorherVollbackup'

export const DIALOG_TITEL = 'Was soll mit den bisherigen Werten geschehen?'
/** Bestätigung ohne Frage (keine Werte vor dem ersten Wert des neuen Sensors). */
export const BESTAETIGEN_TITEL = 'Sensor übernehmen?'
/** MQTT und jede andere Quelle: «bleiben» wie bisher. */
export const GRUND_FORTSETZUNG =
  'Bisherige Werte bleiben — der neue Sensor setzt fort (Zähler oder Gerät getauscht, anderer Sensor für dasselbe Gerät)'
/** Ein Sensor aus Home Assistant («Ein Sensor je Feld»): die Beschriftung kommt vom Backend (`bleiben.antwort`, mit dem
 *  Zeitpunkt, ab dem der neue Sensor zählt); fehlt sie, diese ohne Zusatz (Wortlaut Gernot 26.11.2026). */
export const GRUND_FORTSETZUNG_HA = 'Bisherige Werte bleiben'
/** Wechsel auf «Keine»: die gespeicherten Werte bleiben, danach zählt das Feld 0. */
export const GRUND_FORTSETZUNG_KEINE = 'Bisherige Werte bleiben — danach zählt das Feld 0'
export const GRUND_BLEIBEN_HA_FOLGE =
  'Ab dem ersten Wert des neuen Sensors gelten seine Werte; was davor gespeichert ist, bleibt. Was genau geschieht, steht unten.'
/** Jede andere Quelle (MQTT, Gateway): «bleiben» wie bisher. */
export const GRUND_FORTSETZUNG_FOLGE =
  'Die bisherigen Werte bleiben, und der Unterschied zwischen altem und neuem Zählerstand zählt nicht als Menge. Wo eedc ' +
  'aus den gespeicherten Zählerständen rechnet, zählt die Stunde des Wechsels keinen Zuwachs.'
/** Weg B: die zweite Antwort beim Wechsel. Was sie tut, sagen die Sätze der Prüf-Antwort (`loeschen.saetze`). */
export const GRUND_LOESCHEN = 'Daten vor der Änderung löschen — das Feld beginnt mit dem neuen Sensor neu'
export const GRUND_LOESCHEN_KEINE = 'Daten vor der Änderung löschen — das Feld hat danach keine Werte mehr'
export const GRUND_LOESCHEN_FOLGE =
  'Nur die Daten dieses Felds vor der Änderung werden gelöscht. Was das heißt, steht unten.'
export const ABBRECHEN_HINWEIS = '«Abbrechen» lässt die bisherige Zuordnung unverändert.'
export const VORSCHAU_TITEL = 'Was danach geschieht'

/** «hat eigene Werte seit … (n Tage)» und die Stände — nur Anzeige der Backend-Zahlen. */
export function werteSatz(f: QuellePruefung): string {
  const teile: string[] = []
  // Lab-K W1/W2: der früheste eigene Wert (Kanal oder Reihe, Backend) und die Tage mit Ein- oder Mehrzahl.
  if (f.erster_wert) {
    teile.push(`Eigene Werte seit ${formatDatum(f.erster_wert)} (${fmtZahl(f.tage)} ${plural(f.tage, 'Tag', 'Tage')}).`)
  }
  if (f.stand_alt != null) teile.push(`Letzter Stand der bisherigen Quelle: ${fmtZahl(f.stand_alt, 1)}.`)
  if (f.stand_neu != null) teile.push(`Stand der neuen Quelle jetzt: ${fmtZahl(f.stand_neu, 1)}.`)
  return teile.join(' ')
}

/** Fragt der Dialog für dieses Feld (sonst nur Bestätigung)? Fehlt `frage`, wird gefragt. */
const fragt = (f: QuellePruefung) => f.frage !== false
/** Ist «Bisherige Werte bleiben» möglich (Entscheid H3: nicht ohne Statistik in Home Assistant)? */
const bleibenMoeglich = (f: QuellePruefung) => f.bleiben?.moeglich !== false

/** Die Beschriftungen der zwei Antworten nach der Art der neuen Quelle (`ziel`). */
export function beschriftungen(f: QuellePruefung): { bleiben: string; bleibenFolge: string; loeschen: string } {
  if (f.ziel === 'keine') {
    return { bleiben: GRUND_FORTSETZUNG_KEINE, bleibenFolge: f.bleiben_satz ?? '', loeschen: GRUND_LOESCHEN_KEINE }
  }
  if (f.bleiben) {
    return { bleiben: f.bleiben.antwort || GRUND_FORTSETZUNG_HA, bleibenFolge: GRUND_BLEIBEN_HA_FOLGE, loeschen: GRUND_LOESCHEN }
  }
  // U3 b: bei MQTT bzw. zwischen Home Assistant und MQTT sagt die Prüf-Antwort, was «bleiben» tut (`bleiben_satz`).
  return { bleiben: GRUND_FORTSETZUNG, bleibenFolge: f.bleiben_satz ?? GRUND_FORTSETZUNG_FOLGE, loeschen: GRUND_LOESCHEN }
}

interface Props {
  isOpen: boolean
  /** Die Zeilen der Prüf-Route mit `grund_erforderlich` (Feld: eine, Preset: je Feld eine). */
  fragen: QuellePruefung[]
  onBestaetigen: (gruende: Record<string, GrundAngabe>) => void
  onAbbrechen: () => void
  laeuft?: boolean
  fehler?: string | null
}

export default function SensorwechselDialog({ isOpen, fragen, onBestaetigen, onAbbrechen, laeuft, fehler }: Props) {
  const [wahl, setWahl] = useState<Record<string, WechselGrund | ''>>({})

  useEffect(() => {
    // Ohne Frage (nur Bestätigung) steht «bleiben» schon fest; «Übernehmen» sendet es.
    setWahl(Object.fromEntries(fragen.map((f) => [f.sensor_key ?? '', fragt(f) ? '' : 'fortsetzung'])))
  }, [fragen])

  const bereit = useMemo(() => fragen.length > 0 && fragen.every((f) => !!wahl[f.sensor_key ?? '']), [fragen, wahl])
  const nurBestaetigung = fragen.length > 0 && fragen.every((f) => !fragt(f))

  const bestaetigen = () => {
    const gruende: Record<string, GrundAngabe> = {}
    for (const f of fragen) {
      const g = wahl[f.sensor_key ?? '']
      if (g) gruende[f.sensor_key ?? ''] = { grund: g }
    }
    onBestaetigen(gruende)
  }

  return (
    <Modal isOpen={isOpen} onClose={onAbbrechen} title={nurBestaetigung ? BESTAETIGEN_TITEL : DIALOG_TITEL} size="lg">
      <div className="space-y-5" data-sensorwechsel-dialog>
        {fragen.map((f) => {
          const key = f.sensor_key ?? ''
          const b = beschriftungen(f)
          const optionen = [
            ...(bleibenMoeglich(f) ? [{ value: 'fortsetzung' as const, label: b.bleiben, description: b.bleibenFolge }] : []),
            { value: 'loeschen' as const, label: b.loeschen, description: GRUND_LOESCHEN_FOLGE },
          ]
          return (
            <div key={key} className="space-y-3" data-sensorwechsel-feld={key}>
              <p className="text-sm text-gray-700 dark:text-gray-200">
                <span className="font-medium">{f.label ?? key}</span>
                {werteSatz(f) && <span className="block text-xs text-gray-500 dark:text-gray-400">{werteSatz(f)}</span>}
              </p>
              {f.bleiben && f.bleiben.kopf.length > 0 && (
                <Alert type={bleibenMoeglich(f) ? 'info' : 'warning'}>
                  <span data-bleiben-kopf={key}>{f.bleiben.kopf.join(' ')}</span>
                </Alert>
              )}
              {fragt(f) ? (
                <RadioGroup<WechselGrund>
                  name={`grund-${key}`}
                  value={wahl[key] ?? ''}
                  onChange={(g) => setWahl((w) => ({ ...w, [key]: g }))}
                  options={optionen}
                />
              ) : null}
              {wahl[key] === 'fortsetzung' && f.bleiben && f.bleiben.saetze.length > 0 && (
                <Vorschau attr={{ 'data-bleiben-vorschau': key }} saetze={f.bleiben.saetze} eingerueckt={fragt(f)} />
              )}
              {wahl[key] === 'loeschen' && f.loeschen && (
                <Vorschau attr={{ 'data-loeschen-vorschau': key }} saetze={f.loeschen.saetze} eingerueckt />
              )}
              {wahl[key] === 'loeschen' && <div className="ml-6"><VorherVollbackup /></div>}
            </div>
          )
        })}
        <p className="text-xs text-gray-500 dark:text-gray-400">{ABBRECHEN_HINWEIS}</p>
        {fehler && <Alert type="error">{fehler}</Alert>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onAbbrechen}>Abbrechen</Button>
          <Button type="button" onClick={bestaetigen} disabled={!bereit || laeuft} loading={laeuft} data-sensorwechsel-ok>
            Übernehmen
          </Button>
        </div>
      </div>
    </Modal>
  )
}

/** «Was danach geschieht» — die Sätze der Prüf-Antwort (nur Anzeige). */
function Vorschau({ attr, saetze, eingerueckt }: { attr: Record<string, string>; saetze: string[]; eingerueckt: boolean }) {
  return (
    <div className={`space-y-2 text-xs ${eingerueckt ? 'pl-6' : ''}`} {...attr}>
      <p className="font-medium text-gray-700 dark:text-gray-200">{VORSCHAU_TITEL}</p>
      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-gray-600 dark:text-gray-300">
        {saetze.map((s, i) => <li key={i}>{s}</li>)}
      </ul>
    </div>
  )
}
