/**
 * AssistenzFeld — ein Zähler-/Preis-Feld mit Erfassungs-Assistenz (Monatsabschluss-V4).
 *
 * Über der SoT-`Input`: (a) Zustands-Badge (gemessen/geschätzt/fehlt/weicht-ab,
 * §4.1), (b) Alternativen nur auf Wunsch (▾ „andere Quelle"), (c) „weicht ab"-
 * Hinweis mit bewusster Übernahme, (d) Plausibilitäts-Warnungen. Ersetzt die
 * frühere Wizard-Mechanik (Placeholder „Vorschlag", Übernehmen-Knopf, 3-Chip-
 * Reihe, P5) durch „vor-ausgefüllt, du prüfst nur die Ausreißer".
 *
 * Prefill selbst macht die Form (Lücken füllen, R1/R2) — dieses Feld VISUALISIERT
 * nur den Zustand des aktuellen Werts und bietet Alternativen an.
 *
 * N-843 (Gernot 7.12.2026, „Weg 1"): ein nicht gemessener Vorschlag kommt nicht ins Feld. Das leere Feld zeigt den
 * besten Vorschlag als Platzhalter („Vorschlag: 180,7"), seine Quelle in der Zeile darunter („Quelle: Vormonat") und
 * bietet „andere Quelle" an — auch an einem ruhigen (optionalen) Feld; erst das Auswählen übernimmt den Wert.
 *
 * Design-Hinweis: die Klick-Affordanzen (▾ „andere Quelle", „Sensorwert übernehmen",
 * „✓ passt", Alternativ-Chips) sind schlanke 11-px-Inline-Disclosures (Konzept §4.1:
 * „aufklappbares ▾", NICHT die entfernte Chip-Button-Reihe von P5). Der volle SoT-
 * `Button` erzwingt min-h-36px und wäre pro Feld zu schwer → sie nutzen den schlanken
 * SoT-Baustein {@link InlineAktion} (eine Komponenten-Klasse für die Inline-Gattung).
 */

import { useState } from 'react'
import { ChevronDown, Check } from 'lucide-react'
import type { FeldStatus } from '../../api/monatsabschluss'
import { getQuelleLabel } from '../monatsabschluss/helpers'
import { ermittleZustand, besterVorschlag, gleichWieVorschlag, passenderVorschlag } from '../../lib/erfassungZustand'
import { fmtZahl } from '../../lib/einheiten'
import { STATUS_TEXT_CLASS } from '../../lib/colors'
import { Input, ErfassungZustandBadge, InlineAktion } from '../ui'

interface AssistenzFeldProps {
  label: string
  name: string
  value: string
  onChange: (value: string) => void
  feldStatus?: FeldStatus
  step?: string
  min?: string
  placeholder?: string
  hint?: string
  required?: boolean
  error?: string
  onBlur?: () => void
  /** Wrapper-Ref (Pflichtfeld-Scroll-Ziel der Form). */
  containerRef?: (el: HTMLDivElement | null) => void
  /** Nutzer hat die Schätzung bewusst bestätigt (✓ passt) → geprüft statt geschätzt. */
  bestaetigt?: boolean
  /** „✓ passt"-Klick: die aktuelle Schätzung als geprüft markieren. */
  onBestaetigen?: () => void
  /** Nur bei Aufmerksamkeit (geschätzt/weicht-ab/offen) Badge+Aktionen zeigen —
   *  ruhige Felder (gemessen/geprüft/optional) bleiben leer (dichtes Inv-Raster). */
  nurBeiAufmerksamkeit?: boolean
}

/** Ein Vorschlagswert in deutscher Schreibweise mit seinen eigenen Nachkommastellen (höchstens drei) — Platzhalter und
 *  Auswahl zeigen dieselbe Zahl. */
const vorschlagZahl = (w: number): string => fmtZahl(w, Math.min((String(w).split('.')[1] ?? '').length, 3))

const WARN_KLASSE: Record<string, string> = {
  error: STATUS_TEXT_CLASS.kritisch,
  warning: STATUS_TEXT_CLASS.warnung,
  info: STATUS_TEXT_CLASS.info,
}

export default function AssistenzFeld({
  label, name, value, onChange, feldStatus,
  step = '0.01', min, placeholder, hint, required, error, onBlur, containerRef, bestaetigt, onBestaetigen,
  nurBeiAufmerksamkeit = false,
}: AssistenzFeldProps) {
  const [zeigeAlternativen, setZeigeAlternativen] = useState(false)
  const erg = ermittleZustand(value ?? '', feldStatus, bestaetigt)
  const best = besterVorschlag(feldStatus?.vorschlaege)
  const hatWert = (value ?? '').trim() !== ''

  // Bewusst behaltene Sensor-Abweichung (PN 90128): geprüft, aber die Differenz
  // bleibt sichtbar — grün statt orange, ohne den Hinweis wegzunehmen.
  const behalten = erg.zustand === 'geprueft' && !!erg.weichtAb

  // Ruhige Zustände (fertig/optional) → im „nur bei Aufmerksamkeit"-Modus kein
  // Badge. Eine behaltene Abweichung ist NICHT ruhig: sie mahnt zwar nicht mehr,
  // muss aber lesbar bleiben — sonst wäre die Bestätigung ein Wegklicken.
  const istRuhig = !behalten
    && (erg.zustand === 'gemessen' || erg.zustand === 'geprueft' || erg.zustand === 'optional')
  const zeigeZustand = !!feldStatus && !error && (!nurBeiAufmerksamkeit || !istRuhig)
  // N-843: ein leeres Feld mit Vorschlägen bietet sie immer an — auch an einem ruhigen Feld und neben der Meldung
  // «Pflichtfeld» —, sonst wäre ein nicht gemessener Vorschlag dort nicht erreichbar.
  const angebot = !hatWert && (feldStatus?.vorschlaege?.length ?? 0) > 0

  // Quell-Zusatz am Badge: geschätzt → Quelle nennen; behaltene Abweichung sagt
  // das am Badge; geprüft sonst nur „(manuell)" wenn von Hand.
  const quelleLabel =
    erg.zustand === 'geschaetzt'
      ? getQuelleLabel(erg.quelle ?? '')
      : behalten
        ? 'weicht vom Sensor ab'
        : (erg.zustand === 'geprueft' && (erg.quelle === 'manuell' || erg.quelle === 'manual'))
          ? 'manuell'
          : undefined

  // Alternativen = alle Vorschläge außer dem aktuell übernommenen Wert. „Bereits
  // übernommen" gilt mit der Genauigkeit des Vorschlags (PN 90128) — sonst böte
  // ein 1-stelliger Sensorvorschlag 2,3 sich neben dem Wert 2,33 als Alternative an.
  const alternativen = (feldStatus?.vorschlaege ?? []).filter(
    (v) => !(hatWert && gleichWieVorschlag(parseFloat(value), v.wert)),
  )

  // Placeholder: liegt ein bester Vorschlag vor, seine Zahl zeigen (falls Feld leer, N-843); seine Quelle steht in der
  // Zeile darunter („Quelle: Vormonat"), damit auch ein schmales Feld im Geräte-Raster nichts abschneidet.
  const platzhalter = best ? `Vorschlag: ${vorschlagZahl(best.wert)}` : placeholder
  const zeigeQuelle = !hatWert && !!best

  // Ein vorbelegter gerechneter Vorschlag (Quelle `berechnung` mit Kennzeichen `vorgabe`, N-843) heißt „berechnet" —
  // Zustand und Farbe bleiben „gemessen" (zählt fertig), der Tooltip sagt, woraus gerechnet ist.
  const berechnet = erg.zustand === 'gemessen' && erg.quelle === 'berechnung'
  const berechnetAus = berechnet && hatWert ? passenderVorschlag(parseFloat(value), feldStatus?.vorschlaege)?.beschreibung : undefined

  return (
    <div
      ref={containerRef}
      data-feld={name}
      data-erfassung-offen={erg.zustand === 'fehlt' ? 'true' : undefined}
    >
      <Input
        label={label}
        name={name}
        type="number"
        step={step}
        min={min}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
        placeholder={platzhalter}
        required={required}
        error={error}
        hint={hint}
        warnung={(feldStatus?.warnungen?.length ?? 0) > 0 && !error}
      />

      {/* Zustands-Zeile (bei Aufmerksamkeit bzw. immer, je nach Modus) */}
      {(zeigeZustand || angebot) && (
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
          {zeigeZustand && (
            <span title={berechnetAus}>
              <ErfassungZustandBadge zustand={erg.zustand} quelleLabel={quelleLabel} label={berechnet ? 'berechnet' : undefined} />
            </span>
          )}
          {zeigeQuelle && (
            <span className="text-[11px] text-gray-500 dark:text-gray-400" title={best!.beschreibung}>
              Quelle: {getQuelleLabel(best!.quelle)}
            </span>
          )}
          {/* „✓ passt": eine Schätzung bewusst als geprüft bestätigen (ohne Wertänderung). */}
          {erg.zustand === 'geschaetzt' && onBestaetigen && (
            <InlineAktion ton="bestaetigen" onClick={onBestaetigen}>
              <Check className="w-3 h-3" /> passt
            </InlineAktion>
          )}
          {alternativen.length > 0 && (
            <InlineAktion
              ton="neutral"
              ariaExpanded={zeigeAlternativen}
              onClick={() => setZeigeAlternativen((v) => !v)}
            >
              andere Quelle
              <ChevronDown className={`w-3 h-3 transition-transform ${zeigeAlternativen ? 'rotate-180' : ''}`} />
            </InlineAktion>
          )}
        </div>
      )}

      {/* „Weicht ab": Sensor meldet X, gespeichert Y — bewusst entscheiden (§4.1):
          Sensorwert übernehmen (→ gemessen) ODER gespeicherten behalten (→ geprüft).
          Nach dem Behalten (PN 90128) bleibt die Zeile stehen, wird aber leise:
          keine Warnfarbe, kein „behalten"-Knopf mehr — der Rückweg über
          „Sensorwert übernehmen" bleibt offen. */}
      {erg.weichtAb && (
        <div
          className={`mt-1 flex flex-wrap items-center gap-2 text-[11px] ${
            behalten
              ? 'text-gray-500 dark:text-gray-400'
              : 'text-orange-600 dark:text-orange-400'
          }`}
        >
          <span>
            Sensor meldet {erg.weichtAb.sensorWert} · gespeichert {erg.weichtAb.gespeichert}
            {behalten && ' · von dir behalten'}
          </span>
          <InlineAktion
            ton={behalten ? 'neutral' : 'warnung'}
            unterstrichen
            onClick={() => onChange(String(erg.weichtAb!.sensorWert))}
          >
            Sensorwert übernehmen
          </InlineAktion>
          {!behalten && onBestaetigen && (
            <InlineAktion ton="bestaetigen" onClick={onBestaetigen}>
              <Check className="w-3 h-3" /> gespeicherten behalten
            </InlineAktion>
          )}
        </div>
      )}

      {/* Alternativen (nur auf Wunsch aufgeklappt) */}
      {zeigeAlternativen && alternativen.length > 0 && (
        <div className="mt-1 flex flex-wrap gap-1.5">
          {alternativen.map((v, i) => (
            <InlineAktion
              key={i}
              variant="chip"
              title={v.beschreibung}
              onClick={() => { onChange(String(v.wert)); setZeigeAlternativen(false) }}
            >
              {vorschlagZahl(v.wert)} <span className="text-gray-400 dark:text-gray-500">({getQuelleLabel(v.quelle)})</span>
            </InlineAktion>
          ))}
        </div>
      )}

      {/* Plausibilitäts-Warnungen (Backend) */}
      {!error && (feldStatus?.warnungen?.length ?? 0) > 0 && (
        <div className="mt-1 space-y-0.5">
          {feldStatus!.warnungen.map((w, i) => (
            <p key={i} className={`text-[11px] ${WARN_KLASSE[w.schwere] ?? STATUS_TEXT_CLASS.info}`}>{w.meldung}</p>
          ))}
        </div>
      )}
    </div>
  )
}
