# Anlagenleistung passt nicht zu den Modulen

## Was eedc sieht
Die «Leistung (kWp)» der Anlage weicht um mehr als 0,1 kWp von der Summe deiner aktiven PV-Module ab — sowohl ohne als
auch mit Balkonkraftwerk gerechnet. eedc rechnet spezifischen Ertrag, Performance Ratio und die Plausibilitätsprüfungen
mit der Summe der Erzeuger (Module und Balkonkraftwerke); auch der Community-Vergleich teilt den Ertrag je Monat durch
diese Leistung, die eedc mit dem Monat sendet. Die Anlagenleistung bestimmt dort die Größenklasse, mit der du verglichen wirst.
Solange beide auseinanderliegen, stehst du dort in der Gruppe einer anderen Anlagengröße als der, die du auswertest.

## Lösungsweg
1. Am Befund **«Anlage bearbeiten»** klicken — das Anlagen-Formular öffnet sich am Feld «Leistung (kWp)».
2. Stimmt die Anlagenleistung nicht: korrigieren und **«Speichern»**.
3. Stimmt die Leistung eines Moduls nicht: unter [Komponenten](eedc:/einstellungen/komponenten) beim PV-Modul die
   «Leistung (kWp)» korrigieren.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
eedc überschreibt keine der beiden Angaben: Die Auswertungen und «Ertrag je kWp» in der Community rechnen mit der Summe
der Erzeuger (Module und Balkonkraftwerke), die Größenklasse in der Community mit der Anlagenleistung.
