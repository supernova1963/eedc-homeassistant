/**
 * StandUhrzeit — «Stand HH:MM» im Kopf von Cockpit → Tag, Monat und Jahr (Ladezeiten Stufe 2 — 3.12.2026).
 *
 * Die eine Komponente für die Uhrzeit, zu der eedc die Zahlen einer Sicht gerechnet hat: der **älteste** Stand der
 * Antworten der Sicht seit ihrer letzten Auswahl (`api/vorhalten.ts`, Kopf `x-eedc-stand` des Backends). Das Backend
 * hält schwere Antworten vor (laufender Monat/Jahr/Tag bis 15 min, vergangene bis zur nächsten Nacht oder Änderung);
 * «Aktualisieren» im Kopf rechnet neu. Der Client rechnet nichts — er schneidet `HH:MM` aus der Zeichenkette.
 * Ohne Stand (Demo ohne Ablage, ältere Antwort) entfällt die Angabe.
 */
import { useAeltesterStand } from '../api/vorhalten'
import { PROVENANZ_BADGE } from './ProvenanzQuellen'

export function StandUhrzeit({ auswahl }: {
  /** Die Auswahl der Sicht (z. B. `${anlageId}:${jahr}-${monat}`); bei Wechsel zählt nur, was danach eintrifft. */
  auswahl: string
}) {
  const stand = useAeltesterStand(auswahl)
  if (!stand) return null
  return (
    <span
      className={PROVENANZ_BADGE}
      data-testid="stand-uhrzeit"
      title="Uhrzeit, zu der eedc die Zahlen dieser Ansicht gerechnet hat. eedc hält sie vor, damit die Ansicht schnell erscheint: den laufenden Zeitraum bis zu 15 Minuten, vergangene bis zur nächsten Nacht oder bis zu einer Änderung. „Aktualisieren“ rechnet sofort neu."
    >
      Stand {stand.slice(11, 16)}
    </span>
  )
}
