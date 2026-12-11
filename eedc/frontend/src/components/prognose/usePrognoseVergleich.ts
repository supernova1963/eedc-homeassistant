/**
 * Prognosen-Vergleich — Daten-/State-Hook und sein Typ (Teilung T4 aus `PrognoseVergleichTeile.tsx`).
 *
 * Datenladung und alle Steuer-States der Sicht, einmal je Sicht aufgerufen; die Karten in
 * `PrognoseVergleichTeile.tsx` und `PrognoseVergleichTabellen.tsx` sind reine Darstellung.
 */
import { useState, useEffect, useCallback } from 'react'
import { aussichtenApi, PrognosenVergleich, GenauigkeitsResponse, GenauigkeitsZeitpunkt } from '../../api/aussichten'
import { getStratifizierung, StratifizierungResponse, wetterBackfill } from '../../api/korrekturprofil'

// ── Daten-/State-Hook (geteilt von IST + v4) ──────────────────────────────────
export interface PrognoseVergleichVM {
  loading: boolean
  error: string | null
  data: PrognosenVergleich | null
  genauigkeit: GenauigkeitsResponse | null
  stratifizierung: StratifizierungResponse | null
  anlageId: number
  genauigkeitsModus: 'kompakt' | 'diagnostisch'
  setGenauigkeitsModus: (m: 'kompakt' | 'diagnostisch') => void
  genauigkeitsTage: number
  setGenauigkeitsTage: (t: number) => void
  // N-782: welcher Prognosestand je Quelle im Genauigkeits-Tracking (und in den
  // zurückliegenden Zeilen des 7-Tage-Vergleichs) steht.
  genauigkeitsZeitpunkt: GenauigkeitsZeitpunkt
  setGenauigkeitsZeitpunkt: (z: GenauigkeitsZeitpunkt) => void
  ausreisserAusblenden: boolean
  setAusreisserAusblenden: (v: boolean) => void
  backfillRunning: boolean
  backfillResult: string | null
  backfillError: string | null
  handleWetterBackfill: () => Promise<void>
  reload: () => void
}

export function usePrognoseVergleich(anlageId: number): PrognoseVergleichVM {
  const [data, setData] = useState<PrognosenVergleich | null>(null)
  const [genauigkeit, setGenauigkeit] = useState<GenauigkeitsResponse | null>(null)
  const [stratifizierung, setStratifizierung] = useState<StratifizierungResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadTick, setReloadTick] = useState(0)
  const [genauigkeitsModus, setGenauigkeitsModus] = useState<'kompakt' | 'diagnostisch'>('kompakt')
  const [genauigkeitsTage, setGenauigkeitsTage] = useState(10)
  const [genauigkeitsZeitpunkt, setGenauigkeitsZeitpunkt] = useState<GenauigkeitsZeitpunkt>('day_ahead')
  const [ausreisserAusblenden, setAusreisserAusblenden] = useState(false)
  const [backfillRunning, setBackfillRunning] = useState(false)
  const [backfillResult, setBackfillResult] = useState<string | null>(null)
  const [backfillError, setBackfillError] = useState<string | null>(null)

  const handleWetterBackfill = useCallback(async () => {
    // D11-9(a): die Status-Meldung am Anfang NICHT leeren — sonst verschwindet die
    // „✓ …"-Zeile kurz (Block schrumpft → der Block darunter springt eine Zeile hoch
    // und wieder runter = der von Gernot beschriebene Reflow). Alte Meldung bleibt
    // stehen, bis die neue sie atomar ersetzt; den jeweils anderen Zustand am ENDE leeren.
    setBackfillRunning(true)
    try {
      const res = await wetterBackfill(anlageId, 730)
      if (res.status === 'ok') {
        // Nur wenn wirklich etwas nachgeladen wurde, die Stratifizierung neu holen +
        // tauschen — sonst „blitzt" die Sicht bei „0 Stunden / 0 Tage" grundlos.
        const geladen = (res.stunden_geupdated ?? 0) > 0 || (res.tage_geupdated ?? 0) > 0
        if (geladen) {
          setBackfillResult(`${res.stunden_geupdated ?? 0} Stunden / ${res.tage_geupdated ?? 0} Tage geladen` +
            (res.von && res.bis ? ` (${res.von} – ${res.bis})` : ''))
          setStratifizierung(await getStratifizierung(anlageId, 90).catch(() => null))
        } else {
          setBackfillResult('Wetter-Historie ist bereits vollständig — nichts nachzuladen.')
        }
        setBackfillError(null)
      } else if (res.status === 'skipped') {
        setBackfillError(`Übersprungen: ${res.grund ?? 'unbekannter Grund'}`); setBackfillResult(null)
      } else {
        setBackfillError(res.fehler ?? 'Backfill fehlgeschlagen'); setBackfillResult(null)
      }
    } catch (err) {
      setBackfillError(err instanceof Error ? err.message : 'Netzwerk-Fehler'); setBackfillResult(null)
    } finally {
      setBackfillRunning(false)
    }
  }, [anlageId])

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true); setError(null)
      try {
        const [prognosen, strat] = await Promise.all([
          aussichtenApi.getPrognosenVergleich(anlageId),
          getStratifizierung(anlageId, 90).catch(() => null),
        ])
        if (!cancelled) { setData(prognosen); setStratifizierung(strat) }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Fehler beim Laden')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => { cancelled = true }
  }, [anlageId, reloadTick])

  useEffect(() => {
    let cancelled = false
    aussichtenApi.getPrognosenGenauigkeit(anlageId, genauigkeitsTage, ausreisserAusblenden, genauigkeitsZeitpunkt)
      .then(acc => { if (!cancelled) setGenauigkeit(acc) })
      .catch(() => { if (!cancelled) setGenauigkeit(null) })
    return () => { cancelled = true }
  }, [anlageId, genauigkeitsTage, ausreisserAusblenden, genauigkeitsZeitpunkt, reloadTick])

  return {
    loading, error, data, genauigkeit, stratifizierung, anlageId,
    genauigkeitsModus, setGenauigkeitsModus, genauigkeitsTage, setGenauigkeitsTage,
    genauigkeitsZeitpunkt, setGenauigkeitsZeitpunkt,
    ausreisserAusblenden, setAusreisserAusblenden,
    backfillRunning, backfillResult, backfillError, handleWetterBackfill,
    reload: () => setReloadTick(t => t + 1),
  }
}
