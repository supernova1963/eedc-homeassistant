# Gespeicherte Stundenwerte weichen von Home Assistant ab

## Was eedc sieht
Für ein Feld zeigt eedc an Tagen, die es aus der Statistik von Home Assistant liest, die Stundenwerte, die es von dort
übernommen und gespeichert hat. Ab der genannten Stunde stimmen diese gespeicherten Stundenwerte nicht mehr mit dem überein,
was Home Assistant heute für den Sensor führt — meist, weil dort eine Summe angepasst oder Stunden nachgereicht wurden. Die
Meldung nennt das Feld und die erste abweichende Stunde, die Details den Sensor. Die Tageswerte an solchen Tagen vergleicht der
Daten-Checker nicht mehr einzeln mit Home Assistant (die Zeile «n Tage weichen von Home Assistant ab» gilt nur für Tage, die eedc
aus der gespeicherten Tageszeile liest); diese Zeile ist dort die Frage.

Beispiel: In Home Assistant wurde die Summe des PV-Zählers am 10.06. ab 12 Uhr um 10 kWh nach unten berichtigt. eedc zeigt den
10.06. noch mit den alten Stundenwerten — die Zeile nennt «ab 10.06.2026 12:00 Uhr».

Werte aus der Zeit vor dem Sensor, der dem Feld heute zugeordnet ist (behaltene Werte), und Tage, die eedc deshalb nicht neu
bildet, vergleicht diese Prüfung nicht.

## Lösungsweg
1. Im Daten-Checker an der Zeile **«Aus Home Assistant neu übernehmen»** klicken.
2. Die Vorschau lesen: eedc übernimmt die Statistik der Zähler neu aus Home Assistant (ab der ersten abweichenden Stunde) und
   baut den genannten Tag neu auf.
3. **«Anwenden»**.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden; Tag, Monat und Jahr zeigen, was Home
   Assistant zeigt.

## Was ohne Handlung gilt
eedc gleicht die gespeicherten Stundenwerte jede Nacht um 02:45 mit Home Assistant ab; danach verschwindet die Zeile von selbst.
Bis dahin zeigen die Tage die alten Stundenwerte.
