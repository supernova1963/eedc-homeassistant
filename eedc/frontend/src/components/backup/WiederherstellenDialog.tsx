/**
 * «Aus Vollbackup wiederherstellen» (Vollbackup S6) — **ein** Dialog für Backup-Seite und Willkommens-Schritt (`nurGanzes`).
 *
 * Ablauf: Datei wählen → hochladen und prüfen (`POST /api/vollbackup/pruefen`) → Ablehnung mit den Gründen des Backends oder
 * Vorschau des Ganzen → Wahl «Ganzes zurückspielen» / «Einzelne Teile zurückholen» (die Teile auch, wenn das Ganze abgelehnt ist —
 * Entscheid Gernot 8.12.2026, Frage 2) → bestätigen → eedc startet neu und übernimmt beim Start; der Dialog wartet, bis der
 * neu gestartete Prozess antwortet (Startzeit jünger als die Bestätigung, `useNeustartWarten`), merkt sich den Auftrag und
 * lädt *Einstellungen → System → Backup*, wo das Ergebnis einmal als Dialog erscheint (Frage 9). Steht das Ergebnis des eigenen
 * Auftrags schon vor dem Neustart da (der Supervisor hat den Neustart abgelehnt, oder er kam nicht und eedc hat den Auftrag
 * zurückgezogen), lädt der Dialog ebenso — statt fünf Minuten zu warten (Lab-Abnahme L2, 9.12.2026).
 *
 * Dateifeld: am Computer nur `.zip`; in den Apps von Home Assistant ohne Filter (eedc prüft den Inhalt; Frage 8).
 */
import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import { Upload } from 'lucide-react'
import { Alert, Button, LoadingSpinner, Modal, SegmentControl } from '../ui'
import { istAppleMobil, istImHaRahmen } from '../../lib/download'
import { useHAAvailable } from '../../hooks/useHAAvailable'
import { NEUSTART_LAEUFT, NEUSTART_VOLLBACKUP_HOECHSTENS_MS, startzeitJuenger, useNeustartWarten } from '../../hooks/useNeustartWarten'
import { vollbackupApi, type ErgebnisAntwort, type VollbackupGrund, type VorschauGanzes } from '../../api/vollbackup'
import VorschauGanzesAnsicht from './VorschauGanzesAnsicht'
import TeilAnsicht from './TeilAnsicht'
import { merkeAuftrag, zurBackupSeite } from './ergebnisNachStart'

export const TITEL = 'Aus Vollbackup wiederherstellen'
export const TEXT_ABLAGE = 'Vollbackup-Datei hierher ziehen oder klicken'
export const TEXT_ABLAGE_KLEIN = '.zip-Datei aus «Vollbackup herunterladen»'
export const TEXT_PRUEFT = 'eedc lädt die Datei hoch und prüft sie — bei einer großen Datei dauert das etwas.'
export const TEXT_STANDALONE = 'Startet eedc danach nicht von selbst neu, starte es innerhalb von 15 Minuten selbst — sonst verfällt der Auftrag, und eedc ersetzt nichts.'
export const WAHL = [
  { key: 'ganzes', label: 'Ganzes zurückspielen' },
  { key: 'teile', label: 'Einzelne Teile zurückholen' },
] as const

/** Nach dem Bestätigen: der neue Prozess antwortet — oder das Ergebnis des eigenen Auftrags steht schon da (L2 9.12.2026). */
export function ganzesBereit(r: Pick<ErgebnisAntwort, 'gestartet_am' | 'auftrag_offen' | 'ergebnis'>,
  a: { auftrag?: string; bestaetigt?: string }): boolean {
  return startzeitJuenger(r.gestartet_am, a.bestaetigt) || (!!a.auftrag && r.ergebnis?.auftrag === a.auftrag && !r.auftrag_offen)
}

/** Nach dem Teil «Einstellungen»: ein neuer Prozess antwortet ⇒ `true`; der Supervisor hat genau diesen Neustart abgelehnt ⇒ der
 *  Satz des Backends (L2 9.12.2026). */
export function teilBereit(r: Pick<ErgebnisAntwort, 'gestartet_am' | 'teil_neustart_abgelehnt'>, vorher: string | null,
  kennung?: string): boolean | string {
  if (kennung && r.teil_neustart_abgelehnt?.kennung === kennung) return r.teil_neustart_abgelehnt.text
  return !!r.gestartet_am && r.gestartet_am !== vorher
}

/** In den Apps von Home Assistant (Telefon, Tablet) ohne Dateifilter — eedc prüft den Inhalt (Frage 8). */
export function dateiFilter(nav: Pick<Navigator, 'userAgent' | 'maxTouchPoints'> = navigator): string | undefined {
  const app = istImHaRahmen() && (istAppleMobil(nav) || /Android/i.test(nav.userAgent))
  return app ? undefined : '.zip,application/zip,application/x-zip-compressed'
}

type Schritt =
  | { art: 'datei' }
  | { art: 'prueft' }
  | { art: 'abgelehnt'; gruende: VollbackupGrund[] }
  | { art: 'vorschau'; kennung: string; vorschau: VorschauGanzes }

interface Props {
  isOpen: boolean
  onClose: () => void
  /** Willkommens-Schritt: nur das Ganze, keine Teile. */
  nurGanzes?: boolean
  /** Auf der Backup-Seite abgelegte Datei — der Dialog beginnt gleich mit der Prüfung. */
  datei?: File | null
}

export function DateiWahl({ onDatei }: { onDatei: (f: File) => void }) {
  const eingabe = useRef<HTMLInputElement>(null)
  const [ueber, setUeber] = useState(false)
  const ablegen = (e: DragEvent) => {
    e.preventDefault()
    setUeber(false)
    if (e.dataTransfer.files.length > 0) onDatei(e.dataTransfer.files[0])
  }
  const gewaehlt = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.length) onDatei(e.target.files[0])
    if (eingabe.current) eingabe.current.value = ''
  }
  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setUeber(true) }}
      onDragLeave={(e) => { e.preventDefault(); setUeber(false) }}
      onDrop={ablegen}
      onClick={() => eingabe.current?.click()}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${ueber
        ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
        : 'border-gray-300 dark:border-gray-600 hover:border-gray-400 dark:hover:border-gray-500'}`}
    >
      <Upload className="h-10 w-10 mx-auto mb-3 text-gray-400 dark:text-gray-500" />
      <p className="text-gray-600 dark:text-gray-300 font-medium">{TEXT_ABLAGE}</p>
      <p className="text-sm text-gray-400 dark:text-gray-500 mt-1">{TEXT_ABLAGE_KLEIN}</p>
      <input ref={eingabe} type="file" accept={dateiFilter()} onChange={gewaehlt} className="hidden" data-testid="vollbackup-datei" />
    </div>
  )
}

export default function WiederherstellenDialog({ isOpen, onClose, nurGanzes, datei }: Props) {
  const [schritt, setSchritt] = useState<Schritt>({ art: 'datei' })
  const [wahl, setWahl] = useState<'ganzes' | 'teile'>('ganzes')
  const [bestaetigt, setBestaetigt] = useState<string[]>([])
  const [sendet, setSendet] = useState(false)
  const [meldung, setMeldung] = useState<{ ton: 'error' | 'info'; texte: string[] } | null>(null)
  const istAddon = useHAAvailable()
  const neustart = useNeustartWarten(zurBackupSeite)
  // S6 K6: nur die jüngste Prüfung zählt — eine ältere überschreibt die Vorschau einer neueren Datei nicht.
  const lauf = useRef(0)

  const pruefen = async (f: File) => {
    const nr = ++lauf.current
    const gilt = () => nr === lauf.current
    setSchritt({ art: 'prueft' })
    setMeldung(null)
    setBestaetigt([])
    try {
      const p = await vollbackupApi.pruefen(f)
      if (!gilt()) return
      if (p.status !== 'bereit' || !p.kennung) { setSchritt({ art: 'abgelehnt', gruende: p.gruende ?? [] }); return }
      const vorschau = await vollbackupApi.vorschau(p.kennung)
      if (!gilt()) return
      setWahl(vorschau.moeglich || nurGanzes || !vorschau.ein_teil_moeglich ? 'ganzes' : 'teile')
      setSchritt({ art: 'vorschau', kennung: p.kennung, vorschau })
    } catch (e) {
      if (gilt()) setSchritt({ art: 'abgelehnt', gruende: [{ code: 'fehler', text: e instanceof Error ? e.message : String(e) }] })
    }
  }

  useEffect(() => {
    if (!isOpen) return
    setSchritt({ art: 'datei' })
    setMeldung(null)
    if (datei) void pruefen(datei)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, datei])

  const warteAufStart = (bereit: () => Promise<boolean | string>) =>
    neustart.warten(undefined, { bereit, hoechstensMs: NEUSTART_VOLLBACKUP_HOECHSTENS_MS })

  const zurueckspielen = async () => {
    if (schritt.art !== 'vorschau') return
    setSendet(true)
    setMeldung(null)
    try {
      const a = await vollbackupApi.bestaetigen(schritt.kennung, bestaetigt)
      if (a.status === 'neustart' && a.auftrag) {
        merkeAuftrag(a.auftrag)
        setMeldung({ ton: 'info', texte: [a.text ?? ''] })
        void warteAufStart(async () => ganzesBereit(await vollbackupApi.ergebnis(), a))
        return
      }
      setMeldung({ ton: 'error', texte: a.gruende?.map((g) => g.text) ?? [a.text ?? ''] })
    } catch (e) {
      setMeldung({ ton: 'error', texte: [e instanceof Error ? e.message : String(e)] })
    } finally {
      setSendet(false)
    }
  }

  const nachTeilNeustart = (vorher: string | null, kennung?: string) =>
    void warteAufStart(async () => teilBereit(await vollbackupApi.ergebnis(), vorher, kennung))

  const v = schritt.art === 'vorschau' ? schritt.vorschau : null
  const alleBestaetigt = !!v && v.bestaetigungen.every((b) => bestaetigt.includes(b.code))
  // «Einzelne Teile zurückholen» nur, wo sie gehen können: das Ganze ist möglich (die Reiter nennen dann je Teil ihre Lage) oder
  // irgendein Teil geht trotz abgelehntem Ganzen (S6 K2-M2, Backend `ein_teil_moeglich`, auch «Einstellungen»); im
  // Willkommens-Schritt nie.
  const teileAngeboten = !nurGanzes && !!v && (v.moeglich || v.ein_teil_moeglich)

  return (
    <Modal isOpen={isOpen} onClose={neustart.wartet ? () => undefined : onClose} title={TITEL} size="xl">
      <div className="space-y-4">
        {schritt.art === 'datei' && <DateiWahl onDatei={(f) => void pruefen(f)} />}
        {schritt.art === 'prueft' && <LoadingSpinner text={TEXT_PRUEFT} />}
        {schritt.art === 'abgelehnt' && (
          <>
            {schritt.gruende.map((g, i) => <Alert key={`${g.code}-${i}`} type="error">{g.text}</Alert>)}
            <Button variant="secondary" onClick={() => setSchritt({ art: 'datei' })}>Andere Datei wählen</Button>
          </>
        )}
        {v && schritt.art === 'vorschau' && (
          <>
            {v.ablehnungen.map((a) => <Alert key={a.code} type="error">{a.text}</Alert>)}
            {teileAngeboten && (
              <SegmentControl ariaLabel="Ganzes oder Teile" value={wahl} onChange={setWahl} optionen={WAHL} />
            )}
            {wahl === 'ganzes' && (
              <>
                <VorschauGanzesAnsicht vorschau={v} bestaetigt={bestaetigt} onBestaetigt={setBestaetigt} ohneAblehnungen />
                {v.moeglich && !istAddon && <p className="text-sm text-gray-600 dark:text-gray-400">{TEXT_STANDALONE}</p>}
              </>
            )}
            {wahl === 'teile' && teileAngeboten && (
              <TeilAnsicht kennung={schritt.kennung} anlagen={v.backup.anlagen} onNeustart={nachTeilNeustart} onClose={onClose} />
            )}
          </>
        )}
        {meldung && meldung.texte.map((t, i) => <Alert key={i} type={meldung.ton}>{t}</Alert>)}
        {neustart.wartet && <LoadingSpinner text={NEUSTART_LAEUFT} />}
        {neustart.hinweis && <Alert type="warning">{neustart.hinweis}</Alert>}
        <div className="flex flex-wrap justify-end gap-2">
          {!neustart.wartet && <Button variant="secondary" onClick={onClose}>Abbrechen</Button>}
          {v && wahl === 'ganzes' && v.moeglich && !neustart.wartet && (
            <Button onClick={zurueckspielen} loading={sendet} disabled={!alleBestaetigt}>Zurückspielen</Button>
          )}
        </div>
      </div>
    </Modal>
  )
}
