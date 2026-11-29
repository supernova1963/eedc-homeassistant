# Tage mit mehr Einspeisung als Erzeugung

## Was eedc sieht
An diesen Tagen wurde mehr ins Netz eingespeist, als PV und Speicher-Entladung zusammen geliefert haben (Toleranz
0,5 kWh; Entladung ins Netz ist erlaubt). Eigenverbrauch und Autarkie stehen dort auf 0 bzw. „—“. Die Details listen die
Tage mit allen drei Mengen. Häufige Ursachen: der PV-Zähler liefert nicht (steht auf 0), Einspeisung und Netzbezug sind
vertauscht, oder das Vorzeichen eines kombinierten Netz-Sensors ist umgekehrt. Steht ein PV-Modul oder ein anderer Erzeuger
mit «Bisherige Werte bleiben» auf «Keine», nennt diese Zeile die Tage ab diesem Wechsel nicht — dort steht die Warnung
«Gerät auf „Keine“, die Anlage zählt weiter» mit der Ursache.

## Lösungsweg
1. Zuerst die Zuordnung prüfen: in der [Datenquellen-Zuordnung](eedc:/einstellungen/datenquellen) nachsehen, ob der
   PV-Zähler liefert und ob Einspeisung und Netzbezug richtig herum zugeordnet sind; Fehler dort berichtigen. Steht ein
   PV-Modul auf «Keine», obwohl es weiter erzeugt: ihm dort den Sensor wieder zuordnen, oder — ist es abgebaut — unter
   [Komponenten](eedc:/einstellungen/komponenten) am Modul ein «Stilllegungsdatum (optional)» setzen.
2. Danach am Befund **«Tage neu aufbauen»** klicken, die Vorschau lesen und **«Anwenden»** — eedc baut die Tage neu, die es
   aus der gespeicherten Tageszeile liest. Die Details nennen die Tage, die der Knopf neu aufbaut (höchstens 31 je Lauf, die jüngsten) — genau diese, keinen Tag dazwischen; Tage, die eedc wegen behaltener Werte nach einem Sensorwechsel nicht neu bildet, nimmt er nicht. Kommen alle genannten Tage aus den Stundenwerten, die eedc aus Home
   Assistant übernommen hat, steht am Befund nur **«Was gilt»**: eedc zeigt dort die Statistik von Home Assistant, ein
   Neu-Aufbau änderte nichts — dann die Statistik in Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (in älteren
   Home-Assistant-Versionen: *Entwicklerwerkzeuge → Statistik*) berichtigen; eedc übernimmt sie in der Nacht.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die berichtigten Tage sind aus der Zeile verschwunden.

## Was ohne Handlung gilt
An diesen Tagen stehen Eigenverbrauch und Autarkie auf 0 bzw. „—“; Tag und Monat rechnen mit den Mengen, wie sie gemessen
sind.
