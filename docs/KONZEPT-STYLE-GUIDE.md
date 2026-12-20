# eedc Style-Guide v4.0.0 (Konzept-Skelett)

> **Status:** Wachsendes Konzept-Dokument **+ gezielter Schnitt** zur Version 4.0.0. Visuelle Sprache wächst pro Welle, **die Informationsarchitektur** wird mit v4.0.0 in einem zusammenhängenden Refactor neu gesetzt (siehe [`KONZEPT-IA-V4.md`](KONZEPT-IA-V4.md)). Die Skelett-Sektionen hier füllen sich pro Umsetzungs-Welle.
>
> **Eingangsperspektive:** Maintainer-konzipiert mit eigenen Designstandards. Anwender-Feedback aus Forum und Issues fließt als **Datenpunkt** ein, ist aber nicht der einzige Treiber. Jede Regel hat eine bewusste Designentscheidung dahinter, kein Aggregat einzelner Bug-/UX-Reports.
>
> **Ziel:** Konsistente, dokumentierte UI-Sprache für eedc. Marken-Wert für v4.0.0: „strukturell sauber + konsistent".
>
> **Mobile-Verhalten gehört hierher** — es gibt kein zweites Dokument dafür. Die tragende Regel (Gernot, 2026-05-31): **Auf Mobile wird nichts unerreichbar, nur de-priorisiert.** Kein Wrapper, der Inhalt wegblendet; wo eine Tabelle zu breit ist, gibt es einen zweiten Render-Pfad (Kartenliste) statt eines Hinweiskastens. **Pflicht-Querschnittsregeln** (Touch-Targets, Companion-App-Quirks) gelten generell — siehe Methodik unten.
>
> **Informationsarchitektur v4.0.0** → [`KONZEPT-IA-V4.md`](KONZEPT-IA-V4.md) (Top-Nav, Achsen, Cross-Linking, Migration). Der Style-Guide regelt das **Wie es aussieht**, die IA das **Wo es liegt**.

---

## Grundregeln (gelten vor allem anderen)

### Regel Nr. 0 — Gleiches Element = gleiche Darstellung, überall

Jede Komponenten-Klasse (KPI-Karte, Tabelle, Chart, Tooltip, Button, Badge, Banner, Bericht …) hat **genau eine kanonische Form** — entweder eine SoT-Komponente (`components/ui/…`) oder eine Konventions-Tabelle in diesem Dokument. Eine Abweichung braucht einen **dokumentierten Grund** (Code-Kommentar + Eintrag in der Ausnahmen-Liste).

**Meta-Regel:** Jede Kanon-Regel = **eine konsumierbare Quelle** (Konstante/Komponente/Helfer) **+ ein Wächter** (automatischer Test oder feste Review-Frage). Nie eine zweite Komponente für ein existierendes Pattern bauen (PillTabs-Lehre #208→#216). Unklare UI-Vorlage **vor** der Umsetzung in einem Satz rückbestätigen (#187/#216 entstanden aus Fehlinterpretation).

### Regel Nr. 0a — Konventions-Pflicht bei allem Neuen (universell)

Sobald etwas mit Darstellung erstellt oder geändert wird — Seite, Komponente, Chart, Tabelle, Text, Tooltip, Badge, Bericht, Export, Sensor-Name, … — ist verpflichtend zu prüfen:

1. **Gibt es schon eine Regel/SoT-Komponente?** → anwenden (lokale/harte Formatierung daneben ist verboten).
2. **Keine, aber sinnvoll?** (Faustfrage: kann das Element wiederkehren oder hat es Geschwister?) → **Regel definieren + die Zentrale erweitern, als Teil derselben Arbeit** — nicht „später".
3. **Echter Einzelfall / bewusste Abweichung?** → **Maintainer-Freigabe**, doppelt dokumentiert: Code-Kommentar (warum + Referenz) **und** Ausnahmen-Liste (Startbestand: `EnergieFlussBackground.tsx` szenische Gradienten; CommunityShare Orange-Section-CTA; AktuellerMonat `text-5xl`-Hero-Zahlen; **R3b E4** (Gernot 2026-07-05): flexibler Ø-Netzbezugspreis BLAU hervorgehoben statt Strompreis-Purple — Hinweis „dynamischer Tarif aktiv", genau 2 Stellen: `v4/MonatRahmen.tsx` + `finanzen/TKonto.tsx`; **R3b E2**: WerteTabelle-`URTEIL_KLASSE` als eigenes 2-stufiges Delta-Urteil-Vokabular, bewusst ≠ AMPEL-Skala).

**Symbol «siehe Daten-Checker» (Gernot 18.12.2026):** ein Hinweis zur Datenlage am Wert ist **ein** Baustein, `components/ui/BefundVerweis.tsx` (A5, A7, B1, B17) — kein zweites Markup daneben, kein eigener Tooltip.

Die Default-Antwort auf „brauche ich hier eine Regel?" ist **ja, prüfen**. Reichweite der Regel ≠ Reichweite des Wächters — der automatische Check (`npm run check:design`) deckt nur die grep-bare Teilmenge (Inline-Hex) ab; die Prüf-Pflicht gilt universell.

> **Durchsetzung:** (1) **Wächter** `npm run check:design` (Inline-Hex außerhalb `lib/colors.ts` + Allowlist) — Allowlist-Eintrag = bewusstes Freigabe-Artefakt. (2) **Prozess:** Regel 0a steht zusätzlich als Arbeitsregel in `CLAUDE.md` und bindet jede Session.

---

## Methodik

- **Wachsend statt Big-Bang — mit einer Ausnahme.** Pro Umsetzungs-Welle (typisch 1–2 Bereiche) werden die zugehörigen Abschnitte hier mit-geschrieben — fertige Regel + Vorher/Nachher-Screenshot aus dem ausgelieferten Code. **Ausnahme:** der IA-Refactor zu v4.0.0 (siehe `KONZEPT-IA-V4.md`) wird als zusammenhängender Schnitt umgesetzt, weil die Achsen-Trennung nicht inkrementell migrierbar ist.
- **Tester-Beobachtungen** (Issues, Forum-Posts) sind **Datenpunkte**. Pro Punkt bewusst entscheiden: übernehmen (weil zu unserer Linie passt) oder explizit anders (mit dokumentierter Begründung).
- **Eigene Themen einplanen**, die nicht aus Tester-Backlog kommen — siehe Teil A.
- Querverweise auf Memory-Linien (intern), nicht im Dokument.

### Pflicht-Querschnittsregeln (gelten in jeder Welle, jeder neuen Seite, jedem Refactor)

Diese Regeln werden **nicht** als eigene Wellen verfolgt, sondern in jeder Welle pflichtgemäß eingehalten. Aus Mobile-Konzept M4 + M5 hochgezogen, weil sie sonst nie zünden (Stakeholder-Trigger zu dünn).

- **Touch-Targets ≥ 44 × 44 px** für jedes klickbare Element (Apple-/Google-Standard).
- **Keine überlappenden Tap-Bereiche** (z. B. Sektion-Header + Aufklapp-Chevron als ein Target).
- **Layout-Wrapper `h-dvh` statt `h-screen`** (iOS Safari + HA Companion-App).
- **Datei-Downloads** über `lib/download.ts:downloadFile()`, nie `window.open` (Companion-App blockiert externe Tabs).
- **Sticky-/Sub-Scroll-Container** mit `overscroll-contain`.
- **`flex-1`/`min-h-0`** in Multi-Breakpoint-Layouts immer mit Breakpoint-Prefix konsistent zum Direction-Switch.
- **Fokus sichtbar (Tastatur):** jedes interaktive Element hat einen einheitlichen Fokus-Ring (Primary-Ton, wie `focus:ring-2` im Button-SoT) — nie `outline-none` ohne Ring-Ersatz. (Regel 2026-07-03; Review-Regel, kein Wächter.)

### Einstellbarkeits-Cap für v4.0.0

eedc bekommt **keine** umfangreichen Personalisierungs-Optionen. Bewusste Designentscheidung — einheitliche UX schlägt individuelle Anpassbarkeit, Solo-Maintainer-Modell verträgt keine sich vervielfachende Test-Matrix.

**Erlaubt:**

- **Hell/Dunkel-Mode-Toggle** (System-Default + manuelle Übersteuerung).
- **Mobile-Reduce-Default-Override pro Sektion** via vorhandene `<CollapsibleSection>`-LocalStorage-Persistenz.

**In v4.0.0 nicht enthalten:**

- Theme-Editor, freie Akzentfarben-Wahl.
- Dichte-Profile (kompakt / luftig).
- **Freie Card-/Widget-Anordnung pro Seite** — Dashboard-Builder / „My-Sites" mit frei wählbaren, neu zu bildenden Bausteinen. **Nicht** gemeint: das Umsortieren eines *festen* Sektionssatzes (siehe Klarstellung unten).
- Font-Größen-Schieber, Layout-Slider.

> **⚠️ Korrektur (2026-06-01): „Reorder" war fälschlich mit „freie Card-Anordnung" gleichgesetzt.** Die 31.05.-Entscheidung hat zwei verschiedene Dinge in einen Topf geworfen: den verbotenen **Widget-Builder/My-Sites** (frei wählbare Bausteine — bleibt aus dem Scope) und das harmlose **Umsortieren eines festen Sektionssatzes** (die immer gleichen Sektionen per ↑↓ in eine persönliche Reihenfolge bringen). Letzteres ist **kein** Cap-Verstoß und wird **rehabilitiert** — das Muster kam bei den Testern gut an (Monatsbericht).
>
> **✅ Neu-Entscheidung (2026-06-01):** Sektions-Reorder bleibt als bewusst *enge* Personalisierung erhalten, aber **vereinheitlicht**: nicht die heutige Doppel-Logik (`CollapsibleSection` + `SortableSection` mit je eigenem Key) fortschleppen, sondern **ein** Persistenz-SoT, der Auf/Zu **und** Reihenfolge zusammen merkt (Auflage „neu bauen statt flicken"). **Differenziert nach Ort:** Cockpit-Zeitsichten (Monatsbericht & Geschwister) klapp- **und** sortierbar; **Komponenten-Hub bleibt fix** (lineare Reihenfolge ist dort eine eigene Designentscheidung, siehe IA-V4 Variante C). detLAN (#175) bleibt damit bedient statt nur „informiert".

Spätere Tester-Wünsche nach „mehr Optionen" verweisen auf diesen Cap. Begründung dokumentiert, kein Trägheits-Argument.

---

## Teil A — Visuelle Sprache (Querschnitt)

Diese Abschnitte definieren das gemeinsame Fundament, auf dem alle Komponenten in Teil B aufsetzen.

### A0 — Design-Tokens (Pflicht-Vorarbeit vor v4.0.0-IA-Refactor)

> **⚠️ Update 2026-06-12 (Fundament-P1):** Der `lib/design-tokens.ts`-Verweis in dieser A0-Sektion ist **überholt** — es gibt **kein** separates `design-tokens`-Modul. **Farb-SoT = `lib/colors.ts`** (vervollständigte Zentrale, app-weit durchgesetzt + Wächter `npm run check:design`, P1 `9730d414`). A0 = „Farben" ist damit **geshippt**. Die übrigen Token (Typo A1, Animation A4, Spacing/Radius/Schatten C1) werden in **Fundament-P6** als konkrete **Doc-Tabellen** befüllt — **Doc-Pflicht vor E3, nicht „bei Bedarf"**; Heimat = bestehende lib-Module / Tailwind-Theme bei echtem Klassen-Bedarf, **kein** neues Schicht-Modul, **kein** `lib/spacing.ts`. Der untenstehende A0-Liefer-Artefakt-Text (`design-tokens.ts`, „Spacing geht im A0-Artefakt auf") gilt entsprechend angepasst.

> **Inhalt:** Konkrete Token-Werte für Typografie, Farben, Spacing, Schatten, Radius — als Tailwind-Theme-Extension; Farb-SoT = `lib/colors.ts` (s. Update-Banner oben).
> **Scope:** Tokens + Theme. **Keine Komponenten-Refactors, keine sichtbare UI-Änderung.** Bestehende Klassen werden Schritt für Schritt in den Folge-Wellen auf die Tokens umgestellt.
> **Warum vor dem IA-Refactor:** der v4.0.0-Schnitt (siehe [`KONZEPT-IA-V4.md`](KONZEPT-IA-V4.md)) bringt viele neue Seiten (Komponenten-Hub, Einstellungs-Kachel-Grid, Cockpit-Sub-Tabs). Ohne vorab fixierte Tokens improvisiert jeder neue View seine Werte → sofort Drift, kein Marken-Versprechen.

**Liefer-Artefakt:**

- `eedc/frontend/tailwind.config.js` mit konkreten Token-Werten in `theme.extend`.
- Chart-Farben / dynamische Inline-Styles (kein Tailwind möglich): **`lib/colors.ts`** als SoT (ersetzt das ursprünglich geplante `design-tokens.ts` — s. Update-Banner).
- Dunkel-Mode-Linien-Logik definiert (Kontrast-Stufen, Schatten-Inversion).

**Konkrete Tabellen** werden mit der Umsetzung in A1, A2, A4, C1 hier befüllt — A0 ist der Sammel-Marker, dass diese Sektionen **vor** dem IA-Refactor konkret sein müssen.

> **✅ Vorab-Entscheidungen (2026-05-31):**
> 1. **Farb-Kanon — revidiert 2026-06-11: die Ist-Palette ist normativ** (battery=blau, consumption=lila — der 05-31-Tausch beruhte auf einem unbegründeten Doc-Vorschlag, s. A2-Revisions-Block). **Einzige Wert-Änderung: Netzbezug → Dunkelrot `#b91c1c`**, damit Signal-Rot `#ef4444` exklusiv für Kosten/negativ/Fehler wird (der Rot-Konflikt war der reale Kern des Befunds). `lib/colors.ts` ist die Zentrale (Bestandswerte kodifiziert, Duplikate tailwind / KPICard-`COLOR_CLASSES` daraus abgeleitet, Status-Achse ergänzt); der Netzbezug-Wechsel ist **mit Fundament-P1 sofort geshippt** (F2, nicht erst am Flip — Update 2026-06-12).
> 2. **Spacing-SoT — überholt (s. Update-Banner):** **kein** `design-tokens.ts`; die konkrete C1-Spacing-Tabelle füllt **Fundament-P6** als Doc-Norm (Tailwind-Theme nur bei echtem Klassen-Bedarf). `lib/spacing.ts` entfällt weiterhin.

> **A0-Grundsatz — vollenden, nicht abtippen:** „normativ" (Farben seit Revision 2026-06-11: Ist-Palette + Rot-Differenzierung; analog A1/A4/C1) heißt, das semantische *System* ist die Quelle — **nicht** der heutige, teils lückenhafte Doc-Text. A0 baut das System **fertig**, statt einen unvollständigen Stand einzufrieren (das wäre wieder Flicken). Konkret für Farben: alle Energie-/Komponenten-Rollen (PV, Speicher, Verbrauch, Netzbezug, Einspeisung, Kosten, Umwelt) **und** die getrennte Status-Achse (OK/Warning/Error/Info) bekommen definierte Token-Werte; die tailwind-Palette **und** die heute duplizierten `KPICard`-/`komponentenStyle`-Farb-Enums werden daraus **abgeleitet** (eine Quelle), nicht parallel gepflegt. Dasselbe Prinzip gilt für Typo (A1), Animation (A4), Spacing (C1): die Token-Tabelle wird in A0 vollständig gemacht, nicht aus dem Ist-Stand zusammengeklaubt.

---

### A1 — Typografie-System

> **Skala (semantisch, 9 Stufen).** Doc-Norm (Fundament-P6, Doc-Pflicht vor E3). **Heimat = Bestands-Tailwind-Klassen** — KEIN eigenes `design-tokens.ts`. Eigene Tailwind-Klassen (`text-display` …) werden nur angelegt, wenn eine konkrete E3-Seite sie braucht; bis dahin die Bestands-Klasse rechts.

| Token | Größe / Zeilenhöhe | Gewicht | Bestands-Klasse | Einsatz |
|---|---|---|---|---|
| `display` | 30 px / 36 px | 700 | `text-3xl font-bold` | Hero-/Großwerte |
| `title-xl` | 24 px / 32 px | 700 | `text-2xl font-bold` | Seitentitel (h1, PageHeader) |
| `title-l` | 20 px / 28 px | 600 | `text-lg font-semibold` | Sektions-Titel |
| `title-m` | 18 px / 28 px | 600 | `text-lg font-medium` | Card-Titel |
| `title-s` | 16 px / 24 px | 600 | `text-base font-semibold` | Unter-Titel |
| `body-l` | 16 px / 24 px | 400 | `text-base` | hervorgehobener Fließtext |
| `body-m` | 14 px / 20 px | 400 | `text-sm` | Standard-Fließtext |
| `body-s` | 12 px / 16 px | 400 | `text-xs` | Sekundär-Text |
| `caption` | 11 px / 14 px | 400 | `text-[11px]` | Beschriftungen |

> **Mapping auf §5-Bestand:** h1 = `title-xl` (PageHeader) · Sektion = `title-l` · KPI-Wert = `display`/`title-xl` · Body = `body-m` · Caption = `body-s`/`caption`. **Letter-Spacing:** bewusst weggelassen (kein Bedarf). **Schriftfamilie:** System-Stack (Tailwind-Default).
> **Dokumentierte Ausnahme:** `text-5xl` für die zwei Monatsbericht-Hero-Zahlen in `AktuellerMonat.tsx` (bewusste Showpiece-Größe oberhalb `display`, Regel 0a Stufe 3, Code-Kommentar vorhanden).
>
> **v4-Zusatz-Zeilen (R3b-Soll-Konzept S8/S12, Gernot-Abnahme 2026-07-05):**
>
> | Token | Größe | Gewicht | Bestands-Klasse | Einsatz |
> |---|---|---|---|---|
> | `titel-sicht` | 18 px | 700 | `text-lg font-bold` | h1/h2 der v4-Sichten-Köpfe (AuswertungKopf, Tag-/Monat-/JahrRahmen, CockpitAussicht, FokusVollbild) — bewusst kompakter Kopf in der Rail-Shell, deckungsgleich mit der Preview-SoT |
> | `titel-block` | 14 px | 600 | `text-sm font-semibold` | Block-Kopf der v4-Block-SoT (`BlockShell`) — bewusst kompakt (Mobil-Reserve neben den ↑↓⤢⌄-Controls) |
> | `micro` | 10 px | 400/500 | `text-[10px]` | Mikro-Badges, Quellen-Chips, Chart-Achsen — kleinste zulässige Größe (Vorrang vor B17-`text-xs` bei Mikro-Badges); `text-[9px]` ist unzulässig (Bestand nur in V3-geteilten Dateien, Normierung mit deren Umstellungs-Paketen) |

**Betroffene Issues (Datenpunkte):** #258 P4 (Textgestaltung-Unruhe), #256 (Schriftgrößen-Inkonsistenz), #247 P3.

---

### A2 — Farb-Palette + semantische Farb-Codes

> **Semantik (revidiert 2026-06-11 — Ist-Palette + Rot-Differenzierung, s. Revisions-Block unten):** Datentyp → Farbe. PV/Energie = gelb, **Speicher = blau `#3b82f6`, Verbrauch = lila `#8b5cf6`, Einspeisung = grün `#10b981`, Netzbezug = Dunkelrot `#b91c1c`**, Umwelt = grün; **Signal-Rot `#ef4444` exklusiv für Kosten/negativ/Fehler.** Status-Farben (OK/Warning/Error/Info) getrennt. **SoT der konkreten Werte: `lib/colors.ts`** (keine Farbtabelle im Doc — s. Revisions-Block unten).
> Dunkel- vs. Hell-Mode mit eigener Linien-Logik (Kontrast, Schatten, Saturation).

> **⚠️ Drift-Befund + offene Entscheidung (2026-05-31):** Die ausgelieferte `tailwind.config.js:25-31`-`energy`-Palette weicht von dieser Semantik ab — `battery=#3b82f6 (blau)` und `consumption=#8b5cf6 (violett)` sind gegenüber „Verbrauch=blau / Speicher=lila" **vertauscht**, und `grid=#ef4444 (rot, Netzbezug)` kollidiert mit „Kosten=rot". Zusätzlich definieren **`lib/colors.ts`** (`COLORS`/`CHART_COLORS`/`SOLL_IST_COLORS` — Chart-Farben mit derselben Vertauschung, 5 Konsumenten; Befund nachgetragen 2026-06-11), `ui/KPICard.tsx` + `komponentenStyle.ts` die Farb-Enums dupliziert, nicht aus A2 abgeleitet. ~~**✅ Entschieden (2026-05-31): A2 ist normativ** — A0 migriert den Code an diese Semantik (Speicher→lila, Verbrauch→blau), der visuelle Bruch an den Charts ist akzeptiert.~~ **⚠️ REVIDIERT (2026-06-11, Gernot — zweigeteilt):** (1) **blau↔lila-Tausch gekippt, die Ist-Palette bleibt** (battery=blau `#3b82f6`, consumption=lila `#8b5cf6`): die 05-31-Fassung machte die Semantik-Zeile aus dem Konzept-Skelett vom 23.05. normativ, für die die Archäologie **keinen dokumentierten Produkt-Grund** fand („Konkrete Farbliste folgt", Begründung fehlte; Entscheidung fiel im 7er-Batch unter dem generellen Aufräum-Prinzip). (2) **Der Rot-Konflikt war dagegen real** (Gernot-Erinnerung + Befund: Rot heute 4-fach belegt — Netzbezug-Serie, WP-Wärme, CO₂-WP und `text-red`-Negativwerte in denselben Finanz-Sichten) → **Netzbezug → Dunkelrot `#b91c1c`**, Signal-Rot `#ef4444` wird **exklusiv** für Kosten/negativ/Fehler. Einziger sichtbarer Serien-Wechsel, gebündelt am v4.0.0-Flip. **A0-To-do:** Bestand als Token kodifizieren (Mini-Wert-Drifts wie solar `#fbbf24` vs. `#f59e0b` je Rolle kanonisieren; Fehlfarben wie `wpErsparnis`=rot — eine *Ersparnis* in Rot — auf die Geld-Logik grün/rot bereinigen), Status-Achse ergänzen. Die Datentyp-Achse bildet die 8-Wert-`COLOR_CLASSES` ab; die Status-Achse (OK/Warning/Error/Info) braucht noch eigene Token-Werte.

> **✅ Update 2026-06-12 (F2 / Fundament-P1):** Der Netzbezug-Wechsel `#ef4444` → `#b91c1c` wurde mit **Fundament-P1 GESHIPPT** (nicht erst am v4-Flip); **Signal-Rot `#ef4444` ab sofort exklusiv** für Kosten/negativ/Fehler. **Farb-SoT = `lib/colors.ts`** (vervollständigte Zentrale + Wächter `npm run check:design`), **NICHT** ein `design-tokens`-Modul; der A0-Liefer-Artefakt-Text gilt entsprechend angepasst. Die übrigen Token-Tabellen (A1 Typo / A4 Animation / C1 Spacing-Radius-Schatten) werden in **Fundament-P6** als Doc-Tabellen befüllt (Doc-Pflicht vor E3).

> **Rollen-Zwillinge (R3b S18, 2026-07-05 — Pointer, Werte in `lib/colors.ts`):**
> - **`TREND_TEXT_CLASS`** (positiv/negativ/neutral) für Trend-/Delta-Wertungen — der **Konsument bestimmt die Richtung** (Vorzeichen ≠ Wertung: steigende JAZ = positiv, steigender Verbrauch wäre negativ). Optisch = GELD-Grün/Rot, semantisch eigene Rolle.
> - **`CO2_TEXT_CLASS`** für CO₂-/Umwelt-Einsparungswerte (an `co2Pv`-Emerald verankert) — kein hartes `text-green-600` mehr.
> - **`STATUS_TEXT_CLASS`** — Text-Zwilling zu `STATUS_COLORS` (F3-Achse: ok grün · warnung GELB yellow-500 · kritisch rot · info blau); Status-Icons/-Legenden leiten daraus ab (Drift-Beleg: „warnung" stand als Solar-Amber in den Einstellungen).
> - **`LAUFEND_ZUSTAND`** (badge/punkt/text, Emerald) — Zustandsfarbe „laufender Zeitraum/heute" der Zeit-Sichten; bewusst getrennt von Status-ok; die farbliche Nähe zur Einspeisungs-Rolle ist bekannt und akzeptiert (Chip- vs. Chart-Kontext).
> - **Amber = HINWEIS-Rolle** („negativ, aber kein Fehler" — R3b E3, Gernot 2026-07-05): Wirkungsverluste-€, negative Speicher-Bilanz, Ø-Sonderkosten — bewusst NICHT Kosten-/Signal-Rot.

> **Keine Identitätsfarbe in einer Reihen-Palette (A20/N49, 2026-07-26 — Regel folgt gebautem Code):**
> Eine **Reihen-Palette** (Abstufungen für „Modul 1…n", „String 1…n" — die Reihen sind austauschbar und
> tragen keine eigene Bedeutung) darf **keinen Ton enthalten, der anderswo eine feste Identität hat**
> (Komponenten-/Rollen-Farbe). Sonst kollidieren im selben Diagramm zwei Reihen, sobald die Palette weit
> genug durchläuft: `PV_MODUL_FARBEN[3]` war exakt die BKW-Identität (`#fbbf24`), also lagen ab dem
> **vierten** Modul zwei Reihen desselben Stapels auf demselben Ton — genau bei der Kombination
> „mehrere Dachsegmente + Balkonkraftwerk". Jetzt Amber-600 (`#d97706`).
> **Pflicht beim Erweitern einer Palette:** gegen **alle** Farben prüfen, die in *diesem* Chart
> vorkommen können (Identitäten **und** Rollen-Serien), nicht nur gegen die Palette selbst.
> Gewächtert: `src/test/check-farbkollision.test.ts` (Vitest, kein `check:*`-Skript).

**Keine Farbtabelle im Doc** — die verbindlichen Werte stehen in `lib/colors.ts` (SoT); Doc-Tabellen driften (§9-Lehre). A2 bleibt **Pointer** (löst den Doc-Konflikt K1 mit Fundament-P6.1 auf).

**Betroffene Issues:** *(noch keine direkten)*

---

### A3 — Datenzustand-Vokabular

> **Unterscheidung:** `—` (echte Datenlücke) · *N/A* (strukturell nicht zutreffend, z. B. Komponente nicht vorhanden) · `…` (in Berechnung) · `?` (unsicher / Schätzung).
> Display-Token `—` bereits etabliert (v3.29.1 #239). **Ist-Stand (2026-05-31, aktualisiert 2026-06-12):** `fmtKpi`-Helfer + `/dev/design-preview`-Galerie (rendert alle vier Tokens) existieren. **Update P1 (Entscheid Nr. 5):** SoT-Heimat geklärt — `fmtKpi` ist nach **`lib/formatting.ts`** umgezogen (kein `design-tokens.ts`); offen bleibt nur die durchgängige Anwendung.

**Betroffene Issues:** Disc #162 (`fmtKpi`-Helfer + Datenloch vs. strukturell N/A).

---

### A3a — Eine Sicht zeigt EINE Periode (Entscheid Gernot, 13.09.2026)

> ⭐ **Die Regel in einem Satz:** *Eine periodengebundene Sicht zeigt immer genau eine Periode — die **Nutzlast** trägt ihren Zeitraum, und die Sicht beschriftet sich aus der Nutzlast, nicht aus der Auswahl.*

**Begründet an der Kategorie, nicht am Beispiel.** Sobald eine Sicht **zwei** periodengebundene Größen hat — zwei Abfragen, oder eine Abfrage plus eine Client-Ableitung aus einer immer geladenen Liste —, gibt es einen Zeitraum, in dem sie verschiedenen Perioden angehören. Ohne eine gemeinsame Marke steht dann die eine Periode über der anderen, **und zwar in beiden Auflösungs-Reihenfolgen**: Antwortet die Nebenquelle zuerst, steht die neue Periode unter alten Kacheln; antwortet sie später, steht die alte Nebenquelle unter neuen Kacheln. `keepPreviousData` allein löst das **nicht** — es hält die Hälften stehen, es ordnet sie einander nicht zu.

Daraus die drei Klauseln:

| Klausel | Regel |
| --- | --- |
| **Marke** | Jede periodengebundene Nutzlast trägt ihren Zeitraum (`datum` · `{jahr, monat}` · `jahr` · Fenster-Objekt) — auch die eines Hooks. |
| **Paarung** | Eine Nebengröße wird nur angezeigt, wenn ihr Zeitraum der der Leitgröße ist. Sonst gilt sie als „noch nicht da" und ihr Element entfällt — **kein** neuer Ladezustand, die bestehende Leer-Bauform des Blocks. |
| **Beschriftung** | Überschrift, Zustands-Badge, Perioden-Namen, Datei-Namen und Reparatur-Ziele hängen an der **angezeigten** Periode; die Auswahl steht daneben als Lade-Marker (`lädt <Periode> …`, A3-Token `…`). Rail und Stepper folgen weiter der **Auswahl** — ein Klick muss sofort wirken. |

**Gebaute Belege** (13.09.2026): *Cockpit → Tag* (`v4/CockpitTagV4.tsx`, Proben `v4/CockpitTagEinTag.test.tsx`) · *Cockpit → Monat* (`v4/CockpitMonatV4.tsx`, `v4/CockpitMonatEinePeriode.test.tsx`) · *Cockpit → Jahr* (`v4/CockpitJahrV4.tsx`, `v4/CockpitJahrEinePeriode.test.tsx`) · Zählerstände als geteilte Nebenquelle aller drei (`components/zaehler/ZaehlerstaendeBlock.tsx`: `ZaehlerAntwort` trägt ihr Fenster, `zaehlerstaendeFuer` paart). Der Lade-Marker ist in allen drei Köpfen dieselbe Badge-Klasse (`PROVENANZ_BADGE`) als Prop am bestehenden Kopf — keine zweite Komponente.

> ⛔ **Maschinelles Gegenstück: keines — und das ist die Entscheidung.** Ein Wächter müsste Abfragen, ihre Abhängigkeiten und die Render-Wege der abgeleiteten Werte miteinander verknüpfen, um „periodengebunden" überhaupt zu erkennen; das ist unverhältnismäßig gegenüber dem, was er fängt. Getragen wird die Regel von den **Proben je Sicht** (vier bzw. sechs Klauseln, alle mit Sprengsatz gegengeprüft). Wer eine vierte periodengebundene Sicht baut, schreibt die vier Klauseln mit.

---

### A4 — Animation + Übergänge

> **Animiert:** Wert-Änderungen (Zahlen-Tween), Hover-Highlights, State-Toggles.
> **Statisch:** Layout-Wechsel, Modal-Inhalt-Wechsel, Tab-Wechsel.

> **Dauer-Konvention (Doc-Norm, Fundament-P6).** Heimat = Bestands-Tailwind-Klassen (`duration-*`); eigene `duration-mikro`-Klassen nur bei echtem E3-Bedarf.

| Token | Dauer | Bestands-Klasse | Einsatz |
|---|---|---|---|
| `mikro` | 150 ms | `duration-150` | Hover, Toggles |
| `standard` | 300 ms | `duration-300` | Ein-/Ausblenden, Wert-Wechsel |
| `hervorhebung` | 500 ms | `duration-500` | Zahlen-Tween, Hervorhebung |

> **Easing:** `ease-out` Standard. **Reduce-Motion:** `@media (prefers-reduced-motion: reduce)` respektieren (Energiefluss-Linien tun das bereits). Animiert = Wert/Hover/Toggle; statisch = Layout/Tab/Modal.

**Betroffene Issues:** *(noch keine direkten)*

---

### A5 — Icons + Symbol-Konventionen

> **Linien-Icons:** `lucide-react` als SoT.
> **Komponenten-Typ-Icons:** via `lib/komponentenStyle.ts` (Records für alle Typen angelegt P1; reale Nutzung bisher WP/Speicher, übrige Dashboards folgen — Disc #163, s. Update unten).
> **A5 in zwei Schritten (2026-05-31, durch P1 erledigt — s. Update unten):** die vorhandenen `WP_KPI`/`SPEICHER_*`-Konstanten wurden **damals nirgends real konsumiert** (Dashboards hardcodeten title/icon/color) — also (a) zuerst WaermepumpeDashboard/SpeicherDashboard auf den SoT umstellen (SoT erstmals einziehen), (b) dann die fünf fehlenden Typen ergänzen. „PV-Anlage" ist dabei ein UI-Aggregat (pv-module/wechselrichter/balkonkraftwerk), kein eigener `InvestitionTyp`.
> **✅ Update 2026-06-12 (P1):** D2-Kanon **komplett** in `komponentenStyle.ts` — alle 7 Typen + 3 Sonstiges-Varianten als KPI-Records angelegt; Schritt (a) erledigt: **WP- + Speicher-Dashboard konsumieren die Records real**. Offen nur die Übernahme in die übrigen 5 Dashboards (B9/E1-P2). `COLOR_CLASSES` = einzige Definition, `ui/KPICard.tsx` leitet ab (keine Parallel-Pflege).
> **Status-Icons:** konsistent (Check/Warning/Error/Info).
> **Symbol «siehe Daten-Checker» (Gernot 18.12.2026):** das Zeichen der Status-Fußzeile (`ListChecks`) am Wert, Farbe nach der Schwere des Befunds (B17), Sprung auf den Befund im Daten-Checker. Baustein `ui/BefundVerweis.tsx` (Regel 0a).
> **Dekorative Icons** in Headern/Bannern vermeiden (Forum #206 P2-Linie).

**Betroffene Issues:** #210 (Komponenten-Icons in Finanzen), #258 P3 (Box-Icon-Position), #244 (Cockpit-Banner-Icon).

---

### A6 — Berechnungs-Transparenz (Formel-Tooltip)

> **Prinzip:** Jede *abgeleitete/aggregierte* Kennzahl (KPI, ROI, Autarkie %, Ersparnis, Wirkungsgrad, Prognose) zeigt ihre Herleitung auf Abruf — Formel + eingesetzte Werte + Datenquelle/Zeitraum. Rohe Zählerwerte und triviale Summen bleiben tooltip-frei (kein Rauschen) — *die Ausnahmen im Detail unten*.
> **Affordance:** konsistenter, dezenter Indikator (z. B. gepunktete Unterstreichung oder kleines ⓘ). Progressive Disclosure — versteckt bis Hover/Tap, daher **kein Profi-Modus** (dient gerade Einsteigern „woher kommt die Zahl?").
> **Architektur (SoT):** Der Berechnungs-Layer-Helfer (`core/berechnungen/`, ADR-001) liefert **neben dem Wert eine strukturierte Herleitung** `{ wert, einheit, formel, eingesetzte_werte[], quelle, zeitraum }` — Wert UND Erklärung aus *einer* Quelle, können nicht driften. Vertrag in [KONZEPT-BERECHNUNGS-LAYER.md §6](KONZEPT-BERECHNUNGS-LAYER.md); dieselbe Herleitung speist perspektivisch PDF + Daten-Checker. Bestehend: `FormelTooltip` (ROIDashboard) als Vorbild, B1 nennt den Berechnung-Tooltip.
> **A3-Kopplung:** der Tooltip erklärt auch, *warum* ein Wert `—`/`N/A`/`?` ist (Datenlücke vs. strukturell vs. Schätzung).
> **Mobile:** kein Hover auf Touch → Tap/Long-press-Popover (Touch-Target ≥ 44 px, siehe Mobile M4).
> ⭐ **Auch der NAME einer Zeile kommt aus einer Quelle, nicht aus dem Client** (06.09.2026, §9.2
> Geldseite): Wo eine Zeile je nach **Kategorie** etwas anderes bedeutet, liefert das Backend ihr
> Label mit — Bauform `ersparnis_label` und `erloes_label`. Der belegte Gegenfall:
> `TKonto.tsx` schrieb `— Einspeisung` hart verdrahtet und nannte damit den **Stromverkauf an
> Mieter** eine Einspeisung, obwohl §9.2 ausdrücklich sagt, dass eine Abgabe **keine**
> Netz-Einspeisung ist. Ein hart verdrahteter Name driftet genauso wie eine hart verdrahtete
> Formel — und fällt später auf, weil ein Anwender ihn liest.
> ✅ **Gebaut am 06.09.2026** (Bauschritt 11d): `erloes_label` kommt aus
> `aktueller_monat.py`, den einen Anzeigenamen hält `field_definitions.SONSTIGES_ABGABE_LABEL`
> — aus ihm ist auch `BEZEICHNUNG_ABGABE` der Kapitalrechnung abgeleitet, damit Geld- und
> Energiezeile nicht getrennt driften können. Proben:
> `test_abgabe_geldseite_beschriftung.py`, `components/finanzen/TKonto.test.tsx`.
> ⭐ **Was als „triviale Summe" gilt, und was eine Ausnahme trotzdem zeigen darf** (12.09.2026,
> Entscheid Gernot G-D). Drei Formen sind von der Pflicht zu **eingesetzten Werten** ausgenommen —
> die **Formel** dürfen sie tragen, sie bleiben also nicht zwingend tooltip-frei:
> **(1) Herkunftsangabe** — der Tooltip sagt, **woher** die Zahl kommt, statt wie sie gerechnet wurde
> („Erfasst im Monatsabschluss als Position vom Typ *Ertrag*"); es gibt keine Rechnung, die man zeigen
> könnte. **(2) Roher Zähler** und **(3) triviale Summe mit sichtbaren Summanden**.
> ⭐ **Ein Quotient, dessen beide Eingangswerte als eigene Kacheln im selben Block stehen, gilt wie
> eine triviale Summe mit sichtbaren Summanden.** Gleichgestellt sind Eingangswerte, die in der
> **Zweitzeile derselben Kachel** oder in der **Kopfzeile desselben Blocks** stehen — die Begründung
> ist, dass der Anwender beide Zahlen auf einer Fläche vor sich hat, und die trägt für alle drei
> Formen gleich weit. ⚠ **Der Vorbehalt gehört dazu:** Nachbarkacheln sind einzeln parkbar. Parkt
> jemand den Eingangswert und behält den Quotienten, trägt die Ausnahme für ihn nicht mehr. Das ist
> der bewusst in Kauf genommene Rest — eine park-abhängige Regel wäre maschinell nicht prüfbar und
> stünde gegen die Park-Doktrin.
> **Maschinelles Gegenstück:** `npm run check:formel-herleitung` (Allowlist mit Klasse + Begründung
> je Eintrag, Baseline 0 ungedeckt).
> ✅ **Gebaut am 13.09.2026** (WK-04, Fund N-365): **zwölf** Kacheln in *Cockpit → Monat/Jahr*,
> *Auswertungen → Finanzen*, *Komponenten → Speicher* und *Komponenten → Wärme/Klima* nennen ihre
> eingesetzten Werte; zehn Backend-Felder liefern sie (`erloes_berechnung`,
> `betriebskosten_jahr_euro`, `betriebskosten_anteilig_jahr_euro` + `_anzahl`,
> `performance_ratio_tage` sowie Zähler und Nenner der drei Arbeitszahlen je Funktion).
> Stand des Wächters: **84 Formel-Träger · 25 Ausnahmen (a 15 · b 10) · 0 ungedeckt.**
> ⛔ **Es gibt keine dritte Klasse „dokumentiert offen".** Sie stand hier einen halben Tag lang, für
> genau die drei Arbeitszahlen je Funktion — Entscheid Gernot (13.09.2026): *ein benannter Deckel ist
> ein Deckel*, und N-365 verlangt ausdrücklich keinen. Sie haben ihre Herleitung stattdessen bekommen.
> Wer künftig vor derselben Lage steht, ergänzt das fehlende Feld im Backend.

> **✅ Tooltip-Kanon (visuell, Fundament-P3, 2026-06-13).** EIN dunkles Tooltip-Design für alle:
> - **Fläche:** `bg-gray-900 dark:bg-gray-950 text-white`, `rounded-lg`, `shadow-lg` — in beiden Modi dunkel. Daten-Tooltips `p-3 text-sm`, Micro-Tooltips (title-Ersatz, `SimpleTooltip`) `px-2 py-1 text-xs`.
> - **Quellen:** `ChartTooltip` (alle Recharts-Charts via `content={<ChartTooltip/>}`, de-DE-Format + Farb-Punkte), `FormelTooltip`/`SimpleTooltip` (`ui/`), `useTouchTitleTooltip` (Hook, `title=`-Ersatz auf Touch, Farbe aus `TOOLTIP_FARBEN`). Etwaige rohe `<Tooltip/>` fängt eine zentrale `index.css`-Regel (`.recharts-default-tooltip`) auf dieselbe dunkle Optik ab.
> - **z-Layer:** alle Tooltips/Tooltip-Popovers auf `z-[10000]` (über Modal `z-50`); JS-Inline-SoT `Z_TOOLTIP` (`lib/constants.ts`).
> - **Mobile:** `FormelTooltip`/`SimpleTooltip` haben Click-Toggle; `title=` via `useTouchTitleTooltip`; Recharts-Charts reagieren nativ auf Touch (Tap/Drag).

**Betroffene Issues:** #243 B9 (FormelTooltip-Konsolidierung), Disc #162 (fmtKpi/Datenzustand).

---

### A7 — Daten-Aktualität & Quelle

> **Prinzip:** Jede Datensicht zeigt konsistent **Stand** (Zeitstempel „Stand: TT.MM.JJJJ HH:MM" bzw. „Live") und **Quelle** der Werte — der Nutzer muss erkennen, wie frisch und woher eine Zahl ist.
> **Quellen-Vokabular:** HA-LTS · Live-Snapshot · Custom-/Cloud-Import · Prognose-Quelle (eedc / Open-Meteo / Solcast / SFML / NoxCast — Namen aus `PROGNOSE_QUELLEN_NAME`, `lib/constants.ts`; eine Quelle, überall derselbe Name). Konsistente Kurzlabels/Icons.
> **Stand einer Prognose:** in der Prognosegüte heißt der Zeitpunkt, zu dem ein Prognosewert festgehalten wurde, **Stand** (Vortag · Morgen · Mittag · Abend); er steht als Satz unter der Wahl und am Block, nicht je Zelle.
> **Live vs. LTS:** Live-Werte (5-Min/Power) sichtbar von aggregierten LTS-Tageswerten unterscheidbar machen — die Frische-Differenz ist ein wiederkehrender Verwechslungs-Punkt.
> **Platzierung:** dezent am Sektions-/Karten-Header oder via A6-Tooltip, nicht pro Zelle.

> **SoT-Baustein `blocks/HerkunftZeile` (A4/A20, 2026-07-26 — Regel folgt gebautem Code):** die
> Kopfzeile „woher kommen diese Zahlen?" über einem Chart, Verteilungsbalken oder String-Vergleich ist
> **eine** Komponente — Zustands-Badge (`ErfassungZustandBadge`, `iconOnly`) + optionaler Titel +
> `bezug`-Label + sichtbarer Erklärsatz. **Nie ein zweites Markup daneben** (Regel 0a): der Text kam
> schon aus einer Quelle (`WertHerkunft`), das Markup nicht — an der dritten Verwendungsstelle wurde
> daraus Drift.
>
> - **Zustands-Vokabular ist geteilt** (`ErfassungZustand`, s. A3): `geschaetzt` = der Wert ist
>   **nach einer Annahme aufgeteilt, nicht gemessen** (z. B. „geschätzt (kWp-Anteil)"), `gerechnet` = Überschuss, Defizit und Direktverbrauch eines
>   Tages mit gebündelten Stunden (N-799) **aus Zählerständen gerechnet** — eigener Zustand seit Fund-Päckchen F (F5, Gernot
>   23.11.2026: eedc schätzt dort nichts), Farbe wie `geschaetzt`, Icon `Calculator`, Label „aus Zählerständen gerechnet“, `weicht_ab` = der Wert ist
>   **unvollständig** und damit systematisch zu niedrig (z. B. ein ausgefallener Wetter-Teilabruf).
>   Die zwei nicht verwechseln — eine gerechnete Zahl ist vollständig, eine unvollständige nicht
>   geschätzt.
> - **Im Anzeige-Kontext bewusst leiser als im Erfassungs-Kontext:** `iconOnly` + Erklärsatz statt
>   voller Pille. In der Monatsabschluss-Erfassung ist „geschätzt" ein Handlungsauftrag, in einer
>   Auswertung nur eine Eigenschaft der Anzeige — ein halb gelber Block wäre dort ein Fehlsignal.
> - **Hinweis zur Datenlage = Symbol am Wert, kein Satz (Gernot 18.12.2026):** auf Cockpit, Komponenten, Auswertungen
>   und Community-Reitern steht ein Hinweis zur Datenlage (ein Wert fehlt, weil die Quelle keine Zeile führt) als Symbol
>   «siehe Daten-Checker» am Wert (`ui/BefundVerweis.tsx`) — **nur dort, wo ein Befund den Fall deckt**, und mit einer
>   Zeile beim Überfahren bzw. Antippen (`SimpleTooltip`, auf Touch: erstes Antippen zeigt die Zeile, zweites springt).
>   Das Symbol mit der Zeile gilt als «beschriftet» im Sinne der Harten Regel Nr. 6 ([HA-PARITAET.md](HA-PARITAET.md)
>   HP-2). Ob das Symbol steht, entscheidet dieselbe Funktion, die den Tag im Befund nennt; die Antwort trägt Code,
>   Schwere und Zeile, der Client rät nicht. **Mehrere Befunde an einer Stelle** (Cockpit → Jahr über dem Vergleich, seit
>   20.12.2026): ein Symbol mit der Anzahl der Befunde daneben, die Farbe des schwersten, beim Überfahren je Befund eine
>   Zeile, ein Sprung (auf den schwersten); die Beschriftung der Summen («Summe unvollständig») steht als Wort davor und
>   kommt aus der Antwort. **Symbol statt Satz:** wo das Symbol steht, steht für denselben Wert kein Erklärsatz zur
>   Datenlage daneben (Cockpit → Monat: kein Grund-Text am Feld mit Symbol; Cockpit → Jahr: kein Satz «… ohne Wert» für
>   einen Monat, an dem ein Feld ein Symbol trägt). Bestehende Erklärsätze zur Datenlage sind Bestand und werden in einem eigenen
>   Vorhaben umgestellt; für alles andere (Herkunft, Aufteilung, gerechnete Werte) gilt weiter: der Erklärsatz steht im
>   Fluss, damit er auf Touch lesbar ist.
> - **Wortlaut kommt aus einer Quelle:** `lib/pvHerkunft.ts` (kWp-Verteilung, Wortlaut-SoT =
>   Daten-Checker) bzw. `lib/prognoseHinweise.ts` (Unvollständigkeit aus den Backend-`hinweise`).
>   Ein `hinweise`-Feld, das keine Sicht rendert, wäre dasselbe Schweigen mit mehr Code.
> - **Ausnahme «nicht pro Zelle» in `WerteTabelle` (N-799, 16.11.2026):** in der Werte-Tabelle darf ein gerechneter Wert
>   das Zeichen `gerechnet` («aus Zählerständen gerechnet», `ErfassungZustandBadge iconOnly`; bis 23.11.2026 `geschaetzt`) **an der Zelle** tragen — die Zeile ist ein Tag, und nur
>   einzelne Tage sind gerechnet (Zähler-Rechnung eines Erfassungs-Stillstands). Der Erklärsatz steht **sichtbar unter der
>   Tabelle** (Tag · Spalten: Satz) mit dem Link «Im Daten-Checker nachlesen» auf den Befund (`befund=<code>`), am Hover der
>   Zelle derselbe Satz. Quelle des Satzes ist die Antwort (`tage-werte`, `stundenpaarung_grund`); der Client rechnet nichts.
>   Die Tagessicht nennt denselben Satz über `HerkunftZeile` mit demselben Link.

**Betroffene Issues:** Daten-Provenance-/Daten-Checker-Linie, Live-vs-LTS-Konsistenz (#135-Folge).

---

### A8 — Hell/Dunkel-Modus (Light/Dark)

> **✅ Umgesetzt mit Fundament-P2 (2026-06-13).** Mechanismus: `ThemeContext` (`light`/`dark`/`system`, localStorage `eedc-theme`, `<html class="dark">`). Entscheid **F5(a):** Serien-/Datenfarben sind in **beiden Modi identisch** (keine aufgehellten Dark-Serienfarben — das wäre ein eigenes späteres Projekt). Dark-Anpassung betrifft nur Text-Kontrast, Chart-Infrastruktur (Achsen/Grid) und Abgrenzung (Border statt Schatten).

**Text-Paarungen (de-facto-Kanon, verbindlich):**

| Light | Dark | Rolle |
|---|---|---|
| `text-gray-900` | `dark:text-white` | Primärtext / Überschriften |
| `text-gray-700` | `dark:text-gray-300` | Fließtext |
| `text-gray-600` | `dark:text-gray-400` | Sekundärtext |
| `text-gray-500` | `dark:text-gray-400` | gedämpfter Text |
| `text-gray-400` | `dark:text-gray-500` | **Muted/Icons/Captions** (im Dark dezent *dunkler*, sonst zu hell auf Dunkelgrund) |
| `bg-white` | `dark:bg-gray-800` | Karten/Flächen |
| `border-gray-200` | `dark:border-gray-700` | Rahmen |

> Die Muted-Zeile (`text-gray-400 → dark:text-gray-500`) ist bewusst „dunkler im Dark Mode": gedämpfter Text/Icons sind auf Dunkelgrund sonst zu präsent. Das ist der dominante Bestand (P2-Sweep über 254 Stellen). Disabled-States (`text-gray-500 dark:text-gray-500`) sind eine bewusste Ausnahme (gewollt geringer Kontrast).
>
> **Dokumentierte Konvention — Kontroll-Icons (R3b E6, Gernot 2026-07-05):** die v4-Kontroll-Icons
> (BlockShell-Kopf: alle auf-/zuklappen, zurücksetzen, ↑↓⤢⌄ · FokusKachel-/Live-Kachel-Fokus-Icons ·
> WerteTabelle-Sortier-/Spalten-Controls) nutzen bewusst `text-gray-400` als Ruhe-Farbe in **beiden**
> Modi mit eigener `hover:`/`dark:hover:`-Aufhellung — das ist Interaktions-Affordanz (ruhig bis zum
> Hover), keine Muted-Text-Rolle; die A8-Paarung gilt dort NICHT. Wächter-seitig eingefroren
> (`check:darkmode-paare`-Allowlist: BlockShell 4 · FokusKachel 1 · WerteTabelle 2 · CockpitLiveV4 1).

**Charts — zwei klar getrennte Mechanismen (Regel Nr. 0):**

1. **Recharts-TEXT** (Tick-Werte, Legende, Pie-Labels) → zentrale `html.dark .recharts-*`-Overrides in `index.css` (Catch-all, greift ohne Pro-Komponenten-Props).
2. **Recharts-STROKES/FILLS** (CartesianGrid, ReferenceLine, PolarGrid, neutrale Balken) → Hook **`useChartTheme()`** (`context/ThemeContext.tsx`), liefert `CHART_ACHSEN.{light|dark}` modusabhängig. **Kein** hartkodiertes `CHART_ACHSEN.light.*` mehr in Komponenten. Für `<CartesianGrid>` ist die Tailwind-Paarung `className="stroke-gray-200 dark:stroke-gray-700"` die gleichwertige zweite Form; **nackt (Recharts-Default `#ccc`) ist verboten** — im Dark Mode steht das Gitter sonst heller als manche Serienlinie vor den Daten (N-570, MartyBr T89667 #384). Wächter: `check:charts` **R4**.

> **`CHART_ACHSEN` führt bewusst KEINEN `border`-Key.** Card-/Tabellen-Rahmen laufen über Tailwind `border` / `dark:border-gray-700` (siehe Text-Paarungen) — ein Muster pro Aufgabe. `CHART_ACHSEN` bleibt auf Recharts-Inline-Styles (`achse`/`grid`/`referenz`, je hell+dunkel) beschränkt; die Modus-Matrix ist `lib/colors.ts:CHART_ACHSEN` (SoT, keine Doc-Tabelle — A2-Pointer-Prinzip).

**Schatten-Kanon:** Light = `shadow-sm` (Tailwind-Default, **kein** eigener boxShadow-Token). Dark = **Border-Abgrenzung** statt Schatten (Schatten ist auf `gray-800` quasi unsichtbar) — **kein `dark:shadow-*`-Ausbau**. Bewusst nur diese eine Stufe.

**Betroffene Issues:** F5 (Dark-Mode-Variante), §3-Inventur (243 `text-gray-400`-Lücken).

---

### A9 — Scroll, Überlauf & Kürzung

> **Überlauf-Affordanz = ScrollSchatten, nicht Scrollbalken (Gernot 2026-07-03).** Jeder Scroll-Container (Tabellen, Leisten, Listen, Modal-/Overlay-Inhalte, Charts in Scroll-Wrappern) zeigt „hier geht's weiter" per Kanten-Fade statt sichtbarer Scroll-Leiste: **SoT `components/ui/ScrollSchatten.tsx`** (overflow-getrieben via ResizeObserver, NICHT breakpoint-gated; `scrollbar-none`; `fadeFrom` = Flächenfarbe der Umgebung, für Karten `from-white dark:from-gray-800`). Roher `overflow-*-auto` mit sichtbarem Balken ist für Neues nicht mehr zulässig. Etabliert: `IASubTabBar` (D5-2 „erkennbarer, nicht auffälliger"), `ZeitStepper`, Table-SoT (A14-1 Stammdaten-Tabellen).
> **Maus-Bedienung ohne Balken = Rad-Umleitung in der SoT (Gernot 2026-07-03):** auf **nur horizontal** scrollenden Containern (`achse='horizontal'`, kein vertikaler Überlauf) leitet `ScrollSchatten` das normale Mausrad auf horizontalen Scroll um — höflich wie Scroll-Chaining (am Anfang/Ende wird das Event durchgereicht, die Seite scrollt weiter). Modifier bleiben nativ: **Shift+Rad = horizontal (Browser-Standard), Strg+Rad = Zoom (nie kapern), Alt/Meta unangetastet**; echte Horizontal-Gesten (Trackpad-`deltaX`) ebenso. Misch-Container (`achse='beide'`) bedient Shift+Rad nativ. Hover-Pfeile im Fade als sichtbare Zusatz-Affordanz: **zurückgestellt**, nur nachrüsten falls Tester weiter stolpern (Long-press/Klick auf den blanken Schatten VERWORFEN — Overlay würde Inhalt-Klicks in der Fade-Zone schlucken, unsichtbares Druckziel).
> **Durchsetzung:** ✅ Wächter **`npm run check:scrollschatten`** (gebaut 2026-07-03, `scripts/check-scrollschatten.mjs` + Vitest-Wrapper): roher `overflow-*-auto` unter `src/v4/**` + geteilten SoT-Komponenten = Fehler; Allowlist mit Treffer-Zahl = dokumentierte Seiten-/Sicht-Scroller (LayoutV4-main, ViewShell, FokusVollbild-Overlay — die Seite selbst behält den nativen Balken).
> **Balken-Optik = eine globale Zentrale (G16-3, Gernot 2026-07-06, abgenommen).** Wo ein nativer Scrollbalken bewusst **bleibt** (Seiten-/Sicht-Scroller der Allowlist, vertikale Tabellen/Dropdowns/Modals ohne ScrollSchatten), trägt er den app-weiten Kanon-Stil aus **`index.css`** (die eine Zentrale, kein Inline-Style, kein JS): schmaler runder Pillen-Thumb (`::-webkit-scrollbar` 10 px, `border-radius:9999px`, `background-clip:padding-box` mit 2-px-Transparent-Rand = schwebend; Firefox `scrollbar-width:thin` + `scrollbar-color`), Thumb gray-300 / dark gray-600 auf **transparenter Spur** (Flächenfarbe scheint durch → dezente „Linie in Hintergrundfarbe"), Hover eine Stufe dunkler. Wirkt automatisch auf **jeden** Scroll-Container beider Achsen — ein SoT, keine Pro-Komponenten-Overrides. `.scrollbar-none` (Klassen-Spezifität) übersteuert weiter, wo ein Balken bewusst versteckt ist (u. a. in `ScrollSchatten` selbst). Die **Seiten-Scrollbar bleibt sichtbar** (Orientierung, D6-1). Ein echter fester „Punkt-auf-Linie"-Thumb bräuchte eine JS-Scrollbar-Lib → bewusst NICHT (Wartung/A11y/Perf); die Pille ist die pur-CSS-Näherung.

> **Scroll-Position bei Navigation (D14-1/D13-13; Scope-Entscheid Gernot 2026-07-03):** Wechsel im **Haupt-Menü und auf der 1. Sub-Ebene** (die gerouteten Ebenen: Achse + `:zeit`/`:sub`/`:typ`/`:kategorie`) öffnet die Sicht **am Seitenanfang** — zentral in der Layout-Shell (`LayoutV4`: `useLayoutEffect` auf `pathname`, main + `[data-sicht-scroll]`), NIE pro Seite. **Tiefere Ebenen bleiben bewusst positionstreu** — an vielen Stellen ist das Bleiben an der Position explizit gewollt: Navigation unterhalb der 1. Sub-Ebene (Block-interne Reiter, Auswahl-Wechsel, Zeit-Navigation via `ZeitStepper`) ist state-getrieben, ändert den `pathname` nicht und darf den Scroll NICHT zurücksetzen (`useScrollErhalt`/`merkeScroll` bleibt unberührt). Wer eine tiefere Ebene neu baut, baut sie ohne Scroll-Reset — nicht als geroutete Ebene, die den zentralen Reset auslöst.

> **Kürzungs-Priorität (verallgemeinert aus der B1-Überlauf-Regel):** Wo Inhalt gekürzt wird (`truncate`), ist definiert, **was geopfert wird — nie der Informationskern**: Zahl vor Einheit (B1), Wert vor Label, Titel-Ende vor Titel-Anfang. `truncate` nie ohne erreichbare Voll-Information: `title`-Attribut als **Desktop-Zugabe** Pflicht; wo die Information auch **mobil** gebraucht wird, zählt `title` NICHT als Lösung (Touch — B1-Linie „kein Hover-Tooltip als Krücke") → dann Layout/Mindestbreite so wählen, dass der Kern passt (B1-Grid-Regel), oder sichtbaren Text behalten (B15 `CsvExportButton`-Prinzip).

**Betroffene Entscheide:** D5-2 (Runde 5), A14-1 + D14-1/D13-13 (Runden 13/14), Regel-Paket 2026-07-03.

---

## Teil B — Komponenten

### B1 — KPI-Karten

> **Layout:** Titel oben · Wert (groß) zentral · Einheit (klein) rechts vom Wert · optional Icon dezent unten/Hintergrund · optional Subtitle/Berechnung-Tooltip.
> **Einheits-Position einheitlich:** entweder rechts vom Wert ODER eigene Zeile darunter — nicht gemischt (#258 P1).
> **Inhalts-Ausrichtung horizontal:** Werte aller Karten einer Reihe auf gleicher Baseline (#258 P2).
> **Icon-Position:** alle Karten einer Sektion gleich, oder konsistent „ohne Icon" (#258 P3).
> **Symbol «siehe Daten-Checker» (A7):** steht in derselben Zeile **neben dem Wert** («—»), die Kachel wird nicht höher; die Zeile beim Überfahren schwebt über der Seite, nicht in der Kachel. `ui/KPICard` nimmt es über `verweis` an. Nicht in einer Kachel mit eigenem `onClick` (zwei Ziele in einer Fläche).
>
> **Überlauf-Regel (#243, 2026-06-17):** Wert + Einheit **einzeilig**. Die **Zahl ist unantastbar** (`flex-shrink-0 whitespace-nowrap`, nie gekürzt/verkleinert); reicht der Platz nicht, kürzt **nur die Einheit** mit `…` (`min-w-0 truncate`) — **kein** Umbruch und **kein** Hover-Tooltip als Krücke (greift auf Touch/mobil nicht, wo das Problem entsteht). Umgesetzt im SoT `ui/KPICard.tsx`.
> **KPI-Grids inhaltsabhängig (#243, 2026-06-17):** Kachel-Raster nutzen **`grid-cols-[repeat(auto-fit,minmax(<min>,1fr))]`** statt fixer `cols-N`-Breakpoints — die Spaltenzahl sinkt stufenlos, sobald eine Kachel zu schmal für „Zahl + Icon + Einheit" würde (keine Engstelle kurz *vor* einem festen Breakpoint, wo Kacheln am schmalsten sind). Mindestbreite so wählen, dass Zahl (bis ~7 Stellen) + Icon inline passen (Vorschau-Skelett: 248 px). Lieber eine Spalte weniger als gequetschte Werte (mobile-first).
>
> **SoT-Komponente** statt der heute parallelen Implementierungen (B9 KPICard-Konsolidierung als Pflicht-Item).

**Vorbedingung:** Konsolidierung der KPICard-Implementierungen (B9 in #243). **Ist-Stand (2026-05-31, verifiziert):** nicht drei, sondern **fünf** echte `KPICard` (`components/ui/`, `components/dashboard/`, `pages/auswertung/` + inline `ROIDashboard.tsx:710` + inline `community/KomponentenTab.tsx`) **plus drei `KpiCard`-Label-Helfer** (EnergieprofilPrognose/-Monat/-Tab) = 8 Definitionen, von 29 Dateien referenziert (Stand 2026-06-11). Die Community-Variante (`community_avg`/`invertColors` Vergleichs-KPI) ist **nicht** in einen reinen Size-Varianten-SoT mergebar und bleibt ggf. eigene Komponente.
**Betroffene Issues:** #243 B9, #247 P1, #258 P1+P2+P3.

---

### B2 — Tabellen + Listen

> **Konkrete Konvention (Fundament-P6, Vorgabe für Slice 3.1 `<WerteTabelle>`):**
> - **Spalten-Header-Casing:** erstes Wort groß, Rest klein (Satz-Stil), keine Versalien; Gewicht `font-medium`, Farbe `text-gray-500 dark:text-gray-400`.
> - **Einheit im Header** in Klammern: Format `Name (Einheit)`, z. B. „Strom (kWh)", „Autarkie (%)" — **nicht** pro Zelle (#237). Genau dieses Klammer-Format überall (runde Klammern — keine `[kWh]`).
> - **Transponierte Tabellen** (Kennzahl je Zeile, gemischte Einheiten — z. B. Bilanz-IST/VM/VJ, Community-Vergleich; R3b S14, 2026-07-05): Einheit genau **einmal je Zeile** — als Einheiten-Subspalte (Bilanz-Trio) **oder** am Zeilen-Label `Kennzahl (Einheit)` (Community-Vergleich), **nie** in jeder Wertzelle.
> - **Sortierung:** Typ-Spalten nach `INVESTITION_TYP_ORDER` (`lib/constants.ts` / `compareTyp`) als SoT; Suffix-Typen über Präfix-Match. **Datums-/Zeitreihen-Default absteigend (aktuell → alt), F10** — Ausnahmen (abschließend): Verlaufs-Charts (chronologisch) inkl. ihrer Tabellen-Ablesung `ChartDatenTabelle` (Paket CT: 1:1-Lesung des Charts) · **WerteTabelle-Zeitreihen-Default aufsteigend** (R3b E1, Gernot 2026-07-05: Lese-Richtung der Analyse-Tabelle, Kommentar an der Komponente) · **T-Konto-Monats-Select kalendarisch Jan→Dez** (R3b E5, Gernot 2026-07-05: Jahres-Kontext, Default-Auswahl bleibt der neueste Monat).
> - **Leerwert:** `—` aus A3.
> - **Zahlen:** rechtsbündig, deutsches Komma + Tausenderpunkt, `%` mit Leerzeichen (C2/C3).
> - **Spalten-Auswahl-Pattern (#292) einheitlich:** Drop-Down mit „Standard wiederherstellen", Anzahl-Badge (gewählt/gesamt), CSV-Button beschriftet „CSV" (nicht „CSV Export"). Heute über mehrere Tabellen gedriftet (fünf belegte Befunde aus #292) → in 3.1 baulich vereinheitlicht.

**Betroffene Issues:** #243 B8, #210, #237, #292.

---

### B3 — Navigation

> **Hauptnav:** Reihenfolge + Inhalte sind in [`KONZEPT-IA-V4.md`](KONZEPT-IA-V4.md) festgelegt (Cockpit / Komponenten / Auswertungen / Community / Einstellungen).
> **Mobile:** Hamburger-Menü mit voller Liste (Standard-Pattern). Bottom-Tab-Bar bewusst nicht in v4.0.0.
> **Sub-Nav:** **Unterstrich + Icons** (`components/layout/SubTabs.tsx`) als Standard. `components/ui/PillTabs.tsx` wird deprecated und in seinen Verwendern migriert (#243 B1, detLAN-Klärung #216) — als Vor-Schritt vor dem v4.0.0-IA-Refactor. **Ist-Stand (aktualisiert 2026-06-11):** PillTabs hat noch **drei** Verbraucher (Auswertung, Aussichten, Community) — DesignPreview nutzt PillTabs nicht mehr (nur Deprecated-Kommentar, Stand 05/2026: vier); EnergieprofilTab nutzt PillTabs **nicht** direkt. Achtung: **kein 1:1-Swap** — `SubTabs` ist route-/`NavLink`-getrieben, `PillTabs` state-getrieben (`onChange`/`activeKey` + `beta`-/`tooltip`-Props, die SubTabs fehlen). **✅ Entschieden (2026-05-31): Sub-Tabs auf echte URL-Routen heben** (zukunftssicher, teilbare Links, passt zur Redirect-Tabelle); die State-Features von PillTabs (beta-Badge, Tooltip) werden auf der route-getriebenen `SubTabs` nachgebaut. B1 ist damit gegen die Redirect-Tabelle isoliert testbar.
> **Sub-Tab-Limit:** maximal 5 Sub-Tabs pro Top-Eintrag. Tab-Inflation (heute 8 in Auswertungen, 5 in Aussichten) wird durch die IA-Aufteilung gelöst und durch diese Regel verhindert.
> **Aktiver Reiter (#243, 2026-06-17):** aktiver Tab/Reiter auf **allen** Nav-Ebenen mit Primary-Tint (`bg-primary-100 text-primary-700` / dark `bg-primary-900/50 text-primary-300`) — **nicht** weiß-auf-hellgrau (im Light-Mode auf der grauen Sub-Leiste unsichtbar). Konsistent Top-Nav + alle zweiten Leisten.
> **Fixe Sub-Leiste außerhalb des Scrollbereichs (#243, 2026-06-17):** die zweite Leiste darf **nicht** `sticky` *innerhalb* des scrollenden Inhalts liegen — der vertikale Scrollbalken schließt sie sonst ein → Zittern in Safari/Firefox (in Chrome unsichtbar). Stattdessen: zweite Leiste fix **außerhalb** des Scroll-Containers, nur der Inhalt darunter scrollt (ab `lg`; darunter scrollt alles als Mobile-Schale mit).
> **Sprungmarken** in langen Seiten (TOC-Pattern). *Offen.*

**Betroffene Issues:** #243 B1+B2, #208, #209, #216.

---

### B4 — Header + Banner

> **Cockpit-Banner:** kompakt, ~88 px, `flex items-center` mit `min-height`, vertikal zentriert (#243 B4).
> **PageHeader:** alle 39 Seiten mit hardcoded `<h1>` auf `<PageHeader>` migrieren (#243 B10). Show/Hide-Default pro Seite definieren: Hide wenn `<h1>`-Text = aktives Tab-Label, sonst Show.
> **Keine dekorativen Icons** vor Selektoren in Top-Bars (#206 P2-Linie, z. B. Calendar-Icon in v3.29.2 entfernt).

**Betroffene Issues:** #243 B4+B10, #196, #206 P2, #244.

---

### B5 — Selektoren

> **Schwebend** auf langen Scroll-Seiten (Sticky `top: 0` mit Backdrop-Blur). Reusable `<FloatingSelector>` (#243 B3) — **existiert noch nicht (zu bauen, 2026-05-31)**, Phase-Zuordnung (Phase-0-Vorarbeit vs. Teil des v4.0.0-Schnitts) offen. **Namensraum-Hinweis:** dieses B5 (Selektoren) ist nicht der Mobile-Tracker B5a–B5e (#243-Sub-Tracker für M1/M2/M3).
> **Single-Anlage-Selektor:** ausblenden wenn ohne Auswahl-Sinn (#243 B12 — Audit).
> Auf schmalen Schirmen gilt dasselbe Sticky-Verhalten — ein Selektor, der oben klebt, darf den Inhalt nicht verdecken.

**Betroffene Issues:** #243 B3+B12, #206 P3, #208 P2+P6.

---

### B6 — Aufklapp-Verhalten (`CollapsibleSection`)

> **Persistenz:** Aufklapp-Status **und Reihenfolge** pro Sektion in LocalStorage (etabliert für Monatsberichte/Energieprofil-Monat — Vorbild laut detLAN #258 P5; Reorder kam gut an). Konsistente Implementierung über alle Verwender. **Drift-Befund (2026-05-31):** `CollapsibleSection` (Key `eedc-collapse-${storageKey}`) und `SortableSection` (Key `${prefix}_section_${title}`) führen je eigene State-Logik — die geforderte Konsistenz ist intern bereits gebrochen.
> **✅ Entschieden (2026-05-31, korrigiert 2026-06-01): EIN Sektions-Persistenz-SoT.** Statt `SortableSection` ersatzlos zu streichen (das war die ältere, mit dem Cap verwechselte Fassung — siehe Korrektur oben), werden Auf/Zu **und** Reihenfolge in **einem** Mechanismus zusammengeführt (`CollapsibleSection` um die Reorder-Fähigkeit erweitert, `SortableSection` darin aufgelöst). Reorder bleibt also als Funktion erhalten, nur ohne Doppel-Logik. **Geltungsbereich:** Cockpit-Zeitsichten ja; Komponenten-Hub fix (IA-V4 Variante C). detLAN (#175) bleibt bedient.
> **Default-Open** pro Sektion definieren (datenreich → standardmäßig offen; sekundär → standardmäßig zu).
> **Auf Mobile** darf eine datenreiche Sektion zugeklappt starten — zugeklappt heißt aufklappbar, nicht abwesend.
> **IA-V4-Block-Modell (SoT):** Im v4-Routenbaum tragen Inhalts-Blöcke das universelle Modell `components/blocks/BlockShell` (einklappen + optional ↑↓-Reihenfolge + Persistenz je Sicht). **Fokus/Vollbild ist EIN geteilter Baustein:** `components/blocks/FokusVollbild` (bildschirmfüllendes Overlay) — konsumiert von `BlockShell` (⤢ je Block) **und** `FokusKachel` (⤢ je Karte für IST-treue Layouts ohne Block-Stack, z. B. Cockpit/Live). **Keine zweite Fokus-Implementierung** (Regel 0a); Komponenten mit eigener Kopfzeile reichen den ⤢ über einen `kopfAktion`-Slot ein (Vorbild `live/EnergieFluss`). Stand 2026-06-22 (A.3). **Schließen: ESC, kein Backdrop** — Regel und Begründung stehen in **B16**.
> **Sub-Block-Disclosure per nativem `<details>` (R3b S9, Gernot 2026-07-05):** die leichtgewichtige dritte Aufklapp-Ebene UNTERHALB eines Blocks (z. B. „Monatsdaten anzeigen (N)" unter einem Chart) — bewusst **ohne Persistenz** (Abgrenzung: `CollapsibleSection` = Sektion-Ebene mit LocalStorage · `BlockShell` = Block-Ebene · `<details>` = Wegwerf-Disclosure im Block). **EIN Stil-Kanon:** `<details className="border-t border-gray-100 dark:border-gray-800 pt-3">` + `<summary className="cursor-pointer text-sm text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white">` + Summary-Formel **„… anzeigen ({N})"** (Varianten „({N} Jahre)"/„({N} Felder)" konform) + Inhalt mit `mt-3`. Wächter: `check:details`.

**Betroffene Issues:** #258 P5, #148.

---

### B7 — Diagramme / Charts

> **Konkrete Spec (Fundament-P6, technische Basis P1/P2 + P3):**
> - **Farb-Mapping:** Serien-Farben **aus `lib/colors.ts`** (`CHART_COLORS`/`COLORS`/Paletten) — nie ad-hoc. Eine Datenrolle = überall dieselbe Farbe (Wächter `check:design`).
> - **Achsen/Grid:** Farben aus `CHART_ACHSEN` über den Hook **`useChartTheme()`** (dark-aware, A8); Tick-Text via zentrale `index.css`-Overrides. Achsen-Beschriftung mit Einheit (C3), `fontSize: 11–12`. Zeitachse Slot-Konvention backward — **Slot `h` trägt `[h-1, h)`**, Beschriftung und Einsortierung ausschließlich über `lib/stundenSlot.ts` (s. u.).
> - **Label-Format (#247 P2):** Wertelabels nur wo nötig, deutsches Zahlformat, `%` mit Leerzeichen; keine doppelten Beschriftungen (Achse **und** Datenlabel).
> - **Legende:** konsistent platziert (oben oder unten je Chart-Typ, innerhalb einer Seite gleich); Recharts-Default-Position akzeptiert, aber nicht pro Chart umspringen.
> - **Tooltip:** **P3-Tooltip-Kanon** (`ChartTooltip`, dunkel, A6) — Wert + Einheit + Zeitpunkt; auf Touch tap-bar.
> - **Chart-Typ pro Datenart:** Verlauf → Linie/Fläche · Zusammensetzung → gestapelt · Vergleich → Balken · Anteil → Donut. Konvention, nicht Seiten-Einzelfall.
> - **Leerzustand:** keine Daten → klare Leer-Darstellung (B8), keine leeren Achsenkreuze.
>
> **SoT-Bausteine + Wächter (D17-6-Slice, 2026-07-09 — Regel folgt gebautem Code):**
> - **Anteil = `ui/AnteilDonut`** (EINE SoT für Anteils-/Verteilungs-Charts): Donut (füllt Breite via %-Radien), KEINE Slice-Labels (Overflow-Quelle), EINE umbruchfähige `ChartLegende`-Legende mit Name + % darunter, „eigene" Scheibe via `SERIE_HERVORHEBUNG` (kein Inline-`#000`), Tooltip via `eedcTooltipProps`. Ersetzt die früheren Hand-Pies (ROI-Typ, Community Speicher/E-Auto). V3-only-IST-Pies folgen mit ihren V3→V4-Paketen (`check:charts`-Allowlist).
> - **Legende = `ChartLegende`** (S1-Bildsprache: Swatch + monochromer Text) — nie roher Recharts-`<Legend>`, nie hand-gebaute Farb-Kästchen (die driften von der echten Serienfarbe, Beleg Community-„Du"-Bar).
> - **Legenden-Toggle = Standard bei Multi-Serie** (Gernot 2026-07-08, gebaut 2026-07-18): jeder Chart mit >1 gleichzeitig sichtbarer Serie (gestapelt ODER nebeneinander, auch Radar) macht die Legenden-Einträge klickbar — Klick/Enter blendet die Serie aus/ein (Recharts `hide`, Eintrag gedimmt, Y-Achse reskaliert auf Sichtbare; löst Größenordnungs-Lesbarkeit, z. B. PV ~20× BKW). **SoT = `hooks/useLegendenToggle`** + `ChartLegende.onItemClick` — keine lokalen `versteckt`-Set-Kopien. Zustand flüchtig (kein localStorage/C4), Reset bei Modus-/Preset-Wechsel (`resetSignal`). Key-Wahl chart-lokal: Default `dataKey`; Name-Key bei doppeltem dataKey (Finanzen Netto Bar+Trend); Paar-Mapping bei bidirektionalen `_pos`/`_neg`-Serien (Butterfly). **Kein** separates Zweit-Control für dieselbe Serie (Konfidenzband-Checkbox wurde dafür entfernt, Regel 0). **Ausnahmen (dokumentiert):** Werteklassen-Legenden (Cell-Färbung EINER Serie: Über/Unter Ø, Regionen, WP-vs-Gas) · `AnteilDonut` (Ausblenden verfälscht die %-Basis; Pie hat kein `hide`) · `WetterWidget` (Einzelfall D18-5) · Einzelserien.
> - **Chart-Daten-Tabelle = `ui/ChartDatenTabelle`** (Paket CT, Gernot 2026-07-18): die Tabellen-Ablesung eines Charts — 1 Zeile je X-Wert, 1 Spalte je Serie (Labels ≡ Legende/Tooltip, Header `Label (Einheit)` nach B2), de-DE-Zellformat, Summenzeile nur für summierbare Einheiten (kWh/km/€ — nie %, kW, ct/kWh), `CsvExportButton` (CSV = Rohwerte max. 4 NK). **Zugang NUR über den Chart-⇄-Tabelle-Umschalter in der `FokusVollbild`-Kopfzeile** (`Block.renderTabelle` bzw. `FokusKachel.tabelle` — kein Kartenkopf-Icon); **nie eine handgeschriebene Zweit-Tabelle je Chart** (Drift-Klasse). Kein Ersatz für kuratierte Sicht-Tabellen (`WerteTabelle` bleibt die reiche Analyse-Sicht). Zeilen in Chart-Reihenfolge = B2-Ausnahme „Verlaufs-Charts (chronologisch)". Piloten vor Flip: Cockpit-Monat-Verlauf · Jahr-Verlauf · Live-Tagesverlauf; Voll-Rollout nach Flip.
> - **Ausnahme «Weg 2» — Umschalter im Blockkopf** (Gernot 12.12.2026, *Auswertungen → Prognose*: «Prognosegüte», «Sonnenbahn und Korrekturprofil», «Quellen-Vergleich», «Stände eines Tages»): wo das Diagramm eine **gepflegte Tabelle** ergänzt, die vorher allein stand, steht der Umschalter «Diagramm | Tabelle» sichtbar im Kopf des Blocks **und** im Fokus/Vollbild (dort, wie in jedem Fokus seit 12.12.2026, ebenfalls «Diagramm | Tabelle»; vorher «Chart | Tabelle»). «Sonnenbahn und Korrekturprofil» ist seit 12.12.2026 ein eigener Block mit eigenem Umschalter und Fokus (Diagramm bzw. Raster; Park-Kennung der Karte bleibt `card:heatmap`, geparkt ⇒ Block verborgen); der Umschalter der Prognosegüte schaltet sie nicht mehr. Ein aus einem Block herausgelöster Block reiht sich in einer gespeicherten Reihenfolge hinter seinen Vorgänger ein (`BlockShell.einreihen`), nicht ans Ende. Die Wahl bleibt je Block gemerkt wie das Auf- und Zuklappen (`BlockShell`, Feld `tabelle` im gespeicherten Zustand; «Zurücksetzen» nimmt sie zurück). Im Fokus steht dieselbe gepflegte Tabelle, **nicht** `ChartDatenTabelle`; Vorgabe ist das Diagramm. Schalter: `Block.umschalter` (`blocks/types.ts`), `render(fokus, ansicht)`. Für alle übrigen Diagramme gilt die Regel vom 18.7.2026 unverändert.
> - **Stunden-Zeitspanne = `lib/stundenSlot.ts`** (PN Rainer 90106, 2026-08-01): die Zeitachse ist **backward** (Slot `h` = `[h-1, h)`) — wer eine Stunde **beschriftet** (`slotZeitspanne`), eine Messreihe mit Slot-Beginn-Stempel **einsortiert** (`slotAusIntervallStart`) oder einen **Zeitpunkt-Marker** setzt (`slotAusZeitpunkt`, Sonnenauf-/-untergang), nimmt diese Stelle. Nie `` `${h}:00–${h+1}:00` `` daneben bauen: genau so trug Cockpit → Live „Wetter heute" eine andere Zeitspanne als Auswertungen → Prognose für **denselben** Punkt, und die IST-Kurve lag dort eine Spalte neben der Prognose. Client-Spiegel von `core/berechnungen/slot_konvention.py`; Regressionstests `lib/stundenSlot.test.ts` + `WetterWidget.test.tsx`. **Bewusst ohne baumweiten Wächter** — die Zuordnung ist an den drei bekannten Stellen gepinnt, eine *vierte* Sicht, die sich das Intervall wieder selbst baut, fängt heute kein Skript.
>   - **Unterhalb der Stunde gilt diese Regel NICHT — sie ist dort nicht entschieden** (Nebenfund **N-44**, 2026-08-02). Der Live-Butterfly beschriftet seine 10-Minuten-Punkte mit dem **Beginn** des Intervalls (`components/live/TagesverlaufChart.tsx:208`, „10:30 Uhr" = `[10:30, 10:40)`), der Block „Wetter heute" direkt darüber seit dem 01.08. mit dem **Ende**. Für sich ist beides vertretbar — ein Leistungspunkt darf seine Uhrzeit tragen —, nebeneinander gelesen ist es dieselbe Uneinigkeit eine Ebene feiner. **Wer das entscheidet, entscheidet es für alle Sub-Stunden-Raster** (Live-Kurve, Snapshot-Tabelle, Energieprofil-Tag, Fokus-Tabelle und die CSV-Spalte „Zeit") — deshalb nicht nebenbei in einem Bug-Auftrag. Bis dahin: **keine neue Sub-Stunden-Beschriftung erfinden**, sondern der jeweils benachbarten Sicht folgen und den Fund hier vermerken.
> - **Wächter:** `check:charts` (**statisch**, app-weit: R1 Pie-SoT-Pflicht · R2 keine rohe `<Legend>`) + `check:chart-audit` (**Laufzeit/Chromium**: Label-Overflow · Legende-Pflicht bei >1 *gerenderter* Serie — fängt `.map()`-Serien, die statisch unsichtbar sind · **L3 Toggle-Pflicht**: Multi-Serien-Legende muss klickbar sein, `role="button"` aus `ChartLegende.onItemClick`). Einzelserien (per-Instanz-gefärbt, z. B. WP-Saison) sind bewusst legende-frei.

**Betroffene Issues:** #247 P2; eedc ist chart-dicht, bislang ungeregelt. D17-4/-6 (detLAN-Triage 2026-06-24).

---

### B8 — Leer- / Lade- / Fehler-Zustände

> **Laden:** Skeleton-Platzhalter in Karten-/Chart-/Tabellen-Form (kein Layout-Sprung beim Nachladen), kein nackter Vollseiten-Spinner.
> **Leer (echte Datenlücke):** erklärender Leerzustand mit **CTA** („Noch keine Daten — jetzt einrichten/importieren"), nicht nur `—`. Abgrenzung: A3 ist *wert*-level, B8 ist *sektions-/seiten*-level.
> **Strukturell N/A:** Sektion ausblenden statt leer zeigen (Komponente nicht vorhanden), vgl. A3 + IA-V4-Tab-Filter.
> **Fehler:** einheitlicher Fehlerzustand (was ist schief, was tun) statt stiller Leere oder roher Exception; Retry-Affordance wo sinnvoll.
>
> **SoT-Bausteine (R3b S15-Slice, 2026-07-05 — Regel folgt gebautem Code):**
> - **Laden = Skeleton-SoT:** `ui/Skeleton` (Primitive + `KpiStripSkeleton`/`ChartSkeleton`/`TabellenSkeleton` in Zielform) und `blocks/BlockStackSkeleton` (BlockShell-Maße: 44-px-Köpfe, `rounded-xl`, `space-y-3`; optional Pillen-Zeile für Tab-Platzhalter). Der IST-Ladetext („Lade Monat…") wandert als **sr-only/aria-label** an den Skeleton (Screenreader-Parität). Generisch 1-offen+n-zu, wo die Ziel-Blockzahl datenabhängig ist; exakte Blockzahl nur wo deterministisch. **Erst-Load-Guards nicht anfassen:** Skeleton ersetzt NUR den Erst-Load-Zweig, Folge-Loads aktualisieren in-place ohne Zustands-Flackern (detLAN T2/D7-2/D7-6/D12-1).
> - **LoadingSpinner-Abgrenzung (bleibt legitim):** (a) Suspense-/Chunk-Fallbacks in Modals/Overlays mit fixiertem Rahmen (Code-Split ≠ Datenladen), (b) Klein-Widgets/Inline-Slots unterhalb einer Karten-Größe, (c) Button-interne Ladezustände (`ui/Button` `loading`) — überall dort, wo die Sicht-Struktur (Header/Rail/Tabs) steht und kein ganzer Karten-/Tabellen-/Block-Bereich ersetzt wird.
> - **Fehler = `ui/FehlerZustand`:** dünner Wrapper über `Alert type="error"` + optionaler Retry-Knopf („Erneut versuchen"). IST-Fehlertext unverändert durchreichen; **Retry nur anbieten, wenn der Refetch wirklich greift** (kein Fassade-Knopf); layout-neutral — die Seiten-/Sektions-Shell stellt der Aufrufer.
> - **Leer = `v4/OnboardingLeer`** (auf `ui/EmptyState`): Klasse **(a)** „Anlage fehlt" → `AnlageLeer` (CTA Einstellungen→Stammdaten) · Klasse **(b)** „Daten fehlen komplett" → `DatenLeer` (CTA Einstellungen→Daten) bzw. Komponenten-CTA. Klasse **(c)** — Blätter-Lücken beim Zeitraum-Navigieren („Keine Daten für diesen Tag", Sektions-Hinweise ohne sinnvollen CTA) — bleibt bewusst die **kleine graue Card** (großes Panel = genau der Layout-Sprung, den T2/D12-1 eliminiert haben).
> - **Ausnahmen (dokumentiert, Wächter-Allowlist):** `EinstellungenModalHost`-Suspense-Fallback · CockpitLiveV4-Hand-Spinner/-Fehlerbanner/-Leerkarten (S11-IST-Ausnahme bis Flip).
> **Wächter:** `check:b8` (Freeze-Zähler `<LoadingSpinner` · `animate-spin` · Fehlertext-Zeilen `text-red-500`+`{…}`-Slot · nackte Leer-Cards; Allowlist mit exakter Treffer-Zahl, blockt in beide Richtungen).

**Betroffene Issues:** #243 B8-Norm; umgesetzt für v4 in der R3b-S15-Slice (2026-07-05, `VERIFIKATION-S15.md`).

---

### B15 — Buttons + Formulare

> **SoT-Komponente:** `components/ui/Button.tsx` — **Pflicht**, keine Ad-hoc-`<button>` mit eigenem Styling (Regel 0). #209 P6-Entscheid (Maintainer 2026-06-13).
> **Stil-Entscheid (#209 P6):**
> - **Eine gefüllte Primär-CTA** pro Bereich (`variant="primary"`; Section-Themen-Farbe als dokumentierte Ausnahme erlaubt, z. B. Community-Orange).
> - **Sekundär-/Tertiär-Aktionen flach** (`variant="ghost"`) — nicht gefüllt-grau; ruhigeres Bild, die CTA hebt sich ab.
> - **Destruktive Bestätigung** `variant="danger"` (gefüllt rot) für die eigentliche Lösch-Aktion.
> - **Icon-only erlaubt** für etablierte Aktionen (Schließen, Löschen, Bearbeiten): `size="icon"` (quadratisch, Touch-Target ≥ 44 px) + **Pflicht** `title`/`aria-label`.
> - **Größen:** `sm`/`md`/`lg`/`icon`. Loading-State über `loading`-Prop (eingebauter Spinner), nicht per Hand.
> **Formulare:** Inputs/Selects/Checkboxen über die `.input`/`.label`-Klassen (`index.css`) bzw. die vorhandenen Form-Bausteine — Radius `control` (`rounded-lg`), dunkel-Paarungen aus A8. Keine rohen `<input>` mit eigenem Styling.
> **Kontroll-Höhen-SoT (D14-5, 2026-07-03 · dritte Klasse R3b S5, 2026-07-05):** EINE Höhe je Kontroll-Klasse — **Formular-Kontrollen** (`ui/Input`, `ui/Select`, `ui/DatumFeld`, `.input` im Formular-Kontext) `min-h-[42px]`; **Buttons** `min-h-[36px]` im Button-Basis-Stil (die Größen `sm`/`md`/`lg` variieren nur Padding/Text, nie die Mindesthöhe); **Filter-/Toolbar-Leisten-Kontrollen** (Chips, Toggle-Pillen, Segment-Controls, Leisten-`<input>`/`<select>`) `h-8` = 32 px über die Konstante **`STEUER_H`** (`lib/komponentenStyle.ts`; detLAN #27 P2, Gernot 2026-06-28). Abgrenzung: 42 px gilt für Eingabefelder in Formularen/Wizards, 32 px für Bedien-Elemente einer kompakten Filter-/Toolbar-Zeile (dort brauchen `.input`-Felder `py-0`, Pillen `inline-flex items-center`). Keine lokalen `h-*`/`py-*`-Improvisationen an Kontrollen.
> **Segment-Umschalter = `ui/SegmentControl`** (R3b S4, 2026-07-05): zusammenhängende Optionsgruppe (Monat|Jahr, Erzeugung|Verbrauch, Diagramm|Tabelle, Kurzfristig|Langfristig …) über die SoT — Höhe `STEUER_H`, `aria-pressed` je Option, Aktiv-Stil gefülltes `bg-primary-600 text-white`. Der Primary-**Tint** (`bg-primary-100 …`) bleibt Navigations-Tabs vorbehalten (B3 „Aktiver Reiter"); scrollbare Pill-/Tab-Selektoren mit Badges (z. B. Komponenten-Geräteselektor, 44-px-Touch-Target) sind B3-Territorium, kein SegmentControl. Ein `value` ohne passende Option ist erlaubt (Shortcut-Paare wie Heute|Morgen: nichts aktiv).
> **Schalter = `ui/Switch`** (R3b S3, 2026-07-05; Seed c): EIN Toggle-Switch-SoT (`role="switch"`, h-6/w-11, Bahn `bg-primary-600`/`bg-gray-300 dark:bg-gray-600`). Dokumentierte Eigenschaft: der Knauf bleibt in beiden Modi `bg-white` (Kontrastträger auf der gefüllten Bahn — bewusst ohne `dark:`-Zwilling, A8-Kontrast-Ausnahme im Bauteil kommentiert).
> **Reload in v4-Sicht-Köpfen = `v4/ReloadButton`** (R3b S1, 2026-07-05): EIN geteilter „Aktualisieren"-Baustein auf `ui/Button` ghost+sm+`loading` — keine handgebauten Reload-Chips mit Hand-Spinner.
> **Button-Kontext-Regel mobil (D13-10 Variante A + D14-18):** Export-/Aktions-Buttons mit Wort-Charakter (CSV/PDF) über den SoT `ui/CsvExportButton`: **immer Icon + Wort** (`≥1024` „CSV-Export", darunter „CSV") — das Wort fällt NIE weg (natives `title` ist auf Touch unsichtbar, Tap-Tooltip kollidiert mit der Aktion); wird es eng, fallen **Icons** weg, nie der Text (Button-SoT: vorangestellte Icons `max-sm:hidden`). Header-Kontext (Icon-only im Control-Cluster `↑↓⤢⌄`) nur für Blöcke mit prominenter Primär-Aktion — im Zweifel Toolbar-Kontext.
> **Datums-Eingabe = `ui/DatumFeld`/`DatumPicker`** (Runde 14: Ausweitung auf Einstellungen-Formulare, Wächter-Scope erweitert): kein rohes `<input type="date">` mit eigenem Styling.

**Betroffene Issues:** #209 P6, Inventur (~18 % Ad-hoc-Buttons, v. a. CommunityShare); D13-10/D14-5/D14-18 (Tester-Runden 13/14, Regel-Paket 2026-07-03).

---

### B16 — Modals + Wizards

> **Ein Dialog-Muster:** `components/ui/Modal.tsx` als SoT (Overlay `z-50`, zentriert, `bg-white dark:bg-gray-800`, `rounded-xl`, Schließen-`✕` oben rechts als Icon-Button B15). Kein zweites Dialog-Layout.
> **Schließen/Abbrechen-Konvention (präzisiert D19-6, Gernot 2026-07-17):** `✕` oben rechts **und** unten **rechtsgebündelt** `[„Abbrechen" (secondary)][Primär-Aktion]` — Abbrechen immer `secondary` (nicht ghost) und DIREKT links neben der Primär-Aktion. ESC + Backdrop-Klick schließen (außer bei ungespeicherten Eingaben). (Frühere Fassung „ghost unten links" war vom gebauten Teil-D-Bestand überholt.)
> **Der Dialog sagt Hilfsmitteln, dass er einer ist (2026-08-28):** `ui/Modal.tsx` trägt `role="dialog"`, `aria-modal="true"` und `aria-labelledby` auf seinen Titel — die `id` kommt aus `useId()`, nie aus einem eigenen Zähler: es stehen Dialoge gleichzeitig im Baum (Wizard-Modal + Rückfrage in `v4/EinstellungenModalHost`). Beim Öffnen bekommt der **Dialog selbst** den Fokus, nicht sein erstes Bedienelement — welches das ist, entscheidet der Inhalt, und in den Lösch-Dialogen wäre es die zerstörende Aktion. Beim Schließen geht der Fokus an das auslösende Element zurück, sofern es noch existiert. **Bewusst kein Fokusfang:** er wäre die einzige Zusicherung des Musters ohne Beleg — jsdom bewegt den Fokus bei `Tab` nicht (gemessen 28.08.), eine Vitest-Probe dafür wäre keine. Nachrüstbar; die Attribute sind seine Voraussetzung, nicht umgekehrt. Probe: `components/ui/Modal.test.tsx` (bis dahin hatte der SoT-Dialog von 28 Instanzen keine).

> **ESC hat einen Nachrang (2026-08-28):** Zuhörer auf `document` laufen in der Reihenfolge ihrer **Registrierung** — ein später geöffnetes Overlay läuft also NACH einem früheren, nicht davor. Wer die Taste verbraucht, meldet das mit `e.preventDefault()` (`ui/Modal`, `ui/DatumPicker`, `infothek/DateiLightbox`); wer darunter liegt, entscheidet **einen Makrotask später** (`setTimeout(…, 0)`) und lässt eine gemeldete Taste liegen (`blocks/FokusVollbild`). ⛔ **Kein `queueMicrotask`** — am 28.08. an der Box gemessen: Chrome fährt nach **jedem** Zuhörer einen Microtask-Checkpoint, ein Microtask sieht das `preventDefault` des nächsten Zuhörers also nicht; jsdom tut das nicht, die Vitest-Probe war grün, während die Anwendung Picker und Vollbild gemeinsam schloss. **Eine jsdom-Probe kann diese Reihenfolge nicht beweisen** — der Beleg ist der Lauf an der Dev-Box. **Ohne diese Regel nimmt ein ESC in Cockpit/Tag und /Monat den DatumPicker der Vollbild-Kopfzeile UND das Vollbild auf einmal.** Wer ein neues Overlay mit ESC baut, ordnet es hier ein.
>
> ⚑ **Die Regel gilt für jede verbrauchte Taste, nicht nur ESC** — und nur für die, die auch **wirkt**: `infothek/DateiLightbox` meldet ESC sowie ihre Blätter-Pfeile, am ersten bzw. letzten Bild aber **nicht** den dort wirkungslosen Pfeil; eine Taste zu sperren, ohne etwas zu tun, nimmt sie einem anderen Overlay umsonst. Die Lightbox war der vierte ESC-Verbraucher und meldete als einzige nichts. **Erreichbar war das nie** (sie lebt allein in `pages/InfothekTeile.tsx`, ohne `BlockShell`/`FokusKachel`, und kann mit dem Formular-Modal derselben Seite nicht gleichzeitig offen sein) — angeglichen wurde sie am 28.08. trotzdem, **statt es an „beim nächsten Anfassen der Infothek" zu hängen** (Gernot): *ein Trigger, der ein Ereignis braucht, das niemand plant, feuert nie.* Probe: `components/infothek/DateiLightbox.test.tsx` (bis dahin hatte die Fläche keine).

> **Fokus/Vollbild schließt mit ESC — einen Backdrop hat es nicht (2026-08-28):** `blocks/FokusVollbild` (SoT-Verweis oben im Block-Modell) ist deckend; es gibt kein Daneben, auf das man klicken könnte, die Backdrop-Hälfte der Konvention ist dort gegenstandslos. Es trägt bewusst **kein** `role="dialog"`: ohne Fokusverwaltung wäre `aria-modal` auf einem Portal-Overlay die Behauptung, es sei gelöst. Der Zuhörer hängt am Mount, nicht an einem `isOpen` — die Komponente ist entweder gerendert oder nicht da (Muster wie `infothek/DateiLightbox`).

> **Ein Wizard-Layout:** Schritt-Indikator oben, Inhalt mittig, „Zurück"(ghost)/„Weiter"(primary) unten; mobil scrollbarer Inhalt mit fixierter Button-Leiste (#213 P5 belegte zwei abweichende Wizard-Layouts → ein Muster). **Bauliche** Vereinheitlichung der bestehenden Wizards = eigener Punkt nach dem v4-Flip (nicht Fundament); die **Regel** gilt ab sofort für Neues.

**Betroffene Issues:** #213 P5.

---

### B17 — Badges + Status-Indikatoren + Alerts

> **Status-Achse (F3):** ok / warnung / kritisch / info — Farben aus `STATUS_COLORS` (`lib/colors.ts`), Icons aus **`STATUS_ICONS`** (`lib/komponentenStyle.ts`) als EINE Quelle:
>
> | Status | Farbe (`STATUS_COLORS`) | Icon (`STATUS_ICONS`) |
> |---|---|---|
> | ok | `#22c55e` grün | `CheckCircle` |
> | warnung | `#eab308` gelb | `AlertTriangle` |
> | kritisch | `#ef4444` rot | `XCircle` |
> | info | `#3b82f6` blau | `Info` |
>
> **Badges/Chips/Pills** (QuelleBadge, „ohne Statistik", beta …): Form `rounded-full` oder `rounded-lg`(control), `text-xs`, dezente Tönung (`bg-{c}-50 dark:bg-{c}-900/20` + `text-{c}-700 dark:text-{c}-300`); Casing wie Fließtext (kein ALL-CAPS).
> **Schwere eines Befunds → Farbe (seit 20.12.2026 eine Zuordnung):** `BEFUND_SCHWERE_TEXT_CLASS` (`lib/colors.ts`) — Fehler rot, Warnung amber, Info blau, ok grün; ihr folgen die Status-Fußzeile des Daten-Checkers (`SEVERITY_CONFIG`) und das Symbol «siehe Daten-Checker» (bis dahin las das Symbol `STATUS_TEXT_CLASS` und zeigte eine Warnung gelb statt amber wie die Fußzeile). `STATUS_TEXT_CLASS` bleibt die Status-Achse der übrigen Leser.
> **Symbol «siehe Daten-Checker»:** Farbe nach der Schwere des Befunds (`BEFUND_SCHWERE_TEXT_CLASS`); Zeichen `ListChecks` wie die Status-Fußzeile (A5). Neben einem Zustands-Badge (`ErfassungZustandBadge`) steht es nicht an dessen Stelle.
> **Alerts/Hinweis-Boxen:** Typ = Status-Achse; Icon-Satz fix aus `STATUS_ICONS`, kein Ad-hoc-Icon je Alert. Daten-Checker, Badges und Alerts konsumieren dieselbe Quelle.

**Betroffene Issues:** F3 (Status-Achse), #247 P1 (Icon-Zurückhaltung).

---

### B18 — PDF-Berichte

> **Template-SoT:** `services/pdf/templates/base.html` + `static/styles.css`/`print.css` (WeasyPrint, seit #121→#303). Jahresbericht/Infothek/Selftest erben per `{% extends %}`. Marken-Schreibung „eedc" (P5-Sweep). Komponenten-Reihenfolge kanonisch (`sort_investitionen_nach_typ`, P4).
> **Offener Folge-Punkt (nicht Fundament):** `anlagendokumentation.html` + `finanzbericht.html` sind Standalone-Dokumente mit eigenem Inline-CSS, die **nicht** von `base.html` erben (visuell angeglichen, aber latentes Drift-Risiko nach §9-Klasse 7). Angleichung als kleiner dokumentierter Folge-Punkt einplanen.

**Betroffene Issues:** #121, #303.

---

## Teil C — Layout + Texte

### C1 — Spacing-Standards

> **Spacing/Radius/Schatten (Doc-Norm, Fundament-P6).** Heimat = Bestands-Tailwind-Klassen, **kein** `design-tokens.ts`, **kein** `lib/spacing.ts`. Eigene Klassen (`p-card` …) nur bei echtem E3-Bedarf.

| Token | Wert | Bestands-Klasse | Einsatz |
|---|---|---|---|
| `card-sm` | 16 px | `p-4` | kompakte Karten |
| `card` | 24 px | `p-6` | Standard-Card-Padding |
| `card-lg` | 32 px | `p-8` | große Karten |
| `section` | 24 px | `space-y-6` | Abstand zwischen Seiten-Sektionen |
| `grid-sm` | 12 px | `gap-3` | KPI-Grid mobil |
| `grid` | 16 px | `gap-4` | KPI-Grid ab `sm` |

> **Radius:** `card` = 12 px (`rounded-xl`) für Karten/Icon-Chips · `control` = 8 px (`rounded-lg`) für Buttons/Inputs/Badges/Tooltips.
> **Zeit-Nav-Kompakt-Radius (R3b S10, dokumentierte Konvention, 2026-07-05):** die **Zeit-Navigations-Familie** (ZeitStepper-Pfeile/Titel, Zeitraum-Schnellwahl-Chips der Werkbank, `SegmentControl radius="md"`) nutzt bewusst **`rounded-md` (6 px)** statt `control` — kompakte, dichte Bedien-Leisten; kein Drift, sondern Familien-Merkmal.
> **Live-IST-Optik (R3b S11, dokumentierte A.3-IST-Ausnahme BIS FLIP, 2026-07-05):** `CockpitLiveV4`-Kacheln + `FokusKachel` tragen die V3-Live-Dashboard-Optik (`rounded-lg` + nacktes `shadow`, Kompakt-`p-3`) — Prinzip „IST-Layout in v4-Shell, kein Neubau". **Flip-Merker:** Angleichung an den Karten-Kanon (`rounded-xl` + `shadow-sm`) wird am v4.0.0-Flip gebündelt (wie der Netzbezug-Farbwechsel, R6 §6-Umfeld).
> **Schatten:** Light = `shadow-sm` (Tailwind-Default, **kein** eigener boxShadow-Token). Dark = **Border-Abgrenzung** statt Schatten — **kein `dark:shadow-*`-Ausbau** (s. A8). Bewusst nur diese eine Stufe.

**Betroffene Issues:** #243 B6, #209 P5.

---

### C2 — Schreibweisen + Zahlen-Format

> **Marken-Schreibung:** „eedc" lower-case in Anwendertexten (etabliert v3.29.2). „EEDC" nur in Code-Identifiern (`EEDC_Prognose`-Formel, Env-Vars). Marken-Style-Guide folgt.
> **`%`-Zeichen:** mit Leerzeichen vor `%` (deutsche Konvention, z. B. „84,2 %") (#258 P6 — Drift heute).
> **Datums-Format:** TT.MM.JJJJ in Listen; „Mai 2026" in Headern.
> **Zahlen-Format:** deutsches Komma, Tausender-Punkt.
> **Display-Token `—`** als einheitliches Leerwert-Zeichen (etabliert v3.29.1).
> **Region-/Bundesland-Schreibweise (#336):** **voller Name als Default** (SoT: `REGION_NAMEN` in `lib/constants.ts`), bei Platzmangel auf die verfügbare Breite mit „…" gekürzt (= Überlauf-Regel der KPICard, kein Umbruch, kein Abschneiden der Zahl). **Nur in sehr engen Kontexten** (z. B. Chart-Achsenbeschriftungen) das **ISO-3166-2-Kürzel** (SH, BW, NW …) statt Klarname, plus definierte Sonderfälle (**XX = Ausland**, AT/CH). **Keine erfundene Abkürzungstabelle** (Altlast `BUNDESLAENDER.kurzname` in `RegionalTab.tsx` mit „SchlHol"/„MeckPom" wird beim Community-Umbau ersatzlos aufgelöst). Begründung: ISO ist als 2-stelliger Code für Anzeige zu kryptisch („NW" statt „NRW"), als Engfall-Kürzel aber korrekt; juristische Abkürzungslisten (C.H. Beck) sind stilistisch uneinheitlich.

> **Ein Sachverhalt, ein Begriff — die Geldzeile heißt wie die Energiezeile** (06.09.2026):
> Für den dritten Weg der Netzpunkt-Bilanz gilt durchgängig **„Abgabe an Dritte"** — in der
> Energiebilanz, im T-Konto, im ROI, im PDF und im Handbuch. **Nicht** „Stromverkauf" (zu eng:
> Allgemeinstrom wird umgelegt, an Nachbarn wird auch unentgeltlich abgegeben) und **nicht**
> „Mieterstrom" (deutscher Rechtsbegriff, scheitert am DACH-Maßstab). Begründung: Regel 0 —
> wer im T-Konto ein Wort sucht, das er in der Bilanz nie gesehen hat, findet es nicht.
> ⚑ Der **Schlüssel** darf abweichen, wenn Umbenennen Bestand migrieren hieße
> (`einspeise_erloes_euro` bleibt): Schlüssel ist Code, der Anzeigename kommt aus der Kategorie.

**Betroffene Issues:** #243 B7, #258 P6, #336.

---

### C3 — Einheiten & Präzision

> **Einheit immer präsent:** kein nackter Zahlenwert ohne Einheit; im Tabellen-Header (siehe B2), nicht pro Zelle.
> **Größen-Umschaltung:** kWh ↔ MWh (bzw. W ↔ kW) ab definierter Schwelle einheitlich, nicht gemischt in derselben Sicht — **über die `formatEnergie`-/`formatLeistung`-SoT (`lib/einheiten.ts`), keine unbedingte Hand-Umrechnung** (R3b S17); zusammengehörige KPIs einer Sicht über `referenzKwh` an EINE Skala koppeln.
> **Nachkommastellen pro Größe:** kWh 1 · € 2 · **% 1 (fest, R3b S19 — war „Vorschlag")** — pro Größenart fix, nicht ad-hoc. **Dokumentierte Ganzzahl-%-Ausnahmen (0 NK):** Perzentile/Ranking-Positionen („Top X %") · Abdeckungs-/Fortschrittsgrade (n-von-m: Monats-Abdeckung, Achievements) · Chart-Achsen-Ticks + kompakte Chart-Datenlabels · Prognose-Fehlermaße (MAPE/MBE) · grobe Community-Ø-Anteile · **PR-%-Darstellungen** (etablierte Ganzzahl-Konvention; per R2 ist PR eigentlich Effizienz-Größe, dimensionslos 2 NK — die %-Form ist dokumentierter Altbestand). **Sonderfall Degradation: 2 NK** (typisch 0,3–0,5 %/Jahr). JAZ/COP/PR-Kennzahl: 2 NK via `formatEffizienz`.
> **CSV-Präzision (R3b S20):** Rundung VOR dem Export — **max. 4 NK** (kappt Float-Artefakte wie „0,30000000000000004"), bewusst NICHT die Anzeige-NK (CSV bleibt maschinenlesbar präziser als die Tabelle); umgesetzt im CSV-SoT `lib/werte/csv.ts`.
> **`%` mit Leerzeichen** („84,2 %", aus C2), deutsches Komma + Tausender-Punkt.
> **kW ≠ kWh:** Leistung vs. Energie nie vermischen (#200-Linie) — die Einheit folgt der Größe.
> **Zeitwerte nie dezimal (Gernot 28.10.2026, Lab rc13):** eine Dauer steht als **«2 h 36 min» / «45 min»** — nie «2,6 h», nie «2h 36m», auch kein sekundengenauer Countdown. SoT `lib/einheiten.ts`: `fmtDauer` (Sekunden) und `fmtStundenDauer` (Stunden, z. B. «Betrieb heute», Betriebsstunden am Tag, Ø Laufzeit je Start, Sonnenstunden); keine lokalen Zeit-Formatierer. **Summen über viele Tage** (Betriebsstunden im Monat/Lebensdauer, Sonnenstunden im Monat) in **ganzen h** (0 NK). Tabellen-Spalten in `h` (WerteTabelle, Tag-Tabelle) zeigen ganze Stunden; eine Dauer-Darstellung in Tabellenzellen (Sortierung, CSV-Rohwert) ist offen und gehört zum Spalten-Päckchen.

**Betroffene Issues:** #237 (Einheiten-Header), #200 (kW/kWh), #258 P6 (%-Drift).

---

### C4 — Persistenz-Konvention (localStorage)

> **Namensschema:** `eedc-<bereich>[:<sicht/zweck>]` mit **Bindestrich** — etabliert: `eedc-theme` (ThemeContext), `eedc-bloecke:<sichtKey>` (`BlockShell`). Keine Streu-Keys ohne `eedc-`-Präfix, kein Unterstrich-Stil (Altlast `eedc_community_reset_dismissed` wird bei Gelegenheit migriert, kein Sofort-Umbau).
> **Persistenz nur über SoT:** Klapp-Zustand + Reihenfolge ausschließlich über den Block-Persistenz-SoT (`BlockShell`, Präfix `eedc-bloecke:`) — keine parallele Key-Logik pro Sicht (Einstellbarkeits-Cap-Neu-Entscheidung 2026-06-01: EIN Persistenz-SoT für Auf/Zu **und** Reihenfolge). Neue Merken-Features (Runde-14-Muster) hängen sich an bestehende SoT-Mechanik, statt eigene Keys zu erfinden.
> **Durchsetzung:** ✅ Wächter **`npm run check:persistenz`** (gebaut 2026-07-03, `scripts/check-persistenz.mjs` + Vitest-Wrapper): Freeze-Gate — der localStorage-Bestand ist pro Datei eingefroren, jede neue Datei/jeder Zuwachs außerhalb der SoT-Module schlägt an; bewusste Ausnahme = BESTAND-Eintrag (dokumentierte Freigabe).

**Betroffene Entscheide:** Einstellbarkeits-Cap (2026-06-01), Runde-14-Merken-Features, Regel-Paket 2026-07-03.

---

## Teil D — Formulare & Wizards

> **SoT für ALLE V4-Formulare + Assistenten** (abgenommen Gernot 2026-07-08). Inventur + Detail-Begründung: internes `docs/drafts/archive/flip-v4/KONZEPT-FORMULARE-V4.md` (nach dem v4.0.0-Flip archiviert — die Regeln leben hier weiter). Gilt für neue V4-Formulare **und** die slice-weise Umstellung der V3-Formulare/-Wizards (Auslöser u. a. R17: D17-7/-8/-10, R17-4/-8). Prinzip: SoT + Struktur vereinheitlichen, **kein Redesign der Inhalte**.

### D1 — Control-Katalog + Entscheidungs-Matrix (welches Control wofür)

| Datenlage | Control (SoT) | Regel |
|---|---|---|
| Kurztext | `ui/Input` | Placeholder nie als Label |
| Langtext | `ui/Textarea` | feste `rows`, optional Zeichen-Zähler |
| Zahl | `ui/Input`(number) + Einheit | `min/max/step`; **de-DE-Eingabe mit Komma `1,5`**; Einheit im Label |
| Datum | `ui/DatumFeld` | nie native `type=date`; min/max klemmen |
| Ja/Nein | `ui/Switch` | genau An/Aus |
| Auswahl 2–5 | `SegmentControl` / `RadioGroup` | Segment=kompakt · Radio=Liste mit Beschreibung |
| Auswahl >5 | `ui/Select` + `optgroup` | Label-Map, kein Roh-Enum |
| Mehrfach | `Checkbox`-Gruppe | nur bei N-aus-viele |
| Berechnet | Display (kein Input) | read-only |

**Feld-Anatomie:** Label · **Pflicht-Marker `*`** · optional Einheit · Hint unter dem Feld · Fehler rot unter dem Feld · optional Hilfe-Tooltip (`FormelTooltip`) · einheitlicher Disabled/Read-only-Stil · a11y-verknüpft · Enter = Absenden.

### D2 — Mechanik / SoT

- **M1** nur SoT-Controls, keine rohen `<input>/<select>/<textarea>/<label>`. **M2** Datum immer `DatumFeld`. **M3** Kontroll-Höhen B15 (42/36 px), Feld+Button gleich hoch/zentriert. **M4** Feld-Anatomie (s. D1). **M5** Farben nur `lib/colors`, Hinweisboxen als SoT. **M6** Dirty/Validate/`onSave` (wie `FormBlock`), Buttons = `Button`-SoT. **M7** EIN Upload-SoT (persistente Thumbs). **M8** Lade-/Speicher-Zustände: `Skeleton`/`Button`-`loading`/`FehlerZustand` (B8). **M9** destruktive Aktionen → `DestructiveActionDialog`. **M10** Aktions-Button-Kanon (Speichern/Abbrechen/Weiter/Zurück).

### D3 — Struktur / UX

- **S1** thematische `FormSection`-Gruppen (einheitliches Shading) statt loser `<h3>`. **S2** optionale/Experten-Felder in aufklappbaren „Erweitert"-Gruppen (Standard eingeklappt). **S3** Pflichtfelder markieren (`*`), Kern-Pflicht nie in „Erweitert". **S4** Desktop mehrspaltig / mobil 1-spaltig, keine Gliederungs-Einrückung. **Dichte Feld-Raster** (viele kurze Zahlenfelder, z. B. Investitions-Monatsdaten): **max 3 Spalten** + `Input denseRow` (CSS-**Subgrid**) → die Label-Höhe stellt sich **pro Raster-Zeile** ein (einzeilig, wo alle Titel kurz; zweizeilig nur dort, wo einer umbricht), Felder immer in einer Linie — **kein** globales `min-h`-Reserve (das erzeugt uneinheitliche Leerräume). Einzelne 2-spaltige Zeilen ohne Subgrid: `labelClassName="md:min-h-[2.5rem]"` als Fallback. **S5** Reihenfolge Pflicht/Kern zuerst, Optionales später. **S6** einheitlicher Disabled/Read-only-Stil. **S7** konditionale Felder ein-/ausblenden (nicht verwirrend disablen); Pflicht gilt erst wenn sichtbar.
- **S8 Formular-Breite folgt dem dichtesten Feld-Layout** (nicht ad hoc pro Formular): **gleiches Layout = gleiche Breite**, appweit vorhersehbar. Modal-`size`-SoT (`sm/md/lg/xl` = 28/32/42/56 rem): **`lg`** = Standard 2-spaltige Formulare (AnlageForm, StrompreisForm) · **`xl`** = dichte mehrspaltige Formulare **+ alle Wizards** (MonatsdatenForm mit Investitions-Rastern, InvestitionForm, Setup-Wizard) · **`md`** = nur kurze 1-spaltige Formulare/Bestätigungen. Zu schmal quetscht mehrspaltige Raster → Titel-Umbruch (D17-7).

### D4 — Validierung & Absenden

- **V1** Inline-Fehler erst nach Berührung. **V2** Absende-Check: blockieren + **alle betroffenen Felder markieren** + zum 1. Fehler scrollen. **V3** Fehler-Zusammenfassung bei langen Formularen/Wizards (klickbar → Feld). **V4** Async/Server-Fehler aufs Feld mappen, sonst `FehlerZustand`-Alert. **V5** Erfolg klar rückmelden. **V6** Dirty-Schutz beim Verlassen. **V7** Plausibilität = **Daten-Checker-Schwellen** (eine SoT, keine doppelten Limits); optional Post-Save-Hinweis auf Funde — nicht den vollen aggregierten Checker beim Absenden laufen.

### D5 — Wizards / Assistenten (mehrstufig)

Formular = EIN Screen (D1–D4). **Wizard** = mehrstufiger Ablauf; D1–D4 gelten je Schritt PLUS:
- **W1** EIN Stepper-SoT (heilt D17-9). **W2** Overlay-Host (`EinstellungenModalHost`), nie `navigate`. **W3** Zurück/Weiter/Abbrechen fest; „Weiter" disabled bis Schritt valide. **W4** **grundsätzlich Eingaben-Zusammenfassung am Ende** (Review) + Ergebnis-Schritt. **W5** State über Schritte + Abbruch-Dirty-Nachfrage. **W6** einheitlicher Kopf, responsive. **W7** Fehler je Schritt (V1–V4).
- **Als V4-Wizards:** Setup · Sensor-Zuordnung (#343) · MQTT-Inbound/Gateway · Cloud/CSV/Custom-Import · ConnectorSetup · Monatsabschluss (Donor).

### D6 — Wächter (grep-bar)

- **`check:form-controls`** ✅ implementiert (keine rohen `<select>/<textarea>/<input>/<label>` in `components/forms/**`; Allowlist für noch-nicht-migrierte Formulare, wandert leer) · **`check:datumpicker`** (Scope erweitern, D17-8) · FormSection-statt-`<h3>` · Inline-Farben via `check:design`. Neue SoT-Bausteine entstehen lazy je Slice: `FormSection`/`RadioGroup` (Slice 1) · `BildUpload` (Upload-SoT M7, Slice 2) · Select-Erweiterung optgroup/disabled/hint (Slice 2) · `Textarea` + FormSection-Icon + Input-`denseRow`-Subgrid (Slice 3) · `Checkbox` + `ConfirmDialog` (Slice 4, leichter Bestätigungsdialog — der schwere `DestructiveActionDialog` bleibt Anlage-Löschung) · Hinweis-Box = bestehender **`Alert`**-SoT; offen `Stepper` (Wizards).

---

## Querverweise

- **Informationsarchitektur v4.0.0** → [`KONZEPT-IA-V4.md`](KONZEPT-IA-V4.md)
- **Aggregations- und Berechnungs-Themen** → [`BERECHNUNGEN.md`](BERECHNUNGEN.md)
- **Sensor-Themen** → [`SENSOR-REFERENZ.md`](SENSOR-REFERENZ.md)
- **Architektur-Überblick** → [`ARCHITEKTUR.md`](ARCHITEKTUR.md)
- **Konzept-Issue mit Sub-Trackern** → [#243](https://github.com/supernova1963/eedc-homeassistant/issues/243)
