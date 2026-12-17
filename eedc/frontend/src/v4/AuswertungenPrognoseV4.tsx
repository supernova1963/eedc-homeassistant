/**
 * AuswertungenPrognoseV4 — Prognose-Auswertung (A.5 Sub 4, Element-Rebuild).
 *
 * Fünf verschiebbare BlockShell-Blöcke, jeder aus EINZELN parkbaren Elementen
 * (Gernot-Abnahme 2026-06-26: feiner Park wie Sub 2/3, volle Extraktion). Die
 * Render-Bausteine + Daten-Hooks liegen geteilt in `components/prognose/*` (eine
 * Code-Wahrheit mit den IST-Sichten); hier nur Komposition + Park-Hüllen.
 *   ① Jahres-SOLL/IST gegen PVGIS · ② SOLL/IST pro PV-String · ③ Mehrjahres-
 *   Performance (data-gated „Alle Jahre") · ④ Prognosegüte · ④a Sonnenbahn und Korrekturprofil · ④b Quellen-Vergleich
 *   (nur mit fremder Quelle) · ④c Fehlerkalender · ④d Nach Wetterlage und Monat · ④e Stände eines Tages ·
 *   ⑤ Tages-/Stundenprofil.
 *
 * Prognosegüte und Quellen-Vergleich («App: Prognose-Seiten», Stufe C4, O-5/O-6): EIN Abruf der Route «guete» auf
 * Sicht-Ebene trägt beide Blöcke (dieselben Tage) und entscheidet, ob der Quellen-Vergleich steht. Die Karten
 * «Genauigkeits-Tracking» (entfallen) und «KPI-Matrix» (zeigt Heute/Morgen/Übermorgen, keine Güte — steht jetzt im
 * Tages-/Stundenprofil, ebenso die Status-Hinweise) gehören nicht mehr zur Güte. Eine gespeicherte Park-ID der
 * entfallenen Karte bleibt als Chip im Parkplatz stehen, verbirgt keinen Block und löst keinen Fehler aus.
 *
 * Fehlerkalender, Wetterlage/Monat und Stände («App: Prognose-Seiten», Stufe C4, O-7/O-8): je Block ein eigener Abruf,
 * erst wenn er aufgeklappt ist (der Inhalt der Seite wartet nicht darauf). Kalender und Gruppen nutzen die eine Wahl von
 * Zeitraum und Stand der Prognosegüte — sie zählen über dieselben gemeinsamen Tage; jeder dieser drei Blöcke zeigt die
 * Wahl und sagt, dass sie gemeinsam gilt. Der Quellen-Vergleich zeigt sie nur im Kopf seines Vollbilds (`fokusKopf`):
 * dort bleibt sie stehen, wenn der Block für den gewählten Stand wegfällt (keine fremde Quelle mit Wert). Die Stände
 * haben ihre eigene Wahl: den Tag.
 *
 * Umschalter «Diagramm | Tabelle» (fünfte Stufe «Abnahme», Go Gernot 12.12.2026, «Weg 2»): Prognosegüte, Sonnenbahn und
 * Korrekturprofil, Quellen-Vergleich und Stände eines Tages tragen ihn sichtbar im Kopf des Blocks und im Fokus
 * (`Block.umschalter`, gemerkt je Block in der `BlockShell`); er schaltet die Kennzahlen, die Sonnenbahn bzw. die Stände
 * zwischen Diagramm (Standard) und der gepflegten Tabelle. Die übrigen Teile des Blocks «Prognosegüte» (Tage des
 * Zeitraums, Nutzen der Korrektur, Lernfaktor …) schaltet er nicht.
 *
 * Sonnenbahn und Korrekturprofil (Entscheid Gernot E1, eigener Block seit 12.12.2026): bis dahin die letzte Karte im Block
 * «Prognosegüte». Die Park-Kennung bleibt `card:heatmap` — wer die Karte geparkt hatte, findet den Block verborgen und die
 * Karte auf dem Parkplatz; in einer gespeicherten Reihenfolge reiht sich der Block hinter «Prognosegüte» ein
 * (`BlockShell.einreihen`). Der Block lädt erst, wenn er aufgeklappt ist, und braucht den Prognosen-Vergleich nicht: ohne
 * Koordinaten sagt die Karte selbst, wo Breiten- und Längengrad einzutragen sind.
 *
 * R5: EINE Jahr-Steuerung speist ①②③ — seit R18-3 (Option B) sitzt sie in der
 * Dispatcher-Steuerleiste (`AuswertungenV4`), `basis` kommt als Prop. R18-3a:
 * bei „Alle Jahre" zeigt ① sichtbar gekennzeichnet das neueste Jahr
 * (`ZeitraumHinweis`) statt still zu verengen; ④/⑤ folgen dem Filter nicht
 * (eigene Tage-Fenster) und kennzeichnen das ebenso.
 * R6: jede KPI/Chart/Tabelle parkbar (`Parkbar`/KpiStrip-`parkId`). Datenladung je
 * Block lazy (BlockShell rendert eingeklappte Blöcke nicht). Feld-Sperren (SFML
 * draußen, Solcast-Spalte) + Format (R1/R2/R3) stecken in den geteilten Teilen.
 *
 * Auto-Hide (Phase 3b, Gernot 2026-07-09): weil die Block-DATEN hier lazy in den
 * Kind-Komponenten liegen (nicht auf View-Ebene wie CO₂/Finanzen/ROI), MELDET jedes
 * Kind seine real gerenderten Park-IDs hoch (`melde`). Der Parent behält die letzte
 * Meldung je Block (überlebt das Unmounten des versteckten Blocks → kein Oszillieren)
 * und lässt einen Block weg, sobald ALLE gemeldeten IDs geparkt sind.
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Target, Sun, TrendingUp, GitCompareArrows, Scale, Clock, CalendarDays, CloudSun, ListOrdered, Sunrise } from 'lucide-react'
import {
  Alert, ChartDatenTabelle, DatumPicker, FehlerZustand, KpiStripSkeleton, ChartSkeleton, TabellenSkeleton,
} from '../components/ui'
import { BlockShell, BlockStackSkeleton, KpiStrip, type Block, type BlockAnsicht } from '../components/blocks'
import { ParkProvider, ParkFuss, Parkbar, usePark } from '../components/park'
import {
  usePrognoseVsIst, pvgisKpiItems,
  PvgisSpeichern, PvgisMonatsChart, PvgisDetailTabelle, PvgisErklaerung,
} from '../components/prognose/PrognoseVsIstTeile'
import {
  usePvStrings, pvStringsKpiItems, exportPvStringsCsv,
  PvStringHeaderZeile, PvStringBestSchlecht, PvStringSollIstBar,
  PvStringMonatsverlauf, PvStringTabelle, PvStringMehrjahr,
} from '../components/prognose/PvStringsTeile'
import { usePrognoseVergleich } from '../components/prognose/usePrognoseVergleich'
import {
  hatLernfaktorO12, hatStratifizierung,
  PvgKpiMatrix, PvgStatusHinweise, PvgNichtGezaehlt, PvgLernfaktorO12, PvgStratifizierung, PvgHeatmap, PvgStundenprofil,
} from '../components/prognose/PrognoseVergleichTeile'
import { Pvg24hTabelle, Pvg7TageTabelle } from '../components/prognose/PrognoseVergleichTabellen'
import { usePrognoseGuete, hatQuellenVergleich, type PrognoseGueteVM } from '../components/prognose/usePrognoseGuete'
import {
  GueteWahl, GueteMindestfall, GueteQuellenVergleich, GueteNichtGezaehlt, GueteTageTabelle, KorrekturNutzen,
} from '../components/prognose/GueteTeile'
import { GueteFehlerkalender } from '../components/prognose/GueteFehlerkalender'
import { GueteLagen } from '../components/prognose/GueteLagen'
import { PrognoseStaendeTabelle } from '../components/prognose/PrognoseStaendeTabelle'
import { useGueteKalender, useGueteLagen, useStaende } from '../components/prognose/useKalenderLagen'
import {
  LAGEN_EINLEITUNG, QUELLEN_LAGEN_TITEL, wahlGemeinsamSatz, lagenGrundmengeSatz, quellenLagenGrundmengeSatz,
} from '../components/prognose/kalenderLagenTexte'
import {
  SonnenangebotChart, SONNENANGEBOT_SPALTEN, baueSonnenangebot, hatSonnenangebot,
} from '../components/prognose/SonnenangebotTeile'
import { SONNENBAHN_TITEL } from '../pages/aussichten/sonnenbahnTexte'
import { useSelectedAnlage } from '../hooks'
import { heuteIso } from '../lib'
import type { AggregierteMonatsdaten } from '../api/monatsdaten'
import type { AuswertungBasis } from './useAuswertungBasis'
import { AuswertungKopf } from './AuswertungKopf'
import { ZeitraumHinweis } from './ZeitraumHinweis'
import { AnlageLeer } from './OnboardingLeer'

const SICHT_KEY = 'v4-auswertungen-prognose'
/** Blöcke, die in einer gespeicherten Reihenfolge hinter ihren Vorgänger der Block-Liste kommen (nicht ans Ende): die
 *  Sonnenbahn stand bis 12.12.2026 als Karte im Block «Prognosegüte». */
const EINREIHEN = ['sonnenbahn']

/** Reporter: ein Kind meldet dem Parent die IDs, die es GERADE parkbar rendert. */
type MeldeFn = (block: string, ids: string[]) => void
const nurStrings = (xs: (string | undefined)[]): string[] => xs.filter((x): x is string => !!x)

// ① Jahres-SOLL/IST gegen PVGIS ────────────────────────────────────────────────
function BlockPvgis({ anlageId, jahr, monatsdaten, melde }: { anlageId: number; jahr: number | undefined; monatsdaten: AggregierteMonatsdaten[]; melde: MeldeFn }) {
  // Monatsdaten kommen vorgeladen aus der Dispatcher-Basis (kein Doppel-Fetch);
  // sicher, weil PrognoseInner bei basis.loading früh returnt.
  const vm = usePrognoseVsIst(anlageId, jahr, monatsdaten)
  const leer = vm.loading || !!vm.error || !vm.prognose || vm.monatsdaten.length === 0
  const ids = useMemo(
    () => (leer ? [] : nurStrings([
      ...pvgisKpiItems(vm, jahr).map((k) => k.parkId),
      'chart:pvgis-monat', 'tabelle:pvgis-detail', 'info:pvgis-erklaerung',
    ])),
    [leer, vm, jahr],
  )
  useEffect(() => melde('pvgis', ids), [melde, ids])
  // B8 (S15): Block-Skeleton in Zielform (KPI-Strip + Chart) statt Sektions-Spinner.
  if (vm.loading) return <div className="space-y-4"><KpiStripSkeleton label="Lade Prognose…" /><ChartSkeleton /></div>
  if (vm.error) return <Alert type="error">{vm.error}</Alert>
  // „PV-Module anlegen" war der Rat, der einen Balkonkraftwerk-Besitzer in den
  // Workaround geführt hat, den #367 ausdrücklich verworfen hat (fiktiver
  // Wechselrichter als Parent ⇒ doppelte kWp). Ein BKW ist hier ein Erzeuger
  // wie jeder andere — F-10.
  if (!vm.prognose) return <p className="text-sm text-gray-500 dark:text-gray-400">Keine PVGIS-Prognose verfügbar — bitte einen PV-Erzeuger (PV-Modulfeld oder Balkonkraftwerk) unter Einstellungen → Investitionen anlegen.</p>
  if (vm.monatsdaten.length === 0) return <p className="text-sm text-gray-500 dark:text-gray-400">Keine Monatsdaten für diese Anlage vorhanden.</p>
  return (
    <div className="space-y-4">
      <PvgisSpeichern vm={vm} />
      <KpiStrip kpis={pvgisKpiItems(vm, jahr)} />
      <Parkbar id="chart:pvgis-monat" titel="Monatlicher Vergleich"><PvgisMonatsChart vm={vm} jahr={jahr} /></Parkbar>
      <Parkbar id="tabelle:pvgis-detail" titel="Monatliche Details"><PvgisDetailTabelle vm={vm} /></Parkbar>
      <Parkbar id="info:pvgis-erklaerung" titel="Interpretation der Abweichungen"><PvgisErklaerung /></Parkbar>
    </div>
  )
}

// ② SOLL/IST pro PV-String ──────────────────────────────────────────────────────
function BlockStrings({ anlageId, selectedYear, jahre, zeitraumLabel, melde }: {
  anlageId: number; selectedYear: number | 'all'; jahre: number[]; zeitraumLabel: string; melde: MeldeFn
}) {
  const { data, loading, error } = usePvStrings(anlageId, selectedYear, jahre)
  const leer = loading || !!error || !data || data.strings.length === 0 || !data.hat_prognose
  const ids = useMemo(
    () => (leer || !data ? [] : nurStrings([
      ...pvStringsKpiItems(data, zeitraumLabel).map((k) => k.parkId),
      ...(data.strings.length > 1 ? ['badge:best-schlecht'] : []),
      'chart:soll-ist-bar', 'chart:string-monatsverlauf', 'tabelle:string-details',
    ])),
    [leer, data, zeitraumLabel],
  )
  useEffect(() => melde('pvstrings', ids), [melde, ids])
  if (loading) return <div className="space-y-4"><KpiStripSkeleton label="Lade PV-String-Daten…" /><ChartSkeleton /></div>
  if (error) return <Alert type="error">{error}</Alert>
  // Seit F-10 zählt auch ein Balkonkraftwerk als Zeile — der Text darf nicht
  // mehr behaupten, es gehe hier nur um PV-Module.
  if (!data || data.strings.length === 0) return <p className="text-sm text-gray-500 dark:text-gray-400">Keine PV-Module oder Balkonkraftwerke gefunden.</p>
  if (!data.hat_prognose) return <Alert type="warning">Keine PVGIS-Prognose vorhanden — bitte unter Einstellungen → PVGIS abrufen.</Alert>
  return (
    <div className="space-y-4">
      <PvStringHeaderZeile data={data} zeitraumLabel={zeitraumLabel} onCsv={() => exportPvStringsCsv(data, selectedYear)} />
      <KpiStrip kpis={pvStringsKpiItems(data, zeitraumLabel)} />
      {data.strings.length > 1 && (
        <Parkbar id="badge:best-schlecht" titel="Beste/Schwächste Performance"><PvStringBestSchlecht data={data} /></Parkbar>
      )}
      <Parkbar id="chart:soll-ist-bar" titel="SOLL vs IST pro String"><PvStringSollIstBar data={data} /></Parkbar>
      <Parkbar id="chart:string-monatsverlauf" titel="Monatsverlauf SOLL vs IST"><PvStringMonatsverlauf data={data} selectedYear={selectedYear} /></Parkbar>
      <Parkbar id="tabelle:string-details" titel="String-Details"><PvStringTabelle data={data} /></Parkbar>
    </div>
  )
}

// ③ Mehrjahres-Performance — fester 3. Block (year-dependent Trio ①②③); zeigt den
//    Mehrjahres-Chart nur bei Kopf-Jahr = „Alle Jahre", sonst einen Hinweis.
function BlockMehrjahr({ anlageId, jahre, aktiv, melde }: { anlageId: number; jahre: number[]; aktiv: boolean; melde: MeldeFn }) {
  useEffect(() => { if (!aktiv) melde('mehrjahr', []) }, [aktiv, melde])
  if (!aktiv) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Die Mehrjahres-Performance erscheint bei Jahr = „Alle Jahre" (und mindestens zwei Jahren mit Daten).</p>
  }
  return <BlockMehrjahrInner anlageId={anlageId} jahre={jahre} melde={melde} />
}
function BlockMehrjahrInner({ anlageId, jahre, melde }: { anlageId: number; jahre: number[]; melde: MeldeFn }) {
  const { data, loading, error, jahresvergleichData } = usePvStrings(anlageId, 'all', jahre)
  const zeigt = !loading && !error && !!data && jahresvergleichData.length > 1
  const ids = useMemo(() => (zeigt ? ['chart:mehrjahr'] : []), [zeigt])
  useEffect(() => melde('mehrjahr', ids), [melde, ids])
  if (loading) return <ChartSkeleton label="Lade Mehrjahres-Daten…" />
  if (error) return <Alert type="error">{error}</Alert>
  if (!data || jahresvergleichData.length <= 1) return <p className="text-sm text-gray-500 dark:text-gray-400">Mehrjahres-Vergleich braucht mindestens zwei Jahre mit Daten.</p>
  return (
    <Parkbar id="chart:mehrjahr" titel="Performance-Entwicklung über Jahre">
      <PvStringMehrjahr data={data} jahresvergleichData={jahresvergleichData} />
    </Parkbar>
  )
}

// ③b Sonnenangebot — Globalstrahlung und Sonnenstunden je Monat (#395 Punkt 1) ─
//
// Steht NEBEN der Mehrjahres-Performance, und zwar bewusst: dort wird die Frage
// „war mein Jahr schwach — oder meine Anlage?" heute für den beantwortet, der
// eine Performance Ratio lesen kann. Das Sonnenangebot ist die laienlesbare
// Bezugsgröße daneben. Kein neuer Ladepfad — die Monatszeilen der
// Auswertungs-Basis tragen beide Größen bereits.
function BlockSonnenangebot({ zeilen, melde }: { zeilen: AggregierteMonatsdaten[]; melde: MeldeFn }) {
  const punkte = useMemo(() => baueSonnenangebot(zeilen), [zeilen])
  const zeigt = hatSonnenangebot(punkte)
  const ids = useMemo(() => (zeigt ? ['chart:sonnenangebot'] : []), [zeigt])
  useEffect(() => melde('sonnenangebot', ids), [melde, ids])
  if (!zeigt) {
    return (
      <p className="text-sm text-gray-500 dark:text-gray-400">
        Für keinen erfassten Monat liegen Globalstrahlung oder Sonnenstunden vor. Der Daten-Checker
        nennt die betroffenen Monate und den Weg, sie nachzuziehen.
      </p>
    )
  }
  return (
    <Parkbar id="chart:sonnenangebot" titel="Sonnenangebot je Monat">
      <SonnenangebotChart punkte={punkte} />
    </Parkbar>
  )
}

// ④ Prognosegüte (O-5) ─────────────────────────────────────────────────────────
//    Kennzahlen im Mindestfall, die Tage des Zeitraums, der Nutzen der Korrektur — aus der Route «guete» (Sicht-Ebene);
//    darunter Lernfaktor O1+O2 und Wetter-Stratifizierung. «Sonnenbahn und Korrekturprofil» ist seit 12.12.2026 ein eigener
//    Block (④a); der Umschalter der Prognosegüte schaltet sie nicht mehr.
function BlockGenauigkeit({ anlageId, guete, mitQuellenVergleich, ansicht, melde }: {
  anlageId: number; guete: PrognoseGueteVM; mitQuellenVergleich: boolean; ansicht: BlockAnsicht; melde: MeldeFn
}) {
  const vm = usePrognoseVergleich(anlageId)
  const a = guete.antwort
  const satzHier = !!a && !mitQuellenVergleich && a.quellen_nicht_gezaehlt.length > 0
  const ids = useMemo(() => {
    const d = vm.data
    const alt = vm.loading || vm.error || !d ? [] : [
      hatLernfaktorO12(vm) ? 'card:lernfaktor-o12' : undefined,
      hatStratifizierung(vm) ? 'card:stratifizierung' : undefined,
    ]
    const neu = !a ? [] : [
      'tabelle:guete-mindestfall',
      satzHier ? 'hinweis:quellen-nicht-gezaehlt' : undefined,
      a.tage_liste.length > 0 ? 'tabelle:guete-tage' : undefined,
      'tabelle:korrektur-nutzen',
    ]
    return nurStrings([...neu, ...alt])
  }, [vm, a, satzHier])
  useEffect(() => melde('genauigkeit', ids), [melde, ids])
  return (
    <div className="space-y-4">
      <GueteWahlGemeinsam vm={guete} />
      {guete.loading && !a && <TabellenSkeleton label="Lade Prognosegüte…" />}
      {guete.error && <Alert type="error">{guete.error}</Alert>}
      {a && (
        <>
          <Parkbar id="tabelle:guete-mindestfall" titel="Prognosegüte"><GueteMindestfall antwort={a} ansicht={ansicht} /></Parkbar>
          {satzHier && (
            <Parkbar id="hinweis:quellen-nicht-gezaehlt" titel="Nicht gezählte Quellen"><GueteNichtGezaehlt antwort={a} ort={null} /></Parkbar>
          )}
          {a.tage_liste.length > 0 && (
            <Parkbar id="tabelle:guete-tage" titel="Tage des Zeitraums"><GueteTageTabelle antwort={a} /></Parkbar>
          )}
          <Parkbar id="tabelle:korrektur-nutzen" titel="Nutzen der Korrektur"><KorrekturNutzen antwort={a} /></Parkbar>
        </>
      )}
      {vm.loading && <TabellenSkeleton label="Lade Lernfaktor und Wetter-Stratifizierung…" />}
      {vm.error && <Alert type="error">{vm.error}</Alert>}
      {vm.data && (
        <>
          {hatLernfaktorO12(vm) && <Parkbar id="card:lernfaktor-o12" titel="Lernfaktor O1+O2"><PvgLernfaktorO12 vm={vm} /></Parkbar>}
          {hatStratifizierung(vm) && <Parkbar id="card:stratifizierung" titel="Wetter-Stratifizierung"><PvgStratifizierung vm={vm} /></Parkbar>}
        </>
      )}
    </div>
  )
}

// ④a Sonnenbahn und Korrekturprofil (E1, eigener Block seit 12.12.2026) — Park-Kennung der bisherigen Karte ─────────
const SONNENBAHN_PARK_ID = 'card:heatmap'

function BlockSonnenbahn({ anlageId, ansicht }: { anlageId: number; ansicht: BlockAnsicht }) {
  return (
    <Parkbar id={SONNENBAHN_PARK_ID} titel={SONNENBAHN_TITEL}>
      <PvgHeatmap anlageId={anlageId} ansicht={ansicht} />
    </Parkbar>
  )
}

// ④b Quellen-Vergleich (O-6) — nur mit fremder Quelle; eigene gemeinsame Tage (Feld `quellen_vergleich`) ─────────
function BlockQuellenVergleich({ guete, ansicht, melde }: { guete: PrognoseGueteVM; ansicht: BlockAnsicht; melde: MeldeFn }) {
  const a = guete.antwort
  const mitSatz = !!a && a.quellen_nicht_gezaehlt.length > 0
  const ids = useMemo(
    () => (!a ? [] : nurStrings(['tabelle:quellen-vergleich', mitSatz ? 'hinweis:quellen-nicht-gezaehlt' : undefined])),
    [a, mitSatz],
  )
  useEffect(() => melde('quellen-vergleich', ids), [melde, ids])
  if (!a) return null
  return (
    <div className="space-y-4">
      <Parkbar id="tabelle:quellen-vergleich" titel="Quellen-Vergleich"><GueteQuellenVergleich antwort={a} ansicht={ansicht} /></Parkbar>
      {mitSatz && (
        <Parkbar id="hinweis:quellen-nicht-gezaehlt" titel="Nicht gezählte Quellen"><GueteNichtGezaehlt antwort={a} /></Parkbar>
      )}
    </div>
  )
}

// Zeitraum und Stand — eine Wahl für Prognosegüte, Quellen-Vergleich (derselbe Abruf), Fehlerkalender und Wetterlage/Monat,
// an jedem dieser Blöcke außer dem Quellen-Vergleich sichtbar; der Satz nennt ihn, wenn er steht (dieselbe Bedingung). Im
// Vollbild des Quellen-Vergleichs steht sie im Kopf (`fokusKopf` der BlockShell), nicht im Inhalt: fällt der Block für einen
// Stand weg, bliebe sonst keine Wahl, um zurückzuschalten.
function GueteWahlGemeinsam({ vm }: { vm: PrognoseGueteVM }) {
  return (
    <div className="space-y-1">
      <GueteWahl vm={vm} />
      <p className="text-xs text-gray-500 dark:text-gray-400">{wahlGemeinsamSatz(hatQuellenVergleich(vm.antwort))}</p>
    </div>
  )
}

// ④c Fehlerkalender (O-7) — Abruf erst beim Aufklappen; dieselbe Wahl wie die Prognosegüte ─────────────────────
function BlockFehlerkalender({ anlageId, guete, melde }: { anlageId: number; guete: PrognoseGueteVM; melde: MeldeFn }) {
  const k = useGueteKalender(anlageId, guete.zeitraum, guete.stand)
  const a = k.antwort
  const ids = useMemo(() => (a ? ['chart:fehlerkalender'] : []), [a])
  useEffect(() => melde('fehlerkalender', ids), [melde, ids])
  return (
    <div className="space-y-4">
      <GueteWahlGemeinsam vm={guete} />
      {k.loading && !a && <ChartSkeleton label="Lade Fehlerkalender…" />}
      {k.error && <Alert type="error">{k.error}</Alert>}
      {a && <Parkbar id="chart:fehlerkalender" titel="Fehlerkalender"><GueteFehlerkalender antwort={a} /></Parkbar>}
    </div>
  )
}

// ④d Nach Wetterlage und Monat (O-8) — Abruf erst beim Aufklappen; dieselbe Wahl wie die Prognosegüte. Zwei
//    Gruppierungen wie die zwei Tabellen: die Prognosegüte über ihre Tage, die Quellen über die Tage des Quellen-Vergleichs
//    — die zweite nur unter der Bedingung des Blocks «Quellen-Vergleich» (fremde Quelle). ─────────────────────────
function BlockLagen({ anlageId, guete, melde }: { anlageId: number; guete: PrognoseGueteVM; melde: MeldeFn }) {
  const l = useGueteLagen(anlageId, guete.zeitraum, guete.stand)
  const a = l.antwort
  const mitQuellen = !!a?.quellen_vergleich && hatQuellenVergleich(guete.antwort)
  const ids = useMemo(() => (!a ? [] : nurStrings([
    'tabelle:guete-lagen', 'tabelle:guete-monate',
    mitQuellen ? 'tabelle:quellen-lagen' : undefined, mitQuellen ? 'tabelle:quellen-monate' : undefined,
  ])), [a, mitQuellen])
  useEffect(() => melde('guete-lagen', ids), [melde, ids])
  return (
    <div className="space-y-4">
      <GueteWahlGemeinsam vm={guete} />
      {l.loading && !a && <TabellenSkeleton label="Lade Güte nach Wetterlage und Monat…" />}
      {l.error && <Alert type="error">{l.error}</Alert>}
      {a && (
        <>
          <p className="text-sm text-gray-600 dark:text-gray-300">
            {LAGEN_EINLEITUNG} <span className="text-gray-500 dark:text-gray-400">{lagenGrundmengeSatz(a.tage)}</span>
          </p>
          <Parkbar id="tabelle:guete-lagen" titel="Nach Wetterlage"><GueteLagen antwort={a} art="lagen" /></Parkbar>
          <Parkbar id="tabelle:guete-monate" titel="Nach Monat"><GueteLagen antwort={a} art="monate" /></Parkbar>
          {mitQuellen && a.quellen_vergleich && (
            <>
              <p className="text-sm text-gray-600 dark:text-gray-300">
                <span className="font-medium">{QUELLEN_LAGEN_TITEL}.</span>{' '}
                <span className="text-gray-500 dark:text-gray-400">{quellenLagenGrundmengeSatz(a.quellen_vergleich.tage)}</span>
              </p>
              <Parkbar id="tabelle:quellen-lagen" titel="Quellen nach Wetterlage">
                <GueteLagen antwort={a} art="lagen" tabelle="quellen_vergleich" />
              </Parkbar>
              <Parkbar id="tabelle:quellen-monate" titel="Quellen nach Monat">
                <GueteLagen antwort={a} art="monate" tabelle="quellen_vergleich" />
              </Parkbar>
            </>
          )}
        </>
      )}
    </div>
  )
}

// ④e Stände eines Tages (O-8) — Abruf erst beim Aufklappen; eigene Wahl: der Tag (ohne Wahl heute) ─────────────
function BlockStaende({ anlageId, ansicht, melde }: { anlageId: number; ansicht: BlockAnsicht; melde: MeldeFn }) {
  const s = useStaende(anlageId)
  const a = s.antwort
  const ids = useMemo(() => (a ? ['tabelle:staende'] : []), [a])
  useEffect(() => melde('staende', ids), [melde, ids])
  const heute = heuteIso()
  return (
    <div className="space-y-4">
      <DatumPicker modus="tag" ariaLabel="Tag" value={s.tag ?? a?.tag ?? heute} max={heute} onChange={(t) => s.setTag(t)} />
      {s.loading && !a && <TabellenSkeleton label="Lade Stände…" />}
      {s.error && <Alert type="error">{s.error}</Alert>}
      {a && <Parkbar id="tabelle:staende" titel="Stände eines Tages"><PrognoseStaendeTabelle antwort={a} ansicht={ansicht} /></Parkbar>}
    </div>
  )
}

// ⑤ Tages-/Stundenprofil & Solcast-Roadmap ──────────────────────────────────────
function BlockProfil({ anlageId, melde }: { anlageId: number; melde: MeldeFn }) {
  const vm = usePrognoseVergleich(anlageId)
  const ids = useMemo(() => {
    const d = vm.data
    if (vm.loading || vm.error || !d) return []
    // Spiegelt exakt die Null-Bedingung von PvgStatusHinweise (self-wrap) — die ID
    // nur melden, wenn der Hinweis wirklich rendert, sonst hinge der Auto-Hide an
    // einer nie parkbaren ID fest.
    const hasEedc = d.eedc_lernfaktor !== null || d.eedc_heute_kwh !== null
    const zeigeStatus = !!(d.solcast_status && d.solcast_status !== 'ok' && d.solcast_hinweis) || !hasEedc
    // Regel F-21 (N-869): derselbe Satz wie im Block «Prognosegüte», nur wenn die Antwort eine Quelle nennt.
    const zeigeNichtGezaehlt = (d.quellen_nicht_gezaehlt ?? []).length > 0
    return nurStrings([
      'matrix:genauigkeit',
      zeigeStatus ? 'hinweis:quellen-status' : undefined,
      zeigeNichtGezaehlt ? 'hinweis:quellen-nicht-gezaehlt' : undefined,
      'chart:stundenprofil', 'tabelle:24h', 'tabelle:7-tage',
    ])
  }, [vm])
  useEffect(() => melde('profil', ids), [melde, ids])
  if (vm.loading) return <ChartSkeleton label="Lade Profil-Daten…" />
  if (vm.error) return <Alert type="error">{vm.error}</Alert>
  if (!vm.data) return null
  return (
    <div className="space-y-4">
      <Parkbar id="matrix:genauigkeit" titel="KPI-Matrix (Quellen × Zeiträume)"><PvgKpiMatrix vm={vm} /></Parkbar>
      {/* D17-15: Status-/Leerzustand-Hinweise parkbar (self-wrap; rendert null bei
          keinem Inhalt → kein leerer Rahmen, R17-5-konform). */}
      <PvgStatusHinweise vm={vm} parkbar={{ id: 'hinweis:quellen-status', titel: 'Status-Hinweise' }} />
      <PvgNichtGezaehlt vm={vm} parkbar={{ id: 'hinweis:quellen-nicht-gezaehlt', titel: 'Nicht gezählte Quellen' }} />
      <Parkbar id="chart:stundenprofil" titel="Tagesverlauf — Stundenprofil"><PvgStundenprofil vm={vm} /></Parkbar>
      <Parkbar id="tabelle:24h" titel="Stundenvergleich heute"><Pvg24hTabelle vm={vm} /></Parkbar>
      <Parkbar id="tabelle:7-tage" titel="7-Tage-Vergleich"><Pvg7TageTabelle vm={vm} /></Parkbar>
    </div>
  )
}

export default function AuswertungenPrognoseV4({ basis }: { basis: AuswertungBasis }) {
  return (
    <ParkProvider persistKey={SICHT_KEY}>
      <PrognoseInner basis={basis} />
    </ParkProvider>
  )
}

function PrognoseInner({ basis }: { basis: AuswertungBasis }) {
  const park = usePark()
  const { anlagen, selectedAnlageId, loading: anlagenLoading } = useSelectedAnlage()
  // O-5/O-6: ein Abruf der Güte für beide Blöcke — auf Sicht-Ebene, weil er entscheidet, ob der Quellen-Vergleich steht.
  const guete = usePrognoseGuete(selectedAnlageId)
  const mitQuellenVergleich = hatQuellenVergleich(guete.antwort)

  // Auto-Hide: letzte je-Block gemeldete Park-IDs (überlebt Unmount des versteckten
  // Blocks → kein Oszillieren). Gleichheits-geschützt gegen Render-Schleifen.
  const [blockIds, setBlockIds] = useState<Record<string, string[]>>({})
  const melde = useCallback<MeldeFn>((block, ids) => {
    setBlockIds((s) => {
      const cur = s[block]
      if (cur && cur.length === ids.length && cur.every((v, i) => v === ids[i])) return s
      return { ...s, [block]: ids }
    })
  }, [])
  const sichtbar = useCallback((block: string) => {
    const ids = blockIds[block]
    // Kein Parkbares gemeldet (Lade-/Leerzustand oder noch nie geöffnet) → Block bleibt
    // (zeigt Chrome/Message). Sonst: verstecken, sobald ALLE gemeldeten IDs geparkt sind.
    return !ids || ids.length === 0 || !ids.every((id) => park.istGeparkt(id))
  }, [blockIds, park])

  if (basis.error) {
    // B8 (S15): Basis-Fetch-Fehler sichtbar machen — vorher stille Leere.
    return (
      <div className="p-3 sm:p-6 max-w-[1920px] mx-auto">
        <FehlerZustand text={basis.error} onRetry={basis.refresh} />
      </div>
    )
  }
  if (anlagenLoading || basis.loading) {
    // B8 (S15): Sicht-Skeleton in BlockShell-Form (5 Blöcke: ① offen + 4 zu) statt
    // Vollseiten-Spinner — kein Komplett-Sprung beim Erscheinen des Inhalts.
    return (
      <div className="p-3 sm:p-6 max-w-[1920px] mx-auto">
        <BlockStackSkeleton label="Lade Prognose-Daten…" zu={4} />
      </div>
    )
  }
  if (anlagen.length === 0 || !selectedAnlageId) {
    return (
      <div className="p-3 sm:p-6 max-w-[1920px] mx-auto">
        <AnlageLeer titel="Noch keine Anlage angelegt." />
      </div>
    )
  }

  // R5: das Filter-Jahr (Dispatcher-Steuerleiste) speist ①②③.
  const anlageId = selectedAnlageId
  const selectedYear: number | 'all' = basis.jahr === 'alle' ? 'all' : basis.jahr
  // R18-3a: ① ist ein Einzeljahr-Vergleich — bei „Alle Jahre" neuestes Jahr,
  // aber sichtbar gekennzeichnet (ZeitraumHinweis) statt still.
  const jahrFuerBlock = basis.jahr === 'alle' ? basis.jahre[0] : basis.jahr
  const zeigeMehrjahr = basis.jahr === 'alle' && basis.jahre.length > 1

  const bloecke: Block[] = [
    ...(sichtbar('pvgis') ? [{
      id: 'pvgis', title: 'Jahres-SOLL/IST gegen PVGIS', icon: Target, farbe: 'text-purple-500', defaultOpen: true,
      summary: 'PVGIS-Jahresprognose vs. IST + Monats-Detail · „Prognose speichern"',
      render: () => (
        <div className="space-y-4">
          {basis.jahr === 'alle' && jahrFuerBlock != null && (
            <ZeitraumHinweis text={`Filter „Alle Jahre“: der SOLL/IST-Vergleich gegen PVGIS ist ein Einzeljahr-Vergleich und zeigt das Jahr ${jahrFuerBlock}.`} />
          )}
          <BlockPvgis anlageId={anlageId} jahr={jahrFuerBlock} monatsdaten={basis.daten} melde={melde} />
        </div>
      ),
    }] : []),
    ...(sichtbar('pvstrings') ? [{
      id: 'pvstrings', title: 'SOLL/IST pro PV-String', icon: Sun, farbe: 'text-amber-500', defaultOpen: false,
      summary: 'String-Performance gegen PVGIS (KPIs · SOLL-IST · Monatsverlauf · Tabelle)',
      render: () => <BlockStrings anlageId={anlageId} selectedYear={selectedYear} jahre={basis.jahre} zeitraumLabel={basis.zeitraumLabel} melde={melde} />,
    }] : []),
    ...(sichtbar('mehrjahr') ? [{
      id: 'mehrjahr', title: 'Mehrjahres-Performance', icon: TrendingUp, farbe: 'text-blue-500', defaultOpen: false,
      summary: 'Performance-Ratio pro String über die Jahre (bei „Alle Jahre")',
      render: () => <BlockMehrjahr anlageId={anlageId} jahre={basis.jahre} aktiv={zeigeMehrjahr} melde={melde} />,
    }] : []),
    ...(sichtbar('sonnenangebot') ? [{
      id: 'sonnenangebot', title: 'Sonnenangebot', icon: Sun, farbe: 'text-amber-500', defaultOpen: false,
      summary: 'Globalstrahlung und Sonnenstunden je Monat — wie viel Sonne gab es überhaupt?',
      render: () => <BlockSonnenangebot zeilen={basis.gefiltert} melde={melde} />,
      renderTabelle: () => (
        <ChartDatenTabelle
          xLabel="Monat"
          xKey="monat"
          spalten={SONNENANGEBOT_SPALTEN}
          daten={baueSonnenangebot(basis.gefiltert)}
          csvDateiname={`sonnenangebot_${basis.zeitraumLabel}.csv`}
        />
      ),
    }] : []),
    ...(sichtbar('genauigkeit') ? [{
      id: 'genauigkeit', title: 'Prognosegüte', icon: GitCompareArrows, farbe: 'text-orange-500', defaultOpen: false,
      summary: 'Wie gut lag die Prognose? Tagesfehler, Schieflage und Treffer über die gemeinsamen Tage · Nutzen der Korrektur',
      umschalter: true,
      render: (_fokus: boolean, ansicht: BlockAnsicht = 'chart') => (
        <div className="space-y-4">
          {basis.jahr !== 'alle' && (
            <ZeitraumHinweis text="Der Jahr-Filter wirkt hier nicht — der Zeitraum der Prognosegüte (14/30/90 Tage) bezieht sich immer auf die jüngste Zeit." />
          )}
          <BlockGenauigkeit anlageId={anlageId} guete={guete} mitQuellenVergleich={mitQuellenVergleich} ansicht={ansicht} melde={melde} />
        </div>
      ),
    }] : []),
    // Die Karte ist das einzige Element des Blocks: geparkt ⇒ Block weg (ohne Meldung des Kinds, die Kennung steht fest).
    ...(!park.istGeparkt(SONNENBAHN_PARK_ID) ? [{
      id: 'sonnenbahn', title: SONNENBAHN_TITEL, icon: Sunrise, farbe: 'text-orange-500', defaultOpen: false,
      summary: 'Die Sonnenbahn mit Horizont und der Faktor, mit dem eedc jede Stunde von heute rechnet',
      umschalter: true,
      render: (_fokus: boolean, ansicht: BlockAnsicht = 'chart') => <BlockSonnenbahn anlageId={anlageId} ansicht={ansicht} />,
    }] : []),
    ...(mitQuellenVergleich && sichtbar('quellen-vergleich') ? [{
      id: 'quellen-vergleich', title: 'Quellen-Vergleich', icon: Scale, farbe: 'text-blue-500', defaultOpen: false,
      summary: 'Jede gezählte Quelle mit denselben Kennzahlen über ihre gemeinsamen Tage — nicht nach Rang',
      umschalter: true,
      render: (_fokus: boolean, ansicht: BlockAnsicht = 'chart') => <BlockQuellenVergleich guete={guete} ansicht={ansicht} melde={melde} />,
    }] : []),
    ...(sichtbar('fehlerkalender') ? [{
      id: 'fehlerkalender', title: 'Fehlerkalender', icon: CalendarDays, farbe: 'text-orange-500', defaultOpen: false,
      summary: 'Je Tag: lag die Prognose zu hoch, zu niedrig oder war sie ein Treffer?',
      render: () => (
        <div className="space-y-4">
          {basis.jahr !== 'alle' && (
            <ZeitraumHinweis text="Der Jahr-Filter wirkt hier nicht — der Zeitraum der Prognosegüte (14/30/90 Tage) bezieht sich immer auf die jüngste Zeit." />
          )}
          <BlockFehlerkalender anlageId={anlageId} guete={guete} melde={melde} />
        </div>
      ),
    }] : []),
    ...(sichtbar('guete-lagen') ? [{
      id: 'guete-lagen', title: 'Nach Wetterlage und Monat', icon: CloudSun, farbe: 'text-sky-500', defaultOpen: false,
      summary: 'Die Kennzahlen der Prognosegüte je Wetterlage und je Monat',
      render: () => (
        <div className="space-y-4">
          {basis.jahr !== 'alle' && (
            <ZeitraumHinweis text="Der Jahr-Filter wirkt hier nicht — der Zeitraum der Prognosegüte (14/30/90 Tage) bezieht sich immer auf die jüngste Zeit." />
          )}
          <BlockLagen anlageId={anlageId} guete={guete} melde={melde} />
        </div>
      ),
    }] : []),
    ...(sichtbar('staende') ? [{
      id: 'staende', title: 'Stände eines Tages', icon: ListOrdered, farbe: 'text-blue-400', defaultOpen: false,
      summary: 'Was jede Quelle zu jeder Stunde für den ganzen Tag erwartet hat — und was gemessen wurde',
      umschalter: true,
      render: (_fokus: boolean, ansicht: BlockAnsicht = 'chart') => (
        <div className="space-y-4">
          {basis.jahr !== 'alle' && (
            <ZeitraumHinweis text="Der Jahr-Filter wirkt hier nicht — die Stände gelten für den Tag, den du hier wählst." />
          )}
          <BlockStaende anlageId={anlageId} ansicht={ansicht} melde={melde} />
        </div>
      ),
    }] : []),
    ...(sichtbar('profil') ? [{
      id: 'profil', title: 'Tages-/Stundenprofil', icon: Clock, farbe: 'text-blue-400', defaultOpen: false,
      summary: 'Heute · Morgen · Übermorgen je Quelle · Stundenprofil-Chart · 24h-Vergleich · 7-Tage-Vergleich',
      render: () => (
        <div className="space-y-4">
          {basis.jahr !== 'alle' && (
            <ZeitraumHinweis text="Der Jahr-Filter wirkt hier nicht — Tages-/Stundenprofil zeigt immer die aktuellen Tage." />
          )}
          <BlockProfil anlageId={anlageId} melde={melde} />
        </div>
      ),
    }] : []),
  ]

  return (
    <div className="p-3 sm:p-6 max-w-[1920px] mx-auto space-y-4">
      <AuswertungKopf titel="Prognose" />
      <BlockShell
        key={`prog-${basis.jahr}`} persistKey={SICHT_KEY} bloecke={bloecke} sortierbar einreihen={EINREIHEN}
        fokusKopf={(fokusId: string) => (fokusId === 'quellen-vergleich' ? <GueteWahlGemeinsam vm={guete} /> : null)}
      />
      <ParkFuss />
    </div>
  )
}
