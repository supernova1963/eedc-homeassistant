# Kühlanteil wird geschätzt — Stromzähler für den Kühlbetrieb fehlt

## Was eedc sieht
Die Wärmepumpe misst Heizen und Warmwasser mit eigenen Zählern, und eedc teilt ihren Strom zusätzlich nach dem Betriebsmodus
auf. Für den Kühlbetrieb gibt es keinen eigenen Stromzähler — den Kühlanteil leitet eedc deshalb aus den Stunden im
Kühlbetrieb ab; er ist eine Schätzung, keine Messung. Das gilt auch, wenn daneben ein Zähler für eine andere Betriebsart
zugeordnet ist (etwa «Strom Lüftungsbetrieb»): er ersetzt nur seine eigene Betriebsart, Kühlen bleibt aus dem Betriebsmodus.
Verbrauch, Kosten und CO₂ rechnen weiter mit dem vollen Strom. Rechnet die Arbeitszahl mit deinem Gesamtzähler
«Stromverbrauch», zählt eedc den geschätzten Kühlanteil dabei nicht zum Strom; rechnet sie mit «Strom Heizen» und «Strom
Warmwasser», zählt der ganze Strom dieser beiden Zähler.

## Lösungsweg
1. Am Befund **«Sensor zuordnen»** klicken — die Datenquellen-Zuordnung öffnet sich beim Gerät am Feld
   «Strom Kühlbetrieb (kWh)».
2. Dort den Stromzähler des Kühlbetriebs zuordnen.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden; eedc liest den Kühlstrom ab, statt ihn
   zu verteilen.

## Was ohne Handlung gilt
Die Zuordnung ist freiwillig — ohne sie bleibt alles wie bisher: Die Mengen stimmen, der Kühlanteil bleibt geschätzt.
