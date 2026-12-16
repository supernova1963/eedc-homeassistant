/**
 * Single Source of Truth für die Schlüssel im `parameter`-JSON-Feld
 * jeder Investition.
 *
 * Hintergrund: das `parameter`-Feld auf einer Investition ist ein unstrukturiertes
 * JSON. Über mehrere Iterationen sind Schlüsselnamen zwischen Form, Wizard und
 * Backend-Lese-Code gedriftet — siehe Inventur in
 * `docs/archive/INVENTUR-INVESTITIONS-PARAMETER.md`.
 *
 * Dieses Modul macht die Keys statisch typisiert + auffindbar:
 *   - `PARAM_<TYP>` exportiert die kanonischen Schlüsselnamen pro Investitions-Typ
 *   - `PARAM_<TYP>_DEFAULTS` exportiert die Default-Werte (gemeinsam für Frontend
 *     und Backend, damit Default-Drift wie #7 in der Inventur nicht entsteht)
 *   - `<Typ>Parameter` exportiert das passende TS-Interface
 *
 * Verwendung:
 *
 *   import { PARAM_SPEICHER, type SpeicherParameter } from '@/lib/investitionParameter'
 *
 *   const sp = inv.parameter as SpeicherParameter
 *   const kap = sp[PARAM_SPEICHER.KAPAZITAET_KWH]
 */

import { SONSTIGES_KATEGORIE_LABELS, WP_ART_LABELS, ZAEHLER_ART_LABELS } from './constants'

// ============================================================================
// E-Auto
// ============================================================================

export const PARAM_E_AUTO = {
  BATTERIE_KAPAZITAET_KWH: 'batteriekapazitaet_kwh',
  VERBRAUCH_KWH_100KM: 'verbrauch_kwh_100km',
  JAHRESFAHRLEISTUNG_KM: 'jahresfahrleistung_km',
  PV_LADEANTEIL_PROZENT: 'pv_ladeanteil_prozent',
  VERGLEICH_VERBRAUCH_L_100KM: 'vergleich_verbrauch_l_100km',
  // #331 (PHEV): der REAL getankte Verbrauch — nicht der fiktive
  // Vergleichs-Benziner darüber. Seit E-16 (15.12.2026) nicht mehr im Formular;
  // ein gespeicherter Wert > 0 entscheidet nur die Umstellung auf «Plug-in-Hybrid»
  // (Backend). Deshalb steht er bewusst NICHT in PARAM_E_AUTO_DEFAULTS.
  EIGENER_VERBRAUCH_L_100KM: 'eigener_verbrauch_l_100km',
  // #331: früher der geschätzte elektrische Fahranteil (0–100); seit E-16 nicht
  // mehr verwendet, bleibt für gespeicherte Werte. Ohne Default.
  ELEKTRISCHER_FAHRANTEIL_PROZENT: 'elektrischer_fahranteil_prozent',
  BENZINPREIS_EURO: 'benzinpreis_euro',
  V2H_FAEHIG: 'v2h_faehig',
  V2H_ENTLADELEISTUNG_KW: 'v2h_entladeleistung_kw',
  V2H_ENTLADE_PREIS_CENT: 'v2h_entlade_preis_cent',
  V2H_ENTLADUNG_KWH_JAHR: 'v2h_entladung_kwh_jahr',
  IST_DIENSTLICH: 'ist_dienstlich',
  ALTERNATIV_KOSTEN_EURO: 'alternativ_kosten_euro',
  // P-433-2b K2a (K2-4): der Name des Autos in der Steuerung (evcc vehicleName, openWB Fahrzeug) — Text, kein
  // Default; Treffer mit `fahrzeug_am_ladepunkt` der Wallbox (Backend `kennung_in_steuerung`). Nicht in der Karte (P8).
  KENNUNG_IN_STEUERUNG: 'kennung_in_steuerung',
  // E-15 (Stufe 2b): die Fahrzeugart — `elektroauto` (Vorgabe, auch ohne Schlüssel) · `plug_in_hybrid` ·
  // `gastfahrzeug`. Text, ohne Default (ein fehlender Schlüssel heißt Elektroauto). Backend `investition_parameter.fahrzeugart`.
  FAHRZEUGART: 'fahrzeugart',
  // E-19 Satz 4: ab welchem Monat die km eines bestehenden Plug-in-Hybrids zählen (`"JJJJ-MM"` oder `"offen"`). Setzt nur
  // das Backend (Start-Umstellung, Knopf «Kilometer bestätigen», neue Kilometer-Zuordnung) — nie das Formular.
  KM_BESTAETIGT_AB: 'km_bestaetigt_ab',
} as const

/** Die drei Fahrzeugarten am E-Auto (E-15) — Spiegel von `investition_parameter.FAHRZEUGART_WERTE`. */
export type Fahrzeugart = 'elektroauto' | 'plug_in_hybrid' | 'gastfahrzeug'
export const FAHRZEUGART_OPTIONEN: readonly { value: Fahrzeugart; label: string }[] = [
  { value: 'elektroauto', label: 'Elektroauto' },
  { value: 'plug_in_hybrid', label: 'Plug-in-Hybrid' },
  { value: 'gastfahrzeug', label: 'Gastfahrzeug' },
]
/** Wert von `km_bestaetigt_ab` nach der Start-Umstellung eines bestehenden Hybrids (E-19 Satz 4). */
export const KM_BESTAETIGT_OFFEN = 'offen'

/** Die Fahrzeugart eines E-Autos — fehlend, leer oder unbekannt ⇒ `elektroauto` (Spiegel von `fahrzeugart`). */
export function fahrzeugartVon(params: Record<string, unknown> | null | undefined): Fahrzeugart {
  const roh = params?.[PARAM_E_AUTO.FAHRZEUGART]
  const wert = typeof roh === 'string' ? roh.trim().toLowerCase() : ''
  return wert === 'plug_in_hybrid' || wert === 'gastfahrzeug' ? wert : 'elektroauto'
}
/** Ein Gastfahrzeug, das kein Dienstwagen ist (Gast und Dienstwagen zugleich: der Dienstwagen gilt, E-8). */
export function istGastfahrzeug(params: Record<string, unknown> | null | undefined): boolean {
  const dienstlich = params?.[PARAM_E_AUTO.IST_DIENSTLICH]
  return fahrzeugartVon(params) === 'gastfahrzeug' && dienstlich !== true && dienstlich !== 'true'
}
/** Ein Plug-in-Hybrid (E-15/E-16). */
export function istPlugInHybrid(params: Record<string, unknown> | null | undefined): boolean {
  return fahrzeugartVon(params) === 'plug_in_hybrid'
}
/** Beschriftung der Kilometer eines Autos (E-16, Stufe 2b): beim Plug-in-Hybrid zählen nur die elektrisch gefahrenen km —
 *  «Elektrisch gefahren» bzw. «Elektrisch gefahren heute»; sonst (Elektroauto, Gast, ohne Angabe) «Gefahren» bzw.
 *  «Gefahren heute». `fahrzeugart` ist der Wert des Parameters (oder der Antwort `fahrzeugart`), fehlend ⇒ Elektroauto. */
export function gefahrenLabel(fahrzeugart: string | null | undefined, heute: boolean): string {
  const hybrid = fahrzeugartVon({ [PARAM_E_AUTO.FAHRZEUGART]: fahrzeugart }) === 'plug_in_hybrid'
  const label = hybrid ? 'Elektrisch gefahren' : 'Gefahren'
  return heute ? `${label} heute` : label
}
/** Bestehender Hybrid nach der Start-Umstellung: seine Kilometer zählen erst nach «Kilometer bestätigen» (E-19 Satz 4). */
export function kmBestaetigungOffen(params: Record<string, unknown> | null | undefined): boolean {
  return istPlugInHybrid(params) && params?.[PARAM_E_AUTO.KM_BESTAETIGT_AB] === KM_BESTAETIGT_OFFEN
}

export const PARAM_E_AUTO_DEFAULTS = {
  verbrauch_kwh_100km: 18,
  jahresfahrleistung_km: 15000,
  pv_ladeanteil_prozent: 60,
  vergleich_verbrauch_l_100km: 7.5,
  benzinpreis_euro: 1.65,
  v2h_faehig: false,
  ist_dienstlich: false,
} as const

export interface EAutoParameter {
  batteriekapazitaet_kwh?: number
  verbrauch_kwh_100km?: number
  jahresfahrleistung_km?: number
  pv_ladeanteil_prozent?: number
  vergleich_verbrauch_l_100km?: number
  eigener_verbrauch_l_100km?: number
  elektrischer_fahranteil_prozent?: number
  benzinpreis_euro?: number
  v2h_faehig?: boolean
  v2h_entladeleistung_kw?: number
  v2h_entlade_preis_cent?: number
  v2h_entladung_kwh_jahr?: number
  ist_dienstlich?: boolean
  alternativ_kosten_euro?: number
  kennung_in_steuerung?: string
  fahrzeugart?: Fahrzeugart
  km_bestaetigt_ab?: string
}

// ============================================================================
// Speicher
// ============================================================================

export const PARAM_SPEICHER = {
  KAPAZITAET_KWH: 'kapazitaet_kwh',
  NUTZBARE_KAPAZITAET_KWH: 'nutzbare_kapazitaet_kwh',
  MAX_LADELEISTUNG_KW: 'max_ladeleistung_kw',
  MAX_ENTLADELEISTUNG_KW: 'max_entladeleistung_kw',
  WIRKUNGSGRAD_PROZENT: 'wirkungsgrad_prozent',
  LAEDT_AUS_NETZ: 'laedt_aus_netz',
  ARBITRAGE_FAEHIG: 'arbitrage_faehig',
  LADE_DURCHSCHNITTSPREIS_CENT: 'lade_durchschnittspreis_cent',
  ENTLADE_VERMIEDENER_PREIS_CENT: 'entlade_vermiedener_preis_cent',
  // #351: leerer Wert = „aus der Wechselrichter-Zuordnung ableiten". Kein
  // Default in PARAM_SPEICHER_DEFAULTS — der würde die Ableitung zur
  // gespeicherten Wahrheit machen. Backend-Spiegel: core/investition_parameter.py
  KOPPLUNG: 'kopplung',
} as const

/** Kopplung eines Speichers (#351). `''` = automatisch aus der Zuordnung. */
export type SpeicherKopplung = 'ac' | 'dc'
export const SPEICHER_KOPPLUNG_LABELS: Record<SpeicherKopplung, string> = {
  ac: 'AC-gekoppelt',
  dc: 'DC-gekoppelt',
}

export const PARAM_SPEICHER_DEFAULTS = {
  wirkungsgrad_prozent: 95,
  laedt_aus_netz: false,
  arbitrage_faehig: false,
  lade_durchschnittspreis_cent: 12,
  entlade_vermiedener_preis_cent: 35,
} as const

export interface SpeicherParameter {
  kapazitaet_kwh?: number
  nutzbare_kapazitaet_kwh?: number
  max_ladeleistung_kw?: number
  max_entladeleistung_kw?: number
  wirkungsgrad_prozent?: number
  laedt_aus_netz?: boolean
  arbitrage_faehig?: boolean
  lade_durchschnittspreis_cent?: number
  entlade_vermiedener_preis_cent?: number
  kopplung?: SpeicherKopplung
}

// ============================================================================
// Wärmepumpe
// ============================================================================

export const PARAM_WAERMEPUMPE = {
  LEISTUNG_KW: 'leistung_kw',
  WP_ART: 'wp_art',
  EFFIZIENZ_MODUS: 'effizienz_modus',
  JAZ: 'jaz',
  SCOP_HEIZUNG: 'scop_heizung',
  SCOP_WARMWASSER: 'scop_warmwasser',
  VORLAUFTEMPERATUR: 'vorlauftemperatur',
  COP_HEIZUNG: 'cop_heizung',
  COP_WARMWASSER: 'cop_warmwasser',
  GETRENNTE_STROMMESSUNG: 'getrennte_strommessung',
  HEIZWAERMEBEDARF_KWH: 'heizwaermebedarf_kwh',
  WARMWASSERBEDARF_KWH: 'warmwasserbedarf_kwh',
  WAERMEBEDARF_KWH: 'waermebedarf_kwh',
  PV_ANTEIL_PROZENT: 'pv_anteil_prozent',
  ALTER_ENERGIETRAEGER: 'alter_energietraeger',
  ALTER_PREIS_CENT_KWH: 'alter_preis_cent_kwh',
  ALTERNATIV_ZUSATZKOSTEN_JAHR: 'alternativ_zusatzkosten_jahr',
  ALTERNATIV_KOSTEN_EURO: 'alternativ_kosten_euro',
  SG_READY: 'sg_ready',
  INNENGERAETE: 'innengeraete',
  ABGRENZUNG: 'abgrenzung',
  KUEHLUNG_ART: 'kuehlung_art',
} as const

export const PARAM_WAERMEPUMPE_DEFAULTS = {
  wp_art: 'luft_wasser' as const,
  abgrenzung: '' as const,
  kuehlung_art: 'keine' as const,
  effizienz_modus: 'gesamt_jaz' as const,
  jaz: 3.5,
  scop_heizung: 4.5,
  scop_warmwasser: 3.2,
  vorlauftemperatur: '35' as const,
  cop_heizung: 3.9,
  cop_warmwasser: 3.0,
  getrennte_strommessung: false,
  heizwaermebedarf_kwh: 12000,
  warmwasserbedarf_kwh: 3000,
  pv_anteil_prozent: 30,
  alter_energietraeger: 'gas' as const,
  // Inventur Bug #7: in aussichten.py + ha_export.py:241 stand 10.0,
  // andernorts 12.0. Vereinheitlicht auf 12.0 — typisch Gas-Endkundenpreis.
  alter_preis_cent_kwh: 12,
  alternativ_zusatzkosten_jahr: 0,
  sg_ready: false,
} as const

/**
 * Ein Innengerät einer Split-Klimaanlage (#263).
 *
 * ⚠ Die `id` wird beim Anlegen **vergeben und nie wiederverwendet** — sie steht
 * im Feld-Key der Sensor-Zuordnung (`betriebsart_strom_kuehlen_kwh-3`). Eine
 * Positionsnummer würde beim Löschen des mittleren Geräts alle folgenden
 * Zuordnungen auf den falschen Raum umhängen. Backend-SoT:
 * `core/investition_parameter.py::lade_innengeraete`.
 */
export interface Innengeraet {
  id: number
  bezeichnung: string
}

export type WPEffizienzModus = 'gesamt_jaz' | 'scop' | 'getrennte_cops'
export type WPArt = 'luft_wasser' | 'sole_wasser' | 'grundwasser' | 'luft_luft' | 'brauchwasser'

/**
 * R2 (SOLL Wärme/Klima §3.2b) — was der Anwender über die **Abgrenzung** sagt.
 * `''` heißt „keine bekannte Abweichung", nicht „geprüft und in Ordnung".
 * Backend-SoT: `core/investition_parameter.py::abgrenzung_stoerung`.
 */
export type WPAbgrenzung = '' | 'fremdstrom' | 'fremdwaerme'

/** Aktiv oder passiv gekühlt (SOLL §4.1/§7 A5) — eine Markierung, keine Menge. */
export type WPKuehlungArt = 'keine' | 'aktiv' | 'passiv'

/**
 * Ist diese Wärmepumpe eine Split-Klimaanlage? — **der eine Client-Leser**
 * (Spiegel von `core/investition_parameter.py::ist_luft_luft_waermepumpe`).
 *
 * ⛔ **Bis zum 26.08.2026 stand der Vergleich 7× inline** im Client
 * (`investitionFormHelpers.ts` 2× · `WaermepumpeFelder.tsx` 4× ·
 * `lib/fieldDefinitions.ts` 1×), während das Backend seinen Helfer samt
 * Begründung längst hatte (Fund **N-306**). Mit `brauchwasser` wäre daraus die
 * achte bis zehnte Stelle geworden — eine Klasse wächst genau dann, wenn man
 * neben ihr baut.
 *
 * Altbestand **ohne** `wp_art` gilt bewusst als klassische Wärmepumpe: die
 * Vorbelegung ist `luft_wasser`, und eine fehlende Angabe darf die
 * Wärmemengen-Erwartung nicht stillschweigend abschalten.
 */
export function istLuftLuft(params: Record<string, unknown> | null | undefined): boolean {
  return (params?.[PARAM_WAERMEPUMPE.WP_ART] ?? '') === 'luft_luft'
}

/** Macht dieses Gerät ausschließlich Warmwasser? (SOLL §2.1/A6) */
export function istBrauchwasser(params: Record<string, unknown> | null | undefined): boolean {
  return (params?.[PARAM_WAERMEPUMPE.WP_ART] ?? '') === 'brauchwasser'
}
/** Kühlt dieses Gerät passiv (nur Umwälzpumpen)? Eine Markierung, keine Menge (SOLL §4.1/§7 A5). */
export function istKuehlungPassiv(art: string | null | undefined): boolean {
  return art === 'passiv'
}
export type WPVorlauftemperatur = '35' | '55'

/** Das Stammdatum `vorlauftemperatur` (EU-Label des SCOP) — die zwei Werte des Formulars. */
export const VORLAUF_FUSSBODENHEIZUNG: WPVorlauftemperatur = '35'
export const VORLAUF_HEIZKOERPER: WPVorlauftemperatur = '55'
/** Art der Heizflächen im Haus, wie das Stammdatum sie nennt. */
export type HeizkreisArt = 'fussbodenheizung' | 'heizkoerper'

/**
 * Welche Heizflächen hat das Haus laut Stammdatum `vorlauftemperatur`? — `'35'` Fußbodenheizung, `'55'`
 * Heizkörper, jeder andere oder fehlende Wert `null` (P-433-3 S2-8, Entscheid Gernot 25.10.2026).
 *
 * ⚠ **Kein Vorbelegungs-Rückfall:** das Formular belegt `'35'` vor, ein gespeichertes Gerät ohne die Angabe
 * (Altbestand, Import) hat aber keine Aussage über sein Haus getroffen — dann `null`, nicht Fußbodenheizung.
 */
export function heizkreisArt(params: Record<string, unknown> | null | undefined): HeizkreisArt | null {
  const v = String(params?.[PARAM_WAERMEPUMPE.VORLAUFTEMPERATUR] ?? '')
  if (v === VORLAUF_FUSSBODENHEIZUNG) return 'fussbodenheizung'
  if (v === VORLAUF_HEIZKOERPER) return 'heizkoerper'
  return null
}
// 'nichts' = es gab keine Vorgängerheizung (Neubau, oder ein Gerät, das nur
// kühlt). Ohne diesen Wert unterstellte eedc jeder Wärmepumpe einen Gaskessel
// — der Default ist 'gas' (N-88/F2b). Backend-SoT:
// `core/berechnungen/alternativkosten.py::ERSETZT_NICHTS`.
export type WPAlterEnergietraeger = 'gas' | 'oel' | 'strom' | 'nichts'

export interface WaermepumpeParameter {
  leistung_kw?: number
  wp_art?: WPArt
  abgrenzung?: WPAbgrenzung
  kuehlung_art?: WPKuehlungArt
  effizienz_modus?: WPEffizienzModus
  jaz?: number
  scop_heizung?: number
  scop_warmwasser?: number
  vorlauftemperatur?: WPVorlauftemperatur
  cop_heizung?: number
  cop_warmwasser?: number
  // Inventur Bug #8: Form speicherte als String 'true'/'false' — JS-Truthy
  // verfälscht das. Ab v3.25.0 echter Boolean.
  getrennte_strommessung?: boolean
  heizwaermebedarf_kwh?: number
  warmwasserbedarf_kwh?: number
  waermebedarf_kwh?: number
  innengeraete?: Innengeraet[]
  pv_anteil_prozent?: number
  alter_energietraeger?: WPAlterEnergietraeger
  alter_preis_cent_kwh?: number
  alternativ_zusatzkosten_jahr?: number
  alternativ_kosten_euro?: number
  sg_ready?: boolean
}

// ============================================================================
// Wallbox
// ============================================================================

export const PARAM_WALLBOX = {
  MAX_LADELEISTUNG_KW: 'max_ladeleistung_kw',
  BIDIREKTIONAL: 'bidirektional',
  PV_OPTIMIERT: 'pv_optimiert',
  IST_DIENSTLICH: 'ist_dienstlich',
  // P-433-2b K1 (K-10): Adresse der Hersteller-Oberfläche (z. B. evcc) — ein Link im Hub-Überblick, kein Default.
  OBERFLAECHE_URL: 'oberflaeche_url',
} as const

export const PARAM_WALLBOX_DEFAULTS = {
  max_ladeleistung_kw: 11,
  bidirektional: false,
  pv_optimiert: true,
  ist_dienstlich: false,
} as const

export interface WallboxParameter {
  max_ladeleistung_kw?: number
  bidirektional?: boolean
  pv_optimiert?: boolean
  ist_dienstlich?: boolean
  oberflaeche_url?: string
}

// ============================================================================
// Wechselrichter
// ============================================================================

// N-175/N-231: `wirkungsgrad_prozent` und `hybrid` standen hier bis 2026-09-01,
// ohne dass eine Zeile sie gelesen hätte — erfasst im Formular, leseseitig tot.
// Ein Formularfeld ohne Wirkung ist ein Versprechen, deshalb sind beide entfernt.
// Bestandsdaten im `parameter`-JSON bleiben unberührt (sie waren schon wirkungslos).
export const PARAM_WECHSELRICHTER = {
  MAX_LEISTUNG_KW: 'max_leistung_kw',
} as const

export interface WechselrichterParameter {
  max_leistung_kw?: number
}

// ============================================================================
// PV-Module
// ============================================================================

export const PARAM_PV_MODULE = {
  ANZAHL_MODULE: 'anzahl_module',
  MODUL_LEISTUNG_WP: 'modul_leistung_wp',
  MODUL_TYP: 'modul_typ',
  AUSRICHTUNG_GRAD: 'ausrichtung_grad',
  // Nennleistung: SoT ist das Top-Level-Feld `leistung_kwp` (= DB-Spalte).
  // Dieser Schlüssel ist ausschließlich LESE-Fallback für Bestands- und
  // Importdaten (#229) — kein Schreibpfad erzeugt ihn: InvestitionForm und
  // SetupInvestitionForm schreiben beide `leistung_kwp` als Top-Level-Feld
  // (beim BKW berechnet aus Anzahl × Wp). Die ältere Schreibweise `kwp` steht
  // backend-seitig in LEGACY_PARAM_KEYS und wird dort ebenfalls gelesen.
  //
  // ACHTUNG: `Investition.leistung_kwp` ist ein Mehrzweckfeld — bei `speicher`
  // steht dort kWh, bei `wechselrichter` kW (AC), erst sonst kWp. Eine Regel
  // „leistung_kwp = PV-Nennleistung" gilt nur typgefiltert.
  LEISTUNG_KWP: 'leistung_kwp',
} as const

/** Ältere Schreibweise derselben Nennleistung im `parameter`-JSON.
 *  Pendant zu `LEGACY_KWP_KEY` im Backend-Kanon (`core/investition_parameter.py`),
 *  wo der Lese-Helper sie über `KWP_PARAM_KEYS` mit auswertet. Als Konstante,
 *  damit Anzeige-Code den Schlüssel nicht als Literal wiederholt. */
export const LEGACY_KWP_KEY = 'kwp' as const

export interface PvModuleParameter {
  anzahl_module?: number
  modul_leistung_wp?: number
  modul_typ?: string
  ausrichtung_grad?: number
  /** Nur Lese-Fallback für Bestandsdaten — SoT ist das Top-Level-Feld. */
  leistung_kwp?: number
}

// ============================================================================
// Balkonkraftwerk
// ============================================================================

export const PARAM_BALKONKRAFTWERK = {
  LEISTUNG_WP: 'leistung_wp',
  ANZAHL: 'anzahl',
  AUSRICHTUNG: 'ausrichtung',
  NEIGUNG_GRAD: 'neigung_grad',
  HAT_SPEICHER: 'hat_speicher',
  SPEICHER_KAPAZITAET_WH: 'speicher_kapazitaet_wh',
  // AC-Grenze des Wechselrichters in Watt (#347). Optional — ohne Wert wird
  // nicht gekappt. Backend-Spiegel: `core/investition_parameter.py`,
  // gelesen über `get_wr_grenze_kw`; die Kappung wirkt STÜNDLICH.
  WECHSELRICHTER_LEISTUNG_W: 'wechselrichter_leistung_w',
} as const

export const PARAM_BALKONKRAFTWERK_DEFAULTS = {
  // Formular-VORBELEGUNG (typisches BKW = 2 Module), KEIN Lese-Default —
  // backend-seitig rechnet `get_bkw_kwp` mit 1, damit eine ungepflegte Anzahl
  // nicht still die doppelte Leistung ausweist.
  anzahl: 2,
  ausrichtung: 'Süd' as const,
  neigung_grad: 30,
  hat_speicher: false,
} as const

export interface BalkonkraftwerkParameter {
  leistung_wp?: number
  anzahl?: number
  ausrichtung?: string
  neigung_grad?: number
  hat_speicher?: boolean
  speicher_kapazitaet_wh?: number
  wechselrichter_leistung_w?: number
}

// ============================================================================
// Sonstiges
// ============================================================================

export const PARAM_SONSTIGES = {
  KATEGORIE: 'kategorie',
  BESCHREIBUNG: 'beschreibung',
  // #377 — nur für die Kategorie `zaehler`. Beide sind reine Anzeige-Angaben
  // und gehen in keine Rechnung ein: `ZAEHLER_ART` bestimmt Label und Symbol,
  // `ZAEHLER_EINHEIT` das Wort neben dem Zählerstand. Der Wert selbst bleibt
  // einheitenlos — die Sicherung dagegen, dass Gas in der Strombilanz landet.
  ZAEHLER_ART: 'zaehler_art',
  ZAEHLER_EINHEIT: 'zaehler_einheit',
} as const

export const PARAM_SONSTIGES_DEFAULTS = {
  // Historischer Default, seit N-573 ohne Formular-Leser: das Formular belegt
  // die Kategorie nicht mehr vor (leer = „Automatisch (nach den Monatswerten)").
  // Stehen gelassen als Spiegel von `core/investition_parameter.py`.
  kategorie: 'erzeuger' as const,
  zaehler_art: 'gas' as const,
  // ⚠ Anzeige-Vorbelegung, keine Umrechnung. eedc rechnet Zählerstände nie um.
  zaehler_einheit: 'm³' as const,
} as const

// 'abgabe' — Abgabe an Dritte, der dritte Weg der Netzpunkt-Bilanz (Konzept §9.2, 05.09.2026).
export type SonstigesKategorie = 'erzeuger' | 'verbraucher' | 'abgabe' | 'speicher' | 'zaehler'

/**
 * Die Medium-Arten eines Verbrauchszählers (#377) — Label und Symbol, sonst
 * ohne Wirkung. Spiegel von `core/investition_parameter.py::ZAEHLER_ARTEN`.
 */
export const ZAEHLER_ARTEN = [
  'gas', 'wasser', 'heizoel', 'pellets', 'fluessiggas', 'sonstiges',
] as const
export type ZaehlerArt = (typeof ZAEHLER_ARTEN)[number]

/**
 * Die wählbaren Anzeige-Einheiten (#377). Spiegel von `ZAEHLER_EINHEITEN`.
 *
 * ⚠ `kWh` steht hier bewusst mit drin und ist trotzdem **keine Energiegröße**:
 * Die Einheit hängt am Gerät, das Feld selbst bleibt einheitenlos. Wer seinen
 * Gaszähler in kWh abliest, bekommt „kWh" neben die Zahl geschrieben — in die
 * Strombilanz kommt sie deshalb nicht.
 */
export const ZAEHLER_EINHEITEN = ['m³', 'l', 'kg', 't', 'kWh'] as const
export type ZaehlerEinheit = (typeof ZAEHLER_EINHEITEN)[number]

export interface SonstigesParameter {
  kategorie?: SonstigesKategorie
  beschreibung?: string
  zaehler_art?: ZaehlerArt
  zaehler_einheit?: ZaehlerEinheit
}

// ============================================================================
// Helper: typisierte Parameter-Reads
// ============================================================================

/**
 * Liefert das `parameter`-Objekt einer Investition typisiert für den jeweiligen Typ.
 * Reine Type-Coercion — keine Laufzeit-Validierung.
 */
export function eAutoParameter(parameter: unknown): EAutoParameter {
  return (parameter || {}) as EAutoParameter
}

export function speicherParameter(parameter: unknown): SpeicherParameter {
  return (parameter || {}) as SpeicherParameter
}

/**
 * Die Kopplung eines Speichers — gepflegt schlägt abgeleitet (#351).
 *
 * Client-Spiegel von `core/investition_kennwerte.py::get_speicher_kopplung`.
 * Er existiert, weil Formular und Komponenten-Hub die Auflösung **zeigen**,
 * bevor eine Antwort vorliegt (Formular) bzw. ohne sie erneut zu holen (Hub) —
 * die Regel liegt deshalb hier einmal statt zweimal inline. Rechnende Pfade
 * lesen sie nicht: die Kopplung ändert keine Zahl, sie benennt die Messstelle.
 */
export function aufgeloesteSpeicherKopplung(parameter: unknown, hatZuordnung: boolean): SpeicherKopplung {
  const gepflegt = speicherParameter(parameter).kopplung
  if (gepflegt === 'ac' || gepflegt === 'dc') return gepflegt
  return hatZuordnung ? 'dc' : 'ac'
}

/**
 * Ab welchem Ladestand gilt **dieser** Speicher als leer?
 *
 * Client-Spiegel von `core/berechnungen/speicher_potential.py::
 * leer_schwelle_prozent` — dort steht die Herleitung samt ihrer Annahme. Er
 * existiert aus demselben Grund wie {@link aufgeloesteSpeicherKopplung}
 * darüber: Das Formular **zeigt** die Ableitung, bevor eine Antwort vorliegt.
 * Rechnende Pfade lesen ihn nicht — die Zahl, die eine Kaufentscheidung trägt,
 * kommt weiterhin aus `/investitionen/{id}/speicher-potential`.
 *
 * ⚠ **Die Annahme, und sie gehört an die Anzeige:** Die Ableitung unterstellt,
 * die gesamte Reserve liege **unten**. `nutzbare_kapazitaet_kwh` meint aber
 * laut Vertrag den ganzen fahrbaren SoC-Hub — wer zusätzlich eine obere
 * Ladegrenze fährt (10/90), trägt sie dort mit ein, und die abgeleitete
 * Untergrenze fällt dann zu hoch aus. Deshalb nennt das Formular die Annahme
 * mit, statt die Zahl allein hinzuschreiben (cbrosius, #379, 30.08.2026).
 */
export const SOC_LEER_PROZENT = 5.0
export const SOC_LEER_MAX_PROZENT = 50.0
export const SOC_LEER_TOLERANZ_PP = 3.0

export function leerSchwelleProzent(
  kapazitaetBruttoKwh: number | null | undefined,
  nutzbareKapazitaetKwh: number | null | undefined,
): number {
  if (!kapazitaetBruttoKwh || kapazitaetBruttoKwh <= 0) return SOC_LEER_PROZENT
  if (!nutzbareKapazitaetKwh || nutzbareKapazitaetKwh <= 0) return SOC_LEER_PROZENT
  if (nutzbareKapazitaetKwh >= kapazitaetBruttoKwh) return SOC_LEER_PROZENT
  const abgeleitet = (1 - nutzbareKapazitaetKwh / kapazitaetBruttoKwh) * 100
  if (abgeleitet <= SOC_LEER_PROZENT) return SOC_LEER_PROZENT
  return Math.min(abgeleitet + SOC_LEER_TOLERANZ_PP, SOC_LEER_MAX_PROZENT)
}

export function waermepumpeParameter(parameter: unknown): WaermepumpeParameter {
  return (parameter || {}) as WaermepumpeParameter
}

export function wallboxParameter(parameter: unknown): WallboxParameter {
  return (parameter || {}) as WallboxParameter
}

export function wechselrichterParameter(parameter: unknown): WechselrichterParameter {
  return (parameter || {}) as WechselrichterParameter
}

export function pvModuleParameter(parameter: unknown): PvModuleParameter {
  return (parameter || {}) as PvModuleParameter
}

export function balkonkraftwerkParameter(parameter: unknown): BalkonkraftwerkParameter {
  return (parameter || {}) as BalkonkraftwerkParameter
}

export function sonstigesParameter(parameter: unknown): SonstigesParameter {
  return (parameter || {}) as SonstigesParameter
}

// ============================================================================
// Anzeige-Labels der Parameter (Kosmetik Lab rc13, 28.10.2026)
// ============================================================================

// Wärmepumpe: Auswahl-Listen des Formulars (`WaermepumpeFelder`), hierher gehoben, damit Formular und Anzeige
// (`v4/KomponentenTypV4.tsx::paramFelder`) dieselben Wörter tragen. `ABGRENZUNG_OPTIONEN` bleibt im Formular —
// die Prüfer von N-349/N-371 (`test_soll_waerme_klima_achse3_aufloesung.py`) lesen ihre Texte dort.

// SOLL §4.1/§7 A5 — passive Kühlung läuft nur über Umwälzpumpen. Ihre Kennzahl
// ist KORREKT, nur um ein Vielfaches höher; gesperrt wird deshalb nie die Zahl,
// sondern immer nur ihr Vergleich (Community-Benchmark).
export const WP_KUEHLUNG_OPTIONEN = [
  { value: 'keine', label: 'Kühlt nicht' },
  { value: 'aktiv', label: 'Aktiv (Kompressor / Umkehrbetrieb)' },
  { value: 'passiv', label: 'Passiv (nur Umwälzpumpen, „natural cooling")' },
]

export const WP_VORLAUF_OPTIONEN = [
  { value: '35', label: '35 °C (Fußbodenheizung)' },
  { value: '55', label: '55 °C (Heizkörper)' },
]

export const WP_ENERGIETRAEGER_OPTIONEN = [
  { value: 'gas', label: 'Erdgas' },
  { value: 'oel', label: 'Heizöl' },
  { value: 'strom', label: 'Strom (Direktheizung)' },
  { value: 'nichts', label: 'Kein Vergleich' },
]

export const WP_EFFIZIENZ_MODUS_OPTIONEN = [
  {
    value: 'gesamt_jaz',
    label: 'Jahresarbeitszahl (JAZ) – Gemessen vor Ort',
    description: 'Gemessene Jahresarbeitszahl am eigenen Standort – der genaueste Wert, wenn verfügbar.',
  },
  {
    value: 'scop',
    label: 'SCOP (EU-Energielabel) – Aus Datenblatt',
    description: 'EU-genormter SCOP vom Energielabel – realistischer als Hersteller-COP, aber standortunabhängig.',
  },
  {
    value: 'getrennte_cops',
    label: 'Getrennte COPs (Heizung/Warmwasser)',
    description: 'Separate COPs für Heizung (~3,9) und Warmwasser (~3,0) – präziser bei unterschiedlichen Betriebspunkten.',
  },
] as const

type ParamWert<T> = T[keyof T]
type WertLabels = Readonly<Record<string, string>>
interface LabelEintrag {
  param: Readonly<Record<string, string>>
  labels: Readonly<Record<string, string>>
  werte: Readonly<Record<string, WertLabels>>
}

/** Ein Eintrag der Label-Quelle: die Schlüssel-Konstante, ein Label je Schlüssel (der Compiler verlangt jeden) und
 *  die Klartexte der Enum-Werte, wo es schon eine Options-Liste bzw. Label-Tabelle gibt. */
function labelsFuer<T extends Readonly<Record<string, string>>>(
  param: T,
  labels: Record<ParamWert<T>, string>,
  werte: Partial<Record<ParamWert<T>, WertLabels>> = {},
): LabelEintrag {
  return { param, labels, werte: werte as Readonly<Record<string, WertLabels>> }
}

const ausOptionen = (optionen: readonly { value: string; label: string }[]): WertLabels =>
  Object.fromEntries(optionen.map((o) => [o.value, o.label]))

/**
 * **Die eine Label-Quelle der Parameter je Investitions-Typ** — Wortlaut und Einheit wie im jeweiligen Formular
 * (`components/forms/sections/InvestitionTypFelder/*.tsx`; PV-Leistung und Azimut aus `InvestitionForm`, «Innengeräte»
 * wie im Überblick). Gelesen über `parameterLabel`/`parameterWertLabel`; ein Schlüssel ohne Eintrag fällt beim Leser
 * auf die rohe Ableitung zurück.
 *
 * Ohne Formularfeld (Wortlaut nach dem Nachbarfeld, Kosmetik rc13 H2): E-Auto `v2h_entlade_preis_cent`,
 * `v2h_entladung_kwh_jahr`, `alternativ_kosten_euro`; Wärmepumpe `waermebedarf_kwh` (Gesamtbedarf, nur über Importe)
 * und `alternativ_kosten_euro`. Enum-Klartexte nur aus vorhandenen Listen (`WP_ART_LABELS`, `SPEICHER_KOPPLUNG_LABELS`,
 * `SONSTIGES_KATEGORIE_LABELS`, `ZAEHLER_ART_LABELS`, die WP-Optionen oben); `abgrenzung` bleibt roh (ihre Liste steht
 * im Formular, siehe oben).
 */
export const PARAMETER_LABELS: Readonly<Record<string, LabelEintrag>> = {
  'e-auto': labelsFuer(PARAM_E_AUTO, {
    batteriekapazitaet_kwh: 'Batteriekapazität (kWh)',
    verbrauch_kwh_100km: 'Verbrauch (kWh/100km)',
    jahresfahrleistung_km: 'Jahresfahrleistung (km)',
    pv_ladeanteil_prozent: 'PV-Ladeanteil (%)',
    vergleich_verbrauch_l_100km: 'Verbrenner-Verbrauch (L/100km)',
    eigener_verbrauch_l_100km: 'Eigener Verbrauch (L/100 km) – nicht mehr verwendet',
    elektrischer_fahranteil_prozent: 'Elektrischer Fahranteil (%) – nicht mehr verwendet',
    benzinpreis_euro: 'Benzinpreis (€/L)',
    v2h_faehig: 'V2H-fähig (Vehicle-to-Home)',
    v2h_entladeleistung_kw: 'V2H Entladeleistung (kW)',
    v2h_entlade_preis_cent: 'V2H Entladepreis (ct/kWh)',
    v2h_entladung_kwh_jahr: 'V2H-Entladung (kWh/Jahr)',
    ist_dienstlich: 'Dienstwagen (keine Ersparnis gegen Benzin, im ROI „nicht bewertet“)',
    alternativ_kosten_euro: 'Alternativkosten (€)',
    kennung_in_steuerung: 'Kennung in der Steuerung (evcc vehicleName, openWB Fahrzeug)',
    fahrzeugart: 'Fahrzeugart',
    km_bestaetigt_ab: 'Kilometer zählen ab',
  }, { fahrzeugart: ausOptionen(FAHRZEUGART_OPTIONEN) }),
  speicher: labelsFuer(PARAM_SPEICHER, {
    kapazitaet_kwh: 'Kapazität (kWh)',
    nutzbare_kapazitaet_kwh: 'Nutzbare Kapazität (kWh)',
    max_ladeleistung_kw: 'Max. Ladeleistung (kW)',
    max_entladeleistung_kw: 'Max. Entladeleistung (kW)',
    wirkungsgrad_prozent: 'Wirkungsgrad (%)',
    laedt_aus_netz: 'Lädt aus dem Netz (z. B. Backup-/Notladung)',
    arbitrage_faehig: 'Arbitrage-fähig (Netzladen bei Niedrigtarif)',
    lade_durchschnittspreis_cent: 'Ø Ladepreis (ct/kWh)',
    entlade_vermiedener_preis_cent: 'Ø Entladepreis (ct/kWh)',
    kopplung: 'Kopplung',
  }, { kopplung: SPEICHER_KOPPLUNG_LABELS }),
  waermepumpe: labelsFuer(PARAM_WAERMEPUMPE, {
    leistung_kw: 'Nennleistung (kW)',
    wp_art: 'Wärmepumpenart',
    effizienz_modus: 'Berechnungsmodus für Effizienz',
    jaz: 'Jahresarbeitszahl (JAZ)',
    scop_heizung: 'SCOP Heizung',
    scop_warmwasser: 'SCOP Warmwasser',
    vorlauftemperatur: 'Vorlauftemperatur (EU-Label)',
    cop_heizung: 'COP Heizung',
    cop_warmwasser: 'COP Warmwasser',
    getrennte_strommessung: 'Getrennte Strommessung (Heizen / Warmwasser)',
    heizwaermebedarf_kwh: 'Heizwärmebedarf (kWh/Jahr)',
    warmwasserbedarf_kwh: 'Warmwasserbedarf (kWh/Jahr)',
    waermebedarf_kwh: 'Wärmebedarf (kWh/Jahr)',
    pv_anteil_prozent: 'PV-Anteil (%)',
    alter_energietraeger: 'Energieträger der Vergleichsheizung',
    alter_preis_cent_kwh: 'Preis der Vergleichsheizung (ct/kWh)',
    alternativ_zusatzkosten_jahr: 'Zusatzkosten der Vergleichsheizung (€/Jahr)',
    alternativ_kosten_euro: 'Alternativkosten (€)',
    sg_ready: 'SG Ready (Smart Grid fähig)',
    innengeraete: 'Innengeräte',
    abgrenzung: 'Fremdanteil auf den Zählern',
    kuehlung_art: 'Kühlung',
  }, {
    wp_art: WP_ART_LABELS,
    effizienz_modus: ausOptionen(WP_EFFIZIENZ_MODUS_OPTIONEN),
    vorlauftemperatur: ausOptionen(WP_VORLAUF_OPTIONEN),
    alter_energietraeger: ausOptionen(WP_ENERGIETRAEGER_OPTIONEN),
    kuehlung_art: ausOptionen(WP_KUEHLUNG_OPTIONEN),
  }),
  wallbox: labelsFuer(PARAM_WALLBOX, {
    max_ladeleistung_kw: 'Max. Ladeleistung (kW)',
    bidirektional: 'Bidirektional (V2H/V2G)',
    pv_optimiert: 'PV-Überschussladen möglich',
    ist_dienstlich: 'Ausschließlich dienstliches Laden (Dienstwagen)',
    oberflaeche_url: 'Adresse der Hersteller-Oberfläche',
  }),
  wechselrichter: labelsFuer(PARAM_WECHSELRICHTER, {
    max_leistung_kw: 'Max. Leistung (kW)',
  }),
  'pv-module': labelsFuer(PARAM_PV_MODULE, {
    anzahl_module: 'Anzahl Module',
    modul_leistung_wp: 'Leistung pro Modul (Wp)',
    modul_typ: 'Modul-Typ',
    ausrichtung_grad: 'Azimut (°)',
    leistung_kwp: 'Leistung (kWp)',
  }),
  balkonkraftwerk: labelsFuer(PARAM_BALKONKRAFTWERK, {
    leistung_wp: 'Leistung pro Modul (Wp)',
    anzahl: 'Anzahl Module',
    ausrichtung: 'Ausrichtung',
    neigung_grad: 'Neigung (Grad)',
    hat_speicher: 'Mit Speicher (z.B. Anker SOLIX)',
    speicher_kapazitaet_wh: 'Speicher-Kapazität (Wh)',
    wechselrichter_leistung_w: 'Wechselrichter-Leistung (W)',
  }),
  sonstiges: labelsFuer(PARAM_SONSTIGES, {
    kategorie: 'Kategorie',
    beschreibung: 'Beschreibung',
    zaehler_art: 'Was wird gezählt?',
    zaehler_einheit: 'Einheit',
  }, { kategorie: SONSTIGES_KATEGORIE_LABELS, zaehler_art: ZAEHLER_ART_LABELS }),
}

/** Anzeige-Label eines Parameters (Formular-Wortlaut mit Einheit), sonst `null` (der Leser fällt auf die Ableitung zurück). */
export function parameterLabel(typ: string, key: string): string | null {
  return PARAMETER_LABELS[typ]?.labels[key] ?? null
}

/** Klartext eines Enum-Werts, wo eine Options-Liste ihn kennt, sonst `null` (der Wert bleibt roh). */
export function parameterWertLabel(typ: string, key: string, wert: string): string | null {
  return PARAMETER_LABELS[typ]?.werte[key]?.[wert] ?? null
}

/** Was eine Anzeige als Namen eines Parameters zeigt: das Label, sonst die Ableitung aus dem Schlüssel
 *  (`max_ladeleistung_kw` ⇒ «max ladeleistung kw», der Stand vor Kosmetik rc13). */
export function parameterAnzeigeName(typ: string, key: string): string {
  return parameterLabel(typ, key) ?? key.replace(/_/g, ' ')
}
