/**
 * Herunterladen einer bereitgestellten Vollbackup-Datei (Vollbackup S6) — derselbe Weg wie beim Diagnose-Paket
 * (`components/datenchecker/DiagnosePaketDialog.tsx`, Entscheid Master nach S0, 15.11.2026):
 * - außerhalb von Home Assistant und **im HA-Rahmen auf iPhone/iPad** über `downloadFile` (fetch + Blob);
 * - **im HA-Rahmen sonst** (Desktop, Android) erst ein Prüfabruf, dann `window.location.assign` — die Route sendet
 *   `Content-Disposition: attachment`; das Ende erkennt der Client am Zähler der vollständigen Auslieferungen (höchstens 90 s).
 */
import { downloadFile, istAppleMobil, istImHaRahmen } from '../../lib/download'
import { herunterladenPruefen, herunterladenUrl, type VollbackupSchluessel } from '../../api/vollbackup'

/** Ausgang: fertig · ohne Signal im Hintergrund · Marke nicht (mehr) bereit · still (abgebrochen). */
export type DownloadEnde = 'fertig' | 'hintergrund' | 'abgelaufen' | 'still'

export const ABFRAGE_MS = 1500
export const WARTEZEIT_MS = 90_000

function warten(ms: number, signal: AbortSignal): Promise<boolean> {
  return new Promise((resolve) => {
    if (signal.aborted) { resolve(false); return }
    const abbrechen = () => { clearTimeout(uhr); resolve(false) }
    const uhr = setTimeout(() => { signal.removeEventListener('abort', abbrechen); resolve(true) }, ms)
    signal.addEventListener('abort', abbrechen, { once: true })
  })
}

async function aufAbschlussWarten(schluessel: VollbackupSchluessel, marke: string, vorher: number,
                                  signal: AbortSignal): Promise<DownloadEnde> {
  const bis = Date.now() + WARTEZEIT_MS
  while (Date.now() < bis) {
    if (!(await warten(ABFRAGE_MS, signal))) return 'still'
    let stand: number | null
    try {
      stand = await herunterladenPruefen(schluessel, marke)
    } catch {
      continue
    }
    if (signal.aborted || stand === null) return 'still'
    if (stand > vorher) return 'fertig'
  }
  return 'hintergrund'
}

/** Löst den Download aus und wartet auf sein Ende. */
export async function vollbackupHerunterladen(schluessel: VollbackupSchluessel, marke: string, dateiname: string,
                                              signal: AbortSignal): Promise<DownloadEnde> {
  const url = herunterladenUrl(schluessel, marke)
  if (!istImHaRahmen() || istAppleMobil()) {
    await downloadFile(url, dateiname)
    return 'fertig'
  }
  const vorher = await herunterladenPruefen(schluessel, marke)
  if (vorher === null) return 'abgelaufen'
  window.location.assign(url)
  return aufAbschlussWarten(schluessel, marke, vorher, signal)
}
