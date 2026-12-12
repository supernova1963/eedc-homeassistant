/**
 * Daten und Achse des Diagramms «Stände eines Tages» (`PrognoseStaendeDiagramm.tsx`; «App: Prognose-Seiten», fünfte Stufe
 * «Abnahme», Go Gernot 12.12.2026). Reine Umformung der Antwort der Route «staende» in Punkte für Recharts — **keine
 * Rechnung**: jeder Wert ist ein Feld der Antwort (Stand je Quelle, gemessener Ertrag, die zwei Grenzen des
 * Treffer-Bereichs, vom Backend nach der Regel der Kennzahl «Treffer» gerechnet). Die Achsgrenzen sind Darstellung.
 */
import type { StaendeAntwort } from '../../api/prognoseKalender'

/** Ein Punkt der x-Achse: ein mitgeschriebener Stand (Stunde am Vortag oder am Tag selbst). */
export interface StandPunkt {
  /** Platz auf der x-Achse (Reihenfolge der Antwort: Vortag, dann der Tag selbst, je nach Stunde). */
  i: number
  stand_tag: string
  stunde: number
  /** Die gemessene Tagesmenge als waagerechte Linie (an jedem Punkt dasselbe Feld `ist_kwh`). */
  ist?: number
  /** Der Treffer-Bereich als Band (`[treffer_unten_kwh, treffer_oben_kwh]`). */
  band?: [number, number]
  /** Je gezählter Quelle der Stand «ganzer Tag» dieser Stunde. */
  [quelle: string]: number | string | [number, number] | undefined
}

export interface StaendeDiagrammDaten {
  punkte: StandPunkt[]
  /** Platz des ersten Stands vom Tag selbst — dort steht die Trennung «Vortag | Tag selbst»; `null`, wenn nur ein Tag. */
  tageswechsel: number | null
  /** Ist gemessener Ertrag da (dann steht er als Linie, und die Prognose-Linien sind gestrichelt, Regel C)? */
  mitIst: boolean
  /** Steht das Treffer-Band (beide Grenzen in der Antwort)? */
  mitBand: boolean
}

export function staendeDiagrammDaten(antwort: StaendeAntwort): StaendeDiagrammDaten {
  const mitIst = antwort.ist_kwh !== null
  const unten = antwort.treffer_unten_kwh
  const oben = antwort.treffer_oben_kwh
  const mitBand = unten != null && oben != null
  const punkte = antwort.zeilen.map((z, i) => {
    const p: StandPunkt = { i, stand_tag: z.stand_tag, stunde: z.stunde, ...z.werte }
    if (mitIst) p.ist = antwort.ist_kwh as number
    if (mitBand) p.band = [unten as number, oben as number]
    return p
  })
  const erster = antwort.zeilen.findIndex((z) => z.stand_tag === antwort.tag)
  return { punkte, tageswechsel: erster > 0 ? erster : null, mitIst, mitBand }
}

/** Schrittweiten der kWh-Achse (ganze kWh, `allowDecimals={false}`). */
const ACHSEN_SCHRITTE = [1, 2, 3, 4, 5, 10, 15, 20, 25, 50, 75, 100, 150, 200, 250, 500, 1000]
/** Die Achse trägt `ACHSEN_TEILE + 1` Marken in gleichem Abstand (`tickCount` im Diagramm). */
export const ACHSEN_TEILE = 4

/**
 * Achse der kWh (Darstellung, Gernot 12.12.2026 Punkt 4): sie beginnt nicht zwingend bei 0. Liegt die kleinste sichtbare
 * Linie nah an der Null (unter einem Viertel der größten) — etwa eine Quelle mit anderer Größenordnung —, beginnt sie bei 0;
 * sonst knapp unter der kleinsten Linie, damit eng beieinander liegende Stände lesbar auseinandergehen. Rand: ein Zehntel
 * der Spanne, mindestens 0,5 kWh. Die Grenzen liegen auf einem Vielfachen der kleinsten runden Schrittweite, mit der vier
 * gleiche Teile den Bereich decken — fünf Marken in gleichem Abstand (gemessen 12.12.2026: ohne das standen 2 · 4 · 6 · 9).
 * Recharts reicht nur die **sichtbaren** Reihen herein — wer eine Quelle in der Legende ausblendet, bekommt die Achse der
 * übrigen (Legenden-Toggle, Style-Guide B7).
 */
export function staendeAchse([unten, oben]: readonly [number, number]): [number, number] {
  if (!Number.isFinite(unten) || !Number.isFinite(oben)) return [0, ACHSEN_TEILE]
  const rand = Math.max((oben - unten) / 10, 0.5)
  const tief = unten <= oben / 4 ? 0 : Math.max(0, unten - rand)
  const hoch = oben + rand
  for (const schritt of ACHSEN_SCHRITTE) {
    const von = Math.floor(tief / schritt) * schritt
    if (von + ACHSEN_TEILE * schritt >= hoch) return [von, von + ACHSEN_TEILE * schritt]
  }
  return [0, Math.ceil(hoch)]
}
