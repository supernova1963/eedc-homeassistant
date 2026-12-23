/**
 * TKonto — anlage-weites SOLL/HABEN-T-Konto (SoT).
 *
 * Verhaltensgleich ausgelagert aus `pages/MonatsabschlussView.tsx` → von der
 * IST-Monatsabschluss-Sicht UND der v4-Auswertung „Finanzen" geteilt (eine
 * Code-Wahrheit). Eingabe ist EIN `AktuellerMonatResponse`-Period-Shape: im
 * Monat die kanonische Monats-Antwort, im Jahr der Kopf der Jahresroute (Faltung im
 * Backend-Layer). Vorjahr-Δ kommt aus `d.vorjahr` (Monat: Vorjahres-Monat mit seiner
 * eigenen Ergebnis-Leiter; Jahr: null → kein Δ). `sonderkosten` = Fallback-Aggregat, wenn keine
 * Per-Investition-Financials vorliegen.
 */
import React from 'react'
import { FormelTooltip, fmtCalc } from '../ui'
import { TYP_TEXT_CLASS } from '../../lib'
import type { AktuellerMonatResponse } from '../../api/aktuellerMonat'
import { angezeigtesDelta } from '../../lib/werte'
import { bkwAufteilung, evInKomponentenzeilen, pvEigenverbrauchRestEuro } from './evAufteilung'
import { DIENSTLICHE_LADEKOSTEN_HINWEIS, DIENSTLICHE_LADEKOSTEN_LABEL } from './dienstlicheLadekosten'

const fmt = (v: number | null | undefined, d = 1) => fmtCalc(v, d, '—')

// R18-9 (Rainer-PN 2026-07-25): Die Ergebniszeile war die einzige Zeile ohne
// Herleitung. Seit 03.10.2026 (Paket „Ergebnisgrößen", E2) ist sie das
// Monats-/Jahresergebnis der Ergebnis-Leiter in Kontenform — dieselbe Zahl wie die
// Kachel, nur auf SOLL und HABEN verteilt. Bis dahin stand hier „andere Abgrenzung":
// das T-Konto kannte die USt auf den Eigenverbrauch nicht und wich bei
// Regelbesteuerung um genau diesen Betrag von der Kachel ab.
const ERGEBNIS_FORMEL =
  'HABEN − SOLL = Erlöse + Ersparnisse + Sonstige Erträge − Stromrechnung − Betriebskosten − Sonstige Ausgaben − USt auf Eigenverbrauch'
  + ' − Dienstliche Ladekosten'
const ERGEBNIS_ABGRENZUNG =
  'Dasselbe Ergebnis wie die Kachel „Monatsergebnis" bzw. „Jahresergebnis" — hier auf die Konten verteilt.'

/**
 * Vergleichs-Badge des T-Kontos.
 *
 * `dec = 2`, weil jeder Aufrufer seinen Wert und den VJ-Wert eine Zeile höher
 * mit `fmtCalc(…, 2)` als Euro-Betrag setzt — der Prozentwert kommt aus genau
 * diesen angezeigten Zahlen (`angezeigtesDelta`, W1-SoT). Vorher rechnete er aus
 * den Rohwerten und widersprach seinen Nachbarn: gemessen 29.08.2026 stand bei
 * 250,00 € gegen 249,50 € ein „▲ 0 %" — eine behauptete Nulländerung neben zwei
 * sichtbar verschiedenen Beträgen.
 *
 * ⚠ Die Farbklassen bleiben hier absichtlich lokal statt auf `VERGLEICH_BADGE`
 * umgestellt: `TKonto.tsx` ist eine V3-geteilte Datei und liegt bewusst außerhalb
 * des `check:badges`-Scopes (R3b-Plan). Der Rechenweg ist der Befund, die Tönung
 * gehört ins V3-Umstellungspaket.
 */
function Δ({ a, b, inv = false, dec = 2 }: { a: number | null | undefined; b: number | null | undefined; inv?: boolean; dec?: number }) {
  if (a == null || b == null) return null
  const delta = angezeigtesDelta(a, b, dec)
  if (delta == null) return null
  const positive = inv ? delta.pct <= 0 : delta.pct >= 0
  // Sehen beide Beträge gleich aus, gibt es keine Richtung — „=" statt ▲/▼ und
  // ein neutraler Ton (dieselbe Regel wie in der Werte-Tabelle).
  const ton = delta.pfeil === '='
    ? 'bg-gray-100 text-gray-500 dark:bg-gray-700/50 dark:text-gray-400'
    : positive
      ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
      : 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
  return (
    <span className={`text-xs font-medium px-1 py-0.5 rounded ${ton}`}>
      {delta.pfeil} {fmt(Math.abs(delta.pct), 0)} %
    </span>
  )
}

// ── T-Konto Datenstruktur ──────────────────────────────
export type TKontoPosten = {
  label: string
  wert: number
  vjWert?: number | null
  formel?: string
  berechnung?: string
  ergebnis?: string
  color: string
  /** Nachrichtliche Unterzeile („davon …") — reiner Ausweis, zählt NICHT in die Summe. */
  hinweis?: string
}

/**
 * Die Posten des T-Kontos und seine Hauptbuch-Summe (`nettoT` = Σ HABEN − Σ SOLL) — als reine Funktion, damit
 * die Probe P8 (Paket „Ergebnisgrößen", E2) die Gleichheit „Hauptbuch == Monats-/Jahresergebnis der Leiter" an
 * echten Antworten messen kann, ohne die Komponente zu rendern. Verhalten unverändert gegenüber der Fassung im
 * Komponentenrumpf (bis 03.10.2026).
 */
export function baueTKonto(d: AktuellerMonatResponse, sonderkosten: number | null = null) {
  const vj = d.vorjahr
  const netzPreis = d.netzbezug_durchschnittspreis_cent ?? d.netzbezug_preis_cent

  // Farbe je Investitionstyp
  // Identitätsfarbe je Typ aus der Kanon-SoT (TYP_TEXT_CLASS, Regel A) —
  // keine zweite Typ→Farbmap mehr (war gedriftet: e-auto/wallbox lila, WP orange).
  const typColor = (typ: string) => TYP_TEXT_CLASS[typ] ?? 'text-gray-500'

  const fins = d.investitionen_financials ?? []
  const hasPerInv = fins.length > 0

  // ⚠ **Dasselbe T-Konto trägt Monat UND Jahr** — die Jahres-Sicht reicht den
  // Kopf der Jahresroute durch (Faltung im Backend-Layer, bis 03.10.2026
  // `JahrAggregat.baueJahrAlsMonat`). Dessen Marke ist `monat: 0` (ein echter
  // Monat ist 1–12; das Aggregat setzt zusätzlich `monat_name = String(jahr)`). Sie existiert seit dem Aggregat und wird hier
  // nur gelesen — eine neue Prop wäre eine zweite Wahrheit über denselben Zustand.
  //
  // Gebraucht wird sie für die Betriebskosten-FORMEL: Im Jahr ist der Betrag
  // daneben die Σ über zwölf Monatszwölftel, „Betriebskosten/Jahr ÷ 12"
  // beschreibt dort eine andere Rechnung als die Zahl. Der Betrag war immer
  // richtig, der Satz darüber nicht.
  const istJahr = d.monat === 0

  // Welche Komponenten-Ersparnisse stecken in ev_ersparnis (BKW, Speicher, Wallbox-PV-Ladung).
  // Backend rechnet ev_ersparnis = eigenverbrauch_kwh × netzbezug_preis, wobei eigenverbrauch
  // den Direktverbrauch (= Erzeugung − Einspeisung − Batterie-Ladung) inkl. Wallbox-PV-Ladung
  // umfasst. Werden BKW/Speicher/Wallbox-PV-Ladung separat im T-Konto ausgewiesen, muss ihr
  // Anteil abgezogen werden, sonst Doppelzählung im Σ Haben (Issue #223).
  //
  // ⚑ Die Regel steht seit #402 in `evAufteilung.ts` — die Komponenten-Finanztabelle
  // hängt an derselben Antwort und muss dieselbe Aufteilung sehen (sie tat es nicht).
  // A2 (03.10.2026): der BKW-Anteil nur, soweit er im Eigenverbrauch steckt; der P9-Rest steht als eigene Zeile.
  const bkw = bkwAufteilung(d)
  const evInErsparnis = hasPerInv ? evInKomponentenzeilen(fins) - bkw.geraete + bkw.imEigenverbrauch : 0
  const pvEvResidual = pvEigenverbrauchRestEuro(d)

  // N-131: Hat die Anlage einen Erzeuger unter *Sonstiges* — BHKW, Windrad,
  // Wasserkraft, was auch immer —, dann zählen Menge und Geldwert hier NICHT
  // dieselben Erzeuger, und das ist Absicht:
  //
  //   · `d.eigenverbrauch_kwh` ist der BILANZ-Eigenverbrauch. Er muss den
  //     sonstigen Erzeuger enthalten, weil der Zähler am EINEN Netzanschluss
  //     die Summe aller dahinterliegenden Erzeuger misst (v3.45.4).
  //   · `d.ev_ersparnis_euro` bewertet **genau diese** Menge, den sonstigen
  //     Erzeuger also mit. ⛔ Hier stand bis 2026-09-02 das Gegenteil („bewertet
  //     nur PV und Balkonkraftwerk") — an einer Probe-Anlage widerlegt: 430 kWh
  //     Bilanz-Eigenverbrauch = 129,00 € enthielten die 50 kWh des Mini-BHKW.
  //     Daneben stand damals noch eine Gerätezeile mit 15,00 € für dieselben
  //     kWh; **sie ist entfallen** (Backend, `_baue_investition_financial`).
  //     Für einen sonstigen Erzeuger rechnet eedc den Nutzen bewusst nicht je
  //     Gerät — er wird am Gerät als „Ertrag/Jahr" gepflegt und läuft über die
  //     Kapitalrechnung (`aussichten.py`: `jahres_ev_ersparnis` und
  //     `ertrag_jahr_ges` liegen in DERSELBEN Summe). Beides zu rechnen wäre
  //     dieselbe Doppelzählung wie in v4.0.20.
  //     ⚑ Der Satz im `evHinweis` unten ist damit wahr statt bloß gemeint.
  //
  // ⛔ Die Folge fürs Tooltip: `Menge × Preis = Ergebnis` geht dann nicht auf.
  // Deshalb steht die Multiplikation in diesem Fall NICHT da — eine Rechnung,
  // die sich nicht nachrechnen lässt, ist schlechter als keine. Der Grund steht
  // stattdessen in der Formel.
  // ⚠ Bewusst KEIN Ersatzwert: Den bewerteten Anteil aus dem Ergebnis
  // zurückzurechnen hiesse, ihn aus zwei gerundeten Zahlen zu erfinden.
  // ⚠ Und bewusst ohne das Wort Brennstoff: ein Windrad hat keinen.
  const sonstigeErzeugung = d.sonstiges_erzeugung_kwh ?? 0
  const hatSonstigeErzeuger = sonstigeErzeugung > 0
  // ⛔ Hier stand bis 2026-09-02 „Eigenverbrauch aus Sonstiges ist hier NICHT
  // bewertet" — an dieser Route gemessen ist das Gegenteil wahr: `ev_ersparnis`
  // entsteht aus `erzeugung_hinter_zaehler_kwh` und trägt den sonstigen Erzeuger
  // mit (ein Netzanschluss, ein Zähler). Der Satz stammt aus N-131 und gilt für
  // die Kennwert-Seite (`finanz_aggregat`, dort `pv_kwh`) — nicht für das
  // T-Konto, das aus `aktueller_monat` gespeist wird. Genau **diese** Route-
  // Differenz ist als eigener Fund erfasst; hier steht ab jetzt, was diese Zeile
  // tatsächlich enthält.
  //
  // ⚑ Die Substanz von N-131 bleibt und wird dadurch erst durchgesetzt: EINE
  // Stelle für den Nutzen, nicht zwei. Die zweite (`<Gerät> — Eigenverbrauch-
  // Ersparnis`) ist im Backend entfallen.
  const evHinweis = hatSonstigeErzeuger
    ? ' — enthält den Eigenverbrauch aus Sonstiges; er wird deshalb nicht zusätzlich am Gerät bewertet'
    : ''

  // N-267: dritte Beschriftung. Die Mechanik gab es schon (#392/Flex-Tarif) —
  // sie kannte nur zwei Fälle. Ein Zeittarif liefert ebenfalls einen
  // gewichteten Preis, und ohne eigenes Wort stünde hier „Netzbezugspreis
  // 26,25" neben einem Tarif, der 30,00 nennt.
  // Reihenfolge = Vorrang: der eingetragene Monats-Ø schlägt den gerechneten.
  const preisBez = d.netzbezug_durchschnittspreis_cent != null
    ? 'Ø-Preis eingetragen'
    : d.netzbezug_preis_zeittarif
      ? 'Ø-Preis HT/NT'
      : 'Netzbezugspreis'
  // §51 EEG greift nur, wenn tatsächlich zu Negativpreisen eingespeist wurde —
  // bei 0 kWh gäbe es sonst einen „§51-Verlust: 0,00 €"-Hinweis ohne Inhalt.
  const hatNeg51 = (d.einspeisung_neg_preis_kwh ?? 0) > 0
  // N-607 (03.10.2026, A-2): die Eigenverbrauchs-Ersparnis ist mit dem Preis der VERMIEDENEN Stunden bewertet
  // (`ev_preis_cent`, EV-gewichteter Ø der gemessenen Stundenpreise), nicht mit dem Bezugspreis daneben — die
  // Herleitung nennt den Preis, mit dem die Zahl entstanden ist.
  const evPreis = d.ev_preis_cent ?? netzPreis
  // N-588: die Menge, mit der die Ersparnis bewertet ist (Backend) — fehlt sie (ältere Antwort), der Eigenverbrauch.
  // Verluste sind abgezogen, wenn das Backend Verluste nennt und keinen Grund, sie nicht zu bewerten.
  const evBewertetKwh = d.eigenverbrauch_ohne_verluste_kwh ?? d.eigenverbrauch_kwh
  const verlusteAbgezogen = d.eigenverbrauch_kwh != null && d.eigenverbrauch_ohne_verluste_kwh != null
    && (d.wandlungsverluste_kwh ?? 0) > 0 && !d.verluste_grund
  const evPreisBez = d.ev_preis_herkunft === 'ev_gemessen' ? 'Ø-Preis der vermiedenen Stunden' : preisBez

  const habenPosten: TKontoPosten[] = [
    // ── Einspeise-Erlöse (immer) ──
    {
      label: 'Einspeise-Erlöse',
      wert: d.einspeise_erloes_euro ?? 0,
      vjWert: vj?.einspeise_erloes_euro,
      color: 'text-green-600 dark:text-green-400',
      // §51 EEG: der Erlös oben ist bereits gekürzt — dann muss auch die
      // Herleitung die gekürzte Menge zeigen, sonst passt „1000 kWh × 8,2 ct"
      // nicht zum Ergebnis darunter.
      formel: hatNeg51
        ? 'Vergütete Einspeisung × Einspeisevergütung (§51 EEG: Negativpreis-Stunden ohne Vergütung)'
        : 'Einspeisung × Einspeisevergütung',
      berechnung: d.einspeisung_kwh != null && d.einspeise_preis_cent != null
        ? (hatNeg51
          ? `(${fmt(d.einspeisung_kwh, 1)} − ${fmt(d.einspeisung_neg_preis_kwh, 1)}) kWh × ${fmtCalc(d.einspeise_preis_cent, 2)} ct/kWh`
          : `${fmt(d.einspeisung_kwh, 1)} kWh × ${fmtCalc(d.einspeise_preis_cent, 2)} ct/kWh`)
        : undefined,
      ergebnis: `= ${fmtCalc(d.einspeise_erloes_euro, 2)} €`,
      hinweis: hatNeg51
        ? `§51-Verlust: ${fmt(d.einspeisung_neg_preis_kwh, 1)} kWh ohne Vergütung — ${fmtCalc(d.nicht_vergueteter_erloes_euro, 2)} € entgangen`
        : undefined,
    },
    // ── PV-Eigenverbrauch ──
    // Mit per-Inv-Daten: Residual (ohne BKW/Speicher die separat gezeigt werden)
    // Ohne per-Inv-Daten: Gesamtwert inkl. VJ-Vergleich
    ...(hasPerInv && pvEvResidual > 0 ? [{
      label: 'PV-Eigenverbrauch-Ersparnis',
      wert: pvEvResidual,
      vjWert: undefined as number | null | undefined,
      color: 'text-blue-600 dark:text-blue-400',
      formel: `PV-Eigenverbrauch × ${evPreisBez}${evHinweis}`,
      // N-588: Basis ist der BEWERTETE Eigenverbrauch aus der Antwort (ohne Wandlungsverluste, wenn der
      // Messpunkt-Vertrag hält) — mit dem Bilanz-Eigenverbrauch ginge die Zeile um Verluste × Preis nicht auf.
      berechnung: evBewertetKwh != null && evPreis != null && !hatSonstigeErzeuger
        ? `${fmt(evBewertetKwh - evInErsparnis / (evPreis / 100), 1)} kWh × ${fmtCalc(evPreis, 2)} ct/kWh`
        : undefined,
      ergebnis: `= ${fmtCalc(pvEvResidual, 2)} €`,
    } as TKontoPosten] : !hasPerInv ? [{
      label: hatSonstigeErzeuger ? 'PV-Eigenverbrauch-Ersparnis' : 'Eigenverbrauch-Ersparnis',
      wert: d.ev_ersparnis_euro ?? 0,
      vjWert: vj?.ev_ersparnis_euro,
      color: 'text-blue-600 dark:text-blue-400',
      formel: `${hatSonstigeErzeuger ? 'PV-Eigenverbrauch' : 'Eigenverbrauch'} × ${evPreisBez}${evHinweis}`,
      // N-588: die bewertete Menge aus der Antwort; zieht sie Wandlungsverluste ab, nennt die Herleitung beide
      // Zahlen („414 kWh (450 − 36 Verluste) × 30 ct") — gerechnet wird hier nichts.
      berechnung: evBewertetKwh != null && evPreis != null && !hatSonstigeErzeuger
        ? `${fmt(evBewertetKwh, 1)} kWh${verlusteAbgezogen
          ? ` (${fmt(d.eigenverbrauch_kwh, 1)} − ${fmt(d.wandlungsverluste_kwh, 1)} Verluste)` : ''} × ${fmtCalc(evPreis, 2)} ct/kWh`
        : undefined,
      ergebnis: `= ${fmtCalc(d.ev_ersparnis_euro, 2)} €`,
    } as TKontoPosten] : []),
    // ── BKW-Ersparnis aus Monaten ohne Erzeugungswert (P9-Rest, Posten der Ergebnis-Leiter) ──
    // Steckt NICHT in der Eigenverbrauchs-Ersparnis darüber (s. `bkwAufteilung`); ohne diese Zeile lag das Hauptbuch
    // im Datenlücken-Monat um genau diesen Betrag unter dem Monatsergebnis (A2, W3(f)).
    ...(bkw.rest !== 0 ? [{
      label: 'BKW-Ersparnis (Monat ohne Erzeugungswert)',
      wert: bkw.rest,
      vjWert: vj?.bkw_ersparnis_euro,
      color: typColor('balkonkraftwerk'),
      formel: 'Gemessener BKW-Eigenverbrauch × Netzbezugspreis — für ein Balkonkraftwerk ohne erfasste Erzeugung; '
        + 'er steckt deshalb nicht im Eigenverbrauch der Anlage',
      berechnung: d.bkw_ersparnis_berechnung ?? undefined,
      ergebnis: `= ${fmtCalc(bkw.rest, 2)} €`,
    } as TKontoPosten] : []),
    // ── Per-Investition: BKW, Speicher, WP, eMob, Sonstiges ──
    ...fins.flatMap((inv): TKontoPosten[] => {
      const rows: TKontoPosten[] = []
      if (inv.erloes_euro != null && inv.erloes_euro > 0) {
        rows.push({
          // Der NAME kommt aus dem Backend (§9.2, Style-Guide A6): ein Gerät
          // der Kategorie *Abgabe an Dritte* speist nicht ein, es gibt ab —
          // und wer hier „Einspeisung" liest, sucht in der Energiebilanz ein
          // Wort, das dort nicht steht (Melder rilmor-mhrs, #402). Der
          // Fallback deckt nur alte Antworten ohne das Feld.
          label: `${inv.bezeichnung} — ${inv.erloes_label || 'Einspeisung'}`,
          wert: inv.erloes_euro,
          color: 'text-green-600 dark:text-green-400',
          // Nicht fest verdrahtet: beim BKW rechnet eedc `Einspeisung ×
          // Vergütung`, bei einem sonstigen Erzeuger steht dort ein gepflegter
          // Betrag (Konzept §9 Weg 2). Der Satz kam von hier und behauptete für
          // den zweiten Fall eine Rechnung, die niemand angestellt hat.
          formel: inv.erloes_formel ?? 'Einspeisung × Einspeisevergütung',
          // A6: die eingesetzten Werte stehen seit 2026-09-13 in einem eigenen
          // Feld statt im Formeltext — dort standen sie unter der Überschrift
          // „Formel", während jede andere Zeile „Berechnung" daneben führt.
          // `null` in den gepflegt-Zweigen (Herkunftsangabe, keine Rechnung)
          // und im Jahres-Σ (Jahresroute: der Monatswert passt nicht zur Σ).
          berechnung: inv.erloes_berechnung ?? undefined,
          ergebnis: `= ${fmtCalc(inv.erloes_euro, 2)} €`,
        })
      }
      // A2: die BKW-Gerätezeile trägt nur den Anteil, der im Eigenverbrauch der Anlage steckt (`bkwAufteilung`) —
      // geklemmt wie die PV-Restzeile; ist er 0 (Klemm-Monat, Monat ohne Erzeugungswert), entfällt die Zeile.
      const gekappt = inv.typ === 'balkonkraftwerk' && bkw.faktor < 1
      const ersparnis = inv.ersparnis_euro != null && gekappt ? inv.ersparnis_euro * bkw.faktor : inv.ersparnis_euro
      if (ersparnis != null && !(gekappt && ersparnis === 0)) {
        rows.push({
          label: `${inv.bezeichnung} — ${inv.ersparnis_label || 'Ersparnis'}`,
          wert: ersparnis,
          color: typColor(inv.typ),
          formel: inv.formel ?? undefined,
          berechnung: gekappt ? undefined : (inv.berechnung ?? undefined),
          ergebnis: `= ${fmtCalc(ersparnis, 2)} €`,
          // Lesedurchgang (21.12.2026): die Zeile einer Wärmepumpe trägt den Vorbehalt der Wärmepumpen-Ersparnis wie
          // die Rückfall-Zeile unten; die Antwort führt ihn für die Summe, nicht je Gerät — also an jeder WP-Zeile.
          hinweis: gekappt
            ? `gekappt auf den Eigenverbrauch der Anlage (Gerät: ${fmtCalc(inv.ersparnis_euro, 2)} €)`
            : inv.typ === 'waermepumpe' ? (d.wp_ersparnis_vorbehalt ?? undefined) : undefined,
        })
      }
      if ((inv.sonstige_ertraege_euro ?? 0) > 0) {
        rows.push({
          label: `${inv.bezeichnung} — Sonstige Erträge`,
          wert: inv.sonstige_ertraege_euro,
          color: 'text-green-600 dark:text-green-400',
          formel: 'Erfasst im Monatsabschluss als Position vom Typ "Ertrag"',
          ergebnis: `= ${fmtCalc(inv.sonstige_ertraege_euro, 2)} €`,
        })
      }
      return rows
    }),
    // G19-1: Basis-Positionen (Anlage-Ebene) — eigene Zeile neben den
    // Per-Investition-Zeilen. Reiner Zeilen-Ausweis: der Betrag steckt bereits
    // in d.sonstige_ertraege_euro (kein zweiter Posten, R15-5-Muster). Im
    // !hasPerInv-Fallback unten ist er im Aggregat enthalten — keine Extra-Zeile.
    ...(hasPerInv && (d.anlage_sonstige_ertraege_euro ?? 0) > 0 ? [{
      label: 'Anlage — Sonstige Erträge',
      wert: d.anlage_sonstige_ertraege_euro,
      color: 'text-green-600 dark:text-green-400',
      formel: 'Erfasst in den Monatsdaten als Position vom Typ "Ertrag" (Anlage-Ebene)',
      ergebnis: `= ${fmtCalc(d.anlage_sonstige_ertraege_euro, 2)} €`,
    } as TKontoPosten] : []),
    // Fallback-Aggregat ohne per-Inv-Daten: sonst weichen
    // T-Konto-Summe und Monatsergebnis auseinander.
    ...(!hasPerInv && (d.sonstige_ertraege_euro ?? 0) > 0 ? [{
      label: 'Sonstige Erträge',
      wert: d.sonstige_ertraege_euro,
      color: 'text-green-600 dark:text-green-400',
    } as TKontoPosten] : []),
    // ── Fallback: WP/eMob-Aggregate wenn kein per-Inv-Daten ──
    ...(!hasPerInv && d.wp_ersparnis_euro != null ? [{
      label: 'WP-Ersparnis vs. Alternative',
      wert: d.wp_ersparnis_euro,
      color: typColor('waermepumpe'),
      // B6/Y-3: Formel und Rechenweg kommen aus dem Backend (Layer-Ergebnis mit
      // Zusatzkosten und ohne Kühlstrom). Hier stand ein selbst gebauter Text mit
      // festem „÷ 0,9 × 10 ct" — ein Rechenweg, der nie der gerechnete war (A6, P12).
      // ⚠ Wortgleich mit `WP_ERSPARNIS_FORMEL` im Backend — wer den einen
      // Text ändert, ändert den anderen mit (#411).
      formel: '(Wärme ÷ Wirkungsgrad × Preis Alternative + Zusatzkosten ÷ 12) − (Strom − Kühlstrom) × WP-Strompreis',
      berechnung: d.wp_ersparnis_berechnung ?? undefined,
      ergebnis: `= ${fmtCalc(d.wp_ersparnis_euro, 2)} €`,
      // Paket A (21.12.2026): derselbe Vorbehalt wie die Kachel (`KomponentenSektionen`), etwa «unvollständig».
      hinweis: d.wp_ersparnis_vorbehalt ?? undefined,
    } as TKontoPosten] : []),
    ...(!hasPerInv && d.emob_ersparnis_euro != null ? [{
      label: 'eMob-Ersparnis vs. Verbrenner',
      wert: d.emob_ersparnis_euro,
      color: 'text-purple-500',
      // N-555 (Nebenfund 2): hier stand „7 L/100km × 1,80 €/L" — zwei feste
      // Werte, mit denen seit dem Drift-Audit A2 nicht mehr gerechnet wird (die
      // Rechnung nimmt je Fahrzeug SEINEN Vergleichsverbrauch und den Benzinpreis
      // des Monats). ⚠ Wortgleich mit `EAUTO_ERSPARNIS_FORMEL` in `aktueller_monat/tkonto.py`.
      // N-672 (eine kWh ist einmal Geld): die PV-Ladung kostet den Preis der
      // Eigenverbrauchs-Ersparnis — sie steckt dort schon als Ersparnis.
      formel: '(km × Verbrauch × Benzinpreis) − Netzladung × Strompreis − PV-Ladung × Preis der Eigenverbrauchs-Ersparnis',
      berechnung: d.emob_km != null ? [
        d.emob_ersparnis_berechnung ?? `${fmt(d.emob_km, 0)} km × Vergleichsverbrauch × Benzinpreis`,
        d.emob_ladung_netz_kwh != null
          ? `− ${fmt(d.emob_ladung_netz_kwh, 1)} kWh Netz × ${fmtCalc(netzPreis, 2)} ct`
          : `− ${fmt(d.emob_ladung_kwh, 1)} kWh × ${fmtCalc(netzPreis, 2)} ct`,
        d.emob_ladung_pv_kwh != null
          ? `− ${fmt(d.emob_ladung_pv_kwh, 1)} kWh PV × ${fmtCalc(d.ev_preis_cent ?? netzPreis, 2)} ct (Preis der Eigenverbrauchs-Ersparnis)`
          : null,
      ].filter(Boolean).join('\n') : undefined,
      ergebnis: `= ${fmtCalc(d.emob_ersparnis_euro, 2)} €`,
    } as TKontoPosten] : []),
  ]

  const sollPosten: TKontoPosten[] = [
    {
      label: 'Netzbezug-Kosten',
      wert: d.netzbezug_kosten_euro ?? 0,
      vjWert: vj?.netzbezug_kosten_euro,
      color: 'text-red-500',
      formel: 'Netzbezug × Arbeitspreis + Grundpreis',
      berechnung: d.netzbezug_kwh != null && netzPreis != null ? [
        `${fmt(d.netzbezug_kwh, 1)} kWh × ${fmtCalc(netzPreis, 2)} ct/kWh + Grundpreis`,
        d.netzbezug_durchschnittspreis_cent != null
          ? '(eingetragener Ø des Monats)'
          : d.netzbezug_preis_zeittarif
            ? '(Zeittarif, über die Stunden gewichtet)'
            : null,
      ].filter(Boolean).join('\n') : undefined,
      ergebnis: `= ${fmtCalc(d.netzbezug_kosten_euro, 2)} €`,
      // R15-5b: nachrichtlicher Ausweis — die Netzladung des Speichers steckt
      // bereits in diesen Kosten (Hauszähler), KEIN zusätzlicher Posten.
      // Hier bewusst `> 0`: „davon Batterieladung Netz: 0,00 €" wäre eine
      // Aufgliederung ohne Inhalt. Die Kennzahlen-Kachel zeigt die 0 dagegen,
      // weil dort die Abwesenheit selbst die Information ist.
      hinweis: (d.speicher_ladung_netz_kosten_euro ?? 0) > 0
        ? `davon Batterieladung Netz: ${fmtCalc(d.speicher_ladung_netz_kosten_euro, 2)} € (${fmt(d.speicher_ladung_netz_kwh, 1)} kWh)`
        : undefined,
    },
    // ── USt auf den Eigenverbrauch (Regelbesteuerung) — Posten der Ergebnis-Leiter (E2/G4, 03.10.2026) ──
    // Ohne diese Zeile wich die Hauptbuch-Summe bei Regelbesteuerung um genau diesen Betrag vom
    // Monatsergebnis ab. Satz und Grundlage kommen als Satz aus der Antwort (`services/ust_satz.py`).
    ...((d.ust_eigenverbrauch_euro ?? 0) > 0 ? [{
      label: 'USt auf Eigenverbrauch',
      wert: d.ust_eigenverbrauch_euro!,
      vjWert: vj?.ust_eigenverbrauch_euro,
      color: 'text-red-500',
      formel: 'Eigenverbrauch × Selbstkosten je kWh des Jahres × USt-Satz (§ 3 Abs. 1b UStG)',
      berechnung: d.ust_herleitung ?? undefined,
      ergebnis: `= ${fmtCalc(d.ust_eigenverbrauch_euro, 2)} €`,
    } as TKontoPosten] : []),
    // ── Dienstliche Ladekosten — Posten der Ergebnis-Leiter (N-633, 05.10.2026), nur wenn ≠ 0 ──
    // Ohne diese Zeile lag das Hauptbuch bei einem Dienstwagen um genau diesen Betrag neben dem Monatsergebnis. Er
    // steht NICHT in den Sonstigen Ausgaben darunter (die gehen in den Kapitaleinsatz, F-19).
    ...((d.dienstliche_ladekosten_euro ?? 0) !== 0 ? [{
      label: DIENSTLICHE_LADEKOSTEN_LABEL,
      wert: d.dienstliche_ladekosten_euro!,
      vjWert: vj?.dienstliche_ladekosten_euro,
      color: 'text-red-500',
      formel: DIENSTLICHE_LADEKOSTEN_HINWEIS,
      // A6: Mengen × Preise aus der Antwort; im Jahres-T-Konto leer (Σ über Monate mit je eigenem Preis).
      berechnung: d.dienstliche_ladekosten_berechnung ?? undefined,
      ergebnis: `= ${fmtCalc(d.dienstliche_ladekosten_euro, 2)} €`,
    } as TKontoPosten] : []),
    // ── Betriebskosten: per Investition wenn Daten da, sonst Aggregat ──
    ...(hasPerInv
      ? fins
          .filter(inv => inv.betriebskosten_monat_euro > 0)
          .map(inv => ({
            label: `${inv.bezeichnung} — Betriebskosten`,
            wert: inv.betriebskosten_monat_euro,
            color: 'text-amber-600',
            formel: istJahr
              ? 'Σ der Monats-Zwölftel (Betriebskosten/Jahr ÷ 12)'
              : 'Betriebskosten/Jahr ÷ 12',
            // A6: der Jahresbetrag kommt aus derselben Antwort
            // (`betriebskosten_jahr_euro`) und stand bis 2026-09-13 auf keiner
            // Fläche. Im Jahres-T-Konto bleibt das Feld leer (Jahresroute) —
            // dort ist der Betrag daneben die Σ über die Monate, „÷ 12" führte
            // dann auf eine andere Zahl.
            berechnung: inv.betriebskosten_jahr_euro
              ? `${fmtCalc(inv.betriebskosten_jahr_euro, 2)} €/Jahr ÷ 12`
              : undefined,
            ergebnis: `= ${fmtCalc(inv.betriebskosten_monat_euro, 2)} €`,
          } as TKontoPosten))
      : (d.betriebskosten_anteilig_euro ?? 0) > 0 ? [{
          label: 'Betriebskosten (anteilig)',
          wert: d.betriebskosten_anteilig_euro!,
          color: 'text-amber-600',
          formel: istJahr
            ? 'Σ der Monats-Zwölftel aller aktiven Investitionen'
            : 'Σ (Betriebskosten/Jahr ÷ 12) aller aktiven Investitionen',
          // A6: Diese Zeile erscheint GENAU DANN, wenn es keine
          // Per-Investition-Zeilen gibt (`hasPerInv === false`) — der Anwender
          // sieht die Summanden nirgends sonst. Σ Jahresbeträge und ihre Anzahl
          // kommen deshalb aus derselben Antwort; im Jahres-Aggregat fehlen sie
          // bewusst (eine Σ über zwölf Monate hätte den Jahresbetrag zwölffach).
          berechnung: d.betriebskosten_anteilig_jahr_euro != null && d.betriebskosten_anteilig_anzahl
            ? `${fmtCalc(d.betriebskosten_anteilig_jahr_euro, 2)} €/Jahr ÷ 12 (${d.betriebskosten_anteilig_anzahl} ${d.betriebskosten_anteilig_anzahl === 1 ? 'Investition' : 'Investitionen'})`
            : undefined,
          ergebnis: `= ${fmtCalc(d.betriebskosten_anteilig_euro, 2)} €`,
        } as TKontoPosten] : []
    ),
    // ── Per-Investition: Sonstige Ausgaben (Reparaturen, THG-Quote als Ausgabe etc.) ──
    ...(hasPerInv
      ? fins
          .filter(inv => (inv.sonstige_ausgaben_euro ?? 0) > 0)
          .map(inv => ({
            label: `${inv.bezeichnung} — Sonstige Ausgaben`,
            wert: inv.sonstige_ausgaben_euro,
            color: 'text-red-500',
            formel: 'Erfasst im Monatsabschluss als Position vom Typ "Ausgabe"',
            ergebnis: `= ${fmtCalc(inv.sonstige_ausgaben_euro, 2)} €`,
          } as TKontoPosten))
      // Fallback ohne per-Inv-Daten: Aggregat aus cockpit/komponenten
      // (enthält seit G19-1 auch die Basis-Positionen — keine Extra-Zeile)
      : (sonderkosten ?? 0) > 0 ? [{
          label: 'Sonderkosten',
          wert: sonderkosten!,
          color: 'text-red-500',
        } as TKontoPosten] : []
    ),
    // G19-1: Basis-Positionen (Anlage-Ebene) — Zeilen-Ausweis wie im Haben-Teil.
    ...(hasPerInv && (d.anlage_sonstige_ausgaben_euro ?? 0) > 0 ? [{
      label: 'Anlage — Sonstige Ausgaben',
      wert: d.anlage_sonstige_ausgaben_euro,
      color: 'text-red-500',
      formel: 'Erfasst in den Monatsdaten als Position vom Typ "Ausgabe" (Anlage-Ebene)',
      ergebnis: `= ${fmtCalc(d.anlage_sonstige_ausgaben_euro, 2)} €`,
    } as TKontoPosten] : []),
  ]

  // Summen aus tatsächlich angezeigten Zeilen berechnen
  const rawSoll  = sollPosten.reduce((s, p) => s + p.wert, 0)
  const rawHaben = habenPosten.reduce((s, p) => s + p.wert, 0)
  const nettoT   = rawHaben - rawSoll   // T-Konto-Gewinn aus Zeilen
  const gewinnSeite = nettoT >= 0 ? 'soll' : 'haben'
  const sumSoll  = rawSoll  + Math.max(0,  nettoT)
  const sumHaben = rawHaben + Math.max(0, -nettoT)



  return { vj, habenPosten, sollPosten, rawSoll, rawHaben, nettoT, gewinnSeite, sumSoll, sumHaben }
}

export function TKonto({ d, sonderkosten = null }: { d: AktuellerMonatResponse; sonderkosten?: number | null }) {
  const { vj, habenPosten, sollPosten, rawSoll, rawHaben, nettoT, gewinnSeite, sumSoll, sumHaben } =
    baueTKonto(d, sonderkosten)

  // VJ-Summen: die Herleitung des Vorjahres-Ergebnisses in Kontenform — Posten mit positivem Betrag ins HABEN,
  // mit negativem ins SOLL, das Ergebnis auf die schwächere Seite (dieselbe Bilanzregel wie oben). Bis 03.10.2026
  // standen hier Teilsummen aus `gesamtnettoertrag_euro` (ohne Betriebskosten, Sonstiges, USt) — eine VJ-Summe,
  // die zu keinem Vorjahres-Hauptbuch passte.
  const vjErg = vj?.ergebnis_euro ?? null
  const vjWerte = vj?.ergebnis_herleitung?.ergebnis.eingesetzte_werte ?? null
  const vjHabenRoh = vjWerte ? vjWerte.reduce((s, w) => s + Math.max(0, w.betrag_euro ?? 0), 0) : null
  const vjSollRoh = vjWerte ? vjWerte.reduce((s, w) => s + Math.max(0, -(w.betrag_euro ?? 0)), 0) : null
  const vjSumSoll  = vjErg != null && vjSollRoh != null ? vjSollRoh + Math.max(0, vjErg) : null
  const vjSumHaben = vjErg != null && vjHabenRoh != null ? vjHabenRoh + Math.max(0, -vjErg) : null

  return (
    <div className="mt-3">
      <div className="rounded-xl border border-gray-200 dark:border-gray-700">

        {/* Eine einzige Tabelle: 9 Spalten = 4 SOLL + 1 Trennlinie + 4 HABEN */}
        {(() => {
          const maxRows = Math.max(
            sollPosten.length + 1 + (gewinnSeite === 'soll' ? 1 : 0),
            habenPosten.length + 1 + (gewinnSeite === 'haben' ? 1 : 0),
          )
          // SOLL-Zeilen: Posten + Leerzeile + ggf. Gewinn
          const sollRows: (TKontoPosten | null | 'empty' | 'ergebnis')[] = [
            ...sollPosten,
            'empty',
            ...(gewinnSeite === 'soll' ? ['ergebnis' as const] : []),
          ]
          const habenRows: (TKontoPosten | null | 'empty' | 'ergebnis')[] = [
            ...habenPosten,
            'empty',
            ...(gewinnSeite === 'haben' ? ['ergebnis' as const] : []),
          ]
          // Auf gleiche Länge auffüllen
          while (sollRows.length < maxRows) sollRows.push(null)
          while (habenRows.length < maxRows) habenRows.push(null)

          const tdDiv = 'w-0 p-0 border-l border-gray-200 dark:border-gray-700'

          const renderCell = (item: TKontoPosten | null | 'empty' | 'ergebnis', seite: 'soll' | 'haben') => {
            if (item === null) return <><td /><td /><td /><td /></>
            if (item === 'empty') return <><td className="py-1" colSpan={4} /></>
            if (item === 'ergebnis') {
              const isGewinn = seite === 'soll'
              return <>
                <td className="py-2 pl-4 pr-2 font-bold text-gray-900 dark:text-white border-b border-gray-200 dark:border-gray-600">
                  <FormelTooltip formel={ERGEBNIS_FORMEL} berechnung={ERGEBNIS_ABGRENZUNG}>
                    {isGewinn ? 'Gewinn (Haushalt)' : 'Verlust (Haushalt)'}
                  </FormelTooltip>
                </td>
                <td className={`py-2 pr-3 text-right tabular-nums whitespace-nowrap font-bold border-b border-gray-200 dark:border-gray-600 ${isGewinn ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}>
                  {fmtCalc(Math.abs(nettoT), 2)} €
                </td>
                <td className="py-2 pr-2 text-right tabular-nums whitespace-nowrap text-xs text-gray-400 dark:text-gray-500 border-b border-gray-200 dark:border-gray-600">
                  {vjErg != null ? `VJ: ${fmtCalc(vjErg, 2)} €` : ''}
                </td>
                <td className="py-2 pr-4 text-right whitespace-nowrap border-b border-gray-200 dark:border-gray-600">
                  {vjErg != null ? <Δ a={nettoT} b={vjErg} /> : null}
                </td>
              </>
            }
            // Normaler Posten
            return <>
              <td className="py-2 pl-4 pr-2 text-gray-700 dark:text-gray-300 border-b border-gray-100 dark:border-gray-700/50">
                {item.formel
                  ? <FormelTooltip formel={item.formel} berechnung={item.berechnung} ergebnis={item.ergebnis}>{item.label}</FormelTooltip>
                  : item.label}
                {/* Nachrichtlicher Zusatz (§51-Verlust, „davon Batterieladung Netz"):
                    stand bisher NUR in der Mobil-Tabelle — am Desktop war er unsichtbar. */}
                {item.hinweis && (
                  <span className="block text-xs text-gray-400 dark:text-gray-500">{item.hinweis}</span>
                )}
              </td>
              <td className={`py-2 pr-3 text-right tabular-nums whitespace-nowrap font-semibold border-b border-gray-100 dark:border-gray-700/50 ${item.color}`}>
                {fmtCalc(item.wert, 2)} €
              </td>
              <td className="py-2 pr-2 text-right tabular-nums whitespace-nowrap text-xs text-gray-400 dark:text-gray-500 border-b border-gray-100 dark:border-gray-700/50">
                {item.vjWert != null ? `VJ: ${fmtCalc(item.vjWert, 2)} €` : ''}
              </td>
              <td className="py-2 pr-4 text-right whitespace-nowrap border-b border-gray-100 dark:border-gray-700/50">
                {item.vjWert != null ? <Δ a={item.wert} b={item.vjWert} inv={seite === 'soll'} /> : null}
              </td>
            </>
          }

          const thSoll = "px-4 py-2 text-left text-xs font-bold text-red-700 dark:text-red-400 uppercase tracking-wider bg-red-50 dark:bg-red-900/20"
          const thHaben = "px-4 py-2 text-left text-xs font-bold text-green-700 dark:text-green-400 uppercase tracking-wider bg-green-50 dark:bg-green-900/20"
          const sumRow = "bg-gray-100 dark:bg-gray-700/60 border-t-2 border-gray-300 dark:border-gray-600"

          return (
            <>
              {/* ── Desktop: SOLL | HABEN nebeneinander ── */}
              <table className="hidden sm:table w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-200 dark:border-gray-600">
                    <th colSpan={4} className={thSoll}>SOLL — Kosten</th>
                    <th className="w-0 p-0 border-l border-gray-200 dark:border-gray-700" aria-hidden="true" />
                    <th colSpan={4} className={thHaben}>HABEN — Erlöse + Einsparungen</th>
                  </tr>
                </thead>
                <tbody>
                  {sollRows.map((s, i) => (
                    <tr key={i} className="hover:bg-gray-50 dark:hover:bg-gray-700/20 transition-colors">
                      {renderCell(s, 'soll')}
                      <td className={tdDiv} />
                      {renderCell(habenRows[i], 'haben')}
                    </tr>
                  ))}
                  <tr className={sumRow}>
                    <td className="py-2 pl-4 pr-2 text-xs font-bold text-gray-600 dark:text-gray-400 uppercase tracking-wider">Σ Soll</td>
                    <td className="py-2 pr-3 text-right tabular-nums whitespace-nowrap font-bold text-gray-900 dark:text-white">{fmtCalc(sumSoll, 2)} €</td>
                    <td className="py-2 pr-2 text-right tabular-nums whitespace-nowrap text-xs text-gray-400 dark:text-gray-500">{vjSumSoll != null ? `VJ: ${fmtCalc(vjSumSoll, 2)} €` : ''}</td>
                    <td className="py-2 pr-4 text-right whitespace-nowrap">{vjSumSoll != null ? <Δ a={sumSoll} b={vjSumSoll} inv /> : null}</td>
                    <td className={tdDiv} />
                    <td className="py-2 pl-4 pr-2 text-xs font-bold text-gray-600 dark:text-gray-400 uppercase tracking-wider">Σ Haben</td>
                    <td className="py-2 pr-3 text-right tabular-nums whitespace-nowrap font-bold text-gray-900 dark:text-white">{fmtCalc(sumHaben, 2)} €</td>
                    <td className="py-2 pr-2 text-right tabular-nums whitespace-nowrap text-xs text-gray-400 dark:text-gray-500">{vjSumHaben != null ? `VJ: ${fmtCalc(vjSumHaben, 2)} €` : ''}</td>
                    <td className="py-2 pr-4 text-right whitespace-nowrap">{vjSumHaben != null ? <Δ a={sumHaben} b={vjSumHaben} /> : null}</td>
                  </tr>
                </tbody>
              </table>

              {/* ── Mobile: Gewinn-und-Verlust-Rechnung (kompaktes 2-Spalten-Layout) ── */}
              <div className="sm:hidden">
                {(() => {
                  // Mobile-Renderer: Label links, Wert + VJ + Badge gestapelt rechts.
                  // Spart Breite gegenüber 4-Spalten-Layout, hält Inhalt im Card-Rahmen.
                  const mobileRow = (
                    label: React.ReactNode,
                    wert: number | null | undefined,
                    vjWert: number | null | undefined,
                    color: string,
                    bold: boolean,
                    inv: boolean,
                    rowClass = '',
                  ) => (
                    <tr className={rowClass || 'hover:bg-gray-50 dark:hover:bg-gray-700/20 transition-colors'}>
                      <td className={`py-2 pl-2 pr-2 text-gray-700 dark:text-gray-300 border-b border-gray-100 dark:border-gray-700/50 ${bold ? 'text-xs font-bold text-gray-600 dark:text-gray-400 uppercase tracking-wider' : ''}`}>
                        {label}
                      </td>
                      <td className="py-2 pr-2 text-right border-b border-gray-100 dark:border-gray-700/50 align-top">
                        <div className={`tabular-nums whitespace-nowrap ${bold ? 'font-bold text-gray-900 dark:text-white' : `font-semibold ${color}`}`}>
                          {fmtCalc(wert ?? 0, 2)} €
                        </div>
                        {vjWert != null && (
                          <div className="flex items-center gap-1 justify-end mt-0.5 text-[11px] text-gray-400 dark:text-gray-500 tabular-nums whitespace-nowrap">
                            <span>VJ: {fmtCalc(vjWert, 2)} €</span>
                            <Δ a={wert} b={vjWert} inv={inv} />
                          </div>
                        )}
                      </td>
                    </tr>
                  )
                  return <>
                    {/* Kosten */}
                    <table className="w-full text-sm table-fixed">
                      <colgroup>
                        <col className="w-1/2" />
                        <col className="w-1/2" />
                      </colgroup>
                      <thead>
                        <tr className="border-b border-gray-200 dark:border-gray-600">
                          <th colSpan={2} className={thSoll}>Kosten</th>
                        </tr>
                      </thead>
                      <tbody>
                        {sollPosten.map((s, i) => (
                          <React.Fragment key={i}>
                            {mobileRow(
                              <>
                                {s.formel
                                  ? <FormelTooltip formel={s.formel} berechnung={s.berechnung} ergebnis={s.ergebnis}>{s.label}</FormelTooltip>
                                  : s.label}
                                {s.hinweis && (
                                  <span className="block text-xs text-gray-400 dark:text-gray-500">{s.hinweis}</span>
                                )}
                              </>,
                              s.wert, s.vjWert, s.color, false, true,
                            )}
                          </React.Fragment>
                        ))}
                        {mobileRow('Summe Kosten', rawSoll, vjSollRoh, '', true, true, sumRow)}
                      </tbody>
                    </table>
                    {/* Erlöse + Einsparungen */}
                    <table className="w-full text-sm table-fixed border-t-2 border-gray-300 dark:border-gray-600">
                      <colgroup>
                        <col className="w-1/2" />
                        <col className="w-1/2" />
                      </colgroup>
                      <thead>
                        <tr className="border-b border-gray-200 dark:border-gray-600">
                          <th colSpan={2} className={thHaben}>Erlöse + Einsparungen</th>
                        </tr>
                      </thead>
                      <tbody>
                        {habenPosten.map((h, i) => (
                          <React.Fragment key={i}>
                            {mobileRow(
                              h.formel
                                ? <FormelTooltip formel={h.formel} berechnung={h.berechnung} ergebnis={h.ergebnis}>{h.label}</FormelTooltip>
                                : h.label,
                              h.wert, h.vjWert, h.color, false, false,
                            )}
                          </React.Fragment>
                        ))}
                        {mobileRow(
                          'Summe Erträge',
                          rawHaben,
                          // VJ: die Erträge der Vorjahres-Leiter (dieselbe Summe wie am Desktop) — bis
                          // 03.10.2026 nur Einspeise-Erlös + EV-Ersparnis, ohne WP/E-Mob/Sonstiges.
                          vjHabenRoh,
                          '', true, false, sumRow,
                        )}
                      </tbody>
                    </table>
                    {/* Netto-Ergebnis */}
                    <table className="w-full text-sm table-fixed border-t-2 border-gray-400 dark:border-gray-500">
                      <colgroup>
                        <col className="w-1/2" />
                        <col className="w-1/2" />
                      </colgroup>
                      <tbody>
                        <tr className="bg-gray-100 dark:bg-gray-700/60">
                          <td className="py-2 pl-2 pr-2 text-sm font-bold text-gray-900 dark:text-white uppercase tracking-wider">
                            <FormelTooltip formel={ERGEBNIS_FORMEL} berechnung={ERGEBNIS_ABGRENZUNG}>
                              {nettoT >= 0 ? 'Gewinn (Haushalt)' : 'Verlust (Haushalt)'}
                            </FormelTooltip>
                          </td>
                          <td className="py-2 pr-2 text-right align-top">
                            <div className={`tabular-nums whitespace-nowrap font-bold ${nettoT >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}>
                              {fmtCalc(Math.abs(nettoT), 2)} €
                            </div>
                            {vjErg != null && (
                              <div className="flex items-center gap-1 justify-end mt-0.5 text-[11px] text-gray-400 dark:text-gray-500 tabular-nums whitespace-nowrap">
                                <span>VJ: {fmtCalc(vjErg, 2)} €</span>
                                <Δ a={nettoT} b={vjErg} />
                              </div>
                            )}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </>
                })()}
              </div>
            </>
          )
        })()}
      </div>

      {/* Tarif-Info */}
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-400 dark:text-gray-500 px-1">
        {/* E4 (R3b, Regel-0a-STUFE-3-AUSNAHME, Gernot 2026-07-05): flexibler
            Ø-Netzbezugspreis bewusst BLAU hervorgehoben (Hinweis „eingetragener Ø
            gilt" — dynamischer Tarif oder Tarifwechsel im Monat, N-887) statt Strompreis-Purple — dokumentierte Ausnahme (Style-Guide-
            Ausnahmen-Liste); Zwilling in v4/MonatRahmen.tsx. */}
        {d.netzbezug_durchschnittspreis_cent != null
          ? <span>Netzbezug Ø <span className="text-blue-500 font-medium">{fmtCalc(d.netzbezug_durchschnittspreis_cent, 2)} ct/kWh</span> (eingetragen)</span>
          : d.netzbezug_preis_cent != null && (
            d.netzbezug_preis_zeittarif
              ? <span>Netzbezug Ø <span className="text-blue-500 font-medium">{fmtCalc(d.netzbezug_preis_cent, 2)} ct/kWh</span> (HT/NT)</span>
              : <span>Netzbezug {fmtCalc(d.netzbezug_preis_cent, 2)} ct/kWh{d.netzbezug_preis_herkunft === 'vorbelegung' ? ' (Vorbelegung, kein Tarif hinterlegt)' : ''}</span>
          )
        }
        {d.einspeise_preis_cent != null && <span>Einspeisung {fmtCalc(d.einspeise_preis_cent, 2)} ct/kWh</span>}
      </div>
    </div>
  )

}
