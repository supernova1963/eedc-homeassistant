# Tage mit Mengen aus den gespeicherten Stundenwerten

## Was eedc sieht
An diesen Tagen kommen PV, Netz oder Speicher nicht aus der Langzeitstatistik von Home Assistant und nicht aus eigenen
Zählerständen. eedc liest ihre Mengen deshalb aus den gespeicherten Stunden- und Tageswerten — so wie vor der Umstellung.
Typisch sind Tage vor dem ersten gespeicherten Zählerstand. Die Details nennen auch die Zahl der Tage mit der neuen
Deckung. Ein Feld, dessen Statistik in Home Assistant (bei MQTT: dessen erster Zählerstand) erst später beginnt, macht
einen Tag nicht mehr zu einem solchen Tag: vor seinem Beginn hat dieses Feld keinen Wert, die übrigen zählen aus den
Kanälen weiter — wie in Home Assistant. Ein Tag **nach** dem ersten gespeicherten Zählerstand steht hier, wenn an ihm ein
Zähler noch keinen gespeicherten Stand hat oder seinen ersten erst im Lauf des Tages, während die übrigen schon liefern.
Eine Lücke eines Zählers, der schon geliefert hat, bringt keinen Tag hierher — ob er wieder liefert oder die Lücke bis
heute andauert: ein Tag der Lücke zeigt für ihn den Teil bis zu seinem letzten Stand oder keinen Wert («—»), wie in Home
Assistant.

## Lösungsweg
1. Den Zeitraum in der Meldung ansehen. Tage vor dem ersten gespeicherten Zählerstand: nichts zu tun — das ist kein
   Fehler. Der Knopf **«Was gilt»** am Befund öffnet diesen Text.
2. Tage danach: dort beginnt ein Zähler später als die übrigen. Hat ein Zähler, der schon geliefert hat, eine Lücke,
   steht der Tag nicht hier; die Lücke ist ein Fehler der Quelle, den du an der Quelle behebst. Ist es ein PV-Zähler,
   steht im Daten-Checker dazu der Hinweis **«PV-Zähler «…» liefert seit … keine Stundenwerte»** (bzw. «… hat an …
   Tagen keine Stundenwerte geliefert»): seinem Lösungsweg folgen
   ([PV-Zähler liefert keine Stundenwerte](#pv_zaehler_ohne_stundenwerte)). Bei einem anderen Zähler steht dort der
   Hinweis **«Zähler «…» hat an … keine Werte geliefert»** (bei mehreren «… Zähler haben an ganzen Tagen keine Werte
   geliefert»): seinem Lösungsweg folgen ([Zähler liefert an ganzen Tagen keine Werte](#zaehler_ohne_tageswerte)).
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile bleibt, solange es solche Tage gibt; sie macht
   sichtbar, welche Tage noch aus den gespeicherten Werten rechnen.

## Was ohne Handlung gilt
Diese Tage rechnen weiter mit den gespeicherten Stunden- und Tageswerten. eedc füllt eine Lücke der Quelle nicht: es
schätzt die fehlenden Stunden nicht und verteilt keine Menge, wie Home Assistant.
