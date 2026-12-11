/**
 * Fehlerkalender — Baustein der Seite *Auswertungen → Prognose* («App: Prognose-Seiten», Stufe C4, Regelblatt O-7).
 *
 * Je Tag des Zeitraums eine Kachel, deren Tönung sagt, ob die Prognose der Quelle der Seite zu hoch oder zu niedrig lag
 * oder ein Treffer war. **Stufe und Abweichung kommen aus der Route** «guete/kalender», die Stufen-Grenzen als Feld
 * (`stufen_grenzen`), die Tönung aus `lib/colors.ts` (`FEHLERKALENDER_STUFE`). Der Client rechnet nichts; er legt die
 * Tage nur in Wochenreihen (Mo–So).
 *
 * Kein Tag wird ausgeblendet oder als Ausreißer markiert: ein Tag ohne Abweichung (kein PV-Messwert, kein
 * Tagesvergleich, keine Prognose, nicht in allen Zeilen) steht grau mit «—» und nennt seinen Grund — keine 0,0, keine
 * Fehlerfarbe; ein Tag mit gemessenen 0 kWh hat eine Abweichung und steht wie jeder andere.
 * Gefärbt sind die gemeinsamen Tage der Prognosegüte desselben Zeitraums und Stands, an denen die Quelle einen Wert hat
 * (`tage_mit_abweichung`; für eedc und den Wetterdienst ohne Korrektur genau die Tage der Prognosegüte).
 * Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in eine `<Parkbar>`.
 */
import { Card } from '../ui'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { FEHLERKALENDER_STUFE, LEER_TOKEN, WT_KURZ } from '../../lib'
import type { KalenderAntwort, KalenderTag } from '../../api/prognoseKalender'
import {
  LEGENDE_OHNE, abweichungKurz, kachelTipp, kalenderEinleitung, kalenderGrundmengeSatz, kalenderOhneZeileSatz,
  stufeLegende,
} from './kalenderLagenTexte'

/** Wochentage ab Montag — Rotation der So-first-Konstante (wie `DatumPicker`). */
const WT_MO = [...WT_KURZ.slice(1), WT_KURZ[0]]

/** Spalte (0 = Montag) eines ISO-Tags — reine Platzierung im Raster. */
const spalteVon = (iso: string) => (new Date(`${iso}T12:00:00`).getDay() + 6) % 7

/** «5» bzw. an der ersten Kachel und am Monatsersten «5.11.» / «1.12.» — die Beschriftung der Kachel. */
function tagBeschriftung(iso: string, mitMonat: boolean): string {
  const tag = Number(iso.slice(8, 10))
  return mitMonat || tag === 1 ? `${tag}.${Number(iso.slice(5, 7))}.` : String(tag)
}

function Kachel({ t, erste }: { t: KalenderTag; erste: boolean }) {
  const ton = t.stufe ? FEHLERKALENDER_STUFE[t.stufe] : FEHLERKALENDER_STUFE.ohne
  const tipp = kachelTipp(t.datum, t.abweichung_kwh, t.stufe, t.grund)
  return (
    <SimpleTooltip text={tipp} className="block">
      <span
        role="img" aria-label={tipp} data-stufe={t.stufe ?? 'ohne'}
        className={`flex flex-col items-center justify-center rounded-md px-0.5 py-1 min-h-[2.75rem] cursor-help ${ton}`}
      >
        <span className="text-[10px] leading-tight opacity-80">{tagBeschriftung(t.datum, erste)}</span>
        <span className="text-xs font-semibold tabular-nums leading-tight">
          {t.abweichung_kwh !== null ? abweichungKurz(t.abweichung_kwh) : LEER_TOKEN}
        </span>
      </span>
    </SimpleTooltip>
  )
}

export function GueteFehlerkalender({ antwort }: { antwort: KalenderAntwort }) {
  const tage = antwort.tage_liste
  const vorlauf = tage.length > 0 ? spalteVon(tage[0].datum) : 0
  const g = antwort.stufen_grenzen
  return (
    <Card>
      <div className="space-y-3" data-testid="fehlerkalender">
        <p className="text-sm text-gray-600 dark:text-gray-300">{kalenderEinleitung(antwort.quelle)}</p>
        <p className="text-xs text-gray-500 dark:text-gray-400">
          {kalenderGrundmengeSatz(tage.length, antwort.tage_mit_abweichung, antwort.quelle, antwort.quelle_in_prognoseguete,
            antwort.tage)}
        </p>
        {!antwort.zeile_vorhanden && (
          <p className="text-xs text-gray-500 dark:text-gray-400">{kalenderOhneZeileSatz(antwort.quelle)}</p>
        )}
        <div className="grid grid-cols-7 gap-1 max-w-xl">
          {WT_MO.map((w) => (
            <span key={w} className="text-center text-[10px] text-gray-500 dark:text-gray-400">{w}</span>
          ))}
          {Array.from({ length: vorlauf }, (_, i) => <span key={`leer-${i}`} />)}
          {tage.map((t, i) => <Kachel key={t.datum} t={t} erste={i === 0} />)}
        </div>
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-600 dark:text-gray-300">
          {g.stufen.map((s) => (
            <li key={s} className="flex items-center gap-1.5">
              <span className={`inline-block w-3 h-3 rounded-sm ${FEHLERKALENDER_STUFE[s]}`} />
              {stufeLegende(s, g)}
            </li>
          ))}
          <li className="flex items-center gap-1.5">
            <span className={`inline-block w-3 h-3 rounded-sm ${FEHLERKALENDER_STUFE.ohne}`} />
            {LEGENDE_OHNE}
          </li>
        </ul>
      </div>
    </Card>
  )
}
