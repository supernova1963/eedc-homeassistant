# Tage mit vertauschtem Batterie-Vorzeichen

## Was eedc sieht
An diesen gespeicherten Tagen stehen Laden und Entladen des Speichers vertauscht — sie wurden mit einer älteren
eedc-Version berechnet, die das Speicher-Netto in umgekehrter Richtung schrieb. Erkannt wird das am Vergleich mit einem
frischen Abruf aus Home Assistant: beide zeigen in entgegengesetzte Richtungen. Betroffen sind Energieprofil und
Tages-Historie, nicht die Live-Ansicht. Die Zeile nennt Zahl und Zeitraum der Tage.

Liest eedc die Tage aus der Statistik von Home Assistant (die bei eedc gespeicherten Stundenwerte aus Home Assistant), stammt die vertauschte Richtung nicht aus einer älteren
eedc-Version, sondern aus einem anderen Wert im gespiegelten Zähler als in Home Assistant; dann heißt der Knopf
**«Aus Home Assistant neu übernehmen»**.

## Lösungsweg
1. Am Befund **«Tage neu aufbauen»** klicken, die Vorschau lesen und **«Anwenden»**. Die Details nennen die Tage, die der Knopf neu aufbaut (höchstens 31 je Lauf, die jüngsten) — genau diese, keinen Tag dazwischen; Tage, die eedc wegen behaltener Werte nach einem Sensorwechsel nicht neu bildet, nimmt er nicht. Geprüft werden nur Tage,
   die eedc aus der gespeicherten Tageszeile liest; Tage aus den Stundenwerten, die eedc aus Home Assistant übernommen hat,
   prüft die Zeile „Gespeicherte Stundenwerte weichen von Home Assistant ab“.
2. Nennen die Details weitere Tage: nach dem Lauf erneut prüfen und den Knopf noch einmal nutzen, oder einen einzelnen Tag
   in der Zeile «… Tage mit vertauschtem Batterie-Vorzeichen» anklicken.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden oder nennt nur noch ältere Tage.

## Was ohne Handlung gilt
Die Tage behalten die vertauschte Richtung: Energieprofil und Tagesansicht zeigen dort Laden als Entladen und umgekehrt.
Die Live-Ansicht ist davon nicht betroffen.
