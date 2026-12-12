/**
 * AussichtHeuteKopf — Kopf des Horizonts «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-1).
 *
 * Vier Zahlen und ein Satz, in der Quelle, die an der Anlage gewählt ist: «Erwartet heute» (darunter die Spanne),
 * «Bis jetzt» (darunter, was die Prognose dafür sah), «Rest heute», «Morgen» (mit Spanne), darunter die Zeile «am Morgen»
 * und der Lage-Satz. Die Zeile «am Morgen» steht nicht in der Unterzeile der Kachel (Regelblatt: «am Morgen x kWh ·
 * Spanne a–b»), weil die einzeilige Unterzeile der KPICard sie schon bei 1400 px Breite mitten in der Spanne kürzt.
 * **Jede Zahl ist ein Feld der Route** `GET /aussichten/heute/{id}` (`kopf.*`); der Baustein formatiert nur.
 * Fehlt ein Feld (kein Morgen-Stand, unter 60 Tage, keine Messgrenze), entfällt die Unterzeile bzw. der Satz —
 * nichts wird ersetzt; «Bis jetzt» zeigt ohne Messgrenze «—».
 * «Bis jetzt» endet an der Messgrenze, «Rest heute» beginnt bei der Uhr: eine eigene Zeile unter den Kacheln nennt beide
 * (`messgrenze_slot`, `stand`), «Rest heute» trägt «ab jetzt (Uhr)», die Tooltips der drei Zahlen erklären die Lücke.
 *
 * Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in eine `<Parkbar>` (eine Anzeige: der Kopf).
 */
import { Target, CalendarDays, Activity, Hourglass, Info } from 'lucide-react'
import { KpiStrip, type KpiStripItem } from '../blocks'
import { SimpleTooltip } from '../ui/FormelTooltip'
import { LEER_TOKEN, fmtZahl } from '../../lib'
import type { HeuteAntwort } from '../../api/aussichten'
import {
  ERWARTET_HEUTE_ERKLAERUNG, BIS_JETZT_ERKLAERUNG, restHeuteErklaerung, MORGEN_ERKLAERUNG, LAGE_ERKLAERUNG,
  OHNE_PV_STUNDEN_SATZ, amMorgenSatz, amMorgenErklaerung, sollKurz, spanneKurz, spanneErklaerung, spanneFuss, lageText, lageBezug,
  quelleName, rueckfallErklaerung, LUECKE_ERKLAERUNG, uhrAusIso, restAbJetzt, zeitgrenzenSatz, wetterSymbolErklaerung,
} from './aussichtHeuteTexte'
import { tagesWetterBild } from './AussichtNaechsteTage'

const wert = (v: number | null | undefined) => (v != null ? fmtZahl(v, 1) : LEER_TOKEN)
const saetze = (...teile: (string | null | false | undefined)[]) => teile.filter(Boolean).join(' ')

export function AussichtHeuteKopf({ antwort }: { antwort: HeuteAntwort }) {
  const k = antwort.kopf
  if (!k) return null
  const sh = k.spanne_heute
  // Die Spanne für morgen gehört zur Zahl für morgen: nur, wenn beide von derselben Quelle sind.
  const sm = k.spanne_morgen && k.spanne_morgen.quelle === k.morgen_quelle ? k.spanne_morgen : null
  const morgenRueckfall = k.morgen_quelle != null && k.quelle != null && k.morgen_quelle !== k.quelle
  const lage = antwort.ohne_pv_stunden ? null : k.lage_satz
  const satz = lageText(lage)
  // Nacharbeit Kopf (Nebenfund 1 der Sitzung 2): die Grenzen der drei Zahlen aus den Feldern — Messgrenze und Uhr.
  const uhr = uhrAusIso(antwort.stand)
  const messgrenze = k.bis_jetzt_gemessen_kwh != null ? k.messgrenze_slot : null

  const kpis: KpiStripItem[] = [
    {
      title: 'Erwartet heute', value: wert(k.erwartet_heute_kwh), unit: 'kWh', color: 'yellow', icon: Target,
      subtitle: sh ? `Spanne ${spanneKurz(sh)}` : undefined,
      hinweis: saetze(ERWARTET_HEUTE_ERKLAERUNG, LUECKE_ERKLAERUNG, sh && spanneErklaerung(sh, k.spanne_bezug, 'heute')),
    },
    {
      title: 'Bis jetzt', value: wert(k.bis_jetzt_gemessen_kwh), unit: 'kWh', color: 'green', icon: Activity,
      subtitle: k.bis_jetzt_gemessen_kwh != null && lage?.soll_kwh != null ? sollKurz(lage.soll_kwh) : undefined,
      hinweis: saetze(BIS_JETZT_ERKLAERUNG, LUECKE_ERKLAERUNG),
    },
    {
      title: 'Rest heute', value: wert(k.rest_heute_kwh), unit: 'kWh', color: 'gray', icon: Hourglass,
      subtitle: k.rest_heute_kwh != null && uhr ? restAbJetzt(uhr) : undefined,
      hinweis: saetze(restHeuteErklaerung(k.nachfuehr_faktor != null), LUECKE_ERKLAERUNG),
    },
    {
      title: morgenRueckfall ? 'Morgen (eedc)' : 'Morgen', value: wert(k.morgen_kwh), unit: 'kWh', color: 'gray',
      icon: CalendarDays, symbol: tagesWetterBild(k.morgen_wetter_symbol),
      subtitle: sm ? `Spanne ${spanneKurz(sm)}` : undefined,
      hinweis: saetze(
        MORGEN_ERKLAERUNG,
        morgenRueckfall && rueckfallErklaerung(k.quelle),
        sm && spanneErklaerung(sm, k.spanne_bezug, 'morgen'),
        k.morgen_wetter_symbol && wetterSymbolErklaerung(k.morgen_quelle),
      ),
    },
  ]

  return (
    <div className="space-y-2">
      {k.quelle_hinweis && <p className="text-xs text-amber-600 dark:text-amber-400">{k.quelle_hinweis}</p>}
      <KpiStrip kpis={kpis} />
      {messgrenze != null && (
        <p className="text-sm text-gray-600 dark:text-gray-300" data-testid="heute-zeitgrenzen">
          {zeitgrenzenSatz(messgrenze, k.rest_heute_kwh != null ? uhr : null)}
          <SimpleTooltip text={LUECKE_ERKLAERUNG}>
            <Info className="inline w-3.5 h-3.5 ml-1 text-gray-400 dark:text-gray-500 cursor-help" />
          </SimpleTooltip>
        </p>
      )}
      {k.morgen_stand_kwh != null && (
        <p className="text-sm text-gray-600 dark:text-gray-300" data-testid="heute-am-morgen">
          {amMorgenSatz(k.quelle, k.morgen_stand_kwh, k.morgen_stand_stunde)}
          <SimpleTooltip text={amMorgenErklaerung(k.quelle, k.morgen_stand_stunde)}>
            <Info className="inline w-3.5 h-3.5 ml-1 text-gray-400 dark:text-gray-500 cursor-help" />
          </SimpleTooltip>
        </p>
      )}
      {antwort.ohne_pv_stunden ? (
        <p className="text-sm text-gray-600 dark:text-gray-300" data-testid="heute-ohne-pv-stunden">{OHNE_PV_STUNDEN_SATZ}</p>
      ) : satz && lage ? (
        <p className="text-sm text-gray-700 dark:text-gray-200" data-testid="heute-lage-satz">
          <span className="font-semibold">{satz}</span>
          <span className="text-gray-500 dark:text-gray-400"> — {lageBezug(lage)}</span>
          <SimpleTooltip text={LAGE_ERKLAERUNG}>
            <Info className="inline w-3.5 h-3.5 ml-1 text-gray-400 dark:text-gray-500 cursor-help" />
          </SimpleTooltip>
        </p>
      ) : null}
      <p className="text-[11px] text-gray-500 dark:text-gray-400">
        Quelle: {quelleName(k.quelle)}
        {(sh ?? sm) && <> · {spanneFuss((sh ?? sm)!.quelle, k.spanne_bezug)}</>}
      </p>
    </div>
  )
}
