/**
 * Ergebnis des Zurückspielens (Vollbackup S6, Frage 9) und die Sicherungen vor dem Zurückspielen (Frage 6). Text und Zustand
 * kommen aus `GET /api/vollbackup/ergebnis`; dazu die Sicherung dieses Laufs zum Herunterladen und — für Anlagen mit Feldern aus
 * Home Assistant — der Sprung «Lücken aus HA-LTS nachfüllen» in die Werkbank mit dem Zeitraum des Backends (G-7).
 */
import { useNavigate } from 'react-router-dom'
import { Download } from 'lucide-react'
import { Alert, Button } from '../ui'
import { fmtZahl } from '../../lib/einheiten'
import { useSelectedAnlage } from '../../hooks'
import { vollbackupApi, type ErgebnisAntwort, type Sicherung } from '../../api/vollbackup'
import { useVollbackupDatei } from './useVollbackupDatei'
import { DownloadRueckmeldung } from './VollbackupHerunterladen'

export const TEXT_SICHERUNG_FEHLER = 'Die Sicherung konnte nicht bereitgestellt werden.'
export const TEXT_SICHERUNGEN_FUSS =
  'Bevor das Zurückspielen eine Anlage ersetzt und vor jedem Teil sichert eedc den heutigen Stand; die letzten drei bleiben.'

const TON: Record<string, 'success' | 'warning' | 'error'> = {
  uebernommen: 'success', verfallen: 'warning', zurueckgezogen: 'warning', versuche: 'warning',
}

/** Eine Sicherung vor dem Zurückspielen mit «Herunterladen» (bei gesetzter PIN fragt eedc vorher danach). */
export function SicherungZeile({ sicherung, mitText = true }: { sicherung: Sicherung; mitText?: boolean }) {
  const d = useVollbackupDatei(TEXT_SICHERUNG_FEHLER)
  const laden = async () => {
    const datei = await d.bereitstellen(() => vollbackupApi.sicherungBereitstellen(sicherung.name))
    if (datei) await d.herunterladen('sicherung', datei)
  }
  return (
    <li className="py-1 space-y-1">
      <div className="flex flex-wrap items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
        <span className="font-mono break-all">{sicherung.name}</span>
        {mitText && <span>· {sicherung.text}</span>}
        <span>· {fmtZahl(sicherung.megabyte, 1)} MB</span>
        <Button size="sm" variant="secondary" onClick={laden} loading={d.stand.art === 'laedt' || d.laeuft}>
          <Download className="h-4 w-4 mr-1" />Herunterladen
        </Button>
      </div>
      {d.stand.art === 'fehler' && <Alert type="error">{d.stand.text}</Alert>}
      {d.stand.art === 'bereit' && <p className="text-xs text-amber-700 dark:text-amber-300">{d.stand.datei.hinweis}</p>}
      <DownloadRueckmeldung rueckmeldung={d.rueckmeldung} />
    </li>
  )
}

export function SicherungenListe({ sicherungen }: { sicherungen: Sicherung[] }) {
  if (!sicherungen.length) return null
  return (
    <div className="space-y-1">
      <ul className="divide-y divide-gray-200 dark:divide-gray-700">
        {sicherungen.map((s) => <SicherungZeile key={s.name} sicherung={s} />)}
      </ul>
      <p className="text-xs text-gray-500 dark:text-gray-400">{TEXT_SICHERUNGEN_FUSS}</p>
    </div>
  )
}

export default function VollbackupErgebnis({ antwort, onSprung }: { antwort: ErgebnisAntwort; onSprung?: () => void }) {
  const navigate = useNavigate()
  const { setSelectedAnlageId } = useSelectedAnlage()
  const erg = antwort.ergebnis
  if (!erg) return null
  const sicherung = erg.sicherheits_backup
    ? antwort.sicherungen.find((s) => s.name === erg.sicherheits_backup?.name) : undefined
  return (
    <div className="space-y-3">
      <Alert type={TON[erg.zustand] ?? 'error'}>{erg.text}</Alert>
      {sicherung && (
        <div>
          <p className="text-sm text-gray-700 dark:text-gray-300">Vorher gesichert:</p>
          <ul><SicherungZeile sicherung={sicherung} mitText={false} /></ul>
        </div>
      )}
      {(erg.nachfuellen ?? []).map((n) => (
        <Alert key={n.anlage_id} type="info">
          <p>{n.text}</p>
          <div className="mt-2">
            <Button size="sm" variant="secondary" onClick={() => { setSelectedAnlageId(n.anlage_id); onSprung?.(); navigate(n.link) }}>
              {n.knopf}
            </Button>
          </div>
        </Alert>
      ))}
    </div>
  )
}
