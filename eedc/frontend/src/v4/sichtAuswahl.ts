/**
 * sichtAuswahl — was eine Sicht beim ersten Öffnen aus ihren ersten Antworten wählt (N-834 Nachtrag, 4.12.2026).
 *
 * Das Backend hält genau diese Schlüssel nach jedem Start vorab bereit (`backend/services/vorhalten_auswahl.py`); beide Seiten
 * sind an die Fälle in `test/sichtAuswahlFaelle.json` gebunden (`test/sichtAuswahl.vertrag.test.ts` hier,
 * `tests/test_vorhalten.py` dort). Wer eine dieser Regeln ändert, ändert die Fälle — dann wird das Backend rot, bis es folgt.
 * Die Monats-Regel steht weiter in `CockpitMonatV4.tsx::waehleDefaultMonat`.
 */
import { verschiebeIsoTage } from '../lib'

/** Tage des gemeinsamen Fensters von Leiste und Tag (Cockpit → Tag). */
export const FENSTER_TAGE = 90

/** Erster Tag des gemeinsamen Fensters [gestern − 90, heute]. */
export function fensterVon(heute: string): string {
  return verschiebeIsoTage(verschiebeIsoTage(heute, -1), -FENSTER_TAGE)
}

/** Der neueste Tag der Leiste: der jüngste Tag im Fenster ohne dessen ersten Tag; `null`, wenn keiner da ist. */
export function neuesterTagDerLeiste(roh: readonly { datum: string }[], heute: string): string | null {
  const von = fensterVon(heute)
  return roh.reduce<string | null>((m, r) => (r.datum === von || (m && m >= r.datum) ? m : r.datum), null)
}

/** Das neueste Jahr einer Monatsliste (Cockpit → Jahr); `null` ohne Monate. */
export function neuestesJahr(monate: readonly { jahr: number }[]): number | null {
  return monate.reduce<number | null>((m, x) => (m !== null && m >= x.jahr ? m : x.jahr), null)
}
