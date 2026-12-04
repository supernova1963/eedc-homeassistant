import { forwardRef, InputHTMLAttributes } from 'react'

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
  hint?: string
  /**
   * Warn-Zustand (amber-Rand) — für Plausibilitäts-WARNUNGEN unterhalb der
   * Fehler-Schwelle (F3-Status-Achse: warnung ≠ error). Die Warn-MELDUNG
   * rendert der Aufrufer (z. B. Liste mehrerer Warnungen); `error` gewinnt.
   */
  warnung?: boolean
  /**
   * Zusatz-Klassen für das Label — v. a. `md:min-h-[2.5rem]` in mehrspaltigen
   * Feld-Zeilen ohne Subgrid, damit ein umbrechendes Label die Ausrichtung nicht
   * bricht (D17-7). In dichten Rastern besser `denseRow` (per-Zeile automatisch).
   */
  labelClassName?: string
  /**
   * Dichte Raster-Zeile: Label + Feld als 2-Zeilen-**Subgrid** (`row-span-2`),
   * sodass die Label-Höhe sich PRO Raster-Zeile automatisch einstellt — einzeilig,
   * wenn alle Labels der Zeile kurz sind, zweizeilig nur dort, wo ein Titel umbricht
   * (D17-7, kein globales `min-h`). Voraussetzung: Eltern-Grid mit subgrid-fähigen
   * Zeilen (`grid-rows-subgrid`-tauglich). Hint wandert in den `title`-Tooltip.
   */
  denseRow?: boolean
  /**
   * **SoT für Such- und Filterfelder** — Felder, die eine Liste verengen, statt
   * Anwenderdaten zu erfassen (Einstellungen-Suche, Sensor-Picker, Protokoll-Filter).
   *
   * Setzt den Autofill-Riegel `autoComplete="off"`. Der Grund ist kein Komfort,
   * sondern eine Sackgasse: Ein vom Browser eingesetzter Begriff steht in einem
   * Filterfeld genauso da wie ein getippter — die Liste darunter ist leer, und die
   * Sicht ist von einem Defekt nicht mehr zu unterscheiden. Radiocarbonat (simon42
   * T89667 #316/#319) hielt die Einstellungen deshalb für kaputt und musste Autofill
   * am Ende **im Browser** abschalten; sein Firefox füllte „frank" nach **jedem**
   * Löschen sofort nach, der eigene ✕-Knopf löst seinen Fall also nicht.
   *
   * ⚠ Der Riegel allein reicht nicht: `autocomplete="off"` gilt für Formular-
   * Vorschläge, nicht für gespeicherte **Zugangsdaten** — die setzt Firefox trotzdem
   * ein, sobald auf der Seite ein Passwortfeld steht, und zwar den Benutzernamen in
   * das Textfeld davor (hier: die Suche). Zwei Melder (Radiocarbonat #316/#319,
   * JayJayX #481). Der Riegel gegen diesen Weg sitzt deshalb am **Passwortfeld**:
   * `type="password"` trägt im SoT den Standard `new-password` (siehe unten). Das
   * Verhalten einzelner Browser ist von uns nicht gemessen, das Attribut ist das
   * standardkonforme Mittel, keine Garantie. Vendor-Attribute einzelner
   * Passwortmanager stehen bewusst nicht hier: nicht geprüft, also nicht behauptet.
   *
   * Ein ausdrückliches `autoComplete` des Aufrufers gewinnt — der SoT setzt den
   * Standard, er nimmt die Entscheidung nicht weg.
   */
  suchfeld?: boolean
}

// Feld-Basisklassen (ohne Rahmenfarbe — die hängt am Fehlerzustand).
const FELD_KLASSEN =
  "w-full px-3 py-2 rounded-lg border min-h-[42px] bg-white dark:bg-gray-800 " +
  "text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 " +
  "focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent " +
  "disabled:bg-gray-100 dark:disabled:bg-gray-700 disabled:cursor-not-allowed " +
  "[&[type='date']]:text-left [&::-webkit-datetime-edit]:text-left"

/**
 * Standard-`autocomplete` des SoT (ein ausdrückliches `autoComplete` des Aufrufers gewinnt).
 *
 * - Such-/Filterfeld → `off` (siehe `suchfeld`).
 * - Passwortfeld → `new-password`: eedc läuft im HA-Ingress unter der Adresse von Home
 *   Assistant; ohne diese Kennzeichnung setzt der Login-Manager des Browsers die dort
 *   gespeicherten HA-Zugangsdaten ein — das Passwort ins Feld (PIN, Broker-Passwort,
 *   Token) und den Benutzernamen ins Textfeld davor, in den Einstellungen die Suche
 *   (JayJayX, simon42 T89667 #481). Die Regel gilt der Kategorie «Passwortfeld», nicht
 *   einem einzelnen Formular.
 * - Keine Ausnahme mehr: auch der Entsperr-Dialog (`SperreContext`) folgt dem Standard
 *   (Gernot 4.12.2026, in Firefox gemessen). Ein Feld kann `autoComplete` weiter selbst setzen.
 */
function standardAutoComplete(suchfeld: boolean, typ: string | undefined): string | undefined {
  if (suchfeld) return 'off'
  if (typ === 'password') return 'new-password'
  return undefined
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className = '', label, error, hint, warnung = false, labelClassName = '', denseRow = false, suchfeld = false, id, ...props }, ref) => {
    const inputId = id || props.name
    const feldKlassen = `${FELD_KLASSEN} ${error ? 'border-red-500' : warnung ? 'border-amber-300 dark:border-amber-700' : 'border-gray-300 dark:border-gray-600'} ${className}`

    const feld = (
      <input
        ref={ref}
        id={inputId}
        // Vor dem Spread: der SoT setzt den Standard, ein ausdrückliches
        // `autoComplete` des Aufrufers überschreibt ihn.
        autoComplete={standardAutoComplete(suchfeld, props.type)}
        {...props}
        className={feldKlassen}
        title={denseRow ? (hint ?? props.title) : props.title}
      />
    )

    const marker = props.required && <span className="text-red-500 ml-1">*</span>

    if (denseRow) {
      // Label sitzt am unteren Rand seiner (per Subgrid pro Zeile bemessenen) Spur,
      // damit kurze Labels direkt über dem Feld stehen und nicht „schweben".
      return (
        <div className="grid grid-rows-subgrid row-span-2 gap-y-1">
          {label && (
            <label htmlFor={inputId} className={`self-end block text-sm font-medium text-gray-700 dark:text-gray-300 ${labelClassName}`}>
              {label}
              {marker}
            </label>
          )}
          {feld}
        </div>
      )
    }

    return (
      <div className="w-full">
        {label && (
          <label htmlFor={inputId} className={`block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1 ${labelClassName}`}>
            {label}
            {marker}
          </label>
        )}
        {feld}
        {hint && !error && (
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{hint}</p>
        )}
        {error && (
          <p className="mt-1 text-xs text-red-500">{error}</p>
        )}
      </div>
    )
  }
)

Input.displayName = 'Input'

export default Input
