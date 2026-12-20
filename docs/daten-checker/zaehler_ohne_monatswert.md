# Zähler hat für abgeschlossene Monate keinen Monatswert

## Was eedc sieht
Einem Feld der Monatsansicht — PV-Erzeugung, Einspeisung oder Netzbezug — ist ein Zähler zugeordnet, aber für mindestens
einen abgeschlossenen Monat zeigt die Monatsansicht im Cockpit für das Feld «—»: die Quelle führt für den Monat keine Menge, und es gibt
keinen Monatsabschluss mit dem Feld. Gezählt wird ab dem Monat, in dem der Zähler seinen ersten Wert geliefert hat; frühere
Monate und der laufende Monat stehen hier nicht. Ein Monat, für den der Zähler 0 kWh meldet, hat einen Wert und steht hier
nicht. Die Meldung nennt das Feld (bei mehreren ihre Zahl); die Details nennen je Feld den Zähler, die Zeiträume und die
Zahl der Monate ohne Wert. Am «—» des Monats steht in der Monatsansicht im Cockpit das Symbol «siehe Daten-Checker», in der
Jahresansicht über dem Vergleich (IST, Vorjahr, Ø) neben dem Hinweis «Summe unvollständig».

Eine gespeicherte Monatszeile, die Einspeisung oder Netzbezug nicht führt, nennt der Hinweis
[Einspeisung oder Netzbezug nicht erfasst](#md_feld_nicht_erfasst) — ein Monat steht nur in einem der beiden Hinweise, und
das Symbol am «—» zeigt auf den, der ihn nennt.

eedc prüft das auch, wenn Home Assistant gerade nicht erreichbar ist: der Hinweis nennt die Monate, die die Monatsansicht im
Cockpit in diesem Moment ohne Wert zeigt.

## Lösungsweg
1. Am Befund **«Zur Zuordnung»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*)
   öffnet sich beim Feld mit den meisten Monaten ohne Wert. Prüfen, ob dort der Sensor bzw. das MQTT-Topic steht, das
   diese Menge misst. Für ein weiteres Feld aus den Details seinen Zähler in derselben Seite aufsuchen.
2. Bei einem Sensor aus Home Assistant: in Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (ältere Versionen:
   *Entwicklerwerkzeuge → Statistik*) den Sensor suchen und prüfen, ob er für die genannten Monate Werte führt. Bei einem
   Zähler über MQTT: prüfen, ob die Publisher-Automation in diesen Monaten Zählerstände gesendet hat.
3. Fehlt die Menge in Home Assistant bzw. an der Quelle, kann der Monatsabschluss sie tragen: unter
   [Monatsdaten](eedc:/einstellungen/daten?block=monatsdaten) (*Einstellungen → Daten → Monatsdaten*) beim Monat
   „Erfassen“ wählen, den gemessenen Wert eintragen und mit „Monat erfassen & abschließen“ speichern — hat der Monat schon
   Werte, das Stift-Symbol und „Speichern & abschließen“.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Monat ist aus der Zeile verschwunden.

## Was ohne Handlung gilt
eedc schätzt die Menge nicht und verteilt nichts: wie in Home Assistant hat ein Monat, für den der Zähler keine Menge führt,
für das Feld keinen Wert («—»). Die Summen des Jahres zählen nur die Monate mit Wert und sind als unvollständig
beschriftet. Ein gespeicherter Monatsabschluss geht vor.
