/**
 * Vorschau des ganzen Vollbackups (Vollbackup S6) — zeigt die Sätze der Vorschau-Route (`services/vollbackup/vorschau.py`)
 * unter Überschriften; der Client wählt nichts aus und rechnet nichts. Die Bestätigungen (`bestaetigungen`) stehen als Haken
 * darunter; der Dialog gibt «Zurückspielen» erst frei, wenn jeder gesetzt ist.
 */
import { Alert, Checkbox } from '../ui'
import type { Textzeile, VorschauGanzes } from '../../api/vollbackup'

export const UEBERSCHRIFTEN = {
  verloren: 'Was dabei verloren geht',
  zuordnung: 'Andere Zuordnung im Vollbackup',
  seit: 'Seit dem Vollbackup',
  ha: 'Home Assistant',
  zugang: 'Zugangsdaten und Einstellungen',
  hinweise: 'Hinweise',
} as const
export const HAKEN_BESTAETIGEN = 'Ja, so zurückspielen'

function texte(zeilen: (Textzeile | null | undefined)[] | null | undefined): string[] {
  return (zeilen ?? []).map((z) => z?.text).filter((t): t is string => !!t)
}

function Liste({ titel, zeilen }: { titel: string; zeilen: string[] }) {
  if (!zeilen.length) return null
  return (
    <section>
      <h4 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">{titel}</h4>
      <ul className="space-y-1 text-sm text-gray-700 dark:text-gray-300 break-words">
        {zeilen.map((t, i) => <li key={i} className="border-b border-dashed border-gray-200 dark:border-gray-700 pb-1 last:border-0">{t}</li>)}
      </ul>
    </section>
  )
}

/** Die Sätze je Abschnitt — doppelte (Abgleich steht auch in den Hinweisen) nur einmal. */
export function abschnitte(v: VorschauGanzes): Record<keyof typeof UEBERSCHRIFTEN, string[]> {
  const e = v.ersetzen
  const hinweise = texte(v.hinweise)
  return {
    verloren: e ? texte([...e.geraete_nur_im_ziel, ...e.monate, e.tage, e.sonst]) : [],
    zuordnung: e ? texte(e.felder_andere_zuordnung) : [],
    seit: texte([...v.seit_dem_backup.felder, ...v.monate_ohne_monatszeile]),
    ha: texte(v.ha_abgleich).filter((t) => !hinweise.includes(t)),
    zugang: texte([...v.zugang, ...v.einstellungen_installation, v.zwilling]),
    hinweise,
  }
}

/** «Gesichert mit eedc 4.3.6 (Standalone)». */
export function herkunftSatz(b: VorschauGanzes['backup']): string {
  const art = b.installation === 'addon' ? ' (Add-on)' : b.installation === 'standalone' ? ' (Standalone)' : ''
  return `Gesichert mit eedc ${b.eedc_version}${art}`
}

interface Props {
  vorschau: VorschauGanzes
  bestaetigt: string[]
  onBestaetigt: (codes: string[]) => void
  /** Die Ablehnungen stehen im Dialog über der Wahl (auch wenn die Teile bleiben). */
  ohneAblehnungen?: boolean
}

export default function VorschauGanzesAnsicht({ vorschau, bestaetigt, onBestaetigt, ohneAblehnungen }: Props) {
  const teile = abschnitte(vorschau)
  const umschalten = (code: string, an: boolean) =>
    onBestaetigt(an ? [...bestaetigt.filter((c) => c !== code), code] : bestaetigt.filter((c) => c !== code))
  return (
    <div className="space-y-4">
      <div>
        <p className="text-sm font-medium text-gray-900 dark:text-white">{vorschau.backup.alter_text}</p>
        {vorschau.backup.eedc_version && (
          <p className="text-xs text-gray-500 dark:text-gray-400">{herkunftSatz(vorschau.backup)}</p>
        )}
      </div>
      {!ohneAblehnungen && vorschau.ablehnungen.map((a) => <Alert key={a.code} type="error">{a.text}</Alert>)}
      {vorschau.moeglich && vorschau.lage.text && <Alert type="info">{vorschau.lage.text}</Alert>}
      {(Object.keys(UEBERSCHRIFTEN) as (keyof typeof UEBERSCHRIFTEN)[]).map((k) => (
        <Liste key={k} titel={UEBERSCHRIFTEN[k]} zeilen={teile[k]} />
      ))}
      {vorschau.moeglich && vorschau.sicherheits_backup_text && (
        <p className="text-sm text-gray-600 dark:text-gray-400">{vorschau.sicherheits_backup_text}</p>
      )}
      {vorschau.moeglich && vorschau.bestaetigungen.map((b) => (
        <Alert key={b.code} type="warning">
          <p>{b.text}</p>
          <div className="mt-2">
            <Checkbox label={HAKEN_BESTAETIGEN} checked={bestaetigt.includes(b.code)}
              onChange={(e) => umschalten(b.code, e.target.checked)} data-bestaetigung={b.code} />
          </div>
        </Alert>
      ))}
    </div>
  )
}
