# MQTT-Sensoren gelöschter Anlagen

## Was eedc sieht
In Home Assistant stehen MQTT-Sensoren von eedc unter Anlagen-Nummern, zu denen es in dieser eedc-Installation keine
Anlage gibt. Meist gehören sie zu einer gelöschten Anlage: der Broker war beim Löschen nicht erreichbar, oder die Anlage
wurde mit einer älteren Version von eedc gelöscht, die ihre Sensoren noch nicht mitnahm. Dann zeigen die Sensoren ihren
letzten Wert, und der Knopf „Sensoren entfernen“ ist mit der Anlage verschwunden. Hängt eine zweite eedc-Installation am
selben Broker, meldet eedc aber auch deren Anlagen-Nummern – deren Sensoren werden laufend aktualisiert und gehören dir
nicht zum Aufräumen. eedc prüft das einmal in der Nacht und einmal kurz nach dem Start, wenn der
MQTT-Export eingerichtet ist, und sofort nach einem Löschen, bei dem der Broker nicht erreichbar war. Die Zeile nennt je Nummer den Gerätenamen,
unter dem Home Assistant die Sensoren führt (z. B. „Nummer 2 (eedc - Prüfstand Wärme/Klima)“), die Zahl der Sensoren und den
Stand der Prüfung. Sie steht bei jeder Anlage gleich, weil sie keiner
gehört.

## Lösungsweg
1. Den Gerätenamen in der Zeile prüfen. Gehört er zu einer Anlage einer anderen eedc-Installation, die du weiter nutzt,
   **nicht** anwenden: der Knopf entfernt dann deren Sensoren samt ihrem gespeicherten Monatsabschluss; die andere
   Installation legt die Sensoren beim nächsten Senden wieder an, den Monatsabschluss erst mit ihrem nächsten Abschluss.
   Die Zeile bleibt dann stehen – sie ist ein Hinweis, kein Fehler.
2. Gehört er zu einer gelöschten Anlage: am Befund **«MQTT-Sensoren gelöschter Anlagen entfernen»** klicken, die Vorschau
   lesen (sie nennt die Nummern mit Gerätenamen und die Zahl der Sensoren) und **«Anwenden»**. eedc nimmt alle Sensoren und
   gespeicherten Nachrichten dieser Nummern vom Broker; Home Assistant entfernt die Sensoren daraufhin. Sensoren anderer
   Integrationen und der Anlagen dieser eedc-Installation bleiben unberührt.
3. Meldet eedc, dass der Broker nicht erreichbar war, prüfe in Home Assistant, ob der MQTT-Broker läuft, und klicke den
   Knopf noch einmal.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Sensoren einer gelöschten Anlage bleiben mit ihrem letzten Wert in Home Assistant stehen; ihr Verlauf gehört zu keiner
Anlage dieser eedc-Installation mehr, und eine neue Anlage gleichen Namens bekommt Sensoren mit der Endung „_2“. Sensoren
einer anderen eedc-Installation werden von dieser weiter aktualisiert. An den Zahlen in eedc ändert sich nichts.
