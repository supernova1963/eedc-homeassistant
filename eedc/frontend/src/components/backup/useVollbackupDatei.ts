/**
 * Eine Vollbackup-Datei bereitstellen und herunterladen (Vollbackup S6) — geteilt von «Vollbackup herunterladen» und den
 * Sicherungen vor dem Zurückspielen. Bereitstellen fragt bei gesetzter PIN nach ihr (`api/client.ts`, 423); die Datei liegt
 * danach `gueltig_s` Sekunden unter einer Marke bereit.
 */
import { useEffect, useRef, useState } from 'react'
import { DownloadFehler } from '../../lib/download'
import type { VollbackupBereit, VollbackupSchluessel } from '../../api/vollbackup'
import { vollbackupHerunterladen } from './vollbackupDownload'

export const TEXT_ABGELAUFEN = 'Das Vollbackup ist abgelaufen — erstelle es neu.'
export const TEXT_DOWNLOAD_FEHLER = 'Die Datei konnte nicht heruntergeladen werden.'

export type DateiStand =
  | { art: 'leer' }
  | { art: 'laedt' }
  | { art: 'bereit'; datei: VollbackupBereit }
  | { art: 'fehler'; text: string }

export function useVollbackupDatei(fehlerText: string) {
  const [stand, setStand] = useState<DateiStand>({ art: 'leer' })
  const [laeuft, setLaeuft] = useState(false)
  const [abgelaufen, setAbgelaufen] = useState(false)
  const [rueckmeldung, setRueckmeldung] = useState<{ art: 'fertig' | 'hintergrund' | 'fehler'; dateiname: string } | null>(null)
  const lauf = useRef(0)
  const uhr = useRef<ReturnType<typeof setTimeout> | null>(null)
  const download = useRef<AbortController | null>(null)

  const aufraeumen = () => {
    if (uhr.current !== null) clearTimeout(uhr.current)
    uhr.current = null
    download.current?.abort()
    download.current = null
  }
  useEffect(() => () => { lauf.current += 1; aufraeumen() }, [])

  const bereitstellen = async (aufruf: () => Promise<VollbackupBereit>): Promise<VollbackupBereit | null> => {
    aufraeumen()
    const nr = ++lauf.current
    setStand({ art: 'laedt' })
    setAbgelaufen(false)
    setRueckmeldung(null)
    setLaeuft(false)
    try {
      const datei = await aufruf()
      if (nr !== lauf.current) return null
      setStand({ art: 'bereit', datei })
      uhr.current = setTimeout(() => { if (nr === lauf.current) setAbgelaufen(true) }, datei.gueltig_s * 1000)
      return datei
    } catch (e) {
      // S6 K6 (Nachmessung N6-7): der Grund des Backends steht dabei (wie beim Diagnose-Paket).
      const grund = e instanceof Error && e.message ? ` ${e.message}` : ''
      if (nr === lauf.current) setStand({ art: 'fehler', text: `${fehlerText}${grund}` })
      return null
    }
  }

  /** `frisch`: die Datei gleich nach dem Bereitstellen (Sicherungen), sonst die bereitstehende. */
  const herunterladen = async (schluessel: VollbackupSchluessel, frisch?: VollbackupBereit) => {
    const datei = frisch ?? (stand.art === 'bereit' ? stand.datei : null)
    if (!datei || laeuft) return
    setRueckmeldung(null)
    setLaeuft(true)
    const steuerung = new AbortController()
    download.current = steuerung
    let ende: Awaited<ReturnType<typeof vollbackupHerunterladen>> | 'fehler'
    try {
      ende = await vollbackupHerunterladen(schluessel, datei.marke, datei.dateiname, steuerung.signal)
    } catch (e) {
      ende = e instanceof DownloadFehler && e.status === 404 ? 'abgelaufen' : 'fehler'
    }
    if (steuerung.signal.aborted) return
    download.current = null
    setLaeuft(false)
    if (ende === 'abgelaufen') setAbgelaufen(true)
    else if (ende !== 'still') setRueckmeldung({ art: ende, dateiname: datei.dateiname })
  }

  const zuruecksetzen = () => {
    lauf.current += 1
    aufraeumen()
    setStand({ art: 'leer' })
    setAbgelaufen(false)
    setRueckmeldung(null)
    setLaeuft(false)
  }

  return { stand, laeuft, abgelaufen, rueckmeldung, bereitstellen, herunterladen, zuruecksetzen }
}
