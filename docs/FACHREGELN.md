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

Ein Bereich ist ein Abschnitt `## Bereich: <Name>` mit vier Unterabschnitten:

- `### Karten-Zeilen` — die Zeilen der Bereichs-Karte, die dieser Abschnitt trägt, je Zeile ihr Kurzname (Text der ersten
  Spalte bis vor « (» bzw. «: »).
- `### Pfade` — je Zeile ein Pfadmuster in Backticks, relativ zur Repo-Wurzel. `*` steht für beliebige Zeichen außer `/`,
  `[…]` für eine Zeichenklasse, ein Muster mit `/` am Ende für ein ganzes Verzeichnis. Muster, die mit `eedc-community/`
  beginnen, meinen das Schwester-Repo `eedc-community` (erkannt am Ordnernamen im Pfad).
- `### Regeln` — je Satz eine Überschrift `#### <Kennung> · <Titel>` und die Zeilen **Regel**, **Status**, optional
  **Stand**, **Entscheid** (nur bei «gemeinsam entschieden»), **Quelle**, **Gelesen an**.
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
- `eedc/backend/core/berechnungen/phev_anteil.py`
- `eedc/backend/core/field_definitions/heimladung.py`
- `eedc/backend/tests/test_emob_*.py`
- `eedc/backend/tests/test_eauto_*.py`
- `eedc/backend/tests/test_n555_*.py`
- `eedc/backend/tests/test_n557_*.py`
- `eedc/backend/tests/test_pv_anteil_ladung*.py`
- `eedc/backend/tests/test_p433_2b_k*.py`
- `docs/KONZEPT-WALLBOX-EAUTO.md`
- `docs/drafts/KONZEPT-HEIMLADUNG-FAHRVERBRAUCH.md`
- `docs/daten-checker/emob_*.md`
- `docs/daten-checker/eauto_*.md`
- `docs/daten-checker/wallbox_*.md`
- `eedc-community/backend/core/mengen_plausibel.py`
- `eedc-community/backend/dz/`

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
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** Memory `project_eauto_heim_felder_sind_restant.md`, Abschnitt «Vorfall 13.12.2026» (Lesart der Sitzung nach
  Gernots Sätzen in E-1); Bau-Auftrag «Fachregeln» des Masters vom 13.12.2026
- **Gelesen an:** Hinweistexte in `eedc/backend/core/field_definitions/registry.py` (heute u. a. «für einen Zähler am
  Auto, der PV und Netz nicht trennt» — Bestand der Baseline, geräumt im Vorhaben «Heim-Felder am E-Auto»)

#### E-4 · «Heim: PV» und «Heim: Netz» am E-Auto tragen keinen Sensor

- **Regel:** Die Felder «Heim: PV» und «Heim: Netz» am E-Auto tragen keinen Sensor: woher der Strom kam, weiß nur die
  Wallbox (E-1). Bis zum Bau bietet eedc die Zuordnung an diesen Feldern noch an — das ist der Stand, nicht das Ziel.
- **Status:** gemeinsam entschieden (13.12.2026)
- **Stand:** entschieden, noch nicht gebaut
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
  Rest) bleibt. Name und Hinweis des Feldes sagen das heute noch nicht.
- **Status:** gemeinsam entschieden (13.12.2026)
- **Stand:** entschieden, noch nicht gebaut
- **Entscheid:** Gernot 13.12.2026, auf die Frage des Masters, ob «Heim: gesamt» am E-Auto seinen Sensor als Zahl je Auto
  von der Ladeseite behält: «ich denke schon, oder?» — vom Master bestätigt (`~/.claude/plans/STAND.md` «Laufend», Eintrag
  13.12. 15:09). Davor Gernot am selben Tag: «Sollen wir nicht einfach evcc als Spezialisten als Basis nehmen?» und «OK
  ichbindaschaos hat chips und einzel- und Gesamtwerte.» (Einträge 12:41 und 12:51)
- **Quelle:** `~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:41, 12:51 und 15:09; Issue #453 (Wallbox mit Karten je
  Fahrzeug, Karte 2 ist ein Gäste-Auto)
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch — zwei verschiedene Mengen (ab N-555)», Regel 2 und Regel 9;
  `eedc/backend/services/emob_heimladung_phasen.py::_rest_der_wallbox` (Rest = max(0, Wallbox − Werte der Autos));
  `eedc/backend/core/field_definitions/registry.py` (Hinweis an `ladung_kwh` des E-Autos)

#### E-4c · Gast-Ladung trennt eedc nur mit einer Zahl je Auto

- **Regel:** Ohne Zahl je Auto von der Ladeseite (keine Chips, kein Fahrzeug-Zähler) trennt eedc eine Gast-Ladung
  nicht: die ganze Wallbox zählt für die privaten Autos. Wer Gäste getrennt führen will, braucht Chips. Das ist eine
  Grenze von eedc, kein Fehler; ihr Ort in der Doku wird im Vorhaben «Heim-Felder am E-Auto» benannt.
- **Status:** gemeinsam entschieden (13.12.2026)
- **Stand:** entschieden, noch nicht gebaut
- **Entscheid:** Gernot 13.12.2026: «Als Grenze definieren wäre mein Vorschlag» und «Dann würde ich sagen, wenn ich Gäste
  laden lassen will, muss ich Chips haben.» (`~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:46 und 12:51)
- **Quelle:** `~/.claude/plans/STAND.md` «Laufend», Einträge 13.12. 12:46 und 12:51
- **Gelesen an:** BERECHNUNGEN «Heimladung und Fahrverbrauch», Regel 2 Schritt 3 (der Rest der Wallbox geht nach
  Kilometern an die privaten Autos ohne Wert; gibt es keines, ist er «nicht zugeordnet (Gast, Verluste)»); Issue #453

#### E-5 · Heim-Felder werden seit 4.3.7 nicht mehr überall angeboten

- **Regel:** Ein privates E-Auto ohne Wert in einem der drei Heim-Felder (in keinem Monat, eine 0 ist ein Wert) und ohne
  Zähler an ihnen bekommt die Felder im Monatsabschluss-Formular und in der CSV-Vorlage nicht, wenn eine private Wallbox
  in Betrieb Lade-Daten trägt oder einen Zähler hat. Eine dienstliche Wallbox zählt dabei nicht; ein E-Auto ohne private
  Wallbox behält die Felder. Ein CSV-Import nimmt die Spalten weiter an; nichts wird verworfen.
- **Status:** gemeinsam entschieden (5.12.2026)
- **Entscheid:** Gernot 5.12.2026 — «Entscheid Gernot 5.12.2026», «Bestätigt Gernot 5.12.2026 (zweite Sitzung)» und
  «Entscheid Gernot 5.12.2026 (Halt P1-H1 der Bau-Sitzung A2)» in Memory `project_eauto_heim_felder_sind_restant.md`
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
  Ladekosten»; der PV-Anteil zählt dort zum Netzbezugspreis, nicht zur Einspeisevergütung.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «E-Mob-Ersparnis im Cockpit», Hinweis zu dienstlichen E-Autos (N-633; Formel unter
  «Dienstliche Ladekosten»)
- **Gelesen an:** `eedc/backend/core/berechnungen/dienstliche_ladekosten.py` (PV-Teil × `netzbezug_preis_cent`)

#### E-8 · Jeder E-Auto-Check prüft zuerst, ob es ein Dienstwagen ist

- **Regel:** Jeder neue E-Auto-spezifische Check (Daten-Checker, Plausibilität, Aggregation, Bericht-Filter) prüft
  `ist_dienstlich` zuerst.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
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
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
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

#### E-12 · In die Community geht kein geschätzter Wert

- **Regel:** Die Community-Sendung trägt bei der Heimladung Messwerte (`eauto_summe_gemessen`, `wallbox_summe_gemessen`),
  keine Schätzung und keinen abgeleiteten PV-Anteil.
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** BERECHNUNGEN «PV-Anteil der Heimladung», Punkt «Community-Payload» (F-16)
- **Gelesen an:** `eedc/backend/services/community_service.py` (Kommentar F-16 und Bau von `eauto_ladung_gesamt_kwh`)

#### E-13 · Am Community-Server kommt die Heimladung des E-Autos von der Wallbox

- **Regel:** Für Anlagen mit letzter Sendung ab dem 27.9.2026: trägt eine Monatszeile eine E-Auto-Ladung und einen
  Wallbox-Wert über 0, ist der Wallbox-Wert die Heimladung (Ladung = Wallbox + Extern, PV-Teil = PV-Teil der Wallbox); hat
  die Anlage eine Wallbox, die Zeile aber weder Wallbox-Wert noch Heimladung am E-Auto, zählt sie für «Verbrauch je 100 km»
  nicht; sonst gilt die Zeile wie gesendet.
- **Status:** gemeinsam entschieden (13.12.2026)
- **Entscheid:** Gernot 13.12.2026: «Ja, aber ggf. bei Änderungen in den apps berücksichtigen» — Gernot folgt der
  Empfehlung der Sitzung (`~/.claude/plans/STAND.md` «Laufend», Eintrag 13.12. 11:04); gebaut im Community-Repo, Commit
  `34c7d7c`, gepusht auf Gernots Wort (Eintrag 13.12. 11:38)
- **Quelle:** `eedc-community/backend/core/mengen_plausibel.py`, Modul-Docstring und Abschnitt «Quelle der E-Auto-Ladung»
- **Gelesen an:** `eedc-community/backend/core/mengen_plausibel.py` (Regel 1–3, `STICHTAG_HEIMLADUNG_WALLBOX`)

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
- **Status:** Vorschlag der Sitzung — gemeinsamer Entscheid steht aus
- **Quelle:** Memory `project_waerme_klima_abgrenzungen.md` §1 mit Gernots Satz «Lüftungsanlage möchte ich auch nicht noch
  einbauen. Die Lösung über Sonstige-Verbraucher ist OK.» — dort ohne Tagesdatum (Anlass: Forum nach dem Release v4.0.29
  vom 27.8.2026); bis ein Datum belegt ist, steht der Satz hier als Vorschlag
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

### Verbotene Wendungen

(keine)

## Noch nicht erhoben

- Cockpit → Live
- Cockpit → Tag
- Cockpit → Monat
- Monat teilen
- Cockpit → Jahr/Gesamt
- Cockpit → Aussicht / Aussichten-Finanzen
- Prognosen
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
- Community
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
