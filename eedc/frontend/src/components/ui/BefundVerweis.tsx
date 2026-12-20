/**
 * BefundVerweis — das Symbol «siehe Daten-Checker» neben einem Wert (Style-Guide A5/B1, Regel 0a: ein Baustein).
 *
 * Ein Hinweis zur Datenlage ist dieses Symbol, nicht ein Satz (Entscheid Gernot 18.12.2026): das Zeichen der
 * Status-Leiste (`ListChecks`), gefärbt nach der Schwere des Befunds, eine Zeile Text beim Überfahren und beim Antippen,
 * der Sprung zum Befund. Ein Symbol mit einer Zeile Text gilt als beschriftet (Harte Regel «Zähler und HA-Parität»
 * Nr. 6).
 *
 * Code, Schwere und Zeile kommen aus der Antwort des Backends; der Baustein bildet nichts davon. Steht kein Befund
 * dahinter, gibt es keinen Verweis und damit kein Symbol.
 *
 * Bedienung: mit der Maus zeigt das Überfahren die Zeile, ein Klick springt. Am Touch-Gerät zeigt das erste Antippen
 * die Zeile, das zweite springt (der Tooltip ist derselbe `SimpleTooltip` wie an den Kacheln, kein zweites Markup;
 * kein `title`, sonst zeigte der app-weite Touch-Ersatz die Zeile ein zweites Mal).
 *
 * Mehrere Befunde an einer Stelle (Cockpit → Jahr, Style-Guide A7/B1): `verweise` statt `verweis` — ein Zeichen in der
 * Farbe des schwersten Befunds (die Antwort ordnet, schwerster zuerst), die Anzahl daneben, je Befund eine Zeile im selben
 * Tooltip, ein Sprung (zum schwersten Befund). Kein zweiter Baustein, kein eigener Tooltip.
 *
 * Nicht in einer Kachel mit `onClick` verwenden (Sprung im Knopf).
 */
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ListChecks } from 'lucide-react'
import { SimpleTooltip } from './FormelTooltip'
import { BEFUND_SCHWERE_TEXT_CLASS } from '../../lib/colors'
import { befundPfad } from '../../lib/zielPfad'
import type { BefundVerweis as BefundVerweisDaten } from '../../api/energie_profil'

/** Farbe je Schwere des Befunds — dieselbe Zuordnung wie der Daten-Checker in der Status-Fußzeile
 *  (`lib/colors.ts::BEFUND_SCHWERE_TEXT_CLASS`, «Warnung» amber; Style-Guide B17). */
export const VERWEIS_FARBE: Record<BefundVerweisDaten['schwere'], string> = BEFUND_SCHWERE_TEXT_CLASS

type BefundVerweisProps = { verweis: BefundVerweisDaten; verweise?: never } | { verweis?: never; verweise: BefundVerweisDaten[] }

export default function BefundVerweis(props: BefundVerweisProps) {
  const liste = props.verweise ?? [props.verweis]
  const erster = liste[0]
  const zeiger = useRef<string | null>(null)
  const [angetippt, setAngetippt] = useState(false)

  // Ein Tipp anderswo schließt den Tooltip (SimpleTooltip) — dann zeigt der nächste Tipp aufs Symbol wieder erst die Zeile.
  useEffect(() => {
    if (!angetippt) return
    const zurueck = () => setAngetippt(false)
    document.addEventListener('click', zurueck)
    return () => document.removeEventListener('click', zurueck)
  }, [angetippt])

  if (!erster) return null
  const text = liste.length === 1 ? erster.zeile : <>{liste.map((v) => <div key={v.code}>{v.zeile}</div>)}</>

  return (
    <SimpleTooltip text={text} className="ml-1.5 flex-shrink-0 align-middle leading-none">
      <Link
        to={befundPfad(erster.code)}
        aria-label={`Daten-Checker: ${liste.map((v) => v.zeile).join(' · ')}`}
        data-befund={liste.map((v) => v.code).join(' ')}
        onPointerDown={(e) => { zeiger.current = e.pointerType }}
        onClick={(e) => {
          const touch = zeiger.current !== null && zeiger.current !== 'mouse'
          if (touch && !angetippt) {
            e.preventDefault()
            setAngetippt(true)
          }
        }}
        className="inline-flex rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
      >
        <ListChecks className={`h-4 w-4 ${VERWEIS_FARBE[erster.schwere]}`} aria-hidden="true" />
        {liste.length > 1 && (
          <span className={`ml-0.5 text-xs font-semibold ${VERWEIS_FARBE[erster.schwere]}`} aria-hidden="true">
            {liste.length}
          </span>
        )}
      </Link>
    </SimpleTooltip>
  )
}
