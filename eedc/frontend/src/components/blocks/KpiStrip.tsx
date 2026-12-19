/**
 * KpiStrip — responsives Raster aus KPICard-SoT-Kacheln (B9).
 *
 * Promoviert aus `components/preview/IASkeleton.tsx`. Trägt jetzt ECHTE
 * KPICard-Props (kein Dummy-Typ): jede Kachel ist genau eine `KPICard`.
 */
import { Fragment, type ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { KPICard } from '../ui'
import { Parkbar } from '../park'
import type { KomponentenColor } from '../../lib/komponentenStyle'
import type { BefundVerweis } from '../../api/energie_profil'

interface KpiStripBasis {
  title: string
  value: string | number
  unit?: string
  color?: KomponentenColor
  icon?: LucideIcon
  /** Zweitzeile unter dem Wert (z. B. Vormonat-Vergleich, SOLL-Annotation). */
  subtitle?: string
  /** Trend-Pfeil ↑/↓ neben dem Wert. */
  trend?: 'up' | 'down'
  // A6-Tooltip-Slot (Berechnungsdetails) — durchgereicht an KPICard.
  formel?: string
  berechnung?: string
  ergebnis?: string
  /** Provenance-/Sicht-Zeile im Formel-Tooltip (z. B. „Gesamt-Anlage · Prognose"). */
  sicht?: string
  /** Voraussetzungs-Hinweis bei fehlendem Wert („—") — Tooltip, was zugeordnet
   *  werden muss (Gernot 2026-06-24). */
  hinweis?: string
  /** Element-Park-id (IA-V4 SLICE 1). Nur gesetzt → Kachel wird parkbar umhüllt;
   *  ohne ParkProvider (Produktion/v3) bleibt {@link Parkbar} inert. */
  parkId?: string
  /** Grundlage der Park-ID, wenn sie nicht dem Titel folgen soll (N-882: die Arbeitszahl heißt je Zeitraum anders,
   *  ihre Park-ID bleibt). Default = `title`. */
  parkSchluessel?: string
  /** Park-Chip-Beschriftung, falls sie sich vom Kachel-`title` unterscheiden soll
   *  (z. B. Geräte-Präfix „Heizstab · Verbrauch" bei mehreren Sonstiges-Geräten,
   *  damit die Parkplatz-Chips eindeutig bleiben). Default = `title`. */
  parkTitel?: string
  /** Durchgereicht an KPICard: etwas direkt hinter dem Titel (z. B. ein «i» mit der Herkunft). */
  titelZusatz?: ReactNode
  /** Durchgereicht an KPICard: die Unterzeile bricht um statt zu kürzen. */
  subtitleUmbruch?: boolean
  /** Ein eigenes Bild statt des Icons (z. B. das Wetter-Symbol), trägt seine Farbe selbst. */
  symbol?: ReactNode
}

/** Durchgereicht an KPICard: die Kachel als Knopf (`onClick`) oder mit Symbol «siehe Daten-Checker» neben dem Wert
 *  (`verweis`, aus der Antwort) — nie beides (kein Sprung im Knopf, Typ wie `KPICardProps`). */
export type KpiStripItem = KpiStripBasis & (
  | { onClick?: () => void; verweis?: never }
  | { onClick?: never; verweis?: BefundVerweis | null }
)

export function KpiStrip({ kpis }: { kpis: KpiStripItem[] }) {
  // Inhaltsabhängige Spaltenreduzierung (#243): auto-fit + minmax(248px) senkt die
  // Spaltenzahl stufenlos, sobald „Zahl + Einheit" sonst zu eng würde — keine
  // Engstelle kurz vor einem festen Breakpoint. Regel-SoT, aus der IA-v4-Vorschau
  // übernommen (248px = „Kacheln auch bei vielen Spalten nicht eng"). Style-Guide #243.
  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(248px,1fr))] gap-3">
      {kpis.map((k) => {
        const card = (
          <KPICard
            title={k.title}
            value={k.value}
            unit={k.unit}
            subtitle={k.subtitle}
            trend={k.trend}
            color={k.color}
            icon={k.icon}
            formel={k.formel}
            berechnung={k.berechnung}
            ergebnis={k.ergebnis}
            sicht={k.sicht}
            hinweis={k.hinweis}
            titelZusatz={k.titelZusatz}
            subtitleUmbruch={k.subtitleUmbruch}
            symbol={k.symbol}
            {...(k.verweis !== undefined ? { verweis: k.verweis } : { onClick: k.onClick })}
          />
        )
        // parkId gesetzt → parkbar umhüllen (inert ohne ParkProvider). Ohne parkId
        // bleibt die KPICard das direkte Grid-Kind → Produktion/v3 DOM-/verhaltensgleich.
        return k.parkId
          ? <Parkbar key={k.title} id={k.parkId} titel={k.parkTitel ?? k.title}>{card}</Parkbar>
          : <Fragment key={k.title}>{card}</Fragment>
      })}
    </div>
  )
}
