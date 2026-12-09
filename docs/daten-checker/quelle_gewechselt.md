# Quelle gewechselt

## Was eedc sieht
Einem Feld wurde ein anderer Sensor in Home Assistant zugeordnet, und die Werte von davor sind geblieben («Bisherige Werte
bleiben» im Dialog, oder beim Update von selbst). Ab dem Beginn der Statistik des zugeordneten Sensors in Home Assistant zeigt
eedc dessen Werte; die Werte davor stammen aus der früheren Quelle und bleiben, wie sie sind. Die Meldung nennt das Feld und
den Zeitpunkt des Übergangs, die Details die frühere Quelle und den Sensor. Führt Home Assistant für den Sensor inzwischen
Statistik, die vor diesem Zeitpunkt beginnt, sagen die Details es ebenfalls: die Zeit davor zeigt eedc weiter mit den behaltenen
Werten.

**Ohne Werte davor** (beim Update, wenn die Statistik des zugeordneten Sensors älter ist als alles, was eedc für das Feld
gespeichert hatte, und bei der ersten Zuordnung eines Sensors an ein Feld ohne eigene Werte): die Meldung nennt, seit wann der Sensor gilt, die Details, wann eedc übernommen hat und wie viele Tage es
dabei neu gebildet hat. Behaltene Werte gibt es dann nicht; Schritt 2 bis 5 entfallen. Weicht ein gespeicherter Monatswert
danach ab, nennt ihn die Zeile „gespeicherter Monatswert … passt nicht mehr zur Quelle“; fehlt Home Assistant am Monatsende die
Statistik des Sensors, vergleicht eedc diesen Monat nicht.

## Lösungsweg
1. Die Angabe lesen. Stimmt sie, ist nichts zu tun: der Übergang ist gewollt, die Zeile bleibt stehen.
2. Sollen die Werte von davor nicht bleiben: die
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank) öffnen
   (*Einstellungen → Daten → Energieprofil-Pflege*).
3. Die Operation **«Werte vor dem Sensorbeginn verwerfen»** wählen und unter „Feld“ das genannte Feld. „Verwerfen vor (Tag)“
   und „Uhrzeit“ sind mit dem Zeitpunkt des Übergangs vorbelegt.
4. **«Plan erstellen»** und die Vorschau lesen: sie nennt die Operation «Behaltene Werte löschen», was gelöscht wird und welche
   Monatswerte gespeichert sind.
5. **«Operation ausführen»**. Das lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher (**«Vorher Vollbackup herunterladen»** steht daneben). Danach übernimmt eedc für das Feld die Statistik des
   zugeordneten Sensors, soweit Home Assistant sie führt — auch die ältere; davor zeigt das Feld «—».
6. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach Schritt 5 steht die Zeile «Quelle gewechselt» nicht mehr da.

## Was ohne Handlung gilt
Die Werte von davor bleiben, wie sie sind; eedc vergleicht sie nicht mit Home Assistant und bildet aus ihnen nichts neu. Ab dem
Übergang gilt der zugeordnete Sensor.
