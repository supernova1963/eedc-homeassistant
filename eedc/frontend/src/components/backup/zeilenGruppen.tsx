/**
 * Gleichlautende Zeilen einer Vorschau zusammenfassen (Lab-Abnahme L2, 9.12.2026: «Seit dem Vollbackup» zeigte je Feld eine Zeile
 * ohne das Feld — bei 142 mitgeschriebenen Kanälen seitenlang wortgleich). Je unterschiedlichem Satz **eine** Zeile, darunter die
 * betroffenen Felder aus `label` des Backends: bis `AUSGESCHRIEBEN_BIS` ausgeschrieben, darüber zum Aufklappen (natives
 * `<details>` im Stil-Kanon B6, Style-Guide). Bei mehreren Anlagen im Vollbackup je Anlage getrennt, mit dem Namen aus
 * `backup.anlagen`. Reihenfolge: wie die Antwort sie zuerst nennt. Zählen und Gruppieren ist Darstellung, keine Rechenstelle.
 */
import { plural } from '../../lib/plural'

export const AUSGESCHRIEBEN_BIS = 5

export interface Gruppe {
  text: string
  namen: string[]
}

export interface AnlagenGruppen {
  /** Name der Anlage — nur, wenn das Vollbackup mehrere Anlagen trägt. */
  anlage: string | null
  gruppen: Gruppe[]
  /** Was die Namen sind (Einzahl, Mehrzahl) — für «Betrifft n …»; ohne Angabe Felder. */
  einheit?: readonly [string, string]
}

export const FELDER = ['Feld', 'Felder'] as const
export const ANLAGEN = ['Anlage', 'Anlagen'] as const

/** «Betrifft: A, B, C.» */
export function betrifftSatz(namen: string[]): string {
  return `Betrifft: ${namen.join(', ')}.`
}

/** «Betrifft 142 Felder» (zum Aufklappen). */
export function betrifftZahl(n: number, einheit: readonly [string, string] = FELDER): string {
  return `Betrifft ${n} ${plural(n, einheit[0], einheit[1])}`
}

/** Je unterschiedlichem Satz eine Gruppe mit den Namen (in der Reihenfolge der Antwort; je Eintrag ein Name). */
export function gruppieren<T extends { text?: string | null }>(zeilen: T[], name: (z: T) => string | null | undefined): Gruppe[] {
  const je = new Map<string, Gruppe>()
  for (const z of zeilen) {
    if (!z.text) continue
    let g = je.get(z.text)
    if (!g) {
      g = { text: z.text, namen: [] }
      je.set(z.text, g)
    }
    const n = name(z)
    if (n) g.namen.push(n)
  }
  return [...je.values()]
}

/** Je Anlage (in der Reihenfolge der Antwort) die Gruppen; mit nur einer Anlage im Vollbackup ohne Namen. */
export function nachAnlage<T extends { text?: string | null; anlage_id: number }>(
  zeilen: T[], anlagen: { id: number; name: string | null }[], name: (z: T) => string | null | undefined,
): AnlagenGruppen[] {
  if (anlagen.length <= 1) {
    const gruppen = gruppieren(zeilen, name)
    return gruppen.length ? [{ anlage: null, gruppen }] : []
  }
  const ids: number[] = []
  for (const z of zeilen) if (!ids.includes(z.anlage_id)) ids.push(z.anlage_id)
  return ids.map((id) => ({
    anlage: anlagen.find((a) => a.id === id)?.name ?? `Anlage ${id}`,
    gruppen: gruppieren(zeilen.filter((z) => z.anlage_id === id), name),
  })).filter((a) => a.gruppen.length > 0)
}

export function GruppeZeile({ gruppe, einheit = FELDER }: { gruppe: Gruppe; einheit?: readonly [string, string] }) {
  const n = gruppe.namen.length
  return (
    <li className="border-b border-dashed border-gray-200 dark:border-gray-700 pb-1 last:border-0">
      <p>{gruppe.text}</p>
      {n > 0 && n <= AUSGESCHRIEBEN_BIS && <p className="text-gray-500 dark:text-gray-400">{betrifftSatz(gruppe.namen)}</p>}
      {n > AUSGESCHRIEBEN_BIS && (
        <details className="border-t border-gray-100 dark:border-gray-800 pt-3">
          <summary className="cursor-pointer text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white">
            {betrifftZahl(n, einheit)}
          </summary>
          <ul className="mt-3 space-y-0.5 text-gray-600 dark:text-gray-400">
            {gruppe.namen.map((name, i) => <li key={i}>{name}</li>)}
          </ul>
        </details>
      )}
    </li>
  )
}
