# Fachregeln je Bereich

> **Zweck.** Diese Datei trägt die Fachregeln je Bereich der Bereichs-Karte
> ([DEVELOPMENT.md «Bereichs-Karte»](DEVELOPMENT.md#bereichs-karte--wo-ein-bereich-im-baum-liegt-erhoben-18102026)) —
> die Regeln, nach denen eedc in einem Bereich rechnet, beschriftet und Fragen beantwortet. Sie liegt im Repo, damit jede
> Arbeits-Sitzung sie liest, ohne daran denken zu müssen: der Hook `scripts/fachregeln-hook.py` (eingetragen in
> `.claude/settings.json`) gibt den Abschnitt eines Bereichs in die Sitzung, sobald sie eine Datei des Bereichs liest,
> ändert oder durchsucht — einmal je Sitzung und Unter-Sitzung, und nach einer Zusammenfassung des Gesprächs erneut.
>
> **Ziel ist, dass jede Fachregel eine gemeinsame Entscheidung von Gernot und der Sitzung ist** (Gernot 13.12.2026: «Es muss
> eine Wir-Entscheidung werden.»). Die Datei ist **kein von Gernot abgenommener Katalog und nicht vollständig**. Sie führt je
> Satz, ob er gemeinsam entschieden ist:
>
> - **«gemeinsam entschieden (Datum)»** — die Quelle trägt einen datierten Entscheid Gernots: sein wörtliches Zitat oder sein
>   ausdrückliches Ja zu einer Empfehlung der Sitzung. Zeile «Entscheid» nennt Zitat bzw. «Gernot folgt der Empfehlung der
>   Sitzung» mit Datum und Fundstelle.
> - **«Vorschlag der Sitzung — gemeinsamer Entscheid steht aus»** — alles andere, auch wenn es am Code gelesen und richtig ist.
>   Diese Sätze sind Arbeitsvorrat für das Gespräch mit Gernot, kein Fehler.
>
> Jeder Satz nennt seine Quelle; «Gelesen an» sagt, wo die Sitzung ihn am Code oder an der Doku geprüft hat. Ist ein Satz
> falsch, wird er berichtigt. Ein Satz mit «Stand: entschieden, noch nicht gebaut» beschreibt das Ziel, nicht den Code.
> Neue oder geänderte Fachregeln werden gemeinsam mit Gernot entschieden und hier im selben Vorhaben eingetragen.
>
> **Interne Entwickler-Doku** (wie die ADRs): nicht Teil der In-App-Hilfe (`scripts/sync-help.sh`) und nicht der Website
> (`website/scripts/sync-docs.sh`).

## Aufbau (für Mensch, Hook und Wächter)

Ein Bereich ist ein Abschnitt `## Bereich: <Name>` mit vier Unterabschnitten und einem fünften, optionalen:

- `### Karten-Zeilen` — die Zeilen der Bereichs-Karte, die dieser Abschnitt trägt, je Zeile ihr Kurzname (Text der ersten
  Spalte bis vor « (» bzw. «: »).
- `### Pfade` — je Zeile ein Pfadmuster in Backticks, relativ zur Repo-Wurzel. `*` steht für beliebige Zeichen außer `/`,
  `[…]` für eine Zeichenklasse, ein Muster mit `/` am Ende für ein ganzes Verzeichnis. Muster, die mit `eedc-community/`
  beginnen, meinen das Schwester-Repo `eedc-community` (erkannt am Ordnernamen im Pfad).
- `### Regeln` — je Satz eine Überschrift `#### <Kennung> · <Titel>` und die Zeilen **Regel**, **Status**, optional
  **Stand**, **Entscheid** (nur bei «gemeinsam entschieden»), **Quelle**, **Gelesen an**.
- `### Pflichtlektüre` (optional) — je Zeile ein Dokument in Backticks, relativ zur Repo-Wurzel. Der Hook
  `scripts/fachregeln-hook.py` verweigert einer Sitzung die erste Änderung (Edit, Write, MultiEdit, NotebookEdit) an einer
  Datei des Bereichs, an der Pflichtlektüre selbst und an `docs/FACHREGELN.md`, bis die Sitzung das Dokument ganz
  gelesen hat; nach einer Zusammenfassung des Gesprächs gilt es wieder als ungelesen. Grenze: Änderungen über die Shell
  sperrt er nicht.
  Probe: `eedc/backend/tests/test_fachregeln_hook_sperre.py`.
- `### Verbotene Wendungen` — je Zeile eine Wendung in «…», die in Doku, Backend-Produktcode und Frontend nicht als eigene
  Aussage stehen soll (Groß-/Kleinschreibung egal). Den heutigen Bestand hält
  `eedc/backend/tests/fachregeln_wendungen_baseline.txt` fest; er darf nur schrumpfen.

Dazu zwei Listen: **«Noch nicht erhoben»** (Zeilen der Karte, deren Fachregeln noch niemand hier eingetragen hat — nicht
«keine Regeln»; die Liste darf nur schrumpfen) und **«Ausdrücklich ohne Fachregeln»**. Jede Zeile der Karte steht in genau
einem Bereich oder genau einer der beiden Listen. Wächter: `eedc/backend/tests/test_fachregeln_waechter.py`.

**Eine Regel eintragen:** Satz unter `### Regeln` des Bereichs mit allen Zeilen; Status «gemeinsam entschieden» nur mit
datiertem Entscheid Gernots und Fundstelle. Einen Bereich neu anlegen: Abschnitt mit den vier Unterabschnitten, seine
Karten-Zeilen aus «Noch nicht erhoben» herausnehmen und aus `eedc/backend/tests/fachregeln_offen_baseline.txt` streichen.

## Bereich: E-Mobilität

### Karten-Zeilen

- E-Auto-Hub
- E-Mobilität-Hub

### Pfade

- `eedc/frontend/src/v4/EAutoHubBloecke.tsx`
- `eedc/frontend/src/v4/WallboxHubBloecke.tsx`
- `eedc/frontend/src/components/komponenten/ueberblick/UeberblickKarteEmob*.tsx`
- `eedc/frontend/src/components/komponenten/ueberblick/emob*.ts`
- `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/EAutoFelder.tsx`
- `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/WallboxFelder.tsx`
- `eedc/backend/api/routes/investitionen/dashboard_eauto.py`
- `eedc/backend/api/routes/investitionen/dashboard_wallbox.py`
- `eedc/backend/api/routes/ha_export/emob.py`
- `eedc/backend/services/emob_*.py`
- `eedc/backend/services/eauto_wirtschaftlichkeit.py`
- `eedc/backend/services/kraftstoff_preis_service.py`
- `eedc/backend/services/daten_checker/emob.py`
- `eedc/backend/core/berechnungen/emob.py`
- `eedc/backend/core/berechnungen/heimladung_kosten.py`
- `eedc/backend/core/berechnungen/dienstliche_ladekosten.py`
- `eedc/backend/core/berechnungen/pv_anteil_ladung.py`
- `eedc/backend/core/investition_parameter.py`
- `eedc/backend/core/field_definitions/heimladung.py`
- `eedc/backend/tests/test_emob_*.py`
- `eedc/backend/tests/test_eauto_*.py`
- `eedc/backend/tests/test_n555_*.py`
- `eedc/backend/tests/test_n557_*.py`
- `eedc/backend/tests/test_pv_anteil_ladung*.py`
- `eedc/backend/tests/test_p433_2b_k*.py`
- `docs/EMOBILITAET.md`
- `docs/daten-checker/emob_*.md`
- `docs/daten-checker/eauto_*.md`
- `docs/daten-checker/wallbox_*.md`
- `eedc-community/backend/core/mengen_plausibel.py`
- `eedc-community/backend/dz/`

### Pflichtlektüre

- `docs/EMOBILITAET.md`

### Regeln

#### E-1 · Die Heimladung kommt von der Wallbox

- **Regel:** Quelle der Heimladung ist die Wallbox. Ein E-Auto misst seine Heimladung nicht und kann nicht unterscheiden,
  ob PV- oder Netzstrom geladen wurde.
- **Status:** gemeinsam entschieden (21.8.2026 · 29.11.2026 · 13.12.2026)
- **Entscheid:** Gernot 21.8.2026: «Generell gibt es die Heimladung nur noch an der Wallbox. Das E-Auto kann keinen
  Unterschied feststellen, ob PV- oder Netz-Strom geladen wurde.» (Memory `project_wallbox_eauto_konzept.md`, Fund N-305) ·
  Gernot 29.11.2026: «Das ist pure Theorie, dass ein E-Auto Heimladungen messen kann.» · Gernot 13.12.2026: «Ein E-Auto kann
  nicht wissen woher der Strom kommt!!!!» (beide Memory `project_eauto_heim_felder_sind_restant.md`)
- **Quelle:** Memory `project_eauto_heim_felder_sind_restant.md`, `project_wallbox_eauto_konzept.md`
- **Gelesen an:** BERECHNUNGEN «Wo die Wallbox die Quelle ist (F-14 · N-196)»; Docstring
  `eedc/backend/services/emob_heim_felder_angebot.py` («Ein Auto misst seine Heimladung nicht selbst»)

#### E-2 · Die Heim-Felder am E-Auto sind ein Restant

- **Regel:** Die Felder «Heim: gesamt», «Heim: PV» und «Heim: Netz» am E-Auto sind ein Restant aus der Zeit vor der
  Korrektur des Wallbox/E-Auto-Konzepts.
- **Status:** gemeinsam entschieden (29.11.2026)
- **Entscheid:** Gernot 29.11.2026: «Die Auto-Felder "Heim: gesamt/PV/Netz" sind in Wahrheit: ein Restant vor unserer
  Korrektur aus dem WB/E-Auto-Konzept.» (Memory `project_eauto_heim_felder_sind_restant.md`)
- **Quelle:** Memory `project_eauto_heim_felder_sind_restant.md`
- **Gelesen an:** `eedc/backend/core/field_definitions/registry.py` (Felder `ladung_pv_kwh`, `ladung_netz_kwh`,
  `ladung_kwh` am E-Auto mit den Beschriftungen «Heim: PV», «Heim: Netz», «Heim: gesamt»)

#### E-3 · Wortwahl zu den Heim-Feldern

- **Regel:** Über die Werte in «Heim: gesamt / PV / Netz» steht nie als eigene Aussage «das Auto misst», «Zähler am Auto»
  oder «eigene Messung des Autos» (Liste «Verbotene Wendungen» unten).
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 6 a (die Sitzung empfahl,
  den Satz zu bestätigen): «Dann kann ich jetzt mit der Änderung zu Punkt 5. zu anderen 8 offenen Entscheidungen =
  Empfehlung freigeben (geänderter Punkt 5!)» — Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** Memory `project_eauto_heim_felder_sind_restant.md`, Abschnitt «Vorfall 13.12.2026» (Lesart der Sitzung nach
  Gernots Sätzen in E-1); Bau-Auftrag «Fachregeln» des Masters vom 13.12.2026
- **Gelesen an:** Hinweistexte in `eedc/backend/core/field_definitions/registry.py` (heute u. a. «für einen Zähler am
  Auto, der PV und Netz nicht trennt» — Bestand der Baseline, geräumt im Vorhaben «Heim-Felder am E-Auto»)

#### E-4 · «Heim: PV» und «Heim: Netz» am E-Auto tragen keinen Sensor

- **Regel:** Die Felder «Heim: PV» und «Heim: Netz» am E-Auto tragen keinen Sensor: woher der Strom kam, weiß nur die
  Wallbox (E-1). Gebaut mit E-14 (Stufe «Heim-Felder», 15.12.2026): neue Zuordnungen bietet eedc dort nicht mehr an.
- **Status:** gemeinsam entschieden (13.12.2026)
- **Entscheid:** Gernot 13.12.2026: «OK, imo das wichtigste ist, dass diese Felder nicht mehr mit einem Sensor versehen
  sind, da es sich um reine eedc-eigene Berechnungsfelder sind, wie immer sie auch heissen oder irgendwo dazu geschrieben
  steht.» (`~/.claude/plans/STAND.md` «Laufend», Eintrag 13.12. 12:26). Der Satz galt allen drei Feldern; für «Heim:
  gesamt» hat das Gespräch danach (evcc, Gast-Ladung; Einträge 12:41, 12:46, 12:51) zu E-4b und E-4c geführt.
- **Quelle:** `~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:26 und 12:51
- **Gelesen an:** `eedc/backend/core/field_definitions/registry.py` (`ladung_pv_kwh`, `ladung_netz_kwh` am E-Auto sind
  Eingabefelder mit Zuordnung); evcc in Gernots Home Assistant führt je Fahrzeug eine Energie-Summe, aber keinen PV-Wert
  (Master, nur lesend, Eintrag 13.12. 12:41 — nur diese eine Anlage gemessen)

#### E-4b · «Heim: gesamt» am E-Auto ist die Zahl je Auto von der Ladeseite

- **Regel:** «Heim: gesamt» am E-Auto trägt die Menge, die die Ladeseite diesem Auto zuordnet (Zähler je Chip an der
  Wallbox, Fahrzeug-Zähler von evcc) — nie einen Sensor der Fahrzeug-Seite. Dafür behält das Feld seine Zuordnung, und
  die Rechnung aus BERECHNUNGEN «Heimladung und Fahrverbrauch» Regel 2 (Wert je Auto zuerst, die Wallbox trägt den
  Rest) bleibt. Der Name «Heim: gesamt» bleibt; der Hinweis des Feldes sagt es seit dem Bau der Stufe «Heim-Felder»
  (15.12.2026), mit dem Zusatz «ohne Wallbox mit dem PV-Anteil des Tages».
- **Status:** gemeinsam entschieden (13.12.2026 · 15.12.2026)
- **Entscheid:** Gernot 13.12.2026, auf die Frage des Masters, ob «Heim: gesamt» am E-Auto seinen Sensor als Zahl je Auto
  von der Ladeseite behält: «ich denke schon, oder?» — vom Master bestätigt (`~/.claude/plans/STAND.md` «Laufend», Eintrag
  13.12. 15:09). Davor Gernot am selben Tag: «Sollen wir nicht einfach evcc als Spezialisten als Basis nehmen?» und «OK
  ichbindaschaos hat chips und einzel- und Gesamtwerte.» (Einträge 12:41 und 12:51) · Gernot 15.12.2026 zur Konzept-Seite
  «E-Mobilität abschließen», Entscheidung 2 (Name bleibt, Hinweis neu): Gernot folgt der Empfehlung der Sitzung
  (`~/.claude/plans/STAND.md` «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** `~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:41, 12:51 und 15:09; Issue #453 (Wallbox mit Karten je
  Fahrzeug, Karte 2 ist ein Gäste-Auto)
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch — zwei verschiedene Mengen (ab N-555)», Regel 2 und Regel 9;
  `eedc/backend/services/emob_heimladung_phasen.py::_rest_der_wallbox` (Rest = max(0, Wallbox − Werte der Autos));
  `eedc/backend/core/field_definitions/registry.py` (Hinweis an `ladung_kwh` des E-Autos)

#### E-4c · Gast-Ladung trennt eedc nur mit einer Zahl je Auto

- **Regel:** Ohne Zahl je Auto von der Ladeseite (keine Chips, kein Fahrzeug-Zähler) trennt eedc eine Gast-Ladung
  nicht: die ganze Wallbox zählt für die privaten Autos. Wer Gäste getrennt führen will, braucht Chips. Das ist eine
  Grenze von eedc, kein Fehler; sie steht in `docs/EMOBILITAET.md` §7 und im Handbuch Bedienung §3.6a «Grenzen der
  E-Mobilität».
- **Status:** gemeinsam entschieden (13.12.2026)
- **Entscheid:** Gernot 13.12.2026: «Als Grenze definieren wäre mein Vorschlag» und «Dann würde ich sagen, wenn ich Gäste
  laden lassen will, muss ich Chips haben.» (`~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:46 und 12:51)
- **Quelle:** `~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:46 und 12:51
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch», Regel 2 Schritt 3 (der Rest der Wallbox geht nach
  Kilometern an die privaten Autos ohne Wert; gibt es keines, ist er «nicht zugeordnet (Gast, Verluste)»); Issue #453;
  `docs/EMOBILITAET.md` §7 und `docs/HANDBUCH_BEDIENUNG.md` §3.6a (Punkt «Gastfahrzeug ohne Zahl»); Befund
  `eauto_gast_ohne_zahl` in `eedc/backend/services/daten_checker/emob_fahrzeugart.py`

#### E-5 · Heim-Felder werden seit 4.3.7 nicht mehr überall angeboten

- **Regel:** Ein privates E-Auto ohne Wert in einem der drei Heim-Felder (in keinem Monat, eine 0 ist ein Wert) und ohne
  Zähler an ihnen bekommt die Felder im Monatsabschluss-Formular und in der CSV-Vorlage nicht, wenn eine private Wallbox
  in Betrieb Lade-Daten trägt oder einen Zähler hat. Eine dienstliche Wallbox zählt dabei nicht; ein E-Auto ohne private
  Wallbox behält die Felder. Ein CSV-Import nimmt die Spalten weiter an; nichts wird verworfen. **Seit E-14 gilt der Satz
  nur noch für «Heim: gesamt»:** für «Heim: PV» und «Heim: Netz» am privaten E-Auto geht E-14 vor, auch ohne Wallbox.
- **Status:** gemeinsam entschieden (5.12.2026 · 15.12.2026)
- **Entscheid:** Gernot 5.12.2026 — «Entscheid Gernot 5.12.2026», «Bestätigt Gernot 5.12.2026 (zweite Sitzung)» und
  «Entscheid Gernot 5.12.2026 (Halt P1-H1 der Bau-Sitzung A2)» in Memory `project_eauto_heim_felder_sind_restant.md` ·
  Gernot 15.12.2026 auf die Frage zum E-Auto ohne Wallbox: «Regel gilt auch dort» (`~/.claude/plans/STAND.md` «Laufend»,
  Eintrag 15.12. 13:07)
- **Quelle:** Docstring `eedc/backend/services/emob_heim_felder_angebot.py`; Commit `966ae9ef3` (erstes Release v4.3.7,
  `git tag --contains 966ae9ef3`)
- **Gelesen an:** `eedc/backend/services/emob_heim_felder_angebot.py` (Docstring und `lade_eautos_ohne_heim_felder`)

#### E-6 · Ein Dienstwagen behält die Heim-Felder

- **Regel:** Ein Dienstwagen behält die Heim-Felder immer; der Daten-Checker fragt dort nach dem Eintrag («Heim: gesamt»
  oder «Heim: PV/Netz», notfalls 0).
- **Status:** gemeinsam entschieden (5.12.2026)
- **Entscheid:** Gernot 5.12.2026, Halt P1-H1 der Bau-Sitzung A2 (Memory `project_eauto_heim_felder_sind_restant.md`)
- **Quelle:** Memory `project_eauto_heim_felder_sind_restant.md`
- **Gelesen an:** `eedc/backend/services/daten_checker/emob.py` (Code `emob_dienstwagen_heimladung_fehlt`);
  `eedc/backend/services/emob_heim_felder_angebot.py` (Dienstwagen ausgenommen)

#### E-7 · Der Dienstwagen in der Rechnung

- **Regel:** Ein Dienstwagen zählt nicht in die E-Mob-Ersparnis. Seine Ladekosten sind der eigene Posten «Dienstliche
  Ladekosten»; der PV-Anteil zählt dort zum Netzbezugspreis, nicht zur Einspeisevergütung. In Auswertungen → ROI ist
  die Zeile des Dienstwagens «nicht bewertet» (keine Ersparnis aus der Jahresfahrleistung); eingetragene Kosten bleiben im
  Kapitaleinsatz wie bei jeder nicht bewerteten Zeile. Der HA-Sensor «Ersparnis gegen Benzin» des Dienstwagens zeigt 0
  wie die E-Auto-Seite.
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 6 b (die Sitzung empfahl,
  den Satz zu bestätigen): «Dann kann ich jetzt mit der Änderung zu Punkt 5. zu anderen 8 offenen Entscheidungen =
  Empfehlung freigeben (geänderter Punkt 5!)» — Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 15.12. 10:45) · Gernot 15.12.2026 im Auswahl-Dialog zum Dienstwagen im ROI (gemessen: die Zeile
  zeigte 1470 € im Jahr, die anderen Sichten 0): «ROI „nicht bewertet“, Kosten bleiben» (Eintrag 15.12. 17:21)
- **Quelle:** BERECHNUNGEN «E-Mob-Ersparnis im Cockpit», Hinweis zu dienstlichen E-Autos (N-633; Formel unter
  «Dienstliche Ladekosten»)
- **Gelesen an:** `eedc/backend/core/berechnungen/dienstliche_ladekosten.py` (PV-Teil × `netzbezug_preis_cent`);
  `eedc/backend/services/roi_bewertung.py::eauto_nicht_bewertbar` (fragt zuerst `ist_dienstlich`)

#### E-8 · Jeder E-Auto-Check prüft zuerst, ob es ein Dienstwagen ist

- **Regel:** Jeder neue E-Auto-spezifische Check (Daten-Checker, Plausibilität, Aggregation, Bericht-Filter) prüft
  `ist_dienstlich` zuerst.
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 6 c (die Sitzung empfahl,
  den Satz zu bestätigen): «Dann kann ich jetzt mit der Änderung zu Punkt 5. zu anderen 8 offenen Entscheidungen =
  Empfehlung freigeben (geänderter Punkt 5!)» — Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** Memory `feedback_dienstwagen_alle_checks.md` (Anlass: Melder-PN vom 4.5.2026, Fehlalarm am Dienstwagen)
- **Gelesen an:** `eedc/backend/core/investition_parameter.py::ist_dienstlich`;
  `eedc/backend/services/emob_heim_felder_angebot.py` (filtert damit)

#### E-9 · Die Wallbox trägt keinen eigenen Zähler in der Kapitalrechnung

- **Regel:** In der Kapitalrechnung der Anlage hat die Wallbox keinen eigenen Zähler: die E-Auto-Zeile unterstellt bereits,
  dass zu Hause geladen wurde, ein Wallbox-Posten daneben zählte dieselbe kWh doppelt. Die ROI-Zeile der Wallbox steht ohne
  gepflegtes «Ertrag/Jahr» auf «nicht bewertet»; der Wallbox-Hub behält seine Zahl «zuhause statt öffentliche Säule».
- **Status:** gemeinsam entschieden (1.9.2026)
- **Entscheid:** Gernot 1.9.2026 (N-351): «Es war mein Verständnisfehler, zwanghaft eine Ersparnis der Wallbox zu fordern,
  die sie nicht hat. Wir fassen es ja als E-Mobilität sowieso zusammen.» (Kommentar «ENTSCHIEDEN AM 2026-09-01 (Gernot)» in
  `eedc/backend/api/routes/investitionen/dashboard_wallbox.py`; Memory `project_wallbox_eauto_konzept.md`)
- **Quelle:** Kommentar in `eedc/backend/api/routes/investitionen/dashboard_wallbox.py`
- **Gelesen an:** `eedc/backend/api/routes/investitionen/dashboard_wallbox.py` (Kommentar N-351/N-230 vor der
  Amortisation)

#### E-10 · Abgeleitet wird ein Anteil, nie eine kWh

- **Regel:** Fehlt der PV-Teil der Heimladung, leitet eedc einen Anteil ab und wendet ihn auf die Monatsladung an — nie eine
  kWh. Ein erfasster PV-Wert gewinnt immer, auch eine gepflegte 0.
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 6 d (die Sitzung empfahl,
  den Satz zu bestätigen): «Dann kann ich jetzt mit der Änderung zu Punkt 5. zu anderen 8 offenen Entscheidungen =
  Empfehlung freigeben (geänderter Punkt 5!)» — Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** BERECHNUNGEN «PV-Anteil der Heimladung: gemessen, sonst abgeleitet (ab 2026-08-08, N-141)», Reihenfolge 1
  und 3
- **Gelesen an:** BERECHNUNGEN wie Quelle; Kopf von `eedc/backend/core/berechnungen/pv_anteil_ladung.py`

#### E-11 · Keine rückwirkende Neuberechnung des PV-Anteils

- **Regel:** Tage und Monate, die ohne die Ableitung des PV-Anteils gebildet wurden, werden nicht rückwirkend neu
  gerechnet, auch nicht auf Knopfdruck; `NULL` heißt «keine Aussage».
- **Status:** gemeinsam entschieden (8.8.2026)
- **Entscheid:** Gernot 8.8.2026: «Lass die historischen Werte in der Verantwortung des Benutzers und kümmere dich darum,
  dass es ab jetzt korrekt funktioniert.» (Memory `project_wallbox_eauto_konzept.md`, Phase 5)
- **Quelle:** Memory `project_wallbox_eauto_konzept.md`
- **Gelesen an:** BERECHNUNGEN «PV-Anteil der Heimladung», Absatz «Keine rückwirkende Berechnung»

#### E-11b · PV-Anteil über mehrere Monate nur aus Monaten mit Wert

- **Regel:** Der PV-Anteil der Heimladung über mehrere Monate ist Σ PV ÷ Σ Ladung nur der Monate, in denen der PV-Teil einen
  Wert hat (erfasst, auch 0, oder abgeleitet). Ein Monat ohne Wert zählt weder im Zähler noch im Nenner. Hat kein Monat
  einen Wert, zeigt eedc «—», der HA-Sensor ist «nicht verfügbar». Eine erfasste 0 ist ein Wert und zeigt 0 %.
- **Status:** gemeinsam entschieden (17.12.2026)
- **Entscheid:** Gernot 17.12.2026 zur Halt-Frage (a) des Bauplans N-877 + N-878
  (`~/.claude/plans/bauplan-paeckchen-n877-n878-2026-12-17.md`; Empfehlung der Sitzung: nur Monate mit Wert, E-11:
  `NULL` heißt «keine Aussage»): «Ja, nur Monate mit Wert»
- **Quelle:** Bauplan `~/.claude/plans/bauplan-paeckchen-n877-n878-2026-12-17.md`, Abschnitt N-878, Halt-Frage (a); Fund N-878
- **Gelesen an:** `eedc/backend/services/eauto_wirtschaftlichkeit.py` (`EmobLadungPool.ladung_mit_pv_wert_kwh`,
  `summiere_emob_quelle`, `AutoHeimladung.pv_hat_wert`, `emob_pv_hat_wert_im_monat`); `eedc/backend/services/emob_heimladung_phasen.py`
  (`_ladung_mit_pv_wert`); `EmobFakten.ladung_mit_pv_wert_kwh` (`services/monats_fakten/fakten.py`, `bau.py`); Sichten
  `api/routes/cockpit/uebersicht.py`, `cockpit/komponenten.py`, `aktueller_monat/` (`emob_ladung_mit_pv_wert_kwh`),
  `core/berechnungen/ergebnis.py::falte_zeitraum` (Cockpit → Jahr), `investitionen/dashboard_wallbox.py`,
  `investitionen/dashboard_eauto.py`, `ha_export/investition_sensoren.py` (`e_auto_pv_anteil_prozent`),
  `services/pdf/builders/jahresbericht.py`, `api/routes/monatsdaten_aggregiert.py` und `api/routes/monatsdaten.py`
  (Spalte «Wallbox PV-Anteil», `wallbox_ladung_mit_pv_wert_kwh`), `services/monats_fakten/ableitungen.py::ist_pv_ladeanteil_prozent`
  (IST-Anteil der ROI-Prognose; ohne Monat mit Wert `None`, dann der Vorgabewert in `investitionen/roi_standalone.py`);
  Tests `eedc/backend/tests/test_emob_pv_anteil_sichten_symmetrie.py`, `eedc/backend/tests/test_p433_2b_k4_fahrt_pvanteil.py`

#### E-12 · In die Community geht kein geschätzter Wert

- **Regel:** Die Community-Sendung trägt bei der Heimladung Messwerte (`eauto_summe_gemessen`, `wallbox_summe_gemessen`),
  keine Schätzung und keinen abgeleiteten PV-Anteil.
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 6 e (die Sitzung empfahl,
  den Satz zu bestätigen): «Dann kann ich jetzt mit der Änderung zu Punkt 5. zu anderen 8 offenen Entscheidungen =
  Empfehlung freigeben (geänderter Punkt 5!)» — Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** BERECHNUNGEN «PV-Anteil der Heimladung», Punkt «Community-Payload» (F-16)
- **Gelesen an:** `eedc/backend/services/community_service.py` (Kommentar F-16 und Bau von `eauto_ladung_gesamt_kwh`)

#### E-13 · Am Community-Server kommt die Heimladung des E-Autos von der Wallbox

- **Regel:** Für Anlagen mit letzter Sendung ab dem 27.9.2026: trägt eine Monatszeile eine E-Auto-Ladung und einen
  Wallbox-Wert über 0, ist der Wallbox-Wert die Heimladung (Ladung = Wallbox + Extern, PV-Teil = PV-Teil der Wallbox); hat
  die Anlage eine Wallbox, die Zeile aber weder Wallbox-Wert noch Heimladung am E-Auto, zählt sie für «Verbrauch je 100 km»
  nicht; sonst gilt die Zeile wie gesendet. Trägt eine Zeile das Feldpaar «Ladung je 100 km» (E-20), geht das
  Paar vor (16.12.2026; gebaut im Community-Repo mit Commit `78f7f2d`, der mit dem Add-on-Release hinausgeht, das das
  Paar sendet).
- **Status:** gemeinsam entschieden (13.12.2026)
- **Entscheid:** Gernot 13.12.2026: «Ja, aber ggf. bei Änderungen in den apps berücksichtigen» — Gernot folgt der
  Empfehlung der Sitzung (`~/.claude/plans/STAND.md` «Laufend», Eintrag 13.12. 11:04); gebaut im Community-Repo, Commit
  `34c7d7c`, gepusht auf Gernots Wort (Eintrag 13.12. 11:38)
- **Quelle:** `eedc-community/backend/core/mengen_plausibel.py`, Modul-Docstring und Abschnitt «Quelle der E-Auto-Ladung»
- **Gelesen an:** `eedc-community/backend/core/mengen_plausibel.py` (Regel 1–3, `STICHTAG_HEIMLADUNG_WALLBOX`)

#### E-14 · «Heim: PV» und «Heim: Netz» am privaten E-Auto sind keine Eingabefelder

- **Regel:** «Heim: PV» und «Heim: Netz» am privaten E-Auto sind keine Eingabefelder: kein Sensor, kein MQTT-Topic, nicht im
  Monatsabschluss, nicht in der CSV-Vorlage. Wer den PV-Teil von Hand kennt, trägt ihn an der Wallbox ein («Ladung PV»).
  Gespeicherte Werte bleiben gültig und in ihrem Monat sichtbar, kein Monat wird neu gerechnet; ein CSV-Import alter Dateien
  nimmt die Spalten weiter an, ebenso eine gespeicherte Vorlage des Custom-Imports. Gesperrt ist das Neu-Anlegen; eine
  bestehende Zuordnung zählt auf allen Wegen weiter, bis der Anwender sie auf «Keine» stellt — der Daten-Checker nennt sie
  mit Lösungsweg (`eauto_heim_pv_netz_zuordnung`). Die Regel gilt auch für ein Auto ohne Wallbox: der PV-Teil wird dann aus
  dem PV-Anteil des Tages abgeleitet (E-10), und wer Werte der Ladeseite hat, legt sie als Wallbox an. Der Satz verschärft
  E-4 und geht E-5 für diese beiden Felder vor. Ein Dienstwagen behält die Felder (E-6).
- **Status:** gemeinsam entschieden (13.12.2026 · 14.12.2026 · 15.12.2026)
- **Entscheid:** Gernot 13.12.2026: «"Handeingabe", wenn möglich, nur noch für externes Laden.» (`~/.claude/plans/STAND.md`
  «Laufend», Eintrag 13.12. 12:33) · Gernot 14.12.2026: «Heim-Felder: über Daten-Checker» (bestehende Zuordnungen und
  Werte; Eintrag 14.12. 07:31)
  · Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 1: Gernot folgt der Empfehlung der Sitzung
  (Eintrag 15.12. 10:45); zum Auto ohne Wallbox: «Regel gilt auch dort» (Eintrag 15.12. 13:07). Dass eine bestehende
  Zuordnung bis «Keine» weiter zählt, ist Halt-Entscheid des Masters vom 15.12.2026 nach Gernots Satz vom 14.12.
  (Eintrag 15.12. 11:30), Gernot am 15.12. gemeldet
- **Quelle:** Konzept-Seite «E-Mobilität abschließen» vom 15.12.2026, Entscheidung 1 (Quelle
  `~/claude/eedc-werkzeug-daten/erhebungen/emob-abschluss-2026-12-15/konzept-seite/index.html`)
- **Gelesen an:** `eedc/backend/core/field_definitions/heimladung.py::pv_netz_ohne_eingabe` (die eine Stelle der Regel);
  `eedc/backend/services/emob_heim_felder_angebot.py`; `eedc/backend/services/daten_checker/emob_heim_zuordnung.py`;
  `docs/daten-checker/eauto_heim_pv_netz_zuordnung.md`; Master 15.12.2026: in acht
  Datenbank-Kopien mit 15 E-Autos trägt kein Auto einen Sensor an einem der beiden Felder (eigene Anlage, Lab, Demo-Daten —
  keine Aussage über Anwender)

#### E-15 · Die Fahrzeugart am E-Auto: Elektroauto, Plug-in-Hybrid, Gastfahrzeug

- **Regel:** Am E-Auto gibt es die Auswahl «Fahrzeugart» mit drei Werten; einen eigenen Investitions-Typ für Hybrid oder
  Gast gibt es nicht. **Elektroauto:** wie bisher. **Plug-in-Hybrid:** eedc führt die geladenen kWh; das Kilometer-Feld
  heißt «Elektrisch gefahrene km», und nur wenn es Werte hat, gibt es Verbrauch je 100 km und E-Mob-Ersparnis (E-16).
  **Gastfahrzeug:** nur geladene kWh — keine Kilometer-Felder, kein Verbrauch je 100 km, keine E-Mob-Ersparnis, nicht in
  der Kapitalrechnung; seine Ladung zählt als Verbrauch der Wallbox, nicht zur Heimladung der eigenen Autos. Der Schalter
  «Dienstwagen» bleibt daneben (ein Dienstwagen kann ein Hybrid sein). Jede Prüfung am E-Auto fragt neben `ist_dienstlich`
  (E-8) die Fahrzeugart. Ein Gastfahrzeug trägt keine Kosten: das Speichern mit Anschaffungs-, Alternativ- oder
  Betriebskosten wird abgewiesen, das Formular zeigt beim Gast keine Kostenfelder; kommt ein Gast mit Kosten über einen
  Import herein, meldet es der Daten-Checker mit Lösungsweg (bis dahin zählen sie mit). Ein Gastfahrzeug kann nicht
  zugleich Dienstwagen sein.
- **Status:** gemeinsam entschieden (14.12.2026 · 15.12.2026)
- **Entscheid:** Gernot 14.12.2026: «Gastfahrzeug: Geladene kWh als Summe ggf. pro Tag, keine KM-Stand, Kein Verbrauch
  100km, keine E-Mob-Ersparnis (gehört dem Gast).» (`~/.claude/plans/STAND.md` «Laufend», Eintrag 14.12. 09:19) · Gernot
  15.12.2026 auf die Empfehlung der Sitzung «kein eigener Investitions-Typ, aber eine Auswahl Fahrzeugart am E-Auto»: «Ich
  stimme zu» (Eintrag 15.12. 10:41) · Gernot 15.12.2026 im Auswahl-Dialog zur Kapitalrechnung (gemessen: Kosten eines
  Gastfahrzeugs zählen an mindestens sieben getrennten Rechenstellen): «Gast trägt keine Kosten» (Eintrag 15.12. 17:21)
- **Quelle:** Konzept-Seite «E-Mobilität abschließen» vom 15.12.2026, Entscheidung 3; Issue #453 (Gäste-Auto mit eigener
  Ladekarte, ohne Kilometer)
- **Gelesen an:** `eedc/backend/services/eauto_wirtschaftlichkeit.py::berechne_eauto_ersparnis` (am Stand `b71340b99`: ohne
  Kilometer ist die Ersparnis = −Stromkosten, für ein Elektroauto richtig, für einen Gast falsch);
  `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/EAutoFelder.tsx` (am Stand `b71340b99`: Schalter
  «Dienstwagen», Abschnitt «Plug-in-Hybrid»); Master 15.12.2026, Suche ohne Tests: der Typ `e-auto` steht im Backend an 224
  Stellen in 80 Dateien, im Frontend an 42 Stellen in 29 Dateien. Die Rechnung ist mit Commit `5e5f37173` gebaut
  (`eedc/backend/core/investition_parameter.py`: `fahrzeugart`, `ist_gast_eauto`, `gast_kosten_fehler`); Formular, Befund und
  Zeilen der Sichten sind mit Commit `bef708f2e` gebaut:
  `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/EAutoFelder.tsx` (Auswahl «Fahrzeugart»; beim
  Gastfahrzeug keine Kilometer- und keine Kostenfelder), `eedc/backend/services/daten_checker/emob_fahrzeugart.py` (Befunde
  `eauto_gast_mit_kosten`, `eauto_gast_ohne_zahl`), `eedc/frontend/src/lib/emobRestGast.ts` (Zeile «Gastfahrzeuge»)

#### E-16 · Beim Plug-in-Hybrid schätzt eedc keinen Fahranteil

- **Regel:** eedc schätzt beim Plug-in-Hybrid nichts: kein Fahranteil in Prozent, kein Rückfall «100 % elektrisch», keine
  Ableitung elektrischer Kilometer aus Fahrverbrauch und gepflegtem Verbrauch je 100 km, kein Kraftstoff-Posten. Liefert das
  Fahrzeug elektrisch gefahrene Kilometer als eigenen Wert, rechnet eedc es damit wie ein Elektroauto; sonst führt eedc nur
  seine Ladung (E-15). Ein bestehender Hybrid (gepflegter «Eigener Verbrauch (L/100 km)») bekommt die Fahrzeugart
  «Plug-in-Hybrid»; seine Kilometer vom Gesamt-Kilometerstand zählen nicht mehr, der Daten-Checker nennt den Weg;
  gepflegte und gespeicherte Werte bleiben gespeichert. Grenze: eedc prüft nicht, ob ein Kilometer-Sensor nur elektrische
  Kilometer zählt, und erkennt keinen Hybrid, der als «Elektroauto» geführt wird.
- **Status:** gemeinsam entschieden (14.12.2026 · 15.12.2026)
- **Entscheid:** Gernot 14.12.2026: «Plugin-Hybrid hat eine Schätzung, die imo nicht sinnvoll ist … Entweder er liefert alle
  notwendigen Werte separat, die die elektrischen Fahrwerte betrifft und kann als e-Auto geführt werden oder die Werte
  werden nicht berechnet.» (`~/.claude/plans/STAND.md` «Laufend», Eintrag 14.12. 09:19) · Gernot 15.12.2026: «Ich stimme
  zu» (Fahrzeugart, Eintrag 15.12. 10:41) und Freigabe mit dem geänderten Punkt 5 (Eintrag 15.12. 10:45)
- **Quelle:** Konzept-Seite «E-Mobilität abschließen» vom 15.12.2026, Entscheidung 5; Issue #331 und Discussion #330
  (Anlass des Hybrid-Baus vom August 2026)
- **Gelesen an:** `core/berechnungen/phev_anteil.py::teile_fahrleistung` am Stand `b71340b99` (drei Wege: gerechnet aus dem
  Fahrverbrauch, geschätzt aus dem Prozentwert, sonst 100 % elektrisch — die Datei ist mit der Stufe «Fahrzeugart in der
  Rechnung» am 15.12.2026 entfernt, Gernots Go vom selben Tag); `eedc/backend/core/investition_parameter.py` (`fahrzeugart`,
  `km_des_monats`); `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/EAutoFelder.tsx` (am Stand `b71340b99`:
  Felder «Eigener Verbrauch (L/100 km)» und «Elektrischer Fahranteil (%)»; mit Commit `bef708f2e` entfernt, das
  Kilometer-Feld heißt beim Hybrid «Elektrisch gefahrene km»);
  `eedc/backend/services/eauto_wirtschaftlichkeit.py::fahrzeugart_aus_altbestand` (bestehender Hybrid, dieselbe Regel beim
  Start und in POST/PUT der Investition); `eedc/backend/services/daten_checker/emob_fahrzeugart.py` (Befund
  `eauto_hybrid_km_bestaetigen`)

#### E-17 · Der Rest der Wallbox heißt «Nicht zugeordnet» und ist sichtbar

- **Regel:** Was die Wallbox geladen hat und kein Auto trägt, steht als eigene Zeile «Nicht zugeordnet» im Block
  E-Mobilität von Monat und Jahr und im Wallbox-Hub. Es zählt als Verbrauch, nicht in die E-Mob-Ersparnis. Die Zeile heißt
  nicht «Gast»: der Rest enthält auch Ladung, die evcc nicht als Ladevorgang erfasst hat, und Unterschiede zwischen zwei
  Zählern.
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 4: Gernot folgt der Empfehlung
  der Sitzung (`~/.claude/plans/STAND.md` «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** Konzept-Seite «E-Mobilität abschließen» vom 15.12.2026, Entscheidung 4
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch», Regel 2 Schritt 3 und Regel 9;
  `eedc/backend/services/monats_fakten/fakten.py` (`EmobFakten.rest_pv_kwh`, `rest_netz_kwh`, `rest_zugeordnet` — am Stand
  `b71340b99` gerechnet, von keiner Sicht gezeigt); gebaut mit den Commits `5e5f37173` und `bef708f2e`:
  `eedc/backend/services/monats_fakten/ableitungen.py::emob_nicht_zugeordnet_und_gast` (sechs Antwortfelder),
  `eedc/frontend/src/lib/emobRestGast.ts` (Zeilen «Nicht zugeordnet» und «Gastfahrzeuge»), Karte «Weitere Ladung an der
  Wallbox» in `eedc/frontend/src/v4/komponentenAdapter.tsx` und `eedc/frontend/src/v4/KomponentenSektionen.tsx`

#### E-18 · Drei benannte Näherungen der E-Mobilität bleiben

- **Regel:** Drei Näherungen bleiben, jede in Oberfläche oder Daten als Näherung gekennzeichnet: (a) ist über die
  Heimladung nichts bekannt (kein Wert, keine Quelle, keine Wallbox mit Wert), zählt der Fahrverbrauch des Autos als
  Schätzung der Heimladung; (b) fehlt der Fahrverbrauch, rechnet eedc den Verbrauch je 100 km aus der Ladung («Näherung
  über die Ladung»); (c) der abgeleitete PV-Anteil aus den Stundenwerten (E-10).
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 zur Konzept-Seite «E-Mobilität abschließen», Entscheidung 7: Gernot folgt der Empfehlung
  der Sitzung (`~/.claude/plans/STAND.md` «Laufend», Eintrag 15.12. 10:45)
- **Quelle:** Konzept-Seite «E-Mobilität abschließen» vom 15.12.2026, Entscheidung 7
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch», Regel 1; BERECHNUNGEN zum Verbrauch je 100 km (N-873);
  BERECHNUNGEN «PV-Anteil der Heimladung: gemessen, sonst abgeleitet»

#### E-19 · Fahrzeugart in der Rechnung: sechs Sätze

- **Regel:** (1) Ein Plug-in-Hybrid ohne elektrische Kilometer bleibt Empfänger des Rests der Wallbox wie jedes private Auto
  (Verteilung nach Kilometern, ohne Kilometer zu gleichen Teilen); er zeigt Ladung, aber keine Ersparnis und keinen
  Verbrauch. Steht seine Ladung dadurch bei einem anderen Auto mit Kilometern, sagt es ein Hinweis im Daten-Checker mit dem
  Weg «Zahl je Auto an Heim: gesamt». (2) Ein Gastfahrzeug ist nie Empfänger des Rests; trägt es eine Zahl je Auto («Heim:
  gesamt»), wird sie vom Rest abgezogen wie beim Dienstwagen mit eigener Zahl und steht neben der Heimladung der eigenen
  Autos; ohne Zahl ist es wirkungslos (E-4c) und der Daten-Checker sagt es. Die Community-Sendung zieht den Gast ab wie den
  Dienstwagen. Hat die Anlage nur ein Gastfahrzeug und kein eigenes Auto, zählt die Wallbox wie bisher als das eigene Auto.
  (3) Fehlt beim Hybrid der Kilometer-Wert eines Monats, gibt es keine Ersparnis und keinen Verbrauch; eine eingetragene 0
  rechnet wie beim Elektroauto (Ersparnis = −Stromkosten). Ein solcher Monat zählt auch nicht in die CO₂-Bilanz der
  E-Mobilität («CO₂ wie Geld»), und seine externen Ladekosten ziehen in keiner Sicht eine Ersparnis ab. (4) Die
  Kilometer eines bestehenden Hybrids zählen erst ab dem
  Monat, in dem der Anwender die Zuordnung ändert oder bestätigt; seine früheren Monate zeigen keine Ersparnis und keinen
  Kraftstoff-Posten mehr (die Zahlen werden beim Anzeigen gerechnet; gespeichert bleibt alles). (5) Dass der
  Kilometer-Sensor nur elektrische Kilometer zählen darf, steht als Text am Feld, nicht als Befund — der Daten-Checker
  kennt kein Quittieren. (6) «Jahresfahrleistung» meint beim Hybrid die elektrische Fahrleistung; bleibt sie leer, gibt es
  keine Prognose. Die gespeicherte Jahresfahrleistung eines bestehenden Hybrids rechnet die Prognose ab der Umstellung
  sofort als elektrische; der Anwender passt sie an (Text am Feld, Changelog).
- **Status:** gemeinsam entschieden (15.12.2026)
- **Entscheid:** Gernot 15.12.2026 im Auswahl-Dialog zu den sechs Regeln für den Bauplan «Fahrzeugart»: «Ja, alle sechs» —
  Gernot folgt der Empfehlung der Sitzung (`~/.claude/plans/STAND.md` «Laufend», Eintrag 15.12. 13:07) · Gernot
  15.12.2026 im Auswahl-Dialog nach der Nachmessung: zum CO₂ eines Hybrid-Monats ohne Kilometer-Wert «CO₂ wie Geld»; zur
  Prognose des bestehenden Hybrids «Sofort weiterrechnen» — gegen die Empfehlung der Sitzung «keine Prognose bis zur
  Bestätigung» (Eintrag 15.12. 17:21)
- **Quelle:** Analyse `~/claude/eedc-werkzeug-daten/erhebungen/emob-abschluss-2026-12-15/analyse-fahrzeugart-bauplan.md`,
  Abschnitte A, B und D (Bau-Sitzung 15.12.2026)
- **Gelesen an:** `eedc/backend/services/emob_heimladung_phasen.py::_rest_an_die_autos` (Rest nach Kilometern, ohne Kilometer
  zu gleichen Teilen); Messung `analyse-fahrzeugart/mess-lagen-ergebnis.json`, vom Master nachgelesen (ein Auto ohne
  Kilometer: 200 kWh, Ersparnis −60,00; Auto A mit 1000 km neben B ohne: A 200, B 0, kein Befund; B mit «Heim: gesamt» 50: A
  150, B 50); `eedc/backend/services/eauto_wirtschaftlichkeit.py::berechne_eauto_ersparnis`. Die Rechnung ist mit Commit
  `5e5f37173` gebaut: `eedc/backend/core/investition_parameter.py` (`km_des_monats`, `km_der_verteilung` — ein Hybrid ohne
  erfasste Kilometer zählt bei der Verteilung des Rests ohne Kilometer, `km_zaehlen_ab`);
  `eedc/backend/services/monats_fakten/ableitungen.py` (`extern_euro_der_ersparnis`, `emob_ladung_der_co2_bilanz`); Befunde
  und Text am Feld sind mit Commit `bef708f2e` gebaut: `eedc/backend/services/daten_checker/emob_fahrzeugart.py` (Befunde
  `eauto_ladung_bei_anderem_auto`, `eauto_gast_ohne_zahl`, `eauto_hybrid_km_bestaetigen`),
  `eedc/backend/core/field_definitions/registry.py` (Hinweis am Kilometer-Feld: beim Plug-in-Hybrid nur die elektrisch
  gefahrenen Kilometer), `eedc/backend/core/investition_parameter.py` (`km_des_tages`)

#### E-20 · Community: «Ladung je 100 km» ist ein eigenes Feldpaar der Sendung

- **Regel:** Die Community-Sendung trägt je Monat ein eigenes Feldpaar für «Ladung je 100 km» (kWh und km): je privatem Auto
  mit Kilometern und Energie die Heimladung — die Zahl je Auto an «Heim: gesamt» oder sein Teil vom Rest der Wallbox, nie die
  Schätzung aus dem Fahrverbrauch — plus Extern, geteilt durch die Kilometer dieser Autos. Der Fahrverbrauch ersetzt die
  Ladung nicht; die bisherigen Felder der Sendung bleiben. Der Rest der Wallbox ist die Differenz zweier Messwerte, keine
  Schätzung (E-12). Die Fassung, die das Paar kennt, sendet es in jedem Monat einer Anlage mit E-Auto, 0/0 heißt «kein Wert».
  Der Server rechnet mit dem Paar, wo eine Zeile es trägt; Zeilen ohne Paar behalten die Regel E-13, bis die Anlage neu
  sendet. Kein Auto wird wegen unsicherer Zuordnung aus dem Paar genommen: die Community-Werte sind so gut wie die Eingaben
  der Anwender, grobe Ausreißer fängt der Median. Im Community-Reiter des Add-ons heißt die Zahl «Ladung je 100 km» mit dem
  Hinweis «mit Ladeverlusten».
- **Status:** gemeinsam entschieden (13.12.2026 · 16.12.2026)
- **Entscheid:** Gernot 13.12.2026 zur Regel des Feldpaars: «1. OK, Empfehlung» (Fundregister N-874, Feld `entscheid`) ·
  Gernot 16.12.2026 im Auswahl-Dialog: zu Zeilen ohne Paar «Alte Regel bis neu gesendet»; zur Frage, ob ein Auto mit unklarer
  Heimladung herausfällt, «Nein, wörtlich wie am 13.12.» — gegen die Empfehlung der Sitzung; zur Beschriftung: «Wegen mir
  umbenennen, aber du verzettelst dich gerade in theoretischen Sonderfällen. Wir können nicht garantieren, dass alle Benutzer
  alles richtig eingestellt und eingegeben haben. Die Community Werte sind genauso gut oder schlecht, wie die Eingaben der
  Benutzer. Grobe Ausreisser können wir filtern (Median, ...) mehr nicht aber auch nicht weniger.»
  (`~/.claude/plans/STAND.md` «Laufend», Einträge vom 16.12.)
- **Quelle:** Fundregister `~/.claude/plans/fundregister.yaml`, N-874; Bauplan
  `~/claude/eedc-werkzeug-daten/erhebungen/emob-abschluss-2026-12-15/stufe4/bauplan-stufe-4.md` (Bau-Sitzung 16.12.2026)
- **Gelesen an:** gebaut im Add-on mit Commit `d325c7e9f`: `eedc/backend/services/monats_fakten/ableitungen.py`
  (`eauto_ladung_je_100km_des_fakts` — ruft `eauto_effizienz_monat` aus `eedc/backend/core/berechnungen/emob.py` ohne
  Fahrverbrauch), `eedc/backend/services/community_service.py` (`_feldpaar_ladung_je_100km`, Felder
  `eauto_verbrauch_basis_kwh` und `eauto_verbrauch_basis_km`), `eedc/backend/services/community_nachsenden.py`
  (der Lauf nach dem Update, seit C-6 je Version), Beschriftung in `eedc/frontend/src/pages/community/`; gebaut im Community-Repo mit Commit `78f7f2d`
  (`eedc-community/backend/core/mengen_plausibel.py`), der mit dem Add-on-Release hinausgeht; Messung der Bau-Sitzung
  `stufe4/mess/tabelle-s4.txt` und `stufe4/sb/tabelle-sb.txt`, vom Master gelesen (Lage des Melders #453: Seite 37,5,
  Paar 35,7, Add-on 35,7; 50 Lage-Monate «ungleich: 0»)

### Verbotene Wendungen

- «das Auto misst»
- «Zähler am Auto»
- «Zähler am E-Auto»
- «eigene Messung des Autos»
- «eigenen Messung des Autos»
- «Auto mit eigener Messung»
- «Autos mit eigener Messung»
- «gemessene Autos»
- «am Auto gemessen»
- «Messung am Auto»

## Bereich: Wärme/Klima

### Karten-Zeilen

- Wärmepumpe-Hub

### Pfade

- `eedc/frontend/src/v4/WaermepumpeHubBloecke.tsx`
- `eedc/frontend/src/v4/waerme*.ts`
- `eedc/frontend/src/v4/WaermeVerlaufChart.tsx`
- `eedc/frontend/src/v4/wpFunktionsGruppen.ts`
- `eedc/frontend/src/components/komponenten/ueberblick/waermePanoramaAnker.ts`
- `eedc/frontend/src/components/forms/sections/InvestitionTypFelder/WaermepumpeFelder.tsx`
- `eedc/frontend/scripts/check-cop-roh.mjs`
- `eedc/backend/api/routes/investitionen/dashboard_waermepumpe.py`
- `eedc/backend/api/routes/energie_profil/waerme.py`
- `eedc/backend/services/waermepumpe_*.py`
- `eedc/backend/services/waerme_klima_block.py`
- `eedc/backend/services/waerme_verteilung.py`
- `eedc/backend/services/wp_wirtschaftlichkeit.py`
- `eedc/backend/services/energie_profil/waerme_*.py`
- `eedc/backend/services/daten_checker/waermepumpe.py`
- `eedc/backend/services/daten_checker/wp_tarif.py`
- `eedc/backend/services/daten_checker/kuehl_zaehler.py`
- `eedc/backend/services/monats_fakten/fakten_wp.py`
- `eedc/backend/core/berechnungen/waermepumpe_kennzahl.py`
- `eedc/backend/core/berechnungen/waerme_verteilung.py`
- `eedc/backend/core/berechnungen/waerme_vorschlag.py`
- `eedc/backend/core/berechnungen/heizgradtage.py`
- `eedc/backend/core/berechnungen/betriebsart_gemessen.py`
- `eedc/backend/core/berechnungen/modus_split.py`
- `eedc/backend/core/field_definitions/wp_strom.py`
- `eedc/backend/tests/test_wp_*.py`
- `eedc/backend/tests/test_waerme_*.py`
- `eedc/backend/tests/test_soll_waerme_klima_*.py`
- `eedc/backend/tests/test_263_*.py`
- `eedc/backend/tests/test_p12_*.py`
- `eedc/backend/tests/test_rf17_wp_hub_faelle.py`
- `eedc/backend/tests/test_rf26_klima_modus_faelle.py`
- `docs/HANDBUCH_WAERME_KLIMA.md`
- `docs/KONZEPT-WAERME-KLIMA.md`
- `docs/KONZEPT-263-klima-split.md`
- `docs/daten-checker/wp_*.md`
- `docs/daten-checker/klima_*.md`

### Regeln

#### WK-1 · Mengen werden summiert, Kennzahlen gehören einem Gerät (E1)

- **Regel:** Mengen (Strom, Wärme) werden über die Geräte summiert; eine Kennzahl wie die Arbeitszahl gehört einem Gerät.
  Ein Quotient über Geräte mit verschiedener Grundgesamtheit beschreibt kein Gerät der Anlage und wird anlagenweit mit Grund
  gesperrt. Grund: `Σ Wärme ÷ Σ Strom` ist nur dann die Kennzahl der Summe, wenn Zähler und Nenner dieselbe Grundgesamtheit
  beschreiben.
- **Status:** gemeinsam entschieden (26.8.2026)
- **Entscheid:** Gernot folgt der Empfehlung der Sitzung am 26.8.2026 («E1 war meine Empfehlung; Gernot ist ihr am 26.08.
  gefolgt», Memory `project_waerme_klima_abgrenzungen.md` §3)
- **Quelle:** Memory `project_waerme_klima_abgrenzungen.md` §3
- **Gelesen an:** BERECHNUNGEN «3.5b-E1b», Absatz «E1 ist damit nicht aufgeweicht»;
  `eedc/backend/core/berechnungen/waermepumpe_kennzahl.py::arbeitszahl`

#### WK-2 · Die Systemarbeitszahl ist die Zahl der Anlage

- **Regel:** Für die Anlage gibt es eine eigene, anders benannte Größe, die Systemarbeitszahl (Σ gemessene Wärme aller
  Wärmeerzeuger ÷ (Σ Strom − Kühlstrom)). Steht Strom ohne Wärmemessung im Nenner, ist sie eine untere Schranke und wird mit
  «≥» gezeigt; in der Gegenrichtung (Wärme ohne ihren Strom) wird mit Grund gesperrt.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «3.5b-E1b Die Systemarbeitszahl der Wärmeerzeugung» (14.09.2026)
- **Gelesen an:** BERECHNUNGEN wie Quelle; `eedc/backend/core/berechnungen/waermepumpe_kennzahl.py::systemarbeitszahl`

#### WK-3 · Eine Arbeitszahl entsteht nur im Layer

- **Regel:** Ein Quotient aus Wärme und Strom wird nur in `core/berechnungen/waermepumpe_kennzahl.py` gebildet; jede Sicht
  liest das Ergebnis samt Grund (`.wert` und `.grund`).
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** ADR-002 «P12» (`docs/ADR-002-WURZELMUSTER.md`); `npm run check:cop-roh`
- **Gelesen an:** ADR-002 P12; `eedc/frontend/package.json` (`check:cop-roh` → `scripts/check-cop-roh.mjs`)

#### WK-4 · Aus gerechneter Wärme wird nie eine Arbeitszahl

- **Regel:** Gerechnete (abgeleitete) Wärme wird nie durch Strom geteilt — heraus käme die gepflegte Effizienz. Mit Preis,
  Wirkungsgrad oder CO₂-Faktor multipliziert werden darf sie, mit Kennzeichnung. Die Sperre hängt am Wert, nicht an der
  Bauart.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «3.5c Abgeleitete Heizwärme und die JAZ-Sperre»
- **Gelesen an:** BERECHNUNGEN wie Quelle (Tabelle «teilt» / «multipliziert», `WpFakten.jaz_belastbar`)

#### WK-5 · Gerechnete Wärme nur aus gepflegter Effizienz

- **Regel:** Wärme wird nur aus einer gepflegten Effizienz gerechnet, nie aus dem Vorgabewert (`jaz: 3.5`); gemessene Wärme
  schlägt gerechnete.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «3.5c Abgeleitete Heizwärme und die JAZ-Sperre»
- **Gelesen an:** BERECHNUNGEN wie Quelle; `eedc/backend/core/investition_parameter.py` (Vorgabe `"jaz": 3.5`)

#### WK-6 · Der Gesamtzähler ist die Strommenge eines Geräts

- **Regel:** Ist ein Gesamtzähler des Geräts gepflegt, ist er die Strommenge (K1); jede Aufteilung steht unter ihm, nie an
  seiner Stelle, und was er mehr misst, zählt zu Strom, Kosten, CO₂ und Arbeitszahl-Nenner.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN Abschnitt 3.5, Kasten «Die Strommenge eines Geräts — der Gesamtzähler ist die Menge (K1/K3)»
- **Gelesen an:** BERECHNUNGEN wie Quelle; `eedc/backend/core/field_definitions/wp_strom.py::wp_strom_aufteilung`

#### WK-7 · Ein fehlender Wert nennt seinen Grund; Zeit ist nicht additiv

- **Regel:** Ein fehlender Wert nennt seinen Grund, und der Grund wird hergeleitet, nie behauptet (W-18). Zeit ist nicht
  additiv: über Tage summiert, über Geräte das Maximum (W-17).
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «3.5e Anzeige-Regeln der Betriebsart-Aufteilung (W-17 · W-17b · W-18)»
- **Gelesen an:** BERECHNUNGEN wie Quelle (`core/tageswert_grund.py`, `abdeckung_ueber_geraete`)

#### WK-8 · Eine Lüftungsanlage wird kein eigener Gerätetyp

- **Regel:** Eine Lüftungsanlage bekommt keinen eigenen Investitionstyp; der Weg ist ein Sonstiges-Verbraucher.
- **Status:** gemeinsam entschieden (23.12.2026)
- **Entscheid:** Gernot 23.12.2026 in der Master-Sitzung zur vorgelegten Regel: «WK-8 ja» (Memory
  `project_waerme_klima_abgrenzungen.md` §1, Nachtrag 23.12.2026). Sein früherer Satz dazu: «Lüftungsanlage möchte ich
  auch nicht noch einbauen. Die Lösung über Sonstige-Verbraucher ist OK.»
- **Quelle:** Memory `project_waerme_klima_abgrenzungen.md` §1 (der frühere Satz, dort ohne Tagesdatum; Anlass: Forum nach
  dem Release v4.0.29 vom 27.8.2026)
- **Gelesen an:** Memory wie Quelle (Begründung am Code dort: die Betriebsart-Ströme kürzten über `funktionsfremd_kwh` den
  Nenner der Arbeitszahl)

#### WK-9 · Ein Icon-Wechsel je Betriebsmodus nur im Energiefluss

- **Regel:** Ein Icon-Wechsel je Betriebsmodus gibt es nur im Energiefluss-Bild unter *Cockpit → Live*, nicht am
  allgemeinen Komponenten-Icon (`lib/komponentenStyle.ts`).
- **Status:** gemeinsam entschieden (27.8.2026)
- **Entscheid:** Gernot 27.8.2026: «Wenn ein icon-Wechsel je nach Betriebsmodus, dann nur im Cockpit Live Energiefluss
  svg.» (Memory `project_waerme_klima_abgrenzungen.md` §2; Datum aus Issue #398 «Eingegrenzt (Entscheid Maintainer,
  2026-08-27)»)
- **Quelle:** GitHub-Issue #398, Punkt 3
- **Gelesen an:** Issue #398 (Text des Issues, gelesen 13.12.2026)

#### WK-10 · Die Fachfrage auf Wärme/Klima verantwortet die Sitzung

- **Regel:** Auf der Fläche Wärme/Klima definiert die Sitzung das Soll und liefert Gernot zu jedem Umsetzungsschritt eine
  Entscheidungsvorlage mit Empfehlung; Maßstab sind Qualität, Vollständigkeit und Zukunftsfähigkeit.
- **Status:** gemeinsam entschieden (26.8.2026 · 2.10.2026)
- **Entscheid:** Gernot 26.8.2026: «… dass du weitestgehend selbständig ein neues soll-waerme-klima.md definieren musst und
  du mir bitte immer Empfehlungen für Entscheidungsvorlagen mitliefern musst bei der Umsetzung, die den Vorgaben Qualität,
  Vollständigkeit, Zukunftsfähigkeit entsprechen.» · Gernot 2.10.2026: «Das Wärme/Klima Thema hatte ich vollständig in deine
  Fachverantwortung übergeben!!!» (Memory `feedback_waerme_klima_gernot_hat_keine_anlage.md`)
- **Quelle:** Memory `feedback_waerme_klima_gernot_hat_keine_anlage.md`
- **Gelesen an:** Memory wie Quelle

#### WK-11 · Eine Regel begründet sich an der Kategorie, mit technischem Grund

- **Regel:** Eine Wärme/Klima-Regel wird an der Kategorie mit ihrem technischen Grund begründet, nie am Beispiel eines
  Melders; «Entscheid Gernot» ist die Abnahme, nicht die Begründung. Umfang, Reihenfolge und Zeitpunkt entscheidet Gernot.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** Memory `feedback_regel_gilt_der_kategorie_nicht_dem_beispiel.md` (Gernots Korrekturen vom 1.9. und 3.9.2026
  betrafen Sonstige Erzeuger), `feedback_regel_mit_technischem_grund_ablegen.md`,
  `feedback_waerme_klima_gernot_hat_keine_anlage.md` (Lesart der Sitzung)
- **Gelesen an:** Memory wie Quelle

#### WK-12 · Die Bezeichnung der Arbeitszahl nennt ihren Zeitraum

- **Regel:** Sichtbare Texte nennen die Arbeitszahl (Wärme ÷ Strom) nach dem Zeitraum, über den sie gerechnet ist:
  «Arbeitszahl» an einem Tag, einem Monat, über die ganze Laufzeit (Gesamt) und je Funktion («Arbeitszahl Heizen /
  Warmwasser / Kühlen», «Arbeitszahl ohne Zusatzheizung»), «Saison-Arbeitszahl» über ein Saison-Fenster, «Arbeitszahl
  heute» nur an der Live-Zahl des laufenden Tages; «JAZ» (Jahresarbeitszahl) nur an einer Zahl für ein Jahr und am Planwert
  der Stammdaten «Jahresarbeitszahl (JAZ)», der ein Jahreswert ist. Nie «AZ». COP und SCOP sind Datenblatt-Werte
  (Eingabefelder). Grund: dieselbe Zahl unter demselben Namen für verschiedene Zeiträume lädt zum Vergleich von Dingen ein,
  die nicht vergleichbar sind — eine Monatszahl ist keine Jahresarbeitszahl. Technische Namen (Feld- und Schlüsselnamen,
  Park-IDs, API-Felder, IDs und Anzeigenamen der HA-Sensoren, «COP Durchschnitt») und die Community-Seiten bleiben.
- **Status:** gemeinsam entschieden (17.12.2026)
- **Entscheid:** Gernot 17.12.2026 im Forum simon42 T89667 #543: «… da wird genauso “Arbeitszahl” dranstehen, wie bei
  anderen Tagen, Monaten und bei Komponenten (Gesamt). Dein Problem war ja die Abkürzung “AZ”. Nur bei Jahr bleibt JAZ als
  einvernehmlich gängige Abkürzung.» · in der Master-Sitzung: «Nimm die Dokumentation bitte im versprochenen Sinne mit»
  (Fund N-882, `~/.claude/plans/fundregister.yaml`; Auftrag `~/.claude/plans/auftrag-n882-bezeichnung-arbeitszahl-2026-12-17.md`)
- **Quelle:** `docs/KONZEPT-WAERME-KLIMA.md` §5 «Der Name der Kennzahl nennt ihren Zeitraum» (Z. 605–608 vor N-882)
- **Gelesen an:** `eedc/frontend/src/lib/komponentenStyle.ts::ARBEITSZAHL_TITEL` (die eine Stelle der Titel je Zeitraum),
  `eedc/frontend/src/v4/KomponentenSektionen.tsx::baueKomponentenBloecke` (Tag/Monat/Jahr),
  `eedc/frontend/src/v4/komponentenAdapter.tsx` (Hub, Gesamt),
  `eedc/frontend/src/components/komponenten/ueberblick/UeberblickKarte.tsx` («Arbeitszahl heute»)

#### WK-13 · Starts und Betriebsstunden gehören dem Gerät

- **Regel:** **Starts und Betriebsstunden gehören dem Gerät.** Angezeigt werden sie je Gerät; eine Summe über die Geräte
  steht nur als Zusammenfassung daneben. Kennzahlen daraus (Laufzeit je Start, Starts je Betriebsstunde, Max/Tag) gibt es
  nur je Gerät. Grund: Kompressor-Starts und Betriebsstunden sind Verschleiß- und Auslegungsgrößen eines Verdichters; eine
  Summe über eine Wärmepumpe und eine Klimaanlage beschreibt kein Gerät. Folgt WK-1 (Kennzahlen gehören einem Gerät).
  «Zeit ist nicht additiv» (WK-7, W-17) bleibt die Regel der Beobachtungszeit je Betriebsart und ist hier nicht gemeint.
- **Status:** gemeinsam entschieden (21.12.2026)
- **Entscheid:** Gernot 21.12.2026: «pro Gerät ist wichiger als eine Summe aller Geräte, die aber in einer Zusammenfassung
  nicht ausgeschlossen ist» und «ja» zum Wortlaut der Regel
  (`~/.claude/plans/auftrag-bau-etappe1-lauf13-waermepumpe-je-geraet-2026-12-21.md`)
- **Quelle:** BERECHNUNGEN Abschnitt «WP-Kompressor-Starts» (Absatz «Eine 0 des Zählers ist 0», Satz zu mehreren
  Wärmepumpen)
- **Gelesen an:** `eedc/backend/services/energie_profil/tage_werte_zusatz.py::wp_zaehler_je_geraet_zeitraum`,
  `eedc/backend/services/waerme_klima_block.py::WpGeraetZeile`,
  `eedc/frontend/src/v4/KomponentenSektionen.tsx::GeraeteKennzahlen` (Tabelle «Zahlen je Gerät»),
  `eedc/backend/services/pdf/builders/jahresbericht_waermepumpe.py::_wp_zaehler` (PDF-Jahresbericht je Gerät)

### Verbotene Wendungen

(keine)

## Bereich: Community

### Karten-Zeilen

- Community

### Pfade

- `eedc/backend/api/routes/community.py`
- `eedc/backend/services/community_*.py`
- `eedc/backend/tests/test_community_*.py`
- `eedc/frontend/src/v4/Community*.tsx`
- `eedc/frontend/src/pages/community/`
- `eedc-community/backend/dz/`
- `eedc-community/backend/api/dz*.py`
- `eedc-community/backend/core/mengen_plausibel.py`
- `eedc-community/backend/schemas.py`
- `eedc-community/frontend/src/dz/`

### Regeln

Die Regeln C-1 bis C-4 gelten der Community-Seite (Repo `eedc-community`, Routen `/api/dz/…`, Oberfläche `frontend/src/dz/`).
Das ganze Konzept der Seite steht im Bau-Konzept «Community-Site: Neu»
(`~/.claude/plans/datenzentrum-2026-12-09/BAUKONZEPT-DATENZENTRUM.md`, §2 Regeln, §9 Entscheide); hier stehen die Sätze, die
jede Sitzung vor einem Satz, einer Vorlage oder einem Bau an der Seite kennen muss.

#### C-1 · Mehrere Monate: eine Regel für alle Werte je Anlage

- **Regel:** Auf der Community-Seite zählt für «12 Monate», ein Jahr und «Gesamt» jede Anlage mit den Monaten, die sie im
  Zeitraum hat und die die Kennzahl tragen. Eine Quote ist die Summe des Zählers geteilt durch die Summe des Nenners dieser
  Monate; eine Menge ist das Mittel je Monat über diese Monate und heißt «… je Monat». Kein Wert verlangt jeden Monat des
  Zeitraums, nichts wird hochgerechnet, Monatsprozente werden nicht gemittelt. Das gilt für alle gezeigten und berechneten
  Werte je Anlage — keine Sonderregel je Wert, auch nicht für einen neuen. Unverändert bleiben der einzelne Monat und die
  Monatsreihen (sie zählen schon jede Anlage des Monats), der Jahresertrag je kWp (jede Anlage ab einem Monat, saisonal über
  das Soll hochgerechnet), die Summen der Gruppe, Anteile und Stammdaten.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026: «Also nicht einmal nur wenn alle vorhanden und nebenan alle ohne diesen Auschluss, oder
  allgemeiner einmal so und woanders anders. Das sollte imo durchgängig für alle angezeigten bzw. berechneten Werte gelten.» ·
  zur Vorgabe «Nur vollständige Anlagen» vom 10.12.2026: «Das war imo auf den spezifischen Ertrag (per Definition ein
  Jahreswert) bezogen.» · zur Vorlage der Sitzung mit zwei einheitlichen Regeln (A: nur Anlagen mit jedem Monat · B: jede
  Anlage mit ihren Monaten, Mengen als Mittel je Monat): «Empfehlung: B» (Memory `project_datenzentrum_community.md`,
  Bau-Konzept §9 Tabelle vom 16.12.2026)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §2 Kasten «Mehrere Monate» und Regel 20; löst dort Regel 11 («Nur
  vollständige Anlagen», 10.12.2026) ab
- **Gelesen an:** gebaut mit eedc-community 38838c7 — `eedc-community/backend/dz/komponenten.py::wert_je_anlage` (Kennzahl
  mit `art` `QUOTE`/`MENGE`) und `::lage_im_zeitraum`, `eedc-community/backend/dz/seite.py::ertrag_je_kwp_im_zeitraum` und
  `::quote_je_anlage`, `eedc-community/backend/api/dz_balkonkraftwerk.py::_bkw_je_anlage`. Bis dahin zählten diese Stellen
  nur Anlagen mit jedem Monat, und «Gesamt» trug keinen Wert je Anlage. Für «Prognose & Wetter», Teil «Jahr», gilt die
  eigene Regel C-7

#### C-2 · Die Rechenregel steht einmal, nicht je Wert oder Zeile

- **Regel:** Wie die Community-Seite Werte über mehrere Monate bildet, steht für Leser einmal auf «Daten & Methode». Einzelne
  Werte und Zeilen tragen dazu keinen eigenen Hinweis.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026: «Empfehlung: B, aber mit einmaliger Dokumentation der Berechnungen (z.B. unter Daten &
  Methode) nicht pro Wert oder Zeile.» (Memory `project_datenzentrum_community.md`)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §2 Regel 20, «Texte»
- **Gelesen an:** gebaut mit eedc-community 38838c7 — `eedc-community/frontend/src/dz/seiten/DatenUndMethode.tsx`,
  Abschnitt «Wie die Zahlen entstehen» (Absätze «Mehrere Monate», «Autarkie und Eigenverbrauch», «Ausnahmen»). Die
  Unterzeilen «… der Anlagen mit jedem Monat …» in `teile/Lagezeilen.tsx`, `seiten/Lage.tsx`, `seiten/Rechner.tsx`,
  `seiten/Photovoltaik.tsx` und `seiten/Wetter.tsx` sind entfallen

#### C-3 · Autarkie und Eigenverbrauch über mehrere Monate aus den gesendeten kWh

- **Regel:** Über mehrere Monate bildet der Server je Anlage nach C-1: Autarkie = Summe Eigenverbrauch ÷ Summe
  (Eigenverbrauch + Netzbezug), Eigenverbrauch = Summe Eigenverbrauch ÷ Summe Ertrag, höchstens 100 % — aus den gesendeten
  kWh. Ein Monat trägt die Kennzahl, wenn diese kWh vorhanden sind und der Nenner über null liegt. Der gesendete Prozentwert
  ist dafür keine Bedingung und wird nicht gegen die kWh geprüft; kein Monat fällt heraus, weil Prozentwert und kWh nicht
  zueinander passen. Der einzelne Monat zeigt den gesendeten Prozentwert. Bekannte Folge: wo eedc die Autarkie nicht als
  Eigenverbrauch ÷ (Eigenverbrauch + Netzbezug) rechnet — Netzladung des Speichers mit Netzlade-Zähler, Kappung —, weicht der
  Wert der Seite über mehrere Monate von dem in eedc ab.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026: «Da niemals einzelene Jahreswerte oder Gesamtwerte übertragen werden, müssen/können diese
  Werte (wie andere auch) berechnet werden.» · zur Prüfung «der gesendete Prozentwert muss zu den kWh passen», die die
  Sitzung vorgelegt und Gernot zuerst angenommen hatte: «Ich bin gegen C3, Begründung: Wenn der Prozentwert nicht passt
  können mindestens 2 Werte falsch sein und nicht nur der Eigenverbrauch.» (Memory `project_datenzentrum_community.md`,
  Bau-Konzept §9 Tabelle vom 16.12.2026)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §2 Regel 21 (löst dort den Teil «über mehrere Monate kein Wert» der Regel 13
  ab)
- **Gelesen an:** gebaut mit eedc-community 38838c7 — `eedc-community/backend/dz/seite.py::monatszahl`,
  `eedc-community/backend/dz/komponenten.py::AUTARKIE` und `::EIGENVERBRAUCH`,
  `eedc-community/backend/dz/kennzahlen.py::autarkie` und `::eigenverbrauchsquote`;
  `eedc/backend/core/berechnungen/verbrauch.py::berechne_verbrauchs_kennzahlen` (Regelfall, `_mit_netzladung`, Kappung),
  `::autarkie_der_summen` und `::quote_der_summen`; `eedc/backend/services/community_service.py` (Sendung von
  `eigenverbrauch_kwh`, `netzbezug_kwh`, `autarkie_prozent`, `eigenverbrauch_prozent`); gemessen am Abzug des Bestands vom
  10.12.2026: bei der Autarkie liegen 101 von 3307 Monatszeilen (15 Anlagen) außerhalb des Rundungsbereichs der Formel der
  Seite — 67 mit Netzladung des Speichers, 32 gekappt, 2 mit Netzstrom aus dem Vormonat, keine ohne eedc-Regel; beim
  Eigenverbrauch 5 von 3367 Zeilen (2 Anlagen mit weiterem Erzeuger hinter dem Zähler)

#### C-4 · Netzladung des Speichers: die Menge zeigen, den Grund nicht benennen

- **Regel:** «Speicher» zeigt «Anlagen mit Netzladung» (Anteil der Anlagen mit Speicher, die im Zeitraum mindestens einen
  Monat mit Netzladung über null haben) und «Anteil der Netzladung an der Ladung» (Quote je Anlage nach C-1 über die Monate
  mit Netzladung über null). Eine Netzladung über der Ladung des Monats zählt wie gesendet; die Quote kann über 100 % liegen,
  die Zeile zeigt den Median. Die Seite schreibt «Netzladung des Speichers», nicht «Arbitrage»: gesendet wird die Menge,
  nicht der Grund. Ein fehlendes Feld heißt «keine Netzladung oder kein Netzlade-Zähler» — der Server kann das nicht
  unterscheiden und schließt daraus nichts.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026 auf die Frage der Sitzung, ob die zwei Zeilen zur Netzladung des Speichers auf «Speicher»
  in das Paket sollen: «ja» — Gernot folgt der Empfehlung der Sitzung, die Wortwahl «Netzladung» statt «Arbitrage» war Teil
  der Empfehlung · zum Ausschluss «eine Netzladung über der Ladung des Monats zählt nicht», den die Sitzung vorgelegt hatte:
  «Ich bin auch gegen C4, Begründung: Es könnte auch die Ladung des Monats falsch sein.» (Memory
  `project_datenzentrum_community.md`, Bau-Konzept §9 Tabelle vom 16.12.2026)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §2 Regel 22
- **Gelesen an:** `eedc/backend/services/community_service.py` (sendet `speicher_ladung_netz_kwh` nur über null, ohne
  Abgleich mit der Ladung); `docs/daten-checker/speicher_netzladung_groesser_gesamt.md` (eedc lässt den einzelnen Monat mit
  Netzladung über der Ladung zu und meldet die Summe über die Geschichte des Speichers); gebaut mit eedc-community 38838c7:
  `eedc-community/backend/dz/komponenten.py::NETZLADUNG_ANTEIL` und `::anlagen_mit_netzladung`,
  `eedc-community/backend/api/dz_speicher.py`; gemessen am Abzug vom 10.12.2026: 20 von 156 Anlagen mit Speicher, zwei
  Monatszeilen mit Netzladung über der Ladung (4090,2 gegen 149,7 kWh · 9605,7 gegen 232,0 kWh), V2H in keiner Monatszeile

#### C-5 · Datenqualität ist Sache von eedc, nicht der Community-Seite

- **Regel:** Die Community-Seite prüft gesendete Werte nicht auf Richtigkeit, berichtigt sie nicht und lässt keine Zeile
  aus, weil zwei gesendete Werte nicht zueinander passen. Fehler in den Daten zeigt und löst eedc (Daten-Checker mit
  Lösungsweg); am Server wirkt eine Verbesserung, sobald die Anlage neu sendet. Grobe Ausreißer fängt der Median. Eine neue
  Kennzahl der Seite bekommt deshalb keine eigene Plausibilitätsprüfung.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026: «Generell: Datenqualität ist Thema von eedc-homeassistant/eedc nicht von
  eedc-community» · am selben Tag in der Master-Sitzung (Fachregel E-20): «Die Community Werte sind genauso gut oder
  schlecht, wie die Eingaben der Benutzer. Grobe Ausreisser können wir filtern (Median, ...) mehr nicht aber auch nicht
  weniger.» (Memory `project_datenzentrum_community.md`)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §9 Tabelle vom 16.12.2026; Fachregel E-20. Lesart der Sitzung: der Bestand
  bleibt — die Auswahl der Quelle je Zeile in `eedc-community/backend/core/mengen_plausibel.py` (E-13, E-20) und das Band
  am Wirkungsgrad des Speichers sind entschieden und gebaut; die Regel gilt für alles Neue
- **Gelesen an:** `eedc-community/backend/api/submit.py` (jede Sendung überschreibt alle gesendeten Monate der Anlage, mit
  `monate_vollstaendig` werden entfallene gelöscht); `eedc/backend/services/community_nachsenden.py` (Auslöser einer
  Sendung: Monatsabschluss mit automatischem Teilen, Knopf «Teilen», einmaliger Lauf je Version, C-6; kein Zeitplan);
  `eedc-community/backend/dz/komponenten.py` (Band `WIRKUNGSGRAD_MIN_PROZENT` bis `WIRKUNGSGRAD_MAX_PROZENT`)

#### C-6 · Gesendet wird beim Monatsabschluss und einmal nach jedem Update

- **Regel:** Wer das Teilen eingeschaltet hat, wird nicht mehr gefragt: eedc sendet den ganzen Datensatz bei jedem
  Monatsabschluss und einmal beim ersten Start nach jedem Update. Eine Änderung des Anwenders kommt am Server mit dem
  nächsten Monatsabschluss oder dem nächsten Release an; einen nächtlichen oder zeitgesteuerten Versand gibt es nicht. Ohne
  eingeschaltetes Teilen sendet eedc nichts von selbst.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026 zum Vorschlag der Sitzung, nachts bei geändertem Datensatz zu senden: «Ich halte nicht
  viel von nächtlichen Sendungen, da, wenn kein Release gemacht wurde, DQ-Maßnahmen des Releases nicht übertragen wird.
  Mein Vorschlag: Senden nachdem/mit dem Releasen.» · zum ausgearbeiteten Weg: «OK, generell gilt, wer teilen aktiviert hat
  wir nicht mehr gefragt. Änderungen durch User entweder mit Monatsabschluss oder nächstem Release.» (Memory
  `project_datenzentrum_community.md`)
- **Quelle:** Memory `project_datenzentrum_community.md`. Von der Sitzung festgelegt, Gernot genannt: der Lauf hängt an der
  Versionsnummer statt am handgepflegten Schema-Stand; Anlagen ohne eingeschaltetes Teilen sehen nach dem Update den
  vorhandenen Hinweis mit dem Knopf «Jetzt übertragen»; Entwicklungs- und Lab-Stände senden nicht. Von der Master-Sitzung
  beim Bau festgelegt (16.12.2026): der Lauf startet nur bei einer reinen Release-Nummer `X.Y.Z`; ein Lab-Kandidat trägt
  `<BASE>-rc<N>` auch in eedc selbst (Werkzeug `lab-rc.sh`); ein Entwicklungsstand hat keine eigene Erkennung — wer eine
  Kopie einer geteilten Anlage startet, setzt `EEDC_DISABLE_SCHEDULER=true` (`docs/DEVELOPMENT.md` §4)
- **Gelesen an:** `eedc/backend/services/community_nachsenden.py` (`aktueller_stand`, `ist_release_stand`,
  `fuehre_nachsende_lauf_aus`: Marker `community_nachsende_lauf` mit der Version im Feld `stand`, nur Anlagen mit
  `community_auto_share` und bestätigter Kennung, bei Fehlschlag kein Marker; `nachsende_status` für den Hinweis je
  Version); `eedc/backend/main.py` (Start des Laufs, nicht bei `EEDC_DISABLE_SCHEDULER`);
  `eedc/frontend/src/v4/CommunityShareBlock.tsx` (Text am Schalter: «danach automatisch mit jedem Monatsabschluss und
  einmal nach jedem Update»; Hinweis «eedc wurde aktualisiert. …» mit «Jetzt übertragen»); Test
  `eedc/backend/tests/test_community_nachsenden.py`

#### C-7 · «Prognose & Wetter», Fläche «Jahr»: laufende Summe der Monatswerte

- **Regel:** Auf der Fläche «Jahr» zählt jede Anlage in den Monaten, für die sie Ertrag und Soll gesendet hat. Ein fehlender
  Monat wirkt neutral, weil die Anlage in diesem Monat nicht mitzählt. Ertrag und Soll seit Januar sind die laufende Summe
  der Monatswerte; der Monatswert ist der Median der Anlagen des Monats, je kWp. Die Hochrechnung des laufenden Jahres ist
  der aufgelaufene Ertrag plus das Soll des Jahres minus das aufgelaufene Soll, gebildet aus den Werten der Fläche. «Ertrag
  gegen Soll» folgt C-1. Das Soll eines fehlenden Monats wird nicht geschätzt, und das Add-on sendet dafür kein neues Feld.
- **Status:** gemeinsam entschieden (16.12.2026)
- **Entscheid:** Gernot 16.12.2026: «Wie war nochmal der Stand zu «Prognose & Wetter» (unterjährig mitnehmen mit IST=SOLL
  und/oder neutral auffüllen)?» · zum Weg der Sitzung (jede Anlage in ihren Monaten, Kurve als laufende Summe der
  Monatswerte, Hochrechnung nach der Regel vom 11.12.2026 «Ertrag plus Soll der fehlenden Monate»): «OK, wie sähe dann die
  Dokumentation der Regeln und ggf. Ausnahmen in Daten & Methoden aus?» · zum gezeigten Text mit den drei Ausnahmen «Jahr
  auf Prognose & Wetter», «Hochrechnung», «Jahresertrag»: «ja, wenn du das mitträgst» (Memory
  `project_datenzentrum_community.md`)
- **Quelle:** Bau-Konzept «Community-Site: Neu» §2 Regel 20, Absatz «Prognose & Wetter». Von der Sitzung festgelegt, Gernot
  genannt: wörtlich «mit dem eigenen Soll des fehlenden Monats auffüllen» geht nicht, weil der Server je Anlage nur das
  Soll der gesendeten Monate und das Jahres-Soll kennt; gemessen am Abzug vom 10.12.2026 für Januar bis Oktober 2026:
  140 statt 70 Anlagen (je Monat 94 bis 117), Ertrag 893 statt 904, Soll 842 wie zuvor, Soll des Jahres 912 statt 917,
  «Ertrag gegen Soll» 105,0 statt 108,3 %, Hochrechnung 962 statt 971 kWh je kWp (die Route setzt ungerundet ein)
- **Gelesen an:** gebaut mit eedc-community 38838c7 — `eedc-community/backend/api/dz_wetter.py::_jahr` und
  `::_aufgelaufen`, `eedc-community/backend/dz/seite.py::ertrag_und_soll_im_monat`,
  `eedc-community/backend/dz/kennzahlen.py::hochrechnung_je_kwp`;
  `eedc-community/frontend/src/dz/seiten/DatenUndMethode.tsx`, Absatz «Ausnahmen». Bis dahin zählte die Fläche nur Anlagen
  mit Ertrag und Soll in jedem Monat seit Januar (Median der aufgelaufenen Summen je Anlage, Hochrechnung je Anlage)

#### C-8 · Ertrag je kWp teilt durch die Leistung, die eedc mit dem Monat sendet

- **Regel:** Ertrag je kWp teilt je Monat durch die Leistung, die eedc mit dem Monatswert sendet (Erzeuger mit
  Balkonkraftwerk am Monatsende, wie Cockpit → Monat); ohne Angabe durch die eingetragene Anlagenleistung. Größenklassen
  bleiben auf der eingetragenen Anlagenleistung.
- **Status:** gemeinsam entschieden (17.12.2026)
- **Entscheid:** Gernot 17.12.2026 zum Vorschlag der Sitzung im Bauplan N-877 + N-878
  (`~/.claude/plans/bauplan-paeckchen-n877-n878-2026-12-17.md`, Abschnitt N-877): «Ja, so eintragen»
- **Quelle:** Bauplan `~/.claude/plans/bauplan-paeckchen-n877-n878-2026-12-17.md`, Abschnitt N-877, Halt-Fragen (i)–(iii);
  Fund N-877. Von der Sitzung festgelegt, Gernot genannt: über mehrere Monate gilt C-1 auf den Monatswerten je kWp (je
  Monat Ertrag ÷ Leistung des Monats, dann das Mittel); die Grenze 180/150 kWh je kWp der Annahme nimmt dieselbe Leistung
- **Gelesen an:** Add-on `eedc/backend/services/community_service.py::_monatswert` (Feld `spez_ertrag_nenner_kwp` aus
  `core/berechnungen/anlagen_kwp.py::anlagen_kwp`, Stichtag Monatsende, `mit_bkw=True`, Rückfall Anlagenleistung; nur über
  0), Vorschau `eedc/frontend/src/v4/CommunityShareBlock.tsx` («Leistung für „Ertrag je kWp“»); Server
  `eedc-community/backend/schemas.py::MonatswertInput`, `eedc-community/backend/core/spez_ertrag.py::nenner_kwp`,
  `eedc-community/backend/dz/bestand.py`, `eedc-community/backend/dz/kennzahlen.py`, `eedc-community/backend/dz/seite.py`,
  `eedc-community/backend/api/submit.py`,
  `eedc-community/backend/api/dz_wetter.py`, `eedc-community/backend/api/benchmark.py`,
  `eedc-community/backend/api/statistics.py`, `eedc-community/backend/api/stats.py`,
  `eedc-community/frontend/src/dz/seiten/DatenUndMethode.tsx`; Tests `eedc/backend/tests/test_community_payload_monats_fakten.py`,
  `eedc-community/backend/tests/test_spez_ertrag_387.py`, `eedc-community/backend/api/trends.py` (`/trends/degradation`:
  Σ Ertrag ÷ Σ Leistung je Monatszeile, Test `eedc-community/backend/tests/test_wiedererkennung_n833.py`)

### Verbotene Wendungen

(keine)

## Bereich: Prognosen

### Karten-Zeilen

- Prognosen

### Pfade

- `eedc/frontend/src/v4/AuswertungenPrognoseV4.tsx`
- `eedc/frontend/src/components/prognose/`
- `eedc/frontend/src/components/aussicht/`
- `eedc/frontend/src/pages/aussichten/KorrekturprofilHeatmapCard.tsx`
- `eedc/frontend/src/pages/aussichten/KorrekturprofilSonnenbahn.tsx`
- `eedc/backend/api/routes/prognosen.py`
- `eedc/backend/api/routes/prognose_guete.py`
- `eedc/backend/api/routes/aussicht_heute.py`
- `eedc/backend/api/routes/solar_prognose.py`
- `eedc/backend/api/routes/korrekturprofil.py`
- `eedc/backend/services/prognose_kanon.py`
- `eedc/backend/services/lernfaktor.py`
- `eedc/backend/services/prognose_genauigkeit_service.py`
- `eedc/backend/services/prognose_staende.py`
- `eedc/backend/services/prognose_spanne_lage.py`
- `eedc/backend/services/energie_profil/pv_ist_heute.py`
- `eedc/backend/services/energie_profil/vergleichstage.py`
- `eedc/backend/core/berechnungen/spannen.py`
- `eedc/backend/services/korrekturprofil_*.py`
- `eedc/backend/core/berechnungen/prognose_*.py`
- `docs/HANDBUCH_PROGNOSEN.md`

### Regeln

#### PR-1 · Ein Tag mit Teilwert des PV-Zählers ist kein Vergleichstag

- **Regel:** Deckt ein PV-Zähler der Anlage einen abgeschlossenen Tag nicht ganz, weil eine Lücke am Rand des Tages liegt —
  (1) andauernder Ausfall: der Zähler führt am Tag Zeilen bis zu einer Stunde und danach keine mehr, bis heute; (2) Ausfall
  mit Rückkehr: der erste Tag des Ausfalls trägt nur die Zeilen bis zum Ausfall, der Tag der Rückkehr trägt an seiner ersten
  Zeile die ganze Menge der Lücke —, dann zeigt eedc in jeder Sicht dasselbe wie Home Assistant, den Teilwert bzw. die Menge
  der Lücke am Tag der Rückkehr. **In der Prognose ist der Tag kein Vergleichstag:** Prognosegüte, Spanne, Lernfaktor und
  Korrekturprofil nehmen ihn nicht; ein Tag mit kurzer Lücke im Inneren, an dem der Zähler Anfang und Ende des Tages deckt,
  bleibt Vergleichstag. Grund: der Teilwert und die Menge der Lücke sind richtige Mengen des Zählers, aber keine
  Tagesmengen, an denen eine Tagesprognose zu messen ist — der Teilwert läge um den Rest des Tages unter jeder Prognose,
  die Menge der Lücke um die Tage der Lücke darüber.
- **Status:** gemeinsam entschieden (19.12.2026)
- **Entscheid:** (1) Gernot 19.12.2026 auf die Frage des Masters, ob ein Tag mit Teilwert des PV-Zählers in der Prognose
  nicht als Vergleichstag zählt (Empfehlung: ja): «Ich folge deinen Empfehlungen». (2) Gernot 19.12.2026 im Auswahl-Dialog
  zum Ausfall mit Rückkehr: «Ja, kein Vergleichstag». Fundstelle: `docs/HA-PARITAET.md`, Fall HP-3, Zeile «Entscheid»
- **Quelle:** `docs/HA-PARITAET.md`, Fall HP-3 «Tag mit Teilwert eines PV-Zählers in der Prognose» (Lage, eedc zeigt,
  Grund)
- **Gelesen an:** gebaut in Bauform-Etappe 1, Lauf 6 (19.12.2026), die Code-Stellen tragen die Kennung `HP-3` — Marke
  `eedc/backend/services/kanal/bilanz_leser.py::randluecke` (`GRUND_ENDET_VOR_BIS`, `GRUND_FEINER_ALS_SPANNE`; setzt
  `KanalZeitraum.randluecke_kategorien` bzw. `KanalTag.randluecke_kategorien`); Leser
  `eedc/backend/services/energie_profil/kanal_stunden.py::pv_ist_je_tag` (ohne `mit_randluecke` kein Ist für den Tag),
  `eedc/backend/services/energie_profil/pv_ist_heute.py::pv_ist_gemessen_je_tag`, `::pv_randluecke_tage`,
  `::pv_stunden_der_tage` (`PvStunden.randluecke_tage`), `eedc/backend/services/korrekturprofil_aggregator.py` (überspringt
  die Tage). Lauf 7 (20.12.2026): Grund «PV-Zähler deckt den Tag nicht ganz»
  (`eedc/backend/services/prognose_genauigkeit_service.py::GRUND_RANDLUECKE`, `kalender_der_quelle`,
  `eedc/backend/api/routes/prognose_guete.py::get_staende`, Feld `ist_grund`). Grenze (gemessen 20./21.12.2026 im Test-Lab,
  nicht gebaut): an einem PV-Zähler ohne Nachtzeilen hält die Prognose den Vortag von etwa 23:10 bis 01:10 für vollständig
  (`docs/HA-PARITAET.md` §5). Eine Lücke, die nur Nachtstunden des Vortags überdeckt (Zähler ohne Nachtzeilen), ist kein
  Ausfall mit Rückkehr im Sinn von (2): siehe PR-2

#### PR-2 · Eine Lücke nur aus Nachtstunden lässt beide Tage Vergleichstage

- **Regel:** Liegt in der Lücke vor einer Zeile des PV-Zählers keine Stunde mit Sonne des Vortags, dann gehört die Menge der
  Zeile zum Tag der Rückkehr: die Zeile trägt keine Energie des Vortags, beide Tage bleiben Vergleichstage. «Stunde mit
  Sonne» wie im Daten-Checker: eine volle Stunde, deren Mitte zwischen Sonnenaufgang und Sonnenuntergang am Standort der
  Anlage liegt; ohne Koordinaten der Anlage zählt jede Stunde als Stunde mit Sonne. Liegt eine Stunde mit Sonne des
  Vortags in der Lücke, gilt PR-1, und beide Tage sind keine Vergleichstage. Gilt nur für die PV-Achse; der Vergleich
  Stunde gegen Stunde bleibt, wie er ist. Grund: Home Assistant schreibt bei jeder Änderung des Zählers einen Wert, der
  erste Sonnenschein hebt den Zähler also am Tag der Rückkehr — die Menge einer Lücke aus Nachtstunden ist eine Menge
  dieses Tages.
- **Status:** gemeinsam entschieden (21.12.2026)
- **Entscheid:** Gernot 21.12.2026: «das wäre ein Fehler, denn ich meine, dass HA bei jeder Änderung einen Wert ausgeben
  würde und somit der "erste Sonnenschein" den PV-Zähler korrekt anhebt.» · Gernot 21.12.2026: «N-884: ich folge deiner
  Empfehlung». Fundstelle: `docs/HA-PARITAET.md` §5, Zeile «Zähler ohne Nachtzeilen»
- **Quelle:** `docs/HA-PARITAET.md` §5, Zeile «Zähler ohne Nachtzeilen»; `docs/BERECHNUNGEN.md`, Abschnitt «Zählerlücken
  wie HA», Punkt «Leser» (Mitternachtsbündel)
- **Gelesen an:** gebaut im Fund N-884 (21.12.2026) — Layer
  `eedc/backend/core/berechnungen/spannen.py::zeile_traegt_vortagsenergie` (Argument `sonnenfenster`), Stunde mit Sonne
  `::stunde_mit_sonne` (auch im Daten-Checker `eedc/backend/services/daten_checker/pv_zaehler_luecke.py::stunden_mit_sonne`),
  Sonnenfenster der Anlage `eedc/backend/services/solar_forecast_service.py::sonnenfenster_der_anlage`; Leser
  `eedc/backend/services/energie_profil/vergleichstage.py::tage_ohne_tagesvergleich` und
  `eedc/backend/services/prognose_adapter.py::ist_profil` (Marke «IST-Daten unvollständig» der Zeile «Heute»)

### Verbotene Wendungen

(keine)

## Noch nicht erhoben

- Cockpit → Live
- Cockpit → Tag
- Cockpit → Monat
- Monat teilen
- Cockpit → Jahr/Gesamt
- Cockpit → Aussicht / Aussichten-Finanzen
- Energieprofil
- HA-Bauform
- Daten-Checker
- CSV-/Datei-/Portal-Import
- Cloud-Import / Geräte-Connector
- HA-Export / Sensoren
- HA-Verbindung / Statistik-Import
- Datenquellen
- Live / MQTT
- Monatsabschluss / Monatsdaten
- Investitionen / Komponenten-Stammdaten
- Komponenten-Hubs gesamt
- Balkonkraftwerk-Hub
- Themen
- Auswertungen
- Jahresbericht / PDF / Monatsbericht
- Wetter
- Strompreise / Tarife
- Einstellungen
- Vollbackup
- Rechenkern-Wächter
- Proben-Wächter Frontend
- Größen-Übersicht, Sensor-Referenz und MQTT-Inbound
- Ladezeiten

## Ausdrücklich ohne Fachregeln

(keine)
