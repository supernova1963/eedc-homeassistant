/**
 * AussichtNaechsteTage — «Nächste Tage» im Horizont «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-3).
 *
 * Je Tag eine Karte mit dem Wert der Quelle der Seite; morgen mit Spanne, die Tage danach ohne (K3-5: keine Spanne ab
 * übermorgen). Liefert die gewählte Quelle einen Tag nicht, steht die eedc-Prognose mit der Marke «eedc» (wie die
 * Live-Kachel «Solar-Aussicht»). **Jede Zahl ist ein Feld der Route** (`naechste_tage[]`, `kopf.spanne_morgen`); ein Tag
 * ohne Wert zeigt «—». Reine Darstellung; die Sicht rahmt ihn in eine `<Parkbar>`.
 *
 * Das Bild der Kachel ist das Wetter-Symbol des Tages (`wetter_symbol`, Open-Meteo über den Kanon, Zusatz vom 12.12.2026)
 * in der Zeichnung von `WetterIcon`. Fehlt es, steht ein neutrales Kalender-Bild — kein Wetter, das niemand vorhergesagt hat.
 */
import { CalendarDays } from 'lucide-react'
import { KpiStrip, type KpiStripItem } from '../blocks'
import { LEER_TOKEN, WT_KURZ, fmtZahl } from '../../lib'
import type { HeuteAntwort } from '../../api/aussichten'
import { WetterIcon } from './AussichtTeile'
import {
  NAECHSTE_TAGE_ERKLAERUNG, quelleName, rueckfallErklaerung, spanneErklaerung, spanneKurz, wetterSymbolErklaerung,
} from './aussichtHeuteTexte'

/** Das Wetter-Symbol in der Icon-Box einer Kachel (Größe wie das Icon der Kachel); ohne Symbol nichts. */
export function tagesWetterBild(symbol: string | null | undefined) {
  if (!symbol) return undefined
  return (
    <span data-testid="tages-wetter" data-symbol={symbol} className="block">
      <WetterIcon symbol={symbol} className="h-5 w-5 sm:h-6 sm:w-6" />
    </span>
  )
}

/** «Fr., 12.12.» — Mittag als Uhrzeit, damit der Tag in keiner Zeitzone kippt. */
const tagLabel = (iso: string) => {
  const d = new Date(iso + 'T12:00:00')
  return `${WT_KURZ[d.getDay()]}., ${d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })}`
}

export function AussichtNaechsteTage({ antwort }: { antwort: HeuteAntwort }) {
  const k = antwort.kopf
  const seitenQuelle = k?.quelle ?? null
  const kpis: KpiStripItem[] = antwort.naechste_tage.map((t, i) => {
    // Die Spanne gibt es nur für morgen und nur zur Zahl derselben Quelle.
    const spanne = i === 0 && k?.spanne_morgen && k.spanne_morgen.quelle === t.quelle ? k.spanne_morgen : null
    return {
      title: `${i === 0 ? 'Morgen · ' : ''}${tagLabel(t.datum)}${t.rueckfall ? ' (eedc)' : ''}`,
      value: t.kwh != null ? fmtZahl(t.kwh, 1) : LEER_TOKEN,
      unit: 'kWh', color: 'gray', icon: CalendarDays, symbol: tagesWetterBild(t.wetter_symbol),
      subtitle: spanne ? `Spanne ${spanneKurz(spanne)}` : `Quelle: ${quelleName(t.quelle)}`,
      hinweis: [
        NAECHSTE_TAGE_ERKLAERUNG,
        t.rueckfall && rueckfallErklaerung(seitenQuelle),
        spanne && spanneErklaerung(spanne, k?.spanne_bezug, 'morgen'),
        t.wetter_symbol && wetterSymbolErklaerung(t.quelle),
      ].filter(Boolean).join(' '),
    }
  })
  if (kpis.length === 0) return null
  return <KpiStrip kpis={kpis} />
}
