# PV-Zähler liefert keine Stundenwerte

## Was eedc sieht
Ein PV-Zähler der Anlage — ein PV-Modul, ein Balkonkraftwerk oder der Anlagenzähler «PV gesamt» — hatte an mindestens einem
ganzen Tag der letzten 90 Tage für keine Stunde mit Sonne einen Stundenwert, obwohl er davor schon Werte geliefert hat. Die
Meldung nennt den Zähler und, solange die Lücke andauert, seit wann; die Details nennen jeden Zeitraum mit Beginn und Ende.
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
   laufenden Ausfall mehr. Ein abgeschlossener Zeitraum bleibt in der Zeile, bis er 90 Tage zurückliegt: so lange zählen ihn
   auch die Prognosegüte und die Spanne.

## Was ohne Handlung gilt
eedc schätzt die fehlenden Stunden nicht und verteilt keine Menge: wie in Home Assistant steht die Menge einer Lücke in der
ersten Stunde, die der Zähler wieder liefert, und die Tage der Lücke tragen für ihn 0 kWh. So gehen sie auch in die
Prognosegüte, den Nutzen der Korrektur und die Spanne der Prognose ein. Solange der Zähler nichts liefert, zählt eedc für
ihn 0 kWh, wie Home Assistant; ist er der einzige PV-Zähler der Anlage, steht der Export-Sensor «Prognose-Abweichung heute»
ab der ersten Sonnenstunde auf −100 %.
