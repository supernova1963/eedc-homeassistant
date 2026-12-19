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
 * Nicht in einer Kachel mit `onClick` verwenden (Sprung im Knopf).
 */
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ListChecks } from 'lucide-react'
import { SimpleTooltip } from './FormelTooltip'
import { STATUS_TEXT_CLASS } from '../../lib/colors'
import { befundPfad } from '../../lib/zielPfad'
import type { BefundVerweis as BefundVerweisDaten } from '../../api/energie_profil'

/** Farbe je Schwere des Befunds (dieselbe Zuordnung wie die Warnzeilen der Erfassung, `AssistenzFeld`). */
export const VERWEIS_FARBE: Record<BefundVerweisDaten['schwere'], string> = {
  error: STATUS_TEXT_CLASS.kritisch,
  warning: STATUS_TEXT_CLASS.warnung,
  info: STATUS_TEXT_CLASS.info,
  ok: STATUS_TEXT_CLASS.ok,
}

export default function BefundVerweis({ verweis }: { verweis: BefundVerweisDaten }) {
  const zeiger = useRef<string | null>(null)
  const [angetippt, setAngetippt] = useState(false)

  // Ein Tipp anderswo schließt den Tooltip (SimpleTooltip) — dann zeigt der nächste Tipp aufs Symbol wieder erst die Zeile.
  useEffect(() => {
    if (!angetippt) return
    const zurueck = () => setAngetippt(false)
    document.addEventListener('click', zurueck)
    return () => document.removeEventListener('click', zurueck)
  }, [angetippt])

  return (
    <SimpleTooltip text={verweis.zeile} className="ml-1.5 flex-shrink-0 align-middle leading-none">
      <Link
        to={befundPfad(verweis.code)}
        aria-label={`Daten-Checker: ${verweis.zeile}`}
        data-befund={verweis.code}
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
        <ListChecks className={`h-4 w-4 ${VERWEIS_FARBE[verweis.schwere]}`} aria-hidden="true" />
      </Link>
    </SimpleTooltip>
  )
}
