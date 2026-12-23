
# eedc Handbuch — Teil II: Bedienung

> Dieses Handbuch ist Teil der eedc-Dokumentation.
> Siehe auch: [Teil I: Installation & Einrichtung](HANDBUCH_INSTALLATION.md) | [Teil III: Einstellungen](HANDBUCH_EINSTELLUNGEN.md) | [Wärme & Klima](HANDBUCH_WAERME_KLIMA.md) | [Glossar](GLOSSAR.md)

---

## Inhaltsverzeichnis

1. [Navigation & Grundprinzip](#1-navigation--grundprinzip)
2. [Cockpit — die Zeit-Achse](#2-cockpit--die-zeit-achse)
3. [Komponenten — die Was-Achse](#3-komponenten--die-was-achse)
4. [Auswertungen — die Wie-Achse](#4-auswertungen--die-wie-achse)
5. [Community](#5-community)
6. [Daten erfassen im Alltag](#6-daten-erfassen-im-alltag)
7. [Hilfe in der App](#7-hilfe-in-der-app)
8. [Anhang: Wo ist X hin?](#8-anhang-wo-ist-x-hin)

---

## 1. Navigation & Grundprinzip

eedc ist um **drei Analyse-Achsen** herum aufgebaut. Statt vieler nebeneinander stehender Tabs beantwortet jede Achse eine andere Frage über dieselbe Anlage:

| Achse | Frage | Was du dort findest |
|-------|-------|---------------------|
| **Cockpit** | **Wann?** | Dieselben Kennzahlen auf verschiedenen Zeit-Ebenen: Live, Tag, Monat, Jahr/Gesamt, Aussicht |
| **Komponenten** | **Was?** | Detailsicht je Gerätetyp: PV-Anlage, Speicher, Wärmepumpe, Wallbox, E-Auto, Balkonkraftwerk, Sonstiges |
| **Auswertungen** | **Wie?** | Auswertende Sichten quer über die Zeit: Finanzen, ROI, Prognose-Genauigkeit, CO₂, Tabelle |

Daneben stehen in der oberen Leiste die **Community** (Vergleich mit anderen Anlagen, ohne Namen und Adresse) sowie die beiden Meta-Einträge **Hilfe** und **Einstellungen**.

### 1.1 Die drei Achsen im Detail

- **Cockpit (Wann):** Der Einstieg. Über eine Zeit-Leiste unter der Hauptnavigation wechselst du zwischen **Live** (jetzt), **Tag**, **Monat**, **Jahr/Gesamt** und **Aussicht** (Prognose). Der Aufbau jeder Zeit-Sicht ist bewusst ähnlich — Kennzahlen oben, Hauptdiagramm, dann Detail-Sektionen —, sodass du dich nur einmal orientieren musst.
- **Komponenten (Was):** Für jeden Gerätetyp, den deine Anlage besitzt, erscheint ein eigener Reiter. Er zeigt Status, Aufbau, Verlauf über die ganze Laufzeit, Jahresvergleich, Wirtschaftlichkeit und die Einstellungen genau dieser Komponente. Ein Reiter erscheint nur, wenn du mindestens ein Gerät des Typs erfasst hast.
- **Auswertungen (Wie):** Die auswertenden Gesamtsichten. Über Sub-Reiter erreichst du **Finanzen**, **ROI**, **Prognose** (Genauigkeit gegen IST), **CO₂** und die große **Tabelle** (Werte-Werkbank).

### 1.2 Community, Hilfe und Einstellungen

- **Community** ist ein eigener Hauptbereich mit dem Benchmark-Vergleich (ohne Namen und Adresse) (siehe [§5](#5-community)).
- **Hilfe** öffnet dieses Handbuch direkt in der App — kein Tab-Wechsel, funktioniert auch in der HA-Companion-App (siehe [§7](#7-hilfe-in-der-app)).
- **Einstellungen** führt zu einem **Kachel-Raster** mit allen Konfigurations-Bereichen (Stammdaten, Komponenten erfassen, Infothek, Daten, Integration, Datenquellen, System). Alles Einrichten und Datenpflegen liegt dort — beschrieben in [Teil III: Einstellungen](HANDBUCH_EINSTELLUNGEN.md).

Ganz oben rechts findest du außerdem einen **Theme-Umschalter** (Hell/Dunkel/System) und — auf schmalen Bildschirmen — ein **Hamburger-Menü**, das die Navigation einklappt.

### 1.3 Das Block-Modell: klappen, fokussieren, umsortieren, parken

Fast alle Sichten sind aus **Blöcken** aufgebaut — abgegrenzte Karten wie „Kennzahlen (gesamte Laufzeit)", „Verlauf" oder „Finanzen". Diese Blöcke kannst du an deine Arbeitsweise anpassen:

- **Ein-/Ausklappen:** Klick auf den Block-Kopf klappt ihn zu oder auf. Zwei Sammelknöpfe klappen alle Blöcke einer Sicht auf einmal auf bzw. zu.
- **Fokus / Vollbild (⤢):** Über das Vergrößern-Symbol öffnet sich ein Block als konzentrierte Vollbild-Ansicht — nützlich für ein Diagramm oder eine dichte Tabelle. Die Datums-/Zeit-Navigation der Sicht läuft im Fokus oben mit.
- **Link / Einbetten:** In der Kopfzeile des Fokus steht ein Knopf **„Link / Einbetten"**. Er zeigt die Adresse, unter der genau diese eine Anzeige direkt aufgeht — zum Weitergeben oder für eine **Webseiten-Karte** im Home-Assistant-Dashboard (siehe [§1.5](#15-eine-eedc-anzeige-im-home-assistant-dashboard)). Ist gerade die Tabellen-Ablesung offen, trägt die Adresse das mit.
- **Reihenfolge ändern (↑ ↓):** In Cockpit- und Komponenten-Sichten lassen sich Blöcke verschieben, sodass du die für dich wichtigsten oben hast.
- **Einzelne Anzeigen parken:** Nicht nur ganze Blöcke, sondern einzelne Kacheln, Diagramme oder Tabellen kannst du **parken** (ausblenden). Am Seitenende zeigt eine Zeile „Geparkt (n)", über die du Geparktes jederzeit wieder einblendest. Ist alles in einem Block geparkt, verschwindet der Block selbst.

Deine Klapp-Zustände, die Reihenfolge und die geparkten Elemente werden **pro Sicht im Browser gespeichert** und bleiben nach einem Neustart erhalten. Gespeichert wird, was du selbst stellst: der Klapp-Zustand, sobald du einen Block auf- oder zuklappst, die Reihenfolge, sobald du einen Block verschiebst. Bis dahin beginnt jeder Block so, wie er vorgesehen ist – auch einer, der erst kurz nach dem Rest der Sicht erscheint (etwa „CO₂-Bilanz“ in *Cockpit → Jahr*): eingeklappt, wenn er eingeklappt vorgesehen ist, und an seinem Platz. Ein **Zurücksetzen**-Knopf stellt die Standard-Anordnung einer Sicht wieder her und löscht dabei das Gespeicherte der Sicht.

> **Hinweis zum Layout:** eedc ist als datendichte Analyse-App primär für den Desktop gedacht. Live, Cockpit-Monat und die Komponenten-Sichten funktionieren auch am Smartphone gut; für die datendichten Tabellen (Auswertungen → Tabelle, Cockpit → Aussicht) empfehlen wir Querformat oder Desktop. **Weggesperrt ist dabei nichts:** wo eine Tabelle auf einem schmalen Bildschirm nicht lesbar wäre, zeigt eedc dieselben Daten als **Karten** — eine je Zeile —, etwa in *Auswertungen → Prognose*, in den Komponenten-Finanzen und im T-Konto. Bei stark erhöhtem Anzeigezoom (iOS „Größerer Text", HA-Companion-Seitenzoom) können einzelne Layouts eng werden — eine bewusste Designentscheidung statt Layout-Patches, die den datendichten Charakter aufweichen würden.

### 1.4 Anlagen-Auswahl und Status-Fußzeile

- **Anlagen-Auswahl:** Hast du mehrere Anlagen angelegt, wählst du die aktive Anlage über den **Anlagen-Selektor** in der oberen Leiste. Alle Sichten beziehen sich dann auf diese Anlage; die Auswahl wird gemerkt.
- **Status-Fußzeile:** Am unteren Rand läuft eine dünne Statusleiste mit drei Zonen:
  - **Links (global):** installations-weite Hinweise — die Zahl der **Daten-Checker**-Befunde (nur wenn es welche gibt), aktuelle **Version / Update-Verfügbarkeit**, ein **offener Monatsabschluss**, der **Community-Teilen**-Status und die **MQTT-Verbindung**. Jedes Symbol öffnet bei Tipp/Klick ein kleines Popover mit Erklärung und oft einem Direktsprung zur passenden Stelle. Die Daten-Checker-Zahl erscheint beim Start erst etwa zwei Sekunden, nachdem die geöffnete Sicht geladen ist — die Prüfung läuft danach, damit sie den Aufbau der Sicht nicht bremst.
  - **Rechts (Sicht):** die **Frische** der gerade gezeigten Daten (z. B. ein Live-Punkt mit „(5 s)").
  - **Ganz rechts (Meta):** ein Demo-Schalter (nur im Debug-Betrieb).

  Die Farbe eines Symbols folgt der Schwere (grün = ok, blau = Info, amber = Warnung, rot = Fehler, grau = kein Zustand).

- **Symbol «siehe Daten-Checker» am Wert:** Das Zeichen des Daten-Checkers aus der Status-Fußzeile steht auch direkt neben einem Wert, der fehlt («—»), wenn der Daten-Checker den Grund kennt — etwa in *Cockpit → Tag* an **PV-Erzeugung**, **Einspeisung** oder **Netzbezug**, wenn der zugeordnete Zähler an diesem Tag keine Werte geliefert hat. Fährst du mit der Maus darüber, erscheint eine Zeile mit dem Grund; ein Klick öffnet den passenden Befund im Daten-Checker mit seinem Lösungsweg. Auf dem Handy zeigt das erste Antippen die Zeile, das zweite öffnet den Befund. Die Farbe folgt der Schwere des Befunds. Der Daten-Checker nennt solche Tage für die letzten 90 Tage. In *Cockpit → Monat* steht das Zeichen an einem Wert, der für einen abgeschlossenen Monat fehlt, wenn der Daten-Checker den Monat nennt («Zähler hat für abgeschlossene Monate keinen Monatswert» oder «Einspeisung oder Netzbezug nicht erfasst»); in *Cockpit → Jahr* steht es über dem Vergleich (IST, Vorjahr, Ø) neben dem Hinweis «Summe unvollständig» — mit der Anzahl der Befunde, je Befund einer Zeile mit Größe und Monaten, und ein Klick öffnet den ersten. In *Auswertungen → ROI* steht es an einer Komponente, die eedc nicht bewertet. Steht das Zeichen, steht daneben kein Satz zum Grund. Nennt kein Befund den Monat (etwa vor dem ersten Wert des Zählers oder im laufenden Monat), steht am «—» nichts.

- **Ladezeit und „Stand HH:MM“:** Die aufwendigen Zahlen (Monat, Jahr, Finanzen, ROI, Aussichten, Daten-Checker u. a.) rechnet
  eedc im Hintergrund vorab und hält sie bereit — die Sicht erscheint dann ohne Wartezeit. Im Kopf von *Cockpit → Tag*,
  *Monat* und *Jahr* steht klein **„Stand HH:MM“**: die Uhrzeit, zu der eedc die ältesten Zahlen der Ansicht gerechnet hat.
  - Den **laufenden** Tag, Monat und das laufende Jahr rechnet eedc nach jeder neuen Stunde und alle 15 Minuten neu; diese
    Zahlen sind also höchstens etwa eine Viertelstunde alt. Ebenso die Jahressicht eines **vergangenen** Jahres und die
    Tagesdetails eines vergangenen Tages: sie enthalten Werte, die sich mit der Zeit ändern (den Durchschnitt über alle
    Jahre bzw. das Tages-Soll mit dem Lernfaktor von heute).
  - **Vergangene** Monate (und die übrigen Werte vergangener Tage) gelten bis zum nächsten Morgen (eedc rechnet sie um 06:37
    neu), bis eedc für diesen Zeitraum etwas Neues speichert, oder bis du **Aktualisieren** drückst. Eine nachträgliche
    Korrektur in der Home-Assistant-Statistik an einem vergangenen Monat ohne Abschluss zeigt eedc also am nächsten Morgen
    oder nach **Aktualisieren**.
  - **Änderst du etwas** (Monatsabschluss, Gerät, Tarif, Zuordnung, ein Korrektur-Lauf, den du startest …), verwirft eedc die
    vorgehaltenen Zahlen der Anlage sofort — auch alles, was ein so gestarteter Lauf danach im Hintergrund schreibt — und
    rechnet sie im Hintergrund neu; der nächste Aufruf zeigt nie den Stand von vor der Änderung. Wechselst du direkt nach dem
    Speichern in eine Sicht, dauert sie einmal so lange wie früher.
  - **Speichert eedc selbst etwas** (die Tagesprognose, die *Cockpit → Live* alle fünf Minuten abruft, einen fehlenden
    Zählerstand, den eedc beim Anzeigen aus Home Assistant nachträgt, die Läufe nach dem Start, die stündlichen und
    nächtlichen Läufe), erscheint die Sicht sofort mit ihrem **bisherigen Stand** — „Stand HH:MM“ nennt seine Uhrzeit —,
    und eedc rechnet etwa zehn Sekunden später im Hintergrund nach; der nächste Aufruf der Sicht zeigt die neuen Zahlen.
    Die Tagesprognose speichert eedc nur, wenn sie sich geändert hat. Vergangene Monate und Tage, die eine solche Speicherung
    berührt, rechnet eedc beim nächsten Aufruf neu.
  - **Aktualisieren** im Kopf rechnet die ganze Ansicht sofort neu — alle Blöcke, nicht nur die Kennzahlen; „Stand“ zeigt
    danach die Uhrzeit des Klicks. In *Cockpit → Monat* und *Jahr* gilt das auch für einen vergangenen Monat bzw. ein
    vergangenes Jahr, ebenso in *Cockpit → Aussicht*.
  - Ist Home Assistant gerade nicht erreichbar (oder schlägt ein Abruf fehl), zeigt eedc wie bisher, was es ohne diese Werte
    rechnen kann, hält diese Zahlen aber nicht vor: der nächste Aufruf rechnet wieder neu.
  - Kommen Werte über MQTT, hält eedc in den ersten Minuten nach einem Neustart nichts vor, bis die erste MQTT-Nachricht da
    ist (höchstens 5 Minuten).
  - Direkt nach einem Neustart von eedc rechnet eedc zuerst Monat und Jahr, dann die übrigen Sichten — darunter genau den Tag,
    den Monat und die Tarifpreise, die *Cockpit → Tag*, *Cockpit → Monat* und *Auswertungen → ROI* beim Öffnen wählen —, den
    Daten-Checker zuletzt; danach, wenn nichts anderes zu tun ist, die vergangenen Monate. Öffnest du eine Sicht, bevor eedc
    damit fertig ist, rechnet sie wie bisher beim Aufruf.

### 1.5 Eine eedc-Anzeige im Home-Assistant-Dashboard

Manchmal will man nur **eine** Anzeige sehen — den Energiefluss auf dem Wandtablet, die Energie-Bilanz des Monats neben den übrigen HA-Karten. Dafür gibt es den **Fokus-Link**: eine Adresse, die eedc mit genau dieser Anzeige im Vollbild öffnet, ohne die übrige Sicht.

**So kommt die Anzeige ins Dashboard:**

1. In eedc die gewünschte Anzeige über **⤢ Fokus / Vollbild** öffnen.
2. In der Kopfzeile auf **„Link / Einbetten"** klicken und die Adresse **kopieren**.
3. In Home Assistant: **Dashboard bearbeiten → Karte hinzufügen** und die Adresse einfügen — in die **eedc-Karte** (`custom:eedc-card`, empfohlen beim Betrieb als App, siehe unten) oder in eine **Webseiten-Karte**. Die Kartenhöhe stellst du dort ein (`aspect_ratio`).

Die Karte zeigt dann **nur diese Anzeige** — ohne Navigation, ohne „Zurück", ohne Theme-Umschalter. Das ist Absicht: In einem Dashboard ist die Karte ein Baustein, kein zweites Programm; der Rückweg ist das Dashboard drumherum. Das **Theme folgt dem Gerät** (hell/dunkel), damit die Karte zum übrigen Dashboard passt.

**Beispiele** (die Adresse aus dem Knopf enthält zusätzlich deinen eedc-Host):

| Anzeige | Adresse |
| --- | --- |
| Energiefluss | `#/cockpit/live?fokus=live:energiefluss` |
| Auf einen Blick | `#/cockpit/live?fokus=live:auf-einen-blick` |
| Wetter heute | `#/cockpit/live?fokus=live:wetter-heute` |
| Tagesverlauf | `#/cockpit/live?fokus=live:tagesverlauf` |
| Börsenpreis heute & morgen | `#/cockpit/live?fokus=live:boersenpreis` |
| Energie-Bilanz (Tag) | `#/cockpit/tag?fokus=bilanz` |
| Energie-Bilanz (Monat) | `#/cockpit/monat?fokus=bilanz` |
| Energie-Bilanz (Jahr) | `#/cockpit/jahr?fokus=bilanz` |

Jede Anzeige mit einem ⤢ hat eine solche Adresse — die Liste oben sind nur die naheliegenden Beispiele.

**Was du dazu wissen solltest:**

- **Am besten mit der eedc-Karte.** Die Webseiten-Karte braucht eine Verbindung zum Add-on, und die legt Home Assistant nur beim Öffnen des eedc-Panels an. Nach jedem **Neustart von Browser oder Home-Assistant-App** — auch wenn du dabei angemeldet bleibst — und auf einem neuen Gerät zeigt sie deshalb „401: Unauthorized", bis du eedc einmal in der Seitenleiste öffnest. Die **eedc-Karte** ([eedc-card](https://github.com/supernova1963/eedc-card); wie du sie installierst, steht dort) legt diese Verbindung selbst an und hält sie, solange das Dashboard angezeigt wird — mit derselben Adresse aus „Link / Einbetten":

  ```yaml
  type: custom:eedc-card
  url: <Adresse aus „Link / Einbetten">
  ```

  Geprüft haben wir die eedc-Karte im Browser. Anwender nutzen sie auf einem Android-Wandtablet im **Fully Kiosk Browser** und in der freien Kiosk-App [Kiosk Satellite](https://kiosksatellite.com), jeweils auch mit einem **eingeschränkten Home-Assistant-Benutzer** — die Karte braucht keine Administrator-Rechte; Kiosk Satellite meldet sich dafür mit einem langlebigen Zugriffstoken dieses Benutzers an. **Ab Home Assistant 2026.12 braucht ein Benutzer ohne Administrator-Rechte dafür die eedc-Karte 0.1.1 oder neuer** — die ältere Fassung meldet ihm dort „Home Assistant hat die Verbindung zu eedc abgelehnt … Unauthorized". Das haben wir im Browser mit einem solchen Benutzer geprüft, auch im Kiosk-Modus. In der Home-Assistant-App auf Handy oder Tablet ist sie weiter ungeprüft.
- **Bleibst du bei der Webseiten-Karte:** nach einem Neustart einmal **eedc** in der Seitenleiste öffnen und das Dashboard neu laden. Danach hält die Verbindung — im Test war eine Karte auch nach einer Viertelstunde ohne geöffnetes Panel noch erreichbar und ließ sich neu laden. Zeigt die Karte stattdessen einen eedc-Fehler wie „nicht erreichbar", ist das Add-on gerade nicht da (Neustart, Update); sie holt sich die Anzeige beim nächsten Abruf von selbst.
- **Chart ⇄ Tabelle und die Zeitraum-Auswahl bleiben bedienbar.** In den Bilanzen blätterst du also auch in der Karte durch Tage, Monate oder Jahre.
- **Geparktes bleibt geparkt — und in der Karte lässt sich nichts zurückholen** (der Parkplatz liegt außerhalb des Vollbilds). Schneide die Anzeige deshalb **vorher** in eedc zu; beim Börsenpreis-Block etwa lassen sich einzelne Kennzahlen und die Kurve getrennt parken. Geparkt wird pro Gerät und Browser: Ein Wandtablet kann eine andere Auswahl zeigen als dein Rechner.
- **Ein fester Zeitraum:** `datum`, `jahr`, `monat` und `h` laufen weiter mit. `#/cockpit/monat?jahr=2025&monat=3&fokus=bilanz` zeigt immer den März 2025. Ohne diese Angaben zeigt die Karte den laufenden Zeitraum — meistens das, was man will.
- **Tabelle statt Diagramm:** `&ansicht=tabelle` startet die Anzeige in der Tabellen-Ablesung, sofern sie eine hat.
- **Ein bestimmtes Gerät:** Auf einer Komponenten-Seite mit **mehreren** Geräten desselben Typs (zwei Wallboxen, zwei Autos …) hängt „Link / Einbetten" das gewählte Gerät als `&geraet=<Nummer>` an, z. B. `#/komponenten/wallbox?fokus=ueberblick&geraet=31`. Ohne die Angabe — oder mit einer Nummer, die es nicht mehr gibt — zeigt die Karte das erste Gerät der Liste. Bei nur einem Gerät bleibt die Adresse ohne Nummer.
- **Die Adressen sind stabil.** Wir behandeln die Anzeige-Namen in diesen Links als Zusage: Sie werden nicht ohne Not umbenannt, und wenn doch, steht es im Änderungsprotokoll.
- **Findet eedc die Anzeige nicht**, sagt die Karte das im Klartext („Die Anzeige … gibt es in dieser Sicht nicht (mehr) …") statt kommentarlos etwas anderes zu zeigen. Häufigster Grund: Tippfehler in der Adresse, geparkte Anzeige oder ein Zeitraum ohne Daten.
- **Standalone-Betrieb:** Läuft eedc über HTTP und dein Home Assistant über HTTPS, blockiert der Browser die Einbettung (Mixed Content). Der Link funktioniert dann direkt im Browser, aber nicht als Karte. Als Add-on über den Ingress tritt das nicht auf.
- **Home Assistant baut die Ansichten nicht nach.** Die Karte ist eedc in einem Rahmen. Wer eedc-**Zahlen** in eigenen HA-Karten verrechnen will, nutzt den HA-Export (siehe [Teil III: Einstellungen](HANDBUCH_EINSTELLUNGEN.md)) — eedc stellt seine Kennzahlen als HA-Sensoren bereit.

---

## 2. Cockpit — die Zeit-Achse

Das Cockpit zeigt die Bilanz und die Kennzahlen deiner Anlage auf **fünf Zeit-Ebenen**. Du wechselst sie über die Zeit-Leiste direkt unter der Hauptnavigation:

**Live · Tag · Monat · Jahr/Gesamt · Aussicht**

Nach dem Start landest du auf der **Sicht, die du zuletzt offen hattest** — auch wenn du über die Seitenleiste von Home
Assistant oder aus einem anderen Dashboard zurückkommst (Home Assistant lädt eedc dabei neu). Gemerkt wird nur die Sicht,
nicht der gewählte Tag, Monat oder das Jahr; die Anlage merkt sich eedc getrennt. Beim allerersten Start, wenn der Browser
nichts speichern darf, oder wenn es die gemerkte Sicht nicht mehr gibt, beginnt eedc auf **Live**. Eine Adresse mit
eigener Sicht (Lesezeichen, Dashboard-Karte, [§1.5](#15-eine-eedc-anzeige-im-home-assistant-dashboard)) öffnet immer genau
diese und ändert die gemerkte Sicht nicht.

### 2.1 Live

Live zeigt **Echtzeit-Leistungsdaten** deiner gesamten Anlage und aktualisiert sich alle 5 Sekunden.

**Energiefluss-Diagramm** — das zentrale, animierte Element (ähnlich dem HA Energy Dashboard):

- **Haus** in der Mitte als Senke — die Zahl darin ist der **Restverbrauch**, darunter steht deshalb das Wort **„Rest"** (= Gesamtverbrauch − separat erfasste Verbraucher wie Wallbox oder Wärmepumpe). Direkt unter dem Kreis steht **„gesamt …"**: was das Haus gerade insgesamt verbraucht (Quellen − Einspeisung − Speicherladung − Abgabe an Dritte; nachts also Netzbezug minus das, was der Speicher aus dem Netz lädt). Ohne Netz-Sensor fehlt diese Zeile, weil die Bilanz dann offen ist. Der Tooltip nennt beide Formeln und darunter den Gesamtverbrauch des Tages
- **Erzeuger** (PV-Module, Balkonkraftwerk) oben
- **Netz** links (bidirektional) — die Kachel nennt die Richtung als Wort: **„Bezug"**, **„Einspeisung"** oder **„Balance"** (innerhalb der Netz-Toleranz aus den Stammdaten)
- **Speicher** rechts (bidirektional: Laden / Entladen)
- **Verbraucher** (Wärmepumpe, Wallbox, E-Auto ohne Wallbox, Sonstige — auch ein BHKW) unten

Die **animierten Flusslinien** zeigen Richtung und Stärke: Liniendicke und Animationsgeschwindigkeit steigen mit der Leistung, Farbcodierung nach Komponententyp. Im **Lite-Modus** trägt jede Linie am Haus eine kleine **Pfeilspitze** in ihrer Farbe — ins Haus bei Quellen, hinaus bei Verbrauchern (im Effekt-Modus zeigen die laufenden Punkte die Richtung). Die **Netz-Farbe** wechselt dynamisch: grün (Balance), orange (Einspeisung), rot (Netzbezug). Bei einer **Wärmepumpe oder Klimaanlage** steht der Betriebsmodus als **Chip** in der Farbe der Funktion (Heizen rot, Warmwasser blau, Kühlen hellblau …); meldet Home Assistant **„Leerlauf"** (Gerät steht auf Heizen, der Verdichter pausiert), wird der Chip blass und heißt „Leerlauf", der Tooltip nennt „Heizen · Leerlauf" ([Wärme & Klima → Schritt 4, „Leerlauf behält deinen Modus"](HANDBUCH_WAERME_KLIMA.md#schritt-4--betriebsart-erfassen-optional-aber-lohnend)). Bei Speichern, bei der Wallbox (Ladestand ihres Autos) und bei E-Autos ohne Wallbox wird der **Ladezustand (SoC)** als Pegel im Knoten dargestellt (rot < 20 %, gelb 20–50 %, grün > 50 %).

**Eine Reihe je Bereich.** Erzeuger, Verbraucher und Speicher stehen jeweils in **einer** Reihe (die Speicher in einer Spalte), jede Linie endet am Haus — keine Linie kreuzt eine andere. Die Karte wird dabei **nie höher**, egal wie viele Geräte deine Anlage hat:

- **Am breiten Bildschirm** verkleinert eedc zuerst die ganze Zeichnung, damit alle Kacheln einzeln in ihre Reihe passen. Die Beschriftung bleibt dabei mindestens 12 px groß (bzw. so groß wie bisher, wenn sie schon kleiner war). Erst wenn das nicht mehr reicht, fasst eedc gleichartige Geräte zu **Gruppen** zusammen. (Lässt sich nichts mehr zusammenfassen, verkleinert eedc weiter — lieber kleiner als übereinander.)
- **Auf dem Handy** (Karte schmaler als 500 px) wird nicht verkleinert; eine Reihe fasst drei Kacheln (unter 375 px Kartenbreite) bzw. vier. Was mehr ist, wird gruppiert.

**Gruppen.** Gruppiert wird nur Gleichartiges, und zwar schrittweise — nur so weit, bis die Reihe passt:

- **Oben (PV):** zuerst nach **Ausrichtung** („Süd (5)", „Ost (2)" …; Module ohne gepflegte Ausrichtung sammelt „Weitere"), dann nach **Wechselrichter bzw. Balkonkraftwerk** („Name (n)"), zuletzt alle zusammen als **„PV gesamt"**.
- **Rechts (Speicher):** mehrere Speicher stehen übereinander; stießen sie dabei an eine Nachbarkachel, an den „Gesamtleistung"-Rahmen oder ans Haus, zeigt eedc eine Kachel **„Speicher (n)"** mit dem Saldo aus Laden und Entladen.
- **Unten (Verbraucher):** zuerst der Gerätetyp mit den meisten Kacheln — **„Wärmepumpen"**, **„Laden"** (Wallboxen), **„E-Autos"**, **„Sonstige"**. Ein BHKW kommt nie in eine Gruppe mit Verbrauchern. Auf dem Handy fasst eedc notfalls einzelne Verbraucher unter **„Weitere"** zusammen.
- **Links** steht nur das Netz.

Eine Gruppenkachel erkennst du an den zwei versetzten Rahmen dahinter („hier liegen mehrere") und an der Anzahl im Namen. Sie zeigt die **Summe** ihrer Geräte; Auslastung (PV), Ladestand (Speicher, nach Kapazität gewichtet) und den Heute-Wert zeigt sie nur, wenn sie ihn für **jedes** Gerät kennt — sonst keinen, statt einen zu kleinen. Der Tooltip nennt jedes Gerät in einer eigenen Zeile.

**Liste mit Balken.** Ein Klick (oder Tipp) auf eine Gruppenkachel öffnet die Gruppe als Liste: je Gerät der Name, die aktuelle Leistung als Balken (gemessen am stärksten Gerät der Gruppe) und der Wert, dazu je nach Typ die Auslastung mit Ausrichtung und Wechselrichter (PV), ob der Speicher lädt, entlädt oder ruht, samt Ladestand und nutzbarer Kapazität, die Autos an der Wallbox, die Betriebsart der Wärmepumpe oder die Kategorie eines sonstigen Geräts — und bei jedem Gerät, dessen Tageswert eedc kennt, „heute … kWh" (fehlt er, steht dort nichts statt einer Null). Die Liste läuft mit den Live-Werten mit; gibt es die Gruppe nicht mehr (etwa weil nach dem Drehen des Tablets wieder alle Kacheln einzeln Platz haben), schließt sie sich von selbst. **Mit der Tastatur:** Die Gruppenkachel ist mit Tab erreichbar, Enter oder Leertaste öffnet die Liste, Esc schließt sie (ein offenes Vollbild darunter bleibt stehen), und der Fokus kehrt zur Kachel zurück.

**Das Auto steckt in der Wallbox-Kachel.** Ein E-Auto hinter einer Wallbox hat keine eigene Kachel mehr — sein Strom fließt durch die Wallbox, eine zweite Kachel zeigte ihn doppelt und zöge eine eigene Linie. Du findest es in der Kachel seiner Wallbox:

- **Eine Wallbox:** Die Kachel nennt das Auto mit Ladestand („ID.4 52 %"), der Pegel ist sein Ladestand. Hängen mehrere Autos an dieser Wallbox, zeigt sie das eine, das gerade lädt; lädt keines (oder mehr als eines), stehen die Ladestände nebeneinander („64 · 81 %"), ohne Pegel.
- **Zwei oder mehr Wallboxen** (die gerade Werte liefern): Die Kacheln zeigen kein Auto. Der Tooltip und die Liste nennen alle Autos mit Ladestand und sagen dazu: „Welches Auto an welcher Wallbox lädt, weiß eedc noch nicht."
- **Die Steuerung meldet das Fahrzeug** (Feld „Fahrzeug am Ladepunkt", z. B. evcc): Dann zeigt die Kachel dieser Wallbox genau das gemeldete Auto, auch bei mehreren Wallboxen — wie bei einer einzigen Wallbox. Die anderen Wallboxen nennen dieses Auto nicht mehr; bleibt genau eine ohne Meldung, gilt die Zuordnung dort ebenfalls als eindeutig ([§3.6](#36-wallbox)).
- **V2H:** Gibt ein Auto Strom ins Haus ab, nennt der Tooltip die Leistung („entlädt 2,00 kW (V2H)"); hängt es allein an der einzigen Wallbox, steht in der Kachel zusätzlich „· entlädt".
- **Ohne Wallbox** (keine erfasst oder keine liefert gerade Werte) behält jedes E-Auto seine eigene Kachel; mehrere bündelt eedc bei Platzmangel als „E-Autos".

**„Gesamtleistung" über der PV-Reihe.** Zeigt der Energiefluss mehr als einen PV-Erzeuger (mehrere Strings, ein Balkonkraftwerk neben dem Dach …), fasst ein feiner Rahmen die PV-Kacheln zusammen, und ein Schild darauf nennt die **Gesamtleistung** aller PV-Erzeuger — ohne Speicher und Netz, und ohne ein BHKW. Das gilt auch, wenn eedc die PV-Kacheln gerade gruppiert. Bei nur einem PV-Erzeuger entfällt beides, weil seine Kachel denselben Wert schon zeigt; nachts, wenn die Summe 0 ist, ebenfalls. Das **Soll** — die PV-Leistung, die die Prognose für die laufende Stunde erwartet (sofern eine vorliegt) — steht mit auf diesem Schild („Gesamtleistung 8,2 kW · Soll ~3,9 kW“), bei nur einem PV-Erzeuger als zweite Zeile in seiner Kachel („Soll ~3,9 kW“), ohne PV-Leistungssensor als Schild über dem Haus („Solar Soll ~3,9 kW“).

> **E-Auto an der Wallbox, auch mit V2H:** Hinter einer Wallbox bucht die Wallbox. Lädt das Auto, zählt die Ladung einmal — als Verbrauch der Wallbox —, und das Auto erscheint in ihrer Kachel (siehe oben). Speist ein V2H-fähiges Auto ins Haus zurück, zählt die Entladung einmal wie eine Speicher-Entladung in Autarkie und Eigenverbrauch: gebucht von der Wallbox, wenn sie den negativen Wert misst — dann fließt ihre Linie zum Haus —, sonst vom Auto. Mit einem V2H-fähigen Auto liest eedc die Wallbox deshalb **mit Vorzeichen**: Zeigt sie beim **Laden** einen negativen Wert, ist ihr Sensor andersherum angeschlossen — dann unter **Einstellungen → Datenquellen** am Leistungswert der Wallbox **„Vorzeichen umkehren" (⇅)** einschalten.

- **Hintergrund-Varianten** (Auswahl im Kopf des Energieflusses): Tech (Standard), Haus, Sunset, Alpen sowie die Foto-Hintergründe Alpenpanorama, Milchstraße, Dolomiten, Nebula, Sternennacht und Exoplanet. **Haus** zeigt dieselbe Verteilung wie Tech — dieselben Kacheln, Gruppen und Linien —, dahinter liegt ein KI-erzeugtes Beispielbild einer PV-Anlage. Das Bild zeigt immer alle Gerätetypen; welche es in deiner Anlage gibt, zeigen die Kacheln. Tag und Nacht folgen dem hellen bzw. dunklen Thema.
- **Lite- vs. Effekt-Modus:** Auf schwächeren Mobile-Geräten schaltet eedc automatisch in einen reduzierten Lite-Modus; im Effekt-Modus laufen zusätzlich Sonnenstrahlen, Reflexionen, Schneefunkeln und SoC-Partikel. Manueller Umschalter im Kopf.

**Tageswerte (bilanztreu sortiert)** — unterhalb des Diagramms als Kacheln, von den Quellen über den Eigenverbrauch zu den Verbrauchern:

1. **PV-Erzeugung** (heute, kWh)
2. **Batterie** (Lade- und Entladebilanz)
3. **Eigenverbrauch** (in % der PV-Erzeugung, gedeckelt auf 100 % — durch zusätzliche Batterie-Entladung aus Vortagen kann die Quote rechnerisch darüber laufen, das ist visuell nicht sinnvoll)
4. **Netzbezug**
5. **Gesamtverbrauch** = PV-Erzeugung + Netzbezug + Batterie-Entladung − Einspeisung − Batterie-Ladung (alles, was das Haus heute verbraucht hat; die Netzladung des Speichers zählt darin nur einmal)

**Netzstrom über den Speicher.** Lädt dein Speicher aus dem Netz und ist am Speicher der Zähler „Netzladung“ zugeordnet, zählt der Strom, den der Speicher aus dieser Netzladung wieder abgibt, nicht als Eigenverbrauch und nicht für die Autarkie; der Tooltip von „Eigenverbrauch“ und „Gesamtverbrauch“ nennt ihn („Netzstrom über den Speicher … kWh“). Ohne Netzlade-Zähler zählt die ganze Entladung als Eigenverbrauch, und die Autarkie fällt nie unter 0 % ([Daten-Checker §4.22a](HANDBUCH_DATEN_CHECKER.md#422a-speicher--netzladung-ohne-zaehler)).
6. **Einspeisung** (PV-Überschuss ins Netz)

**Woher die Tageswerte kommen:** Ist für eine Größe ein Zählerstand (kWh) zugeordnet — PV, Einspeisung, Netzbezug, Speicher (Ladung/Entladung), Wärmepumpe, Wallbox, sonstige Geräte —, liest eedc den Zuwachs dieses Zählers seit Mitternacht; nur ohne Zähler rechnet es die Menge aus der Leistung hoch. Das gilt auch für den „heute"-Wert im Tooltip eines Geräts und auch dann, wenn das Netz über einen Kombi-Sensor (±) zugeordnet ist. Die **PV-Erzeugung** ist die Summe ihrer Erzeuger, jeder mit seiner Messung: der Zuwachs seines Zählers, und wo ein Erzeuger (etwa ein Balkonkraftwerk) nur einen Leistungssensor hat, die daraus hochgerechnete Menge; ist ein PV-Gesamtzähler der Anlage zugeordnet, gilt dessen Zuwachs als Summe. Bei kurzen Lastspitzen (etwa einem Heizstab) kann die hochgerechnete Menge deutlich vom Zähler abweichen.

**Tagesverlauf-Diagramm** — Linien-/Flächendiagramm für PV/Verbrauch/Speicher, mit gepunkteter **Strompreis-Linie** auf zweiter Y-Achse:

- Ist ein eigener Strompreis-Sensor als Datenquelle zugeordnet (Tibber, aWATTar, EPEX, eigener Template-Sensor), heißt die Linie „Strompreis".
- Ohne eigenen Sensor greift automatisch der **EPEX-Börsenpreis** (DE/AT via aWATTar-API) → Linie „Börsenpreis (EPEX)"; auch die frühen Morgenstunden vor dem ersten Sensor-Wert werden so aufgefüllt.
- Ein Klick auf einen Legenden-Eintrag schaltet die jeweilige Serie ein oder aus.

Woher die Kurve kommt — drei Wege:

- **Mit Home Assistant und Zuordnung** aus den Leistungen, die du unter *Einstellungen → Datenquellen* einem
  Home-Assistant-Sensor zugeordnet hast — rückwirkend, so weit der Verlauf in Home Assistant reicht.
- **Mit Home Assistant, Geräte über MQTT (Mischform)**: Liefert ein Gerät seine Leistung nur über die
  MQTT-Inbound-Topics (kein Home-Assistant-Sensor zugeordnet), zeichnet eedc es aus seinen eigenen MQTT-Aufzeichnungen —
  neben den Geräten aus Home Assistant im selben Diagramm. Netz, Gesamt-PV und Preis kommen dabei aus Home Assistant,
  wenn sie dort zugeordnet sind; ist dort gar nichts für Leistung, Netz oder Preis zugeordnet, kommt die ganze Kurve aus
  MQTT. Ein Gerät mit Home-Assistant-Sensor bleibt bei Home Assistant, auch wenn es zusätzlich über MQTT sendet. Das gilt,
  solange unter *Einstellungen → Integration → MQTT-Broker* „Daten über MQTT empfangen (Import)" an ist.
- **Ohne Home Assistant (Standalone, MQTT-Inbound)** aus denselben MQTT-Aufzeichnungen — auch ohne jede Zuordnung unter
  *Datenquellen*.

Die MQTT-Aufzeichnungen zeigen den Verlauf ab der ersten Aufzeichnung (alle 5 Minuten, 15 Tage aufbewahrt); eine
Historie von vor dem Einrichten gibt es nicht. Jeder Punkt ist ein **zeitgewichtetes 5-Minuten-Mittel** statt eines
einzelnen Momentanwerts: eine taktende Wärmepumpe erscheint als ihr mittlerer Verbrauch, nicht als zufällige Spitze oder
Lücke. Ist Home Assistant bei zugeordneten Leistungen nicht erreichbar oder liefert es für den Tag nichts, zeichnet eedc
die Kurve ebenfalls aus diesen MQTT-Aufzeichnungen, sofern es welche gibt. Gibt es weder eine Zuordnung noch
MQTT-Aufzeichnungen, steht an der Stelle der Kurve ein Satz, der das sagt (die Tageswerte kommen weiter aus den Zählern).

**Börsenpreis heute & morgen** — ein eigener Block mit der **Day-Ahead-Kurve** über zwei Tage
auf einer durchgehenden Zeitachse:

- Die Linie ist **nach Preisniveau abgestuft**: **grün** unterhalb deiner Günstig-Schwelle,
  **lila** zwischen Schwelle und Tagesdurchschnitt, **rot** darüber. Zusammenhängende
  günstige Stunden sind zusätzlich als Fläche hinterlegt.
- Die **fünf günstigsten Stunden tragen die Ziffern 1–5** — je einmal für das Tag- und das
  Nachtfenster, also bis zu zehn Ziffern am Tag. Es ist derselbe Rang, den der Sensor
  `eedc_preis_rang` meldet. ⚠ **Rang und „günstig" sind zwei Aussagen:** die Fläche zeigt
  *alle* Stunden unter der Schwelle (das können mehr als fünf sein — die Zahl dient in
  Automationen als Teiler und ist deshalb nicht gedeckelt), die Ziffer zeigt die besten fünf.
- Darüber die Kennzahlen für **heute**, in dieser Reihenfolge: **aktueller Preis**,
  der **Endpreis jetzt** (nur mit zugeordnetem Strompreis-Sensor, s. u.),
  **Höchst-** und **Tiefstpreis** des Tages, das **Monatsmittel** der bisher aufgezeichneten
  Stunden, der **Ø heute** (das Mittel *aller* Stunden dieses Tages), der **Ø ohne die 3
  teuersten Stunden**, die **Günstig-Schwelle** samt Anzahl der Stunden darunter und der
  **Abstand zum Ø in ct/kWh**.

  > **Warum zwei Durchschnitte nebeneinander stehen.** Sie beantworten verschiedene Fragen.
  > *Ø heute* sagt, was der Strom an diesem Tag im Mittel kostet — die Zahl, nach der man
  > zuerst fragt. *Ø ohne die 3 teuersten Stunden* ist die **Bezugsgröße der Günstig-Schwelle**:
  > Ohne den Ausschluss der Spitzen zöge ein einzelner teurer Abend die Grenze nach oben und
  > machte Stunden „günstig", die es nicht sind. Auch der **Abstand zum Ø** bezieht sich auf
  > diesen zweiten Wert, nicht auf den Tagesschnitt.

  Bis auf den *Ø heute* melden dieselben Zahlen auch HA-Sensoren:
  `eedc_preis_aktuell_cent`, `eedc_preis_optimierter_durchschnitt_cent`,
  `eedc_preis_guenstige_stunden_anzahl` und `eedc_preis_abstand_cent`.
- **Warum der Abstand in Cent und nicht in Prozent?** Weil du nicht den Börsenpreis zahlst,
  sondern Börsenpreis **plus** feste Bestandteile. Dieser Aufschlag verschiebt den Stundenpreis
  und das Tagesmittel um denselben Betrag — der **ct-Abstand bleibt deshalb gleich**, der
  Prozentwert nicht. Für eine Regel wie „lade, solange der Strom 5 ct unter dem Schnitt liegt"
  ist die ct-Zahl also die übertragbare Größe. Den prozentualen Abstand gibt es weiterhin als
  Sensor; Details in der [Sensor-Referenz](SENSOR-REFERENZ.md).
- **Jeder Tag hat seine eigene Schwelle** — Day-Ahead ist ein Tagesprodukt, und ein Durchschnitt
  über beide Tage würde an einem teuren Tag keine einzige Stunde als günstig ausweisen.
- Die Preise für **morgen** veröffentlicht die Auktion gegen **13 Uhr**. Vorher zeigt der Block
  nur heute und sagt, warum die zweite Hälfte fehlt.
- Es sind **Börsenpreise, netto** — ohne Steuern, Abgaben und Netzentgelte. Dein Lieferant
  rechnet andere Beträge ab; für die Frage, *welche* Stunde die günstige ist, zählt der Verlauf.
- **Was du wirklich zahlst, steht daneben — wenn eedc es wissen kann.** Hast du unter
  [Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung) einen
  **Strompreis-Sensor** zugeordnet (Tibber, aWATTar, EPEX-Endpreis), zeigt die Kachel
  **„Endpreis jetzt"** den Preis der laufenden Stunde **inklusive** Netzentgelten, Steuern
  und Abgaben. Der Börsenpreis bleibt unverändert daneben stehen — so ist der Aufschlag
  ohne Rechnen ablesbar.
  > ⚠ **Ohne diesen Sensor fehlt die Kachel, und das ist Absicht.** eedc setzt dann *nicht*
  > ersatzweise den Arbeitspreis aus deinem Tarif ein: Bei einem dynamischen Tarif ist das
  > ein Mittel- oder Schätzwert, und als „Preis dieser Stunde" ausgegeben wäre er eine
  > Genauigkeit, die es nicht gibt. Lieber keine Zahl als eine, die etwas anderes behauptet.
- Die **Günstig-Schwelle stellst du selbst ein** (Standard: 10 % unter dem Ø ohne Peaks) —
  siehe [Teil III](HANDBUCH_EINSTELLUNGEN.md). ⚠ **0 % schaltet die Schwelle nicht ab**, sondern
  legt sie genau auf den Durchschnitt.
- **Jede Kennzahl und die Kurve sind einzeln parkbar** (Rechtsklick bzw. langes Drücken,
  siehe [§1.3](#13-das-block-modell-klappen-fokussieren-umsortieren-parken)) — du kannst den
  Block also auf die zwei, drei Zahlen zuschneiden, die dich interessieren. Parkst du die
  Kurve, nehmen die Kacheln die volle Breite ein und umgekehrt; ist **alles** geparkt,
  verschwindet der Block samt Überschrift. Zeigt er statt Preisen nur den Grund, warum
  gerade keine vorliegen, bleibt dieser Hinweis stehen — dort gibt es nichts zu parken.

> Der Block braucht **keine zugeordneten Sensoren** — Börsenpreise sind öffentliche Marktdaten.
> Er erscheint deshalb auch dann, wenn Live sonst noch „Keine Live-Daten verfügbar" meldet.
> Nur die Anlagen-Koordinaten müssen gepflegt sein: Aus ihnen ergibt sich, welche Stunden Tag
> und welche Nacht sind — die günstigsten fünf werden je Fenster getrennt bestimmt.
>
> eedc zeigt Preise und **empfiehlt keine Handlung**: Wann geladen, entladen oder pausiert wird,
> entscheidest du in deiner eigenen Automation.

**Wetter-Widget** — aktuelle Außentemperatur, Wolkenbedeckung und Stunden-Prognose als kleine Kachel.

**Solar-Aussicht** (Karte in „Auf einen Blick") — die PV-Prognose für **Heute**, **Morgen** und **Übermorgen** und darunter die Verbrauchsprognose, alle Zahlen aus der Prognosequelle der Anlage; ist es nicht die eedc-Prognose, steht sie im Titel („Solar-Aussicht (NoxCast)"). Die Zeile **„Heute ⓘ"** zeigt nur die große Zahl — worauf der Tag nach dem bisher Gemessenen hinausläuft — mit Vormittag/Nachmittag und darunter gedämpft das Lage-Wort („Wie vorhergesagt", „Heller als vorhergesagt", „Trüber als vorhergesagt"). Alles Weitere steht im Tooltip am **ⓘ**: die Tagesprognose der Quelle ohne das bisher Gemessene (bei eedc folgt sie dem jeweils letzten Wetterbericht), was noch verbleibt (mit der Abweichung gegen die Prognose), die Spanne, um wie viel eedc den Rest nach dem bisherigen Tag angehoben oder gesenkt hat, und der ganze Lage-Satz — jede Zeile mit ihrer Erklärung. Am Telefon öffnet ein Antippen den Tooltip, ein zweites Antippen oder ein Antippen daneben schließt ihn. Was die Zahlen bedeuten: [Prognosen §3](HANDBUCH_PROGNOSEN.md#horizont-heute--der-laufende-tag) und [§5.3](HANDBUCH_PROGNOSEN.md#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag).

**Demo-Modus** — ohne zugeordnete Datenquellen zeigt Live simulierte Werte, damit du die Darstellung vorab testen kannst. Der Börsenpreis-Block bleibt davon unberührt: Er zeigt auch dort die echte Marktkurve.

> **Woher kommen die Live-Daten?** Aus deinen zugeordneten **Datenquellen** — Home-Assistant-Sensoren, MQTT-Topics oder Geräte-Connectoren. Die Zuordnung pflegst du unter **Einstellungen → Datenquellen** (siehe [Teil III](HANDBUCH_EINSTELLUNGEN.md)).

### 2.2 Tag

Die **Tag**-Sicht bringt den feingranularen Stunden-Tag ins Cockpit: ein ausgewählter Kalendertag mit Stunden-Auflösung. Über die Datums-Navigation blätterst du zu beliebigen Tagen.

> **Die Datums-Navigation.** Am Desktop steht links die Tagesleiste mit den **letzten 90 Tagen**, darüber die
> Datumsauswahl. Auf dem Smartphone – und am Desktop im Fokus/Vollbild eines Blocks (⤢,
> [§1.3](#13-das-block-modell-klappen-fokussieren-umsortieren-parken)) – steht oben eine Leiste mit sechs Pfeilen:
> **„ältester Tag mit Daten"**, **„~7 Tage zurück"**, **„voriger Tag mit Daten"**, **„nächster Tag mit Daten"**,
> **„~7 Tage vor"** und **„neuester Tag"**. Sie springen nur zu Tagen mit Tageswerten (und zu heute), überspringen Lücken
> und reichen bis zum **ältesten Tag mit Tageswerten** – auch vor die 90 Tage. Ein Tipp auf das Datum in der Mitte öffnet
> die Liste der letzten 90 Tage, darüber die Datumsauswahl und „↺ Zurücksetzen (neuester Tag)". Die Datumsauswahl
> (Desktop wie Smartphone) erreicht jeden Tag ab dem ältesten Tag mit Tageswerten.

> **Tag ohne Zeile in der Quelle.** Hat ein zugeordneter Zähler für einen ganzen Tag keine Zeile in Home Assistant bzw.
> keine Zählerstände über MQTT (etwa weil das Gerät offline war), zeigt eedc für diesen Tag an diesem Zähler „—", nicht
> 0 — auch in der Tagesleiste, beim Einspeiseerlös (ohne Einspeisung kein Erlös) und bei einem Gerät unter „Sonstiges",
> das einen Zähler hat. eedc füllt den Tag nicht aus der Leistung oder aus einem anderen Weg. Die Menge des Ausfalls
> steht wie in Home Assistant an der ersten Stunde, für die der Zähler wieder eine Zeile führt; der Monat bleibt
> vollständig. Das gilt auch für die eigenen Zählerstände im Tagesdetail, für Sonstiges und Wärmepumpe im Wärme-Verlauf
> und für die Karte „Heute“ der E-Mobilität: liefert der Ladezähler der Wallbox für heute keinen Wert, steht dort „—“,
> nicht die Ladung aus der Leistung.
>
> **Ausfall, der bis heute andauert.** Liefert ein Zähler seit einem Zeitpunkt gar keine Werte mehr, zeigt eedc die
> vergangenen Tage genauso wie bei einem Ausfall, nach dem der Zähler zurückkam: am ersten Tag den Teil bis zu seinem
> letzten Wert, danach „—“ — jeweils nur bei diesem Zähler; die übrigen Zähler des Tages zeigen ihre Werte. Die Tage stehen
> in der Tagesliste, der Monat und das Jahr zählen sie mit. Ein abgeschlossener Monat behält den Wert aus deinem
> Monatsabschluss.
>
> **Tag mit 0 in der Quelle.** Führt der Zähler eine Zeile und zählt 0 – der Speicher hat nicht geladen, ein PV-Modul
> oder Balkonkraftwerk hat nichts erzeugt –, zeigt eedc 0, nicht „—“, auch in der Tagestabelle, in der Spalte je
> Erzeuger und in der Speicher-Tabelle von *Cockpit → Jahr*. An einem PV-Gerät mit Zähler steht dann die 0 des
> Zählers, nicht eine Menge aus seiner Leistung.

- **Stunden-Verlauf** von Erzeugung, Verbrauch und Speicher — die graue Fläche **Restverbrauch** ist der Verbrauch, den
  kein einzeln erfasstes Gerät erklärt; das **Stromnetz** zeigt Netzbezug (über der Nulllinie) und Einspeisung (darunter)
  getrennt, jede Richtung mit dem Wert ihres Zählers, nicht miteinander verrechnet — der Legenden-Eintrag „Stromnetz“
  schaltet beide. Die gestrichelte Linie **„Verfügbare Energie“** hat in einer Stunde ohne Wert keinen Punkt und bricht
  dort ab; ein kleiner Punkt je Stunde hält auch eine einzelne Stunde zwischen zwei Lücken sichtbar
- **Stundenwerte-Tabelle** mit den Spalten **Gesamtverbrauch** (= PV + Netzbezug + Batterie-Entladung − Einspeisung − Batterie-Ladung, je Stunde nicht unter 0) und **Restverbrauch**
  (= Gesamtverbrauch − Wärmepumpe − Wallbox − sonstige erfasste Verbraucher); die Formel steht im Tooltip des Spaltenkopfs
- **Tagesbilanz** als Kennzahl-Strip (Summen des Tages) — die Kachel **„Ø-Preis Netz“** zeigt den Netzbezugspreis des
  Tages; fehlen die Tagesdetails (Ladefehler), steht dort „—“ statt eines aus gerundeten Anzeigewerten zurückgerechneten Preises.
  Unter **„PV-Erzeugung"** stehen das SOLL des Tages mit seiner Erreichung in % und der spezifische Ertrag (kWh/kWp). Beide
  zählen nur deine PV-Module und Balkonkraftwerke: hat an dem Tag ein Gerät „Sonstiges" mit Erzeugungszähler geliefert
  (etwa ein BHKW), zählt „PV-Erzeugung" es mit (die Bilanz zählt alle Erzeuger), die SOLL-Erreichung und der spezifische
  Ertrag nicht — sie liegen dann unter „PV-Erzeugung ÷ SOLL" bzw. „PV-Erzeugung ÷ kWp". Dasselbe gilt für die Spalte
  „Spez. Ertrag" der Tageswerte in *Auswertungen → Tabelle*
- Detail-Sektionen je nach vorhandenen Komponenten
- Der Block **E-Mobilität** zeigt die Ladung des Tages, sobald sie gemessen ist: aus dem Ladezähler der Wallbox, sonst aus
  ihrem Leistungsverlauf. Ist der Wallbox ein Ladezähler zugeordnet und liefert die Quelle (Home Assistant oder MQTT) für den Tag keinen Wert,
  bleibt die Ladung leer, statt aus dem Leistungsverlauf gefüllt zu werden — die Menge steht am nächsten Tag mit Wert. Gezählt werden deine privaten Geräte wie im Monat (die Karten „Heute" im E-Mobilitäts-Hub zeigen
  dagegen jedes Gerät einzeln, auch einen Dienstwagen). Mit einem Kilometer-Sensor am E-Auto steht dort auch die Strecke des
  Tages; den Verbrauch je 100 km gibt es nur im Monat
- Im Block **Wärme/Klima** heißt die Kachel der Arbeitszahl am Tag **„Arbeitszahl"** — an jedem gewählten Tag, auch einem
  vergangenen (wie im Monat; nur in *Cockpit → Jahr* heißt sie „JAZ", [§3.4 Kennzahlen](#kennzahlen)); mit zugeordnetem Vorlauf/Rücklauf
  steht dort das Element **„Temperaturen"** (Vorlauf, Rücklauf, Spreizung und Warmwasser je Stunde, darüber Ø Vorlauf
  und Ø Spreizung der Betriebsstunden, Gerätewahl ab zwei Wärmepumpen) — einzeln parkbar wie jedes Element
  ([§1.3](#13-das-block-modell-klappen-fokussieren-umsortieren-parken)); geparkt bleibt es auch, wenn du den Tag wechselst.
  Die Tabelle **„Zahlen je Gerät"** erscheint erst ab zwei Wärmepumpen; tragen mindestens zwei davon Kompressor-Starts
  oder Betriebsstunden, stehen diese dort je Gerät, und die Kacheln zeigen die Summe ohne „Max/Tag"; eine Wärmepumpe, die nur
  Starts oder Betriebsstunden liefert, hat ihre Zeile mit „—“ bei Strom und Wärme; eine gemessene 0 kWh hält die Zeile
  ([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md#wo-die-fläche-in-der-app-erscheint))

> **Eigenverbrauch des Tages = derselbe wie in Monat, Jahr und Live.** Die Kachel rechnet
> **Direktverbrauch + Speicher-Entladung** — was das Haus direkt von der PV und aus dem Speicher
> bezogen hat; der Rechenweg im Tooltip zeigt *(Erzeugung − Einspeisung − Speicherladung) +
> Speicher-Entladung*, ohne Speicher kurz *Erzeugung − Einspeisung*. Früher hieß die Kachel
> „PV-Eigenverbrauch · inkl. Speicherladung" und rechnete die Ladung mit: an einem Ladetag lag sie
> dann über dem Gesamtverbrauch, und die Tage summierten sich nicht zum Monat. Lädt dein Speicher
> aus dem Netz, kann die Summe der Tage leicht über dem Monatswert liegen — der Monat verrechnet die
> Netzladung mit dem PV-Überschuss anderer Tage ([Berechnungsreferenz 3.1](BERECHNUNGEN.md#31-energie-bilanz-monatskennzahlen)).
>
> **Netzstrom über den Speicher.** Ist am Speicher der Zähler „Netzladung“ zugeordnet, zählt der Strom, den der Speicher aus
> Netzladung wieder abgibt, nicht als Eigenverbrauch: der Eigenverbrauch ist dann **Direktverbrauch + PV-Anteil der
> Speicher-Entladung**, und die Energie-Bilanz zeigt den Rest als eigene Zeile **„Netzstrom über den Speicher“**. Der
> Gesamtverbrauch bleibt derselbe: **Eigenverbrauch + Netzbezug direkt + Netzstrom über den Speicher**. Beispiel eines Tags mit
> 2,2 kWh PV, an dem der Speicher aus dem Netz geladen hat: 1,9 + 5,7 + 4,9 = 12,5 kWh; die Autarkie ist 1,9 ÷ 12,5 = 15,2 %.
> Ohne Netzlade-Zähler kennt eedc die Herkunft der Entladung nicht und schätzt nichts: der Eigenverbrauch zählt die ganze
> Entladung, und die Autarkie fällt nie unter 0 % (der Rechenweg im Tooltip sagt es, wenn das greift); der Daten-Checker
> nennt die Lage ([§4.22a](HANDBUCH_DATEN_CHECKER.md#422a-speicher--netzladung-ohne-zaehler)). Wo die Herkunft je Stunde
> geteilt wird, steht in der [Berechnungsreferenz](BERECHNUNGEN.md#31-energie-bilanz-monatskennzahlen).

> **V2H — das Auto speist ins Haus zurück.** Hast du an einem V2H-fähigen E-Auto den Zähler **„V2H Entladung"** zugeordnet
> (*Einstellungen → Datenquellen*, das Feld erscheint nur mit „V2H-fähig"), zählt der Tag die Rückspeisung als dritten
> Summanden: **Eigenverbrauch = Direktverbrauch + Speicher-Entladung + V2H-Rückspeisung**, und sie steckt genauso in
> Gesamtverbrauch und Autarkie — wie im Monat. Der Rechenweg im Tooltip nennt sie, sobald der Tag eine trägt; im Block
> **E-Mobilität** steht sie als Zeile **„V2H-Rückspeisung"**. Die Rückspeisung ist eine **Tagesgröße**: die
> Stundenwerte-Tabelle und der Stunden-Verlauf zeigen sie nicht, die Summe der Stunden liegt deshalb um sie unter dem
> Gesamtverbrauch des Tages. Im laufenden Monat zählt V2H erst mit dem Monatsabschluss. Ohne Zähler steht dort „—".

> **Wo steht der Speicher?** Nicht im obersten Kennzahlen-Block, sondern weiter unten im
> eingeklappten Block **Speicher** — seine Kopfzeile nennt schon ohne Aufklappen geladene kWh,
> Vollzyklen und Wirkungsgrad. Aufgeklappt stehen dort **Ladung**, **Entladung**,
> **Wirkungsgrad η**, **Vollzyklen** und der **Ladezustand**, dazu Netzladung, effektiver
> Ladepreis und die Tagesbilanz. Der **Ladezustand** zeigt den Stand am **Ende** des Tages und
> darunter die **Spanne**, zwischen der der Speicher an diesem Tag geschwungen ist — am laufenden
> Tag ist „Ende" die zuletzt aufgezeichnete Stunde. Ihn gibt es nur in der Tagessicht: Ein
> Ladestand ist ein Bestand, kein Fluss — über einen Monat gemittelt sagt er nichts. Den
> stündlichen Verlauf blendest du in der Stundenwerte-Tabelle über den Spalten-Auswähler als
> **SoC** ein.

> **Mehrere Dachflächen oder Balkonkraftwerke?** Hat **jedes** Gerät einen eigenen Ertragssensor,
> zeigt der Stunden-Verlauf die PV-Fläche **aufgeteilt** je Gerät statt als einen Block, und die
> Stundenwerte-Tabelle bekommt je Gerät eine Spalte hinter „PV". Aufgeteilt wird ab **zwei**
> Geräten. Was die Geräte nicht abdecken — etwa ein String ohne eigenen Sensor —, steht als
> **„PV (übrige)"** daneben; die Höhe der Kurve bleibt damit deine ganze Erzeugung. Auf Tagesebene
> rechnet eedc **nichts** nach Nennleistung auf die Geräte um: ohne Sensor keine Spalte. Die
> Tages-Historie je Gerät über einen längeren Zeitraum liegt in
> [Auswertungen → Tabelle](#45-tabelle-werte-werkbank).

> **Performance Ratio — wogegen sie gemessen wird.** Die Kachel teilt deinen Tagesertrag durch das,
> was bei der Sonne dieses Tages physikalisch möglich gewesen wäre. Die Bezugsgröße dafür ist die
> Einstrahlung **auf deine Modulfläche** — nicht die waagerechte Globalstrahlung, die an einer
> Wetterstation gemessen wird. Der Unterschied ist erheblich: Bei steilen Modulen und tiefer
> Wintersonne trifft die schräge Fläche ein Mehrfaches dessen, was auf dem Boden ankommt. Deshalb
> steht die Zahl seit v4.0.39 mit dem Zusatz **„auf der Modulfläche"** dabei — vorher stand dort
> die waagerechte Strahlung, und wer nachrechnete, kam zwangsläufig auf einen anderen Wert.
>
> Bei mehreren Dachflächen ist es das nach Nennleistung gewichtete Mittel über alle Ausrichtungen,
> passend zur Ertragssumme derselben Zeile. Für Tage, die vor dieser Änderung liegen, steht keine
> Bezugsgröße dabei — sie wurde damals nicht mitgeschrieben; über **„Mehrere Tage neu
> aggregieren"** in der Reparatur-Werkbank unter
> [Einstellungen → Daten](HANDBUCH_EINSTELLUNGEN.md) holst du sie für einen Zeitraum nach.

> **Woher die Stunden kommen.** Mit Home Assistant spiegelt eedc die Langzeitstatistik deiner Zähler Stunde für Stunde
> (den **HA-Spiegel**). Decken die gespeicherten Stundenwerte einen Tag, kommen nicht nur die Tagessummen, sondern auch die **Stunden** von
> PV, Einspeisung, Netzbezug, Speicher, Wärmepumpe und Wallbox aus ihm: jede Stunde ist genau der Zuwachs, den Home
> Assistant für sie nennt (wie im HA-Energie-Dashboard), und die Stunden ergeben zusammen den Tag. Fehlt in Home Assistant
> eine Stunde, steht ihre Energie in der Stunde danach — die ist in Verlauf und Stundenwerte-Tabelle als **„enthält n
> Stunden"** beschriftet, die leere Stunde davor ist keine 0. In der Spalte **„Verfügbare Energie"** der
> Stundenwerte-Tabelle steht für eine Stunde, in der weder PV noch Speicher noch ein weiterer Erzeuger einen Wert hat, „—";
> hat einer davon einen Wert, steht die Summe der Werte, die da sind. **Ladestand, Temperatur, Strahlung, Preise** und die
> **Aufteilung je Gerät** (sie kommt vom Leistungssensor) liest eedc weiter aus den eigenen Stundenwerten. Deckt der
> Spiegel einen Tag nicht (kein HA-Sensor, vor dem Beginn der Statistik), rechnet der Tag
> wie bisher aus den gespeicherten Zählerständen. **Bis Version 4.3.1** hat eedc Stundenwerte nach zwei Jahren
> gelöscht; diese Tage zeigen ihren Stunden-Verlauf, soweit die gespeicherten Stundenwerte zurückreichen — dann ohne Ladestand und Wetter.
> **Ab Version 4.3.2** löscht eedc Stundenwerte nicht mehr von selbst; schon Gelöschtes kommt nicht zurück.
>
> **Welcher Tag, welche Stunde.** Ein Tag aus den gespeicherten Stundenwerten aus Home Assistant ist der **Kalendertag** von 0 bis 24 Uhr — wie im
> HA-Energie-Dashboard; was zwischen 23 und 24 Uhr passiert (die Wallbox lädt nachts, der Speicher zieht Netzstrom),
> steht am selben Tag. Jede Stunde ist als **Bereich** beschriftet: „11–12" ist die Stunde von 11 bis 12 Uhr.
> Tage aus den eigenen Stundenwerten bleiben, wie sie gespeichert sind: ihr Tag reicht von 23 Uhr des Vortags bis 23 Uhr,
> die erste Stunde heißt dort „23–24" (vom Vortag). Am Übergang zwischen einem solchen Tag und einem Tag aus den gespeicherten Stundenwerten
> zählt jede Stunde genau einmal (seit 4.3.3; bis dahin fehlte dort eine Stunde oder zählte doppelt): steht der Tag vor
> einem Tag aus den gespeicherten Stundenwerten, nimmt er die Stunde 23–24 dazu — seine Stundentabelle zeigt dann **25 Zeilen**, „23–24“ am
> Anfang (vom Vortag) und am Ende (gemessen an einem Übergang: 2,64 → 2,76 kWh); folgt er auf einen Tag aus den gespeicherten Stundenwerten,
> zählt seine erste Stunde nicht, weil sie schon im Tag davor steht. Ältere Tage, die eedc schon als **Kalendertag** (0 bis 24 Uhr)
> gebildet hat, ändern sich am Übergang nicht: ihre Stundentabelle bleibt bei 24 Zeilen, und keine Stunde fehlt. Der laufende Tag
> deckt in *Cockpit → Tag* dasselbe Fenster wie „heute" in *Cockpit → Live*. Liegen von einem Zähler für eine Zeit vor
> der HA-Statistik nur Stände um Mitternacht vor, stimmen die Tagesmengen, und die Stunden zeigen den Tag als eine
> Spanne („enthält n Stunden").
>
> **Stand die Erfassung still, sind drei Werte gerechnet.** Hat Home Assistant einige Stunden lang keine Werte geliefert
> (der Rechner war aus, Home Assistant startete neu) und tragen die Zähler die Menge danach in einer Stunde nach, rechnet
> eedc **Überschuss, Defizit und Direktverbrauch** des Tages für diese Stunden aus den Zählerständen statt aus
> Stundenwerten. Die Bilanz des Tages trägt dann ein Rechner-Zeichen statt des Warndreiecks („aus Zählerständen gerechnet" statt
> „geschätzt") mit einem Satz, der die Stunden nennt — und,
> wenn in diesen Stunden mehr ins Netz und in den Speicher ging, als die PV erzeugt hat, wie viel der Speicher mindestens aus
> dem Netz geladen hat —, und den Link **„Im Daten-Checker nachlesen"**. Lassen sich die drei Werte nicht bestimmen, steht „—" mit dem Grund. Die Mengen des Tages (Erzeugung,
> Einspeisung, Netzbezug, Verbrauch, Speicher) stimmen in beiden Fällen. Was die Rechnung voraussetzt und welche Vorbehalte
> sie hat: [Daten-Checker, „Stunden ohne Stundenwerte"](HANDBUCH_DATEN_CHECKER.md#erfassung_stillstand).
>
> **Grenze bei einem BHKW oder Windrad:** Liefert ein Gerät „Sonstiges“ mit Erzeugungszähler (etwa ein BHKW) während des Stillstands weiter, erkennt eedc den Stillstand in *Cockpit → Tag*, in den Tageswerten und im Monat nicht — die nachgetragene Menge der übrigen Zähler steht dann ohne Hinweis in einer Stunde, und Überschuss, Defizit und Direktverbrauch werden für diese Stunden nicht aus den Zählerständen gerechnet. Die nachgeführte PV-Prognose und das Korrekturprofil erkennen den Stillstand auch in dieser Lage.

Die Datenbasis sind kumulative Zähler-Snapshots (stündlich); die gespeicherten Stundenwerte folgen der Backward-Slot-Konvention (Slot N = Energie aus dem Intervall [N−1, N)), die Stunden eines Tages aus den gespeicherten Stundenwerten aus Home Assistant tragen ihren Beginn — beide sind als Bereich beschriftet. Fehlen Snapshots (z. B. durch eine HA-Statistik-Latenz oder einen Add-on-Neustart), weist eedc darauf hin und bietet eine Nachberechnung an — die Pflege dazu liegt unter [Einstellungen → Daten → Energieprofil-Pflege](HANDBUCH_EINSTELLUNGEN.md). An einem Tag aus den gespeicherten Stundenwerten aus Home Assistant ändert eine Nachberechnung die gespeicherten Stundenwerte, nicht die Zahlen aus den gespeicherten Stundenwerten; eine falsche Zahl dort korrigierst du in Home Assistant ([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

### 2.3 Monat

Die **Monat**-Sicht ist das Referenz-Muster der Zeit-Achse: ein ausgewählter Monat mit Tages-Granularität. Über den Monats-Zeitstrahl navigierst du zu beliebigen Vormonaten.

> **Womit die Sicht aufgeht:** mit dem **laufenden** Monat, solange kein Monatsabschluss offen ist. Fehlt noch ein Abschluss, öffnet sie stattdessen den jüngsten Monat, für den Werte gepflegt sind — dort beginnt der Weg zum offenen Abschluss, und der Knopf „Abschluss starten" steht daneben.
>
> **Laufender Monat nach einem Import:** Ein Import des laufenden Monats (Portal, Cloud, eigene Datei) gilt für die importierten Gruppen als Monatsabschluss; Netzbezug und Einspeisung kommen weiter aus der HA-Statistik.

- **Kennzahl-Strip** oben — die wichtigsten Monatswerte mit Δ zum Vormonat
- **Energiebilanz** — PV-Erzeugung, Direktverbrauch, Einspeisung, Netzbezug
- **Wandlungsverluste** — misst deine Anlage ihre Strings mit eigenen Zählern **und** hat sie einen Anlagenzähler hinter dem Wechselrichter, steht in der Vergleichstabelle unter „PV-Erzeugung" eine Unterzeile, z. B. **„Wandlungsverluste 36,0 kWh (5,7 %)"** — die Prozentzahl bezieht sich auf die Summe der String-Zähler. Der Hinweis an der Zeile: „Differenz zwischen der Summe der String-Zähler (vor dem Wechselrichter) und dem Anlagenzähler (dahinter). Ersparnis, USt und CO₂ rechnen mit dem Eigenverbrauch ohne diese Verluste; Bilanz, Autarkie und Eigenverbrauchsquote tragen sie weiter." Kann eedc die Differenz nicht sicher als Wechselrichterverlust werten — ein DC-gekoppelter Speicher am Wechselrichter, mehr als 10 % Differenz, ein Balkonkraftwerk außerhalb des Anlagenzählers —, nennt der Hinweis den Grund („Angezeigt, nicht bewertet: …"), und die Ersparnis rechnet ohne Abzug; der Daten-Checker (Kategorie „PV – Messpunkt") sagt, was zu tun ist. Ohne Anlagenzähler oder wenn die Strings nicht mehr zählen als der Anlagenzähler, erscheint keine Zeile. Die Zahl kommt aus den Zählerständen (mit Home Assistant aus dessen Langzeitstatistik); ein Monat, den eedc nur aus den Tageswerten kennt, zeigt keine.
- **Finanzen** — Komponenten-Finanz-Tabelle (Saldo je Komponente) mit Sprung in die volle Finanzrechnung (siehe unten)
- **Komponenten-Sektionen** — Status je vorhandener Komponente mit kWh-Werten. Die Kachel **«Verbrauch»** im Block «E-Mobilität» (kWh/100 km) rechnet je Auto und zählt nur die Autos, die im Monat Kilometer und Ladung oder Fahrverbrauch haben; ein Auto ohne Kilometer meldet der Daten-Checker («… hat geladen, aber keine Kilometer»). Hat die Wallbox mehr geladen, als deinen Autos zugeordnet ist, oder lädt ein Gastfahrzeug, steht im Block «E-Mobilität» die Karte **«Weitere Ladung an der Wallbox»** mit den Zeilen **«Nicht zugeordnet»** (Ladung, die kein eigenes Auto trägt – zählt als Verbrauch, nicht in der Ersparnis) und **«Gastfahrzeuge»**, je mit kWh und PV-/Netz-Teil; jede Zeile nur mit einem Wert über 0. *Cockpit → Jahr* zeigt dieselben Zeilen für das Jahr
- **Datenquellen-Kennzeichnung** — pro Feld ist die Herkunft der Werte sichtbar (HA-Statistik, MQTT, Connector, gespeichert)
- **SOLL/IST** — gegen die Solarprognose
- **Monatsprognose (PVGIS)** — wie weit der laufende Monat gegen die Prognose für den **ganzen** Monat ist
- **Community-Vergleich** — eingebettet, wo Daten geteilt sind

> **Zwei Prozentzahlen, zwei Fragen — sie widersprechen sich nicht.** „IST/SOLL"
> beantwortet *liefert die Anlage, was sie bis heute liefern sollte?* und rechnet gegen die
> abgelaufenen Tage; steht dort am 4. eines Monats 148 %, liegt deine Anlage vorn.
> „Monatsprognose" beantwortet *wie weit ist der Monat?* und rechnet gegen die volle
> Monatssumme — am selben 4. also 19 %. Jede der beiden nennt ihr Fenster im Untertitel
> („anteilig · 4 von 31 Tagen" bzw. „ganzer Monat"). Die Monatsprognose ist **einzeln
> parkbar** und erscheint nur im laufenden Monat; ist er vorbei, sind beide Zahlen
> dieselbe. Sie steht auch dann da, wenn die Kachel daneben die **Grundlast** zeigt —
> sonst hätte eine Anlage mit Stundenprofilen gar keine Einordnung des laufenden Monats.
>
> *Bis Version 4.0.15 gab es nur die erste Zahl: mit der Korrektur des SOLL-Nenners
> (v4.0.10) war der Bezug auf die ganze Monatsprognose aus der Anzeige verschwunden.
> Er ist wieder da — als zweite Angabe daneben, nicht als Ersatz.*

> **Wenn ein Geräte-Connector nur einen Teil des Monats gemessen hat**, steht sein
> Zeitraum direkt am Quellen-Etikett: „Connector (28.–30.07.2025)". Ein Connector-Wert
> ist die **Differenz zweier Zählerstände** — richtest du ihn mitten im Monat ein, kennt
> er die Tage davor nicht, und der Wert ist entsprechend kleiner als der ganze Monat.
> Er verdrängt deshalb keinen gepflegten Monatswert mehr, sondern füllt nur, was sonst
> fehlt. Deckt der Connector den Monat ab dem Ersten ab, steht dort wie bisher schlicht
> „Connector". Die **Jahres**-Sicht nennt keinen Zeitraum — sie fasst zwölf Monate
> zusammen, dort gäbe es keinen einzelnen. Kann der Connector für den laufenden Monat
> **gar keinen** Wert bilden, meldet das der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md).

> **Woher die Zahlen des laufenden Monats kommen — und was passiert, wenn noch nichts da ist.**
> eedc fragt der Reihe nach: den **Monatsabschluss** (was du gepflegt hast, gilt), dann
> **HA-Statistik**, **Geräte-Connector** und deine **MQTT-Zählerstände**. Bleibt danach
> eine Kachel leer, tritt seit v4.0.45 eine fünfte Quelle an: die **Tageswerte**, die eedc
> ohnehin jede Stunde mitschreibt. **Seit 4.3.3 ist der Monat ohne Abschluss die Summe seiner Tage:**
> Reichen deine Tageswerte bis zum Monatsersten zurück, gilt für Erzeugung, Einspeisung, Netzbezug
> und Speicher ihre Summe — der heutige Tag eingeschlossen, dieselbe Zahl wie in *Energieprofil →
> Monat* —, auch wenn Home Assistant einen Monatswert hätte; das gilt im laufenden Monat und in einem
> vergangenen Monat ohne Abschluss, dort, wenn die Tageswerte auch bis zum Monatsletzten reichen. Fehlt
> danach ein Tag, fehlt er auch im Monat; führt Home Assistant für ihn Werte, nennt ihn der Daten-Checker
> („Tage neu aufbauen“). Die **Wärmepumpe** folgt im laufenden Monat den Tagen, wenn Strom
> und Wärme für dieselben Tage vorliegen; sonst nimmt sie für beide die Monatsstatistik, damit die
> Arbeitszahl zusammenpasst. Dein **Monatsabschluss** geht vor — eine Monatszeile, die du im
> laufenden Monat speicherst, ist aber ein Zwischenstand: liefert Home Assistant, ein Connector oder
> MQTT für das Feld weiter Werte, zählen dort die Tage. So zählen nach einem Sensortausch mit
> „Bisherige Werte bleiben“ die Werte vor dem Tausch und PV-Module über MQTT mit. Am Quellen-Etikett
> steht dann „Tageswerte". Beginnt deine Tages-Aufzeichnung erst mitten im
> Monat (frisch eingerichtetes Add-on), steht der Zeitraum daneben: „Tageswerte (05.–14.09.)".
> Trägt nur **dein Netzbezugs- oder Einspeisezähler** einen Teil dieser Tage — etwa weil Home Assistant für eine
> umbenannte Entity keine Werte mehr hat —, steht über den Kacheln ein Hinweis: „Der Netzbezug ist eine Teilsumme:
> Tageswerte gibt es dafür nur am 01.07., für die übrigen Größen vom 01.07. bis 03.07. — Gesamtverbrauch und Autarkie
> rechnen mit diesem Teilwert." Die Zahl bleibt stehen; korrigiere die Zuordnung, dann rechnet der Monat wieder voll.
> **Das gilt auch für den Block *Wärme/Klima*** — Strom, Wärme, Kälte, Arbeitszahlen und die
> Tabelle *Zahlen je Gerät* kommen dann aus demselben Leser, aus dem der Verlauf darunter
> seine Tage zeichnet; Kachel und Verlauf nennen also dieselbe Zahl.
>
> Dasselbe gilt für die **MQTT-Zählerstände**: Wer eedc mitten im Monat einrichtet, hat für
> den Monatsersten keinen Stand — bisher blieben die Kacheln dann bis zum 1. des Folgemonats
> leer. Jetzt misst eedc **ab dem ersten Stand, den es hat**, und schreibt es dazu:
> „MQTT (14.–30.09.)". **Hochgerechnet wird nichts** — die Zahl ist, was seit diesem
> Zeitpunkt gelaufen ist, nicht was der Monat vermutlich bringen wird.
>
> Nur am Etikett **„HA-Statistik"** steht kein Zeitraum, weil Home Assistant nicht meldet, seit wann ein Sensor zählt:
> Legst du einen Sensor in Home Assistant erst mitten im Monat an, ist die Zahl dieses Monats die Menge seit seinem
> ersten Messwert — ohne Hinweis daneben.
>
> Und wenn gar keine Quelle etwas liefert, sagt die leere Kachel jetzt warum: Fahr mit der
> Maus über das „—", und dort steht, ob für diesen Monat noch überhaupt nichts vorliegt oder
> ob nur dieser einen Größe die Zuordnung fehlt — samt dem Weg dorthin.
>
> **Summen wie das HA-Energie-Dashboard.** Mit Home Assistant rechnet eedc Tag, Monat und Jahr aus den Zählerständen
> der HA-Langzeitstatistik: die Menge eines Zeitraums ist der Stand am Ende minus der Stand am Anfang — für Netz, PV,
> Balkonkraftwerk, Speicher, Erzeuger hinter dem Zähler, Wallbox und E-Auto, sonstige Geräte und Wärmepumpe, beim
> dynamischen Tarif auch für die Kosten. Für jeden Zeitraum entscheidet eedc **einmal**, woher die Zahlen kommen: aus
> den Zählerständen nur, wenn sie den ganzen Zeitraum für **alle** Größen einer Rechnung abdecken; sonst wie bisher
> aus den Tages- und Stundenwerten. Was du dabei siehst:
>
> * **Dieselben Zahlen wie im Energie-Dashboard** — auch einen Zählersprung, den Home Assistant gebucht hat (ein Sensor
>   meldet kurz 0 und kehrt zurück). Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)
>   nennt ihn unter *Zählerstände – Sprung in Home Assistant* mit dem Weg zur Korrektur in Home Assistant.
> * **Wandlungsverluste**, wenn deine Strings eigene Zähler haben und ein Anlagenzähler hinter dem Wechselrichter misst
>   (Unterzeile unter „PV-Erzeugung", siehe oben).
> * **Der laufende Monat und Monate ohne Abschluss** nennen dieselben Werte wie nach dem Abschluss (Abschnitte unten).
> * **Ab dem Monat des Updates** gilt das für alles, was eedc Stunde für Stunde selbst mitrechnet: den Sonnenanteil der
>   Wallbox-Ladung, den Strom je Betriebsart der Wärmepumpe und die Kosten beim dynamischen Tarif. Frühere Monate rechnet
>   eedc dafür nicht neu — sie bleiben bei der bisherigen Rechnung.
> * **Schneller**, je mehr Monate die Zählerstände abdecken: je Monat liest eedc zwei Stände statt aller Stunden.
>
> Ohne Home Assistant, vor deinem ersten zugeordneten Zähler und für Größen ohne Langzeitstatistik rechnet eedc wie
> bisher. Abgeschlossene Monate behalten, was du gespeichert hast.

> **E-Mobilität und Sonstiges ohne Abschluss.** Mit Home Assistant nennt der laufende Monat (und ein vergangener Monat
> ohne Abschluss) die Ladung deiner Wallbox und deiner E-Autos, ihren Sonnenanteil, die dienstliche Ladung, deine
> sonstigen Verbraucher und den Strom eines Erzeugers wie BHKW aus den Zählerständen — und zwar dieselben Zahlen, die
> nach dem Abschluss dastehen. Den Sonnenanteil der Ladung rechnet eedc Stunde für Stunde mit (wie viel der Ladung
> nicht aus dem Netz kam); er gilt ab dem Monat des Updates; frühere Monate rechnet eedc nicht neu. Hast du einen Erzeuger unter
> *Sonstiges*, zählt sein Strom damit auch ohne Abschluss in Eigenverbrauch und Autarkie.

> **Wärmepumpe ohne Abschluss.** Mit Home Assistant nennt der laufende Monat (und ein vergangener Monat ohne Abschluss)
> Strom und Wärme deiner Wärmepumpen, Heizstrom und Warmwasserstrom, Heizwärme und Warmwasser-Wärme, den Strom je
> Betriebsart (Heizen, Kühlen …) und die Kälte eines Klimageräts aus den Zählerständen — dieselben Zahlen, die nach dem
> Abschluss dastehen. Hast du den Betriebsmodus zugeordnet, teilt eedc den Strom Stunde für Stunde nach der Betriebsart
> auf (wie lange das Gerät in der Stunde geheizt, Warmwasser bereitet oder gekühlt hat); die Wärme teilt der
> Betriebsmodus nicht. Das gilt ab dem Monat des Updates, frühestens ab dem Zeitpunkt, ab dem eedc den Betriebsmodus
> mitschreibt; frühere Monate rechnet eedc nicht neu. Zeigen Strom und Wärme in einem Monat beide 0, steht dort 0 und
> *kein Heizbetrieb in diesem Zeitraum* — die Wärmepumpe lief nicht, es fehlt kein Zähler.

> **Ohne Home Assistant** gilt dasselbe für Zähler, die eedc über MQTT mitschreibt, ab dem ersten Monat, den diese
> Mitschrift ganz abdeckt; davor zählen diese Größen erst mit dem Monatsabschluss.
>
> **Wenn die HA-Statistik gerade nicht antwortet** (Neustart von Home Assistant, Recorder noch nicht bereit), liest der
> laufende Monat E-Mobilität, Sonstiges und Wärmepumpe trotzdem aus den gespiegelten Zählerständen — dieselben Zahlen
> wie der Verlauf in *Cockpit → Jahr*. Bis 4.1.7 fehlten in diesem Moment der Strom eines Erzeugers wie BHKW im
> Eigenverbrauch, die Heimladung, die dienstlichen Ladekosten und der Strom je Betriebsart; ein erneutes Öffnen, sobald
> Home Assistant wieder da war, zeigte sie wieder. Ein vergangener Monat ohne Abschluss zeigt sie ebenso — auch ohne
> Home Assistant, wenn die Kanäle den Monat decken (die Zähler der Bilanz führen den ganzen
> Kalendermonat in den gespeicherten Stundenwerten aus Home Assistant oder in der eigenen Summe aus MQTT-Zählerständen) oder
> wenn seine Tageswerte bis zum Monatsersten zurückreichen (dann die Summe der Tage, seit 4.3.3); sonst braucht er weiterhin
> die HA-Statistik oder den Abschluss.

> **Netzladung des Speichers vor dem Abschluss.** Hat dein Speicher einen Zähler für die Ladung aus dem Netz, nennt ein
> Monat ohne Abschluss die Netzladung schon vorher — als **Summe der abgelaufenen Tage**, dieselben Zahlen wie in
> *Cockpit → Tag* (im laufenden Monat kommt der heutige Tag morgen dazu). Die Kachel **„Batterieladung Netz"** und die
> Speicher-Zeile „davon aus dem Netz" sagen das beim Überfahren („Menge aus Tageswerten"); der Ladepreis ist derselbe wie
> am Tag (gewichtet mit deinen Stundenpreisen, sonst dein Arbeitspreis). Das gilt für den laufenden **und** einen
> **vergangenen** Monat ohne Abschluss: *Cockpit → Monat* zeigt sie dort, wo auch Ladung und Entladung stehen (ohne
> Home Assistant hat ein vergangener Monat ohne Abschluss dort Speicherwerte und Netzladung, wenn die Kanäle den Monat
> decken; sonst keine — die Antwort ist dann der Monatsabschluss); der Verlauf von *Cockpit → Jahr* trägt sie für jeden Monat ohne Speicher-Eintrag mit Tagen, und
> ein Community-Monatswert, der ohnehin geteilt wird (nur abgeschlossene Monate mit Zählerzeile), nimmt sie wie Ladung
> und Entladung mit. Mit dem Monatsabschluss gilt der gespeicherte Wert. Die
> V2H-Rückspeisung eines E-Autos zählt im Monat weiterhin erst mit dem Abschluss.

Die Sicht zeigt zusätzlich:

- **Performance Ratio (Ø Monat)** als Kennzahl
- **Erzeugung & Verbrauch nach Kategorie** — eine kompakte Anteils-Leiste über alle Erzeuger- und Verbraucher-Kategorien, aus denselben Monatswerten wie die Kennzahlen (mit Monatsabschluss aus dem Abschluss). Ein Balken steht nur, wo die Kennzahl daneben einen Wert hat — in einem vergangenen Monat ohne Abschluss nur, wenn die Tageswerte vom ersten bis zum letzten Tag des Monats reichen; eine Kategorie ohne Wert hat keinen Balken, der Restverbrauch nur, wenn jeder einzeln erfasste Verbraucher einen Wert hat — sonst zeigen er und die Anteile der Verbraucher «—». «Wallbox / E-Auto» zeigt die gespeicherte Ladung der Wallbox; ist keine Wallbox in Betrieb, die Heimladung, die beim E-Auto unter «Heim: gesamt» eingetragen ist.

Aus dem feingranularen Stunden-Bestand des Monats kommen:

- **Typisches Tagesprofil** — der stündliche Mittelwert von PV und Verbrauch über die Tage des Monats
- **Top-Stunden** — die stärksten Netzbezugs- und Einspeise-Stunden (Datum + Uhrzeit), nützlich zur Tarif-Optimierung
- **§51-EEG-Negativpreis** — Stunden mit negativem Börsenpreis, die dabei eingespeiste Energie, der Ø-Börsenpreis und der **§51-Verlust** (€): der Erlös, der dir für diese kWh entgeht. Das Anlage-Formular verspricht diesen Ausweis am §51-Schalter; von der neuen Oberfläche bis v4.0.0 zeigte ihn keine Sicht. Denselben Abzug tragen jetzt auch die Einspeise-Zeile des T-Kontos (`§51-Verlust: X kWh ohne Vergütung — Y € entgangen`) und der Kennwert „Einspeiseerlös" in [Auswertungen → Finanzen](#41-finanzen).

> **Aus der alten „Energieprofil (Beta)"-Sicht bewusst nicht übernommen:** die Tag×Stunde-Heatmap (kommt später neu gestaltet zurück) und der Wochentag-Wochenvergleich (entfällt — der Ø-gleiche-Wochentag-Rückblick in der Tag-Sicht deckt den Kern).

**Finanzen-Block** — der Monat (und analog [Jahr/Gesamt](#24-jahrgesamt)) trägt einen eigenen Finanzen-Block als **Komponenten-Finanz-Tabelle**: eine Zeile je Komponente (PV-Anlage, Speicher, Wärmepumpe, E-Auto …) mit den Spalten **Erträge** (tatsächliche Zahlungsflüsse), **Einsparungen** (kalkulatorisch — vermiedene Kosten), **Aufwand** und **Saldo**. Die **Summenzeile ist die Block-Kopf-Kennzahl** (Kopf == sichtbare Summe). ⚑ **Die Zeile „PV-Anlage" trägt dabei nur ihren eigenen Anteil an der Eigenverbrauchs-Ersparnis:** Was Speicher, Balkonkraftwerk und die PV-Ladung der Wallbox beitragen, steht in deren eigenen Zeilen und ist oben abgezogen — sonst stünde dieselbe Kilowattstunde zweimal in der Summe. Wo etwas abgezogen wurde, sagt die Zeile es („ohne Anteil der Komponenten unten"), und die Summe stimmt dann mit dem T-Konto in *Auswertungen → Finanzen* überein. Spaltenköpfe und Zeilen zeigen ihre Herleitung im **Tooltip** (Hover/Tipp). Netzbezug-Kosten und Grundgebühr stehen **nachrichtlich** darunter, nicht im Saldo verrechnet. Eine zusätzliche Zeile **„Monatsergebnis"** (im Jahr: „Jahresergebnis") zeigt als **zweite Perspektive** das Haushaltsergebnis — dieselbe Zahl wie die Kachel oben; bei Regelbesteuerung steht die USt auf den Eigenverbrauch als Aufwand der PV-Anlage. Lädt ein **Dienstwagen** zu Hause, steht der Strom dafür als eigene Aufwandszeile **„Dienstliche Ladekosten"** in der Tabelle und im T-Konto (Netzanteil zum Wallbox-Tarif, PV-Anteil zum Netzbezugspreis); die Erstattung deines Arbeitgebers pflegst du als sonstigen Ertrag. Der Komponenten-Saldo bleibt davon unberührt und ist weiterhin die Kopf-Kennzahl. Die **volle Finanzrechnung** (T-Konto je Investition, zeitraum-fähig) und die Finanz-Prognose liegen in [Auswertungen → Finanzen](#41-finanzen); der Block verlinkt direkt dorthin.

> **Die Kachel „Ø-Preis Netz" zeigt unter dem Preis die Arbeitspreis-Kosten** (`Netzbezug ×
> Ø-Preis`) — nicht die Gesamtsumme der Stromrechnung. So geht die Division auf: kWh und €
> der Unterzeile ergeben den Preis darüber. Der **Grundpreis** steht in der Herleitung
> (Tipp/Hover) mit der Gesamtsumme daneben — mit eigenem Wärmepumpen- oder Wallbox-Tarif die Summe aller Grundpreise
> samt Aufteilung je Tarif ([Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)) —, und im Finanzen-Block darunter sind weiterhin
> die vollen Netzbezug-Kosten ausgewiesen. Bei einem **flexiblen Tarif** ist der Ø-Preis der
> verbrauchsgewichtete Monatsdurchschnitt; mit ihm rechnen dann auch Kosten und
> Eigenverbrauchs-Ersparnis dieses Monats.
>
> **Mit Netzbezug zum WP- oder Wallbox-Tarif** (Feld an der Komponente, nur mit eigenem Tarif — [Einstellungen
> §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)) rechnet die Herleitung den Netzbezug in Teilen: „117,9 kWh × 30,0 ct/kWh
> + 256,0 kWh × 22,0 ct/kWh (Wärmepumpe)"; die Unterzeile nennt dann diese Summe, der Preis darüber bleibt der
> Haushaltspreis. Der Netto-Ertrag nennt den PV-Strom der Wärmepumpe, den eedc zum WP-Tarif bewertet („davon 170,7 kWh
> PV-Strom der Wärmepumpe zum WP-Tarif 22,0 ct/kWh"). Ist eine Menge größer als Gerätestrom oder Netzbezug, steht
> „begrenzt" dabei. Die Unterzeile der Kachel sagt dann „Kosten = (Netzbezug − Netzbezug zum Komponenten-Tarif) ×
> Haushaltspreis + …"; trägt dein Haushaltstarif Zeitfenster (HT/NT), steht im Rest der über diesen Rest gewichtete Preis.
>
> **E-Mobilität mit „Netzbezug zum Wallbox-Tarif":** Dieser Zähler des Versorgers **ist** dann die Netzladung deiner
> Wallbox — auch wenn evcc einen anderen PV-/Netz-Anteil meldet; PV-Ladung = Ladung − Netzladung. E-Mob-Ersparnis und
> Heimladekosten rechnen damit, die Herleitung der Wallbox-Zeile (und eines E-Autos, das seine Heimladung aus der Wallbox
> bekommt) nennt „Netzladung: Zähler des Versorgers". Ein E-Auto, das seine Heimladung selbst misst, behält seine eigene
> Aufteilung — der Zähler teilt dann den Rest der Wallbox.
> Weichen evcc und Zähler ab, sagt es der Daten-Checker. Ohne das Feld gilt wie bisher evcc bzw. die Tagesquote. Im
> **Monat der Zuordnung** (der Sensor beginnt mitten im Monat) gilt der Teilwert nicht: dort bleibt die Netzladung evcc
> bzw. die Tagesquote, ab dem ersten vollen Monat der Zähler.
>
> **Wärmepumpe und Wallbox mit gemeinsamem Zähler** (Tarif-Verwendung „Wärmepumpe und Wallbox"): die Netzladung der
> E-Mobilität bleibt evcc bzw. die Tagesquote — der gemeinsame Zähler misst beide Geräte zusammen und teilt nicht je
> Gerät. Die Stromrechnung rechnet den gemeinsamen Netzbezug zum gemeinsamen Tarif; die Kachel nennt den Anteil
> „Wärmepumpe und Wallbox, gemeinsamer Zähler" ([Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif)).

> **Die Ergebnis-Leiter in vier Zeilen** (Netto-Ertrag und Monatsergebnis rechnet eedc für Monat, Jahr und Gesamt gleich):
>
> 1. **Netto-Ertrag** = Einspeise-Erlös + Eigenverbrauchs-Ersparnis (+ Balkonkraftwerk-Rest, + Erlös eines Geräts mit eigenem Vergütungssatz, + Sonstige Positionen) − bei Regelbesteuerung die USt auf den Eigenverbrauch. Das ist, was deine **Erzeugung** einbringt — dieselbe Zahl wie unter *Komponenten → PV-Anlage*, im PDF-Jahresbericht und im HA-Sensor.
> 2. **+ Wärmepumpen- und E-Mobilitäts-Ersparnis − Stromrechnung** (Netzbezug inkl. Grundgebühr) — ein Zwischenstand, den der Tooltip zeigt. Die Wärmepumpen-Ersparnis ist die Summe deiner Geräte, jedes mit seinen eigenen Angaben (Vergleichsheizung, Preis, Zusatzkosten) und den Preisen des Monats — in Monat, Jahr und Übersicht dieselbe Zahl, auch im laufenden Monat.
> 3. **− Betriebskosten** der Komponenten, die in diesem Monat schon (und noch) in Betrieb waren.
> 4. = **Monatsergebnis**. Fehlt die Stromrechnung eines Monats, steht dort „—" mit dem Grund im Tooltip — eedc rechnet sie nicht als 0.
>
> **Gemessen 0 ist 0.** Hat dein Zähler im Monat gemessen, aber keinen Zuwachs — etwa der Netzbezug in einem autarken Monat oder die Einspeisung bei Nulleinspeisung —, steht dort 0 kWh, und Autarkie, Stromrechnung und Ergebnis werden gerechnet (Autarkie 100 %, Stromrechnung 0,00 €). „—" mit dem Rat, einen Zähler zuzuordnen, erscheint nur, wenn wirklich keine Messung da ist. Das gilt im laufenden Monat und in einem vergangenen Monat ohne Abschluss (in einem abgeschlossenen Monat auch dort, wo der Abschluss bei Balkonkraftwerk, Speicher oder PV-Gesamtzähler 0 gespeichert hat) für Einspeisung, Netzbezug, den PV-Gesamtzähler und — aus Home Assistant und MQTT — jeden Zähler jedes Geräts, auch die Wärmepumpe und einzelne Strings. Steht der Zähler eines Strings, während dein PV-Gesamtzähler läuft, zeigt eedc als PV-Erzeugung die Summe der Strings; der Gesamtzähler füllt nur Strings ohne eigenen Wert (bis 4.4.2 bekam der stehende String den Rest des Gesamtzählers). Den Unterschied nennt der Daten-Checker.
>
> Der **Finanz-Block-Saldo** darunter (Komponenten-Tabelle) verteilt dieselben Posten auf die Komponenten. ⚑ **Hast du einen Erzeuger unter *Sonstiges*** (BHKW, Windrad, Wasserkraft), **zählt sein Strom im Netto-Ertrag mit** — er speist hinter denselben Hauszähler. Bewertet wird dabei das **Gerät** nicht (siehe [§3.8](#38-sonstiges)). Die volle Herleitung steht in [Berechnungen §3.2](BERECHNUNGEN.md#32-finanzen-cockpit).

Die **Erfassung** eines Monats (Zählerstände, Monatsabschluss) läuft über das Formular unter [Einstellungen → Daten → Monatsdaten](HANDBUCH_EINSTELLUNGEN.md); ein offener Monatsabschluss wird zusätzlich in der Status-Fußzeile angezeigt.

**Leerer Zustand:** Liegen für den Monat keine Daten vor, bietet eedc konkrete Erfassungs- und Import-Wege als Aktionskarten an.

#### Monat teilen: Monatstext und Monatskarte

In einem **vergangenen** Monat steht im Kopf der Sicht neben „Aktualisieren" der Knopf **„Teilen"**. Er öffnet den Dialog „Monat teilen – Oktober 2026" (mit dem Monat, den die Sicht gerade zeigt): einen fertigen **Monatstext** zum Kopieren und die **Monatskarte** als Bild zum Speichern — etwa für einen Beitrag im Forum oder unter einem Video. Im laufenden Monat gibt es den Knopf nicht; den Monatstext gibt es, sobald der Monat abgeschlossen ist.

**Wann es einen Monatstext gibt:** nur für einen Monat mit **Monatsabschluss** — mit ihm hast du die Werte des Monats bestätigt. Abgeschlossen ist ein Monat, sobald er unter *Einstellungen → Daten → Monatsdaten* eine gespeicherte Zeile hat, aus dem Monatsabschluss oder aus einem Import. Fehlt der Abschluss, sagt der Dialog „Für Oktober 2026 gibt es keinen Monatstext." und darunter „Für diesen Monat gibt es keinen Monatsabschluss." Hast du gemessene Werte dieses Monats, holst du ihn unter *Einstellungen → Daten → Monatsdaten* nach: „Monat einfügen" wählen, Jahr und Monat einstellen und mit „Monat erfassen & abschließen" speichern; steht der Monat dort als „offen", geht es auch über „Erfassen" in seiner Zeile. Außerdem brauchen PV-Erzeugung, Einspeisung und Netzbezug einen Wert für den ganzen Monat; fehlt einer der drei oder deckt er nur einen Teil des Monats, nennt der Dialog den Grund je Größe. Text, Bild und Schalter erscheinen in beiden Fällen nicht. Woran es liegt und was zu tun ist, zeigen die Hinweise unter den Kacheln und der Daten-Checker.

**Was der Text enthält** — dieselben Zahlen wie die Kacheln, gerundet wie dort:

- **Kopf:** „Monatsbilanz PV-Anlage – Oktober 2026", darunter die Leistung der Anlage in kWp und das Bundesland (in Österreich, der Schweiz und Italien das Land).
- **Kennzahlen:** PV-Erzeugung, Direktverbrauch (nur mit Speicher), Eigenverbrauch, Autarkie, Ertrag je kWp, Einspeisung, Netzbezug. Eine Kennzahl ohne Wert fehlt im Text.
- **Community-Vergleich:** „Ertrag je kWp in der Community: Ø … kWh/kWp aus … Anlagen" — der Durchschnitt aller Anlagen, die ihre Daten teilen.
- **Geräte:** je eine Zeile für Speicher, Balkonkraftwerk, Wallbox (ohne Wallbox „Laden zu Hause"), E-Auto, für jede Wärmepumpe (Arbeitszahl, dahinter Heizen, Warmwasser und Kühlen, soweit getrennt gemessen) und für jedes sonstige Gerät. Ein Wert, den eedc nur schätzt — der Verbrauch je 100 km aus der Ladung, der Wirkungsgrad des Speichers ohne Ladestand —, fehlt.
- **Monatsergebnis** in Euro und eine Schlusszeile „Erstellt mit eedc – Energie Effizienz Data Center" — beide über die Schalter.

**Die vier Schalter** gelten für Text und Bild gemeinsam; dein Browser merkt sie sich zusammen mit Hell/Dunkel für das nächste Mal:

| Schalter | Vorgabe | Erscheint nur, wenn … |
|---|---|---|
| „Bundesland nennen" | an | eedc das Bundesland bzw. Land aus Postleitzahl und Land der Anlage kennt |
| „Community-Vergleich" | an | deine Anlage ihre Daten mit der Community teilt ([§5.1](#51-daten-teilen-voraussetzung)) |
| „Hinweis auf eedc" | an | immer |
| „Monatsergebnis in Euro" | aus | eedc für den Monat ein Monatsergebnis ohne fehlenden Posten hat |

Der Community-Vergleich fragt beim Community-Server nur Jahr und Monat ab, keine Kennung deiner Anlage. Antwortet der Server nicht, fehlt die Zeile.

**Monatstext:** Das Feld zeigt den fertigen Text; „Text kopieren" legt ihn in die Zwischenablage (der Knopf zeigt kurz „Kopiert"). Der Text enthält keinen Link, keine Hashtags und keine Emojis. Klappt das Kopieren in der App nicht, markiere den Text im Feld und kopiere ihn von Hand.

**Monatskarte:** ein Bild im Hochformat 1080 × 1350 Pixel mit denselben Zahlen wie der Text, wahlweise „Hell" oder „Dunkel" (Umschalter „Bild:"). Passen nicht alle Gerätezeilen auf das Bild, schließt es mit „+ 3 weitere Geräte" (bzw. „+ 1 weiteres Gerät") — der Text nennt immer alle. Nur auf dem Bild steht unter dem Community-Vergleich „Vergleich: energy.raunet.eu". „Bild speichern" legt die Datei `eedc-monatskarte-2026-10-hell.png` (bzw. `-dunkel`) in deine Downloads; in der iPhone-App öffnet sich dafür das Teilen-Blatt. Klappt das Speichern in der App nicht, drücke lange auf das Vorschaubild.

> **Was Monatstext und Monatskarte nicht zeigen:**
>
> - **Werte je Gerät** bei Speicher, E-Auto, Wallbox und Balkonkraftwerk — hast du mehrere davon, steht eine Zeile je Art mit der Summe und der Zahl der Geräte, z. B. „Speicher (2 Geräte)".
> - **Den laufenden Monat** und Monate ohne vollen Wert für PV-Erzeugung, Einspeisung oder Netzbezug.
> - **Einen regionalen Community-Vergleich** — der Vergleich ist der Durchschnitt aller teilenden Anlagen; ohne Teilen mit der Community gibt es ihn nicht.
> - **Den Namen deiner Anlage**, einen Link, Hashtags oder Emojis.
> - **Andere Bildformate** als das Hochformat, und kein Teilen-Menü des Telefons direkt aus dem Dialog.

### 2.4 Jahr/Gesamt

Die **Jahr/Gesamt**-Sicht fasst die Anlage über ein ganzes Jahr zusammen — vom Backend über die Monate gerechnet: Mengen und Beträge als Summe, Quoten wie Autarkie aus den Monaten, die beide Größen tragen (steht ein Monat ohne Netzbezugswert im Jahr, sagt der Tooltip „aus 8 von 9 Monaten"). Über den Selektor an der Seite — mobil über die Jahres-Leiste — wählst du das Jahr; die Kennzahlen tragen einen Trend-Pfeil zum Vorjahr.

> **„Gesamt" ist heute kein eigener Zeitraum, sondern steckt in einzelnen Kennzahlen.** Wo eine Zahl über die volle Laufzeit gilt, sagt sie es selbst — die Kachel **CO₂ kumuliert** trägt den Vermerk „gesamte Historie — nicht jahresgebunden" und bleibt beim Jahreswechsel stehen. Eine Selektor-Stellung, die die **ganze Seite** auf die Gesamtlaufzeit umschaltet, gibt es nicht und ist nicht geplant: die volle Laufzeit zeigen je Gerät der **Komponenten-Hub**, für die Anlage der **Jahresbericht** mit „Gesamtzeitraum“, die **Auswertungen** (Finanzen, Energie, Tabelle) mit „Alle Jahre“ und die Kachel **CO₂ kumuliert** hier auf der Seite.

**Hero-Kennzahlen** — die drei wichtigsten Werte prominent, je mit Trend-Pfeil zum Vorjahr:

- **Autarkie** (%), **Spezifischer Ertrag** (kWh/kWp), **Netto-Ertrag** (€)

> Der **Netto-Ertrag** hier ist derselbe wie im Monat und unter *Komponenten → PV-Anlage* — die **Erzeugungs-Größe** der Ergebnis-Leiter (siehe [§2.3](#23-monat), „Die Ergebnis-Leiter in vier Zeilen"). Das **Jahresergebnis** folgt derselben Regel wie das Monatsergebnis: Fehlt einem Monat die Stromrechnung, steht „—" mit dem Monat im Tooltip.

> **Monate ohne Monatsabschluss.** Hat ein vergangener Monat noch keinen Monatsabschluss, rechnet das Jahr ihn mit den
> Werten aus Home Assistant (bzw. MQTT oder einem Connector) mit und sagt es über dem Vergleich: „1 Monat ohne
> Monatsabschluss (Sep), Werte aus Home Assistant — Übersicht und Jahresbericht zählen ihn nicht mit." Die Übersicht,
> der Jahresbericht und der HA-Sensor rechnen nur mit abgeschlossenen Monaten — und nur mit solchen, deren Einspeisung
> und Netzbezug erfasst sind: Hat ein Import die Monatszeile ohne diese Werte angelegt (etwa nur mit Wallbox-Daten),
> zählen Übersicht, Jahresbericht, HA-Sensor, *Auswertungen → Tabelle* und der Community-Upload den Monat bei
> Eigenverbrauch, Autarkie und Ersparnis nicht mit (die Tabelle zeigt dort „–"), bis das Feld erfasst ist; der
> Daten-Checker nennt ihn („Netzbezug nicht erfasst"). Dasselbe gilt in der Monatsliste und im Verlauf hier für einen
> Monat **ohne** Monatsabschluss, dessen Einspeisung oder Netzbezug an keinem Tag gemessen wurde (etwa eine Anlage ohne
> Einspeisungs-Zähler): er zeigt seine PV-Erzeugung, aber „–" bei Netzwerten, Eigenverbrauch, Autarkie und Ersparnis —
> wie der Kopf darüber und *Cockpit → Monat* —, statt Eigenverbrauchsquote 100 % und eine Ersparnis auf die ganze
> Erzeugung. Kann ein Monat gar nicht berechnet
> werden, nennt die Zeile ihn ebenfalls; das Jahresergebnis bleibt dann — wie bei einer fehlenden Stromrechnung — leer
> („—“) und nennt den Monat als fehlenden Posten.
> **Monat ohne Wert.** Führt für einen vergangenen Monat keine Quelle eine Menge (kein Monatsabschluss, und Home
> Assistant bzw. MQTT haben für den Monat keine Zeile), fällt er nicht still aus dem Jahr: über dem Vergleich steht
> «Summe unvollständig» mit dem Zeichen des Daten-Checkers, der den Monat unter «Zähler hat für abgeschlossene Monate keinen Monatswert» nennt (Größe,
> Zähler, Monate, Lösungsweg an der Quelle). Nur wenn an keiner Größe des Monats das Zeichen steht, steht dort weiter der Satz
> („Feb 2026 ohne Wert — für diesen Monat liegt keine Menge vor; die Summen des Jahres sind unvollständig.“).
> eedc setzt für ihn keine 0 ein.
> **Ohne Home Assistant** (oder wenn Home Assistant gerade nicht antwortet) zeigt *Cockpit → Monat* einen solchen Monat
> auch vor dem Abschluss, wenn die Kanäle ihn decken — die Zähler der Bilanz (Netz, PV, Speicher …) führen den ganzen
> Kalendermonat lückenlos in den gespeicherten Stundenwerten aus Home Assistant oder in der eigenen Summe aus MQTT-Zählerständen; dann nennt er dieselben Zahlen
> wie der Verlauf hier im Jahr (Quellen-Etikett „Tageswerte"). Deckt die Mitschrift den Monat nur teilweise (etwa der
> erste Monat nach der Einrichtung), zeigt *Cockpit → Monat* ihn erst nach dem Abschluss — eine Teilmenge der Tage wäre
> eine stille Untertreibung —, während der Verlauf hier im Jahr ihn schon vorher aus den mitgeschriebenen Tagen zeigt.

Der Finanzen-Block als Komponenten-Finanz-Tabelle erscheint auch in Jahr/Gesamt.

**PV-Verteilung** — ein Balken, der zeigt, wohin der erzeugte Strom geflossen ist (Direktverbrauch / Speicher / Einspeisung). Daneben stehen die Kachel **Grundlast SOLL/IST** und der Hinweis, aus welchen Geräten die PV-Erzeugung stammt.

**Energiebilanz** — PV-Erzeugung, Direktverbrauch, Einspeisung, Netzbezug, dazu der Block **Vergleich (IST/VJ/Ø)**: jede Kennzahl neben ihrem Vorjahreswert und dem Mittel der übrigen Jahre, jeweils mit Differenz. Unter „PV-Erzeugung" steht dort — wie im Monat — die Unterzeile **„Wandlungsverluste …"**, wenn deine Anlage Strings und einen Anlagenzähler misst: die Summe der Monate des IST-Fensters mit Wert, Prozent bezogen auf die Summe ihrer String-Zähler. Ersparnis, USt und CO₂ des Jahres rechnen ohne sie, soweit eedc sie als Wechselrichterverlust kennt (s. Monat).

> **Warum weicht der Gesamtverbrauch von meinem Herstellerportal ab?** eedc bilanziert den Verbrauch aus deinen Werten: `Erzeugung − Einspeisung − Speicher-Ladung + Speicher-Entladung + Netzbezug`. Viele Hybrid-Wechselrichter (z. B. E3DC) messen PV und Speicher **DC-seitig**, Einspeisung und Netzbezug aber **AC-seitig** — dann enthält der Gesamtverbrauch die Wandlungsverluste und liegt rund **3–5 % der Erzeugung** über dem „Hausverbrauch" im Portal, das seine Verluste herausrechnet. Beide Werte stimmen: eedc zeigt, was deine Anlage liefern musste (die richtige Basis für Autarkie und Eigenverbrauchsquote), das Portal, was die Verbraucher gezogen haben. **Für Ersparnis, USt und CO₂ gilt das nicht:** eine im Wechselrichter verlorene Kilowattstunde hättest du ohne PV-Anlage nie gekauft. Kennt eedc die Verluste — String-Zähler **und** ein Anlagenzähler nach dem Wechselrichter, kein DC-gekoppelter Speicher —, rechnet es Ersparnis, USt und CO₂ mit dem Eigenverbrauch ohne sie. Details und ein Rechenrezept zum Nachprüfen stehen in der [Berechnungsreferenz 3.1](BERECHNUNGEN.md#31-energie-bilanz-monatskennzahlen).

> **Welche Monate die Jahreszahl umfasst.** Ein Monat zählt zum Jahr, sobald er **Daten trägt** — nicht erst, wenn du ihn im Monatsabschluss abgeschlossen hast. Das ist ein Unterschied: die Zählerstände eines Monats trägst du oft erst Wochen später nach, die Messwerte deiner Komponenten liegen längst vor. Bis dahin fehlte dieser Monat der Jahreszahl vollständig. Der Kopf des Kennzahlen-Blocks nennt sein Fenster genau dann, wenn die Kacheln **mehr Monate** zählen als die Vergleichstabelle darunter (`Jan–Aug (bis heute) · 5 Energie-Kennzahlen …`); **auch mehrere offene Monate** werden so gefunden, ebenso eine Lücke mitten im Jahr. Decken sich beide, steht dort nichts — dann gibt es auch nichts zu unterscheiden.
>
> **Womit sich das Jahr vergleicht — und über welche Monate.** Die Energiebilanz stellt dem **IST** zwei Vergleichsspalten gegenüber: das **Vorjahr** und den **Ø der übrigen Jahre**. Verglichen wird über die **abgeschlossenen** Monate, und zwar auf **allen** Spalten gleich — der laufende Monat bleibt außen vor. Sonst stünden zwei Augusttage gegen einen vollen August des Vorjahrs. Auch das Vergleichsjahr wird beschnitten: im laufenden Jahr stünden sonst die bisher gelaufenen Monate gegen ein volles Vorjahr — im Juli sechs gegen zwölf, und die PV-Erzeugung sähe um fast die Hälfte eingebrochen aus, obwohl nichts passiert ist. Eine **Lücke mitten im Jahr** wirkt genauso: verglichen werden immer *dieselben* Monate, nicht „die ersten N".
>
> **Deshalb sind Kachel und Tabelle nicht dieselbe Zahl** — die Kachel zählt das Jahr **bis heute**, die Tabelle bis zum letzten abgeschlossenen Monat. Dass dabei die größere Zahl direkt über der kleineren steht, ist richtig und kein Widerspruch. Beide Blöcke sagen nicht nur, *welchen* Zeitraum sie meinen, sondern auch *warum* er sich unterscheidet: der Block-Kopf über den Kacheln (`Jan–Aug (bis heute)`), der Kopf der IST-Spalte und der Bilanz-Block-Kopf (`Jan–Jul (abgeschlossen)`), dazu der ausgeschriebene Satz unter der Tabelle. Der Zusatz in Klammern erscheint nur, solange die beiden Zeiträume auseinanderfallen — bei einem abgeschlossenen Jahr fällt er weg.
>
> **Steht dort weniger als ein volles Jahr, sagt die Anzeige es** — am Spaltenkopf, an den Kennzahl-Kacheln (`VJ (Jan–Jul): 5.146 kWh`) und als Satz unter der Tabelle („Vergleich beschnitten auf die gemeinsamen Monate: Jan–Jul"). In den **Ø der übrigen Jahre** geht nur ein Jahr ein, das dieses Fenster **ganz** abdeckt: Ist deine Anlage im Juni 2023 in Betrieb gegangen, trüge 2023 zu einem Vergleich über Jan–Jun nur einen einzigen Monat bei — dann bleibt das Jahr draußen, und die Zeile darunter zählt entsprechend („Ø aus 2 Jahren" statt 3). Hat das Vorjahr **gar keinen** gemeinsamen Monat, entfällt die Vergleichsspalte („—"), statt 0 zu zeigen. Bei einem abgeschlossenen Jahr mit vollständigen Daten ändert sich nichts.
>
> *Bis Version 4.0.6 verglich diese Sicht das laufende Jahr mit vollen Vorjahren. Wenn deine Vorjahres- und Ø-Spalten kleiner geworden sind und die Δ-Prozente moderater ausfallen, ist das die Korrektur — deine Anlage hat sich nicht verändert.*
>
> *Ebenfalls bis 4.0.6 fehlte der Jahreszahl jeder Monat ohne Monatsabschluss. Wenn deine Jahres-Erzeugung sichtbar **gestiegen** ist, ist das die Korrektur — die alte Zahl war zu klein. Am Beispiel einer Testanlage im August 2026: 7.703 kWh vorher, 9.547 kWh nachher, weil der volle Juli fehlte.*

**Effizienz-Quoten (Ring-Anzeigen):**

- **Autarkie** = (Gesamtverbrauch − Netzbezug) / Gesamtverbrauch × 100 %
- **Eigenverbrauchsquote** = Eigenverbrauch / PV-Erzeugung × 100 %

**Komponenten-Status** — Schnellstatus aller Komponenten mit Sprung in die jeweilige Komponenten-Sicht. Wärmepumpe-, Speicher-, E-Auto- und Wallbox-Kennzahlen verwenden durchgängig dieselben Icons, Farben und Reihenfolgen wie überall in eedc.

**Trend-Historie** — Jahresvergleich und saisonale Muster (beste/schlechteste Monate) über alle bisherigen Jahre. Die reine **Degradations-Prognose** (geschätzter Leistungsrückgang pro Jahr) liegt dagegen in der [Aussicht](#25-aussicht).

**Speicher im Jahr** — der Block erscheint, wenn im gewählten Jahr ein Speicher Bewegung hatte. Er zeigt eine Zeile je Monat (neueste zuerst) mit **Ladung**, **Entladung**, **Vollzyklen**, **Solar-Anteil** der Ladung, **Auslastung** und **Netto-Nutzen** in Euro, dazu eine Gesamtzeile und darunter einen Vergleich der beiden Saison-Fenster **Sommer (Jun–Aug)** und **Winter (Nov–Feb)**.

- **Auslastung** = Entladung ÷ (Kapazität × Tage des Zeitraums). Sie beantwortet „wie viel von dem, was der Speicher hergäbe, nutze ich tatsächlich" — und ist anders als die Vollzyklen zwischen einem kurzen Februar und einem langen Juli direkt vergleichbar. Im **laufenden** Monat zählen nur die bereits abgelaufenen Tage; sonst stünde am 3. eine Zahl, die mehr über das Datum aussagt als über den Speicher. Werte über 100 % sind möglich und richtig — dann wurde mehr als eine Kapazität pro Tag durchgesetzt.
- **Netto-Nutzen** ist derselbe Betrag, der im Finanzen-Block desselben Monats in der Speicher-Zeile steht: die entladene Energie ersetzt Netzbezug, abzüglich der Einspeisevergütung, die sie sonst erbracht hätte. Aus dem **Netz** geladene Energie zählt getrennt, sie hätte nie eingespeist werden können (Details: [Berechnungsreferenz 3.3](BERECHNUNGEN.md#33-speicher-einsparung)).
- **Leere Felder sind Absicht.** Ohne gepflegte **Kapazität** stehen Vollzyklen und Auslastung auf „—" statt auf 0 — ein Speicher ohne Kapazitätsangabe ist ein *unbekannter*, kein ungenutzter; der Daten-Checker weist darauf hin. Ohne gepflegte **Netzladung** bleibt der Solar-Anteil leer, statt 100 % zu behaupten. Hat der Speicher in einem Monat **0 kWh entladen** (der Zähler führt die 0, oder sie steht im Monatsabschluss), zeigen Vollzyklen und Auslastung 0 bzw. 0 %; „—" steht nur, wenn die Entladung keinen Wert hat. Dasselbe gilt für die Gesamtzeile und die Saison-Fenster: sie zählen die Monate mit Wert. Fehlt einem Monat der Wert, steht unter der Summe **„unvollständig"**, und die Auslastung der Gesamtzeile bzw. des Saison-Fensters zeigt „—", wenn ihr die Entladung oder die Tage eines Monats fehlen. Das gilt auch für einen Monat, in dem der Speicher in Betrieb war, aber weder Ladung noch Entladung einen Wert hat — er erscheint nicht als Zeile, und Ladung, Entladung, Vollzyklen und Netto-Nutzen der Gesamtzeile tragen „unvollständig". Den Solar-Anteil der Gesamtzeile rechnet eedc aus den Monaten, in denen Ladung **und** Netzladung einen Wert haben; hat kein Monat beide, steht „—".
- Die beiden Saison-Fenster sind **Fokus-Zeiträume, keine Aufteilung des Jahres**: Frühjahr und Herbst zählen in keinem von beiden. Das steht auch unter der Tabelle.

> Die **Tiefe** zum Speicher — „hätte mehr Kapazität etwas gebracht?" und der Sizing-Rechner — gehört nicht hierher, sondern in den [Komponenten-Hub](#3-komponenten--die-was-achse): dort steht, was über die **Lebensdauer** des Geräts geht, hier, was sich auf einen **Zeitraum** bezieht.

**CO₂-Bilanz** — ein eigener Block mit dem Verlauf der vermiedenen Emissionen. Das gestapelte Monats-Diagramm trennt die drei Quellen, aus denen die Ersparnis entsteht: **PV/Eigenverbrauch** (vermiedener Netzstrom), **Wärmepumpe** (vermiedene fossile Wärme) und **E-Mobilität** (vermiedener Kraftstoff); die Autarkie desselben Monats läuft als Linie mit. Hat ein Monat keinen Autarkie-Wert (etwa weil Einspeisung oder Netzbezug nicht erfasst sind), hat er keinen Punkt, und die Linie bricht dort ab — ebenso die Linie „Autarkie %" im Block „Verlauf"; eine 0 % bleibt ein Punkt. Über dem Diagramm stehen zwei Kennwerte, die sich bewusst auf **verschiedene Zeiträume** beziehen:

- **CO₂ eingespart** — die Summe des **gewählten Jahres**; sie ändert sich, wenn du das Jahr wechselst.
- **CO₂ kumuliert** — die **gesamte Historie** seit Inbetriebnahme; sie bleibt beim Jahreswechsel stehen. Der Kennwert sagt das auch dazu.

Wie bei jedem Block lässt sich der Verlauf über ⤢ auf **Vollbild** stellen und dort zwischen Diagramm und **Tabelle** umschalten (mit CSV-Export).

> **Nicht zu verwechseln mit der CO₂-Amortisation** unter **Auswertungen → CO₂** (§4.4). Diese Sicht hier beantwortet „**wann** habe ich wie viel gespart" — Zeitverlauf, nach Quelle getrennt. Die Amortisation beantwortet „**wann ist die Herstellungs-CO₂ meiner Komponenten wieder eingespielt**" (Lebensdauer) und rechnet deshalb immer über die gesamte Historie, nie über ein einzelnes Jahr.

> **Zurück als Monatstext: die Social-Media-Textvorlage.** Bis Version 3 konntest du über ein Teilen-Symbol im Kopf des Cockpits einen kopierfertigen Text für Social-Media-Posts erzeugen; mit der neuen Oberfläche (v4) war diese Funktion weggefallen. Seit Version 4.3.7 gibt es dafür in *Cockpit → Monat* den Knopf „Teilen" — mit Monatstext und Monatskarte für jeden abgeschlossenen Monat, siehe [Monat teilen](#monat-teilen-monatstext-und-monatskarte). Nicht gemeint ist das **Teilen mit der Community** — das gibt es unverändert, siehe [5. Community](#5-community).

**Kennzahl-Tooltips** — jede Kennzahl zeigt bei Hover/Tipp Formel, eingesetzte Zahlen und Ergebnis. Bei ROI- und Amortisations-Werten kommt eine **„Sicht"-Zeile** hinzu, die die Bezugsbasis klärt (pro Investition vs. gesamt, Jahres-ROI vs. kumuliert, IST vs. Prognose) — eedc zeigt bewusst mehrere ROI-Sichten parallel.

### 2.5 Aussicht

Die **Aussicht** bündelt alle vorwärtsgerichteten Analysen auf einer Seite. Über einen **Horizont-Selektor** wählst du, wie weit du blickst — **Heute**, **Kurzfristig** oder **Langfristig**. Die Seite öffnet mit **Heute**.

**Heute:** der laufende Tag mit der Prognosequelle der Anlage, in vier Blöcken:

- **Heute** — die Kacheln „Erwartet heute", „Bis jetzt", „Rest heute" und „Morgen", darunter der Stand „am Morgen", der Lage-Satz („Heller als vorhergesagt", „Wie vorhergesagt", „Trüber als vorhergesagt") und, wo es sie gibt, die Spanne.
- **Tagesverlauf** — Ist, Erwartung und Prognose am Morgen je Stunde; weitere Quellen blendest du mit einem Klick auf ihren Namen in der Legende ein.
- **Nächste Tage** — je Tag der Wert der Prognosequelle dieser Anlage; eine Spanne gibt es nur für morgen. Das Symbol der Kachel ist das Wetter des Tages aus der Vorhersage von Open-Meteo, auch wenn die kWh-Zahl von einer anderen Quelle stammt; ohne Wetter steht ein Kalender-Bild.
- **Heute steuern** — Überschuss, Speicher und günstige Zeiten: die Werte der Export-Sensoren in vier Kacheln („Überschuss bis jetzt", „Überschuss erwartet heute", „Letzte Stunde", „Günstigste 2 Stunden") und eine Tagesleiste von 0 bis 24 Uhr mit Überschuss, Kosten je kWh, Speicher und den Fenstern je Gerät; das „i" hinter einem Namen (eines je Kachel und je Zeile) nennt Herkunft, Sensor, ob der Wert an Home Assistant geht, und wie er gerechnet ist.

Was die Zahlen bedeuten und wo ihre Grenzen liegen, steht im [Handbuch Prognosen §3](HANDBUCH_PROGNOSEN.md#horizont-heute--der-laufende-tag) und [§9](HANDBUCH_PROGNOSEN.md#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst).

**Kurzfristig (nächste 7–14 Tage):**

- Datenquelle: Open-Meteo-Wetterprognose
- Tägliche Erzeugungsschätzung auf Basis der Globalstrahlung, kalibriert mit dem **eedc-Lernfaktor**, sobald genug IST-Daten vorliegen
- Wettersymbole und ein Datenquelle-Kürzel je Tag (MS = MeteoSwiss ICON-CH2, D2 = ICON-D2, EU = ICON-EU, EC = ECMWF IFS, BM = best_match)
- Die Tagesbalken tragen den **erwarteten kWh-Ertrag direkt am Balken** (Balkenlänge = PV-Ertrag), sodass sich die Tage ohne Achsenablesen vergleichen lassen
- SFML und NoxCast erscheinen hier nicht — diese Sicht blickt 7–14 Tage voraus, beide liefern drei Tage. Die Prognosequelle der Anlage steht im Horizont **Heute** und im Live-Cockpit (Karte *Solar-Aussicht*)
- Das Wettermodell lässt sich pro Anlage fest wählen (Einstellungen → Stammdaten → Anlage → Wettermodell); ohne Auswahl entscheidet eedc automatisch.

**Stundenwerte mit IST:** Steht der Tages-Picker auf **heute**, zeigt die Stundentabelle neben der Prognose eine Spalte **PV IST** mit den bereits gemessenen Stunden; die Summenzeile addiert nur das Gemessene, künftige Stunden bleiben leer. Für andere Tage entfällt die Spalte — dort gibt es kein IST.

**Prognose-Vergleich / Prognosegüte:** Wie gut die Prognosequellen (OpenMeteo, eedc kalibriert, Solcast, SFML, NoxCast) gegen das IST getroffen haben, mit Prognosegüte, Fehlerkalender und Stundenprofilen, findest du in [Auswertungen → Prognose](#43-prognose-genauigkeit-gegen-ist).

**Langfristig:**

- PVGIS-basierte Jahresprognose (Erwartungswerte oder TMY)
- **Performance Ratio**: historischer Vergleich IST vs. SOLL auf Basis der Global Tilted Irradiance (GTI)
- monatliche Aufschlüsselung der erwarteten Erzeugung

**Degradations-Prognose:** geschätzter Leistungsrückgang pro Jahr, primär aus vollständigen Jahren (12 Monate), Fallback über TMY-Auffüllung für unvollständige Jahre.

> **Datenkonvention:** Alle Quellen der Aussicht nutzen die **Backward-Slot-Konvention** (Slot N = Energie aus [N−1, N)). Damit liefert IST um 06:00 noch 0 kWh, und Tagessummen passen exakt zur Stundensumme — Industriestandard (HA Energy Dashboard, SolarEdge, SMA, Fronius, Tibber).

---

## 3. Komponenten — die Was-Achse

Die **Komponenten**-Achse zeigt jeden Gerätetyp einzeln und in der Tiefe. Unter der Hauptnavigation erscheint für **jeden Typ, den deine Anlage besitzt**, ein eigener Reiter. Die Reihenfolge ist einheitlich (Erzeuger, Speicher, Verbraucher); ein Reiter fehlt, solange du keine Komponente dieses Typs erfasst hast.

Mögliche Reiter: **PV-Anlage · Speicher · Balkonkraftwerk · Wärmepumpe · Wallbox · E-Auto · Sonstiges**.

> **Erfassen vs. Auswerten:** Diese Achse **wertet aus**. Neue Geräte anlegen oder Parameter ändern tust du unter **Einstellungen → Komponenten**. Aus jeder Komponenten-Sicht führen Bearbeiten-Links direkt dorthin.

### 3.1 Gemeinsamer Aufbau je Komponente

Jede Komponenten-Sicht bezieht sich auf den **Gesamtzeitraum** (kein Datums-Selektor — zeitliche Differenzierung erledigt das Cockpit) und ist aus denselben Block-Bausteinen aufgebaut. Wie in allen Sichten kannst du die Blöcke klappen, umsortieren, fokussieren und einzelne Anzeigen parken (siehe [§1.3](#13-das-block-modell-klappen-fokussieren-umsortieren-parken)).

| Block | Inhalt |
|-------|--------|
| **Überblick** | **Wärmepumpe**, **E-Auto** und **Wallbox**: ein Schaubild des Gerätetyps mit Live-Kacheln und daneben „Auf einen Blick" — die einzige Live-Fläche im Hub, siehe [§3.4](#34-wärmepumpe), [§3.5](#35-e-auto), [§3.6](#36-wallbox) |
| **Kennzahlen (gesamte Laufzeit)** | die Kernkennzahlen des Typs über die gesamte Laufzeit — keine Live-Werte (immer offen) |
| **System-Struktur / Zuordnung** | Aufbau und Kopplung (z. B. Wechselrichter → Module/Speicher) bzw. Herkunft der Werte — sofern für den Typ sinnvoll |
| **Sub-Komponente** | untergeordnete Kennzahlen (z. B. gekoppelter Speicher) — sofern vorhanden |
| **Verlauf (gesamte Historie)** | Zeitreihe über die komplette Laufzeit, oft mit Verteilungen und Monats-Detailtabelle |
| **Vergleich** | Jahresvergleich bzw. komponentenspezifische Analyse |
| **Wirtschaftlichkeit** | Ertrags-Zusammensetzung bzw. Kostenvergleich; ohne belastbares Modell ehrlich als „nicht bewertet" |
| **Dokumente & Infos** | mit dieser Komponente verknüpfte Infothek-Einträge (Verträge, Datenblätter) |
| **Daten-Qualität** | offene Daten-Checker-Befunde genau dieser Komponente, mit Sprung zur Reparatur-Werkbank |
| **Einstellungen** | Parameter und Datenquellen-Zuordnungen dieser Komponente, mit Bearbeiten-Links |

Blöcke, die für einen Typ keine Daten haben, werden ehrlich als „im Bau" / „keine Daten" markiert statt mit Platzhalter-Zahlen gefüllt. Hat eine Anlage **mehrere Geräte desselben Typs** (z. B. zwei Wärmepumpen), erscheint oben ein **Geräte-Selektor**.

> **Diese Achse rechnet mit *abgeschlossenen* Monaten — das ist der Unterschied zum Cockpit.**
> Eine Komponenten-Sicht ist die **Lebenslauf-Sicht** eines Geräts: Zyklen, Wirtschaftlichkeit und
> Amortisation entstehen aus den Monatswerten, die du im Monatsabschluss erfasst oder importierst.
> Ein Gerät, das du **im laufenden Monat** angeschafft hast, steht hier deshalb zunächst auf Null,
> obwohl **Cockpit → Tag** und **Cockpit → Monat** es längst zeigen — die rechnen aus den laufenden
> Sensorwerten. Die Sicht sagt das auch: Über den Blöcken steht der Grund und der Weg dorthin, wo das
> Gerät heute schon zu sehen ist. Dasselbe gilt für Geräte, die stillgelegt oder auf inaktiv gesetzt
> sind.

> **Wo ist die „Aussicht" je Komponente?** Bewusst nicht im Hub. Zeitlich-vorausschauende Sichten laufen zentral über [Cockpit → Aussicht](#25-aussicht).

### 3.2 PV-Anlage

Der PV-Reiter fasst **Wechselrichter, zugeordnete Module und DC-Speicher** zu einem System zusammen.

- **Wechselrichter-Übersicht** mit zugeordneten Modulen (System-Struktur zeigt die Topologie WR → Module/Speicher, inkl. Hinweis auf Module/Speicher ohne Zuordnung)
- **String-Vergleich** nach Ausrichtung (Süd, Ost, West)
- **Spezifischer Ertrag** (kWh/kWp) — wichtig für Vergleiche
- **SOLL/IST** gegen die Solarprognose; konsistente Farben (SOLL blau, IST amber, positive Abweichung grün)
- **Performance Ratio** auf Basis der Global Tilted Irradiance (GTI) — bei steilen Modulen und tiefer Wintersonne realistischer als auf GHI-Basis (verhindert physikalisch unmögliche PR-Werte > 1)
- **Wandlungsverluste** im Block **„Verlauf"** — eine Zeile unter dem Diagramm über die gesamte Historie, z. B. **„Wandlungsverluste 36,0 kWh (5,7 %)"**: wie viel die String-Zähler zusammen mehr gezählt haben als der Anlagenzähler hinter dem Wechselrichter, in Prozent der String-Summe. Hinweis an der Zeile: „Differenz zwischen der Summe der String-Zähler (vor dem Wechselrichter) und dem Anlagenzähler (dahinter). Ersparnis, USt und CO₂ rechnen mit dem Eigenverbrauch ohne diese Verluste; Bilanz, Autarkie und Eigenverbrauchsquote tragen sie weiter." Die Zeile erscheint nur mit Anlagenzähler und einem Wert über 0; sie ist einzeln parkbar.

Bei **Einzel-String-Anlagen** (genau eine PV-Modul-Investition) entfällt die redundante „Stringsumme"-Zeile.

> **Drei Zahlen, drei Fragen — die Spalten der String-Tabelle:**
> **Performance** misst jeden String gegen **seine eigene** Prognose; Ausrichtung und Neigung stecken
> also schon in der Vorgabe. Ein Nordwest-Dach mit 100 % erfüllt genau das, was für Nordwest zu
> erwarten war — es ist damit *nicht* so gut wie ein Süd-Dach mit 100 %.
> **kWh/kWp** ist die Kennzahl für den Vergleich der Dächer untereinander (dort liegt die bessere
> Ausrichtung vorn, auch mit weniger Modulen).
> **Anteil** zeigt das Gewicht am Gesamtertrag — hier gewinnt in der Regel die größere Fläche.
> Die Fußzeile summiert kWp, SOLL und IST der ganzen Anlage.

> **Die Modulwerte sind gemessen, wo sie gemessen sind — und gekennzeichnet, wo sie gerechnet sind.**
> Der Block **„Verlauf"** zeigt seit v4.0.1 die **eigenen Messwerte** je Modul; bis v4.0.0 zerlegte er
> die Gesamterzeugung stur nach Nennleistung, wodurch ein verschatteter oder abgeschalteter String
> unsichtbar blieb und alle Module rechnerisch denselben spezifischen Ertrag hatten. Der Block
> **„Vergleich"** zeigt dieselben Messwerte — **beide Blöcke einer Karte sagen jetzt dasselbe.**
>
> Wer **nur einen Gesamt-Sensor** für mehrere Strings hat, sieht in beiden Blöcken erstmals Werte, wo
> vorher 0 bzw. eine leere Sicht stand: die Gesamterzeugung anteilig nach Nennleistung verteilt und
> mit einer **Herkunfts-Zeile „geschätzt (kWp-Anteil)"** gekennzeichnet. Die 0 war die unehrlichere
> Anzeige — erzeugt wurde ja etwas.
>
> **Gemischt erfasst? Dann bleibt gemessen gemessen.** Misst ein Teil der Strings selbst und ein Teil
> nicht, behalten die messenden Module ihren echten Wert; nur die übrigen bekommen den **Rest** des
> Gesamtwerts nach Nennleistung. Bis v4.0.1 kippte in dieser Lage die ganze Anlage auf kWp-Anteile —
> ein einziger Sensor-Aussetzer reichte, und die Messwerte der anderen Strings waren für den Monat
> verschwunden.
>
> **Solange die Werte verteilt sind, nennt eedc bewusst keinen besten und keinen schwächsten String.**
> Eine Platzierung wäre dort nur die Reihenfolge der Nennleistungen. Wer das Ranking zurückhaben will,
> gibt jedem Modul einen eigenen Erzeugungs-Sensor
> ([Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung)).
>
> **Der Erzeugungs-Stapel im Verlauf zeigt alle Erzeuger hinter dem Zähler** — Module,
> Balkonkraftwerk und sonstige Erzeuger je als eigenes Segment; er heißt bei mehreren Quellen
> „Erzeugung nach Quelle" statt „nach Modul". So sind der Erzeugungs- und der Verwendungs-Stapel
> daneben **summengleich**; vorher stand links nur die Modul-Erzeugung und rechts die Verwendung der
> *gesamten* Erzeugung.

**SOLL/IST verstehen:**

| Kennzahl | Bedeutung |
|----------|-----------|
| **SOLL** | erwarteter Ertrag aus Standort, Ausrichtung, Neigung |
| **IST** | tatsächlich gemessener Ertrag |
| **Abweichung** | positiv = besser als erwartet, negativ = schlechter |

Typische Abweichungen: ±5 % normal (Wetter), ±10–15 % prüfen (Verschattung? Verschmutzung?), > 20 % Handlungsbedarf (Defekt? Fehlkonfiguration?).

> **Ohne PVGIS-Prognose** entfallen SOLL, Abweichung und Performance — deine **gemessenen** Erträge
> je String, ihr Anteil am Gesamtertrag und der spezifische Ertrag (kWh/kWp) bleiben sichtbar. Eine
> Zeile oben sagt, dass die Prognose fehlt und wo du sie abrufst
> ([Einstellungen → Solarprognose](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose)). Bis Version 4.0.8
> blendete diese Sicht ohne Prognose **alles** aus, auch die Messwerte.

> **Im laufenden Monat zählt das SOLL nur die vergangenen Tage** — steht am 4. August ein SOLL von
> 179 kWh statt der 1.388 kWh des ganzen Monats, ist das kein Fehler: verglichen wird der bisherige
> Ertrag mit dem, was bis heute zu erwarten war. Die Kachel schreibt das Fenster dazu
> („anteilig · 4 von 31 Tagen"); mit dem Monatsabschluss steht dort wieder der volle Monat.



### 3.3 Speicher

- **Vollzyklen** = entladene Energie ÷ Kapazität — dieselbe Zahl in Tag, Monat, Jahr, PDF und HA-Sensor. Eine Entladung von 0 kWh mit Wert ergibt 0 Vollzyklen, eine Entladung ohne Wert „—". Gezählt wird die *entnommene* Energie (darauf zielen Hersteller-Garantien), geteilt durch die **Brutto**-Kapazität. Wer eine „nutzbare Kapazität" gepflegt hat, findet sie beim Wirkungsgrad wieder, nicht hier ([Berechnungen §3.3](BERECHNUNGEN.md#33-speicher-einsparung)).
- **SoC-Hübe** (Energieprofil-Tagestabelle, optionale Spalte) — die zweite, andere Zahl: sie summiert die tatsächlichen Ladestands-Bewegungen (ein voller Hub 0→100→0 = 1). Wer den Speicher zwischen 10 und 90 % fährt, sieht hier 0,8 pro Hub. Sie braucht einen SoC-Sensor und ist ausschließlich aus dem **stationären** Speicher-SoC gebildet; E-Auto-SoC ist zuverlässig ausgeschlossen.
- **Effizienz** = Entladung / Ladung × 100 % (durchgängig cyan)
- **Wirkungsgrad-Hinweis** — liegt der gemessene Wirkungsgrad mehr als 5 Prozentpunkte unter dem gepflegten Wert, sagt der Speicher-Block das. **Das ist nicht automatisch Alterung.** Bei einem **AC-gekoppelten** Speicher enthält die Messung die Wandlung des Batterie-Wechselrichters, sofern Ladung und Entladung hausseitig gezählt werden — dann beschreibt der Wert die Messstelle und nicht den Speicher (siehe [Typ-spezifische Parameter](HANDBUCH_EINSTELLUNGEN.md#34-typ-spezifische-parameter)). Sonst kommen als Ursache Speicher-Alterung oder die erfassten Mengen in Frage. ⚠ **In *Auswertungen → ROI* steht dieser Hinweis bewusst nicht**: dort rechnet eedc mit der Messung, sobald es eine gibt — der gepflegte Wert geht in diese Sicht gar nicht ein. Er zählt für die Tages-Vorschau „Speicher voll um", für *Größerer Speicher?* und für die HA-Sensoren.
- **Arbitrage-Analyse** (wenn aktiviert): Netzladung zu günstigem Strom, Entladung bei hohem Preis, Arbitrage-Gewinn
- **Wirkungsverluste (Opportunitätskosten)** — was der Roundtrip-Verlust (Ladung − Entladung) wert gewesen wäre. Bewertet wird er **nach Herkunft der Ladung**: Der Anteil, der aus PV kam, mit der entgangenen Einspeisevergütung, der Anteil aus dem Netz mit deinem Bezugspreis. Deshalb kann derselbe Verlust je nach Ladeverhalten das Vier- bis Fünffache kosten. ⚠ **Der Netz-Anteil ist bei 100 % gedeckelt, und das kann er auch bei sauberen Daten erreichen:** Der Netzladungs-Zähler zählt **brutto**, die Tages-/Monats-Ladung dagegen **netto** — lädt und entlädt dein Speicher in derselben Stunde, heben sich die beiden darin gegeneinander auf. Greift die Grenze, nennt der Formel-Tooltip der Zeile den Grund; die Zahl ist dann eine **Obergrenze**, keine stille Annahme.
- **„Hätte mehr Kapazität geholfen?"** (Block *Wirtschaftlichkeit*) — die Sizing-Frage, beantwortet aus deinen Stundenwerten. Siehe unten.
- **„Größerer Speicher?"** (eigener Block) — die Anschlussfrage *wie viel* und *zu welchem Preis*, mit Schieberegler. Siehe unten.

**Verlauf und Vergleich zeigen dieselbe Rechnung wie die Kennzahlen oben:** Die Vollzyklen je Monat sind entladene Energie ÷ Kapazität und ergeben zusammen die Kachel *Vollzyklen*; Ladung, Entladung und Netzladung je Monat ergeben die Summen, mit denen die Kacheln und die Arbitrage-Analyse rechnen. Ein Monat ohne Entladungswert zeigt „—“ statt 0 kWh und zählt in der Entladung, den Vollzyklen und dem Verlust der Kacheln und der Jahresbilanz nicht mit; hat kein Monat einen Wert, steht dort „—“. Fehlt einem Monat Ladung oder Entladung, rechnen Wirkungsgrad, Verlust, Ersparnis, PV-Anteil und Arbitrage-Gewinn über die Monate, die beide Werte tragen – so wie *Cockpit → Jahr*, *Auswertungen → ROI* und der Home-Assistant-Sensor; die Zyklen je Monat teilen durch die Monate mit Entladungswert. „—“ steht nur, wenn kein Monat beide Werte trägt. Ladung, Entladung und Durchsatz sind dann die Summe der Monate mit Wert; nennt der Daten-Checker den Monat („Entladung an einem Speicher nicht erfasst“, „Monatswert eines Geräts fehlt“), steht an diesen Werten das Zeichen „siehe Daten-Checker“. In der Jahresbilanz steht das Zeichen am Jahr. Dasselbe gilt für einen Monat, für den der Speicher gar keinen Monatswert hat, obwohl die Anlage den Monat ab der Anschaffung führt: er zählt als Monat ohne Ladung und ohne Entladung, der Verlauf zeigt für ihn keinen Balken mit 0, und das Zeichen nennt „Speicher-Ladung fehlt“ für diesen Monat – dieselben Monate, die der Daten-Checker unter „Monatswert eines Geräts fehlt“ nennt. Fehlt einem Monat die Entladung, obwohl er keine Ladung über 0 trägt, nennt ihn kein Befund; dann zählt der Monat nicht mit, und es steht kein Zeichen.

#### Hätte mehr Kapazität geholfen?

Die Auswertung zählt **nicht** einfach, wie viel Strom ins Netz ging, während der Speicher voll war. Diese Zahl steht zwar da — aber ausdrücklich als **Obergrenze**, denn sie überschätzt den Nutzen systematisch: Zusätzliche Kapazität bringt nur dann etwas, wenn der Speicher vor dem nächsten Sonnenaufgang auch **leer läuft**. Tut er das nicht, hätte ein größerer Speicher morgens bloß mehr Restladung — und niemand hätte sie abgenommen.

An einer echten Anlage gemessen: zwölf Junitage, 471 kWh Einspeisung bei vollem Speicher, aber kein einziges Leerlaufen in der Nacht ⇒ **Nutzen 0 kWh**. Im Winter kehrt es sich um: dort läuft der Speicher jede Nacht leer, es kommt nur kaum Überschuss an, den er aufnehmen könnte.

Deshalb zeigt der Block drei Zahlen nebeneinander:

- **Nutzbares Zusatzpotential** — was ein größerer Speicher wirklich zusätzlich durchgesetzt hätte (je Lade-Entlade-Zyklus das Minimum aus Überschuss und nächtlichem Bedarf)
- **Überschuss bei vollem Speicher** — die Obergrenze, nicht der Ertrag
- **Nächte mit leerem Speicher** — die eigentliche Begrenzung

Dazu eine Grafik mit **drei Spuren über dieselbe Monatsachse**:

- **Ladestand über den Monat** — ein Balken je Monat zeigt, wo dein Speicher in **acht von zehn Stunden** stand; die Linie darin ist der typische Wert. Die kurzen Striche am oberen und unteren Rand sind die **Anschläge**: wie oft er voll (≥ 95 %) bzw. leer (≤ 5 %) war. Erst wenn im selben Monat **beide** Striche breit sind, ist mehr Kapazität eine ernsthafte Überlegung — oben angeschlagen heißt „Überschuss ging ins Netz", unten „die Nacht wurde zugekauft".
- **Durchsatz je Monat** — Vollzyklen, also entladene Energie geteilt durch die Kapazität. Ohne sie sieht ein Speicher, der dreimal am Tag durchfährt, aus wie einer, der stillsteht: der Ladestand allein zeigt Zustände, keine Umsätze. Der Wert kann über 100 % der Kapazität liegen, und das ist korrekt.
- **Ladung aus dem Netz** — erscheint nur, wenn es sie gab. Netzladung füllt den Speicher **ohne Sonne**; solche Monate beantworten die Frage nach mehr Kapazität nur eingeschränkt. Der Anteil ist eine **Obergrenze**: innerhalb einer Stunde trennt kein Zähler, was ins Haus und was in den Akku ging.

> **Warum keine Ampelfarben?** Ein voller Speicher ist nicht „gut" und ein leerer nicht „schlecht" — die Aussage entsteht erst aus beidem zusammen. Eine grüne Färbung für „immer voll" würde ausgerechnet den Zustand belohnen, in dem Überschuss verschenkt wird.

> **Mehrere Speicher:** Den Ladestand erfasst eedc für die Anlage als Ganzes. Die Auswertung gilt dann für alle Speicher zusammen, nicht je Gerät — die Sicht weist darauf hin. Gezählt werden dabei nur die **heute laufenden** Speicher: Ein Gerät, das du deaktiviert (Häkchen „Aktiv" entfernt) oder mit Stilllegungsdatum versehen hast, bleibt in der Historie, zählt aber nicht mehr zur Kapazität, mit der hier gerechnet wird.

#### Größerer Speicher? — der Sizing-Regler

Der Block daneben beantwortet die Anschlussfrage: **wie viel** mehr, und lohnt es sich? Du ziehst einen Regler zwischen **50 % und 200 %** deiner heutigen Kapazität; eedc lässt daraufhin deine echten Stundenwerte noch einmal durchlaufen — dieselbe Sonne, derselbe Verbrauch, nur ein anders großer Speicher.

Angezeigt werden:

- **Netto-Nutzen pro Jahr** — gesparter Netzbezug **minus** der Einspeisung, die dafür entfällt. Ein größerer Speicher senkt beides; nur den Bezug zu rechnen wäre eine Überschätzung (an der Referenzanlage 67 € statt 49 €).
- **Netzbezug** — wie viel weniger (oder mehr) aus dem Netz gekommen wäre.
- **Amortisation** — wie lange die Mehrkosten brauchen, bis sie wieder hereinkommen. Zugrunde liegt ein **Richtwert von rund 500 € je kWh** Nachrüstung. **Kennst du deinen Preis, trage ihn im Feld neben dem Regler ein** — die Rechnung nimmt dann deine Zahl. Das lohnt sich: An dieser Zahl hängt die Aussage „das rechnet sich nicht", und wer günstiger nachrüstet, bekam vorher eine deutlich zu lange Amortisationsdauer angezeigt (3,2 kWh für 1.000 € statt der angenommenen 1.600 € — Faktor 1,6). ⚠ Der Wert wird **nicht gespeichert**: Er gehört zu dieser einen Überlegung, nicht zum Gerät. Nach einem Seitenwechsel steht wieder der Richtwert da.
- **Kurve über alle Größen** — flacht sie nach rechts ab, ist dein Speicher bereits groß genug. Die Null-Linie ist deine heutige Kapazität.

**Womit gerechnet wird.** Nicht mit der Kapazität vom Typenschild, sondern mit der, die dein Speicher im Alltag **wirklich bewegt** — eedc leitet sie aus dem Verlauf deines Ladestands ab. ⚠ Das ist **kein Gerätemangel**: Reserven, Ladestrategie, Leistungsgrenzen und Standby gehören dazu. Mit der Zahl vom Typenschild fällt die Rechnung systematisch zu optimistisch aus (an einer echten Anlage: −17,5 % Abweichung beim Netzbezug statt −5,4 %). Lässt sich die Basis nicht ableiten, rechnet eedc mit den gepflegten Parametern **und sagt es**. Grundlage sind dabei nur die **heute laufenden** Speicher — ein stillgelegtes oder deaktiviertes Gerät bleibt in der Historie, zählt aber nicht zur Basis, denn die Frage „lohnt sich ein größerer?" steht auf dem Speicher, der jetzt bei dir steht.

**Und der Block sagt, woran ein Unterschied liegt.** Unter *Wie groß ist Ihr Speicher wirklich?* stehen die gepflegte nutzbare Kapazität und die gemessene nebeneinander, dazu der Ladestands-Bereich, in dem dein Speicher lebt, und an wie vielen Tagen er voll bzw. leer wurde. Daraus folgt die Unterscheidung:

- **Voll geladen, trotzdem weniger Durchsatz** ⇒ **Ladeverluste**. Gegen Ende der Ladung nimmt ein Speicher viel Energie auf, die den Ladestand kaum noch bewegt. Deine gepflegte Zahl ist richtig, die kleinere beschreibt den Durchsatz.
- **Nie voll geladen** ⇒ deine **Ladestrategie**. Dann ist die kleinere Zahl kein Verlust; falls das nicht gewollt ist, prüfe die gepflegte nutzbare Kapazität in den Einstellungen der Komponente.

> **Deine gepflegte Zahl wird nie überschrieben.** Sie trägt eine Absicht — wer bewusst nur bis 80 % lädt, hat das so gewollt. eedc erklärt den Unterschied, statt ihn zu „korrigieren".

> **Was die Simulation nicht kann:** Sie kennt nur das Wetter, das war, und dein Verbrauchsverhalten — und das ist bereits auf deinen jetzigen Speicher eingespielt (Lastverschiebung). Sie ist damit belastbarer als ein generisches Sizing-Tool, weil sie deine Saisonalität trägt, aber sie ist **keine Vorhersage**. Dieser Hinweis steht immer neben der Zahl. Unter etwa **180 Tagen** Historie sagt eedc zusätzlich, dass die Aussage noch nicht trägt — ein halbes Jahr deckt Sommer und Winter ab, und genau dazwischen liegt der Nutzen eines Speichers.

### 3.4 Wärmepumpe

#### Block „Überblick" — das Schaubild mit den Live-Kacheln

Ganz oben steht der Block **„Überblick"**: links ein Bild einer Wärme/Klima-Anlage, darauf **dieselben Kacheln wie im Energiefluss** von *Cockpit → Live* (Symbol, Wert, Modus-Zeile, Name), rechts die Karte **„Auf einen Blick"**. Das Bild zeigt immer alle Gerätearten — welche deine Anlage hat, zeigen die Kacheln ([Wärme & Klima → Schaubild](HANDBUCH_WAERME_KLIMA.md#schaubild)).

- **Nur Werte mit Sensor haben eine Kachel:** Leistung und Modus jedes Geräts, Warmwasser-Temperatur, Strom heute, Innengeräte einer Klimaanlage, dazu die Außentemperatur aus dem Wetterdienst. Was ohne Sensor ist, nennt die Zeile unter dem Bild („Ohne Sensor, deshalb ohne Kachel: …") mit dem Link zu *Einstellungen → Datenquellen*.
- **Vorlauf · Rücklauf und Zusatzheizung** je Gerät: eine Kachel „34,2 → 29,1 °C" (bei fünf und mehr Kacheln in der Reihe ganze Grad, „34 → 29 °C") am Heizkreis nach der Angabe *Vorlauftemperatur* des Geräts — Fußbodenheizung, Heizkörper, ohne Angabe das Hydraulikmodul — und eine Kachel „Zusatzheizung" mit der Leistung des Heizstabs, sobald der Sensor zugeordnet ist. Sie stehen **nicht** in der Zeile „Ohne Sensor …" — viele Geräte liefern sie nicht. Die Warmwasser-Temperatur steht ebenfalls je Gerät.
- **Wärme heute** je Gerät: eine Kachel mit der Wärme des Tages am selben Heizkreis-Objekt wie „Vorlauf · Rücklauf" — sobald ein Wärmemengenzähler zugeordnet ist; auch sie steht nicht in der Zeile „Ohne Sensor …".
- **Technik oben, Räume unten:** oben stehen Außentemperatur, Geräte, Warmwasser, Zusatzheizung und Strom heute, unten Vorlauf · Rücklauf und Wärme heute an Fußbodenheizung oder Heizkörper (ohne diese Angabe oben am Hydraulikmodul) und die Innengeräte einer Klimaanlage. Eine Kachel wechselt die Reihe, wenn ihre Linie sonst eine andere kreuzte. Am Handy gilt das je Reihe (drei oder vier Kacheln je nach Breite), der Rest kommt in eine Gruppe.
- **Zwei Plätze neben dem Haus (Desktop):** wie Netz und Speicher im Energiefluss steht die Gerätekachel der Wärmepumpe links neben dem Technikraum und die Klima-Außeneinheit rechts unter ihrem Objekt — wenn der Platz frei bleibt (keine Linie kreuzt und keine läuft durch ihn); sonst in ihrer Reihe. Ist der rechte Platz belegt, endet die untere Reihe eine Kachel früher. Auf dem Telefon zwei Reihen.
- **Themen im Schaubild:** Hast du unter *Einstellungen → Datenquellen* am Gerät **Themen** angelegt (frei gewählte Entitäten aus Home Assistant oder MQTT-Topics, etwa „Service" oder „Komfort"), steht **je Thema eine Kachel** am Himmel rechts neben der Außentemperatur, ohne Linie — von allen Wärmepumpen der Anlage (bei mehreren nennt der Tooltip „‹Gerät› · ‹Thema›"). Hat ein Thema **einen** Eintrag mit Wert, ist seine Kachel eine gewöhnliche Wert-Kachel: oben die Bezeichnung des Eintrags, darunter groß der Wert (wie „Außen 5,0 °C"). Hat es **mehrere**, steht dort eine **Gruppenkachel** in der Form einer Geräte-Kachel, dreizeilig: groß der Wert des **ersten** Eintrags („locked", immer ganz), darunter seine Bezeichnung („Türen", zu lang endet sie mit „…"), unten „‹Thema› (n)" wie „Wärmepumpen (2)" — ein Klick oder Tipp öffnet unter dem Bild die Liste aller Einträge mit Wert und Stand. **Alle** Einträge stehen außerdem im Tooltip und in der Karte „Themen"; welcher Eintrag der erste ist, stellst du in den Datenquellen mit den Pfeilen ein. Ist die Reihe voll, wandern die Themen **als Erste** nach „Weitere (n)" — dort steht je Thema eine Zeile mit Bezeichnung und Wert des ersten Eintrags, bei einem Thema mit mehreren Einträgen mit „‹Thema› (n)" davor (in der Liste mit Stand). Angezeigt wird, was Home Assistant als Zustand liefert (`locked`, `on`), Zahlen mit Komma, Zeitpunkte als Uhrzeit (an einem anderen Tag in der Kachel kurz „11.12. 09:00", in schmalen Kacheln nur „11.12.", im Tooltip, in der Liste und in der Karte mit Jahr) — eedc rechnet nichts und übersetzt nichts ([Einstellungen §7.11](HANDBUCH_EINSTELLUNGEN.md#711-themen-frei-gewählte-entitäten)).
- **Kacheln aller Geräte, Karte des gewählten:** Hast du mehrere Wärmepumpen, stehen alle im Bild — zwei Geräte derselben Art am selben Bildobjekt als Gruppe „Wärmepumpen (2)" mit der Summe der Leistung; die Karte rechts gehört zum Gerät, das du im Geräte-Selektor gewählt hast.
- **„Auf einen Blick"** besteht aus bis zu vier Karten für das gewählte Gerät:
  - **Gerätekarte:** Name und Modus, die **Leistung jetzt** groß und daneben der Ring **„Eigenverbrauch (Anlage)"** — die Eigenverbrauchsquote der ganzen Anlage inklusive Speicher-Entladung, dieselbe Zahl wie in *Cockpit → Live*, **kein Wert der Wärmepumpe**. Darunter Warmwasser, Zusatzheizung, Vorlauf, Rücklauf, Spreizung (Vorlauf − Rücklauf, nur mit beiden) und Außentemperatur. Fehlen Vorlauf und Rücklauf, sagt eine graue Zeile „Vorlauf und Rücklauf erscheinen hier, sobald zugeordnet". Meldet die Zusatzheizung mehr als 0 W, steht neben dem Modus der gedämpfte Hinweis „Zusatzheizung aktiv".
  - **„Arbeitszahl heute":** die Arbeitszahl des laufenden Tages groß, darunter, womit sie gerechnet ist („23,0 kWh Wärme ÷ 3,3 kWh Strom") und je Funktion die Arbeitszahl („Heizen 7,20 · Warmwasser 5,90", nur mit Zahl); dazu Strom und Wärme heute. Gibt es heute keine Arbeitszahl, heißt die Karte „Heute" und nennt nur Strom und Wärme; der Grund steht im Tooltip der Überschrift.
  - **„Betrieb heute":** wie viele Stunden das Gerät heute geheizt, Warmwasser bereitet, gekühlt, gelüftet oder entfeuchtet hat — aus der Mitschrift des Betriebsmodus-Sensors. Nur Betriebsarten mit Stunden; ein passiv kühlendes Gerät nennt „Kühlen passiv"; stand das Gerät den ganzen Tag, steht dort „Heute kein Betrieb".
  - **„Themen":** je Thema des Geräts eine Zwischenüberschrift und je Eintrag mit Wert eine Zeile; der Tooltip einer Zeile nennt die Entität bzw. das MQTT-Topic und den Stand („lock.carport · Stand 11:27").
  Eine Zeile oder Karte ohne Wert entfällt; Kosten und CO₂ stehen in den Blöcken darunter.
- **Tooltip:** Antippen oder Überfahren einer Kachel nennt Name, Leistung, Modus, heute kWh und die Herkunft („Live-Snapshot", „HA-LTS (Tageszähler)", „Wetterdienst").
- **Am Handy** haben Kacheln und Schrift dieselbe Größe wie im Energiefluss bei gleicher Breite; passt eine Reihe nicht, werden Kacheln gruppiert („Innengeräte (3)", „Weitere (2)"; nach „Weitere" gehen zuerst Außentemperatur, dann Zusatzheizung, dann Vorlauf · Rücklauf) — Antippen öffnet die Liste unter dem Bild. Die Karte steht unter dem Bild.
- Der Block steht auch dann zuoberst, wenn du die Reihenfolge der Blöcke früher geändert hast; danach kannst du ihn wie jeden Block verschieben oder zuklappen.
- **Einzeln parken:** Schaubild, Gerätekarte, „Heute", „Betrieb" und „Themen" sind einzeln parkbar (Rechtsklick bzw. oben lange drücken). Ist das Schaubild geparkt, stehen die offenen Karten nebeneinander in voller Breite (ab Tablet-Breite; mit der Karte „Themen" auf breiten Bildschirmen vier nebeneinander, sonst je zwei); sind alle Karten geparkt, nimmt das Schaubild die volle Breite; ist alles geparkt, was gerade zu sehen ist, verschwindet der Block. *Benannte Grenze:* ein ausgeblendeter Block fragt nichts ab — bekommt „Heute", „Betrieb" oder „Themen" erst später Werte, erscheint die Karte beim nächsten Aufruf der Seite. Wer vor dieser Version „Auf einen Blick" als Ganzes geparkt hatte, findet die Karten geparkt (auch „Themen"); der Chip „Auf einen Blick" auf dem Parkplatz holt alle zurück.
- **Höhe, Fokus und Einbetten:** Auf der Seite ist das Schaubild nie höher als das Fenster (es wird dann schmaler und steht mittig); im Fokus des ganzen Blocks (⤢ im Blockkopf) füllt es die Höhe. Oben rechts im Bild öffnet **⤢** das **Schaubild allein** im Vollbild (ab Tablet-Breite; ESC oder „Zurück" schließt), und **„Link / Einbetten"** liefert die Adresse für eine Karte im Home-Assistant-Dashboard ([§1.5](#15-eine-eedc-anzeige-im-home-assistant-dashboard)): `#/komponenten/waermepumpe?fokus=ueberblick:schaubild`. Das Bild zeigt die Kacheln aller Wärmepumpen der Anlage; bei mehreren hängt „Link / Einbetten" die gewählte als `&geraet=<Nummer>` an ([§1.5](#15-eine-eedc-anzeige-im-home-assistant-dashboard)).

> **Benannte Grenzen.** Solange der Block **aufgeklappt** und der Tab **sichtbar** ist, fragt er die Live-Werte alle **5 Sekunden** ab (Wetter und Tageswerte alle 5 Minuten) — ein zweiter Abfrage-Pfad neben *Cockpit → Live*. Zugeklappt, ganz geparkt oder im Hintergrund fragt er nichts. Der Tooltip nennt die **Entität** des Sensors nicht; welche zugeordnet ist, steht im Block „Einstellungen" und unter *Einstellungen → Datenquellen*. Im **Demo-Modus** stammen die Heute-Werte (Wärme, Arbeitszahl, Betrieb heute, Kachel „Wärme heute") vom echten Tag. **„Betrieb heute"** gibt es nur mit einem Betriebsmodus-Sensor aus Home Assistant und erst ab dem Tag, an dem eedc die Betriebsart mitschreibt; **Leerlauf** zählt nicht getrennt — eine Stunde „Heizen · Leerlauf" zählt als Heizen. Die Kachel **„Wärme heute"** kommt aus den Tageswerten (alle 5 Minuten), nicht aus der Live-Abfrage.

#### Kennzahlen

Kennzahl-Reihenfolge (durchgängig gleich über Cockpit, diesen Reiter und die Auswertungen):

1. **Arbeitszahl** — Wärme ÷ Strom über den gezeigten Zeitraum (orange); in *Cockpit → Jahr* heißt sie **JAZ** (Jahresarbeitszahl)
2. **Wärme** (kWh) — erzeugte Heizwärme + Warmwasser (rot)
3. **Strom** (kWh) — verbrauchter Strom der Wärmepumpe (gelb)
4. **Ersparnis** (€) — gegenüber der Alternative (Gas/Öl) (grün)

Zusätzlich: **Arbeitszahl Heizen / Arbeitszahl Warmwasser getrennt** (Block „Betrieb & getrennte Arbeitszahlen"; nur wenn du Strom je Funktion getrennt misst — sonst steht dort der Grund statt einer Zahl), Saison-/Monatsvergleich (je Monat „Arbeitszahl", über ein Saison-Fenster „Saison-Arbeitszahl"), Detailtabellen mit der Arbeitszahl pro Monat sowie — optional pro Wärmepumpe — die **Kompressor-Starts** (über einen kumulativen Zähler-Sensor). Mit einem Heizstab-Zähler (*Strom Zusatzheizung*) kommt die Kennzahl **Arbeitszahl ohne Zusatzheizung** dazu — gerechnet, mit der Herleitung beim Überfahren — und in der Monatstabelle eine gleichnamige Spalte ([Wärme & Klima, Schritt 6a](HANDBUCH_WAERME_KLIMA.md#schritt-6a--strom-zusatzheizung-optional)).

**Verlauf und Monatstabelle zeigen dieselbe Rechnung wie die Kennzahlen oben:** Strom, Heizung, Warmwasser und Wärme je Monat ergeben zusammen die Kacheln. Misst das Gerät kein Warmwasser für sich, heißt die Fläche „Wärme" und trägt die ganze Wärme — auch bei einem gemeinsamen Wärmezähler für Heizung und Warmwasser. Die erwartete Heizsaison in *Cockpit → Aussicht* entsteht aus denselben Monatswerten.

> **Arbeitszahl, JAZ, COP:** Die **Arbeitszahl** ist Wärme ÷ Strom über den Zeitraum, den die Sicht zeigt — der Name nennt
> diesen Zeitraum. An einem Tag, einem Monat, einem Saison-Fenster („Saison-Arbeitszahl") und über die ganze Laufzeit
> (Komponenten → Wärmepumpe, Aussicht) steht **„Arbeitszahl"**, an der Live-Zahl des laufenden Tages im Überblick
> **„Arbeitszahl heute"**. **JAZ** (Jahresarbeitszahl) steht in den Sichten deiner Wärmepumpe nur an einer Zahl für ein
> Jahr (*Cockpit → Jahr*, PDF-Jahresbericht) und am Planwert der Stammdaten „Jahresarbeitszahl (JAZ)", der ein Jahreswert
> ist; die Community-Reiter nennen den Vergleichswert weiter „JAZ", auch für einen kürzeren Vergleichszeitraum. **COP** und
> **SCOP** sind Werte aus dem Datenblatt — du trägst sie als Eingabefelder ein; eedc misst sie nicht. Der Sensor, den eedc
> an Home Assistant meldet, heißt weiter **„COP Durchschnitt"** (Arbeitszahl über die ganze Laufzeit). *(Bis v4.4.2 stand
> an Monats- und Gesamtzahlen „JAZ" und am Tag „AZ heute".)*

> **Anschaffungsdatum-Filter:** Aggregate (Arbeitszahl, Wärme, Strom, Ersparnis) ignorieren Monatsdaten **vor** dem Anschaffungsdatum. Wechselst du z. B. von der WP-eigenen Strommessung auf einen Shelly-Zähler, bleiben alte Werte historisch erhalten, verfälschen aber die aktuelle Arbeitszahl nicht.

### 3.5 E-Auto

**Überblick (oberster Block, seit der nächsten Version).** Wie bei der Wärmepumpe steht ganz oben der Block „Überblick" —
links das **Schaubild „Fahrzeug"**, rechts „Auf einen Blick" für das gewählte Auto (Handy: untereinander; ist das Schaubild
geparkt, stehen die Karten nebeneinander in voller Breite). **Auf einen Blick: E-Auto, Heute, Betrieb und Themen sind einzeln
parkbar** — wie bei der Wärmepumpe ([§3.4](#34-wärmepumpe), auch die benannte Grenze). Höhe, ⤢ am Schaubild und „Link /
Einbetten" ebenso; die Adresse ist `#/komponenten/e-auto?fokus=ueberblick:schaubild`. Hast du **mehrere Autos**, hängt „Link /
Einbetten" das gewählte als `&geraet=<Nummer>` an, etwa `#/komponenten/e-auto?fokus=ueberblick:schaubild&geraet=31` — die
Dashboard-Karte zeigt dann dieses Auto (ohne die Angabe oder mit einer Nummer, die es nicht mehr gibt, das erste der Liste).

**Schaubild „Fahrzeug".** Ein durchscheinendes Auto an einer Säulen-Wallbox vor dem Haus; daran **dieselben Kacheln wie im
Energiefluss** — für das Auto, das du im Geräte-Selektor gewählt hast (die Szene gehört dem gewählten Gerät; ein anderes Auto
wählst du oben im Selektor, die Kacheln wechseln mit):

- **Laden** an der Säule (Desktop links neben dem Bild): die gemessene Lade- bzw. Entladeleistung des Autos, darunter sein
  Zustand als Chip („Lädt", „Verbunden" …) bzw. „entlädt (V2H)"; ohne zugeordneten Leistungssensor steht nur der Zustand („Lädt DC").
  Der Tooltip nennt „an ‹Wallbox›" (nur wenn eedc die Zuordnung kennt) bzw. „ohne Wallbox".
- **Ladestand** am Akku im Unterboden: „62 %" mit Füllstand, darunter Ziel · Restzeit („90 % · noch 1 h 20 min").
- **Reichweite** am Cockpit („312 km", darunter der Kilometerstand „23.044 km" — „Stand …" nur, wenn es in die Kachel passt;
  ohne Reichweite nur der **Kilometerstand**).
- **Gefahren heute** am Vorderrad („42 km", darunter der Fahrverbrauch „7,8 kWh"; ohne km nur „Fahrverbrauch heute").
- **Standort** an der Terrasse („Zu Hause" / „Unterwegs" — nur die Zone aus Home Assistant).
- Was als Grundbestand fehlt, nennt die Zeile unter dem Bild („Ohne Sensor, deshalb ohne Kachel: Ladestand ‹Auto›");
  Laden, Reichweite, Fahrt und Standort sind Zusatzangaben und stehen dort nicht.

**Themen im Schaubild.** Hast du am Auto unter *Einstellungen → Datenquellen* **Themen** angelegt (frei gewählte Entitäten oder MQTT-Topics, etwa „Fahrzeugzustand“ mit Türen und Reifendruck), steht **je Thema eine Kachel** oben an der Hauswand rechts, ohne Linie. Hat ein Thema **einen** Eintrag mit Wert, ist seine Kachel eine gewöhnliche Wert-Kachel: oben die Bezeichnung des Eintrags, darunter groß der Wert (wie „Außen 5,0 °C"). Hat es **mehrere**, steht dort eine **Gruppenkachel** in der Form einer Geräte-Kachel, dreizeilig: groß der Wert des **ersten** Eintrags („locked", immer ganz), darunter seine Bezeichnung („Türen", zu lang endet sie mit „…"), unten „‹Thema› (n)" wie „Wärmepumpen (2)" — ein Klick oder Tipp öffnet unter dem Bild die Liste aller Einträge mit Wert und Stand. **Alle** Einträge stehen außerdem im Tooltip und in der Karte „Themen"; welcher Eintrag der erste ist, stellst du in den Datenquellen mit den Pfeilen ein. Ist die Reihe voll, wandern die Themen **als Erste** nach „Weitere (n)" — dort steht je Thema eine Zeile mit Bezeichnung und Wert des ersten Eintrags, bei einem Thema mit mehreren Einträgen mit „‹Thema› (n)" davor (in der Liste mit Stand). Angezeigt wird, was Home Assistant als Zustand liefert (`locked`, `on`), Zahlen mit Komma, Zeitpunkte als Uhrzeit (an einem anderen Tag in der Kachel kurz „11.12. 09:00", in schmalen Kacheln nur „11.12.", im Tooltip, in der Liste und in der Karte mit Jahr) — eedc rechnet nichts und übersetzt nichts ([Einstellungen §7.11](HANDBUCH_EINSTELLUNGEN.md#711-themen-frei-gewählte-entitäten)). Die Karte **„Themen"** in „Auf einen Blick" listet alle Einträge des gewählten Geräts; der Tooltip einer Zeile nennt die Entität bzw. das Topic und den Stand („lock.carport · Stand 11:27"). Sie ist wie die anderen Karten einzeln parkbar und entfällt ohne einen einzigen Wert.

„Auf einen Blick" für das gewählte Auto:

- **Gerätekarte:** der **Ladestand groß** mit einer Leiste und der **Zielmarke** („Ziel 80 %"), daneben die **Reichweite**;
  rechts der Ring „Eigenverbrauch (Anlage)" (die Zahl gehört der Anlage, nicht dem Auto). Darunter **Ort** („an ‹Wallbox›",
  nur wenn eedc die Zuordnung kennt, siehe unten), **Standort** („Zu Hause" / „Unterwegs" — nur die Zone aus Home Assistant,
  nie eine Position), **Ladeleistung** (nur mit eigenem Leistungssensor am Auto; bei V2H „Entlädt ins Haus") und
  **Ziel · Restzeit** („90 % · noch 1 h 20 min") und der **Kilometerstand** („23.037 km" — der Stand des zugeordneten
  km-Zählers, siehe unten). Ein **Zustands-Chip** („Lädt", „Verbunden", „Nicht verbunden", „Lädt DC",
  „Fertig", „Fehler") steht **nur, wenn das Auto an keiner Wallbox steht** — an der Wallbox sagt es deren Chip, eine Aussage
  je Fläche. Ein Dienstwagen (Stammdatum) trägt den Chip „Dienstwagen".
- **„Heute":** Ladung heute (nur mit einem Zähler bzw. Leistungssensor, der dem Auto zugeordnet ist, und ohne Wallbox, die die Ladung schon
  zählt — sonst stünde die Wallbox-Energie zweimal da), PV-Ladung heute „(Anlage)" (der PV-Anteil aller Ladungen der Anlage
  aus den Tageswerten), **„Gefahren heute"** (km) und **„Fahrverbrauch heute"** (kWh) — der Zuwachs von km-Zähler bzw.
  Fahrverbrauch-Zähler über die abgeschlossenen Stunden des Tages. Keine Kopfzahl: kWh je 100 km eines einzelnen Tages wären
  Rauschen, die Effizienz steht im Block „Kennzahlen".
- **„Betrieb heute":** wie viele Stunden das Auto heute **geladen** hat („Lädt", „Lädt DC") oder **verbunden** stand, und wie
  lange es **zu Hause** bzw. **unterwegs** war — aus der stündlichen Mitschrift von „Ladezustand (Fahrzeug)" und „Zu Hause".
  Nur Werte mit Stunden; „Nicht verbunden", „Fertig" und „Fehler" sind kein Betrieb. Die Karte fehlt, solange keines der
  beiden Felder mitgeschrieben wird; die Grenzen stehen unter §3.6.
- Fehlt jedes der neuen Felder, sagt die Fußzeile „Zustand, Reichweite und Ziel erscheinen hier, sobald zugeordnet"
  ([Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität)).

> **Welches Auto an welcher Wallbox?** Liefert genau **eine** Wallbox live, ist die Zuordnung eindeutig (das ladende Auto,
> sonst das einzige). Liefern **zwei**, kennt eedc sie nicht — die Karten sagen das („Welches Auto an welcher Wallbox lädt,
> weiß eedc noch nicht") und nennen keinen Ort. eedc schließt nicht aus „Auto verbunden" und „Wallbox verbunden" auf eine
> Verbindung. **Meldet die Steuerung das Fahrzeug** (evcc, openWB — Feld „Fahrzeug am Ladepunkt" an der Wallbox) und trägt
> das Auto dieselbe **„Kennung in der Steuerung"** (Stammdaten, Groß/Klein egal), steht es eindeutig „an ‹Wallbox›", auch
> bei mehreren Wallboxen. Steht an der einzigen Wallbox ein Gast oder ein fremdes Fahrzeug, hat das Auto keinen Ort und
> trägt seinen eigenen Zustands-Chip. Die Kennung selbst erscheint nicht in der Karte, nur in den Einstellungen. **Benannte Grenzen:** ein
> Auto, das nur einen Zustand und keine Zahl meldet, erscheint erst mit einem Zahlwert (Ladestand, Reichweite …). Die Werte der
> Fahrzeug-Integrationen kommen je nach Hersteller alle 10–30 min.

> **Kilometerstand und Fahrt heute — benannte Grenzen.** Der **Kilometerstand** kommt nur vom zugeordneten **km-Zähler**
> (Feld „Gefahrene km", Auto-Integration oder OBD; aus Home Assistant oder per MQTT), nie aus dem von Hand eingetragenen
> Tachostand der Monatsdaten, und ist bis zu 60 s alt. **„Gefahren heute"** und **„Fahrverbrauch heute"** zählen nur
> **abgeschlossene Stunden** (die laufende fehlt) und beginnen mit dem ersten stündlichen Lauf nach der Zuordnung, nicht
> rückwirkend; die erste Stunde eines neuen Zählers zählt 0 (ihr Stand ist ein Tachostand, keine Tagesmenge). Ein Zähler, der
> selten meldet (manche Integrationen stündlich oder nur bei Zündung), zeigt die Fahrt erst, wenn der Stand springt. Meldet
> der Kilometerzähler tage- oder wochenlang nicht und dann wieder, steht die gesamte Strecke der Lücke am Tag der Rückkehr in
> „Gefahren heute" (in der Stunde der nächsten Meldung; wie Home Assistant) — dasselbe gilt für den Fahrverbrauch. Aus Home
> Assistant liest eedc den Zähler über die Zuordnung unter *Einstellungen → Datenquellen*; eine ältere Zuordnung, die nur im
> Sensor-Mapping steht, zählt bis zum erneuten Zuordnen nicht.

- **Gefahrene Kilometer** im Zeitraum
- **Verbrauch** (kWh)
- **Ladequellen-Aufteilung** — PV-Ladung, Netz-Ladung (zu Hause), externe Ladung (unterwegs); unter dem PV-Anteil steht **„davon aus dem Speicher"**, wenn ein Speicherzähler existiert (Strom aus dem Hausakku zählt als eigener Strom, ist aber kein Direktverbrauch aus der PV)
- **Kostenersparnis** gegenüber Benziner/Diesel — auf Basis echter **monatlicher Benzinpreise** aus dem EU Weekly Oil Bulletin (fehlt ein Monatspreis: der am E-Auto eingetragene *Benzinpreis (€/L)*, sonst 1,65 €/L — das Feld ist nicht vorbelegt, ein geleertes Feld bleibt leer). Abgezogen wird der Strom der **ganzen** Ladung: die Netz-Ladung zu ihrem Preis, die PV-Ladung zu dem Preis, mit dem eedc sie schon als Eigenverbrauch gutschreibt — sonst zählte dieselbe Kilowattstunde zweimal. Der PV-Anteil zeigt, woher der Strom kam; er ist kein eigener Geldbetrag
- **V2H-Entladung** (wenn aktiviert)

**Externe Ladung:** Kopf, Verlauf, Tabelle und Jahresvergleich zeigen dieselben Werte — je Monat das Paar (kWh, €) mit den höheren Kosten aus dem, was am Auto erfasst ist, und dem Anteil an einer externen Ladung an der Wallbox-Zeile (Altbestand). Haben beide Seiten dieselben Kosten (etwa extern am Auto **ohne** Kosten erfasst), zählt die größere Menge ([Berechnungen §3.4](BERECHNUNGEN.md#34-e-auto-einsparung)).

In der Monatstabelle steht ein Monat, in dem das Auto nur einen Anteil am Rest der Wallbox bekommt, als eigene Zeile **„aus Wallbox-Rest"** (ohne km) — so ergibt die Tabelle die Kachel „Heimladung". Liegt an „Heim: gesamt" ein Ladezähler je Auto (etwa evccs „Ladevorgänge: Energie [Fzg.]"), steht je Monat **„aus n Ladevorgängen"** dabei, und wie viele davon die Wallbox nicht voll gezählt hat.

> **Fahrzeugart: Elektroauto, Plug-in-Hybrid, Gastfahrzeug.** Im Formular des E-Autos wählst du die **„Fahrzeugart“**
> ([Einstellungen §3.4](HANDBUCH_EINSTELLUNGEN.md#34-typ-spezifische-parameter)). Ein **Plug-in-Hybrid** trägt am Geräte-Selektor das Badge
> „Plug-in-Hybrid“. eedc schätzt bei ihm nichts: es zählen die **„Elektrisch gefahrene km“** (ein zugeordneter Sensor darf
> nur sie zählen, nicht den Kilometerstand des Fahrzeugs). Ein Monat ohne Kilometer-Wert zeigt keine Ersparnis gegen
> Benzin und keinen Verbrauch je 100 km — die Karte nennt die Zahl solcher Monate („2 Monate ohne Kilometer-Wert: keine
> Ersparnis, kein Verbrauch je 100 km.“), der Kostenvergleich sagt „Kein Vergleich mit einem Verbrenner“. Eine eingetragene
> 0 ist ein Wert. Ein **Gastfahrzeug** trägt das Badge „Gastfahrzeug“: es zählt nur die Energie, die Wallbox oder evcc ihm an
> „Heim: gesamt“ zuordnen, ohne Kilometer, Ersparnis, Kosten und Prognose; diese Ladung steht nicht in der Heimladung deiner
> Autos, sondern als **„Gastfahrzeuge“** an der Wallbox ([§3.6](#36-wallbox)).

> **Wo wird die Heimladung erfasst — Wallbox oder E-Auto?** Beides ist möglich, und es zählt nichts doppelt. Die **Wallbox** zählt die **Summe** aller Ladungen an ihr. Trägt ein Auto eine **Zahl je Auto** („Heim: gesamt“ — die Zahl, die Wallbox oder evcc diesem Auto zuordnen — oder gespeicherte Werte in „Heim: PV“/„Heim: Netz“, auch 0), zählt diese — auch neben der Wallbox. „Heim: PV“ und „Heim: Netz“ sind am privaten E-Auto keine Eingabefelder mehr: woher der Strom kam, weiß nur die Ladeseite, den PV-Teil führt die Wallbox („Ladung PV“); eine bestehende Zuordnung zählt weiter, bis du sie löst (der Daten-Checker nennt sie). Als Zahl je Auto zählt ein Sensor der Ladeseite (Zähler je Ladekarte an der Wallbox oder ein Sensor der Lade-Steuerung wie evcc), der die Ladung an der Wallbox dem Auto zurechnet und am Feld „Heim: gesamt" hängt; lädt nur **ein** Auto an der Wallbox, genügt die Wallbox — „Heim: gesamt" bleibt dann auf „Keine". Beginnt die Quelle von „Heim: gesamt" erst im Lauf eines Monats, zählt in diesem Monat die Wallbox bzw. dein Monatsabschluss, ab dem ersten vollen Monat die Zahl je Auto. **Ein neu zugeordneter Zähler zählt ab seinem ersten Wert:** beginnt die Statistik eines Ladezählers der Wallbox in Home Assistant erst nach der Zuordnung, zählt bis dahin weiter, was vorher galt – die Tage davor zeigen die Ladung des E-Autos, am ersten Tag zählt das E-Auto bis zur ersten Stunde der Wallbox (Beispiel: Statistik ab 04:00 – E-Auto 6,0 kWh, Wallbox 26,4 kWh). Ebenso bei „Heim: Netz“ neben „Heim: gesamt“ oder dem Fahrverbrauch und bei „Heim: PV/Netz“ neben dem berechneten PV-Anteil; dort zählt am Tag des ersten Werts noch der bisherige Wert, die neue Quelle ab dem Folgetag (gibt es für „Heim: PV“ keinen berechneten PV-Anteil, zählt es schon ab seiner ersten Stunde). Bis dahin sagt *Cockpit → Tag* „Zähler zugeordnet, aber für diesen Tag liegen keine Zählerstände vor“ – zuzuordnen ist nichts. Der **Rest der Wallbox** geht nach Kilometern an die privaten Autos ohne Zahl je Auto; gibt es keines, steht er als „Nicht zugeordnet“ und zählt nur als Verbrauch. Ein **Dienstwagen** mit Zahl je Auto zählt dienstlich und fehlt im Rest. **Ohne Wallbox** (z. B. Schuko-Lader) erfasst du die Heimladung direkt am E-Auto in „Heim: gesamt“; den PV-Anteil leitet eedc aus dem Tag ab. Ein privates E-Auto, an dem nie ein Heim-Wert stand und dem kein Zähler dafür zugeordnet ist, zeigt die drei Heim-Felder im Monatsabschluss nicht mehr, sobald eine private Wallbox, die in Betrieb ist, Lade-Daten trägt oder einen zugeordneten Zähler hat – seine Heimladung kommt dann von der Wallbox (Dienstwagen und Autos ohne private Wallbox behalten sie). Km, Verbrauch, externe Ladung und V2H stehen immer am E-Auto. Mehr in [Berechnungen §3.4](BERECHNUNGEN.md#34-e-auto-einsparung).

### 3.6 Wallbox

**Überblick (oberster Block, seit der nächsten Version).** Links das **Schaubild „Ladepunkt"**, rechts „Auf einen Blick"
(Handy: untereinander; ist das Schaubild geparkt, stehen die Karten nebeneinander in voller Breite). **Auf einen Blick: Wallbox,
Heute, Betrieb und Themen sind einzeln parkbar** — wie bei der Wärmepumpe ([§3.4](#34-wärmepumpe), auch die benannte Grenze).
Höhe, ⤢ am Schaubild und „Link / Einbetten" ebenso; die Adresse ist `#/komponenten/wallbox?fokus=ueberblick:schaubild`. Hast du
**mehrere Wallboxen**, hängt „Link / Einbetten" die gewählte als `&geraet=<Nummer>` an, etwa
`#/komponenten/wallbox?fokus=ueberblick:schaubild&geraet=31` — die Dashboard-Karte zeigt dann diese Wallbox (ohne die Angabe
oder mit einer Nummer, die es nicht mehr gibt, die erste der Liste).

**Schaubild „Ladepunkt".** Der Blick in die offene Garage: Wandbox an der Rückwand, Zählerkasten an der Hauswand, ein Auto
angesteckt. Die Kacheln gehören der Wallbox, die du im Geräte-Selektor gewählt hast (eine weitere Wallbox wählst du oben im
Selektor, die Kacheln wechseln mit):

- **Wallbox** an der Wandbox (Desktop links neben dem Bild): **genau die Kachel aus dem Energiefluss** — Leistung, darunter
  der Zustands-Chip („Wartet · PV", „Kein Fahrzeug" …) bzw. beim Laden das Auto („ID.4 52 %"), Füllstand wie dort; der
  Tooltip nennt Zustand, Tageswert, die Autos und — falls die Steuerung es meldet — „Gastfahrzeug".
- **Ladung heute** am Zählerkasten („14,7 kWh"), darunter **„PV-Anteil 67 %"** nur, wenn deine Wallbox Ladung **und**
  PV-Ladung misst (derselbe Wert wie die Kopfzahl der Karte „PV-Anteil heute"; eedc teilt nicht selbst).
- **Sitzung** am Stecker („9,8 kWh", darunter die Dauer; ohne Fahrzeug „letzte Sitzung", solange der Sensor den Wert hält).
- **Das Auto** am Autodach: Name, Ladestand mit Füllstand, darunter das Ziel („Ziel 80 %") oder „lädt 7.400 W" (Leistung wie im Energiefluss: unter 10 kW in Watt) — **nur, wenn
  eedc weiß, welches Auto an dieser Wallbox steht** (eine einzige Wallbox, oder die Steuerung meldet es) und das Auto einen
  Ladestand meldet. Bei „weiß eedc noch nicht" und bei einem Gast steht kein Auto im Bild — der Tooltip der Wallbox sagt es.
  Stehen mehrere deiner Autos eindeutig an der Wallbox, steht das zuerst angelegte einzeln, die übrigen in der Gruppe
  „E-Autos (n)".
- Was als Grundbestand fehlt, nennt die Zeile unter dem Bild („Leistung ‹Wallbox›", „Ladung heute ‹Wallbox›"); Sitzung und
  Auto sind Zusatzangaben und stehen dort nicht.

**Themen im Schaubild.** Hast du an der Wallbox unter *Einstellungen → Datenquellen* **Themen** angelegt (frei gewählte Entitäten oder MQTT-Topics, etwa „Ladeplan laut evcc“ mit Planzeit und Restenergie), steht **je Thema eine Kachel** oben an der Hauswand rechts, ohne Linie. Hat ein Thema **einen** Eintrag mit Wert, ist seine Kachel eine gewöhnliche Wert-Kachel: oben die Bezeichnung des Eintrags, darunter groß der Wert (wie „Außen 5,0 °C"). Hat es **mehrere**, steht dort eine **Gruppenkachel** in der Form einer Geräte-Kachel, dreizeilig: groß der Wert des **ersten** Eintrags („locked", immer ganz), darunter seine Bezeichnung („Türen", zu lang endet sie mit „…"), unten „‹Thema› (n)" wie „Wärmepumpen (2)" — ein Klick oder Tipp öffnet unter dem Bild die Liste aller Einträge mit Wert und Stand. **Alle** Einträge stehen außerdem im Tooltip und in der Karte „Themen"; welcher Eintrag der erste ist, stellst du in den Datenquellen mit den Pfeilen ein. Ist die Reihe voll, wandern die Themen **als Erste** nach „Weitere (n)" — dort steht je Thema eine Zeile mit Bezeichnung und Wert des ersten Eintrags, bei einem Thema mit mehreren Einträgen mit „‹Thema› (n)" davor (in der Liste mit Stand). Angezeigt wird, was Home Assistant als Zustand liefert (`locked`, `on`), Zahlen mit Komma, Zeitpunkte als Uhrzeit (an einem anderen Tag in der Kachel kurz „11.12. 09:00", in schmalen Kacheln nur „11.12.", im Tooltip, in der Liste und in der Karte mit Jahr) — eedc rechnet nichts und übersetzt nichts ([Einstellungen §7.11](HANDBUCH_EINSTELLUNGEN.md#711-themen-frei-gewählte-entitäten)). Die Karte **„Themen"** in „Auf einen Blick" listet alle Einträge des gewählten Geräts; der Tooltip einer Zeile nennt die Entität bzw. das Topic und den Stand („lock.carport · Stand 11:27"). Sie ist wie die anderen Karten einzeln parkbar und entfällt ohne einen einzigen Wert.

„Auf einen Blick" für die gewählte Wallbox:

- **Gerätekarte:** Name und **ein Chip** mit dem gemessenen Zustand und dem Lademodus dahinter — „Lädt · PV", „Wartet · PV",
  „Verbunden", „Fertig", „Kein Fahrzeug", „Gesperrt", „Fehler" (der Lademodus nur bei „Lädt"/„Wartet"). Die Farbe des Punkts
  ist die der Funktion (Lädt in der Wallbox-Farbe, Wartet gelb, Fehler rot, sonst grau); die Karte selbst wechselt ihre Farbe
  nie. Darunter die **Ladeleistung groß** (bei Rückspeisung „Abgabe ins Haus"), der Ring „Eigenverbrauch (Anlage)", je Auto eine
  **Fahrzeugzeile** „Smart #1 · 62 % · 312 km · Lädt" mit Ladestand-Leiste und Zielmarke, **Ziel · Restzeit** und eine Fußzeile
  „3 Phasen · 16 A · 9,8 kWh in dieser Sitzung · 2 h 10 min" (jeder Teil nur mit Feld; bei „Kein Fahrzeug" „letzte Sitzung
  12,4 kWh", solange der Sensor den Wert hält). Ist an der Wallbox eine **Adresse der Hersteller-Oberfläche** eingetragen
  (Stammdaten, z. B. evcc), steht der Link „Hersteller-Oberfläche öffnen" darunter — eedc öffnet nur die Seite, es schaltet nichts.
- **„PV-Anteil heute" / „Heute":** misst deine Wallbox die geladene Menge **und** den PV-Anteil davon (ein eigener
  PV-Ladezähler, etwa beim SMA eCharger), steht oben groß der **PV-Anteil heute** („67 %") mit der Herleitung
  („9,8 kWh PV ÷ 14,7 kWh") — beide Zahlen aus den Tageswerten dieser Wallbox, nichts geschätzt. Darunter Ladung heute
  (Tageswert aus dem Zähler, ohne ihn aus der Live-Leistung — derselbe Wert wie im Energiefluss) und PV-Ladung heute „(Anlage)". Fehlt eine der
  beiden Mengen, heißt die Karte „Heute" und hat keine Kopfzahl. Ist der PV-Wert größer als die Ladung (zwei Zähler mit
  unterschiedlicher Auflösung), steht dort 100 %.
  evcc liefert keinen PV-Ladezähler — seinen Solaranteil zeigt eedc nicht. Misst die Wallbox „Heim: PV" und „Heim: Netz"
  getrennt, aber keinen Gesamtzähler, gibt es keinen Tageswert der Wallbox und damit keine Kopfzahl.
- **„Betrieb heute":** wie viele Stunden die Wallbox heute **geladen** hat, **verbunden** war, **gewartet** hat oder **fertig**
  stand („Lädt 3 h 12 min · Verbunden 5 h 42 min · Wartet 30 min") und darunter **„Ladevorgänge heute: n"** — die Wechsel nach „Lädt"
  aus einem anderen bekannten Zustand. Grundlage ist die **stündliche Mitschrift** des Ladezustands (Anteil jeder Stunde je
  Zustand), nicht die Leistung. „Kein Fahrzeug", „Gesperrt" und „Fehler" sind kein Betrieb; war den ganzen Tag kein Fahrzeug
  da, steht „Heute kein Betrieb". Die Farbe des Punkts ist die der Funktion wie am Chip (Lädt in der Wallbox-Farbe, Wartet
  gelb, sonst grau).
- **Zustand nur gemessen:** ohne zugeordneten Ladezustand gibt es keinen Chip — eedc schließt nie aus der Leistung auf „lädt".
  Ohne jedes der neuen Felder sagt die Fußzeile „Zustand, Sitzung und Ladestrom erscheinen hier, sobald zugeordnet"
  ([Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität)).

**Welches Auto hängt dran — die Steuerung meldet es (seit der nächsten Version).** Ordnest du das Feld **„Fahrzeug am
Ladepunkt"** zu (evcc `select.evcc_…_vehicle_name`, openWB „Angeschlossenes Fahrzeug") und trägst am E-Auto die
**„Kennung in der Steuerung"** ein, nennt die Karte genau das gemeldete Auto — auch bei mehreren Wallboxen, mit dem Tooltip
„gemeldet von der Steuerung" und bei einem Dienstwagen als „Dienstwagen ‹Name›". Daneben gibt es zwei weitere Zeilen:

- **„Gastfahrzeug lädt" / „Gastfahrzeug verbunden"** — die Steuerung meldet **kein** Fahrzeug (evcc `null`), während eines
  verbunden ist, wartet, lädt oder fertig ist. Kein Auto deiner Anlage steht dann an dieser Wallbox; die Monatsrechnung ändert
  sich dadurch nicht (die Ladung bleibt Verbrauch der Wallbox ohne Ersparnis, wie bisher).
- **„Fahrzeug der Steuerung unbekannt"** — die Steuerung meldet einen Namen, den keines deiner Autos als Kennung trägt. Die
  Fußzeile sagt „Kennung am E-Auto eintragen — Daten-Checker"; der Daten-Checker nennt den gemeldeten Namen.

Die übrigen Autos verteilen sich auf die Wallboxen **ohne** solche Meldung: bleibt genau eine, steht dort „eindeutig" ihr
Auto; bleiben mehrere, sagt die Karte wie bisher „weiß eedc noch nicht". **Benannte Grenzen:** einen Gast erkennt eedc nur
mit einer Steuerung, die Fahrzeuge erkennt (evcc, openWB) — go-eCharger, SMA und Easee melden keinen Namen, dann gibt es
weder Gast noch Hinweis; ein **leerer `input_text`** in Home Assistant ist von „nicht verfügbar" nicht zu unterscheiden und
gilt nicht als Gast (evcc liefert das Wort `null`); eine falsch gepflegte Kennung zeigt „unbekannt", nie ein anderes Auto.

Derselbe Chip steht in *Cockpit → Live* an der Wallbox-Kachel, wenn sie **nicht** lädt („Wartet · PV", „Verbunden", gedämpft bei
„Kein Fahrzeug" und „Fertig"); lädt sie, zeigt die Kachel wie bisher ihr Auto, und der Tooltip nennt „Zustand: Lädt · PV".
**Benannte Grenzen:** Zustand und Lademodus sind bis zu 60 s alt (derselbe Takt wie der Modus einer Wärmepumpe); Zustand und
Sitzung erscheinen nur an einer Wallbox mit Leistungssensor; Lademodus und Ziel sind Angaben der Steuerung — eedc zeigt sie
und bewertet sie nicht; der Solaranteil, den evcc je Sitzung rechnet, ist kein eedc-PV-Anteil und erscheint nicht.

**Benannte Grenzen der Schaubilder „Ladepunkt" und „Fahrzeug".** Die Bilder zeigen je **ein** Gerät — weitere Wallboxen
oder Autos erreichst du über den Selektor, nicht im Bild. Ein Auto an mehreren live liefernden Wallboxen ohne Meldung der
Steuerung steht in keinem Bild (Satz im Tooltip der Wallbox); ein Gast ebenso nicht. „An ‹Wallbox›" steht nur bei eindeutiger
Zuordnung. Der PV-Anteil steht nur gemessen; die PV-Ladung der Anlage steht nur in der Karte. Lade- und Entladeleistung am
Auto gibt es nur mit einem Leistungssensor, der dem Auto zugeordnet ist. Die Reichweite aus evcc kommt vom Ladepunkt, also nur, solange das
Auto dort steht; der Standort ist nur die Zone aus Home Assistant. Die Kacheln sind halbdurchsichtig und dürfen Stoßstange
und Kabel überdecken.

**Benannte Grenzen „Betrieb heute" (Wallbox und E-Auto).** Die Mitschrift beginnt **mit der Zuordnung** und ist nicht
rückwirkend (Home Assistant führt für Zustände keine Langzeitstatistik); geschrieben wird nur eine **abgeschlossene** Stunde.
Über MQTT zählt eedc in 5-Minuten-Fenstern mit der Halteregel „ein Zustand gilt bis zur nächsten Meldung"; fällt der Broker
aus, bleibt die Stunde leer, und nach einem Neustart zählt sie erst ab der nächsten Meldung (ein leerer retained Payload
löscht die Nachricht am Broker). Der erste Wert nach einem Neustart ist **kein** Ladevorgang. Ein Wert, den eedc nicht kennt (etwa eine andere
Zone als „zu Hause“/„unterwegs“ beim Auto, ein fremder Status der Wallbox), zählt zu **keinem** Wert — die Summe der Stunden
kann deshalb unter der Tageslänge liegen. Für evcc über Home Assistant
(drei Binär-Sensoren, „Option A") verschränkt eedc die drei Verläufe zu einem Ladezustand — ohne „lädt" bzw. „freigegeben"
nur „Verbunden"/„Kein Fahrzeug"; ein zugeordneter Ladezustand geht immer vor. Welches Fahrzeug oder ob ein Gast geladen hat,
wird je Stunde **nicht** mitgeschrieben. Die Tageswerte haben keinen Demo-Schalter: im Demo-Modus zeigt die Karte den echten
Tag (meist also keine Karte). Mehr in [Berechnungen → Stunden je Zustand](BERECHNUNGEN.md#stunden-je-zustand).

- **Geladene Energie** (kWh) — die **Messung dieser Wallbox**, also alles, was an ihr geladen wurde (auch Gäste und Dienstwagen)
- **Ladevorgänge** (Anzahl)
- **Durchschnittliche Lademenge**
- **PV-Anteil** der Ladungen

**Ersparnis und Amortisation** rechnen dagegen nur mit der **privaten** Heimladung — Gast und Dienstwagen sind keine Ersparnis. Was davon keinem eigenen Auto gehört, zeigt die Karte unter **„Weitere Ladung an der Wallbox“**: **„Nicht zugeordnet“** (die Wallbox hat mehr geladen, als ihren Autos zugeordnet ist – Verbrauch, keine Ersparnis) und **„Gastfahrzeuge“** (die Zahl, die die Ladeseite den E-Autos mit der Fahrzeugart „Gastfahrzeug“ zuordnet), je mit PV- und Netz-Teil, nur mit einem Wert über 0. Hast du **mehrere Wallboxen**, zeigt jede Karte ihre eigene Messung; Kosten, Ersparnis und Amortisation einer Karte sind ihr Anteil nach dieser Messung, gerechnet gegen ihre eigenen Anschaffungskosten. Die Karte einer **dienstlichen** Wallbox trägt keine private Ersparnis und sagt das dazu; ihre Ladekosten stehen im Cockpit.

**Wallbox auf „Keine“.** Stellst du das Ladungs-Feld der Wallbox unter *Einstellungen → Datenquellen* mit „Bisherige Werte
bleiben“ auf „Keine“ und ist an „Heim: gesamt“ deines E-Autos ein Ladezähler zugeordnet, zählt ab dem Wechsel dieser Zähler die Heimladung:
bis zum Wechsel zeigen Tag, Monat und Jahr die Werte der Wallbox, danach die des E-Autos; die Wallbox selbst zählt ab dann 0.
Den PV-Anteil der Ladung rechnet eedc dann aus den Stunden, in denen der Zähler des E-Autos zählt — meldet er die Ladung einer
Sitzung gesammelt in einer Stunde, kann sich der Anteil deutlich ändern (gemessen an einer Anlage: November 54 % → 80 %). Hast
du zwei Wallboxen und stellst eine auf „Keine“, zählt die andere weiter; das E-Auto springt dann nicht ein. Diese Lage nennt
der Daten-Checker nicht eigens. Im **Monat des Wechsels** zeigt *Cockpit → Monat* die Summe der Tage (auch der PV-Anteil ist
der der Tage); die Ladevorgänge dieses Monats stehen als „n Ladevorgänge“, ohne Aufteilung aus den Ladeblöcken.

### 3.6a Grenzen der E-Mobilität

eedc rechnet mit dem, was die Ladeseite zählt — Wallbox, Ladekarte, evcc. Ein E-Auto kann nicht wissen, ob sein Strom aus
der PV-Anlage oder aus dem Netz kam; deshalb kommt die Heimladung von der Wallbox, und „Heim: gesamt“ am E-Auto trägt die
Zahl, die Wallbox oder evcc diesem Auto zuordnen. Was eedc daraus nicht lösen kann:

- **Gastfahrzeug ohne Zahl.** Ohne Zähler je Ladekarte an der Wallbox oder Fahrzeug-Zähler aus evcc an „Heim: gesamt“ des
  Gastfahrzeugs zählt die ganze Wallbox für deine eigenen Autos — die Ladung des Gasts auch. Der Daten-Checker nennt das
  als „Gastfahrzeug ohne Zahl an «Heim: gesamt»“. Getrennt führen lassen sich Gäste nur mit einer Zahl je Auto.
- **Eine 0 ist ein Wert.** Meldet die Ladeseite für ein Auto 0, bekommt es nichts vom Rest der Wallbox; die Ladung steht in
  der Karte „Weitere Ladung an der Wallbox“ unter „Nicht zugeordnet“.
- **evcc: Ladung ohne Ladevorgang.** Kommt die Menge vom Zähler der Wallbox und der PV-Teil aus evcc, zählt eine Ladung, die
  evcc nicht als Ladevorgang erfasst hat, ganz als Netzstrom. Netzladung und PV-Anteil weichen dann von evcc ab.
- **evcc: PV je Stunde.** evcc meldet den PV-Teil erst am Ende eines Ladevorgangs. In *Cockpit → Tag* kann deshalb eine
  Stunde PV-Ladung ohne Ladung zeigen; der Monat stimmt.
- **evcc: Monatswechsel.** Fehlt der Fahrzeug-Zähler aus evcc über den Monatswechsel in Home Assistant, kann ein Ladevorgang
  vom Monatsende im Folgemonat stehen. Ob eedc ihn dann dem richtigen Monat zuordnet, ist nicht geprüft.
- **evcc rechnet anders.** evcc bewertet PV-Strom zur Einspeisevergütung und vergleicht mit dem Laden aus dem Netz; eedc
  vergleicht mit einem Verbrenner und bewertet PV-Strom zu dem Preis, den er im Eigenverbrauch spart. Ersparnis und CO₂ aus
  eedc und evcc lassen sich deshalb nicht vergleichen.
- **Berechneter PV-Anteil.** Hat die Ladeseite keinen PV-Wert, berechnet eedc den PV-Anteil aus den Stunden der Anlage. An
  einer Anlage lag er im Mittel 2,5 Prozentpunkte über dem Wert von evcc, je Monat 0 bis 5,4.
- **PV-Anteil: 0 gegen „kein Wert“.** Eine eingetragene 0 an „Ladung PV“ zeigt 0 %. Ein Monat ohne PV-Wert — weder
  eingetragen noch berechnet — zählt über mehrere Monate nicht mit; hat kein Monat einen Wert, steht „—“ und der
  Home-Assistant-Sensor „PV-Anteil Ladung“ ist nicht verfügbar.
- **Eine 0 aus Home Assistant an „Ladung PV“ ist 0.** Liefert Home Assistant für „Ladung PV“ im Monat 0, übernimmt eedc
  sie wie jeden Wert — im Monatsabschluss als Vorschlag „0 — kein Zuwachs“, im Statistik-Import und mit „Aus HA laden“
  ([Einstellungen §6.4](HANDBUCH_EINSTELLUNGEN.md#64-statistik-import)). Stand der PV-Zähler der Wallbox, obwohl sie mit
  Sonnenstrom geladen hat, zeigt eedc deshalb 0 % statt des berechneten Anteils — so, wie Home Assistant den Zähler führt.
  Das ist ein Fehler an der Quelle: prüfe den Sensor in Home Assistant und trag im Monatsabschluss den richtigen Wert ein.
- **Kilometer.** evcc kennt den Kilometerstand je Ladevorgang, aber keine gefahrenen Kilometer. Die Kilometer kommen aus einem
  Sensor des Fahrzeugs oder von Hand.
- **Plug-in-Hybrid.** eedc prüft nicht, ob dein Kilometer-Sensor nur die elektrisch gefahrenen Kilometer zählt, und erkennt
  keinen Hybrid, der mit der Fahrzeugart „Elektroauto“ angelegt ist. Wähle „Plug-in-Hybrid“ und ordne „Elektrisch gefahrene
  km“ nur einen Sensor zu, der elektrische Kilometer zählt.
- **Home-Assistant-Sensor „Ersparnis vs Benzin“.** Ihn gibt es erst mit Kilometern über 0. Hat ein Auto geladen, ist aber
  nicht gefahren, zeigt *Komponenten → E-Auto* eine negative Ersparnis (die Stromkosten), Home Assistant keinen Wert.
- **Community „Ladung je 100 km“.** Das ist die geladene Energie je 100 km mit Ladeverlusten, nicht der Fahrverbrauch aus der
  Batterie. Die Community-Werte sind so gut wie die Eingaben der Anlagen ([§5.2](#52-die-community-reiter)).

### 3.7 Balkonkraftwerk

- **Erzeugung** (kWh)
- **Eigenverbrauch** (kWh) — der Anteil des Balkonkraftwerks an der Bilanz am Hauszähler: Liefert es 10 % der Erzeugung hinter dem Zähler, trägt es 10 % des Eigenverbrauchs. Einen eingetragenen Eigenverbrauch nimmt eedc nur in einem Monat ohne Erzeugung. Ohne Zählerzeile im Monat (kein Einspeise-/Bezugszähler) ist er nicht ableitbar und steht im Verlauf als „—"
- **Einspeisung** (kWh, = Erzeugung − Eigenverbrauch, in der Regel unvergütet)
- optional: gekoppelte Speicher-Nutzung (Ladung/Entladung)

**Verlauf und Vergleich zeigen dieselbe Rechnung wie die Kennzahlen oben:** Die Monate im Diagramm und in der Tabelle ergeben zusammen die Erzeugung und den Eigenverbrauch der Kacheln, und die Eigenverbrauchsquote im Jahresvergleich entsteht aus denselben Monatswerten. Auch die **Einspeisung** der Kachel ist die Summe der Monate, und die **Eigenverbrauchsquote** zählt nur Monate, in denen eedc den Eigenverbrauch ableiten kann — ein Monat ohne Zählerdaten der Anlage ist „nicht bewertbar" und geht weder als Einspeisung noch in den Nenner der Quote ein.

**Dieselbe Ersparnis im T-Konto:** *Cockpit → Monat → T-Konto*, Zeile „Balkon — Eigenverbrauch-Ersparnis", rechnet mit demselben Anteil am Eigenverbrauch wie dieser Reiter — nicht mit der ganzen Erzeugung — und beide mit dem Preis der Eigenverbrauchs-Ersparnis des Monats (bei dynamischem Tarif der Ø der Stunden, in denen du selbst verbraucht hast). Trägt ein Balkonkraftwerk PV-Module als Kinder, tragen die Kinder die Erzeugung, und die Balkon-Zeile entfällt.

**Ohne eigenen Zähler ist die Erzeugung geschätzt:** Hat das Balkonkraftwerk keinen eigenen Erzeugungs-Sensor, zeigt der Reiter seinen Anteil am PV-Gesamtzähler der Anlage nach kWp — dieselbe Zahl wie das Cockpit — und kennzeichnet ihn als **„geschätzt (kWp-Anteil)"**. Hängen PV-Module an dem Balkonkraftwerk, steht seine Erzeugung bei diesen Modulen; der Reiter nennt dann 0 und sagt das dazu.

### 3.8 Sonstiges

Für sonstige **Erzeuger** — ein BHKW, ein Windrad, eine kleine Wasserkraftanlage — und sonstige **Verbraucher** mit komponentenspezifischen Kennzahlen.

**Bei einem Verbraucher zeigen Verlauf und Vergleich dieselbe Rechnung wie die Kennzahlen oben:** Der Verlauf stapelt je Monat den Bezug aus PV und aus dem Netz; was sich nicht danach aufteilen lässt — etwa weil das Gerät nur einen Verbrauchszähler hat —, steht als Balken „nicht aufgeteilt" darüber. Zusammen ergeben die Monate den Verbrauch der Kachel.

**Energetisch zählt ein sonstiger Erzeuger voll mit:** Er speist hinter deinen Hauszähler, und der misst die Summe aller Erzeuger dahinter. Seine Kilowattstunden stehen deshalb in Eigenverbrauch, Autarkie und Eigenverbrauchsquote.

**Finanziell bewertet eedc ihn nicht selbst — du sagst seinen Ertrag an.** Am Gerät gibt es dafür das Feld **„Ertrag/Jahr (€)"**, daneben die Betriebskosten; beides fließt in ROI und Amortisation. Solange du nichts einträgst, steht in *Auswertungen → ROI* **„—"** mit dem Symbol «siehe Daten-Checker» statt einer Null. ⚑ Der Grund ist nicht, dass eedc zu wenig über dein Gerät wüsste, sondern dass es sonst **zweimal** zählen würde: der Ertrag, den du angibst, und eine zusätzlich gerechnete Eigenverbrauchs-Ersparnis wären derselbe Nutzen. Deshalb gibt es genau **eine** Stelle dafür.

⚠ **Sichtbar wird das an der Eigenverbrauchs-Ersparnis:** Sobald ein sonstiger Erzeuger mitliefert, heißt sie im T-Konto **„PV-Eigenverbrauch-Ersparnis"**, und der Tooltip sagt dazu, dass sein Eigenverbrauch **darin enthalten** ist — deshalb bekommt das Gerät daneben keine zweite Zeile. Die beiden Zahlen lassen sich dann bewusst nicht ineinander umrechnen (der Betrag ist um die Anteile von Speicher und Balkonkraftwerk gekürzt, die eigene Zeilen haben), und eedc zeigt deshalb auch keine Multiplikation an, die nicht aufginge.

> ### Abgabe an Dritte — der dritte Weg (seit 05.09.2026)
>
> **Gibst du Strom an andere ab** — Mieterstrom, Allgemeinstrom, ein Nachbarhaus —, dann kennt eedc dafür jetzt einen eigenen Weg. Hinter deinem Hausanschluss wird eine Kilowattstunde auf **drei** Arten los: Du verbrauchst sie selbst, du speist sie ins Netz ein, oder du gibst sie an Dritte ab. Für den dritten Weg gibt es unter *Sonstiges* die Kategorie **„Abgabe an Dritte"** mit dem Feld **„Abgabe (kWh)"** — das ist der **Zähler an der Übergabestelle**, kumulativ oder als Tagessensor. eedc zieht diese Menge vom Eigenverbrauch ab; sie zählt weder als Eigenverbrauch noch als Netz-Einspeisung. Autarkie, Eigenverbrauchsquote, Eigenverbrauchs-Ersparnis und CO₂ folgen daraus — und die Zeile **„Abgabe an Dritte"** steht in Cockpit → Monat/Jahr, im Cockpit-Block *Sonstiges – Abgabe an Dritte* und in den Berichten. Der **Erlös** bleibt dein Feld **„Erlös (€)"**; die Abrechnung an die Abnehmer ist nicht Sache von eedc.
>
> ⚑ **Hattest du das Gerät bisher als *Erzeuger* angelegt** (mit Einspeise-Zähler und Erlös), stellst du die Kategorie um und ordnest den Zähler als „Abgabe" zu — eedc verschiebt nichts von allein. Der Daten-Checker weist auf Erzeuger hin, die so aussehen.
>
> **Unter *Komponenten → Sonstiges*** zeigt ein Abgabe-Gerät drei Kennzahlen: **Abgabe** (kWh über den Gesamtzeitraum), **Erlös** (die Summe deiner gepflegten Erlöse — ohne gepflegten Erlös steht dort „nicht bewertet") und **Monate** (Monate mit Abgabe). Der Verlauf zeigt die Abgabe je Monat, der Vergleich ihre Jahressummen, die Wirtschaftlichkeit den Posten *„Erlös aus der Abgabe"*. Eine Ersparnis- oder CO₂-Kachel gibt es bewusst nicht: abgegebener Strom ist kein Eigenverbrauch. Im **Monatsabschluss** hat ein Abgabe-Gerät die Felder **„Abgabe (kWh)"** und **„Erlös (€)"**; ein zugeordneter Sensor füllt die Abgabe vor.
>
> ⚠ **Monate vor der Umstellung** tragen ihren Wert noch im Feld *Erzeugung* — eedc liest ihn für ein Abgabe-Gerät nicht, Verlauf und Bilanz zeigen dort 0. Nachtragen: unter *Einstellungen → Daten → Monatsdaten* den Monat öffnen und den Wert ins Feld **„Abgabe (kWh)"** eintragen. Der **Daten-Checker** nennt dir diese Monate und bietet an der Meldung **„Wert entfernen"** an — damit verschwindet der alte Wert aus dem Feld *Erzeugung*, nachdem du ihn umgetragen hast. eedc löscht und verschiebt nichts von allein.
>
> ### ⛔ Was eedc bei Abgabe an Dritte weiterhin nicht kann
>
> **Ohne Zähler an der Übergabestelle gibt es keine Abgabe** — eedc schätzt keinen Anteil. Versorgt dieselbe Anlage dein Haus und die Abnehmer, ohne dass die Übergabe gemessen wird, bleibt es bei der bisherigen Grenze: Was du abgegeben hast, erscheint dann als dein Eigenverbrauch, und welcher Anteil überhaupt wo zählt, entscheidet dein Messkonzept, nicht eedc. Eine zweite Anlage ist nur dann der richtige Weg, wenn der Erzeuger einen wirklich getrennten Zählpunkt hat und deinen Haushalt gar nicht versorgt.

> **Was „nicht bewertet" heißt und was nicht.** Nicht bewertet wird das **Gerät**: keine eigene Ertrags-Zeile, keine Wirtschaftlichkeit, kein CO₂-Urteil — dafür gibt es *„Ertrag/Jahr"*. Sein **Strom** dagegen zählt in der Bilanz deiner **Anlage** voll mit, und zwar auf beiden Seiten: als Menge (Eigenverbrauch, Autarkie, EV-Quote) **und** als Geld (Eigenverbrauchs-Ersparnis, Einspeise-Erlös). Das ist kein Widerspruch — die Kilowattstunde hat Netzbezug ersetzt oder wurde vergütet, unabhängig davon, ob eedc beurteilen kann, ob sich das Gerät gelohnt hat.

> **Ein Erzeuger mit eigenem Vergütungssatz** — etwa eine Erweiterung mit einem neuen EEG-Satz — trägt sein Geld über das Feld **„Einspeise-Erlös (€)"** bei *Sonstiges/Erzeuger* (siehe [Einstellungen](HANDBUCH_EINSTELLUNGEN.md#3-komponenten)). Dieser Betrag steht so im T-Konto, wie du ihn gepflegt hast; eedc rechnet ihn **nicht** nach, denn der Satz deiner Anlage ist ein anderer. Ohne gepflegten Betrag erscheint keine eigene Zeile — die eingespeisten Kilowattstunden sind dann bereits im Einspeise-Erlös der Anlage bewertet.

> ⚠ **Bei *Abgabe an Dritte* gilt der Absatz oben NICHT.** Was du abgibst, ist weder dein Eigenverbrauch noch deine Netz-Einspeisung — die abgegebenen Kilowattstunden tragen deshalb **in keiner** der beiden Geld-Größen etwas bei. Ihr Geld ist allein dein Feld **„Erlös (€)"** am Gerät. Pflegst du es nicht, bleibt der Strom ohne Bewertung, und die ROI-Zeile des Geräts sagt „nicht bewertet" — dafür gibt es ersatzweise „Ertrag/Jahr".
>
> **Im T-Konto heißt die Zeile so wie in der Bilanz:** *„{Gerät} — Abgabe an Dritte"*, nicht „Einspeisung". Das ist Absicht — du sollst dieselbe Sache nicht unter zwei Namen suchen müssen. Bei einem *Sonstiges/Erzeuger* steht dort weiterhin „— Einspeisung", denn der speist tatsächlich ins Netz.

⚑ **CO₂** bleibt beim sonstigen Erzeuger ebenfalls ohne Bewertung: Ein Verbrenner emittiert, statt einzusparen, und für eine Anlage ohne Brennstoff fehlt der belastbare Vergleichswert.

**Verbrauchszähler** (Gas, Wasser, Heizöl …) sind die dritte Art unter *Sonstiges*. Sie zeigen den aktuellen **Zählerstand**, den Stand zu Beginn der Aufzeichnung und den Verbrauch je Monat — und sonst nichts: Wirtschaftlichkeit steht dort ausdrücklich auf **„nicht bewertet"**, weil Gas- und Wasserkosten Haushaltskosten sind und nicht in die Rechnung der PV-Anlage gehören. Wo du sie außerdem findest:

| Sicht | Was dort steht |
| --- | --- |
| *Cockpit → Live*, Block **Auf einen Blick** | Aktueller Stand + Veränderung heute |
| *Cockpit → Tag / Monat / Jahr*, Block **Zählerstände** | Stand am Anfang und Ende des Zeitraums, die Differenz, der Verlauf |
| *Komponenten → Sonstiges* | Stand und Verbrauch über den Gesamtzeitraum, Verbrauch je Monat |
| *Auswertungen → Tabelle* | **Eine Spalte je Zähler** — im Spalten-Wähler unter „Zählerstände", nicht vorausgewählt |

> Die Spalten-Fußzeile bleibt bei Zählerständen **leer**, und das ist Absicht: Ein Zählerstand ist eine Bestandsgröße und summiert sich über nichts. Zwei Gaszähler mit 12.345 und 8.900 ergeben nicht 21.245. Was sich addieren lässt, ist die Differenz — und die steht ohnehin schon in jeder Zeile.

---

## 4. Auswertungen — die Wie-Achse

Die **Auswertungen** bündeln die auswertenden Gesamtsichten quer über die Zeit. Über Sub-Reiter erreichst du:

**Finanzen · ROI · Prognose · CO₂ · Tabelle**

Beim Öffnen landest du auf **Finanzen**.

### 4.1 Finanzen

Die Finanz-Sicht ist der Ort für **Erlöse, Einsparungen, Kosten und die Amortisation** — hierher ist auch der monatliche **Finanz-Abschluss** (T-Konto) aus dem alten Monatsbericht gezogen, jetzt zeitraum-fähig, sowie die frühere Finanz-Prognose.

- **Einspeiseerlös** = **vergütete** Einspeisung × Einspeisevergütung. Bei Anlagen mit aktivem §51-Schalter sind die in Negativpreis-Stunden eingespeisten kWh **abgezogen** — auch im Kennwert und in der Werte-Tabelle, nicht nur im T-Konto darunter (bis v4.0.0 stand derselbe Erlös mit zwei Zahlen auf einer Seite).
- **Eingesparte Stromkosten** = Eigenverbrauch × Bezugspreis — über **alle** Erzeuger hinter deinem Hauszähler: PV, Balkonkraftwerk und ein Erzeuger unter „Sonstiges" (BHKW, Windrad, Wasserkraft). Was er selbst verbraucht, hat Netzbezug ersetzt und steht deshalb in derselben Zahl wie die Kilowattstunden daneben — Menge und Betrag passen zusammen. ⚑ **Bewertet wird trotzdem nicht das Gerät:** Die Wirtschaftlichkeit eines sonstigen Erzeugers steht weiterhin auf „nicht bewertet", und sein Ertrag wird am Gerät als *„Ertrag/Jahr"* gepflegt (siehe [§3.8](#38-sonstiges)). eedc kennt seinen Brennstoff nicht und trifft über ihn kein Urteil.
- **USt auf Eigenverbrauch** — nur bei **Regelbesteuerung** (Stammdaten). Sie ist im „Netto-Ertrag (PV)" bereits **abgezogen** und in der Werte-Tabelle über den Spalten-Wähler als eigene Spalte einblendbar. Als Jahresgröße (Selbstkosten je kWh aus Investitionssumme und Jahresertrag) hat sie **kein Tages-Pendant** — die Summe der Tageszeilen ergibt beim Netto-Ertrag dann nicht exakt den Monatswert.
- **Sonstige Positionen** — frei erfassbare Kosten und Erlöse je Monat (Reparaturen, Wartung, sonstige Erträge); sie fließen als eigene T-Konto-Zeilen in die Summen ein
- **Grund- und Zählergebühren** — separat ausgewiesen
- **Netto-Einsparung** = Erlöse + Einsparungen − Kosten

> **Eine Ergebnis-Leiter, wortgleich in KPI, Charts, Ø-Karte, CSV und Werte-Tabelle:**
> **„Netto-Ertrag (PV)"** = Einspeiseerlös + Eigenverbrauchs-Ersparnis (+ Balkonkraftwerk-Rest, + Erlös eines Geräts mit
> eigenem Satz, + Sonstige Erträge − Sonderkosten), bei Regelbesteuerung abzüglich der USt auf den Eigenverbrauch —
> **ohne** Netzbezug-Kosten und **ohne** Wärmepumpe/E-Mobilität. **„Gewinn/Verlust (Haushalt)"** ist die Ergebniszeile
> des T-Kontos: das **Monats- bzw. Jahresergebnis** in Kontenform (zusätzlich Wärmepumpen-/E-Mobilitäts-Ersparnis,
> abzüglich Stromrechnung und Betriebskosten). Die Leiter steht in [§2.3](#23-monat) und im
> [Glossar](GLOSSAR.md#strompreise--tarife); jede Zeile trägt ihre Herleitung im Tooltip. Überall dieselbe Zahl: auch
> die Werte-Tabelle (*Auswertungen → Tabelle*) und *Auswertungen → Finanzen* zeigen den Netto-Ertrag **mit** den
> Sonstigen Positionen (seit Oktober 2026; vorher fehlten sie in der Tabelle, und die Finanz-Sicht rechnete sie selbst
> dazu). Sonstige Erträge und Sonderkosten stehen daneben als eigene Posten — als Bestandteil, nicht als Zuschlag.
- **T-Konto** — Erlöse und Einsparungen den Kosten gegenübergestellt, mit Vorjahresvergleich (Δ). Auf Mobilgeräten als 2-Spalten-Layout (Label | Wert + Vorjahr + Δ).
- **Amortisations-Fortschritt** — wie viel % der Investition bereits zurückgeflossen sind (kumuliert, nicht der ROI pro Jahr)

> **Monate ohne Wert.** Hat ein Kennwert (Einspeiseerlös, EV-Ersparnis, Netzbezug-Kosten, Netto-Ertrag (PV)) in keinem Monat des Zeitraums einen Wert, zeigt er „—" statt 0 €. Fehlt er nur in einem Teil der Monate, zählt der Kennwert die Monate mit Wert, und vor der Unterzeile steht **„unvollständig"**; die Durchschnitte je Monat teilen dann durch die Monate mit Wert, nicht durch alle, und tragen ebenfalls „unvollständig". Eine 0 ist ein Wert. Der Durchschnitt der Sonderkosten teilt weiter durch alle Monate: ein Monat ohne Eintrag hat keine Sonderkosten. Im Diagramm **„Kumulierter Netto-Ertrag (PV)"** hat ein Monat ohne Netto-Ertrag keinen Punkt (die Linie setzt aus), danach läuft die Summe der Monate mit Wert weiter; im CSV-Export bleibt seine Zelle leer.

**Mehrkosten-Ansatz für Investitionen:**

- **PV-System:** volle Kosten (keine Alternative)
- **Wärmepumpe:** Kosten minus Gasheizung (konfigurierbar); optional plus jährliche Zusatzkosten der Vergleichsheizung (Schornsteinfeger, Wartung, Gaszähler-Grundpreis) und ein monatlich gepflegter Gaspreis (verhindert, dass ein Tarifwechsel rückwirkend die ganze Historie ändert)
- **E-Auto:** Kosten minus Verbrenner (konfigurierbar)

> **Zwei Amortisations-Sichten:** Hier siehst du den **kumulierten Fortschritt** (Σ Erträge / Investition). Unter *Auswertungen → ROI* dagegen den **ROI pro Jahr** (jährliche Einsparung / Investition) — das Cockpit zeigt keine Rendite. Beide sind korrekt, aber für verschiedene Zwecke — der „Sicht"-Tooltip an jeder Anzeige erklärt die Bezugsbasis.

### 4.2 ROI

Zwei klar getrennte Sichten statt vieler paralleler ROI-Zahlen ohne Bezug:

**Amortisationskurve** — X-Achse Zeit, Y-Achse kumulierte Einsparung vs. Investition, mit **Break-Even-Punkt**.

> **Mit Kalenderjahr** (Forum-Wunsch Radiocarbonat): Neben der Dauer steht das voraussichtliche
> Break-Even-**Jahr** — in der Kachel „Amortisation", unter der Kurve und als X-Achsen-Beschriftung
> (Kalenderjahre statt Jahres-Index). Die Kurve beginnt mit dem **frühesten Anschaffungsjahr** deiner
> Komponenten; ohne gepflegtes Anschaffungsdatum bleibt es beim Jahres-Index.
>
> **Gewachsene Anlagen zeigen eine Treppe:** Jede Komponente zählt ihre Kosten und ihre Einsparung
> erst ab ihrem eigenen Anschaffungsjahr — die Investitionslinie steigt bei jeder Anschaffung eine
> Stufe, sonstige Ausgaben (Reparatur) heben sie im Jahr der Buchung, sonstige Erträge (Förderung)
> senken sie dort. Das Break-Even-Jahr ist das erste Jahr, ab dem die Einsparung dauerhaft über der
> Investition liegt; die Dauer in Jahren daneben rechnet weiter mit der heutigen Jahres-Einsparung
> und ist deshalb bei einer über Jahre gewachsenen Anlage kürzer als der Abstand zum Break-Even-Jahr.
> Ein PV-System (Wechselrichter mit Modulen und Speicher) hat eine gemeinsame Einsparung: ein später
> ergänztes Modulfeld stuft die Kosten, die Einsparung des Systems läuft ab seiner ersten Komponente.

**Zwei Amortisations-Kacheln, die sich ergänzen** (neu, nach dem V4-Flip zurückgeholt):

| Kachel | Was sie sagt | Woher die Zahl kommt |
|---|---|---|
| **Amortisation** | „in 9,2 Jahren" | **Modell** — deine relevanten Kosten geteilt durch eine hochgerechnete Jahres-Einsparung |
| **Amortisations-Fortschritt** | „40,0 % · noch 7.200 € · voraussichtlich 2030" | **Messung** — die Erträge, die deine Anlage seit Inbetriebnahme tatsächlich erwirtschaftet hat |

Beide rechnen gegen **dieselbe** Investitionssumme, deshalb lassen sich die Zahlen ineinander
überführen. Welche der beiden du gerade liest, steht im ⓘ-Tooltip der Kachel. Beim Fortschritt zeigt er die Rechnung
„bisherige Erträge ÷ Kapitaleinsatz" mit genau den Zahlen, aus denen die Prozent entstehen: sonstige Ausgaben und
Erträge stehen dabei im Kapitaleinsatz, nicht noch einmal bei den Erträgen.

**Darunter: „bisher im Schnitt"** (seit 4.4.4). Die Kacheln „Jährliche Einsparung" und „Amortisation" bewerten deine
gemessenen Mengen mit dem **heute** gültigen Tarif. Die Zeile darunter nennt ROI, Amortisation und €/Jahr der ganzen
Anlage mit den Preisen der **bisherigen** Monate — dieselben Werte wie die Home-Assistant-Sensoren `roi_prozent`,
`amortisation_jahre` und `jahres_ersparnis_euro`. Der Abstand zeigt die Wirkung der Preisänderungen. Fehlt ein Wert, etwa
weil noch kein Monat erfasst ist, steht dort „—".

> **Unter welcher Annahme die Dauer gilt.** Der Fortschritt unterstellt nichts — er zählt, was
> geflossen ist. Eine **Dauer** dagegen muss etwas über die Zukunft unterstellen, und eedc
> unterstellt: **es geht nie wieder etwas kaputt**. Das steht jetzt neben jeder Dauer:
> „ohne künftige Instandhaltung" — an der Kachel, unter der Break-Even-Kurve, je Zeile in der
> Tabelle, im Komponenten-Hub der Wallbox, im PDF-Finanzbericht und im Rechenweg des HA-Sensors
> `amortisation_jahre`.
>
> **Willst du mit Instandhaltung rechnen**, trag sie bei der Komponente als **Kosten/Jahr** ein.
> Dann steht dort „inkl. 200,00 €/Jahr Betriebskosten, ohne weitere Instandhaltung" — der Betrag
> ist in der Zahl bereits abgezogen. Das gilt auch für ein Gerät, das eedc **nicht bewertet**
> (Wärmepumpe ohne Wärmebedarf, *Sonstiges* ohne „Ertrag/Jahr"): seine Betriebskosten stehen nicht
> in seiner Zeile — dort steht „—" —, zählen aber in Gesamt-ROI, Amortisation und Break-Even-Jahr. Aus deiner bisherigen Reparatur-Historie rechnet eedc
> **keine** Reparatur-Rate hoch: bei ein bis zwei Ereignissen wäre das eine Zahl, die sich jedes
> Jahr ändert, ohne dass etwas passiert ist.

> **Was als „relevante Kosten" zählt.** Nicht der volle Kaufpreis, sondern die **Mehrkosten**
> gegenüber der Alternative: Was hätte eine Gasheizung statt der Wärmepumpe gekostet, was ein
> Verbrenner statt des E-Autos? Diesen Betrag pflegst du je Komponente im Feld
> **„Anschaffungskosten Alternative"** — dasselbe Feld, das der Daten-Checker anmahnt.
> **Pflegst du es nicht, zählen die vollen Anschaffungskosten**; eedc setzt keine Annahme mehr an
> deiner Stelle ein. Früher rechnete diese Sicht mit pauschalen 8.000 € für die Heizung und
> 35.000 € fürs Auto — auch dann, wenn du etwas anderes eingetragen hattest. Wer die Alternative
> pflegt, sieht seine Amortisation seitdem realistischer, und für PV, Speicher und Wechselrichter
> ändert sich nichts (dort gibt es keine Alternative).

> **Reparaturen zählen als eingesetztes Geld, nicht als Dauer-Abzug.**
> Buchst du unter *Sonstige Positionen* eine **Ausgabe** — Reparatur, Ersatzteil, Wartung —,
> erhöht sie ab sofort deinen **Kapitaleinsatz**, statt jedes Jahr von der Ersparnis abgezogen zu
> werden. Vorher verlängerte eine einmalige Reparatur von 3.000 € an einer Wärmepumpe die
> Amortisation von 8,1 auf **42,6 Jahre**, und die Zahl wurde jedes Jahr schlechter, ohne dass
> etwas passiert war. Jetzt sind es **10,5 Jahre**: das Geld ist einmal ausgegeben, nicht jedes
> Jahr neu. Der Tooltip schreibt den Zwischenschritt aus („90.900 € + 1.015 € sonstige Ausgaben
> − 455 € sonstige Erträge = 91.460 €").
>
> **Sonstige Erträge senken dein eingesetztes Geld.**
> Buchst du unter *Sonstige Positionen* einen **Ertrag** — THG-Quote, eine Förderung, ein
> einmaliger Erlös —, mindert er deinen **Kapitaleinsatz**: Geld, das du nie ausgeben musstest,
> muss auch nicht wieder hereinkommen. Deine Amortisation wird dadurch **kürzer**, und der
> Tooltip nennt den Abzug beim Namen. In der **Monatsbilanz** bleibt der Betrag unverändert
> stehen — dort ist er ein Ertrag des Monats, in dem er geflossen ist.
>
> **Erwartest du den Betrag jedes Jahr wieder** — etwa den Einspeise-Erlös eines zweiten
> Erzeugers mit eigenem Tarif —, dann gehört er **nicht** in den Monatsabschluss, sondern an die
> Komponente:
>
> - **„Ertrag/Jahr (€)"** (Bearbeiten → *Weitere Angaben & Kosten*, bei *Wallbox* und
>   *Sonstiges*) — das Gegenstück zu den Betriebskosten pro Jahr;
> - noch besser bei einem zweiten Erzeuger: **„Einspeise-Erlös (€)"** bei *Sonstiges* mit
>   Kategorie *Erzeuger*. Das Feld lässt sich einer Datenquelle zuordnen, also einem Sensor aus
>   Home Assistant — dann kommt der Betrag monatsgenau statt geschätzt.
>
> Nur diese beiden Felder wirken in Prognose und Amortisationsdauer. **Buch dann nicht beides** —
> sonst zählt derselbe Erlös zweimal; der Daten-Checker weist dich darauf hin, wenn derselbe
> Posten Monat für Monat auftaucht.
>
> ⭐ **Bei *Abgabe an Dritte* nimmt eedc dir diese Entscheidung ab: gemessen geht vor geschätzt.**
> Sobald für **mindestens einen Monat** ein „Erlös (€)" gepflegt ist, rechnet eedc aus den
> gemessenen Monaten auf ein Jahr hoch und lässt „Ertrag/Jahr" außen vor — auch wenn dort etwas
> steht. Doppelt zählen kann es dadurch nicht. Eine gepflegte **0** ist dabei deine Aussage
> („in diesem Monat kein Erlös") und zählt als gemessener Monat mit. Erst wenn **kein** Monat
> einen Wert trägt, greift „Ertrag/Jahr" als Rückfall. **Der Hinweis steht auch am Feld selbst**,
> damit sich dein ROI nicht ändert, ohne dass du etwas angefasst hast.

**ROI pro Komponente — zwei Sichten:**

| Sicht | Bezugsbasis | Wann nutzen? |
|-------|-------------|--------------|
| **Jahres-ROI** | Jahres-Ertrag / Investition | Vergleich mit Geldanlagen |
| **Kumulierte Amortisation** | Σ Erträge / Investition | Fortschritt zur Refinanzierung |

Jeder Wert trägt einen **„Sicht"-Tooltip** (pro Investition vs. gesamt, Mehrkosten- vs. Vollkosten-Ansatz, IST vs. Prognose).

Tabelle je Komponente: **Investition** (Kaufpreis + Installation, bei WP/E-Auto der Mehrkosten-Ansatz) · **Jährliche Einsparung** · **ROI** (Jahres-%) · **Amortisation** (Jahre bis Break-Even).

> **Wo eedc nichts bewertet, steht „—" statt einer Null.** Für *Wallbox* und *Sonstiges* rechnet
> eedc keine Einsparung selbst — dort zählt allein das gepflegte Feld **„Ertrag/Jahr (€)"**.
> ⭐ **Eine Ausnahme: *Sonstiges* mit der Kategorie *Abgabe an Dritte*.** Dort zählt zuerst der
> monatlich gepflegte **„Erlös (€)"** (siehe [§3.8](#38-sonstiges)); „Ertrag/Jahr" ist nur der
> Rückfall, wenn kein einziger Monat einen Wert trägt. Ist es
> leer, bleiben Einsparung, ROI, Amortisation und CO₂ dieser Zeile leer, und der Grund steht im
> Tooltip. **Die Anschaffungskosten zählen weiter** — unbewertet heißt nicht unsichtbar, und die
> Zeile senkt die Anlagensumme nicht. Eine gepflegte **0** ist dagegen deine Aussage („bringt
> nichts") und wird als bewertete Zeile behandelt.
>
> **Die Wallbox bekommt bewusst keine eigene Einsparung.** Was das Laden zuhause gegenüber der
> öffentlichen Säule spart, steht im **Komponenten-Hub** der Wallbox. In die Wirtschaftlichkeit der
> Anlage geht es nicht zusätzlich ein: Dort ist der Vorteil bereits in der **E-Auto**-Zeile
> enthalten, die Benzin gegen den zuhause geladenen Strom rechnet. Beides zu addieren würde
> dieselbe Kilowattstunde zweimal gutschreiben.

**Realisierungsquote** — historische Erträge vs. konfigurierte Prognose: ≥ 90 % (grün), ≥ 70 % (gelb), < 70 % (rot).

**PV-System-Aggregation** — Wechselrichter + Module + DC-Speicher werden als ein „PV-System" gerechnet; Einzelkomponenten in aufklappbaren Unterzeilen, Einsparungen proportional nach kWp verteilt.

### 4.3 Prognose (Genauigkeit gegen IST)

Die Vergleichs- und Bewertungsfläche für die PV-Prognosequellen — fünf Quellen, gemessen am IST:

| Quelle | Bedeutung |
|--------|-----------|
| **OpenMeteo (OM)** | wetterbasierte Standardprognose |
| **eedc (kalibriert)** | OM × aktueller Lernfaktor — anlagenspezifisch korrigiert |
| **Solcast** | optionale Quelle (Solcast-API-Key oder HA-Integration „BJReplay") |
| **SFML** | Solar Forecast ML, Integration in Home Assistant (optional) |
| **NoxCast** | NoxCast, Integration in Home Assistant (optional) |
| **IST** | tatsächlich gemessener Ertrag (sobald verfügbar) |

Unter den Blöcken der Langfrist-Sicht (Jahres-SOLL/IST gegen PVGIS, SOLL/IST pro PV-String, Mehrjahres-Performance, Sonnenangebot) folgen:

> **„Monatliche Details" mit Monaten ohne Wert.** Ein Monat ohne gemessenen Ertrag zeigt bei IST, Abweichung und % „—"; eine gemessene 0 bleibt 0. Fehlt einem Monat des Jahres der Wert, zählt die IST-Summe der Gesamtzeile die Monate mit Wert und trägt **„unvollständig"**, und Abweichung und % des Jahres zeigen „—" — ein Teil des Jahres gegen die Prognose für das ganze Jahr wäre keine Abweichung.

- **Prognosegüte:** wie weit die Prognosen neben dem gemessenen Ertrag lagen — **Tagesfehler** (kWh), **Schieflage** (kWh, plus = zu hoch), **Fehler ÷ Ertrag** (%) und **Treffer** (Anteil der Tage, an denen die Prognose höchstens 25 % des gemessenen Ertrags, mindestens 1 kWh, danebenlag). Zeilen: eedc, Wetterdienst ohne Korrektur (Open-Meteo), „wie gestern" und Monatsmittel (PVGIS). Oben wählst du **Zeitraum** (14, 30, 90 Tage) und **Stand** (Vortag, Morgen, Mittag, Abend); beide gelten auch für Quellen-Vergleich, Fehlerkalender und „Nach Wetterlage und Monat". Gezählt wird über die gemeinsamen Tage dieser Tabelle; der Satz über der Tabelle nennt ihre Zahl, den ersten und letzten davon und den Stand, für den gezählt wurde; unter 20 Tagen steht „noch nicht belastbar". Am Stand „Abend" zählt für NoxCast die „Prognose heute", die NoxCast um 6 Uhr festschreibt. Darunter **Tage des Zeitraums**, **Nutzen der Korrektur** (je Monat; ist die Korrektur ausgesetzt, steht es dort), **Lernfaktor O1+O2** und **Wetter-Stratifizierung**.
- **Sonnenbahn und Korrekturprofil:** wo die Sonne über der Anlage steht, das Horizontprofil, die Felder des Korrekturprofils und der Faktor, mit dem eedc jede Stunde von heute rechnet — ein eigener Block nach der Prognosegüte, mit eigenem Schalter „Diagramm | Tabelle" und eigenem Vollbild; erklärt im [Handbuch Prognosen §5.3](HANDBUCH_PROGNOSEN.md#sonnenbahn-und-korrekturprofil--das-diagramm). Hattest du die Karte geparkt, bleibt der Block verborgen, bis du sie vom Parkplatz holst.
- **Quellen-Vergleich:** dieselben Kennzahlen für jede gezählte Quelle, in fester Reihenfolge, nicht nach Rang — über die eigenen gemeinsamen Tage dieser Tabelle. Nur, wenn Solcast, SFML oder NoxCast Werte haben oder gewählt sind. Zeitraum und Stand wählst du hier im Vollbild, oben im Kopf.
- **Fehlerkalender:** je Tag eine Kachel — zu hoch, zu niedrig oder Treffer.
- **Nach Wetterlage und Monat:** die Kennzahlen je Wetterlage (klar, diffus, wechselhaft, ohne Wetterdaten) und je Monat.
- **Stände eines Tages:** was jede Quelle zu jeder Stunde für den ganzen Tag erwartet hat, und was gemessen wurde — im Diagramm eine Linie je Quelle, der gemessene Ertrag waagerecht mit dem Treffer-Bereich als Band.

Prognosegüte, Quellen-Vergleich und Stände eines Tages zeigen zuerst ein **Diagramm** (bei den Kennzahlen je Kennzahl ein Feld mit Balken; die Schieflage nach links „zu wenig erwartet", nach rechts „zu viel erwartet"). Der Schalter **„Diagramm | Tabelle"** im Kopf des Blocks und im Vollbild wechselt zur Tabelle; eedc merkt sich die Wahl je Block; „Sonnenbahn und Korrekturprofil" hat seinen eigenen Schalter (Diagramm oder Raster). Auch in den übrigen Vollbildern heißt der Schalter jetzt „Diagramm | Tabelle".
- **Tages-/Stundenprofil:** **KPI-Matrix (Quellen × Zeiträume)** Heute / Morgen / Übermorgen mit VM/NM-Split am astronomischen Solar Noon (proportional), **Status-Hinweise**, **Tagesverlauf — Stundenprofil** (IST grün, eedc orange, Solcast blau, OpenMeteo gelb), **Stundenvergleich heute** und **7-Tage-Vergleich** tabellarisch, mit Wettersymbolen und farbkodierten Δ-Spalten (grün < 15 %, gelb 15–30 %, rot > 30 %). Die zurückliegenden Tage des 7-Tage-Vergleichs zeigen den Stand „Vortag"; ein Tag ohne PV-Messwert zeigt beim Ertrag „—".

Bei mehreren Anlagen zählen SFML, NoxCast und Solcast über Home Assistant nur an der Anlage, an der sie als Prognosequelle gewählt sind; darunter steht dann ein Satz. Details im [Handbuch Prognosen §6](HANDBUCH_PROGNOSEN.md#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben) und [§2.5](HANDBUCH_PROGNOSEN.md#25-sfml-und-noxcast--prognosen-aus-home-assistant).

- **Lernfaktor-Status:** Ist die eedc-Prognose nicht verfügbar (Wetterprognose gerade nicht abrufbar und der Ersatzweg über den Lernfaktor noch ohne 7 Tage), sagt ein Status-Hinweis, wie viele der nötigen Tage gesammelt sind. Sobald genug Daten vorliegen, wechselt der Lernfaktor in eine **saisonale Kaskade** (Monatsfaktor ≥ 15 Tage → Quartalsfaktor ≥ 15 Tage → 30-Tage-Fenster).
- **Reparatur bei IST-Lücke:** Bei unvollständigen IST-Werten erscheint ein ⚠-Symbol; ein Klick listet die fehlenden Stunden und bietet „Tag neu berechnen" (holt fehlende Snapshots nach).

### 4.4 CO₂

- **Vermiedene Emissionen** (kg CO₂) — als Kennwert, als Monats-Diagramm und in anschaulichen **Äquivalenten** (Bäume, Auto-Kilometer, Kurzstreckenflüge)
- **CO₂-Amortisation:** die kumulierte Einsparung gegen die **graue Herstellungs-Last** deiner Komponenten — inklusive des Punktes, ab dem sich beides ausgleicht
- **Berechnungsgrundlage:** Methodik und Ø-Werte, standardmäßig eingeklappt

**Was genau als „gespart" zählt.** Gespart ist, was du **selbst verbraucht** hast: jede eigene Kilowattstunde, die Netzstrom ersetzt, vermeidet den deutschen Strommix (380 g CO₂/kWh). **Eingespeister Strom zählt hier nicht mit** — er verdrängt Netzstrom beim Abnehmer, nicht bei dir. Dazu kommen die beiden anderen Quellen: die **Wärmepumpe** (vermiedene fossile Wärme abzüglich ihres Stroms) und die **E-Mobilität** (vermiedener Kraftstoff abzüglich der Netzladung).

**Welche Wärmepumpen zählen.** Verglichen werden nur die Wärmepumpen, bei denen unter „Energieträger der Vergleichsheizung" ein Energieträger steht: ihre Wärme gegen ihren Strom, ohne den Strom ihres Kühlbetriebs — Kühlen ersetzt keine Heizung. Eine Wärmepumpe oder ein Klimagerät mit „Kein Vergleich" bringt hier weder Wärme noch Strom ein; sein Strom zählt über deinen Eigenverbrauch. Diese Regel gilt seit 4.4.3 in jeder Sicht gleich — auf dieser Seite, in *Cockpit → Jahr*, in den PDF-Berichten, im CO₂-Sensor in Home Assistant, in der Community und auf der Seite der Wärmepumpe.

> **Eine Zahl, überall dieselbe.** Diese Seite, der Block „CO₂-Bilanz" in [Cockpit → Jahr/Gesamt](#24-jahrgesamt) und der CO₂-Sensor in Home Assistant nennen seit Juli 2026 denselben Wert. Vorher rechnete diese Seite auf der **Erzeugung** statt auf dem Eigenverbrauch und ließ Wärmepumpe und E-Mobilität weg — sie lag dadurch zu hoch. Wenn deine CO₂-Zahl hier einmalig kleiner geworden ist, ist das die Korrektur; deine Anlage hat sich nicht verschlechtert.

> **Der Jahr-Filter wirkt nicht überall gleich.** Das Monats-Diagramm und der Kennwert „CO₂ eingespart" folgen dem gewählten Jahr. Die **Amortisation** rechnet immer über die **gesamte Historie** — die graue Herstellungs-Last ist einmalig angefallen, ein Vergleich mit nur einem Jahr wäre irreführend. Der Block sagt das sichtbar dazu, sobald ein Einzeljahr gewählt ist.

### 4.5 Tabelle (Werte-Werkbank)

Der interaktive Überblick über alle Monatswerte in einer sortierbaren Tabelle — ideal für eigene Analysen und Jahresvergleiche.

- **Alle Energiefelder** in Spalten (Erzeugung, Einspeisung, Bezug, Direktverbrauch, Speicher, Wärmepumpe, E-Auto, Wallbox, Finanzen, CO₂ …)
- **Vorjahresvergleich** je Metrik: eine zweistufige Kopfzeile — der Metrik-Name überspannt eine Dreiergruppe, darunter die Sub-Labels **aktueller Zeitraum · Vergleichszeitraum · Δ** (z. B. „2026 · 2025 · Δ"); der Δ-Wert ist farbkodiert
- **Zeitraum-Spalte mit Wochentag/Datum-Split:** in der Tagesansicht steht links das **Wochentagskürzel** (Mo, Di …), rechts das Datum; in der Monatsansicht links der Monatsname, rechts das Jahr
- **Deutsches Zahlenformat** (Komma als Dezimaltrennzeichen)
- **Sortierung** per Klick auf den Spalten-Kopf (erneuter Klick kehrt die Richtung um)
- **Spaltenauswahl** über „Spalten" (Auswahl bleibt im Browser gespeichert)
- **CSV-Export** des sichtbaren Inhalts (alle Zeilen, eingeblendete Spalten)

> **Die beiden Blöcke leben von verschiedenen Daten — und öffnen deshalb verschieden.**
> **Monatswerte** entstehen erst mit einem **Monatsabschluss**; der Block öffnet auf dem
> zuletzt abgeschlossenen Jahr. **Tageswerte** entstehen dagegen von selbst, sobald eedc
> läuft und deine Zähler zugeordnet sind — sie brauchen keinen Abschluss. Dieser Block
> öffnet deshalb auf dem **neuesten Monat, für den Tageswerte vorliegen**, in aller Regel
> also dem laufenden. Fehlt dir ein Monatsabschluss, steht das **über der Seite** — mit dem
> Monat, um den es geht, und dem Knopf **„Abschluss starten"**.
>
> ⚠ **Der laufende Monat gilt dabei nie als versäumt.** Ein Monat, der noch läuft, kann
> keinen Abschluss haben: Im September ist der **August** offen, der September **läuft**.
>
> *Bis Version 4.0.37 richtete sich auch der Tages-Block nach dem letzten Monatsabschluss.
> Wer den Vormonat noch nicht abgeschlossen hatte, landete dort auf einem älteren Monat,
> und wer noch gar keinen Abschluss gemacht hatte, sah keine Tageswerte — obwohl sie
> gemessen vorlagen. Wenn deine Tagesansicht früher auf dem falschen Monat stand, ist das
> die Korrektur.*

> **Monat ohne PV-Wert.** Trägt ein abgeschlossener Monat keine PV-Erzeugung (weder Modul- noch Balkonkraftwerk-Wert noch
> Tageswerte), stehen **„PV-Erzeugung"** und **„Spez. Ertrag"** als „—", nicht als 0 — wie Einspeisung und Eigenverbrauch
> daneben. Eine gemessene 0 bleibt 0 — auch eine 0 im Monatsabschluss, eingetragen oder importiert: dann zeigen Monat und
> Jahr 0, auch wenn Home Assistant mehr meldet (PV, Speicher, Balkonkraftwerk, Wärmepumpe, Kilometer und Verbrauch des
> E-Autos, V2H-Rückspeisung und externe Ladung, sonstige Erzeuger; im laufenden Monat gewinnt der frischere Wert). In dieser Tabelle stehen V2H-Rückspeisung, externe Ladung (kWh und €), Ladevorgänge und Fahrverbrauch des
> E-Autos als 0, wenn der Abschluss eine 0 trägt, und als „—“ nur, wenn das Feld leer ist. Liegt dein «PV-Gesamtwert der Anlage» über der
> Summe deiner PV-Quellen, rechnet eedc mit der Summe der Quellen, und der Daten-Checker nennt den Monat
> ([Anlagenwert über der Summe der Geräte](HANDBUCH_DATEN_CHECKER.md#md_anlagenwert_ueber_geraeten)). Weicht ein gespeicherter
> Monatsabschluss von dem Monatswert ab, den Home Assistant heute führt, zeigt eedc den gespeicherten Wert und der
> Daten-Checker nennt das Feld ([Monatsabschluss weicht vom Monatswert in Home Assistant ab](HANDBUCH_DATEN_CHECKER.md#md_weicht_von_ha_ab)). Den spezifischen Ertrag liefert eedc fertig: PV-Erzeugung des Monats ÷ kWp der am
> Monatsende aktiven PV-Module und Balkonkraftwerke (ohne gepflegte Leistung: die kWp der Anlage), **nicht** aufs Jahr hochgerechnet.

> **Womit sich eine Zeile vergleicht.** Jede Monatszeile steht ihrem **eigenen** Vorjahresmonat gegenüber — Dezember 2025 dem Dezember 2024, auch wenn der Zeitraum „Alle Jahre" umfasst. Gibt es diesen Vorjahresmonat nicht (weil deine Aufzeichnung später beginnt), bleibt die Vergleichsspalte **leer („—")**; es wird kein Ersatzwert eingesetzt und kein Δ von 0,0 % angezeigt. Dasselbe gilt für Tageszeilen.
>
> Die **Summenzeile** hält sich an dieselbe Regel: Sie vergleicht nur, wenn **jede** angezeigte Zeile ein Gegenstück hat. Bei „Alle Jahre" ist das nicht der Fall — die ersten Monate deiner Aufzeichnung haben kein Vorjahr —, dort bleibt die Vergleichs-Spalte des Fußes leer, während die Δ-Werte der einzelnen Zeilen vollständig darüber stehen. Andernfalls stünde dort z. B. die Summe aus 37 Monaten neben der aus 25: eine Prozentzahl, die sich wie eine Aussage über deine Anlage liest und keine ist. Die „aktuell"-Zelle bleibt immer die Summe der Spalte darüber. **Warum sie schweigt, steht unter der Tabelle** — mit der Anzahl der Monate bzw. Tage, die kein Gegenstück haben; derselbe Satz erscheint als Hinweis, wenn du auf die leere Zelle zeigst.
>
> **Summe über einen Teil der Zeilen: „unvollständig".** Fehlt einer angezeigten Zeile der Wert einer Spalte (sie zeigt „—", etwa weil dein Zähler an diesen Tagen keine Daten geliefert hat), zählt die Summenzeile die Zeilen mit Wert, und unter ihr steht **„unvollständig"** — ebenso unter einem Durchschnitt über einen Teil der Zeilen. Δ und % zeigen dann „—", auch wenn der Vorperiode ein Wert fehlt: eine Differenz zwischen einer Summe aus sechs Tagen und einer aus dreißig wäre keine Aussage über deine Anlage. Eine 0 ist ein Wert und macht die Summe nicht unvollständig. Hat keine Zeile einen Wert, steht in der Summenzeile „—". Im CSV-Export trägt die Summenzeile „(unvollständig: …)" mit den betroffenen Spalten, die Δ-Zelle bleibt leer. Dieselbe Regel gilt für die Summenzeile der **Tabellenansicht** eines Diagramms.
>
> *Bis Version 4.0.5 wurden über mehrjährige Zeiträume alle Jahrgänge desselben Monats verwechselt: jede Zeile verglich sich mit dem jüngsten davon, im Extremfall mit sich selbst (identische Zahlen, Δ 0,0 %). Wenn deine Vorjahresspalte vorher gespiegelte Werte zeigte, ist das die Korrektur.*

> **Grundlast je Nacht (Tagesansicht).** Der Spalten-Picker führt unter den Tages-Spalten
> **„Grundlast"** — den Nacht-Sockel *dieser einen* Nacht in kW: den **Median der
> Nachtstunden 0–5 Uhr**, dieselbe Rechnung wie in *Cockpit → Monat*, nur über einen Tag. Damit lässt sich ablesen, was ein über Nacht abgeschaltetes Gerät wirklich
> ausmacht: Im Tagesverbrauch geht so etwas unter (50 Watt über acht Stunden sind 0,4 kWh neben
> vielleicht 20 kWh), im Nacht-Sockel steht es direkt nebeneinander. Die Spalte ist **nicht
> voreingestellt** und lässt sich wie jede andere exportieren.
>
> ⚠ **Sie hat bewusst keine Summen- oder Durchschnittszeile.** Ein Median lässt sich nicht
> addieren, und der Durchschnitt mehrerer Nächte wäre **nicht** die Grundlast, die
> [Cockpit → Monat](#23-monat) nennt: die bildet ihren Median über *alle* Nachtstunden des Monats.
> Beide Zahlen stimmen und beantworten verschiedene Fragen — deshalb steht die eine je Nacht und
> die andere je Monat, statt dass eine dritte daneben entsteht.
>
> ⚠ **Wo für eine Nacht gar nichts gemessen wurde, steht „—"** und keine 0 — eine Null hieße
> „gemessen, und es lief nichts". Wurde nur ein Teil der Nachtstunden erfasst, steht der Wert
> aus dem erfassten Teil; er wird nicht unterdrückt.

> **Erträge je PV-String und je Balkonkraftwerk (Tagesansicht).** Im Block **Energieprofile** führt
> der Spalten-Picker die Gruppe **„Je Erzeuger"**: je Gerät eine Spalte mit seinem Tagesertrag —
> mit Summenzeile, Vergleich und CSV wie jede andere Spalte. Sie erscheint ab **zwei** Erzeugern und
> nur für Geräte mit **eigenem Ertragssensor**; fehlt der Sensor, steht über der Tabelle, welches
> Gerät betroffen ist und wo du ihn zuordnest ([Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md)).
> Eine nach Nennleistung gerechnete Tageszahl gibt es bewusst nicht — sie wäre von einer Messung
> nicht zu unterscheiden. Der Stunden-Blick auf denselben Tag liegt in [Cockpit → Tag](#22-tag).

> **Überschuss, Defizit und Direktverbrauch an Tagen mit Erfassungs-Ausfall (Tagesansicht).** Stand die Erfassung an
> einem Tag einige Stunden still, trägt die Zahl in diesen drei Spalten ein Rechner-Zeichen statt des Warndreiecks („aus
> Zählerständen gerechnet" statt „geschätzt"; das Wort steht in der CSV) — für
> diese Stunden ist sie aus den Zählerständen gerechnet, nicht aus Stundenwerten. Unter der Tabelle steht je Tag der Satz mit den Stunden und der Link **„Im
> Daten-Checker nachlesen"**. Lässt sich ein Tag nicht bestimmen, steht „—"; die Summenzeile sagt, wie viele Tage sie
> auslässt bzw. wie viele mit Zähler-Rechnung sie enthält. Der CSV-Export trägt für solche Tage die Spalte „Kennzeichen
> Überschuss/Defizit/Direktverbrauch". Hintergrund: [Daten-Checker, „Stunden ohne Stundenwerte"](HANDBUCH_DATEN_CHECKER.md#erfassung_stillstand).
>
> **Sonstiges als Spalte (Monat und Tag).** Der Spalten-Picker führt die Gruppe **„Sonstiges"** mit
> zwei wählbaren Spalten: **Sonstiges Erzeugung (kWh)** und **Sonstiges Verbrauch (kWh)** — die
> Summe deiner Geräte vom Typ *Sonstiges*, getrennt nach der bei ihnen gepflegten **Kategorie**
> (*Erzeuger* z. B. ein Mini-BHKW, *Verbraucher* z. B. ein Heizstab). Steht die Kategorie auf
> *Automatisch*, zählt die Monatsspalte, was beim Gerät als Erzeugung bzw. Verbrauch erfasst ist, und
> die Tagesspalte führt es als Verbrauch. Beide sind **nicht**
> voreingestellt; du blendest sie über „Spalten" ein. Der Verbrauch steckt bereits im
> Gesamtverbrauch — die Spalte schlüsselt ihn auf, sie addiert nichts hinzu.
>
> **Monat und Tag speisen sich aus verschiedenen Quellen, und das ist beim Lesen wichtig:** die
> Monatsspalte zeigt, was beim Gerät **erfasst** ist (Monatsabschluss, Import oder Sensor); die
> Tagesspalte kann nur zeigen, was ein **eigener Sensor bzw. Zähler** gemessen hat. Pflegst du
> dein Sonstiges-Gerät nur monatlich, steht in der Monatsspalte ein Wert und in der Tagesspalte
> „—" — das ist keine Lücke in der Erfassung, sondern die Antwort auf die Frage, ob für den Tag
> etwas gemessen wurde. Aus demselben Grund ergibt die Summe der Tageszeilen hier nicht
> zwangsläufig den Monatswert.
>
> Ein Gerät mit der Kategorie *Speicher* bleibt in der Tagesansicht außen vor: dort gibt es je
> Gerät nur **eine** Zahl, und die ist bei einem Speicher ein Saldo aus Laden und Entladen — sie
> ließe sich weder der Erzeugung noch dem Verbrauch zuschlagen.

> **E-Mobilität und Wärme/Klima als Spalten (seit Oktober 2026).** Der Spalten-Picker führt dazu weitere Spalten,
> alle **nicht voreingestellt**. Jede Zahl ist dieselbe, die eedc an anderer Stelle schon zeigt — die Tabelle rechnet
> nichts selbst.
>
> | Gruppe | Monatsansicht | Tagesansicht |
> | --- | --- | --- |
> | **E-Auto** | Gefahren (km), **Fahrverbrauch**, **Verbrauch (kWh/100 km)**, E-Auto-Ladung, **Ladung extern** (kWh und €), **V2H-Entladung**, **Ladevorgänge**, Wallbox-Ladung, Wallbox-PV-Ladung, Wallbox-PV-Anteil | Gefahren (km), **Fahrverbrauch**, **V2H-Entladung**, **Ladevorgänge**, **Wallbox-Ladung** |
> | **Wärmepumpe** | Strom, Strom Heizen/WW, Wärme (gesamt/Heizen/WW), Arbeitszahl, **Arbeitszahl Heizen**, **Arbeitszahl WW**, **Arbeitszahl Kühlen**, **Strom Kühlen/Lüften/Entfeuchten**, **Strom nicht aufgeteilt**, **Kälte**, **Zusatzheizung** | Strom, **Wärme**, **Strom Heizbetrieb**, **Strom Warmwasserbetrieb**, **Strom Kühlen/Lüften/Entfeuchten**, **Strom nicht aufgeteilt**, **Kälte**, **Zusatzheizung**, **Starts**, **Betriebszeit (min)** |
> | **Speicher** | Ladung, Entladung, Effizienz, **Netzladung** | Ladung, Entladung, Effizienz, **Vollzyklen (Entladung)** |
> | Weitere | **Ø Außentemperatur**, **Dienstliche Ladekosten** (Finanzen), Abgabe an Dritte | **Temperatur min**, **Börsenpreis min**, **Abgabe an Dritte** |
>
> - **Verbrauch (kWh/100 km)** rechnet wie der E-Auto-Hub je Auto: gemessener Fahrverbrauch, sonst die Ladung
>   (zu Hause + extern) je Kilometer. Mit mehreren Autos zählen nur die, die im Monat Kilometer **und** Ladung oder
>   Fahrverbrauch haben — ein Gäste-Auto, das lädt, aber keine Kilometer hat, zählt nicht mit. Die Summenzeile ist
>   **Σ Menge ÷ Σ km** dieser Autos — kein Durchschnitt der Monatswerte; ein Monat mit Kilometern, aber ohne
>   Energiemenge, zählt dabei nicht mit.
> - **Fahrverbrauch, V2H, Ladung extern, Ladevorgänge und Kälte** stehen im Monat **nur mit Wert** wie in
>   *Cockpit → Monat*: ein Monat mit 0 zeigt „—". Der Betriebsart-Strom (Kühlen, Lüften, Entfeuchten, nicht
>   aufgeteilt) steht nur, wenn deine Wärmepumpe ihn aufteilt (Betriebsart-Zähler oder Betriebsmodus-Signal), die
>   **Zusatzheizung** nur mit einem Heizstab-Zähler. Die Arbeitszahlen je Funktion sind dieselben wie in
>   *Cockpit → Monat*; wie bei der Arbeitszahl gibt es darunter **keine Summenzeile** — ein Quotient wird nicht gemittelt.
> - **Am Tag zählen nur private Geräte** — ein Dienstwagen und eine dienstliche Wallbox stehen nicht in der Summe,
>   genau wie im Monat. Die Tageswerte von E-Auto und Wallbox kommen aus der Mitschrift (Kilometerstand,
>   Fahrverbrauch, Ladezustand); ohne sie steht „—". ⚠ **Nach einer Lücke im Kilometerstand** trägt der Tag der
>   Rückkehr den ganzen Sprung — dieselbe Regel wie die Karte „Heute" im E-Mobilitäts-Hub.
> - **Wärme, Kälte, Strom nach Betriebsart und Zusatzheizung am Tag** — Wärme, Kälte und Strom sind dieselben
>   Tageswerte wie im Verlauf von *Cockpit → Monat*:
>   die Wärme nur **gemessen** (ohne Wärmemengenzähler „—", auch wenn der Monat eine aus Strom × Arbeitszahl
>   abgeleitete Wärme zeigt), der Strom nach Betriebsart nur an Tagen mit Aufteilung. Die **Zusatzheizung** am Tag ist
>   dieselbe Zahl wie in *Cockpit → Tag* — nur mit einem Heizstab-Zähler, sonst „—". Für jeden Tag des gewählten
>   Zeitraums muss eedc dafür sehr viele Stundendatensätze durchsuchen und zusammenfassen — ist eine dieser Spalten
>   eingeblendet, steht deshalb statt der Tabelle eine Lade-Anzeige, bis alles gerechnet ist (bei einem Jahr einige
>   Sekunden); erst dann ist auch der CSV-Export da. Ohne diese Spalten lädt die Tabelle so schnell wie bisher.
> - **Strom Heizbetrieb und Strom Warmwasserbetrieb** (nur Tagesansicht) sind die Betriebsart-Aufteilung des Tages
>   aus demselben Balken wie Kühlen, Lüften und Entfeuchten — dieselben Zahlen wie der Verlauf in *Cockpit → Monat*
>   und wie die Home-Assistant-Sensoren *Strom Heizbetrieb* / *Strom Warmwasserbetrieb*. ⚠ **Das ist etwas anderes
>   als „WP Strom Heizen/WW" der Monatsansicht.** Die Monatsspalten sind deine **getrennten Zähler** — Summanden:
>   Heizen + Warmwasser ergeben den Gesamtstrom. Die Tagesspalten sind eine **Teilmenge** des Gesamtstroms aus
>   mitgeschriebenen Betriebsart-Stunden. **Addiere sie nie** — sonst zählt derselbe Strom doppelt.
> - **Starts und Betriebszeit** sind die Tageszähler deines Herstellers, hier summiert über die Wärmepumpen — wie die
>   Kacheln in *Cockpit → Monat*; die Betriebszeit steht in ganzen Minuten. Je Gerät stehen sie ab zwei Geräten mit
>   Zählerwert in *Cockpit → Tag, Monat, Jahr* in der Tabelle *Zahlen je Gerät*. Eine Monatsspalte gibt es dafür nicht —
>   die Summe über den Monat steht in *Cockpit → Monat*.
> - **„Vollzyklen (Entladung)"** ist Entladung ÷ Kapazität des Tages — nicht dasselbe wie die **SoC-Hübe** unter
>   „Tagesdetail" (Hub des Ladestands).
> - **Nur in der Tagesansicht (*Cockpit → Tag*)** stehen die Arbeitszahlen des Tages (gesamt und je Funktion), die
>   Werte deiner **getrennten Zähler** für Heizen und Warmwasser (Strom und Wärme je Funktion) sowie die gemessene
>   PV-Ladung und der PV-Anteil der Wallbox des Tages. Sie entstehen dort aus Lesern für **einen** Tag; über ein ganzes
>   Jahr gelesen wäre die Tabelle zu langsam bzw. bräuchte einen zweiten Rechenweg neben der Tagesansicht. Die
>   **Betriebsart-Aufteilung** (Heizbetrieb, Warmwasserbetrieb, Kühlen, Lüften, Entfeuchten, nicht aufgeteilt) steht
>   dagegen auch in der Tagestabelle — siehe oben.

> Kompakte Werte-Blöcke sind zusätzlich direkt in Cockpit- und Komponenten-Sichten eingebettet; die volle Werkbank mit Picker und Export liegt hier.

> **Die Spalte „CO₂-Einsparung (PV)"** zeigt bewusst nur den **PV-Anteil** (Eigenverbrauch × Strommix) — für Monate **und** Tage, damit sich Tageszeilen zum Monat aufaddieren. Wärmepumpe und E-Mobilität fehlen darin: ihre CO₂-Einsparung rechnet eedc nur je Monat (aus erzeugter Wärme, Wärmepumpen-Strom, gefahrenen Kilometern und Netzladung des Monats), nicht je Tag. Die **vollständige** Bilanz steht unter **Auswertungen → CO₂** (§4.4) und im Block „CO₂-Bilanz" in [Cockpit → Jahr/Gesamt](#24-jahrgesamt).

---

## 5. Community

Der Community-Vergleich ermöglicht **Benchmarks** mit anderen PV-Anlagen-Besitzern, ohne Namen und Adresse. Er ist ein eigener Hauptbereich mit Sub-Reitern.

### 5.1 Daten teilen (Voraussetzung)

Bevor der Vergleich Werte zeigt, teilst du deine Anlagendaten ohne Namen und Adresse. Den Schalter dafür findest du unter **Einstellungen → Stammdaten → Community-Share**:

- **Vorschau:** zeigt, welche Daten geteilt werden
- **Ohne Namen und Adresse:** nur Bundesland, keine Adresse/PLZ
- **Automatisch:** mit eingeschaltetem Teilen sendet eedc bei jedem Monatsabschluss und einmal nach jedem Update, ohne zu fragen ([Einstellungen §2.4](HANDBUCH_EINSTELLUNGEN.md#24-community-share))
- **Jederzeit löschbar:** „Geteilte Daten löschen“ im selben Block entfernt die Daten dieser Anlage vom Community-Server und schaltet das automatische Teilen aus

Solange nichts geteilt ist, führt der Community-Bereich dich mit „Jetzt teilen" direkt zu diesem Schalter. Der Teilen-Status ist zusätzlich in der Status-Fußzeile sichtbar.

### 5.2 Die Community-Reiter

Oben wählst du einen **Zeitraum** (letzter Monat, letzte 12 Monate, letztes vollständiges Jahr, seit Installation) sowie — bei mehreren Anlagen — die Anlage. „Seit Installation“ steht nur zur Wahl, wenn an der Anlage ein Installationsdatum eingetragen ist. Ein Symbol öffnet den Community-Server (energy.raunet.eu) im Browser.

Der Community-Bereich hat **sechs Reiter**: **Übersicht · PV-Ertrag · Komponenten · Regional · Trends · Statistiken**.

**Übersicht** — Radar-Chart (eigene Performance vs. Community auf mehreren Achsen), **Ranking** (Platz X von Y, gesamt und regional) und **Achievements** (Solarprofi, Regionalchampion, Autarkiemeister, Effizienzwunder, Wärmekönig, Grüner Fahrer, Dauerbrenner).

**PV-Ertrag** — dein spezifischer Ertrag (kWh/kWp) vs. Community-Durchschnitt, monatlicher Vergleich und ein Histogramm deiner Einordnung in der Verteilung.

> **Durch welche Leistung geteilt wird.** Je Monat durch die Leistung, die eedc mit dem Monat sendet — dieselbe wie in *Cockpit → Monat*: deine PV-Module und Balkonkraftwerke am Monatsende (die eingetragene Anlagenleistung nur, wenn diese Summe 0 ist). Deine Größenklasse und dein Platz in der Verteilung nach Anlagengröße richten sich weiter nach der eingetragenen Anlagenleistung (*Einstellungen → Stammdaten*). Monate, die eedc vor dieser Version gesendet hat, teilt die Community durch die Anlagenleistung, bis eedc sie neu sendet — einmal nach dem Update geschieht das von selbst, wenn das Teilen eingeschaltet ist ([Einstellungen §2.4](HANDBUCH_EINSTELLUNGEN.md#24-community-share)).

> **Woraus der Jahreswert entsteht.** Aus deinen **zwölf lückenlosen** jüngsten abgeschlossenen Monaten. Hat deine Anlage weniger, rechnet der Community-Server **saisonal** hoch — mit der PVGIS-Ertragserwartung deines Standorts als Maßstab, nicht mit dem Faktor zwölf — und eedc schreibt *„hochgerechnet aus 5 von 12 Monaten"* unter die Zahl. Ein Frühling zählt so als Frühling. Ohne aktive **Solarprognose** (Einstellungen → Solarprognose) fehlt dieser Maßstab, und unter zwölf Monaten gibt es dann keinen Jahreswert und keinen Rang; eedc sagt es dir an dieser Stelle. Die **monatlichen** Vergleiche gelten unabhängig davon. Ein Monat ohne Community-Mittel bekommt keinen Vergleichsbalken — vorher stand dort ein Zwölftel des Jahreswerts, das im Winter jede Anlage rot und im Sommer jede grün färbte.

**Komponenten** — Benchmarks je Komponente:

| Komponente | Kennzahlen |
|------------|------------|
| **Speicher** | Zyklen/Jahr, Wirkungsgrad, Netzlade-Anteil — ohne Community-Vergleich; dazu die Community-Verteilung nach Kapazitätsklasse |
| **Wärmepumpe** | JAZ vs. Community (gleiche Bauart, wenn bekannt), Stromverbrauch, Wärmeerzeugung; dazu die Community-JAZ nach Bauart und nach Region |
| **E-Auto** | PV-Ladeanteil vs. Community, Ladung gesamt, Ladung je 100 km (kWh/100 km, mit Ladeverlusten), gefahrene km, V2H-Entladung (falls vorhanden); dazu die Community nach Nutzungsintensität |
| **Wallbox** | PV-Ladeanteil vs. Community, Ladung gesamt, Ladevorgänge |
| **Balkonkraftwerk** | Spezifischer Ertrag vs. Community, Erzeugung, Eigenverbrauch % |

> **Ladung je 100 km** ist die geladene Energie deiner privaten E-Autos — zu Hause und unterwegs — geteilt durch ihre gefahrenen Kilometer. Zu Hause zählt die Zahl, die Wallbox oder evcc dem Auto an „Heim: gesamt“ zuordnen, sonst sein Teil der Wallbox-Ladung; nie eine Schätzung aus dem Fahrverbrauch. Es zählen nur Autos, die im Monat Kilometer **und** Ladung haben. Weil die Ladeverluste darin stecken, liegt die Zahl über dem Fahrverbrauch, den das Fahrzeug selbst anzeigt (und den *Cockpit → Monat* nimmt, wenn du ihn pflegst). Fehlt die Kachel „Ladung gesamt“, kennt der Community-Server für den Zeitraum nur den Wallbox-Wert — die Zahl „Ladung je 100 km“ steht trotzdem.

**Regional** — interaktive Deutschlandkarte (Farbkodierung nach spezifischem Ertrag; Hover zeigt Bundesland-Details), Bundesland-Tabelle und regionale Einordnung.

**Trends** — Ertragsverlauf der Community über die Zeit, saisonale Performance, Jahresvergleich.

**Statistiken** — Ausstattungsquoten (wie viele Anlagen haben Speicher, WP, E-Auto …), Top-Listen und eine Community-Gesamtübersicht.

### 5.3 Datenschutz

- Die Auswertungen sind öffentlich: auf energy.raunet.eu und als offene Daten zum Herunterladen (Lizenz CC BY 4.0). Ist deine Anlage in einem Monat die einzige ihres Bundeslands oder ihrer Größenklasse, ist die dort gezeigte Zahl ihr Wert – ohne Namen, Adresse und Kennung. Löschst du deine Daten, verschwinden sie von der Seite und aus neuen Dateien; bereits heruntergeladene Dateien bleiben.
- Die geteilten Daten einer Anlage sind jederzeit wieder löschbar (*Einstellungen → Stammdaten → Community-Share*, „Geteilte Daten löschen“).
- Server: https://energy.raunet.eu (Open Source).
- Bei jedem Aufruf des Community-Servers nennt eedc **Produktvariante und Version** (`eedc-homeassistant/4.0.47` oder `eedc/4.0.47`), so wie ein Browser seinen Namen mitschickt. Damit lässt sich im Zugriffsprotokoll des Servers zählen, wie viele Installationen aktiv sind und welche Versionen laufen. Es geht keine Kennung deiner Installation mit, und es entsteht kein zusätzlicher Kontakt: Die Angabe steckt nur in Aufrufen, die es vorher schon gab.

---

## 6. Daten erfassen im Alltag

Diese Bedienungs-Seite beschreibt das **Ansehen und Auswerten**. Das **Erfassen und Einrichten** liegt gesammelt unter **Einstellungen** (Teil III). Die wichtigsten Wege im Alltag:

- **Monatsabschluss / Monatswerte:** ein einziges Formular unter **Einstellungen → Daten → Monatsdaten**. Zählerstände, Kennzahlen und die „sonstigen Positionen" erfasst du hier; ein offener Monatsabschluss taucht in der Status-Fußzeile auf. (In früheren Versionen war das ein mehrstufiger Assistent — jetzt ein durchgängiges Formular.)
- **Datenquellen zuordnen:** welches Feld aus welchem Sensor/Topic gespeist wird, pflegst du unter **Einstellungen → Datenquellen** (eine Fläche für HA-Sensoren, MQTT und Connectoren; ersetzt die früheren getrennten Sensor-Mapping- und MQTT-Inbound-Assistenten).
- **Import & Nachpflege:** CSV, Cloud/Portal, Geräte-Connector, HA-Statistik-Import sowie die Energieprofil-Pflege (Vollbackfill, Neu-Aggregation, Löschen) liegen ebenfalls in den Einstellungen.

Details zu allen diesen Wegen: [Teil III: Einstellungen](HANDBUCH_EINSTELLUNGEN.md).

---

## 7. Hilfe in der App

Der Menüpunkt **Hilfe** rendert dieses Benutzerhandbuch direkt in der App. Damit funktioniert die Dokumentation in der HA-Companion-App genauso wie im Browser — ohne Tab-Wechsel und ohne Ingress-Login-Probleme.

- **Auswahl** des Dokuments (Einstieg / Handbuch / Referenz) über eine Seitenleiste (Desktop) bzw. ein Auswahlmenü (Mobile).
- **Direktlinks** per URL-Parameter `?doc=<slug>` sind teilbar (z. B. `?doc=bedienung`).
- **Querverweise** zwischen den Hilfe-Dokumenten werden intern aufgelöst; externe `.md`-Verweise gehen zur GitHub-Quelle.

> Die In-App-Hilfe ist die offizielle Single-Source-of-Truth-Sicht der Doku — dieselben Inhalte stehen als Website unter https://supernova1963.github.io/eedc-homeassistant/.

---

## 8. Anhang: Wo ist X hin?

Die neue Oberfläche ordnet Vertrautes neu. Diese Tabelle zeigt, wo frühere Bereiche jetzt zu finden sind (vollständige Fassung siehe auch „Was ist neu"):

| Früher | Jetzt |
|--------|-------|
| **Live Dashboard** (eigener Tab) | **Cockpit → Live** (Startseite beim ersten Öffnen; danach öffnet eedc die zuletzt gezeigte Sicht) |
| **Cockpit → Übersicht** | **Cockpit → Jahr/Gesamt** |
| **Cockpit → Monatsberichte** | **Cockpit → Monat**; Finanz-T-Konto → **Auswertungen → Finanzen** |
| **Komponenten-Dashboards** (im Cockpit) | eigene **Komponenten**-Achse (ein Reiter je Typ) |
| **Auswertungen → Energie** | Jahres-Anteile → **Cockpit → Jahr/Gesamt**; Aggregat-Tabelle → **Auswertungen → Tabelle** |
| **Auswertungen → Investitionen** | **Auswertungen → ROI** |
| **Auswertungen → Energieprofil (Beta)** | Tagessicht → **Cockpit → Tag**; Monats-Analysen (Kategorien, Top-Stunden, typisches Tagesprofil, §51, PR Ø) → **Cockpit → Monat**; Tages-Prognose → **Cockpit → Aussicht**; Roh-Tabelle → **Auswertungen → Tabelle**; Pflege → **Einstellungen → Daten**. *Wochentag-Wochenvergleich entfällt; Tag×Stunde-Heatmap kommt später neu gestaltet zurück.* |
| **Aussichten** (eigener Tab, 5 Sub-Tabs) | **Cockpit → Aussicht** (eine Seite, Horizont-Selektor); Prognose-Genauigkeit → **Auswertungen → Prognose** |
| **Monatsabschluss-Assistent** | **Einstellungen → Daten → Monatsdaten** (ein Formular) |
| **Infothek** (eigener Tab) | **Einstellungen → Infothek** |
| **Sensor-Zuordnung / MQTT-Inbound** (Assistenten) | **Einstellungen → Datenquellen** (eine Fläche) |
| **Einstellungen-Dropdown** | **Einstellungen** als Kachel-Raster |
| **Social-Media-Textvorlage** (Teilen-Symbol ↗ im Cockpit-Kopf) | **Cockpit → Monat → „Teilen"** (seit 4.3.7): Monatstext und Monatskarte für jeden abgeschlossenen Monat, siehe [Monat teilen](#monat-teilen-monatstext-und-monatskarte). Mit v4 war die alte Textvorlage nicht mehr erreichbar und wurde im Juli 2026 zurückgebaut. Das **Teilen mit der Community** ist eine andere Funktion und bleibt (siehe [5. Community](#5-community)). |

---

*Letzte Aktualisierung: 2026-07-31 (v4.0)*
