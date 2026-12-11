# Die gewählte Prognosequelle liefert keine Werte

## Was eedc sieht
An der Anlage ist im Feld «PV-Prognose-Quelle für diese Anlage» eine Quelle aus Home Assistant gewählt — Solar Forecast
ML, NoxCast oder Solcast über die Solcast-Integration —, für heute liegt von ihr aber kein Wert vor: eedc findet ihre
Sensoren in Home Assistant nicht, oder der Sensor für heute hat keinen Wert. Bei NoxCast zählt auch dazu, dass Home
Assistant mehr als ein NoxCast-System führt oder NoxCast seine Werte in einer Form liefert, die eedc nicht lesen kann. Die
Meldung nennt den Grund. eedc rechnet solange mit der eigenen Prognose; in der Live-Sicht des Cockpits steht in der
Kachel «Wetter heute» der Hinweis «… liefert aktuell keine Daten, eedc-Prognose aktiv.»

Ist Home Assistant nicht erreichbar, prüft eedc die Quelle nicht — der Kopf des Daten-Checkers zählt die Prüfung dann als
«nicht ausführbar (Home Assistant nicht erreichbar)». Solcast mit eigenem API-Schlüssel prüft der Daten-Checker nicht:
jeder Abruf zählt gegen das Tageskontingent des Schlüssels.

## Lösungsweg
1. In Home Assistant unter Einstellungen die Seite «Geräte & Dienste» öffnen und prüfen, ob die Integration der Quelle
   läuft und ihre Sensoren Werte zeigen. Meldet die Integration einen Fehler, ihn dort beheben (etwa die Integration neu
   laden oder neu anmelden).
2. Zeigt die Integration Werte: am Befund **«Anlage bearbeiten»** klicken — das Anlagen-Formular öffnet sich im Abschnitt
   «Steuerungen» am Feld «PV-Prognose-Quelle für diese Anlage». Prüfen, ob dort die Quelle steht, die du nutzen willst.
3. Willst du die Quelle nicht mehr nutzen, dort «eedc-optimiert (Standard)» wählen und **«Speichern»**.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden. eedc merkt sich die Sensoren einer
   Integration eine Weile (bis zu etwa 20 Minuten); steht die Zeile direkt nach der Reparatur noch da, später erneut
   prüfen.

## Was ohne Handlung gilt
Im Cockpit kommen die Prognosezahlen dieser Anlage aus der eedc-Prognose, bis die gewählte Quelle wieder einen Wert für
heute liefert; dann nutzt eedc sie wieder, ohne dass du etwas tun musst. eedc repariert die Integration nicht und wechselt die
gewählte Quelle nicht von selbst.
