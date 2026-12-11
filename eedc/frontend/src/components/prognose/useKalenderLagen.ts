/**
 * Datenabruf der Blöcke «Fehlerkalender», «Nach Wetterlage und Monat» und «Stände eines Tages» («App: Prognose-Seiten»,
 * Stufe C4, O-7 und O-8).
 *
 * **Abruf je Block, wenn er offen ist** — nicht auf Sicht-Ebene: `BlockShell` rendert einen zugeklappten Block nicht, also
 * ruft erst das Aufklappen die Route. Der Inhalt der Seite wartet damit auf keinen dieser Abrufe (Ladezeit-Grenze). Zeitraum
 * und Stand kommen aus der einen Wahl der Prognosegüte (`usePrognoseGuete`), damit Kalender und Gruppen über dieselben
 * gemeinsamen Tage zählen wie die Kennzahlen daneben. Der Tag der Stände ist eine eigene Wahl des Blocks (nicht gemerkt;
 * ohne Wahl gilt heute — die Regel der Route).
 */
import { useState } from 'react'
import { useApiData } from '../../hooks'
import type { GueteStand, GueteZeitraum } from '../../api/prognoseGuete'
import {
  prognoseKalenderApi, type KalenderAntwort, type LagenAntwort, type StaendeAntwort,
} from '../../api/prognoseKalender'

export interface AbrufVM<T> {
  antwort: T | null
  loading: boolean
  error: string | null
}

export function useGueteKalender(anlageId: number, zeitraum: GueteZeitraum, stand: GueteStand): AbrufVM<KalenderAntwort> {
  const q = useApiData<KalenderAntwort>(
    () => prognoseKalenderApi.getKalender(anlageId, zeitraum, stand),
    [anlageId, zeitraum, stand],
    { swrKey: `v4-prognose-kalender:${anlageId}:${zeitraum}:${stand}`, keepPreviousData: true },
  )
  return { antwort: q.data ?? null, loading: q.loading, error: q.error }
}

export function useGueteLagen(anlageId: number, zeitraum: GueteZeitraum, stand: GueteStand): AbrufVM<LagenAntwort> {
  const q = useApiData<LagenAntwort>(
    () => prognoseKalenderApi.getLagen(anlageId, zeitraum, stand),
    [anlageId, zeitraum, stand],
    { swrKey: `v4-prognose-lagen:${anlageId}:${zeitraum}:${stand}`, keepPreviousData: true },
  )
  return { antwort: q.data ?? null, loading: q.loading, error: q.error }
}

export interface StaendeVM extends AbrufVM<StaendeAntwort> {
  /** Der gewählte Tag (`JJJJ-MM-TT`) oder `null` — dann gilt heute (Regel der Route). */
  tag: string | null
  setTag: (t: string | null) => void
}

export function useStaende(anlageId: number): StaendeVM {
  const [tag, setTag] = useState<string | null>(null)
  const q = useApiData<StaendeAntwort>(
    () => prognoseKalenderApi.getStaende(anlageId, tag),
    [anlageId, tag],
    { swrKey: `v4-prognose-staende:${anlageId}:${tag ?? 'heute'}`, keepPreviousData: true },
  )
  return { antwort: q.data ?? null, loading: q.loading, error: q.error, tag, setTag }
}
