# Home Assistant führt einen Teil der gespeicherten Stunden nicht mehr

## Was eedc sieht
Für ein Feld hat eedc Stundenwerte aus der Statistik von Home Assistant gespeichert, die Home Assistant so nicht mehr führt.
Die Meldung nennt das Feld und den Fall:

- **Home Assistant kennt den Sensor nicht mehr** (umbenannt oder entfernt).
- **Der Sensor führt keine Summe** (seine Statistik hat in Home Assistant keinen Zählerstand).
- **Home Assistant führt einen Teil der Stunden nicht mehr** (dort gelöscht) — etwa 40 Tage mitten in der Reihe fehlen in
  Home Assistant, eedc hat sie gespeichert.
- **Home Assistant führt den Sensor erst ab einem Zeitpunkt** — die älteren Stunden hat nur eedc.
- **Vergleich nicht möglich**: Home Assistant hat während des Vergleichs nicht geantwortet.

eedc löscht keine Werte, die die Quelle nicht mehr führt: der gespeicherte Stand bleibt, und die Tage zeigen ihn weiter.
Deshalb hat die Zeile keinen Knopf — ein Abgleich mit Home Assistant ließe diese Stunden, wie sie sind.

## Lösungsweg
1. Die Angabe lesen. Stimmen die gespeicherten Werte, ist nichts zu tun; die Zeile ist eine Auskunft.
2. Kennt Home Assistant den Sensor nicht mehr, weil er umbenannt wurde: in eedc unter
   [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*) dem Feld den neuen Sensor zuordnen.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — beim Fall «Vergleich nicht möglich» läuft der Vergleich erneut; nach
   Schritt 2 steht die Zeile nicht mehr da.

## Was ohne Handlung gilt
Die gespeicherten Stundenwerte bleiben und zählen in Tag, Monat und Jahr. Stunden, die Home Assistant weiter führt, gleicht eedc
jede Nacht ab.
