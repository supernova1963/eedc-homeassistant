/**
 * TagKomponenten — Komponenten- + Finanz-Blöcke der Cockpit/Tag-Sicht.
 *
 * Konvergenz statt zweiter Code-Pfad: baut aus den Tagesdaten ein
 * `AktuellerMonatResponse`-förmiges Objekt und füttert damit die BESTEHENDEN
 * Monat-Block-Bauer {@link baueKomponentenBloecke} + {@link finanzTeaserBlock}.
 * So hat Cockpit/Tag exakt dieselbe Block-Reihe/Optik wie Cockpit/Monat
 * (Vorgabe: „Monat ist die Vorlage für Tag und Jahr").
 *
 * Datenherkunft (kein neuer Endpoint):
 *  - Speicher (Ladung/Entladung/η/Zyklen), WP-Strom, Finanzen → direkt aus
 *    `TagWerte` (backend-aggregiert, kein Drift); Speicher-Bilanz und Wirkungsverluste
 *    aus `tagDetail` (Päckchen BB — dieselbe Tag-Zeile, im Backend gerechnet).
 *  - BKW / Sonstiges-Energie → Tagessumme der Stunden-`komponenten`
 *    je Serie, klassifiziert über die backend-gelieferte `SerieInfo`
 *    (`komponenten_kwh`-Tagesrollup ist für manche Tage leer → Stunden sind der
 *    Rückfall, der Zählerpfad aus `TagWerte` hat Vorrang).
 *  - E-Mobilität → Ladung, PV-Anteil und km des Tages fertig aus `tagDetail`
 *    (Päckchen BB2, N-783: Zählerpfad vor Leistungspfad, im Backend).
 *
 * Tagesgenau erhebbar (D1 „maximal erheben", SPEC-COCKPIT-TAG-JAHR Abschnitt F)
 * und über `tagDetail` (Endpoint `tag-detail`) zugespielt: WP-Strom-Split
 * Heizung/Warmwasser, Speicher-Netzladung (Arbitrage), Speicher effektiver
 * Ladepreis.
 *
 * ⛔ **Hier stand bis 29.08.2026: „Echt MONATLICHE KPIs (WP-Wärme/JAZ/€
 * thermisch, E-Auto-km/Verbrauch/€/V2H kein Tages-Sensor) existieren pro Tag
 * NICHT → auf Tag bewusst weggelassen (kein ‚—'-Clutter)."** Der Satz war
 * zweifach überholt und hat die Auslassung überlebt, die er begründete:
 *
 *  - **WP-Wärme und JAZ gibt es pro Tag** — seit dem 26.08. liefert der
 *    Tages-Endpunkt beides fertig aus dem Layer (W-9/W-3).
 *  - **„Weglassen statt ‚—'" ist die abgelöste Linie.** Gültig ist seit dem
 *    24.06.2026 die Gegenregel: was sensor-ableitbar, aber nicht vorhanden ist,
 *    steht als „—" **mit Grund** da; ein „—" ist Information, kein Clutter
 *    ([[feedback_sensor_ableitbar_nicht_weglassen]]). Genau danach verfahren
 *    die km- und Verbrauchs-Kacheln unten seit Langem.
 *
 * ⭐ Der Satz ist nicht nur veraltet, er war **wirksam**: Die drei Arbeitszahlen
 * je Funktion fielen im Tag ersatzlos weg, weil ihre Durchreichung fehlte — und
 * dieser Absatz las sich wie die Begründung dafür (**N-348**, 29.08.2026).
 * Was der Tag wirklich nicht kann, steht jetzt beim jeweiligen Feld.
 */
import { baueKomponentenBloecke } from './KomponentenSektionen'
import { finanzTeaserBlock } from './MonatRahmen'
import type { Block } from '../components/blocks'
import type { ParkApi } from '../components/park'
import type {
  TagWerte, StundenWert, SerieInfo, TagDetail, VerteilungVerlauf,
  WaermeTemperaturStunden, WaermeVerlaufStunde, WaermeVerlaufStunden,
} from '../api/energie_profil'
import type { WaermeVerlaufPunkt } from './waermeVerlauf'
import { stundenBereich, type StundenRaster } from '../lib/stundenBereich'
import type { AktuellerMonatResponse, SonstigesGeraet } from '../api/aktuellerMonat'

/** Tages-Daten → `AktuellerMonatResponse`-Shape (nur die von den Bauern gelesenen
 *  Felder; Rest bleibt undefined/null → „—"). `tagDetail` (optional) liefert die
 *  snapshot-teuren, tagesgenau erhebbaren Zusatzwerte. */
export function baueTagAlsMonat(
  tag: TagWerte, stunden: StundenWert[], serien: SerieInfo[], tagDetail?: TagDetail | null,
): AktuellerMonatResponse {
  const tagessumme = (key: string) => stunden.reduce((a, s) => a + (s.komponenten?.[key] ?? 0), 0)
  // Harte Regel Nr. 2 c: ein Gerät mit Zähler steht auch mit 0 in der Liste, wenn eine Stunde seinen Schlüssel trägt;
  // ohne jeden Wert (keine Zeile) steht es nicht da.
  const mitWert = (s: SerieInfo, v: number) => v > 0 || (!!s.zaehler && stunden.some((h) => h.komponenten?.[s.key] != null))
  // HP-1 (Regel Nr. 4): `bkw`, `sonstErz`/`sonstVerb` sind der Rückfall auf die Stunden-Σ — nur aus Geräten OHNE Zähler
  // (`SerieInfo.zaehler`).
  let bkw = 0, sonstErz = 0, sonstVerb = 0, sonstAbg = 0
  // Pro-Gerät-Liste (Tag): je Serie ein Gerät — Tag kennt nur Erzeugung/Verbrauch
  // (kein Eigenverbrauch-/Bezug-Split auf Stundenebene).
  const sonstigesGeraete: SonstigesGeraet[] = []
  for (const s of serien) {
    const v = tagessumme(s.key)
    if (s.typ === 'balkonkraftwerk') { if (!s.zaehler) bkw += Math.max(0, v) }
    else if (s.kategorie === 'sonstige') {
      if (s.seite === 'quelle') {
        const e = Math.max(0, v)
        if (!s.zaehler) sonstErz += e
        if (mitWert(s, e)) sonstigesGeraete.push({ bezeichnung: s.label, kategorie: 'erzeuger', erzeugung_kwh: e })
      } else if (s.seite === 'abgabe') {
        // §9.2: Abgabe an Dritte — weder Erzeugung noch Verbrauch des Hauses.
        const a = Math.abs(v); sonstAbg += a
        if (mitWert(s, a)) sonstigesGeraete.push({ bezeichnung: s.label, kategorie: 'abgabe', abgabe_kwh: a })
      } else if (s.seite === 'senke') {
        const c = Math.abs(v)
        if (!s.zaehler) sonstVerb += c
        if (mitWert(s, c)) sonstigesGeraete.push({ bezeichnung: s.label, kategorie: 'verbraucher', verbrauch_kwh: c })
      }
    }
  }
  const pos = (v: number) => (v > 0 ? v : null)
  // ⭐ Zählerlücken wie HA (§2, „Leistungspfad-Σ neben Zählerpfad"): der
  // Zählerpfad hat Vorrang. Nach einer Lücke in HA trägt er die Energie der
  // Lücke in der Folgestunde, der Leistungspfad kennt die Lückenstunden gar
  // nicht — die Σ über `komponenten` bliebe dann zu niedrig und wiche von der
  // Tagesbilanz ab. Der Leistungspfad bleibt der Rückfall für Tage ohne Zähler
  // (Rollup leer: `tag.bkw` = null, `tag.sonstiges_*` = null — der Server fällt
  // selbst schon auf die Stunden zurück, `tage_werte.py`). HP-1 (docs/HA-PARITAET.md): ein Gerät MIT Zähler, dessen
  // Quelle am Tag keine Zeile führt, bleibt ohne Wert — der Rückfall nimmt nur die Geräte ohne Zähler. Harte Regel
  // Nr. 2 c: eine 0 des Zählers (`tag.bkw` = 0) bleibt 0, `null` (kein Schlüssel) nimmt den Rückfall.
  const bkwVomZaehler = tag.bkw != null
  bkw = tag.bkw ?? bkw
  sonstErz = tag.sonstiges_erzeugung ?? sonstErz
  sonstVerb = tag.sonstiges_verbrauch ?? sonstVerb
  return {
    // Speicher (TagWerte, backend-aggregiert) + tagesgenaue Netzladung/Ladepreis (tagDetail).
    speicher_ladung_kwh: tag.speicher_ladung,
    speicher_entladung_kwh: tag.speicher_entladung,
    speicher_wirkungsgrad_prozent: tag.speicher_effizienz,
    // Die Quelle gehört zum Wert: `wirkungsgradHinweis` fällt ohne sie in den
    // Bestands-Zweig und schweigt — dann stand ein η von 100,5 % ohne ein Wort
    // in der Tageskachel (T89667 #163). Seit 15.08.2026 liefert der Tag sie
    // wie der Monat.
    speicher_wirkungsgrad_quelle: tag.speicher_effizienz_quelle,
    // Kanon seit 2026-07-28: Entladung ÷ Kapazität, im Backend gerechnet.
    // `batterie_vollzyklen` (ΔSoC ÷ 200) ist eine ANDERE Größe — sie heißt
    // jetzt „SoC-Hübe" und steht in der Energieprofil-Tabelle.
    speicher_vollzyklen: tag.speicher_vollzyklen,
    speicher_ladung_netz_kwh: tagDetail?.speicher_ladung_netz_kwh ?? null,
    speicher_effektiver_ladepreis_cent: tagDetail?.speicher_effektiver_ladepreis_cent ?? null,
    speicher_effektiver_ladepreis_quelle: tagDetail?.speicher_effektiver_ladepreis_quelle ?? null,
    // Päckchen BB: Bilanz und Wirkungsverluste des Tages rechnet das Backend aus derselben Tag-Zeile (Layer
    // `speicher_bilanz`) — hier nur durchgereicht. Ohne Tagesdetail fehlen beide Zeilen.
    speicher_bilanz_kwh: tagDetail?.speicher_bilanz_kwh ?? null,
    speicher_wirkungsverluste_euro: tagDetail?.speicher_wirkungsverluste_euro ?? null,
    speicher_verlust_pv_kwh: tagDetail?.speicher_verlust_pv_kwh ?? null,
    speicher_verlust_netz_kwh: tagDetail?.speicher_verlust_netz_kwh ?? null,
    speicher_netzladung_anteil_prozent: tagDetail?.speicher_netzladung_anteil_prozent ?? null,
    speicher_netzladung_anteil_gekappt: tagDetail?.speicher_netzladung_anteil_gekappt ?? null,
    // Wärmepumpe — Tages-Strom + Tages-Counter (Starts/Betriebsstunden, period-
    // neutraler Slot `*_summe_monat`) + tagesgenauer Strom-Split Heizung/Warmwasser
    // + thermische Wärme (tagDetail, nur mit Wärmemengenzähler → sonst null/„—").
    // Tages-Wärme ermöglicht Tages-JAZ (= Wärme ÷ Strom, im Bauer berechnet).
    wp_strom_kwh: tag.wp_strom,
    wp_strom_heizen_kwh: tagDetail?.wp_strom_heizen_kwh ?? null,
    wp_strom_warmwasser_kwh: tagDetail?.wp_strom_warmwasser_kwh ?? null,
    wp_heizung_kwh: tagDetail?.wp_heizung_kwh ?? null,
    wp_warmwasser_kwh: tagDetail?.wp_warmwasser_kwh ?? null,
    // ⛔ **Hier stand bis 26.08.2026 `(wp_heizung ?? 0) + (wp_warmwasser ?? 0)`**
    // — seit der ersten Fassung dieser Datei, und damit die zweite Stelle für
    // den Wärme-Kanon des Layers (Befund W-9, ADR-001/S1). Die Summe war
    // *richtig*; falsch war, dass sie hier stand: Der Client kannte damit die
    // eine Hälfte der Regel („sonst Heizung + Warmwasser") und nicht die
    // andere („Gesamtwert hat Vorrang"), und die Belastbarkeits-Sperre der
    // Arbeitszahl konnte er gar nicht kennen.
    wp_waerme_kwh: tagDetail?.wp_waerme_kwh ?? null,
    wp_jaz: tagDetail?.wp_jaz ?? null,
    wp_jaz_grund: tagDetail?.wp_jaz_grund ?? null,
    wp_jaz_hinweis: tagDetail?.wp_jaz_hinweis ?? null,
    wp_jaz_zaehler_kwh: tagDetail?.wp_jaz_zaehler_kwh ?? null,
    wp_jaz_nenner_kwh: tagDetail?.wp_jaz_nenner_kwh ?? null,
    // N-348: Bis 29.08.2026 endete die Durchreichung hier, und die drei
    // je-Funktion-Zeilen fielen im Tag ERSATZLOS weg — nicht als „—", sondern
    // gar nicht, weil `jazZeile` in der geteilten Blockfabrik ohne Wert UND
    // ohne Grund nichts rendert. Der Monat lieferte beides immer. Die Zeilen
    // kommen jetzt fertig aus dem Backend, wie die Gesamtzahl darüber.
    wp_jaz_heizen: tagDetail?.wp_jaz_heizen ?? null,
    wp_jaz_heizen_grund: tagDetail?.wp_jaz_heizen_grund ?? null,
    wp_jaz_warmwasser: tagDetail?.wp_jaz_warmwasser ?? null,
    wp_jaz_warmwasser_grund: tagDetail?.wp_jaz_warmwasser_grund ?? null,
    wp_jaz_kuehlen: tagDetail?.wp_jaz_kuehlen ?? null,
    wp_jaz_kuehlen_grund: tagDetail?.wp_jaz_kuehlen_grund ?? null,
    // P-433-3 S3: Zähler/Nenner je Funktion für die Herleitung in «Je Funktion».
    wp_jaz_heizen_zaehler_kwh: tagDetail?.wp_jaz_heizen_zaehler_kwh ?? null,
    wp_jaz_heizen_nenner_kwh: tagDetail?.wp_jaz_heizen_nenner_kwh ?? null,
    wp_jaz_warmwasser_zaehler_kwh: tagDetail?.wp_jaz_warmwasser_zaehler_kwh ?? null,
    wp_jaz_warmwasser_nenner_kwh: tagDetail?.wp_jaz_warmwasser_nenner_kwh ?? null,
    wp_jaz_kuehlen_zaehler_kwh: tagDetail?.wp_jaz_kuehlen_zaehler_kwh ?? null,
    wp_jaz_kuehlen_nenner_kwh: tagDetail?.wp_jaz_kuehlen_nenner_kwh ?? null,
    // E1b + D-Sicht: dieselben drei Felder wie in Monat und Jahr, aus der
    // Tages-Route. Der Tag kennt sie seit WK-16a — vorher stand hier bei
    // gemischter Ausstattung ein Strich mit dem Grund „nicht alle Geräte
    // melden Wärme".
    wp_jaz_ist_schranke: tagDetail?.wp_jaz_ist_schranke ?? false,
    wp_jaz_schranke_hinweis: tagDetail?.wp_jaz_schranke_hinweis ?? null,
    // P-433-3 S2: Heizstab-Strom und «AZ ohne Zusatzheizung» — Tag, Monat und Jahr liefern sie (Zeile in «Je Funktion»).
    wp_heizstab_kwh: tagDetail?.wp_heizstab_kwh ?? null,
    wp_jaz_ohne_zusatzheizung: tagDetail?.wp_jaz_ohne_zusatzheizung ?? null,
    wp_jaz_ohne_zusatzheizung_grund: tagDetail?.wp_jaz_ohne_zusatzheizung_grund ?? null,
    wp_jaz_ohne_zusatzheizung_hinweis: tagDetail?.wp_jaz_ohne_zusatzheizung_hinweis ?? null,
    wp_jaz_ohne_zusatzheizung_zaehler_kwh: tagDetail?.wp_jaz_ohne_zusatzheizung_zaehler_kwh ?? null,
    wp_jaz_ohne_zusatzheizung_nenner_kwh: tagDetail?.wp_jaz_ohne_zusatzheizung_nenner_kwh ?? null,
    wp_geraete: tagDetail?.wp_geraete ?? [],
    wp_moeglich: tagDetail?.wp_moeglich ?? [],
    // Bauschnitt 8: die Zeile „Kälte" der Gruppe Kühlen — der Zähler der
    // Kühlzahl darüber, aus derselben Antwort.
    wp_kaelte_kwh: tagDetail?.wp_kaelte_kwh ?? null,
    // W-18: Der Grund kommt fertig formuliert aus dem Backend — er weiss als
    // einziger, ob der Zaehler fehlt, ob er zugeordnet aber fuer diesen Tag
    // leer ist, oder ob er zurueckgesprungen ist.
    wp_waerme_grund: tagDetail?.wp_waerme_grund ?? null,
    // R-4/N-491: „gemessen ab 11:00 Uhr" — die Marke steht an der Basis-Größe
    // des Blocks (Strom), nicht an jeder abgeleiteten Zahl. Dieselbe Regel, mit
    // der N-472 die Gründe im laufenden Monat verteilt hat.
    wp_abdeckung_hinweis: tagDetail?.wp_abdeckung_hinweis ?? null,
    emob_ladung_pv_grund: tagDetail?.emob_ladung_pv_grund ?? null,
    // #263/T2 — Aufteilung Heizen/Kühlen des Tages (gemeldet von OB73-gif).
    // Die Blockfabrik zeigt den Balken bereits, sobald `wp_modus_abdeckung_h`
    // gesetzt ist — sie ist für Monat UND Tag dieselbe. Hier ist deshalb nur
    // durchzureichen, was der Tag-Endpoint liefert: **kein neuer Block, keine
    // zweite Komponente**, und der Rest kommt fertig aus dem Backend statt aus
    // einer Client-Subtraktion.
    wp_modus_strom_heizen_kwh: tagDetail?.wp_modus_strom_heizen_kwh ?? null,
    wp_modus_strom_kuehlen_kwh: tagDetail?.wp_modus_strom_kuehlen_kwh ?? null,
    wp_modus_strom_warmwasser_kwh: tagDetail?.wp_modus_strom_warmwasser_kwh ?? null,
    // E4: dieselben Segmente wie im Monat — die Blockfabrik ist geteilt.
    wp_modus_strom_lueften_kwh: tagDetail?.wp_modus_strom_lueften_kwh ?? null,
    wp_modus_strom_entfeuchten_kwh: tagDetail?.wp_modus_strom_entfeuchten_kwh ?? null,
    wp_modus_nicht_aufgeteilt_kwh: tagDetail?.wp_modus_nicht_aufgeteilt_kwh ?? null,
    wp_modus_abdeckung_h: tagDetail?.wp_modus_abdeckung_h ?? null,
    // W-17b: die Grundmenge des Balkens.
    wp_modus_strom_bezug_kwh: tagDetail?.wp_modus_strom_bezug_kwh ?? null,
    // Ohne dieses Feld zeigte der Tag die Aufteilung nur für ABGELEITETE
    // Geräte: die Blockfabrik gattert auf `wp_modus_gemessen ||
    // wp_modus_abdeckung_h > 0`, und ein Betriebsart-Zähler hat keine
    // Abdeckungs-Stunden. Monat und Jahr zeigten den Block, der Tag nie.
    wp_modus_gemessen: tagDetail?.wp_modus_gemessen ?? null,
    // N-845 (Schnitt 2): die Herkunft je Betriebsart — das Etikett der Blockfabrik.
    wp_modus_herkunft: tagDetail?.wp_modus_herkunft ?? null,
    // WP-Zähler des Tages (Issue #136/#238, Nachtrag F N1 23.11.2026): der Tageswert aus der Antwort — Kalendertag wie
    // Home Assistant, Cockpit → Monat und die Sensoren (`komponenten_starts`, `tage_werte_zusatz.py`), nicht die Summe
    // der Stunden: die Stunden zählen von 23 Uhr des Vortags bis 23 Uhr (F6) und wichen an Tagen mit Starts zwischen 23
    // und 24 Uhr ab. Die Betriebszeit kommt in ganzen Minuten; der Slot erwartet Stunden (Einheitenumrechnung).
    wp_starts_summe_monat: tag.wp_starts ?? null,
    wp_betriebsstunden_summe_monat: tag.wp_betriebszeit_min != null ? tag.wp_betriebszeit_min / 60 : null,
    // E-Mobilität — Ladung, PV-Anteil (Heim) und km des Tages kommen fertig aus tagDetail (Päckchen BB2, N-783:
    // Zählerpfad vor Leistungspfad, private Geräte wie der Monat); ohne Tagesdetail „—". PV-/Netz-Anteil der Ladung
    // nur mit Sensor. Verbrauch je 100 km und € nur im Monat → null/„—". V2H (#110) kommt als Tagesgröße aus dem
    // Zählerpfad (TagWerte); ohne V2H-Zähler „—" (geteilte Zeile „V2H-Rückspeisung").
    emob_v2h_kwh: tag.v2h_entladung ?? null,
    emob_ladung_kwh: tagDetail?.emob_ladung_kwh ?? null,
    emob_pv_anteil_prozent: tagDetail?.emob_pv_anteil_prozent ?? null,
    emob_km: tagDetail?.emob_km ?? null,
    emob_ladung_pv_kwh: tagDetail?.emob_ladung_pv_kwh ?? null,
    emob_ladung_netz_kwh: tagDetail?.emob_ladung_netz_kwh ?? null,
    bkw_erzeugung_kwh: bkwVomZaehler ? bkw : pos(bkw),
    sonstiges_erzeugung_kwh: pos(sonstErz),
    sonstiges_verbrauch_kwh: pos(sonstVerb),
    abgabe_dritte_kwh: pos(sonstAbg),
    sonstiges_geraete: sonstigesGeraete,
    investitionen_financials: sonstigesGeraete.map((g) => ({ typ: 'sonstiges', bezeichnung: g.bezeichnung })),
    // PV Tages-SOLL (OM × Lernfaktor) — für SOLL-Annotation am PV-KPI.
    soll_pv_kwh: tagDetail?.soll_pv_kwh ?? null,
    // Finanzen (TagWerte) + Tagestarif (tagDetail) für Wirkungsverluste €/Tarif-Zeile.
    netto_ertrag_euro: tag.netto_ertrag,
    einspeise_erloes_euro: tag.einspeise_erloes,
    ev_ersparnis_euro: tag.ev_ersparnis,
    netzbezug_kosten_euro: tag.netzbezug_kosten,
    einspeise_preis_cent: tagDetail?.einspeise_preis_cent ?? null,
    netzbezug_preis_cent: tagDetail?.netzbezug_preis_cent ?? null,
    // ⭐ Die Geräte hinter den Tagessummen — Futter für den `GeraeteHinweis`
    // („Aggregiert aus: …"), den die geteilte Blockfabrik ab zwei Geräten
    // zeigt. **Kein neues Element und keine zweite Komponente:** das Element
    // gibt es für Wärmepumpe, Speicher und E-Mobilität längst, es bekam im Tag
    // nur nie etwas zu lesen.
    //
    // ⛔ **Warum das kein Schönheitsfehler war.** Monat und Jahr füllten das
    // Feld, der Tag als einzige Sicht nicht — und ein fehlender Hinweis sieht
    // nicht aus wie eine Lücke, sondern wie „hier steckt ein Gerät drin".
    // dietmar1968 betreibt eine Luft-Wasser-Wärmepumpe und eine Split-
    // Klimaanlage; beide sind `typ="waermepumpe"` und stehen deshalb in
    // denselben Balken. Er verglich diesen Balken (11 kWh) mit dem Zähler
    // seiner Klimaanlage (8,71 kWh) und schrieb: *„er vermengt die Anlagen"*
    // (T89667 #221/#226/#237). Er hatte recht — nur war die Vermengung
    // gewollt (SOLL §5: Mengen dürfen nebeneinander stehen) und nirgends
    // gesagt. Genau das sagt der Hinweis jetzt auch im Tag.
    komponenten_geraete: tagDetail?.komponenten_geraete ?? {},
  } as unknown as AktuellerMonatResponse
}

/**
 * Ladezustand des Tages aus den Stundenwerten — Spanne und Stand am Tagesende.
 *
 * Der SoC ist die einzige Speicher-Größe, die **nicht** als Tagessumme existiert:
 * Er ist ein Bestand, kein Fluss, und steht deshalb weder in `TagWerte` noch im
 * Tagesdetail. Die Stunden tragen ihn (`soc_prozent`), sichtbar war er bisher nur
 * als abgewählte Spalte der Stundentabelle.
 *
 * „Tagesende" ist der **letzte gemessene** Stundenwert, nicht zwingend 23 Uhr —
 * am laufenden Tag ist das die zuletzt aggregierte Stunde. Das ist gewollt: eine
 * Lücke am Tagesrand darf keinen SoC von 0 % vortäuschen.
 *
 * ⚠ **Seit N-553 kommt dieser eine Wert aus der Antwort, nicht aus der Liste.**
 * Die Stundenliste trägt seither den Ladestand, der zur Backward-Stunde ihrer
 * Zeile gehört (also aus deren Vorzeile) — richtig für die Stundentabelle,
 * falsch für „wie voll war er zuletzt": der jüngste Messwert wandert dabei aus
 * dem Tagesraster. `soc_zuletzt_prozent` ist genau dieser Messwert. Fehlt das
 * Feld (ältere Antwort), bleibt der letzte Listenwert der Rückfall.
 *
 * Gemeldet von dietmar1968 (Forum T89667 #97, 05.08.2026): „In dieser Aufstellung
 * fehlt mir eigentlich der Batteriespeicher mit Lade- bzw. Entladeenergie kWh und
 * SOC." Ladung/Entladung standen bereits im Speicher-Block, der SoC nicht.
 */
export function socTagWerte(
  stunden: StundenWert[], socZuletzt?: number | null,
): { min: number; max: number; ende: number } | null {
  const werte = stunden.map((s) => s.soc_prozent).filter((v): v is number => v != null)
  if (werte.length === 0) return socZuletzt != null
    ? { min: socZuletzt, max: socZuletzt, ende: socZuletzt }
    : null
  return {
    min: Math.min(...werte), max: Math.max(...werte),
    ende: socZuletzt ?? werte[werte.length - 1],
  }
}

/**
 * Die 24 Stunden des Wärme/Klima-Verlaufs → Punkte für `baueWaermeVerlauf`
 * (Konzept Wärme/Klima §8, Bauschnitt 5).
 *
 * ⭐ **Keine Rechnung hier.** Die Stundenmengen verteilt das Backend so, dass
 * ihre Summe der Aufteilungs-Balken darunter ist (`tages_stapel.py`, „die
 * Stunde verteilt den Tag"). Dieser Bauer benennt nur um: x-Achse als Bereich
 * (`stundenBereich`, HA-Bauform S4-E2 A — `raster` der Wärme-Antwort: Beginn an
 * einem WP-Kanal-Tag, sonst Ende) wie im Stundenverlauf derselben Sicht,
 * Temperatur aus der Stundenantwort (Slot = Zeile), abgeleitete Wärme gibt es
 * am Tag nicht.
 */
export function baueTagWaermeVerlauf(
  zeilen: WaermeVerlaufStunde[], stunden: StundenWert[], raster: StundenRaster = 'ende',
): WaermeVerlaufPunkt[] {
  const temperatur = new Map(stunden.map((s) => [s.stunde, s.temperatur_c]))
  return zeilen.map((z) => ({
    name: stundenBereich(z.stunde, raster),
    temperatur_c: temperatur.get(z.stunde) ?? null,
    wp_strom_kwh: z.wp_strom_kwh,
    wp_waerme_kwh: z.wp_waerme_kwh,
    wp_waerme_abgeleitet_kwh: null,
    wp_kaelte_kwh: z.wp_kaelte_kwh ?? null,
    wp_modus_strom_heizen_kwh: z.wp_modus_strom_heizen_kwh,
    wp_modus_strom_warmwasser_kwh: z.wp_modus_strom_warmwasser_kwh,
    wp_modus_strom_kuehlen_kwh: z.wp_modus_strom_kuehlen_kwh,
    wp_modus_strom_lueften_kwh: z.wp_modus_strom_lueften_kwh,
    wp_modus_strom_entfeuchten_kwh: z.wp_modus_strom_entfeuchten_kwh,
    wp_modus_nicht_aufgeteilt_kwh: z.wp_modus_nicht_aufgeteilt_kwh,
    wp_modus_gemessen: z.wp_modus_gemessen,
    wp_modus_abdeckung_h: z.wp_modus_abdeckung_h,
    wp_modus_strom_bezug_kwh: z.wp_modus_strom_bezug_kwh,
    // WK-09 B2: die Funktions-Summanden derselben Stunde. `null` heißt „an
    // diesem Tag nicht erfasst" — dann gibt es die Sicht „nach Funktion" nicht.
    wp_funktion_strom_heizen_kwh: z.wp_funktion_strom_heizen_kwh ?? null,
    wp_funktion_strom_warmwasser_kwh: z.wp_funktion_strom_warmwasser_kwh ?? null,
    wp_funktion_uebrige_kwh: z.wp_funktion_uebrige_kwh ?? null,
    // P-433-3 S3: der Wärme-Stapel nach Funktion derselben Stunde (Σ = `wp_waerme_kwh`).
    wp_waerme_heizen_kwh: z.wp_waerme_heizen_kwh ?? null,
    wp_waerme_warmwasser_kwh: z.wp_waerme_warmwasser_kwh ?? null,
    wp_waerme_uebrige_kwh: z.wp_waerme_uebrige_kwh ?? null,
  }))
}

/** Komponenten-Detailblöcke (aktiv-gegated) + Finanz-Teaser für einen Tag — gleiche
 *  Bauer wie Cockpit/Monat. Reihenfolge: Komponenten …, dann Finanzen (ganz unten). */
export function baueTagKomponentenUndFinanz(
  tag: TagWerte, stunden: StundenWert[], serien: SerieInfo[], park: ParkApi, tagDetail?: TagDetail | null,
  /** Der Wärme/Klima-Verlauf des Tages (eigene Route) — ohne ihn fehlt nur der Verlauf. */
  wpVerlaufStunden?: WaermeVerlaufStunden | null,
  /** WK-16c: Verteilung & Verlauf des Tages (Stunden). Gleiche Bauform — ohne
   *  ihn fehlt genau dieser Blockteil. */
  wpVerteilung?: VerteilungVerlauf | null,
  /** N-553: jüngster gemessener Ladestand des Tages (`StundenAntwort`). */
  socZuletzt?: number | null,
  /** P-433-3 S3: Temperaturen je Wärmepumpe und Stunde (eigene Route) — ohne sie fehlt nur das Diagramm. */
  wpTemperaturen?: WaermeTemperaturStunden | null,
): Block[] {
  const d = baueTagAlsMonat(tag, stunden, serien, tagDetail)
  const finanz = finanzTeaserBlock(d, park)
  const wpVerlauf = wpVerlaufStunden
    ? baueTagWaermeVerlauf(wpVerlaufStunden.stunden, stunden, wpVerlaufStunden.raster ?? 'ende')
    : null
  return [
    ...baueKomponentenBloecke(
      d, park, 'tag', socTagWerte(stunden, socZuletzt), wpVerlauf,
      wpVerlaufStunden
        ? {
            strom: wpVerlaufStunden.ohne_stundenform_kwh,
            waerme: wpVerlaufStunden.waerme_ohne_stundenform_kwh,
            kaelte: wpVerlaufStunden.kaelte_ohne_stundenform_kwh,
            funktion: wpVerlaufStunden.funktion_ohne_stundenform_kwh,
          }
        : null,
      wpVerteilung,
      wpTemperaturen,
    ),
    ...(finanz ? [finanz] : []),
  ]
}
