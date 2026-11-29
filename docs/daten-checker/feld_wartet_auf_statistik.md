# Sensor ohne Langzeitstatistik

## Was eedc sieht
Einem Feld ist ein Sensor in Home Assistant zugeordnet, dessen Werte eedc übernehmen soll — Home Assistant führt für ihn aber
keine Langzeitstatistik. eedc wartet darauf und versucht es jede Stunde wieder. Solange übernimmt eedc für dieses Feld keine
Werte, und die Tage dieser Anlage werden noch nicht mit den neuen Sensoren neu gebildet; sie zeigen bis dahin, was gespeichert
ist. Die Meldung nennt das Feld und den Sensor.

## Lösungsweg
Drei Wege — je nachdem, ob der Sensor bleiben soll: Weg 1 ist Schritt 1, Weg 2 sind die Schritte 2 und 3, Weg 3 sind die
Schritte 2 und 4.

1. **Weg 1, den Sensor in Home Assistant richten:** dem Sensor eine Langzeitstatistik geben — bei einem Template-Sensor
   `state_class: total_increasing` und `device_class: energy` mit `unit_of_measurement` kWh oder Wh; bei einem Sensor einer
   Integration in deren Einstellungen. Home Assistant führt die Statistik ab der nächsten vollen Stunde; eedc übernimmt die Werte
   danach von selbst. Weiter mit Schritt 5.
2. Am Befund **«Sensor zuordnen»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*)
   öffnet sich beim genannten Feld.
3. **Weg 2, einen anderen Sensor zuordnen:** am Feld **«HA-Sensor»** einen Sensor mit Langzeitstatistik wählen und den Dialog
   bestätigen. Weiter mit Schritt 5.
4. **Weg 3, das Feld ohne Quelle lassen:** am Feld **«Keine»** wählen und den Dialog bestätigen.
5. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Warnung ist verschwunden, sobald eedc die Werte übernommen hat
   (Weg 1 und 2: nach dem nächsten Stundenlauf) bzw. sofort (Weg 3).

## Was ohne Handlung gilt
eedc wartet weiter und übernimmt für das Feld keine Werte; die Tage der Anlage bleiben, wie sie sind.
