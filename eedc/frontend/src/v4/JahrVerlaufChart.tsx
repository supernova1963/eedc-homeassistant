/**
 * JahrVerlaufChart — „Verlauf"-Hauptblock der Cockpit/Jahr-Sicht.
 *
 * Granularitäts-agnostisches Pendant zu {@link TagesverlaufChart}: derselbe
 * gestapelte Bilanz-Balken-Chart, hier auf die MONATE des gewählten Jahres
 * angewandt (Monat→Tage, Tag→Stunden, Jahr→Monate). Toggles identisch:
 *   • Erzeugung  — Eigenverbrauch + Einspeisung = PV · Netzbezug separat
 *   • Verbrauch  — Direktverbrauch + Speicher-Entladung + Netzbezug = Gesamtverbrauch
 *   • Autarkie % — optionale Linie auf zweiter (%)-Achse
 *
 * Quelle: `AggregierteMonatsdaten[]` (Σ der IMD je Monat) — dieselbe SoT wie die
 * Bilanz-Vergleichsspalten, damit Chart und Zahlen nie auseinanderlaufen.
 */
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ComposedChart, Bar, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { ChartLegende, SegmentControl, eedcTooltipProps } from '../components/ui'
import { CHART_COLORS, MONAT_KURZ, xAchse, yAchse, achsenEinheit, achsenTick, ACHSEN_MARGIN_TOP, fmtZahl } from '../lib'
import { useLegendenToggle, useSchmaleAchse } from '../hooks'
import type { AggregierteMonatsdaten } from '../api/monatsdaten'
import { vergleichBalken } from './VergleichBalken'
import { verfuegbarePresets, monatDrillInPfad } from './verlaufVergleich'
import { bkwAnteilZusatz } from '../lib/pvHerkunft'

type BilanzView = 'erzeugung' | 'verbrauch' | 'vergleich'

interface ChartPunkt {
  monat: string
  /** Jahr + Monatsnummer — Drill-in-Ziel (B3, Balken-Klick → Cockpit/Monat). */
  jahr: number
  monatNr: number
  eigenverbrauch: number | null
  einspeisung: number | null
  netzbezug: number | null
  direktverbrauch: number | null
  speicherEntladung: number | null
  autarkie: number | null
  // R17/Vergleich-Modus (ungestackt) — Serien-Keys aus verlaufVergleich.
  pvAnlage: number | null
  bkw: number | null
  /** N-621: davon geschätzt (kWp-Anteil) — der Anteil am Anlagenwert, so wie das Backend ihn liefert. */
  bkwGeschaetzt: number | null
  neg51: number | null
  speicherLadung: number | null
  netzladung: number | null
  eautoLadung: number | null
  eautoKm: number | null
  /** N-121: Monat ohne Monatsabschluss — Größen aus der lokalen Tagesebene. */
  ausTageswerten: boolean
}

// Harte Regel «Zähler und HA-Parität» Nr. 2/4: ein Monat ohne Wert bleibt «—» (Lücke im Chart, «—» in der Tabelle),
// keine 0 — wie `baueChartDaten` der Monat-Sicht. Bis Etappe 1 Lauf 8 stand hier `v == null ? 0`.
const round1 = (v: number | null | undefined): number | null => (v == null ? null : Math.round(v * 10) / 10)

/** Pro Monat des Jahres die Bilanz-Werte (aufsteigend nach Monat). */
export function baueJahrChartDaten(monate: AggregierteMonatsdaten[]): ChartPunkt[] {
  return [...monate]
    .sort((a, b) => a.monat - b.monat)
    .map((m) => ({
      monat: MONAT_KURZ[m.monat],
      jahr: m.jahr,
      monatNr: m.monat,
      eigenverbrauch: round1(m.eigenverbrauch_kwh),
      einspeisung: round1(m.einspeisung_kwh),
      netzbezug: round1(m.netzbezug_kwh),
      direktverbrauch: round1(m.direktverbrauch_kwh),
      speicherEntladung: round1(m.speicher_entladung_kwh),
      autarkie: round1(m.autarkie_prozent),
      pvAnlage: round1(m.pv_module_kwh),
      bkw: round1(m.bkw_kwh),
      bkwGeschaetzt: round1(m.bkw_aus_anlagenwert_kwh),
      neg51: round1(m.einspeisung_neg_preis_kwh),
      speicherLadung: round1(m.speicher_ladung_kwh),
      netzladung: round1(m.speicher_netzladung_kwh),
      eautoLadung: round1(m.eauto_ladung_kwh),
      eautoKm: round1(m.eauto_km),
      ausTageswerten: (m.aus_tageswerten?.length ?? 0) > 0,
    }))
}

/** Tooltip-Wert je Serie des Jahr-Verlaufs; die Balkonkraftwerk-Serie trägt den Anteil am Anlagenwert mit
 *  und nennt ihn als „davon geschätzt (kWp-Anteil)" (N-621). Exportiert für die Probe. */
export function jahrTooltipWert(value: number, name: string, zeile?: Record<string, unknown>): string {
  if (name === 'Autarkie') return `${fmtZahl(value, 1)} %`
  if (name === 'Fahrleistung') return `${fmtZahl(value, 0)} km`
  const zusatz = name === 'Balkonkraftwerk'
    ? bkwAnteilZusatz(zeile?.bkwGeschaetzt, (v) => `${fmtZahl(v, 1)} kWh`)
    : null
  return zusatz ? `${fmtZahl(value, 1)} kWh · ${zusatz}` : `${fmtZahl(value, 1)} kWh`
}

/**
 * Unterzeile über dem Stapel. N-649 (10.10.2026): hier stand für die Erzeugung
 * „Eigenverbrauch + Einspeisung = PV-Erzeugung". Die Gleichung gilt nicht — der
 * Eigenverbrauch ist Direktverbrauch + Speicher-Entladung (+ V2H), auf Basis
 * der Erzeugung hinter dem Zähler (`core/berechnungen/verbrauch.py`). Mit jedem
 * Speicher mit Wandlungsverlusten liegt der Stapel unter der PV, mit BHKW oder
 * V2H darüber. Die Zahlen bleiben; die Zeile behauptet keine Gleichheit mehr
 * (dieselbe Klasse wie N-635 am Tag-Chart).
 */
export function stapelUnterzeile(view: BilanzView): string {
  if (view === 'erzeugung') {
    return 'Gestapelt: Eigenverbrauch und Einspeisung — mit Speicher, BHKW oder V2H weicht die Summe von der PV-Erzeugung ab'
  }
  if (view === 'verbrauch') {
    return 'Gestapelt: Direktverbrauch + Speicher-Entladung + Netzbezug = Gesamtverbrauch'
  }
  return 'Ungestackt — je Kennzahl ein Balken, zum Vergleich der Monate'
}

export function JahrVerlaufChart({ monate }: { monate: AggregierteMonatsdaten[] }) {
  const schmal = useSchmaleAchse()
  const navigate = useNavigate()
  const [view, setView] = useState<BilanzView>('erzeugung')
  const [presetKey, setPresetKey] = useState('verbrauch')
  const [showAutarkie, setShowAutarkie] = useState(false)
  // Skalen-Lesbarkeit: Serien per Legenden-Klick aus-/einblenden (B7-Standard,
  // SoT-Hook). Reset bei Modus-/Preset-Wechsel — der Serien-Satz ändert sich.
  const legende = useLegendenToggle(`${view}:${presetKey}`)
  const daten = useMemo(() => baueJahrChartDaten(monate), [monate])
  // N-121: welche Monatsbalken aus der Tagesebene stammen (kein Abschluss).
  // Der Chart zeigt genau ein Jahr, deshalb ist der Monatskürzel eindeutig.
  const tageswertMonate = useMemo(
    () => new Set(daten.filter((d) => d.ausTageswerten).map((d) => d.monat)),
    [daten],
  )
  const presets = verfuegbarePresets(true)
  const aktPreset = presets.find((p) => p.key === presetKey) ?? presets[0]

  if (monate.length === 0) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Keine Monatsdaten im Jahr.</p>
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <SegmentControl
          ariaLabel="Bilanz-Ansicht"
          optionen={[
            { key: 'erzeugung', label: 'Erzeugung' },
            { key: 'verbrauch', label: 'Verbrauch' },
            { key: 'vergleich', label: 'Vergleich' },
          ]}
          value={view} onChange={setView}
        />
        {view === 'vergleich' ? (
          <SegmentControl
            ariaLabel="Vergleich-Kennzahl"
            optionen={presets.map((p) => ({ key: p.key, label: p.label }))}
            value={aktPreset.key} onChange={setPresetKey}
          />
        ) : (
          <button
            type="button"
            onClick={() => setShowAutarkie((s) => !s)}
            className={`min-h-[36px] px-3 text-sm font-medium rounded-lg border transition-colors ${
              showAutarkie
                ? 'border-blue-300 bg-blue-50 text-blue-700 dark:border-blue-700 dark:bg-blue-900/30 dark:text-blue-300'
                : 'border-gray-200 text-gray-600 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-400 dark:hover:bg-gray-800'
            }`}
          >
            Autarkie %
          </button>
        )}
      </div>

      <p className="text-xs text-gray-400 dark:text-gray-500">
        {stapelUnterzeile(view)}
      </p>

      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={daten} margin={{ top: ACHSEN_MARGIN_TOP, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200 dark:stroke-gray-700" />
            <XAxis dataKey="monat" {...xAchse(schmal)} /* achsen-allow: Zeit-/Kategorie-Achse (Monat) */ />
            <YAxis yAxisId="kwh" {...yAchse(schmal, 48)} tickFormatter={(v) => fmtZahl(v, 0)} label={achsenEinheit('kWh')} />
            {showAutarkie && view !== 'vergleich' && (
              <YAxis yAxisId="pct" orientation="right" domain={[0, 100]} {...yAchse(schmal, 40)} tickFormatter={achsenTick} label={achsenEinheit('%', 'rechts')} />
            )}
            <Tooltip {...eedcTooltipProps({
              formatter: jahrTooltipWert,
              // N-121: sagen, woher die Zahl kommt. Ein Monat ohne Abschluss
              // wird aus der lokalen Tagesebene gerechnet — additiv, also
              // beschriften statt unterdrücken (KONZEPT-UNVOLLSTAENDIGE-WERTE).
              labelFormatter: (label: unknown) =>
                tageswertMonate.has(String(label))
                  ? `${String(label)} · aus Tageswerten`
                  : String(label),
            })} />
            <Legend wrapperStyle={{ fontSize: 12 }} content={
              // B7: Legenden-Klick blendet Serien aus/ein (Skalen-Lesbarkeit) — alle Modi.
              <ChartLegende onItemClick={legende.onItemClick} />
            } />

            {view === 'vergleich' ? (
              // B3: Balken-Klick → Cockpit/Monat des geklickten Monats (Ausreißer „reinklicken").
              // Als FUNKTION aufgerufen → Fragment wird direktes ComposedChart-Kind
              // (Recharts erkennt Bars nur direkt/in Fragmenten, nicht in Custom-Komponenten).
              vergleichBalken({
                preset: aktPreset,
                istJahr: true,
                schmal,
                onBarClick: (i) => navigate(monatDrillInPfad(daten[i].jahr, daten[i].monatNr)),
                hidden: legende.versteckt,
              })
            ) : view === 'erzeugung' ? (
              <>
                <Bar yAxisId="kwh" dataKey="eigenverbrauch" name="Eigenverbrauch" stackId="pv" fill={CHART_COLORS.eigenverbrauch} hide={legende.istVersteckt('eigenverbrauch')} />
                <Bar yAxisId="kwh" dataKey="einspeisung" name="Einspeisung" stackId="pv" fill={CHART_COLORS.einspeisung} hide={legende.istVersteckt('einspeisung')} />
                <Bar yAxisId="kwh" dataKey="netzbezug" name="Netzbezug" fill={CHART_COLORS.netzbezug} hide={legende.istVersteckt('netzbezug')} />
              </>
            ) : (
              <>
                <Bar yAxisId="kwh" dataKey="direktverbrauch" name="Direktverbrauch" stackId="vb" fill={CHART_COLORS.direktverbrauch} hide={legende.istVersteckt('direktverbrauch')} />
                <Bar yAxisId="kwh" dataKey="speicherEntladung" name="Speicher-Entladung" stackId="vb" fill={CHART_COLORS.speicherEntladung} hide={legende.istVersteckt('speicherEntladung')} />
                <Bar yAxisId="kwh" dataKey="netzbezug" name="Netzbezug" stackId="vb" fill={CHART_COLORS.netzbezug} hide={legende.istVersteckt('netzbezug')} />
                <Bar yAxisId="kwh" dataKey="einspeisung" name="Einspeisung" fill={CHART_COLORS.einspeisung} hide={legende.istVersteckt('einspeisung')} />
              </>
            )}

            {/* Harte Regel Nr. 2/4 (Etappe 1, Lauf 12): ein Monat ohne Autarkie-Wert hat keinen Punkt, die Linie bricht dort
                ab (kein `connectNulls`, wie das Liniendiagramm in Home Assistant bei einer fehlenden Periode); die kleinen
                Punkte halten einen einzelnen Monat zwischen zwei Lücken sichtbar. Eine 0 bleibt ein Punkt bei 0. */}
            {showAutarkie && view !== 'vergleich' && (
              <Line yAxisId="pct" type="monotone" dataKey="autarkie" name="Autarkie" stroke={CHART_COLORS.autarkie} strokeWidth={2} dot={{ r: 2, fill: CHART_COLORS.autarkie, strokeWidth: 0 }} hide={legende.istVersteckt('autarkie')} />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
