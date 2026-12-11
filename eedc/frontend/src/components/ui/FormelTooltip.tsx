/**
 * FormelTooltip - Tooltip zur Anzeige von Berechnungsformeln
 * Zeigt bei Hover über einen Wert die zugrunde liegende Formel und Berechnung an.
 */

import { useState, useRef, useEffect, useLayoutEffect, ReactNode } from 'react'
import { Info } from 'lucide-react'

/**
 * Zentralisierte Tooltip-Interaktionslogik (Desktop + Mobile), gleich für jeden `SimpleTooltip` und `FormelTooltip`.
 * - Maus: Hover öffnet, Verlassen schließt; ein Klick schaltet um.
 * - Antippen (Touch, Stift): öffnet und schließt per Klick; ein Klick daneben schließt (document-click).
 *
 * Hover öffnet nur bei einer echten Maus. Gemessen 11.12.2026 (Chromium, Touch-Emulation 390 px): ein Antippen löst nach
 * `touchend` noch `mouseenter` und dann `click` aus — `mouseenter` öffnete, `click` schaltete sofort wieder zu; der
 * Tooltip erschien nicht. Deshalb merkt sich der Auslöser die Zeigerart aus `pointerenter`, das der Browser vor den
 * Maus-Ereignissen eines Antippens schickt, und lässt `mouseenter`/`mouseleave` eines Fingers oder Stifts aus. Ohne
 * Zeiger-Ereignis davor (jsdom in den Tests) gilt `mouseenter` als Maus.
 */
function useTooltipInteraction() {
  const [isVisible, setIsVisible] = useState(false)
  const zeigerArt = useRef<string | null>(null)

  useEffect(() => {
    if (!isVisible) return
    const close = () => setIsVisible(false)
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [isVisible])

  const istMaus = () => zeigerArt.current === null || zeigerArt.current === 'mouse'
  const interactionProps = {
    onPointerEnter: (e: React.PointerEvent) => { zeigerArt.current = e.pointerType },
    onMouseEnter: () => { if (istMaus()) setIsVisible(true) },
    onMouseLeave: () => { if (istMaus()) setIsVisible(false) },
    onClick: (e: React.MouseEvent) => { e.stopPropagation(); setIsVisible(v => !v) },
  }

  return { isVisible, setIsVisible, interactionProps }
}

interface FormelTooltipProps {
  children: ReactNode
  formel: string           // Die Formel als Text, z.B. "Eigenverbrauch × Netzbezugspreis"
  berechnung?: string      // Konkrete Berechnung, z.B. "150 kWh × 0,30 €/kWh"
  ergebnis?: string        // Ergebnis, z.B. "= 45,00 €"
  sicht?: string           // ROI-Sicht zur Einordnung, z.B. "Gesamt-Anlage, Prognose"
  className?: string
  showIcon?: boolean       // Info-Icon anzeigen (default: true)
}

export default function FormelTooltip({
  children,
  formel,
  berechnung,
  ergebnis,
  sicht,
  className = '',
  showIcon = true
}: FormelTooltipProps) {
  const { isVisible, interactionProps } = useTooltipInteraction()
  const [position, setPosition] = useState<'top' | 'bottom'>('top')
  const [coords, setCoords] = useState({ top: 0, left: 0 })
  const [measured, setMeasured] = useState(false)
  const triggerRef = useRef<HTMLSpanElement>(null)
  const tooltipRef = useRef<HTMLDivElement>(null)

  // Tooltip wird via position:fixed gerendert, damit overflow-x:auto-Container
  // (z.B. Tabellen) ihn nicht clippen und horizontalen Scroll auslösen.
  // Breite wird nach dem ersten Render am DOM gemessen, damit der Viewport-Clamp
  // mit der echten Tooltip-Breite rechnet (statt hardcoded 280 — Forum #362).
  useLayoutEffect(() => {
    if (!isVisible) { setMeasured(false); return }
    if (!triggerRef.current || !tooltipRef.current) return
    const triggerRect = triggerRef.current.getBoundingClientRect()
    const tooltipWidth = tooltipRef.current.offsetWidth
    const showBelow = triggerRect.top < 140
    const padding = 8
    let left = triggerRect.left + triggerRect.width / 2
    if (left - tooltipWidth / 2 < padding) left = tooltipWidth / 2 + padding
    const vw = window.innerWidth
    if (left + tooltipWidth / 2 > vw - padding) left = vw - tooltipWidth / 2 - padding
    setPosition(showBelow ? 'bottom' : 'top')
    setCoords({
      top: showBelow ? triggerRect.bottom + 8 : triggerRect.top - 8,
      left,
    })
    setMeasured(true)
  }, [isVisible])

  return (
    <span
      ref={triggerRef}
      className={`relative inline-block cursor-help ${className}`}
      {...interactionProps}
    >
      {children}

      {/* Info-Icon als Hinweis — auf Mobile ausgeblendet (kein Hover, knapper Platz) */}
      {showIcon && (
        <Info className="hidden sm:inline-block w-3.5 h-3.5 ml-1 text-gray-400 dark:text-gray-500 opacity-60" />
      )}

      {/* Tooltip — fixed positioniert, damit overflow-Container nicht clippen */}
      {isVisible && (
        <div
          ref={tooltipRef}
          className="fixed z-[10000] px-3 py-2 text-sm bg-gray-900 dark:bg-gray-950 text-white rounded-lg shadow-lg pointer-events-none"
          style={{
            minWidth: '200px',
            maxWidth: '350px',
            whiteSpace: 'normal',
            left: coords.left,
            top: position === 'bottom' ? coords.top : 'auto',
            bottom: position === 'top' ? `calc(100vh - ${coords.top}px)` : 'auto',
            transform: 'translateX(-50%)',
            visibility: measured ? 'visible' : 'hidden',
          }}
        >
          {/* Inhalt */}
          <div className="space-y-1">
            {sicht && (
              <>
                <div className="font-medium text-purple-300 text-xs uppercase tracking-wide">
                  Sicht
                </div>
                <div className="text-gray-100 text-xs italic">
                  {sicht}
                </div>
                <div className="border-t border-gray-700 pt-1 mt-1" />
              </>
            )}
            <div className="font-medium text-yellow-300 text-xs uppercase tracking-wide">
              Formel
            </div>
            <div className="text-gray-100">
              {formel}
            </div>

            {berechnung && (
              <>
                <div className="font-medium text-blue-300 text-xs uppercase tracking-wide mt-2">
                  Berechnung
                </div>
                <div className="text-gray-200 font-mono text-xs">
                  {berechnung}
                </div>
              </>
            )}

            {ergebnis && (
              <div className="text-green-300 font-semibold mt-1 border-t border-gray-700 pt-1">
                {ergebnis}
              </div>
            )}
          </div>
        </div>
      )}
    </span>
  )
}

/**
 * Hilfsfunktion zum Formatieren von Zahlen in Tooltips
 */
export function fmtCalc(num: number | null | undefined, decimals = 2, fallback = '?'): string {
  if (num === null || num === undefined || isNaN(num)) return fallback
  return num.toLocaleString('de-DE', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  })
}

/**
 * SimpleTooltip - Vereinfachte Variante nur mit Text
 *
 * `ausfuehrlich` (Live-Kachel «Solar-Aussicht», Zeile «Heute», 11.12.2026): für einen gegliederten, längeren Inhalt
 * (`text` darf dann ein Baustein sein). Der Tooltip nimmt seine volle Breite (`max-w-xs`) unabhängig davon, wo er
 * steht — sonst drückt ihn die rechte Bildschirmhälfte am Telefon auf die halbe Breite —, und er bleibt in der Höhe
 * im Bildschirm: nach oben nur, wenn er dort ganz Platz hat, sonst dorthin, wo mehr Platz ist, notfalls über den
 * Auslöser geschoben. Ohne die Angabe bleiben Breite und Lage wie bisher. Antippen und Hover regelt für jeden Tooltip
 * `useTooltipInteraction` (Hover nur mit der Maus).
 */
interface SimpleTooltipProps {
  children: ReactNode
  text: ReactNode
  className?: string
  position?: 'auto' | 'top' | 'bottom'
  ausfuehrlich?: boolean
}

export function SimpleTooltip({
  children,
  text,
  className = '',
  position: fixedPosition = 'auto',
  ausfuehrlich = false,
}: SimpleTooltipProps) {
  const { isVisible, interactionProps } = useTooltipInteraction()
  const [position, setPosition] = useState<'top' | 'bottom'>('bottom')
  const [coords, setCoords] = useState({ top: 0, left: 0, pfeil: true })
  const triggerRef = useRef<HTMLSpanElement>(null)
  const tooltipRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (isVisible && triggerRef.current) {
      const rect = triggerRef.current.getBoundingClientRect()
      const hoehe = ausfuehrlich ? (tooltipRef.current?.offsetHeight ?? 0) : 0
      const vh = window.innerHeight

      if (fixedPosition === 'auto') {
        const obenZuKnapp = ausfuehrlich && rect.top - 6 - hoehe < 8 && vh - rect.bottom > rect.top
        setPosition(rect.top < 60 || obenZuKnapp ? 'bottom' : 'top')
      } else {
        setPosition(fixedPosition)
      }

      // Edge-Clamp: Tooltip-Mitte (max. 160px halbe Breite bei max-w-xs/320px) im Viewport halten,
      // mind. 8px Abstand zu den Rändern.
      const halfWidth = 160
      const margin = 8
      const idealLeft = rect.left + rect.width / 2
      const clampedLeft = Math.max(
        halfWidth + margin,
        Math.min(idealLeft, window.innerWidth - halfWidth - margin)
      )

      // `top` ist bei «bottom» die Oberkante, bei «top» die Unterkante des Tooltips.
      const anker = position === 'bottom' ? rect.bottom + 6 : rect.top - 6
      const top = !ausfuehrlich || hoehe === 0 ? anker
        : position === 'bottom' ? Math.max(8, Math.min(anker, vh - 8 - hoehe))
        : Math.max(anker, hoehe + 8)
      setCoords({
        top,
        left: clampedLeft,
        pfeil: top === anker,
      })
    }
  }, [isVisible, fixedPosition, position, ausfuehrlich])

  return (
    <span
      ref={triggerRef}
      className={`relative inline-block cursor-help ${className}`}
      {...interactionProps}
    >
      {children}

      {isVisible && (
        <div
          ref={tooltipRef}
          className={`fixed z-[10000] px-2 py-1 text-xs bg-gray-900 dark:bg-gray-950 text-white rounded-lg shadow-lg max-w-xs whitespace-normal break-words${ausfuehrlich ? ' w-max' : ''}`}
          style={{
            top: position === 'bottom' ? coords.top : 'auto',
            bottom: position === 'top' ? `calc(100vh - ${coords.top}px)` : 'auto',
            left: coords.left,
            transform: 'translateX(-50%)'
          }}
        >
          {text}
          {coords.pfeil && (
            <div
              className={`absolute left-1/2 -translate-x-1/2 w-0 h-0
                border-l-[4px] border-l-transparent
                border-r-[4px] border-r-transparent
                ${position === 'top'
                  ? 'top-full border-t-[4px] border-t-gray-900 dark:border-t-gray-950'
                  : 'bottom-full border-b-[4px] border-b-gray-900 dark:border-b-gray-950'
                }`}
            />
          )}
        </div>
      )}
    </span>
  )
}
