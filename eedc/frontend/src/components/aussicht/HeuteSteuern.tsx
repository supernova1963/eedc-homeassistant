/**
 * HeuteSteuern — Block «Heute steuern» im Horizont «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-4;
 * seit 12.12.2026 in der Form «Tagesleiste», Vorschlag A, Gernot).
 *
 * Oben die Sätze, die das Backend entscheidet («Heute gibt es nichts zu verschieben» bzw. die fehlende Grundlage, Feld
 * `nichts_zu_verschieben`, K3-11; der Satz bei ausgeschaltetem MQTT-Export), dann vier Kacheln in Form und Bauteil der
 * Kacheln des Kopfs «Heute» (`KpiStrip`): «Überschuss bis jetzt» · «Überschuss erwartet heute» · «Letzte Stunde» (die
 * letzte volle Stunde, kein Live-Wert) · «Günstigste 2 Stunden». Darunter die Tagesleiste (`Tagesleiste`, Zeilen aus
 * `heuteSteuernLeiste`): erwarteter Überschuss je Stunde, Kosten je kWh und Stunde mit dem günstigsten Fenster,
 * «Speicher voll/leer um», die Fenster je Gerät, die Linie «Stand». Die Karten «Speicher lädt aus Überschuss» und «Gerät
 * ins günstigste Fenster» und die Liste «Fenster je Gerät» sind entfallen; ihre Werte stehen in Kachel oder Leiste.
 *
 * **Jede Zahl ist ein Feld der Route** `GET /aussichten/heute/{id}/steuern`; kein Betrag, den nicht ein Sensor trägt
 * (das Kühlfenster trägt keinen). Je Kachel und je Zeile **ein** «i» mit Herkunft (gemessen / Modell samt Beschreibung),
 * Sensor, «geht (nicht) an Home Assistant», Formel und Berechnung (Gernot 12.12.2026: «zwei i je Zeile» — das zweite «i»
 * an der Zahl, der Formel-Tooltip der Kachel, ist entfallen; sein Inhalt steht im einen «i»). Der Sprung zu
 * *Einstellungen → Integration → MQTT-Export* steht einmal am Fuß. Die Gruppe `abweichung` der Antwort zeigt der Block
 * nicht (O-4 nennt sie nicht; der Kopf «Heute» trägt denselben Vergleich als Lage-Satz).
 * Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in eine `<Parkbar>`.
 */
import { Activity, Clock, Target, Zap, Info } from 'lucide-react'
import { KpiStrip, type KpiStripItem } from '../blocks'
import { LEER_TOKEN } from '../../lib'
import type { SteuernAntwort, SteuerWert } from '../../api/aussichten'
import { HerkunftTipp, Tagesleiste } from './Tagesleiste'
import { gemeintesFenster, herkunftAbschnitt, leistenZeilen } from './heuteSteuernLeiste'
import {
  ERWARTET_RUNDUNG_SATZ, EXPORT_AUS_SATZ, EXPORT_FUSS_NACH, EXPORT_FUSS_VOR, EXPORT_FUSS_ZIEL, GEMEINSAMES_HEIZFENSTER_SATZ,
  KACHEL_BIS_JETZT, KACHEL_ERWARTET, KACHEL_LETZTE_STUNDE, KEIN_UEBERSCHUSS, MQTT_EXPORT_HREF, NUR_SONNE_SATZ,
  OHNE_GRUNDLAGE_SATZ, UEBERSCHUSS_PROGNOSE_BEZUG, UEBERSCHUSS_PROGNOSE_ERKLAERUNG, UEBERSCHUSS_PROGNOSE_KEY,
  VOR_DEM_AUTO_ERKLAERUNG, VOR_DEM_AUTO_KURZ, VOR_DEM_AUTO_NAME, ZWEI_ANNAHMEN_SATZ, fensterVorteil, herkunftZeilen, kachelGuenstigsteTitel,
  letzteStundeZeile, nichtsZuVerschiebenSatz, stundeKurz, uhrAusIso, wertBezug, zahl, zeitpunkt, zeitraumKurz, zeitraumText,
} from './heuteSteuernTexte'

function Entscheidung({ antwort }: { antwort: SteuernAntwort }) {
  if (antwort.nichts_zu_verschieben === null) {
    return <p className="text-sm text-gray-600 dark:text-gray-300" data-testid="steuern-ohne-grundlage">{OHNE_GRUNDLAGE_SATZ}</p>
  }
  if (antwort.nichts_zu_verschieben) {
    return (
      <p className="text-sm font-medium text-gray-700 dark:text-gray-200" data-testid="steuern-nichts-zu-verschieben">
        {nichtsZuVerschiebenSatz(antwort.nichts_zu_verschieben_schwelle_kwh)}
      </p>
    )
  }
  return null
}

const zahlWert = (w: SteuerWert): string => (typeof w.sensor.value === 'number' ? zahl(w.sensor.value) : LEER_TOKEN)
const finde = (a: SteuernAntwort, key: string) => a.ueberschuss.find((w) => w.sensor.key === key)
const tipp = (name: string, abschnitte: ReturnType<typeof herkunftAbschnitt>[], vorab?: string[]) =>
  <HerkunftTipp name={name} abschnitte={abschnitte} vorab={vorab} />

function kachelBisJetzt(a: SteuernAntwort): KpiStripItem | null {
  const w = finde(a, 'eedc_ueberschuss_heute_kwh')
  if (!w) return null
  return {
    title: KACHEL_BIS_JETZT, value: zahlWert(w), unit: w.sensor.unit, color: 'green', icon: Activity,
    subtitle: wertBezug(w) ?? undefined,
    titelZusatz: tipp(KACHEL_BIS_JETZT, [herkunftAbschnitt(w, a)]),
  }
}

function kachelErwartet(a: SteuernAntwort): KpiStripItem | null {
  const w = finde(a, UEBERSCHUSS_PROGNOSE_KEY)
  const auto = a.ueberschuss_vor_dem_auto_kwh
  if (!w && auto == null) return null
  const bloecke = w && Array.isArray(w.sensor.attribute?.fenster)
    ? (w.sensor.attribute.fenster as { ab?: unknown; bis?: unknown }[])
      .filter((b) => typeof b.ab === 'string' && typeof b.bis === 'string')
      .map((b) => zeitraumText(b.ab as string, b.bis as string, a.stand))
    : []
  const zeile = [w ? UEBERSCHUSS_PROGNOSE_BEZUG : null, ...bloecke, auto != null ? `${VOR_DEM_AUTO_KURZ} ${zahl(auto, 1)} kWh` : null]
  const autoAbschnitt = auto != null
    ? [{ titel: `${VOR_DEM_AUTO_NAME}: ${zahl(auto, 1)} kWh`, zeilen: [VOR_DEM_AUTO_ERKLAERUNG, ...herkunftZeilen(null, 'A', a.modelle)] }] : []
  return {
    title: KACHEL_ERWARTET, value: w ? zahlWert(w) : LEER_TOKEN, unit: 'kWh', color: 'yellow', icon: Target,
    subtitle: zeile.filter(Boolean).join(' · '), subtitleUmbruch: true,
    titelZusatz: tipp(KACHEL_ERWARTET, [...(w ? [herkunftAbschnitt(w, a)] : []), ...autoAbschnitt],
      w ? [UEBERSCHUSS_PROGNOSE_ERKLAERUNG, ERWARTET_RUNDUNG_SATZ] : undefined),
  }
}

function kachelLetzteStunde(a: SteuernAntwort): KpiStripItem | null {
  const jetzt = finde(a, 'eedc_ueberschuss_jetzt_kw')
  const verfuegbar = finde(a, 'eedc_ueberschuss_verfuegbar')
  if (!jetzt && !verfuegbar) return null
  const an = typeof verfuegbar?.sensor.value === 'boolean' ? verfuegbar.sensor.value : null
  const kw = typeof jetzt?.sensor.value === 'number' ? jetzt.sensor.value : null
  const attr = (k: string) => (typeof jetzt?.sensor.attribute?.[k] === 'string' ? jetzt.sensor.attribute[k] as string : null)
  const kein = an === false
  return {
    title: KACHEL_LETZTE_STUNDE,
    // «kein Überschuss»: «kein» als Wert, «Überschuss» als Einheit — die Zahl einer Kachel kürzt nie, die Einheit schon;
    // so sprengt der Text die Kachel auch bei der kleinsten Breite des Rasters (248 px) nicht.
    value: kein ? KEIN_UEBERSCHUSS.split(' ')[0] : kw != null ? zahl(kw) : an ? 'an' : LEER_TOKEN,
    unit: kein ? KEIN_UEBERSCHUSS.split(' ')[1] : kw != null ? 'kW' : undefined, color: 'gray', icon: Zap,
    subtitle: letzteStundeZeile(attr('stunde_von'), attr('stunde_bis'), kw, an), subtitleUmbruch: true,
    titelZusatz: tipp(KACHEL_LETZTE_STUNDE, [jetzt, verfuegbar].filter((w): w is SteuerWert => !!w).map((w) => herkunftAbschnitt(w, a))),
  }
}

function kachelGuenstigste(a: SteuernAntwort): KpiStripItem | null {
  const w = finde(a, 'eedc_bestes_fenster_ab')
  const f = w ? gemeintesFenster(w) : null
  if (!w || !f || typeof f.ab !== 'string' || typeof f.bis !== 'string') return null
  const stunden = typeof f.stunden === 'number' ? f.stunden : 2
  const kurz = zeitraumKurz(f.ab, f.bis, a.stand)
  const tag = kurz ? null : zeitpunkt(f.ab, a.stand).replace(/, \d\d:\d\d Uhr$/, '')
  const dauern = ['dauer_1h', 'dauer_2h', 'dauer_3h', 'dauer_4h']
    .map((k) => w.sensor.attribute?.[k] as Record<string, unknown> | undefined)
    .filter((d): d is Record<string, unknown> => !!d && d !== f && typeof d.ab === 'string' && typeof d.bis === 'string')
    .map((d) => `${kachelGuenstigsteTitel(d.stunden as number)}: ${zeitraumText(d.ab as string, d.bis as string, a.stand)}`
      + (typeof d.kosten_cent_kwh === 'number' ? `, im Mittel ${zahl(d.kosten_cent_kwh)} ct/kWh` : ''))
  return {
    title: kachelGuenstigsteTitel(stunden),
    value: kurz ?? `${stundeKurz(uhrAusIso(f.ab) ?? '')}–${stundeKurz(uhrAusIso(f.bis) ?? '')}`,
    unit: tag ? `Uhr · ${tag}` : 'Uhr', color: 'green', icon: Clock,
    subtitle: fensterVorteil(f.delta_cent_kwh_vs_jetzt as number | undefined, f.kosten_cent_kwh as number | undefined),
    subtitleUmbruch: true,
    titelZusatz: tipp(kachelGuenstigsteTitel(stunden), [herkunftAbschnitt(w, a)], dauern.length ? dauern : undefined),
  }
}

function Grenze({ children }: { children: string }) {
  return (
    <p className="text-xs text-gray-500 dark:text-gray-400 flex gap-1">
      <Info className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
      <span>{children}</span>
    </p>
  )
}

export function HeuteSteuern({ antwort }: { antwort: SteuernAntwort }) {
  const hatSpeicher = antwort.speicher.length > 0
  const hatUeberschuss = antwort.ueberschuss.length > 0 || antwort.ueberschuss_vor_dem_auto_kwh != null
  const hatFenster = antwort.fenster.length > 0
  const heizfenster = antwort.fenster.some((g) => g.fenster.some((f) => f.wert.sensor.key === 'wp_heizfenster_stunden'))
  const uhr = uhrAusIso(antwort.stand)
  const kacheln = [kachelBisJetzt, kachelErwartet, kachelLetzteStunde, kachelGuenstigste]
    .map((k) => k(antwort)).filter((k): k is KpiStripItem => k != null)
  const zeilen = leistenZeilen(antwort)
  return (
    <div className="space-y-4" data-testid="heute-steuern">
      <Entscheidung antwort={antwort} />
      {!antwort.export_aktiviert && (
        <p className="text-xs text-amber-700 dark:text-amber-400" data-testid="steuern-export-aus">
          {EXPORT_AUS_SATZ} <a href={MQTT_EXPORT_HREF} className="underline">Zum MQTT-Export</a>
        </p>
      )}
      {kacheln.length > 0 && <div data-testid="steuern-kacheln"><KpiStrip kpis={kacheln} /></div>}
      {zeilen.length > 0 && <Tagesleiste zeilen={zeilen} standIso={antwort.stand} />}
      <div className="space-y-1" data-testid="steuern-grenzen">
        {hatSpeicher && hatUeberschuss && <Grenze>{ZWEI_ANNAHMEN_SATZ}</Grenze>}
        {(hatUeberschuss || hatFenster) && <Grenze>{NUR_SONNE_SATZ}</Grenze>}
        {heizfenster && <Grenze>{GEMEINSAMES_HEIZFENSTER_SATZ}</Grenze>}
      </div>
      {/* Fuß: der Stand und — nur bei eingeschaltetem Export, sonst steht oben schon der Satz dazu — der eine Sprung zu
          den Einstellungen. */}
      {(uhr || antwort.export_aktiviert) && (
        <p className="text-[11px] text-gray-500 dark:text-gray-400" data-testid="steuern-fuss">
          {uhr && `Stand ${uhr} Uhr`}
          {uhr && antwort.export_aktiviert && ' · '}
          {antwort.export_aktiviert && (
            <>
              {EXPORT_FUSS_VOR}
              <a href={MQTT_EXPORT_HREF} className="underline hover:text-gray-700 dark:hover:text-gray-200">{EXPORT_FUSS_ZIEL}</a>
              {EXPORT_FUSS_NACH}
            </>
          )}
        </p>
      )}
    </div>
  )
}
