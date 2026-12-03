import { RefreshCw } from 'lucide-react'
import Button from '../components/ui/Button'
import { aktualisieren } from '../api/vorhalten'

/**
 * ReloadButton — DER „Aktualisieren"-Baustein der v4-Sicht-Köpfe (B15, R3b S1
 * 2026-07-05). Löst vier wörtlich kopierte, handgebaute Reload-Chips ab
 * (TagRahmen/MonatRahmen/JahrRahmen/CockpitAussichtV4): sitzt auf `ui/Button`
 * ghost+sm+`loading` (eingebauter Loader2-Spinner statt Hand-Spinner, 36-px-
 * Kontroll-Höhe statt py-1-Improvisation). RefreshCw nur bei `!loading` rendern
 * (sonst Doppel-Icon neben dem Spinner); Icon `max-sm:hidden` gemäß D14-14.
 *
 * Ladezeiten Stufe 2 (3.12.2026): «Aktualisieren» rechnet **die ganze Sicht frisch** — der Knopf selbst öffnet einen
 * Aktualisieren-Durchgang (`api/vorhalten.ts::aktualisieren`): jede eingehängte `useApiData`-Abfrage lädt neu (auch die
 * Blöcke, die nicht am Hauptabruf hängen), dazu `onClick`, und jeder sichteigene Abruf bis zum Ende des Durchgangs kommt
 * nicht aus der Ablage der vorgehaltenen Antworten. Hier und nicht an jeder Sicht: ein neuer Knopf kann es nicht vergessen
 * (Nachmessung A6: Cockpit → Aussicht rechnete nicht neu; Lab rc58: Cockpit → Monat holte 2 von 7 Abrufen neu).
 */
export function ReloadButton({
  onClick, loading, disabled, label = 'Aktualisieren',
}: {
  onClick: () => unknown
  loading: boolean
  disabled?: boolean
  label?: string
}) {
  return (
    <Button variant="ghost" size="sm" loading={loading} disabled={disabled} onClick={() => { void aktualisieren(onClick) }}>
      {!loading && <RefreshCw className="h-4 w-4 mr-1.5 max-sm:hidden" />}
      {label}
    </Button>
  )
}
