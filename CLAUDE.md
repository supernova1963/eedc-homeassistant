# CLAUDE.md — eedc (Pflegebetrieb seit 11.10.2026)

> Das bisherige, ausführliche CLAUDE.md liegt unter [docs/ARCHIV-CLAUDE-2026-10-10.md](docs/ARCHIV-CLAUDE-2026-10-10.md).
> Es beschreibt den Prüfprozess (Vorlage → Gegenprüfung → Opus-Bau mit Halten → Nachmessung → Golden Master → Matrix-Form),
> der am 10.10.2026 **ausgesetzt** wurde (Entscheid Gernot).
> Die Konsolidierung (10./11.10., 31 Funde, v4.1.6) war der Abschluss der aktiven Phase; seitdem **Pflegebetrieb**.
> Was dort als Regel steht, gilt als **Hintergrundwissen**, nicht als Pflicht — außer den hier genannten Punkten.

## Was eedc ist

**eedc** (Energie Effizienz Data Center) — PV-Analyse als HA-Add-on und Standalone. FastAPI + React + SQLite.
Detail: [Architektur](docs/ARCHITEKTUR.md) · [Entwicklung](docs/DEVELOPMENT.md) (mit **Bereichs-Karte**: Bereich → Module → Tests → GM → Handbuch) · [Berechnungen](docs/BERECHNUNGEN.md) ·
[HA-Parität](docs/HA-PARITAET.md) · [ADR-001 Layer](docs/ADR-001-BERECHNUNGS-LAYER.md) · [ADR-002 Invarianten](docs/ADR-002-WURZELMUSTER.md) · [Style-Guide](docs/KONZEPT-STYLE-GUIDE.md).
Version: [CHANGELOG.md](CHANGELOG.md) (oberster Abschnitt) bzw. `eedc/backend/core/config.py::APP_VERSION`.

| Repo | Rolle |
| --- | --- |
| **eedc-homeassistant** (dieses, `/home/gernot/claude/eedc-homeassistant`) | Source of Truth, HA-Add-on, Website, Docs — **hier arbeiten** |
| **eedc** (`/home/gernot/claude/eedc`) | Standalone-Spiegel, **nur** per `scripts/release.sh` |
| **eedc-community** (`/home/gernot/claude/eedc-community`) | Community-Server, eigenes Repo; Deploy unabhängig vom Add-on-Release, auf Gernots Wort (Nr. 5) |

## Arbeitsmodus Pflege (Entscheid Gernot 10./11.10.2026, präzisiert 15.10.2026)

> **Einstieg jeder Sitzung: `~/.claude/plans/STAND.md`** (ein Blatt, wird überschrieben; Stand, laufende Stufe, nächste Etappe, Release-Entscheid).
> **Stand-Blatt (Gernot 5.12.2026):** `~/.claude/plans/STAND.md` wird nur überschrieben, nachdem jeder Entscheid, jedes Go und jeder offene Punkt
> der alten Fassung als gebaut (mit Beleg), ausdrücklich geschlossen oder in die neue Fassung übernommen belegt ist.

> **Was der Modus bezweckt (Gernot 15.10.):** Token sparen an zwei Stellen — die Session verspricht Meldern nicht mehr schnell
> eedc-Lösungen für externe Probleme, Sonderlocken und Erweiterungswünsche, und Gernot hält sich mit neuen Ideen zurück.
> **Fehlerbeseitigung läuft weiter.** Das Konzept «eedc nach HA-Bauform» ist gebaut (S1–S5, Releases 4.1.3 · 4.1.8 · 4.1.9; die
> Matrix-xfail sind abgebaut). Eine künftige Bauform-Etappe behält den Stufen-Apparat (Golden Master über die Kopien, Lab,
> Nachmessung), weil sie jede Tages-/Stundenzahl anfasst. Der Modus ist kein Stopp, sondern eine Bremse für Zusagen und Neuvorhaben.
>
> **Präzisiert 23.10.2026 (Gernot, bis auf Widerruf): die Bremse gilt nur nach außen** — Zusagen, Melder-Antworten, Sonderlocken,
> Erweiterungswünsche. Intern entscheidet Gernot je Vorhaben über den Einsatz des Budgets; «keine Refactoring-Serie» (Nr. 1) heißt
> seitdem «nur nach Gernots Go» (so das Komplexitäts-Paket RF-29 … RF-39 vom 23./24.10.2026 mit dem Apparat der RF-Serie:
> Golden Master je Funktion, Fable-Nachmessung je Sitzung, Gegenprüfung bei Wächter-Berührung).

1. **Eingang nur Melder** (GitHub-Issues, simon42-Forum T89667, photovoltaikforum T258098, community-smarthome T10057, PN — **Gernot
   liest die Kanäle selbst und gibt den Beitrag weiter; keine routinemäßigen Melder-Sweeps durch Agenten** — **Ausnahme (Gernot 13.11.2026):**
   das Diagnose-Postfach wird zu Sitzungsbeginn lesend geprüft; jede Änderung — als gelesen markieren, eine bearbeitete Mail in den Ordner
   «erledigt» verschieben, löschen — und jede weitere Aufgabe am Postfach (etwa antworten) nur nach Gernots OK; Werkzeug und Zugang im Memory
   `reference_diagnose_postfach`) **und das Fundregister**
   (`~/.claude/plans/fundregister.yaml` — das EINE Register; Stand 11.10.: 0 offen). Keine zweite Liste neben dem Register. Wünsche
   stehen in #110 «Gesammelt» ohne Termin.
   Keine Matrix-Sweeps, keine Beobachtungsliste abarbeiten, keine Refactoring-Serie, keine neuen Vorhaben aus dem Index.
2. **Fund nur bei Wirkung:** falsche Zahl, die ein Anwender sieht · Absturz · Datenverlust. Sonst Antwort oder Handgriff.
   **Die Register-Disziplin gilt unverändert** (Gernot 10.10.): kein Eintrag ohne Analyse am HEAD, drei Tore (gemessen · abgeglichen ·
   Folge nennbar und „schon gedeckt?"), Klassen-Dreifrage, Band, Einwertung durch den Master und Entscheid Gernot — vorher ist es
   `verdacht`. Keine Sammelaufnahme, keine Sammelkategorie, kein Doku-Abschnitt ohne Genehmigung. Reduziert ist nur der Bau-Apparat (Nr. 3).
   **Melder-Antwort beginnt beim Daten-Checker (Gernot 11.11.2026):** erst prüfen, ob ein Befund mit Lösungsweg (`code` im Katalog
   `services/daten_checker/handgriffe.py`, Datei `docs/daten-checker/<code>.md`, Handbuch «Daten-Checker» §4) den Fall deckt, und den Melder
   darauf verweisen — Handgriff mit dem Knopf-Text, Schritte des Lösungswegs. Deckt kein Befund den Fall und hat er Wirkung, gehört zum Fix
   **ein neuer Befund** (Code, Ziel oder Aktion, Lösungsweg-Datei, Wächter W-1/W-2/W-13/W-14), nicht nur die Korrektur.
3. **Ein Fund-Päckchen = eine Opus-Sitzung** (3–5 Punkte), ohne Vorlage, ohne Gegenprüfung, ohne Nachmessung, ohne Golden Master,
   ohne neue Matrix-Form, ohne neuen Wächter. Bestehende Wächter und Matrizen laufen in CI mit. **Eine Bauform-Etappe** behält
   den Apparat des Bauplans (Golden Master, Lab, `nachmesser-fable`).
   **Gekürzt (Gernot 16.10.2026, nach vier Runden à 0,5–1,5 h):** Punkte **sammeln und in einem Lauf** bauen statt serieller Runden;
   Melder-Eingänge warten bis zum nächsten Päckchen, außer P1. **Keine Sprengsätze.** Golden Master **nur**, wenn Monats-Fakten oder
   der Layer (`core/berechnungen/`) berührt sind. Komplexität prüft der Wächter in der Suite, keine Einzelmessung im Bericht.
   **Bericht: Kopf · je Punkt drei Zeilen (gemessen · gebaut · Checker) · eine Gate-Zeile · Commit-Paket** — keine Etappen-Prosa,
   Ablage nur für Messskripte, die ein Register-Eintrag nennt.
   **Tests in drei Stufen (Gernot 1./2./4.12.2026; Zeiten und Beleg-Buch 20.12.2026).** **Vor jedem Commit** fährt der Master
   `scripts/commit-gate.sh` (ein Befehl): ist kein Backend-Produktcode und keine Test-Infrastruktur geändert, nur `ruff`, die
   geänderten Testdateien, die Wächter-Liste (`-k "konformitaet or waechter or wurzelmuster or rechenstellen or komplexitaet or
   dateilaenge or layer or budget or uebersicht or schwester"`) und die Tests, die einen berührten Bereich außerhalb des Backends
   lesen (≈ 2 min); sonst der Commit-Satz — alle Tests außer der Nacht-Liste (höchstens 5 min; auf ihr steht, was ab der Schwelle
   dauert oder eine geteilte Welt aufbaut, erzeugt mit `scripts/commit_satz.py`, Regel in docs/DEVELOPMENT.md). **Jeder grüne Lauf**
   (Gate, Nacht, Release) trägt seinen Stand — den Inhalt jeder Datei, nicht HEAD — ins Beleg-Buch
   (`~/.cache/eedc/beleg-buch.jsonl`); das Commit-Gate fährt nichts, was ein Eintrag von heute für denselben Stand belegt, nennt den
   Fall und fährt Frontend- und Doku-Schritt nur bei berührtem Bereich (Regel im Kopf von `scripts/beleg_buch.py`). **Jede Nacht um
   01:30** läuft die volle Suite am Stand von HEAD (`scripts/suite-nachtlauf.sh`) und legt die Dauern je Test ab; das Ergebnis steht
   in `~/.cache/eedc/nachtlauf/letzter.txt` und wird zu Sitzungsbeginn gelesen. Ein roter Nachtlauf wird vor allem anderen behoben.
   **Sonntags** laufen dort zusätzlich die Gegenproben, die volle Matrix und die Übergangs-Tests (außer GitHub «Tests» war in den
   letzten sieben Tagen bei einem Release grün); die Zeitzone Auckland fährt CI wöchentlich. **Die Bau-Sitzung** fährt während der
   Arbeit `ruff` und die berührten Testdateien, am Ende einmal `scripts/commit-gate.sh` mit eigenem Log (`EEDC_COMMIT_GATE_LOG`) —
   keine volle Suite. **Vor einem Release** fährt `release.sh` die volle Suite nur, wenn das Beleg-Buch keinen grünen Eintrag
   «volle Suite» von heute mit gleichem Produktcode und gleicher Test-Infrastruktur trägt.
   Golden Master nur die, deren Kopien den berührten Pfad tragen; die Reichweite steht im Bericht.
4. **Fable nur zur Triage** auf Gernots Ruf, kurz.
5. **Commit je Päckchen mit expliziten Pfaden** (nie `git add -A`), nach grünem `scripts/commit-gate.sh`; **kein Push, kein Tag
   außerhalb von `scripts/release.sh`** (Gernot 10.10.: mehrere Repos, nur das Release hält sie gleich; «pushen ohne taggen» hat
   Probleme gemacht). Release, wenn ein Melder-Fix drin ist, sonst derzeit monatlich (Gernot 12.11.2026) — per
   `scripts/release.sh <version>` auf Gernots Wort. **Der Community-Server (`eedc-community`) wird unabhängig vom Add-on-Release
   ausgerollt** (Push auf `main` dort, auf Gernots Wort; Gernot 3.12.2026). Ändert er einen Wert oder Namen, den das Add-on
   beschriftet, geht er erst mit dem Release, das die passende Beschriftung bringt.
6. **Nichts öffentlich ohne Go** — Issue-Kommentare, Foren-Texte, #110-Änderungen legt die Session vor, Gernot entscheidet (GitHub
   darf die Session nach dem Go selbst posten; Foren postet Gernot).
7. **Doku gehört zum Fix:** CHANGELOG `[Unreleased]`, `docs/WAS-IST-NEU.md`, betroffenes Handbuch; `./scripts/sync-help.sh` spiegelt.
   **Schreibregel (Gernot 23.12.2026):** Ein Dokument unter `docs/` trägt die geltende Regel und ihren Grund, nicht ihren Hergang;
   Datum, Anlass und was vorher galt stehen im Commit-Text. Ausnahme: entschiedene Fälle mit Datum in `docs/HA-PARITAET.md` und
   `docs/FACHREGELN.md`.

## Entwicklung und Gates

```bash
cd eedc && source backend/venv/bin/activate          # Python 3.11
uvicorn backend.main:app --reload --port 8099         # Backend;  Frontend: cd eedc/frontend && npm run dev
# Vor jedem Commit (Master) und am Ende der Bau-Sitzung: ./scripts/commit-gate.sh — ohne Backend-Code ≈ 2 min (ruff + Wächter +
# Leser des berührten Bereichs), sonst Commit-Satz ≤ 5 min; am selben Stand ein zweites Mal: «belegt», kein Lauf.
# Während der Bau-Sitzung (lokal):
ruff check backend                                    # Lint-Gate (F + E9, eedc/ruff.toml), läuft auch in CI
python -m pytest backend/tests/<berührte Dateien> -q
cd eedc/frontend && npm run lint && npx tsc --noEmit && npm run test
./scripts/sync-help.sh && (cd website && npm run build)   # nur bei Doku-Änderung
# Volle Backend-Suite (≈ 42 min, Stand 4.12.2026: 14 693 Tests): fährt der Nachtlauf um 01:30 (`scripts/suite-nachtlauf.sh`, Ergebnis
# `~/.cache/eedc/nachtlauf/letzter.txt`), nicht die Sitzung; CI fährt sie beim Release-Push in UTC, Auckland wöchentlich.
# Summenzeile = `N passed` und sonst nichts — skipped/xfailed/warnings sind Arbeitsvorrat, kein Normalstand (Gernot 24.10.2026);
# benannte Matrix-Grenzen zählen grün und stehen im Register der Matrixdatei (test_pv_achse_matrix.py::URSACHE/ROT).
```

**Werkzeug außerhalb der Repos (Gernot 6.12.2026):** `~/claude/eedc-werkzeug/` (`README.md`: eine Zeile je Werkzeug), Daten und Läufe
`~/claude/eedc-werkzeug-daten/`; neues dauerhaftes Werkzeug entsteht dort, nicht in `~/.claude/plans`.
Vor einem Release: Kandidat ins HAOS-Lab (`bash ~/claude/eedc-werkzeug/lab/lab-rc.sh <rc> <version>`, Lab `192.168.50.20`),
Gernot klickt durch, dann `./scripts/release.sh <version>` (bumpt fünf Versionsdateien, taggt, pusht beide Repos, baut Images).
**Ladezeit-Tabelle einmal wöchentlich nachts (Gernot 9.12.2026, gekürzt 22.12.2026):**
`~/claude/eedc-werkzeug/ladezeiten/wochenlauf.sh` fährt samstags um 03:00 `tabelle.sh` — misst je Sicht die Zeit bis zum Inhalt an
den zwei Mess-Datensätzen und vergleicht mit dem vorigen Lauf; das Ergebnis steht in `~/.cache/eedc/ladezeiten/letzter.txt` und wird
zu Sitzungsbeginn gelesen. Einen weiteren Lauf gibt es nur bei Verdacht aus externer Kommunikation oder bei einer internen
Auffälligkeit — keinen eigenen Lauf vor einem Release. Eine Sicht, die langsamer geworden ist, wird eingewertet.
Grenze: Wechsel in laufender App höchstens 2 s, App-Start direkt auf eine Sicht höchstens 3 s (Mess-Datensatz des Melders, Dev-Box);
Ausnahmen Daten-Checker-Seite und erster Aufruf des Tages.
Danach `gh run list` in **beiden** Repos prüfen. Galerie-Screenshots nur auf Nachfrage (`scripts/galerie-screenshots.mjs`).
Produktiv-Box `10.100.1.13:8099` **nur lesen**; `eedc/data/eedc.db` nie anfassen; kein Serverstart gegen die Demo-DB mit Broker.

## Harte Regel – Zähler und HA-Parität (nicht verhandelbar; freigegeben von Gernot 18.12.2026)

Gilt für jede Plan-, Bau-, Mess- und Erhebungs-Sitzung in jedem Effort: keine Empfehlung, kein Bau, kein Nebenfund gegen
diese Regel. Eine Abweichung gibt es nur im absoluten Ausnahmefall, als «Abweichung von der Harten Regel» benannt, mit Grund
und mit Gernots Entscheid in [docs/HA-PARITAET.md](docs/HA-PARITAET.md). Dort stehen auch die Messungen an HA und die
entschiedenen Fälle.

1. **Maßstab.** Für jeden zugeordneten Zähler und jeden Zeitraum (Stunde, Tag, Monat in der Zeitzone von HA) ist die Menge in
   eedc die Menge, die Home Assistant für denselben Zeitraum führt (Differenz über `sum`). Quellen ohne HA (MQTT,
   Geräte-Connector) rechnen nach derselben Logik: Differenz der Zählerstände, Reset-Erkennung wie HA.
2. **Drei Zustände, nie vermischen.** (a) Kein Zähler zugeordnet: es gibt keinen Zählerwert; ein Ersatz ist nur erlaubt, wo er
   in docs/HA-PARITAET.md als «bewusst so» steht. (b) Zähler zugeordnet, die Quelle führt im Zeitraum keine Zeile: der Wert
   fehlt. (c) Die Quelle führt eine Zeile: der Wert gilt, auch 0 — eine 0 ist nie «—».
3. **Ausfall.** Zwischen zwei gültigen Zählerständen steht nichts. Die ganze Menge bis zum nächsten gültigen Stand steht an
   diesem Messpunkt, wie in HA. Die Summe über einen Zeitraum, der Ausfall und Rückkehr enthält, bleibt unverändert.
4. **Verboten:** Interpolieren, Glätten, Verteilen einer Menge auf leere Stunden oder Tage, Ersetzen fehlender Stände oder
   fehlender Zeilen durch 0, Füllen der Lücke oder der 0 eines Zählers aus einem anderen Pfad (Leistung, Prognose, Vormonat,
   Vorjahr, Anteil), stilles Einmischen solcher Werte in IST-Reihen.
5. **Randpunkte.** Die Menge eines Zeitraums ist der letzte Stand im Zeitraum minus der letzte Stand vor seinem Beginn —
   dieselbe Regel für HA-Statistik (SQLite, MariaDB/MySQL), MQTT-Inbound und Geräte-Connector.
6. **Abgeleitete Größen.** Ein fehlender Wert geht nie als 0 in eine Rechnung. Summen zählen die vorhandenen Werte und sind
   als unvollständig beschriftet; Differenzen und Quoten mit fehlendem Eingang zeigen «—»
   ([docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md](docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md) §3). Den Ausfall nennt der Daten-Checker
   mit Lösungsweg an der Quelle.
7. **Der Monatsabschluss geht vor** (Eingabe oder Import): Monat und Jahr zeigen den gespeicherten Wert, eine Tabelle mit
   Summe zeigt die Summe ihrer Zeilen, die Abweichung zu HA nennt der Daten-Checker — damit Ungereimtheiten zwischen HA und
   Wirklichkeit ausgeglichen werden können und der Anwender prüft, was richtig ist.
8. **Wenn HA sich nicht einig ist (Datenbank ≠ Anzeige):** es gilt nicht pauschal eine Seite. Der Fall wird in HA gemessen,
   analysiert — was ist für die Anzeige in eedc richtig, und warum — und mit Gernots Entscheid in die Liste
   «HA: Datenbank ≠ Anzeige» in docs/HA-PARITAET.md eingetragen. Das gilt nur für solche Fälle; im Regelfall sagen beide
   dasselbe.
9. **Entschieden bleibt entschieden.** Ein Fall, der in docs/HA-PARITAET.md steht, ist kein Nebenfund und wird nicht
   zurückgedreht; die Code-Stelle trägt die Kennung des Falls. Wer ihn ändern will, bringt eine neue Messung in HA mit und
   legt sie Gernot vor.
10. **Beleg.** Eine Aussage über das Verhalten von HA braucht eine Messung in HA oder die Lesung des HA-Quelltexts, mit Datum.
    Bestandscode, Tests und ältere Doku von eedc sind kein Beleg und kein Konzept gegen diese Regel; eine Bestandsstelle,
    die der Regel widerspricht, wird dem Master gemeldet — nicht als Muster kopiert, nicht still umgebaut.

## Code-Regeln, die bleiben (kurz; Begründung im Archiv)

- **Quellentreue (Grundregel; Ziel seit Juli 2026, Datenbank im September 2026 darauf umgestellt, Wortlaut Gernot 19.11.2026):** eedc zeigt und rechnet nur mit Werten, die in Home Assistant bzw. der Quelle
  nachvollziehbar sind. Quellwerte werden nicht überbrückt, verteilt, geschätzt oder berichtigt; ein Fehler der Quelle ist ein
  Befund im Daten-Checker mit Lösungsweg an der Quelle. Vor jedem Konzept wird zuerst gemessen, was Home Assistant bzw. die
  Quelle kann.
- **Reichweite im Konzept (Gernot 24.11.2026):** Ein Vorhaben, das Quellen, Zuordnung oder die Bildung von Stunden-, Tages- oder
  Monatswerten berührt, wird erst gebaut, wenn das Konzept die Reichweite nennt: jede Stelle, die die Größe liest, schreibt oder prüft
  (Sicht, Bestandsweg, Kanal, Monats-Fakten, Daten-Checker, Export), mit Code-Ort und heutiger Regel, über alle Anlagen-Varianten —
  und was eedc nicht löst, mit dem Ort der Abgrenzung in der Doku. Eine Lücke in dieser Liste ist ein Halt vor dem Bau. Dasselbe gilt
  für die Antwort auf eine Halt-Frage, die eine Auswahl- oder Rechenregel ändert.
- **Fachregeln je Bereich:** `docs/FACHREGELN.md` trägt die Fachregeln je Bereich der Bereichs-Karte mit Status (gemeinsam
  entschieden · Vorschlag der Sitzung) und Quelle je Satz; der Hook `scripts/fachregeln-hook.py` (`.claude/settings.json`) gibt
  sie beim ersten Zugriff auf eine Datei des Bereichs in jede Sitzung und Unter-Sitzung. Eine Fachregel wird gemeinsam mit
  Gernot entschieden und dort im selben Vorhaben eingetragen; Wächter `backend/tests/test_fachregeln_waechter.py`.
- **Übersicht zuerst, dann Code-Ort:** eine Größe zuerst in `docs/UEBERSICHT-GROESSEN.md` nachschlagen (Bedeutung, Herkunft,
  Code-Ort, Regel-Anker, Test). Die drei erzeugten Referenzen (`UEBERSICHT-GROESSEN.md`, `SENSOR-REFERENZ.md`, `MQTT_INBOUND.md`) nie
  von Hand ändern; nach Änderungen an ihren Quellen (u. a. Feld-Registry, `feld_auswertungen.py`, Kanal-Katalog, `monats_fakten/fakten*.py`,
  `lib/werte/registry.ts`, `ha_sensors_export.py`, `mqtt_topic_registry.py`, BERECHNUNGEN-Überschriften, Bausteine `docs/sensor-referenz/`,
  `docs/mqtt-inbound/`) `./scripts/groessen-uebersicht.sh && ./scripts/sync-help.sh` (der Wächter sagt es sonst). Hand-Wissen nur in
  `groessen_hand.yaml`.
- **Monatsgrößen nur aus den Monats-Fakten** (`services/monats_fakten/`, ADR-002/P10) — nie `InvestitionMonatsdaten` selbst falten.
- **`Monatsdaten.pv_erzeugung_kwh` nur über `lade_pv_je_monat`/`pv_summe_je_monat` lesen** (P7), nie programmatisch füllen.
- **Kennwerte über `core/investition_kennwerte.py`** (`get_erzeuger_kwp` statt `inv.leistung_kwp`, P3-a).
- **Eine Formel, ein Ort:** Aggregat-Formeln in `core/berechnungen/`; CO₂ nur über `berechne_co2_bilanz` (DI-2); Ersparnis/USt/CO₂
  auf `eigenverbrauch_ohne_verluste_kwh` (P15); der Client rechnet nichts (`check:co2-roh`, `check:kennwert-roh`).
- **SQLAlchemy JSON:** nach Änderung `flag_modified(obj, "feld")`. **0-Werte:** `is not None`, nie `if val`.
- **Schreibrouten:** `Depends(get_db, scope="function")` (N-530). **`log_activity(..., db=db)`** in Funktionen mit Sitzung (N-532).
- **Design:** keine Hex-Farben außerhalb `lib/colors.ts` (`npm run check:design` = 0); eine Komponenten-Klasse = eine SoT-Komponente;
  Typ-Reihenfolge `INVESTITION_TYP_ORDER`; „eedc" klein; „% " mit Leerzeichen.
  Hinweis zur Datenlage auf Cockpit, Komponenten, Auswertungen und Community-Reitern: Symbol «siehe Daten-Checker» am Wert
  (Style-Guide A7), kein Satz auf der Seite; nur wo ein Befund den Fall deckt (Gernot 18.12.2026).
- **Zeitzone:** eedc folgt HA, kein Pin. **Legacy `ha_sensor_*`-Spalten** bleiben im Model.
- **Rechenstellen (seit Päckchen Z, 9.11.2026):** in Routen, Services und Sichten entsteht keine neue Formel der Gestalten Quote, Differenz oder Produkt
  zweier Fach-Größen, Menge × Preis, Menge × Zahl — sie gehört in `core/berechnungen/` (Backend) bzw. als Feld in die Antwort (Client zeigt). Wächter
  `backend/tests/test_dezentrale_rechenstellen.py` (Werkzeug `werkzeug_rechenstellen.py`, Baseline `rechenstellen_baseline.txt`) und
  `npm run check:rechenstellen` (`frontend/rechenstellen-baseline.txt`); beide Baselines schrumpfen nur, ein verwaister Eintrag ist rot. Erlaubt bleiben
  Einheitenumrechnung, Zähler, Summen, Verteilung nach Anteil und die Monats-Fakten selbst (ADR-002/P10).
- **Testkosten (Gernot 2.12.2026):** Tests mit simuliertem Betrieb sind teuer; jede eigene Testwelt kostet in jedem Lauf rund eine
  halbe Minute. Deshalb: (1) Eine neue Testwelt gibt es nur, wenn keine vorhandene die Datenlage trägt; sie wird benannt und geteilt,
  nicht je Testdatei neu gebaut. (2) Weitere Prüfungen derselben Datenlage kommen in denselben Test, nicht in einen neuen Test mit
  eigener Welt. (3) Die Gegenprobe (Sprengsatz) läuft im selben Test auf derselben Welt. (4) Eine geschlossene Matrix (jede Feldart ×
  jeder Weg) ist ein Werkzeug des Baus: täglich läuft je Zeile und Spalte ein Vertreter, die volle Matrix läuft mit den Gegenproben
  (bei geänderter Datei, je Release, wöchentlich). (5) Jeder Bau-Bericht nennt die Sekunden, die seine neuen Tests der vollen Suite
  hinzufügen, und für jede Testdatei über 60 Sekunden die Regel, deren Bruch ein Anwender als falsche Zahl, Absturz oder Datenverlust sähe.
- **Kognitive Komplexität:** Schwelle 50 je Funktion, keine über 100; Wächter `backend/tests/test_kognitive_komplexitaet.py`
  mit Baseline, die nur schrumpft (Neuschreiben per Befehl im Docstring). Ein Neuzugang über 50 wird aufgeteilt (Bauform RF-1).
  Datei-Kriterium 900 netto-Codezeilen: keine neue Datei darüber, eine Bestandsdatei wächst höchstens 2 % — Wächter
  `backend/tests/test_dateilaenge.py` und `npm run check:dateilaenge`, Baselines schrumpfen nur.
- **Abhängigkeiten:** Absicht in `backend/requirements.txt`, ausgeliefert wird `requirements.lock` (Anleitung im Kopf der
  txt; nach jeder Änderung neu erzeugen). Das Standalone-Dockerfile liegt im Spiegel `eedc` und braucht dieselbe Änderung von Hand.

## Community

Client ↔ Server nur über `backend/api/routes/community.py` (Proxy); Datenmodell-Änderungen in beiden Repos (`community_service.py`
↔ `eedc-community/backend/schemas.py::MonatswertInput`). Der Server rechnet nicht nach.

## Roadmap

GitHub [#110](https://github.com/supernova1963/eedc-homeassistant/issues/110) — nur auf Gernots Aufforderung ändern.
