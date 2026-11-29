# Ein Gerät weicht an Tagen von Home Assistant ab

## Was eedc sieht
Für eine Komponente (Wallbox, E-Auto, Wärmepumpe, Sonstiges, Einspeisung oder Netzbezug) steht in eedc an einem oder
mehreren Tagen ein anderer Wert als in der Langzeitstatistik von Home Assistant — mindestens 2 kWh und 5 % Unterschied.
Es gibt eine Zeile je Gerät, nicht je Tag; sie nennt den Tag mit der größten Abweichung und beide Zahlen. Diese Werte
tragen Wirtschaftlichkeit und CO₂-Bilanz mit — eine Abweichung an der Wallbox kostet genauso wie eine an der PV. Geprüft werden
die Tage der letzten 90 Tage bis gestern.

**Welcher Wert verglichen wird:** nur Werte aus der gespeicherten Tageszeile — gegen das, was ein Neu-Aufbau des Tages aus der
Statistik von Home Assistant ergäbe (beide von 23 Uhr des Vortags bis 23 Uhr). Liest eedc ein Gerät an einem Tag aus den
Stundenwerten, die es aus Home Assistant übernommen hat, fragt der Daten-Checker dort, ob diese Stundenwerte noch mit Home
Assistant übereinstimmen (Befund „Gespeicherte Stundenwerte weichen von Home Assistant ab“). Werte aus der Zeit vor dem Sensor,
der einem Feld heute zugeordnet ist, und Tage, die eedc deshalb nicht neu bildet, vergleicht die Prüfung nicht.

Beispiel: Die Tageszeile vom 02.11. trägt für die Wärmepumpe 30,0 kWh, ein Neu-Aufbau aus Home Assistant ergäbe 60,0 kWh — die
Zeile nennt die Wärmepumpe, die Zahl der Tage und den 02.11. mit beiden Zahlen.

## Lösungsweg
1. In Home Assistant prüfen, welcher Wert stimmt. Ist die Statistik dort falsch (etwa ein Zählersprung), sie unter
   *Einstellungen → Werkzeuge → Statistik* (in älteren Home-Assistant-Versionen: *Entwicklerwerkzeuge → Statistik*) beim Sensor mit „Summe anpassen“ berichtigen.
2. Zurück in eedc am Befund **«Aus Home Assistant neu übernehmen»** klicken, die Vorschau lesen und **«Anwenden»**.
   Übernimmt eedc für deine Anlage Stundenwerte aus Home Assistant, gleicht der Knopf sie zuerst ab und baut den genannten Tag
   danach aus der Zählerstatistik neu auf. Sonst heißt er «Tag neu aufbauen» und baut nur den genannten Tag neu; für alle Tage des Geräts auf einmal: in der
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) (*Einstellungen → Daten → Energieprofil-Pflege*) «Mehrere Tage neu aggregieren».
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — das Gerät ist aus der Liste verschwunden oder nennt weniger Tage.

Bleibt der Befund danach: stell deine Frage im Forum oder auf GitHub. Bitten wir dich dort um das Diagnose-Paket:
im Kopf des Daten-Checkers **«Diagnose-Paket»** öffnen, **«Herunterladen»** und die Datei
an die Adresse aus unserer Antwort schicken.

## Was ohne Handlung gilt
Die Tage behalten ihren Wert in eedc; Tagesansicht, Monat, Wirtschaftlichkeit und CO₂-Bilanz rechnen damit, bis die Tageszeile
neu aufgebaut ist.
