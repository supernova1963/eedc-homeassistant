/**
 * BlockShell — rendert eine Liste universeller {@link Block}s mit Einklappen,
 * Fokus/Vollbild und (optional) ↑↓-Reihenfolge; merkt Klapp-/Reihenfolge-
 * Zustand pro Sicht in localStorage — sobald der Anwender ihn selbst stellt
 * (vorher gelten Block-Liste und `defaultOpen`, auch für später erscheinende Blöcke).
 *
 * Promoviert aus `components/preview/IASkeleton.tsx` (dort `BloeckeView`).
 * Hier die echte, getestete Variante für den IA-v4-Routenbaum.
 *
 * Wächter-Ausnahme: die rohen <button> (Klapp-/Fokus-/Park-Mechanik) SIND die
 * Infra-Implementierung — check:v4-migration-Infra-Allowlist (Regel 0a Fall 3,
 * Gernot-Freigabe 2026-07-11).
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowUp, ArrowDown, ChevronDown, ChevronsDown, ChevronsUp, Maximize2, RotateCcw,
} from 'lucide-react'
import type { Block, BlockAnsicht } from './types'
import { FokusVollbild } from './FokusVollbild'
import { FokusFehltOverlay } from './FokusFehlt'
import { EinbettenKnopf } from './EinbettenKnopf'
import { useDeepLinkFokus } from '../../hooks/useDeepLinkFokus'
import { SegmentControl } from '../ui'

// ─── Persistenz Klappzustand + Reihenfolge (detLAN #243 A4) ───────────────────
const LS_PREFIX = 'eedc-bloecke:'
/** `tabelle`: Blöcke mit Umschalter («Weg 2», `Block.umschalter`), an denen der Anwender «Tabelle» gewählt hat — gemerkt wie
 *  der Klapp-Zustand (Gernot 12.12.2026); ohne Eintrag gilt das Diagramm. */
interface BlockState { order?: string[]; zu?: string[]; tabelle?: string[] }

/** Beschriftung des Umschalters im Kopf eines Blocks («Weg 2»). Im Fokus/Vollbild trägt derselbe Umschalter die Beschriftung
 *  des Overlays («Chart | Tabelle»). */
const UMSCHALTER_OPTIONEN = [
  { key: 'chart', label: 'Diagramm' },
  { key: 'tabelle', label: 'Tabelle' },
] as const satisfies readonly { key: BlockAnsicht; label: string }[]

export function ladeBlockState(key: string): BlockState {
  try {
    const raw = localStorage.getItem(LS_PREFIX + key)
    return raw ? (JSON.parse(raw) as BlockState) : {}
  } catch {
    return {}
  }
}
/** Schreibt nur die übergebenen Teile (`order`, `zu` und/oder `tabelle`); die anderen bleiben, wie sie gespeichert sind. */
export function speichereBlockState(key: string, state: BlockState) {
  try {
    localStorage.setItem(LS_PREFIX + key, JSON.stringify({ ...ladeBlockState(key), ...state }))
  } catch {
    /* localStorage nicht verfügbar (Privatmodus o. Ä.) — Persistenz still überspringen */
  }
}
function loescheBlockState(key: string) {
  try {
    localStorage.removeItem(LS_PREFIX + key)
  } catch {
    /* wie oben */
  }
}

/** Setzt jede ID aus `neue` hinter ihren nächsten Vorgänger in der Block-Liste `ids`, der schon in `liste` steht (sonst
 *  an den Anfang) — dieselbe Regel wie für neue Blöcke ohne gespeicherte Reihenfolge. */
function reiheEin(liste: string[], neue: string[], ids: string[]): string[] {
  const next = [...liste]
  for (const id of neue) {
    const vorgaenger = ids.slice(0, ids.indexOf(id)).reverse().find((v) => next.includes(v))
    next.splice(vorgaenger === undefined ? 0 : next.indexOf(vorgaenger) + 1, 0, id)
  }
  return next
}

export function BlockShell({
  bloecke,
  sortierbar = false,
  persistKey,
  fokusKopf,
  oeffneBeimMount,
  oeffnenAnlass,
  voranstellen,
  einreihen,
  einbettenZusatz,
}: {
  bloecke: Block[]
  sortierbar?: boolean
  persistKey: string
  /** D10-2: Kopf-Slot, der im Fokus/Vollbild oben mitläuft (z. B. die Datums-Nav
   *  der Seite). Reicht ihn an {@link FokusVollbild} durch — kein Nav-Neubau.
   *  Als Funktion bekommt er die ID des fokussierten Blocks und gibt den Kopf nur
   *  für die Blöcke, die einen brauchen (Prognose-Seite: die Wahl von Zeitraum und
   *  Stand im Vollbild «Quellen-Vergleich»); er bleibt stehen, wenn der Block für
   *  die Wahl wegfällt. */
  fokusKopf?: import('react').ReactNode | ((fokusId: string) => import('react').ReactNode)
  /** Deep-Link-Öffner (B5): klappt diesen Block beim Landen auf, auch wenn der
   *  gemerkte Zustand „zu" war (überstimmt Persistenz) — z. B. Fusszeile →
   *  Monatsabschluss öffnet den Monatsdaten-Block, damit dessen Form sichtbar
   *  wird. Ändert sich der Wert, wird erneut aufgeklappt. */
  oeffneBeimMount?: string
  /** #440: Anlass des Öffnens — der `location.key` der Navigation. Ändert er sich, klappt {@link oeffneBeimMount}
   *  erneut auf, auch wenn der Block-Parameter gleich blieb (zweiter Klick auf «Beheben», nachdem der Anwender den
   *  Block wieder zugeklappt hat). Der gemerkte Klapp-Zustand ändert sich dabei nur um diesen einen Block. */
  oeffnenAnlass?: string
  /** P-433-2 (E-P2-7): Block-IDs, die als NEUE ID **vorn** statt hinten in eine
   *  gespeicherte Reihenfolge kommen — ein Block, den das Konzept „oberster Block"
   *  nennt («Überblick»), stünde bei Bestandsanwendern sonst unten (bis
   *  3.12.2026 wurde die Reihenfolge schon beim ersten Besuch gespeichert;
   *  ohne gespeicherte Reihenfolge gilt die Block-Liste). Wirkt nur beim
   *  ersten Auftauchen der ID; wer ihn danach verschiebt, behält seine Wahl. */
  voranstellen?: string[]
  /** Block-IDs, die als NEUE ID in einer gespeicherten Reihenfolge hinter ihren Vorgänger der Block-Liste kommen statt
   *  ans Ende — für einen Block, der aus einem bestehenden herausgelöst wurde und an dessen Stelle stehen soll
   *  (Sonnenbahn, 12.12.2026). Wirkt nur beim ersten Auftauchen der ID; wer ihn danach verschiebt, behält seine Wahl. */
  einreihen?: string[]
  /** Nachlauf 4.2.1 N5: weitere Parameter für die Adresse von «Link / Einbetten» (z. B. `{ geraet: '31' }` auf einer
   *  Typ-Seite mit mehreren Geräten) — reicht sie an {@link EinbettenKnopf} durch. */
  einbettenZusatz?: Record<string, string>
}) {
  const ids = useMemo(() => bloecke.map((b) => b.id), [bloecke])
  // Gespeicherter Zustand beim Öffnen der Sicht — einmal gelesen.
  const [start] = useState<BlockState>(() => ladeBlockState(persistKey))
  // Gemerkt wird nur, was der Anwender selbst gestellt hat (Entscheid Gernot 3.12.2026): Klapp-Zustand nach einem Klapp-Klick,
  // Reihenfolge nach einem Verschieben — je für sich. Ein schon gespeicherter Teil wird wie bisher bei jeder Änderung
  // nachgeschrieben. Vorher schrieb schon der erste Render, und ein Zwischen-Render ohne die späten Blöcke wurde zum «Zustand».
  const gemerkt = useRef({ order: start.order !== undefined, zu: start.zu !== undefined, tabelle: start.tabelle !== undefined })
  // Ein Block, den diese Instanz zum ersten Mal sieht (er kommt mit einem späteren Abruf oder beim Blättern), folgt seiner
  // Voreinstellung (`defaultOpen === false` ⇒ zu), solange beim Öffnen der Sicht kein Klapp-Zustand gespeichert war — sonst
  // hinge das Bild davon ab, ob seine Antwort vor oder nach dem ersten Render kam. Mit gespeichertem Zustand wie bisher.
  const voreinstellungFuerNeue = useRef(start.zu === undefined)
  const gesehen = useRef<Set<string>>(new Set(ids))
  const [order, setOrder] = useState<string[]>(() => {
    const gespeichert = start.order
    if (!gespeichert) return ids
    // Lücken-fest (detLAN-Vollbild-Bug 2026-06-30): die gespeicherte Reihenfolge
    // VOLLSTÄNDIG behalten — auch IDs, die gerade nicht in der Liste sind (z. B.
    // Blöcke eines Lücken-Tags, die zurückkommen) —, nur neue IDs hinten anhängen.
    // Niemals IDs wegwerfen → ein vorübergehend reduziertes `bloecke` kann die
    // Reihenfolge nicht zerstören.
    const neu = ids.filter((id) => !gespeichert.includes(id))
    const vorn = neu.filter((id) => voranstellen?.includes(id))
    return reiheEin([...vorn, ...gespeichert, ...neu.filter((id) => !vorn.includes(id) && !einreihen?.includes(id))],
      neu.filter((id) => einreihen?.includes(id) && !vorn.includes(id)), ids)
  })
  const [zu, setZu] = useState<Set<string>>(() => {
    // D14-2: Klapp-Zustand wird überall gemerkt (die A3-Flüchtigkeit der
    // Einstellungen ist zurückgenommen — detLAN #113, Gernot-Entscheid).
    const gespeichert = start.zu
    return gespeichert
      ? new Set(gespeichert)  // Lücken-fest: Klappzustand auch absenter Blöcke behalten
      : new Set(bloecke.filter((b) => b.defaultOpen === false).map((b) => b.id))
  })
  // B5-Deep-Link: gewünschten Block beim Landen/Änderung aufklappen (überstimmt
  // den gemerkten „zu"-Zustand), damit ein extern angesteuerter Block (mit seiner
  // Form/Inhalt) tatsächlich mountet. #440: auch bei jeder neuen Navigation
  // (`oeffnenAnlass`), nicht nur bei geändertem Parameter.
  useEffect(() => {
    if (!oeffneBeimMount) return
    setZu((prev) => {
      if (!prev.has(oeffneBeimMount)) return prev
      const next = new Set(prev)
      next.delete(oeffneBeimMount)
      return next
    })
  }, [oeffneBeimMount, oeffnenAnlass])

  // «Weg 2»: die Blöcke mit Umschalter, an denen «Tabelle» gewählt ist (Lücken-fest wie `zu`: IDs absenter Blöcke bleiben).
  const [tabelleWahl, setTabelleWahl] = useState<Set<string>>(() => new Set(start.tabelle ?? []))
  const ansichtVon = (id: string): BlockAnsicht => (tabelleWahl.has(id) ? 'tabelle' : 'chart')
  const stelleAnsicht = (id: string, ansicht: BlockAnsicht) => {
    const next = new Set(tabelleWahl)
    if (ansicht === 'tabelle') next.add(id)
    else next.delete(id)
    gemerkt.current.tabelle = true
    setTabelleWahl(next)
  }

  const [fokusState, setFokus] = useState<string | null>(null)
  // FD-1: Ein `#/<sicht>?fokus=<block-id>` öffnet diesen Block beim Laden — als
  // Deep-Link-Ansicht (kein Zurück, kein ESC, Park read-only). Der Parameter ist
  // ein EINGANG, kein Spiegel: ⤢ und „Zurück" schreiben die Adresse nicht.
  const deep = useDeepLinkFokus()
  // Deep-Link-Ansicht eines Blocks mit Umschalter: die Adresse (`&ansicht=tabelle`) nennt den Start, gemerkt wird nichts —
  // die Karte im HA-Dashboard soll zeigen, was bestellt ist, nicht die Wahl des Anwenders am Gerät.
  const [deepAnsicht, setDeepAnsicht] = useState<BlockAnsicht>(deep.ansicht)
  // Letzte Meta des fokussierten Blocks — damit das Vollbild Titel/Icon behält,
  // falls der Block kurzzeitig aus der Liste fällt (Lücken-Tag).
  const lastFokusMeta = useRef<Pick<Block, 'title' | 'icon' | 'farbe'> | null>(null)
  const byId = useMemo(() => Object.fromEntries(bloecke.map((b) => [b.id, b] as const)), [bloecke])

  // ⛔ Der Deep-Link-Fokus wird JE RENDER abgeleitet — NIE als `useState`-
  // Initialisierer. Mehrere Blöcke entstehen erst mit einem ZWEITEN Abruf (`co2`
  // auf Jahr, `zaehlerstaende`, die Auswertungs-Blöcke des Monats, `bilanz` an
  // einem Lücken-Tag): beim ersten Render stehen sie nicht in `byId`. Ein
  // Initialisierer wird nie neu ausgewertet — das Overlay verschwände, und in
  // der Webseiten-Karte stünde die normale Sicht statt der bestellten Anzeige.
  // Der lokale State bleibt für den normalen Betrieb unverändert zuständig.
  const fokus = deep.deepLink
    ? (deep.fokusId != null && deep.fokusId in byId ? deep.fokusId : null)
    : fokusState

  // Sichtbare Blöcke in gemerkter Reihenfolge — absente Lücken-Tag-/Komponenten-IDs
  // (z. B. E-Mobilität nur an manchen Tagen) rausgefiltert. Basis fürs Rendering UND
  // fürs ID-basierte Verschieben (R13-1).
  const ordered = useMemo(
    () => order.map((id) => byId[id]).filter(Boolean) as Block[],
    [order, byId],
  )

  // Neu auftauchende Block-IDs. Ein neuer Block kommt erst mit diesem Effekt in `order` und wird vorher nicht gezeigt —
  // Klapp-Zustand und Platz stehen also schon beim ersten Zeigen fest.
  useEffect(() => {
    const unbekannt = ids.filter((id) => !gesehen.current.has(id))
    unbekannt.forEach((id) => gesehen.current.add(id))
    if (voreinstellungFuerNeue.current) {
      // Nur IDs, die diese Instanz noch nicht gesehen hat — was der Anwender schon gestellt hat, bleibt. Der per
      // Deep-Link angesteuerte Block bleibt offen, auch wenn er spät kommt.
      const einklappen = unbekannt.filter((id) => byId[id]?.defaultOpen === false && id !== oeffneBeimMount)
      if (einklappen.length) setZu((prev) => new Set([...prev, ...einklappen]))
    }
    setOrder((prev) => {
      // Lücken-fest: vorhandene Position behalten, NIE entfernen — verschwundene Blöcke eines Lücken-Tags kommen an ihrer
      // Stelle zurück (kein „nur noch ein Block").
      const neu = ids.filter((id) => !prev.includes(id))
      if (!neu.length) return prev
      if (!gemerkt.current.order) {
        // Ohne gespeicherte Reihenfolge kommt ein neuer Block an seine Stelle der Block-Liste der Sicht (hinter seinen
        // Vorgänger dort) — unabhängig davon, welche Antwort zuerst kam.
        const next = [...prev]
        for (const id of neu) {
          const vorgaenger = ids.slice(0, ids.indexOf(id)).reverse().find((v) => next.includes(v))
          next.splice(vorgaenger === undefined ? 0 : next.indexOf(vorgaenger) + 1, 0, id)
        }
        return next
      }
      // Mit gespeicherter Reihenfolge wie bisher: neue IDs hinten anhängen (bzw. vorn, `voranstellen`; hinter den
      // Vorgänger, `einreihen`).
      const vorn = neu.filter((id) => voranstellen?.includes(id))
      return reiheEin([...vorn, ...prev, ...neu.filter((id) => !vorn.includes(id) && !einreihen?.includes(id))],
        neu.filter((id) => einreihen?.includes(id) && !vorn.includes(id)), ids)
    })
  }, [ids, byId, voranstellen, einreihen, oeffneBeimMount])

  // Default-Klappzustand (defaultOpen === false → eingeklappt) für den Reset.
  const defaultZu = useMemo(
    () => bloecke.filter((b) => b.defaultOpen === false).map((b) => b.id),
    [bloecke],
  )
  const istDefault = useMemo(() => {
    // Nur die aktuell SICHTBAREN Blöcke vergleichen (absente Lücken-Tag-IDs in
    // order/zu zählen nicht als „verändert").
    const sichtbar = order.filter((id) => ids.includes(id))
    const sameOrder = sichtbar.length === ids.length && sichtbar.every((id, i) => id === ids[i])
    const sichtbarZu = [...zu].filter((id) => ids.includes(id))
    const sameZu = sichtbarZu.length === defaultZu.length && defaultZu.every((id) => zu.has(id))
    return sameOrder && sameZu && ![...tabelleWahl].some((id) => ids.includes(id))
  }, [order, ids, zu, defaultZu, tabelleWahl])
  const zuruecksetzen = () => {
    // «zurücksetzen» = wie eine Sicht, in der der Anwender nichts gestellt hat: nichts mehr gespeichert, Block-Liste der
    // Sicht, Voreinstellungen — auch für Blöcke, die danach erst erscheinen.
    gemerkt.current = { order: false, zu: false, tabelle: false }
    voreinstellungFuerNeue.current = true
    gesehen.current = new Set(ids)
    loescheBlockState(persistKey)
    // Aktuelle Blöcke in Natur-Reihenfolge nach vorn; absente (Lücken-Tag-)IDs dahinter.
    setOrder([...ids, ...order.filter((id) => !ids.includes(id))])
    setZu(new Set(defaultZu))
    setTabelleWahl(new Set())
    setFokus(null)
  }

  // R14-5 (Rainer #114, Gernot-Entscheid): „alle aufklappen / alle zuklappen" als
  // Kompromiss neben „zurücksetzen" — hilft, die mühsam erstellte Sortierung zu
  // erhalten (Reset=Standard bleibt unverändert). Lücken-fest: der Klappzustand
  // absenter Block-IDs bleibt erhalten, es werden nur die sichtbaren geändert.
  const stelleZu = (next: Set<string>) => {
    gemerkt.current.zu = true
    setZu(next)
  }
  const alleAufklappen = () => stelleZu(new Set([...zu].filter((id) => !ids.includes(id))))
  const alleZuklappen = () => stelleZu(new Set([...zu, ...ids]))

  // Pro Sicht merken — nur die Teile, die der Anwender gestellt hat (bzw. die schon gespeichert waren).
  useEffect(() => {
    const teil: BlockState = {}
    if (gemerkt.current.order) teil.order = order
    if (gemerkt.current.zu) teil.zu = [...zu]
    if (gemerkt.current.tabelle) teil.tabelle = [...tabelleWahl]
    if (teil.order || teil.zu || teil.tabelle) speichereBlockState(persistKey, teil)
  }, [persistKey, order, zu, tabelleWahl])

  // R13-1 (Rainer #101): `i` ist der Index der SICHTBAREN Liste (`ordered`); die
  // persistierte `order` kann absente IDs enthalten (order.length > ordered.length).
  // Deshalb NICHT order[i]↔order[i±1] tauschen (trifft falsche/unsichtbare Blöcke),
  // sondern die beiden sichtbaren Nachbarn PER ID in `order` vertauschen — absente
  // IDs bleiben an ihrer Stelle.
  const verschieben = (i: number, r: -1 | 1) => {
    const ziel = i + r
    if (ziel < 0 || ziel >= ordered.length) return
    const a = order.indexOf(ordered[i].id)
    const b = order.indexOf(ordered[ziel].id)
    if (a < 0 || b < 0) return
    const next = [...order]
    ;[next[a], next[b]] = [next[b], next[a]]
    gemerkt.current.order = true
    setOrder(next)
  }
  const toggle = (id: string) => {
    const next = new Set(zu)
    next.has(id) ? next.delete(id) : next.add(id)
    stelleZu(next)
  }

  // ── Fokus/Vollbild: nur dieser Block, bildschirmfüllend (geteiltes Overlay) ──
  // Lücken-fest (detLAN 2026-06-30): Das Vollbild bleibt OFFEN, auch wenn der
  // fokussierte Block kurzzeitig aus `bloecke` fällt (Navigation auf einen Tag
  // ohne Daten). Statt zurückzuspringen zeigt es einen „keine Daten"-Hinweis +
  // die durchlaufende Datums-Nav (fokusKopf) — der Nutzer kann im Vollbild
  // weiterblättern, und sobald der Block zurückkommt, rendert er wieder.
  const kopfFuer = (id: string) => (typeof fokusKopf === 'function' ? fokusKopf(id) : fokusKopf)
  if (fokus) {
    const b = byId[fokus]
    if (b) lastFokusMeta.current = { title: b.title, icon: b.icon, farbe: b.farbe }
    const meta = b ?? lastFokusMeta.current
    if (meta) {
      // «Weg 2»: Block mit Umschalter — derselbe Zustand wie im Kopf des Blocks (im Deep-Link der Start aus der Adresse).
      const umschalter = b?.umschalter
        ? (deep.deepLink
          ? { ansicht: deepAnsicht, setAnsicht: setDeepAnsicht }
          : { ansicht: ansichtVon(b.id), setAnsicht: (a: BlockAnsicht) => stelleAnsicht(b.id, a) })
        : undefined
      return (
        <FokusVollbild
          titel={meta.title} icon={meta.icon} farbe={meta.farbe} kopf={kopfFuer(fokus)}
          tabelle={b?.umschalter ? undefined : b?.renderTabelle?.()}
          umschalter={umschalter}
          deepLink={deep.deepLink}
          ansichtStart={deep.deepLink ? deep.ansicht : 'chart'}
          // FD-2: „Link / Einbetten" — die Adresse dieser Anzeige für eine
          // Webseiten-Karte im HA-Dashboard. Als Funktion, weil sie die gerade
          // offene Ablesung (Chart/Tabelle) mit aufnimmt.
          aktionen={(ansicht) => <EinbettenKnopf fokusId={fokus} ansicht={ansicht} zusatz={einbettenZusatz} />}
          onClose={() => setFokus(null)}
        >
          {b
            ? b.render(true, umschalter?.ansicht ?? 'chart')
            : (
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Für diesen Zeitraum liegen keine Daten vor. Wähle über die Navigation oben einen Zeitraum mit Messwerten – oder schließe die Vollansicht.
              </p>
            )}
        </FokusVollbild>
      )
    }
  }

  // FD-5 (Degradation): Der Deep-Link nennt eine ID, die es hier nicht gibt —
  // unbekannt, umbenannt, an diesem Zeitraum ohne Daten oder vollständig
  // geparkt. Statt der nackten Sicht steht das Hinweis-Overlay da; die
  // Zeitraum-Nav läuft mit, und sobald der Block auftaucht (zweiter Abruf,
  // anderer Tag), greift der Zweig darüber im SELBEN Render.
  //
  // ⚠ BlockShell hat keinen Skeleton-Fall (der sitzt in den Sichten VOR dem
  // Mount) — der Hinweis kann also kurz vor einem Nachzügler stehen. Das ist
  // die ehrliche Form: lieber eine Sekunde „gibt es nicht", als dauerhaft
  // etwas anderes zu zeigen als bestellt.
  if (deep.deepLink && deep.fokusId != null) {
    return <FokusFehltOverlay fokusId={deep.fokusId} kopf={kopfFuer(deep.fokusId)} mitZeitraum />
  }

  // D7-4 (detLAN R7): KEIN Eigen-Padding/-max-width mehr — die konsumierende Sicht
  // ist der EINE Padding-Owner (`p-3 sm:p-6 max-w-[1920px] mx-auto`). Vorher paddete
  // BlockShell zusätzlich → Doppel-Padding (Blöcke schmaler als Kopf/Parkplatz,
  // Mobil-Platzverlust). Jetzt richten sich Kopf, Blöcke und Parkplatz an EINER Kante aus.
  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-400 dark:text-gray-500 flex flex-wrap items-center gap-x-1">
        <span>
          Jeder Block: <ChevronDown className="inline h-3 w-3" /> einklappen
          {/* D14-16: ⤢ ist < 640 px ausgeblendet → Hinweis-Fragment ebenso. */}
          <span className="max-sm:hidden">
            {' '}· <Maximize2 className="inline h-3 w-3" /> Fokus/Vollbild
          </span>
          {sortierbar && (
            <>
              {' '}· <ArrowUp className="inline h-3 w-3" />
              <ArrowDown className="inline h-3 w-3" /> verschieben
            </>
          )}{' '}
          · Zustand bleibt gemerkt
        </span>
        {/* R14-5: einmal pro Seite — erhält die Sortierung (im Gegensatz zum Reset). */}
        <button
          type="button"
          onClick={alleAufklappen}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-gray-500 hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700/50 transition-colors"
        >
          <ChevronsDown className="h-3 w-3" /> alle aufklappen
        </button>
        <button
          type="button"
          onClick={alleZuklappen}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-gray-500 hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700/50 transition-colors"
        >
          <ChevronsUp className="h-3 w-3" /> alle zuklappen
        </button>
        {!istDefault && (
          <button
            type="button"
            onClick={zuruecksetzen}
            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-gray-500 hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700/50 transition-colors"
          >
            <RotateCcw className="h-3 w-3" /> zurücksetzen
          </button>
        )}
      </p>
      {ordered.map((b, i) => {
        const istZu = zu.has(b.id)
        return (
          <section
            key={b.id}
            className="rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 overflow-hidden"
          >
            <div className={b.umschalter ? 'flex flex-wrap sm:flex-nowrap items-center gap-2 px-3 min-h-[44px]' : 'flex items-center gap-2 px-3 min-h-[44px]'}>
              <button
                type="button"
                onClick={() => toggle(b.id)}
                className="flex-1 flex items-center gap-2 text-left py-2 min-w-0"
              >
                {b.icon && <b.icon className={`h-4 w-4 flex-shrink-0 ${b.farbe ?? 'text-gray-400 dark:text-gray-500'}`} />}
                {/* D13-6: Kopfzeile bleibt EINZEILIG — Titel truncatet als letzte
                    Reserve, damit er (mit Badge + langem Untertitel) mobil NIE über
                    die ↑↓⤢⌄-Controls läuft. Der Untertitel schrumpft zuerst
                    (starkes flex-shrink), der Titel behält Vorrang. */}
                <span className="text-sm font-semibold text-gray-900 dark:text-white truncate min-w-0">{b.title}</span>
                {b.summary && <span className="text-xs text-gray-400 dark:text-gray-500 truncate min-w-0 [flex-shrink:100]">{b.summary}</span>}
              </button>
              {b.umschalter && !istZu && (
                // «Weg 2» (Gernot 12.12.2026): der Umschalter sichtbar im Kopf — nur am offenen Block, wo er etwas umschaltet.
                // Unter `sm` eine eigene Zeile unter dem Titel (gemessen 12.12.2026: bei 320 px drückte er den Titel auf 0 px).
                <div className="order-last basis-full pb-2 sm:order-none sm:basis-auto sm:pb-0 flex-shrink-0">
                  <SegmentControl
                    ariaLabel={`Darstellung ${b.title}`} size="sm"
                    optionen={UMSCHALTER_OPTIONEN} value={ansichtVon(b.id)} onChange={(a) => stelleAnsicht(b.id, a)}
                  />
                </div>
              )}
              {b.badge && <div className="flex-shrink-0">{b.badge}</div>}
              <div className="flex items-center gap-0.5 flex-shrink-0">
                {sortierbar && (
                  <>
                    <button
                      type="button"
                      onClick={() => verschieben(i, -1)}
                      disabled={i === 0}
                      aria-label="nach oben"
                      className="p-2 rounded text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 disabled:opacity-30 disabled:cursor-default"
                    >
                      <ArrowUp className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => verschieben(i, 1)}
                      disabled={i === ordered.length - 1}
                      aria-label="nach unten"
                      className="p-2 rounded text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 disabled:opacity-30 disabled:cursor-default"
                    >
                      <ArrowDown className="h-4 w-4" />
                    </button>
                  </>
                )}
                {/* D14-16: „Vergrößern" unter 640 px ausblenden (nicht entfernen). */}
                <button
                  type="button"
                  onClick={() => setFokus(b.id)}
                  aria-label="Fokus / Vollbild"
                  className="max-sm:hidden p-2 rounded text-gray-400 hover:text-gray-700 dark:hover:text-gray-200"
                >
                  <Maximize2 className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => toggle(b.id)}
                  aria-label={istZu ? 'aufklappen' : 'einklappen'}
                  className="p-2 rounded text-gray-400 hover:text-gray-700 dark:hover:text-gray-200"
                >
                  <ChevronDown className={`h-4 w-4 transition-transform ${istZu ? '-rotate-90' : ''}`} />
                </button>
              </div>
            </div>
            {!istZu && <div className="px-3 pb-3">{b.render(false, b.umschalter ? ansichtVon(b.id) : 'chart')}</div>}
          </section>
        )
      })}
    </div>
  )
}
