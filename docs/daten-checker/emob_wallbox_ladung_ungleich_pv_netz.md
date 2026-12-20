# Wallbox: Ladung passt nicht zu PV + Netz

## Was eedc sieht
An einer Wallbox sind für den Monat «Ladung gesamt», «Ladung PV» und eine Netz-Ladung gespeichert, aber PV + Netz
ergibt nicht die Ladung (Abweichung über 0,1 kWh). Die Netz-Ladung hat im Formular kein eigenes Feld; sie stammt etwa
aus einem Import. eedc zeigt als Ladung des Monats PV + Netz — die Ladung, die du siehst, ist dann nicht die, die du
erfasst hast.

## Lösungsweg
1. Am Befund **«Monat öffnen»** klicken — die Monatsdaten dieses Monats öffnen sich beim Feld «Ladung gesamt» der
   Wallbox.
2. «Ladung gesamt» und «Ladung PV» prüfen und, wenn nötig, berichtigen.
3. **«Speichern & abschließen»** klicken (ist der Monat noch nicht erfasst: **«Monat erfassen & abschließen»**) — auch ohne
   Änderung. eedc setzt die Netz-Ladung dabei auf «Ladung gesamt»
   minus «Ladung PV».
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Monat ist aus der Zeile verschwunden.

## Was ohne Handlung gilt
eedc zeigt als Ladung des Monats PV + Netz aus den gespeicherten Werten, nicht die eingetragene «Ladung gesamt». Trägt
der Monat an der Wallbox einen Wert «Netzbezug zum Wallbox-Tarif», gilt seine Zahl (außer im Monat, in dem der Zähler
zugeordnet wurde), und dieser Befund erscheint nicht.
