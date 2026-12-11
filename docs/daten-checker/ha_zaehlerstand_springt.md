# Zählerstand springt in der Statistik von Home Assistant

## Was eedc sieht
In einer Stunde ist der Zählerstand eines Sensors gesprungen — meist, weil das Gerät dahinter getauscht wurde und Home
Assistant denselben Sensor weiterführt. Zeigt der neue Zähler mehr als der alte, zählt Home Assistant den Unterschied als
Verbrauch bzw. Erzeugung dieser Stunde; beginnt der neue Zähler nicht bei 0, zählt es seinen ganzen Stand. eedc übernimmt die
Statistik so, wie das Energie-Dashboard von Home Assistant sie zeigt, und berichtigt nichts — der Sprung steht deshalb in Tag,
Monat und Jahr. Die Meldung nennt je Fund Feld, Sensor, Tag, Stunde und die Menge, die eedc wie Home Assistant dafür zählt.

Dasselbe gilt, wenn die Statistik eines Sensors in Home Assistant gar nicht bei 0 beginnt, sondern mit einem großen Stand —
etwa, weil sie importiert wurde: Home Assistant zählt diesen Stand als Menge der ersten Stunde, eedc ebenso. Die Meldung sagt
dann „die Statistik beginnt mit diesem Stand statt bei 0“. eedc nennt das nur, wenn der Stand mehr
ist, als eine Anlage in einer Stunde erzeugen oder verbrauchen kann. Hat Home Assistant für den Sensor inzwischen auch
Werte vor dieser ersten Stunde — etwa, weil die ältere Historie später importiert wurde —, beginnt die Statistik nicht
wirklich mit diesem Stand: eedc holt diese Werte beim nächtlichen Abgleich von selbst nach, und die Meldung verschwindet
(Schritt 1).

Ein dritter Fall betrifft die **gefahrenen Kilometer** (Feld „Gefahrene km“): Tag und Tabelle zählen die Zunahme des Kilometerstands, der Monatswert
(Vorschlag im Monatsabschluss, „Aus HA laden“) die Summe der Statistik. Beginnt Home Assistant die Summe mitten in der Reihe
neu — meist nach einer Lücke in der Statistik —, während der Stand weiterläuft, stehen für denselben Monat zwei Zahlen. Die
Meldung sagt dann „die Summe beginnt neu, der Stand läuft weiter“ und nennt den Tag mit beiden Tageszahlen. Steht nur
dieser Fall in der Zeile, hat sie keinen Knopf: der Lösungsweg liegt in Home Assistant (Schritt 6).

## Lösungsweg
1. **Beginnt die Statistik mit einem großen Stand** (die Meldung sagt „die Statistik beginnt mit diesem Stand statt bei 0“):
   zuerst am Befund **«Aus Home Assistant neu übernehmen»** klicken, die Vorschau lesen und **«Anwenden»**. Hat Home
   Assistant inzwischen Werte vor dieser ersten Stunde (etwa eine importierte Historie), holt eedc sie, bildet die Tage ab
   dort neu, und der Befund verschwindet — ohne Klick geschieht das beim nächtlichen Abgleich. Einen Monat, den du schon
   gespeichert hast, ändert eedc dabei nicht: den übernimmst du selbst neu (Schritt 4); abgeschlossene Monate nennt der
   Daten-Checker danach mit „Gespeicherter Monatswert passt nicht mehr zur Quelle“, den laufenden Monat erst, wenn er vorbei ist. Nur wenn
   der Befund bleibt, beginnt die Statistik in Home Assistant wirklich mit diesem Stand — dann weiter mit Schritt 2.
   Schließen die importierten Summen nicht an die späteren an, zeigt eedc nach dem Nachholen wie Home Assistant eine
   negative Stunde und einen negativen Monat; zu berichtigen ist dann die Statistik in Home Assistant (wie in Schritt 2),
   danach **«Aus Home Assistant neu übernehmen»**.
2. In Home Assistant unter *Einstellungen → Werkzeuge → Statistik* (in älteren Home-Assistant-Versionen: *Entwicklerwerkzeuge → Statistik*) den genannten Sensor suchen und beim Symbol „Summe anpassen“ den Dialog
   „Eine Statistik anpassen“ öffnen: unter „Zeitpunkt auswählen“ die Zeit des Sprungs in der genannten Stunde wählen, bei
   „Neuer Wert“ die echte Menge eintragen und „Anpassen“ drücken. Beginnt die Statistik mit einem großen Stand, ist das
   die erste Stunde der Statistik, und die echte Menge ist das, was in dieser ersten Stunde wirklich gezählt wurde.
3. Zurück in eedc am Befund **«Aus Home Assistant neu übernehmen»** klicken, die Vorschau lesen und **«Anwenden»** —
   eedc holt die berichtigte Statistik und baut den Tag des größten Funds neu auf. Ohne Klick gleicht eedc die
   Statistik beim nächtlichen Abgleich von selbst ab.
4. Hast du einen betroffenen Monat schon gespeichert (mit «Aus HA laden» oder per Import), den Monat unter
   [Monatsdaten](eedc:/einstellungen/daten?block=monatsdaten) öffnen und mit «Aus HA laden» neu übernehmen — ein
   gespeicherter Monat ändert sich nicht von allein.
5. **Zählerstand** (Gas, Wasser, Öl, Kilometerstand; die Meldung sagt es): hier rechnen Tag und Tabelle mit dem Stand, den
   der Sensor anzeigt, und „Summe anpassen“ ändert daran nichts (bei gefahrenen Kilometern liest der Monatswert die Summe,
   siehe Schritt 6). Wurde der Zähler getauscht, führe den neuen als eigenes Gerät: unter
   *Einstellungen → Komponenten* am alten Gerät ein «Stilllegungsdatum (optional)» setzen, den Haken «Aktiv (in
   Berechnungen berücksichtigen)» stehen lassen und den neuen Zähler als eigenes Gerät anlegen (Handbuch Einstellungen,
   Verbrauchszähler). Beim nächsten Tausch zählt kein Sprung, wenn du in Home Assistant für den neuen Zähler einen eigenen
   Sensor oder Helfer anlegst, ihn in eedc unter [Datenquellen](eedc:/einstellungen/datenquellen) dem Feld zuordnest
   und im Dialog «Bisherige Werte bleiben» wählst.
6. **Summe beginnt neu, der Stand läuft weiter** (gefahrene Kilometer; die Meldung sagt es) — zwei Wege.
   **Weg 1, die Summe in Home Assistant berichtigen:** wie in Schritt 2 „Summe
   anpassen“ öffnen, unter „Zeitpunkt auswählen“ die genannte Stunde wählen und bei „Neuer Wert“ die Zunahme des Stands in
   dieser Stunde eintragen (der Unterschied der beiden Stände, die die Meldung in Klammern nennt), dann „Anpassen“. eedc
   gleicht die berichtigte Statistik beim nächtlichen Abgleich von selbst ab. Sofort geht es in der
   [Reparatur-Werkbank](eedc:/einstellungen/daten?block=energieprofil&karte=werkbank)
   (*Einstellungen → Daten → Energieprofil-Pflege*): unter „Operation“ **«Aus Home Assistant neu übernehmen»** wählen, unter „Tag“ den Tag aus der
   Meldung, **«Plan erstellen»**, die Vorschau lesen und **«Operation ausführen»**. Für gespeicherte Monate danach Schritt 4 — oder den Monat unter
   [Monatsdaten](eedc:/einstellungen/daten?block=monatsdaten) von Hand berichtigen. Damit zählen Tag, Tabelle und Monatswert
   dieselbe Zahl (auf den Kilometer genau); die Kilometer der Lücke stehen dann im Tag des Neubeginns, wie der Stand sie
   zeigt. Ein schon gespeicherter Monat ändert sich erst, wenn du ihn neu übernimmst oder von Hand berichtigst.

   **Weg 2, wenn die Kilometer davor ohnehin nicht stimmen** (etwa weil vorher ein falscher Sensor zugeordnet war): in
   Home Assistant einen Template-Helfer anlegen, der erst ab der Stunde des Neubeginns zählt, und ihn in eedc unter
   [Datenquellen](eedc:/einstellungen/datenquellen) diesem Feld zuordnen. eedc zeigt, was Home Assistant führt — Werte
   innerhalb der Statistik des zugeordneten Sensors verwirft eedc nicht; die Operation «Werte eines Felds vor einem
   Zeitpunkt verwerfen» gilt für ein Home-Assistant-Feld nur vor dem Beginn seiner Statistik.

7. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach Schritt 1 (wenn Home Assistant frühere Werte führt) bzw. den
   Schritten 2 und 3 (bzw. 6, Weg 1 nach dem Abgleich oder Weg 2) ist der Befund aus der Liste verschwunden. Ein Sprung an
   einem Zählerstand (Schritt 5) bleibt stehen; die Zeile erklärt ihn weiterhin.

Bleibt der Befund danach: stell deine Frage im Forum oder auf GitHub. Bitten wir dich dort um das Diagnose-Paket:
im Kopf des Daten-Checkers **«Diagnose-Paket»** öffnen, **«Herunterladen»** und die Datei
an die Adresse aus unserer Antwort schicken.

## Was ohne Handlung gilt
Der Sprung bleibt in Tag, Monat und Jahr stehen — in eedc wie im Energie-Dashboard von Home Assistant. eedc schneidet ihn
nicht selbst ab: die Quelle ist die Statistik in Home Assistant. Beginnt die Summe neu (gefahrene Kilometer), bleiben Tag
und Tabelle bei der Zunahme des Stands und der Monatswert bei der Summe — für den Monat stehen weiter zwei Zahlen.
