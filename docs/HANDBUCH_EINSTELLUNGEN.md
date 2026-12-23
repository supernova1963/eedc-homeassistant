
# eedc Handbuch — Teil III: Einstellungen

> Dieses Handbuch ist Teil der eedc-Dokumentation.
> Siehe auch: [Teil I: Installation & Einrichtung](HANDBUCH_INSTALLATION.md) | [Teil II: Bedienung](HANDBUCH_BEDIENUNG.md) | [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) | [Infothek](HANDBUCH_INFOTHEK.md) | [Wärme & Klima](HANDBUCH_WAERME_KLIMA.md) | [Sensor-Referenz](SENSOR-REFERENZ.md) | [Glossar](GLOSSAR.md)

---

## Inhaltsverzeichnis

1. [Einstellungen-Überblick](#1-einstellungen-überblick)
2. [Stammdaten](#2-stammdaten)
3. [Komponenten](#3-komponenten)
4. [Infothek & Berichte](#4-infothek--berichte)
5. [Daten](#5-daten)
6. [Integration](#6-integration)
7. [Datenquellen — feld-zentrische Zuordnung](#7-datenquellen--feld-zentrische-zuordnung)
8. [System](#8-system)
9. [Hintergrund: Energieprofile & Snapshot-Architektur](#9-hintergrund-energieprofile--snapshot-architektur)

---

## 1. Einstellungen-Überblick

Alles Einrichten und Datenpflegen liegt gesammelt unter **Einstellungen** (Zahnrad in der oberen Leiste). Statt eines Dropdowns führt der Eintrag zu einem **Kachel-Raster**, das nach sieben Kategorien gegliedert ist:

| Kategorie | Zweck |
|-----------|-------|
| **Stammdaten** | Anlage, Strompreise, Solarprognose, Community-Share |
| **Komponenten** | Geräte je Typ anlegen und pflegen (PV, Speicher, Wärmepumpe, E-Auto, Wallbox, Balkonkraftwerk, Sonstiges) |
| **Infothek** | Wissensbasis (Verträge, Dokumente) und die PDF-Berichte |
| **Daten** | Monatsdaten & Monatsabschluss, Energieprofil-Pflege, Daten-Checker, Ersteinrichtung |
| **Integration** | Verbindungen (MQTT-Broker, Home Assistant), Export, Statistik-Import, Import-Assistenten |
| **Datenquellen** | feld-zentrische Zuordnung: welche Quelle den Wert jedes eedc-Feldes liefert |
| **System** | Allgemein (Theme), Demo-Daten, Backup, Protokolle |

### 1.1 Suche und Status

- **Suche:** Über dem Kachel-Raster gibt es ein Suchfeld („Suchen in allen Einstellungen …"). Es durchsucht **alle** Kategorien gleichzeitig nach Namen und Schlagworten — tippst du z. B. „Token", „CSV" oder „Autarkie", erscheinen die passenden Kacheln quer über die Kategorien.
- **Status-Anzeigen:** Kacheln, deren Bereich Aufmerksamkeit braucht (z. B. eine nicht getestete Verbindung), tragen ein kleines Status-Symbol im Block-Kopf. Die Farbe folgt der app-weiten Schwere-Skala (grün = ok, blau = Info, amber = Warnung, rot = Fehler, grau = kein Zustand). Ein Tooltip nennt den Grund.

### 1.2 Kacheln sind Blöcke

Jede Kachel ist ein **Block** im Sinne von [Teil II §1.3](HANDBUCH_BEDIENUNG.md#13-das-block-modell-klappen-fokussieren-umsortieren-parken): Klick auf den Kopf klappt sie auf, und über das Vergrößern-Symbol (⤢) öffnest du den Inhalt als konzentrierte Vollbild-Ansicht — praktisch bei datendichten Flächen wie der Monatsdaten-Tabelle, dem Daten-Checker oder der Datenquellen-Zuordnung. Die Konfiguration passiert **direkt im Block** (früher lag vieles hinter „öffnen" auf eigenen Seiten).

> **Direktlinks:** Viele Stellen in eedc verlinken direkt auf die passende Einstellungs-Kachel (z. B. die Sprung-Knöpfe im Daten-Checker, „Bearbeiten" in den Komponenten-Sichten, das Zahnrad-Symbol in der Status-Fußzeile). Der Ziel-Block öffnet sich dann automatisch.

---

## 2. Stammdaten

Die **Stammdaten** beschreiben, was deine Anlage ist und mit welchen Rahmenwerten eedc rechnet.

### 2.1 Anlage

Der Anlage-Block zeigt eine Tabelle deiner Anlagen mit einem Bearbeiten-Modal (auch bei nur einer Anlage). Pro Anlage pflegst du:

- **Name, Adresse, Koordinaten, Bundesland** (das Bundesland speist die regionalen Community-Vergleiche).
- **Straße & Hausnummer** fließen in die Geokoordinaten-Ermittlung ein (Nominatim versteht „Musterweg 12"); der Standort wird damit exakter, auch wenn Wetter- und PVGIS-Raster grob bleiben. Ermittelt wird beim Verlassen der Felder „PLZ“, „Ort“ und „Straße“, solange Breiten- und Längengrad leer sind oder eben erst so ermittelt wurden — eingetragene oder gespeicherte Koordinaten überschreibt eedc nicht; zum Neu-Ermitteln beide leeren.
- **MaStR-ID** — Marktstammdatenregister-ID mit direktem Link zum Register.
- **Versorger & Zähler** — Strom-, Gas- und Wasserversorger mit beliebig vielen Zählern (Bezeichnung, Kundennummer, Portal-URL, Zählernummer). Beim Anlegen eines Stromvertrags in der Infothek werden Anbieter, Tarif und Zählernummer aus diesen Versorger-Daten vorbelegt.

> **Ausrichtung & Neigung gehören ans PV-Modul, nicht an die Anlage.** Seit der Umstellung auf PV-Modul-Investitionen werden die früheren Anlage-Felder „Ausrichtung"/„Neigung" nicht mehr gepflegt — sie stehen jetzt pro Modul-String im Komponenten-Formular (siehe [§3](#3-komponenten)). Die alten DB-Spalten bleiben für Bestandsinstallationen erhalten, der aktive Code greift nicht mehr darauf zu.

**Wettermodell** (steuert Kurzfrist-Prognose und Wetter-Autofill):

- **auto** (Standard): eedc wählt automatisch (Bright Sky für DE, sonst Open-Meteo best_match). Maßgeblich ist dabei das **Land** aus den Stammdaten — bis zur Korrektur von [#386](https://github.com/supernova1963/eedc-homeassistant/issues/386) entschied allein ein Koordinaten-Rechteck, das halb Österreich und die Nordostschweiz mit einschloss (siehe [§2.1a](#21a-eedc-außerhalb-deutschlands)).
- **MeteoSwiss ICON-CH2** (2 km, empfohlen für alpine Standorte), **ICON-D2** (2,2 km, DWD/DE), **ICON-EU** (mittlere Auflösung), **ECMWF IFS** (global, 0,25°).

Bei fester Modellwahl versucht eedc zuerst das gewählte Modell und fällt bei fehlenden Daten auf den besten verfügbaren Anbieter zurück (Kaskade). Die verwendete Quelle wird pro Tag in der [Aussicht](HANDBUCH_BEDIENUNG.md#25-aussicht) mit einem Kürzel (MS/D2/EU/EC/BM) angezeigt.

> **Die Wahl gilt ab sofort für jeden Weg, auf dem ein Monats-Wetterwert entsteht.** Früher holte der **CSV-Import** seine Werte immer von Open-Meteo, während der Knopf im Monatsabschluss den hier eingestellten Anbieter fragte. Das fiel nicht auf, weil beide plausible Zahlen liefern — aber sie messen **Sonnenstunden nicht gleich**: für denselben Monat und denselben Ort stehen 380 h (Open-Meteo) gegen 232 h (Bright Sky/DWD). Bei der **Globalstrahlung** sind es nur 12–16 %, bei den Sonnenstunden das **Anderthalb- bis Doppelte**.
>
> Wer Monate teils importiert und teils über den Knopf geholt hat, trägt deshalb eine Reihe auf **zwei Linealen** — und ein Jahresvergleich daraus sagt etwas über die Quelle, nicht über die Sonne. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) meldet das jetzt, und die [Reparatur-Werkbank](HANDBUCH_ENERGIEPROFIL.md) zieht die ganze Reihe auf eine Quelle nach.
>
> **Warum die Zusage trotzdem „je Anlage" heißt und nicht „für alle":** Bright Sky ist der DWD, sein Stationsnetz endet an der Staatsgrenze. Eine Anlage in Österreich oder der Schweiz kann gar nicht auf dasselbe Lineal wie eine deutsche — sie braucht nur ihr **eigenes**, durchgehend.

> **Seit v4.0.2 wirkt die Modellwahl auf *alle* Prognose-Sichten** — auch auf die eedc-Tagesprognose, die Stundenprofile und die Prognose-Sensoren in Home Assistant. Bis dahin rechneten diese unabhängig von der Einstellung mit `auto`. Wer ein anderes Modell gewählt hat, sieht dort einmalig andere Zahlen.
>
> **Nicht mehr verfügbar (Stand Juli 2026):** Für **ECMWF Seamless**, **MeteoSwiss Seamless** und **ECMWF IFS (9 km)** liefert Open-Meteo keine Strahlungsdaten mehr. eedc erkennt das und rechnet für diese Anlagen mit `auto` weiter — die Prognose bleibt vollständig, die Modellwahl greift aber nicht. Empfehlung: **ICON Seamless** (Deutschland) bzw. **MeteoSwiss ICON-CH2** (Alpenraum).

**PV-Prognose-Quelle für diese Anlage:** Hier wählst du, mit welcher Prognose eedc arbeitet — vier Optionen: **eedc-optimiert (Standard)** (Open-Meteo mit anlagenspezifischem Lernfaktor; funktioniert auch ohne Home Assistant), **Solcast (pur, ohne Korrektur)**, **SFML (pur, aus Home Assistant)** (Solar Forecast ML) und **NoxCast (pur, aus Home Assistant)**. SFML und NoxCast lesen ihre Werte aus Home Assistant und setzen deshalb eine **verbundene** Instanz voraus — als Add-on oder über einen langlebigen Zugriffstoken; Solcast kommt über die Solcast-Integration in Home Assistant – den Schlüssel trägst du dort ein, nicht in eedc; ohne verbundenes Home Assistant gibt es Solcast in eedc nicht. SFML und NoxCast stehen nur in der Liste, wenn eedc ihre Integration in Home Assistant erkennt; fehlt eine, sagt ein Satz unter dem Feld, warum (nicht verbunden, Erkennung läuft noch, nicht abrufbar, nicht erkannt). Nach dem Einrichten in Home Assistant kann die Erkennung bis zu 20 Minuten dauern — öffne das Formular danach neu. Ist NoxCast vorhanden, aber nicht verwendbar, steht die Option gesperrt mit dem Grund. Eine gespeicherte Wahl bleibt in der Liste stehen. Was eedc erkannt hat, steht direkt unter der Quellenwahl. Ist die gewählte Quelle nicht erreichbar, rechnet eedc mit seiner eigenen Prognose weiter und sagt es; der Daten-Checker nennt es als Hinweis. Jede Quelle zählt in der Prognosegüte gleich; bei mehreren Anlagen zählt eine Quelle aus Home Assistant nur an der Anlage, an der sie hier gewählt ist ([Prognosen §2.5](HANDBUCH_PROGNOSEN.md#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

**Steuerliche Behandlung:**

- **Keine USt-Auswirkung** (Standard): für Anlagen ab 2023 mit Nullsteuersatz (≤ 30 kWp) oder Kleinunternehmer.
- **Regelbesteuerung**: USt auf Eigenverbrauch wird als Kostenfaktor berechnet (Pre-2023, > 30 kWp, AT/CH). Der USt-Satz ist editierbar (DE 19 %, AT 20 %, CH 8,1 %) und passt sich bei Land-Wechsel automatisch an.

### 2.1b Einstellungen mit einer PIN schützen

**Standardmäßig aus.** Wer sie nicht einschaltet, merkt von diesem Abschnitt nichts.

Die Sperre ist für Haushalte gedacht, in denen mehrere Personen auf eedc schauen: Familie und Besucher sollen die Auswertungen ansehen können, aber nichts verstellen. Du findest sie unter *Einstellungen → Anlage*, unterhalb der Anlagen-Tabelle.

**Was sie tut:** Ist eine PIN gesetzt, wird sie **einmal je Browser-Sitzung** abgefragt, sobald du etwas ändern willst. Das gilt für alles Schreibende — Stammdaten, Strompreise, Monatsabschluss, Import, Reparaturen. **Ansehen ist nie gesperrt** — mit einer Ausnahme: ein Vollbackup (und eine Sicherung vor dem Zurückspielen) stellt eedc erst nach der PIN zusammen, weil die Datei deine Kennwörter enthält. Auch die Umschaltung zwischen heller und dunkler Darstellung bleibt immer frei.

**Was sie nicht ist:** kein Benutzerkonto, keine Rollen, kein Login. eedc weiß nicht, wer davorsitzt — es gibt genau einen Schlüssel. Das Wort „PIN" ist bewusst gewählt: eine Hürde gegen versehentliches oder neugieriges Verstellen, keine Absicherung gegen jemanden, der es darauf anlegt.

**Sie gilt für die ganze eedc-Installation**, nicht nur für die Anlage, in deren Stammdaten du sie einschaltest. Wer mehrere Anlagen führt, hat trotzdem nur eine PIN.

> **PIN vergessen?** Der Rückweg verlangt Zugriff auf die Maschine — absichtlich, denn eine Adresse, die jeder aufrufen kann, wäre keine Sperre.
>
> - **Home-Assistant-App:** Add-on-Konfiguration öffnen, `einstellungen_pin_zuruecksetzen` auf `true`, Add-on neu starten, Option wieder auf `false`.
> - **Standalone:** Container mit `EEDC_PIN_RESET=1` starten.

**Zusammenhang mit der Seitenleiste in Home Assistant:** Seit derselben Version erscheint eedc auch bei Benutzern **ohne** Administratorrechte in der HA-Seitenleiste — etwa auf Wandtablets. Vorher war der Eintrag Administratoren vorbehalten, was für reine Anzeige-Benutzer unpraktisch war. Beides gehört zusammen: der Eintrag macht eedc erreichbar, die PIN entscheidet, wer ändern darf.

### 2.1a eedc außerhalb Deutschlands

eedc lässt sich in **Deutschland, Österreich, der Schweiz und Italien** betreiben — das Land wählst du in den Stammdaten. Was dabei trägt und was nicht, steht hier bewusst offen, damit du es vor der Einrichtung weißt und nicht danach.

**Was überall gleich gut funktioniert**

Die Rechenkerne von eedc kennen keine Landesgrenze: Energiebilanz, Eigenverbrauch, Autarkie, Speicher- und Wärmepumpen-Auswertung, Amortisation und CO₂ arbeiten mit deinen Messwerten und deinen Tarifen. **PVGIS** deckt ganz Europa ab, **Open-Meteo** liefert weltweit Wetter- und Strahlungsdaten. Für alpine Standorte ist **MeteoSwiss ICON-CH2** das genauere Modell — es rechnet auf 2 km Raster und kennt das Relief, das gröbere Modelle glattbügeln.

**Was an Deutschland hängt**

| Funktion | Außerhalb Deutschlands |
| --- | --- |
| **Bright Sky (DWD)** als Wetterquelle | Nicht verfügbar. Das sind Messwerte deutscher Wetterstationen; ihr Netz endet an der Staatsgrenze. eedc nimmt dort automatisch Open-Meteo. |
| **Börsenstrompreise** | DE und AT über aWATTar/EPEX. Für CH und IT gibt es keine Anbindung. |
| **Community-Vergleich nach Region** | Innerhalb Deutschlands nach Bundesland, sonst nach Land. |
| **Kraftstoffpreise** (E-Auto-Vergleich) | DE, AT und IT aus dem EU-Bulletin; für CH rechnet eedc mit den österreichischen Werten als Näherung. |

**Was eedc bewusst *nicht* tut**

Steuerrecht, Netzentgelte, Einspeisevergütungen und Förderprogramme sind in jedem Land anders — und ändern sich dort unabhängig voneinander. eedc bildet sie **nicht** nach. Es rechnet mit den Zahlen, die du einträgst: dein Arbeitspreis, deine Vergütung, dein Umsatzsteuersatz, deine Anschaffungskosten. Der USt-Satz passt sich beim Länderwechsel an (DE 19 %, AT 20 %, CH 8,1 %, IT 22 %), aber ob und wie er auf dich zutrifft, entscheidest du.

Das ist eine bewusste Grenze und keine Lücke, die noch geschlossen wird. Eine Förderdatenbank für vier Länder wäre in dem Moment veraltet, in dem sie fertig ist — und eine falsche Zahl ist schlechter als gar keine. **Wo eedc etwas nicht weiß, fragt es dich, statt zu schätzen.**

### 2.2 Strompreise

Verwalte deine Stromtarife als Tabelle mit Gültigkeitszeiträumen — die Basis jeder Einsparungsberechnung:

- Mehrere Tarife mit **Gültigkeitszeitraum** möglich.
- **Wärmepumpe und Wallbox (gemeinsamer Zähler):** Hängen beide Geräte hinter **einem** Unterzähler mit **einem** Tarif (z. B. §14a Modul 2 mit der Wallbox am Wärmepumpen-Zähler), wähle diese Verwendung — der Tarif gilt dann für Wärmepumpe **und** Wallbox, sein Grundpreis zählt in der Stromrechnung einmal. Den gemeinsamen Netzbezug trägt das Feld **„Netzbezug zum WP-/Wallbox-Tarif (gemeinsamer Zähler)"** an der Wärmepumpe (Datenquellen, §7.2); an der Wallbox wird das Feld dann nicht angeboten. Ein eigener Wärmepumpen- oder Wallbox-Tarif zum selben Stichtag hat Vorrang für sein Gerät — dann ist es kein gemeinsamer Zähler mehr (der Daten-Checker sagt es). Was eedc rechnet: [Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif).
- **Spezialtarife:** Jeder Tarif kann einer Verwendung zugeordnet werden — Standard, Wärmepumpe, Wallbox oder Wärmepumpe und Wallbox (gemeinsamer Zähler). Ohne Spezialtarif nutzt eedc automatisch den Standard-Tarif für die Komponente — und pflegst du im Monatsabschluss einen **Ø-Strompreis**, gilt dieser Ø dann auch für Wärmepumpe und Wallbox (sie hängen am Hauszähler). Aktive Spezialtarife stehen in der Info-Box oben. Ein **eigener Wallbox-Tarif** rechnet mit seinem eigenen Arbeitspreis bzw. seinen eigenen Zeitfenstern — die HT/NT-Fenster des Standard-Tarifs gelten für ihn nicht. **Der Grundpreis eines Spezialtarifs** (zweiter Zähler) gehört zur Stromrechnung: Die Netzbezug-Kosten in *Cockpit → Monat/Jahr*, *Auswertungen → Tabelle*, der Übersicht und im PDF-Monatsbericht tragen die Grundpreise **aller** im Monat gültigen Tarife (Standard plus Wärmepumpe/Wallbox), „davon Grundgebühr" nennt dann die Aufteilung je Tarif (z. B. „Standard 14,00 € · Wärmepumpe 10,00 €"). Er steht nur dort, nicht zusätzlich in der Wärmepumpen- oder E-Mobilitäts-Ersparnis. Ohne Spezialtarif zählt nur der Grundpreis des Standard-Tarifs (einmal). Bis Version 4.1.11 ging der Grundpreis eines Spezialtarifs in keine Zahl ein.
- **Eigener Wärmepumpen- oder Wallbox-Tarif — was eedc damit rechnet:** Mit dem Tarif rechnet eedc die **Stromkosten der Wärmepumpe** bzw. die **Netzladung** der E-Mobilität (Komponenten-Hub, Cockpit, HA-Sensoren), und sein Grundpreis steht in der Stromrechnung. Für die **Stromrechnung** und die **Eigenverbrauchs-Ersparnis** braucht eedc zusätzlich die Menge, die dein Versorger zum Komponenten-Tarif abrechnet: das Feld **„Netzbezug zum WP-Tarif"** an der Wärmepumpe bzw. **„Netzbezug zum Wallbox-Tarif"** an der Wallbox (Datenquellen, §7.2; in einer Zählerkaskade *Z1-Bezug minus Z2-Bezug*, [Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif)). Ist es gemessen, rechnet die Stromrechnung diese Menge zum Komponenten-Tarif und den Rest zum Haushaltstarif (auch je Tag und Stunde, mit HT/NT über genau diese Stunden), die Eigenverbrauchs-Ersparnis bewertet den PV-Strom der Wärmepumpe zum WP-Tarif, und an der Wallbox ist der gemessene Wert die Netzladung (vor evcc). Ohne das Feld bleibt die **PV-Seite** beim Standard-Tarif: Stromrechnung und Ersparnis können dann zusammen um höchstens *WP-Strom × Tarifdifferenz* abweichen; der Daten-Checker nennt den Betrag für die letzten zwölf Monate. ⚠ **Paralleler Zähler** (Wärmepumpe oder Wallbox mit eigenem Zähler neben dem Hauszähler, nicht hinter der PV): dann ist der **Netzbezug der Anlage die Summe beider Zähler** — ordne unter *Datenquellen → Netzbezug* einen Sensor zu, der beide enthält (z. B. ein Template-Sensor). Sonst fehlt der Bezug des Geräts im Netzbezug; der Daten-Checker erkennt den Fall am selben Sensor in Gerätemenge und Feld. Herleitung: [Berechnungen, „Mit eigenem Wärmepumpen-Tarif"](BERECHNUNGEN.md#mit-eigenem-wärmepumpen-tarif--netzbezug-zum-wp-tarif-oder-grenze-n-767-n-770).
- **Monate vor deinem ersten Tarif:** Liegen erfasste Monate vor dem „Gültig ab" deines ältesten Tarifs, rechnet eedc sie mit der **Vorbelegung** — **30 ct/kWh** für den Netzbezug, **8,2 ct/kWh** für die Einspeisung — überall gleich: Cockpit (Übersicht, Monat, Jahr), Komponenten-Hubs, Aussichten, Jahresbericht und HA-Sensoren. In *Cockpit → Monat* steht dann unter dem Ø-Preis „Kein Strompreis-Tarif für diesen Zeitraum hinterlegt — gerechnet mit der Vorbelegung", und der Daten-Checker meldet die Monate als Fehler. Der Handgriff: beim ältesten Tarif das „Gültig ab" auf den Beginn deiner Daten setzen — alle Sichten rechnen sofort neu.
- **Zeitfenster (HT/NT):** Jeder Tarif kann Fenster mit abweichendem Arbeitspreis tragen (Uhrzeit, Wochentage, Preis) — siehe den Kasten unten.
- **Zählergebühr-Tarif:** Neben Grundgebühr lässt sich eine separate Zählergebühr erfassen; Grund- und Zählergebühren werden im Cockpit (Monat/Jahr) getrennt ausgewiesen.
- **Das Badge „Aktuell"** markiert den Tarif, mit dem eedc **heute** rechnet: gültig am heutigen Tag und — je Verwendung — der jüngste „Gültig ab". Standard- und Spezialtarif können damit gleichzeitig aktuell sein, zwei aufeinander folgende Standardtarife nicht. (Bis v4.0.5 trug es jeder Tarif ohne Enddatum, also auch abgelöste.)

> **Dynamischer Strompreis (Tibber/aWATTar/EPEX):** Den zugehörigen Sensor ordnest du nicht mehr hier, sondern unter **Einstellungen → Datenquellen** dem Feld „Strompreis" zu (siehe [§7](#7-datenquellen--feld-zentrische-zuordnung)). Ohne eigenen Sensor blendet eedc automatisch den EPEX-Börsenpreis (DE/AT via aWATTar) als Overlay im Live-Tagesverlauf ein.

> **Tarifwechsel mitten im Monat.** eedc rechnet einen Monat mit dem Tarif, der am **Monatsersten** gilt. Ein Tarif, der
> mitten im Monat beginnt, wirkt also ab dem Folgemonat; im Wechselmonat rechnen alle Tage mit dem alten Preis. Den genauen Preis des Wechselmonats trägst du beim Monatsabschluss im Feld **„Ø Strompreis"** ein — den
> Ø-Arbeitspreis aus deiner Abrechnung. Er gilt dann für den Monat und für seine Tage. Ist die Abrechnung noch nicht da,
> bietet eedc bei Festpreis-Tarifen einen nach Tagen gewichteten Vorschlag an (Netzbezug der Tage vor dem Wechsel zum alten,
> ab dem Wechsel zum neuen Preis), sofern für jeden Tag des Monats ein Netzbezug vorliegt. Hast du für Wärmepumpe oder
> Wallbox einen eigenen Tarif, macht eedc keinen Vorschlag; das Feld ist trotzdem da. Der Daten-Checker nennt den
> Wechselmonat, solange dort kein Preis steht.

> **Zeittarif (HT/NT) — ein anderer Preis zu bestimmten Uhrzeiten.** Zahlst du z. B. täglich von
> 19 bis 20 Uhr nur die Hälfte, trägst du das im Tarif unter **„Zeitfenster (HT/NT)"** ein: Von,
> Bis, der Preis in diesem Fenster und die Wochentage. Ein Fenster darf über Mitternacht laufen
> (Nachtstrom 22–6), und du kannst mehrere anlegen. Ohne Eintrag gilt der Arbeitspreis oben rund
> um die Uhr — an bestehenden Tarifen ändert sich nichts.
>
> **Wie eedc damit rechnet:** Der Monatspreis wird über deinen **gemessenen** Netzbezug
> gewichtet — jede Stunde bekommt den Preis, der zu ihr gehört, und daraus entsteht ein
> Durchschnitt für den Monat. Fielen 3 von 12 kWh ins Fenster, liegt er entsprechend näher am
> Niedertarif. In Cockpit → Monat steht dieser Wert als **„Ø-Preis HT/NT"**, damit er sich nicht
> mit dem Arbeitspreis aus deinen Stammdaten verwechseln lässt.
>
> ⚠ **Dafür braucht eedc Stundenwerte** — die entstehen, wenn der Netzbezug über einen
> zugeordneten Sensor läuft. Trägst du Monatswerte von Hand ein, gibt es die Stundenaufteilung
> nicht: dann rechnet eedc mit dem Arbeitspreis oben, also mit dem **Hochtarif**. Das ist zu
> hoch, aber nachvollziehbar — geschätzt wird nichts. Der Daten-Check sagt dir das. Der Weg daraus:
> den Netzbezug als Sensor zuordnen. Ohne Sensor trägst du den Durchschnittspreis aus deiner
> Abrechnung im Monatsabschluss im Feld **„Ø Strompreis"** ein — er gilt vor dem Tarif. Das Feld erscheint bei
> dynamischem Tarif, bei Zeitfenstern und in einem Monat mit Tarifwechsel.
>
> **Feiertage kennt eedc nicht.** Wochentage ja, Feiertage nein — ein Feiertagskalender gilt je
> Bundesland bzw. Kanton, und ein falscher würde still einen falschen Preis erzeugen. Behandelt
> dein Vertrag Feiertage wie Sonntage, ist der Ø-Preis im Monatsabschluss der genaue Weg.
>
> **Die Wochentage gelten für die Uhrzeit selbst.** „Mo–Fr, 22–6 Uhr" deckt Freitag 22 bis 24 Uhr,
> aber **nicht** Samstag 0 bis 6 Uhr. Willst du die Nacht von Freitag auf Samstag ganz drin haben,
> leg ein zweites Fenster an (Sa, 0–6).

> **Einspeisevergütung: eedc rechnet flat mit dem eingetragenen Satz.** Der Einspeise-Erlös ist schlicht *eingespeiste Menge × dein Satz* ([Berechnungsreferenz 3.2](BERECHNUNGEN.md#32-finanzen-cockpit)) — es wird nichts im Hintergrund umgerechnet und nichts aus der Anlagengröße abgeleitet.
>
> **Wechselt deine Vergütung monatlich** (z. B. der OeMAG-Marktpreis in Österreich), setze im
> Tarif das Häkchen **„Einspeisevergütung wechselt monatlich“**. Der Monatsabschluss bietet dann
> das Feld **„Einspeisevergütung (Monat)“** an: der dort gepflegte Satz gilt für genau diesen
> Monat und schlägt den Stammwert aus dem Tarif — auch eine **0** ist ein gültiger Wert, und er gilt in jeder Sicht,
> auch für Speicher, V2H-Rückspeisung und sonstige Erzeuger in den Komponenten-Hubs. Monate
> ohne Eintrag rechnen mit dem Stammwert; die Prognose nach vorn nimmt immer den Stammwert, denn
> künftige Monate haben noch keinen Satz. eedc holt die Monatswerte nicht automatisch ab — du
> trägst sie ein oder importierst sie per CSV (Spalte `Einspeiseverguetung_Cent`).
>
> Die EEG-Vergütung ist nach **installierter Leistung** gestaffelt (z. B. ein Satz bis 10 kWp, ein niedrigerer darüber) — nicht nach eingespeister Menge. Für die Gesamtanlage gilt deshalb der nach kWp **gewichtete Mischsatz**, und genau der gehört in dieses Feld. Rechenbeispiel mit **erfundenen** Sätzen — die für dich gültigen stehen in deinem Vergütungsbescheid: 12,5 kWp, davon 10,0 kWp zu 8,20 ct und 2,5 kWp zu 7,10 ct ⇒ (10,0 × 8,20 + 2,5 × 7,10) ÷ 12,5 = **7,98 ct/kWh**. Das ist keine Näherung, sondern exakt der Satz, den der Netzbetreiber im Mittel zahlt.
>
> eedc ermittelt diesen Satz **bewusst nicht selbst** — auch nicht als Vorschlag: Die EEG-Sätze ändern sich laufend, und welche Bedingungen für deine Anlage tatsächlich gelten (Inbetriebnahmedatum, Volleinspeisung, PPA, Direktvermarktung), weißt nur du. Ein neuer Tarif startet deshalb mit **0 ct/kWh**; mit 0 bleibt der Einspeise-Erlös des Zeitraums 0 €, und der **Daten-Checker** meldet das, sobald tatsächlich Einspeisung erfasst ist. Ist deine Einspeisung wirklich unvergütet, bleibt 0 richtig und der Hinweis aus.
>
> Wechselt dein Satz, trägst du einen **neuen Tarif mit eigenem „Gültig ab"** ein — die Historie bleibt dann mit ihrem alten Satz gerechnet.

### 2.3 Solarprognose

Diese Kachel kombiniert die PVGIS-Langfristprognose mit den Wetter-Provider-Einstellungen:

- **Systemverluste** (Standard 14 %, für DE typisch), **TMY-Referenz**, **optimale Ausrichtung** (berechnet Neigung/Azimut für deinen Standort).
- **Horizontprofil:** beschreibt, wie hoch der Horizont in jeder Himmelsrichtung ist. Ohne Profil rechnet PVGIS mit seinem eigenen Geländeprofil (Berge und Geländekanten aus einem Höhenmodell, rund 90 m Raster); **Gebäude und Bäume kennt PVGIS nicht**. Das Profil wirkt auf die PVGIS-Langfristprognose und steht in der Sonnenbahn (*Auswertungen → Prognose*). Zwei Wege:
  - **Geländeprofil von PVGIS abrufen** — holt dasselbe Geländeprofil, mit dem PVGIS ohnehin rechnet. Die Prognose ändert sich dadurch praktisch nicht; du siehst das Profil dann in der Sonnenbahn.
  - **Eigene Datei** — für Hindernisse, die im Geländemodell fehlen (Gebäude, Bäume, Dachkanten); sie ändert die Prognose. eedc liest drei Formen:
    - eine Zeile je Richtung mit **Azimut und Höhe** in Grad, **Azimut ab Nord (0°) im Uhrzeigersinn** — 90° Ost, 180° Süd, 270° West —, aufsteigend, mit Dezimalpunkt; Trenner Leerzeichen, Tabulator oder Komma (mit Semikolon als Trenner darf das Dezimalzeichen ein Komma sein); Zeilen mit `#` und Text vor oder nach den Zahlen zählen nicht; mindestens 4 Richtungen, Höhen 0–90°;
    - eine **Höhe je Zeile** in gleichmäßigen Schritten ab Nord — das Format, das PVGIS selbst zum Hochladen erwartet;
    - die **Horizont-Ausgabe von PVGIS** unverändert (Text, CSV oder JSON). PVGIS zählt dort **ab Süd** (0° Süd, −90° Ost, 90° West); eedc erkennt die Ausgabe und rechnet auf Nord um.

    Zwischen zwei Punkten rechnet PVGIS linear. eedc speichert die Datei so, dass PVGIS jede Höhe in der Richtung der Datei liest (im 7,5°-Raster von PVGIS oder in ganzen Grad). Was sich nicht eindeutig lesen lässt — Richtungen unter 0° ohne die Achse der PVGIS-Ausgabe, Richtungen, die nicht von Zeile zu Zeile ansteigen, eine Spalte mit Dezimalkomma, Dateien im Format `.hor` (PVsyst, Meteonorm; wo dort 0° liegt, ist nicht einheitlich) —, lehnt eedc mit einer Meldung ab, die das erwartete Format nennt.

  Ist ein Profil hinterlegt, zeigt die Karte die Zahl der Punkte und die kleinste und größte Höhe; **Löschen** kehrt zum Geländeprofil von PVGIS zurück. Ersetzt du ein Profil durch eine andere Datei, rufe die PVGIS-Prognose danach neu ab („Neue Prognose abrufen") — der nächtliche Neuabruf (Kasten unten) sieht nur, ob ein Profil hinzugekommen oder entfernt ist. Das Profil bildet **feste** Hindernisse ab — eine jahreszeitlich wechselnde Verschattung (Laubbäume) ändert sich damit nicht mit.

  > **Bis Version 4.3.x** las eedc eine hochgeladene Datei nur teilweise: Richtungen unter 0° fielen weg, die übrigen Höhen wurden gleichmäßig ab Nord verteilt — aus der Horizont-Ausgabe von PVGIS blieb so etwa die Hälfte, um bis zu 180° verdreht. Solche Profile meldet der Daten-Checker („Das hochgeladene Horizontprofil ist vielleicht in falschen Richtungen gespeichert"); lade die Datei neu hoch oder lösche das Profil und rufe danach die PVGIS-Prognose neu ab. Ein mit „Geländeprofil von PVGIS abrufen" geholtes Profil sendet eedc seit 4.4.0 ohne den doppelten Nordpunkt, in den richtigen Richtungen; vorher lag es um bis zu 7,3° verdreht. Die Wirkung auf die Prognose ist klein — wer sie mitnehmen will, ruft die Prognose einmal neu ab.
- **Wetter-Provider** (für Autofill/historische Werte): Auto (Bright Sky DE, sonst Open-Meteo), Bright Sky (DWD), Open-Meteo, Open-Meteo Solar (GTI-basiert für geneigte Module).
- **Prognose-Historie:** Jeder Abruf wird gespeichert und bleibt erhalten. **Genau einer ist „Aktiv"** und liefert die SOLL-Werte in *allen* Sichten und Berichten; über „Aktivieren" schaltest du bewusst auf einen anderen — auch auf einen **älteren**, etwa weil er mit einem genaueren Horizontprofil geholt wurde. Mehr dazu: [Prognosen §2.6](HANDBUCH_PROGNOSEN.md#26-die-aktive-pvgis-prognose--eine-und-du-bestimmst-welche).

> **Die Prognose zieht selbst nach, wenn sie nicht mehr zur Anlage passt.**
> Ändert sich die Nennleistung, die Ausrichtung, die Neigung oder der Standort,
> oder kommt ein Horizontprofil hinzu bzw. wird es gelöscht, holt eedc nachts eine
> neue Prognose — mit **deinen** eingestellten Systemverlusten, nicht mit dem
> Standardwert. Die bisherige Prognose bleibt in der Historie und ist jederzeit
> wieder aktivierbar. Ersetzt du ein Profil durch eine andere Datei, rufe die
> Prognose selbst neu ab.
>
> Das **Alter** einer Prognose ist dagegen kein Grund für einen Neuabruf, und
> die Kachel warnt auch nicht mehr davor: PVGIS rechnet mit einem
> Langzeit-Mittel über viele Jahre. Eine ein Jahr alte Prognose liefert für
> dieselbe Anlage dieselbe Zahl wie eine von heute — falsch wird sie erst durch
> eine Änderung. Statt „Letzter Abruf vor N Tagen" meldet die Kachel deshalb,
> **was** nicht mehr passt, zum Beispiel „Nennleistung 9,80 → 2,40 kWp".

### 2.4 Community-Share

Der Schalter zum Teilen deiner Anlagendaten (ohne Namen und Adresse) für den [Community-Vergleich](HANDBUCH_BEDIENUNG.md#5-community). Der „Teilen"-Umschalter sitzt im Block-Kopf, der Inhalt zeigt eine **Vorschau** der geteilten Daten (abgeblendet, wenn aus):

- **Ohne Namen und Adresse:** nur Bundesland, keine Adresse/PLZ.
- **Wann gesendet wird:** beim Einschalten einmal alle vorhandenen Monatswerte, danach automatisch mit jedem Monatsabschluss und einmal beim ersten Start nach jedem Update; nachts oder nach Zeitplan sendet eedc nicht. Ohne eingeschaltetes Teilen sendet eedc nichts von selbst. Hast du schon einmal geteilt, das automatische Teilen aber aus, steht nach einem Update der Hinweis „eedc wurde aktualisiert. Übertrage deine Daten einmal neu, damit die Community mit dem Stand dieser Version rechnet.“ mit dem Knopf **„Jetzt übertragen“**; nach dem Übertragen verschwindet er bis zum nächsten Update.
- **Öffentlich** (Text am Schalter seit 4.4.0): Die Auswertungen sind öffentlich: auf energy.raunet.eu und als offene Daten zum Herunterladen (Lizenz CC BY 4.0). Ist deine Anlage in einem Monat die einzige ihres Bundeslands oder ihrer Größenklasse, ist die dort gezeigte Zahl ihr Wert – ohne Namen, Adresse und Kennung. Löschst du deine Daten, verschwinden sie von der Seite und aus neuen Dateien; bereits heruntergeladene Dateien bleiben.
- **Jederzeit löschbar:** „Geteilte Daten löschen“ entfernt die Daten dieser Anlage vom Community-Server und schaltet das automatische Teilen aus; die Daten in eedc bleiben. Ein in eedc gelöschter Monat verschwindet beim nächsten Teilen auch auf dem Server.
- **Eine Anlage, ein Eintrag** (seit 4.3.5): eedc vergibt beim ersten Teilen eine zufällige Kennung und schickt sie bei jeder Übertragung mit; ändern sich Leistung, Region oder Installationsjahr, führt der Server denselben Eintrag weiter. Ohne Installationsdatum geht kein Installationsjahr mit. Die Vorschau nennt auch eedc-Version und Herkunft (Add-on oder Standalone). Die **Demo-Anlage** wird nie geteilt – der Block sagt es an Stelle des Übertragungsstatus.
- Der Teilen-Status ist zusätzlich in der Status-Fußzeile sichtbar.
- **Leistung für „Ertrag je kWp“:** Mit jedem Monat sendet eedc die Leistung, durch die *Cockpit → Monat* den Ertrag teilt — die Summe deiner PV-Module und Balkonkraftwerke am Monatsende (die eingetragene Anlagenleistung nur, wenn diese Summe 0 ist). Die Vorschau zeigt sie je Monat. Die Community teilt den Ertrag des Monats durch diese Leistung; deine Größenklasse bestimmt weiter die Anlagenleistung aus den Stammdaten. Bis 4.4.2 teilte die Community durch die Anlagenleistung — passte sie nicht zur Summe der Module oder fehlte das Balkonkraftwerk darin, stand dort ein anderer Ertrag je kWp als im Cockpit.
- **Ein unplausibler Monat sperrt nicht den ganzen Datensatz** (seit 4.0.48): hält der Community-Server einen Monat für unplausibel (Ertrag 0, Zukunftsmonat, über 180 kWh je kWp der gesendeten Leistung), überspringt er ihn und nimmt die übrigen an. Der Block zeigt den Hinweis nach „Jetzt übertragen", das Aktivitätsprotokoll führt ihn mit — prüfe dann den genannten Monat unter Einstellungen → Monatsdaten.

---

## 3. Komponenten

Unter **Einstellungen → Komponenten** legst du deine Geräte an und pflegst ihre Parameter. Anders als die übrigen Kategorien ist dies keine Kachel-Liste, sondern **ein Block je Investitionstyp** (in fester Reihenfolge) mit einem „+ Neu"-Knopf pro Typ. Aus jeder [Komponenten-Sicht](HANDBUCH_BEDIENUNG.md#3-komponenten--die-was-achse) (Was-Achse) führen Bearbeiten-Links direkt hierher.

> **Erfassen ≠ Auswerten:** Hier werden Geräte **angelegt und konfiguriert**. Ihre Kennzahlen und Verläufe siehst du in der Komponenten-Achse (Teil II).

> **Komponente löschen: die Nummer kommt nicht wieder.** Jede Komponente und jede Anlage bekommt eine Nummer, die eedc nur einmal vergibt — auch nach dem Löschen und nach dem Zurückspielen eines Vollbackups. Beim Löschen einer Komponente löscht eedc ihre Werte, Zuordnungen, MQTT-Zählerstände, die zwischengespeicherten Live-Werte und ihren Teil der PVGIS-Prognose mit und nimmt, wenn ein MQTT-Broker eingerichtet ist, ihre Sensoren in Home Assistant zurück (s. [§6.3](#63-mqtt-export)). Eine neu angelegte Komponente beginnt leer.
>
> ⚠ **Mit einer älteren Version** konnte eine neue Komponente die Nummer einer zuvor gelöschten bekommen und zeigte dann deren Tageswerte — etwa Kompressor-Starts, Betriebsstunden oder MQTT-Tageswerte aus der Zeit vor ihrer Anlage. Diese übernommenen Werte bleiben. Willst du sie loswerden: ein Vollbackup machen ([§8.3](#83-backup)), die Komponente löschen und neu anlegen — sie bekommt eine neue Nummer und übernimmt nichts. Ihre eigenen Werte und Sensor-Zuordnungen gehen dabei verloren; die Zuordnungen legst du neu an.

### 3.1 Parent-Child-Beziehungen

| Typ | Wechselrichter-Zuordnung | Pflicht? |
|-----|--------------------------|----------|
| PV-Module | ja | **Ja** — ohne sie fehlt der Bezug zwischen Modulfläche und Umrichter |
| Speicher | optional | **Nein** — ein Speicher **ohne** Zuordnung ist der Normalfall (AC-gekoppelt) |
| E-Auto · Wärmepumpe · Wallbox · Balkonkraftwerk · Sonstiges | – | – |

**Nur PV-Module ohne Wechselrichter tragen ein Warnsymbol.** Bis v4.0.0 wurde auch bei Speichern „Speicher ohne Wechselrichter-Zuordnung" gemeldet — und verleitete dazu, eine falsche Zuordnung anzulegen. Speicher ohne Zuordnung heißen jetzt neutral **„Eigenständige Speicher"**.

> **Die Zeile heißt „Zuordnung", nicht „Kopplung".** Die frühere Anzeige „DC-gekoppelt" leitete sich allein daraus ab, *ob* ein Wechselrichter zugeordnet ist — ein AC-Speicher am Hybrid-Wechselrichter war damit falsch beschriftet. Die Zeile nennt jetzt den Wechselrichter beim Namen und erklärt, was die Zuordnung bewirkt. Die Kopplung ist davon **unabhängig** und wird seit #351 als eigenes Feld gepflegt (s. [§3.4](#34-typ-spezifische-parameter)); sie ändert keine Zahl, sondern sagt, **wo** gemessen wird.

### 3.2 Anschaffungs- und Stilllegungsdatum

Jede Investition hat zwei Lebenszyklus-Daten, die für **alle** Auswertungen gelten:

> **Das Anschaffungsdatum ist Pflicht** (seit v4.0.1). Es ist die Grenze jeder Auswertung — ohne Datum zählt eine Komponente auch für Zeiträume vor der Anschaffung mit — und der Nullpunkt der Amortisationskurve. Neue Komponenten lassen sich nur noch mit Datum anlegen; für vorhandene meldet es der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#438-allgemein-alle-komponententypen) als **Fehler** und springt per Klick direkt in das Formular der betroffenen Komponente.

- **Anschaffungsdatum:** ab hier zählt die Investition. Aggregate (Arbeitszahl, Wärme, Strom, Ersparnis usw.) ignorieren Monatsdaten **vor** diesem Datum. Nützlich beim Wechsel der Erfassungsmethode (z. B. von WP-eigener Strommessung auf einen Shelly-Zähler): alte Werte bleiben historisch erhalten, verfälschen aber die aktuelle Arbeitszahl nicht.
- **Stilllegungsdatum:** Endmarker — ab hier zählt die Investition nicht mehr für aktuelle/künftige Auswertungen; historische Aggregate behalten sie.

> **Ein Gerät darf älter sein als die Anlage.** Das E-Auto von 2017 an einer PV-Anlage von 2022 ist der Regelfall, und das Anschaffungsdatum gehört dann auf 2017. Der Daten-Checker erwähnt das als **Hinweis** — nicht als Fehler: Für die Monate vor der Anlage gibt es keine Einspeisungs- und Netzbezugswerte und damit keine Bilanz, eedc kann dort also nicht sagen, ob der Strom gekauft oder selbst erzeugt war. **Datiere das Gerät deshalb nicht um.** Genau das ist einem Anwender passiert, der die Meldung loswerden wollte; die echte Anschaffungshistorie seines Fahrzeugs war danach verloren. Hast du Zählerwerte aus der Zeit davor, trag sie nach; stimmt umgekehrt das Inbetriebnahme-Datum der **Anlage** nicht, korrigiere dieses.

#### Eine Komponente erweitern oder ersetzen

Ein Speicher wird aufgestockt, ein Gerät gegen ein größeres getauscht — die Frage kommt regelmäßig. **Es gibt zwei Wege, und beide sind richtig; sie kosten nur Verschiedenes.** Eine Erweiterung ohne neue Sensoren lässt sich nicht so abbilden, dass jede Sicht rückwirkend stimmt — deshalb entscheidest du, welcher Preis dir lieber ist:

| | **A — ein Datensatz** | **B — zwei Datensätze** |
| --- | --- | --- |
| Was du tust | Kapazität der Komponente erhöhen, die Kosten der Erweiterung als **Ausgabe unter „Sonstige Positionen"** im Monat der Aufrüstung buchen | Altes Gerät stilllegen, neues mit der Gesamtkapazität anlegen (Schritte unten) |
| Was es kostet | Vollzyklen und Auslastung **der Vergangenheit** rechnen gegen die neue, größere Kapazität — die alten Monate sehen schlechter aus, als sie waren | Die Monatsdaten müssen umgehängt werden, und für das stillgelegte Gerät lässt sich **nichts mehr importieren** |
| Was unberührt bleibt | Sensoren, Import, Datenquellen — alles läuft weiter | Die Kennzahlen jedes Zeitraums stimmen gegen die Kapazität, die damals da war |
| Passt, wenn | dir die Wirtschaftlichkeit wichtiger ist als die Speicher-Historie | du die Speicher-Kennzahlen der Vergangenheit auswerten willst |

**Die Geldrechnung ist bei beiden Wegen gleich** — dein Kapitaleinsatz ist die Summe dessen, was du bezahlt hast, und die Amortisation rechnet damit. Weg A ist der bequemere; wenn du bereits so gepflegt hast, gibt es **keinen Grund umzubauen**.

**Weg B im Einzelnen** — an einem echten Bestand durchgespielt, nicht hergeleitet:

1. **Am alten Gerät das Stilllegungsdatum setzen** — und zwar den **Tag vor** dem Erweiterungstag. Anschaffungs- und Stilllegungsdatum sind beide **inklusiv**; trägst du denselben Tag ein, an dem das neue Gerät startet, zählt der Wechselmonat doppelt. **Niemals stattdessen den Haken „aktiv" entfernen** — das nimmt die Komponente auch aus der Historie.
2. **Neuen Datensatz ab dem Erweiterungstag anlegen**, mit der **Gesamtkapazität** (nicht mit der Differenz).
3. **Denselben Wechselrichter zuordnen** wie beim alten Gerät. Ohne ihn gilt der neue Speicher als eigenständig und bekommt eine eigene ROI-Zeile, während der alte Teil des PV-Systems bleibt — gleicher Gerätetyp, zwei Darstellungen.
4. **Monatsdaten ab dem Wechselmonat umhängen.** Sie bleiben sonst am alten Datensatz und fallen mit dessen Stilllegung aus der Anzeige.
5. **Kosten: jeder Datensatz trägt, was für ihn bezahlt wurde** — das alte Gerät behält seinen ursprünglichen Preis, der neue bekommt **die Kosten der Erweiterung** (nicht den Neuwert des Gesamtsystems). Damit steht in eedc genau die Summe, die du wirklich ausgegeben hast.

> **Und den Restwert des alten Geräts brauchst du nicht** — eedc stellt die Frage gar nicht. Gerechnet wird **eingesetztes Geld gegen Ersparnis**, und eingesetzt ist, was du bezahlt hast; eine Wertfortschreibung wie in einer Bilanz kommt darin nicht vor. Wir haben das durchgerechnet: Den Restwert als Ertrag zu buchen, ihn zwischen den Geräten umzubuchen oder ihn als Nullsumme zu führen — jede dieser Varianten macht eine andere Zahl falsch. Der einfachste Weg ist auch der richtige.

**Was dabei herauskommt:** Der Komponenten-Hub zeigt beide Geräte getrennt, jedes mit eigenem Zeitraum und eigener Kapazität, und jeder Abschnitt rechnet gegen **seine** Kapazität. Die Summe der Lade- und Entlademengen bleibt unverändert — es geht keine Energie verloren und keine wird doppelt gezählt.

> **Die Anlage zählt dabei nur ein Gerät.** Kapazitäts-Angaben — im Cockpit, im Jahresbericht und im Community-Vergleich — nennen den Speicher, den du **heute** hast, nicht die Summe deiner Gerätegeschichte.

> ⚠ **Eine Einschränkung, die dazugehört:** Für ein stillgelegtes Gerät lässt sich **nichts mehr importieren**. Der Weg gilt deshalb für Bestände, deren Monatswerte gepflegt oder wie in Schritt 4 umgehängt werden — nicht für den laufenden automatischen Sensor-Import über den Wechselmonat hinweg. Trag die Monatsdaten des alten Geräts also **vor** dem Stilllegen fertig ein.

> **Bei PV ist es einfacher:** Ein zusätzliches **Modulfeld mit eigenem Anschaffungsdatum** genügt — kein Stilllegen, kein neuer Datensatz für das Bestehende. Für Wärmepumpe, Wallbox und E-Auto ist dieser Weg **nicht** durchgemessen; dort gilt die Anleitung ausdrücklich nicht.

### 3.3 Geräte-Detaildaten in der Infothek

Hersteller/Modell/Seriennummer/Garantie, Ansprechpartner und Wartungsvertrag sind **nicht** Teil des Komponenten-Formulars, sondern werden über die [Infothek](HANDBUCH_INFOTHEK.md) gepflegt und N:M mit beliebig vielen Komponenten verknüpft. Beim Bearbeiten einer Komponente werden verknüpfte Infothek-Einträge als kompakte Liste mit Direktlink angezeigt.

### 3.4 Typ-spezifische Parameter

- **PV-Module:** Anzahl Module, Leistung pro Modul (Wp), Ausrichtung (Süd = 0°, Ost = −90°, West = +90°), Neigung (0° flach … 90° senkrecht). Anzahl und Wp sind optional; sind beide gepflegt, vergleicht eedc `Anzahl × Wp` mit der eingetragenen Leistung (kWp) und weist eine Abweichung direkt im Formular aus — der Daten-Checker nennt denselben String dann beim Namen, statt nur die Anlagensumme zu bemängeln.
- **Speicher:** Kapazität (kWh), **nutzbare Kapazität (kWh)**, max. Leistung (kW), **Kopplung**, arbitrage-fähig (Ja/Nein). Die nutzbare Kapazität ist die Reserve-bereinigte Größe (wer 10/90 fährt, trägt bei 10 kWh brutto 8 kWh ein); sie verfeinert den gemessenen Wirkungsgrad. Vollzyklen und die Wirtschaftlichkeits-Prognose rechnen weiterhin mit der Brutto-Kapazität ([Berechnungen §3.3](BERECHNUNGEN.md#33-speicher-einsparung)).
  > **Aus dieser Zahl folgt deine Entladegrenze.** eedc rechnet `1 − nutzbar ÷ brutto` und behandelt das Ergebnis als den Ladestand, ab dem dein Speicher nichts mehr abgibt — davon hängt unter *Wirtschaftlichkeit* die Antwort auf „hätte mehr Kapazität geholfen?" ab. Das Formular rechnet die Grenze deshalb beim Eintippen vor.
  > ⚠ **Die Annahme dahinter: die ganze Reserve liegt unten.** Wer 10/90 fährt, trägt die obere Grenze korrekt mit ein (bei 10 kWh brutto also 8 kWh) — die abgeleitete Untergrenze fällt dann aber zu hoch aus (20 % statt 10 %), und die Kapazitätsfrage wird zu positiv beantwortet. Ein zweites Feld „Entladegrenze %" gibt es dafür bewusst nicht; die Anzeige nennt stattdessen die Annahme, damit du die Abweichung siehst.
  > **Kopplung — AC oder DC?** Die Vorbelegung *Automatisch* leitet sie aus der Wechselrichter-Zuordnung ab (zugeordnet ⇒ DC, sonst AC) und schreibt im Formular dazu, was dabei herauskommt. Das trifft die meisten Anlagen, aber nicht alle: Ein **AC-Speicher an einem Hybrid-Wechselrichter** und ein **DC-Speicher ohne erfassten Wechselrichter** brauchen die ausdrückliche Angabe. Sie **ändert keine Zahl** — ob der Speicher als Teil des PV-Systems oder eigenständig gerechnet wird, entscheidet weiterhin allein die Zuordnung. Wozu sie dient: Sie legt fest, **wo** Ladung und Entladung gemessen werden — bei AC-Kopplung hausseitig hinter dem Batterie-Wechselrichter, bei DC-Kopplung am Batterie-Anschluss. **Beide Werte müssen von derselben Seite kommen**, sonst enthält der Wirkungsgrad die Wandlung nur in eine Richtung und beschreibt die Messstelle statt den Speicher.
- **E-Auto:** **Fahrzeugart**, Batteriekapazität (kWh), Verbrauch (kWh/100km), Jahresfahrleistung (km), PV-Ladeanteil (%),
  unter *V2H und Dienstwagen* „V2H-fähig (Vehicle-to-Home)“ und „Dienstwagen“.
  > **Fahrzeugart: Elektroauto, Plug-in-Hybrid oder Gastfahrzeug.** Vorgabe ist „Elektroauto“.
  >
  > Beim **Plug-in-Hybrid** schätzt eedc nichts: es zählen die **„Elektrisch gefahrene km“** — so heißt das Kilometer-Feld
  > beim Hybrid im Monatsabschluss, in den Monatsdaten, unter Datenquellen, in der CSV-Vorlage und im Custom-Import. Ein
  > zugeordneter Sensor darf nur die elektrisch gefahrenen Kilometer zählen, nicht den Kilometerstand des Fahrzeugs; den
  > „Tachostand“ bietet eedc beim Hybrid nicht an. Ein Monat ohne Kilometer-Wert zeigt keine Ersparnis gegen Benzin und keinen
  > Verbrauch je 100 km und zählt nicht in die CO₂-Bilanz der E-Mobilität; eine eingetragene 0 ist ein Wert.
  > **„Jahresfahrleistung (km)“** meint beim Hybrid die elektrisch gefahrenen Kilometer im Jahr; leer heißt keine Prognose.
  > Ein bestehender Hybrid behält seine bisher gepflegte Jahresfahrleistung: sie meinte die gesamte Fahrleistung und wird
  > jetzt als elektrische gerechnet — pass sie deshalb an, sonst ist die Prognose in *Auswertungen → ROI* zu hoch. Den
  > Vorschlag „Aus Jahresfahrleistung“ für die Monats-Kilometer gibt es beim Hybrid nicht.
  > Die früheren Felder „Eigener Verbrauch (L/100 km)“ und „Elektrischer Fahranteil (%)“ gibt es nicht mehr; ein E-Auto, an
  > dem „Eigener Verbrauch“ gepflegt war, ist seit dem Update ein Plug-in-Hybrid. Seine bisherigen Kilometer stammen vom
  > Gesamt-Kilometerstand und zählen erst, wenn du sie freigibst: das Formular zeigt dann „Kilometer zählen noch nicht“ mit
  > dem Knopf **„Kilometer bestätigen“** — prüfe vorher die Kilometer-Zuordnung und die Jahresfahrleistung; ab dem laufenden
  > Monat zählen die Kilometer. Ändern der Kilometer-Zuordnung unter *Datenquellen* gibt sie ebenso frei.
  >
  > Ein **Gastfahrzeug** ist ein fremdes Fahrzeug, das an deiner Wallbox lädt. Es zählt nur die Energie, die Wallbox oder
  > evcc ihm an „Heim: gesamt“ zuordnen — ohne Kilometer, Ersparnis, Kosten und Prognose. Das Formular zeigt beim
  > Gastfahrzeug deshalb weder Verbrauch, Jahresfahrleistung und PV-Ladeanteil noch *Vergleich & Betrieb (ROI)*, Kostenfelder
  > und „Dienstwagen“; eingetragene Kosten leert es beim Speichern. Ohne Zahl an „Heim: gesamt“ bewegt ein Gastfahrzeug nichts.
  > Details: [Berechnungen §3.4](BERECHNUNGEN.md#34-e-auto-einsparung).
  > Was eedc bei Gastfahrzeug, Plug-in-Hybrid und evcc nicht lösen kann, steht in
  > [Bedienung §3.6a Grenzen der E-Mobilität](HANDBUCH_BEDIENUNG.md#36a-grenzen-der-e-mobilität).
- **Wärmepumpe:** **JAZ** (Standardwert, falls kein Wärmemengenzähler), **Alternativkosten** (Gas/Öl als Mehrkosten-Basis), **jährliche Zusatzkosten der Vergleichsheizung** (Schornsteinfeger, Wartung, Gaszähler-Grundpreis), **Preis der Vergleichsheizung** (ct/kWh, Fallback wenn ein Monat keinen eigenen Gaspreis führt).
- **Wallbox:** max. Ladeleistung (kW), bidirektional.
- **Wechselrichter:** max. Leistung (kW), MaStR-ID.
- **Sonstiges:** Kategorie (**Automatisch** / Erzeuger / Verbraucher / **Abgabe an Dritte** / Speicher / **Verbrauchszähler**) + Beschreibung; die Monatsdaten-Felder passen sich der Kategorie an. Ohne Wahl steht das Feld auf **„Automatisch (nach den Monatswerten)“**: eedc ordnet das Gerät dann in den Monatsauswertungen nach seinen erfassten Werten als Erzeuger oder Verbraucher ein, in der Live- und Tagesansicht zählt es als Verbraucher. Verbrauchszähler, Abgabe an Dritte und Speicher musst du wählen — und wer ein Gerät auch im Tagesverlauf als Erzeuger sehen will, wählt *Erzeuger*. *Abgabe an Dritte* ist für Mieterstrom, Allgemeinstrom oder ein Nachbarhaus mit **Zähler an der Übergabestelle**: die Menge ist kein Eigenverbrauch und keine Netz-Einspeisung, eedc zieht sie vom Eigenverbrauch ab; der Erlös bleibt dein €-Feld (siehe [Bedienung → Abgabe an Dritte](HANDBUCH_BEDIENUNG.md)).

  > **Zweiter Erzeuger mit eigenem Einspeisetarif.** eedc kennt genau **einen** Einspeisesatz je Anlage — für einen Erzeuger, der anders vergütet wird (zweiter Wechselrichter, Erweiterung mit neuem EEG-Satz), gibt es bei Kategorie *Erzeuger* das Feld **„Einspeise-Erlös (€)"**. Trag den Betrag entweder im Monatsabschluss ein oder — besser — ordne ihm unter [Datenquellen](#7-datenquellen--feld-zentrische-zuordnung) einen Sensor zu: ein **Helfer in Home Assistant**, der den Erlös mit deinem Satz aufsummiert, am besten als Verbrauchszähler **ohne Zyklus** (nie zurücksetzen — eedc bildet die Monatswerte aus der Differenz). Rechnest du per Template, gib dem Sensor `state_class: total_increasing` und `device_class: monetary` mit, damit er in der Auswahl erscheint.
  >
  > ⚠ **Der Betrag kommt zusätzlich** und wird **nicht** gegen den Einspeise-Erlös der Anlage gerechnet: Zwei Vergütungssätze bedeuten zwei Messungen, in den Einspeisezähler der Anlage gehört also nur die Menge, die zum Anlagentarif abgerechnet wird. Wer den Erlös bisher monatlich als *sonstigen Ertrag* gebucht hat, lässt das ab dem Umstiegsmonat weg — sonst zählt derselbe Betrag zweimal.

### 3.4a Verbrauchszähler für Gas, Öl und Wasser (#377)

Unter *Sonstiges* gibt es die Kategorie **Verbrauchszähler**. Sie ist für die
Zähler gedacht, die neben dem Strom im Haus laufen: Gas, Heizöl, Flüssiggas,
Pellets, Wasser.

**Was eedc damit macht — und was ausdrücklich nicht.**

eedc führt den **Zählerstand** mit, also genau die Zahl, die auf dem Zähler
steht. Die einzige Rechnung darauf ist die Differenz zwischen Anfang und Ende
des Zeitraums, den du gerade ansiehst. Mehr passiert nicht:

| eedc zeigt | eedc rechnet **nicht** |
| --- | --- |
| Aktueller Stand (Live, *Auf einen Blick*) | Energiebilanz, Autarkie, Eigenverbrauchsquote |
| Stand am Anfang/Ende und die Differenz (Cockpit Tag/Monat/Jahr) | Wirtschaftlichkeit, Amortisation, Netto-Ertrag |
| Verlauf über den Gesamtzeitraum (Komponenten → Sonstiges) | CO₂-Bilanz |
| Eine Spalte je Zähler in den Tabellen (wählbar) | Gemeinschaftsdaten (dort ist alles Strom) |

**Warum so streng?** Gas- oder Wasserkosten sind Haushaltskosten. Sie in die
Rechnung der PV-Anlage zu ziehen, machte deren Zahlen unbrauchbar — und für
einen echten Effizienzvergleich (vor/nach einer Modernisierung) bräuchte eedc
die Heizung als eigene Komponente mit Wirkungsgrad und Wärmemenge. Sonst stünden
Kubikmeter gegen Kilowattstunden.

**Einheit.** Beim Anlegen wählst du, was gezählt wird (Gas, Wasser, Heizöl …)
und in welcher Einheit (m³, l, kg, t, kWh). Beides ist **reine Anzeige**: Die
Einheit steht neben der Zahl, und eedc rechnet nichts um. Wer seinen Gaszähler
in kWh abliest, trägt kWh ein — in die Strombilanz kommt der Wert trotzdem
nicht.

**Woher der Stand kommt.** Entweder aus einem Sensor (unter *Datenquellen*
zuordnen — dann schreibt eedc stündlich mit), oder du trägst ihn im
**Monatsabschluss** von Hand ein: das Feld heißt *Zählerstand*. Wo ein Sensor
läuft, wird der mitgeschriebene Stand als Vorschlag angeboten.

> ⚠ **Entweder Sensor oder Handeingabe — nicht gemischt.** Ein von Hand
> eingetragener Stand gilt für genau diesen einen Monat; der nächste kommt
> wieder vom Sensor. Weichen beide voneinander ab, entsteht dazwischen ein
> Sprung, der wie ein riesiger Verbrauch aussähe. eedc weist ihn deshalb nicht
> als Menge aus, sondern sagt „Der Stand ist gefallen — die Reihe hat einen
> Bruch".

> ⚠ **Weicht die Zahl auf deinem Zähler von der im Sensor ab, gehört die
> Korrektur an den Sensor** — in Home Assistant oder in der App, die die Werte
> per MQTT schickt. Dort stimmt sie danach überall, auch in deinen
> HA-Dashboards und Automationen. eedc bietet bewusst kein zweites Startwert-
> oder Offset-Feld an: Du hättest sonst zwei Zahlen für denselben Zähler. Auf
> deinen **Verbrauch** hat der Versatz ohnehin keine Wirkung — die einzige
> Rechnung ist Ende minus Anfang, und die Differenz bleibt dieselbe.

> ⚠ **Zählerwechsel: das alte Gerät stilllegen, ein neues anlegen.**
> Setz beim alten Zähler ein **Stilllegungsdatum** — und lass ihn dabei
> **aktiv**. Dann bleibt seine Ablesehistorie in allen Auswertungen erhalten, in
> deren Zeitraum er gemessen hat, und der Verbrauch über den Wechsel hinweg ist
> sauber die Summe beider Differenzen.
>
> ⛔ **Nicht** den Haken *aktiv* entfernen: Das bedeutet in eedc „wie gelöscht"
> und blendet das Gerät **auch rückwirkend** aus jeder Sicht aus. Die alten
> Ablesungen wären dann weg, obwohl sie gemessen wurden.

### 3.5 Balkonkraftwerk mit mehreren Ausrichtungen — und wann Wechselrichter + PV-Module?

Beide Wege bilden erzeugende Module ab, und die Frage kommt regelmäßig. Sie hängt an **einer**
Eigenschaft:

> **Ein Balkonkraftwerk trägt für sich genau *eine* Ausrichtung und *eine* Neigung.** Es ist als
> Kompaktgerät gedacht — Module, Mikro-Wechselrichter und (optional) Akku in einer Investition. Die
> Modulzahl steckt in *Leistung je Modul × Anzahl*; alle Module teilen sich dann dieselbe
> Ausrichtung. Die Option **„Ost-West (gemischt)"** rechnet einen festen **50/50**-Split — in der
> PVGIS-Prognose wie in der Wetterprognose (Live, 14 Tage, HA-Sensoren): zwei halbe Anlagen, eine
> nach Ost, eine nach West, mit derselben Neigung.

**Neu: du kannst dem Balkonkraftwerk PV-Module zuordnen.** Damit wird jede Ausrichtung einzeln
erfasst — ohne das Gerät als Wechselrichter umdeklarieren zu müssen. So geht es:

1. *Einstellungen → Investitionen → Hinzufügen*, Typ **PV-Module** (im Einrichtungsassistenten
   genauso).
2. Unter **Gehört zu** das **Balkonkraftwerk** wählen.
3. Je Modul(-gruppe) Leistung, Ausrichtung und Neigung eintragen — eine Investition je Richtung.

**Wann welcher Weg:**

| Deine Anlage | Erfassen als | Warum |
|---|---|---|
| Stecker-Solargerät, alle Module gleich ausgerichtet | **Balkonkraftwerk** allein | Ein Gerät, ein Datensatz. Der Mikro-Wechselrichter braucht keine eigene Investition. |
| Stecker-Solargerät, Module in verschiedenen Richtungen, der Wechselrichter liefert **nur einen Gesamtwert** | **Balkonkraftwerk** allein, Ausrichtung „Ost-West (gemischt)" | Aus einem Gesamtwert lässt sich nur der 50/50-Split machen. Getrennte Module brächten hier nur eine geschätzte Verteilung. |
| Stecker-Solargerät, der Wechselrichter liefert **die Strings getrennt** (je ein Sensor in Home Assistant, bei Standalone per MQTT) | **Balkonkraftwerk + zugeordnete PV-Module**, je String Ausrichtung und Neigung | Jeder String bekommt sein eigenes SOLL in PVGIS und Wetterprognose und seinen eigenen IST-Wert. Der Vergleich zeigt dann den schwachen String, nicht nur die Summe. **Sobald die Messung das hergibt, ist das der bessere Weg.** |
| Stecker-Solargerät, Module **ungleich** verteilt (Balkon + Terrasse) | **Balkonkraftwerk + zugeordnete PV-Module** | Jede Richtung bekommt ihre eigene Prognose, das Gerät bleibt in eedc ein Balkonkraftwerk. |
| Dachanlage, mehrere Strings | **Wechselrichter + PV-Module** | Der Regelfall. |

**Was das Balkonkraftwerk abgibt, sobald Module zugeordnet sind:** **Nennleistung, Ausrichtung und
Neigung** kommen dann von den Modulen — das Gerät zeigt als Leistung die Summe seiner Module, und
seine eigenen Felder beschreiben nur noch das Gerät. Das Formular sagt es an der Stelle.

> ⭐ **Und die Sensoren ziehen mit um.** Liefert dein Wechselrichter die Strings getrennt, ordnest du
> jedem Modul unter *Einstellungen → Datenquellen* seinen eigenen Sensor zu — **Erzeugung (kWh)** wie
> **Leistung (W)**. Das Balkonkraftwerk darf seine eigene Zuordnung dabei behalten: eedc zählt sie
> nicht ein zweites Mal, sondern lässt das Gerät **nur noch tragen, was seine Module nicht selbst
> messen**. Misst keines, bleibt es wie bisher die Quelle für alle; misst nur eines, trägt es die
> Differenz; messen alle, bleibt ihm nur der Teil, den sein eigener Zähler über die Module hinaus
> misst — je Stunde gerechnet und nie negativ, bei gut übereinstimmenden Zählern also nahe 0.
> **Am Tag** (*Cockpit → Tag*, Stundenwerte) steht dieser Rest beim Balkonkraftwerk selbst — haben
> die Module keine eigenen Sensoren, trägt das Gerät dort seinen ganzen Wert. **Im Monat** füllt
> derselbe Wert die Lücken der Module: nach Nennleistung verteilt und als „geschätzt (kWp-Anteil)"
> gekennzeichnet. Deshalb musst du nichts umstellen und nichts löschen, wenn du Module nachträglich
> zuordnest.
>
> ⚠ **Bereits gespeicherte Tage ändern sich dadurch nicht von allein.** Sie tragen die Zuordnung, mit
> der sie berechnet wurden. eedc weist nach einer Änderung darauf hin; über *Einstellungen →
> Datenverwaltung → Mehrere Tage neu aggregieren* holst du den Zeitraum zurück.

> ⚠ **Was es behält, und was du weiter pflegen musst: die *Wechselrichter-Leistung (W)*.** Sie
> gehört dem Gerät und begrenzt die **Summe** aller zugeordneten Module — sie ergibt sich gerade
> *nicht* aus ihnen. Bei einem Stecker-Gerät sind das 800 W (bzw. 600 W bei älteren). eedc kappt dein
> SOLL damit **stündlich** an dieser Grenze, gemeinsam über alle Module. Ohne den Eintrag
> prognostiziert PVGIS die volle Modulleistung, und dein SOLL wäre ein Ziel, das die Anlage
> konstruktionsbedingt nie erreicht. Das sind zwei **verschiedene** Grenzen — die AC-Grenze am
> Wechselrichter-Ausgang und die Modulleistung —, und nur die zweite wächst mit der Zuordnung.

**Beim Monatsabschluss ändert sich nichts, was du wissen musst:** Der Wert **Erzeugung** am
Balkonkraftwerk bleibt nutzbar und zuordenbar — bei einem Set ist der Wechselrichter meist der
einzige Zähler, den es gibt. Er gilt dann als **Gesamtsumme der Module**: Hat ein Modul einen eigenen
Messwert, gewinnt der; die übrigen bekommen den Rest nach Leistungsanteil. Doppelt gezählt wird
nichts.

**In der Wirtschaftlichkeit stehen sie als ein System.** Sobald etwas an deinem Balkonkraftwerk
hängt — Module oder ein Speicher —, zeigt *Auswertungen → ROI* dafür **eine** Zeile mit deinem
Gerätenamen; die Komponenten klappst du darunter auf. Das ist Absicht und dieselbe Darstellung wie
bei einem Wechselrichter mit seinen Strings: Die Ersparnisse der Ebenen lassen sich **nicht
addieren**, weil sie alle aus derselben Energie stammen. Bis v4.0.18 standen dort drei getrennte
Zeilen, deren Summe die Amortisation deutlich zu kurz erscheinen ließ.

**Wenn du auf Wechselrichter + PV-Module ausweichst** (Dachanlage oder gewachsene Anlage): Trage beim
Wechselrichter die **max. Leistung (kW)** ein — dieselbe Rolle wie oben, eine Ebene höher.

> **Achte auf die Nennleistung der Anlage.** Ein Balkonkraftwerk zählt in eedc **nicht** in die
> Anlagenleistung — es ist eine eigene Anlage mit eigener MaStR-Registrierung. Wechselrichter +
> PV-Module dagegen schon. Wer von einem Weg auf den anderen wechselt, prüft danach *Einstellungen →
> Anlage → Leistung (kWp)*.

**Was ein Balkonkraftwerk alles kann:** eigenes PVGIS-SOLL, eigene Zeile im String-Vergleich und in
der Mehrjahres-Performance, eigene Zeile im Jahresbericht, eigene Wirtschaftlichkeit, eigener Eintrag
in Energiebilanz und CO₂ — mehrere Ausrichtungen (s. o.) und einen **eigenen Akku** (s. unten). Der
Weg über den Wechselrichter ist damit kein Ausweichweg mehr, sondern nur noch der Fall Dachanlage.

**Der Akku am Balkonkraftwerk** (Anker Solarbank, Zendure u. ä.) wird als **eigene Speicher-Investition** angelegt, mit dem Balkonkraftwerk als übergeordneter Komponente. Nur so bekommt er Live-Leistung, Ladestand, einen Knoten im Energiefluss und einen eigenen Zählerpfad. Die Speicher-Felder im Monatsabschluss des Balkonkraftwerks selbst sind Altbestand aus der Zeit davor — sie lassen sich weiter pflegen, aber der Akku ist darüber keiner Auswertung zuzuordnen.

---

> **Ein Schlüsselsatz für alle Wege:** Setup-Wizard, Komponenten-Formular und das Backend halten dieselben Parameter-Schlüssel. Felder, die du im [Setup-Wizard](HANDBUCH_INSTALLATION.md) erfasst, landen direkt unter den hier dokumentierten Werten.

---

## 4. Infothek & Berichte

### 4.1 Infothek

Die Infothek ist deine anlagengebundene Wissensbasis (Verträge, Datenblätter, Notizen, Links, Vertragspartner). Sie läuft als vollständige Verwaltung **inline im Block** — der große Voll-Blick über die Vollbild-Ansicht (⤢). Details und Kategorien: **[Infothek-Handbuch](HANDBUCH_INFOTHEK.md)**.

### 4.2 Berichte & Dokumente

Die Kachel **Berichte & Dokumente** öffnet den Dokumente-Dialog der Anlage. Jede Karte lädt ihr PDF mit einem Klick; **die Einstellungen eines Dokuments stehen in seiner Karte** (Zeitraum beim Jahresbericht, Monat und Themen beim Monatsbericht). Für mehrere Berichte auf einmal gibt es oben rechts **„Mehrere als ZIP"** — dann wählen dieselben Karten aus, statt zu laden.

- **Jahresbericht** (alle KPIs: Energie, Autarkie, Finanzen, CO₂; Diagramme; Monatstabellen; PV-String SOLL/IST). Ein Monat
  ohne Wert steht in der Monatstabelle mit „–“ und hat im Autarkie-Diagramm keinen Punkt. Sind in einem Monat Einspeisung oder
  Netzbezug nicht erfasst, zählt er nur mit seiner PV-Erzeugung; die Kacheln Eigenverbrauch, Einspeisung, Netzbezug, Autarkie,
  Eigenverbrauchsquote und Netto-Ertrag tragen dann „unvollständig“. Hat der Berichtszeitraum keinen einzigen Monat mit
  PV-Erzeugung, Einspeisung und Netzbezug, zeigen Eigenverbrauch, Autarkie, Eigenverbrauchsquote, Einspeise-Erlös und
  Eigenverbrauchs-Ersparnis „–“ statt 0.
- **Anlagendokumentation** (Stammdaten, Versorger, Tarif, Komponenten mit Parametern + verknüpften Infothek-Einträgen).
- **Finanzbericht** und **Infothek-Dossier**.
- **Monatsbericht** — die Zahlen **eines** Monats im Stil der Cockpit-Monatsansicht, mit Kennzahl-Kacheln, Anteils-Leisten und Diagrammen.

> **HA-Companion:** PDF-, CSV- und Backup-Downloads laufen über `fetch + Blob` — damit funktionieren sie in der iOS-HA-Companion-App ohne 401-/Ingress-Probleme.

#### Der Monatsbericht

Er ist der einzige Bericht mit eigenen Einstellungen — sie stehen direkt unter den Karten:

| Einstellung | Was sie bewirkt |
| --- | --- |
| **Monat** | Genau ein Monat, voreingestellt der neueste erfasste. Eine Spanne über mehrere Monate ist der Jahresbericht darüber. |
| **Themen** (Energie · Komponenten · Finanzen · CO₂ · Community) | Bestimmen, *was für ein* Bericht entsteht. Voreingestellt sind alle an. |
| **Wie in meiner Monatsansicht** | Lässt die Anzeigen weg, die du unter *Cockpit → Monat* geparkt hast. Erscheint nur, wenn dort überhaupt etwas geparkt ist; voreingestellt an. |

Anlagenname und Standort stehen immer im Dokument, wie in jedem anderen Bericht dieser Anlage.

**Was der Bericht grafisch aufbereitet:**

- **Kennzahl-Kacheln** oben — PV-Erzeugung, Eigenverbrauch, Einspeisung, Netzbezug,
  Gesamtverbrauch, Autarkie und die Quoten, wie im Kopf der Monatsansicht.
- **Anteils-Leisten** für die PV-Verteilung und für Erzeugung bzw. Verbrauch nach Kategorie.
- **Verlauf** — ein Balken je Tag des Monats. ⚠ **Tage ohne gemessene Erzeugung bekommen keinen
  Balken**, auch keinen der Höhe null: Eine Null-Säule neben echten Werten würde behaupten, an
  diesem Tag sei nichts erzeugt worden. Wie viele Tage gemessen wurden, steht als Zeile darunter.
  Bester Tag, schwächster Tag und Ø je Tag zählen nur Tage, die der PV-Zähler ganz deckt: ein Tag mit
  Lücke am Rand (erster Ausfalltag, Tag der Rückkehr) behält seinen Balken, zählt dort aber nicht;
  dann nennt die Zeile „Tage ohne Lücke am Rand: N von M“, aus wie vielen Tagen die drei Aussagen
  stammen. Ein Tag mit gemessenen 0 kWh zählt.
- **Typisches Tagesprofil** — die Ø-Leistung je Stunde über den Monat, PV und Verbrauch.
- **Spitzenstunden** für Netzbezug und Einspeisung, je die fünf höchsten.

> **Jede Aussage steht auch als Zahl.** Was ein Diagramm zeigt — bester Tag, schwächster Tag,
> Durchschnitt —, steht als Zeile daneben; das Bild ist die Veranschaulichung, nicht die einzige
> Quelle.

#### Der Community-Vergleich im Bericht

Mit dem Thema **Community** stellt der Bericht deine Werte dem **Median** aller Anlagen
gegenüber, die ihre Zahlen für **denselben Monat** geteilt haben — spezifischer Ertrag,
Autarkie, Eigenverbrauchsquote, Einspeisung und Netzbezug. Dabei steht, gegen **wie viele
Anlagen** verglichen wurde: Ein Median aus drei Anlagen sagt etwas anderes als einer aus
dreihundert.

> **Ist der Community-Server gerade nicht erreichbar, entfällt allein dieser Abschnitt** —
> der übrige Bericht entsteht vollständig und unverändert. Es erscheinen dort keine
> Gedankenstriche und keine Fehlermeldung: Ein Vergleich, den es nicht gibt, wird nicht
> behauptet.

> **Der Vergleich ist an *diesen* Monat gebunden, nicht an den Tag der Erstellung.** Der Median
> kann sich später noch leicht verschieben, wenn weitere Anlagen ihre Werte für den Monat
> nachreichen — die verglichene Größe bleibt dieselbe.

> **Es gibt bewusst kein „anonymisiert".** Ein PV-Monatsbericht ist über Ertragsprofil,
> Standort und Tarif praktisch eindeutig; die Zusage wäre nicht zu halten. Über die
> Themenschalter entscheidest du, was drinsteht — und siehst das Ergebnis. Wer ohne Namen
> und Adresse vergleichen will, nutzt den **Community-Vergleich**: der arbeitet mit einer
> Kennung statt mit deinem Namen.

> **Der Park-Zustand gehört zu diesem Browser.** Wer am Tablet Anzeigen parkt und am PC den
> Bericht zieht, bekommt dort den vollständigen Bericht — die geparkte Auswahl liegt nicht
> in der Anlage, sondern im Browser, in dem du geparkt hast. Was der Bericht weggelassen
> hat, steht am Ende des Dokuments.

---

## 5. Daten

Die Kategorie **Daten** bündelt die laufende Datenpflege einer Anlage.

### 5.1 Monatsdaten & Monatsabschluss

Der Monatsabschluss ist **ein einziges Formular** — kein mehrstufiger Assistent mehr. Die frühere Wizard-Fläche ist stillgelegt; erfasst und abgeschlossen wird über `MonatsdatenForm`.

Der Block zeigt die Tabelle aller erfassten Monate inline (sortierbar, mit Spalten-Toggle nach Gruppen); der große Voll-Blick läuft über die Vollbild-Ansicht des Blocks.

> **„Nächster offener Monat" = der früheste fehlende (R20-2):** Der Block weist dich auf den **frühesten** noch nicht erfassten Monat hin — im Bereich vom Anschaffungs-Monat bis zum Vormonat, **inklusive Binnen-Lücken**. Fehlt z. B. mitten in der Historie ein Monat, springt der Hinweis genau dorthin, nicht auf „letzter Monat + 1". So schließt du Lücken der Reihe nach. *(Die Status-Fußzeile signalisiert lediglich, dass überhaupt ein Monatsabschluss offen ist; die genaue Lücken-Reihenfolge zeigt dieser Block.)*

**Ein Monat erfassen:**

- **„Monat einfügen"** öffnet das Formular. Es zeigt datengetrieben genau die Felder, die zu deinen Komponenten passen (neue Felder erscheinen automatisch, sobald sie zentral definiert sind).
- **Assistenz je Feld:** Statt den gemessenen Wert in den Feldtitel zu schreiben, führt eedc ihn in einer Assistenz-Zone: ein Badge „gemessen / geschätzt (Quelle)", im leeren Feld ein Platzhalter „Vorschlag: …" mit der Quelle in der Zeile darunter („Quelle: Vormonat"), „andere Quelle" mit allen Vorschlägen und, wo eine Datenquelle zugeordnet ist, „Sensor meldet X · gespeichert Y" mit einer Inline-Übernahme. Ein Kopf-Ampel und ein Abschluss-Review rahmen das Formular.
- **„Weicht ab" meldet sich nur bei echten Unterschieden.** Ob Sensorwert und gespeicherter Wert als gleich gelten, entscheidet die **Genauigkeit des Sensorwerts**: liefert er eine Nachkommastelle, wird auch nur auf diese Stelle verglichen (2,3 ↔ 2,33 = gleich), liefert er mehr, wird auf höchstens drei Stellen verglichen. Damit verschwinden die Rundungs-Meldungen, die sich nach jedem Speichern wieder zeigten. Eine **echte** Differenz — etwa 453,7 gegen 454,74 — bleibt markiert; das ist die Funktion und ein Hinweis darauf, dass Zähler und gespeicherter Wert wirklich auseinanderlaufen.
- **„Gespeicherten behalten" bleibt erhalten.** Entscheidest du dich bei einer echten Abweichung bewusst für deinen Wert, merkt sich eedc diese Entscheidung — der Monat kann damit „alles fertig" erreichen, statt dauerhaft auf „prüfen" zu stehen. Das Feld wird **nicht stumm**: das Etikett sagt weiter „geprüft (weicht vom Sensor ab)", und die Zeile „Sensor meldet X · gespeichert Y · von dir behalten" bleibt lesbar, samt „Sensorwert übernehmen" als Rückweg. Gemerkt wird dabei nicht nur „bestätigt", sondern **wogegen**: meldet der Zähler später einen anderen Wert oder änderst du den gespeicherten Wert, ist die Entscheidung hinfällig und das Feld meldet sich wieder. So kann eine alte Bestätigung keine neue Abweichung verdecken.
- **Ins leere Feld kommt nur, was gemessen ist** (seit 4.3.7). eedc trägt in ein leeres Feld nur einen gemessenen Wert ein — aus Home Assistant, MQTT oder dem Connector, die gespeicherten Werte des Monats, den Zählerstand — oder einen Wert, der sich allein aus Messungen dieses Monats ergibt: die Kilometer aus dem Tachostand, den Gesamtstrom der Wärmepumpe als Summe, den Ø-Strompreis aus den Stundenpreisen, den Benzinpreis aus der Monatsreihe, den Ladepreis des Speichers aus Netzladung und Strompreis-Mitschrift. **Vormonat, Vorjahr, Durchschnitt, Jahresfahrleistung ÷ 12, die Wärme als *Strom × JAZ*, ein Ladepreis auf dünner Basis, der Momentanpreis eines Sensors und gespeicherte Werte, die erst im Monat beginnen,** stehen nur als Platzhalter im leeren Feld, etwa „Vorschlag: 180,7“, darunter „Quelle: Vormonat“. Willst du einen davon übernehmen, klappe unter dem Feld **„andere Quelle“** auf und wähle ihn aus; das Feld trägt dann das Etikett seiner Quelle („geschätzt (Vormonat)“), „✓ passt“ bestätigt ihn. Das gilt für alle Felder, auch für Preise, in „Monat einfügen“, „Erfassen“ und „Bearbeiten“. Ein vorbelegter gerechneter Wert trägt das grüne Etikett **„berechnet“** (zählt wie „gemessen“ als fertig); fährst du mit der Maus darüber, steht dort, woraus eedc ihn gerechnet hat, etwa „Monatsdurchschnitt aus EU Weekly Oil Bulletin“. **Einspeisung und Netzbezug** sind Pflichtfelder: ohne Messung trägst du dort einen Wert ein oder wählst einen Vorschlag aus, sonst speichert das Formular nicht. Die Kopf-Ampel zählt ein leeres Feld mit Zähler oder zugeordnetem Sensor als „offen“; ein leeres Feld ohne beides zählt nicht. *(Bis 4.3.6 stand der Vorschlag mit dem höchsten Rang im Feld — fehlte eine Messung, auch der Vormonat — und wurde ohne Eingriff mitgespeichert.)*
- **Vorschlag „gespeichert“** (seit 4.3.3). Hat ein Feld keinen Vorschlag aus einem Sensor — etwa nach einem Wechsel auf „Keine“ —, schlägt eedc „Summe der von eedc gespeicherten Werte dieses Monats“ vor, dieselbe Zahl wie die Monatsansicht. Beginnen die gespeicherten Werte erst im Monat, nennt der Vorschlag den ersten Tag („…, ab TT.MM.“) und steht hinter Vormonat, Vorjahr und Durchschnitt. Springt der Zähler im Monat zurück, schlägt eedc trotzdem den Wert vor, den die Monatsansicht zeigt (seit 4.3.7; bis 4.3.6 gab es dann keinen Vorschlag) — einen Rücksprung nennt der Daten-Checker. Nur ein negatives Ergebnis ergibt keinen Vorschlag; 0 ist ein gültiger Wert.
- **Hinweis auf Fehler im Daten-Checker** (seit 4.3.7). Meldet der Daten-Checker für die Anlage Befunde der Schwere „Fehler“ außerhalb des Monats, den du gerade abschließt, steht oben im Formular: „Der Daten-Checker meldet außerhalb dieses Monats n Fehler. Sie können die Werte betreffen, die eedc hier vorschlägt – kläre sie am besten zuerst im Daten-Checker. Du kannst den Monat trotzdem abschließen: Was du hier einträgst und speicherst, gilt.“ mit dem Link „Daten-Checker öffnen“. Fehler, die genau diesen Monat betreffen (etwa „11/2026 fehlt“, wenn du den November abschließt), zählen nicht mit; Warnungen und Hinweise lösen ihn nicht aus. Die Zahl kann deshalb kleiner sein als die in der Status-Leiste unten (solange der Daten-Checker noch prüft, steht kein Hinweis). Speichern bleibt immer möglich, eedc fragt nicht nach.
- **Vorschläge sind nach Herkunft gewichtet — und die Zuordnung schlägt die Verteilung.** Ein Wechselrichter-Connector liefert genau **einen** Zählerstand. Hast du dieses Feld einer bestimmten Komponente zugeordnet (Einstellungen → Connector), geht der volle Wert dorthin und heißt „Vom Wechselrichter (Zählerstand-Differenz)" — die anderen Module bekommen aus dieser Quelle keinen Vorschlag mehr, denn der Zähler ist bereits vollständig zugeordnet. **Ohne** Zuordnung wird nach Nennleistung verteilt; der Vorschlag heißt dann ehrlich „Gesamtwert, anteilig nach kWp auf die Strings verteilt" und wird **niedriger gewichtet als jede gemessene Quelle**. Für Speicher gilt dasselbe mit der Kapazität. Bei nur einer Komponente ändert sich nichts. Der zerlegte Gesamtwert gilt als Messung des Monats und steht im leeren Feld; beim Speichern merkt sich eedc, dass er verteilt ist.
- **Eine gemessene 0 ist ein Vorschlag — an jedem Zähler.** Liefert Home Assistant, deine MQTT-Zählerreihe oder der Wechselrichter-Connector für einen Monat eine 0 — der Zähler lief, hat aber nichts gezählt (Speicher aus, keine Einspeisung, Wallbox ohne Ladung, Wärmepumpe ohne Warmwasser, ein String unter Schnee) —, schlägt eedc die 0 vor („0 — kein Zuwachs") statt des Vormonatswerts. Das gilt auch für „Ladung PV“ der Wallbox (ein stehender PV-Zähler ergibt damit 0 %; hat die Wallbox doch mit Sonnenstrom geladen, ist das ein Fehler an der Quelle — Sensor in Home Assistant prüfen und den richtigen Wert eintragen) und, seit dieser Version, für die **PV-Erzeugung** eines Strings, Wechselrichters oder Balkonkraftwerks: eedc zeigt, was Home Assistant führt. Steht der Zähler eines Strings, während dein PV-Gesamtzähler läuft, und übernimmst du die 0, ist die PV-Erzeugung des Monats die Summe der Strings — der Gesamtzähler verteilt nur noch auf Quellen ohne eigenen Wert. Hat der Zähler wirklich nicht gezählt, obwohl die Sonne schien (Integration hängt, Sensor eingefroren), ist das ein Fehler an der Quelle: prüfe den Sensor in Home Assistant und trage den richtigen Wert ein. Liegt dein «PV-Gesamtwert der Anlage» im gespeicherten Monat über der Summe deiner PV-Quellen, nennt der Daten-Checker den Monat ([Anlagenwert über der Summe der Geräte](HANDBUCH_DATEN_CHECKER.md#md_anlagenwert_ueber_geraeten)). Ohne Daten im Monat — der Sensor hat keine Statistik-Zeile, die MQTT-Reihe keinen Stand am Monatsanfang, der Connector nur einen Abruf — gibt es keinen Vorschlag aus dieser Quelle. *(Bis v4.1.6 schlug eedc eine gemessene 0 nur bei der Heimladung vor; bis 4.4.2 blieb eine 0 an der PV-Erzeugung ohne Vorschlag — das Feld blieb leer, und der Gesamtzähler gab dem stehenden String einen Anteil, den Home Assistant dort nicht führt —, und der Connector schlug keine 0 vor.)*
- **Verschachtelte Sektionen:** Die Felder sind in einklappbare Abschnitte je Komponententyp/Gerät gegliedert, jeweils mit einem Rollup-Badge.

**Felder (Auswahl):**

- **Basis (immer):** Jahr, Monat, Einspeisung (kWh), Netzbezug (kWh).
- **Je Komponente (Energie-Daten in kWh):** PV-Erzeugung pro String; Speicher-Ladung/-Entladung/-Netzladung; WP Strom sowie WP Wärme Heizen/WW (die beiden Wärme-Spalten sind **thermisch**, nicht der Strom); E-Auto km/Verbrauch/externe Ladung; Wallbox-Ladung; BKW Erzeugung/Eigenverbrauch (Einspeisung wird berechnet). **Den BKW-Eigenverbrauch lässt du leer:** eedc leitet ihn aus der Bilanz am Hauszähler ab; eingetragen wirkt er nur in einem Monat ohne Erzeugung. Dieselbe Entity auf Erzeugung und Eigenverbrauch ist deshalb nicht nötig; ohne Quelle („Keine") steht die Zeile in den Datenquellen auf „optional".
- **Wärmepumpe: der Wärme-Vorschlag ist eine Schätzung — und er rechnet nur mit dem Strom derselben Funktion.** Ohne Wärmemengenzähler schlägt eedc die Heizwärme als *Strom × JAZ* vor (das Feld sagt „geschätzt"). Basis ist der gemessene **Heizstrom**: der Betriebsart-Zähler „Strom Heizbetrieb", sonst „Strom Heizen" der getrennten Messung, sonst der Gesamtstrom — der aber nur, wenn im Monat kein Kühl-, Lüft- oder Warmwasser-Strom daneben steht (sonst wäre er nicht der Heizstrom, und es gibt keinen Vorschlag). Einen **Warmwasser**-Vorschlag gibt es nur mit getrennter Strommessung; ohne sie steckt die Gesamtwärme im Heizwärme-Vorschlag. Übernimmst du den Vorschlag, merkt sich eedc, dass der Wert geschätzt ist: Ersparnis und CO₂ rechnen damit weiter, eine **Arbeitszahl** entsteht daraus nicht — sie gäbe nur deine eingetragene JAZ zurück.
- **E-Auto: Tachostand statt gefahrene Kilometer.** Wer die Monatskilometer nicht kennt, trägt beim E-Auto den **Tachostand** am Monatsende ein — so, wie er im Auto steht. eedc rechnet daraus die gefahrenen Kilometer (Stand dieses Monats minus Stand des Vormonats), zeigt die Rechnung direkt unter dem Feld und trägt sie auf Wunsch in „Gefahrene km" ein. Der erste Monat hat noch keinen Anfang: dort trägst du die Kilometer einmal selbst ein, ab dem zweiten rechnet eedc. Läuft der Stand einmal rückwärts (Auto gewechselt), sagt eedc das und schlägt nichts vor. ⚠ Der Tachostand ist nur für die **Handeingabe** gedacht — ein Kilometerstand-Sensor (Auto-Integration, OBD, MQTT) gehört weiterhin auf „Gefahrene km", dort bildet eedc die Differenz selbst.
- **Ø Strompreis (ct/kWh):** der Ø-Arbeitspreis aus deiner Abrechnung. Das Feld erscheint bei dynamischem Tarif, bei Zeitfenstern (HT/NT) und in einem Monat, in dem der Tarif gewechselt hat (siehe [Strompreise](#22-strompreise)). Ein eingetragener Wert gilt vor dem Tarif; leerst du das Feld und speicherst, rechnet eedc den Monat wieder mit dem Tarif.
- **Vergleichspreise (optional):** eine eigene Untergruppe — **Ø Benzinpreis (€/L)** und **Ø Gas-/Ölpreis (ct/kWh)** als Monatsdurchschnitte für die Alternativ-Vergleiche (E-Auto / Wärmepumpe). Sie sind **nicht Teil der kWh-Bilanz** und erscheinen nur, wenn eine E-Auto- oder Wärmepumpe-Komponente vorhanden ist. (Bewusst aus den kWh-Feldern herausgezogen, damit Energie-Werte und Preis-Annahmen nicht vermischt werden.)
- **Sonstige Positionen (G19-1):** frei erfassbare Kosten und Erlöse je Monat (Reparaturen, Wartung, THG-Quote, sonstige Erträge). Sie fließen als eigene Zeilen in die Finanz-Summen ein — siehe [Auswertungen → Finanzen](HANDBUCH_BEDIENUNG.md#41-finanzen). In der **Wirtschaftlichkeit** wirken sie genau einmal: eine Ausgabe erhöht deinen Kapitaleinsatz, ein Ertrag mindert ihn. **Wiederkehrende** Beträge gehören stattdessen an die Komponente (*Kosten/Jahr* bzw. *Ertrag/Jahr*, beim zweiten Erzeuger *Einspeise-Erlös*) — nur dort wirken sie auch in der Prognose.

> **Heimladung: die Wallbox ist die Summe, ein Auto mit eigenem Wert trägt seinen.** Das E-Auto-Formular bietet „Heim: gesamt“ auch neben einer Wallbox an (nur am Dienstwagen neben einer dienstlichen Wallbox nicht — dort ist die dienstliche Wallbox seine Ladung). Trägst du am Auto einen Wert ein (auch 0), zählt er für dieses Auto; die Wallbox trägt den Rest, der nach Kilometern an die privaten Autos ohne eigenen Wert geht. Doppelt gezählt wird nichts. „Heim: gesamt“ ist die Zahl, die Wallbox oder evcc diesem Auto zuordnen (Zähler je Ladekarte, Fahrzeug-Zähler); eedc teilt sie mit dem PV-Anteil der Wallbox, ohne Wallbox (Schuko/Steckerlader) mit dem PV-Anteil des Tages. **„Heim: PV“ und „Heim: Netz“ sind am privaten E-Auto keine Eingabefelder:** woher der Strom kam, weiß nur die Ladeseite – den PV-Teil trägst du an der Wallbox ein („Ladung PV“). Der Monatsabschluss zeigt die beiden Felder nur noch in einem Monat, der dort einen gespeicherten Wert trägt (zum Berichtigen oder Leeren), oder solange ihnen noch eine Zuordnung anhängt; die CSV-Vorlage bietet sie nicht mehr an, eine ältere CSV-Datei mit diesen Spalten wird weiter übernommen. Am Dienstwagen bleiben beide Felder. Haben die Autos zusammen mehr geladen als die Wallbox gemessen hat, meldet es der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#439-heimladung-je-auto). **Nicht an jedem E-Auto:** Ein privates E-Auto, an dem in keinem Monat ein Heim-Wert steht und dem kein Zähler für diese Felder zugeordnet ist, bekommt auch „Heim: gesamt“ im Monatsabschluss und im CSV-Template („Template herunterladen“) nicht mehr angeboten, sobald eine private Wallbox, die in Betrieb ist, Lade-Daten trägt oder einen zugeordneten Zähler hat – seine Heimladung kommt dann von der Wallbox. Ein Dienstwagen, ein Auto neben nur einer dienstlichen Wallbox und ein Auto ohne Wallbox behalten das Feld. Eine CSV-Datei, die die Spalten trotzdem trägt, wird weiter übernommen; mit dem ersten Wert oder einem zugeordneten Zähler steht das Feld wieder da. Hintergrund: [Berechnungen §3.4](BERECHNUNGEN.md#34-e-auto-einsparung).
>
> **Die Netz-Ladung der Wallbox ist der Rest.** Das Formular der Wallbox hat „Ladung gesamt“ und „Ladung PV“, aber kein Feld für die Netz-Ladung. Ist für den Monat eine Netz-Ladung gespeichert (etwa aus einem Import), setzt eedc sie beim Speichern auf Ladung minus PV: Ladung 164,9 kWh und PV 40 kWh ergeben Netz 124,9 kWh, und *Cockpit → Monat* zeigt 40 + 124,9 = 164,9 kWh wie die Wallbox. Ist „Ladung PV“ leer, löscht eedc die gespeicherte Netz-Ladung; liegt die PV über der Ladung, ist die Netz-Ladung 0.

**Werte aus Home Assistant holen:** Neben „Monat einfügen" gibt es „Aus HA laden". Bei einem **neuen** Monat werden die Werte direkt ins Formular übernommen; bei einem **existierenden** Monat zeigt ein Vergleichs-Modal die Unterschiede (Vorhanden / HA-Statistik / Diff, farbig hervorgehoben ab 0,1 kWh Unterschied) für jedes zugeordnete Zählerfeld, auch den PV-Gesamtzähler der Anlage, mit „Mit HA-Werten fortfahren" oder „Abbrechen". Bei E-Auto- bzw. WP-Komponenten schlägt eedc den Ø Benzin- bzw. Gaspreis vor.

**„Aus HA laden" nimmt die Zählerstände wie das Energie-Dashboard.** Deckt die Langzeitstatistik den Kalendermonat für
alle Zähler einer Gruppe ab, kommen die Werte als Differenz der Stände — für Einspeisung, Netzbezug, PV und Balkonkraftwerk,
Speicher, Erzeuger hinter dem Zähler, Wallbox, E-Auto und sonstige Geräte (Wärmepumpe und Preis noch nicht); ein Zählersprung, den Home Assistant gebucht hat, steht dann auch im
Vorschlag (der Daten-Checker nennt ihn). Fehlt einem Zähler der Gruppe ein Teil des Monats, holt eedc die Werte wie
bisher aus der Statistik. Dasselbe gilt für die Import-Vorschau, den Statistik-Import und die Vorschläge im
Monatsabschluss. Einen schon gespeicherten Wert ersetzt der Import nur mit „Vorhandene überschreiben".

**Was nach dem Speichern eines Monats im Hintergrund passiert.** eedc
* rechnet **Tage nach, die fehlen** — aber nur, solange Home Assistant sie noch im Verlauf hat (die Aufbewahrung
  deines Recorders, Standard 10 Tage). Ein Tag, den eedc schon hat, wird nicht neu gerechnet, und ein fehlender Tag
  außerhalb der Aufbewahrung wird nicht angelegt. Bis 4.1.2 schrieb das Speichern jeden Tag des Monats neu (bis 4.1.0
  verloren Tage, die Home Assistant nicht mehr kannte, dabei ihre Gerätewerte je Stunde und die Betriebsart, #422).
* verdichtet die Tageswerte in Kennzahlen des Monats (Überschuss, Defizit, Vollzyklen, Spitzen, Performance Ratio),
* speichert die Aufteilung der Wärmepumpe nach Betriebsart,
* veröffentlicht den Monat per MQTT, teilt ihn mit der Community (wenn eingeschaltet) und schreibt einen Eintrag ins
  Aktivitätsprotokoll.

Den früheren einmaligen „Auto-Vollbackfill" beim ersten Abschluss nach einem Update gibt es nicht mehr. Lücken der
Tageswerte füllst du bei Bedarf unter [Energieprofil-Pflege](#52-energieprofil-pflege) mit „Lücken aus HA-LTS nachfüllen".

**Der PV-Gesamtzähler aus Home Assistant hat im Formular eine eigene Zeile.** Ist deiner Anlage ein PV-Gesamtzähler zugeordnet, steht er nach „Aus HA laden" als **„PV-Gesamtzähler aus Home Assistant"** im Formular — auch dann, wenn deine PV-Module eigene Werte haben und das Formular daneben „PV-Erzeugung (berechnet)" zeigt. Gespeichert wird, was in dieser Zeile steht: Du kannst den Wert ändern oder die Zeile leeren. Ist die Zeile beim Speichern leer, hat der Monat keinen Gesamtwert — auch ein vorher gespeicherter ist dann entfernt (die Zeile nennt ihn als „Bisher gespeichert"). Der Wert steht für die **ganze Anlage**: Quellen mit eigenem Wert gewinnen, der Gesamtwert füllt nur, was sie nicht erklären ([§7.6](#76-validierung--probleme-je-feld)). Weicht er von „PV-Erzeugung (berechnet)" ab, nennt die Anzeige ihn darunter („Gesamtzähler der Anlage", wenn er aus Home Assistant kommt, sonst „Gesamtwert der Anlage"). **Hat ein Monat schon einen gespeicherten Gesamtwert** (von Hand, per Import oder über „Aus HA laden"), steht er beim Bearbeiten auch ohne „Aus HA laden" in einer Zeile **„PV-Gesamtwert der Anlage"** — ändern und entfernen wie eben beschrieben. Bis 4.1.1 ging ein solcher Wert unsichtbar mit, sobald die Module Werte hatten. Einen schon abgeschlossenen Monat ergänzt du auf demselben Weg: „Aus HA laden" → „Mit HA-Werten fortfahren" → Speichern. Bis 4.1.1 kam der Gesamtzähler im Formular nie an (im Vergleich stand sein gespeicherter Wert als „–"); bis 4.0.47 galt das auch für Einspeisung und Netzbezug. **„Monat einfügen", das Erfassen-Symbol einer Lücke und das Bearbeiten ohne „Aus HA laden" schlagen den Gesamtzähler nicht vor** — dort gibt es das PV-Feld nur, solange die Module keine Werte haben oder der Monat schon einen Gesamtwert hat.

**Wetter-Autofill:** Der Knopf **„Auto-Fill"** im Abschnitt *Wetterdaten* füllt **Globalstrahlung**, **Sonnenstunden** und **Ø Temperatur**. Strahlung und Sonnenstunden kommen aus dem Archiv (Open-Meteo historisch bzw. Bright Sky, sonst PVGIS TMY). Die **Ø Temperatur** nimmt eedc **zuerst aus deinen eigenen gemessenen Außentemperaturen** des Monats (stündliche Werte, ersatzweise Tages-Min/Max) — sie wurden an deinem Standort gemessen und sind für den laufenden Monat die einzige Quelle; erst ohne sie kommt der Archivwert. Unter dem Knopf steht, welche der beiden es war. ⛔ **Der Auto-Fill füllt nur leere Felder — in allen drei.** Ein selbst eingetragener Wert bleibt stehen, egal um welches der drei es geht; unter dem Knopf steht dann in einem Satz, was übernommen wurde und was unverändert blieb (*„Globalstrahlung und Sonnenstunden übernommen, Ø Temperatur unverändert — der eingetragene Wert bleibt stehen."*). Wer einen Wert doch ersetzen will, **leert das Feld und klickt erneut**. Von Hand änderbar bleiben alle drei immer.

**Ø Temperatur kommt von selbst — und die Historie holt ein Knopf nach.** Beim Abschließen füllt eedc das Wetter-Feld *„Ø Temperatur"* automatisch: zuerst aus **deiner eigenen Messreihe** (Stundenwerte, ersatzweise Tages-Min/Max), sonst aus dem Wetter-Archiv. Ein von Hand gesetzter Wert bleibt dabei immer stehen. Bis 4.1.7 ging eine im **Monatsformular** (*Monatsdaten bearbeiten*) eingetragene oder per Auto-Fill geholte Ø Temperatur beim Speichern still verloren — jetzt wird sie gespeichert; ein leer gelassenes Wetterfeld bleibt dabei eine Lücke, die der tägliche Lückenschluss füllen darf. **Monate, die zwischen Juli und September 2026 abgeschlossen wurden, sind ohne diesen Wert entstanden** — damals fehlte das Auto-Fill. Der **Daten-Checker** meldet sie unter *Wetterwerte – fehlende Monatswerte* und stellt *„Temperatur aus Messung übernehmen"* daneben, wo deine eigenen Messwerte weit genug zurückreichen; für die übrigen Monate öffnest du den Monat und drückst *„Wetterdaten holen"*.

**Ø Benzinpreis kommt von selbst.** eedc holt den Monatsdurchschnitt täglich aus dem EU Weekly Oil Bulletin und trägt ihn in jeden Monat ohne Preis nach — auch rückwirkend, auch für importierte Monate; du musst dafür nichts tun. Bleibt doch einmal ein Monat offen, meldet es der **Daten-Checker** unter *Vergleichspreise – Ø Benzinpreis* und stellt „Vergleichspreise nachpflegen" daneben. *(Bis v4.0.15 stand hier ein eigener Knopf unter dem Monatsdaten-Block; er ist mit der V4-Oberfläche entfallen — diese Zeile beschrieb ihn danach noch, obwohl es ihn nicht mehr gab.)*

### 5.2 Energieprofil-Pflege

Diese Kachel enthält **nur die Pflege-Funktionen** des Energieprofils; die **Anzeige** (Tagesdetail, Monatsanalysen, Prognose) ist in die Cockpit-Achsen umgezogen (siehe [Teil II](HANDBUCH_BEDIENUNG.md#2-cockpit--die-zeit-achse)).

- **Datenbestand-Kacheln** je Anlage: Stundenwerte, Tagessummen, Monatswerte (Anzahl + Zeitraum) und Abdeckung in %.
- **„Lücken aus HA-LTS nachfüllen" (Vollbackfill):** liest historische Snapshots aus HA und ergänzt **nur fehlende** Tage. **Bestehende Tage bleiben unverändert** — es gibt bewusst keinen Overwrite-Modus. Sinnvoll nach Erstinstallation, längerem Stillstand oder einer Datenquellen-Änderung.
- **„Kraftstoffpreise nachpflegen":** trägt fehlende Benzin-/Dieselpreise (EU Weekly Oil Bulletin) für die E-Auto-Ersparnis nach; strikt additiv, mehrfach gefahrlos.
- **„Wetterreihe nachziehen":** holt Globalstrahlung, Sonnenstunden und Ø Temperatur aller **abgeschlossenen** Monate von der an der Anlage eingestellten [Wetterquelle](#21-anlage). **Die einzige Pflege-Operation, die absichtlich ersetzt** — dafür nennt die Vorschau vorher, wie viele Monate betroffen sind und wie viele davon überschrieben werden. Gedacht für Reihen, die aus zwei Quellen zusammengewachsen sind (siehe [Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)); reine **Lücken** füllt eedc einmal täglich von allein.
- **Energieprofil-Daten löschen:** anlage-spezifisch (Monatsdaten bleiben erhalten). Der Scheduler holt die **Messwerte** aus der HA-Langzeitstatistik nach — aber nur so weit, wie sie zurückreicht. Die **aufgezeichneten PV-Prognosen** (Grundlage des Genauigkeits-Vergleichs) lassen sich nicht neu berechnen und sind endgültig weg — ebenso die **Betriebsart** einer Wärmepumpe oder Klimaanlage für Tage, die Home Assistant nicht mehr im Verlauf hat.
- **Einen Monat löschen:** nimmt den Monat **ganz** — die Zählerwerte und die Messwerte aller Komponenten desselben Monats. Der Dialog nennt vorher, welche Komponenten betroffen sind. ⚠ **Bis v4.0.13 war das teilbar** und die Voreinstellung schonte die Gerätewerte; gemeint war eine Vorsicht, herausgekommen ist ein Monat, der in keiner Liste mehr auftauchte und trotzdem jeden erneuten Import abwies. Einspeisung und Netzbezug sind Pflichtfelder eines Monats — eine Hälfte allein zu löschen ergibt keinen Zustand, den eine Auswertung darstellen könnte.
- **Reparatur-Werkbank:** die gezielten Neuberechnungs-Operationen — **„Tag neu aggregieren"** (mit Alt/Neu-Vorschau), **„Mehrere Tage neu aggregieren"** (Datumsbereich, max. 31 Tage, Tag für Tag festgeschrieben) — der punktuelle Reparatur-Pfad, der fehlende Snapshots nachholt. Dazu **„Gespeicherte Stundenwerte jetzt abgleichen"**: übernimmt eine Korrektur in Home Assistant sofort statt beim nächtlichen Abgleich (02:45) in die Tages- und Monats-Kennzahlen ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)). Und **„Werte vor dem Sensorbeginn verwerfen"**: nach einem Sensortausch die Werte des alten Sensors für **genau ein Feld** verwerfen — in den gespeicherten Stundenwerten aus Home Assistant und in den Stunden- und Tageswerten, Monate mit Abschluss unberührt, mit Vorschau und ohne Rückweg ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)). Und **„Werte eines Felds vor einem Zeitpunkt verwerfen"**: für **genau ein** Feld alle Werte vor einem frei gewählten Zeitpunkt verwerfen — in den gespeicherten Stundenwerten aus Home Assistant, in den Zählerständen und in den Stunden- und Tageswerten, auch in Monaten mit Abschluss; gespeicherte Monatswerte, Wetter und Preise bleiben, den Tag des Zeitpunkts bildet eedc für alle Felder neu (Werte anderer Felder können sich dort ändern) ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)). Bewusst **kein** globaler „Heiler-Knopf". Was Home Assistant für einen Tag nicht mehr kennt — die Betriebsart, sowie Ladestand und Strompreis von Sensoren ohne Langzeitstatistik —, lässt das Neu-Aggregieren stehen, ebenso Wetter und Börsenpreis, wenn der Wetter- bzw. Preisdienst in dem Moment nichts liefert (liefert er einen Wert, gewinnt der neue); hat HA für einen Tag gar keinen Leistungswert mehr, holt die Werkbank die Kurve aus der Langzeitstatistik, statt die gespeicherten Gerätewerte zu überschreiben ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

> **Tipp:** Steht im CHANGELOG eines Updates „Empfohlene Aktion: betroffene Tage neu aggregieren", nutze dafür **„Mehrere Tage neu aggregieren"** über den betroffenen Zeitraum (in Schüben zu je max. 31 Tagen). Das Nachfüllen aus HA-LTS überschreibt bestehende Tage nicht — es füllt nur echte Lücken.

### 5.3 Daten-Checker

Der Daten-Checker prüft die Qualität deiner Daten in mehreren Kategorien — von Stammdaten und Strompreisen über Plausibilität der Monatsdaten bis zu Datenquellen-Konsistenz und HA-Long-Term-Statistics-Verfügbarkeit der zugeordneten Sensoren. Pro Befund gibt es Severity (❌ ERROR / ⚠️ WARNING / ℹ️ INFO / ✅ OK), erklärenden Text, den Link „Lösungsweg" und **einen** Knopf, der sagt, was er tut: eine Reparatur mit Vorschau und „Anwenden", einen Sprung auf die betroffene Stelle („Gerät bearbeiten", „Monat erfassen", „Sensor zuordnen" …) oder „Was gilt". Oben stehen unter „Das kannst du jetzt tun" alle Befunde mit einem Reparatur-Knopf; im Kopf stellt „Diagnose-Paket" einen Auszug der Daten dieser Anlage zum Herunterladen bereit — den schickst du, wenn wir dich in unserer Antwort auf deine Frage im Forum oder auf GitHub darum bitten ([Diagnose-Paket](HANDBUCH_DATEN_CHECKER.md#diagnose-paket)). Der Prüf-Lauf und die Reparatur-Werkbank laufen inline im Block.

> **Vollständige Doku** mit allen Kategorien, Befund-Tabellen und Behebungs-Workflows: **[Daten-Checker-Handbuch](HANDBUCH_DATEN_CHECKER.md)**.

**Der Sprung-Knopf landet auf dem Feld.** Der Knopf trägt die Stelle in der Adresse (`#/einstellungen/…?…`); jede Zielseite liest ihre Parameter einmal und entfernt sie danach — ein Neuladen oder „Zurück" öffnet nichts erneut:

| Ziel | Parameter | Wirkung |
| --- | --- | --- |
| Datenquellen | `geraet=<Id>`, `feld=<Feld>` | Block des Gerätetyps und das Gerät aufgeklappt, die Feldzeile markiert (auch in „Weitere Größen erfassen") |
| Komponenten | `bearbeiten=<Id>`, `feld=<Feld>` · `neu=<Typ>` | Formular des Geräts bzw. „neu" des Typs; der Cursor steht im Feld, zugeklappte Abschnitte des Formulars sind dabei offen |
| Monatsdaten | `erfassen=JJJJ-MM`, `geraet=<Id>`, `feld=<Feld>` | der Monat (vorhanden ⇒ Bearbeiten), dort das Feld des Geräts |
| Stammdaten | `block=strompreise&tarif=<Id>`·`tarif=neu&art=<Verwendung>&ab=<Datum>` · `block=anlage&feld=…` · `block=solarprognose&feld=system_losses` | Tarif am Feld bzw. neuer Tarif vorbelegt · gewählte Anlage am Feld · „Neue Prognose abrufen" an den Systemverlusten |
| Integration | `block=import-buendel&wizard=connector` | der Geräte-Connector öffnet |
| alle Kategorien | `block=<Block>` · `karte=werkbank` | Block aufklappen · zur Reparatur-Werkbank springen |

Die Hervorhebung ist der gewohnte Fokus des Eingabefelds, keine eigene Farbe. Die Daten-Checker-Texte nennen keine Menüwege in eedc mehr — der Knopf ist der Weg.

### 5.4 Ersteinrichtung

Ein geführter Assistent, der Anlage, Datenquellen und Strompreise in einem Durchlauf abfragt — die **Pflege-Route** für später. Sie ist getrennt vom **First-Run-Setup-Wizard**, der einmalig vor der App läuft (in v4-Optik) und in [Teil I: Installation](HANDBUCH_INSTALLATION.md) beschrieben ist.

---

## 6. Integration

Die Kategorie **Integration** regelt, **wie** eedc mit der Außenwelt spricht: die Verbindungen (MQTT-Broker, Home Assistant), der Export von Kennzahlen und die Import-Wege. **Welche** Quelle dann ein einzelnes Feld speist, legst du danach unter [Datenquellen](#7-datenquellen--feld-zentrische-zuordnung) fest.

> **Verbindung ≠ Feld-Zuordnung.** Bewusst getrennt: hier richtest du **einmal** die Verbindung ein (Broker-Zugangsdaten, HA-Token), dort ordnest du **pro Feld** die konkrete Quelle zu.

### 6.1 MQTT-Broker-Verbindung

**Ein** Broker für alle Richtungen — Inbound-Empfang, Gateway und Export nutzen dieselbe Verbindung.

- **Zugangsdaten** (Host, Port, Benutzer, Passwort) sind richtungs-neutral und immer sichtbar — der Export braucht sie auch, wenn der Import aus ist.
- **„Daten über MQTT empfangen (Import)":** Dieser Schalter steuert die **Import-Richtung**. Ist er **an**, stehen MQTT-Topics in den Datenquellen als Feld-Quelle zur Verfügung. Ist er **aus**, bietet die Datenquellen-Fläche keine MQTT-Quellen an — der Export über dieselbe Verbindung bleibt davon unberührt.
- **„Verbindung testen"** prüft die Erreichbarkeit; **„Speichern & Verbinden"** startet den Subscriber. Der Block-Kopf trägt ein Status-Badge (verbunden / Nachrichten empfangen).

### 6.2 HA-Verbindung

Der zweite Verbindungs-Block — die Voraussetzung dafür, dass HA-Sensoren als Datenquelle wählbar sind.

- **eedc als HA-Add-on (Supervisor):** Die Verbindung läuft automatisch über den Supervisor; der Block zeigt nur den Status „Verbunden über die Home-Assistant-Integration". Keine weitere Eingabe nötig.
- **eedc Standalone (ohne HA-Add-on):** Hier trägst du eine entfernte HA-Installation ein — **Basis-URL** + **Long-Lived-Token** (aus dem HA-Benutzerprofil → Sicherheit → Langlebiger Zugriffstoken), dann „Verbindung testen" und „Speichern".

> **Standalone-Hinweis:** Die Remote-Verbindung lässt sich hier bereits einrichten und testen. HA-Sensoren im Standalone tatsächlich als laufende Datenquelle zu nutzen, folgt in einem späteren Schritt.

> **Nebeneffekt sichtbar gemacht:** Aktivierst du die HA-Verbindung, stellt eedc den MQTT-**Import** auf den Default (aus) — die Zuordnung läuft dann über HA-Sensoren, MQTT bleibt für den Export aktiv. Ein Hinweis nennt das ausdrücklich (kein stiller Nebeneffekt), inklusive Warnung, falls Geräte-Connectoren ihre Werte noch über MQTT liefern.

### 6.3 MQTT-Export

eedc exportiert berechnete Kennzahlen an einen Broker (HA-Discovery-Konvention). Der Export nutzt den gemeinsamen Broker aus §6.1 — damit kann auch eine Standalone-Instanz ihre Sensoren an einen beliebigen Broker publizieren.

- **Auto-Discovery:** eedc legt seine Entitäten in Home Assistant selbst an — du musst nichts von Hand eintragen. Alle gehören zu **einem** Gerät je Anlage; die Friendly Names tragen den Komponentennamen zur besseren Lesbarkeit. Seit diesem Release sind zwei Sorten dabei: Zahlen (`sensor.…`) und Schalter (`binary_sensor.…`, an/aus).
- **Mehrere eedc-Installationen an einem Broker:** eedc benennt seine Sensoren nach der Anlagen-Nummer, nicht nach der Installation — haben zwei Installationen am selben Broker eine Anlage mit derselben Nummer, überschreiben sie sich gegenseitig die Sensoren in Home Assistant.
- **KPI-Export:** eedc exportiert Kennzahlen-Gruppen (Energie & Quoten, Finanzen & Investition, spezifischer Ertrag [aufs Jahr normiert], PV-Prognose, Börsenpreis-Trigger, **Steuerungshilfen**, **Sonstiges**). Die vollständige Liste mit Bedeutung und Einheiten steht in der **[Sensor-Referenz](SENSOR-REFERENZ.md)**.
- **Steuerungshilfen:** die Gruppe für Automationen — Überschuss (letzte Stunde und als Stundenreihe für heute), günstige Stunde, Speicher voll, Ladestand, Netzbezugs-Spitze, bestes Fenster für eine verschiebbare Last, Arbitrage-Vorschlag und eine Ampel für auffällige Prognose-Abweichungen. Je Gerät kommen Warmwasser-, Heiz- und Kühlfenster der Wärmepumpe dazu sowie Monatsverbrauch und Fenster eines sonstigen Verbrauchers. ⚠ **Es bleiben Vorschläge.** eedc schaltet nichts und ruft nichts auf; es nennt ein Fenster und einen Betrag — was daraus folgt, entscheidest du in deiner Automation.
- **Preise und Speicher (neu):** was **du** in der laufenden Stunde zahlst (`eedc_bezugspreis_jetzt_cent`), was du für eingespeisten Strom bekommst, was eine selbst verbrauchte Kilowattstunde damit spart, und was Strom aus dem Speicher kostet — je einmal für PV-Ladung und für Netzladung. Dazu „Speicher leer um", „reicht bis Mitternacht", der erwartete Abregelungsverlust an der Wechselrichter-Grenze und ein Schalter für negative Börsenpreise mit gleichzeitiger Erzeugung.
  - ⭐ **Der Preis kommt aus deinem Tarif, nicht von der Börse.** Bei einem Festpreis oder Zeitfenstern ist er exakt; bei einem dynamischen Tarif rechnet eedc `(1 + USt) × Börsenpreis + Aufschlag` und **leitet den Aufschlag selbst ab** — aus deiner letzten Abrechnung oder aus den gemessenen Stunden deines Preis-Sensors. **Du musst dafür nichts zusätzlich pflegen.** Jeder Sensor sagt im Attribut `preisquelle`/`aufschlag_quelle`, woher seine Zahl stammt.
  - ⚠ **Der Wirkungsgrad eines Speichers wird gemessen, nicht angenommen.** eedc rechnet ihn aus deinen erfassten Lade- und Entlademengen; nur wenn das nicht geht, nimmt es den gepflegten Parameter — und sagt im Attribut `wirkungsgrad_messung` warum. Gibt es **beides** nicht, entsteht der Sensor gar nicht: ein Vorgabewert wäre eine Behauptung über *dein* Gerät.
  - **Alle Stundenreihen tragen 24 Werte je Tag**, Index 0 ist die Stunde von 23:00 des Vortags bis 00:00. Jede Zeitangabe sagt, ob sie einen Beginn oder ein Ende meint — die vollständige Tabelle steht in der [Sensor-Referenz §11](SENSOR-REFERENZ.md).
- **Günstig-Schwelle:** Eine Stunde gilt als „günstig", wenn ihr Börsenpreis mindestens den eingestellten Prozentsatz unter dem Tagesschnitt ohne die 3 teuersten Stunden liegt („optimierter Ø"). Der Prozentsatz ist je Anlage einstellbar (0–50 %, Standard 10 %); bei **0 %** liegt die Schwelle genau **auf** dem Ø — günstig ist dann alles darunter. Der **Rang** (`eedc_preis_rang`) ist davon getrennt: er nennt die fünf billigsten Stunden je Tag-/Nacht-Fenster und ist deshalb bei 5 gedeckelt, die **Anzahl** günstiger Stunden ist es seit v4.0.10 nicht mehr. eedc liefert nur diese Trigger-Werte — die Lade-/Entlade-Strategie baust du in deinen HA-Automationen.
- **Alternative REST-API:** Statt MQTT kannst du die Sensoren auch per REST-Sensor aus `…/api/ha/export/sensors/{id}` in HA ziehen (YAML-Beispiel im Block). **Beide Wege liefern dieselbe Zahl** — wie viele Nachkommastellen sie trägt, hängt an der Größenart (kWh ganzzahlig, Geld auf Cent, Prozent auf eine Stelle; die PV-Prognose-Sensoren tragen eine Nachkommastelle); Einzelheiten in der [Sensor-Referenz §11](SENSOR-REFERENZ.md).

> #### Zu viele Entitäten? Wähl sie in eedc ab
>
> In der Sensorliste hat jede Zeile ein Häkchen, jede Kategorie ein Sammel-Häkchen. Nimm das Häkchen weg, und dieser Sensor geht nicht mehr nach Home Assistant. Bei einer **Neuinstallation** sind alle an — was du abwählst, ist deine Entscheidung, nicht unsere Voreinstellung.
>
> ⭐ **Bei einer bestehenden Installation starten die Sensoren eines neuen Pakets abgewählt.** Bringt ein Update neue Sensoren mit, kommen sie **nicht** von allein nach Home Assistant. Du findest sie hier in der Liste mit der Markierung **„Neu"**, und über der Liste steht ein Kasten, der sagt, wie viele es sind und was sie können; ein Knopf **„Alle neuen anwählen"** nimmt sie auf einen Griff. **Es geht dabei nichts verloren** — sie waren nie in Home Assistant, es gibt also keine Historie, die fehlen könnte. Der Grund für diesen Unterschied: In Home Assistant lässt sich eine einmal angelegte Entität nicht dauerhaft loswerden (der Registry-Eintrag bleibt), und mit v4.0.27 kamen 21 Sensoren auf einen Schlag — das soll dir nicht noch einmal ungefragt passieren. Umgekehrt gilt weiterhin: was du **schon hast**, behältst du; ein Update wählt nie etwas ab, das schon lief.
>
> **Warum die Abwahl hier sitzt und nicht in Home Assistant:** HA kann eine Entität deaktivieren oder löschen, aber ihr Eintrag in der Registry bleibt bestehen — bei der nächsten Auto-Discovery ist sie wieder da. Abwählen lässt sie sich deshalb nur dort, wo sie herkommt.
>
> **Was beim Abwählen passiert:** eedc nimmt seine eigenen MQTT-Nachrichten zurück — den Auto-Discovery-Eintrag sowie den zuletzt gesendeten Wert und seine Attribute. Ohne diesen Schritt käme der Sensor beim nächsten Neustart von Home Assistant zurück, weil der Broker die Nachricht festhält und jedem neuen Abonnenten erneut zustellt. **Die bisherigen Daten dieses Sensors in Home Assistant und auf dem Broker sind damit verloren**; eedc fragt vorher nach und sagt es. Wählst du ihn später wieder an, wird er neu angelegt — ohne seine alte Historie.
>
> **In Home Assistant selbst ändert eedc nichts.** Mögliche Reste dort räumst du nach Bedarf selbst weg. Deine Daten **in eedc** bleiben in jedem Fall unberührt: es geht ausschließlich um die Weitergabe.
>
> **Sensoren ohne Wert** stehen mit „—" in der Liste. Sie sind heute nicht in Home Assistant, lassen sich aber vorab abwählen — dann erscheinen sie auch nicht, sobald sie einen Wert bekommen.
>
> Wer die Werte lieber behalten, aber nicht aufzeichnen will, kann sie in HA weiterhin per `recorder:`-`exclude` von der Aufzeichnung ausnehmen (aktuelle Werte bleiben sichtbar, keine DB-Historie).

> **„Sensoren entfernen" nimmt alles zurück.** Der rote Knopf entfernt sämtliche eedc-Sensoren dieser Anlage von Home Assistant und vom Broker — die anlagenweiten **und** die je Komponente, jeweils mit Wert und Attributen. Auch hier wird vorher gefragt. Mit **Sensoren publizieren** oder beim nächsten automatischen Lauf kommen sie neu — ohne ihre alte Historie. **Was liegen bleibt:** die Monatsabschluss-Nachrichten (`eedc/anlage/…/monatsdaten/…`), die eedc beim Abschluss eines Monats einmalig auf den Broker legt — sie sind keine Sensoren, und ein Abschluss wiederholt sich nicht.
>
> **Beim Löschen einer Anlage gehen ihre Sensoren mit.** Ist ein MQTT-Broker eingerichtet, nimmt *Anlage löschen* vorher dieselben Sensoren zurück wie dieser Knopf und dazu die Monatsabschluss-Nachrichten der Anlage – danach gibt es die Anlage nicht mehr, und der Knopf wäre nicht mehr erreichbar. Ebenso *Demo-Anlage löschen*. Ist der Broker in dem Moment nicht erreichbar, wird die Anlage trotzdem gelöscht; das Aktivitätsprotokoll (Kategorie HA-Export) sagt dann, dass die Sensoren in Home Assistant stehen geblieben sind. Solche Reste – auch von Anlagen, die mit einer älteren Version gelöscht wurden – nennt der Daten-Checker mit dem Knopf [„MQTT-Sensoren gelöschter Anlagen entfernen“](HANDBUCH_DATEN_CHECKER.md#mqtt_export_reste); eedc prüft das einmal in der Nacht und einmal kurz nach dem Start.
>
> **Beim Löschen einer Komponente gehen ihre Sensoren mit.** Ist ein MQTT-Broker eingerichtet, nimmt *Löschen* an der Komponente vorher ihre Sensoren aus Home Assistant zurück; die Sensoren der Anlage und der übrigen Komponenten bleiben. Ist der Broker nicht erreichbar, wird die Komponente trotzdem gelöscht; das Aktivitätsprotokoll (Kategorie HA-Export) sagt dann „MQTT-Sensoren beim Löschen der Komponente stehen geblieben“. Den Rest räumt **Sensoren entfernen** an der Anlage, danach **Sensoren publizieren**.
>
> ⚠ **Bis August 2026 räumte dieser Knopf unvollständig:** Er entfernte 34 der 44 anlagenweiten Sensoren und keinen einzigen der gerätebezogenen — meldete aber Erfolg. Wer aufgeräumt hatte, behielt den Rest und hielt ihn für gelöscht.
>
> ⭐ **Seit diesem Release räumt er auch weg, was eedc früher einmal angelegt hat.** Bis März 2026 legte eedc je bequelltem Feld eine Entität `number.eedc_…_start` an, in die der Zählerstand vom Monatsanfang eingetragen wurde. Der Statistik-Import (§6.4) hat diesen Weg ersetzt — die alten Entitäten blieben in Home Assistant aber stehen und wurden von niemandem weggeräumt. Wenn du eedc vor März 2026 installiert hast, findest du sie unter `number.eedc_…_start`, alle mit dem Zustand „unbekannt". **„Sensoren entfernen" nimmt sie jetzt mit zurück**, und die Meldung sagt dir, wie viele es waren. Entitäten anderer Integrationen fasst eedc dabei nicht an — es räumt ausschließlich, was seinen eigenen Namen trägt.

**Startwerte:** *(Historisch — gilt nur für Installationen von vor März 2026.)* Der Monatswert entstand damals aus „aktueller Stand − Startwert", und der Startwert stand in einer `number.eedc_…_start`-Entität in Home Assistant. **Diesen Weg gibt es nicht mehr**: die Monatswerte kommen seit März 2026 aus der HA-Langzeitstatistik (§6.4), und es ist nichts mehr einzutragen. Die übrig gebliebenen `number`-Entitäten räumt „Sensoren entfernen" weg (s. Kasten darüber).

### 6.4 Statistik-Import

*(Braucht eine **verbundene** Home-Assistant-Instanz — als Add-on oder über einen langlebigen Zugriffstoken. Bis August 2026 war die Fläche irrtümlich dem Add-on vorbehalten, obwohl der Voraussetzungs-Kasten unten den Token-Weg schon nannte.)* Importiert **alle historischen Monatsdaten seit Anlagen-Installation** aus der HA-Langzeitstatistik — nützlich bei Neuinstallation, zum Nachbefüllen oder beim Umstieg von manueller auf automatische Erfassung.

**Ablauf (Assistent):** Quelle/Anlage wählen → Zeitraum festlegen → Vorschau laden → Monate auswählen → importieren. Die Vorschau markiert je Monat:

- **Grün** — neuer Monat (standardmäßig ausgewählt).
- **Grau** — bereits ausgefüllt (nicht ausgewählt).
- **Amber** — Konflikt: HA-Werte weichen ab (nicht ausgewählt).

**Wandlungsverluste sind kein Konflikt.** Haben alle PV-Quellen eigene Zähler und liegt dein PV-Gesamtzähler (nach dem Wechselrichter) darunter, ist die Differenz der Wechselrichterverlust ([Berechnungen §1](BERECHNUNGEN.md)). Die Vorschau nennt ihn dann beim Monat („Wandlungsverluste 36,0 kWh") und bewertet den Monat nach den übrigen Feldern. Ein Konflikt bleibt es, wenn der Gesamtzähler **mehr** zählt als die Quellen, wenn die Differenz über 10 % liegt, ein DC-gekoppelter Speicher mitmisst, das Balkonkraftwerk offenbar außerhalb des Gesamtzählers einspeist, oder wenn eine Quelle ohne eigenen Zähler ihren Anteil aus dem gespeicherten Gesamtwert bekommt — dann weicht der gespeicherte Gesamtwert selbst von HA ab. Die Gründe nennt der Daten-Checker unter [„PV – Messpunkt“](HANDBUCH_DATEN_CHECKER.md#48d-pv--messpunkt).

Jeder Monat ist einzeln per Checkbox wählbar — so bleiben manuell erfasste Daten geschützt.

**Eine 0 aus Home Assistant ist 0 — und eine gespeicherte 0 ist ein Wert.** Liefert die Statistik für ein Feld im Monat 0 (etwa „Ladung PV“ deiner Wallbox oder die PV-Erzeugung eines stehenden Strings), schreibt der Import diese 0 wie jeden Wert — in eine neue Zeile, in ein leeres Feld und mit „Vorhandene überschreiben" über einen gespeicherten Wert; die Vorschau zeigt sie, „Aus HA laden" setzt sie ins Formular, und der Monatsabschluss schlägt sie als „0 — kein Zuwachs" vor. Eine schon gespeicherte 0 ist ein Wert, an **jedem** Feld: der Import ersetzt sie nur mit „Vorhandene überschreiben" — am Speicher, an der PV-Erzeugung, am PV-Gesamtwert der Anlage, an Einspeisung und Netzbezug genauso wie an „Ladung“ der Wallbox. *(Bis 4.4.2 überschrieb der Import eine gespeicherte 0 außerhalb der Heimladung auch ohne den Haken, Einspeisung, Netzbezug und den Gesamtwert sogar bis 0,1 kWh.)* Ausnahme: steht bei Einspeisung oder Netzbezug eine 0, die nie geliefert wurde (der Monat entstand nur aus Gerätewerten, der Daten-Checker meldet „nicht erfasst“), füllt der Import sie auch ohne den Haken. **Die Vorschau sagt, was der Import tut:** eine gespeicherte 0 gegen einen anderen Wert aus Home Assistant steht als Konflikt (der Import lässt sie ohne Haken stehen), ein leeres Feld gegen einen Wert aus Home Assistant — auch gegen 0 — als „fehlt lokal“ (der Import schreibt ihn). Stand der PV-Zähler der Wallbox, obwohl sie mit Sonnenstrom geladen hat, zeigt eedc 0 % — so, wie Home Assistant den Zähler führt. Das ist ein Fehler an der Quelle: prüfe den Sensor in Home Assistant und trag im Monatsabschluss den richtigen Wert ein.

> **Ein PV-Gesamtzähler der Anlage wird als Gesamtwert des Monats gespeichert** — genau wie mit „Aus HA laden" im Monatsabschluss. Hat deine Anlage einen gemeinsamen PV-Zähler in HA (Datenquellen: „Über den Anlagen-Zählerstand abgedeckt“), zeigt die Vorschau ihn als „PV Erzeugung Gesamt“ und zählt ihn beim Vergleich mit — ein Monat ohne PV ist kein „stimmt überein“. Der Import schreibt ihn in die Zählerzeile des Monats; verteilt wird erst beim Lesen: Quellen mit eigenem Wert (Module und Balkonkraftwerke) behalten ihn, der Rest geht nach kWp auf die Quellen ohne eigenen Wert — **auch auf ein Balkonkraftwerk ohne eigenen Zähler** ([§7.6](#76-validierung--probleme-je-feld)). Beispiel: Gesamtzähler 630 kWh, Süd misst 360 kWh, West und das Balkonkraftwerk haben keinen Zähler ⇒ West 225, Balkonkraftwerk 45 kWh. Einen gespeicherten Gesamtwert ersetzt der Import nur mit „Vorhandene überschreiben"; ändern oder entfernen kannst du ihn im Monatsformular in der Zeile „PV-Gesamtwert der Anlage" ([§5.1](#51-monatsdaten--monatsabschluss)). **Hat der Monat noch keine Zählerzeile** und importierst du weder Einspeisung noch Netzbezug, speichert eedc den Gesamtzähler nicht — die Meldung nach dem Import nennt den Monat; importiere dann Einspeisung und Netzbezug mit oder lege den Monat an. **Früher importierte Monate:** Bis zu dieser Version schrieb der Import den Zähler anteilig auf die Module ohne eigenen Wert, und ein Balkonkraftwerk ohne Zähler bekam 0 (im Beispiel West 270, Balkonkraftwerk 0). Importierst du einen solchen Monat erneut mit „Vorhandene überschreiben", entfernt eedc diese vom Import verteilten Modulwerte und verteilt beim Lesen neu; eigene Messwerte und Werte, die du von Hand eingetragen hast, bleiben stehen. Hatte damals nur **ein** Modul keinen eigenen Sensor, ist sein Wert nicht als verteilt gekennzeichnet und bleibt — trage ihn bei Bedarf im Monatsabschluss neu ein. Bis 4.0.47 blieb der Zähler im Statistik-Import ganz unbeachtet.

> **Voraussetzungen:** zugeordnete HA-Sensoren (siehe [Datenquellen](#7-datenquellen--feld-zentrische-zuordnung)) und Sensoren, die in der HA-Langzeitstatistik geführt werden. Den **Zugang zur Statistik** hat eedc auf drei Wegen, und einer genügt: über die verbundene Home-Assistant-Instanz (Add-on oder Long-Lived-Token — **ohne** jede weitere Einrichtung), über den Lesezugriff des Add-ons auf die Recorder-Datei, oder über `HA_RECORDER_DB_URL` bei MariaDB/MySQL. Wo eine Datenbank erreichbar ist, wird sie bevorzugt; sonst holt eedc dieselben Werte über die HA-API. Bei Tagesreset-Zählern nutzt eedc `MAX(sum) − MIN(sum)` aus HA-Statistics (reset-bereinigt).
>
> **Wie weit zurück?** So weit, wie Home Assistant den Sensor selbst führt — die Langzeitstatistik beginnt mit seiner Einrichtung. Für die Zeit davor gibt es den Datei-Import (CSV/Excel); daran ändert auch der API-Weg nichts.

> **Ohne Zähler-Sensoren entsteht kein vollständiger Monat — und eedc sagt es.** Ein Monat besteht aus der **Zählerzeile** deiner Anlage (Einspeisung, Netzbezug) und den **Messwerten je Komponente**. Sind nur Erzeuger-Sensoren zugeordnet — oder wählst du die Basis-Felder in der Vorschau ab —, kommen die Gerätewerte an, die Zählerzeile entsteht aber nicht. Der Monat taucht dann in keiner Monatsliste auf und fehlt in Autarkie und Community-Vergleich. Der Import nennt die betroffenen Monate nach dem Lauf und sagt, wie du sie vervollständigst; im [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) findest du sie unter „Messwerte ohne Monatszeile" mit einem Link direkt ins Monatsformular.
>
> ⚠ **Bis v4.0.13 legte eedc in diesem Fall eine Zeile mit 0 kWh Einspeisung und 0 kWh Netzbezug an** — eine Messung, die niemand gemessen hatte, und die der Daten-Checker anschließend zu Recht als unplausibel meldete. Jetzt entsteht keine Zeile mehr, wo kein Zählerwert vorliegt. Ein Zähler, der ehrlich 0 meldet (Einspeisung im Dezember), schreibt seinen Monat weiterhin.

> #### „Bestehende Monate überschreiben" — was der Haken tut
>
> **Ohne Haken** ergänzt ein Import nur, was fehlt. Werte, die schon da sind, bleiben unangetastet — egal woher sie kommen.
>
> **Mit Haken** ersetzt der Import auch Werte, die du **von Hand** eingetragen oder korrigiert hast. Bevor er das tut, sagt der Assistent, wie viele es sind und in welchen Monaten, mit Beispielen. Nimmst du den Haken wieder heraus, bleiben sie erhalten.
>
> ⚠ **Bis v4.0.13 war das anders**, und es war ein Fehler: Der Haken ließ manuell gepflegte Werte stehen und meldete das hinterher als „durch manuell gepflegte Werte geschützt". eedc tat damit etwas anderes, als du angekreuzt hattest — und wer einen einmal korrigierten Monat neu importieren wollte, kam nicht mehr durch. Die Schutzregel selbst bleibt richtig und gilt weiter für alles, was **im Hintergrund** schreibt (Sensor-Abrufe, automatische Aggregation): Handarbeit wird von der Maschine nicht überschrieben. Nur dein eigener, ausdrücklicher Klick zählt jetzt als das, was er ist.

### 6.5 Import-Assistenten

Ein Sammel-Einstieg für die einmaligen und wiederkehrenden Importe. Jeder Assistent öffnet als **Overlay** (keine eigene Seite mehr):

- **Portal-Import** und **Cloud-Import** (Hersteller-Cloud-APIs: SolarEdge, Fronius SolarWeb, Huawei FusionSolar, Growatt, Deye/Solarman, EcoFlow, Anker …). Ablauf: Verbinden → Zeitraum → Vorschau → Import; Credentials pro Anlage speicherbar. **Server-Region beachten:** Mehrere Hersteller betreiben getrennte Wolken je Weltregion (Anker, EcoFlow, Sungrow, Huawei, Deye/Solarman) — maßgeblich ist die Adresse, unter der du dich im Hersteller-Portal anmeldest. Ein europäisches Konto existiert auf dem chinesischen Server nicht; passt die Region nicht, scheitert schon der Verbindungstest. Die Fehlermeldung nennt den angesprochenen Server und die Antwort des Herstellers im Klartext.
- **Geräte-Connector** — direkter Abruf lokaler/Cloud-Geräte; kann seine Werte optional als MQTT-Bridge auf eedc-Topics publishen.
  Richtest du **dasselbe Gerät** erneut ein (gleicher Connector, gleiche Adresse, gleiche Seriennummer — etwa nach einem neuen
  Passwort), behält eedc die gespeicherten Zählerstände, die Zuordnung zu deinen Komponenten und die Zugangsdaten des
  Cloud-Imports; neu sind nur Gerätedaten und Passwort. Ein **anderes Gerät** (andere Adresse, oder ein getauschtes Gerät mit
  anderer Seriennummer unter derselben Adresse) beginnt ohne gespeicherte Zählerstände und ohne Zuordnung — seine Zähler beginnen
  bei einem anderen Stand; die Quellen des Cloud-Imports bleiben auch dann.
- **Eigene Datei / Vorlage (Custom-Import)** — beliebige CSV/JSON mit Spalten-Mapping (Einheiten Wh/kWh/MWh, Dezimalzeichen, Datumsspalte, speicherbare Mapping-Vorlagen). eedc **schlägt** für jede Spalte ein Zielfeld vor – die genaueste Übereinstimmung gewinnt („Entladung“ vor „Ladung“), Spalten mit Geld, Preis, Anteil oder einer Einheit wie „ct/kWh“ bekommen keine Menge vorgeschlagen, und die Geräte-Spalten einer eedc-CSV-Vorlage ordnet eedc nur mit gewählter Anlage zu (dann dem Gerät). Der Vorschlag ist keine Erkennung: **prüfe jede Spalte, bevor du importierst**. Unter jeder zugeordneten Spalte steht, **welche Größe** das gewählte Zielfeld erwartet — bei den Wärmepumpen-Feldern also, ob eine elektrische oder eine thermische Menge gemeint ist. Das ist die Stelle, an der sich *Strom Warmwasser* und *Warmwasser-Wärme* am leichtesten verwechseln lassen.
  Was der Import schreibt, zeigt die Vorschau vorher — mit denselben Regeln:
  - **Einheit:** Die gewählte Einheit (Wh/kWh/MWh) gilt für Spalten **ohne** Einheit im Namen. Spalten, die eedc einer Komponente zuordnet (`<Bezeichnung>_kWh`, `…_Ladung_kWh`, `…_km`), tragen ihre Einheit **im Namen** und werden nicht umgerechnet — steht dort `_kWh`, müssen auch kWh drinstehen.
  - **0 ist ein Wert:** Eine 0 wird als 0 gespeichert (z. B. ein Monat ohne Erzeugung); nur eine **leere** Zelle bleibt leer. Das gilt genauso für den CSV-Import, und was die Vorschau des Portal- oder Cloud-Imports als 0 zeigt, wird als 0 übernommen — auch für eine Quelle, die einem Wechselrichter zugeordnet ist (dessen PV-Module bekommen dann 0). Auch die Datei-Leser des Portal-Imports (**SMA Sunny Portal**, **Fronius Solarweb**, **evcc**) lesen eine 0 in der Exportdatei als Wert; eine leere Zelle, „-" oder „n/a" bleibt eine Lücke. Ein Monat, für den die Datei in allen Spalten nur Nullen trägt, erscheint nicht in der Vorschau.
  - **Mehrere Zeilen je Monat** (z. B. Tageswerte) werden zum Monat **summiert**. Ein Zählerstand, Preis oder Betrag lässt sich nicht summieren — steht er in mehreren Zeilen eines Monats, wird der Monat nicht importiert, und die Vorschau sagt es.
  - **Eine Spalte zählt einmal:** Eine erkannte Komponenten-Spalte, die du zusätzlich im Dropdown ihrer Komponente zuordnest, geht nur einmal in die Monatssumme. Trägt eine Datei für ein Balkonkraftwerk beide Spaltennamen — den heutigen `<Bezeichnung>_Erzeugung_kWh` und den alten `<Bezeichnung>_kWh` (Vorlagen bis v4.0.23) —, gilt der heutige; der alte zählt nur in Zeilen, in denen der heutige leer ist (im CSV-Import ebenso). Die Wallbox-Felder der Anlage (Ladung, PV-Ladung) gehen auf die (erste) Wallbox; ohne Wallbox wird der Monat als Fehler gemeldet.
  - **Vorlagen gelten für alle Anlagen.** Ordnet eine Vorlage eine Spalte einer Komponente zu, die es in der gewählten Anlage nicht gibt (andere Anlage, gelöscht), fällt diese Zuordnung beim Laden heraus und der Assistent nennt die Spalte.
  - **Ganz oder gar nicht je Monat:** Ein Fehler in einem Monat (z. B. ein negativer Komponentenwert) lässt diesen Monat ganz aus; die übrigen werden importiert.
- **CSV-Import** — eedc-Template mit dynamischen Komponenten-Spalten; Plausibilitätsprüfung (negative Werte = Fehler der Zeile; redundante oder abweichende Alt-Spalten / unplausible Wetterwerte = Warnung). Duplikate werden überschrieben.
  - **Alt-Spalten** (Format vor v0.9: `PV_Erzeugung_kWh`, `Batterie_Ladung_kWh`/`Batterie_Entladung_kWh`, `EAuto_km` …, `Wallbox_Ladung_kWh` …, `WP_Strom_kWh` …) tragen den Wert der ganzen **Komponentenart**, nicht eines Geräts. PV und Speicher werden nach Nennleistung bzw. Kapazität auf die Geräte verteilt (ein einzelnes Gerät bekommt den ganzen Wert). E-Auto, Wallbox und Wärmepumpe haben keinen solchen Schlüssel: ihre Alt-Spalten gelten nur, wenn es von der Art **genau ein** aktives Gerät gibt und die Datei **keine** Spalte dieses Geräts trägt. Bei mehreren Geräten oder neben einer Geräte-Spalte schreibt der Import sie nicht und sagt es („Alt-Spalten EAuto_* nicht zugeordnet …“) — trag die Werte dann in die Spalten der einzelnen Geräte ein (CSV-Vorlage herunterladen). Steht neben einer Geräte-Spalte eine abweichende Alt-Spalte, gilt die Geräte-Spalte.
  - **Ganz oder gar nicht je Zeile:** Ein Fehler in einer Zeile (z. B. Text in einer Zahlenspalte) lässt diese Zeile ganz aus — auch die Komponentenwerte derselben Zeile; die übrigen Zeilen werden importiert.

> **Mehrere Wechselrichter, mehrere Cloud-„Stationen" — trotzdem EINE Anlage.** Hersteller-Wolken führen häufig je Wechselrichter eine eigene Station (Solarman tut das). In eedc ist eine Anlage dagegen ein **Standort mit einem Hausanschluss**: Netzbezug, Einspeisung, Eigenverbrauch, Autarkie und Wirtschaftlichkeit gibt es dort nur einmal, und zwei Anlagen für ein Haus würden sie in zwei Hälften zerlegen. Der richtige Aufbau ist **ein Wechselrichter je Gerät**, darunter seine PV-Module und ggf. sein Speicher.
>
> Damit beide Stationen nebeneinander bestehen können, fragt der Cloud-Import in der Vorschau **„Diese Quelle misst"**. Voreingestellt ist *die ganze Anlage* (Gesamtwerte, wie bisher). Wählst du stattdessen einen **Wechselrichter**, dann gilt: die Erträge gehen an **seine** PV-Module und **seinen** Speicher, und ein bereits erfasster Monat blockiert die zweite Quelle nicht mehr. So importierst du Station 1 und Station 2 nacheinander für denselben Zeitraum, ohne dass eine die andere überschreibt.
>
> **Einspeisung und Netzbezug kommen trotzdem an.** Diese beiden Größen misst kein Wechselrichter selbst — er liest sie vom Smartmeter am Hausanschluss oder vom Zähler. Alle Geräte an einem Anschluss melden deshalb **denselben** Wert. eedc übernimmt ihn **einmal** in den Monat; eine zweite Station addiert nichts dazu, sie bestätigt ihn nur. Meldet ein Wechselrichter gar keine Zählerwerte (kein Smartmeter angebunden), überschreibt seine 0 nichts — und wenn zwei Geräte **verschiedene** Zählerstände melden, sagt eedc es, statt still einen davon zu nehmen. Der **Eigenverbrauch** wird beim gerätegebundenen Import nicht übernommen; eedc leitet ihn ohnehin aus Erzeugung, Einspeisung und Netzbezug ab.
>
> **Die Zugangsdaten werden je Gerät gespeichert.** Beim Speichern im letzten Wizard-Schritt geht die gewählte Zuordnung mit; mehrere Konten liegen nebeneinander, statt sich zu überschreiben. Der **Cloud-Abruf im Monatsabschluss** zieht dann **alle** gespeicherten Quellen: jede liefert die Werte ihres Wechselrichters, und ist eine gerade nicht erreichbar, kommen die übrigen trotzdem — die Antwort nennt die fehlende. **Netzbezug und Einspeisung schlägt der Abruf ebenfalls vor**, auch wenn alle deine Quellen einem Gerät zugeordnet sind: eine Quelle **ohne** Zuordnung hat Vorrang, sonst nimmt eedc die erste Station, die den Zähler liest. Weichen zwei Quellen voneinander ab, steht das als Hinweis dabei. Liefert keine deiner Quellen Zählerwerte, bleiben die Felder leer und der Abruf sagt es; sie kommen dann aus dem Zähler bzw. den zugeordneten Sensoren. Ein bereits gespeichertes Konto aus früheren Versionen gilt unverändert für die ganze Anlage — es ist nichts neu einzurichten.

> **Der Schritt „Zuordnung" verteilt nach Nennleistung.** Hast du mehrere PV-Modulfelder (oder mehrere Speicher, Wallboxen, E-Autos), fragt der Assistent, wie die importierten Monatswerte auf die Komponenten aufzuteilen sind. Die Vorauswahl ist **proportional zur Nennleistung** (bei Speichern zur Kapazität) — bei 12 kWp Süddach + 3 kWp Garage also 80/20. Bis v4.0.0 war die Vorauswahl **immer** eine Gleichverteilung, weil der Wizard die Nennleistung unter einem Namen suchte, den eedc gar nicht kennt; die kWp-Spalte blieb dabei leer. **Wer vorher importiert und den Vorschlag übernommen hat, sollte die Aufteilung prüfen** (Komponenten → PV-Modul → Monatswerte); ein erneuter Import mit korrigierten Anteilen überschreibt die Werte. Ist die Bezugsgröße tatsächlich nirgends gepflegt, verteilt der Assistent weiterhin gleichmäßig — sagt aber dazu, dass das **keine** proportionale Aufteilung ist.

> **Importierst du den laufenden Monat:** Ein Import des laufenden Monats (Portal, Cloud, eigene Datei) gilt für die importierten Gruppen als Monatsabschluss; Netzbezug und Einspeisung kommen weiter aus der HA-Statistik.

> **Ganze Anlage sichern/wiederherstellen:** mit dem Vollbackup im Backup-Block (siehe [§8.3](#83-backup)), nicht über die Import-Assistenten.

---

## 7. Datenquellen — feld-zentrische Zuordnung

Die Kategorie **Datenquellen** ist die zentrale, neue Fläche für die Frage: **Woher kommt der Wert jedes eedc-Feldes?** Sie löst die früheren getrennten Assistenten „Sensor-Zuordnung" und „MQTT-Inbound/-Gateway" ab und führt HA-Sensoren, MQTT-Topics und Geräte-Connectoren an **einer** Stelle zusammen.

### 7.1 Prinzip: ein Feld — eine Quelle

Jedes eedc-Feld (Energie- wie Live-Feld) bezieht seinen Wert aus **genau einer** Quelle — kein Vermischen mehrerer Quellen zur Laufzeit. Wählbar sind:

| Quelle | Bedeutung |
|--------|-----------|
| **HA-Sensor** | eine Home-Assistant-Entity (über Supervisor **oder** Remote-Verbindung — transparent) |
| **MQTT-Gateway** | ein beliebiges Fremd-Topic deines Brokers, das eedc übersetzt (Transform) |
| **MQTT-Inbound** | das kanonische eedc-Standard-Topic (`eedc/…`), auf das du selbst publishst |
| **Keine** | bewusst keine Quelle — das Feld wird im Monatsabschluss von Hand gefüllt oder mit einem Vorschlag, den du unter „andere Quelle“ auswählst (gespeicherte Werte des Monats, Vormonat, Vorjahr, Durchschnitt) |

**Präferenz beim Vorschlag** (nur als Default, nicht als Laufzeit-Kette): HA-Sensor → MQTT-Gateway → MQTT-Inbound → manuell. **Kontextabhängig:**

- **eedc als HA-Add-on:** HA-Sensoren haben Vorrang; MQTT deckt die Felder ohne HA-Sensor.
- **Standalone mit Remote-HA:** HA-Sensor gleichrangig zu MQTT — du wählst bewusst (HA hat den Recovery-Vorteil, s. u.).
- **Standalone ohne HA:** nur MQTT / manuell.

> **Kein stiller Wechsel.** Fällt die zugeordnete Quelle aus, schaltet eedc **nicht** heimlich auf eine andere um. Stattdessen wird der Ausfall sichtbar (amber Wert + Daten-Checker-Eintrag). Was eine HA-Quelle an heutigen Stunden verpasst hat, holt die untertägige Selbstheilung später nach — was MQTT verpasst, ist weg (MQTT kann nicht rückwirkend liefern).

### 7.2 Die Fläche

Die Zuordnung spiegelt die Struktur von **Einstellungen → Komponenten**:

- **Ein Block je Investitionstyp** (mit den farbigen Typ-Icons und einer Zusammenfassung wie „3 Geräte · 2 Felder noch ohne Quelle"), dazu ganz oben ein Zusatz-Block **„Anlage / Zähler"** für die Basis-Felder (Einspeisung, Netzbezug, Wetter).
- Darunter je Gerät eine einklappbare Sektion mit einem Rollup-Badge.
- Die Felder je Gerät sind in drei Abschnitte nach Einheit gegliedert: **Energie-Sensoren (kWh)**, **Leistung-Sensoren (W)**, **Sonstige Sensoren** (SoC in %, Temperatur, km, €, Ladevorgänge). Leere Abschnitte entfallen.
- **Ausnahme Wärmepumpe/Klimaanlage — Blöcke nach Betriebsart.** Hier stehen die Felder in Blöcken **Gerät gesamt** · **Heizen** · **Warmwasser** · **Kühlen** · **Lüften** · **Entfeuchten**, jeder als eigene Karte mit einer Kopfzeile in der Farbe seiner Betriebsart (Gerät gesamt grau). Im Block **Gerät gesamt** stehen zuerst Leistung gesamt, Betriebsmodus, Vorlauf, Rücklauf, Leistung Zusatzheizung, Strom Zusatzheizung und Wärme gesamt, danach Stromverbrauch und Raumtemperaturen; in den übrigen Blöcken kWh vor W vor den übrigen. Die Warmwasser-Temperatur steht im Block **Warmwasser**. Unter den Karten steht, woher die Betriebsarten kommen: aus Art und Funktionen der Investition — der Link **„Investition bearbeiten"** öffnet sie unter *Einstellungen → Komponenten*; hier werden nur Sensoren zugeordnet. Welche Blöcke erscheinen, folgt dem Gerät: ein Block steht da, sobald ein Feld seiner Betriebsart in der ersten Reihe steht. Was in der ersten Reihe steht, entscheiden Bauart und Stammdaten — eine Brauchwasser-Wärmepumpe hat keinen Block **Heizen**, eine Klimaanlage keinen Block **Warmwasser**, und den Block **Kühlen** hat ein Gerät, das kühlt: jede Klimaanlage und jede Wärmepumpe, an der du unter *Einstellungen → Komponenten* die Kühlung (aktiv oder passiv) eingetragen hast, auch ohne Kühlzähler. Felder, die es an deinem Gerät selten gibt (etwa der Kühlzähler an einer Luft-Wasser-Wärmepumpe ohne eingetragene Kühlung), liegen wie bisher unter **„Weitere Größen erfassen"** und rücken in ihren Block, sobald sie eine Quelle haben. **Vorlauf**, **Rücklauf** und **Leistung Zusatzheizung** stehen an jeder Wärmepumpe im Block **Gerät gesamt** — reine Anzeige im Überblick des Wärmepumpen-Hubs; ihre Stundenmittel übernimmt eedc aus der Langzeitstatistik von Home Assistant, wenn der Sensor `state_class: measurement` trägt ([Wärme & Klima, Schritt 6](HANDBUCH_WAERME_KLIMA.md#schritt-6--live-werte-optional)). Dort steht auch **Strom Zusatzheizung** (kWh, kumulativer Zähler des Heizstabs hinter dem WP-Zähler): Er ändert keine Menge und trägt allein die Zahl „AZ ohne Zusatzheizung“ neben der Arbeitszahl ([Wärme & Klima, Schritt 6a](HANDBUCH_WAERME_KLIMA.md#schritt-6a--strom-zusatzheizung-optional)). Mit **eigenem Wärmepumpen-Tarif** steht dort zuletzt **Netzbezug zum WP-Tarif** (kWh, die Menge, die der Versorger zum WP-Tarif abrechnet) — ohne eigenen Tarif liegt es unter „Weitere Größen erfassen“, weil es dann nichts bewirkt. Es ändert keine Menge, nur die Preise in Stromrechnung und Eigenverbrauchs-Ersparnis ([Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif)). Dieselbe Regel gilt an der **Wallbox** für **Netzbezug zum Wallbox-Tarif** (kWh-Abschnitt mit eigenem Wallbox-Tarif, sonst „Weitere Größen erfassen“). Mit dem Tarif **„Wärmepumpe und Wallbox (gemeinsamer Zähler)“** heißt das Feld an der Wärmepumpe **Netzbezug zum WP-/Wallbox-Tarif (gemeinsamer Zähler)** und trägt den gemeinsamen Netzbezug beider Geräte; an der Wallbox liegt es dann unter „Weitere Größen erfassen“, weil es dort nicht zählt. ⚑ Wie jeder neu zugeordnete Wärmepumpen-Zähler zählt er zu den Zählern, die eedc für die Stundenwerte der Wärmepumpe voraussetzt: Solange seine Stundenreihe einen Monat nicht vollständig deckt — typisch im Monat der Zuordnung —, liest eedc die Wärmepumpe dieses Monats aus dem bisherigen Bestand (Monatsabschluss bzw. Tageswerte), nicht aus den Stundenwerten. Die Zahlen bleiben dieselben, nur ihre Quelle wechselt erst mit dem ersten voll gedeckten Monat. Für den **Netzbezug zum WP-/Wallbox-Tarif** selbst gilt im Monat der Zuordnung zusätzlich: sein Monatswert ist eine Teilmenge, und eedc rechnet diesen Monat **ohne** ihn (auch mit einem von Hand eingetragenen Wert — der Monatsabschluss unterscheidet ihn nicht vom übernommenen Vorschlag); ab dem ersten vollen Monat gilt er ([Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif)).
- **Status im Blockkopf** (nur Wörter, keine Arbeitszahl): **● vollständig** — Strom und Wärme der Betriebsart sind gedeckt · **⊘ fehlt: Strom, Wärme** (oder nur eines davon) · **Σ aus Betriebsmodus abgeleitet** — kein eigener Stromzähler, aber ein Betriebsmodus-Sensor und ein Gesamtstromzähler: eedc teilt den Strom selbst auf · **passiv** — das Gerät kühlt passiv und hat keinen Kühlzähler. Gedeckt heißt: ein Feld hat einen Sensor (●) oder wird durch ein anderes gedeckt (Σ — etwa „Wärme gesamt", wenn die Heizwärme zugeordnet ist). Ein Block nur mit Leistung oder Temperatur hat keinen Status. Fährst du über den Status, nennt er die Felder dahinter.
- **Der Betriebsart-Zähler im Block Heizen** („Strom Heizbetrieb") hat Vorrang vor „Strom Heizen": misst er dasselbe, zählt eedc nur ihn. Wer Heizen und Warmwasser getrennt misst, lässt ihn leer — so steht es auch in seinem Hinweis. Sind beide belegt, meldet es der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#437-wärmepumpe).
- Am Feld **„Betriebsmodus"** (Wärmepumpe/Klimaanlage) steht, welche Werte eedc versteht — etwa `heat`/`heizen`, `cool`/`kuehlen`, `warmwasser`, `off`/`aus`, mit der Quelle **Inbound** zusätzlich die Zahlencodes `0`–`5` (sie gelten nur über MQTT) — mit einem Link auf die Werte-Tabelle im Handbuch [Wärme & Klima](HANDBUCH_WAERME_KLIMA.md#welchen-sensor-eedc-lesen-kann). Andere Werte zählen als unbestimmt; liefert dein Sensor so einen Wert, meldet es der Daten-Checker.

### 7.3 Was muss zugeordnet werden — und was nicht?

Nicht jedes Feld braucht eine Quelle. Die Fläche sagt dir bei jedem, woran du bist:

| Darstellung | Bedeutung | Was tun? |
|-------------|-----------|----------|
| roter `*` am Feldnamen | **Pflichtfeld** — ohne diesen Wert fehlt eine Kernauswertung | zuordnen, oder den Wert im Monatsabschluss manuell pflegen |
| roter `*` **und** roter, offener Hinweis | Pflichtfeld **ohne** Quelle, und auch kein Ersatzweg belegt | hier liegt echter Nachholbedarf — der aufgeklappte Hinweis sagt, welcher Sensortyp passt |
| „optional" in grau | schön zu haben, aber nichts hängt daran | leer lassen ist in Ordnung |
| grauer Erklärsatz statt „keine Quelle" | wird **an anderer Stelle** erfasst | nichts tun — die Angabe hier hätte keine Wirkung |

Der Zähler im Block-Kopf („2 Felder noch ohne Quelle") zählt **nur die offenen Pflichtfelder**. Steht dort nichts, ist die Zuordnung fertig — auch wenn einzelne Felder leer sind.

**Wann wird ein Feld „an anderer Stelle erfasst"?** Immer dann, wenn zwei Wege dasselbe abdecken und eedc einen davon als maßgeblich ansieht:

- **PV-Erzeugung und PV-Leistung:** anlagenweit (ein Sensor für alles), je PV-Modul oder beides. Bei der **Leistung (W)** gilt entweder–oder: sobald ein Modul einen eigenen Leistungssensor hat, nutzt das Live-Dashboard nur die Einzelwerte, die anlagenweite Leistung wird ignoriert. Bei der **Erzeugung (kWh)** wirken beide: ein Modul mit eigenem Zähler behält seinen Wert, der anlagenweite Zähler füllt die Lücken der Module ohne eigenen Wert (Gesamtzähler minus Summe der gemessenen, nach kWp verteilt) und dient, wenn alle selbst zählen, dem Vergleich mit ihnen (Wandlungsverluste, Absatz unten). Wer mehrere Strings getrennt auswerten will, ordnet je Modul zu; wer nur einen Gesamtzähler hat, nutzt das Modul-Feld ebenfalls (bei einem Modul ist beides gleichwertig).
- **Netz-Leistung:** entweder **ein** vorzeichenbehafteter Sensor unter „Netz kombiniert (±)" **oder** „Einspeisung (W)" und „Netzbezug (W)" getrennt. Der Kombi-Sensor wirkt nur, wenn die beiden getrennten Felder leer sind. Die **Zählerstände** „Einspeisung" und „Netzbezug" (kWh) sind davon unabhängig und neben jeder der beiden Formen richtig: Sind sie zugeordnet, kommen die Tagesmengen in *Cockpit → Live* (heute, gestern) aus ihnen — wie in *Cockpit → Tag* —, der Leistungssensor liefert die Momentanleistung und die Kurve im Tagesverlauf.
- **Heimladung des E-Autos:** hier gibt es kein „entweder–oder" mehr. „Heim: gesamt“ steht am E-Auto auch neben einer Wallbox und wirkt dort: ein Auto mit eigener Quelle trägt seine Heimladung, die Wallbox den Rest. Ausgenommen ist nur ein **Dienstwagen neben einer dienstlichen Wallbox** — dort ist die dienstliche Wallbox die Quelle, und die Fläche sagt es an den Feldern. **„Heim: PV“ und „Heim: Netz“** bekommen am privaten E-Auto keine neue Zuordnung mehr (den PV-Teil führt die Wallbox, „Ladung PV“); die Fläche zeigt sie nur, solange noch eine Zuordnung daran hängt, und bietet dort nur „Keine“ an – die bestehende Zuordnung zählt weiter, bis du sie löst, und der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#eauto_heim_pv_netz_zuordnung) nennt sie mit dem Weg. Der Dienstwagen behält beide Felder. Im Monatsabschluss und im CSV-Template fehlt „Heim: gesamt“ an einem privaten E-Auto ohne Heim-Wert und ohne Zähler daran, wenn eine private Wallbox, die in Betrieb ist, Lade-Daten trägt oder einen zugeordneten Zähler hat; hier auf der Zuordnungs-Fläche steht es weiter.

**Wandlungsverluste sehen — String-Zähler und Anlagenzähler zuordnen.** Die Zeile „Wandlungsverluste …" (*Cockpit → Monat* und *→ Jahr* unter „PV-Erzeugung", *Komponenten → PV-Anlage* im Block „Verlauf") erscheint nur, wenn eedc beide Seiten des Wechselrichters kennt: die **String-Zähler** (DC, vor dem Wechselrichter) — je PV-Modul das Feld „PV-Erzeugung" (beim Balkonkraftwerk „Erzeugung") mit dem kWh-Zähler dieses Strings — **und** den **Anlagenzähler** (AC, hinter dem Wechselrichter) — im Block der Anlage das Feld „PV-Erzeugung Zählerstand". Alle diese Sensoren brauchen in Home Assistant eine Langzeitstatistik (`state_class: total_increasing`). Der Anlagenzähler muss alles messen, was die Einzelzähler messen — auch ein Balkonkraftwerk, dessen Zähler du zugeordnet hast; was ihm fehlt, stünde sonst als Verlust da. Gezeigt wird die Differenz, wenn die Summe der Einzelzähler über dem Anlagenzähler liegt (Strings 630 kWh, Anlagenzähler 594 kWh ⇒ „Wandlungsverluste 36,0 kWh (5,7 %)"). **Hat ein String keinen eigenen Zähler, gibt es keine Zeile:** der Anlagenzähler füllt dann dessen Anteil auf (siehe „PV gesamt (kWh)" in [§7.6](#76-validierung--probleme-je-feld)), und die Summe kann nicht über ihm liegen. Zählen alle PV-Quellen selbst, zeigt die Fläche am Anlagenzähler einen blauen Hinweis ohne Knopf („Der Anlagenzähler dient hier dem Vergleich mit den String-Zählern (Wandlungsverluste) …") — er bleibt zugeordnet. **Was eedc damit rechnet:** Ersparnis, USt auf den Eigenverbrauch und CO₂ bewerten den Eigenverbrauch ohne die Wandlungsverluste (eine verlorene Kilowattstunde hättest du nie gekauft); Bilanz, Autarkie und Eigenverbrauchsquote tragen sie weiter. Abgezogen wird nur, was eedc sicher als Wechselrichterverlust weiß: **misst der Anlagenzähler das Balkonkraftwerk nicht, meldet der Daten-Checker es (Kategorie „PV – Messpunkt") und eedc zieht nichts ab**; ebenso bei einem DC-gekoppelten Speicher am Wechselrichter (eine nicht eingetragene Kopplung gilt dort als DC — trag sie am Speicher ein, wenn er AC-gekoppelt ist) und bei mehr als 10 % Differenz. **Volleinspeiser ohne Anlagenzähler:** ordne den AC-Ertragszähler deines Wechselrichters (Gesamtertrag nach dem Wechselrichter) als „PV gesamt (kWh)" zu, dann kennt eedc die Verluste — denselben Sensor zusätzlich als Einspeisung zuzuordnen ist nicht der Weg (das meldet die Prüfung zu Recht als Doppelzählung).

**Manche Felder gibt es hier gar nicht — sie werden ausschließlich von Hand erfasst.** Für sie existiert kein Sensor- und kein Topic-Weg; eine Zuordnung hätte keine Wirkung, würde aber eine Daten-Checker-Meldung auslösen. Sie stehen im Monatsabschluss, im CSV-Import und (wo sinnvoll) als errechneter Vorschlag zur Verfügung. Betroffen sind der **Ø Ladepreis** des Speichers (ct/kWh) und die BKW-eigenen Speicher-Felder *Ladung*/*Entladung*. Liegt heute noch eine Quelle auf so einem Feld, bleibt es sichtbar, damit du sie über **Keine** entfernen kannst.

> **„Ladung" beim Speicher ist die Gesamtmenge.** Das Feld heißt bei Speichern mit Netzladung ausdrücklich **„Ladung (gesamt, inkl. Netz)"** — **„Netzladung"** sagt nur, wie viel *davon* aus dem Netz kam, und ist kein zweiter Summand. Wer nur den PV-Ladezähler auf „Ladung" legt, verliert die Netzladung in der Gesamtmenge und zählt sie zugleich doppelt. Liefert dein Gerät PV- und Netzladung getrennt (z. B. Kostal Plenticore), addierst du beide in Home Assistant zu einem Helfer und ordnest diesen zu.

> **„Keine Quelle" ist kein Fehler.** Alle kWh-Felder lassen sich im Monatsabschluss auch von Hand erfassen — rot heißt „hier fehlt noch etwas", nicht „falsch".

**Jede Feld-Zeile** zeigt: Feldname (+ Einheit), die **aktive Zuordnung** — mit dem **Klarnamen** des Sensors neben der Entity-ID —, den zuletzt **empfangenen Wert** und rechts die Quellen-Wahl. Ein Info-Symbol blendet den Feld-Hinweis aus der Registry ein.

**Quellen-Wahl (Buttons):** Je Feld ist immer genau eine Quelle aktiv (gefüllter Button):

- **HA-Sensor**, **Gateway**, **Inbound** — erscheinen nur, wenn die zugehörige Verbindung besteht (ohne HA-Verbindung kein HA-Button; ohne MQTT-Broker keine Gateway-/Inbound-Buttons). Eine bestehende Zuordnung bleibt sichtbar, auch wenn die Verbindung gerade fehlt. Felder, deren Wert eedc aus MQTT nicht verarbeitet (Eigenverbrauch und Einspeisung als Aufteilung, auswärts geladene Energie, Geldbeträge), bieten kein **Gateway**/**Inbound** an — sie kommen über den Monatsabschluss, von Hand oder aus einem HA-Sensor. Am Feld **„Betriebsmodus"** gibt es **Inbound**, aber kein **Gateway**: Der Modus kommt als Wort oder Code über das eedc-eigene Topic (an den Zustandsfeldern der E-Mobilität reicht das Gateway seit der nächsten Version den Text weiter, [§7.10](#710-zustand-und-sitzung-e-mobilität)) ([Wärme & Klima, „Ohne Home Assistant: der Modus über MQTT"](HANDBUCH_WAERME_KLIMA.md#ohne-home-assistant-der-modus-über-mqtt)). Über Inbound zeigt die Wert-Spalte, was ankommt und wie eedc es versteht — etwa „Warmwasser (2)".
- **Keine** — der **einzige** Weg, eine Zuordnung wieder zu entfernen.

> **Ein Klick auf die aktive Quelle löscht sie nicht.** Er öffnet die Zuordnung — den Picker mit dem bereits hinterlegten Sensor als Vorauswahl. Bis v4.0.0 bedeutete derselbe Knopf zweierlei (bei inaktiver Quelle „auswählen", bei aktiver „Zuordnung verwerfen", ohne Rückfrage); wer nur nachsehen wollte, welcher Sensor hinterlegt ist, verlor ihn. Entfernt wird ausschließlich über **Keine**.

**Wert-Anzeige:** Ein zugeordnetes Feld ohne empfangenen Wert wird **amber** markiert (Zuordnung + Wert) — so ist ein Quellen-Ausfall sofort sichtbar. Ein grüner Wert bedeutet: Quelle liefert.

**Vorzeichen umkehren (⇅):** Bei signierten Leistungs-Feldern (W) gibt es ein ⇅-Symbol direkt am Wert. Manche Sensoren liefern z. B. Einspeisung als negativen Wert — der Schalter kehrt das Vorzeichen um. Er ist **quellen-unabhängig** (sitzt am Wert, gilt für jede Quelle); eedc rechnet intern immer mit positiven Werten. Der Schalter zeigt, was **tatsächlich wirkt** — auch eine Umkehr, die noch vor Version 4 gesetzt oder mit einem älteren Backup eingespielt wurde; Ausschalten hebt sie ganz auf.

> **Mobil:** Statt einer Tabelle erscheint pro Feld eine Karte (Feldname + Wert, darunter die Zuordnung, darunter die Quellen als Chip-Reihe).

### 7.4 Eine HA-Entity zuordnen (Picker)

Klick auf **HA-Sensor** öffnet einen Picker mit allen Entities der aktiven HA-Verbindung — durchsuchbar nach Entity-ID oder Name; jede Zeile zeigt Einheit und aktuellen State. Der Picker assistiert beim Wählen:

- **Einheiten-Warnung:** Passt die Sensor-Einheit nicht zur erwarteten Feld-Dimension (z. B. ein kWh-Zähler für ein W-Feld), erscheint ein amber Hinweis an der Zeile — Warnung, keine Sperre.
- **Filter „Nur passende Einheit" (Forum-Wunsch fridolin22):** eine Checkbox über der Liste blendet Sensoren mit abweichender Einheit aus und nennt deren Anzahl. **Standardmäßig aus** — wer keinen passenden Sensor besitzt, soll die vorhandenen sehen und daraus in Home Assistant einen Helfer bauen können. Sensoren **ohne** Einheitsangabe bleiben immer sichtbar.
- **Integrations-Vorschläge (Zuordnungs-Assistenz, #343):** Erkennt eedc eine bekannte Integration (Muster-Match auf die Entity-Liste), erscheint über der Suchliste ein Abschnitt „Vorschläge — Integration erkannt: …" mit den passenden Entities und einem Hinweis-Text, welcher Sensor der richtige ist. Die Vorschläge sind reine **Assistenz** — die Auswahl trifft immer du; die volle Suchliste bleibt sichtbar. Bekannte Fehlgriffe (z. B. ein Zähler, der erst am Session-Ende springt) werden als amber Warnhinweis in der Liste markiert.
- **Takt-Check bei kWh-Zählern:** Wählst du einen Energie-Zähler, prüft eedc einmalig dessen jüngsten Verlauf. Ein Zähler, der sich nur sprunghaft aktualisiert (z. B. erst am Ladeende), erzeugt in Tages-/Live-Kurven Nadeln — eedc warnt dann („Für Monatssummen ok") mit **„Trotzdem übernehmen"** oder „Anderen wählen". Ist HA nicht erreichbar oder gibt es keinen numerischen Verlauf, wird der Check stillschweigend übersprungen (keine Pseudo-Bestätigung).

> **Wissensbasis wächst kuratiert.** Die Integrations-Vorschläge starten bewusst klein (evcc mit belegten Feld-Mustern; go-eCharger/openWB/Keba/Zappi als Erkennung) und werden mit Tester-Wissen erweitert — nichts wird geraten.

### 7.5 Ein MQTT-Topic zuordnen

- **Gateway (Fremd-Topic):** Klick auf **Gateway** öffnet den Topic-Picker mit einer **Broker-Discovery** (`#`-Scan mit Suche) — du wählst ein vorhandenes Topic deines Geräts (Shelly, OpenDTU, Tasmota …), gibst bei JSON-Payloads den Pfad an und optional Faktor/Einheit. eedc übersetzt das auf sein Feld.
- **Inbound (Standard-Topic):** Klick auf **Inbound** setzt direkt das kanonische eedc-Topic (`eedc/{anlage}/…`), auf das du selbst aus deinem Smarthome (HA-Automation, Node-RED, ioBroker, FHEM, openHAB) publishst. Live-Topics speisen das Live-Dashboard, Energy-Topics (monoton steigende Zählerstände) den Monatsabschluss.

> **Topic-Drift:** Kommen in eedc Felder dazu oder wechseln Komponenten-IDs nach einem Re-Import, kann ein statischer Publisher gegen die erwarteten Topics driften. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) meldet das in der Kategorie MQTT-Topic-Abdeckung.

**Alle Topics auf einen Blick.** Wer seine Werte aus ioBroker, FHEM, evcc, Node-RED oder einem eigenen Skript schickt, braucht die Topics am Stück statt verstreut unter den einzelnen Feldern. Dafür gibt es am Ende der Datenquellen-Fläche den zugeklappten Block **„MQTT-Topics"**: er listet die Topics **deiner** Anlage — nach Gerät gruppiert, mit Feldname und Einheit — und hat je Zeile einen Kopier-Knopf sowie oben **„Alle kopieren"** für die ganze Liste.

Zwei Dinge dazu, die Zeit sparen:

- **Zuordnen musst du vorher nichts.** eedc holt auf diesen Topics nichts ab, es hört zu: Sobald auf einem Topic ein Wert ankommt, stellt sich das zugehörige Feld von selbst auf *MQTT-Inbound*. Ein Wert je Nachricht, als Zahl.
- **Der Namensteil hinter der Anlagennummer ist optional.** `eedc/1/live/…` wirkt genauso wie `eedc/1_Meine-Anlage/live/…` — praktisch, wenn du die Anlage später umbenennst. Ein eingerichteter Geräte-Connector nutzt intern denselben Weg und schreibt die kurze Form.

### 7.6 Validierung & Probleme je Feld

Zur Zuordnungszeit erkennbare Fehler zeigt eedc **direkt an der Feld-Zeile** — diagnostisch, nie blockierend (rot = Fehler, amber = Warnung):

- **Einheiten-Mismatch** — der zugeordnete HA-Sensor hat eine andere Dimension als das Feld (kWh-Sensor in W-Feld). Nur bei HA-Feldern prüfbar (MQTT-Topics tragen keine Einheit-Metadaten).
- **Kein `state_class` / keine Langzeitstatistik** — der HA-Sensor liefert für kWh-Felder still keine History (keine Zeitmaschine). Für reine Live-/Counter-Felder unproblematisch.
- **Aggregat-Redundanz** — ist eine Gesamt-Zuordnung wirkungslos, weil die Einzelwerte sie ersetzen, bietet ein amber Hinweis inline **„auf keine setzen"** an (kein automatischer Eingriff). Wann das gilt, hängt am Feld:
  - **PV gesamt (W)** und **Kombi-Netzsensor** — sobald **eine** Einzelkomponente zugeordnet ist. Das Live-Dashboard nutzt dann für die **Momentanleistung** ausschließlich die Einzelwerte. Die Tageswerte „PV heute/gestern“ kommen dagegen aus den kWh-Zählern und folgen seit 4.1.8 derselben Regel wie *Cockpit → Tag* (siehe *PV gesamt (kWh)* in der nächsten Zeile).
  - **PV gesamt (kWh)** — nie. Hat **jede** PV-Quelle (PV-Module und Balkonkraftwerke) einen eigenen kWh-Zähler, steht am Gesamtzähler stattdessen ein blauer Hinweis ohne Knopf: er dient dann dem Vergleich mit den String-Zählern (Wandlungsverluste) und füllt nur noch Zeiträume, in denen einer von ihnen keine Werte hat (bis 4.1.2 stand hier „Wirkungslos … auf keine setzen"). Fehlt einer Quelle der eigene Zähler, füllt der Gesamtzähler die Lücken der Module ohne eigenen Wert und ist damit die Quelle der Monatswerte; ihn dort abzuschalten würde die Anlagen-Erzeugung auf 0 setzen. Bei Teil-Abdeckung schweigt der Hinweis deshalb bewusst. Der Gesamtzähler steht dabei für **alle** PV-Quellen der Anlage (PV-Module und Balkonkraftwerke): Eine Quelle mit eigenem Wert gewinnt immer, der Gesamtzähler füllt nur, was die gemessenen Quellen nicht erklären (Gesamtzähler − ihre Summe, nie unter 0); der Rest geht nach kWp auf die Quellen ohne eigenen Wert — in Tag, Monat und seit 4.1.8 auch in *Cockpit → Live* („PV heute/gestern“; bis dahin zählte Live, sobald eine Quelle einen eigenen Zähler hatte, nur die Einzelzähler und ließ den Anteil der Quellen ohne Zähler weg). **Misst dein Gesamtzähler nur den Wechselrichter** (und ein Balkonkraftwerk mit eigenem Zähler speist daneben ein), gehört er nicht in *PV gesamt (kWh)*, sondern als Erzeugungszähler an das PV-Modul — sonst fehlt die Erzeugung des Balkonkraftwerks in PV gesamt; der Daten-Checker weist auf diese Zuordnung hin ([Daten-Checker §4.8d](HANDBUCH_DATEN_CHECKER.md#48d-pv--messpunkt)). Hat jede Quelle einen eigenen Wert, nennen der laufende und der abgeschlossene Monat dieselbe Zahl. Fehlt nur Modulen der Wert, gilt das nur, wenn der Gesamtwert gespeichert ist. Ist der Gesamtwert des Monats **gespeichert** (von Hand eingetragen, mit „Aus HA laden" übernommen, über den Statistik-Import oder über einen Portal- oder Datei-Import), gehört auch ein **Balkonkraftwerk ohne eigenen Wert** zu diesen Quellen: Es bekommt seinen kWp-Anteil am Rest (Beispiel: Strings 550 + 380 kWh, Gesamtwert 1000 kWh, Balkonkraftwerk ohne Wert ⇒ 1000 kWh, davon 70 kWh für das Balkonkraftwerk). **Kommt der Gesamtzähler aus Home Assistant,** speichert ihn der Monatsabschluss mit „Aus HA laden": Er steht dort in einer eigenen Zeile, die du mit dem Speichern bestätigst ([§5.1](#51-monatsdaten--monatsabschluss)); danach nennen der Monat vor und nach dem Abschluss dieselbe Zahl (im Beispiel 1000 kWh — auch wenn ein String keinen eigenen Sensor hat oder nur das Balkonkraftwerk einen eigenen Zähler). Der **Statistik-Import** speichert ihn genauso ([§6.4](#64-statistik-import)); bis 4.1.2 verteilte er ihn nur auf die Module ohne eigenen Wert, und ein Balkonkraftwerk ohne eigenen Wert bekam keinen Anteil (im Beispiel 930 statt 1000 kWh). „Monat einfügen" und das Bearbeiten ohne „Aus HA laden" schlagen ihn nicht vor.

    **Tag, laufender Monat, Lücken:** Am **Tag** behält eine Quelle mit eigenem Zähler ihren gemessenen Tageswert, auch wenn der Gesamtzähler den Tag trägt — nur die Quellen ohne eigenen Zähler teilen den Rest nach kWp (im Beispiel Gesamtzähler 21 kWh, Balkonkraftwerk-Zähler 3 kWh, Strings ohne Zähler: Balkonkraftwerk 3,0, Strings 10,8 und 7,2 kWh). Fehlen einem Zähler tagsüber Werte, bekommt die Quelle für diesen Tag ebenfalls ihren Anteil. Bereits gespeicherte Tage ändern sich erst, wenn du sie neu berechnen lässt (*Einstellungen → Daten → Energieprofil-Pflege*). **Im laufenden Monat** zählt der Gesamtzähler aus Home Assistant genauso wie nach einem Abschluss mit „Aus HA laden" oder über den Statistik-Import. **Hat ein Modul keinen Wert und gibt es keinen Gesamtwert,** zeigt der Monat die Werte der übrigen Quellen und sagt, dass es eine Teilsumme ist; der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) nennt den Monat („PV-Erzeugung unvollständig"). **Ein Balkonkraftwerk mit eigenen PV-Modulen** gibt seine Erzeugung im Monat an die Module ab — vor und nach dem Abschluss; seine eigene Zeile bleibt dann leer. **Der kWp-Anteil eines Balkonkraftwerks ohne eigenen Zähler ist keine zweite Quelle:** An den Tagen bekommt es einen Anteil am Gesamtzähler; tragen die Module im Monat gespeicherte Werte, zählt für das Balkonkraftwerk nur, was der Gesamtzähler darüber hinaus gezählt hat (im Beispiel Gesamtzähler 540 kWh, gespeicherte Module 360 + 180 kWh ⇒ Balkonkraftwerk 0 kWh, in jeder Sicht 540 kWh).
- **Sensor-Doppelmapping** — dieselbe HA-Entity in zwei Feldern → Doppelzählungs-Gefahr; beide betroffenen Felder werden benannt. Nicht gemeldet wird derselbe Leistungssensor an Wallbox und E-Auto (Ladeleistung): diesen Fall zählt eedc einmal, an der Wallbox.

Die datenbasierten (rückblickenden) Prüfungen — Über-Erfassung, Datenquellen-Drift, Vorzeichen-Historie — bleiben im [Daten-Checker](HANDBUCH_DATEN_CHECKER.md).

### 7.7 Eine geänderte Zuordnung gilt ab jetzt — nicht rückwirkend

Ordnest du einem Feld eine andere Quelle zu (oder kehrst ein Vorzeichen um), gilt das **ab diesem Moment**. Deine bereits gespeicherten Tages- und Stundenwerte bleiben, wie sie gerechnet wurden: sie tragen die Zuordnung, die zum Zeitpunkt ihrer Berechnung galt. Das betrifft **jede** Art von Zuordnung — Zähler, Leistung, Ladestand und Strompreis fließen alle in die gespeicherten Tageswerte ein.

Praktisch heißt das: Wer eine neue Komponente ergänzt (zweiter Wechselrichter, weitere Module, ein Speicher), findet sie in Live und ab dem laufenden Tag überall wieder — in der Vergangenheit nur, soweit Home Assistant für ihren Sensor Statistik führt (siehe den nächsten Absatz).

**Der Maßstab ist Home Assistant — ein Sensor je Feld.** Für ein Feld mit einem Sensor aus Home Assistant zeigt eedc, was Home Assistant für diesen Sensor führt — Stunde für Stunde, ab der ersten Stunde seiner Statistik, **auch für die Zeit vor dem Tag, an dem du ihn zugeordnet hast**. Werte aus der Zeit davor (eines früheren Sensors, über MQTT oder aus eedcs eigenen Zählerständen) behält eedc nur, wenn du beim Wechsel „Bisherige Werte bleiben“ wählst; sie gleicht eedc dann nicht mehr mit Home Assistant ab. Beispiel: Die Statistik des neuen Wallbox-Zählers beginnt in Home Assistant einige Tage, bevor du ihn in eedc zuordnest — ab ihrer ersten Stunde zeigt eedc für die Wallbox die Werte des neuen Zählers, davor die behaltenen des alten. Der erste Tag einer Wallbox kann um die erste Stunde niedriger sein als in Home Assistant (siehe [§7.7c](#77c-was-passiert-wenn)). Wo Home Assistant für eine Zeit nichts führt, zeigt eedc „—“; wo ein Tag in Home Assistant nicht vollständig ist, ist er es in eedc auch. eedc schätzt, verteilt und überbrückt nichts. Bei MQTT bildet eedc die Stundenmengen aus den gemeldeten Zählerständen nach derselben Regel wie Home Assistant. Wie eedc rechnet, steht in der [Berechnungs-Referenz](BERECHNUNGEN.md#beginn-einer-statistik-und-löschen-so-rechnet-eedc-so-rechnet-home-assistant).

#### 7.7a Die Frage beim Wechsel: zwei Antworten

Wechselst du die Quelle eines Zählerfelds, das schon eigene Werte hat — anderer HA-Sensor, anderes Gateway-Topic oder anderer Faktor, Gateway statt Inbound —, öffnet sich **vor dem Speichern** der Dialog **„Was soll mit den bisherigen Werten geschehen?"**. Er nennt, seit wann das Feld eigene Werte hat, und — wo bekannt — den letzten Zählerstand der bisherigen und den Zählerstand der neuen Quelle.

**Ist die neue Quelle ein Sensor aus Home Assistant**, steht darüber, seit wann Home Assistant für ihn Statistik führt („Home Assistant führt für … Statistik seit TT.MM.JJJJ HH:MM Uhr. Ab dann übernimmt eedc seine Werte — auch für die Zeit vor diesem Wechsel.“) und welchen Zeitraum die bisherigen Werte davor abdecken. Diesen Zeitpunkt bestimmt Home Assistant; wählen lässt er sich nicht. Die zwei Antworten:

- **„Bisherige Werte bleiben — ab TT.MM.JJJJ HH:MM Uhr zählt der neue Sensor"** — die Werte vor diesem Zeitpunkt bleiben, wie sie sind; ab dann gelten die Werte des neuen Sensors. Was die bisherige Quelle ab dann gezählt hat, behält eedc nicht — brauchst du beide, fasse sie in Home Assistant mit einem Template-Helfer zusammen und ordne ihn zu. Die behaltenen Werte gleicht eedc nicht mehr mit Home Assistant ab: eine spätere Berichtigung der bisherigen Quelle kommt in eedc nicht an, und fehlende Stunden davor füllt eedc nicht mehr. Die Tage ab dem Zeitpunkt, an denen sich dadurch Werte ändern, bildet eedc im Hintergrund neu (Wetter und Börsenpreis bleiben).
- **„Daten vor der Änderung löschen — das Feld beginnt mit dem neuen Sensor neu"** — die Daten **dieses Felds** aus der Zeit vor der Änderung werden gelöscht; danach verhält sich das Feld, als wäre der neue Sensor von Anfang an zugeordnet. Mit ihnen verschwindet, was eedc aus ihnen gebildet hat (Ladeblöcke eines E-Autos, PV-, Netz- und Speicheranteil der Heimladung, Überschuss und Defizit eines abgeschlossenen Monats): eedc bildet im Hintergrund jeden Tag neu, an dem das Feld Werte hatte. Deine Einträge im Monatsabschluss bleiben; soll ein Monat zur neuen Quelle passen, änderst oder leerst du das Feld unter *Einstellungen → Daten → Monatsdaten* — ein geleertes Feld löscht den gespeicherten Wert.

Sonderfälle bei einem Sensor aus Home Assistant:
- **Keine eigenen Werte vor dem Beginn seiner Statistik:** der Dialog fragt nicht, sondern heißt **„Sensor übernehmen?"** und bittet nur um Bestätigung — die Werte des Sensors gelten dann für die ganze Zeit.
- **Home Assistant führt für den Sensor noch keine Statistik** (etwa gleich nach dem Anlegen): „Bisherige Werte bleiben“ geht erst, sobald Home Assistant die erste volle Stunde führt; bis dahin zählt die bisherige Quelle weiter. „Daten vor der Änderung löschen“ geht schon.
- **Home Assistant ist gerade nicht erreichbar:** bei „Bisherige Werte bleiben“ übernimmt eedc die Werte des Sensors, sobald Home Assistant wieder erreichbar ist; es prüft das jede Stunde von selbst.

**Ist die neue Quelle MQTT** (oder zwischen Home Assistant und MQTT), bleibt es wie bisher: „Bisherige Werte bleiben — der neue Sensor setzt fort (Zähler oder Gerät getauscht, anderer Sensor für dasselbe Gerät)“ behält die Werte bis zum Wechsel, danach zählt die neue Quelle; der Unterschied zwischen altem und neuem Zählerstand zählt nie als Menge.

**Beim Wechsel auf „Keine"** heißen die Antworten „Bisherige Werte bleiben — danach zählt das Feld 0“ und „Daten vor der Änderung löschen — das Feld hat danach keine Werte mehr“. Mit „bleiben“ zählt das Feld ab dem Wechsel 0 in jeder Summe (Eigenverbrauch, Autarkie, Kosten); die gespeicherten Werte danach verschwinden sofort aus der Anzeige. Erzeugt das Gerät weiter oder zählt beim Speicher die Gegenrichtung weiter, nennt es der Daten-Checker („… steht seit … auf „Keine“, … zählt aber weiter“). Was bei einer Wallbox auf „Keine“ gilt, steht in [Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox).

Unter **„Was danach geschieht"** steht, bevor etwas geändert wird, was eedc mit deiner Antwort tut, samt den gespeicherten Monaten ab dem Zeitpunkt. **„Abbrechen"** lässt die bisherige Zuordnung unverändert. Nicht gefragt wird bei einem Feld ohne eigene Werte (etwa der ersten Zuordnung) und bei der Rückkehr zur letzten Quelle mit Werten (Sensor A → „Keine" → wieder A). Ordnest du einem Feld ohne eigene Werte einen Sensor aus Home Assistant zu, bildet eedc die Tage, die es schon führt, ab der ersten Stunde seiner Statistik im Hintergrund neu (im Protokoll „n Tage neu gebildet“). Dieselbe Frage stellt **„Preset anwenden …"** — eine Zeile je Feld. Die **Energie-Dashboard-Vorschläge** im Einrichtungsassistenten übernehmen ein Feld mit eigenen Werten nicht, sondern nennen es; seine Quelle wechselst du hier am Feld. Was in welchem Fall geschieht, steht in [§7.7c](#77c-was-passiert-wenn).

**Fortschritt und Protokoll.** Bildet eedc nach deiner Antwort Tage neu, zeigt die Fläche oben den Fortschritt („Tage werden im Hintergrund neu gebildet: … von …“, am Ende etwa „Daten vor der Änderung gelöscht, 3 Tage neu gebildet.“); konnte ein Tag nicht neu gebildet werden, nennt der Satz ihre Zahl („1 Tag konnte nicht neu gebildet werden.“). Die Antwort steht danach im Aktivitätsprotokoll (*Einstellungen → System → Protokolle*, Reiter „Aktivitäten“): „… : bisherige Werte bleiben“ bzw. „… : Daten vor der Änderung gelöscht (… Stundenwerte, … Zählerstände; … Tage werden neu gebildet)“. Teilt sich das gelöschte Feld einen Tageswert mit einem anderen Feld desselben Geräts (etwa Netz- und PV-Ladung eines E-Autos), bleibt der Wert des anderen Felds stehen; eedc bildet solche Tage danach neu, wenn sich dabei kein anderer Wert ändert, und nennt das Ergebnis im Fortschritt und im Protokoll („Gemeinsame Tageswerte neu gebildet: …“).

**Nach dem Update auf 4.3.3** gilt die Regel auch für Felder, deren Quelle du früher gewechselt hast: eedc übernimmt für sie einmal im Hintergrund die Werte des zugeordneten Sensors ab dem Beginn seiner Statistik, die Werte davor bleiben. Vorher sichert es die ersetzten Werte als ZIP-Datei im Datenverzeichnis von eedc (Ordner `sicherung-sensoruebernahme`, Teil jeder Sicherung von Home Assistant). Im Aktivitätsprotokoll steht „Update: Werte der zugeordneten Sensoren werden übernommen“, je Feld danach „Update: Werte des zugeordneten Sensors übernommen“; welche Felder es sind, nennt der Daten-Checker unter „Quelle gewechselt“ ([Daten-Checker §4.8n](HANDBUCH_DATEN_CHECKER.md#48n-zaehlerstaende--behaltene-werte)). Zwei weitere Läufe im Hintergrund zeigt die Fläche oben nicht, nur das Protokoll: „Stände der Frühjahrsnacht werden neu gelesen“ (einmal nach dem Update) und „n Tage neu gebildet“ (nach dem Lauf, mit den Tagen, die eedc nicht bilden konnte), wenn ein neu angelegtes Gerät mit einem Anschaffungsdatum in der Vergangenheit abgeschlossene Tage leer gemacht hatte.

**Den bisherigen Sensor kannst du in Home Assistant löschen:** eedc rechnet ab dem Zeitpunkt nur noch mit dem neuen Sensor, die behaltenen Werte davor liegen in eedc.

#### 7.7b Zähler getauscht (gleiche Quelle)

Neben dem Wert eines Zählerfelds steht das Symbol **„Zähler getauscht (gleiche Quelle)"** — für den Fall, dass die Quelle dieselbe bleibt, der Zähler dahinter aber neu ist. Du gibst **„Getauscht am"** an; was eedc dann tut, hängt an der Quelle, die zu dieser Zeit galt:

- **Ein Zähler aus Home Assistant:** eedc übernimmt seine Summe so, wie Home Assistant sie führt, und trägt selbst nichts ein. Einen Sprung beim Tausch berichtigst du in Home Assistant: unter Einstellungen → Werkzeuge → Statistik (in älteren Home-Assistant-Versionen: Entwicklerwerkzeuge → Statistik) den Sensor suchen, beim Symbol „Summe anpassen" unter „Zeitpunkt auswählen" die Zeit des Tauschs wählen, bei „Neuer Wert" die echte Menge eintragen und „Anpassen" drücken. eedc übernimmt die berichtigte Statistik beim nächtlichen Abgleich um 02:45 — sofort mit **„Gespeicherte Stundenwerte jetzt abgleichen"** in der Reparatur-Werkbank oder mit **„Aus Home Assistant neu übernehmen"** am Befund im Daten-Checker. Springt der Stand deutlich, nennt der Daten-Checker die Stunde ([Daten-Checker §4.8h](HANDBUCH_DATEN_CHECKER.md#48h-zaehlerstaende--zaehlerstand-springt)).
- **Ein Zählerstand aus Home Assistant** (Gas, Wasser, Öl): eedc rechnet mit dem Stand, den der Sensor anzeigt; „Summe anpassen" ändert in Home Assistant nur die Summe und wirkt hier nicht. eedc trägt nichts ein und nennt zwei Wege: in Home Assistant für den neuen Zähler einen eigenen Sensor oder Helfer anlegen, ihn dem Feld zuordnen und **„Bisherige Werte bleiben"** wählen; oder den neuen Zähler als eigenes Gerät anlegen und am alten ein Stilllegungsdatum setzen ([§3.4a](#34a-verbrauchszähler-für-gas-öl-und-wasser-377)).
- **Ein Zähler über MQTT:** du entscheidest, ob an einer Zeit ein Tausch eingetragen wird. Der Dialog zeigt den Zählerstand vor und nach der gewählten Zeit und die Menge, die nach dem Eintrag nicht zählt, und sagt, ob er dort einen Sprung sieht („Einen Sprung sieht eedc an dieser Zeit nicht.“ bzw. „Ob das ein Tausch ist oder eine gezählte Menge, erkennt eedc nicht.“). Wechselt der Stand in der Stunde eindeutig die Höhe, setzt eedc den Eintrag dorthin; sonst an den nächsten anderen Zählerstand nach der gewählten Zeit (der Dialog nennt beide Zeiten). Hat der neue Zähler noch nichts gemeldet, trägt eedc noch nichts ein und sagt es. Nach dem Eintrag zählt die Stunde des Tauschs, was der alte Zähler bis zu seinem letzten und der neue ab seinem ersten Stand gezählt hat; ist die Stunde schon gespeichert, nennt der Dialog, was sie danach statt bisher zählt. Je Stunde und Feld geht ein Eintrag („Dieser Tausch ist schon eingetragen.“). Gespeicherte Zählerstände reichen 31 Tage zurück; für einen älteren Tausch zählt die Stunde des Tauschs keinen Zuwachs. Der Knopf **„Zähler getauscht“** am Befund „Zählerstand springt (MQTT)“ ([Daten-Checker §4.8k](HANDBUCH_DATEN_CHECKER.md#48k-zaehlerstaende--zaehlerstand-springt-mqtt)) öffnet diesen Dialog mit der Zeit des Sprungs.
- **Ein Feld ohne Zählerstände über MQTT und ohne Statistik aus Home Assistant:** **„Eintragen"** trägt den Tausch ein: der Unterschied zwischen altem und neuem Zählerstand zählt nicht als Menge, und die Stunde des Tauschs zählt keinen Zuwachs — ist sie schon gespeichert, nennt eedc, was sie bisher zählt.
- **Für alle Wege:** ein Eintrag lässt sich nicht zurücknehmen, der Dialog sagt es vorher; er steht danach im Aktivitätsprotokoll („… : bisherige Werte bleiben, Tausch am …“). „Getauscht am“ kann nicht in der Zukunft liegen, und ein Feld ohne Quelle sagt „Dieses Feld hat keine Quelle — ordne zuerst eine zu.“ Liegt der Tausch vor dem heutigen Tag und hat eedc für jenen Tag schon einen festen Tageswert dieses Felds gespeichert, nennt der Dialog Tag und Wert: er bleibt, wie er ist. Vor dem ersten eigenen Wert des Felds und in einer Zeit, deren Werte gelöscht oder verworfen sind, gibt es keinen Tausch einzutragen — eedc trägt nichts ein und sagt es.

#### 7.7c Was passiert, wenn …

Je Fall: was eedc danach zeigt · was Home Assistant zeigt · was du tun kannst.

**… du die Quelle wechselst und „Bisherige Werte bleiben" wählst**
- *eedc:* **Auf einen Sensor aus Home Assistant:** ab der ersten Stunde seiner Statistik gelten die Werte des neuen Sensors — die Stunde zählt ihren Zuwachs ab dem Stand 0, ein Zählerstand (Gas, Wasser, Öl) zählt dort keinen Zuwachs; davor bleiben die bisherigen Werte. Wann das ist, nennt der Dialog; wählen lässt es sich nicht. eedc liest dafür die Werte ab dieser Stunde aus Home Assistant und bildet die Tage, an denen sich dadurch ein Wert ändert, im Hintergrund neu (Wetter und Börsenpreis bleiben); die Fläche oben zeigt den Fortschritt. Den Tag dieser ersten Stunde und die Tage davor vergleicht der Daten-Checker für dieses Feld nicht mit Home Assistant; er nennt das Feld unter „Quelle gewechselt“. Hat ein Tag mit behaltenen Werten für dieses Feld weder Stundenwerte noch Zählerstände, bildet eedc ihn nicht neu (Zeile „… wird nicht neu gebildet“). **Zwischen zwei MQTT-Quellen** (anderes Gateway-Topic, Gateway statt Inbound) bleiben die bisherigen Werte; die Stunde des Wechsels zählt, was die bisherige Quelle bis zu ihrem letzten und die neue ab ihrem ersten Zählerstand gemeldet hat. **Zwischen einem Sensor aus Home Assistant und MQTT** zählt die Stunde des Wechsels keinen Zuwachs, wo eedc aus den gespeicherten Zählerständen rechnet.
- *Home Assistant:* führt für jeden Sensor seine eigene Statistik; eedc nimmt ab dem Zeitpunkt die des neuen. Eine spätere Berichtigung des bisherigen Sensors in Home Assistant übernimmt eedc nicht. MQTT-Werte führt Home Assistant nicht.
- *Du kannst:* nichts weiter tun. Gespeicherte Monatswerte bleiben (Fall „Monatswerte“ unten).

**… du „Daten vor der Änderung löschen" wählst**
- *eedc:* gelöscht werden nur die Daten **dieses Felds** aus der Zeit vor der Änderung — Stunden- und Tageswerte und Zählerstände, auch in Monaten mit Monatsabschluss; jedes andere Feld bleibt — an den Tagen, die eedc danach neu bildet, ändert sich an ihm nur, was dort auch „Tag neu aggregieren“ ändern würde. Danach übernimmt eedc für das Feld, was Home Assistant für den neuen Sensor führt — auch für die Zeit vor der Änderung, wenn seine Statistik weiter zurückreicht —, und bildet die betroffenen Tage im Hintergrund neu. Für die Zeit davor zeigt das Feld „—“. Bei einer MQTT-Quelle zählt eedc ab dem ersten Zählerstand, den es von ihr speichert (die Minuten bis zur nächsten vollen Stunde nach dem Wechsel zählen nicht — wie bei jeder neuen MQTT-Zuordnung). Der Daten-Checker nennt danach je Feld, was gilt ([Daten-Checker §4.8l](HANDBUCH_DATEN_CHECKER.md#48l-zaehlerstaende--daten-vor-der-aenderung-geloescht)).
- *Home Assistant:* unverändert — eedc löscht nur in eedc. Den bisherigen und den neuen Sensor führt Home Assistant weiter.
- *Du kannst:* gespeicherte Monatswerte angleichen (Fall „Monatswerte“ unten). Das Löschen lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher (Knopf „Vorher Vollbackup herunterladen“ im Dialog).

**… Home Assistant den neuen Sensor erst ab einer Stunde mitten am Tag führt (der erste Tag seiner Statistik)**
- *eedc:* zeigt für dieses Feld an diesem Tag, was Home Assistant liefert: die Stunden ab der ersten Stunde der Statistik, gezählt ab dem Stand 0 wie in Home Assistant. Die Stunden davor fehlen — der Tag ist für dieses Feld nicht vollständig, und eedc ergänzt nichts. Monat und Jahr zählen diesen Tag genauso. Nach „Daten vor der Änderung löschen" sagt es die Auskunft im Daten-Checker: „Der … ist für dieses Feld deshalb nicht vollständig: eedc zählt ihn, wie Home Assistant, erst ab … Uhr.“ Bei einer ersten Zuordnung ohne „löschen“ gibt es diese Auskunft nicht; es gilt dasselbe. Das gilt auch für eine Wallbox: seit Version 4.3.3 zählt eedc am ersten Tag ihrer Statistik auch die erste Stunde, wie Home Assistant (bis 4.3.2 fehlte sie dort). **Daten-Checker an diesem Tag:** „Abweichung zu Home Assistant an einem Tag (PV)“ kann den Tag nennen, obwohl eedc und Home Assistant dieselbe Zahl zeigen — der Vergleichswert dieser Prüfung reicht an diesem Tag nur bis 23 Uhr; das trifft nur eine PV, die zwischen 23 und 24 Uhr erzeugt. Dann ist nichts zu tun; „Aus Home Assistant neu übernehmen“ ändert daran nichts. Die Prüfung sieht nur die letzten 90 Tage an. Geräte (Wallbox, E-Auto, Wärmepumpe, Sonstiges) vergleicht „Ein Gerät weicht an Tagen von Home Assistant ab“ an Tagen aus den gespeicherten Stundenwerten aus Home Assistant am Kalendertag von Home Assistant, sonst im selben Fenster wie eedc — in beiden Fällen nennt der Befund einen solchen Tag nicht.
- *Home Assistant:* dieselbe Zahl — seine Statistik beginnt in dieser Stunde.
- *Du kannst:* nichts tun; die Zahl ist die von Home Assistant. Kennst du die Menge des ganzen Monats aus einer anderen Quelle (etwa der Abrechnung), trägst du sie im Monatsabschluss ein.

**… du einem Feld zum ersten Mal einen Sensor zuordnest, dessen Statistik später beginnt als die der übrigen Felder**
- *eedc:* vor dem Beginn seiner Statistik (bei MQTT: vor seinem ersten Zählerstand) hat das neue Feld keinen Wert («—»; in Summen zählt es nicht mit), alle anderen Felder zeigen ihre Zahlen weiter — auch gleich nach der Zuordnung, bevor der nächste Stundenlauf die Geschichte des Sensors geholt hat. Ab der ersten Stunde seiner Statistik zählt es wie oben. Liegt an einem Tag jedes Feld vor seinem Beginn, kommt der Tag wie bisher aus den gespeicherten Werten.
- *Home Assistant:* zeigt den Sensor vor dem Beginn seiner Statistik ebenso nicht, die übrigen unverändert.
- *Du kannst:* nichts tun. Kennst du die Menge für die Zeit davor aus einer anderen Quelle, trägst du sie im Monatsabschluss ein.

**… ein Feld über MQTT kommt und die übrigen aus Home Assistant**
- *eedc:* liest an Tagen mit Stundenwerten jedes Feld aus seiner Quelle — das MQTT-Feld aus seinen Zählerständen, die übrigen aus Home Assistant. Der Tag, an dem die MQTT-Quelle beginnt, zählt ab ihrem ersten gespeicherten Zählerstand. An Tagen ohne Stundenwerte (Tageswerte aus den gespeicherten Werten) gilt dasselbe, sobald eedc den Tag bildet: das MQTT-Feld aus seinen gespeicherten Zählerständen, die übrigen aus Home Assistant; hat das MQTT-Feld an diesem Tag keinen Zählerstand (oder keinen Stand davor), zeigt es „—“; liegt sein letzter Stand davor an einem früheren Tag, zählt die Menge seither an diesem Tag (wie Home Assistant). Ein Tag, den eedc vor dieser Version gespeichert hat, bleibt, wie er ist, bis er neu gebildet wird (Reparatur-Werkbank „Tag neu aggregieren“).
- *Home Assistant:* führt MQTT-Werte nicht.
- *Du kannst:* nichts weiter tun.

**… für Monate schon ein Monatswert gespeichert ist (Monatsabschluss, von Hand, Import)**
- *eedc:* eingetragene Monatswerte bleiben bei beiden Antworten, wie sie sind; was eedc aus den Tagen bildet (Überschuss, Defizit, Vollzyklen, Performance Ratio, Spitzen-Netzbezug), bildet es aus den neuen Tagen neu. Ein abgeschlossener Monat zeigt den gespeicherten Wert. Der Dialog nennt die Monate unter „Was danach geschieht“. Nach „Bisherige Werte bleiben“ nennt der Daten-Checker einen Monat, dessen gespeicherter Wert um mindestens 1 kWh von den Stundenwerten abweicht ([Daten-Checker §4.8j](HANDBUCH_DATEN_CHECKER.md#48j-zaehlerstaende--gespeicherter-monatswert-passt-nicht-mehr)).
- *Home Assistant:* führt die Monate des Sensors in seiner Statistik; für einen Monat, den es nur teilweise führt, nur diesen Teil.
- *Du kannst:* unter Einstellungen → „Daten“ → „Monatsdaten“ am Monat den Stift wählen und den Wert überschreiben, oder den Monat dort mit **„Aus HA laden“** aus Home Assistant holen. Bei einem Zählerstand (Gas, Wasser, Öl) sagt der Monatsabschluss am Vorschlag „Zählerstand“, wenn im Monat ein Wechsel eingetragen ist: der Vorschlag ist der letzte gespeicherte Stand des Monats — nach dem Wechsel der des neuen Zählers; prüfe ihn gegen deine Ablesung. Führt Home Assistant den neuen Sensor nur für einen Teil des Monats, schlägt „Aus HA laden“ nur diesen Teil vor. Der Statistik-Import ([§6.4](#64-statistik-import)) überschreibt einen Wert, den du im Monatsabschluss gespeichert hast, nicht — er ist hier nicht der Weg.

**… Home Assistant beim Löschen nicht erreichbar ist**
- *eedc:* löscht trotzdem. Die Geschichte des neuen Sensors holt eedc, sobald Home Assistant erreichbar ist — es versucht es jede Stunde und nach jedem Start von selbst. Bis dahin zeigt die Fläche oben: „Das Füllen aus Home Assistant steht noch aus …“; danach sind die Zahlen dieselben wie bei einem Löschen mit erreichbarem Home Assistant.
- *Home Assistant:* unverändert.
- *Du kannst:* warten, bis die Meldung verschwindet; oder die Verbindung prüfen ([§6](#6-integration)).

**… du wissen willst, ab wann der Wechsel wirkt**
- *eedc:* die neue Zuordnung gilt sofort für Live und für alle neuen Werte. Stundenwerte schreibt eedc einmal je Stunde, fünf Minuten nach der vollen Stunde (der Stundenlauf); der laufende Tag wird alle 15 Minuten neu gebildet. Nach „Daten vor der Änderung löschen“ löscht eedc sofort und liest dann, was Home Assistant für den neuen Sensor führt. Nach „Bisherige Werte bleiben“ zwischen zwei Sensoren aus Home Assistant rechnet eedc den Wechsel sofort, wenn Home Assistant den neuen Sensor schon mit Stundenwerten führt; sonst (etwa bei einem Wechsel in der Stunde des Tauschs) mit dem nächsten Stundenlauf, der das kann. Bis dahin nennt die Fläche oben den Grund („Home Assistant führt für … noch keine Stundenwerte …“), und die Werte dieses Felds ab dem Wechsel — auch „Aus HA laden“ für diesen Monat — können unvollständig sein. Bei MQTT zählt die neue Quelle ab ihrem ersten gespeicherten Zählerstand.
- *Home Assistant:* führt eine Stunde in seiner Langzeitstatistik erst, wenn sie vorbei ist; eedc liest sie fünf Minuten danach.
- *Du kannst:* einen Monat erst nach dem nächsten Stundenlauf mit „Aus HA laden“ holen bzw. abschließen.

**… bei MQTT der Zähler getauscht wurde, die Quelle aber bleibt**
- *eedc:* zählt den Sprung des Zählerstands als Menge der Stunde, bis du den Tausch einträgst. Der Daten-Checker nennt die Stunde unter „Zählerstand springt (MQTT)“ mit dem Knopf **„Zähler getauscht“** — er zeigt nur, entscheiden tust du ([§7.7b](#77b-zähler-getauscht-gleiche-quelle)). Die Live-Anzeige rechnet direkt aus den Zählerständen: sie zeigt den Sprung am Tag des Tauschs unter „heute“ und am Tag danach unter „gestern“ weiter; Tag, Monat und Jahr zählen ihn nach dem Eintrag nicht.
- *Home Assistant:* führt MQTT-Werte nicht.
- *Du kannst:* den Tausch mit „Zähler getauscht“ eintragen. Das gilt auch für PV- und Einspeise-Felder: der Sprung steht dort bis zum Eintrag in Tag und Monat, der Befund nennt ihn (gemessen: Sprung um 2 000 kWh, Tag 2 014,4 kWh, nach dem Eintrag 14,35). **Grenze:** an einem Tag, den eedc aus seinen eigenen Stunden- und Tageswerten liest (ein Tag ohne gespeicherte Stundenwerte aus Home Assistant, etwa der erste Tag eines Felds), zählt eedc an PV und Einspeisung die Stunde des Sprungs weiter nicht — auch ihre echte Menge nicht (dort greift die Plausibilitätsgrenze; gemessen: der Tag 13,2 kWh, die Stunde des Sprungs zählt 0; nach dem Eintrag 13,75); eine Stunde, die eedc vor dieser Version so gespeichert hat, bleibt so und hat keinen Befund.

**… du nach „Bisherige Werte bleiben“ die behaltenen Werte doch loswerden willst**
- *eedc:* die Operation **„Werte vor dem Sensorbeginn verwerfen"** in der Reparatur-Werkbank ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)) löscht die behaltenen Werte dieses Felds wie „Daten vor der Änderung löschen“ im Dialog (die Vorschau nennt das „Behaltene Werte löschen“); danach gilt der zugeordnete Sensor, und führt Home Assistant für ihn ältere Statistik, übernimmt eedc sie im Hintergrund. Der Daten-Checker bietet den Weg an der Zeile „dieselben Werte zählen auch in …“ mit **„Zur Werkbank“** an.
- *Home Assistant:* unverändert.
- *Du kannst:* in der Werkbank die Operation und das Feld wählen, **„Plan erstellen“**, die Vorschau lesen, dann **„Operation ausführen“** bzw. **„Diese … Änderungen anwenden“**. Das Löschen lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher („Vorher Vollbackup herunterladen“ steht neben „Operation ausführen“).

**… du „Daten vor der Änderung löschen“ am Stromzähler einer Wärmepumpe wählst**
- *eedc:* gelöscht wird nur der Strom; die Wärme ist ein anderes Feld und bleibt. Am ersten Tag des neuen Stromzählers zählt der Strom erst ab seiner ersten Stunde, die Wärme den ganzen Tag; die Arbeitszahl dieses Tags rechnet nur mit der Wärme der Stunden, in denen auch Strom gemessen ist (gemessen: 6,0 = 38,4 kWh ÷ 6,4 kWh, Strom ab 08:00), die Tagesansicht sagt dazu „gemessen ab 08:00 Uhr“. An den Tagen davor steht die Wärme ohne Strom: keine Arbeitszahl, „für diesen Tag keine Zählerstände“ — ohne Handgriff, denn die Stromdaten dieser Tage sind gelöscht und die Reparatur-Werkbank hätte nichts nachzurechnen.
- *Home Assistant:* führt Strom und Wärme je in ihrer eigenen Statistik.
- *Du kannst:* beide Zähler der Wärmepumpe zugleich wechseln (bei beiden „löschen“), oder die Arbeitszahl dieses ersten Tags nicht werten. Monats- und Jahres-Arbeitszahl sind dafür nicht gemessen.

**… ein Sensorwechsel aus der Zeit vor dieser Version stammt**
- *eedc:* hat ein Feld Werte aus einer anderen Quelle als dem heute zugeordneten Sensor aus Home Assistant, übernimmt eedc nach dem Update auf 4.3.3 einmal im Hintergrund die Werte dieses Sensors ab dem Beginn seiner Statistik; die Werte davor bleiben. Die ersetzten Werte sichert eedc vorher als ZIP-Datei im Datenverzeichnis (Ordner `sicherung-sensoruebernahme`). Der Daten-Checker nennt das Feld unter „Quelle gewechselt“. Ein Wechsel zwischen MQTT-Quellen aus der Zeit vor 4.3.2 bleibt unverzeichnet und wird gerechnet wie bisher.
- *Home Assistant:* führt den bisherigen und den neuen Sensor wie gewohnt; eedc liest ab dem Zeitpunkt den neuen.
- *Du kannst:* nichts tun. Sollen die behaltenen Werte weg, die Werkbank wie im vorigen Fall nutzen.

**… ein neuer Zähler in Home Assistant beim ersten Wert springt**
- *eedc:* zeigt den ersten Tag wie Home Assistant — mit dem Sprung (gemessen: ein Wärmepumpen-Zähler, dessen erster Wert in Home Assistant 123 923,3 kWh trug).
- *Home Assistant:* zeigt denselben Sprung.
- *Du kannst:* den Wert in Home Assistant berichtigen („Summe anpassen“, wie in [§7.7b](#77b-zähler-getauscht-gleiche-quelle)). Ist der Sprung größer, als eine Anlage in einer Stunde erzeugen oder verbrauchen kann, nennt der Daten-Checker die Stunde schon vorher unter „Zählerstände – Zählerstand springt“ („die Statistik beginnt mit diesem Stand statt bei 0“; [Daten-Checker §4.8h](HANDBUCH_DATEN_CHECKER.md#48h-zaehlerstaende--zaehlerstand-springt)), mit demselben Knopf **„Aus Home Assistant neu übernehmen“**. Nach der Berichtigung nennt der Daten-Checker den Tag als Abweichung zu Home Assistant (etwa „Ein Gerät weicht an Tagen von Home Assistant ab“); **„Aus Home Assistant neu übernehmen“** am Befund übernimmt den berichtigten Tag. „Tag neu aggregieren“ in der Werkbank behebt es nicht.

**… eine importierte Statistik in Home Assistant mit einem großen ersten Wert beginnt**
- *eedc:* zählt die erste Stunde mit ihrem ganzen Wert, wie Home Assistant — Tag, Monat und „Aus HA laden“ nennen dieselbe Zahl wie Home Assistant. Ist der Wert größer, als eine Anlage in einer Stunde erzeugen oder verbrauchen kann, nennt der Daten-Checker die Stunde unter „Zählerstände – Zählerstand springt“ („die Statistik beginnt mit diesem Stand statt bei 0“), an jedem Feld. An einem PV-Feld nennt er den Tag zusätzlich unter „Abweichung zu Home Assistant an einem Tag (PV)“ (sein Vergleichswert lässt die große erste Stunde aus, Tagesansicht und Home Assistant zählen sie). Das gilt seit Version 4.3.3 auch für eine Wallbox (bis 4.3.2 fehlte dort die erste Stunde).
- *Home Assistant:* zeigt denselben Sprung.
- *Du kannst:* prüfen, ob der erste Wert in Home Assistant stimmt; ist er falsch, ihn dort an der ersten Stunde berichtigen („Summe anpassen“) und danach am Befund „Aus Home Assistant neu übernehmen“. Danach zeigen Tag, Monat und „Aus HA laden“ die berichtigte Zahl, an jedem Feld.

> **Ohne Antwort im Dialog passiert nichts von allein.** eedc rechnet die Historie nicht selbsttätig neu — nur „Daten vor der Änderung löschen“, „Bisherige Werte bleiben" auf einen Sensor aus Home Assistant und einmal das Update auf 4.3.3 bilden die betroffenen Tage neu.

> ⚑ **Eine Ausnahme, und die ist gewollt: der laufende Tag.** Er wird alle 15 Minuten vollständig neu gerechnet — eine Zuordnung, die du um 22 Uhr anlegst, wirkt dort also binnen einer Viertelstunde für **den ganzen Tag** zurück, nicht erst ab 22 Uhr. Das ist der Grund, warum dieser Abschnitt „nicht rückwirkend" heißt und für heute trotzdem etwas anderes gilt.

> **Für die Zeit vor eedc gilt das nicht.** Wo keine Sensordaten in Home Assistant liegen (etwa Monate, die du aus einer Hersteller-Cloud importiert hast), gibt es keine Tages- und Stundenwerte, die eine Zuordnung tragen könnten — dort sind die Monatswerte die Datenlage, und die genügen für Cockpit, Auswertungen und Jahresbericht.

### 7.8 Voraussetzung: die Verbindungen

Damit HA-Sensoren bzw. MQTT-Topics überhaupt wählbar sind, muss die jeweilige Verbindung stehen — MQTT-Broker und HA-Verbindung richtest du unter [Integration](#6-integration) ein. Änderst du dort etwas, blenden sich die Quellen-Buttons in der Datenquellen-Fläche sofort passend ein oder aus.

### 7.9 Was aus den alten Assistenten wurde

| Früher | Jetzt |
|--------|-------|
| **Sensor-Mapping-Wizard** | in dieser Fläche aufgegangen — HA-Sensor je Feld |
| **MQTT-Inbound-Wizard** | Verbindung → [Integration → MQTT-Broker](#61-mqtt-broker-verbindung); Feld-Zuordnung → hier (Inbound/Gateway) |
| **MQTT-Gateway** (Topic-Mapping) | die „Gateway"-Quelle je Feld (Fremd-Topic mit Transform) |

Bestehende Zuordnungen wurden **verlustfrei** übernommen (HA-first: hatte ein Feld einen HA-Sensor, wurde HA die Quelle; ein etwaiges paralleles MQTT-Mapping wurde nur deaktiviert, nicht gelöscht).

### 7.10 Zustand und Sitzung (E-Mobilität)

*Seit der nächsten Version.* An **Wallbox** und **E-Auto** gibt es einen eigenen Abschnitt **„Zustand & Sitzung"**. Er füllt
den Block „Überblick" im Komponenten-Hub ([Bedienung §3.5](HANDBUCH_BEDIENUNG.md#35-e-auto),
[§3.6](HANDBUCH_BEDIENUNG.md#36-wallbox)) und den Zustands-Chip an der Wallbox-Kachel im Energiefluss. Alle Felder sind
optional und stehen zunächst unter „Weitere Größen erfassen"; mit einer Quelle rücken sie in den Abschnitt. Sein Kopf sagt,
was die Zuordnung ermöglicht: **„Zustands-Chip: zugeordnet"** oder **„Zustands-Chip: fehlt"** — an der Wallbox auch
**„Zustands-Chip: zugeordnet (aus connected/charging/enabled)"**, wenn statt eines Ladezustands „evcc: Fahrzeug verbunden"
eine Quelle hat.

| Gerät | Feld | Art | Wofür |
| --- | --- | --- | --- |
| Wallbox | Ladezustand | Zustand, **mitgeschrieben** | Chip „Lädt · Wartet · Verbunden · Fertig · Kein Fahrzeug · Gesperrt · Fehler"; Karte „Betrieb heute" mit „Ladevorgänge heute" |
| Wallbox | Lademodus | Zustand | steht im Chip hinter „Lädt"/„Wartet" (PV · Smart · Schnell · Plan · Eco · Aus) |
| Wallbox | Fahrzeug am Ladepunkt | Text | welches Auto angeschlossen ist (Treffer mit der Kennung am E-Auto), „Gastfahrzeug", „Fahrzeug der Steuerung unbekannt" |
| Wallbox | evcc: Fahrzeug verbunden · evcc: lädt · evcc: Laden freigegeben | Zustand (an/aus) | nur ohne Ladezustand-Sensor: eedc setzt daraus den Ladezustand-Chip zusammen (siehe unten, „evcc: Ladezustand aus drei Binär-Sensoren") |
| Wallbox | Energie dieser Sitzung · Dauer dieser Sitzung | kWh · s | Fußzeile „9,8 kWh in dieser Sitzung · 2 h 10 min" |
| Wallbox | Ladestrom · Aktive Phasen | A · Anzahl | Fußzeile „3 Phasen · 16 A" |
| Wallbox, E-Auto | Ladeziel · Restzeit | % · min | Zielmarke an der Ladestand-Leiste, „Ziel 90 % · noch 1 h 20 min" |
| E-Auto | Ladezustand (Fahrzeug) | Zustand, **mitgeschrieben** | eigener Chip, wenn das Auto an keiner Wallbox steht; Karte „Betrieb heute" (Laden) |
| E-Auto | Reichweite | km | neben dem Ladestand |
| E-Auto | Zu Hause | Zustand, **mitgeschrieben** | „Zu Hause" / „Unterwegs" (Zone, nie eine Position); Karte „Betrieb heute" (Standort) |

**Gespeichert wird kein Momentwert und nichts gerechnet:** eedc liest die Werte live aus deiner Integration (Home Assistant oder
MQTT), zeigt sie und vergisst sie wieder. Keine Monatsmenge, keine Kosten. **Ausnahme — die Mitschrift** (seit der nächsten
Version): für **Ladezustand**, **Ladezustand (Fahrzeug)** und **Zu Hause** schreibt eedc ab der Zuordnung je abgeschlossener
Stunde mit, **welchen Anteil der Stunde** der Zustand welchen Wert hatte — dieselbe Mitschrift wie beim Betriebsmodus einer
Wärmepumpe. Daraus entsteht die Karte „Betrieb heute" ([Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox)). Aus Home
Assistant liest eedc dafür die State-History der Entität; über MQTT die 5-Minuten-Fenster des eedc-Topics. **Option A**
(evcc über drei Binär-Sensoren) ist in beiden Wegen enthalten: ohne Ladezustand-Entität verschränkt eedc die drei Verläufe zu
einem Ladezustand; ein zugeordneter Ladezustand geht vor. Nicht rückwirkend — die Mitschrift beginnt mit der Zuordnung.
Lademodus, Fahrzeug am Ladepunkt und die evcc-Felder selbst werden nicht mitgeschrieben. ⚠ **Einheiten:** eedc rechnet hier nicht
um. SMA und go-e melden die Sitzung in **Wh**, evcc die Restzeit in **Sekunden** — stelle in Home Assistant die Anzeigeeinheit
des Sensors auf kWh bzw. Minuten (Sensor → Einstellungen → Einheit). Über das MQTT-Gateway rechnet der Faktor um (das Preset
„evcc Ladepunkt" setzt ihn, siehe unten).

**Die Zustände sind ein fester Kanon.** Am Feld steht, welche Werte eedc versteht; ein anderer Wert ergibt **keinen Chip** (eedc
rät nicht), und der Daten-Checker nennt ihn („E-Mobilität – unbekannter Zustand"). Groß-/Kleinschreibung ist egal; die
Zahlencodes (go-eCharger) gelten nur über MQTT.

| Ladezustand (Wallbox) | versteht eedc |
| --- | --- |
| Kein Fahrzeug | `kein_fahrzeug`, `not_connected` · MQTT `1` |
| Verbunden | `verbunden`, `sleep_mode` |
| Wartet | `wartet` · MQTT `3` |
| Lädt | `laedt`, `active_mode` · MQTT `2` |
| Fertig | `fertig` · MQTT `4` |
| Gesperrt | `gesperrt`, `station_locked` |
| Fehler | `fehler`, `station_fault` · MQTT `0`, `5` |

| Lademodus (Wallbox) | versteht eedc |
| --- | --- |
| Aus | `aus`, `off`, `charge_stop` |
| PV | `pv`, `smart_charging` |
| Smart | `smart`, `minpv` |
| Schnell | `schnell`, `now`, `boost_charging` · MQTT `3` |
| Plan | `plan` · MQTT `5` |
| Eco | `eco` · MQTT `4` |

| Ladezustand (Fahrzeug) | versteht eedc |
| --- | --- |
| Nicht verbunden | `nicht_verbunden`, `not_connected` |
| Verbunden | `verbunden`, `plugged_not_charging`, `plugged_in`, `waiting_for_charging` |
| Lädt | `laedt`, `charging` |
| Lädt DC | `laedt_dc`, `dc_connected`, `dc_charging` |
| Fertig | `fertig`, `complete`, `fully_charged`, `finished_fully_charged`, `finished_not_full`, `target_reached` |
| Fehler | `fehler`, `error` |

| Zu Hause (E-Auto) | versteht eedc |
| --- | --- |
| Zu Hause | `zu_hause`, `home` |
| Unterwegs | `unterwegs`, `not_home` |

| evcc: Fahrzeug verbunden · evcc: lädt · evcc: Laden freigegeben (Wallbox) | versteht eedc |
| --- | --- |
| an (Verbunden · Lädt · Freigegeben) | `an`, `on`, `true` · MQTT `1` |
| aus (Nicht verbunden · Lädt nicht · Nicht freigegeben) | `aus`, `off`, `false` · MQTT `0` |

Belegt sind die Werte an **SMA EV Charger** (`smaev`: `sensor.…_status_ladevorgang`, Drehschalter, Betriebsart), **evcc**
(`select.evcc_…_mode`, Sitzung, Strom, Phasen, Ladelimit, Restzeit, Reichweite), **Smart #1** (`smarthashtag`:
`sensor.smart_ladesanschluss` oder `sensor.smart_ladezustand`, Reichweite, Ladeziel, `device_tracker.smart_…`) und
**go-eCharger** (`car`, `wh`, `amp`, `pnp`); der HA-Picker schlägt diese Sensoren vor. Bekannte Werte ohne Aussage (Smart
`not_charging`, `default`, `invalid`) ergeben keinen Chip und keinen Hinweis.

**evcc: Ladezustand aus drei Binär-Sensoren (seit der nächsten Version).** evcc meldet den Ladezustand nicht in einem
Sensor, sondern in dreien (`binary_sensor.evcc_<ladepunkt>_connected`, `…_charging`, `…_enabled`; über MQTT
`evcc/loadpoints/<n>/connected`, `…/charging`, `…/enabled` mit `true`/`false`). Ordne sie den drei Feldern „evcc: Fahrzeug
verbunden", „evcc: lädt" und „evcc: Laden freigegeben" zu (der HA-Picker schlägt sie vor) und lass den **Ladezustand leer** —
eedc setzt den Chip daraus zusammen:

| verbunden | lädt | freigegeben | Chip |
| --- | --- | --- | --- |
| aus | – | – | Kein Fahrzeug |
| an | an | – | Lädt |
| an | aus oder fehlt | aus | Wartet |
| an | aus oder fehlt | an oder fehlt | Verbunden |

Ein zugeordneter Ladezustand, der einen Wert liefert, **geht immer vor** — die drei Felder sind nur für Anlagen ohne
Ladezustand-Sensor. Ohne „verbunden" gibt es keinen Chip; ohne „lädt" nie „Lädt", ohne „freigegeben" nie „Wartet"; „Fertig"
kennen die drei Sensoren nicht. Die Ziffern `1`/`0` gelten nur über MQTT — eine Ziffer aus einem HA-Sensor ist ein unbekannter
Wert (Daten-Checker).

**Weg B — jede andere Integration:** ein Template-Sensor in Home Assistant, der genau eines der Kanon-Wörter liefert. So lässt
sich auch eine Steuerung abbilden, die wie evcc mehrere Binär-Sensoren meldet (Beispiel; für evcc selbst reichen die drei
Felder oben):

```yaml
template:
  - sensor:
      - name: "Carport Ladezustand"
        state: >
          {% if is_state('binary_sensor.evcc_carport_connected', 'off') %}kein_fahrzeug
          {% elif is_state('binary_sensor.evcc_carport_charging', 'on') %}laedt
          {% elif is_state('binary_sensor.evcc_carport_enabled', 'off') %}wartet
          {% else %}verbunden{% endif %}
```

**Ohne Home Assistant: evcc über MQTT (seit der nächsten Version).** Das MQTT-Gateway reicht an die Zustandsfelder der
E-Mobilität (Ladezustand, Lademodus, Fahrzeug am Ladepunkt, die drei evcc-Felder) den Text unverändert weiter — im
Gateway-Picker entfallen dort Faktor und Offset, die Vorschau zeigt den Text. Ein Wort auf einem Zahlenfeld bleibt ein
Transform-Fehler. Für einen evcc-Ladepunkt gibt es das Preset **„evcc Ladepunkt"** mit allen Zeilen auf einmal (auch den Zählerstand der Wallbox als Grundlage der Monatsmenge, nur mit Lademeter).
Am Feld „Betriebsmodus" bleibt das Gateway aus.

**„Preset anwenden …" (seit der nächsten Version).** Unter *Einstellungen → Datenquellen* steht an jedem Gerät, für das es
ein Geräte-Preset gibt, der Knopf **„Preset anwenden …"** (an der Wallbox „evcc Ladepunkt" und „go-eCharger", am Speicher
„sonnenBatterie", an einem sonstigen Verbraucher die Steckdosen von Shelly, Tasmota und Zigbee2MQTT); an „Anlage / Zähler"
stehen die Presets ohne Gerät (Shelly 3EM, OpenDTU, Victron …). Der Dialog zeigt Name, Hersteller, Beschreibung und Anleitung,
die Variablen mit ihrer Vorgabe (beim evcc-Preset Prefix „evcc" und Ladepunkt „1") und die Zeilen, die angelegt werden
(Topic → Inhalt). **„Anwenden"** legt die Gateway-Zuordnungen an und stellt die Felder auf **„Gateway"** mit dem Topic.
⚠ Vorhandene Gateway-Zuordnungen **derselben Felder** ersetzt das Preset — der Dialog sagt es vorher; andere Felder bleiben,
wie sie sind. Ein Preset legt nur an; eine einzelne Zeile änderst du danach wie gewohnt im Gateway-Picker des Feldes (Topics,
Faktoren und Grenzen: [MQTT-Inbound](MQTT_INBOUND.md#zustand-und-sitzung-der-e-mobilität)). Ohne
MQTT-Broker gibt es keinen Knopf.

Für openWB, Easee, Wallbox, Tesla Wall Connector, Alfen, Zaptec, Keba und Heidelberg sowie die Fahrzeug-Integrationen von
Tesla, VW/Skoda, Renault, Kia und Toyota gilt derselbe Weg; welche Rohwerte sie melden, steht in ihrer Integrations-Doku. Ein
Standort-Sensor mit eigenen Zonennamen („Arbeit") braucht ebenfalls einen Template-Sensor (`zu_hause` · `unterwegs`).

**Fahrzeug am Ladepunkt — ein Text, kein Kanon (seit der nächsten Version).** Das Feld nimmt den Namen, den deine Steuerung
für das angeschlossene Fahrzeug meldet: bei **evcc** `select.evcc_<ladepunkt>_vehicle_name` (die Option `null` heißt „kein
oder unbekanntes Fahrzeug"; der HA-Picker schlägt den Sensor vor), bei **openWB** das „Angeschlossene Fahrzeug", über MQTT
das Topic `…/live/inv/<id>_<wallbox>/fahrzeug_am_ladepunkt`. Am E-Auto trägst du unter *Investitionen* die **„Kennung in der
Steuerung"** ein — genau den Namen, den die Steuerung für dieses Auto meldet (höchstens 80 Zeichen; Groß-/Kleinschreibung und
Randleerzeichen sind egal, sonst keine Umdeutung). Dann gilt:

| Die Steuerung meldet … | die Wallbox-Karte zeigt |
| --- | --- |
| den Namen, den ein E-Auto als Kennung trägt | genau dieses Auto, auch bei mehreren Wallboxen (Tooltip „gemeldet von der Steuerung") |
| nichts (evcc `null`, leerer Text) und ein Fahrzeug ist verbunden, wartet, lädt oder ist fertig | „Gastfahrzeug lädt" bzw. „Gastfahrzeug verbunden" |
| nichts, und kein Fahrzeug hängt dran (oder kein Ladezustand zugeordnet) | wie ohne dieses Feld |
| einen Namen, den kein E-Auto trägt | „Fahrzeug der Steuerung unbekannt"; der Daten-Checker nennt den Namen („E-Mobilität – Fahrzeug der Steuerung unbekannt") |
| gar keine Antwort (Sensor nicht verfügbar, MQTT-Topic nie empfangen) | wie ohne dieses Feld |

In der Zuordnung steht der empfangene Text als Wert; kommt er leer an, steht dort „(leer)". Es gibt **keine Werte-Tabelle**
und keinen Hinweis „unbekannter Zustand" — ein Name ist kein Zustand. **Benannte Grenzen:** einen Gast gibt es nur mit einer
Steuerung, die Fahrzeuge erkennt; ein leerer `input_text` in Home Assistant ist von „nicht verfügbar" nicht zu
unterscheiden und gilt nicht als Gast; nichts davon wird gespeichert, eine Gast-Ladung erscheint nicht als eigene Menge.

### 7.11 Themen (frei gewählte Entitäten)

*Seit Version 4.2.0.* An **Wärmepumpe**, **Wallbox** und **E-Auto** — den Geräten mit Block „Überblick" im
Komponenten-Hub — steht unter den Abschnitten (bzw. unter den Betriebsart-Blöcken der Wärmepumpe) ein Block **„Themen"**.
Ein **Thema** ist eine Überschrift mit **Einträgen**, und jeder Eintrag ist eine Entität aus Home Assistant oder ein
MQTT-Topic, die **du** wählst: Türschloss, Reifendruck, Tage bis zum Service, der Ladeplan von evcc, die Restenergie bis zum
Ziel. eedc kennt diese Werte nicht und rechnet nicht mit ihnen — es zeigt sie.

**Bedienen.** „+ Thema" legt ein Thema an („Thema 1"), der Name ist direkt im Kopf änderbar (Enter oder Verlassen
speichert). „+ Eintrag" legt einen Eintrag ohne Quelle an; seine Zeile sieht aus wie eine Feldzeile: Name (änderbar),
darunter die Zuordnung, rechts der Wert und die Knöpfe **HA-Sensor · Gateway · Inbound · Keine** (je nach Verbindung).
Der HA-Picker zeigt hier **jede** Entität mit einem Zustand (`lock.`, `binary_sensor.`, `sensor.` …) mit ihrer Domain und
höchstens 200 Zeilen — über die Suche grenzt du ein. Trägt ein Eintrag noch den Namen „Eintrag n", übernimmt er beim
ersten HA-Pick den Namen der Entität. Mit den Pfeilen ▲▼ stellst du die Reihenfolge der Themen und der Einträge ein;
„Thema entfernen" fragt nach, wenn Einträge darin stehen, und nimmt ihre Zuordnungen mit.

**Was im Schaubild steht:** jedes Thema ist **eine Kachel** im Schaubild des Hubs. Mit **einem** Eintrag stehen dessen
Bezeichnung und Wert in der Kachel (wie „Außen 5,0 °C"); mit **mehreren** ist es eine dreizeilige Gruppe wie eine
Geräte-Kachel: Wert des **ersten** Eintrags („locked"), seine Bezeichnung („Türen", zu lang ⇒ „…" am Ende) und
„‹Thema› (n)" — ein Klick zeigt alle mit Wert und Stand. Der erste Eintrag ist
der, den du mit den Pfeilen nach oben stellst; ohne Wert rückt der nächste nach. Alle Einträge stehen außerdem im Tooltip und
in der Karte „Themen" unter „Auf einen Blick" (Tooltip dort: Entität bzw. Topic · Stand). Ist die Reihe voll, wandern die
Themen zuerst nach „Weitere (n)" ([Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)). Ein Eintrag ohne
Wert fehlt dort; in der Zuordnung steht er **amber**.

**Der Wert ist der Zustand aus Home Assistant**, wie HA ihn liefert, mit der Einheit der Entität — eedc übersetzt nicht
(ein Schloss meldet `locked`, nicht „verriegelt"). Willst du Klartext, ordne einen **Template-Helfer** zu (Weg B wie beim
Betriebsmodus), der aus `locked` „zu" macht. `unknown`, `unavailable` und ein leerer Zustand gelten als „kein Wert".

**Über MQTT** hat jeder Eintrag sein eigenes Topic `eedc/<anlage>_<name>/live/inv/<id>_<name>/thema_e<n>` (in der Zeile
angezeigt). Der Payload ist **Text** — publiziere ihn am besten `retained`, sonst steht nach einem Neustart nichts da.
Über das Gateway reicht eedc ein Fremd-Topic als Text weiter (ohne Faktor). Siehe [MQTT-Inbound](MQTT_INBOUND.md).

**Grenzen.** Der Wert ist bis zu **60 Sekunden** alt (derselbe Takt wie Betriebsmodus und Ladezustand). Es gibt **keinen
Verlauf**, **keine Mitschrift**, keine Monatswerte, keinen Export als eedc-Sensor und **keinen Daten-Checker** für Themen —
eedc prüft nicht, ob ein Eintrag Werte liefert, er steht dann nur amber. Themen gibt es nur an Wärmepumpe, Wallbox und
E-Auto; ein Thema gehört zu genau einem Gerät. Löschst du das Gerät, gehen seine Themen und Zuordnungen mit.

---

## 8. System

### 8.1 Allgemein

- **Theme** — Hell / Dunkel / System.
- **HA-Integration-Status**, **Datenbank-Info** (Anzahl Datensätze, Pfad, Größe), **Version + API-Status**.

### 8.2 Demo-Daten

Zum Ausprobieren ohne echte Daten: generiert eine „Demo-Anlage" mit realistischen Beispieldaten über alle Komponenten-Typen und lässt sie jederzeit wieder löschen.

„Demo-Anlage löschen" löscht nur die Anlage, die die Demo angelegt hat: sie heißt „Demo-Anlage" und trägt die Monatsdaten der Demo. Heißt eine eigene Anlage „Demo-Anlage", bleibt sie stehen — der Knopf meldet dann „Demo-Anlage nicht gefunden"; um Demo-Daten anzulegen, benenne sie zuerst um. Gibt es mehrere Demo-Anlagen, löscht der Knopf alle.

### 8.3 Backup

Unter *Einstellungen → System → Backup* lädst du ein **Vollbackup** herunter und spielst es wieder ein.

- **Was drin ist:** alles, was eedc zu einer Anlage speichert — Stammdaten und Geräte, Monatswerte, Tages- und Stundenwerte,
  Zählerstände, die Infothek mit allen Anhängen und Notizen, das Foto der Anlage, die Datenquellen-Zuordnungen, die Sicherungen der
  Sensor-Übernahme und die Einstellungen der Installation (MQTT-Broker, Verbindung zu Home Assistant, Vorlagen des eigenen Imports,
  MQTT-Export, PIN). **Auch Kennwörter und Zugangsschlüssel** (Broker, Geräte-Connector, Cloud-Importe, Solcast) und deine
  Kundennummern sind enthalten — bewahre die Datei geschützt auf und gib sie nicht weiter.
- **Diese Anlage oder alle Anlagen:** „Diese Anlage“ sichert die gewählte Anlage, „Alle Anlagen“ alle Anlagen der Installation in
  einer Datei. Ein Vollbackup aller Anlagen lässt sich nur in eine Installation ohne Anlage zurückspielen.
- **Herunterladen:** „Vollbackup erstellen“ stellt die Datei zusammen und nennt ihre Größe; danach „Herunterladen“. Die Datei steht
  15 Minuten bereit. Ist eine PIN gesetzt, fragt eedc beim Erstellen danach (siehe [§2.1b](#21b-einstellungen-mit-einer-pin-schützen)).
  Viele Infothek-Anhänge machen die Datei groß; geprüft ist das Hochladen bis etwa 21 MB.
  Derselbe Knopf steht vor dem Löschen einer Anlage oder Komponente, bei der Wahl „Daten vor der Änderung löschen“ im Dialog „Was
  soll mit den bisherigen Werten geschehen?“ und in der Werkbank vor dem Verwerfen von Werten („Vorher Vollbackup herunterladen“), außerdem an jeder Anlage in der Anlagenliste.
- **Wiederherstellen:** „Aus Vollbackup wiederherstellen“, Datei wählen. eedc prüft die Datei und zeigt, was sich ändern würde, bevor
  sich etwas ändert: wie alt das Backup ist, was verloren geht (Geräte, Monate und Tage, die es nur in dieser Installation gibt), welche
  Felder heute anders zugeordnet sind, was die Quellen für die Zeit seit dem Backup nachliefern und was leer bleibt. Liefert eine Quelle
  nichts nach (MQTT, Geräte-Connector) und ist das Backup älter als einen Tag, musst du das eigens bestätigen.
  - **Ganzes zurückspielen:** in eine leere Installation (auch aus dem Willkommens-Schritt einer neuen Installation), als weitere
    Anlage neben deinen anderen, wenn ihre Nummern frei sind, oder als Ersatz der Anlage mit derselben Nummer — ist das eine andere
    Anlage, bestätigst du das eigens. Ersetzt es eine Anlage, sichert eedc vorher deren heutigen Stand. Nach der Bestätigung startet eedc neu und
    übernimmt das Backup beim Start — die Seite lädt von selbst und zeigt das Ergebnis. Im Standalone ohne automatischen Neustart
    startest du eedc innerhalb von 15 Minuten selbst; sonst verfällt der Auftrag, und eedc ersetzt nichts. Die Einstellungen der
    Installation (MQTT-Broker, Verbindung zu Home Assistant, PIN) bleiben beim Ersetzen, wie sie sind. Community-Share und MQTT-Export
    kommen in eine leere Installation ausgeschaltet zurück — schalte sie erst ein, wenn die gesicherte Installation nicht mehr läuft.
    Führt die Anlage Felder aus Home Assistant, bietet das Ergebnis „Lücken aus HA-LTS nachfüllen“ mit dem Zeitraum seit dem Backup an
    und „Tag neu aggregieren“ für den Tag des Vollbackups (beides nicht bei einem Vollbackup von heute). Danach steht das Ergebnis
    im Kasten „Letztes Zurückspielen“ auf der Backup-Seite, samt beiden Knöpfen. Kommt das Zurückspielen nicht zustande — der Neustart wird abgelehnt oder bleibt aus, der Auftrag verfällt, das
    Zurückspielen scheitert —, hat eedc nichts ersetzt; der Kasten nennt den Grund und den nächsten Schritt, in einer Installation
    ohne Anlage der Willkommens-Schritt.
  - **Einzelne Teile zurückholen** (im laufenden Betrieb, nur in die Anlage, aus der das Vollbackup stammt):
    **Monatswerte** — nur die Monate des Backups, die du wählst; spätere Monate und Geräte, die es nur hier gibt, bleiben. Die Werte,
    die eedc aus den Tagen bildet (Überschuss, Defizit, Vollzyklen, Performance Ratio, Spitzen-Netzbezug, Strom je Betriebsart),
    behalten immer den Wert dieser Installation. Die Vorschau zeigt je Monat und Feld „Feld: heute …, im Vollbackup …“.
    **Infothek mit Foto** — Einträge des Backups ersetzen denselben Eintrag, fehlende kommen hinzu, später angelegte bleiben.
    Erkennt eedc einen Infothek-Eintrag nicht sicher wieder, legt es den Eintrag aus dem Vollbackup zusätzlich an, statt einen
    vorhandenen zu überschreiben.
    **Einstellungen** — MQTT-Broker (das Passwort dieser Installation bleibt bei gleichem Broker und Benutzer), Vorlagen des eigenen
    Imports (zusammengeführt), Auswahl des MQTT-Exports (ob der Export läuft, ändert sich nie); danach startet eedc neu.
    **Zuordnungen** zeigt eedc nur an — „Zuordnen“ springt zu *Einstellungen → Datenquellen*.
    Bevor ein Teil etwas ändert, sichert eedc den heutigen Stand (beim Teil „Einstellungen“ in einer Installation ohne Anlage
    nicht). Lässt sich das Ganze nicht zurückspielen (etwa weil Nummern belegt sind),
    stehen die Teile trotzdem bereit, soweit sie gehen: Fehlt die Anlage in dieser Installation oder ist sie eine andere mit
    derselben Nummer, lehnen Monatswerte und Infothek ab — die Einstellungen gehen trotzdem. Stammt das Vollbackup aus einer
    anderen Zeitzone oder einer neueren eedc-Version, lehnt eedc schon die Datei ab und nennt Grund und Weg — dann gibt es weder das
    Ganze noch Teile. Stammt es aus einer älteren eedc-Version und hat eedc seither gespeicherte Daten angepasst, lehnen alle Teile
    ab; es bleibt das Ganze (siehe §8.3b).
  - Nach dem Zurückholen von Monatswerten aus einem älteren Backup nennt der Daten-Checker bis zu 30 Tage lang mehr Felder unter
    „Werte aus mehreren Quellen“; zu tun ist nichts.
- **Sicherungen vor dem Zurückspielen:** bevor das Zurückspielen eine Anlage ersetzt und bevor ein Teil etwas ändert, sichert eedc
  den heutigen Stand (nicht beim Zurückspielen in eine leere Installation, nicht, wenn die Anlage als weitere hinzukommt — dann wird
  nichts ersetzt —, und nicht beim Teil „Einstellungen“ in einer Installation ohne Anlage). Die letzten drei stehen auf der
  Backup-Seite mit „Herunterladen“; das Ergebnis gleich nach dem Neustart nennt die Sicherung dieses Laufs.
- **Schneller Weg:** Im Add-on enthält die Sicherung von Home Assistant die App eedc mit der ganzen Datenbank — wähle beim Sichern bzw.
  Wiederherstellen die App eedc aus. Im Standalone liegen die Daten von eedc in dem Ordner, den du als `/data` einbindest (mit der
  mitgelieferten `docker-compose.yml` im Volume `eedc-data`); eine Kopie davon setzt eedc auf einen früheren Stand zurück. Stoppe
  eedc vorher, damit die Kopie vollständig ist.
- **Für eine Analyse durch uns** schick das [Diagnose-Paket](HANDBUCH_DATEN_CHECKER.md#diagnose-paket), nicht das Vollbackup — das
  enthält deine Kennwörter.
- **Ältere JSON-Backups** (eedc bis 4.3.6) lassen sich ab eedc 4.3.7 nicht mehr einspielen. Zieh nach dem Update einmal ein Vollbackup.

### 8.3a Umzug — wann welcher Weg

| Was du willst | Add-on (Home Assistant) | Standalone |
| --- | --- | --- |
| eine Anlage auf einen früheren Stand zurücksetzen | Vollbackup „Diese Anlage“, ganz zurückspielen | Vollbackup „Diese Anlage“, ganz zurückspielen |
| die ganze Installation zurücksetzen | Sicherung von Home Assistant mit der App eedc | Kopie des Datenverzeichnisses — oder Vollbackup „Alle Anlagen“ in eine leere Installation |
| Umzug auf einen neuen Rechner, gleiche Art | Sicherung des **ganzen** Home Assistant auf dem neuen Rechner zurückspielen (dann ist auch die Statistik von Home Assistant da) | Datenverzeichnis kopieren — oder Vollbackup „Alle Anlagen“ |
| Umzug Add-on ↔ Standalone | Vollbackup „Alle Anlagen“ in die leere neue Installation | Vollbackup „Alle Anlagen“ in die leere neue Installation |
| einen Teil zurückholen (Monatswerte, Infothek mit Foto, Einstellungen) | Vollbackup, „Einzelne Teile zurückholen“ | Vollbackup, „Einzelne Teile zurückholen“ |
| Anlagen zweier Installationen zusammenlegen, deren Nummern belegt sind | geht nicht | geht nicht |

**Was nach dem Zurückspielen je Quelle gilt:**

- **Home Assistant:** Die Stundenwerte seit dem Backup holt eedc beim nächsten stündlichen Abruf aus Home Assistant nach. Für die
  Tageswerte dieser Zeit öffnet „Lücken aus HA-LTS nachfüllen“ im Ergebnis die *Energieprofil-Pflege* mit dem Zeitraum. Den Tag
  des Vollbackups trägt das Vollbackup nur bis zum Sichern, und das Nachfüllen lässt vorhandene Tage aus — „Tag neu aggregieren“
  im Ergebnis öffnet die *Energieprofil-Pflege* für diesen Tag; die Reihenfolge der beiden Läufe ist gleichgültig. Monate, die du
  seit dem Backup abgeschlossen hattest, schließt du im Monatsabschluss erneut ab — die Werte aus Home Assistant stehen dort als Vorgabe.
  Die Prognosen dieser Zeit kommen nicht wieder.
- **Neues Home Assistant:** Ziehst du auf einen neuen Home-Assistant-Rechner um, spiele dort die Sicherung des ganzen Home Assistant
  zurück — sie enthält eedc und die Statistik. Führt das Home Assistant am neuen Ort die gesicherten Stunden nicht, warnt die Vorschau:
  heißen die Sensoren dort gleich, hinge eedc die neue Statistik an die alte, und am ersten Tag erschiene ein großer Minus-Wert. Heißen
  sie anders, ordne sie unter *Einstellungen → Datenquellen* neu zu.
- **MQTT:** Für die Zeit zwischen Backup und Zurückspielen hat eedc keine Werte — MQTT liefert nur den jetzigen Stand. Ein Gesamtzähler
  bringt die Menge dieser Zeit in der ersten Stunde danach mit, ein Tageszähler nicht; Tage ganz in dieser Zeit zeigen in
  *Cockpit → Tag* und *Auswertungen → Tabelle* bei PV-Erzeugung, Einspeisung, Netzbezug und Gesamtverbrauch 0, sobald MQTT wieder
  liefert, ihre Stunden bleiben leer. Monate in dieser Zeit trägst du im Monatsabschluss von Hand nach.
- **Geräte-Connector** *(am Code gelesen, nicht gemessen)*: Für die Zeit zwischen Backup und Zurückspielen fehlen eedc die täglichen
  Zählerstände des Geräts; Monate, die in diese Zeit fallen, kann eedc deshalb nicht selbst bilden — prüfe sie im Monatsabschluss.
- **Cloud-Import** *(am Code gelesen, nicht gemessen)*: Viele Cloud-Importe können Monatswerte vergangener Monate abrufen; prüfe im
  Monatsabschluss, ob die Monate dieser Zeit vollständig sind.
- **Standalone mit Home Assistant:** Trage die Verbindung zu Home Assistant (*Einstellungen → Integration → HA-Verbindung*) vor dem
  Zurückspielen ein — erst dann kann eedc prüfen, ob Home Assistant die gesicherten Stunden führt, und sie nachholen.
- **Zeitzone:** Die neue Installation muss dieselbe Zeitzone haben wie die gesicherte, sonst zeigten dieselben Werte andere Tageswerte —
  eedc lehnt das Vollbackup dann ab und nennt den Weg zur Einstellung.

### 8.3b Was das Vollbackup nicht kann

- **Keine Statistik von Home Assistant.** Das Vollbackup enthält, was eedc speichert, nicht die Statistik von Home Assistant. Stunden,
  die Home Assistant führt, holt eedc nach; was Home Assistant nicht mehr führt, bleibt leer. Die Statistik sichert die Sicherung von
  Home Assistant.
- **Kein nahtloser Umzug auf ein frisches Home Assistant mit gleichen Sensor-Namen.** Beginnt dort für einen Sensor eine neue
  Statistik, zeigt eedc am ersten Tag einen Minus-Wert in Höhe des alten Zählerstands. Spiele beim Umzug die Sicherung des ganzen Home
  Assistant zurück.
- **Teile nur in dieselbe Anlage.** Monatswerte und Infothek holst du nur in die Anlage zurück, aus der das Vollbackup stammt — nicht in
  eine andere Anlage, auch nicht in eine mit derselben Nummer. Dafür gibt es das ganze Vollbackup.
- **Kein Zusammenlegen bei belegten Nummern.** eedc vergibt beim Zurückspielen keine neuen Nummern; sind Nummern des Backups in dieser
  Installation schon vergeben, lässt sich das Ganze nicht zurückspielen. Das kann auch die eigene Anlage treffen: hat nach dem Löschen
  eines Eintrags eine andere Anlage dieser Installation die frei gewordene Nummer bekommen, ist sie belegt. Die Nummer einer gelöschten
  Anlage oder Komponente vergibt eedc nicht ein zweites Mal (mit älteren Versionen konnte das vorkommen); für andere Einträge kann es
  weiter vorkommen. Monatswerte
  und Infothek holst du dann einzeln zurück, solange die Anlage hier noch dieselbe ist; sonst bekommst du den Stand nur mit der ganzen
  Installation zurück — über ein Vollbackup „Alle Anlagen“ in eine leere Installation oder über die Sicherung von Home Assistant bzw.
  die Kopie des Datenverzeichnisses.
- **Eine gelöschte Anlage oder Komponente neben anderen Anlagen zurückholen**, nachdem die anderen Anlagen weitergeschrieben haben:
  dann sind ihre Nummern oft schon vergeben, und das Vollbackup dieser einen Anlage lässt sich nicht mehr einspielen. Es bleibt das
  Vollbackup „Alle Anlagen“ in eine leere Installation — es setzt die ganze Installation auf seinen Stand zurück — oder die Sicherung
  von Home Assistant bzw. die Kopie des Datenverzeichnisses. Deshalb ist im Dialog vor dem Löschen bei mehreren Anlagen „Alle
  Anlagen“ vorgewählt.
- **Keine andere Zeitzone, keine neuere Version.** Das Vollbackup geht nur in eine Installation mit derselben Zeitzone und derselben
  oder einer neueren eedc-Version. Neben weiteren Anlagen und für einzelne Teile muss es außerdem zum Stand der gespeicherten Daten
  passen: hat eedc seit der Version des Vollbackups gespeicherte Daten angepasst, lehnt eedc ab — neben weiteren
  Anlagen mit dem Weg, die gesicherte Installation auf diese eedc-Version zu aktualisieren und neu zu sichern, bei den Teilen mit dem
  Weg über das ganze Vollbackup.
- **Zuordnungen nicht einzeln.** Die Zuordnungen des Backups zeigt eedc nur an; ändern lassen sie sich unter *Einstellungen → Datenquellen*.
- **MQTT und Geräte-Connector liefern nicht nach.** Für die Zeit zwischen Backup und Zurückspielen fehlen ihre Werte.
- **Keine zeitgesteuerte Sicherung.** eedc legt Vollbackups nur auf Knopfdruck an — und eine Sicherung, bevor das Zurückspielen eine
  Anlage ersetzt oder ein Teil etwas ändert.
- **Keine alten JSON-Backups.** Dateien aus „Backup als JSON herunterladen“ (eedc bis 4.3.6) lassen sich nicht einspielen.

### 8.4 Protokolle

Das zentrale Werkzeug zur Fehlersuche — zwei Tabs, Debug-Umschalter und Neustart im Kopf.

- **System-Logs:** Echtzeit-Logviewer (Ring-Puffer, max. 500 Einträge, gehen beim Neustart verloren). Filter nach Level (DEBUG/INFO/WARNING/ERROR), Modul und Freitext; Copy (als Markdown-Tabelle für GitHub-Issues) und Download (.txt).
- **Aktivitäten:** persistentes Protokoll in der DB (überlebt Neustarts). eedc löscht daraus nichts von selbst; der Knopf **„Alte Einträge bereinigen"** (Papierkorb) entfernt Einträge, die älter als 90 Tage sind, und behält höchstens die neuesten 1000. Filter nach Kategorie (Connector, Cloud-/Portal-Import, Backup, Monatsabschluss, HA-Statistiken, Scheduler-Jobs, MQTT, Community, Datenquellen-Zuordnung — jedes Zuordnen, Entfernen, Vorzeichen-Umkehren und jede Energie-Dashboard-Übernahme mit alter → neuer Quelle —, Komponenten — Anlegen, Löschen und Änderungen an Typ, Aktiv, Anschaffung oder Stilllegung —, HA-Export, Reparatur — jeder Lauf der Reparatur-Werkbank und der Reparatur-Knöpfe im Daten-Checker …), Status und Freitext. Unter **Scheduler-Jobs** steht jede Nacht je Anlage mit gespeicherten Stundenwerten aus Home Assistant eine Zeile des Abgleichs um 02:45, auch wenn nichts abweicht.
- **Debug** (Käfer): schaltet den Log-Level auf DEBUG (danach wieder aus — erhöhter Speicherverbrauch), kein Neustart nötig. **Neustart** (Pfeil): über Supervisor-API (Add-on) bzw. Container-Restart (Standalone), mit Bestätigung. Ab dem Klick steht „Startet neu...“ am Knopf und darunter „eedc startet neu — die Seite lädt gleich von selbst.“; die Seite wartet, bis eedc wieder antwortet, und lädt sich neu; nach anderthalb Minuten ohne Antwort steht „Der Neustart dauert länger als erwartet — Seite neu laden.“ und der Knopf ist wieder frei.

**Support-Workflow:** Debug an → Problem reproduzieren → System-Logs (Level WARNING, Modul-Filter) → Aktivitäten prüfen → Logs kopieren → in Issue einfügen → Debug wieder aus.

Bitten wir dich auf eine Frage im Forum oder auf GitHub um das **Diagnose-Paket** (*Einstellungen → Daten → Daten-Checker → Diagnose-Paket*), trägt es die Aktivitäten und die letzten Zeilen der System-Logs schon mit, dazu Version, Zuordnungen, Befunde und die Werte der Anlage — ohne Zugangsdaten; du schickst es an die Adresse aus unserer Antwort ([Daten-Checker: Diagnose-Paket](HANDBUCH_DATEN_CHECKER.md#diagnose-paket)).

---

## 9. Hintergrund: Energieprofile & Snapshot-Architektur

> Dieser Abschnitt erklärt, **wie eedc die Stunden-/Tages-/Monatswerte erhebt und verdichtet** — als Hintergrund zu den Anzeigen im Cockpit und zur Energieprofil-Pflege ([§5.2](#52-energieprofil-pflege)). Er ist fachlich und ändert sich mit der neuen Oberfläche nicht.

eedc sammelt automatisch stündliche Energiedaten und verdichtet sie zu Tages- und Monatswerten.

### 9.1 Snapshot-basierte Erhebung

Stunden-kWh kommen nicht aus der Integration von Leistungs-Samples, sondern aus **kumulativen Zähler-Snapshots**:

1. **Stündlicher Snapshot-Job** (Cron `:05`) schreibt pro Anlage und zugeordnetem kWh-Sensor den Zählerstand der abgeschlossenen Stunde in die Tabelle `sensor_snapshots` — im HA-Betrieb aus der Summe (`sum`) der HA-Langzeitstatistik, im Standalone-Betrieb aus den MQTT-Energy-Snapshots. Im selben Lauf spiegelt eedc die HA-Statistik in die **gespeicherten Stundenwerte aus Home Assistant**, aus denen die Tages- und Monats-Kennzahlen der Energiebilanz kommen; eine spätere Korrektur in HA gleicht der nächtliche Lauf um 02:45 ab (sofort: „Gespeicherte Stundenwerte jetzt abgleichen“ in der Reparatur-Werkbank, [§5.2](#52-energieprofil-pflege)).
2. **Laufender Tag** (alle 15 Min): der heutige Tag wird mit allen abgeschlossenen Stunden neu gerechnet — im HA-Betrieb aus der HA-Statistik; die Zählerstand-Snapshots sind der Rückfall ohne HA-Statistik (Standalone/MQTT). Die laufende Stunde erscheint im HA-Betrieb nach dem `:05`-Lauf der Folgestunde. Nur MQTT-Zähler bekommen um `:55` einen Vorschauwert, den der `:05`-Lauf ersetzt — die `:55`-Vorschau für HA-Zähler gibt es seit v3.25.18 nicht mehr (sie las den Sensorzustand statt der Statistik-Summe und erzeugte bei Tageszählern Spitzen).
3. **Vortag** (00:15): Stundenwerte und Tageszusammenfassung werden abgeschlossen. Fehlt in HA eine Stunde, steht ihre Energie wie im HA-Energie-Dashboard in der Stunde danach. Im Zählerstand-Pfad ohne HA-Statistik gilt dasselbe: Stunden ohne Stand bleiben leer, die erste Stunde danach trägt die Menge; die Tagessumme bleibt letzter − erster Zählerstand.
4. **Monats-Rollup** beim Monatsabschluss (rechnet fehlende Tage nach; vorhandene bleiben).

### 9.2 Backward-Slot-Konvention

Slot N enthält die Energie aus dem Intervall **[N−1, N)** — „die letzte Stunde". Industriestandard, konsistent mit HA Energy Dashboard, SolarEdge, SMA, Fronius, Tibber. Strompreis-Stunden bleiben Forward (`[N, N+1)`, „gilt ab jetzt").

### 9.3 Strikte NULL-Semantik

Ist für ein Feld **keine** kumulative Zähler-Quelle zugeordnet, bleiben die betroffenen Stunden-Felder `NULL` — statt aus Leistungs-Samples geschätzt zu werden. Im Frontend erscheint ein ⚠-Badge neben IST-Werten bei Datenlücken; ein Klick öffnet den Reparatur-Pfad (siehe [§5.2](#52-energieprofil-pflege)).

### 9.4 Selbstheilung & Sonderfälle

- **Restart-Recovery:** Bei jedem Start holt eedc die Zählerstände der letzten 6 Stunden idempotent nach (aus der HA-Statistik bzw. den MQTT-Snapshots) und rechnet den heutigen Tag sofort neu — so fehlt nach einem Neustart keine Stunde, auch wenn der `:05`-Lauf verpasst wurde.
- **Tagesreset-Zähler:** HA-`utility_meter` mit täglichem Reset („Erzeugung heute") würden um Mitternacht ein stark negatives Delta werfen; eedc erkennt das Muster und nimmt `max(0, Wert)` als Nachtwert.
- **WP-Kompressor-Starts:** optional pro Wärmepumpe über einen Total-Increasing-Zähler; Counter-Felder sind strikt von kWh-Feldern getrennt, damit reine Zähler nicht in die Energiebilanz fließen.

### 9.5 Warum eedc überhaupt speichert

Die HA-History hat nur ~10 Tage Retention. eedc sichert die verdichteten Werte dauerhaft — so bleiben langfristige Analysen (Jahresvergleiche, Speicher-Dimensionierung) möglich, auch wenn HA die Rohdaten längst verworfen hat.

### 9.6 Felder & Vorzeichen

Zur Deutung der Stunden-/Tageswerte:

- **PV** — Summe aller lokalen Erzeuger (PV-Module, Balkonkraftwerk).
- **Verbrauch** — Gesamtverbrauch (Restverbrauch + Wärmepumpe + Wallbox + …).
- **Bezug / Einspeisung** — Netto-Austausch mit dem Stromnetz.
- **Batterie** — positiv = Entladung (Quelle), negativ = Ladung (Senke).
- **Überschuss** = max(0, PV − Verbrauch) je Stunde; **Defizit** = max(0, Verbrauch − PV) je Stunde.
- **SoC** — Batterie-Ladestand als Stundenmittel.

> **Summenregel:** kW-Felder über einen Tag aufsummiert ergeben kWh/Tag (1 Stundenwert × 1 h = kWh). SoC, Temperatur und Strahlung werden **nicht** summiert (sie sind Mittel-/Momentanwerte).

### 9.7 Kraftstoffpreise (EU Weekly Oil Bulletin)

Für die E-Auto-Ersparnis nutzt eedc echte monatliche Benzinpreise aus dem EU Weekly Oil Bulletin (History seit 2005). Der Backfill (Tages-/Monatsebene, siehe [§5.1](#51-monatsdaten--monatsabschluss)/[§5.2](#52-energieprofil-pflege)) setzt nur Werte, wo noch keiner vorhanden ist, und kann gefahrlos mehrfach laufen; ein Scheduler-Job (**täglich 06:00**, dazu ein Lauf kurz nach jedem Start) befüllt neue Tage und Monate automatisch. Bleibt ein Monat trotzdem ohne Preis, meldet das der Daten-Checker mit dem Nachpflegen-Knopf daneben.

---

*Letzte Aktualisierung: 2026-07-25 (v4.0)*
