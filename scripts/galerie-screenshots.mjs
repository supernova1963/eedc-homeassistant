#!/usr/bin/env node
/**
 * Screenshot-Galerie (Issue #364) — wiederholbarer Lauf statt Handarbeit.
 * ============================================================================
 *
 * Erzeugt die Bilder unter `website/src/assets/screenshots/` neu: je Ansicht
 * ein Paar `<name>.webp` (hell) und `<name>-dark.webp` (dunkel). Die Namen sind
 * **Vertrag** — `website/src/content/docs/features.mdx`, `installation.mdx` und
 * `galerie.mdx` importieren sie direkt; ein umbenanntes Bild bricht den
 * Website-Build.
 *
 * ⭐ Der Wert dieses Skripts ist der WIEDERHOLBARE LAUF, nicht die Bilder von
 * heute. Vor jedem größeren Release einmal fahren, dann zeigt die Galerie den
 * ausgelieferten Stand statt den von vor einem Jahr.
 *
 * **Format WebP** (seit 29.09.2026, vorher PNG): derselbe Bildinhalt bei rund
 * einem Fuenftel der Dateigroesse — der Ordner ist Repo-Gewicht, das bei jedem
 * Galerie-Lauf neu geschrieben wird. Playwright liefert nur PNG/JPEG, die
 * Umwandlung macht `sharp` (schon im Baum, s. oben). Die Galerie betrifft
 * ausschliesslich die Website: kein aktives Dokument unter `docs/` bindet diese
 * Bilder ein, `release.sh` spiegelt nur `eedc/backend/` und `eedc/frontend/` in
 * den Standalone, und das Add-on-Image traegt die Website nicht.
 *
 * ---------------------------------------------------------------------------
 * 1. Box aufsetzen (einmal je Lauf)
 * ---------------------------------------------------------------------------
 *
 *   # a) Demo-Datenbank als KOPIE — nie die Produktiv-DB, nie eine echte Anlage
 *   cp <eine Demo-DB> /tmp/galerie.db
 *   # ⛔ Broker-Eintrag in der KOPIE entschaerfen (gemessen 07.10.2026): `devbox-r28-demo.db`
 *   #    traegt `settings.mqtt_inbound` mit `enabled: true` und dem PRODUKTIV-Broker 10.100.1.22
 *   #    samt Zugangsdaten — ein Start gegen die unveraenderte Kopie verbindet sich dorthin.
 *   #    In der Kopie `enabled` auf false setzen; zusaetzlich die Umgebung des Servers mit
 *   #    `MQTT_ENABLED=false MQTT_HOST=127.0.0.255 MQTT_PORT=1` fahren und im Server-Log
 *   #    0 MQTT-Zeilen pruefen. Fuer das Datenquellen-Bild (Quelle „Inbound" sichtbar) danach
 *   #    in der Kopie `enabled: true` mit totem Host 127.0.0.1:1 setzen, OHNE Neustart.
 *
 *   # b) Frontend MIT Demo-Flag bauen (siehe §2 — ohne das Flag ist Cockpit/Live leer)
 *   cd eedc/frontend && VITE_DEMO_DEFAULT=true npm run build
 *
 *   # c) Box auf einem eigenen Port, Scheduler aus (Port 8200 gehoert anderen Sitzungen)
 *   cd eedc && setsid env DATABASE_URL="sqlite+aiosqlite:////tmp/galerie.db" \
 *     EEDC_DISABLE_SCHEDULER=true backend/venv/bin/python \
 *     -m uvicorn backend.main:app --host 127.0.0.1 --port 8201 &
 *   curl -s http://localhost:8201/api/health      # muss die erwartete Version melden
 *
 *   # d) Lauf
 *   node scripts/galerie-screenshots.mjs
 *   #    Die Ansichten mit `themen: true` (Datenquellen je Hub-Gerät) legen VORHER per API in der
 *   #    KOPIE die Galerie-Themen an (`GALERIE_THEMEN` unten, `themenVorbereiten`): je Gerät zwei
 *   #    Themen, Einträge auf eine HA-Entität (ohne HA amber «kein Wert»), einer auf Inbound (ohne
 *   #    Broker-Wert steht er als «Keine»), einer ohne Quelle; dazu an Wallbox/E-Auto einige
 *   #    Zustandsfelder auf eine HA-Entität (`GALERIE_ZUSTAND`, sonst kein Abschnitt «Zustand &
 *   #    Sitzung»). Idempotent — ein Thema mit demselben Namen bleibt stehen. Die
 *   #    Hub-Bilder brauchen das nicht: die Demo-Live-Antwort trägt eigene Themen
 *   #    (`live_dashboard.py::_DEMO_THEMEN`). Für den Knopf «Inbound» die Datenquellen-Ansichten
 *   #    im Nachzug nach §1a fahren (`enabled: true`, toter Host).
 *
 *   # e) ⛔ Danach das Bundle OHNE Demo-Flag zurueckbauen — sonst bleibt ein
 *   #    Demo-Build im Baum stehen, den andere Sitzungen aus `dist/` bedienen
 *   cd eedc/frontend && npm run build
 *
 * ---------------------------------------------------------------------------
 * 2. Warum der Demo-Modus noetig ist
 * ---------------------------------------------------------------------------
 *
 * Cockpit → Live liest eine ECHTZEIT-Quelle (HA/MQTT). Eine Galerie-Box hat
 * keine; ohne Demo-Modus zeigt der Energiefluss durchgehend „0 W" und ist als
 * Bild wertlos. `GET /api/live/{id}?demo=true`
 * (`backend/api/routes/live_dashboard.py::_generate_demo_data`) liefert
 * stattdessen eine ideale Galerie-Anlage: sechs PV-Strings ueber drei
 * Ausrichtungen, zwei Wallboxen, Waermepumpe, Speicher, Poolpumpe, Sauna.
 * Den Parameter haengt der CLIENT an — und zwar nur, wenn das Bundle mit
 * `VITE_DEMO_DEFAULT=true` gebaut ist (`frontend/src/lib/flags.ts`).
 * Dasselbe Flag liefert auch die Community-Sichten aus Fixtures
 * (`frontend/src/api/communityDemo.ts`), die der Community-Server fuer eine
 * unbekannte Demo-Anlage sonst nicht beantworten koennte.
 *
 * ---------------------------------------------------------------------------
 * 3. Hell/Dunkel — der Weg und warum dieser
 * ---------------------------------------------------------------------------
 *
 * Gesetzt wird `colorScheme` am Browser-Kontext (= `prefers-color-scheme`),
 * NICHT der Theme-Schalter und NICHT `localStorage['eedc-theme']`.
 *
 *   * `ThemeProvider` startet auf `'system'` und spiegelt die Medienabfrage in
 *     `html.dark` (`frontend/src/context/ThemeContext.tsx:47-54`) — ein frischer
 *     Kontext folgt also ohne jeden Handgriff.
 *   * Die **Deep-Link-Ansicht** (`?fokus=…`) erzwingt `'system'` und ignoriert
 *     `localStorage` (ebenda, Z. 26-31 + 39). Ein ueber den Schalter gesetztes
 *     Theme wuerde dort NICHT wirken — `colorScheme` ist der einzige Weg, der
 *     fuer ALLE Ansichten dieser Liste gilt.
 *   * Kein Klickpfad, kein Wissen ueber die Schalter-Position: der Lauf bleibt
 *     stabil, wenn die Kopfzeile umgebaut wird.
 *
 * Nach jedem Laden prueft das Skript `html.dark` gegen die Erwartung und bricht
 * ab, wenn es nicht passt — ein Bild im falschen Modus faellt sonst erst beim
 * Betrachten auf.
 *
 * ---------------------------------------------------------------------------
 * 4. Umgebung
 * ---------------------------------------------------------------------------
 *
 *   EEDC_BASE   Basis-URL der Galerie-Box       (Vorgabe http://localhost:8201)
 *   OUT         Zielverzeichnis der Bilder      (Vorgabe website/src/assets/screenshots)
 *   ANLAGE      Name der Anlage in der Auswahl  (Vorgabe „Demo-Anlage")
 *   NUR         Kommaliste von Ansichts-Namen   (Vorgabe: alle)
 *   CHROME      Pfad zum Chromium               (Vorgabe: Playwright-Cache)
 *
 * ---------------------------------------------------------------------------
 * 5. Bekannte Grenze: die Gruppenkacheln (gemessen 28.09.2026)
 * ---------------------------------------------------------------------------
 *
 * Der Energiefluss buendelt Gleichartiges („Ost (2)", „Laden (2)") erst, wenn
 * seine KARTE schmaler als `DESKTOP_AB_PX = 500` ist
 * (`frontend/src/components/live/energieFlussLayout.ts:184`, ausgewertet in
 * `waehleStufen`). Gemessen mit der Demo-Anlage (6 PV + 6 Verbraucher):
 *
 *   Fenster 1600 … 600 px  → Karte 1152 … 566 px → KEINE Gruppen
 *   Fenster 520 px         → Karte  486 px       → Ost/Sued/West + Laden
 *
 * Deshalb tragen die beiden Gruppen-Ansichten unten ein schmales Fenster —
 * und `cockpit_main` (Desktop) zeigt die sechs Strings einzeln. Das ist keine
 * Wahl des Skripts, sondern der gemessene Stand des Layouts.
 */
import { createRequire } from 'node:module'
import { mkdirSync, statSync } from 'node:fs'
import { resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const HIER = dirname(fileURLToPath(import.meta.url))
const REPO = resolve(HIER, '..')
const require = createRequire(resolve(REPO, 'eedc/frontend/package.json'))
const { chromium } = require('playwright-core')
// ⭐ KEINE neue Abhaengigkeit: `sharp` liegt bereits im Baum, weil Astro es fuer
// die Bildoptimierung der Website nutzt (`website/node_modules/sharp`, 0.34.5).
// Aufgeloest wird es deshalb ueber die package.json der Website — dasselbe
// Muster wie `playwright-core` ueber die des Frontends, eine Zeile darueber.
const requireWeb = createRequire(resolve(REPO, 'website/package.json'))
const sharp = requireWeb('sharp')

const CHROME = process.env.CHROME || '/home/gernot/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome'
const BASE = (process.env.EEDC_BASE || 'http://localhost:8201').replace(/\/$/, '')
const OUT = process.env.OUT || resolve(REPO, 'website/src/assets/screenshots')
const ANLAGE = process.env.ANLAGE || 'Demo-Anlage'
const NUR = (process.env.NUR || '').split(',').map(s => s.trim()).filter(Boolean)

/** Standard-Fenster der Galerie (Desktop). */
const FENSTER = { width: 1400, height: 1000 }
/** Obergrenze fuer `hoehe: 'auto'` — darueber wird abgeschnitten statt ein
 *  7000 px hohes Bild zu erzeugen, das niemand ansieht (und das die
 *  Dateigroesse der Galerie sprengt). */
const MAX_HOEHE = 2400
/** WebP-Qualitaet. 88 ist gemessen der Punkt, an dem die Schrift in den
 *  Kacheln und die duennen Chart-Linien unverändert lesbar bleiben, der Ordner
 *  aber auf rund ein Fuenftel faellt (7,22 MB PNG → s. Bericht). Screenshots
 *  sind Anschauungsbilder, keine Messbilder — verlustbehaftet ist hier richtig. */
const WEBP_QUALITAET = 88

// ───────────────────────────────────────────────────────────────────────────
// Die Ansichtsliste — EINE Konstante, hier wird gepflegt.
//
//   name     Dateiname ohne Endung (`-dark` haengt das Skript an). VERTRAG.
//   route    Hash-Route hinter der Basis-URL.
//   fenster  Abweichendes Fenster (Vorgabe FENSTER).
//   hoehe    'auto' = Fenster auf den Inhalt wachsen lassen (bis MAX_HOEHE).
//   bg       Hintergrund-Variante des Energieflusses ('default' = Tech, 'haus' …).
//   klick    CSS-Selektor (oder Liste, der Reihe nach), der nach dem Laden angeklickt wird (fehlt er ⇒ ROT).
//   speicher localStorage-Vorbelegung { Schluessel: Wert } VOR dem ersten Laden (Klapp-/Park-Zustand).
//   aufklappen  false: die Bloecke NICHT alle aufklappen (der Klappzustand kommt aus `speicher`).
//   themen   true: vor der Ansicht die Galerie-Themen per API in der Kopie anlegen (§1 d).
//   zielBlock   Titel eines Blocks: nur diesen Block ablichten (wie `fokus` ueber den Titel gesucht).
//   wegklicken  Selektoren, die weggeklickt werden, WENN es sie gibt (Hinweis-
//            banner nach einer Aenderung). Fehlen ist in Ordnung — sonst waere
//            der zweite Lauf auf derselben Datenbank rot.
//   fokus    Titel eines Blocks: dessen ⤢ wird gedrueckt (Fokus-/Vollbild).
//   ziel     CSS-Selektor: nur dieses Element ablichten (sonst das Fenster).
//   pflicht  Text, der im Bild stehen MUSS — sonst meldet der Lauf rot.
//   demo     true: die Sicht MUSS den Demo-Modus gezogen haben (`?demo=true`).
//            Fängt den teuersten Bedienfehler ab — mit einem Bundle OHNE
//            `VITE_DEMO_DEFAULT` rendert Cockpit/Live sauber, aber ueberall
//            „0 W", und `pflicht` merkt davon nichts (selbst passiert 28.09.).
// ───────────────────────────────────────────────────────────────────────────
/** Block-IDs der Datenquellen-Fläche je Investitionstyp (`DatenquellenZuordnung.tsx`: `dq-${typ}`). */
const DQ_TYPEN = ['pv-module', 'wechselrichter', 'speicher', 'balkonkraftwerk', 'e-auto', 'wallbox', 'waermepumpe', 'sonstiges']

/**
 * Galerie-Themen für die Datenquellen-Bilder (§1 d) — je Hub-Typ das ERSTE Gerät der Anlage, dieselben Namen und
 * Labels wie die Demo-Live-Antwort (`live_dashboard.py::_DEMO_THEMEN`), an der Wallbox dazu «Ladeplan (evcc)» (T-8:
 * der evcc-Rest über Themen; Beispiel wie Handbuch Bedienung §3.6). `q`: 'ha' (Entität, ohne HA amber «kein Wert») · 'inbound' (Standard-Topic) · 'keine'.
 */
const GALERIE_THEMEN = {
  waermepumpe: [
    ['Anlagenstatus', [['Verdichter', 'ha'], ['Störung', 'ha'], ['Betriebsstunden', 'inbound']]],
    ['Service', [['Nächste Wartung', 'ha'], ['Filterwechsel', 'keine']]],
  ],
  wallbox: [
    ['Ladepunkt', [['Phasen', 'ha'], ['Stromstärke', 'ha'], ['Freigabe', 'inbound']]],
    ['Ladeplan (evcc)', [['Planzeit', 'ha'], ['Restenergie', 'keine']]],
  ],
  'e-auto': [
    ['Fahrzeugzustand', [['Türen', 'ha'], ['Reifen vorne links', 'ha'], ['Fenster', 'inbound']]],
    ['Klima', [['Innentemperatur', 'ha'], ['Vorklimatisierung', 'keine']]],
  ],
}

/** Zustandsfelder, die die Vorbereitung einer HA-Entitaet zuordnet, damit der Abschnitt «Zustand & Sitzung» in der
 *  ersten Reihe steht (die Felder sind `erweitert`; zugeordnet ruecken sie in ihren Abschnitt — gemessen 1.11.2026:
 *  «Inbound» ohne Broker-Wert zaehlt dort als «keine», eine HA-Entitaet als zugeordnet). Ohne HA amber «kein Wert». */
const GALERIE_ZUSTAND = {
  wallbox: ['ladezustand', 'lademodus', 'sitzung_kwh', 'sitzung_dauer_s'],
  'e-auto': ['ladezustand_fahrzeug', 'reichweite_km', 'zu_hause'],
}

const ANSICHTEN = [
  {
    name: 'cockpit_main',
    demo: true,
    route: '#/cockpit/live',
    bg: 'default',
    hoehe: 'auto',
    pflicht: ['Energiefluss', 'Stromnetz'],
    titel: 'Cockpit → Live mit dem Energiefluss (Variante „Tech")',
  },
  {
    name: 'cockpit_live_haus',
    demo: true,
    route: '#/cockpit/live',
    bg: 'haus',
    ziel: '[data-park-id="live:energiefluss"]',
    pflicht: ['Energiefluss'],
    titel: 'Derselbe Energiefluss vor der Variante „Haus"',
  },
  {
    name: 'cockpit_live_gruppenliste',
    // §5: Gruppenkacheln gibt es erst unter 500 px Kartenbreite.
    // Fensterhoehe GEMESSEN, nicht geraten (28.09.): das Overlay hat keine
    // Mindesthoehe (bei 320/360/420/560 px fuellt es jeweils das Fenster), und
    // sein Inhalt endet bei 262 px — Kopfzeile 80 + Liste 182. 290 px lassen
    // etwas Luft, ohne das halbe Bild weiss zu machen. Groessere Gruppen gaebe
    // es nicht: an `/api/live/1?demo=true` gemessen hat die Demo-Anlage nur
    // Zweiergruppen (3 x 2 PV-Ausrichtungen, 2 Wallboxen).
    demo: true,
    route: '#/cockpit/live',
    fenster: { width: 520, height: 290 },
    bg: 'default',
    klick: '[data-gruppe]',
    pflicht: ['Summe:'],
    titel: 'Gruppenkachel angetippt: die Liste mit Balken',
  },
  {
    name: 'cockpit_monat',
    route: '#/cockpit/monat',
    hoehe: 'auto',
    pflicht: ['Autarkie'],
    titel: 'Cockpit → Monat',
  },
  {
    name: 'cockpit_jahr',
    route: '#/cockpit/jahr',
    hoehe: 'auto',
    pflicht: ['Autarkie'],
    titel: 'Cockpit → Jahr',
  },
  {
    name: 'komponenten_speicher',
    route: '#/komponenten/speicher',
    hoehe: 'auto',
    pflicht: ['Speicher'],
    titel: 'Komponenten → Speicher',
  },
  {
    // P-433-2: der Block «Überblick» (Panorama mit Kacheln + «Auf einen Blick») steht zuoberst und
    // pollt die Live-Antwort — im Demo-Bundle mit `?demo=true`. Die Demo trägt seit S2 Modus «Heizen»
    // und eine Warmwasser-Temperatur, und ihre Knoten nehmen die IDs der aktiven Investitionen der
    // Anlage (n-te Demo-WP = n-te WP der DB, `live_dashboard.py::_demo_auf_anlage`) — die erste
    // Wärmepumpe der Demo-DB hat damit Kachel und Modus-Chip; «Leistung jetzt» steht, wenn sie im
    // Selektor vorn steht (Vorwahl = erstes Gerät; gemessen 1.11.2026: „Daikin Altherma 3 H HT" vorn).
    // Erster Lauf 1.11.2026 (Galerie vor 4.2.0): Pflicht-Texte grün, Bild in galerie.mdx.
    name: 'komponenten_waermepumpe',
    demo: true,
    route: '#/komponenten/waermepumpe',
    hoehe: 'auto',
    // Galerie Hubs vollständig (1.11.2026): die Demo trägt Themen je Gerätetyp (`_DEMO_THEMEN`) ⇒ Kachel am Himmel
    // und Karte «Themen».
    pflicht: ['Überblick', 'Leistung jetzt', 'Themen', 'Anlagenstatus', 'Nächste Wartung'],
    titel: 'Komponenten → Wärmepumpe mit dem Block „Überblick"',
  },
  {
    // P-433-2b S1b: Szene «Ladepunkt» im Block «Überblick» der Wallbox (Demo: go-eCharger mit Auto, Carport) —
    // erster Lauf 1.11.2026 (Galerie vor 4.2.0): Pflicht-Texte grün, Bild in galerie.mdx.
    name: 'komponenten_wallbox',
    demo: true,
    route: '#/komponenten/wallbox',
    hoehe: 'auto',
    pflicht: ['Überblick', 'Ladeleistung jetzt', 'Themen', 'Stromstärke'],
    titel: 'Komponenten → Wallbox mit der Szene „Ladepunkt"',
  },
  {
    // P-433-2b S1b: Szene «Fahrzeug» im Block «Überblick» des E-Autos — erster Lauf 1.11.2026 (Galerie vor 4.2.0):
    // Pflicht-Texte grün, Bild in galerie.mdx.
    name: 'komponenten_eauto',
    demo: true,
    route: '#/komponenten/e-auto',
    hoehe: 'auto',
    // Seit 1.11.2026 (Galerie Hubs vollständig) mit Standort (`zu_hause` der Demo) und zwei Themen.
    pflicht: ['Überblick', 'Ladestand', 'Standort', 'Themen', 'Fahrzeugzustand'],
    titel: 'Komponenten → E-Auto mit der Szene „Fahrzeug"',
  },
  {
    // Galerie Hubs vollständig (1.11.2026): dieselbe Szene am Handy — die obere Reihe ist voll, die Themen wandern
    // zuerst nach «Weitere (n)» (Rang 3, `ueberblickLayout.ts::rang`). Nur der Block «Überblick».
    name: 'komponenten_eauto_handy',
    demo: true,
    route: '#/komponenten/e-auto',
    fenster: { width: 390, height: 844 },
    hoehe: 'auto',
    zielBlock: 'Überblick',
    pflicht: ['Überblick', 'Ladestand', 'Weitere'],
    titel: 'Komponenten → E-Auto am Handy (390 px): volle Reihe, „Weitere"',
  },
  {
    // Galerie Hubs vollständig (1.11.2026): das Schaubild geparkt (Park-Zustand vorbelegt, Muster `ParkContext.tsx`:
    // `eedc-park:<Sicht>` = [{id, titel}]) ⇒ die Karten stehen nebeneinander in voller Breite, der Chip «Schaubild»
    // auf dem Parkplatz holt es zurück.
    name: 'komponenten_wallbox_geparkt',
    demo: true,
    route: '#/komponenten/wallbox',
    hoehe: 'auto',
    speicher: {
      'eedc-park:v4-komponenten-wallbox': JSON.stringify([{ id: 'el:ueberblick-schaubild', titel: 'Schaubild' }]),
    },
    pflicht: ['Überblick', 'Ladeleistung jetzt', 'Themen', 'Stromstärke'],
    titel: 'Komponenten → Wallbox mit geparktem Schaubild: Karten nebeneinander',
  },
  {
    name: 'auswertungen_roi',
    route: '#/auswertungen/roi',
    hoehe: 'auto',
    pflicht: ['Amortisation'],
    titel: 'Auswertungen → ROI',
  },
  {
    name: 'aussichten_langfristig',
    route: '#/cockpit/aussicht',
    // Der Dateiname ist Vertrag (features.mdx) und meint die LANGFRIST-Sicht —
    // die Seite startet seit 4.4.0 auf „Heute" (davor „Kurzfristig"), also
    // einmal auf „Langfristig" umschalten. Den Horizont „Heute" zeigt das
    // eigene Bild `aussichten_heute`.
    klick: 'button:has-text("Langfristig")',
    hoehe: 'auto',
    pflicht: ['Langfristig'],
    titel: 'Cockpit → Aussicht, Langfrist-Prognose',
  },
  // ── Prognose-Seiten (Galerie zu 4.4.0, Entscheid Gernot 12.12.2026 «einplanen mit gestellten Ständen») ─────────
  // ⛔ Diese vier Ansichten brauchen GESTELLTE Stände in der Kopie: Stunden- und Tageswerte der letzten Wochen, die
  // gespeicherten Day-Ahead-Profile, die Mitschrift der Prognose-Stände, ein Horizontprofil und den Aggregations-Lauf
  // des Korrekturprofils, dazu eine Solcast-Spur für den Quellen-Vergleich (eine Demo-DB trägt nichts davon; ohne sie
  // zeigen die Blöcke ihren Leerstand). Das Stell-Skript
  // liegt außerhalb des Repos (Bericht RELEASE-440-TEXTE-GALERIE-2026-12-12.md); die übrigen Ansichten laufen VORHER
  // auf der ungestellten Kopie. `aufklappen: false` — die Sicht zeigt ihre Voreinstellung bzw. die vorbelegten Blöcke.
  {
    name: 'aussichten_heute',
    route: '#/cockpit/aussicht',
    aufklappen: false,
    hoehe: 'auto',
    pflicht: ['Heute', 'Tagesverlauf', 'Nächste Tage', 'Heute steuern', 'Überschuss erwartet heute', 'Kosten je kWh'],
    titel: 'Cockpit → Aussicht, Horizont „Heute" mit „Heute steuern"',
  },
  {
    // Nur der Block «Prognosegüte» (Diagramm, Voreinstellung). An der Demo-Anlage ist Solcast als dritte Quelle gestellt.
    name: 'auswertungen_prognose',
    route: '#/auswertungen/prognose',
    aufklappen: false,
    speicher: {
      'eedc-bloecke:v4-auswertungen-prognose': JSON.stringify({
        zu: ['pvgis', 'pvstrings', 'mehrjahr', 'sonnenangebot', 'sonnenbahn', 'quellen-vergleich', 'fehlerkalender',
          'guete-lagen', 'staende', 'profil'],
      }),
    },
    hoehe: 'auto',
    zielBlock: 'Prognosegüte',
    pflicht: ['Prognosegüte', 'Diagramm', 'Tagesfehler'],
    titel: 'Auswertungen → Prognose: Prognosegüte',
  },
  {
    // Quellen-Vergleich (erscheint nur mit einer Quelle neben eedc und Open-Meteo, hier die gestellte Solcast-Spur) und
    // Stände eines Tages offen, je als Diagramm; in «Stände eines Tages» den gestellten Vortag wählen.
    name: 'prognose_quellen_staende',
    route: '#/auswertungen/prognose',
    aufklappen: false,
    speicher: {
      'eedc-bloecke:v4-auswertungen-prognose': JSON.stringify({
        zu: ['pvgis', 'pvstrings', 'mehrjahr', 'sonnenangebot', 'genauigkeit', 'sonnenbahn', 'fehlerkalender',
          'guete-lagen', 'profil'],
      }),
    },
    klick: ['button[aria-haspopup="dialog"][aria-label="Tag"]', `[role="dialog"] button:text-is("${process.env.STAENDE_TAG || '11'}")`],
    hoehe: 'auto',
    pflicht: ['Quellen-Vergleich', 'Stände eines Tages', 'Solcast', 'Diagramm'],
    titel: 'Auswertungen → Prognose: Quellen-Vergleich und Stände eines Tages',
  },
  {
    name: 'prognose_sonnenbahn',
    route: '#/auswertungen/prognose',
    aufklappen: false,
    speicher: {
      'eedc-bloecke:v4-auswertungen-prognose': JSON.stringify({
        zu: ['pvgis', 'pvstrings', 'mehrjahr', 'sonnenangebot', 'genauigkeit', 'quellen-vergleich', 'fehlerkalender',
          'guete-lagen', 'staende', 'profil'],
      }),
    },
    hoehe: 'auto',
    zielBlock: 'Sonnenbahn und Korrekturprofil',
    pflicht: ['Sonnenbahn und Korrekturprofil', 'Neu aggregieren'],
    titel: 'Auswertungen → Prognose: Sonnenbahn und Korrekturprofil',
  },
  {
    name: 'community_uebersicht',
    route: '#/community/uebersicht',
    hoehe: 'auto',
    pflicht: ['Community'],
    titel: 'Community → Übersicht',
  },
  {
    name: 'block_fokus',
    route: '#/cockpit/monat',
    fokus: 'Verlauf',
    pflicht: ['Fokus / Vollbild'],
    titel: 'Ein Block im Fokus-/Vollbild-Modus',
  },
  {
    name: 'einstellungen_datenquellen',
    route: '#/einstellungen/datenquellen',
    // Das Banner „Zuordnung geaendert — die bisherigen Werte bleiben" ist ein
    // voruebergehender Zustand nach einer Umstellung; der Anwender quittiert
    // ihn mit „Verstanden". Fuer die Galerie zaehlt der Dauerzustand.
    // ⚠ Die Quittung geht an den Server — deshalb NUR auf einer Demo-DB-KOPIE
    //   fahren (steht so im Kopf). Beim zweiten Lauf ist der Knopf weg; genau
    //   dafuer ist `wegklicken` und nicht `klick` gewaehlt.
    //
    // Dasselbe fuer „auf keine setzen": die Demo-DB traegt drei redundante
    // Aggregat-Zuordnungen (PV gesamt W · PV gesamt kWh · Netz kombiniert W),
    // die die Flaeche als „Wirkungslos: … Auf ,keine' setzen" meldet. Das ist
    // eine UNAUFGERAEUMTE ZUORDNUNG, kein Defekt — und die App bietet den
    // Handgriff selbst an.
    // ⛔ Vorher am Code geprueft (28.09.), dass dabei nichts Tragendes faellt:
    //   Der Knopf rendert AUSSCHLIESSLICH bei `p.art === 'redundant'`
    //   (`DatenquellenZuordnung.tsx:415`) und setzt nur die Quelle SEINER Zeile
    //   auf „keine". `redundant` vergibt das Backend nur, wenn das Aggregat
    //   wirklich ignoriert wird (`services/datenquellen_validierung.py::
    //   finde_redundante_aggregate`): PV-Live sobald eine Komponente
    //   `leistung_w` liefert, PV-Monat erst wenn JEDE aktive PV-Quelle ihren
    //   eigenen kWh-Wert hat (sonst fuellt das Aggregat Luecken), Netz-Kombi
    //   nur wenn Einspeisung UND Netzbezug einzeln zugeordnet sind. Die beiden
    //   benachbarten Kategorien `gesamtleistung_verdraengt` und
    //   `bkw_fuellt_luecken` sind im Code AUSDRUECKLICH nicht `redundant`,
    //   eben damit dieser Knopf dort NICHT erscheint (`api/datenquellen.ts`).
    wegklicken: [
      'button:has-text("Verstanden")',
      'button:has-text("auf keine setzen")',
    ],
    hoehe: 'auto',
    pflicht: ['Datenquellen'],
    titel: 'Einstellungen → Datenquellen',
  },
  // Galerie Hubs vollständig (1.11.2026): Datenquellen je Hub-Gerät — nur der Block des Typs offen (Klappzustand
  // vorbelegt, `BlockShell` `eedc-bloecke:<Sicht>` = {zu: [...]}), das Gerät aufgeklappt, darin der Block «Themen»
  // mit den Galerie-Themen (`themen: true`, §1 d). Im Nachzug §1a fahren, damit «Inbound» wählbar steht
  // («Preset anwenden …» erscheint nur mit eingetragenem Broker).
  // ⚠ «THEMEN» in Großbuchstaben: der Blockkopf ist CSS-`uppercase` (`DatenquellenThemen.tsx`), und `innerText`
  //   liefert den umgewandelten Text. Bis 4.2.0 stand «Themen» zusätzlich im Hinweis («Karte «Themen»») und
  //   verdeckte das; seit dem Hinweis-Text aus 4.2.1 meldete die Prüfung rot, obwohl der Block im Bild steht
  //   (gemessen 11.11.2026, Galerie-Lauf zu 4.3.0).
  ...[
    { name: 'datenquellen_waermepumpe', typ: 'waermepumpe', geraet: 'Daikin Altherma',
      pflicht: ['Gerät gesamt', 'Heizen', 'THEMEN', 'Anlagenstatus', 'Service'] },
    { name: 'datenquellen_wallbox', typ: 'wallbox', geraet: null,
      pflicht: ['Zustands-Chip', 'Preset anwenden', 'THEMEN', 'Ladepunkt', 'Ladeplan (evcc)'] },
    { name: 'datenquellen_eauto', typ: 'e-auto', geraet: 'Tesla Model 3',
      pflicht: ['Zustands-Chip', 'THEMEN', 'Fahrzeugzustand', 'Klima'] },
  ].map(({ name, typ, geraet, pflicht }) => ({
    name,
    route: '#/einstellungen/datenquellen',
    themen: true,
    aufklappen: false,
    speicher: {
      'eedc-bloecke:v4-einst-datenquellen': JSON.stringify({
        zu: ['dq-basis', 'dq-topics', ...DQ_TYPEN.filter(t => t !== typ).map(t => `dq-${t}`)],
      }),
    },
    // Ein Gerät allein steht offen (`defaultOpen` bei einem Gerät); bei zweien das gezeigte aufklappen.
    ...(geraet ? { klick: `button[aria-expanded="false"]:has-text("${geraet}")` } : {}),
    wegklicken: ['button:has-text("Verstanden")'],
    hoehe: 'auto',
    pflicht,
    titel: `Einstellungen → Datenquellen, ${typ} mit dem Block „Themen"`,
  })),
  // ── Daten · Datenqualität · Support (Galerie zu 4.3.0, Wunsch Gernot 11.11.2026) ─────────────────────────────
  // Die Kategorie «Daten» startet mit allen Blöcken zu; `block=<Katalog-Id>` klappt genau einen auf (Deep-Link-Öffner
  // der BlockShell, derselbe Weg wie die Sprungziele des Daten-Checkers). `aufklappen: false`, damit die Kategorien
  // im Daten-Checker ihrer eigenen Klapp-Regel folgen (offen ⇔ Fehler/Warnung/Reparatur-Knopf) — so sieht es der
  // Anwender. Die Demo-Anlage der Kopie hat Lücken (sieben Monate fehlen, Ø Temperatur fehlt): genau das zeigt der
  // Daten-Checker; der Text der Galerie sagt das. Klickziele über `data-testid="befund-zeile"` (BefundHandgriff.tsx).
  {
    name: 'daten_monatsdaten',
    route: '#/einstellungen/daten?block=monatsdaten',
    aufklappen: false,
    hoehe: 'auto',
    zielBlock: 'Monatsdaten',
    pflicht: ['Monatsdaten', 'Nächster offener'],
    titel: 'Einstellungen → Daten → Monatsdaten',
  },
  {
    name: 'daten_monatsabschluss',
    route: '#/einstellungen/daten?erfassen=2026-06',
    aufklappen: false,
    hoehe: 'auto',
    pflicht: ['Monatsdaten bearbeiten', 'Juni', 'E-Auto'],
    titel: 'Einstellungen → Daten → Monatsdaten: ein Monat mit den Zeilen je Gerät',
  },
  {
    // Ein Bild für Leiste, Kategorien und Lösungsweg: das Panel steht NEBEN der Kategorien-Liste (unterhalb der Leiste,
    // `DatenCheckerTeile.tsx` Raster `lg:grid-cols-[…_26rem]`) — bei 1000 px Höhe läge es nach dem Hochrollen außerhalb.
    name: 'datenqualitaet_checker',
    route: '#/einstellungen/daten?block=datenchecker',
    aufklappen: false,
    fenster: { width: 1400, height: 2000 },
    klick: '[data-testid="befund-zeile"]:has-text("Ø Temperatur fehlt") button:has-text("Lösungsweg")',
    pflicht: ['Das kannst du jetzt tun', 'Diagnose-Paket', 'Was eedc sieht', 'Was ohne Handlung gilt', 'Prüfungen bestanden'],
    titel: 'Einstellungen → Daten → Daten-Checker mit offenem Lösungsweg',
  },
  {
    name: 'datenqualitaet_vorschau',
    route: '#/einstellungen/daten?block=datenchecker',
    aufklappen: false,
    fenster: { width: 1400, height: 1100 },
    // ⚠ Nur die Vorschau öffnen, nie «Anwenden» — der Plan schreibt nichts (Werkbank plan → execute).
    klick: '[data-testid="befund-zeile"]:has-text("Ø Temperatur fehlt") button:has-text("Temperatur aus Messung übernehmen")',
    pflicht: ['Anwenden', 'Abbrechen', 'Monate erhalten eine Ø Temperatur'],
    titel: 'Daten-Checker: eine Reparatur zeigt vorher, was sie ändert',
  },
  {
    name: 'datenqualitaet_werkbank',
    route: '#/einstellungen/daten?block=energieprofil',
    aufklappen: false,
    hoehe: 'auto',
    zielBlock: 'Energieprofil-Pflege',
    pflicht: ['Datenbestand', 'Reparatur-Werkbank', 'Plan erstellen'],
    titel: 'Einstellungen → Daten → Energieprofil-Pflege mit der Reparatur-Werkbank',
  },
  {
    name: 'support_diagnose_paket',
    route: '#/einstellungen/daten?block=datenchecker',
    aufklappen: false,
    klick: 'button:has-text("Diagnose-Paket")',
    pflicht: ['Herunterladen', 'Stundenwerte', 'Nicht drin: Zugangsdaten'],
    titel: 'Daten-Checker → Diagnose-Paket',
  },
  {
    name: 'support_handbuch',
    route: '#/hilfe?doc=daten-checker',
    aufklappen: false,
    pflicht: ['Handbuch', 'Daten-Checker', 'Inhaltsverzeichnis'],
    titel: 'Hilfe → Handbuch Daten-Checker',
  },
  {
    name: 'deeplink_karte',
    // FD-1 (docs/KONZEPT-FOKUS-DEEPLINK.md): so sieht der Block als
    // Webseiten-Karte in einem HA-Dashboard aus — schmales Fenster, kein
    // Zurueck, kein ⤢. Das Theme folgt hier zwingend dem System (§3).
    demo: true,
    route: '#/cockpit/live?fokus=live:energiefluss',
    fenster: { width: 520, height: 420 },
    bg: 'default',
    pflicht: ['Energiefluss'],
    titel: 'Fokus-Deep-Link als Webseiten-Karte (520 × 420)',
  },

  // ─────────────────────────────────────────────────────────────────────────
  // Motiv „Dieselbe Anlage, drei Breiten" — die Kaskade, die ein einzelnes
  // Bild nicht zeigen kann.
  //
  // ⭐ Die drei Breiten sind ein MESSERGEBNIS, kein Richtwert. Gemessen am
  // 29.09.2026 ueber den Deep-Link, `[data-gruppe]` im DOM gezaehlt; die
  // Umschaltpunkte sind auf 1 px eingekreist:
  //
  //   Fenster ≥ 524 px (Karte ≥ 490)  → 0 Gruppen, 15 Knoten   ← alle einzeln
  //   Fenster 397 … 523 (Karte 363…489) → 4 Gruppen, 11 Knoten ← teilweise
  //   Fenster ≤ 396 px (Karte ≤ 362)  → 5 Gruppen, 10 Knoten   ← voll
  //
  // Gewaehlt sind drei Breiten mit Abstand zu beiden Kanten, damit ein
  // Rendering-Pixel das Motiv nicht kippt: 900 (376 px ueber der Kante),
  // 460 (63 bzw. 64 px Abstand nach beiden Seiten), 360 (36 px unter der
  // Kante, zugleich die klassische Handy-Breite).
  //
  // Die HOEHEN sind ebenfalls gerechnet, nicht geraten: die Zeichenflaeche
  // traegt je Breite ein anderes Seitenverhaeltnis (viewBox 618×380 · 450×380 ·
  // 360×380). Fenster = Kopfzeile + Breite/Seitenverhaeltnis + Rand, sonst
  // liegt der Fluss in weissen Baendern statt den Rahmen zu fuellen.
  //
  // ⛔ Der Deep-Link ist Absicht: er liefert den Block OHNE Kopfzeile und
  // Seitenleiste. Eine volle Seite bei 360 px waere eine lange Handy-Seite,
  // auf der man den Fluss erst suchen muesste — die drei Bilder waeren nicht
  // mehr vergleichbar.
  {
    name: 'breiten_gross',
    demo: true,
    route: '#/cockpit/live?fokus=live:energiefluss',
    fenster: { width: 900, height: 630 },
    bg: 'default',
    pflicht: ['Energiefluss', 'Poolpumpe', 'Sauna'],
    titel: 'Drei Breiten ① 900 px — jedes Gerät einzeln',
  },
  {
    name: 'breiten_mittel',
    demo: true,
    route: '#/cockpit/live?fokus=live:energiefluss',
    fenster: { width: 460, height: 462 },
    bg: 'default',
    // Die Gruppenkacheln tragen die Anzahl im Namen — „Ost (2)" steht also im
    // Text, sobald zusammengefasst wurde. Genau das soll das Bild zeigen.
    pflicht: ['Ost (2)', 'Laden (2)', 'Poolpumpe'],
    titel: 'Drei Breiten ② 460 px — Gleichartiges zusammengefasst',
  },
  {
    name: 'breiten_schmal',
    demo: true,
    route: '#/cockpit/live?fokus=live:energiefluss',
    fenster: { width: 360, height: 449 },
    bg: 'default',
    // Auf der letzten Stufe wandern auch Poolpumpe und Sauna in eine Kachel —
    // „Poolpumpe" darf hier also gerade NICHT mehr einzeln stehen.
    pflicht: ['Ost (2)', 'Laden (2)', 'Sonstige (2)'],
    titel: 'Drei Breiten ③ 360 px — auch die Verbraucher gebündelt',
  },
]

// ───────────────────────────────────────────────────────────────────────────

/** Wartet, bis sich Textmenge und Chart-Zahl ueber mehrere Takte nicht mehr
 *  aendern und kein Skeleton mehr im DOM steht — ein KRITERIUM statt einer
 *  Frist (dieselbe Lehre wie `check:chart-audit`, N-330: eine Wartezeit ist
 *  eine Wette auf die langsamste Maschine). */
async function ruhe(page, minStabil = 3, maxMs = 30000) {
  let stabil = 0
  let zuletzt = -1
  for (let v = 0; v < maxMs; v += 250) {
    await page.waitForTimeout(250)
    const { n, laedt } = await page.evaluate(() => ({
      n: document.body.innerText.length + document.querySelectorAll('.recharts-wrapper').length * 1000,
      laedt: !!document.querySelector('.animate-pulse, [role="status"]'),
    }))
    if (laedt) { stabil = 0; zuletzt = -1; continue }
    if (n === zuletzt) { if (++stabil >= minStabil) return } else { stabil = 0; zuletzt = n }
  }
}

/** Alle eingeklappten Bloecke oeffnen — ein zugeklappter Block ist kein Bild. */
async function alleAufklappen(page) {
  for (let i = 0; i < 6; i++) {
    const zu = await page.$$('button[aria-label="aufklappen"]')
    if (!zu.length) break
    for (const b of zu) { try { await b.click({ timeout: 500 }) } catch { /* verdeckt */ } }
    await ruhe(page, 1)
  }
  await ruhe(page)
}

/**
 * Den Demo-Umschalter in der Statuszeile ausblenden.
 *
 * ⚠ Das ist der einzige Eingriff des Skripts in die DARSTELLUNG (alles andere
 * sind Klicks, die auch ein Anwender macht), und er macht
 * das Bild ehrlicher, nicht schoener: der Knopf ist eine **Dev-Affordanz**, die
 * nur unter `?debug` oder in einem `VITE_DEMO_DEFAULT`-Build erscheint
 * (`frontend/src/v4/status/StatusFusszeile.tsx`, `isDebug`). Ein Anwender sieht
 * ihn im ausgelieferten Add-on NIE. Er waere im Bild also ein Artefakt der
 * Galerie-Box und keine Eigenschaft des Produkts.
 * ⛔ Nur `display:none` — der Demo-MODUS bleibt an, sonst zeigt Live „0 W".
 */
async function devAffordanzVerbergen(page) {
  await page.addStyleTag({
    content: 'button[title="Demo-Daten (Dev-Affordance) global ein/aus"]{display:none !important}',
  }).catch(() => { /* Seite schon fort */ })
}

/**
 * Jeden Scroll-Container an den Anfang setzen.
 *
 * Pflicht VOR dem Bild: `alleAufklappen` und `scrollIntoViewIfNeeded` rollen
 * den inneren Container weiter, und wenn der Inhalt hoeher bleibt als
 * MAX_HOEHE, bleibt er dort stehen — das Bild beginnt dann mitten in einem
 * Chart statt an der Kopfzeile (gemessen an Komponenten → Speicher, 28.09.).
 */
async function nachObenRollen(page) {
  await page.evaluate(() => {
    window.scrollTo(0, 0)
    for (const e of document.querySelectorAll('*')) if (e.scrollTop) e.scrollTop = 0
  })
}

async function anlageWaehlen(page, name) {
  const btn = await page.$('button[aria-haspopup="listbox"]')
  if (!btn) return false
  const ist = (await btn.textContent() || '').trim()
  if (ist.includes(name)) return true
  await btn.click()
  await page.waitForTimeout(400)
  const opt = await page.$(`[role="option"]:has-text("${name}")`)
  if (!opt) return false
  await opt.click()
  await ruhe(page)
  return true
}

/** Hintergrund-Variante des Energieflusses setzen (Auswahlfeld im Kopf des
 *  Blocks, `EnergieFluss.tsx` — Werte aus `BG_VARIANTS`). */
async function hintergrundWaehlen(page, variante) {
  const sel = await page.$('select[title="Hintergrund wählen"]')
  if (!sel) return false
  await sel.selectOption(variante)
  await ruhe(page, 2)
  return true
}

/** Fenster auf den Inhalt wachsen lassen. Die App scrollt NICHT im Dokument,
 *  sondern in einem inneren Container (`lg:overflow-auto`) — `fullPage: true`
 *  liefert deshalb immer nur das Fenster (gemessen: scrollHeight des
 *  Dokuments == Fensterhoehe auf jeder Sicht). Also wird das Fenster
 *  vergroessert, bis der Container nicht mehr ueberlaeuft. */
async function hoeheAnpassen(page, breite, maxHoehe) {
  for (let runde = 0; runde < 4; runde++) {
    const fehlt = await page.evaluate(() => {
      let max = 0
      for (const e of document.querySelectorAll('*')) {
        if (e.clientHeight > 200 && e.scrollHeight > e.clientHeight + 4) {
          max = Math.max(max, e.scrollHeight - e.clientHeight)
        }
      }
      return max
    })
    if (fehlt <= 4) return page.viewportSize().height
    const neu = Math.min(maxHoehe, page.viewportSize().height + fehlt + 8)
    if (neu === page.viewportSize().height) return neu
    await page.setViewportSize({ width: breite, height: neu })
    await ruhe(page, 2)
  }
  return page.viewportSize().height
}

/** JSON-Abruf gegen die Galerie-Box; ein Fehler bricht den Lauf ab (Vorbereitung, kein Bild). */
async function api(pfad, methode = 'GET', body) {
  const r = await fetch(`${BASE}${pfad}`, {
    method: methode,
    headers: body ? { 'content-type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) throw new Error(`${methode} ${pfad}: HTTP ${r.status}`)
  return r.json()
}

/** `sensor.demo_<slug>` aus einem Label — Umlaute ausgeschrieben, wie HA eine Entitaets-ID bildet. */
function entitaetSlug(label) {
  return label.toLowerCase()
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss')
    .replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '')
}

/**
 * §1 d: die Galerie-Themen (`GALERIE_THEMEN`) und die Zustandsfelder (`GALERIE_ZUSTAND`) am ersten Geraet je Hub-Typ
 * der Anlage anlegen — ueber die Routen, die auch die Flaeche nutzt (`datenquellen_themen.py`, Quelle ueber
 * `…/felder/{feld_id}/quelle`). Idempotent: ein Thema, dessen Name am Geraet schon steht, bleibt unberuehrt.
 * ⛔ Schreibt in die Datenbank — nur auf der KOPIE.
 *
 * Kennungen `t<n>`/`e<n>` zaehlen je Geraet ab 1; die Routen an einem Thema nennen darum das Geraet
 * (`?investition_id=`, Nachlauf 4.2.0 H2) — zwei Geraete mit `t1` stoeren sich nicht.
 */
async function themenVorbereiten() {
  const anlage = (await api('/api/anlagen/')).find(a => a.anlagenname === ANLAGE)
  if (!anlage) throw new Error(`Anlage „${ANLAGE}" nicht gefunden`)
  const dq = `/api/datenquellen/${anlage.id}`
  const { gruppen } = await api(`${dq}/felder`)
  const geraete = Object.keys(GALERIE_THEMEN).map((typ) => {
    const g = gruppen.find(x => x.typ === typ)
    if (!g) throw new Error(`Kein Geraet vom Typ ${typ}`)
    return { typ, g, invId: Number(g.id.replace('inv:', '')) }
  })

  for (const { typ, g, invId } of geraete) {
    // 1. Zustandsfelder auf eine HA-Entitaet (nur, was noch keine Quelle hat).
    for (const key of GALERIE_ZUSTAND[typ] || []) {
      const f = g.felder.find(x => x.id === `inv_live_${invId}_${key}`)
      if (f && f.quelle === 'keine') {
        await api(`${dq}/felder/${f.id}/quelle`, 'POST', { quelle: 'ha_app', entity_id: `sensor.demo_${entitaetSlug(key)}` })
      }
    }
    // 2. Themen und Eintraege.
    const vorhanden = new Set((g.themen || []).map(t => t.name))
    for (const [name, eintraege] of GALERIE_THEMEN[typ]) {
      if (vorhanden.has(name)) continue
      const thema = (await api(`${dq}/themen`, 'POST', { investition_id: invId, name })).themen.at(-1)
      for (const [label, q] of eintraege) {
        const antwort = await api(`${dq}/themen/${thema.id}/eintraege?investition_id=${invId}`, 'POST', { label })
        if (antwort.investition_id !== invId) throw new Error(`Eintrag „${label}" landete an Geraet ${antwort.investition_id}`)
        const e = antwort.themen.find(t => t.id === thema.id).eintraege.at(-1)
        if (q === 'ha') {
          await api(`${dq}/felder/${e.feld_id}/quelle`, 'POST', { quelle: 'ha_app', entity_id: `sensor.demo_${entitaetSlug(label)}` })
        } else if (q === 'inbound') {
          await api(`${dq}/felder/${e.feld_id}/quelle`, 'POST', { quelle: 'mqtt_inbound_standard' })
        }
      }
    }
    console.log(`  Themen ${typ} (${g.titel}): ${GALERIE_THEMEN[typ].map(t => t[0]).join(', ')}`)
  }
}

async function lauf() {
  mkdirSync(OUT, { recursive: true })
  const browser = await chromium.launch({ executablePath: CHROME, headless: true })
  const liste = NUR.length ? ANSICHTEN.filter(a => NUR.includes(a.name)) : ANSICHTEN
  if (NUR.length && liste.length !== NUR.length) {
    const fehlt = NUR.filter(n => !ANSICHTEN.some(a => a.name === n))
    throw new Error(`Unbekannte Ansicht(en) in NUR: ${fehlt.join(', ')}`)
  }
  let rot = 0
  const zeilen = []
  if (liste.some(a => a.themen)) await themenVorbereiten()

  for (const modus of ['hell', 'dunkel']) {
    const suffix = modus === 'dunkel' ? '-dark' : ''
    for (const a of liste) {
      const fenster = a.fenster || FENSTER
      // Frischer Kontext je Bild: kein localStorage-Erbe (Theme, gewaehlte
      // Anlage, Hintergrund-Variante, Park-Zustand) aus dem Bild davor.
      const ctx = await browser.newContext({
        viewport: { ...fenster },
        colorScheme: modus === 'dunkel' ? 'dark' : 'light',
        deviceScaleFactor: 1,
        // Haelt Chart-Einlauf-Animationen still, damit kein Bild einen halb
        // gezeichneten Chart erwischt.
        reducedMotion: 'reduce',
      })

      // ⛔ …und macht damit einen Nebeneffekt noetig, der KEINE Schoenung ist,
      // sondern die Rueckname eines Artefakts dieses Werkzeugs:
      // `detectLiteDefault()` in `EnergieFluss.tsx` schaltet den Energiefluss
      // auf „Lite" (weniger Animationen, keine Fluss-Partikel, kein Leuchten),
      // sobald `prefers-reduced-motion: reduce` gilt — also genau wegen der
      // Zeile darueber. Ohne diese Vorbelegung zeigt JEDES Fluss-Bild der
      // Galerie einen Zustand, den ein Besucher ohne
      // Bewegungsreduzierungs-Einstellung nie sieht (gemessen 29.09.2026:
      // Probeaufnahme ohne `reduce` = „Effekte" mit Partikeln, mit `reduce`
      // = „Lite" ohne). Dieselbe Klasse wie der ausgeblendete Demo-Umschalter.
      // Der Anwender kann hier ohnehin selbst umschalten; `'0'` ist der Wert,
      // den ein Desktop-Browser ohne diese Einstellung von sich aus waehlt.
      await ctx.addInitScript(() => {
        try { localStorage.setItem('eedc-energiefluss-lite', '0') } catch { /* privater Modus */ }
      })
      // `speicher`: Klapp-/Park-Zustand vorbelegen — wie ein Anwender, der ihn vorher so eingestellt hat.
      if (a.speicher) {
        await ctx.addInitScript((eintraege) => {
          try { for (const [k, v] of Object.entries(eintraege)) localStorage.setItem(k, v) } catch { /* privat */ }
        }, a.speicher)
      }

      const page = await ctx.newPage()
      const fehler = []
      let demoGesehen = false
      page.on('console', m => { if (m.type() === 'error') fehler.push(`console: ${m.text().slice(0, 140)}`) })
      page.on('response', r => {
        if (r.url().includes('/api/live/') && r.url().includes('demo=true') && r.status() === 200) demoGesehen = true
        if (r.status() >= 400 && r.url().includes('/api/')) fehler.push(`http ${r.status()} ${r.url().replace(BASE, '')}`)
      })

      try {
        await page.goto(`${BASE}/${a.route}`, { waitUntil: 'networkidle', timeout: 45000 })
        await ruhe(page)

        if (!a.route.includes('fokus=')) {
          if (!await anlageWaehlen(page, ANLAGE)) fehler.push(`Anlage „${ANLAGE}" nicht waehlbar`)
          await page.goto('about:blank')
          await page.goto(`${BASE}/${a.route}`, { waitUntil: 'networkidle', timeout: 45000 })
          await ruhe(page)
          if (a.aufklappen !== false) await alleAufklappen(page)
        }

        // §3: der Modus muss am DOM ankommen, sonst ist das Bild wertlos.
        const istDunkel = await page.evaluate(() => document.documentElement.classList.contains('dark'))
        if (istDunkel !== (modus === 'dunkel')) {
          fehler.push(`Theme falsch: html.dark=${istDunkel}, erwartet ${modus === 'dunkel'}`)
        }

        if (a.bg && !await hintergrundWaehlen(page, a.bg)) fehler.push(`Hintergrund „${a.bg}" nicht setzbar`)

        // Aufraeumen in Runden. Zwei gemessene Gruende fuer die Runden
        // (28.09., beide beim ersten Versuch aufgelaufen):
        //  1. Die Zeilenliste baut sich nach jedem „auf keine setzen" neu auf;
        //     ein zweiter Klick auf den alten Knoten laeuft ins Leere, es blieb
        //     einer von drei Hinweisen stehen.
        //  2. Das Aufraeumen ERZEUGT das Banner „Zuordnung geaendert" neu —
        //     ein vorher geklicktes „Verstanden" waere also wieder da.
        // Deshalb: klicken, neu laden, erneut klicken, bis nichts mehr greift.
        // Das Neuladen nimmt zugleich den Zwischenzustand weg (eine eben
        // geleerte Zeile zeigt bis zum Neuaufbau rot „keine Quelle", obwohl
        // die Antwort danach `probleme: []` und `bedarf: inaktiv` meldet).
        if ((a.wegklicken || []).length) {
          for (let runde = 0; runde < 4; runde++) {
            let geklickt = 0
            for (const sel of a.wegklicken) {
              for (let i = 0; i < 10; i++) {
                const weg = await page.$(sel)
                if (!weg) break
                try { await weg.click({ timeout: 2000 }) } catch { break }
                geklickt++
                await ruhe(page, 2)
              }
            }
            if (!geklickt) break
            await page.goto('about:blank')
            await page.goto(`${BASE}/${a.route}`, { waitUntil: 'networkidle', timeout: 45000 })
            await ruhe(page)
            if (a.aufklappen !== false) await alleAufklappen(page)
          }
        }

        for (const sel of [a.klick || []].flat()) {
          const el = await page.$(sel)
          if (!el) fehler.push(`Klickziel fehlt: ${sel}`)
          else {
            try { await el.scrollIntoViewIfNeeded() } catch { /* SVG */ }
            await el.click()
            await ruhe(page, 2)
          }
        }

        // Ein Klick kann eine ANDERE Bloecke-Liste bringen (Aussicht:
        // Kurzfristig ⇄ Langfristig) — die neuen kommen zugeklappt.
        if (a.klick && a.aufklappen !== false && !a.fokus && !a.route.includes('fokus=')) await alleAufklappen(page)

        if (a.fokus) {
          // Die ⤢-Knoepfe der BlockShell heissen ALLE „Fokus / Vollbild" — der
          // Block wird deshalb ueber seinen Titel gesucht, nicht ueber Position.
          const block = page.locator('section').filter({ hasText: a.fokus }).first()
          const knopf = block.locator('button[aria-label="Fokus / Vollbild"]').first()
          if (await knopf.count() === 0) fehler.push(`Block „${a.fokus}" ohne ⤢`)
          else { await knopf.click(); await ruhe(page, 2) }
        }

        // ⛔ Die Hoehe erst JETZT — nach allen Klicks. Vorher gemessen, waere
        // sie die Hoehe der Sicht VOR dem Klick (Aussicht/Kurzfristig ist
        // dreimal so hoch wie Langfristig ⇒ 1200 px Leerraum im Bild).
        if (a.hoehe === 'auto') await hoeheAnpassen(page, fenster.width, MAX_HOEHE)

        await devAffordanzVerbergen(page)
        await nachObenRollen(page)
        await ruhe(page, 2)

        // Dazu die Werte der Eingabefelder: Themen-Namen und -Labels stehen in <input>, nicht im innerText.
        const text = await page.evaluate(() => `${document.body.innerText}\n${
          [...document.querySelectorAll('input')].map(i => i.value).join('\n')}`)
        for (const p of (a.pflicht || [])) if (!text.includes(p)) fehler.push(`Text fehlt: „${p}"`)
        if (/NaN|undefined kWh|Infinity/.test(text)) fehler.push('NaN/undefined im Text')
        if (a.demo && !demoGesehen) {
          fehler.push('KEIN Demo-Modus — Bundle ohne VITE_DEMO_DEFAULT gebaut? Das Bild zeigt nur „0 W".')
        }

        // Playwright kann nur PNG/JPEG — das Bild kommt deshalb als Puffer
        // zurueck und geht durch `sharp` nach WebP (§6).
        const pfad = `${OUT}/${a.name}${suffix}.webp`
        let roh
        if (a.zielBlock) {
          // Der Block ueber seinen Titel (die BlockShell-Sektion, deren Kopf ihn traegt), wie bei `fokus`.
          const block = page.locator('section').filter({ hasText: a.zielBlock }).first()
          if (await block.count() === 0) { fehler.push(`Zielblock fehlt: ${a.zielBlock}`); roh = await page.screenshot() }
          else roh = await block.screenshot()
        } else if (a.ziel) {
          const el = await page.$(a.ziel)
          if (!el) { fehler.push(`Zielelement fehlt: ${a.ziel}`); roh = await page.screenshot() }
          else roh = await el.screenshot()
        } else {
          roh = await page.screenshot()
        }
        await sharp(roh).webp({ quality: WEBP_QUALITAET }).toFile(pfad)
        const kb = Math.round(statSync(pfad).size / 1024)
        const gr = page.viewportSize()
        const ok = fehler.length === 0
        if (!ok) rot++
        zeilen.push(`${ok ? 'OK ' : 'ROT'} ${a.name}${suffix}  ${gr.width}x${gr.height}  ${kb} kB`)
        console.log(`${ok ? '  OK ' : '  ROT'} ${a.name}${suffix}  (${gr.width}x${gr.height}, ${kb} kB)`)
        for (const f of fehler.slice(0, 5)) console.log(`       ! ${f}`)
      } catch (e) {
        rot++
        zeilen.push(`ROT ${a.name}${suffix}  ${e.message}`)
        console.log(`  ROT ${a.name}${suffix}  ${e.message}`)
      } finally {
        await ctx.close()
      }
    }
  }

  await browser.close()
  console.log(`\n=== ${zeilen.length} Bilder nach ${OUT} · rot: ${rot}`)
  process.exit(rot ? 1 : 0)
}

await lauf()
