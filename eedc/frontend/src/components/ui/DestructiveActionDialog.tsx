import { useState, useEffect, ReactNode } from 'react'
import { AlertTriangle, Check, ShieldCheck } from 'lucide-react'
import Modal from './Modal'
import Button from './Button'
import Alert from './Alert'
import VollbackupHerunterladen from '../backup/VollbackupHerunterladen'
import { useAnlagen } from '../../hooks'

/** Vollbackup S6 (Entscheide Gernot 8.12.2026): vorher ein Vollbackup der Anlage statt des entfallenen JSON-Exports. */
export const WARNSATZ = 'Diese Aktion kann nicht rückgängig gemacht werden — außer aus einem Vollbackup.'
/** Bei mehr als einer Anlage (Entscheid Gernot 9.12.2026, N6-1): die anderen Anlagen schreiben weiter und können die Nummern der
 *  gelöschten belegen — sicher ist ein Vollbackup «Alle Anlagen»; die Auswahl steht darauf vorgewählt. */
export const WARNSATZ_MEHRERE =
  'Diese Aktion kann nicht rückgängig gemacht werden — außer aus einem Vollbackup. Bei mehreren Anlagen: Das Vollbackup dieser ' +
  'einen Anlage lässt sich später womöglich nicht mehr einspielen, weil die anderen Anlagen weiterschreiben. Sicher ist ein ' +
  'Vollbackup „Alle Anlagen“ — beim Einspielen setzt es aber die ganze Installation auf diesen Stand zurück.'
export const FRAGE_VOLLBACKUP = 'Vorher ein Vollbackup herunterladen?'

interface DestructiveActionDialogProps {
  isOpen: boolean
  onClose: () => void
  onConfirm: () => void | Promise<void>
  title: string
  itemLabel: ReactNode
  warningMessage: ReactNode
  anlageId: number | undefined
  anlageName: string
  confirmLabel?: string
  backupHint?: ReactNode
}

export default function DestructiveActionDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  itemLabel,
  warningMessage,
  anlageId,
  anlageName,
  confirmLabel = 'Endgültig löschen',
  backupHint,
}: DestructiveActionDialogProps) {
  const [backupCreated, setBackupCreated] = useState(false)
  const [skipBackup, setSkipBackup] = useState(false)
  const { anlagen } = useAnlagen()
  const mehrere = anlagen.length > 1
  const [deleting, setDeleting] = useState(false)
  const [confirmError, setConfirmError] = useState<string | null>(null)

  useEffect(() => {
    if (isOpen) {
      setBackupCreated(false)
      setSkipBackup(false)
      setDeleting(false)
      setConfirmError(null)
    }
  }, [isOpen])

  const handleConfirm = async () => {
    setConfirmError(null)
    setDeleting(true)
    try {
      await onConfirm()
    } catch (e) {
      // Fehler im Dialog zeigen statt hinter dem Modal — Dialog bleibt offen
      setConfirmError(e instanceof Error ? e.message : 'Löschen fehlgeschlagen')
    } finally {
      setDeleting(false)
    }
  }

  const canDelete = backupCreated || skipBackup

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={title} size="sm">
      <div className="space-y-4">
        {/* Warnhinweis */}
        <div className="flex gap-3 p-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800">
          <AlertTriangle className="h-5 w-5 text-red-500 flex-shrink-0 mt-0.5" />
          <div className="text-sm text-red-800 dark:text-red-200 space-y-1">
            <p className="font-medium">{itemLabel}</p>
            <p>{warningMessage}</p>
            <p className="text-xs opacity-80 mt-1">{mehrere ? WARNSATZ_MEHRERE : WARNSATZ}</p>
          </div>
        </div>

        {/* Backup-Sektion */}
        {!backupCreated && !skipBackup && (
          <div className="p-4 rounded-lg bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800">
            <div className="flex items-start gap-3 mb-3">
              <ShieldCheck className="h-5 w-5 text-blue-500 flex-shrink-0 mt-0.5" />
              <div className="text-sm text-blue-900 dark:text-blue-100">
                <p className="font-medium">{FRAGE_VOLLBACKUP}</p>
                <p className="opacity-90 mt-0.5">
                  {mehrere ? (
                    <>Vorgewählt ist „Alle Anlagen“ (siehe oben); „Diese Anlage“ lädt nur <strong>„{anlageName}"</strong>.</>
                  ) : backupHint ?? (
                    <>Lädt ein Vollbackup der Anlage <strong>„{anlageName}"</strong> herunter. Damit spielst du die Anlage später zurück (Einstellungen → System → Backup).</>
                  )}
                </p>
              </div>
            </div>
            {mehrere
              ? <VollbackupHerunterladen anlageId={anlageId} anlagenname={anlageName} vorwahl="alle" onHeruntergeladen={() => setBackupCreated(true)} />
              : <VollbackupHerunterladen anlageId={anlageId} nurDieseAnlage onHeruntergeladen={() => setBackupCreated(true)} />}
            {/* Ein zweiter Knopf statt eines grauen Textlinks (Gernot 22.12.2026) — unter dem Backup-Knopf, Verhalten gleich. */}
            <Button type="button" variant="secondary" size="sm" className="mt-3" onClick={() => setSkipBackup(true)}>
              Ohne Backup fortfahren
            </Button>
          </div>
        )}

        {backupCreated && (
          <div className="flex items-start gap-3 p-3 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800">
            <Check className="h-5 w-5 text-green-500 flex-shrink-0 mt-0.5" />
            <div className="text-sm text-green-800 dark:text-green-200">
              <p className="font-medium">Backup heruntergeladen.</p>
              <p className="opacity-90 mt-0.5 text-xs">Du kannst jetzt sicher löschen.</p>
            </div>
          </div>
        )}

        {skipBackup && (
          <div className="flex items-start gap-3 p-3 rounded-lg bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800">
            <AlertTriangle className="h-5 w-5 text-amber-500 flex-shrink-0 mt-0.5" />
            <div className="text-sm text-amber-800 dark:text-amber-200 flex-1">
              <p>Fortfahren ohne Backup.{' '}
                <button
                  type="button"
                  onClick={() => setSkipBackup(false)}
                  className="underline hover:no-underline"
                >
                  Doch ein Backup erstellen?
                </button>
              </p>
            </div>
          </div>
        )}

        {confirmError && (
          <Alert type="error">{confirmError}</Alert>
        )}

        {/* Aktionen */}
        <div className="flex justify-end items-center gap-3 pt-2">
          {!canDelete && !deleting && (
            <p className="text-xs text-gray-500 dark:text-gray-400 mr-auto">
              Bitte oben eine Backup-Option wählen.
            </p>
          )}
          <Button variant="secondary" onClick={onClose} disabled={deleting}>
            Abbrechen
          </Button>
          <Button
            variant="danger"
            onClick={handleConfirm}
            disabled={!canDelete || deleting}
            loading={deleting}
            title={!canDelete ? 'Bitte erst Backup erstellen oder bewusst überspringen' : undefined}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  )
}
