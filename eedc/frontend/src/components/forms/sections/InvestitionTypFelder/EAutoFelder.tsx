import { useState } from 'react'
import { FormSection, Input, Alert, Select, Button } from '../../../ui'
import { SchalterZeile } from '../SchalterZeile'
import type { TypFelderProps } from './types'
import { investitionenApi } from '../../../../api'
import {
  FAHRZEUGART_OPTIONEN, PARAM_E_AUTO_DEFAULTS, istGastfahrzeug, istPlugInHybrid,
} from '../../../../lib/investitionParameter'

/**
 * E-Auto (E-15, E-16, E-19 — Stufe 2b): die Auswahl «Fahrzeugart» steuert, welche Felder es gibt.
 * Elektroauto wie bisher; Plug-in-Hybrid ohne Schätzung (keine Liter, kein Fahranteil — die km sind die
 * elektrisch gefahrenen); Gastfahrzeug nur mit der geladenen Energie (keine km, kein Vergleich, kein Dienstwagen,
 * keine Kosten — die Kostenfelder blendet die Shell `InvestitionForm` aus).
 */
export function EAutoFelder({
  paramData, onInputChange, setParam, investitionId, kmBestaetigungOffen, onKmBestaetigt,
}: TypFelderProps) {
  const gast = istGastfahrzeug(paramData)
  const hybrid = istPlugInHybrid(paramData)

  const waehleFahrzeugart = (wert: string) => {
    setParam('fahrzeugart', wert)
    if (wert === 'gastfahrzeug') setParam('ist_dienstlich', false)
    // Beim Anlegen steht die Vorgabe der Jahresfahrleistung im Feld; beim Hybrid meint das Feld die elektrisch
    // gefahrenen km, und leer heißt «keine Prognose» — die Vorgabe wäre dort eine geratene Zahl.
    if (wert === 'plug_in_hybrid' && investitionId === undefined
        && paramData.jahresfahrleistung_km === String(PARAM_E_AUTO_DEFAULTS.jahresfahrleistung_km)) {
      setParam('jahresfahrleistung_km', '')
    }
  }

  return (
    <>
      <FormSection title="E-Auto">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
          <Select
            label="Fahrzeugart"
            name="param_fahrzeugart"
            value={(paramData.fahrzeugart as string) || 'elektroauto'}
            onChange={(e) => waehleFahrzeugart(e.target.value)}
            options={FAHRZEUGART_OPTIONEN.map((o) => ({ value: o.value, label: o.label }))}
            hint={gast
              ? 'Ein fremdes Fahrzeug, das an deiner Wallbox lädt – etwa das eines Besuchers.'
              : hybrid
                ? 'eedc schätzt beim Plug-in-Hybrid nichts: es zählen die elektrisch gefahrenen Kilometer.'
                : undefined}
          />
          <Input
            label="Batteriekapazität (kWh)"
            name="param_batteriekapazitaet_kwh"
            type="number" step="any" min="0"
            value={paramData.batteriekapazitaet_kwh as string}
            onChange={onInputChange}
          />
          {!gast && (
            <>
              <Input
                label="Verbrauch (kWh/100km)"
                name="param_verbrauch_kwh_100km"
                type="number" step="any" min="0"
                value={paramData.verbrauch_kwh_100km as string}
                onChange={onInputChange}
              />
              <Input
                label="Jahresfahrleistung (km)"
                name="param_jahresfahrleistung_km"
                type="number" step="any" min="0"
                value={paramData.jahresfahrleistung_km as string}
                onChange={onInputChange}
                hint={hybrid ? 'Elektrisch gefahrene Kilometer im Jahr; leer = keine Prognose.' : undefined}
              />
              <Input
                label="PV-Ladeanteil (%)"
                name="param_pv_ladeanteil_prozent"
                type="number" step="1" min="0" max="100"
                value={paramData.pv_ladeanteil_prozent as string}
                onChange={onInputChange}
                // N-572: das Feld ist bewusst NICHT vorbelegt — leer ist eine
                // Aussage (N-188: gepflegt → gemessen → 60 %), kein fehlender Wert.
                placeholder="gemessen, sonst 60"
                hint="Anteil der Ladung aus PV-Strom. Leer lassen: eedc nimmt den gemessenen Anteil aus deinen Monatsdaten, ohne Messung 60 %."
              />
            </>
          )}
          {/* P-433-2b K2a (K2-4): ein Name, keine Zahl — `InvestitionForm` speichert ihn als Text (`textFelder`). */}
          <Input
            label="Kennung in der Steuerung (evcc vehicleName, openWB Fahrzeug)"
            name="param_kennung_in_steuerung"
            type="text"
            maxLength={80}
            value={(paramData.kennung_in_steuerung as string) ?? ''}
            onChange={onInputChange}
            hint="Optional: der Name, unter dem deine Wallbox-Steuerung dieses Auto meldet. Dann sagt die Wallbox-Karte im Komponenten-Hub, welches Auto gerade angeschlossen ist — auch bei mehreren Wallboxen. Groß-/Kleinschreibung ist egal."
          />
        </div>
        {gast && (
          <Alert type="info" className="mt-4">
            Beim Gastfahrzeug zählt nur die geladene Energie: die Zahl, die Wallbox oder evcc ihm an „Heim: gesamt“
            zuordnen, steht in den Auswertungen als „Gastfahrzeuge“ neben der Heimladung deiner eigenen Autos —
            ohne Kilometer, Ersparnis, Kosten und Prognose.
          </Alert>
        )}
        {hybrid && kmBestaetigungOffen && investitionId !== undefined && (
          <KmBestaetigen investitionId={investitionId} onKmBestaetigt={onKmBestaetigt} />
        )}
      </FormSection>

      {!gast && (
        <FormSection variant="erweitert" title="Vergleich & Betrieb (ROI)">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
            <Input
              label="Verbrenner-Verbrauch (L/100km)"
              name="param_vergleich_verbrauch_l_100km"
              type="number" step="any" min="0"
              value={paramData.vergleich_verbrauch_l_100km as string}
              onChange={onInputChange}
              hint="Verbrauch des alternativen Verbrenners"
            />
            <Input
              label="Benzinpreis (€/L)"
              name="param_benzinpreis_euro"
              type="number" step="0.01" min="0"
              value={paramData.benzinpreis_euro as string}
              onChange={onInputChange}
              // N-572: bewusst NICHT vorbelegt — ein eingetragener Preis hat
              // Vorrang vor dem Kraftstoffpreis der Monatsdaten und friert ihn ein.
              placeholder="Monatspreis, sonst 1,65"
              hint="Benzin-/Diesel-Preis je Liter. Leer lassen: eedc nimmt den Kraftstoffpreis aus deinen Monatsdaten (EU-Monatswert), ohne ihn 1,65 €."
            />
          </div>
        </FormSection>
      )}

      <FormSection variant="erweitert" title="V2H und Dienstwagen">
        <div className="space-y-3">
          <SchalterZeile
            checked={paramData.v2h_faehig as boolean}
            onChange={(an) => setParam('v2h_faehig', an)}
            label="V2H-fähig (Vehicle-to-Home)"
          />
          {paramData.v2h_faehig && (
            <Input
              label="V2H Entladeleistung (kW)"
              name="param_v2h_entladeleistung_kw"
              type="number" step="any" min="0"
              value={paramData.v2h_entladeleistung_kw as string}
              onChange={onInputChange}
            />
          )}
          {!gast && (
            <SchalterZeile
              checked={paramData.ist_dienstlich as boolean}
              onChange={(an) => setParam('ist_dienstlich', an)}
              label="Dienstwagen (keine Ersparnis gegen Benzin, im ROI „nicht bewertet“)"
            />
          )}
          {!gast && paramData.ist_dienstlich && (
            <Alert type="warning">
              Die Kraftstoffersparnis geht an den Arbeitgeber: in Auswertungen → ROI ist der Dienstwagen „nicht
              bewertet“, seine Kosten bleiben im Kapitaleinsatz. Gerechnet werden die AG-Erstattung
              (als „Sonstiger Ertrag" im Monatsabschluss erfassen) und ihr Gegenposten — der dienstlich
              geladene Strom wird als Ausgabe gegengerechnet, Netzanteil zum Wallbox-Tarif, PV-Anteil
              zum Netzbezugspreis. Ihre Energiebilanz (Eigenverbrauch, Autarkie) bleibt davon unberührt.
            </Alert>
          )}
        </div>
      </FormSection>
    </>
  )
}

/**
 * E-19 Satz 4: ein bestehender Plug-in-Hybrid (Start-Umstellung, `km_bestaetigt_ab = "offen"`) — seine bisherigen
 * Kilometer stammen vom Gesamt-Kilometerstand und zählen nicht, bis der Anwender sie bestätigt.
 */
function KmBestaetigen({ investitionId, onKmBestaetigt }: { investitionId: number; onKmBestaetigt?: () => void }) {
  const [laeuft, setLaeuft] = useState(false)
  const [fehler, setFehler] = useState<string | null>(null)
  const bestaetigen = async () => {
    setLaeuft(true)
    setFehler(null)
    try {
      await investitionenApi.kmBestaetigen(investitionId)
      onKmBestaetigt?.()
    } catch (e) {
      setFehler(e instanceof Error ? e.message : 'Bestätigen fehlgeschlagen')
    } finally {
      setLaeuft(false)
    }
  }
  return (
    <div className="mt-4" data-feld="km_bestaetigt_ab">
      <Alert type="warning" title="Kilometer zählen noch nicht">
        <p>
          Die bisherigen Kilometer dieses Plug-in-Hybrids stammen vom Gesamt-Kilometerstand und zählen nicht:
          keine Ersparnis, kein Verbrauch je 100 km. Prüfe zuerst die Kilometer-Zuordnung — sie darf nur die
          elektrisch gefahrenen Kilometer zählen — und die Jahresfahrleistung. Mit „Kilometer bestätigen“ zählen
          die Kilometer ab dem laufenden Monat.
        </p>
        <div className="mt-2">
          <Button type="button" variant="secondary" onClick={bestaetigen} disabled={laeuft}>
            Kilometer bestätigen
          </Button>
        </div>
        {fehler && <p className="mt-2">{fehler}</p>}
      </Alert>
    </div>
  )
}
