# E-Auto: Zuordnung an «Heim: PV» oder «Heim: Netz»

## Was eedc sieht
Am privaten E-Auto hängt noch ein Sensor oder ein MQTT-Topic an «Heim: PV» oder «Heim: Netz»; die Meldung nennt Auto und
Feld. Woher der Strom kam, weiß nur die Ladeseite — den PV-Teil der Heimladung führt die Wallbox («Ladung PV»). Neue
Zuordnungen an diesen beiden Feldern bietet eedc deshalb nicht mehr an. Die bestehende zählt weiter, bis du sie löst.
Ein Dienstwagen behält beide Felder und wird hier nicht gemeldet.

## Lösungsweg
1. Am Befund **«Zuordnung prüfen»** klicken — die Datenquellen-Zuordnung öffnet sich beim E-Auto am genannten Feld. Dort
   **«Keine»** wählen, bei «Heim: PV» und bei «Heim: Netz»; fragt eedc «Was soll mit den bisherigen Werten geschehen?»,
   **«Bisherige Werte bleiben — danach zählt das Feld 0»** wählen und **«Übernehmen»** klicken.
2. Den PV-Wert der Ladeseite an die Wallbox: in der Datenquellen-Zuordnung bei der Wallbox **«Ladung PV»** zuordnen und,
   falls noch nicht geschehen, **«Ladung gesamt»**. Hat die Anlage keine private Wallbox, legst du die Ladeseite zuerst
   unter *Einstellungen → Komponenten* im Block «Wallbox» mit **«+»** als Wallbox an und speicherst; danach ordnest du
   bei ihr «Ladung gesamt» und «Ladung PV» zu. Derselbe Sensor gehört nicht zugleich an die Wallbox und an das E-Auto.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Die Zuordnung zählt weiter wie bisher, in Tages-, Monats- und Jahressichten. Gespeicherte Monatswerte in «Heim: PV» und
«Heim: Netz» bleiben gültig und im Monatsabschluss ihres Monats sichtbar; eedc löscht oder ändert nichts.
