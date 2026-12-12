# Hochgeladenes Horizontprofil vielleicht in falschen Richtungen gespeichert

## Was eedc sieht
Das Horizontprofil dieser Anlage stammt aus einer Datei, die eedc vor Version 4.4.0 eingelesen hat. Damals hat eedc die
Richtungen der Datei verworfen und die Höhen gleichmäßig ab Nord verteilt. Bei der Horizont-Ausgabe von PVGIS (dort liegt
0° im Süden) blieb so nur die Hälfte von Süd über West bis Nord übrig, rundum verteilt; bei einer Datei mit ungleich
verteilten Richtungen liegen die Hindernisse in anderen Himmelsrichtungen. Die PVGIS-Prognose dieser Anlage rechnet mit
diesem Profil. Die Meldung nennt die Zahl der Punkte.

eedc erkennt eine alte Datei an der Zahl der Punkte: seit 4.4.0 speichert eedc 48 oder 360 Punkte. War deine Datei
gleichmäßig ab Nord verteilt, hat eedc sie auch früher richtig gelesen — neu hochladen ändert dann nichts an der Rechnung und
nimmt nur den Hinweis weg.

## Lösungsweg
1. Am Befund **«Horizontprofil öffnen»** klicken — die Solarprognose öffnet sich. Den Abschnitt «Horizontprofil» aufklappen.
2. Hast du die Datei noch: **«Eigene Datei»** wählen und sie neu hochladen. eedc liest jetzt die Richtungen der Datei:
   eine Zeile je Richtung mit Azimut und Höhe, Azimut ab Nord (0°) im Uhrzeigersinn; die Horizont-Ausgabe von PVGIS liest
   eedc unverändert. Hast du die Datei nicht mehr: **«Löschen»** — dann rechnet PVGIS mit seinem eigenen Geländeprofil.
3. Danach die PVGIS-Prognose neu abrufen: im Abschnitt «Neue Prognose abrufen» **«Von PVGIS abrufen»**, die Vorschau
   ansehen und **«Speichern & Aktivieren»**. Nach dem neuen Hochladen rechnet die aktive Prognose sonst weiter mit dem
   alten Profil; nach «Löschen» holt eedc in der folgenden Nacht von selbst eine neue.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Die PVGIS-Prognose und alles, was mit ihr rechnet (Soll-Werte in Cockpit, Aussichten, Auswertungen und Berichten), behält das
Profil in den falschen Richtungen. eedc kann die Richtungen der alten Datei nicht wiederherstellen und ändert das Profil nicht
von selbst.
