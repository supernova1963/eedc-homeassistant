# Tageswert eines Geräts, das an dem Tag nicht in Betrieb ist

## Was eedc sieht
In der gespeicherten Tageszeile steht für ein Gerät (Wallbox, E-Auto, Wärmepumpe, Speicher, PV-Modul, Sonstiges) ein Wert von
mindestens 2 kWh an einem Tag, an dem das Gerät laut seinen Stammdaten nicht in Betrieb ist: noch nicht angeschafft,
stillgelegt oder auf „nicht aktiv“ gesetzt. Home Assistant führt den Wert des Sensors weiter; eedc rechnet ein solches Gerät an
diesem Tag aber nicht mit — baut eedc den Tag neu auf, steht dort kein Wert mehr. Der gespeicherte Wert stammt aus der Zeit, bevor die Daten des Geräts so eingetragen waren.

Beispiel: Die Wallbox wurde am 01.11. stillgelegt. Die Tageszeile vom 05.11. trägt noch 20,3 kWh für sie. Die Zeile nennt das
Gerät, die Tage und den Wert je Tag.

Tage, die eedc wegen behaltener Werte nach einem Sensorwechsel nicht neu bildet, nennt die Zeile ohne Knopf (siehe die Zeile
„… werden nicht neu gebildet“).

## Lösungsweg
1. Prüfen, ob «Anschaffungsdatum» und «Stilllegungsdatum (optional)» stimmen: unter
   [Komponenten](eedc:/einstellungen/komponenten) das Gerät öffnen. War es an den genannten Tagen doch in Betrieb, das Datum
   dort berichtigen — danach verschwindet die Zeile beim nächsten **«Aktualisieren»**. Nie umdatieren, nur damit die Zeile
   verschwindet — die echte Historie des Geräts ginge verloren.
2. Stimmt das Datum: im Daten-Checker an der Zeile **«Tage neu aufbauen»** klicken. Die Zeile nennt die Tage, die der Knopf
   neu aufbaut (höchstens 31 je Lauf).
3. Die Vorschau lesen und **«Anwenden»**.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die genannten Tage tragen für das Gerät keinen Wert mehr; waren es mehr
   als 31 Tage, nennt die Zeile die übrigen.

## Was ohne Handlung gilt
Die Tageszeile behält den Wert; Ansichten, die die Tageszeile lesen, zählen ihn mit.
