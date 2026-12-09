# Dieselbe Menge in zwei Feldern

## Was eedc sieht
Ein Feld hat nach einem Sensorwechsel die Werte von davor behalten, und sie stammen von einem Sensor, der heute einem zweiten
Feld derselben Anlage zugeordnet ist. Dort übernimmt eedc die Werte dieses Sensors für die ganze Zeit, die Home Assistant für ihn
führt — auch für die Zeit vor dem Wechsel des ersten Felds. Für diese Zeit zählt dieselbe Menge in beiden Feldern. Die Meldung
nennt beide Felder, die Details den Sensor und den Zeitraum.

## Lösungsweg
Zwei Wege — je nachdem, welches Feld die Menge dieser Zeit tragen soll: Weg 1 sind die Schritte 1 bis 4, Weg 2 die Schritte 5
bis 7.

1. **Weg 1, das zweite Feld trägt sie:** am Befund **«Zur Werkbank»** klicken — die
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) öffnet sich
   (*Einstellungen → Daten → Energieprofil-Pflege*).
2. Die Operation **«Werte vor dem Sensorbeginn verwerfen»** wählen und unter „Feld“ das **erste** in der Meldung genannte Feld.
3. **«Plan erstellen»** und die Vorschau lesen: sie nennt die Operation «Behaltene Werte löschen» und was gelöscht wird.
4. **«Operation ausführen»**. Das lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher (**«Vorher Vollbackup herunterladen»** steht daneben). Weiter mit Schritt 8.
5. **Weg 2, das erste Feld behält sie:** in Home Assistant unter *Einstellungen → Geräte & Dienste → Helfer* einen
   Template-Sensor anlegen, der erst ab dem in den Details genannten Ende zählt, und ihm eine Statistik geben
   (`state_class: total_increasing`).
6. In eedc unter [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*) am **zweiten** Feld
   **«HA-Sensor»** wählen und den neuen Helfer zuordnen.
7. eedc fragt «Bisherige Werte bleiben» oder «Daten vor der Änderung löschen»: «Daten vor der Änderung löschen» wählen — sonst
   bleibt die doppelt gezählte Zeit im zweiten Feld stehen. Das zweite Feld zeigt danach erst ab dem Beginn des Helfers Werte.
8. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach Weg 1 oder Weg 2 ist die Warnung verschwunden.

## Was ohne Handlung gilt
Für den genannten Zeitraum zählt dieselbe Menge in beiden Feldern — in der Summe der Anlage und in allem, was daraus folgt,
doppelt.
