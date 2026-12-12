/**
 * Sonnenbahn und Korrekturprofil — Ansicht «Diagramm» des Blocks in *Auswertungen → Prognose* (Abschnitt Prognosegüte;
 * «App: Prognose-Seiten», fünfte Stufe «Abnahme», Go Gernot 12.12.2026, Konzept `plans/konzept-sonnenbahn-2026-12-12.md`,
 * Entscheide E1–E5). Die Tabelle (das Raster) bleibt in `KorrekturprofilHeatmapCard`.
 *
 * Waagrecht die Himmelsrichtung (Mitte Süd, auf der Südhalbkugel Nord), senkrecht die Höhe über dem Horizont. Bahn heute
 * mit den vollen Stunden, Vergleichsbahnen 21. Juni · 20. März · 21. Dezember (E3), das gespeicherte Horizontprofil (E4),
 * die Felder des Korrekturprofils der gewählten Wetterklasse (wirkend voll, gesammelt-noch-nicht-wirkend schraffiert),
 * über jeder Stunde von heute der Faktor, mit dem eedc sie rechnet (E2, aus dem Prognose-Kanon), «Sonne jetzt» und die
 * PV-Flächen als Dreiecke unter der Achse (E5).
 *
 * **Der Baustein rechnet nichts** — alle Orte und Werte kommen aus `GET /api/korrekturprofil/{id}/sonnenbahn`
 * (Azimute schon um die Achsen-Mitte gewickelt); hier wird nur skaliert (Recharts-Achsen) und gezeichnet. Linien und
 * Fläche sind Recharts-Serien, Felder, Pillen, Punkte, Sonne und PV-Dreiecke eigene Formen über `Customized` mit den
 * Skalen der Achsen. Tooltips über `<title>` (Maus) und `data-title` (Touch-Hook der App). Legende mit Ausblenden (B7).
 */
import { useId, type ReactNode } from 'react'
import { ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Customized } from 'recharts'
import { ChartLegende, type LegendEintrag } from '../../components/ui'
import {
  ACHSEN_MARGIN_TOP, ACHSEN_TICK, SONNENBAHN_FARBEN, achsenEinheit, achsenTick, fmtZahl, korrekturFaktorFarbe, yAchse,
} from '../../lib'
import { useChartTheme, useTheme } from '../../context/ThemeContext'
import { useLegendenToggle, useSchmaleAchse } from '../../hooks'
import type { SonnenbahnAntwort, SonnenbahnFeld, SonnenbahnHeuteStunde } from '../../api/korrekturprofil'
import {
  BAHN_NAME, FARBE_SCHRAFFUR, FARBE_UEBER, FARBE_UM, FARBE_UNTER, feldTitel, legendenName, horizontTitel, pvTitel,
  pvZeile, sonneTitel, stundeTitel, type SonnenbahnReiter,
} from './sonnenbahnTexte'

type Farben = typeof SONNENBAHN_FARBEN.light
type Skala = (v: number) => number
interface Flaeche { x: Skala; y: Skala; top: number; left: number; width: number; height: number }

/** Skalen und Zeichenfläche aus den Props, die Recharts an `Customized` reicht. */
function flaecheAus(p: unknown): Flaeche | null {
  const q = p as {
    xAxisMap?: Record<string, { scale?: Skala }>; yAxisMap?: Record<string, { scale?: Skala }>
    offset?: { top: number; left: number; width: number; height: number }
  }
  const x = Object.values(q.xAxisMap ?? {})[0]?.scale
  const y = Object.values(q.yAxisMap ?? {})[0]?.scale
  return x && y && q.offset ? { x, y, ...q.offset } : null
}

function Titel({ text, children }: { text: string; children: ReactNode }) {
  return <g data-title={text}><title>{text}</title>{children}</g>
}

function Felder({ flaeche, felder, dunkel, grenzen, muster, clip }: {
  flaeche: Flaeche | null; felder: SonnenbahnFeld[]; dunkel: boolean
  grenzen: SonnenbahnAntwort['grenzen']; muster: string; clip: string
}) {
  if (!flaeche) return null
  const { x, y } = flaeche
  return (
    <g clipPath={`url(#${clip})`} data-testid="sonnenbahn-felder">
      {felder.map((f) => {
        const farbe = korrekturFaktorFarbe(f.faktor, dunkel, grenzen.faktor_min, grenzen.faktor_max)
        const rahmen = { x: x(f.az) + 0.5, y: y(f.hoehe_bis) + 0.5, width: Math.max(1, x(f.az_bis) - x(f.az) - 1), height: Math.max(1, y(f.hoehe) - y(f.hoehe_bis) - 1) }
        return (
          <Titel key={`${f.az_bin}_${f.hoehe}`} text={feldTitel(f, grenzen)}>
            {f.wirkt
              ? <rect {...rahmen} fill={farbe} fillOpacity={0.8} data-wirkt="ja" />
              : (
                <g data-wirkt="nein">
                  <rect {...rahmen} fill={farbe} fillOpacity={0.3} stroke={farbe} strokeDasharray="3 2" />
                  <rect {...rahmen} fill={`url(#${muster})`} />
                </g>
              )}
          </Titel>
        )
      })}
    </g>
  )
}

function Vorne({ flaeche, a, farben, dunkel, kompakt, zeigen }: {
  flaeche: Flaeche | null; a: SonnenbahnAntwort; farben: Farben; dunkel: boolean; kompakt: boolean
  zeigen: { heute: boolean; faktoren: boolean; sonne: boolean; pv: boolean; vergleich: boolean }
}) {
  if (!flaeche || !a.achse) return null
  const { x, y } = flaeche
  const heute = a.bahnen.find((b) => b.art === 'heute')
  const boden = flaeche.top + flaeche.height
  const hoehe = a.achse.hoehe_bis
  let letzt = -99
  return (
    <g>
      {zeigen.vergleich && a.bahnen.filter((b) => b.art === 'sommer' || b.art === 'tagundnacht').map((b) => {
        const oben = b.punkte.reduce<[number, number | null] | null>((m, p) => (p[1] != null && (m == null || (m[1] ?? 0) < p[1]) ? p : m), null)
        if (!oben || oben[1] == null || oben[1] + 4 >= hoehe) return null
        return <text key={b.art} x={x(oben[0])} y={y(oben[1]) - 7} textAnchor="middle" fontSize={kompakt ? 10 : 11} fill={farben.vergleich}>{BAHN_NAME[b.art]}</text>
      })}
      {zeigen.faktoren && a.heute_stunden.filter((s) => s.stufe !== 'ohne').map((s: SonnenbahnHeuteStunde) => {
        const cx = x(s.az)
        const cy = y(s.hoehe)
        const farbe = korrekturFaktorFarbe(s.faktor, dunkel, a.grenzen.faktor_min, a.grenzen.faktor_max)
        return (
          <Titel key={`p${s.stunde}`} text={stundeTitel(s, a.korrektur_ausgesetzt)}>
            {kompakt
              ? <circle cx={cx} cy={cy - 11} r={5} fill={farbe} stroke={farben.pilleRand} strokeWidth={1.5} data-pille={s.stunde} />
              : (
                <g data-pille={s.stunde}>
                  <rect x={cx - 23} y={cy - 31} width={46} height={18} rx={9} fill={farbe} stroke={farben.pilleRand} strokeWidth={1.5} />
                  <text x={cx} y={cy - 18} textAnchor="middle" fontSize={11} fontWeight={600} fill={farben.pilleText}>×{fmtZahl(s.faktor, 2)}</text>
                </g>
              )}
          </Titel>
        )
      })}
      {zeigen.heute && heute?.stunden.map((h) => {
        const cx = x(h.az)
        const cy = y(h.hoehe)
        const beschriften = cx - letzt >= 24
        if (beschriften) letzt = cx
        return (
          <Titel key={`h${h.stunde}`} text={`${h.stunde}:00 Uhr · Richtung ${fmtZahl(h.az % 360, 0)}° · Höhe ${fmtZahl(h.hoehe, 1)}°`}>
            <circle cx={cx} cy={cy} r={4} fill={farben.punkt} stroke={farben.heute} strokeWidth={2} />
            {beschriften && (
              <text x={cx} y={h.hoehe < 3 ? cy - 9 : cy + 17} textAnchor="middle" fontSize={kompakt ? 10 : 11} fill={farben.heute}>{h.stunde}</text>
            )}
          </Titel>
        )
      })}
      {zeigen.sonne && a.sonne_jetzt?.ueber_horizont && (() => {
        const s = a.sonne_jetzt
        const sx = x(s.az)
        const sy = y(s.hoehe)
        // Beschriftung unter der Sonne, unter der Stundenzahl — über der Bahn stehen die Faktor-Pillen; tief am Horizont
        // darüber (unten stünde sie in der Achse). Am Telefon (kompakt) stehen die Stundenzahlen zu dicht: dort trägt der
        // Legenden-Eintrag «Sonne jetzt» die Uhrzeit, im Diagramm steht nur der Punkt (Nachbesserung 12.12.2026).
        return (
          <Titel text={sonneTitel(s)}>
            <circle cx={sx} cy={sy} r={8} fill={farben.sonne} stroke={farben.punkt} strokeWidth={2} data-testid="sonnenbahn-sonne" />
            {!kompakt && (
              <text x={sx} y={s.hoehe < 6 ? sy - 14 : sy + 31} textAnchor="middle" fontSize={11} fontWeight={600} fill={farben.sonne}
                data-testid="sonnenbahn-sonne-zeit">jetzt {s.zeit}</text>
            )}
          </Titel>
        )
      })()}
      {zeigen.pv && a.pv.map((p) => {
        const px = x(p.az)
        const py = boden + 30
        const anker = px < flaeche.left + 50 ? 'start' : px > flaeche.left + flaeche.width - 50 ? 'end' : 'middle'
        return (
          <Titel key={`pv${p.az}`} text={pvTitel(p)}>
            <path d={`M${px},${py - 6} l6,10 l-12,0 Z`} fill={farben.pv} data-testid="sonnenbahn-pv" />
            {p.flaechen.map((f, i) => (
              <text key={i} x={px} y={py + 17 + i * 13} textAnchor={anker} fontSize={kompakt ? 9.5 : 10.5} fill={farben.pv}>{pvZeile(f, kompakt)}</text>
            ))}
          </Titel>
        )
      })}
    </g>
  )
}

/** Farbschlüssel der Faktoren und der Schraffur (kein Ausblenden — das tun die Einträge «Felder» und «Faktor je Stunde»). */
function FarbSchluessel({ farben, dunkel, grenzen, mitFeldern }: {
  farben: Farben; dunkel: boolean; grenzen: SonnenbahnAntwort['grenzen']; mitFeldern: boolean
}) {
  const kasten = (farbe: string) => <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ backgroundColor: farbe }} />
  const farbeVon = (f: number) => korrekturFaktorFarbe(f, dunkel, grenzen.faktor_min, grenzen.faktor_max)
  return (
    <ul className="flex flex-wrap justify-center items-center gap-x-4 gap-y-1 m-0 p-0 list-none text-xs text-gray-600 dark:text-gray-300">
      <li className="inline-flex items-center gap-1.5">{kasten(farbeVon(grenzen.faktor_min ?? 0.5))}{FARBE_UNTER}</li>
      <li className="inline-flex items-center gap-1.5">{kasten(farbeVon(1))}{FARBE_UM}</li>
      <li className="inline-flex items-center gap-1.5">{kasten(farbeVon(grenzen.faktor_max ?? 1.3))}{FARBE_UEBER}</li>
      {mitFeldern && (
        <li className="inline-flex items-center gap-1.5">
          <span
            className="w-2.5 h-2.5 rounded-sm shrink-0 border border-dashed"
            style={{ borderColor: farben.vergleich, backgroundImage: `repeating-linear-gradient(45deg, ${farben.vergleich} 0 1px, transparent 1px 4px)` }}
          />
          {FARBE_SCHRAFFUR}
        </li>
      )}
    </ul>
  )
}

export function KorrekturprofilSonnenbahn({ antwort, reiter }: { antwort: SonnenbahnAntwort; reiter: SonnenbahnReiter }) {
  const { isDark } = useTheme()
  const achsen = useChartTheme()
  const kompakt = useSchmaleAchse()
  const legende = useLegendenToggle(antwort.anlage_id)
  const id = useId().replace(/:/g, '')
  const farben = isDark ? SONNENBAHN_FARBEN.dark : SONNENBAHN_FARBEN.light
  const achse = antwort.achse
  if (!achse) return null

  const felder = reiter === 'saison' ? [] : (antwort.felder[reiter] ?? [])
  const mitFaktoren = antwort.heute_stunden.some((s) => s.stufe !== 'ohne')
  const mitSonne = !!antwort.sonne_jetzt?.ueber_horizont
  const sichtbar = (k: string) => !legende.istVersteckt(k)
  const zeilenPv = antwort.pv.reduce((m, p) => Math.max(m, p.flaechen.length), 0)
  const unten = antwort.pv.length ? 30 + 13 * zeilenPv : 6
  const daten = (punkte: [number, number | null][]) => punkte.map(([az, h]) => ({ az, h }))
  const hoehenTicks = Array.from({ length: achse.hoehe_bis / 10 + 1 }, (_, i) => i * 10)
  const tickName = new Map(achse.ticks.map((t) => [t.az, kompakt ? t.kurz : t.name]))

  const eintraege: LegendEintrag[] = [
    { value: 'heute', dataKey: 'heute', color: farben.heute },
    { value: 'vergleich', dataKey: 'vergleich', color: farben.vergleich },
    ...(antwort.horizont ? [{ value: 'horizont', dataKey: 'horizont', color: farben.horizont }] : []),
    ...(felder.length ? [{ value: 'felder', dataKey: 'felder', color: farben.faktorMitte }] : []),
    ...(mitFaktoren ? [{ value: 'faktoren', dataKey: 'faktoren', color: farben.faktorHoch }] : []),
    ...(mitSonne ? [{ value: 'sonne', dataKey: 'sonne', color: farben.sonne }] : []),
    ...(antwort.pv.length ? [{ value: 'pv', dataKey: 'pv', color: farben.pv }] : []),
  ].map((e) => ({ ...e, inactive: legende.istVersteckt(String(e.dataKey)) }))

  return (
    <div className="space-y-2" data-testid="sonnenbahn-diagramm">
      <div className="h-[340px] sm:h-[440px]">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart margin={{ top: ACHSEN_MARGIN_TOP, right: kompakt ? 12 : 30, left: 0, bottom: unten }}>
            <defs>
              <pattern id={`${id}-muster`} width={4} height={4} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <line x1={0} y1={0} x2={0} y2={4} stroke={farben.vergleich} strokeWidth={1.2} />
              </pattern>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke={achsen.grid} opacity={0.3} />
            <XAxis
              dataKey="az" type="number" domain={[achse.von, achse.bis]} ticks={achse.ticks.map((t) => t.az)} interval={0}
              allowDataOverflow tick={ACHSEN_TICK} height={22} tickFormatter={(az: number) => tickName.get(az) ?? ''}
              /* achsen-allow: Himmelsrichtung (Namen der Richtungen statt Grad) */
            />
            <YAxis
              {...yAchse(kompakt, kompakt ? 34 : 40)} type="number" dataKey="h" domain={[0, achse.hoehe_bis]} ticks={hoehenTicks}
              allowDataOverflow tickFormatter={achsenTick} label={achsenEinheit('Höhe °')}
            />
            <Customized component={(p: unknown) => (
              sichtbar('felder')
                ? <Felder flaeche={flaecheAus(p)} felder={felder} dunkel={isDark} grenzen={antwort.grenzen} muster={`${id}-muster`} clip={`${id}-clip`} />
                : null
            )} />
            <Customized component={(p: unknown) => {
              const f = flaecheAus(p)
              return f ? <defs><clipPath id={`${id}-clip`}><rect x={f.left} y={f.top} width={f.width} height={f.height} /></clipPath></defs> : null
            }} />
            {antwort.horizont && (
              <Area
                data={daten(antwort.horizont.punkte)} dataKey="h" type="linear" fill={farben.horizont} fillOpacity={0.9}
                stroke={farben.horizontRand} strokeWidth={1} isAnimationActive={false} activeDot={false} hide={!sichtbar('horizont')}
              />
            )}
            {antwort.bahnen.filter((b) => b.art !== 'heute' && b.punkte.length > 0).map((b) => (
              <Line
                key={b.art} data={daten(b.punkte)} dataKey="h" stroke={farben.vergleich} strokeWidth={1.5} strokeDasharray="5 4"
                dot={false} activeDot={false} connectNulls={false} isAnimationActive={false} hide={!sichtbar('vergleich')}
              />
            ))}
            {antwort.bahnen.filter((b) => b.art === 'heute' && b.punkte.length > 0).map((b) => (
              <Line
                key={b.art} data={daten(b.punkte)} dataKey="h" stroke={farben.heute} strokeWidth={3}
                dot={false} activeDot={false} connectNulls={false} isAnimationActive={false} hide={!sichtbar('heute')}
              />
            ))}
            <Customized component={(p: unknown) => (
              <Vorne
                flaeche={flaecheAus(p)} a={antwort} farben={farben} dunkel={isDark} kompakt={kompakt}
                zeigen={{ heute: sichtbar('heute'), faktoren: sichtbar('faktoren'), sonne: sichtbar('sonne'), pv: sichtbar('pv'), vergleich: sichtbar('vergleich') }}
              />
            )} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      {antwort.horizont && <p className="sr-only">{horizontTitel(antwort.horizont)}</p>}
      <ChartLegende payload={eintraege} onItemClick={legende.onItemClick} formatter={(v: string) => legendenName(v, kompakt, antwort)} />
      {(mitFaktoren || felder.length > 0) && (
        <FarbSchluessel farben={farben} dunkel={isDark} grenzen={antwort.grenzen} mitFeldern={felder.some((f) => !f.wirkt)} />
      )}
    </div>
  )
}
