/**
 * KPICard — Single Source of Truth für Kennzahl-Kacheln (Style-Guide B9/B1, #258).
 *
 * EINZIGE KPICard-Definition der App. Drei Größen, ein Farb-Enum (`KomponentenColor`
 * aus `lib/komponentenStyle` → `COLOR_CLASSES`, Werte aus `lib/colors.ts`):
 *
 *   md  (Default)  Standard-Kachel mit farbiger Icon-Box (Cockpit/Auswertung/Dashboards)
 *   sm             Kompaktform ohne Icon-Box — Wert trägt die Farbe (Energieprofil-Streifen)
 *   lg             Prominente Kachel (Hero/Featured)
 *
 * Konventionen (B1 #258): Einheit immer gedämpft hinter dem Wert, Icon-Position
 * konsistent rechts (boxed) bzw. inline links vor dem Label (sm). EINZEILIG: die
 * ZAHL ist unantastbar (`flex-shrink-0 whitespace-nowrap` — nie gekürzt); reicht
 * der Platz nicht, kürzt NUR die Einheit mit `…` (`min-w-0 truncate`), kein Umbruch
 * (#243 Gernot). Die Grid-Mindestbreite (`auto-fit minmax`, KpiStrip = 248 px) ist
 * so gewählt, dass Zahl (bis ~7 Stellen) + Icon + Einheit komfortabel inline passen
 * (auch bei vielen Kacheln nicht gequetscht) — die Ellipsis greift fast nie.
 * Optionaler
 * A6-FormelTooltip-Slot (`formel`/`berechnung`/`ergebnis`/`sicht`) — Optik aus dem
 * P3-Tooltip-Kanon (`FormelTooltip`). Ausbau des Herleitungs-Vertrags ist E4.
 *
 * Dokumentierter Sonderfall: `pages/community/KomponentenTab` hält eine eigene
 * Vergleichs-Kachel (community_avg-Delta) AUF dieser Farb-/Größen-Logik.
 */

import Card from './Card'
import FormelTooltip, { SimpleTooltip } from './FormelTooltip'
import BefundVerweis from './BefundVerweis'
import type { BefundVerweis as BefundVerweisDaten } from '../../api/energie_profil'
import { LEER_TOKEN } from '../../lib/einheiten'
import { COLOR_CLASSES, type KomponentenColor } from '../../lib/komponentenStyle'

/** Schriftgrad des Werts der Standard-Kachel (`size` md, Cockpit-KPI-Strip) — exportiert, damit eine große Zahl
 *  außerhalb der Kachel (Hub-Überblick «Auf einen Blick», P-433-2c) denselben Grad trägt statt eines neuen. */
export const KPI_WERT_SCHRIFT = 'text-xl sm:text-2xl'

interface KPICardBasis {
  title: string
  value: string | number
  unit?: string
  subtitle?: string
  icon?: React.ElementType
  /** md/lg: ein eigenes Bild statt des Icons in der Icon-Box (z. B. das Wetter-Symbol) — es trägt seine Farbe selbst. */
  symbol?: React.ReactNode
  /** Datentyp-Farbe. In sm tönt sie den Wert; ohne Angabe bleibt der Wert neutral. In md/lg färbt sie die Icon-Box (Default blau). */
  color?: KomponentenColor
  size?: 'sm' | 'md' | 'lg'
  trend?: 'up' | 'down'
  // A6-Tooltip-Slot (Berechnungsdetails)
  formel?: string
  berechnung?: string
  ergebnis?: string
  sicht?: string
  /** Voraussetzungs-Hinweis bei fehlendem Wert („—"): erklärt im Tooltip, welche
   *  Zuordnung/welcher Sensor fehlt (Gernot 2026-06-24). Nur wirksam ohne `formel`. */
  hinweis?: string
  /** Etwas direkt hinter dem Titel, z. B. ein «i» mit der Herkunft des Werts («Heute steuern», 12.12.2026). Nur md/lg;
   *  ohne Angabe bleibt die Kachel unverändert. Mit Zusatz bricht der Titel um, statt gekürzt zu werden (das «i» bleibt
   *  am letzten Wort). */
  titelZusatz?: React.ReactNode
  /** Die Unterzeile darf umbrechen statt zu kürzen (eine Unterzeile mit mehreren Angaben). Nur md/lg. */
  subtitleUmbruch?: boolean
}

/** Die Kachel als Knopf (`onClick`) **oder** mit Symbol «siehe Daten-Checker» (`verweis`), nie beides: das Symbol ist
 *  selbst ein Sprung in den Daten-Checker und läge sonst im Knopf (ein Sprung im Knopf). Der Typ schließt es aus. */
type KPICardSprung =
  | { onClick?: () => void; verweis?: never }
  | {
      onClick?: never
      /** Symbol «siehe Daten-Checker» neben dem Wert (`BefundVerweis`), wenn ein Befund den fehlenden Wert erklärt —
       *  aus der Antwort, der Client bildet ihn nicht. Neben dem Wert in derselben Zeile; die Kachel wird nicht höher. */
      verweis?: BefundVerweisDaten | null
    }

export type KPICardProps = KPICardBasis & KPICardSprung

export function KPICard({
  title,
  value,
  unit,
  subtitle,
  icon: Icon,
  symbol,
  color,
  size = 'md',
  trend,
  onClick,
  formel,
  berechnung,
  ergebnis,
  sicht,
  hinweis,
  titelZusatz,
  subtitleUmbruch = false,
  verweis,
}: KPICardProps) {
  const formattedValue = typeof value === 'number' ? value.toLocaleString('de-DE') : value

  // ⛔ Steht „—" im Feld, steht im Tooltip KEINE gefüllte Rechnung (Entscheid Gernot
  // 30.09.2026, N-579). Vorher hingen Wert und `berechnung` an verschiedenen
  // Bedingungen: die Autarkie-Kachel zeigte „—" und darunter „(35 − 1) ÷ 35 kWh"
  // ohne Ergebnis — der Leser teilt selbst und kommt auf einen Wert, den eedc
  // bewusst zurückhält, dazu aus einer gekürzten Zahl (verworfener Netzbezug).
  // Die Regel sitzt HIER und nicht an den ~44 Kachel-Definitionen: dort wäre sie
  // 44 Bedingungen, die die nächste neue Kachel wieder bricht.
  // `formel` bleibt — sie nennt die Größe und ergibt keinen Wert.
  const wertFehlt = String(formattedValue).trim() === LEER_TOKEN
  const zeigeBerechnung = wertFehlt ? undefined : berechnung
  const zeigeErgebnis = wertFehlt ? undefined : ergebnis

  const trendMark =
    trend === 'up' ? <span className="ml-1 text-green-500">↑</span>
    : trend === 'down' ? <span className="ml-1 text-red-500">↓</span>
    : null

  // ── Kompaktform (sm): kein Icon-Kasten, der Wert trägt die Farbe ──────────────
  if (size === 'sm') {
    const valueColor = color ? COLOR_CLASSES[color].text : 'text-gray-900 dark:text-white'
    const iconColor = color ? COLOR_CLASSES[color].text : 'text-gray-500 dark:text-gray-400'
    const valueContent = (
      <span className={`text-sm font-semibold ${valueColor} inline-flex items-baseline max-w-full`}>
        <span className="flex-shrink-0 whitespace-nowrap">{formattedValue}{trendMark}</span>
        {unit && <span className="text-xs font-normal text-gray-500 dark:text-gray-400 ml-1 min-w-0 truncate">{unit}</span>}
      </span>
    )
    return (
      <div className="h-full bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 px-3 py-2">
        <div className="flex items-center gap-1.5 text-xs text-gray-500 dark:text-gray-400 mb-0.5">
          {Icon && <Icon className={`h-3.5 w-3.5 ${iconColor} flex-shrink-0`} />}
          <span className="truncate">{title}</span>
        </div>
        <div className={verweis ? 'flex items-center' : undefined}>
          {formel ? (
            <FormelTooltip formel={formel} berechnung={zeigeBerechnung} ergebnis={zeigeErgebnis} sicht={sicht}>
              {valueContent}
            </FormelTooltip>
          ) : hinweis ? (
            <SimpleTooltip text={hinweis}>
              <span className="inline-flex items-baseline border-b border-dotted border-gray-300 dark:border-gray-600 cursor-help">{valueContent}</span>
            </SimpleTooltip>
          ) : (
            valueContent
          )}
          {verweis && <BefundVerweis verweis={verweis} />}
        </div>
        {/* D11-1: Zeile immer rendern (Platzhalter wenn leer) → einheitliche Kartenhöhe,
            auch ohne 3. Zeile (detLAN R11: „ggf. einfach ein Leerzeichen einsetzen"). */}
        <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-0.5 truncate">{subtitle || ' '}</p>
      </div>
    )
  }

  // ── Standard-/Prominent-Kachel (md/lg) mit farbiger Icon-Box ──────────────────
  const colors = COLOR_CLASSES[color ?? 'blue']
  const dims = {
    md: { value: KPI_WERT_SCHRIFT, icon: 'h-5 w-5 sm:h-6 sm:w-6', box: 'p-2 sm:p-3' },
    lg: { value: 'text-2xl sm:text-3xl', icon: 'h-6 w-6 sm:h-7 sm:w-7', box: 'p-3' },
  }[size]

  const valueContent = (
    <span className={`${dims.value} font-bold text-gray-900 dark:text-white inline-flex items-baseline max-w-full`}>
      <span className="flex-shrink-0 whitespace-nowrap">{formattedValue}{trendMark}</span>
      {unit && <span className="text-xs sm:text-sm font-normal text-gray-500 dark:text-gray-400 ml-1 min-w-0 truncate">{unit}</span>}
    </span>
  )

  const inner = (
    <div className="flex items-start justify-between">
      <div className="flex-1 min-w-0">
        {titelZusatz ? (
          // `div` statt `p`: der Zusatz darf einen Tooltip (`div`) tragen.
          <div className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 break-words">
            {title.slice(0, title.lastIndexOf(' ') + 1)}
            <span className="whitespace-nowrap">{title.slice(title.lastIndexOf(' ') + 1)}{titelZusatz}</span>
          </div>
        ) : (
          <p className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 truncate">{title}</p>
        )}
        <div className={`mt-1${verweis ? ' flex items-center' : ''}`}>
          {formel ? (
            <FormelTooltip formel={formel} berechnung={zeigeBerechnung} ergebnis={zeigeErgebnis} sicht={sicht}>
              {valueContent}
            </FormelTooltip>
          ) : hinweis ? (
            <SimpleTooltip text={hinweis}>
              <span className="inline-flex items-baseline border-b border-dotted border-gray-300 dark:border-gray-600 cursor-help">{valueContent}</span>
            </SimpleTooltip>
          ) : (
            valueContent
          )}
          {verweis && <BefundVerweis verweis={verweis} />}
        </div>
        {/* D11-1: Zeile immer rendern (Platzhalter wenn leer) → einheitliche Kartenhöhe. */}
        <p className={`text-xs text-gray-400 dark:text-gray-500 mt-1 ${subtitleUmbruch ? 'break-words' : 'truncate'}`}>{subtitle || ' '}</p>
      </div>
      {(symbol || Icon) && (
        <div className={`${dims.box} rounded-xl ${colors.bg} ml-2 sm:ml-3 flex-shrink-0`}>
          {symbol ?? (Icon && <Icon className={`${dims.icon} ${colors.text}`} />)}
        </div>
      )}
    </div>
  )

  if (onClick) {
    return (
      <button
        onClick={onClick}
        className="text-left w-full h-full rounded-xl transition-shadow hover:shadow-md focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        <Card className="h-full">{inner}</Card>
      </button>
    )
  }
  return <Card className="h-full">{inner}</Card>
}
