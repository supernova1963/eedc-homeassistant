/**
 * Vorschau des ganzen Vollbackups (Vollbackup S6) — zeigt die Sätze der Vorschau-Route (`services/vollbackup/vorschau.py`)
 * unter Überschriften; der Client wählt nichts aus und rechnet nichts. Die Bestätigungen (`bestaetigungen`) stehen als Haken
 * darunter; der Dialog gibt «Zurückspielen» erst frei, wenn jeder gesetzt ist.
 *
 * Gleichlautende Sätze stehen einmal, darunter, wen sie betreffen (Lab-Abnahme L2, 9.12.2026; `zeilenGruppen.tsx`):
 * «Seit dem Vollbackup» je Anlage mit den Feldern (`label`), «Home Assistant» und «Hinweise» mit der Anlage, wenn das Vollbackup
 * mehrere trägt. Listen, deren Einträge keinen Namen tragen, bleiben Zeile für Zeile.
 */
import { Alert, Checkbox } from '../ui'
import type { Textzeile, VorschauGanzes } from '../../api/vollbackup'
import { ANLAGEN, GruppeZeile, gruppieren, nachAnlage, type AnlagenGruppen } from './zeilenGruppen'

export const UEBERSCHRIFTEN = {
  verloren: 'Was dabei verloren geht',
  zuordnung: 'Andere Zuordnung im Vollbackup',
  seit: 'Seit dem Vollbackup',
  ha: 'Home Assistant',
  zugang: 'Zugangsdaten und Einstellungen',
  hinweise: 'Hinweise',
} as const
export const HAKEN_BESTAETIGEN = 'Ja, so zurückspielen'

type Abschnitt = keyof typeof UEBERSCHRIFTEN

function texte(zeilen: (Textzeile | null | undefined)[] | null | undefined): string[] {
  return (zeilen ?? []).map((z) => z?.text).filter((t): t is string => !!t)
}

/** Zeile für Zeile, ohne Namen (die Einträge tragen keinen, den der Satz nicht schon nennt). */
function einzeln(zeilen: string[]): AnlagenGruppen[] {
  return zeilen.length ? [{ anlage: null, gruppen: zeilen.map((text) => ({ text, namen: [] })) }] : []
}

function Liste({ titel, teile }: { titel: string; teile: AnlagenGruppen[] }) {
  if (!teile.length) return null
  return (
    <section>
      <h4 className="text-sm font-semibold text-gray-900 dark:text-white mb-1">{titel}</h4>
      <div className="space-y-2">
        {teile.map((t, i) => (
          <div key={i}>
            {t.anlage && <p className="text-sm font-medium text-gray-800 dark:text-gray-200">{t.anlage}</p>}
            <ul className="space-y-1 text-sm text-gray-700 dark:text-gray-300 break-words">
              {t.gruppen.map((g, j) => <GruppeZeile key={j} gruppe={g} einheit={t.einheit} />)}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}

/** Die Sätze je Abschnitt — doppelte (Abgleich steht auch in den Hinweisen) nur einmal; gleichlautende zusammengefasst. */
export function abschnitte(v: VorschauGanzes): Record<Abschnitt, AnlagenGruppen[]> {
  const e = v.ersetzen
  const hinweise = texte(v.hinweise)
  const anlagen = v.backup.anlagen
  const anlageName = (id: number | null | undefined) =>
    anlagen.length > 1 && id != null ? (anlagen.find((a) => a.id === id)?.name ?? `Anlage ${id}`) : null
  const mitAnlage = <T extends { text?: string | null; anlage_id?: number | null }>(zeilen: T[]): AnlagenGruppen[] => {
    const gruppen = gruppieren(zeilen, (z) => anlageName(z.anlage_id))
    return gruppen.length ? [{ anlage: null, gruppen, einheit: ANLAGEN }] : []
  }
  return {
    verloren: einzeln(e ? texte([...e.geraete_nur_im_ziel, ...e.monate, e.tage, e.sonst]) : []),
    zuordnung: einzeln(e ? texte(e.felder_andere_zuordnung) : []),
    seit: [...nachAnlage(v.seit_dem_backup.felder, anlagen, (f) => f.label), ...einzeln(texte(v.monate_ohne_monatszeile))],
    ha: mitAnlage(v.ha_abgleich.filter((z) => !!z.text && !hinweise.includes(z.text))),
    zugang: einzeln(texte([...v.zugang, ...v.einstellungen_installation, v.zwilling])),
    hinweise: mitAnlage(v.hinweise),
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
      {(Object.keys(UEBERSCHRIFTEN) as Abschnitt[]).map((k) => (
        <Liste key={k} titel={UEBERSCHRIFTEN[k]} teile={teile[k]} />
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
