/**
 * MonatBilanz — KPI-Strip-Bauer + Energie-Bilanz-Block der Cockpit/Monat-Sicht
 * (IA v4 E3 Slice 2c).
 *
 * - {@link baueMonatKpis}: der D1-Strip (5 Energie-Cards + Netto-Ertrag €, B3),
 *   Vormonat in der Zweitzeile, SOLL-Annotation am PV-KPI (O2 Teil 1).
 * - {@link MonatBilanz}: IST/Vormonat/Vorjahr/Ø-Monat-Vergleichstabelle (B10) +
 *   schlanker SOLL/IST-Fortschrittsblock (PVGIS, O2 Teil 2) + PV-Verteilungs-
 *   Balken (EV/Einspeisung) wie im IST. O3-Revision (2026-06-18): die Balken
 *   bleiben hier — die ursprüngliche Wegnahme in die Fluss-Linse war unnötig
 *   (keine Notwendigkeit, vertraute IST-Anzeige erhalten). Die Fluss-Linse zeigt
 *   die Aufteilung zusätzlich im Chart, ist aber nicht ihr einziger Ort.
 *
 * Quellen verhaltensgleich zum Donor `pages/MonatsabschlussView.tsx`: IST + Vorjahr
 * + SOLL aus `aktuellerMonatApi.getData`, Vormonat + Ø-Monat aus der Monatsreihe
 * (`monatsdatenApi.listAggregiert`).
 */
import { Gauge } from 'lucide-react'
import { fmtCalc } from '../components/ui'
import { angezeigtesDelta } from '../lib/werte'
import { Table, TableHead, TableBody } from '../components/ui/Table'
import { ZELLE, KOPF_ZELLE } from '../components/ui/tabelleMasse'
import { SimpleTooltip } from '../components/ui/FormelTooltip'
import { wandlungsverlusteUnterzeile, type Unterzeile } from '../lib/wandlungsverluste'
import { VerteilungsBalken, GeraeteHinweis, GrundlastSollIstKachel, MonatsprognoseKachel, HerkunftZeile } from '../components/blocks'
import { unvollstaendigHerkunft } from '../lib/prognoseHinweise'
import { zeigeMonatsprognose } from '../lib/sollErfuellung'
import { Parkbar } from '../components/park'
import { DATENROLLE, NETZLADUNG_AUS_TAGEN, NETZLADUNG_PREIS_HERKUNFT, VERGLEICH_BADGE, evWpTarifText, grundgebuehrAufteilungText, istGemeinsamerZaehler, netzbezugAnteileBerechnung } from '../lib'
import { KOMPONENTEN_FARBEN } from '../lib/colors'
// R3b S7/A5: Datenrollen-Icons aus der SoT-Map (eine Datenrolle = ein Icon).
import { DATENROLLEN_ICONS } from '../lib/komponentenStyle'
import { sollErfuellungProzent, sollFensterText } from '../lib/sollErfuellung'
import { berechnungAus, ergebnisMitLuecken, ergebnisZeile, fehlendHinweis } from '../lib/ergebnisHerleitung'
import type { KpiStripItem } from '../components/blocks'
import type { AktuellerMonatResponse } from '../api/aktuellerMonat'
import type { AggregierteMonatsdaten } from '../api/monatsdaten'
import { pvErzeugerNamen } from './bilanzParkIds'

export interface GleicheMonatStats {
  pv: number | null
  ev: number | null
  direkt: number | null
  einsp: number | null
  netz: number | null
  gesamt: number | null
  autarkie: number | null
  count: number
}

const fmt = (v: number | null | undefined, dec = 0) => fmtCalc(v, dec, '—')

/** D1-Strip: 5 Energie + Netto-Ertrag €. Vormonat in der Zweitzeile, SOLL am PV.
 *  `prAvg` (Monats-Ø der Performance Ratio, aus `getMonat.performance_ratio_avg`,
 *  M1-Wiederherstellung 2026-07-19): eine zusätzliche neutrale Kachel, nur wenn
 *  gesetzt — die Datenquelle ist die Auswertung, nicht das Monats-Aggregat, daher
 *  als eigener Parameter durchgereicht statt aus `d` gelesen. `prTage` ist die
 *  Grundgesamtheit dieses Ø (dieselbe Antwort, `performance_ratio_tage`). */
export function baueMonatKpis(
  d: AktuellerMonatResponse,
  vm: AggregierteMonatsdaten | null,
  prAvg?: number | null,
  prTage?: number | null,
): KpiStripItem[] {
  // N-69: im laufenden Monat trägt `soll_pv_kwh` nur die abgelaufenen Tage. Die
  // Zweitzeile ist `truncate` und fasst keine Fensterangabe mehr — die steht
  // deshalb im Tooltip und in der Block-Kopfzeile (dieselbe Arbeitsteilung wie
  // bei den Vergleichsfenstern, P-12/N-65).
  const sollPct = sollErfuellungProzent(d)
  const pvSoll = sollPct != null
    ? `SOLL ${fmt(d.soll_pv_kwh)} kWh · ${fmt(sollPct)} %`
    : vm ? `VM: ${fmt(vm.pv_erzeugung_kwh)} kWh` : undefined
  const sollFenster = sollFensterText(d)

  // Netto-Ertrag und Monatsergebnis kommen samt Herleitung aus der Ergebnis-Leiter des Backends
  // (`core/berechnungen/ergebnis.py`, 03.10.2026). Bis dahin bildete diese Datei das Monatsergebnis selbst
  // (`Gesamt-Nettoertrag − Betriebskosten + Sonstiges`) und der Tooltip setzte ein Sammelfeld ein, in dem die
  // Stromrechnung unsichtbar steckte (N-600, #398). Hier wird nur noch gelesen und formatiert.
  const herl = d.ergebnis_herleitung
  const monatsergebnis = d.ergebnis_euro ?? null

  // N-472: Warum eine Kachel leer bleibt. Der **Satz kommt aus der Antwort**
  // (`core/monatswert_grund.py`) — hier wird nur der Slot bedient, den die
  // Kachel dafür schon hat: `hinweis` ist wörtlich der „Voraussetzungs-Hinweis
  // bei fehlendem Wert", und WK-16ab hat an der JAZ-Kachel dieselbe Wahl
  // getroffen. Ein rohes `title` daneben wäre eine zweite Bauform.
  //
  // ⚠ Der **Zeitraum**-Vorbehalt („misst erst ab dem 14.") steht NICHT hier,
  // sondern in der Provenanz-Zeile über dem Strip (`ProvenanzQuellen`, seit
  // #360 mit genau dieser Beschriftung aus `abdeckung_von`/`abdeckung_bis`).
  // Zwei Träger für dieselbe Aussage wären Regel-0a-widrig.
  const grund = (feld: string) => d.datenlage_gruende?.[feld]
  // HP-1: am «—» eines abgeschlossenen Monats das Symbol «siehe Daten-Checker», wenn ein Befund den Monat nennt — Code,
  // Schwere und Zeile aus der Antwort (`daten_checker/zaehler_ohne_monatswert.py::MonatsDeckung.verweis`); sonst nichts.
  const verweis = (feld: string) => d.datenlage_verweise?.[feld]

  return [
    {
      title: 'PV-Erzeugung', value: fmt(d.pv_erzeugung_kwh), unit: 'kWh', color: 'yellow', icon: DATENROLLEN_ICONS.pv,
      subtitle: pvSoll,
      hinweis: grund('pv_erzeugung_kwh'),
      verweis: verweis('pv_erzeugung_kwh'),
      formel: sollPct != null ? 'PV-Ertrag ÷ PVGIS-SOLL × 100' : undefined,
      berechnung: sollPct != null
        ? `${fmt(d.pv_erzeugung_kwh)} ÷ ${fmt(d.soll_pv_kwh)} kWh${sollFenster ? ` (${sollFenster})` : ''}`
        : undefined,
      ergebnis: sollPct != null ? `= ${fmtCalc(sollPct, 1)} %` : undefined,
    },
    {
      title: 'Autarkie', value: fmt(d.autarkie_prozent), unit: '%', color: 'green', icon: DATENROLLEN_ICONS.autarkie,
      subtitle: vm ? `VM: ${fmt(vm.autarkie_prozent)} %` : undefined,
      formel: 'Eigenverbrauch ÷ Gesamtverbrauch × 100',
      berechnung: d.eigenverbrauch_kwh != null && d.gesamtverbrauch_kwh != null
        ? `${fmt(d.eigenverbrauch_kwh)} ÷ ${fmt(d.gesamtverbrauch_kwh)} kWh` : undefined,
      ergebnis: d.autarkie_prozent != null ? `= ${fmtCalc(d.autarkie_prozent, 1)} %` : undefined,
    },
    {
      title: 'Eigenverbrauch', value: fmt(d.eigenverbrauch_kwh), unit: 'kWh', color: 'purple', icon: DATENROLLEN_ICONS.eigenverbrauch,
      subtitle: `EV-Quote ${fmt(d.eigenverbrauch_quote_prozent)} %${vm ? ` · VM: ${fmt(vm.eigenverbrauch_kwh)} kWh` : ''}`,
    },
    {
      title: 'Einspeisung', value: fmt(d.einspeisung_kwh), unit: 'kWh', color: 'green', icon: DATENROLLEN_ICONS.einspeisung,
      subtitle: vm ? `VM: ${fmt(vm.einspeisung_kwh)} kWh` : undefined,
      hinweis: grund('einspeisung_kwh'),
      verweis: verweis('einspeisung_kwh'),
    },
    {
      title: 'Netzbezug', value: fmt(d.netzbezug_kwh), unit: 'kWh', color: 'red', icon: DATENROLLEN_ICONS.netzbezug,
      subtitle: vm ? `VM: ${fmt(vm.netzbezug_kwh)} kWh` : undefined,
      hinweis: grund('netzbezug_kwh'),
      verweis: verweis('netzbezug_kwh'),
    },
    {
      title: 'Netto-Ertrag', value: fmtCalc(d.netto_ertrag_euro, 2, '—'), unit: '€', color: 'blue', icon: DATENROLLEN_ICONS.nettoErtrag,
      subtitle: 'vor Betriebskosten',
      // A6: Formel und Summanden aus DERSELBEN Rechnung, die den Wert daneben trägt (Stufe 1 der Leiter —
      // mit BKW-Rest, Erlös eigener Satz, Sonstigem und USt-Anteil, sobald sie etwas beitragen). Ohne Wert keine
      // Rechnung: neben „—" steht nichts.
      formel: herl?.netto_ertrag.formel ?? 'Einspeise-Erlös + Eigenverbrauchs-Ersparnis',
      berechnung: d.netto_ertrag_euro != null ? berechnungAus(herl?.netto_ertrag) : undefined,
      // N-770: der PV-Anteil der Wärmepumpe steckt zum WP-Tarif in der Eigenverbrauchs-Ersparnis — der Zusatz sagt es.
      ergebnis: herl?.netto_ertrag.ergebnis_euro != null
        ? `${ergebnisZeile(d.netto_ertrag_euro) ?? ''}${evWpTarifText(d.ev_ersparnis_wp_tarif_kwh, d.ev_ersparnis_wp_tarif_cent, k => fmtCalc(k, 1), c => fmtCalc(c, 1))}`
        : undefined,
    },
    {
      title: 'Monatsergebnis',
      value: fmtCalc(monatsergebnis, 2, '—'), unit: '€',
      color: monatsergebnis != null && monatsergebnis < 0 ? 'red' : 'green', icon: DATENROLLEN_ICONS.ergebnis,
      // „nach Stromrechnung und Betriebskosten" (37 Zeichen) passt nicht in die Zweitzeile (`truncate`, rund 22
      // Zeichen, gemessen 02.08. an `JahrBilanz`) — die Stromrechnung steht dafür als eigener Summand im Tooltip.
      subtitle: 'nach Betriebskosten',
      // Ohne Wert keine Formel, dafür der Grund (`hinweis` wirkt im KPICard nur ohne `formel`): fehlt eine
      // Pflichtgröße (Stromrechnung), gibt es kein Ergebnis — dieselbe Regel für Monat, Vorjahr und Jahr (E5/E10).
      formel: monatsergebnis != null ? (herl?.ergebnis.formel ?? 'Netto-Ertrag − Stromrechnung − Betriebskosten') : undefined,
      // A6/N-600: jeder Summand einzeln — Einspeise-Erlös, EV-Ersparnis, Stromrechnung, Betriebskosten; WP und
      // E-Mobilität nur, wenn sie etwas beitragen (Zuschnitt Gernot 02.10.). Der Zwischenstand vor den
      // Betriebskosten steht IN der Zeile — er hat im UI keinen eigenen Namen (G4).
      berechnung: monatsergebnis != null
        ? berechnungAus(herl?.ergebnis, {
          vorFeld: 'betriebskosten_anteilig_euro', wert: d.ergebnis_vor_betriebskosten_euro, label: 'vor Betriebskosten',
        })
        : undefined,
      ergebnis: ergebnisMitLuecken(monatsergebnis, d.fehlende_posten),
      hinweis: monatsergebnis == null ? fehlendHinweis(d.fehlende_posten) : undefined,
    },
    // Performance Ratio Ø des Monats (M1-Wiederherstellung) — neutrale Kachel, nur
    // wenn ableitbar. Physikalische Kennzahl (keine Datenrolle) → raw Gauge-Icon
    // wie die Komponenten-KPIs (Battery/Power/Clock in KomponentenSektionen).
    ...(prAvg != null
      ? [{
          title: 'Performance Ratio', value: fmtCalc(prAvg, 2, '—'), color: 'gray' as const, icon: Gauge,
          subtitle: 'Monats-Ø',
          // N-384: „Einstrahlung" allein war mehrdeutig — gerechnet wird gegen die
          // MODULEBENEN-Einstrahlung (GTI), nicht gegen die horizontale. Hier steht
          // bewusst KEINE eigene Einstrahlungszahl: der Monats-Ø mittelt Tages-PRs,
          // er teilt nicht selbst. Die Zahl steht in Cockpit → Tag.
          formel: 'Ø der täglichen Performance Ratio (Ertrag ÷ Einstrahlung auf die Modulfläche × kWp)',
          // A6: ein Ø ohne genannte Grundgesamtheit ist keine Auskunft. Die Zahl
          // ist der Nenner, mit dem der Layer gemittelt hat (`performance_ratio_tage`
          // = `len(pr_werte)`) — NICHT `tage_mit_daten`, das zählt Tage mit
          // irgendwelchen Daten und stünde neben einer anderen Rechnung.
          berechnung: prTage != null && prTage > 0
            ? `Ø aus ${prTage} ${prTage === 1 ? 'Tag' : 'Tagen'} mit Einstrahlungsdaten`
            : undefined,
        }]
      : []),
    ...baueNetzKostenKpis(d),
  ]
}

/** R15-1 (Rainer-PN #88625): Kosten-Kacheln „Batterieladung Netz" +
 *  „Durchschnittspreis Netz" — Stromkosten der Periode sichtbar machen.
 *  Gate ist „Komponente vorhanden", nicht „Wert > 0": eine Netzladung von
 *  0 kWh ist eine Aussage und bleibt sichtbar (Rainer-PN 2026-07-25), ein
 *  fehlender Speicher blendet die Kachel aus. Geteilt von Monat + Jahr
 *  (Jahres-Aggregat hat denselben Shape). */
/** Woher der Ø-Preis stammt — als Satz über der Rechnung (#412).
 *
 *  ⚠ Die Reihenfolge folgt der Kaskade im Backend
 *  (`strompreis_aggregator.aufgeloester_monatspreis`); ein unbekannter Wert
 *  fällt auf den neutralen Text, statt eine Herkunft zu behaupten.
 */
function preisFormel(d: AktuellerMonatResponse): string {
  // N-770/N-771 E4: mit gemessenem Netzbezug zum WP-/Wallbox-Tarif trägt der Rest den Haushaltspreis, jeder Anteil den
  // Preis seines Komponenten-Tarifs — die Kopfzahl bleibt der Haushaltspreis (Untertitel sagt es, der Client rechnet nichts).
  // F12 (E6): beim gemeinsamen Zähler für Wärmepumpe und Wallbox nennt der Untertitel diesen Zähler.
  const gemeinsam = (d.netzbezug_anteile ?? []).some((a) => istGemeinsamerZaehler(a.verwendung))
  const kosten = gemeinsam
    ? ' · Kosten = (Netzbezug − Netzbezug zum gemeinsamen WP-/Wallbox-Tarif) × Haushaltspreis + Netzbezug zum gemeinsamen WP-/Wallbox-Tarif × dessen Preis, ohne Grundpreis'
    : d.netzbezug_anteile && d.netzbezug_anteile.length > 0
    ? ' · Kosten = (Netzbezug − Netzbezug zum Komponenten-Tarif) × Haushaltspreis + Netzbezug zum Komponenten-Tarif × dessen Preis, ohne Grundpreis'
    : ' · Kosten = Netzbezug × Ø-Preis, ohne Grundpreis'
  switch (d.netzbezug_preis_herkunft) {
    case 'gepflegt':
      return 'Dein abgerechneter Ø-Preis aus dem Monatsabschluss' + kosten
    case 'gemessen': {
      // Die Abdeckung gehört dazu: Im laufenden Monat ist sie zwangsläufig
      // klein, und ein Ø aus wenigen Stunden sagt weniger als einer aus allen.
      const a = d.netzbezug_preis_abdeckung
      const anteil = a != null ? ` (${fmtCalc(a * 100, 0)} % der Monatsstunden)` : ''
      return `Ø deiner gemessenen Stundenpreise, verbrauchsgewichtet${anteil}` + kosten
    }
    case 'zeitfenster':
      return 'Ø aus deinem Zeittarif (HT/NT), über den Netzbezug gewichtet' + kosten
    case 'stamm':
      return 'Arbeitspreis aus dem Strompreis-Tarif' + kosten
    case 'vorbelegung':
      // N-712: kein Tarif zum Stichtag (vor dem ersten Tarif) — der Monat rechnet mit der Vorbelegung wie die
      // Monats-Fakten, und die Formel sagt es, statt einen Tarif zu behaupten (P4).
      return 'Kein Strompreis-Tarif für diesen Zeitraum hinterlegt — gerechnet mit der Vorbelegung' + kosten
    case 'gemischt':
      // N-655: nur im Jahr — die Faltung (`ergebnis.py::falte_zeitraum`) nennt die Herkunft ihrer Preiswahl;
      // stammen die Monate aus verschiedenen Stufen, sagt der Satz das statt eine einzige zu behaupten.
      // N-680: seit die Faltung je Monat den Kaskaden-Preis nimmt, gehört die gemessene Stufe in die Aufzählung.
      return 'Ø über die Monate — je Monat abgerechneter Ø, gemessene Stundenpreise, Zeittarif (HT/NT), Tarif-Arbeitspreis oder ohne Tarif die Vorbelegung, über den Netzbezug gewichtet' + kosten
    default:
      return d.netzbezug_durchschnittspreis_cent != null
        ? 'Ø-Bezugspreis (dynamischer Tarif, verbrauchsgewichtet)' + kosten
        : 'Arbeitspreis aus dem Strompreis-Tarif' + kosten
  }
}

export function baueNetzKostenKpis(d: AktuellerMonatResponse): KpiStripItem[] {
  const kpis: KpiStripItem[] = []
  if (d.speicher_ladung_netz_kwh != null) {
    kpis.push({
      // R16-A (Rainer #164): Ø-Ladepreis als Hauptwert, darunter kWh + Kosten —
      // parallel zur Nachbarkachel „Durchschnittspreis Netz".
      title: 'Batterieladung Netz',
      value: fmtCalc(d.speicher_ladung_netz_preis_cent, 1, '—'), unit: 'ct/kWh',
      color: 'red', icon: DATENROLLEN_ICONS.netzladungKosten,
      subtitle: `${fmt(d.speicher_ladung_netz_kwh)} kWh · ${fmtCalc(d.speicher_ladung_netz_kosten_euro, 2, '—')} €`,
      // Die Herkunft steht in der Herleitung, weil die Kachel drei verschiedene
      // Preise zeigen kann. Bis v4.0.4 behauptete sie pauschal „aus der
      // Strompreis-Mitschrift" — auch dort, wo gar keine Mitschrift beteiligt
      // war (Forum simon42 #89667/56, MartyBr). Ein Etikett, das die Quelle
      // falsch benennt, ist schlimmer als keines.
      formel: `Ø-Ladepreis der Netzladung (${NETZLADUNG_PREIS_HERKUNFT[d.speicher_ladung_netz_preis_quelle ?? ''] ?? 'Herkunft unbekannt'}) · Kosten = Netzladung × Ladepreis`
        // #427: im laufenden Monat ohne Abschluss kommt die Menge aus den Tagen — die Kachel sagt es.
        + (d.speicher_ladung_netz_herkunft === 'tageswerte' ? ` · ${NETZLADUNG_AUS_TAGEN}` : ''),
      // Ohne Ladepreis (u. a. bei 0 kWh Netzladung) bleibt die Herleitung leer —
      // „0 kWh × — ct/kWh" wäre keine Rechnung, sondern Rauschen.
      berechnung: d.speicher_ladung_netz_preis_cent != null
        ? `${fmt(d.speicher_ladung_netz_kwh)} kWh × ${fmtCalc(d.speicher_ladung_netz_preis_cent, 1)} ct/kWh`
        : undefined,
      ergebnis: d.speicher_ladung_netz_preis_cent != null
        ? `= ${fmtCalc(d.speicher_ladung_netz_kosten_euro, 2)} € Kosten`
        : undefined,
    })
  }
  // Der Wert, den `preisFormel()` darüber beschreibt: das Ergebnis der vollen
  // Kaskade. ⛔ Hier stand bis 2026-09-17 `netzbezug_durchschnittspreis_cent ??
  // netzbezug_preis_cent` — also der GEPFLEGTE Ø, sonst der TARIF. Im laufenden
  // Monat ohne Abschluss gewann damit der Stammpreis, während die Formelzeile
  // „Ø deiner gemessenen Stundenpreise" sagte und die Kosten daneben mit genau
  // diesem gemessenen Ø gerechnet waren (OB73-gif, #412-Folgemeldung).
  // Die beiden alten Felder bleiben als Rückfall — eine ältere Antwort ohne das
  // neue Feld zeigt damit weiter das, was sie vorher zeigte.
  const netzPreis = d.netzbezug_preis_effektiv_cent
    ?? d.netzbezug_durchschnittspreis_cent
    ?? d.netzbezug_preis_cent
  if (netzPreis != null && d.netzbezug_kwh != null) {
    kpis.push({
      title: 'Ø-Preis Netz',
      value: fmtCalc(netzPreis, 1, '—'), unit: 'ct/kWh',
      color: 'red', icon: DATENROLLEN_ICONS.netzpreis,
      // Die Unterzeile zeigt die ARBEITSPREIS-Kosten, nicht die Gesamtkosten:
      // wer kWh und € nebeneinander sieht, dividiert — und muss dann oben
      // herauskommen. Mit den Gesamtkosten (inkl. Grundpreis) ging das nie auf
      // (559 kWh · 210,45 € ⇒ 37,6 ct statt 33 ct; Forum simon42 #89667,
      // Algie). Der Tooltip allein reichte nicht: er wird erst nach dem
      // Stolpern gelesen.
      subtitle: `${fmt(d.netzbezug_kwh)} kWh · ${fmtCalc(d.netzbezug_arbeitspreis_kosten_euro, 2, '—')} €`,
      // ⭐ **Die Formel nennt die HERKUNFT** (#412). Bis 11.09.2026 gab es nur
      // zwei Texte — „dynamischer Tarif" oder „aus dem Strompreis-Tarif" —,
      // und ein über HT/NT-Fenster gewichteter Preis lief unter dem zweiten.
      // Mit der gemessenen Stufe wären es drei Fälle unter zwei Namen
      // geworden: Ein aus Stundenpreisen gemittelter Wert hätte „Arbeitspreis
      // aus dem Strompreis-Tarif" darüber gehabt — eine Falschaussage.
      formel: preisFormel(d),
      // N-770/N-771: mit gemessenem Netzbezug zum WP-/Wallbox-Tarif steht jeder Anteil mit seinem Preis da — sonst
      // ginge «kWh × ct = €» nicht auf. Die Kopfzahl bleibt der Haushaltspreis.
      // F6: trägt der Monat einen eigenen Haushaltspreis des Rests (HT/NT über Netzbezug − N), steht dieser im Rest.
      berechnung: netzbezugAnteileBerechnung(d.netzbezug_kwh, d.netzbezug_rest_preis_cent ?? netzPreis, d.netzbezug_anteile, k => fmtCalc(k, 1), c => fmtCalc(c, 1))
        ?? `${fmt(d.netzbezug_kwh)} kWh × ${fmtCalc(netzPreis, 1)} ct/kWh`,
      ergebnis: (d.grundgebuehr_euro ?? 0) > 0
        // N-769: mit eigenem WP-/Wallbox-Tarif nennt der Zusatz den Grundpreis je Tarif.
        ? `= ${fmtCalc(d.netzbezug_arbeitspreis_kosten_euro, 2)} € · + ${fmtCalc(d.grundgebuehr_euro, 2)} € Grundpreis${grundgebuehrAufteilungText(d.grundgebuehr_aufteilung, e => fmtCalc(e, 2))} = ${fmtCalc(d.netzbezug_kosten_euro, 2)} € gesamt`
        : `= ${fmtCalc(d.netzbezug_arbeitspreis_kosten_euro, 2)} € Kosten`,
    })
  }
  return kpis
}

export function Delta({ a, b, dec, inv = false, besser }: { a: number | null | undefined; b: number | null | undefined; dec: number; inv?: boolean; besser?: boolean }) {
  if (a == null || b == null) return null
  // `dec` ist die Stellenzahl, mit der die beiden Zahlen NEBEN diesem Badge stehen.
  // Der Prozentwert kommt aus genau diesen angezeigten Zahlen (`angezeigtesDelta`,
  // W1-SoT) — sonst widerspricht das Badge seinen Nachbarn: gemessen stand bei
  // 151,4 / 150,6 kWh und `dec = 0` dort „151 · 151 · ▲ 1 %".
  const delta = angezeigtesDelta(a, b, dec)
  if (delta == null) return null
  // `besser` (z. B. Autarkie-Richtung für Eigenverbrauch, #337) übersteuert die reine
  // Wert-Richtung; sonst Standard: inv = „niedriger ist besser". Der ▲▼-Pfeil zeigt
  // weiter die absolute Änderung, die Farbe folgt `besser`. Sehen beide Zahlen gleich
  // aus, gibt es keine Richtung — dann steht „=" und der neutrale Ton.
  const positive = besser != null ? besser : (inv ? delta.pct <= 0 : delta.pct >= 0)
  const ton = delta.pfeil === '='
    ? VERGLEICH_BADGE.unveraendert
    : (positive ? VERGLEICH_BADGE.besser : VERGLEICH_BADGE.schlechter)
  return (
    <span className={`text-xs font-medium px-1 py-0.5 rounded-full ${ton}`}>
      {delta.pfeil} {fmtCalc(Math.abs(delta.pct), 0)} %
    </span>
  )
}

/** Vergleichs-Chip für die gestapelte Mobil-Ansicht (< sm): „VM ▲90 %", farbig,
 *  voller Absolutwert im Tooltip. Ersetzt die Tabellen-Spalten auf schmalen Schirmen
 *  (kein Spalten/Header-Versatz, umbruch-sicher). */
export function VglChip({ prefix, lang, ist, val, unit, dec, inv, besser }: {
  prefix: string; lang: string
  ist: number | null | undefined; val: number | null | undefined
  unit: string; dec: number; inv?: boolean; besser?: boolean
}) {
  // Dieselbe Rechnung wie in `Delta`: aus den angezeigten Zahlen, nicht aus den
  // Rohwerten. Der Vergleichswert steht hier im Tooltip — in derselben Rundung
  // `dec`, also gilt der Widerspruch genauso.
  const delta = ist != null && val != null ? angezeigtesDelta(ist, val, dec) : null
  if (delta == null) {
    return (
      <span className={`inline-flex items-center gap-1 text-[11px] font-medium px-1.5 py-0.5 rounded-full ${VERGLEICH_BADGE.unveraendert}`}>
        {prefix} —
      </span>
    )
  }
  const positive = besser != null ? besser : (inv ? delta.pct <= 0 : delta.pct >= 0)
  const ton = delta.pfeil === '='
    ? VERGLEICH_BADGE.unveraendert
    : (positive ? VERGLEICH_BADGE.besser : VERGLEICH_BADGE.schlechter)
  return (
    <SimpleTooltip text={`${lang}: ${fmt(val, dec)} ${unit}`}>
      <span className={`inline-flex items-center gap-1 text-[11px] font-medium px-1.5 py-0.5 rounded-full ${ton}`}>
        {prefix} {delta.pfeil} {fmtCalc(Math.abs(delta.pct), 0)} %
      </span>
    </SimpleTooltip>
  )
}

interface BilanzRow {
  label: string
  ist: number | null | undefined
  vm: number | null | undefined
  vj: number | null | undefined
  gm: number | null
  unit: string
  inv?: boolean
  // Optionaler Farb-Override je Vergleichsspalte (Eigenverbrauch → Autarkie-Richtung, #337).
  besserVm?: boolean
  besserVj?: boolean
  besserGm?: boolean
  /** Unterzeile am Label (Bauform `KomponentenFinanzTabelle`), mit Hinweistext als Tooltip — heute nur die
   *  Wandlungsverluste unter „PV-Erzeugung" (HA-Bauform E4b). */
  unterzeile?: Unterzeile | null
}

/** Die Unterzeile einer Bilanz-Zeile — eine Bauform für Monat und Jahr, mobil und Tabelle. */
export function BilanzUnterzeile({ unterzeile }: { unterzeile?: Unterzeile | null }) {
  if (!unterzeile) return null
  return (
    <span className="block text-xs text-gray-400 dark:text-gray-500">
      <SimpleTooltip text={unterzeile.hinweis}>{unterzeile.text}</SimpleTooltip>
    </span>
  )
}

// Park-IDs des Bilanz-Blocks → `./bilanzParkIds` (reines Modul, kein react-refresh-Treffer).

export function MonatBilanz({
  d, vm, glMonStats, monatName,
}: {
  d: AktuellerMonatResponse
  vm: AggregierteMonatsdaten | null
  glMonStats: GleicheMonatStats | null
  monatName: string
}) {
  const vj = d.vorjahr
  // Eigenverbrauch-Färbung folgt der Autarkie-Richtung (EV ÷ Gesamtverbrauch), nicht
  // dem absoluten EV-Wert (#337): grün nur, wenn der EV-Anteil am Verbrauch gestiegen ist.
  const evBesser = (vglAutarkie: number | null | undefined): boolean | undefined =>
    d.autarkie_prozent != null && vglAutarkie != null ? d.autarkie_prozent >= vglAutarkie : undefined
  const rows: BilanzRow[] = [
    { label: 'PV-Erzeugung',    ist: d.pv_erzeugung_kwh,   vm: vm?.pv_erzeugung_kwh,   vj: vj?.pv_erzeugung_kwh,   gm: glMonStats?.pv ?? null,       unit: 'kWh',
      unterzeile: wandlungsverlusteUnterzeile(d) },
    { label: 'Eigenverbrauch',  ist: d.eigenverbrauch_kwh,  vm: vm?.eigenverbrauch_kwh, vj: vj?.eigenverbrauch_kwh, gm: glMonStats?.ev ?? null,       unit: 'kWh',
      besserVm: evBesser(vm?.autarkie_prozent), besserVj: evBesser(vj?.autarkie_prozent), besserGm: evBesser(glMonStats?.autarkie) },
    // Direktverbrauch = PV direkt (ohne Speicher), Teilmenge des Eigenverbrauchs;
    // „günstigster" Verbrauch (nur entgangene Einspeisung als Opportunitätskosten).
    { label: 'Direktverbrauch', ist: d.direktverbrauch_kwh, vm: vm?.direktverbrauch_kwh, vj: vj?.direktverbrauch_kwh, gm: glMonStats?.direkt ?? null,  unit: 'kWh' },
    { label: 'Einspeisung',     ist: d.einspeisung_kwh,     vm: vm?.einspeisung_kwh,    vj: vj?.einspeisung_kwh,    gm: glMonStats?.einsp ?? null,    unit: 'kWh' },
    // §9.2 — der dritte Weg der Verwendung; die Zeile erscheint nur, wo es ihn gibt.
    ...(d.abgabe_dritte_kwh != null ? [
      { label: 'Abgabe an Dritte', ist: d.abgabe_dritte_kwh, vm: null, vj: null, gm: null, unit: 'kWh' } as BilanzRow,
    ] : []),
    { label: 'Netzbezug',       ist: d.netzbezug_kwh,       vm: vm?.netzbezug_kwh,      vj: vj?.netzbezug_kwh,      gm: glMonStats?.netz ?? null,     unit: 'kWh', inv: true },
    { label: 'Gesamtverbrauch', ist: d.gesamtverbrauch_kwh, vm: vm?.gesamtverbrauch_kwh, vj: vj?.gesamtverbrauch_kwh, gm: glMonStats?.gesamt ?? null,  unit: 'kWh', inv: true },
    { label: 'Autarkie',        ist: d.autarkie_prozent,    vm: vm?.autarkie_prozent,   vj: vj?.autarkie_prozent,   gm: glMonStats?.autarkie ?? null, unit: '%'   },
  ]

  const dash = <span className="text-gray-300 dark:text-gray-600">—</span>
  const dec = (row: BilanzRow) => (row.unit === '%' ? 1 : 0)

  // Vergleichsspalte als Paar: Wert (dezimalbündig, erst ab sm sichtbar) + Δ%
  // (rechtsbündig). Getrennte Zellen, damit Zahlen zeilenübergreifend fluchten (#4).
  const vglZellen = (val: number | null | undefined, row: BilanzRow, besser?: boolean) => (
    <>
      <td className={`${ZELLE} text-right tabular-nums text-gray-400 dark:text-gray-500 hidden sm:table-cell`}>
        {val != null ? fmt(val, dec(row)) : dash}
      </td>
      <td className={`${ZELLE} text-right tabular-nums`}>
        {val != null ? <Delta a={row.ist} b={val} dec={dec(row)} inv={row.inv} besser={besser} /> : dash}
      </td>
    </>
  )

  // Woraus sich die PV-Erzeugung zusammensetzt (Strings + WR + Balkonkraftwerk) — Aggregations-Hinweis.
  const pvGeraete = pvErzeugerNamen(d)

  // P4/§3: eine PV-Teilsumme bleibt stehen und wird BESCHRIFTET (additive Summe
  // ⇒ richtungssicher zu niedrig). Text kommt aus dem Backend-SoT
  // (`monats_fakten.pv_unvollstaendig_hinweis`) — hier wird er nur gerendert,
  // über dieselbe Zeile wie „nach kWp gerechnet" im Komponenten-Hub (Regel 0a).
  const pvHerkunft = unvollstaendigHerkunft(d.hinweise, 'PV-Erzeugung')

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
      {/* IST/VM/VJ/Ø-Vergleich (B10) — eigene Parkbar (Doktrin: jede Anzeige einzeln). */}
      <Parkbar id="el:bilanz-vergleich" titel="Vergleich (IST/VM/VJ)" className="lg:col-span-2">
        {pvHerkunft && <HerkunftZeile herkunft={pvHerkunft} className="mb-2" />}
        {/* Mobil (< sm): gestapelte Kennzahl-Karten statt Tabelle — keine Spalten/
            Header, die verrutschen können; Vergleiche als umbruch-sichere Chips,
            Absolutwerte im Tooltip. */}
        <div className="sm:hidden divide-y divide-gray-100 dark:divide-gray-700/50">
          {rows.map((row) => (
            <div key={row.label} className="py-2">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-sm text-gray-600 dark:text-gray-400 truncate">{row.label}</span>
                <span className="shrink-0 text-sm font-semibold tabular-nums text-gray-900 dark:text-white">
                  {fmt(row.ist, dec(row))} <span className="text-xs font-normal text-gray-500 dark:text-gray-400">{row.unit}</span>
                </span>
              </div>
              <BilanzUnterzeile unterzeile={row.unterzeile} />
              <div className="flex flex-wrap gap-1.5 mt-1">
                <VglChip prefix="VM" lang="Vormonat" ist={row.ist} val={row.vm} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserVm} />
                <VglChip prefix="VJ" lang="Vorjahr" ist={row.ist} val={row.vj} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserVj} />
                {glMonStats && <VglChip prefix={`Ø ${monatName}`} lang={`Ø ${monatName}`} ist={row.ist} val={row.gm} unit={row.unit} dec={dec(row)} inv={row.inv} besser={row.besserGm} />}
              </div>
            </div>
          ))}
        </div>

        {/* Desktop (≥ sm): aligned Tabelle über die Zentrale `ui/Table` (Regel T).
            Mobil zeigt der Block darüber die Kachel-Variante. */}
        <Table aussenClassName="hidden sm:block" flaeche="karte">
          <TableHead>
            <tr className="text-gray-500 dark:text-gray-400 border-b border-gray-100 dark:border-gray-700">
              <th className={`${KOPF_ZELLE} text-left`}><span className="sr-only">Kennzahl</span></th>
              {/* Jede Wertspalte überspannt 2 Sub-Spalten (Zahl + Einheit/Δ%), Header zentriert (#4). */}
              <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>IST</th>
              <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Vormonat</th>
              <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Vorjahr</th>
              {glMonStats && <th colSpan={2} className={`${KOPF_ZELLE} text-center`}>Ø {monatName}</th>}
            </tr>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              // Kein eigener `border-b` — Zeilen-Trenner aus TableBody (`divide-y`,
              // Regel T); ein zusätzlicher `border-b` kollidiert damit (Dark-Mode-
              // Linie nur unter Zeile 1, gemessen 2026-07-11).
              <tr key={row.label}>
                <td className={`${ZELLE} text-gray-600 dark:text-gray-400`}>
                  {row.label}
                  <BilanzUnterzeile unterzeile={row.unterzeile} />
                </td>
                {/* IST: Zahl rechtsbündig + Einheit als eigene linksbündige Spalte. */}
                <td className={`${ZELLE} text-right font-semibold text-gray-900 dark:text-white tabular-nums`}>
                  {fmt(row.ist, dec(row))}
                </td>
                <td className={`${ZELLE} text-left text-gray-500 dark:text-gray-400`}>{row.unit}</td>
                {vglZellen(row.vm, row, row.besserVm)}
                {vglZellen(row.vj, row, row.besserVj)}
                {glMonStats && vglZellen(row.gm, row, row.besserGm)}
              </tr>
            ))}
          </TableBody>
        </Table>
        {glMonStats && (
          <p className="text-xs text-gray-400 dark:text-gray-500 mt-1.5">
            Ø aus {glMonStats.count} {monatName}-Monat{glMonStats.count !== 1 ? 'en' : ''}
          </p>
        )}
      </Parkbar>

      {/* Rechte Spalte: Grundlast-Kachel + PV-Verteilung + Geräte-Hinweis — je eigene
          Parkbar (Doktrin), gestapelt in EINER Grid-Zelle. */}
      <div>
        {/* Grundlast (Nacht-Sockel, R12-1) — ersetzt PVGIS-SOLL/IST; PVGIS bleibt
            Fallback ohne Stundendaten. Geteilte SoT-Kachel (Monat + Jahr). */}
        <Parkbar id="el:bilanz-grundlast" titel="Grundlast SOLL/IST">
          <GrundlastSollIstKachel d={d} />
        </Parkbar>

        {/* Volle Monatsprognose (Melder dietmar1968, T89667 #155) — eigene
            Angabe neben der Kachel darüber, nicht in ihr: die verschwindet,
            sobald Stundenprofile vorliegen. Einzeln parkbar, wer sie nicht
            will, parkt genau sie. Gate = `zeigeMonatsprognose` (dasselbe wie
            in `bilanzParkIds`). Nur im Monat, nicht im Jahr. */}
        {zeigeMonatsprognose(d) && (
          <Parkbar id="el:bilanz-monatsprognose" titel="Monatsprognose" className="mt-4">
            <MonatsprognoseKachel d={d} />
          </Parkbar>
        )}

        {/* PV-Verteilung (EV/Einspeisung) — VerteilungsBalken-SoT (B7-Revision 2026-06-19):
            wie IST als Balken, zusätzlich kWh; eine Bildsprache wie WP/Lade-Mix.
            O3-Revision: bewusst hier, nicht nur in der Fluss-Linse. */}
        {d.eigenverbrauch_kwh != null && d.einspeisung_kwh != null && (d.pv_erzeugung_kwh ?? 0) > 0 && (
          <Parkbar id="el:bilanz-verteilung" titel="PV-Verteilung" className="mt-4">
            <VerteilungsBalken
              titel="PV-Verteilung"
              segmente={[
                { label: 'Eigenverbr.', wert: d.eigenverbrauch_kwh, farbe: DATENROLLE.eigenverbrauch.bg },
                { label: 'Einspeisung', wert: d.einspeisung_kwh, farbe: DATENROLLE.einspeisung.bg },
                ...((d.abgabe_dritte_kwh ?? 0) > 0 ? [{ label: 'Abgabe an Dritte', wert: d.abgabe_dritte_kwh as number, farbe: KOMPONENTEN_FARBEN['sonstiges'].bg }] : []),
              ]}
            />
          </Parkbar>
        )}

        {pvGeraete.length >= 2 && (
          <Parkbar id="el:bilanz-geraete" titel="PV-Erzeugung aus" className="mt-3">
            <GeraeteHinweis label="PV-Erzeugung aus" namen={pvGeraete} />
          </Parkbar>
        )}
      </div>
    </div>
  )
}
