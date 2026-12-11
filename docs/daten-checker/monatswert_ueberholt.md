# Gespeicherter Monatswert passt nicht mehr zur Quelle

## Was eedc sieht
Für diesen Monat ist ein Monatswert gespeichert, und ein Wechsel der Quelle («Bisherige Werte bleiben») oder ein eingetragener
Zählertausch hat seither geändert, was die Quelle für diesen Monat ergibt — um mindestens 1 kWh. Dazu zählt auch die Übernahme
der Werte des zugeordneten Sensors ab dem Beginn seiner Statistik in Home Assistant, die eedc nach «Bisherige Werte bleiben»
und einmal beim Update macht: ab diesem Beginn zeigt eedc für den Monat die Werte dieses Sensors. Ebenso das Nachholen
früherer Werte: führt Home Assistant für den zugeordneten Sensor inzwischen Werte vor dem bisherigen Beginn (etwa eine
importierte Historie), holt eedc sie beim nächtlichen Abgleich oder mit «Aus Home Assistant neu übernehmen» nach und bildet
die Monate ab dort neu. eedc prüft
nur Monate bis zu dem Monat, in dem der Wechsel eingetragen, die Werte übernommen oder nachgeholt wurden; einen späteren
Monat hast du danach schon gespeichert.
Fehlt Home Assistant am Monatsende die Statistik des Sensors, vergleicht eedc diesen Monat nicht. Die
Meldung nennt Feld und Monat, die Details den gespeicherten Wert, den Wert der Quelle und seit wann er gilt (Wechsel,
Zählertausch, Übernahme oder Nachholen). Einen gespeicherten laufenden Monat nennt eedc erst, wenn er vorbei ist. Alles, was eedc für
diesen Monat zeigt, rechnet mit dem gespeicherten Wert.

## Lösungsweg
1. Am Befund **«Monat öffnen»** klicken — das Formular des Monats öffnet sich: bei Einspeisung oder Netzbezug der Anlage beim
   Feld, bei einem Gerät beim Gerät; dort das Feld aus der Meldung suchen.
2. Den Wert der Quelle aus den Details in das Feld eintragen. Steht unter dem Feld «Sensor meldet …», genügt
   **«Sensorwert übernehmen»**, wenn dort derselbe Wert steht.
3. **«Speichern & abschließen»** klicken. Bei einer Wallbox zieht eedc dabei die gespeicherte Netz-Ladung mit: sie wird Ladung
   minus «Ladung PV» (Ladung 164,9 und PV 40 ergeben Netz 124,9 kWh, 40 + 124,9 = 164,9).
4. Soll der gespeicherte Wert bleiben (etwa, weil er von einem geeichten Zähler abgelesen ist): nichts zu tun. Die Warnung
   bleibt stehen und nennt beide Werte.
5. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — hast du den Wert der Quelle übernommen, ist der Monat aus der Liste
   verschwunden.

## Was ohne Handlung gilt
Der gespeicherte Monatswert bleibt, und eedc rechnet den Monat weiter mit ihm. Tageswerte und die Tagesansicht folgen der
Quelle; Monat und Tage dieses Monats passen dann um die genannte Abweichung nicht zueinander. eedc ändert keinen gespeicherten
Wert von selbst.
