/**
 * Tagesleiste — eine Zeitachse 0–24 Uhr mit einer Zeile je Sache («Heute steuern», Vorschlag A, Gernot 12.12.2026).
 *
 * Reine Darstellung der Zeilen aus `heuteSteuernLeiste.ts`: Säulen je Stunde (Höhe nach dem größten Wert der Spur),
 * ein Streifen je Stunde (Deckkraft nach dem Wert, kräftig = klein; mit Rahmen um ein Fenster), Balken und Marken. Lage und
 * Breite folgen den Zeitpunkten der Antwort (`ab`/`bis`) — Darstellung, keine Rechnung einer Größe. Jedes Element trägt
 * einen Tooltip mit dem genauen Wert; jede Zeile nennt ihre Werte zusätzlich als Text (sichtbar, und je Stunde für
 * Bildschirmleser), die Spur hat einen Namen (`role="img"`). Am Telefon steht der Titel über der Spur, die Achse nimmt
 * die volle Breite — keine waagerechte Scroll-Leiste.
 */
import type { ReactNode } from 'react'
import { Info } from 'lucide-react'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { TAGESLEISTE_FARBEN } from '../../lib/colors'
import type { HerkunftAbschnitt, LeistenSpur, LeistenStueck, LeistenZeile } from './heuteSteuernLeiste'
import { LEISTE_NAME, uhrAusIso } from './heuteSteuernTexte'

/** Lage eines Zeitpunkts auf der Achse des Tages in Prozent (0 = 0 Uhr, 100 = 24 Uhr); andere Tage an den Rand. */
export function lageProzent(iso: string, tag: string): number {
  const t = iso.slice(0, 10)
  if (t < tag) return 0
  if (t > tag) return 100
  const uhr = uhrAusIso(iso) ?? '00:00'
  return ((Number(uhr.slice(0, 2)) * 60 + Number(uhr.slice(3, 5))) / 1440) * 100
}

const RASTER = [0, 3, 6, 9, 12, 15, 18, 21, 24]
const TELEFON_RASTER = new Set([0, 6, 12, 18, 24])
const DECKKRAFT = ['opacity-100', 'opacity-75', 'opacity-50', 'opacity-30', 'opacity-20']

/** Das «i» einer Zeile: je Wert Herkunft, Sensor, «an Home Assistant», Formel und Berechnung (die bisherigen Tooltips). */
export function HerkunftTipp({ name, abschnitte, vorab }: { name: string; abschnitte: HerkunftAbschnitt[]; vorab?: string[] }) {
  const text = (
    <span className="block space-y-1.5">
      {(vorab ?? []).map((z) => <span key={z} className="block">{z}</span>)}
      {abschnitte.map((a) => (
        <span key={a.titel} className="block">
          <span className="block font-semibold">{a.titel}</span>
          {a.zeilen.map((z) => <span key={z} className="block">{z}</span>)}
        </span>
      ))}
    </span>
  )
  return (
    <SimpleTooltip ausfuehrlich text={text}>
      <span role="img" aria-label={`Herkunft von «${name}»`} data-testid="steuern-herkunft" className="inline-flex align-middle ml-1">
        <Info className="w-3.5 h-3.5 text-gray-400 dark:text-gray-500 cursor-help" />
      </span>
    </SimpleTooltip>
  )
}

function Raster() {
  return (
    <>
      {RASTER.map((h) => (
        <span key={h} aria-hidden className={`absolute inset-y-0 w-px ${TAGESLEISTE_FARBEN.raster} ${TELEFON_RASTER.has(h) ? '' : 'hidden sm:block'}`}
          style={{ left: `${(h / 24) * 100}%` }} />
      ))}
    </>
  )
}

/** Ein Element an seiner Stelle der Achse, mit Tooltip. */
function AmOrt({ von, bis, tipp, children, testid }: { von: number; bis: number; tipp: string; children: ReactNode; testid: string }) {
  return (
    <div className="absolute inset-y-0" style={{ left: `${von}%`, width: `${Math.max(bis - von, 0.6)}%` }} data-testid={testid}>
      <SimpleTooltip text={tipp} className="w-full h-full align-top">{children}</SimpleTooltip>
    </div>
  )
}

function Saeulen({ spur, tag }: { spur: Extract<LeistenSpur, { art: 'saeulen' }>; tag: string }) {
  const groesster = Math.max(...spur.stunden.map((s) => s.wert), 0)
  return (
    <div className="relative h-7">
      <Raster />
      {spur.stunden.map((s) => (
        <AmOrt key={s.ab} von={lageProzent(s.ab, tag)} bis={lageProzent(s.bis, tag)} tipp={s.tipp} testid="leiste-saeule">
          <span className={`absolute bottom-0 left-px right-px rounded-sm ${spur.farbe}`}
            style={{ height: `${groesster > 0 ? Math.max((s.wert / groesster) * 100, 6) : 0}%` }} />
        </AmOrt>
      ))}
    </div>
  )
}

function Streifen({ spur, tag }: { spur: Extract<LeistenSpur, { art: 'streifen' }>; tag: string }) {
  const werte = spur.stunden.map((s) => s.wert)
  const kleinster = Math.min(...werte)
  const spanne = Math.max(...werte) - kleinster
  const stufe = (wert: number) => (spanne > 0 ? Math.round(((wert - kleinster) / spanne) * (DECKKRAFT.length - 1)) : 0)
  const r = spur.rahmen
  return (
    <div className="relative h-5">
      <Raster />
      {spur.stunden.map((s) => (
        <AmOrt key={s.ab} von={lageProzent(s.ab, tag)} bis={lageProzent(s.bis, tag)} tipp={s.tipp} testid="leiste-streifen">
          <span className={`absolute inset-y-1 left-px right-px rounded-sm ${spur.farbe} ${DECKKRAFT[stufe(s.wert)]}`} />
        </AmOrt>
      ))}
      {r && r.bis && (
        <span aria-hidden data-testid="leiste-rahmen" className={`absolute inset-y-0 rounded border-2 pointer-events-none ${spur.rahmenFarbe}`}
          style={{ left: `${lageProzent(r.ab, tag)}%`, width: `${lageProzent(r.bis, tag) - lageProzent(r.ab, tag)}%` }} />
      )}
    </div>
  )
}

/** Wie nah (in Prozent der Achse) die Linie «Stand» einer Marke kommen darf, bevor deren Wort auf die andere Seite geht —
 *  am Telefon sind 8 % rund 24 px, so breit wie «voll» samt Abstand. */
const STAND_NAH_PROZENT = 8

/** Seite des Worts einer Marke: rechts vom Strich, in der zweiten Tageshälfte links — liegt die Linie «Stand» dicht auf der
 *  Seite des Worts, die freie Seite (am linken Rand bleibt es rechts). Nachbesserung N4 (12.12.2026): «ab» der Zeile
 *  «Poolpumpe» lag hinter der Stand-Linie. */
function markeLinks(von: number, stand: number | null): boolean {
  if (stand != null && stand !== von && Math.abs(stand - von) < STAND_NAH_PROZENT && von > 4) return stand > von
  return von > 60
}

function Stueck({ s, farbe, tag, stand }: { s: LeistenStueck; farbe: string; tag: string; stand: number | null }) {
  const von = lageProzent(s.ab, tag)
  if (s.bis) {
    return (
      <AmOrt von={von} bis={lageProzent(s.bis, tag)} tipp={s.tipp} testid="leiste-balken">
        <span className={`absolute inset-y-0.5 left-px right-px rounded ${farbe}`} />
      </AmOrt>
    )
  }
  // Eine Marke: ein Strich an der Stelle, das kurze Wort daneben (Seite: `markeLinks`).
  const links = markeLinks(von, stand)
  return (
    <div className="absolute inset-y-0" style={{ left: `${von}%` }} data-testid="leiste-marke">
      <SimpleTooltip text={s.tipp} className="h-full align-top">
        <span className={`absolute inset-y-0 -ml-px w-0.5 rounded ${farbe}`} />
        {s.marke && (
          <span className={`absolute top-0 text-[11px] font-semibold leading-5 whitespace-nowrap text-gray-700 dark:text-gray-200 ${links ? 'right-1.5' : 'left-1.5'}`}>
            {s.marke}
          </span>
        )}
      </SimpleTooltip>
    </div>
  )
}

function Spur({ spur, tag, stand }: { spur: LeistenSpur; tag: string; stand: number | null }) {
  if (spur.art === 'saeulen') return <Saeulen spur={spur} tag={tag} />
  if (spur.art === 'streifen') return <Streifen spur={spur} tag={tag} />
  return (
    <div className="relative h-5">
      <Raster />
      {spur.stuecke.map((s) => <Stueck key={s.ab} s={s} farbe={spur.farbe} tag={tag} stand={stand} />)}
    </div>
  )
}

/** Die Linie «Stand» über der Spur einer Zeile. */
function StandLinie({ lage }: { lage: number }) {
  return <span aria-hidden data-testid="leiste-stand" className={`absolute inset-y-0 w-0.5 -ml-px pointer-events-none ${TAGESLEISTE_FARBEN.stand}`} style={{ left: `${lage}%` }} />
}

const GRID = 'sm:grid sm:grid-cols-[11rem_minmax(0,1fr)] sm:gap-x-4'

function Zeile({ z, tag, stand, erste }: { z: LeistenZeile; tag: string; stand: number | null; erste: boolean }) {
  const sprache = [...z.text, z.satz].filter(Boolean).join(' · ')
  return (
    <div className={`py-2 ${erste ? '' : 'border-t border-gray-100 dark:border-gray-700'} ${GRID}`} data-testid="leiste-zeile" data-zeile={z.id}>
      <div className="mb-1 sm:mb-0 min-w-0">
        <div className="text-sm font-medium text-gray-800 dark:text-gray-100" data-testid="leiste-titel">
          {z.titel}<HerkunftTipp name={z.titel} abschnitte={z.herkunft} />
        </div>
        {z.unter && <p className="text-xs text-gray-500 dark:text-gray-400">{z.unter}</p>}
      </div>
      <div className="min-w-0">
        {z.satz ? (
          <p className="text-xs text-gray-600 dark:text-gray-300" data-testid="leiste-satz">{z.satz}</p>
        ) : z.spuren.length > 0 ? (
          <div className="relative space-y-0.5" role="img" aria-label={`${z.titel}: ${sprache || z.unter || ''}`}>
            {z.spuren.map((s, i) => <Spur key={i} spur={s} tag={tag} stand={stand} />)}
            {stand != null && <StandLinie lage={stand} />}
          </div>
        ) : null}
        {z.text.length > 0 && <p className="mt-1 text-xs text-gray-600 dark:text-gray-300" data-testid="leiste-text">{z.text.join(' · ')}</p>}
        <ul className="sr-only" data-testid="leiste-stunden-text">
          {z.spuren.flatMap((s) => (s.art === 'stuecke' ? s.stuecke.map((x) => x.tipp) : s.stunden.map((x) => x.tipp)))
            .map((t) => <li key={t}>{t}</li>)}
        </ul>
      </div>
    </div>
  )
}

export function Tagesleiste({ zeilen, standIso }: { zeilen: LeistenZeile[]; standIso: string }) {
  const tag = standIso.slice(0, 10)
  const uhr = uhrAusIso(standIso)
  const stand = uhr ? lageProzent(standIso, tag) : null
  // Trägt keine Zeile eine Spur (nur Sätze: kein Überschuss erwartet, kein günstigeres Fenster), bleiben Achse und
  // «Stand» weg — eine leere Zeitachse wäre Schmuck.
  const mitAchse = zeilen.some((z) => z.spuren.length > 0)
  return (
    <section aria-label={LEISTE_NAME} data-testid="tagesleiste" className="rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/40 px-3 pb-2">
      {/* Kopf: «Stand HH:MM» über der Linie. */}
      {mitAchse && <div className={`pt-2 ${GRID}`}>
        <div className="hidden sm:block" />
        <div className="relative h-5">
          {stand != null && (
            <span data-testid="leiste-stand-uhr"
              className={`absolute top-0 px-1.5 rounded-full text-[10px] font-bold leading-4 whitespace-nowrap ${TAGESLEISTE_FARBEN.stand} ${TAGESLEISTE_FARBEN.standText}`}
              style={{ left: `${stand}%`, transform: `translateX(${stand < 8 ? '0' : stand > 92 ? '-100%' : '-50%'})` }}>
              {uhr}
            </span>
          )}
        </div>
      </div>}
      {zeilen.map((z, i) => <Zeile key={z.id} z={z} tag={tag} stand={stand} erste={!mitAchse && i === 0} />)}
      {/* Fuß: die Stunden der Achse. */}
      {mitAchse && <div className={`border-t border-gray-100 dark:border-gray-700 ${GRID}`} aria-hidden>
        <div className="hidden sm:block" />
        <div className="relative h-5">
          {RASTER.map((h) => (
            <span key={h} className={`absolute top-1 text-[10px] text-gray-500 dark:text-gray-400 ${TELEFON_RASTER.has(h) ? '' : 'hidden sm:inline'}`}
              style={{ left: `${(h / 24) * 100}%`, transform: `translateX(${h === 0 ? '0' : h === 24 ? '-100%' : '-50%'})` }}>
              {String(h).padStart(2, '0')}:00
            </span>
          ))}
        </div>
      </div>}
    </section>
  )
}
