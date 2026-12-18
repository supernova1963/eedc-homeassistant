# Monatsabschluss weicht vom Monatswert in Home Assistant ab

## Was eedc sieht
Für ein Zählerfeld — Einspeisung, Netzbezug, PV-Gesamtzähler oder ein Zählerfeld eines Geräts — ist in einem abgeschlossenen
Monat ein Wert gespeichert (Monatsabschluss von Hand, «Aus HA laden» oder Statistik-Import), und Home Assistant führt für denselben
Monat heute einen anderen Wert: um mindestens 2 kWh und mindestens 5 % des größeren Werts (bei km, Ladevorgängen, Starts und
Betriebsstunden mindestens 2 in der Einheit des Felds und 5 %). Verglichen wird nur, wenn dem Feld ein Sensor zugeordnet ist und
Home Assistant im Monat gemessen hat. Eine gespeicherte 0 ist ein Wert und wird verglichen. Die Meldung steht einmal je Feld und
nennt die Zahl der Monate und den Monat mit der größten Abweichung mit beiden Zahlen. Einen Monat, den schon «Gespeicherter
Monatswert passt nicht mehr» oder «Anlagenwert über der Summe der Geräte» nennt, nennt diese Meldung nicht.

## Lösungsweg
1. Am Befund **«Monat öffnen»** klicken — das Formular des Monats mit der größten Abweichung öffnet sich: bei Einspeisung,
   Netzbezug oder PV-Gesamtzähler der Anlage beim Feld, bei einem Gerät beim Gerät; dort das Feld aus der Meldung suchen.
2. Stimmt der gespeicherte Wert (etwa, weil er von einem geeichten Zähler abgelesen ist), ist nichts zu tun — eedc zeigt im
   Cockpit für Monat und Jahr den gespeicherten Wert, und die Meldung bleibt als Hinweis stehen.
3. Stimmt der Wert aus Home Assistant: entweder im geöffneten Monat den Wert eintragen und **«Speichern & abschließen»**
   klicken — oder im [Statistik-Import](eedc:/einstellungen/integration?block=ha-statistik-import) **«Vorschau laden»**: der Monat
   steht dort als «Konflikt»; ihn und das Feld ausgewählt lassen und mit **«… importieren»** übernehmen. Ausgewählte Konflikte
   ersetzt der Import.
4. Ist der Wert in Home Assistant selbst falsch, ihn dort unter *Einstellungen → Werkzeuge → Statistik* (ältere Versionen:
   *Entwicklerwerkzeuge → Statistik*) beim Sensor berichtigen.
5. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — sind alle Monate des Felds angeglichen, ist das Feld aus der
   Liste verschwunden; sonst nennt die Meldung den nächsten Monat.

## Was ohne Handlung gilt
Der gespeicherte Monatsabschluss geht vor: eedc rechnet und zeigt den Monat und das Jahr mit dem gespeicherten Wert. eedc ändert
keinen gespeicherten Wert von selbst.
