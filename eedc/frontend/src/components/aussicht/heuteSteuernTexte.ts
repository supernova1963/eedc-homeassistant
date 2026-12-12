/**
 * Texte des Blocks «Heute steuern» (Cockpit → Aussicht, Horizont «Heute»; «App: Prognose-Seiten», Stufe C4, O-4).
 *
 * Eine Stelle für jeden Anwender-Satz des Bausteins `HeuteSteuern`, damit Tests und Sach-Lesedurchgang sie an einem Ort
 * finden. **Kein Satz rechnet:** jede Zahl kommt als Feld der Route `GET /aussichten/heute/{id}/steuern` herein — ein Wert
 * des Export-Sensors, wie REST und MQTT ihn tragen — und wird nur formatiert. Die drei Grenz-Sätze (O-4 Punkt 5 und 11)
 * und die Sätze «nichts zu verschieben» und «fehlende Grundlage» (K3-11) stehen hier wörtlich.
 */
import { WT_KURZ, fmtZahl } from '../../lib'
import type { SteuerFenster, SteuerWert } from '../../api/aussichten'
import { uhrAusIso } from './aussichtHeuteTexte'

export { uhrAusIso }

/** Ziel des Sprungs an jedem Wert: *Einstellungen → Integration*, Block «MQTT-Export» aufgeklappt (`?block=`). */
export const MQTT_EXPORT_HREF = '#/einstellungen/integration?block=ha-export'


/** «16:00 Uhr», an einem anderen Tag als dem des Laufs «So., 06.12., 09:00 Uhr» — beide Tage aus den Feldern. */
export function zeitpunkt(iso: string, standIso: string): string {
  const uhr = uhrAusIso(iso)
  if (!uhr) return iso
  const tag = iso.slice(0, 10)
  if (tag === standIso.slice(0, 10)) return `${uhr} Uhr`
  const d = new Date(`${tag}T12:00:00`)
  return `${WT_KURZ[d.getDay()]}., ${d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' })}, ${uhr} Uhr`
}

/**
 * Der Wert eines Sensors für die Anzeige: Zahl mit Einheit (die Rundung des Exports bleibt), «an»/«aus» für die
 * Schalt-Sensoren, ein Zeitstempel als Uhrzeit; ein Text bleibt, wie er ist.
 */
export function sensorWert(w: SteuerWert, standIso: string): string {
  const s = w.sensor
  const v = s.value as unknown
  if (typeof v === 'boolean') return v ? 'an' : 'aus'
  if (typeof v === 'number') {
    const zahl = v.toLocaleString('de-DE', { maximumFractionDigits: 2 })
    return s.unit ? `${zahl} ${s.unit}` : zahl
  }
  if (typeof v === 'string') return s.device_class === 'timestamp' || uhrAusIso(v) ? zeitpunkt(v, standIso) : v
  return '—'
}

const attr = (w: SteuerWert, k: string): unknown => w.sensor.attribute?.[k]
const text = (v: unknown): string | null => (typeof v === 'string' && v ? v : null)

/**
 * Die Stunde, auf die sich ein gemessener Wert bezieht — aus seinen Attributen, wie die Route sie trägt (nach
 * Mitternacht: «bis 00:00 Uhr» bzw. die letzte Stunde des Vortags). Ohne solches Attribut kein Zusatz.
 */
export function wertBezug(w: SteuerWert): string | null {
  const stand = text(attr(w, 'stand'))
  if (stand) return `bis ${stand} Uhr`
  const von = text(attr(w, 'stunde_von'))
  const bis = text(attr(w, 'stunde_bis'))
  if (von && bis) return `Stunde ${von}–${bis} Uhr`
  const seit = text(attr(w, 'seit'))
  if (seit) return `seit ${seit} Uhr`
  const bisStunde = text(attr(w, 'bis_stunde'))
  if (bisStunde) return `gemessen bis ${bisStunde} Uhr`
  return null
}

/** Die Zeitspanne eines Fensters aus den Attributen `ab`/`bis`, beim Heizfenster die günstigen Stunden. */
export function fensterZeit(f: SteuerFenster, standIso: string): string {
  const a = f.wert.sensor.attribute ?? {}
  const stunden = a.guenstige_heizstunden
  if (Array.isArray(stunden) && stunden.length) return `günstige Stunden: ${stunden.join(', ')} Uhr`
  const ab = text(a.ab)
  const bis = text(a.bis)
  if (ab && bis) {
    // Endet das Fenster am selben Tag, steht der Tag nur einmal: «So., 06.12., 09:00–11:00 Uhr».
    const von = zeitpunkt(ab, standIso).replace(/ Uhr$/, '')
    const bisUhr = uhrAusIso(bis)
    return bis.slice(0, 10) === ab.slice(0, 10) && bisUhr ? `${von}–${bisUhr} Uhr` : `${von}–${zeitpunkt(bis, standIso)}`
  }
  return sensorWert(f.wert, standIso)
}

/** «12 ct» — ein Cent-Betrag, wie das Attribut des Sensors ihn trägt. */
export function cent(v: number): string {
  return `${fmtZahl(v, 0)} ct`
}

/**
 * Die Beträge eines Fensters, nur wo ein Sensor sie trägt: Kosten (`kosten_cent`) und Ersparnis (`ersparnis_cent_vs_jetzt`
 * bzw. `…_vs_profil`). Ein Fenster ohne Ersparnis-Attribut (Kühlfenster) bekommt keinen Betrag — auch keine 0.
 */
export function fensterBetraege(f: SteuerFenster): string[] {
  if (!f.ersparnis_attribut) return []
  const out: string[] = []
  if (f.kosten_cent != null) out.push(`Kosten ${cent(f.kosten_cent)}`)
  if (f.ersparnis_cent != null) {
    out.push(f.ersparnis_attribut === 'ersparnis_cent_vs_profil'
      ? `Ersparnis ${cent(f.ersparnis_cent)} gegenüber dem Heizprofil`
      : `Ersparnis ${cent(f.ersparnis_cent)} gegenüber jetzt`)
  }
  return out
}

// ─── An Home Assistant ───────────────────────────────────────────────────────────

/** O-4 Punkt 11 (Entwurf wörtlich); steht seit 12.12.2026 im Tooltip am «i» des Werts, nicht mehr als Zeile darunter. */
export const GEHT_NICHT_AN_HA_ERKLAERUNG =
  'Geht nicht an Home Assistant — du kannst den Sensor unter Einstellungen → Integration → MQTT-Export anwählen.'

export const GEHT_AN_HA_ERKLAERUNG =
  'Geht an Home Assistant — eedc sendet den Sensor über den MQTT-Export (Einstellungen → Integration → MQTT-Export).'

export const EXPORT_AUS_SATZ =
  'Der MQTT-Export ist aus — kein Wert dieses Blocks geht an Home Assistant. Einschalten kannst du ihn unter Einstellungen'
  + ' → Integration → MQTT-Export. Die Werte rechnet eedc trotzdem.'

export const KEIN_SENSOR = 'Kein Sensor — nur auf dieser Seite.'

/** Der eine Sprung zu den Einstellungen, am Fuß des Blocks (statt an jedem Wert); Ziel `MQTT_EXPORT_HREF`. */
export const EXPORT_FUSS_VOR = 'Welche Werte als Sensor an Home Assistant gehen, stellst du unter '
export const EXPORT_FUSS_ZIEL = 'Einstellungen → Integration → MQTT-Export'
export const EXPORT_FUSS_NACH = ' ein.'

// ─── Karten und Sätze (K3-11) ────────────────────────────────────────────────────

export const KARTE_SPEICHER = 'Speicher lädt aus Überschuss'
export const KARTE_FENSTER = 'Gerät ins günstigste Fenster'

/** K3-11 Punkt 11 (Entwurf), mit der Schwelle aus der Antwort. */
export function nichtsZuVerschiebenSatz(schwelleKwh: number): string {
  return `Heute gibt es nichts zu verschieben: es wird kaum Überschuss erwartet (unter ${fmtZahl(schwelleKwh, 1)} kWh),`
    + ' und kein Zeitfenster bringt eine Ersparnis.'
}

/** K3-11 Punkt 2: ohne erwarteten Überschuss keine Aussage — nicht «nichts zu verschieben». Die Überschuss-Prognose fehlt
 *  ohne Verbrauchsprofil und ohne eine Monatszeile der Anlage (der Sensor-Rechner steigt dann früh aus,
 *  `ha_export/anlage_sensoren.py`). */
export const OHNE_GRUNDLAGE_SATZ =
  'Für heute fehlt die Grundlage: ohne Verbrauchsprofil oder ohne erfasste Monatsdaten gibt es keine Überschuss-Prognose,'
  + ' und eedc sagt nicht, ob sich etwas verschieben lässt.'

/** K3-6 Punkt 11 (Entwurf wörtlich). */
export const VOR_DEM_AUTO_ERKLAERUNG = 'Überschuss vor dem Auto: der erwartete Überschuss, wenn das Auto heute nicht lädt.'
export const VOR_DEM_AUTO_NAME = 'Überschuss vor dem Auto'

// ─── Grenz-Sätze an der Stelle (O-4 Punkt 5 und 11) ──────────────────────────────

export const ZWEI_ANNAHMEN_SATZ =
  'Die Speicher-Vorschau und der Überschuss rechnen mit zwei verschiedenen Verbrauchsannahmen; die Zahlen passen deshalb'
  + ' nicht auf die Kilowattstunde zusammen.'

export const NUR_SONNE_SATZ =
  'Die Überschuss-Prognose und die Fenster kennen nur die Sonne; ein BHKW oder ein anderer sonstiger Erzeuger ist darin'
  + ' nicht enthalten.'

export const GEMEINSAMES_HEIZFENSTER_SATZ =
  'Bei mehreren Wärmepumpen rechnet eedc ein gemeinsames Heizfenster: jede Wärmepumpe der Anlage zeigt dieselben Stunden.'

/** «Modell A» bzw. «gemessen» am Wert (N-392); die Beschreibung des Modells kommt aus dem Feld `modelle` der Antwort. */
export function modellKurz(m: SteuerWert['modell']): string {
  return m ? `Modell ${m}` : 'gemessen'
}

/**
 * Der Inhalt des Tooltips am «i» eines Werts (Gernot 12.12.2026: die Statuszeile unter dem Wert ist Auskunft über eedc,
 * sie gehört hinter ein «i»): Herkunft («gemessen» bzw. das Modell mit seiner Beschreibung aus `modelle`), der Sensor
 * mit Name und Schlüssel bzw. «kein Sensor», und ob der Wert an Home Assistant geht. Ein Wert ohne Sensor
 * (`w` = null, «Überschuss vor dem Auto») trägt keinen Satz zu Home Assistant — er kann nicht dorthin gehen.
 */
export function herkunftZeilen(w: SteuerWert | null, modell: SteuerWert['modell'], modelle: Record<string, string>): string[] {
  const beschreibung = modell ? modelle[modell] : null
  const out = [`Herkunft: ${modellKurz(modell)}${beschreibung ? ` — ${beschreibung}` : ''}`]
  if (!w) return [...out, KEIN_SENSOR]
  out.push(`Sensor «${w.sensor.name}» (${w.sensor.key})`)
  out.push(w.an_home_assistant ? GEHT_AN_HA_ERKLAERUNG : GEHT_NICHT_AN_HA_ERKLAERUNG)
  return out
}

// ─── Überschuss-Prognose heute (Nacharbeit der Sitzung 5, eingewertet von der Master-Sitzung) ─────────────────────

/** Der Sensor «Überschuss-Prognose heute» (P2): Σ max(0; PV-Prognose − Verbrauchsprognose) über alle 24 Stunden des
 *  Tages — die PV-Reihe ist das Modell-Profil (`stundenprofil_heute`), nicht nach dem Gemessenen nachgeführt
 *  (`api/routes/ha_export/anlage_steuerung.py`, Abschnitt «P2»; `services/ha_export_prognose.py`). Deshalb steht er neben
 *  dem gemessenen Überschuss mit diesem Zusatz. */
export const UEBERSCHUSS_PROGNOSE_KEY = 'eedc_ueberschuss_prognose_heute_kwh'
export const UEBERSCHUSS_PROGNOSE_BEZUG = 'für den ganzen Tag, aus der Prognose'
export const UEBERSCHUSS_PROGNOSE_ERKLAERUNG =
  'Die Zahl ist die Prognose für den ganzen Tag. Was heute schon gemessen ist, ist nicht eingerechnet — an einem Tag,'
  + ' der sonniger läuft als vorhergesagt, kann der gemessene Überschuss schon darüber liegen.'
