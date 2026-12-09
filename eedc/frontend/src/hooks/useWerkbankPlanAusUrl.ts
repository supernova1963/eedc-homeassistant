/**
 * useWerkbankPlanAusUrl — die Werkbank zeigt einen vorhandenen Plan aus der Adresse (`plan=<id>`, Etappe E3).
 *
 * Der Vorschau-Kasten im Daten-Checker springt mit «Details in der Werkbank» hierher
 * (`/einstellungen/daten?block=energieprofil&karte=werkbank&plan=<id>`). Der Hook liest `plan` an **einer** Stelle,
 * sucht ihn im Verlauf der Anlage (`GET /repair/plans`, kein neuer Endpunkt), reicht ihn einmal an `onPlan` und entfernt
 * den Parameter danach (Muster `bearbeiten`). Ein abgelaufener oder ausgeführter Plan wird nicht gezeigt.
 *
 * Fix 4.3.3 (F2): ein Befund kann die Werkbank mit einer **vorbelegten** Operation öffnen
 * (`operation=verwerfen_vor_zeitpunkt&kanal=<Schlüssel>&zeitpunkt=JJJJ-MM-TTTHH:MM`, Backend
 * `daten_checker/ziele.py::ziel_werkbank`). Der Hook reicht Operation und Werte einmal an `onVorbelegung` — das Formular ist
 * gefüllt, es entsteht kein Plan und nichts wird ausgeführt — und entfernt die Parameter danach.
 *
 * Vollbackup S6 (G-7): das Ergebnis des Zurückspielens öffnet «Lücken aus HA-LTS nachfüllen» vorbelegt
 * (`operation=vollbackfill&von=JJJJ-MM-TT&bis=JJJJ-MM-TT`, Backend `ziele.ziel_werkbank`); K4 (Z-B1, 9.12.2026) dazu «Tag neu
 * aggregieren» für den Tag des Vollbackups (`operation=reaggregate_day&datum=JJJJ-MM-TT`).
 */
import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { repairApi, type RepairPlan } from '../api/repair'

/** Operationen, die ein Sprung vorbelegen darf. */
const VORBELEGBAR = ['verwerfen_vor_zeitpunkt', 'vollbackfill', 'reaggregate_day'] as const
export type VorbelegbareOperation = typeof VORBELEGBAR[number]

export type WerkbankVorbelegung =
  | { operation: 'verwerfen_vor_zeitpunkt'; kanal: string; datum: string; stunde: string }
  | { operation: 'vollbackfill'; von: string; bis: string }
  | { operation: 'reaggregate_day'; datum: string }

const TAG = /^\d{4}-\d{2}-\d{2}$/

/** Die Vorbelegung aus der Adresse — `null`, wenn sie fehlt oder nicht lesbar ist. */
export function vorbelegungAusAdresse(p: URLSearchParams): WerkbankVorbelegung | null {
  const operation = p.get('operation')
  if (operation === 'vollbackfill') {
    const von = p.get('von') ?? ''
    const bis = p.get('bis') ?? ''
    return TAG.test(von) && TAG.test(bis) ? { operation, von, bis } : null
  }
  if (operation === 'reaggregate_day') {
    const datum = p.get('datum') ?? ''
    return TAG.test(datum) ? { operation, datum } : null
  }
  const kanal = p.get('kanal')
  const treffer = /^(\d{4}-\d{2}-\d{2})T(\d{2}):\d{2}$/.exec(p.get('zeitpunkt') ?? '')
  if (operation !== 'verwerfen_vor_zeitpunkt' || !kanal || !treffer) return null
  return { operation, kanal, datum: treffer[1], stunde: treffer[2] }
}

export function useWerkbankPlanAusUrl(
  anlageId: number,
  onPlan: (plan: RepairPlan) => void,
  onVorbelegung?: (v: WerkbankVorbelegung) => void,
): void {
  const [searchParams, setSearchParams] = useSearchParams()
  const planId = searchParams.get('plan')
  const vorbelegung = searchParams.get('operation')

  useEffect(() => {
    if (!vorbelegung) return
    const v = vorbelegungAusAdresse(searchParams)
    if (v && onVorbelegung) onVorbelegung(v)
    const naechste = new URLSearchParams(searchParams)
    for (const k of ['operation', 'kanal', 'zeitpunkt', 'von', 'bis', 'datum']) naechste.delete(k)
    setSearchParams(naechste, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vorbelegung, anlageId])

  useEffect(() => {
    if (!planId) return
    let ab = false
    repairApi.listPlans(anlageId)
      .then((r) => {
        if (ab) return
        const treffer = r.plans.find((v) => v.plan.plan_id === planId && !v.result)
        if (treffer) onPlan(treffer.plan)
      })
      .catch(() => undefined)
      .finally(() => {
        if (ab) return
        const naechste = new URLSearchParams(searchParams)
        naechste.delete('plan')
        setSearchParams(naechste, { replace: true })
      })
    return () => { ab = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [planId, anlageId])
}
