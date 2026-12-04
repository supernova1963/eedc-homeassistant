# MQTT-Sensoren gelöschter Anlagen

## Was eedc sieht
In Home Assistant stehen noch MQTT-Sensoren von Anlagen, die es in eedc nicht mehr gibt. Das geschieht, wenn der Broker
beim Löschen einer Anlage nicht erreichbar war, oder wenn die Anlage mit einer älteren Version von eedc gelöscht wurde,
die ihre Sensoren noch nicht mitnahm. Die Sensoren zeigen ihren letzten Wert und gehören zu keiner Anlage mehr; der Knopf
„Sensoren entfernen“ ist mit der Anlage verschwunden. eedc prüft das einmal in der Nacht und einmal kurz nach dem Start, wenn der
MQTT-Export eingerichtet ist, und sofort nach einem Löschen, bei dem der Broker nicht erreichbar war. Die Zeile nennt die Nummern der
gelöschten Anlagen, die Zahl ihrer Sensoren und den Stand der Prüfung. Sie steht bei jeder Anlage gleich, weil sie keiner
gehört.

## Lösungsweg
1. Am Befund **«MQTT-Sensoren gelöschter Anlagen entfernen»** klicken, die Vorschau lesen (sie nennt die Nummern der
   Anlagen und die Zahl der Sensoren) und **«Anwenden»**. eedc nimmt alle Sensoren und gespeicherten Nachrichten dieser
   Nummern vom Broker; Home Assistant entfernt die Sensoren daraufhin. Sensoren anderer Integrationen und der bestehenden
   Anlagen bleiben unberührt.
2. Meldet eedc, dass der Broker nicht erreichbar war, prüfe in Home Assistant, ob der MQTT-Broker läuft, und klicke den
   Knopf noch einmal.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Die Sensoren bleiben mit ihrem letzten Wert in Home Assistant stehen. Ihr Verlauf gehört zu keiner Anlage mehr, und eine
neue Anlage gleichen Namens bekommt Sensoren mit der Endung „_2“. An den Zahlen in eedc ändert sich nichts.
