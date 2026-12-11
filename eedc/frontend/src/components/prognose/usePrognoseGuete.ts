/**
 * Prognosegüte — Datenabruf auf Sicht-Ebene («App: Prognose-Seiten», Stufe C4, O-5/O-6; Kopf von B.4).
 *
 * EIN Abruf der Route «guete» trägt beide Blöcke (Prognosegüte und Quellen-Vergleich) — jeder zählt über die gemeinsamen
 * Tage seiner eigenen Tabelle (Felder `guete` und `quellen_vergleich`). Zeitraum und Stand gelten für beide; die Wahl wird
 * nicht gemerkt (Vorgabe 30 Tage, Stand «Vortag»).
 */
import { useState } from 'react'
import { useApiData } from '../../hooks'
import { prognoseGueteApi, type GueteAntwort, type GueteStand, type GueteZeitraum } from '../../api/prognoseGuete'

export interface PrognoseGueteVM {
  antwort: GueteAntwort | null
  loading: boolean
  error: string | null
  zeitraum: GueteZeitraum
  setZeitraum: (t: GueteZeitraum) => void
  stand: GueteStand
  setStand: (s: GueteStand) => void
}

export function usePrognoseGuete(anlageId: number | null | undefined): PrognoseGueteVM {
  const [zeitraum, setZeitraum] = useState<GueteZeitraum>(30)
  const [stand, setStand] = useState<GueteStand>('vortag')
  const q = useApiData<GueteAntwort>(
    () => prognoseGueteApi.getGuete(anlageId as number, zeitraum, stand),
    [anlageId, zeitraum, stand],
    { swrKey: `v4-prognose-guete:${anlageId}:${zeitraum}:${stand}`, keepPreviousData: true, enabled: anlageId != null },
  )
  return { antwort: q.data ?? null, loading: q.loading, error: q.error, zeitraum, setZeitraum, stand, setStand }
}

/** Hat diese Anlage eine fremde Quelle (O-6: der Block «Quellen-Vergleich» und die Quellen nach Wetterlage und Monat nur
 *  dann)? Die Prognosequelle der Anlage ist eine fremde und wird gezählt — das hält den Block auch bei einem Stand, für den
 *  sie keinen Wert mitgeschrieben hat — oder eine fremde Quelle hat eine Zeile im Quellen-Vergleich. Eine nur nicht gezählte Quelle (F-21) öffnet den Block nicht;
 *  ihr Satz steht dann im Block «Prognosegüte». */
export function hatQuellenVergleich(antwort: GueteAntwort | null): boolean {
  if (!antwort) return false
  return !EIGENE.has(antwort.quelle_der_anlage) || fremdeZeilen(antwort).length > 0
}

const EIGENE = new Set(['eedc', 'openmeteo'])

export function fremdeZeilen(antwort: GueteAntwort) {
  return antwort.quellen_vergleich.zeilen.filter((z) => z.art === 'quelle' && !EIGENE.has(z.quelle))
}
