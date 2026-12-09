/**
 * «Einzelne Teile zurückholen» (Vollbackup S6, Teile aus S4: `services/vollbackup/teile.py`) — Reiter Monatswerte, Infothek mit
 * Foto, Einstellungen und Zuordnungen (nur ansehen). Je Teil die Vorschau der Route mit ihren Sätzen; bei Monatswerten wählt der
 * Anwender die abweichenden Monate (vorbelegt: alle). Der Client zeigt die Sätze des Backends und zählt nur.
 * Gibt es nichts zurückzuholen (`zu_tun: false` des Backends, dieselbe Bedingung wie beim Zurückholen), ist der Knopf gesperrt und
 * der Satz zur Sicherung vorher fehlt — ohne Änderung legt eedc keine Sicherung an (Lab-Abnahme L2, 9.12.2026).
 */
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, Button, Checkbox, LoadingSpinner, SegmentControl } from '../ui'
import {
  vollbackupApi, type TeilErgebnis, type TeilName, type TeilVorschau, type Textzeile, type Zuordnungen,
} from '../../api/vollbackup'
import { plural } from '../../lib/plural'

type Reiter = TeilName | 'zuordnungen'
export const REITER: readonly { key: Reiter; label: string }[] = [
  { key: 'monatswerte', label: 'Monatswerte' },
  { key: 'infothek', label: 'Infothek mit Foto' },
  { key: 'einstellungen', label: 'Einstellungen' },
  { key: 'zuordnungen', label: 'Zuordnungen' },
] as const
export const KNOPF_ZURUECKHOLEN: Record<TeilName, string> = {
  monatswerte: 'Monatswerte zurückholen', infothek: 'Infothek zurückholen', einstellungen: 'Einstellungen zurückholen',
}

function texte(zeilen?: (Textzeile | null | undefined)[] | null): string[] {
  return (zeilen ?? []).map((z) => z?.text).filter((t): t is string => !!t)
}

function Zeilen({ zeilen }: { zeilen: string[] }) {
  if (!zeilen.length) return null
  return (
    <ul className="space-y-1 text-sm text-gray-700 dark:text-gray-300 break-words">
      {zeilen.map((t, i) => <li key={i}>{t}</li>)}
    </ul>
  )
}

function MonateListe({ vorschau, auswahl, setAuswahl }: {
  vorschau: TeilVorschau; auswahl: string[]; setAuswahl: (m: string[]) => void
}) {
  const monate = vorschau.monate ?? []
  const anders = monate.filter((m) => m.zustand !== 'gleich')
  const gleich = monate.filter((m) => m.zustand === 'gleich')
  return (
    <div className="space-y-2">
      {anders.map((m) => (
        <div key={m.monat} className="rounded-lg border border-gray-200 dark:border-gray-700 p-2">
          <Checkbox label={m.text} checked={auswahl.includes(m.monat)} data-monat={m.monat}
            onChange={(e) => setAuswahl(e.target.checked ? [...auswahl, m.monat] : auswahl.filter((x) => x !== m.monat))} />
          <div className="ml-6 mt-1"><Zeilen zeilen={texte(m.felder)} /></div>
        </div>
      ))}
      {gleich.length > 0 && (
        <details>
          <summary className="cursor-pointer text-sm text-gray-500 dark:text-gray-400">
            {gleich.length} {plural(gleich.length, 'Monat ist', 'Monate sind')} gleich wie im Vollbackup.
          </summary>
          <div className="mt-1"><Zeilen zeilen={gleich.map((m) => m.text)} /></div>
        </details>
      )}
    </div>
  )
}

function TeilInhalt({ vorschau, auswahl, setAuswahl }: {
  vorschau: TeilVorschau; auswahl: string[]; setAuswahl: (m: string[]) => void
}) {
  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-500 dark:text-gray-400">
        {[vorschau.backup?.stand_text, vorschau.nummern_text].filter(Boolean).join(' ')}
      </p>
      {vorschau.ablehnungen.map((a) => <Alert key={a.code} type="error">{a.text}</Alert>)}
      {vorschau.monate && <MonateListe vorschau={vorschau} auswahl={auswahl} setAuswahl={setAuswahl} />}
      <Zeilen zeilen={texte([...(vorschau.eintraege ?? []), ...(vorschau.verknuepfungen_entfallen ?? []), vorschau.foto,
        ...(vorschau.einstellungen ?? [])])} />
      <Zeilen zeilen={texte([...(vorschau.bleiben ?? []), ...(vorschau.geraete_fehlen ?? []), ...(vorschau.geraete_nur_hier ?? [])])} />
      {vorschau.moeglich && vorschau.text && <Alert type="info">{vorschau.text}</Alert>}
      {vorschau.moeglich && vorschau.zu_tun !== false && vorschau.sicherheits_backup_text && (
        <p className="text-sm text-gray-600 dark:text-gray-400">{vorschau.sicherheits_backup_text}</p>
      )}
    </div>
  )
}

function ZuordnungenListe({ z, onSprung }: { z: Zuordnungen; onSprung: (link: string) => void }) {
  return (
    <div className="space-y-3">
      {z.anlagen.map((a) => {
        const gleich = a.felder.filter((f) => f.gleich)
        return (
          <div key={a.anlage_id} className="space-y-2">
            <p className="text-sm font-medium text-gray-900 dark:text-white">{a.text}</p>
            <ul className="space-y-1 text-sm text-gray-700 dark:text-gray-300 break-words">
              {a.felder.filter((f) => !f.gleich).map((f) => (
                <li key={f.key} className="flex flex-wrap items-center gap-2">
                  <span>{f.text}</span>
                  {f.link && f.knopf && <Button size="sm" variant="secondary" onClick={() => onSprung(f.link as string)}>{f.knopf}</Button>}
                </li>
              ))}
            </ul>
            {gleich.length > 0 && (
              <details>
                <summary className="cursor-pointer text-sm text-gray-500 dark:text-gray-400">
                  {gleich.length} {plural(gleich.length, 'Feld ist', 'Felder sind')} so zugeordnet wie im Vollbackup.
                </summary>
                <div className="mt-1"><Zeilen zeilen={gleich.map((f) => f.text)} /></div>
              </details>
            )}
          </div>
        )
      })}
      <Alert type="info">{z.text}</Alert>
    </div>
  )
}

interface Props {
  kennung: string
  anlagen: { id: number; name: string | null }[]
  /** Teil «Einstellungen»: eedc startet neu — der Dialog wartet (Startzeit vorher, Kennung des Neustarts). */
  onNeustart: (startzeitVorher: string | null, kennung?: string) => void
  onClose: () => void
}

export default function TeilAnsicht({ kennung, anlagen, onNeustart, onClose }: Props) {
  const [reiter, setReiter] = useState<Reiter>('monatswerte')
  const [anlageId, setAnlageId] = useState<number | null>(anlagen.length === 1 ? anlagen[0].id : null)
  const [vorschau, setVorschau] = useState<TeilVorschau | null>(null)
  const [zuordnungen, setZuordnungen] = useState<Zuordnungen | null>(null)
  const [auswahl, setAuswahl] = useState<string[]>([])
  const [laedt, setLaedt] = useState(false)
  const [laeuft, setLaeuft] = useState(false)
  const [ergebnis, setErgebnis] = useState<TeilErgebnis | null>(null)
  const [fehler, setFehler] = useState<string | null>(null)
  const [stand, setStand] = useState(0)
  const navigate = useNavigate()

  useEffect(() => {
    let ab = false
    setLaedt(true)
    setFehler(null)
    setVorschau(null)
    setZuordnungen(null)
    const holen = reiter === 'zuordnungen'
      ? vollbackupApi.zuordnungen(kennung, anlageId).then((z) => { if (!ab) setZuordnungen(z) })
      : vollbackupApi.teilVorschau(reiter, kennung, anlageId).then((v) => {
        if (ab) return
        setVorschau(v)
        setAuswahl((v.monate ?? []).filter((m) => m.zustand !== 'gleich').map((m) => m.monat))
      })
    holen.catch((e) => { if (!ab) setFehler(e instanceof Error ? e.message : String(e)) })
      .finally(() => { if (!ab) setLaedt(false) })
    return () => { ab = true }
  }, [reiter, kennung, anlageId, stand])

  const zurueckholen = async () => {
    if (reiter === 'zuordnungen') return
    setLaeuft(true)
    setErgebnis(null)
    try {
      const vorher = reiter === 'einstellungen' ? (await vollbackupApi.ergebnis()).gestartet_am : null
      const e = await vollbackupApi.teilZurueckholen(reiter, kennung, anlageId, reiter === 'monatswerte' ? auswahl : null)
      setErgebnis(e)
      if (e.neustart?.erfolg) onNeustart(vorher, e.neustart.kennung)
      else setStand((x) => x + 1)
    } catch (e) {
      setFehler(e instanceof Error ? e.message : String(e))
    } finally {
      setLaeuft(false)
    }
  }

  const sperre = useMemo(() => !vorschau?.moeglich || vorschau.zu_tun === false || (reiter === 'monatswerte' && auswahl.length === 0),
    [vorschau, reiter, auswahl])
  const sprung = (link: string) => { onClose(); navigate(link) }

  return (
    <div className="space-y-3">
      {anlagen.length > 1 && (
        <SegmentControl ariaLabel="Anlage des Vollbackups" value={anlageId == null ? '' : String(anlageId)}
          onChange={(k) => setAnlageId(Number(k))}
          optionen={anlagen.map((a) => ({ key: String(a.id), label: a.name ?? `Anlage ${a.id}` }))} />
      )}
      <SegmentControl ariaLabel="Teil des Vollbackups" value={reiter} onChange={(k) => { setReiter(k); setErgebnis(null) }}
        optionen={REITER} />
      {laedt && <LoadingSpinner />}
      {fehler && <Alert type="error">{fehler}</Alert>}
      {vorschau && <TeilInhalt vorschau={vorschau} auswahl={auswahl} setAuswahl={setAuswahl} />}
      {zuordnungen && <ZuordnungenListe z={zuordnungen} onSprung={sprung} />}
      {ergebnis?.text && <Alert type={ergebnis.status === 'zurueckgeholt' ? 'success' : ergebnis.status === 'nichts_zu_tun' ? 'info' : 'error'}>{ergebnis.text}</Alert>}
      {ergebnis?.gruende?.map((g) => <Alert key={g.code} type="error">{g.text}</Alert>)}
      {reiter !== 'zuordnungen' && vorschau && (
        <div className="flex justify-end">
          <Button onClick={zurueckholen} loading={laeuft} disabled={sperre}>{KNOPF_ZURUECKHOLEN[reiter]}</Button>
        </div>
      )}
    </div>
  )
}
