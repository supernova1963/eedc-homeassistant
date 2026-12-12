/**
 * FokusVollbild — das EINE Fokus/Vollbild-Overlay (IA-V4, Regel 0a).
 *
 * Geteilte SoT für „bildschirmfüllend" (KONZEPT-IA-V4 Z.76): genutzt von der
 * {@link BlockShell} (⤢ je Block) UND der {@link FokusKachel} (⤢ je Karte ohne
 * Block-Stack). Ein Verhalten + ein Look app-weit — keine zweite Kopie.
 *
 * Seit FD (Fokus-Deep-Link) trägt dasselbe Overlay ZWEI Betriebsarten:
 *  • **normal** — geöffnet per ⤢, mit „Zurück", ESC und Einbetten-Knopf;
 *  • **Deep-Link** (`deepLink`) — geöffnet durch `#/…?fokus=<id>`, ohne Ausweg,
 *    gedacht für die Webseiten-Karte eines HA-Dashboards (KONZEPT-FOKUS-DEEPLINK).
 * Es ist bewusst dieselbe Komponente: die Karte im Dashboard soll exakt das
 * zeigen, was der Anwender im Fokus sieht — nicht eine zweite Darstellung, die
 * ihr eigenes Leben führt (Regel 0a).
 *
 * Seit Bau A §A5 (#341/#348) zusätzlich eine **Dialog-Betriebsart** (`dialog`):
 * ein Detail-Fenster, das ÜBER einer Sicht (auch über einem Deep-Link-Vollbild)
 * aufgeht — heute die „Liste mit Balken" einer Energiefluss-Gruppe. Es ist ein
 * gewöhnliches Vollbild mit Ausweg (ESC-Zuhörer und Knopf wie im Normalmodus),
 * nur als Dialog ausgezeichnet. Regel 0a Stufe 2: die Zentrale erweitert statt
 * eines lokalen Nachbaus — `FokusVollbild` trug bis dahin weder `role` noch
 * `aria-modal`, und sein einziger Knopf („Zurück") lag außerhalb des Inhalts.
 */
import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Minimize2, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { SegmentControl } from '../ui'

export function FokusVollbild({
  titel, icon: Icon, farbe, onClose, kopf, tabelle, umschalter, aktionen, deepLink = false, dialog = false, ansichtStart = 'chart',
  children,
}: {
  titel: string
  icon?: LucideIcon
  farbe?: string
  onClose: () => void
  /** D10-2: optionaler Kopf-Slot unter der Titelzeile (z. B. Datums-Navigation der
   *  Seite). Die Seite reicht ihren bestehenden Stepper durch — kein Nav-Neubau. */
  kopf?: ReactNode
  /** Paket CT: Tabellen-Ablesung des Chart-Inhalts (i. d. R. `ChartDatenTabelle`).
   *  Gesetzt → Chart-⇄-Tabelle-Umschalter in der Kopfzeile; der Zugang zur
   *  Chart-Tabelle lebt NUR hier (kein Kartenkopf-Icon, Gernot 2026-07-18).
   *
   *  **Ausnahme (Gernot 12.12.2026, «Weg 2»):** ein Block, dessen Tabelle eine eigene, gepflegte Sicht ist
   *  (`Block.umschalter`, heute «Prognosegüte», «Quellen-Vergleich», «Stände eines Tages»), trägt seinen Umschalter
   *  auch sichtbar im Kopf des Blocks. Dann kommt hier nicht `tabelle`, sondern {@link umschalter}: derselbe Zustand wie
   *  im Block, und der Inhalt (`children`) zeichnet beide Ansichten selbst — die Tabellen-Ansicht ist die gepflegte
   *  Tabelle, nicht `ChartDatenTabelle`. Die Regel vom 18.7. gilt weiter für die Zahlen-Ablesung eines Diagramms. */
  tabelle?: ReactNode
  /** Ausnahme «Weg 2» (siehe {@link tabelle}): der Umschalter des Blocks, von außen geführt (Wahl gemerkt in der
   *  `BlockShell`). Gesetzt → der Umschalter steht in der Kopfzeile, `children` wird in beiden Ansichten gezeigt. */
  umschalter?: { ansicht: 'chart' | 'tabelle'; setAnsicht: (a: 'chart' | 'tabelle') => void }
  /** Zusatz-Aktionen links vom „Zurück" (heute: der Einbetten-Knopf). Im
   *  Deep-Link-Modus NICHT gerendert — dort gibt es keinen Anwender, der eine
   *  Adresse kopieren will, sondern eine Karte in einem fremden Dashboard.
   *
   *  ⚠ Auch als **Funktion** erlaubt: Der Einbetten-Knopf muss wissen, ob gerade
   *  Chart oder Tabelle offen ist (`&ansicht=tabelle`) — und das weiß NUR diese
   *  Komponente, der Zustand liegt hier. Ein reiner Knoten hätte die Adresse
   *  immer mit „Chart" gebaut, auch wenn der Anwender die Tabelle vor sich hat. */
  aktionen?: ReactNode | ((ansicht: 'chart' | 'tabelle') => ReactNode)
  /** FD-1 Deep-Link-Ansicht (`#/…?fokus=<id>`): dieselbe Anzeige, aber **ohne
   *  Ausweg** — kein „Zurück", kein ESC-Zuhörer, keine Unterzeile, keine
   *  Aktionen. Die Sicht dahinter ist nicht gemeint und nicht erreichbar; ein
   *  Knopf, der ins Nichts führt, wäre schlimmer als keiner.
   *  Chart⇄Tabelle und der `kopf`-Slot (Zeitraum-Nav) bleiben bedienbar. */
  deepLink?: boolean
  /** Bau A §A5 — Dialog-Betriebsart für ein Detail-Fenster ÜBER einer Sicht
   *  (Default `false`: jeder bestehende Nutzer rendert unverändert).
   *  Gesetzt → die Fläche ist `role="dialog"` + `aria-modal`, ihr zugänglicher
   *  Name ist der Titel (`aria-labelledby` → die Überschrift); statt „Fokus /
   *  Vollbild" + „Zurück" trägt der Kopf einen Knopf „Schließen", der beim
   *  Öffnen den Fokus bekommt. ESC-Zuhörer wie im Normalmodus. Nicht mit
   *  `deepLink` kombinieren — ein Dialog hat immer einen Ausweg. */
  dialog?: boolean
  /** CT-5: Start-Ablesung (`?ansicht=tabelle`). Wirkt nur beim Öffnen — danach
   *  entscheidet der Umschalter, die Adresse wird nicht zurückgeschrieben. */
  ansichtStart?: 'chart' | 'tabelle'
  children: ReactNode
}) {
  // Flüchtig wie der Fokus selbst: jedes Öffnen startet beim Chart — außer der
  // Deep-Link nennt die Tabelle (`ansichtStart`), dann beginnt es dort.
  const [eigeneAnsicht, setEigeneAnsicht] = useState<'chart' | 'tabelle'>(ansichtStart)
  // «Weg 2»: der Umschalter eines Blocks mit gepflegter Tabelle wird von außen geführt (derselbe Zustand wie im Block).
  const ansicht = umschalter?.ansicht ?? eigeneAnsicht
  const setAnsicht = umschalter?.setAnsicht ?? setEigeneAnsicht
  const titelId = useId()
  const schliessenRef = useRef<HTMLButtonElement>(null)
  // Dialog: der Fokus steht beim Öffnen auf „Schließen" (Muster „Liste mit
  // Balken"). Die Rückgabe an das auslösende Element macht der Aufrufer — nur er
  // kennt es.
  useEffect(() => {
    if (dialog) schliessenRef.current?.focus()
  }, [dialog])

  // Schließen-Konvention (Style-Guide B16, Gernot 2026-07-17): ESC schließt. Einen
  // Backdrop-Klick gibt es hier bewusst NICHT — das Overlay ist deckend, es gibt kein
  // Daneben. Der Zuhörer hängt am Mount, nicht an einem `isOpen`: die Komponente ist
  // entweder gerendert oder gar nicht da (Muster wie `infothek/DateiLightbox`).
  //
  // ⚠ Warum aufgeschoben und nicht sofort geschlossen wird: Zuhörer auf `document`
  // laufen in Registrierungs-Reihenfolge. Das Vollbild steht zuerst, ein SPÄTER
  // geöffnetes Overlay darin (der `DatumPicker` im `kopf`-Slot von Cockpit/Tag und
  // /Monat, ein `ui/Modal`) läuft also NACH uns. Würden wir sofort schließen, nähme
  // ESC dem Nutzer beides auf einmal: Picker UND Vollbild. Wer die Taste verbraucht,
  // ruft `preventDefault()`; wir entscheiden erst, wenn alle Zuhörer dran waren.
  //
  // ⛔ `setTimeout`, NICHT `queueMicrotask` — am 2026-08-28 an der Box gemessen: Chrome
  // fährt nach JEDEM Zuhörer einen Microtask-Checkpoint, ein Microtask läuft dort also
  // VOR dem nächsten Zuhörer und sieht dessen `preventDefault` nicht. jsdom tut das
  // nicht: die Vitest-Probe war grün, während die Anwendung Picker und Vollbild
  // gemeinsam schloss. Ein Makrotask läuft in beiden erst nach der ganzen Zustellung.
  //
  // ⛔ Im Deep-Link-Modus wird gar nicht erst registriert (der `setTimeout`-
  // Mechanismus darunter bleibt unberührt): ESC hätte dort nichts zu schließen —
  // die Karte im HA-Dashboard würde auf die nackte Sicht zurückfallen, die der
  // Deep-Link gerade NICHT zeigen soll.
  useEffect(() => {
    if (deepLink) return
    const beiTaste = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      setTimeout(() => { if (!e.defaultPrevented) onClose() }, 0)
    }
    document.addEventListener('keydown', beiTaste)
    return () => document.removeEventListener('keydown', beiTaste)
  }, [onClose, deepLink])

  // D10-1 (detLAN R10): Portal an `document.body`. Ein Ancestor der Block-Zone
  // erzeugt einen Containing-Block (transform/filter/backdrop-blur/contain) → ein
  // `fixed inset-0` klemmt sonst relativ dazu statt zum Viewport (Sliver oben).
  // Das Overlay an `body` zu hängen löst das app-weit (kein Ancestor mehr).
  // A9-Ausnahme (check:scrollschatten-Allowlist): das Vollbild-Overlay IST im
  // Fokus-Modus die Seite — Seiten-Scroller behalten den nativen Balken (wie
  // LayoutV4/ViewShell); der ScrollSchatten-Fade gilt für Inhalts-Container.
  const overlay = (
    <div
      className="fixed inset-0 z-50 bg-white dark:bg-gray-900 flex flex-col p-3 sm:p-6 gap-3 overflow-auto"
      {...(dialog ? { role: 'dialog', 'aria-modal': true, 'aria-labelledby': titelId } : {})}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 id={dialog ? titelId : undefined} className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
          {Icon && <Icon className={`h-5 w-5 ${farbe ?? ''}`} />}
          {titel}
          {!deepLink && !dialog && (
            <span className="text-xs font-normal text-gray-400 dark:text-gray-500">Fokus / Vollbild</span>
          )}
        </h2>
        <div className="flex items-center gap-2">
          {(tabelle != null || umschalter != null) && (
            <SegmentControl
              ariaLabel="Darstellung"
              size="sm"
              optionen={[
                { key: 'chart', label: 'Diagramm' },
                { key: 'tabelle', label: 'Tabelle' },
              ]}
              value={ansicht}
              onChange={setAnsicht}
            />
          )}
          {!deepLink && (typeof aktionen === 'function' ? aktionen(ansicht) : aktionen)}
          {!deepLink && (
            // EIN Knopf für beide Betriebsarten (Roh-Control-Freeze: 1): im
            // Normalmodus „Zurück", im Dialog „Schließen" mit dem Anfangsfokus.
            <button
              ref={dialog ? schliessenRef : undefined}
              type="button"
              onClick={onClose}
              className={`min-h-[44px] flex items-center gap-2 px-3 rounded-lg text-sm font-medium bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700${dialog ? ' focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500' : ''}`}
            >
              {dialog
                ? <><X className="h-4 w-4" /> Schließen</>
                : <><Minimize2 className="h-4 w-4" /> Zurück</>}
            </button>
          )}
        </div>
      </div>
      {kopf != null && <div className="flex-shrink-0">{kopf}</div>}
      <div className="flex-1 min-h-0">
        {tabelle != null && ansicht === 'tabelle' ? tabelle : children}
      </div>
    </div>
  )
  return typeof document !== 'undefined' ? createPortal(overlay, document.body) : overlay
}
