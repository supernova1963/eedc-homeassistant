import type { StundenRaster } from '../lib/stundenBereich'
import { api } from './client'
import type { WpGeraetZeile, WpMoeglichZeile } from './aktuellerMonat'

export interface SerieInfo {
  key: string
  label: string
  typ: string       // z.B. "sonstiges", "pv-module", "virtual"
  kategorie: string // z.B. "sonstige", "pv", "netz"
  seite: string     // "quelle" | "senke" | "bidirektional"
  /** HP-1: an einem Kanal-Tag ist dem Gerät ein Zähler zugeordnet (HA oder MQTT) — fehlt sein Tageswert, bleibt er «—»
   *  (kein Rückfall auf die Stunden-Σ der Leistung). Nur `/stunden`. */
  zaehler?: boolean
}

export interface StundenWert {
  stunde: number
  pv_kw: number | null
  verbrauch_kw: number | null
  einspeisung_kw: number | null
  netzbezug_kw: number | null
  batterie_kw: number | null
  waermepumpe_kw: number | null
  wallbox_kw: number | null
  ueberschuss_kw: number | null
  defizit_kw: number | null
  temperatur_c: number | null
  globalstrahlung_wm2: number | null
  soc_prozent: number | null
  komponenten: Record<string, number> | null
  // WP-Kompressor-Starts in dieser Stunde (Summe über alle WPs der Anlage, Issue #136)
  wp_starts_anzahl: number | null
  // WP-Betriebsstunden in dieser Stunde (Summe über alle WPs der Anlage, Issue #238)
  wp_betriebsstunden: number | null
  /** Zählerlücken wie HA (R2): `{achse: n}` nur für Achsen, deren Menge in
   *  dieser Zeile n > 1 reale Stunden trägt — HA hatte die Stunden davor nicht
   *  geschrieben, die Energie steht hier wie im HA-Energie-Dashboard. Fehlt
   *  bzw. `null` im Regelfall. Achsen: pv · einspeisung · netzbezug · batterie
   *  · waermepumpe · wallbox · sonstige. N-799: nach einem Stillstand der ganzen
   *  Erfassung trägt die Nachtragszeile n = k + 1 und jede Stunde des Stillstands
   *  n = 0 (keine eigene Menge, `zeileOhneEigeneMenge`). */
  spannen?: Record<string, number> | null
  /** HA-Bauform S4 (S4-E2 A): was `stunde` meint — `"beginn"` = `[h, h+1)` (Kanal-Tag),
   *  `"ende"` = Backward-Slot `[h−1, h)` (Bestandstag). Beschriftung über `stundenBereich`. */
  raster?: StundenRaster
}

export interface StundenAntwort {
  stunden: StundenWert[]
  serien: SerieInfo[]
  /** N-553: jüngster GEMESSENER Ladestand des Tages, ungepaart.
   *  Nicht `stunden[at(-1)].soc_prozent` — dort steht der Stand, der zur
   *  Backward-Stunde der Zeile gehört. Für „Stand am Tagesende" ist der
   *  jüngste Messwert gemeint; sein Intervall liegt backward schon im
   *  Folgetag und fehlt deshalb in der Liste. */
  soc_zuletzt_prozent?: number | null
}

export interface TagesZusammenfassung {
  datum: string
  ueberschuss_kwh: number | null
  defizit_kwh: number | null
  peak_pv_kw: number | null
  peak_netzbezug_kw: number | null
  peak_einspeisung_kw: number | null
  batterie_vollzyklen: number | null
  temperatur_min_c: number | null
  temperatur_max_c: number | null
  strahlung_summe_wh_m2: number | null
  /** N-384: der NENNER der Performance Ratio (Einstrahlung auf die Modulfläche,
   *  kWp-gewichtet). `null` bei Tagen von vor der Spalte — dann darf KEINE
   *  Bezugsgröße angezeigt werden, insbesondere nicht `strahlung_summe_wh_m2`
   *  (das ist die horizontale Strahlung und steht nicht in der PR-Formel). */
  gti_summe_wh_m2: number | null
  performance_ratio: number | null
  stunden_verfuegbar: number
  datenquelle: string | null
  komponenten_kwh: Record<string, number> | null
  // Per-Komponente Counter pro Tag (z.B. WP-Kompressor-Starts, Issue #136)
  // Form: { wp_starts_anzahl: { "<inv_id>": <int> } }
  komponenten_starts: Record<string, Record<string, number>> | null
  // Börsenpreis / Negativpreis (§51 EEG)
  boersenpreis_avg_cent: number | null
  boersenpreis_min_cent: number | null
  negative_preis_stunden: number | null
  einspeisung_neg_preis_kwh: number | null
}

/** Befund des Daten-Checkers, der einen fehlenden Wert erklärt (Symbol «siehe Daten-Checker»): Code für den Sprung,
 *  Schwere für die Farbe, eine Zeile Text — alles aus dem Backend, der Client bildet nichts davon. */
export interface BefundVerweis {
  code: string
  schwere: 'error' | 'warning' | 'info' | 'ok'
  zeile: string
}

/**
 * Tageszeile für die Werte/Tabelle-Embed-Sicht in Tagesgranularität
 * (IA v4 E3, Cockpit/Monat). Feldnamen sind deckungsgleich mit den
 * Registry-Keys (`lib/werte`), damit `getTagWert` direkt `row[key]` liest.
 * Backend: GET /energie-profil/{id}/tage-werte (additiv zur Monatsbilanz).
 */
export interface TagWerte {
  datum: string
  stunden_verfuegbar: number
  datenquelle: string | null
  /** Zählerlücken wie HA (R4/R9): `{achse: kWh}` einer Achse, auf der eine
   *  Menge verworfen wurde (Deckel oder negatives Zähler-Delta) — das Einzige,
   *  was eedc an einem Tag markiert. `{}` = neue Regel, nichts verworfen;
   *  `null` = Tag von vor dem Umbau. Der Hinweis „Verfügbare Energie" (N-94)
   *  feuert nur, wenn hier eine Achse steht. */
  verworfen?: Record<string, number> | null
  /** N-567: `{achse: kWh}` der Stunden, die der Deckel nur dank seines Fensters durchließ
   *  (Nachtrag nach Nullstunden). In den Summen enthalten — eedc folgt HA; keine Anzeigeregel,
   *  der Daten-Checker nennt die Tage. `null` = kein Nachtrag. */
  nachtrag?: Record<string, number> | null
  /** Symbol «siehe Daten-Checker» am «—» eines Werts: `{feld: Befund}` für die Werte `erzeugung`, `einspeisung`,
   *  `netzbezug`, deren Zähler am Tag keine Zeile führt und deren Tag ein Befund des Daten-Checkers nennt.
   *  Das Backend entscheidet mit der Regel des Befunds; `null` = kein Symbol. */
  verweise?: Record<string, BefundVerweis> | null
  // Energie (kWh).
  // `erzeugung`/`eigenverbrauch` sind `null`, wenn für den Tag keine Stunde
  // einen PV-Wert trug — etwa wenn die PV nur als Anlagen-Aggregat gepflegt
  // ist: das versorgt die Monatswerte, nicht die Tagesebene. Eine 0 wäre dort
  // „nichts erzeugt" statt „nicht gemessen", und beim Eigenverbrauch entstand
  // aus der Differenz zur gemessenen Einspeisung sogar ein negativer Wert.
  erzeugung: number | null
  // R17/Verlauf-Vergleich: PV-Anlage vs. BKW getrennt (Σ == PV+BKW-Anteil). `null` ohne Schlüssel am Tag (kein
  // Zähler oder keine Zeile der Quelle); eine 0 mit Zeile bleibt 0.
  pv_anlage: number | null
  bkw: number | null
  eigenverbrauch: number | null
  // Ebenso `null`, wenn die Achse an keiner Stunde des Tages einen Wert trug.
  // Vorher standen hier `0`-Werte neben einem korrekten „—" der PV-Spalte
  // derselben Zeile (Striker, T89667 #162). `direktverbrauch` braucht PV und
  // Verbrauch.
  einspeisung: number | null
  netzbezug: number | null
  gesamtverbrauch: number | null
  direktverbrauch: number | null
  // Quoten (%)
  autarkie: number | null
  evQuote: number | null
  spezErtrag: number | null
  // Speicher
  speicher_ladung: number | null
  speicher_entladung: number | null
  /** #110: V2H-Rückspeisung des E-Autos ins Haus (Tagesgröße aus dem Zählerpfad, steckt in Eigen-/Gesamtverbrauch
   *  und Autarkie). `null` = der Tag hat keinen V2H-Wert. Optional: ältere Server liefern das Feld nicht. */
  v2h_entladung?: number | null
  /** Teil 2u «Netzstrom über den Speicher»: mit Netzlade-Zähler die Netzladung des Tages, der Netz-Anteil der Entladung
   *  (kein Eigenverbrauch, kein Beitrag zur Autarkie) und der Netzbezug ohne die Netzladung — Eigenverbrauch + Netzbezug
   *  direkt + Netzstrom über den Speicher = Gesamtverbrauch. `null` ohne Zähler; optional für ältere Server. */
  speicher_netzladung?: number | null
  netzstrom_ueber_speicher?: number | null
  netzbezug_direkt?: number | null
  /** Teil 2u: die Kappung bei 0 hat gegriffen (der Speicher lud mehr, als die PV übrig hatte) — der Rechenweg nennt sie. */
  bilanz_gekappt?: boolean | null
  /** Vollzyklen des Tages = Entladung ÷ Kapazität (Backend-SoT). */
  speicher_vollzyklen: number | null
  speicher_effizienz: number | null
  /**
   * Worauf der η des Tages beruht — gleiches Vokabular wie im Monat
   * (`soc_korrigiert` · `roh-unkorrigiert` · `keine-ladung` ·
   * `nicht-ermittelbar`). Ein Tag ist kein geschlossenes System: wer voll
   * beginnt und leer endet, entnimmt mehr, als er lädt. Ohne Ladestand am
   * Rand bleibt der Wert deshalb leer statt über 100 % zu stehen
   * (Melder Knallfrosch, Forum T89667 #163).
   */
  speicher_effizienz_quelle: string | null
  // Wärmepumpe (nur Strom je Tag)
  wp_strom: number | null
  /**
   * Sonstiges je Richtung (BHKW, Heizstab, Pool …). ⚠ Andere Quelle als im
   * Monat: der Tag kennt nur Geräte mit **eigenem Sensor/Zähler**. Wer sein
   * Sonstiges nur monatlich pflegt, sieht die Monatsspalte gefüllt und die
   * Tagesspalte leer — `null` heißt „für den Tag nicht gemessen", nicht 0.
   */
  sonstiges_erzeugung: number | null
  sonstiges_verbrauch: number | null
  // Finanzen (€)
  /** `null` ohne erfasste Einspeisung (HP-1, Regel Nr. 6 — kein «0,00 €» neben «— kWh»). */
  einspeise_erloes: number | null
  // `null`, wenn die zugrunde liegende Menge nicht erfasst ist — ein Betrag auf
  // einer Menge, die es nicht gibt, ist keine 0. Die beiden Summen erben die
  // Lücke ihres Summanden.
  ev_ersparnis: number | null
  netzbezug_kosten: number | null
  netto_ertrag: number | null
  netto_bilanz: number | null
  // CO₂
  /** `null`, wenn der Eigenverbrauch nicht erfasst ist — ohne ihn keine CO₂-Aussage. */
  co2_einsparung: number | null
  // Tag-native Zusatzmetriken (kein Monats-Pendant)
  ueberschuss_kwh: number | null
  defizit_kwh: number | null
  /** N-799: wie Direktverbrauch, Überschuss und Defizit entstanden sind — `null`/fehlend = jede Stunde gepaart,
   *  `fenster` = für die Stunden eines Erfassungs-Stillstands bzw. einer Lücke aus den Zählerständen gerechnet (Wert da,
   *  gekennzeichnet), `nicht_rechenbar` = die drei Werte sind `null`. `stundenpaarung_grund` ist der Satz dazu (Backend
   *  `services/energie_profil/stundenpaarung.py`); `mindest_netzladung_kwh` die Netzladung, die das Fenster mindestens
   *  trug, wenn der Überschuss auf die PV-Menge begrenzt ist. */
  stundenpaarung?: 'fenster' | 'nicht_rechenbar' | null
  stundenpaarung_grund?: string | null
  mindest_netzladung_kwh?: number | null
  peak_pv_kw: number | null
  peak_netzbezug_kw: number | null
  peak_einspeisung_kw: number | null
  /** Grundlast DIESER Nacht (Median der Stunden 0–4). `null`, wenn für den Tag
   *  keine einzige Nachtstunde gemessen wurde — der Total-Fall, kein 0-Wert. */
  grundlast_kw: number | null
  performance_ratio: number | null
  batterie_vollzyklen: number | null
  temperatur_min_c: number | null
  temperatur_max_c: number | null
  strahlung_summe_wh_m2: number | null
  /** N-384: der NENNER der Performance Ratio (Einstrahlung auf die Modulfläche,
   *  kWp-gewichtet). `null` bei Tagen von vor der Spalte — dann darf KEINE
   *  Bezugsgröße angezeigt werden, insbesondere nicht `strahlung_summe_wh_m2`
   *  (das ist die horizontale Strahlung und steht nicht in der PR-Formel). */
  gti_summe_wh_m2: number | null
  boersenpreis_avg_cent: number | null
  boersenpreis_min_cent: number | null
  negative_preis_stunden: number | null
  einspeisung_neg_preis_kwh: number | null
  /** Ertrag je Erzeuger-Investition (#350): Investitions-ID → Tages-kWh. Nur
   *  belegt, wo das Gerät einen eigenen Sensor hat — auf Tagesebene wird nichts
   *  nach kWp verteilt. Leer/fehlend heißt „nicht gemessen", nicht „0 kWh". */
  erzeuger_kwh?: Record<string, number> | null
  /**
   * #377 — Zählerstand je Verbrauchszähler (Investitions-ID → Stand) am Ende
   * dieses Tages. **Bestandsgröße**: nirgends mitsummiert, nicht Teil der
   * Bilanz. Fehlt ein Eintrag, wurde an dem Tag nichts abgelesen.
   */
  zaehler_stand?: Record<string, number> | null
  /** §9.2 — an Dritte abgegebene kWh des Tages (Backend `sonstiges_abgabe`); `null` = keine Abgabe gemessen. */
  sonstiges_abgabe?: number | null
  // ── Tabellen-Spalten (28.10.2026, Backend `tage_werte_zusatz.py`) — private, am Tag aktive Geräte; `null` = an dem
  // Tag kein Wert. Optional: ältere Server liefern die Felder nicht.
  /** Σ Wallbox-Ladung (Betrag), dieselbe Mischung wie die Karte «Heute» im Hub. */
  wallbox_ladung?: number | null
  /** Σ gefahrene km — am Tag der Rückkehr nach einer Zählerlücke trägt der Wert den Sprung (Lückenregel). */
  eauto_km?: number | null
  eauto_fahrverbrauch?: number | null
  /** Σ Ladevorgänge (Übergänge nach «lädt») an den Wallboxen. */
  ladevorgaenge?: number | null
  /** Wärmepumpen-Starts und Betriebszeit in ganzen Minuten (Tagessumme wie Cockpit → Monat). */
  wp_starts?: number | null
  wp_betriebszeit_min?: number | null
  // ── Wärmepumpen-Tagesreihe (29.10.2026) — nur mit `mitWaerme` (Query `mit_waerme=true`), sonst `null`; dieselben
  // Werte wie Cockpit → Monat (Route `waerme-verlauf`). Teuer über lange Zeiträume.
  /** Σ gemessene Wärme des Tages; ohne Wärmemengenzähler `null`. */
  wp_waerme?: number | null
  /** Gemessene Kälte des Tages. */
  wp_kaelte?: number | null
  /** Betriebsart-Strom — nur an Tagen mit Aufteilung. Heiz-/Warmwasserbetrieb (3.11.2026, #446): Teilmenge aus den
   *  Betriebsart-Stunden, nicht der Summand der getrennten Zähler (Monat `wp_strom_heizen`/`_warmwasser`). */
  wp_strom_heizbetrieb?: number | null
  wp_strom_warmwasserbetrieb?: number | null
  wp_strom_kuehlen?: number | null
  wp_strom_lueften?: number | null
  wp_strom_entfeuchten?: number | null
  wp_strom_nicht_aufgeteilt?: number | null
  /** Gemessener Heizstab-Strom (Zusatzheizung) des Tages — dieselbe Zahl wie Cockpit → Tag; ohne Zähler `null`. */
  wp_heizstab?: number | null
}

/**
 * Warum liegen für einen Tag keine Werte vor — und was hilft? (F-2)
 *
 * Der Grund kommt aus dem Backend (`services/energie_profil/tag_status.py`),
 * NICHT aus einer Client-eigenen Ableitung: der Client kennt weder das
 * Inbetriebnahme-Datum, noch die Zuordnung des Tages, noch ob Home Assistant
 * für ihn Werte hat. Eine zweite Wahrheit daneben wäre genau die Klasse, die
 * ADR-002 verhindert.
 *
 * `aktion_kind` ist gesetzt, **wo die Handlung wirkt**. Vor der Inbetriebnahme,
 * ohne Zuordnung oder ohne HA-Werte bleibt es leer — ein Knopf verspräche dort
 * eine Wirkung, die es nicht gibt.
 */
export interface TagStatus {
  datum: string
  /** `daten_vorhanden` · `zukunft` · `laeuft_noch` · `vor_inbetriebnahme` ·
   *  `keine_zuordnung` · `keine_ha_statistik` · `ha_ohne_werte` ·
   *  `luecke_ohne_reparaturweg` · `luecke_reparierbar` */
  lage: string
  meldung: string
  details?: string | null
  link?: string | null
  aktion_kind?: string | null
  aktion_label?: string | null
}

/**
 * Tages-Detailwerte (Cockpit/Tag), die NICHT in der Tages-Bilanz stehen, aber
 * snapshot-/TEP-genau pro Tag erhebbar sind (SPEC-COCKPIT-TAG-JAHR Abschnitt F,
 * D1 „maximal erheben"). Ein Aufruf je gewähltem Tag (`getTagDetail`). Felder
 * `null` = Sensor nicht gemappt / keine Daten → Frontend lässt sie weg.
 */
/** P-433-2b K3: Stunden je Zustand eines Geräts und Felds am Tag — fertig aus dem Backend (Layer
 *  `betriebsstunden.stunden_je_zustand`, Klartext `zustands_kanon.LABEL`); der Client rechnet nichts. */
export interface EmobBetriebZeile {
  investition_id: number
  typ: string
  /** `ladezustand` (Wallbox) · `ladezustand_fahrzeug` · `zu_hause` (E-Auto) */
  feld: string
  /** `{wert: Stunden}` in Lese-Reihenfolge der Karte, 0,1 h; eine gemessene 0 steht da. */
  stunden: Record<string, number>
  labels: Record<string, string>
  /** «Ladevorgänge heute» (nur Wallbox, nur mit Zähler-Zeile). */
  wechsel: number | null
}

/** P-433-2b K4: die Tagesmengen eines Geräts für die Karten «Heute» — fertig aus dem Backend (Kopfzahl über den Layer
 *  `pv_anteil_gemessen_prozent`, Fahrt aus den Kanal-Stunden); jeder Wert nur mit Wert, der Client rechnet nichts. */
export interface EmobHeuteZeile {
  investition_id: number
  typ: string
  /** Wallbox: Tageswert des Ladezählers · E-Auto: nur ohne deckende Wallbox. */
  ladung_kwh?: number | null
  /** Wallbox: gemessener PV-Ladezähler des Tages. */
  ladung_pv_kwh?: number | null
  /** Wallbox: Kopfzahl «PV-Anteil heute», nur mit beiden gemessenen Mengen. */
  pv_anteil_prozent?: number | null
  /** E-Auto: Gefahren heute (km). */
  km?: number | null
  /** E-Auto: Fahrverbrauch heute (kWh). */
  fahrverbrauch_kwh?: number | null
  /** Der Ladezähler ist zugeordnet, führt für den Tag aber keine Zeile: «Ladung heute» zeigt «—», keinen Live-Wert. */
  zaehler_ohne_zeile?: boolean | null
}

export interface TagDetail {
  datum: string
  wp_strom_heizen_kwh: number | null
  wp_strom_warmwasser_kwh: number | null
  /**
   * **Was dieser Tag wirklich abdeckt** (R-4/N-491) — der fertige Satz
   * „gemessen ab 11:00 Uhr", `null` am vollen Tag. Er entsteht am ersten Tag
   * nach einer Zuordnung und am laufenden Tag, wenn ein Tagesrand fehlt.
   *
   * ⛔ **Der Wortlaut kommt aus dem Layer** (`core/tageswert_grund.py`) —
   * eine TS-Kopie wäre die zweite Wahrheit, dieselbe Regel wie bei den drei
   * W-18-Gründen darunter.
   */
  wp_abdeckung_hinweis: string | null
  wp_heizung_kwh: number | null
  wp_warmwasser_kwh: number | null
  /** Wärme gesamt des Tages — **aus dem Backend**, nicht als Client-Summe.
   *  Der Kanon „Gesamtwert vor Summanden" steht im Layer
   *  (`waermepumpe_kennzahl.waerme_gesamt_kwh`); hier stand bis 26.08.2026
   *  seine zweite Hälfte als eigene Rechnung (W-9, ADR-001/S1). */
  wp_waerme_kwh: number | null
  /** Tages-Arbeitszahl samt Begründung — identisch zur Monatssicht (S1). */
  wp_jaz: number | null
  wp_jaz_grund: string | null
  wp_jaz_hinweis: string | null
  /**
   * Die beiden Zahlen, aus denen die Arbeitszahl **tatsächlich** entstanden ist
   * (kWh) — für die Herleitung an der Kachel.
   *
   * ⚠ Der Nenner ist **nicht** `wp_strom_kwh`: der funktionsfremde Anteil
   * (Kühlen, Lüften, Entfeuchten) ist abgezogen. Deshalb kommen beide Zahlen
   * aus dem Layer und werden hier **nicht** nachgerechnet.
   */
  wp_jaz_zaehler_kwh: number | null
  wp_jaz_nenner_kwh: number | null
  // N-348 — je Funktion, wie im Monat. Wert ODER Grund, nie beides null:
  // die geteilte Blockfabrik rendert die Zeile sonst gar nicht, und genau das
  // war der Befund (der Monat antwortete, der Tag schwieg).
  wp_jaz_heizen: number | null
  wp_jaz_heizen_grund: string | null
  wp_jaz_warmwasser: number | null
  wp_jaz_warmwasser_grund: string | null
  //  Kältemenge ÷ Kühlstrom des Tages — seit Bauschnitt 6 mit Tagespfad für
  //  die Kälte (bis dahin im Tag immer `null`). Wert ODER Grund, wie oben.
  wp_jaz_kuehlen: number | null
  wp_jaz_kuehlen_grund: string | null
  /** P-433-3 S3: Zähler und Nenner je Funktion aus dem Layer (nur mit Wert) — für die Herleitung in «Je Funktion». */
  wp_jaz_heizen_zaehler_kwh?: number | null
  wp_jaz_heizen_nenner_kwh?: number | null
  wp_jaz_warmwasser_zaehler_kwh?: number | null
  wp_jaz_warmwasser_nenner_kwh?: number | null
  wp_jaz_kuehlen_zaehler_kwh?: number | null
  wp_jaz_kuehlen_nenner_kwh?: number | null
  /** E1b — siehe {@link WpGeraetZeile}. */
  wp_jaz_ist_schranke?: boolean | null
  /** Der EINE Satz unter der Schranke: „Klimaanlage: Strom ohne Wärmemessung
   *  enthalten". Fertig formuliert aus dem Layer. */
  wp_jaz_schranke_hinweis?: string | null
  /** P-433-3 S2 (#432): Heizstab-Strom des Tages und «AZ ohne Zusatzheizung» aus dem Layer (Systemarbeitszahl des
   *  Tages als Eingang) — Wert ODER Grund, Zähler/Nenner, Herkunfts-Satz. Alle `null` ohne Heizstab-Zähler. */
  wp_heizstab_kwh?: number | null
  wp_jaz_ohne_zusatzheizung?: number | null
  wp_jaz_ohne_zusatzheizung_grund?: string | null
  wp_jaz_ohne_zusatzheizung_hinweis?: string | null
  wp_jaz_ohne_zusatzheizung_zaehler_kwh?: number | null
  wp_jaz_ohne_zusatzheizung_nenner_kwh?: number | null
  /** D-Sicht 3: die Kennzahlen **je Gerät**, im Block selbst. */
  wp_geraete?: WpGeraetZeile[] | null
  /** D-Sicht 1: was die Ausstattung nicht hergibt — **einmal je Sicht**, mit
   *  Handgriff. Eine Größe, deren Grund hier steht, bekommt **keine** Kachel
   *  mit „—"; eine Größe mit einem Zeitraum-Grund bleibt als „—" ohne Text. */
  wp_moeglich?: WpMoeglichZeile[] | null
  /** Bauschnitt 8 — die Kältemenge des Tages, der Zähler der Kühlzahl
   *  (> 0, sonst `null`). Optional, weil ältere Antworten sie nicht tragen. */
  wp_kaelte_kwh?: number | null
  /** **W-18** — warum die Tages-Wärme fehlt, als fertiger Satz aus dem Backend.
   *  Nur gesetzt, wenn `wp_waerme_kwh` `null` ist. **Nicht im Client
   *  formulieren**: Der frühere fest verdrahtete Satz beschrieb einen von drei
   *  Zuständen und forderte dietmar1968 auf, einen Sensor zuzuordnen, den er
   *  zugeordnet hatte (T89667 #210). Der Wortlaut lebt in
   *  `core/tageswert_grund.py` — bewusst ohne TS-Spiegel. */
  wp_waerme_grund?: string | null
  /** **W-18**, dieselbe Klasse am PV-Anteil der Ladung. */
  emob_ladung_pv_grund?: string | null
  speicher_ladung_netz_kwh: number | null
  speicher_effektiver_ladepreis_cent: number | null
  speicher_effektiver_ladepreis_quelle: string | null
  /** Päckchen Z-Client: Kosten der Netzladung des Tages = Menge × Ø-Ladepreis (die zwei Felder darüber, Layer
   *  `speicher_wirtschaftlichkeit.netzladung_kosten_euro`), fertig aus dem Backend; `null` ohne Preis. */
  speicher_ladung_netz_kosten_euro?: number | null
  emob_ladung_pv_kwh: number | null
  emob_ladung_netz_kwh: number | null
  /** Päckchen BB2 (N-783) — Ladung des Tages für den Block «E-Mobilität»: Zählerpfad vor Leistungspfad (Rückfall),
   *  private Geräte wie der Monat; ungerundet, `null` ohne Ladung. Fehlt bei älteren Backends. */
  emob_ladung_kwh?: number | null
  /** Woher `emob_ladung_kwh` stammt (`zaehler` | `leistung`), `null` ohne Wert. */
  emob_ladung_quelle?: 'zaehler' | 'leistung' | null
  /** PV-Anteil (Heim) der Tagesladung in %, ungerundet (Layer `pv_anteil_ladung`). */
  emob_pv_anteil_prozent?: number | null
  /** Gefahrene km des Tages (Σ der privaten E-Autos), ungerundet; `null` ohne Kilometer-Kanal. */
  emob_km?: number | null
  /** P-433-2b K3 — «Betrieb heute» der Wallboxen und E-Autos: je Gerät und mitgeschriebenem Zustandsfeld eine Zeile
   *  (nur Tag). Fehlt bei älteren Backends. */
  emob_betrieb?: EmobBetriebZeile[]
  /** P-433-2b K4 — Tagesmengen je Wallbox/E-Auto (Kopfzahl PV-Anteil, Gefahren/Fahrverbrauch heute). Fehlt bei
   *  älteren Backends. */
  emob_heute?: EmobHeuteZeile[]
  /** #263/T2 — Aufteilung Heizen/Kühlen DIESES Tages, anlagenweite Σ.
   *  `null` heißt „kein Modus-Signal an diesem Tag" ⇒ der Block fehlt ganz,
   *  statt drei Nullen zu zeigen (ADR-002/P4). Der Rest kommt aus dem
   *  Backend und wird hier NICHT nachgerechnet — welcher Bezug gilt,
   *  entscheidet die Faltung. */
  wp_modus_strom_heizen_kwh: number | null
  wp_modus_strom_kuehlen_kwh: number | null
  /** N-336: nur aus dem **abgeleiteten** Split. */
  wp_modus_strom_warmwasser_kwh?: number | null
  /** E4 (Konzept §2.3): nur aus **gemessenen** Betriebsart-Zählern. */
  wp_modus_strom_lueften_kwh?: number | null
  wp_modus_strom_entfeuchten_kwh?: number | null
  wp_modus_nicht_aufgeteilt_kwh: number | null
  wp_modus_abdeckung_h: number | null
  /** **W-17b** — die Grundmenge, auf die sich die Aufteilung bezieht.
   *  Bewusst **nicht** der WP-Gesamtstrom: dort steckt auch der Strom von
   *  Geräten ohne Modus-Signal. Ohne dieses Feld stand der Balken stumm unter
   *  einer Kachel mit größerer Zahl (dietmar1968, T89667 #210: 30 kWh unter
   *  284 kWh). Nicht nachrechnen — der Bezug entscheidet die Faltung. */
  wp_modus_strom_bezug_kwh?: number | null
  /** Herkunft der Aufteilung: `true` = aus gemessenen Betriebsart-Zählern,
   *  `false` = aus dem Betriebsmodus abgeleitet. Spiegelt das gleichnamige
   *  Feld der Monatssicht — die Blockfabrik liest beide, und ohne dieses
   *  hier blieb der Block für gemessene Geräte im Tag unsichtbar. Seit N-845:
   *  «mindestens ein Zähler» — das Etikett trägt `wp_modus_herkunft`. */
  wp_modus_gemessen: boolean | null
  /** N-845 (Schnitt 2): Herkunft je Betriebsart — `gemessen`, `abgeleitet` oder `beides`. */
  wp_modus_herkunft?: Record<string, string> | null
  soll_pv_kwh: number | null
  einspeise_preis_cent: number | null
  /** Seit 17.09.2026 der Preis DIESES Tages (SOLL Flex-Tarife P-2): der über
   *  den Netzbezug gewichtete Ø seiner Slot-Preise, wo sie mitgeschrieben
   *  sind. Ohne Mitschrift weiterhin der Monatswert — `_herkunft` sagt es. */
  netzbezug_preis_cent: number | null
  /** Woher der Preis daneben stammt (H-1): `gemessen` · `gemischt` ·
   *  `abgerechnet` (über den Monat verteilt) · `vertrag` · `keine`. */
  netzbezug_preis_herkunft?: 'gemessen' | 'gemischt' | 'abgerechnet' | 'vertrag' | 'keine' | null
  /** Päckchen BB: Speicher-Bilanz und Wirkungsverluste des Tages (Layer `speicher_bilanz`, Ladung/Entladung aus der
   *  Tag-Zeile von `tage-werte`) — dieselben Felder wie die Monatssicht; `baueTagAlsMonat` reicht sie durch. */
  speicher_bilanz_kwh?: number | null
  speicher_wirkungsverluste_euro?: number | null
  speicher_verlust_pv_kwh?: number | null
  speicher_verlust_netz_kwh?: number | null
  speicher_netzladung_anteil_prozent?: number | null
  speicher_netzladung_anteil_gekappt?: boolean | null
  /** SOLL-Erreichung des Tages in % = PV des Tages (`tage-werte`; mit lieferndem sonstigem Erzeuger nur `pv_anlage` + `bkw`,
   *  N-854) ÷ `soll_pv_kwh`; ohne Erzeugung `null`. */
  soll_erreichung_prozent?: number | null
  /** Welche **Geräte** hinter den anlagenweiten Tagessummen stecken, je Typ.
   *  Speist den `GeraeteHinweis` („Aggregiert aus: …"), der ab zwei Geräten
   *  erscheint — dieselbe Form wie in Monat und Jahr.
   *
   *  ⛔ Bis 28.08.2026 lieferte der Tag das Feld **nicht**, und damit blieb der
   *  Hinweis dort als einzige der drei Sichten stumm. dietmar1968 verglich
   *  deshalb einen Balken über Wärmepumpe **und** Klimaanlage mit dem Zähler
   *  nur einer der beiden (T89667 #221/#237). */
  komponenten_geraete?: Record<string, string[]>
}

export interface HeatmapZelle {
  tag: number          // 1..31
  stunde: number       // 0..23
  pv_kw: number | null
  verbrauch_kw: number | null
  netzbezug_kw: number | null
  einspeisung_kw: number | null
  ueberschuss_kw: number | null
}

export interface PeakStunde {
  datum: string
  stunde: number
  wert_kw: number
}

export interface TagesprofilStunde {
  stunde: number
  pv_kw: number | null
  verbrauch_kw: number | null
}

export interface KomponentenEintrag {
  key: string
  label: string
  kategorie: string
  typ: string
  seite: string
  kwh: number
  anteil_prozent: number | null
}

export interface KategorieSumme {
  kategorie: string
  kwh: number
  anteil_prozent: number | null
}

export interface MonatsAuswertung {
  jahr: number
  monat: number
  tage_im_monat: number
  tage_mit_daten: number
  pv_kwh: number
  verbrauch_kwh: number
  einspeisung_kwh: number
  netzbezug_kwh: number
  ueberschuss_kwh: number
  defizit_kwh: number
  autarkie_prozent: number | null
  eigenverbrauch_prozent: number | null
  performance_ratio_avg: number | null
  /** Tage mit Einstrahlungsdaten, über die `performance_ratio_avg` mittelt (A6).
   *  NICHT `tage_mit_daten` — das ist ein anderer Nenner. */
  performance_ratio_tage?: number | null
  batterie_vollzyklen_summe: number | null
  grundbedarf_kw: number | null
  batterie_ladung_kwh: number | null
  batterie_entladung_kwh: number | null
  batterie_wirkungsgrad: number | null
  direkt_eigenverbrauch_kwh: number | null
  pv_tag_best_kwh: number | null
  pv_tag_schnitt_kwh: number | null
  pv_tag_schlecht_kwh: number | null
  typisches_tagesprofil: TagesprofilStunde[]
  kategorien: KategorieSumme[]
  komponenten: KomponentenEintrag[]
  peak_netzbezug: PeakStunde[]
  peak_einspeisung: PeakStunde[]
  peak_pv: PeakStunde | null
  heatmap: HeatmapZelle[]
  /** HA-Bauform S4: die Stundenachse von Heatmap, Tagesprofil und Spitzen nennt für jede Zeilenart die Stunde des
   *  Beginns (`"beginn"`) — Beschriftung über `stundenBereich`. */
  raster?: StundenRaster
  // Börsenpreis / Negativpreis (§51 EEG)
  boersenpreis_avg_cent: number | null
  negative_preis_stunden: number | null
  einspeisung_neg_preis_kwh: number | null
  /** N-799: Tage, deren Überschuss/Defizit/Direktverbrauch eine Zähler-Rechnung enthält (in den Summen), und Tage, an
   *  denen die drei nicht rechenbar sind (nicht in den Summen). */
  tage_mit_fenster_rechnung?: number
  tage_ohne_stundenpaarung?: number
}

export interface VollbackfillResult {
  verarbeitet: number
  geschrieben: number
  // #190 Bug B: Skip-Transparenz — Tage ohne HA-Daten bzw. bereits vorhanden
  uebersprungen_keine_daten?: number
  uebersprungen_existiert?: number
  von: string
  bis: string
}

/** Antwort von `POST /energie-profil/{id}/reaggregate-bereich`.
 *
 * `status: "ok"` ist NUR die Aussage „der Lauf ist durchgelaufen". Ob dabei
 * etwas geschrieben wurde, steht in `erfolgreich` — `aggregate_day` liefert
 * `None`, wenn es für den Tag keine Kurvendaten findet (keine Leistungs-
 * Zuordnung, HA-History reicht nicht so weit zurück), und der Tag landet dann
 * in `keine_daten`. Beides bei HTTP 200. */
export interface ReaggregateBereichResponse {
  status: string
  von: string
  bis: string
  verarbeitet: number
  erfolgreich: number
  keine_daten: number
  fehlgeschlagen: number
  fehler_details?: { datum: string; grund: string }[]
}

export interface KraftstoffpreisStatus {
  tages_offen: number
  monats_offen: number
  land: string
}

export interface KraftstoffpreisBackfillResult {
  aktualisiert: number
  land: string
  hinweis?: string
  fehler?: string
}

export interface ProfildatenLoeschResult {
  geloescht_stundenwerte: number
  geloescht_tagessummen: number
}

export interface VerfuegbarerMonat {
  jahr: number
  monat: number
  tage: number
}

/** `GET /energie-profil/{id}/verfuegbare-tage` (#448) — jeder Tag mit Tageswerten, aufsteigend. */
export interface VerfuegbareTage {
  tage: string[]
}

export interface AnlageStats {
  stundenwerte: number
  tageszusammenfassungen: number
  monatswerte: number
  zeitraum: {
    von: string
    bis: string
    tage_mit_daten: number
    tage_gesamt: number
    abdeckung_prozent: number
  } | null
  wachstum_pro_monat: number
}

export interface StundenPrognose {
  stunde: number
  pv_kw: number
  /** null, solange keine Verbrauchsprognose vorliegt (A28) — genau wie die
   *  vier Folgefelder. Nicht 0: eine 0 stünde in der Tabelle wie ein Messwert. */
  verbrauch_kw: number | null
  netto_kw: number | null
  netzbezug_kw: number | null
  einspeisung_kw: number | null
  soc_prozent: number | null
}

export interface TagesPrognose {
  datum: string
  stunden: StundenPrognose[]
  /** Die PV-Hälfte steht immer — sie braucht nur Wetterdienst + kWp. */
  pv_summe_kwh: number
  /** A28: alle verbrauchsabhängigen Felder sind null, solange die Historie für
   *  die Verbrauchsprognose fehlt (< 3 vollständige Tage, frische Installation).
   *  Der Grund steht dann in `hinweise`; die Anzeige zeigt „—". */
  verbrauch_summe_kwh: number | null
  /** Päckchen Z-Client: «Netto» des Tages = PV − Verbrauch (Überschuss +, Defizit −; Layer `kennzahlen.netto_kwh`
   *  auf den zwei Summen darüber), fertig aus dem Backend; `null` ohne Verbrauchsprognose. */
  netto_summe_kwh?: number | null
  netzbezug_summe_kwh: number | null
  einspeisung_summe_kwh: number | null
  eigenverbrauch_kwh: number | null
  autarkie_prozent: number | null
  speicher_kapazitaet_kwh: number | null
  speicher_voll_um: string | null
  speicher_leer_um: string | null
  verbrauch_basis: string | null
  pv_quelle: string
  daten_tage: number | null
  /** P4: nichtleer, wenn die Antwort nicht das ist, was ihr Name verspricht
   *  (keine PV-Prognose → 24 Nullen; Solcast-Profil von heute als Näherung;
   *  seit A28 auch: keine Verbrauchshistorie → PV-Hälfte allein).
   *  Angezeigt über `unvollstaendigHerkunft` + `HerkunftZeile`. */
  hinweise: string[]
}

export interface ReaggregatePreviewBoundary {
  sensor_key: string
  kategorie: string | null
  zeitpunkt: string
  alt_kwh: number | null
  neu_kwh: number | null
}

export interface ReaggregatePreviewSlot {
  stunde: number
  kategorie: string
  alt_kwh: number | null
  neu_kwh: number | null
}

export interface ReaggregatePreviewCounterTagesdelta {
  feld: string
  alt: number | null
  neu: number | null
}

export interface ReaggregatePreviewResponse {
  datum: string
  boundaries: ReaggregatePreviewBoundary[]
  slot_deltas: ReaggregatePreviewSlot[]
  tagesumme_alt: Record<string, number | null>
  tagesumme_neu: Record<string, number | null>
  ha_verfuegbar: boolean
  counter_tagesdelta: ReaggregatePreviewCounterTagesdelta[]
}

/** Eine Komponente im Ergebnis eines Tages-Laufs (N-58). */
export interface ReaggregateTagKomponente {
  key: string
  /** Anwender-Name („Dach Süd", „Einspeisung") — Backend-SoT `komponenten_key_label`. */
  name: string
  /** Hat DIESER Lauf für die Komponente einen Wert geschrieben? */
  geschrieben: boolean
  kwh: number | null
}

/**
 * Antwort des Einzeltag-Laufs.
 *
 * `status: "ok"` ist der Transport-Status und heißt nur „durchgelaufen" — die
 * Aussage, ob etwas geschrieben wurde, steht in den Komponenten-Zählern
 * daneben (gleiche Linie wie `ReaggregateBereichResponse`, N-58).
 */
export interface ReaggregateTagResponse {
  status: string
  datum: string
  stunden_verfuegbar: number
  stunden_mit_messdaten: number
  pv_kwh_alt: number | null
  pv_kwh_neu: number | null
  /** Zählerlücken wie HA (§2): Anteil von `pv_kwh_neu` in Stunden, die mehr als
   *  eine reale Stunde tragen (die Energie einer Lücke in HA). Fehlt bei
   *  älteren Backends. */
  pv_kwh_aus_luecke?: number | null
  komponenten: ReaggregateTagKomponente[]
  komponenten_erwartet: number
  komponenten_geschrieben: number
  /** Namen der Komponenten, für die der Lauf nichts schreiben konnte. */
  komponenten_ohne_wert: string[]
  /** N-791: woher der Lauf schrieb (`historie` · `lts` · `zaehler` · `zaehler_erhalt`). Fehlt bei älteren Backends. */
  quelle?: string | null
  /** N-791: Satz in Anwender-Sprache zur Quelle (nur `zaehler_erhalt`) — das Backend baut ihn, der Client zeigt ihn. */
  quelle_text?: string | null
}

/**
 * Eine Tageszeile des Wärme/Klima-Verlaufs (Konzept §8, Bauschnitt 4).
 *
 * ⚠ **Feldnamen deckungsgleich mit der Jahres-Reihe** — beide gehen durch
 * dieselbe reine Funktion (`v4/waermeVerlauf.ts`): Jahr liefert Monate, Monat
 * liefert Tage. Deshalb ein eigener Typ statt `TagWerte`: dessen `wp_strom` ist
 * die Σ der Stundenleistungen (Leistungspfad), der Verlauf braucht den
 * Zählerpfad — sonst passte die Grundmenge nicht zur Kachel darüber (W-17b).
 *
 * ⚠ **Kein `wp_waerme_abgeleitet_kwh`** — auf Tagesebene gibt es keine
 * abgeleitete Wärme; sie entsteht an den Monatszeilen.
 */
/** Ein Segment der Verteilung — **ein Gerät, eine Funktion** (WK-16c).
 *
 *  ⚠ Die Kennzahl eines Geräts teilt sich mit keinem anderen (E1); die **Menge**
 *  darf summiert werden. Deshalb steht hier eine Menge und keine Arbeitszahl. */
export interface VerteilungSegment {
  /** `"<investition_id>:<funktion>"` — der Schlüssel der Perioden-Werte. */
  schluessel: string
  /** `heizen` · `warmwasser` · `kuehlen` · `lueften` · `entfeuchten` ·
   *  `system` (Zähler-Rest) · `ohne_modus` (Modus-Rest). */
  funktion: string
  funktion_label: string
  geraet: string
  investition_id: number
  kwh: number
  /** Anteil an der **aufgeteilten** Menge, nicht an der Gesamtmenge (W-17b). */
  anteil_prozent: number
  /** `gemessen` · `abgeleitet` · `rest`. */
  herkunft: string
  preis_cent?: number | null
  kosten_euro?: number | null
}

/** Eine Periode des Verlaufs — Stunde, Tag oder Monat. */
export interface VerteilungPeriode {
  schluessel: string
  label: string
  /** `{Segment-Schlüssel: kWh}` — nur Segmente mit Menge (P4). */
  kwh_je_segment: Record<string, number>
  temperatur_c?: number | null
  /** Symbol-Name wie im Live-Dashboard (`sunny` · `cloudy` · …) oder `null`. */
  wetter_symbol?: string | null
}

/** Verteilung eines Zeitraums **und** ihr Verlauf — ein Typ für alle drei Stufen. */
export interface VerteilungVerlauf {
  sicht: string
  /** `stunde` · `tag` · `monat` — die Auflösung der Perioden. */
  stufe: string
  segmente: VerteilungSegment[]
  perioden: VerteilungPeriode[]
  /** Der **gesamte** Wärme/Klima-Strom des Zeitraums (K1). */
  menge_kwh: number
  /** Σ der Segmente — die Differenz zu `menge_kwh` wird genannt (W-17b). */
  aufgeteilt_kwh: number
  kosten_gesamt_euro?: number | null
  /** Σ aller Perioden. Bei Monat und Tag **nicht** `aufgeteilt_kwh` (andere
   *  Quelle, anderes Fenster) — die Differenz wird genannt. */
  verlauf_kwh: number
  /** Nur `stufe === 'stunde'`: was sich keiner Stunde zuordnen ließ (P4). */
  ohne_stundenform_kwh?: number | null
}

export interface WaermeVerlaufTag {
  datum: string
  wp_strom_kwh: number | null
  wp_waerme_kwh: number | null
  /** Bauschnitt 6b: gemessene **Kälte** des Tages — eine eigene Rolle, nie in
   *  `wp_waerme_kwh` (Konzept §8). `null` = keine Aussage. */
  wp_kaelte_kwh?: number | null
  temperatur_c: number | null
  wp_modus_strom_heizen_kwh: number | null
  wp_modus_strom_warmwasser_kwh: number | null
  wp_modus_strom_kuehlen_kwh: number | null
  wp_modus_strom_lueften_kwh: number | null
  wp_modus_strom_entfeuchten_kwh: number | null
  wp_modus_nicht_aufgeteilt_kwh: number | null
  wp_modus_strom_bezug_kwh: number | null
  wp_modus_abdeckung_h: number | null
  wp_modus_gemessen: boolean | null
}

/** Eine Stunde des Wärme/Klima-Verlaufs in *Cockpit → Tag* (Bauschnitt 5).
 *  Dieselben Feldnamen wie `WaermeVerlaufTag`; statt `datum` der Slot
 *  (Rückwärts-Raster wie die Stundenantwort). Das Tor (`wp_modus_gemessen`,
 *  `wp_modus_abdeckung_h`) ist das des Tages. Keine Temperatur — die steht in
 *  `StundenWert`. */
export interface WaermeVerlaufStunde {
  stunde: number
  wp_strom_kwh: number | null
  wp_waerme_kwh: number | null
  /** Bauschnitt 6b: gemessene Kälte des Slots (je Gerät verteilt, N-437). */
  wp_kaelte_kwh?: number | null
  wp_modus_strom_heizen_kwh: number | null
  wp_modus_strom_warmwasser_kwh: number | null
  wp_modus_strom_kuehlen_kwh: number | null
  wp_modus_strom_lueften_kwh: number | null
  wp_modus_strom_entfeuchten_kwh: number | null
  wp_modus_nicht_aufgeteilt_kwh: number | null
  wp_modus_strom_bezug_kwh: number | null
  wp_modus_abdeckung_h: number | null
  wp_modus_gemessen: boolean | null
  /** WK-09 B2 — der **Funktions**-Stapel (Summanden aus den Zählern
   *  `strom_heizen_kwh`/`strom_warmwasser_kwh`). `null` heißt „an diesem Tag
   *  nicht erfasst": dann gibt es die Sicht „nach Funktion" nicht (S2a). */
  wp_funktion_strom_heizen_kwh?: number | null
  wp_funktion_strom_warmwasser_kwh?: number | null
  wp_funktion_uebrige_kwh?: number | null
  /** P-433-3 S3 — der **Wärme**-Stapel nach Funktion (dieselbe gemessene Wärme wie `wp_waerme_kwh`): Heizen und
   *  Warmwasser aus den Summanden-Zählern, der Rest «Wärme nicht je Funktion gemessen» füllt bis `wp_waerme_kwh`
   *  auf. `null` ohne Summanden-Form an diesem Tag (`waerme_funktions_stapel_verfuegbar`). */
  wp_waerme_heizen_kwh?: number | null
  wp_waerme_warmwasser_kwh?: number | null
  wp_waerme_uebrige_kwh?: number | null
}

export interface WaermeVerlaufStunden {
  stunden: WaermeVerlaufStunde[]
  /** HA-Bauform S4: `"beginn"` an einem WP-Kanal-Tag, sonst `"ende"` (Backward-Slot). */
  raster?: StundenRaster
  /** Menge der Aufteilung (**Strom**-Stapel) ohne Stundenform — nicht
   *  verteilt, sondern genannt. */
  ohne_stundenform_kwh: number | null
  /** Dasselbe für die Wärme- und die Kälte-Linie (N-437, Bauschnitt 6b). */
  waerme_ohne_stundenform_kwh?: number | null
  kaelte_ohne_stundenform_kwh?: number | null
  /** Gibt es an diesem Tag Funktions-Zähler? Nur dann erscheint der Umschalter
   *  „nach Betriebsart / nach Funktion" (SOLL §3.3/S2a). */
  funktions_stapel_verfuegbar?: boolean
  /** Dasselbe für die Funktions-Zähler (P4). */
  funktion_ohne_stundenform_kwh?: number | null
  /** P-433-3 S3: trägt ein Gerät Summanden-Formen der Wärme? Nur dann stehen die drei `wp_waerme_*`-Felder. */
  waerme_funktions_stapel_verfuegbar?: boolean
}

/** P-433-3 S3 (#432): eine Stunde des Temperatur-Diagramms — Stundenmittel in °C, `null` ohne Messung. `stunde` im
 *  `raster` der Antwort; `spreizung_k` = Vorlauf − Rücklauf aus dem Backend (`core/berechnungen/temperatur.py`). */
export interface WaermeTemperaturStunde {
  stunde: number
  vorlauf_c?: number | null
  ruecklauf_c?: number | null
  warmwasser_c?: number | null
  spreizung_k?: number | null
}

export interface WaermeTemperaturGeraet {
  investition_id: number
  bezeichnung: string
  stunden: WaermeTemperaturStunde[]
  abdeckung_h: number
  /** Ø Vorlauf und Ø Spreizung über die Betriebsstunden (Layer `temperatur_tagesmittel`). */
  vorlauf_mittel_c?: number | null
  spreizung_mittel_k?: number | null
  betriebsstunden: number
  betrieb_aus?: 'modus' | 'strom' | null
}

export interface WaermeTemperaturOhneKanal {
  investition_id: number
  bezeichnung: string
  felder: string[]
}

/** `GET /energie-profil/{id}/waerme-temperaturen-stunden` — eigene Route, bleibt sie aus, fehlt nur das Diagramm. */
export interface WaermeTemperaturStunden {
  raster?: StundenRaster
  geraete: WaermeTemperaturGeraet[]
  ohne_kanal: WaermeTemperaturOhneKanal[]
}

export const energieProfilApi = {
  getStunden: (anlageId: number, datum: string): Promise<StundenAntwort> =>
    api.get(`/energie-profil/${anlageId}/stunden?datum=${datum}`),

  getTage: (anlageId: number, von: string, bis: string): Promise<TagesZusammenfassung[]> =>
    api.get(`/energie-profil/${anlageId}/tage?von=${von}&bis=${bis}`),

  /** `mitWaerme`: zusätzlich die Wärmepumpen-Tagesreihe (s. `TagWerte.wp_waerme` …) — nur anfragen, wenn eine dieser
   *  Spalten eingeblendet ist; ohne ihn bleibt die URL wie bisher. */
  getTageWerte: (anlageId: number, von: string, bis: string, mitWaerme = false): Promise<TagWerte[]> =>
    api.get(`/energie-profil/${anlageId}/tage-werte?von=${von}&bis=${bis}${mitWaerme ? '&mit_waerme=true' : ''}`),

  /** Die Tagesreihe des Wärme/Klima-Verlaufs. Zeitraum max. 31 Tage. */
  /** Verteilung & Verlauf (WK-16c) — **eine** Route für alle drei Sichten.
   *
   *  `sicht` bestimmt die Auflösung der Perioden: Jahr → Monate, Monat → Tage,
   *  Tag → Stunden. Der Aufrufer gibt den Zeitraum, den seine Sicht ohnehin
   *  kennt; drei Client-Funktionen für dieselbe Antwort wären drei Stellen, an
   *  denen ein Feld vergessen wird. */
  getWaermeVerteilung: (
    anlageId: number,
    q: { sicht: 'tag'; datum: string } | { sicht: 'monat'; jahr: number; monat: number }
      | { sicht: 'jahr'; jahr: number },
  ): Promise<VerteilungVerlauf> => {
    const p = new URLSearchParams({ sicht: q.sicht })
    if (q.sicht === 'tag') p.set('datum', q.datum)
    else {
      p.set('jahr', String(q.jahr))
      if (q.sicht === 'monat') p.set('monat', String(q.monat))
    }
    return api.get(`/energie-profil/${anlageId}/waerme-verteilung?${p.toString()}`)
  },

  getWaermeVerlauf: (anlageId: number, von: string, bis: string): Promise<WaermeVerlaufTag[]> =>
    api.get(`/energie-profil/${anlageId}/waerme-verlauf?von=${von}&bis=${bis}`),

  /** Die 24 Stunden des Wärme/Klima-Verlaufs eines Tages. */
  getWaermeVerlaufStunden: (anlageId: number, datum: string): Promise<WaermeVerlaufStunden> =>
    api.get(`/energie-profil/${anlageId}/waerme-verlauf-stunden?datum=${datum}`),

  /** P-433-3 S3: Vorlauf, Rücklauf und Warmwasser je Wärmepumpe und Stunde eines Tages. */
  getWaermeTemperaturenStunden: (anlageId: number, datum: string): Promise<WaermeTemperaturStunden> =>
    api.get(`/energie-profil/${anlageId}/waerme-temperaturen-stunden?datum=${datum}`),

  getTagDetail: (anlageId: number, datum: string): Promise<TagDetail> =>
    api.get(`/energie-profil/${anlageId}/tag-detail?datum=${datum}`),

  /** Warum ist die Tagessicht leer? Nur aus dem leeren Zustand heraus abrufen —
   *  die Antwort kostet im letzten Zweig einen HA-LTS-Read für den Tag. */
  getTagStatus: (anlageId: number, datum: string): Promise<TagStatus> =>
    api.get(`/energie-profil/${anlageId}/tag-status?datum=${datum}`),

  getKomponentenSerien: (anlageId: number, von: string, bis: string): Promise<SerieInfo[]> =>
    api.get(`/energie-profil/${anlageId}/komponenten-serien?von=${von}&bis=${bis}`),

  getMonat: (anlageId: number, jahr: number, monat: number): Promise<MonatsAuswertung> =>
    api.get(`/energie-profil/${anlageId}/monat?jahr=${jahr}&monat=${monat}`),

  vollbackfill: (anlageId: number): Promise<VollbackfillResult> =>
    api.post(`/energie-profil/${anlageId}/vollbackfill`),

  reaggregateTag: (anlageId: number, datum: string, mitResnap: boolean = true, signal?: AbortSignal): Promise<ReaggregateTagResponse> =>
    api.post(`/energie-profil/${anlageId}/reaggregate-tag?datum=${datum}&mit_resnap=${mitResnap}`, undefined, { signal }),

  reaggregateTagPreview: (anlageId: number, datum: string, signal?: AbortSignal): Promise<ReaggregatePreviewResponse> =>
    api.get(`/energie-profil/${anlageId}/reaggregate-tag/preview?datum=${datum}`, { signal }),

  getTagesprognose: (anlageId: number, datum?: string): Promise<TagesPrognose> =>
    api.get(`/energie-profil/${anlageId}/tagesprognose${datum ? `?datum=${datum}` : ''}`),

  getKraftstoffpreisStatus: (anlageId: number): Promise<KraftstoffpreisStatus> =>
    api.get(`/energie-profil/${anlageId}/kraftstoffpreis-status`),

  kraftstoffpreisBackfillTages: (anlageId: number): Promise<KraftstoffpreisBackfillResult> =>
    api.post(`/energie-profil/${anlageId}/kraftstoffpreis-backfill/tages`),

  deleteRohdaten: (): Promise<ProfildatenLoeschResult> =>
    api.delete(`/energie-profil/rohdaten`),

  getAnlageStats: (anlageId: number): Promise<AnlageStats> =>
    api.get(`/energie-profil/${anlageId}/stats`),

  getVerfuegbareMonate: (anlageId: number): Promise<VerfuegbarerMonat[]> =>
    api.get(`/energie-profil/${anlageId}/verfuegbare-monate`),

  /** #448: alle Tage mit Tageswerten (`YYYY-MM-DD`, aufsteigend) — Tages-Navigation in Cockpit → Tag. */
  getVerfuegbareTage: (anlageId: number): Promise<VerfuegbareTage> =>
    api.get(`/energie-profil/${anlageId}/verfuegbare-tage`),

  deleteRohdatenAnlage: (anlageId: number): Promise<ProfildatenLoeschResult> =>
    api.delete(`/energie-profil/${anlageId}/rohdaten`),
}
