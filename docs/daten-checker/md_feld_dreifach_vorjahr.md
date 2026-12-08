# Mehr als dreimal so viel wie im Vorjahr

## Was eedc sieht
Einspeisung oder Netzbezug ist mehr als dreimal so groß wie im gleichen Monat des Vorjahres (Vorjahr über 50 kWh).
Häufig ein Eingabefehler (Faktor 10) oder ein Zählerwechsel ohne Neubeginn. Die Prüfung setzt aus, wenn der
Vergleichsmonat vor oder in der Inbetriebnahme liegt, wenn die Erzeugerleistung um mindestens 10 % gewachsen ist (für die
Einspeisung) oder wenn ein Verbraucher dazugekommen ist — Wärmepumpe, E-Fahrzeug, Wallbox (für den Netzbezug).

## Lösungsweg
1. Am Befund **«Monat öffnen»** klicken — der Monat öffnet sich beim genannten Feld. Die Werte beider Monate prüfen und
   einen Eingabefehler berichtigen.
2. Ist eine neue Wallbox, Wärmepumpe oder Erzeugung der Grund, aber die Meldung kommt trotzdem: unter
   [Komponenten](eedc:/einstellungen/komponenten) beim neuen Gerät das «Anschaffungsdatum» nachtragen.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Monat ist aus der Zeile verschwunden.

## Was ohne Handlung gilt
eedc rechnet mit dem erfassten Wert; ist er ein Eingabefehler, stehen der Monat und seine Vergleiche falsch.
Stimmen beide Werte und hat der Anstieg einen Grund ohne neues Gerät — etwa ein Tarifwechsel, nach dem der Speicher aus dem Netz lädt, oder ein Zähler, der seither mehr erfasst —, bleibt die Warnung stehen. Zu tun ist nichts; eedc rechnet mit den erfassten Werten.
