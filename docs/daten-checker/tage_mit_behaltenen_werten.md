# Tage mit behaltenen Werten

## Was eedc sieht
Ein Feld hat nach einem Sensorwechsel die Werte von davor behalten. An den genannten Tagen bildet eedc den Tag deshalb nicht neu:
entweder hat eedc für die Zeit vor dem Wechsel dort nur den Tageswert des Felds, keine Stundenwerte, oder aus den gespeicherten
Stundenwerten ergäbe sich ein anderer Tageswert als der behaltene. Behaltene Werte ändert eedc nicht. An diesen Tagen zeigen
deshalb auch die übrigen Felder des Tags, was gespeichert ist — ein Feld, das inzwischen einen anderen Sensor hat, dort also noch
die Werte des früheren —, und die Summe eines Monats kann vom Vorschlag aus Home Assistant abweichen. Die Meldung nennt das Feld
und die Zahl der Tage, die Details bis zu 31 Tage und den Grund.

## Lösungsweg
1. Die Angabe lesen. Sollen die behaltenen Werte bleiben, ist nichts zu tun: die genannten Tage bleiben, wie sie sind.
2. Sollen die Tage mit den zugeordneten Sensoren neu gebildet werden: die
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) öffnen
   (*Einstellungen → Daten → Energieprofil-Pflege*).
3. Die Operation **«Werte vor dem Sensorbeginn verwerfen»** wählen und unter „Feld“ das genannte Feld.
4. **«Plan erstellen»** und die Vorschau lesen: sie nennt die Operation «Behaltene Werte löschen», was gelöscht wird und die
   Tage, die eedc danach neu bildet.
5. **«Operation ausführen»**. Das lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher (**«Vorher Vollbackup herunterladen»** steht daneben); die behaltenen Werte des Felds sind danach weg, für die Zeit
   davor zeigt das Feld, was Home Assistant für den zugeordneten Sensor führt, sonst «—».
6. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden, sobald eedc die Tage neu gebildet hat.

## Was ohne Handlung gilt
Die genannten Tage bleiben, wie sie sind: Tages- und Stundenwerte aller Felder dieser Tage ändert eedc nicht, auch nicht mit
«Tag neu aggregieren».
