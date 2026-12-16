# Plug-in-Hybrid: Kilometer bestätigen

## Was eedc sieht
Ein E-Auto, bei dem «Eigener Verbrauch (L/100 km)» gepflegt war, führt eedc seit diesem Update mit der Fahrzeugart
«Plug-in-Hybrid». Beim Plug-in-Hybrid schätzt eedc nichts: es zählen nur die elektrisch gefahrenen Kilometer. Die
bisherigen Kilometer dieses Fahrzeugs stammen vom Gesamt-Kilometerstand — auch die mit dem Verbrenner gefahrenen — und zählen
deshalb nicht: in den bisherigen Monaten gibt es keine Ersparnis und keinen Verbrauch je 100 km. Seine Ladung zählt weiter.

## Lösungsweg
1. Die Kilometer-Zuordnung prüfen: in [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*)
   beim Fahrzeug das Feld «Elektrisch gefahrene km». Der zugeordnete Sensor darf nur die elektrisch gefahrenen Kilometer
   zählen, nicht den Kilometerstand des Fahrzeugs. Liefert dein Fahrzeug keinen solchen Wert, wähle dort «Keine».
2. Am Befund **«Gerät bearbeiten»** klicken — das Formular des Fahrzeugs öffnet sich. Die **«Jahresfahrleistung (km)»**
   meint beim Plug-in-Hybrid die elektrisch gefahrenen Kilometer im Jahr; trage sie so ein oder leere das Feld (leer =
   keine Prognose).
3. Im Hinweis «Kilometer zählen noch nicht» **«Kilometer bestätigen»** klicken. Ab dem laufenden Monat zählen die
   elektrisch gefahrenen Kilometer; danach **«Speichern»** oder **«Abbrechen»** — die Bestätigung bleibt.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

Ordnest du die Kilometer neu zu, gilt das ebenfalls als Bestätigung. Ist das Fahrzeug in Wahrheit ein reines
Elektroauto, wähle im Formular die Fahrzeugart **«Elektroauto»** und speichere.

## Was ohne Handlung gilt
Die Kilometer des Fahrzeugs zählen nicht: keine Ersparnis gegen einen Verbrenner, kein Verbrauch je 100 km, nicht in der
CO₂-Bilanz der E-Mobilität. Die Heimladung zählt weiter. Gespeicherte Werte bleiben; eedc löscht nichts.
