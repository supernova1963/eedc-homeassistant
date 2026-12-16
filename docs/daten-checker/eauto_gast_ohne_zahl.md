# Gastfahrzeug ohne Zahl an «Heim: gesamt»

## Was eedc sieht
Ein E-Auto mit der Fahrzeugart «Gastfahrzeug» hat keine Zahl an «Heim: gesamt» — weder einen zugeordneten Sensor oder
ein MQTT-Topic noch einen gespeicherten Monatswert in den letzten zwölf Monaten. Ein Gastfahrzeug zählt nur mit der Zahl,
die die Ladeseite (Wallbox, evcc, Ladekarte) ihm zuordnet; ohne sie bewegt es keine Zahl. Seine Ladung steht dann im
Rest der Wallbox — bei den eigenen Autos oder als «Nicht zugeordnet».

## Lösungsweg
1. Am Befund **«Zuordnung prüfen»** klicken — die Datenquellen-Zuordnung öffnet sich beim Gastfahrzeug am Feld
   «Heim: gesamt».
2. Dort die Zahl zuordnen, die deine Wallbox oder evcc diesem Fahrzeug zuordnet. Gibt es keinen solchen Sensor, trage die
   geladene Energie des Gastfahrzeugs je Monat im Monatsabschluss bei «Heim: gesamt» ein.
3. Lädt das Fahrzeug nicht mehr bei dir: unter [Komponenten](eedc:/einstellungen/komponenten)
   (*Einstellungen → Komponenten*) das Gastfahrzeug bearbeiten und ein **«Stilllegungsdatum (optional)»** setzen
   oder es löschen.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Das Gastfahrzeug ist wirkungslos: seine Ladung zählt im Rest der Wallbox, nicht als «Gastfahrzeuge». Die Wallbox-Summe,
der PV-Anteil und die Kosten der Anlage stimmen.
