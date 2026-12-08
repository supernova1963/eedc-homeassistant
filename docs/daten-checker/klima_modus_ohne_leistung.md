# Betriebsart ohne gespeicherte Leistung — ihr Strom bleibt „nicht aufgeteilt“

## Was eedc sieht
Für dieses Gerät hat eedc an einigen Tagen Stunden mit einer Betriebsart (etwa Warmwasser), aber für diese Stunden keinen
gespeicherten Wert der Leistung, die zu ihr passt: weder «Leistung gesamt» noch die Leistung genau dieser Betriebsart. Der
Hinweis nennt das Gerät, die Betriebsarten und die Zahl der Tage. So entsteht die Lage etwa, wenn statt «Leistung gesamt»
nur «Leistung Kühlen» zugeordnet ist — dann sagt die Leistung in einer Warmwasser-Stunde nichts über den Strom der
Warmwasserbereitung —, oder wenn Home Assistant für einzelne Stunden keinen Leistungswert geliefert hat.
Der Hinweis prüft die letzten 30 Tage; ältere Tage ohne passende Leistung stehen in den Ansichten weiter unter
„nicht aufgeteilt“.

Tage, für die eedc den Strom je Betriebsart selbst mitgeschrieben hat (aus Stromzähler und Betriebsmodus), nennt der Hinweis
nicht — dort teilt eedc nach dieser Mitschrift auf und braucht keine Leistung.

Für die übrigen Tage teilt eedc den Strom nur nach der Leistung auf, die es für die Stunden kennt. Der Strom der Stunden ohne passende
Leistung steht unter „nicht aufgeteilt“; eedc rechnet ihn keiner Betriebsart zu und rechnet die übrigen Stunden nicht hoch.
Der Strom des Geräts und seine Kosten bleiben richtig; was an den Teilmengen hängt (etwa die Arbeitszahl Kühlen), rechnet mit dem, was eedc aufteilen kann.

## Lösungsweg
1. Am Befund **«Sensor zuordnen»** klicken — die Datenquellen-Zuordnung öffnet sich beim Gerät am Feld «Leistung gesamt».
2. Dort den Sensor der elektrischen Leistungsaufnahme des ganzen Geräts zuordnen (in Home Assistant meist ein `sensor.…` in W).
   Gibt es keinen für das ganze Gerät, ordne das Leistungsfeld der fehlenden Betriebsart zu («Leistung Heizen», «Leistung
   Warmwasser» oder «Leistung Kühlen») — eine Leistung trägt nur die Stunden ihrer eigenen Betriebsart.
3. Für die betroffenen Tage in der [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank)
   (*Einstellungen → Daten → Energieprofil-Pflege*) die Operation «Tag neu aggregieren» bzw. «Mehrere Tage neu aggregieren»
   wählen. eedc holt die Leistung dann aus Home Assistant — das wirkt nur,
   soweit Home Assistant den neu zugeordneten Sensor für diese Tage führt (Verlauf oder Langzeit-Statistik).
   «Mehrere Tage neu aggregieren» holt so auch ältere Tage als die 30, die der Hinweis prüft.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile nennt nur noch die Tage, für die Home Assistant keine
   Leistung hat.

## Was ohne Handlung gilt
Der Strom dieser Stunden bleibt unter „nicht aufgeteilt“; Heizen, Warmwasser und Kühlen zeigen nur den Strom der Stunden, deren
Leistung eedc kennt. Ein schon abgeschlossener Monat behält die Aufteilung, die beim Abschluss gespeichert wurde.
