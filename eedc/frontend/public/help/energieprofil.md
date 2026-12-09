
# eedc Handbuch — Energieprofil

> Dieses Handbuch ist Teil der eedc-Dokumentation.
> Siehe auch: [Teil II: Bedienung](HANDBUCH_BEDIENUNG.md) | [Teil III: Einstellungen](HANDBUCH_EINSTELLUNGEN.md) | [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) | [Prognosen](HANDBUCH_PROGNOSEN.md) | [Berechnungen & Kennzahlen](BERECHNUNGEN.md) | [Glossar](GLOSSAR.md)

---

## Inhaltsverzeichnis

1. [Was ist das Energieprofil?](#1-was-ist-das-energieprofil)
2. [Wo du das Energieprofil in der App findest](#2-wo-du-das-energieprofil-in-der-app-findest)
3. [Voraussetzungen: die richtigen Datenquellen](#3-voraussetzungen-die-richtigen-datenquellen)
4. [Reparatur & Pflege](#4-reparatur--pflege)
5. [Bekannte Fehlerbilder](#5-bekannte-fehlerbilder)
6. [Beziehung zu anderen Auswertungen](#6-beziehung-zu-anderen-auswertungen)

---

## 1. Was ist das Energieprofil?

Das **Energieprofil** ist die feinste zeitliche Auflösung deiner Anlagendaten in eedc: **eine Zeile pro Stunde** und daraus abgeleitet **eine Zusammenfassung pro Tag**. Während das Cockpit auf Monats- und Jahresebene mit Summen arbeitet, hält das Energieprofil fest, *wann an einem Tag* welche Energie geflossen ist — Stunde für Stunde, getrennt nach PV-Erzeugung, Netzbezug, Einspeisung, Batterie, Wärmepumpe, Wallbox und sonstigen Verbrauchern.

Damit ist das Energieprofil die **Datengrundlage fast aller anderen Auswertungen**: Stundenwerte werden zu Tagessummen verdichtet, Tagessummen zu Monatswerten. Wenn im Cockpit oder in den Auswertungen etwas „komisch" aussieht, liegt die Ursache fast immer eine Ebene tiefer — im Energieprofil.

> **Kernidee:** eedc rechnet kWh **als Differenz kumulativer Zählerstände** (wie das HA-Energie-Dashboard), **nicht** durch Aufsummieren von Leistungsmesswerten. Das ist der wichtigste Unterschied, um die Abhängigkeiten und Fehlerbilder dieses Bereichs zu verstehen. Wie eedc die Werte erhebt und verdichtet, steht ausführlich im Hintergrund-Kapitel [Einstellungen → Hintergrund: Energieprofile & Snapshot-Architektur](HANDBUCH_EINSTELLUNGEN.md#9-hintergrund-energieprofile--snapshot-architektur).

---

## 2. Wo du das Energieprofil in der App findest

Früher hatte das Energieprofil einen **eigenen Tab** „Auswertung → Energieprofil (Beta)" mit vier Sub-Reitern (Tagesdetail, Wochenvergleich, Monat, Prognose). In der neuen Oberfläche gibt es diesen Tab nicht mehr. Stattdessen sind seine Darstellungen **dorthin gewandert, wo sie thematisch hingehören** — und nach einem einfachen Grundsatz getrennt:

> **Anzeige ≠ Pflege.** Die *Auswertung* der Stunden- und Tageswerte findest du im **Cockpit** (nach Zeit-Ebene sortiert); das *Pflegen und Reparieren* der Daten liegt gebündelt in den **Einstellungen**.

| Früher (Sub-Tab „Energieprofil (Beta)") | Jetzt |
|---|---|
| **Tagesdetail** (Butterfly-Chart + Stundentabelle) | **Cockpit → Tag** |
| **Monat** (Monats-Reichdarstellungen) | **Cockpit → Monat** |
| **Prognose** (Tagesprognose) | **Cockpit → Aussicht** |
| **Tages-Tabelle** (eine Zeile pro Tag, viele Spalten) | **Auswertungen → Tabelle** |
| **Datenverwaltung / Reparatur** | **Einstellungen → Daten → Energieprofil-Pflege** |
| **Wochenvergleich** | *entfällt* (siehe Hinweis unten) |

### 2.1 Tagesdetail → Cockpit → Tag

Der einzelne Kalendertag mit Stunden-Auflösung. Die **Tag**-Sicht zeigt den Stunden-Verlauf von Erzeugung, Verbrauch und Speicher, eine Tagesbilanz als Kennzahl-Strip und die Stundenwert-Detailtabelle. Datum-Navigation über die Zeit-Leiste. Details: [Bedienung → Cockpit → Tag](HANDBUCH_BEDIENUNG.md#22-tag).

### 2.2 Monats-Analysen → Cockpit → Monat

Die reichhaltigen Monats-Darstellungen des alten Energieprofils sind in die **Monat**-Sicht des Cockpits gehoben — reuse aus demselben Stunden-Bestand, ohne neuen Rechenweg. Neben Kennzahl-Strip und Energiebilanz zeigt die Monat-Sicht:

- **Performance Ratio (Ø Monat)** — als Kennzahl.
- **Erzeugung & Verbrauch nach Kategorie** — eine kompakte Anteils-Leiste über alle Erzeuger- und Verbraucher-Kategorien.
- **Typisches Tagesprofil** — der stündliche Mittelwert von PV und Verbrauch über die Tage des Monats.
- **Top-Stunden** — die stärksten Netzbezugs- und Einspeise-Stunden (Datum + Uhrzeit), nützlich zur Tarif-Optimierung.
- **§51-EEG-Negativpreis** — Stunden mit negativem Börsenpreis, die dabei eingespeiste Energie und der Ø-Börsenpreis.

Details: [Bedienung → Cockpit → Monat](HANDBUCH_BEDIENUNG.md#23-monat).

### 2.3 Tages-Prognose → Cockpit → Aussicht

Die stündliche Tagesprognose (PV vs. Verbrauch vs. Netto mit Ladezustands-Overlay) und die zugehörige Prognose-Stundentabelle liegen in der **Aussicht**. eedc wählt die Prognosebasis (gleicher Wochentag/Tagestyp) und die Wetterquelle automatisch; die gewählte Basis steht als Beschriftung an der Karte. Details: [Bedienung → Cockpit → Aussicht](HANDBUCH_BEDIENUNG.md#25-aussicht) und [Handbuch Prognosen](HANDBUCH_PROGNOSEN.md).

### 2.4 Roh-Tabelle / Tageswerte → Auswertungen → Tabelle

Die tabellarische **Zeile-pro-Tag**-Sicht mit Spalten-Selektor, Monats-Summen-/Durchschnittszeile und den Detail-Spalten (Tages-kWh je Gerät, Peaks, Performance Ratio, Börsenpreis-Spalten …) ist in die **Werte-Werkbank** unter [Auswertungen → Tabelle](HANDBUCH_BEDIENUNG.md#45-tabelle-werte-werkbank) gezogen. Dort wählst du Granularität (Tag/Monat) und Spalten und exportierst bei Bedarf.

> **Vorzeichen der Geräte-Spalten:** positiv = Erzeugung, negativ = Verbrauch. Die Spalte „Stunden verfügbar" (z. B. `20/24`) bleibt die wichtigste Diagnose: zeigt sie dauerhaft weniger als 24, fehlen dir Stunden — ein Hinweis auf Snapshot-Lücken oder ein Datenquellen-Problem. Eine **einzelne** fehlende Stunde in der Home-Assistant-Statistik (Neustart, Update) kostet dagegen keine Energie: eedc rechnet sie wie das HA-Energie-Dashboard, ihre Energie steht in der Stunde danach, und die ist in Stundentabelle und Tagesverlauf als „enthält n Stunden" beschriftet — der Tag bleibt vollständig, auch wenn hier `23/24` steht.

### 2.5 Pflege → Einstellungen → Daten

Datenbestand-Status, Lücken-Nachfüllen (Vollbackfill), Kraftstoffpreis-Backfill und die **Reparatur-Werkbank** liegen unter **Einstellungen → Daten → Energieprofil-Pflege**. Siehe [§4](#4-reparatur--pflege).

> **Aus der alten „Energieprofil (Beta)"-Sicht bewusst nicht übernommen:**
> - der **Wochentag-Wochenvergleich** *entfällt* — der Rückblick „Ø gleicher Wochentag" in der Tag-Sicht deckt den Kern.
> - die **Tag×Stunde-Heatmap** ist vorerst nicht dabei und **kommt später neu gestaltet zurück** (Cockpit → Monat).

---

## 3. Voraussetzungen: die richtigen Datenquellen

Das Energieprofil rechnet nur so gut wie seine zugeordneten Datenquellen. Die Zuordnung pflegst du feld-zentrisch unter **Einstellungen → Datenquellen** ([Teil III §7](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung)). Vier Punkte sind entscheidend:

- **Kumulative kWh-Zähler, keine Leistungssensoren.** Der Aggregator liest ausschließlich fortlaufende kWh-Zählerstände. Ein **Leistungssensor (W/kW)** in einem kWh-Feld liefert physikalisch unmögliche Stundenwerte. Basis der Anlage sind `einspeisung` **und** `netzbezug` — fehlt einer, bleibt der bilanziell gerechnete Gesamtverbrauch leer.
- **`state_class` muss gesetzt sein — HA-LTS ist keine Zeitmaschine.** Home Assistant legt Long-Term-Statistics für einen Sensor **erst ab dem Zeitpunkt** an, an dem dessen `state_class` gesetzt ist. Vorher existieren keine Daten; kein Backfill kann nachholen, was HA nie aufgezeichnet hat.
- **Anschaffungs- und Stilllegungsdatum.** Eine Komponente fließt nur an den Tagen in die Aggregation ein, an denen sie laut Datum aktiv war (gepflegt unter [Einstellungen → Komponenten](HANDBUCH_EINSTELLUNGEN.md#3-komponenten)).
- **PV-Leistung (kWp) und Koordinaten.** `leistung_kwp` ist Voraussetzung für die Performance Ratio und den Ausreißer-Schutz; Standort-Koordinaten brauchst du für Wetter-IST und Strahlungswerte.

> Wie eedc daraus Stunden-, Tages- und Monatswerte macht (Snapshot-Job, Backward-Slot, NULL-Semantik, Zähler-Resets, Ausreißer-Schutz), steht im Hintergrund-Kapitel [Einstellungen → §9](HANDBUCH_EINSTELLUNGEN.md#9-hintergrund-energieprofile--snapshot-architektur). Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) warnt aktiv, wenn eine dieser Voraussetzungen fehlt.

---

## 4. Reparatur & Pflege

Alle Pflege-Funktionen liegen unter **Einstellungen → Daten → Energieprofil-Pflege**. eedc bietet bewusst **keinen** großen „Alles-heilen"-Knopf, sondern gezielte, nachvollziehbare Werkzeuge mit Vorschau — lieber einen konkreten Tag prüfen und reparieren als blind alles überschreiben.

**Verlauf und Protokoll.** Neben der Auswahl (mobil darunter) zeigt die Werkbank den **„Verlauf der letzten … Reparaturen"** — er lebt nur im Speicher und ist nach einem Neustart von eedc leer. Dauerhaft steht jeder ausgeführte Lauf in *Einstellungen → System → Protokolle*, Reiter **Aktivitäten**, Kategorie **„Reparatur"**: welche Operation, für welchen Tag oder Zeitraum, mit welchen Änderungen — auch die Knöpfe im Daten-Checker (**„Tag neu aufbauen"**, **„Aus Home Assistant neu übernehmen"** …), je Lauf eine Zeile. Ein Lauf, der mit einer Fehlermeldung endet, schreibt keine Zeile.

Die **Reparatur-Werkbank** bündelt die Operationen mit ihren echten Bezeichnungen:

- **„Tag neu aggregieren"** — einen einzelnen Tag neu berechnen. Über eine **Alt/Neu-Vorschau** entscheidest du zwischen „aus HA neu laden + neu rechnen" (holt die Snapshots frisch) und „nur neu rechnen" (aus den vorhandenen Snapshots). eedc meldet danach, wie viele **Stunden mit echten Messdaten** verarbeitet wurden — ein ehrlicher Erfolgsindikator, kein pauschales „erledigt". Der Lauf baut **Stundenwerte und Tageszeile** neu; die **Tages-Kennzahlen der Energiebilanz** (Netzbezug, Einspeisung, PV, Speicher) und — seit dem zweiten Paket der HA-Bauform — auch **ihre Stunden** im Tagesverlauf kommen aber, wo er den Tag deckt, aus den **gespeicherten Stundenwerten aus Home Assistant** — einer Kopie der HA-Langzeitstatistik; ebenso der Stunden-Verlauf der Wärmepumpe und, wo die gespeicherten Stundenwerte auch die Wärmepumpe decken, ihr Tageswert im Wärmepumpen-Block. Eine Korrektur in Home Assistant übernimmt der nächtliche Abgleich (02:45) — oder sofort der Knopf **„Gespeicherte Stundenwerte jetzt abgleichen“** (unten). **An einem Tag aus den gespeicherten Stundenwerten aus Home Assistant bzw. den eigenen Zählerständen** schreibt der Lauf die Stundenzeile und die Tageszeile **ohne die Mengen** der Gruppen, die die gespeicherten Stundenwerte decken (PV, Netz und Speicher; Wärmepumpe, E-Mobilität, Sonstiges je nach ihrer eigenen Deckung) — der Tag liest sie aus den gespeicherten Stundenwerten, an *Cockpit → Tag/Monat/Jahr* ändert der Lauf nichts. Neu geschrieben werden Ladestand, Wetter, Preise, Leistungsaufteilung, Zählwerke und die Kennzahlen (Performance Ratio, Einspeisung bei negativem Börsenpreis und Aufteilung der Heimladung aus den gespeicherten Stundenwerten). Die Vorschau sagt das in einer Zeile („Für PV, Netz und Speicher … schreibt der Lauf die Stundenzeile dieses Tages ohne Mengen …"), die Rückmeldung nennt dieselben Gruppen und zählt sie nicht als „ohne Wert"; die Alt/Neu-Tabelle der Stundenwerte zeigt an einem solchen Tag nur die Gruppen, deren Mengen der Lauf auch schreibt. Decken die gespeicherten Stundenwerte einen Tag nicht mehr (Quelle verworfen, Zuordnung entfernt), schreibt der nächste Lauf die Mengen wieder.
- **„Mehrere Tage neu aggregieren"** — ein Datumsbereich (max. 31 Tage). Die Tage werden einzeln verarbeitet und festgeschrieben; ein Abbruch lässt bereits reparierte Tage stehen. Kommt der Lauf vom Knopf **„Tage neu aufbauen“** einer Zeile im Daten-Checker, baut er genau die Tage, die die Zeile nennt (höchstens 31, die jüngsten, alle vor heute) — keinen Tag dazwischen.

> **Tage mit behaltenen Werten bildet eedc nicht immer neu.** Hat ein Feld an einem Tag Werte aus der Zeit vor seinem heutigen Sensor behalten (nach „Bisherige Werte bleiben“ oder nach dem Update auf 4.3.3) und hat eedc für diese Zeit weder Stundenwerte noch Zählerstände des Felds — oder ergäbe ein Neu-Aufbau einen anderen Tageswert als den behaltenen —, lässt „Tag neu aggregieren“ den Tag unverändert und sagt es („Der Tag bleibt unverändert: für «…» hat eedc an diesem Tag behaltene Werte …“, mit dem Lösungsweg). Ein Lauf über mehrere Tage überspringt solche Tage; welche das an deiner Anlage sind, nennt der Daten-Checker in der Zeile „… wird nicht neu gebildet“ ([§4.8n](HANDBUCH_DATEN_CHECKER.md#48n-zaehlerstaende--behaltene-werte)). An diesen Tagen zeigen auch die übrigen Felder, was gespeichert ist — ein Feld, das inzwischen einen anderen Sensor hat, dort also noch die Werte des früheren; die Summe eines Monats kann deshalb vom Vorschlag aus Home Assistant im Monatsabschluss abweichen.

> **Was die Vorschau prüft — und was sie nicht prüft.** Sie stellt deine gespeicherten **Zählerstände** den Werten aus der Home-Assistant-Statistik gegenüber. Meldet sie „keine Änderung", heißt das genau das: An den Zählerständen ändert der Lauf nichts. Es heißt **nicht**, dass der Lauf folgenlos bliebe — die **Stundenwerte** und die **Tageszusammenfassung** baut er aus diesen Zählerständen in jedem Fall neu auf, und darauf schaut die Vorschau nicht. Genau das ist der häufigste Grund, sie zu starten: Wenn die Aggregation einmal ausgesetzt hat, stehen die Zählerstände vollständig da, und trotzdem fehlen dir Stunden. Deshalb nennt die Vorschau zusätzlich, **wie viele der 24 Stunden** für den Tag gespeichert sind — steht dort weniger als 24, trägt der Lauf die fehlenden nach.

> **Performance Ratio nach einem Stillstand über Mitternacht.** War eedc über Mitternacht aus, kennt es für den Tag des Stillstands die
> Einstrahlung nur bis zum Stillstand, während die Erzeugung vollständig aus Home Assistant nachkommt. Die Performance Ratio dieses Tages
> stimmt erst nach „Tag neu aggregieren“ **mit Verbindung zum Wetterdienst** — dann holt eedc die Einstrahlung des ganzen Tages. Ohne
> Verbindung kann derselbe Knopf einen unsinnig hohen Wert ergeben (volle Erzeugung geteilt durch die Einstrahlung nur bis zum Stillstand);
> führe ihn dann später mit Verbindung noch einmal aus.

> **Was Home Assistant nicht mehr führt, bleibt.** Führt Home Assistant eine Stunde eines Zählers nicht mehr (Sensor dort gelöscht oder umbenannt, Statistik für eine Zeit gelöscht, neues Home Assistant nach einem Umzug), behält eedc den gespeicherten Zählerstand dieser Stunde — bei „Tag neu aggregieren" mit frischem Laden, „Tag neu aufbauen", „Tag nachrechnen" und „Aus Home Assistant neu übernehmen". Gelöscht wird ein gespeicherter Stand nur, wenn Home Assistant die Stunde führt, aber keinen Zählerstand für sie hat. Bis 4.3.6 löschte der Lauf auch die Stände, die Home Assistant nicht mehr führt; bei Verbrauchszählern unter *Sonstiges* verschob das den „Verbrauch am Tag" im Block „Zählerstände".

> **Die Reparatur sagt, was sie getan hat — je Komponente.** Nach einem Tages-Lauf steht in der Rückmeldung, für welche der zugeordneten Komponenten ein Wert geschrieben wurde und welche leer geblieben sind („2 von 3 Komponenten neu geschrieben — ohne Wert blieb: Wärmepumpe"). Konnte der Lauf für **keine** Komponente etwas holen, erscheint das als **Hinweis** statt als Erfolg, mit der häufigsten Ursache daneben (kein Leistungssensor zugeordnet, oder die HA-Historie reicht nicht so weit zurück). Vorher meldete der Einzeltag-Lauf immer „OK" und zeigte nur die PV-Tagessumme vor/nach — eine Komponente ohne geschriebenen Wert war davon nicht zu unterscheiden. Der Bereichs-Lauf macht dieselbe Aussage je Tag.

> **Wie weit die Reparatur zurückreicht.** Sie holt die Stunden-Leistungskurve zuerst aus der HA-**Historie** — die hebt Home Assistant standardmäßig nur rund **zehn Tage** auf. Findet sie dort nichts, greift sie auf die **Langzeitstatistik** zurück, denselben Weg wie „Lücken aus HA-LTS nachfüllen". Damit reicht die Tagesreparatur so weit zurück wie deine LTS-Daten, nicht nur zehn Tage (bis v4.0.5 stieg sie für ältere Tage mit „keine Live-/MQTT-Daten gefunden" aus, obwohl der Daten-Checker 90 Tage weit prüft). Geht es trotzdem nicht, nennt die Meldung den Grund: **keine Leistungs-Zuordnung** (Handgriff: [Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung)), **HA nicht erreichbar** oder **HA hat für den Tag selbst nichts** — Letzteres ist keine Fehlfunktion und lässt sich nicht füllen.

> **Was ein Neu-Aggregieren stehen lässt.** Hat Home Assistant für einen Tag **keinen einzigen Leistungswert** mehr — weil sein Verlauf standardmäßig nur rund **zehn Tage** reicht —, dann überschreibt eedc keinen gespeicherten Tag damit. Der tägliche Lauf und der Wetter-Nachzug lassen einen solchen Tag stehen, sobald er Gerätewerte trägt. Das **Speichern eines Monats** (Monatsabschluss) rechnet seit dem Update nach 4.1.2 ohnehin nur noch **fehlende** Tage — und nur solange Home Assistant sie noch im Verlauf hat; einen vorhandenen Tag fasst es nie an. Die **Werkbank** („Tag neu aggregieren", „Mehrere Tage neu aggregieren", ebenso die Knöpfe „Tag neu aufbauen" und „Tage neu aufbauen" im Daten-Checker) holt die Kurve dann aus der **Langzeitstatistik**; hat auch die nichts, bleibt der Tag unverändert, und die Meldung sagt das. Ein Tag **ohne** gespeicherte Gerätewerte wird wie bisher aus den Zählerständen geschrieben.
>
> **Wärmepumpe: Betriebsart bleibt, Leistung kommt neu.** Ein neu geschriebener Tag behält die Betriebsart seiner Stunden
> (unten), die Leistung holt er aber vom **heute** zugeordneten Leistungssensor. Hast du die Leistungs-Zuordnung geändert
> — etwa «Leistung gesamt» entfernt und nur «Leistung Kühlen» zugeordnet —, tragen die Stunden danach nur noch diese
> Leistung. Seit 4.3.7 teilt eedc den Strom eines Tages, dessen Aufteilung aus den gespeicherten Stundenwerten kommt, nur
> nach der Leistung auf, die eine Stunde in ihrer Betriebsart trägt (*Leistung gesamt* jede Stunde, ein Leistungsfeld nur
> die Stunden seiner Betriebsart); der übrige Strom steht unter *nicht aufgeteilt*, und der Daten-Checker nennt diese Tage
> aus den letzten 30 Tagen (*Betriebsart ohne gespeicherte Leistung*). Tage, für die eedc den Strom je Betriebsart selbst mitgeschrieben hat (aus
> Stromzähler und Betriebsmodus), teilt es nach dieser Mitschrift auf; dort spielt die Leistung keine Rolle. Ordne dann wieder
> «Leistung gesamt» zu und baue die Tage neu — das wirkt, soweit Home Assistant den Sensor für diese Tage führt
> ([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md)).
>
> Wird ein Tag neu geschrieben, bleiben außerdem die Werte stehen, die Home Assistant nur aus seinem Verlauf kennt: die **Betriebsart** einer Wärmepumpe oder Klimaanlage (Heizen/Kühlen/Warmwasser) und **Ladestand** und **Strompreis** von Sensoren *ohne* Langzeitstatistik; was HA noch liefert, gewinnt. Ebenso bleiben **Wetter** (Temperatur, Einstrahlung) und **Börsenpreis** (Ø, Minimum, negative Preisstunden) stehen, wenn der Wetter- bzw. Preisdienst beim Neu-Aggregieren nichts liefert — etwa ohne Internet; die Performance Ratio rechnet eedc daraus neu. Liefert er einen Wert, gewinnt der neue. Fehlt einem Tag der Börsenpreis ganz – etwa weil der Preisdienst bei einem großen Import Anfragen abgelehnt hat –, holt eedc ihn nachts um 02:15 nach: bis zu 30 Tage je Nacht, die jüngsten zuerst, nur in die Felder, die leer sind (Börsenpreis je Stunde, Ø, Minimum, negative Preisstunden und die Einspeisung bei negativem Preis – diese nicht an Tagen, deren Stundenwerte vor dem 4. Juni 2026 gespeichert wurden); Tage, für die der Dienst keine Preise hat, bleiben leer. Lehnt der Dienst ab, fragt eedc erst nach der Wartezeit wieder, die er nennt. Findet der Neuaufbau für eine Stunde gar keine Menge mehr (kein Leistungswert, kein Zählerstand), bleibt ihre Zeile mit **Wetter und Börsenpreis** stehen, dazu — wie an jeder neu geschriebenen Stunde — Betriebsart, Ladestand und Strompreis nach der Regel oben; die Mengen der Stunde sind dann leer. Bis 4.3.1 verschwand die Zeile samt diesen Werten (gemessen an einer Kopie: ein Tag mit 24 gespeicherten Stunden hatte danach nur noch 11); so entfernte Stunden kommen nicht zurück. In die Tageswerte (Stundenzahl, Wetter-Tageswerte, Kennzahlen) geht eine solche Stunde nicht ein; die Vorschau von „Tag neu aggregieren“ zählt sie als gespeicherte Stunde.
>
> **Bis einschließlich v4.1.0** schrieb eedc solche Tage mit leerer Kurve neu — bei jedem Speichern eines Monats für alle Tage älter als die Aufbewahrung. **Rückweg:** Die **Gerätewerte** holt „Mehrere Tage neu aggregieren" aus der Langzeitstatistik zurück, soweit sie den Tag kennt. Die **Betriebsart** kennt die Langzeitstatistik nicht — so verlorene Stunden kommen nur über eine eedc-Sicherung von vorher zurück.
- **„Gespeicherte Stundenwerte jetzt abgleichen"** — gleicht die gespeicherten Stundenwerte aus Home Assistant, aus denen die Tages- und Monats-Kennzahlen der Energiebilanz kommen, sofort mit der HA-Langzeitstatistik ab: derselbe Lauf wie nachts um 02:45. Gebraucht wird er **nach einer Korrektur in Home Assistant** (Einstellungen → Werkzeuge → Statistik → „Summe anpassen"; in älteren Home-Assistant-Versionen unter Entwicklerwerkzeuge → Statistik), statt bis zur Nacht zu warten. Der nächtliche Lauf protokolliert jede Nacht je Anlage mit gespeicherten Stundenwerten aus Home Assistant eine Zeile in *Einstellungen → System → Protokolle* (Reiter **Aktivitäten**, Kategorie **„Scheduler-Jobs"**) — auch wenn nichts abweicht („Kanalstatistik: Konsistenzlauf — alle Abschnitte stimmen mit HA überein", mit der Zahl der geprüften Abschnitte; konnte eedc Abschnitte nicht vergleichen — etwa weil Home Assistant den Sensor nicht kennt —, steht dort „… — 8 von 12 Abschnitten stimmen mit HA überein", und die Details nennen die nicht verglichenen mit Grund). Die Rückmeldung nennt, wie viele Abschnitte geprüft wurden, wie viele übereinstimmen, welche eedc nicht vergleichen konnte (mit Grund) und welche ab welcher Stunde neu gespiegelt sind; ohne gespeicherte Stundenwerte aus Home Assistant (Standalone) sagt sie das. Stundenwerte und Tageszeile baut er nicht neu — dafür ist „Tag neu aggregieren" da.
- **„Werte vor dem Sensorbeginn verwerfen"** — für den Fall, dass du einem Feld (zum Beispiel der Einspeisung oder der Erzeugung eines PV-Strangs) einen **neuen Sensor** zugeordnet hast und der alte vorher falsche Werte geliefert hat. Du wählst **ein** Feld — angeboten werden nur Felder, denen nacheinander verschiedene Sensoren zugeordnet waren — und einen Zeitpunkt; vorbelegt ist der Beginn des neuen Sensors. Verworfen werden die Werte des alten Sensors vor diesem Zeitpunkt, und zwar **nur dieses Feldes**:
  - im **HA-Spiegel** die Stunden des alten Sensors — der alte Sensor bleibt als Herkunft mit dem Vermerk „verworfen am“ stehen;
  - in den **Stunden- und Tageswerten** nur der Wert dieses Feldes (bei Einspeisung und Netzbezug dazu die Stundenspalte; bei „PV gesamt“ die daraus auf die Geräte verteilten Tageswerte — die PV-Stundenspalte trägt auch die Zähler der einzelnen Erzeuger und bleibt). Wetter, Prognosen, Preise, Betriebsart, Ladestand und die anderen Geräte bleiben stehen, ebenso die daraus gerechneten Stundenwerte (zum Beispiel der Hausverbrauch der Stunde) und die Leistungswerte eines Geräts, die von seinem eigenen Leistungssensor kommen. **Was eedc aus dem Feld gerechnet hat, rechnet es nicht neu:** an den Tagen davor zeigen *Cockpit → Tag* und die Tageswerte weiter **Überschuss, Defizit, Hausverbrauch, Direktverbrauch und die Tagesspitzen**, die mit den Werten des alten Sensors gerechnet sind, während das Feld selbst leer steht; ebenso bleiben die **Monatspreise aus Stundenpreisen** (gewichteter Ø-Preis von Netzbezug und Eigenverbrauch) mit den Mengen des alten Sensors gewichtet.
  - **Monate mit Abschluss bleiben unberührt** — ihre Zahlen kommen aus dem Monatsabschluss.

  Die **Vorschau** nennt vorher den alten Sensor mit Zeitraum und Zahl der Stunden, die Tage, an denen das Feld Werte trägt, die Monate mit Abschluss und die Tage, die danach **keinen Wert dieses Feldes** mehr haben. Gehört das Feld zur Energiebilanz (Einspeisung, Netzbezug, PV, Speicher) und gibt es Tage, die **nur die gespeicherten Stundenwerte aus Home Assistant** tragen (etwa die Zeit vor der Einrichtung von eedc, ohne eigene Stunden- und Tageswerte), nennt die Vorschau sie getrennt — auch in Monaten mit Abschluss: an diesen Tagen gilt das Feld danach als **nicht erfasst**, die übrigen Felder bleiben (die Energiebilanz des Tages kommt weiter aus den gespeicherten Stundenwerten; Kennzahlen, die das Feld brauchen, zeigen „–“ statt 0). **Es gibt keinen Rückweg:** die verworfenen Werte sind danach weg. Zwei Grenzen, die du kennen solltest: „Tag neu aggregieren“ für einen Tag davor rechnet ihn aus den gespeicherten Zählerständen neu — auch mit den Werten des alten Sensors; und ordnest du später wieder den **alten** Sensor zu, holt eedc dessen Werte vor dem Zeitpunkt **nicht** zurück — eine verworfene Zeit bleibt verworfen (bis 4.3.1 holte eedc sie dann aus Home Assistant zurück in den HA-Spiegel).

  **Verzeichnete Sensorwechsel dieses Feldes** (die Antwort „Bisherige Werte bleiben" im Dialog „Was soll mit den bisherigen Werten geschehen?" und Einträge „Zähler getauscht") bis zur ersten Stunde ab dem gewählten Zeitpunkt hebt die Operation mit auf — danach rechnet eedc für dieses Feld, als hätte es den Wechsel nicht gegeben; spätere Einträge bleiben. Anders als die Antwort „Daten vor der Änderung löschen" beim Wechsel holt sie keine Geschichte des neuen Sensors aus Home Assistant nach ([Einstellungen §7.7c](HANDBUCH_EINSTELLUNGEN.md#77c-was-passiert-wenn)).

  **Seit 4.3.3 zwei Formen.** Trägt das Feld **behaltene Werte** aus der Zeit vor dem Beginn der Statistik seines Sensors aus Home Assistant (nach „Bisherige Werte bleiben“ oder nach dem Update), heißt die Operation in der Vorschau **„Behaltene Werte löschen“**: der Zeitpunkt ist fest der Beginn dieser Statistik, und sie wirkt wie „Daten vor der Änderung löschen“ im Dialog — danach gilt der zugeordnete Sensor, und führt Home Assistant für ihn ältere Statistik, übernimmt eedc sie im Hintergrund. Sonst wirkt sie wie oben beschrieben. In **beiden** Formen bildet eedc Tage, an denen sich das Feld einen Tageswert mit einem anderen Feld desselben Geräts teilt (etwa Netz- und PV-Ladung eines E-Autos), danach neu, wenn sich dabei kein anderer Wert ändert; die Vorschau nennt diese Tage, der Fortschritt das Ergebnis.

  **Kein Fall dafür** ist ein Zählertausch, den Home Assistant selbst überbrückt (derselbe Sensor zählt nach einem Reset weiter) — dann gibt es keinen alten Sensor, dessen Werte zu verwerfen wären. Ebenso wenig gibt es ein „alles vor einem Datum löschen“ über alle Felder.
- **„Werte eines Felds vor einem Zeitpunkt verwerfen"** — für **ein** Feld alle Werte vor einem frei gewählten Zeitpunkt verwerfen, als wäre seine Quelle erst ab dann zugeordnet; anders als die Operation darüber für **jedes** zugeordnete Feld mit Zähler oder Stand, auch ohne Sensortausch. **Seit 4.3.3** gilt sie bei einem Sensor aus Home Assistant nur für die Zeit **vor** der ersten Stunde seiner Statistik: innerhalb dieser Statistik zeigt eedc, was Home Assistant führt, und verwirft nichts — die Vorschau lehnt ab und nennt den Weg in Home Assistant (Statistik unter Einstellungen → Werkzeuge → Statistik berichtigen oder einen Template-Helfer anlegen, der erst ab dem gewünschten Zeitpunkt zählt, und ihn zuordnen). Für MQTT-Felder gilt sie wie bisher. Anlass ist etwa ein MQTT-Zähler, dessen erste Werte nicht stimmen. Beginnt bei einem Sensor aus Home Assistant die Summe neu, während der Stand weiterläuft (Meldung „Zählerstand springt“ an den gefahrenen Kilometern), liegt der Weg in Home Assistant („Summe anpassen“, [Daten-Checker, Lösungsweg](HANDBUCH_DATEN_CHECKER.md#ha_zaehlerstand_springt)). Du wählst unter **„Feld"** das Feld, unter **„Verwerfen vor (Tag)"** den Tag und unter **„Uhrzeit"** die volle Stunde; vorbelegt ist der Beginn der jüngsten Quelle, ein Zeitpunkt in der Zukunft geht nicht. Dann **„Plan erstellen"**, die Vorschau lesen, **„Operation ausführen"**.
  - **Was weg ist** (nur dieses Feld, nur vor dem Zeitpunkt): seine Stunden in den gespeicherten Stundenwerten aus Home Assistant, seine Zählerstände (bei MQTT auch die gespeicherten Rohwerte), sein Wert in den Stunden- und Tageswerten — **auch in Monaten mit Monatsabschluss** — und verzeichnete Sensorwechsel dieses Felds bis zur ersten Stunde ab dem Zeitpunkt. Was eedc aus ihm ableitet (etwa den PV-Anteil der Heimladung), rechnet es für diese Zeit ohne seine Werte neu. Die Quelle des Felds teilt eedc am Zeitpunkt: der Teil davor bleibt als Herkunft mit dem Vermerk „verworfen am“ stehen, ab dem Zeitpunkt zählt dieselbe Quelle weiter.
  - **Was bleibt:** Wetter, Börsen- und Kraftstoffpreise, Prognosen und die **eingetragenen Monatswerte** — die Vorschau nennt die Monate (was eedc aus den Tagen bildet — Überschuss, Defizit, Vollzyklen, Performance Ratio, Spitzen-Netzbezug —, bildet es aus den neuen Tagen neu); soll ein Monat zu den verbliebenen Werten passen, änderst du ihn unter Einstellungen → „Daten“ → „Monatsdaten“ von Hand. Die Werte der anderen Felder bleiben, mit zwei Ausnahmen: den Tag des Zeitpunkts bildet eedc für alle Felder neu (siehe „Danach“), und an den übrigen Tagen, die eedc neu bildet, ändert sich an ihnen, was dort auch „Tag neu aggregieren“ ändern würde.
  - **Danach** bildet eedc die betroffenen Tage im Hintergrund neu. Vor dem Zeitpunkt zeigt das Feld „—“. Die erste Stunde ab dem Zeitpunkt zählt ihren Zuwachs, wenn eedc den Zählerstand genau am Zeitpunkt hat (gemessen: Tag des Zeitpunkts 30,36 → 31,68 kWh, gleich Home Assistant); sonst zeigt sie „—“, und die Vorschau sagt es vorher. Ein **Stand-Feld** (Gas, Wasser, Öl) zählt ab dem Zeitpunkt; der Tag davor zeigt „—“ (gemessen an einem Gaszähler: 12, 12, 5 → —, 9,5, 5,0). Gehört das Feld zur Energiebilanz, ändert sich an denselben Tagen mit, was eedc daraus rechnet (etwa Eigenverbrauch, Hausverbrauch, Überschuss). Den **Tag des Zeitpunkts** bildet eedc für alle Felder neu — aus der Statistik von Home Assistant bzw. den gespeicherten Zählerständen —, bei jeder Quelle (Home Assistant oder MQTT) und auch bei 00:00 Uhr; Werte anderer Felder können sich an diesem Tag ändern (bei der Uhrzeit 23:00 nur, wenn die Tageswerte dieses Tages das Feld tragen). Ein Feld aus Home Assistant mit Tageswert (etwa Einspeisung) zeigt dort den ganzen Tag, wie Home Assistant ihn führt — auch die Stunden vor der gewählten Uhrzeit. Die Vorschau sagt es.
  - **Die Zeit davor kommt nicht zurück:** Home Assistant behält seine Statistik, aber weder das Nachfüllen noch „Aus Home Assistant neu übernehmen“, „Tag neu aggregieren“ oder die nächtlichen Läufe holen sie wieder — auch nicht, wenn das Feld später wieder diesen Sensor bekommt. Bei MQTT sind die verworfenen Werte nicht wiederholbar. **Es gibt keinen Rückweg** außer einem Vollbackup von vorher (*Einstellungen → System → Backup*; „Vorher Vollbackup herunterladen“ steht neben „Operation ausführen“).
  - **Nicht angeboten bzw. abgelehnt:** Leistungssensoren (W) — sie haben keinen Zähler. Würde der Neuaufbau eines Tages vor dem Zeitpunkt den Wert eines Felds aus Home Assistant wieder aus dessen Statistik schreiben — an Tagen, die die gespeicherten Stundenwerte aus Home Assistant für dieses Feld nicht ganz decken (etwa am ersten Tag seiner Statistik), und beim Strom von Wärmepumpe und sonstigen Geräten —, lehnt die Vorschau ab und nennt die Tage. Dann bleibt der Weg, den Wert in Home Assistant zu berichtigen (Einstellungen → Werkzeuge → Statistik → „Summe anpassen“) und ihn mit „Aus Home Assistant neu übernehmen“ zu übernehmen.
- **Tage aus den gespeicherten Stundenwerten aus Home Assistant in Werkbank und Daten-Checker** (zweites Paket der HA-Bauform). Decken die gespeicherten Stundenwerte aus Home Assistant einen Tag, kommen seine Mengen **und Stunden** aus Home Assistant — wie im HA-Energie-Dashboard. „Tag neu aggregieren" baut dort die gespeicherten Stundenwerte neu, ändert aber diese Zahlen nicht; eine falsche Zahl korrigierst du in Home Assistant (Einstellungen → Werkzeuge → Statistik → „Summe anpassen"; in älteren Home-Assistant-Versionen unter Entwicklerwerkzeuge → Statistik) und übernimmst sie mit **„Gespeicherte Stundenwerte jetzt abgleichen"**. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) prüft an solchen Tagen „mehr Einspeisung als Erzeugung" mit den Werten aus den gespeicherten Stundenwerten; „vor dem Umbau gerechnet (keine Regelmarke)" zählt nur Tage aus den eigenen Stundenwerten und sagt dann **„k von n Bestandstagen"**; die Spitzen-Prüfung (Counter-Spike, Doppelerfassung) schaut nur auf diese Bestandstage — einen Sprung in der HA-Statistik meldet „Zählerstände – Sprung in Home Assistant" ([§4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)). Ein solcher Tag ist der **Kalendertag** (0–24 Uhr, wie im Energie-Dashboard), seine Stunden sind als Bereich beschriftet („11–12"); Tage aus den eigenen Stundenwerten bleiben, wie sie gespeichert sind (23 Uhr des Vortags bis 23 Uhr). **Ohne Home Assistant** (Standalone, MQTT) füllt eedc die eigene Summe eines Zählers aus seinen gespeicherten Zählerständen nach — auch aus Reihen mit einem Stand je Tag (dann stimmen die Tage, die Stunden zeigen eine Spanne; siehe den nächsten Absatz). **Seit 4.3.3** prüft der Daten-Checker an solchen Tagen, ob die gespeicherten Stundenwerte noch mit dem übereinstimmen, was Home Assistant heute führt (etwa nach „Summe anpassen“): eine Abweichung nennt die Zeile „gespeicherte Stundenwerte weichen ab … von Home Assistant ab“ mit **„Aus Home Assistant neu übernehmen“**; ohne Knopf gleicht eedc das nachts von selbst ab. Führt Home Assistant einen Teil der gespeicherten Stunden nicht mehr (Sensor umbenannt, Stunden dort gelöscht), behält eedc sie und zeigt sie weiter — die Auskunft „Home Assistant führt … nicht mehr“ sagt es, ohne Knopf.

  **Stunden ohne Langzeitstatistik.** Wo die Langzeitstatistik von Home Assistant für eine Stunde nichts hat, nimmt eedc seine eigenen gespeicherten Stundenstände dieses Zählers — aber nur für die Zeit vor dem ersten Wert aus Home Assistant, nicht für Lücken mittendrin, und ein späterer Abgleich mit Home Assistant ersetzt diese Stunden nicht. Liegen von einem Zähler nur Stände um Mitternacht vor, stimmen die Tagesmengen; die Stundenansicht zeigt den Tag als eine Spanne ohne Verteilung auf die Stunden.

  **Der laufende Tag ohne Langzeitstatistik** (Standalone, MQTT, MQTT-Geräte neben Home Assistant): auch heute nimmt eedc die Tagesmenge eines Geräts aus seinen Zählerständen — vom Tagesbeginn bis zum letzten gespeicherten Stand —, nicht aus der Leistungskurve. Bis v4.2.1 zeigte der laufende Tag (und damit der laufende Monat) für heute die aufsummierte Leistung, etwa 2,0 statt 2,75 kWh an der Wärmepumpe; erst am Folgetag kam der Zählerwert.
- **„Lücken aus HA-LTS nachfüllen"** (Vollbackfill) — ergänzt **nur fehlende** Tage aus den HA-Long-Term-Statistics. **Bestehende Tage bleiben unverändert** — es gibt bewusst keinen Overwrite-Modus. Sinnvoll nach Erstinstallation, längerem Stillstand oder einer Datenquellen-Änderung.
- **„Kraftstoffpreise nachpflegen"** — trägt fehlende Benzin-/Dieselpreise (EU Weekly Oil Bulletin) für die E-Auto-Ersparnis nach; strikt additiv.
- **„Wetterreihe nachziehen"** — holt Globalstrahlung, Sonnenstunden und Ø Temperatur **aller abgeschlossenen Monate** von der Wetterquelle, die an der Anlage eingestellt ist. **Die einzige Pflege-Operation, die absichtlich ersetzt** — und darum die einzige, deren Vorschau die Zahl der betroffenen Monate *und* die der überschriebenen nennt, bevor etwas passiert.

> **Wofür es sie gibt.** Eine Monats-Wetterreihe muss auf **einem Lineal** stehen. Open-Meteo und Bright Sky (DWD) messen Sonnenstunden nicht gleich — für denselben Monat und Ort 380 h gegen 232 h, also fast das Doppelte; bei der Globalstrahlung sind es 12–16 %. Wer seine Monate teils importiert und teils über den Knopf im Monatsabschluss geholt hat, trägt eine gemischte Reihe, und ein Jahresvergleich daraus sagt etwas über die Quelle statt über die Sonne. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#425-wetterwerte-fehlende-monatswerte) nennt die betroffenen Monate.
>
> **Der laufende Monat bleibt draußen.** Die Wetter-Archive liefern ihn erst ein paar Tage nach Monatsende vollständig; ein halber Monat, als ganzer festgeschrieben, wäre eine falsche Zahl, die danach feststeht.
>
> **Die Ø Temperatur kommt weiter aus deiner eigenen Messreihe**, wenn es sie gibt — der Wetterdienst ist für sie die letzte Stufe, nicht die erste. Ein Nachzug, der das nicht täte, ersetzte deine Messung durch einen Regionalwert.
>
> **Ein langjähriges Mittel wird nie geschrieben.** Antwortet kein messendes Archiv, bleibt der Monat unberührt und die Vorschau nennt die Zahl. Ein Durchschnitt über viele Jahre machte ein schwaches Jahr unsichtbar — also genau das, was diese Funktion sichtbar machen soll.
>
> **Für reine Lücken brauchst du sie nicht:** einmal täglich füllt eedc von allein, was in einem abgeschlossenen Monat fehlt — **nur** Lücken, nie etwas Vorhandenes.

**Die Knöpfe des Daten-Checkers sind Werkbank-Operationen** (Plan → Vorschau → Ausführen). Vier sind dazugekommen; die Werkbank bietet drei davon zur Auswahl an, die vierte entsteht nur am Befund:

- **„Temperatur aus Messung übernehmen"** — trägt die Ø Temperatur in Monate ohne Wert ein, aus deinen eigenen Messwerten (Stundenmittel, sonst Tages-Min/Max), ohne Netzabruf; gepflegte Werte bleiben unberührt. Die Vorschau nennt die Monate, die die Messreihe erreicht.
- **„Messwerte ohne Monatszeile entfernen"** — nur hier in der Werkbank: entfernt die Messwerte einzelner Geräte eines Monats, dessen Zählerzeile fehlt (Monat auswählen). Endgültig; sind Zählerstände darunter, sagt die Vorschau, dass der Folgemonat dann gegen den vorletzten Stand rechnet. Hat der Monat noch eine Zählerzeile, sagt die Vorschau „nichts zu tun" — dann gehört er über „Monatsdaten löschen". Am Befund im Daten-Checker steht stattdessen „Monat erfassen".
- **„Aus Home Assistant neu übernehmen"** — gleicht die Zählerstatistik eines Tages mit Home Assistant ab und baut den Tag danach auf (Tag auswählen); wirksam, wenn du dort korrigiert hast. Die Vorschau fragt Home Assistant nicht, sie nennt die Zähler aus den gespeicherten Stundenwerten aus Home Assistant und ihre letzte gespeicherte Stunde. Ein Lauf schreibt **eine** Zeile „Reparatur" ins Protokoll.
- **„Wert in nicht geführtem Feld entfernen"** — der Knopf „Wert entfernen" eines Befunds (nicht in der Auswahl der Werkbank): entfernt einen gespeicherten Wert aus einem Feld, das das Gerät nicht führt, in allen Monaten; endgültig. Ist das Feld am Gerät vorgesehen, sagt die Vorschau „nichts zu tun".

**„Details in der Werkbank"** im Vorschau-Kasten des Daten-Checkers öffnet die Werkbank mit genau diesem Plan (Adresse `…&plan=<id>`) — mit Hinweisen und Verlauf; ausführen kannst du ihn dort oder im Daten-Checker.

Der **Gefahrenbereich** „Energieprofil-Daten löschen" entfernt Stunden- und Tageswerte (Monatsdaten bleiben erhalten). Der Scheduler holt die **Messwerte** anschließend aus der HA-Langzeitstatistik zurück — **aber nur so weit, wie deine HA-Statistik reicht**; nach einem Recorder-Purge, Sensor-Umbau oder einer Neuinstallation ist sie oft kürzer als dein gepflegtes Profil, und ältere Tage bleiben dann weg. Die **aufgezeichneten PV-Prognosen** (`pv_prognose_final_kwh` und die Solcast-/ML-Werte, Grundlage des Genauigkeits-Vergleichs) sind Aufzeichnungen eines vergangenen Zeitpunkts — sie lassen sich nicht neu berechnen und sind endgültig verloren. Ebenso die **Betriebsart** einer Wärmepumpe oder Klimaanlage für alle Tage, die Home Assistant nicht mehr im Verlauf hat (Standard rund zehn Tage) — sie steht nur in diesen Stundenwerten. Nur nutzen, wenn ein Neuaufbau wirklich gewollt ist.

Vollständige Beschreibung der Pflege-Kachel: [Einstellungen → §5.2 Energieprofil-Pflege](HANDBUCH_EINSTELLUNGEN.md#52-energieprofil-pflege).

<!-- [T20-Review] Eingehender Querverweis: HANDBUCH_PROGNOSEN.md verlinkt aktuell auf den alten
     Anker `HANDBUCH_ENERGIEPROFIL.md#6-die-reparatur-werkzeuge`. Der existiert in dieser V4-Fassung
     nicht mehr (neuer Anker: `#4-reparatur--pflege`). Beim R2a-Umschreiben von HANDBUCH_PROGNOSEN
     den Link auf `#4-reparatur--pflege` (oder direkt auf HANDBUCH_EINSTELLUNGEN.md#52-energieprofil-pflege)
     repointen. Beide Dateien fahren im selben Flip-Push-Zug aus → kein Live-Bruch, solange gemeinsam
     gepusht. -->

---

## 5. Bekannte Fehlerbilder

| Symptom | Ursache | Was tun |
|---------|---------|---------|
| **Tage/Stunden fehlen, „X/24"** | Sensor hatte (noch) keine `state_class`; HA-LTS reicht nicht so weit zurück | `state_class` setzen — danach läuft die Erfassung ab *jetzt*. Rückwirkend ist nichts zu retten. |
| **Verbrauchsspalte leer** | `einspeisung` oder `netzbezug` nicht zugeordnet | Beide Basis-Felder unter [Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung) ergänzen. |
| **Unmöglich hohe Stundenwerte** | Leistungssensor (W/kW) in kWh-Feld, oder Zähler-Sprung nach HA-Neustart | Richtigen kumulativen kWh-Zähler zuordnen; betroffenen Tag neu aggregieren. eedc kappt nur **PV und Einspeisung in den eigenen Stundenwerten** (Tage ohne gespeicherte Stundenwerte aus Home Assistant); an Tagen aus den gespeicherten Stundenwerten aus Home Assistant übernehmen Stunden, Tages- und Monats-Kennzahlen die HA-Statistik **ohne Deckel**, wie das Energie-Dashboard von Home Assistant. Ein Sprung aus HA wird deshalb in HA korrigiert (Einstellungen → Werkzeuge → Statistik → „Summe anpassen“; in älteren Home-Assistant-Versionen unter Entwicklerwerkzeuge → Statistik); der nächtliche Abgleich übernimmt die Korrektur, sofort geht es mit **„Gespeicherte Stundenwerte jetzt abgleichen“** (§4). Der Daten-Checker benennt den Sprung ([§4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)). |
| **HA und eedc zeigen leicht andere Tageswerte** | Drift zwischen den beiden Aggregator-Pfaden oder Slot-Versatz | Meist harmlos; bei größerer Abweichung Tag neu aggregieren. Der Daten-Checker protokolliert auffällige Tage. |
| **PV doppelt gezählt** | Gerät unter zwei Komponenten-Schlüsseln geschrieben (Altbestand) | In aktuellen Versionen behoben (ein eindeutiger Schreiber pro Komponente). Bei Altbeständen betroffene Tage neu aggregieren. |
| **E-Auto + Wallbox doppelt** | Die Wallbox misst bereits die Ladung des E-Autos | E-Auto als „Kind" der Wallbox verknüpfen (Parent-Child, [Einstellungen → §3.1](HANDBUCH_EINSTELLUNGEN.md#31-parent-child-beziehungen)) — dann wird es nicht zusätzlich gezählt. |

> **Der Daten-Checker als Frühwarnsystem.** Mehrere Kategorien beziehen sich direkt aufs Energieprofil (Zähler-Abdeckung, Plausibilität der Stundenwerte, Datenquelle-Drift im HA-Betrieb) und tragen bei einem Befund am betroffenen Tag den Knopf „Tag neu aufbauen" (mit Vorschau, dann „Anwenden"). Details: [Handbuch Daten-Checker](HANDBUCH_DATEN_CHECKER.md).

---

## 6. Beziehung zu anderen Auswertungen

Das Energieprofil ist die Wurzel des Datenbaums — stimmt es, stimmen die darüberliegenden Ebenen meist von selbst:

- **→ Cockpit → Monat:** Autarkie, Eigenverbrauch, Grundbedarf, Batterie-Wirkungsgrad, Performance Ratio, Kategorien-Anteile, Top-Stunden und §51-Negativpreis werden direkt aus den Stunden-/Tageswerten des Monats gebaut.
- **→ Monatsabschluss (Rollup):** Aus den Tageszusammenfassungen entstehen **fünf** aggregierte Monatsfelder (Überschuss, Defizit, Batterie-Vollzyklen, Performance Ratio, Peak Netzbezug). Die komponentenweisen kWh werden **nicht** in die `Monatsdaten` gespiegelt — die gerätbezogenen Monatswerte für Cockpit und ROI kommen aus einer **getrennten** Datenquelle (`InvestitionMonatsdaten`). Grundsatz: `Monatsdaten` = Zählerwerte, `InvestitionMonatsdaten` = Komponenten-Details.
- **→ Prognosen / Genauigkeits-Tracking:** Die **IST-Werte** für den Prognosen-Vergleich und den Lernfaktor stammen aus dem Energieprofil (PV-Tagessumme). Fehlt hier die Zähler-Abdeckung, kann eedc keine Prognose-Genauigkeit berechnen. Siehe [Handbuch Prognosen](HANDBUCH_PROGNOSEN.md).

> **Merksatz:** Bei Auffälligkeiten zuerst hier schauen — und bei Bedarf gezielt einen Tag neu aggregieren, statt an den abgeleiteten Werten zu drehen. Die zugrunde liegende Rechen-Mechanik (Snapshot-Architektur, Backward-Slot, Aggregationsregel) ist im Hintergrund-Kapitel [Einstellungen → §9](HANDBUCH_EINSTELLUNGEN.md#9-hintergrund-energieprofile--snapshot-architektur) und in den [Berechnungen](BERECHNUNGEN.md) beschrieben.

---

*Letzte Aktualisierung: 2026-07-25 (v4.0)*
