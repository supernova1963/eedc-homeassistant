# E-Auto mit Ladung ohne Kilometer (oder Kilometer ohne Ladung)

## Was eedc sieht
Ein privates E-Auto hat in einem abgeschlossenen Monat geladen (zu Hause oder unterwegs) oder einen Fahrverbrauch, aber
keine gefahrenen Kilometer — oder es hat Kilometer, aber weder Ladung noch Fahrverbrauch. Den Verbrauch je 100 km der
Anlage (Cockpit, Block «E-Mobilität», Kachel «Verbrauch») rechnet eedc nur über die Autos, die in diesem Monat beides
haben; dieses Auto zählt dort nicht mit. Die Details nennen die Zahl der Monate und höchstens die drei jüngsten.

## Lösungsweg
1. Am Befund **«Monat öffnen»** klicken — der Monatsabschluss des jüngsten betroffenen Monats öffnet sich beim Auto am
   fehlenden Feld («Gefahrene km» bzw. «Heim: gesamt»).
2. Fehlen die Kilometer: in [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*) beim
   Auto den Kilometerstand-Sensor auf «Gefahrene km» zuordnen, oder die gefahrenen Kilometer im Monatsabschluss eintragen. Fehlt die Ladung: die Heimladung des Autos eintragen oder ihren
   Sensor zuordnen. Dasselbe für die übrigen genannten Monate.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

Ein Gäste-Auto, das nur zu Hause lädt und dessen Kilometer niemand erfasst, kann so bleiben: Seine Ladung zählt weiter
zur Heimladung, nur nicht im Verbrauch je 100 km.

## Was ohne Handlung gilt
Der Verbrauch je 100 km der Anlage gilt für die Autos mit Kilometern und Ladung bzw. Fahrverbrauch; Heimladung, Kosten,
PV-Anteil und die Werte je Auto im E-Auto-Hub bleiben unverändert.
