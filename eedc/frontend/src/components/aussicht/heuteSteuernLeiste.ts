/**
 * Die Zeilen der Tagesleiste im Block «Heute steuern» (Vorschlag A «Tagesleiste», Gernot 12.12.2026).
 *
 * **Jede Zahl ist ein Feld der Antwort** `GET /aussichten/heute/{id}/steuern`: der erwartete Überschuss je Stunde
 * (`stundenprofil_kwh` des Sensors «Überschuss-Prognose heute»), Kosten und Preis je kWh und Stunde
 * (`kosten_profil_cent_kwh`, `preis_profil_cent_kwh` von «Bestes Fenster ab»), das erwartete Heizstrom-Profil
 * (`heizstrom_stundenprofil_kwh`), die Fenster mit `ab`/`bis`, die günstigen Heizstunden, «Speicher voll/leer um».
 * Welche Stunde ein Platz der Reihen trägt, sagt das Feld `tagesachse` der Antwort (Backward-Slot) — dieses Modul legt
 * keinen Platz selbst auf eine Uhrzeit. Es ordnet zu und beschriftet; es rechnet nichts.
 */
import type { AchsenStunde, SteuerFenster, SteuerGeraet, SteuernAntwort, SteuerWert } from '../../api/aussichten'
import { TAGESLEISTE_FARBEN } from '../../lib/colors'
import {
  KEIN_UEBERSCHUSS_ERWARTET, KOSTEN_UNTER, LEISTE_TITEL, SONSTIGES_UNTER, SPEICHER_KURZ, fensterBetraege,
  herkunftZeilen, keinGuenstigeresFensterSatz, sensorWert, uhrAusIso, zahl, zeitpunkt, zeitraumText,
} from './heuteSteuernTexte'

/** Eine Stunde einer Reihe: Zeitraum aus der Achse, Wert des Platzes, Tooltip. */
export interface LeistenStunde { ab: string; bis: string; wert: number; tipp: string }
/** Ein Balken (`bis` gesetzt) oder eine Marke (`bis` = null) mit kurzer Beschriftung an der Marke. */
export interface LeistenStueck { ab: string; bis: string | null; tipp: string; marke?: string }

export type LeistenSpur =
  | { art: 'saeulen'; farbe: string; stunden: LeistenStunde[]; blass?: boolean }
  | { art: 'streifen'; farbe: string; stunden: LeistenStunde[]; rahmen: LeistenStueck | null; rahmenFarbe: string }
  | { art: 'stuecke'; farbe: string; stuecke: LeistenStueck[] }

/** Ein Abschnitt im Tooltip am «i»: der Wert mit Herkunft, Sensor, «an Home Assistant», Formel und Berechnung. */
export interface HerkunftAbschnitt { titel: string; zeilen: string[] }

export interface LeistenZeile {
  id: string
  titel: string
  unter: string | null
  /** Was die Zeile als Text sagt (sichtbar unter der Spur). */
  text: string[]
  /** Statt einer Spur ein Satz (kein Überschuss erwartet · kein günstigeres Fenster). */
  satz: string | null
  spuren: LeistenSpur[]
  herkunft: HerkunftAbschnitt[]
}

const attr = (w: SteuerWert, k: string): unknown => w.sensor.attribute?.[k]
const reihe = (v: unknown): (number | null)[] => (Array.isArray(v) ? v.map((x) => (typeof x === 'number' ? x : null)) : [])
const iso = (v: unknown): string | null => (typeof v === 'string' && uhrAusIso(v) ? v : null)

/** Der Abschnitt eines Sensorwerts für das «i» der Zeile (die bisherigen Tooltip-Inhalte: Herkunft und Formel). */
export function herkunftAbschnitt(w: SteuerWert, a: SteuernAntwort, titel?: string): HerkunftAbschnitt {
  const s = w.sensor
  return {
    titel: `${titel ?? s.name}: ${sensorWert(w, a.stand)}`,
    zeilen: [
      ...herkunftZeilen(w, w.modell, a.modelle),
      `Formel: ${s.formel}`,
      // Steht kein Wert da, steht auch keine gefüllte Rechnung im Tooltip (Regel der Kacheln, N-579 — seit die Kacheln von
      // «Heute steuern» nur noch dieses eine «i» tragen, gilt sie hier).
      ...(s.berechnung && s.value != null ? [`Berechnung: ${s.berechnung}`] : []),
    ],
  }
}

/** Die Stunden einer Reihe, deren Platz auf der Achse von heute liegt — mit dem Wert, den die Reihe dort trägt. */
export function stundenDerReihe(
  werte: (number | null)[], achse: AchsenStunde[], tipp: (zeit: string, wert: number, p: AchsenStunde) => string,
  standIso: string,
): LeistenStunde[] {
  const out: LeistenStunde[] = []
  for (const p of achse) {
    const wert = werte[p.platz]
    if (wert == null) continue
    out.push({ ab: p.ab, bis: p.bis, wert, tipp: tipp(zeitraumText(p.ab, p.bis, standIso), wert, p) })
  }
  return out
}

/**
 * Die günstigen Heizstunden («07:00», «08:00» …, Beginn je Stunde) als zusammenhängende Stücke: jede Stunde ist der
 * Platz der Achse mit diesem Beginn; aufeinanderfolgende Plätze bilden ein Stück von `ab` des ersten bis `bis` des
 * letzten. Eine Stunde ohne Platz (keine Achse) bleibt außen vor — der Text nennt die Stunden dann einzeln.
 */
export function heizStuecke(stunden: string[], achse: AchsenStunde[], standIso: string): LeistenStueck[] {
  const tag = standIso.slice(0, 10)
  const plaetze = achse
    .filter((p) => p.ab.slice(0, 10) === tag && stunden.includes(uhrAusIso(p.ab) ?? ''))
    .sort((x, y) => x.platz - y.platz)
  const stuecke: { von: AchsenStunde; bis: AchsenStunde }[] = []
  for (const p of plaetze) {
    const letztes = stuecke[stuecke.length - 1]
    if (letztes && letztes.bis.bis === p.ab) letztes.bis = p
    else stuecke.push({ von: p, bis: p })
  }
  return stuecke.map((s) => ({ ab: s.von.ab, bis: s.bis.bis, tipp: `günstig ${zeitraumText(s.von.ab, s.bis.bis, standIso)}` }))
}

function ueberschussZeile(a: SteuernAntwort, achse: AchsenStunde[]): LeistenZeile | null {
  const w = a.ueberschuss.find((x) => x.sensor.key === 'eedc_ueberschuss_prognose_heute_kwh')
  if (!w) return null
  const bloecke = (Array.isArray(attr(w, 'fenster')) ? attr(w, 'fenster') as Record<string, unknown>[] : [])
    .map((b) => (iso(b.ab) && iso(b.bis) ? zeitraumText(b.ab as string, b.bis as string, a.stand) : null))
    .filter((t): t is string => t != null)
  const stunden = stundenDerReihe(reihe(attr(w, 'stundenprofil_kwh')), achse,
    (zeit, wert) => `${zeit}: ${zahl(wert)} kWh Überschuss erwartet`, a.stand).filter((s) => s.wert > 0)
  const leer = bloecke.length === 0 && stunden.length === 0
  return {
    id: 'ueberschuss', titel: LEISTE_TITEL.ueberschuss, unter: bloecke.length ? bloecke.join(', ') : null,
    text: [], satz: leer ? KEIN_UEBERSCHUSS_ERWARTET : null,
    spuren: leer ? [] : [{ art: 'saeulen', farbe: TAGESLEISTE_FARBEN.ueberschuss, stunden }],
    herkunft: [herkunftAbschnitt(w, a)],
  }
}

/** Das Fenster, das der Sensor «Bestes Fenster ab» meint: das für 2 Stunden, sonst die Dauer mit seinem Beginn. */
export function gemeintesFenster(w: SteuerWert): Record<string, unknown> | null {
  const dauern = ['dauer_2h', 'dauer_1h', 'dauer_3h', 'dauer_4h']
    .map((k) => attr(w, k))
    .filter((d): d is Record<string, unknown> => d != null && typeof d === 'object')
  return dauern.find((d) => d.ab === w.sensor.value) ?? dauern[0] ?? null
}

function kostenZeile(a: SteuernAntwort, achse: AchsenStunde[]): LeistenZeile | null {
  const w = a.ueberschuss.find((x) => x.sensor.key === 'eedc_bestes_fenster_ab')
  const kosten = w ? reihe(attr(w, 'kosten_profil_cent_kwh')) : []
  if (!w || kosten.length === 0) return null
  const preis = reihe(attr(w, 'preis_profil_cent_kwh'))
  const f = gemeintesFenster(w)
  const stunden = typeof f?.stunden === 'number' ? f.stunden : 2
  const delta = typeof f?.delta_cent_kwh_vs_jetzt === 'number' ? f.delta_cent_kwh_vs_jetzt : null
  const mittel = typeof f?.kosten_cent_kwh === 'number' ? f.kosten_cent_kwh : null
  const herkunft = [herkunftAbschnitt(w, a)]
  // Kein Fenster ist günstiger als jetzt (das Feld trägt keinen Vorteil): ein Satz statt eines leeren Streifens.
  if (delta != null && delta >= 0 && mittel != null) {
    return { id: 'kosten', titel: LEISTE_TITEL.kosten, unter: null, text: [], satz: keinGuenstigeresFensterSatz(stunden, mittel),
      spuren: [], herkunft }
  }
  const ab = iso(f?.ab)
  const bis = iso(f?.bis)
  const zeit = ab && bis ? zeitraumText(ab, bis, a.stand) : null
  return {
    id: 'kosten', titel: LEISTE_TITEL.kosten, unter: KOSTEN_UNTER,
    text: zeit ? [`günstigste ${stunden === 1 ? 'Stunde' : `${stunden} Stunden`} ${zeit}${mittel != null ? `, im Mittel ${zahl(mittel)} ct/kWh` : ''}`] : [],
    satz: null,
    spuren: [{
      art: 'streifen', farbe: TAGESLEISTE_FARBEN.kosten, rahmenFarbe: TAGESLEISTE_FARBEN.kostenRahmen,
      stunden: stundenDerReihe(kosten, achse, (z, k, p) =>
        `${z}: Kosten ${zahl(k)} ct/kWh${preis[p.platz] != null ? ` · Preis ${zahl(preis[p.platz]!)} ct/kWh` : ''}`, a.stand),
      // Der Rahmen nur, wenn das Fenster heute beginnt — ein Fenster von morgen liegt nicht auf der Achse von heute.
      rahmen: ab && bis && ab.slice(0, 10) === a.stand.slice(0, 10) ? { ab, bis, tipp: `günstigste ${stunden} Stunden ${zeit}` } : null,
    }],
    herkunft,
  }
}

const jaNein = (w: SteuerWert, stand: string): string =>
  typeof w.sensor.value === 'boolean' ? (w.sensor.value ? 'ja' : 'nein') : sensorWert(w, stand)

function speicherZeile(a: SteuernAntwort): LeistenZeile | null {
  if (a.speicher.length === 0) return null
  const je = new Map(a.speicher.map((w) => [w.sensor.key, w]))
  const vollTs = je.get('eedc_speicher_voll_um_ts')
  const marken: LeistenStueck[] = []
  const tag = a.stand.slice(0, 10)
  for (const [w, marke] of [[vollTs, 'voll'], [je.get('eedc_speicher_leer_um_ts'), 'leer']] as const) {
    const zeit = w ? iso(w.sensor.value) : null
    if (w && zeit && zeit.slice(0, 10) === tag) marken.push({ ab: zeit, bis: null, marke, tipp: `${marke} um ${zeitpunkt(zeit, a.stand)}` })
  }
  const text = a.speicher
    // «Speicher voll um» als Text und als Zeitstempel sagen dasselbe — der Text steht nur im «i».
    .filter((w) => !(w.sensor.key === 'eedc_speicher_voll_um' && vollTs))
    .map((w) => `${SPEICHER_KURZ[w.sensor.key] ?? w.sensor.name}${typeof w.sensor.value === 'boolean' ? ':' : ''} ${jaNein(w, a.stand)}`)
  return {
    id: 'speicher', titel: LEISTE_TITEL.speicher, unter: null, text: [text.join(' · ')], satz: null,
    spuren: marken.length ? [{ art: 'stuecke', farbe: TAGESLEISTE_FARBEN.speicher, stuecke: marken }] : [],
    herkunft: a.speicher.map((w) => herkunftAbschnitt(w, a)),
  }
}

const FENSTER_ART: Record<string, { titel: string; farbe: string }> = {
  wp_heizfenster_stunden: { titel: LEISTE_TITEL.heizen, farbe: TAGESLEISTE_FARBEN.heizen },
  wp_warmwasser_fenster_ab: { titel: LEISTE_TITEL.warmwasser, farbe: TAGESLEISTE_FARBEN.warmwasser },
  wp_kuehlfenster_ab: { titel: LEISTE_TITEL.kuehlen, farbe: TAGESLEISTE_FARBEN.kuehlen },
}

const geraetName = (g: SteuerGeraet) => g.bezeichnung ?? g.typ ?? 'Gerät'

/** Ein Fenster mit `ab`/`bis` (Warmwasser, Kühlen, sonstiger Verbraucher): Balken, ohne Ende eine Marke. */
function fensterZeile(g: SteuerGeraet, f: SteuerFenster, a: SteuernAntwort): LeistenZeile {
  const art = FENSTER_ART[f.wert.sensor.key]
  const ab = iso(attr(f.wert, 'ab')) ?? iso(f.wert.sensor.value)
  const bis = iso(attr(f.wert, 'bis'))
  const zeit = ab && bis ? zeitraumText(ab, bis, a.stand) : ab ? `ab ${zeitpunkt(ab, a.stand)}` : sensorWert(f.wert, a.stand)
  const stueck: LeistenStueck[] = ab && ab.slice(0, 10) === a.stand.slice(0, 10)
    ? [{ ab, bis, tipp: `${f.wert.sensor.name}: ${zeit}`, ...(bis ? {} : { marke: 'ab' }) }] : []
  return {
    id: `${g.investition_id}:${f.wert.sensor.key}`,
    titel: art?.titel ?? geraetName(g),
    unter: art ? geraetName(g) : SONSTIGES_UNTER,
    text: [[zeit, ...fensterBetraege(f)].join(' · ')],
    satz: null,
    spuren: stueck.length ? [{ art: 'stuecke', farbe: art?.farbe ?? TAGESLEISTE_FARBEN.sonstiges, stuecke: stueck }] : [],
    herkunft: [herkunftAbschnitt(f.wert, a, `${geraetName(g)} · ${f.wert.sensor.name}`)],
  }
}

/**
 * Das Heizfenster: eedc rechnet es einmal je Anlage für alle Wärmepumpen zusammen (`FensterVerteilung.heizfenster`);
 * jede Wärmepumpe trägt dieselben Stunden und dieselbe Ersparnis. Geräte mit denselben Stunden und derselben Ersparnis
 * teilen sich deshalb eine Zeile, der Betrag steht einmal (er gilt für das gemeinsame Fenster, nicht je Gerät).
 */
function heizZeilen(eintraege: { g: SteuerGeraet; f: SteuerFenster }[], a: SteuernAntwort, achse: AchsenStunde[]): LeistenZeile[] {
  const gruppen = new Map<string, { g: SteuerGeraet; f: SteuerFenster }[]>()
  for (const e of eintraege) {
    const schluessel = JSON.stringify([attr(e.f.wert, 'guenstige_heizstunden'), e.f.ersparnis_cent])
    gruppen.set(schluessel, [...(gruppen.get(schluessel) ?? []), e])
  }
  return [...gruppen.values()].map((gruppe) => {
    const { f } = gruppe[0]
    const uhren = (attr(f.wert, 'guenstige_heizstunden') as string[] | undefined) ?? []
    const stuecke = heizStuecke(uhren, achse, a.stand)
    const heizzeit = attr(f.wert, 'heizzeit_stunden')
    const zeit = stuecke.length ? `günstig ${stuecke.map((s) => zeitraumText(s.ab, s.bis!, a.stand)).join(', ')}`
      : `günstige Stunden: ${uhren.join(', ')} Uhr`
    const v = f.wert.sensor.value
    const anzahl = typeof heizzeit === 'number' && typeof v === 'number'
      ? `${zahl(v)} von ${heizzeit} Stunden der Heizzeit` : sensorWert(f.wert, a.stand)
    const profil = stundenDerReihe(reihe(attr(f.wert, 'heizstrom_stundenprofil_kwh')), achse,
      (z, kwh) => `${z}: ${zahl(kwh)} kWh Heizstrom erwartet`, a.stand).filter((s) => s.wert > 0)
    return {
      id: `heizen:${gruppe.map((e) => e.g.investition_id).join(',')}`,
      titel: LEISTE_TITEL.heizen,
      unter: gruppe.map((e) => geraetName(e.g)).join(', '),
      text: [[zeit, anzahl, ...fensterBetraege(f)].join(' · ')],
      satz: null,
      spuren: [
        ...(profil.length ? [{ art: 'saeulen' as const, farbe: TAGESLEISTE_FARBEN.heizstrom, stunden: profil, blass: true }] : []),
        ...(stuecke.length ? [{ art: 'stuecke' as const, farbe: TAGESLEISTE_FARBEN.heizen, stuecke }] : []),
      ],
      herkunft: gruppe.map((e) => herkunftAbschnitt(e.f.wert, a, `${geraetName(e.g)} · ${e.f.wert.sensor.name}`)),
    }
  })
}

/** Die Zeilen der Tagesleiste in dieser Reihenfolge: Überschuss, Kosten, Speicher, dann die Geräte-Fenster. */
export function leistenZeilen(a: SteuernAntwort): LeistenZeile[] {
  const achse = a.tagesachse ?? []
  const heiz: { g: SteuerGeraet; f: SteuerFenster }[] = []
  const geraete: LeistenZeile[] = []
  for (const g of a.fenster) {
    for (const f of g.fenster) {
      if (f.wert.sensor.key === 'wp_heizfenster_stunden') heiz.push({ g, f })
      else geraete.push(fensterZeile(g, f, a))
    }
  }
  return [ueberschussZeile(a, achse), kostenZeile(a, achse), speicherZeile(a), ...heizZeilen(heiz, a, achse), ...geraete]
    .filter((z): z is LeistenZeile => z != null)
}

