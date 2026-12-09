/**
 * Backup (*Einstellungen → System → Backup*) — Vollbackup (Bauplan «Vollbackup» 7.12.2026, Stufe S6 «Oberfläche»).
 *
 * Inline im Einstellungen-Block: «Vollbackup herunterladen» (nur mit Anlage; Diese Anlage / Alle Anlagen), «Aus Vollbackup
 * wiederherstellen» (immer, auch ohne Anlage — Entscheid Gernot 8.12.2026, Frage 3), der Kasten «Schneller Weg» (Add-on: die
 * Sicherung von Home Assistant; Standalone: das Datenverzeichnis), «Letztes Zurückspielen» und die Sicherungen vor dem
 * Zurückspielen (Fragen 6 und 9). Nach einem Neustart aus dem Wiederherstellen zeigt die Seite das Ergebnis einmal als Dialog;
 * das Angebot «Lücken aus HA-LTS nachfüllen» steht dauerhaft auch im Kasten «Letztes Zurückspielen» (K4, U3).
 * Das JSON-Backup ist mit 4.3.7 entfallen (Entscheid Gernot 8.12.2026), samt seinen Routen (Stufe «Rückbau JSON-Backup»).
 */
import { useEffect, useState, type ReactNode } from 'react'
import { DatabaseBackup, Download, Upload } from 'lucide-react'
import { Alert, Button, Card, Modal } from '../components/ui'
import { useHAAvailable } from '../hooks/useHAAvailable'
import { formatDatumZeit } from '../lib/datum'
import { vollbackupApi, type ErgebnisAntwort } from '../api/vollbackup'
import VollbackupHerunterladen from '../components/backup/VollbackupHerunterladen'
import WiederherstellenDialog, { DateiWahl } from '../components/backup/WiederherstellenDialog'
import VollbackupErgebnis, { NachfuellenAngebote, SicherungenListe } from '../components/backup/VollbackupErgebnis'
import { nimmAuftrag } from '../components/backup/ergebnisNachStart'

export const EINLEITUNG =
  'Das Vollbackup sichert alles, was eedc zu deinen Anlagen speichert: Stammdaten und Geräte, Monatswerte, Tages- und ' +
  'Stundenwerte, Zählerstände, die Infothek mit Anhängen, das Foto der Anlage, die Datenquellen-Zuordnungen und die ' +
  'Einstellungen der Installation. Aus der Datei spielst du eine Anlage ganz zurück oder holst einzelne Teile zurück.'
export const TEXT_WIEDERHERSTELLEN =
  'Wähle eine Vollbackup-Datei (.zip). eedc prüft sie zuerst und zeigt dir, was sich ändern würde — erst mit «Zurückspielen» ' +
  'bzw. «… zurückholen» ändert sich etwas.'
export const SCHNELL_ADDON = {
  titel: 'Schneller Weg: Sicherung von Home Assistant',
  text: 'Die Sicherung von Home Assistant enthält die App eedc mit der ganzen Datenbank — wähle beim Sichern bzw. ' +
    'Wiederherstellen die App eedc aus. Das ist der schnellste Weg, eedc auf einen früheren Stand zurückzusetzen. Ziehst du auf ' +
    'einen neuen Home-Assistant-Rechner um, spiele dort die Sicherung des ganzen Home Assistant zurück: dann ist auch die ' +
    'Statistik von Home Assistant da, aus der eedc Stundenwerte nachholt. Das Vollbackup brauchst du, um eine einzelne Anlage ' +
    'oder einen Teil zurückzuholen und um zwischen Add-on und Standalone umzuziehen.',
}
export const SCHNELL_STANDALONE = {
  titel: 'Schneller Weg: Datenverzeichnis sichern',
  text: 'Im Standalone liegen die Daten von eedc in dem Ordner, den du als /data einbindest — mit der mitgelieferten ' +
    'docker-compose.yml im Volume «eedc-data». Eine Kopie davon ist der schnellste Weg, eedc auf einen früheren Stand ' +
    'zurückzusetzen. Stoppe eedc vorher, damit die Kopie vollständig ist. Das Vollbackup ist die Sicherung, die eedc selbst anbietet: mit Tages- und Stundenwerten, ' +
    'Infothek-Anhängen und Einstellungen; aus ihm holst du auch einzelne Teile zurück.',
}

function Kopf({ icon, titel, children }: { icon: ReactNode; titel: string; children: ReactNode }) {
  return (
    <Card>
      <div className="flex items-center gap-3 mb-3">
        <div className="p-2 rounded-lg bg-blue-50 dark:bg-blue-900/20">{icon}</div>
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white">{titel}</h2>
      </div>
      {children}
    </Card>
  )
}

/** Backup-Bereich; `anlageId` ist bereits aufgelöst (ohne Anlage `undefined`). */
export function BackupVerwaltung({ anlageId, anlagenname }: { anlageId: number | undefined; anlagenname?: string }) {
  const istAddon = useHAAvailable()
  const [dialog, setDialog] = useState<{ offen: boolean; datei: File | null }>({ offen: false, datei: null })
  const [ergebnis, setErgebnis] = useState<ErgebnisAntwort | null>(null)
  const [nachStart, setNachStart] = useState(false)

  useEffect(() => {
    const auftrag = nimmAuftrag()
    vollbackupApi.ergebnis().then((e) => {
      setErgebnis(e)
      if (auftrag && e.ergebnis?.auftrag === auftrag) setNachStart(true)
    }).catch(() => setErgebnis(null))
  }, [])

  const schnell = istAddon ? SCHNELL_ADDON : SCHNELL_STANDALONE
  const letztes = ergebnis?.ergebnis

  return (
    <div className="space-y-6">
      <p className="text-gray-500 dark:text-gray-400">{EINLEITUNG}</p>

      {anlageId != null && (
        <Kopf icon={<Download className="h-6 w-6 text-blue-500" />} titel="Vollbackup herunterladen">
          <VollbackupHerunterladen anlageId={anlageId} anlagenname={anlagenname} />
        </Kopf>
      )}

      <Kopf icon={<Upload className="h-6 w-6 text-blue-500" />} titel="Aus Vollbackup wiederherstellen">
        <p className="text-sm text-gray-600 dark:text-gray-400 mb-3">{TEXT_WIEDERHERSTELLEN}</p>
        <DateiWahl onDatei={(datei) => setDialog({ offen: true, datei })} />
      </Kopf>

      <Alert type="info" title={schnell.titel}>{schnell.text}</Alert>

      {letztes && (
        <Kopf icon={<DatabaseBackup className="h-6 w-6 text-blue-500" />} titel="Letztes Zurückspielen">
          <p className="text-sm text-gray-700 dark:text-gray-300">
            {letztes.zeit ? `${formatDatumZeit(letztes.zeit)}: ` : ''}{letztes.text}
          </p>
          {!!letztes.nachfuellen?.length && (
            <div className="mt-3 space-y-3"><NachfuellenAngebote nachfuellen={letztes.nachfuellen} /></div>
          )}
        </Kopf>
      )}

      {ergebnis && ergebnis.sicherungen.length > 0 && (
        <Kopf icon={<DatabaseBackup className="h-6 w-6 text-blue-500" />} titel="Sicherungen vor dem Zurückspielen">
          <SicherungenListe sicherungen={ergebnis.sicherungen} />
        </Kopf>
      )}

      <WiederherstellenDialog isOpen={dialog.offen} datei={dialog.datei} onClose={() => setDialog({ offen: false, datei: null })} />
      {ergebnis && (
        <Modal isOpen={nachStart} onClose={() => setNachStart(false)} title="Aus Vollbackup wiederherstellen" size="lg">
          <VollbackupErgebnis antwort={ergebnis} onSprung={() => setNachStart(false)} />
          <div className="flex justify-end mt-4"><Button variant="secondary" onClick={() => setNachStart(false)}>Schließen</Button></div>
        </Modal>
      )}
    </div>
  )
}
