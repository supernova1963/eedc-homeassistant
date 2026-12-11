/**
 * Prognosen-Vergleich — die Abweichungs-Sprache (P-5 / N-50) der Quellen-Tabellen (Teilung T4 aus
 * `PrognoseVergleichTeile.tsx`): Schwellen, Ampel-Stufe, die Annotation `Abweichung` und die Kopfzelle der Δ-Spalte.
 */
import { SimpleTooltip } from '../ui/FormelTooltip'
import { KOPF_ZELLE } from '../ui/tabelleMasse'
import { alsAngezeigt } from '../../lib/werte'
import { STATUS_TEXT_CLASS, fmtZahl } from '../../lib'

// ── Abweichungs-Sprache (P-5 / N-50) ──────────────────────────────────────────
// Die Schwellen dieser Seite als benannte Konstanten — vorher standen sie zweimal
// als Literale nebeneinander und wichen im Rotton auseinander.
/** Ab hier gelb, ab {@link ABW_ROT_AB_PROZENT} rot. */
const ABW_GELB_AB_PROZENT = 10
const ABW_ROT_AB_PROZENT = 30
/** Unter dieser Referenz ist jede Prozentzahl erfunden — dann nur der absolute Wert. */
const ABW_REF_MIN_KWH = 0.05
// ⛔ `ABW_NULL_KWH = 0.05` stand hier bis 2026-08-29 mit der Begründung „was
//   betragsmäßig darunter liegt, rundet auf 0,0 und bekommt kein Richtungs-Symbol".
//   Die Absicht war richtig, die Schwelle hat sie nur GESCHÄTZT: bei 12,34 gegen
//   12,25 kWh sind es 0,09 — über der Schwelle, also „▲ 0,1" neben zweimal „12,3".
//   Seit `Abweichung` mit den angezeigten Zahlen rechnet, ist die Bedingung exakt
//   („Differenz der angezeigten Zahlen ist 0") und braucht keine Konstante mehr.
/** Ohne gemessene Referenz gilt ein Δ darunter als Rauschen und wird unterdrückt. */
const ABW_RAUSCHEN_KWH = 0.03

/** Ampel-Stufe einer Abweichung — eine Schwellen-Basis für alle drei Tabellen. */
function abweichungsStufe(pct: number): keyof typeof STATUS_TEXT_CLASS {
  return pct < ABW_GELB_AB_PROZENT ? 'ok' : pct < ABW_ROT_AB_PROZENT ? 'warnung' : 'kritisch'
}

/**
 * Abweichungs-Annotation — die EINE Stelle, an der ein Δ gerendert wird, und
 * seit P-5 auch die EINE Sprache, in der es das tut.
 *
 * Vorher beantworteten drei Tabellen auf derselben Seite dieselbe Frage
 * verschieden: das Genauigkeits-Tracking rein **relativ** („+16 %"),
 * Stundenvergleich und 7-Tage-Vergleich rein **absolut** („▲ 9,7") — und zwar
 * über dieselben vier Tage, die beide Tabellen aus `genauigkeit.tage` ziehen
 * (`.slice(-7)` hier, `.slice(-4)` dort). Gemessen am 04.08. gegen die Anlage
 * stand der 03.08./OM oben als „+16 %" und zwei Blöcke tiefer als „▲ 9,7".
 * Entscheid Gernot: **absolut und Prozent in Klammern, überall** — die Form,
 * die die Σ-Zeile seit B4 ohnehin trug.
 *
 * `gemessen` ist **keine** zweite Sprache, sondern eine Aussage über die
 * Referenz: sie ist ein gemessenes IST. Dann steht die Annotation immer, auch
 * als „± 0,0" (Rainer PN 90004) — vorher unterdrückte sie sich bei |Δ| < 0,03
 * kWh und traf je Spalte unterschiedlich zu, was in der Tabelle wie eine Lücke
 * aussah. Ohne gemessenes IST — die 7-Tage-Zukunftszeilen vergleichen gegen das
 * Mittel der Prognosen — bleibt die Unterdrückung: dort ist ein „0,0" keine
 * Aussage über die Wirklichkeit.
 */
export function Abweichung({ prognose, ist, gemessen = false, stellen = 1 }: { prognose: number; ist: number; gemessen?: boolean; stellen?: number }) {
  // ── Ob überhaupt etwas dasteht, entscheiden die ROHwerte ───────────────────
  // Das sind Aussagen über die Messung („gibt es eine tragfähige Referenz?",
  // „ist das nur Rauschen?") und keine Aussagen über die Anzeige — deshalb
  // unverändert auf `prognose`/`ist`.
  if (!gemessen) {
    if (ist < ABW_REF_MIN_KWH && prognose < ABW_REF_MIN_KWH) return null
    if (Math.abs(prognose - ist) < ABW_RAUSCHEN_KWH) return null
  }
  // ── WAS dasteht, kommt aus den ANGEZEIGTEN Zahlen ──────────────────────────
  // Die Annotation erklärt die Prognose-Zahl links von ihr und das IST darüber;
  // beide stehen mit `stellen` Nachkommastellen da. Aus den Rohwerten gerechnet
  // widersprach sie ihnen: 12,34 gegen 12,25 kWh ergab „▲ 0,1" neben zweimal
  // „12,3" (gemessen 29.08.2026, dieselbe Klasse wie Strikers Δ-Spalte in
  // T89667 #162). `alsAngezeigt` ist dafür der SoT.
  const gezeigtPrognose = alsAngezeigt(prognose, stellen)
  const gezeigtIst = alsAngezeigt(ist, stellen)
  const diff = gezeigtPrognose - gezeigtIst
  // `gezeigtIst !== 0` gehört dazu: sonst teilte eine gröbere Stellenzahl durch
  // eine angezeigte Null. Bei `stellen = 1` ändert es nichts (ist > 0,05 zeigt
  // mindestens 0,1) — es hält die Regel für jede andere Stellenzahl.
  const refTraegt = ist > ABW_REF_MIN_KWH && gezeigtIst !== 0
  const pct = refTraegt ? Math.abs(diff / gezeigtIst) * 100 : (prognose > ABW_REF_MIN_KWH ? 100 : 0)
  // Sehen beide Zahlen gleich aus, gibt es keine Richtung — ein „▼ 0,0" behauptet
  // eine Unterschreitung, die die angezeigte Zahl gar nicht hergibt.
  const arrow = diff === 0 ? '±' : diff > 0 ? '▲' : '▼'
  return (
    <span className={`text-[10px] ${STATUS_TEXT_CLASS[abweichungsStufe(pct)]}`}>
      {arrow} {fmtZahl(Math.abs(diff), stellen)}{refTraegt && ` (${prozentText(pct)})`}
    </span>
  )
}

/** Ab hier sagt die Prozentzahl nichts mehr — die absolute kWh-Zahl daneben schon. */
const ABW_PROZENT_DECKEL = 999

/**
 * Relative Abweichung als Text — gekappt (N-128).
 *
 * Der Quotient ist nach oben unbegrenzt: bei IST 0,2 kWh und Prognose 5,0 stand
 * dort „(2400 %)". Vorbestehend, aber seit P-5 an mehr Stellen erreichbar (das
 * Tracking hatte mit `ist < 0.5` ein Gate, das mit der gemeinsamen
 * Abweichungs-Sprache entfiel). Es trifft Ausfall- und Tiefwinter-Tage sowie
 * Randstunden. Gekappt wird nur die **Anzeige**; die Ampel-Stufe rechnet
 * weiter mit dem echten Wert, und der absolute kWh-Wert steht unverändert
 * daneben — dort ist die Größenordnung ablesbar, ohne dass eine vierstellige
 * Prozentzahl die Zeile sprengt.
 */
function prozentText(pct: number): string {
  return pct > ABW_PROZENT_DECKEL ? `> ${ABW_PROZENT_DECKEL} %` : `${fmtZahl(pct, 0)} %`
}

/** Kopfzelle der Δ-Spalte — je Quelle eine, farblich an ihre Wert-Spalte gebunden. */
export function AbweichungKopf({ quelle, klasse }: { quelle: string; klasse: string }) {
  return (
    <th className={`${KOPF_ZELLE} text-right ${klasse}`}>
      <SimpleTooltip text={`Abweichung ${quelle} gegen die Referenz: absolut in kWh, dahinter relativ`}>
        <span aria-label={`Abweichung ${quelle}`}>Δ</span>
      </SimpleTooltip>
    </th>
  )
}
