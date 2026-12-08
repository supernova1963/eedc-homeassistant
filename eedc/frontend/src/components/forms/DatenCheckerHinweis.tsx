/**
 * DatenCheckerHinweis — Hinweis im Monatsabschluss-Formular, wenn der Daten-Checker außerhalb des Monats des Formulars
 * Befunde der Schwere «Fehler» führt (N-847, Entscheide Gernot 8.12.2026: «Nicht mehr, aber auch nicht weniger»; Fehler,
 * deren Sprungziel genau dieser Monat ist, zählen nicht — etwa «MM/JJJJ fehlt» des Monats, den man gerade abschließt).
 *
 * Quelle ist dieselbe wie die Status-Leiste (`v4/status/useGlobalStatus.ts`, Befunde `datencheckErgebnisse` derselben
 * Antwort wie `datencheck`): gelesen wird nur der Context der einen fetchenden Instanz — kein eigener Checker-Lauf, kein
 * neues Backend-Feld, keine Liste von Codes. Der Monat eines Befunds ist sein Sprungziel `ziel.params.erfassen`
 * («JJJJ-MM», `daten_checker/ziele.py::ziel_monat`). Ohne Provider (Mount außerhalb der Shell), solange die Befunde noch
 * nicht da sind, für eine andere Anlage als die des Formulars und ohne solche Fehler erscheint nichts. Warnungen und
 * Hinweise lösen ihn nicht aus. Speichern wird nie verhindert und nie rückgefragt.
 */
import { useContext } from 'react'
import { Link } from 'react-router-dom'
import Alert from '../ui/Alert'
import { GlobalStatusContext } from '../../v4/status/useGlobalStatus'
import { zielPfad } from '../../lib/zielPfad'

/** Link-Text auf die Daten-Checker-Seite. */
export const LINK_DATEN_CHECKER_OEFFNEN = 'Daten-Checker öffnen'

/** Wortlaut des Hinweises (von Gernot abgenommen, 8.12.2026). */
export function datenCheckerHinweisText(fehler: number): string {
  return `Der Daten-Checker meldet außerhalb dieses Monats ${fehler} Fehler. Sie können die Werte betreffen, die eedc hier `
    + 'vorschlägt – kläre sie am besten zuerst im Daten-Checker. Du kannst den Monat trotzdem abschließen: Was du hier '
    + 'einträgst und speicherst, gilt.'
}

interface Props { anlageId: number; jahr: number; monat: number }

export default function DatenCheckerHinweis({ anlageId, jahr, monat }: Props) {
  const status = useContext(GlobalStatusContext)
  const eigener = `${jahr}-${String(monat).padStart(2, '0')}`
  const befunde = status && status.anlageId === anlageId ? status.datencheckErgebnisse ?? [] : []
  const fehler = befunde.filter((e) => e.schwere === 'error' && e.ziel?.params?.erfassen !== eigener).length
  if (fehler <= 0) return null
  const pfad = zielPfad({ bereich: 'daten', block: 'datenchecker', params: {} }) as string
  return (
    <Alert type="warning">
      {datenCheckerHinweisText(fehler)}{' '}
      <Link to={pfad} className="underline hover:opacity-80">{LINK_DATEN_CHECKER_OEFFNEN}</Link>
    </Alert>
  )
}
