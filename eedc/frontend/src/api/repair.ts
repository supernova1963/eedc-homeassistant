/**
 * Reparatur-Werkbank API (Etappe 3d Päckchen 4).
 *
 * Wrapper über /api/repair/* — siehe routes/repair.py + services/repair_orchestrator.py.
 *
 * Plan-Lebenszyklus: 1h in-memory. plan_id muss nach erfolgreichem
 * /plan persistiert werden, weil /execute/{plan_id} sie braucht.
 */

import { api } from './client'

export type RepairOperationType =
  | 'reaggregate_day'
  | 'reaggregate_range'
  | 'reaggregate_today'
  | 'vollbackfill'
  | 'kraftstoffpreis_backfill'
  | 'wetter_backfill'
  | 'delete_monatsdaten'
  | 'reset_cloud_import'
  | 'verwerfen_vor_quellbeginn'
  | 'verwerfen_vor_zeitpunkt'
  | 'solcast_rewrite'
  // E3 Daten-Checker (backend `services/repair_operationen_checker.py`)
  | 'temperatur_aus_messung'
  | 'feldwert_entfernen'
  | 'geraetewerte_loeschen'
  | 'spiegel_abgleich_tag'
  | 'mqtt_reste_entfernen'

/** Hard-Cap im Backend (REAGGREGATE_RANGE_MAX_DAYS). UI muss vorab gaten. */
export const REAGGREGATE_RANGE_MAX_DAYS = 31

export interface RepairOperationRequest {
  anlage_id: number | null
  operation: RepairOperationType
  params: Record<string, unknown>
}

export interface FieldDiff {
  table: string
  row_pk: Record<string, unknown>
  field: string
  old_value: unknown
  new_value: unknown
  source_before: string | null
  source_after: string
  decision: 'applied' | 'rejected_lower_priority' | 'no_op_same_value'
}

export interface RepairPlan {
  plan_id: string
  anlage_id: number | null
  operation: RepairOperationType
  operation_params: Record<string, unknown>
  created_at: string
  expires_at: string
  estimated_changes: Record<string, number>
  diff_preview: FieldDiff[]
  diff_total_count: number
  warnings: string[]
  operation_preview: Record<string, unknown>
}

export interface RepairResult {
  plan_id: string
  anlage_id: number | null
  operation: RepairOperationType
  executed_at: string
  actual_changes: Record<string, number>
  audit_log_ids: number[]
  operation_summary: Record<string, unknown>
}

export interface RepairPlanView {
  plan: RepairPlan
  result: RepairResult | null
}

export interface PlanResponse {
  plan: RepairPlan
  expires_in_seconds: number
}

export interface PlansListResponse {
  plans: RepairPlanView[]
}

/**
 * Operation-Metadaten für die UI: Label, Kurzbeschreibung, ob in
 * Werkbank gelistet werden soll (REAGGREGATE_TODAY + DELETE_MONATSDATEN
 * sind Single-Click-Aktionen mit eigenem UX-Pfad).
 */
export interface OperationMeta {
  type: RepairOperationType
  label: string
  description: string
  inWorkbench: boolean
}

export const OPERATION_META: OperationMeta[] = [
  {
    type: 'reaggregate_day',
    label: 'Tag neu aggregieren',
    description:
      'Lädt SensorSnapshots eines Tages frisch aus HA-Statistics und baut Stundenwerte + Tageszusammenfassung neu. Idempotent. ' +
      'Die Tages-Kennzahlen aus den gespeicherten Stundenwerten aus Home Assistant gleicht der nächtliche Lauf ab — ' +
      'oder „Gespeicherte Stundenwerte jetzt abgleichen".',
    inWorkbench: true,
  },
  {
    type: 'reaggregate_range',
    label: 'Mehrere Tage neu aggregieren',
    description:
      `Seriell pro Tag (max. ${REAGGREGATE_RANGE_MAX_DAYS}) — Prognosen + Korrekturprofil-Daten bleiben erhalten, ` +
      'Per-Feld-Provenance älterer Verfahrensläufe wird überschrieben. Ohne Support-Anspruch.',
    inWorkbench: true,
  },
  {
    type: 'vollbackfill',
    label: 'Lücken aus HA-LTS nachfüllen',
    description:
      'Füllt fehlende Tage aus HA Long-Term Statistics — additiv, bestehende Tage bleiben unverändert.',
    inWorkbench: true,
  },
  {
    type: 'kraftstoffpreis_backfill',
    label: 'Kraftstoffpreise nachpflegen',
    description:
      'EU Oil Bulletin Wochenpreise (Euro-Super 95) für offene Tages- bzw. Monatsdaten-Zeilen.',
    inWorkbench: true,
  },
  {
    type: 'wetter_backfill',
    label: 'Wetterreihe nachziehen',
    description:
      'Holt Globalstrahlung, Sonnenstunden und Ø Temperatur aller abgeschlossenen Monate von der an der Anlage gewählten Wetterquelle. Vorhandene Werte werden ersetzt — eine Reihe aus zwei Anbietern ist nicht vergleichbar (Sonnenstunden: Faktor 1,6–2,0). Der laufende Monat bleibt draußen.',
    inWorkbench: true,
  },
  {
    type: 'reset_cloud_import',
    label: 'Cloud-Import-Werte zurücksetzen',
    description:
      'Setzt alle Felder zurück, die zuletzt von einem Cloud-Connector geschrieben wurden. Hierarchie wird durchbrochen (force_override). Optional pro Provider filterbar.',
    inWorkbench: true,
  },
  {
    type: 'verwerfen_vor_quellbeginn',
    label: 'Werte vor dem Sensorbeginn verwerfen',
    description:
      'Nach einem Sensortausch: verwirft für EIN Feld die Werte des alten Sensors vor dem Beginn des neuen — ' +
      'in den gespeicherten Stundenwerten aus Home Assistant und in den Stunden- und Tageswerten dieses Felds ' +
      '(Monate mit Monatsabschluss bleiben unberührt). Zählerstände, gespeicherte Monatswerte und alle anderen Felder ' +
      'bleiben. Trägt das Feld behaltene Werte aus der Zeit vor der Statistik seines Sensors, heißt die Operation in ' +
      'der Vorschau „Behaltene Werte löschen“ und wirkt wie „Daten vor der Änderung löschen“. Tage, an denen sich das ' +
      'Feld einen Tageswert mit einem anderen Feld teilt, bildet eedc danach neu, wenn sich dabei kein anderer Wert ' +
      'ändert. In eedc nicht umkehrbar — zurück nur aus einem Vollbackup von vorher; die Vorschau sagt, was danach geschieht.',
    inWorkbench: true,
  },
  {
    // Fund-Päckchen H (H1): Backend `services/verwerfen_vor_zeitpunkt.py`.
    type: 'verwerfen_vor_zeitpunkt',
    label: 'Werte eines Felds vor einem Zeitpunkt verwerfen',
    description:
      'Verwirft für EIN Feld alle Werte vor einem gewählten Zeitpunkt — in den gespeicherten Stundenwerten aus Home Assistant, in den Zählerständen und in ' +
      'den Stunden- und Tageswerten dieses Felds, auch in Monaten mit Monatsabschluss —, als wäre seine Quelle erst ' +
      'ab dann zugeordnet; danach bildet eedc die betroffenen Tage im Hintergrund für alle Felder neu — am Tag des ' +
      'Zeitpunkts (und, wenn das Feld vor dem Zeitpunkt keine gespeicherte Stunde hat, an den Tagen bis zu seiner ' +
      'ersten) können sich auch Werte anderer Felder ändern, an den übrigen Tagen nur, was auch «Tag neu ' +
      'aggregieren» ändert. Wetter, Preise und gespeicherte Monatswerte bleiben. ' +
      'In eedc nicht umkehrbar — zurück nur aus einem Vollbackup von vorher; die Vorschau sagt, was danach geschieht.',
    inWorkbench: true,
  },
  // E3 Daten-Checker: die Knöpfe der Befunde als Operationen (Labels wörtlich wie `repair_protokoll.OPERATION_LABELS`,
  // Vitest-Spiegel `src/test/operation-labels.test.ts`).
  {
    type: 'temperatur_aus_messung',
    label: 'Temperatur aus Messung übernehmen',
    description:
      'Trägt die Ø Temperatur in Monate ohne Wert ein — aus deinen eigenen Messwerten (Stundenmittel, sonst Tages-Min/Max), ' +
      'ohne Netzabruf. Gepflegte Werte bleiben unberührt.',
    inWorkbench: true,
  },
  {
    type: 'geraetewerte_loeschen',
    label: 'Messwerte ohne Monatszeile entfernen',
    description:
      'Entfernt die Messwerte einzelner Geräte eines Monats, der keine Zählerzeile mehr hat — endgültig. ' +
      'Wer die Werte behalten will, erfasst den Monat neu; dann gehören sie wieder dazu.',
    inWorkbench: true,
  },
  {
    type: 'spiegel_abgleich_tag',
    label: 'Aus Home Assistant neu übernehmen',
    description:
      'Übernimmt die Zählerstatistik eines Tages neu aus Home Assistant und baut den Tag danach auf — ' +
      'wirksam, wenn du dort korrigiert hast.',
    inWorkbench: true,
  },
  {
    type: 'feldwert_entfernen',
    label: 'Wert in nicht geführtem Feld entfernen',
    description: 'Entfernt einen gespeicherten Wert aus einem Feld, das das Gerät nicht führt — endgültig (Knopf im Daten-Checker).',
    inWorkbench: false,
  },
  {
    // 4.12.2026: Backend `services/mqtt_export_reste.py` (Knopf im Daten-Checker, nicht in der Werkbank).
    type: 'mqtt_reste_entfernen',
    label: 'MQTT-Sensoren gelöschter Anlagen entfernen',
    description: 'Nimmt die MQTT-Sensoren gelöschter Anlagen aus Home Assistant heraus — endgültig (Knopf im Daten-Checker).',
    inWorkbench: false,
  },
  {
    type: 'reaggregate_today',
    label: 'Heutigen Tag neu aggregieren',
    description: 'Triggert sofortige Neu-Aggregation für alle Anlagen.',
    inWorkbench: false,
  },
  {
    type: 'delete_monatsdaten',
    label: 'Monatsdaten löschen',
    description: 'Löscht eine Monatsdaten-Row mit Audit-Log.',
    inWorkbench: false,
  },
  {
    type: 'solcast_rewrite',
    label: 'Solcast-Schreiber konsolidieren',
    description: 'Päckchen 6 — noch nicht implementiert.',
    inWorkbench: false,
  },
]

/** Antwort von `POST /energie-profil/{id}/kanal-abgleich` — der Lauf des Nachtjobs 02:45 für eine Anlage
 *  (`kanal/konsistenz.konsistenz_anlage`). `meldung` ist der Satz für die Ergebniszeile (Backend-Text). */
export interface KanalAbgleichErgebnis {
  anlage_id: number
  hat_spiegel: boolean
  kanaele: number
  abschnitte: number
  gleich: number
  korrigiert: { key: string; ab_ts: number; zeilen: number }[]
  gekuerzt: { key: string; ha_erste_ts: number; behalten: number }[]
  uebersprungen: Record<string, number>
  fehler: number
  meldung: string
}

/** MartyBr (simon42 #429): ein Satz, wann man den Abgleich braucht. */
export const KANAL_ABGLEICH_BESCHREIBUNG =
  'Nach einer Korrektur in Home Assistant (Einstellungen → Werkzeuge → Statistik → „Summe anpassen“; in älteren ' +
  'Home-Assistant-Versionen unter Entwicklerwerkzeuge → Statistik): ' +
  'übernimmt sie sofort in die bei eedc gespeicherten Stundenwerte aus Home Assistant, aus denen die Tages- und ' +
  'Monats-Kennzahlen kommen — ' +
  'derselbe Abgleich wie nachts um 02:45. Stundenwerte baut er nicht neu.'

/** Ein Feld mit Sensortausch (`GET /repair/kanal-auswahl`) — Auswahl für „Werte vor dem Sensorbeginn verwerfen".
 *  `vorbelegung` = Beginn der jüngsten Quelle (`YYYY-MM-DDTHH:MM`, Zeitzone von Home Assistant). */
export interface KanalQuelleInfo {
  gueltig_ab: string
  familie: string
  statistic_id: string | null
  verworfen_am: string | null
}

export interface KanalAuswahlEintrag {
  key: string
  label: string
  investition_id: number | null
  typ: string | null
  quellen: KanalQuelleInfo[]
  vorbelegung: string
}

export const repairApi = {
  plan: (req: RepairOperationRequest, signal?: AbortSignal): Promise<PlanResponse> =>
    api.post('/repair/plan', req, { signal }),

  execute: (planId: string, signal?: AbortSignal): Promise<RepairResult> =>
    api.post(`/repair/execute/${planId}`, undefined, { signal }),

  listPlans: (anlageId: number, limit = 20): Promise<PlansListResponse> =>
    api.get(`/repair/plans?anlage_id=${anlageId}&limit=${limit}`),

  discard: (planId: string): Promise<void> =>
    api.delete(`/repair/plans/${planId}`),

  /** Felder mit Sensortausch für „Werte vor dem Sensorbeginn verwerfen"; mit `alle` jedes Feld mit Zähler- oder
   * Stand-Kanal für „Werte eines Felds vor einem Zeitpunkt verwerfen" (nur lesend). */
  kanalAuswahl: (anlageId: number, alle = false): Promise<{ kanaele: KanalAuswahlEintrag[] }> =>
    api.get(`/repair/kanal-auswahl?anlage_id=${anlageId}${alle ? '&alle=true' : ''}`),

  /** Gespeicherte Stundenwerte jetzt abgleichen (direkter Pfad ohne Plan, wie das Löschen). */
  kanalAbgleich: (anlageId: number): Promise<KanalAbgleichErgebnis> =>
    api.post(`/energie-profil/${anlageId}/kanal-abgleich`),
}
