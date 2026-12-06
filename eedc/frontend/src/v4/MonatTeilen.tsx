/**
 * MonatTeilen — Knopf «Teilen» im Kopf von *Cockpit → Monat* und der Dialog «Monat teilen – <Monat Jahr>»
 * (Bauplan Monatstext und Monatskarte 6.12.2026, Abschnitt 9; Entscheide Gernot 17.11. und 6.12.2026).
 *
 * Der Knopf steht nur in einem vergangenen Monat (die Sicht entscheidet, `CockpitMonatV4.tsx`). Der Dialog holt beim
 * Öffnen den Monatstext (`GET /api/monat-teilen/{id}/text`) und setzt erst nach der Antwort die Adresse der Monatskarte
 * (`…/bild`) — so lesen Text und Bild denselben Community-Wert. **Text und Bild kommen fertig aus dem Backend; der
 * Client rechnet nichts und formatiert keine Zahl.** Fehlt ein Grundwert oder ist einer ein Teilwert, nennt der Dialog
 * den Grund, den das Backend liefert — ohne Text, ohne Bild, ohne Schalter.
 *
 * Schalter und Thema merkt sich der Browser (`eedc-monatstext:schalter`, über `lib/browserSpeicher`). Angezeigt werden
 * nur die Schalter, die das Backend anbietet («Hinweis auf eedc» wirkt immer).
 *
 * Bild speichern je Plattform wie das Diagnose-Paket (`DiagnosePaketDialog.tsx`): im HA-Rahmen außer auf iPhone/iPad
 * Navigation auf die Anhang-Adresse (Android-App, Desktop über Ingress), sonst `downloadFile` (fetch + Blob). Die Adresse
 * ist zustandslos — kein Prüfabruf. Rückfall in den Apps: das Textfeld bleibt auswählbar, das Vorschaubild ist ein echtes
 * `<img>` (lange drücken).
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'
import { Check, Copy, Download, Share2 } from 'lucide-react'
import { Button, FehlerZustand, Modal, SegmentControl, Skeleton, Switch, Textarea } from '../components/ui'
import { useCopyFeedback } from '../hooks/useCopyFeedback'
import { MONAT_NAMEN } from '../lib'
import { liesSpeicher, schreibeSpeicher } from '../lib/browserSpeicher'
import { downloadFile, istAppleMobil, istImHaRahmen } from '../lib/download'
import {
  monatTeilenApi, monatskarteDateiname, monatskarteUrl,
  type MonatskartenThema, type MonatTeilenSchalter, type MonatTeilenText,
} from '../api/monatTeilen'

/** Gedächtnis je Gerät (Schema `eedc-<bereich>:<zweck>`). */
export const SPEICHER_SCHLUESSEL = 'eedc-monatstext:schalter'

type Wahl = MonatTeilenSchalter & { thema: MonatskartenThema }

const VORGABE: Wahl = { bundesland: true, community: true, hinweis: true, euro: false, thema: 'hell' }

/** Gespeicherte Wahl; fehlt sie oder ist sie unlesbar, gelten die Vorgaben (je Feld). */
export function liesWahl(): Wahl {
  const roh = liesSpeicher(SPEICHER_SCHLUESSEL)
  if (!roh) return VORGABE
  try {
    const o = JSON.parse(roh) as Partial<Record<keyof Wahl, unknown>>
    const ja = (k: keyof MonatTeilenSchalter) => (typeof o[k] === 'boolean' ? (o[k] as boolean) : VORGABE[k])
    return {
      bundesland: ja('bundesland'), community: ja('community'), hinweis: ja('hinweis'), euro: ja('euro'),
      thema: o.thema === 'dunkel' ? 'dunkel' : 'hell',
    }
  } catch {
    return VORGABE
  }
}

const THEMEN = [{ key: 'hell', label: 'Hell' }, { key: 'dunkel', label: 'Dunkel' }] as const
const KLASSE_TEXT = 'text-sm text-gray-600 dark:text-gray-400'
const KLASSE_UEBERSCHRIFT = 'text-sm font-medium text-gray-700 dark:text-gray-300'

/**
 * Höhe des Textfelds nach seinem Inhalt (Entscheid Master 6.12.2026): das Feld zeigt immer den ganzen Text, ohne Scrollbalken
 * im Feld — auch nach einem Schalter-Klick und bei umbrochenen Zeilen am Handy (neu gemessen bei jeder Breitenänderung des
 * Fensters). Es bleibt ein auswählbares, schreibgeschütztes Feld; scrollen tut der Dialog. Kein Baustein im Code wächst mit
 * seinem Inhalt (gesucht: `scrollHeight`, `autosize`, `field-sizing`), daher hier.
 */
function useHoeheNachInhalt(ref: RefObject<HTMLTextAreaElement>, text: string | null | undefined) {
  useLayoutEffect(() => {
    const feld = ref.current
    if (!feld) return
    const anpassen = () => {
      feld.style.height = 'auto'
      // scrollHeight ohne Rahmen; der Rahmen (offsetHeight − clientHeight) kommt dazu, sonst bliebe ein Pixel-Scrollbalken.
      feld.style.height = `${feld.scrollHeight + feld.offsetHeight - feld.clientHeight}px`
    }
    anpassen()
    window.addEventListener('resize', anpassen)
    return () => window.removeEventListener('resize', anpassen)
  }, [ref, text])
}

/** Eine Text-Antwort samt den Schaltern, zu denen sie gehört — die Bild-Adresse folgt dieser Antwort, nicht der Auswahl. */
interface Geladen { schalter: MonatTeilenSchalter; daten: MonatTeilenText }

function SchalterZeile({ an, beschriftung, onChange }: { an: boolean; beschriftung: string; onChange: (an: boolean) => void }) {
  return (
    <div className="flex items-center gap-3">
      <Switch checked={an} onChange={onChange} ariaLabel={beschriftung} />
      <span className={KLASSE_TEXT}>{beschriftung}</span>
    </div>
  )
}

function MonatTeilenDialog({ anlageId, jahr, monat, monatTitel }: {
  anlageId: number; jahr: number; monat: number; monatTitel: string
}) {
  const [wahl, setWahl] = useState<Wahl>(liesWahl)
  const [geladen, setGeladen] = useState<Geladen | null>(null)
  const [laedt, setLaedt] = useState(true)
  const [fehler, setFehler] = useState(false)
  const [bildGeladen, setBildGeladen] = useState<string | null>(null)
  const [bildFehler, setBildFehler] = useState<string | null>(null)
  const [rueckmeldung, setRueckmeldung] = useState<string | null>(null)
  const [speichertFehler, setSpeichertFehler] = useState(false)
  const lauf = useRef(0)
  const textfeld = useRef<HTMLTextAreaElement>(null)
  const { istKopiert, kopiere } = useCopyFeedback()
  const { thema, ...schalter } = wahl
  // Nach einem Fehler steht das Feld neu im Baum — `null` dazwischen sorgt dafür, dass die Höhe auch bei gleichem Text neu gemessen wird.
  useHoeheNachInhalt(textfeld, fehler ? null : geladen?.daten.text)

  const lade = useCallback(async (s: MonatTeilenSchalter) => {
    const nr = ++lauf.current
    setLaedt(true)
    setFehler(false)
    try {
      const daten = await monatTeilenApi.getText(anlageId, jahr, monat, s)
      if (nr === lauf.current) setGeladen({ schalter: s, daten })
    } catch {
      if (nr === lauf.current) setFehler(true)
    } finally {
      if (nr === lauf.current) setLaedt(false)
    }
  }, [anlageId, jahr, monat])

  const schalterSchluessel = JSON.stringify(schalter)
  useEffect(() => {
    void lade(JSON.parse(schalterSchluessel) as MonatTeilenSchalter)
  }, [lade, schalterSchluessel])

  const aendere = (teil: Partial<Wahl>) => {
    const neu = { ...wahl, ...teil }
    setWahl(neu)
    setRueckmeldung(null)
    setSpeichertFehler(false)
    schreibeSpeicher(SPEICHER_SCHLUESSEL, JSON.stringify(neu))
  }

  if (fehler) {
    return <FehlerZustand text="Der Monatstext konnte nicht geladen werden." onRetry={() => void lade(schalter)} />
  }
  if (!geladen) {
    // B8 (`check:b8`): Erst-Load als Skeleton in Zielform (Textfeld), der Ladetext steht sichtbar darüber.
    return (
      <div role="status" aria-busy="true" className="space-y-3">
        <p className={KLASSE_TEXT}>Monatstext wird erstellt …</p>
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }
  const d = geladen.daten
  if (!d.verfuegbar) {
    return (
      <div className="space-y-2">
        <p className="text-sm font-medium text-gray-900 dark:text-white">Für {monatTitel} gibt es keinen Monatstext.</p>
        {/* Zeilen wie geliefert, jede in ihrem eigenen Absatz — eine umbrochene lange Zeile läse sich sonst wie ein Fließabsatz
            (Sichtprobe 6.12.: der allgemeine Satz und die Zeile je Größe standen ohne Abstand untereinander). */}
        <div data-testid="monat-teilen-grund" className={`${KLASSE_TEXT} space-y-1.5`}>
          {(d.grund ?? '').split('\n').map((zeile, i) => <p key={i}>{zeile}</p>)}
        </div>
      </div>
    )
  }

  const bildUrl = monatskarteUrl(anlageId, jahr, monat, geladen.schalter, thema)
  const dateiname = monatskarteDateiname(d.bild_dateiname, thema)
  const bildBereit = bildGeladen === bildUrl
  const speichern = async () => {
    setRueckmeldung(null)
    setSpeichertFehler(false)
    if (istImHaRahmen() && !istAppleMobil()) {
      window.location.assign(bildUrl)
      return
    }
    try {
      await downloadFile(bildUrl, dateiname)
      setRueckmeldung(`Heruntergeladen: ${dateiname}`)
    } catch {
      setSpeichertFehler(true)
    }
  }

  return (
    <div className="space-y-5">
      <div className="space-y-2">
        {d.bundesland_angeboten && (
          <SchalterZeile an={wahl.bundesland} beschriftung="Bundesland nennen" onChange={(an) => aendere({ bundesland: an })} />
        )}
        {d.community_angeboten && (
          <SchalterZeile an={wahl.community} beschriftung="Community-Vergleich" onChange={(an) => aendere({ community: an })} />
        )}
        <SchalterZeile an={wahl.hinweis} beschriftung="Hinweis auf eedc" onChange={(an) => aendere({ hinweis: an })} />
        {d.euro_angeboten && (
          <SchalterZeile an={wahl.euro} beschriftung="Monatsergebnis in Euro" onChange={(an) => aendere({ euro: an })} />
        )}
        <div className="flex items-center gap-3 pt-1">
          <span className={KLASSE_TEXT}>Bild:</span>
          <SegmentControl
            optionen={THEMEN} value={thema} size="sm" ariaLabel="Farbschema des Bilds"
            onChange={(t) => aendere({ thema: t })}
          />
        </div>
      </div>

      <div className="space-y-2">
        <h3 className={KLASSE_UEBERSCHRIFT}>Monatstext</h3>
        <Textarea
          ref={textfeld} readOnly rows={1} value={d.text ?? ''} aria-label="Monatstext"
          className="text-sm resize-none overflow-hidden"
        />
        <p className="text-xs text-gray-500 dark:text-gray-400">
          Kein Link, keine Hashtags – der Text passt in Foren und unter Videos.
        </p>
        <Button variant="secondary" size="sm" className="max-sm:w-full" disabled={laedt} onClick={() => void kopiere(d.text ?? '')}>
          {istKopiert()
            ? <><Check className="h-4 w-4 mr-2" /> Kopiert</>
            : <><Copy className="h-4 w-4 mr-2" /> Text kopieren</>}
        </Button>
      </div>

      <div className="space-y-2">
        <h3 className={KLASSE_UEBERSCHRIFT}>Monatskarte</h3>
        {bildFehler === bildUrl ? (
          <p data-testid="monat-teilen-bildfehler" className={KLASSE_TEXT}>
            Das Bild konnte nicht erstellt werden. Den Text kannst du trotzdem kopieren.
          </p>
        ) : (
          <img
            key={bildUrl}
            src={bildUrl}
            alt={`Monatskarte ${monatTitel}`}
            className="block w-full max-w-[360px] aspect-[4/5] rounded-lg border border-gray-200 dark:border-gray-700"
            onLoad={() => setBildGeladen(bildUrl)}
            onError={() => setBildFehler(bildUrl)}
          />
        )}
        <Button variant="secondary" size="sm" className="max-sm:w-full" disabled={!bildBereit} onClick={() => void speichern()}>
          <Download className="h-4 w-4 mr-2" /> Bild speichern
        </Button>
        {rueckmeldung && <p data-testid="monat-teilen-gespeichert" className={KLASSE_TEXT}>{rueckmeldung}</p>}
        {speichertFehler && <p className={KLASSE_TEXT}>Das Bild konnte nicht gespeichert werden.</p>}
      </div>
    </div>
  )
}

/** Knopf «Teilen» für den Kopf von *Cockpit → Monat*; der Dialog lädt erst beim Öffnen. */
export function MonatTeilenKnopf({ anlageId, jahr, monat }: { anlageId: number; jahr: number; monat: number }) {
  const [offen, setOffen] = useState(false)
  const monatTitel = `${MONAT_NAMEN[monat]} ${jahr}`
  return (
    <>
      <Button variant="secondary" size="sm" onClick={() => setOffen(true)}>
        <Share2 className="h-4 w-4 mr-2 max-sm:hidden" /> Teilen
      </Button>
      <Modal isOpen={offen} onClose={() => setOffen(false)} title={`Monat teilen – ${monatTitel}`} size="lg">
        {offen && <MonatTeilenDialog anlageId={anlageId} jahr={jahr} monat={monat} monatTitel={monatTitel} />}
      </Modal>
    </>
  )
}

export default MonatTeilenKnopf
