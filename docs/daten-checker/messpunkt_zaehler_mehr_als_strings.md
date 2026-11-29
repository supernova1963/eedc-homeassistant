# Anlagenzähler zählt mehr als die Strings

## Was eedc sieht
In den genannten Monaten liegt der Anlagenzähler (Feld „PV gesamt“) um mehr als 2 % über der Summe der String-Zähler.
Nach dem Wechselrichter kann nicht mehr ankommen, als die Strings davor liefern — meist zählt der Anlagenzähler eine
weitere Quelle mit (ein Balkonkraftwerk, ein zweiter Wechselrichter), oder ein String-Zähler misst zu wenig.
Geprüft werden abgeschlossene Monate und der laufende Monat (seine abgeschlossenen Tage bis gestern; am Ersten des Monats
noch nicht), in denen der Anlagenzähler einen Wert hat und jede
PV-Quelle einen eigenen Zähler. Für den laufenden Monat nennt die Zeile die Zahlen: Anlagenzähler, die Summe der Geräte und
jedes Gerät, und für einen String, dessen Zähler 0 liefert, seit wann sein Zähler in Home Assistant steht. Die Monatsansicht im
Cockpit zeigt dann die Summe der Tage, also die der Geräte — der String mit 0 nimmt dem Anlagenzähler seinen Anteil.
Bei einem DC-gekoppelten Speicher schweigt die Prüfung: Der Anlagenzähler zählt dann die Netzladung der Batterie mit.

## Lösungsweg
1. Am Befund **«Zur Zuordnung»** klicken — die Datenquellen-Zuordnung öffnet sich beim Anlagenzähler
   („PV-Erzeugung Zählerstand“).
2. Prüfen, was der Sensor dort mitzählt: Zählt er eine weitere Quelle mit, braucht diese Quelle einen eigenen Eintrag
   unter den Komponenten mit eigenem Zähler; misst ein String zu wenig, dessen Zähler beim PV-Modul prüfen.
3. Zählt ein String 0: seinen Sensor in Home Assistant prüfen (liefert die Integration des Wechselrichters den String
   noch?). Liefert er dauerhaft nichts, in den Datenquellen beim PV-Modul die Zuordnung des Strings entfernen (Quelle
   **«Keine»**) — ab dann füllt der Anlagenzähler seinen Anteil. Für die Tage davor:
   - Fragt eedc, was mit den bisherigen Werten geschehen soll: **«Daten vor der Änderung löschen»** wählen — dann füllt der
     Anlagenzähler seinen Anteil auch an den Tagen davor. Mit «Bisherige Werte bleiben» bleiben die Tage davor, wie sie
     sind (der String zählt dort 0), und die Zeile nennt ihre Monate weiter.
   - Fragt eedc nicht: in der Reparatur-Werkbank **«Mehrere Tage neu aggregieren»** für die Tage vor der Änderung ausführen
     (bei einem einzelnen Tag **«Tag neu aggregieren»**) — danach zählt der Anlagenzähler auch dort seinen Anteil.
4. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile nennt nur noch Monate, in denen der Anlagenzähler
   weiter vorn liegt; nach «Bisherige Werte bleiben» auch die Monate mit den behaltenen Tagen.

## Was ohne Handlung gilt
eedc rechnet in diesen Monaten mit der Summe der Strings; Wandlungsverluste gibt es dort keine.
