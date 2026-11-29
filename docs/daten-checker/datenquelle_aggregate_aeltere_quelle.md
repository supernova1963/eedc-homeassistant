# Tageswerte stammen noch aus einer älteren Quelle

## Was eedc sieht
Die Langzeitstatistik von Home Assistant ist erreichbar, die jüngste Tageszeile wurde aber noch auf einem anderen Weg
geschrieben, etwa beim Monatsabschluss. Die Meldung nennt das Datum und die Quelle. Sobald diese Tage neu aus der Statistik
aufgebaut sind, gilt sie als Quelle.

## Lösungsweg
1. Am Befund **«Tage neu aufbauen»** klicken, die Vorschau lesen und **«Anwenden»** — eedc baut die Tage, deren Tageszeile
   aus den eigenen Zählerständen stammt, aus der Statistik von Home Assistant neu auf. Die Details nennen die Tage, die der Knopf neu aufbaut (höchstens 31 je Lauf, die jüngsten) — genau diese, keinen Tag dazwischen; Tage, die eedc wegen behaltener Werte nach einem Sensorwechsel nicht neu bildet, nimmt er nicht.
2. Steht am Befund kein solcher Knopf, gibt es keinen Tag, den eedc neu aufbauen könnte. Einen einzelnen
   Tag baut in der [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) (*Einstellungen → Daten → Energieprofil-Pflege*) die Operation «Tag neu
   aggregieren» neu auf.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — statt dieser Zeile nennt die Kategorie die Statistik von Home
   Assistant als aktive Quelle.

## Was ohne Handlung gilt
Die Tage behalten ihre Werte aus der älteren Quelle; der Monatsabschluss rechnet nur Tage nach, die noch fehlen. Neu baut
sie erst «Tage neu aufbauen» am Befund oder «Tag neu aggregieren» in der Reparatur-Werkbank.
