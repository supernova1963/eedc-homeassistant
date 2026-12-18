/**
 * CockpitTagV4 — die Einzeltag-Sicht der Cockpit-Zeit-Achse (IA-V4).
 *
 * 1:1-Muster von Cockpit/Monat, nur Granularität = Tag/Stunde:
 *  - Auswahl wie Monat: Desktop {@link TagesRail} (Zeitstrahl, Mini-PV-Balken,
 *    „heute"-Badge) + mobil schwebender {@link TagStepper} (Player). Responsive
 *    `hidden lg:block` / `lg:hidden` identisch zu Monat.
 *  - {@link TagHeader} = Pendant zu MonatHeader (Titel + Status-Badge + Reload +
 *    Quellen-Provenance).
 *  - `BlockShell` mit derselben Block-Reihe wie Monat: Kennzahlen → Energie-Bilanz
 *    → Stundenverlauf → Stundenwerte → Komponenten (Speicher/WP/E-Mob/BKW/Sonstiges)
 *    → Finanzen (über die GETEILTEN Monat-Bauer, period='tag').
 *
 * Datenpfade — kein neuer Endpoint:
 *  - KPI/Bilanz aus dem Tages-Werte-SoT `getTageWerte` (`TagWerte`, wie Monat-SoT,
 *    NICHT aus Stunden summiert). 90-Tage-Fenster liefert Tag + Vortag + Ø-Wochentag.
 *  - Stundenverlauf/Stundenwerte + Komponenten-Energie/WP-Counter aus `getStunden`.
 *  - Rail-/Stepper-Liste = letzte 90 Tage (Schnellauswahl); ALLE Tage mit Tageswerten
 *    (`verfuegbare-tage`, #448) erreichen die Stepper-Pfeile und die Datumsauswahl (ab dem
 *    genauen ältesten Tag) + „Zurücksetzen" auf den neuesten Tag. Das 90-Tage-`FENSTER`
 *    dient zugleich dem Ø-gleicher-Wochentag-Rückblick ab dem gewählten Tag.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Card, FehlerZustand } from '../components/ui'
import { AnlageLeer } from './OnboardingLeer'
import { BlockShell, BlockStackSkeleton, KpiStrip, type Block } from '../components/blocks'
import { ParkProvider, ParkFuss, Parkbar, usePark } from '../components/park'
import ZaehlerstaendeBlock, { useZaehlerstaende, zaehlerstaendeFuer, zaehlerParkIds } from '../components/zaehler/ZaehlerstaendeBlock'
import { useApiData, useScrollErhalt } from '../hooks'
import { swrCachePeek } from '../hooks/useApiData'
import { BLOCK_IDENTITAET, DEDIZIERTE_KATEGORIEN, fmtZahl, WT_LANG, heuteIso, verschiebeIsoTage } from '../lib'
import { TagVerlaufChart, TagWerteTabelle } from '../components/tag'
import { wpSplitSerien } from '../lib/erzeugerSpalten'
import { baueTagKpis, TagBilanz, type GleicheWochentagStats } from './TagBilanz'
import { tagBilanzParkIds } from './bilanzParkIds'
import { baueTagKomponentenUndFinanz } from './TagKomponenten'
import { TagesRail, type TagRailEintrag } from './TagesRail'
import TagLeerGrund from './TagLeerGrund'
import { TagStepper } from './TagStepper'
import { TagHeader } from './TagRahmen'
import { datumAusQuery } from './verlaufVergleich'
import { neuesterTagDerLeiste } from './sichtAuswahl'
import {
  energieProfilApi, type StundenWert, type SerieInfo, type TagWerte, type TagDetail,
} from '../api/energie_profil'

// ─── Datums-Helfer ───────────────────────────────────────────────────────────
// Alle über den SoT `lib/datum.ts` (F-5). Vorher baute diese Datei ihr eigenes
// `toISODate` auf `toISOString()` — das lieferte zwischen 00:00 und 02:00
// Ortszeit den Vortag, die Tagessicht öffnete also nachts auf gestern und
// „heute" war nur über den Stepper vorwärts erreichbar.
function heuteISO(): string { return heuteIso() }
function gesternISO(): string { return verschiebeIsoTage(heuteIso(), -1) }
function tagVerschieben(iso: string, tage: number): string { return verschiebeIsoTage(iso, tage) }
function vorTagen(iso: string, tage: number): string { return verschiebeIsoTage(iso, -tage) }
function wochentagOf(iso: string): number { return new Date(iso + 'T12:00:00').getDay() }

// (a) Gernot 2026-06-26: Picker/Liste (Rail) = letzte 90 Tage; ALLE verfügbaren
// Tage erreicht man über die Datumsauswahl (ab dem ältesten Tag aus `verfuegbare-tage`)
// und die Stepper-Pfeile (#448) + „Zurücksetzen". Dasselbe 90-Fenster dient dem Ø-gleicher-
// Wochentag-Rückblick ab dem gewählten Tag (das `tage-werte`-Backend deckelt 366 T).
const FENSTER_TAGE = 90

// L4 (Ladezeiten Stufe 1, 2.12.2026): Rail-Liste ([heute−90, heute]) und gewählter Tag ([datum−90, datum]) fragten beim
// Öffnen zwei fast gleiche 90-Tage-Fenster (je 0,3–0,5 s). Für datum = gestern/heute deckt [gestern−90, heute] beide:
// EIN Abruf, beide warten auf dasselbe Versprechen und lassen den einen Tag weg, den das gemeinsame Fenster ihrem eigenen
// voraushat (Rail: gestern−90; Tag gestern: heute; Tag heute: gestern−90) — sie zeigen dieselben Tage wie vorher
// (gemessen 2.12.2026 an beiden Mess-Datensätzen: herausgeschnittene Zeilen = Antwort des eigenen Fensters).
// Ein älterer Tag fragt sein eigenes Fenster wie bisher.
const offeneFenster = new Map<string, Promise<TagWerte[]>>()
function holeFenster(anlageId: number, von: string, bis: string): Promise<TagWerte[]> {
  const schluessel = `${anlageId}:${von}:${bis}`
  let p = offeneFenster.get(schluessel)
  if (!p) {
    p = energieProfilApi.getTageWerte(anlageId, von, bis)
    offeneFenster.set(schluessel, p)
    const weg = () => { offeneFenster.delete(schluessel) }
    p.then(weg, weg)
  }
  return p
}
function ohneTag(tw: TagWerte[], tag: string): TagWerte[] {
  return tw.filter((r) => r.datum !== tag)
}
/** Das gemeinsame Fenster von Rail und Tag — nur, wenn der gewählte Tag gestern oder heute ist. */
function gemeinsamesFenster(datum: string): { von: string; bis: string } | null {
  const heute = heuteISO()
  const gestern = gesternISO()
  return datum === heute || datum === gestern ? { von: vorTagen(gestern, FENSTER_TAGE), bis: heute } : null
}
/** `vorrat`: das gemeinsame Fenster, das die Leiste eben geholt hat (N-834: der erste Tages-Abruf wartet auf die Leiste
 *  und nimmt ihr Fenster, statt es ein zweites Mal zu fragen). */
function tagesFenster(anlageId: number, datum: string, vorrat?: TagWerte[] | null): Promise<TagWerte[]> {
  const g = gemeinsamesFenster(datum)
  if (!g) return energieProfilApi.getTageWerte(anlageId, vorTagen(datum, FENSTER_TAGE), datum)
  const fenster = vorrat ? Promise.resolve(vorrat) : holeFenster(anlageId, g.von, g.bis)
  return fenster.then((tw) => ohneTag(tw, datum === g.bis ? g.von : g.bis))
}

/** Ø über die gleichen Wochentage im Fenster — client-seitiges Mittel vorab-
 *  aggregierter Tageswerte (wie Monat `glMonStats`). */
function berechneWochentagStats(fenster: TagWerte[], datum: string): GleicheWochentagStats | null {
  const wt = wochentagOf(datum)
  const tage = fenster.filter((r) => r.datum !== datum && wochentagOf(r.datum) === wt)
  if (tage.length === 0) return null
  const avg = (vals: number[]) => (vals.length ? vals.reduce((s, v) => s + v, 0) / vals.length : null)
  const pick = (f: (r: TagWerte) => number | null | undefined) =>
    avg(tage.map(f).filter((v): v is number => v != null && v > 0))
  return {
    pv: pick((r) => r.erzeugung),
    ev: pick((r) => r.eigenverbrauch),
    direkt: pick((r) => r.direktverbrauch),
    einsp: pick((r) => r.einspeisung),
    netz: pick((r) => r.netzbezug),
    gesamt: pick((r) => r.gesamtverbrauch),
    autarkie: pick((r) => r.autarkie),
    count: tage.length,
  }
}

// persistKey-SoT der Sicht — geteilt von BlockShell (Block-Ebene) und ParkProvider
// (Element-Ebene); eigene LS-Prefixe (`eedc-bloecke:` vs. `eedc-park:`).
const SICHT_KEY = 'v4-cockpit-tag'

export default function CockpitTagV4(props: { anlageId: number | undefined }) {
  // ParkProvider umschließt den Body, damit `usePark` (Kennzahlen-Filter, ParkFuss)
  // im selben Baum greift — wie Cockpit/Monat (SLICE-1-Referenz).
  return (
    <ParkProvider persistKey={SICHT_KEY}>
      <CockpitTagInner {...props} />
    </ParkProvider>
  )
}

function CockpitTagInner({ anlageId }: { anlageId: number | undefined }) {
  const park = usePark()
  // B3-Drill-in: Verlauf-Balken der Monat-Sicht landet mit `?datum=YYYY-MM-DD` hier.
  // Beim Erst-Load dem Default (neuester Tag mit Daten) vorziehen; nur einmal am Mount
  // gelesen (Ref) — spätere Stepper-Wahl bleibt lokaler State, kein URL-Rückschreiben.
  const [searchParams] = useSearchParams()
  const initialDatum = useRef(datumAusQuery(searchParams)).current
  // N-834: kennt der Sicht-Cache der Leiste schon den neuesten Tag (Wechsel in laufender App), gilt er sofort.
  const railVorrat = useRef(
    swrCachePeek<{ neuesterMitDaten: string | null }>(`v4-tag-rail:${anlageId}`)?.neuesterMitDaten ?? null,
  ).current
  const [datum, setDatum] = useState(initialDatum ?? railVorrat ?? gesternISO())
  // R5-1: Default einmalig auf „neuester Tag mit Daten" — bei Drill-in-`?datum=`
  // aber schon gesetzt, dann NICHT umspringen (Ref startet true).
  const initialisiert = useRef(initialDatum != null || railVorrat != null)
  // N-834: die Tages-Abrufe warten, bis der Tag feststeht — sonst fragte die Sicht erst «gestern» (7 Abrufe) und nach
  // der Leiste denselben Satz für den neuesten Tag noch einmal (Ingress-Messung 4.12.2026: 13 statt 7 Abrufe).
  const [datumFest, setDatumFest] = useState(initialisiert.current)
  // Das Fenster, das die Leiste beim Entscheiden geholt hat — einmal vom ersten Tages-Abruf verbraucht.
  const railFenster = useRef<TagWerte[] | null>(null)

  // Rail-/Stepper-Liste = verfügbare Tage (letzte 90 Tage), einmal je Anlage —
  // wie Monat seine verfügbaren Monate lädt (selektion-unabhängig).
  // R18-2 (SWR): über den Sicht-Cache von useApiData — beim Tab-Wechsel steht die
  // Rail sofort, still revalidiert.
  const railQ = useApiData(
    async () => {
      const heute = heuteISO()
      const g = gemeinsamesFenster(heute)!
      const roh = await holeFenster(anlageId!, g.von, g.bis)
      const tw = ohneTag(roh, g.von)
      // HP-1: ein Tag ohne Wert bleibt «—» (`null`), keine 0.
      const entries: TagRailEintrag[] = tw.map((r) => ({ datum: r.datum, pv_kwh: r.erzeugung, heute: r.datum === heute }))
      if (!entries.some((e) => e.datum === heute)) entries.push({ datum: heute, pv_kwh: 0, heute: true })
      // Die Regel steht in `sichtAuswahl.ts` — das Backend hält denselben Tag nach jedem Start bereit (N-834 Nachtrag).
      const neuesterMitDaten = neuesterTagDerLeiste(roh, heute)
      return { entries, neuesterMitDaten, roh }
    },
    [anlageId],
    { enabled: !!anlageId, swrKey: `v4-tag-rail:${anlageId}` },
  )
  const railEntries = useMemo<TagRailEintrag[]>(() => railQ.data?.entries ?? [], [railQ.data])
  useEffect(() => {
    // R5-1 (Rainer): Default = neuester Tag MIT Daten (einheitlich mit Cockpit/
    // Monat+Jahr), NICHT fix „gestern" — sonst landet man auf einem leeren
    // Kalendertag, wenn die jüngsten Tagesdaten älter sind (Demo bis 23.06.;
    // bzw. verzögerte HA-Aggregation). Nur beim Erst-Load, nie über eine
    // bereits getroffene User-Wahl hinweg.
    // Liefert die Leiste keinen Tag (oder scheitert sie), gilt «gestern» wie bisher — die Sicht wartet nicht weiter.
    if (!railQ.data && !railQ.error) return
    if (!initialisiert.current && railQ.data?.neuesterMitDaten) {
      initialisiert.current = true
      railFenster.current = railQ.data.roh ?? null
      setDatum(railQ.data.neuesterMitDaten)
    }
    setDatumFest(true)
  }, [railQ.data, railQ.error])

  // #448: ALLE Tage mit Tageswerten (aufsteigend, `verfuegbare-tage`) — die Stepper-
  // Pfeile blättern damit auch vor der 90-Tage-Liste, und die Datumsauswahl beginnt am
  // genauen ältesten Tag (vorher der Erste des frühesten Monats). Lädt die Liste noch
  // oder scheitert der Abruf, gilt die 90-Tage-Liste wie bisher.
  const alleTageQ = useApiData(
    async () => (await energieProfilApi.getVerfuegbareTage(anlageId!)).tage,
    [anlageId],
    { enabled: !!anlageId, swrKey: `v4-tag-alle-tage:${anlageId}` },
  )
  const alleTage = alleTageQ.data ?? undefined
  const aeltesterTag = alleTage?.[0]

  // Tages-Daten (Stunden + Fenster + Detail) in einem Zug. keepPreviousData:
  // Tageswechsel aktualisiert in-place statt Skeleton (D12-1) — das frühere
  // `jeGeladen`-Gate steckt jetzt im Hook (loading nur ohne Vor-Daten); der
  // Wechsel Lücken-Tag → Lücken-Tag bleibt spinner-frei, weil das Wrapper-Objekt
  // auch bei `tag == null` gesetzt ist.
  const tagQ = useApiData(
    async () => {
      // tag-detail (snapshot-teuer) nur für den GEWÄHLTEN Tag; soft-fail, damit der
      // Rest auch ohne die Zusatzwerte lädt (Bauer lassen fehlende Felder weg).
      const vorratFenster = railFenster.current
      railFenster.current = null
      const [stundenAntwort, fenster, detail] = await Promise.all([
        energieProfilApi.getStunden(anlageId!, datum),
        tagesFenster(anlageId!, datum, vorratFenster),
        energieProfilApi.getTagDetail(anlageId!, datum).catch(() => null),
      ])
      const vortagISO = tagVerschieben(datum, -1)
      return {
        // Der Tag, zu dem diese Zahlen gehören. Die Nutzlast sagt es selbst —
        // die Sicht darf ihn nicht aus der Auswahl erraten, denn beim Blättern
        // steht die Auswahl schon auf dem neuen Tag, während hier noch die
        // Vordaten des alten liegen (`keepPreviousData`).
        datum,
        stunden: stundenAntwort.stunden,
        serien: stundenAntwort.serien,
        socZuletzt: stundenAntwort.soc_zuletzt_prozent ?? null,
        tagDetail: detail,
        tag: fenster.find((r) => r.datum === datum) ?? null,
        vortag: fenster.find((r) => r.datum === vortagISO) ?? null,
        wtStats: berechneWochentagStats(fenster, datum),
      }
    },
    [anlageId, datum],
    { enabled: !!anlageId && datumFest, swrKey: `v4-tag:${anlageId}:${datum}`, keepPreviousData: true }, /* de-de-allow: Cache-Key, keine Anzeige */
  )
  // Wärme/Klima-Verlauf je Stunde (Konzept §8, Bauschnitt 5) — eigene Route,
  // geladen NEBEN der Sicht wie im Monat: bleibt sie aus, fehlt nur der Verlauf,
  // nicht der ganze Wärmepumpen-Block (`tag-detail` wird mit `.catch` geladen).
  //
  // ⭐ **Dieselbe Regel wie für die Tages-Abfrage darüber** — beide halten ihre
  // Vordaten, und beide sagen in der Nutzlast, zu WELCHEM Tag sie gehören.
  //
  // ⛔ Hier stand bis 13.09.2026 „bewusst OHNE `keepPreviousData`", begründet
  // mit der Mischung aus zwei Tagen in einem Block. **Gemessen** (Probe
  // `CockpitTagEinTag.test.tsx`, DOM): Der Verzicht verhindert die Mischung
  // nicht, er dreht sie um. Sobald der Verlauf zuerst antwortet — er ist EIN
  // Abruf, die Tages-Abfrage ein `Promise.all` aus dreien —, stand der Verlauf
  // des NEUEN Tages unter den Kacheln des alten. Was die Mischung wirklich
  // ausschließt, ist die Paarung weiter unten: gezeigt wird ein Verlauf nur zu
  // SEINEN Kacheln.
  const wpVerlaufQ = useApiData(
    async () => ({ datum, verlauf: await energieProfilApi.getWaermeVerlaufStunden(anlageId!, datum) }),
    [anlageId, datum],
    { enabled: !!anlageId && datumFest, swrKey: `v4-tag-waermeverlauf:${anlageId}:${datum}`, keepPreviousData: true }, /* de-de-allow: Cache-Key, keine Anzeige */
  )
  // WK-16c: Verteilung & Verlauf — **dieselbe Bauform wie der Verlauf darüber**,
  // inklusive Paarung: gezeigt wird die Verteilung nur zu IHREN Kacheln (A3a).
  const wpVerteilungQ = useApiData(
    async () => ({
      datum,
      v: await energieProfilApi.getWaermeVerteilung(anlageId!, { sicht: 'tag', datum }),
    }),
    [anlageId, datum],
    { enabled: !!anlageId && datumFest, swrKey: `v4-tag-waermeverteilung:${anlageId}:${datum}`, keepPreviousData: true }, /* de-de-allow: Cache-Key, keine Anzeige */
  )
  // P-433-3 S3 (#432): Temperaturen je Wärmepumpe und Stunde — dieselbe Bauform und Paarung wie der Verlauf: eigene
  // Route, bleibt sie aus, fehlt nur das Temperatur-Diagramm.
  const wpTemperaturenQ = useApiData(
    async () => ({ datum, t: await energieProfilApi.getWaermeTemperaturenStunden(anlageId!, datum) }),
    [anlageId, datum],
    { enabled: !!anlageId && datumFest, swrKey: `v4-tag-waermetemperaturen:${anlageId}:${datum}`, keepPreviousData: true }, /* de-de-allow: Cache-Key, keine Anzeige */
  )
  const stunden = useMemo<StundenWert[]>(() => tagQ.data?.stunden ?? [], [tagQ.data])
  const serien = useMemo<SerieInfo[]>(() => tagQ.data?.serien ?? [], [tagQ.data]) // volle Serien (Komponenten-Klassifikation)
  // N-553: der jüngste gemessene Ladestand des Tages — eigene Größe, weil die
  // Stundenliste seither gepaart ist (s. `socTagWerte`).
  const socZuletzt: number | null = tagQ.data?.socZuletzt ?? null
  const tag: TagWerte | null = tagQ.data?.tag ?? null
  const tagDetail: TagDetail | null = tagQ.data?.tagDetail ?? null
  const vortag: TagWerte | null = tagQ.data?.vortag ?? null
  const wtStats: GleicheWochentagStats | null = tagQ.data?.wtStats ?? null
  // N-834: solange der Tag nicht feststeht, ist die Tages-Abfrage aus (`useApiData` meldet dann nicht «lädt») — ohne
  // Daten und ohne Fehler bleibt das Skelett stehen, sonst blitzte «keine Daten für diesen Tag» auf.
  const loading = tagQ.loading || (tagQ.data == null && tagQ.error == null)
  const reloading = tagQ.reloading
  const error = tagQ.data == null ? tagQ.error : null
  const laden = tagQ.refetch

  // ── Die Sicht zeigt EINEN Tag ───────────────────────────────────────────────
  // `datum` ist die **Auswahl** (Rail/Stepper, wirkt sofort), `angezeigterTag`
  // der Tag, zu dem die **Zahlen im Bild** gehören. Für die Dauer eines
  // Ladevorgangs fallen beide auseinander — die Vordaten bleiben stehen, damit
  // der Block-Stack nicht springt. Alles, was diese Zahlen beschriftet (Kopf,
  // Wochentag, Tabellen-Datum, Reparatur-Ziel), hängt deshalb am **angezeigten**
  // Tag; die Auswahl steht im Kopf als Lade-Marker daneben (Style-Guide A3:
  // `…` = in Berechnung). Vorher trug der Kopf die Auswahl über den Zahlen des
  // Vortages — dasselbe „zwei Tage in einer Anzeige" eine Ebene höher.
  const angezeigterTag = tagQ.data?.datum ?? datum
  const laedtTag = angezeigterTag !== datum ? datum : null
  // Ladezeiten Stufe 2: Auswahl der Sicht für «Stand HH:MM» (ein Schlüssel, keine Anzeige).
  const standAuswahl = [anlageId, datum].join(':')
  // **Paarung** — der Verlauf gehört zu DIESEN Kacheln, oder er wird nicht
  // gezeigt. Das ist die Klausel, die zwei Tage in einem Block ausschließt,
  // egal welche der beiden Abfragen zuerst antwortet.
  const wpVerlaufStunden = wpVerlaufQ.data?.datum === angezeigterTag ? wpVerlaufQ.data.verlauf : null
  const wpVerteilung = wpVerteilungQ.data?.datum === angezeigterTag ? wpVerteilungQ.data.v : null
  const wpTemperaturen = wpTemperaturenQ.data?.datum === angezeigterTag ? wpTemperaturenQ.data.t : null

  // B1: Scroll-Position beim Tageswechsel halten (siehe CockpitMonatV4).
  const rootRef = useRef<HTMLDivElement>(null)
  const merkeScroll = useScrollErhalt(rootRef, loading)
  const waehle = useCallback((d: string) => {
    initialisiert.current = true  // ab erster User-Wahl nicht mehr automatisch umspringen
    merkeScroll(); setDatum(d)
  }, [merkeScroll])

  // #377 — Verbrauchszähler dieses Tages. Eigener Abruf statt Anhängsel an die
  // Tages-Antwort: ein Zählerstand ist keine Energiegröße.
  //
  // Geholt wird für die **Auswahl** (der Abruf soll nicht auf die Tages-Werte
  // warten), gezeigt wird nur, was zum **angezeigten** Tag gehört: Der Hook hält
  // seine Vordaten, also stünden sonst die Stände des einen Tages unter den
  // Mengen eines anderen. Ohne Paarung ist `null` = „noch nichts geladen", und
  // der Block entfällt — die bestehende Bauform, kein neuer Ladezustand.
  const zaehlerQ = useZaehlerstaende(anlageId, 'tag', { datum, enabled: datumFest })
  const zaehlerstaende = zaehlerstaendeFuer(zaehlerQ, { zeitraum: 'tag', datum: angezeigterTag })

  const bloecke = useMemo<Block[]>(() => {
    const list: Block[] = []
    // Erzeuger-Serien (#350, Rainer): PV-Strings und Balkonkraftwerke mit eigenem
    // Sensor. Sie sind kategorie `pv` und fallen deshalb aus `extraSerien` heraus
    // — das ist richtig so: dort würden sie **zusätzlich** zur PV-Summe gestapelt
    // bzw. in die Gesamterzeugung addiert. Als eigene Prop schlüsseln sie die
    // vorhandene PV-Reihe auf, ohne die Bilanz zu berühren. `pv_gesamt` ist die
    // virtuelle Summenserie und bleibt draußen.
    const erzeugerSerien = serien.filter((s) => s.kategorie === 'pv' && s.typ !== 'virtual')
    // Extra-Serien (nicht-dedizierte) für Chart/Tabelle — wie IST-„Tagesdetail".
    const extraSerien = serien.filter((s) => !DEDIZIERTE_KATEGORIEN.has(s.kategorie))
    // Wärmepumpen-Serien je Funktion (WK-09 B1, Konzept Wärme/Klima §4 ⑤). Sie
    // sind Kategorie `waermepumpe` und fallen deshalb — wie die PV-Strings —
    // aus `extraSerien` heraus. ⛔ `DEDIZIERTE_KATEGORIEN` bleibt unangetastet:
    // dort stünden sie ZUSÄTZLICH zur `wp`-Fläche im Stapel, also dieselbe
    // Energie zweimal. Als eigene Prop ersetzen sie die Fläche.
    const wpSerien = wpSplitSerien(serien)
    const wochentag = WT_LANG[wochentagOf(angezeigterTag)]
    if (tag) {
      // Kennzahlen-Kacheln parkbar (SLICE 1): stabile parkId je Titel; geparkte
      // werden im Strip ausgeblendet, sind ALLE geparkt → Block-Hülle weglassen
      // (Monat-Referenz, Gernot-Abnahme 2026-06-25).
      const kpiItems = baueTagKpis(tag, vortag, tagDetail?.soll_pv_kwh, {
        kwh: tagDetail?.speicher_ladung_netz_kwh,
        preis_cent: tagDetail?.speicher_effektiver_ladepreis_cent,
        kosten_euro: tagDetail?.speicher_ladung_netz_kosten_euro,
      }, tagDetail?.netzbezug_preis_cent, tagDetail?.netzbezug_preis_herkunft, tagDetail?.soll_erreichung_prozent).map((k) => ({
        ...k,
        parkId: `kpi:${k.title.toLowerCase().replace(/[^a-z0-9]+/gi, '-')}`,
      }))
      const sichtbareKpi = kpiItems.filter((k) => !park.istGeparkt(k.parkId))
      if (sichtbareKpi.length > 0) {
        list.push({
          id: 'kpi', title: 'Kennzahlen', ...BLOCK_IDENTITAET.kennzahlen,
          summary: `${fmtZahl(tag.erzeugung, 0)} kWh PV · ${tag.autarkie != null ? fmtZahl(tag.autarkie, 0) : '—'} % Autarkie`,
          defaultOpen: true,
          render: () => <KpiStrip kpis={sichtbareKpi} />,
        })
      }
      // Bilanz-Block: jede Teil-Anzeige einzeln parkbar (in TagBilanz); Block entfällt
      // erst, wenn ALLE geparkt sind (Speicher-Muster `alleGeparkt`).
      if (!tagBilanzParkIds(tag).every((id) => park.istGeparkt(id))) list.push({
        id: 'bilanz', title: 'Energie-Bilanz', ...BLOCK_IDENTITAET.energieBilanz,
        summary: `IST / Vortag${wtStats ? ` / Ø ${wochentag}` : ''}`,
        defaultOpen: false,
        render: () => <TagBilanz t={tag} vt={vortag} wtStats={wtStats} wochentagName={wochentag} />,
      })
    } else {
      // D11-2: Tag ohne Daten (z. B. Lücken-Tag) — denselben `kpi`-Block mit Hinweis
      // rendern statt die Block-Liste leeren. So bleibt im Vollbild der Block (gleiche
      // ID) stehen, statt dass BlockShell unmountet und das Vollbild abrupt wegbricht.
      // F-2: der Hinweis nennt seit v4.0.10 den GRUND (aus dem Backend) und stellt den
      // Reparatur-Knopf daneben — aber nur, wo er wirkt. Das ist die Stelle, die ein
      // Anwender bei einem leeren Tag sieht; die Card weiter unten greift erst, wenn
      // die Block-Liste ganz leer ist (alles geparkt).
      list.push({
        id: 'kpi', title: 'Kennzahlen', ...BLOCK_IDENTITAET.kennzahlen,
        summary: 'keine Daten für diesen Tag', defaultOpen: true,
        render: () => (
          <TagLeerGrund anlageId={anlageId!} datum={angezeigterTag} onRepariert={laden} />
        ),
      })
    }
    if (stunden.length > 0) {
      if (!park.istGeparkt('el:stundenverlauf')) list.push({
        id: 'verlauf', title: 'Stundenverlauf', ...BLOCK_IDENTITAET.verlauf,
        summary: 'Stundenmittel: Quellen ▲ / Senken ▼',
        defaultOpen: false,
        render: () => <Parkbar id="el:stundenverlauf" titel="Stundenverlauf"><TagVerlaufChart daten={stunden} extraSerien={extraSerien} erzeugerSerien={erzeugerSerien} wpSerien={wpSerien} /></Parkbar>,
      })
      if (!park.istGeparkt('el:stundenwerte')) list.push({
        id: 'stundenwerte', title: 'Stundenwerte', ...BLOCK_IDENTITAET.werte,
        summary: 'Stundenwerte in kW · Σ-Zeile = kWh/Tag',
        defaultOpen: false,
        render: () => <Parkbar id="el:stundenwerte" titel="Stundenwerte"><TagWerteTabelle daten={stunden} extraSerien={extraSerien} erzeugerSerien={erzeugerSerien} datum={angezeigterTag} gesamtverbrauchTag={tag ? tag.gesamtverbrauch : undefined} verworfen={tag?.verworfen} /></Parkbar>,
      })
    }
    // Komponenten-Detailblöcke (aktiv-gegated) + Finanz-Teaser — dieselben Bauer
    // wie Cockpit/Monat (period='tag'). `tagDetail` füttert die tagesgenauen
    // Zusatzwerte (WP-Strom-Split, Speicher-Netzladung/Ladepreis).
    if (tag) list.push(...baueTagKomponentenUndFinanz(tag, stunden, serien, park, tagDetail, wpVerlaufStunden, wpVerteilung, socZuletzt,
      wpTemperaturen))
    // #377: nur wenn wirklich ein Zähler gepflegt IST — ein leerer Block wäre
    // eine Anzeige über eine Funktion, die dieser Anwender nicht benutzt.
    if (zaehlerstaende && zaehlerstaende.length > 0 && !zaehlerParkIds(zaehlerstaende).every((id) => park.istGeparkt(id))) list.push({
      id: 'zaehlerstaende', title: 'Zählerstände', ...BLOCK_IDENTITAET.zaehlerstaende,
      summary: 'erfasst, nicht bewertet',
      defaultOpen: false,
      render: () => (
        <ZaehlerstaendeBlock staende={zaehlerstaende} zeitraum="tag" />
      ),
    })
    return list
  }, [tag, vortag, wtStats, stunden, serien, angezeigterTag, tagDetail, park, anlageId, laden, zaehlerstaende, wpVerlaufStunden, wpVerteilung, socZuletzt, wpTemperaturen])

  if (!anlageId) {
    return (
      <div className="p-3 sm:p-6 max-w-[1920px] mx-auto">
        <AnlageLeer titel="Noch keine Anlage gewählt." />
      </div>
    )
  }

  // Der Badge „heute/abgeschlossen" beschreibt die Zahlen im Bild, nicht die
  // Auswahl — sonst stünde „heute" über den Zahlen von gestern.
  const istHeute = angezeigterTag >= heuteISO()

  return (
    <div ref={rootRef} className="p-3 sm:p-6 max-w-[1920px] mx-auto">
      {/* Mobil: schwebender Player-Stepper — direktes Kind der voll-hohen Wurzel
          (NICHT in der kurzen Rail-Spalte), damit `sticky` beim Scrollen hält. */}
      <TagStepper entries={railEntries} datum={datum} onSelect={waehle} alleTage={alleTage} />

      <div className="lg:flex lg:gap-6">
        {/* Desktop: Rail-Sidebar (links) */}
        <div className="hidden lg:block lg:w-52 lg:shrink-0">
          <TagesRail entries={railEntries} datum={datum} onSelect={waehle} aeltesterTag={aeltesterTag} />
        </div>

        <div className="flex-1 min-w-0 space-y-4">
          <TagHeader datum={angezeigterTag} laedtTag={laedtTag} laufend={istHeute} tag={tag} onReload={laden} reloading={reloading} standAuswahl={standAuswahl} />

          {/* Päckchen CC: `tag-detail` wird mit `.catch` geladen — fehlt es bei vorhandener Tag-Zeile, fehlen Speicher-Bilanz,
              Wirkungsverluste und E-Mobilität im Hub. Das sagt die Sicht, statt still leere Blöcke zu zeigen. */}
          {!error && !loading && tag && !tagDetail && (
            <p className="text-xs text-amber-700 dark:text-amber-400">
              Tagesdetail nicht geladen — Speicher und E-Mobilität ohne Werte. Neu laden über den Knopf im Kopf.
            </p>
          )}

          {error ? (
            // B8-Fehler-Baustein (S15): refetch räumt error ab + refetcht alle Quellen.
            <FehlerZustand text={error} onRetry={laden} />
          ) : loading ? (
            // Skeleton NUR beim allerersten Load (noch nie geladen): der SWR-Hook
            // setzt loading nur ohne Vor-Daten (keepPreviousData, R18-2). Beim
            // Tageswechsel bleibt der Block-Stack stehen und aktualisiert sich
            // in-place → kein Hochspringen, kein „Aufblitzen" (detLAN T2, D12-1);
            // Lücke→Lücke bleibt spinner-frei (Wrapper-Objekt ≠ null). Kein `key={datum}`.
            <BlockStackSkeleton label="Lade Tag…" />
          ) : bloecke.length === 0 ? (
            // Hierher kommt man NUR mit Werten in der Hand: der Zweig „Tag ohne
            // Daten" pusht immer den Kennzahlen-Block (mit Grund, s. `bloecke`).
            // Leer ist die Liste erst, wenn alles geparkt ist — „keine Daten"
            // wäre dort das Gegenteil der Lage (F-2, gemessen 2026-08-06).
            <Card><p className="text-sm text-gray-500 dark:text-gray-400">Keine sichtbaren Anzeigen — alle Elemente dieses Tages sind geparkt. Über „Geparkt" unten kommen sie zurück.</p></Card>
          ) : (
            <BlockShell
              persistKey={SICHT_KEY}
              bloecke={bloecke}
              sortierbar
              /* D10-2: im Vollbild läuft die Tages-Nav oben mit (auf jeder Breite). */
              fokusKopf={
                <TagStepper entries={railEntries} datum={datum} onSelect={waehle} alleTage={alleTage} immerSichtbar />
              }
            />
          )}

          {/* Element-Park-Fuß (SLICE 1): Hinweiszeile + „Geparkt (n)". Inert leer,
              bis etwas geparkt ist; rendert nichts ohne ParkProvider. */}
          <ParkFuss bereit={!loading} />
        </div>
      </div>
    </div>
  )
}
