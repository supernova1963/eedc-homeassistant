# Anlagenwert über der Summe der Geräte

## Was eedc sieht
Im Monatsabschluss steht ein «PV-Gesamtwert der Anlage» (bzw. «PV-Gesamtzähler aus Home Assistant»), und jede PV-Quelle des
Monats — PV-Modul, Wechselrichter, Balkonkraftwerk — trägt einen eigenen Wert. Der Gesamtwert liegt um mehr als 2 % über der
Summe dieser Werte. Häufig steht eine Quelle auf 0, weil ihr Zähler in Home Assistant still stand, während der Gesamtzähler
weiterlief. eedc rechnet mit der Summe der Geräte: eine Quelle mit eigenem Wert behält ihn, auch eine 0 — der Gesamtwert füllt
nur Quellen ohne Wert. Ein Monat, den die Kanäle mit einem Anlagenzähler decken, steht stattdessen unter «Messpunkt».

## Lösungsweg
1. In Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (ältere Versionen: *Entwicklerwerkzeuge → Statistik*) den
   Sensor der Quelle mit 0 kWh suchen und prüfen, ob er im Monat gezählt hat.
2. Hat die Quelle in diesem Monat wirklich nichts erzeugt, ist nichts zu tun — die Meldung bleibt als Hinweis stehen.
3. Stand ihr Zähler still: am Befund **«Monat öffnen»** klicken — der Monat öffnet sich bei der Quelle. Das Feld
   der Erzeugung dieser Quelle — «PV-Erzeugung» am PV-Modul oder Wechselrichter, «Erzeugung» am Balkonkraftwerk — leeren
   (dann füllt der «PV-Gesamtwert der Anlage» ihren Anteil) oder den richtigen Wert eintragen und speichern. Die Zuordnung des Sensors steht unter [Datenquellen](eedc:/einstellungen/datenquellen).
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Monat ist aus der Zeile verschwunden.

## Was ohne Handlung gilt
eedc rechnet mit der Summe der Geräte; der Unterschied zum Gesamtwert zählt nicht als PV-Erzeugung, nicht im Eigenverbrauch und
nicht in der Autarkie. Hat die Quelle wirklich nichts erzeugt, stimmt das so.
