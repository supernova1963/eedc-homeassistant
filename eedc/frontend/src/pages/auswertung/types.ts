// Gemeinsame Types für Auswertungs-Tabs
import type { useAnlagen, useAggregierteStats } from '../../hooks'
import type { AggregierteMonatsdaten } from '../../api/monatsdaten'
import type { Strompreis } from '../../types'
import type { NachhaltigkeitMonat } from '../../api/cockpit'
import {
  MONAT_KURZ, TYP_LABELS,
  COLORS, CHART_COLORS, TYP_COLORS,
} from '../../lib'

// Re-Export für Rückwärtskompatibilität (bestehende Imports brechen nicht)
export { COLORS, CHART_COLORS, TYP_COLORS, TYP_LABELS }
export const monatNamen = MONAT_KURZ

// Tab Props - verwendet jetzt aggregierte Daten mit korrekter PV-Erzeugung
export interface TabProps {
  data: AggregierteMonatsdaten[]
  stats: ReturnType<typeof useAggregierteStats>
  anlage?: ReturnType<typeof useAnlagen>['anlagen'][0]
  strompreis?: Strompreis | null
  alleTarife?: Strompreis[]
  zeitraumLabel?: string  // z.B. "2025" oder "2023–2025"
}

// Interface für Monatsdaten-Zeitreihen
export interface MonatsZeitreihe {
  name: string  // z.B. "Jan 24"
  jahr: number
  monat: number
  /**
   * #377 — Zählerstand je Verbrauchszähler (Investitions-ID → Stand) am
   * Monatsende. **Bestandsgröße**: nirgends mitsummiert, nicht Teil der Bilanz.
   */
  zaehler_stand?: Record<string, number> | null
  // Energie. N-736: `null` = der Monat hat eine Zeile, deren Einspeisung oder Netzbezug nicht erfasst ist — Netz,
  // Bilanz, Quoten und die Geldfelder der Finanz-Zeile kommen dann als `null` vom Backend und bleiben „–".
  erzeugung: number | null
  eigenverbrauch: number | null
  einspeisung: number | null
  netzbezug: number | null
  gesamtverbrauch: number | null
  direktverbrauch: number | null
  // Quoten
  autarkie: number | null
  evQuote: number | null
  spezErtrag: number | null
  // Wetter (Einstrahlungs-Kontext) — null = keine Wetterdaten in dem Monat
  globalstrahlung: number | null
  sonnenstunden: number | null
  // Speicher — null = keine aktive Speicher-Komponente in dem Monat
  speicher_ladung: number | null
  speicher_entladung: number | null
  speicher_effizienz: number | null
  // Wärmepumpe — null = keine aktive WP in dem Monat (vor Anschaffung / nach Stilllegung)
  wp_waerme: number | null
  wp_strom: number | null
  wp_cop: number | null
  /** Warum es die Zahl nicht gibt (R2/S3) — als Tooltip an der Zelle. */
  wp_cop_grund: string | null
  // WP-Split — Strom nur bei getrennter Strommessung (#191), Wärme aus IMD
  wp_strom_heizen: number | null
  wp_strom_warmwasser: number | null
  wp_waerme_heizen: number | null
  wp_waerme_warmwasser: number | null
  // E-Auto — null = kein aktives E-Auto in dem Monat
  eauto_km: number | null
  eauto_ladung: number | null
  eauto_pv_anteil: number | null
  // Wallbox — Durchsatz + PV-Anteil (null = keine Wallbox / nicht gemessen)
  wallbox_ladung: number | null
  wallbox_pv_ladung: number | null
  wallbox_pv_anteil: number | null
  /**
   * Sonstiges je Richtung (BHKW, Heizstab, Pool …) — null = kein solches Gerät
   * in dem Monat. Die Verbrauchsseite steckt bereits im `gesamtverbrauch`; sie
   * schlüsselt ihn auf, statt etwas hinzuzufügen.
   */
  sonstiges_erzeugung: number | null
  sonstiges_verbrauch: number | null
  /** §9.2 — an Dritte abgegebene kWh (dritter Weg); null = keine Abgabe. */
  abgabe_dritte?: number | null
  // ── Finanzen ───────────────────────────────────────────────────────────
  // Alle Werte kommen **fertig aus dem Backend** (`/monatsdaten/aggregiert`,
  // SoT `baue_finanz_zeile` + `berechne_finanz_aggregat`). Bis 2026-08-04
  // rechnete diese Datei sie selbst — mit eigener Tarif-Stichtags-Auflösung,
  // eigenem §51-Abzug und ohne USt/BKW-Regel (Fund N-22). Wer hier wieder eine
  // Formel einsetzt, baut die zweite Engine neu auf.
  einspeise_erloes: number | null
  // §9 Weg 2 — gepflegter Erlös von Erzeugern mit eigenem Vergütungssatz.
  // NICHT in `einspeise_erloes`, aber IN `netto_ertrag` enthalten (s. Vertrag in
  // `api/monatsdaten.ts`); die Sicht nennt ihn in der Netto-Herleitung.
  erzeuger_erloes: number
  ev_ersparnis: number | null
  netzbezug_kosten: number | null
  /** Feld der Monatsreihe, Stufe 1 der Ergebnis-Leiter — enthält seit 03.10.2026 auch die Sonstigen Positionen (A1). */
  netto_ertrag: number | null
  netto_bilanz: number | null
  /**
   * USt auf Eigenverbrauch (§ 3 Abs. 1b UStG), bereits **in `netto_ertrag`
   * abgezogen**. 0 außerhalb der Regelbesteuerung. Steht als eigene Größe da,
   * damit die kleinere Netto-Zahl erklärbar bleibt — dieselbe Begründung wie
   * beim ausgewiesenen §51-Abzug.
   */
  ust_eigenverbrauch: number
  /** N-633: dienstliche Ladekosten, bereits **in `netto_ertrag` abgezogen** — einzeln, damit der Rechenweg aufgeht.
   *  Seit 28.10.2026 (Tabellen-Spalte) ohne `?? 0`: `null` bleibt „—". Einziger Leser daneben ist die Finanz-Kachel
   *  (`AuswertungenFinanzenV4`, `|| 0` in der Summe). */
  dienstliche_ladekosten?: number | null
  /** Real verrechneter Monats-Ø-Netzbezugspreis (Flex-Ø oder statischer Tarif, #326). */
  netzbezug_preis_cent: number | null
  /** Durch §51 EEG entgangener Erlös in € (0, wenn die Anlage nicht betroffen ist). */
  einspeise_nicht_verguetet_euro?: number | null
  /** Eingespeiste kWh ohne Vergütung (§51-Volumen); null = Anlage unterliegt nicht §51. */
  einspeise_neg_preis_kwh?: number | null
  /**
   * CO₂-Einsparung des Monats in kg — der **PV-Anteil** der kanonischen Bilanz
   * (`co2_pv_kg` aus `/cockpit/nachhaltigkeit`, Layer-SoT `berechne_co2_bilanz`).
   *
   * `null` = für diesen Monat liegt kein kanonischer Wert vor (Reihe noch nicht
   * geladen, Abruf fehlgeschlagen, oder der Monat trägt nichts zur CO₂-Bilanz
   * bei). Bewusst **nicht** ersatzweise gerechnet: ein stiller Näherungswert
   * neben einer kanonischen Zahl ist genau die Drift, die N-21 beendet hat.
   *
   * Warum der PV-Anteil und nicht `co2_gesamt_kg`: diese Zeile speist die
   * **Werte-Tabelle**, und die zeigt dieselbe Spalte auch je Tag — dort sind
   * WP-Wärme und E-Mob-Kilometer nicht gemessen (s. `tage_werte.py`). Eine
   * Spalte, die im Monat drei Quellen und am Tag eine addiert, wäre über die
   * Granularitäten nicht summierbar. Die **vollständige** Bilanz (PV + WP +
   * E-Mob) zeigen Cockpit → Jahr und Auswertungen → CO₂.
   */
  co2_einsparung: number | null
  // ── Tabellen-Spalten (28.10.2026) — durchgereicht, nicht gerechnet. `null` = «—». ──────────────────────────────
  /** Speicher-Netzladung (Teilmenge der Ladung). */
  speicher_netzladung?: number | null
  /** Ø Außentemperatur des Monats (Backend `durchschnittstemperatur_c`). */
  temperatur_avg_c?: number | null
  eauto_fahrverbrauch?: number | null
  /** kWh/100 km aus dem Layer (`eauto_effizienz_monat`, je Auto); Fuß mengengewichtet mit `eauto_km_basis`. */
  eauto_kwh_100km?: number | null
  /** N-873: die km hinter `eauto_kwh_100km` — nur die der Autos mit Basis; Gewicht des Fußes, keine Spalte. */
  eauto_km_basis?: number | null
  /** V2H-Rückspeisung — gleicher Schlüssel wie die Tagesspalte. */
  v2h_entladung?: number | null
  emob_extern_kwh?: number | null
  emob_extern_euro?: number | null
  ladevorgaenge?: number | null
  wp_strom_kuehlen?: number | null
  wp_strom_lueften?: number | null
  wp_strom_entfeuchten?: number | null
  wp_strom_nicht_aufgeteilt?: number | null
  wp_kaelte?: number | null
  wp_heizstab?: number | null
  wp_jaz_heizen?: number | null
  wp_jaz_warmwasser?: number | null
  wp_jaz_kuehlen?: number | null
}

// Helper-Funktion zum Erstellen der Monatszeitreihen
// Verwendet jetzt AggregierteMonatsdaten mit korrekter PV-Erzeugung aus InvestitionMonatsdaten
//
// `co2Monate` ist die kanonische CO₂-Reihe aus `/cockpit/nachhaltigkeit`
// (`useAuswertungBasis().co2.monate`). Fehlt sie, bleibt `co2_einsparung` null —
// diese Funktion konstruiert **keine** CO₂-Größe mehr (N-21, ADR-001).
//
// **Die Finanzen rechnet diese Funktion seit N-22 nicht mehr** (2026-08-04). Sie
// hatte dafür einen eigenen Tarif-Stichtags-Löser (`findGueltigerTarif`, ein
// P8-Duplikat), einen eigenen §51-Abzug und eine eigene EV-Ersparnis — und war
// damit eine zweite Finanz-Engine neben `services/finanz_zeilen.py`. Sie kannte
// weder den BKW-Ersatzträger (P9) noch die USt auf Eigenverbrauch, die alle vier
// Backend-Sichten abziehen, und rechnete die Erzeugung eines Brennstoff-Erzeugers
// (BHKW) als Strompreis-Ersparnis mit. Die Werte kommen jetzt aus der Antwort.
export function createMonatsZeitreihe(
  data: AggregierteMonatsdaten[],
  // Seit Päckchen Auswertungen (6.12.2026) nicht mehr gelesen (Rückfall `leistung_kwp` des spez. Ertrags liegt im Backend);
  // bleibt wegen der Aufruf-Reihenfolge `(daten, anlage, co2Monate)` stehen.
  _anlage?: TabProps['anlage'],
  co2Monate?: NachhaltigkeitMonat[],
): MonatsZeitreihe[] {
  const co2ProMonat = new Map(
    (co2Monate ?? []).map((m) => [`${m.jahr}-${m.monat}`, m.co2_pv_kg]),
  )

  const sorted = [...data].sort((a, b) => {
    if (a.jahr !== b.jahr) return a.jahr - b.jahr
    return a.monat - b.monat
  })

  return sorted.map(md => {
    // PV-Erzeugung kommt jetzt korrekt aus InvestitionMonatsdaten (aggregiert).
    // `??` statt `||`: ein gemessener Monat mit 0 kWh ist eine Aussage, kein
    // fehlender Wert — mit `||` fiel er auf den Ersatzausdruck durch (N-22).
    // Päckchen Auswertungen (6.12.2026): `null` (Monat ohne PV-Wert) bleibt `null` und steht als „—" in der Zelle — bis
    // dahin stand hier `?? 0`, und die Tabelle zeigte 0 kWh neben „—" bei Einspeisung und Eigenverbrauch.
    const erzeugung = md.pv_erzeugung_kwh
    // N-736: Bilanz und Quoten kommen fertig aus der Antwort; `null` heißt „Netzfeld des Monats nicht erfasst" und
    // bleibt `null` — bis dahin stand hier ein Ersatz (`?? 0`, `calcAutarkie(…)`), der daraus wieder 0 kWh / 0 % machte.
    const eigenverbrauch = md.eigenverbrauch_kwh
    const gesamtverbrauch = md.gesamtverbrauch_kwh
    const direktverbrauch = md.direktverbrauch_kwh
    const autarkie = md.autarkie_prozent
    const evQuote = md.eigenverbrauchsquote_prozent
    // F-58/N-612: Zähler und Nenner dieselbe Grundgesamtheit (Module + Balkonkraftwerk). Päckchen Auswertungen
    // (6.12.2026): der spezifische Ertrag kommt fertig aus der Antwort (Layer `kennzahlen.spezifischer_ertrag_kwh_kwp`,
    // Nenner `anlagen_kwp` mit Rückfall `Anlage.leistung_kwp` im Backend) — bis dahin stand hier
    // `calcSpezifischerErtrag(erzeugung, md.anlagen_kwp ?? anlage?.leistung_kwp)`, das aus einer fehlenden PV 0 kWh/kWp machte.
    const spezErtrag = md.spezifischer_ertrag_kwh_kwp ?? null

    // Speicher: null = keine Speicher-Komponente aktiv (Backend liefert null).
    // Päckchen Y (Y3): der η kommt fertig aus der Antwort (Layer `speicher_wirkungsgrad`, N-252). Bis dahin stand hier
    // der Client-Spiegel `speicherWirkungsgrad(ladung, entladung)` (`lib/speicherWirkungsgrad.ts`, aufgelöst) — dieselbe
    // Regel (über 100 % ohne SoC-Messung kein Wert), jetzt an einer Stelle.
    const speicher_ladung = md.speicher_ladung_kwh
    const speicher_entladung = md.speicher_entladung_kwh
    const speicher_effizienz = md.speicher_effizienz_prozent ?? null

    // Wärmepumpe: null = WP in dem Monat nicht aktiv bzw. nicht gemessen.
    const wp_heizung = md.wp_heizung_kwh
    const wp_warmwasser = md.wp_warmwasser_kwh
    // N-778 (7.11.2026): die Wärme kommt fertig aus der Antwort (Regel D1, Gesamtwert vor Summanden).
    // **Bis dahin stand hier `wp_heizung + wp_warmwasser`** (nur wenn beide gesetzt) — ein Gesamt-
    // Wärmemengenzähler fehlte damit: «—» bei einer Wärmepumpe nur mit Gesamtzähler, eine zu kleine Summe
    // neben einem zweiten Gerät mit Aufteilung, während Cockpit → Monat die Wärme zeigte.
    const wp_waerme = md.wp_waerme_kwh ?? null
    const wp_strom = md.wp_strom_kwh
    // ADR-002/P12 (02.09.2026): Die Arbeitszahl kommt fertig aus der Antwort.
    // **Bis dahin stand hier `calcCOP(wp_waerme, wp_strom)`** — eine eigene
    // Division, an der KEINE der R2-Sperren vorbeikam, die Cockpit und Hub seit
    // dem 26.08. ziehen. Dieselbe Bauform wie die Finanzspalten vor N-22 und die
    // CO₂-Spalte vor N-21, und mit derselben Folge: zwei Sichten, zwei Zahlen.
    // Der Grund wandert als Tooltip an die Zelle (`wp_cop_grund`).
    const wp_cop = md.wp_arbeitszahl ?? null
    const wp_cop_grund = md.wp_arbeitszahl_grund ?? null
    // WP-Split: Strom-Heizen/WW nur bei getrennter Strommessung (#191), Wärme aus IMD.
    const wp_strom_heizen = md.wp_strom_heizen_kwh
    const wp_strom_warmwasser = md.wp_strom_warmwasser_kwh
    const wp_waerme_heizen = wp_heizung
    const wp_waerme_warmwasser = wp_warmwasser

    // E-Auto: null = kein aktives E-Auto.
    const eauto_km = md.eauto_km
    const eauto_ladung = md.eauto_ladung_kwh
    // Wallbox-Durchsatz + PV-Anteil. Päckchen Z-Client: der PV-Anteil kommt fertig aus der Antwort (Layer
    // `pv_anteil_ladung.pv_anteil_prozent` auf den zwei Feldern der Zeile) — bis dahin stand hier die Quote.
    const wallbox_ladung = md.wallbox_ladung_kwh
    const wallbox_pv_ladung = md.wallbox_ladung_pv_kwh
    const wallbox_pv_anteil = md.wallbox_pv_anteil_prozent ?? null
    const eauto_pv_anteil = wallbox_pv_anteil // gleicher PV-Anteil (Wallbox = Lade-Pfad des E-Autos)

    // CO₂: nachgeschlagen, nicht gerechnet (N-21). Der Kanon steht im Backend
    // (`berechne_co2_bilanz`); hier wird nur der Monat zugeordnet.
    const co2_einsparung = co2ProMonat.get(`${md.jahr}-${md.monat}`) ?? null

    return {
      name: `${MONAT_KURZ[md.monat]} ${md.jahr.toString().slice(-2)}`,
      jahr: md.jahr,
      // #377 — Zählerstände unverändert durchreichen. Sie werden hier bewusst
      // NICHT verrechnet: keine Summe, keine Quote, kein Durchschnitt. Ein
      // Zählerstand ist eine Bestandsgröße und geht in keine Bilanz ein.
      zaehler_stand: md.zaehler_stand ?? null,
      monat: md.monat,
      erzeugung,
      eigenverbrauch,
      einspeisung: md.einspeisung_kwh,
      netzbezug: md.netzbezug_kwh,
      gesamtverbrauch,
      direktverbrauch,
      autarkie,
      evQuote,
      spezErtrag,
      globalstrahlung: md.globalstrahlung_kwh_m2,
      sonnenstunden: md.sonnenstunden,
      speicher_ladung,
      speicher_entladung,
      speicher_effizienz,
      wp_waerme,
      wp_strom,
      wp_cop,
      wp_cop_grund,
      wp_strom_heizen,
      wp_strom_warmwasser,
      wp_waerme_heizen,
      wp_waerme_warmwasser,
      eauto_km,
      eauto_ladung,
      eauto_pv_anteil,
      wallbox_ladung,
      wallbox_pv_ladung,
      wallbox_pv_anteil,
      // Beide fertig aus der Antwort — hier wird nichts gefaltet (P10).
      sonstiges_erzeugung: md.sonstige_erzeugung_kwh,
      sonstiges_verbrauch: md.sonstige_verbrauch_kwh,
      abgabe_dritte: md.abgabe_dritte_kwh ?? null,
      einspeise_erloes: md.einspeise_erloes_euro,
      erzeuger_erloes: md.erzeuger_erloes_euro ?? 0,
      ev_ersparnis: md.ev_ersparnis_euro == null ? null : md.ev_ersparnis_euro + (md.bkw_ersparnis_euro ?? 0),
      netzbezug_kosten: md.netzbezug_kosten_euro,
      netto_ertrag: md.netto_ertrag_euro,
      netto_bilanz: md.netto_bilanz_euro,
      ust_eigenverbrauch: md.ust_eigenverbrauch_euro,
      dienstliche_ladekosten: md.dienstliche_ladekosten_euro ?? null,
      netzbezug_preis_cent: md.netzbezug_preis_cent,
      einspeise_nicht_verguetet_euro: md.einspeise_nicht_verguetet_euro,
      einspeise_neg_preis_kwh: md.einspeisung_neg_preis_kwh,
      co2_einsparung,
      // Tabellen-Spalten (28.10.2026): fertig aus der Antwort, `?? null` nur für ältere Server ohne das Feld.
      speicher_netzladung: md.speicher_netzladung_kwh ?? null,
      temperatur_avg_c: md.durchschnittstemperatur_c ?? null,
      eauto_fahrverbrauch: md.eauto_fahrverbrauch_kwh ?? null,
      eauto_kwh_100km: md.eauto_verbrauch_kwh_100km ?? null,
      eauto_km_basis: md.eauto_verbrauch_basis_km ?? null,
      v2h_entladung: md.eauto_v2h_entladung_kwh ?? null,
      emob_extern_kwh: md.emob_ladung_extern_kwh ?? null,
      emob_extern_euro: md.emob_ladung_extern_euro ?? null,
      ladevorgaenge: md.emob_ladevorgaenge ?? null,
      wp_strom_kuehlen: md.wp_strom_kuehlen_kwh ?? null,
      wp_strom_lueften: md.wp_strom_lueften_kwh ?? null,
      wp_strom_entfeuchten: md.wp_strom_entfeuchten_kwh ?? null,
      wp_strom_nicht_aufgeteilt: md.wp_strom_nicht_aufgeteilt_kwh ?? null,
      wp_kaelte: md.wp_kaelte_kwh ?? null,
      wp_heizstab: md.wp_heizstab_kwh ?? null,
      wp_jaz_heizen: md.wp_jaz_heizen ?? null,
      wp_jaz_warmwasser: md.wp_jaz_warmwasser ?? null,
      wp_jaz_kuehlen: md.wp_jaz_kuehlen ?? null,
    }
  })
}
