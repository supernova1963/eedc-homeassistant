/**
 * Texte des Horizonts «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-1 · O-2 · O-3).
 *
 * Eine Stelle für jeden Anwender-Satz der drei Bausteine (`AussichtHeuteKopf`, `AussichtTagesverlauf`,
 * `AussichtNaechsteTage`), damit Tests und Sach-Lesedurchgang sie an einem Ort finden. **Kein Satz rechnet:**
 * jede Zahl kommt als Feld der Route `GET /aussichten/heute/{id}` herein und wird nur formatiert.
 *
 * **Beschriftung der Spanne (Gernot 11.12.2026, «Weg 1»):** der Text sagt, was gemessen ist — wie weit der Ertrag an
 * vier von fünf der letzten 90 Tage um die Prognose lag — und verspricht nichts für heute oder morgen. Eine fremde
 * Spanne (Solcast, NoxCast) beschreibt eedc nicht mit eigenen Worten: «liefert die Quelle».
 */
import { PROGNOSE_QUELLEN_NAME, fmtZahl } from '../../lib'
import type { LageSatz, SpanneTag } from '../../api/aussichten'
import { nichtGezaehltSatz as nichtGezaehltSatzF21 } from '../prognose/gueteTexte'

/** Name einer Quelle für die Anzeige (`PROGNOSE_QUELLEN_NAME`); ein unbekannter Schlüssel bleibt, wie er ist. */
export function quelleName(q: string | null | undefined): string {
  if (!q) return '—'
  return PROGNOSE_QUELLEN_NAME[q] ?? q
}

/** «12,1–22,0 kWh» — die Grenzen der Spanne, wie die Route sie liefert. */
export function spanneKurz(s: SpanneTag): string {
  return `${fmtZahl(s.unten_kwh, 1)}–${fmtZahl(s.oben_kwh, 1)} kWh`
}

/**
 * Erklärung der Spanne (Tooltip, Legende, Fuß). eedc: der Bezug aus dem Feld `spanne_bezug` der Antwort und die Zahl
 * der gezählten Tage (`tage`); fremde Quelle: nur, dass die Quelle sie liefert.
 */
export function spanneErklaerung(s: SpanneTag, bezug: string | null | undefined, tag: 'heute' | 'morgen'): string {
  if (s.quelle !== 'eedc') return `Die Spanne liefert die Quelle (${quelleName(s.quelle)}).`
  const gezaehlt = s.tage != null ? ` Gezählt sind ${s.tage} Tage mit Prognose und gemessenem Ertrag.` : ''
  return `Spanne: so weit lag der Ertrag an vier von fünf ${bezug ?? 'der letzten 90 Tage'} um die Prognose.${gezaehlt}`
    + ` Sie beschreibt die vergangenen Tage und ist keine Zusage für ${tag}.`
}

/** Die Zeile unter dem Kopf, wo eine Spanne steht: kurz, ohne Tageszahl (die steht im Tooltip der Zahl). */
export function spanneFuss(quelle: string, bezug: string | null | undefined): string {
  if (quelle !== 'eedc') return `Spanne: liefert die Quelle (${quelleName(quelle)}).`
  return `Spanne: so weit lag der Ertrag an vier von fünf ${bezug ?? 'der letzten 90 Tage'} um die Prognose — keine`
    + ' Zusage für heute oder morgen.'
}

/** Kurzer Legenden-Name des Bands im Tagesverlauf (nur eedc heute). */
export const BAND_LEGENDE = 'Spanne (eedc)'

// ─── Kopf «Heute» (O-1) ──────────────────────────────────────────────────────────

export const ERWARTET_HEUTE_ERKLAERUNG =
  'Erwartet heute: was heute bereits erzeugt wurde plus die Prognose für den Rest des Tages.'

/**
 * Die Zeile «am Morgen» unter den Kacheln — der Stand «Morgen» der Quelle der Seite (Mitschrift). Eine eigene Zeile, weil
 * die einzeilige Unterzeile der Kachel «am Morgen x kWh · Spanne a–b» schon bei 1400 px Breite kürzt. Bei NoxCast nennt
 * sie den Wert beim Namen, den NoxCast ihm gibt («Erwartung heute»), damit er nicht mit der «Prognose heute» von
 * Cockpit → Live verwechselt wird.
 */
export function amMorgenSatz(quelle: string | null, kwh: number, stunde: number | null): string {
  const wann = `Am Morgen${stunde != null ? ` (${stunde} Uhr)` : ''}`
  if (quelle === 'noxcast') return `${wann} meldete NoxCast als «Erwartung heute» ${fmtZahl(kwh, 1)} kWh.`
  return `${wann} sah die Prognose für heute ${fmtZahl(kwh, 1)} kWh.`
}

/**
 * Was «am Morgen» ist. NoxCast trägt in der Mitschrift für heute seinen Sensor «Erwartung heute» (F-8) — einen
 * anderen Wert als die «Prognose heute» in Cockpit → Live; der Satz sagt es, damit beide Zahlen nebeneinander
 * verständlich bleiben.
 */
export function amMorgenErklaerung(quelle: string | null, stunde: number | null): string {
  const um = stunde != null ? ` um ${stunde} Uhr` : ''
  if (quelle === 'noxcast') {
    return `Am Morgen: der Wert «Erwartung heute», den NoxCast${um} meldete, unverändert. NoxCast rechnet darin das bis`
      + ' dahin Gemessene schon ein. Die «Prognose heute» in Cockpit → Live ist ein anderer Wert von NoxCast: seine'
      + ' Tagesprognose vom frühen Morgen.'
  }
  return `Am Morgen: die Prognose von heute früh${um}, unverändert.`
}

export const BIS_JETZT_ERKLAERUNG =
  'Bis jetzt: was die PV heute bis zur letzten Stunde mit Messwert erzeugt hat. «—», solange es heute noch keinen Messwert gibt.'

/** «die Prognose sah dafür 9,1 kWh» — das Soll des Lage-Satzes für dieselben Stunden. */
export function sollKurz(soll: number): string {
  return `die Prognose sah dafür ${fmtZahl(soll, 1)} kWh`
}

export const REST_HEUTE_ERKLAERUNG = 'Rest heute: was die Prognose ab jetzt bis zum Ende des Tages noch erwartet.'
/** «Rest heute», wenn eedc ihn nach dem bisherigen Tag nachführt (Feld `nachfuehr_faktor` der Antwort gesetzt — nur bei
 *  der eedc-Prognose; eine fremde Quelle liefert ihren Rest selbst). */
export const REST_HEUTE_NACHGEFUEHRT_ERKLAERUNG = 'Rest heute: was die Prognose ab jetzt bis zum Ende des Tages noch'
  + ' erwartet, angepasst an den bisherigen Tag — eedc vergleicht das bisher Gemessene mit der Prognose bis zur selben'
  + ' Stunde und hebt oder senkt den Rest danach.'
export function restHeuteErklaerung(nachgefuehrt: boolean): string {
  return nachgefuehrt ? REST_HEUTE_NACHGEFUEHRT_ERKLAERUNG : REST_HEUTE_ERKLAERUNG
}

/**
 * Die Zeile «Prognose … kWh» im Tooltip an «Heute» (Cockpit → Live, Kachel «Solar-Aussicht»): was der Wert der Quelle
 * ist. eedc: der Modell-Tageswert des Prognose-Kanons, der jedem Wetterabruf folgt (`live_wetter_antwort._pv_prognose_aktiv`);
 * NoxCast: sein Sensor «Prognose heute», den NoxCast um 06:00 festschreibt; Solcast und SFML: der Wert ihres Sensors für
 * heute, wie eedc ihn gerade liest. Der zweite Satz gilt für alle.
 */
const PROGNOSE_HEUTE_ERKLAERUNG: Record<string, string> = {
  eedc: 'Die Tagesprognose von eedc, ohne das bisher Gemessene — sie folgt dem jeweils letzten Wetterbericht.',
  noxcast: 'Die Tagesprognose von NoxCast («Prognose heute»), ohne das bisher Gemessene — NoxCast schreibt sie um 06:00 fest.',
}
const PROGNOSE_HEUTE_GROSSE_ZAHL = 'Die große Zahl zeigt, worauf der Tag nach dem bisher Gemessenen hinausläuft.'
export function prognoseHeuteErklaerung(quelle: string): string {
  const erster = PROGNOSE_HEUTE_ERKLAERUNG[quelle]
    ?? `Die Tagesprognose von ${quelleName(quelle)}, ohne das bisher Gemessene — der Wert, den ${quelleName(quelle)} zuletzt`
      + ' für heute meldet.'
  return `${erster} ${PROGNOSE_HEUTE_GROSSE_ZAHL}`
}

export const MORGEN_ERKLAERUNG = 'Morgen: die Prognose für morgen.'

/**
 * Warum «Bis jetzt» + «Rest heute» nicht «Erwartet heute» ergibt (Nebenfund 1 der Sitzung 2, gesetzt nach Empfehlung):
 * «Bis jetzt» endet an der letzten Stunde mit Messwert, «Rest heute» beginnt bei der Uhr; was die Prognose für die Zeit
 * dazwischen erwartet, steckt nur in «Erwartet heute». Die Rechner bleiben; die Seite sagt es (Tooltip der drei Zahlen).
 * «Zeit seit der letzten Stunde mit Messwert» statt «laufende Stunde»: die Messgrenze kann mehr als eine Stunde hinter
 * der Uhr liegen.
 */
export const LUECKE_ERKLAERUNG =
  'Die Zeit seit der letzten Stunde mit Messwert ist noch nicht gemessen. Was die Prognose für sie bis jetzt erwartet,'
  + ' steckt in «Erwartet heute», aber weder in «Bis jetzt» noch in «Rest heute».'

/** «13:20» — die Uhr aus einem ISO-Feld der Antwort (`stand`; Ortszeit der Installation), nur ausgeschnitten. */
export function uhrAusIso(iso: string | null | undefined): string | null {
  return iso && iso.length >= 16 && iso[10] === 'T' ? iso.slice(11, 16) : null
}

/** Unterzeile von «Rest heute»: «ab jetzt (13:20 Uhr)» — die Uhr aus `stand`. */
export function restAbJetzt(uhr: string): string {
  return `ab jetzt (${uhr} Uhr)`
}

/**
 * Die Zeile unter den Kacheln, die die Grenzen von «Bis jetzt» und «Rest heute» sichtbar nennt (die einzeilige
 * Unterzeile der KPICard trägt bei «Bis jetzt» schon das Soll und kürzt). Messgrenze aus `messgrenze_slot` (Slot 13 =
 * die Stunde 12–13 Uhr, gemessen bis 13 Uhr), Uhr aus `stand`.
 */
export function zeitgrenzenSatz(messgrenzeSlot: number, uhr: string | null): string {
  const rest = uhr ? ` «Rest heute» zählt ab jetzt (${uhr} Uhr).` : ''
  return `«Bis jetzt» ist gemessen bis ${messgrenzeSlot} Uhr.${rest} Was die Prognose für die Zeit dazwischen erwartet,`
    + ' steckt nur in «Erwartet heute».'
}

/** Vermerk, wenn die Quelle der Seite den Tag nicht liefert und die eedc-Prognose dort steht (wie die Live-Kachel). */
export function rueckfallErklaerung(quelle: string | null): string {
  return `${quelleName(quelle)} liefert für diesen Tag keinen Wert — hier steht die eedc-Prognose.`
}

const LAGE_TEXT: Record<NonNullable<LageSatz['satz']>, string> = {
  heller: 'Heller als vorhergesagt',
  wie_vorhergesagt: 'Wie vorhergesagt',
  trueber: 'Trüber als vorhergesagt',
}

/** Der Lage-Satz aus dem Feld der Antwort — ohne `satz` kein Text. */
export function lageText(l: LageSatz | null | undefined): string | null {
  return l?.satz ? LAGE_TEXT[l.satz] : null
}

/** Der Zusatz am Lage-Satz: woran er misst (K3-7 Punkt 5 — der Morgen-Stand wird genannt). */
export function lageBezug(l: LageSatz): string {
  const bis = l.bis_slot != null ? `bis ${l.bis_slot} Uhr` : 'bis jetzt'
  const stand = l.morgen_stand_stunde != null ? `der Prognose von ${l.morgen_stand_stunde} Uhr` : 'der Prognose vom Morgen'
  return `gemessen ${bis}, verglichen mit ${stand} für dieselben Stunden`
}

export const LAGE_ERKLAERUNG =
  'Der Satz vergleicht, was bis jetzt gemessen ist, mit dem, was die Prognose vom Morgen für dieselben Stunden vorhergesagt hat.'

/**
 * Tag der älteren Tagesart mit lieferndem sonstigem Erzeuger (Feld `ohne_pv_stunden` der Antwort): die Stundenwerte
 * trennen PV und Erzeuger nicht — keine Fläche «Ist», kein Lage-Satz (O-2, K3-7).
 */
export const OHNE_PV_STUNDEN_SATZ =
  'Heute hat ein sonstiger Erzeuger mitgeliefert, und die Stundenwerte dieses Tages trennen ihn nicht von der PV. Deshalb'
  + ' zeigt eedc heute keine gemessenen PV-Stunden und keinen Vergleich mit der Prognose vom Morgen.'

// ─── Tagesverlauf (O-2) ──────────────────────────────────────────────────────────

/**
 * Regel F-21 (Stufen-Blatt C4, Gesetzt 5): ein Satz je Grund für die Quellen, die an dieser Anlage nicht gezählt werden.
 * Er nennt die Regel und fordert zu nichts auf. Der Wortlaut steht an einer Stelle (`prognose/gueteTexte.ts`); im
 * Tagesverlauf fehlt der Quelle die Linie.
 */
export function nichtGezaehltSatz(grund: string, quellen: readonly string[]): string {
  return nichtGezaehltSatzF21(grund, quellen, 'Linie')
}

// ─── Nächste Tage (O-3) ──────────────────────────────────────────────────────────

export const NAECHSTE_TAGE_ERKLAERUNG =
  'Je Tag der Wert der Prognosequelle dieser Anlage. Eine Spanne gibt es nur für morgen.'

/**
 * Woher das Wetter-Symbol einer Tages-Kachel kommt (Zusatz «Nächste Tage», Go Gernot 12.12.2026): die Tages-Vorhersage von
 * Open-Meteo (Route, Kanon) — auch wenn die kWh-Zahl von einer anderen Quelle stammt.
 */
export function wetterSymbolErklaerung(kwhQuelle: string | null | undefined): string {
  if (!kwhQuelle || kwhQuelle === 'eedc') {
    return 'Das Wetter-Symbol ist die Tages-Vorhersage von Open-Meteo; aus ihr rechnet auch die eedc-Prognose.'
  }
  return `Das Wetter-Symbol ist die Tages-Vorhersage von Open-Meteo; die kWh-Zahl kommt von ${quelleName(kwhQuelle)} `
    + 'und kann auf einer anderen Wetter-Vorhersage beruhen.'
}
