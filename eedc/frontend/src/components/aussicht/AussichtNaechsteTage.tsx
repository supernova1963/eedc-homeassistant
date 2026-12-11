/**
 * AussichtNaechsteTage — «Nächste Tage» im Horizont «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-3).
 *
 * Je Tag eine Karte mit dem Wert der Quelle der Seite; morgen mit Spanne, die Tage danach ohne (K3-5: keine Spanne ab
 * übermorgen). Liefert die gewählte Quelle einen Tag nicht, steht die eedc-Prognose mit der Marke «eedc» (wie die
 * Live-Kachel «Solar-Aussicht»). **Jede Zahl ist ein Feld der Route** (`naechste_tage[]`, `kopf.spanne_morgen`); ein Tag
 * ohne Wert zeigt «—». Reine Darstellung; die Sicht rahmt ihn in eine `<Parkbar>`.
 */
import { CloudSun } from 'lucide-react'
import { KpiStrip, type KpiStripItem } from '../blocks'
import { LEER_TOKEN, WT_KURZ, fmtZahl } from '../../lib'
import type { HeuteAntwort } from '../../api/aussichten'
import { NAECHSTE_TAGE_ERKLAERUNG, quelleName, rueckfallErklaerung, spanneErklaerung, spanneKurz } from './aussichtHeuteTexte'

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
      unit: 'kWh', color: 'gray', icon: CloudSun,
      subtitle: spanne ? `Spanne ${spanneKurz(spanne)}` : `Quelle: ${quelleName(t.quelle)}`,
      hinweis: [
        NAECHSTE_TAGE_ERKLAERUNG,
        t.rueckfall && rueckfallErklaerung(seitenQuelle),
        spanne && spanneErklaerung(spanne, k?.spanne_bezug, 'morgen'),
      ].filter(Boolean).join(' '),
    }
  })
  if (kpis.length === 0) return null
  return <KpiStrip kpis={kpis} />
}
