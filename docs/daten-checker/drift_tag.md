# Abweichung zu Home Assistant an einem Tag (PV)

## Was eedc sieht
Für diesen Tag steht in der gespeicherten Tageszeile von eedc eine andere PV-Erzeugung, als ein Neu-Aufbau des Tages aus der
Langzeitstatistik von Home Assistant ergäbe (mindestens 2 kWh und 5 % Unterschied). Mehrere solche Tage stehen als eine Zeile
«n Tage weichen von Home Assistant ab» mit einem Glied je Tag, die größten Abweichungen vorn. Geprüft werden die Tage der
letzten 90 Tage bis gestern.

Verglichen werden nur Tage, die eedc aus der gespeicherten Tageszeile liest. Liest eedc die PV eines Tages aus den Stundenwerten,
die es aus Home Assistant übernommen hat, fragt der Daten-Checker dort, ob diese Stundenwerte noch mit Home Assistant übereinstimmen
(Befund „Gespeicherte Stundenwerte weichen von Home Assistant ab“) — ein Neu-Aufbau des Tages änderte dort nichts. Werte aus der
Zeit vor dem Sensor, der einem Feld heute zugeordnet ist, und Tage, die eedc deshalb nicht neu bildet, vergleicht die Prüfung
nicht.

Beispiel: Die Tageszeile vom 10.06. trägt 40,0 kWh PV, die Statistik in Home Assistant für denselben Tag 30,0 kWh — die Zeile
nennt den 10.06. mit beiden Zahlen.

## Lösungsweg
1. In Home Assistant prüfen, welcher Wert stimmt. Ist die Statistik dort falsch (etwa ein Zählersprung), sie unter
   *Einstellungen → Werkzeuge → Statistik* (in älteren Home-Assistant-Versionen: *Entwicklerwerkzeuge → Statistik*) beim Sensor mit „Summe anpassen“ für diesen Tag berichtigen.
2. Zurück in eedc am Befund **«Aus Home Assistant neu übernehmen»** klicken (ohne Stundenwerte aus Home Assistant heißt der
   Knopf «Tag neu aufbauen»), die Vorschau lesen und **«Anwenden»**. Für viele Tage auf einmal: in der
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) (*Einstellungen → Daten → Energieprofil-Pflege*) «Mehrere Tage neu aggregieren».
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Tag ist aus der Zeile verschwunden.

Bleibt der Befund danach: stell deine Frage im Forum oder auf GitHub. Bitten wir dich dort um das Diagnose-Paket:
im Kopf des Daten-Checkers **«Diagnose-Paket»** öffnen, **«Herunterladen»** und die Datei
an die Adresse aus unserer Antwort schicken.

## Was ohne Handlung gilt
Der Tag behält seinen Wert in eedc; Tagesansicht, Monat und alles, was daraus rechnet, nutzen ihn. Home Assistant und
eedc zeigen für diesen Tag verschiedene Zahlen, bis einer der beiden berichtigt ist.
