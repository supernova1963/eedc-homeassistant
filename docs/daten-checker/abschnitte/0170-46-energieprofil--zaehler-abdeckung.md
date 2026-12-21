<!-- anker: 46-energieprofil--zaehler-abdeckung -->
### 4.6 Energieprofil – Zähler-Abdeckung <a name="46-energieprofil--zaehler-abdeckung"></a>

> **Variantenhinweis:** Im **HA Add-on** sind die Zähler Sensoren aus Home Assistant (`sensor.…`) mit
> `state_class: total_increasing`. Im **Standalone-Betrieb** sind sie kumulative MQTT-Topics
> (`eedc/<anlage>/inv/<id>/<feld>`). Die Prüfung ist in beiden Fällen dieselbe — sie schaut, ob in der
> Datenquellen-Zuordnung je Komponente ein kWh-Zähler eingetragen ist.

**Was wird geprüft:** Welche kumulativen kWh-Zähler sind in der Datenquellen-Zuordnung der Anlage gesetzt? Ohne sie bleibt
das Energieprofil für die betroffenen Komponenten leer — und damit Prognose-IST, Lernfaktor und die Monatsauswertungen aus
dem Energieprofil. Live-Anzeigen aus den Leistungs-Sensoren (W) funktionieren weiter, ergeben aber keine Energiemengen.

> **Die teuerste Folge betrifft Speicher und PV.** Der bilanzielle Gesamtverbrauch einer Stunde entsteht als
> PV + Netzbezug − Einspeisung − Speicher (= Eigenverbrauch + Netzbezug direkt + Netzstrom über den Speicher). Fehlt einer dieser Anteile, wird er als **0**
> gerechnet: die Stunde bleibt nicht leer, sondern fällt **zu niedrig** aus — und sieht dabei plausibel aus. Daran hängt
> die **Grundlast** (Median der Nachtstunden 0–5 Uhr) und mit ihr die Monatsansicht im Cockpit, der **Monatsbericht** und
> der HA-Sensor `eedc_grundlast_kw`. Typisches Bild bei fehlendem Speicher-Zähler: die Grundlast steht im Sommer nahe
> null und steigt scheinbar von selbst, je weniger der Akku die Nacht trägt.
>
> **Nur diese zwei Komponententypen sind betroffen.** Wärmepumpe, Wallbox und E-Auto stehen nicht in dieser Formel — sie
> sind Teil des Gesamtverbrauchs. Ein fehlender Zähler an ihnen lässt ihre eigenen Auswertungen leer, verfälscht aber
> weder Gesamtverbrauch noch Grundlast (nur der **Restverbrauch** = Gesamtverbrauch − separat erfasste Verbraucher wird zu
> hoch).

**Erwartete Zähler je Komponententyp:**

| Komponententyp | Erwartete kWh-Zähler-Felder |
|---------------|------------------------------|
| PV-Module, Balkonkraftwerk | `pv_erzeugung_kwh` |
| Speicher | `ladung_kwh`, `entladung_kwh` |
| Wärmepumpe | `stromverbrauch_kwh`; mit «Getrennte Strommessung» stattdessen `strom_heizen_kwh` und `strom_warmwasser_kwh` (an einer Split-Klimaanlage nur Heizen) |
| Wallbox, E-Auto | `ladung_kwh` |
| Sonstiges | das Zählerfeld seiner Kategorie (Verbraucher, Erzeuger, Abgabe an Dritte); ein Verbrauchszähler (Gas, Wasser, Heizöl) wird übersprungen |
| Wechselrichter | (keine — wird übersprungen) |

> **Was hier „zugeordnet“ heißt — auch MQTT.** Ein Feld trägt einen Zähler, wenn
>
> 1. ihm ein **Sensor aus Home Assistant** zugeordnet ist, **oder**
> 2. dafür **Zählerstände per MQTT ankommen**.
>
> Hast du für ein Feld ausdrücklich **«Keine»** gewählt, bleibt das deine Absage — sie schlägt beides.
>
> ⚠ **Entscheidend ist der Messwert, nicht der Eintrag.** Ein Feld, das auf MQTT steht, weil eedc das beim Einrichten als
> Grundeinstellung gesetzt hat, gilt nicht automatisch als versorgt — eedc sieht nach, ob auf dem Topic tatsächlich etwas
> angekommen ist. **Das Fenster ist eine Woche:** Bleibt ein Befund stehen, obwohl du per MQTT publizierst, kam auf diesem
> Topic seit über sieben Tagen nichts an. Dann prüfe deinen Publisher, nicht die Zuordnung.

> **Am „—“ in der Tagesansicht im Cockpit steht das Symbol „siehe Daten-Checker“, wenn ein Befund den Fall nennt; der
> Befund nennt den Grund.** Drei Lagen führen zu einem „—“, und nur die erste ist eine Aufgabe für dich: *kein Zähler
> zugeordnet* · *Zähler zugeordnet, aber für diesen Tag liegen keine Zählerstände vor* · *der Zähler ist an diesem Tag
> zurückgesprungen*. Der mittlere Fall ist der Regelfall kurz nach einer Zuordnung:
> Der **Monats**wert steht da, weil er aus der Langzeitstatistik von Home Assistant kommt — **Tages**werte entstehen erst
> ab der Zuordnung. Für einen Tag ohne Zählerstände bildet eedc keinen Tageswert.

> **Wer hier ausgenommen ist:** **Split-Klimaanlagen** (Wärmepumpenart *Luft-Luft*) werden nicht nach Wärme gefragt, eine
> **Brauchwasser-Wärmepumpe** nicht nach Heizwärme. Das **E-Auto** wird für den Ladezähler übersprungen, wenn eine
> **Wallbox mit eigenem kWh-Zähler** in Betrieb ist (dort wird die Heimladung geführt; für die PV-Ladung als Zusatzfeld
> genügt eine Wallbox), oder wenn es als **Dienstwagen** markiert ist. Stillgelegte und inaktive Komponenten
> zählen nicht mit. Ein **Balkonkraftwerk, an dem PV-Module hängen**, braucht keinen eigenen Zähler — die Module tragen
> seine Erzeugung.

> **Hinweis:** Diese Kategorie prüft die **Zuordnung** und, für zugeordnete Zähler, ob sie **Werte liefern**: Stundenwerte
> der PV-Zähler, Tageswerte der übrigen Zähler und Monatswerte für PV-Erzeugung, Einspeisung und Netzbezug (die drei Kästen
> unten). Ob auf einem MQTT-Topic überhaupt etwas ankommt bzw. ob ein Sensor in Home Assistant eine Statistik führt, prüfen
> die MQTT-Topic-Abdeckung ([§4.8](#48-mqtt-topic-abdeckung)) bzw. Sensor-Mapping – HA-Statistics
> ([§4.9](#49-sensor-mapping--ha-statistics)). Unmögliche Stundenwerte erfasst [§4.7](#47-energieprofil--plausibilitaet).

> **Ausnahme PV-Zähler: liefert er Stundenwerte?** Für die PV-Zähler (PV-Module, Balkonkraftwerk, Anlagenzähler «PV
> gesamt») prüft diese Kategorie zusätzlich, ob sie Stundenwerte liefern. Hatte ein zugeordneter PV-Zähler, der schon Werte
> geliefert hat, an einem ganzen Tag der letzten 90 Tage für keine Stunde mit Sonne einen Wert, steht der Hinweis «PV-Zähler
> «…» liefert seit … keine Stundenwerte» (bzw. «… hat an … Tagen keine Stundenwerte geliefert») mit dem Knopf **«Zur
> Zuordnung»**. Nachtstunden ohne Wert und gemessene 0 kWh sind kein Ausfall. eedc füllt die Lücke nicht: wie in Home
> Assistant steht ihre Menge in der ersten Stunde danach; ein Tag ganz ohne Zeile hat für den Zähler keinen Wert («—»)
> und zählt in der Prognosegüte nicht.

> **Die übrigen Zähler: liefern sie an jedem Tag Werte?** Für Netzbezug, Einspeisung, Speicher, Wallbox, Wärmepumpe und
> Sonstiges prüft diese Kategorie, ob ein zugeordneter Zähler, der schon Werte geliefert hat, an einem ganzen
> abgeschlossenen Tag der letzten 90 Tage keine einzige Stundenzeile hat. Dann steht der Hinweis «Zähler «…» hat an … keine
> Werte geliefert» (bei mehreren «… Zähler haben an ganzen Tagen keine Werte geliefert») mit dem Knopf **«Zur
> Zuordnung»**; die Details nennen je Zähler den Zeitraum ab dem Tag nach seinem letzten Wert und die Zahl der Tage
> ohne Wert in den letzten 90 Tagen. Ein Tag mit einzelnen fehlenden Stunden
> und ein Tag mit 0 kWh haben einen Wert und stehen dort nicht. Ein solcher Tag hat für den Zähler wie in Home Assistant
> keinen Wert («—», der mittlere Fall im Kasten oben), auch solange die Lücke andauert; liefert er wieder, steht die Menge
> der Lücke in der ersten Stunde danach.

> **Monatswerte: hat der Zähler für abgeschlossene Monate eine Menge?** Für PV-Erzeugung, Einspeisung und Netzbezug prüft
> diese Kategorie, ob ein zugeordneter Zähler für einen abgeschlossenen Monat ab seinem ersten Wert keine Menge hat und
> auch kein Monatsabschluss das Feld trägt. Dann zeigt die Monatsansicht im Cockpit für das Feld «—», und der Hinweis
> [Zähler hat für abgeschlossene Monate keinen Monatswert](#zaehler_ohne_monatswert) nennt das Feld, die Zeiträume und die
> Zahl der Monate, mit dem Knopf **«Zur Zuordnung»**. Ein Monat mit 0 kWh hat einen Wert und steht dort nicht.

---
