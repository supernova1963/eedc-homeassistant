# Was ist neu

> **Stand:** Dezember 2026 (v4.3.6)
> **Diese Seite** zeigt pro Version, was sich für dich als Anwender geändert hat — kürzer als der technische [CHANGELOG](https://github.com/supernova1963/eedc-homeassistant/blob/main/CHANGELOG.md), ausführlicher als die Schnellübersicht-Tabelle in der [Übersicht](BENUTZERHANDBUCH.md#was-ist-neu-seit-v316).
>
> **Kein Banner, kein Pop-up:** eedc zeigt diese Liste nicht ungefragt an. HA-App-Nutzer sehen den Changelog ohnehin schon im Add-on-Store, GitHub-Releases haben einen eigenen. Wer wissen will, was neu ist, schaut hier rein — Pull statt Push.
>
> **Lesehinweis:** Die jüngsten Versionen stehen oben. Jeder Punkt verlinkt entweder auf die zuständige Hilfe-Sektion oder direkt auf die App-Funktion (sofern erreichbar). Anker-URLs (`?doc=was-ist-neu`) sind teilbar.

---

## Unreleased

**Handbuch: die eedc-Karte unter Home Assistant 2026.12.** Seit Home Assistant 2026.12 braucht ein Benutzer ohne Administrator-Rechte, etwa ein eigener Benutzer für das Wandtablet, die eedc-Karte 0.1.1 oder neuer; die ältere Fassung meldet „Home Assistant hat die Verbindung zu eedc abgelehnt … Unauthorized“. Das Handbuch *Bedienung* nennt das jetzt im Abschnitt zur eedc-Karte. An eedc selbst ändert sich nichts.

---

## v4.3.6 — 4. Dezember 2026

**Nach dem Öffnen und nach der Rückkehr aus einem anderen Dashboard rechnen die Sichten nicht mehr neu.** Seit 4.3.5 hält eedc die Zahlen der aufwendigen Sichten vorab bereit. Die Live-Sicht, auf der eedc bisher immer öffnete, speicherte aber beim Öffnen und alle fünf Minuten die Tagesprognose und warf damit die bereitgehaltenen Zahlen weg – wer gleich danach *Cockpit → Tag*, *Jahr* oder *Auswertungen → ROI* aufrief, wartete wieder Sekunden. Jetzt speichert eedc die Prognose nur, wenn sie sich geändert hat, und eine solche automatische Speicherung wirft nichts mehr weg: die Sicht erscheint sofort mit ihrem bisherigen Stand und der Uhrzeit dazu („Stand HH:MM“), eedc rechnet im Hintergrund nach, der nächste Aufruf zeigt die neuen Zahlen. Änderst du selbst etwas, rechnet eedc wie bisher sofort neu. Auch der erste Aufruf nach einem Neustart oder Update wartet nicht mehr, sobald eedc nach dem Start fertig vorgerechnet hat (bei großen Anlagen etwa eine halbe Minute): eedc hält dann auch den Tag, den Monat und die Tarifpreise bereit, die *Cockpit → Tag*, *Cockpit → Monat* und *Auswertungen → ROI* beim Öffnen wählen. → [Bedienung §1.4](HANDBUCH_BEDIENUNG.md#14-anlagen-auswahl-und-status-fußzeile)

**eedc öffnet die zuletzt gezeigte Sicht.** Öffnest du eedc über die Seitenleiste von Home Assistant oder kommst aus einem anderen Dashboard zurück, steht wieder die Sicht da, die du zuletzt offen hattest – bisher immer *Cockpit → Live*. Gemerkt wird nur die Sicht, nicht der gewählte Tag oder Monat; ein Lesezeichen oder eine Dashboard-Karte mit eigener Adresse öffnet weiter genau diese. *Cockpit → Tag* fragt beim Öffnen außerdem gleich den richtigen Tag statt erst gestern und dann heute. Und eedc startet jetzt auch in einem Rahmen, in dem der Browser keinen Speicher erlaubt (bisher blieb die Seite dort weiß). → [Bedienung §1](HANDBUCH_BEDIENUNG.md#1-navigation--grundprinzip)

**Einstellungen: Passwortfelder sind als neue Passwörter gekennzeichnet.** In der Home-Assistant-App läuft eedc unter der Adresse von Home Assistant. Hat dein Browser dafür Zugangsdaten gespeichert, konnte er beim Wechsel in die Einstellungen deinen Benutzernamen in das Suchfeld schreiben, und die Einstellungen zeigten „Keine Einstellung gefunden“. eedc kennzeichnet die Passwortfelder der Einstellungen jetzt so, dass der Browser dort keine gespeicherten Zugangsdaten einsetzt – die PIN unter *Stammdaten → Anlage*, das Passwort der MQTT-Broker-Verbindung, den Token der HA-Verbindung, die Zugangsdaten in Cloud-Import und Geräte-Connector und die Felder im Einrichtungs-Assistenten beim ersten Start. Das gilt auch für die PIN im Dialog „Einstellungen entsperren“ – sie tippst du dort von Hand ein. Steht schon ein fremder Begriff im Suchfeld, löscht ihn das ✕ am Feld. → [Einstellungen §2.1b](HANDBUCH_EINSTELLUNGEN.md#21b-einstellungen-mit-einer-pin-schützen)

**Monatsdaten: Speichern lässt die Herkunft der Wetterwerte stehen.** Hast du einen Monat unter *Einstellungen → Daten → Monatsdaten* geöffnet und mit „Speichern & abschließen“ gespeichert, ohne die Wetterwerte anzufassen, galten Globalstrahlung, Sonnenstunden und Ø Temperatur danach als von Hand eingetragen – der Daten-Checker meldete dann „keine festgehaltene Wetterquelle“. Jetzt behält ein unveränderter Wetterwert seine Herkunft; nur was du änderst, gilt als von Hand gesetzt. Schon betroffene Monate bringt der Befund [„Wetterreihe nachziehen“](HANDBUCH_DATEN_CHECKER.md#wetterreihe_nachziehen) in Ordnung.

**Anlage löschen nimmt ihre MQTT-Sensoren aus Home Assistant mit.** Bisher blieben die Sensoren einer gelöschten Anlage mit ihrem letzten Wert in Home Assistant stehen, und eine neue Anlage gleichen Namens bekam Sensoren mit der Endung „_2“. Ist ein MQTT-Broker eingerichtet, nimmt *Anlage löschen* jetzt dieselben Sensoren zurück wie [„Sensoren entfernen“](HANDBUCH_EINSTELLUNGEN.md#63-mqtt-export), dazu die Monatsabschluss-Nachrichten der Anlage. Dasselbe gilt für „Demo-Anlage löschen“ und für den JSON-Import mit „Überschreiben“, wenn die ersetzte Anlage dabei eine neue Nummer bekommt – behält sie ihre Nummer, führt eedc ihre Sensoren mit den neuen Werten weiter. Ist der Broker gerade nicht erreichbar, wird die Anlage trotzdem gelöscht; das Aktivitätsprotokoll sagt dir dann, dass die Sensoren stehen geblieben sind. Solche Reste – auch von Anlagen, die du mit einer älteren Version gelöscht hast – nennt jetzt der Daten-Checker mit den Nummern der Anlagen und der Zahl ihrer Sensoren; der Knopf [„MQTT-Sensoren gelöschter Anlagen entfernen“](HANDBUCH_DATEN_CHECKER.md#mqtt_export_reste) räumt sie weg. eedc prüft das einmal in der Nacht und einmal kurz nach dem Start. Der Lösch-Dialog nennt die Sensoren jetzt unter dem, was verloren geht.

---

## v4.3.5 — 4. Dezember 2026

**Die aufwendigen Sichten erscheinen jetzt ohne Wartezeit.** eedc rechnet die Zahlen von *Cockpit → Tag, Monat und Jahr*, der Auswertungen, der Aussichten und des Daten-Checkers im Hintergrund vorab und hält sie bereit – den laufenden Zeitraum und die Jahressicht nach jeder neuen Stunde und alle 15 Minuten, vergangene Monate jede Nacht. An einer nachgebauten Anlage mit dreieinhalb Jahren Daten (gemessen auf einem Entwicklungsrechner, beim Öffnen der App direkt auf die Sicht): *Auswertungen → ROI* 0,3 statt 14,1 s, *Aussichten → Langfristig* 0,3 statt 7,8 s, *Cockpit → Jahr* 0,3 statt 6,8 s, *Cockpit → Monat* 0,3 statt 5,9 s, *Cockpit → Tag* 0,4 statt 3,2 s, die Seite *Daten-Checker* 0,3 statt 4,0 s. Im Kopf von *Cockpit → Tag, Monat und Jahr* steht klein **„Stand HH:MM“**: die Uhrzeit, zu der eedc die ältesten Zahlen der Ansicht gerechnet hat. **Aktualisieren** rechnet die ganze Ansicht mit allen Blöcken sofort neu – in *Cockpit → Monat* und *Jahr* auch für vergangene Monate und Jahre (etwa nach einer nachträglichen Korrektur in Home Assistant), im Daten-Checker auch jedes **Anwenden**. Änderst du etwas (Monatsabschluss, Gerät, Tarif …), verwirft eedc die vorgehaltenen Zahlen der Anlage sofort und rechnet sie im Hintergrund neu; der nächste Aufruf zeigt nie den Stand von vor der Änderung. Wechselst du direkt nach dem Speichern oder direkt nach einem Neustart von eedc in eine Sicht, rechnet eedc sie beim Aufruf – auch das geht schneller als bisher, weil die aufwendigen Abrufe einer Sicht jetzt nacheinander laufen statt gleichzeitig. Die Zahlen selbst bleiben dieselben. Neu für dich sichtbar: die Zahl der Daten-Checker-Befunde in der Status-Fußzeile erscheint erst etwa zwei Sekunden, nachdem die Sicht geladen ist. Nebenbei behoben: in *Auswertungen → Tabelle* beginnt der Block „Energieprofil“ wieder im letzten Monat mit Tagesdaten. → [Bedienung §1.4](HANDBUCH_BEDIENUNG.md#14-anlagen-auswahl-und-status-fußzeile)

**Community-Vergleich: jede Anlage zählt einmal.** Wer seine Anlagendaten teilt, wird beim Community-Server jetzt an einer festen Kennung wiedererkannt – auch wenn sich Leistung, Region oder Installationsjahr ändern. Bisher entstand dadurch ein zweiter Eintrag, und eine Anlage zählte im Vergleich doppelt. Ohne Installationsdatum geht kein Installationsjahr mehr mit; trage es unter *Einstellungen → Stammdaten → Anlage* nach, wenn du „Seit Installation“ vergleichen möchtest. Die Vorschau zeigt zusätzlich, welche eedc-Version teilt und ob als Add-on oder Standalone. Die Demo-Anlage wird nicht geteilt. Geteilte Daten löschst du wieder direkt im Block Community-Share; das schaltet das automatische Teilen aus.

**Jede Sicht beginnt in ihrem Standard.** Der Standard einer Sicht – Reihenfolge und Klapp-Zustand ihrer Blöcke, so wie **zurücksetzen** ihn herstellt – gilt jetzt vom ersten Öffnen an: in *Cockpit → Tag, Monat und Jahr* ist „Kennzahlen“ offen, die übrigen Blöcke sind eingeklappt. Bisher standen beim ersten Öffnen in einem neuen Browser viele Blöcke offen, je nachdem, wie schnell ihre Daten kamen. eedc merkt sich Klapp-Zustand und Reihenfolge erst, wenn du selbst klappst oder verschiebst; ein früher gemerkter Zustand gilt weiter, bis du die Sicht **zurücksetzt**. → [Bedienung §1.3](HANDBUCH_BEDIENUNG.md#13-das-block-modell-klappen-fokussieren-umsortieren-parken)

---

## v4.3.4 — 2. Dezember 2026

**Cockpit → Tag und → Monat laden wieder schnell, wenn dein Speicher einen Netzlade-Zähler hat.** Seit 4.3.3 brauchten *Cockpit → Tag*, *Cockpit → Monat* und die Tagesliste bei solchen Anlagen je Aufruf mehrere Sekunden – bei langer Vorgeschichte vor dem Netzlade-Zähler auch eine halbe Minute. Die angezeigten Zahlen bleiben dieselben.

---

## v4.3.3 — 1. Dezember 2026

**Nur wenn ein Feld einmal einen anderen Sensor hatte: eedc übernimmt die Werte des heutigen Sensors.** Stammen die Werte eines Felds in eedc aus einer anderen Quelle als dem Sensor, der ihm heute zugeordnet ist – etwa nach einem Sensortausch, nach dem Wechsel von MQTT zu Home Assistant oder aus eedcs eigenen Zählerständen –, übernimmt eedc nach dem Update für dieses Feld die Werte des zugeordneten Sensors ab der ersten Stunde, für die Home Assistant ihm Statistik führt; sonst ändert dieser Teil des Updates keine Zahl. Danach stimmt das Feld ab diesem Zeitpunkt mit Home Assistant überein; die Werte davor bleiben, wie sie sind. eedc braucht dafür Home Assistant und arbeitet im Hintergrund, sobald es erreichbar ist. Vorher sichert es die ersetzten Werte des Felds und die neu gebildeten Tage als ZIP-Datei im Datenverzeichnis von eedc, Ordner `sicherung-sensoruebernahme` – sie ist Teil jeder Sicherung von Home Assistant. Neu gebildet werden nur die Tage, an denen sich ein Stundenwert des Felds ändert; an ihnen bildet eedc alle Felder neu wie „Tag neu aggregieren“, und es können dort Werte erscheinen, die Home Assistant führt, eedc aber bisher nicht gespeichert hatte. Gespeicherte Monatswerte ändert eedc nicht; weicht einer danach ab, nennt ihn der Daten-Checker; fehlt Home Assistant am Monatsende die Statistik des Sensors, vergleicht eedc diesen Monat nicht. Welche Felder und Tage es an deiner Anlage sind, steht im Daten-Checker unter **„Quelle gewechselt“**, im Aktivitätsprotokoll unter „Update: Werte der zugeordneten Sensoren werden übernommen“. Gelernte Prognose-Größen können sich leicht ändern, weil sie diese Tage mitlernen. → [Daten-Checker §4.8n](HANDBUCH_DATEN_CHECKER.md#48n-zaehlerstaende--behaltene-werte)

**Sensorwechsel: der Zeitpunkt kommt aus Home Assistant.** Wechselst du unter *Einstellungen → Datenquellen* ein Feld auf einen Sensor aus Home Assistant, fragt der Dialog „Was soll mit den bisherigen Werten geschehen?“ und nennt, seit wann Home Assistant für den Sensor Statistik führt – ab dann gelten seine Werte, auch für die Zeit vor deinem Wechsel. Die zwei Antworten: „Bisherige Werte bleiben — ab TT.MM.JJJJ HH:MM Uhr zählt der neue Sensor“ (die Werte davor bleiben, eedc gleicht sie nicht mehr mit Home Assistant ab) oder „Daten vor der Änderung löschen — das Feld beginnt mit dem neuen Sensor neu“. Das Feld „Der neue Sensor zählt ab“ gibt es nicht mehr. Hat eedc vor diesem Zeitpunkt keine Werte des Felds, fragt der Dialog nicht, sondern bittet unter „Sensor übernehmen?“ um Bestätigung. Ordnest du einem Feld ohne eigene Werte zum ersten Mal einen Sensor aus Home Assistant zu, bildet eedc die Tage, die es schon führt, ab der ersten Stunde seiner Statistik im Hintergrund neu. Brauchst du die Werte beider Sensoren, fasse sie in Home Assistant mit einem Template-Helfer zusammen und ordne ihn zu. Für MQTT bleibt alles wie bisher. → [Einstellungen §7.7](HANDBUCH_EINSTELLUNGEN.md#77-eine-geänderte-zuordnung-gilt-ab-jetzt--nicht-rückwirkend)

**„Keine“ als Quelle.** Stellst du ein Feld mit „Bisherige Werte bleiben“ auf „Keine“, bleiben seine Werte bis dahin, danach zählt es 0. *Cockpit → Monat* zeigt im Monat des Wechsels die Summe der Tage, die Ladevorgänge dieses Monats bleiben stehen. Steht die Wallbox auf „Keine“, zählt ab dem Wechsel der Ladezähler des E-Autos – auch für den PV-Anteil der Ladung. Erzeugt ein Gerät auf „Keine“ weiter oder lädt der Speicher in der Gegenrichtung weiter, sagt es der Daten-Checker. → [Bedienung §3.6 Wallbox](HANDBUCH_BEDIENUNG.md#36-wallbox)

**Netzstrom über den Speicher ist kein Eigenverbrauch.** Lädt dein Speicher aus dem Netz und ist am Speicher der Zähler „Netzladung“ zugeordnet, zählt der Strom, den er davon wieder abgibt, nicht mehr als Eigenverbrauch und nicht für die Autarkie – auch nachts geladen und am nächsten Tag oder Tage später entladen, solange der Speicher ihn noch hält. *Cockpit → Tag* zeigt ihn als eigene Zeile „Netzstrom über den Speicher“, die Live-Kacheln „Eigenverbrauch“ und „Gesamtverbrauch“ nennen ihn im Tooltip. Beispiel eines Tags mit 2,2 kWh PV: Eigenverbrauch 1,9 + Netzbezug direkt 5,7 + Netzstrom über den Speicher 4,9 = Gesamtverbrauch 12,5 kWh, Autarkie 15,2 % statt negativ. Der Gesamtverbrauch der Live-Kachel zählt die Netzladung nicht mehr doppelt, und die Autarkie fällt nie unter 0 %. Ein Monat ohne Abschluss ist dabei die Summe seiner Tage; Jahr, Übersicht und PDF nehmen Autarkie und Eigenverbrauchsquote nach derselben Regel wie ihre Monate (die Quote höchstens 100 %). Ohne Netzlade-Zähler schätzt eedc nichts: der Daten-Checker sagt „Der Speicher lädt aus dem Netz, ein Netzlade-Zähler ist nicht zugeordnet“ und führt mit „Sensor zuordnen“ zum Feld. → [Daten-Checker §4.22a](HANDBUCH_DATEN_CHECKER.md#422a-speicher--netzladung-ohne-zaehler)

**Daten-Checker: Vergleich mit dem zugeordneten Sensor und neue Zeilen.** Der Daten-Checker vergleicht jedes Feld mit dem Sensor, der ihm heute zugeordnet ist; behaltene Werte aus der Zeit davor vergleicht er nicht. Neue Zeilen: „Quelle gewechselt“ (bis wann die frühere Quelle, ab wann der Sensor zählt), „dieselben Werte zählen auch in …“, „… wird nicht neu gebildet“, „eedc wartet auf die Statistik von …“, „steht seit … auf „Keine“, … zählt aber weiter“, „gespeicherte Stundenwerte weichen ab … von Home Assistant ab“ (Knopf „Aus Home Assistant neu übernehmen“), „Home Assistant führt … nicht mehr“ (Auskunft, eedc behält die Stunden) und „an n Tag(en) steht ein Tageswert, obwohl das Gerät dort nicht in Betrieb ist“. „Zählersprung“ sieht jetzt 90 Tage. → [Daten-Checker §4.17](HANDBUCH_DATEN_CHECKER.md#417-datenquellen-drift)

**„Tage neu aufbauen“ nennt die Tage.** Die Sammelzeilen des Daten-Checkers nennen die Tage, die der Knopf neu aufbaut (höchstens 31 je Lauf, die jüngsten), und er baut genau diese. Tage, die eedc wegen behaltener Werte nicht neu bildet, nimmt er nicht; welche das sind, nennt die Zeile „… wird nicht neu gebildet“.

**Reparatur-Werkbank.** „Werte eines Felds vor einem Zeitpunkt verwerfen“ gilt bei einem Sensor aus Home Assistant nur noch vor der ersten Stunde seiner Statistik – innerhalb verwirft eedc nichts, die Werkbank nennt den Weg in Home Assistant; was du dort in 4.3.2 verworfen hattest, übernimmt das Update wieder aus Home Assistant. Für MQTT-Felder gilt sie wie bisher, und die erste Stunde ab dem Zeitpunkt zählt jetzt mit. Am Befund „Zählerstand springt“ bei gefahrenen Kilometern steht deshalb kein Knopf mehr; der Weg ist „Summe anpassen“ in Home Assistant. „Werte vor dem Sensorbeginn verwerfen“ löscht behaltene Werte wie „Daten vor der Änderung löschen“. → [Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)

**Cockpit → Monat ist die Summe der Tage.** Ein Monat ohne Monatsabschluss zeigt in *Cockpit → Monat* die Summe seiner Tage, heute eingeschlossen – in den Kennzahlen, in der „Energie-Bilanz“ und im Block „Kategorien“ dieselbe Zahl – sofern die Tageswerte bis zum Monatsersten zurückreichen, in einem vergangenen Monat auch bis zum Monatsletzten. Fehlt ein Tag, fehlt er auch im Monat; führt Home Assistant für ihn Werte, nennt ihn der Daten-Checker. Eine Monatszeile, die du im laufenden Monat speicherst, ist ein Zwischenstand: Liefert Home Assistant, ein Connector oder MQTT für das Feld weiter Werte, zählen die Tage; die Wärmepumpe folgt im laufenden Monat den Tagen, wenn Strom und Wärme für dieselben Tage vorliegen. Bisher fehlten dort nach einem Sensortausch mit „Bisherige Werte bleiben“ die Werte vor dem Tausch und PV-Module über MQTT (Beispiel: 50 statt 155 kWh).

**Weitere Korrekturen.** „Daten vor der Änderung löschen“ trifft nur dieses Feld, auch wenn es sich mit einem anderen Feld einen Tageswert teilt. Am Tag eines Wechsels zählt eedc je Stunde die gespeicherte Stunde aus Home Assistant, sonst die Zählerstände – bisher fehlten dort Stunden. Am Übergang zwischen älteren Tagen und Tagen aus der Statistik von Home Assistant zählt die Stunde 23–24 genau einmal; zählt der ältere Tag von 23 bis 23 Uhr, zeigt seine Stundentabelle dafür 25 Zeilen (ein älterer Kalendertag bleibt bei 24). In der Herbstnacht liest eedc den Zählerstand um 03:00 Uhr zur richtigen Stunde; Stände der Frühjahrsnacht liest es nach dem Update einmal neu. Legst du ein Gerät mit einem Anschaffungsdatum in der Vergangenheit an, zeigen die Tage, die dadurch leer geworden waren, wieder die Werte der übrigen Geräte: eedc bildet sie aus Home Assistant neu oder, wo Home Assistant nicht für jedes Gerät Werte hat, aus den gespeicherten Stundenwerten; das neue Gerät zählt dort, was eedc für es gespeichert hat. Einen Tag, den es nicht bilden kann, nennt das Aktivitätsprotokoll. Der Knopf „HA-Spiegel jetzt abgleichen“ heißt jetzt „Gespeicherte Stundenwerte jetzt abgleichen“. Neu im Monatsabschluss: hat ein Feld keinen Vorschlag aus einem Sensor (etwa nach einem Wechsel auf „Keine“), schlägt er „Summe der von eedc gespeicherten Werte dieses Monats“ vor – so, wie die Monatsansicht sie zeigt. Solange „Wetterreihe nachziehen“, das nächtliche Auffüllen fehlender Wetterwerte oder der CSV-Import Wetterwerte holt, speichert eedc Zählerstände, Stundenwerte und das Aktivitätsprotokoll jetzt weiter – bisher gingen sie dabei einige Minuten lang verloren.

**Wallbox: die Netz-Ladung folgt der Ladung.** Speicherst du den Monat einer Wallbox – im Monatsabschluss, im Formular „Monatsdaten“ oder per Import –, setzt eedc eine gespeicherte Netz-Ladung auf „Ladung gesamt“ minus „Ladung PV“; das Formular hat für sie kein eigenes Feld. Bisher blieb sie stehen, und *Cockpit → Monat* zeigte eine andere Ladung als die Wallbox (Beispiel: Ladung 164,9 kWh, Cockpit 40 + 75 = 115 kWh; jetzt 40 + 124,9 = 164,9 kWh). Ältere Monate stimmen nach dem nächsten Speichern. → [Einstellungen §5.1](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)

**Cockpit → Tag: blättern bis zum ältesten Tag (#448).** Auf dem Smartphone und im Fokus/Vollbild springt „ältester Tag mit Daten“ jetzt zum ältesten Tag mit Tageswerten, nicht mehr nur zum ältesten der letzten 90 Tage, und „voriger Tag mit Daten“, „nächster Tag mit Daten“ und „~7 Tage zurück/vor“ blättern auch vor diesen 90 Tagen weiter – Tage ohne Werte überspringen sie. Die Datumsauswahl beginnt genau am ältesten Tag mit Tageswerten. Tagesleiste und Liste unter dem Datum bleiben bei den letzten 90 Tagen. [Bedienung §2.2](HANDBUCH_BEDIENUNG.md#22-tag)

**Quelle geändert: auch die daraus gebildeten Werte folgen.** Löschst du die Daten eines Felds – „Daten vor der Änderung löschen“, „Keine“ mit „löschen“, „Werte löschen“ im Daten-Checker oder die Reparatur-Werkbank –, bildet eedc jeden Tag neu, an dem das Feld Werte hatte. Ladeblöcke eines E-Autos, der PV-, Netz- und Speicheranteil der Heimladung und Überschuss/Defizit eines abgeschlossenen Monats stammen danach aus der neuen Quelle; vorher blieben sie aus den gelöschten Werten stehen (Beispiel: „Heim: gesamt“ auf „Keine“ mit „löschen“ – die 156 Ladeblöcke blieben, *Cockpit → Monat* rechnete weiter mit ihnen). Was du im Monatsabschluss eingetragen hast, bleibt.

**E-Auto: eigene Messung nur für ganze Monate.** Beginnt die Quelle von „Heim: gesamt“ erst im Lauf eines Monats, zählt in diesem Monat die Wallbox bzw. dein Monatsabschluss (vorher: März 41,35 kWh aus den Tagen ab dem 27. gegen 239,8 kWh der Wallbox). Im Monatsabschluss sagt eine Warnung am Vorschlag, ab wann die Quelle Werte führt.

**Monatsabschluss: Feld leeren löscht den Wert.** Ein geleertes Feld eines Geräts unter *Einstellungen → Daten → Monatsdaten* löscht beim Speichern den gespeicherten Wert (bisher blieb er stehen).

**Ein neuer Sensor zählt ab seinem ersten Wert – bis dahin zählt, was vorher galt.** Ordnest du einer Wallbox einen Ladezähler zu, dessen Statistik in Home Assistant erst später beginnt, zeigen die Tage davor die Ladung deines E-Autos statt nichts; am ersten Tag zählt das E-Auto bis zur ersten Stunde der Wallbox (Beispiel: Statistik ab 04:00 – E-Auto 6,0 kWh, Wallbox 26,4 kWh; bisher nur 25,08 kWh der Wallbox). Ebenso bei „Heim: Netz“ neben „Heim: gesamt“, bei „Heim: PV/Netz“ neben dem berechneten PV-Anteil, beim Gesamtzähler der Wärmepumpe neben „Strom Heizen/Warmwasser“ und bei Betriebsart-Zählern – dort zählt am Tag des ersten Werts noch der bisherige Wert, die neue Quelle ab dem Folgetag. In *Cockpit → Monat* ist ein Monat ohne Abschluss, in dem die gewählte Quelle erst beginnt, die Summe seiner Tage (Beispiel: „Heim: Netz“ ab dem 02.11. neben „Heim: gesamt“ – November 93,6 kWh wie die Tage 36,0 + 36,0 + 21,6) – hatte ein E-Auto bis dahin nur den Fahrverbrauch, zählt der Monat die gemessene Heimladung, wie bisher; deckt die gewählte Quelle den ganzen Monat, etwa „Heim: gesamt“ am E-Auto neben einer zählenden Wallbox, gilt sie wie bisher. Ein gespeicherter Monatsabschluss bleibt, wie er ist, und der Vorschlag im Monatsabschluss zeigt weiter nur die Werte ab dem Beginn, mit Warnung. Vor dem ersten Wert sagt *Cockpit → Tag* „Zähler zugeordnet, aber für diesen Tag liegen keine Zählerstände vor“, der Tag-Status „Für diesen Tag führt der zugeordnete Sensor noch keine Werte.“ Die Leistungskurve der Wallbox verdrängt die des E-Autos an jedem Tag, an dem sie Werte hat; an den übrigen steht die Kurve des E-Autos, sofern es an dem Tag Werte hat.

**Die erste Stunde einer Wallbox zählt.** Am ersten Tag der Statistik eines Ladezählers zählt eedc jetzt auch die erste Stunde – wie Home Assistant (bis 4.3.2 fehlte sie, Beispiel 12,0 statt 15,0 kWh).

**Werkbank: Verwerfen vor einem Zeitpunkt auch am ersten Tag eines Ladezählers.** „Werte eines Felds vor einem Zeitpunkt verwerfen“ sperrt nur noch dort, wo ein Neuaufbau des Tags den Wert wieder aus Home Assistant schriebe; die verworfenen Tage bleiben danach „—“.

---

## v4.3.2 — 24. November 2026

**Reparatur-Werkbank: Werte eines Felds vor einem Zeitpunkt verwerfen.** Für **ein** Feld mit Zähler oder Stand verwirfst du alle Werte vor einem Tag und einer vollen Stunde, die du wählst – als wäre die Quelle erst ab dann zugeordnet; etwa die gefahrenen Kilometer vor dem richtigen Sensor. Weg ist nur dieses Feld vor dem Zeitpunkt (HA-Spiegel, Zählerstände, Stunden- und Tageswerte, auch in Monaten mit Abschluss, und seine verzeichneten Sensorwechsel bis dahin); Wetter, Preise und die gespeicherten Monatswerte bleiben. Den Tag des Zeitpunkts bildet eedc für alle Felder neu – bei jeder Quelle, auch bei 00:00 Uhr –, dort können sich auch Werte anderer Felder ändern; an den übrigen Tagen, die eedc neu bildet, ändert sich an ihnen nur, was auch „Tag neu aggregieren“ ändern würde. Die Vorschau sagt es. Die Vorschau nennt vorher, was gelöscht wird, was bleibt und welche Monate gespeichert sind – rückgängig machen lässt es sich nicht. Der Lösungsweg „Zählerstand springt“ („die Summe beginnt neu“) nennt sie als zweiten Weg. [Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)

**Verworfene Werte bleiben verworfen.** Hast du mit „Werte vor dem Sensorbeginn verwerfen“ die Werte des alten Sensors verworfen und ordnest dem Feld später wieder diesen Sensor zu, holt eedc seine Werte vor dem Zeitpunkt nicht mehr aus Home Assistant zurück – bisher kamen sie in den HA-Spiegel zurück. Für „Werte eines Felds vor einem Zeitpunkt verwerfen“ gilt das von Anfang an.

**Neu-Aggregieren behält Stunden mit Wetter und Börsenpreis.** Fand eedc beim Neuaufbau eines Tages für eine Stunde keine Menge mehr, verschwand die Stunde samt Wetter und Börsenpreis. Jetzt bleibt sie mit diesen Werten stehen, dazu wie jede neu geschriebene Stunde mit Betriebsart, Ladestand und Strompreis; ihre Mengen sind leer. Stunden, die ein Neuaufbau bis 4.3.1 schon entfernt hat, kommen nicht zurück.

**Wetter und Börsenpreis bleiben beim Neu-Aggregieren.** Baute eedc einen Tag neu auf und lieferte der Wetter- oder Börsenpreis-Dienst in dem Moment nichts, standen Temperatur, Einstrahlung, Performance Ratio, Börsenpreis und negative Preisstunden danach leer. Jetzt bleiben Wetter und Börsenpreis wie gespeichert, wenn der Abruf nichts liefert, und die Performance Ratio entsteht daraus neu; liefert der Abruf einen Wert, gewinnt der neue.

**Daten-Checker: gefahrene Kilometer.** Beginnt Home Assistant die Summe des Kilometerstands (Feld „Gefahrene km“) mitten in der Reihe neu, während der Stand weiterläuft, zeigen Tag und Tabelle eine andere Monatszahl als der Monatsabschluss; eedc berichtigt das nicht selbst. Der Befund „Zählerstände – Zählerstand springt“ nennt jetzt den Tag mit beiden Zahlen und den Weg über „Summe anpassen“ in Home Assistant.

**Heimladung nach einem Erfassungs-Ausfall.** Ohne eigenen PV-Ladezähler bewertete eedc die Stunde, die die Ladung mehrerer ausgefallener Stunden nachträgt, im PV-/Netz-Anteil der Heimladung wie eine einzige Stunde. Jetzt ist ihr Anteil nicht bestimmbar – wie schon bei den Ladeblöcken –, die Ladung zählt weiter: im Anteil des Tages fällt die Stunde heraus, in dem Anteil, den eedc mit Home Assistant für den Monat fortschreibt, zählt ihre Ladung zum Netz. Gilt für Tage und Stunden, die eedc ab jetzt bildet; ein gespeicherter Tag ändert sich mit „Tag neu aggregieren“, den für den Monat fortgeschriebenen Anteil schreibt eedc nach dem Update einmal ab dem ersten Ausfall neu.

**Cockpit → Monat: Heimladung ohne PV-Ladezähler nicht mehr ganz als Netz.** Deckten die Zähler den Monat nicht ganz (etwa nach einem Ausfall von Home Assistant), zählte *Cockpit → Monat* die Heimladung eines Autos ohne PV-Ladezähler vollständig als Netzladung, und der PV-Anteil stand leer – nach dem Monatsabschluss zeigte derselbe Monat den Anteil aus den Tageswerten. Jetzt nimmt *Cockpit → Monat* denselben Anteil aus den Tageswerten (gemessen: November PV-Anteil leer → 85,1 %).

**Stundenwerte bleiben dauerhaft.** Bis 4.3.1 löschte eedc die Stundenwerte des Energieprofils nach zwei Jahren – auch Werte, die keine Quelle zurückgibt (Betriebsart, Leistungsverlauf, MQTT-Stunden). Jetzt löscht eedc sie nicht mehr von selbst; schon gelöschte kommen nicht zurück.

**Datei hochladen bei gesetzter PIN.** Das Hochladen einer Datei in der Infothek und des Horizontprofils scheiterte mit Einstellungs-Sperre auch nach dem Entsperren; jetzt geht es.

**Zählerlücke ohne Home Assistant: die Menge steht in der ersten Stunde danach.** Fehlten einer Anlage ohne Home-Assistant-Statistik (Standalone, MQTT) einige Stunden lang Zählerstände, verteilte eedc die Menge gleichmäßig auf die Stunden dazwischen. Jetzt bleiben diese Stunden leer und die erste Stunde danach trägt die ganze Menge – wie in Home Assistant; Überschuss, Defizit und Direktverbrauch sind für diese Stunden aus den Zählerständen gerechnet – mit einem Speicher „—“ (nicht bestimmbar), bei einer Lücke ohne PV wie jede Stunde –, und der Daten-Checker nennt den Tag unter „Stunden ohne Stundenwerte“, wenn die Lücke PV enthält. Tag, Monat und Jahr bleiben gleich. Vorher gespeicherte Tage behalten ihre Stunden, bis sie neu gebildet werden; der Wärme-Verlauf je Stunde zeigt die Regel sofort, den Gesamtstrom nur, wenn seine Zählerstände denselben Tageswert ergeben wie gespeichert. → [Daten-Checker: Stunden ohne Stundenwerte](HANDBUCH_DATEN_CHECKER.md#erfassung_stillstand)

**Verbrauchsprognose: Lücke am Zähler der Wärmepumpe.** Fehlten nur dem Stromzähler der Wärmepumpe einige Stunden, lernte das Verbrauchsprofil die Menge der ganzen Lücke als eine Stunde, und der Wärmepumpen-Anteil der Prognose stieg dort; jetzt zählt diese Stunde für die Wärmepumpe nicht als Stichprobe – wie für Netz und PV –, Tag und Monat bleiben gleich.

**Wärmepumpe: Starts und Betriebsstunden je Stunde aus den Zählerständen.** Die Stunden dieser Zähler wurden auf den Tageswert umgerechnet; nach einer Lücke lagen die fehlenden Starts in den ersten Stunden des Tages, und Starts zwischen 23 und 24 Uhr des Vortags verschwanden. Jetzt tragen die Stunden, was die Zähler gemeldet haben – von 23 Uhr des Vortags bis 23 Uhr. Der Tageswert bleibt der Kalendertag wie in Home Assistant, und *Cockpit → Tag* zeigt ihn jetzt in den Kacheln „Kompressor-Starts“ und „Betriebsstunden“ – wie Monat und Sensoren; bisher bildete die Kachel die Summe der Stunden und wich an Tagen mit Starts zwischen 23 und 24 Uhr ab.

**Energieprofil → Monat: Wallbox und Wärmepumpe zählen jeden Tag mit.** Kam der Tageswert eines Geräts an manchen Tagen aus der Live-Leistung und an anderen aus dem Zähler, rechnete die Monatssumme diese Tage gegeneinander (gemessen: Wallbox im November 108,8 statt 214,84 kWh). Jetzt zählt jeder Tag als Menge.

**„aus Zählerständen gerechnet“ statt „geschätzt“.** An Tagen mit Erfassungs-Ausfall tragen Überschuss, Defizit und Direktverbrauch in der Tagestabelle und in *Cockpit → Tag* jetzt ein Rechner-Zeichen statt des Warndreiecks („aus Zählerständen gerechnet“ statt „geschätzt“), in der CSV-Spalte „Kennzeichen Überschuss/Defizit/Direktverbrauch“ das Wort „aus Zählerständen gerechnet“. Die Rechnung ist dieselbe.

**Nach einem Ausfall von Home Assistant: nachgetragene Stunden sind gekennzeichnet.** War Home Assistant (oder die MQTT-Erfassung) einige Stunden aus, trägt es die Energie dieser Stunden danach in einer einzigen Stunde nach. In *Cockpit → Tag* steht an dieser Stunde jetzt „· enthält n h“ und an den stillen Stunden davor „· in späterer Zeile“ – der Tooltip erklärt es. Spitzen, Heatmap und Tagesprofil im Monat, die Verbrauchsprognose für die nächsten Wochen und die Speicher-Auswertungen lassen diese Stunden aus, statt sie als eine sehr starke Stunde zu zählen; die Zählermengen der Tage und Monate (Erzeugung, Einspeisung, Netzbezug, Verbrauch, Speicher) bleiben gleich. Überschuss, Defizit und Direktverbrauch des Tages rechnet eedc für diese Stunden jetzt aus den Zählerständen – vorher standen dort falsche Werte (etwa Überschuss 0 bei 8 kWh Einspeisung). Die Zahl trägt in der Tagestabelle ein Rechner-Zeichen („aus Zählerständen gerechnet“), darunter steht, für welche Stunden das gilt, mit dem Link „Im Daten-Checker nachlesen“. Lassen sich die drei Werte nicht bestimmen, steht „—“ mit dem Grund, und die Summe sagt, wie viele solche Tage sie enthält oder auslässt. Ging in diesen Stunden mehr ins Netz und in den Speicher, als die PV erzeugt hat, nennt der Satz auch, wie viel der Speicher mindestens aus dem Netz geladen hat; bei einem Ausfall über Mitternacht sagt er, dass die Tage davor für diese Stunden nichts zeigen; der CSV-Export trägt für solche Tage eine Spalte „Kennzeichen Überschuss/Defizit/Direktverbrauch“. Der Link führt zum neuen Daten-Checker-Befund **„Stunden ohne Stundenwerte“**: er nennt die Tage der letzten 90 Tage mit Stunden und Mengen, sagt, wenn die Erfassung regelmäßig stehen bleibt, und „Was gilt“ erklärt die Vorbehalte der Rechnung aus Zählerständen – Überschuss und Defizit eher etwas zu hoch, Direktverbrauch eher etwas zu niedrig – und was eedc nicht erkennt. → [Daten-Checker: Stunden ohne Stundenwerte](HANDBUCH_DATEN_CHECKER.md#erfassung_stillstand)

**Sensorwechsel: eedc fragt, was mit den bisherigen Werten geschieht.** Änderst du unter *Einstellungen → Datenquellen* die Quelle eines Felds, das schon eigene Werte hat, fragt der Dialog „Warum wechselt die Quelle?“ – mit zwei Antworten: „Bisherige Werte bleiben — der neue Sensor setzt fort“ (Zähler oder Gerät getauscht, anderer Sensor für dasselbe Gerät) oder „Daten vor der Änderung löschen — das Feld beginnt mit dem neuen Sensor neu“. Unter „Was danach geschieht“ steht vorher, was eedc tut: bei „bleiben“ zwischen zwei Sensoren aus Home Assistant rechnet eedc wie Home Assistant mit beiden; bei „löschen“ gehen nur die Daten dieses Felds vor der Änderung weg, und das Feld zeigt danach, was Home Assistant für den neuen Sensor führt, davor „—“. Gespeicherte Monatswerte bleiben (der Dialog nennt die Monate und wie du sie angleichst); „löschen“ lässt sich nicht zurücknehmen. Am Feld gibt es „Zähler getauscht (gleiche Quelle)“: bei einem Zähler aus Home Assistant nennt der Dialog den Weg dort („Summe anpassen“ unter *Einstellungen → Werkzeuge → Statistik*, in älteren Versionen *Entwicklerwerkzeuge → Statistik*), bei MQTT entscheidest du – eedc zeigt die Zählerstände vor und nach der gewählten Zeit und die Menge, die danach nicht zählt. Neu im Daten-Checker: „Zählerstände – Zählerstand springt“, „– Zählerstand springt (MQTT)“, „– Gespeicherter Monatswert passt nicht mehr“ und die Auskunft „– Daten vor der Änderung gelöscht“. Der frühere Hinweis nach einer geänderten Zuordnung entfällt – an seine Stelle tritt der Dialog. Was in welchem Fall geschieht – in eedc, in Home Assistant und was du tun kannst –, steht im Handbuch unter „Was passiert, wenn …“. **Was sich an bestehenden Zahlen ändern kann:** Der Tag und der Monat, an dem die Statistik eines Sensors in Home Assistant beginnt, zählen deren erste Stunde jetzt mit – wie Home Assistant. Der erste Tag eines neuen Zählers zeigt einen Sprung beim ersten Wert wie Home Assistant; du berichtigst ihn in Home Assistant und übernimmst ihn im Daten-Checker mit „Aus Home Assistant neu übernehmen“. Die Auskunft „Tage ohne Kanal-Deckung“ kann einen Tag weniger nennen. Am ersten Tag einer Statistik kann „Abweichung zu Home Assistant an einem Tag (PV)“ den Tag nennen, obwohl eedc und Home Assistant dieselbe Zahl zeigen – dann ist nichts zu tun, der Lösungsweg sagt es; Geräte vergleicht der Daten-Checker an Tagen aus dem HA-Spiegel am Kalendertag von Home Assistant, sonst im selben Fenster wie eedc. Springt bei MQTT der Zählerstand eines PV- oder Einspeise-Felds, steht der Sprung jetzt in Tag und Monat, und der Daten-Checker nennt ihn mit „Zähler getauscht“ – wie am Netzbezug. → [Einstellungen: Was passiert, wenn …](HANDBUCH_EINSTELLUNGEN.md#77c-was-passiert-wenn) · [Daten-Checker: Zählerstände](HANDBUCH_DATEN_CHECKER.md#48h-zaehlerstaende--zaehlerstand-springt)

**Home Assistant: Remote-Verbindung abschalten.** Nach dem Abschalten der Verbindung zu einem entfernten Home Assistant fragt eedc ihn nicht weiter ab – bisher galt er bis zum nächsten Neustart als verbunden.

**Handbuch: „Gesamt“ in *Cockpit → Jahr*.** Die Stellung für die ganze Laufzeit ist nicht geplant (verworfen am 3.11.2026); die volle Laufzeit zeigen Komponenten-Hub, Jahresbericht „Gesamtzeitraum“, Auswertungen „Alle Jahre“ und die Kachel „CO₂ kumuliert“. → [Bedienung: Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt)

**Anlage bearbeiten: Koordinaten mit Straße.** Verlässt du in *Einstellungen → Stammdaten → Anlage* das Feld „PLZ“, „Ort“ oder „Straße“, ermittelt eedc die Koordinaten jetzt mit der Straße wie der Einrichtungs-Assistent – bisher nur aus PLZ und Ort, der Punkt lag dann in der Ortsmitte. Stehen schon Koordinaten im Formular, die du eingetragen hast oder die gespeichert sind, bleiben sie stehen; willst du sie neu ermitteln lassen, leere beide Felder und verlasse dann das Adressfeld. → [Einstellungen: Anlage](HANDBUCH_EINSTELLUNGEN.md#21-anlage)

**Prognose-Genauigkeit: eine Zahl, ein Name.** Die mittlere Abweichung in Prozent heißt jetzt überall „MAPE“ – in der Kachel stand das schon, im Satz zur besten Quelle, in der Kopfzeile „Korrektur ausgesetzt“ und am Ausreißer hieß dieselbe Zahl „MAE“. → [Prognosen: Genauigkeits-Tracking](HANDBUCH_PROGNOSEN.md#6-genauigkeits-tracking-mape--bias)

**Daten-Checker: Knöpfe, die zu einem Feld führen.** „Batterie-Ladung/-Entladung ist negativ“ springt bei einer Anlage mit Speicher in die Zeile des Speichers, und Befunde zur PV-Erzeugung eines Monats springen bei PV-Modulen ohne Gesamtwert in die Zeile des ersten Moduls – bisher wartete der Sprung auf ein Feld, das das Formular in dieser Lage nicht zeigt.

**Daten-Checker: Herkunft in Worten.** Statt „auto:monatsabschluss“ steht in den Hinweisen „Monatsabschluss“, ebenso „HA-Spiegel“, „Wiederherstellung“, „Demo-Daten“ und „Altbestand“.

**Daten-Checker: „Leistung (kW) fehlt“ am Wechselrichter nur, wenn sie fehlt.** Hat der Einrichtungs-Assistent oder ein Import die Leistung abgelegt, rechnet die Prognose damit – der Hinweis erscheint dann nicht mehr.

**Wärmepumpe: ein Zeitraum ohne Warmwasser oder Heizen ist kein fehlender Zähler (#446).** Hat deine Wärmepumpe mit getrennten Strom- und Wärmezählern an einem Tag (noch) kein Warmwasser bereitet, stand im Kasten „Was noch möglich wäre“ bei ihr „Arbeitszahl Warmwasser — kein Stromverbrauch erfasst“ mit dem Rat, einen Stromzähler zuzuordnen – obwohl die Zähler zugeordnet sind. Dasselbe stand bei „Arbeitszahl Heizen“ in einem Sommermonat. Jetzt steht beim Gerät wie bei der Anlage „keine Warmwasserbereitung in diesem Zeitraum“ bzw. „kein Heizbetrieb in diesem Zeitraum“ – in *Cockpit → Tag*, *Monat* und *Jahr* und auf der Komponentenseite –, und der Kasten führt dafür keine Zeile. Fehlt der Stromzähler wirklich, bleibt der Hinweis. → [Wärme & Klima: Die Gründe, wörtlich](HANDBUCH_WAERME_KLIMA.md#die-gründe-wörtlich)

**Komponenten → Sonstiges: Speicher mit Ladung und Entladung.** Ein Gerät der Kategorie „Speicher“ zeigt auf seiner Komponentenseite jetzt die Ladung und Entladung, die du im Monatsformular unter „Verbrauch/Ladung“ und „Erzeugung/Entladung“ einträgst, dazu Wirkungsgrad, Ersparnis, den Verlauf je Monat und den Jahresvergleich – bisher stand dort 0. → [Einstellungen: Komponenten](HANDBUCH_EINSTELLUNGEN.md#3-komponenten)

**Wärmepumpe: Zusatzkosten der Alt-Heizung je Gerät.** Die bisherige Ersparnis deiner Wärmepumpen, aus der *Auswertungen → ROI* den Amortisations-Fortschritt rechnet, zählte die *Zusatzkosten Alt-Heizung (€/Jahr)* aller Wärmepumpen über alle Monate, in denen irgendeine von ihnen lief – zwei Wärmepumpen nacheinander (die alte bis Juni, die neue ab Juli, je 600 €/Jahr) trugen 600 € zu viel; auch ein Monat ganz ohne Strom und Wärme zählte ein Zwölftel. Jetzt zählt jede Wärmepumpe ihr Zwölftel nur in ihren eigenen Monaten mit Wärme, wie unter *Komponenten → Wärmepumpe* und im Cockpit. Bei mehreren Wärmepumpen oder Monaten ohne Betrieb kann die Ersparnis kleiner werden und die Amortisation später kommen. Anschaffungs- und Stilllegungsmonat zählen weiter als volles Zwölftel; eine Abweichung trägst du als Ausgabe an der Wärmepumpe ein. → [Wärme & Klima: Voraussetzungen](HANDBUCH_WAERME_KLIMA.md#2-voraussetzungen--welcher-zähler-für-welche-anzeige)

**Wärmepumpe: Arbeitszahl eines Tages aus einem Zeitraum.** Beginnt der Stromzähler deiner Wärmepumpe an einem Tag später als ihr Wärmezähler (etwa nach „Daten vor der Änderung löschen“ am Stromfeld), rechnet *Cockpit → Tag* jetzt nur mit der Wärme der Stunden, in denen auch Strom gemessen ist – im Beispiel 6,0 statt 9,0. Ohne Stundenwerte steht „—“ mit „Zähler messen verschiedene Zeiträume“. Monat und Jahr bleiben in dieser Lage wie bisher (Handbuch Wärme & Klima).

**Wärmepumpe: Wärme ohne Strom zählt keine Ersparnis.** Ein Monat mit Wärme, aber ohne gemessenen Strom zählt in *Aussichten → Finanzen*, *Auswertungen → ROI* und im HA-Export keine Ersparnis mehr (bisher Gas-Ersparnis und ein Zwölftel der Zusatzkosten, im Beispiel 109,10 €) – wie schon unter *Komponenten → Wärmepumpe*. Das trifft auch eine Wärmepumpe, bei der nur „Strom Heizen“ und „Strom Warmwasser“ gepflegt sind, während „Getrennte Strommessung“ aus ist; der Daten-Checker nennt die Lage, wenn diese Felder zugeordnet sind. „Stromverbrauch fehlt …“ nennt jetzt auch einen Monat mit 0 kWh Strom bei erfasster Wärme.

**USt auf den Eigenverbrauch: je Komponente über ihre Monate.** Bei Regelbesteuerung zählen Abschreibung und Betriebskosten einer Komponente, die im Lauf des Jahres dazukam oder stillgelegt wurde, nur noch über ihre Monate (im Beispiel 68,97 € statt 80,94 €).

**Aussichten → Finanzen: stillgelegte Wärmepumpe ohne Zusatzkosten in der Prognose.** Die Zusatzkosten der Alt-Heizung zählen in der Prognose nur noch für Wärmepumpen, die heute in Betrieb sind (im Beispiel 907,85 € statt 1 507,85 € WP-Ersparnis je Jahr).

**Stundenlauf um 03:05 Uhr ohne „database is locked“.** Das nächtliche Aufräumen der MQTT-Live-Werte lief zur selben Sekunde wie der stündliche Lauf, der die Zählerstände übernimmt; der brach dann an allen Anlagen ab, und die Stunde ab 02:00 Uhr fehlte bis 04:05 Uhr. Das Aufräumen läuft jetzt um 03:18 Uhr.

**„Aus Home Assistant neu übernehmen“: Wallbox und E-Auto sofort richtig.** Nach einer Berichtigung in Home Assistant („Summe anpassen“) und diesem Knopf (oder „HA-Spiegel jetzt abgleichen“) zeigten Wallbox und E-Auto bis zum nächsten stündlichen Lauf an den Tagen danach „—“ und im Monat nur einen Teil – auch nach einer Berichtigung an PV oder Netzzähler. Jetzt stimmen Tag und Monat gleich nach dem Knopf – ebenso nach „Zähler getauscht (gleiche Quelle)“ an einem MQTT-Feld.

**Neu zugeordneter Sensor: die übrigen Felder behalten ihre Zahlen.** Ordnest du einem Feld einen Sensor zu, dessen Statistik in Home Assistant später beginnt als die der übrigen, zeigten die Tage davor für die ganze Anlage „—“, direkt nach der Zuordnung bis zum nächsten stündlichen Lauf sogar alle Tage. Jetzt gilt wie in Home Assistant: vor dem Beginn seiner Statistik (bei MQTT: vor dem ersten Zählerstand) hat das neue Feld keinen Wert, alle anderen zählen weiter. Tage, die deshalb bisher aus den gespeicherten Stundenwerten kamen, zeigen jetzt den Kalendertag wie Home Assistant. → [Einstellungen: Was passiert, wenn …](HANDBUCH_EINSTELLUNGEN.md#77c-was-passiert-wenn)

**Daten-Checker: keine Abweichung mehr an fehlerfreien Tagen.** Lief eine Wärmepumpe oder Wallbox zwischen 23 und 24 Uhr an zwei Folgetagen deutlich verschieden, meldete „Ein Gerät weicht an Tagen von Home Assistant ab“ eine Abweichung, obwohl eedc und Home Assistant für den Tag dieselbe Zahl zeigten – der Vergleichswert reichte von 23 bis 23 Uhr. Jetzt vergleicht der Daten-Checker an Tagen aus dem Home-Assistant-Spiegel mit dem Kalendertag von Home Assistant; eine echte Abweichung bleibt ein Befund. Fehlt in Home Assistant die Stunde 23–24 Uhr eines Geräts, prüft er es an diesen beiden Tagen nicht. → [Daten-Checker: Datenquellen-Drift](HANDBUCH_DATEN_CHECKER.md#417-datenquellen-drift)

**Zählerlücke an einem Gerät: Tag und Monat wie Home Assistant.** Hatte der Zähler einer Wallbox, eines E-Autos, einer Wärmepumpe oder eines sonstigen Geräts einen ganzen Tag lang keinen Wert in Home Assistant, zeigte eedc für dieses Gerät am Tag in der Lücke „—“, und an der Grenze zum Folgetag fehlte die Stunde 23–24 Uhr oder zählte doppelt – an einer echten Anlage stand eine Wallbox im März 2025 3,47 kWh unter Home Assistant. Jetzt zählt der Tag wie in Home Assistant und wie schon bei PV, Netz und Speicher: der Tag in der Lücke zeigt 0, die Menge der Lücke steht am ersten Tag danach, Tag und Monat sind gleich Home Assistant. Was sich an bestehenden Zahlen ändern kann: ein E-Auto, dessen Statistik erst später beginnt, zeigt an solchen Tagen „—“ statt 0 – wie Home Assistant vor dem Beginn seiner Statistik.

**MQTT-Feld neben Home-Assistant-Feldern zählt mit.** Kam bei einer Anlage mit Feldern aus Home Assistant ein Feld nur über MQTT (etwa der Netzbezug nach einem Wechsel zu MQTT mit „Bisherige Werte bleiben“ oder die Ladung einer Wallbox), zeigten Tageswerte und Monat es nicht – der Monat rechnete Kosten und Autarkie mit 0. Jetzt liest eedc jedes Feld aus seiner Quelle – an Tagen mit Stundenwerten und, sobald eedc einen solchen Tag bildet, auch an Tagen ohne Stundenwerte.

**Daten-Checker: Statistik mit großem ersten Stand.** Beginnt die Statistik eines Sensors in Home Assistant mit einem großen Stand statt bei 0 (etwa nach einem Import), zählen Home Assistant und eedc ihn als Menge der ersten Stunde. „Zählerstände – Zählerstand springt“ nennt diese Stunde jetzt an jedem Feld, mit dem Weg in Home Assistant – bisher an einer Wallbox oder Wärmepumpe kein Befund.

**Texte.** „1 Tag“ statt „1 Tage“ in der Vorschau „Werte vor dem Sensorbeginn verwerfen“; „Zählerstände – Rücksprung“ nennt auch den einzelnen Rückgang und „Zähler getauscht (gleiche Quelle)“; im Kasten „Was noch möglich wäre“ in *Cockpit → Tag* keine Ratschläge mehr, die dort nichts bewirken (Monatsabschluss, Werkbank vor dem ersten Wert eines gelöschten Wärmepumpen-Zählers). Die Reparatur-Werkbank sagt „der laufende Tag ist noch nicht abgeschlossen“; der Lösungsweg „Zählerstand ist gefallen“ sagt genau, wann eedc keine Differenz zeigt; das Handbuch Wärme & Klima sagt, dass „Alternative“ die Heizung ist, die du stattdessen angeschafft hättest – nicht dein Altgerät.

---

## v4.3.1 — 15. November 2026

**Diagnose-Paket: eine Datei mit den Daten deiner Anlage.** Bitten wir dich in unserer Antwort im Forum oder auf GitHub um das Diagnose-Paket, stellt „Diagnose-Paket“ im Kopf des Daten-Checkers einen Auszug der Daten dieser Anlage als ZIP-Datei zusammen — Geräte, Tarife, Zuordnungen, Monats-, Tages- und Stundenwerte, Notizen, Protokolle und Prüfergebnisse, dazu ein lesender Abgleich mit Home Assistant. Das Fenster zeigt vorher mit den Zahlen dieses Pakets, was drin ist, und was nicht: keine Zugangsdaten, keine Straße, keine Fotos. „Herunterladen“ speichert die Datei: im Knopf dreht sich ein Kreisel, danach meldet das Fenster „Heruntergeladen“ mit dem Dateinamen und blendet „Schließen“ ein. Die Datei schickst du per E-Mail an die Adresse aus unserer Antwort, über etwa 10 MB als Freigabe-Link eines Cloud-Speichers. Das Fenster sagt, dass eedc die Datei nicht verschickt und sie nicht verschlüsselt ist. Das Paket läuft nach 15 Minuten ab, „Neu zusammenstellen“ baut es neu. Den Text zum Kopieren gibt es nicht mehr. Auf dem iPhone in der Home-Assistant-App öffnet ein Tipp auf den Dateinamen nach dem Herunterladen das Teilen-Blatt („In Dateien sichern“ oder gleich per Mail). → [Daten-Checker: Diagnose-Paket](HANDBUCH_DATEN_CHECKER.md#diagnose-paket)

**Daten-Checker: Balkonkraftwerk-Schritte nur mit Balkonkraftwerk.** Beim „Verdacht auf PV-Doppelerfassung“ nennen die Details die Ursache am Balkonkraftwerk und die Prüfschritte dazu nur noch, wenn deine Anlage eines hat. Die Prüfung schaut auf genau die letzten 30 Tage, wie es im Text steht.

**Monatsdaten: eine PV-Erzeugung je Monat.** Hat deine Anlage einen sonstigen Erzeuger (etwa ein BHKW), zählte das Formular eines Monats seine Erzeugung in „PV-Erzeugung (berechnet)“ mit — die Monatsdaten-Tabelle zeigt die PV-Erzeugung ohne ihn. Jetzt steht im Formular dieselbe Zahl wie in der Tabelle; der sonstige Erzeuger behält seine eigene Zeile. Gespeichert wurde die Summe nie. → [Einstellungen: Monatsdaten](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)

**Hilfe und Daten-Checker lesen sich wieder glatt.** Code im Fließtext (etwa `?doc=was-ist-neu` oben auf dieser Seite) steht wieder in der Zeile, statt als eigener Absatz auszubrechen — in der Hilfe, den Handbüchern, der Hilfe im Einrichtungs-Assistenten und im Lösungsweg-Fenster. Vier Befunde des Daten-Checkers und der Hinweis zu „Strom Heizbetrieb“ usw. in der Datenquellen-Zuordnung zeigen keine Sternchen mehr.

**Prognose-Genauigkeit: der Mittagsstand ist ein Mittagsstand.** Den Zeitpunkt „Mittag“ hält eedc nur noch zwischen 12 und 14 Uhr fest. Lief eedc über Mittag nicht, etwa weil Home Assistant aus war, bleibt der Tag „nicht erhoben“ – bisher stand dort der Stand vom Nachmittag oder Abend, für eedc auch 0,0 kWh. Ein schon gespeicherter eedc-Mittagsstand von 0 kWh zeigt „—“. → [Prognosen: Genauigkeits-Tracking](HANDBUCH_PROGNOSEN.md#6-genauigkeits-tracking-mape--bias)

**E-Mobilität am Tag: PV-Anteil höchstens 100 %.** Ist die PV-Ladung eines Tages etwas größer als die Ladung – zwei Zähler mit unterschiedlicher Auflösung –, zeigte *Cockpit → Tag* unter „PV-Anteil (Heim)“ Werte wie 140 %, und die Wallbox-Karte „Heute“ zeigte keinen PV-Anteil. Beide zeigen dann jetzt 100 %. → [Bedienung: Wallbox](HANDBUCH_BEDIENUNG.md#36-wallbox)

**Daten-Checker „Quellen-Konflikte“ zählt nur die eigene Anlage.** Mit mehreren Anlagen zählte der Hinweis bei Anlage 1 auch Konflikte der Anlagen 10 bis 19 mit, ebenso bei den Geräten.

**Backup: keine Zugangsdaten der Cloud-Importe in der Datei.** „Backup als JSON herunterladen“ lässt Benutzername, Passwort und Schlüssel der Cloud-Importe jetzt weg – der Restore hat sie nie übernommen; die Verbindungen richtest du nach dem Restore wie bisher neu ein. Der Hinweis unter dem Knopf nennt jetzt auch, dass die Datei mit der Datenquellen-Zuordnung den Solcast-API-Schlüssel enthält. → [Einstellungen: Backup](HANDBUCH_EINSTELLUNGEN.md#83-backup)

---

## v4.3.0 — 11. November 2026

**Daten-Checker: ein Knopf je Befund, der sagt, was er tut.** Jeder Befund trägt rechts **einen** Knopf mit seinem Namen. Ändert eedc etwas („Temperatur aus Messung übernehmen“, „Wert entfernen“, „Benzinpreise nachtragen“, „Wetterreihe nachziehen“, „Tag neu aufbauen“, „Tage neu aufbauen“, „Aus Home Assistant neu übernehmen“), zeigt der erste Klick eine Vorschau; musst du etwas eintragen oder auswählen, springt der Knopf auf das Feld („Gerät bearbeiten“, „Monat erfassen“, „Monat öffnen“, „Sensor zuordnen“, „Tarif bearbeiten“, „Anlage bearbeiten“); ist nichts zu tun oder liegt der Weg in Home Assistant, erklärt **„Was gilt“**, was gilt. Die Komponenten-Seiten (Block „Daten-Qualität“) tragen dieselben Knöpfe. → [Daten-Checker: Aufbau der Ergebnis-Fläche](HANDBUCH_DATEN_CHECKER.md#aufbau-der-ergebnis-fläche)

**Daten-Checker: erst die Vorschau, dann „Anwenden“.** Kein Knopf führt mehr sofort aus. Der erste Klick zeigt unter dem Befund in einer Zeile, was sich ändern wird (etwa „Monate erhalten eine Ø Temperatur: 7“); erst **„Anwenden“** führt aus, „Abbrechen“ verwirft die Vorschau. Lösch-Aktionen tragen das Wort **„endgültig“** und einen roten Knopf, eine Rückfrage gibt es nicht mehr. Ist nichts zu tun, sagt die Vorschau das und bietet kein „Anwenden“; „Details in der Werkbank“ öffnet sie in der Reparatur-Werkbank. „Messwerte ohne Monatszeile entfernen“ gibt es nur noch in der Werkbank — am Befund steht „Monat erfassen“. → [Daten-Checker: Aufbau der Ergebnis-Fläche](HANDBUCH_DATEN_CHECKER.md#aufbau-der-ergebnis-fläche)

**Daten-Checker: der Knopf landet auf dem Feld.** Ein Sprung öffnete bisher nur die Seite — du musstest das Gerät oder Feld selbst suchen, und mancher Befund nannte dazu einen Menüweg, den es so nicht gibt. Jetzt führt der Knopf an die Stelle: in der **Datenquellen-Zuordnung** klappt das Gerät auf und das Feld ist markiert, im **Komponenten-Formular** steht der Cursor im Feld (ein zugeklappter Abschnitt wie „Weitere Angaben & Kosten“ öffnet sich dafür), unter **Strompreise** öffnet sich der betroffene Tarif oder ein neuer Tarif mit Verwendung und Beginn vorbelegt, unter **Anlage** und **Solarprognose** das Feld, im **Monatsabschluss** das Feld des Geräts; der **Geräte-Connector** öffnet direkt. Die Texte nennen keinen Menüweg in eedc mehr — der Knopf ist der Weg; Wege in Home Assistant (Entwicklerwerkzeuge → Statistik, Helfer) stehen weiter im Text. Ein Befund zu einem Monat, den du schon erfasst hast, öffnet diesen Monat zum Bearbeiten; bisher öffnete sich ein neues Formular „Monatsdaten erfassen“, dessen Speichern mit „existieren bereits“ endete. → [Daten-Checker: Aufbau der Ergebnis-Fläche](HANDBUCH_DATEN_CHECKER.md#aufbau-der-ergebnis-fläche)

**Daten-Checker: der Lösungsweg zeigt je Befund die Schritte.** „Lösungsweg“ an einem Befund öffnet genau dessen Abschnitt neben der Liste (auf dem Handy als Fenster): was eedc sieht, was du nacheinander tust (Schritte in eedc zum Anklicken, Wege in Home Assistant als Text, zuletzt erneut prüfen) und was gilt, wenn du nichts tust. Bei Abweichungen zu Home Assistant ist der letzte Schritt, das Diagnose-Paket zu kopieren und mit deiner Frage zu melden. Das Fenster bleibt beim Scrollen neben der Liste und holt sich ins Bild, auch aus der letzten Kategorie. Im Browser öffnet „In eigenem Fenster öffnen“ den Abschnitt in einem eigenen Tab; innerhalb von Home Assistant (Seitenmenü oder App) bleibt er im Panel — ein Satz sagt, warum. Im Handbuch steht jeder Befund mit seinem Lösungsweg. → [Daten-Checker: alle Befunde](HANDBUCH_DATEN_CHECKER.md#alle-befunde)

**Daten-Checker übersichtlicher: „Das kannst du jetzt tun“, Gruppen, bestandene Prüfungen gefaltet.** Oben steht **„Das kannst du jetzt tun“** — alle Befunde mit einem Reparatur-Knopf aus allen Kategorien, mit denselben Knöpfen wie in ihrer Kategorie. Bestandene Prüfungen stehen nicht mehr in der Liste; am Ende jeder Kategorie klappt „3 Prüfungen bestanden“ sie auf. Gleiche Befunde stehen als eine Zeile mit Gliedern, etwa **„7 Monate fehlen: 01/2026 · 02/2026 · …“** — ein Klick auf einen Monat öffnet genau diesen; Befunde eines Geräts (PV-Ladung größer als Gesamtladung, unplausibel hohe Arbeitszahl) stehen je Gerät. Sechs Doppelungen sind zusammengelegt (die drei Wetter-Hinweise sind eine Zeile mit „Wetterreihe nachziehen“, Koordinaten und Ort/PLZ ein Standort-Hinweis, je eine bestandene Prüfung für Tageswerte und für die Sensoren in Home Assistant); im Standalone-Betrieb nennt der Kopf **„n Prüfungen nicht ausführbar (Standalone / MQTT-Import aus)“** statt einer eigenen Zeile. Deshalb zeigen Kopf, Fußzeile und Status der Einstellungen etwas weniger Hinweise — es fehlt keine Prüfung. Kategorien mit Fehler, Warnung oder Reparatur-Knopf stehen offen, die übrigen zu. → [Daten-Checker: Aufbau der Ergebnis-Fläche](HANDBUCH_DATEN_CHECKER.md#aufbau-der-ergebnis-fläche)

**Daten-Checker: Diagnose-Paket zum Kopieren oder Herunterladen.** Im Kopf des Daten-Checkers steht neben „Aktualisieren“ der Knopf **„Diagnose-Paket“**. Er öffnet einen Text mit eedc-Version, Betriebsart, Anlage, Komponenten, Zuordnungen, Strompreisen, allen Befunden, den Werten aus Home Assistant, Nachtlauf und Reparaturen, Monaten und Zeitplänen. Du kannst ihn im Fenster bearbeiten (Entity-Namen, Standort und Preise stehen darin — entferne, was du nicht teilen willst), mit **„Kopieren“** in eine PN oder ein Issue einfügen oder mit **„Als Datei herunterladen“** ungekürzt speichern. In der Home-Assistant-App steht unter dem Knopf immer: „Speichert die App keine Datei: Kopieren und in eine Notiz einfügen.“ Zugangsdaten (Token, Passwörter, Kundennummer) enthält das Paket nie, und eedc schickt es nirgendwohin. → [Daten-Checker: Diagnose-Paket](HANDBUCH_DATEN_CHECKER.md#diagnose-paket)

**Daten-Checker: fünf Knöpfe landen am richtigen Gerät, zwei Hinweise verschwinden, wenn sie sollen.** „Kennung eintragen“ öffnet das E-Auto statt der Wallbox; „Zuordnung prüfen“ bei der evcc-Netzladung öffnet die Wallbox, beim gemeinsamen Zähler von Wärmepumpe und Wallbox das Feld an der Wärmepumpe; „Monat öffnen“ bei fehlender Batterie-Ladung/-Entladung springt in die Zeile des Speichers; bei „Netzbezug zum WP-/Wallbox-Tarif größer als …“ öffnet „Zuordnung prüfen“ das betroffene Gerät. Ein gesetzter „Fremdanteil auf den Zählern“ nimmt die Warnung zur zu hohen Arbeitszahl zurück, und „Heizwärme fehlt“ erscheint nicht mehr, wenn die Heizwärme als „Nutzenergie Heizbetrieb“ erfasst ist. Die Lösungswege nennen Schwellen, Fenster und Bedingungen so, wie eedc prüft. → [Daten-Checker: alle Befunde](HANDBUCH_DATEN_CHECKER.md#alle-befunde)

**Protokoll: Reparaturen und der nächtliche Abgleich hinterlassen eine Zeile.** Jeder Lauf der Reparatur-Werkbank — auch „Tag neu aufbauen“ und „Aus Home Assistant neu übernehmen“ im Daten-Checker — steht jetzt in *Einstellungen → System → Protokolle*, Reiter **Aktivitäten**, Kategorie **„Reparatur“**, mit Operation, Tag oder Zeitraum und Änderungen; der Verlauf in der Werkbank war nach einem Neustart leer. Der nächtliche Abgleich mit der Statistik von Home Assistant (02:45) schreibt je Anlage, die Werte aus Home Assistant übernimmt, jede Nacht eine Zeile unter **„Scheduler-Jobs“**, auch wenn nichts abweicht. → [Energieprofil: Reparatur & Pflege](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege) · [Einstellungen: Protokolle](HANDBUCH_EINSTELLUNGEN.md#84-protokolle)

**Protokolle: „Neustart“ zeigt, dass eedc neu startet, und kehrt zurück.** Nach „Neustart“ unter *Einstellungen → System → Protokolle* steht sofort „Startet neu...“ am Knopf und darunter „eedc startet neu — die Seite lädt gleich von selbst.“; bisher drehte der Knopf, bis du die Seite selbst neu geladen hast. Sobald eedc wieder antwortet, lädt sich die Seite neu; dauert es länger als anderthalb Minuten, sagt sie das und der Knopf ist wieder frei. → [Einstellungen: Protokolle](HANDBUCH_EINSTELLUNGEN.md#84-protokolle)

## v4.2.3 — 10. November 2026

**Daten-Checker: «Aus Home Assistant neu übernehmen» behebt eine Abweichung zu Home Assistant.** Zeigte der Daten-Checker einen Tag mit einem anderen Wert als in Home Assistant — etwa einen Zählersprung, den du in Home Assistant schon korrigiert hattest —, half „Tag reparieren" nicht: der Knopf baute den Tag aus derselben Kopie der Statistik neu auf, die den alten Wert trug. Jetzt trägt die Zeile den Knopf **„Aus Home Assistant neu übernehmen"**: er holt die Statistik neu und baut den Tag danach auf, der Tag zeigt dann, was Home Assistant zeigt. Dieselbe Hilfe bieten die Meldungen zu Zählersprung und Rückgang in der Home-Assistant-Statistik. eedc übernimmt nur, was Home Assistant hat, und löscht nichts. → [Daten-Checker: Drift zu Home Assistant](HANDBUCH_DATEN_CHECKER.md#417-datenquellen-drift)

**«Tag reparieren» auch ohne Leistungskurve.** Hatte Home Assistant für einen Tag keine Leistungswerte mehr (älter als die Aufbewahrung des Verlaufs, oder kein Leistungssensor), ließ die Reparatur einen Tag mit falschem Gerätewert stehen — etwa einen Zählersprung, den du in Home Assistant schon korrigiert hattest. Jetzt schreiben „Tag reparieren", „Aus Home Assistant neu übernehmen" und *„Tag neu aggregieren"* die Gerätewerte aus der Zählerstatistik von Home Assistant neu; der gespeicherte Leistungsverlauf bleibt stehen, und die Rückmeldung sagt das. → [Daten-Checker: Reparatur-Werkzeuge](HANDBUCH_DATEN_CHECKER.md#reparatur-werkzeuge-in-der-energieprofil-pflege)

**Komponenten → Sonstiges: Abgabe an Dritte mit eigener Sicht.** Ein Gerät der Kategorie „Abgabe an Dritte" (Mieterstrom, Allgemeinstrom, Nachbarhaus) erschien unter *Komponenten → Sonstiges* bisher als Erzeuger ohne Erzeugung bzw. mit Nullen. Jetzt zeigt es die **Abgabe** (kWh), den **Erlös** (Summe deiner gepflegten Erlöse, sonst „nicht bewertet") und die **Monate** mit Abgabe, dazu die Abgabe je Monat und Jahr und den Posten „Erlös aus der Abgabe". Im Monatsabschluss hat ein Abgabe-Gerät jetzt das Feld **„Abgabe (kWh)"** — ein zugeordneter Sensor füllt es vor. Monate vor der Umstellung tragen ihren Wert noch im Feld *Erzeugung*; trag ihn unter *Einstellungen → Daten → Monatsdaten* ins Feld „Abgabe (kWh)" nach. [Handbuch Bedienung §3.8](HANDBUCH_BEDIENUNG.md#38-sonstiges)

**Daten-Checker: alte Werte nach einem Wechsel der Kategorie unter *Sonstiges*.** Hast du ein Gerät zum Beispiel von „Erzeuger" auf „Abgabe an Dritte" umgestellt, stehen die alten Monate noch im Feld *Erzeugung* — eedc liest das Feld für die neue Kategorie nicht, der Wert zählt in keiner Bilanz. Der Daten-Checker nennt dir jetzt diese Monate (eine Meldung je Feld) und bietet „Wert entfernen" an; bei „Abgabe an Dritte" steht an *Erzeugung* oder *Verbrauch* dabei, wie du die Menge vorher ins Feld „Abgabe (kWh)" überträgst. eedc löscht und verschiebt nichts von allein. [Handbuch Daten-Checker](HANDBUCH_DATEN_CHECKER.md)

**Daten-Checker: «Beheben» führt bis zur Reparatur-Werkbank.** Befunde wie die Wetterquellen-Prüfung, deren Handgriff in der Reparatur-Werkbank liegt, klappen die Energieprofil-Pflege auf und springen jetzt bis zur Werkbank — auch beim zweiten Klick. Ebenso der Knopf „Zur Reparatur-Werkbank" auf der Datenquellen-Seite. [Handbuch Daten-Checker](HANDBUCH_DATEN_CHECKER.md)

**HA-Sensor eines sonstigen Verbrauchers: PV-Anteil wie im Cockpit.** Das Attribut `pv_anteil_prozent` teilt jetzt den PV-Bezug durch PV- plus Netz-Bezug, wie die Kachel „PV-Anteil" im Cockpit — vorher durch den Verbrauch. Gleich, solange beide Bezüge den Verbrauch ganz aufteilen.

**PV-Prognose «Rest heute»: eedc lernt aus dem Vormittag.** Bisher sagte «Rest heute» bis zum Abend, was die Prognose vom Morgen für die übrigen Stunden erwartete — auch an einem Nebeltag, an dem längst klar war, dass es weniger wird. Jetzt vergleicht eedc das bisher Erzeugte mit der Prognose bis zur selben Stunde und führt den Rest nach: gedämpft, solange erst wenig vom Tag vorbei ist, und höchstens auf das 0,4- bis 1,6-Fache. Trifft der Tag die Prognose, ändert sich nichts. In *Cockpit → Live* steht unter „verbleibend" ein Satz, um wie viel der Rest gesenkt oder angehoben ist; die HA-Sensoren «Rest heute» und «heute (nachgeführt)» tragen den nachgeführten Wert und das Attribut `nachfuehr_faktor`. «PV-Prognose heute» und sein Stundenprofil bleiben die Prognose vom Morgen. [Handbuch Prognosen §5.3](HANDBUCH_PROGNOSEN.md#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)

**Prognose: an Tagen aus dem HA-Spiegel liegt jede gemessene Stunde auf ihrer Prognose.** An diesen Tagen stand die gemessene Kurve im Stundenvergleich unter *Auswertungen → Prognose* eine Stunde vor der Prognose (der Mittag um 12 statt 13 Uhr), und die Abweichungs-Ampel der HA-Sensoren meldete am Vormittag zu viel — an einem klaren Tag um 12:30 +95 % statt +16 %. Das gelernte Verbrauchsprofil (gestrichelte Verbrauchsprognose im Live-Chart, «PV-Überschuss heute», «Speicher voll um») lag an diesen Tagen ebenfalls eine Stunde zu früh. Jetzt stimmt die Zuordnung. [Handbuch Prognosen §8](HANDBUCH_PROGNOSEN.md#8-bekannte-probleme--fehlerbilder)

**Wallbox und E-Auto über MQTT: die Ladung zählt einmal.** Schicken Wallbox und E-Auto ihre Ladeleistung je über ein eigenes MQTT-Topic, stand die Ladung im Tagesverlauf (*Cockpit → Live*) bisher zweimal im Stapel — ebenso, wenn die Wallbox über Home Assistant und das Auto über MQTT misst. Jetzt trägt sie die Wallbox, wie über Home Assistant. Acht Felder, die eedc aus MQTT nie verarbeitet hat (Eigenverbrauch des Balkonkraftwerks, externe Ladung des E-Autos, Eigenverbrauch, Einspeisung, Erlös und PV-/Netz-Anteil sonstiger Geräte), bieten auf der Datenquellen-Seite kein MQTT mehr an — sie kommen wie bisher von Hand oder aus einem Home-Assistant-Sensor in den Monatsabschluss. Stand dort nur die automatische Vorbelegung „Inbound“, steht jetzt „Keine“; eine selbst angelegte Gateway-Zuordnung bleibt, bis du sie auf „Keine“ stellst. Der Daten-Checker mahnt ihre Topics nicht mehr an. Hängt derselbe Leistungssensor an Wallbox und E-Auto, warnt die Datenquellen-Seite nicht mehr vor einer Doppelzählung: eedc zählt ihn einmal. [MQTT-Inbound](MQTT_INBOUND.md#topics-je-gerätetyp)

**Cockpit → Tag: die E-Mobilität an jedem Ladetag.** Der Block „E-Mobilität" erschien bisher nur an Tagen, an denen die Wallbox einen Leistungsverlauf lieferte — kannte nur der Ladezähler die Ladung, fehlte er, obwohl die Karte „Heute" im E-Mobilitäts-Hub die Zahl zeigte. Jetzt nimmt eedc die Ladung des Tages aus dem Ladezähler, sonst aus dem Leistungsverlauf, und zählt wie im Monat deine privaten Geräte; der PV-Anteil steht daneben. Mit einem Kilometer-Sensor am E-Auto zeigt der Block auch die Strecke des Tages. [Handbuch Bedienung §2.2](HANDBUCH_BEDIENUNG.md#22-tag)

**Auswertungen → ROI: die V2H-Ersparnis wie im Komponenten-Hub.** Entlädt dein E-Auto ins Haus (V2H) und hast du dafür eine Jahresmenge, aber keinen eigenen Entladepreis hinterlegt, bewertet die ROI-Prognose (auch im PDF-Finanzbericht) diese Energie jetzt mit dem Abstand Bezugspreis − Einspeisevergütung, wie der Komponenten-Hub und die Aussichten — vorher mit dem vollen Bezugspreis, die Ersparnis war damit zu hoch. Ein hinterlegter Entladepreis gilt wie bisher. [Handbuch Bedienung §4.2](HANDBUCH_BEDIENUNG.md#42-roi)

**Auswertungen → Prognose: die Genauigkeit vergleicht, was eedc gezeigt hat — Day-Ahead oder abends.** Im Genauigkeits-Tracking stand als eedc-Prognose eines vergangenen Tages bisher die OpenMeteo-Prognose mal dem *heutigen* Lernfaktor — eine Zahl, die eedc an dem Tag nie angezeigt hat, und daneben Solcast mit dem Abendwert, den Solcast tagsüber per Satellit nachführt. Jetzt steht in der eedc-Spalte die Prognose, die eedc angezeigt hat, und ein neuer Umschalter **„Zeitpunkt: Day-Ahead | Abend"** legt fest, welchen Stand alle Quellen zeigen: Day-Ahead (Standard) ist der Stand in der Nacht und vergleicht gleich lange Vorlaufzeiten, Abend der nach Sonnenuntergang eingefrorene. Fehlt ein Stand — den eedc-Abendstand zeichnet eedc erst ab dieser Version auf —, steht dort „nicht erhoben". Die Abweichungs-Ampel der HA-Sensoren nimmt denselben Day-Ahead-Stand. Ein Solcast-Tagesprofil ohne Daten speichert eedc nicht mehr als 0 kWh. [Handbuch Prognosen §6](HANDBUCH_PROGNOSEN.md#6-genauigkeits-tracking-mape--bias)

**Auswertungen → Prognose: der Stand um die Mittagszeit, eine Empfehlung und eine Korrektur, die sich selbst prüft.** Das Genauigkeits-Tracking kennt einen dritten Zeitpunkt, **„Mittag"**: eedc hält um 12 Uhr fest, was jede Quelle für den Tag sagt — eedc mit dem bis dahin gemessenen Ertrag plus dem nachgeführten Rest, Solcast mit seiner Satelliten-Nachführung, OpenMeteo mit dem Modelllauf. Ältere Tage zeigen dort „nicht erhoben". Unter den Kennzahlen steht jetzt, welche Quelle an deiner Anlage zum gewählten Zeitpunkt am besten trifft (ab 14 Tagen) — und, wenn das Solcast ist und du es noch nicht nutzt, wo du es wählen kannst. Außerdem prüft eedc seine gelernte Korrektur jeden Tag gegen die rohe Wetterprognose: war sie in den letzten 30 Tagen deutlich schlechter, zeigt eedc bis auf Weiteres die rohe Prognose und sagt es in einer Kopfzeile; gelernt wird weiter, und die Korrektur kommt von selbst zurück, sobald sie wieder hilft. [Handbuch Prognosen §6](HANDBUCH_PROGNOSEN.md#6-genauigkeits-tracking-mape--bias)

**Kleinere Anzeigen richtiggestellt.** Hat ein PV-String in einem Jahr noch gar keine Werte (vor seiner Anschaffung), sagt die String-Auswertung jetzt genau das, statt von „anteilig verteilten" Werten zu sprechen. Die Fußzeile „Solar-Anteil" der Speicher-Tabelle in *Cockpit → Jahr* zeigt bei 0 kWh Netzladung 100 % wie die Monatszeilen. Und fehlt in *Cockpit → Tag* das Tagesdetail (Ladefehler), steht dort ein Hinweis statt still leerer Speicher- und E-Mobilitäts-Blöcke.

**Ältere Tage neu berechnet: das Balkonkraftwerk zählt nicht doppelt.** Berechnet eedc einen Tag aus der Langzeitstatistik von Home Assistant neu (Vollbackfill, Reparatur-Werkbank) und hat dein Balkonkraftwerk einen eigenen Leistungssensor und seine Module (als Kinder angelegt) ebenfalls, standen bisher beide in der Stundenkurve — etwa 1,6 statt 0,8 kW. Jetzt trägt das Balkonkraftwerk nur, was seine Module nicht messen, wie im Live-Tagesverlauf; fehlt den Modulen eine Stunde, zählt das Balkonkraftwerk sie. Schon gespeicherte Tage ändern sich erst, wenn sie neu berechnet werden. [Handbuch Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)

**Cockpit → Live, Prognose-Vergleich: „Morgen“ bei Solcast über Home Assistant ist wirklich morgen.** War der Morgen-Sensor der Solcast-Integration gerade nicht lesbar, zeigte eedc unter „Morgen“ den Wert von übermorgen. Jetzt bleibt „Morgen“ dann leer, und übermorgen steht nur dort, wo es hingehört. [Handbuch Prognosen §2.3](HANDBUCH_PROGNOSEN.md#23-solcast--optional-dritte-meinung)

**Daten-Checker: Heizen/Warmwasser zugeordnet, der Schalter aber aus.** Hast du an der Wärmepumpe „Strom Heizen“ oder „Strom Warmwasser“ zugeordnet und den Schalter „Getrennte Strommessung (Heizen / Warmwasser)“ nicht eingeschaltet, zählt eedc diese Zähler nicht als Aufteilung — Heizen bleibt leer, der ganze Strom steht unter „nicht aufgeteilt“. Der Daten-Checker sagt das jetzt und nennt den Weg: Einstellungen → Komponenten → deine Wärmepumpe → bearbeiten. [Handbuch Daten-Checker §4.3.7](HANDBUCH_DATEN_CHECKER.md#437-wärmepumpe)

**Daten-Checker: Felder heißen wie an ihrem Gerät.** Die Meldung zur Langzeitstatistik nannte den WP-Tarif-Zähler einer Wärmepumpe „Netzbezug zum Wallbox-Tarif“. Jetzt trägt jedes Feld den Namen, den es an seinem Gerät hat — an der Wärmepumpe „Netzbezug zum WP-Tarif“, an PV-Modulen „PV-Erzeugung“, am Speicher „Ladung“ und „Netzladung“, wie auf der Datenquellen-Seite. Das gilt auch für die Meldungen zu Zählerstand-Rücksprüngen, zur Sensor-Einheit und für die Werkbank „Verwerfen vor Quellbeginn“.

**Auswertungen → Tabelle: „WP Wärme“ je Monat wie im Cockpit.** Misst deine Wärmepumpe die Wärme mit einem gemeinsamen Wärmemengenzähler (oder nur die Heizwärme), zeigt die Monatsspalte „WP Wärme“ jetzt die gemessene Wärme statt „—“ — dieselbe Zahl wie *Cockpit → Monat*; mit mehreren Wärmepumpen zählt auch die mit dem Gesamtzähler mit.

**Neu in der Hilfe: «Größen».** Eine Übersicht aller Größen von eedc — was du zuordnest oder einträgst, was eedc je Monat daraus bildet, welche Spalten die Werte-Tabelle zeigt und welche Sensoren eedc an Home Assistant meldet —, je Größe eine Zeile mit Einheit und Herkunft. Sie wird aus dem Programm erzeugt und ist damit immer auf dem Stand der Version. [Übersicht der Größen](UEBERSICHT-GROESSEN.md)

**Sensor-Referenz vollständig.** Die Tabellen der Sensor-Referenz — welche Felder du zuordnen kannst und welche Sensoren eedc an Home Assistant meldet — kommen jetzt ebenfalls aus dem Programm: jedes Feld und jeder Export-Sensor steht darin, mit demselben Hinweis und derselben Liste „ausgewertet in“ wie auf der Datenquellen-Seite. Die MQTT-Topics je Gerät findest du in MQTT-Inbound. [Sensor-Referenz](SENSOR-REFERENZ.md)

**MQTT-Inbound vollständig, jetzt in der Hilfe.** Schickst du Werte per MQTT an eedc, findest du je Gerätetyp eine Tabelle mit jedem Topic, das eedc erwartet — auch den Feldern, für die es kein Topic gibt. Je Topic steht, was du senden sollst (Zählerstand, Momentanwert, Zustand mit allen Wörtern und Codes, die eedc versteht) und was eedc daraus macht. Felder, deren Wert eedc aus MQTT nicht verarbeitet, stehen dort als „kein MQTT-Topic — Monatsabschluss“. [MQTT-Inbound](MQTT_INBOUND.md#topics-je-gerätetyp)

**Berechnungsreferenz aufgeräumt.** Die Berechnungsreferenz beschreibt jetzt die Regeln, nach denen eedc rechnet, und wo eine Zahl bewusst fehlt — ohne die Entwicklungsgeschichte, die bisher darin stand. Wo ein Satz nicht mehr zum Programm passte, ist er richtiggestellt; an deinen Zahlen ändert das nichts. Welche Größen es gibt und wo ihre Regel steht, findest du in der Übersicht der Größen. [Berechnungsreferenz](BERECHNUNGEN.md)

**Feld-Hinweise und Daten-Checker: genauer, was eedc mit deinen Werten tut.** Die Hinweise unter den Eingabefeldern sagen jetzt mehr: Wetterwerte holt eedc in Deutschland von Bright Sky (DWD), sonst von Open-Meteo, und nur in ein leeres Feld; die Speicher-Ladung schließt die Netzladung ein; den Ø-Ladepreis schlägt der Monatsabschluss vor; an der Ladeleistung des E-Autos steht, dass eedc sie neben einer Wallbox einmal zählt, an der Wallbox. Steht unter „Wärme gesamt“ einer Wärmepumpe eine 0, während Heizwärme und Warmwasser-Wärme Werte tragen, meldet der Daten-Checker das jetzt — eedc rechnet dann mit den Einzelwerten, und meist hat der Wärmemengenzähler im Monat nichts geliefert. In der Sensor-Referenz sind zwei Aussagen richtiggestellt (Vormittag/Nachmittag-Prognose, E-Auto-Ladeleistung). [Sensor-Referenz](SENSOR-REFERENZ.md)

**Website: Verweise zwischen den Doku-Seiten funktionieren.** Auf der eedc-Website führten Verweise von einer Doku-Seite auf eine andere — etwa aus der Berechnungsreferenz ins Handbuch — ins Leere. Jetzt öffnen sie die Website-Seite an der richtigen Stelle; Verweise auf Konzept-Dokumente ohne eigene Website-Seite führen zur Quelle auf GitHub. In der Hilfe im Programm funktionierten diese Verweise schon.

**Handbuch: Wandtablet und „Tag reparieren“.** Die eedc-Karte läuft bei Anwendern auch im Fully Kiosk Browser auf einem Android-Wandtablet, mit einem eingeschränkten Home-Assistant-Benutzer — das steht jetzt im Handbuch. Im Daten-Checker starten Kategorien ohne Fehler und Warnungen zugeklappt; die Drift-Prüfung mit ihrem Knopf „Tag reparieren“ findest du also erst nach einem Klick auf ihre Kategorie. An Tagen aus dem HA-Spiegel ändert dieser Knopf nichts an den Werten aus dem Spiegel: Hast du einen Wert in Home Assistant korrigiert, übernimmt eedc ihn beim nächtlichen Abgleich um 02:45 — oder sofort mit „HA-Spiegel jetzt abgleichen“ in der Reparatur-Werkbank. [Handbuch Daten-Checker §4.17](HANDBUCH_DATEN_CHECKER.md#417-datenquellen-drift)

**Referenzen: MQTT-Inbound und Sensor-Referenz genauer.** Die Abschnitte zu Zustand und Sitzung der E-Mobilität und zu den Themen je Gerät tragen kein „ab der nächsten Version“ mehr (seit 4.2.0 da), und die Sensor-Referenz sagt jetzt klar, wann ein Tagessensor passt: als Tageswert-Feld (etwa „Ladung heute“ am Speicher) ja, als Zählerstand über MQTT nein — dort liefert eedc nach dem nächtlichen Rücksprung keinen Wert; über Home Assistant ist beides in Ordnung.

**Daten-Checker: Tage aus dem HA-Spiegel sind die aktuelle Quelle.** Bekommst du deine Tage aus dem gespiegelten Home-Assistant-Zähler, meldet die Kategorie «Datenquellen – Status» jetzt OK statt dauerhaft „Aggregate aus älterer Quelle“ — der Hinweis hätte sich nie von selbst erledigt.

## v4.2.2 — 6. November 2026

**Standalone und MQTT: der laufende Tag zählt mit den Zählern.** Ohne Statistik aus Home Assistant nahm eedc für heute die aufsummierte Leistung eines Geräts statt seines Zählers — an der Wärmepumpe etwa 2,0 statt 2,75 kWh, und der laufende Monat zeigte diese Zahl, bis am nächsten Tag der Zählerwert kam. Jetzt steht schon heute die Menge aus den Zählerständen da. [Handbuch Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)

**Cockpit → Live: „PV heute" zählt das Balkonkraftwerk ohne Zähler mit.** Hat ein Wechselrichter einen Zähler und ein Balkonkraftwerk nur einen Leistungssensor, fehlte das Balkonkraftwerk bisher in der PV-Summe der Live-Kachel (sein Wert stand nur im Tooltip) — sofern kein PV-Gesamtzähler der Anlage zugeordnet war. Jetzt zählt jeder Erzeuger mit seiner Messung: der Zähler, wo einer misst, sonst die Leistung. [Handbuch Bedienung §2.1](HANDBUCH_BEDIENUNG.md#21-live)

**Einrichtung im Standalone-Betrieb mit Home Assistant: die Sensor-Vorschläge kommen an.** Wer im Integrations-Schritt seine Home-Assistant-Instanz verbindet, bekommt jetzt die Vorschläge aus dem Energie-Dashboard — bisher blieb dort „Vorschläge werden geladen …“ stehen. eedc schlägt je Feld eine Quelle vor; hat dein Energie-Dashboard mehrere Solar-Quellen, schlägt es keinen PV-Gesamtzähler vor, und weitere Quellen ordnest du unter Einstellungen → Datenquellen zu. [Handbuch Installation §3](HANDBUCH_INSTALLATION.md#erst-setup-integration)

**Daten-Checker: Heizstrom doppelt zugeordnet.** Sind an einer Wärmepumpe „Strom Heizbetrieb“ und „Strom Heizen“ beide belegt, sagt der Daten-Checker jetzt, dass nur der Betriebsart-Zähler zählt — wer Heizen und Warmwasser getrennt misst, lässt ihn leer. [Handbuch Daten-Checker §4.3.7](HANDBUCH_DATEN_CHECKER.md#437-wärmepumpe)

**Auswertungen → Tabelle: Strom für Heizen und Warmwasser je Tag.** In der Tagesansicht gibt es zwei neue Spalten unter „Wärmepumpe“: **Strom Heizbetrieb** und **Strom Warmwasserbetrieb** — die Betriebsart-Aufteilung des Tages, dieselben Zahlen wie der Verlauf in Cockpit → Monat und die gleichnamigen Sensoren in Home Assistant, auch im CSV-Export. Sie sind nicht voreingestellt; du blendest sie über „Spalten“ ein. Wichtig: das ist eine Teilmenge des Wärmepumpen-Stroms aus mitgeschriebenen Stunden, nicht der Wert getrennter Zähler wie „WP Strom Heizen/WW“ in der Monatsansicht — die beiden nicht addieren. [Handbuch Bedienung §4.5](HANDBUCH_BEDIENUNG.md#45-tabelle-werte-werkbank)

**Auswertungen → ROI: die Betriebskosten eines nicht bewerteten Geräts zählen im Gesamt mit.** Steht bei einer Wärmepumpe ohne Wärmebedarf oder einem Gerät unter Sonstiges ohne „Ertrag/Jahr" in der Zeile „—", fehlten seine Kosten/Jahr bisher in Gesamt-ROI, Amortisationsdauer und Break-Even-Jahr — obwohl der Satz darunter „inkl. … €/Jahr Betriebskosten" sie nannte. Jetzt sind sie abgezogen; die Zeile des Geräts zeigt weiter „—", und die Summe der Spalte bleibt die Summe der Zeilen. An der Demo-Anlage (Mini-BHKW mit 300 €/Jahr) wird aus 19,7 Jahren 20,9. [Handbuch Bedienung §4.2](HANDBUCH_BEDIENUNG.md#42-roi)

**Cockpit → Tag: „Peak PV" zählt ein Balkonkraftwerk nicht doppelt.** Hat dein Balkonkraftwerk einen eigenen Leistungssensor und haben seine Module (als Kinder des Balkonkraftwerks angelegt) ebenfalls einen, stand im Tages-Peak bisher die Summe aus beiden — etwa 1,6 statt 0,8 kW. Jetzt zählt die Leistung einmal: messen alle Module, zählen die Module; misst nur ein Teil, zählt das Balkonkraftwerk mit dem Anteil, den seine Module nicht messen. Schon gespeicherte Tage zeigen den richtigen Wert, sobald sie neu berechnet werden. [Handbuch Bedienung §2.2](HANDBUCH_BEDIENUNG.md#22-tag)

**Cockpit → Live: das Soll der laufenden Stunde steht an der PV.** Im Energiefluss stand „Solar Soll ~3,9 kW“ bisher über dem Haus, mitten auf der Linie von der PV zum Haus, und war schwer zu lesen. Jetzt trägt es die PV selbst: Hast du einen PV-Erzeuger, steht es als zweite Zeile in seiner Kachel („Soll ~3,9 kW“); hast du mehrere, steht es auf dem Schild „Gesamtleistung … · Soll ~3,9 kW“ über der PV-Reihe; ohne PV-Leistungssensor steht es als Schild über dem Haus („Solar Soll ~3,9 kW“). Der Tooltip nennt die Herkunft: die Prognose für die laufende Stunde. [Handbuch Bedienung §2.1](HANDBUCH_BEDIENUNG.md#21-live)

**Texte mit den heutigen Orten:** Hinweise, die noch „Sensor-Mapping“ oder alte Einstellungs-Seiten nannten, zeigen jetzt auf Einstellungen → Datenquellen; der Live-Tagesverlauf nennt keine Quelle mehr, die nicht stimmen muss.

## v4.2.1 — 2. November 2026

**Komponenten → Wärmepumpe, Wallbox, E-Auto: das Schaubild passt ins Fenster und hat einen eigenen Fokus.** Das Bild im
Block „Überblick" wird nie höher als das Fenster — bei Full HD war es bisher unten abgeschnitten. Oben rechts im Bild öffnet
**⤢** das Schaubild allein im Vollbild, wo es die ganze Höhe nutzt (auch im Fokus des ganzen Blocks füllt es jetzt die Höhe).
Mit **„Link / Einbetten"** holst du die Adresse für eine Karte im Home-Assistant-Dashboard, etwa
`#/komponenten/wallbox?fokus=ueberblick:schaubild`; hast du zwei Wallboxen oder zwei Autos, steht das gewählte Gerät mit in der
Adresse (`&geraet=31`), und die Karte zeigt genau dieses. [Handbuch Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

**Komponenten → Wärmepumpe, Wallbox, E-Auto: Themen-Kacheln, die man lesen kann.** Bisher standen zwei Einträge in einer
Kachel, und weil der Platz nicht reichte, kürzte eedc die Beschriftung — am Handy blieben nackte Werte. Jetzt ist ein Thema
mit **einem** Eintrag eine gewöhnliche Wert-Kachel mit Bezeichnung und Wert, wie „Außen 5,0 °C". Ein Thema mit **mehreren**
Einträgen ist eine Gruppe wie eine Geräte-Kachel: groß der Wert des ersten Eintrags („locked"), darunter seine Bezeichnung
(„Türen") und „Fahrzeugzustand (3)"; ein Klick oder Tipp zeigt alle mit Wert und Stand. Welcher Eintrag oben steht, stellst du in den Datenquellen mit den Pfeilen ein. [Handbuch Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

## v4.2.0 — 2. November 2026

**Einstellungen → Datenquellen: eigene „Themen" an Wärmepumpe, Wallbox und E-Auto.** Unter den Feldern eines Geräts steht
ein neuer Block „Themen". Darin legst du Themen an — etwa „Fahrzeugzustand" mit den Einträgen „Türen" und „Reifen vorne
links" — und ordnest jedem Eintrag eine beliebige Entität aus Home Assistant zu (Schloss, Reifendruck, Service-Termin,
evcc-Ladeplan …) oder ein MQTT-Topic. eedc zeigt den Wert so, wie Home Assistant ihn liefert; für Klartext ordnest du einen
Template-Helfer zu. Die Reihenfolge stellst du mit den Pfeilen ein. [Handbuch Einstellungen §7.11](HANDBUCH_EINSTELLUNGEN.md#711-themen-frei-gewählte-entitäten)

**Komponenten → Wärmepumpe, Wallbox, E-Auto: deine Themen im Schaubild und in „Auf einen Blick".** Jedes Thema mit Wert ist
eine eigene Kachel oben im Bild (bei der Wärmepumpe rechts neben der Außentemperatur): die ersten zwei Einträge stehen in der
Kachel („Türen · locked"), alle im Tooltip. Ist die Zeile zu lang, kürzt eedc zuerst die Beschriftung — der Wert bleibt ganz.
Wird die Reihe voll, rücken die Themen als Erste in „Weitere". Rechts gibt es die neue Karte **„Themen"** mit allen
Einträgen; der Tooltip einer Zeile nennt die Entität bzw. das Topic und den Stand. Die Karte ist wie „Heute" und „Betrieb"
einzeln parkbar. [Handbuch Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

**Demo-Modus und Galerie:** Die Demo zeigt jetzt an Wärmepumpe, Wallbox und E-Auto auch Themen und den Standort des Autos;
die Galerie auf der Website hat neue Bilder dazu, auch vom Handy und aus den Datenquellen.

**Besser lesbar:** In Kacheln mit Füllstand (Speicher, Wallbox, E-Auto) steht die zweite Zeile jetzt dunkel statt in der Farbe
der Füllung, und bei Wallbox und E-Auto rücken die Karten neben dem Schaubild ohne Leerfläche zusammen. Beim E-Auto passt der
Kilometerstand unter der Reichweite wieder in die Kachel („23.037 km"), und am Handy steht der Eigenverbrauchs-Ring in der
Gerätekarte unter dem Ladestand, statt Ladestand und Reichweite übereinanderzuschieben.

## v4.1.12 — 1. November 2026

**Komponenten → Wallbox und E-Auto: neuer Block „Überblick" — was am Ladepunkt gerade geschieht.** Ganz oben steht jetzt
„Auf einen Blick" (daneben das Schaubild, siehe unten). An der Wallbox sagt **ein Chip**, was los ist — „Lädt · PV",
„Wartet · PV", „Verbunden", „Kein Fahrzeug" —, darunter die Ladeleistung, dein Auto mit Ladestand, Reichweite und einer
Leiste mit Zielmarke, und eine Zeile „3 Phasen · 16 A · 9,8 kWh in dieser Sitzung · 2 h 10 min". Am E-Auto steht der
Ladestand groß mit Ziel und Reichweite, wo es steht („an ‹Wallbox›", „Zu Hause"/„Unterwegs") und, wenn du es als
Dienstwagen führst, ein Chip. Dafür gibt es in *Einstellungen → Datenquellen* den neuen Abschnitt **„Zustand & Sitzung"**:
Ladezustand, Lademodus, Sitzung, Ladestrom, Phasen, Ladeziel, Restzeit, Reichweite, Standort — alles optional, alles nur
angezeigt, nichts gespeichert. Den Zustand zeigt eedc nur, wenn ein Sensor ihn meldet; aus der Leistung schließt es nie auf
„lädt". Welche Werte eedc versteht (SMA EV Charger, evcc, Smart, go-eCharger) und wie du jede andere Integration mit einem
Template-Sensor anbindest, steht am Feld und im Handbuch. Derselbe Chip erscheint in *Cockpit → Live* an der Wallbox-Kachel,
wenn sie nicht lädt ([Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox),
[Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität)).

**Wallbox: welches Auto angeschlossen ist — auch bei mehreren Wallboxen — und „Gastfahrzeug".** Meldet deine
Ladesteuerung, welches Fahrzeug am Ladepunkt hängt (evcc, openWB), ordnest du das in *Einstellungen → Datenquellen* dem
neuen Feld **„Fahrzeug am Ladepunkt"** zu und trägst am E-Auto (*Einstellungen → Investitionen*) die **„Kennung in der
Steuerung"** ein — den Namen, unter dem die Steuerung dein Auto führt. Dann nennt die Wallbox-Karte genau dieses Auto, auch
wenn zwei Wallboxen gleichzeitig laden, und ein Firmenwagen heißt dort „Dienstwagen ‹Name›". Meldet die Steuerung kein
Fahrzeug, obwohl eines angesteckt ist, steht dort „Gastfahrzeug lädt". Einen Namen, den keines deiner Autos trägt, zeigt
die Karte als „Fahrzeug der Steuerung unbekannt" — der Daten-Checker nennt den Namen und sagt, wo du ihn einträgst. Ohne
Fahrzeugerkennung (go-eCharger, SMA, Easee) bleibt alles wie bisher; erraten wird nichts
([Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox),
[Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität)).

**evcc: der Ladezustand-Chip ohne Template-Sensor.** evcc meldet den Zustand am Ladepunkt in drei Schaltern — verbunden,
lädt, freigegeben. Die ordnest du jetzt direkt den drei neuen Feldern **„evcc: Fahrzeug verbunden"**, **„evcc: lädt"** und
**„evcc: Laden freigegeben"** zu (der Sensor-Vorschlag findet sie), und eedc zeigt daraus „Lädt", „Wartet", „Verbunden"
oder „Kein Fahrzeug" — der Umweg über einen eigenen Template-Sensor entfällt. Hast du schon einen Ladezustand-Sensor, gilt
weiter er. Ohne Home Assistant reicht das MQTT-Gateway an diese Felder (und an Lademodus und Fahrzeugname) jetzt den Text
weiter; für einen evcc-Ladepunkt gibt es dafür das Preset „evcc Ladepunkt", das Leistung, Sitzung, Restzeit, Phasen,
Lademodus, Zustand, Fahrzeugname und den Zählerstand der Wallbox mit den richtigen Einheiten anlegt (in den Datenquellen über „Preset anwenden …")
([Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität)).

**Wallbox und E-Auto: „Betrieb heute".** Die dritte Karte in „Auf einen Blick" sagt, wie viele Stunden die Wallbox heute
geladen hat, verbunden war, gewartet hat oder fertig stand — und wie oft heute ein Ladevorgang begann („Ladevorgänge
heute: 2"). Am E-Auto stehen die Stunden „Lädt" und „Verbunden" und, wenn du den Standort zugeordnet hast, wie lange es zu
Hause und unterwegs war. Dafür schreibt eedc ab jetzt für Ladezustand, Ladezustand des Fahrzeugs und Standort mit, welchen
Anteil jeder Stunde welcher Zustand hatte — aus Home Assistant und ebenso über MQTT, auch für evcc mit den drei Schaltern.
Die Karte beginnt mit dem Tag der Zuordnung, nicht rückwirkend ([Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox),
[Berechnungen → Stunden je Zustand](BERECHNUNGEN.md#stunden-je-zustand)).

**Wallbox und E-Auto: Kilometerstand, Fahrt heute und PV-Anteil heute.** Hast du am E-Auto einen Kilometerzähler
zugeordnet (Auto-Integration oder OBD), zeigt die Gerätekarte den **Kilometerstand**, und die Karte „Heute" sagt, wie weit
das Auto heute **gefahren** ist und wie viel Strom es dafür **verbraucht** hat (Fahrverbrauch-Zähler) — aus den
abgeschlossenen Stunden des Tages. An der Wallbox trägt die Karte „Heute" jetzt groß den **PV-Anteil heute** mit der
Herleitung („9,8 kWh PV ÷ 14,7 kWh") — nur, wenn deine Wallbox beides misst: die geladene Menge und den PV-Anteil davon.
Geschätzt wird hier nichts. **Presets wieder in der Oberfläche:** unter *Einstellungen → Datenquellen* gibt es an der
Wallbox (und an Speicher und Steckdosen) den Knopf „Preset anwenden …" — etwa „evcc Ladepunkt": Variablen prüfen,
anwenden, und die Felder stehen auf „Gateway". Vorhandene Gateway-Zuordnungen derselben Felder ersetzt das Preset
([Bedienung §3.5](HANDBUCH_BEDIENUNG.md#35-e-auto), [Einstellungen §7.10](HANDBUCH_EINSTELLUNGEN.md#710-zustand-und-sitzung-e-mobilität),
[Berechnungen → PV-Anteil heute](BERECHNUNGEN.md#pv-anteil-heute)).

**Wallbox und E-Auto: das Schaubild — „Ladepunkt" und „Fahrzeug".** Neben „Auf einen Blick" steht jetzt ein Bild mit den
Kacheln aus dem Energiefluss, wie bei der Wärmepumpe. An der **Wallbox** blickst du in die offene Garage: an der Wandbox
die Wallbox-Kachel, am Zählerkasten „Ladung heute" (mit dem PV-Anteil, wenn deine Wallbox ihn misst), am Stecker die
laufende Sitzung und am Auto sein Ladestand — wenn eedc weiß, welches Auto dort steht. Am **E-Auto** siehst du ein
durchscheinendes Auto an der Säule: „Laden" mit der Leistung und dem Zustand, den Ladestand am Akku, die Reichweite am
Cockpit, „Gefahren heute" am Vorderrad und den Standort. Das Bild gehört dem Gerät, das du oben im Selektor gewählt hast —
eine andere Wallbox oder ein anderes Auto wählst du dort. Was fehlt, nennt die Zeile unter dem Bild mit dem Weg zu den
Datenquellen ([Bedienung §3.5](HANDBUCH_BEDIENUNG.md#35-e-auto), [Bedienung §3.6](HANDBUCH_BEDIENUNG.md#36-wallbox)).

**Überblick: Gerät, Heute und Betrieb einzeln parken.** In „Auf einen Blick" an Wärmepumpe, Wallbox und E-Auto parkst du
jetzt jede Karte für sich — Rechtsklick oder oben lange drücken, wie im Cockpit. Ist das Schaubild geparkt, stehen die
übrigen Karten nebeneinander; sind alle Karten geparkt, nimmt das Schaubild die volle Breite. Hattest du „Auf einen Blick"
als Ganzes geparkt, bleiben die drei Karten geparkt; der Chip „Auf einen Blick" auf dem Parkplatz holt alle drei zurück
([Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)).

**Komponenten: lesbare Einstellungen, keine Nullen ohne Aussage.** Der Block „Einstellungen" nennt die Parameter jetzt
so wie das Formular — „Max. Ladeleistung (kW)" statt „max ladeleistung kw", „Wärmepumpenart: Luft/Wasser" statt
„luft_wasser" —, und die Wallbox-Karte zeigt Phasen, Ladestrom und Restzeit nur, wenn sie über 0 liegen.

**Zeiten als Stunden und Minuten.** „Betrieb heute" an Wärmepumpe, Wallbox und E-Auto, die Betriebsstunden eines Tages,
„Ø Laufzeit/Start" und die Sonnenstunden in *Cockpit → Live* zeigen eine Dauer jetzt als „2 h 36 min" statt „2,6 h".

**Auswertungen → Tabelle: neue Spalten für E-Mobilität und Wärme/Klima.** Im Spalten-Picker findest du jetzt im Monat
den **Fahrverbrauch**, den **Verbrauch in kWh/100 km** (in der Summenzeile über alle km gerechnet), die **Ladung extern**
(kWh und €), **V2H**, die **Ladevorgänge**, die **Arbeitszahlen Heizen, Warmwasser und Kühlen**, den Strom **nach
Betriebsart** (Kühlen, Lüften, Entfeuchten, nicht aufgeteilt), die **Kälte**, die **Zusatzheizung**, die
**Speicher-Netzladung**, die **Ø Außentemperatur** und die **dienstlichen Ladekosten**. Am Tag kommen **Gefahren (km)**,
**Fahrverbrauch**, **Wallbox-Ladung**, **Ladevorgänge**, **V2H**, die **Starts** und die **Betriebszeit** der Wärmepumpe
(in Minuten), die **Vollzyklen** des Speichers, **Temperatur min**, **Börsenpreis min** und die **Abgabe an Dritte** dazu,
außerdem die **Wärme**, die **Kälte**, der **Strom nach Betriebsart** und die **Zusatzheizung** der Wärmepumpe je Tag — sind diese eingeblendet,
zeigt die Tabelle eine Lade-Anzeige, bis alle Tage gerechnet sind (bei einem Jahr einige Sekunden).
Alles ist abwählbar und nicht voreingestellt; jede Zahl ist dieselbe wie in Cockpit und Hub. Die Arbeitszahlen eines
einzelnen Tages stehen weiterhin in *Cockpit → Tag* ([Bedienung §4.5](HANDBUCH_BEDIENUNG.md#45-tabelle-werte-werkbank)).

**Stromrechnung mit dem Grundpreis deines Wärmepumpen- oder Wallbox-Tarifs.** Hast du für die Wärmepumpe oder die
Wallbox einen zweiten Zähler mit eigenem Tarif eingetragen, zählt sein Grundpreis jetzt mit: Die Netzbezug-Kosten in
*Cockpit → Monat/Jahr*, *Auswertungen → Tabelle*, der Übersicht und im PDF-Monatsbericht tragen die Grundpreise aller
Tarife, die im Monat gelten, und „davon Grundgebühr" nennt die Aufteilung („Standard 14,00 € · Wärmepumpe 10,00 €").
Bisher fehlte er — die Stromrechnung stand um ihn zu niedrig, das Monatsergebnis um ihn zu hoch. Ohne eigenen Tarif ändert
sich nichts ([Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)).

**Netzbezug zum WP- und Wallbox-Tarif: Stromrechnung und Ersparnis mit beiden Tarifen genau.** Hast du für die
Wärmepumpe oder die Wallbox einen eigenen Tarif, rechnet dein Versorger einen Teil deines Netzbezugs zu diesem Tarif ab —
welchen, wusste eedc bisher nicht und rechnete den ganzen Netzbezug zum Haushaltstarif. Neu gibt es an der Wärmepumpe das
optionale Feld **„Netzbezug zum WP-Tarif"** und an der Wallbox **„Netzbezug zum Wallbox-Tarif"** (*Einstellungen →
Datenquellen*, mit eigenem Tarif in der ersten Reihe, sonst unter „Weitere Größen erfassen"; auch im Monatsabschluss und
als CSV-Spalte). Ordnest du die Menge zu — in einer Zählerkaskade *Z1-Bezug minus Z2-Bezug* als Template-Sensor —, rechnet
die Stromrechnung diesen Teil zum Komponenten-Tarif und den Rest zum Haushaltstarif, und die Eigenverbrauchs-Ersparnis
bewertet den PV-Strom der Wärmepumpe zum WP-Tarif. Die Herleitung der Ø-Preis-Kachel nennt die Teile („117,9 kWh × 30,0
ct + 256,0 kWh × 22,0 ct (Wärmepumpe)"). Ohne das Feld oder ohne eigenen Tarif ändert sich nichts.

Mit einer Langzeitstatistik des Sensors in Home Assistant (bzw. einer eigenen Summe auf MQTT) rechnet auch **Cockpit →
Tag** jede Stunde mit beiden Tarifen — die Summe der Tage ist der Monat, auch mit HT/NT-Tarif. Der **laufende Monat**
rechnet schon vor dem Monatsabschluss mit dem Feld. An der **Wallbox** ist der gemessene Wert jetzt deine Netzladung —
auch wenn evcc einen anderen Anteil meldet; die E-Mob-Ersparnis rechnet damit. **Prognose und Wirtschaftlichkeit**
nehmen den gemessenen PV-Anteil deiner Wärmepumpe der letzten zwölf Monate. Der **Daten-Checker** (jetzt „Strompreise –
eigener WP-/Wallbox-Tarif") rät dir, das Feld zuzuordnen, wo es fehlt, und warnt bei unplausiblen Werten, bei einer
Abweichung zu evcc und bei einem parallelen Zähler, der im Netzbezug der Anlage fehlt. Im Monat der Zuordnung rechnet eedc
noch ohne das Feld — sein Wert deckt dort nur einen Teil des Monats ([Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif),
[Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)). Das gilt an der Wallbox auch für die Netzladung: im
Monat der Zuordnung bleibt sie evcc bzw. die Tagesquote. Im **laufenden Monat** rechnet die Stromrechnung jetzt auch den
Teil der Wallbox zum Wallbox-Tarif, sobald ihr Sensor den Monat deckt.

**Wärmepumpe und Wallbox hinter einem gemeinsamen Zähler.** Hängt die Wallbox am Zähler der Wärmepumpe und rechnet dein
Versorger beide zu einem Tarif ab (z. B. §14a Modul 2), wählst du unter *Einstellungen → Strompreise* die neue Verwendung
**„Wärmepumpe und Wallbox (gemeinsamer Zähler)"**. Der Tarif gilt dann für beide Geräte, sein Grundpreis zählt einmal, und
das Feld an der Wärmepumpe heißt **„Netzbezug zum WP-/Wallbox-Tarif (gemeinsamer Zähler)"** — dort trägst du den
gemeinsamen Netzbezug ein (*Zähler vor beiden Geräten minus Zähler danach*). eedc rechnet die Stromrechnung damit genau
und teilt den gemeinsamen Netzbezug für die Ersparnis wie zwei getrennte Zähler: die Wallbox mit ihrer Netzladung (evcc
bzw. Tagesquote), die Wärmepumpe mit dem Rest. Je Tag rechnet die Stromrechnung stundengenau, die Ersparnis ohne diese
Teilung — der Monat trägt den genauen Wert; der Daten-Checker nennt die Monate und warnt, wenn ein eigener Tarif daneben
Vorrang hat oder an der Wallbox ein Wert steht, der dort nicht zählt ([Wärme & Klima, Schritt 6b](HANDBUCH_WAERME_KLIMA.md#schritt-6b--netzbezug-zum-wp-tarif-optional-nur-mit-eigenem-wärmepumpen-tarif)).

## v4.1.11 — 27. Oktober 2026

**Daten-Checker: kein falscher „Sprung in Home Assistant“ mehr am PV-Tagesertrag, gleich wann der Wechselrichter seine 0
schreibt.** Zwei Korrekturen (4.1.9, 4.1.10) hatten den Tageszähler nur an der Stelle seiner 0 erkannt — Mitternacht, dann
erste Morgenzeile. Schrieb Home Assistant nachts noch eine einzelne Zeile mit dem Vortagswert oder meldete der Wechselrichter
die 0 schon am Abend, stand die Warnung mit der Anweisung, die HA-Statistik zu ändern, weiter da. Jetzt erkennt eedc den
Tageszähler an seiner Größe: sein Stand kommt nie über einen Tag hinaus, ein Gesamtzähler liegt weit darüber. Deine
HA-Statistik war in diesen Fällen richtig, nichts musste korrigiert werden. Einen echten Aussetzer (kurz 0, nächste Stunde
wieder der alte Stand) meldet die Prüfung weiter, am Tageszähler wie am Gesamtzähler
([Daten-Checker §4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)).

**Cockpit → Live: der Energiefluss sagt mehr, ohne größer zu werden.** Im Haus-Kreis steht unter der Zahl jetzt **„Rest"** —
die Zahl war schon immer der Verbrauch, den eedc keinem einzeln gezeigten Gerät zuordnen kann. Direkt darunter steht
**„gesamt …"**: was dein Haus gerade insgesamt verbraucht (nachts also Netzbezug minus das, was der Speicher aus dem Netz
lädt); ohne Netz-Sensor fehlt die Zeile. Die Netz-Kachel nennt ihre Richtung als Wort („Bezug", „Einspeisung", „Balance"),
im Lite-Modus zeigt eine kleine Pfeilspitze am Haus, wohin jede Linie fließt, und der Modus einer Wärmepumpe steht als
farbiger Chip. Meldet Home Assistant, dass deine Wärmepumpe gerade **Leerlauf** hat (Modus Heizen, Verdichter pausiert),
wird der Chip blass und heißt „Leerlauf" — im Tooltip und im Block „Überblick" steht „Heizen · Leerlauf". eedc leitet
Ruhe nicht aus einer niedrigen Leistung ab: ohne diese Meldung bleibt es bei „Heizen"
([Bedienung §2.1](HANDBUCH_BEDIENUNG.md#21-live), [Wärme & Klima → Schritt 4](HANDBUCH_WAERME_KLIMA.md#schritt-4--betriebsart-erfassen-optional-aber-lohnend)).

**Komponenten → Wärmepumpe: neuer Block „Überblick" mit Schaubild und Live-Kacheln.** Ganz oben steht jetzt ein Bild
einer Wärme/Klima-Anlage, darauf dieselben Kacheln wie im Energiefluss von *Cockpit → Live* — für jeden Wert, dem du einen
Sensor zugeordnet hast: Leistung und Modus jedes Geräts, Warmwasser-Temperatur, Strom heute, Innengeräte einer Klimaanlage,
Außentemperatur. Das Bild zeigt immer alle Gerätearten; welche deine Anlage hat, zeigen die Kacheln, und was ohne Sensor ist,
nennt die Zeile darunter. Die Technik steht oben, die Räume unten: Geräte, Warmwasser, Strom und Außentemperatur in der oberen
Reihe, Vorlauf · Rücklauf und Wärme heute an Fußbodenheizung oder Heizkörper und die Innengeräte einer Klimaanlage in der
unteren — würde eine Linie dabei eine andere kreuzen, wechselt die Kachel die Reihe. Am Desktop steht die Wärmepumpe links
neben dem Technikraum und die Klima-Außeneinheit rechts unter ihrem Objekt, wie Netz und Speicher im Energiefluss, wenn der
Platz frei bleibt; sonst in ihrer Reihe. Rechts fasst „Auf einen Blick" das gewählte Gerät zusammen — Modus, Leistung, Temperaturen, heute
Strom, Wärme und Arbeitszahl — und zeigt den Eigenverbrauch der ganzen Anlage. Solange der Block aufgeklappt ist, aktualisiert
er sich alle 5 Sekunden ([Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe),
[Wärme & Klima → Schaubild](HANDBUCH_WAERME_KLIMA.md#schaubild)).

**Wärmepumpe: „Auf einen Blick" in Karten — mit „Betrieb heute" und der Kachel „Wärme heute".** Rechts neben dem
Schaubild stehen jetzt Karten statt einer Liste: oben das Gerät mit seiner Leistung groß und daneben der Ring
„Eigenverbrauch (Anlage)" — eine Zahl der ganzen Anlage, nicht der Wärmepumpe —, darunter Warmwasser, Zusatzheizung,
Vorlauf, Rücklauf, Spreizung und Außentemperatur. Die Karte „AZ heute" zeigt die Arbeitszahl des Tages groß und darunter,
womit sie gerechnet ist („23,0 kWh Wärme ÷ 3,3 kWh Strom"), dazu Heizen und Warmwasser einzeln. Neu ist **„Betrieb heute"**:
wie viele Stunden die Wärmepumpe heute geheizt, Warmwasser bereitet oder gekühlt hat — aus der Mitschrift deines
Betriebsmodus-Sensors in Home Assistant; Leerlauf zählt dabei zum Modus. Im Bild steht je Gerät die **Wärme heute** am
Heizkreis, sobald ein Wärmemengenzähler zugeordnet ist. Die Zahlen sind dieselben wie bisher
([Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe), [Wärme & Klima → Schaubild](HANDBUCH_WAERME_KLIMA.md#schaubild)).
Auch *Einstellungen → Datenquellen* zeigt eine Wärmepumpe jetzt in Karten je Betriebsart — Heizen, Warmwasser, Kühlen mit
farbiger Kopfzeile, «Gerät gesamt» mit Leistung, Betriebsmodus, Vorlauf und Rücklauf vorn; darunter der Hinweis, dass die
Betriebsarten aus der Investition folgen, mit dem Link zum Bearbeiten
([Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#72-die-fläche)).

**Wärmepumpe: Vorlauf, Rücklauf und Zusatzheizung im Überblick.** Unter *Einstellungen → Datenquellen* kannst du jeder
Wärmepumpe jetzt einen Sensor für **Vorlauf**, **Rücklauf** und die **Leistung der Zusatzheizung** (Heizstab) zuordnen —
im Block *Gerät gesamt*, gleich welche Bauart. Im Block „Überblick" erscheinen sie als Kacheln („34,2 → 29,1 °C",
„Zusatzheizung 1.500 W"), „Auf einen Blick" nennt dazu die Spreizung und zeigt „Zusatzheizung aktiv", solange der Heizstab
läuft. Auch die Warmwasser-Temperatur steht jetzt je Gerät. Die Werte sind reine Anzeige: aus der Heizstab-Leistung rechnet
eedc keine Menge. Trägt der Sensor in Home Assistant `state_class: measurement`, übernimmt eedc seine Stundenmittel aus der
Langzeitstatistik — rückwirkend, so weit sie zurückreicht; fehlt das, sagt es der Daten-Checker („Sensor ohne
Langzeitstatistik"). Über MQTT schreibt eedc die Stundenmittel selbst mit (siehe unten) ([Wärme & Klima → Schritt 6](HANDBUCH_WAERME_KLIMA.md#schritt-6--live-werte-optional),
[Bedienung §3.4](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)).
Die Kachel „Vorlauf · Rücklauf" steht am Heizkreis deines Hauses — an der Fußbodenheizung oder am Heizkörper, je nachdem,
was du am Gerät unter *Vorlauftemperatur* eingetragen hast (ohne Angabe am Hydraulikmodul); stehen viele Kacheln in einer
Reihe, zeigt sie ganze Grad.

**Wärmepumpe: „AZ ohne Zusatzheizung" neben der Arbeitszahl.** Hat deine Wärmepumpe einen Heizstab und misst du seinen
Strom als kWh-Zähler, ordne ihn unter *Einstellungen → Datenquellen* dem neuen Feld **Strom Zusatzheizung** zu (Block
*Gerät gesamt*). eedc zeigt dann neben der Arbeitszahl eine zweite Zahl: dieselbe Rechnung ohne den Heizstab, der Strom
1 : 1 in Wärme wandelt — in *Cockpit → Tag*, *Monat* und *Jahr* unter „Je Funktion", im Komponenten-Hub als Kennzahl und in der
Monatstabelle als Spalte. Die Arbeitszahl mit Heizstab bleibt die Hauptzahl; Stromverbrauch, Kosten, Ersparnis und CO₂
ändern sich nicht. Ohne Zähler erscheint nichts — aus der Heizstab-Leistung rechnet eedc keine Menge hoch
([Wärme & Klima → Schritt 6a](HANDBUCH_WAERME_KLIMA.md#schritt-6a--strom-zusatzheizung-optional)).

**Cockpit → Tag: Vorlauf und Rücklauf über den Tag, die Wärme nach Funktion.** Hast du deiner Wärmepumpe Vorlauf und
Rücklauf zugeordnet, zeigt der Block *Wärme/Klima* jetzt das Element **Temperaturen**: Vorlauf und Rücklauf je Stunde mit
der Spreizung als Fläche dazwischen, dazu die Warmwasser-Temperatur. Darüber steht **Ø Vorlauf und Ø Spreizung der
Stunden, in denen die Wärmepumpe lief** — die Stillstandsstunden zählen nicht mit. Bei mehreren Wärmepumpen wählst du das
Gerät über dem Diagramm. Die Stundenwerte holt eedc aus der Langzeitstatistik deiner Sensoren in Home Assistant, auch für
zurückliegende Tage. Misst du die Wärme getrennt für Heizen und Warmwasser, stapelt der Verlauf in der Sicht „nach Funktion"
jetzt auch die **Wärme** neben dem Strom — mit einem eigenen Stück „Wärme nicht je Funktion gemessen" für das, was ein
gemeinsamer Wärmezähler misst. Die Arbeitszahl-Kachel heißt am Tag **„AZ heute"**, und unter „Je Funktion" zeigt jede
Arbeitszahl beim Überfahren ihre Rechnung. Mit nur einer Wärmepumpe entfällt die Tabelle „Zahlen je Gerät" — sie hätte nur
die Kacheln wiederholt; der Link in den Komponenten-Hub bleibt
([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md#wo-die-fläche-in-der-app-erscheint), [Bedienung §2.2](HANDBUCH_BEDIENUNG.md#22-tag)).
„AZ ohne Zusatzheizung" folgt jetzt im Tag derselben Regel wie im Monat: eine Klimaanlage, die nur gekühlt hat, sperrt die
Zahl nicht mehr.

**Einstellungen → Datenquellen: die Wärmepumpe nach Betriebsart.** Die Felder einer Wärmepumpe oder Klimaanlage stehen jetzt
in Blöcken *Gerät gesamt · Heizen · Warmwasser · Kühlen* (bei Klimaanlagen auch *Lüften · Entfeuchten*), jeder mit einem
Status im Kopf: „vollständig", „fehlt: Strom, Wärme", „aus Betriebsmodus abgeleitet" oder „passiv". So siehst du auf einen
Blick, welche Betriebsart eedc vollständig misst. Die Blöcke folgen deinem Gerät: eine Brauchwasser-Wärmepumpe hat kein
*Heizen*, eine Klimaanlage kein *Warmwasser*, und *Kühlen* steht da, wenn dein Gerät kühlt — bei einer Wärmepumpe, sobald
an ihr die Kühlung (aktiv oder passiv) eingetragen ist, auch ohne Kühlzähler. Was selten vorkommt, bleibt unter „Weitere
Größen erfassen" erreichbar. Am Zähler „Strom Heizbetrieb" steht jetzt dazu, dass er Vorrang vor „Strom Heizen" hat — wer getrennt misst,
lässt ihn leer. Andere Gerätetypen sehen aus wie bisher ([Einstellungen §7.2](HANDBUCH_EINSTELLUNGEN.md#72-die-fläche)).

**Komponenten: „Aktueller Status" heißt jetzt „Kennzahlen (gesamte Laufzeit)".** Der Block zeigt Kennzahlen über die
ganze Laufzeit deiner Komponente, keine Live-Werte — der neue Name sagt das. Deine Reihenfolge, Fokus und geparkte
Anzeigen bleiben ([Bedienung §3.1](HANDBUCH_BEDIENUNG.md#31-gemeinsamer-aufbau-je-komponente)).

**Betriebsmodus: eedc sagt, welche Werte es versteht — und meldet, wenn dein Sensor etwas anderes liefert.** Am Feld
„Betriebsmodus" unter *Einstellungen → Datenquellen* steht jetzt die Liste der Texte, die eedc kennt (etwa `heat`/`heizen`,
`cool`/`kuehlen`, `warmwasser`, `off`/`aus`). Liefert dein zugeordneter Sensor einen anderen Wert, zum Beispiel `heating`
oder `standby` aus einem eigenen Template-Sensor, nennt der Daten-Checker ihn — solche Stunden zählt eedc als unbestimmt,
ihr Strom steht unter „nicht aufgeteilt". Der Weg ist ein Template-Sensor in Home Assistant, der deine Werte in die
Texte der Liste übersetzt ([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md#welchen-sensor-eedc-lesen-kann)).

**Eigener Wärmepumpen-Tarif: der Daten-Checker nennt eine Grenze der Rechnung.** Mit dem Wärmepumpen-Tarif rechnet eedc
die Stromkosten der Wärmepumpe; die Ersparnis der PV-Anlage bewertet den Strom, den die Wärmepumpe aus deiner PV bezieht,
aber weiter zum Haushaltstarif — wie groß dieser Anteil ist, weiß eedc nicht. Weichen beide Preise ab, nennt der
Daten-Checker, um wie viel die Ersparnis höchstens abweichen kann. Deine Zahlen ändern sich nicht
([Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)).

**Wärmepumpe ohne Home Assistant: der Betriebsmodus kommt jetzt auch über MQTT.** Wer eedc ohne Home Assistant betreibt
oder den Modus aus einer anderen Steuerung bekommt, schickt ihn an das eedc-Topic seiner Wärmepumpe
(`…/live/inv/<gerät>/betriebsmodus`) — als Wort (`heizen`, `warmwasser`, `kuehlen` …) oder als Zahl: **0** Aus, **1** Heizen,
**2** Warmwasser, **3** Kühlen, **4** Lüften, **5** Entfeuchten. eedc zeigt den Modus dann wie mit einem HA-Sensor im
Energiefluss und im Wärmepumpen-Hub und schreibt ihn stündlich mit; daraus entstehen „Strom nach Betriebsart" und
„Betrieb heute". Die Mitschrift beginnt mit dem ersten empfangenen Wert, frühere Tage bleiben ohne Aufteilung; „Leerlauf"
gibt es nur über Home Assistant. Unter *Einstellungen → Datenquellen* wählst du am Feld „Betriebsmodus" die Quelle
**Inbound** und siehst dort, was ankommt und wie eedc es versteht. Die Zahlen 0 bis 5 gelten nur über MQTT; an einem
HA-Sensor bleibt eine Zahl wie bisher „unbestimmt" — sie ist dort ein Rohwert deines Geräts
([Wärme & Klima → Modus über MQTT](HANDBUCH_WAERME_KLIMA.md#ohne-home-assistant-der-modus-über-mqtt)).

**Ohne Home Assistant: Stundenwerte für Temperaturen, Leistungen und Ladestand aus MQTT.** Was Home Assistant aus seiner
Langzeitstatistik liefert, schreibt eedc für MQTT jetzt selbst mit: alle 5 Minuten das zeitgewichtete Mittel jedes
Live-Werts (Vorlauf, Rücklauf, Warmwasser-Temperatur, Leistungen, Zusatzheizung, Ladestand), daraus je Stunde Mittel,
Minimum und Maximum. Damit bekommst du auch ohne Home Assistant in *Cockpit → Tag* das Temperatur-Diagramm mit Ø Vorlauf
und Ø Spreizung. Senden bei jeder Änderung genügt — ein Wert gilt, bis der nächste kommt; eine Wärmepumpe, die alle paar
Minuten an- und ausgeht, ergibt ihren mittleren Verbrauch. Die Stundenwerte beginnen mit der Zuordnung, frühere Tage bleiben
leer; fällt der Broker aus, bleibt die Zeit eine Lücke. Ist einem Feld ein Home-Assistant-Sensor zugeordnet, gilt weiter
der; Stundenpreise und Kosten kommen nur aus einem Home-Assistant-Preissensor. Der **Tagesverlauf** aus MQTT zeigt jetzt
ebenfalls diese 5-Minuten-Mittel statt einzelner Momentanwerte
([Wärme & Klima → Schritt 6](HANDBUCH_WAERME_KLIMA.md#schritt-6--live-werte-optional)).

**Ohne Home Assistant: der Tagesverlauf auch, wenn deine Werte nur über MQTT kommen.** Schickst du die Leistungen
deiner Geräte nur an die eedc-Topics, ohne unter *Einstellungen → Datenquellen* etwas zuzuordnen, blieb das Diagramm
„Tagesverlauf" in *Cockpit → Live* bisher leer. Jetzt zeichnet eedc es aus seinen eigenen 5-Minuten-Aufzeichnungen —
ab der ersten Aufzeichnung, frühere Stunden bleiben leer. Auch die Stundenwerte je Gerät des Tages entstehen daraus,
wie bei einer Anlage mit Zuordnung ([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Mit Home Assistant: der Tagesverlauf auch für Geräte, die nur über MQTT liefern.** Läuft eedc als Home-Assistant-App,
deine Geräte schicken ihre Leistung aber an die eedc-MQTT-Topics statt über einen Home-Assistant-Sensor, blieb das
Diagramm „Tagesverlauf" in *Cockpit → Live* leer, und die Stundenwerte des Tages hatten keine Werte je Gerät. Jetzt
zeichnet eedc diese Geräte aus seinen 5-Minuten-Aufzeichnungen — auch gemischt: Geräte mit Home-Assistant-Sensor kommen
weiter aus Home Assistant, die übrigen aus MQTT, Netz und Gesamt-PV aus Home Assistant, wenn du sie dort zugeordnet hast.
Die Kurve beginnt mit der ersten Aufzeichnung; frühere Stunden bleiben leer
([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

## v4.1.10 — 24. Oktober 2026

**Daten-Checker: kein „Sprung in Home Assistant“ mehr am PV-Tagesertrag eines nachts abgeschalteten Wechselrichters.**
Liefert dein Wechselrichter nachts keinen Wert, setzt Home Assistant den Tagesertrag erst in der ersten Stunde mit Werten
am Morgen auf 0 — nicht um Mitternacht. Die Prüfung erkennt den Tageszähler jetzt auch daran und meldet keinen Sprung
mehr, wenn die erste helle Stunde nach einem schwachen Tag den Vortag schon fast erreicht. Deine HA-Statistik war in
diesem Fall richtig; ändern musst du nichts
([Daten-Checker §4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)).

**Wärmepumpe: Heizen und Warmwasser im Balken der Betriebsarten, wenn du sie getrennt misst.** Misst du Strom Heizen
und Strom Warmwasser getrennt und hast daneben einen Zähler für eine Betriebsart (etwa den Kühlbetrieb) zugeordnet,
zeigt *Strom-Aufteilung nach Betriebsart* jetzt Heizen und Warmwasser mit deinen gemessenen Werten — bisher stand dort
Heizen 0 und alles unter „nicht aufgeteilt“. Das gilt für Tag, Monat, Wärme/Klima-Verlauf, Komponenten-Hub,
Monatsbericht und die HA-Sensoren; deine Arbeitszahlen ändern sich nicht
([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md#schritt-4--betriebsart-erfassen-optional-aber-lohnend)).

## v4.1.9 — 22. Oktober 2026

**Vergangene Monate ohne Abschluss auch ohne Home Assistant:** *Cockpit → Monat* zeigt einen vergangenen Monat, den du
noch nicht abgeschlossen hast, jetzt auch dann mit PV, Netz, Eigenverbrauch und Autarkie, wenn Home Assistant gerade
nicht antwortet oder eedc ohne Home Assistant läuft — vorausgesetzt, deine Zähler decken den ganzen Monat im HA-Spiegel
oder in der eigenen Summe aus MQTT-Zählerständen. Es sind dieselben Zahlen wie im Verlauf von *Cockpit → Jahr*. Ein
Monat, den die Zähler nur teilweise abdecken, bleibt wie bisher bis zum Abschluss leer
([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat)).

**Eine Mengenquelle je Tag — gelesen seit 4.1.8, jetzt auch nicht mehr doppelt gespeichert:** An Tagen, die der
HA-Spiegel bzw. deine eigenen Zählerstände decken, rechnen jetzt alle Sichten mit denselben Stunden- und Tagesmengen
wie *Cockpit → Tag*. Neu dabei sind Speicher-Potenzial, Speicher-Sizing, effektiver Ladepreis, Grundlast, Verbrauchs-
und Korrekturprofil, Prognose-Genauigkeit und Lernfaktor, der Daten-Checker (PV-Doppelerfassung, Abweichung zu Home
Assistant, Batterie-Vorzeichen, leere Tage, Nachtrag nach eingefrorenem Zähler: an solchen Tagen kein Befund mehr, der
nur die alte gespeicherte Tageszeile betraf), die HA-Export-Sensoren `eedc_ueberschuss_heute_kwh` und
`eedc_ueberschuss_jetzt_kw` samt ihrer Zeitangaben und die Aufteilung nach Betriebsart im Wärme/Klima-Verlauf — bisher
nahmen sie dort noch die eigenen gespeicherten Stundenwerte. Gespeichert werden an solchen Tagen keine eigenen Mengen
mehr, nur noch Ladestand, Wetter, Preise, Leistungsaufteilung, Zählwerke, Spitzen und Kennzahlen; Performance Ratio,
die Einspeisung bei negativem Börsenpreis und die Aufteilung der Heimladung rechnet eedc dort aus den Stunden des
Spiegels. An den Zahlen in *Cockpit → Tag, Monat und Jahr* ändert sich nichts. Ein Monat, den der Spiegel nur teilweise
deckt, rechnet die gedeckten Tage wie *Cockpit → Tag*; ein Tag, dessen Wärmepumpe der Spiegel deckt, steht im
Wärme/Klima-Verlauf auch ohne gespeicherte Tageszeile mit seinem Strom. Ein neuer Hinweis im Daten-Checker nennt, an
wie vielen Tagen die Mengen noch aus den gespeicherten Stundenwerten kommen — kein Fehler, nichts zu tun. In der
Werkbank nennt „Tag neu aggregieren" in Vorschau und Rückmeldung die Gruppen, für die der Lauf keine Mengen schreibt.
Auswertungen über die ganze Historie sind ab dem zweiten Aufruf wieder etwa so schnell wie zuvor; der erste Aufruf nach
einem Neustart dauert ein paar Sekunden länger
([Daten-Checker §4.6](HANDBUCH_DATEN_CHECKER.md#46-energieprofil--zaehler-abdeckung),
[Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege), [Wärme & Klima](HANDBUCH_WAERME_KLIMA.md),
[Sensor-Referenz](SENSOR-REFERENZ.md)).

**Wärme/Klima-Verlauf mit Lücke statt 0:** Stunden, für die Home Assistant keinen eigenen Wert hat, zeigen im
Wärme/Klima-Verlauf eine Lücke statt 0; die Summe des Tages bleibt gleich.

**Performance Ratio mit BHKW richtig nachgezogen:** Hat deine Anlage einen Sonstiges-Erzeuger hinter dem Anlagenzähler
(etwa ein BHKW), zieht der nächtliche Nachzug des Archiv-Wetters dessen Erzeugung an Tagen ohne HA-Spiegel jetzt von der
PV ab, wie die tägliche Aggregation — bisher war die Performance Ratio solcher Tage zu hoch und konnte eine Meldung
„PV-Doppelerfassung" im Daten-Checker auslösen.

**Tagesliste ohne Menge vom Nachbartag:** Lag zwischen zwei Tagen aus dem HA-Spiegel ein Tag aus den eigenen
Zählerständen, zählte die Tagesliste (und *Energieprofil → Monat*) dem Tag davor die E-Mobilitäts- bzw. Sonstiges-Menge
des Zwischentags dazu. Jetzt rechnet jeder Tag nur seinen eigenen Zählerabstand.

**Sensoren ohne Summenstatistik:** Führt Home Assistant für einen Zähler keine Summe (kein `state_class: total` bzw.
`total_increasing`), bleibt sein Monatswert bei „Aus HA laden", Import und Monatsabschluss-Vorschlag jetzt leer, statt
aus dem Zustandsverlauf geschätzt zu werden — wie im HA-Energie-Dashboard. Eine 0 erscheint dabei nirgends.

**„Wetter heute“ zeichnet die Kurve der gewählten Quelle:** Hast du SFML oder Solcast als Prognosequelle gewählt und
liefert die Quelle einen Stundenverlauf, zeigt die gestrichelte PV-Kurve in *Cockpit → Live* jetzt diesen Verlauf —
passend zur Tageszahl darüber. Bisher war es immer die eedc-Kurve. Ohne Stundenverlauf der Quelle und mit der
eedc-Prognose bleibt es bei der eedc-Kurve.

**Neue Statistik-Sensoren ohne Neustart:** Liest eedc die HA-Statistik über die WebSocket-Verbindung (ohne Zugriff auf
die Recorder-Datenbank), wirkt ein Sensor, dessen Statistik erst nach dem Start von eedc beginnt, jetzt spätestens nach
fünf Minuten — bisher erst nach einem Neustart von eedc ([Sensor-Referenz §10](SENSOR-REFERENZ.md#10-lts-verfügbarkeit-ha-long-term-statistics)).

**Tageszähler sind kein Zählersprung:** Der Daten-Checker meldete einen Zähler, der jede Nacht um Mitternacht auf 0 geht
(PV-Tagesertrag, Utility-Meter „heute"), nach einem schwachen Tag als „Sprung in Home Assistant" — samt der Anweisung,
die richtige HA-Statistik zu ändern. Geht ein Sensor an mindestens zwei Tagen um Mitternacht auf 0, ist das jetzt kein
Befund mehr ([Daten-Checker §4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)).

---

## v4.1.8 — 17. Oktober 2026

**Stunden aus Home Assistant:** Deckt der HA-Spiegel einen Tag, kommen jetzt auch die **Stunden** von PV, Einspeisung,
Netzbezug, Speicher, Wärmepumpe und Wallbox aus ihm — jede Stunde ist der Zuwachs, den Home Assistant nennt, und die
Stunden ergeben zusammen genau den Tag. Eine in Home Assistant fehlende Stunde bleibt leer, ihre Energie steht in der
Stunde danach („enthält n Stunden"). Das gilt für den Stunden-Verlauf in *Cockpit → Tag*, für Direktverbrauch,
Überschuss und Defizit der Tage, für Tagesprofil und Top-Stunden in *Cockpit → Monat* und für die Stundenform der
Wärme-Sichten. Tage älter als zwei Jahre zeigen ihren Stunden-Verlauf wieder, soweit deine HA-Statistik zurückreicht
([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag), [Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

**Der Tag geht von 0 bis 24 Uhr — wie im HA-Energie-Dashboard:** An Tagen aus dem HA-Spiegel ist der Tag jetzt der
Kalendertag, und eine Stunde beginnt zur vollen Stunde. Bisher reichte der Tag von 23 Uhr des Vortags bis 23 Uhr. Das
Bild der Folge: was zwischen 23 und 24 Uhr passiert — die Wallbox lädt nachts, der Speicher zieht günstigen Netzstrom —,
steht jetzt am selben Tag und nicht mehr am nächsten; jede Tageszahl eines solchen Tages ändert sich deshalb einmal um
diese eine Stunde (bei PV nachts kaum). *Cockpit → Monat* und der Verlauf in *Cockpit → Jahr* nennen im laufenden Monat
dieselbe Zahl, *Cockpit → Live* „heute" und *Cockpit → Tag* dasselbe Fenster. Die Stunden sind als Bereich beschriftet
(„11–12"), auch an Tagen aus den eigenen Stundenwerten, die so bleiben, wie sie gespeichert sind — an der Grenze
zwischen beiden Tagesarten fehlt deshalb eine Stunde oder sie zählt doppelt
([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**Kein Deckel auf Werten aus Home Assistant:** *Cockpit → Monat*, „Aus HA laden", der Import aus der HA-Statistik und
der Vorschlag im Monatsabschluss nehmen jetzt die Zahl von Home Assistant, ohne eine hohe Stunde von PV oder Einspeisung
zu kappen — wie die Tage aus dem HA-Spiegel und das Energie-Dashboard. Ein Sprung in der HA-Statistik steht damit in Tag
und Monat; hat er das typische Muster (der Sensor fällt kurz auf 0 und kehrt zurück), zeigt ihn der Daten-Checker
„Zählerstände – Sprung in Home Assistant" mit dem Weg zur Korrektur in Home Assistant ([Daten-Checker §4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)). Ein
MQTT-Zähler, der jede Nacht auf 0 zurückfällt, ergibt über seine eigene Summe richtige Tage, Monate und Jahre; Live
„heute" und „gestern", Geräte-Tageswerte aus der Zeit davor und der Vorschlag im Monatsabschluss bleiben für ihn ohne
verlässlichen Wert — die Meldung im Daten-Checker sagt es, und die Empfehlung bleibt, den fortlaufenden Stand zu schicken.

**Eigene Zählerstände vor der HA-Statistik, Werkbank mit klarer Grenze:** Wo die Langzeitstatistik von Home Assistant
einen Zähler noch nicht führt, nimmt eedc seine eigenen gespeicherten Stundenstände — für jeden Zähler, nur für die Zeit
vor dem ersten Wert aus Home Assistant. Liegen nur Stände um Mitternacht vor, stimmen die Tage, die Stundenansicht zeigt
den Tag als eine Spanne. Und verwirfst du mit der Werkbank „Werte vor dem Sensorbeginn verwerfen" ein Feld, gilt es an
Tagen, die nur der HA-Spiegel trägt, als nicht erfasst; die übrigen Felder bleiben
([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

**Werkbank: Werte vor dem Sensorbeginn verwerfen:** Hast du einem Feld einen neuen Sensor zugeordnet und der alte hat
vorher falsche Werte geliefert, kommst du jetzt an diese Werte heran. Die neue Operation der Reparatur-Werkbank verwirft
für **ein** Feld die Werte vor dem Beginn des neuen Sensors — im HA-Spiegel und in den Stunden- und Tageswerten, nur
dieses Feld; Wetter, Prognosen, Preise und andere Geräte bleiben stehen, Monate mit Abschluss bleiben unberührt. Die
Vorschau nennt vorher Sensor, Zeitraum, Tage und Monate; einen Rückweg gibt es nicht
([Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

**Cockpit → Live „PV heute“ wie Cockpit → Tag:** Hat nur ein Teil deiner PV-Module oder Balkonkraftwerke einen eigenen Zähler und ist der Anlagenzähler „PV gesamt“ zugeordnet, verteilt die Live-Kachel jetzt den Rest des Anlagenzählers auf die Erzeuger ohne Zähler — wie der Tag. Bisher zählte sie nur die Einzelzähler und zeigte zu wenig PV und eine zu kleine Autarkie ([Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#72-die-fläche)).

**Monatsformular speichert die Ø Temperatur:** Die im Formular eingetragene (oder per Auto-Fill geholte) Ø Temperatur fiel beim Speichern bisher still weg; jetzt bleibt sie stehen ([Einstellungen → Monatsabschluss](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)).

**Cockpit → Monat, wenn Home Assistant gerade nicht antwortet:** Öffnest du den laufenden Monat, während die
HA-Statistik nicht erreichbar ist (etwa direkt nach einem Neustart von Home Assistant), liest eedc E-Mobilität,
Sonstiges und Wärmepumpe jetzt trotzdem aus den gespiegelten Zählerständen. Bisher fehlten in diesem Moment der Strom
eines BHKW im Eigenverbrauch, die Heimladung, die dienstlichen Ladekosten und der Strom je Betriebsart — der Verlauf in
*Cockpit → Jahr* daneben stimmte ([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat)).

**Cockpit → Jahr ohne Einspeisungs-Zähler:** Ein Monat ohne Monatsabschluss, dessen Einspeisung oder Netzbezug an
keinem Tag gemessen wurde (typisch beim Balkonkraftwerk ohne Netz-Zähler), stand in Monatsliste und Verlauf mit
Eigenverbrauchsquote bzw. Autarkie 100 % und einer Ersparnis auf die ganze Erzeugung da. Jetzt zeigt er seine
PV-Erzeugung und „–" bei Netzwerten, Eigenverbrauch, Autarkie und Ersparnis — wie der Kopf derselben Seite und
*Cockpit → Monat*. Der Daten-Checker nennt solche Monate jetzt mit „Einspeisung nicht erfasst (Monat ohne Monatsabschluss)“ und dem Rat, eine Datenquelle zuzuordnen oder den Monat abzuschließen ([Bedienung → Jahr](HANDBUCH_BEDIENUNG.md#24-jahrgesamt), [Daten-Checker §4.5](HANDBUCH_DATEN_CHECKER.md#45-monatsdaten--plausibilitaet)).

**Daten-Checker: zwei neue Hinweise zu Zählern.** Steht dein Anlagenzähler „PV gesamt“ neben einem Balkonkraftwerk mit eigenem Zähler und einem PV-Modul ohne, sagt eine Info, dass eedc ihn als Zähler der ganzen Erzeugung liest — misst er nur den Wechselrichter, gehört er als Erzeugungszähler an das PV-Modul. Und ein Rückgang in der HA-Statistik, der von einem inzwischen ersetzten Sensor stammt, ist jetzt als „Vorgänger-Sensor“ gekennzeichnet, mit dem Weg über die Werkbank „Werte vor dem Sensorbeginn verwerfen“ ([Daten-Checker §4.8c/§4.8d](HANDBUCH_DATEN_CHECKER.md#48d-pv--messpunkt)).

**MQTT-Check erwartet Pflicht und Zugeordnetes:** Der Daten-Checker erwartet ein MQTT-Topic ohne Zuordnung nur noch,
wenn das Feld Pflicht ist — dieselben Felder, die *Einstellungen → Datenquellen* rot markiert —, und sonst nur Felder,
denen du MQTT oder ein Gateway als Quelle zugeordnet hast. Eine Luft-Wasser-Wärmepumpe ohne Zuordnungen stand bisher mit
17 Topics unter „erwartet, nie empfangen“, jetzt mit 3 (Strom und die beiden Wege zur Wärmemenge). Ein optionales Feld,
das du nie zugeordnet hast, meldet der Check damit nicht mehr
([Daten-Checker §4.8](HANDBUCH_DATEN_CHECKER.md#48-mqtt-topic-abdeckung)).

**Netzladung vor dem Abschluss überall gleich:** Hat dein Speicher einen Zähler für die Ladung aus dem Netz, zeigt ein
Monat ohne Abschluss die Netzladung jetzt überall als Summe der abgelaufenen Tage — im Verlauf von *Cockpit → Jahr*
(bisher 0 kWh) und in *Cockpit → Monat* auch für einen **vergangenen** Monat ohne Abschluss, wo dort Ladung und
Entladung stehen (bisher erst mit dem Abschluss). Der Ladepreis ist derselbe wie in *Cockpit → Tag*; mit dem Monatsabschluss gilt der gespeicherte Wert
([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat)).

**CSV-Import: Alt-Spalten nur noch auf das eine Gerät, jede Zeile ganz oder gar nicht:** Spalten aus dem alten Format
(`Batterie_Ladung_kWh`, `EAuto_km`, `Wallbox_Ladung_kWh`, `WP_Strom_kWh` …) tragen den Wert der ganzen Komponentenart.
Bisher landete er mit Haken voll auf dem ersten Gerät — zwei Speicher trugen 50/40 + 15/12 statt 35/28 + 15/12 —, bei
E-Autos, Wallboxen und Wärmepumpen sogar ohne Haken. Jetzt bleibt die Verteilung der Speicher stehen, eine Spalte des
Geräts geht immer vor, und bei mehreren E-Autos, Wallboxen oder Wärmepumpen sagt der Import, dass die Alt-Spalte nicht
zugeordnet wurde. Außerdem lässt eine fehlerhafte Zeile keinen Komponentenwert ohne Monat mehr zurück
([Einstellungen → Import-Assistenten](HANDBUCH_EINSTELLUNGEN.md#65-import-assistenten)).

**Daten-Checker: Netzladungs-Warnung mit deutschen Zahlen:** Die Details der Warnung „Netzladung übersteigt
Gesamtladung (kumulativ)“ nannten die beiden Summen als „1500.000 kWh“ — im Deutschen als anderthalb Millionen lesbar.
Jetzt steht dort „1.500,0 kWh“, wie im Rest des Daten-Checkers
([Daten-Checker §4.3.3](HANDBUCH_DATEN_CHECKER.md#433-speicher)).

**Aufteilung nach Betriebsart auch ohne Betriebsart-Aufzeichnung:** Trägt deine Wärmepumpe ihre Betriebsart nur in den
Stundenwerten (die Aufzeichnung „Anteil der Stunde je Betriebsart“ hat für sie nie begonnen), zeigt ein Monat ohne
Abschluss die Aufteilung in Heizen, Warmwasser und Kühlen jetzt wie seine Tage — in *Cockpit → Monat*, im Jahr, in der
Übersicht und in den HA-Sensoren je Betriebsart. Bisher fehlte sie dort, sobald der HA-Spiegel den Monat abdeckte
([Wärme & Klima](HANDBUCH_WAERME_KLIMA.md)).

## v4.1.7 — 13. Oktober 2026

**MQTT-Check fragt nach deinem Gerät:** Der Daten-Checker erwartet nur noch Topics für Größen, die es an deinem Gerät
gibt. Ein E-Auto ohne „V2H-fähig“, ein Speicher ohne „Lädt aus dem Netz“ oder eine Wärmepumpe ohne getrennte
Strommessung stand bisher dauerhaft mit einem Topic wie „…/v2h_entladung_kwh“ unter „erwartet, nie empfangen“, obwohl
es dafür nichts zu senden gibt. Liefert eine vorhandene Größe bewusst niemand über MQTT, nennt die Meldung jetzt den
Handgriff: unter *Einstellungen → Datenquellen* auf „Keine“ stellen
([Daten-Checker §4.8](HANDBUCH_DATEN_CHECKER.md#48-mqtt-topic-abdeckung)).

**V2H am Tag:** Speist dein E-Auto Strom ins Haus zurück (V2H) und ist sein Zähler „V2H Entladung" zugeordnet, zählt
*Cockpit → Tag* die Rückspeisung jetzt mit — in Eigenverbrauch, Gesamtverbrauch und Autarkie, wie Monat und Jahr es
schon tun, und als Zeile „V2H-Rückspeisung" im Block E-Mobilität. Die Stundenwerte zeigen sie nicht, der laufende Monat
zählt sie erst mit dem Abschluss ([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**Netzladung im laufenden Monat:** Lädt dein Speicher aus dem Netz, zeigt *Cockpit → Monat* die Netzladung jetzt schon
vor dem Monatsabschluss — als Summe der abgelaufenen Tage, dieselben Zahlen wie *Cockpit → Tag*, samt Ladepreis und
Kosten. Beim Überfahren steht „Menge aus Tageswerten"; mit dem Abschluss gilt dein gespeicherter Wert
([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat)).

**HA-Korrektur sofort übernehmen:** Nach einer Korrektur in Home Assistant holt der neue Eintrag **„HA-Spiegel jetzt
abgleichen"** in der Reparatur-Werkbank den Abgleich sofort, statt bis zur Nacht zu warten (der HA-Spiegel ist eedcs
Kopie der HA-Statistik) — die Tages-Kennzahlen in *Cockpit → Tag*, die daraus kommen, zeigen danach die korrigierten
Werte. Der Daten-Checker-Befund zu einem Zählersprung in Home Assistant führt mit „Beheben" dorthin
([Energieprofil → Reparatur & Pflege](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)).

**Cockpit → Tag mit einer Nachkommastelle:** Kacheln, Energie-Bilanz und Rechenwege zeigen kWh jetzt wie *Cockpit →
Live* mit einer Nachkommastelle — „0,3 kWh" Netzbezug statt „0 kWh" neben einer Autarkie unter 100 %. Monat und Jahr
bleiben ganzzahlig ([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**MQTT-Check und Wallbox:** Misst deine Wallbox die Ladung, erwartet der Daten-Checker am E-Auto keine Lade- und
Verbrauchs-Topics mehr ([Daten-Checker §4.8](HANDBUCH_DATEN_CHECKER.md#48-mqtt-topic-abdeckung)).

**Live-Tageswerte aus deinen Zählern:** Hast du Netz-Zähler und einen Kombi-Netzsensor (±) zugeordnet, nimmt
*Cockpit → Live* Einspeisung, Netzbezug, Eigen- und Gesamtverbrauch für heute und gestern jetzt aus den Zählern —
dieselbe Zahl wie *Cockpit → Tag*; der Kombi-Sensor bleibt für die Leistung und die Kurve zuständig. Ein sonstiges Gerät
mit kWh-Zähler zeigt im Energiefluss-Tooltip die gezählte Tagesmenge statt der hochgerechneten, bei Abgabe-Geräten auch
im Eigenverbrauch heute ([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Solar-Soll im Energiefluss:** Über dem Haus steht jetzt die PV-Leistung, die die Prognose für die laufende Stunde
erwartet — die Anzeige blieb bisher immer aus ([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Solar-Aussicht folgt deiner Prognosequelle:** Hast du Solcast oder Solar Forecast ML gewählt, zeigt die Solar-Aussicht
in *Cockpit → Live* für Morgen und Übermorgen jetzt die Zahlen dieser Quelle — seit v4.0.36 standen dort die eedc-Zahlen
unter der Überschrift der Quelle. Wo die Quelle einen Tag nicht abdeckt, steht klein „eedc“ dabei
([Prognosen → Solcast](HANDBUCH_PROGNOSEN.md#23-solcast--optional-dritte-meinung)).

**Unvollständiger Wetterabruf wird gesagt:** Fällt beim Abruf eine von mehreren PV-Dachflächen aus, steht in *Cockpit →
Live* ein Hinweis unter dem Wetter und in der Solar-Aussicht, statt einer zu niedrigen Tagesprognose ohne Kommentar; der
nächste Abruf versucht es neu ([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)). Dasselbe gilt für die Einstrahlung im
Energieprofil: eine ausgefallene Dachfläche ergibt keine zu hohe Performance Ratio mehr, die Zahl bleibt dann leer.

**Solar-Aussicht sagt, woher Vormittag/Nachmittag kommen:** Liefert deine Prognosequelle für einen Tag nur die
Tagesmenge — Solcast für Morgen und Übermorgen, Solar Forecast ML ohne Stundenverlauf —, kommt die Aufteilung in
Vormittag/Nachmittag aus der eedc-Prognose und addiert sich nicht zur Tageszahl der Quelle. Das steht jetzt als „eedc“
an den beiden Werten. Liefert Solcast für heute gar nichts, schaltet die Solar-Aussicht wie bei Solar Forecast ML
sichtbar auf die eedc-Prognose um und sagt es, statt die eedc-Zahl unter der Überschrift „Solcast“ zu zeigen
([Prognosen → Solcast](HANDBUCH_PROGNOSEN.md#23-solcast--optional-dritte-meinung)).

**Ausgefallener Wetter-Nachzug wird nachgeholt:** Fiel beim nächtlichen Nachzug aus dem Wetter-Archiv der Abruf ganz
oder für eine Dachfläche aus, blieb der Tag bisher dauerhaft ohne Einstrahlung und Performance Ratio. Jetzt holt eedc
ihn in derselben oder einer der folgenden Nächte nach ([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**Keine stille Schätzung aus der Globalstrahlung:** Nach einem unvollständigen Wetterabruf bei mehreren Dachflächen
konnte die PV-Prognose in *Cockpit → Live* bis zu einer Stunde aus der horizontalen Strahlung gerechnet stehen, ohne
Hinweis. Jetzt holt eedc die Dachflächen neu und zeigt den Hinweis zum unvollständigen Abruf, bis alle wieder liefern
([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Sonnenstunden immer da:** Bei Anlagen mit einer Dachausrichtung fehlten die Sonnenstunden in *Cockpit → Live* bis zu
einer Stunde, wenn eedc das Wetter vorab im Hintergrund geholt hatte; jetzt holt der Vorababruf dieselben Daten wie die
Anzeige ([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Ein Monatspreis für alle Sichten:** Komponenten-Hubs (E-Auto, Wärmepumpe, Speicher, Wallbox, Sonstiges), der
ROI-Fortschritt in den Aussichten und die HA-Sensoren „Ersparnis vs Benzin", „WP Ersparnis", Jahresersparnis, ROI und
Amortisation rechnen jetzt mit dem Monatspreis, den auch Cockpit und Daten-Checker nehmen: Monate vor deinem ersten
eingetragenen Stromtarif mit der Vorbelegung 30 ct (bisher mit dem heutigen Tarif, über MQTT sogar mit dem jüngsten
Tarif-Eintrag, auch einem Wärmepumpen- oder Wallbox-Tarif), und ein im Monatsabschluss gepflegter Ø-Strompreis gilt ohne
eigenen Wärmepumpen-Tarif auch für die Wärmepumpe (bisher nur im Cockpit). *Cockpit → Monat und Jahr* zeigen für Monate
vor dem ersten Tarif jetzt ihre Geldposten — gerechnet mit der Vorbelegung, und unter dem Ø-Preis steht, dass kein Tarif
hinterlegt ist —, statt „Stromrechnung fehlt". Wer solche Monate oder einen gepflegten Ø ohne eigenen Wärmepumpen-Tarif
hat, sieht in HA einmalig einen Sprung in der Langzeitstatistik dieser Sensoren. Dazu nennt der Kopf des Jahresberichts
den Allgemeintarif der Berichtsmonate — bei einem Wechsel im Zeitraum beide Abschnitte — statt des jüngsten
Tarif-Eintrags, und die Infothek belegt „Stromvertrag" und „Einspeisevertrag" mit dem heute gültigen Tarif vor
([Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise),
[Sensor-Referenz §11](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha)).

**Einmal gerundet:** „Verbrauch (Monat)" eines sonstigen Verbrauchers und „Überschuss-Prognose heute" wurden doppelt
gerundet (3,46 kWh als 4 statt 3 kWh in HA); jetzt rundet eedc einmal, wie bei allen anderen Sensoren
([Sensor-Referenz §11](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha)).

**Jahresbericht rechnet die Finanzen wie Cockpit und Auswertungen:** Die Betriebskosten zählen je Komponente nur über
ihre aktiven Monate wie in *Cockpit → Jahr* (bisher auch vor der Anschaffung, z. B. 120 statt 20 € bei zwei erfassten
Monaten). Die „Rendite" ist die von *Cockpit → Übersicht* mit Wärmepumpen- und E-Auto-Ersparnis, der
„Amortisations-Fortschritt" der von *Auswertungen → ROI*; im Bericht eines einzelnen Jahres gelten beide zum Stand
31.12. dieses Jahres und teilen nur durch die bis dahin angeschafften Komponenten (bisher standen in der Rendite auch
später gekaufte im Nenner). An beiden Zeilen steht ihr Bezug. *Cockpit → Jahr* zeigt die Betriebskosten auf den Cent
genau (100,00 statt 99,96 € bei 100 €/Jahr)
([Einstellungen → Berichte & Dokumente](HANDBUCH_EINSTELLUNGEN.md#42-berichte--dokumente)).

**Jahresbericht: eine Mehrkosten-Zahl:** Die Zeile „Investition Mehrkosten" nennt den Nenner der Rendite darunter und
sagt, welche Investitionen er zählt; ebenso sagt „Investition gesamt" jetzt, dass sie die Vollkosten der im Jahr aktiven
(im Gesamtzeitraum: aller) Investitionen zählt
([Einstellungen → Berichte & Dokumente](HANDBUCH_EINSTELLUNGEN.md#42-berichte--dokumente)).

**Jahresbericht ohne Speicher-Wirkungsgrad über 100 %:** Passen Lade- und Entlademenge nicht zusammen, steht im Bericht
jetzt ein Strich wie im Cockpit statt z. B. „110,0 %"; die Ursache nennt der Daten-Checker
([Einstellungen → Berichte & Dokumente](HANDBUCH_EINSTELLUNGEN.md#42-berichte--dokumente)).

**Import aus eigener Datei: Vorschau gleich Import:** Die Vorschau zeigt jetzt genau, was der Import schreibt. Die
Einheit (Wh/kWh/MWh) gilt nur für Spalten ohne Einheit im Namen — erkannte Geräte-Spalten wie `Sueddach_kWh` tragen ihre
Einheit selbst und werden nicht umgerechnet (bisher zeigte die Vorschau ein Tausendstel, geschrieben wurde der Dateiwert).
Tageszeilen werden zum Monat summiert, eine **0 wird als 0 gespeichert** (auch bei der Übernahme im Portal-Import), Wallbox-Ladung und
Wallbox-PV-Ladung kommen auf der Wallbox an, eine Spalte zählt nur einmal, auch wenn sie zusätzlich einem Gerät
zugeordnet ist, sonstige Geräte lassen sich einzeln zuordnen, und eine Vorlage schreibt nicht mehr in eine andere Anlage.
Jeder Monat wird ganz oder gar nicht geschrieben ([Einstellungen → Import-Assistenten](HANDBUCH_EINSTELLUNGEN.md#65-import-assistenten)).

**Import: eine 0 kommt auch am Wechselrichter an, ein Balkonkraftwerk-Wert zählt einmal:** Ordnest du im Portal- oder
Cloud-Import eine Quelle einem Wechselrichter zu und meldet sie für einen Monat 0 kWh PV, bekommen seine PV-Module jetzt
0 — bisher galt der Monat als unvollständig, und der Daten-Checker warnte. Trägt eine CSV-Datei für ein Balkonkraftwerk
den heutigen Spaltennamen `<Name>_Erzeugung_kWh` und den alten `<Name>_kWh`, gilt der heutige; bisher stand der Wert in
der Monatssumme doppelt. Auch die Datei-Leser für SMA Sunny Portal, Fronius Solarweb und evcc lesen eine 0 der
Exportdatei jetzt als Wert (bisher „keine Daten", ein Monat ohne Ertrag stand schon in der Vorschau leer); eine leere
Zelle oder „-" bleibt eine Lücke ([Einstellungen → Import-Assistenten](HANDBUCH_EINSTELLUNGEN.md#65-import-assistenten)).

**Hubs nehmen die Vergütung des Monats:** Speicher-, E-Auto- (V2H) und Sonstiges-Hub rechnen die Einspeisevergütung
jetzt wie *Cockpit → Monat* — vor deinem ersten Tarif mit der Vorbelegung 8,2 ct statt der heutigen Vergütung, und eine
monatlich gepflegte Vergütung gilt auch für V2H und sonstige Geräte (im Beispiel V2H 108,00 statt 88,00 €)
([Einstellungen → Strompreise](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)).

**Eigener Wallbox-Tarif und HT/NT:** Trägt dein Standard-Tarif Zeitfenster, rechnet ein eigener Wallbox-Tarif jetzt
überall mit seinem eigenen Preis, statt vom Zeitfenster-Ø des Standard-Tarifs ersetzt zu werden (im Beispiel 772,00
statt 760,00 € E-Auto-Ersparnis); die HA-Anlagensensoren für Jahresersparnis, ROI und Amortisation springen bei dieser
Kombination einmalig ([Einstellungen → Strompreise](HANDBUCH_EINSTELLUNGEN.md#22-strompreise)).

**Eine Speicher-0 kommt an:** Meldet die Quelle für einen Monat 0 kWh Speicher-Ladung oder -Entladung, steht jetzt 0 am
Speicher, statt dass der Daten-Checker den Monat als fehlend meldet („Entladung nicht erfasst") — im Portal- und
Cloud-Import wie im eigenen Import-Format und im CSV-Import; eine leere Zelle bleibt leer
([Einstellungen → Import-Assistenten](HANDBUCH_EINSTELLUNGEN.md#65-import-assistenten)).

**ROI-Fortschritt: Tooltip und Kachel rechnen gleich:** Der Tooltip der Kachel „Amortisations-Fortschritt" zeigt jetzt
die Zahlen, aus denen die Prozent entstehen — Erträge ÷ Kapitaleinsatz ([Bedienung → ROI](HANDBUCH_BEDIENUNG.md#42-roi)).

**Balkonkraftwerk: eine Ersparnis in T-Konto und Hub:** Die Zeile „Balkon" im T-Konto von *Cockpit → Monat* rechnet jetzt
mit dem Anteil des Balkonkraftwerks am Eigenverbrauch und demselben Preis wie *Komponenten → Balkonkraftwerk*, nicht
mehr mit der ganzen Erzeugung (im Beispiel 18,82 statt 27,00 €); im Hub sind Einspeisung und Eigenverbrauchsquote die Summe der Monate
([Bedienung → Balkonkraftwerk](HANDBUCH_BEDIENUNG.md#37-balkonkraftwerk)).

**E-Auto: externe Ladung aus einer Quelle:** Kopf, Verlauf und Jahresvergleich des E-Auto-Hubs zeigen dieselbe externe
Ladung, je Monat gewählt wie im Cockpit; eine am Auto ohne Kosten erfasste externe Ladung zählt jetzt überall
([Bedienung → E-Auto](HANDBUCH_BEDIENUNG.md#35-e-auto)).

**ROI der PV-Anlage wie im Cockpit:** Die Zeile PV-System in *Auswertungen → ROI* nimmt den Eigenverbrauch aus derselben
Rechnung wie das Cockpit — mit BHKW-Strom, ohne an Dritte abgegebene Kilowattstunden, ohne Speicherverluste und ohne den
Anteil des Balkonkraftwerks, das seine eigene Zeile hat ([Bedienung → ROI](HANDBUCH_BEDIENUNG.md#42-roi)).

**Cockpit → Tag nach einer Statistik-Korrektur:** Fällt die HA-Summe eines String-Zählers, bekommt der String an dem Tag
seinen Anteil am Anlagenzähler, statt dass die Differenz bei einem anderen Gerät landet
([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**Performance Ratio nach einem Zubau:** Der nächtliche Wetter-Nachzug rechnet die Einstrahlung mit den Dachflächen, die
an dem Tag in Betrieb waren — eine später zugebaute Fläche mit anderer Ausrichtung verschiebt die Performance Ratio der
Tage davor nicht mehr ([Bedienung → Tag](HANDBUCH_BEDIENUNG.md#22-tag)).

**Monatsabschluss schlägt eine gemessene 0 vor:** Liefert Home Assistant oder MQTT für einen Monat 0 kWh — Einspeisung,
Speicher, Wärmepumpe, Wallbox ohne Ladung —, steht im Formular die 0 („0 — kein Zuwachs") statt des Vormonats mit dem
Abzeichen „geschätzt"; nur PV-Erzeugung und PV-Anteil einer Ladung bleiben ohne 0-Vorschlag
([Einstellungen → Monatsabschluss](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)).

**Teilsummen werden gesagt:** *Cockpit → Monat* und *→ Jahr* nennen eine PV-Teilsumme jetzt auch, wenn im Monat eine
Wallbox-Zeile ohne PV-Anteil steht; und trägt im laufenden Monat der Netzbezugs- oder Einspeisezähler nur einen Teil der
Tage (etwa nach dem Umbenennen der Entity in Home Assistant), steht ein Hinweis bei den Kacheln — im Beispiel stand
sonst Autarkie 99,1 % statt 67,6 % ohne Kommentar ([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat)).

**HA-Sensoren Wärmepumpe je Betriebsart:** „Strom Heizbetrieb", „Strom Warmwasserbetrieb" und „Strom Kühlbetrieb" melden
bei einer Wärmepumpe mit Betriebsart-Sensor ohne Leistungssensor dieselben Werte wie *Cockpit → Übersicht* — bisher nach
einem HA-Statistik-Import 0; die Sensoren springen nach dem Update einmalig
([Sensor-Referenz §11](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha)).

**Monat ohne erfassten Netzbezug zeigt keine erfundene 0 mehr:** Hat ein Import eine Monatszeile ohne Netzbezug oder
Einspeisung angelegt (etwa nur mit Wallbox-Daten), zeigte *Cockpit → Monat* bisher 0 kWh und Autarkie 100 % — und
HA-Statistik und Tageswerte kamen nicht mehr zum Zug. Jetzt greifen sie wieder; ohne Quelle bleibt das Feld leer, und
der Daten-Checker sagt „Netzbezug nicht erfasst" bzw. „Einspeisung nicht erfasst" samt Handgriff — sein „Beheben"-Link
öffnet jetzt den Monat (wie bei allen Monatsdaten-Meldungen), und dort steht das Feld leer statt mit 0; liegt ein
Vorschlag aus der HA-Statistik vor, ist er schon eingesetzt. Eine eingetragene oder importierte 0 bleibt eine 0 — auch
aus den Cloud-Importern von EcoFlow, Viessmann, Growatt und Hoymiles
([Bedienung → Monat](HANDBUCH_BEDIENUNG.md#23-monat),
[Daten-Checker → Monatsdaten](HANDBUCH_DATEN_CHECKER.md#45-monatsdaten--plausibilitaet)).

**Übersicht, Jahresbericht und HA-Sensoren lassen einen solchen Monat weg:** Übersicht, Jahresbericht, HA-Sensoren,
Community-Upload, *Auswertungen → Tabelle* und *Aussichten → Finanzen* rechneten bei einem Monat ohne erfassten
Netzbezug oder Einspeisung mit der 0 weiter (Autarkie 100 %, Ersparnis und CO₂ auf die ganze PV-Erzeugung). Jetzt lassen
sie ihn bei Eigenverbrauch, Autarkie, Ersparnis und CO₂ weg, bis die Werte erfasst sind — seine PV-Erzeugung zählt
weiter, Tabelle und Jahresbericht zeigen bei ihm „–", der Community-Upload teilt ihn nicht
([Bedienung → Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt)).

**Seit Mai angelegte Monate bekommen ihre Herkunft zurück:** Seit Mai 2026 ging beim ersten Speichern eines neuen Monats
im Formular die Angabe „im Formular eingetragen" verloren. Diese Monate bekommen sie beim ersten Start nach dem Update
für Einspeisung und Netzbezug nachgetragen — eine dort eingetragene 0 bleibt eine 0, und ein HA-Statistik-Import mit
„Überschreiben" ersetzt die Handwerte nicht mehr; Monate aus dem alten Monatsabschluss-Assistenten (Mai bis Juli 2026)
mit leer gelassenem Feld nennt der Daten-Checker
([Daten-Checker → Monatsdaten](HANDBUCH_DATEN_CHECKER.md#45-monatsdaten--plausibilitaet)).

**Tagesverlauf nennt Geräte ohne Leistungssensor:** Zeigt *Cockpit → Live* den Tagesverlauf, steht unter seiner Überschrift
jetzt „Nicht dargestellt (kein HA-Leistungssensor): …“ mit den Geräten, denen dafür ein Leistungssensor fehlt —
der Hinweis war seit seiner Einführung nie angekommen. Gibt es gar keine Kurve (keine Leistungs-Zuordnung unter
*Datenquellen*, etwa mit MQTT-Inbound), fehlte der Block bisher wortlos; jetzt sagt ein Satz an seiner Stelle, warum
([Bedienung → Live](HANDBUCH_BEDIENUNG.md#21-live)).

**Community-Radar vergleicht denselben Monat:** Im *Performance-Profil* (*Community → Übersicht*) standen Autarkie und
Eigenverbrauch bisher gegen feste Zahlen (65 % und 45 %), nicht gegen die Community, und dein Wert war der neueste Monat,
auch der laufende. Jetzt steht dein letzter abgeschlossener Monat gegen den Community-Durchschnitt desselben Monats, und
unter dem Diagramm steht, welcher Monat es ist („Vergleich: September 2026“). Hat der Community-Server für den Monat keinen
Durchschnitt, fehlt die Achse, statt mit einer erfundenen Zahl zu stehen ([Bedienung → Community](HANDBUCH_BEDIENUNG.md#52-die-community-reiter)).

**JAZ nach Bauart erscheint:** Der Wärmepumpen-Vergleich nach Bauart (Luft-Wasser, Sole-Wasser, Luft-Luft …) unter
*Community → Komponenten* war seit v4.0.41 angekündigt, kam aber nie an — eedc reichte die Anfrage nicht an den
Community-Server weiter. Jetzt steht er über dem Regionalbalken ([Bedienung → Community](HANDBUCH_BEDIENUNG.md#52-die-community-reiter)).

**„—“ statt 0 in den Community-Klassentabellen:** Hat eine Speicher-Kapazitätsklasse weniger als drei Werte, liefert der
Community-Server bewusst keinen Durchschnitt; die Tabelle zeigte dort 0 Zyklen und 0,0 % Wirkungsgrad. Jetzt steht „—“,
ebenso in der E-Auto-Tabelle nach Nutzungsintensität. Ein Speicher unter 5 kWh ist in seiner Klasse jetzt auch als „(Du)“
markiert. Die Community-Beschreibung im Handbuch und auf der Website nennt dazu die Kennzahlen und Achievements, die die
App wirklich zeigt ([Bedienung → Community](HANDBUCH_BEDIENUNG.md#52-die-community-reiter)).

**Kleinigkeiten:** Der Daten-Checker nennt bei Monaten vor dem ersten Tarif beide Preise der Vorbelegung (30 ct Bezug,
8,2 ct Einspeisung); eine PVGIS-Prognose mit leerem Monatswert bricht die Finanz-Prognose nicht mehr ab; die Vorschau
des eigenen Import-Formats zeigt bei zwei Spalten für dasselbe Geräte-Feld nur die, die importiert wird; „PV-Erzeugung
aus" in *Cockpit → Monat/Jahr* und im Monatsbericht nennt auch das Balkonkraftwerk; und am spezifischen Ertrag im PV-Hub
steht „hochgerechnet aufs Jahr".

## v4.1.6 — 11. Oktober 2026

**Kleinere Anzeige-Korrekturen:** Monate ohne Werte zeigen in der Monatsleiste und im Jahresbericht einen Strich statt „0 kWh",
der Zähler-Verlauf unter *Komponenten → Sonstiges* trägt wieder die richtigen Monatsnamen, und mehrere Hinweise (Jahr-Verlauf,
Ø-Preis mit HT/NT im Jahr, PV-Strings im Mischfall, „PV-Erzeugung (berechnet)") sagen jetzt genau, was die Zahl daneben enthält.

**Daten-Checker, Import und Löschen:** Ein Balkonkraftwerk ohne eigenen Zähler gilt nicht mehr als „PV-Erzeugung fehlt", wenn
der Anlagenzähler den Monat trägt; die Import-Vorschau zeigt Wandlungsverluste als Hinweis statt als Konflikt; Zähler einzelner
Innengeräte kommen im Statistik-Import und im Monatsabschluss an; und eine gelöschte Komponente vererbt ihre Messwerte nicht
mehr an eine neu angelegte. Neu im Daten-Checker: **„PV – Zähler steht"** nennt einen eingefrorenen PV-Gesamtzähler, wenn
Einspeisung oder String-Zähler weiterlaufen — die Ursache, wenn *Cockpit → Tag* eine negative Autarkie zeigt.

**Daten und Preise:** Scheitert beim stündlichen Mitschreiben das Speichern für eine Anlage, behalten die anderen ihre
Stunde; eine Wärmepumpe ohne eigenen Tarif rechnet bei flexiblem Strompreis mit deinem Monatsdurchschnitt statt mit dem
Tarifpreis; ein sonstiger Erzeuger, dessen Wert im Ersatzfeld steht, zeigt ihn auch im abgeschlossenen Monat; und ein
Monat, in dem die Wärmepumpe nur Strom ohne Wärme verbraucht (Standby), zählt in Cockpit, HA-Sensor und Aussichten
gleich: eine Zeile mit 0 € Ersparnis. Misst ein einziger Zähler die ganze Wärme, heißen Heizung und Warmwasser in
allen Sichten „keine Angabe" statt mal „0 kWh", mal Strich. Mit einem Zeittarif (HT/NT) bewertet der Monat deinen
Eigenverbrauch jetzt wie der Tag mit dem Preis der Stunde, in der er den Bezug vermieden hat — die Tage ergeben
zusammen die Monats-Ersparnis.

**SOLL und Bilanz:** Das SOLL eines Strings ist jetzt sein Anteil an den kWp, für die die Prognose gerechnet ist — PV-Strings
und Jahresbericht nennen dieselbe Zahl, auch nach einer Stilllegung oder einem Zubau. Die HA-Sensoren und *Komponenten →
PV-Anlage* rechnen Eigenverbrauch, Autarkie, Ersparnis und CO₂ nur über Monate mit Einspeise- und Bezugswerten, ebenso
die CO₂-Einsparung des PV-Stroms in *Auswertungen → CO₂*; ein Monat ohne Monatsabschluss zählt nicht mehr ganz als
Eigenverbrauch.

**Balkonkraftwerk:** *Komponenten → Balkonkraftwerk* zeigt bei einem Balkonkraftwerk ohne eigenen Zähler denselben
Anteil am PV-Gesamtzähler wie das Cockpit, gekennzeichnet als „geschätzt (kWp-Anteil)"; hängen PV-Module daran, steht
seine Erzeugung nur noch bei den Modulen.

**E-Auto:** Solarstrom, den dein E-Auto lädt, zählt nur noch einmal als Ersparnis — als Eigenverbrauch der Anlage. Die
Ersparnis gegenüber dem Verbrenner zieht jetzt den Strom der ganzen Ladung ab (die PV-Ladung zum selben Preis, mit dem
eedc sie als Eigenverbrauch gutschreibt), in ROI, Cockpit, Aussichten, Komponenten → E-Auto und den HA-Sensoren. Die
CO₂-Einsparung des E-Autos rechnet ebenso mit der ganzen Ladung.

**Preis, Wärme, PV-Strings:** Der Jahres-Ø-Preis in *Cockpit → Jahr* nimmt bei dynamischem Tarif je Monat den gemessenen
Preis und passt damit zu den Kosten darunter, der Balken *Wärme nach Zweck* behauptet ohne Heizwärme-Messung kein
„Warmwasser 100 %" mehr, und unter *Komponenten → PV-Anlage* warnt der Prognose-Hinweis nach einer Stilllegung nicht mehr
grundlos, während der „typische Monat" eines Strings nur noch die Monate zählt, in denen er lief.

**Hilfe:** Das Handbuch sagt jetzt, warum am Etikett „HA-Statistik" kein Zeitraum steht, wann ein vergangener Monat ohne
Home Assistant in *Cockpit → Monat* erscheint, was erst mit dem Monatsabschluss zählt, und warum bei
*Wärme gesamt* neben einem Warmwasser-Zähler die Heizung im Verlauf leer bleibt.

## v4.1.5 — 10. Oktober 2026

**Wandlungsverluste kosten kein Geld mehr, das du nie gespart hast:** Misst deine Anlage ihre Strings mit eigenen
Zählern **und** hat sie einen Anlagenzähler hinter dem Wechselrichter, rechnen Ersparnis, Umsatzsteuer auf den
Eigenverbrauch und CO₂ jetzt mit dem Eigenverbrauch **ohne** die Wandlungsverluste — eine im Wechselrichter verlorene
Kilowattstunde hättest du ohne PV-Anlage nie gekauft. Beispiel: 450 kWh Eigenverbrauch, 36 kWh Verluste ⇒ 414 kWh
bewertet, 124,20 € statt 135,00 €. Bilanz, Autarkie und Eigenverbrauchsquote bleiben, wie sie sind. Mit einem
DC-gekoppelten Speicher, bei mehr als 10 % Differenz oder wenn der Anlagenzähler dein Balkonkraftwerk nicht mitmisst,
zieht eedc nichts ab und sagt warum — die neue Daten-Checker-Kategorie **„PV – Messpunkt"** nennt den Grund und den
Handgriff (z. B. die Speicher-Kopplung eintragen oder, als Volleinspeiser, den AC-Ertragszähler des Wechselrichters als
„PV gesamt" zuordnen). Ohne Anlagenzähler ändert sich nichts.

**Daten-Checker:** Die Warnung „Rückgang in Home Assistant" sagt jetzt in der Überschrift, dass ein **Zählerstand gefallen**
ist, statt von einer „negativen Menge" zu sprechen — das wurde als Vorzeichen für Entladen gelesen. Lade-, Entlade- und
Einspeisezähler laufen nur nach oben; fällt einer, ist das kein Entladen, sondern ein gesunkener Zählerstand.

## v4.1.4 — 9. Oktober 2026

**In dieser Version:** die Verlaufs-Diagramme und Monatstabellen der Komponenten-Hubs (Speicher, Wärmepumpe, Sonstiges,
Balkonkraftwerk) zeigen je Monat dieselbe Rechnung wie die Kennzahlen darüber · ein Balkonkraftwerk ohne eigenen Zähler
zählt in der Monatsleiste nicht mehr doppelt · der Daten-Checker benennt einen Rückgang der Home-Assistant-Statistik mit
Sensor, Tag und Menge, und „Aus HA laden" sagt es im Vergleichsdialog · der Eigenverbrauch des Balkonkraftwerks heißt
im Monatsabschluss „optional, wird abgeleitet" · die Einstellungs-Suche findet den Monatsbericht.

**Weitere Korrekturen:** Speicher-Vollzyklen im Verlauf aus der Entladung wie die Kachel · Netzladung des Speichers im
Vergleich und im Ladungs-Diagramm · Wärme der Wärmepumpe im Verlauf auch bei gemeinsamem Wärmezähler, die Aussicht
rechnet die Heizsaison damit · ein sonstiger Verbraucher ohne PV/Netz-Aufteilung bekommt im Verlauf seinen Balken
„nicht aufgeteilt".

Alle Details im [CHANGELOG](https://github.com/supernova1963/eedc-homeassistant/blob/main/CHANGELOG.md).

## v4.1.3 — 7. Oktober 2026

**In dieser Version:** eedc rechnet Tag, Monat und Jahr mit Home Assistant aus den Zählerständen der Langzeitstatistik —
dieselben Summen wie das Energie-Dashboard, auch im laufenden Monat und in Monaten ohne Abschluss · der Eigenverbrauch
des Tages rechnet mit Speicher wie der Monat · ein Dienstwagen hat überall denselben Netto-Ertrag · das Speichern eines
Monats rechnet nur noch fehlende Tage nach

**eedc rechnet Summen wie das HA-Energie-Dashboard**

**Betrifft dich das?** Ja, wenn deine Zähler über Home Assistant zugeordnet sind und Home Assistant für sie eine
Langzeitstatistik führt (das sind fast alle kWh-Zähler mit `state_class: total_increasing`).

**Was war:** eedc rechnete Tag und Monat aus seinen eigenen Stunden- und Tageswerten — mit einer Obergrenze je Stunde,
eigenen Regeln für Zählerlücken und einer Aufteilung je Tag. Meistens kam dieselbe Zahl heraus wie im Energie-Dashboard,
manchmal nicht: Ein String ohne einzelne Stunden fiel auf einen geschätzten Anteil zurück, ein laufender Monat kannte
die Wallbox-Ladung, sonstige Verbraucher, ein BHKW oder die Wärmepumpe nicht, die Wallbox-Ladung stand vor dem
Abschluss ganz als Netzstrom da.

**Was jetzt:** Die Menge eines Zeitraums ist der Zählerstand am Ende minus der am Anfang — wie in Home Assistant. Für
jeden Tag und Monat entscheidet eedc **einmal**, woher die Zahlen kommen: aus den Zählerständen nur, wenn sie den ganzen
Zeitraum für **alle** Größen einer Rechnung abdecken, sonst wie bisher.

- **Netz, PV, Balkonkraftwerk, Speicher, Erzeuger hinter dem Zähler:** jeder Sensor behält seine Messung; der
  Anlagenzähler füllt nur, was Geräte ohne eigenen Zähler erzeugt haben. Ein **Zählersprung**, den Home Assistant gebucht
  hat (ein Sensor meldet kurz 0 und kehrt zurück), steht wie im Energie-Dashboard in Tag und Monat; der Daten-Checker
  nennt Sensor, Stunde und Menge mit dem Weg zur Korrektur in Home Assistant.
- **Wandlungsverluste:** haben deine Strings eigene Zähler und misst ein Anlagenzähler hinter dem Wechselrichter, zeigt
  eedc die Differenz — angezeigt, nicht bewertet.
- **Laufender Monat und Monate ohne Abschluss:** Wallbox- und E-Auto-Ladung mit ihrem Sonnenanteil, dienstliche Ladung,
  sonstige Verbraucher, BHKW, Wärmepumpe (Strom, Wärme, Strom je Betriebsart, Kälte) stehen da — dieselben Zahlen wie
  nach dem Abschluss.
- **Dynamischer Tarif:** der Monatspreis entsteht aus stündlich summierten Kosten wie bei HAs Kostensensoren.
- **„Aus HA laden", Statistik-Import und Vorschläge im Monatsabschluss** nehmen die Zählerstände auf dieselbe Weise;
  der Import speichert einen PV-Gesamtzähler als Gesamtwert des Monats.
- **Schneller**, je mehr Monate die Zählerstände abdecken.

**Ab wann:** Die Zählerstände holt eedc nach dem Update einmal für die ganze Historie aus Home Assistant. Was eedc
Stunde für Stunde selbst mitrechnet — der Sonnenanteil der Wallbox-Ladung, der Strom je Betriebsart, die Kosten beim
dynamischen Tarif — gilt **ab dem Monat des Updates**; frühere Monate bleiben dafür bei der bisherigen Rechnung.
Abgeschlossene Monate behalten, was du gespeichert hast. Ohne Home Assistant ändert sich nichts.

→ *[Bedienung §2.3](HANDBUCH_BEDIENUNG.md#23-monat)* · *[Daten-Checker §4.8b](HANDBUCH_DATEN_CHECKER.md#48b-zaehlerstaende--sprung-in-home-assistant)*

**Speichern eines Monats rechnet nur noch fehlende Tage nach**

**Betrifft dich das?** Ja, wenn du Monate im Monatsabschluss speicherst und Home Assistant nutzt.

**Was war:** Nach dem Speichern rechnete eedc jeden Tag des Monats neu — auch Tage, die Home Assistant nicht mehr im
Verlauf hatte. Seit 4.1.1 blieben dabei Tage mit Gerätewerten stehen, die übrigen wurden trotzdem neu geschrieben.

**Was jetzt:** eedc rechnet nur Tage nach, die **fehlen**, und nur solange Home Assistant sie noch im Verlauf hat. Ein
Tag, den eedc schon hat, bleibt, wie er ist. Den früheren einmaligen Auto-Vollbackfill beim ersten Abschluss nach einem
Update gibt es nicht mehr — Lücken füllt *Einstellungen → Daten → Energieprofil-Pflege* auf Knopfdruck.

→ *[Einstellungen §5.1](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)*

**Weitere Korrekturen in dieser Version**

- **Eigenverbrauch mit Speicher am Tag:** *Cockpit → Tag* zählte die Speicherladung mit; jetzt rechnet der Tag wie
  Monat, Jahr, Live und das Energie-Dashboard (direkt verbrauchter PV-Strom plus das, was der Speicher ins Haus abgibt).
- **Dienstwagen:** der Netto-Ertrag ist in allen Sichten derselbe; die dienstlichen Ladekosten stehen als eigene Zeile
  im T-Konto, in der Finanztabelle und im Monats- und Jahresbericht — auch im laufenden Monat.
- **Community:** ein Monat ohne Netzbezug oder ohne Einspeisung wird als 0 kWh geteilt, nicht als „kein Wert".
- **Komponenten → E-Auto:** die Monatstabelle eines Dienstwagens nennt die Lademenge.
- **Wärmepumpe ohne Betrieb:** zeigen Strom- und Wärmezähler 0, steht 0 kWh da und „kein Heizbetrieb in diesem
  Zeitraum" statt „kein Stromverbrauch erfasst".
- **Balkonkraftwerk-Eigenverbrauch:** der Monatsabschluss sagt jetzt „optional — leer lassen, eedc leitet ihn aus der
  Bilanz am Hauszähler ab"; der frühere Rat, ihn zu schätzen oder gleich der Erzeugung zu setzen, wirkte nicht.
- **Komponenten → Balkonkraftwerk:** Verlauf und Jahresvergleich zeigen dieselben Zahlen wie die Kennzahlen darüber —
  vorher stand die Erzeugung dort auf 0, und ohne eingetragenen Eigenverbrauch blieb das Diagramm leer.

---

## v4.1.2 — 5. Oktober 2026

**In dieser Version:** Netto-Ertrag, Monats- und Jahresergebnis rechnen überall gleich — mit der Umsatzsteuer bei Regelbesteuerung, mit allen Posten im Tooltip · ein Jahr zeigt keine Autarkie über 100 % mehr · „Hausverbrauch" heißt jetzt Gesamtverbrauch oder Restverbrauch, mit Formel · die PV-Erzeugung mit Strings, Balkonkraftwerk und Gesamtzähler nennt am Tag, im laufenden und im abgeschlossenen Monat dieselben Zahlen (außer nach einem Abschluss über den Statistik-Import)

**Netto-Ertrag, Ergebnis, Jahr: eine Rechnung für alles**

**Betrifft dich das?** Ja, wenn eines davon auf dich zutrifft:

- deine Anlage ist **regelbesteuert** (Umsatzsteuer auf den Eigenverbrauch),
- in manchen Monaten fehlt der **Netzbezug** — etwa bei einer Volleinspeisung oder
  einem Monat, den Home Assistant nur teilweise kennt,
- du hast eine Komponente **nach der PV-Anlage gekauft** oder stillgelegt und für
  sie Betriebskosten eingetragen.

**Was war:** *Cockpit → Monat* und *Cockpit → Jahr* rechneten den Netto-Ertrag
anders als die Übersicht, der Jahresbericht und der Sensor in Home Assistant: Die
Umsatzsteuer auf den Eigenverbrauch fehlte. Für denselben Monat standen so zwei
Zahlen nebeneinander, zum Beispiel 212,00 € im Monat und 206,30 € in der
Übersicht. Das Jahr zählte zwölf Monatswerte im Browser zusammen; fehlte in einem
Monat der Netzbezug, teilte es den Eigenverbrauch aller Monate durch den Verbrauch
der übrigen — bis zu **198 % Autarkie** —, und die fehlende Stromrechnung zählte
still als 0 €. Betriebskosten einer Komponente standen auch in Monaten vor ihrer
Anschaffung im Monatsergebnis.

**Was jetzt:**

- **Ein Netto-Ertrag.** Er enthält überall dieselben Posten: Einspeisung,
  Eigenverbrauch, den Rest des Balkonkraftwerks, den Erlös eines Geräts mit eigenem
  Vergütungssatz, sonstige Erträge und Ausgaben — und bei Regelbesteuerung abzüglich
  der Umsatzsteuer auf den Eigenverbrauch. Darauf bauen **Monats- und
  Jahresergebnis** auf: plus die Ersparnis von Wärmepumpe und E-Mobilität, minus
  Stromrechnung und Betriebskosten. Der Tooltip zeigt jeden Posten mit Betrag.
- **Das Jahr rechnet eedc selbst**, nicht mehr dein Browser. Autarkie und
  Eigenverbrauchsquote nehmen nur Monate, die beide Werte haben, und sagen, wie viele
  das sind („aus 8 von 9 Monaten"). Fehlt in einem Monat die Stromrechnung, zeigt das
  Jahr kein Ergebnis und nennt den Monat, statt eine zu hohe Zahl.
- **Betriebskosten** zählen ab der Anschaffung und bis zur Stilllegung.
- In *Auswertungen → Tabelle* enthält der **Netto-Ertrag** jetzt auch die Sonstigen
  Erträge und Ausgaben (wie im Cockpit); *Auswertungen → Finanzen* zeigt dieselbe
  Zahl und nennt Sonstige Erträge und Sonderkosten als Bestandteil.
- Die Komponenten-Finanztabelle endet mit **„Monatsergebnis"** bzw.
  **„Jahresergebnis"** — dieselbe Zahl wie die Kachel darüber. Bei Regelbesteuerung
  steht die Umsatzsteuer als Aufwand in der PV-Zeile und im T-Konto als eigene Zeile.
  Mit einem **Balkonkraftwerk** trägt dessen Zeile nur, was wirklich im
  Eigenverbrauch steckt; ein Monat, in dem es keinen Erzeugungswert hat, steht als
  eigene Zeile da.

**Welche Zahlen sich ändern:** Bei regelbesteuerten Anlagen sinkt der Netto-Ertrag in
*Cockpit → Monat* und *→ Jahr* um die Umsatzsteuer auf den Eigenverbrauch. Wer
Betriebskosten für eine später gekaufte Komponente eingetragen hat, sieht in den
Monaten davor ein höheres Monatsergebnis. Hat eine regelbesteuerte Anlage
deaktivierte oder stillgelegte Komponenten mit Betriebskosten oder einen sonstigen
Erzeuger (etwa ein BHKW), kann sich der Umsatzsteuer-Anteil — und damit der
Netto-Ertrag der Übersicht — auch dort, im Jahresbericht und im Sensor einmal
verschieben — in der Langzeitstatistik von Home Assistant ist
das ein einmaliger Sprung, kein Messfehler.

→ *[Bedienung §2.3](HANDBUCH_BEDIENUNG.md#23-monat)* · *[Glossar: Netto-Ertrag](GLOSSAR.md#strompreise--tarife)*

**Gesamtverbrauch und Restverbrauch statt „Hausverbrauch"**

**Betrifft dich das?** Ja, wenn du *Cockpit → Live* oder *Cockpit → Tag* benutzt.

**Was war:** Das Wort „Hausverbrauch" stand für zwei verschiedene Zahlen. Die
Kachel unter dem Energiefluss meinte damit alles, was das Haus verbraucht hat; die
Stundentabelle in *Cockpit → Tag* meinte den Teil, den kein einzeln erfasstes Gerät
erklärt. Im Energiefluss hieß derselbe Rest „Haushalt" — und sein Tooltip zeigte
darunter als „Heute" den Gesamtverbrauch des Tages.

**Was jetzt:** Zwei Wörter für zwei Zahlen, jede mit ihrer Formel im Tooltip:

- **Gesamtverbrauch** = Eigenverbrauch + Netzbezug — die Live-Kachel, die Spalte in
  der Stundentabelle, die Bilanzen von Tag, Monat und Jahr.
- **Restverbrauch** = Gesamtverbrauch − separat erfasste Verbraucher (Wärmepumpe,
  Wallbox, Geräte mit eigenem Zähler) — die Mitte des Energieflusses, der
  Live-Tagesverlauf, das Verbrauchsprofil, die Stundentabelle und der
  Stundenverlauf in *Cockpit → Tag*, die Monatsauswertung „Verbrauch nach Kategorie".

Die Zahlen selbst ändern sich nicht. Auch die Meldungen des Daten-Checkers sagen
jetzt Gesamtverbrauch.

→ *[Glossar](GLOSSAR.md)* · *[Bedienung §2.1 Live](HANDBUCH_BEDIENUNG.md#21-live)*

**Weitere Korrekturen in dieser Version**

- **Dynamischer Tarif:** *Cockpit → Monat* bewertet deinen Eigenverbrauch jetzt mit dem
  Preis der Stunden, in denen er Netzbezug ersetzt hat (meist mittags) — wie Übersicht und
  Jahresbericht. Vorher stand dort eine zu hohe Ersparnis. Auch der **Vorjahresvergleich**
  rechnet die Stromrechnung des Vorjahresmonats jetzt mit denselben gemessenen Preisen wie
  der Monat selbst.
- **E-Auto mit Rückspeisung ins Haus (V2H):** *Cockpit → Monat* und *→ Jahr* zählen die
  Rückspeisung jetzt zum Eigenverbrauch — wie Übersicht und Jahresbericht schon immer.
  Eigenverbrauch, Autarkie und Ergebnis steigen dort um diesen Anteil.
- **Strings und Anlagen-PV-Zähler:** Hast du deinen Strings eigene Zähler und zusätzlich einen
  Zähler für die ganze Anlage zugeordnet, zeigt *Cockpit → Monat* jetzt schon vor dem
  Monatsabschluss die Summe der Strings — vorher den Anlagenzähler, und die Zahl sprang beim
  Abschluss. Der Anlagenzähler steht für die ganze Anlage (Strings und Balkonkraftwerk) und
  füllt nur noch, was die Quellen mit eigenem Zähler nicht erklären. **Im laufenden Monat**
  wirkt das erst jetzt richtig: Bisher ersetzte *Cockpit → Monat* dort den Anlagenzähler aus
  Home Assistant durch den Zähler einer einzelnen Quelle — mit Gesamtzähler, Balkonkraftwerk-Zähler
  und Strings ohne eigenen Zähler standen nach drei Tagen 9 statt 63 kWh da, Eigenverbrauch und
  Autarkie 0. Jetzt zählt der Anlagenzähler im laufenden Monat genauso wie nach einem Abschluss mit
  „Aus HA laden" — nicht wie nach dem Statistik-Import, der den Gesamtzähler nicht speichert (dort
  zeigt der abgeschlossene Monat weiter weniger, im Beispiel 930 statt 1000 kWh).
- **Cockpit → Tag mit Gesamtzähler:** Hat eine PV-Quelle (etwa dein Balkonkraftwerk) einen
  eigenen Zähler und deine Anlage zusätzlich einen Gesamtzähler, behält sie am Tag jetzt ihren
  gemessenen Wert — vorher bekam sie nur ihren Anteil nach Leistung (im Beispiel 1,56 statt
  3,0 kWh). Nur Quellen ohne eigenen Zähler teilen sich den Rest. Der heutige Tag rechnet sofort
  so; ältere Tage ändern sich, wenn du sie unter *Einstellungen → Daten → Energieprofil-Pflege*
  neu berechnen lässt.
- **PV doppelt am Tag ohne Stundenwerte aus Home Assistant:** Summiert eedc die Leistung deiner
  Anlage selbst über den Tag und hast du daneben kWh-Zähler für die PV, standen beide Summen im
  Tag — der laufende Monat zeigte das Doppelte (im Beispiel 126 statt 63 kWh). Jetzt zählen nur die
  Zähler. Ältere Tage ändern sich durch Neuberechnen.
- **Balkonkraftwerk mit eigenen PV-Modulen:** Im laufenden Monat und vor dem Monatsabschluss
  zählte *Cockpit → Monat* den Zähler des Balkonkraftwerks **und** die gemessenen Module darunter
  (im Beispiel 72 statt 63 kWh). Jetzt gibt das Balkonkraftwerk seine Erzeugung im Monat an seine
  Module ab — vor und nach dem Abschluss dieselbe Zahl, die Zeile „Balkonkraftwerk" bleibt leer.
  Ohne eigenen Zähler nennt diese Zeile im laufenden Monat auch keinen geschätzten Anteil mehr.
- **Ein String ohne Monatswert:** Fehlt einem String der Wert eines Monats und gibt es keinen
  Gesamtwert, zeigt der abgeschlossene Monat jetzt die Erzeugung der übrigen Strings — vorher fiel
  die ganze String-Summe weg und es stand nur das Balkonkraftwerk da (im Beispiel 90 statt
  450 kWh, Eigenverbrauch 0). *Cockpit → Monat* und *→ Jahr* sagen, dass es eine Teilsumme
  ist: War der String in dem Monat wirklich außer Betrieb, stimmt die Zahl, sonst fehlt seine
  Erzeugung. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) nennt den Monat.
- **Statistik-Import, Anlage nur mit Balkonkraftwerk:** Die Vorschau schlug abgeschlossene Monate
  zum Import vor, obwohl sie Werte hatten. Jetzt erkennt sie den Wert des Balkonkraftwerks.
- **Balkonkraftwerk neben einem Wert für die ganze Anlage:** Hat dein Balkonkraftwerk einen
  eigenen Zähler (oder einen eingetragenen Monatswert) und deine Anlage zusätzlich einen
  PV-Gesamtzähler, zählte ein abgeschlossener Monat das Balkonkraftwerk doppelt — im Beispiel
  1045 statt 1000 kWh, Eigenverbrauch und Autarkie zu hoch. Jetzt geht der Wert des
  Balkonkraftwerks zuerst vom Gesamtzähler ab, nur der Rest wird auf die Module ohne eigenen
  Zähler verteilt. Hat der Statistik-Import solche Monate schon verteilt, zeigt seine Vorschau
  sie jetzt als Konflikt; ein erneuter Import dieses Monats verteilt sie richtig, wenn mehrere
  Module keinen eigenen Zähler haben.
- **Balkonkraftwerk ohne eigenen Wert:** Ist für einen Monat ein PV-Gesamtwert gespeichert
  (eingetragen oder importiert) und hat dein Balkonkraftwerk keinen eigenen Wert, fehlte seine
  Erzeugung im abgeschlossenen Monat, sobald alle Strings einen Wert hatten — im Beispiel 930
  statt 1000 kWh, und die Zahl sprang beim Monatsabschluss. Jetzt bekommt es seinen Anteil
  nach Leistung, überall so wie in *Komponenten → PV-Strings*; Eigenverbrauch, Autarkie und
  Ersparnis steigen entsprechend. Im Verlauf steht der Anteil beim Balkonkraftwerk, und der
  Tooltip sagt „davon geschätzt (kWp-Anteil)"; die Werte des Balkonkraftwerks selbst bleiben die
  gemessenen. Kommt der Gesamtzähler aus Home Assistant, gilt das jetzt auch nach „Aus HA
  laden" (nächster Punkt). Nur der Statistik-Import speichert ihn weiterhin nicht — wer so
  abschließt, gibt dem Balkonkraftwerk einen eigenen Zähler oder trägt seinen Monatswert ein.
- **„Aus HA laden" übernimmt den PV-Gesamtzähler:** Hast du in Home Assistant einen
  PV-Gesamtzähler zugeordnet, steht er nach „Aus HA laden" im Formular in einer eigenen Zeile
  „PV-Gesamtzähler aus Home Assistant" — auch wenn deine Module eigene Werte haben. Gespeichert
  wird, was in der Zeile steht; ist sie beim Speichern leer, hat der Monat keinen Gesamtwert.
  Ein schon gespeicherter Gesamtwert steht beim Bearbeiten jetzt immer sichtbar da — auch ohne
  „Aus HA laden", als „PV-Gesamtwert der Anlage" — und lässt sich ändern oder entfernen; bisher
  ging er unsichtbar mit, sobald deine Module Werte hatten. Bisher kam der Zähler dort nie an: Mit Strings 550 + 380 kWh,
  Balkonkraftwerk ohne Zähler und Gesamtzähler 1000 kWh zeigte der abgeschlossene Monat 930
  statt 1000 kWh, mit einem String ohne eigenen Sensor stand er in Übersicht und Tabelle ganz
  ohne PV da, mit Balkonkraftwerk-Zähler (45 kWh) und Strings ohne Sensor bei 45 statt 1000 kWh.
  Jetzt nennt der Monat vor und nach dem Abschluss dieselbe Zahl. Weicht der Gesamtzähler von
  „PV-Erzeugung (berechnet)" ab, steht er darunter. Einen schon abgeschlossenen Monat ergänzt
  du über „Aus HA laden" → „Mit HA-Werten fortfahren" → Speichern. „Monat einfügen" und der
  Statistik-Import schlagen ihn weiterhin nicht vor bzw. speichern ihn nicht.
- **HA-Sensor „spezifischer Ertrag" mit Balkonkraftwerk:** Hat deine Anlage **nur** ein
  Balkonkraftwerk, nennt der Sensor jetzt dieselbe Zahl wie die Kachel in *Cockpit → Übersicht*
  und verschiebt sich dafür einmalig (im Beispiel von 143,75 auf 586,73 kWh/kWp). Dasselbe gilt,
  wenn in einzelnen Monaten nur dein Balkonkraftwerk einen Wert hat und die Module keinen — etwa
  bevor die Module dazukamen. Der Sensor kann dadurch sinken (im Beispiel von 821 auf 385); fehlen
  in solchen Monaten nur die Modulwerte, trag sie nach.
- **Spezifischer Ertrag in *Auswertungen → Tabelle*:** Mit einem Balkonkraftwerk lag die
  (standardmäßig ausgeblendete) Spalte „Spez. Ertrag" um dessen Anteil zu hoch — die
  Erzeugung zählte das Balkonkraftwerk mit, die Nennleistung nicht (im Beispiel 100,0 statt
  92,6 kWh/kWp). Jetzt nennt die Tabelle denselben Wert wie das Cockpit.
- **PV-Strings mit nachträglich zugeordneten Modulen:** Hast du deinem Balkonkraftwerk
  später PV-Module zugeordnet, fehlte in *Komponenten → PV-Strings* und im Abschnitt
  „String-Vergleich" des Jahresbericht-PDF seine Erzeugung aus der Zeit davor. Jetzt steht das
  Balkonkraftwerk für diese Monate mit eigener Zeile da, und die Summe stimmt mit dem Cockpit
  und mit der Monatstabelle des Berichts überein — auch unter *Alle Jahre* und in der
  Gesamtlaufzeit. Beide Sichten zeigen dieselben Zeilen. Und hast du **alle** Module eines
  Balkonkraftwerks deaktiviert, zählt unter *Auswertungen → CO₂* seine graue Energie wieder
  mit, statt ganz zu fehlen — „klimapositiv ab" rückt dadurch etwas nach hinten.
- **Jahresbericht-PDF, „String-Vergleich":** Jeder String wird nur über die Monate
  verglichen, in denen er einen Wert hat — im laufenden Jahr, im Jahr der Inbetriebnahme oder
  nach einem Zubau stand dort bisher das SOLL des ganzen Jahres gegen die erfassten Monate
  (im Beispiel −52 % statt −2 %). Wie viele Monate es sind, steht an der Zeile. Der
  spezifische Ertrag im Gesamtzeitraum ist jetzt derselbe saisonal gewichtete Jahreswert wie
  die Kachel im Cockpit. Und die Werte je String sind
  dieselben wie unter *Komponenten → PV-Strings*, auch bei einem Balkonkraftwerk ohne eigenen
  Wert — ein nach kWp verteilter Wert heißt dort wie hier „geschätzt (kWp-Anteil)".
- **Community:** Ausrichtung, Neigung, Wallbox- und Balkonkraftwerk-Leistung im geteilten
  Datensatz zählen nur noch die Geräte, die du heute hast — stillgelegte oder ersetzte
  Geräte verschoben sie bisher (im Beispiel „20°, gemischt" statt „30°, Süd").
- **Tage vor einer Anschaffung:** Tag-Status, der Daten-Checker-Hinweis zu Tagen ohne Werte
  und die Vorschauen der Reparatur-Werkbank und von „Tag neu berechnen" nennen für einen Tag
  nur die Geräte, die es an diesem Tag schon gab.
- **Vorjahresvergleich:** Der Vergleichswert ist jetzt genau derselbe Monat des Vorjahres,
  wie du ihn direkt aufrufst — vorher konnte er davon abweichen.
- **Mehrere Wärmepumpen:** Die Ersparnis in der Kachel ist jetzt die Summe der Geräte —
  dieselbe Zahl wie im T-Konto darunter.
- **Speicher mit Netzladung:** Die Komponenten-Finanztabelle zieht die Netzladung nicht mehr
  doppelt ab; sie steht nur noch als Hinweis an der Speicher-Zeile.
- **Cockpit → Jahr** nennt einen vergangenen Monat ohne Monatsabschluss in einer Zeile über
  dem Vergleich — er zählt weiter mit, Übersicht und Jahresbericht zählen ihn nicht.
- **CSV-Export von *Auswertungen → Finanzen*:** Die Spalte „Netto nach Sonderkosten" entfällt
  — sie war dieselbe Zahl wie „Netto-Ertrag", der die Sonstigen Positionen jetzt enthält. Die
  Spalten heißen „Netto-Ertrag PV inkl. Sonstige (€)" und „davon Sonderkosten (€)". Wer die
  CSV weiterverarbeitet, passt die Spaltennamen an.
- **Tagesverlauf ohne Home-Assistant-Verlauf** fällt wieder auf MQTT zurück, und der
  nächtliche Wetter-Nachzug ersetzt keinen vollständigen Tag mehr durch einen teilweise
  gelöschten.
- **Gemessen 0 ist 0:** Zeigt dein Zähler aus Home Assistant im laufenden Monat keinen
  Zuwachs — der Netzbezug in einem autarken Monat oder die Einspeisung bei Nulleinspeisung —,
  zeigt *Cockpit → Monat* jetzt 0 kWh statt „—" und rechnet weiter: im Beispiel Autarkie
  100 %, Stromrechnung 0,00 € und Ergebnis 16,20 €, und der Rat „Zähler zuordnen" verschwindet.
  Dasselbe gilt für einen vergangenen Monat ohne Abschluss — und für einen abgeschlossenen
  Monat, in dem dein Monatsabschluss bei Balkonkraftwerk, Speicher oder PV-Gesamtzähler 0
  gespeichert hat: wo dort bisher „—“ stand, steht jetzt 0. Das gilt für Einspeisung,
  Netzbezug, den PV-Gesamtzähler, Speicher, Balkonkraftwerk, Wallbox und E-Auto; für
  Wärmepumpe und einzelne Strings noch nicht.
- **Mehrere Wärmepumpen, eine Ersparnis überall:** Auch im laufenden Monat und in einem Monat
  ohne Abschluss ist die Wärmepumpen-Ersparnis in *Cockpit → Monat* jetzt die Summe deiner
  Geräte, jedes mit seinen eigenen Angaben und den Preisen des Monats — im Beispiel mit zwei
  Wärmepumpen 5,76 € statt 1,44 € im laufenden Monat. Sichtbar wird es im laufenden Monat mit
  mehreren Wärmepumpen und im Monat ohne Abschluss; trägt eedc den Kühlanteil eines Monats aus
  dem Betriebsmodus nach, zieht ihn jetzt auch das T-Konto ab (im Beispiel 124 € statt 115 €).
- **Verbrauchsprognose mit Wärmepumpe:** Warmwasser und Kühlen werden nicht mehr mit der
  Außentemperatur hoch- oder heruntergerechnet — ein Warmwasser-Zyklus braucht an einem warmen
  Tag nicht ein Zehntel. Im Beispiel steht an einem Tag mit 16 °C 2,7 statt 0,9 kWh
  Wärmepumpen-Strom, an einem Tag mit 0 °C 23 statt 27 kWh; nach einer milden Woche bleibt die
  Prognose bei gleichem Wetter, wie sie ist. Getrennt wird nur, wenn deine Wärmepumpe Warmwasser
  oder Kühlen je Stunde erkennen lässt (Betriebsmodus-Sensor oder getrennte Leistungssensoren);
  nach einer milden Lernwoche ändert sich die Prognose für alle Wärmepumpen leicht.

---

## v4.1.1 — 2. Oktober 2026

**In dieser Version:** das Speichern eines Monats überschreibt ältere Tage nicht mehr — Gerätewerte und Aufteilung Heizen/Kühlen bleiben · die Verbrauchsprognose gibt es auch für morgen · die Wärmepumpe verschiebt die Verbrauchsprognose nicht mehr in die Nacht · die Wetter-Monatsreihe steht auf einem Lineal, mit neuem Block „Sonnenangebot" · warum eine eingebettete Karte „401" zeigt · ein „—" in einer Kachel zeigt keine Rechnung mehr.

**Speichern eines Monats überschreibt ältere Tage nicht mehr**

**Betrifft dich das?** Ja, wenn du eedc mit Home Assistant betreibst und einem
Gerät einen Leistungssensor zugeordnet hast — besonders, wenn eedc den Strom
deiner Wärmepumpe oder Klimaanlage nach Heizen, Kühlen und Warmwasser aufteilt.

**Was war:** Seit Version 4.0.47 rechnet eedc bei jedem Speichern eines Monats
alle Tage dieses Monats neu. Home Assistant hebt seinen Verlauf standardmäßig
aber nur rund **zehn Tage** auf. Für ältere Tage bekam eedc deshalb eine
Leistungskurve ohne einen einzigen Wert — und schrieb den Tag trotzdem neu: Die
**Gerätewerte je Stunde** wurden leer, ebenso die **Betriebsart**; danach stand
der Monat auf **„nicht aufgeteilt"**. Ein Gerät, das nur einen Leistungssensor
und keinen Stromzähler hat (etwa eine Split-Klimaanlage), verlor beim Speichern
auch seine **Tagesmenge**. Die Gerätewerte je Stunde und die Betriebsart gingen
ebenso über „Tag neu aggregieren" und „Mehrere Tage neu aggregieren" in der
Reparatur-Werkbank verloren und über die Knöpfe „Neu aggregieren" im
Daten-Checker.

**Was jetzt:** Ein Tag, für den Home Assistant keine Leistungswerte mehr hat,
bleibt beim Speichern eines Monats stehen. Die Reparatur-Werkbank und die Knöpfe
im Daten-Checker holen die Kurve in diesem Fall aus der **Langzeitstatistik**
von Home Assistant; hat auch die nichts, bleibt der Tag unverändert, und die
Meldung sagt dir, warum. Wird ein Tag doch neu geschrieben, bleibt die
gespeicherte Betriebsart stehen — ebenso Ladestand und Strompreis, wenn deren
Sensor keine Langzeitstatistik hat.

**Schon betroffen?** Die **Gerätewerte** holst du zurück: *Einstellungen →
Daten → Energieprofil-Pflege → „Mehrere Tage neu aggregieren"* für die
betroffenen Tage (höchstens 31 je Lauf) — eedc nimmt sie aus der
Langzeitstatistik, soweit die den Tag kennt. Die **Betriebsart** kennt die
Langzeitstatistik nicht; sie kommt nur über eine Sicherung von eedc aus der Zeit
davor zurück.

**Neu im Daten-Checker:** Passt die Aufteilung eines Monats nicht zum
eingetragenen Stromverbrauch des Geräts — zusammen mehr als der Monatsstrom,
oder der Monatsstrom fehlt —, speichert eedc sie nicht. Das geschah bisher
still; jetzt nennt der Daten-Checker den Monat und beide Zahlen und führt zum
Monatsabschluss.

→ *[Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)* · *[Daten-Checker §4.14](HANDBUCH_DATEN_CHECKER.md#414-klimaanlage--betriebsmodus)*

**Die Verbrauchsprognose für morgen kommt in Home Assistant an**

**Betrifft dich das?** Ja, wenn du den MQTT-Export nutzt und in Home Assistant über
die Nacht planst — zum Beispiel den Speicher zur günstigsten Stunde laden willst.

**Was war:** eedc gab die PV-Prognose für morgen aus, den Verbrauch aber nur für
heute. Wer den Speicher abends so laden wollte, dass er bis zum Morgen reicht,
kannte nur die eine Hälfte der Rechnung.

**Was jetzt:** Ein neuer Sensor **Verbrauchsprognose morgen**. Er rechnet genau
wie die Verbrauchsprognose für heute: dein eigenes Profil für den Wochentag von
morgen — am Freitag also das Wochenend-Profil für Samstag — und den
Wärmepumpen-Anteil mit der Temperaturvorhersage von morgen. Das Stundenprofil
reist als Attribut mit, dazu das **Datum**, für das der Wert gilt; so erkennt
eine Automation nach Mitternacht, ob schon der neue Wert da ist. Ohne eigenes
Profil für den Tagestyp von morgen gibt es den Sensor nicht — eedc schreibt kein
Standardprofil in eine Automation.

⭐ **Er startet abgewählt.** Wie jeder Sensor, der mit einem Update dazukommt,
musst du ihn einmal anhaken: *Einstellungen → Integration → MQTT-Export*, er
trägt dort die Markierung **„Neu"**.

→ *[Sensor-Referenz §11](SENSOR-REFERENZ.md#anlage-weite-sensoren)*

**Die Wärmepumpe verschiebt die Verbrauchsprognose nicht mehr in die Nacht**

**Betrifft dich das?** Ja, wenn eine Wärmepumpe zu deiner Anlage gehört und eedc
die Außentemperatur kennt.

**Was war:** eedc korrigiert den Wärmepumpen-Anteil der Verbrauchsprognose mit
der Temperaturvorhersage. Bisher bekam dabei **jede Stunde** ihren eigenen
Faktor aus ihrer eigenen Temperatur. Weil es nachts kälter ist als am
Nachmittag, rechnete eedc die Nachtstunden hoch und die Nachmittage herunter —
auch an einem Tag, der genau so warm war wie die Woche, aus der dein Profil
stammt. Den Tagesgang deiner Heizung kennt das Profil aber längst.

**Was jetzt:** Die Korrektur fragt nur noch, ob der **ganze Tag** kälter oder
wärmer ist als diese Woche, und verteilt das gleichmäßig auf alle Stunden. Bei
gleichem Wetter bleibt dein Profil, wie es ist. Du siehst die Änderung an der
Kachel **Verbrauchsprognose** in *Cockpit → Live* und an
`eedc_verbrauchsprognose_heute_kwh` — und an allem, was darauf aufbaut, etwa der
Überschuss-Prognose.

→ *Cockpit → Live*

**Sonnenstunden und Globalstrahlung: eine Quelle für die ganze Reihe**

**Betrifft dich das?** Ja, wenn du Monate per CSV importiert und andere über den
Wetter-Knopf im Monatsabschluss geholt hast — oder wenn du Jahre miteinander
vergleichst, um zu sehen, ob ein schwaches Jahr am Wetter lag.

**Was war:** Der CSV-Import holte die Wetterwerte immer von Open-Meteo, der Knopf
im Monatsabschluss von der Quelle, die an deiner Anlage eingestellt ist. Beide
liefern plausible Zahlen, messen **Sonnenstunden** aber sehr verschieden — für
denselben Monat und Ort stehen 380 h gegen 232 h. Eine Reihe aus beiden Wegen
lag damit auf zwei Linealen, und ein Jahresvergleich daraus sagte mehr über die
Quelle als über die Sonne.

**Was jetzt:** Jeder Weg folgt der eingestellten Quelle, und jeder Wert trägt
seine Herkunft. Der **Daten-Checker** meldet Monate mit fehlenden Werten oder
mit einer anderen Quelle, und die **Reparatur-Werkbank** zieht die Reihe mit
Vorschau auf eine Quelle nach („Wetterreihe nachziehen"). Fehlt einem
abgeschlossenen Monat ein Wert, füllt eedc die Lücke nachts selbst — ohne etwas
zu überschreiben. Im Monatsabschluss steht bei den Wetterfeldern nicht mehr der
Vormonat als Vorschlag.

Neu dazu in *Auswertungen → Prognose-vs-IST*: der Block **„Sonnenangebot"** mit
Globalstrahlung und Sonnenstunden je Monat — die Antwort auf „war mein Jahr
schwach, oder meine Anlage?", ohne Performance Ratio.

→ *[Prognosen](HANDBUCH_PROGNOSEN.md)* · *[Daten-Checker](HANDBUCH_DATEN_CHECKER.md)*

**Eingebettete Karte zeigt „401: Unauthorized"**

**Betrifft dich das?** Nur, wenn du eine eedc-Anzeige als Webseiten-Karte in dein
Home-Assistant-Dashboard eingebettet hast.

**Was war:** Das Handbuch nannte als Auslöser „jede neue Anmeldung". Der
eigentliche Auslöser ist ein **Neustart von Browser oder Home-Assistant-App** —
auch wenn du dabei angemeldet bleibst.

**Was jetzt:** Handbuch und Dialog „Link / Einbetten" sagen es so. Abhilfe wie
bisher: einmal **eedc** in der Seitenleiste öffnen, dann das Dashboard neu laden.

→ *[Bedienung §1.5](HANDBUCH_BEDIENUNG.md#15-eine-eedc-anzeige-im-home-assistant-dashboard)*

**Ein „—" in einer Kachel zeigt keine Rechnung mehr**

**Was war:** Stand in einer Kachel „—", weil eedc einen Wert bewusst zurückhält,
zeigte der Tooltip darunter trotzdem eine Rechnung mit Zahlen — man konnte sich
den zurückgehaltenen Wert selbst ausrechnen.

**Was jetzt:** Der Tooltip nennt dann nur noch die Formel. Warum ein Wert fehlt,
sagt der Daten-Checker.

---

## v4.1.0 — 28. September 2026

**In dieser Version:** der Energiefluss ordnet sich selbst · Einzelwerte auf Klick, mit heutigem Ertrag · wahlweise vor einem Anlagenbild · ein Auto an der Wallbox zählt nur einmal · der Stromverbrauch einer Wärmepumpe bleibt aktuell.

**Der Energiefluss wird auch mit vielen Geräten lesbar**

**Betrifft dich das?** Ja, wenn du mehrere PV-Strings, Speicher oder Verbraucher hast
— oder den Energiefluss am Telefon anschaust.

**Was war:** Alle Geräte standen nebeneinander, bis die Beschriftungen ineinander
liefen. Bei sechs Strings war das schon am Laptop so.

**Was jetzt:** Wird es eng, fasst eedc gleichartige Geräte zu **einer Kachel**
zusammen — PV-Strings nach ihrer Ausrichtung („Süd (5)"), sonst nach ihrem
Wechselrichter; Speicher und Verbraucher nach Art. Auf der Kachel steht die
gemeinsame Leistung. **Ein Klick darauf öffnet die Einzelwerte** als Liste mit einem
Balken je Gerät, mit aktueller Leistung und **„heute X kWh"**. Solange genug Platz
ist, bleibt alles einzeln stehen; die Karte wird dabei nie höher, und die Schrift
bleibt lesbar.

**Neu außerdem:** Über den Erzeugern steht ihre **Gesamtleistung** in einem feinen
Rahmen. Und ein **Auto an einer Wallbox** steckt jetzt in der Wallbox-Kachel statt
daneben — mit Ladezustand und Richtung.

→ *Cockpit → Live*

**Der Energiefluss wahlweise vor einem Anlagenbild**

**Betrifft dich das?** Nur, wenn du magst — die bisherigen Varianten bleiben genau
wie sie sind.

**Was jetzt:** Unter den Hintergrund-Varianten steht neben „technisch" und
„schlicht" jetzt **„Haus"**: Der Energiefluss liegt dann vor einem Bild mit Haus,
Photovoltaik, Speicher, Wallbox und Auto. Es gibt ein Tag- und ein Nachtbild, passend
zum hellen bzw. dunklen Modus. Die Kacheln stehen dabei genauso wie in der
technischen Ansicht.

⚠ **Die Bilder sind KI-erzeugte Beispielbilder** — sie zeigen nicht deine Anlage.

→ *Cockpit → Live → Hintergrund*

**Ein bidirektionales Auto an der Wallbox zählt einmal**

**Betrifft dich das?** Ja, wenn du ein V2H-fähiges Auto an einer erfassten Wallbox
lädst.

**Was war:** Die Leistung des Autos zählte doppelt — einmal als Wallbox-Ladung,
einmal als Batterie-Ladung. Der Eigenverbrauchs-Anteil in der Live-Ansicht wurde
dadurch viel zu klein.

**Was jetzt:** Die **Wallbox** bucht die Richtung, in beide Richtungen; die
Batterie-Rolle trägt nur noch eine wirklich gemessene Entladung. Es ging nur um die
Live-Anzeige — an deinen gespeicherten Werten ändert sich nichts.

**Der Stromverbrauch der Wärmepumpe bleibt aktuell**

**Betrifft dich das?** Ja, wenn deine Wärmepumpe auf **getrennte Strommessung**
steht (Heizen und Warmwasser einzeln).

**Was war:** Den Gesamtverbrauch rechnet eedc in diesem Fall selbst aus beiden
Achsen — bisher aber nur beim **ersten** Speichern eines Monats. Wer später eine der
beiden Zahlen korrigierte, dessen Gesamtwert blieb auf dem alten Stand stehen. Der
Daten-Checker warnte dann über einen Wert, den man im Formular gar nicht sehen
konnte.

**Was jetzt:** eedc rechnet die Summe bei **jedem** Speichern neu. Und trägt ein
Monat einen eigenen Gesamtwert — von Hand eingetragen oder von einem zugeordneten
Gesamtzähler —, dann zeigt das Formular das Feld *Stromverbrauch* auch an. Einen
stehen gebliebenen alten Wert räumst du weg, indem du das Feld leerst und speicherst;
die Hinweise des Daten-Checkers nennen diesen Handgriff jetzt.

→ *Monatsabschluss*

**Kleinere Korrekturen**

- **„Verbindung testen" beim MQTT-Import** meldete „Not authorized", obwohl das
  gespeicherte Passwort stimmte — der Test prüft jetzt genau das, womit sich der
  Import auch beim Start verbindet. Stand das Passwort nur in der
  Add-on-Konfiguration, lief der Import nach dem Speichern außerdem bis zum nächsten
  Neustart ohne Passwort; auch das ist behoben.
- **Ein geleertes Prognose-Feld bleibt geleert:** PV-Ladeanteil und Benzinpreis am
  E-Auto sowie der PV-Anteil an der Wärmepumpe standen mit ihrem Standardwert
  vorbelegt und wurden beim Speichern als *gepflegt* zurückgeschrieben. Der Weg zum
  **gemessenen** Anteil hielt damit nur bis zum nächsten Speichern.
- **Kategorie unter „Sonstiges":** Beim Bearbeiten eines älteren Geräts ohne
  Kategorie wurde stillschweigend „Erzeuger" gesetzt — ein Verbraucher konnte so in
  die Erzeugung rutschen. Erste Option ist jetzt „Automatisch (nach den
  Monatswerten)", und sie bleibt auch stehen.

---

## v4.0.52 — 27. September 2026

**In dieser Version:** ein geleertes Eingabefeld legt keine Auswertung mehr lahm · die Zählerstand-Linie ist im Dunkelmodus wieder zu sehen.

**Leere Eingabefelder: Auswertungen laufen weiter**

**Betrifft dich das?** Ja, wenn du an einer Komponente ein Zahlenfeld leerst — zum
Beispiel den PV-Ladeanteil am E-Auto, damit die Prognose mit deinem **gemessenen**
Anteil rechnet.

**Was war:** Ein geleertes Feld ließ *Auswertungen → ROI* für die ganze Anlage mit
einer Fehlermeldung stehen; ein geleerter Speicher-Wirkungsgrad konnte dasselbe in
*Cockpit → Aussicht* auslösen. Der einzige Rückweg war, wieder irgendeine Zahl
einzutragen.

**Was jetzt:** Ein geleertes Feld heißt „nicht gepflegt" — es greift der gemessene
Wert, die nächste Stufe oder der Standard, und die Auswertung läuft weiter. Eine
eingetragene **0** bleibt dabei eine 0 (sie ist eine Aussage, kein leeres Feld).
Den PV-Ladeanteil zu leeren ist damit wie vorgesehen der Weg zum gemessenen Anteil.

**Zählerstände: kräftige Linie statt Grau in Grau**

**Betrifft dich das?** Ja, wenn du einen Verbrauchszähler (Wasser, Gas, …) erfasst
und den Verlauf in *Cockpit → Tag/Monat/Jahr* ansiehst — besonders im Dunkelmodus.

**Was war:** Die Verlaufslinie war grau und ging im Dunkelmodus gegen das
gestrichelte Gitter unter; das Gitter war sogar heller als die Linie.

**Was jetzt:** Die Linie trägt ein kräftiges Wasserblau, und das Gitter nimmt sich
im Dunkelmodus in **allen** Diagrammen zurück. Danke an MartyBr für den Screenshot.

---

## v4.0.51 — 27. September 2026

**In dieser Version:** Zählerlücken rechnen wie Home Assistant · jedes E-Auto trägt seine eigene Heimladung · die Prognose ist verfeinert.

**E-Auto: Was du fährst, und was du lädst, sind wieder zwei Zahlen**

**Betrifft dich das?** Ja, wenn du ein E-Auto erfasst, besonders mit Wallbox oder
mit Laden unterwegs.

**Was war:** Am E-Auto gibt es zwei Mengen: die **Heimladung** (was zu Hause ins
Auto geht) und den **Fahrverbrauch** (woraus die kWh/100 km entstehen). eedc hat
den Fahrverbrauch als Heimladung eingesetzt, sobald keine Ladung eingetragen war,
auch wenn die Wallbox in dem Monat nachweislich nichts geladen hatte. Und beim
Start hat eedc den Fahrverbrauch sogar in „Ladung" umgebucht.

**Was jetzt:**

- **Eine Wallbox mit 0 kWh zeigt 0.** Der Fahrverbrauch springt nur noch ein, wenn
  über die Heimladung gar nichts bekannt ist, und dann ausdrücklich als
  **Schätzung**. Die Umbuchung beim Start ist abgeschaltet; Umbuchungen seit dem
  09.05.2026 werden beim ersten Start einmalig zurückgenommen.
- **Laden unterwegs kostet überall Geld.** E-Auto-Hub, T-Konto, Aussichten und die
  HA-Sensoren ziehen die externen Ladekosten jetzt nach derselben Regel ab.
- **„Ladung gesamt" ist überall Heim + Extern**, und die **kWh/100 km** folgen
  überall einer Regel: je Monat der gemessene Fahrverbrauch, sonst die Ladung;
  über einen Zeitraum die Summe der Monate durch die Kilometer. Der HA-Sensor
  „Verbrauch" am E-Auto rechnet genauso und sagt im Attribut `quelle`, ob der Wert
  gemessen oder angenähert ist.
- **Der Monatsabschluss schlägt bei der Heimladung auch 0 vor**, wenn die Wallbox
  im Monat nichts geladen hat.
- **Der laufende Monat wählt die Ladequelle wie ein abgeschlossener.** In
  *Cockpit → Monat* stand bisher die größere von Wallbox- und Auto-Zahl; jetzt
  gilt dieselbe Regel wie nach dem Monatsabschluss, und die Zahl springt beim
  Abschluss nicht mehr.
- **Die CO₂-Einsparung der E-Mobilität im Jahresbericht (PDF)** ist dieselbe Zahl
  wie in *Cockpit → Jahr* — mit dem Vergleichs-Verbrenner deines Fahrzeugs statt
  einer Pauschale.

**Was du tun musst:** Nichts. ⚠ **Wer externe Ladung pflegt, sieht die Ersparnis
gegenüber dem Verbrenner kleiner** — in der App und in Home Assistant, wo
`e_auto_ersparnis_vs_benzin_euro`, `jahres_ersparnis_euro`, `roi_prozent` und
`amortisation_jahre` einmalig springen (die Langzeitstatistik bekommt einen Knick,
deine Daten ändern sich nicht). Wer keine externe Ladung erfasst, merkt davon
nichts. Hast du den Fahrverbrauch schon **bis Anfang Mai 2026** erfasst, kann er in
diesen alten Monaten als „Ladung" stehen geblieben sein — eedc kann diese Fälle
nicht von echten alten Ladungen unterscheiden. Trag ihn dort im Monatsabschluss
wieder unter „Verbrauch" ein.

→ [Bedienung → E-Auto](HANDBUCH_BEDIENUNG.md#35-e-auto) · [Berechnungen §3.4](BERECHNUNGEN.md#34-e-auto-einsparung)

### Jedes Auto trägt seine eigene Heimladung, die Wallbox den Rest

**Betrifft dich das?** Ja, wenn du eine Wallbox hast — besonders mit zwei Autos,
einem Dienstwagen oder Gästen, die bei dir laden.

**Was war:** eedc kannte je Monat nur **eine** Heimlade-Quelle. Hatte die Wallbox
geladen, galt ihre ganze Menge als deine private Heimladung und wurde nach
Kilometern auf die Autos verteilt; Heimlade-Werte am Auto blieben neben einer
Wallbox wirkungslos und wurden im Formular gar nicht angeboten. Was ein Gast oder
der Dienstwagen lud, stand damit als deine Ersparnis da.

**Was jetzt:** Die **Wallbox ist die Summe** aller Ladungen an ihr. Ein Auto mit
**eigener Messung** („Heim: PV", „Heim: Netz" oder das neue Feld **„Heim: gesamt"**,
auch 0) trägt diese — auch neben der Wallbox. **Der Rest der Wallbox** geht nach
Kilometern an die privaten Autos ohne eigene Messung; gibt es keines, zählt er nur
als Verbrauch (Gäste, Verluste). Ein **Dienstwagen** mit eigener Messung zählt
dienstlich und fehlt im Rest. Die drei Heim-Felder stehen jetzt an jedem E-Auto —
im Monatsabschluss, in den Datenquellen, in der CSV-Vorlage und über MQTT.

- Im **E-Auto-Hub** steht ein Monat, in dem ein Auto nur Rest der Wallbox bekommt,
  als eigene Zeile „aus Wallbox-Rest" — so ergibt die Tabelle die Kachel
  „Heimladung".
- Der **Wallbox-Hub** zeigt als „Heimladung" die ganze Messung der Wallbox (mit
  Gast und Dienstwagen); Ersparnis und Amortisation rechnen nur mit dem privaten
  Teil. Wer **mehrere Wallboxen** hat, sieht auf jeder Karte deren eigene Messung
  statt der Summe aller. Die Karte einer dienstlichen Wallbox sagt, warum dort
  keine private Ersparnis steht.
- Ein Auto, das geladen hat, aber **nicht gefahren** ist, trägt jetzt seine
  Stromkosten (Ersparnis negativ statt 0), und die **Ersparnis je Fahrzeug** in
  *Cockpit → Übersicht* rechnet mit der Netzladung jedes Autos aus seinen eigenen
  Monaten. An den **Community-Vergleich** geht nur noch die private Wallbox-Ladung.
- Der **Daten-Checker** warnt, wenn die Autos zusammen mehr geladen haben, als die
  Wallbox gemessen hat, und weist darauf hin, wenn an einem gefahrenen Dienstwagen
  die Heimladung fehlt, während die private Wallbox geladen hat.

**Was du tun musst:** Nichts. Laden nur deine eigenen Autos an der Wallbox und hat
keines eine eigene Messung, bleiben die Summen gleich; nur die Aufteilung auf die
Autos kann sich in Monaten ohne Kilometer verschieben. ⚠ **Laden
Gäste oder ein gemessener Dienstwagen an deiner Wallbox, sinkt deine Heimladung**
in Cockpit, CO₂-Bilanz, Jahresbericht, Aussichten und den HA-Anlagen-Sensoren, und
die Ersparnis gegenüber dem Verbrenner steigt; die Langzeitstatistik in Home
Assistant bekommt einen einmaligen Knick. **Alte Heimlade-Werte und -Zuordnungen am
Auto wirken wieder** (etwa eine Sensor-Zuordnung an „Ladung gesamt" aus der Zeit
vor April 2026, heute „Heim: gesamt") — prüf sie im Monatsabschluss, falls die
Zahlen am Auto nicht mehr stimmen. Lädt dein Dienstwagen nur beim Arbeitgeber,
trag an ihm 0 als Heimladung ein; dann schweigt der Hinweis.

→ [Daten-Checker §4.3.9](HANDBUCH_DATEN_CHECKER.md#439-heimladung-je-auto) · [Bedienung → Wallbox](HANDBUCH_BEDIENUNG.md#36-wallbox)

### Mit einem Ladezähler je Auto bekommt jeder Ladevorgang seine Stunden

**Betrifft dich das?** Nur, wenn an „Heim: gesamt" deines Autos ein Zähler liegt,
der am **Ende** eines Ladevorgangs um dessen ganze Menge springt — so verhält sich
etwa evccs Fahrzeug-Sensor „Ladevorgänge: Energie [Fzg.]" —, und die Wallbox einen
eigenen Zähler hat.

**Was jetzt:** eedc sucht zu jedem Sprung die Stunden der Wallbox, in denen genau
dieser Ladevorgang lief. Die **Menge** bleibt die des Autos; die Stunden liefern den
**PV-Anteil dieses Autos** und den **Monat**. Lädt ein Auto mittags und das andere
nachts, trennen sich ihre PV-Anteile. Ein Ladevorgang über den Monatswechsel zählt
anteilig in beiden Monaten, und der Daten-Checker meldet dort keinen Widerspruch
mehr. Im E-Auto-Hub steht je Monat „aus n Ladevorgängen" und, falls die Wallbox
einen nicht voll gezählt hat, wie viele.

**Was du tun musst:** Den Monat des Updates in der Reparatur-Werkbank neu
berechnen (*Einstellungen → Daten → Energieprofil-Pflege*, „Mehrere Tage neu
aggregieren", vom Monatsersten bis gestern). Die Zuordnung gilt nur für Monate, deren Tage alle mit dieser Version
berechnet sind — bis dahin rechnet der Monat wie bisher.

### Strom aus dem Hausakku zählt beim Laden als eigener Strom

**Betrifft dich das?** Ja, wenn du einen Speicher hast, zu Hause lädst und den
PV-Anteil der Ladung **nicht** selbst pflegst (etwa aus evcc).

**Was war:** eedc leitet den PV-Anteil deiner Heimladung aus den Stundenwerten ab.
Lud das Auto abends aus dem Hausakku, zählte diese Ladung als Netzstrom — an echten
evcc-Ladevorgängen lag eedc damit bei 76 % statt 93,5 %.

**Was jetzt:** Gespeicherter Sonnenstrom ist eigener Strom. Der PV-Anteil steigt
(an derselben Anlage auf 94,5 %), die Stromkosten der E-Mobilität sinken, die
Ersparnis gegenüber dem Verbrenner steigt. Im E-Auto-Hub steht unter dem PV-Anteil
neu **„davon aus dem Speicher"** — Speicherstrom ist kein Direktverbrauch und kostet
Wandlungsverluste. Ohne Speicherzähler gibt es diese Zeile nicht.

**Was du tun musst:** Nichts für neue Tage. ⚠ **In Home Assistant springen
`e_auto_pv_anteil_prozent` und die Ersparnis-Sensoren einmalig.** Tage, die vor dem
Update berechnet wurden, behalten ihren alten Anteil, bis du sie in der
Reparatur-Werkbank neu aggregierst.

### Lücken in der Home-Assistant-Statistik: eedc rechnet wie das Energie-Dashboard

**Betrifft dich das?** Ja, wenn du eedc mit Home Assistant betreibst. Fehlt dort
einmal eine Stunde (Neustart, Update, WLAN weg), betrifft es dich an genau diesen
Tagen — und der Monatswert betrifft dich jeden Monat.

**Was war:** Hat der Recorder eine Stunde nicht geschrieben, blieb sie in eedc leer,
und *Cockpit → Tag* zeigte bei Eigenverbrauch, Autarkie und Verbrauch „—", obwohl
die Tagessumme stimmte. Der Monatswert aus der HA-Statistik ließ außerdem die erste
Stunde jedes Monats aus.

**Was jetzt:** eedc legt je Stunde ab, was das HA-Energie-Dashboard für diese Stunde
zeigt. Die Energie einer fehlenden Stunde steht in der Stunde danach, und die ist in
der Stundentabelle und im Tagesverlauf beschriftet („enthält 3 Stunden").
Tageswerte, Monatswerte und HA stimmen überein; der Monatsabschluss-Vorschlag zählt
die erste Stunde des Monats wieder mit. Nur ein Zählersprung, den keine Anlage
erzeugen kann, wird weggelassen, und nur dann erscheint der Hinweis „Verfügbare
Energie". Der Eigenverbrauch wird nie negativ. Bei einem Balkonkraftwerk mit eigenen
Modul-Sensoren steht der Teil, den sein eigener Zähler über die Module hinaus
misst, jetzt auch im Tageswert des Geräts.

Neu im Daten-Checker: Tage, an denen mehr eingespeist als erzeugt und aus dem
Speicher entladen wurde („Einspeisung über Erzeugung"), und Tage, an denen ein
Zähler stundenlang stillstand und die Menge danach auf einmal nachlieferte
(„Nachtrag nach eingefrorenem Zähler") — sie zählt wie in HA mit und bleibt so
sichtbar.

**Was du tun musst:** ⚠ **Ältere Tage** behalten ihre alte Rechnung, bis du sie neu
aggregierst. Der Daten-Checker zeigt, wie viele es sind, und bietet dafür den Knopf
„Zeitraum neu aggregieren" an ([Daten-Checker §4.6](HANDBUCH_DATEN_CHECKER.md#46-energieprofil--zaehler-abdeckung)).
Liegt eine Lücke über Mitternacht, steht ihre Energie im Folgetag; wer einen solchen
Tag repariert, rechnet den Folgetag mit.

### Die Prognose liegt nicht mehr systematisch zu hoch

**Betrifft dich das?** Ja, wenn du die PV-Prognose nutzt — in der App oder über
`eedc_prognose_heute_kwh` in Home Assistant.

**Was war:** Die Korrektur verglich die Ernte mit ihrer **eigenen**, schon
korrigierten Vorhersage. Ein Regelkreis, der seine Ausgabe als Maßstab nimmt, bleibt
auf halbem Weg stehen: Wer 85 % der Rohprognose erntet, bekam Faktoren um 92 %, gut
8 % zu hoch, jeden Tag. Dazu zählte die Wechselrichter-Grenze als Prognosefehler,
und auf Anlagen mit mehr Modul- als Wechselrichterleistung ging sie zweimal ab,
solange das Stundenprofil noch zu wenige Tage hatte (die Prognose lag dann rund 12 %
zu niedrig). Anlagen, deren Cockpit selten geöffnet wird, bekamen nie
eine Stundenkorrektur, weil der Tagesschnappschuss dafür erst beim Seitenbesuch
entstand.

**Was jetzt:** eedc lernt gegen die **rohe** Wetterprognose, begrenzt auf das, was
der Wechselrichter abgeben kann. Der Tagesschnappschuss entsteht im Hintergrund nach
Mitternacht, ohne einen zusätzlichen Wetterabruf.

**Was du tun musst:** Nichts. Das neue Lernen wirkt über Nächte: eedc wandert Stufe
für Stufe auf das wahre Verhältnis, bis dahin behält jede Stunde ihren bisherigen
Faktor — hier springt nichts. ⚠ Auf Anlagen mit mehr Modul- als
Wechselrichterleistung, deren Stundenprofil noch nicht greift, hebt sich die bisher
rund 12 % zu niedrige Tagesprognose dagegen in einem Schritt, sobald etwa eine Woche
mit der neuen Lern-Basis gesammelt ist — in Home Assistant samt
`eedc_prognose_heute_kwh` und den Folgetag-Sensoren. An selten besuchten Anlagen übernimmt nach etwa einer
Woche die Stundenkorrektur, und `eedc_prognose_heute_kwh` folgt dann sichtbar dem
Tagesgang der Anlage.

→ [Handbuch Prognosen](HANDBUCH_PROGNOSEN.md)

### Jede Stunde trägt ihren eigenen Ladestand und Preis

**Betrifft dich das?** Ja, wenn du einen dynamischen Stromtarif (Tibber, aWATTar,
EPEX) oder einen Speicher mit Ladestands-Sensor hast.

**Was war:** In der Stundentabelle stehen die Energiemengen für die **vorangegangene**
Stunde, Ladestand und Preis aber für die **folgende**. Mehrere Rechnungen haben beides
ohne Umrechnung gepaart und so mit dem Preis bzw. Ladestand der Nachbarstunde
gerechnet.

**Was jetzt:** Tageskosten, Monats-Ø-Preis, Eigenverbrauchs-Ersparnis, Ladepreis des
Speichers und der Einspeiseerlös bei negativen Preisen nehmen den Preis ihrer eigenen
Stunde — typisch ein bis drei Prozent Unterschied je Tag; beim Festpreis ändert sich
nichts. Das Speicher-Potential sitzt eine Stunde weiter hinten, wo es hingehört, die
Spalte „SoC" in *Cockpit → Tag → Stundenwerte* zeigt den Ladestand ihrer Stunde, und
„Größerer Speicher?" misst Wirkungsgrad und nutzbare Kapazität genauer (an einem
echten Jahr stabil 72–74 % statt 82–88 %; die Empfehlung kann sich leicht
verschieben).

**Was du tun musst:** Nichts. ⚠ Bei dynamischem Tarif rücken in Home Assistant die
Finanz-Sensoren der Anlage (Ersparnis, Netto-Ertrag, ROI, Amortisation) und die
Speicherstrom-Preise um dieselbe Größenordnung nach. Für Tage, die vor dem 04.06.2026
berechnet wurden, gilt die alte Zuordnung weiter, bis du sie in der Reparatur-Werkbank neu aggregierst
(*Einstellungen → Daten → Energieprofil-Pflege*). Der gespeicherte Einspeiseerlös
eines Tages zieht erst beim Neuberechnen nach.

### „Speicher voll um" rechnet ab der zuletzt gemessenen Stunde

**Betrifft dich das?** Ja, wenn du in Home Assistant `eedc_speicher_voll_um`,
`eedc_speicher_voll_um_ts`, `eedc_speicher_leer_um_ts` oder
`eedc_speicher_reicht_bis_mitternacht` nutzt, etwa für eine Automation.

**Was war:** Die Simulation begann bei der laufenden Uhrzeit, ihr Startwert ist aber
der Ladestand zur Mitte der zuletzt gemessenen Stunde. Die erste halbe Stunde zählte
doppelt, und hinkte Home Assistant beim Verdichten hinterher, fehlten ganze Stunden —
an einem sonnigen Nachmittag der Unterschied zwischen „wird heute nicht mehr voll"
und „voll um 18:00".

**Was jetzt:** eedc startet bei der zuletzt gemessenen Stunde und rechnet die Lücke
bis jetzt mit. Die neuen Attribute `sim_start_stunde` und `sim_start_anteil` nennen
die Annahme.

**Was du tun musst:** ⚠ **Prüf Automationen, die an diesen Sensoren hängen.** Das
Format „HH:MM" bleibt, der Wert kann sich aber um bis zu eine halbe Stunde
verschieben, und „Speicher leer um" kann jetzt in der Vergangenheit liegen — dann ist
der Speicher nach dem Modell seit dieser Zeit leer.

→ [Sensor-Referenz §11](?doc=sensor-referenz)

### Nach einem Speichertausch zählt überall nur der Speicher, der heute läuft

**Betrifft dich das?** Nur, wenn du ein Gerät (meist den Speicher) getauscht und das
alte, wie empfohlen, mit Stilllegungsdatum stehen gelassen hast.

**Was jetzt:** Der **Import-Wizard** bietet keine ausgebauten Geräte mehr an und teilt
die importierten Mengen nicht mehr mit ihnen. **„Aus Home Assistant übernehmen"**
legt die Batterie-Sensoren an den laufenden Speicher. Die **PVGIS-Prognose** kappt
wieder an der Wechselrichter-Grenze, wenn der DC-Speicher ausgebaut ist. Im
**Speicher-Hub** gibt es eine Zahl für „leer" statt zwei, die Ladestands-Liste des
Sizing-Reglers nennt nur laufende Geräte, und das Attribut `je_speicher` des
HA-Sensors `eedc_speicher_soc_prozent` ebenso.

Dazu, auch ohne Tausch: Der **Daten-Checker** warnt je Gerät, wenn zu einer
Batterie-Ladung die Entladung fehlt — bisher nur auf dem alten anlagenweiten
Erfassungsweg. Der Wirkungsgrad-Sensor sagt in diesem Fall im Attribut
`wirkungsgrad_messung` jetzt `keine-entladung` statt `zu-wenig-monate`.

**Was du tun musst:** Hast du nach einem Tausch schon einmal importiert und den
vorgeschlagenen Anteil übernommen, sieh dir die importierten Monate am **alten** Gerät
an — dort kann ein Teil der Werte liegen. Meldet der Daten-Checker eine fehlende
Entladung, trag sie am genannten Gerät nach; `0` ist ein Wert.

### Eine Vorzeichen-Umkehr aus Version 3 lässt sich wieder abschalten

**Betrifft dich das?** Nur, wenn du vor Version 4 ein Vorzeichen umgekehrt hast (etwa
an der Speicher-Leistung) oder ein älteres Backup eingespielt hast.

**Was war:** Der Knopf „Vorzeichen umkehren" (⇅) in *Einstellungen → Datenquellen*
ließ sich grau schalten, und der Wert blieb trotzdem umgedreht — in der Live-Ansicht
stand eine Ladung als Entladung da, und der Hausverbrauch zeigte PV plus
Batterieladung.

**Was jetzt:** Der Knopf zeigt, was tatsächlich wirkt, und das Ausschalten hebt die
Umkehr ganz auf. Die kWh-Zähler waren nie betroffen.

**Was du tun musst:** Sieh dir nach dem Update die Datenquellen an: Leuchtet der Knopf
an einem Feld, an dem du keine Umkehr willst, schalte ihn aus.

### Außerdem

- **Das Aktivitätsprotokoll nennt wieder jede Datenquellen-Zuordnung** und dazu
  Anlegen, Löschen und wesentliche Änderungen einer Komponente. Wer eine Komponente
  entfernt, entfernt jetzt auch ihre Zuordnungen und MQTT-Gateway-Einträge — die
  nächste neu angelegte Komponente erbt keine Reste mehr.
- **Rechenwege in deutscher Schreibweise** — im T-Konto und im Attribut
  `berechnung` der HA-Sensoren („1.387,50" statt „1387.50"). Die Sensorwerte ändern
  sich nicht. **Was du tun musst:** Wer diesen Text in einer HA-Vorlage auswertet,
  stellt auf Komma und Tausenderpunkt um.

Alle Einzelheiten stehen im [CHANGELOG](https://github.com/supernova1963/eedc-homeassistant/blob/main/CHANGELOG.md).

---

## v4.0.50 — 22. September 2026

**Dein HA-Dashboard bekommt die Zahlen, mit denen sich etwas entscheiden lässt**

**Betrifft dich das?** Ja, wenn du den MQTT-Export nutzt und in Home Assistant
automatisieren willst — Wallbox, Wärmepumpe, Speicher, Pool, Trockner.

**Was war:** eedc hat nach Home Assistant exportiert, **was ist** — Mengen, Geld,
Quoten, Prognosen, Börsenpreise. Für eine Automation fehlte der zweite Schritt:
*Was gilt gerade?* und *Wann lohnt es sich?* Den Überschuss je Stunde, das
günstigste Zwei-Stunden-Fenster, den Ladestand als Zahl — all das gab es in eedc,
aber es verließ die App nicht.

**Was jetzt:** Eine neue Gruppe **„Steuerungshilfen"** in der Sensorliste. Darin
unter anderem:

- **Überschuss** — als Tageszahl, als Wert der letzten vollen Stunde und als
  **Prognose je Stunde für heute**, samt der zusammenhängenden Blöcke („ab 10:00
  für 5 Stunden, mindestens 2,1 kW"). Das ist die Zahl, die eine Wallbox oder
  eine Wärmepumpe von sich aus nicht bilden kann: Sie kennen ihr eigenes Gerät,
  aber nicht den Verbrauchsgang deines Hauses mit Wärmepumpen-Korrektur.
- **Bestes Fenster ab** — wann eine verschiebbare Last am günstigsten läuft, in
  vier Dauern (1, 2, 3 und 4 Stunden) und mit den Kosten je Kilowattstunde für
  jede Stunde des Tages. ⭐ In einer Stunde mit Überschuss kostet die zusätzliche
  Kilowattstunde **nichts** — deshalb liegt das Fenster mittags oft vor dem
  billigen Börsenpreis in der Nacht.
- **Schalter statt Zahlen** für das, was ohnehin nur zwei Zustände hat:
  *Überschuss verfügbar*, *Günstige Stunde*, *Speicher voll*, *Warmwasserbetrieb*.
  ⭐ **Fehlt einem Schalter die Grundlage, wird er in Home Assistant *nicht
  verfügbar*** — er bleibt nicht auf seinem letzten Stand stehen. Fällt etwa der
  Preisabruf aus, zeigt *Günstige Stunde* nicht weiter „an", sondern gar nichts;
  eine Automation, die auf „an" prüft, löst dann nicht mehr aus. Bei einem
  gewöhnlichen Zahlen-Sensor bleibt es wie bisher bei „unbekannt".
- **Fenster je Gerät** — Warmwasser, Heizen und Vorkühlen der Wärmepumpe, dazu
  Monatsverbrauch und bestes Fenster für Pool, Sauna, Trockner oder einen
  Heizstab mit eigenem Zähler. Für solche Geräte gab es bisher **gar keinen**
  Energiewert in Home Assistant.
- **Prognose-Abweichung auffällig** — eine Ampel, die anspringt, wenn der Tag
  deutlich stärker von der Prognose abweicht als sonst. Die Schwelle hängt an
  **deiner** Anlage (dem mittleren Fehler der letzten 30 Tage), nicht an einem
  festen Prozentwert.

⚠ **Es bleiben Vorschläge.** eedc schaltet nichts und ruft nichts auf — es nennt
ein Fenster und einen Betrag. Was daraus folgt, entscheidest du in deiner
Automation. **Drei fertige Beispiele zum Kopieren** stehen in der Sensor-Referenz
(§11, am Ende): Speicher schonen, solange Netzstrom billiger ist als Speicherstrom ·
aus dem Netz laden, wenn die Kilowattstunde unter deiner Grenze bleibt · einen
Heizstab in die Abregelung legen. Dort steht auch, wie Home Assistant die
Entity-IDs der eedc-Sensoren bildet — sie tragen deinen Anlagennamen.

**Die 28 neuen Sensoren — damit du vor dem Update weißt, was kommt.** ⭐ **Wenn
du eedc schon benutzt, kommen sie *nicht* von allein nach Home Assistant.** Sie
starten bei einer bestehenden Installation **abgewählt**: du findest sie unter
*Einstellungen → Integration → MQTT-Export* in der Sensorliste mit der Markierung
**„Neu"**, dazu einen Kasten über der Liste und einen Knopf **„Alle neuen
anwählen"** — und hakst an, was du haben willst. Es geht dabei nichts verloren,
denn sie waren nie in Home Assistant. Bei einer **Neu**installation ist wie bisher
alles an. Je Anlage entstehen 22 Entitäten, dazu 4 je Wärmepumpe und 2 je
Sonstiges-Verbraucher.

Der Grund für diesen Unterschied: In Home Assistant lässt sich eine einmal
angelegte Entität nicht dauerhaft loswerden — der Registry-Eintrag bleibt, und bei
der nächsten Auto-Discovery ist sie wieder da. Mit v4.0.27 kamen 21 Sensoren auf
einen Schlag; das soll dir nicht noch einmal ungefragt passieren. Was du **schon
hast**, behältst du: ein Update wählt nie etwas ab, das bei dir schon läuft.

⚠ **Nicht jeder entsteht bei jedem.** Ein Sensor, dessen Grundlage fehlt, wird
in eedc nicht erfunden — er fehlt dann. Ohne hinterlegten Tarif gibt es keine
Preise, ohne Speicher keine Speicherkosten, ohne gepflegte Wechselrichter-Grenze
keine Abregelung. Die Spalte „Entsteht nur mit" sagt es je Zeile.

| Key | Name | Typ | Ebene |
|---|---|---|---|
| `eedc_ueberschuss_heute_kwh` | Überschuss heute | sensor | je Anlage |
| `eedc_ueberschuss_jetzt_kw` | Überschuss letzte Stunde | sensor | je Anlage |
| `eedc_ueberschuss_verfuegbar` | Überschuss verfügbar | binary_sensor | je Anlage |
| `eedc_guenstige_stunde` | Günstige Stunde | binary_sensor | je Anlage |
| `eedc_speicher_voll` | Speicher voll | binary_sensor | je Anlage |
| `eedc_speicher_voll_um_ts` | Speicher voll um (Zeitstempel) | sensor | je Anlage |
| `eedc_speicher_soc_prozent` | Ladestand | sensor | je Anlage |
| `eedc_netzbezug_spitze_heute_kw` | Netzbezugs-Spitze heute | sensor | je Anlage |
| `eedc_ueberschuss_prognose_heute_kwh` | Überschuss-Prognose heute | sensor | je Anlage |
| `eedc_arbitrage_vorschlag_kwh` | Arbitrage-Vorschlag | sensor | je Anlage |
| `eedc_bestes_fenster_ab` | Bestes Fenster ab | sensor | je Anlage |
| `eedc_prognose_abweichung_heute_prozent` | Prognose-Abweichung heute | sensor | je Anlage |
| `eedc_prognose_auffaellig` | Prognose-Abweichung auffällig | binary_sensor | je Anlage |
| `wp_warmwasserbetrieb` | Warmwasserbetrieb | binary_sensor | je Wärmepumpe |
| `wp_warmwasser_fenster_ab` | Warmwasser-Fenster ab | sensor | je Wärmepumpe |
| `wp_heizfenster_stunden` | Günstige Heizstunden heute | sensor | je Wärmepumpe |
| `wp_kuehlfenster_ab` | Kühlfenster ab | sensor | je Wärmepumpe |
| `sonstiges_verbrauch_monat_kwh` | Verbrauch (Monat) | sensor | je Sonstiges-Verbraucher |
| `sonstiges_fenster_ab` | Bestes Fenster ab | sensor | je Sonstiges-Verbraucher |

**Dazu neun Sensoren rund um Preise und Speicher** — sie beantworten die Frage,
die hinter jeder Verschiebe-Automation steht: *was kostet mich diese Stunde,
und was spare ich?*

| Key | Name | Typ | Entsteht nur mit |
|---|---|---|---|
| `eedc_bezugspreis_jetzt_cent` | Bezugspreis jetzt | sensor | hinterlegtem Stromtarif |
| `eedc_einspeiseverguetung_cent` | Einspeisevergütung | sensor | hinterlegtem Stromtarif |
| `eedc_eigenverbrauch_wert_cent` | Eigenverbrauch wert | sensor | vollständigem Bezugspreis **und** Vergütung |
| `eedc_speicher_strom_kosten_cent` | Speicherstrom kostet | sensor | Speicher **und** belastbarem Wirkungsgrad |
| `eedc_speicher_netzladen_kosten_cent` | Netzladen kostet | sensor | zusätzlich „lädt aus dem Netz" |
| `eedc_speicher_leer_um_ts` | Speicher leer um | sensor | Ladestand-Sensor; nur wenn er wirklich leer läuft |
| `eedc_speicher_reicht_bis_mitternacht` | Speicher reicht bis Mitternacht | binary_sensor | Ladestand-Sensor |
| `eedc_abregelung_heute_kwh` | Abregelung heute | sensor | gepflegter Wechselrichter-Grenze |
| `eedc_einspeisung_unerwuenscht` | Einspeisung unerwünscht | binary_sensor | Börsenpreisen (Koordinaten gepflegt) |

⭐ **Der Preis ist deiner, nicht der der Börse.** Wer einen Festpreis zahlt,
sah bisher in den Fenster-Sensoren den Börsenpreis — eine Zahl, die auf seiner
Rechnung nie auftaucht. Jetzt steht dort der Arbeitspreis seines Tarifs, und die
Fenster sagen damit erstmals, was eine verschobene Waschmaschine wirklich
kostet. Bei einem **dynamischen** Tarif rechnet eedc `(1 + USt) × Börsenpreis +
Aufschlag` — und **leitet den Aufschlag selbst ab**, aus deiner letzten
Abrechnung oder aus den gemessenen Stunden deines Preis-Sensors. Du musst dafür
nichts eintragen; jeder Sensor sagt im Attribut, woher seine Zahl stammt.

⚠ **Zwei Dinge ändern sich an Sensoren, die es schon gab.** Beides betrifft nur
diese Vorab-Version, nicht ein veröffentlichtes Release:

* **Die Fenster-Sensoren rechnen mit dem Tarifpreis statt mit der Börse.** Für
  einen Festpreis-Haushalt heißt das: es gibt keine „billigste Stunde" mehr —
  jede kostet gleich viel, und einen Unterschied macht nur noch der Überschuss.
  Das Fenster liegt dann dort, wo die Sonne scheint, und nicht mehr nachts.
* **Stundenangaben sind um eine Stunde korrigiert.** eedc rechnet in
  Stunden-Intervallen; die Angabe „14:00" bei einem Überschuss-Lauf meinte
  bisher mal den Beginn, mal das Ende. Jetzt sagt jedes Attribut, was es meint
  (`stunde_von`/`stunde_bis` statt `stunde`), und die Zeiten sitzen auf der
  richtigen Stunde. **Wer eine Automation auf die alten Zeiten gebaut hat,
  verschiebt sie um eine Stunde.**

**Der REST-Weg bekommt die Attribute mit.** Wer die Sensoren statt über MQTT per
`rest`-Plattform einbindet (das YAML-Snippet unter *Einstellungen → Integration*),
sah bis hierher nur den nackten Wert und den Hinweis-Satz — Stundenreihen, Fenster
und Quellenangaben endeten an der REST-Grenze. Jetzt liefert die Export-Adresse je
Sensor das Feld `attribute` mit demselben Inhalt wie über MQTT; das bisherige Feld
`hinweis` bleibt daneben stehen, bestehende Einbindungen laufen unverändert weiter.

**Und aufgeräumt:** Wer eedc vor März 2026 installiert hat, hat in Home Assistant
noch Entitäten `number.eedc_…_start` stehen — sie stammen aus einer alten
Erfassungsweise und zeigen seither „unbekannt". **„Sensoren entfernen" nimmt sie
jetzt mit zurück.** Entitäten anderer Integrationen bleiben unberührt. Was liegen
bleibt, sind die Monatsabschluss-Nachrichten auf dem Broker — sie sind keine
Sensoren, und ein Abschluss wiederholt sich nicht.

→ [Sensor-Referenz §11](?doc=sensor-referenz) · [Einstellungen → Integration → MQTT-Export](?doc=einstellungen)

### „Größerer Speicher?" und „Speicher-Potential" rechnen nur noch mit dem Speicher, der heute bei dir steht

**Betrifft dich das?** Nur, wenn du einen Speicher gegen einen anderen getauscht und das alte
Gerät — wie empfohlen — mit **Stilllegungsdatum** stehen gelassen hast. Bei einem einzigen
Speicher ändert sich nichts.

**Was war:** Beide Planungs-Sichten unter *Komponenten → Speicher* nahmen als Ausgangsbasis
**alle** Speicher deiner Anlage, auch die stillgelegten. Ein Anwender sah so 15,3 kWh statt seiner
10,24 kWh — die Differenz war sein abgelöstes Gerät. Und weil eedc beim Wirkungsgrad den
**schlechtesten** Wert aller Speicher nimmt, drückte das alte Gerät auch die Rechnung dauerhaft
nach unten. Die Empfehlung ging damit von mehr und schlechterem Speicher aus, als da ist, und
riet eher zu wenig Zubau.

**Was jetzt:** Kapazität, Wirkungsgrad und die Schwelle „Speicher leer" kommen aus den Geräten,
die **heute** laufen. Ein stillgelegtes oder deaktiviertes Gerät bleibt in deiner Historie —
die Vergangenheit rechnet weiter mit dem Speicher, der damals dastand —, aber es zählt nicht
mehr zur Basis der Frage „lohnt sich ein größerer?".

**Was du tun musst:** Nichts. Deine Erfassung als zweites Gerät mit Stilllegungsdatum war und
bleibt der richtige Weg. Danke an **Radiocarbonat** für die Meldung mit den Zahlen, die den
Fehler auf den Punkt gebracht haben.

### Eine einzelne eedc-Anzeige im Home-Assistant-Dashboard

**Betrifft dich das?** Ja, wenn du ein HA-Dashboard oder ein Wandtablet pflegst und dort
eine bestimmte eedc-Anzeige sehen willst — den Energiefluss, die Preiskurve, die
Energie-Bilanz des Monats.

**Was war:** eedc ließ sich nur als Ganzes verlinken. Wer eine einzelne Anzeige in sein
Dashboard holen wollte, landete bei der vollen Oberfläche samt Navigation — auf einer
Dashboard-Karte kaum lesbar. Fesa2702 beschrieb es im Forum für sein Wandtablet,
OB73-gif fragte nach „kopierbaren Blöcken".

**Was jetzt:** Jede Anzeige mit dem ⤢-Symbol hat eine **eigene Adresse**. Im Fokus steht
oben ein Knopf **„Link / Einbetten"**: Er zeigt sie an, kopiert sie auf Klick und erklärt
in drei Zeilen den Weg in Home Assistant (*Dashboard bearbeiten → Karte hinzufügen →
Webseite*). Du musst also **nie** eine Adresse von Hand bauen.

Die Karte zeigt dann nur diese eine Anzeige — ohne Navigation, ohne „Zurück", ohne
Theme-Umschalter; das **Theme folgt dem Gerät**, damit sie zum Dashboard passt. Bedienbar
bleibt, was zur Anzeige gehört: der Umschalter **Chart ⇄ Tabelle** und die
**Zeitraum-Auswahl** der Bilanzen. `&ansicht=tabelle` startet gleich in der Tabelle,
`?jahr=2025&monat=3` hält einen festen Monat.

⭐ **Wenn etwas nicht passt, sagt es die Karte.** Zeigt die Adresse auf eine Anzeige, die
es in dieser Sicht nicht (mehr) gibt, die geparkt ist oder für diesen Zeitraum keine Daten
hat, steht genau das im Bild — statt kommentarlos etwas anderes.

**Was du tun musst:** Nichts. Wer eine Anzeige einbetten will, schneidet sie vorher in
eedc zu (Geparktes bleibt geparkt, und **in** der Karte lässt sich nichts zurückholen) und
kopiert dann den Link. Die Schritt-für-Schritt-Anleitung steht im Handbuch unter
*[Bedienung §1.5](HANDBUCH_BEDIENUNG.md#15-eine-eedc-anzeige-im-home-assistant-dashboard)*.

---

## v4.0.49 — 21. September 2026

**Ein Balkonkraftwerk mit zugeordneten Modulen zählt seine Erzeugung einmal**

**Betrifft dich das?** Ja, wenn du die Module deines Balkonkraftwerks als eigene
Komponenten angelegt und dem Balkonkraftwerk zugeordnet hast — der Weg, den wir
für zwei Ausrichtungen empfehlen — und wenn die Module eigene Sensoren tragen.

**Was war:** Dieselbe Energie erschien zweimal: im Energiefluss stand etwa
„Solarleistung 167 W" für 84 gemessene Watt, der Hausverbrauch war um denselben
Betrag zu hoch, die Auslastung verdoppelt und die Autarkie zu gut. Betroffen waren
die Live-Ansicht, „Heute PV", das Verbrauchsprofil, der Tagesverlauf und die
gespeicherten Stunden- und Tageswerte, mit ihnen der laufende Monat. Der
Daten-Checker warnte außerdem vor Lücken, die das Balkonkraftwerk längst schloss,
und die Warnung ließ sich nicht abstellen.

**Was jetzt:** Das Balkonkraftwerk ist Träger wie ein Wechselrichter: Die Module
tragen die Erzeugung, das Gerät trägt nur, was ihnen fehlt. Messen alle Module
selbst, zählt es nicht mehr mit; misst nur eines, trägt es die Differenz; misst
keines, bleibt es wie bisher die einzige Quelle. Für den Normalfall — nur der
Wechselrichter ist zugeordnet — ändert sich keine Zahl. Der Daten-Checker meldet
einen solchen Monat als „über kWp-Anteil geschätzt" statt als Lücke, und die
Zuordnungs-Fläche sagt am Balkonkraftwerk, welche Wirkung seine Sensoren noch
haben, sobald Module eigene tragen. ⚠ **Bereits gespeicherte Tage ändern sich
nicht rückwirkend** — ein Zeitraum lässt sich unter *Einstellungen →
Datenverwaltung* neu aggregieren. **Was du tun musst:** nichts; wer den
Reparatur-Tipp aus dem Forum befolgt hat (Zuordnung des Geräts auf „keine"), darf
sie so lassen oder zurücksetzen — beides zählt jetzt einmal.

> ⚠ **Nachträglich richtiggestellt (September 2026):** „Messen alle Module selbst, zählt es nicht mehr mit“ gilt so nicht mehr. Seit eedc Zählerlücken wie Home Assistant rechnet, trägt ein Balkonkraftwerk mit eigenem Zähler auch dann den Teil, den dieser Zähler über die Module hinaus misst — je Stunde gerechnet und nie negativ; im Tageswert des Geräts steht damit dieser Rest statt 0. Doppelt gezählt wird weiterhin nichts. Bei gut übereinstimmenden Zählern liegt der Rest nahe 0, deshalb fiel der Unterschied nicht auf.

---

**Ein Tages-Lauf ohne Messwerte legt keine leeren Tage mehr an**

**Betrifft dich das?** Ja, wenn du eedc ohne Home Assistant betreibst und deine
Zählerstände über MQTT hereinkommen, ohne dass eine Leistungs-Zuordnung besteht.

**Was war:** Die Frage „gibt es für diesen Tag Zählerstände?" wurde in Wahrheit als
„gab es nach dem Vortag irgendwann welche" beantwortet. Damit galt jeder Tag bis zum
letzten Zählerstand als versorgt, auch Monate vor der Einrichtung. Der
Monatsabschluss, „Mehrere Tage neu aggregieren" und der nächtliche Lauf an einem
Ausfalltag legten für solche Tage 24 leere Stunden an, die danach als aggregiert
zählten; eine schon gefüllte Tageszeile aus der Home-Assistant-Statistik wurde
dabei durch die leere ersetzt.

**Was jetzt:** Nur der Tag selbst zählt (mit dem Vortag für den Anfangsstand). Ohne
eigenen Zählerstand läuft nichts, gefüllte Tage bleiben, und die Tagessicht nennt
den ehrlichen Grund statt einen Knopf anzubieten, der nichts holen kann. **Was du
tun musst:** nichts. Leere Tage, die schon angelegt wurden, bleiben leer; wer sie
loswerden will, aggregiert den Zeitraum unter *Einstellungen → Datenverwaltung*
neu — die leeren Zeilen verschwinden dann, weil der Lauf sie nicht mehr schreibt.

---

## v4.0.48 — 19. September 2026

**Balkonkraftwerk: Das Formular zeigt die Wechselrichter-Leistung wieder, und der Daten-Checker verlangt keine PV-Module mehr**

**Betrifft dich das?** Ja, wenn du ein Balkonkraftwerk als Komponente führst
oder einen Verbrauchszähler (Gas, Wasser, Heizöl) unter „Sonstiges" angelegt hast.

**Was war:** Die Wechselrichter-Leistung des Balkonkraftwerks war gespeichert
und wirkte in der Prognose, aber das Bearbeiten-Formular zeigte das Feld beim
erneuten Öffnen leer. Bei einem Verbrauchszähler standen beim Öffnen immer
„Gas" und „m³", egal was du gewählt hattest. Und der Daten-Checker meldete
bei einem Balkonkraftwerk ohne PV-Module, PVGIS-Prognose und String-Vergleich
seien nicht verfügbar. Das stimmte seit v4.0.9 nicht mehr.

**Was jetzt:** Beide Formulare zeigen die gespeicherten Werte. Die Meldung des
Daten-Checkers ist weg: Ein Balkonkraftwerk trägt Nennleistung, Ausrichtung
und Neigung selbst und bekommt sein eigenes Soll. Wann du die Module eines
Balkonkraftwerks trotzdem einzeln erfassen solltest, sagt das Handbuch unter
*Einstellungen → 3.5*: immer dann, wenn dein Wechselrichter die Strings
getrennt liefert. Dann vergleicht eedc jeden String mit seinem eigenen Soll.
**Du musst nichts tun.**

---

**Ost-West-Anlagen: Die Wetterprognose rechnet jetzt wie PVGIS mit zwei halben Anlagen**

**Betrifft dich das?** Ja, wenn eine deiner PV-Komponenten oder dein Balkonkraftwerk die
Ausrichtung „Ost-West (gemischt)" trägt, oder wenn du dein Balkonkraftwerk im
Einrichtungsassistenten angelegt hast.

**Was war:** Die PVGIS-Prognose rechnete Ost-West richtig als eine halbe Anlage nach Ost und
eine nach West. Die Wetterprognose dagegen — Live, 14 Tage, die Prognosesensoren in Home
Assistant — kannte den Wert nicht und rechnete Süd: eine Mittagsspitze, die deine Anlage
nicht hat, und eine zu hohe Tagessumme. Ein Balkonkraftwerk aus dem Einrichtungsassistenten
wurde in der PVGIS-Prognose ebenfalls als Süd gerechnet, weil seine Ausrichtung an einer
Stelle lag, die die Prognose nicht las.

**Was jetzt:** Beide Prognosen rechnen Ost-West als zwei halbe Anlagen mit derselben Neigung,
und das Balkonkraftwerk aus dem Assistenten mit seiner gepflegten Ausrichtung. ⚠ **Die
Prognosesensoren einer Ost-West-Anlage sinken nach dem Update einmalig** — auf das Niveau,
das die Anlage wirklich liefert. Bei fester Ausrichtung ändert sich keine Zahl. **Du musst
nichts tun.**

---

**Die Amortisationskurve zeigt gewachsene Anlagen als Treppe**

**Betrifft dich das?** Ja, wenn du deine Anlage über mehrere Jahre erweitert
hast — PV zuerst, später Speicher, Wärmepumpe oder Wallbox — und in
*Auswertungen → ROI* die Break-Even-Kurve liest.

**Was war:** Die Kurve nahm deinen gesamten Kapitaleinsatz ab der frühesten
Anschaffung und rechnete die heutige Jahres-Einsparung von dort an durch. Sie
zählte also Geld, das du damals noch nicht ausgegeben hattest, und Einsparung
von Komponenten, die es damals noch nicht gab. Der Satz darunter nannte das
Jahr deshalb „eher optimistisch".

**Was jetzt:** Jede Komponente zählt ihre Kosten und ihre Einsparung erst ab
ihrem eigenen Anschaffungsjahr. Die Investitionslinie steigt bei jeder
Anschaffung eine Stufe; eine Reparatur hebt sie im Jahr der Buchung, eine
Förderung senkt sie dort. Das Break-Even-Jahr in der Kachel „Amortisation" ist
der Schnittpunkt dieser Treppe — bei einer gewachsenen Anlage später als bisher,
und zwar das richtige Jahr. ⛔ **Die Dauer in Jahren daneben ändert sich nicht**,
ebenso wenig HA-Sensoren, PDF-Berichte und die Aussichten. Wer alles auf einmal
gebaut hat, sieht dieselbe Kurve wie zuvor.

---

**Monatsdaten speichern und Importe dauern nicht mehr 30 Sekunden**

**Betrifft dich das?** Ja, wenn du Monate unter *Einstellungen → Monatsdaten*
speicherst oder den Portal-, Cloud- oder Custom-Import nutzt.

**Was war:** Beim Speichern eines Monats (seit 4.0.47) und bei jedem dieser
Importe wartete eedc 30 Sekunden auf die Antwort, und der Eintrag im
Aktivitätsprotokoll fehlte danach. Das Protokoll öffnete für seinen Eintrag eine
zweite Datenbankverbindung, während die erste noch schrieb — und SQLite lässt
nur einen Schreiber zu.

**Was jetzt:** Das Protokoll schreibt in derselben Verbindung wie die Aktion.
Speichern und Import antworten sofort, der Protokolleintrag ist da. **Du musst
nichts tun.**

---

**Community: Ein unplausibler Monat sperrt nicht mehr den ganzen Datensatz**

**Betrifft dich das?** Ja, wenn du deine Anlage mit der Community teilst und
ein Monat einen spezifischen Ertrag über 180 kWh/kWp trägt — etwa durch einen
Zähler-Rücksprung, eine falsche Nennleistung oder ein Balkonkraftwerk im
Hochsommer.

**Was war:** Der Community-Server wies den gesamten Datensatz ab, sobald ein
einziger Monat unplausibel war. Beim automatischen Teilen sah niemand etwas
davon, beim Knopf nur „Unrealistischer Ertrag". Eine Installation verlor so
wochenlang täglich ihren ganzen Vergleichsdatensatz.

**Was jetzt:** Der Server überspringt den Monat, nimmt die übrigen an und nennt
den Grund. Der Teilen-Block zeigt den Hinweis nach „Jetzt übertragen", das
Aktivitätsprotokoll führt ihn mit. Prüfe dann den genannten Monat unter
*Einstellungen → Monatsdaten*. Der 180er-Maßstab selbst ist unverändert.

---

**Statistik-Import und „Aus HA laden" kennen den PV-Gesamtzähler der Anlage**

**Betrifft dich das?** Ja, wenn du in Home Assistant nur einen gemeinsamen
PV-Zähler hast und mehrere Modulgruppen führst — und wenn du unter
*Einstellungen → Monatsdaten* den Knopf „Aus HA laden" nutzt.

**Was war:** Der Statistik-Import zeigte den PV-Gesamtzähler in der Vorschau,
verglich aber nur Einspeisung und Netzbezug und schrieb den Zähler beim Import
nirgendwohin. Die Monate galten als vollständig, hatten aber keine PV, und der
Daten-Checker riet zu genau diesem Import. Der Vergleichsdialog hinter „Aus HA
laden" zeigte für Einspeisung und Netzbezug seit März nur Striche, und das
Formular dahinter blieb leer. Gemeldet von Frank85.

**Was jetzt:** Ein Monat ohne PV ist im Import ein Import, und der Zähler wird
wie im Monatsabschluss nach kWp auf die aktiven Module verteilt, als Zerlegung
gekennzeichnet; Module mit eigenem Sensor behalten ihren Messwert. Der Dialog
zeigt jedes zugeordnete Zählerfeld samt PV-Gesamtzähler und belegt das Formular
mit Einspeisung und Netzbezug vor. *(Korrigiert: Hier stand, auch der PV-Gesamtzähler
werde vorbelegt — das kam erst nach 4.1.1, siehe dort „Aus HA laden" übernimmt den
PV-Gesamtzähler.)* **Wer betroffen ist:** einmal die Vorschau des Statistik-Imports
öffnen — die Monate ohne PV stehen dann auf „importieren".

---

**Zwei Wartezeiten weniger: HA-Export-Sensoren und eben gespeicherte Komponenten**

**Betrifft dich das?** Ja, wenn Home Assistant die eedc-Sensoren per REST
abfragt, oder wenn du im Einrichtungsassistenten Komponenten anlegst.

**Was war:** Bei kaltem Prognose-Cache wartete die Sensor-Abfrage bis zu
30 Sekunden auf eine zufällige Pause vor dem Wetterabruf; Home Assistant brach
nach 10 Sekunden ab und zeigte die Sensoren einmal je Stunde als nicht
verfügbar. Und eine eben angelegte Komponente war für einen sofort folgenden
Aufruf in 0,4 % der Fälle noch nicht da, weil der Datenbank-Commit erst nach
dem Senden der Antwort lief.

**Was jetzt:** Die Export-Sichten und der Publish-Knopf überspringen die Pause,
nur der zeitgesteuerte Publish-Job behält sie als Lastverteilung. Jede
Schreibroute committet, bevor die Antwort den Browser erreicht. **Du musst
nichts tun.**

---

## v4.0.47 — 18. September 2026

**Nach dem Monatsabschluss läuft wieder alles nach — und was liegen blieb, wird nachgesendet**

**Betrifft dich das?** Ja, wenn du Monate über das Monatsformular abschließt und
deine Anlage mit der **Community** teilst, die Monatswerte per **MQTT** an Home
Assistant weitergibst oder das **Energieprofil** nutzt.

**Was war:** Seit dem Oberflächen-Umbau im Juli speicherte das Formular deine
Werte — aber die drei Schritte danach blieben aus, ohne Meldung: kein
automatisches Teilen, keine MQTT-Monatswerte, kein Nachfüllen der Tages- und
Stundenwerte des abgeschlossenen Monats aus der Home-Assistant-Statistik. Deine
Anlage stand auf „teilen", der Community-Server kannte sie trotzdem nur bis zum
letzten Monat vor dem Umbau.

**Was jetzt:** Alle drei laufen bei jedem Speichern. ⭐ **Wer automatisch teilt,
muss nichts tun:** eedc sendet nach dem Update einmal alle seit Juli
liegengebliebenen Monate von selbst nach. Wer nicht automatisch teilt, findet
unter *Community* einen Hinweis mit Knopf. ⛔ Ohne aktives Teilen passiert
nichts — eedc nimmt keinen neuen Kontakt nach außen auf.

---

**„Tag neu aggregieren" nennt jetzt den richtigen Zähler**

**Betrifft dich das?** Ja, wenn deine PV-Erzeugung über **einen** Gesamtzähler
für alle Module zugeordnet ist — seit v4.0.39.

**Was war:** Die Rückmeldung sagte „ohne Wert blieb: pv", obwohl der PV-Wert
geschrieben war und im Cockpit stand. Wer sich darauf verließ, suchte einen
Fehler, den es nicht gab. Im Tag-Status stand bei manchen Anlagen „HA hat
nichts", obwohl Home Assistant Werte hatte.

**Was jetzt:** „3 von 3 Komponenten neu geschrieben", und der Zähler heißt wie
in der Zuordnung: „PV gesamt" mit seinen kWh. ⛔ **An deinen Tageswerten ändert
sich nichts** — sie waren richtig.

---

**Community-Vergleich: Teiljahre werden hochgerechnet, und jede Kachel sagt, mit wie vielen Anlagen sie vergleicht**

**Betrifft dich das?** Ja, wenn du deine Anlage mit der Community teilst.

**Was war:** Drei Dinge. **(1)** Eine Anlage mit weniger als zwölf Monaten bekam
Platz 1 ohne Vergleichswert — oder gar keinen Jahreswert, mit dem Hinweis
„fehlen noch abgeschlossene Monate". **(2)** Bei E-Auto, Wallbox,
Balkonkraftwerk und Wärmepumpe rechnete der Community-Durchschnitt über alle
Jahre samt laufendem Monat, dein eigener Wert über die letzten zwölf
abgeschlossenen — zwei Zahlen, die nicht dasselbe maßen, in einer Kachel.
**(3)** Im Monatsvergleich stand ohne Community-Monatsmittel ein Zwölftel des
Jahreswerts: Die Farbe des Balkens zeigte die Jahreszeit, nicht deine Leistung.

**Was jetzt:** Dein Teiljahr wird saisonal gegen die Solarprognose deines
Standorts hochgerechnet, darunter steht „hochgerechnet aus X von 12 Monaten";
ohne Vergleichswert gibt es keinen Rang. Fehlt der Jahreswert, steht der
Handgriff daneben (Solarprognose anlegen, erneut teilen). Durchschnitt und
eigener Wert rechnen im selben Fenster, und neben „+12,3 % vs. Ø" steht
„Ø von 17 Anlagen". Die Zyklen deines Speichers sagen, aus wie vielen Monaten
sie hochgerechnet sind. ⚠ Die Server-Seite ist seit dem 18. September live —
die neuen Angaben in deinen Kacheln siehst du nach dem Update.

---

**Ersparnis bei dynamischem Tarif: Monat und Jahr rechnen jetzt wie der Tag**

**Betrifft dich das?** Nur mit **dynamischem Stromtarif** (Tibber, aWATTar,
EPEX & Co.) und zugeordnetem Preissensor. Bei Festpreis bewegt sich **keine
Zahl** — das ist geprüft, nicht bloß beabsichtigt.

**Was war:** Seit v4.0.46 bewertet der **Tag** deinen Eigenverbrauch mit dem
Preis der Stunden, in denen du den Netzbezug vermieden hast. Monat, Jahr,
Netto-Ertrag, die PDF-Berichte und der Home-Assistant-Sensor rechneten weiter
mit dem Durchschnittspreis deines Netzbezugs — und der ist höher, weil du
abends beziehst und mittags vermeidest. Die Ersparnis stand also zu hoch.

**Was jetzt:** Derselbe Preis auf jeder Ebene. ⚠ **Dein Netto-Ertrag sinkt
dadurch einmalig — auch im HA-Sensor `netto_ertrag_euro` und in ROI und
Amortisation.** Das ist keine schlechtere Anlage, sondern die richtige Zahl.
Ein selbst gepflegter Abrechnungs-Durchschnitt bleibt für deinen Netzbezug
maßgeblich; für die Ersparnis zählt darunter die Messung. Außerdem ist
„Ø Netzpreis" im Fuß von *Auswertungen → Tabelle* jetzt nach Menge gewichtet,
und unter der Tages-Tabelle steht, warum die Summe der Tage nicht der Monat ist.

---

**Wärme/Klima: „kein Heizbetrieb" heißt jetzt auch im Monat und im Jahr so**

**Betrifft dich das?** Ja, wenn an deiner Wärmepumpe ein Wärmemengenzähler
zugeordnet ist und in einem Zeitraum nicht geheizt wurde — im Sommer also fast
immer.

**Was war:** Der Tag sagte „kein Heizbetrieb in diesem Zeitraum", Monat und Jahr
sagten „kein Wärmemengenzähler zugeordnet" und schickten dich in die
Datenquellen — zu einer Zuordnung, die du längst hast.

**Was jetzt:** Monat und Jahr unterscheiden gemessene Null und fehlenden Zähler,
getrennt für Heizen und Warmwasser.

---

**Der Datenquellen-Status sagt, wenn deine Recorder-Adresse nicht erreichbar ist**

**Betrifft dich das?** Ja, wenn du eine eigene Recorder-Datenbank (PostgreSQL,
MariaDB, Timescale) unter *Einstellungen → Datenquellen* eingetragen hast.

**Was war:** Bei einem Verbindungsfehler wich eedc auf die Datei
`home-assistant_v2.db` aus — richtig so —, zeigte aber nur „SQLite". Dass deine
Adresse nicht wirkte, stand nirgends; nach einem Recorder-Wechsel kann diese
Datei alt sein.

**Was jetzt:** Der Status nennt den Rückfall und den Fehler: „SQLite (Rückfall —
die eingetragene Recorder-Adresse ist nicht erreichbar: …)".

---

**Der Sensor „Speicher voll um" nennt sein Verbrauchsprofil**

**Betrifft dich das?** Nur, wenn du `eedc_speicher_voll_um` in einer Automation
neben `eedc_verbrauchsprognose_heute_kwh` verwendest.

**Was war:** Die beiden Sensoren rechnen mit verschiedenen Verbrauchsmodellen
(gewichtete acht Wochen gegen sieben Tage) — und nur einer sagte es.

**Was jetzt:** Beide tragen ihre Annahme als Attribute: Profiltyp, Wochen,
Kaskadenstufe und den angenommenen Verbrauch. ⛔ Am Wert ändert sich nichts.

---

**Kleineres:** Die MQTT-Dokumentation führt `ladung_pv_kwh` und die übrigen
Felder der Topic-Registry als lieferbar — sie standen fälschlich unter „nicht per
MQTT lieferbar", der selbst errechnete PV-Ladezähler steht als Beispiel drin
(Discussion #414). eedc nennt dem Community-Server seine Variante und Version
mit; nichts daran macht deine Installation wiedererkennbar (Handbuch §5.3).

---

## v4.0.46 — 17. September 2026

**Flexible Stromtarife: Deine Tage rechnen jetzt mit den Preisen dieser Tage**

**Betrifft dich das?** Nur, wenn du einen **dynamischen Stromtarif** hast
(Tibber, aWATTar, EPEX & Co.). Bei einem Festpreis-Tarif bewegt sich **keine
einzige Zahl** — das ist geprüft, nicht bloß beabsichtigt.

**Was war:** Der Monat gewann und schrieb nach unten durch. Jeder Tag eines
Monats trug denselben Strompreis — obwohl eedc die Stundenpreise längst
mitschreibt. An einem Tag mit viel Netzbezug am teuren Abend stand ein zu
niedriger Betrag, an einem günstigen Tag ein zu hoher. Der Monat stimmte, der
einzelne Tag nicht.

**Was jetzt:** **Tage sind Messung, Monate sind Abrechnung.** Die Tageskosten
entstehen Stunde für Stunde aus Preis × Menge; daneben steht, woher der Preis
kommt und wie viel deiner Menge damit bewertet werden konnte. Die Monatskachel
zeigt jetzt denselben Wert, den ihre Formelzeile beschreibt.

⚠ **Trägst du später deinen abgerechneten Monats-Durchschnitt nach**, ändert
das den Monatsbetrag — deine Tage bleiben, wie sie gemessen wurden.

---

**Dein Speicher wird nicht mehr schlechter gerechnet, als er ist**

**Betrifft dich das?** Ja, wenn du einen **Speicher** und einen **dynamischen
Tarif** hast.

**Was war:** Entladen wird abends, wenn Strom teuer ist — genau darum lohnt
sich ein Speicher. Bewertet wurde die Entladung aber mit dem Durchschnittspreis
über die gesamte Lebensdauer, also systematisch zu niedrig. Umgekehrt entstand
beim **Ladepreis** ein Gewinn, den es nicht gab: Fehlten Stundenpreise, nahm
eedc den Monatsdurchschnitt deines **Netzbezugs** — der sagt über eine
Speicherladung nichts aus. An einem Beispielbestand waren das **99 € Gewinn aus
Daten, die die Frage nicht beantworten.**

**Was jetzt:** Die Entladung zählt mit dem Preis ihrer Stunde, der erfundene
Rückfall ist weg, und der Wirkungsgrad hängt an der Menge statt am Preis.
⭐ **Ein selbst gepflegter Ladepreis bleibt erhalten** — aber eine echte
Messung geht jetzt vor: Ein Ladepreis steht auf keiner Rechnung.

---

**Eine alte Datenbank-Datei blockiert die Langzeitstatistik nicht mehr**

**Betrifft dich das?** Ja, wenn du deinen Home-Assistant-Recorder auf
**PostgreSQL, MariaDB oder Timescale** umgestellt hast und die alte
`home-assistant_v2.db` noch im Konfigurationsordner liegt.

**Was war:** eedc fand die Datei, konnte sie nicht lesen — und probierte den
dritten Weg (die Home-Assistant-Verbindung selbst) gar nicht erst. Sichtbar
war das als leere Langzeit-Kennzahlen.

**Was jetzt:** eedc prüft die Datei auf Lesbarkeit und weicht sonst auf die
Home-Assistant-Verbindung aus. ⚠ **Eine alte, aber lesbare Datei erkennt eedc
weiterhin nicht als veraltet** — die kannst du nach einem Recorder-Wechsel
entfernen.

---

**Löschen sagt jetzt, was verloren geht**

**Betrifft dich das?** Nur, wenn du *Einstellungen → Daten →
Energieprofil-Daten löschen* benutzt.

**Was war:** „Der Scheduler berechnet sie neu." Das stimmt für Messwerte —
aber **nur so weit, wie deine HA-Statistik zurückreicht**. Und deine
**aufgezeichneten PV-Prognosen** kann niemand neu berechnen; sie sind die
Grundlage des Genauigkeits-Vergleichs.

**Was jetzt:** Beides steht in der Rückfrage. ⛔ **An der Funktion ändert sich
nichts** — nur daran, dass du informiert entscheidest.

---

**Ohne E-Auto keine Benzinpreise mehr in deinen Daten**

**Betrifft dich das?** Ja, wenn du **kein** E-Auto in eedc angelegt hast.

**Was war:** eedc trug jede Woche den EU-Durchschnittspreis für Benzin in deine
Tages- und Monatszeilen ein — auch ohne E-Auto. Wer daneben einen eigenen Wert
gepflegt hatte, bekam einen **Quellen-Konflikt** gemeldet: einen Hinweis auf
ein Auto, das er nie angelegt hat.

**Was jetzt:** Kein E-Auto, kein Benzinpreis. ⚠ Ein auf **inaktiv** gesetztes
E-Auto zählt dabei nicht mit. **Bereits gefüllte Werte bleiben unberührt.**

---

**Die Sichten mit langer Historie öffnen sich schneller — und bleiben es.**

**Betrifft dich das?** Ja, wenn du *Cockpit → Monat* oder *→ Jahr*, die
**Komponenten**-Sichten, *Auswertungen → Tabelle* oder den **Investitions-ROI**
benutzt — und umso mehr, je länger du eedc schon pflegst.

**Was war:** Beim ersten Öffnen einer dieser Sichten pro Sitzung rechnete eedc
deine **ganze Historie** neu durch, Monat für Monat. An einer Anlage mit 39
gepflegten Monaten dauerte das messbar: *Auswertungen → Tabelle* 2,4 Sekunden,
der *Investitions-ROI* 3,9 Sekunden, *Cockpit → Jahr* im Browser gut zehn.
⚠ **Und es wuchs mit:** Jeder neue Monat legte rund eine Zehntelsekunde drauf —
etwa **eine Sekunde pro Jahr**, dauerhaft.

**Was jetzt:** Dieselben Zahlen, ein Bruchteil der Arbeit. eedc fragt die
Stundenwerte einmal statt 117 Mal, liest von ihnen nur noch die Spalten, die es
wirklich braucht, und holt die Tarife aller Monate in einem Zug. Im Nachbau
derselben Anlage: *Auswertungen → Tabelle* von 1,2 Sekunden auf **unter eine
Zehntelsekunde**, der ROI von 1,3 auf **0,13**.

⛔ **An deinen Zahlen ändert sich nichts.** Das ist nicht nur die Absicht,
sondern nachgewiesen: 25 Antworten wurden vor und nach dem Umbau Zeichen für
Zeichen verglichen, auf drei verschiedenen Datenbeständen.

---

**Der Daten-Checker schreibt Zahlen jetzt so, wie der Rest von eedc sie schreibt**

**Betrifft dich das?** Ja, wenn du den **Daten-Checker** benutzt — die
Schreibweise ändert sich in allen sieben Prüfbereichen.

**Was war:** Der Checker nannte dieselbe Anlage anders als die Oberfläche und
die vier PDF-Berichte: „6.0 kWp" statt „6,0 kWp", „12000 kWh" statt
„12.000 kWh". Betroffen waren beide Hälften der deutschen Schreibweise — das
**Dezimalkomma** und der **Tausenderpunkt**, der auch bei ganzen Zahlen fehlte
(„1260 W" statt „1.260 W").

**Was jetzt:** 85 Meldungstexte lesen sich wie der Rest der App. Damit es so
bleibt, hängt die Regel nicht mehr an der Aufmerksamkeit: Die Schreibweise
entsteht an einem einzigen Ort, und ein Prüfer meldet bei jedem Testlauf rot,
sobald im Daten-Checker wieder eine Zahl von Hand formatiert wird.

⛔ **An deinen Daten ändert sich nichts.** Es geht allein darum, wie die
Meldungen aussehen; eedc liest Zahlen unverändert ein, auch aus importierten
Dateien.

---

## v4.0.45 — 15. September 2026

**Wohin ist der Strom deiner Wärmepumpe gegangen — und was hat er gekostet?**

**Betrifft dich das?** Ja, sobald du im Cockpit den Block *Wärme/Klima* offen
hast und **irgendeine** Aufteilung erfasst: getrennte Stromzähler für Heizen und
Warmwasser, einen Betriebsart-Zähler oder einen Betriebsmodus-Sensor.

**Was war:** Der Block sagte, **wie viel** Strom deine Geräte verbraucht haben
und — seit dem Verlauf — **wann**. Das **Wofür** stand nur als ein Balken für
die ganze Anlage da, und was es gekostet hat, nirgends je Funktion.

**Was jetzt:** Unter dem Verlauf steht ein neuer Teil **„Verteilung & Verlauf"**
mit drei Bildern zu einer Frage — in *Cockpit → Tag, Monat und Jahr*:

1. **Die Anteile je Gerät und Funktion.** Eine Zeile für *Wärmepumpe · Heizen*,
   eine für *Wärmepumpe · Warmwasser*, eine für *Klimaanlage · Kühlen* — mit
   Kilowattstunden und Prozent. Jedes Gerät teilt dabei auf dem Weg auf, den
   **seine** Zähler hergeben; die Spalte *Herkunft* sagt dir, ob die Menge
   **gemessen** oder aus dem Betriebsmodus **abgeleitet** ist.
2. **Die Kosten je Funktion.** Dieselben Zeilen mit Arbeitspreis und Betrag, dazu
   eine Summe. Gerechnet wird mit dem Tarif des **jeweiligen Monats** — deinem
   Wärmepumpen-Sondertarif, wenn du einen hast. Eine Preiserhöhung im Juli
   schreibt den Januar also nicht um.
3. **Der Verlauf dieser Verteilung.** Dieselben Segmente über die Zeit: je
   Stunde am Tag, je Tag im Monat, je Monat im Jahr. Darüber die
   **Ø-Außentemperatur** als Linie und, wo eedc den Wettercode kennt, ein
   **Wettersymbol** über der Zeitachse — damit ein hoher Monat einzuordnen ist.

⚠ **Zwei Restmengen, und sie heißen verschieden.** *System/Standby* ist echter
Verbrauch: Dein Gesamtzähler misst mehr als deine Funktionszähler zusammen —
Steuerung, Umwälzpumpen, Standby. *Ohne Modus* heißt dagegen, dass für diese
Stunden kein Betriebsmodus-Signal vorlag. **Addiere die beiden nicht** — ein
Gerät trägt immer nur eine von beiden; stehen beide da, gehören sie zu
**verschiedenen** Geräten.

⛔ **Es sind die Kosten des verbrauchten Stroms, nicht deines Netzbezugs.** Ob
eine Kilowattstunde aus deiner PV oder aus dem Netz kam, weiß eedc je Gerät
nicht — dafür bräuchte es eine Annahme, und die wäre erfunden.

⭐ **Das Wettersymbol ist der häufigste Code der Periode**, nicht der
schlechteste Moment des Tages: Ein Tag mit vierzehn Sonnenstunden und einem
Schauer ist ein sonniger Tag. Fehlt der Code, fehlt das Symbol — geraten wird
nichts.

⚠ **Drei Zeilen benennen, was das Bild nicht zeigen kann:** *„Aufgeteilte Menge
X von Y kWh"* (ein Gerät ohne jede Aufteilung), *„Im Verlauf erfasst X von Y
kWh"* (die Säulen kommen aus dem, was eedc täglich mitschreibt, die Anteile aus
deiner Monatszeile) und *„Strom ohne Stundenzuordnung"*. Verteilt wird nichts
davon — genannt schon.

→ [Wärme & Klima: Verteilung und Verlauf](HANDBUCH_WAERME_KLIMA.md#7-verteilung-und-verlauf--wohin-der-strom-gegangen-ist)

---

**Kein Strich ohne Grund — und keine Zahl, die dein Gerät nicht haben kann**

**Betrifft dich das?** Ja, wenn du eine **Brauchwasser-Wärmepumpe** oder eine
**Split-Klimaanlage** führst — und in der Tabelle *Zahlen je Gerät* jeden Tag.

Die Tabelle zeigte für **jedes** Gerät die Spalten *Heizen* und *Warmwasser*.
An einer Brauchwasser-Wärmepumpe stand in beiden ein Strich mit *„Strom nicht
getrennt je Funktion gemessen"* — obwohl sie gar nicht heizt und obwohl ihre
Arbeitszahl zwei Spalten weiter links steht. **Ihr ganzer Strom ist
Warmwasser-Strom**, ein getrennter Zähler könnte nichts anderes messen.

Jetzt gilt: **Hat ein Gerät nur eine Wärme-Funktion, ist deren Arbeitszahl
seine Gesamt-Arbeitszahl.** Die Brauchwasser-Wärmepumpe zeigt *Warmwasser
3,31*; die Spalte *Heizen* bleibt **leer** — nicht „—", denn ein Strich hieße
*„hier fehlt etwas"*, und da fehlt nichts. Bei einer Split-Klimaanlage ist es
umgekehrt: *Heizen* nennt jetzt den fehlenden **Wärme**mengenzähler statt
getrennter Stromzähler, die ohne ihn keine einzige Kennzahl brächten.

⭐ **Und jeder verbleibende Strich sagt beim Überfahren, warum er dasteht.**
Im Kasten *Was noch möglich wäre* steht der Grund zusätzlich **mit dem
Gerätenamen und dem Handgriff** — dass ausgerechnet deiner zweiten Wärmepumpe
der Wärmemengenzähler fehlt, stand vorher nirgends im Block.

⚠ **Die Kachel *Ersparnis vs. Alternative* ist in *Cockpit → Tag*
verschwunden.** Sie stand dort immer als „—": eedc rechnet die Ersparnis
gegen die Altanlage monatsweise, weil deren Zusatzkosten Monatsgrößen sind.
In Monat und Jahr steht sie unverändert.

⛔ **Wo getrennte Zähler eine eigene Zahl hergeben, ändert sich nichts** —
ein Gerät mit beiden Funktionen zeigt dieselben Werte wie bisher.

→ [Wärme & Klima: Brauchwasser-Wärmepumpe](HANDBUCH_WAERME_KLIMA.md#f--brauchwasser-wärmepumpe)

---

**Das Cockpit zeigt, was deine Daten hergeben**

**Betrifft dich das?** Ja, wenn du im Cockpit den Block *Wärme/Klima* offen hast
— besonders, wenn du **mehrere** Geräte hast (Wärmepumpe und Klimaanlage) oder
nicht jeden Zähler.

**Was war:** Bei gemischter Ausstattung bestand der Block aus vier Kacheln mit
„—" und vier Sätzen darunter, von denen zwei wortgleich waren. Jeder Satz war
richtig, und zusammen sagte die Seite vor allem, was eedc **nicht** weiß —
obwohl die Zahlen zum größten Teil da waren.

**Was jetzt — drei Dinge:**

1. **Die Arbeitszahl deiner Anlage verschwindet nicht mehr, sie sagt
   „mindestens".** Wenn deine Klimaanlage mitheizt oder ein Heizstab auf eigenem
   Zähler läuft, steht in der Rechnung mehr Strom, als der Wärmezähler abdeckt —
   das Ergebnis kann dann nur **zu klein** sein, nie zu groß. Statt eines
   Strichs steht dort jetzt **„≥ 3,00"**, darunter *„Klimaanlage: Strom ohne
   Wärmemessung enthalten"*. Deine Anlage ist also mindestens so gut, vermutlich
   besser.
2. **Die Zahlen je Gerät stehen im Block selbst.** Eine kleine Tabelle nennt für
   jedes Gerät Wärme, Strom und seine Arbeitszahlen — die saubere **3,75** deiner
   Wärmepumpe steht damit direkt neben dem Mindestwert der Anlage und nicht nur
   hinter einem Link. Der Link in den Komponenten-Hub bleibt; dort gibt es
   zusätzlich Verlauf, Saison-Vergleich und Wirtschaftlichkeit.
3. **Jeder Grund steht einmal, mit dem Handgriff daneben.** Was deine
   **Ausstattung** nicht hergibt — kein Kältemengenzähler, keine getrennte
   Strommessung —, sammelt der neue Kasten **„Was noch möglich wäre"** am Ende
   des Blocks: je Grund eine Zeile, was sie betrifft, was du tun kannst und wohin
   du dafür gehst. Den Handgriff gab es vorher nirgends. Der Kasten ist
   aufgeklappt, lässt sich einklappen und wie jeder Block-Teil parken.

**Und was ein „—" jetzt heißt:** Steht eine Kachel ohne Zahl und **ohne Text**
da, ist die Messung vorhanden und dieser Zeitraum war leer — die Arbeitszahl
Heizen im Juni zum Beispiel. Da gibt es nichts zu tun, und deshalb steht auch
nichts da.

⛔ **Was sich NICHT geändert hat:** Die Arbeitszahl **eines Geräts** entsteht
unverändert nur, wo Zähler und Nenner dasselbe Gerät und dieselbe Funktion
meinen. Steuert ein Gerät **Wärme** bei, ohne dass sein Strom mitzählt, wäre die
Zahl zu **groß** — dort bleibt es beim Strich und beim Grund. Der Jahresbericht
als PDF ist unverändert.

⭐ **Kleinigkeit am Rande:** Wer seinen Heizstrom getrennt misst, las im Sommer
*„kein Stromverbrauch erfasst"* — an einer Anlage, die ihn sehr wohl erfasst,
nur eben mit null. Dort steht jetzt *„kein Heizbetrieb in diesem Zeitraum"*.

→ [Wärme & Klima: wann eine Kennzahl verschwindet](HANDBUCH_WAERME_KLIMA.md#4-wann-eine-kennzahl-verschwindet--und-warum-das-richtig-ist)

---

**Der laufende Monat bleibt nicht mehr leer — und sagt, wenn er doch nichts hat**

**Betrifft dich das?** Ja, wenn du eedc **mitten im Monat** eingerichtet hast
oder deine Werte weder aus der HA-Statistik noch aus einem Geräte-Connector
kommen. Wer eine gepflegte oder gemessene Quelle hat, sieht exakt dieselben
Zahlen wie bisher.

**Was war:** *Cockpit → Monat* kannte vier Quellen — Monatsabschluss,
HA-Statistik, Connector, MQTT-Zählerstände. Griff keine davon, waren die Kacheln
leer, und daneben stand **kein Grund**. Zwei Fälle trafen das besonders oft:
eine MQTT-Anlage ohne Zählerstand am Monatsersten (eedc bildet die Monatsmenge
aus **zwei** Ständen — fehlt der erste, gibt es nichts, und zwar bis zum 1. des
Folgemonats), und eine Anlage, deren Tageswerte eedc längst mitschreibt: Der
**Verlauf** darunter zeichnete dreizehn Septembertage vollständig, die Kacheln
darüber blieben leer.

**Was jetzt — drei Dinge:**

1. **MQTT misst ab dem ersten Stand, den es hat.** Statt gar nichts steht dort
   die Menge seit diesem Zeitpunkt, und am Quellen-Etikett über den Kacheln
   steht der Zeitraum: „MQTT (14.–30.09.)". ⛔ **Hochgerechnet wird nichts** —
   die Zahl ist, was seit dann wirklich gelaufen ist, nicht was der Monat
   vermutlich bringt.
2. **Deine Tageswerte sind die fünfte Quelle.** Bleibt eine Kachel danach leer,
   summiert eedc die Tage, die es ohnehin aufzeichnet. Sie **füllt nur, was
   sonst fehlt** — ein gepflegter Monatsabschluss oder ein gemessener Wert wird
   nie verdrängt —, und sie sagt, dass sie es war: am Etikett steht dann
   „Tageswerte". ⭐ **Auch der Block *Wärme/Klima* gehört dazu:** Strom, Wärme,
   Kälte, Arbeitszahlen und die Tabelle *Zahlen je Gerät* kommen aus demselben
   Leser, aus dem der **Verlauf darunter** seine Tage zeichnet. Genau das war
   der Auslöser — der Verlauf zeigte dreizehn Septembertage, die Kacheln
   darüber standen leer.
3. **Und wenn wirklich nichts da ist, steht das jetzt da.** Fahr über das „—":
   Dort steht, ob für diesen Monat überhaupt noch nichts vorliegt oder ob nur
   dieser einen Größe die Zuordnung fehlt — mit dem Weg dorthin.

⚠ **Ohne zugeordneten Wärmemengenzähler bleibt die Wärme leer** — und damit die
Arbeitszahl. Die Tageswerte können nur zeigen, was gemessen wurde; eine
Arbeitszahl aus gemessenem Strom und **fehlender** Wärme wäre keine halbe
Auskunft, sondern eine falsche. Was dann zu tun ist, steht im Kasten *„Was noch
möglich wäre"* unter dem Block.

⚠ **Nur im laufenden Monat.** In einem abgeschlossenen wäre eine Summe über
einen Teil der Tage eine stille Untertreibung; dort ist der Monatsabschluss der
richtige Weg, und der Daten-Checker zeigt ohnehin darauf.

→ [Bedienung: Cockpit → Monat](HANDBUCH_BEDIENUNG.md#23-monat)

---

**Ein gemeinsamer Wärmemengenzähler hat jetzt sein eigenes Feld**

**Betrifft dich das?** Nur, wenn deine Wärmepumpe Heizung und Warmwasser über
**einen** gemeinsamen Wärmemengenzähler misst. Wer zwei getrennte Zähler hat
oder gar keinen, sieht keinen Unterschied.

**Was war:** Viele Wärmepumpen machen beides über denselben Kreis und messen die
abgegebene Wärme mit einem Zähler. Für diesen Wert gab es nur das Feld
*Heizwärme* — die Gesamtwärme stand also unter einem Namen, der nur die Hälfte
meint. Zählst du deinen Strom zusätzlich getrennt nach Heizen und Warmwasser,
entstand daraus eine **zu hohe Arbeitszahl Heizen**: die ganze Wärme geteilt
durch den Heizstrom allein — an einer nachgestellten Anlage **5,0 statt 3,0**.
Die Zahl sah dabei gut aus, und im Handbuch stand sogar, dass es sie in diesem
Fall gar nicht gibt.

**Was jetzt:** Es gibt den Monatswert **Wärme gesamt** — im Monatsabschluss unter
den beiden Einzelwerten, auf der Datenquellen-Fläche als eigener Slot und in der
CSV-Vorlage als eigene Spalte. Trägst du deinen Zählerwert dort ein, rechnet eedc
Wärmemenge, Arbeitszahl, Ersparnis und CO₂ wie bisher, und alle Sichten nennen
dieselbe Zahl. Bei *Arbeitszahl Heizen* und *Arbeitszahl Warmwasser* steht dann
**„Wärme nicht je Funktion gemessen"** statt einer Zahl, die zwei verschiedene
Dinge ins Verhältnis setzt — getrennte Arbeitszahlen brauchen zwei
Wärmemengenzähler.

⭐ **Ein gepflegter Gesamtwert gilt vor den beiden Einzelwerten.** Er ist die
Wärme deines Geräts; *Heizwärme* und *Warmwasser-Wärme* stehen dann nur noch als
Aufteilung daneben. Ist die Aufteilung zusammen **größer** als der Gesamtwert,
sagt der Daten-Checker es dir — dann meint einer der Werte etwas anderes als
gedacht.

⚠ **Misst dein einziger Zähler nur den Heizkreis**, bleibt es beim Feld
*Heizwärme* — deine *Arbeitszahl Heizen* ist dort richtig und bleibt stehen. In
den Daten sehen die beiden Anlagen gleich aus; deshalb entscheidet dein Eintrag
und keine Vermutung von eedc.

**Was du tun kannst:** Trag deinen Zählerwert künftig unter *Wärme gesamt* ein
und lass *Heizwärme* leer — im Monatsabschluss, oder gleich als Sensor unter
*Einstellungen → Datenquellen*. **eedc verschiebt nichts von allein:** Deine
bisherigen Monate bleiben, wie du sie gepflegt hast, bis du sie umträgst.

**Ein Gesamtzähler neben getrennten Zählern zählt jetzt mit**

**Betrifft dich das?** Nur, wenn du *Strom Heizen* und *Strom Warmwasser*
getrennt misst **und** zusätzlich einen Gesamtzähler für die Wärmepumpe hast.
Steht dein Gesamtzähler genau auf der Summe der beiden, ändert sich nichts.

**Was war:** eedc hat den Gesamtzähler in dieser Lage weggeworfen — „die beiden
Achsen sind zusammen der Verbrauch, sonst zählte dieselbe Kilowattstunde
zweimal". Eine Wärmepumpe zieht aber Strom, der auf keiner der beiden Achsen
liegt: **Standby, Steuerung, Umwälzpumpen.** Bei einem Tester waren das **145 von
2193 kWh im Jahr**, knapp 7 % — und die fehlten in Verbrauch, Kosten, CO₂ und im
Nenner der Arbeitszahl.

**Was jetzt:** Hast du einen Gesamtzähler, ist **er** der Verbrauch deines
Geräts. Die beiden Achsen stehen als Aufteilung darunter, und die Differenz
erscheint als **„nicht aufgeteilt"**. Doppelt gezählt wird trotzdem nichts —
eedc *ersetzt* die Summe, es addiert sie nicht.

⚠ **Deine Arbeitszahl gesamt wird dadurch etwas kleiner.** Im Beispiel aus dem
Handbuch: **3,44 statt 3,79**. Das ist die ehrliche Zahl — der Systemverbrauch
gehört zur Wärmepumpe. **Die Zahlen je Funktion ändern sich nicht**; sie rechnen
weiter mit dem jeweils eigenen Zähler.

⚑ **Zwei Hinweise kommen dazu.** Liegt dein Gesamtzähler **unter** der Summe der
Achsen, sagt der Daten-Checker es dir — dann misst er meist nur einen Teil des
Geräts, und eedc rechnet in diesen Monaten weiter mit den Achsen. Liegt mehr als
ein Viertel deines Verbrauchs auf keiner Achse, **fragt** eedc einmal nach, ob
der Zähler wirklich nur die Wärmepumpe misst. Das ist kein Fehler, sondern eine
Frage — oft ist genau das der Systemverbrauch.

**Was du tun kannst:** Nichts, wenn dein Gesamtzähler stimmt. Hast du ihn bisher
nicht zugeordnet, weil die Datenquellen-Fläche *„hier ist nichts einzutragen"*
sagte: Jetzt lohnt er sich — der Text dort sagt inzwischen, was er bringt.

**„Leistung Kühlen" wird jetzt auch angezeigt**

**Betrifft dich das?** Nur, wenn dein Gerät kühlt **und** du dafür einen eigenen
Leistungssensor (W) hast — bei einer Split-Klimaanlage mit getrennter Messung
oder einer Wärmepumpe mit Kühlfunktion. Wer das Feld nicht zugeordnet hat, sieht
keinen Unterschied.

**Was war:** Das Feld *Leistung Kühlen* kannst du seit v4.0.44 zuordnen, und die
Versionshinweise dort haben es als *Live-Wert* angekündigt. Angezeigt wurde es
nie — keine Sicht hat es gelesen. Zwei Folgen hatte das: Wer **nur** diesen
Sensor zugeordnet hatte, fand seine Wärmepumpe in *Cockpit → Live* **gar nicht**
und darunter im Tagesverlauf den Satz, es sei kein Leistungssensor zugeordnet.
Wer alle drei Betriebsarten misst, sah sein Gerät im Kühlbetrieb mit **0,0 kW**,
obwohl es lief — gezählt wurden nur Heizen und Warmwasser.

**Was jetzt:** Die Kühlleistung geht denselben Weg wie *Leistung Heizen* und
*Leistung Warmwasser*.

* In *Cockpit → Live* zählt sie zur Leistung, die unter dem Gerät steht, und das
  Symbol wechselt auf die **Schneeflocke**, sobald Kühlen die stärkste
  Betriebsart ist.
* Im **Live-Tagesverlauf** und im **Stundenverlauf von *Cockpit → Tag*** bekommt
  sie eine **eigene Fläche** — in derselben Farbe, die *Kühlen* im Wärme/Klima-Block
  schon trägt, und unter dem Namen deines Geräts („Winterborn WP Kühlen").
* Im Betrieb **ohne Home Assistant** wird sie alle 5 Minuten mitgeschrieben,
  damit die Kurve auch dort entsteht.

⛔ **Es bleibt reine Anzeige.** Aus diesem Feld entsteht **keine** Kilowattstunde
und **keine** Arbeitszahl. Dein Stromverbrauch, die Kältemenge und die
*Arbeitszahl Kühlen* kommen unverändert aus den kWh-Zählern — die Kühlleistung
zeigt nur, was gerade passiert.

⚠ **„Leistung gesamt" verdrängt sie wie ihre Nachbarn.** Ist die Gesamtleistung
zugeordnet, wertet eedc auch *Leistung Kühlen* im Verlauf nicht aus — dort steht
dann eine Fläche für die ganze Wärmepumpe. Die Datenquellen-Fläche sagt dir das
jetzt auch an dieser Zeile.

**Was du tun kannst:** Nichts, wenn du das Feld schon zugeordnet hast — die
Fläche ist beim nächsten Aufruf da. Wenn dein Gerät kühlt und du bisher nur
*Leistung Heizen* und *Leistung Warmwasser* zugeordnet hattest, lohnt sich jetzt
der dritte Sensor: Die Kühlstunden trugen im Leistungspfad bisher nichts.

**Dein Gesamtzähler zählt wieder — auch mit dem Schalter „Getrennte Strommessung"**

**Betrifft dich das?** Nur, wenn du an einer Wärmepumpe oder Klimaanlage
*Getrennte Strommessung* eingeschaltet hast, ohne **beide** getrennten Zähler zu
führen. Wer den Schalter nie angefasst hat oder beide Zähler pflegt, sieht keinen
Unterschied.

**Was war:** Der Schalter war eine Zusage: Stand er auf *ein*, las eedc
ausschließlich *Strom Heizen* und *Strom Warmwasser* — und wenn eines davon
fehlte, hatte das Gerät für jede Monats-Sicht **keinen Stromverbrauch**. In
*Cockpit → Monat*, *Cockpit → Jahr*, im Komponenten-Hub, in Kosten, CO₂, im PDF,
im Community-Vergleich und in den Home-Assistant-Sensoren stand dann 0 kWh, mit
einer gepflegten Seite die Hälfte — obwohl dein Gesamtwert im Monatsabschluss
sichtbar danebenstand und *Cockpit → Tag* ihn seit v4.0.29 mitzählte. Die
Arbeitszahl fiel dadurch zu hoch aus: an einer nachgestellten Anlage 5,0 statt
3,0. Und wer den Schalter umlegte, nachdem er Monate mit einem Gesamtzähler
gepflegt hatte, verlor rückwirkend seine ganze Historie.

**Was jetzt:** Der Schalter sagt, **wie** gezählt wird — nicht, **ob** gezählt
wird. Hast du beide getrennten Zähler, ist ihre Summe der Verbrauch des Geräts
und ein zusätzlicher Gesamtzähler wird bewusst nicht mitgerechnet (sonst zählte
dieselbe Kilowattstunde zweimal). Hast du erst einen — oder noch keinen —, zählt
dein Gesamtzähler weiter, in **jeder** Sicht. Auch der Stundenverlauf in
*Cockpit → Tag* zeigt die Wärmepumpe dann wieder, statt leer zu bleiben. Die
Zahlen der Vergangenheit kommen **ohne Neuberechnung** zurück; du musst nichts
anstoßen.

⚠ **Das gilt auch für den laufenden Monat** — die Sicht, deren Werte noch aus
Sensoren, MQTT oder Connector kommen, weil der Monat noch nicht abgeschlossen ist.
Dort wurden Gesamtzähler und Aufteilung bis zuletzt **addiert**: Mit 1.000 kWh
Gesamt, 600 Heizen und 400 Warmwasser standen den ganzen Monat lang **2.000 kWh**
und eine Arbeitszahl von **1,5 statt 3,0** in *Cockpit → Monat*. Mit dem
Monatsabschluss stimmte die Zahl von selbst wieder — der abgeschlossene Monat
kannte die Kette schon. Auch hier fällt sie jetzt **je Gerät**: Zwei Wärmepumpen,
die verschieden zählen, stören einander nicht.

⭐ **Bei einer Split-Klimaanlage** gibt es keinen Warmwasserkreis — ihre
Aufteilung kann also nie vollständig sein, und ihr Gesamtzähler zählt jetzt immer.
Ein früher einmal gepflegter Warmwasser-Wert an einem solchen Gerät entwertet ihn
nicht mehr.

⚠ **Was gesperrt bleibt, bleibt gesperrt:** Ohne *Strom Heizen* gibt es keine
*Arbeitszahl Heizen*, ohne *Strom Warmwasser* keine *Arbeitszahl Warmwasser* —
ein Gesamtzähler kann nicht sagen, welcher Teil wohin ging. Der Daten-Checker
nennt dir jede fehlende Seite wie bisher einzeln.

⚠ **Zwei Home-Assistant-Sensoren springen dabei einmalig:**
`wp_cop_durchschnitt` und `wp_ersparnis_euro` bekommen in dieser Lücke erstmals
bzw. korrigiert einen Wert. Das ist derselbe Effekt wie beim CO₂-Sensor zu
v4.0.0 — die Langzeitstatistik zeigt den Sprung, die neue Zahl ist die richtige.

⭐ **Und der Kühlanteil kürzt die Arbeitszahl wieder richtig.** Wird der
Kühlbetrieb aus dem **Betriebsmodus abgeleitet** und zählt gleichzeitig dein
Gesamtzähler, steckt der Kühlstrom in diesem Zähler und wird jetzt abgezogen —
dieselbe Anlage zeigte mit gesetztem Schalter 3,0 statt 3,75. Bei vollständig
getrennt gemessenem Strom bleibt es unverändert dabei, dass eine abgeleitete
Aufteilung den gemessenen Nenner nicht kürzt.

**Was du tun kannst:** Nichts — die Zahlen stehen beim nächsten Aufruf da. Wer den
Schalter damals ausgeschaltet hat, um den Block *Wärme/Klima* zurückzubekommen,
kann ihn jetzt wieder einschalten.

**Der Strom deiner Wärmepumpe wird jetzt überall voll gerechnet — auch der Teil aus der eigenen PV**

**Betrifft dich das?** Jeden mit einer Wärmepumpe. Am deutlichsten, wenn du
*Cockpit → Aussicht* oder *Auswertungen → ROI* nutzt oder die eedc-Sensoren
`jahres_ersparnis_euro`, `roi_prozent` und `amortisation_jahre` in Home
Assistant aufzeichnest.

**Was war:** Dieselbe Wärmepumpe hatte je nach Sicht **vier verschiedene
Ersparnis-Zahlen** — an unserer Demo-Anlage 1.990,43 € im Komponenten-Hub,
1.072,04 € in der Aussicht und 1.355,00 € in der ROI-Auswertung. Der Grund: Drei
der vier Rechenwege zogen einen Teil des Wärmepumpen-Stroms als „kommt ja aus
der eigenen PV" ab — einmal pauschal die Hälfte, einmal den am Gerät gepflegten
*PV-Anteil (%)*, einmal gar nicht.

Der Abzug war nicht nur uneinheitlich, er war doppelt gezählt: Jede
Kilowattstunde, die deine Wärmepumpe aus der eigenen Anlage nimmt, ist bereits
auf der **PV-Seite** gutgeschrieben — als *Eigenverbrauch*, bewertet mit deinem
Netzbezugspreis. Sie ein zweites Mal von den Wärmepumpen-Kosten abzuziehen hieß,
denselben Strom zweimal zu verdienen. An unserer Demo-Anlage waren das
206,53 € pro Jahr zu viel.

**Was jetzt gilt:** Die Wärmepumpe trägt in **jeder** Geld- und CO₂-Rechnung
ihren ganzen Strom. Dadurch sinken einige Zahlen:

| Sicht | vorher | jetzt |
| --- | ---: | ---: |
| *Cockpit → Aussicht* — Netto-Ertrag (Jahresprognose) | 5.681,57 € | **5.475,04 €** (−3,6 %) |
| *Cockpit → Aussicht* — Restlaufzeit bis Amortisation | 167 Monate | **175 Monate** |
| *Auswertungen → ROI* — Zeile der Wärmepumpe | 1.355,00 € | **926,92 €** (−31,6 %) |
| *Auswertungen → ROI* — CO₂ der Wärmepumpe | 2.343,0 kg | **1.800,8 kg** |

Die CO₂-Zahl der ROI-Zeile trifft sich damit endlich mit der aus
*Auswertungen → CO₂* — dort wurde schon immer der ganze Strom gerechnet.

**Was gleich bleibt:** Der **Komponenten-Hub**, *Cockpit → Monat*, *Cockpit →
Jahr* und *Auswertungen → CO₂* zeigen exakt dieselben Zahlen wie vorher — sie
haben nie einen PV-Abschlag gemacht. Auch die Sensoren `netto_ertrag_euro` und
`wp_ersparnis_euro` (je Wärmepumpe) ändern sich nicht. **Wer nur ins Cockpit
schaut, merkt nichts.**

**In Home Assistant:** Drei Sensoren ändern ihren Wert an dem Tag, an dem du
aktualisierst — `jahres_ersparnis_euro` (−6,6 %), `roi_prozent` (−6,6 %) und
`amortisation_jahre` (+1,28 Jahre). **Die Langzeitstatistik springt an diesem
einen Tag**; das ist kein Messfehler, sondern die Korrektur. Wer die Kurven
langfristig auswertet, sollte den Sprung kennen.

**Was du tun musst:** Nichts. Das Feld *PV-Anteil (%)* an deiner Wärmepumpe
bleibt und wird weiter gebraucht — es sagt eedc, **wie viel** deines PV-Stroms
in die Wärmepumpe geht, und wirkt damit auf die Eigenverbrauchs-Prognose und
darauf, welcher Komponente der Eigenverbrauch zugerechnet wird. Sein Hinweis im
Formular sagt das jetzt ausdrücklich: eine Mengenangabe, keine Preisangabe.

---

**Datenquellen: bei getrennter Strommessung heißt das zweite Stromfeld wieder „Pflicht"**

**Betrifft dich das?** Nur, wenn du an einer Wärmepumpe die **getrennte
Strommessung** eingeschaltet hast — oder zwei Geräte desselben Typs führst
(zwei Wärmepumpen, zwei PV-Strings).

**Was war:** Sobald eines der beiden Stromfelder zugeordnet war, stand unter
*Einstellungen → Datenquellen* am anderen *„Der WP-Stromverbrauch ist bereits
zugeordnet — hier ist nichts einzutragen"*, während der Daten-Checker unter
*Einstellungen → Daten* für genau dieses Feld warnte. Bei zwei Geräten desselben
Typs deckte ein Zähler an Gerät A die Lücke an Gerät B zu.

**Was jetzt gilt:** Die Zuordnungs-Fläche urteilt je Gerät. Bei getrennter
Strommessung sind *Strom Heizen* und *Strom Warmwasser* beide Pflicht — dieselbe
Aussage wie der Daten-Checker daneben, der jetzt auch die Zuordnung als Weg
nennt. **Keine Zahl ändert sich.**

**Was du tun musst:** Nichts. Wer die Lücke jetzt zum ersten Mal sieht, ordnet
den fehlenden Zähler zu.

---

**Die fehlende Ø Temperatur der letzten Monate holt jetzt ein Knopf nach**

**Betrifft dich das?** Jeden, der zwischen Juli und September 2026 Monate
abgeschlossen hat.

**Was war:** In dieser Zeit füllte eedc das Feld *„Ø Temperatur"* im
Monatsabschluss nicht automatisch — der Automatismus war beim
Oberflächen-Wechsel verloren gegangen. Er ist zurück, wirkt aber nur nach vorn:
Die Monate dazwischen stehen leer, und du hättest jeden einzelnen öffnen müssen.

**Was jetzt gilt:** Unter *Einstellungen → Daten → Daten-Checker* steht eine
neue Zeile **„Wetterwerte – fehlende Monatswerte"**. Sie nennt, wie viele
Monate leer sind und für wie viele davon deine **eigenen** Temperatur-Messwerte
zurückreichen — und trägt genau diese auf Knopfdruck nach. Ein von Hand
eingetragener Wert bleibt dabei immer stehen. Für die übrigen Monate öffnest du
den Monat und drückst *„Wetterdaten holen"*; einen Sammel-Knopf dafür gibt es
bewusst nicht, denn das wäre ein Abruf im Internet je Monat.

**Was sich dadurch NICHT ändert:** keine Zahl in deinen Auswertungen. Die
Außentemperatur-Linie und der Vergleich *kWh je Heizgradtag* lesen deine
Tagesreihe, nicht dieses Feld.

---

**Der Stundenverlauf steht nicht mehr über seiner eigenen Erzeugungslinie**

**Betrifft dich das?** Nur, wenn du **beides** hast: eigene Ertragssensoren an
deinen PV-Strings **und** einen Zähler für die Anlagen-PV.

**Was war:** In *Cockpit → Tag* zeigt der Stundenverlauf deine PV-Fläche nach
Strings aufgeteilt. Melden die String-Sensoren einer Stunde zusammen mehr, als
der Anlagenzähler hergibt, ragte der Stapel über die Gesamterzeugungs-Linie
hinaus — du hast dort mehr String-Leistung gelesen, als die Anlage geliefert hat.

**Was jetzt gilt:** Der Zähler sagt, **wie viel** es war, die String-Sensoren
sagen, **wie es sich verteilt**. Liegt ihre Summe darüber, werden die Flächen
proportional auf die gemessene Anlagen-PV gestaucht; ihr Größenverhältnis
untereinander bleibt dabei genau so, wie es gemessen wurde. In der
Gegenrichtung wird nichts gestreckt — was die Strings nicht erklären, steht
weiterhin als *„PV (übrige)"* da. **Deine Energiebilanz ändert sich nicht**, nur
das Bild stimmt wieder.

---

**Die Angabe „Fremdanteil auf den Zählern" nennt nicht mehr nur den Heizstab**

**Betrifft dich das?** Jeden, bei dem außer der Wärmepumpe noch etwas anderes am
selben Stromzähler hängt — eine Klimaanlage, ein Pool-Heizer, ein Heizstab.

**Was war:** Es ist die einzige Angabe, mit der du eedc sagen kannst, dass der
Stromzähler mehr misst als die Wärmepumpe. Sie hieß aber *„Heizstab-Strom liegt
mit auf dem Stromzähler"* — wer keinen Heizstab hat, suchte unter diesem Namen
und fand seinen Fall nicht. Die Folge: Die Angabe blieb auf *„Kein Fremdanteil"*
stehen, und die Arbeitszahl mischte weiter zwei Geräte in einen Quotienten.

**Was jetzt gilt:** Die Option heißt *„Ein weiterer Verbraucher liegt mit auf
dem Stromzähler (z. B. Heizstab)"*, und derselbe Satz steht als Grund neben der
leeren Arbeitszahl-Kachel. Das
[Handbuch Wärme & Klima](HANDBUCH_WAERME_KLIMA.md) zieht mit. **Es ändert sich
keine Zahl und keine gespeicherte Angabe** — wer den Heizstab schon eingetragen
hat, muss nichts tun.

---

**Die Finanzprognose kennt den PV-Anteil deiner Wärmepumpe — auch bei zwei Geräten**

**Betrifft dich das?** Nur, wenn du die Prognose-Schnittstelle
(`/api/aussichten/finanzen/…`) **direkt** abfragst, etwa für ein eigenes
Dashboard. **In der App ändert sich nichts** — die betroffenen Felder zeigt
keine Sicht an.

**Was war:** In der Antwort standen für den PV-Anteil des Wärmepumpen-Stroms
zwei feste 50 %, obwohl du den Anteil am Gerät pflegen kannst. Und die Liste
*Komponenten-Beiträge* schrieb bei zwei Wärmepumpen zweimal denselben vollen
Betrag hinein — auch die Ersparnis gegenüber Gas oder Öl, sogar für ein Gerät
im Neubau, das gar nichts ersetzt hat.

**Was jetzt gilt:** Jedes Gerät bekommt seinen eigenen Beitrag — aus seinem
gepflegten PV-Anteil und seinem gemessenen Stromanteil, die Gas-Ersparnis
anteilig nach seiner Wärmemenge und nur, wenn es wirklich etwas ersetzt hat.
Die Summe der Gerätebeiträge ist genau der Anlagenwert.

---

**Das Handbuch *Wärme & Klima* nennt jetzt seine Grenzen**

**Betrifft dich das?** Jeden mit Wärmepumpe oder Klimaanlage, dem schon einmal
aufgefallen ist, dass die Summe der Tage nicht ganz zum Monat passt oder dass im
laufenden Monat die Aufteilung nach Betriebsart fehlt.

**Was war:** Vier Eigenheiten dieser Fläche sind gebaut, begründet und richtig —
sie standen aber in keinem Anwendertext. Wer sie bemerkte, musste sie für einen
Fehler halten.

**Was jetzt gilt:** Das [Handbuch Wärme & Klima](HANDBUCH_WAERME_KLIMA.md) erklärt
sie: warum die Summe der Tagessäulen um eine Stunde vom Monatswert abweicht, warum
Monats- und Jahresverlauf aus zwei verschiedenen Quellen kommen, warum im laufenden
Monat Kältemenge und Aufteilung fehlen können, und dass der Stundenverlauf den
Tageswert nach der Form der Stunden verteilt, statt jede Stunde einzeln zu messen.
Dazu steht dort jetzt, warum ein Betriebsmodus-Sensor eine *Arbeitszahl Kühlen*
ergibt, aber keine für *Heizen*, und was der Stundenverlauf braucht, um Heizen und
Warmwasser getrennt zu zeigen. **Es ändert sich keine Zahl und keine Anzeige.**

---

**Cockpit zeigt beim Blättern nur noch eine Periode**

**Betrifft dich das?** Jeden, der in *Cockpit → Tag*, *Monat* oder *Jahr* von
einem Zeitraum zum nächsten blättert.

**Was war:** Jede dieser Sichten holt ihre Zahlen in mehreren Abrufen — und sie
kommen nicht gemeinsam an. Für einen Moment stand deshalb der Wärme/Klima-Verlauf
des neuen Tages unter den Kacheln des alten, im Monat die Auswertung des einen
über den Mengen des anderen, und im Jahr sprangen CO₂-Kurve und Monatsbalken
sogar ganz ohne Ladezeit auf das neue Jahr. Die Überschrift wechselte dabei jedes
Mal sofort, obwohl die Zahlen darunter noch zum vorigen Zeitraum gehörten.

**Was jetzt gilt:** Jede Sicht zeigt genau einen Zeitraum. Solange der gewählte
lädt, bleibt der bisherige **vollständig** stehen — mit seinem Verlauf, seiner
Auswertung und seinen Zählerständen, statt mit Lücken —, und die Überschrift nennt
ihn beim Namen; daneben steht *„lädt Feb 2025 …"* für das, worauf umgestellt wird.
Sind die neuen Zahlen da, wechselt alles auf einmal. Zeitstrahl und Stepper
reagieren unverändert sofort auf den Klick, und keine einzige Zahl ändert sich.

---

**Die ⓘ-Tooltips zeigen jetzt die Zahlen, mit denen gerechnet wurde**

**Betrifft dich das?** Jeden, der an einer Kennzahl das kleine ⓘ öffnet — in
*Cockpit → Monat* und *Cockpit → Jahr*, in *Auswertungen → Finanzen* und in
*Komponenten → Speicher* bzw. *Wärme/Klima*.

**Was war:** Der Tooltip nannte die Formel, aber nicht die Zahlen. An
*Netto-Ertrag* stand *„Einspeise-Erlös + Eigenverbrauchs-Ersparnis"* — welche
zwei Beträge das waren, stand nirgends. An *Zyklen/Monat* stand eine Division,
deren zweite Zahl auf keiner Seite zu finden war.

**Was jetzt gilt:** Unter der Formel stehen die eingesetzten Werte. An
*Netto-Ertrag* zum Beispiel *„148,20 € Einspeise-Erlös + 96,40 €
Eigenverbrauchs-Ersparnis = 244,60 €"*, an *Zyklen/Monat* *„99,2 Vollzyklen ÷ 8
Monate"*. Die *Performance Ratio* sagt jetzt, über wie viele Tage sie mittelt.
Im T-Konto der Finanzen nennen der Einspeise-Erlös, die Betriebskosten je Gerät
und die anteiligen Betriebskosten ihre Grundlage — beim Einspeise-Erlös stehen
Formel und Rechnung endlich getrennt, wie an jeder anderen Kachel auch. Und die
drei Arbeitszahlen **je Funktion** (Heizen, Warmwasser, Kühlen) im
Komponenten-Hub sagen, aus welcher Wärme- und welcher Strommenge sie entstanden
sind: *„1.000,0 kWh ÷ 250,0 kWh"*.

**Der Fall, um den es eigentlich geht:** Wer monatelang eine Arbeitszahl von 0,7
vor sich hat, sieht eine Zahl, die es physikalisch nicht geben kann — fast immer
ein falsch zugeordneter Wärmemengenzähler. Mit den beiden Mengen daneben ist das
in Sekunden zu erkennen. eedc warnt dabei bewusst nicht; es zeigt seine Rechnung
und überlässt dir den Schluss.

**Kleinigkeit am Rande:** Im **Jahres**-T-Konto stand über den Betriebskosten
*„Betriebskosten/Jahr ÷ 12"*, obwohl daneben die Jahressumme steht. Jetzt heißt
es dort *„Σ der Monats-Zwölftel"*. Der Betrag war immer richtig.

**Warum das hilft:** Eine abgeleitete Zahl lässt sich ohne ihre Eingangsgrößen
nicht einordnen. Wo zwei Größen dieselbe Einheit haben, fällt eine falsche
Zuordnung sonst gar nicht auf — genau daran hat ein Anwender monatelang eine
unmögliche Arbeitszahl nicht erklären können.

**Was du tun musst:** Nichts. **Es ändert sich keine Zahl, nur die Auskunft
darüber.** Wer das ⓘ nie öffnet, sieht keinen Unterschied.

**Was bewusst so bleibt:** An einem rohen Zählerstand, an einer Summe, deren
Summanden daneben stehen, und dort, wo der Tooltip nur sagt, **woher** eine Zahl
kommt, erscheint weiterhin keine Rechnung. Eine Zahl mit *„Rechnung:
Zählerstand"* zu versehen wäre nur Rauschen.

---

**Die Ø Temperatur im Monatsabschluss füllt sich wieder — aus deinen eigenen Messwerten**

**Betrifft dich das?** Jeden, der einen Monat im **Monatsabschluss** erfasst und
dort den Knopf **Auto-Fill** im Abschnitt *Wetterdaten* benutzt.

**Was war:** Unter dem Feld *Ø Temperatur* stand wörtlich *„Wird automatisch von
Open-Meteo geholt"* — der Knopf füllte aber nur *Globalstrahlung* und
*Sonnenstunden*. Das Feld blieb leer, und weil der Hinweis das Gegenteil
versprach, hatte kaum jemand Anlass, die Zahl selbst zu suchen. Seit v4.0.0 ist
sie deshalb in praktisch jedem Monat leer.

**Was jetzt gilt:** Der Auto-Fill setzt die Ø Temperatur wieder — und er nimmt
sie **zuerst aus deinen eigenen gemessenen Außentemperaturen** des Monats
(stündliche Werte, ersatzweise das Tages-Minimum/Maximum). Erst wenn davon
nichts vorliegt, kommt sie aus dem Archiv von Open-Meteo bzw. Bright Sky. Unter
dem Knopf steht, welche der beiden Quellen es war.

**Warum die eigene Messung zuerst:** Sie wurde an deinem Standort gemessen, nicht
an der nächstgelegenen Wetterstation. Und für den **laufenden** Monat ist sie die
einzige Quelle — das Archiv liefert dafür grundsätzlich nichts.

**Und alle drei Wetterfelder halten sich jetzt an dieselbe Regel:** Der
Auto-Fill füllt **nur leere Felder**. *Globalstrahlung* und *Sonnenstunden*
ersetzten bisher auch eine Zahl, die du selbst eingetragen hattest — obwohl der
Hinweis unter der Globalstrahlung schon immer *„…, wenn nicht manuell gepflegt"*
versprach. Unter dem Knopf steht danach in einem Satz, was übernommen wurde und
was stehen blieb: *„Globalstrahlung und Sonnenstunden übernommen, Ø Temperatur
unverändert — der eingetragene Wert bleibt stehen."* Willst du einen Wert doch
ersetzen, **leerst du das Feld und klickst erneut**.

**Kleinigkeit am Rande, die viele betrifft:** Wer in Deutschland Auto-Fill
drückt, bekommt die Daten meist vom **DWD** (über Bright Sky) — darunter stand
bisher trotzdem *„Geschätzte Durchschnittswerte"*. Jetzt steht dort, was es ist:
*„Messwerte des DWD (Bright Sky)"*.

**Was du tun musst:** Nichts. ⛔ **Bereits erfasste Monate füllt eedc nicht
nachträglich**; wer sie mitnehmen will, öffnet den Monat und drückt Auto-Fill.
⚠ Am **wetternormierten Vergleich** (kWh/Kd im Wärme/Klima-Hub) ändert sich
nichts — der liest die Tagesreihe direkt und nimmt dieses Feld weiterhin nicht
als Quelle.

---

**Fehlt eine Stromseite, sagt es der Daten-Checker jetzt — je Seite einzeln**

**Betrifft dich das?** Nur, wenn du an einer Wärmepumpe die **getrennte
Strommessung** eingeschaltet hast (*Strom Heizen* und *Strom Warmwasser* statt
eines Gesamtzählers) und in einem Monat genau **eine** der beiden Seiten fehlt,
während die zugehörige Wärme erfasst ist. Wer einen Gesamtzähler führt oder
beide Seiten pflegt, merkt nichts.

**Was war:** Der Daten-Checker warnte nur, wenn **beide** Stromfelder eines
Monats leer waren. Fehlte nur eines — ein ausgefallener Sensor, ein spät
zugeordneter Zähler, ein Handeintrag ohne das zweite Feld —, stand dort kein
Hinweis, sondern die Zusage *„Monatsdaten vollständig"*. Die **Gesamt**-Arbeitszahl
rechnet in dieser Lage die Wärme **beider** Seiten über den Strom **einer** und
fällt dadurch zu hoch aus. In einem nachgestellten Monat (1800 kWh Heizwärme +
600 kWh Heizstrom + 600 kWh Warmwasser-Wärme, Warmwasser-Strom fehlt) stand dort
**4,0**, ohne dass irgendwo ein Grund danebenstand.

**Was jetzt gilt:** Unter *Einstellungen → Daten* nennt der Daten-Checker jede
fehlende Seite einzeln — *„Strom Heizen fehlt in n Monat(en)"* bzw. *„Strom
Warmwasser fehlt in n Monat(en)"* —, mit den betroffenen Monaten, der Folge und
dem Weg dorthin. Fehlen beide Seiten, bleibt es bei der einen gewohnten Meldung.
Ein Monat **ohne** Betrieb auf einer Seite gilt nicht als Lücke: Wer im Sommer
nicht heizt, bekommt keine Meldung zum Heizstrom.

**Was du tun musst:** Wenn der Hinweis erscheint, den fehlenden Wert für die
genannten Monate im **Monatsabschluss** nachtragen — die Arbeitszahlen stehen
danach mit vollständigem Nenner da. ⛔ **Es ändert sich keine Zahl von allein**
und nichts wird gesperrt; eedc sagt nur, was es vorher verschwiegen hat.

---

**Nachts geladen? Die Aufteilung stand im falschen Tag**

**Betrifft dich das?** Nur in *Cockpit → Tag*, und nur an Tagen, an denen dein
Speicher oder dein Auto **zwischen 23 und 24 Uhr** geladen (oder der Speicher
entladen) hat — am Tag selbst oder am Vortag, denn genau diese Stunde wandert
von einem Tag in den anderen. An einem Beispiel-Datensatz waren das 10 solche
Nächte und 18 von 182 Tagen mit einer Abweichung über 5 %; an allen anderen
bleibt jede Zahl gleich. *Monat*, *Jahr*, *Auswertungen*, der
Monatsbericht, die Home-Assistant-Sensoren und der Community-Vergleich sind
nicht betroffen.

**Was war:** Die Tageszeile stützt sich auf die Stundenwerte, und die decken die
Zeit von 23 Uhr des Vortags bis 23 Uhr des Tages ab. Die Zähler daneben — die
Netzladung des Speichers und die Aufteilung der Auto-Ladung in PV und Netz —
wurden dagegen von Mitternacht bis Mitternacht gelesen. Der Teil und das Ganze
stammten damit aus **verschiedenen Tagen**. Sichtbar wurde das auf zwei Arten:
Bei *„davon aus dem Netz (Arbitrage)"* stand **0,0 kWh**, obwohl der Speicher in
der Nacht 6 kWh aus dem Netz gezogen hatte — oder es stand dort eine Menge, die
größer war als die Ladung des ganzen Tages. Beim Auto zeigte die Kachel
*PV-Anteil* dann 100 %, während daneben eine Netzladung ausgewiesen war.

**Was jetzt gilt:** Zähler und Bezug kommen aus demselben Zeitfenster. An einem
betroffenen Tag ändern sich dadurch die Kachel **„Batterieladung Netz"** (kWh
und €), die Zeile **„Wirkungsverluste (Opportunitätskosten)"** — in einem
nachgestellten Fall −0,32 € statt richtig −0,08 € — sowie **PV-Anteil** und
**Netz-Anteil** beim Auto. Was dort steht, passt jetzt zur Kachel „Ladung
gesamt" daneben.

**Was du tun musst:** nichts. ⭐ **Eine zweite Kleinigkeit gehört dazu:** Der
Netz-Anteil ist bei 100 % gedeckelt, und das kann auch weiterhin vorkommen — der
Netzladungs-Zähler zählt brutto, die Tages-Ladung netto, und wenn dein Speicher
in derselben Stunde lädt und entlädt, heben sich die beiden darin auf. Bisher
geschah das stillschweigend; jetzt steht der Grund im Formel-Tooltip der Zeile
*Wirkungsverluste*. ⚠ **Die Wärmepumpe ist unberührt** — ihre Tageswerte wurden
bereits mit der vorherigen Korrektur geradegezogen.

---

**Deine Arbeitszahl kann kleiner werden — und das ist eine Korrektur**

**Betrifft dich das?** Nur, wenn alle drei Punkte auf dich zutreffen:

- Du misst **Heizung und Warmwasser getrennt** (zwei eigene Stromzähler).
- Du hast einen **Betriebsmodus-Sensor** zugeordnet, aus dem eedc mitschreibt,
  ob das Gerät gerade heizt, kühlt oder Warmwasser macht.
- Du hast **keinen** eigenen Stromzähler für den Kühlbetrieb.

Trifft einer der Punkte nicht zu, ändert sich für dich **nichts**. Wer einen
Kühlzähler hat, wer keine getrennte Strommessung führt oder wer gar nicht kühlt,
sieht dieselben Zahlen wie bisher.

**Was war:** In dieser Ausstattung teilt eedc den gemessenen Strom nach dem
Betriebsmodus auf. Der Kühlanteil, der dabei herauskommt, ist ein **Ausschnitt**
aus deinen zwei Zählern — kein dritter Zähler daneben. eedc hat ihn trotzdem aus
dem Nenner der Arbeitszahl herausgerechnet, also um etwas gekürzt, das nie
dazugekommen war. Die Zahl fiel dadurch zu gut aus.

**Was jetzt gilt: abgezogen wird nur, was auch drinsteht.** An der
Beispielanlage aus dem Handbuch stand dort **4,24**; richtig sind **3,79** —
rund 12 % weniger. Auf dem Papier ist das eine Verschlechterung, in der Sache
eine Korrektur: Genau diese 3,79 zeigt dieselbe Anlage, wenn sie statt des
Betriebsmodus-Sensors einen **Kühlzähler** hätte. Bis hierher war deine Zahl
mit der einer baugleichen Anlage nicht vergleichbar — jetzt ist sie es.

**Im Sommer bekommst du eine Zahl zurück.** Steht deine Wärmepumpe den Monat
über auf *Kühlen*, fiel bisher der ganze Strom aus dem Nenner, und im Block
*Wärme/Klima* stand **„nur Kühlbetrieb in diesem Zeitraum"** — direkt neben
einer *Arbeitszahl Warmwasser* aus demselben Monat. Beides konnte nicht stimmen.
Jetzt steht dort wieder eine Zahl.

**Deine Mengen ändern sich nicht.** Stromverbrauch, Wärme, Kosten, CO₂ und die
Betriebsart-Balken bleiben, wie sie sind — auch der Kühlanteil wird unverändert
angezeigt. Es ändert sich allein der Nenner **einer** Kennzahl. Die
Arbeitszahlen für **Heizen** und **Warmwasser** bleiben ebenfalls gleich; sie
stehen auf deinen gemessenen Zählern.

**Der Community-Vergleich zieht mit.** Er bildet seine Arbeitszahl selbst — und
hätte dich sonst weiterhin mit **4,24** geführt, während dein eigenes Cockpit
3,79 zeigt. eedc schickt ihm deshalb nicht mehr nur die Kühlmenge, sondern
gleich den Abzug, der zu deiner Ausstattung gehört. **Wirksam wird das mit dem
nächsten Update des Vergleichsservers**; für Monate, die du schon geteilt hast,
beim nächsten vollständigen Teilen. ⭐ **Im selben Zug behoben:** Wer *Lüften*
oder *Entfeuchten* getrennt misst, sah im Vergleich bisher eine etwas
**niedrigere** Zahl als zu Hause — der Server kannte nur den Kühlstrom.

**Wenn du es genauer willst:** Ordne *Strom Kühlbetrieb* zu — *Einstellungen →
Datenquellen*, beim Gerät. Dann liest eedc ab, statt zu verteilen. Der
Daten-Checker weist dich unter *Einstellungen → Daten* jetzt auch von sich aus
darauf hin.

---

**Ein Winter-Vergleich, der das Wetter herausrechnet**

Ein milder Winter sieht in jeder Statistik nach einer besseren Anlage aus. Damit
zwei Heizperioden wirklich vergleichbar werden, gibt es in *Komponenten →
Wärme/Klima → Vergleich* jetzt eine dritte Kennzahl: **kWh/Kd** — der Heizstrom
geteilt durch die **Heizgradtage** des Zeitraums. Ein Heizgradtag ist ein Grad,
um den es an einem Tag draußen kälter war als 15 °C; ein kalter Januar hat
mehrere hundert davon, ein milder Mai fast keine.

Steht dort in zwei Wintern dieselbe Zahl, hat deine Anlage gleich gearbeitet —
ganz gleich, wie streng die Winter waren. Sinkt sie, arbeitet sie sparsamer.

Die Außentemperatur nimmt eedc aus den **eigenen Messreihen**; es fragt dafür
keinen Wetterdienst. Über dem Diagramm steht, woher sie kommt und wie gerechnet
wird, im Tooltip stehen die eingesetzten Werte.

Du findest die Kennzahl **nur auf der Achse *Saison***, und das ist Absicht: Für
einen einzelnen Übergangsmonat wäre die Zahl irreführend — dort dominieren
Grundlast und Warmwasser, die mit der Kälte nichts zu tun haben. An derselben
Maschine stünden sonst 0,53 im November gegen 3,89 im Mai, und im Juni gäbe es
gar keinen Nenner.

Sie zählt **nur den Heizbetrieb** und ist **kein Qualitätsurteil** wie die
Arbeitszahl: Zwischen zwei Häusern lässt sie sich nicht vergleichen — ein großes,
schlecht gedämmtes Haus braucht immer mehr Strom je Kältegrad. Sie vergleicht
deine Anlage mit sich selbst.

**Betrifft dich das?** Nur, wenn du den **Heizstrom getrennt misst** (eigener
Zähler für Heizen) **und** eedc für den Zeitraum eine Außentemperatur-Messreihe
hat. Fehlt eines von beidem, steht an der Stelle der Grund statt einer Zahl.
**Was du tun musst:** nichts. Der zweite Balken — und damit der eigentliche
Vergleich — kommt mit der nächsten Heizperiode.

Nebenbei berichtigt: Die Fußzeile unter dem Saison-Balken nennt jetzt je
Kennzahl, was gezählt ist — beim Strom der Gesamtverbrauch des Geräts, bei der
Arbeitszahl nur die Heizung. Bisher stand unter beiden derselbe Satz. **Es
ändert sich keine Zahl.**

**Der Stundenverlauf trennt Heizen und Warmwasser**

Misst du an deiner Wärmepumpe die Leistung für *Heizen* und *Warmwasser*
getrennt und lässt *Leistung gesamt* leer, zeichnet *Cockpit → Live* seit jeher
**zwei** Flächen. Einen Klick weiter, im Stundenverlauf von *Cockpit → Tag*, war
daraus **eine** graue Fläche geworden — obwohl die Aufteilung in derselben
Antwort danebenstand. Jetzt siehst du dort dieselben zwei Flächen, in denselben
Farben (Heizen rot, Warmwasser blau) und unter denselben Namen.

Die Aufteilung **ersetzt** die alte Fläche, sie liegt nicht darauf: Die Höhe des
Stapels bleibt gleich, deine Energiebilanz ändert sich nicht. Hast du zusätzlich
einen kWh-Zähler am Gerät und weicht er vom Leistungspfad ab, steht die Differenz
als *„Wärmepumpe (übrige)"* daneben — sichtbar statt still. Liegt der Zähler
umgekehrt **unter** der Summe der beiden Leistungsreihen, teilt eedc den **Zähler**
nach deren Form auf: Der Zähler sagt, wie viel es war, die beiden Leistungsreihen
sagen, wie es sich verteilt. So bleibt die Höhe des Stapels in jedem Fall deine
gemessene Menge.

Und im Live-Bild verschwindet ein Widerspruch: Über den beiden gezeichneten
Flächen stand bisher der Satz *„Nicht dargestellt (kein HA-Leistungssensor)"* —
für ein Gerät, das direkt darunter zu sehen war.

**Betrifft dich das?** Nur mit getrennten Leistungssensoren für Heizen und
Warmwasser und ohne *Leistung gesamt*.
**Was du tun musst:** nichts. Es ändert sich keine Zahl.

**Wärme/Klima-Verlauf: nach Betriebsart oder nach Funktion**

Pflegst du **getrennte Stromzähler für Heizen und Warmwasser**, gab es diese
Aufteilung bisher nur als Tagessumme — der Verlauf stapelte ausschließlich nach
*Betriebsart*. Über dem Verlauf steht jetzt ein Umschalter, und die zweite Sicht
zeigt dir je Stunde *Heizen · Warmwasser · Übriger Strom*.

Beides zusammen in einen Balken zu legen wäre falsch, und das ist der Grund für
den Umschalter: Die **Betriebsart**-Zähler sind Ausschnitte deines Stroms (der
Rest heißt *nicht aufgeteilt*), die **Funktions**-Zähler sind Summanden (Heizen +
Warmwasser + Übriger Strom = Gesamtstrom). eedc zeigt deshalb immer genau eine
der beiden Familien und schreibt im Titel, welche.

Dazu ein Punkt, der oft für Verwirrung sorgt: Ein **Betriebsart**-Zähler kann
Warmwasser gar nicht abtrennen — eedc bietet solche Zähler für Heizen, Kühlen,
Lüften und Entfeuchten an, nicht für Warmwasser. Bei einem solchen Gerät steckt
der Warmwasser-Strom im Segment *Heizen*. Wer die Trennung sehen will, braucht
die getrennten Funktions-Zähler.

**Betrifft dich das?** Nur mit getrennten Stromzählern für Heizen/Warmwasser.
Ohne sie erscheint der Umschalter nicht.
**Was du tun musst:** nichts. Voreingestellt bleibt die gewohnte Sicht nach
Betriebsart; die Linien für Wärme, Kälte und Außentemperatur stehen in beiden.

**Eine Arbeitszahl über Gerätegrenzen verschwindet — und sagt warum**

Hast du zwei Wärmepumpen und misst an der einen die Wärme, an der anderen den
Strom, stand in *Cockpit → Monat* und *Jahr* trotzdem eine Arbeitszahl — aus
zwei Geräten zusammengesetzt und deshalb keine. eedc hat bis jetzt gezählt, ob
**gleich viele** Geräte beide Seiten tragen; „eines hier, eines dort" ging
durch. Jetzt vergleicht es, ob es **dieselben** sind.

Dasselbe galt über die Zeit: Wer seinen Stromzähler erst mitten im Jahr in
Betrieb genommen hat, sah eine Jahreszahl aus der Wärme aller Monate und dem
Strom der gemessenen — sie ist jetzt weg, mit dem Satz „Wärme und Strom stammen
aus verschiedenen Monaten". Im Komponenten-Hub steht derselbe Satz.

Denselben Satz liest du jetzt auch an der einzelnen Zeile *Arbeitszahl · Heizen* oder
*· Warmwasser* — vorher hieß es dort „von verschiedenen Geräten", obwohl du nur eines
hast. Die Zahl war schon vorher gesperrt, richtig gesperrt; nur die Begründung stimmte
nicht.

Und in der Gegenrichtung **erscheinen** zwei Zahlen, die zu Unrecht fehlten: bei
einer Anlage mit einem Sommermonat ohne gemessene Wärme und bei einem
Zweitgerät, das nur kühlt.

**Betrifft dich das?** Nur mit mehreren Wärmepumpen oder mit Lücken auf einer
der beiden Seiten. Eine Anlage, bei der Wärme und Strom vollständig vom selben
Gerät kommen, ändert sich nicht.
**Was du tun musst:** Steht der neue Satz bei dir, sagt dir *Komponenten →
Wärme/Klima* je Gerät, welche Seite fehlt — der Block verlinkt dorthin. Eine
Kaskade oder mehrere Wärmepumpen an **einem** gemeinsamen Zähler trägst du als
**ein** Gerät ein; getrennt erfasst kann eedc nicht wissen, dass ihre Zähler
zusammengehören.

**Warum die Wärmepumpe im Tagesverlauf nur eine Fläche ist**

Hast du deiner Wärmepumpe *Leistung gesamt* **und** *Leistung Heizen* /
*Leistung Warmwasser* zugeordnet, wertet eedc die beiden feinen Felder im
Verlauf nicht aus — die Aufteilung entsteht nur ohne die Gesamtleistung.
Bisher stand das nirgends. Jetzt sagt es dir die Zuordnungs-Fläche direkt an
den betroffenen Feldern.

Es ist ein Hinweis, keine Fehlermeldung: Beide Zuordnungen sind richtig. Die
Gesamtleistung ist der vollständige Wert deines Geräts, die getrennten Felder
sind die feinere Auskunft. Was du behältst oder entfernst, entscheidest du.

**Betrifft dich das?** Nur mit beiden Zuordnungen an derselben Wärmepumpe.
**Was du tun musst:** nichts. Mengen und Kennzahlen ändern sich nicht.

**Wärme/Klima: die Detail-Liste je Funktion**

Unter deiner Wärmepumpe steht jetzt je Funktion beisammen, woraus ihre
Arbeitszahl entsteht — *Heizen*: Strom, Heizwärme, Arbeitszahl; dasselbe für
*Warmwasser* und *Kühlen*. Mit einem Kältemengenzähler steht dort erstmals die
**Kälte** als Zahl, auch im Jahr.

Der Balken „Wärme-Aufteilung" ist dafür entfallen — seine Zahlen stehen jetzt in
den Gruppen. Der Balken nach **Betriebsart** bleibt; misst du Heiz- und
Warmwasser-Strom getrennt, heißt er „Strom-Aufteilung nach Betriebsart", weil
seine Menge „Heizen" dann eine andere ist als die der Funktion.

**Betrifft dich das?** Ja, wenn du eine Wärmepumpe oder Klimaanlage erfasst.
**Was du tun musst:** nichts. Hattest du *Strom-Aufteilung* geparkt, bleibt die
neue Liste geparkt.

**Die Kälte bekommt im Wärme/Klima-Verlauf eine eigene Linie**

Wer einen Kältemengenzähler hat, sieht die abgegebene Kälte jetzt im Verlauf —
je Stunde in *Cockpit → Tag*, je Tag im Monat, je Monat im Jahr. Sie hat ihre
eigene Farbe und steht neben der Wärme, nie in ihr. Mit Zählern je Innengerät
zählt eedc deren Summe; ein Zähler am ganzen Gerät geht vor.

Lässt sich im Tag ein Teil einer Menge keiner Stunde zuordnen, steht er unter
dem Verlauf — getrennt nach Strom, Wärme und Kälte.

**Betrifft dich das?** Nur mit einem Kältemengenzähler.
**Was du tun musst:** nichts.

**Arbeitszahl Kühlen jetzt auch am einzelnen Tag**

Wer einen Kältemengenzähler hat, sah die Arbeitszahl Kühlen bisher nur im Monat,
im Jahr und im Komponenten-Hub. In *Cockpit → Tag* stand an ihrer Stelle, dass die
Kältemenge nur monatlich gezählt wird. Jetzt rechnet der Tag dieselbe Zahl:
Kältemenge des Tages geteilt durch den Kühlstrom des Tages.

Das klappt auch mit einem Kältemengenzähler **je Innengerät** — eedc zählt ihre
Summe. Hast du zusätzlich einen Zähler am ganzen Gerät, gilt dieser.

Meldet dein Kältemengenzähler an einem Tag null, obwohl Kühlstrom floss — etwa
weil das Gerät im Kühlmodus stand und pausierte —, steht dort jetzt
**„keine Kälte abgegeben in diesem Zeitraum"**.

**Betrifft dich das?** Nur mit einem Kältemengenzähler. Ohne ihn — das ist der
Normalfall — steht wie bisher „kein Kältemengenzähler zugeordnet".
**Was du tun musst:** nichts.

**Strom-Aufteilung am Tag: kein Leerlauf mehr, der keiner ist**

Wer seiner Wärmepumpe oder Klimaanlage eigene Zähler je Betriebsart zugeordnet
hat, sah in *Cockpit → Tag* manchmal einen Anteil **„Nicht aufgeteilt"**, obwohl
das Gerät die ganze Zeit geheizt hat — oder die Aufteilung fehlte an einzelnen
Tagen ganz.

Der Grund war ein Versatz von einer Stunde: Den Tagesstrom des Geräts rechnete
eedc von 23 Uhr des Vortags bis 23 Uhr, die Betriebsart-Zähler von Mitternacht
bis Mitternacht. Jetzt liest eedc beide im selben Zeitfenster.

**Betrifft dich das?** Wer Betriebsart-Zähler zugeordnet hat und eedc als
Home-Assistant-Add-on nutzt.
**Was du tun musst:** nichts. Die Tagesbalken stimmen beim nächsten Öffnen.

Dieselbe Stunde Versatz steckte auch in der **Tages-Arbeitszahl**: Wärme und
Strom kamen aus zwei verschiedenen Zeiträumen, und je nach Tag stand die Zahl
zu hoch oder zu niedrig. Jetzt rechnet der ganze Wärmepumpen-Block eines Tages
in einem Zeitraum — Strom, Wärme und Arbeitszahl. Wer einen
Wärmemengenzähler hat, sieht die Tageswerte dadurch leicht verändert;
Monats- und Jahreswerte bleiben, wie sie sind.

**Wärme/Klima-Verlauf jetzt auch am Tag — je Stunde**

In *Cockpit → Tag* zeigt der Wärme/Klima-Block jetzt denselben Verlauf wie
Monat und Jahr, nur je Stunde: den Strom nach Betriebsart gestapelt, darüber
die gemessene Wärme und die Außentemperatur. So siehst du, wann geheizt,
gekühlt oder Warmwasser gemacht wurde.

Die Stunden ergeben zusammen genau die Aufteilung darunter. Eine Arbeitszahl
je Stunde gibt es bewusst nicht — Wärme und Strom derselben Stunde gehören
nicht zusammen, belastbar wird die Zahl erst über den Tag.

**Betrifft dich das?** Jeden mit Betriebsmodus-Sensor, Betriebsart-Zählern oder
Wärmemengenzähler an einer Wärmepumpe oder Klimaanlage.
**Was du tun musst:** nichts.

**Arbeitszahl je Funktion: sichtbar, sobald sie sauber ist**

Wer eine Wärmepumpe **und** eine Klimaanlage betreibt, sah im Cockpit bei
*Arbeitszahl · Heizen* und *· Warmwasser* nur Striche — mit dem Hinweis
„Wärmepumpe und Klimaanlage in einer Zahl". Im Komponenten-Hub standen für
dieselben Geräte längst richtige Werte.

Der Grund war eine zu grobe Sperre. Richtig ist: Die **anlagenweite Gesamtzahl**
vermischt tatsächlich zwei verschiedene Geräte — sie bleibt gesperrt. Aber eine
Split-Klimaanlage macht kein Warmwasser, und ihr Stromverbrauch zählt zu keiner
einzelnen Funktion. Heizen und Warmwasser waren also reine
Wärmepumpen-Größen und hätten von Anfang an dastehen können.

Ab jetzt entscheidet eedc **je Funktion**: Stammen Wärme und Strom dieser einen
Funktion von denselben Geräten, erscheint ihre Arbeitszahl. Sonst steht dort
weiterhin der Grund.

**Betrifft dich das?** Jeden mit mehr als einem Wärme-/Klimagerät.
**Was du tun musst:** nichts.

Und wo eine Zahl weiterhin fehlt, weil sie wirklich mehrere Geräte vermischt,
steht jetzt ein **Link zu *Komponenten → Wärme/Klima*** darunter — dort rechnet
eedc je Gerät. ⚠ Der Link erscheint nur, wenn dort auch wirklich etwas steht:
Fehlt der Wärmemengenzähler oder hast du eine Abgrenzungs-Störung gepflegt,
schweigt der Hub aus demselben Grund, und dann schicken wir dich nicht hin.

⚠ **Wo eedc weiterhin schweigt:** wenn du eine *Abgrenzungs-Störung* gepflegt
hast (Heizstab auf dem Wärmepumpen-Zähler, zweiter Erzeuger am Wärmekreis).
Diese Angabe sagt nicht, welche Funktion betroffen ist — also gibt eedc keine
frei. Das ist bewusst so.

---

**Eine Arbeitszahl, die zu hoch war, verschwindet**

Beim Bau der Regel oben ist ein Fehler aufgefallen, den niemand gemeldet hatte.
Wer neben der Heizungs-Wärmepumpe eine **Brauchwasser-Wärmepumpe** betreibt,
bekam eine Warmwasser-Arbeitszahl, die die Wärme **beider** Geräte durch den
Strom **eines** Geräts teilte. An einer nachgestellten Anlage kam so 4,75
heraus, wo gar keine Zahl hätte stehen dürfen.

Der Fall rutschte durch jede bisherige Prüfung: Beide Geräte sind Wärmepumpen,
beide melden Wärme — es sah unauffällig aus. Jetzt steht dort *„Nutzenergie und Strom
dieser Funktion stammen von verschiedenen Geräten"*.

**Betrifft dich das?** Nur mit zwei wärmemeldenden Geräten, von denen eines
seinen Strom nicht getrennt nach Funktion misst.
**Was du tun musst:** nichts — aber wenn du dir die Zahl notiert hattest: sie
war zu hoch, nicht die neue Leerstelle ist der Fehler.

---

**Wärme/Klima im Jahr: endlich zu sehen, WANN etwas passiert ist**

Der Wärme/Klima-Block unter *Cockpit → Jahr* zeigte bisher nur Summen — wie viel
Strom, wie viel Wärme, wie sie sich aufteilen. Wann im Jahr das passiert ist,
stand nirgends.

Jetzt steht dort ein **Verlauf über die Monate**: unten der Strom, gestapelt nach
Betriebsart (Heizen, Warmwasser, Kühlen und, falls du sie erfasst, Lüften und
Entfeuchten), darüber die **gemessene Wärme** als Linie. Ein Klick in die Legende
blendet eine Reihe aus, wenn sie stört.

Der Sinn liegt in der Kombination: Ein reiner Stromverlauf sagt dir, wann viel
verbraucht wurde. Erst Strom **und** Wärme im selben Bild zeigen, ob ein
verbrauchsstarker Monat auch entsprechend viel Wärme gebracht hat — oder eben
nicht.

**Die Wärmelinie zeigt nur Gemessenes.** Wenn eedc die Wärme mangels
Wärmemengenzähler aus *Strom × Arbeitszahl* schätzt, bleibt die Linie dort
unterbrochen. Das ist Absicht: Eine geschätzte Wärme ist immer ein festes
Vielfaches des Stroms und hätte haargenau die Form der Fläche darunter — sie
sähe aus wie eine zweite Messung, ohne eine zu sein. Die geschätzte Menge steht
weiterhin in der Kachel, mit dem Vermerk, woher sie kommt.

**Betrifft dich das?** Jeden mit Wärmepumpe oder Klimaanlage.
**Was du tun musst:** nichts. Der Block ist wie jeder andere verschiebbar,
fokussierbar und parkbar.

⚠ **Zwei Dinge, die dir auffallen könnten.** Steht unter dem Verlauf
*„Aufgeteilte Menge 30 von 284 kWh"*, dann beschreibt der Stapel nur die Geräte,
bei denen eedc die Betriebsart erkennt — die Kachel darüber zählt alle. Und wer
gar keine Betriebsart erfasst, sieht **keinen** Stapel statt einer Reihe von
Nullen.

⭐ **Und die Außentemperatur liegt als zweite Linie darüber** — mit eigener
Skala rechts, ein Klick in die Legende blendet sie aus. Sie ist der Schlüssel
zum Einordnen: Ein kalter Monat braucht mehr Strom, ohne dass deine Anlage
schlechter arbeitet. Ohne diese Linie sieht ein kalter Januar aus wie ein
Effizienzproblem.

Die Werte kommen aus eedcs **eigenen Messreihen** — den Stundenwerten, und wo
die nicht mehr da sind (älter als zwei Jahre), aus dem gespeicherten Tages-Minimum
und -Maximum. Kein zusätzlicher Wetterabruf, keine Pflege nötig. Monate ohne
Messreihe lassen die Linie aussetzen, statt sie auf 0 °C zu ziehen.

---

**Wärme/Klima im Monat: derselbe Verlauf, nur Tag für Tag**

Was der Jahres-Block über die Monate zeigt, zeigt der Monats-Block jetzt über die
**Tage**: unten der Strom, gestapelt nach Betriebsart, darüber die gemessene
Wärme als Linie, dazu die Außentemperatur auf der rechten Skala.

Der Gewinn ist ein anderer als im Jahr. Eine Monatssumme sagt dir, *wie viel*
zusammengekommen ist — der Tagesverlauf sagt dir, *woran es lag*: an welchen
Tagen die Anlage überhaupt lief, wie sie auf einen Kälteeinbruch reagiert hat,
und ob die drei kalten Tage am Monatsanfang den ganzen Verbrauch erklären.

Die Tageswerte kommen aus denselben Wärmemengenzählern, aus denen *Cockpit → Tag*
rechnet. Derselbe Tag zeigt an beiden Orten dieselbe Zahl.

**Auch hier gilt: nur gemessene Wärme.** Tage ohne Wärmemengenzähler lassen die
Linie aussetzen. Und Tage, an denen eedc keine Betriebsart erkennen konnte,
fehlen im Stapel, statt als Nullbalken dazustehen — sonst sähe ein Tag ohne
Erkennung aus wie ein Tag ohne Betrieb.

**Betrifft dich das?** Jeden mit Wärmepumpe oder Klimaanlage.
**Was du tun musst:** nichts.

---

**Dynamischer Strompreis: Tag und laufender Monat rechnen jetzt mit deinen echten Stundenpreisen**

Wer einen dynamischen Tarif hat (Tibber, aWATTar, EPEX), sah in *Cockpit → Tag*
und im laufenden Monat den **festen** Preis aus den Stammdaten — obwohl eedc
deine tatsächlichen Stundenpreise längst mitschreibt.

Falsch gerechnet war das nicht: Der Preis in den Stammdaten ist der, den du
selbst gepflegt hast, und bis zum Monatsabschluss war er die einzige Zahl, die
eedc benutzt hat. **Es war nur die schlechtere von zwei verfügbaren.**

Ab jetzt gilt diese Reihenfolge:

1. **Dein abgerechneter Ø** aus dem Monatsabschluss — er schlägt alles.
2. Sonst der **Ø deiner gemessenen Stundenpreise**, gewichtet nach dem
   Verbrauch der jeweiligen Stunde.
3. Sonst dein **Zeittarif** (HT/NT), über deinen Netzbezug gewichtet.
4. Sonst der **Preis aus den Stammdaten**.

**An der Mechanik nach dem Abschluss ändert sich nichts:** Trägst du deinen
abgerechneten Ø ein, gilt er rückwirkend für jeden Tag des Monats — damit die
Summe der Tage den Monat trifft. Der Wert springt dabei beim Abschluss wie
bisher, nur weniger weit: Vorher stand dort schon ein gemessener statt eines
geschätzten Preises.

> ⛔ **Aufgehoben mit v4.0.46 (17. September 2026):** Seitdem gilt *„Tage sind
> Messung, Monate sind Abrechnung"* — ein später eingetragener Monats-Ø ändert
> den Monatsbetrag, deine Tage bleiben, wie sie gemessen wurden. Die Summe der
> Tage kann deshalb vom Monat abweichen; das ist gewollt. Siehe den Abschnitt zu
> v4.0.46 weiter oben.

**Betrifft dich das?** Jeden mit dynamischem Strompreis-Sensor.
**Was du tun musst:** nichts.
**Was du merken wirst:** Kosten, Ersparnis und Netto-Ertrag für noch nicht
abgeschlossene Monate werden genauer — und weichen von dem ab, was bisher
dastand.


*Gemeldet von OB73-gif ([#412](https://github.com/supernova1963/eedc-homeassistant/issues/412)).*
---

**Und die Kachel sagt jetzt, woher ihr Preis kommt**

Unter *Ø-Preis Netz* steht in der Rechnung, welche der vier Quellen gegriffen
hat — beim gemessenen Ø auch, aus wie vielen Stunden des Monats er stammt. Im
laufenden Monat sind das zwangsläufig wenige, und das sollst du sehen können.

---

**Das Feld für deinen abgerechneten Ø-Preis erscheint jetzt dort, wo es gebraucht wird**

Im Monatsabschluss gibt es ein Feld für deinen abgerechneten
Durchschnittspreis. Es erschien bisher nur, wenn in den Stammdaten deines
Stromtarifs die Vertragsart auf „dynamisch" stand.

Jetzt erscheint es zusätzlich in **jedem Monat, für den eedc Stundenpreise
mitgeschrieben hat** — also genau dort, wo eedc seit dieser Version mit einem
gemessenen Ø rechnet. Denn wo gemessen wird, sollst du deinen tatsächlich
abgerechneten Wert danebenstellen können; er hat immer Vorrang.

**Betrifft dich das?** Jeden mit dynamischem Strompreis-Sensor.
**Was du tun musst:** nichts — aber du *kannst* jetzt für jeden gemessenen
Monat deinen Abrechnungswert nachtragen.

---

**Die Anzeige stockt nicht mehr, wenn eedc eine Datenlücke nachholt**

Fehlt eedc für einen Tag ein Zählerstand, holt es ihn aus der
Home-Assistant-Langzeitstatistik nach und merkt ihn sich — beim nächsten Mal ist
er da. Diese Abfrage lief bisher im selben Arbeitsstrang wie die Oberfläche:
Bei mehreren Lücken hintereinander stand die App so lange, bis alle geholt waren.

Jetzt läuft sie daneben. **Es ändert sich keine Zahl** — nur die Zeit, die eine
Seite mit Lücken zum Öffnen braucht.

**Betrifft dich das?** Jeden, dessen Sensoren mal ausgefallen sind oder der einen
Zähler erst später zugeordnet hat.
**Was du tun musst:** nichts.

---

**Ein Zähler, der null meldet, ist kein fehlender Zähler**

Wer Heizwärme und Warmwasser getrennt misst, sah unter *Cockpit → Tag* an einem
Tag ohne Heizbetrieb den Hinweis *„kein Wärmemengenzähler zugeordnet"* — obwohl
der Zähler zugeordnet ist und völlig korrekt null meldet. Im September heizt eine
Wärmepumpe nun einmal nicht. Der Melder hat daraufhin seine Zuordnung durchsucht
und nichts gefunden, weil dort nichts zu finden war.

Jetzt steht dort **„kein Heizbetrieb in diesem Zeitraum"** — genau der Satz, den
die Kühlseite schon immer benutzt. Dass auf dem Stromzähler trotzdem etwas steht,
ist Standby und Umwälzung, kein misslungenes Heizen.

**Betrifft dich das?** Jeden, der Wärme getrennt nach Heizen und Warmwasser misst.
**Was du tun musst:** nichts. ⚠ **Wer wirklich keinen Wärmemengenzähler hat,
bekommt weiterhin den Hinweis auf die fehlende Zuordnung** — der geht nicht
verloren. In *Monat* und *Jahr* bleibt die alte Formulierung; dort werden die
Werte vorher zusammengezählt, und dann lassen sich die beiden Fälle nicht mehr
unterscheiden.

*Gemeldet von dietmar1968 im simon42-Forum.*

---

**Der Browser füllt Suchfelder nicht mehr von sich aus aus**

**Betrifft dich das?** Jeden, dessen Browser sich Eingaben merkt.

**Was war:** Mit 4.0.44 hat die Suche in den Einstellungen ein eigenes ✕ zum Leeren bekommen.
Für den Melder, dessen Bericht dazu geführt hatte, war das Feld damit trotzdem nicht
loszuwerden: Sein Browser hatte sich den Begriff gemerkt und setzte ihn nach **jedem** Löschen
sofort wieder ein. Am Ende half nur, das automatische Ausfüllen im Browser selbst abzuschalten.
Der Grund, warum das ausgerechnet hier so unangenehm ist: Ein automatisch eingesetzter Begriff
steht in einem Filterfeld genauso da wie ein getippter — die Liste darunter ist leer, und die
Seite ist von einer kaputten Seite nicht mehr zu unterscheiden. In einem Feld, in das du Daten
einträgst, ist automatisches Ausfüllen eine Hilfe; in einem Feld, das eine Liste verengt, ist es
eine Sackgasse.

**Was jetzt:** Alle Such- und Filterfelder sagen dem Browser, dass sie nicht ausgefüllt werden
sollen: die Suche in den Einstellungen, die Sensor- und Gateway-Auswahl unter *Datenquellen* und
die beiden Filter der Protokollansicht. Das PIN-Feld der Einstellungssperre ist bewusst
ausgenommen — dort soll dein Passwortmanager weiterhin helfen dürfen.

**Was du tun musst:** nichts. ⚠ **Eine Einschränkung, die dazugehört:** Ob ein Browser sich
daran hält, entscheidet er selbst — es gibt dafür keine Garantie, nur die vorgesehene Angabe,
und wir haben es nicht in jedem Browser nachgemessen. Wenn dein Browser weiterhin ausfüllt,
bleibt der Weg über seine eigenen Einstellungen.

*Gemeldet von Radiocarbonat im simon42-Forum.*

### Jedes Feld sagt jetzt, wo sein Wert erscheint

**Betrifft dich das?** Ja, wenn du unter *Einstellungen → Datenquellen* Sensoren
zuordnest.

**Was war:** Du hast einen Zähler zugeordnet, und danach stellte sich die Frage,
die niemand beantwortete: *Wofür eigentlich?* Die Fläche sagte, was in ein Feld
gehört — nicht, wo der Wert danach auftaucht.

**Was jetzt:** Klick auf das Info-Symbol neben einem Feld, und dort steht
zusätzlich eine Zeile:

> **Ausgewertet in:** Cockpit → Monat · Komponenten → Wärmepumpe · HA-Sensoren

Dieselbe Angabe findest du in der [Sensor-Referenz](SENSOR-REFERENZ.md) als
eigene Spalte.

**Und das ist mehr als ein Satz:** Damit eedc ihn schreiben kann, führt es jetzt
eine vollständige Liste *Feld → Auswertung* — und prüft sie bei jedem Bau gegen
die Felder, die die Fläche anbietet. Ein Feld, das nirgends ankommt, fällt damit
auf, **bevor** es bei dir landet. Genau so ist die Korrektur unten gefunden
worden.

### Eine gemessene Wärme, die nirgends ankam

**Betrifft dich das?** Ja, wenn du an einer Klimaanlage oder Wärmepumpe die
Felder *Nutzenergie Heizbetrieb*, *Nutzenergie Lüftbetrieb* oder *Nutzenergie
Entfeuchtungsbetrieb* zugeordnet hast.

**Was war:** Diese drei Felder ließen sich seit August zuordnen — und **kein
einziger** Wert daraus erschien irgendwo. Wer die abgegebene Wärme seiner
Multisplit-Anlage je Innengerät maß, sah im Komponenten-Hub *Heizwärme 0* und
darunter als Grund *„kein Wärmemengenzähler zugeordnet"*. Dieser Satz war nicht
nur nutzlos, er war falsch: Der Zähler war zugeordnet.

**Was jetzt:**

- **Nutzenergie Heizbetrieb ist die Heizwärme deines Geräts.** Hast du am Gerät
  keinen eigenen Wärmemengenzähler (*Heizwärme* bzw. *Wärme gesamt*), rechnet
  eedc mit ihr — in *Cockpit → Monat und Jahr*, im Komponenten-Hub, in Ersparnis,
  CO₂ und den HA-Sensoren. Mehrere Innengeräte werden summiert; ein Wert am Gerät
  schlägt die Summe seiner Innengeräte und wird nie dazuaddiert.
- **Nutzenergie Lüften und Entfeuchten** stehen als eigene **Mengenzeile** neben
  ihrem Strom — im Hub und im Wärme/Klima-Block, und nur, wenn ein Zähler etwas
  gemeldet hat.

⛔ **Eine Kennzahl bekommen Lüften und Entfeuchten weiterhin nicht**, und sie
zählen in keine Wärmesumme: Sie erzeugen keinen Nutzen, den eedc bewerten könnte.
Was sich ändert, ist nur, dass ihre Zahl jetzt irgendwo steht.

**Was du tun musst:** nichts. Pflegst du die Felder nicht, ändert sich für dich
gar nichts.

### Arbeitszahl Heizen und Warmwasser stehen jetzt auch im laufenden Monat

**Betrifft dich das?** Ja, wenn du Heizung und Warmwasser mit **getrennten
Stromzählern** misst und *Cockpit → Monat* für den **laufenden** Monat aufmachst.

**Was war:** Unter dem Block stand den ganzen Monat lang *„Arbeitszahl Heizen ·
Arbeitszahl Warmwasser — Strom nicht getrennt je Funktion gemessen → Getrennte
Strommessung einschalten und beide Zähler zuordnen"* — ein Rat, den du längst
befolgt hattest. Zwei Zeilen darüber zeigte die Tabelle *Zahlen je Gerät* genau
diese beiden Arbeitszahlen. Der Grund: Die **anlagenweiten** Werte kamen bisher
nur aus der gespeicherten Monatszeile, und die entsteht erst mit dem
Monatsabschluss — einen automatischen gibt es nicht.

**Was jetzt:** Sie entstehen aus **denselben Gerätewerten**, aus denen die
Tabelle und der Verlauf daneben schon gespeist werden. Heizwärme,
Warmwasser-Wärme, Strom Heizen und Strom Warmwasser stehen damit ab dem ersten
gemessenen Tag, und die beiden Arbeitszahlen ebenso.

⚠ **Bei mehreren Geräten kann trotzdem ein Grund stehen — und er ist der
zutreffende.** Eine gemeinsame Arbeitszahl je Funktion gibt es nur, wenn Wärme
und Strom derselben Funktion von **denselben** Geräten kommen. Misst ein zweites
Gerät seine Wärme mit einem gemeinsamen Zähler oder trennt es seinen Strom
nicht, steht dort *„Nutzenergie und Strom dieser Funktion stammen von
verschiedenen Geräten"* — mit dem Weg in den Komponenten-Hub, der jedes Gerät
für sich zeigt. Die Zahlen je Gerät bleiben davon unberührt.

**Was du tun musst:** nichts. Werte, die du selbst gepflegt oder importiert
hast, gewinnen unverändert.

### Cockpit → Tag prüft jetzt dasselbe wie Cockpit → Monat

**Betrifft dich das?** Ja, wenn du **mehrere** Wärmepumpen oder eine
Brauchwasser-Wärmepumpe hast und *Cockpit → Tag* aufmachst.

**Was war:** Im Tag standen *Arbeitszahl Heizen* und *Arbeitszahl Warmwasser*
auch dort, wo Wärme und Strom einer Funktion von **verschiedenen** Geräten
stammen — die Zahl bedeutet dann nichts. *Cockpit → Monat* sagte für dieselbe
Anlage längst, warum es sie nicht gibt; der Tag holte diese Prüfung aus der
gespeicherten Monatszeile, und die gibt es im laufenden Monat nicht.

**Was jetzt:** Der Tag prüft an seinen **eigenen** Gerätewerten — dieselbe
Rechnung wie der Monat, eine Zeitebene tiefer. Wo es sich deckt, steht die Zahl;
wo nicht, der Grund samt Weg in den Komponenten-Hub.

⭐ **Eine Brauchwasser-Wärmepumpe blockiert dabei nichts mehr.** Sie hat nur eine
Funktion — ihr **ganzer** Strom ist Warmwasser-Strom, auch ohne getrennte
Zähler. eedc rechnet ihn jetzt auch anlagenweit als solchen: Eine Anlage aus
Wärmepumpe und Brauchwasser-WP bekommt ihre *Arbeitszahl Warmwasser* aus Wärme
**und** Strom beider Geräte. ⚠ Für eine Klimaanlage gilt das nicht — sie kühlt
auch, ihr Strom gehört nicht ganz zum Heizen.

⭐ **Und im Kasten *Was noch möglich wäre* steht je Größe genau eine Auskunft** —
die mit dem Gerätenamen. Vorher standen dort zwei Zeilen für dieselbe Größe, und
die allgemeinere empfahl etwas an einem Gerät, an dem es nichts zu tun gibt.

**Was du tun musst:** nichts. ⚠ Im Tag kann jetzt ein Grund stehen, wo vorher
eine Zahl stand — sie war nicht belastbar, und es ist derselbe Grund, den
derselbe Monat nach seinem Abschluss nennt.

### Der erste Tag und der heutige zeigen jetzt Zahlen

**Betrifft dich das?** Ja, wenn du *Cockpit → Tag* am Tag der Zuordnung oder für
**heute** aufmachst — und jeden, dessen Wärmepumpe einen Gesamt-Stromzähler hat,
der an einem Tag einmal nichts liefert.

**Was war:** Ein Tageswert entsteht aus **zwei** Zählerständen — einem zum
Tagesanfang, einem zum Tagesende. Am ersten Tag nach einer Zuordnung fehlt der
um 0 Uhr, heute fehlt der um 24 Uhr. Die Folge: keine Zahlen je Gerät, keine
Arbeitszahl, keine Aufteilung — und daneben zwei Sätze, die nicht stimmten,
*„Arbeitszahl · kein Stromverbrauch erfasst"* und *„Wärme erzeugt · für diesen
Tag keine Zählerstände"*, während über ihnen eine Strommenge stand.

**Was jetzt:** eedc misst **ab dem ersten** bzw. **bis zum letzten** Stand des
Tages und schreibt es unter die Strom-Kachel — *„gemessen ab 11:30 Uhr"*,
*„gemessen bis 05:00 Uhr"*. Die Zahlen sind wieder da, und man sieht, worauf sie
sich beziehen.

⛔ **Hochgerechnet wird nichts.** Es ist die Menge des gemessenen Zeitraums, nicht
eine auf 24 Stunden gestreckte Schätzung — deshalb die Uhrzeit daneben.

⛔ **Ein Zähler, der an diesem Tag zurückgesprungen ist, bekommt das nicht:** Dort
sagt eedc weiterhin nichts, statt eine kleinere, ebenso falsche Zahl zu bilden.
Und liegt an einem Tag **gar kein** Stand vor, bleibt der bisherige Satz.

**Was du tun musst:** nichts.

### Betriebsart-Zähler zählen jetzt auch als Strommenge

**Betrifft dich das?** Ja, wenn du an einer Split-Klimaanlage **nur** Zähler je
Betriebsart zugeordnet hast (Heizen · Kühlen · Lüften · Entfeuchten) — ohne
Gesamt-Stromzähler und ohne getrennte Zähler für Heizen und Warmwasser.

**Was war:** eedc rechnete für dieses Gerät **0 kWh**. Keine Kosten, kein CO₂,
keine Arbeitszahl, kein Tageswert — obwohl die Zähler zugeordnet waren und die
Datenquellen-Fläche daneben behauptete, das Feld werde ausgewertet.

**Was jetzt:** Die Menge deines Geräts ist die **Summe seiner gemessenen
Betriebsart-Ströme** — überall, wo eine Menge gebraucht wird. Es gilt derselbe
Satz wie für alle anderen Zähler: *Ein Zähler, der misst, ist die einzige
Messung, die es gibt.*

⛔ **An der Reihenfolge ändert sich nichts:** Ein Gesamtzähler bleibt die Menge,
und gepflegte Zähler für *Strom Heizen* / *Strom Warmwasser* gehen der Aufteilung
nach Betriebsart weiterhin vor.

⭐ **Dazu eine zweite Korrektur an derselben Stelle:** Wer getrennte Zähler für
Heizen und Warmwasser **und** einen Kühlzähler hat, sah im **Tag** bisher nur die
beiden Funktionszähler — der gemessene Kühlstrom fehlte in Tagesbilanz, Kosten
und CO₂. Der Monat hat ihn immer mitgezählt; jetzt tut es der Tag auch.

**Was du tun musst:** nichts.

---

## v4.0.44 — 9. September 2026

**Ein halber Wetterabruf ergibt keine Tagesprognose mehr — der Sensor sagt „unbekannt"**

eedc holt die Sonnenprognose nicht einmal für die ganze Anlage, sondern **je Ausrichtung
getrennt** — für ein Ost-West-Dach also zweimal, für eine zusätzliche kleine Anlage noch
einmal. Wenn einer dieser Abrufe scheiterte, weil der Wetterdienst kurz nicht antwortete,
rechnete eedc bisher mit dem weiter, was da war. Übrig blieb dann die Prognose der übrigen
Flächen allein — bei einer 20-kWp-Anlage mit 1,7-kWp-Zweitdach also knapp acht Prozent des
richtigen Werts. Der HA-Sensor *PV-Prognose heute* stand damit für eine volle Stunde auf
einem viel zu kleinen Wert und erholte sich beim nächsten Versand von selbst.

Jetzt gibt eedc in so einem Fall **keine Zahl mehr aus**. In Home Assistant steht dann
**„unbekannt"**, und beim nächsten Versand ist der vollständige Wert wieder da. Eine
Prognose, der eine ganze Dachfläche fehlt, ist keine kleinere Prognose — sie ist eine
falsche. Der Grund steht im Log.

**Betrifft dich das?** Nur, wenn deine Anlage **mehrere Ausrichtungen** hat. Bei einer
einzigen Fläche konnte der Fall nie auftreten. ⚠ **Was du tun musst:** Wenn du eine
Automation auf einen Prognose-Sensor gebaut hast — Speicher laden, Wallbox freigeben,
Wärmepumpe takten —, sollte sie den Zustand **„unbekannt"** abfangen und in dem Fall nichts
tun, statt mit einer 0 zu rechnen. Deine gemessene Erzeugung ist davon nicht berührt, die
hängt an keiner Prognose.

*Gemeldet von Knallfrosch im simon42-Forum.*

---

**Eine Klimaanlage, die nur gekühlt hat, bekommt keinen Heizwärme-Vorschlag mehr**

Wenn du im Monatsabschluss die Wärme nicht selbst misst, schlägt eedc sie dir vor —
gerechnet aus *Strom × Arbeitszahl*. Dieser Vorschlag nahm bisher unter Umständen den
**gesamten** Stromverbrauch als Heizstrom, auch wenn der größte Teil davon ins **Kühlen**
gegangen war. Für einen August, in dem eine Split-Klimaanlage ausschließlich gekühlt hat,
standen so 750 kWh Heizenergie und 186 € Ersparnis im Vorschlag.

Das passierte, wenn die Aufteilung zwischen Heizen und Kühlen nicht aus eigenen Zählern
kommt, sondern eedc sie aus dem **Betriebsmodus-Sensor** deines Geräts ableitet. Jetzt
erkennt der Vorschlag beide Wege gleichermaßen: Steht in deinem Monat Kühl-, Lüft- oder
Entfeuchtungsstrom, ist der Gesamtstrom eben nicht der Heizstrom — und dann gibt es keinen
Vorschlag statt eines falschen.

Dazu rechnet der **Daten-Check** die Arbeitszahl jetzt mit denselben Zahlen wie die Anzeige.
Er zog den funktionsfremden Strom bisher nicht ab und schwieg deshalb bei Werten, die auf
dem Bildschirm sichtbar unmöglich waren.

**Betrifft dich das?** Nur, wenn du eine Wärmepumpe oder Klimaanlage führst, die Wärme nicht
selbst misst, und ihre Betriebsart aus einem Modus-Sensor kommt. ⚠ **Was du tun musst:**
Vorschläge, die du in der Vergangenheit **übernommen** hast, stehen weiterhin so in deinen
Monatsdaten — eedc ändert gespeicherte Werte nicht von allein. Wenn dir für einen reinen
Kühlmonat eine Heizwärme auffällt, trag sie im Monatsabschluss auf 0, oder verschieb sie
als *Nutzenergie Kühlbetrieb* dorthin, wo sie hingehört. Der Daten-Check zeigt dir die
betroffenen Monate.

*Gemeldet von OB73-gif auf GitHub (#411).*

---

**Die Ersparnis heißt jetzt „vs. Alternative" statt „vs. Gas"**

Über der eingesparten Summe stand unbedingt **„vs. Gas"** — auch dann, wenn du am Gerät
*Öl* oder *Strom (Direktheizung)* als ersetzte Heizung gepflegt hattest. Gerechnet wurde
immer richtig, mit dem Wirkungsgrad und dem Preis deines Trägers; nur die Beschriftung
kannte den Unterschied nicht. Sie lautet jetzt an allen sieben Stellen **„vs. Alternative"**.

Die allgemeine Form ist dabei nicht nur höflicher, sie ist die einzig mögliche: Wo mehrere
Wärmepumpen in **einer** Zahl zusammengefasst sind, können sie verschiedene Heizungen
ersetzt haben.

**Betrifft dich das?** Jeden mit einer Wärmepumpe oder Klimaanlage — als reine
Beschriftung. **Was du tun musst:** nichts. **Es ändert sich keine Zahl.**

---

**Cockpit → Tag zeigt nur noch Geräte, die du auch hast**

Im Stundenverlauf unter *Cockpit → Tag* standen **Wärmepumpe** und **Wallbox** fest im
Diagramm und als Spalte in der Tabelle darunter — als einzige Geräte, die nicht aus deiner
Datenlage kamen. Wer beides nicht besitzt, sah zwei Flächen im Stapel, zu denen es nichts
zu zeigen gab.

Beide erscheinen jetzt nur noch, wenn eedc für den Tag auch Werte für sie hat, genau wie
alle übrigen Geräte und wie *Cockpit → Live* es schon immer gehalten hat. Ein einzelner
fehlender Stundenwert zählt dabei nicht als „nicht vorhanden" — sonst verschwände dir das
Gerät bei der ersten Messlücke.

**Betrifft dich das?** Jeden, der keine Wärmepumpe oder keine Wallbox hat. **Was du tun
musst:** nichts.

*Gemeldet von JayJayX im simon42-Forum.*

---

**Der Zugang zu gridX und Viessmann GridBox folgt der neuen Anmeldung**

gridX hat seinen Anmeldeweg umgestellt und uns selbst darauf hingewiesen. Beide alten Formen
werden nur noch für eine Übergangszeit akzeptiert — eedc nutzt ab sofort die neue.

Wichtiger für dich ist die zweite Hälfte: **Bisher meldete eedc jeden gescheiterten Login
als „E-Mail/Passwort prüfen"** — auch dann, wenn die Zugangsdaten stimmten und die Anmeldung
aus einem ganz anderen Grund abgelehnt wurde. Wer nach dem Ende der Übergangszeit betroffen
gewesen wäre, hätte vergeblich sein Passwort geprüft. Jetzt reicht eedc die Begründung des
Anmeldedienstes durch.

Und der Anbieter heißt, was er ist: Die **Viessmann GridBox** ist zum 31.12.2025 samt Daten
zu **E.ON Home** gewechselt, der alte Viessmann-Zugang ist abgeschaltet. eedc meldet sich
längst richtig dort an — nur stand es nirgends, und die Anleitung führte auf die alte,
tote Adresse. Anzeigename, Beschreibung und Anleitung nennen jetzt E.ON Home.

**Betrifft dich das?** Nur, wenn du den Cloud-Import für gridX oder Viessmann GridBox
nutzt. **Was du tun musst:** nichts — deine gespeicherten Zugangsdaten und Quellen bleiben
unverändert gültig.

*Gemeldet von alexmsenger auf GitHub (#410).*

---

**Ein stehengebliebener Suchbegriff sperrt die Einstellungen nicht mehr aus**

Oben in den Einstellungen steht ein Suchfeld, das über **alle** Reiter hinweg sucht. Steht dort
ein Begriff, der nichts trifft, bleibt jeder der sieben Reiter leer — die Seite sieht dann kaputt
aus, obwohl sie nur filtert.

Bisher gab es keinen sicheren Weg zurück: Chrome und Edge blenden in solchen Feldern von sich aus
ein kleines ✕ zum Löschen ein, **Firefox nicht**. Wem der Begriff nicht auffiel, der saß fest.
Jetzt hat das Feld ein **eigenes ✕**, sobald etwas darin steht — in jedem Browser gleich.

**Betrifft dich das?** Jeden, der die Suche in den Einstellungen benutzt. **Was du tun musst:**
nichts.

*Gemeldet von Radiocarbonat im simon42-Forum.*

---

## v4.0.43 — 7. September 2026

**Abgegebener Strom zählt jetzt auch im Geld**

Seit v4.0.41 gibt es die Kategorie *Abgabe an Dritte* — für Strom, der dein Haus verlässt,
ohne ins Netz zu gehen. Die Energieseite hat sofort richtig gerechnet, die Geldseite nur
zur Hälfte: Dein gepflegter Erlös stand im SOLL/HABEN-T-Konto und in *Cockpit → Jahr*,
fehlte aber in *Auswertungen → Finanzen*, im ROI, in den Aussichten und im HA-Sensor.
Dieselbe Zahl war je nach Sicht eine andere — und der ROI sah nach der Umstellung
schlechter aus, obwohl das Geld weiterhin floss.

Jetzt liest jede dieser Sichten denselben Wert, und darin gilt **gemessen vor geschätzt**:
Sobald für mindestens einen Monat ein *Erlös (€)* gepflegt ist, rechnet eedc aus den
gemessenen Monaten hoch — und lässt das Feld *Ertrag/Jahr (€)* außen vor. Der Hinweis am
Feld sagt dir das jetzt auch, damit sich der ROI nicht ändert, ohne dass du etwas angefasst
hast.

Und die Zeile heißt, was sie ist: Im T-Konto stand über dem abgegebenen Strom das Wort
**„Einspeisung"** — das ist es ausdrücklich nicht. Sie heißt jetzt **„Abgabe an Dritte"**,
genau wie auf der Energieseite.

**Betrifft dich das?** Nur wenn du ein Gerät der Kategorie *Abgabe an Dritte* führst.
⚠ Wer dort **beides** gepflegt hat — *Ertrag/Jahr* **und** monatliche Erlöse —, sieht die
HA-Sensoren für Jahres-Ersparnis, ROI und Amortisation einmalig **sinken**: Der Betrag
wurde vorher doppelt gezählt. **Was du tun musst:** nichts.

*Gemeldet von rilmor-mhrs auf GitHub (#402).*

---

**Die Reparatur-Vorschau sagt jetzt, was sie geprüft hat — und was nicht**

Wenn du unter *Einstellungen → Daten → Energieprofil-Pflege* einen Tag neu aggregierst,
zeigt eedc vorher eine Vorschau. Die meldete bisher unter Umständen „keine Änderung — ein
Neuaufbau würde nichts bewirken", obwohl der Lauf genau das Fehlende repariert hätte.

Der Grund: Die Vorschau vergleicht deine gespeicherten **Zählerstände** mit der
Home-Assistant-Statistik — mehr nicht. Die **Stundenwerte** und die **Tageszusammenfassung**
baut der Lauf aus diesen Zählerständen in jedem Fall neu auf. Und das ist der häufigste
Grund, ihn zu starten: Wenn die Aggregation einmal ausgesetzt hat, stehen die Zählerstände
vollständig da, und trotzdem fehlen dir Stunden.

Jetzt nennt die Meldung beides — worauf sie geschaut hat und worauf nicht — und dazu, wie
viele der 24 Stunden für den Tag gespeichert sind. Steht dort weniger als 24, trägt der Lauf
sie nach. Nebenbei: Die Werkbank zeigte bis jetzt englische Bezeichner aus dem Innenleben
(„0 boundaries_changed"); sie spricht jetzt Deutsch.

**Betrifft dich das?** Wenn du die Reparatur-Werkbank benutzt: ja. **Was du tun musst:**
nichts — du kannst der Vorschau jetzt glauben.

*Gemeldet von Knallfrosch im simon42-Forum.*

---

**Die Regionalzahl im Community-Vergleich sagt, worüber sie mittelt**

Unter *Community → Regional* stand für dein Bundesland eine andere Arbeitszahl als unter
*Community → Komponenten → Wärmepumpe*. Beide Zahlen waren richtig — sie beantworten nur
verschiedene Fragen, und keine der beiden hat das gesagt.

Die regionale Zahl teilt **die Wärme aller Anlagen durch den Strom aller Anlagen**. Zähler
und Nenner stammen damit aus verschiedenen Geräten; eine Arbeitszahl je Anlage ist das
nicht. Sie heißt deshalb jetzt **„Wärme je kWh Strom"** und nennt daneben, über wie viele
Anlagen sie mittelt. Wie gut die *typische* Anlage arbeitet, steht weiterhin unter
*Komponenten → Wärmepumpe*.

Dabei ist noch etwas aufgefallen: Für eine Region stand eine Arbeitszahl von **13** — ein
Wert, den keine Wärmepumpe erreicht. Dahinter steckt fast immer ein Wärmemengenzähler, der
hinter Kessel **und** Wärmepumpe sitzt und deshalb die Wärme von beiden misst, geteilt durch
den Strom von einem. Der Community-Server kann so einen Wert nur aussperren — er hat deine
Geräte nie gesehen. eedc kennt sie und **sagt dir jetzt, woran es liegt**: Der Daten-Check
weist auf das Gerät hin und zeigt dir den Weg zur Abgrenzung. ⛔ **Deine eigene Anzeige
bleibt davon unberührt** — dort siehst du weiterhin, was deine Zähler hergeben.

**Betrifft dich das?** Wenn du eine Wärmepumpe oder Klimaanlage teilst: ja, die regionale
Vergleichszahl heißt anders und nennt jetzt ihre Grundlage. **Was du tun musst:** nichts —
außer der Daten-Check spricht dich auf einen unplausiblen Wert an.

*Angestoßen von rapahl per PN.*

---

## v4.0.42 — 6. September 2026

**Das Wetter im Live-Cockpit ist wieder da**

Seit v4.0.40 blieb der Wetter-Bereich in *Cockpit → Live* leer: kein Wetter, keine
Solar-Aussicht, keine Verbrauchsprognose. eedc meldete dazu „Wetterdaten nicht verfügbar",
als läge es am Wetterdienst — tatsächlich war es ein Fehler in eedc selbst, entstanden beim
Umbau für den neuen Verbrauchsprognose-Sensor. Weil eedc den Fehlschlag zusätzlich für bis
zu eine Stunde merkte, half auch Neuladen nicht.

**Betrifft dich das?** Wenn du v4.0.40 oder v4.0.41 installiert hattest: ja, unabhängig von
deiner Konfiguration.

**Was du tun musst:** nichts. Nach dem Update ist das Wetter beim nächsten Aufruf wieder da.

Mitgenommen: Der Weg, auf dem der Fehler entstehen konnte, ist jetzt durch eine Prüfung
abgedeckt, die den vollständigen Erfolgsfall der Wetter-Abfrage durchläuft.

---

## v4.0.41 — 6. September 2026

**Strom, den dein Haus an andere abgibt**

Bisher kannte eedc hinter deinem Hausanschluss zwei Wege: Du verbrauchst den Strom selbst,
oder er geht ins Netz. Wer eine Einliegerwohnung, eine Werkstatt oder Mieter mitversorgt,
hat einen dritten — und der zählte als Eigenverbrauch. Autarkie und Eigenverbrauchsquote
standen dadurch zu hoch.

**Betrifft dich das?** Nur, wenn Strom deiner Anlage jemand anderen erreicht und du dafür
einen Zähler hast. Sonst ändert sich für dich nichts.

**Was du tun musst:** Unter *Einstellungen → Komponenten* das betreffende Gerät auf die neue
Kategorie **„Abgabe an Dritte"** (unter *Sonstiges*) umstellen. Deine Zähler-Zuordnung bleibt,
das Feld heißt dann *Abgabe (kWh)*, dein Erlös bleibt im €-Feld. Danach steht die Abgabe als
eigene Zeile auf der Verwendungsseite — im Cockpit, in der Werte-Tabelle und in den Berichten.
**eedc stellt nichts von allein um**; der Daten-Check weist dich an passenden Geräten darauf
hin. Ein Beispiel aus einer nachgestellten Anlage: 1.000 kWh PV, 200 kWh eingespeist, 224 kWh
abgegeben — Eigenverbrauch 1.024 → 576 kWh, Autarkie 77,3 → 65,8 %.

---

**Der Community-Vergleich der Wärmepumpe kennt jetzt die Bauart**

Eine Luft-Wasser-Wärmepumpe erreicht bauartbedingt andere Arbeitszahlen als eine
Erdwärmepumpe, eine Split-Klimaanlage wieder andere. Unter *Community → Komponenten →
Wärme/Klima* steht deshalb ein neuer Vergleich **nach Bauart**, jeweils mit der Zahl der
Anlagen dahinter.

Drei Dinge sind dabei geradegerückt worden:

- Die Kachel oben und der Balken darunter zeigten **zwei verschiedene Zahlen** über dieselbe
  Sache. Sie rechnen jetzt gleich — und deine eigene Zahl entsteht nach denselben Regeln wie
  dein Vergleichswert.
- Der Regionalbalken zeigte die **zehn besten** Regionen; die schwächeren fielen heraus, und
  jede verbliebene rutschte im Bild nach unten. Jetzt zählt, wie viele Anlagen hinter einer
  Region stehen — und deine eigene ist immer dabei.
- Wenn eedc deine Wärme aus *Strom × Arbeitszahl* schätzt, weil du keinen Wärmemengenzähler
  hast, zeigt es dir daraus keine Arbeitszahl. **In die Community ging sie trotzdem** — und
  gab dort genau die Zahl zurück, die in deinen Einstellungen steht. Das gilt jetzt in beide
  Richtungen gleich.

**Betrifft dich das?** Wenn du eine Wärmepumpe oder Klimaanlage teilst: ja, dein
Vergleichswert kann sich sichtbar ändern. **Was du tun musst:** nichts.

---

**Wärmepumpen-Kennzahlen im Jahres-Cockpit und in den Berichten**

*Cockpit → Jahr* zeigte bei der Wärmepumpe ein „—" ohne Begründung daneben, und die Zeilen je
Funktion (Heizen, Warmwasser, Kühlen) fehlten ganz — die Zahlen lagen vor, wurden beim
Zusammenfassen der Monate aber nicht gelesen. Das ist behoben.

Dazu passend an mehreren Stellen dieselbe Sprache: Wo eedc die Wärme aus *Strom ×
Arbeitszahl* schätzt, steht das jetzt auch in *Cockpit → Monat* und *Jahr* dabei
(„geschätzt: Strom × JAZ 3,5"), und Ersparnis wie CO₂ tragen den Vorbehalt. Der
PDF-Jahresbericht liest dieselben Kennzahlen wie der Bildschirm. Der Rechenweg unter der
Ersparnis passt zur Zahl darüber — er ergab vorher einen anderen Betrag als der Wert
daneben. Und die Kennzahl heißt überall **JAZ** statt „COP".

**Betrifft dich das?** Wenn du eine Wärmepumpe oder Klimaanlage führst: ja. **Was du tun
musst:** nichts — außer den Zahlen im Jahres-Cockpit wieder zu trauen.

---

**Zwei Sensoren in Home Assistant verhalten sich anders**

⚠ **Das ist die einzige Änderung, die du in Home Assistant siehst.**

Wenn eedc eine Kennzahl **nicht** bilden kann — etwa die Arbeitszahl, weil Zähler und Nenner
Verschiedenes messen —, meldete es bisher gar nichts. Home Assistant zeigte deshalb den
zuletzt bekannten Wert unbegrenzt weiter, auch in der Statistik. Ein Wert von vor Monaten sah
aus wie eine Messung von heute.

**Was sich ändert:** Solche Sensoren stehen jetzt auf **„unbekannt"** und tragen den Grund als
Attribut. Ein Abgleich räumt außerdem Sensoren ab, die eedc nicht mehr liefert.

Zusätzlich rechnet der Sensor **WP Ersparnis** jetzt wie der Komponenten-Hub: mit dem Tarif des
jeweiligen Monats statt dem heutigen, ohne den Kühlstrom und mit den Zusatzkosten der alten
Heizung. Sein Wert kann dadurch deutlich springen — an einer nachgestellten Anlage von 10 € auf
100 €.

**Betrifft dich das?** Nur mit aktiviertem HA-Export oder MQTT und einer Wärmepumpe.
**Was du tun musst:** nichts. Wenn ein Sensor nach dem Update „unbekannt" zeigt, sagt sein
Attribut *Grund*, warum — meist fehlt eine Zuordnung, die der Daten-Check dir ebenfalls nennt.

---

## v4.0.40 — 5. September 2026

**Die Tages-Aggregation läuft wieder**

Seit v4.0.39 schrieb eedc bei jeder Anlage, deren Stundenkurve aus Home Assistant kommt,
**keinen Tag mehr**: *Cockpit → Tag* blieb leer, auch *Tag neu aggregieren* endete mit „keine
Daten". Gemeldet hat es BMeyendriesch auf GitHub — mit der Ursache gleich dazu: eine
Weiterleitung, die den neuen Vortagsrand aus v4.0.39 nicht kannte. Betroffen war auch der
nächtliche Nachzug der Einstrahlung aus v4.0.39, der auf diesen Anlagen nie gelaufen ist.

**Betrifft dich das?** Wenn deine Live-Werte über Leistungs-Zuordnungen aus Home Assistant kommen
und *Cockpit → Tag* seit dem Update leer ist: ja. Wer nur Zählerstände über MQTT liefert, hat die
Energie behalten und nur die Stundenkurve verloren.

**Was du tun musst:** einmal *Einstellungen → Daten → Mehrere Tage neu aggregieren* für die Tage
seit deinem Update auf v4.0.39. Deine Energie war nie in Gefahr — Zähler und Statistik sind
vollständig. Die **Stundenkurve** holt eedc aus der Home-Assistant-History, und die reicht so weit
zurück wie deine `purge_keep_days` (Standard: 10 Tage). Für ältere Tage bleibt die Energie, die
Kurve nicht.

**Die Einstrahlung wird auch für die Vergangenheit nachgezogen**

v4.0.39 ersetzte den vorläufigen Sonnenwert nur für den einen Tag, der gerade alt genug wurde.
Alles davor behielt den Modellwert — und ließ sich nicht heilen, weil *Mehrere Tage neu
aggregieren* die Stundenkurve braucht, die nur wenige Tage zurückreicht. Jetzt zieht eedc
**einmalig je Anlage bis zwei Jahre zurück** nur die Wetterzeile nach: Einstrahlung, Bewölkung,
Wetterlage und die Performance Ratio. Alle Energiewerte bleiben, wie sie sind.

**Was du siehst:** In den Nächten nach dem Update kann sich die Performance Ratio zurückliegender
Tage ändern — sie steht dann auf gemessenen statt vorhergesagten Werten. Ein
Doppelerfassungs-Verdacht, der nur an solchen Tagen hing, verschwindet von allein.

**Deine Warmwasser-Achse richtet sich nach dem Zähler, nicht nach der Bauart**

Macht dein Warmwasser ein zweites Gerät — eine Brauchwasser-Wärmepumpe zum Beispiel —, stand an
deiner Luft-Wasser-Wärmepumpe unter *Komponenten → Wärme/Klima* weiter eine Warmwasser-Spalte mit
einer Dauer-Null. **Der Eintrag zu v4.0.39 hat das schon versprochen; dort galt es nur für
Split-Klimaanlagen.** Jetzt zählt, ob je ein Warmwasser-Wert gepflegt oder ein Zähler zugeordnet
ist. Ein einziger gepflegter Monat — auch mit 0 — hält die Achse; nur wer sie nie geführt hat,
sieht sie nicht.

**Der Wärmepumpen-Hub rechnet die Ersparnis mit dem richtigen Strom**

Misst du *Strom Heizen* und *Strom Warmwasser* getrennt, ohne daneben einen Gesamtzähler zu pflegen,
stand unter *Komponenten → Wärme/Klima* im Kostenvergleich **„Wärmepumpe 0 €"** — und eine
Ersparnis in Höhe deiner vollen Gaskosten. Cockpit und Auswertungen rechneten richtig; der Hub las
ein Feld, das bei getrennter Messung leer bleibt. Jetzt rechnet er mit demselben Strom wie alle
anderen Sichten. Dasselbe galt für die Strom-Spalte der Monatstabelle und den Monats-/Saisonvergleich
im Strom-Modus: beide zeigten 0, jetzt den gemessenen Strom.

**Was du siehst:** Wenn dich das betrifft, **sinkt** die Ersparnis im Hub um deine Stromkosten —
auf den Wert, den *Cockpit → Monat* für dieselben Monate schon nannte.

**Geschätzte Wärme sagt, dass sie geschätzt ist**

Ohne Wärmemengenzähler rechnet eedc die Wärme aus *Strom × gepflegter Arbeitszahl*. Das ist
zulässig — eine Schätzung, die Ersparnis und CO₂ speist. Im Hub stand sie bisher wie eine Messung
da. Jetzt steht unter der Wärme-Kachel **„geschätzt: Strom × JAZ 3,5"**, und Ersparnis, CO₂ und der
Kostenvergleich tragen den Satz *„Wärme geschätzt — Ersparnis und CO₂ folgen aus der Schätzung"*.
Speist ein **zweiter Erzeuger** denselben Wärmezähler (Gas- oder Ölkessel im selben Heizkreis),
steht dort *„zweiter Erzeuger am Wärmezähler — Ersparnis und CO₂ enthalten dessen Wärme"*: eedc
kennt seinen Anteil nicht und rechnet ihn nicht heraus. **Es ändert sich keine Zahl** — nur, was
daneben steht.

**Ein Gesamt-Wärmemengenzähler heißt nicht mehr „Heizung 100 %"**

Wer Heizung und Warmwasser über **einen** Wärmemengenzähler misst, trägt die Summe unter
*Heizwärme* ein — und sah im Hub eine Aufteilung „Wärme nach Zweck" mit einem einzigen Segment
„Heizung · 100 %". Das kann eedc nicht wissen. Die Aufteilung erscheint jetzt nur, wenn beide
Achsen belegt sind; ohne Warmwasser-Achse heißen Verlauf, Vergleich und Tabellenspalte **„Wärme"**.

**Der Wärme-Vorschlag rechnet mit dem Strom derselben Funktion**

An einer Klimaanlage mit Betriebsart-Zählern schlug eedc **254 kWh Kühlstrom × 3,5 = 889 kWh
„Warmwasser"** vor (dietmar1968). Und ohne getrennte Strommessung schlug es Heizwärme **und**
Warmwasser-Wärme aus demselben Gesamtstrom vor — *Lücken füllen* übernahm beide, die Wärme stand
doppelt in der Zeile. Jetzt entsteht Heizwärme nur aus dem **Heizstrom** (Betriebsart-Zähler vor
getrennter Messung vor Gesamtstrom — und aus dem Gesamtstrom nur, wenn kein Kühl-, Lüft- oder
Entfeuchtungsstrom in der Zeile steht), Warmwasser-Wärme nur aus dem getrennt gemessenen
Warmwasser-Strom. Der übernommene Vorschlag trägt jetzt die Marke **„geschätzt"** und nennt seine
Basis: „Geschätzt: 254 kWh (Strom Heizbetrieb) × JAZ 3,5 — keine Messung".

**Ein Wert in einem Feld, das dein Gerät nicht führt, lässt sich entfernen**

Verschwindet ein Feld aus dem Monatsabschluss, weil dein Gerät die Größe nicht mehr führt —
Warmwasser an einer Split-Klimaanlage, Netzladung ohne „lädt aus dem Netz", getrennte Ströme nach
dem Abschalten der getrennten Messung —, blieb ein früher gespeicherter Wert unsichtbar in der
Zeile: nicht zu sehen, nicht zu entfernen (dietmar1968). Jetzt meldet der **Daten-Checker** jeden
solchen Wert je Feld und bietet direkt daran **„Wert entfernen"** — für alle betroffenen Monate, mit
Rückfrage. eedc löscht und verschiebt weiterhin nichts von allein.

**Der Daten-Checker fragt nicht mehr die Bauart**

Vier Prüfungen entschieden nach der Bauart deiner Wärmepumpe, welche Zähler sie erwarten. Für
Split-Klimaanlagen war das richtig, für eine Brauchwasser-Wärmepumpe falsch — sie hätte Heizstrom
und Heizwärme liefern sollen, die es an ihr nur als Zusatzgröße gibt. Und der Hinweis zur
Betriebsmodus-Zuordnung erreichte nur Split-Klimaanlagen; eine kühlende Luft-Wasser-Wärmepumpe bekam
ihn nie. Jetzt gilt an allen vier Stellen dieselbe Zähler-Registry, gleich welcher Bauart.

**Die Verbrauchsprognose des Tages gibt es als Sensor**

`eedc_verbrauchsprognose_heute_kwh` über MQTT und HA-Export — die Zahl, die *Cockpit → Live* unter
„Heute" als Verbrauchsprognose zeigt: der **Gesamt**verbrauch des Tages aus deinem individuellen
Stundenprofil (OB73-gif). Der Sensor entsteht erst, wenn eedc ein eigenes Profil aus deiner
Historie hat; das Standard-Lastprofil wird bewusst nicht exportiert, ein Modellwert sähe in einer
Automation aus wie eine Messung.

**Tachostand statt gefahrener Kilometer**

Beim E-Auto gibt es im Monatsabschluss das Feld **Tachostand** (8ear). Trägst du den Kilometerstand
vom Monatsende ein, rechnet eedc die gefahrenen Kilometer aus dem Vormonatsstand, zeigt die Rechnung
unter dem Feld und übernimmt sie auf Klick. *Gefahrene km* bleibt, wie es ist. Ohne Vormonatsstand
oder bei rückläufigem Stand gibt es keinen Vorschlag statt eines falschen.

---

## v4.0.39 — 4. September 2026

**Lesen und Parken kommen sich auf dem Telefon nicht mehr in die Quere**

Im **Energiefluss** kannst du einen Knoten antippen und bekommst die Erklärung dazu — beim Haus
sind das sieben Zeilen. Bisher verschwand sie in dem Moment, in dem du den Finger gehoben hast.
Wer den Finger liegen ließ, um zu Ende zu lesen, bekam nach einer halben Sekunde die
**Parkplatz-Auswahl** über die Fläche gelegt: Langes Drücken ist die Geste, mit der du eine Anzeige
parkst. Man wollte lesen und musste einen Modus wegtippen, den man nie wollte.

**Jetzt bleibt ein Hinweis stehen**, bis du woanders hintippst oder weiterscrollst. Und die
Park-Geste greift auf dem Telefon nur noch **oben am Kopf** einer Anzeige. Am Rechner bleibt alles
wie es war — dort parkst du per Rechtsklick, und der stört keinen Hinweis.

**Wo eine Zahl fehlt, steht jetzt sichtbar warum — auch auf dem Telefon**

Manche Kennzahlen bildet eedc bewusst nicht. Die **Arbeitszahl** zum Beispiel entfällt, wenn
Wärme und Strom nicht dasselbe Gerät und denselben Zweck beschreiben — eine Zahl daraus wäre
keine Auskunft, sondern eine Falschaussage. An ihrer Stelle stand ein „—", und der Grund dazu
erschien nur, wenn du mit der Maus darauf gezeigt hast.

**Nur wies dich nichts darauf hin.** Ein nackter Strich sieht aus, als hättest du etwas zu pflegen
vergessen — niemand tippt auf eine leere Zelle, um dort eine Erklärung zu vermuten. Jetzt steht der
Grund als **sichtbarer Satz unter der Tabelle** — einmal je Grund, nicht in jeder Zeile: in *Auswertungen → Tabelle*, in der
Monatstabelle unter *Komponenten → Wärme/Klima* und in der Detailübersicht unter
*Auswertungen → ROI*, dort mit dem Namen des Geräts dazu.

**Es ändert sich keine Zahl** — nur, ob du erfährst, warum eine fehlt.

**Modul-Zuordnung am Balkonkraftwerk kostet keine Vergangenheit mehr**

Seit Version 4.0.18 kannst du deinem Balkonkraftwerk eigene PV-Module zuordnen — praktisch,
wenn deine Module in zwei Richtungen hängen. Tatest du das an einem **bestehenden** Gerät,
verschwand seine Erzeugung danach aus allen **früheren** Monaten: eedc rechnete sie ab dann den
Modulen zu, und die gab es damals noch nicht.

Das war schwer zu bemerken, weil jede Sicht dieselbe zu kleine Zahl zeigte. **Jetzt entscheidet
eedc das für jeden Monat einzeln:** Solange die Module noch nicht da waren, gehört die Erzeugung
dem Balkonkraftwerk. **Deine Werte kommen von selbst zurück** — sie waren nie weg, sie wurden
nur falsch zugeordnet.

**Das Balkonkraftwerk zählt überall mit**

Wenn du ein **Balkonkraftwerk ohne zugeordnete PV-Module** führst — so wurde es bis Version
4.0.18 erfasst —, ließen zwei Stellen seine Erzeugung weg: der **Daten-Check** und die
Kennzahlen eines einzelnen Monats. *Auswertungen → Tabelle* und das Cockpit haben immer schon
richtig gerechnet, und genau das war das Verwirrende: Der Daten-Check nannte eine
PV-Erzeugung, die anderswo nirgends stand — und meldete daraufhin manchmal *„Einspeisung
größer als PV-Erzeugung"* an einer Anlage, an der nichts falsch war.

**Was du siehst:** Bei betroffenen Anlagen steigen **Direktverbrauch** und **Eigenverbrauch**
des Monats, **Autarkie** und **Eigenverbrauchsquote** ziehen nach. Der **spezifische Ertrag**
setzt jetzt die Erzeugung beider Erzeuger ins Verhältnis zur Leistung beider. Eine
Fehlermeldung im Daten-Check, die nur daran hing, verschwindet.

**Wer sein Balkonkraftwerk mit zugeordneten Modulen führt, sieht keine Änderung** — dort war
alles von Anfang an richtig. Ebenso Anlagen ohne Balkonkraftwerk.

**Die Einstrahlung der letzten Tage wird nachgezogen**

> ⚠ **Nachträglich richtiggestellt (September 2026):** Auf Anlagen, deren Stundenkurve aus Home
> Assistant kommt, ist dieser Nachzug in v4.0.39 nie gelaufen — derselbe Fehler, der dort die
> Tages-Aggregation anhielt, ließ ihn still aussetzen. Seit v4.0.40 läuft er, und der Altbestand
> wird einmalig nachgezogen.

Die **Performance Ratio** sagt, wie viel deine Anlage aus dem gemacht hat, was an Sonne da war.
Wie viel da war, holt eedc beim Wetterdienst. Für Tage, die weiter als fünf Tage zurückliegen,
kommt dieser Wert aus dem endgültigen Messarchiv — für die Tage davor gibt es das Archiv noch
nicht, dort nimmt eedc den Modellwert. Bisher blieb dieser vorläufige Wert für immer stehen.

Im Mittel ist er gut. An **bewölkten** Tagen kann er aber deutlich zu klein sein — an einer echten
Anlage nachgemessen an einzelnen Tagen um ein Vielfaches. Und ein zu kleiner Sonnenwert lässt die
Performance Ratio nach oben schießen, ohne dass an deiner Anlage etwas falsch wäre. Wer daraufhin
die Meldung *„Verdacht auf PV-Doppelerfassung"* bekam, suchte den Fehler bei sich — und fand keinen.

**Jetzt holt eedc den endgültigen Wert nach.** Nachts rechnet es den einen Tag neu, der gerade alt
genug geworden ist, und ersetzt dabei Einstrahlung, Bewölkung und Wetterlage durch die gemessenen
Werte.

**Was du siehst:** Die Performance Ratio zurückliegender Tage kann sich ändern — sie steht dann auf
gemessenen statt vorhergesagten Werten. Dasselbe gilt für die Spalte *Einstrahlung* unter
*Auswertungen → Tabelle*. Ein Doppelerfassungs-Verdacht, der nur an solchen Tagen hing, verschwindet
binnen weniger Tage von allein.

**Für die letzten fünf Tage bleibt der Wert vorläufig** — das lässt sich nicht abkürzen, das
Messarchiv des Wetterdienstes hat diese Tage noch nicht. Und **Tage, die vor dieser Änderung
entstanden sind, behalten ihren Wert**; wer sie berichtigen möchte, nimmt *Einstellungen → Daten*
und dort in der Reparatur-Werkbank **„Mehrere Tage neu aggregieren"**.

**Der Anlagen-Zählerstand trägt den Tag wieder**

Wenn dein Wechselrichter eine Gesamtsumme liefert und du **zusätzlich** einzelnen Strings eigene
kWh-Zähler zuordnest, war der Anlagen-Zählerstand für Tag und Stunde bisher abgeschaltet — sobald
**ein** Erzeuger selbst maß, galt nur noch das Gemessene. Zwei Dinge gingen dabei schief: Wer die
Zuordnung am Abend anlegte, verlor die **gemessene Erzeugung der Stunden davor** (der Sensor
liefert ja erst ab dem Anlegen). Und wer nur einen Teil seiner Strings bezählte, hatte eine
**dauerhaft zu kleine Tagessumme**.

Jetzt entscheidet nicht mehr die Zuordnung, sondern die Datenlage — und zwar für jeden Tag neu:
Liefern **alle** deine Erzeuger den ganzen Tag über eigene Werte, gelten diese. Sonst trägt der
**Anlagen-Zählerstand** den Tag, und eedc rechnet aus, wie viel auf die einzelnen Erzeuger
entfällt: Wer selbst gemessen hat, behält seinen Wert; die übrigen bekommen den Rest im Verhältnis
ihrer Nennleistung. Solche abgeleiteten Werte sind als abgeleitet gekennzeichnet. Genauso hält es
eedc bei den Monatswerten schon immer.

**Was du siehst:** Wenn dich das betrifft, steigen Tages- und Stundenwerte, Performance Ratio, CO₂
und die Finanzen auf den Wert, den dein Anlagenzähler die ganze Zeit gemessen hat. Wenn deine
Erzeuger vollständig messen, ändert sich nichts. **Zurückliegende Tage** holst du dir mit
*Einstellungen → Daten → Reparatur-Werkbank* und **„Mehrere Tage neu aggregieren"** zurück — die
stündlichen Zählerstände sind gespeichert. Der laufende Tag korrigiert sich von selbst.

Der Hinweis an der Datenquellen-Zeile, dass dann *alle* Erzeuger einen eigenen Zähler brauchen,
ist damit hinfällig und entfällt. Im Stundendiagramm bleibt es dabei, dass nicht verteilt wird:
Was sich dort keinem einzelnen Erzeuger zuordnen lässt, steht als *„PV (übrige)"* — eine nach
Nennleistung verteilte Stundenkurve gäbe einem Ost- und einem Westdach denselben Tagesverlauf, und
den haben sie nicht.

Gemeldet von **Mathek** auf GitHub ([#406](https://github.com/supernova1963/eedc-homeassistant/issues/406)).

**Der Stundenverlauf im Tag geht wieder auf**

Wer seine PV-Strings einzeln misst, sah unter *Cockpit → Tag* im Stundendiagramm manchmal mehr
Erzeugung im Stapel stehen, als die Erzeugungslinie daneben auswies — oben lag also Strom, der
unten nirgends ankam. In anderen Stunden erschien umgekehrt ein Band *„PV (übrige)"*, obwohl jedes
Modul seinen eigenen Sensor hat.

Beides hatte dieselbe Ursache: Eine Stundenzeile entsteht aus zwei Quellen — den **Zählerwerten**
und der **Leistungskurve** —, und die beiden meinten verschiedene Stunden. Die Zeile „10 Uhr" trug
den Zählerwert von 9 bis 10 Uhr und die Leistungswerte von 10 bis 11 Uhr. **Jetzt beschreiben
beide Hälften dieselbe Stunde.**

Sichtbar ist das im Stundenverlauf: Die Aufschlüsselung nach Modulen deckt sich wieder mit der
Erzeugungslinie, und die Aufteilung *Heizen/Kühlen* einer Wärmepumpe steht in der Stunde, in der
sie gemessen wurde. **Deine Tages-, Monats- und Jahreswerte sind unberührt** — über einen ganzen
Tag hob sich der Versatz auf.

**Zurückliegende Tage behalten ihre bisherige Zuordnung.** Wenn du sie mit der neuen Einteilung
sehen willst, lässt du den Zeitraum in der **Reparatur-Werkbank** unter *Einstellungen → Daten*
neu rechnen — Aktion **„Mehrere Tage neu aggregieren"**. eedc schreibt Vergangenes nicht von
allein um.

Gemeldet von **BMeyendriesch**.

**Die Performance Ratio sagt jetzt, wogegen sie misst**

Unter *Cockpit → Tag* teilt die **Performance Ratio** deinen Tagesertrag durch das, was bei der
Sonne dieses Tages möglich gewesen wäre. Daneben stand bisher eine Einstrahlungszahl — und das
war die **waagerechte** Globalstrahlung, also der Wert, wie ihn eine Wetterstation auf dem Boden
misst. Gerechnet hat eedc aber schon immer mit der Einstrahlung **auf deine Modulfläche**, und
die ist bei geneigten Modulen deutlich höher.

Wer nachrechnete, kam damit zwangsläufig auf einen anderen Wert als den angezeigten — und konnte
den Unterschied nicht aufklären, weil die richtige Zahl nirgends stand. **Jetzt steht sie dabei**,
mit dem Zusatz *„auf der Modulfläche"*.

Für Tage, die vor dieser Änderung liegen, bleibt die Stelle leer: Die Zahl wurde damals nicht
mitgeschrieben, und stattdessen wieder die waagerechte zu zeigen wäre derselbe Fehler mit neuem
Etikett. Über **„Mehrere Tage neu aggregieren"** in der Reparatur-Werkbank unter
*Einstellungen → Daten* holst du sie für einen
Zeitraum nach. **An der Kennzahl selbst ändert sich nichts.**

**Der Parkplatz blitzt beim Öffnen nicht mehr auf**

Wer Anzeigen geparkt hat, sah den Streifen *„Parkplatz (n)"* beim Öffnen einer Cockpit-Ansicht
kurz allein neben dem Ladezeichen stehen — dann rutschte er an seinen Platz. Der Grund ist
harmlos: Was du geparkt hast, weiß eedc sofort, der Rest der Seite muss erst geladen werden.
**Jetzt wartet der Streifen, bis die Ansicht steht.**

**Deine Klimaanlage zeigt keine Wärme mehr, die sie nicht abgeben kann**

Eine **Split-Klimaanlage** hat keinen Warmwasserkreis, und eedc fragt sie seit einiger Zeit
auch nicht mehr danach. Wer den Wert früher einmal eingetragen hatte, hatte ihn aber
weiterhin gespeichert — und **gelesen wurde er überall**: Unter *Komponenten → Wärme/Klima*
stand er als **„Wärme erzeugt"**, füllte die Aufteilung *Wärme nach Zweck* zu 100 % mit
**Warmwasser**, ging in die **Arbeitszahl** ein und erzeugte eine **Ersparnis gegenüber
deiner alten Heizung** samt CO₂-Zahl — für Wärme, die das Gerät nie erzeugt hat.

Jetzt zählt dieser Wert an einer Klimaanlage nirgends mehr als Wärme, und die
Warmwasser-Achse verschwindet dort aus Balken, Spalte und Legende. Wo dadurch keine
Arbeitszahl mehr übrig bleibt, steht „—" mit dem Grund daneben.

**Dein Wert bleibt stehen** — eedc löscht und verschiebt nichts von allein. Der
**Daten-Checker** nennt dir jeden betroffenen Monat. Stammt der Wert aus dem **Kühlbetrieb**,
trag ihn unter *Nutzenergie Kuehlbetrieb* ein: Daraus rechnet eedc deine **Arbeitszahl
Kühlen**.

Bei betroffenen Geräten fallen „Wärme erzeugt", Arbeitszahl, Gas-Ersparnis und CO₂-Ersparnis
sichtbar weg — sie standen dort zu Unrecht. **Dein Stromverbrauch und seine Kosten bleiben
vollständig**, der Strom ist ja geflossen. Wärmepumpen mit Warmwasserkreis sehen keine
Änderung.

**Eine Wärmepumpe zeigt nur die Achsen, die es an ihr gibt**

> ⚠ **Nachträglich richtiggestellt (September 2026):** In v4.0.39 galt das nur für
> Split-Klimaanlagen. An einer Luft-Wasser-Wärmepumpe ohne Warmwasser-Zähler blieb die Achse
> stehen, weil die Anzeige allein die Bauart fragte. Behoben ist das erst mit v4.0.40.

Macht dein Warmwasser ein zweites Gerät — eine Brauchwasser-Wärmepumpe zum Beispiel —, stand
unter *Komponenten → Wärme/Klima* trotzdem überall eine Warmwasser-Spalte mit einer Dauer-Null
darin. Die Anzeige richtet sich jetzt danach, was dein Gerät liefern kann.

Ob dir irgendwo ein Zähler fehlt, sagt dir weiterhin der Daten-Checker — dieser Block trifft
darüber keine Aussage.

**Dein zweiter Erzeuger bringt sein Geld wieder mit**

Hast du unter *Sonstiges* einen Erzeuger mit **eigenem Vergütungssatz** — eine Erweiterung
mit neuem EEG-Satz, oder Strom, den du direkt weitergibst —, trägst du seinen Erlös im
Monatsabschluss als **„Einspeise-Erlös (€)"** ein. Im **SOLL/HABEN-T-Konto** stand statt
deiner Zahl bisher das Ergebnis einer eigenen Rechnung mit dem Satz **deiner Anlage**. Ist
der 0 ct, verschwand die Zeile ganz.

Jetzt steht dort dein Betrag, so wie du ihn gepflegt hast. eedc rechnet ihn nicht nach —
der Satz deiner Anlage ist ja ein anderer.

**Cockpit und Auswertungen nennen wieder dieselbe Zahl**

Der Finanzen-Block unter *Cockpit → Monat* schrieb der Zeile **„PV-Anlage"** die **ganze**
Eigenverbrauchs-Ersparnis zu — obwohl Speicher und Balkonkraftwerk ihren Anteil daran eine
Zeile tiefer noch einmal führen. Die Summe zählte ihn dadurch zweimal, und das T-Konto
unter *Auswertungen → Finanzen* kam für denselben Monat auf einen anderen Betrag.

Die PV-Zeile trägt jetzt ihren eigenen Anteil, und die Kachel sagt es dazu. Deine
Zuordnung bleibt vollständig: Der Speicher behält seinen Beitrag, das Balkonkraftwerk
seinen — die PV-Zeile beansprucht beides nur nicht mehr zusätzlich.

⚠ **Hast du Speicher oder Balkonkraftwerk, fällt der Saldo im Cockpit sichtbar niedriger
aus.** Er stimmt jetzt mit dem T-Konto überein.

**Betriebskosten beginnen mit dem Kaufdatum**

Die anteiligen Jahres-Betriebskosten einer Komponente standen in **jedem** Monat im
T-Konto — auch lange bevor du sie gekauft hast. Ein im August angeschafftes Fahrzeug
tauchte so noch im September des Vorjahres mit Kosten auf, während die Ersparnis daneben
zu Recht leer blieb.

Jetzt gilt für die Kosten dieselbe Grenze wie für alles andere: vom Anschaffungs- bis zum
Stilllegungsdatum. Vergangene Monate sehen dadurch günstiger aus — und das ist der
richtige Wert.

**Dein zweiter Erzeuger zählt jetzt überall gleich**

Hast du unter *Sonstiges* einen Erzeuger — ein Blockheizkraftwerk, ein Windrad, eine kleine
Wasserkraftanlage —, dann speist er hinter denselben Hauszähler wie deine PV-Anlage. In der
**Energiebilanz** zählte sein Strom immer voll mit: Eigenverbrauch, Autarkie,
Eigenverbrauchsquote. In der **Eigenverbrauchs-Ersparnis** dagegen nicht.

Unter *Auswertungen → Finanzen* stand deshalb eine Kilowattstunden-Zahl neben einem Betrag,
der zu einer ganz anderen Menge gehörte — und *Cockpit → Monat* nannte für denselben Monat
noch einen dritten Wert. Jetzt liegt beides auf derselben Erzeugung, und *Menge × Preis*
geht wieder auf.

⚠ **Hast du einen solchen Erzeuger, steigen Eigenverbrauchs-Ersparnis, Netto-Ertrag und
ROI-Fortschritt dadurch sichtbar.** Es ist die Zahl, die Cockpit und T-Konto längst gezeigt
haben. Ohne einen Erzeuger unter *Sonstiges* ändert sich für dich nichts.

Am **Gerät** ändert sich ebenfalls nichts: Seine Wirtschaftlichkeit steht weiter auf „nicht
bewertet", und was er dir einbringt, sagst du wie bisher über *„Ertrag/Jahr"* an. Bei einem
verbrennenden Erzeuger kennt eedc den Brennstoff nicht, bei einem emissionsfreien den
Vergleichsmaßstab — beurteilen kann es das Gerät deshalb nicht. Sein **Strom** ist davon
unberührt: Die Kilowattstunde hat Netzbezug ersetzt, unabhängig davon.

**Ein zweiter Erzeuger wird einmal bewertet, nicht zweimal**

Ein sonstiger Erzeuger speist hinter denselben Hauszähler wie deine PV-Anlage. Was er
selbst verbraucht, steckt deshalb schon in der Eigenverbrauchs-Ersparnis deiner Anlage —
im T-Konto stand daneben trotzdem noch eine eigene Zeile für dasselbe. Die entfällt, und
der Hinweis an der Eigenverbrauchs-Ersparnis sagt jetzt, dass der Anteil dort enthalten
ist. Am **„Ertrag/Jahr"**, den du am Gerät angibst, ändert sich nichts.

Alle vier Punkte gehen auf einen Fehlerbericht von **rilmor-mhrs** zurück
([#402](https://github.com/supernova1963/eedc-homeassistant/issues/402)).

**Zwei Speicher, zwei Wirkungsgrade — und jeder trägt seinen Namen**

Wer seinen Speicher **erweitert** und den alten dabei stillgelegt hat, hat zwei Speicher an
einem PV-System. Die Zeile unter *Auswertungen → ROI* nennt auch beide. Klappst du sie auf,
stand darunter trotzdem nur **ein** Wirkungsgrad — ohne dazuzusagen, zu welchem der beiden
er gehört. Es war immer der des **ältesten** Geräts, nach einer Erweiterung also der des
**stillgelegten**. Wer dort einen auffällig niedrigen Wert las, suchte den Fehler beim
falschen Speicher.

Jetzt steht jeder Speicher mit seinem eigenen Wirkungsgrad und seinem Namen da. Der
**effektive Ladepreis** bleibt bewusst eine einzige Zeile: Er ist eine Größe deiner
**Anlage** und nicht am einzelnen Gerät gemessen — bei mehreren Speichern steht das jetzt
auch dran. **Wer einen Speicher hat, sieht unverändert das Gewohnte.**

**Ein niedriger Wirkungsgrad heißt nicht automatisch, dass dein Speicher altert**

Liegt der gemessene Wirkungsgrad deutlich unter dem Wert, den du gepflegt hast, sagt eedc
das im Speicher-Block. Dort stand bisher nur *„möglicher Hinweis auf Speicher-Degradation"*.
Bei einem **AC-gekoppelten** Speicher ist das oft die falsche Fährte: Zwischen deinen beiden
Zählern liegt dann die Wandlung des Batterie-Wechselrichters, sofern hausseitig gezählt
wird. Der Wert beschreibt dann die **Messstelle** und nicht den Speicher. eedc kennt die
Kopplung deines Speichers und sagt es jetzt dazu — es ist derselbe eine Hinweis, nur ohne
die falsche Ausschließlichkeit. Die ausführliche Erklärung steht wie bisher im
[Handbuch](HANDBUCH_BEDIENUNG.md#33-speicher).

Unter *Auswertungen → ROI* steht dieser Hinweis dafür **nicht mehr** — er gehört dorthin
nicht. In dieser Sicht rechnet eedc mit dem **gemessenen** Wirkungsgrad, sobald es einen
gibt; der gepflegte Wert, über den der Hinweis spricht, geht dort gar nicht ein. Er zählt
für die Tages-Vorschau *„Speicher voll um"*, für *Größerer Speicher?* und für die
Home-Assistant-Sensoren — und dort steht der Hinweis weiterhin.

Beide Punkte gehen auf eine Beobachtung von **Radiocarbonat** im simon42-Forum zurück.

---

## v4.0.38 — 2. September 2026

**Eine Arbeitszahl, die überall dieselbe ist — und Zahlen, die sich nachrechnen lassen**

**Deine Arbeitszahl kommt jetzt überall aus derselben Rechnung**

Eine Arbeitszahl ist Wärme geteilt durch Strom, und sie ist nur dann eine Aussage, wenn
beide dasselbe meinen: dieselbe Anlage, dieselbe Funktion, denselben Zeitraum. eedc kennt
diese Regel seit v4.0.36 — aber es gab noch Sichten, die daneben ihre eigene Zahl bildeten:
die Werte-Tabelle, der COP-Sensor in Home Assistant, der Jahresbericht als PDF, der Monats-
und Saisonvergleich und der Effizienz-Trend.

Jetzt entsteht die Zahl an **einer** Stelle. Wo Wärme und Strom nicht zusammenpassen, steht
überall „—" mit dem Grund daneben — statt an fünf Orten fünf verschiedene Zahlen.

⚠ **Zwei Rechenwege ändern sich dabei sichtbar.** Strom fürs Kühlen, Lüften und Entfeuchten
zählt nicht mehr in den Nenner: Er gehört zu keiner Wärme, die im Zähler stünde. Und der
Effizienz-Trend bildet seine Kurve neu aus Wärme und Strom, statt Arbeitszahlen zu mitteln —
der Durchschnitt mehrerer Arbeitszahlen ist selbst keine.

Gemeldet von **dietmar1968** im simon42-Forum, der eine Wärmepumpe und eine
Split-Klimaanlage auf einem Zähler betreibt und die 0,7 vor sich hatte, die daraus entstand.

**Und sie zeigt, womit sie gerechnet hat**

Wer im Komponenten-Hub auf die **JAZ** zeigt (auf dem Telefon: antippen), sieht neben der
Formel die beiden eingesetzten Zahlen — *„210,0 kWh Wärme ÷ 313,6 kWh Strom"*. In der
Monatstabelle darunter steht die Rechnung klein unter dem Wert, sobald sie mit anderen
Zahlen gebildet wurde als in der Zeile stehen: *„210 ÷ 96 kWh"*.

Damit lässt sich eine Zahl, die auf den ersten Blick nicht passt, in einem Blick einordnen:
Stimmt eine der beiden Größen nicht mit dem überein, was dein Gerät meldet, liegt es an der
Zuordnung und nicht an der Rechnung. Wo Zähler und Nenner die Spalten daneben **sind**, geht
die Zeile ohne Zusatz auf und es bleibt still.

**Eine Kilowattstunde sagt jetzt, ob sie Strom oder Wärme ist**

Eine Wärmepumpe führt zwei Sorten kWh nebeneinander — den Strom, den sie aufnimmt, und die
Wärme, die sie abgibt. In den Tabellen stand beides als „kWh" nebeneinander, ohne dass man
den Spalten ansah, welche Größe sie tragen. Das Feld heißt jetzt **„Warmwasser-Wärme"**, die
Wärme-Spalten entsprechend, und beim Import aus einer eigenen Datei steht unter jeder
zugeordneten Spalte, welche Größe erwartet wird.

**Der Community-Vergleich rechnet nicht mehr mit Arbeitszahlen, die keine sind**

Wer zwei Geräte auf einem Stromzähler hat, hat eine Arbeitszahl, die beide mischt. Bisher
ging sie in die anonymen Vergleichswerte ein, die alle anderen sehen. eedc sagt dem
Community-Server jetzt mit, ob aus den gemeldeten Mengen überhaupt eine Arbeitszahl gebildet
werden darf.

Spürbar ist das vor allem in kleinen Regionen: Dort tragen die Wärmepumpen-Kennwerte oft nur
eine Handvoll Anlagen, und eine einzige gemischte Zahl verzieht den Schnitt sichtbar. **An
deinen eigenen Zahlen ändert sich nichts** — nur an denen, die du von anderen siehst.

**Die Tageswerte warten nicht mehr auf den Monatsabschluss**

In *Auswertungen → Tabelle* stehen zwei Blöcke, und sie leben von verschiedenen Daten: Die
**Monatswerte** gibt es erst, wenn ein Monat abgeschlossen ist. Die **Tageswerte** entstehen
dagegen von selbst, sobald eedc läuft. Diesen Unterschied hat der Block bisher nicht gemacht
— er holte sich seinen Zeitraum bei den Monatswerten, und deshalb stand die Tagesansicht
mitunter Monate zurück, während längst gemessen wurde.

Jetzt öffnen die Tageswerte auf dem neuesten Monat, für den Messwerte vorliegen, und die
Datumsauswahl reicht über den ganzen gemessenen Zeitraum. **Der offene Abschluss geht dabei
nicht verloren, im Gegenteil:** Über der Seite steht jetzt im Klartext, für welchen Monat er
fehlt, mit dem Knopf „Abschluss starten" daneben — vorher deutete allein der schiefe
Zeitraum darauf hin, und den hielt man zu Recht für einen Anzeigefehler.

⚑ Der laufende Monat gilt dabei nie als versäumt: Ein Monat, der noch läuft, kann keinen
Abschluss haben. Gemeldet von **OB73-gif**.

**Die Eigenverbrauchs-Ersparnis sagt, was sie bewertet**

Wer einen Erzeuger unter *Sonstiges* betreibt — ein BHKW, ein Windrad, eine kleine
Wasserkraftanlage —, sieht bei der Ersparnis durch Eigenverbrauch jetzt dabeistehen, worauf
sie sich bezieht. Der Wert bewertet den vermiedenen Netzbezug; was die Erzeugung selbst
gekostet hat, weiß eedc bei einem Brennstoff-Erzeuger nicht.

**Der Doppelerfassungs-Verdacht nennt beide Seiten der Rechnung**

Meldet der Daten-Check *„Verdacht auf PV-Doppelerfassung"*, zählte er mögliche Ursachen auf.
Jetzt nennt er die beiden Zahlen, die auseinanderlaufen, und aus welchen Quellen sie kommen
— damit lässt sich zuordnen, welche Seite nicht stimmt. Aus der Rückmeldung von **coolxmad**.

**Das Verbrauchsprofil sagt, auf wie vielen Stunden es steht**

Für die Prognose baut eedc aus deinen Messwerten ein eigenes Tagesprofil. Der Hinweis nannte
bisher nur die **Tage** — und ein „Tag" entsteht schon aus einer einzigen gemessenen Stunde.
Jetzt steht die Zahl der Stunden dabei, aus denen das Profil tatsächlich gebildet ist. An
der Prognose selbst ändert sich nichts.

**Zwei Felder am Wechselrichter sind entfallen**

*Wirkungsgrad (%)* und *Hybrid-Wechselrichter* wurden erfasst und von keiner Auswertung
gelesen. Das Formular fragt jetzt nur noch, was eedc auch benutzt. Deine gespeicherten
Angaben bleiben unangetastet; sie waren schon vorher ohne Wirkung. Die
**Wechselrichter-Leistung (kW)** bleibt — sie wird gebraucht. Ob dein Speicher am selben
Gerät hängt, sagst du eedc weiterhin über die Zuordnung des Speichers.

---

## v4.0.37 — 1. September 2026

**Dieselbe Regel auf jedem Weg — und Zahlen, die sagen, was sie sind**

**Deine Prognosequelle gilt jetzt auch für Morgen und Übermorgen**

In der Live-Kachel *Solar-Aussicht* stand unter der Überschrift deiner Quelle für die
Folgetage trotzdem die eedc-Prognose — bei Solcast für beide Tage, bei Solar Forecast ML
für Übermorgen. Der Grund war schlicht: eedc hat dort nur das **Stundenprofil** deiner
Quelle ausgewertet und den **Tageswert**, den dieselbe Quelle danebenstellt, nicht
gelesen.

Jetzt gilt die Reihenfolge **Tageswert der Quelle → ihr Stundenprofil → eedc**. Deckt
deine Quelle einen Tag wirklich nicht ab, steht klein „eedc" an genau diesem Tag — nur
dann. Gemeldet von **Burkard** im simon42-Forum, mit gegengerechneten Zahlen.

⚑ *Auswertungen → Prognose* hat schon immer alle Tage aus der Quelle gelesen; *Cockpit →
Aussicht* und die Home-Assistant-Sensoren rechnen weiterhin bewusst mit der
eedc-Prognose.

**Die Prognose-Sensoren tragen eine Nachkommastelle**

Die PV-Prognose-Sensoren in Home Assistant standen als ganze Zahlen da. Für einen
Jahresertrag ist das richtig — bei 12.345 kWh sind Nachkommastellen Scheingenauigkeit.
Eine Tagesprognose bewegt sich aber zwischen 0 und 60 kWh, und dort fällt *Rest heute*
über den Nachmittag in Ein-Kilowattstunden-Stufen statt gleichmäßig.

⭐ **Der eigentliche Grund ist eine Summe:** *Rest heute* plus das heute bereits Erzeugte
ergibt *heute (nachgeführt)*. Auf ganze Zahlen gerundet ging diese Rechnung sichtbar
nicht mehr auf. Ebenfalls **Burkard**, der den Wert über einen ganzen Nachmittag gegen
das Stundenprofil nachgerechnet hat.

⚠ Alle übrigen kWh-Sensoren bleiben ganzzahlig; Namen und Entitäten ändern sich nicht.

**Wer per MQTT liefert, bekommt dieselbe Zähler-Regel wie alle anderen**

eedc sagt zu: *Entweder die Anlagensumme oder die Einzelwerte — nie beides.* Sobald ein
Erzeuger einen eigenen kWh-Zähler bekommt, zählt für Tag und Stunde nur noch, was je
Erzeuger gemessen ist. Im MQTT-Betrieb galt das nicht: Dort gewann das anlagenweite
Topic, und die je Wechselrichter gemessenen Werte zählten nur, wenn es fehlte.

Jetzt gilt in beiden Betriebsarten dieselbe Reihenfolge: **gemessene Einzelwerte → sonst
der Anlagen-Zähler → sonst die Leistungs-Integration.**

⚠ **Wenn du das Anlagen-Topic schickst und nur einen von mehreren Wechselrichtern**, wird
deine Heute-Zahl kleiner — eedc rechnet dann mit dem, was wirklich gemessen ist. Der
Daten-Check nennt dir das Gerät, dem der Zähler fehlt. Wer nur das eine **oder** das
andere schickt, merkt keine Änderung.

**Die Grundlast, Nacht für Nacht**

In *Auswertungen → Tabelle* führt der Spalten-Picker in der Tagesansicht die neue Spalte
**„Grundlast"** — den Nacht-Sockel *dieser einen* Nacht. Damit lässt sich ein Versuch
auswerten: Wer ein Gerät über Nacht abschaltet, sieht am nächsten Morgen, was es
gekostet hat. Im Tagesverbrauch geht so etwas unter — 50 Watt über acht Stunden sind
0,4 kWh neben vielleicht 20 kWh. Gewünscht von **OB73-gif**.

⚠ Die Spalte hat bewusst keine Summen- oder Durchschnittszeile: Ein Median lässt sich
nicht addieren, und der Durchschnitt mehrerer Nächte wäre nicht die Grundlast, die
*Cockpit → Monat* nennt. Beide Zahlen stimmen und beantworten verschiedene Fragen.

**Zahlen, die sagen, was sie sind**

- **Wo eedc nichts bewertet, steht „—".** In *Auswertungen → ROI* rechnet eedc bei
  **Wallbox** und **Sonstiges** keine Einsparung selbst — dort zählt allein das gepflegte
  Feld *Ertrag/Jahr*. War es leer, stand trotzdem eine Zahl da, bei gepflegten
  Betriebskosten sogar ein negativer Betrag. Jetzt bleiben Einsparung, ROI, Amortisation
  und CO₂ dieser Zeile leer, und der Tooltip nennt den Grund. Die Anschaffungskosten
  zählen weiter.
- **Die Speicher-Kapazität steht so da, wie du sie gepflegt hast** — aus 7,5 kWh wurde in
  der Zeile unter den Vollzyklen „8 kWh". Gerechnet wurde immer mit dem gepflegten Wert;
  jetzt stimmt auch die Beschriftung (**Burkard**).
- **Cockpit → Jahr/Gesamt sagt, warum zwei Zahlen verschieden weit reichen.** Die
  Kennzahlen oben zählen jeden Monat mit Daten, die Energie-Bilanz darunter nur die
  abgeschlossenen. Beide Zeiträume standen schon dabei — **warum** sie sich
  unterscheiden, jetzt auch (**Burkard**).
- **Beim Eintippen der nutzbaren Kapazität** steht daneben, was eedc daraus macht
  (**cbrosius**).

**Hinweise, die man auch auflösen kann**

- **Nach einem Geräte-Tausch meldet der Daten-Check nicht mehr die Zeit davor.** Wer
  seinen Speicher aufrüstet und dabei dem Handbuch folgt, bekam eine Warnung über die
  gesamte Zeit *vor* dem Wechsel — an diesen Tagen gab es aber nur einen Speicher. Der
  Check fragt jetzt für jeden Tag, wie viele Geräte an *diesem* Tag da waren
  (**Radiocarbonat**).
- **Die „Beheben"-Verweise führen direkt an die richtige Stelle** — und wo ein bestimmter
  Monat fehlt, gleich in die Erfassung genau dieses Monats (**Radiocarbonat**).
- **Der Zähler-Hinweis nennt seine teuerste Folge.** Fehlt ein kWh-Zähler, bleibt nicht
  nur eine Auswertung leer: Der bilanzielle **Hausverbrauch** wird zu niedrig, und mit ihm
  die **Grundlast**. Beide Meldungen sagen das jetzt (**OB73-gif**).

---

## v4.0.36 — 31. August 2026

**Ein Monat als Bericht, und drei Zahlen, die wieder zusammenpassen**

**Ein Monat, ein Dokument**

eedc kannte vier PDF-Berichte — Jahresbericht, Finanzbericht, Infothek-Übersicht,
Anlagendokumentation — und **keiner ließ sich auf einen Monat stellen**. Wer die Zahlen
eines einzelnen Monats ablegen oder weitergeben wollte, hatte dafür keinen Weg.

Unter *Einstellungen → Berichte & Dokumente* steht jetzt der **Monatsbericht**, und er
sieht aus wie deine Monatsansicht: Kennzahl-Kacheln, Anteils-Leisten für die
PV-Verteilung und die Kategorien, ein **Verlaufs-Diagramm** mit einem Balken je Tag,
das **typische Tagesprofil** über 24 Stunden und die **Spitzenstunden** für Netzbezug
und Einspeisung. Dazu Vorjahresvergleich, Prognose, Grundlast, Speicher, Wärmepumpe,
E-Mobilität, Balkonkraftwerk, Sonstiges, Finanzen und CO₂.

⭐ **Mit Community-Vergleich:** Deine Werte stehen dem Median aller Anlagen gegenüber,
die ihre Zahlen für **denselben Monat** geteilt haben — samt der Angabe, gegen wie viele
Anlagen verglichen wurde.

**Du entscheidest beim Erzeugen, was drinsteht:** genau ein Monat (voreingestellt der
neueste erfasste) und fünf Themenschalter — Energie, Komponenten, Finanzen, CO₂ und
Community.

⭐ **Und er kann aussehen wie *deine* Monatsansicht.** Hast du dort Anzeigen geparkt,
bietet der Dialog an, sie wegzulassen; der Schalter erscheint nur, wenn wirklich etwas
geparkt ist, und was er weggelassen hat, steht am Ende des Dokuments.

⚠ **Die geparkte Auswahl liegt in deinem Browser, nicht in der Anlage.** Wer am Tablet
parkt und am PC den Bericht zieht, bekommt dort den vollständigen Bericht.

⚠ **Tage ohne gemessene Erzeugung bekommen keinen Balken**, auch keinen der Höhe null —
eine Null-Säule neben echten Werten würde behaupten, an diesem Tag sei nichts erzeugt
worden. Wie viele Tage gemessen wurden, steht als Zeile daneben.

⚑ **Ist der Community-Server nicht erreichbar, entfällt allein dieser Abschnitt.** Der
übrige Bericht entsteht vollständig — ohne Gedankenstriche und ohne Fehlermeldung.

⛔ **Es gibt bewusst kein „anonymisiert".** Ein PV-Monatsbericht ist über Ertragsprofil,
Standort und Tarif praktisch eindeutig; diese Zusage wäre nicht zu halten. Wer anonym
vergleichen will, nutzt weiterhin den Community-Vergleich mit seiner Kennung.

Gewünscht von **OB73-gif**.

**Drei Zahlen im Live-Cockpit, die sich nicht addierten**

Im Block *Solar-Aussicht* standen „heute erwartet", „verbleibend" und der bereits
gemessene Ertrag nebeneinander — und ergaben zusammen nicht die Kopfzahl. Bei einem
Melder waren es 6,9 kWh gemessen plus 9,0 kWh verbleibend gegen 28,7 kWh erwartet, bei
einem zweiten 23,5 kWh erzeugt gegen eine Kopfzahl von 17,6 kWh.

**Betrifft dich das?** Nur, wenn du als Prognosequelle **Solcast oder SFML** eingestellt
hast. Dort folgte der Tageswert deiner Wahl, während „verbleibend" und der nachgeführte
Wert immer aus der eedc-eigenen Prognose kamen: drei Zahlen aus zwei Rechenwegen.

**Jetzt stammen alle Zahlen des Blocks aus derselben Quelle** — auch Rest, nachgeführter
Tageswert und die Vor-/Nachmittagsaufteilung. Damit gilt wieder *bisher gemessen + Rest
= Tageswert*, eine Bilanz, die du nachrechnen kannst.

⚑ **Die Kopfzahl „Heute" ist der nachgeführte Wert**; die ursprüngliche Tagesprognose
steht klein daneben — an ihr wird morgens geplant und abends bewertet.

⚠ **Deckt deine Quelle einen Tag nicht ab, steht „eedc" dabei**, statt still eine fremde
Zahl unter ihrer Überschrift zu zeigen. **Liefert sie gar kein Stundenprofil, gibt es
keinen Rest** — ihn aus der Kurvenform einer anderen Quelle zu bilden wäre genau die
Vermischung, die hier verschwindet.

⚑ **Was der Bildschirm zeigt, geht bei Solcast/SFML ab jetzt bewusst vom HA-Sensor ab.**
Die MQTT-/HA-Prognosesensoren tragen weiterhin **immer** die eedc-eigene Prognose — Solcast
und SFML liegen über ihre eigene Home-Assistant-Integration ohnehin nativ dort, ein zweiter
Export wäre eine zweite Stelle, an der Zahlen auseinanderlaufen können. Die Sensor-Referenz
sagt das jetzt ausdrücklich. **An den Sensorwerten selbst ändert sich nichts.**

⚠ **Wer die eedc-Standardquelle nutzt, sieht keine einzige veränderte Zahl.**

**Was du tun musst:** Nichts. Deine Daten sind unberührt, es ändert sich allein, welche
Zahlen der Block nebeneinanderstellt.

Gemeldet von **Burkard** und **rapahl**, am selben Tag und aus entgegengesetzter Richtung.

**Deine Prognose-Sensoren werden gefunden — auch auf Englisch**

Wer Home Assistant auf **Englisch** eingerichtet hat, dessen SFML- oder Solcast-Entitäten
heißen nicht so, wie eedc sie suchte: Die Erkennung lief über eine Liste deutscher
Namensteile. Ein Melder hatte sechs Entitäten namens `sensor.none_…` — eedc fand **null**
davon und sagte es nicht einmal. Er half sich mit sechs Vorlagen-Sensoren, die seine
eigenen Werte unter den gesuchten deutschen Namen spiegeln.

**Jetzt fragt eedc Home Assistant, welche Entitäten zu der Integration gehören**, und
erkennt ihre Rolle an der internen Kennung, die die Integration selbst vergibt. Beides ist
unabhängig davon, in welcher Sprache du eingerichtet hast, wie deine Entitäten heißen und
ob du sie später umbenannt hast.

⚑ **Was eedc gefunden hat, steht unter *Einstellungen → Stammdaten* direkt unter der
Quellenwahl** — Rolle für Rolle, samt der Angabe, auf welchem Weg gesucht wurde.

**Was du tun musst:** Nichts, wenn bisher alles stimmte — es werden dieselben Sensoren
gefunden wie zuvor, zusätzlich die, die anders heißen. Wer sich mit Vorlagen-Sensoren
beholfen hat, kann sie nach dem Update abbauen; sieh vorher unter *Stammdaten* nach, dass
dort die Rollen als gefunden stehen.

Gemeldet von **Burkard**.

**ROI und Amortisation: zwei Sensoren springen einmalig**

Der Jahresbericht und zwei Home-Assistant-Sensoren rechneten die Mehrkosten deiner Anlage
als *Summe aller Anschaffungen minus Summe aller Alternativen* — über die ganze Anlage und
**ohne Untergrenze**.

**Betrifft dich das?** Ja, wenn du mindestens eine Komponente mit einer **teureren**
Alternative pflegst. Der häufigste Fall ist ein E-Auto, dem ein teurerer Verbrenner
gegenübersteht. Dessen Überschuss zog die Mehrkosten **aller anderen** Positionen mit
herunter: Der Nenner wurde zu klein, Rendite und Amortisationsfortschritt fielen zu
günstig aus.

⭐ *Cockpit → Übersicht*, *Auswertungen → ROI*, die Aussichten und der Wallbox-Hub rechnen
diese Größe längst richtig — sie klemmen je Position bei null. Jahresbericht und Sensoren
waren die einzigen Orte mit einer eigenen Vorschrift.

⚠ **Die beiden Sensoren *ROI* und *Amortisation* springen deshalb einmalig:** Die
Amortisation wird länger, der ROI kleiner. In einem gerechneten Beispiel 7,8 statt 10,4
Jahre. **Die neue Zahl ist die richtige.** Weil Home Assistant seine Langzeitstatistik
nicht rückwirkend neu rechnet, bekommt die Kurve an dieser Stelle einen einmaligen Knick.

**Was du tun musst:** Nichts. Deine Daten ändern sich nicht, nur die Auswertung. Wer keine
Alternativkosten pflegt oder überall günstigere, merkt gar nichts.

**Der gepflegte PV-Anteil der Wärmepumpe wirkt jetzt auch in der Prognose**

Unter *Cockpit → Aussicht* schätzt eedc den Eigenverbrauch aus einem Modell, solange keine
eigene Historie vorliegt — und rechnete dabei mit einem festen Wert, statt das Feld
*„PV-Anteil (%)"* an deiner Wärmepumpe zu lesen.

**Betrifft dich das?** Nur, wenn du eine Wärmepumpe erfasst hast und dort einen eigenen
Anteil gepflegt hast, aber noch keine vollständige PV-Bilanz vorliegt. Wer einen
niedrigeren Anteil eingetragen hatte, sah trotzdem eine zu optimistische
Eigenverbrauchs-Ersparnis und einen zu hohen Netto-Ertrag.

⭐ **Der Wert bedeutet jetzt, was am Feld steht.** Trägst du 30 % ein, deckt die Prognose
übers Jahr 30 % des Wärmepumpen-Stroms aus PV — vorher waren es rund 38 %.

⚑ **Die jahreszeitliche Verteilung bleibt erhalten**, und das ist der Punkt: Im Januar
zieht eine Wärmepumpe am meisten, während das Dach am wenigsten liefert — der Anteil liegt
dort also deutlich unter dem Jahresmittel und im Sommer darüber.

**Was du tun musst:** Nichts. Sobald eigene Monatswerte vorliegen, rechnet eedc ohnehin mit
den gemessenen Quoten.

**Vier Hinweise sagen jetzt die Wahrheit über sich selbst**

Kein Rechenweg war falsch — aber zwei der vier rieten zu einer Änderung, die niemand
braucht:

* Ein zugeordneter Kombi-Sensor **„Netz (±)"** galt als *„wirkungslos, wird ignoriert"*,
  sobald daneben die getrennten Felder für Einspeisung und Netzbezug einen Eintrag trugen
  — auch wenn dort **nie eine Nachricht ankam**. Ignoriert wurde er nie. Jetzt entscheidet
  auch der Hinweis den **Messwert**, nicht den Eintrag.
* Derselbe Preis-Sensor am dynamischen Stromtarif **und** am Ø-Ladepreis des Speichers galt
  als *„Doppelzählung, nur einem Feld zuordnen"* — ein Rat, der eine richtige Zuordnung
  entfernt hätte. Ein Preis wird nicht summiert; die Warnung gilt jetzt nur noch für
  **Mengen** wie Kilowattstunden und Kilometer.
* *„Ø Ladepreis fehlt"* sagt jetzt, **welcher** gemeint ist. Es gibt zwei Größen mit fast
  gleichem Namen: die Annahme aus den Stammdaten, aus der Prognose und ROI rechnen, und den
  gemessenen Monatswert. Wer den Sensor zugeordnet hatte und den Wert danebenstehen sah,
  las die Meldung als Widerspruch.
* Ein Satz neben einer Auswahlliste nannte nur den Zustand („ist bereits zugeordnet").
  Daneben liest sich das als Aufforderung, etwas zu tun — er sagt jetzt, dass nichts zu tun
  ist.

Gemeldet von **rapahl**.

**Die PDF-Berichte rechnen und schreiben wie der Rest der App**

Finanzbericht und Anlagendokumentation schrieben ihre Zahlen **englisch**: „7.9 Jahre",
„12.32 kWp", „10.0 kWh" in einem ausgelieferten Dokument. Der Jahresbericht machte es von
jeher deutsch, seine Formatierung lag aber in seiner eigenen Vorlage und war für die
anderen Berichte gar nicht erreichbar. Alle vier nehmen sie jetzt aus **einer** Quelle.

⚠ **Eine Ausnahme bleibt bewusst stehen:** Die Koordinaten in der Anlagendokumentation
behalten den Dezimalpunkt. Sie sind dort kein Messwert zum Lesen, sondern ein Wert zum
Weitergeben — mit Komma ließen sie sich weder in eine Karte noch in ein Formular
übernehmen.

**Der Dokumente-Dialog räumt auf**

Die Einstellungen eines Dokuments standen bisher **außerhalb** seiner Karte: der
Jahresbericht-Zeitraum in einem Kasten über allen Karten, die Monatsbericht-Optionen in
einem Kasten darunter. Beide sahen aus, als gälten sie für alles. **Jetzt stehen sie in
der Karte, die sie steuern.**

Dazu: Das Auswahl-Kästchen fürs Sammel-ZIP lag genau auf dem Download-Symbol und verdeckte
es. Es gibt jetzt oben rechts einen Schalter **„Mehrere als ZIP"**, und im Sammel-Modus
wählen dieselben Karten aus, statt zu laden. Die Beta-Kennzeichnung an Anlagendokumentation
und Finanzbericht ist entfallen, ebenso der Feedback-Link auf ein inzwischen geschlossenes
Issue. Und der Zeitraum-Wähler passt wieder in seine Karte, statt über den Rand zu stehen.

---

## v4.0.35 — 30. August 2026

**Eine Auswahl, die sich zurücknehmen lässt**

Wer am Wärmepumpen-Gerät den **„Fremdanteil auf den Zählern"** einmal gesetzt hatte,
kam **nicht mehr auf „Kein Fremdanteil" zurück**. Die Auswahl wurde beim Speichern
stillschweigend verworfen — während sich die beiden anderen Werte speichern ließen.

**Betrifft dich das?** Nur, wenn du dieses Feld angefasst hast. Dann aber spürbar:
Ein gesetzter Fremdanteil ist für eedc die Aussage „Zähler und Nutzen stehen für
verschiedene Dinge" — es zeigt dann bewusst **keine Arbeitszahl** mehr, sondern den
Grund. Wer die drei Lagen nur durchprobiert hat, um sie zu verstehen, blieb also ohne
Arbeitszahl und ohne Weg zurück.

**Dieselbe Ursache traf zwei weitere Felder**, die bisher niemandem aufgefallen sind:

* Die **Kopplung** eines Speichers ließ sich nicht auf *„Automatisch (aus der
  Zuordnung)"* zurückstellen.
* Ein versehentlich eingetragener **Verbrenner-Verbrauch** an einem E-Auto machte aus
  einem reinen Stromer dauerhaft einen Plug-in-Hybrid.

**Was du tun musst:** Nichts weiter — stell das Feld einfach wieder auf den Wert, den
du haben willst. **Deine Mengen waren nie betroffen**, weder hier noch bei den beiden
anderen Feldern; es ging immer nur um die Angabe selbst und die Kennzahl, die daran
hängt.

Gemeldet von **rapahl**.

---

## v4.0.34 — 29. August 2026

**Der Tarif kennt jetzt die Uhrzeit**

Wer zu bestimmten Zeiten einen anderen Arbeitspreis zahlt — „täglich 19 bis 20 Uhr
nur die Hälfte", klassischer Nachtstrom von 22 bis 6 Uhr —, konnte das in eedc
**nirgends hinterlegen**. Ein Tarif galt für einen Zeitraum in *Tagen* und kannte
keine Uhrzeit.

Unter *Einstellungen → Strompreise* trägst du am Tarif jetzt ein **Zeitfenster**
ein: Von, Bis, Preis und Wochentage. Mehrere Fenster sind möglich, und ein Fenster
darf über Mitternacht laufen.

**Gerechnet wird mit deinen gemessenen Stundenwerten.** Jede Stunde bekommt den
Preis, der zu ihr gehört, und daraus entsteht der Monatspreis. Er steht in
*Cockpit → Monat* als **„Ø-Preis HT/NT"** — bewusst unter eigenem Namen, damit er
sich nicht mit dem Arbeitspreis aus deinen Stammdaten verwechseln lässt.

⚠ **Ohne Stundenwerte rechnet eedc mit dem Preis aus den Stammdaten**, also mit dem
Hochtarif und damit zu hoch. Wie viele Kilowattstunden in dein Fenster gefallen
sind, weiß eedc nur, wenn der Netzbezug über einen zugeordneten Sensor läuft. Der
Daten-Check sagt es dir und nennt beide Wege — Sensor zuordnen, oder im
Monatsabschluss unter *Ø Strompreis* den Wert aus deiner Abrechnung eintragen; der
schlägt beides.

⛔ **Feiertage kennt eedc bewusst nicht**, Wochentage schon. Ein Feiertagskalender
gilt je Bundesland und Kanton — ein falscher erzeugt still einen falschen Preis.

⚑ **An bestehenden Tarifen ändert sich keine Zahl.** Und die dynamischen
Börsenpreis-Tarife (Tibber, aWATTar, EPEX) sind davon unberührt: Sie lesen
Marktpreise und sind etwas anderes als ein fester Zweipreistarif.

Gewünscht von **MeinerB**.

**Der Nachrüstpreis für mehr Speicher ist jetzt deiner**

Die Auswertung *„Wäre ein größerer Speicher besser?"* rechnete ausnahmslos mit
einem Richtwert von **500 € je kWh** — für alle Anlagen gleich, ohne Möglichkeit,
eine eigene Zahl einzusetzen. Daran hängt kein Zwischenwert, sondern ein **Urteil**:
Unter 15 Jahren sagt eedc „amortisiert in gut X Jahren", darüber „das rechnet sich
nicht".

Wer günstiger nachrüstet, bekam eine entsprechend zu lange Dauer — bei 3,2 kWh für
1.000 € statt der angenommenen 1.600 € ist das **Faktor 1,6**, und damit womöglich
ein „rechnet sich nicht" für etwas, das sich zu deinem Preis rechnet.

**Jetzt steht neben dem Regler ein Feld für den Preis je kWh.** Bleibt es leer, gilt
weiter der Richtwert, und der steht als Vorgabe im Feld.

⛔ **Der Wert wird bewusst nicht gespeichert** — er gehört zu dieser einen
Überlegung, nicht zum Gerät. Ein abgelegter Preis würde sonst auch für einen zweiten
Speicher gelten, für den er nie gemeint war. Ebenfalls von **MeinerB**.

**Wärmepumpe: der Heizstab hat endlich einen Namen**

Am Wärmepumpen-Gerät gibt es das Feld *„Fremdanteil auf den Zählern"*. Seine Lage
*„Ein zweiter Erzeuger speist denselben Heizkreis"* nannte als Beispiel bisher
ausschließlich einen **Gas- oder Ölkessel**.

Bei **Daikin- und Nibe-Anlagen** ist der Regelfall aber ein anderer: Der Heizstab
wird beim **Strom** getrennt gezählt, seine **Wärme** läuft durch denselben
Wärmemengenzähler. Wer sich in der Beschreibung nicht wiederfand, ließ *„Kein
Fremdanteil"* stehen — und bekam eine **systematisch zu hohe Arbeitszahl, ohne
jeden Hinweis**. Die vorhandene Warnschwelle schlägt nur nach unten aus.

**Der Heizstab steht jetzt in beiden Beschreibungen**, und im Handbuch *Wärme &
Klima* stehen zwei Fragen daneben, mit denen du deine Lage in zehn Sekunden
bestimmst.

**Was du tun musst:** Nichts, wenn deine Wärmepumpe der einzige Erzeuger am
Wärmezähler ist. Läuft ein Heizstab oder ein zweiter Kessel durch denselben Zähler,
sieh einmal in das Feld — eedc lässt die Arbeitszahl dann weg und schreibt den Grund
daneben, statt eine zu gute zu zeigen. **Keine deiner Mengen ändert sich dabei.**

⛔ **Herausgerechnet wird der Fremdanteil nicht.** Dafür bräuchte es eine Annahme
über sein Verhältnis von Strom zu Wärme, und die wäre geraten. Wer von Hand
bereinigt, weiß, wo seine Annahme sitzt — eedc würde sie verstecken.

Gemeldet von **rapahl**, und zwar als Widerspruch: *„So einfach ist das nicht."*

**Der Tag beantwortet dieselben Fragen wie der Monat**

Unter *Cockpit → Monat* steht die Arbeitszahl getrennt für **Heizen, Warmwasser und
Kühlen** — immer, mit einer Zahl oder mit dem Grund, warum es keine gibt. Unter
*Cockpit → Tag* fehlten dieselben drei Zeilen **ersatzlos**. Nicht als „—", sondern
gar nicht, und damit war „nicht getrennt gemessen" von „gibt es hier nicht" nicht zu
unterscheiden.

Jetzt antwortet der Tag wie der Monat. **Geschätzt wird nichts:** Fehlt ein Zähler,
steht der Grund da.

⚠ **Kühlen bekommt bewusst keine Tages-Zahl.** Die Kältemenge wird nicht je Tag
aufsummiert — eine erfundene Erklärung wäre teurer als die fehlende Zeile.

Angeregt von **MartyBr**, der den Tageswert für den Vergleich mit der
Außentemperatur nutzen will.

**Wer sein Auto oder einen Speicher unter „Sonstiges" entlädt, sieht wieder die richtige Autarkie**

Zwei Geräte fielen in *Cockpit → Live* aus der Bilanz, und beide auf dieselbe Weise:
Ihre Rolle war eedc bekannt, wurde aber eine Zeile später aus dem **Namen** neu
erraten.

* **Ein bidirektionales E-Auto (V2H)**: Beim Entladen ins Haus stand die Autarkie zu
  niedrig (67 % statt 86 %), beim Laden die Eigenverbrauchsquote zu hoch (100 %
  statt 33 %).
* **Ein Speicher, den du unter *Sonstiges* mit der Kategorie „Speicher" führst**:
  Seine **Entladung** wurde als Hausverbrauch gebucht statt als Erzeugung —
  dieselben rund 19 Prozentpunkte.

**Deine erfassten Mengen waren immer richtig**, betroffen waren allein die beiden
Live-Quoten.

⚠ Ein gewöhnliches, nicht bidirektionales E-Auto ändert sich **nicht** — und ein
Speicher, der als eigener Gerätetyp angelegt ist, war nie betroffen.

**Eine Lücke bleibt eine Lücke**

Der durchgehende Faden dieser Version: Wo eedc etwas **nicht** gemessen hat, steht
das jetzt da — statt einer Null, die wie eine Messung aussieht.

* **PV-Erzeugung**: Fehlt bei *einem* deiner Strings der Monatswert und ist auch
  kein Gesamtwert hinterlegt, kann eedc die Anlagensumme nicht bilden. Sie sagt es
  jetzt, statt zu wenig auszuweisen.
* **Stundentabelle**: Der Hausverbrauch entsteht als Differenz. Fehlte einem Gerät
  der Wert **einer einzelnen Stunde**, wurde es mit 0 abgezogen und der
  Hausverbrauch stand um dessen Verbrauch zu hoch. Jetzt bleibt die Zelle leer.
  ⚠ Anlagen ohne das jeweilige Gerät ändern sich nicht — unterschieden wird über
  den **ganzen Tag**.
* **Ein gemessener Null-Ertrag** ist wieder eine Null: Im Prognosen-Vergleich stand
  für den heutigen IST-Ertrag ein „—", sobald er exakt 0 kWh betrug — also nachts,
  bei Schnee und an dunklen Wintertagen.
* **Verbrauchsprofil**: Wer seine Zählerstände per **MQTT** liefert und dessen
  Zähler zurückspringt (Geräteneustart, Firmware-Update), bekam für diese Stunde
  eine **0 kW** als vollwertige Messung ins Profil geschrieben. Weil das Profil ein
  Mittelwert über sieben Tage ist, zog eine wiederkehrende Null denselben Slot
  dauerhaft nach unten. Jetzt liefert eine solche Stunde gar keinen Wert.

**Bei mehreren Wärmeerzeugern rechnet der Gas-Vergleich auf einer Menge**

Hast du **mehr als einen Wärmeerzeuger** und trägt einer davon *„Nichts ersetzt
(Neubau)"* — der Normalfall, sobald eine **Split-Klimaanlage** neben einer
Wärmepumpe steht —, dann verglich eedc die eingesparten Gaskosten nur für die
**ersetzenden** Geräte, zog aber den Stromverbrauch **aller** ab. Die ausgewiesene
Ersparnis war dadurch zu klein: gemessen 704 € statt 1.058 €.

Dieselbe Ungleichheit steckte in der **CO₂-Ersparnis des Jahresberichts**: Sie
buchte die Wärme der ganzen Anlage als vermiedenes Gas und schwieg nur dann, wenn
**kein einziges** Gerät etwas ersetzte.

⚠ **Wer genau einen Wärmeerzeuger hat, sieht keine Änderung.** Die
Verbrauchsanzeigen bleiben bewusst bei allen Geräten — sie beschreiben deine Anlage,
nicht die Grundmenge eines Vergleichs. Aufgefallen an einer Rückmeldung von
**dietmar1968**.

**Der Daten-Check sieht mehr als die PV**

Bisher verglich die Prüfung *Datenquellen-Drift* ausschließlich die **PV-Tagessumme**
mit dem, was Home Assistant für denselben Tag ausweist. Für **Wallbox, E-Auto und
Wärmepumpe** gab es diesen Abgleich überhaupt nicht — obwohl diese Werte nicht nur
die Energiebilanz tragen, sondern auch Amortisation, Ersparnis und CO₂.

Jetzt gibt es **einen Eintrag je Gerät** mit dem Tag der größten Abweichung als
Beleg, bei denselben Schwellen wie bisher (mindestens 2 kWh **und** mindestens 5 %).

⚠ **Je Gerät, nicht als zweite Summe** — in einer gemeinsamen Summe würde ein Plus
an der Wärmepumpe ein Minus an der Wallbox ausgleichen, und übrig bliebe eine
unauffällige Null.

Neu meldet der Check außerdem eine **Ladung, die mehr PV enthält, als sie groß ist**.
In deinen Auswertungen stand deshalb keine falsche Zahl — und genau das war das
Problem: eedc rechnet in dieser Lage mit *PV + Netz* weiter und legt deinen
Gesamtwert beiseite. Du siehst also eine Ladung, die du nie erfasst hast, und
erfährst nie, dass einer der beiden Werte falsch ist. **Ohne Reparatur-Knopf:**
Welcher der beiden stimmt, kann eedc nicht wissen.

**Kleinere Korrekturen**

* **Community-Vergleich der Jahresarbeitszahl**: *Übersicht* verglich mit Anlagen
  **derselben Wärmepumpen-Art**, *Komponenten* mit dem Schnitt über **alle** — zwei
  Zahlen für dieselbe Kennzahl. Jetzt gilt überall dieselbe Bezugsgruppe, und die
  Art wird nur genannt, wenn auch gegen sie gerechnet wurde.
* **14-Tage-Prognose**: Sie rechnete mit dem Anlagenbestand von **heute**, auch für
  Tage, an denen er ein anderer ist. Wer ein **Stilllegungs- oder
  Anschaffungsdatum** gepflegt hat, bekommt jetzt für jeden Tag den Bestand
  *dieses* Tages.
* **HA-Export**: Der Strompreis-Sensor nannte den falschen Wert, sobald ein
  Spezialtarif (Wärmepumpe, Wallbox) der zuletzt gepflegte war.
* **Vergleichs-Angaben** („▲ 0,8") widersprachen den Zahlen, zwischen denen sie
  standen — sie wurden aus ungerundeten Werten gebildet und neben gerundete
  gestellt.
* **Ein stillgelegter Speicher** konnte eine Warnung auslösen, die sich nicht
  wegräumen ließ.
* **Vor dem Entfernen von Messwerten** sagt eedc jetzt, was ein Zählerstand ist —
  der Hinweistext galt vorher für jede Datenart gleich.
* **Der Vermerk nach einer Zuordnungsänderung** schrieb „Betriebsmodus ()" — bei
  einem Zustandsfeld ist die Einheit leer, und das gehört nicht in die Klammer.
* **Die Karten-Ansicht schmaler Bildschirme** hat wieder eine gemeinsame Vorlage.
* **Die Sensor-Referenz** zeigt jetzt, wie du an die **Stundenpreise** kommst — sie
  stecken als Attribut im Rang-Sensor, und das stand nirgends (Rückmeldung von
  **rapahl**).

---

## v4.0.33 — 28. August 2026

**Du entscheidest, welche Sensoren nach Home Assistant gehen**

Seit v4.0.30 schickt eedc auch die Werte einzelner Komponenten nach Home
Assistant. Bei manchem kommt damit mehr an, als er braucht — und **Aufräumen in
Home Assistant hilft nicht**: rapahl hat es auf den Punkt gebracht, *„die kann
man zwar bereinigen, aber in der Registry bleiben die drin"*. Beim nächsten
Erkennungslauf ist der Sensor wieder da. Knallfrosch hat am selben Tag dasselbe
gemeldet.

**Deshalb sitzt die Abwahl jetzt dort, wo sie wirken kann: bei eedc.** Unter
*Einstellungen → Home-Assistant-Export* kannst du **jeden Sensor einzeln
abwählen**. eedc nimmt ihn dann wirklich zurück — er kommt nicht beim nächsten
Neustart wieder.

**Voreingestellt bleibt alles an, und das mit Absicht.** Ein abgeschalteter
Sensor zeichnet nichts auf, und diese Lücke lässt sich später nicht nachholen:
Wer einen Wert einschaltet, weil er ihn heute braucht, bekommt ihn ab heute —
für die Vergangenheit gar nicht. Eine Voreinstellung wäre also eine Wette
darauf, was du später einmal brauchst. Abwählen kostet dagegen nur Platz, und
den bekommst du zurück.

⚠ **In Home Assistant räumt eedc nicht auf.** Die Entität verschwindet, deine
dort schon aufgezeichnete Historie bleibt liegen — eedc fasst weder die
Registry noch die Statistik an. Die Rückfrage vor dem Speichern sagt dir das.

**Kilometer und Ladevorgänge zählen jetzt auch über MQTT**

Das Feld für gefahrene Kilometer bot dir ausdrücklich den *kumulativen
km-Zähler* deiner Auto-Integration an — eingelöst war das aber nur, wenn du
eedc mit Home Assistant betreibst. August (gruaGit) hat nachgehakt, warum sein
Zählerstand nicht mitgeschrieben wird, und er hatte recht: **Der Widerspruch
war unserer.**

Wer per MQTT liefert, bekommt den Vorschlag jetzt genauso. Vorgeschlagen wird
dabei immer die **Differenz** — die 1001 Kilometer des Monats, nie der
Tachostand von 13272. Die Ladevorgänge fahren mit.

**Ein Zähler, der jede Nacht auf null springt, bekommt keine Monatsmenge mehr**

Schickst du per MQTT einen *„…heute"*-Zähler, stand unter *Cockpit → Monat*
bisher eine Zahl, die aus dem ersten und letzten Stand des Monats gerechnet
war. Bei einem täglich zurückgesetzten Zähler ist das der Wert **eines einzigen
Tages** — im Versuch **5,6 statt 140 Kilowattstunden**. Sie sah nicht falsch
aus, und sie kam ungefragt.

**Ab jetzt sagt eedc dort lieber nichts, als etwas Falsches.**

**Hochgerechnet wird sie auch nicht**, obwohl es ginge — eedc schreibt die
Stände ja stündlich mit und käme damit auf etwa 3 % zu wenig.

**Der Grund liegt aber tiefer als diese 3 %.** Ein Zähler, der jede Nacht auf
null springt, legt seinen Rücksprung genau auf den **Tageswechsel** — und daran
hängt fast alles, was eedc daraus macht: Tageswerte, Monatswerte, der Verlauf.
Läuft so ein Tageswechsel einmal nicht sauber durch, ist nicht eine Zahl etwas
zu klein, sondern eine ganze Reihe von Auswertungen betroffen. Deshalb rät eedc
dir seit jeher zu einem Zähler **ohne Zurücksetzen**. Eine Hochrechnung würde
diesen Rat unterlaufen, statt ihn einzulösen.

**Und der Daten-Check sagt dir jetzt, woran es liegt**

Ein abgelehnter Zähler sah bisher genauso aus wie ein Sensor, der gar nichts
liefert: leeres Feld, keine Erklärung. Der Daten-Check nennt dir jetzt die
Stelle — mit Zeitpunkt und beiden Zählerständen — und den Weg dahin zurück:
**den fortlaufenden Stand schicken**, oder beim Home-Assistant-Helfer
*Zurücksetzen* auf **„nie"** stellen.

Diesen Rat gab eedc bisher nur, während du einen Helfer **anlegst**. Wer seinen
Sensor längst zugeordnet hatte, hat ihn nie zu sehen bekommen.

⚠ **Einen Knopf zum Reparieren gibt es bewusst nicht.** eedc kann den Verlust
nicht heilen — die fehlende Energie steht in keiner Quelle. Der Hinweis
verschwindet von allein, sobald dein Zähler wieder durchläuft.

**Das Vollbild schließt mit ESC**

Hast du eine Anzeige über das ⤢-Symbol vergrößert, kamst du bisher nur über den
*Zurück*-Knopf wieder heraus — die Escape-Taste tat nichts. Das betraf jede
Stelle, an der dieses Symbol steht. **Jetzt schließt ESC das Vollbild.**

⚠ Liegt ein Kalender darüber (*Cockpit → Tag* und *→ Monat*), schließt das
erste ESC nur den Kalender, das zweite dann das Vollbild — jede Ebene für sich.

Dazu, unsichtbar aber spürbar für alle, die mit Tastatur oder Screenreader
arbeiten: **Dialoge melden sich jetzt als Dialog**, tragen ihren Titel als Namen
und geben den Fokus beim Schließen dorthin zurück, wo du ihn geöffnet hast. Das
gilt für jeden Dialog der App.

---

## v4.0.32 — 28. August 2026

**Deine eedc-Sensoren stehen wieder unter einem Dach**

Mit v4.0.30 hat eedc angefangen, auch die Werte einzelner Komponenten nach
Home Assistant zu schicken — und dabei für **jede** Komponente ein eigenes
HA-Gerät angelegt. Wer mehrere Modulflächen, einen Wechselrichter und einen
Speicher hat, bekam so eine Handvoll Geräte mit je einem einzigen Sensor,
zusätzlich zum Gerät der Integration.

Zwei Anwender haben das am selben Tag gemeldet, und sie hatten recht.

**Ab jetzt hängen wieder alle eedc-Sensoren unter dem einen Gerät deiner
Anlage.** Der Name der Komponente steht dabei im Sensornamen — „Daikin3 ECH₂O
COP Durchschnitt" statt eines eigenen Geräts „Daikin3 ECH₂O".

**Was du dafür tun musst: nichts.** Kennung und Topic hängen an der Komponente
und nicht am Gerät — Home Assistant erkennt deine Sensoren wieder und ordnet
sie nur neu ein. Entity-IDs, Verlaufsdaten und Automationen bleiben erhalten,
der angezeigte Name auch. Es entfällt **kein einziger Sensor**.

⚠ Die alten, jetzt leeren Geräte räumt Home Assistant beim nächsten Neustart
selbst weg. Bleiben sie stehen, kannst du sie einmalig von Hand löschen.

---

## v4.0.31 — 28. August 2026

**Taktet deine Anlage? Dann stimmt die Aufteilung jetzt**

Klausnn hat es im Detail nachgemessen und aufgeschrieben: Seine Panasonic-Anlage
steht auf *Kühlen*. Sobald die Solltemperatur erreicht ist, meldet sie
**Leerlauf** — und eedc warf damit den Modus weg. Die Stunde landete unter
*nicht aufgeteilt*.

**Bei einem gut geregelten Gerät ist das der größte Teil der Zeit.** Die
Aufteilung Heizen/Kühlen war damit ausgerechnet für die Geräte wirkungslos, für
die sie gedacht ist.

Home Assistant macht es richtig — dort steht „Leerlauf (**Kühlbetrieb**)". eedc
macht es jetzt genauso: **Leerlauf behält deinen eingestellten Modus.** Meldet
deine Anlage dagegen eine echte Richtung (Heizen, Kühlen, Entfeuchten, Lüften),
gilt weiterhin die.

**Was du siehst:** Bei taktenden Geräten wandert Strom aus *nicht aufgeteilt*
nach *Heizen* bzw. *Kühlen*. Deine Gesamtmenge ändert sich nicht — nur ihre
Aufteilung, und die stimmt jetzt.

**Unverändert bleibt es bei *Automatik*:** Steht dein Gerät auf `heat_cool`,
nennt es keine Richtung — dann gibt es nichts, worauf eedc zurückfallen könnte,
und geraten wird nicht.

**Wärmepumpe und Klimaanlage sind zwei Geräte — auch für die Arbeitszahl**

dietmar1968 betreibt beides: eine Bosch-Wärmepumpe und eine Bosch-Klimaanlage
mit drei Innengeräten. Im Forum schrieb er: *„Er vermengt vermutlich die
Anlagen miteinander. Anders kann ich es mir nicht erklären."*

Er hatte recht. In eedc sind beide vom Typ *Wärmepumpe*, und ihre Arbeitszahl
wurde über beide zusammen gebildet. Das darf sie nicht: Die beiden Bauarten
liefern verschiedene Nutzenergie und werden an verschiedenen Maßstäben
gemessen — eine gemeinsame Zahl wäre ein Quotient aus zwei Welten.

**Was du siehst:** Wo eedc beides zusammenfasst, steht jetzt der Grund
*„Wärmepumpe und Klimaanlage in einer Zahl"* statt einer Zahl. Und unter
**Komponenten → Wärmepumpe** hat weiterhin **jedes Gerät seine eigene
Arbeitszahl** — dort ist die Abgrenzung sauber, dort steht deine echte Zahl.

**Und die Tagesansicht sagt jetzt, welche Geräte sie zusammenzählt**

Unter *Cockpit → Monat* und *→ Jahr* stand schon immer eine Zeile
„Aggregiert aus: …" mit den Namen deiner Geräte. Im **Tag** fehlte sie — als
einzige der drei Sichten. Wer dort einen Balken mit dem Zähler **einer**
seiner Anlagen verglich, fand eine Differenz und keine Erklärung.

Die Mengen bleiben zusammengefasst, das ist richtig so — Kilowattstunden darf
man über Geräte addieren. Gefehlt hat nur die Auskunft darüber. Das gilt auch
für Speicher und E-Mobilität.

---

## v4.0.30 — 27. August 2026

**Deine Wärmepumpe sagt jetzt, was sie gerade tut**

MartyBr hat im Forum gefragt, ob das Symbol umschaltet, wenn seine Wärmepumpe
kühlt. Beim Nachsehen kam heraus: eedc **weiß** seit v4.0.21, ob dein Gerät
heizt oder kühlt — es schreibt den Betriebsmodus jede Stunde mit und teilt den
Stromverbrauch danach auf. Nur **gezeigt** hat es ihn nirgends.

Das ist jetzt an drei Stellen anders:

* **Im Energiefluss** (*Cockpit → Live*) wechselt das Symbol: Flamme beim
  Heizen, **Schneeflocke beim Kühlen**, dazu Lüften und Entfeuchten.
* **Darunter steht der Modus im Klartext** — auf dem Handy sichtbar, ohne dass
  du irgendwo hovern musst.
* **Als Sensor in Home Assistant**, damit du ihn in einer Automation abfragen
  kannst. Diesen Zustand gibt es so nur von eedc: über die Stunde stabilisiert
  und auf einheitliche Begriffe gebracht.

Wenn du keine `climate`-Quelle zugeordnet hast, ändert sich nichts — eedc
behauptet keinen Modus, den es nicht kennt. Die Zuordnung machst du unter
*Einstellungen → Datenquellen* beim Feld **Betriebsmodus**.

**Geräte-Sensoren erscheinen jetzt auch über MQTT**

Dabei ist eine Lücke aufgefallen, die schon länger bestand: Sensoren, die zu
einem **einzelnen Gerät** gehören — Arbeitszahl der Wärmepumpe, PV-Anteil des
E-Autos, Betriebsstunden — wurden nie über MQTT verschickt. Wer sein Add-on über
MQTT angebunden hat, hatte sie deshalb nicht.

Sie kommen jetzt mit. **Das heißt: in Home Assistant tauchen neue Geräte und
Entitäten auf.** Es geht nichts verloren und nichts wird umbenannt — es kommt
etwas dazu, das schon immer dazugehören sollte.

**Zwei neue Zahlen für Automationen** (Wunsch von OB73-gif)

* **PV-Prognose Vormittag/Nachmittag** — je für heute und morgen. Damit lässt
  sich abends entscheiden, ob du nachts nachlädst oder auf die Sonne wartest.
  Getrennt wird am **Sonnenhöchststand**, genauso wie in der Anzeige; die genaue
  Uhrzeit steht als Attribut am Sensor.
* **Grundlast** — der gemessene Nacht-Sockel deines Hauses, dieselbe Zahl wie in
  *Cockpit → Monat*.

**Eine Klarstellung: „Grundlast" gab es zweimal**

In *Cockpit → Live* stand bisher „Grundlast" für einen Wert aus dem
Verbrauchsprofil — bei Anlagen ohne eigene Messhistorie ist das ein
Standard-Lastprofil, also eine Schätzung. In *Cockpit → Monat* steht die
**gemessene** Grundlast. Zwei verschiedene Zahlen unter einem Namen, und wer sie
verglich, musste eine für falsch halten.

Die Live-Anzeige heißt jetzt **„Grundlast (Prognose)"**. **An den Zahlen ändert
sich nichts** — sie dürfen verschieden sein, sie sollten nur nicht gleich heißen.

**„Weitere Größen erfassen" ging nicht auf**

Der zugeklappte Abschnitt unter *Einstellungen → Datenquellen*, mit dem seit
v4.0.29 ein Kühl-, Lüftungs- oder Heizzähler an jedem Gerät hinterlegbar ist,
reagierte nicht auf den Klick. pipp086 hat es am Tag der Auslieferung gemeldet.
Er geht jetzt auf. Die Neuerung war bis dahin praktisch nicht erreichbar —
falls du sie ausprobieren wolltest und nichts passiert ist: Es lag nicht an dir.

**Wer per MQTT liefert: aus dem Zählerstand wird wieder eine Monatsmenge**

Ein eedc-MQTT-Topic trägt einen **Zählerstand** — genau so steht es in der
Topic-Liste. eedc hat ihn an zwei Stellen als *Monatswert* gelesen, und das
hat August (gruaGit) bemerkt, der eedc ohne Home Assistant betreibt und alles
per MQTT schickt.

Im **Monatsabschluss** stand deshalb neben elf Feldern „weicht ab": der
Lebenszählerstand neben dem Monatswert — 6675,3 gegen 552,75 kWh, beim Auto der
Tachostand neben den Monatskilometern. Daneben der Knopf „Sensorwert
übernehmen": **ein Klick hätte den Zählerstand als Monatswert gespeichert.**

In *Cockpit → Monat* war es kein Vorschlag, sondern die angezeigte Zahl — im
laufenden Monat verdrängte der Zählerstand deinen gespeicherten Monatswert.

**eedc bildet jetzt die Differenz über den Monat**, aus den Ständen, die es
ohnehin stündlich mitschreibt. Fehlt der Anfangsstand oder ist der Zähler
zurückgesprungen, gibt es **keinen** Vorschlag — lieber keine Aussage als eine
falsche —, und dein gespeicherter Wert bleibt stehen.

> **Was du merkst:** Wo bisher ein Zählerstand stand, steht die Monatsmenge, und
> die falschen „weicht ab"-Markierungen sind weg. Für *gefahrene Kilometer* und
> *Ladevorgänge* gibt es über MQTT keinen Vorschlag mehr — für sie schreibt eedc
> keine Zählerreihe mit, und ohne die lässt sich keine Monatsmenge bilden. Du
> trägst sie wie bisher von Hand ein.

---

## v4.0.29 — Der Zähler entscheidet, nicht die Bauart

**Ein neues Handbuch: „Wärme & Klima"**

Diese Fläche hat in den letzten Wochen am meisten Rückfragen ausgelöst — fast
alle liefen auf dieselbe Frage hinaus: **„Warum steht da ein Strich?"**

Es gibt jetzt ein eigenes Handbuch dafür, erreichbar über *Hilfe* in der App und
auf der Website. Es beantwortet der Reihe nach: was zur Fläche gehört, **welcher
Zähler welche Kennzahl möglich macht**, was eedc bewusst **nicht** sagt, was
jeder einzelne Grund bedeutet, wie du deine Sensoren zuordnest — und es rechnet
**sechs Beispiel-Anlagen** vor, von der einfachen Wärmepumpe bis zur Kombination
aus Wärmepumpe und Klimaanlage.

**Wer einen Kühlzähler hat, kann ihn jetzt zuordnen**

Bisher gab es die Kühl-Achse nur an Geräten mit der Wärmepumpenart
„Luft-Luft (Klimaanlage)". Wer an einer Luft-Wasser- oder Sole-Wasser-Wärmepumpe
einen getrennten Zähler für den Kühlbetrieb hatte, konnte ihn **nirgends**
eintragen — gemeldet von zwei Testern im Forum.

Ab jetzt entscheidet der Zähler, nicht die Bauart. Unter *Einstellungen →
Datenquellen* steht bei jedem Gerät ein neuer, zugeklappter Abschnitt
**„Weitere Größen erfassen"**. Darin liegen die Größen, die es an diesem
Gerätetyp selten gibt. Ordnest du dort einen Sensor zu, rückt das Feld nach oben
zu den anderen. Die Liste bleibt also so kurz wie bisher — und trotzdem ist kein
Fall mehr ausgeschlossen.

Neu dazu: **Leistung Kühlen (W)** als Live-Wert und die **Brauchwasser-Wärmepumpe**
als eigene Bauart, die nur noch nach Warmwasser fragt.

**Deine Arbeitszahl kann steigen, wenn du kühlst**

Wer mit derselben Anlage heizt und kühlt, hatte den Kühlstrom im Nenner seiner
Arbeitszahl — die abgeführte Wärme steht dort aber in keinem Zähler. Eine Anlage,
die im Sommer kühlt, sah dadurch aus wie eine schlechte Heizung. Für
Wirtschaftlichkeit und CO₂ rechnet eedc das seit v4.0.5 heraus; bei der
Arbeitszahl fehlte derselbe Schritt.

**Das ist eine Korrektur, keine Schönung** — die Zahl beschreibt jetzt das, was
sie behauptet: wie viel Wärme aus wie viel Strom wurde. Ist ein ganzer Zeitraum
reiner Kühlbetrieb, steht statt der Zahl der Grund dafür.

**Zwei Angaben, die eedc nicht sehen kann**

Beim Gerät stehen zwei neue Felder. **„Fremdanteil auf den Zählern"** ist für
zwei Lagen, die man den Zahlen nicht ansieht: Der Heizstab hängt am Stromzähler
der Wärmepumpe, seine Wärme läuft aber nicht über den Wärmemengenzähler — oder
umgekehrt speist ein Gaskessel denselben Heizkreis, den der Wärmemengenzähler
misst. In beiden Fällen passen Zähler und Nutzen nicht zusammen.

**Beides ändert keine deiner Mengen.** eedc lässt nur die Arbeitszahl weg und
schreibt den Grund daneben — statt einer Zahl, die es so nicht gibt.

**„Kühlung: aktiv oder passiv"** betrifft den Community-Vergleich: Passiv
gekühlte Anlagen (nur Umwälzpumpen) erreichen ein Vielfaches der Effizienz. Ihre
eigenen Zahlen bleiben, sie werden nur nicht mehr gegen aktiv gekühlte gestellt.

**Der Kühlbetrieb bekommt eine eigene Kennzahl**

Wenn du einen Kältemengenzähler hast, konntest du die gemessene Kältemenge schon
länger eintragen — **zu sehen bekamst du sie nirgends.** Es gab keine Kennzahl,
die sie benutzt hätte.

Jetzt gibt es die **Arbeitszahl Kühlen**: Kältemenge geteilt durch Kühlstrom, im
Komponenten-Hub und im Cockpit unter *Monat*, neben Heizen und Warmwasser.

**Warum sie nicht „SEER" heißt:** SEER ist eine genormte Größe, die auf einem
Prüfstand unter festgelegten Bedingungen ermittelt wird. Was eedc bilden kann,
ist das Verhältnis deiner beiden Zähler über einen Zeitraum. Sie „SEER" zu nennen
würde eine Vergleichbarkeit mit dem Datenblatt behaupten, die sie nicht hat.

Hast du keinen Kältemengenzähler — das ist der Normalfall —, steht dort der Grund
statt einer Zahl. **Geschätzt wird nichts.**

**Arbeitszahl für Heizen und Warmwasser getrennt — jetzt auch im Cockpit**

Wenn du den Strom für Heizung und Warmwasser getrennt misst, rechnet eedc für
beide eine eigene Arbeitszahl. Bisher standen sie nur im Komponenten-Hub; im
Cockpit unter *Monat* gab es sie nicht, obwohl die Daten dort vorliegen.

**An den Zahlen selbst ändert sich etwas Wichtigeres.** Sie wurden an einer
eigenen Stelle gerechnet und kannten deshalb die Prüfungen nicht, die für die
Gesamt-Arbeitszahl längst gelten. Hast du zum Beispiel angegeben, dass ein
Heizstab auf dem Wärmepumpen-Zähler liegt, verschwand die Gesamtzahl mit
Begründung — „JAZ Heizen" stand unbeeindruckt daneben. Jetzt rechnet **eine**
Stelle für alle drei Zahlen, und was für die eine gilt, gilt für alle.

Wo eine Zahl nicht gebildet werden darf, stand bisher eine **0**. Das heißt
„Arbeitszahl null" und nicht „weiß ich nicht" — dort steht jetzt ein „—" mit dem
Grund daneben.

**Wozu die getrennten Zahlen gut sind:** Warmwasser liegt bauartbedingt
niedriger als Heizen, weil es auf eine höhere Temperatur gebracht werden muss.
Wer viel Warmwasser macht, hat deshalb eine niedrigere Gesamtzahl — **ohne dass
seine Anlage schlechter wäre**. Genau das zeigen erst die getrennten Zahlen.

**Wer per MQTT misst, hat jetzt auch Zähler**

Ein Tester meldete: Der Daten-Check verlangte einen Zähler für die PV-Ladung
seiner Wallbox — obwohl über genau dieses Feld **1.286 kWh** gelaufen waren.

**Für eedc hieß „Zähler zugeordnet" bis jetzt „Home-Assistant-Sensor
zugeordnet".** Wer seine Werte per MQTT schickt — der Normalfall im
Standalone-Betrieb ohne Home Assistant — hat gar keinen Sensor zuzuordnen. Genau
das war die Lücke, und sie hatte zwei Seiten:

Der **Daten-Check** vermisste Zähler, die längst lieferten — bis hin zu „Kein
Basis-Zähler für: Einspeisung, Netzbezug" bei Anlagen, die vollständig messen.
Abstellen ließ sich der Hinweis nicht: Der „Beheben"-Knopf führte in ein
Formular, in dem es das Feld gar nicht gibt.

Und was **niemand gemeldet hatte**: In *Cockpit → Tag* blieben dieselben Werte
**wirklich leer** — Wärmemenge, getrennter Heiz- und Warmwasserstrom, Netzladung
des Speichers, PV-Anteil der Ladung, Kompressor-Starts. Die Zählerstände standen
in der Datenbank und wurden nie gelesen.

**Ab jetzt zählt der Messwert, nicht die Zuordnungsform.** Ein Feld trägt einen
Zähler, wenn ihm ein Home-Assistant-Sensor zugeordnet ist **oder** wenn dafür
Werte per MQTT ankommen. Hast du irgendwo „Keine" gewählt, bleibt das deine
Absage — daran ändert sich nichts.

**Was du siehst:** Die Hinweise verschwinden, und *Cockpit → Tag* füllt sich mit
Zahlen, die vorher auf „—" standen. **Bleibt ein Hinweis stehen, ist er ab jetzt
echt** — dann kommt auf diesem Topic seit über einer Woche nichts mehr an, und
das ist einen Blick wert.

**Ein Tag hat wieder 24 Stunden**

Unter *Cockpit → Tag* stand bei einem Tester **„Modus erfasst: 36 Stunden"**.
Wer mehrere Wärmepumpen oder Klimaanlagen hat, deren Betriebsart eedc mitliest,
bekam die erfassten Stunden **aller Geräte zusammengezählt** — zwei Geräte, die
dieselben 18 Stunden liefen, ergaben 36.

Kilowattstunden darf man über Geräte addieren, Stunden nicht: Sie beschreiben
denselben Zeitraum. **Deine Mengen ändern sich dadurch nicht**, nur die
Stunden-Angabe zeigt jetzt, wie lange eedc tatsächlich mitgelesen hat.

**Der Aufteilungs-Balken sagt jetzt, worüber er spricht**

Beim selben Tester stand über dem Balken *„Strom verbraucht: 284 kWh"*, der
Balken selbst summierte sich auf 30. **Beide Zahlen waren richtig** — die
Aufteilung nach Betriebsart entsteht nur für Geräte und Zeiträume, in denen eedc
die Betriebsart mitlesen konnte, die Kachel darüber zählt alle Geräte. Gesagt hat
das bisher niemand.

Jetzt steht unter dem Balken **„Aufgeteilte Menge: 30 von 284 kWh"** — und nur
dann, wenn beide Zahlen auseinandergehen. Im Komponenten-Hub stimmen damit auch
die Prozente wieder: Sie wurden dort gegen den Gesamtstrom gerechnet und
summierten sich deshalb auf weniger als 100 %.

**eedc sagt jetzt, warum ein Tageswert fehlt — und nichts Falsches mehr**

Der dritte Punkt aus derselben Meldung, und der ärgerlichste. Unter
*Cockpit → Tag* stand bei *Wärme erzeugt* ein „—", und die Erklärung lautete
*„Tageswert braucht einen Wärmemengenzähler am Gerät (Sensor zuordnen)"*.
**Der Melder hatte zwei zugeordnet.**

Der Satz war fest eingebaut und beschrieb nur einen von drei möglichen Gründen.
eedc unterscheidet sie jetzt:

- *Kein Zähler zugeordnet* — mit dem Weg, wo er einzutragen ist.
- *Zähler zugeordnet, aber für diesen Tag liegen keine Zählerstände vor.*
  **Das ist der Regelfall kurz nach einer Zuordnung:** Der Monatswert steht da,
  weil er aus der Langzeitstatistik von Home Assistant kommt — Tageswerte
  entstehen erst ab der Zuordnung. Frühere Tage kannst du in der
  Reparatur-Werkbank nachrechnen lassen.
- *Der Zähler ist an diesem Tag zurückgesprungen.* Diesen Fall hat eedc schon
  immer erkannt und die Tagesaussage bewusst weggelassen — gesagt hat er es dir
  nur nie.

Der Grund steht jetzt **sichtbar unter der Zahl** statt in einem Tooltip: Auf dem
Telefon ist ein Tooltip keine Auskunft. Das gilt für *Wärme erzeugt*,
*Ersparnis vs. Gas*, die Arbeitszahl und den PV-Anteil der Ladung.

**Eine falsche Ursache ist schlimmer als keine** — ohne Hinweis sucht man selbst,
mit einem falschen sucht man an der falschen Stelle.

**Lüften und Entfeuchten sind nicht mehr unsichtbar**

Wer für diese beiden Betriebsarten einen eigenen Zähler zugeordnet hatte, sah
seine Kilowattstunden bisher **nirgends**. eedc bot die Felder an, nahm den Wert
entgegen — und zeigte ihn dann als Teil von „nicht aufgeteilt".

Jetzt bekommen beide ein eigenes Segment im Balken und eine eigene Zeile
darunter, in *Cockpit → Tag*, *Monat*, *Jahr* und im Komponenten-Hub. **Hast du
keinen solchen Zähler, ändert sich für dich nichts** — ohne Messung stecken sie
weiterhin in der Restmenge. Zwei leere Zeilen an jeder Wärmepumpe wären keine
Auskunft, sondern nur mehr Text.

Eine Arbeitszahl bekommen sie bewusst **nicht**: Lüften erzeugt keine Wärme, die
sich messen ließe. Aus demselben Grund fällt ihr Strom jetzt auch aus dem Nenner
der Arbeitszahl — genauso wie der Kühlstrom. **Deine Arbeitszahl kann dadurch
steigen**, wenn du getrennt misst. An deinen Mengen ändert sich nichts.

**Ein Hinweis, den man nicht abstellen konnte — und einer, den es nicht hätte
geben dürfen**

Wer bei einem Speicher „Arbitrage-fähig" eingeschaltet hatte, wurde vom
Daten-Checker nach Ø Lade- und Ø Entladepreis gefragt. Diese beiden Felder gab
es aber in **keinem** Formular. Der „Beheben"-Knopf führte genau dorthin, wo sie
fehlten — gemeldet von einem Tester, der sie gesucht und nicht gefunden hat.

Beide stehen jetzt unter *Netzladung & Arbitrage*, sobald der Schalter an ist.
Sie sind absichtlich leer und nicht vorbelegt: Ein hineingeschriebener Richtwert
würde beim ersten Speichern zu einer Zahl, die aussieht, als hättest du sie
bestätigt. Womit eedc ohne deine Angabe rechnet, steht als Hinweis unter dem
Feld.

Warum eedc hier überhaupt fragt: Arbitrage lebt davon, dass dieselbe
Kilowattstunde zu verschiedenen **Uhrzeiten** verschieden viel kostet — und ein
eedc-Tarif kennt keine Uhrzeit. Wer einen dynamischen Tarif angebunden hat
(Tibber, aWATTar, EPEX), braucht die Felder nicht: Dort nimmt eedc den
stundengenauen Preis.

**Beim E-Auto ist der ganz ähnlich aussehende Hinweis dagegen verschwunden**
(„V2H aktiv, aber Entladepreis fehlt"). Er war schlicht falsch: eedc braucht den
Wert nicht. Ohne ihn rechnet es mit dem Abstand zwischen deinem Bezugspreis und
deiner Einspeisevergütung — also mit deinen echten Zahlen. Wer dem Hinweis
gefolgt ist und etwas eingetragen hat, hat seine Rechnung ungewollt
verschlechtert.

### Zwei Korrekturen an der Wärmepumpe, die deine Zahlen verschieben können

**Die Arbeitszahl stand an zwei Stellen verschieden da.** Wer heizt *und* kühlt,
sah unter *Komponenten → Wärmepumpe* eine zu niedrige Arbeitszahl, während
*Cockpit → Monat* für denselben Monat richtig rechnete. Der Grund: Die eine
Fläche rechnete auf eigene Faust und ließ dabei den Kühlstrom im Nenner stehen —
also Strom für eine Aufgabe, bei der gar keine Wärme entsteht.

**Beide Flächen nennen jetzt dieselbe Zahl.** Und zwei Dinge kommen dort neu
hinzu: Wo eedc keine Arbeitszahl bilden darf, steht ab jetzt **der Grund** statt
einer leeren Kachel. Liegt sie unter 2, steht der **Heizstab-Hinweis** daneben —
den gab es bisher nur im Cockpit.

**Und wenn du Heizung, Warmwasser und Kühlung getrennt misst:** Dein Kühlstrom
fehlte bisher im Stromverbrauch der Wärmepumpe. eedc summierte nur „Strom
Heizen" und „Strom Warmwasser" — eine Rechnung aus der Zeit, als eine
Wärmepumpe nichts anderes tun konnte. An einer Beispielanlage fehlten dadurch
100 von 1050 kWh, und das wirkte sich auf Kosten und CO₂ aus.

⚠ **Was du nach dem Update siehst:** Der Stromverbrauch deiner Wärmepumpe steigt
um den Kühlanteil, und die Arbeitszahl sinkt auf ihren richtigen Wert. Beides
sind keine neuen Messwerte — es ist dieselbe Anlage, nur endlich vollständig
gerechnet.

---

## v4.0.28 — Anzeigen ist nicht mitschreiben

**Sechs Home-Assistant-Sensoren schreiben wieder mit**

Wer den Home-Assistant-Export nutzt, hatte sechs Sensoren, die ihren Wert zwar
anzeigten, aber nichts davon behielten: die fünf PV-Prognose-Sensoren und die
Jahresersparnis in Euro. Home Assistant hatte sie **von der Langzeitstatistik
ausgeschlossen** — ein Verlaufsdiagramm für einen davon blieb leer, eine
Auswertung über Tage oder Monate gab es nicht.

Der Grund war eine technische Angabe, die eedc beim Anmelden der Sensoren
mitschickte. Sie sagt Home Assistant „das ist ein Zähler". Eine Tagesprognose
ist aber keiner — sie springt jeden Tag zurück, und zwei Prognosen zusammenzählen
ergibt nichts. Dasselbe bei der Jahresersparnis: Sie ist eine Rate, kein Betrag,
der sich aufsummieren lässt.

Diese Angabe entfällt jetzt. Die Sensoren tragen ihre Einheit weiterhin, und Home
Assistant führt wieder Statistik für sie. In deinem HA-Protokoll verschwinden
damit auch die zugehörigen Warnungen.

**Rückwirkend entsteht dabei nichts.** Home Assistant legt Statistik erst ab dem
Moment an, ab dem ein Sensor sie führen darf. Die Verläufe beginnen also mit dem
Update — davor bleibt es leer. An deinen Daten in eedc ändert sich nichts.

**Betrifft dich das?** Ja, wenn du den Home-Assistant-Export aktiviert hast.
**Was du tun musst:** nichts.

**Der Daten-Check verlangt den PV-Anteil deiner Ladung nur noch dort, wo du ihn
eintragen kannst**

Wer eine **Wallbox** hat, dessen Heimladung führt eedc dort — und bietet die
Aufteilung in Sonne und Netz am Fahrzeug deshalb gar nicht mehr an. Sonst stünde
sie zweimal in den Daten.

> ⚠ **Nachträglich richtiggestellt (September 2026):** „Und bietet die Aufteilung am Fahrzeug gar nicht mehr an“ gilt nicht mehr. Seit September 2026 stehen „Heim: PV“, „Heim: Netz“ und das neue „Heim: gesamt“ wieder an jedem E-Auto; eine eigene Messung am Auto zählt auch neben der Wallbox, die Wallbox trägt den Rest. Die Daten-Check-Regel dieses Eintrags bleibt: neben einer Wallbox ist die Messung am Auto freiwillig und wird nicht als fehlend gemeldet.

Der Daten-Check kannte diese Regel als einziger nicht. Er meldete weiterhin
„Ladung PV fehlt" am E-Auto, und diese Meldung war nicht abstellbar: Ihr
*Beheben*-Knopf führte in ein Formular, in dem es dieses Feld nicht gibt. Wer den
Wert von Hand beschafft und doch eingetragen hätte, hätte genau die
Doppelzählung erzeugt, die die Regel verhindern soll.

Ab jetzt fragt der Daten-Check das Feld nur noch bei Fahrzeugen **ohne** Wallbox.
Die Meldung verschwindet, deine Daten bleiben unverändert, und die PV-Anteile
deiner Ladung werden weiter ausgewiesen wie bisher.

**Betrifft dich das?** Ja, wenn du Wallbox und E-Auto angelegt hast.
**Was du tun musst:** nichts.

**„Nicht aufgeteilt" sagt jetzt, warum**

Unter *Cockpit → Tag* steht im Block *Wärme/Klima*, wie viel Strom ins Heizen und
wie viel ins Kühlen ging. Was übrig bleibt, stand dort als „Nicht aufgeteilt" —
ohne ein Wort dazu. Bei einem Gerät, das an dem Tag überwiegend aus war, sind das
schnell 100 %, und das sieht aus wie ein Defekt.

Es ist keiner. Dort steht der Strom, der weder ins Heizen noch ins Kühlen ging:
Standby, Lüften, Entfeuchten, Automatik ohne Rückmeldung — dazu die Zeit, in der
eedc keine Betriebsart mitlesen konnte.

Ab jetzt steht im Cockpit dieselbe Erklärung, die der Komponenten-Hub schon
länger zeigt, und daneben die Angabe, in **wie vielen Stunden** eedc an diesem
Tag eine Betriebsart mitlesen konnte. Kommt die Aufteilung aus zugeordneten
Betriebsart-Zählern, steht dort „gemessen" statt einer Stundenzahl. Damit lässt
sich der Anteil selbst einordnen, statt ihn schätzen zu müssen.

**Es ändert sich keine Zahl** — nur die Erklärung daneben kommt dazu.

**Betrifft dich das?** Ja, wenn du eine Klimaanlage oder Wärmepumpe angelegt hast,
für die eedc den Betriebsmodus mitschreibt.
**Was du tun musst:** nichts.

**Die Börsenpreis-Kurve ist höher**

Der Block *Börsenpreis heute & morgen* unter *Cockpit → Live* ist durch die
Kennzahlen daneben ohnehin höher, als die Kurve genutzt hat — darunter blieb Platz
leer, während der Verlauf flach gedrückt wirkte. Die Kurve nutzt diesen Platz jetzt.
Es kommt nichts hinzu und es verschwindet nichts; derselbe Verlauf ist nur besser
abzulesen. Die **Legende darunter** ist eine Spur größer — sie war die einzige in
der App, die auf der kleinsten Schriftgröße stand. Danke an **rapahl**, der auch
nach der letzten Änderung noch einmal hingeschaut hat.

**Was du wirklich zahlst, steht jetzt neben dem Börsenpreis**

Der Block *Börsenpreis heute & morgen* zeigte bisher nur Börsenpreise — netto, ohne
Netzentgelte, Steuern und Abgaben. Das ist die richtige Größe, um zu entscheiden,
*wann* geladen wird, aber nicht die, die auf deiner Rechnung steht.

Neu ist die Kachel **„Endpreis jetzt"** direkt daneben: der Preis der laufenden
Stunde mit allem, was dazugehört. Beide nebeneinander zeigen dir den Aufschlag,
ohne dass du rechnen musst.

**Betrifft dich das?** Ja, wenn du unter *Einstellungen → Datenquellen* einen
**Strompreis-Sensor** zugeordnet hast (Tibber, aWATTar oder einen anderen
Endpreis-Sensor). **Ohne ihn erscheint die Kachel nicht** — eedc setzt bewusst nicht
ersatzweise den Arbeitspreis aus deinem Tarif ein, weil das bei einem dynamischen
Tarif nur ein Mittelwert wäre und keine Aussage über diese eine Stunde.
**Was du tun musst:** nichts, außer den Sensor zuzuordnen, falls du ihn hast.

---

## v4.0.27 — Gemessen statt geschätzt

**Deine PV-Kennzahlen rechnen jetzt überall mit derselben Anlagengröße**

eedc kennt deine Anlagengröße an zwei Orten: als Feld *Anlagenleistung* unter
*Einstellungen → Anlage* und als Summe deiner angelegten **PV-Module**. Beim
Einrichten sind beide gleich — wer danach seine Module korrigiert, verändert nur
eine der beiden Zahlen. Spezifischer Ertrag, Performance Ratio, PV-Auslastung im
Live-Dashboard, der Jahresbericht und alle Plausibilitätsprüfungen rechneten
weiterhin mit dem Feld.

Ab jetzt ist die **Summe deiner PV-Module** die Grundlage — und zwar die der
Module, die im jeweiligen Monat in Betrieb waren. Ein im Sommer erweitertes Dach
zählt ab dem Erweiterungsmonat, ein stillgelegter String danach nicht mehr.

**Das Feld bleibt und wird nicht überschrieben.** Es geht weiter an den
Community-Vergleich und dient als Rückfallwert, solange keine Module angelegt
sind. Neu ist: Passt es weder zur Summe deiner Module noch zu dieser Summe plus
Balkonkraftwerk, sagt der **Daten-Checker** es dir und nennt beide Zahlen.

Wenn beide Zahlen bei dir übereinstimmen, ändert sich nichts. Weichen sie ab,
verschieben sich spezifischer Ertrag und Performance Ratio auf den richtigen
Wert. **An deinen Daten wird nichts geändert.**

**Ein PV-Zähler gehört nicht an den Wechselrichter**

Am Wechselrichter gab es ein Feld *PV-Erzeugung Zählerstand*. Ein Wert dort
zählte nirgends mit — und blockierte dabei die beiden Wege, die funktionieren:
eedc meldete die PV als „bereits zugeordnet" und forderte weder den
Anlagen-Zähler noch das Modul-Feld ein. Für die Live-Kachel *PV-Erzeugung heute*
blieb dann nur die Hochrechnung aus der Momentanleistung, und die schätzt nach
oben.

Das Feld wird nicht mehr angeboten. Wer dort noch eine Zuordnung hat, sieht sie
weiterhin und kann sie entfernen; der **Daten-Checker** sagt, wohin der Sensor
gehört. **Wer je String misst, ordnet am PV-Modul zu; wer einen Zähler für die
ganze Anlage hat, unter *Anlage (Basis)*.**

**Der PV-Anteil deiner Heimladung wird wieder abgeleitet**

Wer eine **Wallbox** hat, dessen Heimladung führt eedc dort. Ein alter
Aufteilungswert, der aus der Zeit davor am *Fahrzeug* stehengeblieben ist, hat
trotzdem weitergewirkt und verhindert, dass eedc den Sonnen-Anteil aus den
eigenen Stundenwerten ableitet — die Heimladung stand dann vollständig auf der
Netz-Seite. Ab jetzt zählt allein die Quelle, die eedc auch verwendet.

> ⚠ **Nachträglich richtiggestellt (September 2026):** Seit September 2026 zählt ein Heimlade-Wert am Fahrzeug („Heim: PV“, „Heim: Netz“, „Heim: gesamt“) wieder — als eigene Messung dieses Autos, auch neben der Wallbox; die Wallbox trägt nur noch den Rest. Ein alter Aufteilungswert am Fahrzeug wirkt damit wieder; stimmt er nicht, korrigierst du ihn im Monatsabschluss. Nur ein alter Gesamtwert mit „Herkunft unbekannt“ zählt neben einer Wallbox weiterhin nicht.

**Der Ø-Benzinpreis wird täglich nachgetragen — und du merkst es, wenn er fehlt**

Der Abgleich mit dem europäischen Marktpreis lief bisher nur einmal pro Woche.
Eine Monatszeile, die dazwischen entsteht, blieb bis zu sieben Tage ohne Preis,
und der Kostenvergleich deines E-Autos rechnete solange mit dem hinterlegten
Modellwert. Jetzt läuft er täglich und einmal nach jedem Start, und wenn doch
ein Monat leer bleibt, meldet der **Daten-Checker** es mit einem Nachtrag-Knopf
daneben.

**Neues rund um den Börsenpreis**

- Der **Kennzahlenblock** zeigt jetzt „**Ø heute**" — den gewöhnlichen
  Tagesdurchschnitt. Drei der bisherigen Kacheln beziehen sich auf den
  Durchschnitt *ohne* die teuersten Stunden; die schlichte Zahl fehlte.
- Die **Preise von morgen** stehen jetzt auch in Home Assistant: Der Sensor
  `eedc_preis_rang` trägt ein zweites Stundenprofil samt eigener
  Günstig-Schwelle. Jeder Tag behält seine eigene Schwelle — Day-Ahead ist ein
  Tagesprodukt.
- Preiskurve und Kennzahlen stehen unter *Cockpit → Live* **nebeneinander**; über
  die volle Breite wirkte die Kurve flach.

**Die verbleibende PV-Menge des Tages stimmt wieder**

Sie wurde bisher als Tagesprognose minus bisherigem Ertrag gerechnet — lief der
Vormittag besser als vorhergesagt, schrumpfte die Restmenge, obwohl die Sonne
unverändert schien. Jetzt steht dort die Prognose der noch kommenden Stunden.
Daneben siehst du neu, um wie viel Prozent der Tag von seiner Prognose abweicht
(ab 5 %). Für Home Assistant gibt es dazu den Sensor
`eedc_prognose_heute_rollend_kwh`.

**Kleinigkeiten**

- Der **Zählerstands-Verlauf** unter *Cockpit → Tag* zeigt an der Achse die
  **Uhrzeit** statt 14-mal dasselbe Datum; der Tooltip nennt Datum und Uhrzeit.
- **Demo-Daten, Dokumentations-PDF und drei Daten-Checker-Prüfungen** lasen
  Kennwerte unter Namen, die es seit v3.25.0 nicht mehr gibt — das E-Auto der
  Demo hatte keine wirksame Fahrleistung, vier PDF-Zeilen blieben leer, und zwei
  Prüfungen zu V2H und Arbitrage haben nie gemeldet. Deine gespeicherten Daten
  waren davon nicht betroffen.

---

## v4.0.26 — Ein weiterer Benutzerwunsch

**eedc erscheint jetzt bei allen Home-Assistant-Benutzern**

Bisher stand eedc nur bei Benutzern mit Administratorrechten in der
Seitenleiste. Wer für sein Wandtablet einen eigenen HA-Benutzer ohne
Adminrechte angelegt hatte, fand eedc dort nicht. Das ist behoben — der
Eintrag erscheint für jeden angemeldeten Benutzer.

**Und du kannst die Einstellungen mit einer PIN schützen**

Das gehört zusammen: Wenn mehr Leute im Haus auf eedc schauen können, willst
du vielleicht nicht, dass jemand versehentlich etwas verstellt. Unter
*Einstellungen → Anlage* kannst du deshalb eine **PIN** setzen.

- **Ansehen bleibt immer frei.** Alle Auswertungen, alle Diagramme, alle
  Zahlen — dafür braucht niemand die PIN.
- **Zum Ändern** wird sie einmal je Browser-Sitzung abgefragt: Stammdaten,
  Strompreise, Monatsabschluss, Import, Reparaturen.
- **Hell/dunkel bleibt frei**, das ist keine Einstellung im Sinne der Sperre.
- **Ohne PIN ändert sich nichts.** Wer sie nicht einschaltet, merkt von der
  ganzen Sache nichts — so wird sie auch ausgeliefert.

Es ist bewusst eine **PIN** und kein Benutzerkonto: eedc weiß nicht, wer
davorsitzt, es gibt genau einen Schlüssel. Das reicht gegen versehentliches
Verstellen durch Familie und Besucher — mehr soll es nicht sein und mehr kann
es nicht sein.

**PIN vergessen?** Dann brauchst du Zugriff auf die Maschine: Im Add-on
schaltest du in der Konfiguration `einstellungen_pin_zuruecksetzen` ein und
startest eedc neu (danach wieder ausschalten). Im Standalone-Betrieb setzt du
`EEDC_PIN_RESET=1`. Absichtlich kein Knopf und keine Adresse in der Oberfläche
— die wäre für jeden erreichbar, den die PIN aussperren soll.

Mehr dazu in der Hilfe unter
[Einstellungen → Anlage](HANDBUCH_EINSTELLUNGEN.md#21b-einstellungen-mit-einer-pin-schützen).

---

## v4.0.25 — Ablesen, nicht aufsummieren

**Dein Gaszähler zeigt jetzt die Zahl, die auf dem Zähler steht**

Wenn du unter *Sonstiges* einen **Verbrauchszähler** (Gas, Wasser, Heizöl …)
angelegt und ihm einen Sensor zugeordnet hast, stand dort bisher eine andere
Zahl als in Home Assistant. Ein Melder hatte **47,360 m³** auf seinem
Wasserzähler und **90** in eedc.

Der Grund: Home Assistant führt zu jedem Zähler zwei Zahlen — den abgelesenen
**Stand** und die **Verbrauchssumme**, die es selbst seit Beginn der
Aufzeichnung mitrechnet. eedc hat die Summe genommen. Für einen Stromzähler ist
das richtig (ein Tageszähler springt um Mitternacht auf null, nur die Summe
läuft durch) — für einen Zählerstand ist es die falsche Größe.

**Deine Verbrauchszahlen waren davon nicht betroffen.** Die einzige Rechnung auf
einem Zählerstand ist Ende minus Anfang, und die bleibt gleich, egal ob die
Reihe bei 90 oder bei 47 beginnt. Falsch war nur die angezeigte Zahl selbst.

An der Stelle, wo die alte auf die neue Zahl trifft, siehst du **keinen**
Verbrauch, sondern den Hinweis *„Der Stand ist gefallen — die Reihe hat einen
Bruch"*. Ein Zählerstand läuft nicht rückwärts; eedc erfindet dort lieber nichts.
Wer die Vergangenheit sauber haben will, lässt sie über *Einstellungen → Daten →
Tag neu berechnen* nachziehen — so weit Home Assistant seine Statistik noch hat.

**Klimaanlage: die Aufteilung Heizen/Kühlen kommt jetzt auch in Home Assistant an**

Wer die neuen Betriebsart-Zähler aus 4.0.24 zugeordnet hat, sah die Aufteilung
in eedc — die eedc-Sensoren in Home Assistant blieben dabei leer. Das ist
behoben, für REST **und** MQTT.

**Kein Warmwasser mehr bei der Split-Klimaanlage**

Ein Luft-Luft-Gerät macht kein Warmwasser. Das Feld verschwindet deshalb aus
dem Monatsabschluss. Die **Heizwärme** bleibt — gerade bei Luft-Luft steckt
darin die ganze Gas- und CO₂-Ersparnis.

---

## v4.0.24 — Was das Gerät wirklich tut

**Klimaanlage: messen statt schätzen — und jedes Innengerät einzeln**
([#263](https://github.com/supernova1963/eedc-homeassistant/issues/263))

Bisher konnte eedc nur *ableiten*, welcher Teil des Stroms ins Heizen und
welcher ins Kühlen ging: aus dem zugeordneten Betriebsmodus und den Stunden, in
denen er galt. Wenn du die Anteile **messen** kannst, trägst du sie jetzt direkt
ein — für **Heizen, Kühlen, Lüften und Entfeuchten**. Was gemessen ist, hat
Vorrang vor dem, was eedc rechnet.

Hast du mehrere Innengeräte an einem Außengerät, legst du sie beim Gerät unter
*Innengeräte* an — einfach mit ihrem Namen, „Büro", „Wohnzimmer". Danach hat
jedes seine **eigenen** Felder: Verbrauch je Betriebsart, Leistung, Soll- und
Raumtemperatur. Zuordnen wie alles andere, unter *Einstellungen → Datenquellen*.
Im Live-Bild stehen sie unter *Auf einen Blick → Innengeräte*.

**Alles davon ist freiwillig.** Legst du keine Innengeräte an und ordnest keine
neuen Sensoren zu, ändert sich für dich **nichts** — eedc rechnet weiter genau
wie bisher. Eine Luft-Wasser-Wärmepumpe bekommt die neuen Felder gar nicht erst
angeboten.

> **Ein Punkt, den du wissen solltest:** An einem Multisplit hängt **ein**
> Außengerät an mehreren Innengeräten. Was eine Hersteller-App als „Verbrauch"
> eines Innengeräts anzeigt, ist in Wahrheit der Anteil des Außengeräts —
> zugerechnet auf das Gerät, das gerade anfordert. Und das wechselt, je nachdem
> welches du zuerst einschaltest. Der Hersteller sagt das selbst. eedc nimmt die
> Zahl entgegen und schreibt an jedes Feld dazu, was sie bedeutet — die
> verlässliche Menge ist ein eigener Zähler am Außengerät.

**Woher bekommst du vier getrennte Zähler?** Aus Home Assistant, ohne
Zusatzsoftware: ein **Utility Meter** mit je einem Tarif für Heizen, Kühlen,
Lüften und Entfeuchten, umgeschaltet von einer Automatisierung am Zustand deiner
Klimaanlage. Die Schritt-für-Schritt-Anleitung steht in der
[Sensor-Referenz](SENSOR-REFERENZ.md).

*Danke an kingcap1, Klausnn und OB73-gif — ihre Messungen an drei verschiedenen
Anlagen haben aus einer Rechenregel eine Messung gemacht.*

---

**Klimaanlage: der laufende Betrieb kam in der Aufteilung nicht an**
([#263](https://github.com/supernova1963/eedc-homeassistant/issues/263))

**Betrifft dich das?** Nur, wenn deine Wärmepumpe oder Klimaanlage ihren
*laufenden* Betrieb meldet — das tun Panasonic, Daikin und die meisten
Luft-Wasser-Wärmepumpen. Bei ihnen landete die **gesamte** Aufteilung
Heizen/Kühlen unter „nicht aufgeteilt", statt auf die beiden Seiten zu gehen.
Geräte ohne dieses Signal (etwa Mitsubishi über MELCloud) waren nie betroffen —
ausgerechnet das bessere Signal führte zum schlechteren Ergebnis.

**Was du tun kannst:** Die Aufteilung repariert sich für alle Tage, die du über
*Einstellungen → Daten → Energieprofil* neu berechnen lässt — soweit die
Historie in Home Assistant noch reicht. Bei der Standardeinstellung sind das
etwa 10 Tage, mit erhöhter Aufbewahrungsdauer entsprechend mehr. Ältere Monate
lassen sich nicht nachtragen: Home Assistant hält Gerätezustände nicht dauerhaft
vor.

Keine Zahl der Energiebilanz war betroffen — der Stromverbrauch stimmte immer,
falsch war nur seine Aufteilung.

---

**Cockpit → Tag: leere Gerätespalte, und ein zu hoher Hausverbrauch**

**Betrifft dich das?** Ja, wenn du eine Wärmepumpe oder Wallbox über einen
**Leistungssensor** erfasst und keinen kWh-Zähler zugeordnet hast — bei
Split-Klimaanlagen ist das der Normalfall. In *Cockpit → Tag* blieb die Spalte
„Wärmepumpe" dann leer, obwohl derselbe Wert in der gerätebenannten Spalte
danebenstand und die Monatsansicht korrekt damit rechnete.

**Der wichtigere Teil steckte daneben:** Der **Hausverbrauch** derselben Tabelle
zieht Wärmepumpe und Wallbox vom Gesamtverbrauch ab. Fehlte der Zähler, wurde
**nichts** abgezogen — der Hausverbrauch stand um den Verbrauch dieser Geräte zu
hoch. Diese Zahl stimmt jetzt.

PV-Erzeugung und Gesamtverbrauch bleiben unangetastet: Das sind Bilanzgrößen,
an denen Performance Ratio sowie Überschuss und Defizit hängen.

---

**Die Aufteilung Heizen/Kühlen gibt es jetzt auch für einen einzelnen Tag**

Bisher stand sie nur je Monat. In *Cockpit → Tag* erscheint der Block
**„Aufteilung Heizen/Kühlen"** jetzt im Wärmepumpen-Abschnitt — mit denselben
drei Größen wie im Monat. Es ist dieselbe Rechnung, keine zweite: Was der Tag
zeigt, steckt unverändert in der Monatssumme.

Ohne zugeordneten Betriebsmodus erscheint der Block gar nicht — statt mit drei
Nullen dazustehen. Eine 0 hieße „hat nicht geheizt"; das weiß eedc ohne Sensor
nicht.

*Alle drei Punkte gemeldet von OB73-gif, Klausnn und kingcap1.*

---

**Alle MQTT-Topics auf einen Blick**

**Betrifft dich das?** Ja, wenn du deine Werte aus ioBroker, FHEM oder einem
eigenen Skript per MQTT schickst. Am Ende von *Einstellungen → Datenquellen*
steht jetzt ein zugeklappter Block **MQTT-Topics**: nach Gerät gruppiert, je
Zeile das vollständige Topic mit Feldname und Einheit, mit Kopier-Knopf — und
einem „Alle kopieren" für die ganze Liste. Das Zusammensuchen aus der
Sensor-Referenz entfällt.

Gezeigt werden nur die Topics **vorhandener** Geräte, denn nur die sind wirksam.
Zuordnen musst du vorher nichts: Ein Feld stellt sich beim ersten empfangenen
Wert selbst auf *Inbound*.

---

**Börsenpreise: Höchst, Tiefst und der Monatsschnitt**

Der Börsenpreis-Block sagte dir, wie teuer die aktuelle Stunde gegenüber dem
heutigen Tag ist — aber nicht, ob heute überhaupt ein teurer Tag war. Jetzt
stehen vorne der **Höchst-** und der **Tiefstpreis des Tages** (jeweils mit der
Uhrzeit) und der **Monatsdurchschnitt**. Die Optimierer-Zahlen kommen dahinter.

Dazu eine kleine Klarstellung an der **Günstig-Schwelle**: „0 %" schaltet sie
**nicht ab** — die Schwelle liegt dann genau auf dem Tagesdurchschnitt, und
günstig ist jede Stunde darunter. Das steht jetzt direkt am Feld, statt erst
aufzutauchen, wenn man die 0 schon eingetippt hat.

*Beides angeregt von rapahl.*

---

**Die CSV-Vorlage passt wieder zum eigenen Import**

Wenn du dir unter *Einstellungen → Daten* die **personalisierte CSV-Vorlage**
holst, sie ausfüllst und wieder importierst, meldete eedc „Import erfolgreich" —
und **drei Werte fehlten danach**, ohne einen Hinweis: die **Netzladung** eines
Speichers mit Arbitrage, der **Einspeise-Erlös** eines Erzeugers unter
*Sonstiges*, und der **Zählerstand** eines Verbrauchszählers. Beim Zähler ist
das der einzige Wert überhaupt — über die Vorlage war er noch nie importierbar.

Die Vorlage schrieb für diese drei Spalten andere Überschriften, als der Import
erwartete. Jetzt kommen beide aus derselben Quelle, und eine neue Prüfung fährt
bei jedem Bau den ganzen Weg ab: Vorlage erzeugen, ausfüllen, importieren,
jeden Wert wiederfinden.

**Was du tun kannst, wenn es dich getroffen hat:** Lade die Vorlage **neu**
herunter — die alte trägt die falschen Überschriften. Trage die fehlenden Werte
ein und importiere sie mit gesetztem Haken *Bestehende Monate überschreiben*.
Alles andere aus deiner alten Datei ist angekommen.

Und noch eine Kleinigkeit: Steht bei dir eine **Wallbox**, bot die Vorlage am
E-Auto zusätzlich *PV-Ladung* und *Netz-Ladung* an, obwohl der Monatsabschluss
diese Felder dort ausblendet — die Wallbox misst die Heimladung. Diese Spalten
sind aus der Vorlage verschwunden. Was du früher eingetragen hast, bleibt
stehen; der Import nimmt sie weiterhin an.

---

## v4.0.23 — Was zählt, und was nicht

**Gas, Wasser, Heizöl: Zähler mitführen — ohne dass eedc sie bewertet**
([#377](https://github.com/supernova1963/eedc-homeassistant/issues/377))

Neben dem Strom laufen im Haus noch andere Zähler. Ab jetzt kannst du sie in eedc
mitführen: Unter *Einstellungen → Komponenten → Sonstiges* gibt es die neue
Kategorie **Verbrauchszähler** — für Gas, Wasser, Heizöl, Flüssiggas oder
Pellets.

eedc merkt sich dabei den **Zählerstand**, also genau die Zahl, die auf dem
Zähler steht. Die einzige Rechnung darauf ist die Differenz zwischen Anfang und
Ende des Zeitraums, den du gerade ansiehst. Du siehst das an vier Stellen:

- **Live → Auf einen Blick:** der aktuelle Stand und was sich heute bewegt hat.
- **Cockpit → Tag / Monat / Jahr:** ein Block *Zählerstände* mit Stand am Anfang,
  Stand am Ende, der Differenz und dem Verlauf.
- **Komponenten → Sonstiges:** Stand und Verbrauch über den Gesamtzeitraum.
- **Auswertungen → Tabelle:** eine Spalte je Zähler, über den Spalten-Wähler
  unter „Zählerstände". Sie ist nicht vorausgewählt — wer drei Zähler pflegt,
  bekommt nicht ungefragt drei Spalten dazu.

Den Stand kannst du **von Hand** im Monatsabschluss eintragen (das Feld heißt
*Zählerstand*) oder aus einem **Sensor** kommen lassen: unter *Datenquellen*
zuordnen, dann schreibt eedc ihn stündlich mit und schlägt ihn im
Monatsabschluss vor. Beim Anlegen wählst du außerdem, was gezählt wird und in
welcher Einheit — beides ist reine Anzeige, **eedc rechnet nichts um**.

⛔ **Und jetzt der wichtigste Teil: eedc bewertet diese Zahlen nicht.** Sie gehen
in **keine** Energiebilanz, in **keine** Autarkie- oder Eigenverbrauchsquote, in
**keine** Wirtschaftlichkeit, in **keine** CO₂-Bilanz und **nicht** in die
Gemeinschaftsdaten. Das ist Absicht: Gas- und Wasserkosten sind Haushaltskosten
und gehören nicht in die Rechnung deiner PV-Anlage — dort würden sie die Zahlen
unbrauchbar machen. Bei der Wirtschaftlichkeit eines Zählers steht deshalb
ausdrücklich „nicht bewertet" und nicht eine Reihe von Nullen.

✅ **Wer keinen Zähler anlegt, merkt von alldem nichts.** Es bewegt sich keine
einzige bestehende Zahl.

⚠ **Wenn dein Zähler getauscht wird:** Setz beim alten Gerät ein
**Stilllegungsdatum** und leg ein neues an — und lass den Haken *aktiv* beim
alten dabei **stehen**. Dann bleibt die bisherige Ablesehistorie erhalten, und
der Verbrauch über den Wechsel hinweg stimmt (er ist die Summe aus beiden). Den
Haken *aktiv* zu entfernen heißt in eedc „wie gelöscht" — dann wären die alten
Ablesungen auch rückwirkend verschwunden.

⚑ **Was eedc dafür ausdrücklich nicht kann:** einen Effizienzvergleich vor und
nach einer Heizungsmodernisierung. Dafür bräuchte eedc die Heizung als eigene
Komponente mit Wirkungsgrad und Wärmemenge — sonst stünden Kubikmeter gegen
Kilowattstunden.

**Klimaanlage: die Aufteilung Heizen/Kühlen ist sofort da**
([#263](https://github.com/supernova1963/eedc-homeassistant/issues/263), gemeldet von kingcap1)

Wer den **Betriebsmodus** seiner Klimaanlage zuordnet, bekam bisher nirgendwo ein
Ergebnis zu sehen — weder im Komponenten-Hub noch in *Cockpit → Monat* und *→ Jahr*,
und die beiden Home-Assistant-Sensoren blieben leer. Der Melder hat zugeordnet und
gefragt, ob „erst ein Tag durchlaufen" müsse.

Es lag weder an einem Tag noch an einer falschen Zahl: Die Aufteilung stand nur in der
**Monatszeile**, und die entsteht erst beim Monatsabschluss — den startest du von Hand,
und für den laufenden Monat gibt es ihn nie. Wer heute zuordnete, hätte also bis Anfang
des nächsten Monats nichts gesehen.

**Jetzt rechnet eedc die Aufteilung aus den mitgeschriebenen Stunden, solange kein
Abschluss vorliegt.** Dieselbe Rechnung, dieselben Zahlen — nur schon während des
Monats, und in **allen vier** Anzeigen samt den beiden Home-Assistant-Sensoren. Wo du
einen Monat bereits abgeschlossen hast, bleibt dessen Ergebnis stehen; ein fertiger
Monat wird nicht rückwirkend umgeschrieben und nichts doppelt gezählt.

⚠ Unverändert: Der Modus wird **ab der Zuordnung** mitgeschrieben, nicht rückwirkend.
Home Assistant bewahrt Zustände wie „Heizen"/„Kühlen" nur wenige Tage auf.

**Und der zugeordnete Betriebsmodus zeigt endlich seinen Wert**

Unter *Einstellungen → Datenquellen* stand neben dem Feld ein Strich, obwohl Home
Assistant sauber „cool" meldete — die Zeile konnte nur Zahlen anzeigen, und ein
Betriebsmodus ist keine. Eine funktionierende Zuordnung sah damit aus wie ein Ausfall.

Jetzt steht dort **„Kühlen (cool)"** — der Klartext mit dem Rohwert daneben. Kennt eedc
eine Schreibweise nicht, heißt sie ausdrücklich **„Unbestimmt"**; dann weißt du, dass
diese Zeit später unter *nicht aufgeteilt* landet, statt still einer Seite zugeschlagen
zu werden. Ein echter Ausfall zeigt weiterhin „–".

✅ **Wichtig, falls du diesen Strich gesehen hast: deine Zeit ist nicht verloren.**
Kaputt war allein die **Anzeige** — eedc liest den Betriebsmodus über einen anderen Weg
aus Home Assistant aus als diese Zeile. Wo eine Zuordnung stand, wurde die ganze Zeit
mitgeschrieben, auch während dort ein Strich zu sehen war. Die Aufteilung ist also ab
dem Tag deiner Zuordnung vorhanden und taucht mit diesem Update auf.

**Wer aus einem Hersteller-Portal importiert, wird nicht mehr zu einem Gerät geschickt,
das er nie eingerichtet hat**
([#390](https://github.com/supernova1963/eedc-homeassistant/discussions/390), gemeldet von gruaGit)

In eedc gibt es zwei verschiedene Wege, Daten direkt vom Wechselrichter zu holen — sie
stehen nebeneinander unter *Einstellungen → Integration → Import-Assistenten*:

- der **Geräte-Connector** spricht dein Gerät **im eigenen Netz** an,
- ein **Cloud-Import** holt die Daten vom **Portal des Herstellers** (Fronius Solar.web,
  SolarEdge, Growatt, EcoFlow und weitere).

Wer nur den zweiten Weg nutzt, bekam trotzdem den ersten angezeigt: eine Karte
*„Connector aktiv"* ohne Gerät, ohne Adresse und ohne einen einzigen Zählerstand — und
dazu im Daten-Checker die Meldung *„Connector „Connector" liefert für 08/2026 keinen
Wert"*. Der Melder ist ihr gefolgt, hat *Jetzt ablesen* gedrückt und bekam
*„Unbekannter Connector: None"*. **Es gab dort nichts zu reparieren**, weil es das Gerät
nie gab. Genau so etwas soll der Daten-Checker nie melden.

**Jetzt gilt:** Beides bleibt sauber getrennt. Ohne eingerichteten Geräte-Connector
zeigt die Fläche wieder den Einrichtungsschritt, und der Daten-Checker schweigt.

⚠ **Der wichtigste Teil ist einer, den kaum jemand bemerkt hätte:** Neben dem
Phantom-Gerät stand ein Knopf **Entfernen** — und der hätte deine **Zugangsdaten zum
Hersteller-Portal gelöscht**, weil beide in derselben Ablage liegen. Auch das ist
behoben. **Wer den Knopf nicht gedrückt hat, verliert nichts**, und es gibt nichts
nachzutragen.

✅ **Deine Daten waren nie in Gefahr, solange du nichts gelöscht hast.** Der nächtliche
Abruf und die Weitergabe an Home Assistant haben von jeher richtig unterschieden —
betroffen war nur, was du auf dem Bildschirm gesehen hast.

---

## v4.0.22 — Nur sagen, was man weiß

**azywietz-web hat einen Fehler gemeldet und ihn gleich selbst vorgerechnet**
([#387](https://github.com/supernova1963/eedc-homeassistant/issues/387)):
Seine 2-kWp-Anlage läuft seit dem 19. März. Sechs Monate, alle mit Sonne — und im
Community-Ranking stand sie auf **Rang 3 von 112**, in NRW sogar auf **Rang 1**.

Der Grund war eine Hochrechnung mit dem Holzhammer: Der Community-Server hat aus den
vorhandenen Monaten einen Mittelwert gebildet und ihn mit zwölf multipliziert. Aus
**636,8 kWh/kWp** wurden so **1.273,6**. Wer im Frühjahr startet, hat aber genau die Monate
im Datensatz, in denen die Sonne scheint — und wer ein ganzes Jahr gemessen hat, schleppt
Dezember und Januar mit. Die Rangliste hat damit nicht gemessen, wer am meisten erzeugt,
sondern **wer die wenigsten schwachen Monate hat**.

### Was sich ändert — und wann

Ein Teiljahr wird **weiter hochgerechnet**, aber nicht mehr flach. Statt „mal zwölf" gilt
künftig die **Ertragserwartung deines eigenen Standorts** als Maßstab: Ein Frühling zählt
als Frühling. Für die Anlage des Melders ergibt das rund **980** statt 1.273,6 kWh/kWp —
nah an den etwa 940, die er selbst erwartet hatte.

> ⚠ **Die Umstellung passiert am 1. September 2026, nicht mit diesem Update.**
> Sie braucht eine Angabe, die erst diese Version mitschickt — und die muss erst bei
> genügend Anlagen angekommen sein. Deshalb ändert sich die Rangliste an **einem Tag**
> und nicht schleichend über Wochen. Bis dahin siehst du die alten Zahlen.

**Was du dafür tun kannst:** einmal teilen. Wer *„Monatsdaten nach Abschluss automatisch
senden"* aktiviert hat, muss gar nichts tun — eedc schickt den neuen Maßstab nach dem
Update von selbst einmal nach. Alle anderen finden unter *Community* einen Hinweis mit
Knopf.

**Und du brauchst dafür kein zweites Update:** Ab dem 1. September weist eedc einen
hochgerechneten Wert als solchen aus — *„hochgerechnet aus 5 von 12 Monaten"* steht dann
unter der Zahl. Diese Version kann das bereits; sie zeigt es, sobald der Server umgestellt
ist.

### Drei weitere Korrekturen am selben Ort

**Dein angefangener Monat bleibt zu Hause.** Bisher ging auch der laufende, halb volle
Monat in den Gemeinschaftsdatensatz. Am 19. August wies die Community deshalb für den
August **46,3 kWh/kWp aus fünf Anlagen** aus — kein August, sondern fünf halbe. Genau diese
Zahl benutzt eedc als monatlichen Vergleichswert; wer sich damit verglich, sah sich weit
über dem Schnitt. Ab jetzt gilt ein Monat erst als teilbar, wenn er **im Kalender** vorbei
ist — unabhängig davon, wann du ihn abschließt.

**Die CO₂-Zahl der Community war zu niedrig.** Der Server hat sie selbst gerechnet, aus dem
Eigenverbrauch mal einem festen Faktor — **ohne Wärmepumpe und E-Mobilität**. Bei
ausgewiesenen 318,9 Tonnen fehlten allein durch die Wärmepumpen rund **22 %**. Künftig steht
dort dieselbe Zahl, die dein Cockpit zeigt.

**Zwei Durchschnitte für dieselbe Größe.** Im Add-on stand **662 kWh/kWp**, auf der
Community-Seite **840** — im selben Moment. Beide Seiten rechnen künftig über dieselbe
Vergleichsgruppe.

### Die Live-Ansicht zeigte zu viel PV für heute

**Mathek hat es gemeldet** ([#388](https://github.com/supernova1963/eedc-homeassistant/issues/388))
und mit drei Bildern belegt: In der Kachel *Heute* standen **10,0 kWh**, sein eigener Zähler
in Home Assistant zeigte zeitgleich **7,65** — rund 31 % zu viel. In der Tagesansicht stand
wieder etwas anderes.

Der Grund: eedc hat für diese **eine** Kachel die Leistung hochgerechnet, statt den
Zählerstand zu lesen — obwohl der Zähler zugeordnet war und Einspeisung und Netzbezug direkt
daneben genau daraus kamen. Betroffen war, wer seine PV über den **anlagenweiten** Zähler
erfasst und keine Messung je Modulgruppe hat; das ist der Normalfall. Tages- und
Monatsansicht waren nie betroffen — das erklärt, warum dieselbe Anlage zwei Zahlen zeigte.

### Zwei Hinweise, die dich im Kreis geschickt haben

**gruaGit hat beide gemeldet** — und bei beiden hatte der Hinweis mehr behauptet, als er wusste.

**Der erste:** Wer die Datenquelle eines Feldes auf **Keine** stellt, weil der Wert schon von
einer anderen Komponente kommt, bekam es trotzdem dauerhaft als „MQTT-Topic erwartet, nie
empfangen" gemeldet ([#389](https://github.com/supernova1963/eedc-homeassistant/issues/389)).
Bei ihm vier Stück, die sich nicht abstellen ließen. Der Grund: Die Liste der erwarteten
Topics entstand aus den Feldern, die deine Anlage kennt — sie hat nie nachgesehen, welche
Quelle du dem einzelnen Feld zugewiesen hast. Dasselbe galt für Felder an einem **HA-Sensor**;
dort kann über MQTT ohnehin nie etwas ankommen. **Beides ist weg.** Was bleibt: Felder ohne
zugewiesene Quelle — dafür ist die Warnung da — und Felder über ein **MQTT-Gateway**, denn
dessen Werte laufen durch denselben Kanal.

Und weil „leistung_w" an jedem Gerät existiert, nennt die Warnung jetzt den **vollen
Topic-Pfad**. Genau daran war seine Fehlersuche hängengeblieben.

**Der zweite:** Fehlten dem Geräte-Connector die Zählerstände für den laufenden Monat, sagte
eedc „Der tägliche Abruf ist ausgeschaltet"
([Diskussion #390](https://github.com/supernova1963/eedc-homeassistant/discussions/390)).
**Das stimmte nie.** Der Abruf läuft bei jedem eingerichteten Connector täglich um 3:30 Uhr,
und einen Schalter dafür gab es gar nicht — der Satz beschrieb einen Zustand, den es nicht
gibt. Der Knopf *Beheben* führte dazu auf eine Seite, auf der sich nichts daran ändern ließ.
Jetzt nennt der Hinweis die Uhrzeit und den letzten Abruf und führt zum **Geräte-Connector**
mit dem Knopf *Jetzt ablesen*. Scheitert ein Abruf, steht der Grund dort und im
Aktivitätsprotokoll.

---

## v4.0.21 — Heizen und Kühlen getrennt

Drei Meldungen des Daten-Checkers standen bei manchen Anlagen dauerhaft da, **ohne dass sich
etwas dagegen tun ließ** — alle drei gemeldet von azywietz-web. Keine davon hat je eine Zahl
verändert; es ging darum, was eedc über deine Anlage behauptet.

- **Einspeisevergütung bei Nulleinspeisung** *(#382)*: Wer sein Balkonkraftwerk auf Nulleinspeisung
  fährt, speist trotzdem eine kleine Regelungstoleranz ein — und bekam deshalb dauerhaft den
  Hinweis, die Vergütung fehle. Abstellen ließ er sich nur mit einem **falschen** Satz. Jetzt
  meldet sich eedc erst ab **50 kWh im Jahr**, und die Zeile fordert nichts mehr: Sie sagt, dass
  mit **0 ct/kWh** gerechnet wird — so, wie es in deinem Tarif steht. Was du einträgst, wird
  gerechnet.
- **Zähler am Balkonkraftwerk, obwohl das Modul misst** *(#384)*: Hängen PV-Module an einem
  Balkonkraftwerk, wird am Modul gemessen. Der Daten-Checker forderte trotzdem einen eigenen
  Zähler am Balkonkraftwerk. Jetzt erkennt er die Zuordnung und sagt dir, dass alles versorgt ist.
- **„Doppelerfassung" nach einem Verbindungsausfall** *(#385)*: Nach einer Unterbrechung liefert
  ein kumulativer Zähler den Zuwachs nach, Home Assistant bucht ihn in eine Stunde — der Tag sieht
  unmöglich hoch aus. eedc hielt das für doppelte Erfassung und nannte sogar eine Ursache, die
  niemand geprüft hatte. Solche Tage kennt eedc längst als „Counter-Spike"; jetzt zählen sie nicht
  mehr als Beleg für eine Doppelerfassung. Bleibt danach nichts Auffälliges übrig, sagt eedc dir
  das. Bleibt etwas übrig, kommt der Verdacht weiterhin — dann mit **mehreren möglichen Ursachen**
  statt einer Behauptung. ⚠ Es werden **keine Werte verändert, gekappt oder ausgeblendet.**

Dazu **zwei Zahlen, die eedc gar nicht wissen konnte** — und trotzdem angezeigt hat.

- **In Österreich und der Schweiz kam das Wetter vom deutschen Wetterdienst** *(#386, gruaGit)*:
  Die Quelle „Automatisch" soll Bright Sky (DWD) nur in Deutschland nehmen — entschieden wurde es
  aber über ein grobes Koordinaten-Rechteck, in dem Salzburg, Innsbruck, Linz, Bregenz, Zürich und
  Basel mit drinliegen. Dein eingestelltes **Land** wurde dabei nie gelesen. Folge: Wo keine
  deutsche Wetterstation in Reichweite ist, kam **gar keine Strahlung** zurück, und eedc bot dir
  beim Monatsabschluss **0,0 kWh/m²** an, statt die zweite Quelle zu fragen. Am Standort des
  Melders waren es in Wirklichkeit 206,5. ⚠ **Was du merkst:** Steht bei dir Österreich, Schweiz
  oder Italien, kommt das Wetter ab jetzt von Open-Meteo. Steht dort Deutschland — oder gar
  nichts, wie bei den meisten —, ändert sich **nichts**. Auch deutsche Standorte ohne
  Strahlungsstation in der Nähe (Sylt zum Beispiel) bekommen jetzt einen echten Wert.
  Nebenbei: Beim Eintragen der Adresse **erkennt eedc das Land jetzt selbst**, und die gespeicherte
  Wetterquelle wirkt endlich — sie wurde bisher gespeichert, angezeigt und beim Abruf ignoriert.
  Was eedc außerhalb Deutschlands kann und was bewusst nicht, steht jetzt zusammenhängend im
  [Handbuch](HANDBUCH_EINSTELLUNGEN.md#21a-eedc-außerhalb-deutschlands).
- **Der Jahresbericht erfand einer Klimaanlage drei Wärmemengen**: Im PDF standen *Wärmeenergie
  gesamt 0 kWh · davon Heizung 0 kWh · davon Warmwasser 0 kWh* — für ein Gerät, das gar keinen
  Wärmemengenzähler hat. Die Jahresarbeitszahl daneben sagte korrekt „–". Eine Null behauptet
  „gemessen, war nichts"; richtig ist „nicht gemessen". Jetzt steht auch dort „–". Dein
  **Stromverbrauch bleibt** eine Zahl — der ist gemessen.

Dazu zwei Punkte rund um **Wärmepumpen und Klimaanlagen** — beide drehen sich um dieselbe Frage:
*Wovon hängt es ab, ob eedc etwas bewerten kann?*

- **Der Daten-Check fragt jetzt die Pflege statt die Bauart** *(#383, azywietz-web)*: Seit v4.0.18
  kannst du bei einer Wärmepumpe **„Nichts ersetzt (Neubau)"** eintragen, und die Rechnung nimmt
  das ernst. Der Daten-Check wusste davon nichts — er ging nach der Gerätebauart und lag damit an
  beiden Enden daneben: Wer im **Neubau** baut, las weiter „Alter Energiepreis nicht gesetzt" und
  „Heizwärmebedarf nicht gesetzt", obwohl es keine alte Heizung gibt. Und wer mit seiner
  **Klimaanlage wirklich heizt**, bekam die beiden nie zu sehen, obwohl seine Ersparnis daran
  hängt. ⚠ **Was du merkst:** Bei „Nichts ersetzt" verschwinden zwei Hinweise. Bei einer
  **Klimaanlage, in der noch der Vorgabewert „Gas" steht**, erscheinen sie neu — dann aber mit
  einem Weg heraus: Trag „Nichts ersetzt (Neubau)" ein, wenn du nur kühlst. **Es wird nichts still
  geändert und nichts migriert.**
- **„Alternativkosten fehlen" sagt jetzt, dass 0 eine Antwort ist**: Die Frage dahinter ist nicht
  „welche Heizung hast du ersetzt", sondern „**was hättest du stattdessen kaufen müssen**" — der
  Betrag mindert deine Anschaffungskosten, nur die Differenz muss sich amortisieren. Gab es keine
  Alternative, trag **0** ein; der Hinweis verschwindet. Vorher stand das nirgends.
- **Eine Klimaanlage zeigt „—" statt vier Nullen**: Unter *Komponenten → Wärme/Klima* stand für ein
  Gerät mit 4.375 kWh Verbrauch viermal `0,00` — JAZ, Stromkosten, Gas/Öl und Ersparnis —, dazu ein
  CO₂-Block und ein Kostenvergleich ohne Gegenstand. Dieselbe Anlage sagte in *Cockpit → Jahr* „—"
  und in *Auswertungen → ROI* „nicht bewertet". Jetzt sagen alle drei dasselbe. ⚠ **Eine Zahl kommt
  neu hinzu:** deine **Stromkosten**. Sie hängen an Verbrauch und Tarif und gelten auch ohne
  ersetzte Heizung. ⚠ Wärmepumpen mit gemessener Wärme und gepflegtem Energieträger sehen **keine
  veränderte Zahl**; und wo eine Wärmemenge gemessen ist, bleibt die JAZ stehen.

**Und das neue Feld, das die Aufteilung überhaupt erst möglich macht.**

- **Betriebsmodus deiner Klimaanlage** *(#263)*: Eine Split-Klimaanlage ist technisch eine
  Wärmepumpe — sie heizt im Winter und kühlt im Sommer, über **denselben** Stromzähler. eedc sieht
  deshalb nur eine Zahl und kann nicht sagen, welcher Teil ins Heizen ging. Nachrechnen lässt sich
  das nicht; es geht nur, wenn eedc **mitschreibt**, während das Gerät läuft. Genau dafür gibt es
  unter *Einstellungen → Datenquellen* jetzt bei jeder Wärmepumpe das freiwillige Feld
  **Betriebsmodus**: Du ordnest dort die `climate`-Entität deines Geräts zu — in Home Assistant
  meist `climate.…`, die Kachel, auf der Heizen/Kühlen/Aus steht.
  - **Und was du davon siehst:** die Aufteilung selbst — siehe direkt darunter.
  - ⚠ **Warum das Feld trotzdem jetzt da ist:** Die Aufteilung lässt sich **nicht nachträglich**
    erzeugen. Home Assistant hebt Zustände wie „Heizen"/„Kühlen" nur wenige Tage auf. Wer heute
    zuordnet, hat die Aufteilung ab heute — wer wartet, verliert die Zeit dazwischen dauerhaft. Der Daten-Check erinnert dich bei Klimaanlagen daran.
  - ⚠ **Wer nichts zuordnet, merkt nichts:** Der Stromverbrauch zählt unverändert vollständig.
  - ⚠ **Es braucht eine laufende Verbindung zu Home Assistant.** Wer seine Klimaanlage über den
    Monatsabschluss, den Statistik-Import oder CSV pflegt, bekommt die Aufteilung nicht — dort gibt
    es keinen Moment, in dem ein Modus mitgeschrieben werden könnte. Über MQTT geht es ebenfalls
    nicht: dieser Weg nimmt nur Zahlen entgegen, keine Zustände.
  - ⚠ **Offen gesagt:** Für diesen Schritt stand **kein Testgerät** zur Verfügung — er ist gegen
    nachgebaute Daten abgesichert, nicht an einer echten Klimaanlage. Deshalb ist das Feld
    freiwillig und fasst nichts Bestehendes an. Wenn es bei dir nicht tut, was es soll: bitte in
    [#263](https://github.com/supernova1963/eedc-homeassistant/issues/263) melden.
  - **Klarer beschriftet:** Beim Feld **Wärmepumpenart** stand „Wird für den fairen JAZ-Vergleich
    in der Community verwendet". Das ist die Nebenwirkung — die Hauptwirkung stand nirgends: Die
    Art entscheidet, **welche Messwerte eedc von deinem Gerät erwartet**. Eine Klimaanlage wird
    zum Beispiel nicht nach Heizwärme gefragt.

**Und die Auswertung dazu — Heizen und Kühlen getrennt.**

- **Aufteilung Heizen/Kühlen** *(#263)*: Hat dein Gerät einen zugeordneten Betriebsmodus, steht
  unter *Komponenten → Wärme/Klima* jetzt ein neuer Block: wie viel Strom ins **Heizen** ging, wie
  viel ins **Kühlen**, was **nicht aufgeteilt** blieb — und über wie viele Stunden des Monats eedc
  überhaupt mitlesen konnte. Dieselbe Aufteilung findest du in *Cockpit → Monat* und
  *Cockpit → Jahr*; zwei neue Sensoren tragen sie nach Home Assistant.
  - **„Nicht aufgeteilt" ist eine ehrliche Zeile.** Darin steckt Standby und alles, was weder
    Heizen noch Kühlen war (Lüften, Entfeuchten, Automatik ohne Rückmeldung) — **und** die Zeit,
    in der eedc nicht mitlesen konnte. Die Stundenzahl daneben trennt beides: hohe Abdeckung und
    trotzdem ein Rest heißt „dein Gerät lief anders"; niedrige Abdeckung heißt „eedc hat nicht
    hingesehen".
  - ⚠ **Deine Bilanz ändert sich dadurch nicht.** Heizen und Kühlen sind **Teile** deines
    Gesamtverbrauchs, keine zusätzlichen Posten — sie werden nirgends dazugezählt. Autarkie,
    Eigenverbrauchsquote und Energiebilanz bleiben, wie sie waren.
  - **Ohne Wärmemengenzähler rechnet eedc die Heizwärme jetzt aus dem Heiz-Strom und deiner
    JAZ** — und schreibt dazu, dass sie abgeleitet ist. Damit zählt deine Klimaanlage in
    Kostenvergleich, CO₂-Bilanz und Monatsbericht wie jede andere Wärmepumpe. ⚠ **Die JAZ selbst
    bleibt in diesem Fall „—"**, mit Absicht: Wärme durch Strom zu teilen, wenn die Wärme aus
    genau diesem Strom gerechnet wurde, ergibt wieder nur deine eingetragene JAZ — eine Zahl, die
    nichts misst. ⚠ **Ohne gepflegte JAZ wird nichts abgeleitet**, auch nicht aus einem
    Vorgabewert. ⚠ **Ein Wärmemengenzähler oder ein von Hand gepflegter Wert gewinnt immer.**
  - ⚠ **Eine später korrigierte JAZ heilt alte Monate nicht.** Jeder Monat behält den Faktor, der
    beim Abschluss galt — wie ein Tarif den Preis seines Monats behält. Das hält deine Historie
    stabil, heißt aber auch: Nachträgliches Richtigstellen wirkt nur nach vorn.
  - ⚠ **Kühlen spart nichts, es kostet.** Die Ersparnis gegenüber deiner alten Heizung wird nur
    aus der **Heizhälfte** gerechnet. Ohne diese Trennung stand für eine überwiegend kühlende
    Klimaanlage eine **negative** Ersparnis und eine **negative** CO₂-Bilanz, obwohl sie im Winter
    sauber geheizt hat — im Testfall −45,04 € und −52 kg statt +2,48 € und +8,2 kg.
  - ⚠ **Widersprüche werden nicht zurechtgebogen.** Trägst du den Monatsverbrauch nachträglich
    kleiner ein als die schon erfasste Aufteilung, verwirft eedc die Aufteilung, statt sie passend
    zu kürzen — und der Daten-Check sagt dir, welche Monate betroffen sind.
  - ⚠ **Auch hier offen gesagt: kein Testgerät.** Abgesichert gegen nachgebaute Daten und eine
    eigene Testinstanz, nicht an einer echten Klimaanlage. Rückmeldungen bitte in
    [#263](https://github.com/supernova1963/eedc-homeassistant/issues/263).

---

## v4.0.20 — Eine Kilowattstunde, ein Preis

### Speicher-Ersparnis wurde doppelt gezählt

**Betrifft dich das?** Ja, wenn du einen **Speicher** erfasst hast — egal ob er einem
Wechselrichter oder Balkonkraftwerk zugeordnet ist oder eigenständig geführt wird.

Unter *Auswertungen → ROI* rechnet eedc die Ersparnis deiner Anlage aus dem **Eigenverbrauch**,
also aus allem, was erzeugt und nicht eingespeist wurde. Was durch deinen Akku läuft, steckt da
schon drin: Es wurde nicht eingespeist, sondern später im Haus verbraucht. Trotzdem stand der
Speicher daneben noch einmal mit seinem eigenen Beitrag — und beides wurde addiert.

An einer gemeldeten Anlage waren das 2.133 kWh Eigenverbrauch zu 31,95 ct **plus** 717 kWh
Entladung zu 23,95 ct: **55,9 ct für eine Kilowattstunde, die einmal geflossen ist.** Die
Jahres-Ersparnis stand bei 896 € statt 724 €, die Amortisation bei 2,2 statt 2,8 Jahren.

Jetzt wird **zerlegt statt addiert**. Die Gesamtzahl kommt weiter aus der Anlagen-Rechnung, und
dein Speicher bekommt seinen Anteil **daraus**. Er behält also seine eigene Zahl — du siehst
weiterhin, was der Akku beiträgt —, sie zählt nur nicht mehr zweimal.

**Was du tun musst:** nichts. Deine Zahlen werden kleiner und deine Amortisation länger; das ist
die Korrektur einer Überschätzung, nicht eine Verschlechterung deiner Anlage.

Zwei Dinge bleiben, wie sie waren:

- **Wer aus dem Netz lädt** (dynamischer Tarif, Arbitrage), behält diesen Anteil unverändert. Er
  stammt aus der Tarifdifferenz und steckt gerade nicht im Eigenverbrauch.
- **Energiebilanz, Autarkie, Eigenverbrauchsquote und CO₂ waren nie betroffen.** Dort hat eedc von
  Anfang an richtig gerechnet.

---

## v4.0.19 — Zahlen, die ihre Grundlage kennen

Vier Korrekturen, die dasselbe Muster haben: eedc nannte eine Zahl, für die es die Grundlage nicht
hatte. Zweimal war sie zu hoch, zweimal zu niedrig.

### Balkonkraftwerk mit Modulen und Speicher: Ersparnis wurde dreifach gezählt

**Betrifft dich das?** Nur, wenn du **PV-Module oder einen Speicher unter dein Balkonkraftwerk
gehängt** hast. Wer sein Balkonkraftwerk allein erfasst hat, sieht keine veränderte Zahl.

Seit v4.0.18 kannst du PV-Module einem Balkonkraftwerk zuordnen, einen Speicher schon länger. Unter
*Auswertungen → ROI* bekam dann **jede Ebene ihre eigene Zeile mit eigener Jahres-Ersparnis** — und
die Gesamtzeile hat sie addiert. Alle drei Beträge stammen aber aus **derselben** Energie: dem Strom
deiner Module. An einer gemeldeten Anlage standen so **1.079 € Ersparnis im Jahr** statt der
gemessenen **606 €**, und die Amortisation bei **1,9 statt 3,3 Jahren** — die Anlage sah rund 43 %
schneller bezahlt aus, als sie ist.

Bei einem **Wechselrichter** war das nie so: Gerät, Module und Speicher stehen dort seit jeher in
**einer** Systemzeile, gerade weil sich ihre Ersparnisse nicht addieren lassen. Das gilt jetzt für
das Balkonkraftwerk genauso — hängt etwas daran, ist es der Kopf eines Systems, und die Komponenten
stehen aufgeklappt darunter. Die Zeile behält **den Namen deines Geräts** und sein Symbol.

Nebenbei behoben: Das zugeordnete Modul stand mit dem Zusatz **„(ohne WR)"** und der Aufforderung
„bitte zuordnen" da — obwohl du es zugeordnet **hattest**, nur eben an ein Balkonkraftwerk.

**Was du tun musst:** nichts. Die Zahlen stimmen ab dem nächsten Aufruf.

### Im Monat der Inbetriebnahme sah deine Anlage schlecht aus

**Betrifft dich das?** Ja, wenn deine Anlage **mitten in einem Monat** ans Netz ging — also fast
jeden einmal.

Unter *Auswertungen → Prognose* stellt eedc der gemessenen Erzeugung je Modul den Erwartungswert
gegenüber. Im Monat der Inbetriebnahme stand dort die Erwartung für den **ganzen** Monat — auch wenn
die Anlage erst am 19. lief. Die Kennzahl maß damit dein Einschaltdatum statt deine Anlage: An einer
gemeldeten Anlage stand der März bei **0,35**, während dieselbe Anlage in **jedem** vollen Monat
über 1,0 lag — und dieser eine Monat zog die Jahresbilanz von etwa 1,08 auf 0,97.

Jetzt zählt der Erwartungswert nur die Tage, an denen es das Gerät gab: im Beispiel 13 von 31, und
die Kennzahl springt auf **0,83** — passend zu den übrigen Monaten. Der Monat einer **Stilllegung**
wird genauso behandelt.

Zwei Feinheiten: Innerhalb des Monats wird **gleichmäßig** verteilt; im Frühjahr trägt die zweite
Monatshälfte etwas mehr, der gekürzte Erwartungswert fällt dort also eher zu niedrig aus. Und der
**saisonale** Vergleich („wie fällt der Mai typischerweise aus") bleibt bewusst ungekürzt — er
mittelt über Jahre, dort wäre die Kürzung eine doppelte Strafe.

**Was du tun musst:** nichts. Volle Monate und deine Historie ändern sich um keine Stelle.

### Prognose: ein Tag mit fast 0 kWh, der keiner war

**Betrifft dich das?** Ja, wenn du unter *Einstellungen* ein **bestimmtes Wettermodell** gewählt
hast. Wer auf *automatisch* steht, war nie betroffen.

In *Cockpit → Live* und in der 14-Tage-Prognose stand gelegentlich ein Tag mit einem Ertrag nahe
null und einer Temperatur von „—" — eingerahmt von normalen Werten davor und danach. Es sah nach
einem außergewöhnlich schlechten Tag aus, war aber gar keine Vorhersage.

Der Grund: Jedes Wettermodell hat eine **Reichweite**, und am letzten Tag innerhalb dieser
Reichweite liefert es oft nur noch die ersten Stunden. Gemessen an DWD ICON-D2 (Reichweite 2 Tage):
Das Modell endete um **08:00** — die 15 Stunden danach, also der ganze Ertragszeitraum, fehlten
schlicht. eedc holt für solche Fälle **zusätzlich** eine allgemeine Vorhersage, hat sie aber genau
dann verworfen, wenn dein Modell für den Tag „irgendetwas" geliefert hatte — auch wenn es nur ein
paar Nachtstunden waren.

Jetzt entscheidet nicht mehr, **ob** dein Modell etwas zu dem Tag sagt, sondern **wie viel des
Tages** es abdeckt. Wo die allgemeine Vorhersage mehr Stunden trägt, trägt sie den Tag — und die
Quellenangabe nennt dann beide. **Deine Modellwahl bleibt unangetastet:** bei gleicher Abdeckung
behält dein Modell den Vorrang, Tag für Tag.

Der Tag bekommt auch seine übrigen Werte zurück — Temperatur, Nachmittagsertrag und Niederschlag
standen dort ebenfalls leer.

**Was du tun musst:** nichts. Betroffen war übrigens mehr als die Anzeige: Dieselbe Prognose speist
deine Sensoren in Home Assistant und die nächtliche Genauigkeits-Mitschrift.

### Balkonkraftwerk mit mehreren Modulen: nur eines wurde gerechnet

**Betrifft dich das?** Ja, wenn dein Balkonkraftwerk **mehr als ein Modul** hat und du eine Anzahl
gepflegt hast.

Wo eedc die Wirtschaftlichkeit eines Balkonkraftwerks **schätzt** — also dort, wo keine gemessenen
Modulwerte vorliegen —, las es die Leistung **eines einzelnen Moduls** und ließ die **Anzahl** außer
Acht. Ein Balkonkraftwerk mit **4 × 500 Wp** rechnete damit mit 500 Wp statt 2.000 und meldete rund
**ein Viertel** seiner Ersparnis; unter *Auswertungen → ROI* stand dort eine viel zu lange
Amortisation. Auch der Hinweistext nannte die falsche Leistung.

**Was du tun musst:** nichts. Deine Zahlen bewegen sich nach oben, in die richtige Richtung. Ein
Balkonkraftwerk mit einem einzigen Modul sieht keine veränderte Zahl.

---

## v4.0.18 — Einrichtung, die nicht gegen dich arbeitet

### Balkonkraftwerk: mehrere Ausrichtungen über zugeordnete PV-Module

Ein Balkonkraftwerk hat in eedc **ein** Feld für die Ausrichtung und **eines** für die Neigung. Wer
seine Module über Eck hängt — Balkon nach Ost, Terrasse nach West —, konnte das bisher nicht
abbilden. Und der naheliegende Weg über *Einstellungen → PV-Module* ging nicht: Ein PV-Modul musste
einem **Wechselrichter** zugeordnet werden, und ein Balkonkraftwerk war keiner. Dabei ist ein
Balkonkraftwerk Erzeuger und Wechselrichter in einem, und einen Akku durfte es längst tragen.

Jetzt kannst du **PV-Module einem Balkonkraftwerk zuordnen** — im Formular unter *Einstellungen →
Investitionen* und auch im **Einrichtungsassistenten**. Jedes Modul trägt dann seine eigene
Ausrichtung und Neigung, und die Prognose rechnet jede Richtung getrennt.

Zwei Dinge, die dabei wichtig sind:

- **Nennleistung, Ausrichtung und Neigung kommen ab dann von den Modulen.** Das Balkonkraftwerk
  zeigt als Leistung die Summe seiner Module; seine eigenen Felder beschreiben nur noch das Gerät.
  Das Formular schreibt es an der Stelle dazu.
- **Die *Wechselrichter-Leistung* gilt weiter.** Die 800 W gehören dem Gerät und begrenzen die
  **Summe** aller Module — sie ergeben sich nicht aus ihnen. Bitte weiter pflegen, sonst rechnet die
  Prognose mit der vollen Modulleistung.

Beim **Monatsabschluss** ändert sich für dich nichts: Der Wert *Erzeugung* am Balkonkraftwerk bleibt
nutzbar — bei einem Set ist der Wechselrichter meist der einzige Zähler. Er gilt dann als
Gesamtsumme der Module: Hat ein Modul einen eigenen Messwert, gewinnt der; die übrigen bekommen den
Rest nach Leistungsanteil. Doppelt gezählt wird nichts.

> ⚠ **Nachträglich richtiggestellt (August 2026):** Der letzte Satz stimmte für die **Energie**,
> aber nicht für die **Wirtschaftlichkeit**. Unter *Auswertungen → ROI* wurde die Ersparnis eines
> Balkonkraftwerks mit zugeordneten Modulen und Speicher tatsächlich mehrfach gezählt — die
> Gesamt-Amortisation stand dadurch deutlich zu kurz. Behoben in v4.0.19; der Punkt steht dort
> oben ausführlich. Unauffällig war es, weil Autarkie, Eigenverbrauchsquote und CO₂ von Anfang an
> korrekt rechneten: die Sperre gegen Doppelzählung saß auf der Energieseite, und die
> Wirtschaftlichkeit nahm einen anderen Weg.
>
> ⚠ **Nachträglich richtiggestellt (September 2026):** Auch für die **Energie** galt der Satz nur
> auf der **Monatsebene**. In der Live-Ansicht, in den Stunden- und Tageswerten und im laufenden
> Monat zählte ein Balkonkraftwerk **neben** seinen zugeordneten Modulen mit, sobald die Module
> eigene Sensoren trugen — im Energiefluss standen dann etwa 167 W für 84 gemessene. Jetzt trägt
> das Gerät auf allen Ebenen nur, was seinen Modulen fehlt. Unauffällig war es, weil die
> Empfehlung „Module einzeln anlegen" bis dahin ohne eigene Modul-Sensoren umgesetzt wurde; erst mit
> ihnen wurde die zweite Zählung sichtbar (gemeldet im Forum, September 2026).

**Wer keine Module zuordnet, sieht keine veränderte Zahl.**

### Balkonkraftwerk aus dem Einrichtungsassistenten: Prognose war leer

Wer sein Balkonkraftwerk über den **Einrichtungsassistenten** angelegt hat, sah in *Cockpit → Live*
und *Cockpit → Aussicht* **keine Solarprognose** — obwohl Leistung pro Modul, Anzahl, Ausrichtung
und Neigung gepflegt waren.

Der Grund: Beim Balkonkraftwerk entsteht die Nennleistung aus „Anzahl × Leistung pro Modul". Der
Assistent hat nur diese beiden Angaben hinterlegt, das Investitionsformular zusätzlich den daraus
berechneten Wert — und drei Stellen im Prognose-Pfad lasen ausschließlich den berechneten. Sie
fanden dort **0 kW** und verwarfen das Gerät als „ohne Leistung". Bei einer Anlage, die **nur** aus
einem Balkonkraftwerk besteht, blieb damit nichts übrig, worüber sich etwas rechnen ließe.

Beide Hälften sind behoben — die Lesestellen fragen die Leistung jetzt so ab, wie sie beim
Balkonkraftwerk zustande kommt, und der Assistent hinterlegt sie zusätzlich berechnet.

- **Es wirkt ohne Zutun und rückwirkend**, auch für Anlagen aus einem **Backup**: Die Prognose ist
  ab dem nächsten Aufruf da. Nichts nachpflegen, nichts neu anlegen.
- **Betroffen war mehr als die Anzeige:** Der nächtliche Vorablauf, der die Prognosegenauigkeit
  mitschreibt und daraus den Lernfaktor bildet, brach bei diesen Anlagen ebenfalls ab. Er bekam nur
  an Tagen einen Messpunkt, an denen jemand *Cockpit → Live* geöffnet hat.
- **Wer sein Balkonkraftwerk über das Formular angelegt hat, war nie betroffen.**

### Kein alter Hinweis mehr über gefüllten Blöcken

Der Reiter *Komponenten* erklärt bei einem leeren Gerät, **warum** dort nichts steht. Diese
Erklärung wurde zwischengespeichert — und stand deshalb nach dem Erfassen von Monatswerten beim
Zurückwechseln noch einen Moment über den nun gefüllten Blöcken. Sie wird jetzt jedes Mal frisch
geholt und erscheint erst, wenn sie zutrifft. Beim Laden zeigt der Bereich wie bisher nichts an.

### „Anlage nicht gefunden" nach dem Löschen der letzten Anlage

eedc merkt sich, welche Anlage du zuletzt ausgewählt hattest. Diese Merkung wurde beim Löschen nie
geräumt — und die Prüfung, ob es die gemerkte Anlage noch gibt, lief ausgerechnet dann nicht, wenn
**gar keine** Anlage mehr da war.

Die Folge: Wer seine einzige Anlage löschte und danach eine Komponente anlegen wollte, füllte das
Formular aus, klickte auf Speichern — und bekam **„Anlage nicht gefunden"**, für eine Anlage, die er
selbst gelöscht hatte. Im Einrichtungsassistenten dasselbe: Er merkte beim Start, dass die Anlage
weg ist, und behielt die Merkung trotzdem.

Beides ist behoben. Die Merkung wird geräumt, sobald feststeht, dass keine Anlage existiert, und der
Assistent kehrt dann zum Schritt *Anlage* zurück. Ein kurzer **Verbindungsabbruch räumt nichts** —
sonst wäre die Auswahl bei jedem Aussetzer weg. Wer eine Anlage hat, merkt von alledem nichts.

### Geräte unter „Sonstiges" zeigen ihren Verbrauch richtig

Ein Heizstab, eine Poolpumpe oder eine Klimasteckdose stand in *Cockpit → Tag* mit **negativen**
Stundenwerten — in der Summenzeile etwa „−5,59 kWh". Das kam aus dem Diagramm darüber: Dort werden
Quellen nach oben und Verbraucher nach unten gezeichnet, und dafür bekommt jeder Verbraucher ein
Minus. In einer **Tabelle** bedeutet dasselbe Minus aber etwas völlig anderes.

In Tabelle, Summenzeile und CSV-Export steht jetzt der Betrag. Die **Batterie behält ihr
Vorzeichen** — dort sagt die Richtung, ob geladen oder entladen wurde. Es wurde nichts
umgerechnet: **Auch alle zurückliegenden Tage sind sofort richtig**, du musst nichts neu berechnen.
Energiebilanz, Hausverbrauch und Monatswerte waren nie betroffen.

### Und sie rechnen jetzt mit deinem Zähler statt mit einer Schätzung

Hast du so einem Gerät einen **kWh-Zähler** zugeordnet, nimmt eedc jetzt dessen Werte. Bisher
entstanden die Stundenwerte aus dem Mittelwert des **Leistungssensors** — bei einem Heizstab, der
mit 6 kW an- und wieder ausschaltet, wird das schnell ungenau: gemeldet wurden 5,59 kWh für einen
Tag, an dem der Energiezähler 3,0 kWh zeigte. Wärmepumpe, Wallbox und PV machen das längst so.

Die **Kurvenform** im Diagramm kommt weiter vom Leistungssensor — nur die Menge stammt jetzt vom
Zähler. Hast du nur einen Leistungssensor, ändert sich nichts; genauer geht es dort nicht.
Zurückliegende Tage holst du dir über *Einstellungen → Daten → **Tag neu berechnen***.

*Beides ist an einem Screenshot von rapahl sichtbar geworden — die Ursache der zweiten Sache hat
er selbst richtig vermutet.*

### Dein erster Stromtarif deckt jetzt seinen ganzen Monat ab

Legst du deinen **ersten** Tarif an, schlägt eedc als „Gültig ab" das Inbetriebnahme-Datum deiner
Anlage vor. Das ist sinnvoll — sonst fallen importierte Altmonate hinter den Tarif. Nur: eedc
rechnet einen Monat immer mit **einem** Preis und fragt dafür am **Monatsersten** nach dem
gültigen Tarif. Stand dort der 3. August, war der August nicht abgedeckt, und der ganze Monat
rechnete mit den Standardwerten — obwohl sichtbar ein Tarif gepflegt war.

Der Vorschlag springt jetzt auf den **Monatsanfang**. An deiner Rechnung ändert das nichts: Die
Regel „ein Monat, ein Preis" bleibt, ein späterer Tarifwechsel wirkt weiterhin erst im
Folgemonat. Und ab dem **zweiten** Tarif bleibt „heute" der Vorschlag — ein Wechsel soll nicht
rückwirkend gelten.

**Bestehende Tarife rührt das Update nicht an.** Ob es dich betrifft, sagt dir der Daten-Checker:
Er meldet als Fehler, wenn Monate mit Daten vor deinem ersten Tarif liegen. Dort kannst du das
Datum von Hand auf den Monatsanfang ziehen.

*Gefunden hat es Knallfrosch im Forum — er hat nachgerechnet und kam auf 14,27 € statt der
angezeigten 16,05 €.*

### Ein „Sonstiges"-Gerät ohne Kategorie zeigt dir jetzt alle passenden Felder

**Betrifft dich das?** Wenn du ein Gerät unter *Sonstiges* führst, bei dem das Feld **Kategorie**
leer ist. Das kommt bei Geräten aus einem alten Backup oder aus einem Import vor — beim Anlegen
von Hand ist immer eine gesetzt.

Bisher hat eedc bei so einem Gerät stillschweigend **Erzeuger** angenommen und dir nur dessen vier
Felder angeboten: Erzeugung, Eigenverbrauch, Einspeisung, Einspeise-Erlös. Ist das Gerät in
Wirklichkeit ein **Verbraucher**, waren das genau die falschen vier — seinen Verbrauch, den
PV-Anteil und den Netzbezug konntest du in *Einstellungen → Datenquellen* und im Monatsabschluss
gar nicht erst zuordnen oder eintragen. Und die Auswertung sucht für dasselbe Gerät genau diese
drei: eedc bot dir also ausschließlich Felder an, die es bei diesem Gerät nirgends liest.

Ohne gepflegte Kategorie stehen jetzt **alle sieben** Felder bereit — du trägst ein, was das Gerät
hat. Dasselbe im **Komponenten-Hub**: Dort stand bei so einem Verbraucher überall **0,00**, obwohl
gepflegte Werte da waren. Jetzt entscheidet der Bestand: Wo Erzeugung erfasst ist, wird als
Erzeuger ausgewertet, sonst als Verbraucher.

**Hast du eine Kategorie gepflegt, ändert sich für dich nichts.** Es verschwindet auch nichts —
die Erzeugungs-Felder bleiben sichtbar, bereits gepflegte Werte stehen unverändert da. Der saubere
Weg bleibt trotzdem, die Kategorie zu setzen (*Einstellungen → Investitionen*): Dann ist deine
Erfassungsmaske wieder kurz.

### Kein Speicher-Wirkungsgrad über 100 % mehr

Ein Speicher kann nicht mehr abgeben, als er aufgenommen hat. Trotzdem stand bei manchen Anlagen
ein Wert wie **104 %** da — in *Cockpit → Jahr*, in *Auswertungen → Komponenten* und *→ Tabelle*,
im Speicher-Dashboard, beim Balkonkraftwerk und im HA-Sensor *Speicher-Effizienz*. In *Cockpit →
Jahr* stand unter der Zahl sogar noch „über das ganze Fenster gerechnet" — als wäre sie damit
abgesichert.

Die Regel dagegen gab es seit v4.0.16 schon, sie galt bisher nur für *Cockpit → Tag* und
*→ Monat*. Jetzt rechnen **alle** Sichten nach derselben Regel: Statt einer unmöglichen Zahl steht
dort „—", und daneben der Grund.

**Was so ein Wert dir sagt:** nichts über deinen Speicher, aber viel über die erfassten Mengen.
Fast immer steckt eine „Ladung" dahinter, in der nur die **PV-Ladung** steht, während die
**Netzladung** als zweiter Posten daneben gepflegt ist — in das Feld *Ladung* gehört die
**gesamte** Ladung. Der Daten-Checker sagt dir das, samt betroffenem Feld.

Zwei Stellen — das **Speicher-Dashboard** und die Liste in *Auswertungen → ROI* — haben so einen
Wert bisher still auf **glatt 100,0 %** gerundet. Das war die unangenehmere Variante: Die Zahl sah
plausibel aus, und du konntest ihr nicht ansehen, dass gemessen etwas ganz anderes dasteht. Auch
sie rechnen jetzt nach derselben Regel. Für die **Wirtschaftlichkeits-Prognose** ändert sich
nichts an der Systematik: Wo sich kein Wirkungsgrad ermitteln lässt, rechnet eedc weiter mit dem
**gepflegten** Wert aus den Speicher-Parametern — so wie bisher schon bei zu kurzem Zeitraum, und
weiterhin gekennzeichnet.

**Hast du plausible Werte, ändert sich für dich nichts** — unter 100 % steht dieselbe Zahl wie
bisher. **Ein Hinweis für Home Assistant:** In diesem Fall liefert der Sensor *Speicher-Effizienz*
jetzt gar keinen Wert mehr (`unknown`) statt eines falschen. In der Langzeitstatistik entsteht
dadurch eine Lücke — genau an den Tagen, an denen dort bisher eine unmögliche Zahl stand.

---

## v4.0.17 — Nicht bewertet heißt keine Zahl

> Ein Nachtrag zu v4.0.16, gefunden beim Durchspielen der neuen Fälle: Die Zeilen, die seit gestern „nicht bewertet" sagen können, zeigten in einer Spalte trotzdem eine Zahl.

### Eine „nicht bewertete" Zeile zeigt keine Jahres-Einsparung mehr

**Betrifft dich das?** Wenn du in *Auswertungen → ROI* eine Zeile mit dem Zusatz **„nicht bewertet"** hast — also eine Wärmepumpe mit „Nichts ersetzt (Neubau)" oder ohne gepflegten Wärmebedarf, oder einen **Speicher ohne gepflegte Kapazität**.

Bei diesen Zeilen stand in der Spalte *Jahres-Einsparung* trotzdem ein Betrag, zum Beispiel **−200,00 €**. Das war die Höhe der bei diesem Gerät gepflegten **Betriebskosten** — abgezogen von einer Ersparnis, die es gar nicht gibt. Die Gesamt-Einsparung deiner Anlage fiel dadurch um 1.555 € statt um die 1.355 €, die mit der Bewertung entfallen.

Dort steht jetzt **„—"**, wie in allen anderen Spalten dieser Zeile auch.

⚠ **Deine Betriebskosten sind nicht verschwunden.** Sie fallen real an und zählen weiterhin dort, wo sie hingehören: in der Amortisationsdauer und in dem Satz darunter, der sie ausdrücklich nennt („inkl. 200,00 €/Jahr Betriebskosten"). Was wegfällt, ist nur die Behauptung, ein Gerät habe **minus** 200 € *gespart*.

⚠ **Wer gepflegte Daten hat, sieht keinen Unterschied.**

### Eine Wartungsrechnung schaltet die Bewertung nicht mehr frei

**Betrifft dich das?** Wenn du an einem solchen Gerät **sonstige Erträge oder Ausgaben** erfasst hast — eine Wartungsrechnung, eine Förderung. Das dürfte auf die meisten Wärmepumpen zutreffen.

Sobald dort ein Betrag gepflegt war, verschwand der Zusatz „nicht bewertet" an der Zeile, und die Zahl aus dem Punkt oben wurde **sichtbar** angezeigt. Der Gedanke dahinter war gut gemeint: Hast du selbst einen Betrag gepflegt, soll deine Zahl dastehen statt eines Strichs.

**Nur zeigt diese Spalte deinen Betrag gar nicht.** Nachgemessen: Eine gepflegte **Förderung von 180 €** ließ die Zeile „0,00 €" anzeigen — also „spart nichts", obwohl nichts bewertet war. Dein Betrag wirkt an der Stelle, an der er hingehört: im **Kapitaleinsatz** dieser Zeile (im Beispiel 8.000 € → 7.820 €) und in der Detail-Aufschlüsselung darunter. Dort ist er unverändert.

⚠ **An bewerteten Zeilen ändert sich nichts** — sie waren davon nie betroffen.

### Die Prognose-Seite hat wieder eine Spaltenflucht

**Betrifft dich das?** Wenn du *Auswertungen → Prognose* von oben nach unten liest.

OpenMeteo, eedc, Solcast und IST tauchen dort in **vier** Tabellen auf — Quellen-Genauigkeit, Stundenvergleich, 7-Tage-Vergleich und Genauigkeits-Tracking. Jede hat ihre Spalten bisher selbst festgelegt, und keine zwei begannen an derselben Stelle. Für dieselbe Quelle musste man den Blick jedes Mal versetzen.

Mit v4.0.16 waren zwei davon zur Deckung gebracht worden. Gemeldet war aber das Gesamtbild — zu Recht: Es waren vier verschiedene Raster.

Jetzt kommt der Spaltenplan aus **einer** Stelle. Alle vier Tabellen benutzen ihn, und eine künftige fünfte erbt ihn.

> **Zwei Dinge sehen dadurch anders aus.** Tabellen ohne eigene Abweichungs-Spalte tragen an deren Stelle eine **leere** Spalte — das ist der Preis dafür, dass die Quellen fluchten. Und das **Genauigkeits-Tracking blendet die Solcast-Spalten aus, wenn du Solcast nicht eingerichtet hast**; vorher standen dort drei Striche.

⚠ **Es ändert sich keine Zahl.**

*(Gemeldet von rapahl.)*

### Heizstab, Poolpumpe & Co. haben wieder Tageswerte

**Betrifft dich das?** Wenn du ein Gerät unter *Sonstiges* mit der Kategorie **Verbraucher** führst und ihm einen eigenen kWh-Zähler zugeordnet hast.

Sein Verbrauch stand im **Monat** korrekt da — auf **Tagesebene** aber nirgends: keine Spalte in *Auswertungen → Tabelle*, kein Anteil im Stundenverlauf, kein Gerätebeitrag im Tagesdetail. Es sah aus, als wäre der Sensor nicht zugeordnet.

Dahinter steckte ein Feldname, der an zwei Stellen verschieden hieß. Die Zuordnung speichert das Feld als `verbrauch_sonstig_kwh` und eedc veröffentlicht sein MQTT-Topic unter demselben Namen — der Auswerte-Pfad suchte aber nach `verbrauch_kwh`, einem Namen, den es für diesen Gerätetyp gar nicht gibt. eedc hat also ein Topic **selbst veröffentlicht und beim Einlesen wieder weggeworfen**.

> **Ein *Erzeuger* unter Sonstiges war nie betroffen** — ein Mini-BHKW etwa. Dort heißen beide Seiten gleich, und genau deshalb ist es so lange niemandem aufgefallen.

⚠ **Es war keine Zahl falsch.** Der Tagesverbrauch wird aus Erzeugung, Netzbezug, Einspeisung und Speicher gebildet und nicht aus der Summe der einzelnen Geräte. Gefehlt hat die **Aufschlüsselung**, nicht die Menge — Autarkie, Kosten und CO₂ waren unberührt.

⚠ **Und die vergangenen Tage?** Wenn dein Zähler ein **Home-Assistant-Sensor** ist, hol sie dir über *Einstellungen → Daten → Tag neu berechnen*: Dort wird die Langzeitstatistik aus HA neu gelesen, und der Sensor wird jetzt gefunden. Lieferst du die Werte **per MQTT**, gibt es Tageswerte **ab jetzt** — die Messwerte von damals sind nie gespeichert worden, und eedc erfindet sie nicht.

*(Gemeldet von rapahl.)*

---

## v4.0.16 — Gepflegt statt geraten

> Diesmal ging es fast durchweg darum, dass zwei Angaben auf demselben Bildschirm einander widersprachen — ein Wirkungsgrad ohne Einordnung, zwei Beträge mit einem Cent Abstand, eine Δ-Spalte, die nicht zu ihren Nachbarn passte, und eine Null, hinter der nichts gemessen war. Gefunden haben das durchweg Anwender beim genauen Hinsehen.

### Neu: „Nichts ersetzt (Neubau)" — und Klimaanlagen, die heizen, werden endlich bewertet

**Betrifft dich das?** Wenn deine Wärmepumpe **keine** frühere Heizung ersetzt hat (Neubau), oder wenn du eine **Split-Klimaanlage** hast, oder wenn bei deiner Wärmepumpe **kein Wärmebedarf** gepflegt ist.

Beim *alten Energieträger* konntest du bisher nur Erdgas, Heizöl oder Strom wählen — Erdgas war die Vorgabe. Dass es gar keine Vorgängerheizung gab, ließ sich nicht sagen. Also hat eedc auch einer Wärmepumpe im Neubau eine Ersparnis gegenüber einer Gasheizung angerechnet, die es nie gab: in der ROI-Tabelle, in den Aussichten, im Wärmepumpen-Dashboard, im Jahresbericht und im HA-Sensor.

**Neu ist die Option „Nichts ersetzt (Neubau)".** Wer sie wählt, sieht an diesen Stellen **„nicht bewertet"** statt einer Zahl. Stromverbrauch, PV-Anteil, Kosten und der CO₂-Wert des Geräts selbst bleiben unverändert — es entfällt nur der Vergleich mit einer Heizung, die es nicht gibt.

**Für Split-Klimaanlagen ist das zugleich eine Korrektur in die andere Richtung.** eedc hat bei der Wärmepumpenart *Luft-Luft* die Wirtschaftlichkeit bisher **grundsätzlich** unterdrückt, mit der Begründung, so ein Gerät ersetze keine Heizung. Das stimmt nicht: Eine Luft-Luft-Wärmepumpe kann sehr wohl eine Gasheizung ersetzen, und viele heizen damit. Heizt du mit deiner Klimaanlage, trag den **Heizwärmebedarf** ein — die beiden Felder werden dafür wieder angezeigt —, und du bekommst deine Wirtschaftlichkeit wie bei jeder anderen Wärmepumpe. Kühlst du nur, wähle „Nichts ersetzt".

⚠ **An deinen bestehenden Klimaanlagen ändert sich zunächst nichts.** Wo noch die alte Vorbelegung von 12.000 kWh Heizwärme und 3.000 kWh Warmwasser steht — Werte, die eedc selbst eingesetzt hat und die seit v4.0.6 unsichtbar waren —, bleibt die Zeile „nicht bewertet" und sagt dir genau das. Erst dein eigener Wert schaltet die Bewertung frei. **Es wird nichts automatisch umgeschrieben.**

### Ohne gepflegten Wärmebedarf erfindet eedc keinen mehr

**Betrifft dich das?** Wenn bei deiner Wärmepumpe kein Heizwärme- und Warmwasserbedarf eingetragen ist — typisch bei Geräten, die über einen Import oder den Setup-Assistenten angelegt wurden.

Fehlte der Bedarf, sprang bisher ein Standardwert von 12.000 + 3.000 kWh ein, und daraus entstand eine Ersparnis. Diese Zahl hattest du nie eingegeben. Jetzt steht dort **„nicht bewertet"** mit der Bitte, den Bedarf einzutragen (aus dem Energieausweis oder geschätzt).

⚠ **Das ist eine sichtbare Änderung nach unten** — aber die alte Zahl war keine Schätzung von dir, sondern eine Behauptung von eedc.

⚠ **Hast du den Bedarf gepflegt, siehst du keinen Unterschied.** Und auch die halbe Pflege wird jetzt ehrlich gerechnet: Wer nur den Warmwasserbedarf einträgt, bekommt für die Heizwärme **0** statt der erfundenen 12.000 kWh.

### Deine Klimaanlage wird nicht mehr nach einem Wärmemengenzähler gefragt

**Betrifft dich das?** Nur, wenn du ein Gerät mit der Wärmepumpenart **Luft-Luft (Klimaanlage)** führst.

In *Einstellungen → Datenquellen* stand bei diesem Gerät das Feld **Heizwärme** rot markiert, mit aufgeklapptem Hinweis, und wurde unten als offener Punkt mitgezählt. Eine Split-Klimaanlage hat aber üblicherweise gar keinen Wärmemengenzähler — es gab also nichts zuzuordnen, und der rote Punkt ließ sich durch keine Eingabe abstellen.

Dass das so ist, weiß eedc an anderer Stelle längst: Der Daten-Checker verlangt die Heizwärme bei einer Klimaanlage seit v3.30.3 ausdrücklich nicht. Zwei Ansichten sagten damit über dasselbe Gerät das Gegenteil.

**Was sich für dich ändert:** Das Feld ist bei dieser Wärmepumpenart jetzt **optional** — grau, leise, kein offener Punkt. Dasselbe gilt in der MQTT-Themenliste.

⚠ **Der Stromverbrauch bleibt Pflicht.** Bei einer Klimaanlage ist er die Größe, um die es geht.

⚠ **Hast du doch einen Wärmemengenzähler an deiner Klimaanlage, ordne ihn weiter zu.** Das Feld verschwindet nicht, es fordert nur nichts mehr ein.

⚠ **Für klassische Wärmepumpen ändert sich nichts** — bei Luft-Wasser und Sole-Wasser bleibt die Heizwärme Pflicht. Ebenso bei Altgeräten, bei denen keine Wärmepumpenart gepflegt ist: Eine fehlende Angabe schaltet diese Erwartung nicht stillschweigend ab.

### Fehlende Zählerwerte stehen jetzt als Fehler in der Liste, nicht als Warnung

**Betrifft dich das?** Nur, wenn im Daten-Checker ohnehin schon „MM/JJJJ fehlt" steht oder dein **Inbetriebnahme-Datum** der Anlage nicht gepflegt ist. Wer vollständige Daten hat, merkt von dieser Änderung nichts.

Einspeisung und Netzbezug sind die Basis, auf der eedc überhaupt rechnet. Fehlen sie für einen Monat, weiß eedc nicht, woher der Strom eines Geräts kam — **und rechnet trotzdem weiter**. Und zwar so: Der Direktverbrauch ergibt sich als *Erzeugung minus Einspeisung minus Speicherladung*. Fehlt die Einspeisung, liest diese Rechnung sie als **0** — also gilt deine ganze Erzeugung als Eigenverbrauch, und Eigenverbrauch wird mit dem **Strompreis** bewertet statt mit der Einspeisevergütung.

Was das ausmacht, haben wir an einem echten Monat nachgerechnet: **622 € statt 282 €**. Und ein Hausverbrauch von **1.838 kWh statt 520**. Die Zahl war also nicht ein bisschen ungenau — sie war systematisch **zu gut**. Deshalb ist ein fehlender Monat ab jetzt ein Fehler.

**Was sich für dich ändert:** derselbe Befund an derselben Stelle, mit demselben „Beheben"-Link direkt in den betreffenden Monat — nur rot statt amber, und die Statusleiste unten zählt ihn als Fehler. **An keiner gerechneten Zahl ändert sich etwas.**

Dasselbe gilt für ein fehlendes **Inbetriebnahme-Datum der Anlage**: Ohne dieses Datum weiß eedc nicht, ab wann es überhaupt Zählerwerte erwarten darf. Es weicht dann auf deine Erzeuger aus und zuletzt auf den ersten Monat, den es findet — womit der Anfang aus der Lücke abgeleitet wird und eine fehlende Zeile ganz am Beginn deiner Historie niemandem mehr auffällt.

**Neue Anlagen** lassen sich deshalb im Setup nicht mehr ohne dieses Datum anlegen. **Beim Bearbeiten einer bestehenden Anlage bleibt es freiwillig** — wer dort etwas ändert, will meist etwas ganz anderes tun und soll daran nicht hängenbleiben; es steht dann nur ein Hinweis am Feld.

### Ein Gerät darf älter sein als deine Anlage — eedc sagt jetzt, was das bedeutet

**Betrifft dich das?** Wenn du ein E-Auto, eine Wallbox, eine Wärmepumpe oder ein anderes Gerät hast, das du **vor** der PV-Anlage angeschafft hast.

Das ist der Regelfall, und das Anschaffungsdatum gehört auch auf das echte Datum. Bisher stand dazu nirgends etwas. Jetzt gibt es im Daten-Checker unter *Stammdaten* einen **Hinweis** — ausdrücklich kein Fehler und keine Warnung: „Gerät älter als die Anlage: „Passat GTE" seit 12.03.2017".

Was er sagt: Für die Monate vor deiner Anlage gibt es keine Einspeisungs- und Netzbezugswerte. Ohne die kann eedc für diese Zeit nicht sagen, ob der Strom gekauft oder selbst erzeugt war.

**Was du tun kannst — und was nicht:** Hast du Zählerwerte aus dieser Zeit, trag sie nach. Stimmt umgekehrt das Inbetriebnahme-Datum der **Anlage** nicht, korrigiere dieses. Sonst ist nichts zu tun, und der Hinweis bleibt als Auskunft stehen.

⚠ **Datiere das Gerät nicht um.** Genau das hat jemand getan, um eine ältere Meldung loszuwerden — danach war die echte Anschaffungshistorie seines Fahrzeugs weg. Diese neue Zeile ist kein Mangel, den du abstellen sollst.

### „Einspeisung und Netzbezug sind beide 0" sagt jetzt, was gilt, wenn du nichts tust

**Betrifft dich das?** Wenn dir dieser Hinweis im Daten-Checker begegnet ist.

Als Begründung stand dort nur „Wahrscheinlich fehlende Daten". Für eine Anlage **ohne Netzanschluss** (Inselbetrieb) oder einen Monat **außer Betrieb** — Umzug, Defekt — ist die 0 aber richtig, und der Hinweis ließ sich durch keine Eingabe abstellen.

Das soll es in eedc nicht geben: Ein Befund, den du nicht auflösen kannst, ist ein Fehler bei uns und keine Aufgabe für dich. Der Text nennt jetzt zuerst den Regelfall — Werte nachtragen, der Link führt direkt in den Monat — und sagt danach, dass 0 richtig sein kann und dann nichts zu tun ist.

### Im Setup-Assistenten gibt es fürs Balkonkraftwerk jetzt alle neun Ausrichtungen

**Betrifft dich das?** Wenn du ein Balkonkraftwerk über den Setup-Assistenten anlegst und es nach **Nordost, Nord oder Nordwest** zeigt.

Diese drei Richtungen fehlten dort — es gab nur sechs zur Auswahl. Legtest du dasselbe Gerät stattdessen unter *Einstellungen → Investitionen* an, bekamst du alle neun. Welche Ausrichtungen zur Wahl standen, hing also davon ab, über welchen Weg du das Gerät angelegt hast; für ein Fassaden-Balkonkraftwerk nach Nordosten war der eine Weg schlicht versperrt.

Jetzt gilt **eine** Liste für Assistent und Formular, für PV-Module wie fürs Balkonkraftwerk.

⚠ **Bereits gepflegte Ausrichtungen bleiben unverändert** — es kommen nur Auswahlmöglichkeiten dazu.

### „Ein größerer Speicher hätte nichts gebracht" — das stimmte nicht für jeden

**Betrifft dich das?** Wenn du deinen Speicher **nicht bis ganz unten** leerfährst, also eine eigene Entlade-Untergrenze eingestellt hast (10 %, 20 % — was die Zellen schont). Und wenn du beim Speicher die **nutzbare Kapazität** gepflegt hast.

Im Speicher-Hub steht der Block *Hätte mehr Kapazität geholfen?*. Er ist bewusst streng: Mehr Kapazität bringt nur dann etwas, wenn dein Speicher nachts auch wirklich **leer** wird — sonst hätte die zusätzlich gespeicherte Energie am nächsten Morgen niemand abgenommen, sie wäre nur teurer Ballast.

Nur hieß „leer" bisher fest: **Ladestand unter 5 %**. Wenn dein Speicher bei 20 % abschaltet, erreicht er diese 5 % nie. Für eedc lief er damit in **keiner einzigen Nacht** leer — und das Ergebnis konnte gar nichts anderes sein als **0 kWh**. Darüber stand dann der Satz „Ein größerer Speicher hätte hier nichts gebracht", als sei das gemessen worden.

Im gemeldeten Fall sah das so aus: **4.974 kWh** gingen ins Netz, während der Speicher voll war. Nächte mit leerem Speicher: **0 von 207**. Gleichzeitig zeigt die Ladestandskurve, wie der Speicher jede Nacht bis auf 21 % heruntergeht und dort dreht — er **war** aufgebraucht, nur eben an *seiner* Grenze.

Jetzt nimmt eedc deine eigene Grenze. Sie ergibt sich aus der **nutzbaren Kapazität**, die du beim Speicher gepflegt hast: Stehen dort 24 von 30 kWh, sind 20 % Reserve, und ab dort gilt er als leer. Die Kachel sagt es auch: „leer = Ladestand ≤ 23 % (deine Entladegrenze)".

**Warum 23 und nicht 20?** Weil dein Speicher seine Grenze mit etwas Puffer einhält — im Beispiel dreht er bei 21 %, nicht bei 20 %. Dazu kommt, dass der Ladestand in ganzen Prozent gemeldet wird und diese Auswertung mit Stundenmitteln rechnet. Deshalb zählt eedc drei Prozentpunkte über deiner Grenze schon als leer. Ohne diesen Aufschlag hätte die neue Grenze denselben Fehler gemacht wie die alte, nur mit einer anderen Zahl.

**Hast du die nutzbare Kapazität nicht gepflegt, ändert sich für dich nichts** — dann bleibt es bei den 5 %. Wenn du eine Untergrenze fährst, lohnt sich das Nachtragen: *Einstellungen → Investitionen → dein Speicher → nutzbare Kapazität*. Erst dann kann dir dieser Block eine belastbare Antwort geben.

**Und wo eedc es nicht wissen kann, sagt es das jetzt auch.** Der alte Satz stand nämlich auch dann da, wenn dein Speicher dem Boden nie nahe kam **und** du die nutzbare Kapazität nicht gepflegt hast. Dann gibt es zwei Erklärungen, die zu genau gegenteiligen Antworten führen: Entweder ist dein Speicher groß genug — oder du fährst eine Untergrenze, von der eedc nichts weiß. Statt zu raten steht dort jetzt **„Das lässt sich hier nicht beurteilen"**, dazu dein tiefster gemessener Ladestand und der Hinweis, welches Feld die Frage klärt. Die Kachel *Nutzbares Zusatzpotential* zeigt in diesem Fall **„—"** statt **0 kWh**; eine Null wäre auch dort eine Behauptung.

**Wo die Antwort belegt ist, bleibt sie klar.** Hast du die nutzbare Kapazität gepflegt und dein Speicher blieb trotzdem über seiner Grenze, war er wirklich groß genug — dann steht der eindeutige Satz weiterhin da. Und wer seinen Speicher real leerfährt, im Winter etwa auf 3 %, bekommt ebenfalls die klare Aussage. An den gemessenen Mengen daneben ändert sich nie etwas.

**Auch nebenan wirkt es:** Der Block „Größerer Speicher?" zählt „Tage leergelaufen" jetzt nach derselben Grenze — vorher standen im selben Hub zwei Definitionen von „leer" nebeneinander.

*(Gemeldet von kingcap1.)*

### „Sonstiges" lässt sich jetzt als Spalte einblenden — im Monat und am Tag

**Betrifft dich das?** Wenn du ein Gerät unter **Sonstiges** führst — ein Mini-BHKW, einen Heizstab, eine Poolpumpe.

Bisher gab es in *Auswertungen → Tabelle* keine Möglichkeit, dessen Werte anzusehen: Der Spalten-Wähler kannte die Gruppe schlicht nicht. Damit ließ sich auch nicht prüfen, ob die gepflegten Werte überhaupt ankommen.

Unter „Spalten" steht jetzt die Gruppe **Sonstiges** mit zwei Einträgen:

- **Sonstiges Erzeugung (kWh)** — die Summe deiner Geräte mit der Kategorie *Erzeuger*
- **Sonstiges Verbrauch (kWh)** — die Summe deiner Geräte mit der Kategorie *Verbraucher*

Welche Richtung ein Gerät hat, entscheidet die **Kategorie**, die du bei ihm gepflegt hast (*Komponenten → Sonstiges → bearbeiten*). Beide Spalten sind **nicht** vorausgewählt — du blendest sie ein, wenn du sie brauchst; deine gewohnte Tabelle ändert sich von allein nicht.

> **Warum im Monat manchmal eine Zahl steht und am selben Tag „—":** Die Monatsspalte zeigt, was beim Gerät **erfasst** ist — aus dem Monatsabschluss, einem Import oder einem Sensor. Die Tagesspalte kann nur zeigen, was ein **eigener Sensor oder Zähler** an diesem Tag gemessen hat. Pflegst du dein Gerät nur monatlich, ist das kein Fehler, sondern genau die Auskunft: für den Tag wurde nichts gemessen. Aus demselben Grund ergibt die Summe der Tageszeilen hier nicht zwangsläufig den Monatswert.

Ein Gerät mit der Kategorie *Speicher* bleibt in der **Tagesansicht** außen vor: Dort gibt es je Gerät nur eine Zahl, und die ist bei einem Speicher ein Saldo aus Laden und Entladen — sie ließe sich weder der Erzeugung noch dem Verbrauch zuschlagen.

> **Gas, Öl und Wasser sind nicht dabei** — die bringen eine Menge in m³ oder Litern ohne kWh-Bezug. Deshalb tragen die beiden Spalten ihre Einheit im Namen: Eine Litermenge unter der Beschriftung „kWh" wäre schlicht falsch. Was aus [#377](https://github.com/supernova1963/eedc-homeassistant/issues/377) wird, ist offen — käme es, dann in eigenen Spalten mit eigener Einheit und nicht durch Überschreiben dieser beiden.

> **Auch in der Monatsdaten-Liste** (*Einstellungen → Daten*) stehen die beiden Spalten jetzt zur Wahl — sie hat einen eigenen Spalten-Wähler, und die Gerätegruppe fehlte dort genauso.

*(Gemeldet von rapahl.)*

### Der Speicher-Block „Hätte mehr Kapazität geholfen?" lässt sich stückweise wegräumen

**Betrifft dich das?** Wenn du in *Komponenten → Speicher* Anzeigen parkst, die du nicht brauchst.

Über diesem Block lag bisher **eine** Park-Umhüllung: Befundsatz, die drei Kacheln, die Monats-Grafik und der Hinweis bei mehreren Speichern ließen sich nur gemeinsam wegräumen. Und ein Rechtsklick auf eine einzelne Kachel verdunkelte den ganzen Block statt der Kachel — es sah aus, als sei das Parken kaputt.

Jetzt ist jede der Anzeigen einzeln parkbar, so wie überall sonst. Der Block selbst verschwindet erst, wenn du die letzte davon geparkt hast.

> **Falls du diesen Block schon geparkt hattest:** Er ist nach dem Update wieder da. Die alte Sammel-Kennung gibt es nicht mehr — park einfach neu, was du nicht sehen willst. An den Zahlen und der Grafik ändert sich nichts.

> **Dasselbe galt für den Block „Kategorien"** in *Cockpit → Monat*: Erzeugungs- und Verbrauchs-Balken ließen sich nur gemeinsam wegräumen. Auch sie sind jetzt einzeln parkbar — und auch hier ist eine frühere Parkung dieses Blocks nach dem Update aufgehoben.
>
> Beide Stellen kamen aus einer Durchsicht **aller** park-fähigen Anzeigen. Übrig bleibt eine einzige, die bewusst zusammenbleibt: Beim Regler „Größerer Speicher?" gehören Schieberegler, Ergebnis und Methoden-Hinweis zusammen — ein Regler ohne seine Anzeige wäre sinnlos.

*(Gemeldet von Gernot am Bild.)*

### Der Fortschritt gegen die volle Monatsprognose ist wieder da

**Betrifft dich das?** Wenn du in *Cockpit → Monat* wissen willst, wie weit der laufende Monat gegen die Jahresprognose steht.

In der Energie-Bilanz steht jetzt die Kachel **„Monatsprognose (PVGIS)"**: wie viel der für den **ganzen** Monat prognostizierten Erzeugung bisher erreicht ist — mit Balken und der Zeile „264 von 1.388 kWh · ganzer Monat (Tag 4 von 31)". Wie jede Anzeige ist sie **einzeln parkbar**.

> **Zwei Prozentzahlen, zwei Fragen — sie widersprechen sich nicht.** Die Kachel daneben („IST/SOLL") beantwortet *liefert meine Anlage, was sie bis heute liefern sollte?* und rechnet gegen die abgelaufenen Tage; am 4. eines Monats bedeutet 148 % dort: du liegst vorn. Die neue Kachel beantwortet *wie weit ist der Monat?* — am selben Tag also 19 %. Beide nennen ihr Fenster im Untertitel.

Sie erscheint nur im **laufenden** Monat; ist er vorbei, sagen beide Kacheln dasselbe. Und sie erscheint auch dann, wenn daneben die **Grundlast** steht — bei einer Anlage mit Stundenprofilen gäbe es sonst gar keine Einordnung des laufenden Monats mehr.

> **Was vorher war:** Mit v4.0.10 wurde der SOLL-Vergleich im laufenden Monat auf die abgelaufenen Tage gekürzt — vorher maß er das Datum statt die Anlage (am 4. August „19 %" für eine Anlage, die übers Jahr auf 119 % kam). Diese Korrektur bleibt. Dabei ist aber der Bezug auf die ganze Monatsprognose verschwunden, und der war als Fortschrittsanzeige nützlich. Jetzt stehen beide da.

*(Gemeldet von dietmar1968, Forum-Thread zu eedc.)*

### Fehlt der Strompreis für einen Monat, ist das jetzt ein Fehler

**Betrifft dich das?** Wenn du Monate importiert und den Strompreis erst danach angelegt hast.

Das ist der übliche Weg — und die Falle dabei: Das Tarif-Formular schlägt **heute** als „Gültig ab" vor. Alle älteren Monate fallen damit hinter den Tarif und rechnen mit einer Vorbelegung: **30 ct/kWh** Netzbezug und **8,2 ct/kWh** Einspeisung.

eedc muss mit irgendetwas rechnen, sonst gäbe es für diese Monate gar keine Finanzzahl. Aber das Ergebnis ist ein **geratener Preis auf gemessenen Mengen** — Netto-Ertrag, ROI und Jahresbericht dieser Monate tragen dann eine Zahl, die nicht aus deinen Daten stammt. Der Daten-Checker weist das deshalb ab sofort als **Fehler** aus statt als Warnung.

> **Aufgelöst ist er in einem Schritt:** Beim ältesten Tarif das „Gültig ab" auf den Beginn deiner Daten zurückziehen. Die Auswertungen rechnen sofort neu.

### Ein Gerät unter „Sonstiges" ohne Kategorie war unsichtbar

**Betrifft dich das?** Wenn du ein Gerät unter *Sonstiges* führst, bei dem *Erzeuger* oder *Verbraucher* nicht gepflegt ist — typisch bei Altbestand oder nach einem Import.

In *Cockpit → Monat* zeigte der Block „Sonstige Geräte" es nicht an: Ohne die Angabe galt es stillschweigend als **Erzeuger**, und dort erscheint nur, was auch erzeugt hat. Sein Verbrauch lief in den Summen darüber trotzdem mit — die Zahl war also da, das Gerät dazu nicht.

Ist keine Kategorie gepflegt, entscheidet jetzt der **Wert**, in welcher Richtung das Gerät steht. Hast du die Kategorie gepflegt, gilt unverändert sie.

> **Es ändert sich keine Zahl** — das Gerät wird nur dort sichtbar, wo es hingehört. Die Kategorie nachzupflegen bleibt trotzdem der bessere Weg: Sie ist die einzige Angabe, die auch dann trägt, wenn ein Gerät in einem Monat gar nichts geliefert hat.

### Die beiden Prognose-Tabellen stehen wieder spaltengleich untereinander

**Betrifft dich das?** Wenn du in *Auswertungen → Prognose* den Block **Tages-/Stundenprofil** liest.

Dort folgt der **7-Tage-Vergleich** direkt auf den **Stundenvergleich heute**, und beide zeigen dieselben Quellen in derselben Reihenfolge: OpenMeteo, eedc, Solcast und IST — dazu SFML, wenn du sie als Quelle gewählt hast. Genau deshalb liest man sie untereinander.

Nur begannen die Spalten der oberen Tabelle rund **110 Pixel weiter links** als die der unteren: Der 7-Tage-Vergleich führt vor dem Datum noch das Wetter-Symbol, der Stundenvergleich hatte diese Spalte nicht. Die rechte Hälfte deckte sich dadurch, die erste Quelle nicht — beim Vergleichen musste man den Blick versetzen.

Der Stundenvergleich führt diese Spalte jetzt mit. Sie bleibt leer, hält aber den Aufbau beider Tabellen deckungsgleich.

> **Es ändert sich keine Zahl**, und es verschwindet keine Spalte. Die Werte stehen nur dort, wo man sie beim Untereinanderlesen sucht.

*(Gemeldet von rapahl.)*

### Ein Wirkungsgrad über 100 % steht am Tag nicht mehr kommentarlos da

**Betrifft dich das?** Wenn du einen Speicher hast und in *Cockpit → Tag* die Kachel **Wirkungsgrad** liest.

Dort stand der rohe Quotient „Entladung ÷ Ladung" — und der kann an einem einzelnen Tag über 100 % liegen, ohne dass an deinem Speicher etwas kaputt wäre: Beginnst du morgens mit vollem Speicher und endest abends leer, hast du an diesem Tag mehr entnommen, als du geladen hast. Über einen Monat gleicht sich das aus, über einen Tag nicht.

*Cockpit → Monat* rechnet diesen Übertrag längst heraus und schreibt dazu, worauf der Wert beruht. Die Tagesansicht tat beides nicht — sie zeigte einfach 100,5 %. Jetzt gilt derselbe Maßstab:

- **Ist dein Ladestand gemessen** (SoC-Sensor), wird der Übertrag herausgerechnet: „Ladestand am Rand herausgerechnet".
- **Ist er nicht gemessen** und der Wert bleibt unter 100 %, steht er weiterhin da — mit dem Zusatz „ohne Ladestand gerechnet — ungenau".
- **Ist er nicht gemessen** und der Wert läge über 100 %, steht dort „—" **mit Begründung** statt einer Zahl, die es nicht geben kann.

> **An deinen Lade- und Entlademengen ändert sich nichts** — nur an der einen Prozentzahl daneben.

*(Gemeldet von Knallfrosch; die richtige Erklärung kam von rapahl im selben Faden.)*

### Zwei Beträge auf der Tagesseite unterschieden sich um einen Cent

**Betrifft dich das?** Wenn du in *Cockpit → Tag* die Kachel **Netto-Ertrag** mit der Finanz-Bilanz darunter vergleichst — oder die Kachel **Ø-Preis Netz** liest.

Die Kachel zeigte 16,05 €, die Tabelle summierte dieselben zwei Posten zu 16,04 €. Beides war für sich richtig: Einmal wurde die Summe gerundet, einmal wurden die Summanden gerundet und dann addiert.

Dieselbe Ursache traf den **Ø-Preis Netz**. Er wurde aus zwei bereits gerundeten Zahlen zurückgerechnet und kam an einem Tag mit nur 0,19 kWh Netzbezug auf **31,6 ct/kWh** — obwohl dieselbe Seite mit rund 29,5 ct rechnete.

Die Tageswerte werden jetzt ungerundet weitergereicht und erst bei der Anzeige gerundet, so wie es die Monatsansicht immer schon tat. Der Ø-Preis nennt außerdem den **hinterlegten Tarif deines Tages**, statt ihn zu rekonstruieren.

> **Nebenwirkung, die du magst:** Auch die Summenzeile der Werte-Tabelle rechnet dadurch exakt, statt gerundete Tageswerte zu addieren.

### Die Δ-Spalte passt jetzt zu den zwei Spalten daneben

**Betrifft dich das?** Wenn du in einer Werte-Tabelle den **Vergleich** einschaltest (Vorperiode, Vorjahr oder Periode im Jahr).

In einer Tageszeile stand: **Aktuell 0 · Vorperiode 12 · Δ ▼ 11 (−97,6 %)**. Zwölf minus null ist aber nicht elf. Ein paar Zeilen tiefer standen zweimal **0** nebeneinander — und dazwischen ein **▼ 0 (−73,3 %)**.

Beides kam daher, dass die zwei Wert-Spalten gerundet anzeigen, die Δ-Spalte aber mit den ungerundeten Werten dahinter weiterrechnete. Die Δ-Spalte rechnet jetzt mit genau den Zahlen, die daneben stehen — sie erklärt, was du siehst.

> **Was das für sehr kleine Werte heißt:** Ein Unterschied, den die Spalte gar nicht anzeigen kann, gilt jetzt als kein Unterschied — dort steht „=" statt einer Prozentzahl, für die es keine sichtbare Grundlage gibt. Brauchst du die Feinheit, hilft der **CSV-Export**: Er enthält unverändert die vollen Werte.

### „0 kWh" steht nur noch da, wo wirklich gemessen wurde

**Betrifft dich das?** Wenn für einzelne Zeiträume nur ein Teil deiner Zähler Daten hat — typisch nach einem Import aus der Home-Assistant-Historie, in der ein Sensor weiter zurückreicht als die anderen.

In einer Tageszeile für den Januar stand: **PV „—" · Einspeisung 106 kWh · Netzbezug 0 · Gesamtverbrauch 0**. Die Einspeisung war echt gemessen, für PV und Netzbezug gab es in diesen Monaten überhaupt keinen Zähler — die Null war also die einzige Zahl der Zeile, hinter der nichts stand. Die PV-Spalte sagte das schon richtig; der Netzbezug konnte es bisher gar nicht sagen.

Jetzt sagen es alle: Einspeisung, Netzbezug, Gesamtverbrauch und Direktverbrauch stehen auf **„—"**, wenn an dem Tag nichts erfasst wurde.

> **Eine gemessene Null bleibt eine Null.** Wenn dein Haus einen Tag lang nichts aus dem Netz zieht, siehst du weiterhin eine 0 — das ist eine Aussage über deine Anlage und keine Lücke. Maßgeblich ist, ob ein Wert erfasst ist, nicht ob er größer als null ist.

> **Und das Geld folgt der Menge.** Wo der Netzbezug fehlt, stehen **Netzbezug-Kosten**, **Eigenverbrauchs-Ersparnis**, **Netto-Ertrag** und **Netto-Bilanz** dieses Tages ebenfalls auf „—" statt auf „0,00 €". Der **Einspeise-Erlös** beruht auf einer gemessenen Menge und bleibt stehen. In der Monatsgrafik zeigen solche Tage eine Lücke statt eines Balkens auf Null.

---

## v4.0.15 — Kein stummes Nichts (August 2026)

> Drei Anzeigen zeigten etwas, ohne etwas zu sagen: lauter Nullen bei einem neuen Gerät, eine Grafik, die man nicht entschlüsseln konnte, und ein Hinweis, der eine Handlung forderte, die gar nicht wirken konnte. Dazu zwei Zahlen, die an der falschen Bezugsgröße hingen.

### Ein neues Gerät sagt jetzt, warum unter „Komponenten" noch nichts steht

**Betrifft dich das?** Wenn du eine **Komponente neu eingetragen** hast und im Reiter *Komponenten* nur Nullen siehst.

Bisher war das ein stummer Zustand: Vollzyklen 0, Wirkungsgrad 0 %, Ersparnis 0 € — ohne jeden Hinweis. Ob das Gerät nur noch keine Historie hat oder ob bei der Einrichtung etwas schiefgegangen ist, war von außen nicht zu unterscheiden.

Über den Blöcken steht jetzt der Grund. Der häufigste ist dieser: Der Reiter *Komponenten* ist die **Lebenslauf-Sicht** eines Geräts — er rechnet Dinge wie Zyklen, Wirtschaftlichkeit und Amortisation über **abgeschlossene** Monate. Solange dein Gerät jünger ist als der erste Monatsabschluss, gibt es dort nichts zu rechnen.

> **Wo du dein Gerät trotzdem schon siehst:** in *Cockpit → Tag* und *Cockpit → Monat*. Diese Sichten rechnen aus den laufenden Sensorwerten und brauchen keinen Monatsabschluss. Der Knopf im Hinweis führt genau dorthin — **nicht** zum Monatsabschluss, denn es gibt noch keinen Monat, den du abschließen könntest.

Liegen dagegen bereits abgeschlossene Monate vor, für die nichts erfasst wurde, verweist derselbe Hinweis auf den **Monatsabschluss**. Stillgelegte und auf inaktiv gesetzte Geräte bekommen ihre eigene Erklärung.

An deinen **Zahlen ändert sich nichts** — die Sicht sagt nur, was sie vorher verschwiegen hat.

### „Hätte mehr Kapazität geholfen?" ist jetzt lesbar — und zeigt zwei Dinge mehr

**Betrifft dich das?** Wenn du einen **Speicher** hast und dir im Komponenten-Hub die Frage nach mehr Kapazität ansiehst.

Die farbige Tabelle Monat × Ladestand aus dem letzten Update war schwer zu entschlüsseln. Der Grund war kein Geschmack: Die Helligkeit **aller** Zellen richtete sich nach dem größten Wert im ganzen Bild. Ein einziger Extremmonat — im November steht der Speicher hunderte Stunden fast leer — bestimmte damit die Skala für alles andere, und benachbarte Monate wurden ununterscheidbar grau.

Jetzt steht dort **ein Balken je Monat**. Er zeigt, wo dein Ladestand in **acht von zehn Stunden** lag; die Linie darin ist der typische Wert. Die kurzen Striche oben und unten sind die **Anschläge**: wie oft der Speicher voll (≥ 95 %) und wie oft er leer (≤ 5 %) war.

> **So liest du die Grafik:** Erst wenn im selben Monat **beide** Striche breit sind, ist mehr Kapazität eine ernsthafte Überlegung. Oben angeschlagen heißt „Überschuss ging ins Netz", unten angeschlagen „die Nacht musstest du zukaufen". Nur eines von beidem reicht nicht.

Zwei Spuren sind neu:

- **Durchsatz je Monat** in Vollzyklen. Ohne sie sieht ein Speicher, der dreimal am Tag durchfährt, aus wie einer, der stillsteht — der Ladestand zeigt Zustände, keine Umsätze. Werte über 100 % der Kapazität sind normal und jetzt auch sichtbar.
- **Ladung aus dem Netz**, sofern es sie gab. Netzladung füllt den Speicher **ohne Sonne**; in solchen Monaten sagt der Ladestand weniger über die Frage nach mehr Kapazität aus. Der Anteil ist eine Obergrenze — innerhalb einer Stunde trennt kein Zähler, was ins Haus und was in den Akku ging.

**Warum keine Ampelfarben?** Das war der naheliegende Wunsch, und er wird bewusst nicht erfüllt: Ein voller Speicher ist nicht „gut" und ein leerer nicht „schlecht". Grün für „immer voll" würde ausgerechnet den Zustand belohnen, in dem du Überschuss verschenkst.

An den **Zahlen ändert sich nichts** — der Durchsatz ist derselbe Vollzyklen-Wert, den auch Cockpit, HA-Sensor und Jahresbericht nennen.

### Das Balkonkraftwerk zählt jetzt auch im laufenden Monat zur PV-Erzeugung

**Betrifft dich das?** Wenn du neben deinen PV-Modulen ein **Balkonkraftwerk** erfasst hast und dir *Cockpit → Monat* für den **laufenden** Monat ansiehst.

Die große Kennzahl „PV-Erzeugung" und die Zeile in der Energie-Bilanz zählten dort nur deine **Module** — das Balkonkraftwerk fehlte. Unten im Block „Kategorien" stand es trotzdem korrekt mit seiner eigenen Menge. Bei dem Melder, der es gefunden hat, waren das 679 kWh oben gegen 679 + 45 kWh unten.

Weil die PV-Erzeugung zu klein war, stimmten im laufenden Monat auch **Autarkie und Eigenverbrauchsquote** nicht ganz.

> **Warum das so schwer zu bemerken war:** eedc holt die Zahlen eines **laufenden** Monats aus deinen Sensoren, die eines **abgeschlossenen** aus den gespeicherten Werten — und nur der erste Weg ließ das Balkonkraftwerk aus. Derselbe Monat zeigte also vor und nach dem Monatsabschluss zwei verschiedene Zahlen. Beide Wege rechnen jetzt gleich.

**Was sich nicht ändert:** Abgeschlossene Monate waren nie betroffen, ebenso wenig Anlagen ohne Balkonkraftwerk. In der Wirtschaftlichkeit behält das Balkonkraftwerk seine **eigene Zeile** — es wird nicht doppelt gezählt. Und wer einen Gesamt-Erzeugungssensor für die ganze Anlage zugeordnet hat, war nie betroffen: Der misst beides ohnehin schon, und eedc addiert dann nichts hinzu.

### Ein E-Auto von 2017 verlangt keine Stromzähler-Werte ab 2017

**Betrifft dich das?** Wenn du eine Komponente eingetragen hast, die **älter ist als deine PV-Anlage** — ein Auto, eine Wallbox, eine Heizung.

eedc hat den Zeitraum, für den es Monatsdaten erwartet, bisher am **ältesten Gerät** festgemacht. Wer sein E-Auto korrekt mit dem Anschaffungsdatum 2017 eingetragen hatte, bekam deshalb Einspeisung und Netzbezug ab 2017 abverlangt — für Jahre, in denen es die Anlage noch gar nicht gab. Der Sprung „Nächster offener Monat" landete entsprechend weit in der Vergangenheit.

Maßgeblich ist jetzt das **Installationsdatum deiner Anlage**. Ist es nicht gepflegt, gilt das älteste Anschaffungsdatum deiner **Erzeuger** (PV-Module, Balkonkraftwerk); erst danach die erste vorhandene Datenzeile. Andere Komponenten ziehen den Bereich nicht mehr zurück.

> **Wichtig, falls du dir bisher anders beholfen hast:** Manche haben ihr Fahrzeug auf ein späteres Datum umdatiert, damit die Forderung verschwindet. Das ist jetzt nicht mehr nötig — und du kannst das echte Anschaffungsdatum wieder eintragen. **Datiere Komponenten nie um, nur damit eine Anzeige ruhig wird:** Das Anschaffungsdatum entscheidet, ab wann ein Gerät in Wirtschaftlichkeit und Amortisation mitrechnet.

Neu ist außerdem eine Prüfung im Daten-Checker: Ist ein **Erzeuger** älter als das Installationsdatum der Anlage, wird das gemeldet — dann wurde Strom erzeugt, bevor die Anlage laut Stammdaten existierte, und eines der beiden Daten stimmt nicht. Bei allen anderen Komponenten erscheint bewusst **keine** Meldung, weil ein früheres Datum dort der Normalfall ist.

### „Bitte jeden Monat öffnen und speichern" — wenn das nichts ändern kann, sagt eedc jetzt warum

**Betrifft dich das?** Wenn du Monatsdaten aus der Zeit **vor** dem Anschaffungsdatum deiner Komponenten gepflegt hast.

Der Hinweis „Legacy-Daten gefunden" forderte bisher ausnahmslos dazu auf, jeden betroffenen Monat einmal zu öffnen und zu speichern. Bei einer Bestandsanlage, deren Komponenten mit einem späteren Anschaffungsdatum eingetragen sind, konnte das nie wirken: eedc ordnet einen PV-Gesamtwert nur Modulen zu, die es in dem Monat auch schon gab — sonst würde eine spätere Erweiterung rückwirkend Strom erzeugen. Es gibt dann schlicht kein Gerät, das den Wert übernehmen könnte, und die Meldung blieb nach jedem Speichern stehen.

Jetzt prüft der Hinweis das vorher und nennt in diesem Fall den **Grund** statt einer Handlung, samt Weg zu den Komponenten. Sobald das Anschaffungsdatum auf den tatsächlichen Zeitpunkt zurückgezogen ist, lösen sich die Monate von selbst auf — die Zuordnung wird bei jedem Aufruf gerechnet, nicht einmalig gespeichert.

> Für den echten Migrationsfall bleibt alles wie es war: Steht ein passendes Gerät bereit, ist „öffnen und speichern" weiterhin der richtige Weg.

### Beim Öffnen von *Cockpit → Live* springt nichts mehr

**Betrifft dich das?** Wenn du dir den **Börsenpreis** anzeigen lässt und *Cockpit → Live* öffnest — besonders in Edge und Chrome.

Für etwa eine Sekunde stand der Börsenpreis-Verlauf ganz oben und allein auf der Seite, dann erschien der Energiefluss darüber und schob ihn weit nach unten. Es sah aus, als würde der Block überschrieben.

Überschrieben wurde nichts. Die Börsenpreise sind **öffentliche Marktdaten** und brauchen keinen Sensor-Abruf — sie waren deshalb schneller da als deine Live-Werte und standen kurz allein neben einem kleinen Ladebalken. Sobald der Rest ankam, rutschte der Block um mehrere hundert Pixel nach unten. Er wartet jetzt, bis feststeht, was auf der Seite angezeigt wird.

> **Was sich nicht ändert:** Der Börsenpreis-Block bleibt auch dann sichtbar, wenn du **noch keine** Leistungssensoren zugeordnet hast. Er funktioniert ohne jede Einrichtung, und das soll so bleiben.

*(Gemeldet von rapahl.)*

### In den Import-Vorschauen stehen die Zahlen wieder deutsch

**Betrifft dich das?** Wenn du Daten aus der **Cloud**, aus einer **eigenen Datei** oder aus einem **Portal** importierst.

In der Monatsübersicht vor dem Import stand „1234.5" statt „1.234,5" — Punkt statt Komma, kein Tausenderpunkt. Betroffen waren PV-Erzeugung, Einspeisung, Netzbezug und beide Speicher-Größen in allen drei Import-Assistenten, dazu die Prozentangaben bei der Verteilung auf mehrere Komponenten. Im Daten-Checker nannte außerdem eine Fehlermeldung das Datum roh („Reparatur für 2026-08-13 fehlgeschlagen").

Die **importierten Werte waren immer richtig** — es ging allein um die Anzeige der Vorschau.

---

## v4.0.14 — Gemessen statt geschätzt, gesagt statt geschwiegen (August 2026)

### Der Statistik-Import sagt jetzt, wenn ein Monat unvollständig bleibt

**Betrifft dich das?** Wenn du Monate aus der Home-Assistant-Langzeitstatistik importierst und keine Zähler-Sensoren für Einspeisung und Netzbezug zugeordnet hast — oder die Basis-Felder in der Vorschau abwählst.

Ein Monat besteht in eedc aus zwei Teilen: der Zählerzeile deiner Anlage und den Messwerten je Komponente. Fehlt die Zählerzeile, taucht der Monat in keiner Monatsliste auf und fehlt in Autarkie und Community-Vergleich — auch wenn die Gerätewerte längst da sind.

Bisher passierte in dieser Lage zweierlei, je nachdem wie du importiert hast: Entweder schrieb eedc eine Zeile mit **0 kWh Einspeisung und 0 kWh Netzbezug** — eine Messung, die es nie gab, und die der Daten-Checker dann zu Recht bemängelte. Oder es entstand gar keine Zeile, und der Import sagte nichts dazu.

Jetzt gilt beides nicht mehr: eedc erfindet keine Nullen, und nach dem Import nennt es dir die Monate, die noch eine Zählerzeile brauchen — mit dem Weg dorthin. Im Daten-Checker findest du sie unter „Messwerte ohne Monatszeile", von dort führt ein Link direkt ins Monatsformular.

> **Ein Zähler, der wirklich 0 meldet, ist etwas anderes** — etwa keine Einspeisung im Dezember. Der Monat wird weiterhin geschrieben.

→ [Handbuch → Einstellungen §6.4 Statistik-Import](HANDBUCH_EINSTELLUNGEN.md#64-statistik-import)

### Wenn du eine Datenquelle änderst, sagt eedc dir jetzt, was mit den alten Werten ist

**Betrifft dich das?** Wenn du einem Feld einen anderen Sensor zuordnest, ein Vorzeichen umkehrst oder eine Komponente ergänzt — also immer dann, wenn du in **Einstellungen → Datenquellen** etwas änderst.

Eine neue Zuordnung gilt **ab diesem Moment**. Deine bereits gespeicherten Tages- und Stundenwerte bleiben, wie sie berechnet wurden — sie tragen die Zuordnung von damals. Das war immer so; gesagt hat es dir bisher niemand. Wer einen zweiten Wechselrichter samt Modulen ergänzt hat, fand ihn in der Live-Ansicht sofort wieder — in der Historie aber nicht, und ohne Erklärung.

Jetzt erscheint oben auf der Fläche ein Hinweis: welche Felder betroffen sind, ab wann die Werte neu sind, und ein Knopf direkt zur Reparatur-Werkbank, falls du zurückliegende Tage mit der neuen Zuordnung neu rechnen lassen willst (in Blöcken von bis zu 31 Tagen). Deine **Monatsdaten bleiben dabei unberührt**.

Der Hinweis blockiert nichts und bleibt stehen, bis du ihn mit **„Verstanden"** wegklickst — auch über einen Neustart hinweg, denn die Frage stellt sich meist erst ein paar Tage später.

> **Von allein passiert nichts.** eedc rechnet die Vergangenheit nicht selbsttätig neu — das kann bei langer Historie Stunden dauern und ist selten gewollt. Und für Monate, die du aus einer Hersteller-Cloud importiert hast, bringt ein neuer Lauf ohnehin nichts: Für die Zeit gibt es keine Sensordaten, und die Monatswerte genügen.

→ [Handbuch → Einstellungen §7.7 Eine geänderte Zuordnung gilt ab jetzt](HANDBUCH_EINSTELLUNGEN.md#77-eine-geänderte-zuordnung-gilt-ab-jetzt--nicht-rückwirkend)

### „Überschreiben" heißt jetzt überschreiben

**Betrifft dich das?** Wenn du Werte schon einmal von Hand korrigiert und denselben Monat später neu importiert hast.

Bisher hat eedc in dieser Lage etwas anderes getan, als du angekreuzt hattest. Der Haken **Bestehende Monate überschreiben** ließ deine Handarbeit stehen und meldete nach dem Import „6 Felder durch manuell gepflegte Werte geschützt". Gemeint war es gut — praktisch hieß es: Ein Monat, den du einmal korrigiert hast, ließ sich nie wieder importieren.

Der Haken wirkt jetzt. **Und er sagt dir vorher, was er kostet:** Sobald du ihn setzt, zeigt der Assistent, wie viele von Hand gepflegte Werte in welchen Monaten ersetzt würden — mit Beispielen. Nimmst du ihn wieder heraus, bleibt alles stehen und der Import ergänzt nur, was fehlt.

> **Was sich nicht ändert:** Was im Hintergrund schreibt — Sensor-Abrufe, die nächtliche Aggregation —, überschreibt deine Eingaben weiterhin nicht. Diese Regel war von Anfang an dafür da, dass deine Korrekturen ankommen, und daran ändert sich nichts. Es zählt nur dein eigener, ausdrücklicher Klick jetzt als das, was er ist.

### Der Hinweis auf „Messwerte ohne Monatszeile" sagt jetzt, was zu tun ist

**Betrifft dich das?** Wenn der Daten-Checker dir meldet, dass für einen Monat Messwerte einzelner Komponenten vorliegen, aber keine Zählerzeile.

Bisher behauptete diese Meldung eine Ursache: „Der Monat wurde gelöscht." Das trifft nur einen von mehreren Fällen — derselbe Zustand entsteht auch beim Statistik-Import ohne Zähler-Sensoren, und im Nachhinein lässt sich das nicht unterscheiden. Wer den Monat nie gelöscht hatte, suchte den Fehler bei sich.

Die Meldung beschreibt jetzt den Zustand, statt seine Ursache zu raten, und stellt das **Nachtragen** vor das Entfernen — in den allermeisten Fällen willst du die Zählerwerte ergänzen, nicht deine Messwerte löschen. Der Link führt dich direkt in das Formular **dieses** Monats, statt in eine Liste, in der du ihn erst suchen musst.

→ [Handbuch → Daten-Checker](HANDBUCH_DATEN_CHECKER.md)

### Einen Monat löschen heißt: den ganzen Monat

**Betrifft dich das?** Wenn du einen Monat löschst, um ihn neu zu erfassen oder zu importieren.

Bisher entfernte „Monat löschen" nur die Zählerwerte; die Messwerte der einzelnen Komponenten blieben stehen. Das war als Vorsicht gedacht — gemessene Gerätewerte sind meist mühsamer zu beschaffen. Das Ergebnis war aber ein Monat, der in keiner Liste mehr auftauchte und trotzdem jeden neuen Import abwies: unsichtbar und wirksam zugleich.

Gelöscht wird jetzt immer der ganze Monat. Der Dialog nennt vorher, welche Komponenten betroffen sind, damit du weißt, was verschwindet.

### Zwei Wechselrichter, ein Zähler: der Monatsabschluss entsteht wieder

**Betrifft dich das?** Wenn du mehr als einen Wechselrichter hast und ihre Daten aus der Hersteller-Cloud holst — bei Solarman ist jeder Wechselrichter eine eigene „Station".

Seit eedc den Import je Station kennt, landeten Erträge und Speicherwerte richtig am jeweiligen Gerät. **Einspeisung und Netzbezug fielen dabei aber unter den Tisch.** Das Ergebnis war verwirrend: Der Import meldete Erfolg, die Zahlen standen im Cockpit — in der Monatsliste blieb der Monat leer, und ein erneuter Import änderte daran nichts. Der Daten-Checker meldete den Monat als fehlend und bot obendrein an, die vorhandenen Messwerte zu löschen.

Der Denkfehler lag bei uns: Wir hatten den Zählerwert einer Station für „die halbe Wahrheit" gehalten. **Ein Wechselrichter misst Einspeisung und Netzbezug aber gar nicht** — er liest sie vom Smartmeter am Hausanschluss. Alle deine Geräte melden deshalb **denselben** Wert.

eedc übernimmt ihn jetzt einmal in den Monat, sowohl beim Import als auch beim Cloud-Abruf im Monatsabschluss. Dabei gilt:

- **Nichts wird addiert.** Die zweite Station bestätigt den Wert, sie verdoppelt ihn nicht.
- **Ein Gerät ohne Smartmeter überschreibt nichts.** Meldet es 0, bleibt der echte Wert stehen.
- **Verschiedene Zählerstände werden gemeldet.** Weichen zwei Geräte voneinander ab, sagt eedc es dir, statt still eines auszuwählen.

Deine Erzeugung und dein Speicherumsatz bleiben unverändert gerätebezogen — dort ist der Wert einer einzelnen Station tatsächlich nur ein Teil des Ganzen.

> **Was du tun musst:** einmal neu importieren. Die Monate, denen bisher die Zählerzeile fehlt, bekommen sie dabei.

*(Gemeldet von OliS2811.)*

### „Hätte mir ein größerer Speicher etwas gebracht?" — jetzt mit einer ehrlichen Zahl

**Betrifft dich das?** Wenn du einen Speicher hast und schon einmal überlegt hast, ihn zu erweitern.

Im Komponenten-Hub deines Speichers steht unter *Wirtschaftlichkeit* eine neue Auswertung. Sie rechnet aus deinen eigenen Stundenwerten aus, wie viel ein größerer Speicher zusätzlich durchgesetzt hätte.

**Die Zahl ist bewusst kleiner als die naheliegende** — und das ist der Punkt. Naheliegend wäre: „zähle, wie viel Strom ins Netz ging, während der Speicher voll war". An einer echten Anlage kommen so für zwölf Junitage **471 kWh** heraus. Nur: Der Speicher dieser Anlage fiel in keiner dieser Nächte unter 31 %. Ein größerer hätte morgens einfach mehr Restladung gehabt und sie **nie abgegeben** — der tatsächliche Nutzen war **null**.

eedc zählt deshalb nur, was auch wieder verbraucht worden wäre: Überschuss bei vollem Speicher **und** eine Nacht, in der er tatsächlich leer lief. Die naheliegende Summe steht als „Obergrenze" daneben, damit du beide Zahlen siehst.

Dazu:

- **Nächte mit leerem Speicher** — die eigentliche Begrenzung. Läuft dein Speicher nie leer, bringt mehr Kapazität nichts, egal wie viel Sonne du einspeist.
- **Heatmap Monat × Ladestand** — eine dunkle Zeile ganz oben heißt „lief oft voll", eine dunkle ganz unten „lief oft leer". Interessant wird es erst, wenn beides im selben Monat auftritt.

  > ⚠ **Nachträglich richtiggestellt (August 2026):** Diese Heatmap gibt es nicht mehr. Sie war schwer zu lesen, weil die Helligkeit **aller** Zellen gemeinsam über alle Monate normiert wurde — ein einzelner Extremmonat drückte alles übrige in einen schmalen Graubereich. An ihre Stelle ist **ein Spannen-Balken je Monat** getreten, mit eigener Skala je Monat und Anschlägen für „voll" und „leer". Die Aussage ist dieselbe geblieben, nur lesbar.

> Bei mehreren Speichern erfasst eedc den Ladestand für die Anlage als Ganzes — die Auswertung gilt dann für alle zusammen, nicht je Gerät. Das steht auch so in der Sicht.

### „Und wie viel größer?" — der Schieberegler dazu

**Betrifft dich das?** Wenn du mit dem Gedanken spielst, deinen Speicher zu erweitern.

Die Auswertung oben sagt dir, *ob* mehr Kapazität etwas gebracht hätte. Der neue Block **„Größerer Speicher?"** im selben Komponenten-Hub sagt dir, **wie viel** — und was es kostet.

Du ziehst einen Regler zwischen **50 % und 200 %** deiner heutigen Kapazität. eedc lässt daraufhin deine echten Stundenwerte noch einmal durchlaufen: dieselbe Sonne, derselbe Verbrauch, nur ein anders großer Speicher. Du siehst den Netto-Nutzen pro Jahr, wie viel weniger du aus dem Netz gebraucht hättest, und wie lange die Mehrkosten brauchen, bis sie wieder hereinkommen. Dazu eine Kurve über alle Größen — flacht sie nach rechts ab, ist dein Speicher bereits groß genug.

**Die Zahl ist ehrlich klein, und dafür gibt es zwei Gründe:**

- **Ein größerer Speicher spart nicht nur Netzbezug, er speist auch weniger ein.** Die entgangene Vergütung wird abgezogen. An einer echten Anlage macht das den Unterschied zwischen 67 € und 49 € im Jahr.
- **Gerechnet wird mit der Kapazität, die dein Speicher im Alltag wirklich bewegt**, nicht mit der auf dem Typenschild. eedc leitet sie aus dem Verlauf deines Ladestands ab. ⚠ Das heißt **nicht**, dass dein Speicher kleiner ist als angegeben — Reserven, Ladestrategie und Standby gehören einfach dazu. Mit der Zahl vom Typenschild fiele die Rechnung deutlich zu optimistisch aus.

Für die Beispielanlage lautet die Antwort übrigens **„lohnt nicht"**: 50 % mehr Kapazität hätten 49 € im Jahr gebracht, bei rund 2.100 € Anschaffung. Der Block sagt das auch genau so.

> **Was die Simulation nicht kann:** Sie kennt nur das Wetter, das war, und dein Verbrauchsverhalten — und das ist bereits auf deinen jetzigen Speicher eingespielt. Sie ist keine Vorhersage. Dieser Hinweis steht immer neben der Zahl und lässt sich nicht getrennt wegräumen. Liegen weniger als etwa 180 Tage vor, sagt eedc auch das.

### Wie groß ist dein Speicher wirklich?

**Betrifft dich das?** Wenn du einen Speicher mit Ladestands-Sensor hast.

Im selben Block steht jetzt eine Zeile mehr: neben der Kapazität, die du gepflegt hast, die Zahl, die eedc aus deinem **gemessenen Ladestands-Verlauf** ableitet — „im Alltag bewegt". Dazu der Bereich, in dem dein Speicher tatsächlich lebt, und an wie vielen Tagen er voll bzw. leer wurde.

⚠ **Deine gepflegte Zahl bleibt maßgeblich und wird nicht überschrieben.** Sie ist eine Absicht: Wer seinen Speicher bewusst nur bis 80 % lädt, hat das so gewollt, und eine „Korrektur" nach unten wäre falsch. eedc **erklärt** den Unterschied deshalb, statt ihn zu beheben — und unterscheidet dabei zwei Fälle, die vorher nicht auseinanderzuhalten waren:

- **Dein Speicher wird regelmäßig voll, es geht trotzdem weniger durch** ⇒ das sind **Ladeverluste**. Gegen Ende der Ladung nimmt ein Speicher viel Energie auf, die den Ladestand kaum noch bewegt. Deine gepflegte Zahl ist dann richtig, die kleinere beschreibt den Durchsatz.
- **Dein Speicher wird nie voll** ⇒ dann ist die kleinere Zahl deine eigene Ladestrategie. Falls das nicht gewollt ist, lohnt ein Blick auf die gepflegte nutzbare Kapazität in den Einstellungen.

### Mehrere Speicher: eedc kannte bisher nur den Ladestand von einem

**Betrifft dich das?** Wenn du **zwei oder mehr** Speicher hast, jeden mit eigenem Ladestands-Sensor. Bei einem Speicher ändert sich nichts.

Der gespeicherte Ladestand deiner Anlage war der **eines** deiner Geräte — welches, entschied die Reihenfolge, in der du die Sensoren zugeordnet hast. Angezeigt wurde er trotzdem als Wert der ganzen Anlage. Betroffen waren die **Vollzyklen** deiner Tage, die Ladestands-Hübe und die beiden Speicher-Auswertungen im Komponenten-Hub — deine Erzeugung, dein Verbrauch und dein Netzbezug nicht.

eedc liest jetzt **jeden** zugeordneten Ladestands-Sensor und rechnet den Wert deiner Anlage **nach Kapazität gewichtet**: Ein 15-kWh-Speicher auf 20 % und ein 5-kWh-Speicher auf 100 % sind zusammen **40 %** — der naheliegende Mittelwert hätte 60 % behauptet und damit anderthalb Mal so viel Energie, wie tatsächlich bei dir steht. Die Ladestände der einzelnen Geräte siehst du zusätzlich im Block „Größerer Speicher?".

> **Deine bisherigen Tage rechnet eedc nicht von selbst neu.** Der Daten-Checker zeigt dir, welche Zeiträume betroffen sind, und bietet „Zeitraum neu aggregieren" gleich daneben an.

### „Speicher voll um" kommt jetzt später — und stimmt

**Betrifft dich das?** Wenn du den Sensor `eedc_speicher_voll_um` nutzt oder die Kachel „Speicher voll" in der Tages-Vorschau ansiehst.

Die Schätzung rechnete den Ladeweg **verlustfrei**: Für 12 kWh im Speicher hielt sie 12 kWh Überschuss für ausreichend. Real sind es bei 95 % Wirkungsgrad rund 12,7 kWh, bei 85 % über 14 — die gemeldete Uhrzeit lag also **immer vor** der tatsächlichen, und je schlechter der Speicher, desto weiter davor.

Gerechnet wird jetzt mit dem Wirkungsgrad, den du beim Gerät gepflegt hast (bei mehreren Speichern mit dem niedrigsten). **Die Uhrzeit rückt dadurch nach hinten** — das ist die Korrektur. Wenn du eine Automation daran hängst, greift sie später als bisher, aber dann, wenn der Speicher wirklich voll ist.

### Der Börsenpreis-Sensor wechselt jetzt zur vollen Stunde

**Betrifft dich das?** Wenn du eedc-Sensoren per MQTT nach Home Assistant überträgst und damit etwas steuerst — besonders Laden oder Entladen nach dem Börsenpreis.

Der Börsenpreis gilt je Stunde. In Home Assistant kam der neue Wert aber erst einige Minuten nach dem Stundenwechsel an — mal acht, mal zwölf. Der Wert selbst war immer richtig, nur zu spät: Der Versand lief in festen Abständen ab dem Zeitpunkt, an dem eedc zuletzt gestartet wurde. Bei der Voreinstellung „alle 60 Minuten" bestimmte damit allein der letzte Neustart, wie weit er hinter der vollen Stunde herlief — nach jedem Update war der Versatz ein anderer.

Wer seine Automation an den Preis-Sensoren aufhängt, hat in dieser Zeit mit den Werten der **Vorstunde** gesteuert: im Mittel eine halbe Stunde, genau am Übergang, an dem sich die Entscheidung ändert. Betroffen waren alle per MQTT versandten Sensoren; auffallen konnte es nur beim Preis, weil nur er zur vollen Stunde springt.

Jetzt richtet sich der Versand nach der Uhr: bei 60 Minuten zur vollen Stunde, bei kürzeren Abständen im passenden Raster (`:00`, `:15`, `:30`, `:45`), bei ganzen Stundenschritten zur vollen Stunde. **Du musst nichts umstellen** — der Takt gilt nach dem nächsten Start des Add-ons.

> Ein krummes Intervall wie 90 Minuten behält seinen bisherigen Takt: Dort gibt es keinen Punkt auf der Uhr, der sich wiederholt, und eedc würde den Abstand still verändern, den du eingestellt hast.

*(Gemeldet von rapahl.)*

---

## v4.0.13 — Es zählt die Verbindung, nicht die Betriebsart (August 2026)

### Docker mit HA-Token: die Tageswerte kommen jetzt an

**Betrifft dich das?** Wenn du eedc als eigenen Docker-Container betreibst und Home Assistant über einen **langlebigen Zugriffstoken** angebunden hast (nicht als HA-Add-on, nicht über MQTT).

In *Cockpit → Tag* stand bei dir dauerhaft „—" mit der Quelle „Prognose", während die Live-Ansicht normal lief und ein von Hand nachgezogener Tag vollständig war. Das war kein Konfigurationsfehler: eedc kannte für den Tagesverlauf nur zwei Fälle — „HA-Add-on" oder „MQTT". Deine Konstellation ist die dritte, und sie landete beim MQTT-Weg, wo nichts ankam. Damit brach die Tagesaggregation ab, bevor sie deine Zählerstände überhaupt gelesen hat.

Jetzt entscheidet die **Zuordnung** darüber, woher die Werte kommen, nicht die Betriebsart: Wo HA-Sensoren zugeordnet und erreichbar sind, liest eedc aus Home Assistant. Wer MQTT nutzt, behält den MQTT-Weg — und wenn der HA-Weg einmal leer bleibt, springt MQTT weiterhin ein.

Dieselbe Ursache hat dir außerdem den **Speicher-Ladestand** (und damit die Vollzyklen), die **Tages-Spitzenwerte** und deinen eigenen **Strompreis-Sensor** vorenthalten — auch das läuft jetzt.

⚠ **Zurückliegende Tage füllen sich nicht von selbst.** Die holst du über den [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) mit „Zeitraum neu aggregieren" — bis zu 31 Tage je Lauf.

**Und weil dieselbe Weiche an sieben weiteren Stellen stand, sind die gleich mitgegangen.** Alle betreffen denselben Betrieb — eigener Container, HA per Token:

- **Solar Forecast ML und Solcast sind wählbar.** Unter *Einstellungen → Prognose* führte die Wahl bisher stillschweigend zurück auf die eedc-Prognose, mit dem Hinweis, das sei „nur im HA-Add-on verfügbar" — obwohl deine Prognose-Sensoren über dieselbe Verbindung lesbar sind. Auch das **Auswahlfeld selbst** war für SFML gesperrt; es fragt jetzt nach der Verbindung statt nach dem Add-on. Solcast erkennt eedc dabei ohne eigenen API-Schlüssel; der Statustext sagt jetzt dasselbe wie der Abruf daneben.
- **Die kWh-Werte für heute und gestern** in *Cockpit → Live* kommen wieder aus Home Assistant statt nur aus MQTT.
- **Dein Verbrauchsprofil** wird wieder aus der HA-Historie gebildet.
- **Die Langzeitstatistik erreicht den Monat:** *Cockpit → Monat* liest die gemessenen Werte, und der **Monatsabschluss schlägt sie dir wieder vor**, statt jedes Feld der Handeingabe zu überlassen.

⚠ **Zur Ehrlichkeit gehört:** Mit v4.0.10 hieß es an dieser Stelle, fünf Funktionen arbeiteten „jetzt auch mit einer Remote-Verbindung". Zutreffend war das damals nur für **eine** davon (die Prüfung auf vertauschte kW-/kWh-Sensoren). Bei den anderen war zwar die Verbindung darunter hergestellt, die Abfrage davor fragte aber weiterhin nach der Betriebsart — und kam nie bei ihr an. Das ist mit dieser Version erledigt.

### Statistik-Import im Container: die Historie lässt sich jetzt nachholen

**Betrifft dich das?** Wenn du eedc ohne Add-on betreibst und Home Assistant über einen Zugriffstoken verbunden hast.

*Einstellungen → Integration → **Statistik-Import*** holt vergangene Monate aus der Home-Assistant-Langzeitstatistik. Diese Kachel war bisher nur im Add-on nutzbar — obwohl der Zugriff darunter über deine ganz normale Verbindung läuft und im Handbuch auch so beschrieben ist. Laufende Monate kamen bei dir also an, deine **Vorgeschichte** konntest du nicht nachholen. Jetzt schon.

**Dazu sagen gesperrte Einstellungen jetzt, was ihnen fehlt.** eedc unterscheidet zwei Voraussetzungen, die vorher beide „HA-Integration" hießen: Was den Add-on-Unterbau braucht (Add-on-Protokolle, direkter HA-Import, die alte Sensor-Zuordnung), bleibt dem Add-on vorbehalten — was nur eine erreichbare Instanz braucht, steht dir offen. Auf einer gesperrten Kachel steht deshalb nicht mehr pauschal „nur mit aktiver Home-Assistant-Integration", sondern der tatsächliche Grund. Das erspart die Suche nach einem Fehler, den es nicht gibt.

### Ein ersetzter Speicher zählt nicht mehr doppelt

**Betrifft dich das?** Wenn du deinen Speicher getauscht oder erweitert und dabei die alte Komponente stillgelegt hast.

eedc führte die Kapazität deiner Anlage dann als **Summe aus altem und neuem Gerät** — an einem echten Bestand 46,2 statt 30,8 kWh. Betroffen waren *Cockpit → Monat*, der Jahresbericht und der anonyme Community-Vergleich. Gerade dort war es teuer: Deine Anlage stand in einer Größenklasse, die es nie gab.

Gezählt wird jetzt der Speicher, den du zum jeweiligen Zeitpunkt wirklich hattest. Wenn du deine Daten mit der Community teilst, kommt die Korrektur beim nächsten vollständigen Übertragen an.

### Gelöschte Monate lassen sich wieder importieren

**Betrifft dich das?** Wenn du einen Monat gelöscht und ihn danach neu importiert hast — und der Import durchlief, ohne etwas zu schreiben.

Ein Monat besteht bei eedc aus zwei Teilen: der **Zählerzeile** deiner Anlage und den **Messwerten je Komponente** daneben (PV je Modul, Speicher-Zyklen, Wallbox-Ladung). „Monat löschen" entfernte bisher nur die Zählerzeile. Der Monat war damit aus allen Listen verschwunden — die Gerätewerte standen aber weiter da und wiesen jeden erneuten Import ab, mit der Meldung „Felder wurden durch manuell gepflegte Werte geschützt". Wer den Monat vorher bewusst gelöscht hatte, konnte damit nichts anfangen.

Was sich ändert:

- Der **Lösch-Dialog sagt dir**, wie viele Komponenten-Messwerte an diesem Monat hängen, und du kannst sie mitlöschen. ⚠ **Ohne Haken bleiben sie erhalten** — das ist Absicht: Gemessene Werte sind meist mühsamer zu beschaffen als die Zählerzeile.
- Ist dir das früher schon passiert, **meldet der Daten-Checker** den Rest und entfernt ihn auf Knopfdruck. Einen anderen Weg gäbe es nicht, denn ohne Zählerzeile erscheint der Monat in keiner Liste.
- Der **Reset in der Reparatur-Werkbank** findet jetzt die Werte, die ein Import tatsächlich geschrieben hat. Bisher suchte er nach einer internen Bezeichnung, die kein Import vergibt — er fand also nie etwas, obwohl die Import-Meldung genau auf ihn verwies.

### Community: das Performance-Profil zeigt wieder den aktuellen Monat

**Betrifft dich das?** Wenn du deine Daten mit der Community teilst und dort das Radar-Diagramm „Performance-Profil" ansiehst.

Autarkie und Eigenverbrauch standen dort auf den Werten deines **allerersten** geteilten Monats. War das ein Wintermonat, zeigte das Radar knapp 5 %, während dein Cockpit für denselben Zeitraum 100 % meldete — verständlicherweise verwirrend. Dieselbe Verwechslung traf die Auszeichnungen „Autarkiemeister" und „Dauerbrenner".

Jetzt steht dort der jüngste Monat, den du geteilt hast. Die Ansichten *PV-Ertrag* und *Trends* waren nie betroffen.

### Kleinigkeit: die Prognose-Tabelle steht wieder gerade

In *Auswertungen → Prognose* standen die Zahlen der Spalte „PVGIS Prognose" und die Gesamt-Zeile nicht unter ihren Überschriften. Im großen Fenster lief die Tabelle dadurch sichtbar auseinander. Danke fürs Melden.

### „Wie viel billiger als der Schnitt?" — jetzt auch in Cent

**Betrifft dich das?** Wenn du einen dynamischen Stromtarif hast und mit den Börsenpreis-Sensoren Automationen baust.

eedc sagt dir bisher in **Prozent**, wie weit der aktuelle Börsenpreis vom Tagesmittel entfernt ist. Diese Zahl ist tückisch, sobald du sie auf deinen **echten** Preis überträgst: Du zahlst ja nicht den Börsenpreis, sondern Börsenpreis plus feste Bestandteile — Netzentgelt, Abgaben, Marge deines Anbieters. Dieser Aufschlag verschiebt den Stundenpreis und das Tagesmittel um denselben Betrag. Der **Abstand in Cent bleibt damit gleich, der Prozentwert nicht.**

An einem echten Tag: Die billigste Stunde lag **9,93 ct unter dem Tagesmittel** — auf der Börsenkurve genauso wie auf dem Endpreis. In Prozent sind das einmal −100 %, einmal −33 %. Eine Prozentzahl, die für beides dasselbe bedeutet, kann es nicht geben.

Deshalb gibt es jetzt den Sensor **„Börsenpreis-Abstand zum Ø (ct)"** (`sensor.eedc_preis_abstand_cent`). Damit lassen sich Regeln formulieren, die zu deinem Tarif passen: „lade den Akku, solange der Strom mindestens 5 ct unter dem Schnitt liegt", oder schlicht „unter dem Schnitt" (Wert kleiner 0). Im Attribut `rang_profil` des Rang-Sensors steht der Abstand zusätzlich **für jede Stunde des Tages** — du kannst deine eigene Grenze also über den ganzen Tag auswerten. In *Cockpit → Live* steht der Wert als vierte Kachel bei den Börsenpreisen.

**Dein bestehender Prozent-Sensor ändert sich nicht** — laufende Automationen bleiben, wie sie sind. Der neue Wert kommt daneben.

### Die fünf günstigsten Stunden stehen jetzt im Diagramm

**Betrifft dich das?** Wenn du den Börsenpreis-Block in *Cockpit → Live* nutzt.

Bisher zeigte die Kurve grün, welche Stunden unter deiner Günstig-Schwelle liegen — an einem billigen Tag können das auch zehn sein. Jetzt tragen die günstigsten Stunden zusätzlich die Ziffern **1 bis 5**, jeweils getrennt für Tag und Nacht. Es ist derselbe Rang, den der Sensor `eedc_preis_rang` in Home Assistant meldet.

**Die grüne Fläche bleibt, wie sie war.** Sie beantwortet eine andere Frage: „liegt diese Stunde unter der Schwelle?" — und diese Zahl wird in Automationen als Teiler gebraucht, sie darf deshalb nicht bei fünf abgeschnitten werden. Zwei Fragen, zwei Antworten, ein Diagramm.

### Eine Speicher-Kapazität in Wh fällt jetzt auf

**Betrifft dich das?** Wenn du ein Balkonkraftwerk mit Akku hast und den Speicher als eigene Komponente führst.

Das Balkonkraftwerk fragt die Kapazität seines Akkus in **Wh** ab — so steht sie auf dem Gerät und in der Hersteller-App (z. B. 5.376 Wh). Die Speicher-Komponente daneben fragt in **kWh**. Wer den Zahlenwert einfach überträgt, hat einen Speicher, der tausendmal größer ist als in Wirklichkeit — und merkt es nicht: Vollzyklen, Auslastung und Wirtschaftlichkeit rechnen dann gegen eine Kapazität, die es nicht gibt.

Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#433-speicher) meldet das jetzt und nennt die Zahl, die richtig wäre. Er meckert dabei **keine großen Speicher an**: Gemeldet wird nur der Widerspruch, dass zwei Felder desselben Geräts denselben Zahlenwert in zwei verschiedenen Einheiten tragen.

---

## v4.0.12 — Nutzerwünsche und notwendige Korrekturen (August 2026)

### Der Speicher-Wirkungsgrad steht jetzt da, wo bisher „—" stand

**Betrifft dich das?** Alle mit einem Speicher — besonders, wenn dir leere Monate oder ein Wert über 100 % aufgefallen sind.

Der Wirkungsgrad eines Monats ist nicht einfach „Entladung ÷ Ladung". Was am Monatsende im Akku steht, wird erst im nächsten Monat entladen — über die Monatsgrenze verrutscht also Energie. Ein Monat kann dadurch scheinbar über 100 % kommen, ein anderer zu niedrig aussehen.

eedc hat das erkannt, aber die falsche Konsequenz gezogen: Bei größeren Sprüngen des Ladestands erschien **„—"**, sonst der ungenaue Rohwert. **Ausgerechnet wurde es nie**, obwohl eedc den Ladestand kennt und herausrechnen kann.

Das ist jetzt anders — an unserer Demo-Anlage nachgerechnet:

- Der November 2025 zeigte „—". Richtig sind **81,6 %**.
- Der Oktober zeigte 83,1 %. Richtig sind **82,4 %**.
- Über 27 Monate steht jetzt in **jedem** eine Zahl.

**Was du siehst:** Unter der Kachel steht künftig, worauf der Wert beruht. „Ladestand am Rand herausgerechnet" ist der Normalfall. Zeichnet deine Anlage keinen Ladestand auf, steht der einfache Wert da — aber ehrlich beschriftet mit **„ohne Ladestand gerechnet — ungenau"**. Und wo wirklich keine sinnvolle Zahl möglich ist, steht der Grund dabei statt nur ein Strich.

In *Cockpit → Jahr* verschwindet die Warnung ganz: Über ein volles Jahr gleicht sich der Übertrag aus. Bisher stand sie dort sogar **neben einer Zahl**, sobald ein einziger Monat betroffen war.

**Neu im Daten-Checker:** Gibt dein Speicher über die gesamte Historie mehr ab, als er aufgenommen hat, sagt eedc das jetzt — das kann physikalisch nicht sein und deutet auf einen Erfassungsfehler. **Der häufigste:** Ins Feld **„Ladung" gehört die Gesamtladung inklusive Netz.** Die Netzladung ist ein *Teil* davon, kein zweiter Posten daneben. Passend dazu heißt die Zeile in der Monatsansicht jetzt **„davon aus dem Netz"** — vorher standen dort zwei Zeilen, die man versehentlich addieren konnte.

*(Gefunden dank rapahl, der es zum zweiten Mal gemeldet hat. Beim ersten Mal wurde die Lösung gebaut — sie erreichte die Ansicht nur nie.)*

### Der Community-Vergleich zeigte 128,6 % Wirkungsgrad — das ging nicht mit rechten Dingen zu

**Betrifft dich das?** Alle, die *Community → Komponenten* nutzen.

Ein Speicher kann nicht mehr abgeben, als er aufgenommen hat. Der Wert war unser Fehler, nicht der einer Anlage: eedc überträgt **gar keinen Wirkungsgrad** an den Community-Server, sondern nur die reinen kWh — der Prozentwert entstand erst dort, und zwar ohne jede Prüfung.

Schlimmer: Er lief über **alles je Eingereichte**, während die Zyklen direkt daneben auf zwölf Monate gerechnet waren und mindestens ein halbes Jahr Daten verlangten. Zwei verschiedene Zeiträume in einer Tabellenzeile — und ein einziger fehlerhafter Datensatz reichte, um das Klassenmittel um fast 40 Prozentpunkte zu verschieben.

Jetzt gilt für den Wirkungsgrad dasselbe wie für die Zyklen daneben: gleicher Zeitraum, gleiche Mindest-Laufzeit. Unmögliche Werte fließen nicht mehr ein — sie werden **übersprungen, nicht gestutzt**, denn ein auf 100 % gekappter Wert sähe aus wie ein perfekter Speicher. Und statt des Durchschnitts steht der **Median**, den ein einzelner Ausreißer nicht mehr kippt.

**Außerdem:** Es gibt jetzt eine Klasse **bis 5 kWh** — kleine Speicher fehlten in dieser Auswertung bisher komplett, weshalb auch die Zahl der verglichenen Anlagen zu niedrig war. Und wenn dein Speicher größer als 15 kWh ist, wird deine Zeile endlich als **„(Du)"** markiert.

### Jede Komponente sagt jetzt, wie weit sie ist

**Betrifft dich das?** Alle, die *Auswertungen → ROI* benutzen.

Die Tabelle dort nannte je Komponente zwei Zahlen, und beide waren Rechnungen über die Zukunft: „so viel Prozent pro Jahr" und „so viele Jahre bis zur Amortisation". Was fehlte, war die einfachste Frage: **wie viel ist von dieser Anschaffung eigentlich schon zurückgekommen?**

Genau das steht jetzt in der neuen Spalte **„Fortschritt"** — die tatsächlich erzielten Erträge gegen den Betrag, den du für diese Komponente eingesetzt hast. Diese Zahl unterstellt nichts über die Zukunft; sie kann deshalb auch nicht zu optimistisch sein. Beide Sichten stehen bewusst nebeneinander: die Dauer sagt dir, wohin es geht, der Fortschritt sagt dir, wo du bist.

Zwei Dinge, die dir auffallen könnten:

- **Manche Zeilen zeigen „—".** Das heißt nicht „null Euro", sondern „lässt sich dieser Komponente nicht zuordnen". Eine Förderung, die du im Monatsabschluss für die ganze Anlage gebucht hast, gehört zu keinem einzelnen Gerät — sie zählt weiterhin in der Gesamtzahl, aber eedc verteilt sie nicht auf gut Glück.
- **Ein Wert kann negativ sein.** Dann hat die Komponente in der bisherigen Laufzeit mehr Betriebskosten verursacht als Ertrag gebracht. Auch das ist eine Aussage — sie wird nicht auf 0 geschönt.

### Zweiter Erzeuger, eigener Einspeisetarif — ohne monatliches Nachtragen

**Betrifft dich das?** Alle, die einen zweiten Erzeuger mit einer **anderen Einspeisevergütung** betreiben — etwa einen später dazugekommenen Wechselrichter mit eigenem EEG-Satz.

eedc kennt genau **einen** Einspeisesatz pro Anlage. Deinen zweiten kann es deshalb nicht ausrechnen — bisher blieb nur, den Erlös jeden Monat von Hand als sonstigen Ertrag zu buchen.

Jetzt gibt es einen besseren Weg: Eine Komponente vom Typ *Sonstiges* mit Kategorie **Erzeuger** hat das neue Feld **„Einspeise-Erlös (€)"**. Du kannst es unter *Einstellungen → Datenquellen* einem Sensor aus Home Assistant zuordnen — einem Helfer, der den Erlös mit deinem Satz aufsummiert. Dann steht der Betrag beim Monatsabschluss als Vorschlag da, monatsgenau und ohne Tippen.

**So richtest du es ein:** In Home Assistant einen Helfer anlegen, der den Erlös aufsummiert — **ohne Zyklus**, also nie zurücksetzen; eedc bildet die Monatswerte selbst aus der Differenz. In eedc die Komponente anlegen, das Feld zuordnen, fertig. Wenn du den Erlös bisher von Hand gebucht hast: ab dem Umstiegsmonat weglassen, sonst zählt er doppelt. Deine bisherigen Buchungen bleiben erhalten.

### Der Daten-Checker sagt dir, wenn ein Betrag am falschen Ort steht

**Betrifft dich das?** Alle, die unter *Sonstige Positionen* im Monatsabschluss regelmäßig denselben Posten buchen — Wartung, Versicherung, den Einspeise-Erlös eines zweiten Erzeugers.

eedc fragt dich nie, ob ein Betrag einmalig oder wiederkehrend ist. Es liest das am **Ort**: Ein Jahresbetrag an der Komponente kommt jedes Jahr wieder (und steht damit in der Prognose), eine Position im Monatsabschluss ist einmal geflossen. Das ist bequem — und genau deshalb kann man sich dort vertun, ohne es zu merken.

Zwei neue Hinweise im Daten-Checker:

- **„‚Wartung' steht in 4 Monaten im Monatsabschluss."** Sieht wiederkehrend aus? Dann gehört der Betrag als **Kosten/Jahr** (oder **Ertrag/Jahr**) an die Komponente — dort wirkt er auch in Prognose und Amortisation. Einmaliges bleibt richtig, wo es ist.
- **„… obwohl Kosten/Jahr gepflegt ist."** Dann steht derselbe Betrag zweimal in der Rechnung. In den Monatsabschluss gehört nur die **Abweichung** vom Plan — die Nachzahlung, nicht die ganze Rechnung.

**Beides sind Hinweise, keine Fehler**, und beide sagen, was zu tun ist. eedc liest dabei **nur die Wiederholung**, nie die Bedeutung deiner Bezeichnung: aus „Restwert" oder „Förderung" etwas zu schließen wäre geraten.

### Im PDF-Bericht stand bei der Amortisation dauerhaft „—"

**Betrifft dich das?** Alle, die den **Finanzbericht als PDF** erzeugen.

Die Zeile „Amortisation" konnte dort gar keine Zahl zeigen: Das PDF rechnete mit einem Feld, das sich nirgends eintragen ließ — und deshalb bei jeder Komponente leer war. Jetzt nimmt es dieselbe Kennzahl wie *Auswertungen → ROI* und die HA-Sensoren. Eine Zahl, drei Orte.

### Zwei Prüf-Ergebnisse deiner E-Mobilität waren unsichtbar

**Betrifft dich das?** Alle mit **Wallbox und E-Auto** — und alle mit einem **Plug-in-Hybrid**.

Der Daten-Checker prüft seit der letzten Version zwei Dinge, deren Ergebnis auf der Seite *Einstellungen → Daten-Checker* nie erschienen ist. Nicht „stand weiter unten", sondern **gar nicht**: Die Liste kannte diese beiden Prüfungen nicht und ließ sie beim Anzeigen weg.

- **„Doppelt gezählte Ladetage."** Wenn dieselbe Ladung an der Wallbox *und* am Auto gemessen wird, steht sie an manchen Tagen zweimal in den Tageswerten. Der Befund nennt die betroffenen Tage und hat einen Knopf daneben: **„Zeitraum neu aggregieren"**. Der ist damit erstmals erreichbar.
- **„Elektrischer Anteil unbestimmt"** beim Plug-in-Hybrid — der Hinweis, dass eedc für Monate ohne Fahrverbrauch mit 100 % elektrisch rechnet und deine Ersparnis dadurch zu gut aussieht.

**Was du tun musst:** Einmal in *Einstellungen → Daten-Checker* schauen. Wenn dort jetzt ein Hinweis steht, ist er nicht neu entstanden — er war nur nie sichtbar.

### Eine Buchung „für die ganze Anlage" kommt jetzt überall an

**Betrifft dich das?** Alle, die im Monatsabschluss unter *Sonstige Positionen* etwas **ohne** Komponente buchen — eine Förderung für die Anlage, eine Versicherung fürs Ganze, eine Reparatur, die zu keinem einzelnen Gerät gehört.

Solche Buchungen wirkten bisher nur in einem Teil der Sichten: Der HA-Sensor rechnete sie mit, *Auswertungen → ROI* und die *Aussichten* ließen sie weg. Zwei Sichten auf dieselbe Anlage nannten deshalb verschiedene Beträge, und eine anlagenweit gebuchte Förderung tauchte in der Wirtschaftlichkeit überhaupt nicht auf.

Jetzt zählen sie in **allen** Sichten mit demselben Betrag: *Auswertungen → ROI*, *Aussichten*, PDF-Finanzbericht und HA-Sensoren. Auf einer einzelnen ROI-**Zeile** stehen sie weiterhin nicht — sie gehören zu keinem Gerät; dort steht „—", und der Betrag ist in der Gesamtzahl enthalten. **Du musst nichts umbuchen.**

### „15,8 Jahre" — und unter welcher Annahme

**Betrifft dich das?** Alle, die irgendwo eine Amortisationsdauer lesen.

Eine Dauer ist keine Messung. Sie ist eine Rechnung, die etwas über die Zukunft unterstellen **muss** — und eedc unterstellt: *es geht nie wieder etwas kaputt*. Das ist die optimistische Variante, und sie ist bewusst gewählt (die Alternative wäre, aus ein bis zwei Reparaturen eine Reparatur-Rate hochzurechnen, die jedes Jahr anders aussieht). Nur stand sie bisher nirgends.

Jetzt steht sie neben jeder Dauer: an der Kachel und der Break-Even-Kurve in *Auswertungen → ROI*, je Zeile in der Tabelle, im Komponenten-Hub der Wallbox, im PDF-Finanzbericht und im Rechenweg des HA-Sensors `amortisation_jahre`.

**Und sie richtet sich nach dem, was du gepflegt hast.** Hast du an einer Komponente *Kosten/Jahr* eingetragen, liest du dort „inkl. 200,00 €/Jahr Betriebskosten, ohne weitere Instandhaltung" — dieser Betrag ist in der Zahl bereits enthalten. Wer mit künftiger Instandhaltung rechnen möchte, trägt sie genau dort als Jahresbetrag ein; die Dauer sagt dann selbst, dass sie damit rechnet.

**Es ändert sich keine Zahl** — nur das, was danebensteht.

### Betriebskosten zählen nur, solange das Gerät läuft

**Betrifft dich das?** Alle, die bei einer Komponente **Kosten/Jahr** gepflegt haben und sie **später** angeschafft oder inzwischen stillgelegt haben.

Bisher hat eedc die Jahres-Betriebskosten über deinen **gesamten** Auswertungszeitraum abgezogen — auch für Monate, in denen es das Gerät noch gar nicht gab. Eine 2024 gekaufte Wärmepumpe hat damit rückwirkend ab 2023 Versicherung gezahlt, und eine stillgelegte Komponente hat deine Amortisation dauerhaft verlängert, obwohl sie längst keine Kosten mehr verursacht.

Das ist korrigiert: Jede Komponente trägt ihre Kosten nur für die Zeit, in der sie tatsächlich lief. **Dein Amortisations-Fortschritt wird dadurch etwas besser** — an der Demo-Anlage von 10,8 % auf 11,4 %. Du musst nichts tun.

### Deine Amortisation wird kürzer — fünf HA-Sensoren springen einmalig

**Betrifft dich das?** Alle, die unter *Sonstige Positionen* schon einmal eine **Ausgabe** gebucht haben (Reparatur, Ersatzteil, Wartung) — und alle, die eine Komponente **später** angeschafft haben als die Anlage selbst.

Eine einmalige Reparatur wurde bisher wie eine jährlich wiederkehrende Belastung behandelt: Sie wurde von der Ersparnis **jedes Jahres** abgezogen. Eine Reparatur von 3.000 € an einer Wärmepumpe verlängerte die Amortisation dadurch von 8,1 auf **42,6 Jahre** — und die Zahl wurde jedes Folgejahr schlechter, ohne dass etwas passiert wäre. Jetzt zählt sie als das, was sie ist: **einmal ausgegebenes Geld**, das sich zurückverdienen muss. Dasselbe Beispiel ergibt **10,5 Jahre**.

Zweite Korrektur an derselben Rechnung: Jede Ersparnis wird jetzt mit **ihrer eigenen** Laufzeit hochgerechnet. Eine Wärmepumpe, die erst seit 25 von 31 erfassten Monaten läuft, wurde vorher auf die Anlagen-Laufzeit verdünnt — ihre Kosten zählten aber voll dagegen.

**Was sich sichtbar ändert:** `sensor.*_amortisation_jahre`, `sensor.*_roi_prozent` und `sensor.*_jahres_ersparnis_euro` sowie die Amortisations-Anzeigen in *Auswertungen → ROI* und in den *Aussichten*. An der Demo-Anlage: **26,4 → 18,5 Jahre**. In der Langzeitstatistik ist das ein Sprung an einem Tag — es gehen keine Daten verloren. **Dein Netto-Ertrag bleibt unverändert:** Was ein Monat gekostet und eingebracht hat, rechnet eedc weiter genauso.

### Einmalige Erträge werden nicht mehr in die Zukunft hochgerechnet

**Betrifft dich das?** Alle, die unter *Sonstige Positionen* einen **Ertrag** gebucht haben — THG-Quote, eine Förderung, einen einmaligen Erlös.

Dieselbe Idee wie oben, nur auf der anderen Seite: Ein Betrag, den du in **einem** Monat eingetragen hast, wurde bisher in **jedes** Prognosejahr weitergeschrieben. Das unterstellt eine Wiederholung, die du nie behauptet hast.

Der Betrag zählt weiterhin dort, wo er tatsächlich geflossen ist — in der **Monatsbilanz**. Aus der **Vorhersage** verschwindet er. An der Demo-Anlage sinkt der prognostizierte Jahres-Netto-Ertrag dadurch von 5.794 auf **5.618 €**, die Amortisation in *Auswertungen → ROI* geht von 15,4 auf **15,8 Jahre**.

### Eine Förderung senkt dein eingesetztes Geld

**Betrifft dich das?** Dieselben wie oben: alle, die unter *Sonstige Positionen* einen **Ertrag** gebucht haben.

Wo gehört so ein Betrag hin, wenn nicht in die Vorhersage? In den **Kapitaleinsatz** — also in die Summe, die sich zurückverdienen muss. Eine Förderung oder eine THG-Quote ist Geld, das du **nie ausgeben musstest**; es muss auch nicht wieder hereinkommen. Damit ist die Rechnung rund: Eine **Ausgabe** im Monatsabschluss erhöht deinen Kapitaleinsatz, ein **Ertrag** mindert ihn — beides genau einmal.

**Was du siehst:** Deine Amortisation wird **kürzer**, und der ⓘ-Tooltip in *Auswertungen → ROI* schreibt den Abzug aus („90.900 € + 1.015 € sonstige Ausgaben − 455 € sonstige Erträge"). Das gilt für die Gesamtzahl **und je Zeile**, für die *Aussichten*, den PDF-Finanzbericht und die HA-Sensoren `amortisation_jahre` und `roi_prozent`. An der Demo-Anlage: eingesetzter Betrag 91.915 → **91.460 €**, das Fahrzeug 14,3 → **14,0 Jahre**.

**In der Monatsbilanz ändert sich nichts** — dort bleibt die Förderung ein Ertrag des Monats, in dem sie kam. Und der **Amortisations-Fortschritt** sinkt leicht (11,4 → 10,9 % an der Demo-Anlage): Der Betrag zählt nicht mehr als „zurückgekommen", weil er gar nicht erst eingesetzt wurde. Beide Zahlen beschreiben dasselbe Geld, nur von der jeweils richtigen Seite.

> ⚑ **Wenn der Erlös jedes Jahr wiederkommt**, gehört er nicht in den Monatsabschluss, sondern an die Komponente — als **„Ertrag/Jahr (€)"** oder, beim zweiten Erzeuger, als **„Einspeise-Erlös (€)"** (beides weiter oben). **Umstellen musst du nichts:** deine bisherigen Buchungen bleiben erhalten und sichtbar, und der Daten-Checker sagt dir, wenn ein Posten dauerhaft am unpassenden Ort steht.

### Neu: „Ertrag/Jahr (€)" — für alles, was jedes Jahr wiederkommt

**Betrifft dich das?** Alle mit einem wiederkehrenden Erlös, den eedc nicht selbst ausrechnen kann — der Klassiker ist ein **zweiter Erzeuger mit eigenem Einspeisetarif** (eedc kennt genau einen Einspeisesatz je Anlage).

Bisher blieb dafür nur die monatliche Handbuchung. Jetzt trägst du den Betrag **einmal** bei der Komponente ein: *Bearbeiten → Weitere Angaben & Kosten →* **„Ertrag/Jahr (€)"**. Das ist das Gegenstück zum Feld „Betriebskosten/Jahr" direkt daneben, und es wirkt in der Finanz-Prognose, in *Auswertungen → ROI* und in den HA-Sensoren.

Das Feld gibt es bei **Wallbox** und **Sonstiges**. Bei PV, Speicher, Wärmepumpe, E-Auto und Balkonkraftwerk rechnet eedc die Jahres-Einsparung aus deinen Daten selbst — dort wäre ein eigener Betrag nur eine zweite Meinung.

> ⚠ **Nicht beides pflegen.** Wer den Erlös künftig als Jahresbetrag führt, sollte die monatlichen Handbuchungen ab dem Umstellungsmonat einstellen — sonst zählt derselbe Erlös zweimal. Die bereits gebuchten Monate bleiben unverändert richtig; sie beschreiben die Vergangenheit.

### Zwei Wechselrichter in der Hersteller-Wolke? Beide kommen jetzt an

**Betrifft dich das?** Alle, deren Hersteller-Portal **mehrere „Stationen"** führt — meist eine je Wechselrichter. Bei Solarman ist das der Normalfall.

**Erst die Frage, die dahintersteckt: eine Anlage oder zwei?** In eedc ist eine Anlage ein **Standort mit einem Hausanschluss**, kein einzelnes Gerät. Netzbezug, Einspeisung, Eigenverbrauch, Autarkie und die ganze Wirtschaftlichkeit gibt es dort nur **einmal**. Zwei Anlagen für ein Haus anzulegen würde all das in zwei Hälften zerlegen, von denen keine stimmt. Richtig ist: **eine** Anlage, darin **je Gerät ein Wechselrichter**, und an jedem hängen seine PV-Module und ggf. sein Speicher.

**Und jetzt der Teil, der nicht funktioniert hat.** Der Cloud-Import schrieb bisher immer auf die **ganze Anlage**. Beim zweiten Wechselrichter blieben deshalb nur zwei schlechte Ausgänge: ohne Haken wurde der ganze Monat übersprungen — der zweite kam gar nicht an; mit Haken „überschreiben" wurde sein Ertrag anteilig auf **alle** Stränge verteilt und die Hauszähler-Werte des ersten ersetzt. Beides ohne einen Hinweis.

In der Vorschau steht jetzt eine neue Auswahl: **„Diese Quelle misst"**. Voreingestellt ist *die ganze Anlage* — wer nur ein Gerät hat, merkt von der Neuerung nichts. Wählst du einen **Wechselrichter**, dann gilt:

- die Erträge gehen an **seine** PV-Module und **seinen** Speicher, nicht an alle;
- **Netzbezug, Einspeisung und Eigenverbrauch werden nicht übernommen** — das sind Größen des ganzen Hauses, und eedc sagt dir das nach dem Import auch;
- ein bereits erfasster Monat blockiert die zweite Quelle **nicht** mehr.

So importierst du Station 1 und Station 2 nacheinander für denselben Zeitraum, und keine verdrängt die andere.

**Und du musst die Zugangsdaten nur einmal eintippen.** eedc merkte sich bisher **ein** Cloud-Konto je Anlage; jedes Speichern überschrieb das vorige. Jetzt speicherst du je Gerät eines — und der **monatliche Abruf im Monatsabschluss holt alle**. Jede Station liefert die Werte ihres Wechselrichters, und wenn eine davon gerade klemmt, kommen die anderen trotzdem durch; eedc schreibt dann dazu, welche gefehlt hat. Eine halbe Erzeugung soll nicht wie die ganze aussehen.

> **Woher kommen Netzbezug und Einspeisung?** Nur aus einer Quelle **ohne** Geräte-Zuordnung. Das ist Absicht: Ein Wechselrichter meldet den Netzbezug, den *er* sieht — bei zwei Geräten am selben Hausanschluss wäre das entweder doppelt gezählt oder nur ein Teil. Misst keine deiner Quellen das Haus, bleiben die beiden Felder leer, und eedc sagt dir das. Du pflegst sie dann aus dem Zähler oder aus deinen HA-Sensoren.

An deiner bestehenden Einrichtung musst du nichts ändern — ein bereits gespeichertes Konto wird übernommen und gilt wie bisher für die ganze Anlage.

> ⚑ **Wenn du das schon einmal versucht hast:** Sieh dir die Monatswerte deiner PV-Module an (*Komponenten → PV-Modul → Monatswerte*). Ein früherer Import mit „überschreiben" hat dort den Ertrag der **zuletzt** importierten Station nach Nennleistung verteilt stehen lassen. Ein erneuter Import je Wechselrichter mit der neuen Zuordnung setzt beide Stränge wieder auf ihre eigene Messung.

*Gefunden hat das OliS2811, der zwei Sofar-Wechselrichter betreibt ([#349](https://github.com/supernova1963/eedc-homeassistant/issues/349)).*

---

## v4.0.11 — Nichts raten, wo sich messen lässt (August 2026)

### Plug-in-Hybrid: der Benzin-Anteil zählt jetzt mit

**Betrifft dich das?** Alle, deren Fahrzeug **auch** einen Verbrenner hat. Fährst du rein elektrisch, ändert sich für dich **nichts** — keine einzige Zahl.

eedc hat bei einer Fahrzeug-Investition bisher unterstellt, dass **alle** Kilometer elektrisch gefahren wurden. Bei einem Plug-in-Hybrid stimmt das nicht, und der Fehler ging immer in dieselbe Richtung: Der getankte Kraftstoff tauchte **weder als Kosten noch als Emission** auf. Ersparnis und CO₂-Bilanz sahen besser aus als die Realität.

**Was du tun musst:** In der Fahrzeug-Komponente unter *Vergleich & Betrieb* das neue Feld **„Eigener Verbrauch (L/100 km)"** ausfüllen — das ist, was dein Fahrzeug im Verbrenner-Betrieb wirklich verbraucht. Nicht zu verwechseln mit dem Feld darüber: **„Verbrenner-Verbrauch"** beschreibt weiterhin das *hypothetische* Vergleichsfahrzeug, das du *nicht* gekauft hast. Zwei Bedeutungen, zwei Felder — deshalb wurde das alte Feld nicht umgedeutet.

Ein „Fahrzeugtyp: Plug-in-Hybrid" gibt es bewusst nicht. **Das ausgefüllte Feld ist die Aussage.** Bleibt es leer, rechnet eedc wie bisher.

**Woher eedc den elektrischen Anteil nimmt** — in dieser Reihenfolge:

1. **Gemessen**, wenn du den monatlichen **Fahrverbrauch in kWh** erfasst: daraus und aus deinem kWh/100 km folgt, wie weit du elektrisch gekommen bist. Mehr als die gefahrenen Kilometer können es dabei nie werden.
2. **Geschätzt**, wenn du stattdessen den **elektrischen Fahranteil in %** einträgst.
3. **Gar nicht** — dann bleibt es beim alten Verhalten, und der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) sagt dir, dass die Angabe fehlt. Einen Richtwert („so 40–60 % sind üblich") setzt eedc **nicht** ein: das wäre eine Behauptung über dein Auto, keine Rechnung.

   > ⚠ **Nachträglich richtiggestellt (August 2026):** Der Hinweis wurde zwar erzeugt, erschien auf der Seite *Einstellungen → Daten-Checker* aber nicht — nur im Komponenten-Hub des Fahrzeugs. Die Anzeige-Liste kannte die Kategorie nicht und ließ sie beim Aufbau der Seite weg. Behoben; seither steht der Hinweis an beiden Orten. Wer ihn damals vermisst hat, hatte recht.

**Was du danach siehst:** Im Komponenten-Hub stehen unter *Umwelt* zwei neue Werte — **Verbrenner-Anteil** in km und **Kraftstoffkosten** in Euro, mit dem Hinweis, ob sie gemessen oder geschätzt sind. Die Ersparnis vs. Verbrenner sinkt entsprechend, ebenso die CO₂-Einsparung. Der Vergleich mit dem Benziner bleibt dabei über **alle** Kilometer stehen — sonst würdest du dein Auto mit einem halben vergleichen.

> **Deine geladene Energie wird nicht angetastet.** Sie ist gemessen, und ein Hybrid lädt ohnehin weniger. Sie zusätzlich zu kürzen hieße, denselben Anteil zweimal abzuziehen.

### Wie viel deiner Autoladung kam aus der eigenen Sonne? eedc schätzt es jetzt

**Betrifft dich das?** Alle, die zu Hause laden und **keinen eigenen Sensor** für den PV-Anteil haben. Wer den Anteil pflegt — etwa über evcc —, sieht **keine einzige veränderte Zahl**.

Eine Wallbox zählt Kilowattstunden, nicht deren Herkunft. Fehlte die Angabe, hat eedc bisher die **komplette** Heimladung als Netzstrom verbucht: 0 % Sonne im Komponenten-Hub, die volle Ladung als Netzbezug in der CO₂-Bilanz, eine entsprechend zu kleine Ersparnis. Das war keine Messung, sondern eine Annahme — und die ungünstigste von allen.

Jetzt leitet eedc den Anteil aus deinen eigenen Stundenwerten ab, nach derselben Idee wie evcc: Was in einer Ladestunde weder aus dem Netz noch aus dem Speicher kam, kann nur aus deiner PV gekommen sein — und was du in dieser Stunde eingespeist hast, hätte stattdessen laden können.

**Wie gut das trifft, ist gemessen und nicht behauptet:** An einer echten Anlage mit evcc als Referenz (963 kWh Heimladung über sieben Monate) kam evcc auf **67,9 %** Sonnenanteil, eedcs Rechnung auf **64,7 %**. Sie untertreibt also eher, als dir zu schmeicheln. Der Wert ist in der Datenherkunft ausdrücklich als **abgeleitet** gekennzeichnet; wo nicht jede Ladestunde auswertbar war, steht das dabei.

> ⚠ **Nachträglich richtiggestellt (September 2026):** Die Regel oben zog auch die Entladung des Hausakkus ab: lud dein Auto aus dem Speicher, galt das als Netzstrom. Seit September 2026 zählt Speicherstrom als eigener Strom, und der E-Auto-Hub zeigt „davon aus dem Speicher“ getrennt. Nachgemessen an echten evcc-Ladevorgängen Juni–August 2026: 94,5 % gegen evcc 93,5 % (mit der alten Regel 76 %). Die Messung oben stammt aus einem überwiegend winterlichen Zeitraum, in dem das Auto kaum aus dem Speicher lud.

**Was du tun musst: nichts.** Deine Zahlen werden größer — die E-Auto-Netzladung sinkt, die ausgewiesene Ersparnis steigt, und zwar **überall dieselbe**: Komponenten-Hub (E-Auto und Wallbox), *Cockpit → Monat* und *→ Jahr*, *Auswertungen → Komponenten*, Aussichten, Jahresbericht-PDF, Monats-Tabelle und CO₂-Bilanz.

> ⚠ **Der Sensor `sensor.…_e_auto_pv_anteil_prozent` springt einmalig.** Er meldete bisher 0 % und zeigt künftig den abgeleiteten Anteil. In der Langzeitstatistik ist das ein Sprung an einem Tag — es gehen keine Daten verloren. Betroffen ist nur, wer keinen eigenen PV-Ladesensor pflegt.

> **Ein selbst gepflegter Wert wird nie überschrieben** — auch eine bewusst eingetragene **0** nicht. Und **rückwirkend passiert nichts**: Die Schätzung entsteht beim Aggregieren eines Tages, abgeschlossene Zeiträume bleiben, wie sie sind.

Auch die **ROI-Prognose rät nicht mehr**: Sie rechnete bisher mit 60 % PV-Anteil, während dieselbe Anlage im IST 0 % zeigte — zwei Zahlen für dieselbe Größe. Jetzt nimmt sie den tatsächlich erreichten Anteil, solange am Fahrzeug keiner gepflegt ist. Dein eigener Wert im Feld *PV-Ladeanteil (%)* hat weiterhin Vorrang.

> **Der Community-Vergleich bleibt bei gemessenen Werten.** Dorthin geht weiterhin nur, was wirklich gezählt wurde — dein geteilter Datensatz ändert sich durch diese Neuerung nicht.

### Hast du deinen Stromtarif einmal gewechselt? Dann stimmte die E-Auto-Ersparnis nicht

**Betrifft dich das?** Alle mit E-Auto, die **den Tarif schon einmal gewechselt** haben. Wer immer denselben Arbeitspreis hatte, sieht **keine veränderte Zahl** — der Durchschnitt eines einzigen Tarifs ist dieser Tarif.

*Cockpit → Jahr* und die HA-Sensoren haben deine **gesamte** Ladehistorie mit dem **heutigen** Arbeitspreis bewertet — auch Ladungen von vor drei Jahren. Der Komponenten-Hub rechnete gleichzeitig mit den Preisen, die damals galten. Dieselbe Größe, zwei verschiedene Zahlen: An einer Anlage mit vier Tarifstufen (40 → 32 → 34 → 31,5 ct) waren das **41,10 €** Unterschied bei identischer kWh-Basis.

Insgesamt gab es **vier** verschiedene Preisformen für einen Wert; zwei Sichten nahmen zusätzlich deinen allgemeinen Tarif statt eines gepflegten **Wallbox-Tarifs**. Jetzt bewertet jede Sicht die Ladung eines Monats mit dem Tarif dieses Monats — bei dynamischen Tarifen mit dem abgerechneten Durchschnitt.

> ⚠ **Vier HA-Sensoren springen dadurch einmalig:** `e_auto_ersparnis_vs_benzin_euro`, `netto_ertrag_euro`, `roi_prozent` und `amortisation_jahre`. Ein Sprung an einem Tag in der Langzeitstatistik, kein Datenverlust.

**Was du tun musst:** nichts. Wichtig ist nur, dass deine früheren Tarife mit ihrem Gültigkeitszeitraum gepflegt sind — dann rechnet jeder Monat mit seinem eigenen Preis.

### Lädst du über evcc? In den Aussichten fehlten die Stromkosten deines Autos komplett

**Betrifft dich das?** Alle, deren Ladung an der **Wallbox** erfasst wird statt am Fahrzeug — der Normalfall bei evcc.

*Auswertungen → Aussichten* war die einzige Sicht, die ihre Ladedaten ausschließlich an der Fahrzeug-Komponente gesucht hat. Liegen sie an der Wallbox, fand sie **gar nichts**. Folge: Die ausgewiesene bisherige Ersparnis war um die **kompletten Netzstromkosten** zu hoch, und die Prognose rechnete mangels Daten mit geratenen 50 % Netzanteil.

An einer echten Anlage gemessen (März–Juli 2026, ausschließlich Sensordaten): **0 statt 126 kWh** Netzladung und **0 statt 620 kWh** PV-Ladung. Diese Sicht zieht jetzt dieselbe Ladung heran wie Cockpit, Komponenten-Hub und HA-Export.

**Was du tun musst:** nichts — deine Aussichten-Zahlen fallen beim nächsten Aufruf niedriger und richtiger aus.

### Derselbe Ladevorgang konnte im Tagesverlauf zweimal auftauchen

**Betrifft dich das?** Alle, bei denen **Wallbox und E-Auto je einen eigenen kWh-Zähler** haben und das Fahrzeug der Wallbox **nicht ausdrücklich zugeordnet** ist.

In dieser Konstellation hat eedc dieselbe Ladung doppelt gezählt. Jetzt gilt in allen Pfaden dieselbe Regel: **Trägt eine Wallbox die Ladeenergie, ist sie die Quelle** — das Fahrzeug wird dann nicht zusätzlich addiert.

**Was du tun musst:** Bereits gespeicherte Tage bleiben zunächst unverändert. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) meldet sie dir jetzt und bietet **„Zeitraum neu aggregieren"** an. Das ist bewusst ein Knopf und kein automatischer Lauf beim Start: Die Reparatur überschreibt vorhandene Tageswerte, und diese Entscheidung gehört dir.

> ⚠ **Nachträglich richtiggestellt (August 2026):** Diese Meldung war zwar gebaut, auf der Seite *Einstellungen → Daten-Checker* aber **nicht sichtbar** — die Anzeige-Liste kannte die Kategorie nicht, und damit war auch der Knopf „Zeitraum neu aggregieren" nicht erreichbar. Behoben; die Meldung erscheint jetzt samt Reparatur-Knopf. Wer die doppelt gezählten Tage bisher nicht heilen konnte, findet den Weg dort ab sofort.

> **Reichweite des Knopfes:** Er heilt **Tag und Stunde**, nicht den Monatswert. Der Hinweis nennt dir den Zeitraum, den ein Lauf abdeckt.

### Einspeisevergütung: eedc schlägt keinen Satz mehr vor — und sagt, wie es rechnet

**Betrifft dich das?** Alle, die einen **neuen** Stromtarif anlegen, und alle, die den Satz seinerzeit aus dem Setup-Wizard übernommen haben. **Bestehende Tarife sind unberührt.**

Aus dem simon42-Forum kam die Frage, ob eedc flat mit der eingetragenen Zahl rechnet oder im Hintergrund einen Mischsatz aus der Anlagengröße ermittelt. Die Oberfläche gab darauf keine Antwort — das Feld hieß an beiden Eingabestellen nur „Einspeisevergütung (ct/kWh)". Jetzt steht daneben und in der Hilfe: **eedc rechnet flat mit deinem Satz.** Bei gestaffelter EEG-Vergütung gehört der nach kWp gewichtete **Mischsatz** ins Feld.

> ⚠ **Bitte einmal deinen Vergütungsbescheid prüfen.** Der Setup-Wizard trug bisher den Satz der *erreichten* Stufe ein (bis 10 kWp 8,2 ct, bis 40 kWp 7,1 ct, darüber 5,8 ct). Das EEG staffelt aber nach **installierter Leistung**, nicht nach eingespeister Menge: Für die Gesamtanlage gilt der gewichtete Mischsatz, und der liegt **höher** — bei 20 kWp etwa 7,65 statt 7,1 ct. Wer den Vorschlag übernommen hat, rechnet seinen Einspeise-Erlös **zu niedrig**.

Die Tabelle wurde nicht korrigiert, sondern **entfernt**: Die Sätze ändern sich laufend, und welcher für deine Anlage gilt, weißt nur du. Ein neuer Tarif startet deshalb mit **0** — eine geschätzte Zahl sähe aus wie eine gepflegte.

**Was du tun musst:** Beim Anlegen eines neuen Tarifs den Satz aus deinem Bescheid eintragen. Bleibt die 0 stehen, sagen dir beide Formulare, was das bedeutet (kein Einspeise-Erlös), und der Daten-Checker meldet es — aber nur, wenn im Gültigkeitszeitraum des Tarifs tatsächlich Einspeisung erfasst ist. Bei Volleinspeisung ohne Vergütung oder ausgelaufener Förderung ist 0 richtig und nichts zu tun.

### Eine eingetragene 0 ct Einspeisevergütung wurde an drei Stellen still zu 8,2 ct

**Betrifft dich das?** Alle, die bewusst **0** eingetragen haben — etwa bei unvergüteter Einspeisung.

An drei Stellen hat eedc die gepflegte Null nicht von „nichts eingetragen" unterscheiden können und ersatzweise mit **8,2 ct** gerechnet: im **Vorjahresvergleich** in *Cockpit → Monat*, im **T-Konto je Investition** und in der **Wirtschaftlichkeit je Komponente**. Dort stand ein Erlös, den es nie gab — während Jahresbericht, Aussichten und HA-Export im selben Moment korrekt mit 0 rechneten.

**Was du tun musst:** nichts. Alle Sichten nennen jetzt dieselbe Zahl; die betroffenen Werte sinken auf den Betrag, den die übrigen Sichten schon immer zeigten.

### MQTT-Export: „0 von 0 Sensoren publiziert" war eine Fehlermeldung

**Betrifft dich das?** Alle, die den Sensor-Export nach Home Assistant einrichten — besonders kurz nach der Installation.

Die Fläche zeigte „**0 von 0 Sensoren publiziert**" mit einem grünen Häkchen und darunter „Verfügbare Sensoren (0)". Das sah nach *hat geklappt, es gibt eben nichts* aus. Tatsächlich war es das Gegenteil: eedc **hatte** einen Grund genannt, und die Oberfläche hat ihn verschluckt.

Der Grund ist fast immer derselbe: **alle Export-Sensoren werden aus abgeschlossenen Monatsdaten gerechnet.** Live-Werte und Tagesdaten genügen dafür nicht — ROI, Einspeisevergütung und die übrigen Kennzahlen brauchen einen fertigen Monat. Solange keiner vorliegt, gibt es nichts zu publizieren.

Zwei Dinge sind jetzt anders: Ein gescheiterter Publish zeigt **den Grund**, in Rot, statt einer Erfolgsmeldung. Und die leere Sensorliste sagt selbst, worauf sie wartet — statt kommentarlos leer zu bleiben, während die Discovery-Box daneben verspricht, die Sensoren erschienen automatisch in Home Assistant.

> **Du musst nichts umstellen.** Schließe deinen ersten Monat ab (*Cockpit → Monat*), danach erscheinen die Sensoren hier und werden mit dem nächsten Durchlauf publiziert.

### Deye/Solarman: der Cloud-Import holt jetzt wirklich Daten

**Betrifft dich das?** Alle, die ihre Historie über **Deye / Solarman** aus der Hersteller-Cloud importieren wollen.

Der Import kam bisher genau bis zur Anmeldung. Die meldete Erfolg — und danach kam er ohne eine einzige Zahl zurück, weil die Hersteller-Schnittstelle den Datenabruf mit `invalid param` abwies. Der Grund war ein Detail im Zeitraum: eedc fragte die Monatswerte mit einem **Tagesdatum** ab (`2025-01-01`), Solarman will dafür einen **Monatsstempel** (`2025-01`).

Das ist jetzt gemessen statt vermutet: **OliS2811** hat vier Probeaufrufe gegen seine beiden echten Anlagen gefahren — darunter eine Kontrolle, die den Fehler zuverlässig auslöst. Erst dadurch stand fest, welches der beiden Formate die Schnittstelle akzeptiert.

> **Der Provider trägt weiterhin den Hinweis „nicht mit echten Geräten getestet".** Er verschwindet, sobald ein vollständiger Import bei einem Anwender durchgelaufen ist — bis dahin bleibt der Hinweis stehen, auch wenn jeder bekannte Defekt behoben ist.

### Speicher hinter der Wechselrichter-Grenze: dein SOLL war zu niedrig

**Betrifft dich das?** Alle mit **Balkonkraftwerk + Akku** und alle mit **Hybrid-Wechselrichter** (Speicher gleichstromseitig am Wechselrichter).

Seit v4.0.9 begrenzt eedc dein SOLL an der eingetragenen Wechselrichter-Leistung. Das ist richtig, solange der Überschuss über dieser Grenze wirklich verloren geht. Hängt aber ein **DC-gekoppelter Speicher** dahinter, ist er das nicht: er lädt den Akku, ohne durch den Wechselrichter zu müssen. eedc hat ihn trotzdem abgeschnitten.

Sichtbar war das als **zu niedriges SOLL** — dein SOLL/IST-Vergleich sah besser aus, als deine Anlage ist, und die Performance Ratio lag zu hoch. Beim Balkonkraftwerk mit Speicher traf es die Mittagsspitze praktisch täglich.

> **Deine SOLL-Zahlen steigen dadurch.** Deine gemessenen Erträge ändern sich **nicht** — nur die Erwartung, gegen die sie gehalten werden, wird wieder realistisch. Bei **AC**-gekoppeltem Speicher bleibt alles wie bisher: dort läuft die Energie tatsächlich durch den Wechselrichter, die Begrenzung ist dann richtig.

> **Prüf einmal die Kopplung deines Speichers** (*Einstellungen → Komponenten → Speicher → Kopplung*). Sie war bisher eine reine Beschreibung und hat keine Zahl bewegt — ab jetzt entscheidet sie mit, ob dein SOLL begrenzt wird. Die Vorbelegung *Automatisch* trifft den Normalfall (Speicher am Wechselrichter ⇒ DC).

### Balkonkraftwerk: der String-Vergleich zeigt dich jetzt auch

**Betrifft dich das?** Alle, die **nur ein Balkonkraftwerk** haben — und alle mit Balkonkraftwerk **neben** einer Dachanlage.

Seit v4.0.9 bekommt ein Balkonkraftwerk ein PVGIS-SOLL. Zwei Blöcke daneben blieben aber leer und schrieben weiterhin *„Keine PV-Module gefunden"*: **SOLL/IST pro PV-String** und **Mehrjahres-Performance** in *Auswertungen → Prognose*. Genauso fehlte der String-Abschnitt im **Jahresbericht-PDF**. Der Grund: diese Sichten fragen über eine andere Abfrage nach den Komponenten, und die kannte nur den Typ *PV-Modulfeld*.

Sie fragen jetzt nach dem **PV-Erzeuger**. Dein Balkonkraftwerk ist dort eine Zeile wie ein Dach-String — mit seiner Nennleistung (aus *Leistung je Modul × Anzahl*), seinem SOLL und seinem gemessenen Ertrag.

> **Was sich dadurch nicht ändert:** Deine Energiebilanz, dein Eigenverbrauch, deine Wirtschaftlichkeit und die ROI-Sicht bleiben Zahl für Zahl gleich. Das Balkonkraftwerk bekommt **keinen zweiten Erfassungsweg** — es bleibt eine Investition, und seine Erzeugung zählt weiterhin genau einmal.

### Community-Vergleich: deine echte Ausrichtung statt „Süd, 30°"

**Betrifft dich das?** Nur wer **ausschließlich ein Balkonkraftwerk** hat **und** am Community-Vergleich teilnimmt.

Beim Teilen hat eedc Neigung und Ausrichtung bisher nur aus Komponenten vom Typ *PV-Modulfeld* gebildet. Gab es keine, wurden ersatzweise **30° und „Süd"** übermittelt — auch wenn dein Balkonkraftwerk an einer **Westfassade** hängt. Der Community-Server rechnet nichts nach, deine Anlage wurde also mit einer Gruppe verglichen, zu der sie nicht gehört.

Jetzt zählt dein Balkonkraftwerk mit seinen tatsächlich gepflegten Werten. **Bestehende Einträge korrigieren sich beim nächsten vollständigen Teilen** — du musst nichts löschen.

### Deine Solarprognose merkt selbst, wenn sie nicht mehr zu deiner Anlage passt

Eine PVGIS-Prognose wird beim Abruf eingefroren. Baust du danach um — ein String kommt dazu, ein Balkonkraftwerk ersetzt die alte Anlage, das Dach wird anders belegt —, dann vergleicht eedc deine Erträge weiter mit der **alten** Anlage. In einem gemeldeten Fall stand für ein 2,4-kWp-Balkonkraftwerk ein Jahres-SOLL von **357 MWh**, weil die gespeicherte Prognose zu einem viel größeren System gehörte.

Ab jetzt prüft eedc jede Nacht, ob die aktive Prognose noch passt, und holt bei Bedarf eine neue — **mit deinen eingestellten Systemverlusten**, nicht mit dem Standardwert. Nachgezogen wird bei geänderter **Nennleistung, Ausrichtung, Neigung**, geändertem **Standort** oder einem hinzugekommenen bzw. gelöschten **Horizontprofil**. Deine bisherige Prognose bleibt in der Historie und lässt sich jederzeit wieder aktivieren — es geht nichts verloren.

**Die Warnung „Letzter Abruf vor N Tagen" ist weg**, und das ist Absicht: PVGIS rechnet mit einem Mittel über viele Jahre. Eine ein Jahr alte Prognose liefert für dieselbe Anlage dieselbe Zahl wie eine von heute — sie war nie „zu alt". Die Kachel *Einstellungen → Solarprognose* sagt dir stattdessen, **was** nicht mehr passt, zum Beispiel „Nennleistung 9,80 → 2,40 kWp".

> ⚠ **Deine SOLL-Zahlen steigen mit diesem Update einmalig um rund 2 %.** eedc nutzt jetzt den neueren PVGIS-Strahlungsdatensatz (SARAH3 mit den Messjahren 2005–2023 statt SARAH2 mit 2005–2020). Deine bestehende Prognose wird dafür einmal automatisch neu abgerufen. Sichtbar wird das in *Auswertungen → Prognose vs. IST*, im Monatsbericht und beim Performance-Ratio-Hinweis des Daten-Checkers. Deine gemessenen Erträge ändern sich dadurch **nicht** — nur die Erwartung, gegen die sie gehalten werden.

### Zeigte deine Ost- oder West-Anlage dauerhaft zu wenig Ertrag?

Dann lag das womöglich an uns. Wenn die Ausrichtung deiner Module nur als **Wort** gespeichert war („Ost", „West", „Südwest" …) und nicht zusätzlich als Gradzahl, hat eedc sie beim Prognose-Abruf falsch übersetzt: **Ost, West und alle Zwischenrichtungen wurden wie Süd gerechnet**, Nord wie Ost. Deine Anlage wurde damit an einer Süd-Erwartung gemessen, die sie gar nicht erfüllen kann.

Betroffen waren vor allem **ältere Bestände und wiederhergestellte Sicherungen**. Wer seine Komponenten im heutigen Formular gespeichert hat, hatte die Gradzahl hinterlegt — bei ihm stimmte die Prognose. Der Fehler ist behoben, und betroffene Prognosen werden durch die neue nächtliche Prüfung automatisch nachgezogen.

### Ein PV-Zähler für die ganze Anlage reicht jetzt auch für die Tagessicht

Wenn deine PV **nur** über den Anlagen-Zählerstand gepflegt ist (*Einstellungen → Datenquellen → Anlage (Basis) → PV-Erzeugung Zählerstand*) — typisch, wenn dein Wechselrichter nur eine Summe über mehrere Dachseiten liefert —, stimmten bisher nur deine **Monatswerte**. In *Cockpit → Tag* stand `0 kWh` PV neben deiner gemessenen Einspeisung, und daraus wurde ein **negativer Eigenverbrauch**, eine Performance Ratio von 0 % und eine negative CO₂-Einsparung.

Jetzt versorgt dieser eine Zähler **Monat, Tag und Stunde** — als Summe deiner ganzen Anlage. Tagesbilanz, Eigenverbrauch, spezifischer Ertrag, Performance Ratio, CO₂ und der Stundenverlauf füllen sich, **auch rückwirkend** und ohne dass du etwas einrichten musst.

**Was der eine Zähler nicht kann, ist die Aufschlüsselung je Dachseite.** Dafür braucht jeder Erzeuger einen eigenen Zähler — und dann **alle**: Sobald ein einziger selbst misst, zählt für Tag und Stunde nur noch, was je Erzeuger gemessen ist, und der Anlagenwert ist dort aus. Sonst würde die Anlagensumme neben ihren eigenen Bestandteilen stehen und alles doppelt gezählt. **Entweder alle oder keiner** — deine Monatswerte bleiben in jedem Fall vollständig. Machst du es halb, sagt es dir die Datenquellen-Seite.

**Was du tun kannst, wenn dein Wechselrichter je String nur Leistung liefert:** In Home Assistant unter *Helfer → Helfer erstellen → „Integral-Sensor"* (Riemannsche Summe) **für jeden** String einen kWh-Zähler bauen — Methode **„Linke Riemann-Summe"**, **maximales Teilintervall 1 Minute**, Präfix **k**, Zeiteinheit **Stunden**, kein Zyklus — und diese beim jeweiligen Erzeuger zuordnen. Beachte: Ein neuer Helfer **beginnt bei null**, Tageswerte entstehen ab dem Anlegen; für die Vergangenheit bleibt der Anlagen-Zählerstand die bessere Quelle.

> ⚠ **Korrektur vom 08.08.2026:** An dieser Stelle stand bis dahin die Methode **Trapez** — das war falsch, und der Hinweis kam von einem Anwender im Forum. Home Assistant speichert keine Wiederholung gleicher Werte; über die Nachtlücke zieht die Trapezregel deshalb eine gerade Linie und verbucht Erzeugung, die es nie gab (gemessen: rund 60 Wh pro Nacht, proportional zum ersten Morgenwert — bei einem Wechselrichter mit gröberer Meldeschwelle entsprechend mehr). **Wer den Helfer schon mit Trapez angelegt hat**, stellt die Methode in den Helfer-Optionen um; der Zählerstand läuft weiter. Der bereits aufgelaufene Wert korrigiert sich dabei nicht rückwirkend. Ausführlich im [Handbuch Daten-Checker §5.2](HANDBUCH_DATEN_CHECKER.md#52-fehlende-kwh-zähler-in-der-datenquellen-zuordnung-ergänzen).

> ⚠ **Fasse deine Dachseiten nicht zu einer Anlage zusammen, nur um Tageswerte zu bekommen.** eedc rechnet Prognose und SOLL je Ausrichtung — eine zusammengelegte Anlage bekäme über den ganzen Tag falsche Erwartungswerte, auch in den Prognose-Sensoren für Home Assistant.

### Börsenpreis-Block: „über dem Durchschnitt" ist jetzt rot statt dunkellila

Die drei Preisstufen im Block *Börsenpreis heute & morgen* waren zwei Lila-Töne und ein Grün — und die beiden Lila-Töne unterschieden sich nur in der Helligkeit. Auf vielen Monitoren waren sie damit nicht auseinanderzuhalten, in der kleinen Legende erst recht nicht.

Jetzt liest sich die Skala von selbst: **grün** unter deiner Günstig-Schwelle, **lila** dazwischen, **rot** über dem Tagesdurchschnitt. An den Zahlen ändert sich nichts — nur an ihrer Farbe.

Danke an *Radiocarbonat*, der es gemeldet hat.

### Cockpit → Tag behauptet keine PV-Zahlen mehr, die nicht gemessen sind

Hat eine Anlage **gar keinen** kumulativen PV-Zähler — weder je Erzeuger noch für die Anlage —, steht in der Tagessicht jetzt „—" statt einer 0: nicht gemessen ist nicht dasselbe wie null. **Eine echte Null bleibt sichtbar** — eine verschneite Anlage hat 0 kWh erzeugt, und das ist eine Aussage.

---

## v4.0.10 — Jede Stunde trägt ihren eigenen Preis · jeder Tag sein eigenes Datum (August 2026)

### Börsenpreis heute *und morgen* — als eigener Block auf der Live-Seite

Bisher lief der Börsenpreis auf der Live-Seite als dünne Linie über dem Tagesverlauf mit: für **heute**, einfarbig, ohne jeden Hinweis darauf, welche Stunde eigentlich die günstige ist. Wer wissen wollte, wann morgen der billige Block liegt, musste dafür zu seinem Stromanbieter wechseln.

Jetzt gibt es dafür einen **eigenen Block: „Börsenpreis heute & morgen"**. Er zeigt beide Tage auf **einer durchgehenden Zeitachse**, und die Linie ist **nach Preisniveau eingefärbt** — grün, wo der Strom unter deiner Günstig-Schwelle liegt, und zusätzlich mit einer hinterlegten Fläche, damit die günstigen Blöcke schon aus dem Augenwinkel zu erkennen sind.

Darüber stehen drei Zahlen für heute: der **aktuelle Preis**, der **Durchschnitt ohne die drei teuersten Stunden** und deine **Günstig-Schwelle** samt der Anzahl von Stunden, die heute darunter liegen. Es sind dieselben Zahlen, die auch als Sensoren in Home Assistant ankommen — der Block und deine Automation sprechen also über dasselbe.

**Was du wissen solltest:**

- Die Preise für morgen gibt die Auktion erst **gegen 13 Uhr** frei. Vorher siehst du nur heute — und darunter steht, warum.
- **Jeder Tag hat seine eigene Schwelle.** Ein gemeinsamer Durchschnitt über beide Tage hätte an einem teuren Tag gar keine günstige Stunde ausgewiesen.
- Es sind **Börsenpreise, netto** — ohne Steuern, Abgaben und Netzentgelte. Dein Lieferant rechnet andere Beträge ab; für die Frage, *welche* Stunde die günstige ist, zählt der Verlauf.
- Der Block braucht **keine eingerichteten Sensoren**. Er erscheint auch, wenn die Live-Seite sonst noch „Keine Live-Daten verfügbar" meldet — nur die Koordinaten deiner Anlage müssen gepflegt sein.
- Die **Günstig-Schwelle** stellst du selbst ein (Standard: 10 % unter dem Durchschnitt). ⚠ **0 % schaltet sie nicht ab**, sondern legt sie genau auf den Durchschnitt.

> eedc zeigt dir die Preise — **was du damit machst, bleibt deine Entscheidung**. Ladefenster, Entlade-Sperren und Batterie-Strategien baust du weiterhin selbst in Home Assistant.

### Cockpit → Tag zeigt den Ladezustand des Speichers

Im Speicher-Block der Tagessicht standen bisher Ladung, Entladung, Wirkungsgrad und Vollzyklen — aber nicht der **Ladezustand**. Den gab es nur, wenn man ihn sich in der Stundenwerte-Tabelle als Spalte „SoC" einblendete.

Jetzt steht er als eigene Kachel im Block: der Stand am **Ende** des Tages, darunter die **Spanne**, zwischen der der Speicher an diesem Tag geschwungen ist — also etwa „64 %, Spanne 12–98 %". Am laufenden Tag ist „Ende" die zuletzt aufgezeichnete Stunde; fehlen die letzten Stunden noch, wird daraus **kein** Ladestand von 0 % gemacht.

Den Ladezustand gibt es bewusst **nur in der Tagessicht**: Er ist ein Bestand, kein Fluss. Über einen Monat gemittelt ergäbe er keine sinnvolle Aussage, deshalb taucht er in *Monat* und *Jahr* nicht auf.

> **Der Block ist eingeklappt** und steht unter den Kennzahlen. Seine Kopfzeile nennt schon ohne Aufklappen geladene kWh, Vollzyklen und Wirkungsgrad. *(Anregung aus dem Forum-Thread zu v4.0.0)*

### Cockpit → Monat geht auf dem laufenden Monat auf

Bisher stand beim Aufschlagen der Monats-Sicht immer der neueste Monat da, für den es einen gepflegten Abschluss gibt — bei laufender Pflege also der **Vormonat**. Wer wissen wollte, wie der aktuelle Monat steht, musste ihn jedes Mal selbst in der Monatsleiste anklicken. *Cockpit → Tag* und *Cockpit → Jahr* öffnen längst auf dem Aktuellen; die Monats-Sicht war die Ausnahme.

Jetzt öffnet auch sie den **laufenden** Monat — mit einer Einschränkung, und die ist Absicht:

- **Ist noch ein Monatsabschluss offen**, bleibt alles beim Alten: die Sicht geht auf dem jüngsten Monat auf, für den Werte gepflegt sind. Dort beginnt der Weg zum offenen Abschluss, und der Knopf „Abschluss starten" steht direkt daneben. Es wäre wenig hilfreich, in den laufenden Monat zu springen und den offenen Abschluss aus dem Blick zu verlieren.
- **In einen Monat nach dem laufenden** springt die Sicht nie.

Bei der Gelegenheit wurde die Frage „ist überhaupt noch etwas offen?" richtiggestellt: Sie hieß in dieser Sicht bisher „ist der jüngste gepflegte Monat älter als der Vormonat?" — ein **fehlender Monat mitten in der Historie** fiel damit durch, obwohl der Hinweis unten in der Status-Fußzeile ihn längst nennt. Beide antworten jetzt gleich. Merken wirst du das nur, wenn du eine solche Lücke hast: dann steht der Knopf „Abschluss starten" da, wo er vorher fehlte.

> Über die Monatsleiste erreichst du weiterhin jeden Monat; ein Direktsprung aus *Cockpit → Jahr* landet unverändert auf dem angeklickten Monat. *(coolxmad, [#353](https://github.com/supernova1963/eedc-homeassistant/issues/353))*

### Die Börsenpreise der Nachtstunden gehörten dem falschen Tag — behoben

Wenn du dir auf der Live-Seite den Tagesverlauf mit der Strompreis-Linie angesehen hast, ist dir vielleicht aufgefallen, dass die Preislinie erst **um 2 Uhr** beginnt. Und wer nachts genauer hingeschaut hat, sah dort ab dem frühen Nachmittag Zahlen stehen, die gar nicht zu diesem Tag gehörten — es waren die des **nächsten** Tages.

**Woran es lag:** eedc holt die Börsenpreise stundenweise ab und hat dabei einen Tag angefragt, der von Mitternacht bis Mitternacht **UTC** läuft — also von 2 Uhr bis 2 Uhr deiner Zeit. Die Antwort hat es aber nach deiner Uhr einsortiert. Die ersten ein bis zwei Stunden des Tages fielen damit heraus, und ihre Plätze belegten die ersten Stunden von morgen. Weil am Ende trotzdem 24 Werte dastanden, sah alles vollständig aus.

**Das betraf mehr als die Anzeige.** Auf derselben Preisreihe stehen die HA-Sensoren für Preis-Rang, günstige Stunden, aktuellen Preis und Abstand zum Durchschnitt — und die stündliche Mitschrift, aus der später der Tagesdurchschnitt und der effektive Ladepreis deines Speichers entstehen.

**Jetzt gilt: ein Tag ist der Tag der Strommarkt-Zeitzone.** Abfrage und Zuordnung kommen aus derselben Uhr — unabhängig davon, in welcher Zeitzone dein Container läuft. Auch die beiden Umstellungstage stimmen: Ende März hat der Tag 23 Stundenpreise, Ende Oktober behält er die erste seiner beiden Zwei-Uhr-Stunden.

⚠ **Was sich an deinen Sensorwerten ändert:** Rang, Anzahl günstiger Stunden, aktueller Preis und Abstand zum Durchschnitt rechnen ab jetzt mit den richtigen Nachtpreisen. Da Durchschnitt und Günstig-Schwelle über alle Stunden eines Tages gebildet werden, kann sich dadurch auch die Bewertung einzelner Tagesstunden verschieben. Wer nachts zwischen 0 und 2 Uhr auf den aktuellen Preis reagiert, bekommt jetzt den Preis der Stunde, in der er tatsächlich ist.

**Schon gespeicherte Tage bleiben, wie sie sind.** eedc fasst deine Historie nicht von selbst an. Wenn du sie berichtigen möchtest, rechne die betroffenen Tage unter *Einstellungen → Daten* mit **„Mehrere Tage neu aggregieren"** neu (in Schüben zu je höchstens 31 Tagen).

### Meine Tageswerte fangen erst bei der Installation an — jetzt holt eedc die Historie selbst

Wenn du eedc als eigenen Container betreibst und über einen Long-Lived-Token mit Home Assistant verbunden bist, gab es bisher eine unsichtbare Grenze: eedc kam **nicht** an die Langzeitstatistik von HA. Tageswerte baute es sich deshalb nur aus eigenen Messungen im 5-Minuten-Takt — also ab dem Tag der Installation vorwärts. *Cockpit → Tag* blieb für alles davor leer, der Voll-Backfill war gesperrt, und „Lücken aus HA-LTS nachfüllen" in der Reparatur-Werkbank ging nicht.

Der bisherige Rat war, das HA-Konfigurationsverzeichnis in den eedc-Container einzuhängen. Das setzt aber voraus, dass beide auf **demselben Rechner** laufen und HA gerade läuft — und wer MariaDB als Recorder nutzt, kam damit gar nicht weiter.

**Jetzt holt eedc die Statistik über dieselbe Verbindung, über die es ohnehin schon die aktuellen Sensorwerte liest.** Du musst dafür nichts einrichten: Ist deine HA-Verbindung eingetragen, ist die Historie da. Läuft eedc als Add-on oder hast du die Datenbank eingehängt, bleibt alles wie bisher — dieser Weg ist etwas schneller und wird weiter bevorzugt.

**An deinen Zahlen ändert sich nichts.** Es sind dieselben Werte aus derselben Statistik, nur anders abgeholt; wir haben beide Wege an einer echten Anlage nebeneinander gemessen und keinen einzigen Unterschied gefunden.

**Ein Punkt bleibt:** Weiter zurück als Home Assistant selbst kann auch dieser Weg nicht. Die Langzeitstatistik beginnt, wenn du den Sensor einrichtest. Für die Jahre davor ist der Datei-Import (CSV/Excel) der richtige Weg.

### Läuft eedc in einer anderen Zeitzone als Home Assistant? Der Daten-Checker sagt es dir

Ein Docker-Container läuft auf **UTC**, wenn man ihm nichts anderes sagt — egal, wie der Rechner eingestellt ist. Für eedc heißt das: Der Tag endet um 22:00 statt um Mitternacht, und die letzten beiden Stunden landen im nächsten Tag. Das betrifft alle Tageswerte, von *Cockpit → Tag* bis zum Tagesabschluss.

Das Tückische daran: Man sieht es nicht. Die Zahlen wirken plausibel, sie stehen nur am falschen Tag.

**Der Daten-Checker prüft das jetzt** und meldet eine Abweichung unter *Zeitzone – Abweichung zu Home Assistant*. Er vergleicht dabei den Zeitabstand, nicht den Namen der Zeitzone — wer in Wien oder Zürich wohnt, bekommt keine Meldung, obwohl seine Zeitzone anders heißt als Berlin.

Was zu tun ist, steht im Befund: **Als Add-on** übernimmt eedc die Zeitzone von Home Assistant, ein Neustart des Add-ons genügt. **Im eigenen Container** setzt du `TZ=Europe/Berlin` (bzw. deine Zeitzone) und startest ihn neu — in der mitgelieferten `docker-compose.yml` ist das bereits eingetragen. Ohne Home-Assistant-Verbindung meldet sich die Prüfung nicht: Dann gibt es nichts zu vergleichen.

Bereits gespeicherte Tage repariert das nicht von selbst — die kannst du danach über *Einstellungen → Datenverwaltung* neu berechnen lassen.

### Nachts zeigte eedc den falschen Tag — behoben

Wer zwischen Mitternacht und 2 Uhr in den **Prognosen-Vergleich** geschaut hat, sah dort zwei Kalendertage mit **exakt denselben Zahlen** — in allen drei Spalten, OpenMeteo, eedc und Solcast. Die Zeile für „heute" trug das Datum von gestern, aber die Werte von heute, und der heutige Tag stand daneben gleich noch einmal.

**Woran es lag:** Der Browser hat das Datum in der Weltzeit UTC gebildet statt in deiner Zeitzone. In Mitteleuropa ist das zwischen 00:00 und 02:00 Uhr (im Winter 00:00–01:00) noch der Vortag — während eedc im Hintergrund längst mit dem neuen Tag rechnet. Ab 2 Uhr stimmten beide wieder überein, und tagsüber war nichts zu sehen. Genau deshalb hat es so lange gedauert, das zu finden.

**Es betraf mehr als diese eine Ansicht.** In demselben Zeitfenster:

- Der Knopf **„Tag neu berechnen"** hat *gestern* neu berechnet — und die Rückmeldung „0 von 24 Stunden mit Daten" bezog sich dann auf den falschen Tag.
- Die **Tagesleiste** markierte den Vortag als „heute".
- **Cockpit → Tag** öffnete auf gestern.
- Eine Komponente, die du **zum heutigen Tag stillgelegt** hast, galt noch als aktiv.
- Ein **Stromtarif, der heute beginnt**, galt noch nicht — der abgelöste noch.

Alle zehn Stellen rechnen jetzt mit deiner lokalen Uhr, über eine gemeinsame Funktion. Ein neuer Prüflauf in unserem Entwicklungs-Werkzeug sorgt dafür, dass die nächste Stelle diesen Fehler nicht wiederholen kann.

> **Danke fürs Dranbleiben.** Der Fehler ist zweimal gemeldet worden — beim ersten Mal haben wir ihn für einen harmlosen Zufall gehalten. Erst die Screenshots aus der Nacht haben gezeigt, dass es keiner war.

### Börsenpreis: „ist der Strom gerade teurer als der Tagesschnitt?" ist jetzt ein Sensor

Wer eine Batterie an einem dynamischen Tarif fährt, will oft genau eine Auskunft: **liegt der Preis dieser Stunde über oder unter dem Tagesdurchschnitt?** Nur entladen, wenn Strom teuer ist, und billige Stunden zum Nachladen nehmen — das spart die Verluste des Umwegs über die Batterie.

Diese Auskunft gab eedc bisher nicht heraus. Der Export lieferte nur die fertige Bewertung: den Rang der laufenden Stunde und die Anzahl günstiger Stunden. Der **Preis selbst** und der **optimierte Durchschnitt**, auf den sich die Günstig-Schwelle bezieht, blieben drinnen — obwohl eedc beide längst ausrechnet.

**Drei neue Sensoren liefern sie jetzt:**

| Sensor | Was er sagt |
|---|---|
| *Börsenpreis aktuell* | Der Day-Ahead-Preis dieser Stunde in ct/kWh |
| *Börsenpreis Ø ohne Peaks* | Der Tagesdurchschnitt ohne die 3 teuersten Stunden — die Bezugsgröße der Günstig-Schwelle |
| *Börsenpreis-Abstand zum Ø* | Wie weit der aktuelle Preis davon entfernt ist: **negativ = billiger**, positiv = teurer |

Damit ist „nur entladen, wenn der Strom teurer ist als der Schnitt" eine Bedingung auf einen Zahlenwert (`> 0`) — kein Template nötig. Und wer feiner steuern will, staffelt nach der Stärke: erst ab +20 % entladen, unter −20 % nachladen.

Dazu trägt das Rang-Profil am Sensor *Börsenpreis-Rang* jetzt auch die **Stundenpreise** selbst. Bisher stand dort je Stunde nur ein Rang — eine eigene Schwelle oder ein eigenes Zeitfenster ließ sich daraus nicht rechnen, obwohl die Sensor-Referenz das anbot.

> **eedc gibt weiterhin keine Lade-Strategie vor.** Es liefert die Werte, auf die deine Automation hört — was damit geschieht, entscheidest du.

### ⚠ „Günstige Stunden" zählt jetzt richtig — bitte einmal deine Automationen prüfen

Die Sensoren *Günstige Stunden*, *… Tag* und *… Nacht* waren bei **5 je Fenster gedeckelt**. Lagen sieben Nachtstunden unter der Günstig-Schwelle, meldeten sie trotzdem fünf.

Als Anzeige ging das durch. Als **Divisor** nicht: Wer seine Ladeleistung aus „Energiemenge ÷ günstige Stunden" rechnet, bekam einen zu kleinen Nenner und damit eine zu hohe Leistung.

**Ab jetzt zählen die drei Sensoren, was ihr Name sagt** — jede Stunde unter der Schwelle. Der Sensor *Börsenpreis-Rang* bleibt unverändert bei 1–5 bzw. 99, denn er beantwortet eine andere Frage („gehört diese Stunde zu den fünf billigsten ihres Fensters?").

**Was du tun solltest:** Wenn du einen der drei Zähler in einer Automation verwendest, sieh dir deine Schwellenwerte einmal an. Im Verlauf in Home Assistant wirst du an der Umstellung einen einmaligen Sprung nach oben sehen — das ist die Korrektur, kein Messfehler.

Nebenbei richtiggestellt: Bei einer Günstig-Schwelle von **0 %** stand in der Oberfläche „schaltet die Schwelle ab, dann zählen wieder die 5 günstigsten". Das hat eedc nie getan — bei 0 % liegt die Schwelle **genau auf** dem Tagesdurchschnitt, günstig ist alles darunter. Der alte Deckel hat den Unterschied verdeckt.

### Deye/Solarman-Import: jetzt geht er wirklich

Mit v4.0.9 hatten wir zwei Ursachen behoben, an denen der Deye/Solarman-Cloud-Import scheiterte — die fehlende Auswahl der Server-Region und einen falsch aufgebauten Autorisierungs-Kopf. Beides war richtig, und der Import ging trotzdem nicht.

Der Melder hat daraufhin den Anmelde-Aufruf selbst gegen Solarman gefahren und uns die Antwort danebengelegt. Damit war die Sache klar: **Die Anmeldung klappt, eedc hat den Zugriffsschlüssel in der Antwort nur an der falschen Stelle gesucht** — eine Ebene zu tief. Herausgekommen ist die Meldung „Antwort enthielt keinen access_token", obwohl er sehr wohl da war.

Und weil dieser Schlüssel für jeden weiteren Aufruf gebraucht wird, konnten auch die beiden Korrekturen aus v4.0.9 nie greifen. Sie waren nicht falsch — sie kamen nie an die Reihe.

**Wenn du Deye/Solarman nutzt:** Trag deine Zugangsdaten wie gewohnt ein und starte den Verbindungstest neu. Änderungen an deiner Konfiguration sind nicht nötig.

### Live-Verlauf, Solcast und der kW/kWh-Test waren im Container stumm

Fünf Funktionen waren fest an den Add-on-Betrieb gebunden und meldeten sich bei einer Token-Verbindung einfach als „nicht verfügbar", obwohl die Verbindung stand: der **Live-Tagesverlauf**, die **Solcast-Anbindung**, die Prognose-Erkennung, die **Ladestands-Historie deines Speichers** und die Prüfung des Daten-Checkers auf **vertauschte Leistungs- und Energie-Sensoren**.

Der letzte Punkt war der ärgerlichste: Genau die Verwechslung, kW statt kWh zuzuordnen, wurde ausgerechnet dort nicht geprüft, wo sie am häufigsten passiert. Alle fünf arbeiten jetzt auch mit einer Remote-Verbindung.

> **Nachtrag (11.08.2026):** Dieser letzte Satz stimmte so nicht. Hergestellt war die Verbindung darunter, aber vier der fünf Funktionen fragten davor weiterhin nach der Betriebsart und kamen deshalb nie bei ihr an — tatsächlich remote arbeitete nur der kW/kWh-Test. Behoben ist das erst mit der Version danach (siehe oben, *„Docker mit HA-Token: die Tageswerte kommen jetzt an"*).

### „Die TagesZusammenfassung vom ? aus unbekannt" — diese Meldung gibt es nicht mehr

Wer eedc frisch eingerichtet hatte, bekam im Daten-Checker einen Hinweis mit **Fragezeichen und „unbekannt"** darin. Er war für einen anderen Zustand gedacht — nämlich dafür, dass schon aggregierte Tage noch aus einer älteren Quelle stammen. Wenn es überhaupt noch **keine** Tageswerte gab, passte er nicht und schickte dich auf die Suche nach einer falschen Datenquelle.

Jetzt steht dort **„Noch keine Tageswerte aggregiert"** — mit dem, was tatsächlich hilft: kurz abwarten (die Aggregation läuft stündlich), die **kWh-Zeilen** unter *Einstellungen → Datenquellen* belegen (nicht nur die Watt-Zeilen), oder zurückliegende Tage über *„Lücken aus HA-LTS nachfüllen"* in der Reparatur-Werkbank holen.

### Meine Monatsleiste zeigte nur den laufenden Monat — jetzt stehen alle drin

Wer eedc mit **Monatsabschlüssen oder importierter Historie** pflegt und keine Tagesdaten aus Home Assistant hat, bekam in *Cockpit → Monat* links nur einen einzigen Eintrag angeboten: den laufenden Monat. Die Sicht daneben zeigte trotzdem einen abgeschlossenen Monat mit allen Werten — der Monat, den man gerade ansah, war in seiner eigenen Auswahlliste nicht zu finden.

Grund war, dass die Leiste ihre Liste aus einer **anderen Quelle** las als die Sicht: sie kannte nur Monate mit **Tagesdaten**, nicht deine gepflegten **Monatsdaten**. Jetzt liest sie beides und zeigt alles, was es gibt — egal ob ein Monat aus dem Monatsabschluss, aus einem Import oder ausschließlich aus Tageswerten stammt.

**An deinen Zahlen ändert sich nichts**, nur die Auswahl ist vollständig. Und der Umweg über *Auswertungen → Tabelle*, um ältere Monate überhaupt zu erreichen, entfällt.

*Gemeldet von kaba-kakao im Forum.*

### „Keine Daten für diesen Tag" — jetzt steht dabei, warum

In *Cockpit → Tag* stand für einen Tag ohne Werte ein einziger Satz: „Für diesen Tag liegen keine Daten vor. Wähle einen Tag mit Messwerten." Das half nicht weiter — und klang so, als hättest du dich beim Tag vertan. Meistens hattest du das nicht: Die Datumsauswahl gibt schon ab dem ersten Tag deines ältesten Monats frei, deine Tageswerte fangen aber oft später an. An einer echten Anlage sind das 30 Tage, die sich anwählen lassen und immer leer bleiben.

**Jetzt sagt die Sicht, was los ist** — je nach Fall: Der Tag liegt **vor der Inbetriebnahme** deiner Anlage · an ihm war **kein kWh-Zähler zugeordnet** · der Tag **wurde nie ausgewertet, Home Assistant hat die Werte aber noch** · **auch Home Assistant hat für diesen Tag nichts** · der Tag **läuft noch**.

**Der Knopf „Tag nachrechnen" erscheint nur da, wo er auch etwas holt** — also im dritten Fall. Liegt der Tag vor deiner Inbetriebnahme oder hat Home Assistant selbst nichts aufgezeichnet, gibt es nichts nachzurechnen; dann steht das offen da, statt dir einen Knopf hinzustellen, der nichts bewirkt. Fehlt eine Zuordnung, führt der Weg direkt zu *Einstellungen → Datenquellen*.

Kleiner Nebeneffekt: Hast du in der Tagessicht **alle** Anzeigen geparkt, stand dort ebenfalls „Keine Daten für diesen Tag" — obwohl die Daten da sind und nur im Papierkorb liegen. Auch das sagt eedc jetzt richtig.

---

## v4.0.9 — Der laufende Monat zählt nur seine Tage · jede PV-Zahl nennt ihre Herkunft (August 2026)

### Wo kann ich die Kopplung meines Speichers einstellen? Ab jetzt: in der Investitionspflege

**Betrifft dich das?** Alle mit einem **Batteriespeicher**, besonders wenn er **AC-gekoppelt an
einem Hybrid-Wechselrichter** hängt oder **DC-gekoppelt ohne** dass du den Wechselrichter als
eigene Komponente erfasst hast.

Bis hierher hat eedc die Kopplung nicht *gewusst*, sondern *geraten* — und zwar an genau einer
Angabe: Ist dem Speicher ein Wechselrichter zugeordnet? Dann DC. Sonst AC. Für die meisten Anlagen
trifft das zu; für zwei ganz normale Bauformen nicht:

- **AC-Speicher am Hybrid-Wechselrichter** — sobald du ihn zuordnest, galt er als DC-gekoppelt.
- **DC-Speicher ohne erfassten Wechselrichter** — er galt als AC-gekoppelt.

**Was neu ist:** In *Einstellungen → Investitionen → Speicher bearbeiten* steht das Feld
**„Kopplung"** mit drei Möglichkeiten:

| Auswahl | Bedeutung |
| --- | --- |
| **Automatisch (aus der Zuordnung)** | Vorbelegung — eedc leitet ab wie bisher und schreibt dir dazu, **was** dabei herauskommt |
| **AC-gekoppelt** | Der Speicher hat einen eigenen Batterie-Wechselrichter |
| **DC-gekoppelt** | Der Speicher hängt gleichstromseitig am (Hybrid-)Wechselrichter |

Im **Komponenten-Hub** steht die Kopplung als eigene Zeile neben der Zuordnung — und wenn du nichts
gepflegt hast, sagt sie das auch, statt eine Angabe zu behaupten.

**Ändert das meine Zahlen?** Nein, und das ist Absicht. Ob dein Speicher in der Wirtschaftlichkeit
**als Teil des PV-Systems** oder **eigenständig** gerechnet wird, entscheidet weiterhin allein die
**Zuordnung** zum Wechselrichter — die Ersparnis selbst rechnet eedc für beide Bauformen gleich.
Du kannst einen AC-Speicher also korrekt eintragen, **ohne** dass er aus deinem PV-System fällt.

**Wofür die Angabe gut ist:** Sie sagt, **wo** Ladung und Entladung gemessen werden. Das stand
bisher nirgends — und deshalb waren ein Zähler direkt an der Batterie (DC) und einer hinter dem
Batterie-Wechselrichter (AC) **beide** richtig, obwohl sie verschiedene Zahlen liefern:
dazwischen liegt der Wandlungsverlust. Wer Ladung von der einen und Entladung von der anderen
Seite erfasst — bei Cloud-Werten mancher Hersteller ist das der Normalfall —, bekommt einen
Wirkungsgrad, der die Messstelle beschreibt und nicht den Speicher. Die Feldbeschreibungen von
**Ladung** und **Entladung** nennen die Messstelle jetzt und verlangen für beide **dieselbe Seite**.

*(#351 — gemeldet von JayJay im Forum-Thread zu v4.0.0)*

### Ein gerechneter PV-Wert gibt sich nicht mehr als Messung aus

**Betrifft dich das?** Alle mit **mehreren PV-Strings oder mehreren Speichern**, die ihre
Monatswerte über einen **Import** (CSV-Backup, Portal, eigener Import) oder über den
**Monatsabschluss mit Geräte-Connector bzw. Cloud-Import** pflegen.

Hat eedc für einen Monat nur den **Gesamtwert** der Anlage, teilt es ihn nach Nennleistung auf die
Strings auf — beim Anzeigen, gekennzeichnet als „geschätzt (kWp-Anteil)". Das ist so gewollt.
Zwei Wege haben eine solche Aufteilung aber **gespeichert**, und danach war sie von einer echten
Messung nicht mehr zu unterscheiden.

**Was das anrichtete:**

- Die String-Sichten kürten einen **„besten" und einen „schwächsten String"** — aus Zahlen, die
  rechnerisch immer im Verhältnis der Nennleistung stehen. Die Rangfolge sagte also nichts über
  die Dächer aus. Die Sperre, die genau das verhindern soll, sah keinen Grund einzugreifen.
- Der **Daten-Checker meldete den Monat grün** („PV-Erzeugung vollständig gemessen"), obwohl kein
  einziger String gemessen hatte.

Bei ungleich ausgerichteten oder verschatteten Dächern liegt so eine Aufteilung schnell zweistellig
neben der Wirklichkeit — und wanderte unmarkiert in Auswertungen, Berichte und den
Community-Vergleich.

**Jetzt** merkt sich eedc am Wert, dass er gerechnet ist. Die Anzeige stuft ihn als **verteilt**
ein: kein Ranking, Kennzeichnung „geschätzt (kWp-Anteil)", und der Daten-Checker sagt „über
kWp-Anteil geschätzt" statt „vollständig gemessen".

**Was sich nicht ändert:**

- **Die Zahl bleibt, wie sie ist** — es geht um ihre Herkunft, nicht um ihren Wert.
- Wer **einen** String bzw. **einen** Speicher hat, merkt nichts: dort geht der Gesamtwert
  unverzerrt an ein Gerät, und das ist eine Messung.
- **Rückwirkend** lässt sich das nicht heilen: bei bereits gespeicherten Werten steht dieselbe
  Herkunft für „echt gemessen" und „verteilt", die beiden sind nachträglich nicht trennbar. Die
  Kennzeichnung greift ab dem nächsten Import bzw. Monatsabschluss.

Dasselbe gilt für **Speicher**, deren Lade- und Entladewerte nach Kapazität aufgeteilt werden.

---

### Solarman-Cloud-Import: die Server-Region ist wählbar — und Fehler sagen, was los ist

**Betrifft dich das?** Alle mit einem **Deye**-Wechselrichter, die historische Monatsdaten über
den **Solarman**-Cloud-Import holen wollen.

Solarman betreibt **zwei getrennte Wolken**: eine chinesische und eine internationale. Wer sich
unter `globalhome.solarmanpv.com` anmeldet, hat sein Konto auf der internationalen — und genau die
hat eedc bisher nie gefragt. Die Adresse stand fest im Code, und zwar auf der chinesischen Seite;
ein europäisches Konto existiert dort schlicht nicht, der Verbindungstest brach ab. **Olli
(OliS2811) hat das gemeldet und die Ursache gleich mitgeliefert.**

Jetzt gibt es im Cloud-Import ein Feld **„Server-Region"** mit „Global / Europa" (Vorauswahl) und
„China" — dasselbe Feld, das Anker, EcoFlow, Sungrow und Huawei längst haben.

**Zwei Dinge kamen beim Nachmessen dazu:**

- Der **Anmelde-Nachweis** ging in einer Form raus, die Solarman nicht akzeptiert (ein fehlendes
  Schlüsselwort im Kopf der Anfrage). Der Zugang wurde also korrekt geholt und jeder Abruf danach
  trotzdem abgelehnt — **auf beiden Regionen**. Wer den Solarman-Import bisher erfolglos versucht
  hat, war nicht falsch eingerichtet.
- **Fehlermeldungen nennen jetzt den Grund.** Bisher stand bei jedem Problem derselbe Satz
  („Bitte appId, appSecret, E-Mail und Passwort prüfen"), egal ob der Server nicht erreichbar war,
  die Anlagen-ID nicht passte oder das Konto auf der anderen Region lag. Jetzt steht die Antwort
  von Solarman im Klartext dabei, samt angesprochener Adresse — und bricht ein Import ab, bevor
  ein einziger Monat geholt ist, sagt er das, statt „keine Daten gefunden" zu melden.

**Noch nicht mit einem echten Konto bestätigt** — der Provider bleibt als „ungetestet"
gekennzeichnet, bis eine erfolgreiche Einrichtung zurückgemeldet ist.

→ [Einstellungen-Handbuch](HANDBUCH_EINSTELLUNGEN.md) · *(#349)*

### Solcast: der Verlauf für morgen ist der von morgen

**Betrifft dich das?** Alle, die **Solcast** als Prognosequelle nutzen — über die HA-Integration
oder mit eigenem API-Key.

Die **Tagesmengen** von Solcast stimmten immer. Was fehlte, war die **Form** des Tages: Der
Stundenverlauf für morgen (*Cockpit → Aussicht*) war in Wahrheit der von **heute**, hochgerechnet
auf die morgige Tagesmenge. Ein Tag mit Nebel am Morgen und Sonne am Nachmittag sah damit aus wie
der Vortag — nur höher oder flacher. eedc hat das nie behauptet zu wissen (ein Hinweis stand
darunter), nötig war es aber auch nicht: **Rainer hat belegt**, dass die HA-Integration für morgen
ein **eigenes** Detailprofil mitliefert, und der API-Zugang liefert ohnehin sieben Tage am Stück.

Jetzt bekommt **jeder Tag, für den Solcast Stundenwerte liefert, seinen eigenen Verlauf**. Wo die
Quelle nur die Tagesmenge kennt (je nach Integration die weiter entfernten Tage), bleibt es bei der
Näherung — und der Hinweis steht dann auch nur noch **dort**. Ein zusätzlicher Abruf entsteht
nicht; die Daten waren schon in der Antwort.

Zweite sichtbare Stelle: In *Auswertungen → Prognose* stammen die **Vormittag/Nachmittag**-Werte
der Solcast-Spalte für morgen jetzt aus Solcast selbst. Vorher wurden sie aus der
**OpenMeteo**-Verteilung geschätzt — die Solcast-Spalte trug an dieser Stelle also die Form einer
anderen Quelle.

→ [Prognosen-Handbuch](HANDBUCH_PROGNOSEN.md) · *(#357)*

### Prognosen-Vergleich auf dem Handy: Karten statt „bitte Desktop verwenden"

**Betrifft dich das?** Alle, die *Auswertungen → Prognose* auf dem Smartphone öffnen.

Drei der vier Tabellen dort — die Kopf-Matrix mit Heute/Morgen/Übermorgen, das
**Genauigkeits-Tracking** und der **7-Tage-Vergleich** — zeigten auf schmalen Bildschirmen **keine
Daten**, sondern die Aufforderung, das Gerät zu drehen oder einen Desktop zu benutzen. Beim Drehen
kam der nächste Hinweis: „Auflösung zu gering". Die Zahlen waren am Telefon also gar nicht
erreichbar.

Jetzt steht dort **je Tag eine Karte** mit den Quellen untereinander — dieselbe Darstellung, die
die String-Übersicht, das T-Konto und die Komponenten-Finanzen auf schmalen Bildschirmen schon
lange nutzen. **Auf dem Desktop ändert sich nichts.**

Kleinigkeit am Rande: Die relative Abweichung ist nach oben begrenzt. An einem Ausfalltag
(0,2 kWh gemessen gegen 5,0 kWh Prognose) stand dort „2400 %"; jetzt steht „> 999 %" — die
kWh-Zahl daneben sagt ohnehin, wie groß der Fehler war.

### Erträge je Dachfläche und je Balkonkraftwerk — jetzt auch tagesgenau

**Betrifft dich das?** Alle mit **mehreren** PV-Strings oder mehreren Balkonkraftwerken, bei denen
jedes Gerät einen **eigenen Ertragssensor** hat.

Monats- und Jahreswerte je String gab es schon (*Auswertungen → Prognose*, Komponenten-Hub,
Jahresbericht). Für einen **einzelnen Tag** ließ sich die Erzeugung dagegen nicht auftrennen —
obwohl eedc die Werte je Gerät stündlich mitschreibt. Rainer hat gefragt: „welchen Ertrag hat mein
BKW im Vorgarten, mein Süd-Ost-Dach, mein Nord-West-Dach **täglich** gebracht?" Zwei Stellen
beantworten das jetzt:

- ***Cockpit → Tag*** — der **Stundenverlauf** teilt die PV-Fläche in ihre Geräte auf (statt eines
  Blocks), und die **Stundenwerte**-Tabelle bekommt je Gerät eine Spalte hinter „PV".
- ***Auswertungen → Tabelle → Energieprofile*** — je Gerät eine Spalte **je Tag**, im
  Spalten-Picker unter **„Je Erzeuger"**. Mit Summenzeile, Vorjahresvergleich und CSV-Export wie
  jede andere Spalte; über einen Monat oder ein Jahr gelesen ergibt das die Tages-Historie je Dach.

Aufgeteilt wird **ab zwei Geräten** — bei einem einzigen wäre die Gerätespalte die Anlagenspalte.

**Und wenn ein Gerät keinen eigenen Sensor hat?** Dann bekommt es **keine** Spalte, sondern du
bekommst einen Hinweis, welches Gerät fehlt und wo du den Sensor zuordnest
(*Einstellungen → Datenquellen*). Auf Monatsebene füllt eedc solche Lücken notfalls nach
kWp-Anteil auf und schreibt „geschätzt" dazu — auf Tagesebene bewusst nicht: eine gerechnete Zahl
unter der Überschrift „Dach Süd" sähe aus wie eine Messung. Im Stundenverlauf steht der
ungedeckte Rest als eigene Fläche **„PV (übrige)"**, damit die Kurve weiter deine ganze Erzeugung
zeigt.

### Die String-Sicht zeigt deine Erträge auch ohne PVGIS-Prognose

**Betrifft dich das?** Alle, die *Auswertungen → Prognose* öffnen, **ohne** eine PVGIS-Prognose
abgerufen zu haben.

Bisher stand dort nur der Satz „Keine PVGIS-Prognose vorhanden" — und mit ihm verschwanden auch
alle Zahlen, die gar keine Prognose brauchen: deine **gemessenen** Erträge je String, ihr Anteil am
Gesamtertrag und der spezifische Ertrag in **kWh/kWp**, also genau die Kennzahl, mit der man zwei
Dächer vergleicht.

Jetzt steht die Sicht. Weg bleibt nur, was ohne Prognose keine Aussage hat: **SOLL, Abweichung und
Performance**. Der Hinweis bleibt oben stehen und sagt dir, wo du die Prognose abrufst
(*Einstellungen → PVGIS*). Wer eine Prognose hinterlegt hat, sieht keinen Unterschied.

### Im laufenden Monat vergleicht das SOLL nur die Tage, die schon vorbei sind

**Betrifft dich das?** Alle, die *Cockpit → Monat* oder *Cockpit → Jahr* im **laufenden** Monat
ansehen.

Die SOLL-Erfüllung setzt deinen Ertrag ins Verhältnis zu dem, was PVGIS für den Zeitraum erwartet.
PVGIS rechnet in **Monatssummen** — und die stand bisher auch dann voll im Nenner, wenn der Monat
gerade erst angefangen hatte. Am 4. August sah das an Gernots Anlage so aus:

| | zeigte | tatsächlich |
| --- | --- | --- |
| Cockpit → Monat (August) | **19 %** | 148 % — 264,8 kWh gegen die 179,1 kWh, die bis zum 4. zu erwarten waren |
| Cockpit → Jahr | **104 %** | 120 % — dieselbe Anlage kommt über Jan–Jul auf 119 % |

Am Monatsersten stand dort also praktisch eine Null für eine völlig gesunde Anlage — und in der
Jahres-Kachel zog der volle August-Nenner das ganze Jahr nach unten.

Ab jetzt zählt das SOLL im laufenden Monat nur die **abgelaufenen Tage**. Damit du die kleinere
kWh-Zahl richtig liest, schreibt eedc das Fenster dazu: **„anteilig · 4 von 31 Tagen"** — im
Tooltip der PV-Kachel und in der Kopfzeile des Bilanz-Blocks. Mit dem Monatsabschluss steht dort
wieder der volle Monat.

**Was sich nicht ändert:** abgeschlossene Monate, deine Historie und jedes Jahr, das nicht mehr
läuft. Dort waren Zähler und Nenner ohnehin deckungsgleich. Neu ist außerdem, dass ein Monat in
der **Zukunft** gar keine Erfüllungsquote mehr zeigt statt 0 % — er hat noch nicht stattgefunden.

### Überbelegung ist normal — und dein SOLL weiß das jetzt

**Betrifft dich das?** Alle, die **mehr Modulleistung als Wechselrichter-Leistung** installiert
haben — beim Balkonkraftwerk fast immer, auf dem Dach sehr häufig.

Mehr kWp Module an einen kleineren Wechselrichter zu hängen ist kein Fehler, sondern gängige
Auslegung: Du tauschst Ertrag in der Mittagsspitze gegen Ertrag am Morgen und am Abend. Die
PVGIS-Prognose rechnete bisher aber nur aus der **Modulleistung** und wusste von der Grenze deines
Geräts nichts. Was der Wechselrichter mittags abriegelt, stand trotzdem in deinem SOLL — und
tauchte im Vergleich mit dem IST als Minus auf, für das du nichts konntest.

Ab jetzt kappt eedc das SOLL **stündlich** an der Grenze deines Wechselrichters, so wie es die
Tagesprognose beim Balkonkraftwerk schon seit v4.0.4 tut. Die Grenze steht längst in deinen Daten:
beim Wechselrichter im Feld **„Max. Leistung (kW)"**.

**Wichtig, wenn mehrere Strings an einem Gerät hängen:** die Grenze gilt für ihre **Summe**, nicht
für jeden einzeln. Genau daran hing der ganze Effekt — an der Demo-Anlage (Süd 12 · Ost 5 ·
West 3 kWp an einem 10-kW-Gerät) erreicht **kein einzelner String** allein 10 kW, gemeinsam sind es
aber 1.227 kWh im Jahr, die das Gerät nie abgeben kann.

**Was du siehst:** Dein SOLL sinkt (an der Demo-Anlage −5,9 % im Jahr, im April −10 %, im Winter
gar nicht), SOLL-Erfüllung und Performance Ratio steigen entsprechend. **Deine IST-Werte ändern
sich nicht.** Hast du keine Wechselrichter-Leistung gepflegt, bleibt alles wie bisher — ohne
gepflegte Grenze kappt eedc nichts.

> ⚠️ **Du musst die Prognose einmal neu abrufen.** Deine gespeicherte PVGIS-Prognose ist ein
> Datensatz aus der Vergangenheit — eedc rechnet sie nicht nachträglich um, sonst würde sich eine
> gespeicherte Zahl still ändern. Unter *Einstellungen → Solarprognose* einmal **„Neue Prognose
> abrufen" → „Speichern & Aktivieren"**, dann trägt dein SOLL die Kappung. Deine bisherige
> Prognose bleibt in der Historie und lässt sich jederzeit wieder aktivieren.

> **Nebenbei:** Wenn du **nur ein Balkonkraftwerk** hast, bekommst du überhaupt zum ersten Mal ein
> PVGIS-SOLL. Bisher antwortete die Prognose mit „Keine PV-Module gefunden", obwohl dein BKW alles
> mitbringt, was PVGIS braucht. *(#354, #367)*
>
> **Nachtrag (August 2026):** Das galt nur für den **Jahresvergleich** gegen PVGIS. Die Blöcke
> *SOLL/IST pro PV-String* und *Mehrjahres-Performance* sowie der String-Abschnitt im
> Jahresbericht-PDF blieben leer und zeigten weiterhin „Keine PV-Module gefunden" — sie hängen an
> anderen Abfragen, die damals übersehen wurden. Ein Anwender hat das gemeldet; **behoben** im
> Abschnitt weiter oben auf dieser Seite.

### Daten-Checker: zwei Meldungen weniger, eine bessere

**Betrifft dich das?** Alle mit **Balkonkraftwerk** — und alle, die schon einmal über die Meldung
„PV-Module kWp stimmt nicht mit Anlagenleistung überein" gestolpert sind.

Diese Prüfung zählte das **Balkonkraftwerk in die Anlagenleistung** hinein. Ein BKW ist aber eine
eigene Anlage mit eigener MaStR-Registrierung und gehört dort nicht hinein — die Folge war eine
Warnung bei jedem BKW-Besitzer, ohne dass irgendetwas falsch gepflegt gewesen wäre. Und sie kannte
Überbelegung nicht, konnte dich also nur dazu bringen, falsche Zahlen einzutragen, damit Ruhe ist.

Sie ist ersetzt: eedc sieht sich jetzt das **Verhältnis von Modulleistung zu
Wechselrichter-Leistung** an und meldet erst, wenn es **mehr als das Doppelte** ist. Bis dahin ist
Überbelegung eine Entwurfsentscheidung (üblich 1,1–1,3, bei Ost/West bis etwa 1,5). Darüber ist
meist ein Tippfehler die Ursache — und die Meldung sagt dir, welcher: Steht in einem
„Leistung (kWp)"-Feld versehentlich die Leistung deines Wechselrichters?

**Merkregel:** Ins Feld **Anlagenleistung** und in die kWp-Felder deiner Strings gehört die
**Modulleistung** (Anzahl × Wp). Die Geräteleistung gehört zum Wechselrichter. *(#354)*

### Cockpit → Jahr: der Speicher bekommt eine eigene Auswertung

**Betrifft dich das?** Alle mit **Batteriespeicher**.

Bisher standen zum Speicher vier Kacheln da — Ladung, Entladung, Wirkungsgrad, Vollzyklen — und
für alles Weitere musstest du die Monate einzeln durchklicken. Unter dem Speicher-Abschnitt in
*Cockpit → Jahr* findest du jetzt den Block **„Speicher im Jahr"**: eine Zeile je Monat mit

| Monat | Ladung | Entladung | Vollzyklen | Solar-Anteil | Auslastung | Netto-Nutzen |
|---|---|---|---|---|---|---|

dazu eine Gesamtzeile und einen Vergleich **Sommer (Jun–Aug) gegen Winter (Nov–Feb)**.

**Zwei Spalten sind neu.** Die **Auslastung** setzt deine Entladung ins Verhältnis zu dem, was der
Speicher im Zeitraum überhaupt hergäbe (Kapazität × Tage). Anders als die Vollzyklen kannst du
sie zwischen Februar und Juli direkt vergleichen. Im laufenden Monat zählen dabei nur die schon
abgelaufenen Tage — sonst stünde am 3. eine Zahl, die mehr über das Datum sagt als über deinen
Speicher. Der **Netto-Nutzen** ist genau der Betrag, der auch im T-Konto desselben Monats steht.

**Wenn Felder leer bleiben.** Ohne gepflegte **Kapazität** stehen Vollzyklen und Auslastung auf
„—" statt auf 0: ein Speicher ohne Kapazitätsangabe ist ein *unbekannter*, kein ungenutzter. Der
Daten-Checker weist dich darauf hin. Trägst du deine **Netzladung** nicht ein, bleibt auch der
Solar-Anteil leer — eedc behauptet dann nicht einfach 100 % Sonne.

Das ist Phase 1 von [#358](https://github.com/supernova1963/eedc-homeassistant/issues/358). Die
Tiefe — SoC-Heatmap „hätte mehr Kapazität geholfen?" und der Sizing-Rechner — kommt später und
gehört dann in den Komponenten-Hub.

### Speicher: der Nutzen in Euro stimmt jetzt überall überein

**Betrifft dich das?** Alle mit Speicher — besonders, wenn du **aus dem Netz lädst** (Arbitrage).

Was dir dein Speicher einbringt, stand je nach Seite unterschiedlich da. Richtig ist der
**Spread**: die entladene Kilowattstunde ersetzt Netzbezug, hätte aber sonst Einspeisevergütung
gebracht — es zählt die Differenz. Das **T-Konto** in *Cockpit → Monat* und *→ Jahr* rechnete
dagegen mit dem vollen Strompreis und lag damit bei einem typischen Tarif (30/8 ct) **rund ein
Drittel zu hoch**; die ROI-Seite nannte für dieselbe Anlage die kleinere Zahl.

Im **Komponenten-Hub → Speicher** kam ein zweiter Punkt dazu: „Eigenverbrauchs-Ersparnis" und
„Arbitrage-Gewinn" werden dort addiert — der erste Posten enthielt aber auch die aus dem Netz
geladene Energie, die im zweiten noch einmal auftauchte. Dieselbe Kilowattstunde zählte doppelt.

Beides läuft jetzt über eine Rechnung, die deine Entladung nach Herkunft trennt. **Du siehst im
T-Konto einen niedrigeren, dafür stimmigen Beitrag** — er passt jetzt zur ROI-Seite. Lädst du
nicht aus dem Netz, ändert sich im Hub nichts.

Und: die **Vollzyklen** in der Cockpit-Übersicht zählten intern die Ladung statt der Entladung
(bei 80 % Wirkungsgrad 10,0 statt 8,0). Gesehen hat das bisher niemand — der Wert wurde nirgends
angezeigt. Mit der neuen Speicher-Tabelle wäre er sichtbar geworden, deshalb ist er mit korrigiert.

### Auswertungen → ROI: „wie weit bin ich?" steht wieder da

**Betrifft dich das?** Alle — besonders, wenn du eine **Wärmepumpe oder ein E-Auto** hast.

Die ROI-Seite sagte dir bisher nur, wie lange es *rechnerisch* noch dauert: „Amortisation in
9,2 Jahren", hochgerechnet aus einer prognostizierten Jahres-Einsparung. Die andere Hälfte der
Frage — **wie viel hat deine Anlage tatsächlich schon eingespielt?** — stand am Bildschirm
nirgends. Sie ist jetzt als zweite Kachel daneben:

> **Amortisations-Fortschritt · 40,0 %**
> noch 7.200 € · voraussichtlich 2030

Der Unterschied ist wichtig: Die linke Kachel ist ein **Modell**, die rechte eine **Messung** aus
deinen tatsächlich erfassten Erträgen. Welche du gerade liest, sagt dir das ⓘ-Symbol an der
Kachel.

**Was sich an deinen Zahlen ändern kann.** Beide Kacheln rechnen gegen deine **Mehrkosten** —
also gegen das, was eine Anschaffung *gegenüber ihrer Alternative* gekostet hat. Für die
Wärmepumpe und das E-Auto setzte eedc dafür bisher pauschale Annahmen ein: 8.000 € für eine
Gasheizung, 35.000 € für einen vergleichbaren Verbrenner — **auch dann, wenn du unter
„Anschaffungskosten Alternative" längst etwas anderes eingetragen hattest**. Genau dieses Feld
mahnt der Daten-Checker an. Ab jetzt wird es gelesen:

- **Du hast das Feld gepflegt** → deine Zahl zählt, nicht die Pauschale.
- **Du hast es nicht gepflegt** → es zählen die vollen Anschaffungskosten. eedc rät nicht mehr an
  deiner Stelle. Deine Amortisation sieht dadurch länger aus als vorher — sie entspricht jetzt
  den Daten, die tatsächlich da sind. Wenn dir das zu streng ist: das Feld nachtragen, dann
  stimmt es wieder.
- **PV, Speicher, Wechselrichter, Wallbox** → unverändert. Dort gibt es keine Alternative.

**Warum es diesen Block eine Weile nicht gab:** Er war beim Umbau auf die neue Oberfläche bewusst
weggelassen worden, weil zwei Amortisations-Zahlen nebeneinander leicht widersprüchlich wirken.
Beim Nachmessen zeigte sich, dass die eigentliche Ursache tiefer lag — es gab **drei**
verschiedene Investitionssummen im Programm, je nachdem welche Seite man aufschlug. Die sind
jetzt eine, und erst dadurch dürfen die beiden Kacheln nebeneinander stehen.


### Cockpit → Monat: der Netz-Ladeanteil zählte doppelt, wenn du Auto und Wallbox pflegst

**Betrifft dich das?** Wenn du **sowohl ein E-Fahrzeug als auch eine Wallbox** in eedc erfasst
hast. Wer nur eines von beidem pflegt, sieht keinen Unterschied.

Deine Wallbox misst den Strom **am Ladepunkt**, dein Auto meldet dieselbe Ladung **aus
Fahrzeugsicht**. Pflegst du beides, hast du **eine** Ladung mit zwei Messgeräten dokumentiert —
nicht zwei Ladungen. eedc weiß das und wählt überall genau eine der beiden Quellen aus (die
Wallbox, wenn sie Heimladung meldet, sonst das Fahrzeug).

An einer Stelle fehlte diese Regel: die Zeile **„Ladung · Netz-Anteil"** im Komponenten-Block
von *Cockpit → Monat* addierte beide Seiten einfach zusammen. Die Zahl lief von dort weiter in
die Jahres-Summe und — das ist der teure Teil — ins **T-Konto**, wo sie mit deinem Arbeitspreis
multipliziert als Kostenposition steht.

Am Demo-Datenbestand nachgestellt: über 25 Monate **5.976 statt 3.831 kWh**, also **56 % zu
viel**, in *jedem* Monat mit Ladung.

**Was du siehst:** einen niedrigeren, richtigen Netz-Anteil und entsprechend niedrigere
Ladekosten im T-Konto — dieselbe Zahl, die ROI-Sicht, Aussichten und die HA-Sensoren schon
vorher genannt haben.


### Werte aus der Zeit vor der Anschaffung zählen nicht mehr mit

**Betrifft dich das?** Wenn du Monatswerte **rückwirkend importiert oder nachgepflegt** hast —
etwa über den HA-Statistik-Import, der so weit zurückreicht, wie deine Langzeitstatistik geht.

Alle Auswertungen in eedc achten auf **Anschaffungs- und Stilllegungsdatum**: eine Wärmepumpe,
die du im April gekauft hast, taucht in den Monaten davor nicht auf. Der Komponenten-Block in
*Cockpit → Monat* war die letzte Stelle, an der dieser Filter fehlte — er nahm jede erfasste
Zeile seines Gerätetyps, ganz gleich ob das Gerät damals schon existierte.

Am Demo-Datenbestand standen dadurch vier Monate lang Heizwärme und Warmwasser einer
Wärmepumpe, die es zu der Zeit noch gar nicht gab; **3.400 kWh davon zählte die Jahres-Sicht ins
Jahr 2024**.

**Was du siehst:** In Monaten vor der Anschaffung (und nach einer Stilllegung) steht bei der
betroffenen Komponente jetzt „—" statt einer Zahl, und die Jahressumme fällt entsprechend
niedriger — und richtiger — aus. Hast du **kein** Anschaffungsdatum gepflegt, gilt das Gerät
unverändert als von Anfang an vorhanden; das ist dann der richtige Anlass, das Datum
nachzutragen.


### Keine Warnung mehr für den Stromverbrauch, den du selbst dazugebaut hast

**Betrifft dich das?** Wenn du eine **Wärmepumpe, ein E-Fahrzeug oder eine Wallbox**
angeschafft hast und der Daten-Checker dir seither erzählt, dein Netzbezug sei
verdächtig hoch.

Der Daten-Checker vergleicht jeden Monat mit demselben Monat im Vorjahr und meldet ab
dem Dreifachen. Für die **Einspeisung** kennt er dabei längst eine Ausnahme: hast du
zwischendurch PV zugebaut, erklärt der Ausbau den Sprung und die Prüfung setzt aus.
Für den **Netzbezug** fehlte dieses Gegenstück — dabei ist der Fall genauso eindeutig:
Wer im September eine Wärmepumpe einbaut, heizt im Januar mit Strom und sieht seinen
Netzbezug planmäßig auf ein Mehrfaches steigen. Der Daten-Checker meldete das Monat für
Monat, und es gab nichts zu korrigieren.

Jetzt gilt: **Ist zwischen den beiden verglichenen Monaten ein Verbraucher dazugekommen,
schweigt die Netzbezugs-Prüfung für dieses Monatspaar.** Als Verbraucher zählen
Wärmepumpe, E-Fahrzeug, Wallbox und alles unter *Sonstiges*, dem du die Kategorie
*Verbraucher* gegeben hast.

Drei Dinge, die dabei bewusst so bleiben:

- **Die Einspeisung wird davon nicht mit entschuldigt.** Ein Verbraucher-Zubau erklärt
  den Netzbezug, ein PV-Ausbau die Einspeisung — springt die jeweils andere Größe, wird
  sie unverändert gemeldet.
- **Ein Austausch ist kein Zubau.** Alte Wärmepumpe stillgelegt, neue angeschafft: die
  Anzahl bleibt gleich, also erklärt nichts den Sprung und die Warnung kommt weiterhin.
- **Ohne Anschaffungsdatum passiert nichts.** eedc kann den Zubau nur erkennen, wenn du
  bei der Komponente ein Anschaffungsdatum gepflegt hast. Steht dort nichts, gilt sie als
  von Anfang an vorhanden — dann ist die Meldung der richtige Hinweis, das Datum unter
  *Einstellungen → Investitionen* nachzutragen.

*Warum das kein Wegklick-Knopf geworden ist:* Ein Hinweis, den du nur noch abnicken
kannst, verstellt später den Blick auf einen echten Fehler. Wenn eedc eine Auffälligkeit
selbst erklären kann, gehört sie gar nicht erst gemeldet — genauso wurde 2026 schon der
Inbetriebnahme-Monat als Vergleichsbasis ausgeschlossen.

### Die Umsatzsteuer auf den Eigenverbrauch stimmt jetzt — und ist überall dieselbe

**Betrifft dich das?** Nur wenn du unter *Einstellungen → Stammdaten* die
**Regelbesteuerung** eingestellt hast. Bei „Keine USt-Auswirkung" (der Normalfall)
ändert sich für dich nichts.

eedc leitet diese Steuer aus den **Selbstkosten je Kilowattstunde** ab: die
Jahresabschreibung deiner Anlage plus laufende Kosten, geteilt durch den **Jahres**-Ertrag.
Zwei Dinge stimmten daran nicht:

- **Über mehrere Jahre war sie viel zu niedrig.** Sobald eine Sicht einen längeren Zeitraum
  zeigte — Cockpit ohne Jahresfilter, der Anlagenbericht über den Gesamtzeitraum, die
  bisherigen Erträge in *Aussichten*, die HA-Sensoren —, wurde die Erzeugung **des ganzen
  Zeitraums** gegen eine **einzelne** Jahresabschreibung gerechnet. Bei drei Jahren kam so
  rund ein Drittel des richtigen Betrags heraus. Dein Netto-Ertrag stand entsprechend zu
  hoch, und weil der ROI-Fortschritt darauf aufsetzt, sah auch die Amortisation zu gut aus.
- **Jede Sicht rechnete mit einer anderen Grundlage.** Die meisten setzten die vollen
  Anschaffungskosten an — beim E-Auto also den ganzen Kaufpreis —, das Cockpit eine eigene
  Summe mit festen Annahmen (35.000 € fürs Auto, 8.000 € für die Heizung), die deine
  gepflegten **Alternativkosten** gar nicht las. Cockpit-Kachel und HA-Sensor lagen dadurch
  auseinander, obwohl der Sensor genau diese Kachel abbilden soll.

Beides läuft jetzt über **eine** Berechnung. Grundlage sind die **Mehrkosten** — was eine
Anschaffung gegenüber ihrer Alternative gekostet hat, aus dem Feld, das du in der
Investition ohnehin pflegst —, und gerechnet wird Jahr für Jahr. **Ein angefangenes Jahr
zählt anteilig**: gehst du im Juni in Betrieb, trägt dieses Jahr sieben Zwölftel
Abschreibung statt zwölf gegen sieben Monate Ertrag.

**Was du siehst:** Die Beträge bewegen sich **in beide Richtungen**. Über einen mehrjährigen
Zeitraum steigt die USt spürbar und der Netto-Ertrag sinkt; für ein einzelnes Jahr sinkt sie
meist leicht. Cockpit und HA-Sensor stimmen danach auf den Cent überein.

**Muss ich etwas tun?** Nein. Es lohnt sich aber, bei E-Auto und Wärmepumpe die
**Alternativkosten** zu pflegen (*Investitionen → Bearbeiten*) — sie bestimmen jetzt
mit, wie hoch die Steuer ausfällt.

### Auswertungen und Cockpit nennen dieselben Euro-Beträge

**Betrifft dich das?** Wenn du *Auswertungen → Finanzen* oder die Finanzspalten in
*Auswertungen → Tabelle* nutzt — besonders, wenn du **regelbesteuert** bist oder einen
**Erzeuger unter „Sonstiges"** mit Brennstoff betreibst (z. B. ein Mini-BHKW).

Die Finanzwerte dieser Seite wurden bisher **in deinem Browser** gerechnet, mit einer eigenen
Formel neben der, die eedc für Cockpit, Monatsbericht-PDF, HA-Export und Aussichten benutzt.
Jetzt kommen sie aus derselben Quelle wie überall sonst. Drei Beträge ändern sich dadurch:

- **Ein Brennstoff-Erzeuger bringt keine Strompreis-Ersparnis mehr.** Sein Strom wurde bisher
  bewertet, als wäre er gratis. In deiner **Energiebilanz** zählt er weiter voll mit
  (Eigenverbrauch, Autarkie, EV-Quote) — nur wirtschaftlich bewertet eedc ihn bewusst nicht,
  weil der Brennstoff auf der anderen Seite Geld kostet.
- **Bei Regelbesteuerung wird die USt auf den Eigenverbrauch abgezogen**, wie im Cockpit. Damit
  die kleinere Zahl erklärbar bleibt, gibt es in der Werte-Tabelle die neue Spalte
  **„USt Eigenverbrauch"** (über den Spalten-Wähler einblendbar). Bist du nicht regelbesteuert,
  ändert sich hier nichts.
- **Ein Balkonkraftwerk, bei dem nur der Eigenverbrauch gepflegt ist**, zählt jetzt mit statt
  gar nicht.

**Muss ich etwas tun?** Nein. Wenn dir eine Zahl kleiner vorkommt als früher: sie stimmt jetzt
mit dem Cockpit überein. **Ein Hinweis für Regelbesteuerte:** Die Summe der Tageszeilen ergibt
beim Netto-Ertrag nicht mehr genau den Monatswert — die USt ist eine Jahresgröße und lässt sich
keinem einzelnen Tag zuordnen.

### SFML steht jetzt im Prognosen-Vergleich

**Betrifft dich das?** Wenn du unter *Einstellungen → Stammdaten* **Solar Forecast ML (SFML)**
als Prognosequelle gewählt hast.

Unter *Auswertungen → Prognose* standen bisher OpenMeteo, eedc, Solcast und dein IST — die
Quelle, mit der eedc bei dir tatsächlich rechnet, fehlte ausgerechnet dort. Sie erscheint jetzt
als eigene **SFML**-Spalte im Stundenvergleich und im 7-Tage-Vergleich, und als eigene Kurve im
Tagesverlauf.

**Bewertet wird SFML weiterhin nicht:** Es bekommt keine Δ-Spalte, und im Genauigkeits-Tracking
(MAE/Bias) taucht es nicht auf. eedc stellt eine spezialisierte fremde Prognosequelle nicht
benotend gegen die eigene. Für vergangene Tage steht in der SFML-Spalte deshalb „—" — eedc führt
darüber keine Mitschrift; gefüllt sind heute und morgen.

**Muss ich etwas tun?** Nein. Ohne gewählte SFML-Quelle ändert sich für dich nichts.

### Prognosen-Vergleich: eine Abweichung, eine Sprache — und eine eigene Spalte

**Betrifft dich das?** Wenn du unter *Auswertungen → Prognose* die drei Tabellen vergleichst.

Bisher beantworteten sie dieselbe Frage in zwei Sprachen: das **Genauigkeits-Tracking** nannte
nur den Prozentwert („+16 %"), **Stundenvergleich** und **7-Tage-Vergleich** nur die kWh
(„▲ 9,7"). Weil die 7-Tage-Tabelle ihre Vergangenheits-Tage aus derselben Liste zieht wie das
Tracking, standen die letzten vier Tage doppelt auf der Seite — mit zwei verschiedenen Zahlen
für dieselbe Abweichung.

Ab jetzt steht überall **beides**: „▲ 9,7 (16 %)". Beide Angaben sagen etwas Eigenes — 0,3 kWh
Abweichung sind mittags ein Treffer und morgens um sieben eine Fehlprognose.

Damit die Prozentangabe die Zahlen nicht mehr verschiebt, hat jede Quelle jetzt **zwei
Spalten**: links ihr Wert, rechts daneben unter **Δ** die Einwertung. So fluchten die Werte
wieder untereinander, und du kannst die Δ-Spalte für sich lesen.

Nebenbei verschwinden drei Ungereimtheiten: Eine kleine Morgenstunde bekam in der einen Tabelle
gar keine Bewertung und in der anderen eine **rote**; der Rotton war in beiden leicht
verschieden; und der 7-Tage-Vergleich verschwieg als einziger die Abweichung abgeschlossener
Tage, wenn sie sehr klein war.

**Muss ich etwas tun?** Nein.

### Der Jahres-Verlauf zeigt auch den laufenden Monat

**Betrifft dich das?** Wenn du in *Cockpit → Jahr* schaust und dort oben mehr Monate gezählt
werden, als der Verlauf darunter Balken zeichnet.

Ganz oben stand zum Beispiel „Jan–Aug · 9.653 kWh", der Verlauf darunter zeigte sechs Balken.
Der Grund: eedc kannte einen Monat für den Verlauf nur dann, wenn er **irgendetwas** in der
Datenbank stehen hatte — einen Monatsabschluss oder mindestens eine Komponenten-Zeile. Einen
**automatischen Monatsabschluss gibt es nicht**, deshalb fehlte immer mindestens der gerade
laufende Monat. Und wer den Vormonat noch nicht abgeschlossen hatte, verlor auch den — im
Zweifel den ertragsstärksten des Jahres.

Ab jetzt rechnet eedc solche Monate aus den **Tageswerten**, die es ohnehin täglich mitschreibt.
Im Tooltip steht dann „aus Tageswerten", damit du siehst, woher die Zahl kommt.

**Muss ich etwas tun?** Nein. Und es kostet deine Home-Assistant-Box **keine einzige zusätzliche
Abfrage** — die Tageswerte liegen bereits bei eedc.

**Was sich nicht ändert:** Gepflegte Zahlen bleiben unangetastet — die Tageswerte füllen nur
Lücken, sie überschreiben nichts. *Auswertungen → Tabelle* zeigt weiterhin nur echte Datensätze,
also nichts, was du dort nicht bearbeiten könntest. Monatsbericht, HA-Sensoren und die
Community-Übertragung bleiben ebenfalls, wie sie waren. Dass ein Monatsabschluss fehlt, meldet
dir weiterhin der [Daten-Checker](HANDBUCH_EINSTELLUNGEN.md) — mit Link direkt auf den Abschluss.

### Ein Geräte-Connector sagt jetzt, welchen Zeitraum er gemessen hat

**Betrifft dich das?** Nur wenn du unter *Einstellungen → Datenquellen* einen
**Geräte-Connector** eingerichtet hast (Wechselrichter, Speicher o. ä. mit direktem Abruf).

Ein Connector-Wert ist immer die **Differenz zweier Zählerstände**. Richtest du ihn mitten im
Monat ein, kennt er die Tage davor nicht — der Wert für diesen Monat ist dann ein Bruchstück.
Bei einem Anwender waren das fünf Zählerstände vom 28.–30. Juli, angezeigt als **Juli-Wert von
51 kWh**, während seine Anlage in dem Monat rund **996 kWh** erzeugt hatte. Dass so ein Wert
keinen von dir gepflegten Monatswert mehr verdrängt, ist seit v4.0.5 erledigt — **beschriftet
war er trotzdem nicht**, und wenn keine andere Quelle da war, stand er einfach da.

In *Cockpit → Monat* trägt das Quellen-Etikett jetzt den gemessenen Zeitraum:
**„Connector (28.–30.07.2025)"**. Fährst du mit der Maus darüber, steht dort ausgeschrieben,
wie viele Tage des Monats das sind. Deckt dein Connector den Monat ab dem Ersten ab — der
Normalfall, sobald er ein paar Wochen läuft —, **ändert sich für dich nichts**.

Und wenn dein Connector für den laufenden Monat **gar keinen** Wert bilden kann, weil ein
Zählerstand fehlt, sagt dir das jetzt der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#411-geraete-connector-ohne-monatswert)
— vorher merkte man davon nichts, in der Monats-Sicht stand einfach eine Quelle weniger.
Am 1. eines Monats meldet er nichts, solange der tägliche Abruf läuft: dort fehlt der
Zählerstand *im* neuen Monat naturgemäß, bis der Abruf einmal durch ist.

**Muss ich etwas tun?** Nein — außer der Daten-Checker meldet den Connector; dann lohnt der
Blick, ob der **tägliche Abruf** eingeschaltet und das Gerät erreichbar ist.

> ⚠ **Nachträglich richtiggestellt (August 2026):** Der Satz oben stimmt nicht — einen Schalter
> für den täglichen Abruf gibt es nicht, und es gab ihn nie. Der Abruf läuft bei **jedem**
> eingerichteten Geräte-Connector um 3:30 Uhr. Zu prüfen ist deshalb nur, ob das Gerät
> erreichbar ist; von Hand auslösen lässt sich ein Abruf unter *Einstellungen → Integration →
> Import-Assistenten → Geräte-Connector* mit **Jetzt ablesen**. Der Daten-Checker hat denselben
> Satz damals selbst angezeigt — dass er auf nichts verwies, fiel erst auf, als jemand danach
> suchte.

---

## v4.0.8 — Nach einem Neustart stimmen die Einheiten sofort (August 2026)

### Die erste Stunde nach einem Neustart der Box rechnete mit fehlenden Einheiten

**Betrifft dich das?** Wenn du in der ersten Stunde nach einem **Neustart deiner Home-Assistant-Box**
(Update, Stromausfall, Reboot) in eedc hineingeschaut hast — und dort Sensoren nutzt, die ihre
Leistung in **kW** melden statt in Watt.

eedc merkt sich zu jedem zugeordneten Sensor, in welcher Einheit er misst — daraus folgt, ob ein
Wert noch umgerechnet werden muss. Dieser Merkzettel wurde stündlich aufgefrischt, und um zu
entscheiden, ob eine Auffrischung fällig ist, hat eedc auf die **Laufzeit des Systems** geschaut.
Direkt nach einem Neustart ist die kleiner als eine Stunde — und damit galt der noch **völlig
leere** Merkzettel als „gerade eben aufgefrischt". eedc hat die Einheiten also gar nicht erst
abgefragt und eine Stunde lang so getan, als kenne es keine.

Sichtbar wurde das dort, wo aus der Einheit eine Umrechnung folgt: Ein Sensor, der **kW** liefert,
wurde im **Live-Tagesverlauf** in dieser ersten Stunde nicht in Watt umgerechnet und stand damit um
den Faktor 1000 daneben. Ebenso betroffen waren die Einheiten-Prüfung des **Daten-Checkers**
(die kW nicht mehr von kWh unterscheiden konnte) und die Auswertung im **Energieprofil**.

Nach einer Stunde Laufzeit verschwand der Effekt von selbst und kam erst beim nächsten Neustart
wieder — wer seine Box durchlaufen lässt, hat davon nie etwas gemerkt. Jetzt prüft eedc, ob ein
Sensor **überhaupt schon einmal** abgefragt wurde, statt zu rechnen, wie lange die Box läuft.

**Was du tun musst: nichts.** Gespeicherte Monats- und Tageswerte sind nicht betroffen — es ging um
die Anzeige und um die Prüfung, nicht um deine erfassten Daten. Der Fehler kam mit v4.0.7 herein.

---

## v4.0.7 — Nichts kleinrechnen, nichts behaupten (August 2026)

### eedc geht sparsamer mit Home Assistant um

**Betrifft dich das?** Wenn du eedc als **Add-on** in Home Assistant betreibst — vor allem auf einem
Raspberry Pi oder einer anderen kleinen Box, und erst recht mit vielen Geräten in HA.

Aus der Community kamen Berichte, die HA-Oberfläche werde träge oder hänge, seit eedc als Add-on
läuft; als separate Docker-Installation sei alles normal. Wir haben nachgemessen, und es stimmte.

Die *Live*-Ansicht von eedc hat alle fünf Sekunden **den kompletten Zustand aller HA-Geräte**
angefordert, um daraus die paar zugeordneten Sensoren herauszusuchen. Auf einer Anlage mit rund
3500 Geräten sind das etwa **2,4 Megabyte pro Abruf** — Daten, die Home Assistant selbst
zusammenbauen muss, und zwar in genau dem Programmteil, der auch die Oberfläche bedient. Jetzt holt
eedc **nur noch die Sensoren, die es wirklich benutzt**.

Dazu kommen zwei Dinge, die du nicht siehst, aber merkst:

- **Ein Tab im Hintergrund fragt nichts mehr ab.** Ein vergessenes Browser-Fenster oder ein
  Wandtablet im Standby hat bisher rund um die Uhr weitergepollt. Kehrst du zurück, ist die Anzeige
  sofort wieder aktuell.
- **Die Abfragen an die HA-Datenbank sind deutlich schlanker geworden.** Bei großen Historien —
  besonders mit MariaDB — musste die Datenbank bisher die gesamte Aufzeichnung eines Sensors
  durchlesen, um einen einzigen Zählerstand zu holen. Das war der Teil, den die Community
  vermutet hatte; er war real, aber nicht der größte.

**Eine Zahl kann sich dabei ändern**, und zwar nur in einem Sonderfall: Wenn deine MariaDB in einer
anderen Zeitzone läuft als eedc (typisch: Datenbank auf UTC, eedc auf Europe/Berlin), war der
Monatsschnitt bisher um den Zeitunterschied verschoben. Jetzt gilt durchgehend die Zeitzone von
eedc. Bei der Standard-Installation mit SQLite und bei gleicher Zeitzone ändert sich nichts.

**Was du tun musst: nichts.** Wenn dir HA seit eedc träge vorkam, sollte das mit diesem Update
besser sein — und wenn nicht, melde dich bitte, dann fehlt noch etwas.

### Auswertungen und Jahr: die E-Auto-Ladung ist wieder vollständig

**Betrifft dich das?** Wenn du bei deinem E-Auto oder deiner Wallbox die **Gesamt-Ladung** und den
**PV-Anteil** pflegst, aber keinen eigenen Wert für die Netzladung — bei evcc-Importen ist das der
Normalfall.

In *Auswertungen → Tabelle* und in den Jahres-Kacheln hat eedc die Ladung bisher aus PV-Anteil
**plus** Netzanteil zusammengezählt. Fehlte der Netzanteil als eigener Wert, blieb er weg: von
200 geladenen Kilowattstunden standen dann nur die 150 PV-Kilowattstunden in der Tabelle. Der
Netzanteil wird jetzt aus *Gesamt minus PV* abgeleitet — so, wie es die übrigen Ansichten längst
tun.

**Die Zahl wird also größer, und die alte war zu klein.** Wenn du beide Werte gepflegt hast, ändert
sich nichts.

Zusätzlich: die Spalte **„Einspeisung bei neg. Preis"** zeigt „—" statt `0,0`, wenn für den Monat
keine Börsenpreis-Daten vorliegen. Das betrifft nur Anlagen mit gesetztem §51-Schalter — eine 0
hätte dort behauptet, es habe keine Negativpreis-Stunden gegeben, obwohl schlicht nichts
aufgezeichnet wurde.

**Unverändert:** die Zeilen der Tabelle (nur Monate mit erfassten Zählerständen, neueste zuerst),
alle übrigen Spalten, und „—" bleibt „—", wo ein Gerät für den Monat nichts gemeldet hat. Eine
**gemessene** Null bleibt eine Null: eine Wärmepumpe, die im Sommer 0 kWh geheizt hat, zeigt
weiterhin `0,0`.

**Was du tun musst: nichts.**

---

### Cockpit → Monat: die PV ist da, wo bisher nichts stand — und der Vorjahresvergleich stimmt

**Betrifft dich das?** Fünf Punkte, jeder mit eigener Voraussetzung — die ersten beiden im
laufenden Monat, die letzten drei im Vergleich mit dem Vorjahr.

**1. Deine PV erscheint, auch ohne Sensor je String.** Wenn du die **Gesamterzeugung deiner
Anlage** pflegst, aber keinen eigenen Wert je Modulfeld, zeigte *Cockpit → Monat* bisher
**gar keine PV** — während dieselbe Zahl unter *Cockpit → Übersicht* korrekt stand. Der
Monatsbericht liest jetzt genauso auf wie alle anderen Ansichten: gemessene Werte je Modulfeld
haben Vorrang, die Gesamterzeugung füllt die Lücken.

**2. Beim Balkonkraftwerk wird kein Eigenverbrauch mehr erfunden.** Hast du für dein
Balkonkraftwerk die Erzeugung gepflegt, den Eigenverbrauch aber nicht, setzte eedc hier die
**volle Erzeugung** als Eigenverbrauch ein — als hätte das Gerät alles selbst verbraucht. Der
Komponenten-Hub zeigte daneben nichts. Jetzt bleibt das Feld leer, bis du es füllst oder ein
Sensor es misst.

**3. Der Vorjahresvergleich löst die PV genauso auf** wie der laufende Monat. Wenn du nur die
Gesamterzeugung pflegst, stand im Vorjahr eine 0 — **die Vorjahres-PV steigt also**.

**4. Rückspeisung aus dem E-Auto zählt jetzt auch im Vorjahr.** Wer sein Auto ins Haus entladen
kann (V2H), sah diese Kilowattstunden im laufenden Monat im Eigenverbrauch, im Vorjahr nicht —
das Jahres-Delta zeigte dadurch einen Sprung, den es nie gab. **Vorjahres-Eigenverbrauch und
-Autarkie steigen.**

**5. Öffentliches Laden zählt im Vorjahr nicht mehr als Heimladung.** Wenn du **E-Auto und
Wallbox** gepflegt hast, nahm der Vorjahresvergleich pro Feld den jeweils größeren Wert — und
damit bei der Gesamt-Ladung des Autos auch den Strom, den du **an einer öffentlichen Ladesäule**
gezogen hast. Beispiel aus dem Demo-Bestand: 223,8 kWh im Vorjahr, davon 50 kWh extern, während
derselbe Monat als laufender Monat längst die richtigen 174 kWh zeigte. **Die Vorjahres-Ladung
kann dadurch sinken** — sie war vorher zu hoch. Die extern geladenen Kilowattstunden und ihre
Kosten gehen nicht verloren, sie stehen weiter in ihrer eigenen Zeile.

**Unverändert:** dienstlich genutzte Fahrzeuge bleiben in beiden Ansichten außen vor, Komponenten
zählen weiterhin erst ab ihrem Anschaffungsdatum, und ein Vorjahresmonat ohne erfasste
Zählerstände blendet den Vergleich wie bisher aus. Alle übrigen Werte des Monatsberichts sind
gegen den Demo-Bestand geprüft und identisch geblieben.

**Was du tun musst: nichts.** Die Werte werden bei jedem Aufruf neu gerechnet.

---

### Komponenten: keine Monatszeile mehr aus lauter Nullen für den Firmenwagen

**Betrifft dich das?** Nur wenn du ein Fahrzeug als **dienstlich** markiert hast und es in
einzelnen Monaten die einzige Komponente ist, für die du Werte gepflegt hast.

*Auswertungen → Komponenten* wertet dienstlich genutzte Fahrzeuge bewusst nicht mit aus — ihr Strom
gehört in die dienstlichen Ladekosten, nicht in die E-Mobilitäts-Bilanz deines Hauses. In einem
Monat, in dem **ausschließlich** ein solches Fahrzeug gepflegt war, erschien trotzdem eine Zeile:
mit lauter Nullen. Das las sich wie „in diesem Monat wurde nichts geladen", obwohl in Wahrheit
etwas geladen wurde, das diese Ansicht nur nicht auswertet. **Die Zeile entfällt jetzt.**

**Unverändert:** Sobald in dem Monat noch irgendetwas anderes erfasst ist — eine zweite Komponente
oder eine gebuchte Einnahme bzw. Ausgabe —, steht die Zeile wie bisher, der Dienstwagen bleibt
darin wie bisher außen vor. **Und seine Kosten zählen weiter:** eine Reparatur, die du an dem
Fahrzeug gebucht hast, erscheint unverändert unter *Sonstiges* und trägt den Monat auch allein.

**Was du tun musst: nichts.**

---

### Komponenten: Speicher, V2H und „Sonstiges" rechnen mit deiner Einspeisevergütung

**Betrifft dich das?** Wenn du unter *Einstellungen → Strompreise* **mehr als einen Eintrag** hast
und sich darin die Einspeisevergütung unterscheidet — oder wenn du überhaupt eine Komponente unter
**Sonstiges** erfasst hast (Mini-BHKW, Pelletofen und Ähnliches).

Mit v4.0.5 haben wir dafür gesorgt, dass eine Preiserhöhung nicht rückwirkend deine ganze Historie
umschreibt: Jeder Monat wird seither mit dem **Strompreis bewertet, der damals galt**. Die
**Einspeisevergütung** daneben ist dabei stehen geblieben — sie war weiterhin die von heute.

Das fällt überall dort auf, wo eedc **beide** Preise in dieselbe Rechnung nimmt. Wenn dein Speicher
abends Strom ins Haus abgibt, ist dein Gewinn die *Differenz*: Du sparst den Netzbezug und
verzichtest im Gegenzug auf die Einspeisevergütung. Genauso rechnet die **V2H-Ersparnis** deines
E-Autos und die Speicher-Kategorie unter *Sonstiges*. Standen die beiden Preise aus verschiedenen
Jahren nebeneinander, wurde die Differenz zu groß oder zu klein. In einem nachgestellten Fall — 12
Cent Vergütung damals, 5 Cent heute, 1.200 kWh Rückspeisung — zeigte eedc **300 € statt 216 €**.

Bei **Komponenten → Sonstiges** war es deutlicher: Diese Sicht rechnete mit zwei festen Zahlen,
**30 Cent** Strompreis und **8 Cent** Einspeisevergütung, ganz gleich was in deinen Strompreisen
stand. Ein BHKW bekam also 8 Cent je eingespeister Kilowattstunde gutgeschrieben, auch wenn dein
Vertrag 12 Cent hergibt.

**Beide Preise kommen jetzt aus dem Tarif, der im jeweiligen Monat galt.**

**Unverändert:** Hast du nur **einen** Strompreis-Eintrag — der Normalfall —, ändert sich für dich
nichts, denn „der Tarif des Monats" ist dann derselbe wie „der Tarif von heute". Ebenfalls
unverändert bleiben das **Wallbox-** und das **Wärmepumpen-Dashboard** (dort gibt es keine solche
Differenz), das **Balkonkraftwerk** (dessen Einspeisung ist unvergütet) und die **ROI-Auswertung**:
Sie bildet bewusst einen Durchschnitts-Jahreswert, um die Amortisation nach vorn zu rechnen — dafür
ist der heutige Tarif der richtige.

**Was du tun musst: nichts.** Wenn du deine Einspeisevergütung bisher gar nicht gepflegt hast,
lohnt jetzt aber ein Blick unter *Einstellungen → Strompreise* — die Zahlen der drei genannten
Sichten hängen daran.

---

### Tag: der Einspeiseerlös wird nicht mehr gekürzt, wenn dich §51 gar nicht betrifft

**Betrifft dich das?** Wenn deine Anlage **keine** §51-Anlage ist (das ist der Normalfall bei
Bestandsanlagen — der Schalter unter *Einstellungen → Anlage* steht standardmäßig auf **aus**) und
eedc gleichzeitig deine **Börsenpreise mitschreibt**, etwa über einen dynamischen Tarif.

Seit dem Solarpaket I bekommen **Neuanlagen** in Stunden mit negativem Börsenpreis keine
Einspeisevergütung. Für alle anderen gilt das nicht — deshalb ist es ein Schalter, den du selbst
setzt. In *Cockpit → Tag* wurde dieser Abzug bisher trotzdem gerechnet, sobald überhaupt negative
Preise mitgeschrieben waren: an einem sonnigen Sonntag mit **45 kWh Einspeisung** standen dort
**1,86 €** statt der rund 3,70 €, die dir zustehen.

Was du jetzt siehst:

- **Der Tages-Einspeiseerlös ist wieder vollständig** — und mit ihm die Kachel **Netto-Ertrag** und
  der Finanzen-Block darunter. Die Zahlen werden also **größer**; die alten waren zu klein.
- Die Spalte **„Einspeisung bei neg. Preis"** bleibt bei dir leer, so wie in der Monatstabelle
  auch — dort war sie schon immer leer.
- **Die Anzahl der negativen Preisstunden bleibt sichtbar.** Das ist eine Marktinformation und
  kein Abzug — interessant fürs Laden, unabhängig von §51.

**Unverändert:** Hast du den §51-Schalter **gesetzt**, weil deine Anlage betroffen ist, rechnet
eedc exakt wie bisher weiter. Monats-, Jahres- und Cockpit-Ansichten waren nie betroffen — dort hat
der Schalter immer korrekt gewirkt. Rückwirkend musst du nichts anstoßen: die Beträge werden bei
jedem Aufruf neu gerechnet, alte Tage stimmen ab sofort mit.

**Was du tun musst: nichts.** Wenn du unsicher bist, ob der Schalter bei dir richtig steht: er
heißt **„Unterliegt §51 EEG"** und gehört nur dann an, wenn deine Anlage nach dem Solarpaket I in
Betrieb ging und dein Netzbetreiber dir die Negativpreis-Stunden tatsächlich nicht vergütet.

---

### Live: ein Hausverbrauch, der nicht mehr so tut, als wäre er vollständig

**Betrifft dich das?** Wenn in *Cockpit → Live* für einen Tag **kein Netzbezug** ankommt — kein
Zähler zugeordnet, Home Assistant zeitweise nicht erreichbar, MQTT still.

Die „Heute"-Kachel **Hausverbrauch** ist Eigenverbrauch **plus** Netzbezug. Fehlte der Netzbezug,
hat eedc die Lücke bisher als **0** eingesetzt und die Kachel trotzdem gefüllt — mit einer Zahl, die
um genau den fehlenden Netzbezug zu niedrig war und von einem gemessenen Wert nicht zu unterscheiden.

Was du jetzt siehst:

- **Die Kachel bleibt leer**, solange ein Teil des Hausverbrauchs unbekannt ist — so wie die
  Nachbar-Kacheln es bei fehlender Quelle schon immer gemacht haben.
- **Der Eigenverbrauch bleibt stehen**, wenn nur der Netzbezug fehlt: er braucht ihn nicht.
- **Eine gemessene 0 bleibt eine 0.** Ein Tag ohne Netzbezug oder eine Batterie, die nichts getan
  hat, sind Aussagen — keine Lücken. Da steht weiterhin `0,0`, nicht „—".

**Unverändert:** Fehlt die **PV** oder die **Einspeisung**, schweigen Eigenverbrauch und
Hausverbrauch wie bisher. Ob der Wert ohne diesen Sensor zu hoch oder zu niedrig wäre, hängt davon
ab, welcher fehlt — und eine Zahl, deren Fehlerrichtung niemand kennt, ist schlechter als eine Lücke.

**Was du tun musst: nichts.** Wenn dir eine Kachel dauerhaft fehlt, sagt dir der
[Handbuch → Einstellungen §5.3 Daten-Checker](HANDBUCH_EINSTELLUNGEN.md#53-daten-checker), welcher
Zähler nicht zugeordnet ist.

### Tag: die Stundentabelle schreibt keine 0,00 mehr, wo sie nichts weiß

**Betrifft dich das?** Wenn in *Cockpit → Tag* einzelne Stunden Lücken haben — typischerweise
nachts, wenn ein Zähler ausfällt, oder wenn du gar keinen vollständigen Zählersatz hast.

In der Stundenwerte-Tabelle standen zwei benachbarte Spalten im Widerspruch: **Gesamtverbrauch**
zeigte für eine unbekannte Stunde „—", **Hausverbrauch** dagegen **0,00 kW**. Aufgefallen ist es an
einem Tag, an dem in den Stunden 0–7 die PV-Zeile leer war, Batterie und Netz aber weiter maßen —
rund 0,28 kW flossen, angezeigt war 0,00.

Der Hausverbrauch ist eine Differenz: *Gesamtverbrauch minus Wärmepumpe, Wallbox und weitere
Verbraucher*. Kennt eedc den Gesamtverbrauch einer Stunde nicht, kennt es auch den Hausverbrauch
nicht — dort steht jetzt **„—"**.

- **Die Σ-Zeile (kWh/Tag) ändert sich nicht.** Die betroffenen Stunden trugen ohnehin 0,00 bei.
- **Der CSV-Export trägt dieselben Zahlen** wie die Tabelle, an den betroffenen Stellen eine leere
  Zelle.
- **Eine gemessene 0 bleibt 0,00.** Eine Stunde, in der dein Haus nichts verbraucht hat, ist eine
  Aussage — keine Lücke.

**Wenn du keinen Gesamtverbrauch messen kannst**, ist die Spalte jetzt durchgehend leer statt
durchgehend 0,00. Woran es liegt, sagt dir der
[Daten-Checker](HANDBUCH_EINSTELLUNGEN.md#53-daten-checker): für die Stunden-Bilanz braucht eedc
PV, Einspeisung und Netzbezug.

### Klimaanlagen: keine Ersparnis mehr gegen eine Heizung, die es nie gab

**Betrifft dich das?** Wenn du eine **Split-Klimaanlage** als Wärmepumpe mit der Art
*Luft-Luft (Klimaanlage)* erfasst hast.

*Auswertungen → ROI* hat deiner Klimaanlage bisher einen Heizwärme- und Warmwasserbedarf
angerechnet — **12.000 und 3.000 kWh pro Jahr**, Standardwerte, die du nie eingetragen hast. Daraus
wurde eine Ersparnis von rund **1.100 € und 2.210 kg CO₂ im Jahr** gegenüber einer Gasheizung, die
bei dir gar nicht ersetzt wurde. Ein Split-Gerät hat nicht einmal einen Warmwasserkreis. Die Beträge
blieben außerdem nicht in ihrer Zeile: sie steckten auch in Gesamt-Ersparnis, ROI, Amortisation und
Gesamt-CO₂ deiner Anlage.

Was du jetzt siehst:

- **Deine Klimaanlage steht weiter in der ROI-Tabelle** — mit ihren Anschaffungskosten. In den
  Wert-Spalten steht **„—"** und daneben *nicht bewertet* statt einer erfundenen Zahl.
- **Die Gesamtzahlen deiner Anlage werden dadurch kleiner** und stimmen jetzt mit dem überein, was
  *Cockpit → Nachhaltigkeit* schon immer gezeigt hat (dort stand für dasselbe Gerät 0).
- **Heizwärme- und Warmwasserbedarf werden nicht mehr abgefragt**, wenn die Wärmepumpenart auf
  *Luft-Luft (Klimaanlage)* steht — und der Daten-Checker verlangt sie auch nicht mehr.

**Was weiterhin voll funktioniert:** Stromverbrauch je Stunde/Tag/Monat/Jahr, der Anteil an
Hausverbrauch, Eigenverbrauch und Autarkie, die Stromkosten (auch mit eigenem Wärmestrom-Tarif),
Live-Anzeige und Tagesverlauf.

**Was du tun musst: nichts.** Deine gespeicherten Werte bleiben erhalten — es wird nichts gelöscht.
**Klassische Wärmepumpen rechnen unverändert.** Die Auswertung von Klimaanlagen wird
weiterentwickelt; das Thema läuft als offenes Issue
[#263](https://github.com/supernova1963/eedc-homeassistant/issues/263).
→ [Handbuch → Komponenten](HANDBUCH_BEDIENUNG.md)

### Das laufende Jahr wird nicht mehr mit einem vollen Vorjahr verglichen

**Betrifft dich das?** Wenn du **Cockpit → Jahr/Gesamt** für das **laufende** Jahr ansiehst — oder
für ein Jahr, in dem einzelne Monate fehlen.

Die Spalten **Vorjahr** und **Ø Jahre** summierten bisher immer das **ganze** Jahr. Im laufenden Jahr
standen damit die bisher gelaufenen Monate gegen zwölf volle: auf einer echten Anlage im August
7.703 kWh gegen 14.221 kWh, also **„▼ 46 %"**. Diese Zahl maß im Wesentlichen den Kalender und
hätte sich bis Dezember von selbst zurückgebildet.

Was du jetzt siehst:

- **Alle Spalten rechnen über dieselben Monate** — die **abgeschlossenen** des angezeigten Jahres,
  auf der IST-Seite genauso wie beim Vorjahr. Der laufende Monat bleibt außen vor; zwei Augusttage
  gegen einen vollen August wären derselbe Fehler noch einmal, nur kleiner. Dieselbe Anlage wie oben
  zeigt jetzt 9.450 kWh gegen 9.912 kWh und **„▼ 5 %"**.
- **Das Fenster steht dran**, sobald dort weniger als ein volles Jahr summiert ist — über der
  IST-Spalte, am Spaltenkopf des Vergleichs, an den Kennzahl-Kacheln (`VJ (Jan–Jul): 6.198 kWh`)
  und als Satz unter der Tabelle:
  „Vergleich beschnitten auf die gemeinsamen Monate: Jan–Jul".
- **In den Ø geht nur ein Jahr ein, das dieses Fenster ganz abdeckt.** Ist deine Anlage z. B. im Juni
  2023 gestartet, trüge 2023 zu einem Vergleich über Jan–Jun nur einen einzigen Monat bei — das Jahr
  bleibt draußen, und die Zeile darunter zählt ehrlich („Ø aus 2 Jahren" statt 3).
- **Gibt es gar keinen gemeinsamen Monat**, entfällt die Vergleichsspalte („—") statt 0 anzuzeigen.
- **Eine Lücke mitten im Jahr wirkt genauso** — verglichen werden immer *dieselben* Monate, nicht
  „die ersten N".

**Abgeschlossene Jahre ändern sich nicht:** Steht auf beiden Seiten ein volles Jahr, ist die
Beschneidung wirkungslos und es wird auch nichts beschriftet.

**Was du tun musst: nichts.** Wenn deine Vorjahres- und Ø-Spalten kleiner geworden sind und die
Δ-Prozente viel moderater ausfallen, ist das die Korrektur — deine Anlage hat sich nicht verändert.
→ [Handbuch → Cockpit → Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt)

### Ein Monat ohne Monatsabschluss fehlt der Jahreszahl nicht mehr

**Betrifft dich das?** Wenn du **Cockpit → Jahr/Gesamt** ansiehst und den Monatsabschluss nicht
sofort nach Monatsende machst — also fast alle.

Bisher zählte ein Monat erst zum Jahr, wenn du ihn **abgeschlossen** hattest. Die Messwerte deiner
Komponenten liegen aber längst vor; nur die Zählerstände trägst du oft Wochen später nach. In der
Zwischenzeit fehlte dieser Monat der Jahreszahl **vollständig** — auf einer echten Anlage am
2. August 2026 war das der volle Juli mit 1.843 kWh, also **knapp ein Viertel** der angezeigten
Jahresernte, und ausgerechnet der stärkste Monat.

Was du jetzt siehst:

- **Ein Monat zählt, sobald er Daten trägt** — nicht erst nach dem Monatsabschluss. Dieselbe Anlage
  zeigt statt 7.703 kWh jetzt **9.547 kWh**. Autarkie, spezifischer Ertrag, SOLL-Erfüllung, die
  Komponenten-Kennzahlen und die Finanz-Zahlen des Jahres ziehen mit.
- **Auch mehrere offene Monate** werden gefunden, ebenso eine Lücke mitten im Jahr.
- **Der Block-Kopf nennt das Fenster**, sobald es kein volles Jahr ist: `Jan–Aug · 5 Energie-…`.
- **Kachel und Vergleichstabelle sind bewusst nicht dieselbe Zahl.** Die Kachel zählt das Jahr **bis
  heute**, die Tabelle bis zum letzten abgeschlossenen Monat — beide sagen, worauf sie sich
  beziehen, und der Satz unter der Tabelle nennt den Unterschied („… · Kennzahlen oben: Jan–Aug").

**Was du tun musst: nichts.** Wenn deine Jahres-Erzeugung sichtbar **gestiegen** ist, ist das die
Korrektur — die alte Zahl war zu klein, deine Anlage ist unverändert. Den offenen Monatsabschluss
meldet eedc weiterhin: als Symbol in der Status-Fußzeile unten und als Befund im Daten-Checker.
→ [Handbuch → Cockpit → Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt)

### … und der Verlauf darunter zeigt diesen Monat jetzt auch

**Betrifft dich das?** Dieselbe Lage wie eben — offener Monatsabschluss, **Cockpit → Jahr/Gesamt**.

Die Kachel oben zählte den offenen Monat also mit, der **Verlauf-Chart** darunter aber nicht: acht
Monate in der Kennzahl, **sechs Balken** im Diagramm. Auch der Mini-Balken des Jahres im
Zeitstrahl links fiel dadurch zu kurz aus. Beides holt sich seine Monate jetzt aus derselben
Quelle wie die Kachel.

Was du jetzt siehst:

- **Der Verlauf hat einen Balken je Monat mit Daten** — auch für den, den du noch nicht
  abgeschlossen hast. Erzeugung, Verbrauch und Autarkie stehen darin vollständig.
- **Die Balken im Zeitstrahl** (links, bzw. der Schieber auf dem Handy) vergleichen die Jahre
  wieder in ihrer wirklichen Größe. Bei einem **abgeschlossenen** Jahr mit offenem Monat war dort
  auch die kWh-Zahl zu klein — sie stimmt jetzt.
- **Die Spalten „Vorjahr" und „Ø Jahre"** in der Energie-Bilanz lasen dieselbe Quelle und ziehen mit.

**Ein Monat ohne Zählerstände bleibt einer.** Im Balken fehlen Einspeisung und Netzbezug — die
misst der Zähler, und den trägst du beim Monatsabschluss nach. Was deine Komponenten gemessen
haben (PV, Speicher, Wärmepumpe, E-Auto), ist vollständig da. Monate, in denen gar nichts erfasst
wurde, tauchen weiterhin **nicht** auf — ein Balken aus lauter Nullen wäre keine Auskunft.

**Unverändert:** *Auswertungen → Tabelle* zeigt weiterhin nur Monate mit Monatsabschluss. Das ist
eine Liste zum **Bearbeiten**, und einen Monat ohne Zählerstände gibt es dort nicht zu bearbeiten.

**Was du tun musst: nichts.**
→ [Handbuch → Cockpit → Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt)

### Der Reparatur-Knopf erscheint nicht mehr für Zeiträume, die eedc gar nicht rechnen darf

**Betrifft dich das?** Wenn du eine Komponente auf **inaktiv** gesetzt hast, ein
**Anschaffungsdatum** in der Zukunft trägst oder eine Komponente **stillgelegt** hast — und der
Daten-Checker dir für die Zeit davor bzw. danach „Zähler zugeordnet, Tageswerte fehlen" gemeldet
hat.

Der Befund verglich die gespeicherten Tage mit **allen** Komponenten der Anlage. Die Reparatur
nimmt für jeden Tag aber nur die Komponenten, die an **diesem** Tag gelaufen sind. Wo beides
auseinanderlief, stand eine Lücke samt Knopf **„Tag reparieren"** da — und nach dem Klick stand sie
unverändert weiter da, weil der Lauf für diese Komponente nichts schreiben durfte.

Was du jetzt siehst:

- **Für Zeiträume, in denen eine Komponente noch nicht oder nicht mehr aktiv war, wird nichts mehr
  gemeldet.** Dasselbe gilt für Zeit vor dem Inbetriebnahme-Datum der Anlage.
- **Echte Lücken aktiver Komponenten meldet der Checker unverändert** — der Fix macht ihn nicht
  blind, er nimmt ihm nur die Meldungen ohne Deckung.

**Was du tun musst: nichts.** Beim nächsten Prüf-Lauf verschwinden die betroffenen Meldungen.
→ [Handbuch → Daten-Checker §4.10](HANDBUCH_DATEN_CHECKER.md#410-energieprofil--fehlende-tageswerte)
*(gemeldet von dietmar1968)*

### Die Reparatur sagt jetzt, für welche Komponente sie nichts schreiben konnte

**Betrifft dich das?** Wenn du in der Reparatur-Werkbank oder am Daten-Checker-Befund einen
**einzelnen Tag** neu aggregierst.

Bisher meldete dieser Lauf immer Erfolg und zeigte nur den PV-Wert vor und nach dem Lauf. Ob er für
deine Wärmepumpe oder die Wallbox überhaupt etwas geholt hat, stand nirgends — solange sich die PV
bewegte, sah ein halber Lauf aus wie ein ganzer.

Was du jetzt siehst:

- **Alles geschrieben:** die gewohnte Erfolgsmeldung, ergänzt um „Alle N zugeordneten Komponenten
  tragen einen Wert."
- **Teilweise:** „2 von 3 Komponenten neu geschrieben — ohne Wert blieb: Wärmepumpe."
- **Gar nichts:** ein **Hinweis** statt eines Erfolgs, mit der häufigsten Ursache daneben — kein
  Leistungssensor zugeordnet, oder die Home-Assistant-Historie reicht nicht so weit zurück.

Die PV-Angabe („PV 0,0 → 30,0 kWh" bzw. „blieb unverändert") bleibt erhalten; die Komponenten-Aussage
kommt dazu. Der Bereichs-Lauf sagt dasselbe schon länger je Tag — jetzt sprechen beide dieselbe
Sprache.

**Was du tun musst: nichts.** → [Handbuch → Energieprofil §4](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege)
*(gemeldet von dietmar1968)*

### Die Kachel „Ø-Preis Netz" geht jetzt auf

**Betrifft dich das?** Wenn du in **Cockpit → Monat** auf die Kachel **Ø-Preis Netz** schaust — vor
allem, wenn dein Tarif einen **Grundpreis** hat.

Unter dem Ø-Preis standen bisher die **Gesamtkosten inklusive Grundpreis**. Wer die beiden Zahlen
der Unterzeile durcheinander teilte — und das ist die naheliegendste Probe der Welt —, landete
zwangsläufig daneben: **559 kWh · 210,45 € ergaben 37,6 ct**, während oben 33 ct stand. Der Hinweis
„Kosten inkl. Grundpreis" stand zwar im Tipp-Text, wird aber erst gelesen, wenn man schon
gestolpert ist.

Was du jetzt siehst:

- **Die Unterzeile zeigt die Arbeitspreis-Kosten** (`Netzbezug × Ø-Preis`), im Beispiel also
  184,47 € statt 210,45 €. Teilst du sie durch die kWh, kommen die 33 ct heraus.
- **Der Grundpreis ist nicht verschwunden**, sondern steht in der Herleitung der Kachel
  (Hover/Tipp): „= 184,47 € · + 25,98 € Grundpreis = 210,45 € gesamt".
- **Die Stromrechnung bleibt vollständig** — im Finanzen-Block darunter stehen weiterhin die
  gesamten Netzbezug-Kosten. Es kommt kein Posten weg, er steht nur nicht mehr dort, wo er zur
  falschen Division einlädt.

**Dazu ein Rechenfehler, der beim Nachprüfen auffiel:** Wer einen **flexiblen Tarif** fährt
(Tibber, aWATTar, EPEX), bekam im **laufenden** Monat Kosten und Eigenverbrauchs-Ersparnis mit dem
**festen Arbeitspreis** des Tarifs berechnet statt mit dem tatsächlichen Monatsdurchschnitt — der
Vorjahres-Vergleich und die Detailzeilen je Komponente rechneten längst richtig. Derselbe Monat
trug damit je nach Sicht zwei verschiedene Beträge. **Ab jetzt gilt überall der
verbrauchsgewichtete Monatsdurchschnitt.** Betroffene Monate ändern ihre Euro-Beträge sichtbar —
sie waren vorher falsch.

**Was du tun musst: nichts.** → [Handbuch → Cockpit/Monat](HANDBUCH_BEDIENUNG.md#23-monat)
*(gemeldet von Algie im simon42-Forum)*

### Die exportierten Sensoren zeigen über REST dieselben Zahlen wie über MQTT

**Betrifft dich das?** Nur wenn du eedc-Sensoren per **REST-Plattform** in Home Assistant eingebunden
hast (das YAML-Snippet aus **Einstellungen → Integration → MQTT-Export**). Wer MQTT nutzt, sieht
keine Änderung — dort gilt die Regel seit v4.0.6.

Mit v4.0.6 wurden die Export-Werte auf handliche Längen gebracht: kWh ganzzahlig, Geld auf Cent,
Prozent auf eine Stelle. Diese Regel griff bisher aber nur beim MQTT-Export. Derselbe Sensor kam
über REST weiter mit einer Nachkommastelle an — dieselbe Jahressumme also einmal als `39692` und
einmal als `39692,4`.

Was du jetzt siehst:

- **Beide Wege liefern dieselbe Zahl.** Auf der Demo-Anlage betrifft das 16 von 54 Sensoren; alle
  übrigen waren ohnehin schon gleich. Die Werte werden dabei **kürzer**, nicht anders: aus
  39.692,4 kWh wird 39.692 kWh.
- **Eine Ausnahme wird länger:** die **Vollzyklen** des Speichers standen als glatte `380` im
  Export und tragen jetzt `380,19` — dieselben zwei Nachkommastellen, die dir die Speicher-Kachel
  in eedc längst zeigt.
- **Deine HA-Konfiguration bleibt gültig.** Sensor-Namen, Einheiten und die Anzahl der Entitäten
  ändern sich nicht, das YAML-Snippet auch nicht. Die aufgezeichnete Historie zurückliegender
  Zeitpunkte bleibt stehen, wie sie ist — nur ab jetzt kommen die kürzeren Werte an.

**Was du tun musst: nichts.** Wenn eine deiner Automationen auf eine Nachkommastelle angewiesen war,
lohnt ein Blick — die Größenordnung ändert sich nie, nur die Stellen dahinter.
→ [Sensor-Referenz → Export-Sensoren](SENSOR-REFERENZ.md)

### Der Daten-Checker verlangt von einer Klimaanlage keinen Wärmemengenzähler mehr

**Betrifft dich das?** Wenn du eine **Split-Klimaanlage** als Wärmepumpe der Art *Luft-Luft*
angelegt hast.

Der Daten-Checker meldete dauerhaft „1 Komponente(n) ohne Zusatz-Zähler für Tageswerte — Offen:
Klimaanlage: Heizwärme, Warmwasser". Beide Werte kommen aus einem **Wärmemengenzähler**, und einen
Warmwasserkreis hat ein Split-Gerät gar nicht — der Hinweis war also **nicht auflösbar**. Er
widersprach obendrein dem, was eedc dir beim Anlegen der Komponente selbst zusagt: „Es genügt der
Stromverbrauchs-Sensor."

Der Hinweis erscheint für Luft-Luft-Geräte nicht mehr. **Für klassische Wärmepumpen bleibt er** — er
ist dort ein echter Zuordnungs-Hinweis. Eine Wärmepumpe **ohne** eingetragene Art gilt weiter als
klassische Wärmepumpe; wenn du also eine Klimaanlage hast und den Hinweis noch siehst, trage unter
*Einstellungen → Komponenten* die Wärmepumpenart **Luft-Luft (Klimaanlage)** ein.

**Was du tun musst: nichts** (außer im gerade genannten Fall).
→ [Handbuch → Daten-Checker](HANDBUCH_DATEN_CHECKER.md)

### Zwei Hinweise erklären jetzt, was passiert, wenn du nichts tust

**Betrifft dich das?** Wenn du eine **Wärmepumpe ohne eigenen Wärmestrom-Tarif** hast, oder wenn dir
der Daten-Checker **„PVGIS-Systemverluste ggf. zu hoch"** anzeigt.

Beide Hinweise standen dauerhaft und ließen sich durch keine Eingabe abstellen. Ein Häkchen zum
Wegklicken wird es dafür bewusst nicht geben — ein Hinweis, den man wegklicken kann, ist einer, den
man bald gar nicht mehr liest. Stattdessen sagen die beiden jetzt, was sie eigentlich meinen:

- **„Wärmepumpe rechnet mit dem allgemeinen Tarif"** (bisher „Kein WP-Spezialtarif hinterlegt"):
  Ohne eigenen Wärmestrom-Tarif bewertet eedc den WP-Strom mit deinem allgemeinen Arbeitspreis.
  Hast du einen Einheitstarif, ist das **richtig so und du musst nichts tun** — der Hinweis bleibt
  dann als Information stehen. Hast du einen §14a-Wärmestrom-Tarif, trägst du ihn hier nach.
- **„PVGIS-Systemverluste ggf. zu hoch"**: Der Text sagt jetzt dazu, dass die 14 % eine **Annahme**
  der Prognose sind und keine Messung — und vor allem, **was passiert, wenn du sie senkst**: Deine
  Prognose (das SOLL) steigt, deshalb sinken Performance Ratio und SOLL-Erfüllung in
  *Auswertungen → Prognose vs. IST* und im Jahresbericht. **Deine gemessenen Werte ändern sich
  nicht.** Wirksam wird die Änderung erst, wenn du unter *Solarprognose* eine **neue Prognose
  abrufst** und speicherst; die bisherige bleibt als Historie erhalten und lässt sich jederzeit
  wieder aktivieren. Du darfst die Prognose auch bewusst als konservative Untergrenze stehen lassen.

**Es erscheint und verschwindet dadurch kein Befund** — es ändert sich der Text.
→ [Handbuch → Daten-Checker](HANDBUCH_DATEN_CHECKER.md)

---

## v4.0.6 — Vergleichbares vergleichen, Gemessenes behalten (August 2026)

> **Der Schwerpunkt dieser Version:** An etlichen Stellen stellte eedc zwei Zahlen nebeneinander, die
> gar nicht zueinander gehörten — ein Monat neben dem falschen Vorjahrgang, ein halber Tag neben einem
> ganzen, ein Durchschnitt neben Summen, eine gemessene Stunde neben der Prognose der Stunde davor.
> Diese Version zieht das gerade. **Drei Zahlen bewegen sich dabei sichtbar:** die gestrichelte
> Verbrauchs-Kurve im Live-Chart rückt **nach oben** (sie lag zu tief — das trifft jede frische
> Installation und jeden Betrieb ohne Home Assistant), die Vergleichs-Zelle der Summenzeile wird
> **kleiner**, und der Jahres-Ø-Preis passt sich den kWh und Euro darunter an.
>
> Dazu zwei Reparaturen, bei denen es nicht um Darstellung ging: ein frisch verbundener Connector
> **löschte** den Monatswert, und die Tagesreparatur bot einen Knopf an, der für ältere Tage nicht
> funktionieren konnte. Bei jedem Punkt steht, wen es betrifft und was zu tun ist.

### Werte-Tabelle: über mehrere Jahre stand die falsche Vergleichszahl daneben

**Betrifft dich das?** Wenn du unter **Auswertungen → Tabelle** den Vergleich einschaltest und
dabei einen Zeitraum wählst, der **mehr als ein Jahr** umfasst — insbesondere den Chip
**„Alle Jahre"**. Im Einzeljahr-Modus war nichts davon sichtbar.

Über einen mehrjährigen Zeitraum lagen mehrere Jahrgänge desselben Monats nebeneinander, und eedc
hat sie verwechselt: **jede Zeile bekam den jüngsten davon als „Vorjahr"**. Der Dezember 2025 stand
damit sich selbst gegenüber — zweimal dieselbe Zahl, Δ 0,0 % —, ältere Dezember bekamen einen
Jahrgang aus der Zukunft vorgesetzt. Dasselbe galt für Tageszeilen.

Was du jetzt siehst:

- **Jede Zeile steht ihrem eigenen Vorjahresmonat gegenüber** (Dezember 2025 dem Dezember 2024),
  unabhängig davon, wie lang der gewählte Zeitraum ist.
- **Gibt es diesen Vorjahresmonat nicht**, weil deine Aufzeichnung später beginnt, bleibt die
  Vergleichsspalte **leer („—")**. Es wird kein Ersatzwert eingesetzt und kein Δ von 0,0 % erfunden.
- **Der CSV-Export trägt dieselben Werte wie die Tabelle** — beide beantworten die Frage „womit
  vergleicht sich diese Zeile" jetzt an derselben Stelle im Code.

### Die Summenzeile stellt keine ungleich langen Zeiträume mehr gegenüber

**Betrifft dich das?** Denselben Bereich — und zusätzlich das **laufende Jahr**, dort war es
ebenfalls falsch.

Die unterste Zeile der Tabelle summiert die Spalte über ihr. Ihre **Vergleichs**-Zelle summierte
bisher schlicht alles, was im Vergleichsfenster lag — auch wenn das eine ganz andere Zeitspanne
war: über „Alle Jahre" 37 Monate neben 31, im laufenden Jahr die bisher gelaufenen Monate neben die
vollen zwölf des Vorjahrs. Das las sich als „+23,1 % gegenüber dem Vorjahr" und war keine Aussage
über deine Anlage, sondern über die unterschiedliche Anzahl der Monate.

Jetzt gilt: **die Summenzeile vergleicht nur, wenn jede angezeigte Zeile ein Gegenstück hat.**

- Im **laufenden Jahr** vergleicht sie damit sechs Monate mit denselben sechs Monaten des
  Vorjahrs — die Zahl in der Vergleichs-Zelle wird dadurch **sichtbar kleiner**, und sie stimmt.
- Über **„Alle Jahre"** bleibt die Vergleichs-Zelle leer, weil die ersten Monate deiner
  Aufzeichnung kein Vorjahr haben. **Damit das nicht wie ein Fehler aussieht, steht der Grund
  jetzt unter der Tabelle** — mit der Angabe, wie viele Monate bzw. Tage ohne Gegenstück sind.
  Die Δ-Werte der einzelnen Zeilen stehen unverändert vollständig darüber.
- Die **„aktuell"-Zelle** ist und bleibt die Summe der Spalte über ihr — daran ändert sich nichts.

**Was du tun musst: nichts.** Es ändern sich nur angezeigte Vergleichswerte, keine erfassten Daten.
→ [Handbuch → Bedienung §4.5 Tabelle](HANDBUCH_BEDIENUNG.md#45-tabelle-werte-werkbank) *(gemeldet von Rainer)*

### Monatsabschluss: „weicht ab" meckert nicht mehr die zweite Nachkommastelle an

**Betrifft dich das?** Wenn du im Monatsabschluss (**Einstellungen → Daten → Monatsdaten**) Felder
mit zugeordneter Datenquelle pflegst und dort fast überall der orange Hinweis „Sensor meldet X ·
gespeichert Y" stand — auch nach dem Speichern immer wieder an denselben Stellen.

Die Ursache war eine feste Vergleichsschwelle. Der Sensorwert kommt auf **eine** Nachkommastelle
gerundet an, der gespeicherte Wert trägt zwei — und schon galten **2,3** und **2,33** als
unterschiedlich, obwohl es dieselbe Messung ist. Weil sich daran durch Speichern nichts ändert,
kam der Hinweis nach jedem Öffnen wieder.

Was du jetzt siehst:

- **Verglichen wird mit der Genauigkeit des Sensorwerts.** Eine Nachkommastelle vom Sensor heißt:
  es wird auf eine Nachkommastelle verglichen. Liefert er mehr, wird auf höchstens drei Stellen
  verglichen. Reine Rundungsunterschiede melden sich damit nicht mehr.
- **Echte Unterschiede bleiben markiert.** Stehen z. B. 453,7 gegen 454,74, ist das keine Rundung,
  sondern gut eine Kilowattstunde Differenz — der Hinweis bleibt und ist berechtigt.
- Auch die Liste „andere Quelle" bietet einen Vorschlag nicht mehr an, der dem eingetragenen Wert
  im Rahmen dieser Genauigkeit ohnehin entspricht.

**Was du tun musst: nichts.** Es ändert sich nur, wann der Hinweis erscheint — keine erfassten Werte.
→ [Handbuch → Einstellungen §5.1 Monatsdaten & Monatsabschluss](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss) *(gemeldet von Rainer)*

### Monatsabschluss: „gespeicherten behalten" hält jetzt auch nach dem Speichern

**Betrifft dich das?** Wenn ein Zähler und dein gespeicherter Wert **wirklich** auseinanderlaufen —
also nicht bloß gerundet. Bisher konntest du „gespeicherten behalten" klicken, aber nach dem
Speichern und erneutem Öffnen stand derselbe orange Hinweis wieder da.

Das war mehr als lästig: „weicht ab" zählt in der Kopf-Ampel als **„prüfen"**. Ein Monat mit einer
echten Zähler-Differenz konnte damit nie „alles fertig" erreichen — ein Zustand, aus dem es keinen
Ausweg gab, obwohl der Knopf genau diesen Ausweg versprach.

Was du jetzt siehst:

- **Deine Entscheidung wird gespeichert.** Das Feld gilt als *geprüft* und zählt in der Kopf-Ampel
  als fertig — der Monat lässt sich abschließen.
- **Die Abweichung bleibt trotzdem sichtbar.** Das Etikett sagt „geprüft (weicht vom Sensor ab)",
  darunter steht weiter „Sensor meldet X · gespeichert Y · von dir behalten". Nichts wird
  weggeklickt: wer später wissen will, warum die Zahlen auseinandergehen, sieht es immer noch.
  „Sensorwert übernehmen" bleibt als Rückweg stehen.
- **Gemerkt wird, wogegen du bestätigt hast** — nicht bloß „bestätigt". Meldet der Zähler später
  einen anderen Wert, oder änderst du den gespeicherten Wert, ist die Bestätigung hinfällig und das
  Feld meldet sich wieder. Eine alte Entscheidung kann also keine neue Abweichung verdecken.

Das gilt für die Zählerfelder der Anlage **und** für die Felder deiner Komponenten (PV-Strings,
Speicher, Wärmepumpe, E-Auto, Wallbox …) — sonst hinge der Monat weiter an einer einzelnen
Komponente fest.

**Was du tun musst: nichts.** Bestehende Monate bleiben unverändert; die Bestätigung entsteht erst,
wenn du sie klickst.
→ [Handbuch → Einstellungen §5.1 Monatsdaten & Monatsabschluss](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss) *(gemeldet von Rainer)*

### Ein frisch verbundener Connector setzt den Monatswert nicht mehr auf 0

**Betrifft dich das?** Wenn du einen **Geräte-Connector** einrichtest (Hersteller-Cloud oder Gateway)
und deine PV-Erzeugung gleichzeitig **je Komponente** aus Home Assistant kommt — also der empfohlene
Fall, sobald du PV-Module als Komponenten führst. **Hier ging ein Wert verloren.**

Jedes Feld hat in eedc genau eine maßgebliche Quelle. Meldet eine Quelle die **Anlage als Ganzes**,
sperrt dieser Wert die Summe der Komponenten-Werte — sonst zählte dieselbe Erzeugung zweimal. Genau
das tat ein frisch verbundener Connector: Er meldet einen Anlagen-Gesamtwert, und der ist am Anfang
nur die Differenz zwischen zwei seiner Abrufe. Abends eingerichtet sind das **0,0 kWh** — und dieses
Bruchstück verdrängte die vollständige Summe aus Home Assistant. Der laufende Monat sprang auf 0.

Jetzt unterscheidet eedc, ob ein Wert den **ganzen Monat** abdeckt oder nur ein Stück davon. Ein
Wert, der erst seit heute Abend zählt, sperrt die Komponenten-Summe nicht mehr und wird vom ersten
vollständigen Beitrag ersetzt statt zu ihm addiert — die Doppelzählung, gegen die die Sperre steht,
bleibt damit verhindert. Deckt dein Connector den Monat ab, ändert sich nichts.

**Was du tun musst:** Der **laufende** Monat rechnet sich beim nächsten Aufruf von selbst richtig.
Hast du den 0-Wert damals über den **Monatsabschluss gespeichert**, steht er weiter in deinen
Monatsdaten — den einen Monat einmal öffnen und den Vorschlag übernehmen.
→ [Handbuch → Einstellungen §7 Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung) *(#361, aufgefallen bei der Bearbeitung von coolxmads Befund #353)*

### Live „Wetter heute": IST-Kurve und Prognose liegen wieder auf derselben Stunde

**Betrifft dich das?** Wenn du im **Cockpit → Live** den Block **„Wetter heute"** benutzt — also den
Verlauf von PV-Ertrag und Verbrauch mit der gestrichelten Prognose darüber.

Eine Stunde steht in eedc für die Zeit **davor**: Der Punkt bei **11** trägt, was zwischen 10:00 und
11:00 passiert ist — so wie ein Zählerstand um 11:00 die Stunde davor abschließt. Alle
Prognose-Quellen, das Energieprofil und die Auswertungen halten das so. Dieser eine Block hielt sich
nicht daran: Er schrieb im Tooltip „11:00–12:00 Uhr" und legte gleichzeitig seine **gemessene**
PV-Kurve eine Spalte zu früh ab. Wer beide Sichten offen hatte, las für dieselbe Stunde zwei
verschiedene Zeitspannen — und die Prognose sah aus, als käme sie eine Stunde zu spät.

Was du jetzt siehst:

- **Der Tooltip nennt überall dieselbe Zeitspanne** („10:00–11:00 Uhr" am 11-Uhr-Punkt), im Cockpit
  wie unter Auswertungen → Prognose.
- **Die gemessene Kurve liegt Spalte für Spalte neben der Prognose** derselben Stunde. Die
  Abweichung, die du siehst, ist ab jetzt die echte Prognose-Abweichung und kein Zeitversatz.
- **Die laufende Stunde erscheint nicht mehr als Einbruch.** Bisher wurde die gerade erst
  angefangene Stunde als vollständiger Mittelwert gezeichnet; jetzt endet die IST-Kurve mit der
  letzten vollständigen Stunde.
- **Sonnenauf-/-untergang, Sonnenhöchststand und das hervorgehobene Wettersymbol** stehen in der
  Stunde, die den Zeitpunkt wirklich enthält (05:56 Uhr gehört zu 05:00–06:00).

**Frisch eingerichtet oder ohne Home Assistant: auch die gestrichelte Verbrauchs-Kurve lag eine
Stunde zu früh.** eedc lernt dein typisches Verbrauchsprofil aus den letzten sieben Tagen. Solange
es dafür noch keine eigenen Aufzeichnungen hat, nimmt es die Werte direkt aus Home Assistant oder —
im Standalone-Betrieb — aus den MQTT-Daten, und diese beiden Wege ordneten die Stunden vorwärts zu.
Nach ein paar Tagen Aufzeichnung stimmte die Kurve von selbst; jetzt stimmt sie ab der ersten
Stunde. **Bestehende Anlagen waren nie betroffen.**

**Dieselben beiden Wege rechneten die Stunde außerdem zu niedrig — hier bewegt sich die Kurve
sichtbar.** Im Standalone-Betrieb wurde nur der Verbrauch zwischen dem ersten und dem letzten
Messpunkt **innerhalb** der Stunde gezählt; das letzte Stück bis zum Stundenschlag fiel jedes Mal
heraus, bei einem Messpunkt alle fünf Minuten rund **8 %**. Und beim Weg über Home Assistant zählte
eine Stunde, für die gar keine Aufzeichnung vorlag, als **gemessene Null** und zog den Durchschnitt
nach unten — ein einziger Tag ohne Daten drückte jede Werktags-Stunde auf vier Fünftel. Beides ist
behoben: Gemessen wird jetzt von Stundengrenze zu Stundengrenze, und **eine Stunde ohne Messung
wird ausgelassen statt als Null gezählt**. Bleibt für eine Stunde gar nichts übrig, setzt eedc dort
seinen Standardwert ein und behauptet nicht, du hättest nichts verbraucht. **Deine gestrichelte
Verbrauchs-Kurve liegt dadurch höher als vorher — sie lag zu tief.**

**An deinen erfassten Daten ändert sich nichts.** Tagessummen, Kacheln und alle Auswertungen
bleiben, wie sie waren; betroffen ist allein die gelernte Verbrauchs-Prognose im Live-Chart.
→ [Handbuch → Prognosen §3 Wo die Prognosen erscheinen](HANDBUCH_PROGNOSEN.md#3-wo-die-prognosen-in-der-app-erscheinen) *(gemeldet von Rainer)*

### Stundenvergleich: die Σ-Zeile vergleicht nur noch den bisher gelaufenen Tag

**Betrifft dich das?** Wenn du unter **Auswertungen → Prognose** in die Tabelle
**„Stundenvergleich heute"** schaust. **Hier ändert sich eine angezeigte Zahl.**

Ganz unten in der Tabelle steht die Σ-Zeile. Sie summierte bisher die Prognose des **ganzen** Tages
und stellte sie dem IST **bis jetzt** gegenüber. Mittags las sich das an einer Beispielanlage als
`Σ 78,1 ▲ 52,0` gegen `IST 26,1` — eine Abweichung von 52 kWh, die vor allem aussagte, dass der Tag
noch nicht vorbei war. Am Abend schrumpfte dieselbe „Abweichung" von allein wieder zusammen.

Jetzt vergleicht die Zeile **dieselben Stunden auf beiden Seiten** — bis zur letzten Stunde, für die
eine Messung vorliegt. Aus denselben Daten wird damit `Σ 30,2 ▲ 4,1 (16 %)` gegen `IST 26,1`, und
darunter steht, worauf sich das bezieht: **`bis 13:00`**. Die **prozentuale** Abweichung ist neu.

- **Die Σ-Zeile ist damit nicht mehr die Tagesprognose** — die steht unverändert in den Kacheln
  oben („Heute"), zusammen mit „Verbleibend".
- **Ist der Tag durch**, entfällt die Kennzeichnung und die Zeile zeigt wieder die vollen
  Tagessummen — wie bisher.
- **Für einen Tag ohne jede Messung** steht dort die Prognosesumme und **keine** Abweichung. Ein
  „0 %" gegen ein IST, das es noch gar nicht gibt, wäre eine Behauptung.

**Und die Abweichungen in den Stundenzeilen darüber sind jetzt vollständig.** Bisher blendete eedc
sie aus, wenn sie sehr klein waren — das traf je Spalte unterschiedlich zu, und in derselben Zeile
trugen OpenMeteo und Solcast eine Abweichung, die eedc-Spalte daneben nicht. Das sah aus, als fehlte
ein Wert. **Sobald für eine Stunde ein IST vorliegt, steht die Abweichung in jeder Prognosespalte** —
ein Volltreffer heißt jetzt sichtbar `± 0,0`. Bleibt eine Spalte leer, heißt das eindeutig: für
diese Stunde gibt es noch keine Messung.

**Was du tun musst: nichts.** Es ändert sich nur, was verglichen wird — an deinen erfassten Daten
und an allen anderen Kennzahlen ändert sich nichts.
→ [Handbuch → Prognosen §3 Stundenvergleich heute](HANDBUCH_PROGNOSEN.md#stundenvergleich-heute--was-die-abweichungen-sagen) *(gemeldet von Rainer)*

### Cockpit → Jahr: der Ø-Preis passt wieder zu den kWh und Euro darunter

**Betrifft dich das?** Wenn deine Strompreise über das Jahr geschwankt haben — durch einen
Tarifwechsel oder einen dynamischen Tarif — und du im **Cockpit → Jahr** auf die Kachel
**„Ø-Preis Netz"** (bzw. die Einspeisevergütung daneben) schaust. **Hier ändert sich eine
angezeigte Zahl.**

In einem gemeldeten Fall stand in derselben Kachel oben **28,0 ct** und darunter
**„559 kWh · 210,45 €"** — das sind rechnerisch 37,6 ct. Zwei Zahlen, eine Kachel. Die Ursache: Der
Jahresdurchschnitt war das **ungewichtete Mittel der zwölf Monatspreise**, während kWh und Euro
darunter Summen sind. Ein teurer Januar mit 400 kWh wog damit genauso viel wie ein billiger Juli mit
20 kWh.

Jetzt zählt jeder Monat **mit der Menge, die in ihm geflossen ist**. Der Durchschnitt oben und die
Summen darunter beschreiben damit dieselbe Rechnung. Monate ohne Menge fallen aus beiden Summen
heraus. Dasselbe gilt für den Ø-Wert der Einspeisevergütung.

**Und das grüne „Aktuell"-Badge markiert wieder genau einen Tarif.** Unter **Einstellungen →
Strompreise** trug es bisher **jeder** Tarif ohne Enddatum — bei drei aufeinander folgenden Tarifen
also dreimal. Es zeigt jetzt den Tarif, mit dem eedc heute tatsächlich rechnet: gültig am heutigen
Tag und je Verwendung der jüngste. **Standard- und Spezialtarif** (Wärmepumpe, Wallbox) können
weiterhin gleichzeitig aktuell sein — das sind verschiedene Verwendungen.

**Was du tun musst: nichts.** Beides ist reine Anzeige — deine Kosten, Erträge und der Netto-Ertrag
wurden nie aus dieser Kachel gerechnet und ändern sich nicht.
→ [Handbuch → Einstellungen §2.2 Strompreise](HANDBUCH_EINSTELLUNGEN.md#22-strompreise) *(gemeldet im Forum von Algie)*

### Datenquellen: das Speicher-Feld „Ladung" heißt auch dort, wie es gemeint ist

**Betrifft dich das?** Wenn du einen **Speicher** hast, dessen Wechselrichter die Ladung getrennt
nach PV-Anteil und Netzanteil meldet (z. B. Kostal Plenticore mit `charge_from_pv` und
`charge_from_grid`). **Hier kann eine Zahl falsch erfasst worden sein.**

Auf der Zuordnungs-Fläche standen **„Ladung"** und **„Netzladung"** untereinander — das liest sich
wie zwei Hälften, die man zusammensetzt. Gemeint ist es anders: **„Ladung" ist die Gesamtmenge,
Netzladung eingeschlossen**, und „Netzladung" sagt nur, wie viel *davon* aus dem Netz kam. Wer den
PV-Anteil auf „Ladung" legte, verlor die Netzladung in der Gesamtmenge und zählte sie zugleich
doppelt (im gemeldeten Fall 421 statt der gemessenen 494 kWh).

Das eindeutige Label **„Ladung (gesamt, inkl. Netz)"** gibt es im Monatsabschluss schon länger — die
Datenquellen-Fläche zeigte es nur nicht an. Jetzt sagen beide Flächen dasselbe.

**Zweitens: „Ø Ladepreis" wird nicht mehr als zuordenbares Feld angeboten.** Es ist ein Monatswert in
ct/kWh, für den es gar keinen Sensor- oder Topic-Weg gibt — ein zugeordneter Sensor bewirkte nichts,
löste aber eine Daten-Checker-Meldung aus. Erfassen kannst du ihn weiterhin im **Monatsabschluss**,
per **CSV-Import** und über den **errechneten Vorschlag** bei dynamischem Tarif. Hast du heute eine
Quelle darauf gesetzt, siehst du das Feld weiter und kannst sie über **Keine** entfernen.

**Was du tun musst:** Wenn auf „Ladung" nur dein **PV-Ladezähler** liegt, stell das Feld auf einen
Zähler um, der **PV und Netz zusammen** führt. Liefert dein Gerät die beiden nur getrennt, addierst
du sie in Home Assistant zu einem Helfer und ordnest diesen zu. **Bestehende Zuordnungen ändert eedc
nicht von selbst** — sonst verschwände eine Einstellung, die du bewusst gesetzt hast.
→ [Handbuch → Einstellungen §7.3 Was muss zugeordnet werden](HANDBUCH_EINSTELLUNGEN.md#73-was-muss-zugeordnet-werden--und-was-nicht) *(gemeldet im Forum von MartyBr)*

### „Tag neu aggregieren" reicht jetzt so weit zurück wie Home Assistant

**Betrifft dich das?** Wenn der Daten-Checker Tage ohne Werte meldet, die **länger als rund zehn Tage**
zurückliegen, und der angebotene Reparatur-Knopf mit *„keine Live-/MQTT-Daten gefunden"* abbrach.

Der Daten-Checker prüft 90 Tage weit zurück und findet die Lücken in der HA-**Langzeitstatistik**.
Die Reparatur holte ihre Stundenkurve aber aus der HA-**Historie** — und die hebt Home Assistant
standardmäßig nur zehn Tage lang auf. Für ältere Tage stieg der Lauf aus, **bevor** er die Zähler
überhaupt anfasste. Im gemeldeten Fall: 39 Tage zwischen dem 16.06. und dem 30.07., jeder mit einem
Knopf, der nicht funktionieren konnte. **Falsch war das Angebot, nicht deine Bedienung.**

Findet die Reparatur auf dem regulären Weg nichts, holt sie dieselbe Stundenkurve jetzt aus der
**Langzeitstatistik** — demselben Weg, den „Lücken aus HA-LTS nachfüllen" seit jeher nutzt. Das gilt
für **„Tag neu aggregieren"** und für **„Mehrere Tage neu aggregieren"**.

**Und wenn es trotzdem nicht geht, sagt die Meldung, woran es liegt** — statt pauschal „keine Daten":

- **keine Leistungs-Zuordnung** — dann führt der Weg zu Datenquellen, dort fehlt eine Quelle;
- **Home Assistant nicht erreichbar** — ein Verbindungsproblem, später erneut versuchen;
- **Home Assistant hat für diesen Tag selbst nichts** — dann lässt sich der Tag nicht füllen. Das ist
  keine Fehlfunktion: was HA nie aufgezeichnet hat, kann eedc nicht nachholen.

**Was du tun musst:** Wenn du gemeldete Lücken bisher vergeblich zu reparieren versucht hast — probier
es noch einmal. **„Lücken aus HA-LTS nachfüllen" verhält sich unverändert** und bleibt strikt
additiv: bestehende Tage werden nicht überschrieben.
→ [Handbuch → Energieprofil §4 Reparatur & Pflege](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege) *(gemeldet im Forum von dietmar1968)*

### Daten-Checker: ein Anlagen-Ausbau ist keine Einspeise-Anomalie

**Betrifft dich das?** Wenn du deine Anlage **in Stufen erweitert** hast und der Daten-Checker seither
meldet: *„Einspeisung > 3× Vorjahr"*.

Diese Prüfung vergleicht jeden Monat mit demselben Monat des Vorjahrs — dahinter steht der Verdacht
auf einen Eingabefehler (Faktor 10) oder einen Zählertausch ohne Reset. Wer 2024 aber mehr Module am
Netz hatte als 2023, erzeugt den Sprung selbst. Und weil der Vergleich an den Monatsdaten hängt und
nicht an einem Zeitfenster, wären diese Meldungen **nie von allein verschwunden**: im gemeldeten Fall
drei Stück, die niemand beheben konnte.

Die Prüfung setzt für ein Monatspaar jetzt aus, wenn die **installierte Erzeugerleistung** zwischen
den beiden Monaten um mindestens **10 %** gewachsen ist.

**Warum aussetzen statt die Schwelle mitwachsen zu lassen:** Die Einspeisung ist eine Differenz —
Erzeugung minus Eigenverbrauch. Bleibt dein Verbrauch gleich, landet vom Zubau fast alles im Netz. Im
gemeldeten Fall wuchs die Anlage auf das Vierfache, die Mai-Einspeisung auf das Fünfzehnfache
(61 → 888 kWh). Eine aus der kWp abgeleitete Schwelle wäre geraten und hätte genau diesen Fall auch
nicht gefangen.

**Nur für die Einspeisung.** Beim **Netzbezug** wäre ein PV-Zubau die falsche Erklärung: der sinkt mit
mehr PV und steigt mit neuen Verbrauchern (Wärmepumpe, E-Auto, Wallbox). Dort bleibt die Meldung.

**Was du tun musst: nichts** — die Meldungen verschwinden beim nächsten Prüflauf.
→ [Handbuch → Daten-Checker §4.5 Monatsdaten – Plausibilität](HANDBUCH_DATEN_CHECKER.md#45-monatsdaten--plausibilitaet) *(gemeldet von kingcap1, #354)*

### Daten-Checker: fehlt einem Zähler die Statistik, führt der Weg jetzt über die HA-Oberfläche

**Betrifft dich das?** Wenn der Daten-Checker meldet, dass ein zugeordneter Zähler **nicht in der
Home-Assistant-Langzeitstatistik** steht oder **keine Summen-Spalte** führt.

Bisher riet der Hinweistext zuerst dazu, die `configuration.yaml` zu öffnen und dort `state_class`
nachzutragen. Das setzt voraus, dass du Textdateien in Home Assistant pflegst — und viele tun das
bewusst nicht.

Was du jetzt liest: Der empfohlene Weg ist ein **Verbrauchszähler-Helfer über die Oberfläche**
(**Einstellungen → Geräte & Dienste → Helfer**) auf den vorhandenen Sensor — **ohne Zyklus**, also
mit Zurücksetzen „nie". Der Helfer bringt die nötigen Angaben von sich aus mit, und sein Name bleibt
derselbe, wenn du später das Gerät tauschst; du wechselst dann nur die Quelle. Der YAML-Weg steht
weiterhin da, aber als Nebensatz für alle, die ihn ohnehin gehen.

**Ein Hinweis gehört dazu:** Ein neuer Helfer **beginnt bei null** — vergangene Monate sammelt Home
Assistant nicht nach. Das ist keine Eigenart des Helfers, das gilt für jeden Weg.

**Das gilt jetzt für alle vier Meldungen dieser Prüfung.** Eine davon nannte bisher überhaupt keinen
Weg, sondern nur das Ziel („`state_class: total_increasing` setzen") — wer sie las, wusste hinterher,
*was* fehlt, aber nicht, *wie* man es behebt. Und die beiden Meldungen zur fehlenden Summen-Spalte
standen bis jetzt gar nicht im Handbuch; die Melde-Tabelle ist vollständig.

**Was du tun musst: nichts.** Es ändert sich nur der Text im Daten-Checker, keine Zahl und keine
Zuordnung.
→ [Handbuch → Daten-Checker §5.1 state_class-Probleme beheben](HANDBUCH_DATEN_CHECKER.md#51-state_class-probleme-bei-ha-sensoren-beheben) *(gemeldet von Rainer)*

### HA-Export: kurze Zahlen statt Nachkommastellen für jede Größe

**Betrifft dich das?** Wenn du die eedc-Sensoren per **MQTT** an Home Assistant übergibst
(**Einstellungen → Integration → MQTT-Export**).

Bisher bekam jeder Sensor dieselben zwei Nachkommastellen — auch dort, wo sie nichts aussagen: bei
einer Jahres-Erzeugung von 12.345,67 kWh sind die beiden letzten Stellen reine Anzeige-Länge.

Was du jetzt siehst — gerundet wird **nach Größenart**:

- **Energie und Mengen** (kWh, kWh/kWp, km, kg CO₂) — **ganze Zahlen**.
- **Geld** (€) — zwei Stellen, also auf den Cent.
- **Prozent** — eine Stelle.
- **Leistung** (kW) und die übrigen Kennwerte (COP, Zyklen, Rang) — zwei Stellen.

**Kleine Werte verschwinden dabei nicht.** Ein Wert, der beim Runden auf 0 fiele, obwohl er nicht 0
ist, bekommt so viele Stellen wie nötig — aus 0,35 kW wird keine 0, und die Rest-Prognose am Abend
bleibt sichtbar.

**Was du tun musst: nichts.** Sensor-Namen, Einheiten und die Anzahl der Entitäten sind unverändert;
es ändert sich nur die Länge der Zahl. Deine bisherige HA-Historie bleibt, wie sie ist.
→ [Sensor-Referenz §11 Export-Sensoren](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha) *(gemeldet von Rainer)*

---

## v4.0.5 — Eine Zahl je Kennwert: Preise je Monat, CO₂ auf dem Eigenverbrauch (Juli 2026)

> **Der Schwerpunkt dieser Version:** An mehreren Stellen nannten zwei Sichten dieselbe Größe und
> zeigten trotzdem zwei verschiedene Zahlen — beim Netto-Ertrag, bei der CO₂-Einsparung, beim
> Strompreis eines vergangenen Monats. Diese Version zieht sie zusammen. **Einige Zahlen bewegen
> sich dadurch sichtbar.** Bei jedem Punkt steht, wen es betrifft und in welche Richtung es geht.

### Strompreise: jeder Monat rechnet mit dem Tarif, der damals galt

**Betrifft dich das?** Wenn du deinen Tarif **nach** dem Import deiner Historie angelegt hast oder
seither eine **Preiserhöhung** eingetragen hast.

An mehreren Stellen nahm eedc bisher den **heute** gültigen Tarif und rechnete damit auch die
Vergangenheit. Eine Preiserhöhung schrieb so rückwirkend die ganze Historie um. Jetzt gilt für jeden
Monat der Tarif, der in diesem Monat gültig war.

Was du davon merkst:

- **Monatsbericht sowie die Wärmepumpen- und Speicher-Karte** rechnen je Monat. Die
  Wärmepumpen-Karte hat bisher die Energien der gesamten Laufzeit summiert und einmal mit dem
  heutigen Preis multipliziert.
- **Cockpit → Tag** nutzt jetzt denselben abgerechneten Monatsdurchschnitt wie Monat und Jahr. Wer
  einen dynamischen Tarif hat und diesen Durchschnitt pflegt, sah dort bisher den Referenzpreis —
  die Summe der Tage passte nicht zum Monat, und „Ø-Preis Netz" nannte je Ebene eine andere Zahl.
- **Auswertungen → Aussichten** bewerten die zurückliegenden Monate ebenfalls mit dem damaligen
  Preis, die entgangene Einspeisevergütung eingeschlossen. Die Hochrechnung nach vorn bleibt beim
  heutigen Tarif — dort ist er richtig.

Und damit der Fall gar nicht erst entsteht:

- **Beim ersten Tarif einer Anlage** schlägt „Gültig ab" jetzt das **Inbetriebnahme-Datum** vor statt
  „heute" — so macht es der Einrichtungs-Assistent seit jeher. Ab dem zweiten Tarif bleibt „heute"
  richtig, das ist ein Tarifwechsel. Am Feld steht der Hinweis, dass frühere Monate mit dieser
  Vorbelegung rechnen.
- **Der Daten-Checker meldet Monate ohne Tarif-Abdeckung** — mit ihrer Anzahl und dem Hinweis, dass
  eedc dort mit der 30-ct-Vorbelegung rechnet. Die Prüfung gab es schon, sie hing aber am
  Inbetriebnahme-Datum der Anlage und wurde bei frischen Installationen still übersprungen.
- **Das Feld „Ø Strompreis" im Monatsabschluss** richtete sich nach deiner **heutigen** Vertragsart.
  Wer von dynamisch auf fest gewechselt ist, kam an den abgerechneten Durchschnitt eines Altmonats
  nicht mehr heran. Jetzt entscheidet der Monat, um den es geht.

**Was du tun musst: nichts.** Deine gepflegte Tarif-Historie wirkt ab jetzt rückwärts mit.

### Speicher: der Börsenpreis ist kein Ladepreis

**Betrifft dich das?** Wenn du einen Speicher hast, ihn aus dem Netz lädst und **keinen Preis-Sensor**
dafür zugeordnet hast.

Die Kachel **„Batterieladung Netz"** zeigte in einem gemeldeten Fall 6,4 ct/kWh, während der Betreiber
28,67 ct zahlt. Ohne zugeordneten Preis-Sensor sprang der **EPEX-Börsenpreis** als Stundenpreis ein —
gedacht als Näherung für dynamische Tarife, bei einem Festpreis aber schlicht der falsche Preis. Er
gewann zudem gegen den von Hand eingetragenen Wert.

Der Börsenpreis kommt jetzt nur noch bei **ausdrücklich dynamischem Tarif** zum Einsatz; sonst rechnet
eedc mit deinem gepflegten Ladepreis und ersatzweise mit dem Arbeitspreis. **Deine ausgewiesenen
Ladekosten steigen dadurch auf den Wert, den du tatsächlich zahlst.**

**Wenn du einen dynamischen Tarif hast**, trag ihn unter **Einstellungen → Strompreise** mit der
Vertragsart **„Dynamischer Tarif"** ein — sonst rechnet eedc ab jetzt mit deinem
Referenz-Arbeitspreis statt mit dem Börsenpreis. Das Feld ist ein optionales Auswahlfeld und bei
vielen Anlagen leer.

Dazu passend: Die Kachel behauptete pauschal „aus der Strompreis-Mitschrift", auch wo der Preis aus
dem Tarif kam. Sie nennt jetzt die tatsächliche Herkunft — und sagt „Herkunft unbekannt", statt zu
raten.

### Der Strompreis-Sensor lässt sich wieder zuordnen

**Betrifft dich das?** Wenn du einen **dynamischen Tarif** (Tibber, aWATTar, EPEX) hast und den
stündlichen Preis aus Home Assistant mitschreiben willst.

Bis v3 gab es dafür im Sensor-Mapping-Wizard einen Slot „Strompreis". Mit der neuen Oberfläche ist er
ersatzlos entfallen — das Backend las ihn weiter, neu zuordnen ging aber nicht mehr. Unter
**Einstellungen → Datenquellen** steht er jetzt wieder zur Verfügung. **Bestehende Zuordnungen aus v3
waren nie betroffen** und tauchen mit dem Slot wieder auf.

Drei Dinge dazu:

- Er erscheint **nur bei dynamischem Tarif**. Bei einem Festpreis gehört der Preis in die Stammdaten;
  ein angebotener Preis-Slot verleitet sonst dazu, sich einen Konstanten-Sensor zu bauen.
- Er ist **nur über Home Assistant** belegbar. Über MQTT kommt kein Preis herein, und ein erwartetes
  Topic, das niemand bedient, hätte in der Abdeckungs-Prüfung eine Lücke gemeldet, die sich nicht
  schließen lässt.
- Er speist die **Strompreis-Mitschrift**: den Ø-Bezugspreis und den Ø-Ladepreis der
  Speicher-Netzladung.

### Netto-Ertrag: vier Sichten, eine Zahl

**Betrifft dich das?** Zwei Gruppen: Anlagen mit **Regelbesteuerung** und Anlagen mit einem
**Balkonkraftwerk**.

**Bei Regelbesteuerung** zogen bisher nur das Cockpit und die Jahres-Prognose der Aussichten die
Umsatzsteuer auf den Eigenverbrauch ab. **Jahresbericht-PDF, der HA-Sensor `netto_ertrag_euro` und die
bisherigen Erträge der Aussichten** taten es nicht — diese drei Zahlen lagen um den vollen USt-Betrag
zu hoch (im Testfall 68,40 € auf 212 €). Sie **sinken** jetzt auf den Wert, den das Cockpit schon
vorher nannte. Weil die bisherigen Erträge den ROI-Fortschritt tragen, bewegen sich Amortisation und
Break-Even-Jahr mit.

**Beim Balkonkraftwerk** hatte jede der vier Sichten die beiden Erfassungswege anders kombiniert: die
Aussichten zählten den Eigenverbrauch doppelt, Cockpit und PDF ließen ein Balkonkraftwerk **ohne**
erfasste Erzeugung ganz weg, und der HA-Sensor trug die BKW-Ersparnis gar nicht. Jetzt entscheidet
eedc je Gerät und Monat, welcher der beiden Werte trägt. **Die Richtung hängt an deiner Erfassung:**
wer Erzeugung **und** Eigenverbrauch pflegt, sieht in den Aussichten weniger — die Doppelzählung ist
weg; wer nur den Eigenverbrauch pflegt, sieht in Cockpit, PDF und HA-Sensor mehr.

**Anlagen ohne Regelbesteuerung und ohne Balkonkraftwerk sind unverändert.**

### Dienstwagen: der Firmenwagen bringt der Anlage keinen Gewinn mehr

**Betrifft dich das?** Nur wenn du ein **E-Auto als Firmenwagen** oder eine Wallbox mit
**„ausschließlich dienstliches Laden"** erfasst hast. Alle anderen Anlagen sind unberührt.

Wer PV-Strom in einen Firmenwagen lud, bekam ihn bisher als eingesparten Netzbezug gutgeschrieben
(30 ct) und zahlte nur die entgangene Einspeisevergütung dagegen (8 ct) — netto 22 ct Gewinn je
Kilowattstunde, die das Haus nie verbraucht hat. In der Beispielrechnung stand die Anlage **mit**
Dienstwagen damit über derselben Anlage ohne Auto: verschenkter Strom war profitabler als verkaufter.

Der dienstlich geladene Strom wird jetzt mit dem Netzbezugspreis gegengerechnet. Im gemessenen
Beispiel fällt der Netto-Ertrag von 196 € auf 152 €; die Anlage ohne Auto liegt mit 168 € dazwischen,
wo sie hingehört. Die Erstattung deines Arbeitgebers steht weiterhin als Ertrag daneben — erst der
**Saldo** ist dein Vorteil.

**Eigenverbrauch, Eigenverbrauchsquote und Autarkie bleiben exakt gleich.** Der Strom ist hinter dem
Zähler verbraucht worden, daran rüttelt niemand — korrigiert ist ausschließlich die Bewertung in Euro.

Dieselbe Korrektur greift an drei weiteren Stellen, die das Kennzeichen bisher übersahen:

- **Komponenten → E-Auto und → Wallbox** wiesen den Dienstwagen voll als private Ersparnis aus — in
  seiner eigenen Karte und, weil die Ladung anteilig verteilt wird, zusätzlich in der Ersparnis der
  privaten Fahrzeuge und jeder Wallbox. Das Fahrzeug bleibt mit allen gemessenen Größen sichtbar
  (Kilometer, Ladung, PV-Anteil); nur seine Euro- und CO₂-Ersparnis steht auf 0 und ist als dienstlich
  gekennzeichnet.
- **Der HA-Sensor `netto_ertrag_euro`** zog die dienstlichen Ladekosten gar nicht ab, während Cockpit
  und Aussichten es taten. Er nennt jetzt dieselbe Zahl wie die Kachel daneben.
- **Ein dienstliches Fahrzeug, das ins Haus entlädt** (V2H), zählte in den HA-Sensoren als privater
  Eigenverbrauch.

**Was du tun musst: nichts.** Die Korrektur wirkt beim nächsten Aufruf.

### CO₂: eine neue Sicht — und die alte Zahl daneben war zu hoch

**Neu in Cockpit → Jahr/Gesamt: der Block „CO₂-Bilanz".** Er zeigt Monat für Monat, wie viel CO₂ deine
Anlage vermieden hat, getrennt nach den drei Quellen: **PV-Eigenverbrauch** (vermiedener Netzstrom),
**Wärmepumpe** (vermiedene fossile Wärme) und **E-Mobilität** (vermiedener Kraftstoff). Die Autarkie
desselben Monats läuft als Linie mit. Wie jeder Block lässt er sich auf Vollbild stellen, dort auf
**Tabelle** umschalten und als CSV exportieren. Darüber stehen zwei Kennwerte: „CO₂ eingespart" ist
die Summe des **gewählten Jahres**, „CO₂ kumuliert" die **gesamte Historie**.

**Nicht zu verwechseln mit der CO₂-Amortisation** unter Auswertungen → CO₂: die beantwortet, wann die
Herstellungs-CO₂ deiner Komponenten wieder eingespielt ist, und rechnet immer über die ganze Laufzeit.
Der neue Block beantwortet, wann du wie viel gespart hast.

**Und damit zur Korrektur — sie betrifft jede Anlage:** *Gespart ist, was du selbst verbraucht hast.*
Eingespeister Strom spart bei dir kein CO₂; er verdrängt Netzstrom beim Abnehmer, nicht in deinem
Haus. Die Seite **Auswertungen → CO₂** und die Spalte **CO₂-Einsparung** in **Auswertungen → Tabelle**
rechneten bisher auf der **gesamten Erzeugung** und schrieben damit auch der eingespeisten
Kilowattstunde die volle Vermeidung gut.

**Die Zahl dort wird kleiner** — bei einer Anlage, die etwa die Hälfte einspeist, ungefähr um die
Hälfte. **Das ist eine Korrektur, keine Verschlechterung: deine Anlage hat nicht weniger gespart, sie
hat nie so viel gespart, wie dort stand.** Gleichzeitig kommt etwas dazu: **Wärmepumpe und
E-Mobilität zählen auf dieser Seite jetzt mit** — sie fehlten dort bisher ganz. Wer beides hat, sieht
die Differenz entsprechend kleiner ausfallen.

**Was sich nicht ändert:** Eigenverbrauch, Autarkie, alle Euro-Werte — und der **CO₂-Sensor in Home
Assistant**. Der rechnete schon vorher richtig; er war es, von dem die Seite abwich. Auswertungen →
CO₂, der neue Block in Cockpit → Jahr und der HA-Sensor nennen ab jetzt dieselbe Zahl. Vorher waren es
drei.

**Eine Feinheit für die Tabelle:** Die Spalte heißt jetzt **„CO₂-Einsparung (PV)"** und zeigt bewusst
nur den PV-Anteil — für Monate wie für Tage, damit sich Tageszeilen zum Monat aufaddieren. Erzeugte
Wärme und gefahrene Kilometer erfasst eedc nur monatlich; sie lassen sich nicht auf einzelne Tage
herunterbrechen. Die vollständige Bilanz steht auf der CO₂-Seite.

### Balkonkraftwerk mit Akku: ein Weg, und der steht jetzt in der App

**Betrifft dich das?** Nur wenn dein Balkonkraftwerk einen Akku hat (Zendure, Anker SOLIX und
Verwandte).

**Der Akku gehört als eigene Komponente erfasst:** neu anlegen, Typ **Speicher**, und unter **Gehört
zu** das Balkonkraftwerk wählen. Dann hat er alles, was ein Hausspeicher auch hat — Live-Leistung,
Ladestand, einen eigenen Knoten im Energiefluss sowie Tages- und Stundenwerte. **Das ging immer schon
so**; neu ist, dass eedc es sagt und dass der **Einrichtungs-Assistent** diese Zuordnung jetzt
ebenfalls anbietet. Bisher fand man sie nur, wenn man später eine Komponente bearbeitete.

**Die beiden Felder „Speicher Ladung/Entladung" direkt am Balkonkraftwerk bleiben, lassen sich aber
nicht mehr auf einen Sensor legen.** Sie kannten nur einen Monatswert; für Tagesverlauf und
Energiefluss hat das nie gereicht. **Gepflegte Werte bleiben vollständig erhalten** und im
Monatsabschluss wie im CSV-Import weiter änderbar — es verschwindet nichts. Wer sie benutzt hat,
findet im **Daten-Checker** einen Hinweis mit dem Umstellungsweg.

**Ein Fehler bei MQTT ist behoben** — die einzige Stelle, an der eine Zahl falsch war: Wer den
BKW-**Eigenverbrauch** per MQTT veröffentlicht hat, bekam ihn auf denselben Kanal gelegt wie die
**Erzeugung**. In der „Heute"-Kachel stand dann der Eigenverbrauch statt der Erzeugung — aus 10 kWh
Erzeugung wurden 4 kWh. Ab dem Update steht die Kachel wieder richtig. **Über Home Assistant
zugeordnete Sensoren waren nie betroffen.**

**Zum Feld „Eigenverbrauch" beim Balkonkraftwerk, damit niemand sucht:** dafür gibt es weiterhin nur
den Monatswert, keinen Tages- oder Live-Wert. Das ist Absicht — normalerweise leitet eedc den
BKW-Eigenverbrauch aus Erzeugung minus Einspeisung ab; das Feld ist die optionale Verfeinerung für
den Fall, dass jemand ihn direkt misst.

### Balkonkraftwerk: die Komponenten-Karte zeigt endlich eine Ersparnis

**Betrifft dich das?** Wenn du ein Balkonkraftwerk hast und — wie vorgesehen — nur seine **Erzeugung**
erfasst.

Unter **Komponenten → Balkonkraftwerk** standen dort bisher **0 € Ersparnis**: die Auswertung
bewertete ausschließlich einen separat gepflegten Eigenverbrauch, und den schreibt weder der Sensor-
noch der MQTT-Pfad. Das Cockpit hat dieselbe Energie auf der Nachbarseite immer bewertet. Jetzt leitet
die Karte den Eigenverbrauch aus der Hausbilanz ab — bei 1.000 kWh Erzeugung und 400 kWh Einspeisung
sind das **180 € statt 0 €**. Steht neben dem Balkonkraftwerk eine Dachanlage, bekommt es seinen
**Anteil** an der Erzeugung: an einem Hauszähler ist nicht messbar, welches Modul die verbrauchte
Kilowattstunde geliefert hat.

**Und sie rechnet mit deinem Strompreis.** Dieselbe Karte hat bisher fest mit **30 ct/kWh** gerechnet,
unabhängig vom gepflegten Tarif und über die ganze Historie mit einem einzigen Preis. Jetzt gilt für
jeden Monat der Tarif, der damals galt. Wer über oder unter 30 ct liegt, sieht die Ersparnis
entsprechend steigen oder fallen.

**Ohne Einspeisezähler sagt die Karte das jetzt.** Ein Balkonkraftwerk ohne Hauszähler-Erfassung
(typisch in der Mietwohnung) hat keine Bilanz, aus der sich ein Eigenverbrauch ableiten ließe. Statt
still **0 €** zu zeigen, weist die Karte diese Monate als **nicht bewertbar** aus. Die Erzeugung steht
unverändert da — nur ihre Bewertung fehlt, und das ist jetzt sichtbar statt geraten.

### PV als ein Gesamtwert gepflegt: Aussichten, Jahresbericht, ROI und Prognose stimmen wieder

**Betrifft dich das?** Wenn du deine PV-Erzeugung als **einen Gesamtwert** pflegst — von Hand
eingetragen oder über einen einzigen PV-Sensor importiert — statt je Modul.

Mehrere Sichten haben diesen Gesamtwert nicht gefunden und mit 0 kWh weitergerechnet:

- **Auswertungen → Aussichten, das Jahresbericht-PDF und der ROI je Investition** zeigten viel zu
  kleine Zahlen, weil die Eigenverbrauchs-Ersparnis dort ganz fehlte. Im Beispiel einer Anlage mit
  1.000 kWh Erzeugung standen **32 € statt 212 €**; der Jahresbericht wies sogar **0 kWh Erzeugung**
  aus und der String-Vergleich eine Abweichung von −100 % gegen die Prognose.
- **Auswertungen → Prognose vs. IST** zeigte für jeden Monat ein IST von **0 kWh** und −100 %
  Abweichung — das sah aus wie ein Totalausfall der Anlage.
- **Die Langfrist-Prognose** fiel ohne gefundene Messwerte auf ihren Standardwert zurück und sagte
  für eine Anlage, die real die Hälfte des PVGIS-Solls liefert, die **volle** Prognose voraus (im
  Testfall 6.000 statt 3.000 kWh im Jahr).

Alle diese Sichten rechnen jetzt mit den tatsächlichen Werten. **Sichtbar steigen** ROI-Fortschritt,
Amortisation, Break-Even-Jahr und der gesamte Jahresbericht. **Cockpit und HA-Sensoren waren nie
betroffen**; wer seine Module einzeln misst, sieht keine Änderung.

**Ein Fall geht nach unten:** Wer **mehrere Module** hat, davon nur einen **Teil** misst und **keinen**
Gesamtwert pflegt, sah in Aussichten und PDF bisher diese Teilsumme als Erzeugung der ganzen Anlage —
im Testfall 92 € statt 32 €. Cockpit und HA-Sensoren haben diesen Fall nie mitgerechnet; die vier
Sichten sagen jetzt dasselbe. **Abhilfe:** entweder alle Module messen oder den Gesamtwert pflegen —
dann zählt wieder alles.

### Community-Vergleich: teilnehmen können jetzt alle, und die geteilte Autarkie stimmt

**Anlagen mit einem PV-Gesamtwert konnten bisher gar nicht teilen.** eedc fand für sie keine Erzeugung,
schickte eine leere Monatsliste los und bekam vom Community-Server „Keine Monatsdaten vorhanden. Bitte
zuerst Daten erfassen." zurück — auch dann, wenn jahrelang gepflegte Werte vorlagen. Beim automatischen
Teilen nach dem Monatsabschluss passierte dasselbe stillschweigend. Dieselbe Ursache wie im Punkt
darüber; jetzt sind diese Anlagen im Benchmark dabei.

> ⚠ **Nachträglich richtiggestellt (September 2026):** Das automatische Teilen nach dem
> Monatsabschluss lief seit dem Oberflächen-Umbau v4.0.0 für niemanden — das neue Monatsformular
> speicherte über einen Weg, an dem dieser Nachlauf nicht hing, ebenso wenig die MQTT-Monatswerte
> und das Nachfüllen des Energieprofils. Unauffällig blieb das, weil das Speichern selbst gelang
> und eine ausbleibende Übertragung nirgends gemeldet wurde. Wer automatisch teilt, sendet die
> liegengebliebenen Monate nach dem Update einmalig von selbst nach.

**Die geteilte Autarkie stimmt wieder mit dem Bildschirm überein.** Wer ein E-Auto mit **V2H**
(Entladung ins Haus) oder einen **weiteren Erzeuger** hinter dem Hauszähler (BHKW, Mini-KWK) hat, hat
eine **zu niedrige** Autarkie übertragen — im Beispiel 85,7 % statt 90,9 % —, während das Cockpit auf
derselben Seite die richtige Zahl nannte. Und ein als **dienstlich** markiertes Fahrzeug zählte im
Benchmark voll mit. Wer weder BHKW noch V2H noch Dienstwagen hat, sieht keine Änderung.

**Bereits übertragene Monate behalten ihre alten Werte**, bis deine Anlage das nächste Mal teilt —
manuell über „Teilen" oder automatisch nach dem nächsten Monatsabschluss. Dann wird der komplette
Verlauf überschrieben.

### HA-Sensoren: stillgelegte Komponenten behalten ihre Historie

**Betrifft dich das?** Wenn du eine Komponente (Speicher, Wärmepumpe, E-Auto …) mit einem
**Stilllegungsdatum** versehen hast.

Die Sensoren in Home Assistant hatten deren Vergangenheit vergessen: Eigenverbrauch, Autarkie,
Netto-Ertrag und die Speicher-Sensoren rechneten so, als hätte es die Komponente nie gegeben. Das
Cockpit hat dieselbe Anlage immer richtig gerechnet — die Sensoren behaupteten also etwas anderes als
der Bildschirm daneben. **Sichtbar ändern sich diese Sensorwerte.** Ein stillgelegtes Gerät zählt
jetzt bis zu seinem Stilllegungsdatum in der Historie mit, danach nicht mehr; deaktivierte Komponenten
(„aktiv: nein") bleiben wie bisher überall ausgeblendet.

### Daten-Checker, Import und Datenquellen: weniger Fehlalarm, keine falschen Werte

- **Preis- und Zählfelder sind keine kWh-Sensoren.** Der Daten-Checker meldete „kWh-Sensor(en) ohne
  Summen-Spalte" für den Ø Ladepreis eines Speichers. Ein Preis-Sensor hat naturgemäß keine
  Summen-Spalte — die Meldung schickte auf eine Fehlersuche, die es nicht gab. Ebenso betroffen waren
  gefahrene Kilometer, Ladevorgänge, die Kosten für externes Laden, der Ladestand und die
  Warmwasser-Temperatur.
- **Der Ladetarif-Hinweis war nicht abstellbar.** Bei vorhandenem E-Auto fragte der Checker nach einem
  Strompreis mit der Verwendung „E-Auto" — die es gar nicht gibt (es gibt allgemein, Wärmepumpe und
  Wallbox). Der Hinweis stand damit dauerhaft bei jedem E-Auto-Besitzer, ohne dass irgendeine Eingabe
  ihn hätte abstellen können. Gemeint war der **Wallbox-Tarif**: die Prüfung zielt jetzt dorthin,
  löst auch bei einer Wallbox ohne E-Auto aus und sagt, womit eedc ohne ihn rechnet.
- **Aus der Home-Assistant-Statistik werden nur noch Zählerfelder gelesen.** Die Monatswert-Pfade
  nahmen jedes zugeordnete Feld als Zählerstand und bildeten „Höchststand minus Tiefststand". Für
  einen Zähler ist das richtig, für ein Preis-Feld ist es die Monats-Spreizung — der Monatsabschluss
  bot diesen Wert sogar mit höherer Konfidenz an als den korrekt gerechneten Vorschlag, und der
  Statistik-Import schrieb ihn dauerhaft weg.
- **Ein frisch eingerichteter Connector überschreibt keinen Monatswert mehr.** Beginnt seine Messung
  mitten im Monat, deckt sie nur einen Teilzeitraum ab — sie überschrieb den gespeicherten Monatswert
  trotzdem und zeigte damit still zu wenig. Im laufenden Monat überschreibt der Connector jetzt nur
  noch, wenn seine Messung am Monatsanfang beginnt; sonst füllt er nur, was ohnehin fehlt. Betroffen
  ist genau der Monat, in dem die Messung anfängt — ab dem Folgemonat rechnet sich alles von selbst.

### Die Social-Media-Textvorlage entfällt

Der kopierfertige Monatstext für Beiträge in Foren oder sozialen Netzwerken („PV-Bilanz Juni 2026 …")
hing am Teilen-Symbol im Kopf des alten Cockpits. Mit der neuen Oberfläche in v4.0.0 ist dieses Symbol
weggefallen und die Funktion war seither nicht mehr erreichbar; jetzt ist sie auch im Programm
entfernt, und das Handbuch beschreibt sie nicht länger.

**Das Teilen mit der Community bleibt vollständig erhalten** — anonymen Benchmark teilen, im Browser
öffnen, wieder zurückziehen: unverändert. Das sind zwei verschiedene Dinge, die beide „teilen" heißen.
**Was du tun musst: nichts.**

---

## v4.0.4 — Lücken nachholen, Balkonkraftwerk, Import und PV je String (Juli 2026)

> **Der Schwerpunkt dieser Version:** eedc sagt jetzt, **warum** eine Sicht leer ist — und stellt,
> wo es geht, den Knopf zum Nachholen daneben. Bisher sah eine Anlage in solchen Fällen von außen
> gesund aus, während Cockpit und Tagesansicht nichts zeigten.

### Leere Tageswerte trotz „alles grün": eedc sagt jetzt, woran es liegt

**Betrifft dich das?** Wenn dein **Live-Dashboard Werte zeigt**, aber **Cockpit → Tag und die
Stundenwerte auf 0 stehen** — und der Daten-Checker trotzdem nichts bemängelt.

Dahinter steckt fast immer eine Kleinigkeit am Sensor: Ein kWh-Zähler braucht in Home Assistant
`state_class: total_increasing`. Steht dort **`measurement`**, merkt sich HA für ihn nur Mittel-,
Min- und Max-Werte — **keine Zählerstände**. eedc kann daraus keine Tages- und Stundenwerte bilden.
Die Live-Ansicht merkt davon nichts, weil sie aus den Watt-Sensoren rechnet; genau deshalb sieht so
eine Anlage von außen gesund aus.

Bisher hat der Daten-Checker nur gefragt, ob der Sensor **überhaupt** in der Langzeitstatistik
auftaucht — und das tut er in diesem Zustand. Jetzt unterscheidet er beide Fälle, nennt die
betroffenen Zähler beim Namen und sagt, was zu tun ist. **Nach der Umstellung** die Tage einmal über
**Einstellungen → Energieprofil-Pflege → Reparatur-Werkbank** neu berechnen — Home Assistant sammelt
die Zählerstände erst ab dem Moment, in dem `state_class` richtig steht.

Besonders häufig betrifft das Zähler, bei denen man `state_class` von Hand nachträgt — die
bitShake-/Tasmota-Lesekopf-Familie setzt von sich aus keines. Für Counter wie die
WP-Kompressor-Starts gibt es eine eigene Meldung: die laufen weiter, nur die Reparatur-Werkzeuge
greifen auf ihnen nicht.

**Wer die `configuration.yaml` nicht anfassen will**, kommt auch ohne sie zu einem brauchbaren
Zähler: In Home Assistant unter **Einstellungen → Geräte & Dienste → Helfer** einen
**Verbrauchszähler** auf den vorhandenen Sensor anlegen — **ohne Zyklus**, also ohne
Zurücksetzen. Der bringt die richtigen Attribute von sich aus mit, und sein Name bleibt auch
dann derselbe, wenn du später das Gerät tauschst (du änderst nur die Quelle). Einen **Zyklus**
(täglich/monatlich) solltest du für eedc **nicht** wählen — bei jedem Zurücksetzen muss eedc den
Sprung erkennen, und das ist eine Fehlerquelle, die du geschenkt bekommst, wenn der Zähler
einfach durchläuft. Ein Hinweis noch: Ein neuer Helfer fängt bei null an, seine Historie beginnt
also mit ihm. *(Danke an Rainer für den Tipp.)*

### Zähler zugeordnet, Tage trotzdem leer: jetzt mit Knopf zum Nachholen

**Betrifft dich das?** Wenn du auf v4.0.3 aktualisiert hast und deine Zuordnung seither wieder
greift — die **zurückliegenden Tage** aber leer geblieben sind.

Das ist kein neuer Fehler, sondern die Nachwirkung: Solange die Zuordnung unsichtbar war, hat für
diese Tage nie eine Auswertung stattgefunden. Der Daten-Checker sagte dazu „Zähler-Abdeckung: OK" —
stimmt ja auch, der Zähler **ist** zugeordnet. Nur half das niemandem weiter.

Jetzt vergleicht eedc die gespeicherten Tage der letzten 90 Tage mit dem, was die
**Home-Assistant-Langzeitstatistik** für dieselben Tage hergibt. Wo HA etwas hat und eedc nichts,
steht im Daten-Checker eine Meldung — **mit dem Knopf gleich daneben**: „Zeitraum neu aggregieren"
für die ganze Lücke (bis 31 Tage pro Durchgang, größere Lücken einfach mehrfach) oder „Tag
reparieren" für einzelne Tage.

Zwei Dinge sagt die Meldung ausdrücklich dazu:

- **Wie weit es zurückreicht.** eedc kann nur holen, was Home Assistant noch hat. Ist die Lücke
  älter als deine HA-Historie, meldet eedc das als Tatsache — und bietet keinen Knopf an, der
  nichts holen könnte.
- **Was repariert wird.** Die Tagesreparatur füllt **Tages- und Stundenwerte**, nicht die
  **Monatswerte**. Für abgeschlossene Monate ist der Weg **Einstellungen → Integration →
  Statistik-Import**: „Vorschau laden" — schon belegte Monate stehen dort unter **„Konflikte"**
  und sind zum **Überschreiben vorausgewählt**. Vor dem Import einmal durchsehen: was hier
  ausgewählt bleibt, wird überschrieben.

Nichts davon läuft beim Start von allein. eedc erkennt es, sagt es — auslösen tust du es.

**Und der Knopf sagt jetzt die Wahrheit über sich selbst.** „Mehrere Tage neu aggregieren" meldete
bisher immer Erfolg, auch wenn kein einziger Tag nachgerechnet werden konnte. Der Lauf braucht
nämlich mehr als den Zählerstand: ohne zugeordneten **Leistungssensor (W)** und ohne
Home-Assistant-Historie für den Zeitraum findet er keine Kurvendaten. Jetzt steht dort, was
tatsächlich passiert ist — und wenn deiner Anlage der Leistungssensor fehlt, erscheint der Knopf
gar nicht mehr, sondern der Hinweis, ihn erst unter **Einstellungen → Datenquellen** zuzuordnen.

**Dazu passend:** Meldet der Daten-Checker „Einspeisung größer als PV-Erzeugung" für einen Monat,
riet er bisher zuerst zu vertauschten Sensoren. Stehen die **Tage** dieses Monats aber schon voll da
und nur der Monatswert nicht, nennt die Meldung jetzt **diese** Ursache zuerst und den Weg zum
Statistik-Import dazu.

### Cockpit → Tag: „Eigenverbrauch" hieß dort etwas anderes

Wenn du Live „Heute" und Cockpit → Tag nebeneinandergelegt hast, standen dort für den
Eigenverbrauch zwei verschiedene Zahlen. Beide waren richtig — sie meinten nur nicht dasselbe:

- **Live, Monat, Jahr und die Wirtschaftlichkeit** meinen den **PV-gedeckten Hausverbrauch**
  (Direktverbrauch + was der Speicher wieder abgibt).
- **Cockpit → Tag** rechnet **PV-Erzeugung − Einspeisung** — da steckt auch die **Speicherladung**
  drin, also Energie, die noch gar nicht verbraucht wurde.

Die Differenz ist genau das, was an dem Tag netto in den Speicher gewandert ist. Beides ist eine
sinnvolle Größe, nur hießen sie gleich. **Die Zahlen bleiben, der Name ändert sich:** Die
Tages-Kachel heißt jetzt **„PV-Eigenverbrauch"** und sagt „inkl. Speicherladung" dazu. Der
unqualifizierte Begriff „Eigenverbrauch" gehört ab jetzt überall der ersten Größe.

Zwei Kleinigkeiten aus demselben Winkel:

- **Am laufenden Tag** steht die Tages-Sicht auf den **abgeschlossenen** Stunden, Live „Heute"
  zählt die laufende schon mit — deshalb steht dort jetzt **„Stand: n von 24 Std. · laufende
  Stunde fehlt"**. Das erklärt die kleine Differenz, die es am heutigen Tag immer gab.
- **Der Rechenweg hinter der Autarkie-Kachel** (Tag) zeigte eine Formel, die seit v4.0.2 nicht mehr
  zur angezeigten Zahl passte — vorgerechnet kamen an manchen Tagen über 100 % heraus. Der
  angezeigte Prozentwert war die ganze Zeit richtig; jetzt stimmt die Erklärung dazu.

### Balkonkraftwerk: die Prognose passt jetzt zum Gerät

Ein Balkonkraftwerk ist fast immer überbelegt — drei Module à 420 Wp ergeben 1,26 kWp, der
Wechselrichter gibt aber nur 600 oder 800 W ab. Zwei Dinge ändern sich:

- Unter **Einstellungen → Investitionen** gibt es beim Balkonkraftwerk das Feld
  **Wechselrichter-Leistung (W)**. Ist es gepflegt, kappt eedc die Prognose **stundenweise** —
  die Mittagsspitze wird begrenzt, Morgen und Abend bleiben voll. **Bleibt das Feld leer, wird
  nichts gekappt**; einen Standardwert gibt es bewusst nicht. Wer es ausfüllt, sieht seine
  Prognose an sonnigen Tagen sinken — das ist die Korrektur.
- **Balkonkraftwerke zählten in der Tagesprognose bisher gar nicht mit.** In der 14-Tage-Aussicht
  schon — dieselbe Anlage hatte damit zwei Zahlen für denselben Tag. Wenn du ein
  Balkonkraftwerk erfasst hast, steigen Tagesprognose, Stundenprofil, Live-Wetter und die
  Prognose-Sensoren in Home Assistant jetzt um dessen Anteil. **Anlagen ohne Balkonkraftwerk sind
  unverändert.**

### JSON-Import: die Sensor-Zuordnung überlebt den Umzug

Beim Einspielen einer JSON-Datei ging bisher die Zuordnung **aller Komponenten** verloren —
Speicher, Wallbox, PV-Strings, Wärmepumpe. Sichtbar wurde das erst daran, dass Stundenwerte,
Prognose-IST und Monatsbericht für diese Komponenten leer blieben. Jetzt trägt die Datei die
nötigen Nummern mit und der Import schreibt die Zuordnung um.

**Ältere Dateien** (vor diesem Update erzeugt) lassen sich nicht heilen — ihnen fehlen die Nummern.
Der Import sagt es jetzt ausdrücklich und nennt, was neu zuzuordnen ist. Die Basis-Zähler
(Einspeisung, Netzbezug, PV gesamt) waren nie betroffen.

> **Zur Erinnerung:** Der JSON-Export ist **kein Datenbank-Backup**, sondern der Weg für Umzug oder
> Neuanfang. Für die vollständige Wiederherstellung: **HA-Backup** (Add-on) bzw. Sicherung des
> `eedc`-Verzeichnisses (Standalone).

### PV je String: gemessen bleibt gemessen

**Betrifft dich das?** Ja, wenn du **mehrere Strings** hast und **nicht alle** davon einen eigenen
Erzeugungs-Sensor haben — nach einem Sensor-Ausfall, nach dem Anlegen eines neuen Strings, oder in
den Monaten vor deiner Umstellung auf Pro-String-Messung.

Bisher galt: sobald **ein** Modul für einen Monat keinen eigenen Wert hatte, wurde der
Monats-Gesamtwert nach Nennleistung über **alle** Module verteilt — die echten Messwerte der
anderen Strings waren für diesen Monat weg. Jetzt gilt die Regel **je Modul:** ein Messwert zählt
immer, verteilt wird nur der **Rest** auf die Module ohne eigenen Wert. Deine **Anlagensumme
ändert sich dadurch nicht** — nur die Aufteilung auf die Dächer wird ehrlich.

**Das Zielbild:** alle Strings erfassen und die Zuordnung **PV gesamt** auf „keine" setzen.
Zusammenfassen höchstens je Ausrichtung/Neigung — sonst kann eedc für Anlagen mit mehreren
Ausrichtungen nicht mehr getrennt prognostizieren. Die anteilige Verteilung ist ein Übergang, kein
Dauerzustand.

**Wenn du mitten in der Historie umgestellt hast**, kommt deine Vorgeschichte zurück: sobald
irgendein Monat Pro-Modul-Werte hatte, standen alle früheren Monate in **Erzeugungs-Kachel,
spezifischem Ertrag und Finanzen** auf 0. Jahres-Erzeugung und Netto-Ertrag steigen dort jetzt auf
die tatsächlichen Werte.

### Daten-Checker und Datenquellen: weniger Fehlalarm

- Der Hinweis „die Gesamt-Zuordnung wird ignoriert, auf ‚keine' setzen" erschien für **PV gesamt
  (kWh)** schon, sobald ein einziger String einen eigenen Zähler hatte. Wer dem folgte, stand für
  die ganze Anlage auf 0. Der Hinweis kommt jetzt erst, wenn **jede** PV-Quelle einen eigenen
  Zähler hat. Für **PV gesamt (W)** (Live-Dashboard) bleibt es beim bisherigen Verhalten.
- **Ø Performance Ratio**, die **SOLL/IST-Abweichung** und die Plausibilitätsprüfungen rechneten in
  Monaten mit teilweise gemessenen Strings mit einer Teilsumme — und meldeten einen
  Ertragseinbruch, den es nicht gab. Ebenso weg: der Fehlalarm „Energiebilanz ergibt negativen
  Hausverbrauch", wenn die PV eines Monats gar nicht auflösbar war.
- Neu geprüft wird der **PV-Gesamtzähler** auf Langzeitstatistik: ohne `state_class` liefert er für
  die Monatswerte still nichts.
- Neu ist auch eine **Frage** statt einer Anschuldigung: Ist „Einspeisung + Speicherladung aus PV"
  größer als die Erzeugung des Monats, fragt der Checker nach. Meist fehlt dann nur das Feld
  **Ladung aus Netz** (wer nachts günstig lädt) — dann stimmt die Energie, nur die Zuordnung nicht.

- Zusätzlich meldet der Daten-Checker ein **überbelegtes Balkonkraftwerk ohne gepflegte
  Wechselrichter-Grenze** (ab 800 W Modulleistung) und nennt die **Wärmepumpen-Felder
  Heizenergie/Warmwasser** sowie **PV-Ladung** beim Namen, statt sie stumm zu übergehen.

---

## v4.0.3 — Zugeordnete Sensoren wirken überall (Juli 2026)

> Ein Fehler mit einem verwirrenden Gesicht: Die Datenquellen-Fläche zeigte deinen Sensor **samt
> aktuellem Zählerstand**, das Live-Dashboard lief — und trotzdem blieb das Cockpit leer, während
> der Daten-Checker genau die Zähler vermisste, die eine Zeile darüber mit ihrem Wert standen.

### Betrifft dich das?

**Ja, wenn du deine Sensoren ab v4.0.0 zugeordnet hast** — also über **Einstellungen →
Datenquellen** oder im Setup-Assistenten über „Energiekonfiguration aus Home Assistant
übernehmen". Das trifft vor allem **neue Installationen**, aber auch jeden, der seither eine
Zuordnung **geändert oder ergänzt** hat, etwa für eine neu angelegte Komponente.

**Nicht betroffen bist du**, wenn du von v3 aktualisiert und deine Zuordnung nicht angefasst hast
— sie stammt dann noch aus dem alten Assistenten. Ebenso wenig betroffen sind Anlagen ohne Home
Assistant (MQTT/Standalone).

So sah es aus, wenn es dich getroffen hat:

- **Cockpit → Tag/Monat/Jahr** und das **Energieprofil** blieben leer, obwohl Zähler zugeordnet waren.
- Der **Daten-Checker** meldete „Kein Basis-Zähler für: Einspeisung, Netzbezug".
- Der **Monatsabschluss** machte keine Vorschläge, der **Import aus der HA-Statistik** fand keine Sensoren.
- Nur das **Live-Dashboard** lief — was den Eindruck verstärkte, die Zuordnung sei in Ordnung.

**Der Grund in einem Satz:** Die neue Fläche merkte sich nur, *woher* ein Wert kommt („aus Home
Assistant, Entität X"), aber nicht, *dass* dieses Feld überhaupt einen Zähler hat — und genau
danach fragen die Auswertungen. Ab jetzt wird beides zusammen gespeichert.

### Was du tun musst: nichts

Beim Update zieht eedc die bestehenden Zuordnungen **selbsttätig** nach. Es muss nichts neu
zugeordnet werden, es geht nichts verloren, und wer eine Quelle bewusst auf „keine" oder MQTT
gestellt hat, behält diese Wahl.

**Deine vergangenen Tage sind nicht verloren:** Die Zählerstände wurden die ganze Zeit
mitgeschrieben — sie waren nur nicht verrechnet. Unter **Einstellungen → Energieprofil-Pflege**
holst du sie mit „Tag neu berechnen" bzw. „Mehrere Tage neu aggregieren" nach. Neue Tage rechnen
ab dem Update von selbst richtig.

### Zwei kleinere Korrekturen

- **Der Daten-Checker weist wieder den richtigen Weg.** Sechs Meldungen schickten noch zum
  **Sensor-Mapping-Assistenten**, den v4.0.0 durch die **Datenquellen**-Fläche ersetzt hat. Sie
  zeigen jetzt dorthin. Außerdem nennen die Hinweise Feld-Bezeichnungen statt interner Kürzel.
- **„Alles in Ordnung" sagt jetzt, wie weit es reicht.** Wer seine Monatsdaten importiert oder von
  Hand pflegt, bekam die grüne Meldung „Basis-Zähler über … befüllt". Sie gilt für die
  **Monatsauswertungen** — Tages- und Stundenwerte brauchen weiterhin kumulative kWh-Zähler. Das
  steht jetzt dabei; grün bleibt es trotzdem, eine gepflegte Anlage soll keine Dauerwarnung
  bekommen.
- **Cockpit → Aussicht:** Solange für heute noch kein gemessener PV-Wert vorliegt, entfällt die
  Zeile „verbl." — vorher wurde „unbekannt" als 0 gelesen und die **volle** Tagesprognose als noch
  ausstehend behauptet.

---

## v4.0.2 — Die Nennleistung zählt überall mit (Juli 2026)

> Ein Nachzügler zu v4.0.1, und wieder derselbe Satz dahinter: **eine Größe darf nicht an zwei
> Stellen zwei verschiedene Zahlen haben.** Diesmal geht es um die **Nennleistung deiner
> PV-Komponenten** — und um drei Fehler, die dabei ans Licht kamen.

### Betrifft dich das?

Die Nennleistung kann in eedc an zwei Stellen stehen: im Feld **Leistung (kWp)** der Komponente
oder in ihren **Detail-Feldern**. Fast alle Auswertungen lasen bisher nur das Leistungsfeld und
sahen dort still eine 0.

**Wer seine Komponenten im Formular oder im Setup-Assistenten angelegt hat, ist nicht betroffen** —
beide schreiben die Leistung ins Leistungsfeld, und kein heutiger Eingabeweg erzeugt den anderen
Zustand. Betroffen sind **importierte und sehr alte Bestände**. Wenn du dazugehörst, ändern sich
Zahlen — nach oben, weil vorher etwas fehlte:

- **PVGIS-Prognose:** Ein betroffenes Modulfeld fiel bisher **komplett** aus der Prognose. Jetzt
  zählt es mit — Jahresertrag, Monatswerte und Gesamtleistung steigen entsprechend.
- **PVGIS für ein einzelnes Modul** meldete den Fehler „PV-Modul hat keine Leistung (kWp)
  definiert" für ein Modul, dessen Leistung gepflegt ist. Das ist weg.
- **PV-Strings-Vergleich:** Der betroffene String hatte SOLL 0 und damit −100 % Abweichung, **alle
  anderen bekamen zu viel**. Die Werte stimmen jetzt.
- **Cockpit:** Die Kachel „Anlagenleistung" steigt, der **spezifische Ertrag sinkt** entsprechend —
  sein Nenner war zu klein. Der Home-Assistant-Sensor ändert sich mit.
- **ROI und CO₂ je Komponente:** Das betroffene Modul bekam 0 € Einsparung und 0 kg CO₂.
- **Live-Dashboard, PDFs und Daten-Checker** zeigten die Leistung an einzelnen Stellen gar nicht
  oder meldeten eine Abweichung, die keine war.

**Das sind Korrekturen, keine Fehler:** Die Leistung war immer gepflegt, sie kam nur nicht überall
an. Wer bisher schon überall dieselben Werte sah, merkt nichts.

### Drei Fehler, die dabei aufgefallen sind

- **ROI-Auswertung brach ab.** Hatte auch nur **ein** PV-Modul keine Leistung hinterlegt, während
  ein anderes eine hatte, lief die gesamte ROI-Seite auf einen Serverfehler — nicht nur die eine
  Zeile. Jetzt bleibt die Seite stehen: das Modul ohne Leistung bekommt 0 % Anteil, alle anderen
  ihren korrekten.
- **Balkonkraftwerk-Dashboard rechnete mit zwei Modulen.** Wer die **Anzahl** nicht gepflegt hat,
  bekam dort stillschweigend zwei Module unterstellt — doppelte Leistung, halber spezifischer
  Ertrag. Alle anderen Sichten rechnen in dem Fall mit einem. **Für betroffene Balkonkraftwerke
  halbiert sich die angezeigte Leistung** und der spezifische Ertrag verdoppelt sich.
- **PDF-Anlagendokumentation:** Speicher und Wechselrichter waren mit „Nennleistung … kWp"
  beschriftet, obwohl dort die Kapazität in kWh bzw. die AC-Leistung in kW steht. Jetzt richtig.

### Kleinigkeit am Rande

Unter **Komponenten → Einstellungen** stand die Nennleistung bei betroffenen Komponenten doppelt —
einmal sauber beschriftet, einmal als rohes Detail-Feld. Die Dublette ist weg. Außerdem rundete
diese Liste alle Werte auf ganze Zahlen: ein Wirkungsgrad von 20,75 % stand dort als „21". Das
betrifft **alle** Anlagen, nicht nur Import-Bestände.

### Speicher: eine Zyklenzahl statt drei

**Wenn du einen Speicher hast, ändert sich hier eine Zahl.** Die Kachel **„Vollzyklen"** rechnete
je nach Sicht verschieden: im Tages-Cockpit zählte sie Ladestands-Bewegungen, im Monat und im
Komponenten-Bereich die **geladene** Energie, der Home-Assistant-Sensor die **entladene**. Drei
Antworten auf dieselbe Frage — und die Tageswerte summierten sich nie auf den Monat.

Ab jetzt gilt überall dasselbe: **Vollzyklen = entladene Energie ÷ Kapazität**. Das ist die Größe,
auf die auch Hersteller-Garantien zielen.

- **Was du siehst:** In **Komponenten → Speicher**, **Cockpit → Monat/Jahr** und im
  **PDF-Jahresbericht** sinkt die Zyklenzahl um den Wirkungsgradverlust — typisch 5–10 %.
  **Der Home-Assistant-Sensor bleibt unverändert**, er rechnete schon immer so.
- **Die Ladestands-Bewegungen sind nicht weg**, sie heißen jetzt **„SoC-Hübe"** (Energieprofil,
  Tages-Tabelle, Spalte einblendbar). Sie sind die einzige Zahl, die eine schonende Fahrweise
  abbildet: Wer den Speicher zwischen 10 und 90 % fährt, sieht dort 0,8 statt 1,0 pro Hub. Dafür
  braucht es einen SoC-Sensor.

> **Und der gewünschte Ladestand?** eedc nimmt keinen an. Zyklen und Wirkungsgrad kommen aus deinen
> **gemessenen** Lade- und Entlademengen — eine schonende Fahrweise steckt dort schon drin.
> Geschätzt wird nur, wo noch nichts gemessen ist: in der Wirtschaftlichkeits-Vorschau und in der
> Tagesvorschau „Speicher voll um …". Beide rechnen jetzt mit deiner **nutzbaren** Kapazität —
> siehe den nächsten Abschnitt.

### Speicher: die nutzbare Kapazität zählt jetzt mit

**Nur wenn du beim Speicher das Feld „nutzbare Kapazität (kWh)" ausgefüllt hast.** Es ist
freiwillig — wer es nie angefasst hat, sieht hier **keine einzige veränderte Zahl**.

Dein Speicher hat zwei Kapazitäten: die vom **Typenschild** und die, die nach Entladetiefe und
Reserve wirklich durch ihn hindurchgeht. Zwei Rechnungen meinen eindeutig die zweite, benutzten
aber die erste:

- Die Vorschau **„Speicher voll um …"** lud von 0 auf 100 % der Typenschild-Zahl. Wer bei 90 %
  abriegelt, ist real früher voll — und genau das zeigt sie jetzt.
- Die **Wirtschaftlichkeits-Vorschau** rechnete mit der Typenschild-Zahl mal 250 Zyklen. Durch den
  Speicher geht aber nur der nutzbare Teil.

**Was du siehst** (Demo-Anlage, 15,4 kWh Typenschild gegen 13,9 kWh nutzbar, sechs Prognosetage):

- In **Cockpit → Aussicht** und **Auswertungen → Prognose** rückt die Kachel **„Speicher voll"** an
  einem der sechs Tage von 11:00 auf 10:00. An den anderen bleibt sie gleich — die Vorschau rechnet
  in ganzen Stunden. Unter dem Chart steht jetzt „13,9 kWh nutzbar".
- **Mit der Uhrzeit ändern sich die Nachbar-Kacheln desselben Tages:** ein kleinerer Puffer nimmt
  weniger Überschuss auf. **Einspeisung rund 1 kWh höher**, **Eigenverbrauch entsprechend
  niedriger**. Das ist die Korrektur — vorher unterstellte die Vorschau deinem Speicher eine
  Aufnahme, die er nicht leistet. An Tagen, an denen der Speicher abends früher leer ist, kann
  auch die **Autarkie** etwas niedriger ausfallen; an Tagen ganz ohne Netzbezug bleibt sie
  unverändert bei 100 %.
- **Die Autarkie der Tages-Vorschau zeigte an sonnigen Tagen mehr als 100 %** — gemessen bis 125 %.
  Das ist behoben: sie rechnet jetzt wie überall sonst „Verbrauch minus Netzbezug, geteilt durch
  Verbrauch". Vorher zählte die Vorschau die **Speicherladung** zum Eigenverbrauch des Tages, und an
  einem Tag mit viel Sonne und wenig Last wurde der Zähler größer als der Nenner. Die Werte sinken
  dadurch auf plausible Größen; an Tagen ohne Netzbezug stehen weiter 100 %. **Monat, Jahr und Live
  waren nie betroffen.**
- Der Home-Assistant-Sensor **`eedc_speicher_voll_um`** zieht mit. Er zeigt dieselbe Vorschau und
  darf keine zweite Uhrzeit nennen.
- In **Auswertungen → ROI** sinkt die jährliche Einsparung des Speichers — **aber nur, solange du
  keine Lade- und Entladewerte erfasst hast.** Bei der Demo-Anlage ohne Messdaten: 431,59 € →
  389,55 € im Jahr. **Sobald Messdaten da sind — der Regelfall —, ändert sich nichts**, denn dann
  rechnet eedc ohnehin aus deinen gemessenen Werten und braucht die Kapazität gar nicht.

**Die Vollzyklen bleiben, wie sie sind** — sie rechnen weiter gegen die Typenschild-Kapazität.
Sonst hinge diese Zahl davon ab, ob jemand ein freiwilliges Feld ausgefüllt hat, und deine Anlage
wäre nicht mehr mit sich selbst vergleichbar.

**Die angezeigte Kapazität deiner Komponente bleibt ebenfalls die Typenschild-Zahl** — sie
beschreibt das Gerät und ist keine Rechengröße.

### Wettermodell: die Prognose folgt jetzt deiner Wahl

**Nur wenn du in den Anlagen-Einstellungen ein anderes Wettermodell als „Automatisch" gewählt
hast — sonst ändert sich hier gar nichts.**

Das Live-Wetter und die 14-Tage-Wettertabelle nutzten dein Modell längst. Die **eedc-eigene
Tagesprognose** nicht: sie rechnete überall mit „Automatisch". Auf **Cockpit → Aussicht** standen
dadurch der OpenMeteo-Balken aus deinem Modell und der eedc-Wert daneben aus einem anderen — und
die Prognose-Sensoren in Home Assistant folgten dem eedc-Wert. Das ist jetzt eine Rechnung.

- **Was du siehst:** Tagesprognose für heute/morgen/übermorgen, das Stundenprofil, die Vorschau
  „Speicher voll um …" und die Prognose-Sensoren in Home Assistant springen **einmalig** auf dein
  Modell. An der Demo-Anlage nachgemessen (München, 20,8 kWp): mit **ICON-EU** heute 1,7 kWh
  weniger und morgen 14,0 kWh weniger, mit **MeteoSwiss ICON-CH2** in beide Richtungen bis zu
  12 kWh. Wie stark es bei dir ausfällt, hängt vom Standort und vom Wetter des Tages ab.
- **Modelle mit kurzem Horizont** (ICON-D2 reicht 2 Tage, ICON-EU 5) decken weiterhin nur ihre
  eigenen Tage ab — die weiter entfernten kommen wie bisher aus „Automatisch".
- **Drei Modelle sind nicht mehr da.** Für **ECMWF Seamless**, **MeteoSwiss Seamless** und
  **ECMWF IFS (9 km)** liefert Open-Meteo keine Strahlungsdaten mehr. eedc merkt das und rechnet
  dort weiter mit „Automatisch" — du bekommst also dieselben Zahlen wie bisher, deine Modellwahl
  greift nur nicht. Wenn du eines davon eingestellt hast, wähle am besten **ICON Seamless** (für
  Deutschland) oder **MeteoSwiss ICON-CH2** (Alpenraum). Die Auswahlliste wird noch aufgeräumt.

### Rund um die PV-Module

- **Komponenten-Liste:** Bei PV-Modulen blieb die graue Zeile mit den Eckdaten leer, während jeder
  andere Gerätetyp seine Werte zeigte. Jetzt steht dort „12,0 kWp • 24 Module • 500 Wp".
- **Vertippt beim Anlegen?** Wenn du Modulanzahl und Wattzahl pflegst, vergleicht eedc das Ergebnis
  jetzt mit der eingetragenen Leistung und sagt es dir **direkt im Formular**. Der Daten-Checker
  nennt außerdem den **betroffenen String beim Namen**, statt nur zu melden, dass die Anlagensumme
  nicht passt. Die Modul-Details bleiben freiwillig — maßgeblich ist weiter das Feld „Leistung (kWp)".
- **String-Vergleich verständlicher:** Über der Tabelle steht jetzt, was **Performance** eigentlich
  misst — jeden String gegen **seine eigene** Prognose, in der Ausrichtung und Neigung schon
  stecken. Ein Nordwest-Dach mit 100 % ist damit nicht so gut wie ein Süd-Dach mit 100 %. Für den
  Vergleich der Dächer untereinander zählt **kWh/kWp**. Neu daneben: die Spalte **Anteil** (Gewicht
  am Gesamtertrag) und eine **Summenzeile** mit Gesamt-kWp, SOLL und IST.
- **Stundenwerte mit IST:** Steht der Tag in **Cockpit → Aussicht → Stundenwerte** auf **heute**,
  zeigt die Tabelle neben der Prognose die bereits gemessenen Stunden. Kein Wechsel mehr in die
  Auswertungen für einen Blick auf „wie lief es bisher".
- **Günstig-Schwelle:** Der Wert **0 %** war schon immer erlaubt, schaltet die Schwelle aber ab —
  dann zählen wieder allein die 5 günstigsten Stunden je Fenster. Das steht jetzt am Feld. Der
  Standard war und ist 10 %.

  > ⚠ **Nachträglich richtiggestellt (August 2026):** Der Satz oben stimmt nicht. **0 % schaltet
  > die Schwelle nicht ab** — sie liegt dann genau **auf** dem Durchschnitt, und günstig ist alles
  > darunter. Der damalige Deckel auf 5 Stunden je Fenster hat den Unterschied verdeckt; seit er
  > weg ist, ist er sichtbar. Am Rechenweg hat sich dadurch nichts geändert, nur an dem, was hier
  > und in der Oberfläche darüber stand.

- **Neu installiert?** Die Tagesprognose zeigt dir jetzt vom ersten Tag an die **PV-Vorschau**,
  statt die ganze Ansicht mit „zu wenig historische Daten" zu verweigern. Verbrauch, Netzbezug und
  die Speicher-Vorschau bleiben dabei leer („—"), bis drei Tage aufgezeichnet sind — sie kommen
  dann von selbst dazu.

---

## v4.0.1 — Dieselbe Zahl an jeder Stelle (Juli 2026)

> Die erste Rückmelde-Runde nach der neuen Oberfläche. Fast alles hier geht auf einen Satz zurück:
> **eine Größe darf nicht an zwei Stellen zwei verschiedene Zahlen haben.** Prognosen, Modulwerte und
> die Bilanz im PDF sind deshalb an mehreren Stellen zusammengeführt worden — **und deine Zahlen
> ändern sich dadurch sichtbar.** Der nächste Abschnitt erklärt, wo und warum. Besonderer Dank an
> Rainer (rapahl) für die genauen Meldungen.

### Deine Zahlen können sich ändern — das sind Korrekturen, keine Fehler

- **Die Prognose-Balken und -Kacheln sind kleiner geworden.** In Cockpit → Aussicht zeigen der
  14-Tage-Balken, die Tabelle darunter und die Kacheln „Morgen", „Summe" und „Ø_Tag" jetzt die
  **kalibrierte eedc-Prognose** — dieselbe Zahl, die schon immer im Prognosen-Vergleich und in den
  Home-Assistant-Sensoren stand. Vorher stand dort die **rohe Wetterdienst-Zahl**, während die
  Stundenwerte auf derselben Seite bereits kalibriert rechneten: zwei Zahlen für denselben Tag,
  nebeneinander. Typisch sinken die Werte um **5–15 %**, je nachdem, was eedc über deine Anlage
  gelernt hat. **Die Prognose ist nicht schlechter geworden — sie sagt jetzt überall dasselbe.**
  Liegt für deine Anlage noch keine Korrektur vor, bleibt der Wetterdienst-Wert stehen und die
  Kopfzeile sagt es. Die HA-Sensoren ändern sich **nicht** — sie rechneten schon vorher so.
- **Die Werte je PV-Modul sind gemessen statt gerechnet.** Wer seine Dachflächen einzeln erfasst,
  sieht im Komponenten-Hub → PV endlich die **eigenen Messwerte** je Modul; bisher zerlegte der Block
  „Verlauf" die Gesamterzeugung stur nach Nennleistung, sodass ein verschatteter oder abgeschalteter
  String unsichtbar blieb und alle Module rechnerisch gleich gut dastanden. **Die Modul-Balken
  verschieben sich dadurch** (an der Demo-Anlage gewinnt das bisher zu schwach gerechnete Westdach
  9 %). Wer **nur einen Gesamt-Sensor** hat, sieht dort erstmals Werte, wo vorher 0 stand — die
  Gesamterzeugung anteilig verteilt und sichtbar als **„geschätzt (kWp-Anteil)"** gekennzeichnet. Die
  0 war die unehrlichere Anzeige. Solange die Werte verteilt sind, nennt eedc bewusst **keinen besten
  oder schwächsten String** mehr — eine Platzierung wäre dort nur die Reihenfolge der
  Nennleistungen. Wer sie zurück will, gibt jedem Modul einen eigenen Erzeugungs-Sensor
  (Einstellungen → Datenquellen).
- **Eigenverbrauch und Autarkie im PDF-Jahresbericht steigen — bei Anlagen mit einem weiteren
  Erzeuger.** Hast du neben der PV z. B. ein Mini-BHKW (erfasst als „Sonstiges" mit Kategorie
  *Erzeuger*), rechnete der Bericht Eigenverbrauch, Autarkie und EV-Quote allein aus der
  PV-Erzeugung, während der Einspeise-Zähler daneben die Summe **aller** Erzeuger misst. Cockpit,
  HA-Sensoren und Live-Ansicht rechnen das seit v3.45.4 richtig; der Bericht war nicht mit
  umgestellt. Beispiel-Anlage: Eigenverbrauch 700 → 1.100 kWh, Autarkie 77,8 → 84,6 %. Die
  PV-eigenen Kennzahlen (spezifischer Ertrag, SOLL/IST, String-Vergleich) bleiben unverändert rein
  PV — ein Brennstoff-Erzeuger gehört nicht in eine PV-Kennzahl. Ohne sonstigen Erzeuger ändert sich
  nichts.
- **Eine frühere Version hat bei manchen Anlagen den monatlichen PV-Gesamtwert entfernt.** Betroffen:
  wer die PV-Erzeugung als **einen Gesamtwert** pro Monat pflegt **und** zusätzlich ein
  Balkonkraftwerk mit eigenem Sensor hat. Beim Start von eedc verschwand der Gesamtwert für jeden
  Monat, in dem Balkonkraftwerk-Daten vorlagen; die Dachflächen stehen in diesen Monaten seither ohne
  Erzeugung da. **Das war ein Fehler, keine gewollte Bereinigung** — und **eedc kann diese Werte
  nicht zurückholen**, es gibt keinen alten Stand. Ab jetzt wird der Gesamtwert nur noch entfernt,
  wenn er exakt der Summe der einzeln erfassten Komponenten entspricht und wirklich nichts mehr
  trägt, was nicht woanders steht; im Zweifel bleibt er stehen. **Was du tun kannst:** Der
  Daten-Checker listet die betroffenen Monate („PV-Erzeugung fehlt in N Monat(en)"). Wo ein PV-Sensor
  zugeordnet ist, lassen sie sich über **Einstellungen → Datenverwaltung → Import aus HA-Statistik**
  oder den **Monatsabschluss** des jeweiligen Monats neu befüllen — beide schreiben die Werte je
  Modul. **Von Hand erfasste Werte sind verloren** und müssen von Hand nachgetragen werden.
- **Import-Wizard: die Aufteilung auf mehrere Module war immer 50/50.** Der Schritt „Zuordnung" soll
  die importierten Monatswerte **proportional zur Nennleistung** vorschlagen — er tat es nie, weil er
  die kWp unter einem Namen suchte, den eedc gar nicht kennt. Bei 12 kWp Süddach + 3 kWp Garage also
  50/50 statt 80/20. **Wer bereits importiert und den Vorschlag übernommen hat, sollte die Aufteilung
  prüfen** (Komponenten → PV-Modul → Monatswerte); ein erneuter Import mit korrigierten Anteilen
  überschreibt die Werte. Gleiches gilt für Speicher mit der Kapazität.
- **Kleinere Zahlen-Korrekturen:** Bei Anlagen mit **mehreren Ausrichtungen** rechnen jetzt auch die
  letzten Prognose-Anzeigen jede Dachfläche getrennt (Stundenwerte, Roh-Kurve im Prognosen-Vergleich,
  Ersatz-Rechenweg bei Ausfall) — die Stundenwerte und Tagessummen dieser Anzeigen verschieben sich
  spürbar. Die Spalte **„GTI Modulfläche"** ist jetzt nach Nennleistung gewichtet. Ist der
  **§51-Schalter** aktiv, zieht auch der Kennwert „Einspeiseerlös" in Auswertungen → Finanzen die
  Negativpreis-Stunden ab (bisher nur das T-Konto darunter). Und wer eine **ältere PVGIS-Prognose**
  bewusst aktiviert hat, sieht sie jetzt auch im PV-String-Vergleich und im PDF-Jahresbericht.

### Damit Prognosen nicht mehr schweigen, wenn etwas fehlt

- **Unvollständige Wetter-Abrufe werden ausgewiesen.** Bei mehreren Dachflächen holt eedc die
  Prognose für jede Ausrichtung getrennt. Fiel einer dieser Abrufe aus, enthielten Summe, Ø_Tag und
  alle Tagesbalken nur die Flächen, die geantwortet hatten — bei vier Flächen und einem Aussetzer
  fehlte grob ein Viertel, und **nichts sagte es**. Die Zahlen werden weiterhin weder hochgerechnet
  noch gekappt, aber die Anzeige trägt jetzt einen Hinweis, wie viele Teilanlagen geliefert haben.
  Ein Neuladen später ist die Prognose meist vollständig.
- **24 Nullen sind keine Prognose.** Fällt jede Prognosequelle aus, zeigte der Stunden-Tagesverlauf
  24 Nullen wie eine echte Prognose „0 kWh" — samt Speicher-Vorschau, die daraus „Speicher lädt
  nicht" ableitete. Auch das steht jetzt dran.
- **Solcast-Nutzer erfahren, dass der Stundenverlauf für morgen eine Näherung ist:** Solcast liefert
  eedc ein Stundenprofil nur für **heute**; für einen anderen Tag zeigt eedc das heutige Profil, und
  die Tagessumme kann davon abweichen.
- **Mehrere aktive PVGIS-Prognosen brechen nichts mehr.** Wer eine Sicherung wiederhergestellt hat,
  deren Datei den Aktiv-Zustand nicht mitbrachte, hatte danach **alle** Prognosen aktiv — mit drei
  Folgen: der SOLL-PV-Wert im Monatsbericht war verdoppelt, und **Daten-Checker sowie Social-Karte
  zeigten eine Fehlerseite** statt ihres Inhalts. Ab jetzt ist immer genau eine aktiv; Bestände
  werden beim nächsten Start einmalig bereinigt (die übrigen werden **deaktiviert, nicht gelöscht**),
  und beim Wiederherstellen sagt der Import, was er normalisiert hat.
- **Beide Prognose-Blöcke nennen ihren Tag.** „Stunden-Prognose" und „Stundenwerte" zeigen
  standardmäßig morgen; der Datumswähler saß aber nur im einen Block. Jetzt trägt jede Kopfzeile
  Datum und Prognosequelle.
- **Geplante Rückbauten und Erweiterungen wirken in der Prognose.** Ein PV-String mit
  Stilllegungsdatum in der Zukunft zählte über den ganzen 14-Tage-Horizont mit, ein erst später
  angeschaffter noch gar nicht.

### Was sich sonst noch ändert

- **Neu: Amortisation mit Kalenderjahr** (Forum-Wunsch Radiocarbonat). Unter Auswertungen → ROI steht
  neben der Dauer jetzt auch das voraussichtliche **Break-Even-Jahr** — in der Kachel, unter der Kurve
  und als Beschriftung der Zeitachse. Anker ist dein frühestes Anschaffungsjahr.
- **Neu: Sensor-Auswahl auf passende Einheiten verengen** (Forum-Wunsch fridolin22). Eine Checkbox
  „Nur passende Einheit" im Sensor-Picker blendet abweichende Sensoren aus und nennt deren Anzahl —
  **standardmäßig aus**, damit du bei fehlendem passenden Sensor die vorhandenen siehst und daraus in
  Home Assistant einen Helfer bauen kannst.
- **Das Anschaffungsdatum ist Pflicht.** Es ist die Grenze jeder Auswertung — ohne Datum zählt eine
  Komponente auch für Zeiträume vor ihrer Anschaffung mit — und der Nullpunkt der
  Amortisationskurve. Neue Komponenten brauchen es; für vorhandene meldet es der Daten-Checker jetzt
  als **Fehler** und springt per Klick direkt in das Formular.
- **Ein Klick auf die aktive Datenquelle löscht sie nicht mehr.** Bisher bedeutete derselbe Knopf
  zweierlei — bei inaktiver Quelle „auswählen", bei aktiver „Zuordnung verwerfen", ohne Rückfrage.
  Jetzt öffnet der Klick immer die Zuordnung; entfernt wird ausschließlich über „Keine". Die Zeile
  zeigt außerdem wieder den **Klarnamen** des Sensors neben der Entity-ID.
- **Optionale Felder lassen sich wieder leeren.** Eine einmal gesetzte Wechselrichter-Zuordnung, ein
  Anschaffungs- oder Stilllegungsdatum, alternative Kosten — das Formular meldete Erfolg, der alte
  Wert blieb aber stehen.
- **AC-gekoppelte Speicher sind kein Fehlerzustand mehr.** Der Hinweis „Speicher ohne
  Wechselrichter-Zuordnung" erschien auch dort, wo gar keine Zuordnung nötig ist — und verleitete
  dazu, eine falsche anzulegen. Speicher ohne Zuordnung heißen jetzt neutral „Eigenständige
  Speicher"; gewarnt wird nur noch bei PV-Modulen. Auch die Beschriftung „DC-gekoppelt" ist weg — sie
  war **geraten** (eedc kennt kein Kopplungs-Feld); die Zeile heißt jetzt „Zuordnung" und nennt den
  Wechselrichter beim Namen.
- **§51-Verlust wird wieder ausgewiesen.** Das Anlage-Formular verspricht am §51-Schalter, den
  entgangenen Erlös im Cockpit zu zeigen — seit der neuen Oberfläche tat es das nirgends. Jetzt gibt
  es eine Kachel „§51-Verlust" (€) unter Cockpit → Monat und einen Hinweis an der Einspeise-Zeile des
  T-Kontos.
- **Kennzahlen zeigen 0-Werte wieder an** — die Kachel „Batterieladung Netz" verschwand bei 0 kWh
  ganz, sodass man in Home Assistant nachsehen musste, ob wirklich nichts geladen wurde.
- **PDF-Jahresbericht: die Spalte „PVGIS-Prognose" war immer leer** und die SOLL-Linie im PV-Diagramm
  fehlte deshalb ganz — der Bericht suchte den Monatswert unter einem Namen, den die gespeicherte
  Prognose gar nicht kennt. Die Zahlen sind nicht neu berechnet, sie waren nur nie angekommen. Im
  String-Vergleich desselben PDFs nutzt der Bericht jetzt außerdem die für **jede Dachfläche
  gespeicherte** Prognose statt einer kWp-Verteilung; bei Ost-West-Dächern lagen die SOLL-Werte je
  String dadurch um ~20–25 % daneben.
- **Der spezifische Ertrag im PDF heißt jetzt „Spez. Ertrag (Zeitraum)".** Unter demselben Namen
  standen zwei verschiedene Größen: Cockpit und HA-Sensor rechnen den Wert aufs Jahr hoch, das PDF
  teilt schlicht die Erzeugung des Berichtszeitraums durch die Nennleistung — über die
  Gesamtlaufzeit summiert sich das auf. **Die Rechnung ist unverändert, nur die Beschriftung sagt
  jetzt, welche der beiden Größen dasteht.**
- **PV-Rest heute sinkt gleichmäßig** (#339): Der Sensor `eedc_prognose_rest_today_kwh` zählte die
  laufende Stunde immer voll mit und fiel deshalb nur einmal je Stunde in einem Sprung. Die laufende
  Stunde geht jetzt anteilig nach den verbleibenden Minuten ein.
- **Ab vier Modulfeldern waren zwei Balken gleich eingefärbt** — die vierte Modul-Farbe war exakt die
  Farbe des Balkonkraftwerks. Betroffen war die Kombination „mehrere Dachsegmente + Balkonkraftwerk".
  Es ändert sich nur die Farbe, keine Zahl.
- **Warum weicht mein Gesamtverbrauch vom Herstellerportal ab?** Diese häufige Frage ist jetzt
  beantwortet — mit Rechenrezept zum Nachprüfen: Misst dein Hybrid-Wechselrichter PV und Speicher
  DC-seitig, das Netz aber AC-seitig, stecken die Wandlungsverluste im bilanzierten Gesamtverbrauch
  (typisch 3–5 % der Erzeugung). Beide Werte sind richtig, sie beantworten verschiedene Fragen —
  siehe [Berechnungen §3.1](BERECHNUNGEN.md#31-energie-bilanz-monatskennzahlen).
- **Netzbezugspreis bei dynamischem Tarif erklärt:** Das Feld bleibt Pflicht — es ist der
  Referenzwert für Monate ohne Preis-Mitschrift und für ROI-Rechnungen. Vorrang hat weiterhin der
  stündlich mitgeschriebene Preis.

---

## v4.0.0 — Neue Oberfläche: Cockpit · Komponenten · Auswertungen (Juli 2026)

> eedc hat eine neue Menüstruktur. **Alle Funktionen und alle deine Daten bleiben erhalten** — sie sind nur neu sortiert, nach drei einfachen Fragen: **Wann?** (Cockpit), **Was?** (Komponenten), **Wie ausgewertet?** (Auswertungen). Alte Lesezeichen-Links leiten automatisch auf die neue Heimat um. Die Tabelle „Wo ist was hin?" unten beantwortet die häufigsten Such-Fälle.
>
> Diese Version bringt außerdem einige **Berechnungs-Korrekturen** bei Finanzen und CO₂ mit — **deine Zahlen können sich nach dem Update ändern.** Das ist gewollt: Bitte lies den Abschnitt „Deine Zahlen können sich ändern" weiter unten, bevor du eine Abweichung für einen Fehler hältst.

### Die neue Struktur in 60 Sekunden

- **Cockpit** = die Zeit-Achse: **Live · Tag · Monat · Jahr/Gesamt · Aussicht**. Jede Sicht hat denselben Aufbau (Kennzahlen oben, Verlauf/Energiefluss in der Mitte, Komponenten-Sektionen darunter). **Neu: die Tag-Sicht** — jeden einzelnen Tag mit Stundenverlauf und Tagesbilanz durchblättern.
- **Komponenten** = deine Geräte: PV-Anlage, Speicher, Wärme/Klima, E-Auto, Wallbox, Balkonkraftwerk, Sonstiges — jede mit fester Struktur **Status → Verlauf → Vergleich → Wirtschaftlichkeit**. Die bisherigen Cockpit-Dashboards und Auswertungs-Tabs pro Gerät sind hier zusammengeführt: eine Zahl, eine Heimat. (Die Zukunfts-Prognose je Gerät liegt gebündelt unter Cockpit → Aussicht.)
- **Auswertungen** = analytische Schnitte über die ganze Anlage: **Finanzen · ROI · Prognose-vs-IST · CO₂ · Tabelle**. Das Finanz-T-Konto aus dem Monatsabschluss lebt jetzt hier — mit wählbarem Zeitraum.
- **Einstellungen** = Kachel-Übersicht mit Suche statt langem Dropdown; jede Kachel zeigt ihren Status.
- **Überall:** Blöcke lassen sich verschieben, einklappen und auf Vollbild fokussieren — und einzelne Anzeigen auf einen „Parkplatz" legen (s. u.).

### Du gestaltest jede Sicht selbst

Neu in v4: Du bestimmst, was wo steht — eedc merkt sich deine Anordnung pro Sicht.

- **Blöcke verschieben:** Jeder Block lässt sich per ↑/↓ nach oben oder unten sortieren — das Wichtigste nach vorn.
- **Fokus/Vollbild:** Per ⤢ öffnet ein Block bildschirmfüllend — ideal, um einen Chart oder eine Tabelle groß zu lesen.
- **Einklappen:** Selten Gebrauchtes per ⌄ zuklappen.
- **Parkplatz:** Anzeigen, die du gar nicht brauchst, per Langdruck (bzw. Rechtsklick) auf den „Parkplatz" am Seitenende legen — dort gesammelt und jederzeit zurückholbar. Nichts geht verloren, du blendest nur aus, was dich nicht interessiert.

### Wo ist was hin?

| Gesucht | Neue Heimat |
|---|---|
| Live-Dashboard | Cockpit → Live (weiterhin die Startseite) |
| Aussichten (Prognosen) | Cockpit → Aussicht |
| Übersicht (Cockpit) | Cockpit → Jahr/Gesamt |
| Monatsabschluss-Wizard | Einstellungen → Daten → Monatsdaten — **ein Formular statt Wizard** (s. u.) |
| Finanz-T-Konto des Monats | Auswertungen → Finanzen (Zeitraum wählbar) |
| Geräte-Dashboards (PV, Speicher, WP, …) | Komponenten → ‹Gerät› |
| Sensor-Mapping- & MQTT-Inbound-Wizard | Einstellungen → Datenquellen (s. u.) |
| Energieprofil (Beta-Tab) | Tagessicht → Cockpit → Tag · Tabelle → Auswertungen → Tabelle · Pflege → Einstellungen → Daten |
| Infothek | Einstellungen → Infothek |

*(Vollständige Tabelle: Hilfe → „Was ist neu".)*

### Monatsabschluss: ein Formular statt sieben Wizard-Schritten

Der Monatsabschluss-Wizard ist Geschichte. Monatswerte erfasst und korrigierst du jetzt in **einem** Formular (Einstellungen → Daten → Monatsdaten) — dasselbe Formular für Neuanlage und Korrektur, mit Status-Anzeige je Monat, den bekannten Datenquellen (HA-Statistik, Connector, MQTT, manuell) und dem T-Konto als Gegenprobe in den Auswertungen.

### Datenquellen: eine Fläche statt zwei Wizards

Sensor-Zuordnung neu gedacht: Unter **Einstellungen → Datenquellen** ordnest du **jedem Feld genau eine Quelle** zu — HA-Sensor, MQTT-Topic oder Geräte-Connector. Mit Sensor-Suche, Themen-Baum, Vorzeichen-Invertierung und einer Prüfung je Feld, die Probleme (falsche Einheit, fehlende Statistik …) direkt anzeigt. Die alten Wizards (Sensor-Mapping, MQTT-Inbound) sind damit abgelöst; **bestehende Zuordnungen wurden automatisch übernommen.** Die Richtungs-Schalter (Empfangen + Export über **einen** Broker) findest du unter Einstellungen → Integration.

### Erste Einrichtung im neuen Gewand

Der Setup-Wizard beim ersten Start führt in neuer Optik durch Anlage, Tarif, PV-System und die Verbindung zu Home Assistant — inklusive Schnellstart-Karte und Sensor-Vorschlägen aus dem HA-Energie-Dashboard. (Bestehende Installationen sehen ihn nicht.)

### Deine Zahlen können sich ändern — das sind Korrekturen, keine Fehler

> Mehrere Berechnungen sind in dieser Version genauer geworden. Wenn eine Kennzahl nach dem Update anders aussieht als vorher, war sie **vorher unvollständig** — jetzt stimmt sie.

- **Sonstige Erträge & Ausgaben rechnen jetzt mit.** Monatliche Sonderposten (z. B. Versicherung, Reparatur, THG-Prämie), die du beim Monatsabschluss als „Sonderkosten" erfasst hast, wurden bisher **nirgends** in den Finanz-Summen berücksichtigt. Jetzt fließen sie ins T-Konto und in alle Finanz-Auswertungen ein — und du kannst pro Monat mehrere benannte Positionen erfassen, jeweils als Ertrag **oder** Ausgabe. Bestehende Sonderkosten-Einträge werden beim ersten Start einmalig übernommen.
- **Grundgebühr & Zählergebühr getrennt:** Die Zählergebühr ist jetzt ein eigenes Feld im Stromtarif und wird neben der Grundgebühr separat ausgewiesen (Cockpit Monat/Jahr).
- **CO₂-Ersparnis der Wärmepumpe wird genauer berechnet** — sie kann dadurch **niedriger** ausfallen. Bisher wurde nur das vermiedene Gas grob angesetzt; jetzt zählt der Wirkungsgrad des ersetzten Gaskessels **und** der Stromverbrauch der Wärmepumpe wird gegengerechnet. Cockpit, PDF-Jahresbericht und das WP-Dashboard zeigen jetzt überall denselben Wert.
- **E-Auto-Ersparnis bei mehreren Fahrzeugen korrekt.** Hattest du mehr als ein E-Auto, wurde die Ersparnis aller Fahrzeuge am Vergleichsverbrauch des ersten Autos gemessen. Jetzt rechnet jedes Fahrzeug mit seinem eigenen Vergleichswert — die Gesamt-Ersparnis kann sich dadurch ändern.
- **Dienstwagen zählen nicht in die E-Mobilitäts-Bilanz** (konsistent mit dem Cockpit): Ein als dienstlich markiertes Fahrzeug fließt nicht mehr in Ersparnis-/CO₂-Summen ein.
- **Vorjahres-Vergleich sauberer:** Der Vergleich mit dem Vorjahr berücksichtigt jetzt bei Wärmepumpe, E-Mobilität **und** Energie das Anschaffungs- und Stilllegungsdatum — Geräte, die es im Vorjahr noch nicht (oder nicht mehr) gab, verfälschen den Vergleich nicht länger.
- **Finanz-Block im Cockpit als Komponenten-Tabelle:** Der Finanz-Überblick in Cockpit → Monat/Jahr zeigt jetzt eine Zeile je Komponente (Erträge · Einsparungen · Aufwendungen · Saldo) mit Summenzeile, plus eine Zeile „Ergebnis nach Stromrechnung". Das ersetzt den bisherigen verkürzten Teaser, der optisch eine andere Summe suggerieren konnte.
- **Ältere Jahre werden mit ihrem damaligen Strompreis bewertet** (nachgetragen): Der PDF-Anlagenbericht und die HA-Sensoren rechneten die Eigenverbrauchs-Ersparnis vergangener Jahre mit dem **heutigen** Tarif statt mit dem damals gültigen — bei vier Tarif-Jahren im gemeldeten Fall rund 174 € Abweichung. Cockpit, Auswertungen, Bericht und HA-Export zeigen jetzt denselben Netto-Ertrag.

### Weitere Verbesserungen

- **Chart-Legenden sind klickbar:** In Diagrammen mit mehreren Serien blendet ein Klick auf einen Legenden-Eintrag die Serie aus und wieder ein — die Achsen skalieren mit. Praktisch, um eine dominante Serie auszublenden und die kleinen zu vergleichen.
- **Diagramme als Tabelle ablesen:** In der Vollbild-Ansicht (⤢) lässt sich ein Diagramm per Umschalter als Tabelle anzeigen und als CSV exportieren (zunächst in Cockpit-Monat/-Jahr-Verlauf und Live-Tagesverlauf).
- **Netzbezug hat eine neue Farbe** (dunkles Rot statt Signal-Rot) — Signal-Rot ist jetzt exklusiv für Kosten und Fehler reserviert. Einheitlich in allen Charts.
- **Community: rückwirkend entfernte Monate verschwinden jetzt auch auf dem Server.** Hast du Monatsdaten lokal gelöscht (z. B. eine Fehlbuchung), blieben sie im Community-Vergleich bisher stehen — ab jetzt räumt die nächste Übertragung sie auch dort weg.
- **Speicher: Netzladung wieder überall sichtbar** (das Dashboard las den Wert unter einem veralteten Schlüssel), Ø-Netz-Ladepreis-Vorschlag im Speicher-Formular und Ausweis der Netzladung-Kosten im T-Konto.
- **Live & Aussicht laden gleichmäßiger:** Eine interne Zufalls-Wartezeit beim Prognose-Abruf ist aus dem interaktiven Pfad entfernt — sie gehörte nur in Hintergrund-Jobs. Dazu weniger doppelte Datenabrufe beim Navigieren.
- **Ein Feld, eine Quelle:** Ist dasselbe Feld über HA-Sensor **und** MQTT beliefert, gilt ab jetzt fest der HA-Sensor (bisher überschrieb der MQTT-Wert den HA-Wert). Fällt der HA-Sensor aus, springt nicht mehr still der MQTT-Wert ein — prüfe bei Live-Lücken also zuerst den HA-Sensor.
- **Kleinere Politur:** einheitliche „Abbrechen"-Knöpfe, bessere Dialog-Abstände auf Mobilgeräten, Vergleichspreise als eigene Untergruppe im Monatsdaten-Formular, und die Fußzeile findet jetzt auch übersprungene Monate mitten in der Historie.

### Für HA-Add-on-Nutzer

- Das Update ist als **Breaking Change** markiert (neue Menüstruktur) — der Add-on-Store zeigt deshalb einen Hinweis vor dem Update. Es gehen **keine Daten verloren**; „Breaking" heißt hier: die Oberfläche sieht anders aus, Links/Lesezeichen werden umgeleitet.
- **MQTT intern aufgeräumt:** eine Broker-Verbindung für beide Richtungen (Empfangen + Export), bestehende Einstellungen werden automatisch übernommen. **Sobald eine HA-Verbindung und ein Broker vorhanden sind, veröffentlicht eedc seine HA-Sensoren jetzt standardmäßig automatisch** (vorher nur bei aktiver MQTT-Option) — es können also neue eedc-Entitäten in HA auftauchen. Nicht gewünscht? Einstellungen → HA-Export → Auto-Publish ausschalten.
- **Die exportierten HA-Sensoren rechnen jetzt vollständiger:** Der CO₂-Ersparnis-Sensor trägt die **volle** Bilanz (PV-Eigenverbrauch inkl. Balkonkraftwerk und sonstiger Erzeuger + Wärmepumpe + E-Mobilität) statt nur des PV-Anteils; Autarkie und Eigenverbrauchsquote enthalten jetzt auch Erzeuger hinter dem Hauszähler — beide sind damit deckungsgleich mit dem Cockpit. **Hinweis:** Weil sich der Wert des CO₂-Sensors dadurch einmalig ändert, kann die HA-Langzeitstatistik an der Update-Stelle einen einmaligen Sprung zeigen.

---


## v3.45.9 — Speicher-Vergangenheit selbst geradeziehen (Juni 2026)

> Der Speicher-Vorzeichen-Fix aus v3.45.7 wirkt ab dem Update auf neue Tage. **Ältere Tage** (vor dem Update gerechnet) können in den Auswertungen noch die alte, vertauschte Lade-/Entlade-Richtung zeigen. Diese Version macht das **sichtbar** und gibt dir einen **Knopf**, um die betroffenen Tage gezielt neu zu rechnen — bewusst auf deinen Klick hin, **nicht** automatisch beim Start (das hatte in v3.45.7 die Neustart-Schleife ausgelöst).

### Was sich für dich ändert

- **Neuer Eintrag im Daten-Checker: „Batterie – Vorzeichen-Historie".** Er erkennt Tage, an denen das Speicher-Vorzeichen noch verdreht gespeichert ist (Vergleich mit den HA-Statistics), und listet sie auf. Nur relevant, wenn du einen Hausspeicher hast und im HA-Add-on-Modus läufst.
- **Zwei Reparatur-Knöpfe:** **„Zeitraum neu aggregieren"** rechnet mehrere Tage auf einmal neu (bis zu 31 Tage pro Lauf — bei mehr einfach erneut anstoßen), **„Tag reparieren"** einen einzelnen. Nach dem Lauf verschwindet der Eintrag, sobald die Richtung stimmt.
- **Nichts passiert ungefragt:** Die Korrektur läuft nur, wenn du sie auslöst (Pull statt Push). Dein Add-on startet weiterhin sofort.
- **Live-Dashboard war und ist korrekt** — es ging nie um die Live-Ansicht, nur um gespeicherte Vergangenheitswerte.

---

## v3.45.8 — Hotfix: Add-on startet wieder (Juni 2026)

> Falls dein Add-on nach dem Update auf **v3.45.7** in eine **Neustart-Schleife** geraten ist und nicht mehr erreichbar war: Das behebt diese Version. Ursache war die in v3.45.7 eingeführte einmalige Neuberechnung aller Verlaufstage — sie lief beim Start zu lange (viele externe Abrufe) und der HA-Supervisor brach den Start ab. Diese Neuberechnung wurde **entfernt**.

### Was sich für dich ändert

- **Add-on startet wieder normal** — direkt nach dem Update auf v3.45.8.
- **Der Speicher-Vorzeichen-Fix aus v3.45.7 bleibt aktiv:** neue/laufende Tage werden korrekt dargestellt. Bereits gespeicherte **Vergangenheitstage** können noch die alte (vertauschte) Speicher-Richtung zeigen — sie korrigieren sich, sobald ein Tag neu berechnet wird (automatisch über die Zeit oder gezielt per „Tag neu berechnen" im Energieprofil). Eine schonende automatische Nachkorrektur kommt separat.

---

## v3.45.7 — Speicher: Laden/Entladen in den Auswertungen richtig herum (Juni 2026)

> In mehreren Auswertungs-Sichten war beim Hausspeicher die Lade-/Entlade-Richtung vertauscht — das **Laden** wurde z. B. im Energieprofil-Tagesverlauf als **Erzeugung** dargestellt. Das ist behoben. (Das **Live-Dashboard war korrekt** — dort fiel es nicht auf.)

### Was sich für dich ändert

- **Energieprofil-Tagesverlauf:** Batterie-**Laden** erscheint jetzt korrekt als Verbrauch (▼ unten) statt als Erzeugung (▲ oben), und die „verfügbare Energie"-Linie zählt es nicht mehr mit.
- **Tageswerte & Speicher-Wirtschaftlichkeit:** Lade-/Entlade-Mengen und die Netz-Ladekosten werden jetzt der richtigen Richtung zugeordnet.
- **Einmalige Neuberechnung:** Beim ersten Start nach dem Update werden deine Verlaufstage einmalig neu gerechnet (bei viel Historie ein paar Minuten) — danach stimmen auch die Vergangenheitswerte.

---

## v3.45.6 — „Solarprognose heute" ist jetzt überall derselbe Wert (Juni 2026)

> Je nach Seite zeigte eedc für „Solarprognose heute" leicht unterschiedliche Werte — Cockpit, Kurzfrist-Karte, die Vergleichstabelle und der MQTT-Sensor rechneten den Wert jeweils eigenständig. Das ist behoben.

### Was sich für dich ändert

- **Ein Wert überall:** Die PV-Tagesprognose (heute, Rest heute, morgen/übermorgen, Vor-/Nachmittag, Stundenprofil) kommt jetzt aus **einem** Rechenweg und ist auf allen Sichten identisch — Cockpit/Live, Aussicht, Kurzfrist-Karte, Auswertungen, die „eedc"-Spalte im Prognosen-Vergleich **und** die HA-/MQTT-Sensoren. Der Wert aktualisiert sich über den Tag (er „rollt" mit dem Wetter mit), aber überall gleich.

  > ⚠ **Nachträglich richtiggestellt (August 2026):** Der Satz gilt für die **eedc-eigene** Prognose — das ist die Standardquelle, und dort stimmt er unverändert. Hast du **Solcast oder SFML** als Quelle eingestellt, gilt er nicht: Die HA-/MQTT-Sensoren trugen schon damals **immer** die eedc-Prognose, nie Solcast oder SFML. Das ist Absicht, denn beide liegen über ihre eigene Home-Assistant-Integration ohnehin nativ dort. Aufgefallen ist es lange nicht, weil bis vor Kurzem auch auf dem Bildschirm nur ein **Teil** der Zahlen der gewählten Quelle folgte. Seit der Live-Block vollständig ihr folgt, gehen Bildschirm und Sensor bei diesen beiden Quellen sichtbar auseinander — nachzulesen im Abschnitt „Drei Zahlen im Live-Cockpit, die sich nicht addierten".
- **Mehrere Dachflächen genauer:** Bei Ost/West- oder Mehrfach-Ausrichtung wird jede Fläche getrennt gerechnet und dann summiert — der „heute"-Wert kann sich dadurch leicht von früher unterscheiden (genauer).
- **MQTT „PV-Prognose heute":** trägt jetzt den vollen Tagesprognose-Wert (wie die App). Wer den verbleibenden Rest braucht, nutzt „PV-Prognose Rest heute".
- **Genauigkeits-Tagesabschluss stabiler:** Der Vergleich Prognose↔IST nutzt den fertigen Tageswert (nach Sonnenuntergang festgeschrieben) statt eines Zwischenstands vom Nachmittag.

---

## v3.45.5 — Live-Tagesverlauf ohne falsche Leistungs-Spitzen (Juni 2026)

> Bei Wechselrichtern oder Zählern mit grober kWh-Auflösung (oder seltener Cloud-Aktualisierung) zeigte der Live-Tagesverlauf gelegentlich einzelne, physikalisch unmögliche Leistungs-Nadeln — die Tagessumme stimmte, nur die Kurve sah „zackig" aus.

### Was sich für dich ändert

- **Saubere Live-Kurve auch bei grobem Zähler:** Erkennt eedc, dass dein Zähler zu selten meldet, glättet es nur die **Kurvenform** anhand deines Live-Leistungssensors — die **Energiewerte (Stunde/Tag) bleiben unverändert exakt**. Bei einem feinen Zähler ändert sich nichts.

> Standalone-/MQTT-Installationen waren nie betroffen (sie rechnen ohnehin leistungsbasiert).

---

## v3.45.4 — Sonstige Erzeuger (z. B. BHKW) zählen in die Bilanz (Juni 2026)

> Wer einen eigenen Stromerzeuger außer PV oder Balkonkraftwerk gepflegt hat — etwa ein **Mini-BHKW** — unter „Sonstiges", sah dessen Erzeugung bisher nur isoliert. In Eigenverbrauch und Autarkie floss sie nicht ein. Weil dein Einspeise- und Netzbezugszähler aber den Strom **aller** Erzeuger im Haus messen, wurde deine Autarkie dadurch zu niedrig angezeigt.

### Was sich für dich ändert

- **Sonstige Erzeuger zählen jetzt überall mit** — im Monatsbericht, in der Cockpit-Übersicht, in den Auswertungen und im Live-Dashboard. Eigenverbrauch und Autarkie stimmen damit auch, wenn neben der PV noch ein weiterer Erzeuger einspeist.
- **PV-Kennzahlen bleiben sauber getrennt:** spezifischer Ertrag und Performance-Ratio bewerten weiterhin nur die PV-Anlage — ein BHKW verfälscht sie nicht mehr.
- **Bewusst noch offen:** CO₂-Einsparung und Wirtschaftlichkeit eines brennstoffbetriebenen Erzeugers (Brennstoffkosten, Emissionen) werden noch nicht bewertet — das folgt mit einem eigenen Modell.

> Inselanlagen ohne Netzanschluss sind davon nicht betroffen.

---

## v3.45.3 — Daten-Checker erkennt vertauschte Leistungs-/Energie-Sensoren (Juni 2026)

> Wenn beim Sensor-Mapping ein **kWh-Zählerstand** versehentlich in einem **Leistungs-Slot (W)** landet — oder umgekehrt ein **Leistungssensor** in einem kWh-Slot — fiel das bisher kaum auf: typisch klemmte der live berechnete Hausverbrauch auf 0, während die Monatswerte normal aussahen.

### Was sich für dich ändert

- **Der Daten-Checker findet diese Verwechslung jetzt von selbst.** Er prüft alle gemappten Sensoren (Live + Zähler, Anlage + Investitionen): ein kWh-Sensor im Leistungs-Slot wird als **Fehler** gemeldet, ein Leistungssensor im kWh-Slot als **Warnung**. So siehst du direkt, welcher Sensor zu korrigieren ist.
- **Bessere Ursachen-Hinweise:** Die Prüfungen „Einspeisung größer als PV-Erzeugung" und „negativer Hausverbrauch" weisen jetzt auf vertauschte Netz-Sensoren als wahrscheinliche Ursache hin.

> Ohne Home-Assistant-Anbindung (Standalone-Betrieb) wird dieser Check still übersprungen.

---

## v3.45.2 — Hotfix: Add-on startet wieder vollständig (Juni 2026)

> Falls du **v3.45.1** installiert hattest und viele Seiten/Funktionen nicht erreichbar waren, behebt diese Version das. Ursache war eine am selben Tag erschienene Fremd-Bibliothek (fastapi 0.137.0), die beim Add-on-Start fast alle API-Routen verschluckte — wir haben sie auf die funktionierende Version festgenagelt. Inhaltlich identisch zu v3.45.1 (keine weiteren Änderungen).

---

## v3.45.1 — Korrektere Detail-Werte & schnelleres Speicher-Cockpit (Juni 2026)

> Diese Version bringt vor allem **unter der Haube** Aufräumarbeiten: Der Berechnungs-Kern wurde an vielen Stellen auf eine gemeinsame Quelle zusammengeführt, damit dieselbe Kennzahl überall denselben Wert zeigt. **An den Funktionen ändert sich nichts** — ein paar Detail-Werte werden dadurch korrekter.

### Was sich für dich ändert

- **Eigenverbrauchsquote bleibt bei höchstens 100 %.** In der Aussichten-Prognose und im PDF-Jahresbericht konnte die Eigenverbrauchsquote rechnerisch über 100 % springen, wenn Mess- und Importdaten leicht auseinanderliefen. Sie wird jetzt überall sauber auf 100 % begrenzt.
- **Finanz-Prognose stürzt bei E-Autos ohne Kilometerstand nicht mehr ab.** Wer ein E-Auto ohne gepflegte km-Daten hat, bekam in den Aussichten teils gar keine Finanzprognose mehr (Fehler) — behoben.
- **Speicher-Cockpit lädt schneller.** Die Speicher-Wirtschaftlichkeit wird mit weniger Datenbankaufwand geladen.
- **Monatsansicht genauer bei Alt-/Importdaten und Dienstwagen.** In der aggregierten Monatsansicht wurde Wärmepumpen-Heizenergie aus älteren Importen teils nicht mitgezählt, und dienstliche E-Autos/Wallboxen rutschten in die Eigen-Bilanz. Beides ist jetzt an die übrigen Auswertungen angeglichen.

> Hintergrund für Technik-Interessierte: Komponenten-Aggregation, Netzbezugskosten, Autarkie/Eigenverbrauch/spez. Ertrag und die Speicher-Wirtschaftlichkeit laufen jetzt über einen zentralen Berechnungs-Layer — das verhindert künftige Abweichungen zwischen Cockpit, Auswertungen, Monatsbericht, HA-Export und PDF.

---

## v3.45.0 — Einheitliches Design: Farben, Tooltips, KPI-Karten & direkt verlinkbare Reiter (Juni 2026)

> Diese Version ist die sichtbare **Design-Grundlage** für die kommende neue Menüstruktur (4.0.0): überall dieselben Farben, Tooltips, Kennzahl-Kacheln und Schreibweisen. **An den Funktionen ändert sich nichts** — nur das Erscheinungsbild wird einheitlich. (Eine klickbare Vorschau der neuen Menüstruktur kommt separat.)

### Was sich für dich ändert

- **Eine Farbe = eine Bedeutung.** Farben bedeuten jetzt app-weit dasselbe: **Netzbezug ist überall Dunkelrot** (das helle Rot bleibt für Kosten, Minuswerte und Fehler), PV/Solar einheitlich gelb, Speicher Ladung = Grün / Entladung = Blau, und „deine Anlage" im Community-Vergleich immer Blau. Vorher unterschieden sich diese Farben je nach Seite.
- **Dunkelmodus besser lesbar.** Gedämpfte Texte/Hinweise und die Diagramm-Achsen/Gitterlinien passen sich jetzt sauber dem Dunkelmodus an (vorher teils zu grell oder fest hell).
- **Einheitliche Tooltips.** Alle Tooltips (Diagramm-Werte, Berechnungs-Herleitungen, Kurzhinweise) sehen jetzt gleich aus (dunkel, abgerundet) und liegen zuverlässig über Dialogen.
- **Komponenten immer in derselben Reihenfolge.** In allen Listen, Diagrammen und Berichten erscheinen die Komponenten-Typen jetzt in einer einheitlichen Reihenfolge (vorher teils alphabetisch, z. B. Balkonkraftwerk fälschlich zuerst).
- **Einheitliche Schreibweisen.** Prozentwerte mit Leerzeichen („84,2 %"), und „eedc" wird jetzt auch in den PDF-Berichten und auf der Website klein geschrieben.
- **Kennzahl-Kacheln aus einem Guss.** Die Kacheln in Cockpit, Auswertungen und den Dashboards haben jetzt überall gleiche Schriftgrößen, Icon-Positionen und Einheiten-Abstände.
- **Reiter direkt verlinkbar.** In **Auswertungen**, **Aussichten** und **Community** hat jeder Reiter jetzt eine eigene Adresse (z. B. `…/#/auswertungen/finanzen`). Lesezeichen und die Zurück-Taste landen wieder beim richtigen Reiter. Bedienung und Aussehen der Reiter bleiben gleich.

---

## v3.44.0 — Einstellbare Günstig-Schwelle, schlauere Mehrtages-Prognose & Stundenprofile (Juni 2026)

### Was sich für dich ändert

- **Dokumente-ZIP funktioniert auch ohne Infothek-Einträge.** Wer alle Berichte fürs ZIP ankreuzte, aber keine Infothek gepflegt hat, bekam einen Fehler — und gar kein ZIP. Jetzt zeigt die Infothek-Dossier-Karte direkt „Keine Einträge vorhanden" und ist gar nicht erst wählbar; die übrigen Berichte laden normal.

### Für HA-Export-Nutzer (Sensoren nach Home Assistant)

- **Günstig-Schwelle selbst festlegen.** Ab wann eine Stunde als „günstig" gilt (Standard: mindestens 10 % unter dem Tagesdurchschnitt ohne die 3 teuersten Stunden), stellst du jetzt oben auf der MQTT-Export-Seite je Anlage ein (0–50 %). Damit steuerst du selbst, wie viele günstige Stunden deine Automationen bekommen — z. B. 7,5 % für den verbreiteten Faktor Ø×0,925.
- **Mehrtages-Prognose nutzt dein gelerntes Korrekturprofil.** „PV-Prognose morgen/übermorgen/Tag+3" (und die Spalte „eedc" im Prognosen-Vergleich) korrigieren OpenMeteo jetzt pro Stunde mit deinem Korrekturprofil — saisonale Verschattung fließt also auch in die Folgetage ein, nicht nur in den Live-Tagesverlauf. Sensor und Prognosen-Vergleich zeigen denselben Wert. Ohne gelerntes Profil ändert sich nichts. Kleiner Hinweis: Die Folgetag-Werte können sich jetzt auch über Nacht ändern, wenn das Korrekturprofil dazulernt — das ist gewollt.
- **Stundenprofile an allen Prognose-Sensoren.** Auch morgen/übermorgen/Tag+3 tragen jetzt das komplette 24-Stunden-Profil als Attribut — damit lassen sich Lade- und Verbrauchsplanungen für morgen direkt als HA-Template bauen (Beispiel in der [Sensor-Referenz](SENSOR-REFERENZ.md)). Es gilt immer: Sensor-Tageswert = Summe des Stundenprofils.
- **Status-Sensoren aufgeräumt.** „Letzter Import" und „Erfasste Monate" erscheinen bei neuen Installationen im Diagnose-Bereich des eedc-Geräts statt in der normalen Sensor-Liste (bestehende Entitäten behalten ihren Platz).
- **Alle Export-Sensoren jetzt in der Hilfe dokumentiert** — neuer Abschnitt „Export-Sensoren (eedc → HA)" in der [Sensor-Referenz](SENSOR-REFERENZ.md) mit Bedeutung, Zeitbezug und den Prognose-/Preis-Details.

---

## v3.43.0 — HA-Export-Feinschliff, Cloud-Import ohne Timeout & Anker SOLIX bestätigt (Juni 2026)

### Was sich für dich ändert

- **Cloud-Import bricht nicht mehr mit „Failed to fetch" ab.** Wer historische Daten aus einer Hersteller-Cloud importiert (Anker, EcoFlow, Sungrow …), bekam bei längeren Zeiträumen manchmal die Fehlermeldung „Failed to fetch", obwohl der Import im Hintergrund noch lief. Der Abruf läuft jetzt sauber im Hintergrund — der Wizard zeigt „Abruf läuft im Hintergrund … (Sekunden)" und wartet zuverlässig, egal wie lange es dauert. Gilt für alle Cloud-Provider.
- **Anker SOLIX vollständig importiert + bestätigt.** Der Anker-SOLIX-Import füllt jetzt auch Netzbezug und Batterie-Werte korrekt (sie kamen aus den falschen Datenbereichen) und ist gegen die gelegentliche Drosselung der Anker-Cloud abgesichert. Nach erfolgreichem Gerätetest ist der Import nicht mehr als „in Erprobung" gekennzeichnet.

### Für HA-Export-Nutzer (Sensoren nach Home Assistant)

- **„PV-Prognose heute" neu + „Rest heute" korrigiert.** „PV-Prognose Rest heute" zeigt jetzt wirklich nur die Prognose der **verbleibenden** Stunden (wie viel PV kommt noch) — vorher war versehentlich der ganze Tageswert drin. Der neue Sensor **„PV-Prognose heute"** liefert den rollenden Tageswert (bisher erzeugt + Rest).
- **„Günstige Stunden" mit echter Preis-Schwelle.** Bisher waren immer die 5 billigsten Stunden je Tag/Nacht „günstig" (also fast konstant 10). Jetzt zählt nur als günstig, was auch **spürbar unter dem Tagesschnitt** liegt — getrennt als **„Günstige Stunden Tag"** und **„Günstige Stunden Nacht"**. Besser geeignet, um Verbraucher oder Speicherladung gezielt zu schalten.
- **„Spezifischer Ertrag" aufs Jahr normiert.** Der Sensor zeigte die Summe über die gesamte Laufzeit geteilt durch die heutige Leistung — bei mehreren Jahren ein Vielfaches des gewohnten Werts. Jetzt entspricht er dem Jahreswert aus dem Cockpit.

---

## v3.42.1 — Korrekturen aus euren Rückmeldungen (Juni 2026)

### Was sich für dich ändert

- **Anlagen-/Jahresbericht: „Sonstige Erträge & Ausgaben" jetzt vollständig.** Im PDF-Bericht waren die manuell gepflegten sonstigen Positionen nur teilweise berücksichtigt — ein Monat mit einer größeren Sonderausgabe konnte fälschlich positiv erscheinen, und die Monatszeilen summierten sich nicht sauber auf den Jahres-Netto-Ertrag. Jetzt landet jede Position im richtigen Monat (negative Monate werden auch negativ dargestellt), und die Finanz-Übersicht zeigt „Sonstige Erträge/Ausgaben" als eigene Zeile. Cockpit, Auswertung und Bericht passen damit durchgängig zusammen.
- **Anker-SOLIX-Import: Netzbezug und Batterie-Werte korrekt.** Beim Import fehlte bisher der Netzbezug ganz, und die Batterie-Lade/Entlade-Werte stimmten nicht. eedc fragt jetzt die richtigen Datenbereiche der Anker-Cloud ab und füllt alle Werte korrekt. (Der Import bleibt vorerst als „in Erprobung" markiert, bis ein weiterer Gerätetest das bestätigt.)

### Gut zu wissen

- **Standalone/Docker: PDF-Export repariert.** Wer eedc als eigenständige Docker-Variante betreibt, konnte seit Umstellung auf die neue PDF-Engine keine Berichte mehr erzeugen (Fehlermeldung zu einer fehlenden System-Bibliothek). Dem Standalone-Image fehlten ein paar Schriften-/Grafik-Bibliotheken — die sind jetzt dabei. **Das HA-Add-on war nie betroffen.** Nach dem Update einmal `docker compose pull && docker compose up -d`.
- **HA-Export: Port klarer beschriftet.** Der für den REST-Export benötigte Port 8099 trägt in den Add-on-Netzwerkeinstellungen jetzt eine Beschreibung, die erklärt, dass er nur für den REST-Sensor-Export gebraucht wird (für die normale Nutzung und MQTT bleibt er aus).

---

## v3.42.0 — Prognose lernt saisonale Verschattung, Anker-SOLIX repariert & Berichte als ZIP (Juni 2026)

### Was sich für dich ändert

- **Die PV-Prognose lernt jetzt saisonale Verschattung.** Wenn Bäume oder Gebäude deine Anlage je nach Jahreszeit unterschiedlich beschatten (belaubt vs. kahl), konnte die bisherige Korrektur das nicht auseinanderhalten — gleicher Sonnenstand wurde über die Jahreszeiten gemittelt. Jetzt lernt eedc einen eigenen Korrekturfaktor **pro Monat und Stunde** aus deinen vorhandenen Daten. Aktiv wird ein Monat, sobald genug Messpunkte da sind (~50 Stunden); bis dahin gilt die bisherige Korrektur weiter. Was eedc gelernt hat, siehst du im neuen Heatmap-Tab **„Saison (Monat × Std.)"** beim Korrekturprofil. Gilt für die eedc-Prognose — Solcast/SFML bleiben unverändert.
- **Anker-SOLIX-Cloud-Import repariert.** Anker hat das Anmelde-Verfahren seiner Cloud umgestellt; eedc spricht jetzt das aktuelle Schema, und auch der Datenabruf läuft über den aktuellen Endpunkt. Falls beim Login etwas hakt, nennt die Fehlermeldung jetzt den konkreten Grund (falsches Passwort, Verifizierung nötig, zu viele Anfragen).
- **Mehrere PDF-Berichte als ein ZIP.** In Einstellungen → Stammdaten → Anlage → Dokumente kannst du Berichte ankreuzen und ab zwei Stück gesammelt als ZIP herunterladen.

- **HA-Export ohne Stolpersteine.** Das YAML-Snippet für den REST-Export enthält jetzt automatisch die richtige Adresse deines eedc (vorher stand dort ein Platzhalter, der unbemerkt dazu führte, dass in HA gar keine Entitäten entstanden) — inklusive Hinweis, dass im Add-on Port 8099 freigegeben sein muss. Und der MQTT-Auto-Publish schickt die Sensoren jetzt schon ~2 Minuten nach dem Start, statt erst nach einer Stunde — neue Sensoren erscheinen nach einem Update sofort in HA.

### Gut zu wissen

- **Aussichten und Cockpit rechnen jetzt auch im Detail identisch** — die Aussichten nutzen dieselbe gemeinsame Finanzberechnung wie Cockpit und Berichte (Monat für Monat mit dem jeweiligen Monatspreis, auch beim Dienstwagen-Abzug). Bei dynamischen Tarifen können sich einzelne Aussichten-Werte dadurch leicht ändern — sie sind jetzt die korrekten.
- **MQTT-Auto-Publish läuft jetzt automatisch mit, sobald der MQTT-Export aktiviert ist** (`mqtt.enabled: true` in der Add-on-Konfiguration). Bisher brauchte es zusätzlich die separate Option `mqtt.auto_publish` (Standard: aus) — wer die nicht kannte, bekam Sensor-Updates nur beim manuellen Klick „Sensoren publizieren". Die Option bleibt gültig, ist aber nicht mehr nötig.

---

## v3.41.0 — Überall dieselben Finanzwerte & täglicher Connector-Abruf (Juni 2026)

### Was sich für dich ändert

- **Cockpit, Auswertungen und Anlagenbericht zeigen jetzt dieselben Finanzwerte.** Bei dynamischen Stromtarifen (Tibber, aWATTar, EPEX) konnten Eigenverbrauchs-Ersparnis, Netto-Ertrag und Amortisation je nach Ansicht unterschiedlich ausfallen, weil jede Sicht ihre eigene Rechnung hatte. Jetzt rechnen alle über **eine gemeinsame Berechnung** — Monat für Monat mit dem jeweiligen Monatspreis, inklusive Speicher-/V2H-Anteil und deiner „Sonstigen Erträge & Ausgaben". Was du im Cockpit siehst, steht genauso im PDF und im HA-Export.
- **Der Geräte-Connector holt deine Zählerstände jetzt einmal täglich automatisch** — auch ohne aktivierten MQTT-Inbound. Bisher füllte sich der Monatsabschluss-Vorschlag ohne MQTT nur, wenn du manuell „Aktuelle Daten anfordern" geklickt hast.
- **Anlagenbericht: Batteriespeicher jetzt in der Analyse.** Der Bericht enthält eine eigene Speicher-Sektion mit Kapazität, Ladung/Entladung, Vollzyklen und Wirkungsgrad.

### Gut zu wissen

- **Die alte PDF-Engine (reportlab) ist entfernt** — alle Berichte kommen jetzt aus derselben Engine (WeasyPrint), die seit v3.37.0 ohnehin der Standard war. Die Add-on-Option `pdf_engine` ist damit ohne Funktion; bestehende Konfigurationen bleiben gültig, der Wert wird einfach ignoriert.

---

## v3.40.0 — eedc-Prognose & günstige Stunden als HA-Sensoren (Juni 2026)

### Was sich für dich ändert

- **eedc schickt jetzt seine eigene PV-Prognose nach Home Assistant.** Bisher exportierte eedc vor allem Monatswerte; jetzt gibt es Sensoren für die **eigene** Vorhersage: Rest-Ertrag heute, die Erträge für morgen/übermorgen/in drei Tagen und einen „Speicher voll um"-Zeitpunkt (gerechnet ab deinem **aktuellen** Speicherstand, also automatisierungstauglich). Bewusst nur die eedc-eigene Prognose (OpenMeteo + Lernfaktor) — Solcast/SFML liegen, falls du sie nutzt, über ihre eigene HA-Integration ohnehin schon vor.
- **Börsenpreis-Trigger für dynamische Tarife.** Ein neuer Sensor sagt dir, wie günstig die **aktuelle Stunde** im Tagesverlauf ist (Rang 1–5 = eine der fünf günstigsten Stunden, sonst „teuer"), und das **getrennt für Tag und Nacht** (die Fenster wandern saisonal mit Sonnenauf-/-untergang). Damit kannst du in HA eigene Automatisierungen bauen — Wallbox laden, Speicher takten, Verbraucher schalten. **eedc liefert nur das Signal, die Strategie baust du selbst** — bewusst kein fertiger Auto-Pilot.
- Alle Werte kommen wie gewohnt **doppelt**: als HA-Sensor (Add-on) und als MQTT-Topic, gruppiert unter dem eedc-Gerät deiner Anlage. Stunden-Profile (Prognose- und Preis-Verlauf) hängen als Sensor-Attribut dran, statt den HA-Verlauf mit 24 Einzel-Sensoren zu fluten.

### Gut zu wissen

- **Geräte-Connector liefert kWh jetzt auch bei älteren Einrichtungen.** Wenn du den Connector vor v3.39.0 eingerichtet hattest, blieben PV-/Speicher-/Wallbox-Energiewerte trotz Update leer — eine automatische Reparatur beim Start ordnet die Messungen jetzt nachträglich den richtigen Komponenten zu (#300).

---

## v3.39.2 — Internes Aufräumen (Juni 2026)

### Was sich für dich ändert

- **Für dich ändert sich praktisch nichts** — diese Version ist eine interne Aufräum-Runde vor dem nächsten größeren Umbau: einheitlichere Fehler-Antworten im Hintergrund, eine korrigierte Daten-Herkunfts-Spur (Diagnose) und aktualisierte Bau-Werkzeuge. Einzig sichtbar: einige Fehlermeldungen sind im Wortlaut leicht vereinheitlicht (z. B. „Anlage 5 nicht gefunden" statt „Anlage mit ID 5 nicht gefunden"). Keine Funktion ändert ihr Verhalten.

---

## v3.39.1 — §51-Schalter pro Anlage & MQTT-Sensoren nach HA (Juni 2026)

### Was sich für dich ändert

- **§51 EEG ist jetzt ein Schalter pro Anlage.** Der „§51-Verlust" (entgangener Erlös, wenn du bei negativem Börsenpreis einspeist) wurde bisher automatisch für jede Anlage berechnet, sobald Börsenpreis-Daten vorlagen — auch wenn deine Anlage §51 gar nicht unterliegt. §51 EEG gilt rechtlich nur für **Neuanlagen** (ab Solarpaket I, Inbetriebnahme i. d. R. ab dem 25.02.2025). Neu gibt es deshalb in den **Anlagen-Stammdaten** (unter *Steuerliche Behandlung*) die Checkbox **„Anlage unterliegt §51 EEG"**. Sie ist **standardmäßig aus** — der §51-Verlust erscheint nur, wenn du sie aktiv setzt. Bestehende Anlagen ändern sich also nach dem Update nicht, bis du den Haken bewusst setzt. Anlass: rapahl.
- **MQTT-Sensoren landen wieder zuverlässig in Home Assistant.** Wenn du eedc-Werte per MQTT an HA schickst, konnten die Sensoren stehenbleiben, während das Log „erfolgreich, keine Fehler" meldete. Zwei Ursachen sind behoben: ein Broker-Mismatch (automatischer und manueller Versand konnten auf verschiedene Broker zielen) und eine geschönte Erfolgsmeldung. Jetzt nutzen automatischer Versand, manuelle Schaltfläche und Test denselben Weg, und das Log zeigt echte Zahlen und konkrete Fehlergründe (z. B. „Connection refused"). Danke an JayJayX.

---

## v3.39.0 — Connector liefert kWh, Amortisation ab Anschaffungsdatum (Juni 2026)

### Was sich für dich ändert

- **Geräte-Connector erfasst jetzt auch die Energiewerte (kWh) automatisch.** Bisher zeigte der Connector nur die Live-Leistung in Watt — „Heute" und die Monatswerte blieben leer, obwohl die Kachel „Automatische Zählerstandserfassung" das versprach. Jetzt liest eedc alle 5 Minuten die Zählerstände aus und füllt damit Tagesverlauf und Monatsabschluss. **Neu im Connector-Setup:** die Karte „Zuordnung zu Investitionen" — ordne pro gemessener Kategorie (PV, Speicher, Wallbox …) die passende Komponente zu, dann landen die Werte am richtigen Ort (z. B. ein EcoFlow, der PV **und** Speicher misst).
- **Amortisation und ROI rechnen jetzt erst ab dem Anschaffungsdatum.** Bisher wurde der PV-Ertrag über alle vorhandenen Monate summiert — auch über Zeiträume vor der Anschaffung deiner Anlage. Dadurch sah die Amortisation etwas zu günstig aus. Jetzt zählen nur die Monate, in denen deine PV tatsächlich in Betrieb war. (Greift nur, wenn ein Anschaffungsdatum gesetzt ist.)
- **Setup-Wizard: Sensor-Zuordnung übersichtlicher.** Jedes Feld bietet nur noch „HA-Sensor" oder „Kein Sensor". Die früheren Optionen „kWp-Verteilung", „EV-Quote", „COP-Berechnung", „Manuell" waren eine Falle — sie sahen wählbar aus, lieferten aber nie Daten. Diese Logik passiert ohnehin automatisch in der Auswertung. Bestehende Einstellungen werden beim Update automatisch umgestellt.

### Gut zu wissen

- Interne Aufräumarbeiten am Daten-Checker (Modul-Struktur, ein maskierter Fehler im Drift-Check behoben) — keine sichtbare Änderung, aber wartbarer und robuster.

---

## v3.38.0 — CO₂-Amortisation, String-Verteilung & Negativpreise (Juni 2026)

### Was sich für dich ändert

- **Neu: „Ab wann ist meine Anlage klimapositiv?"** Der CO2-Tab der Auswertung stellt deiner laufenden CO₂-Einsparung jetzt die graue Herstellungs-Last deiner Komponenten gegenüber und zeigt den Punkt, ab dem sich beides ausgleicht — erreicht oder hochgerechnet. Für PV und Speicher zählt die volle Herstellungs-Last, für Wärmepumpe und E-Auto nur die Differenz zur Alternative (Gasheizung bzw. Verbrenner), weil eedc auch die laufende Einsparung schon als Differenz rechnet. Die Richtwerte (z. B. 1000 kg CO₂/kWp PV) kannst du pro Investition mit einem Herstellerwert übersteuern.
- **Multi-String-Anlagen mit nur einem PV-Sensor: Auswertung je Dachseite funktioniert jetzt.** Wenn du mehrere Strings (z. B. Ost + West) hast, aber nur einen Gesamt-PV-Zähler, verteilt eedc die Erzeugung jetzt anteilig nach kWp auf die einzelnen Strings. Damit greifen Per-String-Auswertungen, die vorher leer blieben. Im Daten-Checker siehst du, ob ein String **gemessen** (eigener Sensor) oder **verteilt** (nach kWp) ist.
- **Negative Börsenpreise werden korrekt behandelt.** Hast du einen Einspeise-Tarif mit Börsenpreis-Bezug, wird Einspeisung in Stunden mit negativem Preis jetzt nicht mehr als Erlös gezählt — in allen Auswertungen (Cockpit, Aussichten, ROI, PDF).
- **Flex-Stromtarif: Auswertung und Cockpit zeigen jetzt denselben Wert.** Bei dynamischem Tarif (z. B. Tibber) nutzt die Finanz-Auswertung jetzt deinen aufgezeichneten Monats-Durchschnittspreis — vorher konnte die Eigenverbrauchs-Ersparnis dort vom Cockpit abweichen. Danke an rilmor.

### Gut zu wissen

- **Daten-Checker meckert weniger zu Unrecht:** Komponenten, die du per CSV-/Custom-Import oder manuell pflegst (ohne Sensor-Mapping), gelten jetzt als in Ordnung mit Quellen-Hinweis. Und bei Wallbox + E-Auto verschwinden zwei Fehlalarme (Pflege-Konflikt bzw. „E-Auto-Zähler fehlt", obwohl die Wallbox die Ladeenergie schon misst).

---

## v3.37.1 — Prognosen-Seite, WP-Betriebsstunden & SFML-Stundenprofil (Juni 2026)

### Was sich für dich ändert

- **Wählst du „Solar Forecast ML" (SFML) als Prognosequelle, zeigt eedc jetzt dessen echtes Stundenprofil über drei Tage.** Bisher wurde nur SFMLs Tagessumme auf die OpenMeteo-Kurve verteilt — jetzt nutzt eedc die anlagengelernte Stundenform direkt (auch für „Speicher voll um …" und den Verbleibend-Wert).
- **Wärmepumpen-Betriebsstunden sind jetzt überall sichtbar.** Neben den Kompressor-Starts erscheinen die Betriebsstunden im Monatsbericht (Kachel), im Energieprofil (zuschaltbare Spalte in Tages- und Stunden-Tabelle), im PDF-Jahresbericht und beim HA-Sensor-Export. Erst das Verhältnis von Starts zu Betriebsstunden zeigt, ob die WP gut eingestellt ist.
- **Jahresbericht: Jahr wählbar.** Im Dokumente-Dialog kannst du beim Jahresbericht jetzt ein einzelnes Jahr oder den Gesamtzeitraum auswählen.
- **Prognosen-Seite überarbeitet:** Der heutige Tag steht jetzt mit in der 7-Tage-Tabelle, vergangene Tage zeigen ihr Wettersymbol, und beim Genauigkeits-Tracking kannst du den Zeitraum (7/10/30 Tage) wählen. Der „Verbleibend"-Wert rechnet jetzt einheitlich und passend zur gewählten Quelle.
- **Ausreißer-Tage werden markiert statt versteckt.** Ein Tag mit großer Prognose-Abweichung wird im Genauigkeits-Tracking gekennzeichnet (und ist auf Wunsch ausblendbar) — er verschwindet nicht still aus der Statistik, denn gerade solche Tage sind aufschlussreich.

### Gut zu wissen

- **WeasyPrint ist jetzt auch im Home-Assistant-Add-on die Standard-Engine für PDF-Berichte** (bei Neuinstallationen). Bestehende Installationen behalten ihre Einstellung; die alte Engine bleibt als Rückfalloption.
- Kleinere Korrekturen: „Sonstige Erträge & Ausgaben" fließen jetzt in die Netto-Ertrag-Kachel im Cockpit ein; die Eigenverbrauchsquote stimmt in weiteren Auswertungen (inkl. V2H).

---

## v3.37.0 — Jahresbericht-PDF rundum erneuert (Juni 2026)

### Was sich für dich ändert

- **Der PDF-Jahresbericht sieht jetzt aus wie die anderen Berichte** (Anlagendokumentation, Finanzbericht, Infothek) — einheitliches Layout, klar lesbare Diagramme zu PV-Erzeugung, Energiefluss und Autarkie.
- **Der Jahresbericht läuft jetzt auch auf Home Assistant in Proxmox-VMs mit CPU-Typ `kvm64`.** Dort konnte die PDF-Erstellung bisher abstürzen — wegen der alten Diagramm-Bibliothek. Die ist ersetzt; die Diagramme werden jetzt gestochen scharf (vektorbasiert) und ohne diese Abhängigkeit erzeugt.
- **Community-Vergleich: Autarkie bei Speicher-Anlagen stimmt jetzt.** Wenn du einen Batteriespeicher hast, war dein im Community-Vergleich gezeigter Autarkiegrad bisher zu niedrig — der Speicher wurde beim Hochladen nicht mitgerechnet (besonders bei Netzladung). Das ist behoben; deine **Cockpit-Werte waren immer korrekt**. Mit deinem nächsten Monats-Upload korrigieren sich auch die bereits hochgeladenen Werte. Danke an kingcap1.
- **Finanz-Prognose: Eigenverbrauchsquote stimmt bei modernen Datenquellen.** Bei Anlagen, deren Werte je Komponente erfasst werden, konnte die Prognose-Seite („Aussichten") eine zu niedrige Eigenverbrauchsquote zeigen (sie fiel auf einen Standardwert von ~30 % zurück). Jetzt rechnet sie mit denselben Werten wie das Cockpit.
- **Eigenverbrauch und Autarkie zählen V2H jetzt überall mit.** Speist dein E-Auto ins Haus zurück (Vehicle-to-Home), wird diese Energie nun in allen Auswertungen als Eigenverbrauch gewertet — genau wie die Entladung eines Hausspeichers. Vorher war das je nach Ansicht uneinheitlich.

### Gut zu wissen

- **WeasyPrint ist jetzt die Standard-Engine für PDF-Berichte.** Damit nutzen alle vier Berichte dasselbe moderne Layout. Die bisherige PDF-Engine bleibt als Rückfalloption erhalten.

---

## v3.36.2 — Live-Wetter endgültig behoben (Juni 2026)

### Was sich für dich ändert

- **Live-Wetter zeigt jetzt zuverlässig Daten — auch direkt nach dem Update.** Der Fix aus v3.36.1 griff bei manchen Anlagen erst nach bis zu einer Stunde, weil ein veralteter interner Zwischenspeicher-Eintrag aus der Vorversion das Neuladen blockierte. eedc erkennt solche Alt-Einträge jetzt und ruft das Wetter sofort frisch ab. Danke an rapahl.

---

## v3.36.1 — Sonstige Erträge, Sichtbarkeit & Live-Wetter (Juni 2026)

### Was sich für dich ändert

- **Sonstige Erträge fließen jetzt überall in die Finanzen ein — auch wenn sie am Wechselrichter oder PV-Modul gepflegt sind.** Wer z. B. den Einspeise-Ertrag eines zweiten Zählers als „Sonstige Position" an seiner PV-/Wechselrichter-Komponente einträgt, sieht ihn jetzt korrekt im **Netto-Ertrag** der Auswertung „Finanzen" — vorher fehlte er dort. Danke an rilmor.
- **„Inaktiv" bedeutet jetzt wirklich „überall ausgeblendet".** Setzt du eine Komponente auf **inaktiv**, verschwindet sie ab sofort aus **allen** Auswertungen — auch aus der Vergangenheit —, bis du sie wieder aktivierst. Bisher tauchte sie in historischen Auswertungen noch auf. **Deine Daten gehen dabei nicht verloren** (es ist nur ausgeblendet, jederzeit umkehrbar). Zur Einordnung der drei Wege: **inaktiv** = vorübergehend ausblenden (reversibel) · **Stilllegungsdatum** = Komponente ist ab dann ausgemustert · **Löschen** = endgültig weg.
- **E-Auto-Verbrauch (kWh/100 km) ist überall gleich.** E-Auto-Dashboard, Monatsbericht und Komponenten-Auswertung zeigen jetzt denselben Ø-Verbrauch. Liegt ein gemessener Verbrauch vor, wird er genutzt; sonst nähert eedc den Wert ehrlich aus der geladenen Energie an (und sagt das dazu). Das frühere irreführende „0,0 kWh/100 km" ohne Verbrauchssensor entfällt.

### Außerdem in dieser Version

- **Sensor-Zuordnung mit Erklärungen:** Im Zuordnungs-Assistenten steht jetzt unter jedem Feld ein kurzer Hinweis, welcher Wert bzw. Sensortyp dort erwartet wird.
- **Live-Wetter zeigt wieder zuverlässig Daten.** Es konnte vorkommen, dass die Live-Wetteransicht bis zu einer Stunde „Keine Wetterdaten verfügbar" zeigte, obwohl alles korrekt eingerichtet war — ein interner Zwischenspeicher-Fehler. Behoben. Und falls der Wetterdienst mal kurz nicht erreichbar ist, steht jetzt ehrlich „momentan nicht verfügbar — wird automatisch erneut versucht" statt einer falschen Aufforderung, Koordinaten zu hinterlegen. Danke an rapahl.
- **PV-Prognose: kein Festhängen an veralteten Werten mehr.** Nach einer Änderung der Anlagengröße konnte die Jahresprognose auf einem alten Stand „kleben". Ein Wächter erkennt das jetzt; im Zweifel hilft „Prognose neu abrufen" im PVGIS-Abschnitt. Danke an Sabrina.
- **„Monat einfügen" ist freier geworden:** Du kannst einen Monat auch dann nachtragen, wenn er nicht in der Auswahlliste steht.

---

## v3.36.0 — Heimladung sauber an der Wallbox geführt (Juni 2026)

### Was sich für dich ändert

- **Wer eine Wallbox hat, pflegt die Ladestrom-Daten nur noch dort.** Bisher konnte dieselbe zu Hause geladene Energie an zwei Stellen liegen — an der Wallbox *und* am E-Auto. Das führte zu widersprüchlichen Zahlen (z. B. einem PV-Anteil über 100 % oder doppelt gezähltem Ladestrom). Ab sofort ist die Heimladung (gesamt / aus PV / aus Netz) eindeutig an der **Wallbox** zu Hause: Sie misst den Strom am Ladepunkt. Das **E-Auto** trägt nur noch, was wirklich zum Fahrzeug gehört — gefahrene km, Verbrauch, externe Ladung unterwegs und V2H. Im E-Auto-Eingabeformular blendet eedc die Heimladungs-Felder „Heim: PV"/„Heim: Netz" deshalb aus, sobald eine Wallbox vorhanden ist.
- **Ohne Wallbox ändert sich nichts.** Wer per Steckerlader/Schuko lädt und keine Wallbox als Investition angelegt hat, erfasst die Heimladung weiterhin direkt am E-Auto.
- **Deine bestehenden Daten werden automatisch umgezogen.** Beim Update verschiebt eedc vorhandene Heimladungs-Werte einmalig vom E-Auto in den Wallbox-Slot (pro Monat gewinnt der höhere, vollständigere Wert). Fälle, die sich nicht eindeutig zusammenführen lassen, bleiben unverändert stehen und werden im **Daten-Checker** als Pflege-Hinweis angezeigt — dort kannst du in Ruhe entscheiden, welche Quelle stimmt. **Tipp:** Vor dem Update wie immer ein Backup der Daten anlegen.

  > ⚠ **Nachträglich richtiggestellt (September 2026):** „Die Heimladung ist eindeutig an der Wallbox zu Hause, das E-Auto trägt nur noch, was zum Fahrzeug gehört“ gilt nicht mehr. Seit September 2026 ist die Wallbox die **Summe** aller Ladungen an ihr; ein Auto mit eigener Messung („Heim: PV“, „Heim: Netz“ oder „Heim: gesamt“) trägt diese auch neben der Wallbox, und der Rest der Wallbox geht an die Autos ohne eigene Messung. Das Formular bietet die Heim-Felder wieder an jedem E-Auto an. Doppelt gezählt wird dabei nichts.
- **Auswertungen bleiben gleich aussehend.** E-Auto- und Wallbox-Dashboard zeigen die Ladequellen weiter wie gewohnt — die Zahlen stammen nur jetzt aus einer eindeutigen Quelle statt aus zwei konkurrierenden.

### Außerdem in dieser Version

- **Prognosen-Vergleich: der gemessene Ist-Ertrag startet wieder zur richtigen Stunde.** Im „Stundenvergleich heute" (Aussichten → Prognosen) lag die IST-Spalte bei HA-Add-on-Nutzern eine Stunde vor den Prognosen. Das ist behoben — alle Spalten liegen jetzt auf demselben Stundenraster. Tages- und Monatssummen waren nie betroffen; ältere Tage kannst du bei Bedarf über „Mehrere Tage neu aggregieren" nachziehen. Danke an rapahl.
- **Speicher & Co. lassen sich wieder mit Dezimalwerten speichern.** Eine Kapazität wie 5,12 kWh wurde beim Bearbeiten still abgewiesen, „Speichern" tat dann nichts. Jetzt akzeptieren die Zahlenfelder beliebige Werte. Und im Einrichtungs-Assistenten erscheint beim Bezeichnungs-Feld keine kryptische Fehlermeldung mehr. Danke an Sabrina.
- **Finanzen: „Netto-Ertrag" berücksichtigt jetzt auch Sonstige Erträge.** Bisher wurden nur Sonstige Ausgaben abgezogen, Sonstige Erträge aber nicht addiert. Danke an rilmor.
- **Monatsbericht: abgeschlossene Monate zeigen die Einspeisung wieder korrekt.** Bei manchen Cloud-Anbindungen ohne eigene Einspeise-Messung stand fälschlich 0 — die bereits gespeicherten Werte werden nicht mehr überschrieben. Deine Daten waren korrekt, nur die Anzeige. Danke an detlefh68.
- **Live-Energiefluss hebt die Solarleistung bei mehreren PV-Strings hervor.** Danke an kingcap1.

## v3.35.2 — Live-Energiefluss schärfer + kleine Tooltip-Verbesserungen (Juni 2026)

### Was sich für dich ändert

- **Live-Energiefluss-Diagramm zeigt in der Mitte das richtige Haus-Residual.** Im Live-Dashboard stand in der Mitte des Energieflusses bisher die Summe aller Verbraucher — jetzt erscheint dort der tatsächliche Haus-Rest (Gesamtverbrauch abzüglich der separat ausgewiesenen Verbraucher wie Wärmepumpe, Wallbox, E-Auto). Auch der Tooltip überschreibt den „Gesamtverbrauch" nicht mehr. Anlass: #314.
- **E-Auto-Ersparnis: der verwendete Benzinpreis steht jetzt im Tooltip.** Beim Tooltip zur Kraftstoff-Ersparnis siehst du jetzt, welcher durchschnittliche Benzinpreis des Zeitraums der Rechnung zugrunde liegt. Danke an NongJoWo.
- **Daten-Checker erklärt Quellen-Konflikte konkreter.** Wenn zwei Datenquellen denselben Wert befüllen, nennt die Warnung jetzt das betroffene Feld, den Zeitraum und die beteiligten Quellen — statt nur „Konflikt erkannt". Außerdem warnt der Daten-Checker, wenn derselbe HA-Sensor versehentlich Wallbox **und** E-Auto zugeordnet ist. Anlass: Safi105, #314.

## v3.35.1 — Qualitäts-Härtung (Juni 2026)

### Was sich für dich ändert

- **Stabilitäts-Release ohne neue Funktionen.** Diese Version schließt eine Reihe interner Aufräum- und Absicherungsarbeiten ab, die hinter den letzten Aggregator-Verbesserungen noch offen waren. Für die allermeisten Anlagen ändert sich nichts Sichtbares — die Werte bleiben gleich, nur abgesichert gegen seltene Drift-Fälle.
- **Energieprofil-Geräteliste: „Stromnetz" erscheint wieder zuverlässig.** Auf der Energieprofil-Seite konnte die Netz-Zeile in der Geräte-/Diagnoseliste für neuere Tage fehlen (seit der Umstellung auf getrennten Netzbezug/Einspeisung). Sie wird jetzt für alte und neue Tage einheitlich angezeigt. Die Kennzahlen oben (Autarkie, Einspeisung, Netzbezug) waren nie betroffen.
- **MQTT-/Standalone-Betrieb: E-Auto-Doppelzählung in der Stunden-Ansicht behoben.** Die in v3.35.0 für HA-Setups behobene E-Auto-Doppelzählung (Zähler über zwei Felder) greift jetzt auch im MQTT-/Docker-Betrieb. Betrifft nur diese spezielle Doppel-Konfiguration.

## v3.35.0 — E-Auto-Stundenwerte bei doppelt erfasstem Zähler korrigiert (Juni 2026)

### Was sich für dich ändert

- **Stunden-Ansicht: E-Auto-Werte werden nicht mehr doppelt gezählt.** Wenn dein E-Auto-Ladezähler über **zwei** Felder gleichzeitig ankommt (`Ladung` *und* `Verbrauch` — typisch bei evcc-Importen), waren die **stündlichen** Werte deines E-Autos bisher zu hoch: die Stundentabelle und Heatmap zeigten die Lademenge doppelt, und der daraus abgeleitete stündliche Eigenverbrauch lag entsprechend daneben. Die **Tages- und Monatswerte waren nie betroffen** — nur die Stunden-Sicht. Das ist jetzt strukturell behoben (es zählt genau ein Feld). Betroffene Anlagen sehen ihre Stunden-Werte beim nächsten Aggregat-Lauf korrigiert; auch die Reload-Vorschau („Tag neu berechnen") zeigt jetzt direkt den richtigen Wert. Anlass: junky84 (#262).

## v3.34.7 — E-Auto-Monatstabelle + EcoFlow-Import (Juni 2026)

### Was sich für dich ändert

- **E-Auto „Monatsdaten anzeigen": die geladene Energie pro Monat erscheint wieder.** Wer das Laden über eine Wallbox (z. B. mit evcc) erfasst, sah in der E-Auto-Monatstabelle bisher nur die gefahrenen Kilometer — die Ladespalten blieben leer, weil die Lademenge auf der Wallbox liegt. eedc rechnet jetzt für jeden Monat den passenden Anteil aus dem Wallbox-Pool (PV/Netz/gesamt) in die Tabelle, genau wie es die Kacheln schon tun. Danke an junky84 (#262).
- **EcoFlow-Cloud-Import: Monatswerte stimmen wieder.** Beim Import aus dem EcoFlow-Portal wurden Tage an Monats-/Block-Grenzen doppelt gezählt — die Monatssummen lagen spürbar über den Werten der EcoFlow-Webseite. Das ist behoben: jeder Tag zählt jetzt genau einmal. Danke an Dirk.

## v3.34.6 — Einrichtung am Handy und Tablet (Juni 2026)

### Was sich für dich ändert

- **Die Setup-Startseite lässt sich am Handy und Tablet wieder scrollen.** Wer eedc neu einrichtet — oder die Anlage gelöscht hat und von vorne beginnt — kam am Smartphone teils nicht weiter: Die Willkommensseite ließ sich nicht scrollen, sodass der Button „Einrichtung starten" außerhalb des sichtbaren Bereichs lag. Drehen ins Querformat oder die App neu zu installieren half nicht. Das ist behoben — die Seite scrollt jetzt auf allen Bildschirmgrößen. Danke an Sabrina.

## v3.34.5 — MQTT-„Heute"-PV + Setup auf kleinen Bildschirmen (Mai 2026)

### Was sich für dich ändert

- **MQTT-Betrieb: „Heute"-PV aus mehreren Wechselrichtern wird wieder korrekt angezeigt.** Wer eedc im Standalone-/MQTT-Modus mit einem PV-Topic pro Wechselrichter versorgt, sah in der „Heute"-Kachel 0,0 kWh, obwohl die Daten ankamen. eedc summiert die einzelnen Wechselrichter jetzt zur Gesamt-PV — der daraus abgeleitete Eigenverbrauch erscheint damit ebenfalls wieder. (Tages- und Monatswerte waren nie betroffen.)
- **Einrichtungs-Assistent auf kleinen Monitoren.** Auf Netbooks, älteren Laptops und der HA-Companion-Sidebar ist das Layout jetzt kompakter — der Button „Einrichtung starten" passt ohne langes Scrollen. Danke an Stefan (stlorenz).

## v3.34.4 — Anschaffungsdatum gilt jetzt überall (Mai 2026)

### Was sich für dich ändert

- **Wärmepumpen-Kacheln „Kompressor-Starts" und „Betriebsstunden"** zählen jetzt erst ab dem eingestellten Anschaffungsdatum. Vorher summierten sie die gesamte vom Sensor gelieferte Historie — dadurch konnte der „seit Anschaffung"-Wert sogar über dem Lebensdauer-Zählerstand liegen, und ein geändertes Anschaffungs-/Stilllegungsdatum wurde von diesen Kacheln ignoriert. Jetzt folgen sie dem eingestellten Zeitraum.
- **Sonstige Investitionen** (Mini-BHKW, Pelletofen …): die Gesamt-Auswertung (Erzeugung, Verbrauch, Ersparnis, CO₂) berücksichtigt jetzt ebenfalls nur die tatsächliche Laufzeit.
- **HA-Sensor-Export:** die je Investition exportierten Sensoren (E-Auto, Wallbox, Wärmepumpe) rechnen nur noch mit Monaten innerhalb der Laufzeit.

### Mit Dank an

- detLAN für den präzisen Bug-Report und den Gegentest.

## v3.34.3 — Sammelrelease: acht Verbesserungen aus dem Backlog (Mai 2026)

### Was sich für dich ändert

- **Lange Bearbeiten-Dialoge** (z. B. „Monatsdaten bearbeiten") lassen sich wieder vollständig bedienen — der Inhalt scrollt jetzt innerhalb des Fensters, die Speichern-Buttons sind immer erreichbar.
- **Daten-Checker:** Der Hinweis „Daten-Quellen – Konflikte" ist jetzt ehrlich (neutrale Info statt Warnung, kein irreführender „Beheben"-Knopf), und der PV-Doppelerfassungs-Text ist lesbarer.
- **PV-Tagesprognose bei mehreren Dachausrichtungen** (Multi-String / Balkonkraftwerk) bleibt auch bei kurzen Wetterdienst-Aussetzern verlässlich — kollabierte Werte werden nicht mehr als Tagesprognose eingefroren.
- **Fronius Gen24:** Die PV-Erzeugung wird wieder gelesen, auch wenn der bisher genutzte Gesamtzähler auf neuerer Firmware leer bleibt. *(Auf echtem Gen24 noch nicht final gegengeprüft.)*
- **HA-Export:** Die Eigenverbrauchsquote stimmt bei Setups mit Investitions-Monatsdaten wieder (vorher z. B. 2 % statt ~40 %).
- **„Ersparnis vs. Benziner"** zeigt im Cockpit denselben Wert wie Monatsberichte und E-Auto-Dashboard — der echte monatliche Kraftstoffpreis wird verwendet.
- **Wärmepumpen-Kacheln** (Kompressor-Starts / Betriebsstunden) zeigen den seit Anschaffung erfassten Wert; der volle Lebensdauer-Zählerstand steht im Tooltip.

### Mit Dank an

- Dirk, Radiocarbonat, Rainer (rapahl), Safi105, NongJoWo und detLAN für die Bug-Reports, Re-Tests und Vorschläge.

## v3.34.2 — Vollbackfill vervollständigt nachgefüllte Tage (Mai 2026)

### Was sich für dich ändert

- **Der Vollbackfill (Werkbank → „Vollbackfill" / „Tag(e) neu aggregieren") läuft jetzt über denselben Weg wie die tägliche Auswertung.** Für Tage, die per Vollbackfill aus den Home-Assistant-Langzeitstatistiken nachgefüllt werden, fehlten bisher die **Leistungsspitzen** (Peak PV / Netzbezug / Einspeisung) und die **Strompreis- bzw. Börsenpreis-Felder**. Diese werden jetzt automatisch mitgefüllt — der nachgefüllte Tag sieht damit genauso vollständig aus wie ein normal vom Scheduler ausgewerteter Tag.
- **Bestehende Werte bleiben unverändert.** Die Verbesserung greift nur, wenn du einen Tag selbst neu aggregierst oder neu nachfüllst. Schon vorhandene Tage werden nicht angefasst (der Vollbackfill ist weiterhin rein additiv).
- **Hintergrund (technisch, ohne Handlungsbedarf):** der bisher eigenständige Nachfüll-Pfad war eine Code-Kopie der täglichen Auswertung und lief ihr über die Zeit strukturell hinterher — eine wiederkehrende Quelle für kleine Abweichungen zwischen Tages- und Stundenwerten. Beide Pfade sind jetzt zu einem zusammengeführt.

### Was wir für v3.35.0 ankündigen

- Phase C des v3.34-Refactors: strukturelle Korrektur der Stunden-Auswertung bei E-Auto-Sensoren mit mehreren Mess-Feldern (analog zur in v3.33.0 sanierten Tages-Symmetrie). Eigener Sichtungs- und Tester-Zyklus.

---

## v3.34.1 — Wert für „heute" in der Komponenten-Aufschlüsselung wieder sichtbar (Mai 2026)

### Was sich für dich ändert

- **Komponenten-Tageswerte für den laufenden Tag werden im HA-Add-on wieder gefüllt** (Befund #620 MartyBr aus dem simon42-Forum). Bisher zeigten Cockpit und Komponenten-Hub für „heute" in der Komponenten-Aufschlüsselung (PV / Wärmepumpe / Wallbox / E-Auto / Batterie) Lücken, und der Daten-Checker meldete viele Drift-Warnings pro Tag. Ursache war eine strukturelle Lücke im Aggregator, die mehrere unabhängige Schutzmaßnahmen zusammen verursacht haben. Chirurgisch geheilt, ohne eine dieser Schutzmaßnahmen abzuschalten. Anwender mit dem Befund müssen nichts tun — neu aggregierte Tage füllen sich automatisch beim nächsten Scheduler-Lauf.

### Was wir für v3.34.2 ankündigen

- Phase B des v3.34-Refactors (Konsolidierung des Vollbackfill-Pfads, vorher für v3.34.1 vorgesehen) wandert durch diesen Hotfix auf v3.34.2 — die Inhalts-Beschreibung aus dem v3.34.0-Eintrag bleibt unverändert.

### Mit Dank an

- MartyBr für den klaren Bug-Report mit Screenshot.

---

## v3.34.0 — Drift-Erkennung scharf gestellt (Mai 2026, Vorarbeit)

### Was sich für dich ändert

- **Funktional nichts** — diese Version ist die erste Etappe des in v3.33.0 angekündigten Refactors von Energieprofil und Reparatur-Werkbank. Sie schärft hinter den Kulissen die Drift-Erkennung auf den Tageswerten, damit künftige Aggregat-Fehler durch automatische Tests auffallen, nicht durch Anwenderberichte. Bestehende Werte und Anzeigen ändern sich nicht.

### Was wir für die nächsten Etappen ankündigen

- **v3.34.1** — Konsolidierung des Vollbackfill-Pfads. Der Vollbackfill und der tägliche Aggregat-Lauf laufen heute auf zwei eigenständigen Code-Pfaden; sie werden auf einen gemeinsamen Pfad zusammengeführt. Stille Verbesserung als Nebeneffekt: für Tage, die du per Vollbackfill geschrieben hast, fehlen heute Peak-Werte, Strompreis-Stunden und Börsenpreis-Felder — diese werden bei erneuter Aggregation (Werkbank → „Tag(e) neu aggregieren" oder „Vollbackfill") nun automatisch befüllt. Bestehende Werte bleiben unverändert, bis du selbst re-aggregierst.
- **v3.35.0** — Analoge strukturelle Auflösung für die Stunden-Aggregation (entspricht der in v3.33.0 für die Tages-Aggregation geleisteten Arbeit). Wenn dein E-Auto-Sensor mehrere Mess-Felder hat (`verbrauch_kwh` + `ladung_kwh`), waren Hourly-Werte bisher latent doppelt gezählt — das wird in v3.35 strukturell behoben. Vorab läuft ein Daten-Checker-Scan über Tester-Anlagen, ob das Muster überhaupt vorkommt; falls ja, gibt es eine 1-Tag-Vorlauf-Notification statt einer stillen Korrektur.

### Mit Dank an

- Alle, die die letzten Patch-Wellen geduldig begleitet haben — die jetzt eingebauten Drift-Tests sind das direkte Resultat aus den Lehren von #190, #290 und der Aggregator-Drift-Serie der letzten Wochen.

---

## v3.33.0 — Tageswerte-Korrektur + Reparatur-Werkbank wirksam (Mai 2026)

### Was sich für dich ändert — automatische Korrektur deiner Tageswerte

- **Die in v3.32.4 angekündigte Reaggregation läuft beim ersten Start automatisch**: alle Tageszusammenfassungen ab dem 16.5.2026 werden für jede Anlage mit Sensor-Mapping neu berechnet. Du brauchst nichts zu klicken. Im Activity-Log siehst du, wenn der Lauf startet und wenn er fertig ist. Für die Mehrzahl der Anwender dauert das wenige Sekunden bis Minuten, abhängig von der Anzahl betroffener Tage.
- **Konkret betroffen sind die Spalten in der „Tage"-Tabelle (Daten → Energieprofil)** und die Komponenten-Aufschlüsselung pro Monat (Auswertungen → Energieprofil) — dort werden die Werte für Wärmepumpe, Speicher, Wallbox, E-Auto und Sonstiges für die genannten Tage kleiner und realistischer, wenn du eine der in v3.32.4 beschriebenen Mapping-Konstellationen hast. Cockpit-Übersicht, Live-Dashboard, ROI/Wirtschaftlichkeits-Berechnungen und der Monatsabschluss ändern sich nicht — sie lesen aus einer anderen Datenquelle.

### Was sich für dich ändert — Reparatur-Werkbank

- **„Tag neu aggregieren" wirkt jetzt wieder auf die Komponenten-Werte**: In v3.32.4 war der Knopf als Übergangsschutz so eingestellt, dass er die Komponenten-Tageswerte unverändert lässt (weil der damalige Aggregator falsche Werte geliefert hätte). Mit der strukturellen Korrektur in v3.33.0 läuft der Knopf wieder durch und korrigiert die Werte — er erfüllt also wieder seinen eigentlichen Zweck.
- **Wenn du den Knopf in den letzten Tagen erfolglos getestet hast**: nach dem Update wird derselbe Klick die Werte tatsächlich aktualisieren. Das wirkt wie „die Zahlen springen wieder" — es ist die nachgeholte Korrektur, kein neuer Bug.

### Was wir für v3.34 ankündigen

- **Strukturelle Vereinfachung von Energieprofil und Reparatur-Werkbank**: Beide Bereiche sind über mehrere Releases organisch gewachsen, mit mehreren parallelen Datenpfaden, Übergangs-Patches und Sonderfällen für Einzel-Anwendungsfälle. Das hat in den letzten Wochen zu der Häufung von Korrekturen geführt, die du gesehen hast. Für v3.34 planen wir einen konsolidierten Aufbau: ein zentraler Datenpfad mit klar getrennten Quellen-Adaptern, die Per-Typ-Logik im zentralen Berechnungs-Layer, weniger Sonderfälle. Ziel ist weniger Wartungsaufwand für uns und eine vorhersagbarere Auswertungs-Sicht für dich.
- **Während der Konzept- und Audit-Phase** sammeln wir neue Beobachtungen und Beiträge zu diesen Bereichen und adressieren sie im Zuge des Refactors, statt sie einzeln zu patchen. Der Cockpit-, Monatsabschluss- und Cloud-Import-Bereich ist davon nicht betroffen — Bug-Reports dort werden wie gewohnt zeitnah behandelt.
- **Für das aktuelle v3.33.0 bleibt die Reparatur-Werkbank in der UI verfügbar.**

### Mit Dank an

- Alle geduldigen Testerinnen und Tester, die die letzten Patch-Wellen begleitet haben.

---

## v3.32.4 — Reaggregations-Hardening + Datenbank-Locks behoben (Mai 2026)

### Was sich für dich ändert — Stabilität & Datenqualität

- **Datenbank-Locks beim Cloud-Re-Import behoben**: Beim großflächigen Re-Import vergangener Monate (z. B. Victron VRM) konnte das Speichern eines Monatsabschlusses parallel mit `database is locked` scheitern, weil der Hintergrund-Aggregator eine sehr lange Schreibtransaktion offen hielt. eedc committet jetzt pro Tag bzw. pro Anlage — das Lock-Fenster ist immer nur ~15-20 Sekunden offen, der Monatsabschluss kommt sauber dazwischen. Falls es trotz allem mal eng wird: statt eines SQL-Dumps siehst du eine kurze freundliche Meldung „Datenbank gerade belegt, bitte in 10-20 Sekunden erneut speichern". Mit Dank an kingcap1 für das saubere Log.
- **„Tag neu aggregieren" verschlimmbessert keine Tage mehr**: Wenn HA-LTS für den gewählten Tag keine Daten mehr hat (z. B. weil HA-Recorder Lücken hat) und auch keine guten Snapshots in der eedc-DB stehen, schrieb der Reparatur-Knopf bisher trotzdem eine neue Tageszusammenfassung mit häufig falschen, selbst-geheilten Werten. Jetzt bleiben die alten Werte unverändert, wenn keine frischen Daten gefunden werden. Plus: die Diagnose-Meldung „X von 24 Stunden mit Messdaten" stimmt jetzt wieder — bisher zeigte sie wegen eines verlorenen Response-Feldes immer „0/24", auch bei erfolgreichen Reaggregationen.
- **Wärmepumpe-Spalte im „Tage"-Tab driftet nicht mehr gegen den „TD"-Tab**: Für den laufenden Tag rechnete eedc die Tageswerte aus dem kumulativen Zähler hoch, wobei der Snapshot zur Tagesgrenze (= Mitternacht morgen) noch in der Zukunft lag — das Self-Healing zog dann einen unpassenden Ersatzwert. Im Ergebnis konnte die Wärmepumpe-Tagessumme im „Tage"-Tab um ein Vielfaches abweichen vom „TD"-Tab. eedc nutzt für heute jetzt dieselbe Stunden-Integration wie alle anderen Heute-Sichten — beide Tabs zeigen denselben Wert. Mit Dank an detLAN für die Drift-Reproduktion.

### Was sich für dich ändert — Bedienung

- **Wärmepumpe-Dashboard: KPI-Kacheln mit „(Lebensdauer)"-Suffix**: Die Karten „Kompressor-Starts" und „Betriebsstunden" zeigen die kumulativen Werte aus deinem Hersteller-Sensor (Lebensdauer-Counter), nicht ein Monatsaggregat. Der Bezug stand bisher nur im Tooltip — jetzt steht „(Lebensdauer)" auch im Kachel-Titel.
- **Tage-Tabelle: Einheiten im Spalten-Header**: Die Spalten im „Tage"-Tab unter Daten → Energieprofil tragen jetzt sichtbar die Einheit hinter dem Label („kWh", „kW", „Starts" usw.) — konsistent zum „TD"-Tab.

### Achtung — angekündigter Folge-Fix mit v3.33.0

Im Zuge der detLAN-Diagnose ist eine **strukturelle Drift in den Tageswerten** aufgedeckt worden, die alle HA-Add-on-Anwender mit Multi-Sensor-Mappings seit Mitte Mai betrifft:

- Wenn deine **Wärmepumpe** zusätzlich zum Strom-Sensor auch thermische Sensoren (`heizenergie_kwh`, `warmwasser_kwh`) gemappt hat, summiert eedc seit v3.31.0 alle drei unter der Wärmepumpe-Spalte — statt korrekt nur den Strom. Faktor ~5-10×.
- Wenn dein **Speicher** für Arbitrage einen `ladung_netz_kwh`-Sensor gemappt hat, wird er doppelt zur Gesamtladung gezählt.
- Wenn deine **Wallbox** oder dein **E-Auto** zusätzlich zum Gesamt-Ladezähler PV-/Netz-Split-Sensoren gemappt haben, werden diese Teilmengen nochmal addiert. Drift bis ca. +50-100 %.
- Wenn eine **„Sonstige Position"** sowohl als Erzeuger als auch als Verbraucher gemappt ist, kann die Anzeige kippen.

Sichtbar wird das vor allem in der „Tage"-Tabelle (Daten → Energieprofil) und der per-Monat-Komponenten-Aufschlüsselung (Auswertungen → Energieprofil). Cockpit-Übersicht, Live-Dashboard und ROI/Wirtschaftlichkeits-Berechnungen sind **nicht** betroffen — sie nutzen andere Datenquellen.

v3.32.4 entschärft die zwei akut sichtbaren Folgen (heute-Drift, Reaggregations-Verschlimmbesserung) als Übergangsschutz. **Die vollständige strukturelle Bereinigung kommt mit v3.33.0** und beinhaltet auch eine einmalige automatische Reaggregation aller betroffenen Tage seit dem 16.5. — du brauchst danach nichts manuell anzuwerfen, und eine HA-Notification informiert dich über den Lauf.

---

## v3.32.3 — Doku-Nachreichung zu v3.32.2 (Mai 2026)

Bei v3.32.2 wurde diese Seite versehentlich noch mit dem v3.32.1-Stand ausgeliefert — die Inhalte zu Sungrow, EcoFlow, Victron, WP-Betriebsstunden und IA-Konzept (siehe nächster Block unten) sind jetzt auch in der In-App-Hilfe sichtbar. Keine funktionalen Änderungen.

---

## v3.32.2 — Cloud-Import-Hardening + WP-Betriebsstunden + IA-Konzept (Mai 2026)

### Was sich für dich ändert — Cloud-Import

- **Sungrow iSolarCloud lädt wieder**: Sungrow hat den API-Schlüssel rotiert, dadurch lehnte der Cloud-Import mit „Illegal c-access-key" ab. Schlüssel ist aktualisiert — der Import läuft wieder durch. Zusätzlich gibt es ein neues optionales Feld „App-Key" in der Setup-Maske: falls Sungrow den Schlüssel künftig wieder rotiert, kannst du einen aktuellen Wert (z. B. aus dem GoSungrow-Projekt) selbst eintragen, ohne auf das nächste eedc-Release zu warten. Mit Dank an detlefh68 für die saubere Fehlermeldung.
- **EcoFlow PowerOcean / PowerStream liefert wieder Werte**: Der Import blieb leer, weil EcoFlow andere `indexName`s in der Cloud-API verwendet, als eedc bisher kannte. Die Diagnose-Logs aus v3.32.0 haben die tatsächlichen Namen offengelegt — das Mapping ist jetzt vollständig. Mit Dank an Dirk für die Logs.
- **Victron VRM ist freigegeben**: Nach erfolgreicher Verifizierung gegen ein echtes Konto fällt der „nicht getestet"-Banner weg. Der Provider ist damit vollständig produktiv. Mit Dank an kingcap1.

### Was sich für dich ändert — Wärmepumpe

- **Neue Auswertung: Betriebsstunden + Ø Laufzeit pro Start** (#238): Wenn deine Wärmepumpe einen Betriebsstunden-Zähler liefert, kannst du ihn jetzt in der Sensor-Zuordnung eintragen (`total_increasing`, in Stunden). Daraus berechnet eedc die Tages-Betriebsstunden, die durchschnittliche Laufzeit pro Start und kombiniert das mit dem schon vorhandenen Kompressor-Starts-Zähler. Aussagekräftiger als Starts allein — 10 Starts bei 23 h Laufzeit zeigen etwas anderes an als 10 Starts bei 4 h. Neue KPI-Kacheln im Monatsbericht und im WP-Dashboard. Mit Dank an detLAN.

### Was sich für dich ändert — Daten-Qualität

- **Daten-Checker erkennt evcc-Pool-Mismatch**: Wenn du Wallbox oder E-Auto hinzufügst, nachdem der zentrale evcc-Pool-Sensor schon eingerichtet ist, kann der Pool nicht-aktualisiert sein und Werte unvollständig liefern. Der Daten-Checker meldet das jetzt mit einem Hinweis und Link zur Reparatur. Kein Auto-Heal — der Fix bleibt bewusst beim Anwender, damit nichts überschrieben wird.

### Was sich für dich ändert — Erlös bei negativen Börsenpreisen (§51 EEG)

- **Abzug konsistent in mehr Sichten** (Phase 2): Nach Aussichten und Monatsabschluss in v3.31.x wird der §51-Abzug bei negativen Börsenpreisen jetzt auch in Cockpit-Übersicht, ROI-Dashboard, PDF-Jahresbericht, HA-Sensor-Export und in den Auswertungen-Tabs „Energie" und „Finanzen" durchgängig angewendet. Falls du Direktvermarktung mit Negativpreis-Klausel hast: alle Kennzahlen rechnen jetzt mit demselben Erlös-Wert.

### Was sich für dich ändert — Bedienung

- **Investitionen löschen: Hinweis wenn der Button blockiert ist** (#288): Im Lösch-Dialog ist der „Endgültig löschen"-Button bewusst gesperrt, bis du entweder ein Backup erstellt oder „Ohne Backup fortfahren" geklickt hast. Bisher war das nicht erkennbar — der Cursor zeigte nur „verboten", der Grund blieb verborgen. Jetzt steht links neben den Buttons „Bitte oben eine Backup-Option wählen" und ein Tooltip am Button erklärt es zusätzlich. Mit Dank an NongJoWo für die Meldung.

### Konzept zur Diskussion — neue Menüstruktur für v4.0.0

- **eedc bekommt mit der nächsten großen Version eine grundlegend neue Menüstruktur und ein modernes Designsystem.** Drei klare Achsen statt der heutigen Vermischung: Cockpit (Zeit — Live, Heute, Monatsbericht, Jahr, Aussicht), Komponenten (eine eigene Seite pro Speicher / Wärmepumpe / E-Auto / …), Auswertungen (Finanzen, CO₂, ROI, Tabelle, Prognose-vs-IST). Plus Hell/Dunkel-Mode und ein eigenes Mobile-Konzept für die HA-Companion-App.
- **Die Konzept-Dokumente sind öffentlich** — [Menüstruktur](https://github.com/supernova1963/eedc-homeassistant/blob/main/docs/KONZEPT-IA-V4.md), [Designsystem](https://github.com/supernova1963/eedc-homeassistant/blob/main/docs/KONZEPT-STYLE-GUIDE.md), und Feedback ist ausdrücklich willkommen, **bevor** die Umsetzung startet. Zentrale Anlaufstelle: [Issue #243](https://github.com/supernova1963/eedc-homeassistant/issues/243). Bekanntmachungen laufen parallel in den Foren ([simon42](https://community.simon42.com/t/eedc-energie-effizienz-data-center/77723/618), [community-smarthome.com](https://community-smarthome.com/t/eedc-energie-effizienz-data-center/10057/72)).

---

## v3.32.1 — Wirtschaftlichkeit bei mehreren Geräten + Tester-Fixes (Mai 2026)

### Was sich für dich ändert — Wirtschaftlichkeits-Berechnungen

- **Bei mehreren E-Autos oder Wärmepumpen jetzt mit jedem Gerät korrekt gerechnet**: Auf Anlagen mit zwei E-Autos (z. B. Klein-EV + SUV-EV) oder zwei Wärmepumpen (z. B. Gas-Ersatz + Öl-Ersatz) hat eedc bisher die gepflegten Parameter (Vergleichsverbrauch, Vergleichspreis, Wirkungsgrad, Energieträger) des **zuletzt eingetragenen** Geräts auf alle anderen angewendet. Aussichten, ROI-Dashboard, PDF-Jahresbericht und HA-Sensor-Export sind durchgängig auf eine geräte-spezifische Rechnung umgestellt. Bei Anlagen mit nur einem E-Auto bzw. einer WP ändert sich nichts.
- **ROI-Dashboard schlägt den aktuellen Marktpreis vor**: Der Benzinpreis-Regler im ROI-Dashboard startete bisher fest bei 1,85 €/L und überschrieb damit den per-E-Auto gepflegten Wert. Jetzt: leer = pro E-Auto wird der gepflegte Wert bzw. der aktuelle Marktpreis aus den Monatsdaten verwendet; der Regler ist nur noch ein Override für Wenn-dann-Spiele.
- **E-Auto-Dashboard nutzt monatliche Benzinpreise** (#260): Die „Ersparnis vs. Benziner"-Zahl im E-Auto-Dashboard zog bisher den festen 1,65 €/L heran und wich dadurch von der Cockpit-Übersicht ab (die längst mit den monatlichen Werten aus dem EU-Oil-Bulletin rechnet). Die beiden Sichten zeigen jetzt denselben Wert. Mit Dank an NongJoWo für die Meldung.

### Was sich für dich ändert — Monatsabschluss

- **Sonstige Positionen lassen sich auch über die Monatsdaten-Tabelle löschen** (#286): Der Fix in v3.32.0 hat nur den Monatsabschluss-Wizard erreicht — wenn du die Einträge stattdessen über die Monatsdaten-Tabelle bearbeitet hast, kamen sie nach dem Speichern wieder. Behoben — Lösch-Signale gehen in beiden Wegen sauber durch. Mit Dank an rcmcronny für die Hartnäckigkeit.
- **0-€-Positionen werden gespeichert** (#286): Im Monatsabschluss verwarf eedc bisher Positionen mit Betrag 0 € stillschweigend — Workaround war „0,01 €". Jetzt zählt nur noch die Bezeichnung; 0 € und auch negative Beträge (für Korrekturen) gehen sauber durch. Mit Dank an Robert (rilmor-mhrs) für die Meldung.
- **Wizard: kein doppeltes „Sonstiges" mehr**: Bei einer Sonstiges-Investition (z. B. „SmartGrid"-Heizstab) tauchte „Sonstiges" zweimal in der Schritt-Leiste auf — einmal als Investitionstyp, einmal als Sammel-Schritt für Sonderkosten und Notizen. Der hintere Schritt heißt jetzt „Allgemein"; bei genau einer Sonstiges-Investition wird deren Bezeichnung als Titel verwendet. Mit Dank an Rainer für den Hinweis.

### Was sich für dich ändert — PDF-Jahresbericht & Auswertung

- **Anschaffungs- und Stilllegungsdaten konsequent berücksichtigt**: Wer historische Energiedaten per Custom-Import vor das eedc-Anschaffungsdatum eingespielt hat, sah im PDF-Jahresbericht Pre-Anschaffungs-Phantomwerte (PV-Erzeugung, Speicher-Ladung, WP-Wärme, E-Mobilitäts-Aggregate). Das PDF rechnet jetzt — wie alle anderen Auswertungs-Sichten seit v3.29 — nur mit Daten aus der tatsächlichen Lebenszeit der Investition.

### Was sich für dich ändert — Cloud-Import

- **Victron VRM gegen die echte API**: Der Victron-VRM-Provider in v3.32.0 war ein erster Wurf — er ist jetzt gegen die offizielle VRM-API v2 mit korrekter Endpoint-Discovery und passender Datenfeld-Zuordnung neu gebaut. Erstes echtes Feedback ist willkommen. Mit Dank an kingcap1 und FrodoVDR.
- **EcoFlow-Import: Diagnose-Log**: Wenn der EcoFlow-Cloud-Import keine Daten findet, schreibt eedc jetzt die tatsächlichen Feldnamen aus der API-Antwort ins Log — das macht die Zuordnung künftiger PowerOcean/PowerStream-Modelle einfacher. Mit Dank an Dirk.

---

## v3.32.0 — Victron-VRM-Cloud-Import + Fehlerbehebungen (Mai 2026)

### Was sich für dich ändert — Cloud-Import

- **Neu: Victron VRM Cloud-Import** (#255): eedc kann historische Energiedaten jetzt auch direkt aus dem Victron VRM Portal holen — praktisch, um Daten aus der Zeit vor der HA-Anbindung nachzutragen. Du brauchst nur einen Access-Token (im VRM-Portal unter Preferences → Integrations erstellt) und deine Installation-ID; kein Passwort, kein Admin-Recht. Der Live-Betrieb über Home Assistant bleibt davon unberührt. Hinweis: der neue Provider ist noch nicht final mit echten Konten getestet — Rückmeldungen sind willkommen. Mit Dank an kingcap1 und FrodoVDR für die Anregung.

### Was sich für dich ändert — Cockpit & Speicher

- **ROI-Dashboard öffnet wieder** (#285): das ROI-Dashboard zeigte „Ein Fehler ist aufgetreten" — derselbe Fehlertyp wie zuvor bei der Speicher-Rubrik. Behoben und mit automatischen Tests abgesichert. Mit Dank an Klausnn für die Meldung.
- **Speicher-Effizienz realistischer dargestellt**: die Effizienz-Anzeige im Speicher-Dashboard konnte für einzelne Monate über 100 % springen. Sie zeigt jetzt einen gleitenden 12-Monats-Wert, der diesen Monatsgrenzen-Effekt herausrechnet. Mit Dank an Rainer für die Meldung.

### Was sich für dich ändert — Daten-Checker

- **Kein Fehlalarm mehr bei der Netzladung**: der Daten-Checker meldete „Netzladung übersteigt Gesamtladung", obwohl es nur eine harmlose Differenz an der Monatsgrenze war (z. B. Akku-Nachtladung über Mitternacht). Die Prüfung läuft jetzt über die gesamte Historie — echte Erfassungsfehler werden weiterhin erkannt. Mit Dank an Rainer für die Meldung.

### Was sich für dich ändert — Monatsabschluss & weitere Korrekturen

- **Sonstige Positionen wieder löschbar** (#286): im Monatsabschluss ließen sich sonstige Kostenpositionen nicht mehr entfernen — behoben. Mit Dank an rcmcronny für die Meldung.
- **Nächtlicher Hintergrund-Job repariert** (#286): ein Job brach nachts mit einem Fehler ab — behoben.
- **EcoFlow-Import: längere Zeiträume**: der Cloud-Import aus dem EcoFlow-Konto brach bei bestimmten Zeiträumen ab. eedc fragt die Daten jetzt in kleineren Blöcken ab; historische Daten beliebigen Alters lassen sich importieren. Mit Dank an Dirk für die Meldung.

---

## v3.31.8 — Speicher-Rubrik repariert, EcoFlow-Import, WP-Saisonvergleich (Mai 2026)

### Was sich für dich ändert — Cockpit

- **Speicher-Rubrik öffnet wieder**: Die Rubrik „Speicher" im Cockpit zeigte seit v3.31.7 „Ein Fehler ist aufgetreten" und ließ sich nicht mehr öffnen. Der Fehler ist behoben — und ein neuer automatischer Test sorgt dafür, dass er nicht zurückkommt. Mit Dank an Rainer für die Meldung.

### Was sich für dich ändert — Wärmepumpe

- **Saisonvergleich genauer und übersichtlicher**: Bei getrennter Strommessung von Heizung und Warmwasser rechnet der Saisonvergleich jetzt nur noch die Heizung — Warmwasser läuft ganzjährig und gehört nicht in einen Heizperioden-Vergleich. Eine neue Fußzeile nennt das Saisonfenster und die Anzahl der berücksichtigten Monate. Dazu: die störenden vertikalen Hilfslinien sind entfernt, die Summen über den Balken sind größer und in hell wie dunkel gut lesbar. Mit Dank an Rainer für das ausführliche Feedback.

### Was sich für dich ändert — Cloud-Import

- **EcoFlow PowerOcean: Cloud-Import repariert**: Der Datenimport aus dem EcoFlow-Konto scheiterte mit einem Signaturfehler. Die Ursache ist behoben, der Cloud-Import funktioniert wieder. Mit Dank an Dirk für die Meldung.

---

## v3.31.7 — Bündel-Release: Prognose-Korrektur, klare Community-Fehlermeldungen, Backup-Abfrage (Mai 2026)

### Was sich für dich ändert — Prognose

- **Prognose-Korrektur überprüft und nachgezogen**: Der eedc-Korrekturfaktor (Lernfaktor) und die wetterabhängige Korrektur wurden im Code überprüft, analysiert und aktualisiert; zusätzliche automatische Tests sichern die Berechnung jetzt ab. Die eedc-Prognose-Werte sind dadurch zuverlässiger.

### Was sich für dich ändert — Community & Teilen

- **Klare Fehlermeldung statt nur „Fehler 422"** (#282): Schlägt das Teilen der Anlagendaten mit dem Community-Server fehl, zeigt eedc jetzt die konkrete Ursache an — welches Feld beanstandet wurde und warum — statt einer generischen Fehlernummer. Mit Dank an SlapJackNpNp für die Meldung.

### Was sich für dich ändert — Bedienung

- **Backup-Hinweis vor dem Löschen** (#283): Vor dem Löschen einer Anlage oder Komponente erscheint jetzt eine Sicherheitsabfrage mit Erinnerung an ein Backup. Schlägt das Löschen fehl, wird der Grund direkt im Dialog angezeigt. Mit Dank an stlorenz für den Beitrag.

### Was sich für dich ändert — Auswertung & Speicher

- **Speicher-Wirtschaftlichkeit: neue Kennzahlen sichtbar** (#264): Die in v3.31.6 angekündigten Cockpit-Kacheln zur Speicher-Netzladung — dynamischer Ladepreis und SoC-korrigierter Wirkungsgrad — sind jetzt im Speicher-Dashboard sichtbar.
- **Speicher-Monatsabschluss: Label „Ladung" eindeutiger** (#281): Bei Speichern, die auch aus dem Netz laden, war die Beschriftung „Ladung" missverständlich — sie unterscheidet jetzt klar zwischen PV- und Netzladung.

### Was sich für dich ändert — Daten-Checker

- **Kleinere Korrekturen**: Ein „Beheben"-Link, der ins Leere führte, ist repariert. Ein Fehlalarm für Tage, die noch in der Zukunft liegen, entfällt.

---

## v3.31.6 — Bündel-Release: E-Mobilitäts-Zahlen konsistent, Saison-Vergleich, Daten-Checker (Mai 2026)

### Was sich für dich ändert — E-Mobilität

> Wenn dir bei Wallbox, E-Auto und Auswertungen unterschiedliche Lade-Zahlen aufgefallen sind: hier ist die Erklärung.

- **Wallbox, E-Auto, Komponenten und Cockpit-Übersicht zeigen jetzt durchgängig dieselben Lade-Zahlen** (#262): Bisher konnte dieselbe Ladung in vier Menüs vier verschiedene Werte ergeben — beim evcc-Import war der Netz-Anteil im Wallbox-Dashboard und in *Auswertungen → Komponenten* zu hoch, in Extremfällen ergab sich ein PV-Anteil über 100 % (Komponenten zeigte z. B. 48 % PV + 85 % Netz). Ursache: die Sichten führten PV-, Netz- und Gesamt-Ladung getrennt zusammen, sodass die Anteile aus verschiedenen Quellen stammen konnten. Jetzt führen alle Sichten die Lade-Daten geschlossen aus einer Quelle zusammen — PV + Netz ergeben immer die Gesamtladung, und das *Cockpit → E-Auto* (das schon vorher stimmte) ist der gemeinsame Bezugswert. Mit Dank an junky84 für den genauen Re-Test mit Screenshots.

### Was sich für dich ändert — Auswertung & Cockpit

- **Wärmepumpe: Saison-Vergleich im Monatsvergleich** (#195): Im WP-Cockpit kannst du den Monatsvergleich jetzt auf Saison-Fenster umstellen — Winter (Nov–Feb), Heizperiode (Okt–Apr) oder Sommer (Jun–Aug) — statt nur einzelner Monate. So lassen sich Heizsaisons über mehrere Jahre direkt vergleichen.
- **Vergleichsjahr als Absolutwert in der Auswertungs-Tabelle** (#195): Die Auswertungs-Tabelle zeigt das Vergleichsjahr jetzt zusätzlich als absoluten kWh-/€-Wert, nicht nur als Differenz zum aktuellen Jahr.
- **Energieprofil-Tagestabelle: Komponenten-Spalten**: Die Tages-Tabelle im Energieprofil hat zusätzliche Spalten für die einzelnen Komponenten (Speicher, Wärmepumpe, E-Mobilität …).
- **Label-Korrektur IST/SOLL**: Kleine Korrektur einer Spalten-Beschriftung, die SOLL und IST vertauscht hatte (rapahl-Hinweis).

### Was sich für dich ändert — Daten-Checker

- **Stillgelegte Investition wird nicht mehr als „Sensor fehlt in HA-Statistik" gemeldet** (#613): Der LTS-Check mahnte den kWh-Sensor einer stillgelegten Investition weiter an, obwohl sie ein Stilllegungs-Datum hat. Der Stilllegungs-Sweep aus v3.31.5 (#608) hatte diesen einen Prüf-Pfad übersehen. Behoben. Mit Dank an MartyBr für die Forum-Meldung.

### Unter der Haube — für Mitwirkende

- **Speicher-Wirtschaftlichkeit — Etappe C-Backend** (#264, stlorenz): Die Berechnung der Speicher-Netzladung nutzt jetzt den dynamischen Ladepreis aus den Stundenwerten (TEP) und einen SoC-korrigierten Wirkungsgrad statt eines Parameter-Durchschnitts. Die zugehörigen Cockpit-Kacheln folgen in einem Nachgang-Release.
- **PVGIS-Systemverluste zentralisiert**: Die Systemverluste-Konstante (14 %) und ihre Auflösung aus dem anlagenspezifischen PVGIS-Setup waren über mehrere Dateien dupliziert — jetzt ein zentraler Helper. Rein intern, keine Verhaltensänderung.

---

## v3.31.5 — Bündel-Release: BKW-Doppelzählung weg, Prognosen-Tab erweitert, Daten-Checker präziser (Mai 2026)

### Was sich für dich ändert — PV-Werte und IST

> Schwerpunkt der Tester-Feedback-Runde von Rainer und Steffen2 — wenn deine Anzeige bisher höher war als erwartet, sind hier die Erklärungen.

- **PV-IST-Wert beim Balkonkraftwerk wird nicht mehr doppelt gezählt**: Wer ein Balkonkraftwerk neben „normalen" PV-Modulen in eedc als eigene Investition geführt hat, sah in den Tages-, Wochen- und Monats-Auswertungen einen IST-Wert, der die BKW-Erzeugung doppelt enthielt — einmal über die Zähler-Tagesgesamtwerte und ein zweites Mal über die Live-Tagesverlauf-Daten. Die Differenz war je nach BKW-Größe spürbar (bei einem typischen 600-800-Watt-BKW etwa 1-2 kWh pro Tag, kumuliert deutlich). Mit diesem Release stimmen die IST-Werte wieder. **Bestehende Tage werden nicht automatisch neu gerechnet** — wenn du Wert auf saubere historische Werte legst, repariere die betroffenen Tage über *Einstellungen → Daten → Energieprofil → Reparatur-Werkbank → Mehrere Tage neu berechnen*. Künftige Tage sind automatisch korrekt. Mit Dank an Rainer (rapahl) für die genaue Diagnose.
- **PV-Über-Erfassung wird im Daten-Checker erkannt**: Neuer Plausibilitäts-Check meldet, wenn die Performance Ratio (Verhältnis IST zu PVGIS-Soll) an mindestens drei Tagen über 1,05 liegt oder der spezifische Tagesertrag auf >7 kWh/kWp steigt. Beides sind typische Hinweise auf Doppelerfassung (z. B. wenn ein BKW-Sensor im Wechselrichter-Wert schon enthalten ist und zusätzlich extra gemappt wurde). Hinweis-Charakter, keine automatische Reparatur — du siehst die Treffer der letzten 30 Tage als Diagnose-Eintrag und entscheidest selbst.

### Was sich für dich ändert — Prognosen

- **Prognose-Vergleichs-Tab: 4 Tage zurück + 3 Tage vorwärts**: Die 7-Tages-Tabelle im Prognosen-Tab zeigte bisher nur die kommenden 7 Tage. Rainer-Hinweis: Niemand schreibt sich vergangene Prognose-Werte auf, sie verschwinden sonst spurlos. Die Tabelle zeigt jetzt 4 historische Tage (mit echtem IST und den damals gespeicherten Prognosen aus OpenMeteo, eedc-kalibriert und Solcast) plus 3 zukünftige Tage. Eine Trennlinie trennt Vergangenheit und Zukunft; historische Zeilen blenden Wetter-Icons und Solcast-Konfidenzband aus, weil die im Rückblick keinen Mehrwert haben.

### Was sich für dich ändert — Daten-Checker

- **Stilllegungs-Filter greift jetzt auch in der kWp-Summe + Sensor-Mapping-Prüfung** (#608): Wenn du eine Anlage stillgelegt hast (z. B. alte PV-Module durch eine neue Aufteilung Nord/Süd ersetzt mit Stilllegungs-Datum), wurde die stillgelegte Anlage trotz Datum noch in zwei Daten-Checker-Sichten mitgerechnet: in der Summe der Modul-kWp und im Sensor-Mapping-Vollständigkeits-Check. Beide ignorieren das Stilllegungs-Datum jetzt korrekt. Inbetriebnahme-Monat (also der Monat *vor* dem Stilllegungs-Datum) wurde versehentlich als „fehlend" gemeldet — auch behoben. Mit Dank an Steffen2 für die Befund-Liste.
- **Reparatur-Werkbank-Link in den Datenquellen-Konflikten**: Bei „14 Felder mit mehreren Quellen…" gab es bisher zwar einen Hinweis auf die Reparatur-Werkbank, aber keinen Knopf, der dich direkt dorthin bringt. Jetzt liegt der „Beheben"-Link direkt im Eintrag und geht auf die richtige Stelle (vorher zeigten drei Daten-Checker-Links auf eine veraltete Route, die zu „Seite nicht gefunden" führte — auch korrigiert).

### Was sich für dich ändert — E-Mobilität, Custom-Import, Cloud-Import

- **E-Mobilitäts-Ersparnis bei evcc: Pool-Drift zwischen Cockpit-Komponenten und Aktueller-Monat-Sicht** (#260 Folge): Im Cockpit-Komponenten-Sicht und in der Aktueller-Monat-Sicht zeigten dasselbe E-Auto unterschiedliche Ersparnisse, wenn evcc mehrere Wallbox-Sessions im Monat hatte. Ursache war eine Inkonsistenz in der Pool-Aggregation — bereits gefixt.
- **Custom-Import: Einheits-Konvertierung + Legacy-Top-Level-Targets** (#229 JanKgh-Folge): Wer per CSV-Import Werte in Wh oder MWh statt kWh hochlädt, wird jetzt automatisch in kWh konvertiert. Außerdem akzeptiert der Import auch ältere Top-Level-Spalten-Namen aus früheren eedc-Versionen, ohne dass du sie umbenennen musst.
- **Cloud-Import: Fehlermeldungen sichtbar im Wizard** (Dirk-PN): Wenn ein Verbindungstest fehlschlug, sahst du bisher nur „Verbindung fehlgeschlagen" — die konkrete API-Antwort vom Anbieter (z. B. „Invalid signature", „Access key not found") wurde verschluckt. Jetzt zeigt der Wizard die volle Fehlermeldung direkt unter dem Status-Indikator. Beim EcoFlow-PowerOcean-Connector zusätzlich ausführlicheres Logging im Backend zur Diagnose (Provider ist als „nicht mit echtem Gerät getestet" markiert — falls du ihn nutzt, sind die neuen Meldungen das Sprungbrett für eine gemeinsame Fehlersuche).

### Unter der Haube — für Mitwirkende

- **Berechnungs-Layer als Single Source of Truth** ([ADR-001](https://github.com/supernova1963/eedc-homeassistant/blob/main/docs/ADR-001-BERECHNUNGS-LAYER.md)): Aggregat-Funktionen (Whitelist-Filter für PV-Erzeugung, Σ-Helper, Invarianten) liegen jetzt in `backend/core/berechnungen/` — bisher waren sie über mehrere Domain-Module verteilt, was zur BKW-Doppelzählung beigetragen hat. Pytest-Konformitäts-Test blockiert künftig PRs mit dupliziertem Pattern, und der Tages-Aggregator (`aggregate_day`) prüft am Ende jedes Schreib-Laufs eine Konsistenz-Invariante zwischen Stunden- und Tages-Werten — Drift wird sofort im Log sichtbar statt erst Wochen später durch Anwender-Meldungen.
- **Etappe 4 (HA-Statistics-LTS als Source-of-Truth) zu Ende geführt**: Im HA-Add-on-Modus ist der Live-Σ-Riemann-Pfad in der Tages-Aggregation jetzt vollständig deaktiviert — HA-Long-Term-Statistics ist alleinige Datenquelle für Tages-Komponenten-Summen. Im Standalone-Modus ohne HA-Anbindung bleibt der Live-Pfad als Fallback aktiv.

---

## v3.31.4 — Bündel-Release: Sicherheits-Härtung + Speicher-Etappe A/B + Tester-Beiträge (Mai 2026)

### Sicherheits-Härtung als Schwerpunkt *(v3.31.4)*

> 🔐 **Drei Schichten gegen typische Angriffsvektoren** — und gleichzeitig zwei Etappen aus Stefans Speicher-Konzept, eine klarere README für den Standalone-Modus, und ein Pool-Drift-Fix für die E-Mobilitäts-Auswertung beim evcc-Import. Beitragend: stlorenz (sieben PRs aus #264 + Folge-Fixes), Forum-Tester (junky84 #262).

#### Was sich für dich ändert — Sicherheit

- **Credential-Maskierung jetzt deny-by-default**: API-Keys, Tokens und Passwörter, die du in den Connector-Test oder das Setup eingibst, werden vor jeder Log-Ausgabe oder Debug-Anzeige maskiert. Bisher war das eine Allow-List für bekannte Feld-Namen — jetzt sind alle Passwort-Felder und sensibel benannte Token-Felder automatisch erfasst, ohne dass jemand eine neue Liste pflegen muss.
- **SSRF-Schutz im Connector-Test**: Wenn du eine fremde URL in den Cloud-Import-Test eingibst, prüft eedc jetzt vor dem Verbindungsaufbau, ob die Ziel-IP-Adresse zu einem geschützten Bereich gehört (Loopback, Link-Local, Multicast, IPv4/IPv6-Mapped, private Bereiche). DNS-Rebinding-Angriffe werden durch erneutes Auflösen direkt vor dem Connect verhindert. Heißt: ein eingegebener Hostname kann eedc nicht dazu bringen, intern auf 127.0.0.1 oder andere Ressourcen im eigenen Netz zuzugreifen.
- **Setup-Anleitung ohne `curl | bash`**: Wer eedc lokal als Entwicklungsumgebung aufsetzt, sah bisher das übliche `curl … | bash`-Pattern. Das ist raus — die Anleitung zeigt jetzt explizit `curl → less → bash` mit Sicherheitshinweis: erst das Skript herunterladen, sichten, dann ausführen. Pipe-to-shell wird nirgendwo mehr empfohlen.
- **Setup-Skript ohne automatische Maintainer-Identität**: Falls du das Setup-Skript ohne gesetzte Git-Identität ausgeführt hast, setzte es bisher Platzhalter-Werte des Maintainers (`supernova1963`) ein. Das ist raus — das Skript gibt jetzt nur einen Hinweis mit Platzhalter-Anleitung aus, jeder trägt seine eigene Identität ein.

#### Was sich für dich ändert — Standalone-Modus (außerhalb HA)

- **README präzisiert: LAN-Only-Setup**: Die Standalone-Variante von eedc (Docker ohne Home Assistant) ist als LAN-Only-Setup konzipiert. Wer die App über das Internet erreichbar machen will, findet jetzt in der README eine kompakte Übersicht zu etabliertem Standard-Tooling für Authentifizierung: nginx + Basic-Auth, OAuth2-Proxy, Cloudflare Access, Tailscale Funnel. Ein eigener Auth-Layer im Container ist bewusst *nicht* geplant — diese Werkzeuge lösen das Problem nachweislich besser. Im HA-Add-on-Modus liegt der Auth-Layer ohnehin bei Home Assistant, da ändert sich nichts.

#### Was sich für dich ändert — Speicher-Wirtschaftlichkeit

- **Neuer Schalter „Speicher lädt aus dem Netz"** (Etappe A, stlorenz #269): Wenn du einen Speicher hast, der gezielt aus dem Netz lädt (z. B. bei Tibber-/aWATTar-Tarif-Optimierung zur Niedrig-Preis-Zeit), kannst du das jetzt pro Speicher-Investition ankreuzen. Vorbereitung für die nächste Etappe — die Wirtschaftlichkeits-Berechnung bekommt damit den ehrlichen Bezugspreis-Anker.
- **ROI berücksichtigt PV-/Netz-Anteil der Speicher-Ladung** (Etappe B, stlorenz #271): Bisher wurden alle Speicher-Ladungen pauschal mit Bezugspreis bewertet. Bei rein PV-geladenen Speichern war die Rechnung systematisch zu negativ. Jetzt unterscheidet eedc nach PV-Anteil und Netz-Anteil — bei rein-PV-Speichern fällt der Netz-Bezugspreis weg, bei Tibber-Lade-Speichern bleibt er drin. Die Trennung läuft konsistent über alle ROI-Sichten (Cockpit-Übersicht, Investitions-Details, Aussichten).
- **Etappe C kommt im nächsten Release**: TEP-Stunden-Lookup für den realen Ø-Ladepreis bei dynamischen Tarifen, plus SoC-korrigierter Wirkungsgrad-Helper. Backend + Frontend werden zusammen ausgeliefert, damit du den ganzen Block in der UI siehst.

#### Was sich für dich ändert — E-Mobilität und Dashboards

- **Wallbox-/E-Auto-Dashboards: Netzladung beim evcc-Import korrekt erfasst** (#262 junky84-Folge nach v3.31.3): Wer evcc-Portal-Daten importiert, sah in v3.31.3 in Wallbox-Dashboard PV-Anteil 100 % und Netzladung 0 kWh trotz vorhandenem Netzbezug. evcc-CSV liefert nur Gesamt-Ladung und PV-Prozent — eedc berechnet jetzt die Netzladung als `Gesamt − PV` und schreibt sie ins Feld `ladung_netz_kwh`. Acht Auswertungs-Stellen (Cockpit-Übersicht, Cockpit-Komponenten, Aktueller Monat, Investitionen, HA-Export, PDF-Jahresbericht) lesen denselben Helper und zeigen jetzt konsistente Werte. Mathematik dreifach validiert gegen die offiziellen evcc-HA-Template-Helper und reale CSV-Exports.
- **EVCC-Import erkennt englische CSV-Header** (PR #268 stlorenz): Wer evcc auf englischer Sprache betreibt, konnte den CSV-Export bisher nicht importieren — der Parser kannte nur die deutschen Spalten-Überschriften. Beide Sprachen werden jetzt erkannt; bei dritter Sprache erscheint ein klarer Hinweis im Import-Dialog statt einer kryptischen Fehlermeldung.
- **Dienstwagen-Schalter konsistent gelesen** (PR #270 stlorenz): Der „Dienstwagen"-Boolean wurde teils als String, teils als echter Bool gelesen. Bei Mischzuständen konnte die Ersparnis-Berechnung falsche Werte zeigen. Helper normalisiert beide Repräsentationen.
- **Daten-Checker-NameError beim Aufruf gefixt** (PR #274 Eigentor-Hotfix): Beim Merge des Dienstwagen-Refactors gegen v3.31.3 schlug der Daten-Checker mit NameError fehl (500-Fehler bei jedem `/api/check`-Aufruf, in der App: leere Daten-Checker-Liste). Gefixt + neuer Test, der den gesamten Check-Pfad durchläuft.

#### Was sich für dich ändert — Cockpit

- **Spezifischer Ertrag bei „alle Jahre" + nachträglichen Erweiterungen** (PR #273 stlorenz): Wer die Anlage über die Jahre erweitert hat (Modul hinzu, Speicher hinzu, Wallbox dazu), sah im Cockpit-Filter „alle Jahre" beim spezifischen Ertrag eine verzerrte Anzeige — die Berechnung mittelte über die aktuelle Anlagenleistung, nicht über die zum jeweiligen Zeitpunkt installierte. Jetzt periodengenau pro Jahr gewichtet — historische Jahre bekommen ihre damalige Leistung als Bezug.

#### Aufgeräumt im Repository

- **`eedc/eedc.db` und Backup-Begleitdateien gitignoret**: Die SQLite-Stub-Datei aus älteren Releases wird nicht mehr getrackt; `*.db` / `*.sqlite` / `*.sqlite3` plus WAL/SHM-Backup-Begleitdateien (`*.db-wal`, `*.db-shm`, PR #272 stlorenz) global ignoriert. Für dich als Anwender unsichtbar — relevant nur für Mitwirkende mit lokalem Klon.
- **Archiviertes Konzept-Dokument korrigiert**: `docs/archive/KONZEPT-ML-PROGNOSE.md` enthielt zwei falsche Aussagen zur Plattform-Unterstützung von SFML Stats. Korrigiert mit Korrektur-Block am Dateianfang (Hinweis-Quelle: SFML-Entwickler Tom-HA / Zara-Toorox).

#### Hinweis für Anwender mit lokalem Klon des GitHub-Repos

Im Laufe des Tages wurden Artefakte aus älteren Releases (alte 0-Byte-DB-Stubs und interne Notiz-Drafts) auch aus der Git-History entfernt — Force-Push auf `main` und alle Tags. Lokale Klone divergieren dadurch und sollten neu gepullt werden:

```bash
git fetch origin
git reset --hard origin/main
```

Für HACS-Add-on-Nutzer ohne lokalen Klon ändert sich nichts — das Update zieht den aktuellen Tag-Inhalt.

---

## v3.31.3 — Bündel-Release: Sieben Bugfixes + Pfad-Hinweise (Mai 2026)

### Bündel-Release nach Etappen-Tagen *(v3.31.3)*

> 🛠 **Bündel statt Einzel-Patches.** Aus Forum und Issues sind sieben kleinere Bugfixes aufgelaufen — jeder für sich kein Release wert, gemeinsam aber der saubere Abschluss. Schwerpunkt: drei Aggregations-Drifts (E-Mobilität, Strompreis, Wallbox-Dashboards), zwei Robustheits-Fixes (Cloud-Import, getrennte WP-Strommessung), zwei stlorenz-Beiträge zur Genauigkeit.

#### Was sich für dich ändert

- **E-Mobilität-Ersparnis stimmt jetzt überall** (#260 NongJoWo): Die Cockpit-Übersicht zeigte ~273 € weniger Ersparnis als das E-Auto-Dashboard. Drei Cockpit-Pfade hatten externe Lade-Kosten hartcodiert auf 0 € — sie ziehen jetzt denselben Wert wie das Dashboard.
- **Cloud-Import-Credentials werden automatisch getrimmt** (#261 FrodoVDR): API-Keys werden beim Einfügen aus Hersteller-Portalen oft mit Leerzeichen kopiert, was SolarEdge mit HTTP 403 quittierte. Frontend + Backend trimmen jetzt User-Eingaben vor dem API-Call.
- **Daten-Checker meldet WP mit getrennter Strommessung nicht mehr als „fehlend"** (Forum dietmar1968): Wer seit v3.25.x Strom Heizen und Strom Warmwasser getrennt erfasst, bekam unter Daten-Checker fälschlich „WP-Stromverbrauch fehlt" angezeigt. Die Prüfung respektiert jetzt den getrennten Pfad.
- **Live-Tagesverlauf: glatte Strompreis-Treppe statt EPEX-Sprünge** (#267 rilmor-mhrs): Bei Tibber liefert HA alle 15 Minuten ein Step-Update, die Live-Tagesverlauf-Logik prüfte aber pro 10-Min-Slot — leere Slots fielen auf den EPEX-Börsenpreis zurück (~8 ct statt ~35 ct), die Kurve sah wie ein Sägezahn aus. Jetzt: leerer Slot übernimmt zuerst den letzten Tibber-Wert (Step-Funktion-Semantik), EPEX nur noch als finaler Fallback ohne jeden Tagespunkt.
- **Wallbox- und E-Auto-Dashboards mit Pool-Daten gefüllt** (#262 junky84): Wer evcc-Portal-Import nutzt, sah die Ladedaten in der Cockpit-Übersicht korrekt, aber Wallbox- und E-Auto-Dashboards standen leer. Architektur-Grund: evcc-CSV schreibt Ladedaten in die Wallbox-Investition, beide Dashboards lasen aber nur ihren eigenen Pfad. Sie greifen jetzt analog zur Cockpit-Übersicht auf den Pool zurück; das E-Auto-Dashboard verteilt das Wallbox-Aggregat km-anteilig auf die E-Autos.
- **Spezifischer Ertrag periodengenau** (PR #265 stlorenz): Bei Anlagen mit nachträglicher Erweiterung (Modul oder Speicher hinzu) wird der spezifische Ertrag jetzt periodengenau monatsweise gewichtet bestimmt, nicht auf Stichtag-Leistung.
- **HA-Backup-Konsistenz** (PR #266 stlorenz): WAL-Checkpoint vor jedem Snapshot-Export — verhindert die Race-Condition, in der ein HA-Backup eine inkonsistente eedc-DB aufnehmen konnte.
- **Daten-Checker „Tag reparieren": konkrete Rückmeldung** (Feedback dietmar1968): Bisher kam pauschal „Tag aus HA-Statistics neu aggregiert" zurück — auch wenn der Wert sich tatsächlich nicht geändert hat. Der Toast zeigt jetzt drei Varianten: tatsächliche Reparatur („PV 71,8 → 67,6 kWh"), unveränderter Wert mit Hinweis aufs Sensor-Mapping (HA-LTS deckt einen Sensor möglicherweise nicht ab), oder Fallback ohne Vorher-Wert. Damit erkennst du beim mehrfachen Klicken auf einen Schlag, ob die Reparatur greift oder nicht.

#### Außerdem: UI-Pfad-Hinweise konsistent korrigiert

Hinweistexte in der App (Monatsabschluss-Wizard, Daten-Checker-Drift-Liste) und in den Release-Notes verwiesen auf einen nicht existierenden Menüpunkt „Wartung". Der korrekte Pfad lautet **Einstellungen → Daten → Energieprofil → Reparatur-Werkbank**. Elf Stellen in einem Rutsch gefixt — App + In-App-Hilfe + Release-Notes durchgängig stimmig.

---

## v3.31.1 — Drift zu HA-Statistics sichtbar machen und tagesweise reparieren (Mai 2026)

### Welche Tage weichen vom HA-Statistics-Wert ab? *(v3.31.1)*

> 🔍 **Direkt nach dem Update auf v3.31.0 standen deine bestehenden Tage noch auf ihren alten Werten** — der Auto-Vollbackfill beim Monatsabschluss füllt nur Lücken, ersetzt keine vorhandenen Werte. v3.31.1 macht jetzt im Daten-Checker sichtbar, welche Tage signifikant vom HA-Energy-Dashboard abweichen, und legt einen *Tag reparieren*-Knopf direkt neben jeden Eintrag.

#### Was du tun kannst

1. Öffne **Einstellungen → Daten-Checker**
2. Schau nach der neuen Kategorie **„Datenquelle – Drift zu HA-Statistics"**
3. Pro Eintrag siehst du Datum, eedc-Wert, HA-Statistics-Wert und Differenz in kWh und %
4. Ein Klick auf *„Tag reparieren"* — eedc holt die Werte direkt aus HA-Statistics und schreibt sie in deine Tages-Zusammenfassung
5. Liste leer → alles sauber, kein Handlungsbedarf

#### Schwelle bewusst hoch

Angezeigt werden nur Tage, die *gleichzeitig* mindestens **2 kWh** und mindestens **5 %** vom HA-Statistics-Wert abweichen. Kleine Boundary-Rauschen (Counter-Reset um Mitternacht, Sub-Stunden-Snapshot-Versatz) wird damit unterdrückt — die Liste bleibt fokussiert auf das, was wirklich Bedeutung hat.

Außerdem: maximal 20 Tage werden angezeigt, sortiert nach der absoluten Abweichung. Wenn mehr Tage betroffen sind, erscheint ein zusätzlicher Hinweis-Eintrag „… plus X weitere Tage".

#### Mehrere Tage auf einmal

Wenn du z. B. einen ganzen Monat reparieren willst, ist *Einstellungen → Daten → Energieprofil → Reparatur-Werkbank → Bereich neu aggregieren* der schnellere Weg. **Bewusst nicht als Massen-Knopf in der Diff-Liste** — Massen-Aktionen sollen aktiv gewählt werden, nicht versehentlich passieren.

#### Was passiert beim Klick auf „Tag reparieren"

eedc liest die Stunden-kWh des Tages frisch aus HA-Statistics, baut die TagesEnergieProfil-Zeilen und die TagesZusammenfassung neu auf — exakt mit den Werten, die HA selbst für diesen Tag in der Statistik hat. Die alten eedc-Werte werden überschrieben. Manuell überschriebene Werte (Provenance `manual:*`) bleiben unverändert — die Schutzhierarchie aus v3.30.3 gilt weiter.

*(Direkt-Konsequenz aus Etappe 4 — die Architektur ist sauber, jetzt bekommen Anwender auch das Werkzeug, sie für bestehende Tage zu nutzen.)*

---

## v3.31.0 — Energie-Aggregate konsistent aus HA-Statistics (Mai 2026)

### Eine Quelle für PV, Verbrauch, Einspeisung — und auch Peak-Werte *(v3.31.0)*

> 🎯 **Schluss mit „drei verschiedenen Zahlen für denselben Tag".** Im Genauigkeits-Tracking, in der Tages-Energieprofile-Tabelle und in der Stunden-Σ-Zeile im Monatsbericht konnten bisher leicht abweichende Werte für die PV-Erzeugung auftauchen — bei manchen Anlagen ein paar Prozent, bei einzelnen Konstellationen sogar zehn Prozent. Ursache: zwei parallele Rechenpfade (Live-Tagesverlauf-Integration plus Sensor-Snapshot-Diff) mit leicht unterschiedlichen Aggregationsfenstern. Ab v3.31.0 lesen alle Sichten aus derselben HA-Statistics-Quelle — und auch die Tages-Peaks (höchste PV-Leistung, Netzbezug-Spitze, Einspeise-Spitze) sowie Speicher-SoC und Strompreis-Stundenmittel kommen jetzt direkt aus HA-Statistics, nicht mehr aus eigener Berechnung.

#### Was sich für dich ändert

- **Identische Werte über alle Sichten**: Tages-Energieprofile-Tabelle „PV-Ertrag", Σ der 24 Stundenwerte im Monatsbericht-Energieprofil und Genauigkeits-Tracking-IST sind ab v3.31.0 immer gleich — per Konstruktion, nicht per Zufall. Das gilt analog für Einspeisung, Netzbezug, Wärmepumpen-Strom, Wallbox-Ladung und Speicher-Netto.
- **Identisch zum HA-Energy-Dashboard**: Die kanonische Tagessumme stimmt jetzt durchgängig mit dem überein, was du im HA-Energy-Dashboard für denselben Tag siehst. Wer beide Apps offen hat, kann sich auf jedes Wert verlassen.
- **Genauigkeits-Tracking-Bug nebenbei gefixt**: Der IST-Wert summierte bisher auch Batterie-Netto-Ladung mit ein (wenn die Batterie über den Tag mehr geladen als entladen hatte). Bei einer ~5-kWh-Netto-Ladung pro Tag waren das ~5 kWh künstliche IST-Überschätzung — Prognose-MAE wurde dadurch geschönt. Jetzt zählt nur noch echte PV- und Balkonkraftwerk-Erzeugung als IST.
- **Tages-Peak-Werte ohne Unterschätzung**: Die höchste PV-Leistung, die Netzbezug-Spitze und die Einspeise-Spitze eines Tages wurden bisher aus 10-Minuten-Mittelwerten geschätzt — kurze Spitzen verschwanden dabei systematisch in der Mittelung. Ab v3.31.0 liest eedc diese Werte direkt aus den Stunden-Min/Max-Spalten der HA-Statistics — denselben Werten, die HA-Recorder im 5-Sekunden-Bucket beobachtet hat. Das ergibt die physikalisch korrekte Tagesspitze.
- **Speicher-SoC und Strompreis-Stunden aus HA-Statistics**: Die stündlichen Speicher-SoC-Mittelwerte und Tibber/aWATTar-Strompreise im Tages-Energieprofil lesen jetzt direkt aus `statistics.mean` statt selbst aus der State-History gemittelt zu werden — gleiche Quelle wie das HA-Energy-Dashboard, gleiche Recompile-Logik. Fällt HA-Statistics für einen Sensor aus, greift der bisherige Mittelungs-Pfad als Fallback.

#### Was passiert beim Update — und was du selbst tun kannst

**Neue Tage (ab dem Update-Zeitpunkt)** werden automatisch aus HA-Statistics aggregiert — du musst nichts tun, der Scheduler greift den neuen Pfad sofort.

**Bestehende Tage (vor dem Update)** bleiben zunächst auf ihrem alten Wert. Der Auto-Vollbackfill beim nächsten Monatsabschluss füllt nur *fehlende* Tage nach (er ist bewusst additiv, damit manuell korrigierte Werte nicht überschrieben werden). Wenn du gezielt einen bestehenden Tag auf die saubere HA-Statistics-Quelle umstellen willst, hast du zwei Wege:

1. **Einzelner Tag** (z. B. der Tag mit der bekannten Drift): `Auswertungen → Energieprofil → Tagestabelle → Reload-Knopf (↻)` beim betreffenden Tag — du bekommst eine Vorschau (alt vs. neu) vor der Übernahme.
2. **Zeitraum** (z. B. ein Monat): `Einstellungen → Daten → Energieprofil → Reparatur-Werkbank → Bereich neu aggregieren` mit Von-/Bis-Datum.

#### Wo siehst du, dass es funktioniert

Im Daten-Checker (Einstellungen → Daten-Checker) gibt es eine neue Kategorie **„Datenquelle – aktiver Pfad"**. Drei mögliche Stati:

1. **HA-Statistics als Source-of-Truth aktiv** (grünes Häkchen) — die letzte Tages-Aggregation lief aus HA-LTS, neue Tage sind sauber
2. **HA-Statistics-Pfad bereit, Aggregate aus älterer Quelle** (blauer Info-Hinweis) — frisch nach Update, vor dem ersten neuen Aggregations-Lauf; löst sich von selbst spätestens beim nächsten Tageswechsel
3. **Standalone-Modus aktiv (kein HA-LTS)** (blauer Info-Hinweis) — gilt für Anwender ohne HA-Add-on; eedc nutzt 5-Minuten-Sensor-Snapshots als Fallback, mit leicht eingeschränkter Genauigkeit

#### Hintergrund

Detaillierte Architektur-Beschreibung (für technisch Interessierte): das Aggregat-System ist ab v3.31.0 ein Cache von HA-Statistics-Long-Term, nicht mehr eine eigenständige Berechnung parallel dazu. Damit gilt automatisch: was im HA-Energy-Dashboard steht, steht auch in eedc. Vollständiges Konzept in `docs/archive/KONZEPT-ETAPPE-4-HA-LTS-SOT.md` im Repo.

*(Aus dem Forum + PNs als Anwender-Beobachtung über mehrere Wochen — Konsistenz-Drift war eine echte Vertrauenslücke.)*

---

## v3.30.x — Prognosequellen-Wahl, Strompreis-Vorschlag, Counter-Spike-Schutz, Klimaanlagen (Mai 2026)

### Split-Klimaanlagen sind jetzt Wärmepumpen *(v3.30.3)*

> ❄️ **Klimaanlage = Luft-Luft-Wärmepumpe.** Wer eine Split-Klimaanlage in eedc abbilden will, kann sie ab v3.30.3 direkt als Wärmepumpe vom Typ „Luft-Luft (Klimaanlage)" anlegen — sie landet damit im Cockpit-Wärmepumpenbereich und in der Komponenten-Auswertung, statt bisher unsichtbar unter „Sonstiges" zu bleiben.

#### Was sich für dich ändert

- **Wärmepumpenart „Luft-Luft (Klimaanlage)" voll unterstützt**: bei Anlage-/Investitions-Bearbeitung den Subtyp wählen, eedc erwartet dann nur den Stromverbrauchs-Sensor. Die JAZ-Kachel bleibt sauber leer („—") statt einen irreführenden Wert „0.0" zu zeigen — Klimaanlagen haben üblicherweise keinen Wärmemengenzähler, das ist physikalisch korrekt so.
- **Daten-Checker meldet keine „Heizwärme fehlt"-Warnung mehr** für Luft-Luft-WPs. Bei klassischen Luft-Wasser-/Sole-Wasser-/Grundwasser-WPs bleibt die Warnung erhalten (sie haben in der Regel einen Wärmemengenzähler).
- **WP-Wizard zeigt einen Hinweis** beim Wählen von „Luft-Luft (Klimaanlage)": kurze Erklärung, dass Stromverbrauch ausreicht.

#### Migrations-Tipp für Bestandsanwender

Wenn deine Klimaanlage bisher als „Sonstiges" geführt wird:
1. Neue Investition vom Typ „Wärmepumpe" anlegen, Wärmepumpenart **„Luft-Luft (Klimaanlage)"** wählen
2. Denselben Stromverbrauchs-Sensor zuweisen
3. Alte „Sonstiges"-Investition löschen

Die Klima taucht danach im Cockpit-Wärmepumpenbereich auf, in der Komponenten-Auswertung und in der Community (gruppiert mit anderen Luft-Luft-Klimas).

#### Was Phase 1 *nicht* enthält

Eigene Kühlenergie-Erfassung, EER für den Kühlbetrieb und Modus-Erkennung (heizt jetzt / kühlt jetzt) über Thermostat-Entitäten — das sind Themen für eine spätere Phase 2, anlassbezogen.

#### Bonus: Sonstiges-Sektion im Cockpit-Hauptbild

Wer „Sonstiges" für andere Verbraucher (Pool, Sauna, Werkstatt) oder Erzeuger nutzt, sah die Werte bisher in der Monatsübersicht und im Detail-Dashboard — aber **nicht** in der Cockpit-Übersicht (Hauptseite). Ab v3.30.3 erscheint dort eine eigene Sonstiges-Sektion mit Erzeugungs- und/oder Verbrauchs-KPI-Kacheln (je nachdem, was du gepflegt hast).

*(alex_s9027, Forum-Beitrag #548 vom 2026-05-15.)*

---

### Manuelle Eingaben gewinnen immer *(v3.30.3)*

> ✏️ **Wenn du auf „Speichern" klickst, wird gespeichert.** Es konnte vorkommen, dass eine im Wizard oder Monatsformular eingegebene Zahl nach dem Speichern verschwand, weil der interne Quellen-Konflikt-Schutz aus einer früheren Reparatur-Aktion noch wirkte. Ab v3.30.3 gewinnt jede explizite User-Eingabe — egal, welche Quelle das Feld vorher beschrieben hat.

#### Was sich für dich ändert

- **Im Monatsabschluss-Wizard und im Monatsformular** kannst du jedes Feld jederzeit überschreiben. Auch wenn das Feld früher per Reparatur-Operation gesetzt wurde, gilt jetzt: explizite Eingabe schlägt alles.
- **Schutzrichtung umgekehrt** wirkt weiter wie bisher: Hintergrund-Vorgänge (Cloud-Sync, HA-Statistics-Backfill, Aggregator-Roll-up) können einen manuell gepflegten Wert nicht überschreiben. Diese Schutzrichtung war schon immer korrekt — neu ist, dass es keinen Schlupfloch-Fall mehr gibt, in dem manuelle Eingabe still abgewiesen wird.

*(FrodoVDR, GitHub-Issue #251.)*

---

### PV-Counter-Spike-Cap *(v3.30.2)*

> 🛡️ **Schluss mit „die Reparatur ändert nichts".** Wenn der HA-PV-Zähler nach einem Neustart einen unsinnigen Stunden-Sprung hatte (z. B. +109 kWh in einer Stunde bei einer 11-kWp-Anlage), wurde dieser Spike bisher vom Daten-Checker zwar *erkannt*, aber „Tag neu aggregieren" hat ihn nicht geheilt — Reaggregation lieferte denselben falschen Wert. Ab v3.30.2 cappt der Aggregator solche Stundenwerte präventiv.

#### Was sich für dich ändert

- **Stundenwerte > kWp × 1,5 werden zur Datenlücke**. Beispiel bei einer 11,2 kWp-Anlage: alles über 16,8 kWh in einer einzelnen Stunde gilt als Counter-Off-by-one und wird in `TagesEnergieProfil` als Lücke (—) gespeichert statt als Spike. Heatmap, Lernfaktor und Monatsbericht zeigen die Lücke ehrlich statt einen physikalisch unmöglichen Wert mitzuschleppen.
- **„Tag neu aggregieren" funktioniert jetzt auch bei Counter-Spikes**. Wer einen Spike in der Vergangenheit hat: **Einstellungen → Daten → Energieprofil → Reparatur-Werkbank → Tag neu aggregieren** für den betroffenen Tag — die Werkbank zeigt jetzt eine echte Änderung statt „0 Slots geändert".
- **Anlagen ohne hinterlegte PV-Leistung** sind nicht betroffen — ohne kWp-Angabe kann eedc keine sinnvolle Schwelle ableiten. Der Stammdaten-Check erinnert ohnehin separat daran.

*(Forum-Beitrag #529, dietmar1968.)*

---

### Prognosequellen-Wahl pro Anlage *(v3.30.0 / v3.30.1)*

> ☀️ **Drei PV-Prognosequellen zur Auswahl.** Jede Anlage kann jetzt entscheiden, welche Quelle sie als Tagesprognose hernimmt — und Auto-Discovery erkennt die installierten Integrationen automatisch.

#### Was sich für dich ändert

- **Drei Optionen in den Anlagen-Einstellungen**:
    - **eedc-optimiert** (Standard, Empfehlung): OpenMeteo × anlagenspezifischer Lernfaktor — funktioniert überall, auch standalone, lernt mit der Zeit aus deinen eigenen IST-Werten.
    - **Solcast** (pur): Satellitenbasierte Prognose direkt, ohne eedc-Korrektur. Ideal für alle, die Solcast schon nutzen und der Quelle vertrauen.
    - **Solar Forecast ML** (pur): ML-basierte Prognose direkt aus der HA-Integration, ohne eedc-Korrektur. Nur im HA-Add-on verfügbar.
- **Auto-Discovery**: Wenn du Solcast oder Solar Forecast ML in HA installiert hast, erkennt eedc die Sensoren automatisch — kein Sensor-Mapping mehr im Wizard nötig.
- **Solcast Standalone**: Wer eedc als Docker-Container ohne HA betreibt, kann den Solcast-API-Token + Resource-IDs direkt im Sensor-Mapping-Wizard eintragen.
- **Quellen-Hinweis im Dashboard**: WetterWidget und Live-Dashboard zeigen die aktive Quelle an (nur bei Nicht-Default-Wahl). Wenn die gewählte Quelle ausfällt (Solcast-Quota leer, SFML-Sensor unbekannt), erscheint ein Amber-Hinweis und eedc fällt automatisch auf den eedc-Standard zurück.
- **Lernfaktor O12 ist jetzt der Live-Default** statt einer Diagnose-Option: Der verbesserte Lernfaktor mit Recency-Boost und Trim-Mean (über extreme Tage drüber). Der alte Legacy-Skalar dient nur noch als Fallback und Vergleichs-Wert im Log.
- **Migration alter Einstellungen**: Wer früher `prognose_basis=solcast` gesetzt hatte (Solcast als eedc-Basis), wird automatisch auf `prognose_quelle=solcast` (Solcast pur) migriert.

#### Was sich *nicht* ändert

- **Wer nichts ändert, bekommt eedc-optimiert** — die bewährte Standardwahl mit Lernfaktor. Keine Aktion nötig.
- **Kein Quellenvergleich mehr in Aussichten → Prognosen**: Die alte SFML-Vergleichs-Tabelle/Chart-Spalte entfällt zugunsten der direkten Wahl. Prognosen-Tab bleibt als reine eedc-Diagnose-Sicht (OpenMeteo vs. eedc-kalibriert vs. Solcast vs. IST).

---

### Verbrauchsgewichteter Ø-Strompreis im Monatsabschluss *(v3.30.1)*

> 💶 **Bei dynamischen Tarifen rechnet eedc jetzt mit.** Wer Tibber, aWATTar oder einen anderen stündlich variablen Tarif nutzt: Der Wizard schlägt im Monatsabschluss ab jetzt den verbrauchsgewichteten Monats-Durchschnittspreis vor — aus den über den Monat gesammelten Stundendaten.

#### Was sich für dich ändert

- **Im Monatsabschluss-Wizard**: bei dynamischen Tarifen erscheint der vorgeschlagene Wert direkt mit einer **Konfidenz-Staffelung** (je nachdem, wie viele Stunden im Monat mit Preisdaten abgedeckt sind — voll, teilweise, dünn).
- **Berechnung**: `Σ(strompreis_cent × netzbezug_kWh)` ÷ `Σ(netzbezug_kWh)` über den Monat — also nicht der arithmetische Stundenmittelwert, sondern der tatsächlich-bezahlte Schnitt. Wer abends viel bezieht, sieht den Abendpreis stärker gewichtet.
- **Fallback bleibt**: Wer keine Stunden-Mitschrift hat (kein Strompreis-Sensor gemappt), bekommt wie bisher den aktuellen HA-Sensor-Momentanwert — nur mit reduzierter Konfidenz und einem Hinweis.

*(stlorenz + Joachim-xo, Issue #250 + #122 vandecook.)*

---

### „Database is locked"-Reparatur *(v3.30.1)*

> 🔓 **SQLite-Journal auf WAL umgestellt.** Wer parallel zur Add-on-UI noch andere Schreibvorgänge laufen hatte (MQTT-Inbound, Background-Aggregator, Wizard), bekam gelegentlich „database is locked"-Fehler. Mit Write-Ahead-Logging + 10-Sekunden-Timeout warten parallele Writer jetzt aufeinander statt sofort abzubrechen.

*(PR #248, @stlorenz.)*

---

## v3.29.x — Aggregations- und UX-Bündel (Mai 2026)

### Vorab-Fixes vor Menüstruktur-Konzept *(v3.29.2)*

> 🧹 **Stall ausmisten vor dem großen Konzept.** Kleine UX-Fehler und Schreibweisen-Drift, die nicht auf das künftige Menüstruktur-Konzept warten sollten. Kein neuer Funktionsumfang.

#### Was sich für dich ändert

- **Komponenten-Beiträge zur Finanzierung — Reihenfolge und Icons konsistent**. In **Aussichten → Finanzen** stehen die Komponenten-Beiträge ab jetzt in derselben Reihenfolge wie überall in der App: Speicher → Wärmepumpe → Wallbox/E-Auto-Cluster → Sonstiges. Vorher stand die Wärmepumpe hinter dem E-Auto, und drei Beitragstypen („WP-PV-Nutzung", „WP-Ersparnis vs. Gas/Öl", „E-Auto vs. Benziner") zeigten als Icon einen Batterie-Fallback — jetzt das passende WP-Flammen- bzw. Tank-Icon. Die kleine 4-Kacheln-Zusammenfassung darunter (Speicher EV+ / V2H / E-Auto-PV-Ladung / WP-PV-Direkt) folgt derselben Reihenfolge. *(detLAN, Issue #210.)*
- **Auswertungen: dekoratives Kalender-Icon vor dem Jahres-Filter entfernt**. Genau das gleiche Phänomen, das schon im Cockpit-Banner gefixt war: ein nicht-klickbares Kalender-Icon stand direkt neben dem Jahres-Dropdown — verwirrt, weil's aussieht wie ein Knopf, ist aber keiner. Weniger ist mehr. *(detLAN, Issue #206 P2-Folge.)*
- **Schreibweise „eedc" jetzt durchgängig kleingeschrieben** — passend zum Logo und zur seit v3.26.7 angefangenen Linie:
    - **In der App**: Browser-Tab-Titel, „Erstellt mit eedc"-Footer in Share-Texten, PDF-Bericht-Titel („eedc Anlagenbericht …"), Neustart-Bestätigungs-Meldung, HA-Verbindungsfehler.
    - **In MQTT-Discovery**: HA-Devices erscheinen ab jetzt unter „eedc - <Anlagenname>" statt „EEDC - <Anlagenname>". Entity-IDs bleiben gleich (`sensor.eedc_*`) — keine Daten-Migration nötig, kein Re-Mapping in Dashboards.
    - **Im HA-Sensor-Export-YAML**: die generierten Sensor-Friendly-Names heißen ab jetzt „eedc <SensorName>" statt „EEDC <SensorName>". Wer das Snippet manuell in seine `configuration.yaml` übernommen hat: Nichts brennt, aber für Konsistenz das Snippet aus *Einstellungen → HA-Export* neu kopieren.
    - **In allen Hilfe-Dokumenten**: ~130 Stellen Inline-Erwähnungen umgestellt. Formel-Variablen (z. B. `EEDC_Prognose` in den Berechnungs-Formeln) und historische Env-Var-Namen bleiben in Code-Form unangetastet.

  *(detLAN, Issue #206 P4 — Hilfe-Sweep der noch ausstand seit v3.26.7.)*

#### Was sich *nicht* ändert

- **Funktional ändert sich nichts.** Reine Reparatur-/Polish-Welle.
- **Keine ID-Migration bei MQTT- oder Sensor-Export-Nutzern.** Nur Anzeige-Namen.
- **Code-Identifier und Formel-Variablen** wie `EEDC_ENERGIEPROFIL_QUELLE` (historisches Feature-Flag) oder `EEDC_Abweichung` (Berechnungs-Variable) bleiben — das sind keine Marken-Erwähnungen.

---

### Anschaffungsdatum-Komplettierung + UX-Cluster *(v3.29.1)*

> 🪛 **Tester-Welle vom 13./14. Mai gebündelt geschlossen.** detLAN-Folge zu #236 mit zwei zusätzlichen Pfaden, JanKgh-Multi-String-Verteilungsbug, fünf UX-Verbesserungen. Kein neuer Funktionsumfang.

#### Was sich für dich ändert

- **Wärmepumpe / Speicher / E-Mobilität / Balkonkraftwerk / Sonstiges**: in Monaten vor Anschaffungsdatum wird die Sektion im Monatsbericht jetzt komplett ausgeblendet — kein leerer Block mehr mit „—" überall. Zwei zusätzliche Pfade zu v3.29.0 wurden geschlossen: Sektions-Sichtbarkeit + HA-Sensor-Aggregation respektieren jetzt ebenfalls das Anschaffungsdatum. *(detLAN, Issue #239.)*
- **„—" einheitlich für leere Felder**: an manchen Stellen wurde „---" (drei Bindestriche), an anderen „—" gezeigt — jetzt überall einheitlich „—". *(detLAN, Issue #239.)*
- **Modul-Verteilung bei SolarEdge-Multi-String-Setups**: Wer mehrere PV-Modul-Investitionen mit unterschiedlicher kWp pflegt (z. B. Ost/West-Aufteilung) und die Anlagengesamterzeugung aus einem Wechselrichter-Sensor importiert, sah bisher eine Gleichverteilung (1/N je Modul) statt anteilig nach Modulleistung. Der Verteilungs-Algorithmus liest die kWp jetzt primär aus der Tabellen-Spalte (sauberer Source of Truth) und fällt nur als Fallback auf das Parameter-JSON zurück. Wirkt im CSV-Import und im HA-Live-Datenstrom gleichermaßen. *(JanKgh, Diskussion #229.)*
- **Einstellungen → Allgemein und Protokolle**: zwei weitere überflüssige Page-Überschriften entfernt. In den Protokollen sitzen „Debug" und „Neustart" jetzt in der gleichen Reihe wie die Sub-Sub-Tabs „System-Logs / Aktivitäten" — eine gemeinsame Toolbar statt zwei getrennter Header-Zeilen. Bonus für alle Einstellungs-Seiten: gleichmäßiger Abstand zwischen Sub-Tabs und erstem Inhalt (vorher war der zu eng). *(detLAN, Issue #233.)*
- **Cockpit → Wärmepumpe: kWh-Einheiten überall**. Tabellen-Header („Strom (kWh)" usw.), Wärme-Verteilung Summary und der Wärmeerzeugung-pro-Monat-Chart (Y-Achsen-Beschriftung + Tooltip-Einheit) zeigen jetzt durchgehend die Einheit. *(detLAN, Issue #237.)*
- **Daten-Checker: keine „3× Vorjahr"-Warnung mehr, wenn die Anlage im Vorjahresmonat erst in Betrieb genommen wurde**. Beispiel: Anlage seit Ende März 2022 → März 2022 hat nur ein paar Tage Daten, der März-2023-Vergleich (3× höher) ist deshalb kein Anomaliefall. *(NongJoWo, Issue #240.)*
- **Cockpit → Übersicht → Energie-Bilanz → PV-Monatserträge**: der Mouseover-Tooltip zeigt jetzt den Monatsnamen („Mär 22" / „Jan 26") statt der fortlaufenden Nummer. *(NongJoWo, Issue #241.)*

---

### Fünf Reparaturen + ein UX-Fix in der Vorschau *(v3.29.0)*

> 🪛 **Tester-Welle vom 12./13. Mai gebündelt geschlossen.** Fünf Bugfixes aus detLAN- und NongJoWo-Meldungen plus ein UX-Fix in „Eigene Dateien". Kein neuer Funktionsumfang.

#### Was sich für dich ändert

- **Anschaffungs- und Stilllegungsdatum greifen jetzt überall in den Auswertungen.** Wer für eine Investition (z. B. Wärmepumpe, Speicher, Wallbox) ein Anschaffungsdatum hinterlegt hat, sah trotzdem in einigen Auswertungs-Ansichten Werte aus Monaten *vor* der Anschaffung — typischerweise wegen versehentlich erfasster Vor-Anschaffungs-Sensordaten. Der Filter wirkt jetzt einheitlich über 13 Read-Sites (Cockpit-Übersicht, Komponenten-Tab, Aktueller Monat, Aussichten, Investitionen-Dashboards, Aggregierte Monatsdaten, HA-Sensor-Export, PDF-Jahresbericht, PV-Strings, Nachhaltigkeit, Sozial-Bilanz). Außerdem unterscheidet die API jetzt sauber zwischen `0` (Komponente aktiv, Wert echt 0 — z. B. Wärmepumpe im Sommer) und `—` (Komponente in dem Monat nicht aktiv). Bonus: die JAZ-Kachel im Wärmepumpen-Dashboard zeigt jetzt den tatsächlichen WP-Datenbereich („2025-2026") statt den Anlagen-weiten Zeitraum. *(detLAN, Issue #236.)*
- **Live-Heute zeigt korrekte Werte, wenn dein Energiezähler in Wh meldet.** Wer einen Energiesensor mit Einheit `Wh` statt `kWh` gemappt hatte, sah heute morgen in den Live-Heute-Kacheln Werte mit Faktor 1000 zu hoch (z. B. 87.000 statt 87 kWh) — der Wh→kWh-Konverter fehlte in einem Statistics-Pfad. Behoben — der gleiche `_is_energy_sensor`-Check, der schon im Sensor-Mapping-Wizard und im Live-Pfad greift, ist jetzt auch im Statistics-Fallback aktiv. *(NongJoWo, Issue #232.)*
- **Wallbox + E-Auto: keine Doppelzählung mehr in Auswertungen → Komponenten.** Wenn du eine Wallbox und ein E-Auto unabhängig in eedc führst und beide denselben Stromfluss aus unterschiedlichen Perspektiven messen (Loadpoint-Seite + Vehicle-Seite), wurden die Werte bisher in „Auswertungen → Komponenten" addiert — PV-Anteil konnte > 100 % anzeigen. Backend führt jetzt eine Max-Pool-Logik pro Monat (analog zu „Aktueller Monat") — die größere Quelle gewinnt, Dienstwagen werden ohnehin ausgeschlossen. Km und V2H bleiben vom E-Auto, Wallbox kennt das nicht. *(NongJoWo, Issue #231.)*
- **Reparatur-Werkbank: „Plan erstellen" verschwindet nicht mehr nach erfolgreichem Lauf.** Nach einem Tag- oder Range-Lauf wurden die Steuerelemente in der Werkbank weiter ausgeblendet — neuer Plan war nur mit Modal-Schließen-Öffnen erreichbar. Der UI-State setzt sich jetzt nach Abschluss eines Laufs sauber zurück. *(detLAN, Issues #234 + #235.)*
- **„Eigene Dateien" — Vorschau zeigt die automatisch erkannten Investitions-Spalten als Tabellen-Spalten.** Wer eine CSV mit ausschließlich Investitions-Spalten (z. B. nur E-Auto-Ladewerte) importieren wollte, sah in der Vorschau eine Tabelle voller „—" — die Spalten wurden korrekt erkannt, aber die Werte tauchten in der Vorschau-Tabelle nicht auf, sondern erst nach dem eigentlichen Import. Jetzt rendert die Tabelle die Investitions-Spalten zusätzlich zu den fünf Standard-Spalten dynamisch — der „nicht sichtbar"-Banner-Text entfällt. *(NongJoWo, Issue #222.)*

#### Was sich *nicht* ändert

- **Reine Reparatur-/Polish-Welle.** Keine neuen Konzepte, keine Schema-Updates über das `AggregierteMonatsdatenResponse`-Nullable hinaus.
- **Bestehende Workflows bleiben gleich.** Wer keinen der genannten Pfade nutzt, merkt nichts vom Release.
- **Vollbackfill bleibt additiv** (siehe v3.25.3) — kein Massenheiler-Knopf hier dazugekommen.

---

## v3.28.x — Mehrere Tage neu aggregieren (Mai 2026)

### Reparatur-Werkbank: Zeitbereich-Reaggregation *(v3.28.0)*

> 🪛 **Neue Reparatur-Operation für mehrere Tage am Stück.** Bisher konnte die Reparatur-Werkbank Tagesprofile nur Tag für Tag neu aggregieren — für einen größeren Zeitraum hieß das viele Einzelklicks. Jetzt gibt es eine Mehrere-Tage-Variante mit Datums-Bereich und Pflicht-Bestätigung, weil pauschale Reparatur-Knöpfe mit Datenverlust-Risiken einhergehen können und das transparent kommuniziert werden soll. Auslöser war Martins Anregung in #230.

#### Was sich für dich ändert

- **Neue Operation „Mehrere Tage neu aggregieren" in der Reparatur-Werkbank.** Du wählst Start- und Enddatum (max. 31 Tage pro Lauf), entscheidest ob Snapshots pro Tag frisch aus HA-Statistics gezogen werden sollen (Default an), und haakst die Pflicht-Bestätigung. Die Operation läuft seriell pro Tag — bei Abbruch (Netz, Browser zu, Worker-Restart) sind die bereits verarbeiteten Tage drin, der Rest unverändert.
- **31 Tage als Maximum pro Lauf** — bewusst eng gesetzt: ein längerer Lauf wäre Black-Box-Verhalten ohne Zwischen-Feedback, ein Abbruch in Stunde 5 weniger ärgerlich als in Stunde 1. Für größere Zeiträume (z. B. komplettes Vorjahr) einfach mehrere 31-Tage-Schübe hintereinander.
- **Prognosen und Korrekturprofil-Daten bleiben erhalten.** Pro Tag rettet der Mechanismus die PV-Prognose, SFML-Prognose, Solcast-Prognose und die gefrorenen Day-Ahead-Stundenprofile (die seit v3.26.0 die Datenbasis für das Korrekturprofil-Lernen sind) — sie werden nach der Neu-Aggregation zurückgeschrieben. Diese Werte stammen aus Live-Endpoints und wären sonst nicht rekonstruierbar.
- **Explizite Bestätigung „ohne Support-Anspruch".** Vor dem Plan-Erstellen muss eine Pflicht-Checkbox angehakt werden: Per-Feld-Provenance älterer Verfahrensläufe wird überschrieben, MQTT-Only-Felder und Strompreis-Sensor-Werte ohne HA-LTS-Pendant gehen verloren falls vorhanden. Wir wollen, dass dieser Knopf bewusst gedrückt wird, nicht versehentlich.

#### Was sich *nicht* ändert

- **Bestehendes „Tag neu aggregieren" bleibt unverändert.** Der Einzeltag-Pfad ist weiterhin der konservative Default für punktuelle Reparatur.
- **Vollbackfill bleibt strikt additiv** (siehe v3.25.3). Bereits vorhandene Tage rührt er nicht an — wer einen Tag *überschreiben* will, nutzt den neuen Mehrere-Tage-Pfad.
- **Kein automatisches Pauschal-Heilen.** eedc bietet weiterhin keine „heile alles"-Funktion an — die neue Operation ist Power-User-Werkzeug mit klarer Auswirkung auf einen begrenzten Zeitraum, nicht der Universal-Reset-Knopf.

---

## v3.27.x — Reparatur-Werkbank und Daten-Schutz (Mai 2026)

### UX-Konsistenz-Cluster + PV-Ertrag-Spalte *(v3.27.5)*

> 🪛 **Anwender-gemeldete UX-Verbesserungen aus dem detLAN-Cluster** plus eine Spalten-Erweiterung von dietmar1968. Kein neuer Funktionsumfang — fünf koordinierte Detail-Verbesserungen, die in Summe die Konsistenz spürbar anziehen.

#### Was sich für dich ändert

- **„PV-Ertrag" als neue Spalte in „Auswertungen → Energieprofil → Tagesübersicht".** Tages-Summe der PV-Erzeugung über alle Anlagen-Komponenten (PV-Module + Balkonkraftwerk), default eingeblendet wie die anderen Tages-Summen-Spalten (Überschuss/Defizit). Wer den Spalten-Selektor angepasst hatte, bekommt die neue Spalte automatisch dazu — die eigenen Anpassungen bleiben erhalten. *(Dank an dietmar1968.)*
- **Live-Ansicht: zwei Animationen weg.** Der pulsierende grüne Punkt links und der Refresh-Spinner rechts im Live-Header machten auf schmalen Fenstern unruhige Layout-Sprünge — der Update-Timestamp zeigt eh, wann zuletzt aktualisiert wurde. Statischer Live-Punkt bleibt als Online-Indikator, jetzt neben der Update-Zeile statt auf der anderen Seite. *(Mehrere Tester hatten das in unterschiedlichen Worten gemeldet — Rainer per PN, dietmar1968 im Forum, detLAN als GitHub-Issue.)*
- **Überflüssige Überschriften in Einstellungen entfernt.** „Anlagen", „Strompreise", „Investitionen", „Sensor-Zuordnung", „HA-Statistik Import" und „HA-Sensor-Export" wiederholten den Sub-Tab-Namen direkt darunter — überall weg, der Sub-Tab benennt den Bereich. Bei MQTT-Export war die alte Überschrift „HA-Sensor-Export" zudem irreführend (Sub-Tab heißt „MQTT-Export"); die Info-Box darunter erklärt das schon. Plus: Sub-Tab Singular „Anlage" heißt jetzt korrekt „Anlagen". *(detLAN.)*
- **Vier Aktualisieren-Buttons als Schaltfläche statt nackter Icon.** In Solarprognose-Setup, Daten-Checker, MQTT-Export und System-Einstellungen ist der Refresh-Knopf jetzt ein vollwertiger grauer Button mit Icon + „Aktualisieren"-Label — konsistent zu „+ Neue Anlage", „+ Neuer Tarif" etc., nicht mehr fünf verschiedene Stile in einer App. *(detLAN.)*
- **Komponenten-Reihenfolge in Community vereinheitlicht.** An vier Stellen (Community → Statistiken Ausstattung + Quoten-Cards, Community → Übersicht Komponenten-Benchmarks, Community → Komponenten Deep-Dives) war die Reihenfolge teils Wallbox-vor-E-Auto, teils E-Auto-vor-Wallbox, und Balkonkraftwerk landete oft ans Ende. Jetzt überall einheitlich: Speicher → Balkonkraftwerk → Wärmepumpe → Wallbox → E-Auto (eedc-Standard-Sortierung). *(detLAN.)*

#### Was sich *nicht* ändert

- **Keine funktionalen Änderungen, keine Schema-Updates, keine Konzept-Etappe.** Wer keine der genannten Ansichten regelmäßig nutzt, merkt nichts vom Release.

---

### Wärmepumpen-Aggregation für getrennte Strommessung *(v3.27.4)*

> 🪛 **Zwei strukturelle Lücken im Wärmepumpen-Stundenpfad behoben**, beide aus Martins Forum-Befund.

#### Was sich für dich ändert

- **Wärmepumpe-Spalte in der Stundenwerte-Tabelle wird befüllt, wenn du Strom Heizen und Strom Warmwasser getrennt erfasst.** Wer im Sensor-Mapping die seit v3.25.x verfügbare Option "Getrennte Strommessung" gewählt hat und zwei Stromsensoren für Heizung und Warmwasser gemappt hatte, sah im Live-Tagesverlauf eine korrekte WP-Kurve, aber in „Auswertungen → Energieprofil → Tagesdetail" blieb die Wärmepumpe-Spalte leer und die Heatmap zeigte für die WP nichts. Der stündliche Snapshot-Mechanismus kannte die getrennten Feldnamen nicht und hat sie ignoriert. Behoben — beide Felder werden jetzt regulär stündlich aufgezeichnet und in der Stundenwerte-Tabelle als Wärmepumpen-Verbrauch summiert. **Damit Bestandstage rückwirkend korrekt erscheinen, einmal über Auswertungen → Energieprofil → Datenverwaltung → "Vollbackfill" laufen lassen**: HA-Statistics hat die Historie, eedc holt die fehlenden Snapshots nach.
- **WP-Kompressor-Starts: kein einzelner Unsinns-Wert mehr in der Stunden-Detail-Tabelle.** Wenn der Tagestab 0 WP-Starts für einen Tag zeigt, aber die Stunden-Detail-Tabelle in einer einzelnen Stunde dann z. B. 49.073 stehen hat, ist das kein realer Wert sondern ein bekannter HA-Statistics-Bug (`sum=NULL` direkt nach HA-Restart, der `state`-Fallback liefert den Lebensdauer-Zählerstand). eedc filtert solche Spikes jetzt im Stunden-Pfad heraus (Plausibilitäts-Schwelle: > 200 Starts/h sind physikalisch ausgeschlossen). Sobald du den Tag über die Reparatur-Werkbank reaggregierst, ist die Anzeige bereinigt. *(Dank an MartyBr für die scharfe Beobachtung mit Screenshots.)*

#### Was sich *nicht* ändert

- **Reines Aggregations-Fix.** Keine neuen Funktionen, keine Schema-Änderungen. Wer keine getrennte Strommessung für die WP nutzt und auch sonst keine WP-Starts-Anomalien gesehen hat, merkt nichts vom Release.

---

### Folge-Päckchen Tester-Bugs *(v3.27.3)*

> 🪛 **Reaktion auf v3.27.2-Feedback + drei frische Bug-Meldungen.** Rainer und NongJoWo hatten gemeldet, dass die v3.27.2-Fixes ihre Probleme nicht gelöst hatten — diesmal mit Backend-Logs bzw. Datei-Anhang, sodass die tatsächlichen Pfade gefunden werden konnten. Plus drei neue Issues von JanKgh und NongJoWo. Alles Polish, kein neuer Funktionsumfang.

#### Was sich für dich ändert

- **CSV-Export funktioniert auch mit Sonderzeichen im Anlagenname.** Wer als Browser-Fehler "Failed to fetch" gesehen hat, obwohl der Server in den Logs ein sauberes HTTP 200 OK zeigte, hatte vermutlich Leerzeichen, Umlaute oder andere Sonderzeichen im Anlagenname — die landeten ungefiltert in einem HTTP-Header und der Browser-Fetch hat den Stream als ungültig abgebrochen. Backend sanitisiert den Namen jetzt vor dem Header (Umlaute → ae/oe/ue, Sonderzeichen → _) und quotet den Filename korrekt. *(Dank an rapahl für die ausführlichen Backend-Logs.)*
- **"Eigene Dateien" — Vorschau erkennt automatisch zugeordnete Investitions-Spalten.** Bisher meldete die Vorschau "Keine gültigen Monatsdaten", wenn deine CSV-Datei nur Jahr/Monat plus Spalten enthielt, die eedc automatisch einer E-Auto- oder Wallbox-Investition zuordnen würde (Suffix-Match auf den csv_suffix in den Felddefinitionen). Beim eigentlichen Import hätten sie sauber gelandet — die Vorschau wusste nur nichts davon. Jetzt prüft sie die gleiche Auto-Erkennung wie der Apply-Pfad und zeigt einen klaren Hinweis "X Investitions-Spalten automatisch erkannt". *(Dank an NongJoWo mit Test-CSV.)*
- **Datenchecker mahnt keine Batterie-Daten für Monate vor der Batterie-Installation an.** Wer eine PV-Anlage vor der Batterie hatte (typisch: PV 2021, Speicher 2022 oder später) bekam für jeden Vor-Anschaffungs-Monat eine Warnung "Batterie-Ladung nicht erfasst" — was per Definition nicht erfasst werden konnte. Der Datenchecker respektiert jetzt Anschaffungs- und Stilllegungsdatum pro Speicher. *(Dank an JanKgh.)*
- **Tagesverlaufsgrafik addiert Wallbox und E-Auto nicht mehr doppelt.** Wenn deine Wallbox und das E-Auto unabhängig in eedc angelegt sind und beide denselben Leistungs-Sensor nutzen (typisch bei "Wallbox misst Ladung am Stecker, E-Auto-App misst die gleiche Leistung von der anderen Seite"), wurden bisher beide getrennt im Tagesverlauf gestackt — Σ Verbrauch um die Fahrzeug-Ladung zu hoch. Backend dedupliziert jetzt automatisch: wenn zwei Investitionen dieselbe Entity teilen, wird die Wallbox bevorzugt, das E-Auto entfällt. Sauberer Weg bleibt: Fahrzeug-Investition öffnen → "Gehört zu Wallbox" → Wallbox auswählen — damit der bestehende parent-basierte Schutz greift. *(Dank an JanKgh mit Tooltip-Screenshot.)*
- **Vollzyklen pro Monat zeigt wieder einen runden Wert.** Im Cockpit → Speicher → "Vollzyklen pro Monat"-Diagramm zeigte der Tooltip Werte wie "10.5252891704708..." statt "10,5". Ein Edge-Case in der Tooltip-Komponente hat die Nachkommastellen-Vorgabe verschluckt, sobald keine Einheit dabei war. Behoben. Bonus: deutsches Komma-Trennzeichen wird in Chart-Tooltips jetzt durchgängig verwendet, auch wenn die Zahl ohne Einheit angezeigt wird. *(Dank an NongJoWo.)*

#### Was sich *nicht* ändert

- **Keine Funktionen verändert.** Reines Bugfix-Päckchen ohne neue Konzepte oder Architektur-Etappen.

---

### Tester-Bugfix-Päckchen *(v3.27.2)*

> 🪛 **Drei Anwender-gemeldete Bugs hintereinander erledigt.** Patch-Päckchen ohne neue Funktionen — repariert nur, was eine kaputte oder irreführende Anzeige produziert hat.

#### Was sich für dich ändert

- **Der „Daten exportieren"-Button funktioniert wieder.** Wer als Browser-Fehler „Failed to fetch" beim CSV-Export gesehen hat, war von einem stillen Backend-Crash betroffen: Sonderkosten oder sonstige Positionen, die irgendwann mal als Text (z. B. `"150,00"` mit Komma) statt als Zahl gespeichert wurden, haben den Export-Endpoint abrupt abbrechen lassen. Der Export verträgt jetzt sowohl klassische Zahlen als auch Komma-Schreibweise und fällt im Zweifel sicher auf 0 zurück, statt komplett zu kippen. *(Dank an rapahl für die scharfe Bug-Beschreibung mit Screenshot.)*
- **„Eigene Dateien" — Import-Vorschau mit klarerer Fehlermeldung und ohne Falsch-Alarm.** Wer im Mapping-Wizard E-Auto- oder Wallbox-spezifische Slots manuell zugeordnet hat (die sonst automatisch erkannt werden), bekam bisher die unverständliche Meldung „Keine gültigen Monatsdaten mit diesem Mapping gefunden". Die Vorschau akzeptiert diese Doppel-Zuordnung jetzt und sagt dir transparent: „X Spalte(n) als Investitions-Daten gemappt — werden beim Import automatisch zugeordnet". Falls es doch ein echtes Format-Problem ist (Datums-Format wird nicht erkannt oder Punkt/Komma vertauscht), nennt die Meldung die konkrete Verdachtsursache statt nur „prüfe Jahr/Monat". *(Dank an NongJoWo für das ausführliche Issue.)*
- **Monatsbericht → Finanzen: PV-Eigenverbrauch-Ersparnis ohne Doppelzählung der Wallbox-PV-Ladung.** Im T-Konto war der Posten „PV-Eigenverbrauch-Ersparnis" bisher zu hoch, weil die Wallbox-PV-Ladung sowohl dort als auch separat im Posten „Wallbox — PV-Ladung-Ersparnis" gerechnet wurde. Σ Haben war damit um diesen Betrag überhöht und das Monatsergebnis entsprechend zu optimistisch. Bei einer 150-kWh-Wallbox-PV-Ladung typische Korrektur ≈ 45 €/Monat nach unten. *(Dank an NongJoWo für den Hinweis mit Tooltip-Vergleich — ohne den wäre der Bug wahrscheinlich noch lange unter dem Radar geblieben.)*

#### Was sich *nicht* ändert

- **Keine Funktionen verändert.** Wer den Export nicht nutzt, kein Custom-Import macht und in den Monatsberichten keine Wallbox-PV-Ladung pflegt, merkt nichts vom Release.

---

### UX-Sprint und Power-Sensor-Bug *(v3.27.1)*

> 🪛 **Bugfix-Release zwischen den Etappen.** Bündelt UX-Quick-Wins aus dem detLAN-Cluster (Tab-Style einheitlich als Schaltfläche, kompakteres Cockpit-Banner, konsistente Komponenten-Reihenfolge mit Wärmepumpe vor Wallbox) und einen Datenintegritäts-Bug, den rcmcronny gemeldet hatte: Leistungs-Sensoren ließen sich versehentlich als kWh-Tageswert eintragen — die Live-Heute-Anzeige zeigte dann mal 0, mal 1000+ kWh.

#### Was sich für dich ändert

- **Power-Sensor schützt sich jetzt selbst.** Wer im Sensor-Mapping einen Leistungs-Sensor (Einheit W/kW) versehentlich in einen kWh-Slot wie „Netzbezug Tageswert" einträgt, bekommt im Wizard direkt eine Warnung „Einheit XXX passt nicht in einen kWh-Slot" mit Wegweiser auf den richtigen Slot („Live-Sensoren / Aktuelle Leistung"). Falls der Sensor schon eingetragen war: der Live-Heute-Pfad ignoriert ihn jetzt für die Tagessumme und rechnet stattdessen aus dem Wattverlauf — physikalisch korrekt. Vorher kam es bei dieser Konstellation zu unsinnigen Werten.
- **Tab-Leisten in Auswertungen, Aussichten, Community jetzt als Schaltflächen** statt Unterstrich. Konsistenter Look mit dem Sensor-Mapping-Wizard und der Cockpit-Sub-Navigation. Aktiver Tab in Akzentfarbe, inaktive in dezentem Grau — leichter erfassbar, gerade auf kleinen Bildschirmen.
- **Cockpit Top-Banner kompakter.** Das große Home-Icon ist weg, Anlagenname und kWp stehen jetzt inline statt zweizeilig. Das nutzlose Calendar-Icon vor dem Jahres-Filter ist auch weg — es war nicht klickbar (im Gegensatz zum Share-Button daneben), das war verwirrend.
- **Daten → Monatsdaten ohne Überschrift, Selektoren in einer Zeile.** Die „Monatsdaten"-Überschrift wiederholte den Hauptmenü-Titel — weg. Anlage-Selektor verschwindet automatisch, wenn du nur eine Anlage hast. Mehr Platz für die eigentlichen Daten.
- **„Erstellt mit eedc" jetzt auch in der kompakten Share-Variante.** Bisher war der Hinweis nur im ausführlichen Teilen-Text — jetzt konsistent in beiden, am Ende des Texts.
- **Wallbox vor E-Auto** in der Community-Übersicht („Stärken/Schwächen"-Reihen + Komponenten-Tab + Empty-State). Spiegelt den Anwender-Workflow: Ladeinfrastruktur vor Fahrzeug.
- **Wärmepumpe vor Wallbox** im Daten-Checker. Die Anomalie-Liste pro Komponente folgt jetzt einer einheitlichen Reihenfolge (Wechselrichter → PV-Module → Speicher → Balkonkraftwerk → Wärmepumpe → Wallbox → E-Auto → Sonstiges) statt der zufälligen DB-Reihenfolge.
- **Jahresübersicht in Community → PV-Ertrag absteigend** (neueste oben).
- **Wallbox-Card im Dark Mode hat wieder einen sichtbaren Rahmen.** Bei der Komponenten-Übersicht in Community → Statistiken war die Wallbox-Card im dunklen Modus rahmenlos (CSS-Build-Falle); jetzt sauber mit Cyan-Akzent wie die anderen Cards.
- **Performance-Profil Radar-Chart: Community-Linie jetzt in Amber statt Grau.** Die alte graue Linie verschmolz mit den grauen Gitterlinien des Charts — jetzt klar erkennbar.
- **Plural-Bug „1 Hinweise" / „1 Warnungen" gefixt.** Steht jetzt korrekt „1 Hinweis" / „1 Warnung".
- **Übernehmen-Knopf im Monatsabschluss-Wizard rückt neben das Eingabefeld** statt darüber — die Spinner-Pfeile am Number-Input sind dadurch nicht mehr verdeckt.
- **Doppeltes Info-Icon in Aussichten → Prognosen** entfernt.
- **Auto-Fill für die Ø-Außentemperatur im Monatsabschluss-Wizard.** Wenn das Feld leer ist und die Wetter-Daten verfügbar sind (Bright Sky oder Open-Meteo Archive), füllt eedc den Wert direkt vor — du musst ihn nur prüfen oder bewusst überschreiben.

#### Was sich *nicht* ändert

- **Funktionsumfang bleibt identisch.** Es ist ein Bugfix- und UX-Polish-Release — keine neue Architektur-Etappe, keine neuen Konzepte. Was du bisher gewohnt bist, funktioniert weiter wie zuvor.

→ [Auswertung → Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin) · [Cockpit](HANDBUCH_BEDIENUNG.md#2-cockpit--die-zeit-achse)

---

### Daten-Provenance & Reparatur-Werkbank *(v3.27.0)*

> 🛠 **Architektur-Etappe 3d sichtbar als zwei neue Anwender-Funktionen:** eine zentrale Reparatur-Werkbank ersetzt die verstreuten Schnellbuttons, und manuell gepflegte Werte werden jetzt automatisch vor Cloud-/Portal-Import geschützt. Dazu wurde unter der Haube eine Quellen-Hierarchie eingeführt, die jeder Schreiber respektieren muss — keine stillen Überschreibungen mehr.

#### Was sich für dich ändert

- **Reparatur-Werkbank** im Energieprofil unter „Datenverwaltung". Du wählst eine Operation (z. B. *Heute neu aggregieren*, *Vollbackfill*, *Cloud-Import-Werte zurücksetzen*) und siehst **vor** dem Klick auf „Anwenden" eine Vorschau-Tabelle mit jeder Feld-Änderung — gruppiert pro Datensatz, mit Sticky-Header. Erst der Bestätigungs-Knopf „N Änderungen anwenden" schreibt etwas. Der Vorgang lässt sich nach 30 Sekunden über einen Cancel-Knopf abbrechen, das Verlauf-Akkordeon zeigt, was du bisher angewendet hast inklusive Audit-Log-Counter. Die alten Schnellbuttons (Aggregat heute / Vollbackfill / etc.) bleiben als Wrapper bestehen — wer sie gewohnt ist, drückt sie einfach weiter.
- **Manuell gepflegte Werte überleben Cloud- oder Portal-Import.** Wer einen Wert im Monatsabschluss-Wizard eingetragen oder per CSV-Backup wiederhergestellt hat, war bisher der Willkür des nächsten Cloud-Apply ausgeliefert: ein „Überschreiben"-Klick im Wizard zog auch manuell gepflegte Werte mit. Ab v3.27.0 schützt eine Quellen-Hierarchie die manuellen Werte automatisch — der Cloud-Apply gibt anschließend zurück „X Felder durch manuelle Werte geschützt — Reset über Reparatur-Werkbank wenn gewollt". Du siehst also explizit, was nicht überschrieben wurde, und kannst es bewusst über die Reparatur-Werkbank zurücknehmen, falls du den Cloud-Wert doch willst.
- **Daten-Checker zeigt Provenance-Konflikte.** Wenn ein Cloud-Import versucht hätte, einen manuellen Wert zu überschreiben, und das blockiert wurde, taucht das in der Anlagen-Diagnose als neuer Befund `PROVENANCE_CONFLICT` auf. Hilft, Drift zwischen Cloud-Quelle und manueller Pflege zu sehen, bevor sie zu einer Vertrauensfrage wird.
- **Pool-Doppelzählung bei E-Auto + Wallbox im Cockpit + Monatsbericht weg.** Wer 1 E-Auto + 1 Wallbox erfasst hatte, sah teils E-Mob-PV-Anteil > 100 % (mathematisch unmöglich, aber Folge davon dass Vehicle und Loadpoint denselben Stromfluss aus zwei Perspektiven messen). Saubere Trennung pro Fahrzeug folgt erst mit Phase 2 des Wallbox/E-Auto-Konzepts (eigene Vehicle-Sensor-Zuordnung).

#### Was sich *nicht* ändert

- **Tagesgesamt-Werte und Heatmaps bleiben unverändert.** Die Etappe ist eine Architektur-Konsolidierung der Schreib-Pfade — sie aggregiert nicht neu und verwirft nichts. Nur die Schreib-Reihenfolge bei mehreren Quellen pro Feld ist jetzt explizit geregelt.
- **Manuelle Eingabe geht weiter wie bisher.** Du musst keine Reparatur-Werkbank öffnen, um einen Wert einzugeben — der Monatsabschluss-Wizard und das direkte Bearbeiten in der Anlagen-Sicht bleiben unverändert.
- **Bestandsdaten gehen nicht verloren.** Beim ersten App-Start nach Update werden vorhandene Werte einmalig als Quelle „Legacy unbekannt" markiert. Sie bleiben sichtbar und nutzbar; jeder neue Schreiber gewinnt automatisch gegen sie.
- **Cloud-Import-Buttons bleiben sichtbar und nutzbar.** Sie laden weiter Werte — die Hierarchie greift nur, wenn du an derselben Stelle bereits einen manuellen Wert hast. Bei leeren Feldern landet der Cloud-Wert wie zuvor direkt.

→ [Auswertung → Energieprofil → Datenverwaltung](HANDBUCH_EINSTELLUNGEN.md#52-energieprofil-pflege)

---

## v3.26.x — Wetter-Stratifizierung und Lernfaktor-Diagnose (Mai 2026)

### Architektur-Konsolidierung Etappe 3c — Konsistenz-Fixes unter der Haube *(v3.26.8)*

> 🧱 **Architektur-Etappe sichtbar nur als saubereres Verhalten.** Vier strukturelle Aufräum-Päckchen am Energieprofil-Datenpfad: Slot-Ausrichtung, Tagessumme HA-konform, Snapshot-Herkunft trackbar, Reaggregat-Modal mit klar getrennten Aktionen. Kein neuer Knopf, keine neuen Konzepte — die Selbst-Heilung aus v3.26.6 ist jetzt strukturell abgesichert statt heuristisch.

#### Was sich für dich ändert

- **WP-Kompressor-Starts-Heatmap wandert beim ersten Start um eine Stunde nach rechts — das ist Absicht, kein Bug.** Wer WP-Kompressor-Starts erfasst (seit v3.24.0 möglich), wird nach dem Update einmalig sehen, dass die gewohnte Stundenverteilung in der Heatmap um eine Spalte verschoben ist. Was vorher in Stunde 6 stand (Aktivität *zwischen* 06:00–07:00), steht ab jetzt in Stunde 7 — derselbe Wert, andere Spalte. Die Verschiebung gleicht den Counter-Pfad an die kWh-Heatmap an, die schon seit v3.20.0 die HA-übliche Backward-Konvention nutzt (Slot N = Aktivität *zwischen* (N−1):00 und N:00, [#144](https://github.com/supernova1963/eedc-homeassistant/issues/144)). Vorher waren beide Heatmaps eine Stunde gegeneinander verschoben — jetzt symmetrisch. **Tagessumme der Kompressor-Starts ändert sich nicht.** Die Migration läuft beim ersten App-Start einmalig und automatisch (idempotent über interne `migrations`-Tabelle), keine User-Aktion nötig.
- **eedc-Tagessummen für Komponenten-Energien entsprechen ab jetzt exakt dem HA Energy Dashboard.** Für Wallbox / WP / BKW / E-Auto / Speicher wird die Tageszahl ab jetzt aus Tagesanfang/Tagesende-Zählerdiff gerechnet — derselbe Pfad, den auch HA selbst nutzt. Bei normalen Anlagen ohne Sensor-Lücken praktisch identisch zur alten Stundensummen-Variante; bei Anlagen mit Sensor-Resets oder Spike-Korrekturen kann es geringfügig anders aussehen — und genau dort ist der neue Wert der konsistente. Greift für *neue* Aggregate (heute und morgen); historische Tagessummen bleiben unverändert, können aber bei Bedarf über den Reaggregate-Knopf pro Tag nachgezogen werden.
- **Reaggregate-Modal mit zwei klaren Aktions-Buttons.** Statt einem „Übernehmen"-Knopf zeigt das Vorschau-Modal jetzt *Snapshots neu holen + Tagesaggregat rechnen* (vollständiger Resnap) und *Nur neu rechnen* (wenn die Snapshots längst stimmen). Die Auto-Erkennung aus v3.26.6 macht den Default-Knopf vor — du kannst aber jetzt explizit überschreiben (z. B. nach Sensor-Tausch, wenn Snapshots ungeprüft erscheinen). Cancel-Knopf erscheint, wenn der Resnap länger als 30 Sekunden braucht.
- **Vorbereitung Daten-Herkunft sichtbar machen** (Schablone für Etappe 3d). Jeder gespeicherte Sensor-Schnappschuss trägt ab jetzt einen Quelle-Marker (HA-Statistics / MQTT-Inbound / MQTT-Live / Live-Fallback / Unknown für historische Snapshots). Sichtbar wird das später in der Datenverwaltungs-Seite — als Vorlage für Konflikt-Auflösung zwischen Cloud-Import, manueller Eingabe und Auto-Aggregation in Etappe 3d.

#### Was sich *nicht* ändert

- **Tagessumme der Kompressor-Starts bleibt unverändert** — die kommt aus einem eigenen Pfad, der schon vorher korrekt war (Tagesanfang/Tagesende-Counter-Diff). Nur die Stundenverteilung in der Heatmap wandert um eine Spalte.
- **Werte gehen nicht verloren.** Slot-Wert-Anzahl bleibt gleich; an Stellen, wo bei der neuen Konvention ein Snapshot-Boundary fehlt, wird ein Slot leer — an genau einer anderen Stelle als vorher (NULL-Slots wandern mit, die Anzahl bleibt).
- **Historische komponenten_kwh-Tagessummen werden nicht stillschweigend umgeschrieben.** Der Reaggregate-Knopf pro Tag liefert auf Wunsch den HA-konformen Boundary-Diff-Wert.
- **Resnap-Backend war seit v3.26.6 schon da.** Was neu ist, ist die UX-Trennung im Frontend — die `mit_resnap=true/false`-Auswahl gab es serverseitig schon.

→ [Auswertung → Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### UX-Bündel aus Forum-Beobachtungen *(v3.26.7)*

> ✨ **Vier kleine UX-Verbesserungen aus aktiven Tester-Anfragen, in einem Patch zusammengefasst.**
>
> - **Live-Heute Batterie-Pfeile** zeigen jetzt in dieselbe Richtung wie das HA Energy Dashboard: ▼ wenn Strom in den Speicher rein, ▲ wenn raus. Vorher umgekehrt (Tank-Metapher), das hat verwirrt. (#201)
> - **Schreibweise „eedc" durchgängig** (statt gemischt eedc/eedc), und **„Home Assistant Add-on" → „Home Assistant App"**, wo es um eedc selbst geht. HA-eigene Menü-Pfade („Einstellungen → Add-ons → ⋮") bleiben natürlich — das heißt in HA wirklich so. (#199)
> - **Redundante Seitentitel entfernt** im Cockpit, in Auswertungen, Aussichten, Live-Daten, Community-Vergleich und mehreren Einstellungs-Seiten. Da die Top-/Sub-Navigation immer sichtbar ist, war die zusätzliche `<h1>` direkt darunter eine reine Doppelung. Pages mit dynamischem Untertitel (Anlagenname etc.) bleiben unverändert. (#196)
>
> Alle drei UX-Punkte kommen aus detLAN-Feedback. Auch Ronnys gemeldete „Live-Netzbezug zu hoch"-Anomalie (#200) ist code-seitig bereits seit v3.26.6 gefixt — die Verifikation läuft.

### Hotfix: Wetter-Backfill schließt jetzt auch die letzten 5 Tage *(v3.26.4)*

> 🩹 **Hotfix wenige Stunden nach v3.26.3** — der „Wetter-Historie nachladen"-Button hat die letzten 5 Tage strukturell ausgelassen, weil Open-Meteo Archive sie wegen 2–5 Tage Reanalyse-Lag nicht hat. Per Designkommentar sollten diese Tage über den Live-Forecast-Pfad mitkommen, taten es aber nicht — also blieb die „5 Tage noch nicht geladen"-Meldung dauerhaft sichtbar und ein erneuter Klick lieferte „0 Stunden / 0 Tage geladen". Verständlich verwirrend.
>
> Jetzt holt der Backfill zwei Range-Calls: Open-Meteo Archive für ältere Tage, Open-Meteo Forecast (mit Reanalyse-Approximation für die Vergangenheit) für die jüngsten Tage. Der nächtliche Tagesabschluss-Aggregator (`aggregate_day`) verwendet denselben Routing-Cutoff. Damit ist die Lücke der letzten 5 Tage strukturell geschlossen — Empty-State-Ghost und „0 geladen" sollten nach einem Klick verschwinden.

→ [Aussichten → Prognosen-Vergleich](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Hotfix: Korrekturprofil-Skalar wirkt sofort, auch ohne Stundenprofile *(v3.26.3)*

> 🩹 **Hotfix wenige Stunden nach v3.26.2** — der Aggregator hat „Keine Day-Ahead-Snapshots im Zeitraum" zurückgemeldet, sobald das stündliche Day-Ahead-Profil (`pv_prognose_stundenprofil`, erst seit v3.26.0 mitgeschrieben) im Auswertungsfenster noch leer war. Bestehende Anlagen haben Tages-Prognose schon seit Monaten — die Skalar-Stufe hätte ab Tag 1 verfügbar sein müssen, war aber wegen meiner zu strikten Voraussetzung gesperrt. Damit fiel der Live-Pfad weiter auf den Legacy-Lernfaktor zurück, statt auf das neue Korrekturprofil.
>
> Jetzt schreibt der Aggregator den Skalar unabhängig vom Stundenprofil; Sonnenstand- und Wetter-Bins bleiben leer, solange die Stundenprofile reinwachsen — und füllen sich automatisch über die nächsten Wochen. Die Heatmap-Card erklärt das jetzt explizit, wenn nur die Skalar-Stufe vorhanden ist.

→ [Aussichten → Prognosen-Vergleich](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Päckchen 2: Stündliches Korrekturprofil scharf *(v3.26.2)*

> ✨ **Das stündliche Korrekturprofil aus dem Päckchen-1-Konzept ist jetzt produktiv.** Pro Stunde wird die OpenMeteo-Strahlung mit einem Faktor multipliziert, der von Sonnenstand (Azimut × Elevation) *und* Wetterklasse abhängt — also zum Beispiel "Süd-Mittag bei klarem Himmel" anders als "West-Nachmittag bei diffuser Bewölkung". Damit fängt die Live-Prognose Verschattungs- und Wetter-Asymmetrien strukturell ein, die ein einziger Anlagen-Skalar nicht trennen kann.

#### Was sich für dich ändert

- **Live-Strahlung wird pro Stunde individuell korrigiert.** Bisher wurde der Lernfaktor (z. B. ×0.97) gleichmäßig auf alle Stunden multipliziert. Ab v3.26.2 ermittelt eedc für jede Stunde Sonnenstand-Bin (10° × 10°) und Wetterklasse, und greift den Korrekturfaktor aus dem über die Anlage gelernten Profil. Effekt sichtbar im Live-Dashboard und in der Tagesrest-Prognose: Stunden mit Verschattung oder schwacher Wetterleistung kriegen einen passenderen Faktor als Stunden ohne.
- **Heatmap im Prognosen-Vergleich-Tab.** Eine neue Card zeigt das gelernte Korrekturprofil als Tabelle (Azimut horizontal, Elevation vertikal, Farbe = Faktor) — pro Wetterklasse umschaltbar plus Fallback-Sicht ohne Wetter-Achse. Macht sichtbar, welche Sonnenstand-Bereiche bei welcher Wetterlage über- oder unterschätzt werden.
- **Sanftverlauf für neue oder datenarme Anlagen.** Ein Sonnenstand-Bin braucht mindestens 10 Stunden Datenbestand, um produktiv genutzt zu werden (Stufe 1: Sonnenstand × Wetter), bzw. 15 Stunden ohne Wetter-Achse (Stufe 2). Reicht das nicht, fällt eedc automatisch auf den klassischen Skalar-Lernfaktor zurück — neue Anlagen merken zunächst nichts und bauen ihr Profil organisch auf.
- **Nightly Aggregator.** Das Profil wird täglich um 02:30 frisch gerechnet aus Day-Ahead-Snapshots + IST-Stunden + Wetter-Historie. Manuelles "Neu aggregieren" ist über den Button in der Heatmap-Card jederzeit möglich.

#### Was sich *nicht* ändert

- **Solcast-Spalte und alle bisherigen Cards bleiben unverändert.** Die Heatmap kommt additiv unter den vorhandenen Diagnose-Cards.
- **Anlage ohne Day-Ahead-Snapshots oder Koordinaten** → Aggregator wird übersprungen, Live-Pfad bleibt auf dem klassischen Skalar.
- **Tagesrest-Pfad konzeptionell wie bisher:** eedc fragt frische Forecasts und multipliziert mit dem Faktor — neu ist nur, dass der Faktor jetzt pro Stunde aus dem Profil kommt statt einem globalen Skalar.

→ [Aussichten → Prognosen-Vergleich](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Hotfix: Wetter-Backfill-Button erscheint jetzt zuverlässig *(v3.26.1)*

> 🩹 **Hotfix wenige Stunden nach v3.26.0** — der Empty-State mit dem "Wetter-Historie nachladen"-Button blieb auf vielen Anlagen unsichtbar, weil meine ursprüngliche Trigger-Bedingung an einem Datenfeld hing (`pv_prognose_stundenprofil` aka Day-Ahead-Snapshot), das auf länger laufenden Anlagen lückenhaft gefüllt ist. Damit war das Hauptfeature von v3.26.0 für viele praktisch unsichtbar. Jetzt erscheint der Button, sobald irgendwo in den letzten 90 Tagen Stunden ohne Wetter-Daten vorhanden sind — also überall.
>
> Wenn die Stratifizierungs-Tabelle nach dem Backfill leer bleibt, weil noch keine Day-Ahead-Stundenprofile gespeichert sind, sagt das die Card jetzt explizit — die nachgeladenen Wetter-Daten dienen dann als Vorbereitung für Päckchen 2.

→ [Aussichten → Prognosen-Vergleich](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Päckchen 1: Daten-Layer für stündliches Korrekturprofil *(v3.26.0)*

> ✨ **Vorbereitungs-Release für ein stündliches PV-Korrekturprofil mit Verschattungs- *und* Wetter-Dimension.** Päckchen 1 von zwei: legt die Datenbasis an, baut zwei neue Diagnose-Cards im Prognosen-Vergleich-Tab und verbessert die Lernfaktor-Berechnung statistisch — der Live-Pfad selbst bleibt unverändert. Päckchen 2 (das eigentliche stündliche Korrekturprofil mit Anwendung im Live-Dashboard) folgt nach einer Beobachtungs-Phase.

#### Was sich für dich ändert

- **Stündliches Wetter wird ab sofort mitgespeichert.** Bei jedem Tagesabschluss schreibt eedc zusätzlich Bewölkung (%), Niederschlag (mm) und WMO-Wettercode pro Stunde — kommt aus dem Open-Meteo-Aufruf, den eedc für die Strahlungs-Daten ohnehin macht. Kein neuer API-Call, kein Quota-Verbrauch.
- **Wetter-Historie nachladen (manuell anstoßbar).** Open-Meteo Archive bietet 2 Jahre Historie kostenlos. Wer den vollen Diagnose-Wert direkt sehen will, kann die Historie für seine Anlage einmalig nachladen lassen — ein Klick reicht (siehe Stratifizierungs-Card im Prognosen-Tab).
- **Lernfaktor — Doppel-Variante "O1+O2".** eedc rechnet den Anlage-Skalar (Verhältnis IST/Prognose) ab sofort *zusätzlich* mit zwei statistischen Verbesserungen aus: Trim-Mean (entfernt Ausreißer-Tage durch Sensor-Aussetzer) und Recency-Boost (gewichtet die letzten 30 Tage stärker). **Wichtig:** der Live-Pfad nutzt weiter den klassischen Faktor — die neue Variante läuft parallel und ist nur als Diagnose sichtbar. Erst nach mehrwöchiger Beobachtung wird entschieden, ob sie zum Default wird.
- **Zwei neue Cards im Prognosen-Vergleich-Tab.**
  - *Lernfaktor — Doppel-Variante O1+O2:* zeigt Live-Faktor (Legacy) und O1+O2-Faktor nebeneinander mit Δ-Anzeige. Macht sichtbar, ob die statistische Verbesserung stabil zum Legacy-Wert läuft (Δ &lt; 1 %) oder systematisch nach oben/unten zieht.
  - *Wetter-Stratifizierung:* zeigt MAE/MBE der Day-Ahead-Stundenprognose getrennt nach drei Wetter-Klassen — *klar*, *diffus*, *wechselhaft*. Erst dadurch wird sichtbar, ob die Prognose bei klarem Himmel super läuft und nur bei Schauer-Tagen abweicht (oder umgekehrt). Ohne diese Aufschlüsselung war ein einziger gemittelter Tagesfehler die einzige Sicht.

#### Was sich *nicht* ändert

- **Solcast-Spalte und Tab-Inhalte bleiben** — die Diagnose-Cards sind additiv, nichts wird entfernt oder neu sortiert.
- **Tagesrest-Prognose im Live-Dashboard** läuft genauso wie bisher: aktuelle Open-Meteo-Forecast × Lernfaktor (Legacy). Wird nicht durch die neue O12-Variante beeinflusst.
- **Ohne IST-Vergleich keine Stratifizierung.** Die Wetter-Stratifizierungs-Card erscheint erst, wenn eedc genug Tage mit gleichzeitiger Day-Ahead-Prognose und IST-Stundenwerten gefunden hat — typisch wenige Tage nach Aktivierung.

→ [Aussichten → Prognosen-Vergleich](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

---

## v3.25.x — Investitions-Parameter aufgeräumt (April–Mai 2026)

### Tab-Bildlaufleiste auf drei Seiten weg *(v3.25.23)*

> 🩹 **Kleine UI-Politur (#193 detLAN)** — Wer die Tab-Header-Zeile auf den Seiten **Auswertungen**, **Aussichten** und **Community** schmal hatte (Smartphone, geteiltes Browser-Fenster, HA Companion-App), sah unter den Tab-Buttons eine permanente graue Bildlaufleiste. Sie ist weg. Die Tabs lassen sich weiterhin horizontal wischen, scrollen oder per Touch/Wheel verschieben — die statische Scrollbar-Spur darunter ist nur kosmetisch entfernt.

→ [Auswertungen](HANDBUCH_BEDIENUNG.md#4-auswertungen--die-wie-achse) · [Aussichten](HANDBUCH_BEDIENUNG.md#25-aussicht)

### Vollbackfill nur noch additiv + Wärmepumpe-Strom-Splits + Monatsberichte-Scroll *(v3.25.22)*

> ✨ **Vier zusammengehörige Items aus drei Issues** — eines davon eine bewusste Architektur-Korrektur:
>
> - **„Vollbackfill" heißt jetzt „Energieprofil-Lücken nachfüllen" und ist immer additiv.** Die Checkbox „Bestehende Tage überschreiben" und die rote Empfehlungsbox sind weg. Hintergrund: der Überschreiben-Modus war ein Recovery-Tool für die alten Aggregations-Bugs (Off-by-one in den Stunden-Snapshots, Counter-Doppelzählung, Vortag-Boundary). Diese Bugs sind seit v3.25.20 alle gefixt — der Modus richtete inzwischen mehr Schaden an als er verhinderte: HA-LTS reicht in vielen Setups (Recorder-Purge, Sensor-Umbau) kürzer zurück als das gepflegte Profil; „löschen + überschreiben" hat dann Wochen oder Monate Historie unwiederbringlich gelöscht. Wer einen einzelnen Tag verzerrt findet, nutzt jetzt ausschließlich den Reload-Knopf in der Tagestabelle (mit Vorschau vor Übernahme — siehe v3.25.18). (#190)
> - **Vollbackfill-Banner sagt warum nicht alle Tage geschrieben wurden.** Bisher meldete der Erfolgs-Hinweis nur „X von Y Tagen geschrieben" — wer dann nur 79 % sah, dachte an Datenverlust. Tatsächlich wurden Tage ohne HA-Statistics-Werte stillschweigend übersprungen (Sensor existierte noch nicht, HA-Recorder war down). Das Banner zeigt jetzt explizit: „X Tage geschrieben · Y Tage ohne HA-Daten übersprungen · Z Tage bereits vorhanden". (#190 Klausnn)
> - **Monatsbericht: Wärmepumpe-Strom-Aufteilung Heizung/Warmwasser sichtbar.** Wer in der Wärmepumpe-Investition die getrennte Strommessung aktiviert hat, sieht im Monatsbericht jetzt unter „Stromverbrauch" zwei „davon"-Zeilen — Heizung und Warmwasser. Konsistent zur bereits vorhandenen Wärme-Aufteilung darunter. Anlagen ohne getrennte Messung sehen die Zeilen weiter nicht. (#191 rapahl, der war Ideengeber für die getrennte Strommessung)
> - **Monatsbericht: Scroll-Position bleibt beim Monatswechsel.** Wer die Wärmepumpe-Sektion aufgeschlagen hat und auf einen anderen Monat klickt, bleibt jetzt an der Wärmepumpe — die rechte Inhaltsspalte springt nicht mehr ungewollt an den Seitenanfang. Der Sprung an den Seitenanfang bei einem Wechsel des Hauptmenü-Punktes (Cockpit → Aussichten etc.) bleibt natürlich erhalten. (#182 detLAN-Folge zu v3.25.21)

→ [Daten → Energieprofil](HANDBUCH_EINSTELLUNGEN.md) · [Cockpit → Monatsberichte](HANDBUCH_BEDIENUNG.md#23-monat)

### Reihenfolge korrigiert + Stammdaten sortiert + Monatsberichte-Spalte bleibt stehen *(v3.25.21)*

> 🩹 **Drei Folge-Items zum gestrigen UX-Bündel** — direkt aus der detLAN-Rückmeldung zu v3.25.19/20:
>
> - **Reihenfolge korrigiert: Wärmepumpe wieder vor Wallbox/E-Auto.** v3.25.19 hatte das Cockpit-Banner-Bild aus #186 falsch gelesen und WB+EAuto vor die WP gestellt. Korrekt ist `PV-Anlage → Speicher → Wärmepumpe → Wallbox → E-Auto` (genau die Reihenfolge im Cockpit-Banner). Wirkt jetzt einheitlich auf Cockpit-Subtabs, Sensor-Mapping-Wizard, Statistik-Import, MQTT-/HA-Sensoren-Export — und neu auch auf **Stammdaten → Investitionen**, das bisher noch eine eigene alte Reihenfolge hatte.
> - **Stammdaten → Investitionen sortiert jetzt sinnvoll.** Innerhalb jeder Typ-Gruppe steht die neueste Anschaffung oben (nach Anschaffungsdatum absteigend). Investitionen ohne hinterlegtes Datum landen am Ende der jeweiligen Gruppe.
> - **Monatsberichte: linke Monats-Spalte bleibt jetzt wirklich stehen.** v3.25.13 hatte einen Wheel-Bubble-Bug behoben, das Verhalten beim Klick auf einen alten Monat blieb aber kaputt — die rechte Inhalts-Spalte verschob sich, ältere Monate (2023) waren ohne Umweg nicht erreichbar. Jetzt ist die Monats-Spalte ein eigener, oben klebender Scroll-Container — ältere Monate erreichst du per Wheel direkt in der Spalte, und die rechte Seite bleibt unverrückbar.
> - **Schreibweise „Gefahrene km"** statt „km gefahren" — wirkt einheitlich im Statistik-Import, in der E-Auto-Σ-Kachel und im Sensor-Mapping.

→ [Cockpit → Monatsberichte](HANDBUCH_BEDIENUNG.md#23-monat) · [Stammdaten → Investitionen](HANDBUCH_EINSTELLUNGEN.md)

### Daten-Checker: keine Fehlalarme mehr für Strompreis-Sensor und Dienstwagen-E-Autos *(v3.25.20)*

> 🩹 **Zwei Warnungen, die für viele Anwender keine waren** — nach Joachim-PN-Folge zu v3.25.19:
>
> - **Strompreis-Sensor wird nicht mehr als kWh-Counter geprüft.** Die Warnung „1 kWh-Sensor(en) nicht in HA-Long-Term-Statistics" mit Verweis auf `sensor.grid_price_monitor_average_price_today` (oder einen vergleichbaren Tibber-/aWATTar-/EPEX-Sensor) war ein Fehlalarm — der Strompreis ist ct/kWh, kein kumulativer Energiezähler. Wir lesen ihn nur live für die Tagesverlauf-Anzeige; ein fehlendes `state_class` ist hier irrelevant. Warnung verschwindet automatisch nach dem Update.
> - **Dienstwagen-E-Autos werden im „Energieprofil – Zähler-Abdeckung"-Check übersprungen.** Bisher meldete der Check „verbrauch_kwh oder ladung_kwh fehlt" auch für E-Autos, die als Dienstwagen markiert sind — bei einem Dienstwagen ist die Forderung aber sinnlos: kein PV-Bezug, keine Verbrauchsbilanz, keine ROI-Auswertung. Den Skip hatten wir schon in den ROI-Checks, aber im Abdeckungs-Check vergessen. Wer also ein E-Auto mit gesetzter „Dienstwagen"-Markierung hat, sieht die Warnung nicht mehr.

→ [Daten-Werkzeuge → Daten-Checker](HANDBUCH_EINSTELLUNGEN.md)

### UX-Konsistenz-Bündel: Cockpit-Reihenfolge, Statistik-Import-Lesbarkeit, Kompressor-KPI *(v3.25.19)*

> ✨ **Sichtbar an mehreren Stellen** — Sammlung kleiner Schliff-Items aus den Issues #185, #186, #187, #188 (detLAN + rapahl):
>
> - **Wallbox vor E-Auto vor Wärmepumpe** als globale Reihenfolge — wirkt auf Cockpit-Subtabs, HA-Sensoren-Export-Liste, Sensor-Mapping-Wizard, Statistik-Import. Wallbox+E-Auto bilden ein Paar (fest installierte Anschlussstelle + mobiler Verbraucher), Wärmepumpe folgt danach. (#187/2)
> - **Statistik-Import lesbar** — Basis-Felder erscheinen mit deutschen Labels („Einspeisung", „Netzbezug", „PV Erzeugung Gesamt") statt Backend-Schlüsseln (`einspeisung`, `netzbezug`, `pv_gesamt`). Kompressor-Starts heißen so statt `wp_starts_anzahl`. Investitions-Typen werden als „Wallbox" / „E-Auto" / „Wärmepumpe" angezeigt, nicht als Klein-Slugs. Monatsliste chronologisch absteigend (aktuellster Monat oben). (#187/1, #186/3)
> - **Cockpit-Übersicht** — Sektion „E-Auto & Wallbox" heißt jetzt „Wallbox & E-Auto", und die E-Auto-Komponenten erscheinen unter den Wallbox-Komponenten — konsistent zur globalen Reihenfolge. (#186/1)
> - **HA-Sensoren-Export → Verfügbare Sensoren** — Kategorien-Reihenfolge nach detLAN-Vorschlag: Anlage → Energie → Speicher → Investition (+ Komponenten-Detailkategorien) → Finanzen → Quoten → Umwelt → Status. (#186/4)
> - **Monatsbericht KPI-Kachel „Kompressor-Starts"** — zeigt jetzt die Monats-Summe groß und das Tages-Maximum klein im Subtitel — konsistent zu allen anderen Σ-Werten. (Vorher: Max groß, Σ klein.) (#185)
> - **Kraftstoff-Box bedingt** — Der Hinweis „Kraftstoffpreise nachpflegen" erscheint nur noch, wenn mindestens eine E-Auto-Investition gepflegt ist; sonst ist die Information für die Anlage irrelevant. Wirkt in **Daten → Monatsdaten** und in **Daten → Energieprofil**. (#188 rapahl)
> - **Sensor-Mapping „keine HA-Statistik"-Badge** — erscheint nur noch bei kumulativen kWh-Sensoren, wo eine Long-Term-Statistik tatsächlich gebraucht wird. Bei Live-Leistungs-Sensoren (W), SoC-Werten (%) oder Temperaturen (°C) ist der Badge weg — die werden direkt aus dem HA-State gelesen, da gibt es keine Statistik-Voraussetzung. (Joachim-PN nach Wattpilot-Mapping)

→ [Auswertungen → Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### „Tag neu aggregieren" mit Vorschau-Tabelle vor Übernahme *(v3.25.18)*

> 🩹 **User-sichtbare Reparatur** — Wer in **Einstellungen → Daten → Energieprofil** auf das Reload-Symbol eines Tages klickt, sieht ab sofort zuerst eine Vergleichstabelle: pro Stunde und Energiefluss (PV / Einspeisung / Bezug / …) eine Spalte „Alt" (was steht in der DB) und eine Spalte „Neu" (was käme jetzt aus Home Assistant). Erst nach „Übernehmen" werden die Werte tatsächlich überschrieben. Differenzen über 1 kWh sind fett markiert, kleinere Abweichungen orange — auf einen Blick sichtbar, ob die Reparatur sinnvoll ist oder ob HA selbst gerade Müll liefert.
>
> Außerdem zwei Bug-Fixes im Reparatur-Pfad: Stunde 0 hängt rechnerisch vom Snapshot des Vortags um 23:00 ab — der wurde bisher beim Reload **nicht** mit überschrieben, sodass ein alter, korrupter Vortags-Wert den Spike beliebig oft wieder produzieren konnte. Ab v3.25.18 wird er mitgenommen. Dazu ist ein zweiter, älterer Mechanismus entfernt, der bei Tagesreset-Zählern (utility_meter daily) gelegentlich den falschen Wert in die Snapshot-Tabelle geschrieben hat — das war die Wurzel des ursprünglichen Issue #184. Wer ältere Counter-Spikes in der Historie hat, kommt damit jetzt mit einem Klick + „Übernehmen" sauber durch.
>
> **Außerdem im Bündel** — drei kleine UX-Items aus dem detLAN-Pakt: Tagesdetail-Pfeile blättern bis einschließlich heute (rollierend aktualisiert, vorher endete bei gestern). Der `Lade…`-Hinweis am Datums-Picker erscheint nur noch, wenn der Fetch länger als 250 ms braucht — kein Aufploppen-und-Weg-Flash mehr. Reihenfolge im Sensor-Mapping-Wizard: Wallbox steht jetzt vor E-Auto (konsistent zum Cockpit, fest installierte Komponente vor mobilem Verbraucher).

→ [Auswertungen → Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### „Tag neu aggregieren" repariert prä-#184-Spikes jetzt wirklich *(v3.25.17)*

> 🩹 **User-sichtbare Reparatur** — Rainer hat nach v3.25.16 gemeldet, dass das Reparatur-Tool unter **Einstellungen → Daten → Energieprofil** den Counter-Spike vom 1. Mai nicht beseitigt, sondern nur „an den Tagesanfang verschoben" hat: PV plötzlich 1047 kW in Stunde 0:00, alle anderen Stunden ~0. Ursache war, dass das Reparatur-Tool nur Snapshots überschrieb, für die Home Assistant einen sauberen Wert liefert — wenn HA für einen Slot weiterhin `sum=NULL` zurückgibt (typisch nach HA-Restart, bevor `recompile_statistics` durchgelaufen ist), blieb der alte korrupte Snapshot stehen und der Spike kam aus den DB-Werten zurück.
>
> Ab v3.25.17: liefert HA für einen Slot `None`, wird der vorhandene Snapshot **gelöscht**. Die Aggregation sieht dann eine echte Lücke und überspringt die Stunde sauber, statt einen falschen Lifetime-Sprung als Stunden-Δ zu interpretieren. Der reguläre stündliche Snapshot-Job ist davon nicht betroffen — er behält sein defensives Verhalten, damit kein temporärer HA-Hänger einen frisch geschriebenen Slot wegnimmt.
>
> Wer noch einen alten Counter-Spike in der Historie hat: einmalig den betroffenen Tag unter **Einstellungen → Daten → Energieprofil** über das Reload-Symbol neu aggregieren — der Spike sollte danach weg sein (oder als Lücke sichtbar bleiben, falls HA für die Stunde wirklich keinen Wert mehr hat).

→ [Daten-Werkzeuge](HANDBUCH_EINSTELLUNGEN.md)

### WP-Kompressor-Starts: Σ Lebensdauer kommt direkt aus dem Hersteller-Sensor *(v3.25.16)*

> ⚠ **User-sichtbare Wert-Korrektur** — Nach v3.25.14 meldete detLAN, dass das Cockpit immer noch driftet (146 statt 134 Starts). Statt die Eichungs-Logik noch eine Runde nachzuschärfen, fliegt der ganze Selbstkalibrierungs-Mechanismus raus. Σ Lebensdauer im Cockpit zeigt ab sofort einfach das, was der Hersteller-Sensor sagt — keine Berechnung, keine Eichung, keine Drift-Möglichkeit. Wenn eedc im Lauf der Zeit weniger Tagesinkremente erfasst als der Hersteller intern hochzählt (z. B. wegen Sensor-Aktivierungs-Lücken), bleibt das zwischen den Anzeigen sichtbar: Cockpit zeigt die Hersteller-Wahrheit, Monatsbericht zeigt was eedc erfasst hat. Diagnose ohne versteckte Magic.

Bei reinen MQTT-Standalone-Setups ohne direkten HA-State-Zugriff fällt der Read auf die Statistics- bzw. den jüngsten Snapshot zurück — höchstens eine Stunde alt.

→ [Cockpit → Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Tagesdetail-Ansicht: Vor/Zurück-Pfeile zum Blättern *(v3.25.15)*

> ✨ **Sichtbar in Auswertungen → Energieprofil → Tagesdetail** — Neben dem Datums-Eingabefeld stehen jetzt links und rechts kleine Chevron-Buttons (`<` `>`) zum Blättern um einen Tag. Genau das, was die Monats-Ansicht schon hat — die beiden Tabs sind nun symmetrisch in der Bedienung. Der „nächster Tag"-Button wird automatisch deaktiviert, sobald gestern erreicht ist (heute hat noch keinen abgeschlossenen Energieprofil-Tag).

→ [Auswertungen → Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### WP-Kompressor-Starts: Σ Lebensdauer wächst nicht mehr im Tagesverlauf zu hoch *(v3.25.14)*

> ⚠ **User-sichtbare Wert-Korrektur** — Folgebefund zu v3.25.13: nach dem dortigen Wizard-Save-Fix beobachtete detLAN, dass die Σ-Lebensdauer-Anzeige im Lauf des Tages nach oben driftet — bei 7 realen Kompressor-Starts heute zeigte das Cockpit 136 statt 131. Ursache war keine fehlerhafte Sensor-Erfassung, sondern eine doppelte Buchhaltung des heutigen Tages: zum Save-Zeitpunkt floss er bereits in die Baseline-Berechnung ein, später dann nochmal in die Σ-Aggregation. Beide Stellen lasen den heutigen TagesZusammenfassung-Eintrag, der während des Tages aber noch instabil ist (Snapshot-Job läuft stündlich, der Tagesabschluss `morgen 00:00` existiert ja noch nicht).

Fix: heutiger Tag wird konsistent aus der TagesZusammenfassung-Aggregation ausgeschlossen, der heutige Verlauf kommt stattdessen aus einer Live-Hochrechnung (aktueller Hersteller-Counter minus Snapshot vom heutigen Tagesanfang). Σ Lebensdauer bleibt damit jederzeit synchron mit dem WP-Display, ohne im Lauf des Tages zu driften. Tooltip im Cockpit zerlegt die Anzeige jetzt in drei Anteile: Hersteller-Baseline + eedc abgeschlossene Tage + heute live. Gleicher Fix gilt auch für die „Aktueller Monat"-Ansicht.

Bei reinen MQTT-Standalone-Setups ohne direkten Live-State-Zugriff fehlt der heutige Anteil bis zum Tagesabschluss — das ist bewusst so, lieber konservativ als doppelt gezählt.

→ [Cockpit → Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Sensor-Zuordnung-Zusammenfassung: Großschreibung, Reihenfolge, Sensor-IDs nicht mehr abgeschnitten *(v3.25.14)*

> ✨ **Sichtbar im Sensor-Mapping-Wizard** — Der „Zusammenfassung"-Tab zeigte Investitions-Typen in Klammern als interne Schlüssel (`(e-auto)`, `(pv-module)`, `(speicher)`, `(waermepumpe)`, `(wallbox)`) statt als deutsche Bezeichnung. Feldnamen kamen ungekämmt aus den Backend-Schlüsseln: `pv erzeugung (kWh)`, `wp starts anzahl`, `km gefahren`. Auf breiten Bildschirmen wurde die Sensor-ID rechts trotzdem bei 200 Pixeln abgeschnitten — sichtbar als `…sensor.bat…`.

Behoben: Investitions-Typen jetzt mit deutschen Labels (`(E-Auto)`, `(PV-Module)`, `(Wärmepumpe)`, …), Feldnamen mit Akronym-Behandlung (`PV-Erzeugung (kWh)`, `Kompressor-Starts`, `Kilometer gefahren`), Investitions-Karten in fester Reihenfolge (PV → Wechselrichter → Speicher → BKW → WP → E-Auto → Wallbox → Sonstiges) statt API-Reihenfolge, und die Sensor-ID-Truncation greift nur noch auf schmalen Viewports — auf Desktop wird die volle ID angezeigt.

→ [Sensor-Zuordnung](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung)

### MQTT-Export: Kategorien mit deutschen Labels und passenden Icons *(v3.25.14)*

> ✨ **Sichtbar im HA-Sensor-Export-Tab** — Der „Verfügbare Sensoren"-Block listete mehrere Kategorien (Anlage, Quote, Investition, Speicher, Status, Wärmepumpe, E-Auto, Wallbox) als rohen Schlüssel mit Stecknadel-Icon, weil deren Mapping fehlte. Die Investitions-Sensoren-Kachel hatte das gleiche Problem in der Klammer; zusätzlich war die abgerundete Ecke der Karten beim Hover „defekt" — der Hintergrund schnitt über den Border.

Behoben: alle Kategorien haben jetzt deutsche Labels und sprechende Icons (Anlage 🏠, Quoten 📊, Investition 💼, Wärmepumpe 🔥, Speicher 🔋, E-Auto 🚗, Wallbox 🔌, Status ⚙️). Anzeige-Reihenfolge: Anlage zuerst, dann Auswertungs-Pyramide (Energie / Quoten / Finanzen / Umwelt), dann Investitions-Aspekte, Status zuletzt. Investitions-Sensoren-Block analog sortiert. Card-Border-Radius-Bug behoben.

→ [HA-Sensor-Export](HANDBUCH_EINSTELLUNGEN.md#63-mqtt-export)

### Wärmepumpe: „Heizenergie" → „Heizwärme" mit Tooltips elektrisch / thermisch *(v3.25.14)*

> ✨ **Sichtbar in der Monatsdaten-Eingabe** — In der Eingabemaske der WP-Monatsdaten wurde „Heizenergie" leicht mit „Stromverbrauch" verwechselt — beide klingen elektrisch. Wer in beiden Feldern denselben Wert eintrug (oder dachte, „Heizenergie" sei einfach der Strom), bekam einen COP von 1.0 angezeigt. Das ist der Verräter, aber für Erstnutzer nicht selbsterklärend.

Konsistent über alle Stellen umgestellt: das Eingabefeld heißt jetzt **„Heizwärme"** (nicht mehr „Heizenergie"), und unter jedem Eingabefeld steht ein erklärender Hinweis:

- **Stromverbrauch / Strom Heizen / Strom Warmwasser:** „Stromaufnahme … (elektrisch)"
- **Heizwärme:** „Abgegebene Heizwärme (thermisch) — COP = Heizwärme / Strom"
- **Warmwasser:** „Abgegebene Warmwasser-Wärme (thermisch)"

Wer beim Hovern über das Eingabefeld zusätzlich den HTML-Tooltip sehen möchte: derselbe Text steht auch dort. Der Backend-Schlüssel `heizenergie_kwh` und der CSV-Suffix `_Heizung_kWh` bleiben unverändert — bestehende CSV-Templates und Imports funktionieren weiter.

→ [Monatsdaten erfassen](HANDBUCH_BEDIENUNG.md#6-daten-erfassen-im-alltag)

### WP-Kompressor-Starts-Baseline bleibt nach Investitionen-Speichern erhalten *(v3.25.13)*

> ⚠ **User-sichtbare Wert-Korrektur** — Wer einen Kompressor-Starts-Sensor seiner Wärmepumpe gemappt hat und die im Sensor-Zuordnung-Wizard gesetzte Baseline (Σ aller Lebensdauer-Starts vor dem ersten Tag bei eedc) erleben möchte, hatte bisher folgendes Problem: jedes Schließen des Investitionen → Wärmepumpe-Dialogs mit „Speichern" — auch ohne irgendeine Datenänderung — setzte die Baseline auf `None` zurück. Cockpit → Wärmepumpe zeigte dann nur die Σ der eedc-Tagesdifferenzen (also die Starts seit Inbetriebnahme), nicht den korrekten `Baseline + Σ Tagesdifferenzen`-Lebensdauer-Wert.

Hintergrund: das Investitionen-Form sammelte beim Speichern nur die im Form sichtbaren Felder ein und sendete das als komplettes neues `parameter`-Objekt ans Backend. Wizard-only-Felder wie `wp_starts_anzahl_baseline`, die der Sensor-Zuordnung-Wizard direkt in `parameter` schreibt aber nirgendwo im Form sichtbar macht, fielen dadurch raus.

Der Fix mergt jetzt das `parameter`-Objekt mit dem bestehenden statt es zu ersetzen — Wizard-Keys bleiben erhalten. **Nach dem Update einmalig Sensor-Zuordnung → Speichern & Abschließen**, dann ist die Baseline neu gesetzt und bleibt von da an stabil.

→ [Cockpit → Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Mobile-Ansicht der Monatsberichte vollständig scrollbar *(v3.25.13)*

> ⚠ **Mobile-Sichtbar** — Wer die App auf einem Smartphone oder im DevTools-Mobile-Mode aufruft, kann jetzt mit aufgeklappter Energie-Bilanz auch die Sektionen darunter (Community-Vergleich, Speicher, Wärmepumpe, E-Mobilität, Balkonkraftwerk, Sonstiges) erreichen.

Vorher endete der Scroll-Bereich bei aufgeklappter Energie-Bilanz an der Finanzen-Sektion — alles darunter war zwar im DOM gerendert, aber außerhalb des Layout-Scroll-Bereichs. Auf Desktop war die Ansicht unbeeinflusst, weil dort der Sticky-Sidebar-Layout-Pfad greift.

→ [Cockpit → Monatsberichte](HANDBUCH_BEDIENUNG.md#23-monat)

### iOS-Smartphones / kleine Viewports: kein „Durchscrollen" mehr bis zur HA-Titelleiste *(v3.25.13)*

> ⚠ **Mobile-Sichtbar** — Auf iPhone SE und im HA-Companion-WebView konnte die eedc-App so weit nach oben gescrollt werden, dass unter dem Footer eine leere Fläche entstand und nur noch die HA-App-Titelleiste sichtbar blieb. Der eigentliche App-Inhalt war dann oberhalb des Sichtbereichs.

Ursache war ein Drift zwischen dem dynamischen Viewport-Layout-Container (`100dvh`) und dem Document-Root, das auf iOS und in DevTools-Mobile-Simulationen unter bestimmten Viewports unabhängig scrollen konnte. Der Layout-Wrapper ist jetzt der einzige Scroll-Owner — Document-Root wurde an die Viewport-Höhe gepinnt.

iPhone 11 und iPhone 16 Pro hatten den Drift in der Praxis nicht gezeigt, das Symptom war auf kleine Viewports beschränkt.

### Stundenwerte-Spike durch Counter-Sensor-Ungereimtheit gefixt *(v3.25.13)*

> ℹ️ **Folge-Patch zu v3.25.10/v3.25.11** — Verstärkt die Counter-Spike-Vermeidung bei Sensoren, die in HA-Statistics zeitweise keinen `sum`-Wert lieferten (typisch nach Restart). Der `get_value_at`-Pfad mischte in solchen Fällen `sum` und `state` aus aufeinanderfolgenden Slots, was extrem große oder kleine Stunden-Differenzen erzeugen konnte.

Wer in den letzten Tagen Counter-Spikes im Tagesprofil gesehen hatte, repariert sie wie in v3.25.11 beschrieben über den Daten-Checker und „Tag neu aggregieren". Neu auftretende Spikes durch dieses Pattern werden ab v3.25.13 nicht mehr produziert.

→ [Daten-Checker → Energieprofil-Plausibilität](HANDBUCH_DATEN_CHECKER.md)

### Wärmepumpe mit getrennter Strommessung: konsistente JAZ in allen Cockpits *(v3.25.13)*

> ⚠ **User-sichtbare Wert-Korrektur** — Wer im WP-Setup `getrennte_strommessung` aktiviert hat (Strom Heizen + Strom Warmwasser separat statt Sammel-Sensor), sieht in v3.25.13 in allen WP-Cockpits + Monatsbericht + ROI + HA-Export + PDF-Jahresbericht **denselben** JAZ-Wert.

Vorher las jede Stelle die Daten leicht unterschiedlich — manche summierten Heizen+Warmwasser, manche nutzten den alten Sammel-Sensor (sofern noch gemappt). Folge: leicht abweichende JAZ-Werte zwischen Cockpit Komponenten und Monatsbericht.

Ein neuer SoT-Helper `get_wp_strom_kwh` ist jetzt der einzige Lese-Pfad. Bei aktiver getrennter Messung wird der Sammel-Sensor ignoriert. Im Sensor-Zuordnung → Zusammenfassung-Schritt erscheint der alte Sammel-Sensor als „(obsolet)" mit Hinweis, dass er entfernt werden kann.

> ⚠ **Nachträglich richtiggestellt (September 2026):** Die beiden Sätze oben stimmen nicht mehr.
> Ein zugeordneter Gesamtzähler wird **nicht** ignoriert — er zählt, solange die getrennten
> Zähler *Strom Heizen* und *Strom Warmwasser* nicht **beide** gepflegt sind. Erst mit beiden ist
> ihre Summe der Verbrauch des Geräts, und dann bleibt der Gesamtzähler bewusst außen vor, damit
> dieselbe Kilowattstunde nicht zweimal zählt. Damals war das unauffällig, weil in der Regel
> beide Zähler zugleich eingerichtet wurden; wer nur einen hatte, verlor still seine Zahlen.
> Den Schritt „Sensor-Zuordnung → Zusammenfassung" gibt es außerdem nicht mehr — die Zuordnung
> steht heute unter *Einstellungen → Datenquellen*.

→ [Cockpit → Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Energiefluss-Tile: kleinere Optik-Korrekturen *(v3.25.13)*

Zwei Detail-Fixes im Live-Dashboard:

- **Sunset-/Alps-Hintergründe:** die Effekt-Layer (Sonnenstrahlen, Atmosphären-Bögen, Sterne, Aurora) ragten bisher in die abgerundeten Tile-Ecken hinein. Jetzt sauber an den Border-Radius geclippt.
- **Mittlere Fensterbreite (Notebook-Standard 1024–1280 px):** der Energiefluss zentrierte sich vertikal mit Lücken oberhalb und unterhalb, weil die Heute-Box rechts höher war als das SVG-Aspect-Ratio. Das Side-by-Side-Layout greift jetzt erst ab 1280 px Fensterbreite — im Notebook-Standard stapelt Heute-Box unter dem Energiefluss.

→ [Live-Dashboard → Energiefluss](HANDBUCH_BEDIENUNG.md#21-live)

### Sonstige Erträge im Monatsbericht-T-Konto sichtbar + Monatsergebnis korrigiert *(v3.25.11)*

> ⚠ **User-sichtbare Wert-Korrektur** — Wer Sonstige Erträge erfasst hat (z. B. AG-Erstattung beim Dienstwagen, THG-Quote, eingespielte Kostenrückerstattung), sieht nach diesem Update ein höheres Monatsergebnis und neue HABEN-Zeilen im T-Konto.

Bisher wurden im Monatsabschluss-Wizard erfasste Positionen vom Typ „Ertrag" auf der HABEN-Seite des T-Kontos im Monatsbericht nicht angezeigt und im Monatsergebnis ignoriert — bei E-Autos mit Dienstwagen-Flag wurde sogar der ganze Wirtschaftlichkeits-Block übersprungen, sodass weder die AG-Erstattung als Ertrag noch andere zugehörige Positionen sichtbar waren. Auf der SOLL-Seite tauchte zwar eine Aggregat-Zeile „Sonderkosten" (= Σ Ausgaben) auf, das Pendant für Erträge fehlte aber komplett. Im Monatsergebnis am Card-Header wurden die Ausgaben abgezogen, die Erträge aber nicht aufaddiert — wer also 35 € AG-Erstattung erfasst hatte, fand 35 € weniger in seinem Monatsergebnis als erwartet.

Jetzt wertet der Backend-Pfad `sonstige_positionen` typ-unabhängig pro Investition aus, das Frontend zeigt im T-Konto pro Investition eigene HABEN-Zeilen („Tiguan Hybrid — Sonstige Erträge 35,00 €") und SOLL-Zeilen („Tiguan Hybrid — Sonstige Ausgaben"). Das Monatsergebnis im Card-Header rechnet `Gesamt-Nettoertrag − Betriebskosten + Sonstige Netto`. Wer Erträge erfasst hat, sieht den korrekten Wert ab dem nächsten Cockpit-Aufruf — alte Monate werden automatisch neu berechnet, kein Eingriff nötig.

→ [Monatsabschluss → T-Konto](HANDBUCH_BEDIENUNG.md#23-monat)

### Pool-Doppelzählung Wallbox/E-Auto im Cockpit entschärft *(v3.25.11)*

> ⚠ **User-sichtbare Wert-Korrektur** — Wer sowohl eine Wallbox als auch ein E-Auto als getrennte Investitionen pflegt, sieht nach diesem Update niedrigere und realistischere Werte für „Ladung gesamt", „Verbrauch (kWh/100km)" und einen plausiblen PV-Anteil im E-Mobilitäts-Block der Monatsberichte.

Die Wallbox als Investitionstyp misst aus Loadpoint-Sicht (was am Stromanschluss raus geht), das E-Auto als Investitionstyp aus Vehicle-Sicht (was im Auto angekommen ist). Beide messen also denselben Stromfluss aus zwei Perspektiven. Bisher wurden die `ladung_kwh`-Werte beider Investitionen aufaddiert — bei einer Anlage mit 1 E-Auto + 1 Wallbox kam dadurch der Wert für „Ladung gesamt" doppelt so hoch wie real, und der `kWh/100km`-Wert ebenfalls. Bei ungleicher Pflege der zwei Eingabe-Quellen konnte der angezeigte PV-Anteil sogar über 100 % laufen — z. B. wenn die Wallbox einen hohen `ladung_pv_kwh`-Wert hat, das E-Auto aber nur einen kleinen `verbrauch_kwh`-Wert.

Als Übergangslösung nimmt eedc jetzt pro Feld die größere der beiden Quellen als Wahrheit (Loadpoint-Sicht ist üblicherweise inklusiv) und stellt sicher, dass der PV-Anteil mathematisch ≤ 100 % bleibt. Eine saubere Per-Fahrzeug-Trennung folgt mit der Phase 2 des [Wallbox/E-Auto-Datenarchitektur-Konzepts](https://github.com/supernova1963/eedc-homeassistant/blob/main/docs/KONZEPT-WALLBOX-EAUTO.md) — bis dahin bleibt die Cockpit-Gesamtübersicht und der HA-Statistics-/MQTT-Aggregator-Pfad bewusst auf der alten Pool-Logik (sichtbar als Drift-Möglichkeit zwischen Cockpit-Übersicht und Monatsbericht).

Bei Anlagen mit Dienstwagen + Privatauto an gemeinsamer Wallbox bleibt eine Restungenauigkeit: die `kWh/100km`-Berechnung dividiert die Wallbox-Lieferung (inkl. Dienstwagen-Strom) durch die Privat-km — der Wert ist nach diesem Update plausibler, aber noch nicht perfekt. Phase 2 löst das mit Vehicle-Sensoren pro Fahrzeug.

> ⚠ **Nachträglich richtiggestellt (September 2026):** Die Übergangslösung „pro Feld die größere Quelle“ ist abgelöst. Seit Juni 2026 bestimmt eine feste Regel die Heimlade-Quelle, und seit September 2026 folgt ihr auch die letzte Stelle mit der Größer-Regel, der laufende Monat in *Cockpit → Monat*. Heute ist die Wallbox die Summe aller Ladungen an ihr, jedes Auto mit eigener Messung trägt diese, der Rest der Wallbox geht an die Autos ohne eigene Messung — und ein Dienstwagen mit eigener Messung zählt dienstlich statt privat.

→ [Monatsbericht → E-Mobilität](HANDBUCH_BEDIENUNG.md#23-monat)

### Selbsthilfe gegen Counter-Spikes im Tagesprofil *(v3.25.11)*

> ℹ️ **Folge des Off-by-one-Fixes aus v3.25.10** — Der dort behobene Bug hat in seltenen Fällen unphysikalisch hohe Stundenwerte hinterlassen (z. B. ein PV-Spike von 2.384 kWh in einer Stunde statt der realistischen 5 kWh). Bestehende Snapshot-Werte werden vom Service-Bugfix selbst nicht repariert.

Drei aufeinander abgestimmte Selbsthilfe-Wege:

- **„Verlauf nachrechnen" mit Überschreiben** in der Datenverwaltung zieht jetzt vor dem Aggregat zusätzlich die SensorSnapshots des Bereichs frisch aus HA-Statistics — repariert verzerrte Stundenwerte in einem Schritt mit dem Tagesprofil-Aggregat. Bei deaktiviertem Überschreiben (Initial-Backfill) bleibt das Verhalten unverändert.
- **„Tag neu aggregieren"** (das grüne Reload-Symbol in der Tagesliste des Energieprofils) ruft vor dem Aggregat ebenfalls einen Resnap auf — ein Klick auf das Symbol heilt den ausgewählten Tag jetzt vollständig (Snapshots + Aggregate + Heatmap).
- **Daten-Checker erkennt Counter-Spikes selbst:** Neue Kategorie „Energieprofil-Plausibilität" prüft die letzten 30 Tage und meldet Stunden mit `pv_kw` oder `einspeisung_kw` über 1,5× der Anlagen-Spitzenleistung — eindeutig unphysikalisch. Die Detail-Meldung verlinkt direkt auf den Reparatur-Workflow.

Alte Tage älter als 14 Tage können nur in Hourly-Granularität repariert werden, weil HA selbst die 5-Min-Statistik nur ~10–14 Tage zurück bereithält.

→ [Daten-Checker → Energieprofil-Plausibilität](HANDBUCH_DATEN_CHECKER.md) | [Energieprofil → Tag neu aggregieren](HANDBUCH_EINSTELLUNGEN.md#52-energieprofil-pflege)

### Daten-Checker-Falsch-Warnung „Komponenten ohne kWh-Zähler-Abdeckung" für E-Autos *(v3.25.11)*

Wenn du einen Sensor für die Gesamt-Ladung deines E-Autos im Sensor-Mapping hinterlegt hattest, blieb trotzdem die Warnung „Komponenten ohne vollständige kWh-Zähler-Abdeckung" mit Hinweis `ladung_kwh` stehen. Hintergrund: Das E-Auto-Schema bietet im Wizard das Feld unter dem Schlüssel `verbrauch_kwh` an, der Daten-Checker prüfte aber hartcodiert auf `ladung_kwh` — ein Schlüssel, den du gar nicht zur Auswahl hattest. Andere Stellen im Code akzeptieren beide Schreibweisen.

Der Checker erkennt jetzt beide Schlüssel als korrekt gemappt. Wer einen Sensor hinterlegt hat, sieht den Befund nicht mehr.

→ [Daten-Checker → Energieprofil-Zähler-Abdeckung](HANDBUCH_DATEN_CHECKER.md)

### Off-by-one-Stunde-Bug in Counter-Snapshots behoben *(v3.25.10)*

> ⚠ **Stiller Bug seit v3.19** — Der Bug betrifft die Stundenwerte im Energieprofil (z. B. Tagesverlauf, Heatmap, 24h-Tabellen). Tagessummen und Monatswerte waren NICHT betroffen, weil sich die Verschiebung über 24 h ausmittelt.

Ein Lookup-Helfer in eedc's HA-Statistics-Service las den Zählerstand pro Stunde aus der falschen Zeile in HA's Statistik-Tabelle. HA's Konvention ist „last value of the period": die Zeile bei Stunde 11 enthält den Zählerstand AM ENDE der Stunde, also um 12:00 Uhr — wir lasen aber denselben Wert für Stunde 12. Konsequenz: alle Stunden-Werte im Tagesverlauf seit v3.19 (Snapshot-Rework Oktober 2025) waren systematisch um eine Stunde nach hinten verschoben. Bei einer Anlage mit z. B. 9 kWh PV-Erzeugung in der Stunde 11–12 hat eedc diese 9 kWh stattdessen unter „Stunde 12" verbucht — die Tagessumme war richtig, aber die Stundenposition falsch.

Verursacht wurde der Bug durch eine Fehlinterpretation von HA's API-Konvention; maskiert wurde er einerseits dadurch, dass Tagessummen unbeeinflusst sind, andererseits durch HA-Latenz beim hourly-Snapshot-Job (der zufällig oft den korrekten Vorgänger-Slot las, weil die aktuelle Stunde noch nicht finalisiert war). Mit der Phase-1-Erprobung der 5-Min-Snapshots auf Winterborn 2026-05-01 wurde die Diskrepanz erstmals systematisch sichtbar: HA Energy Dashboard zeigte 8,9 kWh für Stunde 11–12, eedc zeigte 10,1 kWh.

**Was du tun kannst:** Nichts — der Fix wirkt automatisch ab dem nächsten Snapshot. Wer die Vergangenheit korrigieren will, kann den neuen Resnap-Endpoint `POST /api/diagnostics/resnap-snapshots?days=7` aufrufen (regeneriert die letzten 7 Tage). Für Tage älter als 14 Tage steht nur die Hourly-Korrektur zur Verfügung; die 5-Min-Granularität limitiert HA selbst auf ~10–14 Tage. Der reguläre `Vollbackfill aus HA Statistics` (Datenverwaltung) bleibt unverändert nutzbar — dieser nutzt eine andere Quelle (mean-Werte) und war vom Bug nicht betroffen.

→ [Energieprofil-Auswertung](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### Drift-Audit-Initiative abgeschlossen *(als Teil von v3.25.10 ausgeliefert)*

> ℹ️ **Versionssprung 3.25.8 → 3.25.10 ist beabsichtigt:** Die hier beschriebenen Drift-Audit-Bündel-G-Änderungen waren ursprünglich für v3.25.9 vorgesehen. Während der CHANGELOG schon stand, wurde der Off-by-one-Bug entdeckt — beide Pakete sind unter Tag `v3.25.10` zusammen ausgeliefert worden, statt zwei Releases im Minutenabstand zu schießen. Es gibt also kein Tag `v3.25.9` im Repository.

Letzter Bündel der Aufräum-Aktion, die mit #178 ([Werte-Drift bei der Wärmepumpe](https://github.com/supernova1963/eedc-homeassistant/issues/178)) startete. Insgesamt wurden 16 Drift-Stellen in 6 Domänen identifiziert und in v3.25.7–v3.25.10 abgearbeitet. Dieses Bündel hat **keine User-sichtbare Werte-Wirkung** — es konsolidiert nur intern Daten in der Datenbank auf einheitliche Schlüssel und ersetzt 23 verstreute Doppel-Read-Stellen im Code durch fünf zentrale Helper. Die DB-Migration läuft beim Add-on-Start einmalig automatisch durch.

> ⚠ **Nachträglich richtiggestellt (September 2026):** „Keine User-sichtbare Werte-Wirkung“ traf für das E-Auto nicht zu. Dort war das Feld „Verbrauch“ kein alter Name der Ladung, sondern der **Fahrverbrauch** — die Startroutine hat ihn seit Mai 2026 bei jedem Start in eine Heimladung umgebucht und den Verbrauch gelöscht, die kWh/100 km verloren ihren Messwert. Seit September 2026 passiert das nicht mehr; Umbuchungen seit dem 09.05.2026 werden einmalig zurückgenommen, frühere bleiben stehen, weil sie von echten alten Ladungen nicht zu unterscheiden sind. Unauffällig war es, weil ein Fahrverbrauch als Ladung plausibel aussieht.

Hintergrund: bei mehreren früheren Schema-Wechseln blieben Code-Stellen mit Doppel-Reads der Form `data.get("alt", 0) or data.get("neu", 0)` als Sicherheitsnetz zurück. Gleichzeitig waren in der DB beide Schlüssel-Versionen parallel vorhanden. Beides wurde jetzt vereinheitlicht — bei künftigen Schema-Änderungen muss nur noch eine zentrale Stelle gepflegt werden.

### Speicher- und V2H-Ersparnis im Aussichten-Tab konsistent zur Detail-Ansicht *(v3.25.8)*

> ⚠ **User-sichtbarer Wert-Sprung** — Wer den Aussichten-Tab als Referenz für Speicher-Ersparnis nutzt, wird nach diesem Update einen ~25 % niedrigeren Wert sehen. Das ist eine Korrektur, kein Verlust.

Bisher rechneten Aussichten und Investitionen-Detail die Speicher-Ersparnis mit unterschiedlichen Formeln: Aussichten nahm den vollen Bezugspreis (`Entladung × 30 ct`), die Detail-Ansicht den Spread zwischen Bezug und Einspeisevergütung (`Entladung × (30 − 8) ct`). Bei einer Anlage mit 2.000 kWh Speicher-Durchsatz/Jahr ergab das 600 € (Aussichten) gegen 440 € (Detail) — für dieselbe Anlage.

Korrekt ist das Spread-Modell, weil der gespeicherte Strom ohne Speicher als Einspeisung Vergütung erwirtschaftet hätte — nur die Differenz ist echter Netto-Gewinn. Aussichten ist jetzt darauf umgestellt; alle Tabs zeigen denselben Wert. Gleiche Logik gilt für V2H (E-Auto-Rückspeisung ins Haus).

Im Speicher-Dashboard war außerdem das Formel-Label ungenau („Ersparnis = Entladung × Strompreis") — passt jetzt zur tatsächlichen Berechnung.

→ [Aussichten-Tab](HANDBUCH_BEDIENUNG.md#25-aussicht) | [Speicher-Dashboard](HANDBUCH_BEDIENUNG.md#33-speicher)

### Cockpit-E-Auto-Ersparnis liest jetzt deine gepflegten Werte *(v3.25.8)*

Cockpit → Übersicht und Cockpit → Monatsberichte hatten bisher 7 L/100 km Vergleichsverbrauch und 1,80 €/L Benzinpreis hartcodiert — selbst wenn du im E-Auto-Formular andere Werte hinterlegt hattest, wurden die ignoriert. Aussichten und PDF haben deine Eingaben schon respektiert; Cockpit zog deshalb 7–9 % höhere Ersparnis-Werte. Jetzt rufen alle Stellen denselben Helper auf, kanonische Defaults sind 7,5 L/100 km und 1,65 €/L (entspricht den Voreinstellungen im Formular).

→ [Investitionen pflegen → E-Auto](HANDBUCH_EINSTELLUNGEN.md#3-komponenten)

### Drei stille Datenfehler bei Anlagen mit historischem Backfill behoben *(v3.25.8)*

Wenn du via CSV-Import oder HA-LTS-Backfill Daten geladen hast, die zeitlich vor dem Anschaffungsdatum einer Komponente liegen (z. B. WP-Daten ab Januar, obwohl die WP erst im April installiert wurde), wurden diese Vor-Daten in drei Endpoints fälschlich mitberechnet:

- **Cockpit → Prognose** (Vergleich Soll-PV/Ist-PV) — falls PV-Module mid-year angeschafft wurden
- **HA-Sensor-Export** (z. B. `eedc_wp_ersparnis_euro`) — falls WP/Speicher mid-year angeschafft wurden
- **Community-Server-Submission** — gleicher Effekt; bei betroffenen Anlagen wurden Vor-Anschaffungs-Werte als Anlage-Beitrag hochgeladen

Alle drei greifen jetzt auf den gleichen Anschaffungsdatum-Filter zu, der seit v3.23.1 in Cockpit-Übersicht/Auswertungen aktiv ist. Wenn du betroffen warst, normalisiert sich dein Wert beim nächsten Cockpit-Aufruf bzw. nächster Community-Submission automatisch.

### Hintergrund: Drift-Audit-Initiative

Der WP-Ersparnis-Bug aus #178 (v3.25.7) hat eine systematische Inventur aller Investitions-Berechnungen ausgelöst. 16 Drifts in 6 Domänen identifiziert. v3.25.8 schließt davon 5 Bündel; eine weitere Folge-Version macht den Rest (vereinheitlichte Reader für die JSON-Felder im `verbrauch_daten`-Speicher mit Datenbank-Migration). Was davon bei dir ankommt, steht in den Einträgen zu v3.25.8 und den Folgeversionen — eine gesonderte Inventur-Datei gibt es im Repository nicht (der frühere Verweis auf `docs/drafts/…` ging ins Leere: Entwurfs-Notizen sind nicht Teil der Auslieferung).

### Wärmepumpe: Ersparnis-Anzeige in allen vier Tabs konsistent *(v3.25.7)*

Vor v3.25.7 zeigten Cockpit → Monatsberichte, Cockpit → Übersicht, Cockpit → Wärmepumpe und Auswertungen → Komponenten teils unterschiedliche WP-Ersparnis-Werte für dieselbe Anlage (z. B. 7 € / 61 € / 77 € / 61 €). Ursache: vier Code-Pfade mit unterschiedlichen hartcodierten Defaults und teils falschen Param-Keys, sodass gepflegte Werte für „alter Heizungspreis" oder „alter Energieträger" stillschweigend ignoriert wurden. Jetzt rufen alle vier denselben Helper auf — der Wert ist konsistent. Issue [#178](https://github.com/supernova1963/eedc-homeassistant/issues/178), detLAN-Bericht.

→ [Cockpit-Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Wärmepumpe: Hersteller-Lebensdauer-Counter im Cockpit *(v3.25.3)*

Wärmepumpen-Hersteller wie Nibe oder Viessmann liefern einen Counter „Kompressor-Starts gesamt" — die echte Lebensdauer-Zahl ab Werks-Inbetriebnahme, oft 4-stellig im Auslieferungszustand. eedc zählt seit v3.24.0 selbst über Snapshot-Differenzen — das hat den 4-stelligen Sockel aber nicht abgebildet, sodass das WP-Cockpit unter „Σ Kompressor-Starts" eine viel zu kleine Zahl zeigte (z. B. 87 statt 5.234). Beim nächsten Speichern im Sensor-Mapping-Wizard eicht eedc die Hersteller-Baseline jetzt einmalig (`baseline = sensor.gesamt − Σ eedc-Tagesdifferenzen seit Anschaffung`) und addiert sie beim Anzeigen wieder dazu. Der Tooltip auf der Kachel zeigt die Zerlegung Hersteller-Baseline + eedc-seit-Aktivierung + höchste Tagessumme. Selbstkorrigierend bei jedem Wizard-Rerun. Issue [#173](https://github.com/supernova1963/eedc-homeassistant/issues/173), detLAN-Vorschlag.

→ [Bedienung §3.6 Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Auf-/Zuklappen + Sortierung jetzt in allen Cockpit-Dashboards *(v3.25.3)*

Die seit v3.21.0 im Auswertungs-Tab vorhandene Mechanik zum Einklappen einzelner Sektionen und zum Drag-and-Drop-Umsortieren ist jetzt auch in den Dashboards Cockpit → PV-Anlage, Cockpit → Wärmepumpe und Monatsabschluss aktiv. Reihenfolge wird pro Anlage gespeichert (ein User mit zwei Anlagen kann sie unterschiedlich anordnen). Verhalten ist 1:1 identisch zur Auswertungs-Implementierung, nur jetzt überall verfügbar. Issue [#175](https://github.com/supernova1963/eedc-homeassistant/issues/175), detLAN-Vorschlag.

→ [Bedienung §3 Cockpit](HANDBUCH_BEDIENUNG.md#3-komponenten--die-was-achse)

### WP-Kompressor-Starts: Slot 23:00 + Tageswerte rückwirkend reparieren *(v3.25.2)*

Bei Wärmepumpen mit Kompressor-Starts-Sensor ohne `state_class` (typisch lokale Nibe/Viessmann-Integration) fehlte regelmäßig der Stunden-Slot 23:00 im Tagesdetail, und derselbe Tag tauchte im Cockpit-WP / Monatsbericht nicht in der Aggregat-Sicht auf. Beide Effekte hatten dieselbe Wurzel: ein verlorener Modul-Import in der Live-Vorab-Erfassung kurz vor Mitternacht ließ den 00:00-Snapshot still ausfallen — und der wird sowohl für die Stunde 23:00 als auch für den Tages-Counter gebraucht. Behoben. Künftige Tage werden sauber erfasst; für die offenen Vortage hilft *Auswertung → Energieprofil → Datenverwaltung → Verlauf nachrechnen* (oder Per-Tag-Reaggregation), weil HA die fehlenden LTS-Einträge inzwischen nachgepflegt hat. Issue [#136](https://github.com/supernova1963/eedc-homeassistant/issues/136), detLAN-Beobachtung.

### PV-Cockpit: Module + Speicher nebeneinander statt untereinander *(v3.25.2)*

Innerhalb der Wechselrichter-Karte unter „Cockpit → PV-Anlage → PV-Komponenten" werden Module und Speicher jetzt nebeneinander in zwei Spalten dargestellt (Desktop) — auf Smartphone-Breite weiterhin gestapelt. Wirkt für typische Anlagen-Konfigurationen ausgewogener als das vertikale Layout aus v3.24.6. Issue [#172](https://github.com/supernova1963/eedc-homeassistant/issues/172), detLAN-Mockup.

→ [Bedienung §3.4 PV-Anlage](HANDBUCH_BEDIENUNG.md#32-pv-anlage)

### Hilfe-Seite: Inhaltsverzeichnis-Links und Browser-Zurück funktionieren wieder *(v3.25.1)*

In der seit v3.24.2 verfügbaren In-App-Hilfe sprangen Klicks auf die Inhaltsverzeichnis-Einträge (z. B. „2. Installation" am Anfang von *Teil I: Installation & Einrichtung*) aus der Hilfe-Seite heraus statt zur Sektion zu scrollen — die Hilfe-Seite verschwand komplett. Das war ein technischer Konflikt zwischen den Anker-Links im TOC und der App-internen Navigation. Behoben: Inhaltsverzeichnisse, Querverweise zwischen Hilfe-Dokumenten und der Browser-Zurück-Knopf funktionieren jetzt erwartungsgemäß. Rainer-PN.

→ [Bedienung §9 Hilfe](HANDBUCH_BEDIENUNG.md#7-hilfe-in-der-app)

### Mehrere ROI- und Aussichten-Werte rechnen jetzt mit deinen tatsächlichen Eingaben *(v3.25.0)*

Hinter den Kulissen war das `parameter`-JSON, in dem Investitionen ihre typ-spezifischen Detail-Daten halten (z. B. Speicher-Kapazität, V2H-Aktivierung, E-Auto-Fahrleistung), zwischen Form/Wizard und Backend-Lese-Code an mehreren Stellen auseinandergedriftet. Eine Vollinventur hat 7 Bugs zutage gefördert, in denen das Backend Schlüssel las, die Form/Wizard nie geschrieben haben — d. h. deine Eingaben wurden stillschweigend durch Default-Werte ersetzt. Konkret:

- **V2H** (E-Auto Vehicle-to-Home) war im Aussichten-Tab, in der Live-Komponenten-Erkennung und im E-Auto-ROI tot — der Haken im Formular hatte dort keine Wirkung.
- **Arbitrage** (Speicher) war im ROI tot — Aktivierung im Formular wurde ignoriert. Im Speicher-Dashboard funktionierte sie korrekt.
- **Wallbox-Leistung** im Wallbox-Dashboard und im Community-Datensatz zeigte immer 11 kW, unabhängig vom eingegebenen Wert.
- **E-Auto Jahresfahrleistung / PV-Ladeanteil / Vergleichsverbrauch** wurden im ROI nicht berücksichtigt — der ROI rechnete mit 15 000 km, 60 % bzw. 7,0 L/100 km, egal was im Formular stand.
- **WP „Alter Heizungspreis"** hatte je nach Tab unterschiedliche Default-Werte (10 vs. 12 ct/kWh) → unterschiedliche Ersparnis-Anzeigen für denselben Zustand.
- **WP „Getrennte Strommessung"**: ein subtiler String-vs-Boolean-Fehler ließ den Schalter nicht ausgehen, wenn man ihn von „aktiv" zurücksetzte.

Eine einmalige DB-Migration räumt die Drift in deiner bestehenden Datenbank automatisch auf. **Sichtbare Auswirkung für dich:** Wenn du eine der oben genannten Optionen aktiviert oder eingegeben hattest, siehst du ab v3.25.0 plötzlich neue Werte im ROI, im Aussichten-Tab und im Wallbox-Dashboard. Die alten Werte waren Default-Anzeigen, nicht deine Werte.

→ [Bedienung §3 Cockpit](HANDBUCH_BEDIENUNG.md#3-komponenten--die-was-achse) · [Bedienung §7 Aussichten](HANDBUCH_BEDIENUNG.md#25-aussicht)

---

## v3.24.x — In-App-Hilfe & WP-Kompressor-Starts (April 2026)

### PV-Cockpit: Speicher-Kapazität wieder sichtbar + getrennte Sub-Boxen *(v3.24.6)*

Im „Cockpit → PV-Anlage → PV-Komponenten"-Block las das Frontend die Speicher-Kapazität unter dem falschen Schlüssel — gepflegte Daten waren da, blieben aber unsichtbar. Behoben. Zusätzlich werden Module und Speicher jetzt in eigenen, beschrifteten Sub-Sektionen innerhalb der Wechselrichter-Karte dargestellt (statt in einem gemischten Grid), und Speicher ohne Wechselrichter-Zuordnung tauchen in einem separaten Block am Ende auf statt stillschweigend zu verschwinden. Issue [#172](https://github.com/supernova1963/eedc-homeassistant/issues/172).

→ [Bedienung §3.4 PV-Anlage](HANDBUCH_BEDIENUNG.md#32-pv-anlage)

### Diese Seite — „Was ist neu" als Pull-Variante *(v3.24.5)*

Die Seite, die du gerade liest. Statt eines Banner-Pop-ups nach Update gibt es einen festen Eintrag in der Hilfe-Sidebar: wer wissen will, was neu ist, schaut hier rein. HA-Add-on-Nutzer sehen den Changelog ohnehin schon im Add-on-Store, GitHub-Releases haben einen eigenen — kein Bedarf für eine dritte Stimme. Discussion [#130](https://github.com/supernova1963/eedc-homeassistant/discussions/130) Folge-Wunsch von Safi105.

### In-App-Hilfe-Seite *(v3.24.2)*

Das Benutzerhandbuch ist jetzt direkt in eedc verfügbar — ohne Browser-Wechsel und ohne Ingress-Login-Probleme in der HA-Companion-App. Acht kuratierte Dokumente in drei Kategorien (*Einstieg* / *Handbuch* / *Referenz*), Sidebar am Desktop, Dropdown auf dem Smartphone. URL-Parameter `?doc=<slug>` macht Direktlinks teilbar (z. B. `?doc=bedienung#7-aussichten-prognosen`). Discussion [#130](https://github.com/supernova1963/eedc-homeassistant/discussions/130).

→ [Bedienung §9 Hilfe](HANDBUCH_BEDIENUNG.md#7-hilfe-in-der-app)

### Wärmepumpe: Kompressor-Starts als Verschleiß- und Auslegungs-Indikator *(v3.24.0 Counter / v3.24.4 Tiles)*

Optionaler Total-Increasing-Sensor im Sensor-Mapping erfasst die Kompressor-Starts der Wärmepumpe (z. B. aus der lokalen „Nibe Heat Pump"-Integration). Cockpit → Monatsberichte zeigt die höchste Tagessumme des Monats als Verschleiß-Indikator („wie heftig hat die WP an ihrem schlechtesten Tag getaktet"), Cockpit → Wärmepumpe zeigt die Σ Starts seit Anschaffung als Auslegungs-Indikator. Stunden-/Tages-Detail in der Energieprofil-Tabelle. Issue [#136](https://github.com/supernova1963/eedc-homeassistant/issues/136), [#169](https://github.com/supernova1963/eedc-homeassistant/issues/169).

→ [Sensor-Referenz §4](SENSOR-REFERENZ.md) · [Bedienung §3.6 Wärmepumpe](HANDBUCH_BEDIENUNG.md#34-wärmepumpe)

### Sensor-Mapping: Sensoren ohne HA-Statistics sichtbar machen *(v3.24.1)*

Sensoren ohne `state_class` (z. B. Nibe-Roh-Counter) lassen sich jetzt über einen Fallback-Link „Alle Sensoren ohne Filter anzeigen" auswählen. Die Auswahl wird mit einem amber-farbenen **„ohne Statistik"**-Badge markiert. Begleitend prüft der Daten-Checker eine neue Kategorie *Sensor-Mapping HA-Statistics* — kWh-Felder ohne LTS sind kritisch (Korrektur-Werkzeuge greifen nicht), Counter-Felder unproblematisch. Damit ist der Sensor-Mapping-Wizard auch für nicht-Standard-Integrationen nutzbar.

→ [Einstellungen §3 Sensor-Mapping](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung) · [Einstellungen §8 Daten-Checker](HANDBUCH_EINSTELLUNGEN.md#53-daten-checker)

### state_class-Hinweise auf den richtigen Hebel umgestellt *(v3.24.3)*

Im Wizard-Banner und Daten-Checker-Hinweisen stand bisher „vergangene Tage bleiben leer" — das passiert aber auch mit `customize.yaml`-Korrektur, weil HA Long-Term-Statistics erst ab Aktivierung persistiert. Der relevante Hebel im Betrieb ist: ohne `state_class` greifen die **Korrektur-Werkzeuge in der Datenverwaltung** nicht — Vollbackfill, „Verlauf nachrechnen" und Per-Tag-Reaggregation lesen alle aus HA's LTS. Texte und Daten-Checker-Severity entsprechend angepasst.

---

## v3.23.x — Cockpit-Harmonisierung & Diagnose-Werkzeuge (April 2026)

### Cockpit: Reihenfolge umsortiert + WP-KPIs harmonisiert *(v3.23.4)*

Cockpit-Sub-Tabs jetzt in der Reihenfolge **Übersicht → Monatsberichte → PV-Anlage → Balkonkraftwerk → Speicher → Wärmepumpe → Wallbox → E-Auto → Sonstiges** (Erzeuger oben, Speicher in der Mitte, Verbraucher unten). Wärmepumpen-KPIs nutzen über alle vier Render-Stellen (Cockpit-Übersicht, WP-Dashboard, Auswertung, Monatsabschluss) dieselbe Reihenfolge **JAZ → Wärme → Strom → Ersparnis** mit identischen Icons (Thermometer / Flame / Zap / TrendingUp). Anlagenname als Tab-Titel (kein redundantes „Wärmepumpe"-Echo).

→ [Bedienung §3 Cockpit](HANDBUCH_BEDIENUNG.md#3-komponenten--die-was-achse)

### Aggregate ignorieren Daten vor dem Anschaffungsdatum *(v3.23.0–v3.23.1)*

Cockpit- und Auswertungs-Aggregate für Wärmepumpe / Speicher / Wallbox / E-Auto / Balkonkraftwerk berücksichtigen nur noch Monate **ab dem Anschaffungsdatum** der jeweiligen Komponente. Migrationen (z. B. Wechsel auf Shelly-erfasste WP-Strommessung) verfälschen damit nicht mehr historische JAZ und Ersparnis. Issue [#153](https://github.com/supernova1963/eedc-homeassistant/issues/153).

### Asymmetrie-Diagnostik im Genauigkeits-Tracking *(v3.23.3)*

Toggle **„Kompakt / Diagnostisch"** in der Genauigkeits-Tracking-Card. Der Diagnostisch-Modus splittet die Streuung pro Quelle (OpenMeteo / eedc / Solcast) in „darüber"-und „darunter"-Boxen — Ø-Über-/Unterschätzung in Prozent plus Anzahl Tage. Damit sichtbar, ob ein systematischer Hebel vorliegt („bei dichten Wolken zu hoch, bei klarem Himmel zu niedrig") oder reine Streuung. Issue [#151](https://github.com/supernova1963/eedc-homeassistant/issues/151).

→ [Bedienung §7.2 Prognosen](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Reparatur-Popover bei IST-Datenlücken im Prognosen-Tab *(v3.23.0)*

Klick auf das ⚠ neben einem Tageswert öffnet jetzt einen Popover statt eines Hover-Tooltips. Inhalt: Liste der fehlenden Stunden, kurze Erklärung, Button **„Tag neu berechnen"** (löst eine Per-Tag-Reaggregation aus) und Fallback-Link zum Sensor-Mapping. Direkter Reparatur-Pfad statt Diagnose-Suche.

### Live-Dashboard: Bilanz-Sortierung & Eigenverbrauchs-Cap *(v3.23.5)*

Tageswerte-Kacheln im Live-Dashboard in Energie-Logik-Reihenfolge: **PV → Batterie → Eigenverbrauch (Quellen-Σ) → Netzbezug → Hausverbrauch → Einspeisung**. Eigenverbrauchs-Quote ist jetzt auf 100 % gecappt (vorher konnten ev/pv > 100 % rechnen, wenn Batterie-Entladung aus Vortagen einfloss). Issue [#157](https://github.com/supernova1963/eedc-homeassistant/issues/157).

→ [Bedienung §2 Live Dashboard](HANDBUCH_BEDIENUNG.md#21-live)

---

## v3.22.0 — Genauigkeits-Tracking & Mobile-Layout (April 2026)

### MAE und Bias getrennt ausweisen

Genauigkeits-Tracking zeigt jetzt zwei Kennzahlen pro Quelle: **MAE** (mittlere absolute Abweichung — Streuung) und **MBE** (mittlerer signed Error — systematischer Bias). Bias neutral gefärbt (das Vorzeichen ist Information, nicht Wertung). eedc wird zusätzlich zu OpenMeteo und Solcast bewertet. Spaltenstruktur stabilisiert: kein Spaltenflattern mehr nach Tag 7, gedämpfter Header bei fehlendem Lernfaktor.

### Mobile-Layout-Bündel

Sieben Mobile-Layout-Korrekturen aus detLAN-Bugreport: Cockpit-/Energieprofil-SubTabs scrollen aktiven Tab in den sichtbaren Bereich, Monatsberichte-T-Konto auf Mobile als 2-Spalten-Layout (Label | Wert+VJ+Δ gestapelt), Sticky-Bars über Tabellen-thead, Energieprofil-Subtabs mit `flex-wrap` (umbricht statt rechts rauszulaufen), Aussichten-Langfrist-Steuerung vertikal gestapelt, Tabellen mit vielen Spalten zeigen Querformat-Hinweis. Issue [#149](https://github.com/supernova1963/eedc-homeassistant/issues/149).

### VM/NM-Split an astronomischer Tagesmitte

Tageshälften (Vormittag/Nachmittag) splitten jetzt am Solar Noon (via Equation of Time, je nach Standort und Datum bis ~30 min von 12:00 abweichend) statt hart bei 12:00 Uhr Clockzeit. Slots, die Solar Noon enthalten, werden proportional verteilt.

### Banner: Restzeit bis Lernfaktor-Schwelle

Der Hinweis „eedc-Prognose nicht verfügbar" zeigt jetzt zusätzlich, wie viele Tage bereits gesammelt sind und wie viele bis zur 7-Tage-Schwelle fehlen.

---

## v3.21.0 — Energieprofil-Komfort & WP-Alternativvergleich (April 2026)

### Tage-Tabelle im Auswertung-Monat-Tab + aufklappbare Sektionen

Auswertung → Energieprofil → Monat hat jetzt eine prominente **Tage-Tabelle** als eigene Sektion: pro Tag eine Zeile mit Heatmap-Zellfarben, Negativpreis-Tage mit amber-Streifen + §51-Badge, sticky Σ-Monat-Footer mit Spalten-Aggregat. Alle Sektionen unter `<CollapsibleSection>` mit localStorage-Persistenz pro Anker. Issue [#148](https://github.com/supernova1963/eedc-homeassistant/issues/148).

→ [Bedienung §5.8 Energieprofil](HANDBUCH_BEDIENUNG.md#8-anhang-wo-ist-x-hin)

### Pro-Tag-Reaggregation per Knopf

Selbsthilfe-Mechanismus für einzelne Tage mit offensichtlich falschen Werten: Refresh-Icon-Button am Ende jeder Tageszeile in der Energieprofil-Datenverwaltung. Klick → Confirmation → API-Aufruf → Reload. Statt manueller DB-Edit oder Vollbackfill. Wirkt auch in Auswertung → Energieprofile (Beta) → Monat (geteilte Komponente). Issue [#146](https://github.com/supernova1963/eedc-homeassistant/issues/146).

### Snapshot-Job-Toleranz & :55-Live-Preview

Stundenwerte zeigen nicht mehr gelegentlich „Stunde 0.00 + Folge-Spike" durch HA-Statistics-Latenz. Toleranz von 60 → 10 min reduziert (Stunden, die zur Zeit des :05-Jobs noch nicht in HA sind, werden vom späteren Self-Healing-Lauf nachgeholt statt mit dem Vorstunden-Wert beschrieben). Neuer :55-Job schreibt zusätzlich einen Live-Vorschau-Eintrag, damit die laufende Stunde zum Stundenende sofort sichtbar ist. Issue [#146](https://github.com/supernova1963/eedc-homeassistant/issues/146).

### WP-Alternativvergleich: Zusatzkosten + Monats-Gaspreis

Zwei Lücken im Gas-vs-WP-Vergleich geschlossen:

- Neuer Investitions-Parameter **`alternativ_zusatzkosten_jahr`** (€/Jahr) für Schornsteinfeger / Wartung / Gaszähler-Grundpreis — wird in allen Berechnungs-Stellen (Aussichten, HA-Export, PDF-Jahresbericht, Investitions-Vorschau) zu den Alt-Heizungs-Kosten addiert, in historischen Aggregaten anteilig pro erfasstem Monat.
- Neue optionale **`Monatsdaten.gaspreis_cent_kwh`**-Spalte (analog zu `kraftstoffpreis_euro` für Benzin): pro Monat gepflegt wird sie in der historischen Aggregation Monat für Monat verwendet, Fallback bleibt der Investitions-Parameter `alter_preis_cent_kwh`. Damit ändert ein Tarifwechsel nicht mehr rückwirkend die ganze Historie.

Issue [#141](https://github.com/supernova1963/eedc-homeassistant/issues/141).

→ [Berechnungen §3.5 WP-Einsparung](BERECHNUNGEN.md#35-wärmepumpe-einsparung)

### ROI-Sicht-Hinweise in allen Tooltips

Alle ROI-/Amortisations-Anzeigen (Cockpit, Investitionen-Tab, ROI-Dashboard, Aussichten-Finanzen) zeigen im Tooltip an, **welche Sicht** die Zahl darstellt — z. B. „Pro Investition · Jahres-ROI · Mehrkosten-Ansatz · Prognose" vs. „Gesamt-Anlage · IST-Werte · kumuliert". Adressiert die im Forum berichtete Verwirrung über mehrere parallele ROI-Werte.

---

## v3.20.x — Backward-Slot-Konvention & PR mit GTI (April 2026)

### Backward-Slot-Konvention für Stunden-Energie

OpenMeteo, Solcast und IST nutzen jetzt durchgängig **Slot N = Energie [N-1, N)** — Industriestandard (HA Energy Dashboard, SolarEdge, SMA, Fronius, Tibber). Vorher zeigten die drei Quellen unter demselben Slot-Label physikalisch unterschiedliche Zeitintervalle. Strompreis-Stunden bleiben Forward (`[N, N+1)`, industrieüblich für aWATTar/Tibber/EPEX). Issue [#144](https://github.com/supernova1963/eedc-homeassistant/issues/144).

> **Nach Update einmalig:** „Verlauf nachberechnen + überschreiben" auslösen, damit historische Stundenwerte umverteilt werden. Tagessummen bleiben konventionsunabhängig korrekt.

→ [Berechnungen §6b Energieprofil](BERECHNUNGEN.md#6b-energieprofil-berechnungen-tages-aggregation)

### Performance Ratio nutzt GTI statt GHI

Die PR-Formel berücksichtigt jetzt die **Global Tilted Irradiance** (auf die Modulfläche projiziert, kWp-gewichtet bei Multi-String-Anlagen) statt der horizontalen Globalstrahlung. Bei steilen Modulen und tiefstehender Wintersonne kann GTI 2–3× höher sein als GHI — vorher liefen PR-Werte im Winter auf physikalisch unmögliche 1.2–2.8. Issue [#139](https://github.com/supernova1963/eedc-homeassistant/issues/139).

### Snapshot-Lücken-Interpolation

Fehlt ein stündlicher Sensor-Snapshot, wird die Lücke jetzt **linear zwischen den Nachbar-Stunden interpoliert** statt das Gesamt-Delta in eine Stunde aufzustauen. Damit kein „Stunde-0 + Folge-Spike"-Muster mehr in den Stundenwerten. Issue [#145](https://github.com/supernova1963/eedc-homeassistant/issues/145).

> ⚠ **Nachträglich richtiggestellt (September 2026):** Für Anlagen mit Home-Assistant-Statistik gilt die lineare Auffüllung nicht mehr. eedc rechnet eine fehlende Stunde seither wie das HA-Energie-Dashboard: ihre Energie steht in der Stunde danach, die in Stundentabelle und Tagesverlauf beschriftet ist („enthält n Stunden“) und in Stunden-Auswertungen nicht als Stichprobe zählt. Linear aufgefüllt wird nur noch innerhalb eines Tages, wenn eedc ohne HA-Statistik aus Zählerständen rechnet (Standalone, MQTT). Die Tagessumme stimmte in beiden Fällen.

---

## v3.19.0 — Energieprofil aus Zähler-Snapshots (April 2026)

### kWh-Werte aus kumulativen Zähler-Snapshots statt W-Integration

Die Stunden-kWh in den Tagesprofilen werden jetzt als **Differenz kumulativer Zählerstände** berechnet (Quelle: HA Long-Term-Statistics oder MQTT-Energy-Snapshots) statt aus 10-Min-`leistung_w`-Samples integriert. Drift-Reduktion von ~9 % auf ~0,1 %, validiert auf der Winterborn-Anlage über 538 Tage Backfill. Prognosen-IST, Lernfaktor und Heatmaps stimmen mit dem Live-Dashboard und der Zähler-Realität überein. Issue [#135](https://github.com/supernova1963/eedc-homeassistant/issues/135).

> **Empfohlene Aktion nach Update:** Einstellungen → Energieprofil → „Verlauf nachberechnen" mit aktiver „Überschreiben"-Option auslösen (1–5 Min Laufzeit), damit historische Tagesprofile aus den Zählern statt aus Leistungs-Schätzung stammen.

→ [Einstellungen §10 Energieprofile-Hintergrund](HANDBUCH_EINSTELLUNGEN.md#9-hintergrund-energieprofile--snapshot-architektur)

### Daten-Checker: Neue Kategorie „Energieprofil – Zähler-Abdeckung"

Prüft pro Anlage und Komponente, welche kumulativen kWh-Zähler gemappt sind. Warnt mit konkreter Liste fehlender Zähler und verlinkt zum Sensor-Mapping-Wizard. Damit ist beim Onboarding sofort sichtbar, was für genaue Energieprofile noch fehlt.

### Live-Dashboard: Lite-Modus jetzt wirklich „lite"

Drei Performance-Verbesserungen am Energiefluss-Diagramm für iPad und Mobile-Safari: SMIL-Partikel-Animationen werden im Lite-Modus weggelassen, `filter`-Attribute der Knoten-Karten ebenso, der Hintergrund ist `React.memo`-gewrappt. Effekt-Modus bleibt unverändert. Forum-Bericht dietmar1968.

---

## v3.18.0 — Eigene Energieprofil-Seite (April 2026)

### Datenverwaltung pro Anlage

Neue Seite **Einstellungen → Energieprofil** bündelt die anlage-spezifischen Auswertungen und Datenverwaltungs-Aktionen. Datenbestand-Kacheln (Stundenwerte/Tagessummen/Monatswerte, Abdeckung, Zeitraum), Tages-Tabelle mit Jahr/Monat-Selektor und Spalten-Selektor in Gruppen (Peak-Leistungen, Tages-Summen, Performance, Wetter, §51-Börsenpreise). Aktionen: Vollbackfill aus HA-Statistik, Kraftstoffpreis-Backfill, Energieprofil-Daten löschen — anlage-spezifisch statt global. Tab-Konsolidierung: `Monatsabschluss` aus der Einstellungen-Tab-Leiste entfernt (Dropdown-Eintrag bleibt). Issue [#133](https://github.com/supernova1963/eedc-homeassistant/issues/133).

→ [Einstellungen §1.6 Energieprofil-Seite](HANDBUCH_EINSTELLUNGEN.md#52-energieprofil-pflege)

---

## v3.17.0 — Echte monatliche Benzinpreise (April 2026)

### Dynamische Kraftstoffpreise für E-Auto-ROI

Statt statischem `benzinpreis_euro`-Parameter werden jetzt **echte monatliche Kraftstoffpreise aus dem EU Weekly Oil Bulletin** verwendet. Neues Feld `Monatsdaten.kraftstoffpreis_euro` (€/L) mit automatischem Vorschlagswert im Monatsabschluss-Wizard. ROI-Berechnung (Aussichten), HA-Sensor-Export und PDF-Finanzbericht nutzen pro Monat den echten Preis — Fallback auf den statischen Parameter wenn kein Monatswert vorhanden. Backfill-Endpoint befüllt Monatsdaten rückwirkend (Oil Bulletin History seit 2005).

> **Hinweis:** Die E-Auto-Ersparnis kann sich gegenüber früheren Versionen verändern — nach oben oder unten, je nachdem ob der reale Preis über oder unter dem konfigurierten Wert lag.

→ [Einstellungen §1.4 Monatsdaten](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss)

---

## v3.16.x — Dynamischer Strompreis & Solcast-Prognosen (April 2026)

### Solcast PV Forecast — Neuer Prognosen-Tab *(v3.16.4–v3.16.8)*

Neuer Tab **„Prognosen"** in Aussichten als Evaluierungs-Cockpit für das Zusammenspiel von OpenMeteo, eedc (kalibriert mit Lernfaktor), Solcast und IST. KPI-Matrix Heute/Morgen/Übermorgen mit VM/NM-Split, Stundenprofil-Chart mit p10/p90-Konfidenzband, 24h- und 7-Tage-Vergleichstabellen, Genauigkeits-Tracking. Solcast wird über einen Toggle im Sensor-Mapping-Wizard aktiviert — entweder API-Zugang (Free/Paid) oder via HA-Integration BJReplay. L1/L2-Cache überlebt Neustarts.

→ [Bedienung §7.2 Prognosen](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist)

### Dynamischer Strompreis — Sensor-Mapping + EPEX-Börsenpreis *(v3.16.0)*

Neues optionales Feld **„Strompreis (dynamischer Tarif)"** im Sensor-Mapping unter Basis-Sensoren — Tibber, aWATTar, EPEX oder eigener Template-Sensor zuordnen. EPEX Day-Ahead-Preise (DE/AT) werden zusätzlich automatisch via aWATTar-API geholt — als Overlay im Tagesverlauf, auch ohne eigenen Sensor. MQTT-Topic `eedc/{id}/live/strompreis_ct` für Standalone-Docker-Nutzer.

→ [Einstellungen §3 Sensor-Mapping](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung)

### Saisonaler Lernfaktor (MOS-Kaskade) *(v3.16.15)*

Der Lernfaktor nutzt jetzt eine saisonale Kaskade: **Monatsfaktor** (≥15 Tage gleicher Kalendermonat) → **Quartalsfaktor** (≥15 Tage) → **30-Tage-Fenster** (≥7 Tage, bisheriges Verhalten). Bei wachsendem Datenbestand wird die Kalibrierung automatisch präziser. Im Prognosen-Tab wird die aktive Stufe angezeigt.

→ [Berechnungen §4.1c Prognose-Genauigkeit](BERECHNUNGEN.md#41c-prognose-vergleich-auswertungen--prognose)

### Stündliche Strompreis-Mitschrift im Energieprofil

Zwei getrennte Preisfelder pro Stunde: **`strompreis_cent`** (Endpreis aus HA-Sensor) und **`boersenpreis_cent`** (EPEX, immer befüllt). Tagesaggregation mit Negativpreis-Zählung und Einspeisung bei negativem Börsenpreis (§51 EEG). Datengrundlage für künftige Negativpreis-Auswertungen.

### Investitionsformular verschlankt — Stammdaten in Infothek *(v3.16.2)*

Geräte-Stammdaten (`stamm_*`), Ansprechpartner (`ansprechpartner_*`) und Wartungsvertrag (`wartung_*`) sind aus dem Investitionsformular verschwunden — alle diese Daten werden jetzt über die **Infothek** verwaltet (N:M-Verknüpfung Datenblatt ↔ Investition). Beim Bearbeiten einer Investition erscheinen verknüpfte Infothek-Einträge als kompakte Liste mit Direktlink. PDF-Jahresbericht entsprechend bereinigt.

→ [Infothek-Handbuch](HANDBUCH_INFOTHEK.md)

---

## Ältere Versionen

Für Versionen vor v3.16 — siehe [CHANGELOG](https://github.com/supernova1963/eedc-homeassistant/blob/main/CHANGELOG.md) auf GitHub.

Wichtige Meilensteine als Stichworte: Live Dashboard + MQTT-Inbound (v3.0), GTI-Prognose (v3.3), Wettermodell-Kaskade (v3.4), Infothek-Modul Etappe 1 (v3.5), L1/L2-Cache (v3.7), Live-Dashboard-Generalüberholung (v3.9), Import-Strategie (v3.10), Aktueller Monat → Monatsberichte (v3.12), Energieprofil-Monatsauswertung (v3.13), Stilllegungsdatum (v3.14), PDF-Anlagendokumentation + Finanzbericht (v3.15).

---

## Weitere Quellen

- **Vollständiger CHANGELOG (technisch):** [CHANGELOG.md auf GitHub](https://github.com/supernova1963/eedc-homeassistant/blob/main/CHANGELOG.md) — alle Bugfixes und Code-Änderungen, auch die nicht-anwender-sichtbaren.
- **GitHub-Releases:** [supernova1963/eedc-homeassistant/releases](https://github.com/supernova1963/eedc-homeassistant/releases) — versionsweise gebündelt mit Zusammenfassung.
- **Issues und Discussions:** [supernova1963/eedc-homeassistant](https://github.com/supernova1963/eedc-homeassistant) — Bugs melden, Features anfragen, Diskussionen mitlesen.
- **Online-Dokumentation:** [supernova1963.github.io/eedc-homeassistant](https://supernova1963.github.io/eedc-homeassistant/) — Web-Variante derselben Hilfe, gut zum Verlinken in Foren.
