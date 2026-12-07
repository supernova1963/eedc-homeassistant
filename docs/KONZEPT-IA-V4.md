# eedc Informationsarchitektur v4.0.0

> **Status (Faktenstand 2026-07-28): AUSGELIEFERT mit v4.0.0 (2026-07-25).** Dieses Dokument ist seit
> dem Flip **kein Vorhaben mehr, sondern die Beschreibung des Ist-Zustands** — es bleibt der IA-SoT
> („wo liegt was"), Gegenstück zum [Style-Guide](KONZEPT-STYLE-GUIDE.md) („wie sieht es aus").
> Wer hier liest, liest die gebaute App, nicht einen Plan. Lesehilfe:
>
> | Abschnitt | gilt |
> | --- | --- |
> | Leitprinzip · Top-Nav · Cockpit · Komponenten · Auswertungen · Einstellungen · Cross-Linking | **lebend** — beschreibt die ausgelieferte Struktur |
> | **Invarianten I1–I12** (Flip-Gate, abgenommen 2026-07-21) | **lebend als Regel**; einzige Ausnahme: die „Bau-Invariante bis zum Flip" (Z. 300, `VITE_IA_V4`) ist mit R6 gestorben — das Flag existiert in `frontend/src/**` nicht mehr |
> | **URL-Redirect-Tabelle** | **lebend als Vertrag** — die Redirects laufen (`App.tsx`), Foren-/Issue-Links hängen daran |
> | **Migrations-Plan Phase 0/1** · Vorab-Sichtung | **Historie** — abgearbeitet, Ablauf im CHANGELOG + `docs/drafts/archive/flip-v4/` |
> | **Phase 2 „Folge-Wellen"** | **kein offener Punkt dieses Dokuments** — einer abgelöst, drei ohne Nutzer-Trigger im Fund-Register (s. unten) |
> | Risiken + Gegenmaßnahmen | Historie (Flip ist ohne die genannten Risiken durchgelaufen) |
>
> **Folge-Wellen (Phase 2):** Drei Punkte aus dem Flip haben nie einen Nutzer-Trigger bekommen —
> PageHeader-Konsolidierung, globale Suchpalette, der Audit des Anlagen-Selektors über alle
> Sichten. Sie stehen seit 2026-08-28 **nicht mehr hier**, sondern im Fund-Register des
> Maintainers; ein Dokument, das die ausgelieferte Oberfläche beschreibt, ist kein Arbeitsvorrat.
> Ein vierter Punkt — **Mobile-Reduce** (Reduce-Wrapper, Sticky-Header auto-hide, Tabellen-Swipe)
> — ist **abgelöst statt offen**: Die V4-Flächen sind über Breakpoints und zweite Render-Pfade
> gebaut, und ein Wrapper, der Inhalt wegblendet, verstößt gegen die Mobile-Regel im
> [Style-Guide](KONZEPT-STYLE-GUIDE.md).
>
> **Verwandte Dokumente:** [KONZEPT-STYLE-GUIDE.md](KONZEPT-STYLE-GUIDE.md) (visuelle Sprache) · [ADR-001](ADR-001-BERECHNUNGS-LAYER.md)/[ADR-002](ADR-002-WURZELMUSTER.md) (Berechnung — nie mit der IA vermischen, I11) · [#243](https://github.com/supernova1963/eedc-homeassistant/issues/243) (operativer Bausteine-Tracker, mit v4.0.0 abgeschlossen).

> ### ⛔ Wärme/Klima: dieses Dokument sagt nur, WO — was dort gilt, steht im Handbuch
>
> **SoT für alles Inhaltliche der Fläche Wärme/Klima ist [HANDBUCH_WAERME_KLIMA.md](HANDBUCH_WAERME_KLIMA.md)**
> — welche Größe eedc führt, wann eine Kennzahl verschwindet, was eedc bewusst *nicht* sagt, welcher
> Zähler welche Anzeige trägt. Dieses Dokument ordnet die Fläche nur in die Achsen ein (Tab-Name,
> Sektions-Reihenfolge, KPI-Plätze, Redirects).
>
> **Warum der Verweis hier steht (Entscheid Gernot, 2026-09-08):** Die Fläche hat seit dem
> 05.09.2026 ein eigenes, abgenommenes Konzept samt Handbuch. Angaben, die hier beiläufig mitliefen,
> altern seither gegen dieses Konzept — belegt an der KPI-Zeile weiter unten, die
> *„Ersparnis vs. Gas (€)"* als abgenommene Definition führte, während der ersetzte Energieträger
> längst wählbar ist (Gas · Öl · Strom-Direktheizung) und ein Aggregat mehrere Wärmepumpen mit
> **verschiedenen** Trägern zusammenfassen kann (#411, OB73-gif).
>
> ⚠ **Wer hier etwas zu Wärme/Klima ändert, ändert es im Handbuch zuerst** — und trägt es hier nur
> nach, soweit es die *Verortung* betrifft. Umgekehrt gilt: Ein Widerspruch zwischen beiden
> Dokumenten wird zugunsten des Handbuchs aufgelöst, nicht ausdiskutiert.

---

> **Zur Eingangsperspektive unten:** Sie beschreibt die Lage **vor** v4.0.0 und bleibt als Begründung
> stehen — die dort genannte Top-Nav (Cockpit / Live / Auswertungen / Aussichten / Community) gibt es
> seit dem Flip nicht mehr.

> **Eingangsperspektive (Stand vor v4.0.0):** Die damalige Top-Nav (Cockpit / Live / Auswertungen / Aussichten / Community) vermischte drei Achsen — Zeit, Komponente, analytischer Schnitt. Folge: jeder Anwender-Frage entsprachen mehrere plausible Klick-Pfade, „lange gesucht, nicht gefunden" wurde zur wiederkehrenden Tester-Rückmeldung. v4.0.0 trennt die Achsen. Bewusste Abkehr von der wachsend-Linie für **diesen einen** Refactor — die Achsen-Struktur ließ sich nicht inkrementell migrieren, ohne zwischenzeitlich noch unstrukturierter zu wirken.

---

## Leitprinzip: Drei orthogonale Achsen

| Achse | Anwender-Frage | Top-Eintrag |
|---|---|---|
| **Zeit** | „Was passiert/passierte/passiert noch?" | **Cockpit** |
| **Was** | „Wie geht's meinem X?" | **Komponenten** |
| **Wie** | „Wie viel hab ich gespart / wann amortisiert / wie ist die CO₂-Bilanz?" | **Auswertungen** |

Jede Anwender-Frage hat genau **eine** kanonische Heimat. Cross-Links verbinden die Achsen, ohne sie zu duplizieren (siehe „Cross-Linking-Pattern" unten).

---

## Top-Nav v4.0.0

```
Cockpit  ·  Komponenten  ·  Auswertungen  ·  Community  |  Hilfe  Einstellungen
```

- **4 Inhalts-Einträge** plus Hilfe und Einstellungen — passt auf Desktop ohne Engpass.
- **Mobile:** Hamburger-Menü mit voller Liste (Standard-Pattern). Bottom-Tab-Bar wäre Big-Bang-Mobile-Redesign — bewusst nicht v4.0.0.
- **Standard-Landing:** `/` → `/cockpit/live`. Klick auf „Cockpit" im Top-Menü landet ebenfalls auf `/cockpit/live`. Live bleibt Erstkontakt — es ist eedcs Highlight.

---

## Cockpit (Zeit-Achse)

Sub-Tabs in chronologischer Reihenfolge:

| Tab | Inhalt | Heute entspricht |
|---|---|---|
| **Live** | Echtzeit-Verläufe, Live-Tiles pro Komponente | `LiveDashboard.tsx` |
| **Tag** | Tages-Bilanz im universellen Muster · **Tages-Selektor** (default heute, zurück bis Anschaffungsdatum, ‹ ›-Tagesnavigation analog Monat) | NEU — hebt die heutige Energieprofil-Tagessicht aus den Einstellungen hierher; Quelle `/energie-profil/{id}/tage`+`/stunden` |
| **Monat** *(vormals „Monatsbericht")* | Aktueller Monatsstand mit allen Sektionen | `MonatsabschlussView.tsx` |
| **Jahr/Gesamt** | Anlage-weite Bilanz im **gleichen** Seiten-Muster wie die Monat-Sicht (KPI-Strip Energie-Bilanz + Effizienz-Quoten · Verlauf · klapp-/sortierbare Komponenten-Sektionen mit Cross-Links). **Zeitraum-Selektor: einzelnes Jahr / Gesamtlaufzeit.** | `Auswertung.tsx` Tab „Energie" + die anlage-weiten KPIs der alten `Dashboard.tsx` |
| **Aussicht** | Kurzfrist / Prognosen / Langfrist / Trend | `Aussichten.tsx` (interne 5 Tabs konsolidiert) |

> **✅ Entschieden (2026-06-01): Die heutige Cockpit-Übersichts-*Seite* (`Dashboard.tsx`, Route `/cockpit`) wird aufgelöst, nicht in eine neue Sonderseite umbenannt.** Begründung: Das am Monatsbericht bewährte und [oben](#L47) als universell beschlossene Cockpit-Seiten-Muster (KPI-Strip → Hauptblock → klapp-/sortierbare Sektionen) macht eine separate „Übersicht" **redundant** — ihr Zweck („anlage-weiter Überblick") entsteht automatisch, sobald **jede** Zeit-Ansicht (Tag/Monat/Jahr) für ihren Zeitraum denselben anlage-weiten KPI-Strip + dieselben Komponenten-Sektionen zeigt. Eine eigene Aggregat-Seite mit Sonder-Layout würde genau die Inkonsistenz wieder einführen, die v4.0.0 beseitigt.
> **Inhalts-Verteilung der alten Übersicht:** anlage-weite KPIs (Energie-Bilanz, Effizienz-Quoten) werden Teil des universellen KPI-Strips **jeder** Zeit-Ansicht; pro-Komponenten-Teaser → Cross-Links nach Komponenten/`<typ>`; Amortisations-Bar → Auswertungen/ROI.
> **Gesamtlaufzeit-Horizont:** bleibt erhalten, aber **nicht** als eigene Seite — als **Zeitraum-Option im „Jahr/Gesamt"-Tab** (Jahr ↔ Gesamtlaufzeit umschaltbar), gerendert im selben universellen Muster. So überlebt die kumulierte Bilanz, ohne ein Sonder-Layout zu sein. *(Offen: ob „Gesamt" überhaupt nötig ist oder Jahr genügt — siehe unten.)*
> **Landing unverändert:** `/` und Klick auf „Cockpit" → `/cockpit/live` (ist schon heute so, `Dashboard.tsx` war nie Landing).

> **✅ Entschieden (2026-06-01): Tag-Sicht (vormals „Heute") — vollwertiges Geschwister von Monat/Jahr.** Statt „nur heute, kondensiert" eine echte Tages-Ansicht im universellen Muster mit **Tages-Selektor** (default heute, Untergrenze = Anschaffungsdatum, Tagesstreifen + Kalender + ‹ ›-Tagesnavigation analog Monat). **Strikt IST** (gemessene Tagesbilanz, keine Prognose-Elemente — der Soll-Ist-Abgleich des Tages lebt per Cross-Link in Aussicht). Datenquelle ist der Energieprofil-Pfad (`/energie-profil/{id}/tage`+`/stunden`) — bewusst **eine andere Quelle als die Monat-Sicht** (`/aktueller-monat`), gleiches Seiten-Muster darüber. Damit bekommt die heute in den Einstellungen vergrabene Tagessicht ihre kanonische Heimat in der Zeit-Achse. *(Stunde ist die innere Auflösung von Tag — kein eigener Stunden-Tab; Live bleibt der Echtzeit-Modus.)*

**Cockpit-Innenseiten-Pattern (Top-Down):**

1. KPI-Strip oben — die 3–4 wichtigsten Zahlen der Zeitebene
2. Visueller Hauptblock — **zwei umschaltbare Linsen im selben Slot:** *Verlauf* („wann?", Zeitraum → Unter-Einheit) ⇄ *Fluss* („wohin?", EnergyFlowDiagram). Default je Zeitraum getunt: Live → Fluss (Echtzeit), Tag/Monat/Jahr → Verlauf.
3. **Werte/Tabelle-Sektion** — der numerische Zwilling des Verlaufs (siehe unten)
4. Detail-Sektionen darunter, jeweils mit Cross-Link zur entsprechenden Komponenten-Seite

**Sektionen klapp- und sortierbar (an den Zeitraum gebunden):** Die Detail-Sektionen nutzen das im Monatsbericht etablierte Muster — auf-/zuklappbar **und** per ↑↓ in eine persönliche Reihenfolge bringbar, Zustand pro Sicht persistiert. Dieses Muster ist bei den Testern gut angekommen (Monatsbericht-Rückmeldung) und wird hier bewusst auf alle Cockpit-Zeitsichten ausgeweitet. **Abgrenzung:** Das ist *kein* Widget-Builder/„My-Sites" (frei wählbare Bausteine bleiben aus dem Scope, siehe Style-Guide Einstellbarkeits-Cap) — sortiert wird nur der *feste* Sektionssatz. Umgesetzt über **einen** Persistenz-SoT (Style-Guide B6), nicht die heutige Doppel-Logik.

> **✅ Entschieden (2026-06-13, Gernot — nach E1-P3-Vorschau): Universelles Block-Modell — JEDER Block einklappbar + Fokus/Vollbild, app-weit.** Nicht nur die Detail-Sektionen, sondern **alle** Blöcke einer Inhaltsseite — KPI-Strip, Hauptblock, Werte/Tabelle-Sektion **und** Detail-Sektionen — sind (a) **einklappbar** (Zustand pro Sicht persistiert, B6) und (b) tragen einen **Fokus/Vollbild-Schalter**, der den Block bildschirmfüllend macht und die übrigen ausblendet. Das gilt **app-weit auf allen Inhalts-Achsen**: Cockpit, Komponenten, Auswertungen (und Community). **Anlass:** Ohne diesen Schalter verlöre die beliebte **Live-Seite** ihren bildschirmfüllenden Energiefluss, sobald sie ins universelle Muster einzieht — der Fokus-Modus erhält genau das (Live startet Fluss-dominant, ⤢ macht ihn voll). Nützt ebenso großen Charts/Tabellen, besonders auf Mobile. **Reorder (↑↓)** bleibt den **Cockpit-Zeitsichten** vorbehalten (persönliche Reihenfolge des festen Satzes); Komponenten/Auswertungen behalten ihre **feste** Reihenfolge (Stabilität/analytische Logik), sind dort aber ebenso einklapp- und fokussierbar. **Weiterhin kein Widget-Builder** (Einstellbarkeits-Cap) — es werden nur feste Blöcke geklappt/fokussiert/ (in Cockpit) umsortiert, keine frei wählbaren Bausteine. Fokus ist ein transienter Sicht-Modus (nicht persistiert), Klapp-Zustand wird persistiert.
>
> **Default-Klappregel (2026-06-19, Gernot — Cockpit/Monat-Referenz; revidiert):** Im *Erstzustand* einer Sicht (bevor der Nutzer eigene Klapp-Zustände gesetzt hat) ist nur der **erste Block** offen — in Cockpit/Monat die **Kennzahlen** (KPI-Strip). Alle übrigen Blöcke (Energie-Bilanz, Verlauf, Komponenten-Sektionen, Finanzen) starten **eingeklappt**; ihre **Summary-Zeile** trägt den Kern, sodass der Überblick scanbar bleibt und Details gezielt geöffnet werden. (Die Kennzahlen-Kachel hat eingeklappt keine sinnvolle Summary — sie *ist* die Zusammenfassung — und bleibt darum offen.) Sobald ein Nutzer Klapp-/Reihenfolge-Zustände gesetzt hat, gilt seine persistierte Wahl (B6); ein **Reset-Knopf** („↺ zurücksetzen", erscheint nur bei Abweichung) stellt den Default wieder her.

> **✅ Entschieden (2026-06-01): Hauptblock = zwei Linsen.** Löst den Konflikt „Energiefluss vs. Verlauf" auf — beide leben als Umschalter im selben Slot statt sich auszuschließen. Revidiert die frühere „EnergyFlow-only"-Festlegung (Inventur unten).

**KPI-Strip-Belegung je Zeit-Sicht (✅ entschieden 2026-06-02):** Tag/Monat/Jahr tragen **denselben** anlage-weiten Strip — nur Zeitraum + Vergleichsbasis ändern sich (genau das macht die aufgelöste Übersicht überflüssig). Live ist der Sonderfall (Leistung statt Energie, siehe Live-Spezifik).

| Sicht | KPI-Strip (anlage-weit) | Vergleichsbasis | Auflösung |
|---|---|---|---|
| **Live** | PV-Leistung · Gesamtverbrauch · Netz ± · SoC — zugleich die kWh des laufenden Tages (heutige „Heute"-Kacheln) | Gestern | kW live + kWh heute |
| **Tag** | PV · Autarkie · Eigenverbrauch · Einspeisung · Netzbezug | Vergleichstag | kWh/Tag |
| **Monat** | dieselben 5 **+ Netto-Ertrag (€)** | Vormonat / Vorjahr / Ø-Monat | kWh/Monat |
| **Jahr/Gesamt** | dieselben 5 + Netto-Ertrag **+ spez. Ertrag (kWh/kWp)** | Vorjahr (Gesamt: —) | kWh / MWh |

Bewusste Schärfung gegenüber „3–4 Zahlen": die testerseitig bewährten **5 Energie-Cards** des Monatsberichts sind der Kanon; der **Finanz-KPI** (Netto-Ertrag, F2-a) kommt als kompakter Teaser **ab Monat** dazu (Tag bleibt strikt IST-Energie — Tages-Finanz wäre verrauscht), **spez. Ertrag** erst auf Jahres-Ebene (Jahres-Effizienzmaß). Mobile: Finanz-Card zuerst einklappbar.

**Live-Spezifik (✅ 2026-06-02):** Live behält bewusst sein heutiges, reiches Layout (Echtzeit-Erstkontakt, eedcs Highlight) und wird nur **lose** ins Skelett eingepasst — kein Neubau: **Hauptblock** = Energiefluss (Fluss-Linse, Default) ⇄ **Tagesverlauf in kW** als Verlauf-Linse-Toggle (nicht als separater Expander); die **„Heute"-Kacheln** (PV/EV/Netzbezug/Einspeisung in kWh + Autarkie/EV-Quote) sind der Live-KPI-Strip und tragen die kWh des laufenden Tages; **Ladezustand (SoC), Temperaturen, Wetter heute/Sonnentags-Fortschritt, 3-Tage-Solar-Vorschau** werden die klapp-/sortierbaren Sektionen (gleiches Sortier-Muster wie die übrigen Zeit-Sichten).

> **Umsetzungs-Entscheid A.3 (2026-06-22, gebaut `CockpitLiveV4`, überstimmt obigen Absatz):** „so nah wie möglich am IST" — **kein Linsen-Toggle** (Energiefluss bleibt fest, **Tagesverlauf** ist eigener Vollbreiten-Block direkt darunter, wie IST) und **keine** sortierbare Block-Stapelung; die Nebensektionen liegen wie im IST **als Sidebar unter „Heute"**. Neu **durchgängig**: ein **Fokus/Vollbild-Schalter (⤢) je Karte** (geteilte SoT `FokusVollbild`/`FokusKachel`, BlockShell konsumiert dasselbe Overlay). Die finale Konsolidierung dieses Absatzes erfolgt am **Konzept-Gate** (nach dem Muster-Satz).

**Werte/Tabelle-Sektion (numerischer Zwilling):** Jede Zeit-Sicht trägt zusätzlich eine **verschiebbare, klappbare „Werte/Tabelle"-Sektion** — der numerische Zwilling des Verlaufs (gleiche Unter-Einheiten als Zeilen: Tag→Stunden, Monat→Tage, Jahr→Monate), mit der Vergleichslogik `[Zeitraum | Vergleichszeitraum | Δ]`. Es ist **dieselbe** Tabellen-Komponente wie in Auswertungen/Tabelle, nur kontext-skaliert (**eine SoT**, kein zweiter Tabellen-Code — wie KPICard B9). **Auswertungen/Tabelle bleibt die volle Werkbank** (alle Komponenten, voller Spalten-Picker, kanonischer CSV); die eingebetteten Sektionen sind scoped Lese-Ausschnitte + Cross-Link „alle Werte / Export →". **Grenze:** ein Vergleichszeitraum wählbar + Spalten-Picker — **keine** freie Mehrfachauswahl beliebiger Jahre/Monate (in #195 verworfen), kein eigener „Vergleich"-Tab. *(Bedient den durchgängigen Wunsch nach Auswertungs-Tabellen im Kontext, aus dem Forum / #195.)*

**Werte/Tabelle-SoT — Parametrisierung (✅ entschieden 2026-06-02):** Heute existieren **drei parallele** Tabellen mit je eigener Spalten-Definition (`TabelleTab` 27 Spalten/Monate · `EnergieprofilTageTabelle` 15+dyn./Tage · Stunden-Tagesdetail 13/Stunden) — überlappende Metriken, drei localStorage-Keys, kein geteilter Code. Die SoT konsolidiert das in **eine Metrik-Registry** + **eine `<WerteTabelle>`**:

- **Eine Metrik-Registry** je Metrik (`key·label·unit·format·agg·higherIsBetter·gruppe·scope`) mit **pro-Granularität-Accessor** (`get.monat/tag/stunde`) — die Komponente ist granularitäts-agnostisch, ein dünner **Granularitäts-Adapter** normalisiert die (gewollt verschiedenen) Backend-Quellen pro Sicht. **Logik-Wiederverwendung aus `TabelleTab`, kein Neubau** der Vergleichs-/CSV-/Footer-Rechnung.
- **`<WerteTabelle>`-Parameter:** `granularitaet` (stunde/tag/monat/saison/jahr) · `scope` (alle / Komponententyp, filtert die Registry über das `gruppe`-Tag) · `vergleich` (genau **ein** Zeitraum, Einheit = Zeilen-Granularität) · `modus`.
- **Zwei Modi:** **`werkbank`** (Auswertungen/Tabelle) = voller Picker + Reorder + kanonischer CSV + Vergleich; **`embed`** (Cockpit-Sichten, Komponenten-Hub) = **fix + read-only** — fester scoped Default-Spaltensatz, **kein** Picker, **kein** eigener CSV, genau ein Cross-Link „alle Werte / Export →" (vorgewählt auf denselben Scope + Zeitraum). Mobile-Embed: noch weniger Spalten, default eingeklappt.

| Kontext | Granularität | Scope | Vergleich | Modus |
|---|---|---|---|---|
| Cockpit/Tag | Stunden | alle | Vergleichstag | embed |
| Cockpit/Monat | Tage | alle | Vergleichsmonat | embed |
| Cockpit/Jahr-Gesamt | Monate / Saison | alle | Vorjahr (Gesamt: —) | embed |
| Komponenten/`<typ>` | Monate | `<typ>` | Vergleichsjahr | embed (Tabellen-Hälfte des Diagramm⇄Tabelle-Toggle) |
| Auswertungen/Tabelle | Monate → Tag/Saison/Jahr (gestaffelt) | alle (voller Picker) | ein Zeitraum | werkbank |

**Staffelung (v4.0.0):** Registry + `<WerteTabelle>` ersetzen `TabelleTab` und werden als **Monats-granulare** Embeds in Cockpit/Monat·Jahr + Komponenten/`<typ>` eingebettet (gleiche Quelle `AggregierteMonatsdaten` → **kein neuer Datenpfad**). `get.tag`/`get.stunde` + die Migration der Energieprofil-Tabellen ziehen **mit Cockpit/Tag** nach (das ohnehin in Phase 1 den `/tage`+`/stunden`-Pfad baut). Saison-Granularität + HDD bleiben **data-gated, post-v4.0.0**, sind aber vorbereitet (`granularitaet='saison'`). Die **pro-Tag-Reaggregation** ist Pflege → wandert nach Einstellungen/Daten/Energieprofil-Pflege; die Anzeige-Embeds bleiben read-only, behalten aber eine dezente Cross-Link-Row-Action „→ reaggregieren", damit der Reparatur-Pfad nicht verloren geht.

**Aussicht-Konsolidierung (✅ Mapping entschieden 2026-06-02):** Die heutigen 5 Aussichten-Sub-Tabs werden im Cockpit/Aussicht-Tab zu **einer linearen Seite** mit **Horizont-Selektor (7 Tage · 14 Tage · 12 Monate · Mehrjahr)** — der Selektor blendet die passenden Sektionen ein.

| Heute | → Aussicht-Sektion (Horizont) | Anmerkung |
|---|---|---|
| **Kurzfristig** | Wetter + PV-Ertragsprognose (7/14 Tage) | direkt |
| **Prognosen** | Forward-Quellen-Vergleich heute/morgen (kurz) | bleibt in Aussicht |
| **Langfristig** | Monatsprognose PVGIS + Saison (12 Monate) | direkt |
| **Trend** | Degradations-*Prognose* (Mehrjahr) | nur der Vorwärts-Teil |
| **Finanzen** | → **Auswertungen/Finanzen** | raus (F2-a-Linie) |

**Trennlinie (pragmatisch entschieden):** Aussicht = vorwärtsgewandt, aber der **Forward-Quellenvergleich** aus „Prognosen" (inkl. kurzem Genauigkeits-Kontext) bleibt hier — weniger Klick-Sprünge für den Nutzer. Das **vollständige** Genauigkeits-Tracking (MAE/MBE, Wetter-Stratifizierung) bleibt zusätzlich in **Auswertungen/Prognose-vs-IST** (seine kanonische Heimat). Der **historische Rückblick** aus „Trend" (Jahres-/PR-/Degradations-*Analyse* der Vergangenheit) wandert nach **Cockpit/Jahr** bzw. **Auswertungen/Tabelle**; nur die Degradations-*Prognose* bleibt in Aussicht. „Finanzen-Prognose" → **Auswertungen/Finanzen** (analytischer Schnitt).

### Auflösung der Übersichts-Seite — Inventur-Mapping (2026-06-01)

Vollständige Inventur von `Dashboard.tsx` (alte Cockpit-Übersicht, 630 Z.), damit beim Auflösen nichts verloren geht. Jedes Element hat eine Achsen-gerechte Heimat — **Komponenten ist Auffangbecken nur für die pro-Komponenten-Inhalte, nicht für anlage-weite oder analytische** (sonst würde die gerade getrennte Achsen-Vermischung nur verschoben).

> **⚠ Stand 2026-07-30: die V3-Komponenten dieser Tabelle sind gelöscht.** `components/dashboard/`
> (11 Dateien) sowie die IST-Tabs in `pages/auswertung/` und `pages/aussichten/` hatten nach dem Flip
> **null Konsumenten** und sind entfernt. Die Spalte „Heimat" beschreibt weiterhin das **Ziel**, nicht
> zwingend den gebauten Zustand — sie ist Migrations-Inventur, keine Ist-Liste. Wo V4 einen eigenen
> Nachfolger gebaut hat, steht er unten dabei; wo keiner steht, ist die Heimat **noch leer**.
> Historie per `git log -- eedc/frontend/src/components/dashboard`.
>
> | Gelöschte V3-Komponente | V4-Nachfolger |
> | --- | --- |
> | `EnergyFlowDiagram` | `components/live/EnergieFluss.tsx` (+ `EnergieFlussBackground`) — **#341 entwirft diesen neu**, nicht den gelöschten |
> | `GettingStarted` | `components/ui/EmptyState.tsx` |
> | `SparklineChart` | `components/charts/SparklineBar.tsx` |
> | `HeroLeiste` · `RingGaugeCard` · `AmortisationsBar` | **kein direkter Nachfolger** — die Inhalte stecken im KPI-Strip bzw. in `components/roi/RoiAnalyse.tsx`; ein „Kopf des KPI-Strips" im Sinne der Zeile unten existiert nicht |
> | `CommunityNudge` · `CommunityTeaser` · `QuickLink` · `Section` | entfallen — das **Cross-Link-/Teaser-Pattern** hat damit keine Implementierung mehr und bleibt offen (Bausteine-Tracker oben, zusammen mit B10) |

| Element der alten Übersicht | Art | Heimat |
|---|---|---|
| Energie-Bilanz (PV, Verbrauch, Netzbezug, Einspeisung) | anlage-weit | Cockpit — universeller KPI-Strip jeder Zeit-Ansicht |
| Effizienz-Quoten (Autarkie, EV, Direktverbrauch, spez. Ertrag) | anlage-weit | Cockpit — KPI-Strip |
| HeroLeiste (Top-3 + Vorjahresvergleich) | anlage-weit | Cockpit — Kopf des KPI-Strips |
| **EnergyFlowDiagram** (anlage-weiter Energiefluss) | anlage-weit | Cockpit — die **Fluss-Linse** des Hauptblocks (neben der Verlauf-Linse, siehe „Hauptblock = zwei Linsen" oben), pro Zeitraum aggregiert; Default-Linse in Live |
| Speicher / Wärme/Klima / Sonstiges / E-Mobilität (je 4 KPIs) | pro-Komponente | **Komponenten/`<typ>`** (Detail) + Teaser-Cross-Link im Zeit-View |
| Finanzen (Erlös, §51-Verlust, EV-Ersparnis, Netzkosten, USt, Netto-Ertrag) | analytisch | Auswertungen/Finanzen |
| Jahres-Rendite + AmortisationsBar | analytisch | Auswertungen/ROI |
| CO₂-Bilanz (PV, WP, E-Mob, gesamt) | analytisch | **präzisiert 2026-07-31 — zwei Fragen, zwei Heimaten:** die **Zeitreihe** (wann wie viel vermieden, nach Quelle gestapelt) ist **zeitbezogen** → **Cockpit/Jahr**, Block „CO₂-Bilanz"; die **CO₂-Amortisation** (wann ist die graue Herstellungs-Last eingespielt) ist eine **Lebensdauer**-Frage → **Auswertungen/CO₂**. Keine Dublette — s. u. |
| Jahres-/Zeitraum-Selektor + Zeitraum-Info | Steuerung | Zeitraum-Selektor der Zeit-Ansicht (Jahr ↔ Gesamt) |
| **`GettingStarted`** (Empty-State, keine Anlage) | Onboarding | Cockpit-Leerzustand (Style-Guide B8) |
| **Multi-Anlagen-Selektor** (bei >1 Anlage) | Steuerung | global/Layout — Audit unter B12 (Single-Anlage-Selektor) |
| **Social-Media-Text-Export** (Share-Button + `ShareTextModal`) | Aktion | entfiel (Entscheid Gernot, 2026-07-31 — siehe unten) — **neu gebaut als Monatstext und Monatskarte** in Cockpit/Monat, Knopf „Teilen" (Entscheid Gernot 17.11./6.12.2026, ab v4.3.7) |
| QuickLinks (Monatsdaten/Auswertungen/Investitionen) | Navigation | entfällt — durch neue Top-Nav + Einstellungs-Kachelgrid redundant |

**Social-Media-Text-Export — ZURÜCKGEBAUT (Entscheid Gernot, 2026-07-31):** Die Funktion ist beim Flip faktisch entfallen — der Teilen-Button und `ShareTextModal` sind in v4 nie wieder aufgetaucht, der Endpoint `cockpit/social.py` lief seither ohne Konsumenten weiter. Sie wird **nicht wieder eingeführt**: Endpoint und api-Client sind am 2026-07-31 gelöscht (Nebenfunde-Runde, Paket B), die Beschreibung im Handbuch ist mitgezogen worden. **Nicht betroffen** ist das **Community-Teilen** (`CommunityShareBlock`) — eine andere Funktion, die bleibt.

> **Nachtrag 6.12.2026:** Der Satz „wird nicht wieder eingeführt" ist überholt. Die frühere Textvorlage (#16) blieb zurückgebaut; neu gebaut ist mit Bau-Go Gernot vom 17.11.2026 (Entscheide 6.12.2026) „Monat teilen" in Cockpit/Monat: der Knopf „Teilen" öffnet Monatstext und Monatskarte (Bild) für jeden abgeschlossenen Monat (Entscheid Gernot 7.12.2026; im laufenden Monat gibt es den Knopf nicht, in einem vergangenen Monat ohne Monatsabschluss nennt der Dialog den Weg dorthin). Text und Bild entstehen im Backend aus der Monats-Antwort (`api/routes/monat_teilen.py`, Regeln `services/monat_teilen/`), die Oberfläche zeigt sie nur (`frontend/src/v4/MonatTeilen.tsx`).

> *Der ursprüngliche Plan (2026-06-01) stand hier: den Button als zeitraum-gebundene Cockpit-Aktion zu platzieren (Tag/Monat/Jahr) und die zeitraum-adaptive Text-Generierung post-v4.0.0 nachzuziehen. Er ist mit dem Entscheid gegenstandslos und steht nur noch als Herkunft dieser Zeile.*

**CO₂-Zeitreihe — Heimat präzisiert (Entscheid Gernot, 2026-07-31):** Die Zeile oben schickte die CO₂-Bilanz pauschal nach Auswertungen; ausgeliefert wurde dort die **Amortisation** (#284), die **Zeitreihe** blieb ohne Sicht — der Endpoint `cockpit/nachhaltigkeit.py` lief wie `social.py` ohne Konsumenten, nur ist er *nicht* zurückgebaut worden, weil die Sicht inhaltlich fehlte. Sie hängt seit dem 2026-07-31 als Block **„CO₂-Bilanz" in Cockpit/Jahr** (Nebenfunde-Runde, Paket B'). Die Zuordnung folgt der Achsen-Regel: **zeitbezogen → Cockpit, Lebensdauer → Hub/Auswertungen.** Beide Sichten bleiben nebeneinander bestehen; sie beantworten verschiedene Fragen und sind deshalb keine Dubletten. Die Abgrenzung steht auch im Handbuch, damit ein Anwender nicht auf der falschen Seite sucht.

---

## Komponenten (Was-Achse)

Sub-Tabs pro Komponententyp:

```
PV-Anlage  ·  Speicher  ·  Wärme/Klima  ·  E-Auto  ·  Wallbox  ·  BKW  ·  Sonstiges
```

Tabs erscheinen nur, wenn die Anlage die jeweilige Komponente hat (strukturell N/A → Tab ausgeblendet, vgl. Style-Guide A3 Datenzustand-Vokabular). Damit bleibt die Komponenten-Achse durch den Vorhandensein-Filter de facto bei ≤ 5 sichtbaren Tabs, obwohl bis zu 7 Typen möglich sind — das ≤5-Limit gilt strikt für die Zeit-/Wie-Achse (Cockpit/Auswertungen), wo die Tab-Inflation auftrat. **✅ Entschieden (2026-05-31):** Tab-Benennung **„Wärme/Klima"** (deckt Wärmepumpe + Split-Klimaanlagen #263 zukunftssicher ab). ⚑ Was auf der Fläche gilt, steht im [Handbuch Wärme/Klima](HANDBUCH_WAERME_KLIMA.md) — hier nur der Ort.

**Innenstruktur pro Komponenten-Seite (Variante C):**

```
/komponenten/speicher

[Datums-Selektor: Mai 2026 ▾]                           (sticky)

▼ Aktueller Status
  [KPI-Strip: SoC · Energie heute · Zyklen · Verfügbarkeit]
  [Live-Verlauf-Chart]

▼ Verlauf im Zeitraum
  [Tages-/Monatschart je nach Datums-Selektor]
  [Detailtabelle, default zu]

▼ Vergleich   [Diagramm ⇄ Tabelle]
  [Diagramm: Vorjahr/Vormonat · Saison-Toggle (Winter/Heizperiode/Sommer), wetternormalisiert]
  [Tabelle: komponenten-scoped Werte – Jahr | Vergleichsjahr | Δ]

▼ Aussicht
  [Komponentenspezifische Prognose: wann voll/leer, Empfehlung]
```

**Designentscheidungen:**

- **Datums-Selektor statt Sub-Sub-Tabs:** Eine Achsen-Kontrolle oben, alle Sektionen folgen dem Datum. Mobile-tauglich (kein Sub-Sub-Tab-Layout, keine doppelte Zeit-Achse zur Cockpit-Zeit-Achse).
- **Lineare Sektion-Reihenfolge (hier bewusst fix):** Status → Verlauf → Vergleich → Aussicht. Vier Sektionen sind genug und stabil über alle Komponententypen — keine komponentenspezifische Sondersortierung. **Bewusster Unterschied zu den Cockpit-Zeitsichten:** Dort sind die Sektionen sortierbar (gut angekommenes Monatsbericht-Muster), im Komponenten-Hub *nicht* — die typ-übergreifende Stabilität ist hier der höhere Wert (man findet dieselbe Sektion bei jedem Komponententyp am selben Platz). **Einklappbar und fokussierbar** (Vollbild ⤢, universelles Block-Modell oben) bleiben die Sektionen aber auch hier — nur die ↑↓-Reorder entfällt.
- **Vergleich-Sektion (Saison + Werte):** Die „Vergleich"-Sektion trägt einen **Diagramm ⇄ Tabelle-Umschalter** — *Diagramm* mit Saison-Toggle (Winter/Heizperiode/Sommer) und Wetternormalisierung (Heizgradtage, fairer Mehrjahresvergleich; #195 Punkt 3, primär Wärme/Klima — Inhaltliches im [Handbuch](HANDBUCH_WAERME_KLIMA.md)), *Tabelle* = die komponenten-scoped Werte (numerischer Zwilling, eine Tabellen-SoT, siehe Cockpit). Saisonale Mehrjahres-Muster (#110) sind die datengebundene Ausbaustufe.
- **Energieprofil verschwindet als eigenständige Seite — dreifacher Zielort:** der *anlage-weite* Tagesüberblick → **Cockpit/Tag**; der *komponentenspezifische* Stundenverlauf → „Verlauf im Zeitraum"-Sektion (Strom-Profil PV, Wärme-Profil WP); die *Rohtabelle* → Auswertungen/Tabelle; die **Pflege** (Vollbackfill, Löschen, Reaggregation) → Einstellungen/Daten/Energieprofil-Pflege. **Anzeige ≠ Pflege.**
- **Komponentenspezifische KPIs** via `lib/komponentenStyle.ts` als SoT (Style-Guide A5 + B9). Erweiterung der **Konsumtion** auf E-Auto/BKW/Wallbox/Sonstiges/PV-Anlage ist Pflicht-Voraussetzung — heute konsumieren nur WP+Speicher (Disc #163). **✅ Update 2026-06-12 (P1):** Die KPI-Stil-Records sind jetzt **real konsumiert** (WP- + Speicher-Dashboard ziehen den SoT; `fmtKpi` nach `lib/formatting.ts` umgezogen). D2-Kanon **komplett angelegt** (alle 7 Typen + 3 Sonstiges-Varianten); offen nur die Übernahme in die übrigen 5 Dashboards (B9/E1-P2). Siehe Style-Guide A5.

**Status-KPIs pro Komponententyp (✅ entschieden 2026-06-02 — Kanon für A5):** Ratifiziert die heute prominenten KPIs je Typ als Soll-Satz für die „Aktueller Status"-Sektion; `komponentenStyle.ts` bekommt die passenden Stil-Records.

| Typ | KPI 1 | KPI 2 | KPI 3 | KPI 4 |
|---|---|---|---|---|
| **PV-Anlage** | Anlagenleistung (kWp) | Gesamterzeugung (MWh) | Spez. Ertrag (kWh/kWp) | Eigenverbrauch (%) |
| **Speicher** | Vollzyklen | Wirkungsgrad η (%) | Durchsatz (MWh) | Ersparnis (€) |
| **Wärme/Klima** ¹ | JAZ | Wärme erzeugt (MWh) | Strom verbraucht (MWh) | Ersparnis vs. Alternative (€) |
| **E-Auto** | Gefahren (km) | Verbrauch (kWh/100km) | PV-Anteil (%) | Ersparnis vs. Benzin (€) |
| **Wallbox** | Heimladung (MWh) | PV-Anteil (%) | Ladevorgänge | Ersparnis vs. Extern (€) |
| **BKW** | Erzeugung (kWh) | Eigenverbrauch (%) | Ersparnis (€) | **Spez. Ertrag (kWh/kWp)** |
| **Sonstiges** | *3 Varianten:* Erzeuger (Erzeugung · EV-Quote · Ersparnis · CO₂→Cross-Link) / Verbraucher (Verbrauch · PV-Anteil · Netzkosten · PV-Ersparnis) / Speicher (Ladung · Entladung · Effizienz · Ersparnis) | | | |

> ¹ **Wärme/Klima — Inhaltliches im [Handbuch](HANDBUCH_WAERME_KLIMA.md), hier nur der KPI-Platz.**
> ⛔ **Bis zum 08.09.2026 stand hier „Ersparnis vs. Gas (€)"**, und das war die abgenommene
> Definition, auf die sich fünf Anzeigestellen beriefen. Sie war schon länger falsch: Der ersetzte
> Energieträger ist am Gerät gepflegt (**Gas · Öl · Strom-Direktheizung**) und wird auch korrekt
> verrechnet (`alternativkosten.py::alter_wirkungsgrad` — Öl 0,85, Strom 1,0) — nur benannt wurde
> unbedingt Gas. OB73-gif hat es gemeldet (#411), nachdem er eine Ölheizung gepflegt hatte.
> **Die allgemeine Form ist nicht nur höflicher, sie ist die einzig mögliche:** Der Cockpit-Block
> fasst *mehrere* Wärmepumpen zusammen, die verschiedene Träger ersetzt haben können — ein Aggregat
> kann keinem einzelnen folgen.

- **BKW achsenrein (2026-06-02):** das heutige CO₂-KPI wird durch **spez. Ertrag** ersetzt — CO₂ ist Wie-Achse und lebt in Auswertungen/CO₂ (Cross-Link bleibt). Pro-Komponente-**Geld**werte (Ersparnis) bleiben als Teaser zulässig (F2-a-Konsequenz 3), nur anlage-weite Finanzen/CO₂ wandern.
- **Status ≠ Live:** Die Status-KPIs sind **zeitraum-skaliert** (folgen dem Datums-Selektor der Komponenten-Seite). Echte Live-Werte (SoC etc.) erscheinen nur dort, wo Live-Daten existieren.
- **A5-Umfang:** **✅ Records komplett angelegt (P1)** — alle 7 Typen + 3 Sonstiges-Varianten in `komponentenStyle.ts`; real konsumiert bisher WP + Speicher, die übrigen 5 Dashboards ziehen mit B9/E1-P2 nach.

---

## Auswertungen (Wie-Achse)

Sub-Tabs als analytische Schnitte über die ganze Anlage:

| Tab | Inhalt | Heute entspricht |
|---|---|---|
| **Finanzen** | Ersparnis, Erlös, Strompreis-Historie, Finanzen-Prognose **+ das anlage-weite SOLL/HABEN-T-Konto (aus dem Monatsbericht hierher verlagert), zeitraum-parametrisiert (Tag/Monat/Jahr-Selektor)** | `Auswertung.tsx`/finanzen + `Aussichten.tsx`/finanzen + `MonatsabschlussView` T-Konto |
| **CO₂** | Bilanz, Vermeidung, **CO₂-Amortisation** (#284) | `Auswertung.tsx`/co2 |
| **ROI** | Investitions-ROI, Kumuliert, Aussichten | `ROIDashboard.tsx` |
| **Tabelle** (volle Werkbank) | Rohdaten über alle Komponenten, voller Spalten-Picker, Jahr-vs-Jahr `[Wert \| Vergleichsjahr \| Δ]` (#195), kanonischer CSV-Export. *Scoped* Ausschnitte derselben Tabelle leben eingebettet in Cockpit/Komponenten (Werte/Tabelle-Sektion) | `Auswertung.tsx`/tabelle |
| **Prognose-vs-IST** | Genauigkeits-Tracking, Bias, Quellen-Vergleich | `PrognoseVsIst.tsx` |

> **✅ Entschieden (2026-06-01): Finanzen-Verortung (F2-a).** Das anlage-weite Finanz-T-Konto — heute der dominante Block des Monatsberichts — zieht **hierher** (Finanzen = analytischer Schnitt = Wie-Achse). Die Cockpit-Zeit-Sichten behalten nur einen **kompakten Finanz-KPI** (Netto-Ertrag, Ersparnis) im KPI-Strip + Cross-Link „volle Finanzrechnung →". *Auflage:* die konsolidierte Finanzrechnung muss die **sonstigen Positionen aus der Monatsauswertung** mit einsammeln (#310). Pro-Komponente-Geldwerte (z. B. WP-Ersparnis vs. Alternative — Beschriftung seit 08.09.2026, s. Fußnote ¹) bleiben Teaser in den Komponenten-Sektionen; nur das **anlage-weite** T-Konto wandert. **Folge-Entscheidung (2026-06-01):** der Cockpit-Tab heißt künftig „**Monat**" (nicht „Monatsbericht") — der namensgebende finanzielle *Abschluss* sitzt jetzt in Auswertungen/Finanzen.

**Was aus heutigem Auswertungen wegfällt:**

- Tab „Komponenten" → wandert in den **Komponenten**-Top-Eintrag.
- Tab „PV-Anlage" → wandert in **Komponenten/PV-Anlage**.
- Tab „Investitionen" → reine Pflege-Übersicht, gehört nach **Einstellungen/Investitionen** (ist es bereits).
- Tab „Energie" → die Jahres-Verlauf-Anteile wandern in **Cockpit/Jahr**, die Aggregate-Tabelle bleibt als **Auswertungen/Tabelle**.
- Tab „Energieprofil" (beta) → siehe Komponenten-Hub-Auflösung oben.

---

## Einstellungen (Konfigurations-Hub)

Bleibt als Sammelpunkt aller Pflege- und Setup-Routen, wird visuell modernisiert:

```
/einstellungen

[🔍 Suchen in Einstellungen …]

ANLAGE              → Anlage · Strompreise · Investitionen · Solarprognose
DATEN               → Monatsdaten · Energieprofil-Pflege · Daten-Checker · Einrichtung
INTEGRATION         → Sensor-Zuordnung · Statistik-Import · MQTT-Export · Import-Wizards
SYSTEM              → Allgemein · Backup · Protokolle
DATEN TEILEN        → Community-Share
```

**Designentscheidungen:**

- **Kachel-Grid statt linearer Sub-Nav-Liste** als Landing. Klick auf Kachel → Detail-Seite (URL unverändert, `/einstellungen/anlage` etc.).
- **Fuzzy-Such-Feld** über alle Einstellungs-Routen (Vorläufer der globalen Cmd+K-Suche, siehe Bausteine-Tracker B14).
- **Status-Indikator pro Kachel:** `✓` eingerichtet · `⚠` unvollständig · `🆕` noch nicht eingerichtet. Nutzt vorhandenes Backend-Wissen (Anlage-geprüft-Flag, Sensor-Mapping-Vollständigkeit, …).
- **Import-Wizards bündeln** in einer Kachel mit Sub-Liste (Portal-Import / Cloud-Import / Custom-Import / Connector / HA-Statistik). Heute fünf einzelne Routen, eine Kachel reicht.
- **Detail-Seiten behalten linke Sticky-Sub-Nav** auf Desktop (schnelles Springen zwischen Einstellungen ohne Hub-Rücksprung). Mobile: Hamburger.

---

## Cross-Linking-Pattern

Verbindet die drei Achsen ohne Doppelung der Inhalte.

| Klick auf | Springt zu |
|---|---|
| Komponenten-Tile in Cockpit/Live | `/komponenten/<typ>` |
| KPI-Kachel im Cockpit/Tag | entsprechende Auswertung (Finanzen-KPI → Auswertungen/Finanzen) |
| Zeile in Auswertungen/Tabelle für Monat M | `/cockpit/monat` mit Datum M |
| Komponenten-KPI „Erlös" | `/auswertungen/finanzen` |
| Komponenten-KPI „CO₂" | `/auswertungen/co2` |
| Vorschau in Cockpit/Aussicht für Komponente X | `/komponenten/<x>` Sektion „Aussicht" |

**Regel:** Jede Anwender-relevante Zahl, die in mehr als einem Kontext sinnvoll wäre, hat genau **eine** Detail-Heimat und wird von den anderen Kontexten verlinkt — nicht dupliziert.

Cross-Links visuell dezent (Pfeil-Icon rechts neben KPI-Wert oder Sektion-Header), kein primärer Button-Stil.

---

## Invarianten (Phase B — Flip-Gate) — ✅ ABGENOMMEN (Gernot, 2026-07-21)

> **Status: ✅ ABGENOMMEN (Gernot, 2026-07-21) — R3-Gate erfüllt.** Gate-Funktion (R3, Restweg-Plan):
> **ohne Gernot-Abnahme dieses Kapitels kein Flip.** Destilliert aus den **gebauten** Mustern
> (Cockpit Monat/Live/Aussicht/Tag/Jahr · Komponenten-Hub · Auswertungen · Community ·
> Einstellungen P1–P8) — hier steht nichts Neues, nur das Verbindliche daraus. **Pointer-Prinzip:**
> jede Invariante = Kurzregel + SoT-Ort + Wächter; das Detail lebt im Style-Guide/SPEC, nicht hier.
> Jede v4-Sicht (auch künftige) MUSS jede Zeile erfüllen; Ausnahme nur per Regel 0a Stufe 3
> (Maintainer-Freigabe + Code-Kommentar + Allowlist).

> ⚠ **Verweise auf `drafts/` sind Herkunftsbelege, keine Voraussetzung.** `docs/drafts/` ist
> **gitignored** (`.gitignore:82`) — die Dateien liegen nur auf der Maschine, auf der sie entstanden
> sind, und sind für jeden anderen Leser nicht erreichbar. Betroffen sind fünf Zellen dieser
> Tabelle (I3 · I4 · I12 · I13 · I16). **Jede Invariante trägt deshalb ihre Regel, ihre Begründung
> und ihren Wächter in der Zeile selbst**; wo ein Draft in der SoT-Spalte steht, ist der
> **verlinkte Code** die verbindliche Quelle, nicht der Entwurf. Den Umzug der tragenden Passagen
> an eine versionierte Heimat führt ein eigenes Paket (Fund **N-27**) — gemessen 2026-08-07:
> **neun** Verweise auf **sieben** Draft-Dateien in drei Dokumenten (ADR-002 3× · dieses 5× ·
> Style-Guide 1×), alle Ziele lokal vorhanden.

| # | Invariante | SoT | Wächter/Gate |
|---|---|---|---|
| I1 | **Block-Modell:** Inhaltssichten rendern ihre Blöcke über `BlockShell` (`Block[]`: einklappen · „alle auf/zu" · Fokus ⤢ · optional ↑↓). Klapp+Reihenfolge = EIN Persistenz-Eintrag je Sicht (`eedc-bloecke:<persistKey>`). Block-Identität (Icon+Farbe) aus `BLOCK_IDENTITAET`. Komponenten-Hub bleibt fix-linear (Variante-C-Entscheid). | `components/blocks/BlockShell.tsx` · `lib/blockStyle.ts` | BlockShell-Tests; Keys via `check:persistenz` |
| I2 | **Fokus/Vollbild:** EIN geteilter Baustein — `FokusVollbild` (Portal an `body`); Konsumenten: BlockShell (⤢ je Block) + `FokusKachel` (IST-treue Layouts ohne Block-Stack). Keine zweite Fokus-Implementierung; eigene Kopfzeilen reichen ⤢ per `kopfAktion`-Slot ein. ⤢ unter 640 px aus (D14-16). | `components/blocks/FokusVollbild.tsx` / `FokusKachel.tsx` | Review (Regel 0a) |
| I3 | **Element-Park:** einzelne Anzeigen parken/entparken (Geste + „Geparkt (n)"), feste kanonische Position — KEIN freies Umsortieren auf Element-Ebene. Persistenz `eedc-park:<key>`; ohne Provider inert. | `components/park/` · [`SPEC-ELEMENT-LAYOUT-PAPIERKORB`](drafts/archive/flip-v4/SPEC-ELEMENT-LAYOUT-PAPIERKORB.md) (Abnahme 2026-06-25) | `park.test.tsx` |
| I4 | **Status-Achse:** EINE Severity-Quelle (`SEVERITY_CONFIG`/`CheckSchwere`: error/warning/info/ok, neutral=grau) für Fusszeile, Badges, Alerts, Icons (`STATUS_COLORS`/`STATUS_ICONS`). System-Status NUR über die `StatusFusszeile` (global einmal via `useGlobalStatus`; Sichten melden Frische/Quelle via `useReportDatenStatus`) — keine verstreuten Eigen-Indikatoren. | `config/datenCheckerKategorien.ts` · `v4/status/` · [`SPEC-STATUS-FUSSZEILE`](drafts/archive/flip-v4/SPEC-STATUS-FUSSZEILE.md) | StatusFusszeile-Tests |
| I5 | **Farb-Invariante:** eine Datenrolle = eine Farbe (`DATENROLLE`), eine Komponenten-Klasse = eine Identitätsfarbe (`KOMPONENTEN_FARBEN`, abgeleitete Klassen, kein zweiter Satz). Signal-Rot `#ef4444` exklusiv Kosten/negativ/Fehler. Keine Inline-Hex außerhalb `lib/colors.ts`. | `lib/colors.ts` · Style-Guide A2 | `check:design` + Farb-Guard-Tests |
| I6 | **Zeit-Steuerung:** Cockpit-Zeitsichten navigieren über die EINE `ZeitStepper`-SoT (mobil) + Rails (Desktop). Zeit-Navigation INNERHALB einer Sicht ändert den `pathname` nicht und erhält die Scroll-Position (`useScrollErhalt`). Datums-Eingaben nur `DatumPicker`/`DatumFeld`. | `v4/ZeitStepper.tsx` (+Adapter) · `ui/DatumPicker`/`DatumFeld` | `check:datumpicker` |
| I7 | **Scroll & Überlauf:** Fade statt Scroll-Balken (ScrollSchatten inkl. Rad-Umleitung); Scroll-to-top NUR auf gerouteten Ebenen (Haupt + 1. Sub), zentral in `LayoutV4` — tiefere Ebenen positionstreu. Seiten-Scroller-Ausnahmen dokumentiert. | Style-Guide **A9** · `ui/ScrollSchatten.tsx` | `check:scrollschatten` |
| I8 | **Format-SoT (de-DE):** Zahlen/Datum über die Format-Helfer (`fmtZahl`/`fmtCalc`: Komma, Tausenderpunkt, „% mit Leerzeichen", Display-Token `—`); Chart-Achsen uniform (EINE Einheit, de-DE-Ticks, 10-px-Tick, −45°-X). | `lib/einheiten.ts` · `ui/fmtCalc` · Style-Guide C2/C3 | `check:de-de` + `check:achsen` |
| I9 | **Navigations-Invariante:** V4 verlinkt NIE nach V3 — kein `'#/…'`-Hash-Literal ≠ `#/v4/` unter `src/v4/**`; geteilte `*Teile` nutzen `useV4Basis`, re-kategorisierte Ziele `v3RouteZuV4`. (Rest bis R6 auf **4 `!istV4`-gated V3-Fallback-Literale** in 2 Dateien reduziert — MonatsdatenTeile 3× + ctx.navigate-Adapter; die früheren „Donor-Ziele ohne V4-Heimat" sind aufgelöst, s. Restweg §3. Am Flip bleibt nur die Donor-LÖSCHUNG, keine Link-Arbeit.) | `hooks/useV4Basis.ts` · `config/v3ZuV4Route.ts` | `check:v4links` · `check:v4-migration` (navigate→V3-Zähler) |
| I10 | **Persistenz:** Keys nach `eedc-<bereich>[:<zweck>]`, Zugriff nur über die SoT-Module; Bestand eingefroren. | Style-Guide **C4** | `check:persistenz` |
| I11 | **Berechnung ≠ UI:** v4 KONSUMIERT den Berechnungs-Layer (`core/berechnungen/`, ADR-001) und definiert keine Aggregat-Logik neu. Zwei SoT-Regime, nie vermischt: Berechnung = Berechnungs-Layer · Darstellung = Style-Guide + SoT-Komponenten. Jede Sicht zieht ihren eigenen Read-Query mit. | [`KONZEPT-BERECHNUNGS-LAYER`](KONZEPT-BERECHNUNGS-LAYER.md) (ADR-001) | Backend-Konformitäts-Test |
| I12 | **SoT-Komponenten-Pflicht (Regel 0/0a):** eine Komponenten-Klasse = EINE Komponente (KPICard, Button, CsvExportButton, Modal, ChartTooltip/-Legende, Table/WerteTabelle, KpiStrip, **SegmentControl, Switch, ReloadButton, InlineAktion, ErfassungZustandBadge, AnteilDonut, KomponentenFinanzTabelle** …). Die Liste wächst mit der Zentrale (`components/ui/index.ts`) — sie ist dort ablesbar, nicht in einem zweiten Register. Neues erweitert die Zentrale — nie ein Zweitbau fürs bestehende Pattern. | Style-Guide Regel 0/0a + Teil B · SoT-Inventar | Review + das **Wächter-Register** (25 `check:*`, `package.json` — s. Register-Notiz unter der Tabelle, Stand 2026-07-20) |
| I13 | **Tabellen-SoT (Regel T):** Tabellen rendern über die Table-SoT (`ui/Table`/`WerteTabelle`; `ChartDatenTabelle` für die Chart-Ablesung) — Spalten-Header Satz-Stil + Einheit in runden Klammern `Name (Einheit)`, Zahlen rechtsbündig de-DE, Summenzeile nur für summierbare Einheiten (kWh/km/€), Sortier-Konvention (Typ = `INVESTITION_TYP_ORDER`/`compareTyp`, Datumsreihen absteigend; dokumentierte Ausnahmen). | Style-Guide **B2 + Regel T** · [`KONZEPT-TABELLEN-SOT`](drafts/archive/KONZEPT-TABELLEN-SOT.md) (Abnahme 2026-07-10) | `check:tabellen` |
| I14 | **Chart-SoT (B7):** Charts nutzen die Chart-Bausteine — Serienfarben aus `lib/colors.ts`, `ChartTooltip`/`ChartLegende` (Swatch + monochromer Text), `AnteilDonut` für Anteile, `useChartTheme`-Achsen; **Multi-Serien-Charts haben klickbare Legenden-Toggle** (`hooks/useLegendenToggle` + `ChartLegende.onItemClick`, flüchtig). Keine rohe `<Legend>`, keine Hand-Farbkästchen. | Style-Guide **B7** · `hooks/useLegendenToggle` | `check:charts` · `check:chart-audit` (inkl. **L3** Toggle-Pflicht) · `check:chart-tooltip` |
| I15 | **Zustands-SoT (B8):** Leer-/Lade-/Fehler-Zustände über EINE Zustands-SoT — `ui/Skeleton`/`BlockStackSkeleton` (Laden), `ui/FehlerZustand` (Fehler + echtes Retry), `v4/OnboardingLeer`/`ui/EmptyState` (Leer mit CTA). Kein nackter Vollseiten-Spinner, keine rohe Exception, keine nackte Leer-Card. | Style-Guide **B8** | `check:b8` |
| I16 | **Datenquellen — eine Quelle je Feld (HA-first):** jedes Datenfeld hat GENAU eine Quelle (HA-Sensor · MQTT-Topic · keine), **HA vor MQTT, kein stiller Laufzeit-Fallback** (Ausfall → Feld-Lücke, untertägige Recovery schließt sie). | [`KONZEPT-DATENQUELLEN-V4`](KONZEPT-DATENQUELLEN-V4.md) + Read-Through-Resolver (C1/C2) | C+D-Laufzeitvalidierung (`probleme[]` am Feld) + Resolver-Tests (prinzip-starkes/weiches Gate, Präzedenz I11) |

> **Wächter-Register (nachgemessen 2026-08-07 — SoT = `eedc/frontend/package.json`):** die
> Invarianten oben sind durch die `check:*`-Gates gedeckt (statisch + Laufzeit/Chromium):
> `achsen · b8 · badges · buttons · chart-audit · chart-tooltip · charts · co2-roh ·
> darkmode-paare · datum-utc · datumpicker · de-de · design · details · form-controls ·
> kennwert-roh · label-maps · park-leertest · parkbar · parkbar-vollstaendig · persistenz ·
> roh-controls · scrollschatten · status-icons · tabellen · typografie`.
> **Maßgeblich ist `package.json`** (`npm run 2>&1 | grep 'check:'`), nicht diese Aufzählung —
> die vorige Fassung nannte drei Gates, die es nicht mehr gibt (`v4links`, `v4-migration` und den
> flip-temporären `datenquellen-aufloesung`: alle drei bewachten den Weg **zum** Flip und sind mit
> ihm gestorben), und ihr fehlten vier, die seither dazugekommen sind (`co2-roh`, `datum-utc`,
> `kennwert-roh`, `roh-controls`). **Deshalb steht hier keine Zahl mehr.**
> **Flip-temporär, KEINE Produkt-Invariante:** `check:datenquellen-aufloesung` (25. im Register) friert die Auflösung der Alt-Wizards `SensorMappingWizard`/`MqttInboundSetup` ein und **stirbt am Flip** (R6 löscht die Donor-Wizards) — ein am Flip sterbender Wächter kann keine dauerhafte Invariante bewachen. Gehört mit der Bau-Invariante unten zusammen (beide flip-temporär).

**Bau-Invariante bis zum Flip (stirbt mit R6):** alles v4-Neue dormant hinter `VITE_IA_V4`; Prod-Build flag-rein; flag-on-`dist` NIE committen; Demo-DB hängt hinter ECHTEN Endpoints (kein Rewiring — „echte Daten" = Anlage wechseln). **Ebenfalls flip-temporär:** der Migrations-Riegel `check:datenquellen-aufloesung` (s. Register-Notiz) — er bewacht die Alt-Wizard-Auflösung nur bis R6.

**Abnahme-Vermerk:** ✅ abgenommen (Gernot, 2026-07-21) — R3-Gate erfüllt.

---

## Migrations-Plan

**Strategie:** Großer Schnitt zur Version 4.0.0, vorbereitet durch Token- und Komponenten-Pflicht-Arbeiten.

### Phase 0 — Vorbereitung (kein UI-Change, vor v4.0.0)

| Schritt | Inhalt |
|---|---|
| **A0** | Design-Tokens (Typo · Farben · Spacing · Schatten · Radius). **✅ Farben P1 geshippt** — SoT = `lib/colors.ts` (kein `design-tokens.ts`); Typo/Animation/Spacing-Tabellen via Fundament-P6. Sichtbare Farb-Vereinheitlichungen bewusst zugelassen (F8). |
| **B1** | PillTabs → SubTabs-Migration (**3 Verbraucher, Stand 2026-06-11:** Auswertung, Aussichten, Community — DesignPreview nutzt PillTabs nur noch als Deprecated-Kommentar). **Kein 1:1-Swap** — SubTabs route-getrieben, PillTabs state-getrieben (+ beta/tooltip). **✅ Entschieden:** auf **echte URL-Routen** heben (zukunftssicher, passt zur Redirect-Tabelle); beta/tooltip auf der Route-Variante nachbauen. Vereinheitlicht die Sub-Nav für Cockpit-Sub-Tabs + Komponenten-Hub. |
| **B9-Vorbereitung** | KPICard-SoT-Komponente mit `size: 'sm' \| 'md' \| 'lg'` + Color-Enum. **Nicht drei, sondern fünf** echte KPICard-Versionen + drei `KpiCard`-Label-Helfer (= 8 Definitionen, 29 referenzierende Dateien, Stand 2026-06-11) migrieren; die Community-Vergleichs-Variante bleibt ggf. eigener Sonderfall. Pflicht-Item, weil v4.0.0 saubere KPI-Strips überall braucht. |
| **A5-Vorbereitung** | `lib/komponentenStyle.ts`-Records **P1 für alle Typen angelegt**; reale Nutzung WP/Speicher, übrige Dashboards ziehen mit B9 nach (Disc #163). Vorbedingung für konsistente Komponenten-Seiten. |

### Phase 1 — v4.0.0 IA-Refactor (ein Release)

1. Top-Nav umstellen: Live raus (wird Cockpit/Live), Aussichten raus (wird Cockpit/Aussicht), Komponenten als neuer Top-Eintrag.
2. Cockpit-Sub-Tabs Live/Tag/Monat/Jahr/Aussicht implementieren (inkl. Verlauf⇄Fluss-Hauptblock + Werte/Tabelle-Sektion).
3. Komponenten-Hub-Seiten pro Typ implementieren (lineare Variante C).
4. Auswertungen entrümpeln (Tabs Komponenten/PV-Anlage/Investitionen/Energie/Energieprofil raus, Tabs Finanzen/CO2/ROI/Tabelle/Prognose-vs-IST).
5. Einstellungs-Landing als Kachel-Grid mit Suche + Status.
6. URL-Redirects für alle Bestandspfade (siehe Tabelle unten).
7. Release-Notes mit Migrations-Hinweisen, in-App-Hilfe-Eintrag „Wo ist X hin?".

### Phase 2 — Folge-Wellen (post-v4.0.0)

Der Flip hat vier Punkte in eine zweite Welle geschoben. **Keiner davon ist ein offener Punkt
dieses Dokuments**, und das ist seit 2026-08-28 auch die Ablage: Mobile-Reduce ist **abgelöst**
(s. Status-Kopf), die drei übrigen — PageHeader-Konsolidierung, globale Suchpalette,
Selektor-Audit über alle Sichten — sind ohne Nutzer-Trigger geblieben und werden im
Fund-Register des Maintainers nachgehalten statt hier. Dieses Dokument beschreibt die
**ausgelieferte** Oberfläche.

### Vorab-Sichtung — klickbare Vorschau (statt Design-Tool)

Auf die wiederkehrende Tester-Frage „kann man vorher sehen, was sich ändert?" ist die Antwort eine **klickbare Vorschau aus echten Komponenten**, nicht ein Design-Tool (Figma/Penpot wäre Wegwerf-Arbeit parallel zum Bau). Da Phase 0 die Bausteine ohnehin liefert (A0-Tokens, B9-KPICard-SoT, neue Top-Nav/SubTabs-Schale), ist die Vorschau das Fundament, kein Zusatzaufwand. Sie adressiert direkt das #1-Risiko Findability — Tester versuchen eine echte Aufgabe („finde deine Aussicht") auf der neuen Struktur, **bevor** der Schnitt live geht.

- **MVP:** Navigations-Skelett (neue Top-Nav + Sub-Tabs + Platzhalter-Komponenten-Hub) — beantwortet die Findability-Frage schon ohne realistische Daten. Wächst aus der bestehenden `/dev/design-preview`-Route.
- **Ausbau:** statisch gehosteter Build mit Mock-Daten (kein Backend/HA nötig), öffentlicher Link in #243 für alle Interessierten — **Richtungs-Feedback zur Navigation, nicht Korrektheits-Test**.
- **Companion-App-Spezifika** (Swipe/Sticky/`h-dvh`), die eine statische Vorschau nicht zeigt: später über einen Beta-Add-on-Kanal, sobald IA-V4 läuft.
- **Leitplanken:** temporäre Wegwerf-Vorschau, **kein** dauerhafter In-App-Schalter (Einstellbarkeits-Cap); öffentlicher Link statt bilateralem Screenshot-Pakt; kein Termin-Versprechen unter Foren-Druck. Baubar erst nach Phase C (Komponenten müssen als echter Code existieren).

---

## URL-Redirect-Tabelle

Alle Bestandspfade müssen redirected werden — Foren-Posts, Memory-Pfade, Issue-Links sollen nicht brechen.

| Alt | Neu |
|---|---|
| `/live` | `/cockpit/live` |
| `/cockpit` | `/cockpit/live` (Default-Landing) |
| `/cockpit/aktueller-monat` | `/cockpit/monat` |
| `/cockpit/monatsberichte` | `/cockpit/monat` |
| `/cockpit/monatsbericht` | `/cockpit/monat` |
| `/cockpit/pv-anlage` | `/komponenten/pv-anlage` |
| `/cockpit/e-auto` | `/komponenten/e-auto` |
| `/cockpit/waermepumpe` | `/komponenten/waermepumpe` |
| `/cockpit/speicher` | `/komponenten/speicher` |
| `/cockpit/wallbox` | `/komponenten/wallbox` |
| `/cockpit/balkonkraftwerk` | `/komponenten/bkw` |
| `/cockpit/sonstiges` | `/komponenten/sonstiges` |
| `/aussichten` | `/cockpit/aussicht` |
| `/auswertungen` | `/auswertungen/finanzen` (oder erste verfügbare Sub) |
| `/auswertungen/prognose` | `/auswertungen/prognose-vs-ist` |
| `/einstellungen/energieprofil` | `/cockpit/tag` (Anzeige aufgeteilt — Rohtabelle → `/auswertungen/tabelle`, Pflege → `/einstellungen/energieprofil-pflege`) |

Konventions-Regel: jede Bestandsroute kriegt einen `Navigate replace` in `App.tsx`. Keine 404s.

> **Bestand (verifiziert 2026-06-11):** `App.tsx:73-167` enthält bereits **24** `Navigate`-Redirects aus früheren Umbauten — deren **Ziele** müssen beim Schnitt mit umgebogen werden (z. B. `/cockpit/aktueller-monat` zeigt heute auf `/cockpit/monatsberichte`, künftig direkt auf `/cockpit/monat`); **keine Redirect-Ketten**. Der Eintrag `/cockpit/monatsbericht` (Singular) war nie eine echte Route — rein defensiv.

---

## Was bewusst NICHT im v4.0.0-Scope ist

- **Funktionale Erweiterungen** — v4.0.0 ist reine Struktur + Designsprache. Inhalts-Features (z. B. CO₂-Amortisation #284, **HDD-Wetternormalisierung #195 P3, saisonale Mehrjahres-Muster #110**) sind eigene, teils datengebundene Bündel — die Struktur gibt ihnen nur die Heimat.
- **Theme-Editor / freie Card-/Widget-Anordnung (Dashboard-Builder, „My-Sites") / Dichte-Profile** — siehe Style-Guide „Einstellbarkeits-Cap" (Hell/Dunkel-Mode + Mobile-Reduce-Default sind die einzigen Achsen). **Klarstellung (2026-06-01, erweitert 2026-06-13):** Das *Einklappen* jedes Blocks, der *Fokus/Vollbild-Modus* (universelles Block-Modell) und das *Umsortieren des festen Sektionssatzes* in den Cockpit-Zeitsichten sind davon ausgenommen und ausdrücklich erlaubt — gearbeitet wird immer nur am *festen* Block-/Sektionssatz, es ist kein Builder.
- **Eigene „Vergleich"-Rubrik / Free-Select** — Vergleich ist ein **Modus innerhalb** der Achsen (Verlauf-Linse, Saison-Toggle, Werte/Tabelle-Sektion), **kein** eigener Top-Tab; die freie Mehrfachauswahl beliebiger Jahre/Monate bleibt draußen (in #195 verworfen). „Vergleichszeitraum wählen" ist erlaubt, „beliebig viele frei anhaken" nicht.
- **Backend-Refactor** — Achsen-Trennung passiert rein im Frontend. Routen + Read-Sites verlinken, sonst keine Berechnungs-Änderungen.
- **Performance-Optimierung** (Code-Splitting, Lazy Loading) — separater Refactor-Sprint.
- **Bottom-Tab-Bar auf Mobile** — Hamburger reicht.

---

## Risiken + Gegenmaßnahmen

| Risiko | Gegenmaßnahme |
|---|---|
| Bestandstester sucht Aussichten als Top-Eintrag | Release-Notes prominent, Hilfe-Eintrag „Wo ist Aussichten hin?", evtl. einmaliger Toast „Aussichten findest du jetzt im Cockpit unter Aussicht". **Vorgelagert: klickbare Vorab-Vorschau** (siehe Migrations-Plan) fängt Findability-Probleme ab, solange Umräumen billig ist |
| Beliebte Live-Seite verliert bildschirmfüllenden Energiefluss im universellen Muster | **Universelles Block-Modell mit Fokus/Vollbild-Schalter** (Entscheid 2026-06-13): jeder Block — auch der Live-Energiefluss — lässt sich auf Vollbild schalten, übrige Blöcke einklappen; Live startet Fluss-dominant. In der E1-P3-Vorschau demonstriert |
| Foren-Links brechen | Vollständige Redirect-Tabelle in `App.tsx`, automatischer Test der alten Pfade |
| Komponenten-Hub-Seite zu lang auf Mobile | CollapsibleSections mit `defaultOpenMobile={false}` für Verlauf/Vergleich, Sektion „Aktueller Status" bleibt initial offen |
| HA-Companion-App-Quirks (Sticky-Header, Downloads, `h-dvh`) | Querschnittsregeln aus Mobile-Konzept M4+M5 in Pflicht-Checkliste pro neuer Seite |
| Tab-Inflation kehrt zurück (Auswertungen hatte 8 Tabs) | Pro Top-Eintrag ≤ 5 Sub-Tabs als Designregel. Tab-Zuwachs braucht explizite Genehmigung in #243 |
| Community-Top-Eintrag hat heute 6 Sub-Tabs (> 5) | **✅ Entschieden (2026-06-02): „Übersicht" + „Statistiken" zusammenlegen** (beide = globale Community-Kennzahlen + eigene Position) → 5 Tabs: **Übersicht · PV-Ertrag · Komponenten · Regional · Trends**. (2026-05-31: konsolidieren auf ≤ 5, keine Ausnahme.) |
| Tester sucht das Finanz-T-Konto im Monatsbericht (F2-a verlagert es) | Prominenter Cross-Link aus jeder Zeit-Sicht + „Wo ist X hin?"-Eintrag; Finanz-KPI (Netto-Ertrag, Ersparnis) bleibt im KPI-Strip sichtbar |

---

## Querverweise

- **Visuelle Sprache (Tokens, Komponenten, Layout)** → [`KONZEPT-STYLE-GUIDE.md`](KONZEPT-STYLE-GUIDE.md)
- **Operativer Bausteine-Tracker** → [#243](https://github.com/supernova1963/eedc-homeassistant/issues/243)
- **Speicher-Auswertungs-Inhalte (B11 alt → Komponenten-Hub-Inhalt)** → [#142](https://github.com/supernova1963/eedc-homeassistant/issues/142) · [`archive/KONZEPT-SPEICHER-AUSWERTUNG.md`](archive/KONZEPT-SPEICHER-AUSWERTUNG.md) (archiviert 2026-08-13, #358 geschlossen)
- **CO₂-Amortisation** → [#284](https://github.com/supernova1963/eedc-homeassistant/issues/284)
- **Saison-/Mehrjahresvergleich (Werte-Tabelle, Wetternormalisierung)** → [#195](https://github.com/supernova1963/eedc-homeassistant/issues/195)
