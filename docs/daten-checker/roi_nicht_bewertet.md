# Komponente in der ROI-Auswertung nicht bewertet

## Was eedc sieht
Für diese Komponente rechnet eedc in der Auswertung «ROI» keine jährliche Einsparung, kein ROI und keine Amortisation; dort
steht «—» mit dem Symbol «siehe Daten-Checker». Den Grund nennt der Befund:

- **Wallbox, Sonstiges — kein Ertrag/Jahr:** eedc kennt den Geldwert dieser Komponente nicht und rechnet nur mit dem
  Betrag, den du angibst.
- **Sonstiges, «Abgabe an Dritte» — kein Erlös:** die abgegebenen Kilowattstunden bringen nur das Geld, das du als Erlös
  einträgst.
- **Plug-in-Hybrid ohne Jahresfahrleistung:** eedc braucht die elektrisch gefahrenen Kilometer im Jahr und schätzt sie nicht.
- **Wärmepumpe ohne eigenen Wärmebedarf:** es ist kein Bedarf eingetragen, oder an dem Gerät steht unverändert die frühere
  Vorbelegung (12.000 und 3.000 kWh), die zu seiner Bauart nicht passt.
- **Wärmepumpe mit «Kein Vergleich»**, **Dienstwagen**, **Gastfahrzeug**, **Verbrauchszähler:** hier gibt es keine
  Ersparnis deines Haushalts, die eedc rechnen könnte. Die Zeile bleibt mit Absicht ohne Bewertung.
- **Speicher ohne Kapazität**, der nicht mehr oder noch nicht in Betrieb ist.

## Lösungsweg
1. Den Grund im Befund lesen. Bei «Kein Vergleich», Dienstwagen, Gastfahrzeug und Verbrauchszähler ist nichts zu tun.
2. Sonst am Befund **«Gerät bearbeiten»** klicken — das Formular der Komponente öffnet sich.
3. Den fehlenden Wert eintragen und speichern:
   - Wallbox und Sonstiges: «Ertrag/Jahr (€)»
   - Abgabe an Dritte: den Erlös je Monat im Monatsabschluss; ersatzweise hier «Ertrag/Jahr (€)»
   - Plug-in-Hybrid: «Jahresfahrleistung (km)» mit den elektrisch gefahrenen Kilometern
   - Wärmepumpe: «Heizwärmebedarf (kWh/Jahr)» oder «Warmwasserbedarf (kWh/Jahr)»; hat das Gerät keine Heizung ersetzt,
     unter «Energieträger der Vergleichsheizung» «Kein Vergleich» wählen
   - Speicher: «Kapazität (kWh)»
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach einem eingetragenen Wert ist die Zeile verschwunden.

## Was ohne Handlung gilt
Kosten und Betriebskosten der Komponente zählen in der ROI-Auswertung weiter mit, eine Einsparung nicht. Mengen, Strom und
Kosten der Komponente in den übrigen Sichten ändern sich dadurch nicht.
