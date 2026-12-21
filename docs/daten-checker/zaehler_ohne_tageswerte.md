# Zähler liefert an ganzen Tagen keine Werte

## Was eedc sieht
Ein Zähler der Anlage — Netzbezug, Einspeisung, Ladung oder Entladung des Speichers, Ladung der Wallbox, Strom der
Wärmepumpe oder ein sonstiger Erzeuger oder Verbraucher — hatte an mindestens einem ganzen Tag der letzten 90 Tage keinen
einzigen Stundenwert, obwohl er davor schon Werte geliefert hat. Die Meldung nennt den Zähler (bei mehreren ihre Zahl); die
Details nennen je Zähler den Zeitraum («seit …», wenn die Tage ohne Wert eine Lücke bilden, die andauert; sonst «von … bis …», bei andauernder Lücke mit «, dauert an») und die Zahl der Tage
ohne Wert. Der Zeitraum beginnt am Tag nach dem letzten Wert des Zählers, auch wenn das länger als 90 Tage her ist; die
Zahl der Tage zählt dann nur die letzten 90 Tage («89 der letzten 90 Tage»). Ein Tag, an dem nur einzelne Stunden fehlen, hat einen Wert und steht hier nicht; ebenso ein Tag, an dem der
Zähler 0 kWh meldet. Der heutige Tag zählt erst, wenn er vorbei ist. PV-Zähler nennt der Hinweis
[PV-Zähler liefert keine Stundenwerte](#pv_zaehler_ohne_stundenwerte).

eedc prüft das nur, solange es die Werte des Zählers übernimmt: bei einem Sensor aus Home Assistant, wenn die
Langzeitstatistik erreichbar ist, bei einem Zähler über MQTT, wenn der Empfang verbunden ist. Sonst zählt der Kopf des
Daten-Checkers die Prüfung als «nicht ausführbar» mit dem Grund.

## Lösungsweg
1. Am Befund **«Zur Zuordnung»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen) (*Einstellungen → Datenquellen*)
   öffnet sich beim Feld des Zählers mit den meisten Tagen ohne Wert. Prüfen, ob dort der Sensor bzw. das MQTT-Topic steht,
   das diese Menge misst. Für einen weiteren Zähler aus den Details sein Feld in derselben Seite aufsuchen.
2. Bei einem Sensor aus Home Assistant: in Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (ältere Versionen:
   *Entwicklerwerkzeuge → Statistik*) den Sensor aus den Details suchen. Fehlt er dort, meldet Home Assistant ein Problem mit
   ihm oder zeigt der Sensor «Nicht verfügbar», das an seiner Integration beheben — etwa das Gerät wieder verbinden oder die
   Integration neu laden.
3. Bei einem Zähler über MQTT: die Publisher-Automation prüfen — läuft sie noch, sendet sie eine Zahl? Ein Text wie
   «unavailable» oder «unknown» ist kein Zählerstand; eedc schreibt für ihn keinen Stand, bis wieder eine Zahl kommt.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — liefert der Zähler wieder Werte, nennt die Zeile keinen laufenden
   Ausfall mehr. Ein abgeschlossener Zeitraum bleibt in der Zeile, bis er 90 Tage zurückliegt.

## Was ohne Handlung gilt
eedc schätzt die fehlenden Stunden nicht und verteilt keine Menge: wie in Home Assistant hat ein Tag, für den der Zähler
keine Zeile führt, für ihn keinen Wert («—») — auch solange die Lücke andauert —, und die Menge der Lücke steht in der
ersten Stunde, die der Zähler wieder liefert. Die Summe eines Monats mit Ausfall und Rückkehr bleibt dieselbe. Ein gespeicherter Monatsabschluss geht weiter vor.
