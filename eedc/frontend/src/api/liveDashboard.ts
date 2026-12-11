/**
 * Live Dashboard API Client
 */

import { api } from './client'
import type { GrundAngabe, KorrekturLaufStart, QuellePruefung } from './datenquellen'
import type { LageSatz, SpanneTag } from './aussichten'

export interface LiveKomponente {
  key: string
  label: string
  icon: string
  erzeugung_kw: number | null
  verbrauch_kw: number | null
  parent_key?: string | null
  leistung_kwp?: number | null  // PV-Strings: installierte Leistung für Auslastungs-Anzeige
  /**
   * #398: aktueller Betriebsmodus einer Wärmepumpe/Klimaanlage.
   * `null`/fehlend heißt „keine Zuordnung, kein HA, kein verwertbarer Zustand" —
   * NICHT „aus". Der Klartext kommt vom Backend mit (Kanon-SoT
   * `core/betriebsmodus.py`); der Client führt bewusst KEINE zweite Tabelle.
   */
  betriebsmodus?: string | null
  betriebsmodus_label?: string | null
  /**
   * P-433-1 (Konzept #433 E6): die gemessene Aktion NEBEN dem Kanon-Wert — heute nur
   * `leerlauf` aus `hvac_action: idle`. Der Kanon-Wert bleibt (`heizen` bleibt `heizen`);
   * der Klartext kommt wie beim Modus vom Backend. Anzeige: `ui/ModusChip.tsx::modusKlartext`.
   */
  betriebsmodus_aktion?: 'leerlauf' | null
  betriebsmodus_aktion_label?: string | null
  // ── #341/#348: Merkmale für die Gruppierung im Energiefluss (Bau A) ──
  // Reine Anreicherung, alle optional: fehlen sie (älteres Backend), fällt die
  // Gruppierung auf ihre letzte Stufe. Leser: `components/live/energieFlussLayout.ts`.
  /** Investitionstyp — an jedem Investitions-Knoten, nie an netz/haushalt/pv_gesamt. */
  typ?: string | null
  /** Nur Sonstiges: die gepflegte Kategorie (erzeuger · abgabe · speicher · verbraucher · zaehler …), roh. */
  kategorie?: string | null
  /** Nur `pv_*`, nur bei gepflegter Ausrichtung (kein Süd-Default); „Ost-West" ist EIN Label. */
  ausrichtung_label?: string | null
  /** Nur `pv_*`: ID des Trägers (Wechselrichter oder Balkonkraftwerk; BKW-Rest trägt die eigene). */
  traeger_id?: number | null
  /** Nur `pv_*`, genau dann gesetzt, wenn `traeger_id` es ist: der Name des Trägers (Nachtrag A1b). */
  traeger_label?: string | null
  /** Nur `batterie_*`: nutzbare Kapazität in kWh (Backend-SoT). */
  kapazitaet_kwh?: number | null
  /** Nur `wallbox_*`: die zugeordneten Autos — dieselbe Zuordnung wie `parent_key`. */
  fahrzeuge?: LiveFahrzeug[] | null
  /** Nur `wallbox_*`: „eindeutig" bei genau einer live liefernden Wallbox, sonst „geschaetzt". */
  fahrzeuge_zuordnung?: 'eindeutig' | 'geschaetzt' | null
  // ── P-433-2b K2a: was die Steuerung über das Fahrzeug am Ladepunkt sagt (Textfeld `fahrzeug_am_ladepunkt`) ──
  // Reine Anzeige; kein drittes Zuordnungswort (K2-6) — ein Treffer, ein Gast und ein unbekanntes Fahrzeug heißen
  // «eindeutig» mit `fahrzeuge_quelle: 'steuerung'`.
  /** `'steuerung'`, wenn `fahrzeuge` (bzw. Gast/unbekannt) aus der Fahrzeugerkennung der Steuerung kommt. */
  fahrzeuge_quelle?: 'steuerung' | null
  /** Die Steuerung kennt kein Fahrzeug, aber eines hängt dran — «Gastfahrzeug». */
  gast?: boolean
  /** Die Steuerung nennt ein Fahrzeug, das kein E-Auto als Kennung trägt (Name im Daten-Checker, nicht hier). */
  fahrzeug_unbekannt?: boolean
  // ── P-433-3 S1 (#432): Gerätewerte einer Wärmepumpe — reine Anzeige (Hub-Überblick) ──
  // Nur `waermepumpe_*`, `null`/fehlend ohne Zuordnung. Das anlagenweite
  // `warmwasser_temperatur_c` der Antwort bleibt daneben (erste WP mit Wert).
  /** Vorlauftemperatur in °C. */
  vorlauf_c?: number | null
  /** Rücklauftemperatur in °C. */
  ruecklauf_c?: number | null
  /** Spreizung Vorlauf − Rücklauf in K — vom Backend gerechnet (Layer `temperatur.spreizung_k`), der Client zeigt sie nur. */
  spreizung_k?: number | null
  /** Warmwasser-Temperatur DIESES Geräts in °C. */
  warmwasser_c?: number | null
  /** Leistung der Zusatzheizung (Heizstab) in W — ein Teil von `verbrauch_kw`, nie dazu addiert. */
  heizstab_w?: number | null
  // ── P-433-2b K1 (Konzept #433, E-Mobilität): Zustand und Sitzung am Ladepunkt — reine Anzeige ──
  // Nur `wallbox_*`, `null`/fehlend ohne Zuordnung. Gemessen, nie aus kW abgeleitet (K-2); die Klartexte kommen vom
  // Backend-Kanon (`core/zustands_kanon.py`), der Client führt keine zweite Tabelle.
  ladezustand?: string | null
  ladezustand_label?: string | null
  lademodus?: string | null
  lademodus_label?: string | null
  /** Laufende (oder letzte) Sitzung: kWh und Dauer in s — Werte der Steuerung. */
  sitzung?: LiveSitzung | null
  ladestrom_a?: number | null
  phasen_aktiv?: number | null
  /** Ladeziel der Steuerung in %. */
  ziel_prozent?: number | null
  /** Restzeit der Steuerung in min. */
  restzeit_min?: number | null
}

/** Die Sitzung am Ladepunkt (P-433-2b K1). */
export interface LiveSitzung {
  kwh: number | null
  dauer_s: number | null
}

/**
 * Ein E-Auto in der Wallbox-Kachel (#341/#348, Plan 1.4a) — auch ohne eigenen
 * Knoten (nur Ladestand, Leistungssensor mit der Wallbox geteilt).
 */
export interface LiveFahrzeug {
  investition_id: number
  label: string
  soc: number | null
  /** kW, vorzeichenbehaftet: positiv lädt, negativ gibt ab (V2H); `null` = nicht getrennt gemessen. */
  kw: number | null
  v2h: boolean
  // ── P-433-2b K1: was das Fahrzeug selbst meldet (Builder `_fahrzeug_emob`), jeder Wert einzeln optional ──
  reichweite_km?: number | null
  /** Ladezustand des Fahrzeugs (Kanon `ladezustand_fahrzeug`) und Klartext. */
  ladezustand?: string | null
  ladezustand_label?: string | null
  ziel_prozent?: number | null
  restzeit_min?: number | null
  /** Zone: `true` zu Hause, `false` unterwegs, `null` ohne Zuordnung. */
  zu_hause?: boolean | null
  /** Stammdatum `ist_dienstlich`. */
  dienstwagen?: boolean
  /** P-433-2b K4: Kilometerstand des zugeordneten km-Zählers (ganze km), nur mit Wert. */
  km_stand?: number | null
}

export interface LiveGauge {
  key: string
  label: string
  wert: number
  min_wert: number
  max_wert: number
  einheit: string
}

/** Ein Innengerät einer Split-Klimaanlage im Live-Bild (#263). */
export interface LiveInnengeraet {
  investition_id: number
  innengeraet_id: number
  bezeichnung: string
  leistung_w: number | null
  soll_temperatur_c: number | null
  ist_temperatur_c: number | null
}

export interface LiveDashboardResponse {
  anlage_id: number
  anlage_name: string
  zeitpunkt: string
  verfuegbar: boolean

  komponenten: LiveKomponente[]
  summe_erzeugung_kw: number
  summe_verbrauch_kw: number
  summe_pv_kw: number
  /**
   * P-433-1 (Konzept #433 E7 a): was das Haus jetzt verbraucht — Σ Quellen − Einspeisung
   * − Σ Speicherladung − Abgabe. `null`/fehlend ohne Netzwert (oder älteres Backend).
   */
  verbrauch_gesamt_kw?: number | null

  gauges: LiveGauge[]

  heute_pv_kwh: number | null
  heute_einspeisung_kwh: number | null
  heute_netzbezug_kwh: number | null
  heute_eigenverbrauch_kwh: number | null
  /** Teil 2u: Autarkie und Eigenverbrauchsquote des Tages aus dem Backend (Layer) — der Client rechnet sie nicht. */
  heute_autarkie_prozent?: number | null
  heute_eigenverbrauch_quote_prozent?: number | null
  /** Teil 2u: Netz-Anteil der Speicher-Entladung (mit Netzlade-Zähler) — kein Eigenverbrauch. */
  heute_netzstrom_ueber_speicher_kwh?: number | null

  gestern_pv_kwh: number | null
  gestern_einspeisung_kwh: number | null
  gestern_netzbezug_kwh: number | null
  gestern_eigenverbrauch_kwh: number | null

  heute_kwh_pro_komponente: Record<string, number> | null

  warmwasser_temperatur_c: number | null
  /**
   * #263 — Live-Werte je Innengerät einer Split-Klimaanlage. Reine Anzeige:
   * sie gehen in keine Summe und keine Bilanz. `null`, solange kein einziger
   * Wert ankommt.
   */
  innengeraete?: LiveInnengeraet[] | null
  /** P-433-2b K1: Autos an keiner live liefernden Wallbox (Hub-Karte E-Auto); Autos an einer Wallbox stehen dort. */
  fahrzeuge_ohne_wallbox?: LiveFahrzeug[] | null
  /** Themen-Kacheln (4.2.0): je Gerät mit «Überblick» die Themen mit Wert — reine Anzeige; `null` ohne jeden Wert. */
  themen?: LiveThema[] | null
}

/** Themen-Kacheln (4.2.0): ein Eintrag mit Wert **wie geliefert** — formatiert wird nur hier im Client. */
export interface LiveThemaEintrag {
  id: string
  label: string
  /** Roher State (HA) bzw. Payload (MQTT) als Text. */
  wert: string
  /** `unit_of_measurement` (HA); über MQTT leer. */
  einheit: string
  /** `last_changed` (HA) bzw. Empfang (MQTT), ISO — `null` ohne Angabe. */
  zeitpunkt: string | null
  device_class: string | null
  quelle: 'ha' | 'mqtt'
  /** TH-E2: `entity_id` (HA) bzw. das volle Inbound-Topic (MQTT) — Tooltip der Karte «Themen»; fehlt bei älterem Backend. */
  kennung?: string | null
}

/** Themen-Kacheln (4.2.0): ein Thema eines Geräts — Store-Reihenfolge, Einträge ohne Wert fehlen. */
export interface LiveThema {
  investition_id: number
  id: string
  name: string
  eintraege: LiveThemaEintrag[]
}

export interface WetterStunde {
  zeit: string
  temperatur_c: number | null
  wetter_code: number | null
  wetter_symbol: string
  bewoelkung_prozent: number | null
  niederschlag_mm: number | null
  globalstrahlung_wm2: number | null
}

export interface VerbrauchsStunde {
  zeit: string
  pv_ertrag_kw: number
  verbrauch_kw: number
  pv_ml_prognose_kw?: number | null  // Heute-Reihe der gewählten Quelle (SFML oder Solcast, N-761); gilt nur mit `prognose_quelle_hat_profil`
}

export interface LiveWetterResponse {
  anlage_id: number
  verfuegbar: boolean
  // Grund bei !verfuegbar: 'keine_koordinaten' (Stammdaten-Lücke) | 'abruf_fehlgeschlagen'
  // (Koordinaten da, OpenMeteo-Abruf/Cache vorübergehend down — kein User-Fehler).
  grund?: 'keine_koordinaten' | 'abruf_fehlgeschlagen' | null
  aktuell: WetterStunde | null
  stunden: WetterStunde[]
  temperatur_min_c: number | null
  temperatur_max_c: number | null
  sonnenstunden: number | null
  sonnenstunden_bisher: number | null
  sonnenstunden_rest: number | null
  pv_prognose_kwh: number | null
  /** Σ der Prognose-Slots ab jetzt — der gemessene Rest, nicht die Differenz. */
  pv_prognose_rest_kwh: number | null
  /** IST bisher + Rest. Ergänzt `pv_prognose_kwh`, ersetzt ihn nicht. */
  pv_prognose_heute_rollend_kwh: number | null
  /** Was heute bis jetzt tatsächlich erzeugt wurde. */
  pv_ist_bisher_kwh: number | null
  /** Päckchen CC: Nachführ-Faktor aus dem gemessenen Vormittag (1,0 = Modell); null, wenn der Rest einer anderen
   *  Quelle folgt. `pv_prognose_rest_kwh` = `pv_prognose_rest_modell_kwh` × Faktor. */
  pv_prognose_nachfuehr_faktor?: number | null
  /** Päckchen CC: dieselbe Verschiebung in ganzen Prozent — nur ab ±5 %, sonst null (Satz in «Solar-Aussicht»). */
  pv_prognose_nachfuehr_prozent?: number | null
  /** Päckchen CC: der Rest aus dem Modell, vor der Nachführung. */
  pv_prognose_rest_modell_kwh?: number | null
  /** Päckchen CC: Σ Prognose-Slots bis zur IST-Grenze — der Nenner des Faktors. */
  pv_prognose_soll_bisher_kwh?: number | null
  /** ADR-002 P4 (N-690): gesetzt, wenn Tageswert/PV-Kurve von heute aus einem
   *  unvollständigen Wetterabruf stammen — der Wert bleibt, die Antwort sagt es. */
  pv_prognose_hinweis?: string | null
  grundlast_kw: number | null
  verbrauchsprofil: VerbrauchsStunde[]
  profil_typ?: string  // "individuell_werktag", "individuell_wochenende", "bdew_h0"
  profil_quelle?: string | null  // "ha", "mqtt"
  profil_tage?: number | null  // Anzahl Tage im individuellen Profil
  /** Wie viele der 24 Stunden tragen eine echte Stichprobe (N-48). Die Freigabe des
   *  Profils zählt TAGE, und ein Tag entsteht schon aus einer einzigen Stunde — die
   *  übrigen Slots kommen aus der BDEW-Standard-Grundlast. Ohne diese Zahl liest sich
   *  `profil_tage` wie die Güte des Profils. */
  profil_slots?: number | null
  prognose_quelle?: string | null  // Aktive Prognosequelle: "eedc", "solcast", "sfml"
  prognose_quelle_hinweis?: string | null  // Fallback-Hinweis
  /** Tageszahlen der GEWÄHLTEN Quelle (null bei eedc — dann gilt der Kanon aus
   *  `prognose3Tage`). `rueckfall: 'eedc'` heißt: so weit reicht die gewählte
   *  Quelle nicht, und die Anzeige sagt es, statt still eine fremde Zahl unter
   *  ihrer Überschrift zu zeigen. */
  prognose_quelle_tage?: Array<{
    datum: string
    kwh: number | null
    vm_kwh: number | null
    nm_kwh: number | null
    rueckfall: string | null
    /** N-695: 'eedc' ⇒ die Quelle hat für diesen Tag kein Stundenprofil, VM/NM
     *  stammen aus dem eedc-Kanon (die Anzeige sagt es an den Teilwerten). */
    vm_nm_rueckfall?: string | null
  }> | null
  /** Hat die gewählte Quelle ein Stundenprofil? false ⇒ es gibt KEINEN Rest
   *  (statt eines aus fremder Kurvenform geschätzten). */
  prognose_quelle_hat_profil?: boolean
  sfml_prognose_kwh?: number | null  // Solar Forecast ML Tagesprognose
  sfml_tomorrow_kwh?: number | null  // Solar Forecast ML Morgen-Prognose
  sfml_accuracy_pct?: number | null  // Solar Forecast ML Modellgenauigkeit
  solar_noon?: string | null  // Solar Noon als "HH:MM"
  sunrise?: string | null  // Sonnenaufgang als "HH:MM"
  sunset?: string | null  // Sonnenuntergang als "HH:MM"
  /** «App: Prognose-Seiten» C3 (K3-5) / C4 (O-9): die Spanne der Quelle der Seite für heute und morgen — dieselben Felder
   *  wie im Kopf «Heute» (Cockpit → Aussicht); fehlt eine, entfällt ihre Zeile. */
  spanne_heute?: SpanneTag | null
  spanne_morgen?: SpanneTag | null
  /** K3-7 / O-9: der Lage-Satz von heute — `satz` oder `null` mit `grund`. */
  lage_satz?: LageSatz | null
}

export interface TagesverlaufSerie {
  key: string          // z.B. "pv_3", "batterie_5", "wallbox_6", "netzbezug", "einspeisung", "haushalt"
  label: string        // z.B. "PV Süd", "BYD HVS 10.2"
  kategorie: string    // "pv", "batterie", "wallbox", "waermepumpe", "sonstige", "netz", "haushalt", "preis"
  farbe: string        // Hex-Farbe
  seite: string        // "quelle" (positiv), "senke" (negativ) oder "overlay" (sekundäre Y-Achse)
  bidirektional: boolean
  einheit?: string     // z.B. "ct/kWh" — wenn gesetzt, wird auf sekundärer Y-Achse als Linie gerendert
}

export interface TagesverlaufPunkt {
  zeit: string
  werte: Record<string, number>  // {serie_key: kW-Wert mit Vorzeichen}
}

export interface TagesverlaufResponse {
  anlage_id: number
  datum: string
  serien: TagesverlaufSerie[]
  punkte: TagesverlaufPunkt[]
  uebersprungen?: string[]  // Investments ohne HA-Leistungssensor
}

export interface MqttInboundStatus {
  verfuegbar: boolean
  subscriber_aktiv: boolean
  /** N-849: der Dienst läuft UND die Verbindung zum Broker lebt (`subscriber_aktiv` bleibt wahr, wenn der Broker ablehnt).
   *  Optional nur im Typ: das Backend sendet es immer; die Anzeige wertet ein fehlendes Feld als «nicht verbunden». */
  verbunden?: boolean
  empfangene_nachrichten?: number
  letzte_nachricht?: string | null
  anlagen_mit_daten?: number[]
  broker?: string
  grund?: string
}

export interface MqttSettings {
  enabled: boolean
  host: string
  port: number
  username: string
  password: string
  quelle?: string
}

export interface MqttTestResult {
  connected: boolean
  broker?: string
  message?: string
  error?: string
}

export interface MqttSaveResult {
  gespeichert: boolean
  subscriber_gestartet: boolean
  broker?: string
}

export interface MqttTopic {
  topic: string
  label: string
  beschreibung?: string | null
  anlage: string
  typ: string
  /** Zustand statt Zahl (Betriebsmodus, HA-Bauform §9). */
  zustand?: boolean
}

export interface MqttTopicsResponse {
  topics: MqttTopic[]
}

export interface MqttCacheWert {
  topic: string
  /** Zahl; ein Zustandsfeld (Betriebsmodus) trägt den rohen Text (HA-Bauform §9). */
  wert: number | string
  zeitpunkt: string
  kategorie: 'live' | 'energy'
}

export interface MqttValuesResponse {
  werte: MqttCacheWert[]
}

// ─── MQTT Gateway Types ─────────────────────────────────────────────

export interface GatewayMapping {
  id: number
  anlage_id: number
  quell_topic: string
  ziel_key: string
  payload_typ: 'plain' | 'json' | 'json_array'
  json_pfad: string | null
  array_index: number | null
  faktor: number
  offset: number
  invertieren: boolean
  aktiv: boolean
  beschreibung: string | null
  preset_id: string | null
  erstellt_am: string
}

// ─── MQTT Gateway Presets ─────────────────────────────────────────

export interface PresetVariable {
  key: string
  label: string
  placeholder: string
  hinweis: string
  /** P-433-2b K2b: gilt, wenn die Variable leer bleibt (z. B. evcc-Prefix «evcc»). */
  vorgabe?: string
}

export interface PresetMappingInfo {
  topic_template: string
  ziel_key: string
  beschreibung: string
  payload_typ: string
  json_pfad: string | null
  faktor: number
  invertieren: boolean
}

export interface MqttPreset {
  id: string
  name: string
  hersteller: string
  gruppe: string
  beschreibung: string
  anleitung: string
  erfordert_investition: boolean
  /** P-433-2b K4: Investitionstypen, an deren Gerät die Datenquellen-Fläche den Knopf zeigt (Backend `MqttPreset.typen`). */
  typen?: string[]
  variablen: PresetVariable[]
  mappings: PresetMappingInfo[]
}

/** Antwort von «Preset anwenden» (P-433-2b K4-8: ersetzt je `ziel_key`, setzt die Quelle Gateway). */
export interface PresetApplyRequest {
  preset_id: string
  anlage_id: number
  variablen: Record<string, string>
  investition_id?: number
  /** Grund je Zählerschlüssel einer fragepflichtigen Änderung (Sensorwechsel mit Grund). */
  gruende?: Record<string, GrundAngabe>
}

export interface PresetApplyResponse {
  preset_id: string
  erstellt: number
  mappings: Record<string, unknown>[]
  ersetzt?: number
  quelle_gesetzt?: number
  ohne_feld?: string[]
  /** Sensorwechsel mit Grund: je Korrektur der Hintergrund-Lauf. */
  korrektur?: KorrekturLaufStart[]
}

export interface GatewayMappingCreate {
  anlage_id: number
  quell_topic: string
  ziel_key: string
  payload_typ?: string
  json_pfad?: string | null
  array_index?: number | null
  faktor?: number
  offset?: number
  invertieren?: boolean
  aktiv?: boolean
  beschreibung?: string | null
}

export interface GatewayMappingUpdate {
  quell_topic?: string
  ziel_key?: string
  payload_typ?: string
  json_pfad?: string | null
  array_index?: number | null
  faktor?: number
  offset?: number
  invertieren?: boolean
  aktiv?: boolean
  beschreibung?: string | null
}

export interface GatewayStatus {
  verfuegbar: boolean
  aktiv: boolean
  broker?: string | null
  topics_subscribed?: number
  mappings_gesamt?: number
  empfangen?: number
  weitergeleitet?: number
  transform_fehler?: number
  gestartet_um?: string | null
  grund?: string
}

export interface TestTopicResult {
  empfangen: boolean
  payload_raw?: string | null
  payload_typ_erkannt?: string | null
  wert?: number | null
  wartezeit_s?: number | null
  fehler?: string | null
}

export interface TransformTestResult {
  erfolg: boolean
  wert?: number
  /** P-433-2b K2b: Text bei einem Zustandsfeld (`als_text`) — unverändert, ohne Faktor/Offset. */
  wert_text?: string
  ziel_payload?: string
  fehler?: string
}

/** Eine bewertete Stunde der Day-Ahead-Kurve (#335). */
export interface BoersenpreisStunde {
  stunde: number          // 0–23, lokale Stunde der Gebotszone
  preis_cent: number      // netto, ohne Steuern/Netzentgelte — kann negativ sein
  rang: number            // 1–5 = eine der günstigsten des Fensters, 99 = Rest
  /** Ungekappt — anders als `rang` nicht auf fünf je Fenster begrenzt (N-103).
   *  Das ist die Größe, nach der der Chart färbt. */
  unter_schwelle: boolean
  /** ct/kWh unter (negativ) bzw. über dem optimierten Ø dieses Tages (N-173).
   *  Anders als der prozentuale Abstand bleibt dieser Wert gleich, wenn feste
   *  Preisbestandteile auf die Börsenkurve aufschlagen — sie verschieben Preis
   *  und Ø um denselben Betrag. */
  abstand_cent: number | null
}

export interface BoersenpreisTag {
  datum: string                                    // "2026-08-06"
  stunden: BoersenpreisStunde[]
  /** Günstig-Schwelle **dieses** Tages (Day-Ahead ist ein Tagesprodukt). */
  schwelle_cent: number | null
  optimierter_durchschnitt_cent: number | null     // Ø ohne die 3 Peaks
  tages_durchschnitt_cent: number | null           // schlichter Ø ALLER Stunden
}

export interface BoersenpreisResponse {
  anlage_id: number
  markt: string                     // "DE" | "AT"
  /** Nur Tage MIT Preisen. Fehlt einer, sagt `hinweis` warum (ADR-002/P4). */
  tage: BoersenpreisTag[]
  /** Ø Börsenpreis des laufenden Monats aus eedcs eigener stündlicher
   *  Mitschrift — `null`, solange nichts aufgezeichnet ist. */
  monats_durchschnitt_cent: number | null
  aktuelle_stunde: number | null
  heute: string | null
  hinweis: string | null
  /** Endpreis der laufenden Stunde in ct/kWh — Börsenanteil **plus**
   *  Netzentgelte, Steuern und Abgaben, also der Preis auf der Rechnung.
   *  Quelle ist ausschließlich der zugeordnete Strompreis-Sensor; ohne ihn
   *  `null`, und die Kachel fehlt (kein Rückfall auf den Tarif-Arbeitspreis,
   *  der bei dynamischem Tarif nur ein Mittelwert wäre). N-173/R2. */
  endpreis_jetzt_cent: number | null
}

export const liveDashboardApi = {
  getData: (anlageId: number, demo = false) =>
    api.get<LiveDashboardResponse>(`/live/${anlageId}${demo ? '?demo=true' : ''}`),

  getWetter: (anlageId: number, demo = false) =>
    api.get<LiveWetterResponse>(`/live/${anlageId}/wetter${demo ? '?demo=true' : ''}`),

  getTagesverlauf: (anlageId: number, demo = false) =>
    api.get<TagesverlaufResponse>(`/live/${anlageId}/tagesverlauf${demo ? '?demo=true' : ''}`),

  /** Börsenpreise heute + morgen. Kein `demo`-Schalter: die Kurve ist ein
   *  öffentlicher Marktpreis, keine Anlagendaten — im Demo-Modus dieselbe. */
  getBoersenpreise: (anlageId: number) =>
    api.get<BoersenpreisResponse>(`/live/${anlageId}/boersenpreise`),

  getMqttStatus: () =>
    api.get<MqttInboundStatus>('/live/mqtt/status'),

  getMqttValues: () =>
    api.get<MqttValuesResponse>('/live/mqtt/values'),

  getMqttSettings: () =>
    api.get<MqttSettings>('/live/mqtt/settings'),

  saveMqttSettings: (config: Partial<MqttSettings>) =>
    api.post<MqttSaveResult>('/live/mqtt/settings', config),

  testMqttConnection: (config: { host: string; port: number; username?: string; password?: string }) =>
    api.post<MqttTestResult>('/live/mqtt/test', config),

  getMqttTopics: (anlageId?: number) =>
    api.get<MqttTopicsResponse>(`/live/mqtt/topics${anlageId ? `?anlage_id=${anlageId}` : ''}`),

  deleteMqttCache: (anlageId?: number, clearRetained = false) => {
    const params = new URLSearchParams()
    if (anlageId) params.set('anlage_id', String(anlageId))
    if (clearRetained) params.set('clear_retained', 'true')
    const qs = params.toString()
    return api.delete<{ geloescht: number; retained_geloescht: number; anlage_id: number | null }>(
      `/live/mqtt/cache${qs ? `?${qs}` : ''}`,
    )
  },

  // ─── MQTT Gateway ───────────────────────────────────────────────

  getGatewayMappings: (anlageId?: number) =>
    api.get<GatewayMapping[]>(`/live/mqtt/gateway/mappings${anlageId ? `?anlage_id=${anlageId}` : ''}`),

  createGatewayMapping: (data: GatewayMappingCreate) =>
    api.post<{ mapping: GatewayMapping; gateway: Record<string, unknown> }>(
      '/live/mqtt/gateway/mappings', data,
    ),

  updateGatewayMapping: (id: number, data: GatewayMappingUpdate) =>
    api.put<{ mapping: GatewayMapping; gateway: Record<string, unknown> }>(
      `/live/mqtt/gateway/mappings/${id}`, data,
    ),

  deleteGatewayMapping: (id: number) =>
    api.delete<{ geloescht: boolean; gateway: Record<string, unknown> }>(
      `/live/mqtt/gateway/mappings/${id}`,
    ),

  getGatewayStatus: () =>
    api.get<GatewayStatus>('/live/mqtt/gateway/status'),

  reloadGateway: () =>
    api.post<{ reloaded: boolean; aktiv: boolean; mappings_geladen: number }>(
      '/live/mqtt/gateway/reload',
    ),

  testGatewayTopic: (topic: string, timeoutS = 10) =>
    api.post<TestTopicResult>(
      '/live/mqtt/gateway/test-topic', { topic, timeout_s: timeoutS },
    ),

  testGatewayTransform: (data: {
    payload: string; payload_typ?: string; json_pfad?: string | null;
    array_index?: number | null; faktor?: number; offset?: number; invertieren?: boolean; als_text?: boolean
  }) =>
    api.post<TransformTestResult>('/live/mqtt/gateway/test-transform', data),

  // ─── MQTT Gateway Presets ─────────────────────────────────────────

  getGatewayPresets: () =>
    api.get<MqttPreset[]>('/live/mqtt/gateway/presets'),

  applyGatewayPreset: (data: PresetApplyRequest) =>
    api.post<PresetApplyResponse>(
      '/live/mqtt/gateway/presets/apply', data,
    ),

  /** Sensorwechsel mit Grund: «Preset anwenden» prüfen, BEVOR gesendet wird (schreibt nichts). */
  pruefeGatewayPreset: (data: PresetApplyRequest) =>
    api.post<{ grund_erforderlich: boolean; felder: QuellePruefung[] }>(
      '/live/mqtt/gateway/presets/apply/pruefen', data,
    ),
}
