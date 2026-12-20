# PV-Zähler liefert keine Stundenwerte

## Was eedc sieht
Ein PV-Zähler der Anlage — ein PV-Modul, ein Balkonkraftwerk oder der Anlagenzähler «PV gesamt» — hatte an mindestens einem
ganzen Tag der letzten 90 Tage für keine Stunde mit Sonne einen Stundenwert, obwohl er davor schon Werte geliefert hat. Die
Meldung nennt den Zähler und, solange die Lücke andauert, seit wann; die Details nennen jeden Zeitraum mit Beginn und Ende.
Der Beginn ist die Stunde nach dem letzten Wert des Zählers, auch wenn das länger als 90 Tage her ist; die Zahl der Tage
zählt dann nur die letzten 90 Tage («89 der letzten 90 Tage»).
Die Nacht zählt nicht — ein Wechselrichter, der nachts abschaltet, ist kein Ausfall —, und ein Zähler, der 0 kWh meldet
(Winter, Schnee), liefert Werte. Der heutige Tag zählt erst, wenn seine Stunden mit Sonne vorbei sind.

eedc prüft das nur, solange es die Werte des Zählers übernimmt: bei einem Sensor aus Home Assistant, wenn die
Langzeitstatistik erreichbar ist, bei einem Zähler über MQTT, wenn der Empfang verbunden ist. Sonst zählt der Kopf des
Daten-Checkers die Prüfung als «nicht ausführbar» mit dem Grund.

## Lösungsweg
1. Am Befund **«Zur Zuordnung»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*)
   öffnet sich beim genannten Feld. Prüfen, ob dort der Sensor bzw. das MQTT-Topic steht, das den Ertrag dieses Zählers misst.
2. Bei einem Sensor aus Home Assistant: in Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (ältere Versionen:
   *Entwicklerwerkzeuge → Statistik*) den Sensor aus der Meldung suchen. Fehlt er dort, meldet Home Assistant ein Problem mit
   ihm oder zeigt der Sensor «Nicht verfügbar», das an seiner Integration beheben — etwa den Wechselrichter wieder verbinden
   oder die Integration neu laden.
3. Bei einem Zähler über MQTT: die Publisher-Automation prüfen — läuft sie noch, liefert ihre Quelle?
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — liefert der Zähler wieder Stundenwerte, nennt die Meldung keinen
   laufenden Ausfall mehr. Ein abgeschlossener Zeitraum bleibt in der Zeile, bis er 90 Tage zurückliegt.

## Was ohne Handlung gilt
eedc schätzt die fehlenden Stunden nicht und verteilt keine Menge: wie in Home Assistant steht die Menge einer Lücke in der
ersten Stunde, die der Zähler wieder liefert. Ein abgeschlossener Tag, für den der Zähler keine Zeile führt, hat für ihn
keinen Wert («—») und zählt in der Prognosegüte, im Nutzen der Korrektur und in der Spanne der Prognose nicht. Am laufenden
Tag gilt dasselbe: hat kein PV-Zähler der Anlage heute einen Stundenwert geliefert, zeigt «Bis jetzt» «—», und
die Export-Sensoren «Prognose-Abweichung heute» und «Prognose-Abweichung auffällig» sind in Home Assistant «unbekannt» statt
−100 %. Eine gemessene 0 bleibt 0.
