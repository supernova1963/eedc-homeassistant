/**
 * Ergebnis nach dem Neustart (Vollbackup S6, Frage 9): der Dialog merkt sich den bestätigten Auftrag und lädt nach dem Neustart
 * *Einstellungen → System → Backup*; die Backup-Seite zeigt das Ergebnis dieses Auftrags **einmal** als Dialog und vergisst ihn.
 * Gespeichert über `lib/browserSpeicher.ts` (der Speicher kann fehlen — dann zeigt nur der Kasten «Letztes Zurückspielen»).
 */
import { entferneSpeicher, liesSpeicher, schreibeSpeicher } from '../../lib/browserSpeicher'

export const SCHLUESSEL = 'eedc-vollbackup-auftrag'
export const BACKUP_SEITE = '#/einstellungen/system?block=backup'

export function merkeAuftrag(auftrag: string): void {
  schreibeSpeicher(SCHLUESSEL, auftrag)
}

/** Der gemerkte Auftrag — und vergessen (einmal zeigen). */
export function nimmAuftrag(): string | null {
  const a = liesSpeicher(SCHLUESSEL)
  if (a !== null) entferneSpeicher(SCHLUESSEL)
  return a
}

/** Nach dem Neustart: die Backup-Seite neu laden (HashRouter — der Pfad steht hinter `#`). */
export function zurBackupSeite(): void {
  window.location.hash = BACKUP_SEITE
  window.location.reload()
}
