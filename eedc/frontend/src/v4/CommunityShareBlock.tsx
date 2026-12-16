/**
 * Community-Share-Block (IA-V4 Einstellungen, A1 2026-07-02) — oberster Block unter
 * Stammdaten. Zwei Teile:
 *  - {@link CommunityTeilenSchalter}: der „teilen"-Schalter (`community_auto_share`)
 *    in der Block-Überschrift (BlockShell-`badge`-Slot). Einschalten löst die
 *    einmalige Erst-Übertragung aller vorhandenen Monatswerte aus (Rainer-Klarheit
 *    2026-07-04, Variante A); danach überträgt jeder Monatsabschluss automatisch.
 *  - {@link CommunityShareBlockInhalt}: Vorschau der anonym geteilten Daten inkl.
 *    aufklappbarer VOLLSTÄNDIGER Feldliste — aus dem echten Submit-Payload
 *    (`communityApi.getPreview().vorschau` = exakt `prepare_community_data`)
 *    gerendert, nicht handgepflegt → kein Drift, wenn KPIs dazukommen. Auch bei
 *    AUSGESCHALTETEM Schalter voll lesbar/bedienbar (Gernot 2026-07-04: informierte
 *    Einwilligung — man muss VOR dem Teilen sehen können, was geteilt würde;
 *    die frühere A1-Abblendung machte die Feldliste unklickbar). Aus-Zustand
 *    kommuniziert die Konjunktiv-Statuszeile („würden geteilt") + Fußnote.
 *
 * Datenrolle strikt Community (nur `communityApi`), kein Bezug zu Investitionen.
 */
import { useCallback, useEffect, useState } from 'react'
import { MapPin, Zap } from 'lucide-react'
import { KOMPONENTEN_IDENTITAET } from '../lib'
import { useSelectedAnlage } from '../hooks'
import { anlagenApi } from '../api'
import { communityApi, type PreviewResponse, type MonatswertPreview, type CommunityDataPreview } from '../api/community'
import { REGION_NAMEN, WP_ART_LABELS, MONAT_NAMEN } from '../lib/constants'
import { WP_KUEHLUNG_OPTIONEN } from '../lib/investitionParameter'
import { fmtZahl } from '../lib'
import Alert from '../components/ui/Alert'
import Button from '../components/ui/Button'
import Switch from '../components/ui/Switch'
import ConfirmDialog from '../components/ui/ConfirmDialog'
import { mitAnzahl, plural } from '../lib/plural'

// Ausstattungs-Badge-Icons aus der Typ-Identitäts-SoT (A5) statt lokaler Kopien.
const SpeicherIcon = KOMPONENTEN_IDENTITAET['speicher'].icon
const BkwIcon = KOMPONENTEN_IDENTITAET['balkonkraftwerk'].icon
const WpIcon = KOMPONENTEN_IDENTITAET['waermepumpe'].icon
const WallboxIcon = KOMPONENTEN_IDENTITAET['wallbox'].icon
const EAutoIcon = KOMPONENTEN_IDENTITAET['e-auto'].icon
const SonstigesIcon = KOMPONENTEN_IDENTITAET['sonstiges'].icon

/** „teilen"-Schalter für die Block-Überschrift (community_auto_share).
 *  Einschalten stößt zusätzlich die Erst-Übertragung an (Fehler dabei sind ok —
 *  der Inhalt zeigt dann „Erste Übertragung steht noch aus" mit Nachhol-Knopf,
 *  und spätestens der nächste Monatsabschluss überträgt). */
export function CommunityTeilenSchalter() {
  const { selectedAnlage, refresh } = useSelectedAnlage()
  const [saving, setSaving] = useState(false)
  if (!selectedAnlage) return null
  const an = selectedAnlage.community_auto_share ?? false
  const umschalten = async () => {
    setSaving(true)
    try {
      await anlagenApi.update(selectedAnlage.id, { community_auto_share: !an })
      if (!an) {
        // Variante A: Einschalten = Einwilligung → sofortige Erst-Übertragung.
        try {
          await communityApi.share(selectedAnlage.id)
        } catch {
          // Server nicht erreichbar o. ä. — Inhalt zeigt den Ausstehend-Hinweis.
        }
      }
      await refresh()
    } finally {
      setSaving(false)
    }
  }
  return (
    <div className="flex items-center gap-2">
      {/* D14-4 (detLAN #113): Label großgeschrieben. */}
      <span className="hidden text-xs text-gray-500 dark:text-gray-400 sm:inline">Teilen</span>
      {/* B15/S3: ui/Switch-SoT statt handgebauter Kopie. */}
      <Switch checked={an} onChange={umschalten} ariaLabel="Community-Daten ohne Namen und Adresse teilen" disabled={saving} />
    </div>
  )
}

// ─── Feldliste — Labels für die pro Monat übertragenen Kennzahlen ────────────
// Reihenfolge: Basis, dann Komponenten in INVESTITION_TYP_ORDER-Logik
// (Speicher → BKW → WP → Wallbox → E-Auto → Sonstiges). Gerendert wird NUR,
// was im echten Payload vorkommt — die Liste hier liefert nur Label + Einheit.
// `janein`: ein Feld, das der Datensatz als ja/nein trägt (kein Zahlwert).
const MONATSWERT_FELDER: { key: keyof MonatswertPreview; label: string; einheit: string; janein?: boolean }[] = [
  { key: 'ertrag_kwh', label: 'PV-Ertrag', einheit: 'kWh' },
  { key: 'soll_ertrag_kwh', label: 'SOLL (PVGIS)', einheit: 'kWh' },
  { key: 'einspeisung_kwh', label: 'Einspeisung', einheit: 'kWh' },
  { key: 'netzbezug_kwh', label: 'Netzbezug', einheit: 'kWh' },
  { key: 'eigenverbrauch_kwh', label: 'Eigenverbrauch', einheit: 'kWh' },
  { key: 'autarkie_prozent', label: 'Autarkie', einheit: '%' },
  { key: 'eigenverbrauch_prozent', label: 'Eigenverbrauchsquote', einheit: '%' },
  { key: 'co2_vermieden_kg', label: 'CO₂ eingespart', einheit: 'kg' },
  { key: 'speicher_ladung_kwh', label: 'Speicher-Ladung', einheit: 'kWh' },
  { key: 'speicher_entladung_kwh', label: 'Speicher-Entladung', einheit: 'kWh' },
  { key: 'speicher_ladung_netz_kwh', label: 'Speicher-Ladung aus Netz', einheit: 'kWh' },
  { key: 'bkw_erzeugung_kwh', label: 'BKW-Erzeugung', einheit: 'kWh' },
  { key: 'bkw_eigenverbrauch_kwh', label: 'BKW-Eigenverbrauch', einheit: 'kWh' },
  { key: 'bkw_speicher_ladung_kwh', label: 'BKW-Speicher-Ladung', einheit: 'kWh' },
  { key: 'bkw_speicher_entladung_kwh', label: 'BKW-Speicher-Entladung', einheit: 'kWh' },
  { key: 'wp_stromverbrauch_kwh', label: 'Wärmepumpe Stromverbrauch', einheit: 'kWh' },
  { key: 'wp_heizwaerme_kwh', label: 'Wärmepumpe Heizwärme', einheit: 'kWh' },
  // „Heizwärme" darüber sagt die Größe, diese Zeile sagte sie nicht — dieselbe
  // Klasse, halb gelöst. Beide Werte sind thermisch (01.09.2026).
  { key: 'wp_warmwasser_kwh', label: 'Wärmepumpe Warmwasser-Wärme', einheit: 'kWh' },
  { key: 'wp_strom_kuehlen_kwh', label: 'Wärmepumpe Strom Kühlen', einheit: 'kWh' },
  { key: 'wp_strom_funktionsfremd_abzug_kwh', label: 'Wärmepumpe Strom-Abzug für die Arbeitszahl (Kühlen · Lüften · Entfeuchten)', einheit: 'kWh' },
  { key: 'wp_jaz_belastbar', label: 'Wärmepumpe Arbeitszahl belastbar', einheit: '', janein: true },
  { key: 'wallbox_ladung_kwh', label: 'Wallbox-Ladung', einheit: 'kWh' },
  { key: 'wallbox_ladung_pv_kwh', label: 'Wallbox-Ladung aus PV', einheit: 'kWh' },
  { key: 'wallbox_ladevorgaenge', label: 'Wallbox-Ladevorgänge', einheit: '' },
  { key: 'eauto_ladung_gesamt_kwh', label: 'E-Auto-Ladung gesamt', einheit: 'kWh' },
  { key: 'eauto_ladung_pv_kwh', label: 'E-Auto-Ladung aus PV', einheit: 'kWh' },
  { key: 'eauto_ladung_extern_kwh', label: 'E-Auto-Ladung extern', einheit: 'kWh' },
  { key: 'eauto_km', label: 'E-Auto gefahrene Kilometer', einheit: 'km' },
  { key: 'eauto_v2h_kwh', label: 'E-Auto V2H-Entladung', einheit: 'kWh' },
  // E-20: das Feldpaar «Ladung je 100 km» — eine gesendete 0 steht als 0,0 da («kein Wert» für den Server).
  { key: 'eauto_verbrauch_basis_kwh', label: 'E-Auto Ladung für „Ladung je 100 km“', einheit: 'kWh' },
  { key: 'eauto_verbrauch_basis_km', label: 'E-Auto Kilometer für „Ladung je 100 km“', einheit: 'km' },
  { key: 'sonstiges_verbrauch_kwh', label: 'Sonstiges Stromverbrauch', einheit: 'kWh' },
]

/** N-833: Anzeige der Angabe `herkunft` im Datensatz. */
const HERKUNFT_LABEL: Record<'addon' | 'standalone', string> = {
  addon: 'Home-Assistant-Add-on',
  standalone: 'Standalone',
}

/** Jüngster Monatswert je Feld: Wert + Herkunftsmonat (Payload ist chronologisch). */
function letzterWert(monatswerte: MonatswertPreview[], key: keyof MonatswertPreview) {
  for (let i = monatswerte.length - 1; i >= 0; i--) {
    const wert = monatswerte[i][key]
    if (wert !== null && wert !== undefined) {
      return { wert: wert as number | boolean, jahr: monatswerte[i].jahr, monat: monatswerte[i].monat }
    }
  }
  return null
}

function DetailZeile({ label, wert }: { label: string; wert: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 text-sm">
      <dt className="text-gray-500 dark:text-gray-400">{label}</dt>
      <dd className="whitespace-nowrap text-right font-medium text-gray-900 dark:text-white">{wert}</dd>
    </div>
  )
}

/** Aufklappbare vollständige Feldliste — direkt aus dem Submit-Payload.
 *  (Export nur für den Test — im UI ausschließlich Teil dieses Blocks.) */
export function GeteilteFelderDetail({ v }: { v: CommunityDataPreview }) {
  // Anlagendaten: feste Felder + nur tatsächlich gesendete Komponenten-Angaben.
  const anlagenZeilen: { label: string; wert: string }[] = [
    { label: 'Region', wert: REGION_NAMEN[v.region] || v.region },
    { label: 'Leistung', wert: `${fmtZahl(v.kwp, 1)} kWp` },
    { label: 'Ausrichtung', wert: v.ausrichtung },
    { label: 'Neigung', wert: `${v.neigung_grad}°` },
  ]
  // N-833: ohne gepflegtes Installationsdatum geht kein Jahr mit — dann auch keine Zeile.
  if (v.installation_jahr != null) anlagenZeilen.push({ label: 'Installationsjahr', wert: String(v.installation_jahr) })
  if (v.soll_jahr_kwh) anlagenZeilen.push({ label: 'SOLL im Jahr (PVGIS)', wert: `${fmtZahl(v.soll_jahr_kwh, 0)} kWh` })
  if (v.speicher_kwh) anlagenZeilen.push({ label: 'Speicher-Kapazität', wert: `${fmtZahl(v.speicher_kwh, 1)} kWh` })
  if (v.wp_art) anlagenZeilen.push({ label: 'Wärmepumpen-Art', wert: WP_ART_LABELS[v.wp_art] || v.wp_art })
  // Kühlung der Wärmepumpe: dieselben Wörter wie im Formular der Wärmepumpe (Feld „Kühlung").
  if (v.kuehlung_art) anlagenZeilen.push({
    label: 'Kühlung',
    wert: WP_KUEHLUNG_OPTIONEN.find((o) => o.value === v.kuehlung_art)?.label ?? v.kuehlung_art,
  })
  if (v.wallbox_kw) anlagenZeilen.push({ label: 'Wallbox-Ladeleistung', wert: `${fmtZahl(v.wallbox_kw, 1)} kW` })
  if (v.bkw_wp) anlagenZeilen.push({ label: 'BKW-Leistung', wert: `${fmtZahl(v.bkw_wp, 0)} Wp` })
  if (v.sonstiges_bezeichnung) anlagenZeilen.push({ label: 'Sonstiges-Bezeichnung', wert: v.sonstiges_bezeichnung })
  // N-833: welche eedc-Fassung sendet.
  if (v.eedc_version) anlagenZeilen.push({ label: 'eedc-Version', wert: v.eedc_version })
  if (v.herkunft) anlagenZeilen.push({ label: 'Herkunft', wert: HERKUNFT_LABEL[v.herkunft] })

  // Monats-Kennzahlen: nur Felder, die in mindestens einem Monat vorkommen.
  // R15-8 (Rainer, GPN #160): Beispiel-Monat = letzter ABGESCHLOSSENER Monat —
  // der jüngste geteilte kann der laufende (unvollständige) sein; ein
  // abgeschlossener ist sofort gegen den Monatsabschluss prüfbar. Fallback:
  // jüngster vorhandener. Der Referenz-Monat steht EINMAL in der Überschrift
  // (Gernot 2026-07-04); nur davon abweichende Werte tragen ihre Monatsangabe
  // einzeln (auch Werte, die es nur im laufenden Monat gibt).
  const heute = new Date()
  const istLaufend = (m: MonatswertPreview) =>
    m.jahr === heute.getFullYear() && m.monat === heute.getMonth() + 1
  const abgeschlossene = v.monatswerte.filter((m) => !istLaufend(m))
  const werteBasis = abgeschlossene.length > 0 ? abgeschlossene : v.monatswerte
  const juengster = werteBasis.length > 0 ? werteBasis[werteBasis.length - 1] : null
  const monatsZeilen = MONATSWERT_FELDER.flatMap((feld) => {
    // Bevorzugt aus abgeschlossenen Monaten; Felder, die nur im laufenden
    // Monat existieren, fallen darauf zurück (mit Monatsangabe via `abweichend`).
    const w = letzterWert(werteBasis, feld.key) ?? letzterWert(v.monatswerte, feld.key)
    if (!w) return []
    const nk = feld.einheit === '' ? 0 : 1
    const abweichend = !juengster || w.jahr !== juengster.jahr || w.monat !== juengster.monat
    // Regel 0a: % mit Leerzeichen.
    const anzeige = feld.janein
      ? (w.wert ? 'ja' : 'nein')
      : `${fmtZahl(w.wert as number, nk)}${feld.einheit ? ` ${feld.einheit}` : ''}`
    const wert = `${anzeige}${abweichend ? ` (${MONAT_NAMEN[w.monat]} ${w.jahr})` : ''}`
    return [{ label: feld.label, wert }]
  })

  return (
    <details className="border-t border-gray-100 dark:border-gray-800 pt-3">
      <summary className="cursor-pointer text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white">
        Geteilte Felder im Detail anzeigen ({mitAnzahl(anlagenZeilen.length + monatsZeilen.length, 'Feld', 'Felder')})
      </summary>
      <div className="mt-3 space-y-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-gray-500 dark:text-gray-400">
            Anlagendaten (einmal pro Anlage)
          </p>
          <dl className="mt-1.5 grid grid-cols-1 gap-x-8 gap-y-1 sm:grid-cols-2">
            {anlagenZeilen.map((z) => <DetailZeile key={z.label} label={z.label} wert={z.wert} />)}
          </dl>
          <p className="mt-2 text-xs text-gray-400 dark:text-gray-500">
            Dazu eine zufällige Kennung, mit der eedc deinen Eintrag beim nächsten Teilen wiederfindet und löschen kann.
          </p>
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-gray-500 dark:text-gray-400">
            Kennzahlen pro Monat
            {juengster ? ` — Beispielwerte aus ${MONAT_NAMEN[juengster.monat]} ${juengster.jahr}${abgeschlossene.length > 0 ? ' (letzter abgeschlossener Monat)' : ''}` : ''}
          </p>
          <dl className="mt-1.5 grid grid-cols-1 gap-x-8 gap-y-1 sm:grid-cols-2">
            {monatsZeilen.map((z) => <DetailZeile key={z.label} label={z.label} wert={z.wert} />)}
          </dl>
          <p className="mt-2 text-xs text-gray-400 dark:text-gray-500">
            Die Liste zeigt genau die Felder, die deine Anlage tatsächlich überträgt —
            Kennzahlen ohne Daten (z.&nbsp;B. nicht vorhandene Komponenten) werden nicht gesendet.
            Dazu gehen mit: ob die Anlage Wärmepumpe, E-Auto, Wallbox, Balkonkraftwerk oder sonstige
            Geräte hat (ja oder nein) und ob die Sendung alle Monate enthält.
          </p>
        </div>
      </div>
    </details>
  )
}

/** Vorschau der geteilten (anonymen) Daten + Übertragungsstatus; abgeblendet, wenn aus. */
export function CommunityShareBlockInhalt() {
  const { selectedAnlage, selectedAnlageId, refresh } = useSelectedAnlage()
  const [preview, setPreview] = useState<PreviewResponse | null>(null)
  const [laden, setLaden] = useState(false)
  const [uebertrage, setUebertrage] = useState(false)
  const [teilenHinweise, setTeilenHinweise] = useState<string[]>([])
  const [teilenFehler, setTeilenFehler] = useState<string | null>(null)
  // #387 Schritt 3: Steht diese Anlage noch aus? Nur Anlagen OHNE Auto-Share
  // stehen hier — die anderen senden beim nächsten Start von selbst nach.
  const [nachsendenOffen, setNachsendenOffen] = useState(false)
  const communityHash = selectedAnlage?.community_hash ?? null
  // N-833 Nachtrag (Gernot 3.12.2026): «Geteilte Daten löschen» — seit dem IA-V4-Flip rief keine Sicht
  // die Lösch-Route mehr auf. Sichtbar nur mit vom Server bestätigter Kennung (`community_hash`).
  const [loeschenFrage, setLoeschenFrage] = useState(false)
  const [geloeschtMeldung, setGeloeschtMeldung] = useState<string | null>(null)
  useEffect(() => { setGeloeschtMeldung(null) }, [selectedAnlageId])

  const ladePreview = useCallback(() => {
    if (selectedAnlageId == null) { setPreview(null); return }
    let aktiv = true
    setLaden(true)
    communityApi.getPreview(selectedAnlageId)
      .then((p) => { if (aktiv) setPreview(p) })
      .catch(() => { if (aktiv) setPreview(null) })
      .finally(() => { if (aktiv) setLaden(false) })
    return () => { aktiv = false }
  }, [selectedAnlageId])

  // communityHash als Dep: nach der Erst-Übertragung durch den Schalter (setzt
  // den Hash) lädt die Vorschau neu → `bereits_geteilt` springt ohne Reload um.
  useEffect(() => ladePreview(), [ladePreview, communityHash])

  // Nachsende-Status (#387 Schritt 3). Dieselbe Dep-Logik: nach einem Klick auf
  // „Jetzt übertragen" merkt sich der Server die Anlage, der Hinweis
  // verschwindet ohne Reload.
  useEffect(() => {
    if (selectedAnlageId == null) { setNachsendenOffen(false); return }
    let aktiv = true
    communityApi.getNachsendeStatus()
      .then((st) => {
        if (aktiv) setNachsendenOffen(st.offen.some((o) => o.anlage_id === selectedAnlageId))
      })
      .catch(() => { if (aktiv) setNachsendenOffen(false) })
    return () => { aktiv = false }
  }, [selectedAnlageId, communityHash])

  if (selectedAnlageId == null) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Keine Anlage ausgewählt.</p>
  }

  const teiltAuto = selectedAnlage?.community_auto_share ?? false
  const v = preview?.vorschau
  const region = v ? (REGION_NAMEN[v.region] || v.region) : null

  // Nachhol-Pfad: Schalter ist an, aber die Erst-Übertragung hat (noch) nicht
  // geklappt (Server offline beim Einschalten o. ä.).
  // N-833: die Demo-Anlage wird nie gesendet — der Satz ersetzt den Übertragungsstatus.
  const nichtTeilbar = preview?.nicht_teilbar_grund ?? null
  const uebertragungAusstehend = !nichtTeilbar && teiltAuto && preview != null && !preview.bereits_geteilt && preview.anzahl_monate > 0
  const jetztUebertragen = async () => {
    if (selectedAnlageId == null) return
    setUebertrage(true)
    setTeilenFehler(null)
    try {
      const antwort = await communityApi.share(selectedAnlageId)
      setTeilenHinweise(antwort.hinweise ?? [])
      setNachsendenOffen(false) // der Server hat die Anlage soeben vermerkt
      await refresh() // setzt community_hash → Vorschau lädt via Dep neu
    } catch (e) {
      // Bleibt „ausstehend"; bis 13.12.2026 schluckte dieser Zweig den Fehler, der Knopf tat scheinbar nichts. Die
      // Meldung ist der Grund aus der Antwort (`detail` der Proxy-Route `community.py`, über `ApiError.message`).
      setTeilenFehler(e instanceof Error && e.message ? e.message : 'Der Community-Server hat nicht geantwortet.')
    } finally {
      setUebertrage(false)
    }
  }

  const geteilteDatenLoeschen = async () => {
    if (selectedAnlageId == null) return
    // Fehler wirft der Aufruf weiter — der Dialog zeigt die Meldung des Servers.
    const antwort = await communityApi.delete(selectedAnlageId)
    setLoeschenFrage(false)
    setTeilenHinweise([])
    setNachsendenOffen(false)
    setGeloeschtMeldung(antwort.message)
    await refresh() // community_hash und Auto-Share sind leer → Vorschau und Status laden neu
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-600 dark:text-gray-300">
        Kennzahlen deiner Anlage im Community-Benchmark, ohne Namen und Adresse.
        Geteilt werden ausschließlich <strong>monatlich aggregierte Werte</strong> (keine
        Live- oder Tagesdaten): beim Einschalten einmalig alle vorhandenen Monatswerte,
        danach automatisch mit jedem Monatsabschluss.
        {/* R18-10 (rapahl #208): Rainers Annahme war „nur der letzte Monatsabschluss
            wird übertragen" — tatsächlich sendet JEDE Übertragung alle Monate erneut
            (Server-Upsert), rückwirkende Korrekturen kommen also an. Das hier
            sichtbar machen ersetzt das (entschieden verworfene) Submit-Log. */}
        {' '}Jede Übertragung sendet dabei <strong>alle Monatsdaten in dieser Form erneut</strong> —
        nicht nur den neuen Monat; rückwirkende Korrekturen erreichen die Community automatisch.
      </p>
      {/* Gernot 11.12.2026 (Wortlaut abgenommen): was mit den geteilten Daten öffentlich geschieht — derselbe
          Inhalt wie die Datenschutz-Erklärung des Community-Servers (Abschnitt 3.3). */}
      <p className="text-sm text-gray-600 dark:text-gray-300">
        Die Auswertungen sind öffentlich: auf energy.raunet.eu und als offene Daten zum Herunterladen
        (Lizenz CC BY 4.0). Ist deine Anlage in einem Monat die einzige ihres Bundeslands oder ihrer
        Größenklasse, ist die dort gezeigte Zahl ihr Wert — ohne Namen, Adresse und Kennung. Löschst du
        deine Daten, verschwinden sie von der Seite und aus neuen Dateien; bereits heruntergeladene
        Dateien bleiben.
      </p>

      <div>
        {laden && !preview ? (
          <p className="text-sm text-gray-400 dark:text-gray-500">Lade Vorschau …</p>
        ) : v ? (
          <div className="space-y-3">
            {/* Anlagendaten */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-gray-400 dark:text-gray-500" />
                <div>
                  <p className="text-xs text-gray-500 dark:text-gray-400">Region</p>
                  <p className="text-sm font-medium text-gray-900 dark:text-white">{region}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-yellow-500" />
                <div>
                  <p className="text-xs text-gray-500 dark:text-gray-400">Leistung</p>
                  <p className="text-sm font-medium text-gray-900 dark:text-white">{fmtZahl(v.kwp, 1)} kWp</p>
                </div>
              </div>
              <div>
                <p className="text-xs text-gray-500 dark:text-gray-400">Ausrichtung</p>
                <p className="text-sm font-medium capitalize text-gray-900 dark:text-white">{v.ausrichtung}</p>
              </div>
              <div>
                <p className="text-xs text-gray-500 dark:text-gray-400">Neigung</p>
                <p className="text-sm font-medium text-gray-900 dark:text-white">{v.neigung_grad}°</p>
              </div>
              {v.installation_jahr != null && (
                <div>
                  <p className="text-xs text-gray-500 dark:text-gray-400">Installationsjahr</p>
                  <p className="text-sm font-medium text-gray-900 dark:text-white">{v.installation_jahr}</p>
                </div>
              )}
            </div>

            {/* Ausstattung — alle mitgesendeten Komponenten-Flags */}
            {(v.speicher_kwh || v.hat_waermepumpe || v.hat_eauto || v.hat_wallbox || v.hat_balkonkraftwerk || v.hat_sonstiges) && (
              <div className="flex flex-wrap gap-2">
                {v.speicher_kwh ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2 py-1 text-xs text-green-700 dark:bg-green-900/20 dark:text-green-300">
                    <SpeicherIcon className="h-4 w-4" />
                    Speicher ({fmtZahl(v.speicher_kwh, 1)} kWh)
                  </span>
                ) : null}
                {v.hat_balkonkraftwerk && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-yellow-50 px-2 py-1 text-xs text-yellow-700 dark:bg-yellow-900/20 dark:text-yellow-300">
                    <BkwIcon className="h-4 w-4" />
                    Balkonkraftwerk{v.bkw_wp ? ` (${fmtZahl(v.bkw_wp, 0)} Wp)` : ''}
                  </span>
                )}
                {v.hat_waermepumpe && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2 py-1 text-xs text-blue-700 dark:bg-blue-900/20 dark:text-blue-300">
                    <WpIcon className="h-4 w-4" />
                    Wärmepumpe{v.wp_art ? ` (${WP_ART_LABELS[v.wp_art] || v.wp_art})` : ''}
                  </span>
                )}
                {v.hat_wallbox && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-gray-50 px-2 py-1 text-xs text-gray-700 dark:bg-gray-700 dark:text-gray-300">
                    <WallboxIcon className="h-4 w-4" />
                    Wallbox{v.wallbox_kw ? ` (${fmtZahl(v.wallbox_kw, 1)} kW)` : ''}
                  </span>
                )}
                {v.hat_eauto && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-purple-50 px-2 py-1 text-xs text-purple-700 dark:bg-purple-900/20 dark:text-purple-300">
                    <EAutoIcon className="h-4 w-4" />
                    E-Auto
                  </span>
                )}
                {v.hat_sonstiges && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-gray-50 px-2 py-1 text-xs text-gray-700 dark:bg-gray-700 dark:text-gray-300">
                    <SonstigesIcon className="h-4 w-4" />
                    Sonstiges{v.sonstiges_bezeichnung ? ` (${v.sonstiges_bezeichnung})` : ''}
                  </span>
                )}
              </div>
            )}

            {/* Übertragungsstatus */}
            {nichtTeilbar ? (
              <p className="text-sm text-gray-600 dark:text-gray-300">{nichtTeilbar}</p>
            ) : uebertragungAusstehend ? (
              <div className="flex flex-wrap items-center gap-3">
                <p className="text-sm text-yellow-600 dark:text-yellow-400">
                  Erste Übertragung steht noch aus ({fmtZahl(preview.anzahl_monate, 0)} {plural(preview.anzahl_monate, 'Monatswert', 'Monatswerte')} bereit).
                </p>
                <Button variant="secondary" size="sm" loading={uebertrage} onClick={jetztUebertragen}>
                  Jetzt übertragen
                </Button>
              </div>
            ) : nachsendenOffen ? (
              /* #387 Schritt 3 (v4.0.22) und F-73 (17.09.2026): Wer automatisch
                 teilt, sendet nach einem Update mit neuem Schema-Stand von
                 selbst nach; hier steht nur, wer es einmal von Hand tun muss.
                 Der Knopf ist derselbe wie oben (Voll-Submit), es entsteht
                 keine zweite Übertragungsart. Der Text nennt bewusst keinen
                 Termin und kein Feld mehr — beim ersten Lauf stand hier
                 „ab dem 1. September", und der Satz überlebte den Termin. */
              <div className="flex flex-wrap items-center gap-3">
                <p className="text-sm text-yellow-600 dark:text-yellow-400">
                  Seit deinem letzten Teilen hat sich geändert, was eedc der Community mitschickt
                  oder was seither hätte gesendet werden sollen. Einmal übertragen bringt deinen
                  Datensatz wieder auf den aktuellen Stand — danach verschwindet dieser Hinweis.
                </p>
                <Button variant="secondary" size="sm" loading={uebertrage} onClick={jetztUebertragen}>
                  Jetzt übertragen
                </Button>
              </div>
            ) : (
              <p className="text-sm text-gray-500 dark:text-gray-400">
                {preview?.anzahl_monate
                  ? `${fmtZahl(preview.anzahl_monate, 0)} ${plural(preview.anzahl_monate, 'Monatswert', 'Monatswerte')} ${teiltAuto ? 'werden' : 'würden'} geteilt.`
                  : 'Noch keine Monatswerte zum Teilen vorhanden.'}
              </p>
            )}

            {teilenFehler && (
              <Alert type="error" title="Übertragung fehlgeschlagen" onClose={() => setTeilenFehler(null)}>
                {teilenFehler}
              </Alert>
            )}

            {/* N-523: Der Server nimmt den Datensatz an und nennt, was er dabei
                übersprungen hat — vorher wies EIN unplausibler Monat alles ab. */}
            {teilenHinweise.length > 0 && (
              <div className="rounded-md border border-yellow-300 bg-yellow-50 p-3 text-sm text-yellow-800 dark:border-yellow-700 dark:bg-yellow-900/20 dark:text-yellow-300">
                <p className="font-medium">Der Community-Server hat Hinweise zu deinen Monatswerten:</p>
                <ul className="mt-1 list-disc pl-5">
                  {teilenHinweise.map((h) => (
                    <li key={h}>{h}</li>
                  ))}
                </ul>
                <p className="mt-1 text-xs">
                  Ein übersprungener Monat wird nicht übertragen; die übrigen Monate sind angekommen.
                  Prüfe den Monat unter Einstellungen → Monatsdaten.
                </p>
              </div>
            )}

            {/* Vollständige Feldliste — Rainer-Transparenz 2026-07-04 */}
            <GeteilteFelderDetail v={v} />
          </div>
        ) : (
          <p className="text-sm text-gray-400 dark:text-gray-500">Keine Vorschau verfügbar.</p>
        )}
      </div>

      {!teiltAuto && !nichtTeilbar && (
        <p className="text-xs text-gray-500 dark:text-gray-400">
          Teilen ist ausgeschaltet — aktiviere den Schalter „Teilen" oben in der Block-Überschrift.
        </p>
      )}

      {communityHash ? (
        <div>
          <Button variant="secondary" size="sm" onClick={() => setLoeschenFrage(true)}>
            Geteilte Daten löschen
          </Button>
        </div>
      ) : geloeschtMeldung ? (
        <p className="text-sm text-gray-500 dark:text-gray-400">{geloeschtMeldung}</p>
      ) : null}
      <ConfirmDialog
        isOpen={loeschenFrage}
        onClose={() => setLoeschenFrage(false)}
        onConfirm={geteilteDatenLoeschen}
        title="Geteilte Daten löschen"
        message="Gelöscht werden die Daten dieser Anlage auf dem Community-Server, und das automatische Teilen wird ausgeschaltet – deine Daten in eedc bleiben unverändert."
        confirmLabel="Löschen"
        variant="danger"
      />
    </div>
  )
}
