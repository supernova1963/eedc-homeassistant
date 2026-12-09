/**
 * «Vollbackup herunterladen» (Vollbackup S6) — **die eine Komponente** für Backup-Seite, Lösch-Dialoge, Dialog «Daten vor der
 * Änderung löschen», Werkbank und Anlagenzeile. Auswahl «Diese Anlage» / «Alle Anlagen» (nur auf der Backup-Seite; sonst fest
 * die Anlage), «Vollbackup erstellen» stellt die Datei zusammen (bei gesetzter PIN nach der PIN), danach stehen Dateiname,
 * Größe und der Hinweis des Backends zu den Kennwörtern da, «Herunterladen» lädt sie (Weg des Diagnose-Pakets).
 * Vor der Auswahl steht «Umfang:», der Knopf in einer eigenen Zeile darunter — Auswahl und Knopf standen in einer Zeile und
 * wurden für drei Knöpfe gehalten (Lab-Abnahme L2, Gernot 9.12.2026).
 */
import { useEffect, useRef, useState } from 'react'
import { Download } from 'lucide-react'
import { Alert, Button, LoadingSpinner, SegmentControl } from '../ui'
import { fmtZahl } from '../../lib/einheiten'
import { vollbackupApi } from '../../api/vollbackup'
import { TEXT_ABGELAUFEN, TEXT_DOWNLOAD_FEHLER, useVollbackupDatei } from './useVollbackupDatei'

export const TEXT_FEHLER = 'Das Vollbackup konnte nicht erstellt werden — es ist keine Datei entstanden.'
export const TEXT_ERSTELLT_GERADE = 'eedc stellt das Vollbackup zusammen …'
export const KNOPF_ERSTELLEN = 'Vollbackup erstellen'
export const TEXT_UMFANG = 'Umfang:'

interface Props {
  anlageId: number | undefined
  anlagenname?: string
  /** Nur «Diese Anlage», ohne Auswahl (Dialoge, Anlagenzeile). */
  nurDieseAnlage?: boolean
  /** Vorwahl der Auswahl (Lösch-Dialog bei mehreren Anlagen: «Alle Anlagen», Entscheid Gernot 9.12.2026). */
  vorwahl?: 'eine' | 'alle'
  /** Nach einem vollständigen Download (Lösch-Dialog: «Du kannst jetzt sicher löschen.»). */
  onHeruntergeladen?: () => void
}

export function DateiZeilen({ dateiname, megabyte, gueltigS, hinweis }: {
  dateiname: string; megabyte: number; gueltigS: number; hinweis: string
}) {
  return (
    <div className="space-y-2">
      <p className="text-sm text-gray-700 dark:text-gray-300 break-all">
        <span className="font-mono">{dateiname}</span> · Größe: {fmtZahl(megabyte, 1)} MB
      </p>
      <Alert type="warning">{hinweis}</Alert>
      <p className="text-xs text-gray-500 dark:text-gray-400">
        Die Datei steht {fmtZahl(gueltigS / 60)} Minuten zum Herunterladen bereit.
      </p>
    </div>
  )
}

export default function VollbackupHerunterladen({ anlageId, anlagenname, nurDieseAnlage, vorwahl = 'eine', onHeruntergeladen }: Props) {
  const [umfang, setUmfang] = useState<'eine' | 'alle'>(nurDieseAnlage ? 'eine' : vorwahl)
  const d = useVollbackupDatei(TEXT_FEHLER)
  const schluessel = umfang === 'alle' || anlageId == null ? 'alle' : anlageId

  const erstellen = () => { void d.bereitstellen(() => vollbackupApi.bereitstellen(schluessel)) }
  const laden = async () => {
    await d.herunterladen(schluessel)
  }
  const rueck = d.rueckmeldung
  const melden = useRef(onHeruntergeladen)
  melden.current = onHeruntergeladen
  useEffect(() => { if (rueck?.art === 'fertig') melden.current?.() }, [rueck])

  return (
    <div className="space-y-3">
      {!nurDieseAnlage && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-gray-700 dark:text-gray-300">{TEXT_UMFANG}</span>
          <SegmentControl
            ariaLabel="Umfang des Vollbackups"
            value={umfang}
            onChange={(k) => { setUmfang(k); d.zuruecksetzen() }}
            optionen={[
              { key: 'eine', label: anlagenname ? `Diese Anlage („${anlagenname}“)` : 'Diese Anlage' },
              { key: 'alle', label: 'Alle Anlagen' },
            ] as const}
          />
        </div>
      )}
      {(d.stand.art === 'leer' || d.stand.art === 'fehler' || d.abgelaufen) && (
        <div>
          <Button onClick={erstellen} disabled={anlageId == null} size="sm">{KNOPF_ERSTELLEN}</Button>
        </div>
      )}
      {d.stand.art === 'laedt' && <LoadingSpinner text={TEXT_ERSTELLT_GERADE} />}
      {d.stand.art === 'fehler' && <Alert type="error">{d.stand.text}</Alert>}
      {d.abgelaufen && <p className="text-sm text-gray-600 dark:text-gray-400">{TEXT_ABGELAUFEN}</p>}
      {d.stand.art === 'bereit' && !d.abgelaufen && (
        <>
          <DateiZeilen dateiname={d.stand.datei.dateiname} megabyte={d.stand.datei.megabyte} gueltigS={d.stand.datei.gueltig_s}
            hinweis={d.stand.datei.hinweis} />
          <Button onClick={laden} loading={d.laeuft} size="sm">
            {!d.laeuft && <Download className="h-4 w-4 mr-2" />}
            Herunterladen
          </Button>
        </>
      )}
      <DownloadRueckmeldung rueckmeldung={d.rueckmeldung} />
    </div>
  )
}

export function DownloadRueckmeldung({ rueckmeldung }: {
  rueckmeldung: { art: 'fertig' | 'hintergrund' | 'fehler'; dateiname: string } | null
}) {
  if (!rueckmeldung) return null
  if (rueckmeldung.art === 'fehler') return <Alert type="error">{TEXT_DOWNLOAD_FEHLER}</Alert>
  const klasse = 'text-sm text-gray-600 dark:text-gray-400'
  if (rueckmeldung.art === 'fertig') return <p data-testid="download-fertig" className={klasse}>Heruntergeladen: {rueckmeldung.dateiname}</p>
  return <p className={klasse}>Der Download läuft im Hintergrund. Die Datei {rueckmeldung.dateiname} liegt gleich in deinen Downloads.</p>
}
