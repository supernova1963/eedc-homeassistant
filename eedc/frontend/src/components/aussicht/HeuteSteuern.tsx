/**
 * HeuteSteuern — Block «Heute steuern» im Horizont «Heute» (Cockpit → Aussicht; «App: Prognose-Seiten», Stufe C4, O-4).
 *
 * Die Steuer-Werte, die eedc ohnehin rechnet — Speicher, Überschuss, Fenster je Gerät (O-4 Punkt 2) —, je Wert mit
 * dem Namen des Export-Sensors und der Angabe, ob er an Home Assistant geht (Sprung zu *Einstellungen → Integration →
 * MQTT-Export*). Darüber höchstens drei Karten aus genau diesen Werten («Speicher lädt aus Überschuss», «Gerät ins
 * günstigste Fenster») oder der Satz «Heute gibt es nichts zu verschieben» bzw. der Satz zur fehlenden Grundlage — die
 * Entscheidung trifft das Backend (Feld `nichts_zu_verschieben`, K3-11).
 *
 * **Jede Zahl ist ein Feld der Route** `GET /aussichten/heute/{id}/steuern`; kein Betrag, den nicht ein Sensor trägt
 * (das Kühlfenster trägt keinen). Die Karten folgen der Reihenfolge der Antwort — keine Rangfolge (O-4 Punkt 6).
 * Die Gruppe `abweichung` der Antwort zeigt der Block nicht: O-4 nennt sie nicht, und der Kopf «Heute» trägt denselben
 * Vergleich als Lage-Satz — der Sensor «Prognose-Abweichung heute» rechnet ohne Messzeile mit 0,0 kWh gemessen (−100 %)
 * und stünde dann neben «Bis jetzt —» (Bericht der Sitzung 3, Nebenfund).
 * Reine Darstellung, kein Daten-Laden; die Sicht rahmt ihn in eine `<Parkbar>`.
 */
import type { ReactNode } from 'react'
import { Info } from 'lucide-react'
import FormelTooltip, { SimpleTooltip } from '../ui/FormelTooltip'
import { fmtZahl } from '../../lib'
import type { SteuerFenster, SteuerGeraet, SteuernAntwort, SteuerWert } from '../../api/aussichten'
import {
  EXPORT_AUS_SATZ, GEHT_AN_HA, GEHT_AN_HA_ERKLAERUNG, GEHT_NICHT_AN_HA, GEHT_NICHT_AN_HA_ERKLAERUNG,
  GEMEINSAMES_HEIZFENSTER_SATZ, KARTE_FENSTER, KARTE_SPEICHER, KEIN_SENSOR, MQTT_EXPORT_HREF, NUR_SONNE_SATZ,
  OHNE_GRUNDLAGE_SATZ, VOR_DEM_AUTO_ERKLAERUNG, VOR_DEM_AUTO_NAME, ZWEI_ANNAHMEN_SATZ, fensterBetraege, fensterZeit,
  UEBERSCHUSS_PROGNOSE_BEZUG, UEBERSCHUSS_PROGNOSE_ERKLAERUNG, UEBERSCHUSS_PROGNOSE_KEY,
  modellKurz, nichtsZuVerschiebenSatz, sensorWert, uhrAusIso, wertBezug,
} from './heuteSteuernTexte'

const MAX_KARTEN = 3

interface Karte { titel: string; zeile: string; wert: string; zusatz: string[] }

/** «Speicher voll um» aus der Antwort: der Zeitstempel-Sensor, sonst der Text-Sensor; ohne beide keine Karte. */
function speicherKarte(a: SteuernAntwort): Karte | null {
  const w = a.speicher.find((x) => x.sensor.key === 'eedc_speicher_voll_um_ts')
    ?? a.speicher.find((x) => x.sensor.key === 'eedc_speicher_voll_um')
  if (!w) return null
  return { titel: KARTE_SPEICHER, zeile: w.sensor.name, wert: `voll um ${sensorWert(w, a.stand)}`, zusatz: [] }
}

function fensterKarte(g: SteuerGeraet, f: SteuerFenster, stand: string): Karte {
  return {
    titel: KARTE_FENSTER,
    zeile: `${g.bezeichnung ?? g.typ ?? 'Gerät'} · ${f.wert.sensor.name}`,
    wert: fensterZeit(f, stand),
    zusatz: fensterBetraege(f),
  }
}

/** Die Karten in der Reihenfolge der Antwort: zuerst der Speicher, dann die Fenster — höchstens drei. */
function karten(a: SteuernAntwort): Karte[] {
  const out: Karte[] = []
  const sp = speicherKarte(a)
  if (sp) out.push(sp)
  for (const g of a.fenster) for (const f of g.fenster) out.push(fensterKarte(g, f, a.stand))
  return out.slice(0, MAX_KARTEN)
}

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
  const liste = karten(antwort)
  if (liste.length === 0) return null
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(260px,1fr))] gap-3" data-testid="steuern-karten">
      {liste.map((k, i) => (
        <div key={i} className="rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/40 p-3">
          <p className="text-xs text-gray-500 dark:text-gray-400">{k.titel}</p>
          <p className="text-sm text-gray-700 dark:text-gray-200">{k.zeile}</p>
          <p className="text-base font-semibold text-gray-900 dark:text-white">{k.wert}</p>
          {k.zusatz.length > 0 && <p className="text-xs text-gray-600 dark:text-gray-300">{k.zusatz.join(' · ')}</p>}
        </div>
      ))}
    </div>
  )
}

/** «geht / geht nicht an Home Assistant» — ein Sprung zu Einstellungen → Integration → MQTT-Export. */
function AnHa({ an }: { an: boolean }) {
  return (
    <SimpleTooltip text={an ? GEHT_AN_HA_ERKLAERUNG : GEHT_NICHT_AN_HA_ERKLAERUNG}>
      <a
        href={MQTT_EXPORT_HREF}
        className={an ? 'text-green-700 dark:text-green-400 hover:underline' : 'text-amber-700 dark:text-amber-400 hover:underline'}
      >
        {an ? GEHT_AN_HA : GEHT_NICHT_AN_HA}
      </a>
    </SimpleTooltip>
  )
}

function Modell({ modell, modelle }: { modell: SteuerWert['modell']; modelle: Record<string, string> }) {
  const text = modell ? modelle[modell] : null
  return text ? <SimpleTooltip text={text}><span className="cursor-help">{modellKurz(modell)}</span></SimpleTooltip> : <span>{modellKurz(modell)}</span>
}

/**
 * Eine Zeile: Name (mit der Stunde, auf die sich der Wert bezieht), Wert, darunter Modell, Sensor und «an Home Assistant».
 * Ein Sensorwert trägt seinen Formel-Tooltip aus derselben Antwort (`formel` und `berechnung` des Sensors, A6); ein Wert
 * ohne Sensor seinen Erklärsatz.
 */
function WertZeile({ name, bezug, bezugTipp, wert, sensor, erklaerung, fuss, zusatz }: {
  name: string; bezug?: string | null; bezugTipp?: string; wert: string; sensor?: SteuerWert['sensor']; erklaerung?: string
  fuss: ReactNode; zusatz?: string[]
}) {
  const inhalt = sensor
    ? <FormelTooltip formel={sensor.formel} berechnung={sensor.berechnung ?? undefined}>{wert}</FormelTooltip>
    : erklaerung ? <SimpleTooltip text={erklaerung}><span className="cursor-help">{wert}</span></SimpleTooltip> : wert
  return (
    <div className="py-1.5 border-b border-gray-100 dark:border-gray-700 last:border-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="text-sm text-gray-700 dark:text-gray-200">
          {name}
          {bezug && (
            <span className="text-xs text-gray-500 dark:text-gray-400"> · {bezugTipp
              ? <SimpleTooltip text={bezugTipp}><span className="cursor-help" data-testid="steuern-bezug-tipp">{bezug}</span></SimpleTooltip>
              : bezug}
            </span>
          )}
        </span>
        <span className="text-sm font-semibold text-gray-900 dark:text-white">
          {inhalt}
        </span>
      </div>
      {zusatz && zusatz.length > 0 && <p className="text-xs text-gray-600 dark:text-gray-300">{zusatz.join(' · ')}</p>}
      <p className="text-xs text-gray-500 dark:text-gray-400">{fuss}</p>
    </div>
  )
}

function SensorFuss({ w, modelle }: { w: SteuerWert; modelle: Record<string, string> }) {
  return (
    <>
      <Modell modell={w.modell} modelle={modelle} /> · Sensor <span className="font-mono">{w.sensor.key}</span> · <AnHa an={w.an_home_assistant} />
    </>
  )
}

function Grenze({ children }: { children: string }) {
  return (
    <p className="text-xs text-gray-500 dark:text-gray-400 flex gap-1">
      <Info className="w-3.5 h-3.5 mt-0.5 flex-shrink-0" />
      <span>{children}</span>
    </p>
  )
}

function Gruppe({ titel, children }: { titel: string; children: ReactNode }) {
  return (
    <section className="space-y-1">
      <h4 className="text-sm font-semibold text-gray-800 dark:text-gray-100">{titel}</h4>
      {children}
    </section>
  )
}

function Werte({ werte, antwort }: { werte: SteuerWert[]; antwort: SteuernAntwort }) {
  return (
    <div>
      {werte.map((w) => (
        <WertZeile
          key={w.sensor.key} name={w.sensor.name} wert={sensorWert(w, antwort.stand)}
          // Die Überschuss-Prognose gilt für den ganzen Tag und rechnet das Gemessene nicht ein — die Zeile sagt es.
          {...(w.sensor.key === UEBERSCHUSS_PROGNOSE_KEY
            ? { bezug: UEBERSCHUSS_PROGNOSE_BEZUG, bezugTipp: UEBERSCHUSS_PROGNOSE_ERKLAERUNG }
            : { bezug: wertBezug(w) })}
          sensor={w.sensor} fuss={<SensorFuss w={w} modelle={antwort.modelle} />}
        />
      ))}
    </div>
  )
}

function FensterListe({ antwort }: { antwort: SteuernAntwort }) {
  return (
    <div className="space-y-2">
      {antwort.fenster.map((g) => (
        <div key={g.investition_id}>
          <p className="text-sm font-medium text-gray-700 dark:text-gray-200">{g.bezeichnung ?? g.typ ?? 'Gerät'}</p>
          {g.fenster.map((f) => (
            <WertZeile
              key={f.wert.sensor.key} name={f.wert.sensor.name} wert={fensterZeit(f, antwort.stand)}
              sensor={f.wert.sensor} zusatz={fensterBetraege(f)}
              fuss={<SensorFuss w={f.wert} modelle={antwort.modelle} />}
            />
          ))}
        </div>
      ))}
    </div>
  )
}

export function HeuteSteuern({ antwort }: { antwort: SteuernAntwort }) {
  const hatSpeicher = antwort.speicher.length > 0
  const hatUeberschuss = antwort.ueberschuss.length > 0 || antwort.ueberschuss_vor_dem_auto_kwh != null
  const hatFenster = antwort.fenster.length > 0
  const heizfenster = antwort.fenster.some((g) => g.fenster.some((f) => f.wert.sensor.key === 'wp_heizfenster_stunden'))
  const uhr = uhrAusIso(antwort.stand)
  return (
    <div className="space-y-4" data-testid="heute-steuern">
      <Entscheidung antwort={antwort} />
      {!antwort.export_aktiviert && (
        <p className="text-xs text-amber-700 dark:text-amber-400" data-testid="steuern-export-aus">
          {EXPORT_AUS_SATZ} <a href={MQTT_EXPORT_HREF} className="underline">Zum MQTT-Export</a>
        </p>
      )}
      {hatSpeicher && (
        <Gruppe titel="Speicher">
          <Werte werte={antwort.speicher} antwort={antwort} />
        </Gruppe>
      )}
      {hatUeberschuss && (
        <Gruppe titel="Überschuss">
          <Werte werte={antwort.ueberschuss} antwort={antwort} />
          {antwort.ueberschuss_vor_dem_auto_kwh != null && (
            <WertZeile
              name={VOR_DEM_AUTO_NAME} wert={`${fmtZahl(antwort.ueberschuss_vor_dem_auto_kwh, 1)} kWh`}
              erklaerung={VOR_DEM_AUTO_ERKLAERUNG}
              fuss={<><Modell modell="A" modelle={antwort.modelle} /> · {KEIN_SENSOR}</>}
            />
          )}
        </Gruppe>
      )}
      {hatFenster && (
        <Gruppe titel="Fenster je Gerät">
          <FensterListe antwort={antwort} />
        </Gruppe>
      )}
      <div className="space-y-1" data-testid="steuern-grenzen">
        {hatSpeicher && hatUeberschuss && <Grenze>{ZWEI_ANNAHMEN_SATZ}</Grenze>}
        {(hatUeberschuss || hatFenster) && <Grenze>{NUR_SONNE_SATZ}</Grenze>}
        {heizfenster && <Grenze>{GEMEINSAMES_HEIZFENSTER_SATZ}</Grenze>}
      </div>
      <p className="text-[11px] text-gray-500 dark:text-gray-400">
        {uhr ? `Stand ${uhr} Uhr · ` : ''}
        {Object.entries(antwort.modelle).map(([k, v]) => `Modell ${k}: ${v}`).join(' · ')}
      </p>
    </div>
  )
}
